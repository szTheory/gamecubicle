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
 * The only external source is the private test line (src/test_int.h); no device raises it. */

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
#define GC_MSR_ENTRY_CLEAR (GC_MSR_POW | GC_MSR_EE | GC_MSR_PR | GC_MSR_FP | GC_MSR_FE0 | GC_MSR_SE | GC_MSR_BE | \
                            GC_MSR_FE1 | GC_MSR_IR | GC_MSR_DR | GC_MSR_PM | GC_MSR_RI)
#define GC_RFI_RESTORE_MASK (GC_MSR_RANGE(16, 23) | GC_MSR_RANGE(25, 27) | GC_MSR_RANGE(30, 31))
/* The external vector at the cached alias of RAM (project-defined: not the manual's IP-selected base). */
#define GC_INT_VECTOR_BASE UINT32_C(0x80000000)
#define GC_INT_OFFSET_EXT UINT32_C(0x500)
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
    /* Reserved for the decrementer plan: value, time-base anchor, request latch and armed flag. Zero and
     * unused here. */
    uint32_t dec_value;
    uint64_t dec_anchor;
    uint8_t dec_pending, dec_armed;
} gc_intr;

/* Reset value: MSR zero (EE clear, project-defined), everything else zero. A whole-struct assignment. */
static inline void intr_reset(gc_intr *s) { *s = (gc_intr){0}; }

/* External exception entry (locked order of the caller: capability, EE, line). SRR0 receives pc, the address
 * of the instruction about to be fetched (the next instruction in program order), SRR1 the MSR under the entry
 * mask, the MSR is cleared under the clear mask. Returns the new pc, the external vector. The line is level
 * triggered and is not cancelled by entry. */
static inline uint32_t intr_enter_external(gc_intr *s, uint32_t pc) {
    s->srr0 = pc;
    s->srr1 = s->msr & GC_SRR1_ENTRY_MASK;
    s->msr &= ~GC_MSR_ENTRY_CLEAR;
    ++s->taken_ext;
    return GC_INT_VECTOR_BASE + GC_INT_OFFSET_EXT;
}

/* Pending-vector selection: the one place the priority order is written. The caller has already tested the
 * interrupt-capable flag (the first of the locked order: capability, EE, then sources in priority order), so
 * this tests EE, then the external line, then the decrementer slot. Returns the vector address of the exception
 * to take before the next fetch, or 0 when none is deliverable; a pure function of the interrupt state. The
 * external line is first (the manual's priority order); the decrementer plan fills the marked slot without
 * touching the call site in gc_advance. */
static inline uint32_t intr_pending(const gc_intr *s) {
    if (!(s->msr & GC_MSR_EE)) return 0;
    if (s->line) return GC_INT_VECTOR_BASE + GC_INT_OFFSET_EXT;
    /* decrementer slot: contributes nothing until the decrementer plan lands */
    return 0;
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
    return h;
}
#endif
