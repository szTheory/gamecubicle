"""Offline admission for Vector Relay."""
import hashlib
import json
from pathlib import Path
import struct
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cpu_reference
import paired_check
import relay_reference

ROOT = relay_reference.FIXTURE
ENTRY = 0x80003100
DATA = 0x80011000


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def reject(check, *args):
    try:
        check(*args)
    except ValueError:
        return
    raise ValueError("negative control accepted")


def check_image(image, inventory):
    require(hashlib.sha256(image).hexdigest() == inventory["sha256"], "image digest")
    words = inventory["words"]
    length = len(words)*4
    start = (256+length+31) & ~31
    require(0 < length < 0x8000 and len(image) == start+832, "extent")
    header = bytearray(256)
    for offset, value in ((0, 256), (28, start), (72, ENTRY), (100, DATA),
                          (144, length), (172, 832), (224, ENTRY)):
        struct.pack_into(">I", header, offset, value)
    require(image[:256] == header and not any(image[256+length:start]), "DOL layout")
    for index, (name, args) in enumerate(words):
        word, = struct.unpack_from(">I", image, 256+index*4)
        if name in ("psq_lx", "psq_stx", "ps_add", "mfspr", "mtspr"):
            if name == "mtspr":
                args = args[::-1]
            require(paired_check.decode(word) == (name, *args), f"paired word {index}")
            continue
        if name == "addis" and args[-1] >= 32768:
            args[-1] -= 65536
        if name == "cmpwi":
            name, args = "cmpi", [0, 0, *args[1:]]
        elif name in ("beq", "bne", "blt", "bgt", "bge", "ble", "b"):
            target = inventory["labels"][args[0]]
            require(ENTRY <= target < ENTRY+length and target % 4 == 0, "branch target")
            distance = target - ENTRY - index*4
            if name == "b":
                args = [distance]
            else:
                cond = {"beq": (12, 2), "bne": (4, 2), "blt": (12, 0),
                        "bgt": (12, 1), "bge": (4, 0), "ble": (4, 1)}[name]
                name, args = "bc", [*cond, distance]
        require(name in ("addi", "addis", "ori", "oris", "andi.", "rlwinm", "cmpi",
                         "bc", "b", "subf", "lbz", "lhz", "lwz", "stb", "sth", "stw",
                         "isync", "eieio"), f"unadmitted form {name}")
        require(cpu_reference.decode(word) == (name, tuple(args)), f"word {index}")


def check_frames(raw):
    require(raw == relay_reference.serialize(), "changed tape or frame")
    rows = {(row[0], row[1]): row for row in relay_reference.records()}
    for name, step, state in [
        ("win", 8, (16, 8, 8, 1, 0, 9)),
        ("win", 16, (24, 0, 16, 2, 0, 8)),
        ("win", 24, (32, 8, 24, 3, 1, 7)),
        ("loss", 24, (28, 8, 24, 1, 2, 7)),
        ("loss", 28, (28, 8, 24, 1, 2, 7)),
        ("loss", 30, (8, 8, 0, 0, 0, 10)),
        ("priority", 48, (16, 8, 48, 0, 2, 4)),
        ("upper", 58, (60, 6, 58, 0, 0, 3)),
        ("timeout", 120, (8, 0, 120, 0, 2, 11)),
    ]:
        require(rows[name, step][6:12] == state, f"{name} step {step}")
    for row in rows.values():
        n = row[1]
        require(row[3:6] == (n*8108100, n*8108100+231660 if n else 0,
                             (n+1)*8108100), "timing")
        require(len(row[-1]) == 1536, "frame size")


def main():
    raw = (ROOT / "frames.tsv").read_text(encoding="ascii")
    check_frames(raw)
    line = raw.splitlines()[8]
    fields = line.split()
    for index, value in ((6, fields[7]), (5, str(int(fields[5])+3)),
                         (12, "00"+fields[12][2:])):
        changed = fields.copy()
        changed[index] = value
        reject(check_frames, raw.replace(line, " ".join(changed)))
    import relay_guest
    for path, expected in relay_guest.generated().items():
        require(path.read_bytes() == expected, "stale "+path.name)
    for path in relay_guest.generated():
        if path.suffix != ".dol":
            continue
        image = path.read_bytes()
        inventory = json.loads(path.with_suffix(".json").read_text())
        check_image(image, inventory)
        damaged = image[:256] + bytes(4) + image[260:]
        reject(check_image, damaged, {**inventory, "sha256": hashlib.sha256(damaged).hexdigest()})
    game = (ROOT / "game.dol").read_bytes()
    adapter = (ROOT.parents[1] / "libretro/core.c").read_text()
    entries = re.findall(r"\.size = (\d+),\s*\.sha = \{([^}]+)\},\s*\.profile = GC_PROFILE_HOMEBREW_PAIRED", adapter)
    require(len(entries) == 1, "paired adapter entry")
    size, digest = entries[0]
    require(int(size) == len(game) and bytes.fromhex("".join(re.findall(r"0x([0-9a-fA-F]{2})", digest)))
            == hashlib.sha256(game).digest(), "adapter identity")
    print("RELAY_CHECK_PASS")


if __name__ == "__main__":
    main()
