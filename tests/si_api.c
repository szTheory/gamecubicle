/* SI-01 public-API checks for the homebrew-si-1 profile: the SI register file at 0xCC006400 behind the
 * input-gated region row, reached by aligned 32-bit accesses only.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through
 * gc_create_homebrew_ex; no producer, generated header or fixture is needed. The encoder macros follow
 * the PowerPC field layouts and share nothing with src/. The two private seams (a host pad store and a
 * state hash, plus a poll instant) come from src/test_si.h and exist only in the allocation-test
 * variant of the library, which this test links without defining its allocation macro.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word
 * ref, a colon and an id, with one tag per id. Each guest word row is a name string followed by a braced word list and is
 * checked as a whole. tools/si_reference.py derives every tagged value and every row from the SI tables
 * (register map, bit fields, write rules) with its own register-level model, never from emulator output;
 * it shares no code with src/ and never runs the emulator. When a derived value and a literal disagree,
 * find which one is wrong from the tables; do not edit either side to match the other. The command lines
 *
 *     python3 -I tools/si_reference.py --check tests/si_api.c
 *     python3 -I tools/si_reference.py --self-test
 *
 * Every rule here is spec-derived, hardware-unverified; this proves rule-following, not hardware accuracy.
 */
#include "gamecubicle/gamecubicle.h"
#include "test_si.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Private allocation-test hooks of the library variant (their header refuses to compile without the
 * allocation macro, so the three prototypes are repeated here). */
int gc_test_alloc_fail_at(unsigned index);
size_t gc_test_alloc_attempts(void);
size_t gc_test_alloc_outstanding(void);

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)
#define TRACE_BASE UINT32_C(0x80002000)
#define WINDOW_BYTES 0x1200u

static unsigned checks;
static const char *active = "si";

/* Capability sums (static per profile) and the address facts of the SI block. */
#define CAPS_SYNTHETIC 7u /* ref:caps_synthetic */
#define CAPS_FLAT 1543u /* ref:caps_flat */
#define CAPS_VI 7719u /* ref:caps_vi */
#define CAPS_SI 7735u /* ref:caps_si */
#define SI_BASE UINT32_C(0xCC006400) /* ref:si_base */
#define VI_BASE UINT32_C(0xCC002000) /* ref:vi_base_addr */
#define OFF_SIPOLL UINT32_C(0x00000030) /* ref:off_sipoll */
#define MASK_SIPOLL UINT32_C(0x03FFFFFF) /* ref:mask_sipoll */

/* Instruction encoders: primary opcode in bits 0-5, the standard D, X and XFX layouts. */
#define OP_D(op, rt, ra, imm) (((uint32_t)(op) << 26) | ((uint32_t)(rt) << 21) | \
                               ((uint32_t)(ra) << 16) | ((uint32_t)(imm) & UINT32_C(0xffff)))
#define LIS(rt, imm) OP_D(15, rt, 0, imm)
#define ORI(ra, rs, imm) OP_D(24, rs, ra, imm)
#define LWZ(rt, ra, d) OP_D(32, rt, ra, d)
#define LHZ(rt, ra, d) OP_D(40, rt, ra, d)
#define STH(rs, ra, d) OP_D(44, rs, ra, d)
#define STB(rs, ra, d) OP_D(38, rs, ra, d)
#define STW(rs, ra, d) OP_D(36, rs, ra, d)
#define STWU(rs, ra, d) OP_D(37, rs, ra, d)
#define CMPWI(ra, imm) OP_D(11, 0, ra, imm)
#define X31(xo, rt, ra, rb) ((UINT32_C(31) << 26) | ((uint32_t)(rt) << 21) | ((uint32_t)(ra) << 16) | \
                             ((uint32_t)(rb) << 11) | ((uint32_t)(xo) << 1))
#define LWZX(rt, ra, rb) X31(23, rt, ra, rb)
#define LWZUX(rt, ra, rb) X31(55, rt, ra, rb)
#define STBX(rs, ra, rb) X31(215, rs, ra, rb)
#define DCBF(ra, rb) X31(86, 0, ra, rb)
#define BLR UINT32_C(0x4e800020)
#define B_SELF UINT32_C(0x48000000)
#define LADDR(rt, a) LIS(rt, (a) >> 16), ORI(rt, rt, (a) & UINT32_C(0xffff))
#define XFX(xo, rt, spr) ((UINT32_C(31) << 26) | ((uint32_t)(rt) << 21) | \
                          (((uint32_t)(spr) & 31u) << 16) | (((uint32_t)(spr) >> 5) << 11) | \
                          ((uint32_t)(xo) << 1))
#define MTLR(rs) XFX(467, rs, 8)
#define MTCTR(rs) XFX(467, rs, 9)

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}
static uint32_t get(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | (uint32_t)p[3];
}

#define IMAGE_BYTES 2048u
#define MAX_WORDS ((IMAGE_BYTES - 256u) / 4u)
/* DOL image of literal words at ENTRY: header (256 bytes, one text section and the entry point)
 * followed by the words. Returns the image size. */
static size_t dol_image(const uint32_t *words, size_t count, uint8_t *bytes) {
    memset(bytes, 0, IMAGE_BYTES);
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4);
    put(bytes + 0xe0, ENTRY);
    return 256 + count * 4;
}

/* Any of the four profiles from literal words: synthetic through gc_create, the rest through the
 * options constructor. */
static int build(const uint32_t *words, size_t count, gc_profile_id profile, gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    if (!count || count > MAX_WORDS) return 0;
    if (profile == GC_PROFILE_SYNTHETIC) {
        uint8_t small[256] = {0};
        if (count > 64) return 0;
        for (size_t i = 0; i < count; ++i) put(small + 4 * i, words[i]);
        return gc_create(small, count * 4, out) == GC_OK;
    }
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, bytes, dol_image(words, count, bytes), out) == GC_OK;
}

static const gc_profile_id all_profiles[] = {GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI,
                                             GC_PROFILE_HOMEBREW_SI};

static const uint8_t axes_a[6] = {0x10, 0x20, 0x30, 0x40, 0x50, 0x60};
static const uint8_t axes_b[6] = {0xFF, 0x00, 0x7F, 0x81, 0xFF, 0x00};

/* Everything a refused access must leave alone: registers (including CR and PC), LR, CTR, the model
 * time where the profile has one, a RAM window and the SI state hash (0 on a profile without input). */
struct snapshot {
    gc_registers registers; uint32_t lr, ctr; uint64_t ticks; uint64_t hash; uint8_t ram[WINDOW_BYTES];
};

static int take_snapshot(gc_machine *m, struct snapshot *s) {
    gc_control_registers lr; gc_count_registers ctr; gc_guest_time t; uint32_t caps;
    CHECK(gc_read_registers(m, &s->registers) == GC_OK && gc_read_control_registers(m, &lr) == GC_OK &&
          gc_read_count_registers(m, &ctr) == GC_OK && gc_query_capabilities(m, &caps) == GC_OK);
    s->lr = lr.lr; s->ctr = ctr.ctr; s->ticks = 0;
    if (caps & GC_CAP_GUEST_TIME) {
        memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK);
        s->ticks = t.ticks;
    }
    s->hash = gc_test_si_state_hash(m);
    CHECK(gc_read_memory(m, TRACE_BASE, s->ram, WINDOW_BYTES) == GC_OK);
    return 0;
}

static int snapshot_equals(gc_machine *m, const struct snapshot *want) {
    static struct snapshot now;
    RUN(take_snapshot(m, &now));
    CHECK(memcmp(&now.registers, &want->registers, sizeof(now.registers)) == 0);
    CHECK(now.lr == want->lr && now.ctr == want->ctr && now.ticks == want->ticks && now.hash == want->hash);
    CHECK(memcmp(now.ram, want->ram, WINDOW_BYTES) == 0);
    return 0;
}

/* The load and store forms a data fault is injected into: r3 holds the data, r4 the base (eight below
 * the target address), r5 the load destination and r6 the index (8), so every form addresses the target
 * and the update forms would visibly change r4. Byte loads are not implemented, so width 1 is stores only. */
