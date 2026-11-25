#!/usr/bin/env python3
"""Independent derivation behind every tagged literal in tests/time_mmio_api.c.

This script derives the Phase 14 expected values of the homebrew-vi-1 profile from facts that
exist outside the emulator: the NTSC broadcast standard (exact rationals, no floats), the
PowerPC instruction field layouts, the documented VI register layouts and the project's stated
timing rules. It shares no code with src/, never reads build output and never runs the
emulator; its only inputs are the C file it is given and tools/forms_reference.py (imported by
explicit path, read-only, for its field encoders). Polling retired counts come from a small
instruction-level model of each specific guest program (a decoder and interpreter for the
dozen words involved) over a beam written from the polled-timing rules: it is not a port of
src/machine.c. Time is the model clock only: every retired instruction advances 3 model ticks,
never hardware cycles.

A tag is a C literal followed by a comment `ref:<id>`. For every id derived here the C file must
carry exactly one tag whose literal equals the derived value, and no tag this script does not
define may appear.

    python3 -I tools/time_reference.py --check tests/time_mmio_api.c
    python3 -I tools/time_reference.py --self-test
"""
import argparse
import re
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

# The -I flag drops the script directory from sys.path: add exactly this directory, once, and do
# not leave bytecode behind in a tracked tree.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import forms_reference as isa  # noqa: E402  (tracked repo file, imported read-only)

DEFAULT_C_FILE = Path(__file__).resolve().parents[1] / "tests" / "time_mmio_api.c"
M32 = 0xFFFFFFFF


def require(condition, message):
    if not condition:
        raise ValueError(message)


# --- exact NTSC anchors (broadcast standard, Fractions only) -----------------------------

CORE_HZ = 486_000_000                       # 3 x the 162 MHz bus clock
BUS_HZ = 162_000_000
SAMPLE_HZ = 13_500_000                      # Rec. 601 luma sampling
SUBCARRIER_MHZ = Fraction(315, 88)          # [ASSUMED A2] 3.579545... MHz, checked against the decimal below
LINE_RATE_MHZ = 2 * SUBCARRIER_MHZ / 455    # line rate = 2 x subcarrier / 455


