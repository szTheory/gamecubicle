#ifndef GC_FPU_H
#define GC_FPU_H
/* Private scalar floating-point state and exact-integer kernels of homebrew-fpu-1.
 *
 * The state is embedded in gc_machine, so this header is included before the machine struct.
 * Every kernel is integer-only: the C is bit-exact against the frozen Phase-49 model and never
 * uses host arithmetic. The machine-touching form executors live in src/fpu_exec.h, which is
 * included after the machine struct and the memory accessors.
 *
 * The exact intermediate is a fixed-width unsigned integer (fpu_big). The widest possible exact
 * sum of two binary64 operands has about 2098 significant bits (a 2045-bit exponent gap plus a
 * 53-bit significand). A fused multiply-add is wider still: it aligns a 106-bit exact product
 * whose exponent can be -2148 (the two smallest subnormals) against a 53-bit addend whose
 * exponent can be 971, about 3172 significant bits. 128 32-bit words (4096 bits) hold every case
 * with room to spare. Rounding reads the quotient window, the guard bit and the sticky bit from
 * that integer, exactly as the model compares the remainder with one half of the last kept place. */

#include <stdint.h>

typedef struct gc_fpu {
    uint64_t fpr[32];
    uint32_t fpscr;
} gc_fpu;

/* FPSCR bit masks, counting bit 0 as the most significant bit (IBM numbering). */
#define FPU_BIT(n) (UINT32_C(1) << (31u - (n)))
#define FPU_FX FPU_BIT(0)
#define FPU_FEX FPU_BIT(1)
#define FPU_VX FPU_BIT(2)
#define FPU_OX FPU_BIT(3)
#define FPU_UX FPU_BIT(4)
#define FPU_ZX FPU_BIT(5)
#define FPU_XX FPU_BIT(6)
#define FPU_VXSNAN FPU_BIT(7)
#define FPU_VXISI FPU_BIT(8)
#define FPU_VXIDI FPU_BIT(9)
#define FPU_VXZDZ FPU_BIT(10)
#define FPU_VXIMZ FPU_BIT(11)
#define FPU_VXVC FPU_BIT(12)
#define FPU_FR FPU_BIT(13)
#define FPU_FI FPU_BIT(14)
#define FPU_VXSOFT FPU_BIT(20)
#define FPU_VXSQRT FPU_BIT(21)
#define FPU_VXCVI FPU_BIT(22)
#define FPU_VE FPU_BIT(24)
#define FPU_OE FPU_BIT(25)
#define FPU_UE FPU_BIT(26)
#define FPU_ZE FPU_BIT(27)
#define FPU_XE FPU_BIT(28)
#define FPU_NI FPU_BIT(29)
#define FPU_RN_BITS (FPU_BIT(30) | FPU_BIT(31))
/* The five-bit FPRF class occupies IBM bits 15-19; the compare field (FL/FG/FE/FU) is bits 16-19
 * and the C bit is bit 15. A compare replaces bits 16-19 and preserves C. */
#define FPU_FPRF_MASK (FPU_BIT(15) | FPU_BIT(16) | FPU_BIT(17) | FPU_BIT(18) | FPU_BIT(19))
#define FPU_FPRF_SHIFT 12u
#define FPU_FPCC_SHIFT 12u
#define FPU_FPCC_MASK (UINT32_C(0xF) << FPU_FPCC_SHIFT)
#define FPU_VX_SOURCES (FPU_VXSNAN | FPU_VXISI | FPU_VXIDI | FPU_VXZDZ | FPU_VXIMZ | FPU_VXVC | \
                        FPU_VXSOFT | FPU_VXSQRT | FPU_VXCVI)
#define FPU_STICKY (FPU_VX_SOURCES | FPU_OX | FPU_UX | FPU_ZX | FPU_XX)

enum { FPU_RN = 0, FPU_RZ = 1, FPU_RP = 2, FPU_RM = 3 };

enum { FPU_ZERO, FPU_SUBNORMAL, FPU_NORMAL, FPU_INF, FPU_QNAN, FPU_SNAN };

#define FPU_BIG_WORDS 128u

typedef struct fpu_big { uint32_t w[FPU_BIG_WORDS]; } fpu_big;

typedef struct fpu_val {
    int kind, sign;
    uint64_t mag;
    int exp;
} fpu_val;

static inline void fpu_reset(gc_fpu *f) {
    for (unsigned i = 0; i < 32u; ++i) f->fpr[i] = 0;
    f->fpscr = 0;
}

