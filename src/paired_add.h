#ifndef GC_PAIRED_ADD_H
#define GC_PAIRED_ADD_H

static inline int paired_add(gc_machine *m, unsigned d, unsigned a, unsigned b) {
    const uint32_t required = (UINT32_C(1) << a) | (UINT32_C(1) << b);
    if ((m->paired_valid & required) != required) return GC_UNSUPPORTED;
    /* Calculate with RN only, then combine exceptions before committing either lane. */
    const uint32_t old = m->fpu.fpscr;
    uint32_t flags = 0, cls = 0;
    int inexact = 0;
    uint64_t result[2];
    for (unsigned lane = 0; lane < 2; ++lane) {
        const uint64_t *source = lane ? m->ps1 : m->fpu.fpr;
        const fpu_sum sum = fpu_add_result(source[a], source[b], 32, 0, old & FPU_RN_BITS);
        result[lane] = sum.bits;
        flags |= sum.raised;
        inexact |= sum.inexact;
        if (!lane) cls = fpu_fprf_class(paired_single_bits(sum.bits), 32);
    }
    int refused;
    const uint32_t fpscr = fpu_fpscr_apply(old, flags, inexact, inexact, cls, &refused);
    if (refused) return GC_UNSUPPORTED;
    m->fpu.fpr[d] = result[0];
    m->ps1[d] = result[1];
    m->paired_valid |= UINT32_C(1) << d;
    m->fpu.fpscr = fpscr;
    return GC_BUDGET_EXHAUSTED;
}

#endif
