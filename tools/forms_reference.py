#!/usr/bin/env python3
"""Independent ISA reference for the FORM-01 vectors in tests/forms_api.c.

This script is a port of the PowerPC Programming Environments Manual (PEM)
chapter 8 pseudo-code and the MPC750UM Appendix A field layouts, written with
Python integers and IBM bit numbering (bit 0 is the most significant bit). It
shares no code with src/machine.c, never reads emulator output, and is
run by tools/check.py (--check and --self-test, before the build, in both
canonical lanes; stdlib only, no CMake or build output needed): it is the
committed derivation behind every tagged expected value in tests/forms_api.c.

A tag is a C literal followed by a comment `ref:<id>`. For every id this script
defines, the C file must carry exactly one tag whose literal equals the value
derived here, and no tag this script does not define may appear.

Project-defined policies (not ISA facts; see docs/homebrew-profile.md) are
marked POLICY below: halfword and word accesses require natural alignment,
update-form and reserved-bit encodings are refused, divide-free forms only,
dcbf requires a mapped one-byte effective address, no time-base value
semantics (classification only: the words stay refused on the two profiles
tested here and are implemented on homebrew-vi-1, tests/time_mmio_api.c).

    python3 -I tools/forms_reference.py --check tests/forms_api.c
    python3 -I tools/forms_reference.py --self-test
"""
import argparse
import re
import sys
import tempfile
from pathlib import Path

M32 = 0xFFFFFFFF
RAM_BASE, RAM_SIZE = 0x80000000, 0x01800000
ENTRY = 0x80003100     # first instruction of every vector program (tests/forms_api.c ENTRY)
DEFAULT_C_FILE = Path(__file__).resolve().parents[1] / "tests" / "forms_api.c"

# Outcome names as spelled in tests/forms_api.c (gc_stop enumerators).
OK, UNSUPPORTED, FAULT = "GC_BUDGET_EXHAUSTED", "GC_UNSUPPORTED", "GC_MEMORY_FAULT"
STOP_NAME = {"ok": OK, "unsupported": UNSUPPORTED, "fault": FAULT}

CR_LT, CR_GT, CR_EQ = 0x80000000, 0x40000000, 0x20000000


# --- field layout (MPC750UM Appendix A, "Instruction Formats") ---------------

def bits(word, first, last):
    """IBM-numbered bits first..last of a 32-bit word."""
    return (word >> (31 - last)) & ((1 << (last - first + 1)) - 1)


def place(value, first, last):
    width = last - first + 1
    if not 0 <= value < (1 << width):
        raise ValueError("field value out of range")
    return value << (31 - last)


def d_form(opcd, rt, ra, imm16):
    return place(opcd, 0, 5) | place(rt, 6, 10) | place(ra, 11, 15) | place(imm16 & 0xFFFF, 16, 31)


def x_form(opcd, rt, ra, rb, xo, rc=0):
    return (place(opcd, 0, 5) | place(rt, 6, 10) | place(ra, 11, 15) | place(rb, 16, 20)
            | place(xo, 21, 30) | place(rc, 31, 31))


def xo_form(opcd, rt, ra, rb, oe, xo, rc=0):
    return (place(opcd, 0, 5) | place(rt, 6, 10) | place(ra, 11, 15) | place(rb, 16, 20)
            | place(oe, 21, 21) | place(xo, 22, 30) | place(rc, 31, 31))


def cmp_form(opcd, crfd, ell, ra, rb, xo, rc=0):
    # crfD is bits 6-8, bit 9 is reserved zero, L is bit 10.
    return (place(opcd, 0, 5) | place(crfd, 6, 8) | place(ell, 10, 10) | place(ra, 11, 15)
            | place(rb, 16, 20) | place(xo, 21, 30) | place(rc, 31, 31))


def xfx_form(opcd, rt, number, xo):
    # The 10-bit SPR/TBR number is stored with its two five-bit halves swapped.
    swapped = ((number & 31) << 5) | (number >> 5)
    return place(opcd, 0, 5) | place(rt, 6, 10) | place(swapped, 11, 20) | place(xo, 21, 30)


def lhz(rt, d, ra): return d_form(40, rt, ra, d)
def sth(rs, d, ra): return d_form(44, rs, ra, d)
def stb(rs, d, ra): return d_form(38, rs, ra, d)
def stbx(rs, ra, rb): return x_form(31, rs, ra, rb, 215)
def lwzux(rt, ra, rb): return x_form(31, rt, ra, rb, 55)
def stwux(rs, ra, rb, rc=0): return x_form(31, rs, ra, rb, 183, rc)


def rlwimi(rs, ra, sh, mb, me, rc=0):
    # M-form: OPCD 20, RS bits 6-10, RA 11-15, SH 16-20, MB 21-25, ME 26-30, Rc 31.
    return (place(20, 0, 5) | place(rs, 6, 10) | place(ra, 11, 15) | place(sh, 16, 20)
            | place(mb, 21, 25) | place(me, 26, 30) | place(rc, 31, 31))


def bclr(bo, bi, res=0, bh=0, lk=0):
    # XL-form: OPCD 19, BO bits 6-10, BI 11-15, reserved 16-18, BH 19-20, XO 16 in 21-30, LK 31.
    return (place(19, 0, 5) | place(bo, 6, 10) | place(bi, 11, 15) | place(res, 16, 18)
            | place(bh, 19, 20) | place(16, 21, 30) | place(lk, 31, 31))
def or_(ra, rs, rb): return x_form(31, rs, ra, rb, 444)
def subf(rt, ra, rb): return xo_form(31, rt, ra, rb, 0, 40)
def andi_(ra, rs, ui): return d_form(28, rs, ra, ui)
def cmplw(ra, rb): return cmp_form(31, 0, 0, ra, rb, 32)
def dcbf(ra, rb): return x_form(31, 0, ra, rb, 86)
SYNC = x_form(31, 0, 0, 0, 598)
EIEIO = x_form(31, 0, 0, 0, 854)


# --- ISA pseudo-code (PEM chapter 8) -----------------------------------------

def sext16(value):
    return value - 0x10000 if value & 0x8000 else value


def signed32(value):
    return value - (1 << 32) if value & 0x80000000 else value


class State:
    """Sparse flat-memory machine: 32 GPRs, CR, RAM bytes (unlisted bytes are zero)."""

    def __init__(self, gpr=None, cr=0, mem=None, pc=0, lr=0):
        self.gpr = list(gpr) if gpr else [0] * 32
        self.cr = cr
        self.mem = dict(mem) if mem else {}
        self.pc = pc          # current instruction address; only branch forms read or change it
        self.lr = lr

    def copy(self):
        return State(self.gpr, self.cr, self.mem, self.pc, self.lr)

    def load(self, ea, size):
        value = 0
        for i in range(size):
            value = (value << 8) | self.mem.get(ea + i, 0)
        return value

    def store(self, ea, size, value):
        for i in range(size):
            self.mem[ea + i] = (value >> (8 * (size - 1 - i))) & 0xFF


def mapped(ea, size):
    return RAM_BASE <= ea and ea + size <= RAM_BASE + RAM_SIZE


def compare_field(a, b, signed):
    """PEM cmp/cmpl: c = 0b100 if a<b, 0b010 if a>b, else 0b001; CR field = c || XER[SO]."""
    if signed:
        a, b = signed32(a), signed32(b)
    c = 0b100 if a < b else (0b010 if a > b else 0b001)
    return (c << 1) | 0  # XER[SO] is not modelled: the project machine has no XER.


def rotl32(value, n):
    """PEM ROTL32: rotate left by n in 0..31."""
    return ((value << n) | (value >> (32 - n))) & M32


