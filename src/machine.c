#include "gamecubicle/gamecubicle.h"
#include <stdlib.h>
#include <string.h>
#include "load_plan.h"
#include "vi.h"
#include "si.h"
#include "interrupt.h"
#include "ai.h"
#include "audio_ring.h"
#include "gx.h"
#ifdef GC_TEST_ALLOCATIONS
#include "test_alloc.h"
#include "test_si.h"
#include "test_int.h"
#include "test_ai.h"
static unsigned allocation_failure;
static size_t allocation_attempts, allocation_outstanding;
int gc_test_alloc_fail_at(unsigned index) {
    if (index>16) return 0;
    allocation_failure=index; allocation_attempts=0; return 1;
}
size_t gc_test_alloc_attempts(void) { return allocation_attempts; }
size_t gc_test_alloc_outstanding(void) { return allocation_outstanding; }
static int fail_allocation(void) {
    ++allocation_attempts;
    return allocation_failure && allocation_attempts==allocation_failure;
}
static void *gc_owned_malloc(size_t size) {
    if (fail_allocation()) return NULL;
    void *p=malloc(size); if (p) ++allocation_outstanding; return p;
}
static void *gc_owned_calloc(size_t count,size_t size) {
    if (fail_allocation()) return NULL;
    void *p=calloc(count,size); if (p) ++allocation_outstanding; return p;
}
static void gc_owned_free(void *p) {
    if (p) --allocation_outstanding;
    free(p);
}
#else
#define gc_owned_malloc malloc
#define gc_owned_calloc calloc
#define gc_owned_free free
#endif

struct gc_machine {
    uint8_t synthetic_ram[GC_RAM_SIZE];
    uint8_t *ram;
    uint32_t ram_base, ram_size;
    gc_profile_id profile;
    gc_load_plan plan;
    uint8_t image[GC_RAM_SIZE];
    size_t image_size;
    gc_registers registers;
    uint32_t lr;
    uint32_t ctr;
    gc_stop terminal;
    uint32_t fault_instruction;
    /* Set once from the profile descriptor; behavior reads these flags, never profile ids. */
    uint8_t timed, windows, input, has_intr;
    uint64_t ticks; /* Model ticks since reset: K per retired instruction, never cycles. */
    gc_vi vi;       /* Video-interface register file and beam; used only where windows is set. */
    /* Serial-interface register file and the private host pad store; both embedded, so the profile adds no
     * allocation. Reached only through the input-gated region row. The guest state is reset by gc_reset,
     * the host store never is. */
    gc_si si;
    gc_si_host si_host;
    /* Field-end latch (profiles with GC_CAP_VIDEO only; NULL and zero elsewhere, the machine is calloc'd).
     * video holds the latched bytes, video_info their description and video_valid is 0 from create, reset
     * and a successful replacement until the next field end. */
    uint8_t *video;
    gc_video_info video_info;
    uint8_t video_valid;
    /* Interrupt state (profiles with GC_CAP_INTERRUPT only; embedded, no allocation, reset by gc_reset). */
    gc_intr intr;
    gc_ai ai;
    gc_audio_ring *audio;
    gc_gx *gx;
#ifdef GC_TEST_ALLOCATIONS
    uint64_t ai_scheduler_slices;
    uint8_t ai_scheduler_order[8], ai_scheduler_order_len;
#endif
};
_Static_assert(sizeof(gc_video_info) == 48 && offsetof(gc_video_info, field_serial) == 32 &&
               offsetof(gc_video_info, latch_tick) == 40, "public gc_video_info layout changed");
_Static_assert(sizeof(gc_audio_cursor) == 16 && offsetof(gc_audio_cursor, generation) == 0 &&
               offsetof(gc_audio_cursor, serial) == 8, "public gc_audio_cursor layout changed");
_Static_assert(sizeof(gc_audio_info) == 40 && offsetof(gc_audio_info, struct_size) == 0 &&
               offsetof(gc_audio_info, capacity_frames) == 4 && offsetof(gc_audio_info, generation) == 8 &&
               offsetof(gc_audio_info, oldest_serial) == 16 && offsetof(gc_audio_info, end_serial) == 24 &&
               offsetof(gc_audio_info, refused_blocks) == 32, "public gc_audio_info layout changed");
_Static_assert(sizeof(gc_audio_read_info) == 56 && offsetof(gc_audio_read_info, struct_size) == 0 &&
               offsetof(gc_audio_read_info, frames_read) == 4 && offsetof(gc_audio_read_info, source_kind) == 8 &&
               offsetof(gc_audio_read_info, rate_numerator) == 12 && offsetof(gc_audio_read_info, ticks_per_frame) == 16 &&
               offsetof(gc_audio_read_info, reserved) == 20 && offsetof(gc_audio_read_info, first_frame_serial) == 24 &&
               offsetof(gc_audio_read_info, first_frame_tick) == 32 && offsetof(gc_audio_read_info, next_serial) == 40 &&
               offsetof(gc_audio_read_info, lost_frames) == 48, "public gc_audio_read_info layout changed");
_Static_assert(sizeof(gc_pad_port) == 24 && offsetof(gc_pad_port, device) == 8 && offsetof(gc_pad_port, buttons) == 12 &&
               offsetof(gc_pad_port, stick_x) == 16 && offsetof(gc_pad_port, c_y) == 19 &&
               offsetof(gc_pad_port, trigger_l) == 20 && offsetof(gc_pad_port, trigger_r) == 21 &&
               offsetof(gc_pad_port, reserved) == 22, "public gc_pad_port layout changed");
_Static_assert(sizeof(gc_pad_output) == 24 && offsetof(gc_pad_output, motor) == 4 &&
               offsetof(gc_pad_output, generation) == 8 && offsetof(gc_pad_output, reserved) == 12 &&
               offsetof(gc_pad_output, change_tick) == 16, "public gc_pad_output layout changed");
_Static_assert(sizeof(gc_interrupt_state) == 56 && offsetof(gc_interrupt_state, flags) == 4 &&
               offsetof(gc_interrupt_state, msr) == 8 && offsetof(gc_interrupt_state, srr0) == 12 &&
               offsetof(gc_interrupt_state, srr1) == 16 && offsetof(gc_interrupt_state, dec) == 20 &&
               offsetof(gc_interrupt_state, pi_intsr) == 24 && offsetof(gc_interrupt_state, pi_intmr) == 28 &&
               offsetof(gc_interrupt_state, pending) == 32 && offsetof(gc_interrupt_state, reserved) == 36 &&
               offsetof(gc_interrupt_state, taken_external) == 40 && offsetof(gc_interrupt_state, taken_decrementer) == 48,
               "public gc_interrupt_state layout changed");
_Static_assert(GC_INT_EXTERNAL_PENDING == 1u && GC_INT_DECREMENTER_PENDING == 2u && GC_INT_DELIVERABLE == 4u,
               "public interrupt pending bits changed");
_Static_assert(GC_PAD_PORTS == GC_SI_PORTS && GC_PAD_NONE == 0 && GC_PAD_STANDARD == 1 && GC_PAD_MOTOR_STOP == 0 &&
               GC_PAD_MOTOR_RUMBLE == 1 && GC_PAD_MOTOR_BRAKE == 2 && GC_PAD_BUTTON_MASK == GC_SI_HOST_BUTTON_MASK,
               "public pad constants changed");
_Static_assert(GC_UNSUPPORTED_CONTENT == 5 && GC_BUFFER_TOO_SMALL == 6 && GC_NO_FRAME == 7 && GC_CAP_VIDEO == 32,
               "public status and capability values changed");
_Static_assert(GC_VIDEO_LATCH_BYTES == 720u * 576u * 2u, "latch buffer size changed");

/* Check offsets before any pointer formation. The mapped window never wraps. */
static int mapped(const gc_machine *m,uint32_t address, size_t size) {
    return address >= m->ram_base && address - m->ram_base <= m->ram_size &&
           size <= (size_t)(m->ram_size - (address - m->ram_base));
}
static uint32_t read_word(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | (uint32_t)p[3];
}
static void write_word(uint8_t *p, uint32_t value) {
    p[0] = (uint8_t)(value >> 24); p[1] = (uint8_t)(value >> 16);
    p[2] = (uint8_t)(value >> 8); p[3] = (uint8_t)value;
}
static uint32_t signed_immediate(uint32_t word) {
    uint32_t immediate = word & UINT32_C(0xffff);
    return (immediate & UINT32_C(0x8000)) ? immediate | UINT32_C(0xffff0000) : immediate;
}
#if defined(__GNUC__) || defined(__clang__)
#define GC_NOINLINE __attribute__((noinline))
#define GC_ALWAYS_INLINE inline __attribute__((always_inline))
#else
#define GC_NOINLINE
#define GC_ALWAYS_INLINE inline
#endif
/* True for every profile that owns the flat guest RAM and accepts the measured
 * homebrew-family forms; false only for the fixed synthetic profile. */
static int homebrew_family(const gc_machine *m) { return m->profile != GC_PROFILE_SYNTHETIC; }
/* One row per profile, indexed by gc_profile_id. The timed, windows, input and intr columns are copied into
 * the machine and are the only per-profile flags that behavior reads (time-base decode, the alias and
 * hardware windows, the VI beam, the input-gated region rows, the interrupt forms and delivery). The family column is read only by the constructor option
 * validation; the decode forms read homebrew_family(), which compares the profile id with the
 * synthetic profile. That id is also compared where the synthetic profile differs in storage or
 * completion: gc_destroy, gc_reset, gc_load, gc_load_homebrew and the two completion-pc tests in
 * gc_advance. A new profile needs a row here (including its input decision) and a decision at each of those sites. */
typedef struct gc_profile_desc {
    const char *name;
    uint32_t caps;
    uint8_t family, timed, windows, input, intr;
} gc_profile_desc;
#define GC_BASE_CAPS (GC_CAP_DIRECT_ENTRY | GC_CAP_BOUNDED_ADVANCE | GC_CAP_INSPECTION)
#define GC_HOMEBREW_CAPS (GC_BASE_CAPS | GC_CAP_DOL_LOAD | GC_CAP_ELF_LOAD)
#define GC_SI_CAPS (GC_HOMEBREW_CAPS | GC_CAP_GUEST_TIME | GC_CAP_MMIO | GC_CAP_VIDEO | GC_CAP_INPUT)
static const gc_profile_desc profile_desc[] = {
    {GC_PROFILE, GC_BASE_CAPS, 0, 0, 0, 0, 0},
    {GC_HOMEBREW_PROFILE, GC_HOMEBREW_CAPS, 1, 0, 0, 0, 0},
    {GC_HOMEBREW_VI_PROFILE, GC_HOMEBREW_CAPS | GC_CAP_GUEST_TIME | GC_CAP_MMIO | GC_CAP_VIDEO, 1, 1, 1, 0, 0},
    {GC_HOMEBREW_SI_PROFILE, GC_SI_CAPS, 1, 1, 1, 1, 0},
    {GC_HOMEBREW_INT_PROFILE, GC_SI_CAPS | GC_CAP_INTERRUPT, 1, 1, 1, 1, 1},
    {GC_HOMEBREW_AUDIO_PROFILE, GC_SI_CAPS | GC_CAP_INTERRUPT | GC_CAP_AUDIO, 1, 1, 1, 1, 1},
    {GC_HOMEBREW_GX_AUDIO_PROFILE, GC_SI_CAPS | GC_CAP_INTERRUPT | GC_CAP_AUDIO | GC_CAP_GX, 1, 1, 1, 1, 1},
};
_Static_assert((GC_SI_CAPS | GC_CAP_INTERRUPT) == 15927u && (GC_SI_CAPS | GC_CAP_INTERRUPT | GC_CAP_AUDIO)==15991u && GC_CAP_INTERRUPT == 8192u && GC_SI_CAPS == 7735u &&
               GC_PROFILE_HOMEBREW_INT == 4 && GC_PROFILE_HOMEBREW_AUDIO == 5 &&
               GC_PROFILE_HOMEBREW_GX_AUDIO == 6 && GC_CAP_GX == 16384u &&
               sizeof(profile_desc) / sizeof(profile_desc[0]) == 7, "homebrew profile IDs or capabilities changed");