static inline void fpu_unpack(uint64_t bits, int fmt, fpu_val *v) {
    const unsigned total = fmt == 32 ? 32u : 64u;
    const unsigned fracbits = fmt == 32 ? 23u : 52u;
    const unsigned ebits = fmt == 32 ? 8u : 11u;
    const unsigned efield_max = fmt == 32 ? 255u : 2047u;
    const int emin = fmt == 32 ? -126 : -1022;
    const int bias = fmt == 32 ? 127 : 1023;
    const unsigned sign = (unsigned)((bits >> (total - 1u)) & 1u);
    const unsigned efield = (unsigned)((bits >> fracbits) & ((1u << ebits) - 1u));
    const uint64_t frac = bits & ((UINT64_C(1) << fracbits) - 1u);
    v->sign = (int)sign;
    if (efield == efield_max) {
        if (frac == 0) { v->kind = FPU_INF; v->mag = 0; v->exp = 0; }
        else if (frac & (UINT64_C(1) << (fmt == 32 ? 22 : 51))) {
            v->kind = FPU_QNAN; v->mag = frac; v->exp = 0;
        } else { v->kind = FPU_SNAN; v->mag = frac; v->exp = 0; }
        return;
    }
    if (efield == 0) {
        if (frac == 0) { v->kind = FPU_ZERO; v->mag = 0; v->exp = 0; }
        else { v->kind = FPU_SUBNORMAL; v->mag = frac; v->exp = emin - (int)fracbits; }
        return;
    }
    v->kind = FPU_NORMAL;
    v->mag = (UINT64_C(1) << fracbits) | frac;
    v->exp = (int)efield - bias - (int)fracbits;
}

static inline uint32_t fpu_fprf_class(uint64_t bits, int fmt) {
    fpu_val v;
    fpu_unpack(bits, fmt, &v);
    switch (v.kind) {
    case FPU_QNAN: case FPU_SNAN: return 17u;
    case FPU_INF: return v.sign ? 9u : 5u;
    case FPU_ZERO: return 2u;
    case FPU_SUBNORMAL: return v.sign ? 12u : 6u;
    default: return v.sign ? 8u : 4u;
    }
}

static inline void fpu_big_clear(fpu_big *b) {
    for (unsigned i = 0; i < FPU_BIG_WORDS; ++i) b->w[i] = 0;
}

static inline int fpu_big_zero_p(const fpu_big *b) {
    for (unsigned i = 0; i < FPU_BIG_WORDS; ++i) if (b->w[i]) return 0;
    return 1;
}

/* OR a 32-bit piece into the integer at bit position bitpos. */
static inline void fpu_big_or_word(fpu_big *b, uint32_t value, unsigned bitpos) {
    const unsigned word = bitpos >> 5;
    const unsigned shift = bitpos & 31u;
    if (word < FPU_BIG_WORDS) b->w[word] |= value << shift;
    if (shift && word + 1u < FPU_BIG_WORDS) b->w[word + 1u] |= value >> (32u - shift);
}

/* Set the integer to value << offset (the integer is cleared first). */
static inline void fpu_big_set_shifted(fpu_big *b, uint64_t value, unsigned offset) {
    fpu_big_clear(b);
    fpu_big_or_word(b, (uint32_t)value, offset);
    fpu_big_or_word(b, (uint32_t)(value >> 32), offset + 32u);
}

static inline int fpu_big_cmp(const fpu_big *a, const fpu_big *b) {
    for (int i = (int)FPU_BIG_WORDS - 1; i >= 0; --i)
        if (a->w[i] != b->w[i]) return a->w[i] < b->w[i] ? -1 : 1;
    return 0;
}

static inline void fpu_big_add(fpu_big *out, const fpu_big *a, const fpu_big *b) {
    uint64_t carry = 0;
    for (unsigned i = 0; i < FPU_BIG_WORDS; ++i) {
        const uint64_t sum = (uint64_t)a->w[i] + b->w[i] + carry;
        out->w[i] = (uint32_t)sum;
        carry = sum >> 32;
    }
}

/* out = a - b, requiring a >= b. */
static inline void fpu_big_sub(fpu_big *out, const fpu_big *a, const fpu_big *b) {
    uint64_t borrow = 0;
    for (unsigned i = 0; i < FPU_BIG_WORDS; ++i) {
        const uint64_t diff = (uint64_t)a->w[i] - b->w[i] - borrow;
        out->w[i] = (uint32_t)diff;
        borrow = (diff >> 32) & 1u;
    }
}

static inline int fpu_big_bits(const fpu_big *b) {
    for (int i = (int)FPU_BIG_WORDS - 1; i >= 0; --i) {
        uint32_t x = b->w[i];
        if (!x) continue;
        int n = 0;
        while (!(x & UINT32_C(0x80000000))) { x <<= 1; ++n; }
        return i * 32 + (32 - n);
    }
    return 0;
}