def mask_mb_me(mb, me):
    """PEM MASK(MB,ME): ones from MB through ME; if MB > ME the run wraps, so only ME < i < MB is zero."""
    mask = 0
    for i in range(32):
        bit = (mb <= i <= me) if mb <= me else not (me < i < mb)
        if bit:
            mask |= 1 << (31 - i)
    return mask


def decode(word):
    """Classify a word against the Phase 13 Implement list; None means not implemented."""
    opcd = bits(word, 0, 5)
    common = {"rt": bits(word, 6, 10), "ra": bits(word, 11, 15), "rb": bits(word, 16, 20),
              "rc": bits(word, 31, 31), "crfd": bits(word, 6, 8), "res9": bits(word, 9, 9),
              "ell": bits(word, 10, 10), "d": sext16(bits(word, 16, 31)), "ui": bits(word, 16, 31)}
    if opcd == 28:
        return dict(common, form="andi.")
    if opcd == 20:
        return dict(common, form="rlwimi", sh=bits(word, 16, 20), mb=bits(word, 21, 25), me=bits(word, 26, 30))
    if opcd == 19 and bits(word, 21, 30) == 16:
        return dict(common, form="bclr", bo=bits(word, 6, 10), bi=bits(word, 11, 15), res=bits(word, 16, 18),
                    bh=bits(word, 19, 20), lk=bits(word, 31, 31))
    if opcd in (38, 40, 44):
        return dict(common, form={38: "stb", 40: "lhz", 44: "sth"}[opcd])
    if opcd == 31:
        xo = bits(word, 21, 30)
        names = {215: "stbx", 32: "cmpl", 444: "or", 55: "lwzux", 183: "stwux", 598: "sync", 854: "eieio", 86: "dcbf"}
        if xo in names:
            return dict(common, form=names[xo])
        if bits(word, 22, 30) == 40:           # XO-form: OE is bit 21, 9-bit XO in 22-30
            return dict(common, form="subf", oe=bits(word, 21, 21))
    return None


def execute(state, word):
    """Run one instruction. Returns ('ok', state) | ('unsupported', None) | ('fault', None)."""
    f = decode(word)
    if f is None:
        return ("unsupported", None)
    s = state.copy()
    g = s.gpr
    rt, ra, rb, form = f["rt"], f["ra"], f["rb"], f["form"]
    base = g[ra] if ra else 0                        # (RA|0)
    if form in ("lhz", "sth", "stb"):
        ea = (base + f["d"]) & M32
        size = 1 if form == "stb" else 2
        if size == 2 and ea % 2:                     # POLICY: halfword alignment
            return ("fault", None)
        if not mapped(ea, size):
            return ("fault", None)
        if form == "lhz":
            g[rt] = s.load(ea, 2)                    # RT <- 16 zeros || MEM(EA,2)
        elif form == "sth":
            s.store(ea, 2, g[rt] & 0xFFFF)           # MEM(EA,2) <- (RS)[16:31]
        else:
            s.store(ea, 1, g[rt] & 0xFF)             # MEM(EA,1) <- (RS)[24:31]
    elif form == "stbx":
        if f["rc"]:
            return ("unsupported", None)             # POLICY: reserved bit 31 must be zero
        ea = (base + g[rb]) & M32
        if not mapped(ea, 1):
            return ("fault", None)
        s.store(ea, 1, g[rt] & 0xFF)
    elif form == "lwzux":
        if f["rc"] or ra == 0 or ra == rt:           # PEM: invalid form if RA=0 or RA=RT
            return ("unsupported", None)
        ea = (g[ra] + g[rb]) & M32
        if ea % 4 or not mapped(ea, 4):              # POLICY: word alignment
            return ("fault", None)
        value = s.load(ea, 4)
        g[rt] = value                                # RT <- MEM(EA,4)
        g[ra] = ea                                   # RA <- EA (after the access succeeded)
    elif form == "stwux":
        if f["rc"] or ra == 0:                       # PEM: invalid form if RA=0; POLICY: Rc must be 0
            return ("unsupported", None)
        ea = (g[ra] + g[rb]) & M32                   # EA <- (RA) + (RB)
        if ea % 4 or not mapped(ea, 4):              # POLICY: word alignment
            return ("fault", None)
        s.store(ea, 4, g[rt])                        # MEM(EA,4) <- (RS), RS is the bits 6-10 slot
        g[ra] = ea                                   # RA <- EA (after the store succeeded; RS read first)
    elif form == "rlwimi":
        if f["rc"]:
            return ("unsupported", None)             # POLICY: Rc 0 only (no CR0 recording)
        r = rotl32(g[rt], f["sh"])                   # r <- ROTL32((RS), SH)
        m = mask_mb_me(f["mb"], f["me"])             # m <- MASK(MB,ME)
        g[ra] = (r & m) | (g[ra] & ~m & M32)         # RA <- (r & m) | ((RA) & ~m); RA is a register, not (RA|0)
    elif form == "bclr":
        bo = f["bo"]
        if bo != 12 or f["bh"] or f["res"] or f["lk"]:
            return ("unsupported", None)             # POLICY: only BO=0b01100, BH=0, reserved 0, LK=0
        bo0, bo1, bo2 = (bo >> 4) & 1, (bo >> 3) & 1, (bo >> 2) & 1
        # PEM: if !BO[2] CTR <- CTR-1 (BO=12 has BO[2]=1, so CTR is not touched and ctr_ok is 1)
        ctr_ok = bool(bo2)                           # BO[2]=1: CTR is neither decremented nor tested (BO[3] unused)
        cond_ok = bo0 or (((s.cr >> (31 - f["bi"])) & 1) == bo1)   # CR[BI] == BO[1]
        s.pc = (s.lr & ~3 & M32) if (ctr_ok and cond_ok) else (s.pc + 4) & M32   # NIA <- LR[0:29] || 0b00
    elif form == "or":
        if f["rc"]:
            return ("unsupported", None)
        g[ra] = g[rt] | g[rb]                        # RA <- (RS) | (RB); the RS slot is bits 6-10
    elif form == "subf":
        if f["rc"] or f["oe"]:
            return ("unsupported", None)             # POLICY: no Rc, no OE (XER not modelled)
        g[rt] = ((~g[ra] & M32) + g[rb] + 1) & M32   # RT <- ~(RA) + (RB) + 1
    elif form == "andi.":
        result = g[rt] & f["ui"]                     # RA <- (RS) & (16 zeros || UI)
        g[ra] = result
        nibble = compare_field(result, 0, True)
        s.cr = (s.cr & 0x0FFFFFFF) | (nibble << 28)  # CR0 only; CR1-CR7 preserved
    elif form == "cmpl":
        if f["rc"] or f["crfd"] or f["res9"] or f["ell"]:
            return ("unsupported", None)             # POLICY: CR0 only; L=1 invalid in 32-bit
        nibble = compare_field(g[ra], g[rb], False)
        s.cr = (s.cr & 0x0FFFFFFF) | (nibble << 28)
    elif form in ("sync", "eieio"):
        if bits(word, 6, 20) or f["rc"]:
            return ("unsupported", None)             # POLICY: exact words only
    elif form == "dcbf":
        if bits(word, 6, 10) or f["rc"]:
            return ("unsupported", None)
        ea = (base + g[rb]) & M32
        if not mapped(ea, 1):                        # POLICY: EA must be mapped for one byte
            return ("fault", None)
    return ("ok", s)


# --- named vectors -----------------------------------------------------------

A = 0x80004000        # default data-word address
P = 0xA1B2C3D4        # data pattern (bytes A1 B2 C3 D4)
H = 0x8001ABCD        # halfword probe pattern (bytes 80 01 AB CD)
V = 0x12345678        # store source pattern


