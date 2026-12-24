#!/usr/bin/env python3
"""Build and check the original profile 9 marker guest from hand-composed words."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/paired-guest"
GUEST = FIXTURE / "fixture.dol"
ENCODINGS = FIXTURE / "encodings.json"
TAPE = FIXTURE / "tape.json"
ORACLE = FIXTURE / "oracle.json"
ENTRY = 0x80003100
DATA_ADDRESS = 0x80011000
POSITION = DATA_ADDRESS + 768
DELTA = POSITION + 2
MAILBOX = DELTA + 2
WAIT_LIMIT = 3_000_000

GX_PREFIX = (
    '083000000000' '084000000000' '085000002200' '086000000000'
    '087000016000' '088000000000' '089000000000'
    '10000b00003f800000000000000000000000000000000000003f800000000000000000000000000000000000003f80000000000000'
    '100000100500000000' '100000100800000001' '100000100900000001'
    '100000100e00000001' '100000101000000001' '100000101800000000'
    '100000101900000000'
    '100005101a41800000c0c000004b7fffff43b3000043ae00004b7fffff'
    '10000610203d800000bf800000be2aaaab3f800000000000000000000000000001'
    '100000103f00000000' '6100000010' '6120156156' '6121175161'
    '6128000000' '6140000000' '6141000008' '6142000000' '6143000000'
    '615902acab' '61c008fffa' '61c108ffd0' '61f33f0000' '61f6000000' '61f7000000'
)
GX_COPY = (
    '6101666666' '6102666666' '6103666666' '6104666666'
    '6153595000' '6154000015' '614e000100' '614f00ff00'
    '6150000000' '6151000000' '6149000000' '614a002c1f'
    '614d000002' '614b000880' '6152004000'
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Program:
    """Small fixed-width PowerPC word writer with checked local branches."""

    def __init__(self):
        self.words = []
        self.labels = {}
        self.fixups = []
        self.notes = []

    @property
    def pc(self):
        return ENTRY + len(self.words) * 4

    def label(self, name):
        require(name not in self.labels, "duplicate label " + name)
        self.labels[name] = self.pc

    def emit(self, word, name, operands=()):
        require(type(word) is int and 0 <= word <= 0xFFFFFFFF, "instruction word width")
        self.notes.append((self.pc, word, name, list(operands)))
        self.words.append(word)

    def addi(self, rd, ra, immediate):
        self.emit((14 << 26) | (rd << 21) | (ra << 16) | (immediate & 0xFFFF),
                  "addi", (rd, ra, immediate))

    def addis(self, rd, ra, immediate):
        self.emit((15 << 26) | (rd << 21) | (ra << 16) | (immediate & 0xFFFF),
                  "addis", (rd, ra, immediate))

    def ori(self, ra, rs, immediate):
        self.emit((24 << 26) | (rs << 21) | (ra << 16) | (immediate & 0xFFFF),
                  "ori", (ra, rs, immediate))

    def oris(self, ra, rs, immediate):
        self.emit((25 << 26) | (rs << 21) | (ra << 16) | (immediate & 0xFFFF),
                  "oris", (ra, rs, immediate))

    def load(self, rd, value):
        value &= 0xFFFFFFFF
        high, low = (value >> 16) & 0xFFFF, value & 0xFFFF
        self.addis(rd, 0, high)
        if low:
            self.ori(rd, rd, low)

    def dform(self, opcode, rt, ra, displacement, name):
        self.emit((opcode << 26) | (rt << 21) | (ra << 16) | (displacement & 0xFFFF),
                  name, (rt, displacement, ra))

    def lwz(self, rt, displacement, ra):
        self.dform(32, rt, ra, displacement, "lwz")

    def stw(self, rs, displacement, ra):
        self.dform(36, rs, ra, displacement, "stw")

    def stb(self, rs, displacement, ra):
        self.dform(38, rs, ra, displacement, "stb")

    def lbz(self, rt, displacement, ra):
        self.dform(34, rt, ra, displacement, "lbz")

    def sth(self, rs, displacement, ra):
        self.dform(44, rs, ra, displacement, "sth")

    def cmpwi(self, ra, immediate):
        self.emit((11 << 26) | (ra << 16) | (immediate & 0xFFFF),
                  "cmpwi", (0, ra, immediate))

    def andi(self, ra, rs, immediate):
        self.emit((28 << 26) | (rs << 21) | (ra << 16) | (immediate & 0xFFFF),
                  "andi.", (ra, rs, immediate))

    def rlwinm(self, ra, rs, shift, mb, me):
        self.emit((21 << 26) | (rs << 21) | (ra << 16) | (shift << 11)
                  | (mb << 6) | (me << 1), "rlwinm", (ra, rs, shift, mb, me))

    def addic(self, rd, ra, immediate):
        self.emit((13 << 26) | (rd << 21) | (ra << 16) | (immediate & 0xFFFF),
                  "addic.", (rd, ra, immediate))

    def mfspr(self, rd, spr):
        self.emit(0x7C0002A6 | (rd << 21) | ((spr & 31) << 16) | ((spr >> 5) << 11),
                  "mfspr", (rd, spr))

    def mtspr(self, spr, rs):
        self.emit(0x7C0003A6 | (rs << 21) | ((spr & 31) << 16) | ((spr >> 5) << 11),
                  "mtspr", (spr, rs))

    def branch(self, target, link=False):
        address = self.pc
        self.fixups.append((len(self.words), address, "b", target, int(link)))
        self.emit((18 << 26) | int(link), "bl" if link else "b", (target,))

    def branch_cond(self, bo, bi, target, mnemonic):
        address = self.pc
        self.fixups.append((len(self.words), address, "bc", target, (bo << 5) | bi))
        self.emit((16 << 26) | (bo << 21) | (bi << 16), mnemonic, (target,))

    def beq(self, target):
        self.branch_cond(12, 2, target, "beq")

    def bne(self, target):
        self.branch_cond(4, 2, target, "bne")

    def finish(self):
        for index, address, kind, target, extra in self.fixups:
            require(target in self.labels, "missing branch label " + target)
            delta = self.labels[target] - address
            require(delta % 4 == 0, "unaligned branch")
            if kind == "b":
                require(-(1 << 25) <= delta < (1 << 25), "branch range")
                word = (18 << 26) | (delta & 0x03FFFFFC) | extra
            else:
                require(-0x8000 <= delta < 0x8000, "conditional branch range")
                bo, bi = extra >> 5, extra & 31
                word = (16 << 26) | (bo << 21) | (bi << 16) | (delta & 0xFFFC)
            self.words[index] = word
            pc, _old, name, operands = self.notes[index]
            self.notes[index] = (pc, word, name, operands)
        return b"".join(struct.pack(">I", word) for word in self.words)


def psq_word(base, fr, ra, rb, w=0, selector=0):
    return base | (fr << 21) | (ra << 16) | (rb << 11) | (w << 10) | (selector << 7)


def gx_streams():
    return bytes.fromhex(GX_PREFIX), bytes.fromhex(GX_COPY)


def byte_to_fifo(p, value):
    p.addi(25, 0, value if value < 128 else value - 256)
    p.stb(25, 0, 24)


def reg_to_fifo(p, reg):
    p.stb(reg, 0, 24)


def quad(p, vertices, gray):
    for value in (0x80, 0, 4):
        byte_to_fifo(p, value)
    for xreg, yreg in vertices:
        if isinstance(xreg, tuple):
            reg_to_fifo(p, xreg[1])
        else:
            byte_to_fifo(p, xreg)
        if isinstance(yreg, tuple):
            reg_to_fifo(p, yreg[1])
        else:
            byte_to_fifo(p, yreg)
        for value in (gray, gray, gray, 255):
            byte_to_fifo(p, value)


def render(p, prefix, copy):
    for value in prefix:
        byte_to_fifo(p, value)
    quad(p, ((0, 0), (32, 0), (32, 12), (0, 12)), 0)
    p.lbz(6, 0, 20)
    p.lbz(7, 1, 20)
    p.addi(8, 6, 1)
    p.addi(9, 7, 1)
    quad(p, ((('r', 6), ('r', 7)), (('r', 8), ('r', 7)),
             (('r', 8), ('r', 9)), (('r', 6), ('r', 9))), 255)
    for value in copy:
        byte_to_fifo(p, value)


def program():
    prefix, copy = gx_streams()
    p = Program()

    # Machine-owned memory and device bases.
    p.load(20, POSITION)
    p.addi(21, 20, 2)
    p.addi(22, 0, 0)
    p.addi(23, 20, 4)
    p.load(24, 0xCC008000)
    p.load(10, 0xCC006400)
    p.load(11, 0xCC002000)

    # GQR0 is signed byte at scale zero for both transfer directions.
    p.load(3, 0x00060006)
    p.mtspr(912, 3)
    # Set only HID2[PSE], retaining the other bounded HID2 state.
    p.mfspr(3, 920)
    p.oris(3, 3, 0x2000)
    p.mtspr(920, 3)
    p.emit(0x4C00012C, "isync")

    # Configure the existing 32 by 12 native VI route.
    for offset, value in ((0x00, 0x00C0), (0x02, 1), (0x0C, 0), (0x0E, 0x18),
                          (0x10, 0), (0x12, 0x18), (0x1C, 1), (0x1E, 0x1000),
                          (0x24, 1), (0x26, 0x1000), (0x48, 0x0202), (0x4A, 0)):
        p.addi(12, 0, value)
        p.sth(12, offset, 11)
    p.emit(0x7C0006AC, "eieio")

    # Initialize SI port zero and render the boot checkpoint.
    p.load(12, 0x00400300)
    p.stw(12, 0, 10)
    p.load(12, 0x02000080)
    p.stw(12, 0x30, 10)
    p.addi(26, 0, 0)
    render(p, prefix, copy)

    p.label("sample")
    p.cmpwi(26, 4)
    p.beq("idle")
    p.load(12, WAIT_LIMIT)
    p.label("poll")
    p.lwz(13, 56, 10)
    p.rlwinm(14, 13, 3, 29, 31)
    p.cmpwi(14, 1)
    p.beq("ready")
    p.addic(12, 12, -1)
    p.bne("poll")
    p.addi(13, 0, -1)
    p.stw(13, 12, 23)
    p.branch("idle")

    p.label("ready")
    p.load(13, 0x80000000)
    p.stw(13, 56, 10)
    p.lwz(13, 4, 10)
    p.rlwinm(14, 13, 16, 16, 31)
    p.lwz(16, 8, 10)

    # Buttons 0x0001/0x0002 select left/right and 0x0008/0x0004 select up/down.
    p.addi(15, 0, 0)
    p.andi(16, 14, 1)
    p.beq("right_check")
    p.addi(15, 0, -1)
    p.branch("x_done")
    p.label("right_check")
    p.andi(16, 14, 2)
    p.beq("x_done")
    p.addi(15, 0, 1)
    p.label("x_done")
    p.addi(17, 0, 0)
    p.andi(16, 14, 8)
    p.beq("down_check")
    p.addi(17, 0, -1)
    p.branch("y_done")
    p.label("down_check")
    p.andi(16, 14, 4)
    p.beq("y_done")
    p.addi(17, 0, 1)
    p.label("y_done")
    p.stb(15, 0, 21)
    p.stb(17, 1, 21)

    p.emit(psq_word(0x1000000C, 0, 20, 22), "psq_lx", (0, 20, 22, 0, 0))
    p.emit(psq_word(0x1000000C, 1, 21, 22), "psq_lx", (1, 21, 22, 0, 0))
    p.emit(0x1000002A | (2 << 21) | (0 << 16) | (1 << 11), "ps_add", (2, 0, 1))
    p.emit(psq_word(0x1000000E, 2, 20, 22), "psq_stx", (2, 20, 22, 0, 0))

    p.lbz(6, 0, 20)
    p.lbz(7, 1, 20)
    p.addi(26, 26, 1)
    p.stw(26, 0, 23)
    p.stw(6, 4, 23)
    p.stw(7, 8, 23)
    render(p, prefix, copy)
    p.branch("sample")
    p.label("idle")
    p.branch("idle")

    code = p.finish()
    require(len(code) < 0x8000, "guest code extent")
    expected = [0x1014B00C, 0x1035B00C, 0x1040082A, 0x1054B00E]
    actual = [note[1] for note in p.notes if note[2] in ("psq_lx", "ps_add", "psq_stx")]
    require(actual == expected, "paired word field composition")
    return code, p.notes, prefix, copy


def data_image():
    data = bytearray(768 + 4 + 16)
    data[768:772] = bytes((16, 6, 0, 0))
    struct.pack_into(">IIII", data, 772, 0, 16, 6, 0)
    return bytes(data)


def dol_image(code, data):
    header_size = 0x100
    text_offset = header_size
    data_offset = (text_offset + len(code) + 31) & ~31
    header = bytearray(header_size)
    struct.pack_into(">I", header, 0x00, text_offset)
    struct.pack_into(">I", header, 0x48, ENTRY)
    struct.pack_into(">I", header, 0x90, len(code))
    struct.pack_into(">I", header, 0x1C, data_offset)
    struct.pack_into(">I", header, 0x64, DATA_ADDRESS)
    struct.pack_into(">I", header, 0xAC, len(data))
    struct.pack_into(">I", header, 0xE0, ENTRY)
    return bytes(header) + code + bytes(data_offset - text_offset - len(code)) + data


def tape_record():
    # Reset uses 525 half-lines. The programmed fields latch 24 + 2*12 half-lines.
    initial = 525 * 429 * 36
    field = 48 * 429 * 36
    samples = [
        {"sample": 1, "buttons": "0x0002", "tick": initial + 0 * field},
        {"sample": 2, "buttons": "0x0008", "tick": initial + 1 * field},
        {"sample": 3, "buttons": "0x0005", "tick": initial + 2 * field},
        {"sample": 4, "buttons": "0x0000", "tick": initial + 3 * field},
    ]
    return {"schema": "gamecubicle.paired-guest.tape.v1", "port": 0,
            "button_map": {"left": "0x0001", "right": "0x0002", "down": "0x0004", "up": "0x0008"},
            "samples": samples}


def frame_bytes(position):
    x, y = position
    frame = bytearray()
    for row in range(12):
        for pair in range(16):
            x0, x1 = pair * 2, pair * 2 + 1
            y0 = 235 if (x0, row) == (x, y) else 16
            y1 = 235 if (x1, row) == (x, y) else 16
            frame.extend((y0, 128, y1, 128))
    return bytes(frame)


def direction(buttons):
    dx = -1 if buttons & 1 else (1 if buttons & 2 else 0)
    dy = -1 if buttons & 8 else (1 if buttons & 4 else 0)
    return dx, dy


def oracle_record(tape):
    positions = [[16, 6]]
    x, y = positions[0]
    for sample in tape["samples"]:
        dx, dy = direction(int(sample["buttons"], 16))
        x += dx
        y += dy
        positions.append([x, y])
    frames = [frame_bytes(position) for position in positions]
    checkpoints = []
    names = ["boot", "horizontal", "vertical", "diagonal", "stopped"]
    ticks = [8108100] + [entry["tick"] + 741312 for entry in tape["samples"]]
    for name, position, tick, frame in zip(names, positions, ticks, frames):
        checkpoints.append({"name": name, "sample": len(checkpoints), "tick": tick,
                            "position": position, "frame_bytes": len(frame),
                            "frame_sha256": hashlib.sha256(frame).hexdigest(),
                            "frame_yuyv_hex": frame.hex()})
    return {"schema": "gamecubicle.paired-guest.expected.v1", "width": 32, "height": 12,
            "stride_bytes": 64, "format": "YUYV422", "palette_luma": {"black": 16, "marker": 235},
            "chroma": 128, "position_rule": "signed-byte pair; one ps_add per pad sample",
            "frame_rule": "even/odd marker pixel in each YUYV pair; all other pixels black",
            "checkpoints": checkpoints}


def encodings_record(code, notes, dol):
    paired = [{"address": "0x%08x" % address, "word": "0x%08x" % word,
               "mnemonic": mnemonic, "operands": operands}
              for address, word, mnemonic, operands in notes
              if mnemonic in ("psq_lx", "psq_stx", "ps_add")]
    return {"schema": "gamecubicle.paired-guest.words.v1", "entry": "0x%08x" % ENTRY,
            "image": "fixtures/paired-guest/fixture.dol", "image_sha256": hashlib.sha256(dol).hexdigest(),
            "text_sha256": hashlib.sha256(code).hexdigest(), "text_bytes": len(code),
            "data_address": "0x%08x" % DATA_ADDRESS, "data_bytes": len(data_image()),
            "gqr0": "0x00060006", "hid2_pse_set": True, "paired_sequence": paired,
            "instruction_count": len(notes),
            "word_inventory": [{"address": "0x%08x" % address, "word": "0x%08x" % word,
                                "mnemonic": mnemonic, "operands": operands}
                               for address, word, mnemonic, operands in notes]}


def generated():
    code, notes, _prefix, _copy = program()
    data = data_image()
    dol = dol_image(code, data)
    tape = tape_record()
    oracle = oracle_record(tape)
    encodings = encodings_record(code, notes, dol)
    return {GUEST: dol,
            TAPE: (json.dumps(tape, indent=2, sort_keys=True) + "\n").encode("ascii"),
            ORACLE: (json.dumps(oracle, indent=2, sort_keys=True) + "\n").encode("ascii"),
            ENCODINGS: (json.dumps(encodings, indent=2, sort_keys=True) + "\n").encode("ascii")}


def check_paired_words(notes):
    sys.path.insert(0, str(ROOT / "tools"))
    import paired_check

    names = {"psq_lx": "psq_lx", "psq_stx": "psq_stx", "ps_add": "ps_add"}
    for _address, word, mnemonic, operands in notes:
        if mnemonic not in names:
            continue
        decoded = paired_check.decode(word)
        expected = (mnemonic, *operands)
        require(decoded == expected, "independent paired decode mismatch at word %08x" % word)


def check():
    _code, notes, _prefix, _copy = program()
    check_paired_words(notes)
    files = generated()
    for path, expected in files.items():
        require(path.is_file() and path.read_bytes() == expected, "stale or changed " + path.name)
    return files


def check_controls():
    files = generated()
    tape = json.loads(files[TAPE])
    oracle = json.loads(files[ORACLE])
    changed = json.loads(json.dumps(tape))
    changed["samples"][2]["buttons"] = "0x0006"
    wrong = oracle_record(changed)
    require(wrong["checkpoints"][3]["position"] != oracle["checkpoints"][3]["position"],
            "wrong-input control is ineffective")
    swapped = [entry["position"][::-1] for entry in oracle["checkpoints"]]
    require(swapped != [entry["position"] for entry in oracle["checkpoints"]],
            "swapped-lane control is ineffective")
    changed_frame = json.loads(json.dumps(oracle))
    changed_frame["checkpoints"][2]["frame_yuyv_hex"] = "00" + changed_frame["checkpoints"][2]["frame_yuyv_hex"][2:]
    require(changed_frame != oracle and
            bytes.fromhex(changed_frame["checkpoints"][2]["frame_yuyv_hex"])
            != frame_bytes(changed_frame["checkpoints"][2]["position"]),
            "wrong-frame control is ineffective")
    for transform in (lambda raw: raw[:-1], lambda raw: raw + b"\0",
                      lambda raw: raw[:0x100] + bytes.fromhex("1000004c") + raw[0x104:]):
        bad = transform(files[GUEST])
        require(bad != files[GUEST], "mutation control is ineffective")
        try:
            validate_image(bad, files[GUEST])
        except ValueError:
            continue
        raise ValueError("accepted mutated guest image")
    changed_frame = json.loads(json.dumps(oracle))
    old = changed_frame["checkpoints"][2]["frame_yuyv_hex"]
    changed_frame["checkpoints"][2]["frame_yuyv_hex"] = "00" + old[2:]
    try:
        validate_oracle(changed_frame, tape)
    except ValueError:
        pass
    else:
        raise ValueError("accepted wrong frame")
    require(all(len(bytes.fromhex(item["frame_yuyv_hex"])) == 768 for item in oracle["checkpoints"]),
            "frame extent control")
    return 8


def validate_image(actual, expected):
    require(actual == expected, "guest image mismatch")


def validate_oracle(actual, tape):
    require(actual == oracle_record(tape), "guest frame oracle mismatch")


def write_outputs():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    for path, data in generated().items():
        path.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--generate", action="store_true")
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        if args.generate:
            write_outputs()
            print("PAIRED_GUEST_GENERATED")
        elif args.self_test:
            check()
            print("PAIRED_GUEST_SELFTEST_PASS cases=%d" % check_controls())
        else:
            check()
            print("PAIRED_GUEST_PASS image=%d bytes instructions=%d" %
                  (GUEST.stat().st_size, json.loads(ENCODINGS.read_text())["instruction_count"]))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, "PAIRED_GUEST_ERROR: %s\n" % error)


if __name__ == "__main__":
    main()