static inline unsigned fpu_big_bit(const fpu_big *b, unsigned i) {
    return (b->w[i >> 5] >> (i & 31u)) & 1u;
}

/* True when any bit strictly below i is set. */
static inline int fpu_big_any_below(const fpu_big *b, unsigned i) {
    const unsigned full = i >> 5;
    const unsigned rem = i & 31u;
    for (unsigned k = 0; k < full && k < FPU_BIG_WORDS; ++k) if (b->w[k]) return 1;
    if (rem && full < FPU_BIG_WORDS && (b->w[full] & ((UINT32_C(1) << rem) - 1u))) return 1;
    return 0;
}

/* The integer's bits [shift, shift+keep) as a value; keep is at most 64. */
static inline uint64_t fpu_big_extract(const fpu_big *b, unsigned shift, unsigned keep) {
    uint64_t q = 0;
    for (unsigned i = 0; i < keep; ++i) q |= (uint64_t)fpu_big_bit(b, shift + i) << i;
    return q;
}

static inline void fpu_big_from_u64(fpu_big *b, uint64_t v) {
    fpu_big_clear(b);
    b->w[0] = (uint32_t)v;
    b->w[1] = (uint32_t)(v >> 32);
}

/* Word k of (b << i). Bits shifted past the top are dropped; callers keep the shift in range. */
static inline uint32_t fpu_big_shifted_word(const fpu_big *b, unsigned i, unsigned k) {
    const unsigned wb = i >> 5, sb = i & 31u;
    if (k < wb) return 0;
    uint32_t v = 0;
    if (k - wb < FPU_BIG_WORDS) v = b->w[k - wb] << sb;
    if (sb && k - wb >= 1u && k - wb - 1u < FPU_BIG_WORDS) v |= b->w[k - wb - 1u] >> (32u - sb);
    return v;
}

/* Compare a with (b << i). */
static inline int fpu_big_cmp_shifted(const fpu_big *a, const fpu_big *b, unsigned i) {
    for (int k = (int)FPU_BIG_WORDS - 1; k >= 0; --k) {
        const uint32_t bv = fpu_big_shifted_word(b, i, (unsigned)k);
        if (a->w[k] != bv) return a->w[k] < bv ? -1 : 1;
    }
    return 0;
}

/* out = a - (b << i), requiring a >= (b << i). */
static inline void fpu_big_sub_shifted(fpu_big *out, const fpu_big *a, const fpu_big *b, unsigned i) {
    uint64_t borrow = 0;
    for (unsigned k = 0; k < FPU_BIG_WORDS; ++k) {
        const uint64_t diff = (uint64_t)a->w[k] - fpu_big_shifted_word(b, i, k) - borrow;
        out->w[k] = (uint32_t)diff;
        borrow = (diff >> 32) & 1u;
    }
}

/* out = in << i; the shift must keep the value inside the fixed width. */
static inline void fpu_big_shift_left(fpu_big *out, const fpu_big *in, unsigned i) {
    const unsigned wb = i >> 5, sb = i & 31u;
    for (int k = (int)FPU_BIG_WORDS - 1; k >= 0; --k) {
        uint32_t v = 0;
        if ((unsigned)k >= wb) {
            v = in->w[(unsigned)k - wb] << sb;
            if (sb && (unsigned)k - wb >= 1u) v |= in->w[(unsigned)k - wb - 1u] >> (32u - sb);
        }
        out->w[k] = v;
    }
}

/* The exact sum (-1)**sign * mag * 2**exp of two finite operands. Zero signs follow IEEE. */
static inline void fpu_exact_add(int sa, uint64_t ma, int ea, int sb, uint64_t mb, int eb, int mode,
                                 int *sign, fpu_big *mag, int *exp) {
    if (ma == 0 && mb == 0) {
        *sign = sa == sb ? sa : (mode == FPU_RM ? 1 : 0);
        fpu_big_clear(mag);
        *exp = 0;
        return;
    }
    if (ma == 0) { *sign = sb; fpu_big_set_shifted(mag, mb, 0); *exp = eb; return; }
    if (mb == 0) { *sign = sa; fpu_big_set_shifted(mag, ma, 0); *exp = ea; return; }
    const int exponent = ea < eb ? ea : eb;
    fpu_big left, right;
    fpu_big_set_shifted(&left, ma, (unsigned)(ea - exponent));
    fpu_big_set_shifted(&right, mb, (unsigned)(eb - exponent));
    *exp = exponent;
    if (sa == sb) {
        fpu_big_add(mag, &left, &right);
        *sign = sa;
        return;
    }
    const int order = fpu_big_cmp(&left, &right);
    if (order == 0) {
        fpu_big_clear(mag);
        *sign = mode == FPU_RM ? 1 : 0;
        *exp = 0;
        return;
    }
    if (order > 0) { fpu_big_sub(mag, &left, &right); *sign = sa; }
    else { fpu_big_sub(mag, &right, &left); *sign = sb; }
}