class Vec:
    """A successful single-instruction vector: word, inputs, CR input and one data word."""

    def __init__(self, vid, group, asm, word, regs=None, cr=0, mem=None):
        self.vid, self.group, self.asm, self.word = vid, group, asm, word
        self.regs, self.cr, self.mem = dict(regs or {}), cr, mem


class Refusal:
    """A single-instruction vector that must be refused or fault with state unchanged."""

    def __init__(self, vid, asm, word, regs=None):
        self.vid, self.asm, self.word, self.regs = vid, asm, word, dict(regs or {})


class BranchVec:
    """A branch vector: word, CR0 input and an LR value loaded by mtlr in the program prologue.

    The program is lis/ori for r6 (the LR value), an optional cmpwi that puts cr in CR0, mtlr r6 and then
    the word, so the branch sits at ENTRY + 4 * (3 + (1 if cr else 0)); the C test asserts that address.
    """

    def __init__(self, vid, asm, word, cr, lr):
        self.vid, self.asm, self.word, self.cr, self.lr = vid, asm, word, cr, lr
        self.pc = ENTRY + 4 * (3 + (1 if cr else 0))


VECTORS = [
    Vec("lhz_zext_hi", "loads", "lhz 3,0(4)", lhz(3, 0, 4), {4: A}, mem=(A, H)),
    Vec("lhz_low_half", "loads", "lhz 3,2(4)", lhz(3, 2, 4), {4: A}, mem=(A, H)),
    Vec("lhz_disp_neg1", "loads", "lhz 3,-1(4)", lhz(3, -1, 4), {4: A + 1}, mem=(A, H)),
    Vec("lhz_disp_max", "loads", "lhz 3,32767(4)", lhz(3, 0x7FFF, 4), {4: A - 0x7FFF}, mem=(A, H)),
    Vec("lhz_rd_eq_ra", "loads", "lhz 4,0(4)", lhz(4, 0, 4), {4: A}, mem=(A, H)),
    Vec("lhz_first_half", "edges", "lhz 3,0(4)", lhz(3, 0, 4), {4: 0x80000000}, mem=(0x80000000, P)),
    Vec("lhz_last_half", "edges", "lhz 3,0(4)", lhz(3, 0, 4), {4: 0x817FFFFE}, mem=(0x817FFFFC, P)),
    Vec("sth_hi_half", "stores", "sth 3,0(4)", sth(3, 0, 4), {3: V, 4: A}, mem=(A, P)),
    Vec("sth_low_half", "stores", "sth 3,2(4)", sth(3, 2, 4), {3: V, 4: A}, mem=(A, P)),
    Vec("sth_disp_neg2", "stores", "sth 3,-2(4)", sth(3, -2, 4), {3: V, 4: A + 2}, mem=(A, P)),
    Vec("sth_disp_max", "stores", "sth 3,32767(4)", sth(3, 0x7FFF, 4), {3: V, 4: A - 0x7FFF}, mem=(A, P)),
    Vec("sth_rs_eq_ra", "stores", "sth 4,0(4)", sth(4, 0, 4), {4: A}, mem=(A, P)),
    Vec("stb_byte0", "stores", "stb 3,0(4)", stb(3, 0, 4), {3: V, 4: A}, mem=(A, P)),
    Vec("stb_byte1", "stores", "stb 3,1(4)", stb(3, 1, 4), {3: V, 4: A}, mem=(A, P)),
    Vec("stb_byte2", "stores", "stb 3,2(4)", stb(3, 2, 4), {3: V, 4: A}, mem=(A, P)),
    Vec("stb_byte3", "stores", "stb 3,3(4)", stb(3, 3, 4), {3: V, 4: A}, mem=(A, P)),
    Vec("stb_disp_neg1", "stores", "stb 3,-1(4)", stb(3, -1, 4), {3: V, 4: A + 1}, mem=(A, P)),
    Vec("stb_rs_eq_ra", "stores", "stb 4,0(4)", stb(4, 0, 4), {4: A}, mem=(A, P)),
    Vec("stbx_basic", "stores", "stbx 3,4,5", stbx(3, 4, 5), {3: V, 4: A, 5: 3}, mem=(A, P)),
    Vec("stbx_ra0", "indexed", "stbx 3,0,5", stbx(3, 0, 5), {0: 3, 3: V, 5: A}, mem=(A, P)),
    Vec("stbx_ra_eq_rb", "indexed", "stbx 3,4,4", stbx(3, 4, 4), {3: V, 4: 0x40002000}, mem=(A, P)),
    Vec("stbx_rs_eq_ra", "indexed", "stbx 4,4,5", stbx(4, 4, 5), {4: A - 0x10, 5: 0x10}, mem=(A, P)),
    Vec("stbx_rs_eq_rb", "indexed", "stbx 5,4,5", stbx(5, 4, 5), {4: A - 8, 5: 8}, mem=(A, P)),
    Vec("lwzux_basic", "indexed", "lwzux 3,4,5", lwzux(3, 4, 5), {4: A - 8, 5: 8}, mem=(A, P)),
    Vec("lwzux_ra_eq_rb", "indexed", "lwzux 3,4,4", lwzux(3, 4, 4), {4: 0x40002000}, mem=(A, P)),
    Vec("lwzux_rd_eq_rb", "indexed", "lwzux 5,4,5", lwzux(5, 4, 5), {4: A - 8, 5: 8}, mem=(A, P)),
    Vec("rlwimi_sh0_mid", "logical", "rlwimi 3,4,0,8,15", rlwimi(4, 3, 0, 8, 15),
        {3: 0xA5A5A5A5, 4: 0x12345678}),
    Vec("rlwimi_sh31_full_mask", "logical", "rlwimi 3,4,31,0,31", rlwimi(4, 3, 31, 0, 31),
        {3: 0xFFFFFFFF, 4: 0x12345679}),
    Vec("rlwimi_mb_eq_me", "logical", "rlwimi 3,4,4,16,16", rlwimi(4, 3, 4, 16, 16),
        {3: 0x00000000, 4: 0x0FFFFFFF}),
    Vec("rlwimi_mb_eq_me_plus1", "logical", "rlwimi 3,4,7,5,4", rlwimi(4, 3, 7, 5, 4),
        {3: 0xA5A5A5A5, 4: 0x13579BDF}),
    Vec("rlwimi_wrap_mask", "logical", "rlwimi 3,4,12,28,3", rlwimi(4, 3, 12, 28, 3),
        {3: 0x0F0F0F0F, 4: 0xFEDCBA98}),
    Vec("rlwimi_preserve_outside", "logical", "rlwimi 3,4,0,12,19", rlwimi(4, 3, 0, 12, 19),
        {3: 0xFFFFFFFF, 4: 0x00000000}),
    Vec("rlwimi_other_regs", "logical", "rlwimi 21,20,9,10,25", rlwimi(20, 21, 9, 10, 25),
        {20: 0x89ABCDEF, 21: 0x76543210}),
    Vec("rlwimi_rs_eq_ra", "logical", "rlwimi 4,4,8,0,23", rlwimi(4, 4, 8, 0, 23), {4: 0x12345678}),
    Vec("rlwimi_ra_r0", "logical", "rlwimi 0,5,3,2,29", rlwimi(5, 0, 3, 2, 29),
        {0: 0xC0000003, 5: 0x2468ACE0}),
    Vec("rlwimi_compiled_r29_mb29", "logical", "rlwimi 3,29,0,29,26", rlwimi(29, 3, 0, 29, 26),
        {3: 0xFEDCBA98, 29: 0x13579BC7}),
    Vec("rlwimi_compiled_r29_mb30", "logical", "rlwimi 3,29,0,30,27", rlwimi(29, 3, 0, 30, 27),
        {3: 0xFEDCBA9F, 29: 0x2468ACE0}),
    Vec("rlwimi_compiled_r30_mb29", "logical", "rlwimi 3,30,0,29,26", rlwimi(30, 3, 0, 29, 26),
        {3: 0x71B8D2F9, 30: 0x3C96E1A5}),
    Vec("rlwimi_compiled_r30_mb30", "logical", "rlwimi 3,30,0,30,27", rlwimi(30, 3, 0, 30, 27),
        {3: 0x0F1E2D3F, 30: 0xC3E16930}),
    Vec("stwux_basic", "indexed", "stwux 3,4,5", stwux(3, 4, 5), {3: V, 4: A - 8, 5: 8}, mem=(A, P)),
    Vec("stwux_rs_eq_ra", "indexed", "stwux 4,4,5", stwux(4, 4, 5), {4: A - 0x10, 5: 0x10}, mem=(A, P)),
    Vec("stwux_rs_eq_rb", "indexed", "stwux 5,4,5", stwux(5, 4, 5), {4: A - 8, 5: 8}, mem=(A, P)),
    Vec("stwux_ra_eq_rb", "indexed", "stwux 3,4,4", stwux(3, 4, 4), {3: V, 4: 0x40002000}, mem=(A, P)),
    Vec("stwux_other_regs", "indexed", "stwux 20,21,22", stwux(20, 21, 22),
        {20: 0xCAFEF00D, 21: A + 0x100, 22: 0xFFFFFF00}, mem=(A, P)),
    Vec("stwux_rs_r0", "indexed", "stwux 0,4,5", stwux(0, 4, 5), {0: V, 4: A - 4, 5: 4}, mem=(A, P)),
    Vec("stwux_first_word", "indexed", "stwux 3,4,5", stwux(3, 4, 5), {3: V, 4: 0x7FFFFFF0, 5: 0x10},
        mem=(0x80000000, P)),
    Vec("stwux_last_word", "indexed", "stwux 3,4,5", stwux(3, 4, 5), {3: V, 4: 0x817FFFF0, 5: 0xC},
        mem=(0x817FFFFC, P)),
    Vec("sth_last_half", "edges", "sth 3,0(4)", sth(3, 0, 4), {3: V, 4: 0x817FFFFE}, mem=(0x817FFFFC, P)),
    Vec("stb_first_byte", "edges", "stb 3,0(4)", stb(3, 0, 4), {3: V, 4: 0x80000000}, mem=(0x80000000, P)),
    Vec("stb_last_byte", "edges", "stb 3,0(4)", stb(3, 0, 4), {3: V, 4: 0x817FFFFF}, mem=(0x817FFFFC, P)),
    Vec("stbx_last_byte_ra0", "edges", "stbx 3,0,5", stbx(3, 0, 5), {0: 1, 3: V, 5: 0x817FFFFF},
        mem=(0x817FFFFC, P)),
    Vec("lwzux_first_word", "edges", "lwzux 3,4,5", lwzux(3, 4, 5), {4: 0x7FFFFFF0, 5: 0x10},
        mem=(0x80000000, P)),
    Vec("lwzux_last_word", "edges", "lwzux 3,4,5", lwzux(3, 4, 5), {4: 0x817FFFF0, 5: 0xC},
        mem=(0x817FFFFC, P)),
    Vec("or_basic", "logical", "or 3,4,5", or_(3, 4, 5), {4: 0x0F0F00FF, 5: 0x00FFF000}),
    Vec("or_ra_eq_rs", "logical", "or 4,4,5", or_(4, 4, 5), {4: 0x0F0F00FF, 5: 0x00FFF000}),
    Vec("or_ra_eq_rb", "logical", "or 5,4,5", or_(5, 4, 5), {4: 0x0F0F00FF, 5: 0x00FFF000}),
    Vec("or_all_same", "logical", "or 4,4,4", or_(4, 4, 4), {4: 0x0F0F00FF}),
    Vec("or_mr", "logical", "mr 3,4", or_(3, 4, 4), {4: 0x0F0F00FF}),
    Vec("or_rs_r0", "logical", "or 3,0,5", or_(3, 0, 5), {0: 0xFFFF0000, 5: 0x0000FFFF}),
    Vec("andi_rs_r0", "logical", "andi. 3,0,0xf0", andi_(3, 0, 0x00F0), {0: 0xFFFFFFFF}),
    Vec("subf_basic", "arith", "subf 3,4,5", subf(3, 4, 5), {4: 5, 5: 3}),
    Vec("subf_ra_zero_value", "arith", "subf 3,4,5", subf(3, 4, 5), {5: 7}),
    Vec("subf_equal", "arith", "subf 3,4,5", subf(3, 4, 5), {4: V, 5: V}),
    Vec("subf_int_min", "arith", "subf 3,4,5", subf(3, 4, 5), {4: 0x80000000}),
    Vec("subf_rd_eq_ra", "arith", "subf 4,4,5", subf(4, 4, 5), {4: 5, 5: 3}),
    Vec("subf_rd_eq_rb", "arith", "subf 5,4,5", subf(5, 4, 5), {4: 5, 5: 3}),
    Vec("subf_ra_eq_rb", "arith", "subf 3,4,4", subf(3, 4, 4), {4: V}),
    Vec("subf_r0_operand", "arith", "subf 3,0,5", subf(3, 0, 5), {0: 2, 5: 9}),
    Vec("andi_low_mask", "compare", "andi. 3,4,0xff", andi_(3, 4, 0x00FF), {4: 0xF0F0F0F0}),
    Vec("andi_zero_result", "compare", "andi. 3,4,0xffff", andi_(3, 4, 0xFFFF), {4: 0xFFFF0000}),
    Vec("andi_no_sign_extension", "compare", "andi. 3,4,0x8000", andi_(3, 4, 0x8000), {4: 0xFFFFFFFF}),
    Vec("andi_ra_eq_rs", "compare", "andi. 4,4,0xff00", andi_(4, 4, 0xFF00), {4: V}),
    Vec("andi_cr0_from_lt", "compare", "andi. 3,4,0xff", andi_(3, 4, 0x00FF), {4: 1}, cr=CR_LT),
    Vec("andi_cr0_from_gt", "compare", "andi. 3,4,0xf00", andi_(3, 4, 0x0F00), {4: 0xFF}, cr=CR_GT),
    Vec("cmpl_gt_unsigned", "compare", "cmplw 3,4", cmplw(3, 4), {3: 0xFFFFFFFF, 4: 1}),
    Vec("cmpl_lt_unsigned", "compare", "cmplw 3,4", cmplw(3, 4), {3: 1, 4: 0xFFFFFFFF}),
    Vec("cmpl_eq", "compare", "cmplw 3,4", cmplw(3, 4), {3: 7, 4: 7}),
    Vec("cmpl_high_bit", "compare", "cmplw 3,4", cmplw(3, 4), {3: 0x80000000, 4: 0x7FFFFFFF}),
    Vec("cmpl_same_reg", "compare", "cmplw 3,3", cmplw(3, 3), {3: V}),
    Vec("cmpl_zero_operands", "compare", "cmplw 3,4", cmplw(3, 4), {}),
    Vec("cmpl_cr0_overwrite", "compare", "cmplw 3,4", cmplw(3, 4), {3: 1, 4: 2}, cr=CR_EQ),
    Vec("sync_noop", "barriers", "sync", SYNC, {3: V}, mem=(A, P)),
    Vec("eieio_noop", "barriers", "eieio", EIEIO, {3: V}, mem=(A, P)),
    Vec("dcbf_mapped", "barriers", "dcbf 4,5", dcbf(4, 5), {4: A - 8, 5: 8}, mem=(A, P)),
    Vec("dcbf_ra0", "barriers", "dcbf 0,5", dcbf(0, 5), {0: 0x7FFFFFFF, 5: A}, mem=(A, P)),
    Vec("dcbf_unaligned", "barriers", "dcbf 4,5", dcbf(4, 5), {4: A, 5: 1}, mem=(A, P)),
]

