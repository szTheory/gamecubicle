#!/usr/bin/env python3
"""Reproduce the locally admitted desktop DOL with the authenticated Zig toolchain."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile

sys.dont_write_bytecode = True

import build_game
import build_game_dol
import build_game_gx
import game_inputs
import producer

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/game-desktop"
BASELINE = ROOT / "fixtures/game-gx"
BASELINE_DOL_SHA256 = "5cef4ba64797e53ef33937daae1096378000cf62985f29de694eec5541fd47b5"
EXPECTATIONS_SHA256 = "7ca0afc9426fcc8493cac9f5096951cf3f44ea3e4642187e2439bda6c36f5ee0"


def identity(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def frozen_inputs():
    paths = [FIXTURE / name for name in ("guest.c", "start.s", "link.ld", "expectations.json")]
    paths += [BASELINE / name for name in ("guest.c", "recipe.json", "fixture.dol")]
    names = [path.relative_to(ROOT).as_posix() for path in paths]
    inputs = {name: game_inputs.read_regular(name, 64 * 1024) for name in names}
    require(identity(inputs["fixtures/game-gx/fixture.dol"])["sha256"] == BASELINE_DOL_SHA256,
            "v1.0 DOL identity changed")
    require(identity(inputs["fixtures/game-desktop/expectations.json"])["sha256"] == EXPECTATIONS_SHA256,
            "pre-observation expectations changed")
    return inputs


def convert_elf(elf):
    require(len(elf) <= build_game.ELF_CAP, "ELF exceeds fixture limit")
    require(elf[:16] == b"\x7fELF\x01\x02\x01" + bytes(9), "expected ELF32 big-endian")
    header = struct.unpack_from(">16sHHIIIIIHHHHHH", elf)
    require(header[1:6] == (2, 20, 1, 0x80003100, 52) and header[7:11] == (0, 52, 32, 3),
            "unexpected ELF entry or header layout")
    segments = []
    for index, (address, permissions, alignment) in enumerate(
        ((0x80003100, 5, 4), (0x80003800, 5, 4), (0x80011000, 6, 32))
    ):
        kind, offset, virtual, physical, size, memory, flags, align = struct.unpack_from(
            ">8I", elf, 52 + index * 32
        )
        require((kind, virtual, physical, flags, align) == (1, address, address, permissions, alignment),
                "unexpected desktop load layout")
        require(offset <= len(elf) and size <= len(elf) - offset and offset % align == address % align,
                "invalid desktop load extent")
        if index == 0:
            require(size == memory == 16, "unexpected startup extent")
        elif index == 1:
            require(0 < size == memory <= 0x7800 and size % 4 == 0, "unexpected text extent")
        else:
            require(size == 0 and memory == 0x5000, "unexpected BSS extent")
        segments.append(dict(zip(("type", "file_offset", "address", "physical_address", "file_size",
                                  "memory_size", "flags", "alignment"),
                                 (kind, offset, virtual, physical, size, memory, flags, align))))
        segments[-1]["index"] = index
    dol, sections, bss = build_game_dol.build_dol(elf, {"entry": header[4], "segments": segments})
    return dol, sections, bss


def reproduce(producer_dir, inputs):
    paths = build_game._private_directory(producer_dir, must_be_empty=False)
    pins = producer.real_pins()
    archive = build_game._read_external(paths / pins["name"], pins["size"])
    signature = build_game._read_external(paths / (pins["name"] + ".minisig"), producer.SIDECAR_CAP)
    authenticated = producer.verify(archive, signature, pins["key"], pins["name"],
                                    pins["size"], pins["sha256"], producer.resolve_openssl())
    require(authenticated == build_game.PINNED_AUTH_RECEIPT, "producer authentication receipt changed")
    recipe = json.loads(inputs["fixtures/game-gx/recipe.json"])
    renderer = inputs["fixtures/game-gx/guest.c"]
    require(identity(renderer)["sha256"] == build_game_gx.SOURCE_PINS["fixtures/game-gx/guest.c"],
            "reviewed renderer source identity changed")
    render_start = renderer.index(build_game_gx.GX_RENDER_START)
    render_end = renderer.index(build_game_gx.MAIN_START)
    renderer = renderer[render_start:render_end]

    compiled = []
    with tempfile.TemporaryDirectory(prefix="gamecubicle-desktop-producer-",
                                     dir=build_game._private_temp_root()) as directory:
        work = Path(directory)
        for index in range(2):
            replay = work / str(index)
            replay.mkdir()
            zig, environment = producer.extract_toolchain(archive, replay, pins["compiler_sha"])
            for name in ("guest.c", "start.s", "link.ld"):
                (replay / name).write_bytes(inputs[f"fixtures/game-desktop/{name}"])
            (replay / "game_renderer.inc").write_bytes(renderer)
            status, output = producer.run_tool([zig, *recipe["argv"]], replay, environment, timeout=30)
            require(status == 0, output.replace(str(work), "<scratch>"))
            elf = build_game._read_external(replay / "fixture.elf", build_game.ELF_CAP)
            compiled.append((elf, *convert_elf(elf)))
    require(compiled[0] == compiled[1], "independent builds produced different ELF or DOL bytes")
    elf, dol, sections, bss = compiled[0]
    receipt = {
        "schema": "gamecubicle.desktop-producer.v1",
        "source_inputs": {name: identity(value) for name, value in inputs.items()},
        "builder_inputs": {
            f"tools/{name}": identity((ROOT / "tools" / name).read_bytes())
            for name in ("build_game_desktop.py", "build_game.py", "build_game_dol.py", "build_game_gx.py",
                         "game_inputs.py", "producer.py", "producer_bounded.py", "bounded_process.py")
        },
        "generated_renderer": identity(renderer),
        "toolchain": recipe["toolchain"],
        "archive_authentication": authenticated,
        "argv": recipe["argv"],
        "libraries": [],
        "elf": identity(elf),
        "dol": identity(dol),
        "dol_sections": sections,
        "dol_bss": bss,
        "reproduced": True,
    }
    return dol, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("producer_dir", type=Path)
    parser.add_argument("output_dol", type=Path)
    parser.add_argument("--print-receipt", action="store_true")
    args = parser.parse_args()
    try:
        dol, receipt = reproduce(args.producer_dir, frozen_inputs())
        if not args.print_receipt:
            admitted = json.loads((FIXTURE / "admission.json").read_text())
            require(admitted["producer"] == receipt, "reproduction does not match the admitted fixture")
        with args.output_dol.open("xb") as stream:
            stream.write(dol)
        if args.print_receipt:
            print(json.dumps(receipt, indent=2, sort_keys=True))
    except (OSError, ValueError, KeyError, struct.error) as error:
        parser.exit(1, f"desktop DOL build refused: {error}\n")


if __name__ == "__main__":
    main()