static const struct access_form { uint32_t word; unsigned width; } access_forms[] = {
    {LWZ(5, 4, 8), 4}, {LWZX(5, 4, 6), 4}, {LWZUX(5, 4, 6), 4}, {LHZ(5, 4, 8), 2},
    {STW(3, 4, 8), 4}, {STWU(3, 4, 8), 4}, {STH(3, 4, 8), 2}, {STB(3, 4, 8), 1}, {STBX(3, 4, 6), 1},
};

#define POISON_DATA UINT32_C(0xdeadbeef)
#define POISON_DEST UINT32_C(0x0badf00d)

/* A word that must fault, run after a set-up that makes the data, base, destination and index
 * registers, CR, LR and CTR nonzero. With dirty set (homebrew-si-1 only) the set-up also stores into
 * SIPOLL, OUTBUF0 and the first SIBUF word, and the host side stores a pad and polls an empty port, so
 * the SI state hash is far from its reset value. Nothing retires, the stop and word are recorded,
 * everything in the snapshot is unchanged, the fault is sticky, and the same holds after gc_reset. */
static int fault_access(gc_profile_id profile, uint32_t address, uint32_t word, int dirty) {
    uint32_t words[24];
    size_t n = 0;
    const uint32_t head[] = {LADDR(3, POISON_DATA), LADDR(4, address - 8u), LADDR(5, POISON_DEST), ORI(6, 6, 8),
                             MTLR(3), MTCTR(4), CMPWI(3, 0)};
    memcpy(words, head, sizeof(head)); n = COUNT(head);
    if (dirty) {
        const uint32_t more[] = {LADDR(7, SI_BASE), STW(3, 7, OFF_SIPOLL), STW(3, 7, 0), STW(3, 7, 0x80)};
        memcpy(words + n, more, sizeof(more)); n += COUNT(more);
    }
    words[n++] = word;
    const size_t setup = n - 1u;
    const uint32_t pc = ENTRY + 4u * (uint32_t)setup;
    gc_machine *m = NULL; gc_progress p; struct snapshot before, pad_only;
    CHECK(build(words, n, profile, &m));
    if (dirty) CHECK(gc_test_si_set_pad(m, 0, 1, 0x1F7F, axes_a) && gc_test_si_set_pad(m, 2, 1, 0, axes_b));
    RUN(take_snapshot(m, &pad_only));
    for (unsigned round = 0; round < 2; ++round) {
        CHECK(gc_advance(m, (uint32_t)setup, &p) == GC_OK && p.retired == setup && p.stop == GC_BUDGET_EXHAUSTED);
        if (dirty) CHECK(gc_test_si_poll(m, 1));
        if (!round) {
            RUN(take_snapshot(m, &before));
            CHECK(before.registers.cr != 0 && before.lr != 0 && before.ctr != 0 && before.registers.pc == pc);
            CHECK(!dirty || before.hash != pad_only.hash);
        } else {
            RUN(snapshot_equals(m, &before));
        }
        for (unsigned pass = 0; pass < 2; ++pass) {
            CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_MEMORY_FAULT &&
                  p.pc == pc && p.instruction == word);
            RUN(snapshot_equals(m, &before));
        }
        CHECK(gc_reset(m) == GC_OK);
        CHECK(gc_test_si_state_hash(m) == pad_only.hash); /* guest state reset, the host store kept */
    }
    gc_destroy(m);
    return 0;
}

/* An instruction fetch from the target (reached by blr) ends in GC_FETCH_FAULT with instruction 0 and the
 * program counter at the target; nothing else changes. */
static int fetch_fault(gc_profile_id profile, uint32_t target) {
    const uint32_t words[] = {LADDR(3, target), MTLR(3), BLR};
    gc_machine *m = NULL; gc_progress p; struct snapshot before;
    CHECK(build(words, COUNT(words), profile, &m));
    CHECK(gc_advance(m, 4, &p) == GC_OK && p.retired == 4 && p.stop == GC_BUDGET_EXHAUSTED && p.pc == target);
    RUN(take_snapshot(m, &before));
    for (unsigned pass = 0; pass < 2; ++pass) {
        CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_FETCH_FAULT &&
              p.pc == target && p.instruction == 0);
        RUN(snapshot_equals(m, &before));
    }
    gc_destroy(m);
    return 0;
}

/* si_profile_caps: the profile row, its static capability sum, the INPUT requirement and the allocation
 * count (embedded SI state adds none). */
static int si_profile_caps(void) {
    const uint32_t words[] = {B_SELF};
    const uint32_t want[] = {CAPS_SYNTHETIC, CAPS_FLAT, CAPS_VI, CAPS_SI};
    for (size_t i = 0; i < COUNT(all_profiles); ++i) {
        gc_machine *m = NULL; uint32_t caps = 0;
        CHECK(build(words, COUNT(words), all_profiles[i], &m));
        CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == want[i]);
        CHECK(gc_require_capabilities(m, GC_CAP_INPUT) == (all_profiles[i] == GC_PROFILE_HOMEBREW_SI ? GC_OK : GC_UNSUPPORTED_CAPABILITY));
        CHECK(gc_require_capabilities(m, 0) == GC_OK);
        /* The state hash seam is live only where the input flag is set. */
        CHECK((gc_test_si_state_hash(m) != 0) == (all_profiles[i] == GC_PROFILE_HOMEBREW_SI));
        gc_destroy(m);
    }
    CHECK(gc_test_si_state_hash(NULL) == 0);

    gc_machine *m = NULL; gc_profile_info info; gc_progress p;
    CHECK(gc_test_alloc_fail_at(0) == 1);
    CHECK(build(words, COUNT(words), GC_PROFILE_HOMEBREW_SI, &m));
    CHECK(gc_test_alloc_attempts() == 4u); /* the same four attempts as homebrew-vi-1 */
    CHECK(gc_query_profile(m, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW_SI &&
          strcmp(info.name, GC_HOMEBREW_SI_PROFILE) == 0 && strcmp(info.name, "homebrew-si-1") == 0);
    const size_t outstanding = gc_test_alloc_outstanding();
    CHECK(gc_advance(m, 1000, &p) == GC_OK && gc_reset(m) == GC_OK && gc_advance(m, 1000, &p) == GC_OK);
    CHECK(gc_test_alloc_attempts() == 4u && gc_test_alloc_outstanding() == outstanding); /* running allocates nothing */
    gc_destroy(m);
    CHECK(gc_test_alloc_outstanding() == 0);

    /* A failure at each of the four attempts leaves no output and nothing outstanding. */
    for (unsigned at = 1; at <= 4; ++at) {
        m = NULL;
        CHECK(gc_test_alloc_fail_at(at) == 1);
        CHECK(!build(words, COUNT(words), GC_PROFILE_HOMEBREW_SI, &m) && m == NULL);
        CHECK(gc_test_alloc_outstanding() == 0);
    }
    CHECK(gc_test_alloc_fail_at(0) == 1);
    return 0;
}

/* si_region_seam: SIPOLL round-trips on homebrew-si-1 and faults at the same address on homebrew-vi-1
 * with nothing changed, while the video-interface block behaves identically on both profiles. */
