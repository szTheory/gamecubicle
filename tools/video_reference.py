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
    d.vec(1)


_CACHE = []


def all_tags():
    if not _CACHE:
        d = Derived()
        derive_constants(d)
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


def check_text(text):
    """Return (problems, vector_count, tag_count). problems are VID_REF_* lines."""
    expected, vectors = all_tags()
    found = c_tags(text)
    problems = []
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
