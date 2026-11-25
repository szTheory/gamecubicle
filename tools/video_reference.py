#!/usr/bin/env python3
"""Independent derivation behind every tagged literal in tests/video_api.c.

This script derives the Phase 15 expected values of the homebrew-vi-1 field-end latch and raw frame
API from facts that exist outside the emulator: the NTSC broadcast standard (exact rationals, taken
read-only from tools/time_reference.py), the PowerPC instruction field layouts, the documented VI
register layouts and the project's stated geometry and latch rules (CONTEXT [Latch semantics]). It
shares no code with src/, never reads build output and never runs the emulator. Time is the model
clock only: every retired instruction advances 3 model ticks, never hardware cycles. The geometry
rules here (tier order mode, bounds, extent; the top-left page-offset flag governing both parities;
all 24 base bits) are project-defined and hardware-unverified.

A tag is a C literal followed by a comment `ref:<id>`. For every id derived here the C file must
carry exactly one tag whose literal equals the derived value, and no tag this script does not
define may appear.

    python3 -I tools/video_reference.py --check tests/video_api.c
    python3 -I tools/video_reference.py --self-test
"""
import argparse
import json
import re
import struct
import sys
import tempfile
from pathlib import Path

# The -I flag drops the script directory from sys.path: add exactly this directory, once, and do
# not leave bytecode behind in a tracked tree. time_reference (and through it forms_reference) are
# tracked, stdlib-only reference tools imported read-only for the NTSC anchors and field layouts.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import time_reference as tr  # noqa: E402

DEFAULT_C_FILE = Path(__file__).resolve().parents[1] / "tests" / "video_api.c"
RAM_BYTES = tr.RAM_BYTES                                    # 24 MiB of main memory
MAX_WIDTH, MAX_HEIGHT = 720, 576                            # the supported picture bound
SAMPLE_BYTES = 2                                            # packed YUYV: two bytes per sample
ORACLE_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "vi" / "oracle.json"
FNV_BASIS = 0xCBF29CE484222325                              # FNV-1a 64-bit, the standard offset basis
FNV_PRIME = 0x100000001B3                                   # and the standard prime
MASK64 = (1 << 64) - 1


def require(condition, message):
    if not condition:
        raise ValueError(message)


# --- the VI register file: field decode over the layouts of tools/time_reference.py -------------

HALF = {name: (offset, {field: (lsb, width) for field, lsb, width, _ in fields})
        for name, offset, fields in tr.VI_HALVES if fields is not None}


def get(regs, half, field):
    offset, fields = HALF[half]
    lsb, width = fields[field]
    return (regs[offset] >> lsb) & ((1 << width) - 1)


def compose(**halves):
    """A register file from the reset values with the given halves replaced; each half is a dict of
    field values (an omitted field is 0). Raises when a value does not fit its field."""
    regs = dict(tr.REG_RESET)
    for half, values in halves.items():
        offset, fields = HALF[half]
        unknown = set(values) - set(fields)
        require(not unknown, "unknown field %s of %s" % (sorted(unknown), half))
        word = 0
        for field, value in values.items():
            lsb, width = fields[field]
            require(0 <= value < (1 << width), "%s.%s value %d does not fit %d bits" % (half, field, value, width))
            word |= value << lsb
        regs[offset] = word
    return regs


def base_halves(base_field, poff=0, xoff=0):
    """The high and low halves of a left base register pair for a 24-bit field value."""
    require(0 <= base_field < (1 << 24), "base field is 24 bits")
    return {"poff": poff, "hofs": xoff, "addr_hi": base_field >> 16}, {"addr_lo": base_field & 0xFFFF}


# --- the pinned geometry rule (CONTEXT [Latch semantics], RESEARCH R1 and R2) ------------------

def geometry(regs, parity, ram_size=RAM_BYTES):
    """Decode one parity of the picture registers. tier is 0 (valid), 1 (mode), 2 (bounds) or
    3 (address and extent); the first failing tier decides. Tiers 1 and 2 report zero geometry,
    tier 3 reports the geometry it passed. The top-left page-offset flag and x offset govern both
    parities; the bottom-left high bits 12:8 are stored and ignored; all 24 base bits are used."""
    g = {"blank": True, "tier": 0, "width": 0, "height": 0, "stride_bytes": 0, "required_bytes": 0,
         "base": 0, "step": 0, "extent": 0}
    mode_bad = (get(regs, "dcr", "enb") == 0 or get(regs, "dcr", "nin") == 1 or get(regs, "dcr", "d3") == 1
                or get(regs, "dcr", "fmt") != 0 or get(regs, "hscale", "enb") == 1
                or get(regs, "tfbl_hi", "hofs") != 0)
    if mode_bad:
        g["tier"] = 1
        return g
    width = 16 * get(regs, "stride", "wpl")
    height = get(regs, "vtr", "acv")
    if not (1 <= width <= MAX_WIDTH and 1 <= height <= MAX_HEIGHT):
        g["tier"] = 2
        return g
    g.update(width=width, height=height, stride_bytes=width * SAMPLE_BYTES)
    g["required_bytes"] = g["stride_bytes"] * height
    left = ("tfbl_hi", "tfbl_lo") if parity == 0 else ("bfbl_hi", "bfbl_lo")
    field = (get(regs, left[0], "addr_hi") << 16) | get(regs, left[1], "addr_lo")
    base = field << 5 if get(regs, "tfbl_hi", "poff") == 1 else field
    step = 32 * get(regs, "stride", "std")
    extent = (height - 1) * step + g["stride_bytes"]
    g.update(base=base, step=step, extent=extent)
    if base % 2 == 1 or base > ram_size or extent > ram_size - base:
        g["tier"] = 3
        return g
    g["blank"] = False
    return g