/* Address windows of the windowed profile (homebrew-vi-1). The cached window is the RAM
 * itself (the fast paths below); the uncached window is a coherent alias of the same RAM,
 * and the hardware window holds only the video-interface block. Both aliases show the same
 * bytes at once: no cache is modelled, so a missing flush is invisible (hardware-unverified). */
#define GC_UNCACHED_BASE UINT32_C(0xC0000000)
#define GC_HW_BASE UINT32_C(0xCC000000)
#define GC_HW_SPAN UINT32_C(0x00010000)
/* Offset of an access of size bytes in the uncached alias, or 0 when it does not fit the RAM.
 * The offset is range-checked before any pointer is formed (modular arithmetic, no wrap). */
static int alias_offset(uint32_t ea, uint32_t size, uint32_t *off) {
    const uint32_t o = ea - GC_UNCACHED_BASE;
    if (o > GC_HOMEBREW_RAM_SIZE || size > GC_HOMEBREW_RAM_SIZE - o) return 0;
    *off = o;
    return 1;
}
/* Region table of the hardware window (32-bit accesses only). A row maps an address span to one
 * device's read32/write32 handlers, which receive the offset from the row base; there are no 16-bit
 * handlers, the 16-bit slow paths below stay VI-only. A row with needs_input set is skipped unless
 * the machine's input flag is set, and a row with needs_intr set is skipped unless the interrupt flag is set. An
 * address no enabled row covers faults with no state change.
 * A new device needs one row here. */
typedef struct gc_region {
    uint32_t base, span;
    uint8_t needs_input, needs_intr;
    int (*read32)(gc_machine *m, uint32_t off, uint32_t *out);
    int (*write32)(gc_machine *m, uint32_t off, uint32_t value);
} gc_region;
/* A 32-bit access in the video-interface row (off is word aligned): two 16-bit halves, the lower
 * address first and supplying the high 16 bits. Both halves are looked up before either is
 * accessed, so a hole in either half faults with no partial effect. The order and the 32-bit form
 * itself are project-defined (hardware-unverified); no register here depends on the order yet. */
static int vi_region_r32(gc_machine *m, uint32_t off, uint32_t *out) {
    uint32_t high, low;
    if (off >= GC_VI_SPAN || !vi_lookup(off) || !vi_lookup(off + 2u)) return 1;
    if (vi_read16(&m->vi, off, m->ticks, &high) || vi_read16(&m->vi, off + 2u, m->ticks, &low)) return 1;
    *out = (high << 16) | low;
    return 0;
}
static int vi_region_w32(gc_machine *m, uint32_t off, uint32_t value) {
    if (off >= GC_VI_SPAN || !vi_lookup(off) || !vi_lookup(off + 2u)) return 1;
    return vi_write16(&m->vi, off, value >> 16) || vi_write16(&m->vi, off + 2u, value);
}
/* A 32-bit access in the serial-interface row: the offset is validated against the register table
 * before anything is read or stored, and a hole, misaligned or out-of-block offset faults unchanged. */
static int si_region_r32(gc_machine *m, uint32_t off, uint32_t *out) {
    return si_read32(&m->si, &m->si_host, off, out);
}
static int si_region_w32(gc_machine *m, uint32_t off, uint32_t value) {
    return si_write32(&m->si, &m->si_host, off, value, m->ticks); /* the storing instruction's own tick */
}
enum { GC_MEM32_OK=0, GC_MEM32_FAULT=1, GC_MEM32_SCHEDULER_RECHECK=2 };
/* Device lines of the interrupt profile, derived from the existing device state at the call (never stored, never
 * queued: an acknowledge at the source clears the line at once). The VI line is the OR over DI0 to DI3 of (the INT
 * status bit and the enable bit 12 of that register's high half); src/vi.h is not involved beyond its fields. */
static uint32_t vi_line_level(const gc_vi *v) {
    uint32_t enabled = 0;
    for (unsigned k = 0; k < 4u; ++k) enabled |= (uint32_t)((v->r[(0x30u + 4u * k) >> 1] >> 12) & 1u) << k;
    return (v->int_status & enabled) != 0;
}
/* The SI line is (RDSTINT and the read-status mask bit) or (TCINT and the transfer-complete mask bit); RDSTINT is the OR
 * of the four RDST bits exactly as src/si.h reads it back in SICOMCSR. Computed from the stored fields at the call. */
static uint32_t si_line_level(const gc_si *s) {
    const uint32_t rdstint = ((s->sisr[0] | s->sisr[1] | s->sisr[2] | s->sisr[3]) & GC_SISR_RDST) != 0;
    return (rdstint && s->rdstintmsk) || (s->tcint && s->tcintmsk);
}
/* The PI cause as a guest reads it: the device bits derived at the access plus the project constant bit 16. */
static uint32_t pi_device_bits(const gc_machine *m) {
    return (vi_line_level(&m->vi) ? GC_PI_CAUSE_VI : 0u) | (si_line_level(&m->si) ? GC_PI_CAUSE_SI : 0u) |
        ((m->ai.pending&&(m->ai.control&4u))?GC_PI_CAUSE_AI:0u) | ((m->ai.dma_status&&(m->ai.dsp_masks&16u))?GC_AID_CAUSE:0u);
}
/* The PI rows (32-bit, aligned; offset 0 the cause, 4 the mask; the span covers exactly these two). A cause store is
 * ignored (project-defined), a mask store keeps bits 0 to 13. */
static int pi_region_r32(gc_machine *m, uint32_t off, uint32_t *out) {
    if (off == 0u) *out = GC_PI_CAUSE_BIT16 | pi_device_bits(m);
    else if (off == 4u) *out = m->intr.pi_mask;
    else return 1;
    return 0;
}
static int pi_region_w32(gc_machine *m, uint32_t off, uint32_t value) {
    if (off == 4u) m->intr.pi_mask = value & GC_PI_MASK_WIDTH;
    else if (off != 0u) return 1;
    return 0;
}
static int ai_region_r32(gc_machine *m,uint32_t off,uint32_t *out) { int bad; *out=ai_read32(&m->ai,off,m->ticks,&bad); return bad; }
static int ai_region_w32(gc_machine *m,uint32_t off,uint32_t value) { return ai_write32(&m->ai,off,value,m->ticks); }
static const gc_region regions[] = {
    {GC_VI_BASE, GC_VI_SPAN, 0, 0, vi_region_r32, vi_region_w32},
    {GC_SI_BASE, GC_SI_SPAN, 1, 0, si_region_r32, si_region_w32},
    {GC_PI_BASE, GC_PI_SPAN, 0, 1, pi_region_r32, pi_region_w32},
};
/* The enabled row covering ea, or NULL. Linear search over the rows. */
static const gc_region *region_find(const gc_machine *m, uint32_t ea) {
    for (size_t i = 0; i < sizeof(regions) / sizeof(regions[0]); ++i) {
        const gc_region *r = &regions[i];
        if (ea - r->base < r->span && (!r->needs_input || m->input) && (!r->needs_intr || m->has_intr)) return r;
    }
    return NULL;
}
/* Guest data accesses. The fast path is the aligned RAM window test; every other
 * address takes a separate non-inlined path: refusal on profiles without windows,
 * otherwise the uncached alias, then the hardware window (32-bit accesses through the region
 * table; 16-bit accesses stay video-interface only and do not use it).
 * Both return nonzero for a fault, which callers map to GC_MEMORY_FAULT before
 * any destination, address-update register or PC changes. Instruction fetch and
 * the gc_read_memory inspector deliberately do not use these accessors. */
/* Physical alias of the interrupt profile (project-defined, hardware-unverified; label id
 * mem_phys_alias_data_words of tools/irq_reference.py): an aligned 32-bit data access whose
 * effective address EA is not above the RAM size minus 4 reaches RAM at byte offset EA, the same
 * bytes the cached window shows at 0x80000000 + EA (one RAM store, no copy). Interrupt profile only
 * and these two word accessors only: halfword, byte, dcbf, instruction fetch and the inspector do
 * not use it, MSR.DR and MSR.IR are not consulted, and the legacy profiles fault at low addresses as
 * before. It exists because exception entry in the probed guest runs with address translation off,
 * so its state block is reached at the physical addresses. Aliases add no model time. */