/* Portable 64x64 -> 128-bit multiply (no __int128): split into 32-bit limbs. */
static inline void fpu_mul64(uint64_t a, uint64_t b, uint64_t *hi, uint64_t *lo) {
    const uint64_t a0 = (uint32_t)a, a1 = a >> 32;
    const uint64_t b0 = (uint32_t)b, b1 = b >> 32;
    const uint64_t p00 = a0 * b0, p01 = a0 * b1, p10 = a1 * b0, p11 = a1 * b1;
    const uint64_t mid = (p00 >> 32) + (uint32_t)p01 + (uint32_t)p10;
    *lo = (mid << 32) | (uint32_t)p00;
    *hi = p11 + (p01 >> 32) + (p10 >> 32) + (mid >> 32);
}

/* The exact product (-1)**sign * mag * 2**exp of two finite operands (53x53 into a 106-bit product). */
static inline void fpu_exact_mul(int sa, uint64_t ma, int ea, int sb, uint64_t mb, int eb,
                                 int *sign, fpu_big *mag, int *exp) {
    *sign = sa ^ sb;
    if (ma == 0 || mb == 0) { fpu_big_clear(mag); *exp = 0; return; }
    uint64_t hi, lo;
    fpu_mul64(ma, mb, &hi, &lo);
    fpu_big_clear(mag);
    mag->w[0] = (uint32_t)lo;
    mag->w[1] = (uint32_t)(lo >> 32);
    mag->w[2] = (uint32_t)hi;
    mag->w[3] = (uint32_t)(hi >> 32);
    *exp = ea + eb;
}

/* The exact product-plus-addend seam of the fused forms. The product is the exact 106-bit fpu_big from
 * fpu_exact_mul with the form's sign adjustment already applied; this aligns it against the 53-bit addend and
 * sums exactly, as the model's _fma_exact delegates to exact_add. Zero signs follow IEEE. */
static inline void fpu_exact_fma(int sp, const fpu_big *pmag, int pe, int sa, uint64_t ma, int ea, int mode,
                                 int *sign, fpu_big *mag, int *exp) {
    const int pzero = fpu_big_zero_p(pmag);
    if (pzero && ma == 0) {
        *sign = sp == sa ? sp : (mode == FPU_RM ? 1 : 0);
        fpu_big_clear(mag);
        *exp = 0;
        return;
    }
    if (pzero) { *sign = sa; fpu_big_set_shifted(mag, ma, 0); *exp = ea; return; }
    if (ma == 0) { *sign = sp; *mag = *pmag; *exp = pe; return; }
    const int exponent = pe < ea ? pe : ea;
    fpu_big left, right;
    fpu_big_shift_left(&left, pmag, (unsigned)(pe - exponent));
    fpu_big_set_shifted(&right, ma, (unsigned)(ea - exponent));
    *exp = exponent;
    if (sp == sa) {
        fpu_big_add(mag, &left, &right);
        *sign = sp;
        return;
    }
    const int order = fpu_big_cmp(&left, &right);
    if (order == 0) {
        fpu_big_clear(mag);
        *sign = mode == FPU_RM ? 1 : 0;
        *exp = 0;
        return;
    }
    if (order > 0) { fpu_big_sub(mag, &left, &right); *sign = sp; }
    else { fpu_big_sub(mag, &right, &left); *sign = sa; }
}

static inline uint64_t fpu_overflow_bits(int sign, int mode, int fmt) {
    const unsigned fracbits = fmt == 32 ? 23u : 52u;
    const unsigned efield_max = fmt == 32 ? 255u : 2047u;
    const unsigned total = fmt == 32 ? 32u : 64u;
    const int to_inf = mode == FPU_RN || (mode == FPU_RP && sign == 0) || (mode == FPU_RM && sign == 1);
    uint64_t efield, frac;
    if (to_inf) { efield = efield_max; frac = 0; }
    else { efield = efield_max - 1u; frac = (UINT64_C(1) << fracbits) - 1u; }
    return ((uint64_t)(sign & 1) << (total - 1u)) | (efield << fracbits) | frac;
}

