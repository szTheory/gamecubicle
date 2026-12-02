#!/usr/bin/env python3
"""Independent derivation behind every tagged literal of the homebrew-si-1 SI test files.

This script derives the expected values of the SI register file and the standard-pad transfers from
facts that exist outside the emulator: the documented SI register layouts, the wire protocol of the
standard pad and the project's stated freeze rules (docs/homebrew-si-profile.md), written here as
literal tables T1-T8. It shares no code with src/, never reads build output and never runs the
emulator. Independence is process-level, not source-level: the community document, the homebrew
library and the emulator sources it draws on share one lineage, so agreement between this script and
the C code shows rule-following, not hardware accuracy. Every project-defined rule is spec-derived,
hardware-unverified. The only module it imports from the repository is tools/forms_reference.py,
read-only, for the PowerPC field encoders.

Source letters: A community register document, B homebrew library code, C joybus header library,
D emulator sources (facts only, corroboration).
Each table row carries two or more source letters, or an explicit single-source or project-defined tier.
The sources share one lineage, so a letter count is documentation consistency, not hardware evidence.

A tag is a C literal followed by a comment `ref:<id>`. For every id derived here the C file must carry
exactly one tag whose literal equals the derived value, and no tag this script does not define may
appear. A vector row is `{ "name", { word, ... } }`: the straight-line guest words the CPU executes.

    python3 -I tools/si_reference.py --check tests/si_api.c [--as si_api.c]
    python3 -I tools/si_reference.py --self-test
    python3 -I tools/si_reference.py --check-doc docs/homebrew-si-profile.md
    python3 -I tools/si_reference.py --tags --file si_transfer_api.c
    python3 -I tools/si_reference.py --rows --file si_api.c
    python3 -I tools/si_reference.py --tags --file pad_api.c
    python3 -I tools/si_reference.py --tags --file si_guest_api.c
    python3 -I tools/si_reference.py --tape-digest
"""
import argparse
import ast
import json
import re
import sys
import tempfile
from pathlib import Path

# The -I flag drops the script directory from sys.path: add exactly this directory, once, and do not
# leave bytecode behind in a tracked tree.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import forms_reference as isa  # noqa: E402  (tracked repo file, imported read-only)

GROUPS = ("si_api.c", "si_transfer_api.c", "pad_api.c", "si_guest_api.c")
ALLOWED_IMPORTS = frozenset({"argparse", "ast", "hashlib", "json", "pathlib", "re", "sys", "tempfile",
                             "struct", "fractions", "forms_reference"})
M32 = 0xFFFFFFFF
M64 = (1 << 64) - 1
FNV_BASIS = 0xCBF29CE484222325                      # FNV-1a 64-bit, the standard offset basis
FNV_PRIME = 0x100000001B3                           # and the standard prime
TRACE_BASE = 0x80002000                             # guest RAM trace; project-defined test layout
POISON = 0xA5A5A5A5
SOURCE_LETTERS = "ABCD"
TIERS = ("two-source", "single-source", "project-defined")


def require(condition, message):
    if not condition:
        raise ValueError(message)


# --- the import gate -----------------------------------------------------------------------------