def standard_regs(wpl=40, std=0x50, acv=240):
    """Display enabled, interlaced, no scaling, a field of the given picture; the top base 0x100000."""
    top_hi, top_lo = base_halves(0x100000)
    bottom_hi, bottom_lo = base_halves(0x100000 + wpl * 32)
    return compose(vtr={"equ": tr.EQU, "acv": acv}, dcr={"enb": 1}, hscale={"step": 0x100},
                   stride={"std": std, "wpl": wpl}, tfbl_hi=top_hi, tfbl_lo=top_lo,
                   bfbl_hi=bottom_hi, bfbl_lo=bottom_lo)


# --- the latch schedule on the nominal field (project-defined polled timing) -------------------

def latch_at(serial):
    """Serial s latches when s nominal fields have been retired: the retired count, the boundary tick
    and the parity of the field that ended (parity 0 is the first field of a frame)."""
    require(serial >= 1, "serials start at 1")
    return tr.FIELD_RETIRED * serial, tr.FIELD * serial, (serial - 1) % 2


# --- the hostile-geometry scenes (hand-assembled guests of tests/video_api.c) ------------------------
# A scene is a picture-register set programmed by a guest that then idles, read back at the first
# field end (top) and, for two-parity scenes, the second (bottom). Every scene states its intended
# outcome per parity; geometry() has to agree with that statement, and the C table rows must
# program exactly the register halves composed here.

ZERO, GEOM, VALID = 0, 1, 2          # zero-size blank, blank with geometry, valid picture
REG_ORDER = [0x00, 0x02, 0x4A, 0x48, 0x1C, 0x1E, 0x24, 0x26]   # vtr, dcr, hsr, stride, top hi/lo, bottom hi/lo
LOW, HIGH, TOP24, EDGE_LO, EXACT, MAX, MAX_END = (0x00100000, 0x01000000, 0x00FFE000, 0x017FF000,
                                                  0x0176A000, 0x00100000, RAM_BYTES - 829_440)
BOTTOM_LOW = LOW + 0x800                                            # the bottom field of the small scenes


def scene_regs(acv=4, wpl=2, std=2, dcr=None, hsr_enb=0, top=(LOW, 0, 0), bottom=(BOTTOM_LOW, 0, 0)):
    """Registers of a scene. top and bottom are (base, flag, x offset), the base a physical byte address
    that the register pair must give: with the flag it is stored shifted right by 5 (so it is a multiple
    of 32), without it as it is. ("field", value, flag, x offset) stores a raw 24-bit field value."""
    def pair(spec):
        if spec[0] == "field":
            return base_halves(spec[1], spec[2], spec[3])
        base, flag, xoff = spec
        if flag:
            require(base % 32 == 0, "a flagged base is a multiple of 32")
            return base_halves(base >> 5, flag, xoff)
        return base_halves(base, flag, xoff)
    top_hi, top_lo = pair(top)
    bottom_hi, bottom_lo = pair(bottom)
    return compose(vtr={"equ": tr.EQU, "acv": acv}, dcr={"enb": 1} if dcr is None else dcr,
                   hscale={"step": 0x100, "enb": hsr_enb}, stride={"std": std, "wpl": wpl},
                   tfbl_hi=top_hi, tfbl_lo=top_lo, bfbl_hi=bottom_hi, bfbl_lo=bottom_lo)