static int si_region_seam(void) {
    const uint32_t seam[] = {
        LADDR(3, SI_BASE), LADDR(6, TRACE_BASE), LADDR(4, UINT32_C(0xFFFFFFFF)),
        STW(4, 3, OFF_SIPOLL), LWZ(5, 3, OFF_SIPOLL), STW(5, 6, 0), B_SELF,
    };
    gc_machine *m = NULL; gc_progress p; uint8_t trace[4];
    CHECK(build(seam, COUNT(seam), GC_PROFILE_HOMEBREW_SI, &m));
    CHECK(gc_advance(m, 9, &p) == GC_OK && p.retired == 9 && p.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_memory(m, TRACE_BASE, trace, 4) == GC_OK && get(trace) == MASK_SIPOLL);
    gc_destroy(m);

    /* The same words on homebrew-vi-1: the first SI access faults and nothing moves (the window refuses
     * the SI block without the input flag). */
    struct snapshot before;
    CHECK(build(seam, COUNT(seam), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_advance(m, 6, &p) == GC_OK && p.retired == 6 && p.stop == GC_BUDGET_EXHAUSTED);
    RUN(take_snapshot(m, &before));
    for (unsigned pass = 0; pass < 2; ++pass) {
        CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_MEMORY_FAULT &&
              p.instruction == STW(4, 3, OFF_SIPOLL));
        RUN(snapshot_equals(m, &before));
    }
    gc_destroy(m);
    for (size_t j = 0; j < COUNT(access_forms); ++j) {
        RUN(fault_access(GC_PROFILE_HOMEBREW_VI, SI_BASE, access_forms[j].word, 0));
        RUN(fault_access(GC_PROFILE_HOMEBREW, SI_BASE, access_forms[j].word, 0));
    }
    RUN(fetch_fault(GC_PROFILE_HOMEBREW_VI, SI_BASE));

    /* The VI block: half and word loads and stores, the beam registers included, give the same trace, the
     * same registers and the same model time on both profiles. */
    const uint32_t vi[] = {
        LADDR(3, VI_BASE), LADDR(6, TRACE_BASE), LADDR(4, UINT32_C(0x12345678)),
        LHZ(5, 3, 0x00), STW(5, 6, 0), LWZ(5, 3, 0x00), STW(5, 6, 4),
        STH(4, 3, 0x02), LWZ(5, 3, 0x00), STW(5, 6, 8),
        STW(4, 3, 0x04), LWZ(5, 3, 0x04), STW(5, 6, 12),
        LHZ(5, 3, 0x2C), STW(5, 6, 16), LWZ(5, 3, 0x2C), STW(5, 6, 20), B_SELF,
    };
    uint8_t first[24], second[24];
    struct snapshot a, b;
    for (unsigned side = 0; side < 2; ++side) {
        CHECK(build(vi, COUNT(vi), side ? GC_PROFILE_HOMEBREW_SI : GC_PROFILE_HOMEBREW_VI, &m));
        CHECK(gc_advance(m, COUNT(vi) - 1u, &p) == GC_OK && p.retired == COUNT(vi) - 1u && p.stop == GC_BUDGET_EXHAUSTED);
        CHECK(gc_read_memory(m, TRACE_BASE, side ? second : first, 24) == GC_OK);
        RUN(take_snapshot(m, side ? &b : &a));
        gc_destroy(m);
    }
    CHECK(memcmp(first, second, sizeof(first)) == 0);
    CHECK(memcmp(&a.registers, &b.registers, sizeof(a.registers)) == 0 && a.ticks == b.ticks && a.ticks != 0);
    CHECK(memcmp(a.ram, b.ram, WINDOW_BYTES) == 0);
    return 0;
}


#define SI_SPAN UINT32_C(0x00000100) /* ref:si_span */
#define SI_LAST_WORD_ADDR UINT32_C(0xCC0064FC) /* ref:si_last_word_addr */
#define SI_END_ADDR UINT32_C(0xCC006500) /* ref:si_end_addr */
#define SI_BEFORE_ADDR UINT32_C(0xCC0063FC) /* ref:si_before_addr */
#define SI_HOLE_FIRST_ADDR UINT32_C(0xCC006440) /* ref:si_hole_first_addr */
#define SI_HOLE_LAST_ADDR UINT32_C(0xCC00647C) /* ref:si_hole_last_addr */
#define OFF_SICOMCSR UINT32_C(0x00000034) /* ref:off_sicomcsr */
#define OFF_SISR UINT32_C(0x00000038) /* ref:off_sisr */
#define OFF_SIEXILK UINT32_C(0x0000003C) /* ref:off_siexilk */
#define OFF_SIBUF_FIRST UINT32_C(0x00000080) /* ref:off_sibuf_first */
#define OFF_SIBUF_LAST UINT32_C(0x000000FC) /* ref:off_sibuf_last */
#define SIBUF_WORDS 32u /* ref:sibuf_words */
#define MASK_OUTBUF UINT32_C(0x00FFFFFF) /* ref:mask_outbuf */
#define MASK_SIEXILK UINT32_C(0x80000000) /* ref:mask_siexilk */
#define MASK_COMCSR UINT32_C(0x487F7F06) /* ref:mask_comcsr_writable */

#define SISR_BIT_UNRUN 0u /* ref:sisr_bit_unrun */
#define SISR_BIT_OVRUN 1u /* ref:sisr_bit_ovrun */
#define SISR_BIT_COLL 2u /* ref:sisr_bit_coll */
#define SISR_BIT_NOREP 3u /* ref:sisr_bit_norep */
#define SISR_BIT_WRST 4u /* ref:sisr_bit_wrst */
#define SISR_BIT_RDST 5u /* ref:sisr_bit_rdst */
#define COMCSR_LSB_TCINT 31u /* ref:comcsr_lsb_tcint */
#define COMCSR_LSB_TCINTMSK 30u /* ref:comcsr_lsb_tcintmsk */
#define COMCSR_LSB_COMERR 29u /* ref:comcsr_lsb_comerr */
#define COMCSR_LSB_RDSTINT 28u /* ref:comcsr_lsb_rdstint */
#define COMCSR_LSB_RDSTINTMSK 27u /* ref:comcsr_lsb_rdstintmsk */
#define COMCSR_LSB_OUTLNGTH 16u /* ref:comcsr_lsb_outlngth */
#define COMCSR_LSB_INLNGTH 8u /* ref:comcsr_lsb_inlngth */
#define COMCSR_LSB_CHANNEL 1u /* ref:comcsr_lsb_channel */
#define COMCSR_LSB_TSTART 0u /* ref:comcsr_lsb_tstart */

#define MATRIX_OFFSETS 65u /* ref:matrix_offsets */
#define MATRIX_LOAD_OK 48u /* ref:matrix_load_ok */
#define MATRIX_LOAD_FAULT 17u /* ref:matrix_load_fault */
#define MATRIX_STORE_OK 48u /* ref:matrix_store_ok */
#define MATRIX_STORE_FAULT 17u /* ref:matrix_store_fault */
#define MATRIX_NARROW_FAULTS 195u /* ref:matrix_narrow_faults */
#define MATRIX_MISALIGNED_FAULTS 65u /* ref:matrix_misaligned_faults */
#define MATRIX_TOTAL_FAULTS 294u /* ref:matrix_total_faults */

static const uint32_t off_outbuf[4] = {
    UINT32_C(0x00000000) /* ref:off_outbuf0 */,
    UINT32_C(0x0000000C) /* ref:off_outbuf1 */,
    UINT32_C(0x00000018) /* ref:off_outbuf2 */,
    UINT32_C(0x00000024) /* ref:off_outbuf3 */,
};
static const uint32_t off_inbufh[4] = {
    UINT32_C(0x00000004) /* ref:off_inbufh0 */,
    UINT32_C(0x00000010) /* ref:off_inbufh1 */,
    UINT32_C(0x0000001C) /* ref:off_inbufh2 */,
    UINT32_C(0x00000028) /* ref:off_inbufh3 */,
};
static const uint32_t off_inbufl[4] = {
    UINT32_C(0x00000008) /* ref:off_inbufl0 */,
    UINT32_C(0x00000014) /* ref:off_inbufl1 */,
    UINT32_C(0x00000020) /* ref:off_inbufl2 */,
    UINT32_C(0x0000002C) /* ref:off_inbufl3 */,
};
static const unsigned sisr_shift[4] = {24u /* ref:sisr_shift_ch0 */, 16u /* ref:sisr_shift_ch1 */, 8u /* ref:sisr_shift_ch2 */, 0u /* ref:sisr_shift_ch3 */};

