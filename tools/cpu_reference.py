#!/usr/bin/env python3
"""Reference model of the homebrew-cpu-1 instruction profile.

Sources are two public manuals only:
  PEM    Programming Environments Manual for 32-Bit Implementations of the
         PowerPC Architecture (MPCFPE32B)
  750CL  IBM PowerPC 750CL RISC Microprocessor User's Manual
The observable contract and the project policies come from
fixtures/cpu-oracle/inventory.tsv.

One instruction is executed at 0x80010000.  Importing this module reads and
writes nothing.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

MASK32 = 0xFFFFFFFF
RAM_BASE = 0x80000000
RAM_END = 0x81800000
CIA = 0x80010000
MAX_BYTES = 4 * 1024 * 1024
MAX_CASES = 3000
VECTOR_WINDOWS = ((0x80100000, 0x80100100), (0x817FFF00, 0x81800000))

RETIRED = "GC_BUDGET_EXHAUSTED"
UNSUPPORTED = "GC_UNSUPPORTED"
MEMFAULT = "GC_MEMORY_FAULT"
STOPS = (RETIRED, UNSUPPORTED, MEMFAULT)

# XER bits.  PEM 2.1.5 (SO, OV, CA, byte count); 750CL 2.1 implementation note
# (XER[16-23] is implemented).  Other bits are reserved; a write to XER keeps
# only this mask (policy project_proposed_xer_reserved_zero).
XER_SO = 0x80000000
XER_OV = 0x40000000
XER_CA = 0x20000000
XER_IMPLEMENTED = 0xE000FF7F

EDGE_TAGS = ("carry", "overflow", "record_cr0", "ra_zero", "register_overlap",
             "rotate_wrap", "branch_taken", "branch_not_taken")


# ---------------------------------------------------------------------------
# Decode tables
# ---------------------------------------------------------------------------

# XO-form, extended opcode in bits 22-30, OE in bit 21.  PEM 8.2; 750CL A.1.
XO_FORMS = {
    266: ("add", 3), 10: ("addc", 3), 138: ("adde", 3), 234: ("addme", 2),
    202: ("addze", 2), 40: ("subf", 3), 8: ("subfc", 3), 136: ("subfe", 3),
    232: ("subfme", 2), 200: ("subfze", 2), 104: ("neg", 2),
    235: ("mullw", 3), 491: ("divw", 3), 459: ("divwu", 3),
}
# mulhw, mulhwu: bit 21 is reserved.  PEM 8.2.
MULH_FORMS = {75: "mulhw", 11: "mulhwu"}
# X-form rA <- rS op rB, with Rc.  PEM 8.2.
X_BINARY = {28: "and", 60: "andc", 444: "or", 412: "orc", 316: "xor",
            476: "nand", 124: "nor", 284: "eqv", 24: "slw", 536: "srw",
            792: "sraw"}
# X-form rA <- op rS, rB field reserved, with Rc.  PEM 8.2.
X_UNARY = {954: "extsb", 922: "extsh", 26: "cntlzw"}
# Indexed loads and stores, bit 31 reserved.  PEM 8.2.
X_LOADS = {87: "lbzx", 119: "lbzux", 279: "lhzx", 311: "lhzux", 343: "lhax",
           375: "lhaux", 23: "lwzx", 55: "lwzux", 790: "lhbrx", 534: "lwbrx"}
X_STORES = {215: "stbx", 247: "stbux", 407: "sthx", 439: "sthux",
            151: "stwx", 183: "stwux", 918: "sthbrx", 662: "stwbrx"}
# Cache block operations, bits 6-10 and 31 reserved.  PEM 8.2.
X_CACHE = {1014: "dcbz", 86: "dcbf", 54: "dcbst", 278: "dcbt",
           246: "dcbtst", 982: "icbi"}
TOUCH_HINTS = ("dcbt", "dcbtst")
# Ordering, all operand fields reserved.  PEM 8.2.
SYNC_WORDS = {0x7C0004AC: "sync", 0x7C0006AC: "eieio", 0x4C00012C: "isync"}
# XL-form CR logical, bit 31 reserved.  PEM 8.2.
CR_FORMS = {257: "crand", 129: "crandc", 289: "creqv", 225: "crnand",
            33: "crnor", 449: "cror", 417: "crorc", 193: "crxor"}
# D-form.  PEM 8.2; 750CL A.1.
D_LOADS = {34: "lbz", 35: "lbzu", 40: "lhz", 41: "lhzu", 42: "lha",
           43: "lhau", 32: "lwz", 33: "lwzu", 46: "lmw"}
D_STORES = {38: "stb", 39: "stbu", 44: "sth", 45: "sthu", 36: "stw",
            37: "stwu", 47: "stmw"}
D_LOGICAL = {28: "andi.", 29: "andis.", 24: "ori", 25: "oris", 26: "xori",
             27: "xoris"}

# Load and store shapes: size, sign extend, update, byte reverse.
# PEM 4.2.3.2, 4.2.3.3, 4.2.3.4 and the 8.2 page of each mnemonic.
ACCESS = {
    "lbz": (1, False, False, False), "lbzu": (1, False, True, False),
    "lbzx": (1, False, False, False), "lbzux": (1, False, True, False),
    "lhz": (2, False, False, False), "lhzu": (2, False, True, False),
    "lhzx": (2, False, False, False), "lhzux": (2, False, True, False),
    "lha": (2, True, False, False), "lhau": (2, True, True, False),
    "lhax": (2, True, False, False), "lhaux": (2, True, True, False),
    "lwz": (4, False, False, False), "lwzu": (4, False, True, False),
    "lwzx": (4, False, False, False), "lwzux": (4, False, True, False),
    "lhbrx": (2, False, False, True), "lwbrx": (4, False, False, True),
    "stb": (1, False, False, False), "stbu": (1, False, True, False),
    "stbx": (1, False, False, False), "stbux": (1, False, True, False),
    "sth": (2, False, False, False), "sthu": (2, False, True, False),
    "sthx": (2, False, False, False), "sthux": (2, False, True, False),
    "stw": (4, False, False, False), "stwu": (4, False, True, False),
    "stwx": (4, False, False, False), "stwux": (4, False, True, False),
    "sthbrx": (2, False, False, True), "stwbrx": (4, False, False, True),
}


def signed(value, bits=32):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


def decode(word):
    """Return (form_id, operands), or None if the word itself is refused."""
    word &= MASK32
    op = word >> 26
    f1 = (word >> 21) & 31
    f2 = (word >> 16) & 31
    f3 = (word >> 11) & 31
    imm = word & 0xFFFF
    simm = signed(imm, 16)
    rc = word & 1
    dot = "." if rc else ""

    # D-form arithmetic.  PEM 8.2.
    if op in (14, 15, 12, 13, 8, 7):
        name = {14: "addi", 15: "addis", 12: "addic", 13: "addic.",
                8: "subfic", 7: "mulli"}[op]
        return name, (f1, f2, simm)
    # D-form logical, operands written rA,rS,UIMM.  PEM 8.2.
    if op in D_LOGICAL:
        return D_LOGICAL[op], (f2, f1, imm)
    # cmpi, cmpli: bit 9 reserved, L=1 invalid.  PEM 8.2; 750CL 12.2.
    if op in (10, 11):
        if f1 & 3:
            return None
        if op == 11:
            return "cmpi", (f1 >> 2, 0, f2, simm)
        return "cmpli", (f1 >> 2, 0, f2, imm)
    # twi.  PEM 8.2.
    if op == 3:
        return "twi", (f1, f2, simm)
    # Rotates.  PEM 8.2.
    if op in (20, 21, 23):
        name = {20: "rlwimi", 21: "rlwinm", 23: "rlwnm"}[op] + dot
        return name, (f2, f1, f3, (word >> 6) & 31, (word >> 1) & 31)
    # b, ba, bl, bla.  PEM 8.2, 4.2.4.1.
    if op == 18:
        suffix = ("l" if rc else "") + ("a" if word & 2 else "")
        return "b" + suffix, (signed(word & 0x03FFFFFC, 26),)
    # bc family.  BO z bits are ignored (PEM 4.2.4.2; policy
    # project_proposed_bo_z_ignored); the y hint has no architectural effect.
    if op == 16:
        suffix = ("l" if rc else "") + ("a" if word & 2 else "")
        return "bc" + suffix, (f1, f2, signed(word & 0xFFFC, 16))
    # Loads.  Update forms with rA=0 or rA=rD are invalid; lmw with rA in the
    # loaded range is invalid.  PEM 8.2 (lbzu, lmw); 750CL 2.3.4.3.
    if op in D_LOADS:
        name = D_LOADS[op]
        if name == "lmw":
            if f2 >= f1:
                return None
        elif ACCESS[name][2] and (f2 == 0 or f2 == f1):
            return None
        return name, (f1, simm, f2)
    # Stores.  Update forms with rA=0 are invalid.  PEM 8.2 (stbu).
    if op in D_STORES:
        name = D_STORES[op]
        if name != "stmw" and ACCESS[name][2] and f2 == 0:
            return None
        return name, (f1, simm, f2)
    if op == 19:
        return _decode_19(word, f1, f2, f3)
    if op == 31:
        return _decode_31(word, f1, f2, f3)
    # Floating point, paired single, sc and all unlisted primary opcodes are
    # refused.  Inventory policy project_unlisted_refused.
    return None


def _decode_19(word, f1, f2, f3):
    xo = (word >> 1) & 0x3FF
    rc = word & 1
    if word in SYNC_WORDS:  # isync.  PEM 8.2.
        return SYNC_WORDS[word], ()
    if word == 0x4C000064:  # rfi, inherited.  PEM 8.2.
        return "rfi", ()
    if xo in CR_FORMS:  # PEM 8.2.
        return None if rc else (CR_FORMS[xo], (f1, f2, f3))
    if xo == 0:  # mcrf: bits 9-10, 14-15, 16-20, 31 reserved.  PEM 8.2.
        if rc or f1 & 3 or f2 & 3 or f3:
            return None
        return "mcrf", (f1 >> 2, f2 >> 2)
    if xo == 16:  # bclr: bits 16-20 reserved.  PEM 8.2.
        if f3:
            return None
        return ("bclrl" if rc else "bclr"), (f1, f2)
    if xo == 528:  # bcctr: BO[2]=0 is invalid.  PEM 8.2, 4.2.4.3.
        if f3 or not f1 & 4:
            return None
        return ("bcctrl" if rc else "bcctr"), (f1, f2)
    return None


def _decode_31(word, f1, f2, f3):
    xo = (word >> 1) & 0x3FF
    rc = word & 1
    dot = "." if rc else ""
    if word in SYNC_WORDS:  # sync, eieio.  PEM 8.2.
        return SYNC_WORDS[word], ()

    short = xo & 0x1FF
    if short in XO_FORMS:  # PEM 8.2.  None of these collides with an X-form.
        name, count = XO_FORMS[short]
        if count == 2 and f3:
            return None
        name += ("o" if xo & 0x200 else "") + dot
        return name, ((f1, f2, f3) if count == 3 else (f1, f2))
    if xo in MULH_FORMS:
        return MULH_FORMS[xo] + dot, (f1, f2, f3)
    if xo in X_BINARY:
        return X_BINARY[xo] + dot, (f2, f1, f3)
    if xo in X_UNARY:
        return None if f3 else (X_UNARY[xo] + dot, (f2, f1))
    if xo == 824:  # srawi.  PEM 8.2.
        return "srawi" + dot, (f2, f1, f3)
    if xo == 339 and not rc:  # mfspr.  PEM 8.2; 750CL 4.5.7.
        spr = f2 | (f3 << 5)
        names = {1: "mfspr_xer", 8: "mfspr_lr", 9: "mfspr_ctr",
                 22: "mfspr_dec", 26: "mfspr_srr0", 27: "mfspr_srr1",
                 # mfspr spelling of the inherited time-base reads, per the
                 # inventory "inherited words" line.  750CL 2.3.4.6.
                 268: "mftb_tbl", 269: "mftb_tbu"}
        return (names[spr], (f1, spr)) if spr in names else None
    if xo == 467 and not rc:  # mtspr.  PEM 8.2; 750CL 4.5.7.
        spr = f2 | (f3 << 5)
        names = {1: "mtspr_xer", 8: "mtspr_lr", 9: "mtspr_ctr",
                 22: "mtspr_dec", 26: "mtspr_srr0", 27: "mtspr_srr1"}
        return (names[spr], (spr, f1)) if spr in names else None

    # Everything below has bit 31 reserved.  PEM 4.1.2.2.2.
    if rc:
        return None
    if xo in (0, 32):  # cmp, cmpl: bit 9 reserved, L=1 invalid.  750CL 12.2.
        if f1 & 3:
            return None
        return ("cmp" if xo == 0 else "cmpl"), (f1 >> 2, 0, f2, f3)
    if xo == 4:  # tw.  PEM 8.2.
        return "tw", (f1, f2, f3)
    if xo == 19:  # mfcr: bits 11-20 reserved.  PEM 8.2.
        return None if f2 or f3 else ("mfcr", (f1,))
    if xo == 144:  # mtcrf: bits 11 and 20 reserved.  PEM 8.2.
        if word & 0x00100800:
            return None
        return "mtcrf", ((word >> 12) & 0xFF, f1)
    if xo == 512:  # mcrxr: bits 9-20 reserved.  PEM 8.2.
        return None if f1 & 3 or f2 or f3 else ("mcrxr", (f1 >> 2,))
    if xo == 83:  # mfmsr, inherited.  PEM 8.2.
        return None if f2 or f3 else ("mfmsr", (f1,))
    if xo == 146:  # mtmsr, inherited.  PEM 8.2.
        return None if f2 or f3 else ("mtmsr", (f1,))
    if xo == 371:  # mftb, only TBL and TBU.  PEM 8.2.
        tbr = f2 | (f3 << 5)
        names = {268: "mftb_tbl", 269: "mftb_tbu"}
        return (names[tbr], (f1, tbr)) if tbr in names else None
    if xo in X_LOADS:  # PEM 8.2 (lbzux): update with rA=0 or rA=rD invalid.
        name = X_LOADS[xo]
        if ACCESS[name][2] and (f2 == 0 or f2 == f1):
            return None
        return name, (f1, f2, f3)
    if xo in X_STORES:  # PEM 8.2 (stwux): update with rA=0 invalid.
        name = X_STORES[xo]
        if ACCESS[name][2] and f2 == 0:
            return None
        return name, (f1, f2, f3)
    if xo in X_CACHE:  # PEM 8.2.
        return None if f1 else (X_CACHE[xo], (f2, f3))
    return None


INHERITED = ("mfmsr", "mtmsr", "rfi", "mfspr_srr0", "mtspr_srr0",
             "mfspr_srr1", "mtspr_srr1", "mfspr_dec", "mtspr_dec",
             "mftb_tbl", "mftb_tbu")


# ---------------------------------------------------------------------------
# State and execution
# ---------------------------------------------------------------------------

class State:
    def __init__(self):
        self.r = [0] * 32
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
        other.cr, other.xer = self.cr, self.xer
        other.lr, other.ctr, other.pc = self.lr, self.ctr, self.pc
        other.mem = dict(self.mem)
        return other

    def same(self, other):
        keys = set(self.mem) | set(other.mem)
        return (self.r == other.r and self.cr == other.cr
                and self.xer == other.xer and self.lr == other.lr
                and self.ctr == other.ctr and self.pc == other.pc
                and all(self.mem.get(k, 0) == other.mem.get(k, 0)
                        for k in keys))

    def mapped(self, address, size):
        # Policy project_unmapped_fault: every byte must be RAM.
        self.accesses.append((address, size))
        return RAM_BASE <= address and address + size <= RAM_END

    def read(self, address, size):
        return bytes(self.mem.get(address + i, 0) for i in range(size))

    def write(self, address, data):
        for i, byte in enumerate(data):
            self.mem[address + i] = byte


def set_cr_field(state, field, value):
    shift = 28 - 4 * field
    state.cr = (state.cr & ~(0xF << shift) & MASK32) | (value << shift)


def cr_bit(state, index):
    return (state.cr >> (31 - index)) & 1


def record(state, result):
    # CR0 = signed comparison of the result with zero, then XER[SO].
    # PEM 2.1.3.
    value = signed(result)
    field = 8 if value < 0 else 4 if value > 0 else 2
    set_cr_field(state, 0, field | (state.xer >> 31))


def set_ca(state, carry):
    state.xer = (state.xer & ~XER_CA) | (XER_CA if carry else 0)


def set_ov(state, overflow):
    # OV follows the instruction; SO is sticky.  PEM 2.1.5.
    state.xer &= ~XER_OV
    if overflow:
        state.xer |= XER_OV | XER_SO


def rotl(value, count):
    count &= 31
    return ((value << count) | (value >> (32 - count))) & MASK32


def mask(mb, me):
    # MASK(x, y): ones from bit x through bit y, wrapping if x > y.
    # PEM 8.1.3.
    head = MASK32 >> mb
    tail = (MASK32 << (31 - me)) & MASK32
    return head & tail if mb <= me else head | tail


ARITH_RE = re.compile(
    r"^(add|addc|adde|addme|addze|subf|subfc|subfe|subfme|subfze|neg|mullw"
    r"|divw|divwu)(o?)(\.?)$")


def _arithmetic(state, base, oe, rc, ops):
    r = state.r
    a = r[ops[1]]
    b = r[ops[2]] if len(ops) == 3 else 0
    ca = 1 if state.xer & XER_CA else 0
    carry_out = False
    if base == "mullw":
        # Low 32 bits; OV if the signed product needs more.  PEM 8.2 mullwx.
        product = signed(a) * signed(b)
        result = product & MASK32
        overflow = not -0x80000000 <= product <= 0x7FFFFFFF
    elif base == "divw":
        # Truncating signed quotient.  PEM 8.2 divwx.  Zero divisor and
        # 0x80000000 / -1 follow policy project_divide_undefined.
        overflow = b == 0 or (a == 0x80000000 and b == MASK32)
        if overflow:
            result = 0
        else:
            quotient = abs(signed(a)) // abs(signed(b))
            if (signed(a) < 0) != (signed(b) < 0):
                quotient = -quotient
            result = quotient & MASK32
    elif base == "divwu":
        # Unsigned quotient.  PEM 8.2 divwux; project_divide_undefined.
        overflow = b == 0
        result = 0 if overflow else a // b
    else:
        # Every add and subtract-from is x + y + carry.  PEM 8.2 and 4.2.1.1.
        x, y, cin = {
            "add": (a, b, 0),                  # addx
            "addc": (a, b, 0),                 # addcx
            "adde": (a, b, ca),                # addex
            "addme": (a, MASK32, ca),          # addmex
            "addze": (a, 0, ca),               # addzex
            "subf": (a ^ MASK32, b, 1),        # subfx
            "subfc": (a ^ MASK32, b, 1),       # subfcx
            "subfe": (a ^ MASK32, b, ca),      # subfex
            "subfme": (a ^ MASK32, MASK32, ca),  # subfmex
            "subfze": (a ^ MASK32, 0, ca),     # subfzex
            "neg": (a ^ MASK32, 0, 1),         # negx
        }[base]
        total = x + y + cin
        result = total & MASK32
        carry_out = total > MASK32
        overflow = not -0x80000000 <= signed(x) + signed(y) + cin <= 0x7FFFFFFF
    r[ops[0]] = result
    # add, subf and neg leave CA alone.  PEM 2.1.5.
    if base not in ("add", "subf", "neg", "mullw", "divw", "divwu"):
        set_ca(state, carry_out)
    if oe:
        set_ov(state, overflow)
    if rc:
        record(state, result)


def _logical(name, a, b):
    # PEM 4.2.1.3 and the 8.2 page of each mnemonic.
    return {
        "and": a & b,
        "andc": a & ~b,
        "or": a | b,
        "orc": a | ~b,
        "xor": a ^ b,
        "nand": ~(a & b),
        "nor": ~(a | b),
        "eqv": ~(a ^ b),
    }[name] & MASK32


def _branch(state, name, ops):
    link = (CIA + 4) & MASK32
    if name in ("b", "ba", "bl", "bla"):  # PEM 8.2 bx, 4.2.4.1.
        offset = ops[0]
        state.pc = (offset if name.endswith("a") else CIA + offset) & MASK32
        if name in ("bl", "bla"):
            state.lr = link
        return
    bo, bi = ops[0], ops[1]
    to_ctr = name.startswith("bcctr")
    to_lr = name.startswith("bclr")
    ctr_ok = True
    # BO[2]=0: decrement CTR and test it against BO[3].  PEM 4.2.4.2, 8.2.
    if not bo & 4:
        state.ctr = (state.ctr - 1) & MASK32
        ctr_ok = (state.ctr != 0) != bool(bo & 2)
    # BO[0]=1 ignores the condition, else CR[BI] must equal BO[1].
    cond_ok = bool(bo & 16) or cr_bit(state, bi) == ((bo >> 3) & 1)
    old_lr = state.lr
    # LR is written when LK=1 whether or not the branch is taken.
    # PEM 4.2.4.2 text (the instruction pseudocode indentation differs).
    if name in ("bcl", "bcla", "bclrl", "bcctrl"):
        state.lr = link
    if not (ctr_ok and cond_ok):
        state.pc = link
    elif to_lr:  # bclr: target LR[0-29] || 00, value before linking.
        state.pc = old_lr & ~3 & MASK32
    elif to_ctr:  # bcctr: target CTR[0-29] || 00.
        state.pc = state.ctr & ~3 & MASK32
    else:  # bc: relative or absolute displacement.  PEM 8.2 bcx.
        absolute = name in ("bca", "bcla")
        state.pc = (ops[2] if absolute else CIA + ops[2]) & MASK32


def _trap_taken(to, a, b):
    # TO bits: signed lt, signed gt, eq, unsigned lt, unsigned gt.
    # PEM 8.2 tw and twi.
    return bool((to & 16 and signed(a) < signed(b))
                or (to & 8 and signed(a) > signed(b))
                or (to & 4 and a == b)
                or (to & 2 and a < b)
                or (to & 1 and a > b))


def _memory(state, name, ops):
    r = state.r
    if name in ("lmw", "stmw"):
        first, disp, ra = ops
        ea = ((r[ra] if ra else 0) + disp) & MASK32  # PEM 8.2 lmw, stmw.
        size = 4 * (32 - first)
        # Policies project_multiple_align_fault and project_unmapped_fault.
        # 750CL 4.5.6.
        if not state.mapped(ea, size) or ea & 3:
            return MEMFAULT
        for index, reg in enumerate(range(first, 32)):
            address = ea + 4 * index
            if name == "lmw":
                r[reg] = int.from_bytes(state.read(address, 4), "big")
            else:
                state.write(address, r[reg].to_bytes(4, "big"))
        return RETIRED
    size, algebraic, update, reverse = ACCESS[name]
    if name.endswith("x"):  # (rA|0) + (rB).  PEM 4.2.3.1.2.
        reg, ra, rb = ops
        base = r[rb]
    else:  # (rA|0) + EXTS(d).  PEM 4.2.3.1.
        reg, base, ra = ops[0], ops[1], ops[2]
    ea = ((r[ra] if ra else 0) + base) & MASK32
    # Misaligned single accesses succeed: project_misaligned_single_ok.
    # PEM 3.1.1, 750CL 2.3.4.3.
    if not state.mapped(ea, size):
        return MEMFAULT
    if name.startswith("l"):
        data = state.read(ea, size)
        # Byte-reverse loads read little-endian.  PEM 8.2 lhbrx, lwbrx.
        value = int.from_bytes(data, "little" if reverse else "big")
        if algebraic:  # lha family sign extends.  PEM 8.2 lha.
            value = signed(value, 16) & MASK32
        r[reg] = value
    else:  # Stores take the low-order bytes of rS.  PEM 8.2.
        value = r[reg] & ((1 << (8 * size)) - 1)
        state.write(ea, value.to_bytes(size, "little" if reverse else "big"))
    if update:  # EA is placed into rA.  PEM 8.2 (lbzu, stwux).
        r[ra] = ea
    return RETIRED


def execute(name, ops, state):
    """Execute one decoded instruction in place and return the stop name.

    A result other than RETIRED leaves the state untouched.
    """
    if name in INHERITED:
        raise ValueError("inherited form is not modelled: " + name)
    r = state.r
    next_pc = (CIA + 4) & MASK32
    rc = name.endswith(".")
    stem = name[:-1] if rc else name
    arith = ARITH_RE.match(name)

    if name.startswith("b"):  # Branches set pc themselves.
        _branch(state, name, ops)
        return RETIRED
    if arith:
        _arithmetic(state, arith.group(1), bool(arith.group(2)), rc, ops)
    elif stem in ("mulhw", "mulhwu"):
        # High 32 bits of the 64-bit product.  PEM 8.2 mulhwx, mulhwux.
        a, b = r[ops[1]], r[ops[2]]
        if stem == "mulhw":
            a, b = signed(a), signed(b)
        r[ops[0]] = ((a * b) >> 32) & MASK32
        if rc:
            record(state, r[ops[0]])
    elif name == "addi":  # (rA|0) + SIMM.  PEM 8.2 addi.
        r[ops[0]] = ((r[ops[1]] if ops[1] else 0) + ops[2]) & MASK32
    elif name == "addis":  # (rA|0) + (SIMM || 16 zeros).  PEM 8.2 addis.
        r[ops[0]] = ((r[ops[1]] if ops[1] else 0) + (ops[2] << 16)) & MASK32
    elif name in ("addic", "addic."):  # Sets CA.  PEM 8.2 addic, addic.
        total = r[ops[1]] + (ops[2] & MASK32)
        r[ops[0]] = total & MASK32
        set_ca(state, total > MASK32)
        if rc:
            record(state, r[ops[0]])
    elif name == "subfic":  # not rA + SIMM + 1, sets CA.  PEM 8.2 subfic.
        total = (r[ops[1]] ^ MASK32) + (ops[2] & MASK32) + 1
        r[ops[0]] = total & MASK32
        set_ca(state, total > MASK32)
    elif name == "mulli":  # Low 32 bits.  PEM 8.2 mulli.
        r[ops[0]] = (signed(r[ops[1]]) * ops[2]) & MASK32
    elif stem in ("and", "andc", "or", "orc", "xor", "nand", "nor", "eqv"):
        r[ops[0]] = _logical(stem, r[ops[1]], r[ops[2]])
        if rc:
            record(state, r[ops[0]])
    elif name in ("andi.", "andis."):  # Always record.  PEM 8.2 andi.
        shift = 16 if name == "andis." else 0
        r[ops[0]] = r[ops[1]] & (ops[2] << shift)
        record(state, r[ops[0]])
    elif name in ("ori", "oris", "xori", "xoris"):  # PEM 4.2.1.3.
        value = ops[2] << (16 if name.endswith("is") else 0)
        source = r[ops[1]]
        r[ops[0]] = source | value if name.startswith("or") else source ^ value
    elif stem in ("extsb", "extsh"):  # PEM 8.2 extsbx, extshx.
        r[ops[0]] = signed(r[ops[1]], 8 if stem == "extsb" else 16) & MASK32
        if rc:
            record(state, r[ops[0]])
    elif stem == "cntlzw":  # 0 to 32.  PEM 8.2 cntlzwx.
        r[ops[0]] = 32 - r[ops[1]].bit_length()
        if rc:
            record(state, r[ops[0]])
    elif stem == "rlwimi":  # Insert under mask.  PEM 8.2 rlwimix.
        ra, rs, sh, mb, me = ops
        m = mask(mb, me)
        r[ra] = (rotl(r[rs], sh) & m) | (r[ra] & ~m & MASK32)
        if rc:
            record(state, r[ra])
    elif stem in ("rlwinm", "rlwnm"):  # PEM 8.2 rlwinmx, rlwnmx.
        ra, rs, sh, mb, me = ops
        count = r[sh] & 31 if stem == "rlwnm" else sh
        r[ra] = rotl(r[rs], count) & mask(mb, me)
        if rc:
            record(state, r[ra])
    elif stem in ("slw", "srw"):
        # Six-bit count; 32 to 63 give zero.  750CL 12.2 slwx, srwx.
        count = r[ops[2]] & 63
        source = r[ops[1]]
        if count > 31:
            result = 0
        elif stem == "slw":
            result = (source << count) & MASK32
        else:
            result = source >> count
        r[ops[0]] = result
        if rc:
            record(state, result)
    elif stem in ("sraw", "srawi"):
        # CA is set only if rS is negative and a one bit is shifted out.
        # PEM 8.2 srawx, srawix, 4.2.1.4.2.
        source = r[ops[1]]
        count = r[ops[2]] & 63 if stem == "sraw" else ops[2]
        negative = source >> 31
        if count > 31:
            result = MASK32 if negative else 0
            lost = source
        else:
            result = (signed(source) >> count) & MASK32
            lost = source & ((1 << count) - 1)
        r[ops[0]] = result
        set_ca(state, bool(negative and lost))
        if rc:
            record(state, result)
    elif name in ("cmp", "cmpi", "cmpl", "cmpli"):
        # LT, GT, EQ, SO into crfD.  PEM 8.2 and 4.2.1.2.
        field, _, ra, other = ops
        a = r[ra]
        if name == "cmp":
            a, b = signed(a), signed(r[other])
        elif name == "cmpl":
            b = r[other]
        elif name == "cmpi":
            a, b = signed(a), other
        else:
            b = other
        value = 8 if a < b else 4 if a > b else 2
        set_cr_field(state, field, value | (state.xer >> 31))
    elif name in CR_FORMS.values():  # PEM 8.2, 4.2.4.5.
        d, a, b = ops
        x, y = cr_bit(state, a), cr_bit(state, b)
        bit = {
            "crand": x & y, "crandc": x & (y ^ 1), "creqv": (x ^ y) ^ 1,
            "crnand": (x & y) ^ 1, "crnor": (x | y) ^ 1, "cror": x | y,
            "crorc": x | (y ^ 1), "crxor": x ^ y,
        }[name]
        state.cr = (state.cr & ~(0x80000000 >> d) & MASK32) | (bit << (31 - d))
    elif name == "mcrf":  # PEM 8.2 mcrf.
        set_cr_field(state, ops[0], (state.cr >> (28 - 4 * ops[1])) & 0xF)
    elif name == "mfcr":  # PEM 8.2 mfcr.
        r[ops[0]] = state.cr
    elif name == "mtcrf":  # CRM bit i selects CR field i.  PEM 8.2 mtcrf.
        crm, rs = ops
        for field in range(8):
            if crm & (0x80 >> field):
                set_cr_field(state, field, (r[rs] >> (28 - 4 * field)) & 0xF)
    elif name == "mcrxr":  # XER[0-3] to crfD, then clear.  PEM 8.2 mcrxr.
        set_cr_field(state, ops[0], state.xer >> 28)
        state.xer &= 0x0FFFFFFF
    elif name == "mfspr_xer":  # PEM 8.2 mfspr, 4.2.5.2.
        r[ops[0]] = state.xer
    elif name == "mfspr_lr":  # PEM 8.2 mfspr.
        r[ops[0]] = state.lr
    elif name == "mfspr_ctr":  # PEM 8.2 mfspr.
        r[ops[0]] = state.ctr
    elif name == "mtspr_xer":  # PEM 8.2 mtspr, 2.1.5; reserved bits read 0.
        state.xer = r[ops[1]] & XER_IMPLEMENTED
    elif name == "mtspr_lr":  # All 32 bits are held.  PEM 2.1.6.
        state.lr = r[ops[1]]
    elif name == "mtspr_ctr":  # PEM 8.2 mtspr.
        state.ctr = r[ops[1]]
    elif name in ("lmw", "stmw") or name in ACCESS:
        stop = _memory(state, name, ops)
        if stop != RETIRED:
            return stop
    elif name in X_CACHE.values():
        ra, rb = ops  # EA = (rA|0) + (rB).  PEM 8.2 dcbz and peers.
        ea = ((r[ra] if ra else 0) + r[rb]) & MASK32
        # The touch hints never fault; the others need the addressed byte
        # mapped.  project_cache_noop_checked, project_unmapped_fault.
        # PEM 8.2 dcbt, 750CL 3.4.2.1, PEM 4.3.3.1.
        if name not in TOUCH_HINTS and not state.mapped(ea, 1):
            return MEMFAULT
        if name == "dcbz":  # project_dcbz_ram.  750CL 3.4.2.2.
            state.write(ea & ~31, bytes(32))
    elif name in SYNC_WORDS.values():
        pass  # project_sync_noop.  PEM 4.2.6, 4.3.2.
    elif name in ("tw", "twi"):
        # A taken trap is refused: project_trap_refused.  PEM 4.2.4.6.
        to, ra = ops[0], ops[1]
        other = r[ops[2]] if name == "tw" else ops[2] & MASK32
        if _trap_taken(to, r[ra], other):
            return UNSUPPORTED
    else:
        raise ValueError("no rule for " + name)
    state.pc = next_pc
    return RETIRED


# ---------------------------------------------------------------------------
# Text forms
# ---------------------------------------------------------------------------

HEX8 = re.compile(r"^[0-9a-f]{8}$")
MEMKEY = re.compile(r"^m@([0-9a-f]{8})$")
MEMVAL = re.compile(r"^(?:[0-9a-f]{2})+$")
REGKEYS = {"r%d" % i: i for i in range(32)}
SCALARS = ("cr", "xer", "lr", "ctr")


def parse_assignments(items, allow_pc):
    """Parse key=value items into (scalar dict, memory byte dict)."""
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
        if not (key in REGKEYS or key in SCALARS or (allow_pc and key == "pc")):
            raise ValueError("unknown key: " + key)
        if not HEX8.match(value):
            raise ValueError("bad register value: " + item)
        values[key] = int(value, 16)
    return values, memory


def overlay(state, values, memory):
    for key, value in values.items():
        if key in REGKEYS:
            state.r[REGKEYS[key]] = value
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
        if before.r[i] != after.r[i]:
            parts.append("r%d=%08x" % (i, after.r[i]))
    for key in SCALARS:
        if getattr(before, key) != getattr(after, key):
            parts.append("%s=%08x" % (key, getattr(after, key)))
    if stop == RETIRED:
        parts.append("pc=%08x" % after.pc)
    changed = sorted(a for a in after.mem
                     if after.mem[a] != before.mem.get(a, 0))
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
    after = before.copy()
    decoded = decode(word)
    if decoded is None:
        return UNSUPPORTED, before, after
    working = before.copy()
    stop = execute(decoded[0], decoded[1], working)
    if stop == RETIRED:
        after = working
    after.accesses = working.accesses
    return stop, before, after


def expect(word, inputs):
    """Return the text after "out:" for a word and the text after "in:"."""
    stop, before, after = run(word, inputs)
    return format_out(stop, before, after)


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

ROOT_FILES = {
    "inventory": ("fixtures", "cpu-oracle", "inventory.tsv"),
    "vectors": ("fixtures", "cpu-oracle", "vectors.txt"),
    "known": ("fixtures", "cpu-oracle", "known-answers.txt"),
}


def root_path(kind):
    return Path(__file__).resolve().parents[1].joinpath(*ROOT_FILES[kind])


def decode_text(data):
    if len(data) > MAX_BYTES:
        raise ValueError("file over 4 MiB")
    text = data.decode("ascii")
    if "\r" in text:
        raise ValueError("CR in file")
    return text


def read_text(kind):
    with root_path(kind).open("rb") as handle:
        return decode_text(handle.read(MAX_BYTES + 1))


def check_size(text):
    if len(text.encode("ascii")) > MAX_BYTES:
        raise ValueError("file over 4 MiB")


COLUMNS = ["form_id", "class", "disposition", "encoding", "assembler",
           "policy"]


def parse_inventory(text):
    """Return (rows by form_id in file order, set of policy labels)."""
    check_size(text)
    rows, policies, header = {}, set(), False
    for line in text.split("\n"):
        if not line:
            continue
        if line.startswith("#"):
            match = re.match(r"^# policy (\w+):", line)
            if match:
                if match.group(1) in policies:
                    raise ValueError("duplicate policy")
                policies.add(match.group(1))
            continue
        cells = line.split("\t")
        if not header:
            if cells != COLUMNS:
                raise ValueError("unknown inventory header")
            header = True
            continue
        if len(cells) != len(COLUMNS):
            raise ValueError("unknown inventory field: " + line)
        row = dict(zip(COLUMNS, cells))
        if row["form_id"] in rows:
            raise ValueError("duplicate form_id: " + row["form_id"])
        if row["disposition"] not in ("admit", "refuse", "inherited"):
            raise ValueError("unknown disposition")
        if row["encoding"] not in ("asm", "manual", "none"):
            raise ValueError("unknown encoding")
        if row["policy"] != "-":
            if not set(row["policy"].split(",")) <= policies:
                raise ValueError("unknown policy in row " + row["form_id"])
        rows[row["form_id"]] = row
    return rows, policies


ORIGIN = re.compile(r"^manual:(PEM|750CL):[A-Z0-9]+(\.[0-9]+)*$")
CITE = re.compile(r"^(PEM|750CL):[A-Z0-9]+(\.[0-9]+)*"
                  r"(\+(PEM|750CL):[A-Z0-9]+(\.[0-9]+)*)*$")


def parse_cases(text, rows, policies, known):
    """Parse the vector grammar; known answers add cite= and edge=."""
    check_size(text)
    cases, ids = [], set()
    for line in text.split("\n"):
        if not line or line.startswith("#"):
            continue
        fields = line.split(" ")
        names = ["case=", "word=", "label=", "in:", "out:"]
        if len(fields) > 5 and fields[5].startswith("origin="):
            names.append("origin=")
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
        match = re.match(r"^([a-z0-9_.]+)/([1-9][0-9]*)$", ident)
        if not match or ident in ids:
            raise ValueError("bad or duplicate case id: " + ident)
        ids.add(ident)
        form = case["form"] = match.group(1)
        row = rows.get(form)
        if row is None or row["disposition"] == "inherited":
            raise ValueError("case for unknown form: " + ident)
        if not HEX8.match(case["word"]):
            raise ValueError("bad word: " + ident)
        if case["label"] != "-" and case["label"] not in policies:
            raise ValueError("unknown label: " + ident)
        wants_origin = row["encoding"] != "asm"
        if wants_origin != ("origin" in case):
            raise ValueError("origin field rule: " + ident)
        if wants_origin and not ORIGIN.match(case["origin"]):
            raise ValueError("bad origin: " + ident)
        decoded = decode(int(case["word"], 16))
        if row["disposition"] == "admit":
            if decoded is None or decoded[0] != form:
                raise ValueError("word does not decode to form: " + ident)
        elif decoded is not None:
            raise ValueError("refused word decodes: " + ident)
        if known:
            if not CITE.match(case["cite"]):
                raise ValueError("bad cite: " + ident)
            tags = [] if case["edge"] == "-" else case["edge"].split(",")
            if not set(tags) <= set(EDGE_TAGS) or len(set(tags)) != len(tags):
                raise ValueError("bad edge tags: " + ident)
            case["tags"] = tags
        cases.append(case)
    return cases


def check_scope(case, after):
    """Vector memory and fault addresses stay inside the allowed ranges."""
    def inside(address, size):
        return any(lo <= address and address + size <= hi
                   for lo, hi in VECTOR_WINDOWS)

    before = build_state(case["in"])
    for address in set(before.mem) | set(after.mem):
        if not inside(address, 1):
            raise ValueError("memory outside vector scope: " + case["case"])
    for address, size in after.accesses:
        unmapped = (0x81800000 <= address <= 0xBFFFFFFF
                    or address < RAM_END < address + size)
        if not (inside(address, size) or unmapped):
            raise ValueError("access outside vector scope: " + case["case"])


def validate_vectors(text, rows, policies):
    cases = parse_cases(text, rows, policies, known=False)
    if len(cases) > MAX_CASES:
        raise ValueError("too many cases")
    for case in cases:
        stop, before, after = run(int(case["word"], 16), case["in"])
        if format_out(stop, before, after) != case["out"]:
            raise ValueError("vector differs from model: " + case["case"])
        check_scope(case, after)
    covered = {case["form"] for case in cases}
    needed = {f for f, row in rows.items() if row["disposition"] != "inherited"}
    if needed - covered:
        raise ValueError("form with no case: " + min(needed - covered))
    missing = policies - {case["label"] for case in cases}
    if missing:
        raise ValueError("policy with no case: " + min(missing))
    return cases


def validate_known(text, rows, policies):
    cases = parse_cases(text, rows, policies, known=True)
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
    admitted = {f for f, row in rows.items() if row["disposition"] == "admit"}
    missing = admitted - {case["form"] for case in cases}
    if missing:
        raise ValueError("admit row with no known answer: " + min(missing))
    tags = {tag for case in cases for tag in case["tags"]}
    if set(EDGE_TAGS) - tags:
        raise ValueError("edge tag with no known answer")
    return cases


# ---------------------------------------------------------------------------
# Vector generation
# ---------------------------------------------------------------------------

def _x(xo, f1=0, f2=0, f3=0, rc=0, op=31):
    return (op << 26) | (f1 << 21) | (f2 << 16) | (f3 << 11) | (xo << 1) | rc


def _d(op, f1, f2, imm):
    return (op << 26) | (f1 << 21) | (f2 << 16) | (imm & 0xFFFF)


def _m(op, rs, ra, sh, mb, me, rc=0):
    return _d(op, rs, ra, 0) | (sh << 11) | (mb << 6) | (me << 1) | rc


def _bc(bo, bi, disp, aa=0, lk=0):
    return _d(16, bo, bi, disp & 0xFFFC) | (aa << 1) | lk


def _spr(xo, reg, number):
    return _x(xo, reg, number & 31, number >> 5)


def _inputs(regs=None, cr=0, xer=0, lr=0, ctr=0, mem=None):
    parts = ["r%d=%08x" % (i, v & MASK32)
             for i, v in sorted((regs or {}).items())]
    for key, value in (("cr", cr), ("xer", xer), ("lr", lr), ("ctr", ctr)):
        if value:
            parts.append("%s=%08x" % (key, value))
    parts.extend("m@%08x=%s" % (a, h) for a, h in sorted((mem or {}).items()))
    return ",".join(parts) or "-"


class Builder:
    def __init__(self, rows):
        self.rows = rows
        self.lines = []
        self.counts = {}

    def add(self, form, word, inputs, label="-", origin=None):
        self.counts[form] = self.counts.get(form, 0) + 1
        line = "case=%s/%d word=%08x label=%s in:%s out:%s" % (
            form, self.counts[form], word, label, inputs, expect(word, inputs))
        if origin:
            line += " origin=manual:" + origin
        self.lines.append(line)


# (rA value, rB value, XER) for the arithmetic forms.
PAIRS = (
    (0x12345678, 0x0FEDCBA9, 0),
    (0x7FFFFFFF, 0x00000001, 0),
    (0x80000000, 0xFFFFFFFF, XER_CA),
    (0xFFFFFFFF, 0x00000002, XER_SO | XER_OV),
    (0x00000000, 0x80000000, XER_CA),
    (0x80000001, 0x7FFFFFFE, XER_CA | XER_SO),
    (0x00000007, 0x00000000, XER_OV),
    (0xFFFFFFF3, 0x00000004, 0),
    (0x7FFFFFFE, 0x7FFFFFFD, XER_CA),
    (0x00010003, 0x00008001, 0),
)

# Register triples (D or S, A, B) with overlaps.
OVERLAPS = ((3, 3, 5), (3, 4, 3), (3, 4, 4), (6, 6, 6), (31, 0, 30))


def gen_arithmetic(builder):
    for short, (base, count) in sorted(XO_FORMS.items()):
        for oe in (0, 1):
            for rc in (0, 1):
                form = base + ("o" if oe else "") + ("." if rc else "")
                for n, (a, b, xer) in enumerate(PAIRS):
                    regs = {4: a, 3: 0x5A5A1234}
                    if count == 3:
                        regs[5] = b
                    word = _x(short + 512 * oe, 3, 4,
                              5 if count == 3 else 0, rc)
                    label = "-"
                    if base.startswith("divw"):
                        bad = b == 0 or (base == "divw" and a == 0x80000000
                                         and b == MASK32)
                        label = "project_divide_undefined" if bad else "-"
                    builder.add(form, word,
                                _inputs(regs, cr=0x13579BDF, xer=xer), label)
                d, a_reg, b_reg = OVERLAPS[(short + oe + rc) % len(OVERLAPS)]
                regs = {d: 0x40000013, a_reg: 0x7FFF0021, b_reg: 0x00030005}
                word = _x(short + 512 * oe, d, a_reg,
                          b_reg if count == 3 else 0, rc)
                builder.add(form, word, _inputs(regs, xer=XER_CA))
    for xo, base in sorted(MULH_FORMS.items()):
        for rc in (0, 1):
            form = base + ("." if rc else "")
            for a, b, xer in PAIRS:
                builder.add(form, _x(xo, 3, 4, 5, rc),
                            _inputs({3: 0x5A5A1234, 4: a, 5: b},
                                    cr=0x13579BDF, xer=xer))
            builder.add(form, _x(xo, 4, 4, 4, rc),
                        _inputs({4: 0x89ABCDEF}, xer=XER_SO))


def gen_immediate(builder):
    values = (0x00000000, 0x00000005, 0x12345678, 0x7FFFFFFF, 0x80000000,
              0xFFFFFFFF)
    imms = (-5, 1, 0x1234, -32768, 32767, -1)
    for form, op in (("addi", 14), ("addis", 15), ("addic", 12),
                     ("addic.", 13), ("subfic", 8), ("mulli", 7)):
        for n, (a, imm) in enumerate(zip(values, imms)):
            builder.add(form, _d(op, 3, 4, imm),
                        _inputs({4: a}, xer=(0, XER_CA, XER_SO)[n % 3]))
        builder.add(form, _d(op, 3, 4, 1),
                    _inputs({4: MASK32}, xer=XER_SO | XER_OV))
        builder.add(form, _d(op, 3, 0, -7),
                    _inputs({0: 0x13572468, 3: 9}))
        builder.add(form, _d(op, 7, 7, 0x0102), _inputs({7: 0x7FFFFF00}))


def gen_logical(builder):
    pairs = ((0xF0F01234, 0x0FF0FF0F, 0), (0x80000001, 0x80000003, XER_SO),
             (0x00000000, 0x00000000, 0), (0xFFFFFFFF, 0x12345678, XER_CA),
             (0x12345678, 0x12345678, XER_SO | XER_OV))
    for xo, base in sorted(X_BINARY.items()):
        if base in ("slw", "srw", "sraw"):
            continue
        for rc in (0, 1):
            form = base + ("." if rc else "")
            for s, b, xer in pairs:
                builder.add(form, _x(xo, 4, 3, 5, rc),
                            _inputs({3: 0x5A5A1234, 4: s, 5: b},
                                    cr=0x13579BDF, xer=xer))
            builder.add(form, _x(xo, 4, 4, 5, rc),
                        _inputs({4: 0x0000F0C1, 5: 0x8000000F}))
            builder.add(form, _x(xo, 5, 3, 5, rc),
                        _inputs({5: 0x7654FEDC}))
    for op, form in sorted(D_LOGICAL.items()):
        for s, imm, xer in ((0xFFFF9003, 0x8001, 0), (0x12345678, 0, XER_SO),
                            (0x00000000, 0xFFFF, 0),
                            (0x80010000, 0x8000, XER_SO),
                            (0x7FFFFFFE, 0x0001, XER_CA)):
            builder.add(form, _d(op, 4, 3, imm),
                        _inputs({3: 0x5A5A1234, 4: s}, xer=xer))
        builder.add(form, _d(op, 6, 6, 0x1248), _inputs({6: 0xC3A50F96}))
        builder.add(form, _d(op, 0, 3, 0x00F1), _inputs({0: 0x89ABCDEF}))
    for xo, base in sorted(X_UNARY.items()):
        for rc in (0, 1):
            form = base + ("." if rc else "")
            for s in (0x00000000, 0x00000001, 0x0000007F, 0x12345680,
                      0x12348001, 0x00007FFF, 0x00012345, 0x80000000,
                      0xFFFFFFFF, 0x40000000):
                builder.add(form, _x(xo, 4, 3, 0, rc),
                            _inputs({3: 0x5A5A1234, 4: s},
                                    xer=XER_SO if s & 1 else 0))
            builder.add(form, _x(xo, 5, 5, 0, rc), _inputs({5: 0x0001C0B7}))


def gen_shifts(builder):
    sources = (0x12345678, 0x80000001, 0xFFFFFFFF, 0x7FFFFFFF, 0x80000000,
               0xC0000010, 0x00000000)
    counts = (0, 1, 4, 31, 32, 33, 63, 64, 0xFFFFFFE4)
    for xo in (24, 536, 792):
        for rc in (0, 1):
            form = X_BINARY[xo] + ("." if rc else "")
            for n, count in enumerate(counts):
                for s in (sources[n % len(sources)], 0x80000001):
                    builder.add(form, _x(xo, 4, 3, 5, rc),
                                _inputs({3: 0x5A5A1234, 4: s, 5: count},
                                        xer=XER_CA if n % 2 else XER_SO))
            builder.add(form, _x(xo, 5, 5, 5, rc), _inputs({5: 0x80000007}))
    for rc in (0, 1):
        form = "srawi" + ("." if rc else "")
        for s in sources:
            for sh in (0, 1, 5, 31):
                builder.add(form, _x(824, 4, 3, sh, rc),
                            _inputs({3: 0x5A5A1234, 4: s}, xer=XER_CA))
        builder.add(form, _x(824, 6, 6, 3, rc), _inputs({6: 0xFFFFFFF9}))


MASKS = ((5, 6, 7), (5, 28, 3), (0, 0, 31), (8, 24, 7), (31, 31, 0),
         (16, 16, 15), (1, 0, 0), (27, 31, 31), (13, 7, 6), (4, 12, 12))


def gen_rotates(builder):
    for op, base in ((20, "rlwimi"), (21, "rlwinm"), (23, "rlwnm")):
        for rc in (0, 1):
            form = base + ("." if rc else "")
            for sh, mb, me in MASKS:
                regs = {3: 0xA1B2C3D4, 4: 0x92345678}
                if base == "rlwnm":
                    regs[5] = 0xFFFFFFE0 | sh
                    word = _m(op, 4, 3, 5, mb, me, rc)
                else:
                    word = _m(op, 4, 3, sh, mb, me, rc)
                builder.add(form, word, _inputs(regs, xer=XER_SO if me & 1
                                                else 0))
            word = _m(op, 6, 6, 6 if base == "rlwnm" else 9, 30, 5, rc)
            builder.add(form, word, _inputs({6: 0x13C0FF27}))
            word = _m(op, 4, 3, 5, 0, 31, rc)
            builder.add(form, word, _inputs({3: 0x5A5A1234, 5: 13}))


def gen_compare(builder):
    cases = ((0x00000001, 0x00000002, 0x0002), (0x00000002, 0x00000001, 0x0001),
             (0x12345678, 0x12345678, 0x1234), (0x80000000, 0x7FFFFFFF, 0x7FFF),
             (0xFFFFFFFF, 0x00000001, 0x8001), (0x00008001, 0xFFFF8001, 0x8001),
             (0xFFFF8001, 0x00008001, 0x8001), (0x00000000, 0x00000000, 0x0000))
    for form in ("cmp", "cmpl", "cmpi", "cmpli"):
        for n, (a, b, imm) in enumerate(cases):
            field = (n * 3 + 1) % 8
            if form in ("cmp", "cmpl"):
                word = _x(0 if form == "cmp" else 32, field << 2, 4, 5)
                regs = {4: a, 5: b}
            else:
                word = _d(11 if form == "cmpi" else 10, field << 2, 4, imm)
                regs = {4: a}
            builder.add(form, word, _inputs(regs, cr=0x9ABCDEF1,
                                            xer=XER_SO if n % 2 else 0))
    builder.add("cmp", _x(0, 0, 6, 6), _inputs({6: 0x87654321}))
    builder.add("cmpl", _x(32, 28, 0, 7), _inputs({0: 5, 7: 0xF0000000}))


def gen_cr(builder):
    for xo, form in sorted(CR_FORMS.items()):
        for n, (a, b) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
            d, ba, bb = 1 + 7 * n, 2 + 7 * n, 3 + 7 * n
            cr = 0x12485A3C & ~(0x80000000 >> ba) & ~(0x80000000 >> bb)
            cr |= (a << (31 - ba)) | (b << (31 - bb))
            builder.add(form, _x(xo, d, ba, bb, op=19), _inputs(cr=cr & MASK32))
        builder.add(form, _x(xo, 31, 31, 31, op=19), _inputs(cr=0x00000001))
        builder.add(form, _x(xo, 0, 0, 9, op=19), _inputs(cr=0x80000000))
    for d, s in ((5, 2), (0, 7), (7, 0), (3, 3), (1, 6)):
        builder.add("mcrf", _x(0, d << 2, s << 2, op=19),
                    _inputs(cr=0x12345678))
    for cr in (0x00000000, 0x9ABCDEF0, 0x13579BDF):
        builder.add("mfcr", _x(19, 3), _inputs({3: 0x5A5A1234}, cr=cr))
    for crm in (0x00, 0x01, 0x80, 0xA5, 0x3C, 0xFF):
        builder.add("mtcrf", _x(144, 3) | (crm << 12),
                    _inputs({3: 0x12345678}, cr=0xFEDCBA98))
    for field, xer in ((0, 0), (1, XER_SO), (3, XER_OV), (5, 0xE0000007),
                       (7, XER_CA | 0x0000125A)):
        builder.add("mcrxr", _x(512, field << 2),
                    _inputs(cr=0x13579BDF, xer=xer), origin="PEM:8.2")


def gen_spr(builder):
    for form, number, key in (("xer", 1, "xer"), ("lr", 8, "lr"),
                              ("ctr", 9, "ctr")):
        values = (0x00000000, 0xC000127F, 0x20000001) if form == "xer" else \
            (0x00000000, 0x80012347, 0xFEDCBA93)
        for value in values:
            builder.add("mfspr_" + form, _spr(339, 3, number),
                        _inputs({3: 0x5A5A1234}, **{key: value}))
            builder.add("mtspr_" + form, _spr(467, 3, number),
                        _inputs({3: value}, **{key: 0xA0000013}))
        builder.add("mfspr_" + form, _spr(339, 31, number),
                    _inputs({31: 7}, **{key: 0x40000021}))
    # Sources with reserved XER bits set.
    for value in (0xFFFFFFFF, 0x1FFF0080, 0x5A5A5AA5):
        builder.add("mtspr_xer", _spr(467, 3, 1),
                    _inputs({3: value}, xer=0xA0000013),
                    "project_proposed_xer_reserved_zero")


def bo_z_set(bo):
    """True if a z bit of BO is set.  PEM 4.2.4.2."""
    z = {0x04: 0x02, 0x10: 0x08, 0x14: 0x0B}.get(bo & 0x14, 0)
    return bool(bo & z)


def bo_label(bo):
    return "project_proposed_bo_z_ignored" if bo_z_set(bo) else "-"


def gen_branches(builder):
    for form, disps, aa, lk in (
            ("b", (16, -16, 0x01FFFFFC, -0x02000000, 0), 0, 0),
            ("ba", (0x1200, -4, 0, 0x01FFFFFC), 1, 0),
            ("bl", (-12, 8, 0x100000), 0, 1),
            ("bla", (0x2400, -0x02000000), 1, 1)):
        for disp in disps:
            builder.add(form, (18 << 26) | (disp & 0x03FFFFFC) | (aa << 1) | lk,
                        _inputs(lr=0x13572468))
    # BO classes of PEM 4.2.4.2, including z and y hint bits set.
    bos = (0, 1, 2, 4, 6, 7, 8, 10, 12, 13, 14, 16, 18, 20, 23, 25, 27, 31)
    for form, aa, lk in (("bc", 0, 0), ("bca", 1, 0), ("bcl", 0, 1),
                         ("bcla", 1, 1)):
        for n, bo in enumerate(bos):
            bi = (n * 5 + 2) % 32
            disp = (24, -20, 0x7FFC, -32768)[n % 4]
            for cr, ctr in ((0, 1), (0x80000000 >> bi, 2), (0, 0)):
                builder.add(form, _bc(bo, bi, disp, aa, lk),
                            _inputs(cr=cr, ctr=ctr, lr=0x13572468),
                            bo_label(bo))
    for form, lk in (("bclr", 0), ("bclrl", 1)):
        for n, bo in enumerate(bos):
            bi = (n * 7 + 3) % 32
            for cr, ctr in ((0, 1), (0x80000000 >> bi, 2)):
                builder.add(form, _x(16, bo, bi, 0, lk, op=19),
                            _inputs(cr=cr, ctr=ctr, lr=0x80020007),
                            bo_label(bo))
    for form, lk in (("bcctr", 0), ("bcctrl", 1)):
        for n, bo in enumerate(b for b in bos if b & 4):
            bi = (n * 9 + 4) % 32
            for cr in (0, 0x80000000 >> bi):
                builder.add(form, _x(528, bo, bi, 0, lk, op=19),
                            _inputs(cr=cr, ctr=0x80030007, lr=0x13572468),
                            bo_label(bo))


def _load_store_words(name):
    """Return the encoder taking (reg, ra, rb or displacement)."""
    for op, known in list(D_LOADS.items()) + list(D_STORES.items()):
        if known == name:
            return lambda reg, ra, disp: _d(op, reg, ra, disp)
    for xo, known in list(X_LOADS.items()) + list(X_STORES.items()):
        if known == name:
            return lambda reg, ra, rb: _x(xo, reg, ra, rb)
    raise ValueError(name)


PATTERN = "8a1b2c3d4e5f60718293a4b5c6d7e8f9"


def gen_memory(builder):
    data = {0x80100010: PATTERN, 0x817FFFF0: PATTERN}
    for name, (size, _, update, _) in sorted(ACCESS.items()):
        encode = _load_store_words(name)
        indexed = name.endswith("x")
        load = name.startswith("l")
        aligned_ea = 0x80100014
        targets = [(aligned_ea, "-"), (aligned_ea + 4, "-"),
                   (0x81800000 - size, "-"), (0x80100018, "-")]
        if size > 1:
            targets += [(aligned_ea + 1, "project_misaligned_single_ok"),
                        (aligned_ea + 3, "project_misaligned_single_ok"),
                        (0x8010001F, "project_misaligned_single_ok"),
                        (0x81800000 - size + 1, "project_unmapped_fault")]
        targets += [(0x81800000, "project_unmapped_fault"),
                    (0x90000123, "project_unmapped_fault"),
                    (0xBFFFFFF0, "project_unmapped_fault")]
        for ea, label in targets:
            regs = {5: 0x89ABCDEF}
            if indexed:
                index = 0x00000024
                regs.update({6: ea - index, 7: index})
                word = encode(5, 6, 7)
            else:
                disp = 8 if ea & 4 else -8
                regs[6] = ea - disp
                word = encode(5, 6, disp)
            mem = {a: h for a, h in data.items()} if label != \
                "project_unmapped_fault" or ea < 0x81800000 else {}
            builder.add(name, word, _inputs(regs, mem=mem), label)
        # Negative index or large negative displacement.
        if indexed:
            builder.add(name, encode(5, 6, 7),
                        _inputs({5: 0x01234567, 6: 0x80100030, 7: -16},
                                mem=data))
            if not update:  # rA=0 reads literal zero.
                builder.add(name, encode(5, 0, 7),
                            _inputs({0: 0x00000040, 5: 0x76543210,
                                     7: 0x80100012}, mem=data))
        else:
            builder.add(name, encode(5, 6, -32768),
                        _inputs({5: 0x01234567, 6: 0x80108014}, mem=data))
        # Register overlap.
        if load and not update:
            if indexed:
                builder.add(name, encode(6, 6, 7),
                            _inputs({6: 0x80100000, 7: 0x14}, mem=data))
                builder.add(name, encode(7, 6, 7),
                            _inputs({6: 0x80100000, 7: 0x16}, mem=data))
            else:
                builder.add(name, encode(6, 6, 4),
                            _inputs({6: 0x80100010}, mem=data))
        elif load:
            if indexed:
                builder.add(name, encode(7, 6, 7),
                            _inputs({6: 0x80100000, 7: 0x12}, mem=data))
        else:
            if indexed:
                builder.add(name, encode(6, 6, 7),
                            _inputs({6: 0x80100020, 7: 0x14}, mem=data))
                builder.add(name, encode(7, 6, 7),
                            _inputs({6: 0x80100020, 7: 0x18}, mem=data))
            else:
                builder.add(name, encode(6, 6, -4),
                            _inputs({6: 0x80100024}, mem=data))


def gen_multiple(builder):
    block = "".join("%02x" % ((i * 37 + 11) & 255) for i in range(128))
    mem = {0x80100000: block}
    for name, op in (("lmw", 46), ("stmw", 47)):
        def regs(first, extra):
            out = dict(extra)
            if name == "stmw":
                for i in range(first, 32):
                    out.setdefault(i, (0x10203040 + i * 0x01030507) & MASK32)
            return out

        for first, ra, ea in ((29, 4, 0x80100020), (31, 4, 0x80100004),
                              (16, 4, 0x80100010), (26, 25, 0x80100040)):
            builder.add(name, _d(op, first, ra, -16),
                        _inputs(regs(first, {ra: ea + 16}), mem=mem))
        builder.add(name, _d(op, 30, 4, 0x20),
                    _inputs(regs(30, {4: 0x80100008}), mem=mem))
        builder.add(name, _d(op, 29, 4, 0),
                    _inputs(regs(29, {4: 0x817FFFF4}),
                            mem={0x817FFFF0: PATTERN}))
        for offset in (1, 2, 3):
            builder.add(name, _d(op, 29, 4, -16),
                        _inputs(regs(29, {4: 0x80100030 + offset}), mem=mem),
                        "project_multiple_align_fault")
        for ea in (0x817FFFF8, 0x81800000, 0xA0000000):
            builder.add(name, _d(op, 29, 4, 0),
                        _inputs(regs(29, {4: ea}),
                                mem={0x817FFFF0: PATTERN}),
                        "project_unmapped_fault")
        builder.add(name, _d(op, 29, 4, 0),
                    _inputs(regs(29, {4: 0x817FFFFE})),
                    "project_multiple_align_fault")
    # stmw may name a source register that is also the base.
    builder.add("stmw", _d(47, 29, 30, 0),
                _inputs({29: 0x11112222, 30: 0x80100050, 31: 0x33334444}))


def gen_cache(builder):
    fill = "".join("%02x" % ((i * 29 + 3) & 255) for i in range(96))
    for xo, name in sorted(X_CACHE.items()):
        label = "project_dcbz_ram" if name == "dcbz" \
            else "project_cache_noop_checked"
        for ea in (0x80100040, 0x80100047, 0x8010005F, 0x80100060):
            builder.add(name, _x(xo, 0, 3, 4),
                        _inputs({3: ea - 0x13, 4: 0x13},
                                mem={0x80100030: fill}), label)
        builder.add(name, _x(xo, 0, 0, 4),
                    _inputs({0: 0x00000100, 4: 0x80100051},
                            mem={0x80100040: fill}), label)
        builder.add(name, _x(xo, 0, 3, 3),
                    _inputs({3: 0x40080021}, mem={0x80100040: fill}),
                    label)
        builder.add(name, _x(xo, 0, 0, 4),
                    _inputs({4: 0x817FFFFF}, mem={0x817FFFC0: fill[:128]}),
                    label)
        for ea in (0x81800000, 0x9000001F, 0xBFFFFFFF):
            builder.add(name, _x(xo, 0, 3, 4),
                        _inputs({3: ea - 4, 4: 4}),
                        label if name in TOUCH_HINTS
                        else "project_unmapped_fault")
    for word, name in sorted(SYNC_WORDS.items()):
        builder.add(name, word, _inputs(), "project_sync_noop")
        builder.add(name, word,
                    _inputs({3: 0x12345678}, cr=0x9ABCDEF1, xer=XER_SO,
                            lr=0x80020000, ctr=3,
                            mem={0x80100000: "a1b2c3d4"}),
                    "project_sync_noop")


def gen_traps(builder):
    pairs = ((5, 5), (0xFFFFFFF0, 3), (3, 0xFFFFFFF0), (2, 9), (9, 2),
             (0x80000000, 0x7FFFFFFF))
    for to in (0, 1, 2, 4, 8, 16, 31):
        for a, b in pairs:
            builder.add("tw", _x(4, to, 3, 5), _inputs({3: a, 5: b}),
                        "project_trap_refused")
            imm = signed(b, 16)
            builder.add("twi", _d(3, to, 3, imm), _inputs({3: a}),
                        "project_trap_refused")
    builder.add("tw", _x(4, 4, 0, 0), _inputs({0: 0x12345678}),
                "project_trap_refused")
    builder.add("twi", _d(3, 2, 3, -1), _inputs({3: 0x00012345}),
                "project_trap_refused")


def refused_words():
    """(form, word, origin) for every refuse row except the two catch-alls."""
    out = []

    def add(form, word, origin=None):
        out.append((form, word, origin))

    # Floating arithmetic: A-form under primary 63 and 59.  750CL A.1.
    for form, xo, c_form in (("fadd", 21, False), ("fsub", 20, False),
                             ("fmul", 25, True), ("fdiv", 18, False)):
        word = _d(63, 3, 4, 0) | ((0 if c_form else 5) << 11) \
            | ((5 if c_form else 0) << 6) | (xo << 1)
        add(form, word)
        add(form + "s", (word & 0x03FFFFFF) | (59 << 26))
    for form, xo in (("fmadd", 29), ("fmsub", 28), ("fnmadd", 31),
                     ("fnmsub", 30)):
        word = _m(63, 3, 4, 6, 5, xo)
        add(form, word)
        add(form + "s", (word & 0x03FFFFFF) | (59 << 26))
    add("fsel", _m(63, 3, 4, 6, 5, 23))
    add("fres", _x(24, 3, 0, 4, op=59))
    add("frsqrte", _x(26, 3, 0, 4, op=63))
    for form, xo in (("fabs", 264), ("fneg", 40), ("fnabs", 136),
                     ("fmr", 72), ("frsp", 12), ("fctiw", 14),
                     ("fctiwz", 15)):
        add(form, _x(xo, 3, 0, 4, op=63))
    add("fcmpo", _x(32, 5 << 2, 3, 4, op=63))
    add("fcmpu", _x(0, 5 << 2, 3, 4, op=63))
    add("mffs", _x(583, 3, op=63))
    add("mtfsf", _x(711, 0, 0, 3, op=63) | (0xA5 << 17))
    add("mtfsfi", _x(134, 5 << 2, 0, 9 << 1, op=63))
    add("mtfsb0", _x(70, 7, op=63))
    add("mtfsb1", _x(38, 7, op=63))
    add("mcrfs", _x(64, 5 << 2, 2 << 2, op=63))
    # Floating loads and stores.  750CL A.1.
    for n, form in enumerate(("lfs", "lfsu", "lfd", "lfdu", "stfs", "stfsu",
                              "stfd", "stfdu")):
        add(form, _d(48 + n, 3, 4, -8))
    for form, xo in (("lfsx", 535), ("lfsux", 567), ("lfdx", 599),
                     ("lfdux", 631), ("stfsx", 663), ("stfsux", 695),
                     ("stfdx", 727), ("stfdux", 759), ("stfiwx", 983)):
        add(form, _x(xo, 3, 4, 5))
    # Paired single arithmetic, compare and move.  750CL B.2.
    for form, xo, d, a, b, c in (
            ("ps_sum0", 10, 3, 4, 6, 5), ("ps_sum1", 11, 3, 4, 6, 5),
            ("ps_muls0", 12, 3, 4, 0, 5), ("ps_muls1", 13, 3, 4, 0, 5),
            ("ps_madds0", 14, 3, 4, 6, 5), ("ps_madds1", 15, 3, 4, 6, 5),
            ("ps_div", 18, 3, 4, 5, 0), ("ps_sub", 20, 3, 4, 5, 0),
            ("ps_add", 21, 3, 4, 5, 0), ("ps_sel", 23, 3, 4, 6, 5),
            ("ps_res", 24, 3, 0, 4, 0), ("ps_mul", 25, 3, 4, 0, 5),
            ("ps_rsqrte", 26, 3, 0, 4, 0), ("ps_msub", 28, 3, 4, 6, 5),
            ("ps_madd", 29, 3, 4, 6, 5), ("ps_nmsub", 30, 3, 4, 6, 5),
            ("ps_nmadd", 31, 3, 4, 6, 5)):
        add(form, _m(4, d, a, b, c, xo), "750CL:B.2")
    for form, xo, d, a, b in (
            ("ps_cmpu0", 0, 20, 3, 4), ("ps_cmpo0", 32, 20, 3, 4),
            ("ps_cmpu1", 64, 20, 3, 4), ("ps_cmpo1", 96, 20, 3, 4),
            ("ps_neg", 40, 3, 0, 4), ("ps_mr", 72, 3, 0, 4),
            ("ps_nabs", 136, 3, 0, 4), ("ps_abs", 264, 3, 0, 4),
            ("ps_merge00", 528, 3, 4, 5), ("ps_merge01", 560, 3, 4, 5),
            ("ps_merge10", 592, 3, 4, 5), ("ps_merge11", 624, 3, 4, 5)):
        add(form, _x(xo, d, a, b, op=4), "750CL:B.2")
    # Quantized load and store: W in bit 21, I in bits 22-24, XO 25-30.
    for form, xo in (("psq_lx", 6), ("psq_stx", 7), ("psq_lux", 38),
                     ("psq_stux", 39)):
        add(form, _x(xo, 3, 4, 5, op=4), "750CL:B.2")
        add(form, _x(xo, 3, 4, 5, op=4) | (1 << 10) | (5 << 7), "750CL:B.2")
    add("dcbz_l", _x(1014, 0, 3, 4, op=4), "750CL:B.2")
    # System, MMU, string, atomic, external.  PEM 8.2; 750CL A.1.
    add("dcbi", _x(470, 0, 3, 4))
    add("tlbie", _x(306, 0, 0, 5))
    add("tlbsync", _x(566))
    add("mfsr", _x(595, 3, 5))
    add("mtsr", _x(210, 3, 5))
    add("mfsrin", _x(659, 3, 0, 4))
    add("mtsrin", _x(242, 3, 0, 4))
    add("lswi", _x(597, 3, 4, 5))
    add("lswx", _x(533, 3, 4, 5), "PEM:8.2")
    add("stswi", _x(725, 3, 4, 5))
    add("stswx", _x(661, 3, 4, 5), "PEM:8.2")
    add("lwarx", _x(20, 3, 4, 5))
    add("stwcx.", _x(150, 3, 4, 5, rc=1))
    add("sc", 0x44000002)
    add("eciwx", _x(310, 3, 4, 5), "PEM:8.2")
    add("ecowx", _x(438, 3, 4, 5), "PEM:8.2")
    add("mftb_other", _spr(371, 3, 270))
    add("mfspr_other", _spr(339, 3, 1008))
    add("mtspr_other", _spr(467, 3, 1008))
    add("mfspr_other", _spr(339, 3, 284))
    add("mfspr_other", _spr(339, 3, 287))
    add("mtspr_other", _spr(467, 3, 268))
    add("mftb_other", _spr(371, 3, 1))
    return out


def invalid_words():
    """(word, origin) for forms called invalid and reserved-field words."""
    out = []

    def add(word, origin="PEM:4.1.2.2.2"):
        out.append((word, origin))

    # Compare with L=1, reserved bit 9, reserved bit 31.  750CL 12.2.
    for word in (_x(0, 21, 3, 4), _x(32, 21, 3, 4), _d(11, 21, 3, -7),
                 _d(10, 21, 3, 7)):
        add(word, "750CL:12.2")
    for word in (_x(0, 22, 3, 4), _x(0, 20, 3, 4, rc=1), _x(32, 20, 3, 4, rc=1),
                 _d(11, 22, 3, -7), _d(10, 22, 3, 7)):
        add(word)
    # bcctr with BO[2]=0.  PEM 8.2 bcctrx.
    for bo, lk in ((0, 0), (8, 0), (16, 0), (18, 1), (2, 1)):
        add(_x(528, bo, 2, 0, lk, op=19), "PEM:8.2")
    # Load with update: rA=0 or rA=rD.  Store with update: rA=0.
    for op, name in sorted(D_LOADS.items()):
        if name != "lmw" and ACCESS[name][2]:
            add(_d(op, 5, 0, 8), "PEM:8.2")
            add(_d(op, 5, 5, 8), "PEM:8.2")
    for xo, name in sorted(X_LOADS.items()):
        if ACCESS[name][2]:
            add(_x(xo, 5, 0, 7), "PEM:8.2")
            add(_x(xo, 5, 5, 7), "PEM:8.2")
    for op, name in sorted(D_STORES.items()):
        if name != "stmw" and ACCESS[name][2]:
            add(_d(op, 5, 0, 8), "PEM:8.2")
    for xo, name in sorted(X_STORES.items()):
        if ACCESS[name][2]:
            add(_x(xo, 5, 0, 7), "PEM:8.2")
    # lmw with rA in the loaded range.  PEM 8.2 lmw.
    for rd, ra in ((29, 29), (29, 31), (0, 0), (0, 4), (16, 20)):
        add(_d(46, rd, ra, 0), "PEM:8.2")
    # Reserved bit 31 of indexed loads, stores and cache operations.
    for xo in sorted(list(X_LOADS) + list(X_STORES)):
        add(_x(xo, 3, 4, 5, rc=1))
    for xo in sorted(X_CACHE):
        add(_x(xo, 0, 3, 4, rc=1))
        add(_x(xo, 1, 3, 4))
    # Branch to LR or CTR with the reserved field set.
    add(_x(16, 20, 0, 1, op=19))
    add(_x(528, 20, 0, 1, op=19))
    # CR logical with bit 31 set; mcrf reserved fields.
    for xo in sorted(CR_FORMS):
        add(_x(xo, 1, 2, 3, rc=1, op=19))
    for word in (_x(0, 21, 8, op=19), _x(0, 20, 9, op=19),
                 _x(0, 20, 8, 1, op=19), _x(0, 20, 8, rc=1, op=19)):
        add(word)
    # Move to and from CR, XER, SPR.
    for word in (_x(19, 3, 1), _x(19, 3, 0, 1), _x(19, 3, rc=1),
                 _x(144, 3, 16), _x(144, 3, 0, 1), _x(144, 3, rc=1),
                 _x(512, 21), _x(512, 20, 1), _x(512, 20, 0, 1),
                 _x(512, 20, rc=1), _spr(339, 3, 1) | 1,
                 _spr(467, 3, 8) | 1):
        add(word)
    # Ordering instructions with reserved bits set.
    for word in sorted(SYNC_WORDS):
        add(word | 1)
        add(word | (1 << 21))
        add(word | (1 << 11))
    # tw bit 31; unary operations with a nonzero rB field.
    add(_x(4, 4, 3, 5, rc=1))
    for xo in sorted(X_UNARY):
        add(_x(xo, 4, 3, 1))
    for short, (_, count) in sorted(XO_FORMS.items()):
        if count == 2:
            add(_x(short, 3, 4, 5))
            add(_x(short + 512, 3, 4, 1, rc=1))
    # mulhw and mulhwu with the OE position set.
    for xo in sorted(MULH_FORMS):
        add(_x(xo + 512, 3, 4, 5))
        add(_x(xo + 512, 3, 4, 5, rc=1))
    # sc with a reserved bit set.
    add(0x44000003)
    add(0x44010002)
    return out


def illegal_words():
    """Words that no inventory row lists."""
    out = []
    # All zeros, and illegal or 64-bit primary opcodes.  750CL 2.3.1.3.
    for word in [0x00000000, 0x00000001, 0x00000200]:
        out.append((word, "750CL:2.3.1.3"))
    for op in (1, 2, 5, 6, 9, 22, 30, 56, 57, 58, 60, 61, 62):
        out.append((_d(op, 3, 4, 0x0008), "750CL:2.3.1.3"))
    # Unused extended opcodes.  750CL 2.3.1.3.
    for word in (_x(1, 3, 4, 5), _x(1023, 3, 4, 5), _x(2, 3, 4, 5, op=19),
                 _x(1, 3, 4, 5, op=63), _x(0, 3, 4, 5, op=59),
                 _x(1, 3, 4, 5, op=4)):
        out.append((word, "750CL:2.3.1.3"))
    # Optional instructions without a row: fsqrt, fsqrts, tlbia, dcba.
    for word in (_x(22, 3, 0, 4, op=63), _x(22, 3, 0, 4, op=59), _x(370),
                 _x(758, 0, 3, 4)):
        out.append((word, "PEM:8.2"))
    return out


def generate_vectors(rows):
    builder = Builder(rows)
    for generator in (gen_arithmetic, gen_immediate, gen_logical, gen_shifts,
                      gen_rotates, gen_compare, gen_cr, gen_spr, gen_branches,
                      gen_memory, gen_multiple, gen_cache, gen_traps):
        generator(builder)
    state = _inputs({3: 0x80100010, 4: 0x80100020, 5: 0x00000008},
                    cr=0x13579BDF, xer=XER_CA,
                    mem={0x80100010: PATTERN})
    for form, word, origin in refused_words():
        builder.add(form, word, state, origin=origin)
    for word, origin in invalid_words():
        builder.add("invalid_form", word, state,
                    "project_invalid_form_refused", origin)
    for word, origin in illegal_words():
        builder.add("illegal_word", word, state, "project_unlisted_refused",
                    origin)
    header = ("# homebrew-cpu-1 vectors, written by tools/cpu_reference.py "
              "--generate.\n# One instruction executed at 0x80010000.\n")
    return header + "\n".join(builder.lines) + "\n"


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def load_inventory():
    return parse_inventory(read_text("inventory"))


def command_generate():
    rows, policies = load_inventory()
    text = generate_vectors(rows)
    validate_vectors(text, rows, policies)
    root_path("vectors").write_bytes(text.encode("ascii"))


def command_check(rows, policies):
    text = read_text("vectors")
    if text != generate_vectors(rows):
        raise ValueError("vectors.txt differs from regeneration")
    cases = validate_vectors(text, rows, policies)
    print("CPU_REF_PASS forms=%d cases=%d"
          % (len({case["form"] for case in cases}), len(cases)))
    return text


def rejected(function, *args):
    try:
        function(*args)
    except ValueError as error:
        return str(error)
    return None


def negative_controls(text, rows, policies):
    lines = text.split("\n")
    first = next(i for i, line in enumerate(lines)
                 if line.startswith("case=add/1 "))
    changed = list(lines)
    changed[first] = re.sub(r"pc=80010004", "pc=80010008", changed[first])
    controls = (
        ("changed vector", "\n".join(changed), "differs from model"),
        ("duplicate case id",
         "\n".join(lines[:first + 1] + lines[first:]), "duplicate case id"),
        ("unknown field",
         "\n".join(lines[:first] + [lines[first] + " extra=1"]
                   + lines[first + 1:]), "unknown"),
        ("admitted form with no case",
         "\n".join(line for line in lines
                   if not line.startswith("case=add/")),
         "form with no case: add"),
    )
    for name, mutated, reason in controls:
        message = rejected(validate_vectors, mutated, rows, policies)
        if message is None or reason not in message:
            raise ValueError("negative control not rejected: %s (%s)"
                             % (name, message))


def command_self_test():
    rows, policies = load_inventory()
    text = command_check(rows, policies)
    known = validate_known(read_text("known"), rows, policies)
    negative_controls(text, rows, policies)
    print("CPU_REF_SELFTEST_PASS cases=%d" % len(known))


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
            command_check(*load_inventory())
        else:
            command_self_test()
    except (OSError, ValueError) as error:
        print("CPU_REF_FAIL " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
