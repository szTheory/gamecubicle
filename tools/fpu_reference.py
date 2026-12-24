#!/usr/bin/env python3
"""Independent integer model of the GameCube floating-point oracle.

Sources are two public manuals only:
  750CL  IBM PowerPC 750CL RISC Microprocessor User's Manual (version 1.0)
  PEM    PowerPC Microprocessor Family: Programming Environments for 32-Bit
         Microprocessors (MPCFPE32B, revision 3)
The observable contract, the frozen inventory and the closed semantics ledger come
from fixtures/fpu-oracle/inventory.tsv and fixtures/fpu-oracle/semantics-ledger.tsv.
The author did not read src/ or the superseded report, named only by its public
label v1.6-architecture-report.

Decode independence is a recorded limit: the pinned assembler proves the encodings
of the assembler-accepted words, not that a reserved field is refused.

Expected values never come from host floating point: no float literal, no true
division, no struct, numpy, random, math.fma, math.sqrt, math.ldexp or round().
fractions.Fraction is a cross-check inside --self-test only, built from the integer
tuple (sign, significand, exponent), never from a Python float.

PROJECT_POLICIES (project policy, not manual facts):
  stfs overflow: a finite double beyond the single range stores the largest finite
    single with the result sign; +-inf is never guessed (ledger stfs_overflow).
  single-precision operands: a single arithmetic form computes on the double
    operands, rounds the result once to single, and stores that single as a double.
  fctiw/fctiwz FR/FI: FR and FI are set when the conversion is inexact or clamped;
    XX is set when inexact. FPRF is left unchanged. The high 32 bits of the result
    are zero.
  mffs: the high 32 bits of the FPR result are zero.
  fsel: a raw conditional move with no FPSCR change and no NaN quieting.
  MSR[FP] clear: a floating-point instruction is refused with no mutation.

The bulk digest canonical serialization (plan 49-04): a block is the 256 ASCII
vector lines for one structured family in generator order, joined by a single
newline, and hashed with SHA-256 over those ASCII bytes. There is no host-endian
byte order and no float formatting; the family operands are enumerated from
structured integer pools, never from a random or host-floating-point source.

One instruction is executed at 0x80010000. Importing this module reads and writes
nothing.
"""

import argparse
import ast
import hashlib
import json
import re
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

MASK32 = 0xFFFFFFFF
M64 = (1 << 64) - 1
CIA = 0x80010000
RAM_BASE = 0x80000000
RAM_END = 0x81800000
MAX_BYTES = 4 * 1024 * 1024
MAX_CASES = 3000
GC_MSR_FP = 0x00002000

RETIRED = "GC_BUDGET_EXHAUSTED"
UNSUPPORTED = "GC_UNSUPPORTED"
MEMFAULT = "GC_MEMORY_FAULT"
STOPS = (RETIRED, UNSUPPORTED, MEMFAULT)

EDGE_TAGS = ("fma_cancellation", "nan_payload", "tininess", "signed_zero",
             "subnormal", "directed_round", "stfs_truncate", "stfs_overflow",
             "conversion", "fpscr_rule", "memory_rule")
REQUIRED_EDGES = ("fma_cancellation", "nan_payload", "tininess", "signed_zero",
                  "subnormal", "directed_round", "stfs_truncate", "stfs_overflow",
                  "conversion")

# Every vector case carries one of these labels. "-" is an ordinary case; each
# project_ label names a refusal or fault policy that a case must exercise.
POLICY_LABELS = ("-", "project_fp_unavailable", "project_alignment_fault",
                 "project_memory_window", "project_update_ra_zero",
                 "project_indexed_rc", "project_reserved_field",
                 "project_unlisted_refused")
# A label under which an admitted form's word may legitimately fail to decode.
DECODE_REFUSED_LABELS = frozenset(("project_update_ra_zero", "project_indexed_rc",
                                   "project_reserved_field", "project_unlisted_refused"))
# Every policy label names the one stop its condition implies. This is the single
# source: the model and the checker both read it, so --check and --check-vectors
# cannot drift. The two memory-fault labels stop with GC_MEMORY_FAULT, the other
# project refusals stop with GC_UNSUPPORTED, and an ordinary "-" case retires.
EXPECTED_STOPS = {
    "-": RETIRED,
    "project_fp_unavailable": UNSUPPORTED,
    "project_alignment_fault": MEMFAULT,
    "project_memory_window": MEMFAULT,
    "project_update_ra_zero": UNSUPPORTED,
    "project_indexed_rc": UNSUPPORTED,
    "project_reserved_field": UNSUPPORTED,
    "project_unlisted_refused": UNSUPPORTED,
}
ARITH_FORMS = ("fadd", "fadds", "fsub", "fsubs", "fmul", "fmuls", "fdiv", "fdivs",
               "fmadd", "fmadds", "fmsub", "fmsubs", "fnmadd", "fnmadds",
               "fnmsub", "fnmsubs")
ADMIT_CASES_MIN = 1400
REFUSE_CASES_MIN = 300

FORMATS = {
    32: {"p": 24, "emin": -126, "emax": 127, "bias": 127, "efield_max": 255,
         "ebits": 8, "total": 32},
    64: {"p": 53, "emin": -1022, "emax": 1023, "bias": 1023, "efield_max": 2047,
         "ebits": 11, "total": 64},
}


def bit(n):
    """The mask of FPSCR bit n, counting bit 0 as the most significant bit."""
    return 1 << (31 - n)


FX = bit(0)
FEX = bit(1)
VX = bit(2)
OX = bit(3)
UX = bit(4)
ZX = bit(5)
XX = bit(6)
VXSNAN = bit(7)
VXISI = bit(8)
VXIDI = bit(9)
VXZDZ = bit(10)
VXIMZ = bit(11)
VXVC = bit(12)
FR = bit(13)
FI = bit(14)
VXSOFT = bit(20)
VXSQRT = bit(21)
VXCVI = bit(22)
VE = bit(24)
OE = bit(25)
UE = bit(26)
ZE = bit(27)
XE = bit(28)
NI = bit(29)
RN_BITS = bit(30) | bit(31)

FPRF_MASK = 0
for _n in range(15, 20):
    FPRF_MASK |= bit(_n)
FPRF_SHIFT = 12
# The four compare condition bits FL/FG/FE/FU are IBM bits 16-19 (PEM Table 2-4).
# Under bit() that is the mask 0xF << 12; the C bit (IBM bit 15) is FPRF's high bit
# and is preserved, not written, by a compare.
FPCC_SHIFT = 12
FPCC_MASK = 0xF << FPCC_SHIFT

VX_SOURCES = VXSNAN | VXISI | VXIDI | VXZDZ | VXIMZ | VXVC | VXSOFT | VXSQRT | VXCVI
STICKY = VX_SOURCES | OX | UX | ZX | XX

RN_MODE, RZ_MODE, RP_MODE, RM_MODE = 0, 1, 2, 3

FPRF_QNAN = 17
FPRF_NEG_INF = 9
FPRF_NEG_NORMAL = 8
FPRF_NEG_DENORMAL = 12
FPRF_ZERO = 2
FPRF_POS_NORMAL = 4
FPRF_POS_DENORMAL = 6
FPRF_POS_INF = 5

QNAN_BIT = {32: 1 << 22, 64: 1 << 51}
GENERATED_QNAN = {32: 0x7FC00000, 64: 0x7FF8000000000000}

SINGLE_FORMS = frozenset(("fadds", "fsubs", "fmuls", "fdivs", "fmadds", "fmsubs",
                          "fnmadds", "fnmsubs"))

ALLOWED_IMPORTS = frozenset(("argparse", "ast", "hashlib", "json", "pathlib",
                             "re", "sys", "fractions", "tempfile"))
FORBIDDEN_CALLS = frozenset(("float", "complex", "round", "math.fma", "math.sqrt",
                             "math.ldexp", "struct.unpack", "struct.pack",
                             "numpy.float32", "numpy.float64"))
SELF_TEST_FUNCS = frozenset(("command_self_test", "fraction_cross_check"))


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _mode(fpscr):
    """The active rounding mode: FPSCR[RN] is the two least significant bits."""
    return fpscr & 3


def unpack(bits, fmt):
    """Decompose a bit pattern into (kind, sign, significand, exponent)."""
    spec = FORMATS[fmt]
    total, fracbits, ebits = spec["total"], spec["p"] - 1, spec["ebits"]
    sign = (bits >> (total - 1)) & 1
    efield = (bits >> fracbits) & ((1 << ebits) - 1)
    frac = bits & ((1 << fracbits) - 1)
    if efield == spec["efield_max"]:
        if frac == 0:
            return "inf", sign, 0, 0
        if frac & QNAN_BIT[fmt]:
            return "qnan", sign, frac, 0
        return "snan", sign, frac, 0
    if efield == 0:
        if frac == 0:
            return "zero", sign, 0, 0
        return "subnormal", sign, frac, spec["emin"] - fracbits
    return "normal", sign, (1 << fracbits) | frac, efield - spec["bias"] - fracbits


def is_nan(bits, fmt):
    return unpack(bits, fmt)[0] in ("qnan", "snan")


def fprf_class(bits, fmt):
    """The five-bit FPRF class of a result bit pattern."""
    kind, sign, _mag, _exp = unpack(bits, fmt)
    if kind in ("qnan", "snan"):
        return FPRF_QNAN
    if kind == "inf":
        return FPRF_NEG_INF if sign else FPRF_POS_INF
    if kind == "zero":
        return FPRF_ZERO
    if kind == "subnormal":
        return FPRF_NEG_DENORMAL if sign else FPRF_POS_DENORMAL
    return FPRF_NEG_NORMAL if sign else FPRF_POS_NORMAL


def overflow_bits(sign, mode, fmt):
    """The overflow result: inf or the largest finite, per the rounding mode."""
    spec = FORMATS[fmt]
    fracbits = spec["p"] - 1
    to_inf = (mode == RN_MODE or (mode == RP_MODE and sign == 0)
              or (mode == RM_MODE and sign == 1))
    if to_inf:
        efield, frac = spec["efield_max"], 0
    else:
        efield, frac = spec["efield_max"] - 1, (1 << fracbits) - 1
    return (sign << (spec["total"] - 1)) | (efield << fracbits) | frac


def _tiny(exact_tiny, bits, fmt):
    """Tininess seam: the default tests the exact value before rounding."""
    return exact_tiny


def _tiny_after_rounding(exact_tiny, bits, fmt):
    kind = unpack(bits, fmt)[0]
    return kind in ("subnormal", "zero")


def _round_position(sign, num, den, exp2, fmt, mode):
    """Round (-1)**sign * (num/den) * 2**exp2 to fmt; return (bits, raised)."""
    spec = FORMATS[fmt]
    p, emin, emax, bias, fracbits = (spec["p"], spec["emin"], spec["emax"],
                                     spec["bias"], spec["p"] - 1)
    if num == 0:
        return sign << (spec["total"] - 1), set()
    k = num.bit_length() - den.bit_length()
    if k >= 0:
        if num < (den << k):
            k -= 1
    elif (num << (-k)) < den:
        k -= 1
    exact_exponent = k + exp2
    exact_tiny = exact_exponent < emin
    quantum = (emin - fracbits) if exact_exponent < emin else (exact_exponent - fracbits)
    shift = quantum - exp2
    if shift <= 0:
        numer, denom = num << (-shift), den
    else:
        numer, denom = num, den << shift
    mag, remainder = divmod(numer, denom)
    inexact = remainder != 0
    if inexact:
        if mode == RN_MODE:
            twice = 2 * remainder
            if twice > denom or (twice == denom and (mag & 1)):
                mag += 1
        elif mode == RP_MODE:
            if sign == 0:
                mag += 1
        elif mode == RM_MODE:
            if sign == 1:
                mag += 1
    raised = set()
    if inexact:
        raised.add("xx")
    if exact_exponent < emin:
        if mag >= (1 << fracbits):
            efield, frac = 1, mag - (1 << fracbits)
        else:
            efield, frac = 0, mag
        result = (sign << (spec["total"] - 1)) | (efield << fracbits) | frac
    else:
        if mag >= (1 << p):
            mag >>= 1
            exact_exponent += 1
        if exact_exponent > emax:
            raised.add("ox")
            raised.add("xx")
            return overflow_bits(sign, mode, fmt), raised
        efield, frac = exact_exponent + bias, mag - (1 << fracbits)
        result = (sign << (spec["total"] - 1)) | (efield << fracbits) | frac
    if inexact and _tiny(exact_tiny, result, fmt):
        raised.add("ux")
    return result, raised


def round_pack(sign, mag, exp, fmt, mode):
    """Round the exact (-1)**sign * mag * 2**exp to fmt."""
    return _round_position(sign, mag, 1, exp, fmt, mode)


def exact_mul(sa, ma, ea, sb, mb, eb):
    """The exact product as (sign, significand, exponent)."""
    if ma == 0 or mb == 0:
        return (sa ^ sb, 0, 0)
    return (sa ^ sb, ma * mb, ea + eb)