_Static_assert(GC_HOMEBREW_RAM_SIZE <= GC_HOMEBREW_RAM_BASE, "low alias cannot overlap the cached window");
static GC_NOINLINE int mem_read32_slow(gc_machine *m, uint32_t ea, uint32_t *out) {
    uint32_t off;
    if (!m->windows || (ea & 3u)) return 1;
    if (m->has_intr && ea <= m->ram_size - 4u) {
        *out = read_word(m->ram + ea);
        return 0;
    }
    if (alias_offset(ea, 4, &off)) {
        *out = read_word(m->ram + off);
        return 0;
    }
    if (ea - GC_HW_BASE < GC_HW_SPAN) {
        if (m->audio && ea-GC_AI_BASE<16u) return ai_region_r32(m,ea-GC_AI_BASE,out);
        const gc_region *r = region_find(m, ea);
        return r ? r->read32(m, ea - r->base, out) : 1;
    }
    return 1;
}
static GC_NOINLINE int mem_write32_slow(gc_machine *m, uint32_t ea, uint32_t value) {
    uint32_t off;
    if (!m->windows || (ea & 3u)) return 1;
    if (m->has_intr && ea <= m->ram_size - 4u) {
        write_word(m->ram + ea, value);
        return 0;
    }
    if (alias_offset(ea, 4, &off)) {
        write_word(m->ram + off, value);
        return 0;
    }
    if (ea - GC_HW_BASE < GC_HW_SPAN) {
        if (m->audio && ea-GC_AI_BASE<16u) {
            const uint32_t off=ea-GC_AI_BASE;
            if (ai_region_w32(m,off,value)) return GC_MEM32_FAULT;
            /* A control or compare write can advance the next compare deadline. Return a private
             * successful-write status so the active slice ends and gc_advance recomputes it. */
            return (off==0u || off==12u) ? GC_MEM32_SCHEDULER_RECHECK : GC_MEM32_OK;
        }
        const gc_region *r = region_find(m, ea);
        return r ? r->write32(m, ea - r->base, value) : 1;
    }
    return 1;
}
static int mem_read32(gc_machine *m, uint32_t ea, uint32_t *out) {
    if (!(ea & 3u) && mapped(m, ea, 4)) {
        *out = read_word(m->ram + (ea - m->ram_base));
        return 0;
    }
    return mem_read32_slow(m, ea, out);
}
/* Halfword accesses require natural alignment (project policy mirroring the word rule). */
static GC_NOINLINE int mem_read16_slow(gc_machine *m, uint32_t ea, uint32_t *out) {
    uint32_t off;
    if (!m->windows || (ea & 1u)) return 1;
    if (alias_offset(ea, 2, &off)) {
        const uint8_t *p = m->ram + off;
        *out = ((uint32_t)p[0] << 8) | (uint32_t)p[1];
        return 0;
    }
    if (ea - GC_HW_BASE < GC_HW_SPAN && ea - GC_VI_BASE < GC_VI_SPAN) {
        if (ea - GC_VI_BASE == GC_VI_6C_OFFSET && m->has_intr) { *out = m->intr.vi_6c; return 0; } /* the stored register, no timing effect */
        return vi_read16(&m->vi, ea - GC_VI_BASE, m->ticks, out);
    }
    if (m->audio && ea-GC_DSP_BASE<GC_HW_SPAN) { uint16_t value; if(ai_read16(&m->ai,ea,&value))return 1; *out=value; return 0; }
    return 1;
}
static int mem_read16(gc_machine *m, uint32_t ea, uint32_t *out) {
    if (!(ea & 1u) && mapped(m, ea, 2)) {
        const uint8_t *p = m->ram + (ea - m->ram_base);
        *out = ((uint32_t)p[0] << 8) | (uint32_t)p[1];
        return 0;
    }
    return mem_read16_slow(m, ea, out);
}
static int mem_write32(gc_machine *m, uint32_t ea, uint32_t value) {
    if (!(ea & 3u) && mapped(m, ea, 4)) {
        write_word(m->ram + (ea - m->ram_base), value);
        return 0;
    }
    return mem_write32_slow(m, ea, value);
}
static GC_NOINLINE int mem_write16_slow(gc_machine *m, uint32_t ea, uint32_t value) {
    uint32_t off;
    if (!m->windows || (ea & 1u)) return 1;
    if (alias_offset(ea, 2, &off)) {
        uint8_t *p = m->ram + off;
        p[0] = (uint8_t)(value >> 8); p[1] = (uint8_t)value;
        return 0;
    }
    if (ea - GC_HW_BASE < GC_HW_SPAN && ea - GC_VI_BASE < GC_VI_SPAN) {
        if (ea - GC_VI_BASE == GC_VI_6C_OFFSET && m->has_intr) { m->intr.vi_6c = value & GC_VI_6C_MASK; return 0; }
        return vi_write16(&m->vi, ea - GC_VI_BASE, value);
    }
    if (m->audio && ea-GC_DSP_BASE<GC_HW_SPAN) return ai_write16(&m->ai,ea,(uint16_t)value,m->ticks);
    return 1;
}
static int mem_write16(gc_machine *m, uint32_t ea, uint32_t value) {
    if (!(ea & 1u) && mapped(m, ea, 2)) {
        uint8_t *p = m->ram + (ea - m->ram_base);
        p[0] = (uint8_t)(value >> 8); p[1] = (uint8_t)value;
        return 0;
    }
    return mem_write16_slow(m, ea, value);
}
/* Address validation without a data transfer (dcbf): one mapped byte, no alignment rule. */
static GC_NOINLINE int mem_probe_slow(gc_machine *m, uint32_t ea) {
    uint32_t off;
    /* dcbf is not a device access: the uncached alias is accepted, the hardware window faults. */
    return !(m->windows && alias_offset(ea, 1, &off));
}
static int mem_probe(gc_machine *m, uint32_t ea) {
    if (mapped(m, ea, 1)) return 0;
    return mem_probe_slow(m, ea);
}
/* Byte accesses need no alignment: only the mapped window is checked. */
static GC_NOINLINE int mem_write8_slow(gc_machine *m, uint32_t ea, uint32_t value) {
    uint32_t off;
    if (m->gx && ea == GC_GX_FIFO) {
        uint8_t *destination = mapped(m, GC_GX_XFB, GC_GX_XFB_BYTES) ?
            m->ram + (GC_GX_XFB - m->ram_base) : NULL;
        return gx_write_byte(m->gx, (uint8_t)value, destination);
    }
    /* Other byte accesses may reach only the uncached RAM alias. */
    if (!m->windows || !alias_offset(ea, 1, &off)) return 1;
    m->ram[off] = (uint8_t)value;
    return 0;
}
static int mem_write8(gc_machine *m, uint32_t ea, uint32_t value) {
    if (mapped(m, ea, 1)) {
        m->ram[ea - m->ram_base] = (uint8_t)value;
        return 0;
    }
    return mem_write8_slow(m, ea, value);
}
/* Instruction fetch that missed the cached RAM test: only the uncached alias of RAM is fetchable,
 * and only on the windowed profile and word aligned. Returns nonzero (word untouched) otherwise;
 * the caller then records the fetch fault with instruction 0. The hardware window never fetches. */
static GC_NOINLINE int fetch_slow(const gc_machine *m, uint32_t pc, uint32_t *word) {
    uint32_t off;
    if (!m->windows || (pc & 3u) || !alias_offset(pc, 4, &off)) return 1;
    *word = read_word(m->ram + off);
    return 0;
}
static int valid_image(const uint8_t *image, size_t size) {
    return image && size && size <= GC_RAM_SIZE && !(size & 3u);
}
static int audio_generation_exhausted(const gc_machine *m) {
    return m->audio && m->audio->generation == UINT64_MAX;
}
/* Construction and replacement reach this only after successful staging and generation prechecks. */
static void reset_machine(gc_machine *m) {
    memset(m->ram, 0, m->ram_size);
    if (m->profile==GC_PROFILE_SYNTHETIC) memcpy(m->ram,m->image,m->image_size);
    else for (size_t i=0;i<m->plan.count;++i) {
        const gc_segment *s=&m->plan.segments[i];
        if (s->file_size) memcpy(m->ram+(s->address-m->ram_base),
            m->plan.payload+s->payload_offset,s->file_size);
    }
    m->registers = (gc_registers){{0}, 0,
        m->profile==GC_PROFILE_SYNTHETIC ? GC_RAM_BASE : m->plan.entry};
    m->terminal = GC_BUDGET_EXHAUSTED;
    m->lr = 0;
    m->ctr = 0;
    m->fault_instruction = 0;
    m->ticks = 0;
    vi_reset(&m->vi);
    si_reset(&m->si); /* the whole guest state; the host pad store is kept */
    intr_reset(&m->intr);
    memset(&m->ai,0,sizeof(m->ai)); m->ai.dma_period=GC_AI_PERIOD_FAST;
    if (m->gx) memset(m->gx, 0, sizeof(*m->gx));
    m->video_valid = 0; /* only the flag: no allocation, no pointer swap */
    if (m->audio) {
        ai_schedule_dma(&m->ai,0);
        ++m->audio->generation;
        m->audio->end_serial = 0;
    }
}
gc_status gc_reset(gc_machine *m) {
    if (!m || audio_generation_exhausted(m)) return GC_INVALID_ARGUMENT;
    reset_machine(m);
    return GC_OK;
}
#ifdef GC_TEST_ALLOCATIONS
int gc_test_gx_snapshot(const gc_machine *m, gc_gx *out) {
    if (!m || !m->gx || !out) return 0;
    *out = *m->gx;
    return 1;
}
int gc_test_si_port0_reply(const gc_machine *m, uint32_t out[3]) {
    if (!m || !m->input || !out) return 0;
    out[0] = m->si.inbuf[0][0];
    out[1] = m->si.inbuf[0][1];
    out[2] = si_sisr_word(&m->si);
    return 1;
}
/* Private seam, compiled only into the allocation-test variant. It follows the machine struct, which
 * the allocation hooks above precede, and adds no public name. */
