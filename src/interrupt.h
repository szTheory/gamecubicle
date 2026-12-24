#ifndef GC_INTERRUPT_H
#define GC_INTERRUPT_H
#include "gamecubicle/gamecubicle.h"

/* Interrupt state of homebrew-int-1 (private; all static, no exported symbol). One machine status
 * register, the two exception save registers, the test line and the reserved decrementer slots.
 * Only the external exception vectors in this plan; every other fault stays a sticky terminal stop.
 * Names, masks and rules are project words; the facts follow tools/irq_reference.py (MSR bit
 * numbers, entry and rfi lists), never copied text. Every rule is spec-derived, hardware-unverified:
 * the two manuals behind the oracle describe the 750 family, not the console processor, and this
 * proves rule-following, not hardware accuracy.
 *
 * The external line is the private test line (src/test_int.h) or, when the stored PI mask is nonzero, a device line
 * of the interrupt profile masked by that register: src/machine.c derives the VI and SI levels from the existing device
 * state at the delivery check and the access, never stored and never queued (the only latched request is the
 * decrementer). The decrementer is the one time-driven source: a closed form of the time base (below). */

/* MSR bit numbers follow the manual's table: IBM numbering, bit 0 is the most significant. */
#define GC_MSR_BIT(n) (UINT32_C(1) << (31u - (n)))
/* Bits a through b inclusive (a <= b), IBM numbering. */
#define GC_MSR_RANGE(a, b) ((UINT32_C(0xFFFFFFFF) >> (a)) & (UINT32_C(0xFFFFFFFF) << (31u - (b))))
#define GC_MSR_POW GC_MSR_BIT(13)
#define GC_MSR_ILE GC_MSR_BIT(15)
#define GC_MSR_EE GC_MSR_BIT(16)
#define GC_MSR_PR GC_MSR_BIT(17)
#define GC_MSR_FP GC_MSR_BIT(18)
#define GC_MSR_ME GC_MSR_BIT(19)
#define GC_MSR_FE0 GC_MSR_BIT(20)
#define GC_MSR_SE GC_MSR_BIT(21)
#define GC_MSR_BE GC_MSR_BIT(22)
#define GC_MSR_FE1 GC_MSR_BIT(23)
#define GC_MSR_IP GC_MSR_BIT(25)
#define GC_MSR_IR GC_MSR_BIT(26)
#define GC_MSR_DR GC_MSR_BIT(27)
#define GC_MSR_PM GC_MSR_BIT(29)
#define GC_MSR_RI GC_MSR_BIT(30)
#define GC_MSR_LE GC_MSR_BIT(31)
/* Classes (project-defined). Behavior: EE gates delivery. Stored-inert: kept and read back, no effect.
 * Refused: a store naming any of them is refused before any mutation. Every other bit is reserved and
 * reads as zero. */
#define GC_MSR_BEHAVIOR GC_MSR_EE
#define GC_MSR_INERT (GC_MSR_IR | GC_MSR_DR | GC_MSR_FP | GC_MSR_ME | GC_MSR_FE0 | GC_MSR_FE1 | GC_MSR_PM | GC_MSR_RI)
#define GC_MSR_STORABLE (GC_MSR_BEHAVIOR | GC_MSR_INERT)
#define GC_MSR_REFUSED (GC_MSR_PR | GC_MSR_POW | GC_MSR_SE | GC_MSR_BE | GC_MSR_IP | GC_MSR_ILE | GC_MSR_LE)
/* Entry copies MSR under bit 0, bits 5-9 and bits 16-31 into SRR1; entry clears the cells that are 0 in the
 * external and decrementer rows of the manual's exception table; rfi restores bits 16-23, 25-27 and 30-31.
 * (ILE is a refused bit, so the manual's "LE takes ILE" rule never has an input here.) */