def exact_add(sa, ma, ea, sb, mb, eb, mode):
    """The exact sum as (sign, significand, exponent). Zero signs follow IEEE."""
    if ma == 0 and mb == 0:
        sign = sa if sa == sb else (1 if mode == RM_MODE else 0)
        return (sign, 0, 0)
    if ma == 0:
        return (sb, mb, eb)
    if mb == 0:
        return (sa, ma, ea)
    exponent = min(ea, eb)
    left = ma << (ea - exponent)
    right = mb << (eb - exponent)
    total = (-left if sa else left) + (-right if sb else right)
    if total == 0:
        sign = sa if sa == sb else (1 if mode == RM_MODE else 0)
        return (sign, 0, 0)
    if total < 0:
        return (1, -total, exponent)
    return (0, total, exponent)


def _fma_exact(product, addend, fmt, mode):
    """The exact product-plus-addend seam used by the FMA forms."""
    return exact_add(product[0], product[1], product[2],
                     addend[0], addend[1], addend[2], mode)


def _fma_double_rounded(product, addend, fmt, mode):
    """Mutant: round the product to fmt first, then add the addend."""
    bits, _raised = round_pack(product[0], product[1], product[2], fmt, mode)
    kind, sign, mag, exp = unpack(bits, fmt)
    if kind == "zero":
        return exact_add(sign, 0, 0, addend[0], addend[1], addend[2], mode)
    if kind in ("subnormal", "normal"):
        return exact_add(sign, mag, exp, addend[0], addend[1], addend[2], mode)
    return (sign, 0, 0)


EXC_BIT = {"ox": OX, "ux": UX, "zx": ZX, "xx": XX, "vxsnan": VXSNAN,
           "vxisi": VXISI, "vxidi": VXIDI, "vxzdz": VXZDZ, "vximz": VXIMZ,
           "vxvc": VXVC, "vxcvi": VXCVI}


def derived_fpscr(value):
    """Recompute the derived VX and FEX bits and return the value."""
    vx = value & VX_SOURCES
    if vx:
        value |= VX
    else:
        value &= ~VX
    fex = 0
    if vx and (value & VE):
        fex = FEX
    if (value & OX) and (value & OE):
        fex = FEX
    if (value & UX) and (value & UE):
        fex = FEX
    if (value & ZX) and (value & ZE):
        fex = FEX
    if (value & XX) and (value & XE):
        fex = FEX
    if fex:
        value |= FEX
    else:
        value &= ~FEX
    return value


def fpscr_apply(old, raised, fr, fi, cls):
    """Set sticky flags, FR/FI/FPRF, FX on a 0->1 transition, derived VX/FEX."""
    mask = 0
    for name in raised:
        mask |= EXC_BIT[name]
    new = old | mask
    if mask & ~old:
        new |= FX
    new = derived_fpscr(new)
    new = new & ~(FR | FI | FPRF_MASK)
    if fr:
        new |= FR
    if fi:
        new |= FI
    new |= (cls & 0x1F) << FPRF_SHIFT
    return new, bool(new & FEX)


def fpscr_keep_fprf(old, raised, fr, fi):
    """Like fpscr_apply but leaves FPRF unchanged (the conversion policy)."""
    mask = 0
    for name in raised:
        mask |= EXC_BIT[name]
    new = old | mask
    if mask & ~old:
        new |= FX
    new = derived_fpscr(new)
    new = new & ~(FR | FI)
    if fr:
        new |= FR
    if fi:
        new |= FI
    return new, bool(new & FEX)


def fpscr_fpcc(old, fpcc, raised):
    """Compare update: FPCC replaces bits 16-19; C (bit 15) and exceptions are kept."""
    mask = 0
    for name in raised:
        mask |= EXC_BIT[name]
    new = old | mask
    if mask & ~old:
        new |= FX
    new = derived_fpscr(new)
    new = new & ~FPCC_MASK
    new |= (fpcc & 0xF) << FPCC_SHIFT
    return new, bool(new & FEX)


class State:
    def __init__(self):
        self.r = [0] * 32
        self.f = [0] * 32
        self.fpscr = 0
        self.msr = GC_MSR_FP
        self.cr = 0
        self.xer = 0
        self.lr = 0
        self.ctr = 0
        self.pc = CIA
        self.mem = {}
        self.accesses = []

    def copy(self):
        other = State()
        other.r = list(self.r)
        other.f = list(self.f)
        other.fpscr = self.fpscr
        other.msr = self.msr
        other.cr, other.xer = self.cr, self.xer
        other.lr, other.ctr, other.pc = self.lr, self.ctr, self.pc
        other.mem = dict(self.mem)
        return other

    def same(self, other):
        keys = set(self.mem) | set(other.mem)
        return (self.r == other.r and self.f == other.f
                and self.fpscr == other.fpscr and self.msr == other.msr
                and self.cr == other.cr and self.xer == other.xer
                and self.lr == other.lr and self.ctr == other.ctr
                and self.pc == other.pc
                and all(self.mem.get(k, 0) == other.mem.get(k, 0) for k in keys))

    def mapped(self, address, size):
        self.accesses.append((address, size))
        return RAM_BASE <= address and address + size <= RAM_END

    def read(self, address, size):
        return bytes(self.mem.get(address + i, 0) for i in range(size))

    def write(self, address, data):
        for i, byte in enumerate(data):
            self.mem[address + i] = byte


def set_cr_field(state, field, value):
    shift = 28 - 4 * field
    state.cr = (state.cr & ~(0xF << shift) & MASK32) | ((value & 0xF) << shift)


# ---------------------------------------------------------------------------
# Decode
# ---------------------------------------------------------------------------

A_FORM_63 = frozenset((18, 20, 21, 23, 25, 28, 29, 30, 31))
SINGLE_A = {18: "fdivs", 20: "fsubs", 21: "fadds", 25: "fmuls",
            28: "fmsubs", 29: "fmadds", 30: "fnmsubs", 31: "fnmadds"}
DOUBLE_A = {18: "fdiv", 20: "fsub", 21: "fadd", 23: "fsel", 25: "fmul",
            28: "fmsub", 29: "fmadd", 30: "fnmsub", 31: "fnmadd"}
A_REFUSE = frozenset((22, 24, 26))
X_MOVES = {264: "fabs", 40: "fneg", 136: "fnabs", 72: "fmr", 12: "frsp",
           14: "fctiw", 15: "fctiwz"}
X_REFUSE = frozenset((846, 814, 815, 392, 424, 456, 488))
D_FORM = {48: "lfs", 49: "lfsu", 50: "lfd", 51: "lfdu", 52: "stfs",
          53: "stfsu", 54: "stfd", 55: "stfdu"}
D_UPDATE = frozenset(("lfsu", "lfdu", "stfsu", "stfdu"))
INDEXED = {535: "lfsx", 567: "lfsux", 599: "lfdx", 631: "lfdux",
           663: "stfsx", 695: "stfsux", 727: "stfdx", 759: "stfdux", 983: "stfiwx"}
INDEXED_UPDATE = frozenset(("lfsux", "lfdux", "stfsux", "stfdux"))
INDEXED_REFUSE = frozenset((855, 887))


def decode(word):
    """Return (form, operands), or None if the word is refused."""
    word &= MASK32
    op = word >> 26
    frt = (word >> 21) & 31
    fra = (word >> 16) & 31
    frb = (word >> 11) & 31
    frc = (word >> 6) & 31
    if op == 59:
        xo = (word >> 1) & 0x1F
        if word & 1 or xo in A_REFUSE:
            return None
        name = SINGLE_A.get(xo)
        if name is None:
            return None
        if name in ("fadds", "fsubs", "fdivs"):
            if frc:
                return None
            return (name, (frt, fra, frb))
        if name == "fmuls":
            if frb:
                return None
            return (name, (frt, fra, frc))
        return (name, (frt, fra, frb, frc))
    if op == 63:
        if word & 1:
            return None
        xo5 = (word >> 1) & 0x1F
        if xo5 in A_FORM_63:
            name = DOUBLE_A[xo5]
            if name in ("fadd", "fsub", "fdiv"):
                if frc:
                    return None
                return (name, (frt, fra, frb))
            if name == "fmul":
                if frb:
                    return None
                return (name, (frt, fra, frc))
            return (name, (frt, fra, frb, frc))
        xo = (word >> 1) & 0x3FF
        if xo in A_REFUSE or xo in X_REFUSE:
            return None
        if xo in X_MOVES:
            if fra:
                return None
            return (X_MOVES[xo], (frt, frb))
        if xo in (0, 32):
            if (word >> 21) & 3:
                return None
            return ("fcmpu" if xo == 0 else "fcmpo", ((word >> 23) & 7, fra, frb))
        if xo == 583:
            if fra or frb:
                return None
            return ("mffs", (frt,))
        if xo == 711:
            if ((word >> 25) & 1) or ((word >> 16) & 1):
                return None
            return ("mtfsf", ((word >> 17) & 0xFF, frb))
        if xo == 134:
            if (word >> 21) & 3 or (word >> 16) & 31 or (word >> 11) & 1:
                return None
            return ("mtfsfi", ((word >> 23) & 7, (word >> 12) & 0xF))
        if xo in (70, 38):
            if fra or frb:
                return None
            return ("mtfsb0" if xo == 70 else "mtfsb1", ((word >> 21) & 31,))
        if xo == 64:
            if (word >> 21) & 3 or (word >> 16) & 3 or frb:
                return None
            return ("mcrfs", ((word >> 23) & 7, (word >> 18) & 7))
        return None
    if op in D_FORM:
        name = D_FORM[op]
        disp = word & 0xFFFF
        if disp & 0x8000:
            disp -= 0x10000
        if name in D_UPDATE and fra == 0:
            return None
        return (name, (frt, fra, disp))
    if op == 31:
        if word & 1:
            return None
        xo = (word >> 1) & 0x3FF
        if xo in INDEXED_REFUSE:
            return None
        name = INDEXED.get(xo)
        if name is None:
            return None
        if name in INDEXED_UPDATE and fra == 0:
            return None
        return (name, (frt, fra, frb))
    return None


# ---------------------------------------------------------------------------
# Execution helpers
# ---------------------------------------------------------------------------

def _select_nan(operand_bits):
    """NaN selection seam: frA, else frB, else frC, else the generated QNaN."""
    for bits in operand_bits:
        kind, _sign, _frac, _exp = unpack(bits, 64)
        if kind in ("qnan", "snan"):
            return bits | QNAN_BIT[64], kind == "snan"
    return GENERATED_QNAN[64], False


def _select_nan_canonical(operand_bits):
    """Mutant: every NaN result becomes the canonical QNaN."""
    return GENERATED_QNAN[64], False


def _single_to_double(word):
    """Widen a binary32 pattern to binary64 exactly."""
    kind, sign, mag, exp = unpack(word, 32)
    if kind == "zero":
        return sign << 63
    if kind == "inf":
        return (sign << 63) | (0x7FF << 52)
    if kind in ("qnan", "snan"):
        return (sign << 63) | (0x7FF << 52) | (mag << 29)
    return _round_position(sign, mag, 1, exp, 64, RN_MODE)[0]


def _double_to_single_truncate(bits):
    """Truncate a binary64 value toward zero to binary32; no flags (stfs)."""
    kind, sign, mag, exp = unpack(bits, 64)
    if kind == "zero":
        return sign << 31
    if kind == "inf":
        return (sign << 31) | (0xFF << 23)
    if kind in ("qnan", "snan"):
        frac = (mag >> 29) | (1 << 22)
        return (sign << 31) | (0xFF << 23) | frac
    result, _raised = round_pack(sign, mag, exp, 32, RZ_MODE)
    return result


def _finish(state, frt, bits, raised, fr, fi, cls=None):
    """Update FPSCR and commit the FPR, or refuse with no mutation."""
    if cls is None:
        cls = fprf_class(bits, 64)
    new, refused = fpscr_apply(state.fpscr, raised, fr, fi, cls)
    if refused:
        return UNSUPPORTED
    state.f[frt] = bits
    state.fpscr = new
    return RETIRED


def _arith_nan(state, frt, operands):
    bits, snan = _select_nan(operands)
    raised = {"vxsnan"} if snan else set()
    return _finish(state, frt, bits, raised, False, False)


def _execute_addsub(state, ops, fmt, subtract):
    frt, fra, frb = ops
    a, b = state.f[fra], state.f[frb]
    ka, sa, ma, ea = unpack(a, 64)
    kb, sb, mb, eb = unpack(b, 64)
    if ka in ("qnan", "snan") or kb in ("qnan", "snan"):
        return _arith_nan(state, frt, [a, b])
    sb = sb ^ (1 if subtract else 0)
    mode = _mode(state.fpscr)
    if ka == "inf" or kb == "inf":
        if ka == "inf" and kb == "inf" and sa != sb:
            bits, _snan = _select_nan([])
            return _finish(state, frt, bits, {"vxisi"}, False, False)
        if ka == "inf":
            bits = (sa << 63) | (0x7FF << 52)
        else:
            bits = (sb << 63) | (0x7FF << 52)
        return _finish(state, frt, bits, set(), False, False)
    sign, mag, exp = exact_add(sa, ma, ea, sb, mb, eb, mode)
    bits, raised = round_pack(sign, mag, exp, fmt, mode)
    cls = fprf_class(bits, fmt)
    if fmt == 32:
        bits = _single_to_double(bits)
    return _finish(state, frt, bits, raised, bool(raised), bool(raised), cls)