/* Round the exact (-1)**sign * mag * 2**exp to fmt; return the bit pattern and the raised flags. */
static inline uint64_t fpu_round_pack(int sign, const fpu_big *mag, int exp, int fmt, int mode,
                                      uint32_t *raised) {
    const unsigned p = fmt == 32 ? 24u : 53u;
    const int emin = fmt == 32 ? -126 : -1022;
    const int emax = fmt == 32 ? 127 : 1023;
    const int bias = fmt == 32 ? 127 : 1023;
    const unsigned fracbits = p - 1u;
    const unsigned total = fmt == 32 ? 32u : 64u;
    *raised = 0;
    if (fpu_big_zero_p(mag)) return (uint64_t)(sign & 1) << (total - 1u);
    const int bits = fpu_big_bits(mag);
    int exact_exponent = exp + bits - 1;
    const int exact_tiny = exact_exponent < emin;
    const int quantum = exact_tiny ? emin - (int)fracbits : exact_exponent - (int)fracbits;
    const int shift = quantum - exp;
    uint64_t q = 0;
    int inexact = 0;
    if (shift <= 0) {
        q = fpu_big_extract(mag, 0, (unsigned)bits) << (unsigned)(-shift);
    } else {
        const unsigned ushift = (unsigned)shift;
        const int keep = bits - shift;
        if (keep > 0) q = fpu_big_extract(mag, ushift, (unsigned)keep);
        const unsigned guard = fpu_big_bit(mag, ushift - 1u);
        const int lower = fpu_big_any_below(mag, ushift - 1u);
        inexact = guard || lower;
        if (inexact) {
            if (mode == FPU_RN) {
                if (guard && (lower || (q & 1u))) ++q;
            } else if (mode == FPU_RP) { if (sign == 0) ++q; }
            else if (mode == FPU_RM) { if (sign == 1) ++q; }
        }
    }
    if (inexact) *raised |= FPU_XX;
    uint64_t result;
    if (exact_tiny) {
        if (q >= (UINT64_C(1) << fracbits))
            result = ((uint64_t)(sign & 1) << (total - 1u)) | (UINT64_C(1) << fracbits) |
                     (q - (UINT64_C(1) << fracbits));
        else
            result = ((uint64_t)(sign & 1) << (total - 1u)) | q;
    } else {
        if (q >= (UINT64_C(1) << p)) { q >>= 1; ++exact_exponent; }
        if (exact_exponent > emax) {
            *raised |= FPU_OX | FPU_XX;
            return fpu_overflow_bits(sign, mode, fmt);
        }
        const uint64_t efield = (uint64_t)(exact_exponent + bias);
        result = ((uint64_t)(sign & 1) << (total - 1u)) | (efield << fracbits) |
                 (q - (UINT64_C(1) << fracbits));
    }
    if (inexact && exact_tiny) *raised |= FPU_UX;
    return result;
}

/* Round the exact quotient (-1)**sign * (num/den) * 2**exp2 to fmt; return the bit pattern and the raised
 * flags. This is the model's _round_position with den == 1 reduced to fpu_round_pack. The exact quotient is
 * formed with the fixed-width integer and a bit-by-bit long division, so no host arithmetic is involved. */
