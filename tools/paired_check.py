#!/usr/bin/env python3
"""Offline admission for the original profile 9 fixture. No emulator imports."""
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
ORACLE = ROOT / "fixtures/paired-oracle"
GUEST = ROOT / "fixtures/paired-guest"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def decode(word):
    """Read manual fields from the most significant end, independently of the producer."""
    require(0 <= word < 2**32, "word width")
    bits = format(word, "032b")
    primary = int(bits[:6], 2)
    target, a, b = (int(bits[i:i+5], 2) for i in (6, 11, 16))
    if primary == 4 and bits[-1] == "0":
        if bits[21:32] == "00000101010":
            return ("ps_add", target, a, b)
        if bits[25:31] in ("000110", "000111"):
            form = "psq_lx" if bits[25:31] == "000110" else "psq_stx"
            return (form, target, a, b, int(bits[21]), int(bits[22:25], 2))
    if primary == 31 and bits[-1] == "0":
        xo = int(bits[21:31], 2)
        spr = a + 32 * b
        if xo in (339, 467) and 912 <= spr <= 920:
            return ("mfspr" if xo == 339 else "mtspr", target, spr)
    raise ValueError(f"unsupported paired word {word:08x}")


def inventory():
    """YAGCD fixed bits and Linux split SPR fields, with distinct operand sentinels."""
    for name, base in (("psq_lx", 0x1000000c), ("psq_stx", 0x1000000e)):
        for w in range(2):
            for selector in range(8):
                word = base | (31 << 21) | (3 << 16) | (26 << 11) | (w << 10) | (selector << 7)
                yield word, (name, 31, 3, 26, w, selector)
    yield 0x13e3d02a, ("ps_add", 31, 3, 26)
    for name, base in (("mfspr", 0x7c0002a6), ("mtspr", 0x7c0003a6)):
        for spr in range(912, 921):
            word = base | (31 << 21) | ((spr & 31) << 16) | ((spr >> 5) << 11)
            yield word, (name, 31, spr)


def check_encodings():
    rows = list(inventory())
    for word, fields in rows:
        require(decode(word) == fields, f"field mismatch {word:08x}")
    for suffix in range(2048):
        word = 0x10000000 | suffix
        expected = suffix == 42 or (suffix & 127) in (12, 14)
        try:
            decode(word)
        except ValueError:
            require(not expected, f"rejected {word:08x}")
        else:
            require(expected, f"accepted {word:08x}")
    for word in (0x1000004c, 0x1000004e, 0x1000002b, 0x1000006a,
                 0xe0000000, 0xe4000000, 0xf0000000, 0xf4000000,
                 0x7c19e3a6, 0x7c0fe2a6, 0x7c10e2a7):
        try:
            decode(word)
        except ValueError:
            continue
        raise ValueError(f"admitted neighbor {word:08x}")
    return {f"{word:08x}": fields for word, fields in rows}


def check_transitions():
    import fpu_reference as scalar

    for line in (ORACLE / "transitions.tsv").read_text().splitlines():
        if line.startswith("#"):
            continue
        name, word, pse, valid, after, ps0, ps1 = line.split()
        form, ops = scalar.decode(int(word, 16))
        require(name == form and ops[0] == 1, line)
        state = scalar.State()
        state.f[1:3] = [0x3ff0000000000000, 0x4008000000000000]
        state.r[3] = 0x80100000
        state.write(state.r[3], bytes.fromhex("4000000000000000"))
        second = 0xc000000000000000 if int(valid) else 0
        if name == "frsp" and int(pse) and not int(valid):
            pass
        else:
            require(scalar.execute(form, ops, state) == scalar.RETIRED, line)
            if name in ("lfs", "fadds") and int(pse):
                second = state.f[1]
                valid = "1"
            elif name not in ("stfs", "stfd") and (name != "frsp" or not int(pse)):
                second = 0
                valid = "0"
        require((valid, state.f[1], second) == (after, int(ps0, 16), int(ps1, 16)), line)
        if name in ("stfs", "stfd"):
            expected = "3f80000000000000" if name == "stfs" else "3ff0000000000000"
            require(state.read(state.r[3], 8).hex() == expected, line)


def guest_word(word, pc, start, end):
    """Return independent operand records and reject edges outside the code."""
    op = word >> 26
    target = (word >> 21) & 31
    a = (word >> 16) & 31
    b = (word >> 11) & 31
    imm = word & 0xffff
    if op == 4 or (op == 31 and (word >> 1) & 1023 in (339, 467)):
        return decode(word)
    if word in (0x4c00012c, 0x7c0006ac, 0x4e800020):
        return ({0x4c00012c: "isync", 0x7c0006ac: "eieio", 0x4e800020: "blr"}[word],)
    if op in (16, 18):
        require(not word & 2 and (op == 18 or not word & 1), f"absolute or linking branch {pc:08x}")
        size = 16 if op == 16 else 26
        disp = word & ((1 << size) - 1)
        if disp >= 1 << (size - 1):
            disp -= 1 << size
        require(start <= pc + disp < end, f"branch outside text {pc:08x}")
        if op == 16:
            return ("bc", target, a, pc + disp)
        return ("bl" if word & 1 else "b", pc + disp)
    if op in (10, 11):
        require(not target & 3, f"reserved comparison field {pc:08x}")
        return ("cmpli" if op == 10 else "cmpi", target >> 2, a, imm)
    forms = {13: "addic.", 14: "addi", 15: "addis", 24: "ori", 25: "oris", 28: "andi.",
             32: "lwz", 34: "lbz", 36: "stw", 38: "stb", 40: "lhz", 44: "sth"}
    if op in forms:
        return (forms[op], target, a, imm)
    if op == 21:
        return ("rlwinm", target, a, b, (word >> 6) & 31, (word >> 1) & 31, word & 1)
    if op == 31:
        xforms = {266: "add", 40: "subf", 444: "or", 28: "and", 23: "lwzx",
                  151: "stwx", 87: "lbzx", 215: "stbx"}
        xo = (word >> 1) & 1023
        if xo in xforms and not word & 1:
            return (xforms[xo], target, a, b)
    raise ValueError(f"unresolved guest word {word:08x} at {pc:08x}")


