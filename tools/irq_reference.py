#!/usr/bin/env python3
"""Independent interrupt, MSR and decrementer oracle behind the tagged literals of the interrupt tests.

Authoring rule (printed by --labels). Every fact below is derived from a cited public manual table
or from the algorithm written in the header comment of fixtures/irq-probe/guest.c. While this file was
written, no file of .planning/research/ was opened and neither src/ nor any test was read; the
emulator never runs here. It imports only the Python standard library, imports no repository module
and shares no code with src/ or with any other tool. A value is never edited to match the emulator:
when a derived value and a C literal disagree, find which one is wrong from the tables.

Independence is process-level, not source-level: values here are process-independent, not
source-independent, and prove rule-following, not hardware accuracy. Both manuals cited below belong
to the PowerPC 750 family, not to the GameCube processor; every project rule that a manual does not fix
is labeled project-defined and hardware-unverified.

Source letters (details and retrieval dates in 19-ORACLE-SOURCES.md):
  A  MPC750 RISC Microprocessor Family User's Manual, MPC750UM/D Rev. 1 (12/2001)
  B  Programming Environments Manual for 32-Bit Implementations of the PowerPC Architecture,
     MPCFPE32B Rev. 3 (9/2005)
  C  the header comment of fixtures/irq-probe/guest.c (the guest algorithm in words)
  D  the public project profile documents (capability sums, model clock)

A tag is a C literal followed by a comment `ref:<id>`; a guest word row is a name string followed by a
braced word list. For every tag id this script can derive, the literal must match; ids a file group
requires must be present.

    python3 -I tools/irq_reference.py --self-test
    python3 -I tools/irq_reference.py --check tests/int_api.c
    python3 -I tools/irq_reference.py --tags --file tests/int_api.c
    python3 -I tools/irq_reference.py --labels
    python3 -I tools/irq_reference.py --check-history [--since REV]
"""
import argparse
import bisect
import functools
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

M32 = 0xFFFFFFFF
ROOT = Path(__file__).resolve().parent.parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


# --- 1. MSR table (sources A Table 4-4 and B Table 2-9: IBM bit numbers, 0 is the most significant) -----

def bit(number):
    """Value of IBM bit `number` of a 32-bit register: 1 shifted by (31 minus the bit number)."""
    require(0 <= number <= 31, "bit number out of range")
    return 1 << (31 - number)


MSR_BITS = (("POW", 13), ("ILE", 15), ("EE", 16), ("PR", 17), ("FP", 18), ("ME", 19), ("FE0", 20), ("SE", 21),
            ("BE", 22), ("FE1", 23), ("IP", 25), ("IR", 26), ("DR", 27), ("PM", 29), ("RI", 30), ("LE", 31))
MSR_NUMBER = dict(MSR_BITS)
MSR_VALUE = {name: bit(number) for name, number in MSR_BITS}

# Classes (project-defined, hardware-unverified): EE changes behavior, the next group is stored inertly,
# the third is refused before any mutation, every other bit is reserved and reads as zero.
CLASS_BEHAVIOR = ("EE",)
CLASS_INERT = ("IR", "DR", "FP", "ME", "FE0", "FE1", "PM", "RI")
CLASS_REFUSED = ("PR", "POW", "SE", "BE", "IP", "ILE", "LE")


def mask_of(names):
    mask = 0
    for name in names:
        mask |= MSR_VALUE[name]
    return mask


def mask_of_bits(numbers):
    mask = 0
    for number in numbers:
        mask |= bit(number)
    return mask


# Masks rebuilt from the manuals' bit lists, never typed as hex.
#   entry SRR1 copy list: bit 0 (full-function reserved, A Table 4-4 note 1), bits 5-9 and 16-31 (A 4.3.2 step 3)
SRR1_ENTRY_BITS = [0] + list(range(5, 10)) + list(range(16, 32))
#   entry MSR clear list: the cells that are "0" in the external and decrementer rows of A Table 4-6
ENTRY_CLEARED_NAMES = ("POW", "EE", "PR", "FP", "FE0", "SE", "BE", "FE1", "IR", "DR", "PM", "RI")
#   rfi restore list: MSR[16:23, 25:27, 30:31] <- SRR1 (B, instruction description of rfi)
RFI_RESTORE_BITS = list(range(16, 24)) + [25, 26, 27] + [30, 31]

SRR1_ENTRY_MASK = mask_of_bits(SRR1_ENTRY_BITS)
MSR_ENTRY_CLEAR = mask_of(ENTRY_CLEARED_NAMES)
RFI_RESTORE_MASK = mask_of_bits(RFI_RESTORE_BITS)
MSR_STORABLE = mask_of(CLASS_BEHAVIOR + CLASS_INERT)
MSR_REFUSED = mask_of(CLASS_REFUSED)
MSR_RESET_VALUE = 0                      # project-defined: EE clear after reset
EE = MSR_VALUE["EE"]

# Vectors: offset from A Table 4-2 and B; the base is the project's cached alias of RAM, not the manual's
# physical base selected by MSR[IP].
VECTOR_BASE = 0x80000000                 # project-defined cached alias
OFFSET_EXT = 0x500
OFFSET_DEC = 0x900

# Model clock (project-defined, source D): 3 ticks per retired instruction, time base = ticks / 12.
TICKS_PER_RETIRED = 3
TICKS_PER_TB = 12
ENTRY_TICKS = 0                          # project-defined: delivery and entry cost zero ticks
# VI beam (stage 19s). The core clock is 486 MHz, the video sample clock is 13.5 MHz and an NTSC line is 858 samples
# (BT.601), so a sample is 36 ticks and a nominal half-line is 429 samples. The first half-line boundary is therefore
# at tick 36 * 429 and the first instruction whose end tick reaches it is the one that retires number ceil(tick / K).
CORE_HZ = 486_000_000
SAMPLE_HZ = 13_500_000
SAMPLES_PER_LINE = 858
VI_SAMPLE_TICKS = CORE_HZ // SAMPLE_HZ
VI_HALF_LINE_SAMPLES = SAMPLES_PER_LINE // 2
VI_FIRST_BOUNDARY_TICKS = VI_SAMPLE_TICKS * VI_HALF_LINE_SAMPLES
VI_FIRST_BOUNDARY_RETIRED = -(-VI_FIRST_BOUNDARY_TICKS // TICKS_PER_RETIRED)
DEC_RESET_VALUE = 0xFFFFFFFF             # project-defined (B says all zeros)
DEC_SIGN_BIT = 0x80000000

# Processor-interface rows and the device lines (plan 20-04). Registers and bits follow the public profile documents
# and the research labels; the cause write rule, the bit-16 constant, the mask width and the reset are project-defined
# and hardware-unverified (see --labels, prefixes pi_, vi_, si_line_ and int_state_).
PI_CAUSE_ADDR = 0xCC003000
PI_MASK_ADDR = 0xCC003004
PI_SI_BIT = 0x8                          # cause bit 3
PI_VI_BIT = 0x100                        # cause bit 8
PI_BIT16 = 0x10000                       # project constant 1, never maskable
PI_MASK_WIDTH = 0x3FFF                   # the mask stores bits 0 to 13
PI_MASK_RESET = 0
DI_ENABLE_BIT = 0x1000                   # enable, bit 12 of a DI high half
VI_SAMPLE_TICKS_PER_SAMPLE = 36          # source D: 486 MHz over 13.5 MHz
VI_NOMINAL_HLW = 429


def pi_cause(vi, si):
    """Cause as read: the VI and SI bits mirror the lines, bit 16 is the project constant."""
    return PI_BIT16 | (PI_VI_BIT if vi else 0) | (PI_SI_BIT if si else 0)


def pi_mask_store(value):
    return value & PI_MASK_WIDTH


def vi_line(status, enable):
    """VI line: the OR over DI0 to DI3 of (INT status bit k and the enable bit of DIk high)."""
    return any(s and e for s, e in zip(status, enable))


def si_line(rdstint, rdst_mask, tcint, tc_mask):
    """SI line: (RDSTINT and the read-status mask bit) or (TCINT and the transfer-complete mask bit)."""
    return bool((rdstint and rdst_mask) or (tcint and tc_mask))


def si_tcint_first_fetch(store_index):
    """First fetch index that sees TCINT set after a manual transfer started by the SICOMCSR store of retired index
    `store_index`: the profile document completes the transfer synchronously inside the store, so TCINT reads 1 after the
    storing instruction and the first fetch after it observes the line."""
    return store_index + 1


def ext_line(test_line, cause, mask):
    """External line: the private test line, or (cause and mask) not zero."""
    return bool(test_line) or (cause & mask) != 0


def vi_di_first_fetch(vct, hct, hlw=VI_NOMINAL_HLW, ticks_per_retired=TICKS_PER_RETIRED):
    """First fetch index at whose start the DI status is set, for a program that is in place before the beam enters the
    target. Profile document: the status is set when the beam enters frame half-line 2 x (VCT - 1) plus one when HCT is
    above the latched half-line width; a half-line is 36 x width ticks; a fetch observes the device as of the ticks before
    it, so it is the first index whose start tick (3 per retired instruction) reached the boundary."""
    require(vct >= 1, "VCT below 1 first fires at the frame wrap")
    half_line = 2 * (vct - 1) + (1 if hct > hlw else 0)
    require(half_line >= 1, "target half-line 0 is not evaluated at tick 0")
    tick = half_line * VI_SAMPLE_TICKS_PER_SAMPLE * hlw
    return -(-tick // ticks_per_retired)


# VI beam timeline and the DI and SI schedules (plan 20-06). Derived from the public profile documents only (the VI document's
# Polled timing section and the SI document's Poll schedule section; never from src/ or any test). Frame half-line numbering,
# the DI compare rule, the clamps and the latch at field start are those documents' rules. Closed forms are checked against a
# half-line stepping brute force over a grid in the self-test.
VI_HLW_MIN = 342                         # latched half-line width clamp: 342 to 511, else 429 (VI document, Clamps)
VI_HLW_MAX = 511
VI_HLW_DEFAULT = 429
VI_FIELD_LEN_MAX = 2047                  # latched field length clamp: 1 to 2047, else 525
VI_FIELD_LEN_DEFAULT = 525


def vi_clamp_hlw(programmed):
    return programmed if VI_HLW_MIN <= programmed <= VI_HLW_MAX else VI_HLW_DEFAULT


def vi_clamp_field_length(half_lines):
    return half_lines if 1 <= half_lines <= VI_FIELD_LEN_MAX else VI_FIELD_LEN_DEFAULT


def vi_regime(first_field, htr0_low, vtr, vto_pre, vto_post, vte_pre, vte_post):
    """Timing as latched from field number `first_field` on: the HTR0 low half-line width field (9 bits), and the field lengths
    3 x equalization (VTR bits 3:0) + pre + 2 x active lines (VTR bits 13:4) + post, with VTO for the first field of a frame and
    VTE for the second (VI document, Polled timing and the register table). Returns (first_field, width, length0, length1)."""
    eq = vtr & 0xF
    active = (vtr >> 4) & 0x3FF
    return (first_field, htr0_low & 0x1FF, 3 * eq + vto_pre + 2 * active + vto_post, 3 * eq + vte_pre + 2 * active + vte_post)


# Reset programming of the VI document's register table: HTR0 low 0x01AD, VTR 0x0F06, VTO pre 24 post 3, VTE pre 25 post 2.
VI_NOMINAL = (vi_regime(0, 0x01AD, 0x0F06, 24, 3, 25, 2),)
# Reprogrammed (roadmap case): the guest stores HTR0 low 342 and VTR 0x0046 (equalization 6, active lines 4) during field 0; the
# timing registers apply from the next field start (VI document, Latch of the timing registers).
VI_REPROG = VI_NOMINAL + (vi_regime(1, 342, 0x0046, 24, 3, 25, 2),)


def vi_field_plan(regimes, k):
    """(latched half-line width, latched field length) of field number k; even fields are the first field of a frame."""
    chosen = None
    for regime in regimes:
        if regime[0] <= k:
            chosen = regime
    require(chosen is not None, "no timing regime for field %d" % k)
    return vi_clamp_hlw(chosen[1]), vi_clamp_field_length(chosen[2 + (k % 2)])


def vi_di_target(vct, hct, hlw):
    """Frame half-line at whose entry a DI status is set: 2 x (VCT - 1) plus one when HCT is above the latched width."""
    return 2 * (vct - 1) + (1 if hct > hlw else 0)


def vi_half_lines(regimes, jump=None):
    """Brute force: step the beam half-line by half-line. Yields (tick, field, position, width, field length, frame half-line,
    previous field width) at each boundary at which the beam enters a half-line, starting with tick 0. `jump` is None or
    (R, J): the project-defined clock-jump rule (label vi_clock_jump_reanchor). After R instructions have retired (tick 3 R) the
    clock moves to tick J; every boundary at or before 3 R has been processed; the current half-line is deemed to start at J, the
    next boundary is one latched half-line width after J, and the position within the frame is not advanced."""
    tick, k, q = 0, 0, 0
    width, length = vi_field_plan(regimes, 0)
    previous = None
    jumped = jump is None
    while True:
        offset = 0 if k % 2 == 0 else vi_field_plan(regimes, k - 1)[1]
        yield tick, k, q, width, length, offset + q, previous
        following = tick + VI_SAMPLE_TICKS_PER_SAMPLE * width
        if not jumped and following > TICKS_PER_RETIRED * jump[0]:
            require(jump[1] >= TICKS_PER_RETIRED * jump[0], "the jump may not move the clock back")
            following = jump[1] + VI_SAMPLE_TICKS_PER_SAMPLE * width
            jumped = True
        tick = following
        q += 1
        if q == length:
            previous = width
            k += 1
            q = 0
            width, length = vi_field_plan(regimes, k)
        elif q == 1:
            previous = None


def vi_brute_raise_ticks(vct, hct, regimes, count, jump=None, limit=20000):
    """Ticks of the first `count` raises of one DI source programmed before the beam enters its target, acknowledged between
    raises (a raise happens at each entry into the target frame half-line; tick 0 is not evaluated). A target whose result
    depends on whether the width latched at a field start applies to the compare at that same boundary is not fixed by the
    document (label vi_field_start_compare_width) and stops with an error."""
    require(vct >= 1, "VCT below 1 is not scheduled")
    found = []
    steps = 0
    for tick, k, q, width, length, frame_half_line, previous in vi_half_lines(regimes, jump):
        steps += 1
        if steps > limit or len(found) >= count:
            break
        if tick == 0:
            continue
        target = vi_di_target(vct, hct, width)
        if q == 0 and previous is not None and previous != width:
            old = vi_di_target(vct, hct, previous)
            require(old == target or frame_half_line not in (old, target), "compare width at a field start is not fixed")
        if frame_half_line == target:
            found.append(tick)
    return found


def vi_boundary_at_or_before(regimes, tick):
    """Start tick of the half-line that contains `tick` (closed form over fields)."""
    start, k = 0, 0
    while True:
        width, length = vi_field_plan(regimes, k)
        step = VI_SAMPLE_TICKS_PER_SAMPLE * width
        end = start + length * step
        if tick < end:
            return start + ((tick - start) // step) * step
        start, k = end, k + 1


def vi_di_raise_ticks(vct, hct, regimes, count, jump=None, mutate=0):
    """Closed form of the same ticks: per field, the target frame half-line gives one position and one tick; the clock jump
    shifts every boundary after the current half-line by (J minus the start of that half-line)."""
    require(vct >= 1, "VCT below 1 is not scheduled")
    raw = []
    start, k, previous = 0, 0, None
    while len(raw) < count and k < 400:
        width, length = vi_field_plan(regimes, k)
        step = VI_SAMPLE_TICKS_PER_SAMPLE * width
        offset = 0 if k % 2 == 0 else vi_field_plan(regimes, k - 1)[1]
        target = vi_di_target(vct, hct, width)
        if previous is not None and previous != width:
            old = vi_di_target(vct, hct, previous)
            require(old == target or offset not in (old, target), "compare width at a field start is not fixed")
        position = target - offset
        if 0 <= position < length and not (start == 0 and position == 0):
            raw.append(start + position * step)
        start += length * step
        previous = width
        k += 1
    if jump is None:
        return [t + mutate for t in raw]
    retired, new_tick = jump
    require(new_tick >= TICKS_PER_RETIRED * retired, "the jump may not move the clock back")
    delta = new_tick - vi_boundary_at_or_before(regimes, TICKS_PER_RETIRED * retired)
    return [(t if t <= TICKS_PER_RETIRED * retired else t + delta) + mutate for t in raw]


def vi_fetch_index(tick, jump=None):
    """First fetch index whose start tick reached `tick`; after a jump at R to J, instruction n >= R starts at J + 3 (n - R)."""
    if jump is None or tick <= TICKS_PER_RETIRED * jump[0]:
        return -(-tick // TICKS_PER_RETIRED)
    return jump[0] + -(-(tick - jump[1]) // TICKS_PER_RETIRED)


def vi_brute_fetch_index(tick, jump=None):
    """Instruction-stepping counterpart of vi_fetch_index (only for small ticks)."""
    n = 0
    while True:
        start = TICKS_PER_RETIRED * n if jump is None or n < jump[0] else jump[1] + TICKS_PER_RETIRED * (n - jump[0])
        if start >= tick:
            return n
        n += 1


def vi_di_raise_fetches(vct, hct, regimes, count, jump=None):
    """Fetch indexes at which a DI status raise first becomes visible (the first, and each later one after an acknowledge)."""
    return [vi_fetch_index(t, jump) for t in vi_di_raise_ticks(vct, hct, regimes, count, jump)]


def si_poll_fields(sipoll):
    return (sipoll >> 16) & 0x3FF, (sipoll >> 4) & 0xF


def si_poll_ticks(regimes, sipoll, store_tick, count):
    """Closed form (SI document, Poll schedule): the SIPOLL value stored by an instruction that starts before a field start is
    latched by that field; poll j of the field is at start + (15 + 2 x max(X, 7) x j) half-lines of the latched width while that
    position is at most field length - 1 and EN is nonzero."""
    x, en = si_poll_fields(sipoll)
    found = []
    start, k = 0, 0
    while len(found) < count and k < 400:
        width, length = vi_field_plan(regimes, k)
        if en and store_tick < start:
            step = 2 * max(x, 7)
            polls = 0 if length - 1 < 15 else (length - 1 - 15) // step + 1
            for j in range(polls):
                found.append(start + (15 + step * j) * VI_SAMPLE_TICKS_PER_SAMPLE * width)
        start += length * VI_SAMPLE_TICKS_PER_SAMPLE * width
        k += 1
    return found[:count]


def si_brute_poll_ticks(regimes, sipoll, store_tick, count, limit=60000):
    """Brute force: step the beam half-line by half-line, latch at each field start, poll at every position that matches."""
    x, en = si_poll_fields(sipoll)
    found, latched, steps = [], False, 0
    for tick, k, q, width, length, frame_half_line, previous in vi_half_lines(regimes):
        steps += 1
        if steps > limit or len(found) >= count:
            break
        if q == 0:
            latched = store_tick < tick and en != 0
        if latched and q >= 15 and q <= length - 1 and (q - 15) % (2 * max(x, 7)) == 0:
            found.append(tick)
    return found


def si_poll_fetch_index(tick):
    """First fetch that sees a poll's RDST: the poll rides the half-line boundary like a DI status."""
    return -(-tick // TICKS_PER_RETIRED)


def si_transfer_complete_tick(store_index):
    """A manual transfer completes inside the SICOMCSR store, which starts at tick 3 x index (SI document, Transfers)."""
    return TICKS_PER_RETIRED * store_index


def si_brute_tcint_first_fetch(store_index, horizon=10000):
    """Step instruction by instruction: TCINT is set by the store and the first later fetch observes it."""
    tcint = False
    for n in range(horizon):
        if tcint:
            return n
        if n == store_index:
            tcint = True
    return None


VI_GRID_VCT = (1, 2, 3, 263, 264, 525)
VI_GRID_WIDTHS = (342, 429, 511)
VI_GRID_JUMPS = (None, (100, 300), (5000, 15000), (10400, 40000), (400000, 3000000))


@functools.lru_cache(maxsize=None)
def vi_grid_failures(mutate=0):
    """Closed form against the half-line stepping brute force over VCT, HCT below, at and above the width, the three widths,
    reprogrammed regimes and one clock jump. A disagreement (or an error on only one side) counts."""
    regime_sets = []
    for width in VI_GRID_WIDTHS:
        regime_sets.append((vi_regime(0, width, 0x0F06, 24, 3, 25, 2),))
    regime_sets.append(VI_REPROG)
    regime_sets.append(VI_NOMINAL + (vi_regime(1, 511, 0x0F06, 24, 3, 25, 2),))
    regime_sets.append((vi_regime(0, 300, 0x0F06, 24, 3, 25, 2),))        # clamped to 429
    bad = 0
    for regimes in regime_sets:
        widths = {vi_field_plan(regimes, k)[0] for k in range(4)}
        hcts = sorted({1} | widths | {w + 1 for w in widths})
        for vct in VI_GRID_VCT:
            for hct in hcts:
                for jump in VI_GRID_JUMPS:
                    outcome = []
                    for fn in (lambda: vi_brute_raise_ticks(vct, hct, regimes, 2, jump),
                               lambda: vi_di_raise_ticks(vct, hct, regimes, 2, jump, mutate)):
                        try:
                            outcome.append(fn())
                        except ValueError:
                            outcome.append("undetermined")
                    if outcome[0] != outcome[1]:
                        bad += 1
    return bad


@functools.lru_cache(maxsize=None)
def vi_fetch_failures():
    """The fetch index of a raise by instruction stepping against the closed form, for small ticks with and without a jump."""
    bad = 0
    for tick in (1, 2, 3, 4, 299, 300, 301, 30888, 70888, 123552):
        for jump in (None, (100, 300), (5000, 15000), (10400, 40000)):
            if jump is not None and tick <= jump[1]:
                continue
            if vi_brute_fetch_index(tick, jump) != vi_fetch_index(tick, jump):
                bad += 1
    return bad


@functools.lru_cache(maxsize=None)
def si_grid_failures():
    """SI poll closed form against the half-line stepping brute force."""
    bad = 0
    regime_sets = (VI_NOMINAL, VI_NOMINAL + (vi_regime(1, 342, 0x0F06, 24, 3, 25, 2),), VI_REPROG,
                   VI_NOMINAL + (vi_regime(1, 511, 0x0016, 24, 3, 25, 2),))     
    for regimes in regime_sets:
        for x in (0, 1, 7, 8, 246, 300, 1023):
            for en in (0, 1, 0xF):
                for store_tick in (24, 8108099, 8108100, 8108101):
                    word = (x << 16) | (2 << 8) | (en << 4)
                    if si_poll_ticks(regimes, word, store_tick, 5) != si_brute_poll_ticks(regimes, word, store_tick, 5):
                        bad += 1
    return bad


@functools.lru_cache(maxsize=None)
def si_tcint_failures():
    return sum(1 for s in range(0, 60) if si_brute_tcint_first_fetch(s) != si_tcint_first_fetch(s))


# VI offset 0x6C (plan 20-05): a stored 16-bit register on the interrupt profile only. The mask, the reset and the unchanged hole at
# 0x6E are project-defined (the research names the register; the reset conflicts between sources, see --labels, prefix vi_reg_6c_).
VI_BASE_ADDR = 0xCC002000
VI_6C_OFFSET = 0x6C
VI_6C_ADDR = VI_BASE_ADDR + VI_6C_OFFSET
VI_6C_MASK = 0x0001                      # only bit 0 is stored
VI_6C_RESET = 0                          # libogc says 0, Dolphin says 1; the project resets to 0
VI_6E_HOLE = 0x6E                        # the next halfword stays a hole, so every 32-bit access at 0x6C faults


# The public inspector (plan 20-05): gc_read_interrupt_state fills one 56-byte struct. The layout is a project-defined interface contract with
# no hardware counterpart (label int_state_layout_contract); the pending bits are project words, derived here from the delivery rule.
INT_STATE_SIZE = 56
INT_STATE_OFFSETS = (("struct_size", 0), ("flags", 4), ("msr", 8), ("srr0", 12), ("srr1", 16), ("dec", 20), ("intsr", 24),
                     ("intmr", 28), ("pending", 32), ("reserved", 36), ("taken_ext", 40), ("taken_dec", 48))
INT_PENDING_EXTERNAL = 1                 # the external line is asserted, whatever EE says
INT_PENDING_DECREMENTER = 2              # the latched decrementer request, as of now
INT_PENDING_DELIVERABLE = 4              # EE is set and a source is present: the next fetch vectors


def int_pending_bits(msr, line, dec_pending):
    """The pending word of the inspector from the machine status, the external line and the latched decrementer request."""
    bits = (INT_PENDING_EXTERNAL if line else 0) | (INT_PENDING_DECREMENTER if dec_pending else 0)
    if msr & EE and (line or dec_pending):
        bits |= INT_PENDING_DELIVERABLE
    return bits


def vi_6c_store(value):
    """The register keeps bit 0 of a 16-bit store; a load returns the stored value."""
    return (value & 0xFFFF) & VI_6C_MASK


SPR = {"lr": 8, "ctr": 9, "dec": 22, "srr0": 26, "srr1": 27}   # A Table 2-48, B Table 8-? SPR list


# --- 2b. Physical RAM alias for data words (Phase 20.1, project-defined, hardware-unverified) --------------
#
# The rule, stated before any code uses it. On the interrupt profile only, a 32-bit data load or store whose
# effective address EA is below 0x80000000, a multiple of 4, with EA + 4 not above the RAM size (24 MiB =
# 0x01800000), reaches the RAM at byte offset EA: the same bytes the cached address 0x80000000 + EA shows.
# Every other access at those addresses faults as before: halfword and byte forms, misaligned words, EA + 4
# above the RAM size, instruction fetch, the dcbf probe, and every access on the four legacy profiles. MSR.DR
# and MSR.IR are stored inert and are not consulted. The rule is about the access, not the instruction form: it
# covers every 32-bit data-access form that reaches memory through the shared word accessors, which in the
# interrupt profile's subset are lwz, lwzx, lwzux (loads) and stw, stwu, stwux (stores); the update forms write
# RA only after the access succeeds, so a fault leaves RA unchanged. stwx and the other update loads are not in
# the subset (refused as unsupported), so no row covers them. The rule exists because entry runs with address
# translation off in the probed guest's own words (source C, the header comment of fixtures/irq-probe/start.s)
# and that guest addresses its state block through rA = 0 forms; whether the console behaves so is
# hardware-unverified. The only inputs are this statement, the public 24 MiB RAM size of the profile documents
# (source D) and that guest header comment; nothing here is taken from src/, from a test or from a run.

ALIAS_RAM_SIZE = 24 * 1024 * 1024                # source D: the profile RAM size, never typed as hex
ALIAS_CACHED_BASE = 0x80000000                   # the cached window base (the vector base of section 1)
ALIAS_PATTERN_A, ALIAS_PATTERN_B, ALIAS_PATTERN_C = 0x12345678, 0xCAFEF00D, 0x5A5AA5A5
ALIAS_WIDTH = {"lwz": 4, "stw": 4, "lhz": 2, "sth": 2, "stb": 1, "fetch": 4}


class AliasRule:
    """The alias rule as parameters: replaceable by a mutant in the self-test."""

    def __init__(self, ram_size=ALIAS_RAM_SIZE, widths=(4,), fetch=False, interrupt_only=True, aligned=True,
                 indexed=True, update=True, needs_dr=False):
        self.ram_size = ram_size
        self.widths = widths
        self.fetch = fetch
        self.interrupt_only = interrupt_only
        self.aligned = aligned        # a mutant drops the natural-alignment requirement
        self.indexed = indexed        # a mutant restricts the alias to the D-form lwz and stw
        self.update = update          # a mutant excludes the update forms
        self.needs_dr = needs_dr      # a mutant consults MSR.DR (the rule does not)


def alias_reaches(rule, kind, ea, interrupt_profile=True, form="d", dr=False):
    """True when an access of `kind` (lwz, stw, lhz, sth, stb or fetch) at EA reaches RAM through the alias.
    `form` is d (D-form), x (indexed), ux (indexed update) or u (D-form update); `dr` is MSR.DR, which the rule ignores."""
    require(kind in ALIAS_WIDTH, "unknown access kind: " + kind)
    require(form in ("d", "x", "ux", "u"), "unknown access form: " + form)
    if form in ("x", "ux") and not rule.indexed:
        return False
    if form in ("ux", "u") and not rule.update:
        return False
    if rule.needs_dr and not dr:
        return False
    if kind == "fetch" and not rule.fetch:
        return False
    if rule.interrupt_only and not interrupt_profile:
        return False
    width = ALIAS_WIDTH[kind]
    if width not in rule.widths and kind != "fetch":
        return False
    if ea >= ALIAS_CACHED_BASE or (rule.aligned and ea % width != 0):
        return False
    return ea + width <= rule.ram_size


ALIAS_ROWS = {
    "int_alias_main": ["lis r3,0x1234", "ori r3,r3,0x5678", "stw r3,0x0A00(r0)", "lwz r4,0x0A00(r0)", "lis r5,0x8000",
                       "lwz r6,0x0A00(r5)", "lis r7,0xCAFE", "ori r7,r7,0xF00D", "stw r7,0x0A10(r5)", "lwz r8,0x0A10(r0)",
                       "lis r9,0x0180", "stw r3,-4(r9)", "lwz r10,-4(r9)", "nop"],
    "int_alias_dr": ["li r3,0x10", "mtmsr r3", "lis r4,0x5A5A", "ori r4,r4,0xA5A5", "stw r4,0x0A20(r0)",
                     "lwz r5,0x0A20(r0)", "mfmsr r6", "nop"],
    "int_alias_f_lwz_odd": ["lwz r8,0x0A02(r0)", "nop"],
    "int_alias_f_lhz": ["lhz r8,0x0A00(r0)", "nop"],
    "int_alias_f_sth": ["sth r3,0x0A00(r0)", "nop"],
    "int_alias_f_stb": ["stb r3,0x0A00(r0)", "nop"],
    "int_alias_f_lwz_end": ["lis r9,0x0180", "lwz r8,0(r9)", "nop"],
    "int_alias_f_stw_end": ["lis r9,0x0180", "stw r3,0(r9)", "nop"],
    "int_alias_f_lwz_endodd": ["lis r9,0x0180", "lwz r8,-2(r9)", "nop"],
    "int_alias_f_fetch": ["lis r6,0x8000", "lis r5,0x6000", "stw r5,0x0A00(r6)", "li r3,0x0A00", "mtlr r3", "blr", "nop"],
    "int_alias_legacy_lwz": ["lwz r8,0x0A00(r0)", "nop"],
    "int_alias_legacy_stw": ["stw r3,0x0A00(r0)", "nop"],
    # Phase 20.1 review fix (WR-01): the indexed and update forms that share the word accessors. r9 and r11 end as the
    # update-form EAs (0x0B00 and 0x0C00), r13 as the last RAM word's address.
    "int_alias_idx_main": ["lis r3,0x1234", "ori r3,r3,0x5678", "li r5,0x0A00", "li r9,0x0100", "stwux r3,r9,r5",
                           "lwzx r4,r0,r9", "li r11,0x0A00", "li r12,0x0100", "lwzux r6,r11,r12", "stwu r3,0x0100(r11)",
                           "lis r13,0x0180", "stwu r3,-4(r13)", "nop"],
    # EA 0 is the first alias word: a store and a load there succeed (IN-03).
    "int_alias_zero": ["lis r3,0x1234", "ori r3,r3,0x5678", "stw r3,0(r0)", "lwz r4,0(r0)", "nop"],
    # Faults for the same forms at EA 0x01800000, with RA different from EA so an update would show; and EA 0x7FFFFFFC, the
    # last word below the cached window, which is above the RAM size and faults.
    "int_alias_f_lwzx_end": ["lis r9,0x0180", "lwzx r8,r0,r9", "nop"],
    "int_alias_f_lwzux_end": ["lis r9,0x0100", "lis r10,0x0080", "lwzux r8,r9,r10", "nop"],
    "int_alias_f_stwux_end": ["lis r9,0x0100", "lis r10,0x0080", "stwux r3,r9,r10", "nop"],
    "int_alias_f_stwu_end": ["lis r9,0x0180", "addi r9,r9,-4", "stwu r3,4(r9)", "nop"],
    "int_alias_f_lwz_top": ["lis r9,0x8000", "lwz r8,-4(r9)", "nop"],
}
REQUIRED_ROWS = {"int_api.c": tuple(ALIAS_ROWS),
                 "irq_guest_api.c": ("irq_guest_wrong_profile_main", "irq_guest_starved_main", "irq_guest_starved_handler")}   # every alias row must appear in the test file, not only match when present
ALIAS_FAULT_ROWS = ("int_alias_f_lwz_odd", "int_alias_f_lhz", "int_alias_f_sth", "int_alias_f_stb", "int_alias_f_lwz_end",
                    "int_alias_f_stw_end", "int_alias_f_lwz_endodd")
ALIAS_FORM_FAULT_ROWS = ("int_alias_f_lwzx_end", "int_alias_f_lwzux_end", "int_alias_f_stwux_end", "int_alias_f_stwu_end",
                         "int_alias_f_lwz_top")
ALIAS_IDS = (
    "alias_ram_size", "alias_pattern_a", "alias_pattern_b", "alias_pattern_c", "alias_cached_x00000a00",
    "alias_cached_x00000a04", "alias_cached_x00000a10", "alias_cached_x00000a20", "alias_cached_x017ffffc",
    "alias_main_r4", "alias_main_r6", "alias_main_r8", "alias_main_r10", "alias_main_mem_x00000a00",
    "alias_main_mem_x00000a04", "alias_main_mem_x00000a10", "alias_main_mem_x017ffffc", "alias_dr_r5", "alias_dr_r6",
    "alias_dr_mem_x00000a20", "alias_fault_lwz_e00000a02", "alias_fault_lhz_e00000a00", "alias_fault_sth_e00000a00",
    "alias_fault_stb_e00000a00", "alias_fault_lwz_e01800000", "alias_fault_stw_e01800000", "alias_fault_lwz_e017ffffe",
    "alias_fault_fetch_e00000a00", "alias_fault_legacy_lwz_e00000a00", "alias_fault_legacy_stw_e00000a00",
    "alias_idx_r4", "alias_idx_r6", "alias_idx_r9", "alias_idx_r11", "alias_idx_r13", "alias_idx_mem_x00000b00",
    "alias_idx_mem_x00000c00", "alias_idx_mem_x017ffffc", "alias_cached_x00000b00", "alias_cached_x00000c00",
    "alias_zero_r4", "alias_zero_mem_x00000000", "alias_cached_x00000000", "alias_fault_lwzx_e01800000",
    "alias_fault_lwzux_e01800000", "alias_fault_stwux_e01800000", "alias_fault_stwu_e01800000", "alias_fault_lwz_e7ffffffc",
    "alias_fault_lwzux_ra", "alias_fault_stwux_ra", "alias_fault_stwu_ra")


def alias_evaluate(p, row_name, interrupt_profile=True):
    """Run a row of the alias section under the rule: registers, byte memory by physical offset, MSR and the
    index of the first faulting word (None when no word faults). Supports only the forms the rows use. An update
    form writes RA only after its access succeeded."""
    regs = [0] * 32
    mem = {}
    msr = MSR_RESET_VALUE
    ops = {32: ("lwz", "d"), 36: ("stw", "d"), 37: ("stw", "u"), 40: ("lhz", "d"), 44: ("sth", "d"), 38: ("stb", "d")}
    indexed = {XO_LWZX: ("lwz", "x"), XO_LWZUX: ("lwz", "ux"), XO_STWUX: ("stw", "ux")}
    for index, word in enumerate(assemble_row(row_name)):
        op, rt, ra, imm = word >> 26, (word >> 21) & 31, (word >> 16) & 31, word & 0xFFFF
        simm = imm - 0x10000 if imm & 0x8000 else imm
        base = regs[ra] if ra else 0
        access = None
        if op == 14:
            regs[rt] = (base + simm) & M32
        elif op == 15:
            regs[rt] = (base + (simm << 16)) & M32
        elif op == 24:
            regs[ra] = regs[rt] | imm
        elif op == 31 and (word >> 1) & 0x3FF == XO_MTMSR:
            require(not mtmsr_refused(regs[rt]), "evaluator: refused mtmsr value")
            msr = mtmsr_store(regs[rt])
        elif op == 31 and (word >> 1) & 0x3FF == XO_MFMSR:
            regs[rt] = msr
        elif op == 31 and (word >> 1) & 0x3FF in indexed:
            kind, form = indexed[(word >> 1) & 0x3FF]
            require(form == "x" or ra != 0, "evaluator: update form with RA = 0")
            access = (kind, form, (base + regs[(word >> 11) & 31]) & M32)
        elif op in ops:
            kind, form = ops[op]
            require(form == "d" or ra != 0, "evaluator: update form with RA = 0")
            access = (kind, form, (base + simm) & M32)
        else:
            raise ValueError("evaluator: unsupported word 0x%08X" % word)
        if access is None:
            continue
        kind, form, ea = access
        width = ALIAS_WIDTH[kind]
        if ea < ALIAS_CACHED_BASE:
            if not alias_reaches(p.alias, kind, ea, interrupt_profile, form, bool(msr & MSR_VALUE["DR"])):
                return {"regs": regs, "mem": mem, "msr": msr, "fault": index}
            phys = ea
        else:
            phys = ea - ALIAS_CACHED_BASE
            if phys % width or phys + width > ALIAS_RAM_SIZE:
                return {"regs": regs, "mem": mem, "msr": msr, "fault": index}
        if kind.startswith("l"):
            regs[rt] = int.from_bytes(bytes(mem.get(phys + k, 0) for k in range(width)), "big")
        else:
            for k, byte in enumerate((regs[rt] & ((1 << (8 * width)) - 1)).to_bytes(width, "big")):
                mem[phys + k] = byte
        if form in ("ux", "u"):
            regs[ra] = ea
    return {"regs": regs, "mem": mem, "msr": msr, "fault": None}


def alias_mem_word(result, offset):
    return int.from_bytes(bytes(result["mem"].get(offset + k, 0) for k in range(4)), "big")


def alias_tag(identifier, p):
    """Value of one alias_ tag id, or None."""
    fixed = {"alias_ram_size": p.alias.ram_size, "alias_pattern_a": ALIAS_PATTERN_A, "alias_pattern_b": ALIAS_PATTERN_B,
             "alias_pattern_c": ALIAS_PATTERN_C}
    if identifier in fixed:
        return fixed[identifier]
    match = re.fullmatch(r"alias_cached_x([0-9a-f]{8})", identifier)
    if match:
        return ALIAS_CACHED_BASE + int(match[1], 16)
    match = re.fullmatch(r"alias_main_r(4|6|8|10)", identifier)
    if match:
        return alias_evaluate(p, "int_alias_main")["regs"][int(match[1])]
    match = re.fullmatch(r"alias_main_mem_x([0-9a-f]{8})", identifier)
    if match:
        return alias_mem_word(alias_evaluate(p, "int_alias_main"), int(match[1], 16))
    match = re.fullmatch(r"alias_dr_r(5|6)", identifier)
    if match:
        return alias_evaluate(p, "int_alias_dr")["regs"][int(match[1])]
    match = re.fullmatch(r"alias_dr_mem_x([0-9a-f]{8})", identifier)
    if match:
        return alias_mem_word(alias_evaluate(p, "int_alias_dr"), int(match[1], 16))
    rows = {"idx": "int_alias_idx_main", "zero": "int_alias_zero"}
    match = re.fullmatch(r"alias_(idx|zero)_r(4|6|9|11|13)", identifier)
    if match:
        return alias_evaluate(p, rows[match[1]])["regs"][int(match[2])]
    match = re.fullmatch(r"alias_(idx|zero)_mem_x([0-9a-f]{8})", identifier)
    if match:
        return alias_mem_word(alias_evaluate(p, rows[match[1]]), int(match[2], 16))
    match = re.fullmatch(r"alias_fault_(lwzux|stwux|stwu)_ra", identifier)
    if match:
        return alias_evaluate(p, "int_alias_f_%s_end" % match[1])["regs"][9]
    match = re.fullmatch(r"alias_fault_(legacy_)?(lwz|stw|lhz|sth|stb|fetch)(ux|x|u)?_e([0-9a-f]{8})", identifier)
    if match:
        return 0 if alias_reaches(p.alias, match[2], int(match[4], 16), interrupt_profile=match[1] is None,
                                  form=match[3] or "d") else 1
    return None


class Params:
    """Every rule the delivery model uses, replaceable by a mutant in the self-test."""

    def __init__(self, srr1_mask=SRR1_ENTRY_MASK, entry_clear=MSR_ENTRY_CLEAR, restore=RFI_RESTORE_MASK,
                 dec_cross_offset=1, external_first=True, alias=None, rfi_pc_mask=0xFFFFFFFC):
        self.alias = alias if alias is not None else AliasRule()
        self.rfi_pc_mask = rfi_pc_mask
        self.srr1_mask = srr1_mask
        self.entry_clear = entry_clear
        self.restore = restore
        self.dec_cross_offset = dec_cross_offset
        self.external_first = external_first


MODEL = Params()


# --- 3. Instruction encoders from the field layouts (A Appendix A, B instruction pages) -------------------

def d_form(op, rt, ra, imm):
    require(0 <= op < 64 and 0 <= rt < 32 and 0 <= ra < 32, "D-form field out of range")
    require(-0x8000 <= imm <= 0xFFFF, "D-form immediate out of range")
    return (op << 26) | (rt << 21) | (ra << 16) | (imm & 0xFFFF)


def x_form(op, rt, ra, rb, xo, rc=0):
    return (op << 26) | (rt << 21) | (ra << 16) | (rb << 11) | (xo << 1) | rc


def spr_field(number):
    """The SPR number is split into two 5-bit halves that are swapped in the instruction (A Table 2-48 note)."""
    require(0 <= number < 1024, "SPR number out of range")
    return ((number & 0x1F) << 5) | (number >> 5)


def xfx_spr(rt, number, xo):
    return (31 << 26) | (rt << 21) | (spr_field(number) << 11) | (xo << 1)


def xl_form(bo, bi, xo, lk=0):
    return (19 << 26) | (bo << 21) | (bi << 16) | (xo << 1) | lk


def bc_form(bo, bi, offset):
    """Conditional branch bc (A Appendix A), AA and LK zero; bdnz is BO 16."""
    require(offset % 4 == 0 and -(1 << 15) <= offset < (1 << 15), "conditional branch offset out of range")
    return (16 << 26) | (bo << 21) | (bi << 16) | (offset & 0xFFFC)


def b_form(offset, lk=0):
    require(offset % 4 == 0 and -(1 << 25) <= offset < (1 << 25), "branch offset out of range")
    return (18 << 26) | (offset & 0x03FFFFFC) | lk


# Primary opcodes and extended opcodes read from the opcode-sorted listing (A Table A-2).
OP_ADDI, OP_ADDIS, OP_ORI, OP_ORIS, OP_LWZ, OP_STW, OP_STWU = 14, 15, 24, 25, 32, 36, 37
OP_LHZ = 40                              # halfword load and zero (A Table A-2, B instruction page: primary opcode 40)
OP_STB = 38                              # byte store (A Table A-2, B instruction page: primary opcode 38)
OP_STH = 44                              # halfword store (A Table A-2, B instruction page: primary opcode 44)
XO_MFMSR, XO_MTMSR, XO_MFSPR, XO_MTSPR, XO_RFI, XO_ISYNC, XO_BCLR, XO_SYNC = 83, 146, 339, 467, 50, 150, 16, 598
XO_LWZX, XO_LWZUX, XO_STWUX = 23, 55, 183   # indexed word forms (A Table A-2: opcode 31 extended opcodes 23, 55, 183)


def reg(text):
    match = re.fullmatch(r"r([0-9]|[12][0-9]|3[01])", text.strip())
    require(match is not None, "bad register: " + text)
    return int(match[1])


def number(text):
    return int(text.strip(), 0)


def sprn(text):
    text = text.strip().lower()
    return SPR[text] if text in SPR else number(text)


def disp(text):
    match = re.fullmatch(r"\s*(-?(?:0[xX][0-9A-Fa-f]+|[0-9]+))\s*\(\s*(r[0-9]+)\s*\)\s*", text)
    require(match is not None, "bad displacement operand: " + text)
    return number(match[1]), reg(match[2])


def asm(line):
    """Assemble one mnemonic line with the encoders above."""
    parts = line.strip().split(None, 1)
    mnem = parts[0].lower()
    ops = [o for o in re.split(r",(?![^()]*\))", parts[1])] if len(parts) > 1 else []
    n = len(ops)
    if mnem == "nop" and n == 0:
        return d_form(OP_ORI, 0, 0, 0)
    if mnem == "li" and n == 2:
        return d_form(OP_ADDI, reg(ops[0]), 0, number(ops[1]))
    if mnem == "lis" and n == 2:
        return d_form(OP_ADDIS, reg(ops[0]), 0, number(ops[1]))
    if mnem in ("addi", "addis") and n == 3:
        return d_form(OP_ADDI if mnem == "addi" else OP_ADDIS, reg(ops[0]), reg(ops[1]), number(ops[2]))
    if mnem in ("ori", "oris") and n == 3:
        return d_form(OP_ORI if mnem == "ori" else OP_ORIS, reg(ops[1]), reg(ops[0]), number(ops[2]))
    if mnem in ("lwz", "stw", "stwu", "sth", "lhz", "stb") and n == 2:
        d, ra = disp(ops[1])
        return d_form({"lwz": OP_LWZ, "stw": OP_STW, "stwu": OP_STWU, "sth": OP_STH, "lhz": OP_LHZ, "stb": OP_STB}[mnem], reg(ops[0]), ra, d)
    if mnem in ("lwzx", "lwzux", "stwux") and n == 3:
        return x_form(31, reg(ops[0]), reg(ops[1]), reg(ops[2]), {"lwzx": XO_LWZX, "lwzux": XO_LWZUX, "stwux": XO_STWUX}[mnem])
    if mnem in ("b", "bl") and n == 1:
        return b_form(number(ops[0]), 1 if mnem == "bl" else 0)
    if mnem == "bdnz" and n == 1:
        return bc_form(16, 0, number(ops[0]))
    if mnem == "blr" and n == 0:
        return xl_form(20, 0, XO_BCLR)
    if mnem == "rfi" and n == 0:
        return xl_form(0, 0, XO_RFI)
    if mnem == "sc" and n == 0:
        return (17 << 26) | 2          # primary opcode 17, the SC bit (A Appendix A, B instruction page)
    if mnem == "isync" and n == 0:
        return xl_form(0, 0, XO_ISYNC)
    if mnem == "sync" and n == 0:
        return x_form(31, 0, 0, 0, XO_SYNC)
    if mnem == "mfmsr" and n == 1:
        return x_form(31, reg(ops[0]), 0, 0, XO_MFMSR)
    if mnem == "mtmsr" and n == 1:
        return x_form(31, reg(ops[0]), 0, 0, XO_MTMSR)
    if mnem == "mfspr" and n == 2:
        return xfx_spr(reg(ops[0]), sprn(ops[1]), XO_MFSPR)
    if mnem == "mtspr" and n == 2:
        return xfx_spr(reg(ops[1]), sprn(ops[0]), XO_MTSPR)
    simple = {"mflr": ("mfspr", "lr"), "mfctr": ("mfspr", "ctr"), "mfdec": ("mfspr", "dec"),
              "mfsrr0": ("mfspr", "srr0"), "mfsrr1": ("mfspr", "srr1")}
    if mnem in simple and n == 1:
        return xfx_spr(reg(ops[0]), SPR[simple[mnem][1]], XO_MFSPR)
    simple = {"mtlr": "lr", "mtctr": "ctr", "mtdec": "dec", "mtsrr0": "srr0", "mtsrr1": "srr1"}
    if mnem in simple and n == 1:
        return xfx_spr(reg(ops[0]), SPR[simple[mnem]], XO_MTSPR)
    raise ValueError("cannot assemble: " + line)


# Guest word rows: name -> mnemonic list. Registers r3 and r4 carry values, r5 and r6 count.
ROWS = {
    # tracer: load EE, set it, three marker increments; handler: one increment then rfi
    "int_tracer_main": ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "addi r5,r5,1", "addi r5,r5,1",
                        "addi r5,r5,1", "nop", "nop"],
    "int_tracer_handler": ["addi r6,r6,1", "rfi"],
    "int_msr_roundtrip": ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "mfmsr r4", "li r3,0", "mtmsr r3",
                          "mfmsr r5", "nop"],
    "int_srr_roundtrip": ["li r3,0x1234", "mtsrr0 r3", "mfsrr0 r4", "mtsrr1 r3", "mfsrr1 r5", "nop"],
    "int_dec_write": ["li r3,0", "mtdec r3", "mfdec r4", "nop", "nop", "nop", "mfdec r5", "nop"],
    "int_dec_write_ten": ["li r3,10", "mtdec r3", "nop", "nop", "nop", "nop", "nop", "nop"],
    # guest-realistic decrementer program (stage 20): EE set by the first three words, then r3 loaded with zero
    # and written to DEC by the mtspr at word 4, then no-ops; the handler at the 0x900 vector is one addition
    # and an rfi.
    "int_dec_main": ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "li r3,0", "mtdec r3", "nop", "nop", "nop",
                     "nop", "nop", "nop"],
    "int_dec_handler": ["addi r6,r6,1", "rfi"],
    # stage 19c (plan 20-03): a request latched with EE clear (DEC zero written at index 2, crossing at fetch 4), a
    # large positive write at index 8, then EE set at index 11; the handler of int_dec_handler runs at index 12 and 13.
    "int_dec_latch_main": ["lis r3,0", "ori r3,r3,0", "mtdec r3", "nop", "nop", "nop", "lis r3,0x7fff",
                           "ori r3,r3,0xffff", "mtdec r3", "lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "nop", "nop",
                           "nop", "nop"],
    # the sign bit set: the write at index 2 is refused
    "int_dec_sign_main": ["lis r3,0x8000", "ori r3,r3,0", "mtdec r3", "nop", "nop", "nop"],
    # plan 20-04: register r7 holds the hardware base, the PI mask is set to the VI bit, DI0 is programmed (HCT 1 then enable and
    # VCT 2: half-line 2, tick 30,888), EE is set at index 9 and the main program spins at word 10; the handler reads the PI
    # cause, acknowledges at the source by storing DI0 high with the status bit clear and the enable kept, and returns.
    "int_vi_main": ["lis r7,0xCC00", "li r3,0x100", "stw r3,0x3004(r7)", "li r4,1", "sth r4,0x2032(r7)", "li r4,0x1002",
                    "sth r4,0x2030(r7)", "lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "b 0"],
    "int_vi_handler": ["lwz r8,0x3000(r7)", "li r9,0x1002", "sth r9,0x2030(r7)", "rfi"],
    # plan 20-04, SI: r7 is the hardware base, the PI mask is the SI bit, r3 is the SICOMCSR word 0x40030801 (transfer-complete
    # mask bit 30, out length 3, in length 8, channel 0, TSTART) and EE is set at index 7; the store at index 8 starts the
    # transfer on a port with no pad, which completes inside the store and sets TCINT; the first fetch after it enters. The
    # handler reads the PI cause, acknowledges at the source by storing the word 0xC0000000 (TCINT write-1-clear, the mask kept,
    # no TSTART) and returns to the spin at word 9.
    "int_si_main": ["lis r7,0xCC00", "li r3,8", "stw r3,0x3004(r7)", "lis r3,0x4003", "ori r3,r3,0x0801", "lis r4,0",
                    "ori r4,r4,0x8000", "mtmsr r4", "stw r3,0x6434(r7)", "b 0"],
    "int_si_handler": ["lwz r8,0x3000(r7)", "lis r9,0xC000", "stw r9,0x6434(r7)", "rfi"],
    # plan 20-05: r7 is the hardware base; store 1, 0xFFFE and 0xFFFF as halfwords to VI offset 0x6C and load it back after each
    # (readbacks into r8, r9 and r10: 1, 0, 1 by the bit-0 mask).
    "int_vi6c_main": ["lis r7,0xCC00", "li r3,1", "sth r3,0x206C(r7)", "lhz r8,0x206C(r7)", "li r3,0xFFFE",
                      "sth r3,0x206C(r7)", "lhz r9,0x206C(r7)", "li r3,0xFFFF", "sth r3,0x206C(r7)", "lhz r10,0x206C(r7)",
                      "nop"],
    "int_rfi_only": ["rfi"],
    "int_refuse_pr": ["lis r3,0", "ori r3,r3,0x4000", "mtmsr r3"],
    # stage 19d programs: the first three words set EE (see the delivery-rule scenarios)
    "int_dlv_ee_gate": ["lis r3,0", "ori r3,r3,0x8000", "nop", "mtmsr r3", "nop", "nop"],
    "int_dlv_ee_clear": ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "li r3,0", "mtmsr r3", "nop", "nop", "nop"],
    "int_dlv_srr0_b": ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "b 0x34"],
    "int_dlv_srr0_bdnz": ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "li r4,2", "mtctr r4", "bdnz 0x2c"],
    "int_dlv_srr0_blr": ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "lis r4,0x8000", "ori r4,r4,0x3140", "mtlr r4",
                         "blr"],
    "int_dlv_main_ee": ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "nop", "nop", "nop"],
    "int_dlv_handler_nops": ["nop", "nop"],
    "int_dlv_handler_rfi": ["rfi"],
    "int_dlv_handler_clear": ["li r4,0", "mtsrr1 r4", "rfi"],
    # stage 19s: EE set, then a branch to itself so the main program can run for thousands of instructions
    "int_split_main": ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "b 0"],
}