BRANCH_VECTORS = [
    BranchVec("bclr_bi0_taken", "bclr 12,0", bclr(12, 0), CR_LT, 0x80003207),
    BranchVec("bclr_bi0_fall", "bclr 12,0", bclr(12, 0), CR_GT, 0x80003207),
    BranchVec("bclr_bi1_taken", "bclr 12,1", bclr(12, 1), CR_GT, 0x80003D0F),
    BranchVec("bclr_bi1_fall", "bclr 12,1", bclr(12, 1), CR_EQ, 0x80003D0F),
    BranchVec("bclr_bi2_taken", "bclr 12,2", bclr(12, 2), CR_EQ, 0x80004003),
    BranchVec("bclr_bi2_fall", "bclr 12,2", bclr(12, 2), CR_LT, 0x80004003),
    BranchVec("bclr_bi2_cr_clear", "bclr 12,2", bclr(12, 2), 0, 0x80004003),
    BranchVec("bclr_bi3_never", "bclr 12,3", bclr(12, 3), CR_EQ, 0x80004003),
    BranchVec("bclr_bi4_never", "bclr 12,4", bclr(12, 4), CR_LT, 0x80004003),
    BranchVec("bclr_bi31_never", "bclr 12,31", bclr(12, 31), CR_EQ, 0x80004003),
    BranchVec("bclr_lr_zero", "bclr 12,0", bclr(12, 0), CR_LT, 0x00000000),
    BranchVec("bclr_lr_all_ones", "bclr 12,1", bclr(12, 1), CR_GT, 0xFFFFFFFF),
    BranchVec("bclr_lr_low_bits", "bclr 12,2", bclr(12, 2), CR_EQ, 0x80003203),
]