FAR = (0xFFFFFF << 5, 1, 0)                                        # field 0xFFFFFF with the flag: 0x1FFFFFE0
MIB = 1 << 20
# (group, name, blob set, parities, scene_regs keywords, intended kind per parity)
SCENES = [
    ("bm", "valid_control", "LOW", 2, {}, (VALID, VALID)),
    ("bm", "ignored_bits", "LOW", 1, {"dcr": {"enb": 1, "rst": 1, "le0": 3, "le1": 3}}, (VALID,)),
    ("bm", "enable0", "LOW", 1, {"dcr": {}}, (ZERO,)),
    ("bm", "non_interlace", "LOW", 1, {"dcr": {"enb": 1, "nin": 1}}, (ZERO,)),
    ("bm", "three_d", "LOW", 1, {"dcr": {"enb": 1, "d3": 1}}, (ZERO,)),
    ("bm", "format1", "LOW", 1, {"dcr": {"enb": 1, "fmt": 1}}, (ZERO,)),
    ("bm", "format2", "LOW", 1, {"dcr": {"enb": 1, "fmt": 2}}, (ZERO,)),
    ("bm", "format3", "LOW", 1, {"dcr": {"enb": 1, "fmt": 3}}, (ZERO,)),
    ("bm", "hsr_scale", "LOW", 1, {"hsr_enb": 1}, (ZERO,)),
    ("bm", "top_xoff", "LOW", 1, {"top": (LOW, 0, 1)}, (ZERO,)),
    ("bm", "wpl0", "LOW", 1, {"wpl": 0}, (ZERO,)),
    ("bm", "wpl46", "LOW", 1, {"wpl": 46}, (ZERO,)),
    ("bm", "wpl45", "LOW", 1, {"wpl": 45, "std": 45}, (VALID,)),
    ("bm", "acv0", "LOW", 1, {"acv": 0}, (ZERO,)),
    ("bm", "acv577", "LOW", 1, {"acv": 577}, (ZERO,)),
    ("bm", "acv576", "LOW", 1, {"acv": 576, "wpl": 1, "std": 1}, (VALID,)),
    ("bm", "odd_base", "LOW", 1, {"top": (LOW + 1, 0, 0)}, (GEOM,)),
    ("bm", "base_2mod4", "LOW", 1, {"top": (LOW + 2, 0, 0)}, (VALID,)),
    ("bm", "base_at_ram_end", "LOW", 1, {"top": (RAM_BYTES, 1, 0)}, (GEOM,)),
    ("bm", "base_past_ram_end", "LOW", 1, {"top": (RAM_BYTES + 32, 1, 0)}, (GEOM,)),
    ("bm", "base_max", "LOW", 1, {"top": FAR}, (GEOM,)),
    ("bm", "prec_enable0_extent", "LOW", 1, {"dcr": {}, "top": FAR}, (ZERO,)),
    ("bm", "prec_width_extent", "LOW", 1, {"wpl": 46, "top": FAR}, (ZERO,)),
    ("bm", "prec_height_extent", "LOW", 1, {"acv": 577, "top": FAR}, (ZERO,)),
    ("bm", "prec_xoff_extent", "LOW", 1, {"top": (0x1FFFFFE0, 1, 1)}, (ZERO,)),
    ("bm", "odd_bottom_after_valid", "LOW", 2, {"bottom": (BOTTOM_LOW + 1, 0, 0)}, (VALID, GEOM)),
    ("po", "p1_top_flag_bottom_preshifted", "POFF", 2,
     {"top": (HIGH, 1, 0), "bottom": ("field", (HIGH + 0x800) >> 5, 0, 0)}, (VALID, VALID)),
    ("po", "p2_bottom_flag_ignored", "POFF", 2, {"bottom": ("field", BOTTOM_LOW, 1, 0)}, (VALID, VALID)),
    ("po", "p3_both_flags", "POFF", 2, {"top": (HIGH, 1, 0), "bottom": (HIGH + 0x800, 1, 0)}, (VALID, VALID)),
    ("po", "p4_no_flags", "POFF", 2, {}, (VALID, VALID)),
    ("po", "p5_bits8_5_unshifted", "POFF", 2,
     {"top": (LOW + 0x120, 0, 0), "bottom": (LOW + 0x920, 0, 0)}, (VALID, VALID)),
    ("po", "p6_top_xoff_both", "POFF", 2, {"top": (LOW, 0, 1)}, (ZERO, ZERO)),
    ("po", "p6_bottom_xoff_only", "POFF", 2, {"bottom": (BOTTOM_LOW, 0, 1)}, (VALID, VALID)),
    ("po", "p7_all_24_bits", "POFF", 2, {"top": (TOP24, 0, 0), "bottom": (TOP24 + 0x800, 0, 0)}, (VALID, VALID)),
    ("ee", "end_minus_32", "EDGE", 1, {"top": (RAM_BYTES - 32 - 256, 1, 0)}, (VALID,)),
    ("ee", "exact_end", "EDGE", 1, {"top": (RAM_BYTES - 256, 1, 0)}, (VALID,)),
    ("ee", "end_plus_32", "EDGE", 1, {"top": (RAM_BYTES - 256 + 32, 1, 0)}, (GEOM,)),
    ("ee", "exact_extent", "EXACT", 2,
     {"acv": 240, "wpl": 40, "std": 0x50, "top": (EXACT, 1, 0), "bottom": ("field", (EXACT + 1280) >> 5, 0, 0)}, (VALID, VALID)),
    ("ee", "exact_extent_plus_32", "EXACT", 2,
     {"acv": 240, "wpl": 40, "std": 0x50, "top": (EXACT, 1, 0), "bottom": ("field", (EXACT + 1312) >> 5, 0, 0)}, (VALID, GEOM)),
    ("ee", "max_picture", "MAX", 1, {"acv": 576, "wpl": 45, "std": 45}, (VALID,)),
    ("ee", "max_picture_at_end", "MAX_END", 1,
     {"acv": 576, "wpl": 45, "std": 45, "top": (MAX_END, 1, 0)}, (VALID,)),
    ("ee", "stride0_alias", "LOW", 1, {"acv": 240, "wpl": 40, "std": 0}, (VALID,)),
]
SET_ORDER = ["LOW", "POFF", "EDGE", "EXACT", "MAX", "MAX_END"]
SCENE_REGS = {}


def derive_scenes(d):
    for group, name, blob_set, parities, keywords, want in SCENES:
        require(name not in SCENE_REGS and blob_set in SET_ORDER and len(want) == parities,
                "scene %s is malformed" % name)
        regs = scene_regs(**keywords)
        SCENE_REGS[name] = [regs[offset] for offset in REG_ORDER]
        for parity in range(parities):
            g = geometry(regs, parity)
            kind = ZERO if g["tier"] in (1, 2) else (GEOM if g["tier"] == 3 else VALID)
            require(kind == want[parity], "scene %s parity %d: derived kind %d, stated kind %d"
                    % (name, parity, kind, want[parity]))
            key = "vid_%s_%s_" % (group, name)
            d.add(key + "k%d" % parity, kind)
            d.add(key + "r%d" % parity, g["required_bytes"])
            if kind == VALID:
                d.add(key + "s%d" % parity, g["base"])
            d.vec(1)


# --- latch timing: serials, live registers, short fields ----------------------------------------------

def field_half_lines(acv, parity):
    """Half-lines of a field as the polled-timing rule latches them at the field start: three times the
    equalization half-lines, the pre- and post-blanking half-lines of that parity (the odd-field pair for
    the first field of a frame, the even-field pair for the second) and twice the active lines."""
    pre, post = (tr.PRB_ODD, tr.PSB_ODD) if parity == 0 else (tr.PRB_EVEN, tr.PSB_EVEN)
    length = 3 * tr.EQU + pre + 2 * acv + post
    require(1 <= length <= tr.FIELD_MAX, "field length outside the latched range")
    return length