int gc_test_time_set_ticks(gc_machine *m, uint64_t ticks) {
    if (!m || !m->timed || ticks > UINT64_MAX - m->vi.ticks_per_half_line) return 0;
    /* Decrementer rebase: read the register and the latched request as of the old time (settled), let the VI rebase
     * run, and only after it succeeded re-anchor at the new time base with the same reading and request, so the
     * seam neither fabricates nor loses a request. Nothing is written before this point (the refusal above). */
    gc_intr old = {0};
    uint32_t reading = 0;
    if (m->has_intr) {
        old = intr_dec_settled(&m->intr, m->ticks / GC_TICKS_PER_TIMEBASE);
        reading = intr_dec_read(&old, m->ticks / GC_TICKS_PER_TIMEBASE);
    }
    m->ticks = ticks;
    m->vi.line_tick = ticks;
    vi_schedule_boundary(&m->vi, ticks);
    if (m->audio) ai_schedule_dma(&m->ai,ticks);
    if (m->has_intr) {
        m->intr.dec_value = reading;
        m->intr.dec_anchor = ticks / GC_TICKS_PER_TIMEBASE;
        m->intr.dec_pending = old.dec_pending;
    }
    return 1;
}
int gc_test_ai_pcm(const gc_machine *m,uint8_t out[32],uint64_t *captures) {
    if(!m||!out||!captures||m->profile!=GC_PROFILE_HOMEBREW_AUDIO)return 0;
    memcpy(out,m->ai.pcm,32);*captures=m->ai.captures;return 1;
}
int gc_test_ai_set_ticks(gc_machine *m,uint64_t ticks) {
    if(!m||m->profile!=GC_PROFILE_HOMEBREW_AUDIO||ticks>UINT64_MAX-m->vi.ticks_per_half_line)return 0;
    m->ticks=ticks; m->vi.line_tick=ticks;
    vi_schedule_boundary(&m->vi, ticks);
    /* A synthetic clock jump starts a new interval at the destination, with no backfill. */
    ai_schedule_dma(&m->ai,ticks);
    return 1;
}
int gc_test_ai_snapshot(const gc_machine *m,uint32_t *count,uint32_t *compare,uint32_t *control,
                        uint64_t *anchor,uint64_t *events,uint64_t *slices) {
    if(!m||m->profile!=GC_PROFILE_HOMEBREW_AUDIO||!count||!compare||!control||!anchor||!events||!slices)return 0;
    *count=m->ai.count; *compare=m->ai.compare; *control=m->ai.control; *anchor=m->ai.anchor;
    *events=m->ai.compare_events; *slices=m->ai_scheduler_slices; return 1;
}
int gc_test_ai_schedule_tie(gc_machine *m) {
    if(!m||m->profile!=GC_PROFILE_HOMEBREW_AUDIO||!m->vi.next_tick_valid||m->vi.next_tick<=m->ticks||
       m->vi.next_tick-m->ticks<=GC_AI_PERIOD_SLOW)return 0;
    const uint64_t block=GC_AI_DMA_FRAMES*GC_AI_PERIOD_FAST;
    if (m->vi.next_tick<block) {
        /* Preserve the distance to the VI edge while leaving room for eight sample positions. */
        m->ticks+=block; m->vi.line_tick+=block; m->vi.next_tick+=block;
    }
    m->ai=(gc_ai){0}; m->ai.control=5; m->ai.compare=1; m->ai.anchor=m->vi.next_tick-GC_AI_PERIOD_SLOW;
    m->ai.dma_enabled=1; m->ai.dma_remaining=1; m->ai.dma_length=1; m->ai.dma_current=0;
    m->ai.dma_period=GC_AI_PERIOD_FAST; m->ai.dma_due=m->vi.next_tick; m->ai.dma_due_valid=1;
    m->ai.dma_scheduled_period=GC_AI_PERIOD_FAST;
    m->ai.dsp_masks=0x10; m->intr.pi_mask=0x60;
    m->ai_scheduler_order_len=0;
    return ai_next_compare_deadline(&m->ai,m->ticks)==m->vi.next_tick;
}
int gc_test_ai_schedule_target_store(gc_machine *m) {
    if(!m||m->profile!=GC_PROFILE_HOMEBREW_AUDIO)return 0;
    const uint64_t due=GC_AI_DMA_FRAMES*GC_AI_PERIOD_FAST;
    m->ticks=due-3u; m->vi.line_tick=m->ticks; m->vi.next_tick=due;
    m->vi.next_tick_valid=1;
    m->registers.pc=m->ram_base+0x100u; m->registers.gpr[3]=GC_AI_BASE; m->registers.gpr[4]=1;
    write_word(m->ram+0x100u,(36u<<26)|(4u<<21)|(3u<<16)|12u);
    write_word(m->ram+0x104u,14u<<26); /* a safe instruction after the shared event tick */
    m->ai=(gc_ai){0}; m->ai.control=1; m->ai.compare=2; m->ai.anchor=due-GC_AI_PERIOD_SLOW;
    m->ai.dma_enabled=1; m->ai.dma_remaining=1; m->ai.dma_length=1; m->ai.dma_period=GC_AI_PERIOD_FAST;
    m->ai.dma_due=m->vi.next_tick; m->ai.dma_due_valid=1; m->ai_scheduler_order_len=0;
    m->ai.dma_scheduled_period=GC_AI_PERIOD_FAST;
    return ai_next_compare_deadline(&m->ai,m->ticks)>m->vi.next_tick;
}
int gc_test_ai_schedule_earlier_compare_store(gc_machine *m,unsigned form) {
    if(!m||m->profile!=GC_PROFILE_HOMEBREW_AUDIO||form>2u)return 0;
    const uint64_t due=3u*GC_AI_PERIOD_SLOW;
    m->ticks=due-3u; m->vi.line_tick=m->ticks; vi_schedule_boundary(&m->vi,m->ticks);
    m->registers.pc=m->ram_base+0x100u;
    m->registers.gpr[3]=GC_AI_BASE; m->registers.gpr[4]=1; m->registers.gpr[6]=12;
    m->registers.gpr[7]=0; m->registers.gpr[8]=0;
    const uint32_t store=form==0u ? (36u<<26)|(4u<<21)|(3u<<16)|12u :
        form==1u ? (37u<<26)|(4u<<21)|(3u<<16)|12u :
                   (31u<<26)|(4u<<21)|(3u<<16)|(6u<<11)|(183u<<1);
    write_word(m->ram+0x100u,store); /* AI compare = 1 */
    write_word(m->ram+0x104u,(14u<<26)|(7u<<21)|1u);          /* must not run before delivery */
    write_word(m->ram+0x500u,(14u<<26)|(8u<<21)|1u);         /* first external-handler instruction */
    m->ai=(gc_ai){0}; m->ai.control=5u; m->ai.compare=2u; m->ai.anchor=due-GC_AI_PERIOD_SLOW;
    m->intr.msr=GC_MSR_EE; m->intr.pi_mask=GC_PI_CAUSE_AI;
    return ai_next_compare_deadline(&m->ai,m->ticks)>due;
}
int gc_test_ai_schedule_control_enable_store(gc_machine *m) {
    if(!m||m->profile!=GC_PROFILE_HOMEBREW_AUDIO)return 0;
    m->ticks=0; m->vi.line_tick=0; vi_schedule_boundary(&m->vi,0);
    m->registers.pc=m->ram_base+0x100u;
    m->registers.gpr[3]=GC_AI_BASE; m->registers.gpr[4]=7u; m->registers.gpr[8]=0;
    write_word(m->ram+0x100u,(36u<<26)|(4u<<21)|(3u<<16)); /* Enable fast counter and its PI source. */
    write_word(m->ram+0x104u,UINT32_C(0x48000000));
    write_word(m->ram+0x500u,(14u<<26)|(8u<<21)|1u);
    m->ai=(gc_ai){0}; m->ai.compare=1u; m->ai.anchor=0;
    m->intr.msr=GC_MSR_EE; m->intr.pi_mask=GC_PI_CAUSE_AI;
    return ai_next_compare_deadline(&m->ai,m->ticks)==UINT64_MAX;
}
int gc_test_ai_enable_interrupt_hot_path(gc_machine *m) {
    if(!m||m->profile!=GC_PROFILE_HOMEBREW_AUDIO)return 0;
    m->ai=(gc_ai){0}; m->ai.control=5u; m->ai.compare=UINT32_MAX; m->ai.anchor=m->ticks;
    m->intr.msr=GC_MSR_EE; m->intr.pi_mask=GC_PI_CAUSE_AI;
    return 1;
}
uint64_t gc_test_ai_settle_calls(const gc_machine *m) {
    return m&&m->profile==GC_PROFILE_HOMEBREW_AUDIO ? m->ai.settle_calls : UINT64_MAX;
}
int gc_test_ai_schedule_write_at_capture(gc_machine *m) {
    if(!m||m->profile!=GC_PROFILE_HOMEBREW_AUDIO)return 0;
    const uint64_t due=GC_AI_DMA_FRAMES*GC_AI_PERIOD_FAST;
    m->ticks=due-3u; m->vi.line_tick=m->ticks; m->vi.next_tick=due+100u;
    m->vi.next_tick_valid=1;
    m->registers.pc=m->ram_base+0x100u; m->registers.gpr[3]=m->ram_base;
    m->registers.gpr[4]=UINT32_C(0x11223344); m->registers.gpr[5]=m->ram_base;
    m->registers.gpr[6]=UINT32_C(0x55667788);
    write_word(m->ram+0x100u,(36u<<26)|(4u<<21)|(3u<<16));
    write_word(m->ram+0x104u,(36u<<26)|(6u<<21)|(5u<<16));
    m->ai=(gc_ai){0}; m->ai.dma_start=0; m->ai.dma_current=0; m->ai.dma_length=1;
    m->ai.dma_remaining=1; m->ai.dma_enabled=1; m->ai.dma_period=GC_AI_PERIOD_FAST;
    m->ai.dma_due=due; m->ai.dma_due_valid=1;
    m->ai.dma_scheduled_period=GC_AI_PERIOD_FAST;
    for(unsigned i=0;i<sizeof(m->ai.pcm);i++)m->ram[i]=(uint8_t)(i*7u+1u);
    for(unsigned i=0;i<sizeof(m->ai.pcm);i++)m->ram[sizeof(m->ai.pcm)+i]=(uint8_t)(0xa0u+i);
    m->ai_scheduler_order_len=0;
    return 1;
}
int gc_test_ai_dma_snapshot(const gc_machine *m,uint64_t *current,uint32_t *remaining,
                            uint32_t *status,uint64_t *refusals,uint64_t *due) {
    if(!m||m->profile!=GC_PROFILE_HOMEBREW_AUDIO||!current||!remaining||!status||!refusals||!due)return 0;
    *current=m->ai.dma_current; *remaining=m->ai.dma_remaining; *status=m->ai.dma_status;
    *refusals=m->ai.dma_refusals; *due=m->ai.dma_due; return 1;
}
int gc_test_audio_set_generation(gc_machine *m, uint64_t generation) {
    if (!m || !m->audio || !generation) return 0;
    m->audio->generation = generation;
    return 1;
}
/* Hash the logical view field by field, including only frames reachable by a current cursor. */
static uint64_t audio_hash_field(uint64_t hash, uint64_t field) {
    return (hash ^ field) * UINT64_C(1099511628211);
}
uint64_t gc_test_audio_ring_hash(const gc_machine *m) {
    if (!m || !m->audio) return 0;
    const gc_audio_ring *ring = m->audio;
    const uint64_t oldest = audio_oldest(ring);
    uint64_t hash = audio_hash_field(UINT64_C(14695981039346656037), ring->generation);
    hash = audio_hash_field(hash, oldest);
    hash = audio_hash_field(hash, ring->end_serial);
    for (uint64_t serial = oldest; serial < ring->end_serial; ++serial) {
        const gc_audio_frame *frame = audio_frame(ring, serial);
        hash = audio_hash_field(hash, frame->tick);
        hash = audio_hash_field(hash, frame->period);
        hash = audio_hash_field(hash, frame->source_kind);
        hash = audio_hash_field(hash, (uint16_t)frame->left);
        hash = audio_hash_field(hash, (uint16_t)frame->right);
    }
    return hash;
}
int gc_test_audio_flip_oldest_sample(gc_machine *m) {
    if (!m || !m->audio || !m->audio->end_serial) return 0;
    gc_audio_ring *ring = m->audio;
    gc_audio_frame *frame = &ring->frames[audio_oldest(ring) % GC_AUDIO_CAPACITY_FRAMES];
    /* Flip bit zero without converting an out-of-range unsigned value to int16_t. */
    frame->left += ((uint16_t)frame->left & 1u) ? -1 : 1;
    return 1;
}
size_t gc_test_ai_order(const gc_machine *m,uint8_t *out,size_t capacity) {
    if(!m||m->profile!=GC_PROFILE_HOMEBREW_AUDIO||(!out&&capacity))return 0;
    size_t n=m->ai_scheduler_order_len<capacity?m->ai_scheduler_order_len:capacity;
    if(n)memcpy(out,m->ai_scheduler_order,n);
    return m->ai_scheduler_order_len;
}
/* SI seams (src/test_si.h). All refuse a machine without the input flag, which is exactly homebrew-si-1. */
int gc_test_si_set_pad(gc_machine *m, unsigned port, unsigned device, uint32_t buttons, const uint8_t axes[6]) {
    if (!m || !axes || !m->input || port >= GC_SI_PORTS || device > 1u || (buttons & ~(uint32_t)GC_SI_HOST_BUTTON_MASK))
        return 0;
    si_host_set(&m->si, &m->si_host, port, device, buttons, axes, m->ticks);
    return 1;
}
uint64_t gc_test_si_state_hash(const gc_machine *m) {
    return (m && m->input) ? si_hash(&m->si, &m->si_host) : 0;
}
int gc_test_si_poll(gc_machine *m, unsigned port) {
    if (!m || !m->input || port >= GC_SI_PORTS) return 0;
    si_poll_port(&m->si, &m->si_host, port, m->ticks);
    return 1;
}
int gc_test_si_events(const gc_machine *m, uint32_t out[5]) {
    if (!m || !out || !m->input) return 0;
    for (unsigned i = 0; i < GC_SI_EVENTS; ++i) out[i] = m->si.events[i];
    return 1;
}
/* Interrupt seams (src/test_int.h). All refuse a machine without the interrupt flag, which is exactly homebrew-int-1. */
uint64_t gc_test_int_state_hash(const gc_machine *m) {
    if (!m || !m->has_intr) return 0;
    const gc_intr settled = intr_dec_settled(&m->intr, m->ticks / GC_TICKS_PER_TIMEBASE); /* equal states hash equal */
    return intr_hash(&settled);
}
int gc_test_int_snapshot(const gc_machine *m, uint32_t out[16]) {
    if (!m || !out || !m->has_intr) return 0;
    const gc_intr settled = intr_dec_settled(&m->intr, m->ticks / GC_TICKS_PER_TIMEBASE);
    const gc_intr *s = &settled;
    const uint32_t v[16] = {s->msr, s->srr0, s->srr1, s->line,
        (uint32_t)s->taken_ext, (uint32_t)(s->taken_ext >> 32), (uint32_t)s->taken_dec, (uint32_t)(s->taken_dec >> 32),
        s->dec_value, (uint32_t)s->dec_anchor, (uint32_t)(s->dec_anchor >> 32), s->dec_pending, s->dec_armed, s->pi_mask, s->vi_6c, 0};
    memcpy(out, v, sizeof(v));
    return 1;
}
int gc_test_int_set_line(gc_machine *m, unsigned level) {
    if (!m || !m->has_intr || level > 1u) return 0;
    m->intr.line = (uint8_t)level;
    return 1;
}
int gc_test_vi_consistent(const gc_machine *m) {
    if (!m || !m->timed) return 0;
    const gc_vi *v = &m->vi;
    uint32_t dpv = 0, dph = 0;
    if (m->has_intr) {
        /* Interrupt invariants: the settled anchor is not after the current time base, the request is a bit, the
         * armed slot is reserved zero, and the settled crossing lies strictly in the future (a crossing that has
         * been reached is always latched by settle, never left behind as a lost request). */
        const uint64_t tb = m->ticks / GC_TICKS_PER_TIMEBASE;
        const gc_intr s = intr_dec_settled(&m->intr, tb);
        if (s.dec_anchor > tb || s.dec_pending > 1u || s.dec_armed || intr_dec_crossing(&s) <= tb) return 0;
    }
    return (v->next_tick_valid ? v->next_tick > m->ticks : v->next_tick == UINT64_MAX) &&
           v->line_tick <= m->ticks &&
           v->hlw >= GC_VI_HLW_MIN && v->hlw <= GC_VI_HLW_MAX &&
           v->ticks_per_half_line == GC_VI_SAMPLE_TICKS * v->hlw &&
           v->field_len >= 1u && v->field_len <= GC_VI_FIELD_MAX && v->half_line < v->field_len &&
           v->frame_half_line < 2u * GC_VI_FIELD_MAX &&
           !vi_read16(v, 0x2C, m->ticks, &dpv) && dpv >= 1u && dpv <= 2047u &&
           !vi_read16(v, 0x2E, m->ticks, &dph) && dph >= 1u && dph <= 2u * v->hlw;
}
#endif
gc_status gc_create(const uint8_t *image, size_t size, gc_machine **out) {
    if (!out || !valid_image(image, size))
        return GC_INVALID_ARGUMENT;
    gc_machine *m = gc_owned_calloc(1, sizeof(*m));
    if (!m) return GC_OUT_OF_MEMORY;
    m->ram=m->synthetic_ram; m->ram_base=GC_RAM_BASE; m->ram_size=GC_RAM_SIZE;
    (void)gc_load(m, image, size);
    *out = m;
    return GC_OK;
}
void gc_destroy(gc_machine *m) {
    if (!m) return;
    uint8_t *payload = NULL;
    if (homebrew_family(m)) {
        payload = m->plan.payload;
        gc_owned_free(m->gx);
        gc_owned_free(m->audio);
        gc_owned_free(m->video);
        gc_owned_free(m->ram);
    }
    gc_owned_free(m);
    if (payload) gc_owned_free(payload);
}
gc_status gc_load(gc_machine *m, const uint8_t *image, size_t size) {
    if (!m || !valid_image(image, size)) return GC_INVALID_ARGUMENT;
    if (m->profile!=GC_PROFILE_SYNTHETIC) return GC_UNSUPPORTED_CONTENT;
    memcpy(m->image, image, size);
    m->image_size = size;
    return gc_reset(m);
}
static gc_status prepare_homebrew(gc_content_format f,const uint8_t *b,size_t size,gc_load_plan *p) {
    if (!b) return GC_INVALID_ARGUMENT;
    gc_status status;
    if (f==GC_CONTENT_DOL) status=gc_parse_dol(b,size,p);
    else if (f==GC_CONTENT_ELF) status=gc_parse_elf(b,size,p);
    else return GC_UNSUPPORTED_CONTENT;
    if (status!=GC_OK) return status;
    p->payload=gc_owned_malloc(p->payload_size);
    if (!p->payload) return GC_OUT_OF_MEMORY;
    for (size_t i=0;i<p->count;++i) {
        gc_segment *s=&p->segments[i];
        if (s->file_size) memcpy(p->payload+s->payload_offset,b+s->file_offset,s->file_size);
    }
    return GC_OK;
}
/* Shared constructor body. The profile is already validated to be a homebrew-family row. */
static gc_status create_homebrew(gc_profile_id profile,gc_content_format f,const uint8_t *b,size_t size,gc_machine **out) {
    if (!out) return GC_INVALID_ARGUMENT;
    gc_load_plan plan={0};
    gc_status status=prepare_homebrew(f,b,size,&plan);
    if (status!=GC_OK) return status;
    gc_machine *m=gc_owned_calloc(1,sizeof(*m));
    if (!m) { gc_owned_free(plan.payload); return GC_OUT_OF_MEMORY; }
    const gc_profile_desc *row=&profile_desc[profile];
    m->profile=profile;
    m->plan=plan;
    m->ram=gc_owned_malloc(GC_HOMEBREW_RAM_SIZE);
    if (!m->ram) { gc_destroy(m); return GC_OUT_OF_MEMORY; }
    if (row->caps & GC_CAP_VIDEO) { /* the fourth attempt: the latch buffer, never read beyond the bytes written */
        m->video=gc_owned_malloc(GC_VIDEO_LATCH_BYTES);
        if (!m->video) { gc_destroy(m); return GC_OUT_OF_MEMORY; }
    }
    if (row->caps & GC_CAP_AUDIO) {
        m->audio=gc_owned_malloc(sizeof(*m->audio));
        if (!m->audio) { gc_destroy(m); return GC_OUT_OF_MEMORY; }
        m->audio->generation=0; /* reset_machine establishes generation 1. */
    }
    if (row->caps & GC_CAP_GX) {
        m->gx = gc_owned_malloc(sizeof(*m->gx));
        if (!m->gx) { gc_destroy(m); return GC_OUT_OF_MEMORY; }
    }
    m->timed=row->timed; m->windows=row->windows; m->input=row->input; m->has_intr=row->intr;
    m->ram_base=GC_HOMEBREW_RAM_BASE;
    m->ram_size=GC_HOMEBREW_RAM_SIZE;
    reset_machine(m); *out=m; return GC_OK;
}
gc_status gc_create_homebrew(gc_content_format f,const uint8_t *b,size_t size,gc_machine **out) {
    return create_homebrew(GC_PROFILE_HOMEBREW,f,b,size,out);
}
/* Every argument error is detected before any allocation; the range-checked row lookup is
 * the only validation of the profile id. */