REFUSALS = [
    Refusal("lhz_ra0_zero_base", "lhz 3,0(0)", lhz(3, 0, 0), {0: A}),
    Refusal("lhz_ra0_dmax", "lhz 3,32767(0)", lhz(3, 0x7FFF, 0), {0: A}),
    Refusal("lhz_ra0_dneg1", "lhz 3,-1(0)", lhz(3, -1, 0), {0: A}),
    Refusal("lhz_wrap", "lhz 3,1(4)", lhz(3, 1, 4), {4: 0xFFFFFFFF}),
    Refusal("lhz_odd_disp", "lhz 3,1(4)", lhz(3, 1, 4), {4: A}),
    Refusal("sth_ra0_zero_base", "sth 3,0(0)", sth(3, 0, 0), {0: A}),
    Refusal("sth_ra0_dmax", "sth 3,32767(0)", sth(3, 0x7FFF, 0), {0: A}),
    Refusal("sth_ra0_dneg1", "sth 3,-1(0)", sth(3, -1, 0), {0: A}),
    Refusal("sth_wrap", "sth 3,1(4)", sth(3, 1, 4), {4: 0xFFFFFFFF}),
    Refusal("sth_odd_disp", "sth 3,1(4)", sth(3, 1, 4), {4: A}),
    Refusal("stb_ra0_zero_base", "stb 3,0(0)", stb(3, 0, 0), {0: A}),
    Refusal("stb_ra0_dmax", "stb 3,32767(0)", stb(3, 0x7FFF, 0), {0: A}),
    Refusal("stb_ra0_dneg1", "stb 3,-1(0)", stb(3, -1, 0), {0: A}),
    Refusal("stb_wrap", "stb 3,1(4)", stb(3, 1, 4), {4: 0xFFFFFFFF}),
    Refusal("stbx_ra0_unmapped", "stbx 3,0,5", stbx(3, 0, 5), {0: A, 5: 0x81800000}),
    Refusal("stbx_wrap", "stbx 3,4,5", stbx(3, 4, 5), {4: 0xFFFFFFFF, 5: 1}),
    Refusal("lwzux_ra0", "lwzux 3,0,5", lwzux(3, 0, 5), {0: A, 5: A}),
    Refusal("lwzux_ra_eq_rd", "lwzux 4,4,5", lwzux(4, 4, 5), {4: A - 8, 5: 8}),
    Refusal("lwzux_misaligned", "lwzux 3,4,5", lwzux(3, 4, 5), {4: A, 5: 1}),
    Refusal("lwzux_wrap", "lwzux 3,4,5", lwzux(3, 4, 5), {4: 0xFFFFFFFF, 5: 1}),
    Refusal("lwzux_past_end", "lwzux 3,4,5", lwzux(3, 4, 5), {4: 0x817FFFFC, 5: 4}),
    Refusal("stwux_misaligned", "stwux 3,4,5", stwux(3, 4, 5), {4: A, 5: 1}),
    Refusal("stwux_wrap", "stwux 3,4,5", stwux(3, 4, 5), {4: 0xFFFFFFFF, 5: 1}),
    Refusal("stwux_past_end", "stwux 3,4,5", stwux(3, 4, 5), {4: 0x817FFFFC, 5: 4}),
    Refusal("stwux_below_ram", "stwux 3,4,5", stwux(3, 4, 5), {4: 0x7FFFFFFC, 5: 0}),
    Refusal("dcbf_past_end", "dcbf 4,5", dcbf(4, 5), {4: 0x81800000}),
    Refusal("dcbf_below_ram", "dcbf 4,5", dcbf(4, 5), {4: 0x7FFFFFFF}),
    Refusal("dcbf_wrap", "dcbf 4,5", dcbf(4, 5), {4: 0xFFFFFFFF, 5: 1}),
    Refusal("dcbf_ra0_unmapped", "dcbf 0,5", dcbf(0, 5), {0: A, 5: 0x81800000}),
]

# Single-bit variants: flipping any listed IBM bit of the base word must be refused.
# POLICY bits are Rc (31), OE (21) and reserved/unsupported fields; each is named per form.
MASK_FORMS = [
    ("stbx", "stbx 3,4,5", stbx(3, 4, 5), [31]),
    ("lwzux", "lwzux 3,4,5", lwzux(3, 4, 5), [31]),
    ("stwux", "stwux 3,4,5", stwux(3, 4, 5), [31]),
    ("rlwimi", "rlwimi 3,4,5,6,7", rlwimi(4, 3, 5, 6, 7), [31]),
    ("bclr", "bclr 12,2", bclr(12, 2), [6, 7, 8, 9, 10, 16, 17, 18, 19, 20, 31]),
    ("or", "or 3,4,5", or_(3, 4, 5), [31]),
    ("subf", "subf 3,4,5", subf(3, 4, 5), [21, 31]),
    ("cmpl", "cmplw 3,4", cmplw(3, 4), [6, 7, 8, 9, 10, 31]),
    ("sync", "sync", SYNC, list(range(6, 21)) + [31]),
    ("eieio", "eieio", EIEIO, list(range(6, 21)) + [31]),
    ("dcbf", "dcbf 4,5", dcbf(4, 5), list(range(6, 11)) + [31]),
]