def derive_timing(d):
    for serial in (2, 3, 4):
        d.add("vid_field%d_retired" % serial, latch_at(serial)[0])
    for serial in (3, 4):
        d.add("vid_field%d_ticks" % serial, latch_at(serial)[1])
    d.vec(5)

    # A guest that stores the active lines (100) during the first field: that field still ends at the
    # nominal tick (timing registers apply at the next field start), the stored height is latched at
    # once, and the next two fields are 245 half-lines long.
    require(field_half_lines(100, 1) == 245 and field_half_lines(100, 0) == 245, "245 half-lines at 100 active lines")
    ticks2 = tr.FIELD + field_half_lines(100, 1) * tr.HALF_LINE
    ticks3 = ticks2 + field_half_lines(100, 0) * tr.HALF_LINE
    require(ticks2 % tr.K == 0 and ticks3 % tr.K == 0, "every latch tick is a whole number of retired instructions")
    d.add("vid_mid_field2_ticks", ticks2)
    d.add("vid_mid_field2_retired", ticks2 // tr.K)
    d.add("vid_mid_field3_ticks", ticks3)
    d.add("vid_mid_field3_retired", ticks3 // tr.K)
    narrow = geometry(scene_regs(acv=100, wpl=2, std=2, top=(LOW, 0, 0), bottom=(0x108000, 0, 0)), 0)
    wide = geometry(scene_regs(acv=240, wpl=2, std=2, top=(LOW, 0, 0), bottom=(0x108000, 0, 0)), 0)
    require(not narrow["blank"] and not wide["blank"], "the flip and mid-field pictures are valid")
    d.add("vid_mid_required", narrow["required_bytes"])
    d.add("vid_flip_required", wide["required_bytes"])
    d.vec(3)

    # One-half-line fields: equalization 0, active lines 0 and one pre-blanking half-line.
    require(field_half_lines_raw(0, 0, 1, 0) == 1, "a field of one half-line")
    d.add("vid_half_line_ticks", tr.HALF_LINE)
    d.add("vid_half_line_retired", tr.HALF_LINE // tr.K)
    require(tr.HALF_LINE % tr.K == 0, "a half-line is a whole number of retired instructions")
    d.vec(1)


def field_half_lines_raw(equ, acv, pre, post):
    return 3 * equ + pre + 2 * acv + post


# --- the compiled guest's literal band specification (fixtures/vi/oracle.json) ----------------------

def fnv1a64(data, state=FNV_BASIS):
    """Standard FNV-1a, 64 bits: xor the byte, then multiply by the prime, modulo 2**64."""
    for byte in data:
        state = ((state ^ byte) * FNV_PRIME) & MASK64
    return state


def load_oracle(path=ORACLE_PATH):
    """The oracle as strict JSON: duplicate keys and non-finite numbers are refused."""
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "oracle duplicate key " + key)
            result[key] = value
        return result

    def nonfinite(text):
        raise ValueError("oracle non-finite number " + text)

    return json.loads(Path(path).read_text(), object_pairs_hook=pairs, parse_constant=nonfinite)


def band_samples(oracle, frame, parity, band):
    """The four bytes (Y0, Cb, Y1, Cr) of one band of one field: the source-level band formula."""
    luma = oracle["base_luma"][band] + oracle["luma_frame_step"] * (frame - 1) + oracle["luma_parity_step"] * parity
    cb = oracle["cb_start"] + oracle["cb_frame_step"] * (frame - 1)
    cr = oracle["cr_start"] + oracle["cr_frame_step"] * (frame - 1)
    require(16 <= luma <= 235 and 16 <= cb <= 240 and 16 <= cr <= 240, "band sample outside the legal range")
    return luma, cb, luma, cr


def serial_frame_parity(serial):
    """Serial s (1-based) shows frame (s + 1) div 2 with parity (s - 1) mod 2."""
    return (serial + 1) // 2, (serial - 1) % 2


def field_digests(oracle):
    """Re-derive the 32 palette words and the eight latched fields from the literal band formula.

    The palette words of the oracle must equal the words re-derived from the formula; each field is
    built row by row (a row is one band's four bytes repeated across the width); the FNV-1a-64 is taken
    per field and over the concatenation of all fields, with the standard basis and prime. Nothing
    here reads emulator bytes."""
    width, height, stride = oracle["width"], oracle["height"], oracle["stride_bytes"]
    bands, rows_per_band, frames = oracle["bands"], oracle["rows_per_band"], oracle["frames"]
    require(stride == width * SAMPLE_BYTES and bands * rows_per_band == height, "oracle geometry is inconsistent")
    require(oracle["fields"] == 2 * frames and len(oracle["palette_words"]) == frames * 2 * bands,
            "oracle field and palette counts are inconsistent")
    require(len(oracle["base_luma"]) == bands and oracle["group_bytes"] == ["Y0", "Cb", "Y1", "Cr"],
            "oracle band list or byte order is inconsistent")
    words = []
    for frame in range(1, frames + 1):
        for parity in range(2):
            for band in range(bands):
                y0, cb, y1, cr = band_samples(oracle, frame, parity, band)
                words.append(y0 << 24 | cb << 16 | y1 << 8 | cr)
    require(words == oracle["palette_words"], "oracle palette words differ from the band formula")
    fields, digests, state = [], [], FNV_BASIS
    for serial in range(1, oracle["fields"] + 1):
        frame, parity = serial_frame_parity(serial)
        field = bytearray()
        for band in range(bands):
            row = bytes(band_samples(oracle, frame, parity, band)) * (width // 2)
            require(len(row) == stride, "a row is one stride")
            field += row * rows_per_band
        require(len(field) == stride * height, "a field is stride x height bytes")
        fields.append(bytes(field))
        digests.append(fnv1a64(field))
        state = fnv1a64(field, state)
    total = sum(len(field) for field in fields)
    return {"fields": fields, "digests": digests, "total_digest": state, "total_bytes": total, "palette": words}


_ORACLE_CACHE = []


def guest_fields():
    if not _ORACLE_CACHE:
        _ORACLE_CACHE.append(field_digests(load_oracle()))
    return _ORACLE_CACHE[0]


# --- the derived tags ---------------------------------------------------------------------------

class Derived:
    def __init__(self):
        self.tags = {}
        self.vectors = 0

    def add(self, key, value):
        require(key not in self.tags, "duplicate tag " + key)
        self.tags[key] = value

    def vec(self, count=1):
        self.vectors += count


CAPABILITY_BITS = ["DIRECT_ENTRY", "BOUNDED_ADVANCE", "INSPECTION", "BOOT", "INPUT", "VIDEO", "AUDIO",
                   "MEDIA", "SNAPSHOT", "DOL_LOAD", "ELF_LOAD", "GUEST_TIME", "MMIO"]


def capability_value(names):
    return sum(1 << CAPABILITY_BITS.index(name) for name in names)


SYNTHETIC_CAPS = ["DIRECT_ENTRY", "BOUNDED_ADVANCE", "INSPECTION"]
FLAT_CAPS = SYNTHETIC_CAPS + ["DOL_LOAD", "ELF_LOAD"]
VI_CAPS = FLAT_CAPS + ["GUEST_TIME", "MMIO", "VIDEO"]
UNSUPPORTED_CONTENT = 5                                      # the last status before the two new ones


def derive_constants(d):
    retired, ticks, parity = latch_at(1)
    d.add("vid_field_retired", retired)
    d.add("vid_field_ticks", ticks)
    d.add("vid_field2_ticks", latch_at(2)[1])
    require(parity == 0 and latch_at(2)[2] == 1, "the first field is parity 0 and the second parity 1")
    d.vec(3)

    g = geometry(standard_regs(), 0)
    require(not g["blank"] and g["tier"] == 0, "the standard picture is valid")
    d.add("vid_width", g["width"])
    d.add("vid_height", g["height"])
    d.add("vid_row_bytes", g["stride_bytes"])
    d.add("vid_frame_bytes", g["required_bytes"])
    d.vec(1)

    # The size-prefixed output struct: eight 32-bit members, then two 64-bit members, no padding.
    d.add("vid_struct_size", struct.calcsize("<8I2Q"))
    d.add("vid_off_serial", struct.calcsize("<8I"))
    d.add("vid_off_tick", struct.calcsize("<8I1Q"))
    d.add("vid_status_unsupported", UNSUPPORTED_CONTENT)
    d.add("vid_status_too_small", UNSUPPORTED_CONTENT + 1)
    d.add("vid_status_no_frame", UNSUPPORTED_CONTENT + 2)
    d.add("vid_cap_video", capability_value(["VIDEO"]))
    d.add("vid_flag_blank", 1)                               # flags bit 0; all other bits reserved
    d.add("vid_format_yuyv", 1)
    d.add("vid_caps_synthetic", capability_value(SYNTHETIC_CAPS))
    d.add("vid_caps_flat", capability_value(FLAT_CAPS))
    d.add("vid_caps_vi", capability_value(VI_CAPS))
    d.vec(3)

    # The tracer guest: stride register (words per line 40 in 14:8, step 0x50 in 7:0) and the bottom
    # base one source row (the 1,280-byte packed row of a 640-sample picture) above the top base.
    d.add("vid_tracer_stride", compose(stride={"wpl": 40, "std": 0x50})[0x48])
    bottom_hi, bottom_lo = base_halves(0x100000 + g["stride_bytes"])
    require(bottom_hi == {"poff": 0, "hofs": 0, "addr_hi": 0x10}, "the bottom base keeps the high half 0x10")
    d.add("vid_tracer_bottom_lo", bottom_lo["addr_lo"])
    d.add("vid_max_bytes", MAX_WIDTH * MAX_HEIGHT * SAMPLE_BYTES)
    d.vec(1)

    # The facts the write-stream fuzz model states for itself: the picture bound, the RAM size and the range of a
    # latched field length (outside 1 to 2047 half-lines the field is the nominal 525).
    require(MAX_WIDTH * SAMPLE_BYTES * MAX_HEIGHT == 829_440, "the bound is the 829,440-byte maximum picture")
    d.add("vid_max_width", MAX_WIDTH)
    d.add("vid_max_height", MAX_HEIGHT)
    d.add("vid_ram_bytes", RAM_BYTES)
    d.add("vid_field_max_half_lines", tr.FIELD_MAX)
    d.add("vid_field_half_lines", tr.FIELD_HALF_LINES)
    d.add("vid_ticks_per_retired", tr.K)
    d.vec(1)


def guest_idle(oracle):
    """The idle loop of the startup file: the entry plus the instructions before the `idle:` label."""
    text = Path(__file__).resolve().parents[1].joinpath("fixtures", "vi", "start.s").read_text()
    lines = [line.split("#")[0].strip() for line in text.splitlines()]
    body = lines[lines.index("_start:") + 1:lines.index("idle:")]
    count = sum(1 for line in body if line)
    require(count == 3, "the startup is lis, ori, bl before the idle label")
    return oracle["entry"] + 4 * count


def derive_guest(d):
    """The tagged values of the compiled guest cases: the band formula constants, the digests of the eight
    fields, the mailbox words, the completion bound and the planted values of the failing controls. Every
    number comes from the literal oracle (fixtures/vi/oracle.json) through the formula above."""
    oracle = load_oracle()
    guest = guest_fields()
    g = geometry(standard_regs(), 0)
    require((oracle["width"], oracle["height"], oracle["stride_bytes"]) == (g["width"], g["height"], g["stride_bytes"]),
            "the oracle picture is the standard 640 x 240 picture")
    require(oracle["source_step"] == g["step"] and oracle["fields"] == 8 and oracle["frames"] == 4,
            "the oracle step and counts")
    require(oracle["field_retired"] == tr.FIELD_RETIRED and oracle["field_ticks"] == tr.FIELD
            and oracle["frame_retired"] == 2 * tr.FIELD_RETIRED, "the oracle timing anchors are the NTSC closed forms")
    require(oracle["retired_bound"] > 4 * oracle["frame_retired"], "the completion bound is past the last field end")
    require(oracle["cr_frame_step"] < 0 and oracle["cb_frame_step"] > 0, "Cb rises and Cr falls with the frame")

    # The base halves of both buffers decode, under the project geometry rule, to the stated addresses.
    for name in ("xfb_a", "xfb_b"):
        buf = oracle[name]
        regs = dict(tr.REG_RESET)
        regs.update({0x00: oracle["registers"]["vtr_active_lines"] << 4 | (tr.REG_RESET[0x00] & 0xF), 0x02: oracle["registers"]["dcr"],
                     0x48: oracle["registers"]["picture_stride"], 0x1C: buf["top_base_halves"][0],
                     0x1E: buf["top_base_halves"][1], 0x24: buf["bottom_base_halves"][0], 0x26: buf["bottom_base_halves"][1]})
        top, bottom = geometry(regs, 0), geometry(regs, 1)
        require(not top["blank"] and not bottom["blank"] and (top["width"], top["height"]) == (640, 240),
                "the guest registers of " + name + " give a valid 640 x 240 picture")
        require(top["base"] == buf["physical"] and bottom["base"] == buf["physical"] + oracle["stride_bytes"],
                "the guest base registers of " + name + " decode to its physical address and one row above it")
        require(buf["virtual"] == 0x80000000 + buf["physical"] and bool(buf["page_offset"]) == (buf["physical"] >= 1 << 24),
                "the virtual address and the page-offset flag of " + name)
        d.vec(1)

    for band, value in enumerate(oracle["base_luma"]):
        d.add("vid_guest_base_luma_%d" % band, value)
    d.add("vid_guest_luma_frame_step", oracle["luma_frame_step"])
    d.add("vid_guest_luma_parity_step", oracle["luma_parity_step"])
    d.add("vid_guest_cb_start", oracle["cb_start"])
    d.add("vid_guest_cb_step", oracle["cb_frame_step"])
    d.add("vid_guest_cr_start", oracle["cr_start"])
    d.add("vid_guest_cr_step", -oracle["cr_frame_step"])
    d.add("vid_guest_rows_per_band", oracle["rows_per_band"])
    d.add("vid_guest_frames", oracle["frames"])
    d.add("vid_guest_fields", oracle["fields"])
    d.add("vid_guest_fnv_basis", FNV_BASIS)
    d.add("vid_guest_fnv_prime", FNV_PRIME)
    for serial, digest in enumerate(guest["digests"], 1):
        d.add("vid_guest_fnv_s%d" % serial, digest)
    d.add("vid_guest_fnv_total", guest["total_digest"])
    d.add("vid_guest_total_bytes", guest["total_bytes"])
    for index, word in enumerate(oracle["mailbox_words"]):
        d.add("vid_guest_mailbox_%d" % index, word)
    d.add("vid_guest_mailbox_address", oracle["mailbox_address"])
    d.add("vid_guest_retired_bound", oracle["retired_bound"])
    d.add("vid_guest_idle", guest_idle(oracle))
    d.vec(7)

    # The failing controls. A wrong result: the first field's required size against one more byte. A wrong
    # buffer: the third field (frame 2) against the first field's expectation (frame 1), first mismatch at
    # offset 0. A wrong byte: the first byte of band 1 (row 60) of the first field with its expectation
    # raised by one.
    fields = guest["fields"]
    d.add("vid_guest_ctl_result_planted", g["required_bytes"] + 1)
    first = next(i for i in range(len(fields[0])) if fields[2][i] != fields[0][i])
    d.add("vid_guest_ctl_buffer_serial", 3)
    d.add("vid_guest_ctl_buffer_offset", first)
    d.add("vid_guest_ctl_buffer_observed", fields[2][first])
    d.add("vid_guest_ctl_buffer_expected", fields[0][first])
    offset = oracle["rows_per_band"] * oracle["stride_bytes"]
    d.add("vid_guest_ctl_byte_serial", 1)
    d.add("vid_guest_ctl_byte_offset", offset)
    d.add("vid_guest_ctl_byte_observed", fields[0][offset])
    d.add("vid_guest_ctl_byte_planted", fields[0][offset] + 1)
    d.vec(3)


_CACHE = []


def all_tags():
    if not _CACHE:
        d = Derived()
        derive_constants(d)
        derive_scenes(d)
        derive_timing(d)
        derive_guest(d)
        _CACHE.append((d.tags, d.vectors))
    return _CACHE[0]


# --- known answers: independently stated facts the derivation must reproduce -----------------------

def known_answers():
    answers = []
    g = geometry(standard_regs(), 0)
    answers.append(("the standard layout is 640 x 240 with a 1280-byte row and 307200 bytes",
                    (g["width"], g["height"], g["stride_bytes"], g["required_bytes"]) == (640, 240, 1280, 307_200)))
    answers.append(("the standard layout steps 2560 bytes and spans 613120", (g["step"], g["extent"]) == (2560, 613_120)))
    big = geometry(standard_regs(wpl=45, std=45, acv=576), 0)
    answers.append(("720 x 576 is 829440 bytes", not big["blank"] and big["required_bytes"] == 829_440))
    hi, lo = base_halves(0xFFFFFF, poff=1)
    wide = compose(vtr={"equ": 6, "acv": 4}, dcr={"enb": 1}, stride={"std": 2, "wpl": 2}, tfbl_hi=hi, tfbl_lo=lo)
    edge = geometry(wide, 0)
    answers.append(("0xFFFFFF with the flag is 0x1FFFFFE0 and blank with geometry",
                    edge["base"] == 0x1FFFFFE0 and edge["blank"] and edge["tier"] == 3 and edge["width"] == 32))
    start = 0x01800000 - 614_400
    answers.append(("614400 bytes before the RAM end is 0x0176A000", start == 0x0176A000))
    res = []
    for offset in (1280, 1312):
        top_hi, top_lo = base_halves(start >> 5, poff=1)
        bottom_hi, bottom_lo = base_halves((start + offset) >> 5)
        regs = compose(vtr={"equ": 6, "acv": 240}, dcr={"enb": 1}, stride={"std": 0x50, "wpl": 40},
                       tfbl_hi=top_hi, tfbl_lo=top_lo, bfbl_hi=bottom_hi, bfbl_lo=bottom_lo)
        res.append(geometry(regs, 1))
    answers.append(("bottom = top + 1280 ends exactly at the RAM end and is valid",
                    not res[0]["blank"] and res[0]["base"] + res[0]["extent"] == RAM_BYTES))
    answers.append(("bottom = top + 1312 ends 32 bytes past the RAM end and is blank with geometry",
                    res[1]["blank"] and res[1]["tier"] == 3 and res[1]["base"] + res[1]["extent"] == RAM_BYTES + 32
                    and res[1]["required_bytes"] == 307_200))
    answers.append(("a field is 525 half-lines of 15444 ticks = 8108100 ticks = 2702700 retired",
                    tr.FIELD == 525 * 15_444 == 8_108_100 and tr.FIELD_RETIRED == 2_702_700 and tr.K == 3))
    answers.append(("serial 3 latches after 8108100 retired instructions at tick 24324300 with parity 0",
                    latch_at(3) == (8_108_100, 24_324_300, 0)))
    answers.append(("sth 5,28(4) is 0xB0A4001C", tr.isa.sth(5, 0x1C, 4) == 0xB0A4001C))
    answers.append(("the nominal field is 3 x 6 + 24 + 2 x 240 + 3 = 525 half-lines and the even field 18 + 25 + 480 + 2",
                    field_half_lines(240, 0) == 525 and field_half_lines(240, 1) == 525))
    answers.append(("100 active lines make a field of 245 half-lines, 3783780 ticks, 1261260 retired",
                    field_half_lines(100, 1) == 245 and 245 * 15_444 == 3_783_780 and 3_783_780 // 3 == 1_261_260))
    answers.append(("a one-half-line field is 15444 ticks = 5148 retired", tr.HALF_LINE == 15_444 and 15_444 // 3 == 5_148))

    answers.append(("FNV-1a-64 of the empty input is the offset basis 0xcbf29ce484222325",
                    fnv1a64(b"") == 0xCBF29CE484222325))
    answers.append(("FNV-1a-64 of 'a' is 0xaf63dc4c8601ec8c", fnv1a64(b"a") == 0xAF63DC4C8601EC8C))
    answers.append(("FNV-1a-64 of 'foobar' is 0x85944171f73967e8", fnv1a64(b"foobar") == 0x85944171F73967E8))
    guest = guest_fields()
    answers.append(("the oracle gives eight fields of 307200 bytes, 2457600 bytes in total",
                    len(guest["fields"]) == 8 and all(len(f) == 307_200 for f in guest["fields"])
                    and guest["total_bytes"] == 2_457_600))
    answers.append(("serial 3 is frame 2, parity 0; serial 8 is frame 4, parity 1",
                    serial_frame_parity(3) == (2, 0) and serial_frame_parity(8) == (4, 1)))
    answers.append(("serial 3 starts with Y 18, Cb 112, Y 18, Cr 144 and serial 1 starts with Y 16, Cb 96, Cr 160",
                    guest["fields"][2][:4] == bytes([18, 112, 18, 144]) and guest["fields"][0][:4] == bytes([16, 96, 16, 160])))
    answers.append(("byte 76800 of serial 1 is the first byte of row 60, band 1 (Y 80); the byte before it ends row 59 (Cr 160)",
                    guest["fields"][0][76_800] == 80 and guest["fields"][0][76_799] == 160
                    and guest["fields"][0][76_796] == 16))

    # The page-offset vectors P1-P6 as raw register halves written by hand (not composed from fields).
    def raw(top_hi, top_lo, bottom_hi, bottom_lo):
        regs = dict(tr.REG_RESET)
        regs.update({0x00: 0x0046, 0x02: 0x0001, 0x48: 0x0202, 0x1C: top_hi, 0x1E: top_lo, 0x24: bottom_hi,
                     0x26: bottom_lo})
        return regs

    p1 = raw(0x1008, 0x0000, 0x0008, 0x0040)           # top flag, bottom pre-shifted without the flag
    p2 = raw(0x0010, 0x0000, 0x1010, 0x0800)           # bottom flag set but the top flag clear
    p3 = raw(0x1008, 0x0000, 0x1008, 0x0040)           # both flags
    p5 = raw(0x0010, 0x0120, 0x0010, 0x0920)           # unshifted bases with bits 8 and 5 set
    p6 = raw(0x0110, 0x0000, 0x0010, 0x0800)           # x offset 1 in the top register only
    p6b = raw(0x0010, 0x0000, 0x0110, 0x0800)          # x offset 1 in the bottom register only
    answers.append(("P1 the top flag governs both parities: 0x01000000 and 0x01000800",
                    (geometry(p1, 0)["base"], geometry(p1, 1)["base"]) == (0x01000000, 0x01000800)
                    and not geometry(p1, 0)["blank"] and not geometry(p1, 1)["blank"]))
    answers.append(("P2 a bottom flag is ignored: the bottom reads 0x00100800 unshifted",
                    geometry(p2, 1)["base"] == 0x00100800 and not geometry(p2, 1)["blank"]))
    answers.append(("P3 both flags: 0x01000000 and 0x01000800", (geometry(p3, 0)["base"], geometry(p3, 1)["base"])
                    == (0x01000000, 0x01000800)))
    answers.append(("P5 bits 8 and 5 of an unshifted base are kept exactly",
                    (geometry(p5, 0)["base"], geometry(p5, 1)["base"]) == (0x00100120, 0x00100920)))
    answers.append(("P6 a top x offset blanks both parities with zero geometry, a bottom x offset blanks neither",
                    all(geometry(p6, q)["tier"] == 1 and geometry(p6, q)["width"] == 0 for q in (0, 1))
                    and not geometry(p6b, 0)["blank"] and not geometry(p6b, 1)["blank"]))
    return answers


# --- comparison with the C test -----------------------------------------------------------------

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


ROW = re.compile(r'\{\s*"(?P<name>[a-z0-9_]+)"\s*,\s*\{(?P<regs>[^{}]*)\}')


def c_rows(text):
    """The scene rows of the C tables: name -> the eight register halves a guest stores, in REG_ORDER."""
    rows = {}
    for match in ROW.finditer(text):
        rows.setdefault(match.group("name"), []).append(
            [int(word, 0) for word in match.group("regs").split(",") if word.strip()])
    return rows


def row_problems(text):
    """Every C scene row must program exactly the register halves composed from its stated intent."""
    all_tags()
    found = c_rows(text)
    problems = []
    for name in sorted(SCENE_REGS):
        if name not in found:
            problems.append("VID_REF_ROW_MISSING " + name)
        elif len(found[name]) != 1 or found[name][0] != SCENE_REGS[name]:
            problems.append("VID_REF_ROW_MISMATCH %s expected=%r found=%r" % (name, SCENE_REGS[name], found[name]))
    for name in sorted(set(found) - set(SCENE_REGS)):
        problems.append("VID_REF_ROW_UNKNOWN " + name)
    return problems


def check_text(text):
    """Return (problems, vector_count, tag_count). problems are VID_REF_* lines."""
    expected, vectors = all_tags()
    found = c_tags(text)
    problems = row_problems(text)
    for key in sorted(expected):
        if key not in found:
            problems.append("VID_REF_MISSING " + key)
        elif len(found[key]) != 1 or found[key][0] != expected[key]:
            problems.append("VID_REF_MISMATCH %s expected=%r found=%r" % (key, expected[key], found[key]))
    for key in sorted(set(found) - set(expected)):
        problems.append("VID_REF_UNKNOWN " + key)
    return problems, vectors, len(expected)


def check_file(path):
    problems, vectors, count = check_text(Path(path).read_text())
    for line in problems:
        print(line)
    if problems:
        return 1
    print("VID_REF_PASS vectors=%d tags=%d" % (vectors, count))
    return 0


def self_test(path):
    text = Path(path).read_text()
    problems, _, _ = check_text(text)
    if problems:
        print("VID_REF_SELFTEST_FAIL baseline does not pass: " + problems[0])
        return 1
    answers = known_answers()
    for reason, passed in answers:
        if not passed:
            print("VID_REF_SELFTEST_FAIL known answer: " + reason)
            return 1
    first = TAG.search(text)
    numeric = next(m for m in TAG.finditer(text) if not m.group("lit").startswith("GC_"))
    literal = numeric.group("lit")
    digits = re.search(r"[0-9A-Fa-f]+(?=[uUlL]*\)?$)", literal)
    flipped = literal[:digits.start()] + ("%x" % (int(digits.group(0), 16) ^ 1)).zfill(len(digits.group(0))) \
        + literal[digits.end():]
    name = first.group("id")
    mutations = [
        ("VID_REF_MISMATCH " + numeric.group("id"),
         text[:numeric.start("lit")] + flipped + text[numeric.end("lit"):]),
        ("VID_REF_MISSING " + name, text.replace("ref:" + name, "ref:zz_missing", 1)),
        ("VID_REF_UNKNOWN zz_missing", text.replace("ref:" + name, "ref:zz_missing", 1)),
        ("VID_REF_MISMATCH " + name, text + "\nstatic const unsigned x = 0 " + first.group(0) + ";\n"),
    ]
    for guest_tag in ("vid_guest_fnv_total", "vid_guest_ctl_byte_planted", "vid_guest_base_luma_2"):
        match = next(m for m in TAG.finditer(text) if m.group("id") == guest_tag)
        lit = match.group("lit")
        digits = re.search(r"[0-9A-Fa-f]+(?=[uUlL]*\)?$)", lit)
        changed_lit = lit[:digits.start()] + ("%x" % (int(digits.group(0), 16) ^ 1)).zfill(len(digits.group(0))) + lit[digits.end():]
        mutations.append(("VID_REF_MISMATCH " + guest_tag,
                          text[:match.start("lit")] + changed_lit + text[match.end("lit"):]))
    row = ROW.search(text)
    half = re.search(r"0[xX][0-9A-Fa-f]+", row.group("regs"))
    changed = "0x%04X" % (int(half.group(0), 16) ^ 1)
    start = row.start("regs") + half.start()
    mutations.append(("VID_REF_ROW_MISMATCH " + row.group("name"),
                      text[:start] + changed + text[start + len(half.group(0)):]))
    cases = 0
    with tempfile.TemporaryDirectory(prefix="video-reference-selftest-") as directory:
        for expect, mutated in mutations:
            copy = Path(directory) / "video_api.c"
            copy.write_text(mutated)
            found, _, _ = check_text(copy.read_text())
            if not any(line.startswith(expect) for line in found):
                print("VID_REF_SELFTEST_FAIL mutation not caught: " + expect)
                return 1
            cases += 1
    print("VID_REF_SELFTEST_PASS cases=%d known_answers=%d" % (cases, len(answers)))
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
        print("VID_REF_ERROR: %s: %s" % (type(exc).__name__, str(exc).replace("\n", " ")))
        return 1


if __name__ == "__main__":
    sys.exit(main())