static inline uint64_t fpu_round_ratio(int sign, uint64_t num, uint64_t den, int exp2, int fmt, int mode,
                                       uint32_t *raised) {
    const unsigned p = fmt == 32 ? 24u : 53u;
    const int emin = fmt == 32 ? -126 : -1022;
    const int emax = fmt == 32 ? 127 : 1023;
    const int bias = fmt == 32 ? 127 : 1023;
    const unsigned fracbits = p - 1u;
    const unsigned total = fmt == 32 ? 32u : 64u;
    *raised = 0;
    if (num == 0) return (uint64_t)(sign & 1) << (total - 1u);
    fpu_big n, d;
    fpu_big_from_u64(&n, num);
    fpu_big_from_u64(&d, den);
    int k = fpu_big_bits(&n) - fpu_big_bits(&d);
    if (k >= 0) {
        if (fpu_big_cmp_shifted(&n, &d, (unsigned)k) < 0) --k;
    } else if (fpu_big_cmp_shifted(&d, &n, (unsigned)(-k)) > 0) {
        --k;
    }
    const int exact_exponent = k + exp2;
    const int exact_tiny = exact_exponent < emin;
    const int quantum = exact_tiny ? emin - (int)fracbits : exact_exponent - (int)fracbits;
    const int shift = quantum - exp2;
    fpu_big numer, denom;
    if (shift <= 0) {
        fpu_big_shift_left(&numer, &n, (unsigned)(-shift));
        denom = d;
    } else {
        numer = n;
        fpu_big_shift_left(&denom, &d, (unsigned)shift);
    }
    /* mag = floor(numer/denom) and rem = numer % denom. The quotient is at most p bits. */
    fpu_big rem = numer;
    uint64_t mag = 0;
    for (int i = 53; i >= 0; --i) {
        if (fpu_big_cmp_shifted(&rem, &denom, (unsigned)i) >= 0) {
            fpu_big_sub_shifted(&rem, &rem, &denom, (unsigned)i);
            mag |= UINT64_C(1) << i;
        }
    }
    const int inexact = !fpu_big_zero_p(&rem);
    if (inexact) {
        if (mode == FPU_RN) {
            fpu_big half;
            fpu_big_sub(&half, &denom, &rem); /* denom - rem > 0 */
            const int c = fpu_big_cmp(&rem, &half);
            if (c > 0 || (c == 0 && (mag & 1u))) ++mag;
        } else if (mode == FPU_RP) { if (sign == 0) ++mag; }
        else if (mode == FPU_RM) { if (sign == 1) ++mag; }
        *raised |= FPU_XX;
    }
    uint64_t result;
    if (exact_tiny) {
        if (mag >= (UINT64_C(1) << fracbits))
            result = ((uint64_t)(sign & 1) << (total - 1u)) | (UINT64_C(1) << fracbits) |
                     (mag - (UINT64_C(1) << fracbits));
        else
            result = ((uint64_t)(sign & 1) << (total - 1u)) | mag;
    } else {
        int exponent = exact_exponent;
        if (mag >= (UINT64_C(1) << p)) { mag >>= 1; ++exponent; }
        if (exponent > emax) {
            *raised |= FPU_OX | FPU_XX;
            return fpu_overflow_bits(sign, mode, fmt);
        }
        const uint64_t efield = (uint64_t)(exponent + bias);
        result = ((uint64_t)(sign & 1) << (total - 1u)) | (efield << fracbits) |
                 (mag - (UINT64_C(1) << fracbits));
    }
    if (inexact && exact_tiny) *raised |= FPU_UX;
    return result;
}

/* Round mag*2**exp to a signed integer under mode; report whether the value was inexact. This is the model's
 * _to_int. The result saturates outside the int64 range, which the conversion clamp treats as out of range. */
static inline int64_t fpu_to_int(int sign, uint64_t mag, int exp, int mode, int *inexact) {
    *inexact = 0;
    if (exp >= 0) {
        if (exp >= 64 || mag > (UINT64_MAX >> (unsigned)exp)) return sign ? INT64_MIN : INT64_MAX;
        const uint64_t v = mag << (unsigned)exp;
        if (sign) {
            if (v >= (UINT64_C(1) << 63)) return INT64_MIN;
            return -(int64_t)v;
        }
        if (v > (uint64_t)INT64_MAX) return INT64_MAX;
        return (int64_t)v;
    }
    const unsigned shift = (unsigned)(-exp);
    uint64_t whole, rem;
    if (shift >= 64) { whole = 0; rem = mag; }
    else { whole = mag >> shift; rem = mag & ((UINT64_C(1) << shift) - 1u); }
    *inexact = rem != 0;
    if (rem) {
        if (mode == FPU_RN) {
            int greater = 0, equal = 0;
            if (shift < 64) {
                const uint64_t half = UINT64_C(1) << (shift - 1u);
                greater = rem > half;
                equal = rem == half;
            }
            if (greater || (equal && (whole & 1u))) ++whole;
        } else if (mode == FPU_RP) { if (sign == 0) ++whole; }
        else if (mode == FPU_RM) { if (sign == 1) ++whole; }
    }
    if (sign) return -(int64_t)whole;
    return (int64_t)whole;
}

/* Widen a binary32 pattern to binary64 exactly. */
static inline uint64_t fpu_single_to_double(uint32_t word) {
    fpu_val v;
    fpu_unpack((uint64_t)word, 32, &v);
    if (v.kind == FPU_ZERO) return (uint64_t)(v.sign & 1) << 63;
    if (v.kind == FPU_INF) return ((uint64_t)(v.sign & 1) << 63) | (UINT64_C(0x7FF) << 52);
    if (v.kind == FPU_QNAN || v.kind == FPU_SNAN)
        return ((uint64_t)(v.sign & 1) << 63) | (UINT64_C(0x7FF) << 52) | (v.mag << 29);
    fpu_big mag;
    fpu_big_set_shifted(&mag, v.mag, 0);
    uint32_t raised;
    return fpu_round_pack(v.sign, &mag, v.exp, 64, FPU_RN, &raised);
}