def check_imports(source_text):
    """Problems (a list of strings) for any import outside the allow-list; relative imports fail."""
    problems = []
    for node in ast.walk(ast.parse(source_text)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS:
                    problems.append("import not allowed: " + alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level or not node.module:
                problems.append("relative import not allowed")
            elif node.module.split(".")[0] not in ALLOWED_IMPORTS:
                problems.append("import not allowed: " + node.module)
    return problems


# --- tables T1-T8 ------------------------------------------------------------------------------
# Facts only, in project words and the project's own table layout. A row names its sources by letter
# and its tier. Anything the sources do not fix is tier project-defined: spec-derived, hardware-unverified.

def R(rid, sources, tier, **fields):
    row = {"id": rid, "sources": list(sources), "tier": tier}
    row.update(fields)
    return row


T1 = [  # register file: positions, access, masks, resets and the project's freeze rules
    R("block", "ABD", "two-source", base=0xCC006400, span=0x100, width=32,
      note="one 256-byte block of 32-bit registers"),
    R("outbuf", "ABD", "two-source", off=0x00, stride=0x0C, count=4, access="RW", mask=0x00FFFFFF, reset=0,
      note="per channel: 23:16 command, 15:8 output byte 0, 7:0 output byte 1"),
    R("inbufh", "ABD", "two-source", off=0x04, stride=0x0C, count=4, access="RO", mask=0, reset=0,
      note="per channel high input word; layout in T3"),
    R("inbufl", "ABD", "two-source", off=0x08, stride=0x0C, count=4, access="RO", mask=0, reset=0,
      note="per channel low input word"),
    R("sipoll", "ABD", "two-source", off=0x30, stride=0, count=1, access="RW", mask=0x03FFFFFF, reset=0,
      note="poll fields X 25:16, Y 15:8, EN 7:4, VBCPY 3:0; no scheduling in this phase"),
    R("sicomcsr", "ABD", "two-source", off=0x34, stride=0, count=1, access="special", mask=0, reset=0,
      note="field rules in T2"),
    R("sisr", "ABD", "two-source", off=0x38, stride=0, count=1, access="special", mask=0, reset=0,
      note="per channel status; rules in T2"),
    R("siexilk", "AB", "two-source", off=0x3C, stride=0, count=1, access="RW", mask=0x80000000, reset=0,
      note="lock bit 31; stored, no behavior; the bit-0 position of one source is logged"),
    R("sibuf", "ABD", "two-source", off=0x80, stride=4, count=32, access="RW", mask=0xFFFFFFFF, reset=0,
      note="128 bytes as 32 words"),
    R("sibuf_byte_order", "ABD", "two-source", note="byte 0 of a response is the top byte of the word at the SIBUF base"),
    R("width_rule", "AB", "two-source", note="aligned 32-bit access only; one source also allows 16-bit and is logged"),
    R("reset_zero", "AD", "project-defined", note="every register, SIBUF, lock and status bit resets to 0; the SIPOLL reset conflict is logged"),
    R("outbuf_reserved_zero", "AD", "project-defined", note="bits 31:24 of OUTBUF are not stored and read 0"),
    R("inbuf_store_ignored", "AD", "project-defined", note="a store to an INBUF word is accepted and has no effect"),
    R("inbuf_read_lock", "A", "single-source", note="reading INBUFH locks the pair until INBUFL is read; the no-lock alternative is logged"),
    R("inbuf_read_rdst", "AD", "project-defined", note="a read of either INBUF word clears RDST of that channel"),
    R("holes_fault", "AB", "project-defined", note="0x40..0x7C and every offset past the block fault with no state change"),
    R("buffers", "ABD", "project-defined", note="manual transfers read command bytes from SIBUF byte 0 and write the response to SIBUF byte 0; INBUF words are written only by the poll path; OUTBUF is the poll command source"),
]

T2 = [  # SICOMCSR, SISR and SIPOLL fields and write rules
    R("comcsr_tcint", "ABD", "two-source", lsb=31, width=1, note="transfer complete; write 1 clears"),
    R("comcsr_tcintmsk", "ABD", "two-source", lsb=30, width=1, note="stored only, computes no line"),
    R("comcsr_comerr", "ABD", "two-source", lsb=29, width=1, note="communication error, read-only"),
    R("comcsr_rdstint", "AD", "two-source", lsb=28, width=1, note="read-only, the OR of the four RDST bits"),
    R("comcsr_rdstintmsk", "ABD", "two-source", lsb=27, width=1, note="stored only, computes no line"),
    R("comcsr_outlngth", "BD", "two-source", lsb=16, width=7, note="0 means 128"),
    R("comcsr_inlngth", "BD", "two-source", lsb=8, width=7, note="0 means 128"),
    R("comcsr_channel", "BD", "two-source", lsb=1, width=2, note="selects the port of a manual transfer"),
    R("comcsr_tstart", "BD", "two-source", lsb=0, width=1, note="start a transfer"),
    R("comcsr_other_bits", "A", "single-source", note="bits 26:24, 7 and 6 are listed with a question mark by one source; not stored"),
    R("comcsr_writable", "BD", "project-defined", mask=0x487F7F06, note="stored fields: TCINTMSK, RDSTINTMSK, OUTLNGTH, INLNGTH, CHANNEL"),
    R("comcsr_store_order", "BD", "project-defined", note="store order: clear TCINT if written 1, store the writable fields, then run the transfer when bit 0 is set"),
    R("comcsr_tstart_sync", "BD", "project-defined", note="a transfer completes at the store; TSTART never reads set; TCINT reads 1 afterwards"),
    R("comcsr_comerr_start", "BD", "project-defined", note="COMERR is cleared at the start of each TSTART"),
    R("sisr_unrun", "ABD", "two-source", bit=0), R("sisr_ovrun", "ABD", "two-source", bit=1),
    R("sisr_coll", "ABD", "two-source", bit=2), R("sisr_norep", "ABD", "two-source", bit=3),
    R("sisr_wrst", "ABD", "two-source", bit=4), R("sisr_rdst", "ABD", "two-source", bit=5),
    R("sisr_channel_shift", "ABD", "two-source", base=24, step=8, note="channel n field at shift 24 - 8n"),
    R("sisr_error_w1c", "AD", "two-source", note="the four error bits are write-1-clear"),
    R("sisr_ro_bits", "AD", "two-source", note="RDST and WRST ignore stores"),
    R("sisr_bit31", "AD", "project-defined", note="bit 31 is accepted, reads 0 and has no effect"),
    R("sisr_errlatch_clear", "A", "single-source", note="clearing NOREP of a channel also clears its ERRLATCH"),
    R("sisr_refusal_marker", "AB", "project-defined", note="an attached device that gets an unusable request sets UNRUN; NOREP stays the disconnected signature"),
    R("sipoll_x", "ABD", "two-source", lsb=16, width=10), R("sipoll_y", "ABD", "two-source", lsb=8, width=8),
    R("sipoll_en", "ABD", "two-source", lsb=4, width=4), R("sipoll_vbcpy", "AD", "two-source", lsb=0, width=4),
    R("sipoll_channel0", "BD", "two-source", note="channel 0 uses the top bit of EN and of VBCPY"),
]

T3 = [  # INBUFH and INBUFL, analog mode 3
    R("inbufh_errstat", "AD", "two-source", lsb=31, width=1),
    R("inbufh_errlatch", "AD", "two-source", lsb=30, width=1),
    R("inbufh_byte0", "AD", "two-source", lsb=24, width=6, note="wire byte 0 bits 5:0"),
    R("inbufh_byte1", "AD", "two-source", lsb=16, width=8),
    R("inbufh_byte2", "AD", "two-source", lsb=8, width=8),
    R("inbufh_byte3", "AD", "two-source", lsb=0, width=8),
    R("inbufl_bytes", "ABD", "two-source", note="wire bytes 4..7 from the top byte down"),
    R("mode3_byte0", "ABD", "two-source", note="0 0 N S Y X B A"),
    R("mode3_byte1", "ABD", "two-source", note="1 L R Z U D Rt Lt"),
    R("mode3_sticks", "ABD", "two-source", note="byte 2 stick X, byte 3 stick Y, byte 4 C-stick X, byte 5 C-stick Y"),
    R("mode3_triggers", "ABD", "two-source", note="byte 6 left trigger, byte 7 right trigger"),
    R("mode3_byte1_bit7", "BD", "two-source", note="always 1 in a response"),
    R("mode3_n_forced0", "CD", "project-defined", note="the need-origin bit N is always 0 in a response"),
]

T4 = [  # refused modes of command 0x40 and the refusal rules
    R("mode_0", "BD", "project-defined", modes=[0], note="packing documented, refused in this profile"),
    R("mode_1", "BD", "project-defined", modes=[1], note="packing documented (one source line anomalous), refused"),
    R("mode_2", "BD", "project-defined", modes=[2], note="packing documented, refused"),
    R("mode_4", "BD", "project-defined", modes=[4], note="packing documented, refused"),
    R("mode_5_7", "BD", "project-defined", modes=[5, 6, 7], note="documented as aliases of mode 0, refused"),
    R("mode_8_255", "", "project-defined", modes=list(range(8, 256)), note="no source fixes these, refused"),
    R("unknown_command", "", "project-defined", note="a command outside 0x00, 0xFF, 0x40 and 0x41 is refused"),
]

T5 = [  # command and length table
    R("cmd_id", "BCD", "two-source", cmd=0x00, tx=1, rx=3, supported=True, kind="id"),
    R("cmd_id_alias", "CD", "two-source", cmd=0xFF, tx=1, rx=3, supported=True, kind="id"),
    R("cmd_poll", "BCD", "two-source", cmd=0x40, tx=3, rx=8, supported=True, kind="poll"),
    R("cmd_origin", "BCD", "two-source", cmd=0x41, tx=1, rx=10, supported=True, kind="origin"),
    R("cmd_calibrate", "BCD", "project-defined", cmd=0x42, tx=3, rx=10, supported=False, kind="refused"),
    R("len_zero_128", "ABD", "two-source", note="a length field of 0 means 128"),
    R("len_out_short", "", "project-defined", note="an out length shorter than the command refuses it"),
    R("len_in_short", "", "project-defined", note="an in length shorter than the response truncates it"),
    R("len_zero_fill", "", "project-defined", note="bytes from the response length to the in length are zero"),
    R("len_out_long", "", "project-defined", note="an out length longer than needed is ignored"),
    R("poll_mode3_only", "", "project-defined", note="the poll path accepts only 0x40 with mode 3; every other word is a refusal"),
    R("poll_lock_skip", "A", "project-defined", note="a poll while the pair is locked is skipped: no write, no RDST, no queue, no replay slot"),
]

T6 = [  # ID and origin
    R("id_type", "ABCD", "two-source", bytes=[0x09, 0x00], note="standard pad type word 0x0900"),
    R("id_third_byte", "C", "project-defined", value=0x00, note="one source reports mode and error bits here; fixed at 0"),
    R("origin_layout", "BCD", "two-source", length=10, note="2 button bytes, 4 stick bytes, 2 trigger bytes, 2 analog bytes"),
    R("origin_neutral", "D", "project-defined", bytes=[0x00, 0x80, 0x80, 0x80, 0x80, 0x80, 0x00, 0x00, 0x00, 0x00],
      note="neutral origin by project rule: no buttons, bit 7 of byte 1 set, sticks centered, triggers 0"),
]

T7 = [  # motor encodings
    R("motor_position", "ABCD", "two-source", note="the motor value is the third byte of a poll command"),
    R("motor_0", "ABCD", "two-source", value=0, level=0, note="stop"),
    R("motor_1", "ABCD", "two-source", value=1, level=1, note="run"),
    R("motor_2", "ABCD", "two-source", value=2, level=2, note="stop-hard, distinct from stop"),
    R("motor_3", "", "project-defined", value=3, level=0, note="no source fixes value 3; treated as stop"),
    R("motor_decode", "BD", "project-defined", note="1 run, 2 stop-hard, every other value stop"),
]

T8 = [  # button wire map in the 16-bit word byte0 << 8 | byte1
    R("btn_a", "ABCD", "two-source", mask=0x0100), R("btn_b", "ABCD", "two-source", mask=0x0200),
    R("btn_x", "ABCD", "two-source", mask=0x0400), R("btn_y", "ABCD", "two-source", mask=0x0800),
    R("btn_start", "ABCD", "two-source", mask=0x1000), R("btn_left", "ABCD", "two-source", mask=0x0001),
    R("btn_right", "ABCD", "two-source", mask=0x0002), R("btn_down", "ABCD", "two-source", mask=0x0004),
    R("btn_up", "ABCD", "two-source", mask=0x0008), R("btn_z", "ABCD", "two-source", mask=0x0010),
    R("btn_r", "ABCD", "two-source", mask=0x0020), R("btn_l", "ABCD", "two-source", mask=0x0040),
    R("byte1_bit7_forced1", "BCD", "two-source", mask=0x0080),
    R("n_bit_forced0", "CD", "project-defined", mask=0x2000),
    R("host_button_mask", "ABCD", "project-defined", mask=0x1F7F, note="the private host store keeps exactly these bits"),
    R("stick_neutral", "ABD", "two-source", value=0x80, note="sticks are unsigned wire bytes centered at 0x80"),
]

T9 = [  # poll schedule, sampling and output rules, VI reset values and the host pad API layout (all project-defined)
    R("vi_reset", "", "project-defined", sample_ticks=36, k=3, hlw_min=342, hlw_max=511, hlw_nominal=429,
      field_nominal=525, field_max=2047,
      regs={"vtr": [0x00, 0x0F06], "htr0_lo": [0x06, 0x01AD], "vto_hi": [0x0C, 3], "vto_lo": [0x0E, 24],
            "vte_hi": [0x10, 2], "vte_lo": [0x12, 25]},
      note="VI timing registers at reset; the half-line width and field length are latched at each field start"),
    R("poll_start_offset", "D", "single-source", halflines=15,
      note="first poll 15 half-lines of the latched width after field start; one code source, the layout source gives only a minimum"),
    R("poll_x_cadence", "AD", "project-defined", halflines_per_x=2,
      note="the cadence is two half-lines per X unit; the layout source says lines, the code source says half-lines"),
    R("poll_x_floor", "A", "single-source", value=7, note="X below 7 clamps to 7; X = 0 never means a zero interval"),
    R("poll_field_start_latch", "", "project-defined",
      note="SIPOLL is latched at field start from stores by instructions starting before the start tick; reset value 0, so field 0 never polls"),
    R("poll_en_ports", "", "project-defined",
      note="a port is polled only when its latched EN bit is set; channel 0 is the top bit of the nibble; all enabled ports poll at one instant in port order"),
    R("poll_short_field", "", "project-defined",
      note="a poll happens only while its half-line offset is at most the field length minus 1; a field of 15 or fewer half-lines polls nothing"),
    R("poll_lock_retry", "A", "project-defined", note="a poll during the INBUF lock is skipped and the next instant retries"),
    R("sample_rule", "", "project-defined",
      note="a host set made after a call that ended at tick T is seen by polls at ticks strictly after T; an instruction starting at tick T observes polls and sets at ticks up to T"),
    R("motor_record", "", "project-defined",
      note="level 0 stop, 1 run, 2 stop-hard, every other byte stop; generation +1 and change tick only on a level change by a poll or a TSTART of command 0x40; a NONE set at a running motor sets stop"),
    R("pad_api_layout", "", "project-defined", ports=4, port_size=24, output_size=24, stick_bias=128,
      port_offsets={"struct_size": 0, "flags": 4, "device": 8, "buttons": 12, "stick_x": 16, "stick_y": 17,
                    "c_x": 18, "c_y": 19, "trigger_l": 20, "trigger_r": 21, "reserved": 22},
      output_offsets={"struct_size": 0, "motor": 4, "generation": 8, "reserved": 12, "change_tick": 16},
      devices={"none": 0, "standard": 1}, motors={"stop": 0, "run": 1, "brake": 2},
      note="public layout of the host pad structs; wire stick byte = value + 128"),
]

TABLES = {"T1": T1, "T2": T2, "T3": T3, "T4": T4, "T5": T5, "T6": T6, "T7": T7, "T8": T8, "T9": T9}


def check_rows(tables):
    """CONTEXT Amendment 4: two or more distinct source letters with tier two-source, or an explicit
    single-source or project-defined tier. Raises on the first violation, then checks table coherence."""
    for name in sorted(tables):
        for row in tables[name]:
            where = "%s/%s" % (name, row.get("id"))
            require(row.get("tier") in TIERS, where + ": unknown tier")
            letters = list(row.get("sources", []))
            require(all(letter in SOURCE_LETTERS for letter in letters), where + ": source letter outside A-D")
            if row["tier"] == "two-source":
                require(len(set(letters)) >= 2, where + ": two-source needs two or more distinct letters")
            elif row["tier"] == "single-source":
                require(len(set(letters)) == 1, where + ": single-source needs exactly one letter")
    modes = sorted(m for row in tables["T4"] if "modes" in row for m in row["modes"])
    require(modes == [m for m in range(256) if m != 3], "T4 must refuse exactly every mode byte except 3")
    buttons = 0
    for row in tables["T8"]:
        if row["id"].startswith("btn_"):
            require(buttons & row["mask"] == 0, "button masks overlap")
            buttons |= row["mask"]
    host = next(r for r in tables["T8"] if r["id"] == "host_button_mask")["mask"]
    require(host == buttons, "the host button mask must equal the union of the button map")


# --- conflicts ---------------------------------------------------------------------------------

CONFLICTS = [
    {"id": "rdst_polarity", "positions": {"A": "prose reads inverted: a set bit means no new data", "B": "set means new data, cleared by the read", "D": "set means new data, cleared by the read"},
     "choice": "set means new data and an INBUF read clears it", "label": "spec-derived, hardware-unverified"},
    {"id": "inbuf_lock", "positions": {"A": "reading the high word locks both words until the low word is read", "B": "reads high then low with interrupts off, needs no lock", "D": "no lock; either word read clears RDST"},
     "choice": "lock on a high read, released by a low read; a poll during the lock is skipped", "label": "spec-derived, hardware-unverified"},
    {"id": "siexilk_bit", "positions": {"A": "lock is bit 31", "B": "init clears bit 31", "D": "uses bit 0"},
     "choice": "bit 31 stored, no behavior", "label": "spec-derived, hardware-unverified"},
    {"id": "stick_range", "positions": {"A": "sticks about 32..128..224, triggers about 32..224", "B": "host clamp regions of its own", "D": "center 0x80, radius 0x7F"},
     "choice": "wire bytes carried unchanged, 0x80 neutral; range and clamps are host policy", "label": "spec-derived, hardware-unverified"},
    {"id": "poll_y_unit", "positions": {"A": "Y polls per frame", "B": "writes 2 for the standard rate", "D": "ignores Y; comment fits per field"},
     "choice": "Y stored only in this phase", "label": "spec-derived, hardware-unverified"},
    {"id": "sicomcsr_channel_bits", "positions": {"A": "channel field unclear", "B": "bits 2:1", "D": "bits 2:1"},
     "choice": "bits 2:1 select the port", "label": "spec-derived, hardware-unverified"},
    {"id": "sipoll_reset", "positions": {"B": "init writes X 246, Y 2", "D": "resets X to 492"},
     "choice": "every register resets to 0", "label": "spec-derived, hardware-unverified"},
    {"id": "motor_value_3", "positions": {"B": "masks the value with 3", "D": "only the value 1 runs the motor"},
     "choice": "1 run, 2 stop-hard, every other value including 3 stops", "label": "spec-derived, hardware-unverified"},
    {"id": "mode1_cy_anomaly", "positions": {"B": "one mode-1 line takes the C-stick Y from a position inconsistent with the nibble layout", "C": "nibble layout", "D": "nibble layout"},
     "choice": "mode 1 is refused in this profile, so no packing is adopted", "label": "spec-derived, hardware-unverified"},
    {"id": "id_third_byte", "positions": {"C": "carries last analog mode, motor state and error bits", "D": "returns 0"},
     "choice": "third byte fixed at 0x00", "label": "spec-derived, hardware-unverified"},
    {"id": "poll_first_offset", "positions": {"A": "states only a minimum of 7 lines before the first poll", "D": "code constant of 15 half-lines after the field boundary"},
     "choice": "first poll 15 half-lines of the latched width after the field start", "label": "spec-derived, hardware-unverified"},
    {"id": "poll_x_unit", "positions": {"A": "X counts lines", "D": "step of 2 x X half-lines"},
     "choice": "step 2 x X half-lines, with X below 7 treated as 7", "label": "spec-derived, hardware-unverified"},
    {"id": "poll_en_gate", "positions": {"D": "the poll path does not consult EN and reads every channel", "A": "EN enables each channel"},
     "choice": "a poll serves only the ports whose latched EN bit is set", "label": "spec-derived, hardware-unverified"},
    {"id": "motor_delivery_event", "positions": {"D": "output data reaches the devices through the SISR write that sets WR", "A": "OUTBUF then SISR write", "B": "OUTBUF then SISR write"},
     "choice": "OUTBUF is read at the poll or at TSTART; the SISR write bit stays a no-op", "label": "spec-derived, hardware-unverified"},
    {"id": "poll_latch_point", "positions": {"D": "half-line width and field length are read at the field boundary"},
     "choice": "half-line width, field length and SIPOLL are latched at the field start", "label": "spec-derived, hardware-unverified"},
]
REQUIRED_CONFLICTS = ("rdst_polarity", "inbuf_lock", "siexilk_bit", "stick_range", "poll_y_unit", "sicomcsr_channel_bits")


def conflict_problems(conflicts):
    ids = [c.get("id") for c in conflicts]
    problems = ["conflict missing: " + name for name in REQUIRED_CONFLICTS if name not in ids]
    problems += ["conflict without positions or choice: %s" % c.get("id") for c in conflicts
                 if not c.get("positions") or not c.get("choice") or not c.get("label")]
    if len(set(ids)) != len(ids):
        problems.append("duplicate conflict id")
    return problems


DOC_PHRASES = ("spec-derived, hardware-unverified", "rule-following, not hardware accuracy", "no SI interrupt delivery",
               "no libogc or retail compatibility claim")


def doc_problems(text, conflicts=None):
    """Every conflict id (as a whole word) and every SI phrase must appear in the profile document."""
    problems = []
    for conflict in (conflicts if conflicts is not None else CONFLICTS):
        if not re.search(r"\b%s\b" % re.escape(conflict["id"]), text):
            problems.append("SI_REF_DOC_MISSING conflict " + conflict["id"])
    for phrase in DOC_PHRASES:
        if phrase not in text:
            problems.append("SI_REF_DOC_MISSING phrase " + phrase)
    return problems


def check_doc(path):
    problems = doc_problems(Path(path).read_text())
    for line in problems:
        print(line)
    if problems:
        return 1
    print("SI_REF_DOC_PASS conflicts=%d" % len(CONFLICTS))
    return 0


# --- parameters read from the tables -------------------------------------------------------------

def find(rows, rid):
    for row in rows:
        if row["id"] == rid:
            return row
    raise ValueError("no table row " + rid)


def params(tables):
    t1, t2, t5, t6, t7, t8 = (tables[k] for k in ("T1", "T2", "T5", "T6", "T7", "T8"))
    p = {"base": find(t1, "block")["base"], "span": find(t1, "block")["span"]}
    for name in ("outbuf", "inbufh", "inbufl", "sipoll", "sicomcsr", "sisr", "siexilk", "sibuf"):
        row = find(t1, name)
        p[name] = (row["off"], row["stride"], row["count"])
        p[name + "_mask"] = row["mask"]
    p["comcsr_mask"] = find(t2, "comcsr_writable")["mask"]
    p["comcsr_lsb"] = {n: find(t2, "comcsr_" + n)["lsb"] for n in
                       ("tcint", "tcintmsk", "comerr", "rdstint", "rdstintmsk", "outlngth", "inlngth", "channel", "tstart")}
    p["sisr_bit"] = {n: find(t2, "sisr_" + n)["bit"] for n in ("unrun", "ovrun", "coll", "norep", "wrst", "rdst")}
    p["sisr_base"] = find(t2, "sisr_channel_shift")["base"]
    p["sisr_step"] = find(t2, "sisr_channel_shift")["step"]
    p["commands"] = {r["cmd"]: r for r in t5 if "cmd" in r}
    p["id_bytes"] = list(find(t6, "id_type")["bytes"]) + [find(t6, "id_third_byte")["value"]]
    p["origin"] = list(find(t6, "origin_neutral")["bytes"])
    p["motor"] = {r["value"]: r["level"] for r in t7 if "value" in r}
    p["btn_mask"] = find(t8, "host_button_mask")["mask"]
    p["byte1_force"] = find(t8, "byte1_bit7_forced1")["mask"] & 0xFF
    p["stick_neutral"] = find(t8, "stick_neutral")["value"]
    p["modes_refused"] = {m for r in tables["T4"] if "modes" in r for m in r["modes"]}
    return p


# --- the register-level model, written from the tables ----------------------------------------------

OUTCOME = {"ok": 0, "skipped": 1, "norep": 2, "refused": 3}


class Model:
    """Executes access lists with the frozen rules. Written from T1-T8, not from any C."""

    def __init__(self, tables):
        self.P = params(tables)
        self.pad = [None] * 4                                  # the host store survives reset
        self.slots = {}
        P = self.P
        for ch in range(4):
            for name in ("outbuf", "inbufh", "inbufl"):
                off, stride, _ = P[name]
                self.slots[off + stride * ch] = (name, ch)
        for name in ("sipoll", "sicomcsr", "sisr", "siexilk"):
            self.slots[P[name][0]] = (name, 0)
        off, stride, count = P["sibuf"]
        for word in range(count):
            self.slots[off + stride * word] = ("sibuf", word)
        self.reset()

    def reset(self):
        self.outbuf = [0] * 4
        self.inh = [0] * 4
        self.inl = [0] * 4
        self.sipoll = 0
        self.tcint = self.tcintmsk = self.comerr = self.rdstmsk = 0
        self.out_enc = self.in_enc = self.chan = 0
        self.sisr = [{n: 0 for n in self.P["sisr_bit"]} for _ in range(4)]
        self.errstat = [0] * 4
        self.errlatch = [0] * 4
        self.lock = [0] * 4
        self.siexilk = 0
        self.sibuf = bytearray(128)
        self.motor = [0] * 4
        self.generation = [0] * 4
        self.change_tick = [0] * 4
        self.now = 0                                           # guest tick of the operation in progress
        self.events = {"norep": 0, "unrun": 0, "locks": 0, "rdst": 0, "tstart": 0}

    # host side
    def host(self, op):
        if op[0] == "pad":
            self.pad[op[1]] = dict(op[2], buttons=op[2]["buttons"] & self.P["btn_mask"])
        elif op[0] == "clear":
            self.pad[op[1]] = None
        elif op[0] == "poll":
            return self.poll(op[1])
        else:
            raise ValueError("unknown host op")

    # guest side
    def access(self, op, off, value=0):
        """(ok, value). Only aligned 32-bit accesses inside the block reach a register."""
        if op not in ("r32", "w32") or off % 4 or not 0 <= off < self.P["span"] or off not in self.slots:
            return (False, 0)
        kind, idx = self.slots[off]
        if op == "r32":
            return (True, self.read(kind, idx))
        self.write(kind, idx, value & M32)
        return (True, 0)

    def read(self, kind, idx):
        P = self.P
        if kind == "outbuf":
            return self.outbuf[idx]
        if kind == "inbufh":
            self.lock[idx] = 1
            self.sisr[idx]["rdst"] = 0
            return (self.errstat[idx] << 31) | (self.errlatch[idx] << 30) | self.inh[idx]
        if kind == "inbufl":
            self.lock[idx] = 0
            self.sisr[idx]["rdst"] = 0
            return self.inl[idx]
        if kind == "sipoll":
            return self.sipoll
        if kind == "sicomcsr":
            b = P["comcsr_lsb"]
            rdstint = int(any(s["rdst"] for s in self.sisr))
            return ((self.tcint << b["tcint"]) | (self.tcintmsk << b["tcintmsk"]) | (self.comerr << b["comerr"])
                    | (rdstint << b["rdstint"]) | (self.rdstmsk << b["rdstintmsk"]) | (self.out_enc << b["outlngth"])
                    | (self.in_enc << b["inlngth"]) | (self.chan << b["channel"]))
        if kind == "sisr":
            word = 0
            for ch in range(4):
                shift = P["sisr_base"] - P["sisr_step"] * ch
                for name, bit in P["sisr_bit"].items():
                    word |= self.sisr[ch][name] << (shift + bit)
            return word
        if kind == "siexilk":
            return self.siexilk
        return int.from_bytes(self.sibuf[4 * idx:4 * idx + 4], "big")

    def write(self, kind, idx, v):
        P = self.P
        if kind == "outbuf":
            self.outbuf[idx] = v & P["outbuf_mask"]
        elif kind == "sipoll":
            self.sipoll = v & P["sipoll_mask"]
        elif kind == "siexilk":
            self.siexilk = v & P["siexilk_mask"]
        elif kind == "sibuf":
            self.sibuf[4 * idx:4 * idx + 4] = v.to_bytes(4, "big")
        elif kind == "sisr":
            for ch in range(4):
                shift = P["sisr_base"] - P["sisr_step"] * ch
                field = (v >> shift) & 0x3F
                for name in ("unrun", "ovrun", "coll", "norep"):
                    if field >> P["sisr_bit"][name] & 1:
                        self.sisr[ch][name] = 0
                        if name == "norep":
                            self.errlatch[ch] = 0
        elif kind == "sicomcsr":
            b = P["comcsr_lsb"]
            if (v >> b["tcint"]) & 1:
                self.tcint = 0
            self.tcintmsk = (v >> b["tcintmsk"]) & 1
            self.rdstmsk = (v >> b["rdstintmsk"]) & 1
            self.out_enc = (v >> b["outlngth"]) & 0x7F
            self.in_enc = (v >> b["inlngth"]) & 0x7F
            self.chan = (v >> b["channel"]) & 3
            if (v >> b["tstart"]) & 1:
                self.transfer()
        # inbufh and inbufl: the store is accepted and ignored

    def mode3(self, pad):
        P = self.P
        buttons = pad["buttons"]
        return [(buttons >> 8) & 0x1F, (buttons & 0x7F) | P["byte1_force"], pad["sx"], pad["sy"],
                pad["cx"], pad["cy"], pad["tl"], pad["tr"]]

    def decode_motor(self, value):
        return self.P["motor"].get(value, 0)

    def deliver_motor(self, ch, byte):
        """Motor record: generation and change tick move only when the level changes."""
        level = self.decode_motor(byte)
        if self.motor[ch] != level:
            self.motor[ch] = level
            self.generation[ch] += 1
            self.change_tick[ch] = self.now

    def transfer(self):
        """A manual transfer, run synchronously at the SICOMCSR store."""
        self.events["tstart"] += 1
        self.comerr = 0
        ch = self.chan
        out_len = ((self.out_enc - 1) & 0x7F) + 1
        in_len = ((self.in_enc - 1) & 0x7F) + 1
        if self.pad[ch] is None:
            self.sisr[ch]["norep"] = 1
            self.errstat[ch] = 1
            self.errlatch[ch] = 1
            self.comerr = 1
            self.tcint = 1
            self.events["norep"] += 1
            return "norep"
        cmd, mode, motor = self.sibuf[0], self.sibuf[1], self.sibuf[2]
        spec = self.P["commands"].get(cmd)
        refused = (spec is None or not spec["supported"] or out_len < spec["tx"]
                   or (spec["kind"] == "poll" and mode in self.P["modes_refused"]))
        if refused:
            self.sisr[ch]["unrun"] = 1
            self.comerr = 1
            self.tcint = 1
            self.events["unrun"] += 1
            return "refused"
        if spec["kind"] == "id":
            response = self.P["id_bytes"]
        elif spec["kind"] == "origin":
            response = self.P["origin"]
        else:
            response = self.mode3(self.pad[ch])
            self.deliver_motor(ch, motor)
        for i in range(in_len):
            self.sibuf[i] = response[i] if i < len(response) else 0
        self.errstat[ch] = 0
        self.tcint = 1
        return "ok"

    def poll(self, ch):
        """One poll of a port, sourced from OUTBUF. A poll during the INBUF lock is skipped."""
        if self.lock[ch]:
            self.events["locks"] += 1
            return "skipped"
        if self.pad[ch] is None:
            self.sisr[ch]["norep"] = 1
            self.errstat[ch] = 1
            self.errlatch[ch] = 1
            self.events["norep"] += 1
            return "norep"
        word = self.outbuf[ch]
        cmd, mode, motor = (word >> 16) & 0xFF, (word >> 8) & 0xFF, word & 0xFF
        spec = self.P["commands"].get(cmd)
        if spec is None or spec["kind"] != "poll" or mode in self.P["modes_refused"]:
            self.sisr[ch]["unrun"] = 1
            self.events["unrun"] += 1
            return "refused"
        r = self.mode3(self.pad[ch])
        self.inh[ch] = ((r[0] & 0x3F) << 24) | (r[1] << 16) | (r[2] << 8) | r[3]
        self.inl[ch] = (r[4] << 24) | (r[5] << 16) | (r[6] << 8) | r[7]
        self.sisr[ch]["rdst"] = 1
        self.errstat[ch] = 0
        self.deliver_motor(ch, motor)
        self.events["rdst"] += 1
        return "ok"


# --- hand-assembled vectors ------------------------------------------------------------------------

def lis(rt, imm): return isa.d_form(15, rt, 0, imm)
def ori(ra, rs, imm): return isa.d_form(24, rs, ra, imm)
def stw(rs, d, ra): return isa.d_form(36, rs, ra, d)
def lwz(rt, d, ra): return isa.d_form(32, rt, ra, d)


B_SELF = 0x48000000                                          # b .


def prologue(base):
    # r3 = SI block base, r6 = guest RAM trace base
    return [lis(3, base >> 16), ori(3, 3, base & 0xFFFF), lis(6, TRACE_BASE >> 16), ori(6, 6, TRACE_BASE & 0xFFFF)]


def build_vector(tables, plan, name):
    """plan: list of segments (pre host ops, accesses). An access is ("w", off, value) or ("r", off, label).
    Returns the words, the per-segment retired counts, the labelled trace and the final model."""
    model = Model(tables)
    words = prologue(model.P["base"])
    seg_words, trace, pre_log, seen = [], [], [], set()
    for pre, accesses in plan:
        for op in pre:
            model.host(op)
        pre_log.append(list(pre))
        start = len(words) if seg_words else 0
        for access in accesses:
            if access[0] == "w":
                _, off, value = access
                words += [lis(4, value >> 16), ori(4, 4, value & 0xFFFF), stw(4, off, 3)]
                ok, _ = model.access("w32", off, value)
            else:
                _, off, label = access
                require(label not in seen, "%s: duplicate label %s" % (name, label))
                seen.add(label)
                ok, value = model.access("r32", off)
                words += [lwz(5, off, 3), stw(5, 4 * len(trace), 6)]
                trace.append((label, value))
            require(ok, "%s: vector access faulted at 0x%X" % (name, off))
        seg_words.append(len(words) - start)
    words.append(B_SELF)
    return {"name": name, "words": words, "seg_words": seg_words, "trace": trace, "pre": pre_log, "model": model}


STORES = [
    {"buttons": 0x0101, "sx": 0x10, "sy": 0x20, "cx": 0x30, "cy": 0x40, "tl": 0x50, "tr": 0x60},
    {"buttons": 0x1F7F, "sx": 0xFF, "sy": 0x00, "cx": 0x7F, "cy": 0x81, "tl": 0xFF, "tr": 0x00},
    {"buttons": 0x0040, "sx": 0x80, "sy": 0x80, "cx": 0x80, "cy": 0x80, "tl": 0x01, "tr": 0xFE},
    {"buttons": 0x0A28, "sx": 0x01, "sy": 0xFE, "cx": 0x02, "cy": 0xFD, "tl": 0x03, "tr": 0xFC},
]
STORE_NEW = {"buttons": 0x1000, "sx": 0xAA, "sy": 0xBB, "cx": 0xCC, "cy": 0xDD, "tl": 0xEE, "tr": 0x11}


def pads(ports=(0, 1, 2, 3)):
    return [("pad", p, STORES[p]) for p in ports]


def csr_word(ch, out_len, in_len, tstart=1, tcint=1, tcintmsk=0, rdstmsk=0):
    return ((tcint << 31) | (tcintmsk << 30) | (rdstmsk << 27) | ((out_len & 0x7F) << 16)
            | ((in_len & 0x7F) << 8) | (ch << 1) | tstart)


def xfer(tables, tag, ch, cmd, out_len, in_len, reads, poison=True):
    """Guest accesses for one manual transfer: poison the buffer, stage the command, TSTART, read back."""
    P = params(tables)
    sibuf, csr, sisr = P["sibuf"][0], P["sicomcsr"][0], P["sisr"][0]
    acc = []
    if poison:
        for word in (1, 2, 3):
            acc.append(("w", sibuf + 4 * word, POISON))
    c = (list(cmd) + [0, 0, 0])[:3]
    acc.append(("w", sibuf, (c[0] << 24) | (c[1] << 16) | (c[2] << 8) | (0xA5 if poison else 0)))
    acc.append(("w", csr, csr_word(ch, out_len, in_len)))
    for r in reads:
        if r == "csr":
            acc.append(("r", csr, tag + "_csr"))
        elif r == "sisr":
            acc.append(("r", sisr, tag + "_sisr"))
        else:
            acc.append(("r", sibuf + 4 * r, "%s_buf%d" % (tag, r)))
    return acc


def vectors_api(tables):
    P = params(tables)
    out_off = lambda ch: P["outbuf"][0] + P["outbuf"][1] * ch
    inh = lambda ch: P["inbufh"][0] + P["inbufh"][1] * ch
    inl = lambda ch: P["inbufl"][0] + P["inbufl"][1] * ch
    sipoll, csr, sisr, exi = P["sipoll"][0], P["sicomcsr"][0], P["sisr"][0], P["siexilk"][0]
    buf = lambda w: P["sibuf"][0] + 4 * w
    v = {}
    reads = [("r", out_off(c), "outbuf%d" % c) for c in range(4)] + [("r", inh(c), "inbufh%d" % c) for c in range(4)] \
        + [("r", inl(c), "inbufl%d" % c) for c in range(4)] + [("r", sipoll, "sipoll"), ("r", csr, "sicomcsr"),
        ("r", sisr, "sisr"), ("r", exi, "siexilk"), ("r", buf(0), "sibuf0"), ("r", buf(31), "sibuf31")]
    v["reset_reads"] = [([], reads)]
    ones = [("w", out_off(c), 0xFFFFFFFF) for c in range(4)] + [("w", sipoll, M32), ("w", exi, M32),
            ("w", buf(0), M32), ("w", buf(31), M32)]
    v["rw_ones"] = [([], ones + [r for r in reads if r[2] in ("outbuf0", "outbuf1", "outbuf2", "outbuf3", "sipoll",
                                                              "siexilk", "sibuf0", "sibuf31")])]
    pat = [("w", out_off(c), 0xA5C3E1F0 ^ c) for c in range(4)] + [("w", sipoll, 0xA5C3E1F0), ("w", exi, 0x5A3C1E0F),
           ("w", buf(0), 0x01234567), ("w", buf(31), 0x89ABCDEF)]
    v["rw_pattern"] = [([], pat + [r for r in reads if r[2] in ("outbuf0", "outbuf1", "outbuf2", "outbuf3", "sipoll",
                                                               "siexilk", "sibuf0", "sibuf31")])]
    ib = [("w", inh(c), M32) for c in range(4)] + [("w", inl(c), M32) for c in range(4)]
    v["inbuf_store_ignored"] = [([], ib + [r for r in reads if r[2].startswith("inbuf")])]
    v["comcsr_fields"] = [([], [
        ("w", csr, 0x487F7F06), ("r", csr, "after_mask"),
        ("w", csr, 0xFFFFFFFE), ("r", csr, "after_ones"),
        ("w", csr, 0x80000000), ("r", csr, "after_tcint_only"),
        ("w", csr, csr_word(2, 3, 8, tstart=0, tcint=0)), ("r", csr, "after_fields"),
        ("w", csr, 0), ("r", csr, "after_zero")])]
    v["siexilk_bit"] = [([], [("w", exi, 1), ("r", exi, "bit0_not_stored"), ("w", exi, 0x80000000), ("r", exi, "bit31_stored"),
                              ("w", exi, 0), ("r", exi, "cleared")])]
    v["sisr_w1c"] = [([("poll", 1), ("poll", 2)], [
        ("r", sisr, "norep_set"), ("r", csr, "comcsr_quiet"),
        ("w", sisr, 1 << (P["sisr_base"] - P["sisr_step"] + P["sisr_bit"]["norep"])), ("r", sisr, "after_clear_ch1"),
        ("w", sisr, 0x3F3F3F3F), ("r", sisr, "after_clear_all"),
        ("w", sisr, M32), ("r", sisr, "after_bit31")])]
    v["sisr_rdst_ro"] = [
        (pads((0,)), [("w", out_off(0), 0x00400300)]),
        ([("poll", 0)], [
            ("r", sisr, "rdst_set"), ("w", sisr, 0x3F000000), ("r", sisr, "rdst_survives_store"),
            ("r", csr, "rdstint_set"), ("w", csr, 0x08000000), ("r", csr, "rdstintmsk_stored")])]
    v["outbuf_stride"] = [([], [("w", out_off(c), 0x00112233 * (c + 1) & 0x00FFFFFF | 0x01000000) for c in range(4)]
                          + [("r", out_off(c), "outbuf%d" % c) for c in range(4)])]
    return v


def vectors_transfer(tables):
    P = params(tables)
    sibuf, csr, sisr = P["sibuf"][0], P["sicomcsr"][0], P["sisr"][0]
    out_off = lambda ch: P["outbuf"][0] + P["outbuf"][1] * ch
    inh = lambda ch: P["inbufh"][0] + P["inbufh"][1] * ch
    inl = lambda ch: P["inbufl"][0] + P["inbufl"][1] * ch
    X = lambda *a, **k: xfer(tables, *a, **k)
    v = {}
    v["id_clean"] = [(pads((0,)), [("w", csr, csr_word(0, 1, 3)), ("r", sibuf, "buf0")])]
    acc = []
    for p in range(4):
        acc += X("p%d" % p, p, [0x00], 1, 3, ["csr", 0])
    v["cmd_id"] = [(pads(), acc + [("r", sisr, "sisr_end")])]
    acc = []
    for p in range(4):
        acc += X("p%d" % p, p, [0xFF], 1, 3, ["csr", 0])
    v["cmd_alias"] = [(pads(), acc)]
    acc = []
    for p in range(4):
        acc += X("p%d" % p, p, [0x40, 3, p], 3, 8, ["csr", 0, 1])
    v["cmd_poll"] = [(pads(), acc)]
    acc = []
    for p in range(4):
        acc += X("p%d" % p, p, [0x41], 1, 10, ["csr", 0, 1, 2])
    v["cmd_origin"] = [(pads(), acc)]
    v["zero_fill"] = [(pads(), X("wide", 1, [0x00], 1, 8, [0, 1, 2]) + X("trunc", 2, [0x41], 1, 4, [0, 1])
                       + X("outlong", 3, [0x00], 7, 3, ["csr", 0]))]
    refusals = [("unk7e", [0x7E], 1, 3), ("c42", [0x42, 3, 0], 3, 10), ("mode0", [0x40, 0, 0], 3, 8),
                ("mode1", [0x40, 1, 0], 3, 8), ("mode2", [0x40, 2, 0], 3, 8), ("mode4", [0x40, 4, 0], 3, 8),
                ("mode7", [0x40, 7, 0], 3, 8), ("mode8", [0x40, 8, 0], 3, 8), ("modeff", [0x40, 0xFF, 0], 3, 8),
                ("short", [0x40, 3, 0], 2, 8)]
    acc = []
    for i, (tag, cmd, out_len, in_len) in enumerate(refusals):
        p = i % 4
        acc += X(tag, p, cmd, out_len, in_len, ["csr", "sisr", 0])
        acc += [("w", sisr, 1 << (P["sisr_base"] - P["sisr_step"] * p + P["sisr_bit"]["unrun"])),
                ("r", sisr, tag + "_clr")]
    v["refusals"] = [(pads(), acc)]
    acc = []
    for p in (2, 3):
        tag = "p%d" % p
        acc += X(tag, p, [0x00], 1, 3, ["csr", "sisr", 0])
        acc += [("r", inh(p), tag + "_inh"), ("r", inl(p), tag + "_inl"),
                ("w", sisr, 1 << (P["sisr_base"] - P["sisr_step"] * p + P["sisr_bit"]["norep"])),
                ("r", sisr, tag + "_sisr_clr"), ("r", inh(p), tag + "_inh_clr"), ("r", inl(p), tag + "_inl_clr")]
    v["disconnected"] = [(pads((0, 1)), acc)]
    v["lock_rdst"] = [
        (pads((0, 1)), [("w", out_off(0), 0x00400301), ("w", out_off(1), 0x00400300), ("r", csr, "quiet")]),
        ([("poll", 0), ("poll", 1)], [
            ("r", sisr, "both_rdst"), ("r", csr, "rdstint_both"), ("r", inh(0), "p0_inh"), ("r", sisr, "p1_rdst_only"),
            ("r", csr, "rdstint_p1"), ("r", inl(1), "p1_inl_clears"), ("r", csr, "rdstint_none")]),
        ([("pad", 0, STORE_NEW), ("poll", 0)], [
            ("r", sisr, "skipped_poll_no_rdst"), ("r", inl(0), "p0_inl_old"), ("r", inh(0), "p0_inh_again"),
            ("r", inl(0), "p0_inl_unlock")]),
        ([("poll", 0)], [("r", sisr, "redelivered"), ("r", inh(0), "p0_inh_new"), ("r", inl(0), "p0_inl_new")])]
    acc = X("id", 0, [0x00], 1, 3, ["csr", 0], poison=False)
    acc += [("w", csr, csr_word(0, 1, 3, tstart=0, tcint=1)), ("r", csr, "after_w1c")]
    acc += X("noresp", 1, [0x00], 1, 3, ["csr"], poison=False)
    acc += X("again", 0, [0x00], 1, 3, ["csr"], poison=False)
    acc += [("w", csr, csr_word(0, 1, 3, tcintmsk=1, rdstmsk=1)), ("r", csr, "masks_stored")]
    acc += [("w", sibuf + 4 * 31, POISON), ("w", sibuf + 4, POISON), ("w", sibuf, 0)]
    acc += [("w", csr, csr_word(0, 128, 128)), ("r", sibuf, "wide_buf0"), ("r", sibuf + 4, "wide_buf1"),
            ("r", sibuf + 4 * 31, "wide_buf31")]
    v["tstart_sync"] = [(pads((0,)), acc)]
    return v


def static_tags_api(d, tables, P):
    g = "si_api.c"
    d.add(g, "caps_synthetic", 1 + 2 + 4, "dec")
    d.add(g, "caps_flat", 1 + 2 + 4 + 512 + 1024, "dec")
    d.add(g, "caps_vi", 1 + 2 + 4 + 512 + 1024 + 2048 + 4096 + 32, "dec")
    d.add(g, "caps_si", 1 + 2 + 4 + 512 + 1024 + 2048 + 4096 + 32 + 16, "dec")
    d.add(g, "si_base", P["base"])
    d.add(g, "si_span", P["span"])
    d.add(g, "si_last_word_addr", P["base"] + P["span"] - 4)
    d.add(g, "si_end_addr", P["base"] + P["span"])
    d.add(g, "si_before_addr", P["base"] - 4)
    d.add(g, "si_hole_first_addr", P["base"] + P["sibuf"][0] - 0x40)
    d.add(g, "si_hole_last_addr", P["base"] + P["sibuf"][0] - 4)
    d.add(g, "vi_base_addr", 0xCC002000)
    for ch in range(4):
        d.add(g, "off_outbuf%d" % ch, P["outbuf"][0] + P["outbuf"][1] * ch)
        d.add(g, "off_inbufh%d" % ch, P["inbufh"][0] + P["inbufh"][1] * ch)
        d.add(g, "off_inbufl%d" % ch, P["inbufl"][0] + P["inbufl"][1] * ch)
        d.add(g, "sisr_shift_ch%d" % ch, P["sisr_base"] - P["sisr_step"] * ch, "dec")
    for name in ("sipoll", "sicomcsr", "sisr", "siexilk"):
        d.add(g, "off_" + name, P[name][0])
    d.add(g, "off_sibuf_first", P["sibuf"][0])
    d.add(g, "off_sibuf_last", P["sibuf"][0] + 4 * (P["sibuf"][2] - 1))
    d.add(g, "sibuf_words", P["sibuf"][2], "dec")
    for name in ("outbuf", "sipoll", "siexilk"):
        d.add(g, "mask_" + name, P[name + "_mask"])
    d.add(g, "mask_comcsr_writable", P["comcsr_mask"])
    for name, bit in P["sisr_bit"].items():
        d.add(g, "sisr_bit_" + name, bit, "dec")
    for name, lsb in P["comcsr_lsb"].items():
        d.add(g, "comcsr_lsb_" + name, lsb, "dec")
    # width and alignment matrix, counted by the model over every offset 0x00..0xFC and 0x100
    offsets = list(range(0, P["span"] + 4, 4))
    counts = {"load_ok": 0, "load_fault": 0, "store_ok": 0, "store_fault": 0}
    for off in offsets:
        counts["load_ok" if Model(tables).access("r32", off)[0] else "load_fault"] += 1
        counts["store_ok" if Model(tables).access("w32", off, 0)[0] else "store_fault"] += 1
    narrow = sum(1 for off in offsets for op in ("r16", "w16", "w8") if not Model(tables).access(op, off)[0])
    mis = sum(1 for off in offsets if not Model(tables).access("r32", off + 1)[0])
    d.add(g, "matrix_offsets", len(offsets), "dec")
    for key, value in counts.items():
        d.add(g, "matrix_" + key, value, "dec")
    d.add(g, "matrix_narrow_faults", narrow, "dec")
    d.add(g, "matrix_misaligned_faults", mis, "dec")
    d.add(g, "matrix_total_faults", counts["load_fault"] + counts["store_fault"] + narrow + mis, "dec")


def fnv1a64(data):
    h = FNV_BASIS
    for byte in data:
        h = ((h ^ byte) * FNV_PRIME) & M64
    return h


class Rng:
    """xorshift32 with shifts 13, 17, 5."""

    def __init__(self, seed):
        self.s = seed & M32

    def next(self):
        x = self.s
        x ^= (x << 13) & M32
        x ^= x >> 17
        x ^= (x << 5) & M32
        self.s = x
        return x


FUZZ_SEED, FUZZ_PROGRAMS, FUZZ_MAX_ACCESSES = 0x51A0F00D, 64, 48


def run_fuzz(tables, seed=FUZZ_SEED):
    """The access stream of si_transfer_api: 64 programs of at most 48 accesses (70% register words, 20%
    SIBUF words, 10% holes), TSTART in 1/8 of SICOMCSR stores, a 16-bit or misaligned access ends a program
    as a fault, one private poll of a generated port between programs, one fixed four-port host store.
    Draw order, one xorshift32 draw each: per port an attach word (port 3 is always detached), the button
    word (masked), then sx, sy, cx, cy, tl, tr (masked to a byte); per program the access count 1 + d % 48;
    per access k % 10 (below 7 a register word by d % 20, where below 16 indexes the sorted register
    offsets and the rest is SICOMCSR; below 9 a SIBUF word by d % 32; else a hole 0x40 + 4 * (d % 16)), the write flag d & 1, the value, aux, and shape d % 64
    (0 a 16-bit access, 1 a 32-bit access at offset + 1, else a plain word); aux & 1 == 0 turns an OUTBUF
    store into 0x00400300 | (aux >> 1 & 3), aux & 7 == 0 sets TSTART on a SICOMCSR store (else clears it)
    and aux & 3 == 0 turns a SIBUF word 0 store into 0x40030000 | (aux >> 2 & 3) << 8 | (aux >> 8 & 0xFF);
    after the program one draw d % 4 names the polled port. The digest is FNV-1a-64 over, per program, the
    index and the event count (4 bytes little endian each), each event as a kind byte (0 write, 1 read,
    2 fault) and a 4-byte little-endian value, then the port and the outcome byte (ok 0, skipped 1,
    norep 2, refused 3)."""
    model = Model(tables)
    P = model.P
    rng = Rng(seed)
    reg_offsets = sorted(off for off, (kind, _) in model.slots.items() if kind != "sibuf")
    sibuf0 = P["sibuf"][0]
    outbufs = {P["outbuf"][0] + P["outbuf"][1] * c for c in range(4)}
    csr = P["sicomcsr"][0]
    for port in range(4):                                    # the fixed host store: every draw is made
        attach = rng.next()
        store = {"buttons": rng.next() & P["btn_mask"]}
        for key in ("sx", "sy", "cx", "cy", "tl", "tr"):
            store[key] = rng.next() & 0xFF
        if port != 3 and attach & 3:
            model.host(("pad", port, store))
    digest = bytearray()
    faults = 0
    for index in range(FUZZ_PROGRAMS):
        count = 1 + rng.next() % FUZZ_MAX_ACCESSES
        events = []
        faulted = False
        for _ in range(count):
            k = rng.next() % 10
            if k < 7:
                pick = rng.next() % 20
                off = csr if pick >= 16 else reg_offsets[pick]
            elif k < 9:
                off = sibuf0 + 4 * (rng.next() % P["sibuf"][2])
            else:
                off = 0x40 + 4 * (rng.next() % 16)
            is_write = rng.next() & 1
            value = rng.next()
            aux = rng.next()
            shape = rng.next() % 64
            if is_write:
                if off in outbufs and aux & 1 == 0:
                    value = 0x00400300 | ((aux >> 1) & 3)
                elif off == csr:
                    value = (value & ~1) | (1 if aux & 7 == 0 else 0)
                elif off == sibuf0 and aux & 3 == 0:
                    value = 0x40030000 | (((aux >> 2) & 3) << 8) | ((aux >> 8) & 0xFF)
            if shape == 0:
                ok, got = model.access("w16" if is_write else "r16", off, value)
            elif shape == 1:
                ok, got = model.access("w32" if is_write else "r32", off + 1, value)
            else:
                ok, got = model.access("w32" if is_write else "r32", off, value)
            if not ok:
                events.append((2, 0))
                faulted = True
                break
            events.append((0, 0) if is_write else (1, got))
        faults += int(faulted)
        port = rng.next() % 4
        outcome = model.poll(port)
        digest += index.to_bytes(4, "little") + len(events).to_bytes(4, "little")
        for kind, value in events:
            digest += bytes([kind]) + value.to_bytes(4, "little")
        digest += bytes([port, OUTCOME[outcome]])
    ev = model.events
    return {"digest": fnv1a64(bytes(digest)), "faults": faults, "norep": ev["norep"], "unrun": ev["unrun"],
            "locks": ev["locks"], "rdst": ev["rdst"], "tstart": ev["tstart"]}


# --- pad_api.c: the polled beam, the timed model and guest programs ---------------------------------
# Written from the rules in T9 and the guest comment algorithm (fixtures/si-probe/si_guest.c, steps 2 and 3),
# never from any file under src/. Event-driven and closed form per field: no per-instruction stepping.

VI_BASE = 0xCC002000


def sth(rs, d, ra): return isa.d_form(44, rs, ra, d)
def mtctr(rs): return 0x7C0903A6 | (rs << 21)               # mtspr 9, rs
BDNZ_SELF = 0x42000000                                       # bc 16,0,. : decrement CTR, loop while nonzero


def poll_rules(tables):
    t9 = tables["T9"]
    vi = find(t9, "vi_reset")
    rules = {key: vi[key] for key in ("sample_ticks", "k", "hlw_min", "hlw_max", "hlw_nominal", "field_nominal", "field_max")}
    rules["regs"] = {name: tuple(pair) for name, pair in vi["regs"].items()}
    rules["first"] = find(t9, "poll_start_offset")["halflines"]
    rules["x_cadence"] = find(t9, "poll_x_cadence")["halflines_per_x"]
    rules["x_floor"] = find(t9, "poll_x_floor")["value"]
    return rules


class PollBeam:
    """The VI beam as far as polling needs it. stores: (retired index, "sipoll" or "vi", offset, value) of the guest
    stores; an instruction with index i starts at tick k * i and a store is seen by the latch of every field
    that starts after that tick. Field n starts at F_n; poll k of the field is at F_n + (first + step k) x ticks
    per half-line while that half-line offset is at most the field length - 1 and EN is nonzero."""

    def __init__(self, tables, stores=()):
        self.r = poll_rules(tables)
        self.sipoll_mask = find(tables["T1"], "sipoll")["mask"]
        self.stores = sorted(stores, key=lambda s: s[0])
        self.cache = []

    def latch(self, start, parity):
        r = self.r
        reg = {off: value for off, value in r["regs"].values()}
        sipoll = 0
        for index, kind, off, value in self.stores:
            if r["k"] * index >= start:
                break
            if kind == "sipoll":
                sipoll = value & self.sipoll_mask
            else:
                reg[off] = value & 0xFFFF
        hlw = reg[r["regs"]["htr0_lo"][0]] & 0x1FF
        hlw = hlw if r["hlw_min"] <= hlw <= r["hlw_max"] else r["hlw_nominal"]
        vtr = reg[r["regs"]["vtr"][0]]
        names = ("vto_hi", "vto_lo") if parity == 0 else ("vte_hi", "vte_lo")
        post, pre = (reg[r["regs"][n][0]] & 0x3FF for n in names)
        total = 3 * (vtr & 0xF) + pre + 2 * ((vtr >> 4) & 0x3FF) + post
        length = total if 1 <= total <= r["field_max"] else r["field_nominal"]
        x, en = (sipoll >> 16) & 0x3FF, (sipoll >> 4) & 0xF
        step = r["x_cadence"] * max(x, r["x_floor"])
        tph = r["sample_ticks"] * hlw
        polls, offset = [], r["first"]
        while en and offset <= length - 1:
            polls.append(start + offset * tph)
            offset += step
        return {"start": start, "parity": parity, "hlw": hlw, "tph": tph, "length": length, "x": x, "step": step,
                "en": en, "sipoll": sipoll, "polls": polls, "end": start + length * tph}

    def field(self, n):
        while len(self.cache) <= n:
            if self.cache:
                last = self.cache[-1]
                self.cache.append(self.latch(last["end"], last["parity"] ^ 1))
            else:
                self.cache.append(self.latch(0, 0))
        return self.cache[n]

    def poll_events(self, end):
        """(tick, EN nibble, field) of every poll instant at or before end, in time order."""
        out, n = [], 0
        while self.field(n)["start"] <= end:
            f = self.field(n)
            out += [(t, f["en"], n) for t in f["polls"] if t <= end]
            n += 1
        return out


def build_timed(tables, name, steps):
    """A straight-line guest for the pad_api.c group. Steps: ("w", off, value[, label]) a 32-bit store to the SI
    block, ("h", off, value) a 16-bit store to the VI block, ("r", off, label) a load kept in the trace,
    ("d", n) a counted delay (lis, ori, mtctr, bdnz: 3 + n retired), ("until", i) a delay that makes the next
    instruction retire with index i. Returns the words, every access with its retired index (the access instruction
    starts at tick 3 x index) and the retired count before the closing branch."""
    base = params(tables)["base"]
    words = prologue(base) + [lis(7, VI_BASE >> 16), ori(7, 7, VI_BASE & 0xFFFF)]
    index, accesses, labels, trace = len(words), [], {}, 0
    for step in steps:
        kind = step[0]
        if kind == "w":
            _, off, value = step[:3]
            label = step[3] if len(step) > 3 else None
            words += [lis(4, value >> 16), ori(4, 4, value & 0xFFFF), stw(4, off, 3)]
            accesses.append((index + 2, "w32", off, value, label))
            if label:
                labels[label] = index + 2
            index += 3
        elif kind == "h":
            _, off, value = step
            words += [lis(4, 0), ori(4, 4, value & 0xFFFF), sth(4, off, 7)]
            accesses.append((index + 2, "h", off, value & 0xFFFF, None))
            index += 3
        elif kind == "r":
            _, off, label = step
            words += [lwz(5, off, 3), stw(5, 4 * trace, 6)]
            accesses.append((index, "r32", off, 0, label))
            labels[label] = index
            trace += 1
            index += 2
        else:
            n = step[1] if kind == "d" else step[1] - index - 3
            require(1 <= n <= M32, "%s: delay count %d out of range" % (name, n))
            words += [lis(8, n >> 16), ori(8, 8, n & 0xFFFF), mtctr(8), BDNZ_SELF]
            index += 3 + n
    words.append(B_SELF)
    return {"name": name, "words": words, "seg_words": [len(words)], "accesses": accesses, "labels": labels,
            "retired": index, "pre": [[]]}


def beam_of(tables, accesses):
    """The beam a guest's own stores program."""
    sipoll = params(tables)["sipoll"][0]
    stores = [(i, "sipoll", off, value) for i, op, off, value, _ in accesses if op == "w32" and off == sipoll]
    stores += [(i, "vi", off, value) for i, op, off, value, _ in accesses if op == "h"]
    return PollBeam(tables, stores)


def inbuf_words(model, ch):
    """INBUFH and INBUFL as a guest would read them, without the read side effects."""
    return ((model.errstat[ch] << 31) | (model.errlatch[ch] << 30) | model.inh[ch], model.inl[ch])


def snapshot(model):
    return {"words": [inbuf_words(model, ch) for ch in range(4)], "level": list(model.motor),
            "generation": list(model.generation), "change_tick": list(model.change_tick),
            "sisr": model.read("sisr", 0), "events": dict(model.events), "rdst": [s["rdst"] for s in model.sisr]}


def host_set(model, port, store):
    """A host set at model.now. NONE takes the canonical empty state and stops a running motor."""
    if store is None:
        model.pad[port] = None
        if model.motor[port]:
            model.deliver_motor(port, 0)
    else:
        model.host(("pad", port, store))


ORDER_POLL, ORDER_AFTER_POLL, ORDER_SET, ORDER_ACCESS, ORDER_AFTER = 0, 1, 2, 3, 5
ORDER_AFTER_SET = 2.5


def simulate(tables, beam, accesses=(), sets=(), probes=(), end=0):
    """Run the timed model to tick end. At one tick the order is: polls, probes after polls, host sets, probes after
    sets, guest accesses, probes after accesses (a set at tick T is seen by polls strictly after T; an instruction
    starting at tick T observes everything at or before T). sets: (tick, port, store or None). probes: (tick,
    order, label). Returns the model, the trace of labelled loads, the probe snapshots and the poll outcomes."""
    model = Model(tables)
    events = []
    for tick, en, _ in beam.poll_events(end):
        events.append((tick, ORDER_POLL, len(events), "poll", en))
    for item in sets:
        events.append((item[0], ORDER_SET, len(events), "set", item))
    for item in accesses:
        events.append((3 * item[0], ORDER_ACCESS, len(events), "access", item))
    for tick, order, label in probes:
        events.append((tick, order, len(events), "probe", label))
    events.sort(key=lambda e: e[:3])
    trace, snaps, outcomes = [], {}, []
    for tick, _, _, kind, arg in events:
        if tick > end:
            break
        model.now = tick
        if kind == "poll":
            for port in range(4):
                if arg >> (3 - port) & 1:
                    outcomes.append((tick, port, model.poll(port)))
        elif kind == "set":
            host_set(model, arg[1], arg[2])
        elif kind == "access":
            _, op, off, value, label = arg
            if op == "h":
                continue
            ok, got = model.access(op, off, value)
            require(ok, "timed access faulted at 0x%X" % off)
            if op == "r32":
                trace.append((label, got))
        else:
            snaps[arg] = snapshot(model)
    return model, trace, snaps, outcomes


def api_to_wire(value):
    require(-128 <= value <= 127, "stick value outside the signed byte range")
    return (value + 128) & 0xFF


def wire_store(api):
    """API-level pad values (signed stick offsets from neutral, analog triggers 0..255) as the host store."""
    return {"buttons": api["buttons"], "sx": api_to_wire(api["sx"]), "sy": api_to_wire(api["sy"]),
            "cx": api_to_wire(api["cx"]), "cy": api_to_wire(api["cy"]), "tl": api["tl"], "tr": api["tr"]}


API_PADS = [
    {"buttons": 0x0101, "sx": -112, "sy": -96, "cx": -80, "cy": -64, "tl": 0x50, "tr": 0x60},
    {"buttons": 0x1F7F, "sx": 127, "sy": -128, "cx": -1, "cy": 1, "tl": 0xFF, "tr": 0x00},
    {"buttons": 0x0040, "sx": 0, "sy": 0, "cx": 0, "cy": 0, "tl": 0x01, "tr": 0xFE},
    {"buttons": 0x0A28, "sx": -127, "sy": 126, "cx": -126, "cy": 125, "tl": 0x03, "tr": 0xFC},
]
API_ALT = {"buttons": 0x1000, "sx": 42, "sy": -43, "cx": 44, "cy": -45, "tl": 46, "tr": 47}
API_ALT2 = {"buttons": 0x0200, "sx": -7, "sy": 7, "cx": -9, "cy": 9, "tl": 200, "tr": 100}
OUT_WORDS = [0x00400301, 0x00400302, 0x00400303, 0x00400300]     # command 0x40, mode 3, motor bytes 1, 2, 3, 0


def base_sets():
    return [(0, p, wire_store(API_PADS[p])) for p in range(4)]


def pad_rows(tables):
    """Steps of every vector row of pad_api.c, and the beam of the nominal arming guest that fixes the poll ticks the
    later rows are placed against."""
    P = params(tables)
    sipoll = P["sipoll"][0]
    out_off = lambda ch: P["outbuf"][0] + P["outbuf"][1] * ch
    inbufh0, inbufl0 = P["inbufh"][0], P["inbufl"][0]
    sibuf, csr = P["sibuf"][0], P["sicomcsr"][0]
    arm = [("w", out_off(c), OUT_WORDS[c]) for c in range(4)]
    armed = lambda value, pre=(): arm + list(pre) + [("w", sipoll, value, "arm")]
    nominal = armed(0x00F602F0)
    nom = beam_of(tables, build_timed(tables, "arm_nominal", nominal)["accesses"])
    p1, p2 = nom.field(1)["polls"]
    f2p1, f2p2 = nom.field(2)["polls"]
    rows = {"arm_nominal": nominal}
    for x in (0, 1, 6, 7, 8, 1023):
        rows["arm_x%d" % x] = armed((x << 16) | 0x02F0)
    for name, nibble in (("arm_en_none", 0x0), ("arm_en_p2", 0x2), ("arm_en_p03", 0x9)):
        rows[name] = armed(0x00F60200 | (nibble << 4))
    rows["arm_reprog"] = armed(0x00F602F0, [("h", 0x06, 342)])
    rows["arm_hlw341"] = armed(0x00F602F0, [("h", 0x06, 341)])
    for name, prb in (("arm_short15", 8), ("arm_short16", 9)):
        rows[name] = armed(0x00F602F0, [("h", 0x00, 0), ("h", 0x0C, 7), ("h", 0x0E, prb)])
    rows["arm_split_b"] = armed(0x00F602F0, [("h", 0x06, 342), ("h", 0x00, 0), ("h", 0x0C, 7), ("h", 0x0E, 8)])
    rows["read_pair_p1"] = nominal + [("until", p1 // 3 - 1), ("r", inbufl0, "l_before"), ("r", inbufh0, "h_at"),
                                      ("r", inbufl0, "l_at")]
    rows["lock_probe"] = nominal + [("until", p1 // 3), ("r", inbufh0, "h_lock"), ("until", p2 // 3 + 5),
                                    ("r", inbufl0, "l_lock")]
    rows["motor_poll"] = nominal + [("until", p2 // 3 + 98), ("w", out_off(0), 0x00400303, "m3"),
                                    ("until", f2p1 // 3 + 98), ("w", out_off(0), 0x00400302, "m2")]
    ts = []
    for tag, motor in (("a", 1), ("b", 1), ("c", 3)):
        ts += [("w", sibuf, (0x40 << 24) | (3 << 16) | (motor << 8) | 0xA5),
               ("w", csr, csr_word(0, 3, 8), "tstart_" + tag),
               ("r", sibuf, "buf0_" + tag), ("r", sibuf + 4, "buf1_" + tag)]
    rows["tstart_motor"] = ts
    return rows, nom, {"p1": p1, "p2": p2, "f2p1": f2p1, "f2p2": f2p2}


def triple(snap, port):
    return snap["level"][port], snap["generation"][port], snap["change_tick"][port]


def add_triple(d, g, prefix, snap, port):
    level, generation, tick = triple(snap, port)
    d.add(g, prefix + "_level", level, "dec")
    d.add(g, prefix + "_generation", generation, "dec")
    d.add(g, prefix + "_change_tick", tick, "dec")


def add_words(d, g, prefix, snap, port):
    h, l = snap["words"][port]
    d.add(g, prefix + "_inbufh", h)
    d.add(g, prefix + "_inbufl", l)


PAD_FIELDS = ("buttons", "stick_x", "stick_y", "c_x", "c_y", "trigger_l", "trigger_r")
API_KEYS = ("buttons", "sx", "sy", "cx", "cy", "tl", "tr")
SPLIT_SEED = 0x2F6B1D93                                     # xorshift32 seed of the randomized partition
SPLIT_DRAWS = 64                                            # budgets hashed into the partition digest
MAX_BUDGET = 4096


def partition_budgets(seed, count):
    rng = Rng(seed)
    return [1 + rng.next() % MAX_BUDGET for _ in range(count)]


def split_calls(cuts, end, budget=None, seed=None):
    """Calls needed to retire end instructions when every call is cut at the set instruction indices: the fixed
    budget or the seeded draw, trimmed to min(budget, next_cut - retired); a draw is consumed per call."""
    cuts = sorted(c for c in set(cuts) if 0 < c < end) + [end]
    if seed is None:
        return sum(-(-(b - a) // budget) for a, b in zip([0] + cuts, cuts))
    rng, retired, calls, i = Rng(seed), 0, 0, 0
    while retired < end:
        while cuts[i] <= retired:
            i += 1
        retired += min(1 + rng.next() % MAX_BUDGET, cuts[i] - retired)
        calls += 1
    return calls


def split_scenarios(tables, nominal, split_b, alt, alt2):
    """The two literal set schedules (tick, port, store or None), each with sets on both sides of a poll tick,
    exactly at one and one instruction before and after one. Scenario a: nominal timing, two polls in each of the
    fields 1 to 3. Scenario b: width 342 from field 1, field 1 of 27 half-lines, field 2 of 15, one poll in each
    odd field."""
    a1, a2 = nominal.field(1)["polls"], nominal.field(2)["polls"]
    a3 = nominal.field(3)["polls"]
    sets_a = base_sets() + [(a1[0] - 3, 0, alt), (a1[1], 0, wire_store(API_PADS[0])), (a2[0] + 3, 1, alt2),
                            (a2[1] - 3, 2, alt), (a3[0], 3, None), (a3[1] + 300, 3, wire_store(API_PADS[3]))]
    b1, b3, b5 = (split_b.field(n)["polls"][0] for n in (1, 3, 5))
    sets_b = base_sets() + [(b1 - 3, 0, alt), (split_b.field(2)["start"] + 3000, 3, alt2), (b3, 1, alt2),
                            (b3 + 3, 2, alt), (b5 - 3, 0, None)]
    return {"a": (sets_a, nominal.field(4)["start"]), "b": (sets_b, split_b.field(6)["start"])}


def checkpoint_bytes(snap):
    """Observation of one poll checkpoint: per port INBUFH, INBUFL, level, generation, change tick (low 32 bits),
    then SISR, each a 4-byte little-endian word."""
    words = []
    for port in range(4):
        words += list(snap["words"][port]) + list(triple(snap, port))
    words.append(snap["sisr"])
    return b"".join((w & M32).to_bytes(4, "little") for w in words)


def derive_pad(d, tables):
    g = "pad_api.c"
    P = params(tables)
    rules = poll_rules(tables)
    steps, nom, T = pad_rows(tables)
    p1, p2, f2p1, f2p2 = T["p1"], T["p2"], T["f2p1"], T["f2p2"]
    guests = {name: build_timed(tables, name, s) for name, s in steps.items()}
    old, alt = wire_store(API_PADS[0]), wire_store(API_ALT)
    run = lambda name, **kw: simulate(tables, beam_of(tables, guests[name]["accesses"]), guests[name]["accesses"], **kw)
    for name, guest in guests.items():
        d.vectors[g][name] = guest
        d.add(g, name + "_words", len(guest["words"]), "dec")
        for label in sorted(guest["labels"]):
            d.add(g, "%s_%s_retired" % (name, label), guest["labels"][label], "dec")
    f1 = nom.field(1)
    tph_nom, tph_342 = f1["tph"], 36 * 342
    require(tph_nom == 36 * rules["hlw_nominal"], "nominal width")
    d.add(g, "poll_first_halflines", rules["first"], "dec")
    d.add(g, "poll_x_min", rules["x_floor"], "dec")
    d.add(g, "poll_tph_nominal", tph_nom, "dec")
    d.add(g, "poll_first_ticks_nominal", rules["first"] * tph_nom, "dec")
    require(len(nom.field(0)["polls"]) == 0 and len(f1["polls"]) == 2 and f1["step"] == 2 * 246, "nominal schedule shape")
    d.add(g, "nom_field_ticks", f1["end"] - f1["start"], "dec")
    d.add(g, "nom_f0_polls", len(nom.field(0)["polls"]), "dec")
    d.add(g, "nom_field1_tick", f1["start"], "dec")
    d.add(g, "nom_field2_tick", nom.field(2)["start"], "dec")
    for key, tick in (("p1", p1), ("p2", p2), ("f2_p1", f2p1), ("f2_p2", f2p2)):
        d.add(g, "nom_%s_tick" % key, tick, "dec")
        d.add(g, "nom_%s_retired" % key, tick // 3, "dec")
    # reprogrammed half-line width: written in field 0, latched at the field 1 start
    rep = beam_of(tables, guests["arm_reprog"]["accesses"])
    r1 = rep.field(1)
    d.add(g, "poll_tph_hlw342", r1["tph"], "dec")
    d.add(g, "poll_first_ticks_hlw342", rules["first"] * r1["tph"], "dec")
    d.add(g, "rep_field1_tick", r1["start"], "dec")
    d.add(g, "rep_field_ticks", r1["end"] - r1["start"], "dec")
    d.add(g, "rep_p1_tick", r1["polls"][0], "dec")
    d.add(g, "rep_p2_tick", r1["polls"][1], "dec")
    d.add(g, "rep_p1_retired", r1["polls"][0] // 3, "dec")
    d.add(g, "rep_p2_retired", r1["polls"][1] // 3, "dec")
    d.add(g, "rep_field2_tick", rep.field(2)["start"], "dec")
    d.add(g, "rep_f2_p1_tick", rep.field(2)["polls"][0], "dec")
    d.add(g, "hlw341_p1_tick", beam_of(tables, guests["arm_hlw341"]["accesses"]).field(1)["polls"][0], "dec")
    # short fields: VTR 0 and a VTO of 7 + prb half-lines make field 2 (VTO) 15 or 16 half-lines long
    for name, key in (("arm_short15", "short15"), ("arm_short16", "short16")):
        sb = beam_of(tables, guests[name]["accesses"])
        f2 = sb.field(2)
        d.add(g, key + "_f1_halflines", sb.field(1)["length"], "dec")
        d.add(g, key + "_f1_polls", len(sb.field(1)["polls"]), "dec")
        d.add(g, key + "_halflines", f2["length"], "dec")
        d.add(g, key + "_polls", len(f2["polls"]), "dec")
        d.add(g, key + "_field2_tick", f2["start"], "dec")
        d.add(g, key + "_poll_tick", f2["polls"][0] if f2["polls"] else 0, "dec")
    # X: step, polls in a nominal field and the second-poll distance; X below 7 equals X = 7
    seven = beam_of(tables, guests["arm_x7"]["accesses"]).field(1)
    for x in (0, 1, 6, 7, 8, 1023):
        f = beam_of(tables, guests["arm_x%d" % x]["accesses"]).field(1)
        d.add(g, "x%d_step_halflines" % x, f["step"], "dec")
        d.add(g, "x%d_polls_f1" % x, len(f["polls"]), "dec")
        second = f["polls"][1] - f["start"] if len(f["polls"]) > 1 else 0
        d.add(g, "x%d_second_ticks" % x, second, "dec")
        d.add(g, "x%d_second_retired" % x, second // 3, "dec")
        if x < 7:
            d.add(g, "x%d_same_as_x7" % x, int(f["polls"] == [t for t in seven["polls"]]), "dec")
    # EN: none, one port, two ports; the unpolled ports stay untouched
    nb = beam_of(tables, guests["arm_en_none"]["accesses"])
    d.add(g, "en0_polls_f1", len(nb.field(1)["polls"]), "dec")
    model, _, _, _ = run("arm_en_none", sets=base_sets(), end=f2p2 + 30)
    add_triple(d, g, "en0_motor", snapshot(model), 0)
    for name, key in (("arm_en_p2", "en_p2"), ("arm_en_p03", "en_p03")):
        _, _, snaps, _ = run(name, sets=base_sets(), probes=[(p1, ORDER_AFTER_POLL, "p1")], end=p1 + 30)
        s = snaps["p1"]
        d.add(g, key + "_sisr_after_p1", s["sisr"])
        d.add(g, key + "_rdst_events", s["events"]["rdst"], "dec")
        add_words(d, g, key + "_port0", s, 0)
        add_words(d, g, key + "_port2", s, 2)
    # sampling rule: a set one instruction before, exactly at and one instruction after the poll tick
    for key, offset in (("m3", -3), ("0", 0), ("p3", 3)):
        sets = base_sets() + [(p1 + offset, 0, alt)]
        _, _, snaps, _ = simulate(tables, nom, guests["arm_nominal"]["accesses"], sets=sets,
                                  probes=[(p1, ORDER_AFTER_POLL, "p1"), (p2, ORDER_AFTER_POLL, "p2"),
                                          (p1 + 3, ORDER_AFTER, "idle")], end=p2 + 30)
        add_words(d, g, "smp_%s_p1" % key, snaps["p1"], 0)
        add_words(d, g, "smp_%s_p2" % key, snaps["p2"], 0)
        add_words(d, g, "smp_%s_idle" % key, snaps["idle"], 0)
    # a poll during the INBUF lock is skipped, the next instant retries with the then-current store
    sets = base_sets() + [(p1 + 300, 0, alt)]
    model, trace, snaps, _ = run("lock_probe", sets=sets, probes=[(p2, ORDER_AFTER_POLL, "p2"),
                                 (f2p1, ORDER_AFTER_POLL, "f2p1")], end=f2p1 + 60)
    for label, value in trace:
        d.add(g, "lock_probe_" + label, value)
    for key in ("p2", "f2p1"):
        add_words(d, g, "lock_%s" % key, snaps[key], 0)
        d.add(g, "lock_%s_locks" % key, snaps[key]["events"]["locks"], "dec")
        d.add(g, "lock_%s_rdst0" % key, snaps[key]["rdst"][0], "dec")
    # guest-visible reads around the first poll
    _, trace, _, _ = run("read_pair_p1", sets=base_sets(), end=p1 + 60)
    for label, value in trace:
        d.add(g, "read_pair_p1_" + label, value)
    # rumble through polls: run, same level, byte 3, stop-hard
    _, _, snaps, _ = run("motor_poll", sets=base_sets(), probes=[(p1, ORDER_AFTER_POLL, "p1"), (p2, ORDER_AFTER_POLL, "p2"),
                         (f2p1, ORDER_AFTER_POLL, "f2p1"), (f2p2, ORDER_AFTER_POLL, "f2p2")], end=f2p2 + 30)
    for key in ("p1", "p2", "f2p1", "f2p2"):
        add_triple(d, g, "rumble_poll_%s_port0" % key, snaps[key], 0)
    for port in (1, 2, 3):
        add_triple(d, g, "rumble_poll_p1_port%d" % port, snaps["p1"], port)
    # rumble through TSTART: the change tick is the storing instruction's start tick
    ix = guests["tstart_motor"]["labels"]
    ta, tb, tc = (3 * ix["tstart_" + k] for k in "abc")
    sets = base_sets() + [(tb, 0, alt), (tc + 3, 0, wire_store(API_ALT2))]
    _, trace, snaps, _ = run("tstart_motor", sets=sets, probes=[(ta, ORDER_AFTER, "a"), (tb, ORDER_AFTER, "b"),
                                                                (tc, ORDER_AFTER, "c")], end=3 * guests["tstart_motor"]["retired"] + 3)
    for label, value in trace:
        d.add(g, "tstart_motor_" + label, value)
    for key in "abc":
        add_triple(d, g, "rumble_tstart_" + key, snaps[key], 0)
    # a NONE set stops a running motor at the set tick; a NONE set at STOP changes nothing
    sets = base_sets() + [(p1 + 300, 0, None), (p1 + 600, 0, None)]
    _, _, snaps, _ = simulate(tables, nom, guests["arm_nominal"]["accesses"], sets=sets,
                              probes=[(p1, ORDER_AFTER_POLL, "before"), (p1 + 300, ORDER_AFTER_SET, "none1"),
                                      (p1 + 600, ORDER_AFTER_SET, "none2")], end=p2 + 30)
    for key in ("before", "none1", "none2"):
        add_triple(d, g, "rumble_none_" + key, snaps[key], 0)
    # other command words leave the record: command 0x41, then a refused mode
    other = build_timed(tables, "motor_other", pad_other_steps(tables, p1, p2))
    _, _, snaps, _ = simulate(tables, beam_of(tables, other["accesses"]), other["accesses"], sets=base_sets(),
                              probes=[(p1, ORDER_AFTER_POLL, "p1"), (p2, ORDER_AFTER_POLL, "p2"),
                                      (f2p1, ORDER_AFTER_POLL, "f2p1")], end=f2p1 + 30)
    for key in ("p1", "p2", "f2p1"):
        add_triple(d, g, "rumble_other_" + key, snaps[key], 0)
        d.add(g, "rumble_other_%s_unrun" % key, snaps[key]["events"]["unrun"], "dec")
    # the failed-delivery and reset states
    model, _, snaps, _ = simulate(tables, nom, guests["arm_nominal"]["accesses"], sets=base_sets(), end=p1 + 30)
    model.reset()
    d.add(g, "life_reset_level", model.motor[0], "dec")
    d.add(g, "life_reset_generation", model.generation[0], "dec")
    d.add(g, "life_reset_change_tick", model.change_tick[0], "dec")
    d.add(g, "life_reset_sisr", model.read("sisr", 0))
    d.add(g, "life_reset_inbufh", inbuf_words(model, 0)[0])
    model, _, snaps, _ = simulate(tables, nom, guests["arm_nominal"]["accesses"], probes=[(p1, ORDER_AFTER_POLL, "p1")], end=p1 + 30)
    s = snaps["p1"]
    d.add(g, "nopad_sisr_after_p1", s["sisr"])
    add_words(d, g, "nopad_p0", s, 0)
    d.add(g, "nopad_norep_events", s["events"]["norep"], "dec")
    d.add(g, "nopad_rdst_events", s["events"]["rdst"], "dec")
    derive_pad_api(d, tables, nom, guests, T)


def derive_pad_api(d, tables, nom, guests, T):
    g = "pad_api.c"
    t8, t9 = tables["T8"], tables["T9"]
    layout = find(t9, "pad_api_layout")
    p1, p2 = T["p1"], T["p2"]
    # API constants: layout, offsets, button masks, motor and device values, the wire bias
    d.add(g, "pad_ports", layout["ports"], "dec")
    d.add(g, "pad_port_size", layout["port_size"], "dec")
    d.add(g, "pad_output_size", layout["output_size"], "dec")
    for name, off in layout["port_offsets"].items():
        d.add(g, "pad_off_" + name, off, "dec")
    for name, off in layout["output_offsets"].items():
        d.add(g, "pad_out_off_" + name, off, "dec")
    for name, rid in (("left", "btn_left"), ("right", "btn_right"), ("down", "btn_down"), ("up", "btn_up"),
                      ("z", "btn_z"), ("r_click", "btn_r"), ("l_click", "btn_l"), ("a", "btn_a"), ("b", "btn_b"),
                      ("x", "btn_x"), ("y", "btn_y"), ("start", "btn_start")):
        d.add(g, "pad_btn_" + name, find(t8, rid)["mask"])
    d.add(g, "pad_button_mask", find(t8, "host_button_mask")["mask"])
    d.add(g, "pad_stick_bias", layout["stick_bias"], "dec")
    for name, value in layout["motors"].items():
        d.add(g, "pad_motor_" + name, value, "dec")
    for name, value in layout["devices"].items():
        d.add(g, "pad_device_" + name, value, "dec")
    for value, name in ((-128, "m128"), (-1, "m1"), (0, "0"), (127, "127")):
        d.add(g, "wire_of_" + name, api_to_wire(value))
    # four distinct pads as API-level values, and the words they produce at one poll instant
    pads = list(API_PADS) + [API_ALT, API_ALT2]
    for n, api in enumerate(pads):
        key = "pad%d" % n if n < 4 else ("alt" if n == 4 else "alt2")
        for field, akey in zip(PAD_FIELDS, API_KEYS):
            d.add(g, "%s_%s" % (key, field), api[akey] & (0xFFFF if akey == "buttons" else 0xFF))
    _, _, snaps, _ = simulate(tables, nom, guests["arm_nominal"]["accesses"], sets=base_sets(),
                              probes=[(p1, ORDER_AFTER_POLL, "p1")], end=p1 + 30)
    for port in range(4):
        add_words(d, g, "pad%d" % port, snaps["p1"], port)
    d.add(g, "sisr_rdst_all_after_p1", snaps["p1"]["sisr"])
    d.add(g, "pad_wire_sticks_pad1", (api_to_wire(API_PADS[1]["sx"]) << 24) | (api_to_wire(API_PADS[1]["sy"]) << 16)
          | (api_to_wire(API_PADS[1]["cx"]) << 8) | api_to_wire(API_PADS[1]["cy"]))
    _, _, snaps, _ = simulate(tables, nom, guests["arm_nominal"]["accesses"],
                              sets=[(0, 0, wire_store(API_ALT))] + base_sets()[1:],
                              probes=[(p1, ORDER_AFTER_POLL, "p1")], end=p1 + 30)
    add_words(d, g, "alt", snaps["p1"], 0)
    # the wrong-split pair: the right call split applies the set one instruction before the poll, the shifted one
    # lets a call run through the poll tick and applies it at that tick, so the poll samples the old store
    right = {}
    for key, set_tick in (("expected", p1 - 3), ("shifted", p1)):
        _, _, snaps, _ = simulate(tables, nom, guests["arm_nominal"]["accesses"],
                                  sets=base_sets() + [(set_tick, 0, wire_store(API_ALT))],
                                  probes=[(p1, ORDER_AFTER_POLL, "p1")], end=p1 + 30)
        right[key] = snaps["p1"]
        add_words(d, g, "wrong_split_" + key, snaps["p1"], 0)
        d.add(g, "wrong_split_%s_set_tick" % key, set_tick, "dec")
    require(right["expected"]["words"][0] != right["shifted"]["words"][0], "the wrong split must change the result")
    d.add(g, "wrong_split_poll_tick", p1, "dec")
    # split invariance: two scenarios, the partition seed and digest, call counts per budget policy
    d.add(g, "pad_split_seed", SPLIT_SEED)
    d.add(g, "pad_partition_draws", SPLIT_DRAWS, "dec")
    d.add(g, "pad_partition_digest", fnv1a64(b"".join(b.to_bytes(4, "little") for b in
                                                      partition_budgets(SPLIT_SEED, SPLIT_DRAWS))), "w64")
    split_b = beam_of(tables, guests["arm_split_b"]["accesses"])
    schedules = split_scenarios(tables, nom, split_b, wire_store(API_ALT), wire_store(API_ALT2))
    for key, name, beam in (("a", "arm_nominal", nom), ("b", "arm_split_b", split_b)):
        sets, end = schedules[key]
        events = beam.poll_events(end)
        probes = [(t, ORDER_AFTER_POLL, "poll%d" % i) for i, (t, _, _) in enumerate(events)] + [(end, ORDER_AFTER, "end")]
        model, _, snaps, _ = simulate(tables, beam, guests[name]["accesses"], sets=sets, probes=probes, end=end)
        digest = fnv1a64(b"".join(checkpoint_bytes(snaps["poll%d" % i]) for i in range(len(events))))
        final = snaps["end"]
        cuts = [t // 3 for t, _, _ in sets]
        require(all(t % 3 == 0 for t, _, _ in sets), "set ticks must fall on instruction starts")
        d.add(g, "split_%s_end_retired" % key, end // 3, "dec")
        d.add(g, "split_%s_polls" % key, len(events), "dec")
        d.add(g, "split_%s_cuts" % key, len({c for c in cuts if 0 < c < end // 3}), "dec")
        d.add(g, "split_%s_checkpoint_digest" % key, digest, "w64")
        for port in range(4):
            add_words(d, g, "split_%s_p%d" % (key, port), final, port)
            add_triple(d, g, "split_%s_p%d" % (key, port), final, port)
        d.add(g, "split_%s_sisr" % key, final["sisr"])
        for event in ("rdst", "norep", "unrun", "locks", "tstart"):
            d.add(g, "split_%s_ev_%s" % (key, event), final["events"][event], "dec")
        for budget in (1, 17, 4096):
            d.add(g, "split_%s_calls_b%d" % (key, budget), split_calls(cuts, end // 3, budget=budget), "dec")
        d.add(g, "split_%s_calls_seeded" % key, split_calls(cuts, end // 3, seed=SPLIT_SEED), "dec")


def pad_other_steps(tables, p1, p2):
    """A guest that arms polling with motor 1 on port 0, then replaces the command word by command 0x41 between the
    first and second poll and by a refused mode between the second and the next field's first poll."""
    P = params(tables)
    out_off = lambda ch: P["outbuf"][0] + P["outbuf"][1] * ch
    return ([("w", out_off(c), OUT_WORDS[c]) for c in range(4)] + [("w", P["sipoll"][0], 0x00F602F0, "arm"),
            ("until", p1 // 3 + 98), ("w", out_off(0), 0x00410301, "c41"),
            ("until", p2 // 3 + 98), ("w", out_off(0), 0x00400201, "mode2")])


# --- si_guest_api.c: the input-driven guest, its literal tape and the digests -------------------------
# Written from the header comment algorithm of the amended guest draft (arming with the output word 0x00400300 before
# the poll register store, one status read per frame, drawing from the kept words), the poll rules above and the
# literal tape in fixtures/si/oracle.json. It never reads a guest binary or any emulator output. Every number the
# comment algorithm cannot fix is a named premise below, labeled spec-derived, hardware-unverified.

ORACLE_PATH = Path(__file__).resolve().parent.parent / "fixtures" / "si" / "oracle.json"
ORACLE_MAX_BYTES = 1 << 20
GUEST_ARM_WORD = 0x00400300          # header steps 2 and 3: mode-3 poll command with a zero motor byte
GUEST_POLL_WORD = 0x00F602F0         # header step 2: 246 lines between polls, 2 polls, all four ports, no VB copy
GUEST_ENTRY = 0x80003100             # the link script's text origin
GUEST_XFB = {"A": 0x80100000, "B": 0x81000000}
GUEST_BANDS = (0, 80, 160, 240)      # header step 4: band origins in words
GUEST_BODIES = 8                     # header step 1: two frames per pass, four passes
GUEST_ROW_WORDS = 320                # 640 samples x 2 bytes / 4
GUEST_GROUP_WORDS = 2560             # header: group g starts 2,560 words x g into a buffer
GUEST_STATUS_WRITE = 0x80000000      # the write request: a store the register file ignores
GUEST_ROW_BYTES = 1280
GUEST_FIELD_ROWS = 240
GUEST_WAIT_LIMIT = 4000000           # the bounded wait of header step 5
# Premises the comment algorithm cannot fix (spec-derived, hardware-unverified); the model asserts them.
GUEST_SETUP_RETIRED_MAX = 500        # video setup, arming and the poll register store retire fewer than this
GUEST_WRAP_SLACK = 100               # a frame body starts its SI accesses within this many retired instructions of a wrap
GUEST_FLIP_SLACK = 20                # the base-register flip follows the wrap by about this many retired instructions
GUEST_BODY_RETIRED_MAX = 20000       # one frame body (status read, four port steps, four 8 x 8 blocks) retires fewer than this
GUEST_WAIT_ITER_MIN = 3              # one pass of the bounded wait retires at least this many instructions
ORDER_LATCH = 9                      # a field-end latch sees every event at or before its tick


def _strict_pairs(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "oracle.json: duplicate key " + key)
        out[key] = value
    return out


def _refuse_constant(name):
    raise ValueError("oracle.json: non-finite constant " + name)


def _refuse_float(text):
    raise ValueError("oracle.json: float literal " + text)


def load_guest_oracle(path=None):
    """The literal oracle file, strict: duplicate keys, non-finite and float values and oversize files are refused."""
    path = Path(path) if path else ORACLE_PATH
    raw = path.read_bytes()
    require(len(raw) <= ORACLE_MAX_BYTES, "oracle.json exceeds the size cap")
    oracle = json.loads(raw.decode("utf-8"), object_pairs_hook=_strict_pairs, parse_constant=_refuse_constant,
                        parse_float=_refuse_float)
    require(isinstance(oracle, dict), "oracle.json: top level is not an object")
    return oracle


def guest_geometry(tables):
    rules = poll_rules(tables)
    half = rules["sample_ticks"] * rules["hlw_nominal"]
    return {"H": half, "F": rules["field_nominal"] * half, "K": rules["k"], "rules": rules}


def guest_palette(oracle):
    """The 32 palette words of the guest's input table from the header rule: port n owns words 8n..8n+7, indexes 0..3
    plain and 4..7 bright, Y = 0x30 + 0x30 x button + 0x10 x bright, one chroma pair per port (the pairs are literal data)."""
    words = []
    for cb, cr in oracle["chroma_pairs"]:
        for index in range(8):
            y = 0x30 + 0x30 * (index & 3) + 0x10 * (index >> 2)
            words.append((y << 24) | (cb << 16) | (y << 8) | cr)
    return words


def guest_row_offsets():
    return [GUEST_GROUP_WORDS * group for group in range(32)]


def tape_store(entry, variant):
    """The host store of one tape tuple (None for a NONE set); signed sticks map to the wire by adding 128."""
    if entry["device"] == "none":
        return None
    require(entry["device"] == "standard", "unknown tape device " + str(entry["device"]))
    store = wire_store({"buttons": entry["buttons"], "sx": entry["stick_x"], "sy": entry["stick_y"],
                        "cx": entry["c_x"], "cy": entry["c_y"], "tl": entry["trigger_l"], "tr": entry["trigger_r"]})
    for edit in variant.get("store", ()):
        store = edit(store)
    return store


def run_guest(tables, oracle, variant=None, tape=None, pads0=None, check_premises=True):
    """One run of the guest on the timed model: every body, flip and the final stop against the polls and the tape.
    Returns draws, per-latch rumble records, the displayed buffer and bodies completed at each latch, the polls each
    body reads, the samples and the kept words. variant: named wrong rules for the self-test (see guest_variants)."""
    variant = variant or {}
    tape = oracle["tape"] if tape is None else tape
    P = params(tables)
    geo = guest_geometry(tables)
    F, K = geo["F"], geo["K"]
    palette = guest_palette(oracle)
    offsets = guest_row_offsets()
    model = Model(tables)
    for port, store in enumerate(pads0 or [None] * 4):
        if store is not None:
            model.host(("pad", port, store))
    out_off = P["outbuf"][0]
    stride = variant.get("port_stride", P["outbuf"][1])
    sisr_off = P["sisr"][0]

    def access(op, off, value=0):
        ok, got = model.access(op, off, value)
        require(ok, "guest access faulted at 0x%X" % off)
        return got

    model.now = 0
    if not variant.get("no_arming"):
        for port in range(4):
            access("w32", out_off + P["outbuf"][1] * port, GUEST_ARM_WORD)
            access("w32", sisr_off, GUEST_STATUS_WRITE)
    beam = PollBeam(tables, [(GUEST_SETUP_RETIRED_MAX, "sipoll", P["sipoll"][0], GUEST_POLL_WORD)])
    wraps = [None] + [beam.field(2 * j)["start"] for j in range(1, GUEST_BODIES + 2)]   # wrap j: the start of frame j + 1
    body_ticks = [None, K * GUEST_SETUP_RETIRED_MAX] + [wraps[j - 1] + K * GUEST_WRAP_SLACK for j in range(2, GUEST_BODIES + 1)]
    if "body_tick" in variant:
        body_ticks = [None] + [variant["body_tick"](j, beam, geo) for j in range(1, GUEST_BODIES + 1)]
    flip_ticks = [None] + [wraps[j] + K * GUEST_FLIP_SLACK for j in range(1, GUEST_BODIES + 1)]
    stop_tick = wraps[GUEST_BODIES + 1] + K * GUEST_WRAP_SLACK
    polls = beam.poll_events(wraps[GUEST_BODIES + 1] + 3 * F)
    final = next(p for p in polls if p[0] > stop_tick)
    fields = final[2] + 1                                   # the first latch after the final stop is delivered
    polls = [p for p in polls if p[0] <= fields * F]
    if check_premises:
        set_ticks = [e["tick"] for e in tape]
        for j in range(1, GUEST_BODIES + 1):
            start, end = body_ticks[j], body_ticks[j] + K * GUEST_BODY_RETIRED_MAX
            require(not any(start < t <= end for t, _, _ in polls) and not any(start < t <= end for t in set_ticks),
                    "body %d overlaps a poll or a set" % j)
            require(end < wraps[j], "body %d does not end before wrap %d" % (j, j))
            require((wraps[j] - start) // (K * GUEST_WAIT_ITER_MIN) < GUEST_WAIT_LIMIT, "wait %d could time out" % j)
        require((wraps[GUEST_BODIES + 1] - stop_tick + K * GUEST_WRAP_SLACK) // (K * GUEST_WAIT_ITER_MIN) < GUEST_WAIT_LIMIT,
                "final wait could time out")
        require(all(tape[i]["tick"] <= tape[i + 1]["tick"] and tape[i]["tick"] % K == 0 for i in range(len(tape) - 1)),
                "tape is not ascending in multiples of the instruction time")
    events = []

    def add(tick, order, kind, arg):
        events.append((tick, order, len(events), kind, arg))

    for tick, en, field in polls:
        add(tick, ORDER_POLL, "poll", (en, field))
    for entry in tape:
        add(entry["tick"], ORDER_SET, "set", entry)
    for j in range(1, GUEST_BODIES + 1):
        add(body_ticks[j], ORDER_ACCESS, "body", j)
        add(flip_ticks[j], ORDER_ACCESS, "flip", j)
    add(stop_tick, ORDER_ACCESS, "stop", None)
    for serial in range(1, fields + 1):
        add(serial * F, ORDER_LATCH, "latch", serial)
    kept = [[0, 0, 0] for _ in range(4)]
    draws, rumble, displayed, completed, seen = [], [], [], [], {}
    flips = bodies = 0
    poll_log = []                                           # (tick, field) of every poll, in order
    for tick, _, _, kind, arg in sorted(events, key=lambda e: e[:3]):
        model.now = tick
        if kind == "poll":
            poll_log.append((tick, arg[1]))
            for port in range(4):
                if arg[0] >> (3 - port) & 1:
                    model.poll(port)
        elif kind == "set":
            host_set(model, arg["port"], tape_store(arg, variant))
        elif kind == "flip":
            flips += 1
        elif kind == "stop":
            for port in range(4):
                access("w32", stride * port, GUEST_ARM_WORD)
                access("w32", sisr_off, GUEST_STATUS_WRITE)
        elif kind == "latch":
            rumble.append([(model.motor[p], model.generation[p], model.change_tick[p]) for p in range(4)])
            displayed.append("B" if flips % 2 == 1 else "A")
            completed.append(bodies)
        else:                                               # a frame body: one status read, four port steps, four blocks
            j = arg
            bodies += 1
            status = access("r32", sisr_off)
            seen[j] = {}
            for port in range(4):
                if (status >> (24 - 8 * port)) & 0x20:
                    base = stride * port
                    high = access("r32", base + 4)
                    low = access("r32", base + 8)
                    kept[port] = [high, low, kept[port][2] + 1]
                    motor = 1 if low & 0x80 else 2 if low & 0x8000 else 0
                    if variant.get("swap_motor") and motor:
                        motor = 3 - motor
                    access("w32", base, GUEST_ARM_WORD + motor)
                    access("w32", sisr_off, GUEST_STATUS_WRITE)
                    seen[j][port] = (True, high >> 31)
                else:
                    seen[j][port] = (False, 0)
            for port in range(4):
                high, low = kept[port][0], kept[port][1]
                word = palette[8 * port + 4 * int(bool(low & 0x80)) + ((high >> 24) & 3)]
                draws.append({"frame": j, "port": port, "buffer": "B" if j % 2 == 1 else "A",
                              "column": GUEST_BANDS[port] + ((high >> 10) & 0x3F), "group": (high >> 3) & 0x1F,
                              "palette_word": word})
    body_poll = {}
    for j in range(1, GUEST_BODIES + 1):
        before = [p for p in poll_log if p[0] <= body_ticks[j]]
        body_poll[j] = before[-1] if before else None
    return {"fields": fields, "draws": draws, "rumble": rumble, "displayed": "".join(displayed), "completed": completed,
            "samples": [kept[p][2] for p in range(4)], "kept": [(kept[p][0], kept[p][1]) for p in range(4)],
            "seen": seen, "body_poll": body_poll, "body_ticks": body_ticks[1:], "wraps": wraps[1:],
            "stop_tick": stop_tick, "flips": flips, "poll_log": poll_log, "geometry": geo}


def final_pads(tape, variant=None):
    """The host store each port holds after the whole tape (what a reset keeps)."""
    pads = [None] * 4
    for entry in tape:
        pads[entry["port"]] = tape_store(entry, variant or {})
    return pads


def fnv1a64_runs(data, h=FNV_BASIS):
    """FNV-1a-64 continuing from state h, skipping zero runs: n zero bytes multiply the state by FNV_PRIME**n because
    XOR with 0 is the identity. Equal to the plain byte loop (the self-test compares them)."""
    for match in re.finditer(rb"\x00+|[^\x00]+", data):
        chunk = match.group(0)
        if chunk[0] == 0:
            h = (h * pow(FNV_PRIME, len(chunk), 1 << 64)) & M64
        else:
            for byte in chunk:
                h = ((h ^ byte) * FNV_PRIME) & M64
    return h


def guest_field_bytes(buffer, parity):
    """The raw bytes of one latched field: buffer rows parity, parity + 2, ... (top field rows 0, 2, 4, ...)."""
    return b"".join(bytes(buffer[(2 * i + parity) * GUEST_ROW_BYTES:(2 * i + parity + 1) * GUEST_ROW_BYTES])
                    for i in range(GUEST_FIELD_ROWS))


def guest_pixel_digest(run):
    """FNV-1a-64 over the concatenation of every latched field's raw bytes in serial order."""
    buffers = {"A": bytearray(GUEST_ROW_BYTES * 2 * GUEST_FIELD_ROWS), "B": bytearray(GUEST_ROW_BYTES * 2 * GUEST_FIELD_ROWS)}
    offsets = guest_row_offsets()
    pending = list(run["draws"])
    h, total = FNV_BASIS, 0
    for serial in range(1, run["fields"] + 1):
        while pending and pending[0]["frame"] <= run["completed"][serial - 1]:
            draw = pending.pop(0)
            buffer = buffers[draw["buffer"]]
            for line in range(8):
                start = 4 * (offsets[draw["group"]] + line * GUEST_ROW_WORDS + draw["column"])
                buffer[start:start + 32] = draw["palette_word"].to_bytes(4, "big") * 8
        field = guest_field_bytes(buffers[run["displayed"][serial - 1]], (serial - 1) % 2)
        h = fnv1a64_runs(field, h)
        total += len(field)
    return h, total


def guest_rumble_digest(run):
    """FNV-1a-64 over one record per latched field and port: motor (1 byte), generation (4 bytes little-endian)."""
    data = b"".join(bytes([motor]) + generation.to_bytes(4, "little")
                    for serial in run["rumble"] for motor, generation, _ in serial)
    return fnv1a64(data)


_GUEST = []


def guest_run():
    """The shipped run and its two digests, computed once per process."""
    if not _GUEST:
        check_rows(TABLES)
        oracle = load_guest_oracle()
        run = run_guest(TABLES, oracle)
        pixels, total = guest_pixel_digest(run)
        require(total == run["fields"] * GUEST_ROW_BYTES * GUEST_FIELD_ROWS, "field byte count")
        _GUEST.append((oracle, run, {"fields": run["fields"], "bytes": total, "fnv1a64": pixels,
                                     "rumble_fnv1a64": guest_rumble_digest(run)}))
    return _GUEST[0]


def tape_digest_line():
    digest = guest_run()[2]
    return json.dumps({"bytes": digest["bytes"], "fields": digest["fields"], "fnv1a64": "%016x" % digest["fnv1a64"],
                       "rumble_fnv1a64": "%016x" % digest["rumble_fnv1a64"]}, sort_keys=True)


def guest_timeline():
    """JSON-compatible timeline of the shipped run, derived from the header algorithm, the poll rules and the tape."""
    oracle, run, _ = guest_run()
    geo = run["geometry"]
    F, H = geo["F"], geo["H"]
    beam = PollBeam(TABLES, [(GUEST_SETUP_RETIRED_MAX, "sipoll", params(TABLES)["sipoll"][0], GUEST_POLL_WORD)])
    first_field = next(n for n in range(10) if beam.field(n)["polls"])
    field = beam.field(first_field)
    out = {"poll_halflines": [(t - field["start"]) // H for t in field["polls"]],
           "first_poll_field": first_field,
           "body_poll_fields": [run["body_poll"][j][1] for j in range(2, GUEST_BODIES + 1)],
           "wrap_ticks": run["wraps"][:GUEST_BODIES + 1],
           "displayed_buffers": run["displayed"],
           "bodies_completed": list(run["completed"]),
           "fields": run["fields"],
           "tape_set_fields": sorted({e["tick"] // F for e in oracle["tape"]}),
           "disconnect": None}
    none = [e for e in oracle["tape"] if e["device"] == "none"]
    if none:
        port = none[0]["port"]
        later = [e["tick"] for e in oracle["tape"] if e["port"] == port and e["device"] == "standard" and e["tick"] > none[0]["tick"]]
        pending = next((j for j in range(1, GUEST_BODIES + 1) if run["seen"][j][port] == (True, 1)), None)
        no_rdst = next((j for j in range(1, GUEST_BODIES + 1) if pending and j > pending and not run["seen"][j][port][0]), None)
        out["disconnect"] = {"pending_rdst": pending, "no_rdst": no_rdst,
                             "reattach_field": min(later) // F if later else None}
    return out


GUEST_PARTITION_BUDGETS = (("nominal", 4096), ("fine", 17))   # sets applied at their exact ticks (cuts at every set)
GUEST_WRONG_BUDGET = 4096                                         # the wrong split: one set left uncut lands at the end of its call


def guest_reset_summary(run, reset_run):
    """Compact derived record of a reset after the replay: the guest reruns from tick 0 against the kept pads."""
    require([d for d in reset_run["draws"] if d["frame"] == 1] == [d for d in run["draws"] if d["frame"] == 1],
            "reset frame 1 differs from the first run")
    draws = []
    for port in range(4):
        rows = {(d["column"], d["group"], d["palette_word"]) for d in reset_run["draws"] if d["port"] == port and d["frame"] >= 2}
        require(len(rows) == 1, "reset draws differ across frames 2 to 8")
        column, group, word = rows.pop()
        draws.append({"port": port, "column": column, "group": group, "palette_word": word})
    records = reset_run["rumble"]
    first = next(i for i, rec in enumerate(records, 1) if any(m or g for m, g, _ in rec))
    steady = records[first - 1]
    require(all(records[i] == steady for i in range(first - 1, len(records) - 1)), "reset rumble is not steady")
    record = lambda rec: [{"motor": m, "generation": g, "change_tick": tick} for m, g, tick in rec]
    return {"first_serial": first, "draws": draws, "steady": record(steady), "final": record(records[-1]),
            "samples": list(reset_run["samples"])}


def guest_wrong_summary(tables, oracle, run, budget=GUEST_WRONG_BUDGET):
    """The wrong split: every set is cut exactly except the one set a poll follows within one call, which is left
    uncut and so lands at the end of the call of `budget` instructions that contains its tick, after that poll.
    Returns that set, and where the run changes (ports, first latched serial of the pixels and of the rumble)."""
    K = run["geometry"]["K"]
    # The call grid restarts after every cut (as split_calls and the native drive loop do): the uncut set lands at the end
    # of the first call, counted from the previous cut, that ends at or after its instruction index.
    def call_end(cuts, index):
        retired = 0
        while True:
            retired += min(budget, min([c for c in cuts if c > retired] or [retired + budget]) - retired)
            if retired >= index:
                return retired
    ends = [K * call_end([o["tick"] // K for o in oracle["tape"] if o is not e], -(-e["tick"] // K)) for e in oracle["tape"]]
    polls = [tick for tick, _ in run["poll_log"]]
    crossing = [any(e["tick"] < tick <= end for tick in polls) for e, end in zip(oracle["tape"], ends)]
    late = [{"port": e["port"], "tick": e["tick"], "landing_tick": end}
            for e, end, cross in zip(oracle["tape"], ends, crossing) if cross]
    moved = [dict(e, tick=end if cross else e["tick"]) for e, end, cross in zip(oracle["tape"], ends, crossing)]
    wrong = run_guest(tables, oracle, tape=moved)
    ports = {a["port"] for a, b in zip(run["draws"], wrong["draws"]) if a != b}
    ports |= {p for s in range(run["fields"]) for p in range(4) if run["rumble"][s][p] != wrong["rumble"][s][p]}
    shown = lambda r, s: [(x["frame"], x["port"], x["column"], x["group"], x["palette_word"]) for x in r["draws"]
                          if x["buffer"] == r["displayed"][s - 1] and x["frame"] <= r["completed"][s - 1]]
    return {"late_sets": late, "changed_ports": sorted(ports),
            "first_serial_bytes": next((s for s in range(1, run["fields"] + 1) if shown(run, s) != shown(wrong, s)), None),
            "first_serial_rumble": next((s for s in range(1, run["fields"] + 1) if run["rumble"][s - 1] != wrong["rumble"][s - 1]), None)}


_GUEST_EXTRA = []


def guest_extras():
    """The reset summary, the partitions (with the derived wrong-split effect) and the call counts, once per process."""
    if not _GUEST_EXTRA:
        oracle, run, _ = guest_run()
        reset_run = run_guest(TABLES, oracle, tape=[], pads0=final_pads(oracle["tape"]))
        wrong = guest_wrong_summary(TABLES, oracle, run)
        require(len(wrong["late_sets"]) == 1 and len(wrong["changed_ports"]) == 1, "the wrong split must move exactly one set across a poll")
        late = wrong["late_sets"][0]
        partitions = [{"name": name, "budget": budget, "cut_at_sets": True} for name, budget in GUEST_PARTITION_BUDGETS]
        partitions.append({"name": "mixed", "seed": SPLIT_SEED, "max_budget": MAX_BUDGET, "cut_at_sets": True})
        partitions.append({"name": "wrong", "budget": GUEST_WRONG_BUDGET, "cut_at_sets": "all_but_late_set", "late_set_port": late["port"],
                           "late_set_tick": late["tick"], "landing_tick": late["landing_tick"],
                           "changed_port": wrong["changed_ports"][0], "first_changed_serial_bytes": wrong["first_serial_bytes"],
                           "first_changed_serial_rumble": wrong["first_serial_rumble"]})
        K, F = run["geometry"]["K"], run["geometry"]["F"]
        end, cuts = run["fields"] * F // K, [e["tick"] // K for e in oracle["tape"]]
        calls = {"nominal": split_calls(cuts, end, budget=4096), "fine": split_calls(cuts, end, budget=17),
                 "mixed": split_calls(cuts, end, seed=SPLIT_SEED), "wrong": split_calls([c for c in cuts if c != late["tick"] // K], end, budget=GUEST_WRONG_BUDGET)}
        _GUEST_EXTRA.append({"reset": guest_reset_summary(run, reset_run), "partitions": partitions, "calls": calls})
    return _GUEST_EXTRA[0]


def guest_variants():
    """The six named wrong guest rules (run on a copy of the model; each must change a draw or a rumble record)."""
    def swap_xy(store):
        return dict(store, sx=store["sy"], sy=store["sx"])

    def swap_trigger_click(store):
        buttons = store["buttons"]
        return dict(store, buttons=(buttons & ~0x60) | (0x20 if store["tr"] & 0x80 else 0) | (0x40 if store["tl"] & 0x80 else 0),
                    tl=0xFF if buttons & 0x40 else 0, tr=0xFF if buttons & 0x20 else 0)

    def body_reads_first_poll(j, beam, geo):               # body j reads the half-line 15 poll of field 2j-3
        if j == 1:
            return geo["K"] * GUEST_SETUP_RETIRED_MAX
        return beam.field(2 * j - 3)["polls"][0] + geo["K"] * GUEST_WRAP_SLACK

    return [("variant_body_reads_first_poll", {"body_tick": body_reads_first_poll}),
            ("variant_trigger_click_swapped", {"store": (swap_trigger_click,)}),
            ("variant_rumble_polarity_swapped", {"swap_motor": True}),
            ("variant_port_stride_wrong", {"port_stride": 0x10}),
            ("variant_stick_xy_swapped", {"store": (swap_xy,)}),
            ("variant_no_arming", {"no_arming": True})]


def guest_variant_caught(variant):
    """Why a wrong guest rule is noticed (a changed draw or rumble record), or None when it passes unnoticed."""
    oracle, run, _ = guest_run()
    try:
        other = run_guest(TABLES, oracle, variant=variant, check_premises=False)
    except (ValueError, IndexError, KeyError):
        return "the model refuses to run"
    if other["draws"] != run["draws"]:
        return "a block draw changes"
    if other["rumble"] != run["rumble"]:
        return "a rumble record changes"
    return None


def guest_oracle_problems(oracle, run, extras=None):
    """Every literal table of the oracle file that differs from the model's derivation (empty when they agree)."""
    problems = []
    palette, offsets = guest_palette(oracle), guest_row_offsets()
    if oracle.get("palette_words") != palette:
        problems.append("palette_words differ from the header rule")
    if oracle.get("row_offsets") != offsets:
        problems.append("row_offsets differ from 2560 x group")
    for key, value in (("poll_word", GUEST_POLL_WORD), ("arm_word", GUEST_ARM_WORD), ("entry", GUEST_ENTRY),
                       ("xfb_a", GUEST_XFB["A"]), ("xfb_b", GUEST_XFB["B"]), ("row_words", GUEST_ROW_WORDS),
                       ("stride_bytes", GUEST_ROW_BYTES), ("group_words", GUEST_GROUP_WORDS),
                       ("frames", GUEST_BODIES), ("waits", GUEST_BODIES + 1), ("fields", run["fields"]),
                       ("field_bytes", GUEST_ROW_BYTES * GUEST_FIELD_ROWS), ("band_origins", list(GUEST_BANDS)),
                       ("field_ticks", run["geometry"]["F"]), ("halfline_ticks", run["geometry"]["H"]),
                       ("poll_halflines", [15, 507])):
        if oracle.get(key) != value:
            problems.append("%s: literal %r, derived %r" % (key, oracle.get(key), value))
    if oracle.get("displayed_buffers") != run["displayed"]:
        problems.append("displayed_buffers differ")
    if oracle.get("bodies_completed") != run["completed"]:
        problems.append("bodies_completed differ")
    if oracle.get("draws") != run["draws"]:
        literal = oracle.get("draws") or []
        index = next((i for i in range(min(len(literal), len(run["draws"]))) if literal[i] != run["draws"][i]), min(len(literal), len(run["draws"])))
        problems.append("draws differ at index %d: literal %r, derived %r" % (
            index, literal[index] if index < len(literal) else None, run["draws"][index] if index < len(run["draws"]) else None))
    expected = [[{"motor": m, "generation": g, "change_tick": t} for m, g, t in serial] for serial in run["rumble"]]
    if oracle.get("rumble") != expected:
        literal = oracle.get("rumble") or []
        index = next((i for i in range(min(len(literal), len(expected))) if literal[i] != expected[i]), min(len(literal), len(expected)))
        problems.append("rumble differs at serial %d" % (index + 1))
    mailbox = {"frames": GUEST_BODIES, "timeout": 0, "samples": run["samples"]}
    if oracle.get("mailbox") != mailbox:
        problems.append("mailbox: literal %r, derived %r" % (oracle.get("mailbox"), mailbox))
    if extras is not None:
        last = {}
        for entry in oracle["tape"]:
            last[entry["port"]] = entry
        reset = oracle.get("reset") or {}
        derived = dict(extras["reset"], kept_pads=[last[p] for p in range(4)])
        for key in sorted(derived):
            if reset.get(key) != derived[key]:
                problems.append("reset.%s: literal %r, derived %r" % (key, reset.get(key), derived[key]))
        if oracle.get("partitions") != extras["partitions"]:
            problems.append("partitions: literal %r, derived %r" % (oracle.get("partitions"), extras["partitions"]))
    return problems


def derive_guest(d, tables):
    g = "si_guest_api.c"
    P = params(tables)
    oracle, run, digest = guest_run()
    geo = run["geometry"]
    d.add(g, "guest_poll_word", GUEST_POLL_WORD)
    d.add(g, "guest_arm_word", GUEST_ARM_WORD)
    d.add(g, "guest_entry", GUEST_ENTRY)
    d.add(g, "guest_xfb_a", GUEST_XFB["A"])
    d.add(g, "guest_xfb_b", GUEST_XFB["B"])
    d.add(g, "guest_row_words", GUEST_ROW_WORDS, "dec")
    d.add(g, "guest_group_words", GUEST_GROUP_WORDS, "dec")
    d.add(g, "guest_field_ticks", geo["F"], "dec")
    d.add(g, "guest_halfline_ticks", geo["H"], "dec")
    d.add(g, "guest_frames", GUEST_BODIES, "dec")
    d.add(g, "guest_waits", GUEST_BODIES + 1, "dec")
    d.add(g, "guest_fields", digest["fields"], "dec")
    d.add(g, "guest_bytes", digest["bytes"], "dec")
    d.add(g, "guest_field_bytes", GUEST_ROW_BYTES * GUEST_FIELD_ROWS, "dec")
    d.add(g, "guest_fnv1a64", digest["fnv1a64"], "w64")
    d.add(g, "guest_rumble_fnv1a64", digest["rumble_fnv1a64"], "w64")
    for port, band in enumerate(GUEST_BANDS):
        d.add(g, "guest_band_%d" % port, band, "dec")
    for index, word in enumerate(guest_palette(oracle)):
        d.add(g, "guest_palette_%02d" % index, word)
    for group, offset in enumerate(guest_row_offsets()):
        d.add(g, "guest_row_offset_%02d" % group, offset, "dec")
    for k, entry in enumerate(oracle["tape"]):
        store = tape_store(entry, {}) or {"buttons": 0, "sx": 0, "sy": 0, "cx": 0, "cy": 0, "tl": 0, "tr": 0}
        prefix = "guest_tape_%02d_" % k
        d.add(g, prefix + "tick", entry["tick"], "dec")
        d.add(g, prefix + "port", entry["port"], "dec")
        d.add(g, prefix + "device", 1 if entry["device"] == "standard" else 0, "dec")
        d.add(g, prefix + "buttons", store["buttons"])
        for name in ("sx", "sy", "cx", "cy", "tl", "tr"):
            d.add(g, prefix + name, store[name], "dec")
    for draw in run["draws"]:
        prefix = "guest_draw_%d_%d_" % (draw["frame"], draw["port"])
        d.add(g, prefix + "column", draw["column"], "dec")
        d.add(g, prefix + "group", draw["group"], "dec")
        d.add(g, prefix + "word", draw["palette_word"])
    for serial, records in enumerate(run["rumble"], 1):
        for port, (motor, generation, tick) in enumerate(records):
            prefix = "guest_rumble_%02d_%d_" % (serial, port)
            d.add(g, prefix + "motor", motor, "dec")
            d.add(g, prefix + "generation", generation, "dec")
            d.add(g, prefix + "change_tick", tick, "dec")
    for serial in range(1, run["fields"] + 1):
        d.add(g, "guest_displayed_%02d" % serial, 1 if run["displayed"][serial - 1] == "B" else 0, "dec")
        d.add(g, "guest_completed_%02d" % serial, run["completed"][serial - 1], "dec")
    d.add(g, "guest_mailbox_frames", GUEST_BODIES, "dec")
    for port, count in enumerate(run["samples"]):
        d.add(g, "guest_mailbox_samples_%d" % port, count, "dec")
    out = lambda ch: P["outbuf"][0] + P["outbuf"][1] * ch
    d.add_vector(g, tables, "guest_arm_poll", [([], [("w", out(c), GUEST_ARM_WORD) for c in range(4)]
                                                   + [("w", P["sipoll"][0], GUEST_POLL_WORD), ("r", P["sipoll"][0], "sipoll"),
                                                      ("r", out(0), "outbuf0"), ("r", out(3), "outbuf3")])])
    derive_guest_extra(d, tables, oracle, run)


def derive_guest_extra(d, tables, oracle, run):
    g = "si_guest_api.c"
    extras = guest_extras()
    reset = extras["reset"]
    d.add(g, "guest_reset_first_serial", reset["first_serial"], "dec")
    for port in range(4):
        draw, steady, final = reset["draws"][port], reset["steady"][port], reset["final"][port]
        d.add(g, "guest_reset_draw_%d_column" % port, draw["column"], "dec")
        d.add(g, "guest_reset_draw_%d_group" % port, draw["group"], "dec")
        d.add(g, "guest_reset_draw_%d_word" % port, draw["palette_word"])
        for label, record in (("steady", steady), ("final", final)):
            d.add(g, "guest_reset_%d_%s_motor" % (port, label), record["motor"], "dec")
            d.add(g, "guest_reset_%d_%s_generation" % (port, label), record["generation"], "dec")
            d.add(g, "guest_reset_%d_%s_change_tick" % (port, label), record["change_tick"], "dec")
        d.add(g, "guest_reset_samples_%d" % port, reset["samples"][port], "dec")
    for part in extras["partitions"]:
        name = part["name"]
        d.add(g, "guest_partition_%s_budget" % name, part.get("budget", part.get("max_budget")), "dec")
        d.add(g, "guest_partition_%s_calls" % name, extras["calls"][name], "dec")
    d.add(g, "guest_partition_mixed_seed", SPLIT_SEED)
    wrong = extras["partitions"][-1]
    d.add(g, "guest_wrong_set_port", wrong["late_set_port"], "dec")
    d.add(g, "guest_wrong_set_tick", wrong["late_set_tick"], "dec")
    d.add(g, "guest_wrong_landing_tick", wrong["landing_tick"], "dec")
    d.add(g, "guest_wrong_changed_port", wrong["changed_port"], "dec")
    d.add(g, "guest_wrong_first_serial_bytes", wrong["first_changed_serial_bytes"], "dec")
    d.add(g, "guest_wrong_first_serial_rumble", wrong["first_changed_serial_rumble"], "dec")


class Derived:
    def __init__(self):
        self.tags = {group: {} for group in GROUPS}
        self.vectors = {group: {} for group in GROUPS}

    def add(self, group, tag, value, kind="w32"):
        require(re.fullmatch(r"[a-z0-9_]+", tag) is not None, "bad tag id " + tag)
        require(tag not in self.tags[group], "duplicate tag " + tag)
        self.tags[group][tag] = (value, kind)

    def add_vector(self, group, tables, name, plan):
        vec = build_vector(tables, plan, name)
        self.vectors[group][name] = vec
        for label, value in vec["trace"]:
            self.add(group, "%s_%s" % (name, label), value)
        for i, count in enumerate(vec["seg_words"]):
            self.add(group, "%s_seg%d_words" % (name, i), count, "dec")
        self.add(group, "%s_words" % name, len(vec["words"]), "dec")


def derive(tables, guest=True):
    d = Derived()
    P = params(tables)
    static_tags_api(d, tables, P)
    for name, plan in vectors_api(tables).items():
        d.add_vector("si_api.c", tables, name, plan)
    g = "si_transfer_api.c"
    d.add(g, "si_base", P["base"])
    d.add(g, "trace_base_addr", TRACE_BASE)
    d.add(g, "poison_word", POISON)
    for value in (0, 1, 2, 3, 4, 255):
        d.add(g, "motor_decode_v%d" % value, Model(tables).decode_motor(value), "dec")
    for name, plan in vectors_transfer(tables).items():
        d.add_vector(g, tables, name, plan)
    d.add(g, "id_word_port0", d.vectors[g]["id_clean"]["trace"][0][1])
    fuzz = run_fuzz(tables)
    d.add(g, "si_fuzz_seed", FUZZ_SEED)
    d.add(g, "si_fuzz_programs", FUZZ_PROGRAMS, "dec")
    d.add(g, "si_fuzz_max_accesses", FUZZ_MAX_ACCESSES, "dec")
    d.add(g, "si_fuzz_digest", fuzz["digest"], "w64")
    for key in ("faults", "norep", "unrun", "locks", "rdst", "tstart"):
        d.add(g, "si_fuzz_" + key, fuzz[key], "dec")
    derive_pad(d, tables)
    if guest:
        derive_guest(d, tables)
    return d


_CACHE = []


def derived():
    if not _CACHE:
        check_rows(TABLES)
        _CACHE.append(derive(TABLES))
    return _CACHE[0]


def literal(value, kind):
    if kind == "dec":
        return "%d" % value
    if kind == "w64":
        return "UINT64_C(0x%016X)" % value
    return "UINT32_C(0x%08X)" % value


def all_tags(group):
    return {tag: value for tag, (value, _) in derived().tags[group].items()}


def row_text(vec):
    pre = "; ".join("%s" % (",".join(str(x if not isinstance(x, dict) else "store") for x in op),) for seg in vec["pre"] for op in seg)
    body = ", ".join("0x%08X" % w for w in vec["words"])
    return '/* pre: %s; segments: %s */\n{ "%s", { %s } },' % (pre or "none", ",".join(map(str, vec["seg_words"])), vec["name"], body)


# --- comparison with the C test ----------------------------------------------------------------

TAG = re.compile(r"(?P<lit>UINT(?:32|64)_C\(\s*(?:0[xX][0-9A-Fa-f]+|[0-9]+)\s*\)|0[xX][0-9A-Fa-f]+[uUlL]*"
                 r"|[0-9]+[uUlL]*)\s*/\*\s*ref:(?P<id>[A-Za-z0-9_.]+)\s*\*/")
ROW = re.compile(r'\{\s*"(?P<name>[a-z0-9_]+)"\s*,\s*\{(?P<words>[^{}]*)\}')


def parse_literal(text):
    text = text.strip()
    if text.startswith("UINT"):
        text = text[text.index("(") + 1:text.rindex(")")]
    return int(text.rstrip("uUlL").strip(), 0)


def c_tags(text):
    found = {}
    for match in TAG.finditer(text):
        found.setdefault(match.group("id"), []).append(parse_literal(match.group("lit")))
    return found


def c_rows(text):
    rows = {}
    for match in ROW.finditer(text):
        rows.setdefault(match.group("name"), []).append(
            [parse_literal(word) for word in match.group("words").split(",") if word.strip()])
    return rows


def check_text(text, group, tags=None, vectors=None):
    """Return (problems, vector_count, tag_count). problems are SI_REF_* lines."""
    d = derived()
    expected = tags if tags is not None else all_tags(group)
    vecs = vectors if vectors is not None else d.vectors[group]
    found = c_tags(text)
    problems = []
    for key in sorted(expected):
        if key not in found:
            problems.append("SI_REF_MISSING " + key)
        elif len(found[key]) != 1 or found[key][0] != expected[key]:
            problems.append("SI_REF_MISMATCH %s expected=%r found=%r" % (key, expected[key], found[key]))
    for key in sorted(set(found) - set(expected)):
        problems.append("SI_REF_UNKNOWN " + key)
    rows = c_rows(text)
    for name in sorted(vecs):
        if name not in rows:
            problems.append("SI_REF_MISSING row:" + name)
        elif len(rows[name]) != 1 or rows[name][0] != vecs[name]["words"]:
            problems.append("SI_REF_MISMATCH row:%s expected_words=%d found_words=%s" % (
                name, len(vecs[name]["words"]), [len(r) for r in rows[name]]))
    for name in sorted(set(rows) - set(vecs)):
        problems.append("SI_REF_UNKNOWN row:" + name)
    return problems, len(vecs), len(expected)


def synthetic_text(group):
    d = derived()
    lines = []
    for index, (tag, (value, kind)) in enumerate(sorted(d.tags[group].items())):
        lines.append("static const unsigned long v%d = %s /* ref:%s */;" % (index, literal(value, kind), tag))
    for name in sorted(d.vectors[group]):
        lines.append(row_text(d.vectors[group][name]).split("\n", 1)[1])
    return "\n".join(lines) + "\n"


def resolve_group(path, as_name):
    group = as_name or Path(path).name
    require(group in GROUPS, "--as/file name must be one of " + ", ".join(GROUPS))
    return group


def check_file(path, as_name=None):
    group = resolve_group(path, as_name)
    problems, vectors, count = check_text(Path(path).read_text(), group)
    for line in problems:
        print(line)
    if problems:
        return 1
    print("SI_REF_PASS vectors=%d tags=%d" % (vectors, count))
    return 0


# --- known answers: independently stated facts the derivation must reproduce -------------------------

def trace_value(d, group, vector, label):
    return dict(d.vectors[group][vector]["trace"])[label]


def known_answers(d=None):
    d = d or derived()
    a, t = "si_api.c", "si_transfer_api.c"
    answers = []
    answers.append(("the standard pad ID word is 0x09000000", d.tags[t]["id_word_port0"][0] == 0x09 << 24))
    answers.append(("writing all ones to OUTBUF 0 reads 0x00FFFFFF", trace_value(d, a, "rw_ones", "outbuf0") == 0x00FFFFFF))
    answers.append(("writing all ones to SIPOLL reads 0x03FFFFFF", trace_value(d, a, "rw_ones", "sipoll") == 0x03FFFFFF))
    answers.append(("writing all ones to SIEXILK reads only bit 31", trace_value(d, a, "rw_ones", "siexilk") == 0x80000000))
    answers.append(("NOREP of channel 2 is bit 11 of SISR: 0x00000800", 1 << (24 - 8 * 2 + 3) == 0x800))
    answers.append(("NOREP set on ports 1 and 2 reads bits 19 and 11: 0x00080800",
                    trace_value(d, a, "sisr_w1c", "norep_set") == (1 << 19) | (1 << 11)))
    answers.append(("a transfer word for channel 2, 3 out, 8 in with TCINT and TSTART is 0x80030805",
                    csr_word(2, 3, 8) == 0x80030805))
    answers.append(("the stored SICOMCSR mask is 0x487F7F06 and reads back through the fields",
                    trace_value(d, a, "comcsr_fields", "after_mask") == 0x487F7F06))
    answers.append(("poll of pad 0 (buttons 0x0101, sticks 0x10 0x20) puts 0x01811020 in INBUFH",
                    trace_value(d, t, "lock_rdst", "p0_inh") == (0x01 << 24) | (0x81 << 16) | (0x10 << 8) | 0x20))
    answers.append(("the same poll puts C-stick 0x30 0x40 and triggers 0x50 0x60 in INBUFL",
                    trace_value(d, t, "lock_rdst", "p0_inl_old") == 0x30405060))
    answers.append(("an all-buttons pad with sticks 0xFF and 0x00 reads 0x1FFFFF00 in the high word by hand",
                    (0x1F << 24) | (0xFF << 16) | (0xFF << 8) | 0x00 == 0x1FFFFF00 and (0x1F7F >> 8) & 0x1F == 0x1F
                    and (0x1F7F & 0x7F) | 0x80 == 0xFF))
    answers.append(("lis 3,0xCC00 is 0x3C60CC00 and ori 3,3,0x6400 is 0x60636400",
                    lis(3, 0xCC00) == 0x3C60CC00 and ori(3, 3, 0x6400) == 0x60636400))
    answers.append(("stw 4,0x30(3) is 0x90830030 and lwz 5,0x38(3) is 0x80A30038",
                    stw(4, 0x30, 3) == 0x90830030 and lwz(5, 0x38, 3) == 0x80A30038))
    answers.append(("a disconnected transfer leaves TCINT and COMERR: 0xA0000000 plus fields 0x00010304",
                    trace_value(d, t, "disconnected", "p2_csr") == 0xA0000000 | (1 << 16) | (3 << 8) | (2 << 1)))
    answers.append(("the matrix has 65 offsets of which 48 reach a register",
                    d.tags[a]["matrix_offsets"][0] == 65 and d.tags[a]["matrix_load_ok"][0] == 48))
    answers.append(("FNV-1a-64 of the empty input is the offset basis and of 'a' is 0xaf63dc4c8601ec8c",
                    fnv1a64(b"") == 0xCBF29CE484222325 and fnv1a64(b"a") == 0xAF63DC4C8601EC8C))
    answers.append(("xorshift32 from 1 steps to 270369", Rng(1).next() == 270369))
    answers.append(("motor value 3 decodes to stop and 2 stays distinct",
                    d.tags[t]["motor_decode_v3"][0] == 0 and d.tags[t]["motor_decode_v2"][0] == 2))
    answers.append(("capabilities add 16 to the video profile: 7719 + 16 = 7735",
                    d.tags[a]["caps_vi"][0] + 16 == d.tags[a]["caps_si"][0] == 7735))
    pd = d.tags["pad_api.c"]
    answers.append(("15 half-lines of 36 x 429 ticks is 15 x 15444 = 231660 ticks",
                    15 * 36 * 429 == 15 * 15444 == 231660 and pd["poll_first_ticks_nominal"][0] == 231660))
    answers.append(("a nominal field is 525 x 15444 = 8108100 ticks",
                    525 * 15444 == 8108100 and pd["nom_field_ticks"][0] == 8108100))
    answers.append(("the first poll of field 1 is 8108100 + 231660 = 8339760 ticks",
                    8108100 + 231660 == 8339760 and pd["nom_p1_tick"][0] == 8339760))
    answers.append(("the second poll of field 1 is 8108100 + 507 x 15444 = 15938208 ticks",
                    8108100 + 507 * 15444 == 15938208 and pd["nom_p2_tick"][0] == 15938208))
    answers.append(("0x00F602F0 decodes to X 246, Y 2, EN 0xF and VBCPY 0, a step of 492 half-lines",
                    (0x00F602F0 >> 16) & 0x3FF == 246 and (0x00F602F0 >> 8) & 0xFF == 2 and (0x00F602F0 >> 4) & 0xF == 0xF
                    and 0x00F602F0 & 0xF == 0 and 2 * 246 == 492 and 15 + 492 == 507))
    answers.append(("at half-line width 342 a half-line is 12312 ticks: first poll 15 x 12312 = 184680 after the field start",
                    36 * 342 == 12312 and 15 * 12312 == 184680 and pd["poll_tph_hlw342"][0] == 12312
                    and pd["poll_first_ticks_hlw342"][0] == 184680))
    answers.append(("a width written in field 0 first polls at 8108100 + 184680 = 8292780",
                    8108100 + 184680 == 8292780 and pd["rep_p1_tick"][0] == 8292780))
    answers.append(("the second poll at width 342 is 8108100 + 507 x 12312 = 14350284",
                    8108100 + 507 * 12312 == 14350284 and pd["rep_p2_tick"][0] == 14350284))
    answers.append(("field 2 at width 342 starts at 8108100 + 525 x 12312 = 14571900",
                    8108100 + 525 * 12312 == 14571900 and pd["rep_field2_tick"][0] == 14571900))
    answers.append(("X = 0, 1 and 6 clamp to the schedule of X = 7 (14 half-lines) and X = 8 does not (16)",
                    all(pd["x%d_same_as_x7" % x][0] == 1 for x in (0, 1, 6)) and pd["x7_step_halflines"][0] == 14
                    and pd["x8_step_halflines"][0] == 16 and pd["x0_step_halflines"][0] == 2 * 7))
    answers.append(("a field of 15 half-lines polls nothing and one of 16 polls once at half-line 15",
                    pd["short15_halflines"][0] == 15 and pd["short15_polls"][0] == 0
                    and pd["short16_halflines"][0] == 16 and pd["short16_polls"][0] == 1))
    answers.append(("a set one instruction before a poll is seen by it, a set at the poll tick only by the next poll",
                    pd["smp_m3_p1_inbufh"][0] == 0x1080AA55 and pd["smp_0_p1_inbufh"][0] == 0x01811020
                    and pd["smp_0_p2_inbufh"][0] == 0x1080AA55 and pd["smp_p3_p1_inbufh"][0] == 0x01811020))
    answers.append(("the first poll sets run on port 0 with generation 1 at the poll tick, byte 3 later stops it",
                    (pd["rumble_poll_p1_port0_level"][0], pd["rumble_poll_p1_port0_generation"][0],
                     pd["rumble_poll_p1_port0_change_tick"][0]) == (1, 1, 8339760)
                    and pd["rumble_poll_f2p1_port0_level"][0] == 0 and pd["rumble_poll_f2p1_port0_generation"][0] == 2))
    answers.append(("a signed stick value maps to the wire by adding 128: -128 to 0 and 127 to 255",
                    -128 + 128 == 0 and 127 + 128 == 255 and pd["wire_of_m128"][0] == 0 and pd["wire_of_127"][0] == 255
                    and pd["wire_of_m1"][0] == 0x7F and pd["wire_of_0"][0] == 0x80))
    answers.append(("the API pads reproduce the four Phase 16 host stores byte for byte",
                    [wire_store(p) for p in API_PADS] == STORES))
    answers.append(("the left click is 0x0040, the right click 0x0020 and the twelve buttons add up to 0x1F7F",
                    pd["pad_btn_l_click"][0] == 0x40 and pd["pad_btn_r_click"][0] == 0x20
                    and sum(pd["pad_btn_" + n][0] for n in ("left", "right", "down", "up", "z", "r_click", "l_click",
                                                              "a", "b", "x", "y", "start")) == 0x1F7F == pd["pad_button_mask"][0]))
    answers.append(("mtctr 8 is 0x7D0903A6, bdnz to itself is 0x42000000 and sth 4,6(7) is 0xB0870006",
                    mtctr(8) == 0x7D0903A6 and BDNZ_SELF == 0x42000000 and sth(4, 6, 7) == 0xB0870006))
    answers.append(("a pad poll with the set one instruction early reads the new store, the shifted set reads the old one",
                    pd["wrong_split_expected_inbufh"][0] == 0x1080AA55 and pd["wrong_split_shifted_inbufh"][0] == 0x01811020
                    and pd["wrong_split_expected_set_tick"][0] + 3 == pd["wrong_split_poll_tick"][0] == 8339760))
    answers.append(("100 instructions in calls of 17 take ceil(100 / 17) = 6 calls; a cut at 40 makes 3 + 4 = 7",
                    split_calls([], 100, budget=17) == 6 and split_calls([40], 100, budget=17) == 7
                    and -(-40 // 17) + -(-60 // 17) == 3 + 4))
    answers.append(("the first TSTART store is instruction 11 (6 prologue words, 3 for the SIBUF store, 2 to build the word), tick 33",
                    6 + 3 + 2 == 11 and 3 * 11 == 33 and pd["rumble_tstart_a_change_tick"][0] == 33))
    gt = d.tags["si_guest_api.c"]
    if gt:
        answers.append(("the guest poll word is X 246, Y 2, EN 0xF: 0x00F602F0, and its entry is the link origin 0x80003100",
                        gt["guest_poll_word"][0] == (246 << 16) | (2 << 8) | (0xF << 4) == 0x00F602F0
                        and gt["guest_entry"][0] == 0x80003100))
        answers.append(("the arming word is command 0x40, mode 3, motor 0: 0x00400300",
                        gt["guest_arm_word"][0] == (0x40 << 16) | (3 << 8) == 0x00400300))
        answers.append(("a neutral pad reads 0x00808080: block column 32 and row group 16, drawn by body 2 of port 0",
                        (0x00808080 >> 10) & 0x3F == 32 and (0x00808080 >> 3) & 0x1F == 16
                        and gt["guest_draw_2_0_column"][0] == 32 and gt["guest_draw_2_0_group"][0] == 16))
        answers.append(("body 1 sees no poll: it draws the zero-state block at each band origin, group 0, palette word 8n",
                        all(gt["guest_draw_1_%d_column" % n][0] == (0, 80, 160, 240)[n] and gt["guest_draw_1_%d_group" % n][0] == 0
                            and gt["guest_draw_1_%d_word" % n][0] == gt["guest_palette_%02d" % (8 * n)][0] for n in range(4))))
        answers.append(("nine waits of two fields reach the 19th latch: 19 x 307200 = 5836800 bytes and 2 x 8108100 = 16216200",
                        gt["guest_fields"][0] == 19 and gt["guest_bytes"][0] == 19 * 307200 == 5836800
                        and 2 * 8108100 == 16216200 and gt["guest_field_ticks"][0] == 8108100))
        answers.append(("skipping zero runs gives the byte loop: 3 zero bytes then 'a' and a lone zero both agree",
                        fnv1a64_runs(b"\0\0\0a") == fnv1a64(b"\0\0\0a") and fnv1a64_runs(b"\0") == fnv1a64(b"\0")
                        and fnv1a64_runs(b"") == FNV_BASIS))
    return answers


def table_edit(rid, field, value):
    def edit(tables):
        find(tables["T9"], rid)[field] = value
    return edit


def beam_sipoll_at_poll():
    """A beam that reads SIPOLL when the first poll would fire instead of at the field start."""
    base = PollBeam

    class Beam(base):
        def latch(self, start, parity):
            f = super().latch(start, parity)
            at = start + self.r["first"] * f["tph"]
            sipoll = 0
            for index, kind, _, value in self.stores:
                if self.r["k"] * index >= at:
                    break
                if kind == "sipoll":
                    sipoll = value & self.sipoll_mask
            x, en = (sipoll >> 16) & 0x3FF, (sipoll >> 4) & 0xF
            step = self.r["x_cadence"] * max(x, self.r["x_floor"])
            polls, offset = [], self.r["first"]
            while en and offset <= f["length"] - 1:
                polls.append(start + offset * f["tph"])
                offset += step
            f.update(sipoll=sipoll, x=x, en=en, step=step, polls=polls)
            return f
    return Beam


def model_variants():
    """The five named wrong rules of the poll model: (name, table edit, module globals to patch)."""
    variant_first_poll_14 = table_edit("poll_start_offset", "halflines", 14)      # first poll at 14 half-lines
    variant_step_x = table_edit("poll_x_cadence", "halflines_per_x", 1)           # step X instead of 2X
    variant_clamp_6 = table_edit("poll_x_floor", "value", 6)                      # clamp to 6
    variant_sipoll_at_poll = {"PollBeam": beam_sipoll_at_poll()}                  # SIPOLL read at poll time
    variant_set_seen_at_tick = {"ORDER_SET": -1}                                  # a set at the poll tick seen by that poll
    return [("variant_first_poll_14", variant_first_poll_14, {}),
            ("variant_step_x", variant_step_x, {}),
            ("variant_clamp_6", variant_clamp_6, {}),
            ("variant_sipoll_at_poll", None, variant_sipoll_at_poll),
            ("variant_set_seen_at_tick", None, variant_set_seen_at_tick)]


def run_variant(edit, patches):
    """Derive the model under one wrong rule. Returns why it was caught, or None when it passes unnoticed."""
    tables = json.loads(json.dumps(TABLES))
    if edit:
        edit(tables)
    saved = {key: globals()[key] for key in patches}
    globals().update(patches)
    try:
        try:
            changed = derive(tables, guest=False)
        except (ValueError, IndexError, KeyError):
            return "the model refuses to derive"
        if not all(passed for _, passed in known_answers(changed)):
            return "a known answer fails"
        if changed.tags["pad_api.c"] != derived().tags["pad_api.c"]:
            return "a tag changes"
        return None
    finally:
        globals().update(saved)


def mutate_word(text, pattern_text):
    """Change the first word of the first row (used by the row controls)."""
    row = ROW.search(text)
    first = re.search(r"0[xX][0-9A-Fa-f]+", row.group("words"))
    start = row.start("words") + first.start()
    changed = "0x%08X" % (int(first.group(0), 16) ^ 1)
    return text[:start] + changed + text[start + len(first.group(0)):]


def self_test():
    problems = check_imports(Path(__file__).read_text())
    if problems:
        print("SI_REF_FAIL: own source fails the import gate: " + problems[0], file=sys.stderr)
        return 1
    check_rows(TABLES)
    answers = known_answers()
    for reason, passed in answers:
        if not passed:
            print("SI_REF_FAIL: known answer: " + reason, file=sys.stderr)
            return 1
    cases = 1
    fuzz = run_fuzz(TABLES)
    if run_fuzz(TABLES) != fuzz or not all(fuzz[k] for k in ("faults", "norep", "unrun", "locks", "rdst", "tstart")):
        print("SI_REF_FAIL: the fuzz stream is not deterministic or leaves a counter at zero: %r" % fuzz, file=sys.stderr)
        return 1
    cases += 1
    d = derived()
    with tempfile.TemporaryDirectory(prefix="si-reference-selftest-") as directory:
        def expect_problem(group, mutated, expect, name=None):
            nonlocal cases
            copy = Path(directory) / (name or group)
            copy.write_text(mutated)
            found, _, _ = check_text(copy.read_text(), group)
            if not any(line.startswith(expect) for line in found):
                print("SI_REF_FAIL: mutation not caught: " + expect, file=sys.stderr)
                raise SystemExit(1)
            cases += 1

        for group in GROUPS:
            text = synthetic_text(group)
            found, _, _ = check_text(text, group)
            if found:
                print("SI_REF_FAIL: baseline does not pass for %s: %s" % (group, found[0]), file=sys.stderr)
                return 1
            cases += 1
        group = "si_transfer_api.c"
        text = synthetic_text(group)
        first = TAG.search(text)
        name = first.group("id")
        expect_problem(group, text[:first.start("lit")] + "UINT32_C(0x00000001)" + text[first.end("lit"):], "SI_REF_MISMATCH " + name)
        expect_problem(group, text.replace("ref:" + name, "ref:zz_missing", 1), "SI_REF_MISSING " + name)
        expect_problem(group, text.replace("ref:" + name, "ref:zz_missing", 1), "SI_REF_UNKNOWN zz_missing")
        expect_problem(group, text + "\nstatic const unsigned long x = " + first.group(0) + ";\n", "SI_REF_MISMATCH " + name)
        expect_problem(group, mutate_word(text, None), "SI_REF_MISMATCH row:")
        dropped = re.sub(r'^\{ "cmd_id", \{[^}]*\} \},\n', "", text, count=1, flags=re.M)
        require(dropped != text, "control: row not found")
        expect_problem(group, dropped, "SI_REF_MISSING row:cmd_id")
        expect_problem(group, text + '{ "zz_row", { 0x00000000 } },\n', "SI_REF_UNKNOWN row:zz_row")
        # a renamed temp copy is checked under --as
        copy = Path(directory) / "draft_copy.c"
        copy.write_text(synthetic_text("si_api.c"))
        good, _, _ = check_text(copy.read_text(), resolve_group(str(copy), "si_api.c"))
        bad, _, _ = check_text(copy.read_text(), resolve_group(str(copy), "si_transfer_api.c"))
        if good or not bad:
            print("SI_REF_FAIL: --as control", file=sys.stderr)
            return 1
        cases += 1
    # negative controls on the tables and the conflict log
    if not conflict_problems(CONFLICTS[1:]):
        print("SI_REF_FAIL: a removed conflict was not noticed", file=sys.stderr)
        return 1
    cases += 1
    changed = json.loads(json.dumps(TABLES))
    find(changed["T1"], "outbuf")["mask"] ^= 1
    if all(passed for _, passed in known_answers(derive(changed))):
        print("SI_REF_FAIL: a changed T1 mask was not caught by the known answers", file=sys.stderr)
        return 1
    cases += 1
    for label, edit in (("one letter on a two-source row", lambda t: t["T2"][0].update(sources=["A"])),
                        ("a letter outside A-D", lambda t: t["T2"][0].update(sources=["A", "Z"])),
                        ("an unknown tier", lambda t: t["T2"][0].update(tier="well-sourced"))):
        broken = json.loads(json.dumps(TABLES))
        edit(broken)
        try:
            check_rows(broken)
        except ValueError:
            cases += 1
            continue
        print("SI_REF_FAIL: check_rows accepted " + label, file=sys.stderr)
        return 1
    doc = "\n".join("`%s`" % c["id"] for c in CONFLICTS) + "\n" + "\n".join(DOC_PHRASES) + "\n"
    if doc_problems(doc):
        print("SI_REF_FAIL: the synthetic document does not pass", file=sys.stderr)
        return 1
    if not doc_problems(doc.replace(CONFLICTS[0]["id"], "zz_gone")) or not doc_problems(doc.replace(DOC_PHRASES[2], "")):
        print("SI_REF_FAIL: a removed conflict id or phrase was not noticed", file=sys.stderr)
        return 1
    cases += 2
    dropped_vector = {k: v for k, v in d.vectors["si_api.c"].items() if k != "rw_ones"}
    found, _, _ = check_text(synthetic_text("si_api.c"), "si_api.c", vectors=dropped_vector)
    if not any(line.startswith("SI_REF_UNKNOWN row:rw_ones") for line in found):
        print("SI_REF_FAIL: a dropped vector was not noticed", file=sys.stderr)
        return 1
    cases += 1
    planted = {"subprocess": "import subprocess\n", "ctypes": "import ctypes\n", "os": "import os\n",
               "relative": "from . import x\n", "from-os": "from os import path\n"}
    for label, source in planted.items():
        if not check_imports(source):
            print("SI_REF_FAIL: planted import not rejected: " + label, file=sys.stderr)
            return 1
        cases += 1
    # pad_api.c group controls: a changed literal and a dropped row are each caught under their own SI_REF line
    group = "pad_api.c"
    text = synthetic_text(group)
    first = TAG.search(text)
    name = first.group("id")
    with tempfile.TemporaryDirectory(prefix="si-reference-selftest-pad-") as directory:
        for expect, mutated in (("SI_REF_MISMATCH " + name, text[:first.start("lit")] + "UINT32_C(0x00000001)" + text[first.end("lit"):]),
                                ("SI_REF_MISSING row:arm_nominal", re.sub(r'^\{ "arm_nominal", \{[^}]*\} \},\n', "", text, count=1, flags=re.M))):
            require(mutated != text, "control: pad_api.c mutation did not change the text")
            found, _, _ = check_text(mutated, group)
            if not any(line.startswith(expect) for line in found):
                print("SI_REF_FAIL: mutation not caught: " + expect, file=sys.stderr)
                return 1
            cases += 1
    # five wrong rules, each run on a patched copy of the model: each must fail a known answer, refuse to derive or
    # change a tag. The shipped model is never touched (the base tags are compared before and after).
    shipped = {tag: v for tag, v in d.tags[group].items()}
    for name, edit, patches in model_variants():
        reason = run_variant(edit, patches)
        if reason is None:
            print("SI_REF_FAIL: model variant not caught: " + name, file=sys.stderr)
            return 1
        cases += 1
    if shipped != derived().tags[group] or not all(passed for _, passed in known_answers()):
        print("SI_REF_FAIL: a model variant changed the shipped model", file=sys.stderr)
        return 1
    # si_guest_api.c group controls: a changed literal and a dropped row are each caught under their own SI_REF line
    group = "si_guest_api.c"
    text = synthetic_text(group)
    first = TAG.search(text)
    name = first.group("id")
    for expect, mutated in (("SI_REF_MISMATCH " + name, text[:first.start("lit")] + "UINT32_C(0x00000001)" + text[first.end("lit"):]),
                            ("SI_REF_MISSING row:guest_arm_poll", re.sub(r'^\{ "guest_arm_poll", \{[^}]*\} \},\n', "", text, count=1, flags=re.M))):
        require(mutated != text, "control: si_guest_api.c mutation did not change the text")
        found, _, _ = check_text(mutated, group)
        if not any(line.startswith(expect) for line in found):
            print("SI_REF_FAIL: mutation not caught: " + expect, file=sys.stderr)
            return 1
        cases += 1
    # the zero-run digest fast path equals the plain byte loop on zero runs at the start, middle and end, of length 0, 1 and long
    probes = [b"", b"\0", b"\0" * 5000, b"\0" * 5000 + b"abc", b"abc" + b"\0" * 5000, b"abc" + b"\0" + b"xyz",
              b"ab" + b"\0" * 4097 + b"cd" + b"\0" * 3, b"\1\2\3", b"\0" * 70000 + b"\xff" + b"\0" * 70000]
    if not all(fnv1a64_runs(blob) == fnv1a64(blob) for blob in probes) or \
            fnv1a64_runs(probes[3], fnv1a64_runs(probes[4])) != fnv1a64(probes[4] + probes[3]):
        print("SI_REF_FAIL: the zero-run digest fast path differs from the byte loop", file=sys.stderr)
        return 1
    cases += 1
    # the literal oracle equals the derivation, and each kind of drift in a copy is noticed; the loader is strict
    oracle, run, _ = guest_run()
    extras = guest_extras()
    if guest_oracle_problems(oracle, run, extras):
        print("SI_REF_FAIL: oracle.json differs from the derivation: " + guest_oracle_problems(oracle, run, extras)[0], file=sys.stderr)
        return 1
    cases += 1
    drifts = (("palette_words", lambda o: o["palette_words"].__setitem__(5, o["palette_words"][5] ^ 1)),
              ("draws", lambda o: o["draws"][9].__setitem__("column", o["draws"][9]["column"] + 1)),
              ("rumble", lambda o: o["rumble"][-1][1].__setitem__("generation", o["rumble"][-1][1]["generation"] + 1)),
              ("reset", lambda o: o["reset"]["steady"][1].__setitem__("motor", 2)),
              ("partitions", lambda o: o["partitions"][3].__setitem__("first_changed_serial_bytes", 16)))
    for label, drift in drifts:
        broken = json.loads(json.dumps(oracle))
        drift(broken)
        if not guest_oracle_problems(broken, run, extras):
            print("SI_REF_FAIL: oracle drift not noticed: " + label, file=sys.stderr)
            return 1
        cases += 1
    shipped_guest = (json.dumps(run["draws"]), json.dumps(run["rumble"]))
    for name, variant in guest_variants():
        reason = guest_variant_caught(variant)
        if reason is None:
            print("SI_REF_FAIL: guest variant not caught: " + name, file=sys.stderr)
            return 1
        cases += 1
    if shipped_guest != (json.dumps(guest_run()[1]["draws"]), json.dumps(guest_run()[1]["rumble"])):
        print("SI_REF_FAIL: a guest variant changed the shipped run", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory(prefix="si-reference-selftest-oracle-") as directory:
        for label, payload in (("duplicate key", b'{"a": 1, "a": 2}'), ("non-finite value", b'{"a": NaN}'),
                               ("float value", b'{"a": 1.5}'), ("oversize file", b'{"a": "' + b"x" * ORACLE_MAX_BYTES + b'"}')):
            bad = Path(directory) / "oracle.json"
            bad.write_bytes(payload)
            try:
                load_guest_oracle(bad)
            except ValueError:
                cases += 1
                continue
            print("SI_REF_FAIL: the oracle loader accepted a " + label, file=sys.stderr)
            return 1
    group = "pad_api.c"
    pt = d.tags[group]
    if pt["wrong_split_expected_inbufh"][0] == pt["wrong_split_shifted_inbufh"][0] or pt["wrong_split_expected_set_tick"][0] == pt["wrong_split_shifted_set_tick"][0]:
        print("SI_REF_FAIL: the wrong-split pair does not differ", file=sys.stderr)
        return 1
    cases += 1
    print("SI_REF_SELFTEST_PASS cases=%d known_answers=%d" % (cases, len(answers)))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", metavar="C_FILE", help="re-derive every tagged value and vector row and compare")
    parser.add_argument("--as", dest="as_name", metavar="NAME", help="vector group for --check (default: the file's basename)")
    parser.add_argument("--check-doc", metavar="FILE", help="require every conflict id and SI phrase in the profile document")
    parser.add_argument("--self-test", action="store_true", help="run the oracle's own controls")
    parser.add_argument("--tags", action="store_true", help="print the tag table of --file")
    parser.add_argument("--rows", action="store_true", help="print the vector rows of --file")
    parser.add_argument("--file", metavar="NAME", help="vector group for --tags and --rows")
    parser.add_argument("--tape-digest", action="store_true", help="print the pixel and rumble digests of the literal tape run")
    args = parser.parse_args()
    try:
        if args.self_test:
            return self_test()
        if args.tape_digest:
            print(tape_digest_line())
            return 0
        if args.check_doc:
            return check_doc(args.check_doc)
        if args.check:
            return check_file(args.check, args.as_name)
        if args.tags or args.rows:
            require(args.file in GROUPS, "--file must be one of " + ", ".join(GROUPS))
            d = derived()
            if args.tags:
                for tag, (value, kind) in sorted(d.tags[args.file].items()):
                    print("%s=%s" % (tag, literal(value, kind)))
            else:
                for name in sorted(d.vectors[args.file]):
                    print(row_text(d.vectors[args.file][name]))
            return 0
        parser.error("choose a mode")
    except Exception as exc:  # the CLI boundary: any failure is one reportable line
        print("SI_REF_FAIL: %s: %s" % (type(exc).__name__, str(exc).replace("\n", " ")), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