ROWS.update(ALIAS_ROWS)


def assemble_row(name):
    return [asm(line) for line in ROWS[name]]


# --- 4. Pure delivery functions (A 4.3.2 and Table 4-6, B Table 6-12 and Table 6-17) ----------------------

def mtmsr_refused(value):
    """Project-defined: a value with any refused bit set is refused before any mutation."""
    return value & MSR_REFUSED != 0


def mtmsr_store(value):
    """Project-defined: reserved bits read as zero, so only behavior and stored-inert bits are kept."""
    return value & MSR_STORABLE


def entry(p, msr, srr0_next, vector_offset):
    """Exception entry: SRR0 is the next instruction, SRR1 is MSR under the entry mask, MSR is cleared under
    the clear mask with LE copied from ILE, and the vector is the cached alias plus the offset."""
    srr1 = msr & p.srr1_mask
    after = msr & ~p.entry_clear & M32
    if msr & MSR_VALUE["ILE"]:
        after |= MSR_VALUE["LE"]
    return {"srr0": srr0_next & M32, "srr1": srr1, "msr": after, "vector": VECTOR_BASE + vector_offset}


def rfi_refused(srr1):
    """Project-defined: SRR1 with any refused bit set is refused before any mutation."""
    return srr1 & MSR_REFUSED != 0


def rfi(p, msr, srr0, srr1):
    """MSR bits in the restore mask come from SRR1; the next pc is SRR0 with the two low bits cleared."""
    return {"msr": (msr & ~p.restore & M32) | (srr1 & p.restore), "pc": srr0 & p.rfi_pc_mask}


def delivery(p, msr, line, dec_pending):
    """Which vector offset is taken before the next fetch, or None (EE set, external before decrementer)."""
    if not msr & EE:
        return None
    if p.external_first:
        if line:
            return OFFSET_EXT
        if dec_pending:
            return OFFSET_DEC
    else:
        if dec_pending:
            return OFFSET_DEC
        if line:
            return OFFSET_EXT
    return None


def tb_at(retired):
    """Time base before the fetch of instruction index `retired` (model clock, never hardware cycles)."""
    return retired * TICKS_PER_RETIRED // TICKS_PER_TB


# --- 5. Decrementer: brute force per time-base tick, closed form, cross-check ----------------------------

def dec_refused(value):
    """Project-defined deviation: a write with the sign bit set would signal a request by itself (B 2.3.13.1)
    and is refused before any mutation."""
    return value & DEC_SIGN_BIT != 0


def dec_brute_first_pending(value, index, horizon, start_tb=None):
    """Smallest fetch index n in (index, horizon] before which the latched request is set, or None. The
    register counts down one per time-base tick from the time base before the writing instruction, and a
    request is signaled whenever bit 0 changes from 0 to 1 (B 2.3.13.1)."""
    anchor = tb_at(index) if start_tb is None else start_tb
    dec = value
    simulated = anchor
    for n in range(index + 1, horizon + 1):
        target = tb_at(n)
        while simulated < target:
            previous = dec
            dec = (dec - 1) & M32
            simulated += 1
            if previous >> 31 == 0 and dec >> 31 == 1:
                return n
    return None