gc_status gc_create_homebrew_ex(const gc_create_options *options,const uint8_t *b,size_t size,gc_machine **out) {
    if (!options || !out || options->struct_size<sizeof(gc_create_options) || options->flags)
        return GC_INVALID_ARGUMENT;
    if ((unsigned)options->profile>=sizeof(profile_desc)/sizeof(profile_desc[0]) ||
        !profile_desc[options->profile].family)
        return GC_INVALID_ARGUMENT;
    return create_homebrew(options->profile,options->format,b,size,out);
}
gc_status gc_load_homebrew(gc_machine *m,gc_content_format f,const uint8_t *b,size_t size) {
    if (!m || !b) return GC_INVALID_ARGUMENT;
    if (!homebrew_family(m)) return GC_UNSUPPORTED_CONTENT;
    if (audio_generation_exhausted(m)) return GC_INVALID_ARGUMENT;
    gc_load_plan plan={0};
    gc_status status=prepare_homebrew(f,b,size,&plan);
    if (status!=GC_OK) return status;
    /* Validation and allocation are complete. Installing the plan and resetting cannot fail. */
    uint8_t *old=m->plan.payload;
    m->plan=plan;
    reset_machine(m);
    gc_owned_free(old);
    return GC_OK;
}
gc_status gc_query_profile(const gc_machine *m,gc_profile_info *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out=(gc_profile_info){m->profile,profile_desc[m->profile].name,m->ram_base,m->ram_size};
    return GC_OK;
}
gc_status gc_query_capabilities(const gc_machine *m, uint32_t *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out = profile_desc[m->profile].caps;
    return GC_OK;
}
gc_status gc_require_capabilities(const gc_machine *m, uint32_t required) {
    uint32_t available;
    if (gc_query_capabilities(m, &available) != GC_OK) return GC_INVALID_ARGUMENT;
    return (required & ~available) ? GC_UNSUPPORTED_CAPABILITY : GC_OK;
}

/* Rotate-left and MASK(MB,ME) for the M-form words rlwinm and rlwimi: SH, MB and ME come from bits
 * 16-20, 21-25 and 26-30 and the rotated source is rS (the bits 6-10 slot). MB > ME wraps around. */
static void rotate_and_mask(uint32_t source, uint32_t word, uint32_t *rotated, uint32_t *mask) {
    const unsigned sh=(word >> 11) & 31u;
    const unsigned mb=(word >> 6) & 31u;
    const unsigned me=(word >> 1) & 31u;
    uint32_t built=0;
    *rotated=sh ? (source << sh) | (source >> (32u-sh)) : source;
    for (unsigned bit=mb;;bit=(bit+1u)&31u) {
        built |= UINT32_C(1) << (31u-bit);
        if (bit==me) break;
    }
    *mask=built;
}

/* Validate a restricted instruction fully before changing its destination.
 * All guest arithmetic uses uint32_t modular operations, including EA and PC.
 * `intr` is the interrupt capability as a compile-time constant of the caller's instantiation (the body is
 * always-inline and gc_advance instantiates it twice): a legacy profile executes the instantiation with
 * intr == 0, which contains no interrupt-only decode form and no test of the capability. The value passed is
 * always m->has_intr, so behavior is the one the flag selected before the split.
 */