def _execute_mul(state, ops, fmt):
    frt, fra, frc = ops
    a, c = state.f[fra], state.f[frc]
    ka, sa, ma, ea = unpack(a, 64)
    kc, sc, mc, ec = unpack(c, 64)
    if ka in ("qnan", "snan") or kc in ("qnan", "snan"):
        return _arith_nan(state, frt, [a, c])
    mode = _mode(state.fpscr)
    if (ka == "inf" and kc == "zero") or (ka == "zero" and kc == "inf"):
        bits, _snan = _select_nan([])
        return _finish(state, frt, bits, {"vximz"}, False, False)
    if ka == "inf" or kc == "inf":
        bits = ((sa ^ sc) << 63) | (0x7FF << 52)
        return _finish(state, frt, bits, set(), False, False)
    sign, mag, exp = exact_mul(sa, ma, ea, sc, mc, ec)
    bits, raised = round_pack(sign, mag, exp, fmt, mode)
    cls = fprf_class(bits, fmt)
    if fmt == 32:
        bits = _single_to_double(bits)
    return _finish(state, frt, bits, raised, bool(raised), bool(raised), cls)


def _execute_div(state, ops, fmt):
    frt, fra, frb = ops
    a, b = state.f[fra], state.f[frb]
    ka, sa, ma, ea = unpack(a, 64)
    kb, sb, mb, eb = unpack(b, 64)
    if ka in ("qnan", "snan") or kb in ("qnan", "snan"):
        return _arith_nan(state, frt, [a, b])
    mode = _mode(state.fpscr)
    sign = sa ^ sb
    if ka == "inf" and kb == "inf":
        bits, _snan = _select_nan([])
        return _finish(state, frt, bits, {"vxidi"}, False, False)
    if ka == "zero" and kb == "zero":
        bits, _snan = _select_nan([])
        return _finish(state, frt, bits, {"vxzdz"}, False, False)
    if kb == "zero":
        bits = (sign << 63) | (0x7FF << 52)
        return _finish(state, frt, bits, {"zx"}, False, False)
    if ka == "inf":
        bits = (sign << 63) | (0x7FF << 52)
        return _finish(state, frt, bits, set(), False, False)
    if kb == "inf" or ka == "zero":
        bits = sign << 63
        return _finish(state, frt, bits, set(), False, False)
    bits, raised = _round_position(sign, ma, mb, ea - eb, fmt, mode)
    cls = fprf_class(bits, fmt)
    if fmt == 32:
        bits = _single_to_double(bits)
    return _finish(state, frt, bits, raised, bool(raised), bool(raised), cls)


def _execute_fma(state, ops, fmt, kind):
    frt, fra, frb, frc = ops
    a, b, c = state.f[fra], state.f[frb], state.f[frc]
    ka, sa, ma, ea = unpack(a, 64)
    kb, sb, mb, eb = unpack(b, 64)
    kc, sc, mc, ec = unpack(c, 64)
    if ka in ("qnan", "snan") or kb in ("qnan", "snan") or kc in ("qnan", "snan"):
        return _arith_nan(state, frt, [a, b, c])
    mode = _mode(state.fpscr)
    product_inf = ka == "inf" or kc == "inf"
    product_zero = ka == "zero" or kc == "zero"
    if product_inf and product_zero:
        bits, _snan = _select_nan([])
        return _finish(state, frt, bits, {"vximz"}, False, False)
    product_sign = sa ^ sc
    addend_sign = sb
    base = kind[:-1] if kind in ("fmadds", "fmsubs", "fnmadds", "fnmsubs") else kind
    if base == "fmsub":
        addend_sign ^= 1
    elif base == "fnmadd":
        product_sign ^= 1
        addend_sign ^= 1
    elif base == "fnmsub":
        product_sign ^= 1
    if product_inf or kb == "inf":
        if product_inf and kb == "inf" and product_sign != addend_sign:
            bits, _snan = _select_nan([])
            return _finish(state, frt, bits, {"vxisi"}, False, False)
        if product_inf:
            bits = (product_sign << 63) | (0x7FF << 52)
        else:
            bits = (addend_sign << 63) | (0x7FF << 52)
        return _finish(state, frt, bits, set(), False, False)
    product = exact_mul(sa, ma, ea, sc, mc, ec)
    product = (product_sign, product[1], product[2])
    addend = (addend_sign, mb, eb)
    sign, mag, exp = _fma_exact(product, addend, fmt, mode)
    bits, raised = round_pack(sign, mag, exp, fmt, mode)
    cls = fprf_class(bits, fmt)
    if fmt == 32:
        bits = _single_to_double(bits)
    return _finish(state, frt, bits, raised, bool(raised), bool(raised), cls)


def _execute_fsel(state, ops):
    frt, fra, frb, frc = ops
    kind, sign, _mag, _exp = unpack(state.f[fra], 64)
    choose_c = kind not in ("qnan", "snan") and sign == 0
    state.f[frt] = state.f[frc] if choose_c else state.f[frb]
    return RETIRED


def _execute_move(state, ops, kind):
    frt, frb = ops
    src = state.f[frb]
    if kind == "fneg":
        bits = src ^ (1 << 63)
    elif kind == "fabs":
        bits = src & ~(1 << 63)
    elif kind == "fnabs":
        bits = src | (1 << 63)
    else:
        bits = src
    state.f[frt] = bits
    return RETIRED


def _execute_frsp(state, ops):
    frt, frb = ops
    src = state.f[frb]
    kind, sign, mag, exp = unpack(src, 64)
    if kind in ("qnan", "snan"):
        frac = (mag & ~((1 << 29) - 1)) | QNAN_BIT[64]
        bits = (sign << 63) | (0x7FF << 52) | frac
        raised = {"vxsnan"} if kind == "snan" else set()
        return _finish(state, frt, bits, raised, False, False)
    if kind in ("inf", "zero"):
        return _finish(state, frt, src, set(), False, False)
    mode = _mode(state.fpscr)
    bits32, raised = round_pack(sign, mag, exp, 32, mode)
    cls = fprf_class(bits32, 32)
    bits = _single_to_double(bits32)
    return _finish(state, frt, bits, raised, bool(raised), bool(raised), cls)


def _to_int(sign, mag, exp, mode):
    """Round mag*2**exp to a signed integer; return (value, inexact)."""
    if exp >= 0:
        return (-(mag << exp) if sign else (mag << exp)), False
    whole, remainder = divmod(mag, 1 << (-exp))
    inexact = remainder != 0
    if inexact:
        half = 1 << (-exp - 1)
        if mode == RN_MODE:
            if remainder > half or (remainder == half and (whole & 1)):
                whole += 1
        elif mode == RP_MODE:
            if sign == 0:
                whole += 1
        elif mode == RM_MODE:
            if sign == 1:
                whole += 1
    return (-whole if sign else whole), inexact


def _execute_fctiw(state, ops, toward_zero):
    frt, frb = ops
    src = state.f[frb]
    kind, sign, mag, exp = unpack(src, 64)
    mode = RZ_MODE if toward_zero else _mode(state.fpscr)
    raised, fr, fi = set(), False, False
    if kind in ("qnan", "snan"):
        value = -0x80000000
        raised.add("vxcvi")
        if kind == "snan":
            raised.add("vxsnan")
        fr = fi = True
    elif kind == "inf":
        value = 0x7FFFFFFF if sign == 0 else -0x80000000
        raised.add("vxcvi")
        fr = fi = True
    elif kind == "zero":
        value = 0
    else:
        value, inexact = _to_int(sign, mag, exp, mode)
        if value > 0x7FFFFFFF:
            value = 0x7FFFFFFF
            raised.add("vxcvi")
            fr = fi = True
        elif value < -0x80000000:
            value = -0x80000000
            raised.add("vxcvi")
            fr = fi = True
        if inexact:
            raised.add("xx")
            fr = fi = True
    new, refused = fpscr_keep_fprf(state.fpscr, raised, fr, fi)
    if refused:
        return UNSUPPORTED
    state.f[frt] = value & MASK32
    state.fpscr = new
    return RETIRED


def _compare_values(ka, sa, ma, ea, kb, sb, mb, eb):
    """Compare two non-NaN values; return -1, 0 or 1."""
    if ka == "inf" and kb == "inf":
        return 0 if sa == sb else (1 if sa == 0 else -1)
    if ka == "inf":
        return -1 if sa else 1
    if kb == "inf":
        return 1 if sb else -1
    if ma == 0 and mb == 0:
        return 0
    if ma == 0:
        return -1 if sb == 0 else 1
    if mb == 0:
        return 1 if sa == 0 else -1
    if sa != sb:
        return -1 if sa else 1
    exponent = min(ea, eb)
    left = ma << (ea - exponent)
    right = mb << (eb - exponent)
    order = (left > right) - (left < right)
    return -order if sa else order


def _execute_compare(state, ops, ordered):
    bf, fra, frb = ops
    a, b = state.f[fra], state.f[frb]
    ka, sa, ma, ea = unpack(a, 64)
    kb, sb, mb, eb = unpack(b, 64)
    raised = set()
    if ka == "snan" or kb == "snan":
        raised.add("vxsnan")
    unordered = ka in ("qnan", "snan") or kb in ("qnan", "snan")
    if unordered:
        if ordered:
            raised.add("vxvc")
        field = 1
    else:
        order = _compare_values(ka, sa, ma, ea, kb, sb, mb, eb)
        field = (8 if order < 0 else 0) | (4 if order > 0 else 0) | (2 if order == 0 else 0)
    new, refused = fpscr_fpcc(state.fpscr, field, raised)
    if refused:
        return UNSUPPORTED
    set_cr_field(state, bf, field)
    state.fpscr = new
    return RETIRED


def _execute_mffs(state, ops):
    frt, = ops
    state.f[frt] = state.fpscr & MASK32
    return RETIRED


def _execute_mtfsf(state, ops):
    fm, frb = ops
    source = state.f[frb] & MASK32
    mask = 0
    for i in range(8):
        if (fm >> (7 - i)) & 1:
            mask |= 0xF << (28 - 4 * i)
    writable = mask & ~(FEX | VX)
    old = state.fpscr
    new = (old & ~writable) | (source & writable)
    if (new & STICKY) & ~(old & STICKY):
        new |= FX
    state.fpscr = derived_fpscr(new)
    return RETIRED


def _execute_mtfsfi(state, ops):
    bf, u = ops
    shift = 28 - 4 * bf
    writable = (0xF << shift) & ~(FEX | VX)
    old = state.fpscr
    new = (old & ~writable) | ((u << shift) & writable)
    if (new & STICKY) & ~(old & STICKY):
        new |= FX
    state.fpscr = derived_fpscr(new)
    return RETIRED


def _execute_mtfsb(state, ops, set_bit):
    bt, = ops
    if bt in (1, 2):
        return RETIRED
    target = 1 << (31 - bt)
    old = state.fpscr
    if set_bit:
        new = old | target
        if (target & STICKY) and not (old & target):
            new |= FX
    else:
        new = old & ~target
    state.fpscr = derived_fpscr(new)
    return RETIRED


def _execute_mcrfs(state, ops):
    bf, bfa = ops
    shift = 28 - 4 * bfa
    field = (state.fpscr >> shift) & 0xF
    clear = (0xF << shift) & ~(FEX | VX)
    state.fpscr = derived_fpscr(state.fpscr & ~clear)
    set_cr_field(state, bf, field)
    return RETIRED


def _execute_load(state, ops, indexed, width, update):
    frt, ra, off = ops
    base = 0 if ra == 0 else state.r[ra]
    offset = state.r[off] if indexed else off
    ea = (base + offset) & MASK32
    if not state.mapped(ea, width) or ea % width:
        return MEMFAULT
    data = state.read(ea, width)
    if width == 4:
        state.f[frt] = _single_to_double(int.from_bytes(data, "big"))
    else:
        state.f[frt] = int.from_bytes(data, "big")
    if update:
        state.r[ra] = ea
    return RETIRED


def _execute_store(state, ops, indexed, width, update):
    frt, ra, off = ops
    base = 0 if ra == 0 else state.r[ra]
    offset = state.r[off] if indexed else off
    ea = (base + offset) & MASK32
    if not state.mapped(ea, width) or ea % width:
        return MEMFAULT
    if width == 4:
        data = _double_to_single_truncate(state.f[frt]).to_bytes(4, "big")
    else:
        data = state.f[frt].to_bytes(8, "big")
    state.write(ea, data)
    if update:
        state.r[ra] = ea
    return RETIRED


def _execute_stfiwx(state, ops):
    frt, ra, rb = ops
    ea = ((0 if ra == 0 else state.r[ra]) + state.r[rb]) & MASK32
    if not state.mapped(ea, 4) or ea % 4:
        return MEMFAULT
    state.write(ea, (state.f[frt] & MASK32).to_bytes(4, "big"))
    return RETIRED


