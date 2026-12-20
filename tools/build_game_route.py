#!/usr/bin/env python3
"""Independently build and compare two copies of the local route puzzle DOL."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_game
import build_game_dol
import game_inputs
import probe_ai
import producer

FIXTURE = Path("fixtures/game-route")
SOURCE_NAMES = ("start.s", "guest.c", "link.ld")
BUILDER_NAMES = (
    "build_game_route.py", "build_game.py", "build_game_dol.py", "build_surface.py",
    "game_inputs.py", "probe_ai.py", "probe_irq.py", "producer.py",
    "producer_bounded.py", "bounded_process.py",
)
ARGV = build_game._argv()
ARGV[ARGV.index("-O2")] = "-O0"
ARGV.insert(ARGV.index("-nostdlib"), "-fno-sanitize=all")
ARGV[-3] = "route.elf"

require = producer.require
SI_FORMS = tuple(row for row in probe_ai.BASELINE if row[0] not in {
    "mfmsr", "mtmsr", "rfi", "mfspr-dec", "mtspr-dec",
    "mfspr-srr0", "mtspr-srr0", "mfspr-srr1", "mtspr-srr1",
})


def identity(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}


def convert_elf(elf):
    require(148 <= len(elf) <= build_game.ELF_CAP, "invalid route ELF extent")
    require(elf[:16] == b"\x7fELF\x01\x02\x01" + bytes(9), "expected ELF32 big-endian")
    header = struct.unpack_from(">16sHHIIIIIHHHHHH", elf)
    require(header[1:6] == (2, 20, 1, 0x80003100, 52) and header[7:11] == (0, 52, 32, 3),
            "unexpected route ELF entry or header layout")
    segments = []
    previous_end = 148
    layout = (
        (0x80003100, 5, 4, 16),
        (0x80003800, 5, 4, None),
        (0x80011000, 6, 32, 0x414),
    )
    for index, (address, permissions, alignment, expected_memory) in enumerate(layout):
        record = struct.unpack_from(">8I", elf, 52 + index * 32)
        kind, offset, virtual, physical, size, memory, flags, align = record
        require((kind, virtual, physical, flags, align) == (1, address, address, permissions, alignment),
                "unexpected route load layout")
        require(previous_end <= offset <= len(elf) and size <= len(elf) - offset and
                offset % align == address % align, "invalid route load extent")
        previous_end = offset + size
        if expected_memory is not None:
            require(memory == expected_memory, "unexpected route segment size")
        if flags & 1:
            require(0 < size == memory <= 0x7800 and size % 4 == 0, "invalid route text extent")
        else:
            require(size == 0, "route RAM segment must be zero-initialized")
        fields = ("type", "file_offset", "address", "physical_address", "file_size",
                  "memory_size", "flags", "alignment")
        segments.append({"index": index, **dict(zip(fields, record))})

    dol, sections, bss = build_game_dol.build_dol(elf, {"entry": header[4], "segments": segments})
    return dol, sections, bss


def instruction_forms(dol, sections):
    inventory = {}
    unsupported = []
    for section in sections:
        start = section["dol_file_offset"]
        payload = dol[start:start + section["file_size"]]
        forms = Counter()
        for index, (word,) in enumerate(struct.iter_unpack(">I", payload)):
            form = probe_ai.existing(word, SI_FORMS)
            if form is None:
                unsupported.append(
                    f"{section['guest_address'] + index * 4:08x}={word:08x}"
                )
            else:
                forms[form] += 1
        inventory[f"{section['guest_address']:#010x}"] = dict(forms)
    require(not unsupported, "unsupported route instruction words: " + ", ".join(unsupported))
    return inventory


def reproduce(producer_dir):
    sources = {
        (FIXTURE / name).as_posix(): game_inputs.read_regular(FIXTURE / name, build_game.SOURCE_CAPS[name])
        for name in SOURCE_NAMES
    }
    builders = {
        f"tools/{name}": identity(game_inputs.read_regular(f"tools/{name}", game_inputs.MAX_JSON_BYTES))
        for name in BUILDER_NAMES
    }
    directory = build_game._private_directory(producer_dir, must_be_empty=False)
    pins = producer.real_pins()
    archive = build_game._read_external(directory / pins["name"], pins["size"])
    signature = build_game._read_external(directory / (pins["name"] + ".minisig"), producer.SIDECAR_CAP)
    require(identity(signature)["sha256"] == build_game.PINNED_SIDECAR_SHA256, "producer signature pin changed")
    authenticated = producer.verify(archive, signature, pins["key"], pins["name"],
                                    pins["size"], pins["sha256"], producer.resolve_openssl())
    require(authenticated == build_game.PINNED_AUTH_RECEIPT, "producer authentication receipt changed")

    products = []
    with tempfile.TemporaryDirectory(prefix="gamecubicle-route-producer-",
                                     dir=build_game._private_temp_root()) as scratch:
        for run in range(2):
            work = Path(scratch) / str(run)
            work.mkdir(mode=0o700)
            zig, environment = producer.extract_toolchain(archive, work, pins["compiler_sha"])
            for name, source in sources.items():
                (work / Path(name).name).write_bytes(source)
            status, output = producer.run_tool([zig, *ARGV], work, environment, timeout=30)
            require(status == 0, output.replace(scratch, "<scratch>"))
            products.append(build_game._read_external(work / "route.elf", build_game.ELF_CAP))
    require(products[0] == products[1], "independent builds produced different ELF bytes")
    elf = products[0]
    dol, sections, bss = convert_elf(elf)
    require((dol, sections, bss) == convert_elf(products[1]),
            "independent builds produced different DOL bytes or map")
    forms = instruction_forms(dol, sections)
    return dol, {
        "schema": "gamecubicle.route-producer.v1",
        "profile": "homebrew-si-1",
        "source_inputs": {name: identity(data) for name, data in sources.items()},
        "builder_inputs": builders,
        "argv": ARGV,
        "libraries": [],
        "runtime": "none",
        "compiler_release": producer.TOOLCHAIN["release"],
        "compiler_sha256": pins["compiler_sha"],
        "signature": identity(signature),
        "archive_authentication": authenticated,
        "elf": identity(elf),
        "dol": identity(dol),
        "dol_entry": 0x80003100,
        "dol_sections": sections,
        "dol_bss": bss,
        "instruction_forms": forms,
        "reproduced": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("producer_dir", type=Path)
    parser.add_argument("output_dol", type=Path)
    parser.add_argument("--expect-receipt", type=Path)
    args = parser.parse_args()
    try:
        dol, receipt = reproduce(args.producer_dir)
        if args.expect_receipt is not None:
            expected = build_game._read_external(args.expect_receipt, 64 * 1024)
            require(build_game._typed_equal(game_inputs.strict_json(expected), receipt),
                    "route producer receipt changed")
        with args.output_dol.open("xb") as stream:
            stream.write(dol)
        print(json.dumps(receipt, indent=2, sort_keys=True))
    except (OSError, ValueError, struct.error, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"route DOL build refused: {producer.describe_failure(error)}\n")


if __name__ == "__main__":
    main()