enum { GC_STEP_SCHEDULER_RECHECK=256 };
static GC_ALWAYS_INLINE int step(gc_machine *m, uint32_t word, const int intr) {
    gc_registers *r = &m->registers;
    const unsigned op = word >> 26;
    const unsigned rt = (word >> 21) & 31u, ra = (word >> 16) & 31u;
    const unsigned rb = (word >> 11) & 31u;
    const uint32_t base = ra ? r->gpr[ra] : 0;
    const int family = homebrew_family(m);
    uint32_t next = r->pc + 4u;
    switch (op) {
    case 14: r->gpr[rt] = base + signed_immediate(word); break;
    case 15: r->gpr[rt] = base + ((word & UINT32_C(0xffff)) << 16); break;
    case 24: r->gpr[ra] = r->gpr[rt] | (word & UINT32_C(0xffff)); break;
    case 21: {
        if (!family || (word & 1u)) return GC_UNSUPPORTED;
        uint32_t rotated, mask;
        rotate_and_mask(r->gpr[rt], word, &rotated, &mask);
        r->gpr[ra]=rotated & mask;
        break;
    }
    case 20: {
        /* rlwimi, Rc 0 only: insert the rotated rS under the mask; RA bits outside the mask are kept.
         * RA is a register here, never (RA|0). */
        if (!family || (word & 1u)) return GC_UNSUPPORTED;
        uint32_t rotated, mask;
        rotate_and_mask(r->gpr[rt], word, &rotated, &mask);
        r->gpr[ra]=(rotated & mask) | (r->gpr[ra] & ~mask);
        break;
    }
    case 31:
        if (family && (word & UINT32_C(0x7ff))==(23u << 1)) {
            if (word & 1u) return GC_UNSUPPORTED;
            const uint32_t address=(ra ? r->gpr[ra] : 0u) + r->gpr[rb];
            uint32_t value;
            if (mem_read32(m,address,&value)) return GC_MEMORY_FAULT;
            r->gpr[rt]=value;
            break;
        }
        if (family && (word & UINT32_C(0x7ff))==(215u << 1)) {
            /* stbx: reserved bit 31 must be zero; EA is (RA|0)+RB; stores rS[24:31] only. */
            if (mem_write8(m,base+r->gpr[rb],r->gpr[rt])) return GC_MEMORY_FAULT;
            break;
        }
        if (family && (word & UINT32_C(0x7ff))==(55u << 1)) {
            /* lwzux: invalid for RA=0 or RA=RD; RA receives EA only after the load succeeded. */
            if (!ra || ra==rt) return GC_UNSUPPORTED;
            const uint32_t address=r->gpr[ra]+r->gpr[rb];
            uint32_t value;
            if (mem_read32(m,address,&value)) return GC_MEMORY_FAULT;
            r->gpr[rt]=value; r->gpr[ra]=address;
            break;
        }
        if (family && (word & UINT32_C(0x7ff))==(183u << 1)) {
            /* stwux rS,rA,rB: Rc is part of the mask (a set Rc falls through to the refusal below);
             * invalid for RA=0. EA=RA+RB; a fault leaves RA and memory unchanged; RS is read before
             * RA is replaced by EA, so RS=RA stores the old RA. */
            if (!ra) return GC_UNSUPPORTED;
            const uint32_t address=r->gpr[ra]+r->gpr[rb];
            const int stored=mem_write32(m,address,r->gpr[rt]);
            if (stored==GC_MEM32_FAULT) return GC_MEMORY_FAULT;
            r->gpr[ra]=address;
            if (stored==GC_MEM32_SCHEDULER_RECHECK) { r->pc=next; return GC_STEP_SCHEDULER_RECHECK; }
            break;
        }
        if (family && (word & UINT32_C(0x7ff))==(40u << 1)) {
            /* subf rD,rA,rB is rB-rA; the mask refuses OE and Rc (no XER, no CR1). */
            r->gpr[rt]=r->gpr[rb]-r->gpr[ra];
            break;
        }
        if (family && (word & UINT32_C(0x7ff))==(444u << 1)) {
            /* or rA,rS,rB: the destination is the rA slot and the source the rS slot. */
            r->gpr[ra]=r->gpr[rt] | r->gpr[rb];
            break;
        }
        if (family && (word & UINT32_C(0x03e007ff))==(32u << 1)) {
            /* cmpl: CR0 only (crfD=0), L=0, reserved bits zero; unsigned compare, SO stays zero. */
            const uint32_t a=r->gpr[ra], b=r->gpr[rb];
            const uint32_t condition=a < b ? 8u : (a > b ? 4u : 2u);
            r->cr=(r->cr & UINT32_C(0x0fffffff)) | (condition << 28);
            break;
        }
        /* Barriers retire as no-ops only as these exact words; every reserved bit refuses. */
        if (family && (word==UINT32_C(0x7c0004ac) || word==UINT32_C(0x7c0006ac))) break;
        if (family && (word & UINT32_C(0x03e007ff))==(86u << 1)) {
            /* dcbf: no cache model; the EA must be mapped for one byte, otherwise it faults. */
            if (mem_probe(m,base+r->gpr[rb])) return GC_MEMORY_FAULT;
            break;
        }
        if ((word & UINT32_C(0x7ff)) == (266u << 1)) {
            r->gpr[rt] = r->gpr[ra] + r->gpr[rb]; break;
        }
        /* Exact SPR8 moves; reserved/Rc bits are part of the mask. */
        if (family &&
            (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0802a6)) {
            r->gpr[rt]=m->lr; break;
        }
        if (family &&
            (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0803a6)) {
            m->lr=r->gpr[rt]; break;
        }
        if (family &&
            (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0903a6)) {
            m->ctr=r->gpr[rt]; break;
        }
        if (intr && (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0000a6)) {
            /* mfmsr rD: rD is the only free field; the stored MSR always satisfies the storable invariant. */
            r->gpr[rt]=m->intr.msr;
            break;
        }
        if (intr &&
            ((word & UINT32_C(0xfc0007ff))==UINT32_C(0x7c0002a6) || (word & UINT32_C(0xfc0007ff))==UINT32_C(0x7c0003a6))) {
            /* mfspr (XO 339) and mtspr (XO 467) of SPR 26 (SRR0) and 27 (SRR1) only; rD or rS is free and every
             * other bit is pinned. The split field holds the low five bits of the number in the rA slot and the
             * high five in the rB slot. mtspr stores all 32 bits raw (the refusal of refused bits happens only at
             * rfi). This test comes before the time-base block, which refuses every other number itself.
             * SPR 22 (the decrementer) rides the same exact masks: mfspr returns the closed form at the time base
             * before this instruction (the same pre-instruction rule as the time-base read), mtspr is refused
             * with no mutation when the source has the sign bit set, else settles and re-anchors at that time
             * base (m->ticks is not yet advanced for this instruction). */
            const unsigned number=ra | (rb << 5);
            if (number==GC_SPR_DEC) {
                const uint64_t tb=m->ticks / GC_TICKS_PER_TIMEBASE;
                if ((word & UINT32_C(0x7ff))==(339u << 1)) r->gpr[rt]=intr_dec_read(&m->intr,tb);
                else if (!intr_dec_write(&m->intr,tb,r->gpr[rt])) return GC_UNSUPPORTED;
                break;
            }
            if (number==26u || number==27u) {
                uint32_t *const reg_ref = number==26u ? &m->intr.srr0 : &m->intr.srr1;
                if ((word & UINT32_C(0x7ff))==(339u << 1)) r->gpr[rt]=*reg_ref;
                else *reg_ref=r->gpr[rt];
                break;
            }
        }
        if (m->timed &&
            ((word & UINT32_C(0xfc0007ff))==UINT32_C(0x7c0002a6) ||
             (word & UINT32_C(0xfc0007ff))==UINT32_C(0x7c0002e6))) {
            /* Time-base reads only: mfspr (XO 339) and mftb (XO 371) with TBR 268 (TBL) or 269 (TBU);
             * rD is free and every other bit is pinned. The low five bits of the register number sit
             * in the rA slot. The value is the time base as it stood before this instruction. */
            const unsigned number=ra | (rb << 5);
            const uint64_t timebase=m->ticks / GC_TICKS_PER_TIMEBASE;
            if (number==268u) r->gpr[rt]=(uint32_t)timebase;
            else if (number==269u) r->gpr[rt]=(uint32_t)(timebase >> 32);
            else return GC_UNSUPPORTED;
            break;
        }
        if (intr && (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c000124)) {
            /* mtmsr rS: rS is the only free field. A source naming any refused bit is refused before any
             * mutation; otherwise reserved bits read as zero and only the storable bits are kept. */
            if (r->gpr[rt] & GC_MSR_REFUSED) return GC_UNSUPPORTED;
            m->intr.msr=r->gpr[rt] & GC_MSR_STORABLE;
            break;
        }
        return GC_UNSUPPORTED;
    case 19:
        if (intr && word==UINT32_C(0x4c000064)) {
            /* rfi: refused before any mutation when SRR1 names a refused bit. */
            if (!intr_rfi(&m->intr,&next)) return GC_UNSUPPORTED;
            break;
        }
        if (!family) return GC_UNSUPPORTED;
        if (word==UINT32_C(0x4e800020)) { next=m->lr & ~UINT32_C(3); break; }
        /* Conditional bclr: BO 12 (branch when CR bit BI is set, CTR untouched), reserved and BH zero,
         * LK zero; BI is the only free field (bits 11-15). Every other BO, BH, LK or XO stays refused. */
        if ((word & ~UINT32_C(0x001f0000))!=UINT32_C(0x4d800020)) return GC_UNSUPPORTED;
        if ((r->cr >> (31u - ra)) & 1u) next=m->lr & ~UINT32_C(3);
        break;
    case 32:
    case 36:
    case 37: {
        if (op==37 && (!family || !ra)) return GC_UNSUPPORTED;
        uint32_t address = base + signed_immediate(word);
        if (op == 32) {
            uint32_t value;
            if (mem_read32(m, address, &value)) return GC_MEMORY_FAULT;
            r->gpr[rt] = value;
        } else {
            const int stored=mem_write32(m,address,r->gpr[rt]);
            if (stored==GC_MEM32_FAULT) return GC_MEMORY_FAULT;
            if (op==37) r->gpr[ra]=address;
            if (stored==GC_MEM32_SCHEDULER_RECHECK) { r->pc=next; return GC_STEP_SCHEDULER_RECHECK; }
        }
        break;
    }
    case 28: {
        /* andi. always records CR0 (SO stays zero); the unsigned 16-bit immediate clears the
         * high half of the result, so LT cannot occur. */
        if (!family) return GC_UNSUPPORTED;
        const uint32_t result=r->gpr[rt] & (word & UINT32_C(0xffff));
        r->gpr[ra]=result;
        r->cr=(r->cr & UINT32_C(0x0fffffff)) | ((result ? 4u : 2u) << 28);
        break;
    }
    case 38:
    case 44: {
        /* stb/sth: refuse, then EA, then access; a fault leaves every register unchanged. */
        if (!family) return GC_UNSUPPORTED;
        const uint32_t address = base + signed_immediate(word);
        if (op==38 ? mem_write8(m,address,r->gpr[rt]) : mem_write16(m,address,r->gpr[rt]))
            return GC_MEMORY_FAULT;
        break;
    }
    case 40: {
        /* lhz: zero-extended halfword; refuse, then EA, then access, then destination. */
        if (!family) return GC_UNSUPPORTED;
        uint32_t value;
        if (mem_read16(m, base + signed_immediate(word), &value)) return GC_MEMORY_FAULT;
        r->gpr[rt] = value;
        break;
    }
    case 11: {
        /* Only CR0, reserved bit zero, and L=0; XER/SO stays zero. */
        if (word & UINT32_C(0x03e00000)) return GC_UNSUPPORTED;
        uint32_t a = r->gpr[ra] ^ UINT32_C(0x80000000);
        uint32_t b = signed_immediate(word) ^ UINT32_C(0x80000000);
        uint32_t condition = a < b ? 8u : (a > b ? 4u : 2u);
        r->cr = (r->cr & UINT32_C(0x0fffffff)) | (condition << 28);
        break;
    }
    case 10: {
        if (!family || (word & UINT32_C(0x03e00000)))
            return GC_UNSUPPORTED;
        const uint32_t a=r->gpr[ra];
        const uint32_t b=word & UINT32_C(0xffff);
        const uint32_t condition=a < b ? 8u : (a > b ? 4u : 2u);
        r->cr=(r->cr & UINT32_C(0x0fffffff)) | (condition << 28);
        break;
    }
    case 18: {
        if ((word & 2u) || ((word & 1u) && !family)) return GC_UNSUPPORTED;
        uint32_t displacement = word & UINT32_C(0x03fffffc);
        if (displacement & UINT32_C(0x02000000)) displacement |= UINT32_C(0xfc000000);
        next = r->pc + displacement;
        if (word & 1u) m->lr=r->pc+4u;
        break;
    }
    case 16: {
        if (family && rt==16u) {
            if (word & 3u) return GC_UNSUPPORTED;
            const uint32_t ctr=m->ctr-1u;
            m->ctr=ctr;
            if (ctr!=0) {
                uint32_t displacement=word & UINT32_C(0xfffc);
                if (displacement & UINT32_C(0x8000)) displacement |= UINT32_C(0xffff0000);
                next=r->pc+displacement;
            }
            break;
        }
        if ((word & 3u) || (rt != 4u && rt != 12u)) return GC_UNSUPPORTED;
        unsigned condition = (r->cr >> (31u - ra)) & 1u;
        if (condition == (rt == 12u)) {
            uint32_t displacement = word & UINT32_C(0xfffc);
            if (displacement & UINT32_C(0x8000)) displacement |= UINT32_C(0xffff0000);
            next = r->pc + displacement;
        }
        break;
    }
    default: return GC_UNSUPPORTED;
    }
    r->pc = next;
    return GC_BUDGET_EXHAUSTED; /* Successful instruction, caller counts retirement. */
}
/* Latch the picture of the field that just ended (parity is the pre-flip parity, at the boundary's own
 * tick). The registers are read live here (project-defined: a fourth deviation beside the timing
 * registers' next-field-start rule). A blank frame stores the flag and its geometry only; the bytes of
 * a flagged blank are synthesized by gc_read_video, so the buffer is never read beyond what was
 * written. The helper proved base + extent <= ram_size in uint64_t, so the copy cannot leave the RAM.
 * field-end snapshot, not tear-accurate: a later guest write never alters a latched frame. */