/* Truncate a binary64 pattern toward zero to binary32 with no flags (stfs). The NaN path keeps the
 * top 23 fraction bits and sets the quiet bit, matching the frozen model's _double_to_single_truncate. */
static inline uint32_t fpu_double_to_single_truncate(uint64_t bits) {
    fpu_val v;
    fpu_unpack(bits, 64, &v);
    if (v.kind == FPU_ZERO) return (uint32_t)(v.sign & 1) << 31;
    if (v.kind == FPU_INF) return ((uint32_t)(v.sign & 1) << 31) | (UINT32_C(0xFF) << 23);
    if (v.kind == FPU_QNAN || v.kind == FPU_SNAN) {
        const uint32_t frac = (uint32_t)(v.mag >> 29) | (UINT32_C(1) << 22);
        return ((uint32_t)(v.sign & 1) << 31) | (UINT32_C(0xFF) << 23) | frac;
    }
    fpu_big mag;
    fpu_big_set_shifted(&mag, v.mag, 0);
    uint32_t raised;
    return (uint32_t)fpu_round_pack(v.sign, &mag, v.exp, 32, FPU_RZ, &raised);
}

/* The NaN selection seam: the first NaN operand, quieted; else the generated QNaN. */
static inline uint64_t fpu_select_nan(const uint64_t *ops, unsigned n, int *snan) {
    for (unsigned i = 0; i < n; ++i) {
        fpu_val v;
        fpu_unpack(ops[i], 64, &v);
        if (v.kind == FPU_QNAN || v.kind == FPU_SNAN) {
            *snan = v.kind == FPU_SNAN;
            return ops[i] | (UINT64_C(1) << 51);
        }
    }
    *snan = 0;
    return UINT64_C(0x7FF8000000000000);
}

/* Compare two non-NaN values; return -1, 0 or 1. This is the model's _compare_values: infinities and zeros first,
 * then a sign disagreement, then the exact aligned significands compared in the fixed-width integer. */
static inline int fpu_compare_values(int ka, int sa, uint64_t ma, int ea,
                                     int kb, int sb, uint64_t mb, int eb) {
    if (ka == FPU_INF && kb == FPU_INF) return sa == sb ? 0 : (sa == 0 ? 1 : -1);
    if (ka == FPU_INF) return sa ? -1 : 1;
    if (kb == FPU_INF) return sb ? 1 : -1;
    if (ma == 0 && mb == 0) return 0;
    if (ma == 0) return sb == 0 ? -1 : 1;
    if (mb == 0) return sa == 0 ? 1 : -1;
    if (sa != sb) return sa ? -1 : 1;
    const int exponent = ea < eb ? ea : eb;
    fpu_big left, right;
    fpu_big_set_shifted(&left, ma, (unsigned)(ea - exponent));
    fpu_big_set_shifted(&right, mb, (unsigned)(eb - exponent));
    const int order = fpu_big_cmp(&left, &right);
    return sa ? -order : order;
}

/* Recompute the derived VX and FEX bits. */
static inline uint32_t fpu_derived_fpscr(uint32_t value) {
    const uint32_t vx = value & FPU_VX_SOURCES;
    if (vx) value |= FPU_VX; else value &= ~FPU_VX;
    uint32_t fex = 0;
    if (vx && (value & FPU_VE)) fex = FPU_FEX;
    if ((value & FPU_OX) && (value & FPU_OE)) fex = FPU_FEX;
    if ((value & FPU_UX) && (value & FPU_UE)) fex = FPU_FEX;
    if ((value & FPU_ZX) && (value & FPU_ZE)) fex = FPU_FEX;
    if ((value & FPU_XX) && (value & FPU_XE)) fex = FPU_FEX;
    if (fex) value |= FPU_FEX; else value &= ~FPU_FEX;
    return value;
}

/* Set sticky flags, FR/FI/FPRF and FX on a 0-to-1 transition, then the derived bits.
 * refused reports an enabled-exception condition (FEX set).
 *
 * Enabled-exception policy: a form that calls this seam (every arithmetic, conversion and compare form) refuses
 * with no mutation whenever the resulting FPSCR has FEX set, whether or not it raises a new condition. A
 * pre-existing FEX therefore refuses every later arithmetic, conversion and compare form, even an exact operation
 * that raises nothing. The FPSCR moves (mffs, mtfsf, mtfsfi, mtfsb0, mtfsb1 and mcrfs) do not call this seam: they
 * retire after writing the status and may leave FEX set. */