static const uint32_t expect_comcsr_fields[] = {
    UINT32_C(0x487F7F06) /* ref:comcsr_fields_after_mask */,
    UINT32_C(0x487F7F06) /* ref:comcsr_fields_after_ones */,
    UINT32_C(0x00000000) /* ref:comcsr_fields_after_tcint_only */,
    UINT32_C(0x00030804) /* ref:comcsr_fields_after_fields */,
    UINT32_C(0x00000000) /* ref:comcsr_fields_after_zero */,
};
static const uint32_t expect_inbuf_store_ignored[] = {
    UINT32_C(0x00000000) /* ref:inbuf_store_ignored_inbufh0 */,
    UINT32_C(0x00000000) /* ref:inbuf_store_ignored_inbufh1 */,
    UINT32_C(0x00000000) /* ref:inbuf_store_ignored_inbufh2 */,
    UINT32_C(0x00000000) /* ref:inbuf_store_ignored_inbufh3 */,
    UINT32_C(0x00000000) /* ref:inbuf_store_ignored_inbufl0 */,
    UINT32_C(0x00000000) /* ref:inbuf_store_ignored_inbufl1 */,
    UINT32_C(0x00000000) /* ref:inbuf_store_ignored_inbufl2 */,
    UINT32_C(0x00000000) /* ref:inbuf_store_ignored_inbufl3 */,
};
static const uint32_t expect_outbuf_stride[] = {
    UINT32_C(0x00112233) /* ref:outbuf_stride_outbuf0 */,
    UINT32_C(0x00224466) /* ref:outbuf_stride_outbuf1 */,
    UINT32_C(0x00336699) /* ref:outbuf_stride_outbuf2 */,
    UINT32_C(0x004488CC) /* ref:outbuf_stride_outbuf3 */,
};
static const uint32_t expect_reset_reads[] = {
    UINT32_C(0x00000000) /* ref:reset_reads_outbuf0 */,
    UINT32_C(0x00000000) /* ref:reset_reads_outbuf1 */,
    UINT32_C(0x00000000) /* ref:reset_reads_outbuf2 */,
    UINT32_C(0x00000000) /* ref:reset_reads_outbuf3 */,
    UINT32_C(0x00000000) /* ref:reset_reads_inbufh0 */,
    UINT32_C(0x00000000) /* ref:reset_reads_inbufh1 */,
    UINT32_C(0x00000000) /* ref:reset_reads_inbufh2 */,
    UINT32_C(0x00000000) /* ref:reset_reads_inbufh3 */,
    UINT32_C(0x00000000) /* ref:reset_reads_inbufl0 */,
    UINT32_C(0x00000000) /* ref:reset_reads_inbufl1 */,
    UINT32_C(0x00000000) /* ref:reset_reads_inbufl2 */,
    UINT32_C(0x00000000) /* ref:reset_reads_inbufl3 */,
    UINT32_C(0x00000000) /* ref:reset_reads_sipoll */,
    UINT32_C(0x00000000) /* ref:reset_reads_sicomcsr */,
    UINT32_C(0x00000000) /* ref:reset_reads_sisr */,
    UINT32_C(0x00000000) /* ref:reset_reads_siexilk */,
    UINT32_C(0x00000000) /* ref:reset_reads_sibuf0 */,
    UINT32_C(0x00000000) /* ref:reset_reads_sibuf31 */,
};
static const uint32_t expect_rw_ones[] = {
    UINT32_C(0x00FFFFFF) /* ref:rw_ones_outbuf0 */,
    UINT32_C(0x00FFFFFF) /* ref:rw_ones_outbuf1 */,
    UINT32_C(0x00FFFFFF) /* ref:rw_ones_outbuf2 */,
    UINT32_C(0x00FFFFFF) /* ref:rw_ones_outbuf3 */,
    UINT32_C(0x03FFFFFF) /* ref:rw_ones_sipoll */,
    UINT32_C(0x80000000) /* ref:rw_ones_siexilk */,
    UINT32_C(0xFFFFFFFF) /* ref:rw_ones_sibuf0 */,
    UINT32_C(0xFFFFFFFF) /* ref:rw_ones_sibuf31 */,
};
static const uint32_t expect_rw_pattern[] = {
    UINT32_C(0x00C3E1F0) /* ref:rw_pattern_outbuf0 */,
    UINT32_C(0x00C3E1F1) /* ref:rw_pattern_outbuf1 */,
    UINT32_C(0x00C3E1F2) /* ref:rw_pattern_outbuf2 */,
    UINT32_C(0x00C3E1F3) /* ref:rw_pattern_outbuf3 */,
    UINT32_C(0x01C3E1F0) /* ref:rw_pattern_sipoll */,
    UINT32_C(0x00000000) /* ref:rw_pattern_siexilk */,
    UINT32_C(0x01234567) /* ref:rw_pattern_sibuf0 */,
    UINT32_C(0x89ABCDEF) /* ref:rw_pattern_sibuf31 */,
};
static const uint32_t expect_siexilk_bit[] = {
    UINT32_C(0x00000000) /* ref:siexilk_bit_bit0_not_stored */,
    UINT32_C(0x80000000) /* ref:siexilk_bit_bit31_stored */,
    UINT32_C(0x00000000) /* ref:siexilk_bit_cleared */,
};
static const uint32_t expect_sisr_rdst_ro[] = {
    UINT32_C(0x20000000) /* ref:sisr_rdst_ro_rdst_set */,
    UINT32_C(0x20000000) /* ref:sisr_rdst_ro_rdst_survives_store */,
    UINT32_C(0x10000000) /* ref:sisr_rdst_ro_rdstint_set */,
    UINT32_C(0x18000000) /* ref:sisr_rdst_ro_rdstintmsk_stored */,
};
static const uint32_t expect_sisr_w1c[] = {
    UINT32_C(0x00080800) /* ref:sisr_w1c_norep_set */,
    UINT32_C(0x00000000) /* ref:sisr_w1c_comcsr_quiet */,
    UINT32_C(0x00000800) /* ref:sisr_w1c_after_clear_ch1 */,
    UINT32_C(0x00000000) /* ref:sisr_w1c_after_clear_all */,
    UINT32_C(0x00000000) /* ref:sisr_w1c_after_bit31 */,
};