# Effective-address classification rows: label, address. Expected outcome per access width is
# derived from the mapped RAM window and natural alignment (POLICY for halfword and word).
EDGE_ROWS = [
    ("first_byte", 0x80000000), ("mid_odd1", 0x80004001), ("mid_odd2", 0x80004002),
    ("mid_odd3", 0x80004003), ("last_word", 0x817FFFFC), ("last_word_p1", 0x817FFFFD),
    ("last_half", 0x817FFFFE), ("last_byte", 0x817FFFFF), ("past_end", 0x81800000),
    ("below_ram", 0x7FFFFFFF), ("below_aligned", 0x7FFFFFFC), ("zero", 0x00000000),
    ("max_address", 0xFFFFFFFF),
]

# Forms whose effective address is classified by the matrix: id, asm, word (loads and stores use
# r3 as data and r4 as the address; indexed forms add r5 = 0), access width in bytes.
EDGE_FORMS = [
    ("lhz", "lhz 3,0(4)", lhz(3, 0, 4), 2),
    ("sth", "sth 3,0(4)", sth(3, 0, 4), 2),
    ("stb", "stb 3,0(4)", stb(3, 0, 4), 1),
    ("stbx", "stbx 3,4,5", stbx(3, 4, 5), 1),
    ("lwzux", "lwzux 3,4,5", lwzux(3, 4, 5), 4),
    ("dcbf", "dcbf 4,5", dcbf(4, 5), 1),
]

# The four time-base encodings stay refused in Phase 13 (roadmap SC4 exception); the vector
# composes each word from its fields and names its class. Phase 14 TIME-02 owns the values.
TIME_BASE = [
    ("tb_mfspr_tbl", "mfspr 3,268", xfx_form(31, 3, 268, 339), ("mfspr", "TBL", 3)),
    ("tb_mfspr_tbu", "mfspr 3,269", xfx_form(31, 3, 269, 339), ("mfspr", "TBU", 3)),
    ("tb_mftb_tbl", "mftb 3,268", xfx_form(31, 3, 268, 371), ("mftb", "TBL", 3)),
    ("tb_mftb_tbu", "mftb 3,269", xfx_form(31, 3, 269, 371), ("mftb", "TBU", 3)),
]

NEIGHBORS = [
    ("lbz", "lbz 3,0(4)", d_form(34, 3, 4, 0)),
    ("lbzu", "lbzu 3,1(4)", d_form(35, 3, 4, 1)),
    ("lhzu", "lhzu 3,2(4)", d_form(41, 3, 4, 2)),
    ("lha", "lha 3,2(4)", d_form(42, 3, 4, 2)),
    ("lhau", "lhau 3,2(4)", d_form(43, 3, 4, 2)),
    ("stbu", "stbu 3,1(4)", d_form(39, 3, 4, 1)),
    ("sthu", "sthu 3,2(4)", d_form(45, 3, 4, 2)),
    ("lbzx", "lbzx 3,4,5", x_form(31, 3, 4, 5, 87)),
    ("lhzx", "lhzx 3,4,5", x_form(31, 3, 4, 5, 279)),
    ("lhax", "lhax 3,4,5", x_form(31, 3, 4, 5, 343)),
    ("sthx", "sthx 3,4,5", x_form(31, 3, 4, 5, 407)),
    ("stwx", "stwx 3,4,5", x_form(31, 3, 4, 5, 151)),
    ("lbzux", "lbzux 3,4,5", x_form(31, 3, 4, 5, 119)),
    ("lhzux", "lhzux 3,4,5", x_form(31, 3, 4, 5, 311)),
    ("stwux_rc1", "stwux. 3,4,5", stwux(3, 4, 5, 1)),
    ("stwux_ra0", "stwux 3,0,5", stwux(3, 0, 5)),
    ("bclr_bo4", "bclr 4,2", bclr(4, 2)),
    ("bclr_lk1", "bclrl 12,2", bclr(12, 2, lk=1)),
    ("bcctr", "bcctr 12,2", x_form(19, 12, 2, 0, 528)),
    ("rlwimi_rc1", "rlwimi. 3,29,0,30,27", rlwimi(29, 3, 0, 30, 27, 1)),
    ("bclr_bo16", "bclr 16,2", bclr(16, 2)),
    ("bclr_bo18", "bclr 18,2", bclr(18, 2)),
    ("bclr_bo13", "bclr 13,2", bclr(13, 2)),
    ("bclr_bo15", "bclr 15,2", bclr(15, 2)),
    ("bclr_bh1", "bclr 12,2,1", bclr(12, 2, bh=1)),
    ("stbux", "stbux 3,4,5", x_form(31, 3, 4, 5, 247)),
    ("sthux", "sthux 3,4,5", x_form(31, 3, 4, 5, 439)),
    ("lhbrx", "lhbrx 3,4,5", x_form(31, 3, 4, 5, 790)),
    ("sthbrx", "sthbrx 3,4,5", x_form(31, 3, 4, 5, 918)),
    ("and", "and 3,4,5", x_form(31, 4, 3, 5, 28)),
    ("andc", "andc 3,4,5", x_form(31, 4, 3, 5, 60)),
    ("xor", "xor 3,4,5", x_form(31, 4, 3, 5, 316)),
    ("nor", "nor 3,4,5", x_form(31, 4, 3, 5, 124)),
    ("extsb", "extsb 3,4", x_form(31, 4, 3, 0, 954)),
    ("extsh", "extsh 3,4", x_form(31, 4, 3, 0, 922)),
    ("cntlzw", "cntlzw 3,4", x_form(31, 4, 3, 0, 26)),
    ("slw", "slw 3,4,5", x_form(31, 4, 3, 5, 24)),
    ("srw", "srw 3,4,5", x_form(31, 4, 3, 5, 536)),
    ("sraw", "sraw 3,4,5", x_form(31, 4, 3, 5, 792)),
    ("srawi", "srawi 3,4,7", x_form(31, 4, 3, 7, 824)),
    ("neg", "neg 3,4", xo_form(31, 3, 4, 0, 0, 104)),
    ("subfc", "subfc 3,4,5", xo_form(31, 3, 4, 5, 0, 8)),
    ("subfe", "subfe 3,4,5", xo_form(31, 3, 4, 5, 0, 136)),
    ("addc", "addc 3,4,5", xo_form(31, 3, 4, 5, 0, 10)),
    ("adde", "adde 3,4,5", xo_form(31, 3, 4, 5, 0, 138)),
    ("mullw", "mullw 3,4,5", xo_form(31, 3, 4, 5, 0, 235)),
    ("divwu", "divwu 3,4,5", xo_form(31, 3, 4, 5, 0, 459)),
    ("cmp", "cmpw 3,4", cmp_form(31, 0, 0, 3, 4, 0)),
    ("andis", "andis. 3,4,0xff", d_form(29, 4, 3, 0x00FF)),
    ("xori", "xori 3,4,0xff", d_form(26, 4, 3, 0x00FF)),
    ("mulli", "mulli 3,4,-7", d_form(7, 3, 4, -7)),
    ("subfic", "subfic 3,4,100", d_form(8, 3, 4, 100)),
    ("isync", "isync", x_form(19, 0, 0, 0, 150)),
    ("icbi", "icbi 4,5", x_form(31, 0, 4, 5, 982)),
]

