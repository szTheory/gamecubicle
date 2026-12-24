#ifndef GC_FPU_EXEC_H
#define GC_FPU_EXEC_H
/* Machine-touching floating-point form executors. Private to machine.c, which includes this
 * header once, after gc_machine and the memory accessors that the executors use, beside
 * src/cpu.h. The integer kernels it calls live in src/fpu.h.
 *
 * Every executor reads m->fpu and commits through fpu_finish, so a refused result leaves the
 * FPR file and FPSCR untouched. The decoder checks the fp flag, MSR[FP] and each form's reserved
 * fields before any executor runs, so a refused or unlisted word never reaches one. The return value
 * is a step() result: GC_BUDGET_EXHAUSTED when the instruction retires, otherwise the stop status
 * (GC_UNSUPPORTED for a refusal). */

/* Write one 4-bit condition-register field, the same shape as cpu.h's set_cr_field. */
static inline void fpu_set_cr_field(gc_machine *m, unsigned field, uint32_t value) {
    const unsigned shift = 28u - 4u * field;
    m->registers.cr = (m->registers.cr & ~(UINT32_C(0xF) << shift)) | ((value & 0xFu) << shift);
}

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

/* fmuls: frA times frC (frB is reserved zero, checked by the decoder). The single form computes on the 64-bit
 * operands, rounds once to binary32, takes the FPRF class from the 32-bit result, then widens exactly. */