#define VECTOR_WORDS 48u
struct vector {
    const char *name;
    uint32_t words[VECTOR_WORDS];
    unsigned count, seg[2];
    const uint32_t *expect;
    size_t expect_count;
};
static const struct vector vectors[] = {
    /* pre: none; segments: 29 */
    { "comcsr_fields", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80487F, 0x60847F06, 0x90830034, 0x80A30034, 0x90A60000, 0x3C80FFFF, 0x6084FFFE, 0x90830034, 0x80A30034, 0x90A60004, 0x3C808000, 0x60840000, 0x90830034, 0x80A30034, 0x90A60008, 0x3C800003, 0x60840804, 0x90830034, 0x80A30034, 0x90A6000C, 0x3C800000, 0x60840000, 0x90830034, 0x80A30034, 0x90A60010, 0x48000000 },
      30 /* ref:comcsr_fields_words */, { 29 /* ref:comcsr_fields_seg0_words */ },
      expect_comcsr_fields, COUNT(expect_comcsr_fields) },
    /* pre: none; segments: 44 */
    { "inbuf_store_ignored", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80FFFF, 0x6084FFFF, 0x90830004, 0x3C80FFFF, 0x6084FFFF, 0x90830010, 0x3C80FFFF, 0x6084FFFF, 0x9083001C, 0x3C80FFFF, 0x6084FFFF, 0x90830028, 0x3C80FFFF, 0x6084FFFF, 0x90830008, 0x3C80FFFF, 0x6084FFFF, 0x90830014, 0x3C80FFFF, 0x6084FFFF, 0x90830020, 0x3C80FFFF, 0x6084FFFF, 0x9083002C, 0x80A30004, 0x90A60000, 0x80A30010, 0x90A60004, 0x80A3001C, 0x90A60008, 0x80A30028, 0x90A6000C, 0x80A30008, 0x90A60010, 0x80A30014, 0x90A60014, 0x80A30020, 0x90A60018, 0x80A3002C, 0x90A6001C, 0x48000000 },
      45 /* ref:inbuf_store_ignored_words */, { 44 /* ref:inbuf_store_ignored_seg0_words */ },
      expect_inbuf_store_ignored, COUNT(expect_inbuf_store_ignored) },
    /* pre: none; segments: 24 */
    { "outbuf_stride", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C800111, 0x60842233, 0x90830000, 0x3C800122, 0x60844466, 0x9083000C, 0x3C800133, 0x60846699, 0x90830018, 0x3C800144, 0x608488CC, 0x90830024, 0x80A30000, 0x90A60000, 0x80A3000C, 0x90A60004, 0x80A30018, 0x90A60008, 0x80A30024, 0x90A6000C, 0x48000000 },
      25 /* ref:outbuf_stride_words */, { 24 /* ref:outbuf_stride_seg0_words */ },
      expect_outbuf_stride, COUNT(expect_outbuf_stride) },
    /* pre: none; segments: 40 */
    { "reset_reads", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x80A30000, 0x90A60000, 0x80A3000C, 0x90A60004, 0x80A30018, 0x90A60008, 0x80A30024, 0x90A6000C, 0x80A30004, 0x90A60010, 0x80A30010, 0x90A60014, 0x80A3001C, 0x90A60018, 0x80A30028, 0x90A6001C, 0x80A30008, 0x90A60020, 0x80A30014, 0x90A60024, 0x80A30020, 0x90A60028, 0x80A3002C, 0x90A6002C, 0x80A30030, 0x90A60030, 0x80A30034, 0x90A60034, 0x80A30038, 0x90A60038, 0x80A3003C, 0x90A6003C, 0x80A30080, 0x90A60040, 0x80A300FC, 0x90A60044, 0x48000000 },
      41 /* ref:reset_reads_words */, { 40 /* ref:reset_reads_seg0_words */ },
      expect_reset_reads, COUNT(expect_reset_reads) },
    /* pre: none; segments: 44 */
    { "rw_ones", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80FFFF, 0x6084FFFF, 0x90830000, 0x3C80FFFF, 0x6084FFFF, 0x9083000C, 0x3C80FFFF, 0x6084FFFF, 0x90830018, 0x3C80FFFF, 0x6084FFFF, 0x90830024, 0x3C80FFFF, 0x6084FFFF, 0x90830030, 0x3C80FFFF, 0x6084FFFF, 0x9083003C, 0x3C80FFFF, 0x6084FFFF, 0x90830080, 0x3C80FFFF, 0x6084FFFF, 0x908300FC, 0x80A30000, 0x90A60000, 0x80A3000C, 0x90A60004, 0x80A30018, 0x90A60008, 0x80A30024, 0x90A6000C, 0x80A30030, 0x90A60010, 0x80A3003C, 0x90A60014, 0x80A30080, 0x90A60018, 0x80A300FC, 0x90A6001C, 0x48000000 },
      45 /* ref:rw_ones_words */, { 44 /* ref:rw_ones_seg0_words */ },
      expect_rw_ones, COUNT(expect_rw_ones) },
    /* pre: none; segments: 44 */
    { "rw_pattern", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80A5C3, 0x6084E1F0, 0x90830000, 0x3C80A5C3, 0x6084E1F1, 0x9083000C, 0x3C80A5C3, 0x6084E1F2, 0x90830018, 0x3C80A5C3, 0x6084E1F3, 0x90830024, 0x3C80A5C3, 0x6084E1F0, 0x90830030, 0x3C805A3C, 0x60841E0F, 0x9083003C, 0x3C800123, 0x60844567, 0x90830080, 0x3C8089AB, 0x6084CDEF, 0x908300FC, 0x80A30000, 0x90A60000, 0x80A3000C, 0x90A60004, 0x80A30018, 0x90A60008, 0x80A30024, 0x90A6000C, 0x80A30030, 0x90A60010, 0x80A3003C, 0x90A60014, 0x80A30080, 0x90A60018, 0x80A300FC, 0x90A6001C, 0x48000000 },
      45 /* ref:rw_pattern_words */, { 44 /* ref:rw_pattern_seg0_words */ },
      expect_rw_pattern, COUNT(expect_rw_pattern) },
    /* pre: none; segments: 19 */
    { "siexilk_bit", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C800000, 0x60840001, 0x9083003C, 0x80A3003C, 0x90A60000, 0x3C808000, 0x60840000, 0x9083003C, 0x80A3003C, 0x90A60004, 0x3C800000, 0x60840000, 0x9083003C, 0x80A3003C, 0x90A60008, 0x48000000 },
      20 /* ref:siexilk_bit_words */, { 19 /* ref:siexilk_bit_seg0_words */ },
      expect_siexilk_bit, COUNT(expect_siexilk_bit) },
    /* pre: pad,0,store; poll,0; segments: 7,14 */
    { "sisr_rdst_ro", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C800040, 0x60840300, 0x90830000, 0x80A30038, 0x90A60000, 0x3C803F00, 0x60840000, 0x90830038, 0x80A30038, 0x90A60004, 0x80A30034, 0x90A60008, 0x3C800800, 0x60840000, 0x90830034, 0x80A30034, 0x90A6000C, 0x48000000 },
      22 /* ref:sisr_rdst_ro_words */, { 7 /* ref:sisr_rdst_ro_seg0_words */, 14 /* ref:sisr_rdst_ro_seg1_words */ },
      expect_sisr_rdst_ro, COUNT(expect_sisr_rdst_ro) },
    /* pre: poll,1; poll,2; segments: 23 */
    { "sisr_w1c", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x80A30038, 0x90A60000, 0x80A30034, 0x90A60004, 0x3C800008, 0x60840000, 0x90830038, 0x80A30038, 0x90A60008, 0x3C803F3F, 0x60843F3F, 0x90830038, 0x80A30038, 0x90A6000C, 0x3C80FFFF, 0x6084FFFF, 0x90830038, 0x80A30038, 0x90A60010, 0x48000000 },
      24 /* ref:sisr_w1c_words */, { 23 /* ref:sisr_w1c_seg0_words */ },
      expect_sisr_w1c, COUNT(expect_sisr_w1c) },
};


/* Guest programs built here (not rows of the oracle) use the same conventions as the oracle's rows: r3
 * holds the SI block base, r6 the trace base, and a read stores its value at the next trace word. */
struct prog { uint32_t w[420]; size_t n; unsigned slots; };

static void p_emit(struct prog *p, uint32_t word) { p->w[p->n++] = word; }
static void p_prologue(struct prog *p) {
    p_emit(p, LIS(3, SI_BASE >> 16)); p_emit(p, ORI(3, 3, SI_BASE & 0xffffu));
    p_emit(p, LIS(6, TRACE_BASE >> 16)); p_emit(p, ORI(6, 6, TRACE_BASE & 0xffffu));
}
static void p_write(struct prog *p, uint32_t offset, uint32_t value) {
    p_emit(p, LIS(4, value >> 16)); p_emit(p, ORI(4, 4, value & 0xffffu)); p_emit(p, STW(4, 3, offset));
}
static void p_read(struct prog *p, uint32_t offset) {
    p_emit(p, LWZ(5, 3, offset)); p_emit(p, STW(5, 6, 4u * p->slots)); ++p->slots;
}

static const struct vector *find_vector(const char *name) {
    for (size_t i = 0; i < COUNT(vectors); ++i)
        if (strcmp(vectors[i].name, name) == 0) return &vectors[i];
    return NULL;
}

/* The host side of a vector segment (the oracle lists these as the row's pre operations). */
static int host_ops(const char *name, unsigned segment, gc_machine *m) {
    if (strcmp(name, "sisr_w1c") == 0 && segment == 0) {
        CHECK(gc_test_si_poll(m, 1) == 1 && gc_test_si_poll(m, 2) == 1);
    } else if (strcmp(name, "sisr_rdst_ro") == 0) {
        if (segment == 0) CHECK(gc_test_si_set_pad(m, 0, 1, 0x0101, axes_a) == 1);
        else CHECK(gc_test_si_poll(m, 0) == 1);
    }
    return 0;
}

/* One oracle row on a fresh homebrew-si-1 machine: run each segment's retired instructions after its host
 * operations, then compare the whole guest trace with the tagged expectations. The machine is returned
 * for further checks when out is not NULL. */
static int run_vector(const char *name, gc_machine **out) {
    const struct vector *v = find_vector(name);
    gc_machine *m = NULL; gc_progress p; uint8_t trace[4 * 32];
    CHECK(v != NULL && v->count <= VECTOR_WORDS && v->expect_count <= 32u);
    CHECK(build(v->words, v->count, GC_PROFILE_HOMEBREW_SI, &m));
    for (unsigned seg = 0; seg < 2 && v->seg[seg]; ++seg) {
        RUN(host_ops(name, seg, m));
        CHECK(gc_advance(m, v->seg[seg], &p) == GC_OK && p.retired == v->seg[seg] && p.stop == GC_BUDGET_EXHAUSTED);
    }
    CHECK(gc_read_memory(m, TRACE_BASE, trace, 4u * v->expect_count) == GC_OK);
    for (size_t i = 0; i < v->expect_count; ++i) CHECK(get(trace + 4 * i) == v->expect[i]);
    if (out) *out = m; else gc_destroy(m);
    return 0;
}

/* si_register_table: every register row at reset, through the mask and across a reset. The oracle's rows
 * give reset values, all-ones and pattern readback, ignored INBUF stores and the OUTBUF stride; a
 * program of this test then dirties every guest-visible field, resets, and reads again. */