def execute(form, ops, state):
    if not (state.msr & GC_MSR_FP):
        return UNSUPPORTED
    if form in ("fadd", "fsub", "fadds", "fsubs"):
        return _execute_addsub(state, ops, 32 if form in SINGLE_FORMS else 64,
                               form in ("fsub", "fsubs"))
    if form in ("fmul", "fmuls"):
        return _execute_mul(state, ops, 32 if form in SINGLE_FORMS else 64)
    if form in ("fdiv", "fdivs"):
        return _execute_div(state, ops, 32 if form in SINGLE_FORMS else 64)
    if form in ("fmadd", "fmsub", "fnmadd", "fnmsub", "fmadds", "fmsubs",
                "fnmadds", "fnmsubs"):
        return _execute_fma(state, ops, 32 if form in SINGLE_FORMS else 64, form)
    if form == "fsel":
        return _execute_fsel(state, ops)
    if form in ("fabs", "fneg", "fnabs", "fmr"):
        return _execute_move(state, ops, form)
    if form == "frsp":
        return _execute_frsp(state, ops)
    if form in ("fctiw", "fctiwz"):
        return _execute_fctiw(state, ops, form == "fctiwz")
    if form in ("fcmpu", "fcmpo"):
        return _execute_compare(state, ops, form == "fcmpo")
    if form == "mffs":
        return _execute_mffs(state, ops)
    if form == "mtfsf":
        return _execute_mtfsf(state, ops)
    if form == "mtfsfi":
        return _execute_mtfsfi(state, ops)
    if form == "mtfsb0":
        return _execute_mtfsb(state, ops, False)
    if form == "mtfsb1":
        return _execute_mtfsb(state, ops, True)
    if form == "mcrfs":
        return _execute_mcrfs(state, ops)
    if form in D_FORM.values():
        width = 4 if "fs" in form else 8
        update = form in D_UPDATE
        if form.startswith("l"):
            return _execute_load(state, ops, False, width, update)
        return _execute_store(state, ops, False, width, update)
    if form == "stfiwx":
        return _execute_stfiwx(state, ops)
    if form in INDEXED.values():
        width = 4 if "fs" in form else 8
        update = form in INDEXED_UPDATE
        if form.startswith("l"):
            return _execute_load(state, ops, True, width, update)
        return _execute_store(state, ops, True, width, update)
    return UNSUPPORTED


# ---------------------------------------------------------------------------
# Text forms
# ---------------------------------------------------------------------------

HEX8 = re.compile(r"^[0-9a-f]{8}$")
HEX16 = re.compile(r"^[0-9a-f]{16}$")
MEMKEY = re.compile(r"^m@([0-9a-f]{8})$")
MEMVAL = re.compile(r"^(?:[0-9a-f]{2})+$")
GPRKEYS = {"r%d" % i: i for i in range(32)}
FPRKEYS = {"f%d" % i: i for i in range(32)}
SCALARS = ("cr", "xer", "lr", "ctr", "msr")


def parse_assignments(items, allow_pc):
    """Parse key=value items into (scalars, memory)."""
    values, memory, seen = {}, {}, set()
    for item in items:
        key, sep, value = item.partition("=")
        if not sep or key in seen:
            raise ValueError("bad or duplicate item: " + item)
        seen.add(key)
        match = MEMKEY.match(key)
        if match:
            if not MEMVAL.match(value):
                raise ValueError("bad memory value: " + item)
            start = int(match.group(1), 16)
            for i, byte in enumerate(bytes.fromhex(value)):
                if start + i in memory or start + i > MASK32:
                    raise ValueError("overlapping or wrapping memory: " + item)
                memory[start + i] = byte
            continue
        if key in FPRKEYS:
            if not HEX16.match(value):
                raise ValueError("bad FPR value: " + item)
            values[key] = int(value, 16)
        elif key == "fpscr":
            if not HEX8.match(value):
                raise ValueError("bad fpscr value: " + item)
            values[key] = int(value, 16)
        elif key in GPRKEYS or key in SCALARS or (allow_pc and key == "pc"):
            if not HEX8.match(value):
                raise ValueError("bad register value: " + item)
            values[key] = int(value, 16)
        else:
            raise ValueError("unknown key: " + key)
    return values, memory


def overlay(state, values, memory):
    for key, value in values.items():
        if key in FPRKEYS:
            state.f[FPRKEYS[key]] = value
        elif key in GPRKEYS:
            state.r[GPRKEYS[key]] = value
        elif key == "fpscr":
            state.fpscr = value
        else:
            setattr(state, key, value)
    state.mem.update(memory)


def build_state(inputs):
    state = State()
    if inputs != "-":
        overlay(state, *parse_assignments(inputs.split(","), False))
    return state


def format_out(stop, before, after):
    parts = ["stop=" + stop]
    for i in range(32):
        if before.f[i] != after.f[i]:
            parts.append("f%d=%016x" % (i, after.f[i]))
    if before.fpscr != after.fpscr:
        parts.append("fpscr=%08x" % after.fpscr)
    for i in range(32):
        if before.r[i] != after.r[i]:
            parts.append("r%d=%08x" % (i, after.r[i]))
    for key in SCALARS:
        if getattr(before, key) != getattr(after, key):
            parts.append("%s=%08x" % (key, getattr(after, key)))
    if stop == RETIRED:
        parts.append("pc=%08x" % after.pc)
    changed = sorted(a for a in after.mem if after.mem[a] != before.mem.get(a, 0))
    runs = []
    for address in changed:
        if runs and runs[-1][0] + len(runs[-1][1]) == address:
            runs[-1][1].append(after.mem[address])
        else:
            runs.append((address, bytearray([after.mem[address]])))
    parts.extend("m@%08x=%s" % (a, bytes(d).hex()) for a, d in runs)
    return ",".join(parts)


def run(word, inputs):
    """Return (stop, state before, state after)."""
    before = build_state(inputs)
    decoded = decode(word)
    if decoded is None:
        return UNSUPPORTED, before, before.copy()
    working = before.copy()
    stop = execute(decoded[0], decoded[1], working)
    if stop == RETIRED:
        working.pc = (working.pc + 4) & MASK32
    after = working if stop == RETIRED else before.copy()
    after.accesses = working.accesses
    return stop, before, after


def expect(word, inputs):
    """Return the text after "out:" for a word and the text after "in:"."""
    stop, before, after = run(word, inputs)
    return format_out(stop, before, after)


# ---------------------------------------------------------------------------
# AST gate
# ---------------------------------------------------------------------------

def dotted_name(func):
    """The dotted name of a call target, or an empty string."""
    parts = []
    while isinstance(func, ast.Attribute):
        parts.append(func.attr)
        func = func.value
    if isinstance(func, ast.Name):
        parts.append(func.id)
        return ".".join(reversed(parts))
    return ""


def inside_self_test(node, parents):
    """True when node is nested in a declared self-test function."""
    current = node
    while current in parents:
        current = parents[current]
        if isinstance(current, ast.FunctionDef) and current.name in SELF_TEST_FUNCS:
            return True
    return False