static inline int fpu_exec_mul(gc_machine *m, unsigned frt, unsigned fra, unsigned frc, int fmt) {
    const uint64_t a = m->fpu.fpr[fra], c = m->fpu.fpr[frc];
    fpu_val va, vc;
    fpu_unpack(a, 64, &va);
    fpu_unpack(c, 64, &vc);
    if (va.kind == FPU_QNAN || va.kind == FPU_SNAN || vc.kind == FPU_QNAN || vc.kind == FPU_SNAN) {
        const uint64_t ops[2] = {a, c};
        int snan;
        const uint64_t bits = fpu_select_nan(ops, 2, &snan);
        const uint32_t raised = snan ? FPU_VXSNAN : 0u;
        if (fpu_finish(&m->fpu, frt, bits, raised, 0, 0, fpu_fprf_class(bits, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    const int mode = (int)(m->fpu.fpscr & 3u);
    if ((va.kind == FPU_INF && vc.kind == FPU_ZERO) || (va.kind == FPU_ZERO && vc.kind == FPU_INF)) {
        int snan;
        const uint64_t bits = fpu_select_nan(NULL, 0, &snan);
        if (fpu_finish(&m->fpu, frt, bits, FPU_VXIMZ, 0, 0, fpu_fprf_class(bits, 64)))
            return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    if (va.kind == FPU_INF || vc.kind == FPU_INF) {
        const int s = va.sign ^ vc.sign;
        const uint64_t bits = ((uint64_t)(s & 1) << 63) | (UINT64_C(0x7FF) << 52);
        if (fpu_finish(&m->fpu, frt, bits, 0u, 0, 0, fpu_fprf_class(bits, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    int sign, exp;
    fpu_big mag;
    fpu_exact_mul(va.sign, va.mag, va.exp, vc.sign, vc.mag, vc.exp, &sign, &mag, &exp);
    uint32_t raised;
    uint64_t bits = fpu_round_pack(sign, &mag, exp, fmt, mode, &raised);
    const uint32_t cls = fpu_fprf_class(bits, fmt);
    if (fmt == 32) bits = fpu_single_to_double((uint32_t)bits);
    if (fpu_finish(&m->fpu, frt, bits, raised, raised ? 1 : 0, raised ? 1 : 0, cls)) return GC_UNSUPPORTED;
    return GC_BUDGET_EXHAUSTED;
}

/* fdivs: frA divided by frB. The same round-once-to-binary32-then-widen order applies, with the quotient formed
 * by the exact integer long division. */
static inline int fpu_exec_div(gc_machine *m, unsigned frt, unsigned fra, unsigned frb, int fmt) {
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
    const int mode = (int)(m->fpu.fpscr & 3u);
    const int sign = va.sign ^ vb.sign;
    if (va.kind == FPU_INF && vb.kind == FPU_INF) {
        int snan;
        const uint64_t bits = fpu_select_nan(NULL, 0, &snan);
        if (fpu_finish(&m->fpu, frt, bits, FPU_VXIDI, 0, 0, fpu_fprf_class(bits, 64)))
            return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    if (va.kind == FPU_ZERO && vb.kind == FPU_ZERO) {
        int snan;
        const uint64_t bits = fpu_select_nan(NULL, 0, &snan);
        if (fpu_finish(&m->fpu, frt, bits, FPU_VXZDZ, 0, 0, fpu_fprf_class(bits, 64)))
            return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    if (vb.kind == FPU_ZERO) {
        const uint64_t bits = ((uint64_t)(sign & 1) << 63) | (UINT64_C(0x7FF) << 52);
        if (fpu_finish(&m->fpu, frt, bits, FPU_ZX, 0, 0, fpu_fprf_class(bits, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    if (va.kind == FPU_INF) {
        const uint64_t bits = ((uint64_t)(sign & 1) << 63) | (UINT64_C(0x7FF) << 52);
        if (fpu_finish(&m->fpu, frt, bits, 0u, 0, 0, fpu_fprf_class(bits, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    if (vb.kind == FPU_INF || va.kind == FPU_ZERO) {
        const uint64_t bits = (uint64_t)(sign & 1) << 63;
        if (fpu_finish(&m->fpu, frt, bits, 0u, 0, 0, fpu_fprf_class(bits, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    uint32_t raised;
    uint64_t bits = fpu_round_ratio(sign, va.mag, vb.mag, va.exp - vb.exp, fmt, mode, &raised);
    const uint32_t cls = fpu_fprf_class(bits, fmt);
    if (fmt == 32) bits = fpu_single_to_double((uint32_t)bits);
    if (fpu_finish(&m->fpu, frt, bits, raised, raised ? 1 : 0, raised ? 1 : 0, cls)) return GC_UNSUPPORTED;
    return GC_BUDGET_EXHAUSTED;
}

/* The four single fused multiply-add forms. The exact 106-bit product and the addend are summed before the one
 * rounding to binary32, so the result rounds once. negate_product and negate_addend carry the form's sign
 * adjustment: fmadds (0,0), fmsubs (0,1), fnmadds (1,1) and fnmsubs (1,0). The FPRF class is taken from the
 * 32-bit result and the single is widened exactly. Every path commits through fpu_finish. */
static inline int fpu_exec_fma(gc_machine *m, unsigned frt, unsigned fra, unsigned frb, unsigned frc, int fmt,
                               int negate_product, int negate_addend) {
    const uint64_t a = m->fpu.fpr[fra], b = m->fpu.fpr[frb], c = m->fpu.fpr[frc];
    fpu_val va, vb, vc;
    fpu_unpack(a, 64, &va);
    fpu_unpack(b, 64, &vb);
    fpu_unpack(c, 64, &vc);
    if (va.kind == FPU_QNAN || va.kind == FPU_SNAN || vb.kind == FPU_QNAN || vb.kind == FPU_SNAN ||
        vc.kind == FPU_QNAN || vc.kind == FPU_SNAN) {
        const uint64_t ops[3] = {a, b, c};
        int snan;
        const uint64_t bits = fpu_select_nan(ops, 3, &snan);
        const uint32_t raised = snan ? FPU_VXSNAN : 0u;
        if (fpu_finish(&m->fpu, frt, bits, raised, 0, 0, fpu_fprf_class(bits, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    const int mode = (int)(m->fpu.fpscr & 3u);
    const int product_inf = va.kind == FPU_INF || vc.kind == FPU_INF;
    const int product_zero = va.kind == FPU_ZERO || vc.kind == FPU_ZERO;
    if (product_inf && product_zero) {
        int snan;
        const uint64_t bits = fpu_select_nan(NULL, 0, &snan);
        if (fpu_finish(&m->fpu, frt, bits, FPU_VXIMZ, 0, 0, fpu_fprf_class(bits, 64)))
            return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    int product_sign = va.sign ^ vc.sign;
    int addend_sign = vb.sign;
    if (negate_product) product_sign ^= 1;
    if (negate_addend) addend_sign ^= 1;
    if (product_inf || vb.kind == FPU_INF) {
        if (product_inf && vb.kind == FPU_INF && product_sign != addend_sign) {
            int snan;
            const uint64_t bits = fpu_select_nan(NULL, 0, &snan);
            if (fpu_finish(&m->fpu, frt, bits, FPU_VXISI, 0, 0, fpu_fprf_class(bits, 64)))
                return GC_UNSUPPORTED;
            return GC_BUDGET_EXHAUSTED;
        }
        const int s = product_inf ? product_sign : addend_sign;
        const uint64_t bits = ((uint64_t)(s & 1) << 63) | (UINT64_C(0x7FF) << 52);
        if (fpu_finish(&m->fpu, frt, bits, 0u, 0, 0, fpu_fprf_class(bits, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    int psign, pexp;
    fpu_big pmag;
    fpu_exact_mul(va.sign, va.mag, va.exp, vc.sign, vc.mag, vc.exp, &psign, &pmag, &pexp);
    psign ^= negate_product ? 1 : 0;
    int sign, exp;
    fpu_big mag;
    fpu_exact_fma(psign, &pmag, pexp, addend_sign, vb.mag, vb.exp, mode, &sign, &mag, &exp);
    uint32_t raised;
    uint64_t bits = fpu_round_pack(sign, &mag, exp, fmt, mode, &raised);
    const uint32_t cls = fpu_fprf_class(bits, fmt);
    if (fmt == 32) bits = fpu_single_to_double((uint32_t)bits);
    if (fpu_finish(&m->fpu, frt, bits, raised, raised ? 1 : 0, raised ? 1 : 0, cls)) return GC_UNSUPPORTED;
    return GC_BUDGET_EXHAUSTED;
}

/* The X-form bit moves. fneg, fabs, fnabs and fmr rewrite frB's bits with no FPSCR change. */
enum { FPU_MOVE_FMR = 0, FPU_MOVE_FNEG, FPU_MOVE_FABS, FPU_MOVE_FNABS };

/* fsel: frD takes frC exactly when frA is neither NaN nor negative; otherwise it takes frB. A NaN (quiet or
 * signalling), negative zero, negative normal, negative denormal and negative infinity all select frB. No FPSCR
 * bit changes, and the operands are read before the write so a frD alias cannot disturb the selection. */
static inline int fpu_exec_fsel(gc_machine *m, unsigned frt, unsigned fra, unsigned frb, unsigned frc) {
    fpu_val va;
    fpu_unpack(m->fpu.fpr[fra], 64, &va);
    const int choose_c = va.kind != FPU_QNAN && va.kind != FPU_SNAN && va.sign == 0;
    const uint64_t bits = choose_c ? m->fpu.fpr[frc] : m->fpu.fpr[frb];
    m->fpu.fpr[frt] = bits;
    return GC_BUDGET_EXHAUSTED;
}

/* fneg, fabs, fnabs and fmr: a bit rewrite of frB with no FPSCR change. */
static inline int fpu_exec_move(gc_machine *m, unsigned frt, unsigned frb, int kind) {
    const uint64_t src = m->fpu.fpr[frb];
    uint64_t bits;
    if (kind == FPU_MOVE_FNEG) bits = src ^ (UINT64_C(1) << 63);
    else if (kind == FPU_MOVE_FABS) bits = src & ~(UINT64_C(1) << 63);
    else if (kind == FPU_MOVE_FNABS) bits = src | (UINT64_C(1) << 63);
    else bits = src;
    m->fpu.fpr[frt] = bits;
    return GC_BUDGET_EXHAUSTED;
}

/* frsp: round a binary64 operand to binary32 under the current RN mode, take the FPRF class from the 32-bit
 * result, then widen the single exactly. A NaN keeps the top 23 fraction bits, clears the low 29 and sets the
 * quiet bit, raising VXSNAN for a signalling operand. Every path commits through fpu_finish. */
static inline int fpu_exec_frsp(gc_machine *m, unsigned frt, unsigned frb) {
    const uint64_t src = m->fpu.fpr[frb];
    fpu_val v;
    fpu_unpack(src, 64, &v);
    if (v.kind == FPU_QNAN || v.kind == FPU_SNAN) {
        const uint64_t frac = (v.mag & ~((UINT64_C(1) << 29) - 1u)) | (UINT64_C(1) << 51);
        const uint64_t bits = ((uint64_t)(v.sign & 1) << 63) | (UINT64_C(0x7FF) << 52) | frac;
        const uint32_t raised = v.kind == FPU_SNAN ? FPU_VXSNAN : 0u;
        if (fpu_finish(&m->fpu, frt, bits, raised, 0, 0, fpu_fprf_class(bits, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    if (v.kind == FPU_INF || v.kind == FPU_ZERO) {
        if (fpu_finish(&m->fpu, frt, src, 0u, 0, 0, fpu_fprf_class(src, 64))) return GC_UNSUPPORTED;
        return GC_BUDGET_EXHAUSTED;
    }
    const int mode = (int)(m->fpu.fpscr & 3u);
    fpu_big mag;
    fpu_big_set_shifted(&mag, v.mag, 0);
    uint32_t raised;
    uint64_t bits = fpu_round_pack(v.sign, &mag, v.exp, 32, mode, &raised);
    const uint32_t cls = fpu_fprf_class(bits, 32);
    bits = fpu_single_to_double((uint32_t)bits);
    if (fpu_finish(&m->fpu, frt, bits, raised, raised ? 1 : 0, raised ? 1 : 0, cls)) return GC_UNSUPPORTED;
    return GC_BUDGET_EXHAUSTED;
}

/* fctiw and fctiwz: convert to a 32-bit signed integer. fctiw rounds under the current RN mode, fctiwz toward
 * zero. NaN and infinity clamp with VXCVI (VXSNAN too for a signalling NaN); an out-of-range finite value clamps
 * with VXCVI; an inexact value sets XX. FR and FI are set on any of those, and FPRF is left unchanged. The FPR
 * takes the 32-bit pattern zero-extended, and the commit happens only after the enabled-exception check. */
static inline int fpu_exec_fctiw(gc_machine *m, unsigned frt, unsigned frb, int toward_zero) {
    fpu_val v;
    fpu_unpack(m->fpu.fpr[frb], 64, &v);
    const int mode = toward_zero ? FPU_RZ : (int)(m->fpu.fpscr & 3u);
    uint32_t raised = 0;
    int fr = 0, fi = 0;
    int64_t value;
    if (v.kind == FPU_QNAN || v.kind == FPU_SNAN) {
        value = INT32_MIN;
        raised |= FPU_VXCVI;
        if (v.kind == FPU_SNAN) raised |= FPU_VXSNAN;
        fr = fi = 1;
    } else if (v.kind == FPU_INF) {
        value = v.sign ? INT32_MIN : INT32_MAX;
        raised |= FPU_VXCVI;
        fr = fi = 1;
    } else if (v.kind == FPU_ZERO) {
        value = 0;
    } else {
        int inexact;
        value = fpu_to_int(v.sign, v.mag, v.exp, mode, &inexact);
        if (value > INT32_MAX) { value = INT32_MAX; raised |= FPU_VXCVI; fr = fi = 1; }
        else if (value < INT32_MIN) { value = INT32_MIN; raised |= FPU_VXCVI; fr = fi = 1; }
        if (inexact) { raised |= FPU_XX; fr = fi = 1; }
    }
    int refused;
    const uint32_t newv = fpu_fpscr_keep_fprf(m->fpu.fpscr, raised, fr, fi, &refused);
    if (refused) return GC_UNSUPPORTED;
    m->fpu.fpr[frt] = (uint64_t)(uint32_t)value;
    m->fpu.fpscr = newv;
    return GC_BUDGET_EXHAUSTED;
}

/* fcmpo and fcmpu. A signalling NaN sets VXSNAN, and an unordered pair sets VXVC for the ordered form only; the
 * CR field is 1 (unordered). Otherwise the CR field is the CR-ordered LT/GT/EQ nibble and FPSCR's FPCC takes the
 * same 4-bit value at bits 16-19. CR and FPSCR are written only after the enabled-exception check succeeds. */
static inline int fpu_exec_compare(gc_machine *m, unsigned bf, unsigned fra, unsigned frb, int ordered) {
    fpu_val va, vb;
    fpu_unpack(m->fpu.fpr[fra], 64, &va);
    fpu_unpack(m->fpu.fpr[frb], 64, &vb);
    uint32_t raised = 0;
    if (va.kind == FPU_SNAN || vb.kind == FPU_SNAN) raised |= FPU_VXSNAN;
    const int unordered = va.kind == FPU_QNAN || va.kind == FPU_SNAN ||
                          vb.kind == FPU_QNAN || vb.kind == FPU_SNAN;
    uint32_t field;
    if (unordered) {
        if (ordered) raised |= FPU_VXVC;
        field = 1u;
    } else {
        const int order = fpu_compare_values(va.kind, va.sign, va.mag, va.exp,
                                             vb.kind, vb.sign, vb.mag, vb.exp);
        field = (order < 0 ? 8u : 0u) | (order > 0 ? 4u : 0u) | (order == 0 ? 2u : 0u);
    }
    int refused;
    const uint32_t newv = fpu_fpscr_fpcc(m->fpu.fpscr, field, raised, &refused);
    if (refused) return GC_UNSUPPORTED;
    fpu_set_cr_field(m, bf, field);
    m->fpu.fpscr = newv;
    return GC_BUDGET_EXHAUSTED;
}

/* mcrfs: copy the selected 4-bit FPSCR field to CR field bf, then clear the copied exception bits except FEX
 * and VX, which are derived. The CR write and the derived FPSCR are committed together. */
static inline int fpu_exec_mcrfs(gc_machine *m, unsigned bf, unsigned bfa) {
    const unsigned shift = 28u - 4u * bfa;
    const uint32_t field = (m->fpu.fpscr >> shift) & 0xFu;
    const uint32_t clear = (UINT32_C(0xF) << shift) & ~(FPU_FEX | FPU_VX);
    m->fpu.fpscr = fpu_derived_fpscr(m->fpu.fpscr & ~clear);
    fpu_set_cr_field(m, bf, field);
    return GC_BUDGET_EXHAUSTED;
}

/* mffs: copy the whole FPSCR into frD, zero-extended. No status bit changes. */
static inline int fpu_exec_mffs(gc_machine *m, unsigned frt) {
    m->fpu.fpr[frt] = m->fpu.fpscr;
    return GC_BUDGET_EXHAUSTED;
}

/* mtfsf: write the fields selected by FLM from the low 32 bits of frB. FEX and VX are derived and cannot be
 * written; FX is set when a sticky bit goes from 0 to 1. The move always retires, even when the result leaves FEX
 * set. */
static inline int fpu_exec_mtfsf(gc_machine *m, unsigned fm, unsigned frb) {
    const uint32_t source = (uint32_t)(m->fpu.fpr[frb] & UINT64_C(0xFFFFFFFF));
    uint32_t mask = 0;
    for (unsigned i = 0; i < 8u; ++i)
        if ((fm >> (7u - i)) & 1u) mask |= UINT32_C(0xF) << (28u - 4u * i);
    const uint32_t writable = mask & ~(FPU_FEX | FPU_VX);
    const uint32_t old = m->fpu.fpscr;
    uint32_t newv = (old & ~writable) | (source & writable);
    if ((newv & FPU_STICKY) & ~(old & FPU_STICKY)) newv |= FPU_FX;
    m->fpu.fpscr = fpu_derived_fpscr(newv);
    return GC_BUDGET_EXHAUSTED;
}

/* mtfsfi: write one 4-bit field BF with the immediate U. FEX and VX are derived and cannot be written; FX is set
 * on a sticky 0-to-1 transition. The move always retires. */
static inline int fpu_exec_mtfsfi(gc_machine *m, unsigned bf, unsigned u) {
    const unsigned shift = 28u - 4u * bf;
    const uint32_t writable = (UINT32_C(0xF) << shift) & ~(FPU_FEX | FPU_VX);
    const uint32_t old = m->fpu.fpscr;
    uint32_t newv = (old & ~writable) | ((u << shift) & writable);
    if ((newv & FPU_STICKY) & ~(old & FPU_STICKY)) newv |= FPU_FX;
    m->fpu.fpscr = fpu_derived_fpscr(newv);
    return GC_BUDGET_EXHAUSTED;
}

/* mtfsb0/mtfsb1: clear or set one FPSCR bit. Setting a sticky exception bit sets FX; FEX and VX cannot be written
 * explicitly, so a move naming either is a no-op and the derived ORs are recomputed. The move always retires. */
static inline int fpu_exec_mtfsb(gc_machine *m, unsigned bt, int set_bit) {
    if (bt == 1u || bt == 2u) return GC_BUDGET_EXHAUSTED;
    const uint32_t target = UINT32_C(1) << (31u - bt);
    const uint32_t old = m->fpu.fpscr;
    uint32_t newv;
    if (set_bit) {
        newv = old | target;
        if ((target & FPU_STICKY) && !(old & target)) newv |= FPU_FX;
    } else {
        newv = old & ~target;
    }
    m->fpu.fpscr = fpu_derived_fpscr(newv);
    return GC_BUDGET_EXHAUSTED;
}

/* The D-form and indexed single-precision loads. The effective address is computed in 32 bits by the caller;
 * natural 4-byte alignment and the cached-RAM window are checked before any byte or register changes, so a
 * fault leaves the FPR file, the GPR file and memory untouched. The FPU memory policy is cached RAM only,
 * deliberately narrower than the integer word forms: the uncached alias and the interrupt profile's low
 * physical alias fault here, matching the frozen model (semantics-ledger memory_window). The 32-bit pattern
 * is widened exactly; FPSCR is never touched. The update form writes rA only after the access succeeds. */
static inline int fpu_load4(gc_machine *m, unsigned frt, uint32_t address, int update, unsigned ra) {
    if ((address & 3u) || !mapped(m, address, 4u)) return GC_MEMORY_FAULT;
    uint32_t word;
    if (mem_read32(m, address, &word)) return GC_MEMORY_FAULT;
    m->fpu.fpr[frt] = fpu_single_to_double(word);
    paired_scalar_result(m, frt, 1, 0);
    if (update) m->registers.gpr[ra] = address;
    return GC_BUDGET_EXHAUSTED;
}

/* The D-form and indexed single-precision stores. The same alignment/cached-window order applies before any byte
 * changes; the uncached alias and the low physical alias are refused like the loads. The stored word is the
 * truncation toward zero of the binary64 operand; no FPSCR bit is altered. */
static inline int fpu_store4(gc_machine *m, unsigned frt, uint32_t address, int update, unsigned ra) {
    if ((address & 3u) || !mapped(m, address, 4u)) return GC_MEMORY_FAULT;
    const uint32_t word = fpu_double_to_single_truncate(m->fpu.fpr[frt]);
    if (mem_write32(m, address, word)) return GC_MEMORY_FAULT;
    if (update) m->registers.gpr[ra] = address;
    return GC_BUDGET_EXHAUSTED;
}

/* The D-form and indexed 8-byte loads. Natural 8-byte alignment and the cached-RAM window are checked before any
 * byte or register change, so a fault leaves the FPR file, the GPR file and memory untouched. The two big-endian
 * words are assembled into the binary64 operand; FPSCR is never touched. The update form writes rA only after both
 * reads succeed. */
static inline int fpu_load8(gc_machine *m, unsigned frt, uint32_t address, int update, unsigned ra) {
    if ((address & 7u) || !mapped(m, address, 8u)) return GC_MEMORY_FAULT;
    uint32_t hi, lo;
    if (mem_read32(m, address, &hi) || mem_read32(m, address + 4u, &lo)) return GC_MEMORY_FAULT;
    m->fpu.fpr[frt] = ((uint64_t)hi << 32) | lo;
    paired_scalar_result(m, frt, 0, 0);
    if (update) m->registers.gpr[ra] = address;
    return GC_BUDGET_EXHAUSTED;
}

/* The D-form and indexed 8-byte stores. The same alignment/cached-window order applies before any byte changes;
 * the binary64 operand is split across the two big-endian words. No FPSCR bit is altered, and the update form
 * writes rA only after both writes succeed. */
static inline int fpu_store8(gc_machine *m, unsigned frt, uint32_t address, int update, unsigned ra) {
    if ((address & 7u) || !mapped(m, address, 8u)) return GC_MEMORY_FAULT;
    const uint64_t bits = m->fpu.fpr[frt];
    if (mem_write32(m, address, (uint32_t)(bits >> 32)) ||
        mem_write32(m, address + 4u, (uint32_t)bits)) return GC_MEMORY_FAULT;
    if (update) m->registers.gpr[ra] = address;
    return GC_BUDGET_EXHAUSTED;
}

/* stfiwx: store the low 32 bits of the binary64 operand. Natural 4-byte alignment (not 8) and the cached-RAM
 * window are checked before any byte changes, so a fault leaves the FPR file, memory and FPSCR untouched; the
 * form has no update and no FPSCR bit is altered on success. */
static inline int fpu_store_low32(gc_machine *m, unsigned frt, uint32_t address) {
    if ((address & 3u) || !mapped(m, address, 4u)) return GC_MEMORY_FAULT;
    return mem_write32(m, address, (uint32_t)m->fpu.fpr[frt]) ? GC_MEMORY_FAULT : GC_BUDGET_EXHAUSTED;
}

#endif
