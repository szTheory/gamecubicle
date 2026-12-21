#ifndef GC_FPU_EXEC_H
#define GC_FPU_EXEC_H
/* Machine-touching floating-point form executors. Private to machine.c, which includes this
 * header once, after gc_machine and the memory accessors that the executors use, beside
 * src/cpu.h. The integer kernels it calls live in src/fpu.h.
 *
 * Every executor reads m->fpu and commits through fpu_finish, so a refused result leaves the
 * FPR file and FPSCR untouched. The return value is a step() result: GC_BUDGET_EXHAUSTED when
 * the instruction retires, otherwise the stop status (GC_UNSUPPORTED for a refusal). */

/* fadds and fsubs. fmt is 32 for the single forms. The model computes on the binary64 operands,
 * rounds once to the requested format, then widens a single result exactly. */
static inline int fpu_exec_addsub(gc_machine *m, unsigned frt, unsigned fra, unsigned frb, int fmt,
                                  int subtract) {
    const uint64_t a = m->fpu.fpr[fra], b = m->fpu.fpr[frb];
    fpu_val va, vb;
    fpu_unpack(a, 64, &va);
    fpu_unpack(b, 64, &vb);
    if (va.kind == FPU_QNAN || va.kind == FPU_SNAN || vb.kind == FPU_QNAN || vb.kind == FPU_SNAN) {
        const uint64_t ops[2] = {a, b};
        int snan;
        const uint64_t bits = fpu_select_nan(ops, 2, &snan);
        const uint32_t raised = snan ? FPU_VXSNAN : 0u;
        if (fpu_finish(&m->fpu, frt, bits, raised, 0, 0, fpu_fprf_class(bits, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    const int sb = vb.sign ^ (subtract ? 1 : 0);
    const int mode = (int)(m->fpu.fpscr & 3u);
    if (va.kind == FPU_INF || vb.kind == FPU_INF) {
        if (va.kind == FPU_INF && vb.kind == FPU_INF && va.sign != sb) {
            int snan;
            const uint64_t bits = fpu_select_nan(NULL, 0, &snan);
            if (fpu_finish(&m->fpu, frt, bits, FPU_VXISI, 0, 0, fpu_fprf_class(bits, 64)))
                return GC_UNSUPPORTED;
            return GC_BUDGET_EXHAUSTED;
        }
        const uint64_t bits = va.kind == FPU_INF
            ? ((uint64_t)(va.sign & 1) << 63) | (UINT64_C(0x7FF) << 52)
            : ((uint64_t)(sb & 1) << 63) | (UINT64_C(0x7FF) << 52);
        if (fpu_finish(&m->fpu, frt, bits, 0u, 0, 0, fpu_fprf_class(bits, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    int sign, exp;
    fpu_big mag;
    fpu_exact_add(va.sign, va.mag, va.exp, sb, vb.mag, vb.exp, mode, &sign, &mag, &exp);
    uint32_t raised;
    uint64_t bits = fpu_round_pack(sign, &mag, exp, fmt, mode, &raised);
    const uint32_t cls = fpu_fprf_class(bits, fmt);
    if (fmt == 32) bits = fpu_single_to_double((uint32_t)bits);
    if (fpu_finish(&m->fpu, frt, bits, raised, raised ? 1 : 0, raised ? 1 : 0, cls)) return GC_UNSUPPORTED;
    return GC_BUDGET_EXHAUSTED;
}

/* The D-form and indexed single-precision loads. The effective address is computed in 32 bits by the caller;
 * natural 4-byte alignment and the mapped RAM/alias range are checked before any byte or register changes, so a
 * fault leaves the FPR file, the GPR file and memory untouched. The 32-bit pattern is widened exactly; FPSCR is
 * never touched. The update form writes rA only after the access succeeds. */
static inline int fpu_load4(gc_machine *m, unsigned frt, uint32_t address, int update, unsigned ra) {
    if ((address & 3u) || !ram_range(m, address, 4u)) return GC_MEMORY_FAULT;
    uint32_t word;
    if (mem_read32(m, address, &word)) return GC_MEMORY_FAULT;
    m->fpu.fpr[frt] = fpu_single_to_double(word);
    if (update) m->registers.gpr[ra] = address;
    return GC_BUDGET_EXHAUSTED;
}

/* The D-form and indexed single-precision stores. The same alignment/range order applies before any byte changes.
 * The stored word is the truncation toward zero of the binary64 operand; no FPSCR bit is altered. */
static inline int fpu_store4(gc_machine *m, unsigned frt, uint32_t address, int update, unsigned ra) {
    if ((address & 3u) || !ram_range(m, address, 4u)) return GC_MEMORY_FAULT;
    const uint32_t word = fpu_double_to_single_truncate(m->fpu.fpr[frt]);
    if (mem_write32(m, address, word)) return GC_MEMORY_FAULT;
    if (update) m->registers.gpr[ra] = address;
    return GC_BUDGET_EXHAUSTED;
}

#endif