# Each value below is an independently stated fact from the manuals (not a vector output):
# (description, setup state, word, expected outcome and checks).
def known_answers():
    base = State(mem={A: 0x80, A + 1: 0x01})
    cases = []

    def run(state, word):
        return execute(state, word)

    s = State(gpr=[A if i == 4 else 0 for i in range(32)], mem=base.mem)
    status, out = run(s, lhz(3, 0, 4))
    cases.append(("lhz zero-extends halfword 80 01", status == "ok" and out.gpr[3] == 0x00008001))
    gpr = [0] * 32
    gpr[3], gpr[4] = 0x12345678, A
    status, out = run(State(gpr), sth(3, 0, 4))
    cases.append(("sth stores 56 78", status == "ok" and out.load(A, 2) == 0x5678 and out.load(A + 2, 2) == 0))
    status, out = run(State(gpr), stb(3, 0, 4))
    cases.append(("stb stores only 78", status == "ok" and out.load(A, 1) == 0x78 and out.load(A + 1, 1) == 0))
    gpr = [0] * 32
    gpr[4], gpr[5] = 5, 3
    status, out = run(State(gpr), subf(3, 4, 5))
    cases.append(("subf 3,4,5 with r4=5,r5=3 is 0xFFFFFFFE", status == "ok" and out.gpr[3] == 0xFFFFFFFE))
    gpr = [0] * 32
    gpr[3], gpr[4] = 0xFFFFFFFF, 1
    status, out = run(State(gpr), cmplw(3, 4))
    cases.append(("cmplw 0xFFFFFFFF vs 1 is GT", status == "ok" and out.cr == CR_GT))
    gpr = [0] * 32
    gpr[4] = 0xF0F0F0F0
    status, out = run(State(gpr), andi_(3, 4, 0x00FF))
    cases.append(("andi. 0xF0F0F0F0 & 0xFF is 0xF0 with CR0=GT",
                  status == "ok" and out.gpr[3] == 0xF0 and out.cr == CR_GT))
    gpr = [0] * 32
    gpr[4] = 0xFFFF0000
    status, out = run(State(gpr), andi_(3, 4, 0xFFFF))
    cases.append(("andi. 0xFFFF0000 & 0xFFFF is 0 with CR0=EQ",
                  status == "ok" and out.gpr[3] == 0 and out.cr == CR_EQ))
    # stwux 4,4,5 with r4=0x80003FF0, r5=0x10: PEM EA = (RA)+(RB) = 0x80004000; MEM(EA,4) <- (RS) = the
    # OLD r4 = 0x80003FF0 (the store reads RS before RA is overwritten); RA <- EA = 0x80004000.
    gpr = [0] * 32
    gpr[4], gpr[5] = 0x80003FF0, 0x10
    status, out = run(State(gpr), stwux(4, 4, 5))
    cases.append(("stwux 4,4,5 stores the old RA 0x80003FF0 at 0x80004000 and sets r4=0x80004000",
                  status == "ok" and out.load(A, 4) == 0x80003FF0 and out.gpr[4] == A))
    # Compiled-guest words, each computed by hand from the PEM pseudo-code (rlwimi: RA <- (rotl(RS,SH) & m) |
    # (RA & ~m), m = MASK(MB,ME)). All four have SH 0 so the rotate is the identity; MB > ME so the run wraps and
    # only the bits ME < i < MB are outside the mask (IBM numbering, bit 0 the most significant).
    #   0x53a30774: rS r29, RA r3, MB 29, ME 26: zero bits 27,28 -> m = 0xFFFFFFE7, hole 0x00000018.
    #     RS 0x13579BC7 (hole clear), RA 0xFEDCBA98 (hole 0x18 set): (RS & m) = 0x13579BC7, (RA & 0x18) = 0x18
    #     -> 0x13579BC7 | 0x18 = 0x13579BDF.
    #   0x53a307b6: rS r29, MB 30, ME 27: zero bits 28,29 -> m = 0xFFFFFFF3, hole 0x0000000C.
    #     RS 0x2468ACE0, RA 0xFEDCBA9F: 0x2468ACE0 | (0x9F & 0x0C = 0x0C) -> 0x2468ACEC.
    #   0x53c30774: rS r30 (same fields otherwise): RS 0x3C96E1A5, RA 0x71B8D2F9: (0xA5 & 0xE7 = 0xA5) |
    #     (0xF9 & 0x18 = 0x18) -> 0x3C96E1BD.
    #   0x53c307b6: rS r30, MB 30, ME 27: RS 0xC3E16930, RA 0x0F1E2D3F: (0x30 & 0xF3 = 0x30) |
    #     (0x3F & 0x0C = 0x0C) -> 0xC3E1693C.
    #   0x4d820020: bclr 12,2 (BO 12 = branch if CR[BI] set, no CTR use; BI 2 = CR0[EQ]): CR0 = EQ and
    #     LR = 0x80003207 -> NIA = LR[0:29] || 0b00 = 0x80003204; with CR0 = LT the branch is not taken -> pc + 4.
    for word, rs, rs_value, ra_value, expected in (
            (0x53A30774, 29, 0x13579BC7, 0xFEDCBA98, 0x13579BDF),
            (0x53A307B6, 29, 0x2468ACE0, 0xFEDCBA9F, 0x2468ACEC),
            (0x53C30774, 30, 0x3C96E1A5, 0x71B8D2F9, 0x3C96E1BD),
            (0x53C307B6, 30, 0xC3E16930, 0x0F1E2D3F, 0xC3E1693C)):
        gpr = [0] * 32
        gpr[rs], gpr[3] = rs_value, ra_value
        status, out = run(State(gpr), word)
        cases.append(("compiled rlwimi 0x%08x with rS r%d gives r3=0x%08x" % (word, rs, expected),
                      status == "ok" and out.gpr[3] == expected and out.gpr[rs] == rs_value))
    status, out = run(State(cr=CR_EQ, pc=0x80003100, lr=0x80003207), 0x4D820020)
    cases.append(("bclr 0x4d820020 with CR0=EQ and LR=0x80003207 branches to 0x80003204",
                  status == "ok" and out.pc == 0x80003204 and out.lr == 0x80003207))
    status, out = run(State(cr=CR_LT, pc=0x80003100, lr=0x80003207), 0x4D820020)
    cases.append(("bclr 0x4d820020 with CR0=LT falls through to pc+4",
                  status == "ok" and out.pc == 0x80003104))
    for ea, size, expected in ((0x817FFFFF, 1, "ok"), (0x81800000, 1, "fault"), (0x817FFFFE, 2, "ok"),
                               (0x817FFFFF, 2, "fault"), (0x7FFFFFFF, 1, "fault"), (0x817FFFFC, 4, "ok")):
        cases.append(("window edge %08x width %d" % (ea, size), ("ok" if mapped(ea, size) and ea % size == 0
                                                                  else "fault") == expected))
    return cases


def classify_time_base(word):
    """Name a time-base encoding by decoding its fields; None for any other word."""
    if bits(word, 0, 5) != 31:
        return None
    xo = bits(word, 21, 30)
    if xo not in (339, 371):
        return None
    field = bits(word, 11, 20)
    number = ((field & 31) << 5) | (field >> 5)         # undo the swapped halves
    if number not in (268, 269):
        return None
    return ("mfspr" if xo == 339 else "mftb", "TBL" if number == 268 else "TBU", bits(word, 6, 10))


def mask_of(positions):
    mask = 0
    for position in positions:
        mask |= 1 << (31 - position)
    return mask


def derive_vec(v):
    tags = {v.vid + ".word": v.word}
    for reg in sorted(v.regs):
        tags["%s.in.r%d" % (v.vid, reg)] = v.regs[reg]
    tags[v.vid + ".in.cr"] = v.cr
    gpr = [0] * 32
    for reg, value in v.regs.items():
        gpr[reg] = value
    before = State(gpr, v.cr)
    if v.mem:
        address, word = v.mem
        before.store(address, 4, word)
        tags[v.vid + ".mem_addr"] = address
        tags[v.vid + ".in.mem"] = word
    status, after = execute(before, v.word)
    if status != "ok":
        raise ValueError("vector %s is not a successful vector (%s)" % (v.vid, status))
    for reg in range(32):
        if after.gpr[reg] != gpr[reg]:
            tags["%s.out.r%d" % (v.vid, reg)] = after.gpr[reg]
    tags[v.vid + ".out.cr"] = after.cr
    if v.mem:
        tags[v.vid + ".out.mem"] = after.load(v.mem[0], 4)
    return tags