#define GC_SRR1_ENTRY_MASK (GC_MSR_BIT(0) | GC_MSR_RANGE(5, 9) | GC_MSR_RANGE(16, 31))
/* Deviation from 750CL Table 4-7, project-defined and hardware-unverified: the manual clears MSR[FP] on
 * exception entry, but homebrew-fpu-1 preserves it so a handler can execute floating-point forms (the phase's
 * handler fadds test depends on it) and so the frozen model's preserved register matches. The mask below keeps
 * GC_MSR_FP, and intr_enter_preserve clears it only when the caller's preserve_fp is zero, which is every
 * earlier interrupt profile: profiles 4-7 still clear MSR[FP] on entry exactly as before. */
#define GC_MSR_ENTRY_CLEAR (GC_MSR_POW | GC_MSR_EE | GC_MSR_PR | GC_MSR_FP | GC_MSR_FE0 | GC_MSR_SE | GC_MSR_BE | \
                            GC_MSR_FE1 | GC_MSR_IR | GC_MSR_DR | GC_MSR_PM | GC_MSR_RI)
#define GC_RFI_RESTORE_MASK (GC_MSR_RANGE(16, 23) | GC_MSR_RANGE(25, 27) | GC_MSR_RANGE(30, 31))
/* The external vector at the cached alias of RAM (project-defined: not the manual's IP-selected base). */
#define GC_INT_VECTOR_BASE UINT32_C(0x80000000)
#define GC_INT_OFFSET_EXT UINT32_C(0x500)
#define GC_INT_OFFSET_DEC UINT32_C(0x900)
/* Processor-interface rows (project-defined where the research labels say so; see tools/irq_reference.py): the cause
 * register at the block base and the mask register four bytes on, both reached by aligned 32-bit accesses only. The
 * cause reads the SI bit (bit 3) and the VI bit (bit 8) derived from device state plus a project constant bit 16 and
 * ignores stores; the mask stores bits 0 to 13. Bit 16 is outside the mask width, so it never enters the intersection. */
#define GC_PI_BASE UINT32_C(0xCC003000)
#define GC_PI_SPAN 8u
#define GC_PI_CAUSE_SI UINT32_C(0x8)
#define GC_PI_CAUSE_AI UINT32_C(0x20)
#define GC_PI_CAUSE_VI UINT32_C(0x100)
#define GC_PI_CAUSE_BIT16 UINT32_C(0x10000)
#define GC_PI_MASK_WIDTH UINT32_C(0x3FFF)
/* VI offset 0x6C (project-defined, hardware-unverified): a stored 16-bit register of the interrupt profile only, bit 0 kept, reset 0
 * (libogc says 0, Dolphin says 1), no timing effect. Offset 0x6E stays a hole, so a 32-bit access at 0x6C faults. It lives here, not in
 * src/vi.h, so reset, load, the hash and the snapshot cover it with no new seam. */
#define GC_VI_6C_OFFSET 0x6Cu
#define GC_VI_6C_MASK UINT32_C(0x0001)
/* SPR number of the decrementer and its reset and refusal constants (project-defined; B says all zeros at reset). */
#define GC_SPR_DEC 22u
#define GC_DEC_RESET UINT32_C(0xFFFFFFFF)
#define GC_DEC_SIGN UINT32_C(0x80000000)
/* Entry costs zero ticks and retires nothing (project-defined). src/vi.h proves that at most one half-line
 * boundary can fall inside one advance call from the retired-instruction cost alone, with only 24 ticks of
 * slack at the 4096-instruction budget. Entry adds no ticks: even a handful of entry ticks per call (a storm
 * can enter once per retired instruction) would exhaust that 24-tick slack and break the one-boundary-per-call
 * proof, so the constant is pinned here and the proof there stays valid. */
#define GC_INT_ENTRY_TICKS 0u
_Static_assert(GC_INT_ENTRY_TICKS == 0u, "interrupt entry must add no ticks (see the one-boundary assertion in vi.h)");