def anchors():
    """Return the exact timing anchors and assert every identity the plan states."""
    require(int(SUBCARRIER_MHZ * 10**6 + Fraction(1, 2)) == 3_579_545,
            "315/88 MHz does not round to the cited 3.579545 MHz")
    require(LINE_RATE_MHZ == Fraction(9, 572), "line rate is not 9/572 MHz")
    per_line = Fraction(CORE_HZ, 10**6) / LINE_RATE_MHZ
    require(per_line == 30888, "ticks per line is not 30,888")
    samples_per_line = Fraction(SAMPLE_HZ, 10**6) / LINE_RATE_MHZ
    require(samples_per_line == 858, "samples per line is not 858")
    sample_period = Fraction(CORE_HZ, SAMPLE_HZ)
    require(sample_period == 36, "ticks per sample is not 36")
    half_line_samples = int(samples_per_line) // 2
    half_line = half_line_samples * int(sample_period)
    require(half_line == 15444 and half_line == 429 * 36 and 2 * half_line == per_line,
            "half-line is not 15,444 = 429 x 36")
    require(3 * 6 + 24 + 2 * 240 + 3 == 525 and 3 * 6 + 25 + 2 * 240 + 2 == 525,
            "the libogc NTSC field sums are not 525 half-lines")
    field = 525 * half_line
    require(field == 8_108_100 and CORE_HZ * 1001 == field * 60000, "field is not 8,108,100 = 486e6 x 1001 / 60000")
    require(Fraction(CORE_HZ, field) == Fraction(60000, 1001), "field rate is not 60000/1001 Hz")
    frame = 2 * field
    require(frame == 16_216_200 and frame == 1050 * half_line, "frame is not 16,216,200")
    require(Fraction(CORE_HZ, BUS_HZ // 4) == 12, "time-base divisor is not 486e6 / (162e6 / 4) = 12")
    return {"half_line_samples": half_line_samples, "half_line": half_line, "field_half_lines": 525,
            "field": field, "frame": frame, "per_line": int(per_line), "tb_divisor": 12}


A = anchors()
HALF_LINE, FIELD, FRAME = A["half_line"], A["field"], A["frame"]
HLW_NOMINAL = A["half_line_samples"]                    # 429
SAMPLE_TICKS = 36
FIELD_HALF_LINES = A["field_half_lines"]                 # 525
K = 3                                                    # model ticks per retired instruction
MAX_BUDGET = 4096                                        # the existing work-call cap
HLW_MIN = next(h for h in range(1, 1024) if SAMPLE_TICKS * h > K * MAX_BUDGET)    # one call < one half-line
HLW_MAX = (1 << 9) - 1                                   # nine-bit field
FIELD_MAX = (1 << 11) - 1                                # keeps DPV inside eleven bits
require(HLW_MIN == 342 and SAMPLE_TICKS * (HLW_MIN - 1) <= K * MAX_BUDGET, "HLW minimum derivation")
require((K + 1) * MAX_BUDGET >= SAMPLE_TICKS * HLW_MIN, "K = 3 is not the largest value that keeps one deadline per call")
FIELD_RETIRED = FIELD // K                               # 2,702,700
require(FIELD % K == 0 and FIELD_RETIRED == 2_702_700, "field is not a whole number of retired instructions")


# --- instruction words, composed from the forms_reference field encoders ----------------

def sext16(value):
    return value - 0x10000 if value & 0x8000 else value


def lis(rt, imm): return isa.d_form(15, rt, 0, imm)
def addi(rt, ra, imm): return isa.d_form(14, rt, ra, imm)
def ori(ra, rs, ui): return isa.d_form(24, rs, ra, ui)
def lhz(rt, d, ra): return isa.lhz(rt, d, ra)
def lwz(rt, d, ra): return isa.d_form(32, rt, ra, d)
def sth(rs, d, ra): return isa.sth(rs, d, ra)
def stw(rs, d, ra): return isa.d_form(36, rs, ra, d)
def stb(rs, d, ra): return isa.stb(rs, d, ra)
def andi_(ra, rs, ui): return isa.andi_(ra, rs, ui)
def cmplwi(ra, ui): return isa.d_form(10, 0, ra, ui)           # crfD 0, L 0
def or_(ra, rs, rb): return isa.x_form(31, rs, ra, rb, 444)
def stbx(rs, ra, rb): return isa.x_form(31, rs, ra, rb, 215)
def lwzux(rt, ra, rb): return isa.x_form(31, rt, ra, rb, 55)
def dcbf(ra, rb): return isa.x_form(31, 0, ra, rb, 86)
def mfspr(rt, spr): return isa.xfx_form(31, rt, spr, 339)
def mftb(rt, tbr): return isa.xfx_form(31, rt, tbr, 371)
def mtspr(spr, rs): return isa.xfx_form(31, rs, spr, 467)
def mtctr(rs): return mtspr(9, rs)
def mtlr(rs): return mtspr(8, rs)


def bc(bo, bi, disp):
    return (isa.place(16, 0, 5) | isa.place(bo, 6, 10) | isa.place(bi, 11, 15)
            | isa.place((disp >> 2) & 0x3FFF, 16, 29))


def b(disp):
    return isa.place(18, 0, 5) | isa.place((disp >> 2) & 0xFFFFFF, 6, 29)


def blt(disp): return bc(12, 0, disp)         # branch if CR0 LT is set
def bge(disp): return bc(4, 0, disp)          # branch if CR0 LT is clear
def beq(disp): return bc(12, 2, disp)         # branch if CR0 EQ is set
def bdnz(disp): return bc(16, 0, disp)        # decrement CTR, branch if CTR != 0
BLR = isa.place(19, 0, 5) | isa.place(20, 6, 10) | isa.place(16, 21, 30)   # XL-form bclr, BO 20


def laddr(rt, address):
    return [lis(rt, address >> 16), ori(rt, rt, address & 0xFFFF)]


# --- the address map, in project words (hardware-unverified) -----------------------------

CACHED_BASE, UNCACHED_BASE, HW_BASE = 0x80000000, 0xC0000000, 0xCC000000
HW_SPAN = 0x10000
VI_BASE = 0xCC002000
SI_BLOCK = 0xCC006400                          # serial-interface block of the hardware register map
RAM_BYTES = 24 * 1024 * 1024
ENTRY = 0x80003100                             # the DOL entry used by the test images


# --- the VI register file: fields per half, project names -------------------------------
# Each entry: (name, byte offset, [(field, lsb, width, default)]). The masks are the union of the
# stored fields and the resets are the field defaults (project-defined, no IPL claim); the NTSC
# defaults are derived from the arithmetic above wherever the arithmetic fixes them.

EQU, ACV = 6, 240
PRB_ODD, PSB_ODD, PRB_EVEN, PSB_EVEN = 24, 3, 25, 2
require(3 * EQU + PRB_ODD + 2 * ACV + PSB_ODD == FIELD_HALF_LINES, "odd field does not sum to 525 half-lines")
require(3 * EQU + PRB_EVEN + 2 * ACV + PSB_EVEN == FIELD_HALF_LINES, "even field does not sum to 525 half-lines")
DI0_VCT = FIELD_HALF_LINES // 2 + 1             # 263: the first line of the second field
DI0_HCT = HLW_NOMINAL + 1                       # 430: the second half of that line


def _fb_hi(): return [("poff", 12, 1, 0), ("hofs", 8, 4, 0), ("addr_hi", 0, 8, 0)]
def _fb_lo(): return [("addr_lo", 0, 16, 0)]


VI_HALVES = [
    ("vtr", 0x00, [("equ", 0, 4, EQU), ("acv", 4, 10, ACV)]),
    ("dcr", 0x02, [("enb", 0, 1, 0), ("rst", 1, 1, 0), ("nin", 2, 1, 0), ("d3", 3, 1, 0),
                   ("le0", 4, 2, 0), ("le1", 6, 2, 0), ("fmt", 8, 2, 0)]),
    ("htr0_hi", 0x04, [("hce", 0, 7, 0x69), ("hcs", 8, 7, 0x47)]),
    ("htr0_lo", 0x06, [("hlw", 0, 9, HLW_NOMINAL)]),
    ("htr1_hi", 0x08, [("hbe9", 0, 1, 0), ("hbs", 1, 10, 0x175)]),
    ("htr1_lo", 0x0A, [("hsy", 0, 7, 0x40), ("hbe", 7, 9, 0xA2)]),
    ("vto_hi", 0x0C, [("psb", 0, 10, PSB_ODD)]),
    ("vto_lo", 0x0E, [("prb", 0, 10, PRB_ODD)]),
    ("vte_hi", 0x10, [("psb", 0, 10, PSB_EVEN)]),
    ("vte_lo", 0x12, [("prb", 0, 10, PRB_EVEN)]),
    ("bbei_hi", 0x14, [("bs", 0, 5, 0x0C), ("be", 5, 11, 0x208)]),
    ("bbei_lo", 0x16, [("bs", 0, 5, 0x0C), ("be", 5, 11, 0x208)]),
    ("bboi_hi", 0x18, [("bs", 0, 5, 0x0D), ("be", 5, 11, 0x207)]),
    ("bboi_lo", 0x1A, [("bs", 0, 5, 0x0D), ("be", 5, 11, 0x207)]),
    ("tfbl_hi", 0x1C, _fb_hi()), ("tfbl_lo", 0x1E, _fb_lo()),
    ("tfbr_hi", 0x20, _fb_hi()), ("tfbr_lo", 0x22, _fb_lo()),
    ("bfbl_hi", 0x24, _fb_hi()), ("bfbl_lo", 0x26, _fb_lo()),
    ("bfbr_hi", 0x28, _fb_hi()), ("bfbr_lo", 0x2A, _fb_lo()),
    ("dpv", 0x2C, None),
    ("dph", 0x2E, None),
    ("di0_hi", 0x30, [("vct", 0, 10, DI0_VCT), ("enb", 12, 1, 1)]),
    ("di0_lo", 0x32, [("hct", 0, 10, DI0_HCT)]),
    ("di1_hi", 0x34, [("vct", 0, 10, 1), ("enb", 12, 1, 1)]),
    ("di1_lo", 0x36, [("hct", 0, 10, 1)]),
    ("di2_hi", 0x38, [("vct", 0, 10, 0), ("enb", 12, 1, 0)]),
    ("di2_lo", 0x3A, [("hct", 0, 10, 0)]),
    ("di3_hi", 0x3C, [("vct", 0, 10, 0), ("enb", 12, 1, 0)]),
    ("di3_lo", 0x3E, [("hct", 0, 10, 0)]),
    ("stride", 0x48, [("std", 0, 8, 40), ("wpl", 8, 7, 40)]),
    ("hscale", 0x4A, [("step", 0, 9, 0x100), ("enb", 12, 1, 0)]),
]
DI_STATUS_BIT = 0x8000                           # bit 15 of the high half, never stored


def pack(fields):
    mask = value = 0
    for _, lsb, width, default in fields:
        require(0 <= default < (1 << width), "field default out of range")
        mask |= ((1 << width) - 1) << lsb
        value |= default << lsb
    return mask, value


REG_MASK, REG_RESET, REG_OFFSETS, REG_NAME = {}, {}, [], {}
for _name, _offset, _fields in VI_HALVES:
    REG_OFFSETS.append(_offset)
    REG_NAME[_offset] = _name
    if _fields is not None:
        REG_MASK[_offset], REG_RESET[_offset] = pack(_fields)
require(len(VI_HALVES) == 34 and len(set(REG_OFFSETS)) == 34, "the register file is 34 distinct halves")
DPV_RANGE = (1 << 11) - 1


# --- the polled beam (written from the rules, observe-before at the instruction start tick) --

class Beam:
    """A half-line beam with latched timing registers and live display-interrupt compares.

    Rules (polled-timing plan): the half-line width and the field length are latched from the
    timing registers only at reset and at each field start (width clamp [HLW_MIN, HLW_MAX] else
    nominal, field length from VTR and VTO (first field) or VTE (second field), clamp [1, 2047]
    else 525); at the start of every half-line the four display-interrupt compares run against the
    latched width; the status is set whatever the enable bit says, a store can only clear it, and
    the compare is not evaluated at tick 0. The frame half-line counter restarts with each
    first-parity field. An instruction that starts at tick >= T observes an event at tick T.
    """

    def __init__(self):
        self.reg = {off: REG_RESET[off] for off in REG_OFFSETS if off in REG_RESET}
        self.status = [0, 0, 0, 0]
        self.version = 0
        self.events = []                 # (tick, di index) whenever a status bit goes from 0 to 1
        self.parity = 0
        self.fstart = 0
        self.fhl0 = 0                    # frame half-line at the start of the current field
        self.index = 0                   # half-lines completed in the current field
        self.line_tick = 0               # start tick of the current line (even frame half-line)
        self._latch()

    def _latch(self):
        hlw = self.reg[0x06] & 0x1FF
        self.hlw = hlw if HLW_MIN <= hlw <= HLW_MAX else HLW_NOMINAL
        self.hl = SAMPLE_TICKS * self.hlw
        vtr = self.reg[0x00]
        equ, acv = vtr & 0xF, (vtr >> 4) & 0x3FF
        psb, prb = ((self.reg[0x0C], self.reg[0x0E]) if self.parity == 0
                    else (self.reg[0x10], self.reg[0x12]))
        total = 3 * equ + (prb & 0x3FF) + 2 * acv + (psb & 0x3FF)
        self.flen = total if 1 <= total <= FIELD_MAX else FIELD_HALF_LINES

    def next_tick(self):
        return self.fstart + (self.index + 1) * self.hl

    def sync(self, tick):
        while self.next_tick() <= tick:
            self._boundary()

    def _boundary(self):
        tick = self.next_tick()
        self.version += 1
        self.index += 1
        if self.index == self.flen:
            self.parity ^= 1
            self.fhl0 = 0 if self.parity == 0 else self.fhl0 + self.flen
            self.fstart, self.index = tick, 0
            self._latch()
        fhl = self.fhl0 + self.index
        if fhl % 2 == 0:
            self.line_tick = tick
        for k in range(4):
            vct = self.reg[0x30 + 4 * k] & 0x3FF
            hct = self.reg[0x32 + 4 * k] & 0x3FF
            if vct and fhl == 2 * (vct - 1) + (1 if hct > self.hlw else 0):
                if not self.status[k]:
                    self.events.append((tick, k))
                self.status[k] = 1

    def frame_half_line(self, tick):
        return self.fhl0 + (tick - self.fstart) // self.hl

    def read16(self, offset, tick):
        if offset == 0x2C:
            return (1 + self.frame_half_line(tick) // 2) & DPV_RANGE
        if offset == 0x2E:
            self.version += 1            # a changing read: never a steady state
            return min(2 * self.hlw, 1 + (tick - self.line_tick) // SAMPLE_TICKS) & DPV_RANGE
        if offset in (0x30, 0x34, 0x38, 0x3C):
            return self.reg[offset] | (DI_STATUS_BIT if self.status[(offset - 0x30) // 4] else 0)
        require(offset in self.reg, "read of an unmapped half 0x%X" % offset)
        return self.reg[offset]

    def write16(self, offset, value):
        self.version += 1
        value &= 0xFFFF
        if offset in (0x2C, 0x2E):
            return                       # computed registers ignore stores
        require(offset in self.reg, "store to an unmapped half 0x%X" % offset)
        if offset in (0x30, 0x34, 0x38, 0x3C) and not value & DI_STATUS_BIT:
            self.status[(offset - 0x30) // 4] = 0
        self.reg[offset] = value & REG_MASK[offset]


def dpv_nominal(tick):
    """Closed form for nominal programming: DPV is defined per frame, 1 + half-line / 2."""
    return 1 + ((tick // HALF_LINE) % 1050) // 2


def first_set_ticks(vct, hct, count=1, clear=True):
    """Ticks at which DI0, programmed with the given VCT and HCT, becomes set (cleared by a store between)."""
    beam = Beam()
    beam.write16(0x30, 0x1000 | vct)
    beam.write16(0x32, hct)
    found = []
    while len(found) < count:
        beam.sync(beam.next_tick())
        for tick, k in beam.events:
            if k == 0 and tick not in found:
                found.append(tick)
                if clear:
                    beam.write16(0x30, 0x1000 | vct)
    return found


# --- a small interpreter for the guest words (decoder written from the field layouts) -----

class Cpu:
    """Instruction-level model of the words these programs use. Instruction n starts at tick 3 n."""

    def __init__(self, words, skip=True):
        self.words, self.pc = words, 0
        self.r = [0] * 32
        self.cr, self.ctr, self.lr = 0, 0, 0
        self.retired = 0
        self.beam = Beam()
        self.mem = {}
        self.stores = 0
        self.skip = skip
        self.limit = None
        self.closes = {}
        self.skipped = 0

    # memory ---------------------------------------------------------------------------------
    def _ram(self, ea):
        for base in (CACHED_BASE, UNCACHED_BASE):
            if base <= ea < base + RAM_BYTES:
                return ea - base
        raise ValueError("effective address 0x%08X is not RAM" % ea)

    def _load(self, ea, size):
        if VI_BASE <= ea < VI_BASE + 0x100:
            tick = K * self.retired
            offset = ea - VI_BASE
            if size == 2:
                return self.beam.read16(offset, tick)
            return (self.beam.read16(offset, tick) << 16) | self.beam.read16(offset + 2, tick)
        phys = self._ram(ea)
        return int.from_bytes(bytes(self.mem.get(phys + i, 0) for i in range(size)), "big")

    def _store(self, ea, size, value):
        self.stores += 1
        if VI_BASE <= ea < VI_BASE + 0x100:
            offset = ea - VI_BASE
            if size == 2:
                self.beam.write16(offset, value)
            else:
                self.beam.write16(offset, value >> 16)
                self.beam.write16(offset + 2, value)
            return
        phys = self._ram(ea)
        for i in range(size):
            self.mem[phys + i] = (value >> (8 * (size - 1 - i))) & 0xFF

    def word_at(self, ea):
        return self._load(ea, 4)

    # one instruction --------------------------------------------------------------------------
    def step(self):
        tick = K * self.retired
        self.beam.sync(tick)
        w = self.words[self.pc]
        op = w >> 26
        r = self.r
        rt, ra, rb = (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
        imm = w & 0xFFFF
        nxt = self.pc + 1
        branch_pc = self.pc
        back_edge = None
        if op == 15 or op == 14:                                   # addis (lis) / addi
            base = r[ra] if ra else 0
            r[rt] = (base + ((sext16(imm) << 16) if op == 15 else sext16(imm))) & M32
        elif op == 24:                                             # ori: RA <- RS | UI
            r[ra] = r[rt] | imm
        elif op == 28:                                             # andi.: RA <- RS & UI, CR0
            value = r[rt] & imm
            r[ra] = value
            self.cr = (0x2 if value == 0 else 0x4) << 28           # a nonnegative result: GT or EQ
        elif op == 10:                                             # cmplwi
            left = r[ra]
            self.cr = (0x8 if left < imm else (0x4 if left > imm else 0x2)) << 28
        elif op in (32, 40, 36, 44):                               # lwz, lhz, stw, sth
            ea = ((r[ra] if ra else 0) + sext16(imm)) & M32
            if op == 32:
                r[rt] = self._load(ea, 4)
            elif op == 40:
                r[rt] = self._load(ea, 2)
            elif op == 36:
                self._store(ea, 4, r[rt])
            else:
                self._store(ea, 2, r[rt] & 0xFFFF)
        elif op == 16:                                             # bc (relative)
            bo, bi = rt, ra
            disp = ((w & 0xFFFC) ^ 0x8000) - 0x8000
            take = True
            if not bo & 0x04:                                      # decrement CTR
                self.ctr = (self.ctr - 1) & M32
                take = (self.ctr != 0) != bool(bo & 0x02)
            if take and not bo & 0x10:                             # test the CR bit
                take = bool((self.cr >> (31 - bi)) & 1) == bool(bo & 0x08)
            if take:
                target = self.pc + (disp >> 2)
                if target == self.pc and bo == 16:
                    # A branch-to-self bdnz is the same instruction CTR times: retire them at once.
                    require(self.ctr >= 0 and self.limit is None, "closed-form bdnz under a retired limit")
                    self.retired += self.ctr + 1                   # this execution plus the remaining ones
                    self.ctr = 0
                    self.pc = self.pc + 1
                    return
                if target <= self.pc:
                    back_edge = target
                nxt = target
        elif op == 18:                                             # b (relative)
            disp = ((w & 0x03FFFFFC) ^ 0x02000000) - 0x02000000
            target = self.pc + (disp >> 2)
            if target <= self.pc:
                back_edge = target
            nxt = target
        elif op == 31:
            xo = (w >> 1) & 0x3FF
            number = ra | (rb << 5)                                # undo the swapped halves
            if xo in (339, 371):                                   # mfspr / mftb
                require(number in (268, 269), "unmodelled SPR %d" % number)
                tb = tick // (A["tb_divisor"])
                r[rt] = (tb & M32) if number == 268 else (tb >> 32) & M32
            elif xo == 467:                                        # mtspr
                if number == 9:
                    self.ctr = r[rt]
                elif number == 8:
                    self.lr = r[rt]
                else:
                    raise ValueError("unmodelled mtspr %d" % number)
            elif xo == 444:                                        # or: RA <- RS | RB
                r[ra] = r[rt] | r[rb]
            else:
                raise ValueError("unmodelled X-form xo %d" % xo)
        else:
            raise ValueError("unmodelled opcode %d" % op)
        self.retired += 1
        self.pc = nxt
        if back_edge is not None and self.skip:
            self._close(branch_pc, back_edge)

    def _close(self, branch_pc, head):
        """A taken backward branch: skip whole quiet iterations of a steady loop up to the next beam event."""
        key = (head, branch_pc)
        signature = (head, tuple(self.r), self.cr, self.ctr, self.lr)
        record = (signature, self.retired, self.stores, self.beam.version)
        previous = self.closes.get(key)
        self.closes[key] = record
        if previous is None or previous[0] != signature or previous[2] != self.stores \
                or previous[3] != self.beam.version:
            return
        period = self.retired - previous[1]
        event = -(-self.beam.next_tick() // K)                     # first instruction index that sees it
        count = max(0, (event - self.retired) // period)
        if self.limit is not None:
            count = min(count, (self.limit - self.retired) // period)
        if count:
            self.retired += count * period
            self.skipped += count * period
            self.closes[key] = (signature, self.retired, self.stores, self.beam.version)

    # drivers ----------------------------------------------------------------------------------
    def run_to_pc(self, pc, bound=60_000_000):
        self.limit = None
        while self.pc != pc:
            self.step()
            require(self.retired <= bound, "program did not reach index %d" % pc)
        return self.retired

    def run_to_retired(self, count):
        self.limit = count
        while self.retired < count:
            self.step()
        self.limit = None
        require(self.retired == count, "overshot the retired count")
        return self.retired


# --- derivation ---------------------------------------------------------------------------

class Derived:
    def __init__(self):
        self.tags = {}
        self.vectors = 0

    def add(self, key, value):
        require(key not in self.tags, "duplicate reference id " + key)
        self.tags[key] = value

    def vec(self, count=1):
        self.vectors += count


def derive_words(d):
    known = {
        "kat_lhz_3_0_4": lhz(3, 0, 4), "kat_mfspr_tbl": mfspr(3, 268), "kat_mfspr_tbu": mfspr(3, 269),
        "kat_mftb_tbl": mftb(3, 268), "kat_mftb_tbu": mftb(3, 269),
        "kat_stb_3_0_4": stb(3, 0, 4), "kat_sth_3_0_4": sth(3, 0, 4), "kat_stw_3_0_5": stw(3, 0, 5),
        "kat_lwz_4_0_5": lwz(4, 0, 5), "kat_stbx_3_4_5": stbx(3, 4, 5), "kat_lwzux_3_4_5": lwzux(3, 4, 5),
        "kat_dcbf_4_5": dcbf(4, 5), "kat_blr": BLR,
        "kat_lis_4_cc00": lis(4, 0xCC00), "kat_ori_4_4_2000": ori(4, 4, 0x2000),
        "kat_lhz_3_2c_4": lhz(3, 0x2C, 4), "kat_cmplwi_3_3": cmplwi(3, 3), "kat_blt_m8": blt(-8),
        "kat_b_self": b(0), "kat_addi_5_0_1002": addi(5, 0, 0x1002), "kat_sth_5_30_4": sth(5, 0x30, 4),
        "kat_addi_6_0_1": addi(6, 0, 1), "kat_sth_6_32_4": sth(6, 0x32, 4),
        "kat_lhz_3_30_4": lhz(3, 0x30, 4), "kat_andi_0_3_8000": andi_(0, 3, 0x8000),
        "kat_beq_m8": beq(-8),
    }
    for key, word in known.items():
        d.add(key, word)
        d.vec()


def derive_constants(d):
    # Capability sums: the flat profile's 1543 plus the three new static bits (the video bit joins in the
    # frame-API phase).
    synthetic, flat, guest_time, mmio, video = 7, 1543, 2048, 4096, 32
    require(guest_time & flat == 0 and mmio & flat == 0 and video & flat == 0 and
            guest_time != mmio and video not in (guest_time, mmio), "capability bits overlap")
    d.add("time_caps_synthetic", synthetic)
    d.add("time_caps_flat", flat)
    d.add("time_caps_vi", flat | guest_time | mmio | video)
    require(flat | guest_time | mmio | video == 7719, "the VI profile capability sum is not 7719")
    d.add("time_cap_guest_time", guest_time)
    d.add("time_cap_mmio", mmio)
    d.add("time_ticks_per_retired", K)
    d.add("time_timebase_divisor", A["tb_divisor"])
    d.add("time_ticks_per_second", CORE_HZ)
    d.add("time_model_version", 1)
    # struct { u32 struct_size, ticks_per_second, ticks_per_retired, model_version; u64 ticks, timebase; }
    d.add("time_struct_size", 4 * 4 + 2 * 8)
    d.vec(10)
    # Windows: bases, the 24 MiB RAM and the edges around them.
    d.add("time_info_ram_base", CACHED_BASE)       # gc_query_profile: the RAM window of the profile
    d.add("time_info_ram_size", RAM_BYTES)
    d.add("win_cached_base", CACHED_BASE)
    d.add("win_uncached_base", UNCACHED_BASE)
    d.add("win_hw_base", HW_BASE)
    d.add("win_vi_base", VI_BASE)
    d.add("win_ram_size", RAM_BYTES)
    d.add("win_alias_fetch_pc", UNCACHED_BASE + (ENTRY - CACHED_BASE) + 4 * 4)     # the fifth word of the image
    d.add("win_fault_cached_end", CACHED_BASE + RAM_BYTES)
    d.add("win_fault_uncached_end", UNCACHED_BASE + RAM_BYTES)
    d.add("win_fault_below_cached", CACHED_BASE - 4)
    d.add("win_fault_below_uncached", UNCACHED_BASE - 4)
    d.add("win_fault_below_hw", HW_BASE - 4)
    d.add("win_fault_hw_end", HW_BASE + HW_SPAN)
    d.add("win_fault_cp_block", HW_BASE)
    d.add("win_fault_si_block", SI_BLOCK)
    d.add("win_misaligned_word", UNCACHED_BASE + 2)
    d.add("win_misaligned_half", UNCACHED_BASE + 1)
    d.add("win_vi_misaligned_word", VI_BASE + 2)
    d.add("win_vi_misaligned_half", VI_BASE + 1)
    d.vec(20)
    # NTSC anchors, hand-checked identities above, and the closed-form DPV known values.
    d.add("vi_half_line_ticks", HALF_LINE)
    d.add("vi_field_ticks", FIELD)
    d.add("vi_frame_ticks", FRAME)
    d.add("vi_hlw_nominal", HLW_NOMINAL)
    d.add("vi_hlw_min", HLW_MIN)
    d.add("vi_hlw_max", HLW_MAX)
    d.vec(6)
    # The longest planned field is the widest legal half-line over 525 half-lines; the call bound is the
    # next hundred above its call count at the 4096 cap, so the fallbacks fit and a hang does not.
    longest_calls = -(-FIELD_HALF_LINES * SAMPLE_TICKS * HLW_MAX // (K * MAX_BUDGET))
    require(longest_calls == 786, "the longest planned field is not 786 calls")
    d.add("vi_call_bound", -(-longest_calls // 100) * 100)
    # Interrupt-compare column values: the first column, the last column of a half-line, one past, the field maximum.
    d.add("vi_hct_zero", 0)
    d.add("vi_hct_nominal", HLW_NOMINAL)
    d.add("vi_hct_past", HLW_NOMINAL + 1)
    d.add("vi_hct_max", (1 << 10) - 1)
    d.vec(5)


def derive_vi_table(d):
    for name, offset, fields in VI_HALVES:
        d.add("vi_%s_off" % name, offset)
        if fields is None:                       # DPV and DPH: computed, an eleven-bit range, one near tick 0
            probe = Beam()
            probe.sync(0)
            d.add("vi_%s_range" % name, DPV_RANGE)
            d.add("vi_%s_early" % name, probe.read16(offset, 0))
            for tick in range(1, SAMPLE_TICKS):  # still in the first column everywhere below 36 ticks
                require(Beam().read16(offset, tick) == 1, "DPV/DPH are not 1 inside the first 36 ticks")
        else:
            d.add("vi_%s_mask" % name, REG_MASK[offset])
            d.add("vi_%s_reset" % name, REG_RESET[offset])
        d.vec()
    d.add("vi_htr0_word_reset", (REG_RESET[0x04] << 16) | REG_RESET[0x06])
    # A 32-bit access is two 16-bit halves, the lower address supplying the high 16 bits.
    d.add("vi_htr0_word_mask", (REG_MASK[0x04] << 16) | REG_MASK[0x06])
    d.add("vi_di3_word_mask", (REG_MASK[0x3C] << 16) | REG_MASK[0x3E])
    near_zero = Beam()
    d.add("vi_dpv_dph_word_early", (near_zero.read16(0x2C, 0) << 16) | near_zero.read16(0x2E, 0))
    d.vec(3)
    require(REG_RESET[0x00] == 0x0F06 and REG_RESET[0x30] == 0x1107 and REG_RESET[0x34] == 0x1001
            and REG_RESET[0x32] == 0x01AE and REG_RESET[0x48] == 0x2828, "NTSC-derived reset values")


def derive_time(d):
    def burner(n, read):
        return [lis(3, n >> 16), ori(3, 3, n & 0xFFFF), mtctr(3), bdnz(0), read, b(0)]

    n = 1_000_003                                  # burner count: a program input the expectations assume
    d.add("time_burner_n", n)
    d.add("time_vec_n", n)
    d.add("time_split_n", n)
    cpu = Cpu(burner(n, mfspr(4, 268)))
    cpu.run_to_pc(5)
    d.add("time_burner_tbl", cpu.r[4])
    require(cpu.retired == n + 4, "burner read is not instruction index n + 3")
    for tag, read in (("mfspr_tbl", mfspr(4, 268)), ("mfspr_tbu", mfspr(4, 269)),
                      ("mftb_tbl", mftb(4, 268)), ("mftb_tbu", mftb(4, 269))):
        cpu = Cpu(burner(n, read))
        cpu.run_to_pc(5)
        d.add("time_vec_" + tag, cpu.r[4])
        d.vec()
    for index in (0, 1, 3, 4, 7, 8):
        cpu = Cpu([ori(5, 5, 0)] * index + [mfspr(4, 268), b(0)])
        cpu.run_to_pc(index + 1)
        d.add("time_tbl_at_%d" % index, cpu.r[4])
        d.vec()
    # The split program: the burner, mtlr, then TBL/TBU reads through both spellings, then a spin.
    program = [lis(3, n >> 16), ori(3, 3, n & 0xFFFF), mtctr(3), bdnz(0), mtlr(3),
               mfspr(4, 268), mftb(5, 268), mfspr(6, 269), mftb(7, 269), b(0)]
    cpu = Cpu(program)
    total = 1_000_030                              # retired instructions the schedules run to
    cpu.run_to_pc(9)
    require(cpu.pc == 9 and cpu.retired == n + 8 and total > cpu.retired, "split program did not reach its spin")
    d.add("time_split_total", total)
    for key, reg in (("r4", 4), ("r5", 5), ("r6", 6), ("r7", 7)):
        d.add("time_split_" + key, cpu.r[reg])
    ticks = K * total
    d.add("time_split_ticks", ticks)
    d.add("time_split_timebase", ticks // A["tb_divisor"])
    d.vec(3)


class Program:
    """A guest program and the stages the C test observes, named as in tests/time_mmio_api.c."""

    def __init__(self, words):
        self.words = words
        self.cpu = Cpu(words)

    def leave(self, exit_pc):
        return self.cpu.run_to_pc(exit_pc)

    def at(self, retired):
        return self.cpu.run_to_retired(retired)


def guest_program(stores, tail):
    words = laddr(4, VI_BASE)
    for offset, value in stores:
        require(value <= 0x7FFF, "a store value must fit a signed 16-bit immediate")
        words += [addi(5, 0, value), sth(5, offset, 4)]
    return words + tail


TAIL_INT0 = [lhz(3, 0x30, 4), andi_(0, 3, 0x8000), beq(-8), b(0)]
TAIL_INT1 = [lhz(3, 0x34, 4), andi_(0, 3, 0x8000), beq(-8), b(0)]
TAIL_DPV264 = [lhz(3, 0x2C, 4), cmplwi(3, 264), blt(-8), b(0)]


def poll_exit(stores, tail):
    """Retired count at which a stores-then-tail program leaves its loop, and r3 there."""
    words = guest_program(stores, tail)
    program = Program(words)
    retired = program.leave(len(words) - 1)
    return retired, program.cpu.r[3]


def calls_from_field_start(n):
    return -(-(n - FIELD_RETIRED) // MAX_BUDGET)


def derive_programs(d):
    # Beam sanity: the interpreter's beam equals the per-frame closed form at the frame edges.
    beam = Beam()
    for tick in (0, HALF_LINE - 1, HALF_LINE, 2 * HALF_LINE, FIELD - 1, FIELD, FRAME - 1, FRAME,
                 FRAME + 2 * HALF_LINE, 2 * FRAME - 1, 2 * FRAME + 7):
        beam.sync(tick)
        require(1 + beam.frame_half_line(tick) // 2 == dpv_nominal(tick), "beam and closed form disagree at %d" % tick)
    require(dpv_nominal(FRAME - 1) == 525 and dpv_nominal(FRAME) == 1 and dpv_nominal(FRAME + 2 * HALF_LINE) == 2,
            "frame-wrap DPV values")

    # DPV poll to 3 (r3 = DPV, loop lhz, cmplwi, blt, exit at b).
    words = laddr(4, VI_BASE) + [lhz(3, 0x2C, 4), cmplwi(3, 3), blt(-8), b(0)]
    program = Program(words)
    exit_n = program.leave(5)
    d.add("vi_dpv3_retired", exit_n)
    d.add("vi_dpv3_value", program.cpu.r[3])
    loop_length = 3
    controls = []
    for back, expected_pc in ((3, 2), (2, 3), (1, 4)):
        probe = Program(words)
        probe.at(exit_n - back)
        require(probe.cpu.pc == expected_pc, "control %d is at index %d" % (exit_n - back, probe.cpu.pc))
        controls.append((exit_n - back, probe.cpu.r[3]))
    require(exit_n - controls[0][0] == loop_length, "first control is one loop iteration before the exit")
    d.add("vi_dpv3_ctl_load", controls[0][0])
    d.add("vi_dpv3_prior_value", controls[0][1])
    d.add("vi_dpv3_ctl_compare", controls[1][0])
    d.add("vi_dpv3_ctl_branch", controls[2][0])
    d.add("vi_dpv3_ctl_compare_value", controls[1][1])
    d.add("vi_dpv3_ctl_branch_value", controls[2][1])
    require(controls[1][1] == program.cpu.r[3] and controls[2][1] == program.cpu.r[3],
            "the new reading is in r3 from the compare on")
    d.add("vi_enb_reset_zero", REG_RESET[0x02] & 1)
    d.vec(4)
    # The same poll with loop skipping disabled retires the same count: the skip is sound.
    check = Program(words)
    check.cpu.skip = False
    require(check.leave(5) == exit_n, "unskipped DPV poll disagrees with the skipped one")

    # INT0 poll: DI0 = ENB, VCT 2 / HCT 1; leave, clear, leave again one frame later.
    words = laddr(4, VI_BASE) + [addi(5, 0, 0x1002), sth(5, 0x30, 4), addi(6, 0, 1), sth(6, 0x32, 4),
                                 lhz(3, 0x30, 4), andi_(0, 3, 0x8000), beq(-8),
                                 sth(5, 0x30, 4), lhz(7, 0x30, 4),
                                 lhz(8, 0x30, 4), andi_(0, 8, 0x8000), beq(-8), b(0)]
    program = Program(words)
    d.add("vi_int0_retired", program.leave(9))
    d.add("vi_di0_seen", program.cpu.r[3])
    require(program.cpu.r[0] == 0x8000, "the status bit is the andi. mask")
    program.at(program.cpu.retired + 2)
    require(program.cpu.pc == 11, "after the clear and its read-back")
    d.add("vi_di0_clear", program.cpu.r[7])
    d.add("vi_int0_refire_retired", program.leave(14))
    require(program.cpu.r[8] == program.cpu.r[3] or program.cpu.r[8] == 0x9002, "refired status")
    set_ticks = [tick for tick, k in program.cpu.beam.events if k == 0]
    require(len(set_ticks) == 2, "INT0 sets once per frame")
    d.add("vi_int0_tick", set_ticks[0])
    d.add("vi_int0_refire_tick", set_ticks[1])
    d.vec(4)
    require(first_set_ticks(2, 1, 2) == set_ticks, "the beam alone gives the same set ticks")

    # Second field and frame wrap: DI0 compares, then one DPV read.
    for key, di_hi, di_lo, retired_key, dpv_key, seen_key in (
            ("second", 0x1107, 0x1AE, "vi_second_field_retired", "vi_dpv_second_field", "vi_second_seen"),
            ("wrap", 0x1001, 1, "vi_wrap_retired", "vi_dpv_after_wrap", "vi_wrap_seen")):
        words = laddr(4, VI_BASE) + [addi(5, 0, di_hi), sth(5, 0x30, 4), addi(6, 0, di_lo), sth(6, 0x32, 4),
                                     lhz(3, 0x30, 4), andi_(0, 3, 0x8000), beq(-8),
                                     lhz(7, 0x2C, 4), b(0)]
        program = Program(words)
        d.add(retired_key, program.leave(9))
        d.add(seen_key, program.cpu.r[3])
        program.at(program.cpu.retired + 1)
        d.add(dpv_key, program.cpu.r[7])
        d.vec()

    # DPV in the last two half-lines of the frame, then the wrap.
    words = laddr(4, VI_BASE) + [lhz(3, 0x2C, 4), cmplwi(3, 525), blt(-8), ori(7, 3, 0),
                                 lhz(3, 0x2C, 4), cmplwi(3, 525), bge(-8), b(0)]
    program = Program(words)
    d.add("vi_dpv525_retired", program.leave(5))
    d.add("vi_dpv_last_lines", program.cpu.r[3])
    program.at(program.cpu.retired + 1)
    require(program.cpu.r[7] == 525, "ori copies the 525 reading")
    require(program.leave(9) == d.tags["vi_wrap_retired"] and program.cpu.r[3] == 1,
            "the next poll leaves at the frame wrap with DPV 1")
    d.vec(2)

    # One deadline per call: three ticks before the first target boundary (DI0 at half-line 4, DI1 at 5).
    di0_tick = first_set_ticks(3, 1)[0]
    beam = Beam()
    beam.write16(0x34, 0x1003)
    beam.write16(0x36, DI0_HCT)
    di1_tick = None
    while di1_tick is None:
        beam.sync(beam.next_tick())
        di1_tick = next((tick for tick, k in beam.events if k == 1), None)
    d.add("vi_di0_boundary_tick", di0_tick)
    d.add("vi_di1_boundary_tick", di1_tick)
    require(di0_tick - 3 == K * ((di0_tick - 3) // K), "the start position is an instruction boundary")
    start = (di0_tick - 3) // K
    d.add("vi_one_deadline_start", start)
    d.add("vi_one_deadline_start_tick", K * start)
    require(di1_tick - K * start > K * MAX_BUDGET >= di0_tick - K * start, "the pair straddles one call")
    pair = Beam()
    for offset, value in ((0x30, 0x1003), (0x32, 1), (0x34, 0x1003), (0x36, DI0_HCT)):
        pair.write16(offset, value)
    first_call_end = K * (start + MAX_BUDGET) - 1          # the last instruction of the first call starts here
    pair.sync(first_call_end)
    d.add("vi_one_deadline_seen_first", pair.read16(0x30, first_call_end))
    d.add("vi_one_deadline_clear", pair.read16(0x34, first_call_end))
    second_call_end = K * (start + 2 * MAX_BUDGET) - 1
    pair.sync(second_call_end)
    d.add("vi_one_deadline_seen_second", pair.read16(0x34, second_call_end))
    d.vec(7)

    # Half-line width: poll DPV for 264 after one HLW store (fallback 429, then 342 and 511), then the field end.
    dpv_key = {429: "vi_hlw429_dpv_retired", 342: "vi_hlw342_dpv_retired", 511: "vi_hlw511_dpv_retired"}
    wrap_key = {429: "vi_hlw429_wrap_retired", 342: "vi_hlw342_wrap_retired", 511: "vi_hlw511_wrap_retired"}
    calls_key = {429: "vi_hlw429_calls", 342: "vi_hlw342_calls", 511: "vi_hlw511_calls"}
    exits = {}
    for stored in (0, 1, 341, 0x0200, HLW_MIN, HLW_MAX, 0x03FF):
        retired, r3 = poll_exit([(0x06, stored)], TAIL_DPV264)
        require(r3 == 264, "the DPV poll leaves with 264")
        latched = (stored & 0x1FF) if HLW_MIN <= (stored & 0x1FF) <= HLW_MAX else HLW_NOMINAL
        require(exits.setdefault(latched, retired) == retired, "equal latched widths leave at the same count")
        d.vec()
    for width in (429, 342, 511):
        d.add(dpv_key[width], exits[width])
        retired, r3 = poll_exit([(0x06, width if width != 429 else 0)], TAIL_INT1)
        require(r3 & 0x8000, "INT1 is seen")
        d.add(wrap_key[width], retired)
        d.add(calls_key[width], calls_from_field_start(retired))
        d.vec(2)

    # Field length fallbacks and the longest kept field.
    zero = [(0x00, 0), (0x0C, 0), (0x0E, 0), (0x10, 0), (0x12, 0)]
    maximum = [(0x00, 0x3FFF), (0x0C, 0x3FF), (0x0E, 0x3FF), (0x10, 0x3FF), (0x12, 0x3FF)]
    retired, _ = poll_exit(zero, TAIL_INT1)
    d.add("vi_fallback_wrap_retired", retired)
    require(poll_exit(maximum, TAIL_INT1)[0] == retired, "an over-long sum falls back like a zero sum")
    longest = [(0x00, 0x0010), (0x10, 0x03FE), (0x12, 0x03FF)]
    over = [(0x00, 0x0010), (0x10, 0x03FF), (0x12, 0x03FF)]
    retired, _ = poll_exit(longest, TAIL_INT1)
    d.add("vi_field2047_retired", retired)
    d.add("vi_field2047_calls", calls_from_field_start(retired))
    d.add("vi_field2048_retired", poll_exit(over, TAIL_INT1)[0])
    d.vec(5)

    # Interrupt compare targets: VCT 3 with HCT 0, 429 (half-line 4) and 430, 1023 (half-line 5).
    firsts, seconds, seen = set(), set(), set()
    for hct in (0, HLW_NOMINAL, HLW_NOMINAL + 1, 1023):
        retired, r3 = poll_exit([(0x30, 0x1003), (0x32, hct)], TAIL_INT0)
        (firsts if hct <= HLW_NOMINAL else seconds).add(retired)
        seen.add(r3)
    require(len(firsts) == 1 and len(seconds) == 1 and len(seen) == 1, "HCT classes leave at one count each")
    d.add("vi_vct3_seen", seen.pop())
    d.add("vi_vct3_first_retired", firsts.pop())
    d.add("vi_vct3_second_retired", seconds.pop())
    d.add("vi_hct_latched_retired", poll_exit([(0x06, HLW_MIN), (0x30, 0x1003), (0x32, 400)], TAIL_INT0)[0])
    retired, r3 = poll_exit([(0x06, HLW_MIN), (0x30, 0x1108), (0x32, 400)], TAIL_INT0)
    d.add("vi_hct_field1_retired", retired)
    d.add("vi_field1_seen", r3)
    # The status is set whether or not the enable bit is: ENB clear, VCT 3, HCT 1 is seen at the same tick as ENB set.
    retired, r3 = poll_exit([(0x30, 0x0003), (0x32, 1)], TAIL_INT0)
    require(retired == d.tags["vi_vct3_first_retired"], "a disabled compare is seen at the same count")
    d.add("vi_disabled_seen", r3)
    d.vec(5)

    # A field of one half-line: INT1 whenever the parity returns to the first field, twice, then DPV 1.
    one = laddr(4, VI_BASE) + [addi(5, 0, 0), sth(5, 0x00, 4), sth(5, 0x0C, 4), addi(5, 0, 1), sth(5, 0x0E, 4),
                               addi(5, 0, 0), sth(5, 0x10, 4), addi(5, 0, 1), sth(5, 0x12, 4),
                               addi(9, 0, 0x1001),
                               lhz(3, 0x34, 4), andi_(0, 3, 0x8000), beq(-8),
                               sth(9, 0x34, 4), lhz(7, 0x34, 4),
                               lhz(8, 0x34, 4), andi_(0, 8, 0x8000), beq(-8),
                               lhz(10, 0x2C, 4), b(0)]
    program = Program(one)
    d.add("vi_sum1_first_retired", program.leave(15))
    program.at(program.cpu.retired + 2)
    require(program.cpu.r[7] == 0x1001, "the clear reads back with the status low")
    d.add("vi_sum1_second_retired", program.leave(20))
    d.vec(2)

    # Latch rules.
    htr0 = laddr(4, VI_BASE) + [lhz(3, 0x2C, 4), cmplwi(3, 100), blt(-8),
                                addi(5, 0, 342), sth(5, 0x06, 4), lhz(6, 0x06, 4),
                                lhz(3, 0x2C, 4), cmplwi(3, 264), blt(-8), b(0)]
    program = Program(htr0)
    d.add("vi_midhtr0_gate_retired", program.leave(5))
    require(program.cpu.r[3] == 100, "gate reads DPV 100")
    d.add("vi_midhtr0_retired", program.leave(11))
    require(program.cpu.r[6] == 342 and program.cpu.r[3] == 264, "mid-field HTR0 reads back at once")
    vtr = laddr(4, VI_BASE) + [lhz(3, 0x2C, 4), cmplwi(3, 2), blt(-8),
                               addi(5, 0, 0x0EF6), sth(5, 0x00, 4), lhz(6, 0x00, 4),
                               lhz(3, 0x30, 4), andi_(0, 3, 0x8000), beq(-8),
                               lhz(7, 0x2C, 4),
                               lhz(3, 0x2C, 4), cmplwi(3, 524), blt(-8),
                               lhz(3, 0x2C, 4), cmplwi(3, 524), bge(-8),
                               b(0)]
    program = Program(vtr)
    d.add("vi_midvtr_gate_retired", program.leave(5))
    program.at(program.cpu.retired + 3)
    d.add("vi_midvtr_readback", program.cpu.r[6])
    d.add("vi_midvtr_int0_retired", program.leave(11))
    program.at(program.cpu.retired + 1)
    d.add("vi_midvtr_dpv_field_start", program.cpu.r[7])
    d.add("vi_midvtr_dpv524_retired", program.leave(15))
    d.add("vi_midvtr_dpv_before_wrap", program.cpu.r[3])
    d.add("vi_midvtr_wrap_retired", program.leave(18))
    require(program.cpu.r[3] == 1, "DPV 1 after the shortened frame wraps")
    di0 = laddr(4, VI_BASE) + [lhz(3, 0x2C, 4), cmplwi(3, 2), blt(-8),
                               addi(5, 0, 0x1003), sth(5, 0x30, 4), addi(6, 0, 1), sth(6, 0x32, 4),
                               lhz(3, 0x30, 4), andi_(0, 3, 0x8000), beq(-8), b(0)]
    program = Program(di0)
    require(program.leave(5) == 10301, "the DI0 gate leaves after DPV 2")
    d.add("vi_middi0_retired", program.leave(12))
    d.vec(3)

    # Equalization is a four-bit field: VTR 0x004F (equalization 15, active 4) makes the second field
    # 3 x 15 + 25 + 2 x 4 + 2 = 80 half-lines, so INT1 (frame half-line 0) is set at the wrap 80 half-lines
    # after the field start. A three-bit field would give 3 x 7 + 25 + 8 + 2 = 56 half-lines.
    retired, r3 = poll_exit([(0x00, 0x004F)], TAIL_INT1)
    require(FIELD + 80 * HALF_LINE == 9_343_620 and K * (retired - 3) >= 9_343_620 > K * (retired - 6),
            "the equalization 15 wrap is at 80 half-lines past the field start")
    d.add("vi_eq15_wrap_retired", retired)
    d.add("vi_eq15_seen", r3)
    d.vec(2)

    # The four statuses are independent. DI0 (VCT 2, HCT 1), DI1 (VCT 3, HCT 430), DI2 (VCT 4, HCT 430) and
    # DI3 (VCT 5, HCT 1) target frame half-lines 2, 5, 7 and 8 (the compare is 2 x (VCT - 1) plus one when
    # HCT is above the width 429); the two HCT values alternate so no register can borrow its neighbour's. The guest polls DI2 and then DI3, reads DI0, DI1 and DI2 (all set), clears
    # DI2 only with a store of bit 15 clear and reads all four; stores VTR (its reset value) and DI0 low and
    # reads all four again; polls DPV for 264 (the second field has started, so the statuses were held across
    # a field start) and reads all four a last time. Only the cleared status may change, and only by its store.
    iso = laddr(4, VI_BASE) + [
        addi(5, 0, 0x1002), sth(5, 0x30, 4), addi(6, 0, 1), sth(6, 0x32, 4),
        addi(5, 0, 0x1003), sth(5, 0x34, 4), addi(7, 0, 430), sth(7, 0x36, 4),
        addi(5, 0, 0x1004), sth(5, 0x38, 4), sth(7, 0x3A, 4),
        addi(5, 0, 0x1005), sth(5, 0x3C, 4), sth(6, 0x3E, 4),
        lhz(3, 0x38, 4), andi_(0, 3, 0x8000), beq(-8),
        lhz(8, 0x3C, 4), andi_(0, 8, 0x8000), beq(-8),
        lhz(9, 0x30, 4), lhz(10, 0x34, 4), lhz(11, 0x38, 4),
        addi(12, 0, 0x1004), sth(12, 0x38, 4),
        lhz(13, 0x30, 4), lhz(14, 0x34, 4), lhz(15, 0x38, 4), lhz(16, 0x3C, 4),
        addi(17, 0, 0x0F06), sth(17, 0x00, 4), sth(6, 0x32, 4),
        lhz(18, 0x30, 4), lhz(19, 0x34, 4), lhz(20, 0x38, 4), lhz(21, 0x3C, 4),
        lhz(3, 0x2C, 4), cmplwi(3, 264), blt(-8),
        lhz(22, 0x30, 4), lhz(23, 0x34, 4), lhz(24, 0x38, 4), lhz(25, 0x3C, 4),
        b(0)]
    require(len(iso) == 46, "the status isolation guest is 46 words")
    program = Program(iso)
    d.add("vi_iso_di2_retired", program.leave(19))
    require(program.cpu.r[3] == 0x9004, "DI2 is seen set when its poll leaves")
    d.add("vi_iso_di3_retired", program.leave(22))
    d.add("vi_iso_di3_seen", program.cpu.r[8])
    program.at(program.cpu.retired + 16)
    require(program.cpu.pc == 38, "the reads and stores before the DPV poll are 16 instructions")
    r = program.cpu.r
    set0, set1, set2, set3 = r[9], r[10], r[11], program.cpu.r[8]
    require((set0, set1, set2, set3) == (0x9002, 0x9003, 0x9004, 0x9005), "all four statuses are set together")
    require((r[13], r[14], r[15], r[16]) == (0x9002, 0x9003, 0x1004, 0x9005), "only DI2 is cleared by its store")
    require((r[18], r[19], r[20], r[21]) == (0x9002, 0x9003, 0x1004, 0x9005),
            "a store to VTR or DI0 low changes no status")
    d.add("vi_iso_di0_set", set0)
    d.add("vi_iso_di1_set", set1)
    d.add("vi_iso_di2_set", set2)
    d.add("vi_iso_di2_cleared", r[15])
    d.add("vi_iso_dpv_retired", program.leave(41))
    program.at(program.cpu.retired + 4)
    require(program.cpu.pc == 45, "the last four reads end the program")
    r = program.cpu.r
    require((r[22], r[23], r[24], r[25]) == (0x9002, 0x9003, 0x1004, 0x9005),
            "the statuses are held across the field start")
    d.vec(6)

    # One frame of the recording guest: two detections, each stores TBL and clears its status.
    table = CACHED_BASE + 0x10000
    split = laddr(4, VI_BASE) + laddr(9, table) + [
        addi(5, 0, 0x1002), sth(5, 0x30, 4), addi(6, 0, 1), sth(6, 0x32, 4),
        addi(11, 0, 0x1107), sth(11, 0x34, 4), addi(12, 0, 0x1AE), sth(12, 0x36, 4),
        lhz(3, 0x30, 4), andi_(0, 3, 0x8000), beq(20),
        mfspr(7, 268), stw(7, 0, 9), addi(9, 9, 4), sth(5, 0x30, 4),
        lhz(3, 0x34, 4), andi_(0, 3, 0x8000), beq(-36),
        mfspr(7, 268), stw(7, 0, 9), addi(9, 9, 4), sth(11, 0x34, 4), b(-56)]
    cpu = Cpu(split)
    cpu.run_to_retired(2 * FIELD_RETIRED)
    require(K * cpu.retired == FRAME, "one frame is 5,405,400 retired")
    entries = [cpu.word_at(table + 4 * i) for i in range(3)]
    require(entries[2] == 0 and cpu.r[9] == table + 8, "exactly two detections in the frame")
    d.add("split_first_entry", entries[0])
    d.add("split_second_entry", entries[1])
    d.vec(2)


_CACHE = []


def all_tags():
    if not _CACHE:
        d = Derived()
        derive_constants(d)
        derive_words(d)
        derive_vi_table(d)
        derive_time(d)
        derive_programs(d)
        _CACHE.append((d.tags, d.vectors))
    return _CACHE[0]


# --- known answers: independently stated facts the derivation must reproduce ----------------

def known_answers():
    answers = []
    answers.append(("30888 ticks per line from the subcarrier", Fraction(CORE_HZ, 10**6) / LINE_RATE_MHZ == 30888))
    answers.append(("a half-line is 429 x 36 = 15444 ticks", HALF_LINE == 429 * 36 == 15444))
    answers.append(("a field is 525 half-lines = 8108100 ticks", FIELD == 525 * 15444 == 8_108_100))
    answers.append(("field identity 486e6 x 1001 = 8108100 x 60000", CORE_HZ * 1001 == 8_108_100 * 60000))
    answers.append(("a frame is 16216200 ticks", FRAME == 16_216_200))
    answers.append(("lhz 3,0(4) is 0xA0640000", lhz(3, 0, 4) == 0xA0640000 == isa.lhz(3, 0, 4)))
    answers.append(("mfspr 3,268 is 0x7C6C42A6", mfspr(3, 268) == 0x7C6C42A6))
    answers.append(("DPV 525 at tick 16216199 and 1 at 16216200",
                    dpv_nominal(16_216_199) == 525 and dpv_nominal(16_216_200) == 1))
    answers.append(("DPV is 2 one frame and two half-lines in", dpv_nominal(16_216_200 + 30_888) == 2))
    tags, _ = all_tags()
    answers.append(("the DPV poll leaves after 20597 retired", tags["vi_dpv3_retired"] == 20_597))
    answers.append(("the INT0 poll leaves after 10299 retired", tags["vi_int0_retired"] == 10_299))
    answers.append(("the control states are 20594, 20595 and 20596",
                    (tags["vi_dpv3_ctl_load"], tags["vi_dpv3_ctl_compare"], tags["vi_dpv3_ctl_branch"])
                    == (20_594, 20_595, 20_596)))
    answers.append(("INT0 re-fires one frame after its first set",
                    tags["vi_int0_refire_tick"] == tags["vi_int0_tick"] + FRAME == 16_247_088))
    answers.append(("the burner reads TBL 250001 at index 1000006", tags["time_burner_tbl"] == (1_000_003 + 3) // 4))
    return answers


# --- comparison with the C test -----------------------------------------------------------

TAG = re.compile(r"(?P<lit>UINT(?:32|64)_C\(\s*(?:0[xX][0-9A-Fa-f]+|[0-9]+)\s*\)|0[xX][0-9A-Fa-f]+[uUlL]*"
                 r"|[0-9]+[uUlL]*|GC_[A-Z_]+)\s*/\*\s*ref:(?P<id>[A-Za-z0-9_.]+)\s*\*/")


def parse_literal(text):
    text = text.strip()
    if text.startswith("GC_"):
        return text
    if text.startswith("UINT"):
        text = text[text.index("(") + 1:text.rindex(")")]
    return int(text.rstrip("uUlL").strip(), 0)


def c_tags(text):
    found = {}
    for match in TAG.finditer(text):
        found.setdefault(match.group("id"), []).append(parse_literal(match.group("lit")))
    return found


def check_text(text):
    """Return (problems, vector_count, tag_count). problems are TIME_REF_* lines."""
    expected, vectors = all_tags()
    found = c_tags(text)
    problems = []
    for key in sorted(expected):
        if key not in found:
            problems.append("TIME_REF_MISSING " + key)
        elif len(found[key]) != 1 or found[key][0] != expected[key]:
            problems.append("TIME_REF_MISMATCH %s expected=%r found=%r" % (key, expected[key], found[key]))
    for key in sorted(set(found) - set(expected)):
        problems.append("TIME_REF_UNKNOWN " + key)
    return problems, vectors, len(expected)


def check_file(path):
    problems, vectors, count = check_text(Path(path).read_text())
    for line in problems:
        print(line)
    if problems:
        return 1
    print("TIME_REF_PASS vectors=%d tags=%d" % (vectors, count))
    return 0


def self_test(path):
    text = Path(path).read_text()
    problems, _, _ = check_text(text)
    if problems:
        print("TIME_REF_SELFTEST_FAIL baseline does not pass: " + problems[0])
        return 1
    answers = known_answers()
    for reason, passed in answers:
        if not passed:
            print("TIME_REF_SELFTEST_FAIL known answer: " + reason)
            return 1
    first = TAG.search(text)
    numeric = next(m for m in TAG.finditer(text) if not m.group("lit").startswith("GC_"))
    literal = numeric.group("lit")
    digits = re.search(r"[0-9A-Fa-f]+(?=[uUlL]*\)?$)", literal)
    flipped = literal[:digits.start()] + ("%x" % (int(digits.group(0), 16) ^ 1)).zfill(len(digits.group(0))) \
        + literal[digits.end():]
    name = first.group("id")
    mutations = [
        ("TIME_REF_MISMATCH " + numeric.group("id"),
         text[:numeric.start("lit")] + flipped + text[numeric.end("lit"):]),
        ("TIME_REF_MISSING " + name, text.replace("ref:" + name, "ref:zz_missing", 1)),
        ("TIME_REF_UNKNOWN zz_missing", text.replace("ref:" + name, "ref:zz_missing", 1)),
        ("TIME_REF_MISMATCH " + name, text + "\nstatic const unsigned x = 0 " + first.group(0) + ";\n"),
    ]
    cases = 0
    with tempfile.TemporaryDirectory(prefix="time-reference-selftest-") as directory:
        for expect, mutated in mutations:
            copy = Path(directory) / "time_mmio_api.c"
            copy.write_text(mutated)
            found, _, _ = check_text(copy.read_text())
            if not any(line.startswith(expect) for line in found):
                print("TIME_REF_SELFTEST_FAIL mutation not caught: " + expect)
                return 1
            cases += 1
    print("TIME_REF_SELFTEST_PASS cases=%d known_answers=%d" % (cases, len(answers)))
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
    except Exception as exc:  # the CLI boundary: any failure is one reportable line
        print("TIME_REF_ERROR %s: %s" % (type(exc).__name__, str(exc).replace("\n", " ")))
        return 1


if __name__ == "__main__":
    sys.exit(main())
