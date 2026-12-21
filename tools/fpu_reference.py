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
  The bulk digest canonical serialization is defined by plan 49-04.

One instruction is executed at 0x80010000. Importing this module reads and writes
nothing.
"""

import argparse
import ast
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

# FPRF/FPCC edge tags the hand-derived answers may carry.
EDGE_TAGS = ("fma_cancellation", "nan_payload", "tininess", "signed_zero",
             "subnormal", "directed_round", "stfs_truncate", "stfs_overflow",
             "conversion", "fpscr_rule", "memory_rule")

# ---------------------------------------------------------------------------
# Formats and FPSCR bit positions
# ---------------------------------------------------------------------------

# p: precision in bits, emin/emax: exponent range, bias, efield_max: the exponent
# field of infinity/NaN, total: the bit width.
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

VX_SOURCES = VXSNAN | VXISI | VXIDI | VXZDZ | VXIMZ | VXVC | VXSOFT | VXSQRT | VXCVI
STICKY = VX_SOURCES | OX | UX | ZX | XX

# Rounding modes, FPSCR[RN] bits 30-31.
RN_MODE, RZ_MODE, RP_MODE, RM_MODE = 0, 1, 2, 3

# FPRF classes, PEM Table 2-5.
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


def _mode(fpscr):
    """The active rounding mode from FPSCR[RN]."""
    return (fpscr >> 30) & 3


# ---------------------------------------------------------------------------
# Value decomposition and rounding
# ---------------------------------------------------------------------------

def unpack(bits, fmt):
    """Decompose a bit pattern into (kind, sign, significand, exponent).

    kind is zero, subnormal, normal, inf, qnan or snan. For a NaN the significand
    is the fraction field, including the quiet bit.
    """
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


def is_snan(bits, fmt):
    return unpack(bits, fmt)[0] == "snan"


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
    """Tininess test seam: true when underflow is detected.

    The default tests the exact value before rounding (PEM 3.3.6.2.2). The
    after-rounding mutant tests the rounded result instead.
    """
    return exact_tiny


def _tiny_after_rounding(exact_tiny, bits, fmt):
    kind = unpack(bits, fmt)[0]
    return kind in ("subnormal", "zero")


def _round_position(sign, num, den, exp2, fmt, mode):
    """Round (-1)**sign * (num/den) * 2**exp2 to fmt.

    Returns (bits, raised) where raised is the set of exception names this value
    raises: ox, ux, xx.
    """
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
            quantum += 1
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


# ---------------------------------------------------------------------------
# Exact arithmetic
# ---------------------------------------------------------------------------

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
    if kind not in ("zero", "subnormal", "normal"):
        return (sign, mag, exp) if kind != "zero" else (sign, 0, 0)
    return exact_add(sign, mag, exp, addend[0], addend[1], addend[2], mode)


# ---------------------------------------------------------------------------
# FPSCR update
# ---------------------------------------------------------------------------

EXC_BIT = {"ox": OX, "ux": UX, "zx": ZX, "xx": XX, "vxsnan": VXSNAN,
           "vxisi": VXISI, "vxidi": VXIDI, "vxzdz": VXZDZ, "vximz": VXIMZ,
           "vxvc": VXVC, "vxcvi": VXCVI}


def derived_fpscr(value):
    """Recompute the derived VX and FEX bits in place and return the value."""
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
    """Set sticky flags, FR/FI/FPRF, FX on a 0->1 transition, derived VX/FEX.

    Returns (new_fpscr, refused) where refused means an enabled exception fired.
    """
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


def fpscr_fpcc(old, fpcc, raised):
    """Compare update: FPCC replaces bits 15-19, exceptions are sticky."""
    mask = 0
    for name in raised:
        mask |= EXC_BIT[name]
    new = old | mask
    if mask & ~old:
        new |= FX
    new = derived_fpscr(new)
    new = new & ~FPRF_MASK
    new |= (fpcc & 0x1F) << FPRF_SHIFT
    return new, bool(new & FEX)


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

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

def decode(word):
    """Return (form, operands), or None if the word is refused.

    Task 1 recognises only the A-form fadds word; later tasks extend this.
    """
    word &= MASK32
    if word >> 26 != 59:
        return None
    xo = (word >> 1) & 0x1F
    if xo != 21 or (word & 1):
        return None
    frt = (word >> 21) & 31
    fra = (word >> 16) & 31
    frb = (word >> 11) & 31
    frc = (word >> 6) & 31
    if frc != 0:
        return None
    return ("fadds", (frt, fra, frb))


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

def _arith_nan(state, operands, fmt):
    """Select the NaN operand, else the generated QNaN; return (bits, raised)."""
    bits, snan = _select_nan(operands)
    raised = {"vxsnan"} if snan else set()
    return bits, raised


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


def _execute_add(state, ops, fmt):
    """fadd/fadds: frD = frA + frB."""
    frt, fra, frb = ops
    a, b = state.f[fra], state.f[frb]
    if not (state.msr & GC_MSR_FP):
        return UNSUPPORTED
    ka, sa, ma, ea = unpack(a, 64)
    kb, sb, mb, eb = unpack(b, 64)
    if ka in ("qnan", "snan") or kb in ("qnan", "snan"):
        bits, raised = _arith_nan(state, [a, b], fmt)
        state.f[frt] = bits
        state.fpscr, refused = fpscr_apply(state.fpscr, raised, True, True,
                                           fprf_class(bits, 64))
        return UNSUPPORTED if refused else RETIRED
    mode = _mode(state.fpscr)
    if ka == "inf" or kb == "inf":
        if ka == "inf" and kb == "inf" and sa != sb:
            bits, raised = _arith_nan(state, [], fmt)
            raised = {"vxisi"}
            state.f[frt] = bits
            state.fpscr, refused = fpscr_apply(state.fpscr, raised, False, False,
                                               fprf_class(bits, 64))
            return UNSUPPORTED if refused else RETIRED
        if ka == "inf":
            bits = (sa << 63) | (0x7FF << 52)
        else:
            bits = (sb << 63) | (0x7FF << 52)
        state.f[frt] = bits
        state.fpscr, refused = fpscr_apply(state.fpscr, set(), False, False,
                                           fprf_class(bits, 64))
        return UNSUPPORTED if refused else RETIRED
    sign, mag, exp = exact_add(sa, ma, ea, sb, mb, eb, mode)
    bits, raised = round_pack(sign, mag, exp, fmt, mode)
    state.f[frt] = bits if fmt == 64 else _widen(bits, 32)
    state.fpscr, refused = fpscr_apply(state.fpscr, raised, bool(raised),
                                       bool(raised), fprf_class(state.f[frt], 64))
    return UNSUPPORTED if refused else RETIRED


def _widen(bits, fmt):
    """Widen a finite/inf/NaN binary32 pattern to the binary64 pattern."""
    kind, sign, mag, exp = unpack(bits, fmt)
    total = 64
    if kind == "zero":
        return sign << (total - 1)
    if kind == "inf":
        return (sign << (total - 1)) | (0x7FF << 52)
    if kind in ("qnan", "snan"):
        frac = mag << 29
        return (sign << (total - 1)) | (0x7FF << 52) | frac
    if kind == "subnormal":
        return _round_position(sign, mag, 1, exp, 64, RN_MODE)[0]
    return _round_position(sign, mag, 1, exp, 64, RN_MODE)[0]


def execute(form, ops, state):
    if form == "fadds":
        return _execute_add(state, ops, 32)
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
    """Parse key=value items into (scalars, memory, fpscr)."""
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
# Parsers
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = "fixtures/fpu-oracle"
VECTORS = FIXTURES + "/vectors.txt"
ANSWERS = FIXTURES + "/known-answers.txt"

CASE = re.compile(r"^([a-z0-9_.]+)/([1-9][0-9]*)$")
CITE = re.compile(r"^(PEM|750CL):[A-Z0-9]+(\.[0-9]+)*"
                  r"(\+(PEM|750CL):[A-Z0-9]+(\.[0-9]+)*)*$")


def read_text(name, limit=MAX_BYTES):
    path = ROOT / name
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


def parse_cases(text, known):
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
        if not HEX8.match(case["word"]):
            raise ValueError("bad word: " + ident)
        decoded = decode(int(case["word"], 16))
        if decoded is None or decoded[0] != form:
            raise ValueError("word does not decode to form: " + ident)
        if case["label"] != "-" and not re.fullmatch(r"[a-z0-9_]+", case["label"]):
            raise ValueError("unknown label: " + ident)
        if known:
            if not CITE.match(case["cite"]):
                raise ValueError("bad cite: " + ident)
            tags = [] if case["edge"] == "-" else case["edge"].split(",")
            if not set(tags) <= set(EDGE_TAGS) or len(set(tags)) != len(tags):
                raise ValueError("bad edge tags: " + ident)
            case["tags"] = tags
        cases.append(case)
    return cases


def validate_vectors(text):
    cases = parse_cases(text, known=False)
    if len(cases) > MAX_CASES:
        raise ValueError("too many cases")
    for case in cases:
        stop, before, after = run(int(case["word"], 16), case["in"])
        if format_out(stop, before, after) != case["out"]:
            raise ValueError("vector differs from model: " + case["case"])
    return cases


def validate_known(text):
    cases = parse_cases(text, known=True)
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
    return cases


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

def _a(op, frt, fra, frb, frc, xo, rc=0):
    return ((op << 26) | (frt << 21) | (fra << 16) | (frb << 11)
            | (frc << 6) | (xo << 1) | rc)


def generate_vectors():
    lines = []
    word = _a(59, 3, 4, 5, 0, 21)
    inputs = "f4=3ff0000000000000,f5=4000000000000000,fpscr=00000000"
    lines.append("case=fadds/1 word=%08x label=- in:%s out:%s"
                 % (word, inputs, expect(word, inputs)))
    header = ("# homebrew-fpu-1 vectors, written by tools/fpu_reference.py "
              "--generate.\n")
    return header + "\n".join(lines) + "\n"


def command_generate():
    text = generate_vectors()
    validate_vectors(text)
    (ROOT / VECTORS).write_bytes(text.encode("ascii"))


def command_check():
    text = read_text(VECTORS)
    if text != generate_vectors():
        raise ValueError("vectors.txt differs from regeneration")
    cases = validate_vectors(text)
    known = validate_known(read_text(ANSWERS))
    print("FPU_REF_PASS forms=%d cases=%d known=%d"
          % (len({case["form"] for case in cases}), len(cases), len(known)))
    return text


def rejected(function, *args):
    try:
        function(*args)
    except ValueError as error:
        return str(error)
    return None


def negative_controls(text):
    lines = text.split("\n")
    first = next(i for i, line in enumerate(lines) if line.startswith("case=fadds/1 "))
    changed = list(lines)
    changed[first] = re.sub(r"pc=80010004", "pc=80010008", changed[first])
    controls = (
        ("changed vector", "\n".join(changed), "differs from model"),
        ("duplicate case id",
         "\n".join(lines[:first + 1] + lines[first:]), "duplicate case id"),
        ("unknown field",
         "\n".join(lines[:first] + [lines[first] + " extra=1"] + lines[first + 1:]),
         "unknown"),
    )
    for name, mutated, reason in controls:
        message = rejected(validate_vectors, mutated)
        if message is None or reason not in message:
            raise ValueError("negative control not rejected: %s (%s)" % (name, message))


def command_self_test():
    text = command_check()
    negative_controls(text)
    print("FPU_REF_SELFTEST_PASS cases=%d" % len(validate_known(read_text(ANSWERS))))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--generate", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.generate:
            command_generate()
        elif args.check:
            command_check()
        else:
            command_self_test()
    except (OSError, ValueError) as error:
        print("FPU_REF_FAIL " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