def scan_guest(image):
    require(256 < len(image) <= 65536, "DOL extent")
    header = struct.unpack_from(">64I", image)
    offset, start, size = header[0], header[18], header[36]
    require(offset == 256 and start % 4 == 0 and size % 4 == 0 and size > 0,
            "text layout")
    require(header[56] == start and not any(header[1:7] + header[19:25] + header[37:43]),
            "entry or extra text segment")
    require(offset + size <= len(image) and 0x80000000 <= start < start + size <= 0x81800000,
            "text range")
    records = []
    for index, (word,) in enumerate(struct.iter_unpack(">I", image[offset:offset+size])):
        pc = start + 4 * index
        fields = guest_word(word, pc, start, start + size)
        records.append([f"{pc:08x}", f"{word:08x}", *fields])
    return records


def check_guest():
    image = (GUEST / "fixture.dol").read_bytes()
    records = scan_guest(image)
    require(records == json.loads((ORACLE / "guest-scan.json").read_text()), "guest inventory")
    source = json.loads((GUEST / "encodings.json").read_text())["word_inventory"]
    require(len(source) == len(records), "guest word count")
    for row, note in zip(records, source):
        pc, word, form, *fields = row
        require((int(pc, 16), int(word, 16)) == (int(note["address"], 16), int(note["word"], 16)), pc)
        mnemonic = note["mnemonic"]
        operands = note["operands"]
        if form == "bc":
            require((mnemonic, fields[:2]) in [("beq", [12, 2]), ("bne", [4, 2])], pc)
        elif form in ("b", "bl"):
            require(mnemonic == form, pc)
        else:
            if form in ("ori", "oris", "andi.", "rlwinm"):
                fields[:2] = reversed(fields[:2])
                if form == "rlwinm":
                    require(fields.pop() == 0, pc)
            if form in ("lwz", "lbz", "stw", "stb", "lhz", "sth"):
                fields[1:] = reversed(fields[1:])
            if form == "mtspr":
                fields.reverse()
            if form == "cmpi":
                form = "cmpwi"
            if form in ("addi", "addis", "addic.", "cmpwi"):
                operands[-1] &= 0xffff
            require((form, fields) == (mnemonic, operands), f"{pc} {form} {fields} vs {note}")
    forms = [row[2] for row in records]
    for name in ("psq_lx", "psq_stx", "ps_add", "mtspr"):
        require(name in forms, f"guest omits {name}")
    for index, row in enumerate(records):
        if row[2] in ("psq_lx", "psq_stx", "ps_add", "mtspr"):
            broken = bytearray(image)
            broken[256 + 4 * index + 3] ^= 1
            try:
                scan_guest(broken)
            except ValueError:
                continue
            raise ValueError(f"accepted reserved bit at {row[0]}")
    return len(records)


def native_rows():
    """Flat, fixed-width native input derived only from the frozen expectations."""
    cases = json.loads((ORACLE / "vectors.json").read_text())["cases"]
    for case in cases:
        op = case["op"]
        expected = case["expected"]
        if op == "add":
            r = case["registers"]
            if r["a"] == r["b"]:
                require(case["left"] == case["right"], case["id"])
            word = 0x1000002a | r["d"] << 21 | r["a"] << 16 | r["b"] << 11
            require(decode(word) == ("ps_add", r["d"], r["a"], r["b"]), case["id"])
            dest = case.get("destination", ["0000000000000000"] * 2)
            yield " ".join([op, f"{word:08x}", case["fpscr"], *case["left"], *case["right"],
                            *dest, expected["status"], expected["fpscr"], *expected["lanes"]])
        else:
            load = op == "load"
            word = (0x1000000c if load else 0x1000000e) | 1 << 21 | 3 << 16 | 4 << 11
            word |= case["w"] << 10 | case["selector"] << 7
            require(decode(word) == ("psq_lx" if load else "psq_stx", 1, 3, 4,
                                    case["w"], case["selector"]), case["id"])
            data = case["data"] if load else expected["data"]
            lanes = expected["lanes"] if load else case["lanes"]
            yield " ".join([op, f"{word:08x}", case["gqr"], data, *lanes])


def check_native_rows():
    expected = "\n".join(native_rows()) + "\n"
    require((ORACLE / "native.tsv").read_text() == expected, "native vector projection")


def main():
    sys.path.insert(0, str(ROOT / "tools"))
    sys.path.insert(0, str(ROOT / "tests"))
    import paired_reference
    check_transitions()
    require(json.loads((ORACLE / "encodings.json").read_text()) ==
            json.loads(json.dumps(check_encodings())), "encoding inventory")
    import paired_guest
    paired_guest.check()
    paired_reference.self_test()
    paired_reference.check_vectors()
    check_native_rows()
    check_guest()
    print("PAIRED_CHECK_PASS")


if __name__ == "__main__":
    main()