static GC_NOINLINE void video_latch(gc_machine *m, unsigned parity, uint64_t at) {
    gc_vi_scan scan;
    vi_scan_geometry(&m->vi, parity, m->ram_size, &scan);
    m->video_info = (gc_video_info){(uint32_t)sizeof(gc_video_info), scan.blank ? GC_VIDEO_BLANK : 0u,
        GC_VIDEO_YUYV422, scan.width, scan.height, scan.stride_bytes, scan.required_bytes, parity, m->vi.fields, at};
    if (!scan.blank)
        for (uint32_t row = 0; row < scan.height; ++row)
            memcpy(m->video + (size_t)row * scan.stride_bytes,
                   m->ram + scan.base + (uint64_t)row * scan.step, scan.stride_bytes);
    m->video_valid = 1;
}
/* Exception entry (external or decrementer) retires nothing and leaves the clock alone.
 * interrupt.h pins the zero-tick cost used by the scheduler's bounds. */
static GC_NOINLINE void deliver_exception(gc_machine *m, uint32_t vector) {
    m->registers.pc = intr_enter(&m->intr, m->registers.pc, vector);
}
/* The delivery check of the interrupt instantiation, in the locked order after the capability: EE; then the external
 * level, which is the private test line first and only when the stored PI mask is nonzero the device lines
 * intersected with it (a zero mask, the reset state, costs one test); then the decrementer inside intr_select. */
static GC_ALWAYS_INLINE int external_level(const gc_machine *m) {
    int external = m->intr.line;
    if (!external && m->intr.pi_mask) external = (pi_device_bits(m) & m->intr.pi_mask) != 0;
    return external;
}
static GC_ALWAYS_INLINE uint32_t pending_vector(gc_machine *m) {
    gc_intr *s = &m->intr;
    if (!(s->msr & GC_MSR_EE)) return 0;
    return intr_select(s, m->ticks / GC_TICKS_PER_TIMEBASE, external_level(m));
}
/* The per-instruction slice loop, specialized on the interrupt capability. It is an always-inline body that
 * gc_advance instantiates twice with a constant `intr`, selected once per call from the machine's capability
 * byte: the legacy instantiation (intr == 0) has no delivery test in front of the fetch and no interrupt-only
 * decode form in step, because a legacy profile must not pay per instruction for a feature it does not have
 * (the pre-registered hot-loop rule measured that cost; see 20-BENCH.md). Two step() call sites exist now, one
 * per instantiation. Delivery point, before the fetch, in the locked order: capability here (the constant),
 * then EE, then the sources by priority inside intr_pending. A call that ends exactly before delivery leaves
 * pc at the instruction preceding entry (delivery happens at the first fetch of the next call), and nothing
 * is delivered in a terminal state (the loop test). */
static GC_ALWAYS_INLINE void run_slice(gc_machine *m, gc_progress *progress, uint32_t end, const int intr) {
    while (progress->retired < end && m->terminal == GC_BUDGET_EXHAUSTED) {
        if (m->profile==GC_PROFILE_SYNTHETIC && m->registers.pc == GC_COMPLETION_PC) { m->terminal = GC_COMPLETE; break; }
        if (intr) {
            const uint32_t vector = pending_vector(m);
            if (vector) deliver_exception(m, vector);
        }
        uint32_t pc = m->registers.pc;
        uint32_t word;
        if ((pc & 3u) || !mapped(m,pc, 4)) {
            if (fetch_slow(m, pc, &word)) { m->terminal = GC_FETCH_FAULT; break; }
        } else word = read_word(m->ram + (pc - m->ram_base));
        const int result = step(m, word, intr);
        if (result != GC_BUDGET_EXHAUSTED) {
            if (result==GC_STEP_SCHEDULER_RECHECK) {
                ++progress->retired;
                /* The slice limit guarantees room for this retirement. */
                m->ticks += GC_TICKS_PER_RETIRED;
                if (m->profile==GC_PROFILE_SYNTHETIC && m->registers.pc == GC_COMPLETION_PC) m->terminal = GC_COMPLETE;
                break;
            }
            m->terminal = (gc_stop)result; m->fault_instruction = word; break;
        }
        ++progress->retired;
        /* The slice limit guarantees room for every retirement. A refused word adds no time. */
        m->ticks += GC_TICKS_PER_RETIRED;
        if (m->profile==GC_PROFILE_SYNTHETIC && m->registers.pc == GC_COMPLETION_PC) m->terminal = GC_COMPLETE;
    }
}
gc_status gc_advance(gc_machine *m, uint32_t budget, gc_progress *out) {
    if (!m || !out || budget > GC_MAX_BUDGET) return GC_INVALID_ARGUMENT;
    gc_progress progress = {GC_BUDGET_EXHAUSTED, 0, m->registers.pc, 0};
    if (!budget) { *out = progress; return GC_OK; }
    const int intr = m->has_intr;
    /* A slice ends at the instruction that reaches the next device deadline, or at the budget.
     * Instructions observe devices as of their start ticks. After a slice, settle AI compare,
     * capture the scheduled audio block, and then process the VI and SI boundary. */
    while (progress.retired < budget && m->terminal == GC_BUDGET_EXHAUSTED) {
        uint32_t work = budget - progress.retired;
        if (m->timed) {
            uint64_t deadline = m->vi.next_tick_valid ? m->vi.next_tick : UINT64_MAX;
            if(m->audio) {
                ai_settle(&m->ai,m->ticks);
                uint64_t ai_deadline=ai_next_compare_deadline(&m->ai,m->ticks);
                if(ai_deadline<deadline)deadline=ai_deadline;
                if(m->ai.dma_due_valid&&m->ai.dma_due<deadline)deadline=m->ai.dma_due;
            }
            const uint64_t room = deadline > m->ticks ? deadline - m->ticks : 0;
            if (room < (uint64_t)work * GC_TICKS_PER_RETIRED)
                work = (uint32_t)((room + GC_TICKS_PER_RETIRED - 1u) / GC_TICKS_PER_RETIRED);
        }
        /* Reaching a device can round up to an instruction boundary. The clock limit
         * rounds down so even that last instruction must fit in full. */
        const uint64_t clock_room = UINT64_MAX - m->ticks;
        if (clock_room < (uint64_t)work * GC_TICKS_PER_RETIRED)
            work = (uint32_t)(clock_room / GC_TICKS_PER_RETIRED);
        const uint32_t end = progress.retired + work;
        if (intr) run_slice(m, &progress, end, 1);
        else run_slice(m, &progress, end, 0);
#ifdef GC_TEST_ALLOCATIONS
        if(m->profile==GC_PROFILE_HOMEBREW_AUDIO)++m->ai_scheduler_slices;
#endif
#ifdef GC_TEST_ALLOCATIONS
        const uint64_t prior_compare_events=m->ai.compare_events;
#endif
        if(m->audio) {
            ai_settle(&m->ai,m->ticks);
#ifdef GC_TEST_ALLOCATIONS
            if(m->ai.compare_events!=prior_compare_events&&m->ai_scheduler_order_len<sizeof(m->ai_scheduler_order)) {
                if (m->profile == GC_PROFILE_HOMEBREW_AUDIO)
                    m->ai_scheduler_order[m->ai_scheduler_order_len++]=GC_TEST_AI_COMPARE_EVENT;
            }
#endif
            if(m->ai.dma_due_valid&&m->ai.dma_due<=m->ticks) {
                const uint64_t due=m->ai.dma_due;
                const uint32_t period=m->ai.dma_scheduled_period;
                const uint32_t kind=ai_dma_event(&m->ai,m->ram,m->ram_size);
                audio_append(m->audio,due,period,kind,m->ai.pcm);
#ifdef GC_TEST_ALLOCATIONS
                if(m->profile==GC_PROFILE_HOMEBREW_AUDIO&&m->ai_scheduler_order_len<sizeof(m->ai_scheduler_order))
                    m->ai_scheduler_order[m->ai_scheduler_order_len++]=GC_TEST_AI_DMA_EVENT;
#endif
            }
        }
        if (m->timed && m->vi.next_tick_valid && m->ticks >= m->vi.next_tick) {
            /* The boundary tick and the parity of the field that is ending are read before the call (the
             * parity flips and next_tick advances inside); the latch runs in this call, before the
             * guest's next instruction, and only when a field ended. */
            const uint64_t at = m->vi.next_tick;
            const unsigned parity = m->vi.parity;
#ifdef GC_TEST_ALLOCATIONS
            if(m->profile==GC_PROFILE_HOMEBREW_AUDIO&&m->ai_scheduler_order_len<sizeof(m->ai_scheduler_order))
                m->ai_scheduler_order[m->ai_scheduler_order_len++]=GC_TEST_AI_VI_EVENT;
#endif
            const int field_ended = vi_boundary(&m->vi);
            /* The poll schedule rides the same boundary (no second deadline): after the VI step, with the boundary's
             * own tick, before the guest's next instruction. */
            if (m->input) si_boundary(&m->si, &m->si_host, m->vi.half_line, field_ended, at);
            /* A synchronous GX store in the retiring slice has already committed its RAM copy. */
            if (field_ended && m->video) video_latch(m, parity, at);
        }
        if (m->terminal == GC_BUDGET_EXHAUSTED && UINT64_MAX - m->ticks < GC_TICKS_PER_RETIRED)
            m->terminal = GC_CLOCK_EXHAUSTED;
    }
    progress.pc = m->registers.pc;
    progress.stop = m->terminal;
    progress.instruction = m->fault_instruction;
    *out = progress;
    return GC_OK;
}
gc_status gc_read_registers(const gc_machine *m, gc_registers *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out = m->registers;
    return GC_OK;
}
gc_status gc_read_control_registers(const gc_machine *m, gc_control_registers *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out=(gc_control_registers){m->lr}; return GC_OK;
}
gc_status gc_read_count_registers(const gc_machine *m, gc_count_registers *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out=(gc_count_registers){m->ctr}; return GC_OK;
}
/* Refusal order: NULL arguments, then the capability (before out->struct_size is read, so
 * an uninitialised output is never inspected), then the caller-set size. */