def scan_ast(source_text):
    """Reject host floating point in a source string; return the parsed tree."""
    tree = ast.parse(source_text)
    parents = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise ValueError("float literal at line %d" % node.lineno)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            raise ValueError("true division at line %d" % node.lineno)
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS:
                    raise ValueError("import not allowed: " + alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level or not node.module:
                raise ValueError("relative import not allowed")
            if node.module.split(".")[0] not in ALLOWED_IMPORTS:
                raise ValueError("import not allowed: " + node.module)
        if isinstance(node, ast.Call):
            name = dotted_name(node.func)
            if name in FORBIDDEN_CALLS:
                raise ValueError("host-FP call: " + name)
            if name == "Fraction" and not inside_self_test(node, parents):
                raise ValueError("Fraction outside the self-test")
    return tree


AST_CONTROLS = (
    ("float literal", "value = 1.5\n", "float literal"),
    ("true division", "value = 4 / 2\n", "true division"),
    ("forbidden import", "import struct\n", "import not allowed: struct"),
    ("host-FP call", "value = math.sqrt(4)\n", "host-FP call: math.sqrt"),
    ("round call", "value = round(4)\n", "host-FP call: round"),
    ("Fraction outside the self-test", "value = Fraction(1, 2)\n",
     "Fraction outside the self-test"),
)


def ast_negative_controls():
    for label, source, reason in AST_CONTROLS:
        message = rejected(scan_ast, source)
        if message is None or reason not in message:
            raise ValueError("AST control not rejected: %s (%s)" % (label, message))


def command_check_ast():
    source = read_text("tools/fpu_reference.py")
    scan_ast(source)
    print("FPU_REF_AST_PASS files=1")


# ---------------------------------------------------------------------------
# Inventory and encodings
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = "fixtures/fpu-oracle"
VECTORS = FIXTURES + "/vectors.txt"
ANSWERS = FIXTURES + "/known-answers.txt"
BULK = FIXTURES + "/bulk-digests.txt"
INVENTORY = FIXTURES + "/inventory.tsv"
FPU_WORDS = FIXTURES + "/encodings.json"
CPU_WORDS = "fixtures/cpu-oracle/encodings.json"
COLUMNS = ["form_id", "disposition", "encoding", "asm", "source", "note"]
ADMITS = 49
REFUSES = 16


def read_text(name, limit=MAX_BYTES):
    path = ROOT.joinpath(name)
    if not path.is_file():
        raise ValueError("missing file: " + name)
    data = path.read_bytes()
    if len(data) > limit:
        raise ValueError("file over the limit: " + name)
    if not data.isascii() or b"\r" in data:
        raise ValueError("not ASCII with LF endings: " + name)
    return data.decode("ascii")


def check_size(text):
    if len(text.encode("ascii")) > MAX_BYTES:
        raise ValueError("file over 4 MiB")


def load_forms():
    """Return (rows, order, refuse_words, not_assembled) from the frozen fixtures."""
    text = read_text(INVENTORY)
    rows, order, header = {}, [], False
    for line in text.split("\n"):
        if not line or line.startswith("#"):
            continue
        cells = line.split("\t")
        if not header:
            require(cells == COLUMNS, "unknown inventory header")
            header = True
            continue
        require(len(cells) == len(COLUMNS), "unknown inventory field: " + line)
        form, disposition, encoding = cells[0], cells[1], cells[2]
        require(form not in rows, "duplicate form_id: " + form)
        require(disposition in ("admit", "refuse"), "unknown disposition: " + form)
        require(encoding in ("cpu", "fpu", "none"), "unknown encoding: " + form)
        rows[form] = {"disposition": disposition, "encoding": encoding}
        order.append(form)
    require(len(rows) == ADMITS + REFUSES, "inventory row count")
    require(sum(1 for row in rows.values() if row["disposition"] == "admit") == ADMITS,
            "inventory admit count")
    words = {}
    for name in (FPU_WORDS, CPU_WORDS):
        data = json.loads(read_text(name))
        for entry in data["words"]:
            words[entry["form_id"]] = int(entry["word"], 16)
    not_assembled = {entry["form_id"] for entry in
                     json.loads(read_text(FPU_WORDS)).get("not_assembled", [])}
    refuse_words = {}
    for form in order:
        if rows[form]["disposition"] != "refuse":
            continue
        if form in words and form not in not_assembled:
            refuse_words[form] = words[form]
        else:
            not_assembled.add(form)
    return rows, order, refuse_words, not_assembled

# ---------------------------------------------------------------------------
# Parsers and validation
# ---------------------------------------------------------------------------

CASE = re.compile(r"^([a-z0-9_.]+)/([1-9][0-9]*)$")
CITE = re.compile(r"^(PEM|750CL):[A-Z0-9]+(\.[0-9]+)*"
                  r"(\+(PEM|750CL):[A-Z0-9]+(\.[0-9]+)*)*$")


def parse_cases(text, known, rows, refuse_words):
    """Parse the vector grammar; known answers add cite= and edge=."""
    check_size(text)
    cases, ids = [], set()
    for line in text.split("\n"):
        if not line or line.startswith("#"):
            continue
        fields = line.split(" ")
        names = ["case=", "word=", "label=", "in:", "out:"]
        if known:
            names += ["cite=", "edge="]
        if len(fields) != len(names):
            raise ValueError("unknown, missing or duplicate field: " + line)
        case = {}
        for field, prefix in zip(fields, names):
            if not field.startswith(prefix):
                raise ValueError("unknown field: " + field)
            case[prefix[:-1]] = field[len(prefix):]
        ident = case["case"]
        match = CASE.match(ident)
        if not match or ident in ids:
            raise ValueError("bad or duplicate case id: " + ident)
        ids.add(ident)
        form = case["form"] = match.group(1)
        require(form in rows, "case for unknown form: " + ident)
        if not HEX8.match(case["word"]):
            raise ValueError("bad word: " + ident)
        word = int(case["word"], 16)
        decoded = decode(word)
        if rows[form]["disposition"] == "admit":
            if decoded is not None and decoded[0] != form:
                raise ValueError("word does not decode to form: " + ident)
            if decoded is None and case["label"] not in DECODE_REFUSED_LABELS:
                raise ValueError("word does not decode to form: " + ident)
        else:
            if decoded is not None:
                raise ValueError("refused word decodes: " + ident)
            if form in refuse_words:
                require(word == refuse_words[form],
                        "refused word differs from its encoding: " + ident)
        if case["label"] not in POLICY_LABELS:
            raise ValueError("unknown label: " + ident)
        head = case["out"].split(",")[0]
        require(head.startswith("stop="), "missing stop: " + ident)
        case["stop"] = head[5:]
        require(case["stop"] in STOPS, "unknown stop: " + ident)
        if known:
            if not CITE.match(case["cite"]):
                raise ValueError("bad cite: " + ident)
            tags = [] if case["edge"] == "-" else case["edge"].split(",")
            if not set(tags) <= set(EDGE_TAGS) or len(set(tags)) != len(tags):
                raise ValueError("bad edge tags: " + ident)
            case["tags"] = tags
        cases.append(case)
    return cases


def validate_vectors(text, rows, refuse_words, not_assembled):
    cases = parse_cases(text, False, rows, refuse_words)
    if len(cases) > MAX_CASES:
        raise ValueError("too many cases")
    for case in cases:
        stop, before, after = run(int(case["word"], 16), case["in"])
        if format_out(stop, before, after) != case["out"]:
            raise ValueError("vector differs from model: " + case["case"])
    covered = {case["form"] for case in cases}
    retired = {case["form"] for case in cases if case["stop"] == RETIRED}
    for form, row in rows.items():
        if row["disposition"] == "admit" and form not in covered:
            raise ValueError("admit form with no vector: " + form)
        if row["disposition"] == "admit" and form not in retired:
            raise ValueError("admit form with no retired vector: " + form)
        if row["disposition"] == "refuse" and form in refuse_words and form not in covered:
            raise ValueError("refuse form with no vector: " + form)
        if row["disposition"] == "refuse" and form in not_assembled and form in covered:
            raise ValueError("not-assembled form has a vector: " + form)
    labelled = {case["label"] for case in cases}
    missing = [label for label in POLICY_LABELS if label not in labelled]
    if missing:
        raise ValueError("policy label with no case: " + min(missing))
    expected_stops = EXPECTED_STOPS
    for case in cases:
        if case["stop"] != expected_stops[case["label"]]:
            raise ValueError("label/stop mismatch: " + case["case"])
    admits = sum(1 for case in cases if case["stop"] == RETIRED)
    refuses = sum(1 for case in cases if case["stop"] != RETIRED)
    if admits < ADMIT_CASES_MIN:
        raise ValueError("fewer than %d admit cases: %d" % (ADMIT_CASES_MIN, admits))
    if refuses < REFUSE_CASES_MIN:
        raise ValueError("fewer than %d refuse cases: %d" % (REFUSE_CASES_MIN, refuses))
    return cases


def _case_mode(case):
    if case["in"] == "-":
        return RN_MODE
    values, _memory = parse_assignments(case["in"].split(","), False)
    return values.get("fpscr", 0) & 3


def validate_known(text, rows):
    cases = parse_cases(text, True, rows, {})
    for case in cases:
        stop, before, after = run(int(case["word"], 16), case["in"])
        items = case["out"].split(",")
        if not items[0].startswith("stop=") or items[0][5:] not in STOPS:
            raise ValueError("bad stop: " + case["case"])
        values, memory = parse_assignments(items[1:], True)
        if (items[0][5:] == RETIRED) != ("pc" in values):
            raise ValueError("pc listing rule: " + case["case"])
        wanted = before.copy()
        overlay(wanted, values, memory)
        if items[0][5:] != stop or not wanted.same(after):
            raise ValueError("known answer disagrees: %s model says %s"
                             % (case["case"], format_out(stop, before, after)))
    admitted = {form for form, row in rows.items() if row["disposition"] == "admit"}
    missing = admitted - {case["form"] for case in cases}
    if missing:
        raise ValueError("admit row with no known answer: " + min(missing))
    tags = {tag for case in cases for tag in case["tags"]}
    absent = set(REQUIRED_EDGES) - tags
    if absent:
        raise ValueError("edge tag with no known answer: " + min(absent))
    modes = {_case_mode(case) for case in cases if "directed_round" in case["tags"]}
    if not {RZ_MODE, RP_MODE, RM_MODE} <= modes:
        raise ValueError("directed rounding modes are not all exercised")
    return cases


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

def _a(op, frt, fra, frb, frc, xo, rc=0):
    return ((op << 26) | (frt << 21) | (fra << 16) | (frb << 11)
            | (frc << 6) | (xo << 1) | rc)


def _x(xo, frt=0, fra=0, frb=0, frc=0, rc=0, op=31):
    return ((op << 26) | (frt << 21) | (fra << 16) | (frb << 11)
            | (frc << 6) | (xo << 1) | rc)


def _d(op, frt, ra, disp):
    return (op << 26) | (frt << 21) | (ra << 16) | (disp & 0xFFFF)


def admit_word(form):
    """One minimal positive encoding for each admitted form."""
    if form in ("fadd", "fadds"):
        return _a(63 if form == "fadd" else 59, 3, 4, 5, 0, 21)
    if form in ("fsub", "fsubs"):
        return _a(63 if form == "fsub" else 59, 3, 4, 5, 0, 20)
    if form in ("fmul", "fmuls"):
        return _a(63 if form == "fmul" else 59, 3, 4, 0, 5, 25)
    if form in ("fdiv", "fdivs"):
        return _a(63 if form == "fdiv" else 59, 3, 4, 5, 0, 18)
    fma = {"fmadd": (63, 29), "fmadds": (59, 29), "fmsub": (63, 28),
           "fmsubs": (59, 28), "fnmadd": (63, 31), "fnmadds": (59, 31),
           "fnmsub": (63, 30), "fnmsubs": (59, 30)}
    if form in fma:
        op, xo = fma[form]
        return _a(op, 3, 4, 6, 5, xo)
    if form == "fsel":
        return _a(63, 3, 4, 6, 5, 23)
    moves = {"fabs": 264, "fneg": 40, "fnabs": 136, "fmr": 72, "frsp": 12,
             "fctiw": 14, "fctiwz": 15}
    if form in moves:
        return _x(moves[form], 3, 0, 4, op=63)
    if form == "fcmpo":
        return _x(32, 1 << 2, 4, 5, op=63)
    if form == "fcmpu":
        return _x(0, 2 << 2, 4, 5, op=63)
    if form == "mffs":
        return _x(583, 3, op=63)
    if form == "mtfsf":
        return _x(711, 0, 0, 4, op=63) | (0xFF << 17)
    if form == "mtfsfi":
        return _x(134, 7 << 2, 0, 3 << 1, op=63)
    if form == "mtfsb0":
        return _x(70, 3, op=63)
    if form == "mtfsb1":
        return _x(38, 3, op=63)
    if form == "mcrfs":
        return _x(64, 1 << 2, 1 << 2, 0, op=63)
    d_form = {"lfs": 48, "lfsu": 49, "lfd": 50, "lfdu": 51, "stfs": 52,
              "stfsu": 53, "stfd": 54, "stfdu": 55}
    if form in d_form:
        disp = 4 if form in D_UPDATE else 0
        return _d(d_form[form], 3, 4, disp)
    indexed = {"lfsx": 535, "lfsux": 567, "lfdx": 599, "lfdux": 631,
               "stfsx": 663, "stfsux": 695, "stfdx": 727, "stfdux": 759,
               "stfiwx": 983}
    if form in indexed:
        return _x(indexed[form], 3, 4, 5)
    raise ValueError("no admit encoder for " + form)


# ---------------------------------------------------------------------------
# Structured vector generation
# ---------------------------------------------------------------------------

# Binary64 bit patterns used as operands. They are literals, never host floats.
PZERO = 0x0000000000000000
NZERO = 0x8000000000000000
ONE = 0x3ff0000000000000
NEG_ONE = 0xbff0000000000000
TWO = 0x4000000000000000
NEG_TWO = 0xc000000000000000
THREE = 0x4008000000000000
NEG_THREE = 0xc008000000000000
HALF = 0x3fe0000000000000
THIRD = 0x3fd5555555555555
TENTH = 0x3fb999999999999a
MAX = 0x7fefffffffffffff
NEG_MAX = 0xffefffffffffffff
MIN_NORMAL = 0x0010000000000000
NEG_MIN_NORMAL = 0x8010000000000000
MIN_SUB = 0x0000000000000001
NEG_MIN_SUB = 0x8000000000000001
INF = 0x7ff0000000000000
NEG_INF = 0xfff0000000000000
QNAN = 0x7ff8000000000001
SNAN = 0x7ff0000000000001
BIG = 0x7fe0000000000000
NEG_BIG = 0xffe0000000000000
# Operands chosen so that a directed rounding differs from nearest: a tie and a
# value just above a midpoint, for both binary64 and binary32 results.
P2_24 = 0x3e70000000000000
P3_24 = 0x3e88000000000000
NEG_P2_24 = 0xbe70000000000000
NEG_P3_24 = 0xbe88000000000000
P2_53 = 0x3ca0000000000000
P3_53 = 0x3cb8000000000000
NEG_P2_53 = 0xbca0000000000000
NEG_P3_53 = 0xbcb8000000000000
ONE_MINUS_2_24 = 0x3fefffffe0000000
ONE_MINUS_2_53 = 0x3fefffffffffffff
ONE_PLUS_2_52 = 0x3ff0000000000001
ONE_PLUS_2_24 = 0x3ff0000010000000

# A structured operand pool per binary form. Each pair is chosen for one
# property: exact, inexact, overflow, underflow, subnormal, signed zero, NaN,
# SNaN or an invalid operation. The generator emits all four rounding modes for
# every pair, which is the mode-discrimination property.
ADD_PAIRS = (
    (PZERO, NZERO), (ONE, TWO), (NEG_ONE, TWO), (ONE, THIRD), (MAX, MAX),
    (NEG_MAX, NEG_MAX), (MIN_NORMAL, NEG_MIN_SUB), (MIN_SUB, MIN_SUB),
    (MIN_SUB, NEG_MIN_SUB), (INF, NEG_INF), (INF, ONE), (NEG_INF, NEG_INF),
    (QNAN, ONE), (SNAN, ONE), (HALF, HALF), (TENTH, ONE), (BIG, BIG),
    (NEG_MIN_SUB, MIN_SUB), (MAX, NEG_MAX), (MIN_NORMAL, MIN_NORMAL),
    (ONE, P2_53), (ONE, NEG_P2_53), (ONE, P3_53), (ONE, NEG_P3_53),
    (ONE, P2_24), (ONE, NEG_P2_24), (ONE, P3_24), (ONE, NEG_P3_24),
)
MUL_PAIRS = (
    (PZERO, ONE), (NZERO, ONE), (ONE, TWO), (NEG_ONE, TWO), (ONE, THIRD),
    (MAX, TWO), (NEG_MAX, TWO), (MIN_NORMAL, HALF), (MIN_SUB, HALF),
    (INF, PZERO), (NZERO, INF), (INF, TWO), (INF, NEG_TWO), (QNAN, ONE),
    (SNAN, ONE), (HALF, HALF), (BIG, BIG), (MIN_NORMAL, MIN_NORMAL),
    (NEG_MIN_SUB, MIN_SUB), (THREE, THIRD),
    (ONE_PLUS_2_52, ONE_PLUS_2_52), (ONE_PLUS_2_24, ONE_PLUS_2_24),
)
DIV_PAIRS = (
    (ONE, TWO), (NEG_ONE, TWO), (ONE, THREE), (TWO, THREE), (MAX, HALF),
    (NEG_MAX, HALF), (MIN_NORMAL, TWO), (MIN_SUB, TWO), (PZERO, PZERO),
    (INF, INF), (ONE, PZERO), (NEG_ONE, PZERO), (INF, TWO), (ONE, INF),
    (QNAN, ONE), (SNAN, ONE), (MIN_NORMAL, MIN_NORMAL), (THREE, TWO),
    (MIN_SUB, MIN_NORMAL), (HALF, THIRD),
    (ONE, ONE_MINUS_2_53), (ONE, ONE_MINUS_2_24),
)
# Triples are (frA, frB, frC): the exact value is frA * frC + frB before the
# form's sign rules. They cover FMA cancellation, one-rounding vs two, overflow
# that only the exact product avoids, subnormal and underflow, and invalid forms.
FMA_TRIPLES = (
    (ONE, ONE, ONE), (TWO, ONE, THREE), (NEG_ONE, ONE, ONE), (HALF, PZERO, HALF),
    (ONE, NEG_ONE, THIRD), (MAX, NEG_MAX, TWO), (MIN_NORMAL, PZERO, HALF),
    (MIN_SUB, PZERO, HALF), (INF, ONE, PZERO), (INF, NEG_INF, ONE),
    (INF, ONE, ONE), (QNAN, ONE, ONE), (SNAN, ONE, ONE), (BIG, NEG_BIG, BIG),
    (NEG_MIN_SUB, MIN_SUB, ONE), (THREE, NEG_ONE, THIRD), (MIN_NORMAL,
    NEG_MIN_NORMAL, ONE), (HALF, NEG_ONE, TWO), (ONE, THREE, TWO),
    (THIRD, NEG_ONE, THREE), (THIRD, ONE, ONE), (THIRD, NEG_ONE, ONE),
    (THREE, HALF, THIRD),
)

SINGLE_BYTES = ("40400000", "c0400000", "00000000", "80000000", "7f800000",
                "7fc00001", "00000001", "7f7fffff", "3f800000", "bf800000")
DOUBLE_BYTES = ("4008000000000000", "c008000000000000", "0000000000000000",
                "8000000000000000", "7ff0000000000000", "7ff8000000000001",
                "0000000000000001", "7fefffffffffffff", "3ff0000000000000",
                "bff0000000000000")
LOAD_ADDRESSES = (0x80100000, 0x80100008, 0x80100010, 0x80100020, 0x80100040,
                  0x80100080, 0x80100100, 0x80100200, 0x80100400, 0x80100800)
STORE_ADDRESSES = (0x80100000, 0x80100008, 0x80100010, 0x80100020, 0x80100040,
                   0x80100080, 0x80100100, 0x80100200, 0x80100400, 0x80100800)


class Builder:
    """Collect generated cases in order and number each form independently."""

    def __init__(self):
        self.lines = []
        self.counts = {}

    def add(self, form, word, inputs, label="-"):
        self.counts[form] = self.counts.get(form, 0) + 1
        self.lines.append("case=%s/%d word=%08x label=%s in:%s out:%s"
                          % (form, self.counts[form], word, label, inputs,
                             expect(word, inputs)))


def _mode_inputs(registers, mode):
    parts = ["%s=%016x" % (name, value) for name, value in registers]
    parts.append("fpscr=%08x" % mode)
    return ",".join(parts)


def _add_arithmetic(builder, form):
    triple = form.startswith(("fmadd", "fmsub", "fnmadd", "fnmsub"))
    pairs = FMA_TRIPLES if triple else (
        ADD_PAIRS if form in ("fadd", "fadds", "fsub", "fsubs")
        else MUL_PAIRS if form in ("fmul", "fmuls") else DIV_PAIRS)
    word = admit_word(form)
    for operands in pairs:
        if triple:
            fra, frb, frc = operands
            registers = [("f4", fra), ("f5", frc), ("f6", frb)]
        else:
            fra, frb = operands
            registers = [("f4", fra), ("f5", frb)]
        for mode in (RN_MODE, RZ_MODE, RP_MODE, RM_MODE):
            builder.add(form, word, _mode_inputs(registers, mode))


def _add_fsel(builder):
    word = admit_word("fsel")
    # frA = f4 selects: a non-NaN non-negative value chooses frC = f5, else frB = f6.
    scenarios = ((ONE, THREE, TWO), (NEG_ONE, THREE, TWO), (PZERO, THREE, TWO),
                 (NZERO, THREE, TWO), (QNAN, THREE, TWO), (SNAN, THREE, TWO),
                 (INF, THREE, TWO), (NEG_INF, THREE, TWO))
    for selector, frc, frb in scenarios:
        builder.add("fsel", word, "f4=%016x,f5=%016x,f6=%016x,fpscr=00000000"
                    % (selector, frc, frb))


def _add_move(builder, form):
    word = admit_word(form)
    for source in (THREE, NEG_THREE, PZERO, NZERO, INF, NEG_INF, QNAN, SNAN,
                   MIN_SUB, MAX):
        builder.add(form, word, "f4=%016x,fpscr=00000000" % source)


def _add_frsp(builder):
    word = admit_word("frsp")
    sources = (0x3ff0000000000001, THREE, NEG_THREE, QNAN, SNAN, MAX, NEG_MAX,
               MIN_NORMAL, MIN_SUB, PZERO, NZERO, INF)
    for source in sources:
        builder.add("frsp", word, "f4=%016x,fpscr=00000000" % source)
    for mode in (RZ_MODE, RP_MODE, RM_MODE):
        builder.add("frsp", word, "f4=%016x,fpscr=%08x" % (THIRD, mode))


def _add_fctiw(builder, form):
    word = admit_word(form)
    sources = (0x400d99999999999a, 0xc00d99999999999a, 0x41e0000000000000,
               0xc1e0000000000000, QNAN, SNAN, INF, NEG_INF, 0x4014000000000000,
               PZERO, NZERO, 0x3fe0000000000000)
    for source in sources:
        builder.add(form, word, "f4=%016x,fpscr=00000000" % source)
    for mode in (RZ_MODE, RP_MODE, RM_MODE):
        builder.add(form, word, "f4=%016x,fpscr=%08x" % (0x4004000000000000, mode))


def _add_compare(builder, form):
    word = admit_word(form)
    pairs = ((ONE, TWO), (TWO, ONE), (ONE, ONE), (QNAN, ONE), (SNAN, ONE),
             (PZERO, NZERO), (INF, INF), (INF, ONE), (NEG_INF, ONE),
             (MIN_SUB, PZERO))
    for fra, frb in pairs:
        builder.add(form, word, "f4=%016x,f5=%016x,fpscr=00000000" % (fra, frb))


def _add_mffs(builder):
    word = admit_word("mffs")
    for fpscr in (0x00000000, 0x00004000, 0x90000000, 0x82064000):
        builder.add("mffs", word, "fpscr=%08x" % fpscr)


def _add_mtfsf(builder):
    word = admit_word("mtfsf")
    for source, fpscr in ((0x0000000000000000, 0x00004000),
                          (0x9000000000000000, 0x00000000),
                          (0x0000000000000003, 0x00000000),
                          (0x0000000080000000, 0x00000000),
                          (0x0000000000000000, 0x90000000),
                          (0x0000000000000000, 0x0000c000)):
        builder.add("mtfsf", word, "f4=%016x,fpscr=%08x" % (source, fpscr))


def _add_mtfsfi(builder):
    word = admit_word("mtfsfi")
    for fpscr in (0x00000000, 0x90000000, 0x82064000, 0x0000c000):
        builder.add("mtfsfi", word, "fpscr=%08x" % fpscr)


def _add_mtfsb(builder, form):
    word = admit_word(form)
    for fpscr in (0x00000000, 0x90000000, 0x82064000, 0x00004000):
        builder.add(form, word, "fpscr=%08x" % fpscr)


def _add_mcrfs(builder):
    word = admit_word("mcrfs")
    for fpscr in (0x0a000000, 0x90000000, 0x82064000, 0x00000000):
        builder.add("mcrfs", word, "fpscr=%08x" % fpscr)


def _add_load(builder, form, width, update, indexed):
    word = admit_word(form)
    bytes_table = SINGLE_BYTES if width == 4 else DOUBLE_BYTES
    for index, address in enumerate(LOAD_ADDRESSES):
        data = bytes_table[index]
        if indexed:
            # A nonzero rB proves the effective address is (rA|0)+rB, not rA alone: r4 is
            # address-0x100 and r5 is 0x100, so the EA is the same address as the D-form case.
            builder.add(form, word, "r4=%08x,r5=00000100,m@%08x=%s"
                        % ((address - 0x100) & MASK32, address, data))
        elif update:
            builder.add(form, word, "r4=%08x,m@%08x=%s"
                        % ((address - 4) & MASK32, address, data))
        else:
            builder.add(form, word, "r4=%08x,m@%08x=%s" % (address, address, data))


def _add_store(builder, form, width, update, indexed):
    word = admit_word(form)
    for index, address in enumerate(STORE_ADDRESSES):
        data = DOUBLE_BYTES[index]
        if indexed:
            builder.add(form, word, "f3=%s,r4=%08x,r5=00000100"
                        % (data, (address - 0x100) & MASK32))
        elif update:
            builder.add(form, word, "f3=%s,r4=%08x"
                        % (data, (address - 4) & MASK32))
        else:
            builder.add(form, word, "f3=%s,r4=%08x" % (data, address))


def _add_stfiwx(builder):
    word = admit_word("stfiwx")
    for index, address in enumerate(STORE_ADDRESSES):
        builder.add("stfiwx", word, "f3=%s,r4=%08x,r5=00000100"
                    % (DOUBLE_BYTES[index], (address - 0x100) & MASK32))


def _refuse_words(builder, order, refuse_words):
    for form in order:
        if form in refuse_words:
            builder.add(form, refuse_words[form], "-", "project_unlisted_refused")


# Reserved-field variants of admitted words. Each field is one the decoder must
# reject: an unused FRC, an unused FRB, an unused FRA, the Rc bit, or a fixed bit.
RESERVED_FIELDS = (
    ("fadd", "frc"), ("fadd", "rc"), ("fadds", "frc"), ("fadds", "rc"),
    ("fsub", "frc"), ("fsubs", "frc"), ("fmul", "frb"), ("fmuls", "frb"),
    ("fmadd", "rc"), ("fmadds", "rc"), ("fmsub", "rc"), ("fmsubs", "rc"),
    ("fnmadd", "rc"), ("fnmadds", "rc"), ("fnmsub", "rc"), ("fnmsubs", "rc"),
    ("fsel", "rc"), ("fabs", "fra"), ("fneg", "fra"), ("fnabs", "fra"),
    ("fmr", "fra"), ("frsp", "fra"), ("fctiw", "fra"), ("fctiwz", "fra"),
    ("fcmpu", "bit21"), ("fcmpo", "bit21"), ("mffs", "fra"), ("mffs", "frb"),
    ("mtfsf", "bit25"), ("mtfsf", "bit16"), ("mtfsfi", "bit11"),
    ("mtfsfi", "bit16"), ("mtfsb0", "fra"), ("mtfsb1", "fra"),
    ("mcrfs", "bit21"), ("mcrfs", "bit16"),
    ("fsub", "rc"), ("fsubs", "rc"), ("fmul", "rc"), ("fmuls", "rc"),
    ("fabs", "rc"), ("fneg", "rc"), ("fnabs", "rc"), ("fmr", "rc"),
    ("frsp", "rc"), ("fctiw", "rc"), ("fctiwz", "rc"), ("mffs", "rc"),
    ("mtfsb0", "rc"), ("mtfsb1", "rc"), ("mcrfs", "rc"),
)
RESERVED_BITS = {"frc": 1 << 6, "frb": 1 << 11, "fra": 1 << 16, "rc": 1,
                 "bit21": 1 << 21, "bit11": 1 << 11, "bit16": 1 << 16,
                 "bit25": 1 << 25}


def _reserved_words(builder):
    for form, field in RESERVED_FIELDS:
        word = admit_word(form) | RESERVED_BITS[field]
        builder.add(form, word, "-", "project_reserved_field")


def _fp_unavailable(builder, order, rows):
    for form in order:
        if rows[form]["disposition"] == "admit":
            builder.add(form, admit_word(form), "msr=00000000",
                        "project_fp_unavailable")


def _alignment_faults(builder):
    for form, width in (("lfs", 4), ("lfd", 8), ("stfs", 4), ("stfd", 8)):
        word = admit_word(form)
        for offset in (1, 2, 3, 5, 6, 7):
            address = (0x80100000 + offset) & MASK32
            if width == 4:
                operands = ("f3=%016x,r4=%08x" % (THREE, address) if form.startswith("st")
                            else "r4=%08x,m@%08x=%s" % (address, 0x80100000, "40400000"))
            else:
                operands = ("f3=%016x,r4=%08x" % (THREE, address) if form.startswith("st")
                            else "r4=%08x,m@%08x=%s"
                            % (address, 0x80100000, "4008000000000000"))
            builder.add(form, word, operands, "project_alignment_fault")
    for form, width in (("lfsx", 4), ("lfdx", 8), ("stfsx", 4), ("stfdx", 8)):
        word = admit_word(form)
        for offset in (1, 2, 3, 5, 6, 7):
            if width == 4:
                operands = ("f3=%016x,r4=80100000,r5=%08x" % (THREE, offset)
                            if form.startswith("st") else
                            "r4=80100000,r5=%08x,m@80100000=40400000" % offset)
            else:
                operands = ("f3=%016x,r4=80100000,r5=%08x" % (THREE, offset)
                            if form.startswith("st") else
                            "r4=80100000,r5=%08x,m@80100000=4008000000000000" % offset)
            builder.add(form, word, operands, "project_alignment_fault")
    for form, width in (("lfsux", 4), ("lfdux", 8), ("stfsux", 4), ("stfdux", 8)):
        word = admit_word(form)
        for offset in (1, 2, 3, 5, 6, 7):
            if width == 4:
                operands = ("f3=%016x,r4=80100000,r5=%08x" % (THREE, offset)
                            if form.startswith("st") else
                            "r4=80100000,r5=%08x,m@80100000=40400000" % offset)
            else:
                operands = ("f3=%016x,r4=80100000,r5=%08x" % (THREE, offset)
                            if form.startswith("st") else
                            "r4=80100000,r5=%08x,m@80100000=4008000000000000" % offset)
            builder.add(form, word, operands, "project_alignment_fault")


def _window_faults(builder):
    for form, width in (("lfs", 4), ("lfd", 8), ("stfs", 4), ("stfd", 8),
                        ("lfsx", 4), ("lfdx", 8), ("stfsx", 4), ("stfdx", 8),
                        ("lfsux", 4), ("lfdux", 8), ("stfsux", 4), ("stfdux", 8)):
        word = admit_word(form)
        for address in (0x00000000, 0x81800000, 0xfffffff0, 0x90000000):
            if form.endswith("x"):
                operands = "r4=%08x,r5=00000000" % address
            else:
                operands = "r4=%08x" % address
            if form.startswith("st"):
                operands = "f3=%016x," % THREE + operands
            builder.add(form, word, operands, "project_memory_window")


def _update_ra_zero(builder):
    for form in ("lfsu", "lfdu", "stfsu", "stfdu"):
        word = _d({"lfsu": 49, "lfdu": 51, "stfsu": 53, "stfdu": 55}[form], 3, 0, 4)
        builder.add(form, word, "-", "project_update_ra_zero")
    for form in ("lfsux", "lfdux", "stfsux", "stfdux"):
        word = _x({"lfsux": 567, "lfdux": 631, "stfsux": 695, "stfdux": 759}[form],
                  3, 0, 5)
        builder.add(form, word, "-", "project_update_ra_zero")


def _indexed_rc(builder):
    for form in ("lfsx", "lfsux", "lfdx", "lfdux", "stfsx", "stfsux", "stfdx",
                 "stfdux", "stfiwx"):
        word = admit_word(form) | 1
        builder.add(form, word, "-", "project_indexed_rc")


def _unlisted_words(builder):
    forms = ("fadd", "fadds", "fmul", "fdiv", "fmadd", "fsel", "lfs", "stfd",
             "fcmpo", "mffs")
    collected = 0
    for opcode in list(range(0, 16)) + list(range(32, 48)) + [56, 57, 58, 60, 61, 62]:
        for low in (0x000000, 0x000004, 0x000800, 0x123456, 0x3FFFFC):
            word = ((opcode << 26) | low) & MASK32
            if decode(word) is not None:
                continue
            form = forms[collected % len(forms)]
            builder.add(form, word, "-", "project_unlisted_refused")
            collected += 1
            if collected >= 72:
                return
    require(collected >= 72, "not enough unlisted words")


def generate_vectors(rows, order, refuse_words):
    header = ("# homebrew-fpu-1 vectors, written by tools/fpu_reference.py "
              "--generate.\n"
              "# State keys: r0-r31, f0-f31 (16 hex digits), fpscr (8 hex digits), "
              "cr, xer, lr, ctr, pc, optional msr (default 00002000).\n"
              "# A refused or faulting word changes nothing and has no pc=.\n"
              "# Policy labels: " + ", ".join(POLICY_LABELS) + ".\n")
    builder = Builder()
    for form in order:
        if rows[form]["disposition"] != "admit":
            continue
        if form in ARITH_FORMS:
            _add_arithmetic(builder, form)
        elif form == "fsel":
            _add_fsel(builder)
        elif form in ("fabs", "fneg", "fnabs", "fmr"):
            _add_move(builder, form)
        elif form == "frsp":
            _add_frsp(builder)
        elif form in ("fctiw", "fctiwz"):
            _add_fctiw(builder, form)
        elif form in ("fcmpo", "fcmpu"):
            _add_compare(builder, form)
        elif form == "mffs":
            _add_mffs(builder)
        elif form == "mtfsf":
            _add_mtfsf(builder)
        elif form == "mtfsfi":
            _add_mtfsfi(builder)
        elif form in ("mtfsb0", "mtfsb1"):
            _add_mtfsb(builder, form)
        elif form == "mcrfs":
            _add_mcrfs(builder)
        elif form in ("lfs", "lfsu", "lfd", "lfdu"):
            _add_load(builder, form, 4 if "fs" in form else 8,
                      form in D_UPDATE, False)
        elif form in ("stfs", "stfsu", "stfd", "stfdu"):
            _add_store(builder, form, 4 if "fs" in form else 8,
                       form in D_UPDATE, False)
        elif form in ("lfsx", "lfsux", "lfdx", "lfdux"):
            _add_load(builder, form, 4 if "fs" in form else 8,
                      form in INDEXED_UPDATE, True)
        elif form in ("stfsx", "stfsux", "stfdx", "stfdux"):
            _add_store(builder, form, 4 if "fs" in form else 8,
                       form in INDEXED_UPDATE, True)
        elif form == "stfiwx":
            _add_stfiwx(builder)
    _refuse_words(builder, order, refuse_words)
    _reserved_words(builder)
    _fp_unavailable(builder, order, rows)
    _alignment_faults(builder)
    _window_faults(builder)
    _update_ra_zero(builder)
    _indexed_rc(builder)
    _unlisted_words(builder)
    return header + "\n".join(builder.lines) + "\n"


# ---------------------------------------------------------------------------
# Structured bulk families and their canonical block digests (plan 49-04)
# ---------------------------------------------------------------------------

# Sixteen families, each exactly 256 cases, one SHA-256 per 256-case block. The
# families are a regression net with a 256-case window, not a discovery net.
BULK_FAMILIES = ("add_normals", "add_cancellation", "sub_normals", "mul_normals",
                 "mul_underflow", "div_normals", "div_subnormal", "fma_cancellation",
                 "fma_underflow", "fma_overflow", "nan_payloads", "signed_zeros",
                 "denormals", "tininess_boundary", "rounding_modes", "conversions")
BULK_BLOCK = 256
# The canonical block serialization: ASCII vector lines joined by one newline.
BULK_SEPARATOR = "\n"
# A planted-fault seam: the line terminator is empty in the committed form.
BULK_LINE_END = ""


def _dbl(sign, efield, frac):
    """A binary64 bit pattern from its fields; integer arithmetic only."""
    return ((sign & 1) << 63) | ((efield & 0x7FF) << 52) | (frac & ((1 << 52) - 1))


def _neg(bits):
    return bits ^ (1 << 63)


def _normal_pairs():
    """32 pairs of normal binary64 values with moderate exponents."""
    pairs = []
    for sa in (0, 1):
        for sb in (0, 1):
            for ea in (0x3FE, 0x3FF, 0x401, 0x403):
                for fa in (0, 1 << 51):
                    a = _dbl(sa, ea, fa)
                    eb = 0x400 if ea != 0x400 else 0x3FF
                    b = _dbl(sb, eb, (1 << 51) if fa == 0 else 0)
                    pairs.append((a, b))
    return pairs


def _cancel_values():
    """32 structured normal values; each addend pair is (x, -x)."""
    values = []
    for sa in (0, 1):
        for ea in (0x3FE, 0x3FF, 0x401, 0x403):
            for fa in (0, 1, 1 << 51, (1 << 52) - 1):
                values.append(_dbl(sa, ea, fa))
    return values


def _mul_normal_pairs():
    """32 pairs whose exact products stay in the normal range."""
    pairs = []
    for sa in (0, 1):
        for sb in (0, 1):
            for ea in (0x3FE, 0x3FF, 0x400, 0x401):
                for fa in (0, 1 << 51):
                    a = _dbl(sa, ea, fa)
                    b = _dbl(sb, 0x3FF, (1 << 51) if fa == 0 else 0)
                    pairs.append((a, b))
    return pairs


def _mul_underflow_pairs():
    """32 pairs whose exact products are tiny, subnormal or zero."""
    tiny = (MIN_NORMAL, 0x0008000000000000, 0x0000000000000002, MIN_SUB)
    scales = (HALF, 0x3fd0000000000000, TENTH, 0x3fb0000000000000)
    pairs = []
    for a in tiny:
        for b in scales:
            pairs.append((a, b))
            pairs.append((a, _neg(b)))
    return pairs


def _div_normal_pairs():
    """32 pairs whose exact quotients stay in the normal range."""
    pairs = []
    for n in (ONE, THREE):
        for d in (ONE, TWO, HALF, THREE):
            for sn in (0, 1):
                for sd in (0, 1):
                    pairs.append((_neg(n) if sn else n, _neg(d) if sd else d))
    return pairs


def _div_subnormal_pairs():
    """32 pairs whose exact quotients are subnormal or zero."""
    pairs = []
    for n in (MIN_NORMAL, MIN_SUB, 0x0008000000000000, 0x0000000000000002):
        for d in (TWO, THREE, 0x4010000000000000, 0x4018000000000000):
            for sign in (0, 1):
                pairs.append((_neg(n) if sign else n, d))
    return pairs


def _fma_cancel_triples():
    """32 triples (frA, frB, frC) with frB the exact negation of frA * frC."""
    triples = []
    for sa in (0, 1):
        for c in (ONE, NEG_ONE):
            for ea in (0x3FE, 0x3FF, 0x401, 0x403):
                for fa in (0, 1 << 51):
                    a = _dbl(sa, ea, fa)
                    product = a if c == ONE else _neg(a)
                    triples.append((a, _neg(product), c))
    return triples


def _fma_underflow_triples():
    """32 triples whose exact product plus addend is tiny."""
    triples = []
    for a in (MIN_NORMAL, MIN_SUB, 0x0008000000000000, 0x0000000000000002):
        for c in (HALF, TENTH):
            for b in (MIN_SUB, PZERO):
                for sign in (0, 1):
                    triples.append((a, _neg(b) if sign else b, c))
    return triples


def _fma_overflow_triples():
    """32 triples whose exact product or sum overflows binary64."""
    triples = []
    for a in (MAX, NEG_MAX, BIG, NEG_BIG):
        for c in (TWO, NEG_TWO):
            for b in (PZERO, MAX, NEG_MAX, MIN_NORMAL):
                triples.append((a, b, c))
    return triples


def _nan_pairs():
    """64 operand pairs with NaN payloads in both operand positions."""
    nans = (0x7ff8000000000001, 0x7ff8000000000002, 0x7fffffffffffffff,
            0x7ff0000000000001, 0x7ff0000000000002, 0x7ff7ffffffffffff,
            0xfff8000000000001, 0xfff0000000000001)
    partners = (ONE, NEG_ONE, MIN_SUB, INF)
    pairs = []
    for nan in nans:
        for partner in partners:
            pairs.append((nan, partner))
            pairs.append((partner, nan))
    return pairs


def _zero_pairs():
    """16 pairs over the signed zeros and the smallest subnormals."""
    zeros = (PZERO, NZERO, MIN_SUB, NEG_MIN_SUB)
    return [(a, b) for a in zeros for b in zeros]


def _denormal_pairs():
    """16 pairs whose operands are all subnormal."""
    subs = (MIN_SUB, NEG_MIN_SUB, 0x0008000000000000, 0x8008000000000000)
    return [(a, b) for a in subs for b in subs]


# Exact values that are tiny but round to the minimum normal under RN.
TININESS_PAIRS = (
    (MIN_NORMAL, ONE_MINUS_2_53), (NEG_MIN_NORMAL, ONE_MINUS_2_53),
    (MIN_NORMAL, 0x3fefffffffffffff), (MIN_NORMAL, HALF),
    (0x000fffffffffffff, ONE), (0x000fffffffffffff, ONE_PLUS_2_52),
    (MIN_NORMAL, ONE_PLUS_2_52), (NEG_MIN_NORMAL, ONE_PLUS_2_52),
    (MIN_SUB, ONE), (MIN_SUB, ONE_PLUS_2_52),
    (0x0008000000000000, ONE), (0x0008000000000000, ONE_MINUS_2_53),
    (MIN_NORMAL, 0x3fe0000000000000), (NEG_MIN_NORMAL, HALF),
    (MIN_SUB, HALF), (0x000fffffffffffff, HALF),
)

# Tie and above-midpoint operands: RZ, RP and RM each differ from RN.
ROUND_PAIRS = (
    (ONE, P2_53), (ONE, NEG_P2_53), (ONE, P3_53), (ONE, NEG_P3_53),
    (ONE, P2_24), (ONE, NEG_P2_24), (ONE, P3_24), (ONE, NEG_P3_24),
    (ONE, ONE_PLUS_2_52), (ONE, ONE_PLUS_2_24), (THREE, THIRD), (TWO, THIRD),
    (MAX, NEG_MAX), (MIN_NORMAL, NEG_MIN_SUB), (BIG, BIG), (HALF, THIRD),
)

# Values that exercise the conversion corners: exact, inexact, clamp, NaN.
CONVERSION_VALUES = (
    ONE, NEG_ONE, THREE, THIRD, HALF, 0x3ff0000000000001, ONE_PLUS_2_52,
    0x400d99999999999a, 0xc00d99999999999a, 0x41e0000000000000,
    0xc1e0000000000000, MAX, NEG_MAX, MIN_SUB, QNAN, SNAN,
)


class BulkBuilder:
    """Collect one family's 256 canonical vector lines."""

    def __init__(self):
        self.lines = []
        self.counts = {}

    def add(self, form, word, inputs):
        self.counts[form] = self.counts.get(form, 0) + 1
        self.lines.append("case=%s/%d word=%08x label=- in:%s out:%s%s"
                          % (form, self.counts[form], word, inputs,
                             expect(word, inputs), BULK_LINE_END))


def _bulk_arith_pairs(builder, forms, pairs, triple=False):
    """Emit every form x operand x rounding-mode combination for one family."""
    for form in forms:
        word = admit_word(form)
        for operands in pairs:
            if triple:
                fra, frb, frc = operands
                registers = [("f4", fra), ("f5", frc), ("f6", frb)]
            else:
                fra, frb = operands
                registers = [("f4", fra), ("f5", frb)]
            for mode in (RN_MODE, RZ_MODE, RP_MODE, RM_MODE):
                builder.add(form, word, _mode_inputs(registers, mode))


def _bulk_add_normals(builder):
    _bulk_arith_pairs(builder, ("fadd", "fadds"), _normal_pairs())


def _bulk_add_cancellation(builder):
    _bulk_arith_pairs(builder, ("fadd", "fadds"),
                      [(value, _neg(value)) for value in _cancel_values()])


def _bulk_sub_normals(builder):
    _bulk_arith_pairs(builder, ("fsub", "fsubs"), _normal_pairs())


def _bulk_mul_normals(builder):
    _bulk_arith_pairs(builder, ("fmul", "fmuls"), _mul_normal_pairs())


def _bulk_mul_underflow(builder):
    _bulk_arith_pairs(builder, ("fmul", "fmuls"), _mul_underflow_pairs())


def _bulk_div_normals(builder):
    _bulk_arith_pairs(builder, ("fdiv", "fdivs"), _div_normal_pairs())


def _bulk_div_subnormal(builder):
    _bulk_arith_pairs(builder, ("fdiv", "fdivs"), _div_subnormal_pairs())


def _bulk_fma_cancellation(builder):
    _bulk_arith_pairs(builder, ("fmadd", "fmadds"), _fma_cancel_triples(),
                      triple=True)


def _bulk_fma_underflow(builder):
    _bulk_arith_pairs(builder, ("fmadd", "fmadds"), _fma_underflow_triples(),
                      triple=True)


def _bulk_fma_overflow(builder):
    _bulk_arith_pairs(builder, ("fmadd", "fmadds"), _fma_overflow_triples(),
                      triple=True)


def _bulk_nan_payloads(builder):
    _bulk_arith_pairs(builder, ("fadd",), _nan_pairs())


def _bulk_signed_zeros(builder):
    _bulk_arith_pairs(builder, ("fadd", "fsub", "fmul", "fdiv"), _zero_pairs())


def _bulk_denormals(builder):
    _bulk_arith_pairs(builder, ("fadd", "fsub", "fmul", "fdiv"), _denormal_pairs())


def _bulk_tininess_boundary(builder):
    _bulk_arith_pairs(builder, ("fmul", "fmuls", "fdiv", "fdivs"), TININESS_PAIRS)


def _bulk_rounding_modes(builder):
    _bulk_arith_pairs(builder, ("fadd", "fsub", "fmul", "fdiv"), ROUND_PAIRS)


def _bulk_conversions(builder):
    for form in ("frsp", "fctiw", "fctiwz", "stfs"):
        word = admit_word(form)
        for value in CONVERSION_VALUES:
            for mode in (RN_MODE, RZ_MODE, RP_MODE, RM_MODE):
                if form == "stfs":
                    inputs = "f3=%016x,r4=80100000,fpscr=%08x" % (value, mode)
                else:
                    inputs = "f4=%016x,fpscr=%08x" % (value, mode)
                builder.add(form, word, inputs)


BULK_BUILDERS = {
    "add_normals": _bulk_add_normals,
    "add_cancellation": _bulk_add_cancellation,
    "sub_normals": _bulk_sub_normals,
    "mul_normals": _bulk_mul_normals,
    "mul_underflow": _bulk_mul_underflow,
    "div_normals": _bulk_div_normals,
    "div_subnormal": _bulk_div_subnormal,
    "fma_cancellation": _bulk_fma_cancellation,
    "fma_underflow": _bulk_fma_underflow,
    "fma_overflow": _bulk_fma_overflow,
    "nan_payloads": _bulk_nan_payloads,
    "signed_zeros": _bulk_signed_zeros,
    "denormals": _bulk_denormals,
    "tininess_boundary": _bulk_tininess_boundary,
    "rounding_modes": _bulk_rounding_modes,
    "conversions": _bulk_conversions,
}


def bulk_block(family):
    """The 256 canonical vector lines of one structured family."""
    require(family in BULK_BUILDERS, "unknown bulk family: " + family)
    builder = BulkBuilder()
    BULK_BUILDERS[family](builder)
    require(len(builder.lines) == BULK_BLOCK,
            "bulk family %s has %d cases, expected %d"
            % (family, len(builder.lines), BULK_BLOCK))
    return builder.lines


def bulk_blocks():
    """Every family and its 256-line block, in the fixed family order."""
    return [(family, bulk_block(family)) for family in BULK_FAMILIES]


def bulk_digest(lines):
    """SHA-256 over the ASCII vector lines joined by one newline."""
    return hashlib.sha256(BULK_SEPARATOR.join(lines).encode("ascii")).hexdigest()


def generate_bulk():
    """The canonical bulk-digests.txt text."""
    lines = [
        "# generator=fpu_reference.py --generate-bulk set=full families=%d block=%d"
        % (len(BULK_FAMILIES), BULK_BLOCK),
        "# digest = sha256 of the ASCII vector lines joined by \\n, one block per line",
        "# no random source: every operand is enumerated from a structured pool",
    ]
    for family, block in bulk_blocks():
        lines.append("family=%s block=0 cases=%d sha256=%s"
                     % (family, len(block), bulk_digest(block)))
    return "\n".join(lines) + "\n"


def validate_bulk(text):
    """Re-derive every block and compare the whole committed digest file."""
    expected = generate_bulk()
    if text != expected:
        raise ValueError("bulk-digests.txt differs from regeneration")
    return expected


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def command_generate():
    rows, order, refuse_words, not_assembled = load_forms()
    text = generate_vectors(rows, order, refuse_words)
    validate_vectors(text, rows, refuse_words, not_assembled)
    ROOT.joinpath(VECTORS).write_bytes(text.encode("ascii"))


def command_generate_bulk():
    text = generate_bulk()
    validate_bulk(text)
    ROOT.joinpath(BULK).write_bytes(text.encode("ascii"))


def command_expand(spec):
    family, sep, block = spec.partition(":")
    require(sep and block == "0", "expand needs family:block with block 0")
    print("\n".join(bulk_block(family)))


def command_check():
    rows, order, refuse_words, not_assembled = load_forms()
    text = read_text(VECTORS)
    if text != generate_vectors(rows, order, refuse_words):
        raise ValueError("vectors.txt differs from regeneration")
    cases = validate_vectors(text, rows, refuse_words, not_assembled)
    known = validate_known(read_text(ANSWERS), rows)
    validate_bulk(read_text(BULK))
    print("FPU_REF_PASS forms=%d cases=%d known=%d bulk=%d"
          % (len({case["form"] for case in cases}), len(cases), len(known),
             len(BULK_FAMILIES)))
    return text


def rejected(function, *args):
    try:
        function(*args)
    except ValueError as error:
        return str(error)
    return None


def _retired_under_policy_label(text):
    """The lfs/12 alignment-fault case changed to a retired one, keeping its label."""
    lines = text.split("\n")
    for index, line in enumerate(lines):
        if line.startswith("case=lfs/12 "):
            word = re.search(r"word=([0-9a-f]{8})", line)
            if word is None:
                break
            new_in = "r4=80100000,m@80100000=40400000"
            out = expect(int(word.group(1), 16), new_in)
            lines[index] = re.sub(r"in:\S+ out:\S+", "in:" + new_in + " out:" + out, line)
            return "\n".join(lines)
    raise ValueError("negative control anchor missing: case=lfs/12")


def negative_controls(text, rows, refuse_words):
    lines = text.split("\n")
    first = next(i for i, line in enumerate(lines) if line.startswith("case="))
    changed = list(lines)
    changed[first] = re.sub(r"pc=80010004", "pc=80010008", changed[first])
    controls = (
        ("changed vector", "\n".join(changed), "differs from model"),
        ("duplicate case id",
         "\n".join(lines[:first + 1] + lines[first:]), "duplicate case id"),
        ("unknown field",
         "\n".join(lines[:first] + [lines[first] + " extra=1"] + lines[first + 1:]),
         "unknown"),
        ("admitted form with no case",
         "\n".join(line for line in lines
                   if not line.startswith("case=fadd/")), "admit form with no vector: fadd"),
        ("policy label with a retired stop",
         _retired_under_policy_label(text), "label/stop mismatch"),
    )
    for name, mutated, reason in controls:
        message = rejected(validate_vectors, mutated, rows, refuse_words, set())
        if message is None or reason not in message:
            raise ValueError("negative control not rejected: %s (%s)" % (name, message))


# ---------------------------------------------------------------------------
# Model mutants and the Fraction cross-check
# ---------------------------------------------------------------------------

def _rn_only(fpscr):
    """Mutant: every operation rounds to nearest."""
    return RN_MODE


def _swap(name, replacement):
    old = globals()[name]
    globals()[name] = replacement
    return [(name, old)]


MUTANTS = (
    ("double_rounded_fma", lambda: _swap("_fma_exact", _fma_double_rounded)),
    ("canonical_nan", lambda: _swap("_select_nan", _select_nan_canonical)),
    ("after_rounding_tininess", lambda: _swap("_tiny", _tiny_after_rounding)),
    ("rn_only", lambda: _swap("_mode", _rn_only)),
)


def mutant(apply):
    """Context manager that applies a mutant and restores the seams on exit."""
    class _Mutant:
        def __enter__(self):
            self.saved = apply()
            return self

        def __exit__(self, *_exc):
            for name, value in self.saved:
                globals()[name] = value
            return False

    return _Mutant()


def _exact_operands(case):
    """(form, operand bits) for an arithmetic known answer, or None."""
    decoded = decode(int(case["word"], 16))
    if decoded is None:
        return None
    form, ops = decoded
    inputs, _memory = (parse_assignments(case["in"].split(","), False)
                       if case["in"] != "-" else ({}, {}))
    def reg(index):
        return inputs.get("f%d" % index, 0)
    if form in ("fadd", "fadds", "fsub", "fsubs", "fdiv", "fdivs", "fmul", "fmuls"):
        return form, (reg(ops[1]), reg(ops[2]))
    if form in ("fmadd", "fmadds", "fmsub", "fmsubs", "fnmadd", "fnmadds",
                "fnmsub", "fnmsubs"):
        return form, (reg(ops[1]), reg(ops[2]), reg(ops[3]))
    return None


def fraction_cross_check(cases):
    """Compare the integer kernel's exact value with Fraction arithmetic.

    Fraction is a second opinion built from the integer tuple, never the oracle.
    """
    def finite_value(bits):
        kind, sign, mag, exp = unpack(bits, 64)
        if kind == "zero":
            return Fraction(0)
        if kind not in ("normal", "subnormal"):
            return None
        value = Fraction(mag) * Fraction(2) ** exp
        return -value if sign else value

    checked = 0
    for case in cases:
        info = _exact_operands(case)
        if info is None:
            continue
        form, operand_bits = info
        values = [finite_value(bits) for bits in operand_bits]
        if any(value is None for value in values):
            continue
        if form in ("fadd", "fadds"):
            expected = values[0] + values[1]
        elif form in ("fsub", "fsubs"):
            expected = values[0] - values[1]
        elif form in ("fmul", "fmuls"):
            expected = values[0] * values[1]
        elif form in ("fdiv", "fdivs"):
            if values[1] == 0:
                continue
            expected = Fraction(values[0].numerator * values[1].denominator,
                                values[0].denominator * values[1].numerator)
        else:
            product = values[0] * values[2]
            if form in ("fmadd", "fmadds"):
                expected = product + values[1]
            elif form in ("fmsub", "fmsubs"):
                expected = product - values[1]
            elif form in ("fnmadd", "fnmadds"):
                expected = -product - values[1]
            else:
                expected = -product + values[1]
        if form in ("fdiv", "fdivs"):
            a = unpack(operand_bits[0], 64)
            b = unpack(operand_bits[1], 64)
            kernel = Fraction(a[2], b[2]) * Fraction(2) ** (a[3] - b[3])
            if a[1] ^ b[1]:
                kernel = -kernel
        else:
            if form in ("fadd", "fadds", "fsub", "fsubs"):
                a = unpack(operand_bits[0], 64)
                b = unpack(operand_bits[1], 64)
                sb = b[1] ^ (1 if form in ("fsub", "fsubs") else 0)
                exact = exact_add(a[1], a[2], a[3], sb, b[2], b[3], RN_MODE)
            elif form in ("fmul", "fmuls"):
                a = unpack(operand_bits[0], 64)
                c = unpack(operand_bits[1], 64)
                exact = exact_mul(a[1], a[2], a[3], c[1], c[2], c[3])
            else:
                a = unpack(operand_bits[0], 64)
                b = unpack(operand_bits[1], 64)
                c = unpack(operand_bits[2], 64)
                product_sign = a[1] ^ c[1]
                addend_sign = b[1]
                base = form[:-1] if form in ("fmadds", "fmsubs", "fnmadds",
                                             "fnmsubs") else form
                if base == "fmsub":
                    addend_sign ^= 1
                elif base == "fnmadd":
                    product_sign ^= 1
                    addend_sign ^= 1
                elif base == "fnmsub":
                    product_sign ^= 1
                product = exact_mul(a[1], a[2], a[3], c[1], c[2], c[3])
                exact = _fma_exact((product_sign, product[1], product[2]),
                                   (addend_sign, b[2], b[3]), 64, RN_MODE)
            kernel = Fraction(exact[1]) * Fraction(2) ** exact[2]
            if exact[0]:
                kernel = -kernel
        if kernel != expected:
            raise ValueError("Fraction cross-check disagrees: " + case["case"])
        checked += 1
        if checked >= 16:
            break
    require(checked >= 8, "Fraction cross-check covered too few cases")
    return checked


def command_self_test():
    text = command_check()
    rows, _order, refuse_words, _not_assembled = load_forms()
    negative_controls(text, rows, refuse_words)
    ast_negative_controls()
    known_text = read_text(ANSWERS)
    known = validate_known(known_text, rows)
    fraction_cross_check(known)
    for name, apply in MUTANTS:
        with mutant(apply):
            message = rejected(validate_known, known_text, rows)
        if message is None:
            raise ValueError("mutant not caught: " + name)
        require("known answer disagrees" in message,
                "mutant %s failed for another reason: %s" % (name, message))
    print("FPU_REF_SELFTEST_PASS cases=%d mutants=%d"
          % (len(known), len(MUTANTS)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--generate", action="store_true")
    group.add_argument("--generate-bulk", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--check-ast", action="store_true")
    group.add_argument("--expand", metavar="FAMILY:BLOCK",
                       help="print one bulk block's 256 vector lines")
    args = parser.parse_args(argv)
    try:
        if args.generate:
            command_generate()
        elif args.generate_bulk:
            command_generate_bulk()
        elif args.check:
            command_check()
        elif args.check_ast:
            command_check_ast()
        elif args.expand:
            command_expand(args.expand)
        else:
            command_self_test()
    except (OSError, ValueError) as error:
        print("FPU_REF_FAIL " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