typedef struct gc_intr {
    uint32_t msr, srr0, srr1;
    uint8_t line;                  /* the test line; level, set only through the private seam */
    uint64_t taken_ext, taken_dec; /* exceptions taken since reset (diagnostic, not guest visible) */
    /* Decrementer, a closed form of the time base: the register read at time base T is dec_value minus
     * (T - dec_anchor) modulo 2^32, so nothing is decremented per instruction. dec_anchor is a time-base count
     * (ticks / 12) taken before the writing instruction. dec_pending is the one latched request. dec_armed is
     * reserved and stays zero. */
    uint32_t dec_value;
    uint64_t dec_anchor;
    uint8_t dec_pending, dec_armed;
    uint32_t pi_mask;              /* the stored PI mask, bits 0 to 13; reset 0 (so no device line can vector before the guest unmasks) */
    uint32_t vi_6c;                /* the stored VI 0x6C register, bit 0 only; reset 0 */
} gc_intr;

/* Reset value: MSR zero (EE clear, project-defined), the decrementer all ones anchored at time base 0 (project-
 * defined, hardware-unverified), the PI mask and the VI 0x6C register zero, everything else zero. A whole-struct assignment. */
static inline void intr_reset(gc_intr *s) { *s = (gc_intr){0}; s->dec_value = GC_DEC_RESET; }

/* Decrementer crossing: the time base at which the register passes from 0 to all ones (bit 0 changing from 0 to
 * 1 signals the request): anchor plus value plus one, in 64-bit arithmetic so nothing wraps. */
static inline uint64_t intr_dec_crossing(const gc_intr *s) { return s->dec_anchor + (uint64_t)s->dec_value + 1u; }
/* Settle at time base `tb`: when the time base has reached the crossing the request latches (one bit, however
 * many crossings passed), and the anchor moves to the last crossing with all ones, advancing by whole 2^32
 * epochs so a stall across one or many epochs still yields exactly one request. Idempotent at one `tb`. */
static inline void intr_dec_settle(gc_intr *s, uint64_t tb) {
    const uint64_t crossing = intr_dec_crossing(s);
    if (tb < crossing) return;
    s->dec_pending = 1;
    s->dec_anchor = crossing + ((tb - crossing) >> 32 << 32);
    s->dec_value = GC_DEC_RESET;
}
/* The register as read at time base `tb` (the time base before the reading instruction): a pure closed form. */
static inline uint32_t intr_dec_read(const gc_intr *s, uint64_t tb) { return s->dec_value - (uint32_t)(tb - s->dec_anchor); }
/* Write the register at time base `tb` (before the writing instruction). Returns 0, with nothing changed, when
 * the value has the sign bit set (mask 0x80000000, IBM bit 0). Deviation, project-defined and hardware-
 * unverified: the manual says such a write signals a request by itself; here it is refused before any mutation.
 * Otherwise the pending request is settled first, then the anchor and value are replaced. A write never clears
 * the latched request. */
static inline int intr_dec_write(gc_intr *s, uint64_t tb, uint32_t value) {
    if (value & GC_DEC_SIGN) return 0;
    intr_dec_settle(s, tb);
    s->dec_anchor = tb;
    s->dec_value = value;
    return 1;
}
/* A settled copy of the whole state at time base `tb`, leaving the original untouched: the hash, the snapshot
 * and the consistency check read this, so two runs that differ only in when settle ran compare equal. */
static inline gc_intr intr_dec_settled(const gc_intr *s, uint64_t tb) {
    gc_intr copy = *s;
    intr_dec_settle(&copy, tb);
    return copy;
}

/* Exception entry (locked order of the caller: capability, EE, sources by priority). `vector` is what
 * intr_pending returned. SRR0 receives pc, the address of the instruction about to be fetched (the next
 * instruction in program order), SRR1 the MSR under the entry mask, the MSR is cleared under the clear mask (the
 * same masks for both vectors), except that GC_MSR_FP is kept when preserve_fp is nonzero (the homebrew-fpu-1
 * deviation above; every earlier profile passes zero). Returns the new pc, the vector. The external line is
 * level triggered and is not cancelled by entry; taking the decrementer exception clears its one latched request. */