def dec_closed_first_pending(p, value, index, horizon):
    """Closed form of the same first index: the crossing happens at time base anchor + value + 1; the first
    fetch whose time base has reached it is the ceiling of 12 x crossing / 3."""
    crossing = tb_at(index) + value + p.dec_cross_offset
    n = -(-(TICKS_PER_TB * crossing) // TICKS_PER_RETIRED)
    return n if n <= horizon else None


def dec_brute_read(value, index, at):
    dec = value
    for _ in range(tb_at(index), tb_at(at)):
        dec = (dec - 1) & M32
    return dec


def dec_closed_read(value, index, at):
    return (value - (tb_at(at) - tb_at(index))) & M32


def dec_epoch_state(tb, width=32):
    """Independent epoch walk of the decrementer from the all-ones reset (anchored at time base 0), in Python
    big integers and one crossing at a time (no shift or mask trick): the register passes from 0 to all ones, bit 0
    changing 0 to 1 (B 2.3.13.1), at time base anchor + value + 1; at that crossing the width-bit counter has
    wrapped to all ones, so the next crossing is exactly 2**width counts later. Returns (anchor, pending,
    next_crossing, read at tb): anchor is the last crossing at or before tb (0 when none), pending is 1 when any
    crossing happened (one latched request however many), next_crossing is the first crossing after tb."""
    top = (1 << width) - 1
    anchor, value, pending = 0, top, 0
    while tb >= anchor + value + 1:
        pending = 1
        anchor = anchor + value + 1
        value = top
    return anchor, pending, anchor + value + 1, (value - (tb - anchor)) % (1 << width)


def dec_epoch_brute(tb, width):
    """Per-tick simulation of a width-bit counter that resets to all ones at time base 0, counts down one per time
    base tick and records every 0 to all-ones step; the same four outputs as dec_epoch_state (cross-check, small
    widths only)."""
    top = (1 << width) - 1
    dec, anchor, pending = top, 0, 0
    for now in range(1, tb + 1):
        previous = dec
        dec = (dec - 1) & top
        if previous >> (width - 1) == 0 and dec >> (width - 1) == 1:
            pending, anchor = 1, now
    read, nxt, ahead = dec, 0, dec
    for now in range(tb + 1, tb + (1 << width) + 2):  # the first later 0 to all-ones step
        previous = ahead
        ahead = (ahead - 1) & top
        if previous >> (width - 1) == 0 and ahead >> (width - 1) == 1:
            nxt = now
            break
    return anchor, pending, nxt, read


class Lcg:
    """A fixed 64-bit linear congruential generator (the MMIX constants), so seeds replay identically."""

    def __init__(self, seed):
        self.state = seed & 0xFFFFFFFFFFFFFFFF

    def next(self):
        self.state = (self.state * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
        return self.state >> 17

    def below(self, bound):
        return self.next() % bound


HORIZON = 1600
DEC_TABLE = (0, 1, 2, 3, 4, 5, 11, 0x7FFFFFFF)
DEC_REFUSED_TABLE = (0x80000000, 0xFFFFFFFF)
DEC_INDEXES = (0, 1, 2, 3, 4, 7)
DEC_SEED = 0x19050019


def dec_agreement(p, value, index):
    if dec_refused(value):
        return True
    return dec_brute_first_pending(value, index, HORIZON) == dec_closed_first_pending(p, value, index, HORIZON)


def dec_random_failures(p, count=2000, seed=DEC_SEED):
    rng = Lcg(seed)
    bad = 0
    for _ in range(count):
        index = rng.below(41)
        pick = rng.below(10)
        value = rng.below(300) if pick < 8 else rng.below(0x80000000)
        if not dec_agreement(p, value, index):
            bad += 1
        at = index + 1 + rng.below(300)
        if dec_brute_read(value, index, at) != dec_closed_read(value, index, at):
            bad += 1
    return bad


# --- 7. Scenario catalog with an event-level evaluator ---------------------------------------------------
# Events: ("line", n, level) set by the host at the fetch point n before delivery; the others belong to the
# instruction with retired index n: ("mtmsr", n, value) ("mtdec", n, value) ("mtsrr0", n, v) ("mtsrr1", n, v)
# ("rfi", n). A handler's first instruction has the index of the fetch point that entered it.
PC0 = 0x80003100


def span(kind, first, last):
    return [(kind, n) for n in range(first, last + 1)]


SCENARIOS = {
    "tracer": {"budget": 6, "events": [("mtmsr", 2, 0x8000), ("line", 3, 1), ("line", 4, 0), ("rfi", 4)]},
    "ee_gate": {"budget": 6, "events": [("line", 0, 1), ("mtmsr", 3, 0x8000)]},
    "enable_pending": {"budget": 2, "events": [("line", 0, 1), ("mtmsr", 0, 0x8000)]},
    "entry_line": {"budget": 3, "events": [("mtmsr", 0, 0x8000), ("line", 2, 1)]},
    "reentry": {"budget": 4, "events": [("mtmsr", 0, 0x8000), ("line", 0, 1)] + span("rfi", 1, 3)},
    "storm": {"budget": 64, "events": [("mtmsr", 0, 0x8000), ("line", 0, 1)] + span("rfi", 1, 63)},
    "dec_ext_priority": {"budget": 7, "events": [("mtdec", 0, 0), ("mtmsr", 1, 0x8000), ("line", 4, 1),
                                                 ("rfi", 4), ("line", 5, 0), ("rfi", 5)]},
    # Guest-realistic: EE stored at index 2, DEC written with zero at index 4 (the mtspr is word 4 of int_dec_main,
    # because r3 must be loaded first), handler addi at 8 and its rfi at 9, then the main program resumes.
    "dec_tracer": {"budget": 11, "events": [("mtmsr", 2, 0x8000), ("mtdec", 4, 0), ("rfi", 9)], "probes": (11,)},
    "dec_cut": {"budget": 5, "events": [("mtmsr", 0, 0x8000), ("mtdec", 2, 0)]},
    # Plan 20-03, guest level. dec_latch: DEC zero written at 2 latches at fetch 4 with EE clear, a large positive write
    # at 8 does not cancel it, EE is set at 11, the one request enters before fetch 12, the handler's addi is index 12 and
    # its rfi index 13, the rfi restores EE and nothing re-enters.
    # Probes after 6 retired (latched with EE clear) and after 12 retired (EE set, the entry not yet taken).
    "dec_latch": {"budget": 16, "events": [("mtdec", 2, 0), ("mtdec", 8, 0x7FFFFFFF), ("mtmsr", 11, 0x8000), ("rfi", 13)],
                  "probes": (6, 12)},
    # dec_prio_guest: the dec_tracer program (EE at 2, DEC zero at 4, deadline fetch 8) with the external line raised at
    # fetch 8 (external first, DEC stays latched), dropped at 9, the rfi at 9 restores EE; the line is raised again at 10
    # (external goes first again), dropped at 11, the rfi at 11 restores EE and the held request enters before fetch 12.
    "dec_prio_guest": {"budget": 16, "events": [("mtmsr", 2, 0x8000), ("mtdec", 4, 0), ("line", 8, 1), ("line", 9, 0),
                                                ("rfi", 9), ("line", 10, 1), ("line", 11, 0), ("rfi", 11), ("rfi", 13)]},
    # dec_sign_refused: the write of 0x80000000 at index 2 stops the run unchanged at that instruction.
    "dec_sign_refused": {"budget": 6, "events": [("mtdec", 2, 0x80000000)]},
    "refuse_mtmsr": {"budget": 4, "events": [("mtmsr", 0, 0x4000)]},
    "refuse_rfi": {"budget": 4, "events": [("mtsrr1", 0, 0x4000), ("rfi", 1)]},
}

# Delivery-rule scenarios of stage 19d. The first three instructions of a guest program load EE into r3 and
# store it (indices 0 and 1 build the value, index 2 is the mtmsr), because a guest cannot start with a loaded
# register; the earlier catalog entries that put the mtmsr at index 0 describe the model alone. A ("jump", n, t)
# event is a taken branch (b, a taken bdnz or blr) at index n whose next pc is the absolute address t.
SCENARIOS.update({
    # EE set at 2, cleared again at 4 while the line stays low, then the line is raised at 6: never delivered.
    "ee_clear": {"budget": 8, "events": [("mtmsr", 2, EE), ("mtmsr", 4, 0), ("line", 6, 1)]},
    # The request is dropped at 2, before EE is set at 3: it vanishes undelivered (a level, not a latch).
    "ee_vanish": {"budget": 6, "events": [("line", 0, 1), ("line", 2, 0), ("mtmsr", 3, EE)]},
    "srr0_b": {"budget": 6, "events": [("mtmsr", 2, EE), ("jump", 3, PC0 + 0x40), ("line", 4, 1)]},
    "srr0_bdnz": {"budget": 8, "events": [("mtmsr", 2, EE), ("jump", 5, PC0 + 0x40), ("line", 6, 1)]},
    "srr0_blr": {"budget": 9, "events": [("mtmsr", 2, EE), ("jump", 6, PC0 + 0x40), ("line", 7, 1)]},
    # Level held from the start; the handler is one rfi, so every fetch point after the mtmsr enters.
    "storm3": {"budget": 64, "events": [("mtmsr", 2, EE), ("line", 0, 1)] + span("rfi", 3, 63)},
    "reentry3": {"budget": 7, "events": [("mtmsr", 2, EE), ("line", 0, 1)] + span("rfi", 3, 6)},
    # The handler content is zero memory: the model keeps going (index 3 is the instruction at the vector).
    "vfault": {"budget": 4, "events": [("mtmsr", 2, EE), ("line", 0, 1)]},
    # Handler: li r4,0 at 3, mtsrr1 r4 at 4, rfi at 5; SRR1 is zero so EE stays clear with the line still asserted.
    "rfi_clear": {"budget": 8, "events": [("mtmsr", 2, EE), ("line", 3, 1), ("mtsrr1", 4, 0), ("rfi", 5)]},
})
# One scenario per MSR value that reaches entry: EE alone, each stored-inert bit with EE (EE is needed to deliver),
# and every storable bit together.
for _name in CLASS_INERT:
    SCENARIOS["emask_" + _name.lower()] = {"budget": 5, "events": [("mtmsr", 2, EE | MSR_VALUE[_name]), ("line", 3, 1)]}
SCENARIOS["emask_ee"] = {"budget": 5, "events": [("mtmsr", 2, EE), ("line", 3, 1)]}
SCENARIOS["emask_all"] = {"budget": 5, "events": [("mtmsr", 2, MSR_STORABLE), ("line", 3, 1)]}


# Stage 19s scenarios (program int_split_main with the tracer handler: addi r6 then rfi, so a held line alternates
# handler addi and rfi). split_boundary raises the line at an index chosen so that the instruction whose end tick
# reaches the first VI boundary is a handler rfi, and drops it two instructions-pairs after the boundary; the main
# loop is a taken branch to itself (index n is a jump to the same address).
SPLIT_RAISE = 5102
SPLIT_DROP = 5152
SPLIT_BUDGET = 5160
SCENARIOS["split_boundary"] = {"budget": SPLIT_BUDGET, "events": (
    [("mtmsr", 2, EE)] + [("jump", n, PC0 + 12) for n in range(3, SPLIT_RAISE)] +
    [("line", SPLIT_RAISE, 1), ("line", SPLIT_DROP, 0)] + [("rfi", n) for n in range(SPLIT_RAISE + 1, SPLIT_DROP, 2)] +
    [("jump", n, PC0 + 12) for n in range(SPLIT_DROP, SPLIT_BUDGET)])}
# The unacknowledged-source storm: the line is held for ever and the handler is one rfi, across the first boundary.
SCENARIOS["split_storm"] = {"budget": 8192, "events": [("mtmsr", 2, EE), ("line", 0, 1)] + span("rfi", 3, 8191)}


# Plan 20-04, vi_tracer (program int_vi_main, handler int_vi_handler): EE is stored at index 9, then the main program spins
# (a taken branch to word 10). The DI0 status is set at tick 30,888, so the line rises at the fetch index derived from the
# profile document; the handler is a load of the PI cause (index RAISE), li, the acknowledging store (index RAISE + 2) and
# rfi (index RAISE + 3). The line falls at the fetch after the store, the rfi restores EE and nothing re-enters.
VI_TR_RAISE = vi_di_first_fetch(2, 1)
VI_TR_ACK = VI_TR_RAISE + 3
VI_TR_BUDGET = VI_TR_ACK + 5
VI_TR_SPIN = PC0 + 40
# Probes: at the entry point (line asserted, EE set), inside the handler after its load of the cause (line asserted, EE clear
# from the entry) and at the end. The PI mask the guest stored at index 2 is the VI bit.
SCENARIOS["vi_tracer"] = {"budget": VI_TR_BUDGET, "source": (1, 0), "mask": PI_VI_BIT,
                          "probes": (VI_TR_RAISE, VI_TR_RAISE + 1, VI_TR_BUDGET), "events": (
    [("mtmsr", 9, EE)] + [("jump", n, VI_TR_SPIN) for n in range(10, VI_TR_RAISE)] +
    [("line", VI_TR_RAISE, 1), ("line", VI_TR_ACK, 0), ("rfi", VI_TR_ACK)] +
    [("jump", n, VI_TR_SPIN) for n in range(VI_TR_ACK + 1, VI_TR_BUDGET)])}


# Plan 20-04, si_tracer (program int_si_main, handler int_si_handler): EE is stored at index 7 and the SICOMCSR store of index
# 8 starts and completes the transfer, so the line rises at the first fetch after it (index 9). The handler's load of the
# cause is index 9, the acknowledging store index 11 and its rfi index 12; the line falls at the fetch after the store; the rfi
# restores EE and returns to the spin at word 9 (nothing re-enters).
SI_TR_RAISE = si_tcint_first_fetch(8)
SI_TR_ACK = SI_TR_RAISE + 3
SI_TR_BUDGET = SI_TR_ACK + 5
SI_TR_SPIN = PC0 + 36
SCENARIOS["si_tracer"] = {"budget": SI_TR_BUDGET, "source": (0, 1), "events": (
    [("mtmsr", 7, EE), ("line", SI_TR_RAISE, 1), ("line", SI_TR_ACK, 0), ("rfi", SI_TR_ACK)] +
    [("jump", n, SI_TR_SPIN) for n in range(SI_TR_ACK + 1, SI_TR_BUDGET)])}


# --- Plan 20-06: device-line and split scenarios (stage 20l) and the consumer scenarios of stage 20n -------------------------------
# Programs are oracle rows (hand-assembled below). r7 is the hardware base 0xCC000000: the PI cause is 0x3000(r7), the PI mask 0x3004(r7), DIk high
# 0x2030 + 4k(r7), DIk low 0x2032 + 4k(r7), VTR 0x2000(r7), HTR0 low 0x2006(r7), VI 0x6C 0x206C(r7), SI OUTBUF0 0x6400(r7), INBUFH0 0x6404(r7), INBUFL0
# 0x6408(r7), SIPOLL 0x6430(r7), SICOMCSR 0x6434(r7). Every raise, entry and acknowledge index below comes from the schedule closed forms above or from the
# handler layout; nothing is typed in. A DI high store keeps the enable bit 12 and clears the status unless bit 15 is set (VI document), so the store that
# enables a source whose status is already set uses 0x9000 | VCT.
# Reset state of the four DI registers (VI profile document register table, two-source): DI0 high 0x1107 and low 0x01AE (enable set, line 263, column 430),
# DI1 high 0x1001 and low 0x0001 (enable set, line 1, column 1), DI2 and DI3 all zero. A guest that never programs a source sees its status rise at the
# closed-form tick of its reset target (label vi_di_reset_enables).
VI_DI_RESET_ENABLE = (1, 1, 0, 0)
VI_DI_RESET_VCT = (263, 1, 0, 0)
VI_DI_RESET_HCT = (430, 1, 0, 0)
HW_DI_HIGH = tuple(0x2030 + 4 * k for k in range(4))
HW_DI_LOW = tuple(0x2032 + 4 * k for k in range(4))
SPIN_MAIN_WORD = {}                                                   # row name -> word index of its final branch-to-self
HANDLER_BDNZ_PC = VECTOR_BASE + OFFSET_EXT + 12                       # the delay loop of int_lines_or_handler is its word 3


def _vi_setup(k, vct, hct=1, mask="li r3,0x100"):
    return ["lis r7,0xCC00", mask, "stw r3,0x3004(r7)", "li r4,%d" % hct, "sth r4,0x%X(r7)" % HW_DI_LOW[k],
            "li r4,0x%X" % (DI_ENABLE_BIT | vct), "sth r4,0x%X(r7)" % HW_DI_HIGH[k]]


_EE_WORDS = ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3"]
for _k, _vct in enumerate((2, 3, 4, 5)):                              # DI0 to DI3 alone: half-lines 2, 4, 6 and 8 at HCT 1
    ROWS["int_lines_di%d_main" % _k] = _vi_setup(_k, _vct) + _EE_WORDS + ["b 0"]
    ROWS["int_lines_di%d_handler" % _k] = ["lwz r8,0x3000(r7)", "li r9,0x%X" % (DI_ENABLE_BIT | _vct), "sth r9,0x%X(r7)" % HW_DI_HIGH[_k], "rfi"]
# two sources: DI0 (VCT 2, HCT 1: half-line 2) and DI1 (VCT 2, HCT 430: half-line 3); the handler waits 6,000 instructions (more than the 5,148 that
# separate the two raises), acknowledges DI0 (the line stays up through DI1), then DI1
ROWS["int_lines_or_main"] = (["lis r7,0xCC00", "li r3,0x100", "stw r3,0x3004(r7)", "li r4,1", "sth r4,0x2032(r7)", "li r4,430", "sth r4,0x2036(r7)",
                              "li r4,0x1002", "sth r4,0x2030(r7)", "sth r4,0x2034(r7)"] + _EE_WORDS + ["b 0"])
ROWS["int_lines_or_handler"] = ["lwz r8,0x3000(r7)", "li r4,6000", "mtctr r4", "bdnz 0", "li r9,0x1002", "sth r9,0x2030(r7)", "sth r9,0x2034(r7)", "rfi"]
# a source whose enable is clear: DI0 programmed for VCT 2 with the enable clear, EE set, a 12,000-instruction delay, a read of DI0 high (status readable), then
# the enabling store 0x9002 (bit 15 set keeps the status)
ROWS["int_lines_disabled_main"] = (_vi_setup(0, 2)[:5] + ["li r4,2", "sth r4,0x2030(r7)"] + _EE_WORDS + ["li r4,12000", "mtctr r4", "bdnz 0", "lhz r10,0x2030(r7)",
                                    "li r4,0x9002", "sth r4,0x2030(r7)", "b 0"])
# EE clear while the source asserts, then set after a 12,000-instruction delay
ROWS["int_lines_ee_main"] = _vi_setup(0, 2) + ["li r4,12000", "mtctr r4", "bdnz 0"] + _EE_WORDS + ["b 0"]
ROWS["int_lines_maskzero_main"] = _vi_setup(0, 2, mask="li r3,0") + _EE_WORDS + ["b 0"]
ROWS["int_lines_reentry_main"] = _vi_setup(0, 2) + _EE_WORDS + ["b 0"]
ROWS["int_lines_handler_noack"] = ["lwz r8,0x3000(r7)", "addi r6,r6,1", "rfi"]
ROWS["int_lines_handler_vi_ack"] = ["lwz r8,0x3000(r7)", "addi r6,r6,1", "li r9,0x1002", "sth r9,0x2030(r7)", "rfi"]
# the 0x6C no-timing-effect pair: the same program with the three register-access words replaced by three no-ops
ROWS["int_lines_6c_access_main"] = _vi_setup(0, 2) + ["li r3,1", "sth r3,0x206C(r7)", "lhz r8,0x206C(r7)"] + _EE_WORDS + ["b 0"]
ROWS["int_lines_6c_noop_main"] = _vi_setup(0, 2) + ["nop", "nop", "nop"] + _EE_WORDS + ["b 0"]
# SI: transfer complete with the mask bit clear (SICOMCSR word 0x00030801) is int_si_main with word 3 changed
ROWS["int_lines_si_nomask_main"] = list(ROWS["int_si_main"])
ROWS["int_lines_si_nomask_main"][3] = "lis r3,0x0003"
# SI read status: OUTBUF0 holds command 0x40 with mode 3 (0x00400300), SIPOLL is 0x00F602F0, SICOMCSR holds only the read-status mask bit 27 (0x08000000)
# or, in the mask-off variant, zero; EE is set and the main program spins; the handler reads the cause, INBUFH (clears RDST) and INBUFL (releases the lock)
_SI_POLL_SETUP = ["lis r7,0xCC00", "li r3,8", "stw r3,0x3004(r7)", "lis r3,0x0040", "ori r3,r3,0x0300", "stw r3,0x6400(r7)", "lis r3,0x00F6", "ori r3,r3,0x02F0",
                  "stw r3,0x6430(r7)"]
ROWS["int_lines_si_poll_main"] = _SI_POLL_SETUP + ["lis r3,0x0800", "stw r3,0x6434(r7)"] + _EE_WORDS + ["b 0"]
ROWS["int_lines_si_poll_nomask_main"] = _SI_POLL_SETUP + ["lis r3,0", "stw r3,0x6434(r7)"] + _EE_WORDS + ["b 0"]
ROWS["int_lines_si_poll_handler"] = ["lwz r8,0x3000(r7)", "lwz r9,0x6404(r7)", "lwz r10,0x6408(r7)", "rfi"]
# split scenarios: two sources (DI0 and DI1), the handler acknowledges both, one clock jump between the raises
ROWS["int_lines_split_nominal_main"] = (["lis r7,0xCC00", "li r3,0x100", "stw r3,0x3004(r7)", "li r4,1", "sth r4,0x2032(r7)", "sth r4,0x2036(r7)", "li r4,0x1002",
                                         "sth r4,0x2030(r7)", "li r4,0x1003", "sth r4,0x2034(r7)"] + _EE_WORDS + ["b 0"])
ROWS["int_lines_split_nominal_handler"] = ["lwz r8,0x3000(r7)", "addi r6,r6,1", "li r9,0x1002", "sth r9,0x2030(r7)", "li r9,0x1003", "sth r9,0x2034(r7)", "rfi"]
# reprogrammed: VTR 0x0046 (equalization 6, active lines 4: fields of 53 half-lines) and HTR0 low 342 are stored during field 0 and apply from field 1; DI0 targets
# VCT 264 (frame half-line 526, position 1 of field 1) and DI1 VCT 265 (528, position 3)
ROWS["int_lines_split_reprog_main"] = (["lis r7,0xCC00", "li r3,0x100", "stw r3,0x3004(r7)", "li r4,0x46", "sth r4,0x2000(r7)", "li r4,342", "sth r4,0x2006(r7)",
                                        "li r4,1", "sth r4,0x2032(r7)", "sth r4,0x2036(r7)", "li r4,0x1108", "sth r4,0x2030(r7)", "li r4,0x1109",
                                        "sth r4,0x2034(r7)"] + _EE_WORDS + ["b 0"])
ROWS["int_lines_split_reprog_handler"] = ["lwz r8,0x3000(r7)", "addi r6,r6,1", "li r9,0x1108", "sth r9,0x2030(r7)", "li r9,0x1109", "sth r9,0x2034(r7)", "rfi"]


def _spin_pc(row_name):
    return PC0 + 4 * (len(ROWS[row_name]) - 1)


def _vi_single(k, vct):
    """One DI source alone: PI mask is the VI bit, EE at index 9, spin at word 10; the handler is load, li, acknowledging store, rfi."""
    raise_ = vi_di_raise_fetches(vct, 1, VI_NOMINAL, 1)[0]
    ack = raise_ + 3
    budget = ack + 5
    spin = _spin_pc("int_lines_di%d_main" % k)
    return {"budget": budget, "devices": True, "probes": (raise_, raise_ + 1, budget), "events": [
        ("dev_pimask", 2, PI_VI_BIT), ("dev_di_store", 6, k, DI_ENABLE_BIT | vct), ("mtmsr", 9, EE), ("spin", 10, raise_ - 1, spin),
        ("dev_di_set", raise_, k), ("dev_di_store", raise_ + 2, k, DI_ENABLE_BIT | vct), ("rfi", ack), ("spin", ack + 1, budget - 1, spin)]}


for _k, _vct in enumerate((2, 3, 4, 5)):
    SCENARIOS["lines_di%d" % _k] = _vi_single(_k, _vct)


def _lines_or():
    raise0 = vi_di_raise_fetches(2, 1, VI_NOMINAL, 1)[0]
    raise1 = vi_di_raise_fetches(2, 430, VI_NOMINAL, 1)[0]
    wait = 6000
    require(raise0 + 3 < raise1 < raise0 + 3 + wait + 1, "the second source must rise inside the handler's delay loop")
    last = raise0 + 3 + wait                                           # index of the li after the delay loop
    budget = last + 3 + 1 + 5
    spin = _spin_pc("int_lines_or_main")
    return {"budget": budget, "devices": True, "probes": (raise0, last + 2, last + 3, budget), "events": [
        ("dev_pimask", 2, PI_VI_BIT), ("dev_di_store", 8, 0, 0x1002), ("dev_di_store", 9, 1, 0x1002), ("mtmsr", 12, EE), ("spin", 13, raise0 - 1, spin),
        ("dev_di_set", raise0, 0), ("dev_di_set", raise1, 1), ("spin", raise0 + 3, last - 2, HANDLER_BDNZ_PC),
        ("dev_di_store", last + 1, 0, 0x1002), ("dev_di_store", last + 2, 1, 0x1002), ("rfi", last + 3), ("spin", last + 4, budget - 1, spin)]}


SCENARIOS["lines_or"] = _lines_or()


def _lines_disabled():
    raise0 = vi_di_raise_fetches(2, 1, VI_NOMINAL, 1)[0]
    delay = 12000
    after = 12 + delay                                                 # index of the lhz after the delay loop (bdnz at word 12)
    require(raise0 < after, "the status must be set before the enabling store")
    entry_at = after + 3
    budget = entry_at + 3 + 1 + 5
    spin = _spin_pc("int_lines_disabled_main")
    return {"budget": budget, "devices": True, "probes": (after, entry_at, budget), "events": [
        ("dev_pimask", 2, PI_VI_BIT), ("dev_di_store", 6, 0, 0x0002), ("mtmsr", 9, EE), ("spin", 12, after - 2, PC0 + 48), ("dev_di_set", raise0, 0),
        ("dev_di_store", after + 2, 0, 0x9002), ("dev_di_store", entry_at + 2, 0, 0x1002), ("rfi", entry_at + 3), ("spin", entry_at + 4, budget - 1, spin)]}


SCENARIOS["lines_disabled"] = _lines_disabled()


def _lines_ee_gate():
    raise0 = vi_di_raise_fetches(2, 1, VI_NOMINAL, 1)[0]
    delay = 12000
    after = 9 + delay                                                  # index of the lis after the delay loop (bdnz at word 9)
    require(raise0 < after, "the source must assert while EE is clear")
    ee_at = after + 2
    entry_at = ee_at + 1
    budget = entry_at + 3 + 1 + 5
    spin = _spin_pc("int_lines_ee_main")
    return {"budget": budget, "devices": True, "probes": (ee_at, entry_at, budget), "events": [
        ("dev_pimask", 2, PI_VI_BIT), ("dev_di_store", 6, 0, 0x1002), ("spin", 9, after - 2, PC0 + 36), ("dev_di_set", raise0, 0), ("mtmsr", ee_at, EE),
        ("dev_di_store", entry_at + 2, 0, 0x1002), ("rfi", entry_at + 3), ("spin", entry_at + 4, budget - 1, spin)]}


SCENARIOS["lines_ee_gate"] = _lines_ee_gate()


def _lines_mask_zero():
    raise0 = vi_di_raise_fetches(2, 1, VI_NOMINAL, 1)[0]
    budget = raise0 + 20
    return {"budget": budget, "devices": True, "probes": (budget,), "events": [
        ("dev_pimask", 2, 0), ("dev_di_store", 6, 0, 0x1002), ("mtmsr", 9, EE), ("spin", 10, budget - 1, PC0 + 40), ("dev_di_set", raise0, 0)]}


SCENARIOS["lines_mask_zero"] = _lines_mask_zero()


def _lines_reentry(acknowledge):
    raise0 = vi_di_raise_fetches(2, 1, VI_NOMINAL, 1)[0]
    spin = _spin_pc("int_lines_reentry_main")
    events = [("dev_pimask", 2, PI_VI_BIT), ("dev_di_store", 6, 0, 0x1002), ("mtmsr", 9, EE), ("spin", 10, raise0 - 1, spin), ("dev_di_set", raise0, 0)]
    if acknowledge:                       # lwz, addi, li, sth (acknowledge), rfi: one entry
        budget = raise0 + 10
        events += [("dev_di_store", raise0 + 3, 0, 0x1002), ("rfi", raise0 + 4), ("spin", raise0 + 5, budget - 1, spin)]
    else:                                 # lwz, addi, rfi, and the line is still asserted at the fetch after the rfi: an entry every three fetches
        budget = raise0 + 30
        events += [("rfi", raise0 + 3 * j + 2) for j in range(10)]
    return {"budget": budget, "devices": True, "probes": (budget,), "events": events}


SCENARIOS["lines_reentry_noack"] = _lines_reentry(False)
SCENARIOS["lines_reentry_ack"] = _lines_reentry(True)


def _lines_6c(access):
    raise0 = vi_di_raise_fetches(2, 1, VI_NOMINAL, 1)[0]
    ack = raise0 + 3
    budget = ack + 5
    name = "int_lines_6c_access_main" if access else "int_lines_6c_noop_main"
    spin = _spin_pc(name)
    return {"budget": budget, "devices": True, "probes": (raise0, budget), "events": [
        ("dev_pimask", 2, PI_VI_BIT), ("dev_di_store", 6, 0, 0x1002), ("mtmsr", 12, EE), ("spin", 13, raise0 - 1, spin), ("dev_di_set", raise0, 0),
        ("dev_di_store", raise0 + 2, 0, 0x1002), ("rfi", ack), ("spin", ack + 1, budget - 1, spin)]}


SCENARIOS["lines_6c_access"] = _lines_6c(True)
SCENARIOS["lines_6c_noop"] = _lines_6c(False)


def _lines_si_tc(masked):
    """The transfer-complete path of the si_tracer rows with the mask bit set (the acknowledge keeps it) or clear."""
    word = 0x40030801 if masked else 0x00030801
    raise0 = si_tcint_first_fetch(8)
    budget = raise0 + 8
    name = "int_si_main" if masked else "int_lines_si_nomask_main"
    spin = _spin_pc(name)
    events = [("dev_pimask", 2, PI_SI_BIT), ("mtmsr", 7, EE), ("dev_comcsr", 8, word)]
    if masked:
        events += [("dev_comcsr", raise0 + 2, 0xC0000000), ("rfi", raise0 + 3), ("spin", raise0 + 4, budget - 1, spin)]
    else:
        events += [("spin", 9, budget - 1, spin)]
    return {"budget": budget, "devices": True, "probes": (budget,), "events": events}


SCENARIOS["lines_si_tc"] = _lines_si_tc(True)
SCENARIOS["lines_si_tc_nomask"] = _lines_si_tc(False)
SI_POLL_WORD = 0x00F602F0                 # X 246, Y 2, EN 0xF (SI document worked value), stored by the instruction of index 8


def _lines_si_poll(masked):
    poll = si_poll_fetch_index(si_poll_ticks(VI_NOMINAL, SI_POLL_WORD, TICKS_PER_RETIRED * 8, 1)[0])
    budget = poll + 9
    spin = _spin_pc("int_lines_si_poll_main")
    reset_di0 = vi_di_raise_fetches(VI_DI_RESET_VCT[0], VI_DI_RESET_HCT[0], VI_NOMINAL, 1)[0]      # the reset-enabled DI0 rises before the poll and stays set
    require(14 < reset_di0 < poll, "the reset DI0 status must rise inside the spin before the poll")
    events = [("dev_pimask", 2, PI_SI_BIT), ("dev_comcsr", 10, 0x08000000 if masked else 0), ("mtmsr", 13, EE), ("dev_di_set", reset_di0, 0), ("dev_rdst_set", poll)]
    if masked:
        events += [("spin", 14, poll - 1, spin), ("dev_inbuf_read", poll + 1), ("rfi", poll + 3), ("spin", poll + 4, budget - 1, spin)]
    else:
        events += [("spin", 14, budget - 1, spin)]
    return {"budget": budget, "devices": True, "probes": (budget,), "events": events}


SCENARIOS["lines_si_poll"] = _lines_si_poll(True)
SCENARIOS["lines_si_poll_nomask"] = _lines_si_poll(False)


def _lines_split(regimes, vcts, jump, main, handler, ee_index, stores):
    """Two sources raised at their closed-form fetches (the second one after the clock jump), the handler acknowledging both."""
    r0 = vi_di_raise_fetches(vcts[0], 1, regimes, 1, jump)[0]
    r1 = vi_di_raise_fetches(vcts[1], 1, regimes, 1, jump)[0]
    require(r0 + 6 < jump[0] < r1, "the jump must fall between the two handlers")
    budget = r1 + 6 + 1 + 5
    spin = _spin_pc(main)
    highs = tuple(DI_ENABLE_BIT | v for v in vcts)
    events = [("dev_pimask", 2, PI_VI_BIT), ("dev_di_store", stores[0], 0, highs[0]), ("dev_di_store", stores[1], 1, highs[1]), ("mtmsr", ee_index, EE),
              ("clock", jump[0], jump[1]), ("spin", ee_index + 1, r0 - 1, spin), ("dev_di_set", r0, 0), ("dev_di_set", r1, 1)]
    for r in (r0, r1):
        events += [("dev_di_store", r + 3, 0, highs[0]), ("dev_di_store", r + 5, 1, highs[1]), ("rfi", r + 6)]
    events += [("spin", r0 + 7, r1 - 1, spin), ("spin", r1 + 7, budget - 1, spin)]
    return {"budget": budget, "devices": True, "probes": (budget,), "events": events}


LINES_JUMP_NOMINAL = (10400, 40000)        # retired count and new tick of the jump (label vi_clock_jump_reanchor); inside half-line 2, after the first handler
LINES_JUMP_REPROG = (2706900, 8200000)     # inside field 1 position 1, after the first handler
SCENARIOS["lines_split_nominal"] = _lines_split(VI_NOMINAL, (2, 3), LINES_JUMP_NOMINAL, "int_lines_split_nominal_main", "int_lines_split_nominal_handler", 12, (7, 9))
SCENARIOS["lines_split_reprogrammed"] = _lines_split(VI_REPROG, (264, 265), LINES_JUMP_REPROG, "int_lines_split_reprog_main", "int_lines_split_reprog_handler",
                                                     16, (11, 13))
# stage 20n consumer scenario: EE set, nothing asserting, a spin for 61 instructions
SCENARIOS["lines_idle"] = {"budget": 64, "devices": True, "probes": (64,), "events": [("mtmsr", 2, EE), ("spin", 3, 63, PC0 + 12)]}


# Phase 21 unit-control gaps (model amendment, plan 21-01). Every number comes from the engine below or from the hand counts in the
# comments; nothing is read from src/, a test or a run.
#
# rfi_align (floor irq_unit_rfi_target_alignment): int_dlv_main_ee sets EE at index 2; the external line rises at 3 and falls at 4, so
# the one entry is before fetch 3 with SRR0 0x8000310C. The handler is lis r4,0x8000 (3), ori r4,r4,0x3143 (4), mtsrr0 r4 (5), rfi (6):
# SRR0 is stored with its two low bits set (0x80003143), the rfi returns to 0x80003143 with the two low bits cleared (rule of
# rfi() above, B rfi page: the next instruction address is SRR0[0:29] || 0b00), so the next fetch is at 0x80003140, and SRR0 itself
# keeps the stored value. Budget 9: index 7 at 0x80003140, index 8 at 0x80003144, stop with pc 0x80003148.
ROWS["irq_unit_rfi_align_handler"] = ["lis r4,0x8000", "ori r4,r4,0x3143", "mtsrr0 r4", "rfi"]
SCENARIOS["rfi_align"] = {"budget": 9, "events": [("mtmsr", 2, EE), ("line", 3, 1), ("line", 4, 0), ("mtsrr0", 5, 0x80003143), ("rfi", 6)]}

# late_enable_storm (floor irq_unit_late_enable_hang_guard): the external line is held from fetch 0 and nothing ever acknowledges it
# (the handler is the single word rfi). The main program loads EE (0, 1), counts 100 loop passes (li r4,100 at 2, mtctr at 3; the bdnz
# of word 4 runs at indexes 4 to 103, taken 99 times, falling through at 103), then stores EE with the mtmsr of word 5 at index 104.
# The first entry is before fetch 105; every handler rfi restores EE and the held line enters again before the next fetch, so there
# is one entry before each of fetches 105 to 199 and the run ends at the retire budget 200 with no stop other than the budget.
ROWS["irq_unit_late_enable_main"] = ["lis r3,0", "ori r3,r3,0x8000", "li r4,100", "mtctr r4", "bdnz 0", "mtmsr r3", "nop", "nop"]
LATE_BUDGET = 200
SCENARIOS["late_enable_storm"] = {"budget": LATE_BUDGET, "events": (
    [("line", 0, 1)] + [("jump", n, PC0 + 16) for n in range(4, 103)] + [("mtmsr", 104, EE)] + span("rfi", 105, LATE_BUDGET - 1))}

# starved_isr (floor irq_unit_starved_isr_guard, and the starved guest of the installed route): DI0 is programmed for half-line 2 with the
# PI mask on the VI bit and EE set; the handler reads the cause, adds one and returns without acknowledging (three fetches), so the
# line is still asserted at the fetch after each rfi. The first entry is before the raise fetch R (10,296 by the closed form) and
# there is one entry before R + 3 j for j = 0..K-1, the last rfi being the final fetch of the budget R + 3 K. The guard is the retire budget.
STARVED_ENTRIES = 500
ROWS["irq_guest_starved_main"] = _vi_setup(0, 2) + _EE_WORDS + ["b 0"]
ROWS["irq_guest_starved_handler"] = ["lwz r8,0x3000(r7)", "addi r6,r6,1", "rfi"]


def _starved_isr(entries):
    raise0 = vi_di_raise_fetches(2, 1, VI_NOMINAL, 1)[0]
    spin = _spin_pc("irq_guest_starved_main")
    events = [("dev_pimask", 2, PI_VI_BIT), ("dev_di_store", 6, 0, 0x1002), ("mtmsr", 9, EE), ("spin", 10, raise0 - 1, spin), ("dev_di_set", raise0, 0)]
    events += [("rfi", raise0 + 3 * j + 2) for j in range(entries)]
    return {"budget": raise0 + 3 * entries, "devices": True, "probes": (raise0 + 3 * entries,), "events": events}


SCENARIOS["starved_isr"] = _starved_isr(STARVED_ENTRIES)

# wrong_profile (floor irq_unit_wrong_profile_refusal): the same program on a legacy profile (the four profiles below the interrupt
# profile, label legacy_profile_refuses_exception_forms). The mtmsr of word 2 is refused at index 2 and the run stops there with
# nothing changed: retired 2, MSR still 0, pc at the mtmsr (0x80003108), no delivery.
ROWS["irq_guest_wrong_profile_main"] = ["lis r3,0", "ori r3,r3,0x8000", "mtmsr r3", "nop", "nop", "nop"]
SCENARIOS["wrong_profile"] = {"budget": 6, "legacy": True, "events": [("mtmsr", 2, EE), ("line", 3, 1)]}


# Plan 20-06 additions to the event model (existing scenarios keep their outputs; guarded by the existing known answers):
#   ("spin", first, last, target)  every instruction of indexes first to last is a taken branch to `target` (a run of "jump" events, fast-forwarded)
#   ("clock", n, J)                at fetch point n the clock is moved to tick J (label vi_clock_jump_reanchor); later ticks are 3 x index plus the skew
#   device scenarios ("devices": True) derive the level from device state instead of a host-set line:
#   fetch-point events  ("dev_di_set", n, k) DI status k set before fetch n;  ("dev_rdst_set", n) SI RDST set before fetch n (a poll)
#   instruction events  ("dev_di_store", n, k, value) DI high store (enable = bit 12, status cleared when bit 15 is clear, never set);
#                       ("dev_pimask", n, value) PI mask store; ("dev_comcsr", n, word) SICOMCSR store (SI document order: clear TCINT when bit 31
#                       is set, store the mask bits, run the transfer when bit 0 is set, which sets TCINT); ("dev_inbuf_read", n) INBUFH read clears RDST
_EVAL_CACHE = {}


def evaluate(p, scenario, pc0=PC0):
    key = (id(scenario), pc0, p.srr1_mask, p.entry_clear, p.restore, p.dec_cross_offset, p.external_first, p.rfi_pc_mask)
    if key not in _EVAL_CACHE:
        _EVAL_CACHE[key] = (scenario, _evaluate(p, scenario, pc0))      # the scenario is kept so its id cannot be reused
    return _EVAL_CACHE[key][1]


def _evaluate(p, scenario, pc0=PC0):
    events = scenario["events"]
    lines, work, fetch_dev, clock, spins = {}, {}, {}, {}, []
    for event in events:
        kind = event[0]
        if kind == "line":
            lines.setdefault(event[1], []).append(event[2])
        elif kind in ("dev_di_set", "dev_rdst_set"):
            fetch_dev.setdefault(event[1], []).append(event)
        elif kind == "clock":
            require(event[1] not in clock, "two clock events at one index")
            clock[event[1]] = event[2]
        elif kind == "spin":
            require(event[1] <= event[2], "empty spin")
            spins.append((event[1], event[2], event[3]))
        else:
            require(event[1] not in work, "two instruction events at one index")
            work[event[1]] = event
    spins.sort()
    spin_starts = [sp[0] for sp in spins]
    stops = sorted(set(lines) | set(fetch_dev) | set(clock) | set(work) | set(scenario.get("probes", ())))
    devices = bool(scenario.get("devices"))
    di_status, di_enable, di_vct = [0] * 4, list(VI_DI_RESET_ENABLE), list(scenario.get("di_vct", VI_DI_RESET_VCT))   # reset table of the VI document
    si = {"tcint": 0, "rdst": 0, "tcmask": 0, "rdmask": 0}
    pi_mask = 0
    skew = 0                                            # ticks added by clock jumps

    def tbf(m):
        return (m * TICKS_PER_RETIRED + skew) // TICKS_PER_TB

    def device_cause():
        return pi_cause(vi_line(di_status, di_enable),
                        si_line(si["rdst"], si["rdmask"], si["tcint"], si["tcmask"]))

    msr = MSR_RESET_VALUE
    srr0 = srr1 = 0
    line = 0
    pending = 0
    cross = DEC_RESET_VALUE + p.dec_cross_offset      # anchored at time base 0 by the reset value
    n, pc = 0, pc0
    dec_w_value, dec_w_tb = DEC_RESET_VALUE, 0         # the last decrementer write (the reset value anchored at time base 0)
    out = {"deliveries": [], "ext": 0, "dec": 0, "refused": None, "probes": [], "entry_cause": []}
    while True:
        for level in lines.get(n, ()):
            line = level
        for event in fetch_dev.get(n, ()):
            if event[0] == "dev_di_set":
                di_status[event[2]] = 1
            else:
                si["rdst"] = 1
        if n in clock:
            require(clock[n] >= n * TICKS_PER_RETIRED + skew, "the jump may not move the clock back")
            skew = clock[n] - n * TICKS_PER_RETIRED
        effective = line
        if devices:
            effective = 1 if ext_line(line, device_cause(), pi_mask) else 0
        tb = tbf(n)
        while cross <= tb:
            pending = 1
            cross += 1 << 32
        if n in scenario.get("probes", ()):
            # the inspector as of now: after n retired instructions, before the delivery check of fetch n
            source = scenario.get("source", (0, 0))
            probe = {"n": n, "msr": msr, "srr0": srr0, "srr1": srr1,
                     "dec": (dec_w_value - (tb - dec_w_tb)) & M32,
                     "intsr": device_cause() if devices else pi_cause(source[0] and line, source[1] and line),
                     "intmr": pi_mask if devices else scenario.get("mask", 0), "pending": int_pending_bits(msr, effective, pending),
                     "ext": out["ext"], "dec_taken": out["dec"]}
            probe["di"] = [(di_status[k] << 15) | (di_enable[k] << 12) | di_vct[k] for k in range(4)]
            out["probes"].append(probe)
        if n >= scenario["budget"]:
            break
        offset = delivery(p, msr, effective, pending)
        if offset is not None:
            result = entry(p, msr, pc, offset)
            srr0, srr1, msr, pc = result["srr0"], result["srr1"], result["msr"], result["vector"]
            if offset == OFFSET_DEC:
                pending = 0
                out["dec"] += 1
            else:
                out["ext"] += 1
            out["deliveries"].append({"vec": result["vector"], "before": n, "srr0": result["srr0"],
                                      "srr1": result["srr1"], "msr": result["msr"]})
            source = scenario.get("source", (0, 0))
            out["entry_cause"].append(device_cause() if devices else pi_cause(source[0] and line, source[1] and line))
        event = work.get(n)
        if event is None:
            index = bisect.bisect_right(spin_starts, n) - 1
            if index >= 0 and spins[index][1] >= n:
                target = spins[index][2]
                if offset is None:
                    # nothing can change before the next stop: not the line, the device state, the msr or the clock, and the
                    # decrementer request only at the first fetch whose time base reached the crossing
                    limit = min(spins[index][1] + 1, scenario["budget"])
                    nxt = bisect.bisect_right(stops, n)
                    if nxt < len(stops):
                        limit = min(limit, stops[nxt])
                    if not pending:
                        limit = min(limit, -(-(TICKS_PER_TB * cross - skew) // TICKS_PER_RETIRED))
                    if limit > n + 1:
                        pc, n = target, limit
                        continue
                pc = target
            else:
                pc = (pc + 4) & M32
        elif scenario.get("legacy") and event[0] in ("mtmsr", "mtdec", "mtsrr0", "mtsrr1", "rfi"):
            out["refused"] = (n, event[0])                      # a legacy profile has none of the exception forms: refused before any mutation
            break
        elif event[0] == "mtmsr":
            if mtmsr_refused(event[2]):
                out["refused"] = (n, "mtmsr")
                break
            msr = mtmsr_store(event[2])
            pc = (pc + 4) & M32
        elif event[0] == "mtdec":
            if dec_refused(event[2]):
                out["refused"] = (n, "mtdec")
                break
            cross = tbf(n) + event[2] + p.dec_cross_offset      # a write never clears the latched request
            dec_w_value, dec_w_tb = event[2], tbf(n)
            pc = (pc + 4) & M32
        elif event[0] in ("mtsrr0", "mtsrr1"):
            if event[0] == "mtsrr0":
                srr0 = event[2] & M32
            else:
                srr1 = event[2] & M32
            pc = (pc + 4) & M32
        elif event[0] == "jump":
            pc = event[2] & M32
        elif event[0] == "rfi":
            if rfi_refused(srr1):
                out["refused"] = (n, "rfi")
                break
            result = rfi(p, msr, srr0, srr1)
            msr, pc = result["msr"], result["pc"]
        elif event[0] == "dev_di_store":
            k, value = event[2], event[3]
            di_enable[k] = 1 if value & DI_ENABLE_BIT else 0
            di_vct[k] = value & 0x3FF
            if not value & 0x8000:                          # a store can only clear the status (VI document, DI rule)
                di_status[k] = 0
            pc = (pc + 4) & M32
        elif event[0] == "dev_pimask":
            pi_mask = pi_mask_store(event[2])
            pc = (pc + 4) & M32
        elif event[0] == "dev_comcsr":
            word = event[2]
            if word & 0x80000000:
                si["tcint"] = 0
            si["tcmask"] = 1 if word & 0x40000000 else 0
            si["rdmask"] = 1 if word & 0x08000000 else 0
            if word & 1:
                si["tcint"] = 1                             # the transfer completes inside the store
            pc = (pc + 4) & M32
        elif event[0] == "dev_inbuf_read":
            si["rdst"] = 0
            pc = (pc + 4) & M32
        else:
            raise ValueError("unknown event " + event[0])
        n += 1
    source = scenario.get("source", (0, 0))
    out["cause"] = device_cause() if devices else pi_cause(*source)
    ticks_total = n * TICKS_PER_RETIRED + skew
    out.update({"retired": n, "ticks": ticks_total + 0 * ENTRY_TICKS, "tb": ticks_total // TICKS_PER_TB, "msr": msr,
                "srr0": srr0, "srr1": srr1, "pc": pc, "pending": pending})
    return out


def scenario_field(p, name, field):
    result = evaluate(p, SCENARIOS[name])
    match = re.fullmatch(r"d([0-9]+)_(vec|before|srr0|srr1|msr)", field)
    if match:
        k = int(match[1])
        return result["deliveries"][k][match[2]] if k < len(result["deliveries"]) else None
    match = re.fullmatch(r"d([0-9]+)_cause", field)
    if match:
        k = int(match[1])
        return result["entry_cause"][k] if k < len(result["entry_cause"]) else None
    match = re.fullmatch(r"p([0-9]+)_n", field)
    if match:                                           # the retired count at which probe k reads the inspector (plan 20-07)
        k = int(match[1])
        return result["probes"][k]["n"] if k < len(result["probes"]) else None
    match = re.fullmatch(r"p([0-9]+)_(msr|srr0|srr1|dec|intsr|intmr|pending|ext|dectaken)", field)
    if match:
        k = int(match[1])
        key = "dec_taken" if match[2] == "dectaken" else match[2]
        return result["probes"][k][key] if k < len(result["probes"]) else None
    match = re.fullmatch(r"p([0-9]+)_di([0-3])", field)
    if match:
        k = int(match[1])
        return result["probes"][k]["di"][int(match[2])] if k < len(result["probes"]) else None
    simple = {"ext": result["ext"], "dec": result["dec"], "retired": result["retired"], "ticks": result["ticks"],
              "tb": result["tb"], "msr": result["msr"], "srr0": result["srr0"], "srr1": result["srr1"],
              "pc": result["pc"], "deliveries": len(result["deliveries"]), "pending": result["pending"],
              "cause": result["cause"],
              "refused": 0 if result["refused"] is None else 1,
              "refused_at": M32 if result["refused"] is None else result["refused"][0]}
    return simple.get(field)


# --- tag registry -----------------------------------------------------------------------------------------

def static_tags(p):
    cap_bits = {"synthetic": [1, 2, 4], "flat_add": [512, 1024], "vi_add": [2048, 4096, 32], "si_add": [16],
                "int_add": [8192]}
    synthetic = sum(cap_bits["synthetic"])
    flat = synthetic + sum(cap_bits["flat_add"])
    vi = flat + sum(cap_bits["vi_add"])
    si = vi + sum(cap_bits["si_add"])
    tags = {"caps_synthetic": synthetic, "caps_flat": flat, "caps_vi": vi, "caps_si": si,
            "caps_int": si + sum(cap_bits["int_add"]), "cap_interrupt": sum(cap_bits["int_add"]),
            "msr_entry_clear": p.entry_clear, "srr1_entry_mask": p.srr1_mask, "rfi_restore_mask": p.restore,
            "msr_storable_mask": MSR_STORABLE, "msr_refused_mask": MSR_REFUSED, "msr_reset_value": MSR_RESET_VALUE,
            "vec_base": VECTOR_BASE, "vec_off_ext": OFFSET_EXT, "vec_off_dec": OFFSET_DEC,
            "vec_ext": VECTOR_BASE + OFFSET_EXT, "vec_dec": VECTOR_BASE + OFFSET_DEC,
            "vi_sample_ticks": VI_SAMPLE_TICKS, "vi_half_line_samples": VI_HALF_LINE_SAMPLES,
            "vi_first_boundary_ticks": VI_FIRST_BOUNDARY_TICKS, "vi_first_boundary_retired": VI_FIRST_BOUNDARY_RETIRED,
            "split_raise": SPLIT_RAISE, "split_drop": SPLIT_DROP,
            "ticks_per_retired": TICKS_PER_RETIRED, "ticks_per_tb": TICKS_PER_TB, "entry_ticks": ENTRY_TICKS,
            "dec_reset_value": DEC_RESET_VALUE, "dec_sign_bit": DEC_SIGN_BIT,
            "pi_cause_addr": PI_CAUSE_ADDR, "pi_mask_addr": PI_MASK_ADDR, "pi_si_bit": PI_SI_BIT, "pi_vi_bit": PI_VI_BIT,
            "pi_bit16": PI_BIT16, "pi_mask_width": PI_MASK_WIDTH, "pi_mask_reset": PI_MASK_RESET,
            "di_enable_bit": DI_ENABLE_BIT, "pi_mask_store_all_ones": pi_mask_store(M32),
            "int_state_size": INT_STATE_SIZE, "int_pending_external": INT_PENDING_EXTERNAL,
            "int_pending_decrementer": INT_PENDING_DECREMENTER, "int_pending_deliverable": INT_PENDING_DELIVERABLE,
            "vi_6c_offset": VI_6C_OFFSET, "vi_6c_addr": VI_6C_ADDR, "vi_6c_mask": VI_6C_MASK, "vi_6c_reset": VI_6C_RESET,
            "lines_jump_nominal_retired": LINES_JUMP_NOMINAL[0], "lines_jump_nominal_tick": LINES_JUMP_NOMINAL[1],
            "lines_jump_reprog_retired": LINES_JUMP_REPROG[0], "lines_jump_reprog_tick": LINES_JUMP_REPROG[1],
            "vi_reprog_hlw": VI_REPROG[1][1], "vi_reprog_field_length": VI_REPROG[1][2], "vi_reprog_vtr": 0x0046,
            "si_poll_word": SI_POLL_WORD, "si_comcsr_tc_mask_word": 0x40030801, "si_comcsr_ack_word": 0xC0000000,
            "vi_6e_hole": VI_6E_HOLE, "vi_6c_readback_1": vi_6c_store(1), "vi_6c_readback_2": vi_6c_store(0xFFFE),
            "vi_6c_readback_3": vi_6c_store(0xFFFF),
            # guest header constants (source C)
            "pi_mask_on": (1 << 8) | (1 << 3), "pi_ack_si_mask": 1 << 8, "dec_arm_guest": 0x00F00000,
            "di0_high": 0x1001, "di1_high": 0x1107, "si_poll_guest": 0x00F602F0, "xfb_a": 0x80100000,
            "xfb_b": 0x81000000, "isr_state_base": 0x80000A00, "pc_entry": PC0}
    tags.update(guest_tags())
    # SPR numbers (A Table 2-48): the project's moves and the neighbours that stay refused.
    for name, number_ in (("lr", 8), ("ctr", 9), ("dec", 22), ("srr0", 26), ("srr1", 27), ("tbl", 268), ("tbu", 269),
                          ("sprg0", 272), ("sprg1", 273), ("sprg2", 274), ("sprg3", 275)):
        tags["spr_" + name] = number_
    for name, offset_ in INT_STATE_OFFSETS:
        tags["int_state_off_" + name] = offset_
    for name, _ in MSR_BITS:
        tags["msr_" + name.lower()] = MSR_VALUE[name]
    return tags


WORD_ID = re.compile(r"w_([a-z0-9]+)((?:_[a-z0-9]+)*)")
WORD_FORMAT = {"stw": "{0},{1}({2})", "lwz": "{0},{1}({2})", "stwu": "{0},{1}({2})"}


def word_value(identifier):
    match = WORD_ID.fullmatch(identifier)
    if match is None:
        return None
    mnem, rest = match[1], match[2].split("_")[1:]
    operands = []
    for token in rest:
        if re.fullmatch(r"r[0-9]+", token) or token in SPR:
            operands.append(token)
        elif re.fullmatch(r"x[0-9a-f]+", token):
            operands.append("0x" + token[1:])
        elif re.fullmatch(r"i[0-9]+", token):
            operands.append(token[1:])
        elif re.fullmatch(r"m[0-9]+", token):
            operands.append("-" + token[1:])
        else:
            return None
    fmt = WORD_FORMAT.get(mnem)
    text = mnem + (" " + (fmt.format(*operands) if fmt else ",".join(operands)) if operands else "")
    try:
        return asm(text)
    except (ValueError, KeyError, IndexError):
        return None


def resolve(identifier, p=MODEL):
    tags = static_tags(p)
    if identifier in tags:
        return tags[identifier]
    value = word_value(identifier)
    if value is not None:
        return value
    value = alias_tag(identifier, p)
    if value is not None:
        return value
    match = re.fullmatch(r"dec_deadline_w([0-9]+)_i([0-9]+)", identifier)
    if match:
        value, index = int(match[1]), int(match[2])
        return None if dec_refused(value) or value > M32 else dec_closed_first_pending(p, value, index, 1 << 62)
    match = re.fullmatch(r"dec_read_w([0-9]+)_i([0-9]+)_n([0-9]+)", identifier)
    if match:
        value, index, at = (int(match[k]) for k in (1, 2, 3))
        return None if dec_refused(value) or at <= index else dec_closed_read(value, index, at)
    match = re.fullmatch(r"dec_stall_e([0-9]+)_([dm])([0-9]+)_(anchor|pending|crossing|read)", identifier)
    if match:
        epochs, delta, field = int(match[1]), int(match[3]), match[4]
        tb = (epochs << 32) + (delta if match[2] == "d" else -delta)
        if tb < 0:
            return None
        anchor, pending, crossing, read = dec_epoch_state(tb)
        return {"anchor": anchor, "pending": pending, "crossing": crossing, "read": read}[field]
    match = re.fullmatch(r"di_(fetch|tick)_v([0-9]+)_h([0-9]+)_w([0-9]+)_n([0-9]+)", identifier)
    if match:
        vct, hct, width, k = (int(match[i]) for i in (2, 3, 4, 5))
        if vct < 1:
            return None
        regimes = (vi_regime(0, width, 0x0F06, 24, 3, 25, 2),)
        try:
            ticks = vi_di_raise_ticks(vct, hct, regimes, k + 1)
        except ValueError:
            return None
        if len(ticks) <= k:
            return None
        return ticks[k] if match[1] == "tick" else vi_fetch_index(ticks[k])
    match = re.fullmatch(r"si_poll_(fetch|tick)_x([0-9]+)_w([0-9]+)_n([0-9]+)", identifier)
    if match:
        x, width, k = (int(match[i]) for i in (2, 3, 4))
        regimes = (vi_regime(0, width, 0x0F06, 24, 3, 25, 2),)
        ticks = si_poll_ticks(regimes, (x << 16) | (2 << 8) | 0xF0, TICKS_PER_RETIRED * 8, k + 1)
        if len(ticks) <= k:
            return None
        return ticks[k] if match[1] == "tick" else si_poll_fetch_index(ticks[k])
    if identifier.startswith("sc_"):
        for name in sorted(SCENARIOS, key=len, reverse=True):
            if identifier.startswith("sc_" + name + "_"):
                return scenario_field(p, name, identifier[len("sc_" + name) + 1:])
    return None


REQUIRED = {
    "int_api.c": ("caps_synthetic", "caps_flat", "caps_vi", "caps_si", "caps_int", "cap_interrupt", "msr_entry_clear",
                  "srr1_entry_mask", "rfi_restore_mask", "vec_ext", "sc_tracer_d0_srr1", "sc_tracer_d0_msr",
                  "sc_dec_tracer_d0_vec", "sc_dec_tracer_d0_before", "sc_dec_tracer_d0_srr0",
                  "pi_cause_addr", "pi_mask_addr", "pi_vi_bit", "pi_bit16", "pi_mask_width", "pi_mask_reset",
                  "sc_vi_tracer_d0_before", "sc_vi_tracer_d0_vec", "sc_vi_tracer_d0_srr0", "sc_vi_tracer_d0_srr1",
                  "sc_vi_tracer_d0_msr", "sc_vi_tracer_cause", "sc_vi_tracer_ext", "sc_vi_tracer_retired",
                  "sc_vi_tracer_pc", "sc_vi_tracer_msr", "sc_vi_tracer_ticks",
                  "pi_si_bit", "pi_mask_store_all_ones", "sc_si_tracer_d0_before", "sc_si_tracer_d0_vec",
                  "sc_si_tracer_d0_srr0", "sc_si_tracer_d0_srr1", "sc_si_tracer_d0_msr", "sc_si_tracer_cause",
                  "sc_si_tracer_ext", "sc_si_tracer_retired", "sc_si_tracer_pc", "sc_si_tracer_msr", "sc_si_tracer_ticks",
                  "vi_6c_offset", "vi_6c_addr", "vi_6c_mask", "vi_6c_reset", "vi_6e_hole", "vi_6c_readback_1",
                  "vi_6c_readback_2", "vi_6c_readback_3",
                  "int_state_size", "int_pending_external", "int_pending_decrementer", "int_pending_deliverable",
                  "int_state_off_struct_size", "int_state_off_flags", "int_state_off_msr", "int_state_off_srr0",
                  "int_state_off_srr1", "int_state_off_dec", "int_state_off_intsr", "int_state_off_intmr",
                  "int_state_off_pending", "int_state_off_reserved", "int_state_off_taken_ext", "int_state_off_taken_dec",
                  "sc_vi_tracer_p0_msr", "sc_vi_tracer_p0_srr0", "sc_vi_tracer_p0_srr1", "sc_vi_tracer_p0_dec",
                  "sc_vi_tracer_p0_intsr", "sc_vi_tracer_p0_intmr", "sc_vi_tracer_p0_pending", "sc_vi_tracer_p0_ext",
                  "sc_vi_tracer_p1_msr", "sc_vi_tracer_p1_srr0", "sc_vi_tracer_p1_srr1", "sc_vi_tracer_p1_dec",
                  "sc_vi_tracer_p1_intsr", "sc_vi_tracer_p1_intmr", "sc_vi_tracer_p1_pending", "sc_vi_tracer_p1_ext",
                  "sc_vi_tracer_p2_msr", "sc_vi_tracer_p2_srr0", "sc_vi_tracer_p2_srr1", "sc_vi_tracer_p2_dec",
                  "sc_vi_tracer_p2_intsr", "sc_vi_tracer_p2_intmr", "sc_vi_tracer_p2_pending", "sc_vi_tracer_p2_ext",
                  "sc_dec_tracer_p0_msr", "sc_dec_tracer_p0_srr0", "sc_dec_tracer_p0_srr1", "sc_dec_tracer_p0_dec",
                  "sc_dec_tracer_p0_intsr", "sc_dec_tracer_p0_intmr", "sc_dec_tracer_p0_pending", "sc_dec_tracer_p0_ext",
                  "sc_dec_tracer_p0_dectaken", "sc_dec_latch_p0_msr", "sc_dec_latch_p0_srr0", "sc_dec_latch_p0_srr1",
                  "sc_dec_latch_p0_dec", "sc_dec_latch_p0_intsr", "sc_dec_latch_p0_intmr", "sc_dec_latch_p0_pending",
                  "sc_dec_latch_p0_ext", "sc_dec_latch_p0_dectaken", "sc_dec_latch_p1_msr", "sc_dec_latch_p1_srr0",
                  "sc_dec_latch_p1_srr1", "sc_dec_latch_p1_dec", "sc_dec_latch_p1_intsr", "sc_dec_latch_p1_intmr",
                  "sc_dec_latch_p1_pending", "sc_dec_latch_p1_ext", "sc_dec_latch_p1_dectaken") + ALIAS_IDS,
    "int_forms_api.c": ("msr_storable_mask", "msr_refused_mask", "msr_reset_value", "w_mtmsr_r3"),
    "int_delivery_api.c": ("msr_entry_clear", "srr1_entry_mask", "vec_ext", "vec_dec", "sc_storm3_ext"),
    "int_split_api.c": ("ticks_per_retired", "entry_ticks"),
    "int_lifecycle_api.c": ("msr_reset_value", "dec_reset_value"),
    "int_dec_api.c": ("dec_reset_value", "dec_sign_bit", "dec_deadline_w0_i0", "dec_deadline_w1_i0",
                      "dec_deadline_w10_i0", "dec_deadline_w0_i2", "ticks_per_tb", "w_mtspr_dec_r3", "w_mfspr_r4_dec",
                      "sc_dec_tracer_d0_before", "sc_dec_tracer_pc", "sc_dec_latch_d0_before", "sc_dec_latch_pc",
                      "sc_dec_prio_guest_d2_before", "sc_dec_prio_guest_pc", "sc_dec_sign_refused_refused_at"),
    "int_lines_api.c": ("vec_ext", "pi_cause_addr", "pi_mask_addr", "pi_si_bit", "pi_vi_bit", "pi_bit16", "pi_mask_width", "pi_mask_reset",
                        "pi_mask_store_all_ones", "di_enable_bit", "vi_6c_offset", "vi_6c_addr", "vi_6c_mask", "vi_6c_reset", "vi_6e_hole",
                        "vi_6c_readback_1", "vi_6c_readback_2", "vi_6c_readback_3", "di_fetch_v2_h1_w429_n0", "di_fetch_v2_h1_w429_n1",
                        "si_poll_fetch_x246_w429_n0", "si_poll_fetch_x246_w342_n0",
                        "sc_lines_di0_d0_before", "sc_lines_di1_d0_before", "sc_lines_di2_d0_before", "sc_lines_di3_d0_before",
                        "sc_lines_or_d0_before", "sc_lines_or_p1_pending", "sc_lines_or_p2_pending", "sc_lines_disabled_p0_di0",
                        "sc_lines_disabled_d0_before", "sc_lines_mask_zero_deliveries", "sc_lines_mask_zero_p0_intsr", "sc_lines_ee_gate_d0_before",
                        "sc_lines_ee_gate_p0_pending", "sc_lines_reentry_noack_ext", "sc_lines_reentry_noack_retired", "sc_lines_reentry_ack_ext",
                        "sc_lines_si_tc_d0_before", "sc_lines_si_tc_d0_cause", "sc_lines_si_tc_nomask_deliveries", "sc_lines_si_poll_d0_before",
                        "sc_lines_si_poll_nomask_deliveries", "sc_lines_6c_access_d0_before", "sc_lines_6c_noop_d0_before",
                        "sc_lines_6c_access_ticks", "sc_lines_6c_noop_ticks",
                        "lines_jump_nominal_retired", "lines_jump_nominal_tick", "lines_jump_reprog_retired", "lines_jump_reprog_tick",
                        "vi_reprog_hlw", "vi_reprog_field_length", "vi_reprog_vtr",
                        "sc_lines_split_nominal_d0_before", "sc_lines_split_nominal_d1_before", "sc_lines_split_nominal_ticks", "sc_lines_split_nominal_tb",
                        "sc_lines_split_nominal_retired", "sc_lines_split_nominal_pc", "sc_lines_split_nominal_ext",
                        "sc_lines_split_reprogrammed_d0_before", "sc_lines_split_reprogrammed_d1_before", "sc_lines_split_reprogrammed_ticks",
                        "sc_lines_split_reprogrammed_tb", "sc_lines_split_reprogrammed_retired", "sc_lines_split_reprogrammed_pc",
                        "sc_lines_split_reprogrammed_ext"),
    "int_state_api.c": ("msr_reset_value", "dec_reset_value", "pi_bit16", "pi_mask_reset", "int_state_size", "int_pending_external",
                        "int_pending_decrementer", "int_pending_deliverable", "int_state_off_struct_size", "int_state_off_flags", "int_state_off_msr",
                        "int_state_off_srr0", "int_state_off_srr1", "int_state_off_dec", "int_state_off_intsr", "int_state_off_intmr",
                        "int_state_off_pending", "int_state_off_reserved", "int_state_off_taken_ext", "int_state_off_taken_dec",
                        "sc_lines_idle_p0_pending", "sc_lines_idle_ext", "sc_vi_tracer_p0_pending", "sc_vi_tracer_p2_pending", "sc_vi_tracer_p0_intsr",
                        "sc_lines_reentry_noack_ext", "sc_lines_reentry_noack_p0_pending", "sc_lines_split_nominal_ext",
                        "sc_lines_split_nominal_p0_pending", "sc_lines_split_reprogrammed_p0_pending", "sc_dec_tracer_p0_dectaken",
                        "sc_dec_latch_p1_pending"),
    "irq_unit_api.c": ("vec_ext", "vec_dec", "sc_rfi_align_d0_before", "sc_rfi_align_d0_srr0", "sc_rfi_align_srr0", "sc_rfi_align_pc",
                       "sc_rfi_align_msr", "sc_rfi_align_retired", "sc_late_enable_storm_deliveries", "sc_late_enable_storm_retired",
                       "sc_late_enable_storm_pc", "sc_late_enable_storm_msr", "sc_starved_isr_ext", "sc_starved_isr_retired",
                       "sc_starved_isr_pc", "sc_wrong_profile_refused", "sc_wrong_profile_refused_at", "sc_wrong_profile_retired",
                       "sc_wrong_profile_msr", "sc_wrong_profile_pc", "sc_wrong_profile_deliveries"),
    "irq_guest_api.c": ("pi_mask_on", "pi_ack_si_mask", "dec_arm_guest", "guest_vi_entries", "guest_si_entries", "guest_dec_entries",
                        "guest_spurious_entries", "guest_ext_entries", "guest_frame_word"),
}


# --- check ---------------------------------------------------------------------------------------------------

LITERAL = (r"UINT(?:32|64)_C\(\s*(?:0[xX][0-9A-Fa-f]+|[0-9]+)\s*\)|0[xX][0-9A-Fa-f]+[uUlL]*|[0-9]+[uUlL]*")
TAG = re.compile(r"(?P<lit>" + LITERAL + r")[\s;,)]*/\*\s*ref:(?P<id>[A-Za-z0-9_.]+)\s*\*/")
BAD_TAG = re.compile(r"(?P<lit>" + LITERAL + r")[\s;,)]*/\*\s*(?P<pre>[A-Za-z_]+)ref:(?P<id>[A-Za-z0-9_.]+)\s*\*/")
ROW = re.compile(r'\{\s*"(?P<name>[a-z0-9_]+)"\s*,\s*\{(?P<words>[^{}]*)\}')


def parse_literal(text):
    text = text.strip()
    if text.startswith("UINT"):
        text = text[text.index("(") + 1:text.rindex(")")]
    return int(text.rstrip("uUlL").strip(), 0)


def c_tags(text):
    found = {}
    for match in TAG.finditer(text):
        found.setdefault(match["id"], []).append(parse_literal(match["lit"]))
    return found


def c_rows(text):
    rows = {}
    for match in ROW.finditer(text):
        rows.setdefault(match["name"], []).append([parse_literal(w) for w in match["words"].split(",") if w.strip()])
    return rows


def check_text(text, group, p=MODEL):
    """Return (problem lines, row count, tag count)."""
    found = c_tags(text)
    mangled = {m["id"] for m in BAD_TAG.finditer(text)}
    if not found and not mangled:
        return ["IRQ_REF_MISSING no_tags"], 0, 0
    required = REQUIRED.get(group, ())
    problems = []
    for identifier in sorted(set(found) | mangled | set(required)):
        if identifier not in found:
            problems.append("IRQ_REF_MISSING " + identifier)
            continue
        expected = resolve(identifier, p)
        if expected is None:
            problems.append("IRQ_REF_MISSING " + identifier)
        elif len(found[identifier]) != 1:
            problems.append("IRQ_REF_MISMATCH %s duplicate_tags=%d" % (identifier, len(found[identifier])))
        elif found[identifier][0] != expected:
            problems.append("IRQ_REF_MISMATCH %s expected=0x%08X found=0x%08X" % (identifier, expected,
                                                                                    found[identifier][0]))
    rows = c_rows(text)
    for name in sorted(rows):
        if name not in ROWS:
            problems.append("IRQ_REF_MISSING row:" + name)
        elif len(rows[name]) != 1 or rows[name][0] != assemble_row(name):
            problems.append("IRQ_REF_MISMATCH row:%s expected_words=%d found_words=%s" % (
                name, len(ROWS[name]), [len(r) for r in rows[name]]))
    for name in REQUIRED_ROWS.get(group, ()):
        if name not in rows:
            problems.append("IRQ_REF_MISSING row:" + name)
    if not rows:
        problems.append("IRQ_REF_MISSING no_rows")
    return problems, len(rows), len(found)


def check_file(path):
    group = Path(path).name
    problems, rows, tags = check_text(Path(path).read_text(), group)
    for line in problems:
        print(line)
    if problems:
        return 1
    print("IRQ_REF_PASS vectors=%d tags=%d" % (rows, tags))
    return 0


def print_tags(file_argument):
    path = Path(file_argument)
    if path.is_file():
        ids = sorted(c_tags(path.read_text()))
    else:
        ids = list(REQUIRED.get(path.name, ()))
    for identifier in ids:
        value = resolve(identifier)
        if value is not None:
            print("%s=UINT32_C(0x%08X)" % (identifier, value))
    return 0


# --- labels ------------------------------------------------------------------------------------------------

# (rule, kind, source count, note). Kinds: architecture-fact, project-defined, hardware-unverified.
LABELS = (
    ("msr_bit_numbers", "architecture-fact", 2, "A Table 4-4, B Table 2-9; 750-family manuals, not the console CPU"),
    ("srr1_entry_copy_list", "architecture-fact", 2, "A 4.3.2 step 3 lists bits 5-9 and 16-31 (bit 0 by Table 4-4 note 1); B Table 6-12 lists 16-23, "
     "25-27, 30-31; the extra bits are reserved or PM (A only) and the project masks them"),
    ("entry_msr_cleared_bits", "architecture-fact", 2, "A Table 4-6 and B Table 6-12 (PM only in A); LE copies ILE"),
    ("rfi_restore_list", "architecture-fact", 1, "B rfi page lists MSR[16:23, 25:27, 30:31]; A says only that rfi copies SRR1 back"),
    ("vector_offsets_0500_0900", "architecture-fact", 2, "A Table 4-2, B Table 6-2"),
    ("srr0_is_next_instruction", "architecture-fact", 1, "B Table 6-12 and Table 6-17"),
    ("ee_gates_external_and_dec", "architecture-fact", 2, "A Table 4-4 and B Table 6-4"),
    ("priority_external_over_decrementer", "architecture-fact", 2, "A Table 4-3 (4 over 6), B Table 6-4 (5 over 6)"),
    ("external_request_not_cancelled_by_entry", "architecture-fact", 2, "B 6.5.5, A 4.5.5 (INT stays asserted until the handler runs)"),
    ("dec_bit0_transition_request", "architecture-fact", 2, "B 2.3.13.1 and 6.5.9, A Table 4-2"),
    ("dec_stall_epochs_one_request", "project-defined", 1, "a time-base jump over one, two or three whole 2^32 epochs leaves exactly one latched request "
     "(B 6.5.9 names one request, the manuals give no count) and the next crossing is exactly 2^32 counts after the last one (the 32-bit register wraps from 0 to all ones, "
     "B 2.3.13.1); the oracle walks the epochs one crossing at a time in big integers and cross-checks that walk against a per-tick simulation at width 8; hardware-unverified"),
    ("dec_one_pending_cancelled_when_taken", "architecture-fact", 1, "B 6.5.9"),
    ("spr_numbers_srr0_srr1_dec", "architecture-fact", 2, "A Table 2-48, B SPR encoding listing"),
    ("opcode_xo_mfmsr_mtmsr_mfspr_mtspr_rfi", "architecture-fact", 2, "A Table A-2, B instruction pages"),
    ("spr_field_half_swap", "architecture-fact", 2, "A Table 2-48 note, B"),
    ("delivery_latency_and_entry_cost_zero", "project-defined", 0, "entry adds no ticks and retires nothing; hardware-unverified"),
    ("vector_base_cached_alias", "project-defined", 0, "0x80000000 plus offset instead of the manual's physical IP base; hardware-unverified"),
    ("dec_write_does_not_cancel_latched_request", "project-defined", 0, "manuals are silent on a write; hardware-unverified"),
    ("dec_refused_sign_bit_write", "project-defined", 0, "a write with bit 0 set is refused; hardware-unverified"),
    ("dec_reset_value_all_ones", "project-defined", 0, "B gives all zeros; the project resets to 0xFFFFFFFF"),
    ("model_clock_3_ticks_12_per_tb", "project-defined", 1, "D (profile document); never hardware cycles"),
    ("dec_anchor_before_writing_instruction", "project-defined", 1, "D: a time-base read sees the time base before the instruction"),
    ("refused_msr_bit_set_by_mtmsr", "project-defined", 0, "PR, POW, SE, BE, IP, ILE, LE refused before mutation; hardware-unverified"),
    ("srr1_refusal_at_rfi", "project-defined", 0, "any refused bit in SRR1 refuses the rfi before mutation; hardware-unverified"),
    ("srr1_write_stores_raw", "project-defined", 0, "mtspr SRR1 keeps all 32 bits so garbage is observable at rfi"),
    ("reserved_bit_masking", "project-defined", 0, "mtmsr keeps behavior and stored-inert bits only; hardware-unverified"),
    ("msr_reset_value_zero", "project-defined", 1, "EE clear after reset; B gives all zeros as well"),
    ("capability_bits", "project-defined", 1, "D profile documents (sums 7, 1543, 7719, 7735, 15927)"),
    ("guest_constants", "project-defined", 1, "C header comment of the probe guest"),
    ("test_seam_line", "project-defined", 0, "the external line is reachable only through a private test seam"),
    ("pi_cause_write_ignored", "project-defined", 0, "a 32-bit store to the PI cause changes nothing; S6 clears written one-bits (write-1-clear), S3 labels it read-only; "
     "no source fixes hardware; hardware-unverified"),
    ("pi_bit16_constant", "project-defined", 0, "cause bit 16 reads 1 and never enters the mask intersection; S3 says 1 when pressed, S6 says 1 is unpressed; "
     "hardware-unverified"),
    ("pi_mask_width_3fff", "project-defined", 1, "the mask stores bits 0 to 13 only (S3 lists those); bits without a device behind them are stored and never fire; hardware-unverified"),
    ("pi_mask_reset_zero", "project-defined", 1, "the mask resets to 0 (S6 initializes it to 0; S3 gives no reset); with it nothing can fire before the guest unmasks"),
    ("vi_line_formula", "single-source", 1, "the VI line is the OR over DI0 to DI3 of (INT status and the DI high enable bit) and the cause bit 8 mirrors it; S6 only, "
     "consistent with libogc behavior; the DI enable bit, which gated nothing in the VI profile document, gates the line on this profile"),
    ("vi_di_target_width", "project-defined", 0, "VCT and HCT keep 10 bits each in the register file, S6 declares 11; unobservable at the four targets; hardware-unverified"),
    ("si_line_formula", "single-source", 1, "the SI line is (RDSTINT and the read-status mask bit) or (TCINT and the transfer-complete mask bit) and cause bit 3 mirrors it; "
     "S6 only; a level recomputed from the stored SI state, never stored as a line"),
    ("si_line_tcint_at_store", "project-defined", 1, "a manual transfer completes inside the SICOMCSR store (profile document), so the line is visible at the first fetch "
     "after that store; the microsecond transfer latency of hardware is not modeled; hardware-unverified"),
    ("vi_clock_jump_reanchor", "project-defined", 1, "the test-seam clock jump (retired count R, new tick J not before 3 R) re-anchors the beam: every boundary at or before 3 R "
     "is already processed, the current half-line is deemed to start at J, the next boundary is one latched half-line width after J and the position within the frame is not "
     "advanced; independent source is the oracle's own timing model, the VI document's rule that consecutive boundaries are exactly one half-line width apart, with the "
     "test-seam contract of this phase as the only addition; a jump to the unjumped tick still re-anchors; hardware-unverified"),
    ("vi_timing_latch_field_start", "single-source", 1, "a guest-written half-line width or field length applies from the next field start, not the next half-line boundary "
     "(VI document, Latch of the timing registers, deviation 1); no second source; hardware-unverified"),
    ("vi_field_start_compare_width", "project-defined", 0, "whether the DI compare at the boundary that starts a reprogrammed field uses the new or the old latched width is "
     "not fixed by the VI document; the oracle refuses a schedule whose answer depends on it and the scenarios avoid it; hardware-unverified"),
    ("vi_di_compare_half_line_granularity", "single-source", 1, "a DI status is set when the beam enters frame half-line 2 x (VCT - 1) plus one when HCT is above the latched "
     "width, not evaluated at tick 0, a target of half-line 0 first fires at the frame wrap; VI document only (the emulator source is corroboration, never a value source); "
     "hardware-unverified"),
    ("si_line_poll_set_rule", "project-defined", 1, "a poll rides the VI half-line boundary at start + (15 + 2 x max(X, 7) x j) half-lines of the latched width; RDST is set "
     "at that tick for an attached port with a command 0x40 mode 3 in OUTBUF and an unlocked INBUF, and the first fetch whose start tick reached it sees the line; the SIPOLL "
     "value is latched by the first field that starts after the storing instruction; SI document only; hardware-unverified"),
    ("si_line_rdstint_or_of_rdst", "single-source", 1, "RDSTINT is the OR of the four per-channel RDST bits and reading INBUFH clears the channel's RDST (SI document, Register "
     "file and Transfers); RDST polarity differs between sources (rdst_polarity in the SI document); hardware-unverified"),
    ("vi_level_reentry_without_ack", "project-defined", 0, "a handler that does not acknowledge the source re-enters at every fetch after its rfi while EE is set and the "
     "line is asserted, bounded only by the retire budget; no stored line, queue or edge exists; hardware-unverified"),
    ("vi_disabled_source_status_readable", "project-defined", 0, "a DI source whose enable is clear still sets its status and the status reads back through bit 15 of the "
     "DI high half while the cause bit and the line stay clear; setting the enable later asserts at the next fetch if the status is still set (an enabling store keeps it "
     "only with bit 15 set); the VI document fixes the status rule, the line rule is the single-source vi_line_formula; hardware-unverified"),
    ("vi_di_reset_enables", "project-defined", 2, "the VI profile document resets DI0 to enable set with target line 263 and column 430 and DI1 to enable set with line 1 and column 1 (its register table, two sources); a guest that never programs them sees the DI0 status rise at tick 8,108,100 and the DI1 status at the frame wrap, and the VI cause bit mirrors any set status whatever the PI mask says; the scenarios past those ticks carry them; hardware-unverified"),
    ("vi_di_store_clears_status_only", "single-source", 1, "a store to a DI high half keeps the enable and target bits, clears the status when bit 15 of the value is clear and "
     "leaves it when bit 15 is set; a store never sets the status (VI document, DI0 to DI3 rule); hardware-unverified"),
    ("pi_mask_zero_blocks_line", "project-defined", 0, "with the PI mask zero the external line stays low whatever the cause holds (the cause bit still mirrors the device "
     "line); mask resets to 0; hardware-unverified"),
    ("int_state_pi_mask_in_hash", "project-defined", 0, "the stored PI mask is hashed after the decrementer fields and carried in snapshot slot 13, so a stale mask "
     "cannot survive a reset or load unseen"),
    ("vi_reg_6c_mask", "single-source", 1, "VI offset 0x6C is a stored 16-bit register on the interrupt profile only; S6 names it and S4/S5 read it; the bit-0 value mask "
     "(0x0001), the lack of any timing effect and the unchanged hole at 0x6E are project-defined; the 54 MHz mode and the sampling-rate doubling the library does for bit 0 "
     "are not modeled; hardware-unverified"),
    ("vi_reg_6c_reset", "single-source", 1, "the register resets to 0 (value after reset or load equals reset); S6 gives no reset itself, see vi_reg_6c_reset_source_conflict; "
     "hardware-unverified"),
    ("vi_reg_6c_reset_source_conflict", "project-defined", 2, "hardware-unverified, source conflict: Dolphin resets the register to 1 and libogc to 0; the project picks 0 so a "
     "guest that stores nothing reads 0; no source fixes the console value"),
    ("int_state_layout_contract", "project-defined", 0, "gc_read_interrupt_state is a 56-byte read-only struct (u32 at 0 4 8 12 16 20 24 28 32 36, u64 at 40 and 48) with pending bits 1, 2 and 4; "
     "an interface contract with no hardware counterpart, frozen once published, hardware-unverified"),
    ("no_delivery_at_budget_end", "project-defined", 0, "a call that exhausts its budget delivers at the first fetch of the next call"),
    ("mem_phys_alias_data_words", "project-defined", 0, "hardware-unverified: on the interrupt profile only, a 32-bit data load or store at a "
     "naturally aligned effective address below 0x80000000 with EA + 4 not above the 24 MiB RAM size reaches RAM byte offset EA (the bytes the cached address "
     "0x80000000 + EA shows); halfword and byte forms, dcbf, instruction fetch, the inspector and the four legacy profiles fault as before; MSR.DR and MSR.IR are "
     "not consulted; the rule covers every 32-bit data-access form that shares the word accessors (lwz, lwzx, lwzux, stw, stwu, stwux), and update forms "
     "write RA only after success; the id uses the new registry prefix mem_ outside the four Phase 20 prefixes (pi_, vi_, si_line_, int_state_); the guest's own header comment "
     "is the only support (entry runs with translation off)"),
    ("legacy_profile_refuses_exception_forms", "project-defined", 0, "hardware-unverified: the four profiles below the interrupt profile do not implement mtmsr, rfi, "
     "the decrementer move or the SRR0 and SRR1 moves; each is refused at its own index before any state changes (the same stop-unchanged rule as the refused MSR value)"),
)


def print_labels():
    for line in __doc__.strip().split("\n\n")[0:2]:
        print(line)
    print()
    print("Sentence: values here are process-independent, not source-independent, and prove rule-following, "
          "not hardware accuracy.")
    print()
    for rule, kind, count, note in LABELS:
        print("IRQ_REF_LABEL %s kind=%s sources=%d note=%s" % (rule, kind, count, note))
    return 0


# --- history ------------------------------------------------------------------------------------------------

def git(*arguments):
    result = subprocess.run(["git", "-C", str(ROOT)] + list(arguments), capture_output=True, text=True)
    require(result.returncode == 0, "git failed: " + " ".join(arguments) + ": " + result.stderr.strip())
    return result.stdout


def check_history(since):
    oracle = git("log", "--diff-filter=A", "--format=%H", "--reverse", "--", "tools/irq_reference.py").split()
    if not oracle:
        print("IRQ_REF_HISTORY_FAIL no_oracle_commit")
        return 1
    oracle = oracle[0]
    if since is None:
        starts = git("log", "--diff-filter=A", "--format=%H", "--reverse", "--", ":(glob).planning/phases/19-*/19-CONTEXT.md").split()
        if not starts:
            print("IRQ_REF_HISTORY_FAIL no_phase_start")
            return 1
        since = starts[0]
    scope = [":(glob)src/**", ":(glob)include/**", ":(glob)tests/int_*", ":(glob)tests/irq_*"]
    commits = git("log", "--format=%H", "--reverse", since + "..HEAD", "--", *scope).split()
    first = commits[0] if commits else None
    if first is not None:
        strict = first != oracle and subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", oracle, first]).returncode == 0
        if not strict:
            print("IRQ_REF_HISTORY_FAIL implementation_not_after_oracle first_impl=%s oracle=%s" % (first[:12], oracle[:12]))
            return 1
    print("IRQ_REF_HISTORY_PASS oracle=%s first_impl=%s" % (oracle[:12], first[:12] if first else "none"))
    return 0


# --- Phase 21: the guest tape digest and the ISR guest handler counters (model amendment) ------------------------
# Authoring source C (the algorithm comment of fixtures/irq-probe/guest.c) and the closed forms above. Nothing here reads a
# build output, a guest binary, a run of the guest, src/ or any test, and nothing imports another oracle.
#
# Tape digest. The guest replays the v0.6 literal pad tape and must draw the same pixels and drive the same rumble as the v0.6
# guest, so the digest line is the v0.6 literal: 19 fields, each 640 samples x 2 bytes (the guest header: ROW_WORDS 320 words of
# 4 bytes) by 240 rows (a 480-row interlaced picture shows 240 rows per field), and the two 64-bit FNV-1a values below. The two
# hash literals are copied from the published v0.6 tape derivation (tools/si_reference.py --tape-digest, run once by the
# author when this amendment was written); the canonical gate (tools/check.py irq_output_expected) compares this line with that
# live derivation on every run, so a stale literal here cannot pass.
GUEST_FIELDS = 19
GUEST_ROW_BYTES = 320 * 4
GUEST_FIELD_ROWS = 480 // 2
TAPE_FNV1A64 = 0x015C5382976E4725
TAPE_RUMBLE_FNV1A64 = 0x1C7EB80BD0D93265


def tape_digest(fields=GUEST_FIELDS, pixels=TAPE_FNV1A64, rumble=TAPE_RUMBLE_FNV1A64):
    return {"bytes": fields * GUEST_ROW_BYTES * GUEST_FIELD_ROWS, "fields": fields, "fnv1a64": "%016x" % pixels,
            "rumble_fnv1a64": "%016x" % rumble}


def tape_digest_line():
    return json.dumps(tape_digest(), sort_keys=True)


def tape_digest_matches(text):
    """True when `text` is exactly the oracle's digest line (the self-test mutation control feeds it changed lines)."""
    try:
        return json.loads(text) == tape_digest()
    except ValueError:
        return False


# Handler counters. The guest runs the window of GUEST_FIELDS fields, END_RETIRED retired instructions of the nominal timing
# regime (the field length in half-lines, 36 ticks per sample, 429 samples per half-line, 3 ticks per retired instruction).
# Observation points, stated once (the consumers that compare a number say which point they read):
#   vi_entries, si_entries, dec_entries, spurious_entries, frame_word: the values the guest publishes into mailbox words 20 to 25
#       when it reaches its done label, which is right after the handler return that brought the frame word to the target (9);
#   ext_entries: the taken external-entry counter of the inspector at the end of the window (every entry of the whole window,
#       including those after the guest published and went idle with EE set).
# Derivation (each rule is quoted from the guest header comment, source C):
#   * DI0 is programmed with target line 1 and DI1 with target line 0x107 (263), both with HCT 1 under the nominal 429 width, so
#     the VI schedule closed form gives their raise fetches; each raise is one external entry because the handler acknowledges
#     all four DI registers by exact constants and the next raise of either is millions of instructions later;
#   * the frame word adds the DI0 interrupt status bit at each entry, so it counts DI0 raises; the guest finishes when it reaches
#     FRAMES + 1 = 9, so done is the entry of the ninth DI0 raise and the mailbox counts everything raised up to and including it;
#   * the decrementer is armed with dec_arm_guest, the handler re-arms nothing, and a later arming only moves the deadline later,
#     so arming at index 0 is the earliest case: no entry if even that deadline is beyond the window;
#   * the SI line is (RDSTINT and the read-status mask) or (TCINT and the transfer-complete mask) and both masks live in SICOMCSR
#     (SI document, Transfers and register file); the guest never stores SICOMCSR (its SI stores are OUTBUF, the poll word, the
#     status/copy request and, in the handler, the PI mask), the masks stay at their reset value 0, so the line is 0 even with
#     RDSTINT and TCINT both set and SI entries are 0 by this rule, not by a typed literal;
#   * spurious entries are those whose PI cause shows neither the VI nor the SI bit; every entry here is raised by a DI status
#     whose line is the VI cause bit until the acknowledge, so the count is 0.
# Declared bounds (not measured from any guest run): setup before the first possible raise, one frame body, and the finishing
# stores. They only have to be far below the quantities they are compared with.
GUEST_PAIRS = 4
GUEST_FRAMES = 2 * GUEST_PAIRS
GUEST_DI = ((1, 1), (263, 1))               # (VCT, HCT) of DI0 and DI1 as the guest programs them (header, setup)
GUEST_SETUP_RETIRED_MAX = 100_000
GUEST_BODY_RETIRED_MAX = 100_000
GUEST_FINISH_RETIRED_MAX = 10_000
SICOMCSR_MASK_RESET = (0, 0)                # (read-status mask, transfer-complete mask) after reset; only a SICOMCSR store changes them


def guest_end_retired(fields=GUEST_FIELDS):
    width, length = vi_field_plan(VI_NOMINAL, 0)
    ticks = fields * length * VI_SAMPLE_TICKS_PER_SAMPLE * width
    require(ticks % TICKS_PER_RETIRED == 0, "the window is a whole number of retired instructions")
    return ticks // TICKS_PER_RETIRED


def guest_counters(p=MODEL, fields=GUEST_FIELDS, di=GUEST_DI, si_masks=SICOMCSR_MASK_RESET, dec_value=0x00F00000,
                   frame_target=GUEST_FRAMES + 1):
    end = guest_end_retired(fields)
    raises = []
    for kind, (vct, hct) in zip(("di0", "di1"), di):
        for fetch in vi_di_raise_fetches(vct, hct, VI_NOMINAL, 4 * fields):
            if fetch < end:
                raises.append((fetch, kind))
    raises.sort()
    dis0 = [fetch for fetch, kind in raises if kind == "di0"]
    # The reset-enabled DI schedules (L-05) never raise: the guest replaces all four DI programs before any of them can.
    for k in range(4):
        reset = vi_di_raise_fetches(VI_DI_RESET_VCT[k], VI_DI_RESET_HCT[k], VI_NOMINAL, 1) if VI_DI_RESET_ENABLE[k] else []
        require(not reset or reset[0] > GUEST_SETUP_RETIRED_MAX, "a reset-enabled DI would fire during the guest setup")
    require(raises and raises[0][0] > GUEST_SETUP_RETIRED_MAX, "the first raise precedes the end of the guest setup")
    gaps = [b[0] - a[0] for a, b in zip(raises, raises[1:])]
    require(all(g > GUEST_BODY_RETIRED_MAX for g in gaps), "two raises are close enough to share an entry")
    require(len(dis0) >= frame_target, "the window never reaches the frame word target")
    done = dis0[frame_target - 1]
    require(not any(done < f <= done + GUEST_FINISH_RETIRED_MAX for f, _ in raises), "a raise falls inside the finishing stores")
    published = [r for r in raises if r[0] <= done]
    dec_first = dec_closed_first_pending(p, dec_value, 0, 1 << 62)
    dec_published = 1 if dec_first is not None and dec_first <= done else 0
    si_line_state = si_line(1, si_masks[0], 1, si_masks[1])      # the most favorable flags: both source flags set
    si_entries = sum(1 for _ in published if si_line_state)
    vi_bit = 1                                                   # an entry raised by a DI status shows the VI cause bit
    spurious = sum(1 - (vi_bit | int(si_line_state)) for _ in published)
    return {"vi_entries": len(published), "si_entries": si_entries, "dec_entries": dec_published,
            "spurious_entries": spurious, "ext_entries": len(raises), "frame_word": frame_target}


def guest_counters_line():
    return json.dumps(guest_counters(), sort_keys=True)


# Phase 21 ISR guest layout, authored from the guest startup design (the routine order and instruction counts of the
# draft startup file and the link script contract), never from a compiled product: the two vector words and the sixty-four
# flip-table words (sixteen sets of four, indexed by the frame word) the installed fixture must carry.
#   Declared assembly starts at the text base 0x80003100: _start (lis, ori, bl, b = 4 words), then irq_enable (4),
#   irq_arm_dec (2), io_barrier (2) and mem_sync (2), then the external handler (66 words), then the decrementer handler.
GUEST_TEXT_BASE = 0x80003100
GUEST_VECTOR_EXT = 0x80000500
GUEST_VECTOR_DEC = 0x80000900
GUEST_START_WORDS = 4
GUEST_HELPER_WORDS = 4 + 2 + 2 + 2
GUEST_ISR_EXT_WORDS = 66
GUEST_BUFFERS = (0x00100000, 0x01000000)       # physical bases of the cached buffers at 0x80100000 and 0x81000000
GUEST_ROW_BYTES = 1280                          # 640 samples x 2 bytes: the bottom field starts one row below the top
VI_PAGE_FLAG = 0x1000                           # high-half flag: the base is stored pre-shifted right by 5


def vi_base_halves(physical, row_bytes):
    """The four low-16-bit register halves (top high, top low, bottom high, bottom low) that give a field base."""
    halves = []
    for base in (physical, physical + row_bytes):
        if physical >= 1 << 24:
            value, flag = base >> 5, VI_PAGE_FLAG
        else:
            value, flag = base, 0
        halves += [flag | (value >> 16), value & 0xFFFF]
    return halves


# Flip-table derivation (owner decision R-01, plan 21-03.1). The handler indexes the table by the frame word (the count of DI0
# raises it has seen), sixteen sets of four words. Which buffer each set must show comes from two independent inputs, never
# from a guest run or a compiled product: the per-field displayed-buffer letters of the v0.6 guest, a literal authored by the
# SI oracle's own flip model (fixtures/si/oracle.json, key displayed_buffers, copied here), and the DI0 raise schedule that
# guest_counters already uses. Serial s (1 to GUEST_FIELDS) shows the picture drawn while the frame word was the count of DI0
# raises at a retired count strictly below s field lengths: a raise exactly on a field boundary is first seen by the next
# serial because the handler flips right after the boundary. The set for frame word j shows the letter shared by every serial
# whose frame word is j; two disagreeing serials refuse the derivation, and a frame word no serial reaches shows buffer A.
GUEST_DISPLAYED_BUFFERS = "AABBAABBAABBAABBAAA"
GUEST_FLIP_SETS = 16


def guest_frame_words(fields=GUEST_FIELDS, inclusive=False):
    """The frame word each field serial 1..fields shows. `inclusive` is the rejected boundary convention (control only)."""
    end = guest_end_retired(fields)
    require(end % fields == 0, "the window is a whole number of field lengths")
    length = end // fields
    vct, hct = GUEST_DI[0]
    raises = vi_di_raise_fetches(vct, hct, VI_NOMINAL, 4 * fields)
    return [sum(1 for fetch in raises if (fetch <= s * length if inclusive else fetch < s * length)) for s in range(1, fields + 1)]


def guest_set_letters(letters=GUEST_DISPLAYED_BUFFERS, frame_words=None):
    """The buffer letter of each flip-table set j = 0..GUEST_FLIP_SETS-1."""
    frame_words = guest_frame_words() if frame_words is None else frame_words
    require(len(letters) == GUEST_FIELDS == len(frame_words), "the displayed-letter literal must have one letter per field")
    require(all(letter in "AB" for letter in letters), "a displayed-buffer letter is A or B")
    require(all(0 <= word < GUEST_FLIP_SETS for word in frame_words), "a frame word is outside the flip table")
    result = []
    for j in range(GUEST_FLIP_SETS):
        shown = {letters[i] for i, word in enumerate(frame_words) if word == j}
        require(len(shown) <= 1, "frame word %d is shown with both buffers" % j)
        result.append(shown.pop() if shown else "A")
    return result


def guest_flip_table_words(letters=GUEST_DISPLAYED_BUFFERS, frame_words=None):
    words = []
    for letter in guest_set_letters(letters, frame_words):
        words += vi_base_halves(GUEST_BUFFERS["AB".index(letter)], GUEST_ROW_BYTES)
    return words


def guest_layout():
    ext_at = GUEST_TEXT_BASE + 4 * (GUEST_START_WORDS + GUEST_HELPER_WORDS)
    dec_at = ext_at + 4 * GUEST_ISR_EXT_WORDS
    return {"vector_words": {"ext": asm("b %d" % (ext_at - GUEST_VECTOR_EXT)),
                             "dec": asm("b %d" % (dec_at - GUEST_VECTOR_DEC))},
            "flip_table_words": guest_flip_table_words()}


def guest_layout_line():
    return json.dumps(guest_layout(), sort_keys=True)


GUEST_WAIT_PC = GUEST_TEXT_BASE + 4 * (GUEST_START_WORDS - 1)   # the last _start word is the branch-to-self the guest ends in


def guest_end_state(p=MODEL, fields=GUEST_FIELDS, dec_value=0x00F00000):
    """The inspector state at the end of the 19-field window, derived from the DI schedule and the entry and rfi rules.

    The guest finishes (frame word reached, finishing stores done) long before the last DI raise, then spins on the
    branch-to-self at GUEST_WAIT_PC with EE set (MSR 0x8000). The last raise is taken there: SRR0 is the spin address and
    SRR1 is the entry mask of MSR 0x8000. The external handler is straight line code of GUEST_ISR_EXT_WORDS words (one
    vector branch more), so it has acknowledged the source and returned by the rfi well inside the window: MSR is
    restored from SRR1 and nothing is pending (no raise follows the last one, the decrementer is armed beyond the window).
    The decrementer read is the armed value minus the time base elapsed since the arming instruction; that instruction
    is within the first GUEST_SETUP_RETIRED_MAX retired instructions, so the value lies between the two reads below.
    Returns the exact fields and the inclusive dec_value bounds; set and read counts are the v0.6 tape length and are
    not modeled here."""
    end = guest_end_retired(fields)
    last = 0
    for vct, hct in GUEST_DI:
        for fetch in vi_di_raise_fetches(vct, hct, VI_NOMINAL, 4 * fields):
            if fetch < end:
                last = max(last, fetch)
    require(end - last > GUEST_ISR_EXT_WORDS + 1, "the last raise is too close to the window end for the handler to return")
    require(last > GUEST_SETUP_RETIRED_MAX + 2 * GUEST_FINISH_RETIRED_MAX, "the guest has not reached its final spin")
    require(dec_closed_first_pending(p, dec_value, 0, 1 << 62) > end, "the decrementer fires inside the window")
    taken = entry(p, EE, GUEST_WAIT_PC, OFFSET_EXT)
    back = rfi(p, taken["msr"], taken["srr0"], taken["srr1"])
    require(back["pc"] == GUEST_WAIT_PC, "the rfi does not return to the spin")
    return {"pending": 0, "msr": back["msr"], "srr0": taken["srr0"], "srr1": taken["srr1"],
            "dec_value_min": dec_closed_read(dec_value, 0, end),
            "dec_value_max": dec_closed_read(dec_value, GUEST_SETUP_RETIRED_MAX, end)}


def guest_end_state_line():
    return json.dumps(guest_end_state(), sort_keys=True)


def guest_tags():
    counters = guest_counters()
    return {"guest_" + name: value for name, value in counters.items()}


# --- self-test -----------------------------------------------------------------------------------------------

def hand_cases(p):
    """(name, condition) pairs checked against literals derived by hand in the comments."""
    cases = []

    def case(name, condition):
        cases.append((name, bool(condition)))

    # Masks rebuilt from bit lists equal the locked literals (the only place those hex values appear).
    case("mask_srr1_entry", p.srr1_mask == 0x87C0FFFF)
    case("mask_entry_clear", p.entry_clear == 0x4EF36)
    case("mask_rfi_restore", p.restore == 0xFF73)
    case("class_partition_disjoint", MSR_STORABLE & MSR_REFUSED == 0 and CLASS_BEHAVIOR[0] in ("EE",))
    case("class_masks_exact", MSR_STORABLE == 0xB936 and MSR_REFUSED == 0x54641)  # hand sums: 0x40000+0x10000+0x4000+0x400+0x200+0x40+1
    case("every_bit_in_one_class", set(CLASS_BEHAVIOR + CLASS_INERT + CLASS_REFUSED) == set(MSR_VALUE)
         and len(CLASS_BEHAVIOR + CLASS_INERT + CLASS_REFUSED) == len(MSR_VALUE))
    case("entry_mask_covers_storable", MSR_STORABLE & ~p.srr1_mask == 0)
    # Encoders (fields derived by hand in known_answers).
    case("enc_nop", asm("nop") == 0x60000000)
    case("enc_blr", asm("blr") == 0x4E800020)
    case("enc_mtlr", asm("mtlr r0") == 0x7C0803A6)
    case("enc_mflr", asm("mflr r0") == 0x7C0802A6)
    case("enc_lis_ori", asm("lis r3,0x8000") == 0x3C608000 and asm("ori r3,r3,0x8000") == 0x60638000)
    case("enc_stw_lwz", asm("stw r5,8(r4)") == 0x90A40008 and asm("lwz r5,8(r4)") == 0x80A40008)
    case("enc_b_bl", asm("b 8") == 0x48000008 and asm("bl -4") == 0x4BFFFFFD)
    case("enc_li_neg", asm("li r3,-1") == 0x3860FFFF)
    case("enc_sync_isync", asm("sync") == 0x7C0004AC and asm("isync") == 0x4C00012C)
    case("enc_simplified_forms_agree", asm("mtdec r3") == asm("mtspr dec,r3") and asm("mfsrr1 r4") == asm("mfspr r4,srr1"))
    case("row_assembly_matches_tags", assemble_row("int_tracer_handler")[1] == word_value("w_rfi")
         and word_value("w_mtmsr_r3") == asm("mtmsr r3"))
    # Entry and rfi.
    e = entry(p, 0x8000, 0x80003110, OFFSET_EXT)
    case("entry_ee_only", e["srr1"] == 0x8000 and e["msr"] == 0 and e["vector"] == 0x80000500 and e["srr0"] == 0x80003110)
    e = entry(p, MSR_STORABLE, 0x80000000, OFFSET_DEC)
    case("entry_all_storable", e["srr1"] == 0xB936 and e["msr"] == 0x1000 and e["vector"] == 0x80000900)
    case("entry_keeps_me_only", entry(p, MSR_VALUE["ME"], 0, OFFSET_EXT)["msr"] == MSR_VALUE["ME"])
    case("entry_clears_each_cleared_bit", all(entry(p, MSR_VALUE[n], 0, OFFSET_EXT)["msr"] == 0 for n in ENTRY_CLEARED_NAMES))
    case("entry_ile_copies_to_le", entry(p, MSR_VALUE["ILE"], 0, OFFSET_EXT)["msr"] == MSR_VALUE["ILE"] | MSR_VALUE["LE"])  # ILE is not altered by entry
    r = rfi(p, 0, 0x80003103, 0x8000)
    case("rfi_restores_ee_and_aligns", r["msr"] == 0x8000 and r["pc"] == 0x80003100)
    case("rfi_all_storable", rfi(p, 0, 0, MSR_STORABLE)["msr"] == 0xB932)
    case("rfi_keeps_unrestored_pm", rfi(p, MSR_VALUE["PM"], 0, 0)["msr"] == MSR_VALUE["PM"])
    case("rfi_garbage_refused", rfi_refused(0x4000) and rfi_refused(0x1) and not rfi_refused(0xB936))
    case("mtmsr_refusals", all(mtmsr_refused(MSR_VALUE[n]) for n in CLASS_REFUSED) and not mtmsr_refused(MSR_STORABLE))
    case("mtmsr_masks_reserved", mtmsr_store(0xFFFFFFFF & ~MSR_REFUSED) == MSR_STORABLE)
    case("delivery_ee_gate", delivery(p, 0, 1, 1) is None and delivery(p, EE, 0, 0) is None)
    case("delivery_external_first", delivery(p, EE, 1, 1) == OFFSET_EXT and delivery(p, EE, 0, 1) == OFFSET_DEC)
    case("clock_model", tb_at(0) == 0 and tb_at(3) == 0 and tb_at(4) == 1 and tb_at(44) == 11)
    # DEC: closed form against brute force.
    for value in DEC_TABLE:
        case("dec_agree_%d" % value, all(dec_agreement(p, value, i) for i in DEC_INDEXES))
    case("dec_sign_bit_refused", all(dec_refused(v) for v in DEC_REFUSED_TABLE) and not dec_refused(0x7FFFFFFF))
    case("dec_random_2000", dec_random_failures(p) == 0)
    # The epoch walk against a per-tick simulation of a narrow counter, then the 32-bit anchors by hand.
    case("dec_epoch_walk_width8", all(dec_epoch_state(t, 8) == dec_epoch_brute(t, 8) for t in range(0, 1100)))
    case("dec_epoch_walk_known", dec_epoch_state((3 << 32) + 5) == (3 << 32, 1, 4 << 32, 0xFFFFFFFF - 5) and
         dec_epoch_state((1 << 32) - 1) == (0, 0, 1 << 32, 0) and dec_epoch_state(2 << 32) == (2 << 32, 1, 3 << 32, 0xFFFFFFFF))
    case("dec_read_wrap", dec_closed_read(0, 0, 4) == 0xFFFFFFFF and dec_brute_read(0, 0, 8) == 0xFFFFFFFE)
    # Scenarios against literals derived by hand (see known answers for the derivations).
    t = evaluate(p, SCENARIOS["tracer"])
    case("scn_tracer", len(t["deliveries"]) == 1 and t["deliveries"][0] == {"vec": 0x80000500, "before": 3,
         "srr0": 0x8000310C, "srr1": 0x8000, "msr": 0} and t["retired"] == 6 and t["msr"] == 0x8000
         and t["pc"] == 0x80003110 and t["ext"] == 1 and t["ticks"] == 18)
    t = evaluate(p, SCENARIOS["ee_gate"])
    case("scn_ee_gate", [d["before"] for d in t["deliveries"]] == [4] and t["deliveries"][0]["srr0"] == 0x80003110
         and t["pc"] == 0x80000508 and t["msr"] == 0)
    t = evaluate(p, SCENARIOS["enable_pending"])
    case("scn_enable_pending", [d["before"] for d in t["deliveries"]] == [1] and t["deliveries"][0]["srr0"] == 0x80003104)
    t = evaluate(p, SCENARIOS["entry_line"])
    case("scn_entry_line", [d["before"] for d in t["deliveries"]] == [2] and t["deliveries"][0]["srr0"] == 0x80003108)
    t = evaluate(p, SCENARIOS["reentry"])
    case("scn_reentry", [d["before"] for d in t["deliveries"]] == [1, 2, 3] and t["ext"] == 3
         and all(d["srr0"] == 0x80003104 for d in t["deliveries"]) and t["msr"] == 0x8000 and t["pc"] == 0x80003104)
    t = evaluate(p, SCENARIOS["storm"])
    case("scn_storm_bounded", t["ext"] == 63 and t["retired"] == 64 and t["ticks"] == 192)
    t = evaluate(p, SCENARIOS["dec_ext_priority"])
    case("scn_dec_ext_priority", [(d["vec"], d["before"]) for d in t["deliveries"]] == [(0x80000500, 4), (0x80000900, 5)]
         and t["dec"] == 1 and t["ext"] == 1 and t["pending"] == 0 and t["msr"] == 0x8000 and t["retired"] == 7)
    t = evaluate(p, SCENARIOS["dec_cut"])
    case("scn_dec_cut", [(d["vec"], d["before"], d["srr0"]) for d in t["deliveries"]] == [(0x80000900, 4, 0x80003110)]
         and t["dec"] == 1)
    t = evaluate(p, SCENARIOS["dec_tracer"])
    case("scn_dec_tracer", [(d["vec"], d["before"], d["srr0"], d["srr1"], d["msr"]) for d in t["deliveries"]]
         == [(0x80000900, 8, 0x80003120, 0x8000, 0)] and t["dec"] == 1 and t["ext"] == 0 and t["retired"] == 11
         and t["pc"] == 0x80003124 and t["msr"] == 0x8000 and t["ticks"] == 33 and t["pending"] == 0)
    case("row_dec_tracer_words", len(ROWS["int_dec_main"]) == 11 and assemble_row("int_dec_main")[4] == word_value("w_mtspr_dec_r3")
         and assemble_row("int_dec_handler") == assemble_row("int_tracer_handler"))
    t = evaluate(p, SCENARIOS["refuse_mtmsr"])
    case("scn_refuse_mtmsr", t["refused"] == (0, "mtmsr") and t["retired"] == 0 and t["msr"] == 0)
    t = evaluate(p, SCENARIOS["refuse_rfi"])
    case("scn_refuse_rfi", t["refused"] == (1, "rfi") and t["retired"] == 1 and t["srr1"] == 0x4000)
    # Stage 19d scenarios against literals derived by hand (index 2 is the mtmsr; PC0 = 0x80003100).
    t = evaluate(p, SCENARIOS["ee_clear"])
    case("scn_ee_clear", not t["deliveries"] and t["retired"] == 8 and t["ticks"] == 24 and t["msr"] == 0
         and t["pc"] == 0x80003120)
    for name, index in (("srr0_b", 4), ("srr0_bdnz", 6), ("srr0_blr", 7)):
        t = evaluate(p, SCENARIOS[name])
        case("scn_" + name, [(d["before"], d["srr0"]) for d in t["deliveries"]] == [(index, 0x80003140)]
             and t["pc"] == 0x80000500 + 4 * (SCENARIOS[name]["budget"] - index))
    t = evaluate(p, SCENARIOS["storm3"])
    case("scn_storm3", t["ext"] == 61 and t["retired"] == 64 and t["ticks"] == 192
         and all(d["srr0"] == 0x8000310C for d in t["deliveries"]))
    t = evaluate(p, SCENARIOS["reentry3"])
    case("scn_reentry3", [d["before"] for d in t["deliveries"]] == [3, 4, 5, 6] and t["msr"] == 0x8000
         and t["pc"] == 0x8000310C)
    t = evaluate(p, SCENARIOS["vfault"])
    case("scn_vfault", [(d["vec"], d["before"], d["srr0"], d["srr1"], d["msr"]) for d in t["deliveries"]]
         == [(0x80000500, 3, 0x8000310C, 0x8000, 0)])
    t = evaluate(p, SCENARIOS["rfi_clear"])
    case("scn_rfi_clear", [d["before"] for d in t["deliveries"]] == [3] and t["msr"] == 0 and t["srr1"] == 0
         and t["retired"] == 8 and t["pc"] == 0x80003114)
    t = evaluate(p, SCENARIOS["ee_vanish"])
    case("scn_ee_vanish", not t["deliveries"] and t["retired"] == 6 and t["msr"] == 0x8000 and t["pc"] == 0x80003118
         and t["ext"] == 0)
    case("scn_emask", all(evaluate(p, SCENARIOS["emask_" + n])["deliveries"][0]["msr"] == (0x1000 if n in ("me", "all") else 0)
                          and evaluate(p, SCENARIOS["emask_" + n])["deliveries"][0]["srr1"]
                          == (0xB936 if n == "all" else EE | (MSR_VALUE[n.upper()] if n != "ee" else 0))
                          for n in ("ee", "ir", "dr", "fp", "me", "fe0", "fe1", "pm", "ri", "all")))
    case("enc_dlv_rows", assemble_row("int_dlv_srr0_bdnz")[5] == 0x4200002C and assemble_row("int_dlv_srr0_blr")[5] == 0x7C8803A6
         and assemble_row("int_dlv_srr0_b")[3] == 0x48000034)
    case("enc_sc", asm("sc") == 0x44000002)      # 17 << 26 = 0x44000000, plus the SC bit 0x2
    case("enc_bdnz", asm("bdnz 0x38") == 0x42000038 and asm("bdnz -8") == 0x4200FFF8)
    case("scn_dec_write_does_not_cancel", evaluate(p, {"budget": 7, "events": [("mtdec", 0, 0), ("mtdec", 5, 1000)]})["pending"] == 1)  # latched at fetch 4, write at 5
    case("registry_resolves_scenario_and_word_ids", resolve("sc_storm_ext", p) == 63 and resolve("w_mtmsr_r3", p) == 0x7C600124
         and resolve("dec_deadline_w10_i0", p) == 44 and resolve("no_such_id", p) is None)
    # Plan 20-04: PI constants, the line formulas and the VI scenario against literals derived by hand.
    case("enc_sth_stw_pi", asm("sth r4,0x2030(r7)") == 0xB0872030 and asm("stw r3,0x3004(r7)") == 0x90673004
         and asm("lis r7,0xCC00") == 0x3CE0CC00 and asm("lwz r8,0x3000(r7)") == 0x81073000)
    case("pi_constants", (PI_CAUSE_ADDR, PI_MASK_ADDR, PI_SI_BIT, PI_VI_BIT, PI_BIT16, PI_MASK_WIDTH, PI_MASK_RESET, DI_ENABLE_BIT)
         == (0xCC003000, 0xCC003004, 8, 256, 65536, 16383, 0, 4096))
    case("pi_cause_values", (pi_cause(0, 0), pi_cause(1, 0), pi_cause(0, 1), pi_cause(1, 1)) == (0x10000, 0x10100, 0x10008, 0x10108))
    case("pi_mask_store_width", pi_mask_store(0xFFFFFFFF) == 0x3FFF and pi_mask_store(0x4000) == 0 and pi_mask_store(0x2000) == 0x2000)
    case("vi_line_formula", vi_line((1, 0, 0, 0), (1, 0, 0, 0)) and not vi_line((1, 0, 0, 0), (0, 1, 1, 1))
         and not vi_line((0, 0, 0, 0), (1, 1, 1, 1)) and vi_line((0, 0, 1, 0), (0, 0, 1, 0)))
    case("ext_line_formula", ext_line(1, 0, 0) and ext_line(0, 0x10108, 0x100) and not ext_line(0, 0x10100, 0x8)
         and not ext_line(0, 0x10000, 0x3FFF) and not ext_line(0, 0x10100, 0))
    case("vi_first_fetch_known", (vi_di_first_fetch(2, 1), vi_di_first_fetch(3, 430), vi_di_first_fetch(4, 430),
                                   vi_di_first_fetch(5, 1)) == (10296, 25740, 36036, 41184))
    case("si_line_formula", si_line(1, 1, 0, 0) and si_line(0, 0, 1, 1) and not si_line(1, 0, 0, 0) and not si_line(0, 1, 0, 1)
         and not si_line(0, 0, 0, 0) and si_line(1, 1, 1, 0))
    case("si_first_fetch_known", si_tcint_first_fetch(8) == 9)
    case("enc_si_rows", assemble_row("int_si_main")[8] == 0x90676434 and assemble_row("int_si_main")[3] == 0x3C604003
         and assemble_row("int_si_handler")[1] == 0x3D20C000 and assemble_row("int_si_main")[4] == 0x60630801)
    t = evaluate(p, SCENARIOS["si_tracer"])
    case("scn_si_tracer", [(d["vec"], d["before"], d["srr0"], d["srr1"], d["msr"]) for d in t["deliveries"]]
         == [(0x80000500, 9, 0x80003124, 0x8000, 0)] and t["ext"] == 1 and t["retired"] == 17
         and t["pc"] == 0x80003124 and t["msr"] == 0x8000 and t["ticks"] == 51 and t["cause"] == 0x10008)
    t = evaluate(p, SCENARIOS["vi_tracer"])
    case("scn_vi_tracer", [(d["vec"], d["before"], d["srr0"], d["srr1"], d["msr"]) for d in t["deliveries"]]
         == [(0x80000500, 10296, 0x80003128, 0x8000, 0)] and t["ext"] == 1 and t["retired"] == 10304
         and t["pc"] == 0x80003128 and t["msr"] == 0x8000 and t["ticks"] == 30912 and t["cause"] == 0x10100)
    case("row_vi_words", len(ROWS["int_vi_main"]) == 11 and len(ROWS["int_vi_handler"]) == 4
         and assemble_row("int_vi_main")[10] == 0x48000000 and assemble_row("int_vi_handler")[3] == 0x4C000064)
    case("int_pending_bits_rule", [int_pending_bits(m, l, d) for m in (0, EE) for l in (0, 1) for d in (0, 1)] == [0, 2, 1, 3, 0, 6, 5, 7]
         and (INT_PENDING_EXTERNAL, INT_PENDING_DECREMENTER, INT_PENDING_DELIVERABLE) == (1, 2, 4))
    case("int_state_layout_rule", [o for _, o in INT_STATE_OFFSETS] == [0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 48]
         and INT_STATE_SIZE == 10 * 4 + 2 * 8 and all(o % 4 == 0 for _, o in INT_STATE_OFFSETS[:10])
         and all(o % 8 == 0 for _, o in INT_STATE_OFFSETS[10:]) and INT_STATE_OFFSETS[-1][1] + 8 == INT_STATE_SIZE)
    case("vi_6c_store_rule", (vi_6c_store(1), vi_6c_store(0xFFFE), vi_6c_store(0xFFFF), vi_6c_store(0x10001), vi_6c_store(0)) == (1, 0, 1, 1, 0)
         and VI_6C_RESET == 0 and VI_6C_ADDR == 0xCC00206C and VI_6E_HOLE == VI_6C_OFFSET + 2)
    case("enc_vi6c_rows", assemble_row("int_vi6c_main") == [0x3CE0CC00, 0x38600001, 0xB067206C, 0xA107206C, 0x3860FFFE, 0xB067206C,
                                                            0xA127206C, 0x3860FFFF, 0xB067206C, 0xA147206C, 0x60000000])
    # Plan 20-06, schedules (closed forms against a half-line stepping brute force, hand-computed worked examples).
    case("vi_regime_lengths", VI_NOMINAL == ((0, 429, 525, 525),) and VI_REPROG[1] == (1, 342, 53, 53)
         and vi_field_plan(VI_REPROG, 0) == (429, 525) and vi_field_plan(VI_REPROG, 3) == (342, 53)
         and (vi_clamp_hlw(341), vi_clamp_hlw(342), vi_clamp_hlw(511), vi_clamp_hlw(512)) == (429, 342, 511, 429)
         and (vi_clamp_field_length(0), vi_clamp_field_length(1), vi_clamp_field_length(2047), vi_clamp_field_length(2048)) == (525, 1, 2047, 525))
    case("vi_grid_agreement", vi_grid_failures() == 0)
    case("vi_grid_catches_off_by_one", vi_grid_failures(mutate=1) > 0)
    case("vi_fetch_agreement", vi_fetch_failures() == 0)
    case("vi_nominal_matches_first_fetch", all(vi_di_raise_fetches(v, h, VI_NOMINAL, 1)[0] == vi_di_first_fetch(v, h)
                                               for v, h in ((2, 1), (3, 430), (4, 430), (5, 1), (263, 430))))
    case("vi_ambiguous_field_start_refused", _refused_both(263, 400) == [True, True] and _refused_both(2, 400) == [False, False])
    case("si_poll_grid_agreement", si_grid_failures() == 0)
    case("si_tcint_agreement", si_tcint_failures() == 0)
    case("vi_jump_rule_shape", vi_di_raise_ticks(3, 1, VI_NOMINAL, 1, (10400, 40000)) == [70888]
         and vi_di_raise_ticks(2, 1, VI_NOMINAL, 1, (10400, 40000)) == [30888]
         and vi_di_raise_ticks(3, 1, VI_NOMINAL, 1, (10400, 31200)) == [61776 + 31200 - 30888])
    # Plan 20-06, scenario catalog (the headline values are hand-computed in known_answers).
    case("row_lines_words", all(len(ROWS["int_lines_di%d_main" % k]) == 11 for k in range(4)) and len(ROWS["int_lines_or_main"]) == 14
         and len(ROWS["int_lines_disabled_main"]) == 17 and len(ROWS["int_lines_ee_main"]) == 14 and len(ROWS["int_lines_split_nominal_main"]) == 14
         and len(ROWS["int_lines_split_reprog_main"]) == 18 and len(ROWS["int_lines_si_poll_main"]) == 15
         and len(ROWS["int_lines_6c_access_main"]) == len(ROWS["int_lines_6c_noop_main"]) == 14)
    case("row_lines_encodings", assemble_row("int_lines_or_handler")[3] == 0x42000000 and assemble_row("int_lines_or_handler")[2] == 0x7C8903A6
         and assemble_row("int_lines_disabled_main")[13] == 0xA0000000 | (10 << 21) | (7 << 16) | 0x2030 | 0 and asm("li r4,0x9002") == 0x38809002
         and asm("lhz r10,0x2030(r7)") == 0xA1472030 and asm("bdnz 0") == 0x42000000)
    case("row_lines_di0_equals_vi_rows", assemble_row("int_lines_di0_main") == assemble_row("int_vi_main")
         and assemble_row("int_lines_di0_handler") == assemble_row("int_vi_handler"))
    case("row_lines_6c_pair_same_length", len(ROWS["int_lines_6c_access_main"]) == len(ROWS["int_lines_6c_noop_main"])
         and assemble_row("int_lines_6c_noop_main")[7:10] == [asm("nop")] * 3
         and [i for i, (a, b) in enumerate(zip(ROWS["int_lines_6c_access_main"], ROWS["int_lines_6c_noop_main"])) if a != b] == [7, 8, 9])
    case("scn_lines_di0_equals_vi_tracer", all(
        {k: v for k, v in evaluate(p, SCENARIOS["lines_di0"]).items() if k not in ("probes", "entry_cause", "cause")}
        == {k: v for k, v in evaluate(p, SCENARIOS["vi_tracer"]).items() if k not in ("probes", "entry_cause", "cause")} for _ in (0,)))
    case("scn_lines_si_tc_equals_si_tracer", [(d["before"], d["srr0"], d["srr1"], d["msr"]) for d in evaluate(p, SCENARIOS["lines_si_tc"])["deliveries"]]
         == [(d["before"], d["srr0"], d["srr1"], d["msr"]) for d in evaluate(p, SCENARIOS["si_tracer"])["deliveries"]]
         and evaluate(p, SCENARIOS["lines_si_tc"])["ticks"] == evaluate(p, SCENARIOS["si_tracer"])["ticks"])
    case("scn_lines_6c_pair_equal", all(
        {k: v for k, v in evaluate(p, SCENARIOS["lines_6c_access"]).items() if k != "entry_cause"}
        == {k: v for k, v in evaluate(p, SCENARIOS["lines_6c_noop"]).items() if k != "entry_cause"} for _ in (0,)))
    case("scn_lines_device_events_gate_line", evaluate(p, {"budget": 6, "devices": True, "events": [
        ("dev_pimask", 0, 0x100), ("dev_di_store", 1, 0, 0x1002), ("mtmsr", 2, EE), ("dev_di_set", 3, 0)]})["deliveries"][0]["before"] == 3
         and not evaluate(p, {"budget": 6, "devices": True, "events": [("dev_pimask", 0, 0), ("dev_di_store", 1, 0, 0x1002), ("mtmsr", 2, EE),
                                                                      ("dev_di_set", 3, 0)]})["deliveries"]
         and not evaluate(p, {"budget": 6, "devices": True, "events": [("dev_pimask", 0, 0x100), ("dev_di_store", 1, 0, 0x0002), ("mtmsr", 2, EE),
                                                                      ("dev_di_set", 3, 0)]})["deliveries"])
    case("scn_lines_status_store_rule", evaluate(p, {"budget": 5, "devices": True, "probes": (4,), "events": [
        ("dev_di_set", 0, 0), ("dev_di_store", 1, 0, 0x9002), ("dev_di_store", 2, 1, 0x1003), ("dev_di_store", 3, 0, 0x1002)]})["probes"][0]["di"]
         == [0x1002, 0x1003, 0, 0])
    case("scn_lines_si_rules", evaluate(p, {"budget": 8, "devices": True, "probes": (2, 4, 7), "events": [
        ("dev_comcsr", 0, 0x40000001), ("dev_comcsr", 2, 0xC0000000), ("dev_comcsr", 4, 0x08000000), ("dev_rdst_set", 5), ("dev_inbuf_read", 6)]})["probes"]
         and [pr["intsr"] for pr in evaluate(p, {"budget": 8, "devices": True, "probes": (1, 3, 6, 7), "events": [
             ("dev_comcsr", 0, 0x40000001), ("dev_comcsr", 2, 0xC0000000), ("dev_comcsr", 4, 0x08000000), ("dev_rdst_set", 5),
             ("dev_inbuf_read", 6)]})["probes"]] == [0x10008, 0x10000, 0x10008, 0x10000])
    case("tags_schedule_resolve", resolve("di_fetch_v2_h1_w429_n0", p) == 10296 and resolve("di_tick_v2_h1_w429_n1", p) == 16247088
         and resolve("si_poll_fetch_x246_w429_n1", p) == 5312736 and resolve("si_poll_tick_x246_w342_n1", p) == 6463800 + 507 * 12312
         and resolve("di_fetch_v0_h1_w429_n0", p) is None and resolve("di_fetch_v600_h1_w429_n0", p) is None)
    case("lines_clock_jump_inputs", LINES_JUMP_NOMINAL == (10400, 40000) and LINES_JUMP_REPROG == (2706900, 8200000)
         and all(t >= 3 * r for r, t in (LINES_JUMP_NOMINAL, LINES_JUMP_REPROG)))
    # Phase 20.1: physical RAM alias for data words (hand derivations in known_answers).
    case("alias_enc_d_forms", (asm("lis r3,0x1234"), asm("stw r3,0x0A00(r0)"), asm("stw r3,-4(r9)"), asm("stb r3,0x0A00(r0)"),
                               asm("lhz r8,0x0A00(r0)"), asm("sth r3,0x0A00(r0)"), asm("lwz r8,0x0A02(r0)"))
         == (0x3C601234, 0x90600A00, 0x9069FFFC, 0x98600A00, 0xA1000A00, 0xB0600A00, 0x81000A02))
    case("alias_ram_bound_last_word", ALIAS_RAM_SIZE == 0x01800000 and p.alias.ram_size - 4 == 0x017FFFFC
         and resolve("alias_ram_size", p) == 0x01800000 and resolve("alias_cached_x017ffffc", p) == 0x817FFFFC)
    case("alias_rule_shape", alias_reaches(p.alias, "lwz", 0xA00) and alias_reaches(p.alias, "stw", 0x017FFFFC)
         and not alias_reaches(p.alias, "lwz", 0x01800000) and not alias_reaches(p.alias, "lhz", 0xA00)
         and not alias_reaches(p.alias, "fetch", 0xA00) and not alias_reaches(p.alias, "lwz", 0xA00, False)
         and not alias_reaches(p.alias, "lwz", 0x80000A00) and resolve("alias_fault_fetch_e00000a00", p) == 1)
    r = alias_evaluate(p, "int_alias_main")
    case("alias_main_run", r["fault"] is None and (r["regs"][4], r["regs"][6], r["regs"][8], r["regs"][10]) == (0x12345678, 0x12345678, 0xCAFEF00D, 0x12345678)
         and (alias_mem_word(r, 0xA00), alias_mem_word(r, 0xA04), alias_mem_word(r, 0xA10), alias_mem_word(r, 0x017FFFFC)) == (0x12345678, 0, 0xCAFEF00D, 0x12345678))
    r = alias_evaluate(p, "int_alias_dr")
    case("alias_dr_run", r["fault"] is None and r["regs"][6] == 0x10 and r["regs"][5] == 0x5A5AA5A5 and r["msr"] == 0x10
         and alias_mem_word(r, 0xA20) == 0x5A5AA5A5)
    case("alias_data_faults", [alias_evaluate(p, n)["fault"] for n in ALIAS_FAULT_ROWS] == [0, 0, 0, 0, 1, 1, 1]
         and all(resolve(i, p) == 1 for i in ("alias_fault_lwz_e00000a02", "alias_fault_lhz_e00000a00", "alias_fault_sth_e00000a00",
                                              "alias_fault_stb_e00000a00", "alias_fault_lwz_e01800000", "alias_fault_stw_e01800000",
                                              "alias_fault_lwz_e017ffffe")))
    case("alias_legacy_tags", resolve("alias_fault_legacy_lwz_e00000a00", p) == 1 and resolve("alias_fault_legacy_stw_e00000a00", p) == 1
         and alias_evaluate(p, "int_alias_legacy_lwz", False)["fault"] == 0 and alias_evaluate(p, "int_alias_legacy_stw", False)["fault"] == 0)
    case("alias_rows_shape", len([n for n in ROWS if n.startswith("int_alias_")]) == 19 and len(ROWS["int_alias_main"]) == 14
         and len(ROWS["int_alias_dr"]) == 8 and len(ALIAS_IDS) == 51 and all(resolve(i, p) is not None for i in ALIAS_IDS))
    case("alias_enc_indexed_forms", (asm("lwzx r4,r0,r9"), asm("lwzux r6,r11,r12"), asm("stwux r3,r9,r5"), asm("stwu r3,0x0100(r11)"),
                                     asm("stwu r3,-4(r13)")) == (0x7C80482E, 0x7CCB606E, 0x7C69296E, 0x946B0100, 0x946DFFFC))
    case("alias_form_rule_shape", all(alias_reaches(p.alias, k, 0xB00, form=f) for k, f in (("lwz", "x"), ("lwz", "ux"), ("stw", "ux"), ("stw", "u")))
         and not any(alias_reaches(p.alias, k, 0x01800000, form=f) for k, f in (("lwz", "x"), ("lwz", "ux"), ("stw", "ux"), ("stw", "u")))
         and alias_reaches(p.alias, "lwz", 0) and alias_reaches(p.alias, "stw", 0) and not alias_reaches(p.alias, "lwz", 0x7FFFFFFC)
         and not alias_reaches(p.alias, "lwz", 0x01800000) and alias_reaches(p.alias, "lwz", 0xA00, dr=False))
    # Phase 21: the tape digest line and the guest counters (control cases; the hand derivations are in known_answers).
    line = tape_digest_line()
    flipped = lambda text, key: text.replace(tape_digest()[key], "%016x" % (int(tape_digest()[key], 16) ^ 1))
    case("tape_digest_bytes_closed_form", tape_digest()["bytes"] == GUEST_FIELDS * GUEST_ROW_BYTES * GUEST_FIELD_ROWS == 5836800
         and GUEST_ROW_BYTES * GUEST_FIELD_ROWS == 307200)
    case("tape_digest_line_literal", line == '{"bytes": 5836800, "fields": 19, "fnv1a64": "015c5382976e4725", '
         '"rumble_fnv1a64": "1c7eb80bd0d93265"}' and tape_digest_matches(line))
    case("tape_digest_rejects_changed_hash", not tape_digest_matches(flipped(line, "fnv1a64"))
         and not tape_digest_matches(flipped(line, "rumble_fnv1a64")) and not tape_digest_matches(line.replace("19", "18"))
         and not tape_digest_matches("{") and not tape_digest_matches(line.replace("bytes", "byte")))
    base = guest_counters(p)
    case("guest_counters_keys", sorted(base) == ["dec_entries", "ext_entries", "frame_word", "si_entries", "spurious_entries", "vi_entries"]
         and json.loads(guest_counters_line()) == base)
    case("guest_counters_si_is_zero_by_rule", base["si_entries"] == 0 and not si_line(1, SICOMCSR_MASK_RESET[0], 1, SICOMCSR_MASK_RESET[1])
         and guest_counters(p, si_masks=(1, 0))["si_entries"] == base["vi_entries"]
         and guest_counters(p, si_masks=(0, 1))["si_entries"] == base["vi_entries"])
    case("guest_counters_reject_changed_inputs", all(guest_counters(p, **change) != base for change in (
        {"fields": 21}, {"dec_value": 0x00A00000}, {"fields": 21, "frame_target": 10}, {"si_masks": (1, 0)}, {"di": ((1, 1), (1000, 1))})))
    case("guest_counters_spurious_needs_no_vi", base["spurious_entries"] == 0 and base["vi_entries"] == len(
        [f for f in vi_di_raise_fetches(1, 1, VI_NOMINAL, 40) if f <= vi_di_raise_fetches(1, 1, VI_NOMINAL, 40)[8]])
         + len([f for f in vi_di_raise_fetches(263, 1, VI_NOMINAL, 40) if f < vi_di_raise_fetches(1, 1, VI_NOMINAL, 40)[8]]))
    try:
        guest_counters(p, frame_target=10)
        refused = False
    except ValueError:
        refused = True
    case("guest_counters_refuse_unreached_target", refused)
    case("guest_counters_tags_resolve", all(resolve("guest_" + name, p) == value for name, value in base.items()))
    case("guest_dec_deadline_beyond_window", dec_closed_first_pending(p, 0x00F00000, 0, 1 << 62) > guest_end_retired()
         and dec_closed_first_pending(p, 0x00A00000, 0, 1 << 62) < guest_end_retired())
    # Phase 21 unit-control gaps (model amendment 2): scenarios by hand, the legacy rule, the new rows and the REQUIRED lists.
    t = evaluate(p, SCENARIOS["rfi_align"])
    case("scn_rfi_align", [(d["before"], d["srr0"], d["srr1"], d["msr"]) for d in t["deliveries"]] == [(3, 0x8000310C, 0x8000, 0)]
         and (t["srr0"], t["pc"], t["msr"], t["retired"]) == (0x80003143, 0x80003148, 0x8000, 9))
    t = evaluate(p, SCENARIOS["late_enable_storm"])
    case("scn_late_enable_storm", [d["before"] for d in t["deliveries"]] == list(range(105, 200)) and t["retired"] == 200
         and all(d["srr0"] == 0x80003118 for d in t["deliveries"]) and (t["pc"], t["msr"], t["refused"]) == (0x80003118, 0x8000, None))
    t = evaluate(p, SCENARIOS["starved_isr"])
    case("scn_starved_isr", [d["before"] for d in t["deliveries"]] == [10296 + 3 * j for j in range(500)] and t["retired"] == 10296 + 1500
         and t["ext"] == 500 and t["dec"] == 0 and t["refused"] is None and (t["pc"], t["msr"]) == (0x80003128, 0x8000))
    t = evaluate(p, SCENARIOS["wrong_profile"])
    case("scn_wrong_profile", t["refused"] == (2, "mtmsr") and (t["retired"], t["msr"], t["pc"], len(t["deliveries"])) == (2, 0, 0x80003108, 0))
    unlegacy = dict(SCENARIOS["wrong_profile"], legacy=False)
    t = evaluate(p, unlegacy)
    case("wrong_profile_needs_the_rule", t["refused"] is None and [d["before"] for d in t["deliveries"]] == [3])
    case("legacy_label_registered", any(label[0] == "legacy_profile_refuses_exception_forms" for label in LABELS))
    case("irq_unit_required_ids_resolve", all(resolve(i, p) is not None for i in REQUIRED["irq_unit_api.c"])
         and all(resolve(i, p) is not None for i in REQUIRED["irq_guest_api.c"]))
    case("irq_guest_required_rows_exist", len(REQUIRED_ROWS["irq_guest_api.c"]) >= 2 and all(n in ROWS for n in REQUIRED_ROWS["irq_guest_api.c"]))
    anchor = "UINT32_C(0x00000500) /* ref:vec_off_ext */"
    new_rows = ("irq_unit_rfi_align_handler", "irq_unit_late_enable_main", "irq_guest_wrong_profile_main", "irq_guest_starved_main",
                "irq_guest_starved_handler")

    def row_text(name, words):
        return anchor + '\n{"%s", {%s}}' % (name, ", ".join("UINT32_C(0x%08X)" % w for w in words))
    case("new_rows_accepted", all(not check_text(row_text(n, assemble_row(n)), "none.c", p)[0] for n in new_rows))
    case("new_rows_reject_a_changed_word", all(check_text(row_text(n, [w ^ (1 << k) if i == k % len(ROWS[n]) else w
                                                                          for i, w in enumerate(assemble_row(n))]), "none.c", p)[0]
                                               for n in new_rows for k in (0, 5, 16)))
    # Flip-table derivation controls (owner decision R-01): the boundary convention, a changed letter and the table size.
    def refused(function, *arguments, **keywords):
        try:
            function(*arguments, **keywords)
        except ValueError:
            return True
        return False
    letters = GUEST_DISPLAYED_BUFFERS
    case("flip_table_size", len(guest_layout()["flip_table_words"]) == 4 * GUEST_FLIP_SETS == 64
         and 4 * len(guest_layout()["flip_table_words"]) == 256)
    case("flip_inclusive_boundary_refused", refused(guest_set_letters, letters, guest_frame_words(inclusive=True)))
    # One flipped letter inside a pair of serials sharing a frame word is refused; the lone serial 19 changes set 9 visibly.
    case("flip_changed_letter_refused", refused(guest_set_letters, "B" + letters[1:]) and refused(guest_set_letters, letters[:3] + "A" + letters[4:])
         and guest_set_letters(letters[:18] + "B")[9] == "B" and guest_set_letters(letters)[9] == "A")
    case("flip_short_literal_refused", refused(guest_set_letters, letters[:-1]) and refused(guest_set_letters, letters + "A"))
    case("flip_letter_sets_follow_literal", guest_set_letters("AAAAAAAAAAAAAAAAAAA") == ["A"] * GUEST_FLIP_SETS)
    return cases


def _refused_both(vct, hct):
    """For each side (brute force, closed form): True when it stops on the field-start compare-width ambiguity for a width change at field 1."""
    regimes = VI_NOMINAL + (vi_regime(1, 342, 0x0F06, 24, 3, 25, 2),)
    out = []
    for fn in (lambda: vi_brute_raise_ticks(vct, hct, regimes, 2), lambda: vi_di_raise_ticks(vct, hct, regimes, 2)):
        try:
            fn()
            out.append(False)
        except ValueError:
            out.append(True)
    return out


def known_answers(p):
    """Hand-derived known answers; each tuple is (name, text, condition)."""
    out = []

    def known(name, text, condition):
        out.append((name, text, bool(condition)))

    # DEC: a write at index i anchors at tb(i) = floor(3i/12) = floor(i/4). The register passes 0 -> 0xFFFFFFFF
    # at time base anchor + value + 1, and the first fetch whose time base reached it is 4 x that value.
    #   write 0 at index 0: crossing tb 1, fetch 4.    write 1 at index 0: crossing tb 2, fetch 8.
    #   write 10 at index 0: crossing tb 11, fetch 44.  write 0 at index 2 (start tick 6, tb 0): tb 1, fetch 4.
    for value, index, expected in ((0, 0, 4), (1, 0, 8), (10, 0, 44), (0, 2, 4)):
        brute = dec_brute_first_pending(value, index, HORIZON)
        closed = dec_closed_first_pending(p, value, index, HORIZON)
        suffix = "" if index == 0 else " at_index=%d" % index
        known("dec_deadline", "write=%d pending_before_index=%d%s" % (value, expected, suffix),
              brute == expected == closed)
    # dec_tracer: the mtspr is retired index 4 (words 0-3 are lis, ori, mtmsr, li), tick 12 at its start is time
    # base 1; the write is zero so the register crosses to all ones at time base 1 + 0 + 1 = 2; fetch index n has
    # time base floor(n / 4), so the first fetch at time base 2 is index 8 (index 7 is time base 1).
    brute = dec_brute_first_pending(0, 4, HORIZON)
    closed = dec_closed_first_pending(p, 0, 4, HORIZON)
    known("dec_tracer_deadline", "write=0 at_index=4 pending_before_index=8", brute == closed == 8)
    # Entry before index 8: SRR0 is the address of the instruction about to be fetched, main word 8, which is
    # 0x80003100 + 8 x 4 = 0x80003120; SRR1 is MSR (EE only) under the copy list, so 0x8000; MSR after is 0; the
    # vector is 0x80000000 + 0x900. The handler's addi is index 8 and its rfi index 9; the rfi restores EE and
    # returns to SRR0, main word 8 runs at index 10, so 11 retired, pc 0x80003124, 33 ticks, time base 8.
    t = evaluate(p, SCENARIOS["dec_tracer"])
    d0 = t["deliveries"][0]
    known("dec_tracer_entry", "vec=0x%08X before=%d srr0=0x%08X srr1=0x%08X msr_after=0x%08X" % (
        d0["vec"], d0["before"], d0["srr0"], d0["srr1"], d0["msr"]),
          (d0["vec"], d0["before"], d0["srr0"], d0["srr1"], d0["msr"]) == (0x80000900, 8, 0x80003120, 0x8000, 0)
          and len(t["deliveries"]) == 1)
    known("dec_tracer_end", "retired=%d pc=0x%08X ticks=%d msr=0x%08X dec=%d ext=%d pending=%d" % (
        t["retired"], t["pc"], t["ticks"], t["msr"], t["dec"], t["ext"], t["pending"]),
          (t["retired"], t["pc"], t["ticks"], t["msr"], t["dec"], t["ext"], t["pending"]) == (11, 0x80003124, 33, 0x8000, 1, 0, 0))
    # dec_latch (hand-derived): zero written at index 2 (tb 0) crosses at tb 1, latched at fetch 4 (EE clear, so no
    # entry); the write of 0x7FFFFFFF at index 8 leaves the latch; EE is stored at index 11; the entry is before fetch
    # 12 with SRR0 0x80003100 + 12 x 4 = 0x80003130, SRR1 0x8000, MSR after 0; the handler's addi is index 12 and
    # its rfi index 13, which restores EE and returns to 0x80003130; main word 12 and word 13 are indexes 14 and 15, so
    # 16 retired, pc 0x80003138, 48 ticks, one decrementer entry, no external entry, nothing pending.
    t = evaluate(p, SCENARIOS["dec_latch"])
    d0 = t["deliveries"][0]
    known("dec_latch_entry", "vec=0x%08X before=%d srr0=0x%08X srr1=0x%08X msr_after=0x%08X" % (
        d0["vec"], d0["before"], d0["srr0"], d0["srr1"], d0["msr"]),
          (d0["vec"], d0["before"], d0["srr0"], d0["srr1"], d0["msr"]) == (0x80000900, 12, 0x80003130, 0x8000, 0)
          and len(t["deliveries"]) == 1)
    known("dec_latch_end", "retired=%d pc=0x%08X ticks=%d msr=0x%08X dec=%d ext=%d pending=%d" % (
        t["retired"], t["pc"], t["ticks"], t["msr"], t["dec"], t["ext"], t["pending"]),
          (t["retired"], t["pc"], t["ticks"], t["msr"], t["dec"], t["ext"], t["pending"]) == (16, 0x80003138, 48, 0x8000, 1, 0, 0))
    # dec_prio_guest (hand-derived): the deadline is fetch 8 (the dec_tracer arithmetic); the line is raised at 8, so
    # external goes first: SRR0 0x80003120 (main word 8), SRR1 0x8000, MSR after 0; the DEC request stays latched;
    # the handler's addi is index 8, the line drops at 9 and the rfi at 9 restores EE and returns to 0x80003120; the
    # line is raised again at 10, so external goes first again (before 10, same SRR0); the line drops at 11, the rfi at
    # 11 restores EE and the held request enters before 12 at 0x80000900; its addi is index 12 and its rfi index 13;
    # main words 8 and 9 are indexes 14 and 15, so 16 retired, pc 0x80003128, 48 ticks, two external entries, one
    # decrementer entry, nothing pending.
    t = evaluate(p, SCENARIOS["dec_prio_guest"])
    known("dec_prio_guest_entries", "; ".join("vec=0x%08X before=%d srr0=0x%08X" % (d["vec"], d["before"], d["srr0"])
                                              for d in t["deliveries"]),
          [(d["vec"], d["before"], d["srr0"], d["srr1"], d["msr"]) for d in t["deliveries"]]
          == [(0x80000500, 8, 0x80003120, 0x8000, 0), (0x80000500, 10, 0x80003120, 0x8000, 0),
              (0x80000900, 12, 0x80003120, 0x8000, 0)])
    known("dec_prio_guest_end", "retired=%d pc=0x%08X ticks=%d msr=0x%08X dec=%d ext=%d pending=%d" % (
        t["retired"], t["pc"], t["ticks"], t["msr"], t["dec"], t["ext"], t["pending"]),
          (t["retired"], t["pc"], t["ticks"], t["msr"], t["dec"], t["ext"], t["pending"]) == (16, 0x80003128, 48, 0x8000, 1, 2, 0))
    # dec_sign_refused (hand-derived): index 2 is the mtspr (lis and ori are indexes 0 and 1), refused unchanged, so 2
    # retired, pc 0x80003108 (the address of the refused instruction), 6 ticks, MSR zero, nothing pending.
    t = evaluate(p, SCENARIOS["dec_sign_refused"])
    known("dec_sign_refused_at", "refused_at=%d retired=%d pc=0x%08X ticks=%d" % (t["refused"][0], t["retired"], t["pc"], t["ticks"]),
          t["refused"] == (2, "mtdec") and (t["retired"], t["pc"], t["ticks"], t["msr"], t["pending"]) == (2, 0x80003108, 6, 0, 0))
    # Plan 20-04, VI line. The profile document sets the DI status when the beam enters frame half-line 2 x (VCT - 1) plus
    # one when HCT is above the width 429; a half-line is 429 x 36 = 15,444 ticks and the first fetch whose start tick
    # (3 per instruction) reached it is the quotient. VCT 2, HCT 1: half-line 2, tick 30,888, fetch 10,296 (the profile
    # document's worked poll leaves after 10,299 = 10,296 + 3). VCT 3, HCT 430: half-line 5, tick 77,220, fetch 25,740.
    # VCT 4, HCT 430: half-line 7, tick 108,108, fetch 36,036. VCT 5, HCT 1: half-line 8, tick 123,552, fetch 41,184.
    known("vi_first_fetch", "vct=2 hct=1 fetch=%d; vct=3 hct=430 fetch=%d; vct=4 hct=430 fetch=%d; vct=5 hct=1 fetch=%d" % (
        vi_di_first_fetch(2, 1), vi_di_first_fetch(3, 430), vi_di_first_fetch(4, 430), vi_di_first_fetch(5, 1)),
          (vi_di_first_fetch(2, 1), vi_di_first_fetch(3, 430), vi_di_first_fetch(4, 430), vi_di_first_fetch(5, 1))
          == (10296, 25740, 36036, 41184))
    # vi_tracer (hand-derived): the main spin is word 10, address 0x80003100 + 40 = 0x80003128; entry before fetch 10,296 with SRR0
    # at the spin, SRR1 0x8000 (EE), MSR after 0; the handler's load is index 10,296, li 10,297, the acknowledging store
    # 10,298 and rfi 10,299 (the line falls at 10,299 and the rfi restores EE); 5 more spin instructions make 10,304
    # retired, 30,912 ticks, pc back at the spin; the cause the load reads is the VI bit 0x100 plus the constant 0x10000.
    t = evaluate(p, SCENARIOS["vi_tracer"])
    d0 = t["deliveries"][0]
    known("vi_tracer_entry", "vec=0x%08X before=%d srr0=0x%08X srr1=0x%08X msr_after=0x%08X cause=0x%05X" % (
        d0["vec"], d0["before"], d0["srr0"], d0["srr1"], d0["msr"], t["cause"]),
          (d0["vec"], d0["before"], d0["srr0"], d0["srr1"], d0["msr"], t["cause"]) == (0x80000500, 10296, 0x80003128, 0x8000, 0, 0x10100)
          and len(t["deliveries"]) == 1)
    known("vi_tracer_end", "retired=%d pc=0x%08X ticks=%d msr=0x%08X ext=%d" % (t["retired"], t["pc"], t["ticks"], t["msr"], t["ext"]),
          (t["retired"], t["pc"], t["ticks"], t["msr"], t["ext"]) == (10304, 0x80003128, 30912, 0x8000, 1))
    # Plan 20-04, SI line. The profile document completes a manual transfer synchronously inside the SICOMCSR store, so TCINT reads
    # 1 after the storing instruction and the first fetch after it sees the line: the store is retired index 8 (words 0 to 7
    # are lis, li, stw, lis, ori, lis, ori, mtmsr), so the first fetch is index 9. The spin is word 9, address 0x80003100 + 36 =
    # 0x80003124; entry before fetch 9 with SRR0 at the spin, SRR1 0x8000, MSR after 0; the handler's load is index 9, lis 10,
    # the acknowledging store 11 and rfi 12; five instructions after the rfi (13 to 16) are the spin, so 17 retired, 51 ticks,
    # cause 0x8 plus 0x10000 = 0x10008.
    t = evaluate(p, SCENARIOS["si_tracer"])
    d0 = t["deliveries"][0]
    known("si_tracer_entry", "vec=0x%08X before=%d srr0=0x%08X srr1=0x%08X msr_after=0x%08X cause=0x%05X" % (
        d0["vec"], d0["before"], d0["srr0"], d0["srr1"], d0["msr"], t["cause"]),
          (d0["vec"], d0["before"], d0["srr0"], d0["srr1"], d0["msr"], t["cause"]) == (0x80000500, 9, 0x80003124, 0x8000, 0, 0x10008)
          and len(t["deliveries"]) == 1)
    known("si_tracer_end", "retired=%d pc=0x%08X ticks=%d msr=0x%08X ext=%d" % (t["retired"], t["pc"], t["ticks"], t["msr"], t["ext"]),
          (t["retired"], t["pc"], t["ticks"], t["msr"], t["ext"]) == (17, 0x80003124, 51, 0x8000, 1))
    # Plan 20-05, VI offset 0x6C. The mask keeps bit 0: 1 stays 1, 0xFFFE has bit 0 clear (E is 1110) so it reads 0, 0xFFFF reads 1. The row
    # words by hand: lis r7,0xCC00 is 0x3C000000 + 7<<21 (0xE00000) + 0xCC00 = 0x3CE0CC00; sth r3,0x206C(r7) is 44<<26 (0xB0000000) + 3<<21
    # (0x600000) + 7<<16 (0x70000) + 0x206C = 0xB067206C; lhz r8,0x206C(r7) is 40<<26 (0xA0000000) + 8<<21 (0x1000000) + 0x70000 + 0x206C =
    # 0xA107206C (r9 gives 0xA127206C, r10 0xA147206C); li r3,0xFFFE is 0x38600000 + 0xFFFE. The address is the VI base 0xCC002000 plus 0x6C.
    known("vi_6c_readbacks", "store=1 read=%d; store=0xFFFE read=%d; store=0xFFFF read=%d; reset=%d" % (
        vi_6c_store(1), vi_6c_store(0xFFFE), vi_6c_store(0xFFFF), VI_6C_RESET),
          (vi_6c_store(1), vi_6c_store(0xFFFE), vi_6c_store(0xFFFF), VI_6C_RESET) == (1, 0, 1, 0))
    known("vi_6c_row_words", "sth=0x%08X lhz_r8=0x%08X lhz_r10=0x%08X addr=0x%08X" % (
        assemble_row("int_vi6c_main")[2], assemble_row("int_vi6c_main")[3], assemble_row("int_vi6c_main")[9], VI_6C_ADDR),
          (assemble_row("int_vi6c_main")[2], assemble_row("int_vi6c_main")[3], assemble_row("int_vi6c_main")[9], VI_6C_ADDR)
          == (0xB067206C, 0xA107206C, 0xA147206C, 0xCC00206C))
    # Plan 20-05, the inspector. Pending bits by hand: external 1, decrementer 2, deliverable 4 (EE and a source). EE clear with the line:
    # 1 (the line is reported regardless of EE); EE set with the line: 1 + 4 = 5; the latched request with EE clear: 2; with EE set:
    # 2 + 4 = 6. The layout is 10 words of 4 bytes (40) plus two 8-byte counters at 40 and 48: 56.
    known("int_pending_bits", "ee0_line=%d ee1_line=%d ee0_dec=%d ee1_dec=%d none=%d both_ee1=%d" % (
        int_pending_bits(0, 1, 0), int_pending_bits(EE, 1, 0), int_pending_bits(0, 0, 1), int_pending_bits(EE, 0, 1),
        int_pending_bits(EE, 0, 0), int_pending_bits(EE, 1, 1)),
          (int_pending_bits(0, 1, 0), int_pending_bits(EE, 1, 0), int_pending_bits(0, 0, 1), int_pending_bits(EE, 0, 1),
           int_pending_bits(EE, 0, 0), int_pending_bits(EE, 1, 1)) == (1, 5, 2, 6, 0, 7))
    known("int_state_layout", "size=%d offsets=%s" % (INT_STATE_SIZE, ",".join(str(o) for _, o in INT_STATE_OFFSETS)),
          INT_STATE_SIZE == 56 and [o for _, o in INT_STATE_OFFSETS] == [0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 48])
    # vi_tracer probes (hand-derived). Entry point, after 10,296 retired: tick 30,888 is time base 2,574, the register never written reads
    # 0xFFFFFFFF - 2,574 = 0xFFFFF5F1; the line is asserted and EE is set, so pending 5; the cause is 0x10100, the mask 0x100 the guest
    # stored, MSR 0x8000, nothing saved or taken yet. Inside the handler after its load (10,297 retired, still time base 2,574): the entry
    # cleared EE, SRR0 is the spin 0x80003128, SRR1 0x8000, the line is still asserted so pending 1 (deliverable clear), one external
    # entry taken. At the end (10,304 retired, tick 30,912, time base 2,576): 0xFFFFFFFF - 2,576 = 0xFFFFF5EF, the acknowledge dropped
    # the line (cause 0x10000), the rfi restored EE, pending 0.
    known("inspector_vi_probes", "entry: pending=%d dec=0x%08X intsr=0x%X; handler: pending=%d msr=0x%X ext=%d; end: pending=%d dec=0x%08X intsr=0x%X" % (
        scenario_field(p, "vi_tracer", "p0_pending"), scenario_field(p, "vi_tracer", "p0_dec"), scenario_field(p, "vi_tracer", "p0_intsr"),
        scenario_field(p, "vi_tracer", "p1_pending"), scenario_field(p, "vi_tracer", "p1_msr"), scenario_field(p, "vi_tracer", "p1_ext"),
        scenario_field(p, "vi_tracer", "p2_pending"), scenario_field(p, "vi_tracer", "p2_dec"), scenario_field(p, "vi_tracer", "p2_intsr")),
          [scenario_field(p, "vi_tracer", f) for f in ("p0_pending", "p0_dec", "p0_intsr", "p0_msr", "p0_ext", "p1_pending", "p1_msr", "p1_srr0",
                                                       "p1_srr1", "p1_ext", "p2_pending", "p2_dec", "p2_intsr", "p2_msr")]
          == [5, 0xFFFFF5F1, 0x10100, 0x8000, 0, 1, 0, 0x80003128, 0x8000, 1, 0, 0xFFFFF5EF, 0x10000, 0x8000])
    # dec_tracer end (11 retired, tick 33, time base 2): the zero written at time base 1 reads 0 - 1 = 0xFFFFFFFF; one decrementer entry
    # taken, nothing pending, EE restored. dec_latch: after 6 retired (time base 1) the zero written at time base 0 reads 0xFFFFFFFF and the
    # latched request is reported with EE clear (pending 2); after 12 retired (time base 3) EE is set, the write of 0x7FFFFFFF at time base 2
    # reads 0x7FFFFFFE and pending is 2 + 4 = 6.
    known("inspector_dec_probes", "dec_tracer end dec=0x%08X pending=%d dectaken=%d; dec_latch n6 pending=%d dec=0x%08X; n12 pending=%d dec=0x%08X" % (
        scenario_field(p, "dec_tracer", "p0_dec"), scenario_field(p, "dec_tracer", "p0_pending"), scenario_field(p, "dec_tracer", "p0_dectaken"),
        scenario_field(p, "dec_latch", "p0_pending"), scenario_field(p, "dec_latch", "p0_dec"),
        scenario_field(p, "dec_latch", "p1_pending"), scenario_field(p, "dec_latch", "p1_dec")),
          [scenario_field(p, "dec_tracer", f) for f in ("p0_dec", "p0_pending", "p0_dectaken", "p0_msr")]
          + [scenario_field(p, "dec_latch", f) for f in ("p0_pending", "p0_dec", "p0_msr", "p1_pending", "p1_dec", "p1_msr")]
          == [0xFFFFFFFF, 0, 1, 0x8000, 2, 0xFFFFFFFF, 0, 6, 0x7FFFFFFE, 0x8000])
    # Plan 20-06, VI schedule worked examples of the VI document, by hand. A half-line is 429 x 36 = 15,444 ticks at the nominal width. DI0 with VCT 2
    # and HCT 1: half-line 2, tick 30,888, first fetch 30,888 / 3 = 10,296. VCT 263 and HCT 430 at the start of the second field: target 2 x 262 + 1 =
    # 525 half-lines, tick 525 x 15,444 = 8,108,100, fetch 2,702,700. The frame-wrap case, VCT 1 and HCT 1: target 0 is not evaluated at tick 0, so it first
    # fires at the wrap, tick 1,050 x 15,444 = 16,216,200, fetch 5,405,400. The document's second raise of VCT 2 and HCT 1 after an acknowledge is at tick
    # 16,216,200 + 30,888 = 16,247,088, fetch 5,415,696 (the document's 5,415,701 retired adds the five instructions of its polling loop).
    worked = (vi_di_raise_ticks(2, 1, VI_NOMINAL, 2), vi_di_raise_fetches(2, 1, VI_NOMINAL, 2), vi_di_raise_ticks(263, 430, VI_NOMINAL, 1),
              vi_di_raise_fetches(263, 430, VI_NOMINAL, 1), vi_di_raise_ticks(1, 1, VI_NOMINAL, 1), vi_di_raise_fetches(1, 1, VI_NOMINAL, 1))
    known("vi_worked_examples", "di0(2,1) ticks=%s fetches=%s; di0(263,430)=%s/%s; wrap(1,1)=%s/%s" % worked,
          worked == ([30888, 16247088], [10296, 5415696], [8108100], [2702700], [16216200], [5405400]))
    # Reprogrammed timing (VI document, Latch of the timing registers; SI document worked values). HLW 342 is 36 x 342 = 12,312 ticks per half-line, from field 1
    # (tick 8,108,100). With the field length kept at 525, field 2 starts at 8,108,100 + 525 x 12,312 = 14,571,900 (the SI document's value). With VTR 0x0046
    # (equalization 6, active lines 4) both fields are 3 x 6 + 24 + 2 x 4 + 3 = 53 and 3 x 6 + 25 + 8 + 2 = 53 half-lines, so field 2 starts at
    # 8,108,100 + 53 x 12,312 = 8,760,636 and a DI0 programmed for VCT 264, HCT 1 (frame half-line 526, position 1 of field 1) fires at 8,108,100 + 12,312 =
    # 8,120,412, fetch 2,706,804; VCT 2, HCT 1 fires in field 0 at 30,888 and again in the next frame at 8,760,636 + 2 x 12,312 = 8,785,260, fetch 2,928,420.
    long_342 = VI_NOMINAL + (vi_regime(1, 342, 0x0F06, 24, 3, 25, 2),)
    reprog = (8108100 + vi_field_plan(long_342, 1)[1] * 36 * vi_field_plan(long_342, 1)[0],
              8108100 + vi_field_plan(VI_REPROG, 1)[1] * 36 * vi_field_plan(VI_REPROG, 1)[0],
              vi_di_raise_ticks(264, 1, VI_REPROG, 1), vi_di_raise_fetches(264, 1, VI_REPROG, 1),
              vi_di_raise_ticks(2, 1, VI_REPROG, 2), vi_di_raise_fetches(2, 1, VI_REPROG, 2))
    known("vi_reprogrammed", "field2_start_len525=%d field2_start_len53=%d di0(264,1)=%s/%s di0(2,1)=%s/%s" % reprog,
          reprog == (14571900, 8760636, [8120412], [2706804], [30888, 8785260], [10296, 2928420]))
    # Clock jump (label vi_clock_jump_reanchor), by hand. R = 10,400 retired is tick 31,200, inside half-line 2 (started at 30,888); J = 40,000. The current half-line is
    # deemed to start at 40,000, so the boundary entering half-line 3 is at 40,000 + 15,444 = 55,444 and half-line 4 at 70,888; a DI1 target of half-line 4
    # (VCT 3, HCT 1) therefore fires at 70,888 (unjumped 61,776) and the fetch is R + (70,888 - 40,000) / 3 = 10,400 + 10,296 = 20,696. Half-line 2's raise
    # (tick 30,888 at or before 31,200) is not moved: fetch 10,296.
    jumped = (vi_di_raise_ticks(3, 1, VI_NOMINAL, 1), vi_di_raise_ticks(3, 1, VI_NOMINAL, 1, (10400, 40000)),
              vi_di_raise_fetches(3, 1, VI_NOMINAL, 1, (10400, 40000)), vi_di_raise_fetches(2, 1, VI_NOMINAL, 1, (10400, 40000)))
    known("vi_clock_jump", "di1(3,1) unjumped=%s jumped=%s fetch=%s; di0(2,1) fetch=%s" % jumped,
          jumped == ([61776], [70888], [20696], [10296]))
    # Reprogrammed with a jump, by hand: R = 2,706,900 is tick 8,120,700, inside field 1 position 1 (started 8,120,412); J = 8,200,000 shifts later boundaries by
    # 8,200,000 - 8,120,412 = 79,588, so DI1 for VCT 265, HCT 1 (frame half-line 528, position 3 of field 1, unjumped 8,108,100 + 3 x 12,312 = 8,145,036) is at
    # 8,224,624 and the fetch is 2,706,900 + (8,224,624 - 8,200,000) / 3 = 2,706,900 + 8,208 = 2,715,108.
    rejump = (vi_di_raise_ticks(265, 1, VI_REPROG, 1), vi_di_raise_ticks(265, 1, VI_REPROG, 1, (2706900, 8200000)),
              vi_di_raise_fetches(265, 1, VI_REPROG, 1, (2706900, 8200000)))
    known("vi_clock_jump_reprogrammed", "di1(265,1) unjumped=%s jumped=%s fetch=%s" % rejump, rejump == ([8145036], [8224624], [2715108]))
    # SI schedule, by hand. A manual transfer completes inside the SICOMCSR store of retired index s (the store starts at tick 3 s), so the first fetch that sees TCINT
    # is s + 1: store index 8 gives fetch 9. The poll schedule (SI document worked values) for SIPOLL 0x00F602F0 (X 246, EN 0xF) stored at index 8 (tick 24, before
    # the field 1 start) at the nominal width: field 1 starts at 8,108,100 and poll 0 is 15 half-lines later, 8,108,100 + 231,660 = 8,339,760, fetch 2,779,920; poll 1
    # is 15 + 492 = 507 half-lines later, 8,108,100 + 507 x 15,444 = 8,108,100 + 7,830,108 = 15,938,208, fetch 5,312,736; a third would be at 15 + 984 = 999 half-lines,
    # beyond the 525 of the field (the SIPOLL value stays latched, so field 2 polls again). With HLW 342 from field 1: 8,108,100 + 15 x 12,312 = 8,292,780 and 8,108,100 + 507 x 12,312 = 8,108,100 + 6,242,184 = 14,350,284.
    # A store at tick 8,108,100 (not before the field start) is latched by field 2 (start 16,216,200): 16,216,200 + 231,660 = 16,447,860; a zero SIPOLL polls nothing.
    si_nominal = si_poll_ticks(VI_NOMINAL, 0x00F602F0, 24, 2)
    si_all = (si_tcint_first_fetch(8), si_transfer_complete_tick(8), si_nominal, [si_poll_fetch_index(t) for t in si_nominal],
              si_poll_ticks(long_342, 0x00F602F0, 24, 2), si_poll_ticks(VI_NOMINAL, 0x00F602F0, 8108100, 1), si_poll_ticks(VI_NOMINAL, 0, 24, 1))
    known("si_schedule", "tcint store=8 fetch=%d tick=%d; poll ticks=%s fetches=%s; at_342=%s; late_store=%s; zero=%s" % si_all,
          si_all == (9, 24, [8339760, 15938208], [2779920, 5312736], [8292780, 14350284], [16447860], []))
    # Plan 20-06, device-line scenarios, hand-computed. A raise is 5,148 x (frame half-line) instructions at the nominal width (15,444 ticks / 3). Single source,
    # HCT 1: DI0 VCT 2 half-line 2, DI1 VCT 3 half-line 4, DI2 VCT 4 half-line 6, DI3 VCT 5 half-line 8: raise 10,296, 20,592, 30,888, 41,184. The handler is
    # load, li, acknowledging store, rfi (four instructions), so five instructions of the spin follow and the run ends at raise + 8 retired (3 ticks each): 10,304 / 30,912,
    # 20,600 / 61,800, 30,896 / 92,688, 41,192 / 123,576. One external entry at the spin (word 10: 0x80003128), SRR1 0x8000, MSR 0 after entry, cause 0x10100 at the
    # entry and 0x10000 after the acknowledge; the DI high half reads 0x9000 | VCT while the status is set (status 0x8000, enable 0x1000) and 0x1000 | VCT after.
    for k, (raise_, retired, ticks) in enumerate(((10296, 10304, 30912), (20592, 20600, 61800), (30888, 30896, 92688), (41184, 41192, 123576))):
        t = evaluate(p, SCENARIOS["lines_di%d" % k])
        known("lines_di%d" % k, "before=%d srr0=0x%08X retired=%d ticks=%d ext=%d entry_cause=0x%X di_at_entry=0x%04X di_end=0x%04X" % (
            t["deliveries"][0]["before"], t["deliveries"][0]["srr0"], t["retired"], t["ticks"], t["ext"], t["entry_cause"][0],
            scenario_field(p, "lines_di%d" % k, "p0_di%d" % k), scenario_field(p, "lines_di%d" % k, "p2_di%d" % k)),
              (t["deliveries"][0]["before"], t["deliveries"][0]["srr0"], t["deliveries"][0]["srr1"], t["deliveries"][0]["msr"], t["retired"], t["ticks"],
               t["ext"], t["entry_cause"][0], t["cause"], len(t["deliveries"]), scenario_field(p, "lines_di%d" % k, "p0_di%d" % k),
               scenario_field(p, "lines_di%d" % k, "p2_di%d" % k))
              == (raise_, 0x80003128, 0x8000, 0, retired, ticks, 1, 0x10100, 0x10000, 1, 0x9000 | (2 + k), 0x1000 | (2 + k)))
    # lines_or: DI0 VCT 2 HCT 1 (half-line 2, fetch 10,296) and DI1 VCT 2 HCT 430 (half-line 3, tick 46,332, fetch 15,444). The entry is before 10,296 at the spin
    # (word 13: 0x80003134). The handler: load (10,296), li (10,297), mtctr (10,298), the bdnz delay loop 6,000 executions (10,299 to 16,298), li r9 (16,299), the
    # acknowledge of DI0 (16,300), the acknowledge of DI1 (16,301), rfi (16,302); DI1 rises at 15,444, inside the loop. After 16,301 retired DI0 is clear and DI1 set: the
    # line still asserts (cause 0x10100, pending 1 because EE is clear in the handler); after 16,302 both are clear (cause 0x10000, pending 0). The rfi restores EE, five
    # spin instructions follow: 16,308 retired, 48,924 ticks, one entry.
    t = evaluate(p, SCENARIOS["lines_or"])
    known("lines_or", "before=%d srr0=0x%08X retired=%d ticks=%d ext=%d; after_ack0 pending=%d cause=0x%X di=%s; after_ack1 pending=%d cause=0x%X" % (
        t["deliveries"][0]["before"], t["deliveries"][0]["srr0"], t["retired"], t["ticks"], t["ext"], t["probes"][1]["pending"], t["probes"][1]["intsr"],
        ["0x%04X" % v for v in t["probes"][1]["di"][:2]], t["probes"][2]["pending"], t["probes"][2]["intsr"]),
          (t["deliveries"][0]["before"], t["deliveries"][0]["srr0"], t["retired"], t["ticks"], t["ext"], len(t["deliveries"]), t["probes"][0]["pending"],
           t["probes"][1]["n"], t["probes"][1]["pending"], t["probes"][1]["intsr"], t["probes"][1]["di"][:2], t["probes"][2]["n"], t["probes"][2]["pending"],
           t["probes"][2]["intsr"]) == (10296, 0x80003134, 16308, 48924, 1, 1, 5, 16301, 1, 0x10100, [0x1002, 0x9002], 16302, 0, 0x10000))
    # lines_disabled: DI0 VCT 2 with the enable clear sets its status at fetch 10,296 (inside the delay loop that spans indexes 12 to 12,011); the read of DI0 high is index
    # 12,012 and sees status 0x8000 plus VCT 2 = 0x8002 with the cause 0x10000 and pending 0 (EE is set but nothing asserts); the enabling store 0x9002 is index 12,014 and
    # keeps the status, so the line rises at 12,015 and the entry is before 12,015 at the spin (word 16: 0x80003140), pending 5 and cause 0x10100; the handler's rfi is index
    # 12,018, five spin instructions follow: 12,024 retired, 36,072 ticks.
    t = evaluate(p, SCENARIOS["lines_disabled"])
    known("lines_disabled", "before=%d srr0=0x%08X retired=%d ticks=%d; readable di0=0x%04X cause=0x%X pending=%d" % (
        t["deliveries"][0]["before"], t["deliveries"][0]["srr0"], t["retired"], t["ticks"], t["probes"][0]["di"][0], t["probes"][0]["intsr"], t["probes"][0]["pending"]),
          (t["deliveries"][0]["before"], t["deliveries"][0]["srr0"], t["retired"], t["ticks"], len(t["deliveries"]), t["probes"][0]["di"][0],
           t["probes"][0]["intsr"], t["probes"][0]["pending"], t["probes"][1]["pending"], t["probes"][1]["intsr"])
          == (12015, 0x80003140, 12024, 36072, 1, 0x8002, 0x10000, 0, 5, 0x10100))
    # lines_mask_zero: the status rises at 10,296 and the source is enabled, but the PI mask the guest stored is 0, so the cause shows the VI bit (0x10100) and the line stays
    # low: no entry; 20 instructions past the raise: 10,316 retired, 30,948 ticks, pending 0.
    t = evaluate(p, SCENARIOS["lines_mask_zero"])
    known("lines_mask_zero", "deliveries=%d retired=%d ticks=%d cause=0x%X mask=0x%X pending=%d" % (
        len(t["deliveries"]), t["retired"], t["ticks"], t["probes"][0]["intsr"], t["probes"][0]["intmr"], t["probes"][0]["pending"]),
          (len(t["deliveries"]), t["retired"], t["ticks"], t["probes"][0]["intsr"], t["probes"][0]["intmr"], t["probes"][0]["pending"], t["ext"])
          == (0, 10316, 30948, 0x10100, 0, 0, 0))
    # lines_ee_gate: the status rises at 10,296 with EE clear (pending 1, no entry); the delay loop (indexes 9 to 12,008), lis 12,009, ori 12,010, the mtmsr 12,011; the entry
    # is before 12,012 at the spin (word 13: 0x80003134), pending 5; the handler (four instructions) ends with the rfi at 12,015 and five spin instructions follow: 12,021
    # retired, 36,063 ticks.
    t = evaluate(p, SCENARIOS["lines_ee_gate"])
    known("lines_ee_gate", "before=%d srr0=0x%08X retired=%d ticks=%d; before_mtmsr pending=%d at_entry pending=%d" % (
        t["deliveries"][0]["before"], t["deliveries"][0]["srr0"], t["retired"], t["ticks"], t["probes"][0]["pending"], t["probes"][1]["pending"]),
          (t["deliveries"][0]["before"], t["deliveries"][0]["srr0"], t["retired"], t["ticks"], len(t["deliveries"]), t["probes"][0]["n"], t["probes"][0]["pending"],
           t["probes"][1]["pending"]) == (12012, 0x80003134, 12021, 36063, 1, 12011, 1, 5))
    # Level re-entry. The handler without an acknowledge is load, addi, rfi (three instructions) and the rfi restores EE with the line still asserted, so the entries are at
    # 10,296 + 3 j; the budget 10,326 admits j = 0 to 9 (an entry needs a fetch below the budget): ten entries, 10,326 retired, 30,978 ticks, every SRR0 the spin
    # (0x80003128), EE restored and the line still asserted (pending 5). The acknowledging handler (load, addi, li, store, rfi) enters once: budget 10,306, 30,918 ticks.
    t = evaluate(p, SCENARIOS["lines_reentry_noack"])
    u = evaluate(p, SCENARIOS["lines_reentry_ack"])
    known("lines_reentry", "noack entries=%d first=%d last=%d retired=%d ticks=%d pending=%d; ack entries=%d retired=%d ticks=%d" % (
        t["ext"], t["deliveries"][0]["before"], t["deliveries"][-1]["before"], t["retired"], t["ticks"], t["probes"][0]["pending"], u["ext"], u["retired"], u["ticks"]),
          (t["ext"], [d["before"] for d in t["deliveries"]], {d["srr0"] for d in t["deliveries"]}, t["retired"], t["ticks"], t["msr"], t["probes"][0]["pending"],
           u["ext"], u["retired"], u["ticks"], u["msr"], u["probes"][0]["pending"])
          == (10, [10296 + 3 * j for j in range(10)], {0x80003128}, 10326, 30978, 0x8000, 5, 1, 10306, 30918, 0x8000, 0))
    # The 0x6C pair: both programs have 14 words (the three access words are replaced by three no-ops), so every index is the same: the raise is 10,296, the entry is at the spin
    # (word 13: 0x80003134), 10,304 retired, 30,912 ticks, one entry in both.
    t, u = evaluate(p, SCENARIOS["lines_6c_access"]), evaluate(p, SCENARIOS["lines_6c_noop"])
    known("lines_6c_pair", "access before=%d retired=%d ticks=%d; noop before=%d retired=%d ticks=%d" % (
        t["deliveries"][0]["before"], t["retired"], t["ticks"], u["deliveries"][0]["before"], u["retired"], u["ticks"]),
          (t["deliveries"][0]["before"], t["deliveries"][0]["srr0"], t["retired"], t["ticks"], u["deliveries"][0]["before"], u["deliveries"][0]["srr0"], u["retired"],
           u["ticks"]) == (10296, 0x80003134, 10304, 30912, 10296, 0x80003134, 10304, 30912))
    # SI paths. Transfer complete (store index 8, first fetch 9, handler load 9, lis 10, acknowledging store 11, rfi 12, spin to 17): with the mask bit 0x40000000 the entry is
    # before 9 (cause 0x10008), 17 retired, 51 ticks; with the word 0x00030801 (no mask bit) TCINT is set and nothing enters: cause stays 0x10000, 17 retired, 51 ticks. Read
    # status: SIPOLL stored at index 8, poll 0 at tick 8,339,760, fetch 2,779,920; the entry is there at the spin (word 14: 0x80003138), cause 0x10108 (the SI bit and, from the reset-enabled DI0
    # whose status rose at tick 8,108,100, before the poll, the VI bit 0x100; the mask names the SI bit only, so only the SI line asserts); the handler (load, INBUFH
    # read which clears RDST, INBUFL read, rfi) leaves four spin instructions... five: the budget is the entry plus 9, so 2,779,929 retired, 8,339,787 ticks; without the mask bit
    # the status is set and nothing enters.
    t, u = evaluate(p, SCENARIOS["lines_si_tc"]), evaluate(p, SCENARIOS["lines_si_tc_nomask"])
    v, w = evaluate(p, SCENARIOS["lines_si_poll"]), evaluate(p, SCENARIOS["lines_si_poll_nomask"])
    known("lines_si", "tc before=%d cause=0x%X retired=%d ticks=%d; tc_nomask deliveries=%d cause=0x%X; poll before=%d srr0=0x%08X cause=0x%X retired=%d ticks=%d; poll_nomask deliveries=%d" % (
        t["deliveries"][0]["before"], t["entry_cause"][0], t["retired"], t["ticks"], len(u["deliveries"]), u["cause"], v["deliveries"][0]["before"],
        v["deliveries"][0]["srr0"], v["entry_cause"][0], v["retired"], v["ticks"], len(w["deliveries"])),
          (t["deliveries"][0]["before"], t["entry_cause"][0], t["cause"], t["retired"], t["ticks"], len(u["deliveries"]), u["cause"], u["retired"], u["ticks"],
           v["deliveries"][0]["before"], v["deliveries"][0]["srr0"], v["entry_cause"][0], v["cause"], v["retired"], v["ticks"], len(w["deliveries"]), w["cause"],
           w["retired"], w["probes"][0]["pending"])
          == (9, 0x10008, 0x10000, 17, 51, 0, 0x10000, 17, 51, 2779920, 0x80003138, 0x10108, 0x10100, 2779929, 8339787, 0, 0x10100, 2779929, 0))
    # Split invariance scenarios. Nominal: DI0 VCT 2 and DI1 VCT 3 at HCT 1; DI0 raises at fetch 10,296; the handler (seven instructions, rfi at 10,302) is over before the jump
    # at 10,400 retired; DI1's half-line 4 is at 70,888 after the jump (the vi_clock_jump known answer), fetch 20,696; its handler ends with the rfi at 20,702 and five spin
    # instructions follow: 20,708 retired. Ticks: 3 x 20,708 = 62,124 plus the skew 40,000 - 3 x 10,400 = 8,800, so 70,924, time base 70,924 / 12 = 5,910 (5,910 x 12 = 70,920).
    # Reprogrammed: DI0 VCT 264 at fetch 2,706,804, DI1 VCT 265 after the jump (2,706,900 retired to tick 8,200,000) at 2,715,108, rfi at 2,715,114, 2,715,120 retired; skew
    # 8,200,000 - 8,120,700 = 79,300, ticks 8,145,360 + 79,300 = 8,224,660, time base 685,388 (685,388 x 12 = 8,224,656). Both entries return to the spin (words 13 and 17).
    t, u = evaluate(p, SCENARIOS["lines_split_nominal"]), evaluate(p, SCENARIOS["lines_split_reprogrammed"])
    known("lines_split", "nominal before=%s retired=%d ticks=%d tb=%d; reprogrammed before=%s retired=%d ticks=%d tb=%d" % (
        [d["before"] for d in t["deliveries"]], t["retired"], t["ticks"], t["tb"], [d["before"] for d in u["deliveries"]], u["retired"], u["ticks"], u["tb"]),
          ([d["before"] for d in t["deliveries"]], {d["srr0"] for d in t["deliveries"]}, t["retired"], t["ticks"], t["tb"], t["ext"], t["pc"], t["msr"],
           [d["before"] for d in u["deliveries"]], {d["srr0"] for d in u["deliveries"]}, u["retired"], u["ticks"], u["tb"], u["ext"], u["pc"], u["msr"])
          == ([10296, 20696], {0x80003134}, 20708, 70924, 5910, 2, 0x80003134, 0x8000,
              [2706804, 2715108], {0x80003144}, 2715120, 8224660, 685388, 2, 0x80003144, 0x8000))
    # lines_idle: EE set at index 2, then 61 spin instructions: 64 retired, 192 ticks, time base 16, nothing pending, nothing taken, cause 0x10000.
    t = evaluate(p, SCENARIOS["lines_idle"])
    known("lines_idle", "retired=%d ticks=%d tb=%d ext=%d pending=%d cause=0x%X" % (t["retired"], t["ticks"], t["tb"], t["ext"], t["probes"][0]["pending"], t["probes"][0]["intsr"]),
          (t["retired"], t["ticks"], t["tb"], t["ext"], t["dec"], t["probes"][0]["pending"], t["probes"][0]["intsr"], t["msr"]) == (64, 192, 16, 0, 0, 0, 0x10000, 0x8000))
    # Entry with MSR = EE only (0x8000): SRR1 = EE alone survives the copy list, so 0x8000; MSR after = EE is in the clear list, so 0.
    e = entry(p, 0x8000, 0, OFFSET_EXT)
    known("entry_values", "msr=0x00008000 srr1=0x%08X msr_after=0x%08X" % (e["srr1"], e["msr"]),
          e["srr1"] == 0x8000 and e["msr"] == 0)
    # MSR of every storable bit (EE 0x8000, FP 0x2000, ME 0x1000, FE0 0x800, FE1 0x100, IR 0x20, DR 0x10, PM 4,
    # RI 2 = 0xB936): only ME (0x1000) is outside the clear list, so the MSR after entry is 0x1000.
    e = entry(p, 0xB936, 0, OFFSET_DEC)
    known("entry_all_storable", "msr=0x0000B936 srr1=0x%08X msr_after=0x%08X" % (e["srr1"], e["msr"]),
          e["srr1"] == 0xB936 and e["msr"] == 0x1000)
    # rfi with SRR1 = 0x8000 restores EE: EE (bit 16) is inside the restore list, so 0x8000; SRR0 0x80003103 loses its low bits.
    r = rfi(p, 0, 0x80003103, 0x8000)
    known("rfi_restore_ee", "srr1=0x00008000 msr_after=0x%08X pc=0x%08X" % (r["msr"], r["pc"]),
          r["msr"] == 0x8000 and r["pc"] == 0x80003100)
    # rfi with every storable bit: every storable bit but PM (bit value 4, outside the restore list) comes back: 0xB932.
    r = rfi(p, 0, 0, 0xB936)
    known("rfi_restore_storable", "srr1=0x0000B936 msr_after=0x%08X" % r["msr"], r["msr"] == 0xB932)
    # MSR bit values by hand: 1 << (31 - n): EE (16) 0x8000, FP (18) 0x2000, ME (19) 0x1000, POW (13) 0x40000, ILE (15) 0x10000.
    known("msr_bit_values", "ee=0x%X fp=0x%X me=0x%X pow=0x%X ile=0x%X" % tuple(MSR_VALUE[n] for n in ("EE", "FP", "ME", "POW", "ILE")),
          (MSR_VALUE["EE"], MSR_VALUE["FP"], MSR_VALUE["ME"], MSR_VALUE["POW"], MSR_VALUE["ILE"]) == (0x8000, 0x2000, 0x1000, 0x40000, 0x10000))
    # Masks from bit lists: SRR1 copy 0x80000000 | 0x07C00000 | 0xFFFF; clear list sum; restore 0xFF00 | 0x70 | 3.
    known("mask_srr1_entry", "value=0x%08X" % p.srr1_mask, p.srr1_mask == 0x80000000 + 0x07C00000 + 0xFFFF)
    known("mask_entry_clear", "value=0x%08X" % p.entry_clear, p.entry_clear == 0x40000 + 0x8000 + 0x4000 + 0x2000 + 0x800 + 0x400 + 0x200 + 0x100 + 0x20 + 0x10 + 4 + 2)
    known("mask_rfi_restore", "value=0x%08X" % p.restore, p.restore == 0xFF00 + 0x70 + 3)
    # Vectors: cached alias 0x80000000 plus offsets 0x500 and 0x900.
    known("vectors", "ext=0x%08X dec=0x%08X" % (VECTOR_BASE + OFFSET_EXT, VECTOR_BASE + OFFSET_DEC),
          (VECTOR_BASE + OFFSET_EXT, VECTOR_BASE + OFFSET_DEC) == (0x80000500, 0x80000900))
    # Encodings by hand. mtmsr r3: 31<<26 = 0x7C000000, rS 3<<21 = 0x600000, XO 146<<1 = 0x124 -> 0x7C600124.
    # mfmsr r3: XO 83<<1 = 0xA6 -> 0x7C6000A6. rfi: 19<<26 = 0x4C000000, XO 50<<1 = 0x64 -> 0x4C000064.
    known("encodings_msr", "mtmsr_r3=0x%08X mfmsr_r3=0x%08X rfi=0x%08X" % (asm("mtmsr r3"), asm("mfmsr r3"), asm("rfi")),
          (asm("mtmsr r3"), asm("mfmsr r3"), asm("rfi")) == (0x7C600124, 0x7C6000A6, 0x4C000064))
    # mtspr dec,r3: SPR 22 = 00000 10110 -> halves swapped 10110 00000 = 0x2C0, shifted by 11 = 0x160000,
    # plus 0x7C000000, rS 0x600000 and XO 467<<1 = 0x3A6 -> 0x7C7603A6. mfspr r4,srr0: SPR 26 = 00000 11010 ->
    # 11010 00000 = 0x340 << 11 = 0x1A0000, rD 4<<21 = 0x800000, XO 339<<1 = 0x2A6 -> 0x7C9A02A6.
    known("encodings_spr", "mtdec_r3=0x%08X mfsrr0_r4=0x%08X" % (asm("mtdec r3"), asm("mfsrr0 r4")),
          (asm("mtdec r3"), asm("mfsrr0 r4")) == (0x7C7603A6, 0x7C9A02A6))
    # Tracer: EE by mtmsr at index 2, line before fetch 3: SRR0 is the address after three instructions
    # (0x80003100 + 12), SRR1 0x8000, MSR after 0; rfi at index 4 restores EE and returns to the marker.
    t = evaluate(p, SCENARIOS["tracer"])
    d0 = t["deliveries"][0]
    known("tracer_entry", "before=%d srr0=0x%08X srr1=0x%08X msr_after=0x%08X" % (d0["before"], d0["srr0"], d0["srr1"], d0["msr"]),
          (d0["before"], d0["srr0"], d0["srr1"], d0["msr"]) == (3, 0x8000310C, 0x8000, 0) and t["msr"] == 0x8000)
    # Storm: line held, rfi restores EE each time; one entry per fetch point 1 to 63 of a 64-instruction budget.
    t = evaluate(p, SCENARIOS["storm"])
    known("storm_bound", "retired=%d entries=%d" % (t["retired"], t["ext"]), (t["retired"], t["ext"]) == (64, 63))
    # Clock: 44 retired instructions are 132 ticks, which is time base 11.
    known("clock", "retired=44 ticks=%d tb=%d" % (44 * TICKS_PER_RETIRED, tb_at(44)), (44 * TICKS_PER_RETIRED, tb_at(44)) == (132, 11))
    # Capability sums by hand: 7 + 512 + 1024 = 1543; + 2048 + 4096 + 32 = 7719; + 16 = 7735; + 8192 = 15927.
    tags = static_tags(p)
    known("capability_sums", "synthetic=%d flat=%d vi=%d si=%d int=%d" % tuple(tags[k] for k in ("caps_synthetic", "caps_flat", "caps_vi", "caps_si", "caps_int")),
          tuple(tags[k] for k in ("caps_synthetic", "caps_flat", "caps_vi", "caps_si", "caps_int")) == (7, 1543, 7719, 7735, 15927))
    # Guest constants: PI mask bit 3 (0x8) and bit 8 (0x100) make 0x108; the SI acknowledge store keeps 0x100.
    known("guest_pi_masks", "on=0x%X ack_si=0x%X" % (tags["pi_mask_on"], tags["pi_ack_si_mask"]),
          (tags["pi_mask_on"], tags["pi_ack_si_mask"]) == (0x108, 0x100))
    # Phase 20.1 alias section, derived by hand. D-form words are (opcode << 26) | (rt << 21) | (ra << 16) | imm:
    #   lis r3,0x1234 = addis, opcode 15: 0x3C000000 + 0x00600000 + 0x1234 = 0x3C601234
    #   stw r3,0x0A00(r0) = opcode 36: 0x90000000 + 0x00600000 + 0x0A00 = 0x90600A00
    #   stw r3,-4(r9) = 0x90600000 + (9 << 16 = 0x90000) + 0xFFFC = 0x9069FFFC
    #   stb r3,0x0A00(r0) = opcode 38: 0x98000000 + 0x00600000 + 0x0A00 = 0x98600A00
    #   lhz r8,0x0A00(r0) = opcode 40, rt 8 = 0x01000000: 0xA0000000 + 0x01000000 + 0x0A00 = 0xA1000A00
    #   sth r3,0x0A00(r0) = opcode 44: 0xB0000000 + 0x00600000 + 0x0A00 = 0xB0600A00
    #   lwz r8,0x0A02(r0) = opcode 32: 0x80000000 + 0x01000000 + 0x0A02 = 0x81000A02
    enc = (asm("lis r3,0x1234"), asm("stw r3,0x0A00(r0)"), asm("stw r3,-4(r9)"), asm("stb r3,0x0A00(r0)"), asm("lhz r8,0x0A00(r0)"),
           asm("sth r3,0x0A00(r0)"), asm("lwz r8,0x0A02(r0)"))
    known("alias_encodings", " ".join("0x%08X" % w for w in enc),
          enc == (0x3C601234, 0x90600A00, 0x9069FFFC, 0x98600A00, 0xA1000A00, 0xB0600A00, 0x81000A02))
    # RAM size 24 MiB = 24 x 0x100000 = 0x01800000; its last word starts at 0x01800000 - 4 = 0x017FFFFC.
    known("alias_last_word", "ram=0x%08X last=0x%08X" % (p.alias.ram_size, p.alias.ram_size - 4),
          (p.alias.ram_size, p.alias.ram_size - 4) == (0x01800000, 0x017FFFFC))
    # int_alias_main by hand: r3 = 0x12345678 (lis then ori); the word store at physical 0xA00 holds it; r4 reads it back; r5 = 0x80000000
    # so r6 reads the cached 0x80000A00 = physical 0xA00 = 0x12345678; r7 = 0xCAFEF00D stored at cached 0x80000A10 = physical 0xA10, so r8 =
    # 0xCAFEF00D; r9 = 0x01800000, the store at -4 hits physical 0x017FFFFC and r10 reads it back; physical 0xA04 is never written (zero).
    r = alias_evaluate(p, "int_alias_main")
    known("alias_main_run", "r4=0x%08X r6=0x%08X r8=0x%08X r10=0x%08X a00=0x%08X a04=0x%08X a10=0x%08X last=0x%08X" % (
        r["regs"][4], r["regs"][6], r["regs"][8], r["regs"][10], alias_mem_word(r, 0xA00), alias_mem_word(r, 0xA04),
        alias_mem_word(r, 0xA10), alias_mem_word(r, 0x017FFFFC)),
          r["fault"] is None and (r["regs"][4], r["regs"][6], r["regs"][8], r["regs"][10]) == (0x12345678, 0x12345678, 0xCAFEF00D, 0x12345678)
          and (alias_mem_word(r, 0xA00), alias_mem_word(r, 0xA04), alias_mem_word(r, 0xA10), alias_mem_word(r, 0x017FFFFC))
          == (0x12345678, 0, 0xCAFEF00D, 0x12345678))
    # int_alias_dr by hand: li r3,0x10 then mtmsr stores 0x10 (DR, bit value 0x10, is a stored-inert bit in the storable mask 0xB936); r4 =
    # 0x5A5A0000 | 0xA5A5 = 0x5A5AA5A5, stored at physical 0xA20 and read back into r5; mfmsr r6 reads 0x10.
    r = alias_evaluate(p, "int_alias_dr")
    known("alias_dr_run", "r5=0x%08X r6=0x%08X msr=0x%08X a20=0x%08X" % (r["regs"][5], r["regs"][6], r["msr"], alias_mem_word(r, 0xA20)),
          r["fault"] is None and (r["regs"][5], r["regs"][6], r["msr"], alias_mem_word(r, 0xA20)) == (0x5A5AA5A5, 0x10, 0x10, 0x5A5AA5A5))
    # Fault rows by hand: the first four (word at an odd halfword offset 0xA02, halfword load, halfword store, byte store) fault at word 0;
    # the three end rows load or store at EA 0x01800000 (RAM size, no room for a word) or 0x017FFFFE (misaligned) after the lis at word 0,
    # so fault at word 1; the legacy rows fault at word 0 on a legacy profile.
    fidx = [alias_evaluate(p, n)["fault"] for n in ALIAS_FAULT_ROWS]
    lidx = [alias_evaluate(p, n, False)["fault"] for n in ("int_alias_legacy_lwz", "int_alias_legacy_stw")]
    known("alias_fault_rows", "data=%s legacy=%s" % (fidx, lidx), fidx == [0, 0, 0, 0, 1, 1, 1] and lidx == [0, 0])
    # Indexed and update forms by hand. int_alias_idx_main: r3 = 0x12345678; r5 = 0xA00, r9 = 0x100; stwux EA = r9 + r5 = 0xB00 stores r3
    # there and sets r9 = 0xB00; lwzx r4,r0,r9 loads EA = r9 = 0xB00 = 0x12345678; r11 = 0xA00, r12 = 0x100, lwzux EA = 0xB00 loads r6 =
    # 0x12345678 and sets r11 = 0xB00; stwu r3,0x100(r11) EA = 0xC00 stores r3 there and sets r11 = 0xC00; r13 = 0x01800000, stwu r3,-4(r13)
    # EA = 0x017FFFFC stores r3 and sets r13 = 0x017FFFFC. int_alias_zero: the store and load at EA 0 give r4 = 0x12345678.
    r = alias_evaluate(p, "int_alias_idx_main")
    known("alias_idx_run", "r4=0x%08X r6=0x%08X r9=0x%08X r11=0x%08X r13=0x%08X b00=0x%08X c00=0x%08X last=0x%08X" % (
        r["regs"][4], r["regs"][6], r["regs"][9], r["regs"][11], r["regs"][13], alias_mem_word(r, 0xB00), alias_mem_word(r, 0xC00),
        alias_mem_word(r, 0x017FFFFC)),
          r["fault"] is None and (r["regs"][4], r["regs"][6], r["regs"][9], r["regs"][11], r["regs"][13])
          == (0x12345678, 0x12345678, 0xB00, 0xC00, 0x017FFFFC)
          and (alias_mem_word(r, 0xB00), alias_mem_word(r, 0xC00), alias_mem_word(r, 0x017FFFFC)) == (0x12345678, 0x12345678, 0x12345678))
    r = alias_evaluate(p, "int_alias_zero")
    known("alias_zero_run", "r4=0x%08X mem0=0x%08X" % (r["regs"][4], alias_mem_word(r, 0)),
          r["fault"] is None and r["regs"][4] == 0x12345678 and alias_mem_word(r, 0) == 0x12345678)
    # Form fault rows by hand: lwzx EA = 0x01800000 (lis r9 at word 0) faults at word 1; lwzux and stwux EA = 0x01000000 + 0x00800000 =
    # 0x01800000 fault at word 2 with r9 still 0x01000000; stwu r9 = 0x01800000 - 4 = 0x017FFFFC, EA = r9 + 4 = 0x01800000 faults at word 2 with r9
    # still 0x017FFFFC; lis r9,0x8000 then lwz at -4 is EA 0x7FFFFFFC, above the RAM size, and faults at word 1.
    fidx = [alias_evaluate(p, n)["fault"] for n in ALIAS_FORM_FAULT_ROWS]
    ras = [alias_evaluate(p, n)["regs"][9] for n in ("int_alias_f_lwzux_end", "int_alias_f_stwux_end", "int_alias_f_stwu_end")]
    known("alias_form_fault_rows", "faults=%s ra=%s" % (fidx, ["0x%08X" % v for v in ras]),
          fidx == [1, 2, 2, 2, 1] and ras == [0x01000000, 0x01000000, 0x017FFFFC])
    # Phase 21 tape digest and guest counters, by hand.
    #   Bytes: 19 fields x (640 samples x 2 bytes = 1280 bytes per row) x 240 rows = 19 x 307200 = 5836800.
    #   Window: a field is 525 half-lines x 429 samples x 36 ticks = 8108100 ticks; 19 fields = 154053900 ticks = 51351300 retired.
    known("tape_digest_bytes", "bytes=%d fields=%d field_ticks=%d end_retired=%d" % (
        tape_digest()["bytes"], GUEST_FIELDS, 525 * 429 * 36, guest_end_retired()),
          tape_digest()["bytes"] == 19 * 1280 * 240 == 5836800 and 525 * 429 * 36 == 8108100
          and 19 * 8108100 == 154053900 and 154053900 // 3 == 51351300 == guest_end_retired())
    #   DI0 (line 1, HCT 1) is not evaluated at tick 0, so it rises at each frame wrap: 2 x 8108100 / 3 = 5405400 x k retired,
    #   k = 1..9 (9 x 5405400 = 48648600 is inside the window, 10 x 5405400 = 54054000 is not).
    #   DI1 (line 0x107 = 263, HCT 1) is half-line 2 x 262 = 524 of an even field: 524 x 36 x 429 = 8092656 ticks = 2697552
    #   retired, plus 5405400 k for k = 0..9 (the last, 2697552 + 48648600 = 51346152, is 5148 before the window end).
    di0 = [f for f in vi_di_raise_fetches(1, 1, VI_NOMINAL, 40) if f < guest_end_retired()]
    di1 = [f for f in vi_di_raise_fetches(263, 1, VI_NOMINAL, 40) if f < guest_end_retired()]
    known("guest_di_raises", "di0=%d first=%d last=%d di1=%d first=%d last=%d" % (len(di0), di0[0], di0[-1], len(di1), di1[0], di1[-1]),
          di0 == [5405400 * k for k in range(1, 10)] and 524 * 36 * 429 == 8092656 and 8092656 // 3 == 2697552
          and di1 == [2697552 + 5405400 * k for k in range(10)] and di1[-1] == 51346152 and 51351300 - 51346152 == 5148)
    #   Done is the entry of the ninth DI0 raise (frame word 9, retired 48648600). The mailbox then holds 9 DI0 entries and the
    #   DI1 entries before it (k = 0..8: 2697552 + 8 x 5405400 = 45940752 < 48648600 < 51346152), 18 in all; the inspector at the
    #   window end holds 9 + 10 = 19. SI is 0 (no SICOMCSR store, both masks 0), spurious 0 (every entry shows the VI bit), DEC 0:
    #   armed at index 0 with 0x00F00000 the crossing is time base 0 + 15728640 + 1, the first fetch is 4 x 15728641 = 62914564,
    #   beyond 51351300.
    c = guest_counters(p)
    known("guest_counters", "vi=%d si=%d dec=%d spurious=%d ext=%d frame=%d" % (
        c["vi_entries"], c["si_entries"], c["dec_entries"], c["spurious_entries"], c["ext_entries"], c["frame_word"]),
          c == {"vi_entries": 9 + 9, "si_entries": 0, "dec_entries": 0, "spurious_entries": 0, "ext_entries": 9 + 10, "frame_word": 9}
          and 4 * (0x00F00000 + 1) == 62914564 > 51351300 and 2697552 + 8 * 5405400 == 45940752 < 48648600)
    #   End state of the window, by hand. The last raise is DI1 at 51346152, 5148 before the end; the handler is 66 straight
    #   words plus the vector branch, so it has returned. The spin is the fourth _start word, 0x80003100 + 3 x 4 = 0x8000310C.
    #   Entry with MSR 0x8000: SRR0 0x8000310C, SRR1 0x8000 & 0x87C0FFFF = 0x8000, MSR cleared; the rfi restores 0x8000.
    #   DEC: the window end is 154053900 ticks = time base 12837825; armed at index 0 the read is 15728640 - 12837825 =
    #   2890815 = 0x2C1C3F, armed at index 100000 (time base 25000) it is 2915815 = 0x2C7DE7.
    e = guest_end_state(p)
    known("guest_end_state", "pending=%d msr=0x%08X srr0=0x%08X srr1=0x%08X dec=[0x%08X, 0x%08X]" % (
        e["pending"], e["msr"], e["srr0"], e["srr1"], e["dec_value_min"], e["dec_value_max"]),
          e == {"pending": 0, "msr": 0x8000, "srr0": 0x8000310C, "srr1": 0x8000, "dec_value_min": 0x2C1C3F, "dec_value_max": 0x2C7DE7}
          and 154053900 // 12 == 12837825 and 0x00F00000 - 12837825 == 2890815 == 0x2C1C3F and 2890815 + 25000 == 0x2C7DE7
          and 0x80003100 + 3 * 4 == 0x8000310C and 51351300 - 51346152 == 5148)
    # Phase 21 unit-control gaps, by hand (the scenario arithmetic is in the comments beside each scenario).
    #   rfi_align handler words: lis r4,0x8000 = 0x3C000000 | 4 << 21 | 0x8000 = 0x3C808000; ori r4,r4,0x3143 = 0x60000000 | 4 << 21 | 4 << 16
    #   | 0x3143 = 0x60843143; mtsrr0 r4 = 0x7C000000 | 4 << 21 | (SPR 26 as 26 << 5) << 11 | 467 << 1 = 0x7C9A03A6; rfi = 0x4C000064.
    #   The entry is before fetch 3 at SRR0 0x8000310C (main word 3); the handler stores SRR0 = 0x80003143, the rfi continues at
    #   0x80003140 (index 7), 0x80003144 (8), stop at 9 with pc 0x80003148 and SRR0 still 0x80003143.
    words = assemble_row("irq_unit_rfi_align_handler")
    t = evaluate(p, SCENARIOS["rfi_align"])
    known("rfi_align", "words=%s srr0=0x%08X pc=0x%08X retired=%d" % (["0x%08X" % w for w in words], t["srr0"], t["pc"], t["retired"]),
          words == [0x3C808000, 0x60843143, 0x7C9A03A6, 0x4C000064] and (t["srr0"], t["pc"], t["retired"]) == (0x80003143, 0x80003148, 9)
          and 0x3C000000 | 4 << 21 | 0x8000 == 0x3C808000 and 0x60000000 | 4 << 21 | 4 << 16 | 0x3143 == 0x60843143)
    #   late_enable_storm: lis, ori (0, 1), li r4,100 (2), mtctr (3), bdnz of word 4 runs 100 times at indexes 4..103, mtmsr at 104; the
    #   line has been held since fetch 0 so entries are before fetches 105..199 (95), one rfi each, retired 200, pc 0x80003118 (word 6).
    t = evaluate(p, SCENARIOS["late_enable_storm"])
    known("late_enable_storm", "entries=%d first=%d last=%d retired=%d pc=0x%08X" % (
        len(t["deliveries"]), t["deliveries"][0]["before"], t["deliveries"][-1]["before"], t["retired"], t["pc"]),
          (len(t["deliveries"]), t["deliveries"][0]["before"], t["deliveries"][-1]["before"], t["retired"], t["pc"])
          == (95, 4 + 100 + 1, 199, 200, 0x80003118) and 200 - 105 == 95 and 0x80003100 + 4 * 6 == 0x80003118)
    #   starved_isr: the raise fetch of half-line 2 is 2 x 36 x 429 / 3 = 10296; entries before 10296 + 3 j for j = 0..499 (handler lwz,
    #   addi, rfi), budget 10296 + 1500 = 11796, the spin word 10 at 0x80003128.
    t = evaluate(p, SCENARIOS["starved_isr"])
    known("starved_isr", "entries=%d raise=%d retired=%d pc=0x%08X" % (t["ext"], t["deliveries"][0]["before"], t["retired"], t["pc"]),
          (t["ext"], t["deliveries"][0]["before"], t["retired"], t["pc"]) == (500, 2 * 36 * 429 // 3, 11796, 0x80003128)
          and 2 * 36 * 429 // 3 == 10296 and 10296 + 3 * 500 == 11796)
    #   wrong_profile: lis (0), ori (1), mtmsr at 2 refused: two instructions retired, MSR 0, the pc stays at the mtmsr 0x80003100 + 8.
    t = evaluate(p, SCENARIOS["wrong_profile"])
    known("wrong_profile", "refused_at=%d retired=%d msr=0x%08X pc=0x%08X deliveries=%d" % (
        t["refused"][0], t["retired"], t["msr"], t["pc"], len(t["deliveries"])),
          (t["refused"][0], t["retired"], t["msr"], t["pc"], len(t["deliveries"])) == (2, 2, 0, 0x80003108, 0))
    #   Guest layout: external handler at 0x80003100 + 4 x 14 = 0x80003138, branch offset 0x3138 - 0x500 = 0x2C38, word 0x48000000 |
    #   0x2C38 = 0x48002C38; decrementer handler at 0x80003138 + 4 x 66 = 0x80003240, offset 0x3240 - 0x900 = 0x2940, 0x48002940.
    #   Buffer A at physical 0x00100000: top 0x0010 0x0000, bottom one 1280-byte row on, 0x00100500: 0x0010 0x0500. Buffer B at
    #   physical 0x01000000 is past 2^24: stored shifted right by 5 with the flag, 0x01000000 >> 5 = 0x00080000 gives 0x1008 0x0000
    #   and (0x01000000 + 1280) >> 5 = 0x00080028 gives 0x1008 0x0028. The table is sixteen sets in frame-word order: sets 1, 3, 5
    #   and 7 are buffer B and every other set is buffer A (derivation in the next known answer), 16 x 4 = 64 words, 256 bytes.
    lay = guest_layout()
    set_a = [0x0010, 0x0000, 0x0010, 0x0500]
    set_b = [0x1008, 0x0000, 0x1008, 0x0028]
    table = set_a + set_b + set_a + set_b + set_a + set_b + set_a + set_b + set_a * 8
    known("guest_layout", "vectors=%s flip_words=%d flip_bytes=%d sets_b=%s" % (
        ["0x%08X" % lay["vector_words"][k] for k in ("ext", "dec")], len(lay["flip_table_words"]), 4 * len(lay["flip_table_words"]),
        [j for j in range(16) if lay["flip_table_words"][4 * j] == 0x1008]),
          lay == {"vector_words": {"ext": 0x48002C38, "dec": 0x48002940}, "flip_table_words": table}
          and len(table) == 64 and 0x48000000 | 0x2C38 == 0x48002C38 and 0x3100 + 4 * 14 == 0x3138 and 0x3138 + 4 * 66 == 0x3240
          and 0x3240 - 0x900 == 0x2940 and 0x01000000 >> 5 == 0x00080000 and (0x01000000 + 1280) >> 5 == 0x00080028)
    #   Flip sets (owner decision R-01). The DI0 raises fall at 2, 4, ..., 18 field lengths (VCT 1, one raise per two fields, the
    #   first at the end of field 2). A raise exactly at s field lengths is first seen by serial s + 1 (the handler flips after
    #   the boundary), so serials 1 and 2 see frame word 0, serials 3 and 4 see 1, ..., serials 17 and 18 see 8 and serial 19 sees
    #   9. With the v0.6 letters AABBAABBAABBAABBAAA the pairs (1,2) (3,4) ... (17,18) are A, B, A, B, A, B, A, B, A for frame words
    #   0..8 and serial 19 is A for frame word 9: sets 1, 3, 5 and 7 are B, every other set (including the unreached 10 to 15) is A.
    frame_words = guest_frame_words()
    known("guest_flip_sets", "frame_words=%s letters=%s" % (frame_words, "".join(guest_set_letters())),
          frame_words == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9]
          and "".join(guest_set_letters()) == "ABABABABAAAAAAAA" and GUEST_DISPLAYED_BUFFERS == "AABBAABBAABBAABBAAA")
    return out


def self_test():
    cases = hand_cases(MODEL)
    known = known_answers(MODEL)
    failures = [name for name, ok in cases if not ok] + ["known:" + name for name, _, ok in known if not ok]
    # Mutation self-check: the same case lists must reject a wrong mask and a DEC off-by-one.
    mutants = (("srr1_mask_bit", Params(srr1_mask=SRR1_ENTRY_MASK ^ bit(12))),
               ("clear_mask_bit", Params(entry_clear=MSR_ENTRY_CLEAR ^ MSR_VALUE["ME"])),
               ("restore_mask_bit", Params(restore=RFI_RESTORE_MASK | MSR_VALUE["PM"])),
               ("dec_off_by_one", Params(dec_cross_offset=2)),
               ("dec_off_by_one_low", Params(dec_cross_offset=0)),
               ("priority_swapped", Params(external_first=False)),
               ("alias_halfword", Params(alias=AliasRule(widths=(2, 4)))),
               ("alias_fetch", Params(alias=AliasRule(fetch=True))),
               ("alias_bound", Params(alias=AliasRule(ram_size=ALIAS_RAM_SIZE + 4))),
               ("alias_legacy", Params(alias=AliasRule(interrupt_only=False))),
               ("alias_bound_tight", Params(alias=AliasRule(ram_size=ALIAS_RAM_SIZE - 4))),
               ("alias_unaligned", Params(alias=AliasRule(aligned=False))),
               ("alias_dr_gate", Params(alias=AliasRule(needs_dr=True))),
               ("alias_dform_only", Params(alias=AliasRule(indexed=False))),
               ("alias_no_update", Params(alias=AliasRule(update=False))),
               ("rfi_pc_unaligned", Params(rfi_pc_mask=M32)),
               ("rfi_pc_one_bit", Params(rfi_pc_mask=0xFFFFFFFE)))
    mutant_lines = []
    for name, mutant in mutants:
        caught = any(not ok for _, ok in hand_cases(mutant)) or any(not ok for _, _, ok in known_answers(mutant))
        mutant_lines.append((name, caught))
        if not caught:
            failures.append("mutant_accepted:" + name)
    total = len(cases) + len(mutant_lines)
    if failures:
        print("IRQ_REF_SELFTEST_FAIL " + ",".join(failures))
        return 1
    for name, _ in cases:
        print("IRQ_REF_CASE " + name)
    for name, _ in mutant_lines:
        print("IRQ_REF_CASE mutant_rejected_" + name)
    for name, text, _ in known:
        print("IRQ_REF_KNOWN %s %s" % (name, text))
    print("IRQ_REF_SELFTEST_PASS cases=%d known_answers=%d" % (total, len(known)))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description="Independent interrupt and decrementer oracle")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--check", metavar="FILE")
    parser.add_argument("--tags", action="store_true")
    parser.add_argument("--file", metavar="FILE")
    parser.add_argument("--labels", action="store_true")
    parser.add_argument("--check-history", action="store_true")
    parser.add_argument("--since", metavar="REV")
    parser.add_argument("--tape-digest", action="store_true", help="print the v0.6 pixel and rumble digest line the ISR guest must reproduce")
    parser.add_argument("--guest-counters", action="store_true", help="print the ISR guest handler counters of the 19-field window")
    parser.add_argument("--guest-layout", action="store_true", help="print the ISR guest vector words and flip-table words")
    parser.add_argument("--guest-end-state", action="store_true", help="print the inspector state the ISR guest window ends in")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.tape_digest:
        print(tape_digest_line())
        return 0
    if args.guest_counters:
        print(guest_counters_line())
        return 0
    if args.guest_layout:
        print(guest_layout_line())
        return 0
    if args.guest_end_state:
        print(guest_end_state_line())
        return 0
    if args.check:
        return check_file(args.check)
    if args.tags:
        parser.error("--tags needs --file") if not args.file else None
        return print_tags(args.file)
    if args.labels:
        return print_labels()
    if args.check_history:
        return check_history(args.since)
    parser.error("one mode is required")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