static int si_register_table(void) {
    static const char *const names[] = {"reset_reads", "rw_ones", "rw_pattern", "inbuf_store_ignored", "outbuf_stride"};
    for (size_t i = 0; i < COUNT(names); ++i) RUN(run_vector(names[i], NULL));
    /* The tagged masks agree with the tagged readback values. */
    CHECK(expect_rw_ones[0] == MASK_OUTBUF && expect_rw_ones[3] == MASK_OUTBUF);
    CHECK(expect_rw_ones[4] == MASK_SIPOLL && expect_rw_ones[5] == MASK_SIEXILK && expect_rw_ones[6] == expect_rw_ones[7]);
    CHECK(expect_comcsr_fields[0] == MASK_COMCSR && expect_comcsr_fields[1] == MASK_COMCSR);
    for (size_t i = 0; i < COUNT(expect_comcsr_fields); ++i) CHECK(((expect_comcsr_fields[i] >> COMCSR_LSB_TSTART) & 1u) == 0);

    /* Reads of the 18 reset registers, then zero stores with readback, then poison, in two segments. */
    static struct prog p;
    memset(&p, 0, sizeof(p));
    p_prologue(&p);
    for (unsigned c = 0; c < 4; ++c) p_read(&p, off_outbuf[c]);
    for (unsigned c = 0; c < 4; ++c) p_read(&p, off_inbufh[c]);
    for (unsigned c = 0; c < 4; ++c) p_read(&p, off_inbufl[c]);
    p_read(&p, OFF_SIPOLL); p_read(&p, OFF_SICOMCSR); p_read(&p, OFF_SISR); p_read(&p, OFF_SIEXILK);
    p_read(&p, OFF_SIBUF_FIRST); p_read(&p, OFF_SIBUF_LAST);
    CHECK(p.slots == COUNT(expect_reset_reads));
    const uint32_t zeroed[] = {off_outbuf[0], off_outbuf[1], off_outbuf[2], off_outbuf[3], OFF_SIPOLL, OFF_SIEXILK,
                               OFF_SIBUF_FIRST, OFF_SIBUF_LAST};
    const unsigned zeroed_slot[] = {0, 1, 2, 3, 12, 15, 16, 17}; /* the same registers' indices in the reset trace */
    for (size_t i = 0; i < COUNT(zeroed); ++i) { p_write(&p, zeroed[i], 0); p_read(&p, zeroed[i]); }
    const uint32_t first_segment = (uint32_t)p.n;
    p_write(&p, off_outbuf[0], UINT32_C(0x00400300)); /* a poll command word: command 0x40, mode 3 */
    for (unsigned c = 1; c < 4; ++c) p_write(&p, off_outbuf[c], UINT32_C(0xFFFFFFFF));
    p_write(&p, OFF_SIPOLL, UINT32_C(0xFFFFFFFF)); p_write(&p, OFF_SIEXILK, UINT32_C(0xFFFFFFFF));
    for (unsigned w = 0; w < SIBUF_WORDS; ++w) p_write(&p, OFF_SIBUF_FIRST + 4u * w, UINT32_C(0xA5A5A5A5) ^ w);
    p_write(&p, OFF_SICOMCSR, UINT32_C(0xFFFFFFFE)); p_write(&p, OFF_SISR, UINT32_C(0xFFFFFFFF));
    const uint32_t total = (uint32_t)p.n;
    p_emit(&p, B_SELF);

    gc_machine *m = NULL; gc_progress pr; uint8_t trace[4 * 32];
    CHECK(build(p.w, p.n, GC_PROFILE_HOMEBREW_SI, &m));
    CHECK(gc_test_si_set_pad(m, 0, 1, 0x0101, axes_a) && gc_test_si_set_pad(m, 2, 1, 0x1F7F, axes_b));
    const uint64_t pad_only = gc_test_si_state_hash(m);
    for (unsigned round = 0; round < 2; ++round) {
        CHECK(gc_advance(m, first_segment, &pr) == GC_OK && pr.retired == first_segment && pr.stop == GC_BUDGET_EXHAUSTED);
        CHECK(gc_read_memory(m, TRACE_BASE, trace, 4u * p.slots) == GC_OK);
        for (size_t i = 0; i < COUNT(expect_reset_reads); ++i) CHECK(get(trace + 4 * i) == expect_reset_reads[i]);
        for (size_t i = 0; i < COUNT(zeroed); ++i)
            CHECK(get(trace + 4 * (COUNT(expect_reset_reads) + i)) == expect_reset_reads[zeroed_slot[i]]);
        CHECK(gc_test_si_state_hash(m) == pad_only); /* reads and zero stores leave the reset state */
        CHECK(gc_advance(m, total - first_segment, &pr) == GC_OK && pr.retired == total - first_segment);
        CHECK(gc_test_si_state_hash(m) != pad_only);
        /* Host polls fill the INBUF words and the status bits of every channel kind: delivered, no pad,
         * refused command. */
        for (unsigned c = 0; c < 4; ++c) CHECK(gc_test_si_poll(m, c) == 1);
        const uint64_t dirty = gc_test_si_state_hash(m);
        CHECK(dirty != pad_only);
        CHECK(gc_reset(m) == GC_OK);
        CHECK(gc_test_si_state_hash(m) == pad_only); /* every guest field reset, the host store kept */
    }
    gc_destroy(m);
    return 0;
}

/* One access in a fresh homebrew-si-1 machine after the usual set-up: 1 when it faulted (nothing retired),
 * 0 when it completed, -1 for any other result. */
static int access_outcome(uint32_t address, uint32_t word) {
    const uint32_t words[] = {LADDR(3, POISON_DATA), LADDR(4, address - 8u), LADDR(5, POISON_DEST), ORI(6, 6, 8), word};
    const uint32_t setup = (uint32_t)COUNT(words) - 1u;
    gc_machine *m = NULL; gc_progress p;
    if (!build(words, COUNT(words), GC_PROFILE_HOMEBREW_SI, &m)) return -1;
    if (gc_advance(m, setup, &p) != GC_OK || p.retired != setup) { gc_destroy(m); return -1; }
    const int ok = gc_advance(m, 1, &p) == GC_OK;
    int result = -1;
    if (ok && p.stop == GC_MEMORY_FAULT && p.retired == 0) result = 1;
    else if (ok && p.stop == GC_BUDGET_EXHAUSTED && p.retired == 1) result = 0;
    gc_destroy(m);
    return result;
}

/* Whether a block offset is a register row, from the tagged offsets (not from the library). */
static int register_row(uint32_t offset) {
    for (unsigned c = 0; c < 4; ++c)
        if (offset == off_outbuf[c] || offset == off_inbufh[c] || offset == off_inbufl[c]) return 1;
    return offset == OFF_SIPOLL || offset == OFF_SICOMCSR || offset == OFF_SISR || offset == OFF_SIEXILK ||
           (offset >= OFF_SIBUF_FIRST && offset <= OFF_SIBUF_LAST);
}

/* si_width_matrix: every word offset 0x00..0xFC and the first word past the block, with word load and
 * store, half load and store, byte store and a misaligned word load. Only a word access at a register row
 * completes; the outcome counts equal the oracle's. */
static int si_width_matrix(void) {
    unsigned offsets = 0, load_ok = 0, load_fault = 0, store_ok = 0, store_fault = 0, narrow = 0, misaligned = 0, total = 0;
    for (uint32_t offset = 0; offset <= SI_SPAN; offset += 4u, ++offsets) {
        const uint32_t address = SI_BASE + offset;
        const int row = register_row(offset);
        const int load = access_outcome(address, LWZ(5, 4, 8)), store = access_outcome(address, STW(3, 4, 8));
        CHECK(load >= 0 && store >= 0);
        CHECK(load == !row && store == !row);
        if (load) ++load_fault; else ++load_ok;
        if (store) ++store_fault; else ++store_ok;
        const uint32_t narrow_words[] = {LHZ(5, 4, 8), STH(3, 4, 8), STB(3, 4, 8)};
        for (size_t i = 0; i < COUNT(narrow_words); ++i) {
            const int o = access_outcome(address, narrow_words[i]);
            CHECK(o == 1);
            narrow += (unsigned)o;
        }
        const int mis = access_outcome(address + 1u, LWZ(5, 4, 8));
        CHECK(mis == 1);
        misaligned += (unsigned)mis;
        CHECK(access_outcome(address + 2u, STW(3, 4, 8)) == 1); /* a misaligned word store faults too */
    }
    total = load_fault + store_fault + narrow + misaligned;
    CHECK(offsets == MATRIX_OFFSETS && load_ok == MATRIX_LOAD_OK && load_fault == MATRIX_LOAD_FAULT);
    CHECK(store_ok == MATRIX_STORE_OK && store_fault == MATRIX_STORE_FAULT);
    CHECK(narrow == MATRIX_NARROW_FAULTS && misaligned == MATRIX_MISALIGNED_FAULTS && total == MATRIX_TOTAL_FAULTS);
    /* The last register word and the span edge agree with the tagged addresses. */
    CHECK(SI_BASE + OFF_SIBUF_LAST == SI_LAST_WORD_ADDR && SI_BASE + SI_SPAN == SI_END_ADDR);
    CHECK(SI_BASE - 4u == SI_BEFORE_ADDR && SI_BASE + 0x40u == SI_HOLE_FIRST_ADDR && SI_BASE + OFF_SIBUF_FIRST - 4u == SI_HOLE_LAST_ADDR);
    return 0;
}