static inline uint32_t intr_enter_preserve(gc_intr *s, uint32_t pc, uint32_t vector, int preserve_fp) {
    s->srr0 = pc;
    s->srr1 = s->msr & GC_SRR1_ENTRY_MASK;
    s->msr &= ~(GC_MSR_ENTRY_CLEAR & ~(preserve_fp ? GC_MSR_FP : 0u));
    if (vector == GC_INT_VECTOR_BASE + GC_INT_OFFSET_DEC) { s->dec_pending = 0; ++s->taken_dec; }
    else ++s->taken_ext;
    return vector;
}
/* The earlier profiles' entry point: MSR[FP] is cleared like every other cell of the entry-clear mask. */
static inline uint32_t intr_enter(gc_intr *s, uint32_t pc, uint32_t vector) {
    return intr_enter_preserve(s, pc, vector, 0);
}

/* Pending-vector selection: the one place the priority order is written. The caller has already tested the
 * interrupt-capable flag (the first of the locked order: capability, EE, then sources in priority order). The
 * external level is passed in as computed by the caller (the private test line, or the PI mask applied to the device
 * lines, evaluated only after the EE test); this selects the external vector first, then the decrementer. Returns the
 * vector address of the exception to take before the next fetch, or 0 when none is deliverable. `tb` is the time base
 * before the next fetch. The decrementer is settled only after the external test, so a legacy profile and an EE-clear
 * loop add nothing. The external line is first (the manual's priority order); a held decrementer request stays latched
 * and is taken after the next rfi that restores EE unless the line is asserted again. */
static inline uint32_t intr_select(gc_intr *s, uint64_t tb, int external) {
    if (external) return GC_INT_VECTOR_BASE + GC_INT_OFFSET_EXT;
    intr_dec_settle(s, tb);
    if (s->dec_pending) return GC_INT_VECTOR_BASE + GC_INT_OFFSET_DEC;
    return 0;
}
/* The same with the test line alone as the external level (no device lines): EE test, then the selection. */
static inline uint32_t intr_pending(gc_intr *s, uint64_t tb) {
    if (!(s->msr & GC_MSR_EE)) return 0;
    return intr_select(s, tb, s->line);
}

/* rfi: refused (returns 0, nothing changed) when SRR1 names any refused bit; otherwise the restore bits of
 * the MSR come from SRR1 and *next is SRR0 with the two low bits cleared. */
static inline int intr_rfi(gc_intr *s, uint32_t *next) {
    if (s->srr1 & GC_MSR_REFUSED) return 0;
    s->msr = (s->msr & ~GC_RFI_RESTORE_MASK) | (s->srr1 & GC_RFI_RESTORE_MASK);
    *next = s->srr0 & ~UINT32_C(3);
    return 1;
}

/* FNV-1a-64 over every field, field by field in a fixed order and at explicit width (never over struct
 * bytes). Test seam support. */
static inline uint64_t intr_hash_value(uint64_t h, uint64_t value, unsigned bytes) {
    for (unsigned i = 0; i < bytes; ++i) h = (h ^ ((value >> (8u * i)) & 0xFFu)) * UINT64_C(0x100000001B3);
    return h;
}
static inline uint64_t intr_hash(const gc_intr *s) {
    uint64_t h = UINT64_C(0xCBF29CE484222325);
    h = intr_hash_value(h, s->msr, 4);
    h = intr_hash_value(h, s->srr0, 4);
    h = intr_hash_value(h, s->srr1, 4);
    h = intr_hash_value(h, s->line, 1);
    h = intr_hash_value(h, s->taken_ext, 8);
    h = intr_hash_value(h, s->taken_dec, 8);
    h = intr_hash_value(h, s->dec_value, 4);
    h = intr_hash_value(h, s->dec_anchor, 8);
    h = intr_hash_value(h, s->dec_pending, 1);
    h = intr_hash_value(h, s->dec_armed, 1);
    h = intr_hash_value(h, s->pi_mask, 4);
    h = intr_hash_value(h, s->vi_6c, 4);
    return h;
}
#endif