def derive_branch(b):
    tags = {b.vid + ".word": b.word, b.vid + ".in.cr": b.cr, b.vid + ".in.lr": b.lr, b.vid + ".in.pc": b.pc}
    status, after = execute(State(cr=b.cr, pc=b.pc, lr=b.lr), b.word)
    if status != "ok":
        raise ValueError("branch vector %s is not a successful vector (%s)" % (b.vid, status))
    tags[b.vid + ".out.pc"] = after.pc
    return tags


def derive_refusal(r):
    tags = {r.vid + ".word": r.word}
    gpr = [0] * 32
    for reg in sorted(r.regs):
        tags["%s.in.r%d" % (r.vid, reg)] = r.regs[reg]
        gpr[reg] = r.regs[reg]
    status, _ = execute(State(gpr), r.word)
    if status == "ok":
        raise ValueError("refusal %s unexpectedly succeeds" % r.vid)
    tags[r.vid + ".stop"] = STOP_NAME[status]
    return tags


def derive_mask(entry):
    name, _, word, positions = entry
    state = State([A if i == 4 else 0 for i in range(32)], mem={A: 1})
    if execute(state, word)[0] != "ok":
        raise ValueError("mask base %s does not execute" % name)
    for position in positions:
        if execute(state, word ^ (1 << (31 - position)))[0] != "unsupported":
            raise ValueError("mask %s bit %d is not refused" % (name, position))
    return {"mask_%s.word" % name: word, "mask_%s.mask" % name: mask_of(positions)}


def derive_edges():
    tags = {}
    for name, asm, word, width in EDGE_FORMS:
        tags["edge_base.%s.word" % name] = word
    for label, ea in EDGE_ROWS:
        tags["edge_%s.ea" % label] = ea
        for width, suffix in ((1, "byte"), (2, "half"), (4, "word")):
            ok = ea % width == 0 and mapped(ea, width)
            tags["edge_%s.%s" % (label, suffix)] = OK if ok else FAULT
    return tags


def derive_time_base(entry):
    name, _, word, expected = entry
    if classify_time_base(word) != expected:
        raise ValueError("time-base word %s does not classify as %r" % (name, expected))
    if decode(word) is not None:
        raise ValueError("time-base word %s must stay unimplemented in Phase 13" % name)
    return {name + ".word": word}


def derive_neighbor(entry):
    name, _, word = entry
    if execute(State(), word)[0] != "unsupported":
        raise ValueError("neighbor %s is on the Implement list" % name)
    return {"neighbor_%s.word" % name: word}


def all_tags():
    tags, vectors = {}, 0

    def add(new):
        for key, value in new.items():
            if key in tags:
                raise ValueError("duplicate reference id " + key)
            tags[key] = value

    for v in VECTORS:
        add(derive_vec(v)); vectors += 1
    for b in BRANCH_VECTORS:
        add(derive_branch(b)); vectors += 1
    for r in REFUSALS:
        add(derive_refusal(r)); vectors += 1
    for m in MASK_FORMS:
        add(derive_mask(m)); vectors += 1
    add(derive_edges()); vectors += len(EDGE_FORMS) * len(EDGE_ROWS)
    for t in TIME_BASE:
        add(derive_time_base(t)); vectors += 1
    for n in NEIGHBORS:
        add(derive_neighbor(n)); vectors += 1
    return tags, vectors


# --- comparison with the C test ---------------------------------------------

TAG = re.compile(r"(?P<lit>UINT32_C\(\s*0[xX][0-9A-Fa-f]+\s*\)|0[xX][0-9A-Fa-f]+[uU]?|[0-9]+[uU]?|GC_[A-Z_]+)"
                 r"\s*/\*\s*ref:(?P<id>[A-Za-z0-9_.]+)\s*\*/")


def parse_literal(text):
    text = text.strip()
    if text.startswith("GC_"):
        return text
    text = text.replace("UINT32_C(", "").replace(")", "").rstrip("uU").strip()
    return int(text, 0)


def c_tags(text):
    found = {}
    for match in TAG.finditer(text):
        found.setdefault(match.group("id"), []).append(parse_literal(match.group("lit")))
    return found


def check_text(text):
    """Return (problems, vector_count, tag_count). problems are FORMS_REF_* lines."""
    expected, vectors = all_tags()
    found = c_tags(text)
    problems = []
    for key in sorted(expected):
        if key not in found:
            problems.append("FORMS_REF_MISSING " + key)
        elif len(found[key]) != 1 or found[key][0] != expected[key]:
            problems.append("FORMS_REF_MISMATCH %s expected=%r found=%r" % (key, expected[key], found[key]))
    for key in sorted(set(found) - set(expected)):
        problems.append("FORMS_REF_UNKNOWN " + key)
    return problems, vectors, len(expected)


def check_file(path):
    problems, vectors, count = check_text(Path(path).read_text())
    for line in problems:
        print(line)
    if problems:
        return 1
    print("FORMS_REF_PASS vectors=%d tags=%d" % (vectors, count))
    return 0


def self_test(path):
    text = Path(path).read_text()
    problems, _, _ = check_text(text)
    if problems:
        print("FORMS_REF_SELFTEST_FAIL baseline does not pass: " + problems[0])
        return 1
    for reason, passed in known_answers():
        if not passed:
            print("FORMS_REF_SELFTEST_FAIL known answer: " + reason)
            return 1
    cases = 0
    first = TAG.search(text)
    numeric = next(m for m in TAG.finditer(text) if not m.group("lit").startswith("GC_"))
    mutations = []
    literal = numeric.group("lit")
    digits = re.search(r"[0-9A-Fa-f]+(?=[uU]?\)?$)", literal)
    flipped = literal[:digits.start()] + ("%x" % (int(digits.group(0), 16) ^ 1)).zfill(len(digits.group(0))) \
        + literal[digits.end():]
    mutations.append(("FORMS_REF_MISMATCH " + numeric.group("id"),
                      text[:numeric.start("lit")] + flipped + text[numeric.end("lit"):]))
    name = first.group("id")
    mutations.append(("FORMS_REF_MISSING " + name, text.replace("ref:" + name, "ref:zz_missing", 1)))
    mutations.append(("FORMS_REF_UNKNOWN zz_missing", text.replace("ref:" + name, "ref:zz_missing", 1)))
    mutations.append(("FORMS_REF_MISMATCH " + name,
                      text + "\nstatic const unsigned x = 0 " + first.group(0) + ";\n"))
    with tempfile.TemporaryDirectory(prefix="forms-reference-selftest-") as directory:
        for expect, mutated in mutations:
            copy = Path(directory) / "forms_api.c"
            copy.write_text(mutated)
            found, _, _ = check_text(copy.read_text())
            if not any(line.startswith(expect) for line in found):
                print("FORMS_REF_SELFTEST_FAIL mutation not caught: " + expect)
                return 1
            cases += 1
    print("FORMS_REF_SELFTEST_PASS cases=%d known_answers=%d" % (cases, len(known_answers())))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", metavar="C_FILE", help="re-derive every tagged value and compare")
    group.add_argument("--self-test", action="store_true", help="prove a changed tagged literal is caught")
    args = parser.parse_args()
    try:
        if args.check:
            return check_file(args.check)
        return self_test(DEFAULT_C_FILE)
    except (ValueError, OSError) as exc:
        print("FORMS_REF_ERROR " + str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