/* si_fault_postconditions: every faulting combination leaves the registers, PC, LR, CTR, the RAM window,
 * the model time and the SI state hash alone, sticky until reset; the hash seam is not vacuous; seam
 * refusals change nothing. */
static int si_fault_postconditions(void) {
    static const uint32_t word_forms[] = {LWZ(5, 4, 8), LWZX(5, 4, 6), LWZUX(5, 4, 6), STW(3, 4, 8), STWU(3, 4, 8)};
    static const uint32_t narrow_forms[] = {LHZ(5, 4, 8), STH(3, 4, 8), STB(3, 4, 8), STBX(3, 4, 6)};
    uint32_t edges[18];
    size_t n = 0;
    for (uint32_t a = SI_HOLE_FIRST_ADDR; a <= SI_HOLE_LAST_ADDR; a += 4u) edges[n++] = a;
    edges[n++] = SI_END_ADDR;
    edges[n++] = SI_BEFORE_ADDR;
    CHECK(n == COUNT(edges));
    for (size_t i = 0; i < n; ++i)
        for (size_t j = 0; j < COUNT(word_forms); ++j) RUN(fault_access(GC_PROFILE_HOMEBREW_SI, edges[i], word_forms[j], 1));
    const uint32_t reps[] = {SI_BASE, SI_BASE + OFF_SIPOLL, SI_BASE + OFF_SICOMCSR, SI_BASE + OFF_SISR, SI_BASE + OFF_SIEXILK,
                             SI_BASE + OFF_SIBUF_FIRST, SI_LAST_WORD_ADDR, SI_HOLE_FIRST_ADDR, SI_HOLE_LAST_ADDR, SI_END_ADDR};
    for (size_t i = 0; i < COUNT(reps); ++i) {
        for (size_t j = 0; j < COUNT(narrow_forms); ++j) RUN(fault_access(GC_PROFILE_HOMEBREW_SI, reps[i], narrow_forms[j], 1));
        RUN(fault_access(GC_PROFILE_HOMEBREW_SI, reps[i], DCBF(4, 6), 1)); /* dcbf is not a device access */
    }
    const uint32_t aligned_reps[] = {SI_BASE, SI_BASE + OFF_SICOMCSR, SI_BASE + OFF_SIBUF_FIRST, SI_LAST_WORD_ADDR};
    for (size_t i = 0; i < COUNT(aligned_reps); ++i) {
        for (uint32_t skew = 1; skew <= 3u; ++skew) {
            RUN(fault_access(GC_PROFILE_HOMEBREW_SI, aligned_reps[i] + skew, LWZ(5, 4, 8), 1));
            RUN(fault_access(GC_PROFILE_HOMEBREW_SI, aligned_reps[i] + skew, STW(3, 4, 8), 1));
        }
        RUN(fault_access(GC_PROFILE_HOMEBREW_SI, aligned_reps[i] + 1u, LHZ(5, 4, 8), 1));
        RUN(fault_access(GC_PROFILE_HOMEBREW_SI, aligned_reps[i] + 1u, STH(3, 4, 8), 1));
    }
    RUN(fetch_fault(GC_PROFILE_HOMEBREW_SI, SI_BASE));
    RUN(fetch_fault(GC_PROFILE_HOMEBREW_SI, SI_BASE + OFF_SIPOLL));

    /* The hash is not vacuous: a pad store, a poll and a guest store each change it, a repeated identical
     * pad store does not, and a refused seam call leaves it alone. */
    const uint32_t store[] = {LADDR(3, SI_BASE), LADDR(4, UINT32_C(0x00112233)), STW(4, 3, OFF_SIPOLL), B_SELF};
    gc_machine *m = NULL; gc_progress p;
    CHECK(build(store, COUNT(store), GC_PROFILE_HOMEBREW_SI, &m));
    const uint64_t h0 = gc_test_si_state_hash(m);
    CHECK(h0 != 0);
    CHECK(gc_test_si_set_pad(m, 3, 1, 0x1F7F, axes_a) == 1);
    const uint64_t h1 = gc_test_si_state_hash(m);
    CHECK(h1 != h0);
    CHECK(gc_test_si_set_pad(m, 3, 1, 0x1F7F, axes_a) == 1 && gc_test_si_state_hash(m) == h1);
    CHECK(gc_test_si_set_pad(m, 3, 1, 0x1F7F, axes_b) == 1 && gc_test_si_state_hash(m) != h1);
    CHECK(gc_test_si_set_pad(m, 3, 1, 0x1F7F, axes_a) == 1 && gc_test_si_state_hash(m) == h1);
    const uint8_t zero_axes[6] = {0};
    CHECK(gc_test_si_set_pad(m, 3, 0, 0, zero_axes) == 1 && gc_test_si_state_hash(m) != h1); /* device 0 is stored too */
    const uint64_t h2 = gc_test_si_state_hash(m);
    CHECK(gc_test_si_poll(m, 1) == 1 && gc_test_si_state_hash(m) != h2); /* no pad on port 1: a status bit sets */
    const uint64_t h3 = gc_test_si_state_hash(m);
    CHECK(gc_advance(m, 5u, &p) == GC_OK && p.retired == 5u && p.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_test_si_state_hash(m) != h3); /* the guest store of SIPOLL */
    /* Seam refusals: nothing changes and nothing is returned but 0. */
    const uint64_t before = gc_test_si_state_hash(m);
    CHECK(gc_test_si_set_pad(m, 4, 1, 0, axes_a) == 0 && gc_test_si_set_pad(m, UINT32_MAX, 1, 0, axes_a) == 0);
    CHECK(gc_test_si_set_pad(m, 0, 2, 0, axes_a) == 0 && gc_test_si_set_pad(m, 0, UINT32_MAX, 0, axes_a) == 0);
    CHECK(gc_test_si_set_pad(m, 0, 1, 0x0080, axes_a) == 0 && gc_test_si_set_pad(m, 0, 1, 0x2000, axes_a) == 0);
    CHECK(gc_test_si_set_pad(m, 0, 1, 0x1F7F | 0x10000u, axes_a) == 0 && gc_test_si_set_pad(m, 0, 1, UINT32_MAX, axes_a) == 0);
    CHECK(gc_test_si_set_pad(m, 0, 1, 0, NULL) == 0 && gc_test_si_set_pad(NULL, 0, 1, 0, axes_a) == 0);
    CHECK(gc_test_si_poll(m, 4) == 0 && gc_test_si_poll(m, UINT32_MAX) == 0 && gc_test_si_poll(NULL, 0) == 0);
    CHECK(gc_test_si_state_hash(m) == before);
    gc_destroy(m);

    /* The other three profiles have no input flag: the seams refuse and the hash is 0. */
    for (size_t i = 0; i < 3; ++i) {
        CHECK(build(store, 1, all_profiles[i], &m));
        CHECK(gc_test_si_state_hash(m) == 0);
        CHECK(gc_test_si_set_pad(m, 0, 1, 0, axes_a) == 0 && gc_test_si_poll(m, 0) == 0 && gc_test_si_state_hash(m) == 0);
        gc_destroy(m);
    }
    return 0;
}