gc_status gc_read_guest_time(const gc_machine *m, gc_guest_time *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    gc_status status=gc_require_capabilities(m,GC_CAP_GUEST_TIME);
    if (status!=GC_OK) return status;
    if (out->struct_size<sizeof(gc_guest_time)) return GC_INVALID_ARGUMENT;
    *out=(gc_guest_time){(uint32_t)sizeof(gc_guest_time),GC_TICKS_PER_SECOND,GC_TICKS_PER_RETIRED,
        GC_TIME_MODEL_VERSION,m->ticks,m->ticks / GC_TICKS_PER_TIMEBASE};
    return GC_OK;
}
/* Refusal order shared by both video calls: NULL arguments, the capability (before info->struct_size is
 * read, so an uninitialised output is never inspected), the exact caller-set size, then no frame. */
static gc_status video_gate(const gc_machine *m, const gc_video_info *info) {
    if (!m || !info) return GC_INVALID_ARGUMENT;
    gc_status status=gc_require_capabilities(m,GC_CAP_VIDEO);
    if (status!=GC_OK) return status;
    if (info->struct_size!=sizeof(gc_video_info)) return GC_INVALID_ARGUMENT;
    return m->video_valid ? GC_OK : GC_NO_FRAME;
}
gc_status gc_query_video(const gc_machine *m, gc_video_info *info) {
    gc_status status=video_gate(m,info);
    if (status!=GC_OK) return status;
    *info=m->video_info;
    return GC_OK;
}
/* After the shared gate: cap != 0 with a NULL buffer is invalid (a NULL buffer with cap 0 is legal), a
 * buffer smaller than required_bytes writes only *info (the one status that does) and no pixel, otherwise
 * *info and exactly required_bytes bytes are written. The copy is skipped when required_bytes is 0. */
gc_status gc_read_video(const gc_machine *m, gc_video_info *info, void *buf, size_t cap) {
    gc_status status=video_gate(m,info);
    if (status!=GC_OK) return status;
    if (cap!=0 && !buf) return GC_INVALID_ARGUMENT;
    const uint32_t need=m->video_info.required_bytes;
    *info=m->video_info;
    if (cap<need) return GC_BUFFER_TOO_SMALL;
    if (need) {
        if (m->video_info.flags & GC_VIDEO_BLANK) memset(buf,0,need);
        else memcpy(buf,m->video,need);
    }
    return GC_OK;
}
gc_status gc_query_audio(const gc_machine *m, gc_audio_info *info) {
    if (!m || !info) return GC_INVALID_ARGUMENT;
    gc_status status=gc_require_capabilities(m,GC_CAP_AUDIO);
    if (status!=GC_OK) return status;
    if (info->struct_size!=sizeof(*info)) return GC_INVALID_ARGUMENT;
    const gc_audio_ring *ring=m->audio;
    *info=(gc_audio_info){sizeof(*info),GC_AUDIO_CAPACITY_FRAMES,ring->generation,
                         audio_oldest(ring),ring->end_serial,m->ai.dma_refusals};
    return GC_OK;
}
gc_status gc_read_audio(const gc_machine *m, gc_audio_cursor cursor, gc_audio_read_info *info,
                        int16_t *samples, size_t capacity_frames) {
    if (!m || !info) return GC_INVALID_ARGUMENT;
    gc_status status=gc_require_capabilities(m,GC_CAP_AUDIO);
    if (status!=GC_OK) return status;
    if (info->struct_size!=sizeof(*info)) return GC_INVALID_ARGUMENT;
    const gc_audio_ring *ring=m->audio;
    if ((capacity_frames && !samples) || cursor.generation!=ring->generation || cursor.serial>ring->end_serial)
        return GC_INVALID_ARGUMENT;

    const uint64_t oldest=audio_oldest(ring);
    const uint64_t start=cursor.serial<oldest ? oldest : cursor.serial;
    const size_t available=(size_t)(ring->end_serial-start);
    const size_t limit=capacity_frames<available ? capacity_frames : available;
    gc_audio_read_info result={.struct_size=sizeof(result), .next_serial=start, .lost_frames=start-cursor.serial};
    if (limit) {
        const gc_audio_frame *first=audio_frame(ring,start);
        result.source_kind=first->source_kind;
        result.rate_numerator=GC_TICKS_PER_SECOND;
        result.ticks_per_frame=first->period;
        result.first_frame_serial=start;
        result.first_frame_tick=first->tick;
        uint64_t previous_tick=first->tick;
        for (size_t i=0;i<limit;++i) {
            const gc_audio_frame *frame=audio_frame(ring,start+i);
            if (i && (frame->period!=first->period || frame->source_kind!=first->source_kind ||
                      frame->tick<previous_tick || frame->tick-previous_tick!=first->period)) break;
            samples[2u*i]=frame->left;
            samples[2u*i+1u]=frame->right;
            previous_tick=frame->tick;
            ++result.frames_read;
        }
        result.next_serial+=result.frames_read;
    }
    *info=result;
    return GC_OK;
}
/* Refusal order of the pad calls: NULL arguments, the capability (before the caller-set struct_size is read, so an
 * uninitialised struct is never inspected), the exact size, the port, then the value fields. One commit after the
 * last check; a refusal changes nothing. */
gc_status gc_set_pad_port(gc_machine *m, uint32_t port, const gc_pad_port *pad) {
    if (!m || !pad) return GC_INVALID_ARGUMENT;
    gc_status status=gc_require_capabilities(m,GC_CAP_INPUT);
    if (status!=GC_OK) return status;
    if (pad->struct_size!=sizeof(gc_pad_port) || port>=GC_PAD_PORTS || pad->flags!=0 || pad->reserved!=0 ||
        pad->device>GC_PAD_STANDARD || (pad->buttons & ~GC_PAD_BUTTON_MASK)) return GC_INVALID_ARGUMENT;
    const uint8_t axes[6]={(uint8_t)((int)pad->stick_x+128),(uint8_t)((int)pad->stick_y+128),
                           (uint8_t)((int)pad->c_x+128),(uint8_t)((int)pad->c_y+128),pad->trigger_l,pad->trigger_r};
    si_host_set(&m->si,&m->si_host,port,pad->device,pad->buttons,axes,m->ticks);
    return GC_OK;
}
gc_status gc_read_pad_output(const gc_machine *m, uint32_t port, gc_pad_output *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    gc_status status=gc_require_capabilities(m,GC_CAP_INPUT);
    if (status!=GC_OK) return status;
    if (out->struct_size!=sizeof(gc_pad_output) || port>=GC_PAD_PORTS) return GC_INVALID_ARGUMENT;
    *out=(gc_pad_output){(uint32_t)sizeof(gc_pad_output),m->si.motor[port],m->si.generation[port],0,m->si.change_tick[port]};
    return GC_OK;
}
/* Refusal order: NULL arguments, the capability (before out->struct_size is read, so an uninitialised output is never inspected),
 * then the exact size. Const: the decrementer is read through a settled copy at the current time base, so nothing is latched or
 * moved in the machine; the cause is derived from the device state and the external level is the one the delivery check uses. */
gc_status gc_read_interrupt_state(const gc_machine *m, gc_interrupt_state *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    gc_status status=gc_require_capabilities(m,GC_CAP_INTERRUPT);
    if (status!=GC_OK) return status;
    if (out->struct_size!=sizeof(gc_interrupt_state)) return GC_INVALID_ARGUMENT;
    const uint64_t tb = m->ticks / GC_TICKS_PER_TIMEBASE;
    const gc_intr settled = intr_dec_settled(&m->intr, tb);
    const int external = external_level(m);
    uint32_t pending = (external ? GC_INT_EXTERNAL_PENDING : 0u) | (settled.dec_pending ? GC_INT_DECREMENTER_PENDING : 0u);
    if ((settled.msr & GC_MSR_EE) && pending) pending |= GC_INT_DELIVERABLE;
    *out=(gc_interrupt_state){(uint32_t)sizeof(gc_interrupt_state),0,settled.msr,settled.srr0,settled.srr1,
        intr_dec_read(&settled,tb),GC_PI_CAUSE_BIT16 | pi_device_bits(m),settled.pi_mask,pending,0,
        settled.taken_ext,settled.taken_dec};
    return GC_OK;
}
gc_status gc_read_memory(const gc_machine *m, uint32_t address, void *out, size_t size) {
    if (!m || (size && !out) || !mapped(m,address, size)) return GC_INVALID_ARGUMENT;
    if (size) memcpy(out, m->ram + (address - m->ram_base), size);
    return GC_OK;
}