static inline uint32_t fpu_fpscr_apply(uint32_t old, uint32_t raised, int fr, int fi, uint32_t cls,
                                       int *refused) {
    uint32_t newv = old | raised;
    if (raised & ~old) newv |= FPU_FX;
    newv = fpu_derived_fpscr(newv);
    newv &= ~(FPU_FR | FPU_FI | FPU_FPRF_MASK);
    if (fr) newv |= FPU_FR;
    if (fi) newv |= FPU_FI;
    newv |= (cls & 0x1Fu) << FPU_FPRF_SHIFT;
    *refused = (newv & FPU_FEX) != 0;
    return newv;
}

/* Like fpu_fpscr_apply but leaves the FPRF field unchanged (the fctiw/fctiwz conversion policy). */
static inline uint32_t fpu_fpscr_keep_fprf(uint32_t old, uint32_t raised, int fr, int fi, int *refused) {
    uint32_t newv = old | raised;
    if (raised & ~old) newv |= FPU_FX;
    newv = fpu_derived_fpscr(newv);
    newv &= ~(FPU_FR | FPU_FI);
    if (fr) newv |= FPU_FR;
    if (fi) newv |= FPU_FI;
    *refused = (newv & FPU_FEX) != 0;
    return newv;
}

/* The compare update: FPCC replaces bits 16-19 (FL/FG/FE/FU) while C (bit 15) and the exceptions are kept. */
static inline uint32_t fpu_fpscr_fpcc(uint32_t old, uint32_t fpcc, uint32_t raised, int *refused) {
    uint32_t newv = old | raised;
    if (raised & ~old) newv |= FPU_FX;
    newv = fpu_derived_fpscr(newv);
    newv &= ~FPU_FPCC_MASK;
    newv |= (fpcc & 0xFu) << FPU_FPCC_SHIFT;
    *refused = (newv & FPU_FEX) != 0;
    return newv;
}

/* The shared commit seam: update FPSCR and write the result, or refuse with no mutation.
 * Returns 1 when the result is refused and 0 when it is committed. */
static inline int fpu_finish(gc_fpu *f, unsigned frt, uint64_t bits, uint32_t raised, int fr, int fi,
                             uint32_t cls) {
    int refused;
    const uint32_t newv = fpu_fpscr_apply(f->fpscr, raised, fr, fi, cls, &refused);
    if (refused) return 1;
    f->fpr[frt] = bits;
    f->fpscr = newv;
    return 0;
}

typedef struct fpu_sum {
    uint64_t bits;
    uint32_t raised, cls;
    int inexact;
} fpu_sum;

static inline fpu_sum fpu_add_result(uint64_t a, uint64_t b, int fmt, int subtract, int mode) {
    fpu_val va, vb;
    fpu_unpack(a, 64, &va);
    fpu_unpack(b, 64, &vb);
    if (va.kind == FPU_QNAN || va.kind == FPU_SNAN || vb.kind == FPU_QNAN || vb.kind == FPU_SNAN) {
        const uint64_t ops[2] = {a, b};
        int snan;
        const uint64_t bits = fpu_select_nan(ops, 2, &snan);
        const uint32_t raised = snan ? FPU_VXSNAN : 0u;
        return (fpu_sum){bits, raised, fpu_fprf_class(bits, 64), 0};
    }
    const int sb = vb.sign ^ (subtract ? 1 : 0);
    if (va.kind == FPU_INF || vb.kind == FPU_INF) {
        if (va.kind == FPU_INF && vb.kind == FPU_INF && va.sign != sb) {
            int snan;
            const uint64_t bits = fpu_select_nan(NULL, 0, &snan);
            return (fpu_sum){bits, FPU_VXISI, fpu_fprf_class(bits, 64), 0};
        }
        const uint64_t bits = va.kind == FPU_INF
            ? ((uint64_t)(va.sign & 1) << 63) | (UINT64_C(0x7FF) << 52)
            : ((uint64_t)(sb & 1) << 63) | (UINT64_C(0x7FF) << 52);
        return (fpu_sum){bits, 0u, fpu_fprf_class(bits, 64), 0};
    }
    int sign, exp;
    fpu_big mag;
    fpu_exact_add(va.sign, va.mag, va.exp, sb, vb.mag, vb.exp, mode, &sign, &mag, &exp);
    uint32_t raised;
    uint64_t bits = fpu_round_pack(sign, &mag, exp, fmt, mode, &raised);
    const uint32_t cls = fpu_fprf_class(bits, fmt);
    if (fmt == 32) bits = fpu_single_to_double((uint32_t)bits);
    return (fpu_sum){bits, raised, cls, raised != 0};
}

#endif