/* The bit that channel ch's field bit lands on in SISR, from the tagged shifts and bit numbers. */
static uint32_t sisr_bit(unsigned ch, unsigned bit) { return UINT32_C(1) << (sisr_shift[ch] + bit); }

/* si_status_w1c: the oracle's status rows (error bits write-1-clear, status bits ignoring stores, the
 * stored-only interrupt masks, SIEXILK bit 31) and a four-channel program of this test: NOREP, UNRUN and
 * RDST at once, cleared one field at a time, with the ERRLATCH coupling read back through INBUFH. */
static int si_status_w1c(void) {
    static const char *const names[] = {"comcsr_fields", "siexilk_bit", "sisr_w1c", "sisr_rdst_ro"};
    for (size_t i = 0; i < COUNT(names); ++i) RUN(run_vector(names[i], NULL));
    CHECK(expect_sisr_w1c[0] == (sisr_bit(1, SISR_BIT_NOREP) | sisr_bit(2, SISR_BIT_NOREP))); /* the two polled ports */
    CHECK(expect_sisr_rdst_ro[0] == sisr_bit(0, SISR_BIT_RDST) && expect_sisr_rdst_ro[2] == (UINT32_C(1) << COMCSR_LSB_RDSTINT));
    CHECK(expect_sisr_rdst_ro[3] == ((UINT32_C(1) << COMCSR_LSB_RDSTINT) | (UINT32_C(1) << COMCSR_LSB_RDSTINTMSK)));
    CHECK(SISR_BIT_UNRUN < SISR_BIT_OVRUN && SISR_BIT_OVRUN < SISR_BIT_COLL && SISR_BIT_COLL < SISR_BIT_NOREP &&
          SISR_BIT_NOREP < SISR_BIT_WRST && SISR_BIT_WRST < SISR_BIT_RDST);
    CHECK(COMCSR_LSB_TCINT > COMCSR_LSB_TCINTMSK && COMCSR_LSB_COMERR > COMCSR_LSB_RDSTINT && COMCSR_LSB_RDSTINTMSK > COMCSR_LSB_OUTLNGTH &&
          COMCSR_LSB_OUTLNGTH > COMCSR_LSB_INLNGTH && COMCSR_LSB_INLNGTH > COMCSR_LSB_CHANNEL && COMCSR_LSB_CHANNEL > COMCSR_LSB_TSTART);

    /* Ports 0 and 1 have no pad (NOREP), port 2 has a pad and no command (UNRUN), port 3 has a pad and a
     * poll command word written by the guest first (RDST). */
    static struct prog p;
    memset(&p, 0, sizeof(p));
    p_prologue(&p);
    p_write(&p, off_outbuf[3], UINT32_C(0x00400300));
    const uint32_t first_segment = (uint32_t)p.n;
    const uint32_t all_set = sisr_bit(0, SISR_BIT_NOREP) | sisr_bit(1, SISR_BIT_NOREP) | sisr_bit(2, SISR_BIT_UNRUN) |
                             sisr_bit(3, SISR_BIT_RDST);
    const uint32_t errstat_latch = (UINT32_C(1) << 31) | (UINT32_C(1) << 30), errstat_only = UINT32_C(1) << 31;
    p_read(&p, OFF_SISR);                                  /* 0 */
    p_read(&p, off_inbufh[0]);                             /* 1: ERRSTAT and ERRLATCH of the empty port */
    p_write(&p, OFF_SISR, sisr_bit(0, SISR_BIT_NOREP));    /* clear NOREP on port 0 only */
    p_read(&p, OFF_SISR);                                  /* 2 */
    p_read(&p, off_inbufh[0]);                             /* 3: ERRLATCH cleared, ERRSTAT kept */
    p_read(&p, off_inbufh[1]);                             /* 4: port 1 untouched */
    p_write(&p, OFF_SISR, sisr_bit(2, SISR_BIT_UNRUN));
    p_read(&p, OFF_SISR);                                  /* 5 */
    p_write(&p, OFF_SISR, (UINT32_C(1) << (sisr_shift[3] + SISR_BIT_RDST)) | (UINT32_C(1) << (sisr_shift[3] + SISR_BIT_WRST)));
    p_read(&p, OFF_SISR);                                  /* 6: RDST and WRST ignore stores */
    p_write(&p, OFF_SISR, UINT32_C(0xC0000000));          /* bits 31 and 30 are not a channel field */
    p_read(&p, OFF_SISR);                                  /* 7 */
    p_write(&p, OFF_SISR, UINT32_C(0xFFFFFFFF));          /* every field, all six bits */
    p_read(&p, OFF_SISR);                                  /* 8: only RDST of port 3 remains */
    p_read(&p, off_inbufh[1]);                             /* 9: ERRLATCH of port 1 cleared with its NOREP */
    p_read(&p, OFF_SICOMCSR);                              /* 10: RDSTINT status, no TCINT, no COMERR */
    const uint32_t total = (uint32_t)p.n;
    p_emit(&p, B_SELF);
    const uint32_t expect[] = {
        all_set, errstat_latch, all_set & ~sisr_bit(0, SISR_BIT_NOREP), errstat_only, errstat_latch,
        (all_set & ~sisr_bit(0, SISR_BIT_NOREP)) & ~sisr_bit(2, SISR_BIT_UNRUN),
        (all_set & ~sisr_bit(0, SISR_BIT_NOREP)) & ~sisr_bit(2, SISR_BIT_UNRUN),
        (all_set & ~sisr_bit(0, SISR_BIT_NOREP)) & ~sisr_bit(2, SISR_BIT_UNRUN),
        sisr_bit(3, SISR_BIT_RDST), errstat_only, UINT32_C(1) << COMCSR_LSB_RDSTINT,
    };
    gc_machine *m = NULL; gc_progress pr; uint8_t trace[4 * 16];
    CHECK(p.slots == COUNT(expect));
    CHECK(build(p.w, p.n, GC_PROFILE_HOMEBREW_SI, &m));
    CHECK(gc_advance(m, first_segment, &pr) == GC_OK && pr.retired == first_segment);
    CHECK(gc_test_si_set_pad(m, 2, 1, 0x0101, axes_a) && gc_test_si_set_pad(m, 3, 1, 0x1F7F, axes_b));
    for (unsigned c = 0; c < 4; ++c) CHECK(gc_test_si_poll(m, c) == 1);
    CHECK(gc_advance(m, total - first_segment, &pr) == GC_OK && pr.retired == total - first_segment &&
          pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_memory(m, TRACE_BASE, trace, 4u * p.slots) == GC_OK);
    for (size_t i = 0; i < COUNT(expect); ++i) CHECK(get(trace + 4 * i) == expect[i]);
    gc_destroy(m);
    return 0;
}

/* Negative control (enrolled in the canonical gate): the queried capability sum is compared with the tagged
 * sum plus one, a deliberately wrong expectation, so the process must fail with exit status 42 and exactly
 * the marker line on stderr; a harness that reported success here would prove nothing. */
static int wrong_result(void) {
    const uint32_t words[] = {B_SELF};
    gc_machine *m = NULL; uint32_t caps = 0;
    active = "wrong_result";
    CHECK(build(words, COUNT(words), GC_PROFILE_HOMEBREW_SI, &m) && gc_query_capabilities(m, &caps) == GC_OK);
    ++checks;
    if (caps != CAPS_SI + 1u) {
        fprintf(stderr, "EXPECTED_SI_WRONG_RESULT observed=%u expected=%u\n", (unsigned)caps, (unsigned)(CAPS_SI + 1u));
        gc_destroy(m); return 42;
    }
    gc_destroy(m); return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"si_profile_caps", si_profile_caps},
        {"si_region_seam", si_region_seam},
        {"si_register_table", si_register_table},
        {"si_width_matrix", si_width_matrix},
        {"si_fault_postconditions", si_fault_postconditions},
        {"si_status_w1c", si_status_w1c},
    };
    if (argc == 2 && strcmp(argv[1], "--wrong-result") == 0) return wrong_result();
    if (argc != 1) return 2;
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[", ndebug);
    int failed = 0;
    for (size_t i = 0; i < COUNT(tests); ++i) {
        active = tests[i].name; checks = 0;
        int rc = tests[i].run();
        if (rc || !checks) failed = 1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}", i ? "," : "", active, checks, rc ? "failed" : "passed");
    }
    puts("]}");
    return failed;
}
