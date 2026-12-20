#!/usr/bin/env python3
"""Reproduce the local-only 2048 playable DOL from the pinned producer.

  build_game_2048.py PRODUCER_DIR OUTPUT.dol [--expect-receipt FILE]

The producer directory holds the authenticated Zig 0.17.1 toolchain (an extracted directory
with a `zig` binary, or the pinned archive and sidecar).  The upstream 2048.c is read from the
local cache, checked against fixtures/upstream/admission.json, and compiled with `main` renamed.
Two independent builds must produce identical ELF and DOL bytes; every executable word must be
admitted by the profile-7 scan.  The receipt is printed as JSON on stdout.
"""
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
import build_game  # noqa: E402
import devkit_build  # noqa: E402
import devkit_dol  # noqa: E402
import devkit_scan  # noqa: E402
import game_inputs  # noqa: E402
import producer  # noqa: E402

FIXTURE = Path("fixtures/game-2048")
SOURCES = (
    ("fixtures/game-2048/guest.c", 64 * 1024),
    ("fixtures/game-2048/start.s", 16 * 1024),
    ("fixtures/game-2048/link.ld", 16 * 1024),
    ("devkit/libc.c", 64 * 1024),
)
UPSTREAM = ".local/upstream/2048/2048.c"
UPSTREAM_CAP = 64 * 1024
ADMISSION = "fixtures/upstream/admission.json"
UPSTREAM_NAME = "mevdschee/2048.c"
COMPILE_ORDER = (("start.s", ()), ("guest.c", ()), ("2048.c", ("-Dmain=game2048_main",)), ("libc.c", ()))
INCLUDE_FILES = (
    ("fixtures/game-2048/include/stdio.h", "includes/project/stdio.h"),
    ("fixtures/workloads/2048/include/termios.h", "includes/workload/termios.h"),
    ("fixtures/workloads/2048/include/unistd.h", "includes/workload/unistd.h"),
    ("fixtures/workloads/2048/include/signal.h", "includes/workload/signal.h"),
    ("fixtures/workloads/2048/include/time.h", "includes/workload/time.h"),
    ("devkit/include/stddef.h", "includes/devkit/stddef.h"),
    ("devkit/include/stdint.h", "includes/devkit/stdint.h"),
    ("devkit/include/stdbool.h", "includes/devkit/stdbool.h"),
    ("devkit/include/string.h", "includes/devkit/string.h"),
    ("devkit/include/stdlib.h", "includes/devkit/stdlib.h"),
    ("devkit/include/gc_result.h", "includes/devkit/gc_result.h"),
)
INCLUDE_DIRS = ("includes/project", "includes/workload", "includes/devkit")
STEP_TIMEOUT = 120
MAX_ELF = build_game.ELF_CAP


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}


def sha_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        while True:
            chunk = stream.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def upstream_entry():
    admission = game_inputs.strict_json(game_inputs.read_regular(ADMISSION, game_inputs.MAX_JSON_BYTES))
    matches = [item for item in admission.get("upstreams", []) if item.get("name") == UPSTREAM_NAME]
    require(len(matches) == 1, "the 2048 upstream entry is missing or duplicated")
    entry = matches[0]
    require(entry.get("local_use") is True or admission.get("local_use") is True,
            "the upstream admission does not grant local use")
    files = [item for item in entry.get("files", []) if item.get("path") == "2048.c"]
    require(len(files) == 1, "the upstream 2048.c entry is missing or duplicated")
    return entry, files[0]


def resolve_compiler(producer_dir):
    root = Path(producer_dir).absolute()
    direct = root / "zig"
    pins = devkit_build.pinned()
    require(root.is_dir(), "producer directory is missing")
    require(direct.is_file() and not direct.is_symlink(), "producer directory holds no compiler")
    require(sha_file(direct) == pins["compiler_sha256"], "producer compiler digest differs from the pin")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-2048-probe-",
                                     dir=build_game._private_temp_root()) as scratch:
        probe = Path(scratch)
        env = producer.compiler_environment(probe)
        code, text = producer.run_tool([direct, "version"], probe, env)
    require(code == 0 and text.strip() == pins["release"], "producer version differs from the pin")
    return direct, pins


def copy_includes(work):
    inputs = {}
    for source, target in INCLUDE_FILES:
        data = game_inputs.read_regular(source, 64 * 1024)
        path = work / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        inputs[source] = identity(data)
    return inputs


def build_once(zig, work, sources, upstream):
    env = producer.compiler_environment(work)
    includes = copy_includes(work)
    for path, data in list(sources.items()) + [(UPSTREAM, upstream)]:
        (work / Path(path).name).write_bytes(data)
    comp, link = devkit_build.recipe_parts()
    link = ["-Wl,-T,link.ld" if flag == "-Wl,-T,link.ld" else flag for flag in link]
    include_flags = [item for directory in INCLUDE_DIRS for item in ("-I", directory)]
    objects = []
    compile_argv = {}
    for name, defines in COMPILE_ORDER:
        argv = [zig, "cc", *comp, *include_flags, *defines, "-c", name, "-o", name + ".o"]
        status, output = producer.run_tool(argv, work, env, timeout=STEP_TIMEOUT)
        require(status == 0, output.replace(str(work), "<work>"))
        compile_argv[name] = [str(item) for item in argv[1:]]
        objects.append(name + ".o")
    link_argv = [zig, "cc", *comp, *link, *objects, "-o", "game-2048.elf"]
    status, output = producer.run_tool(link_argv, work, env, timeout=STEP_TIMEOUT)
    require(status == 0, output.replace(str(work), "<work>"))
    elf = build_game._read_external(work / "game-2048.elf", MAX_ELF)
    return elf, includes, compile_argv, [str(item) for item in link_argv[1:]]


def instruction_forms(elf):
    _entry, segments = devkit_scan.parse_elf(elf)
    inventory = {}
    for segment in segments:
        if not segment["flags"] & 1:
            continue
        payload = elf[segment["offset"]:segment["offset"] + segment["filesz"]]
        forms = Counter()
        for (word,) in struct.iter_unpack(">I", payload):
            forms[_form_name(devkit_scan.key_of(word))] += 1
        inventory["%#010x" % segment["vaddr"]] = dict(forms)
    return inventory


def _form_name(key):
    return "op%d" % key[0] if len(key) == 1 else "op%d:%d" % (key[0], key[1])


def dol_map(dol):
    require(0x100 <= len(dol), "converted DOL is too short")
    sections = []
    for index in range(18):
        offset = struct.unpack_from(">I", dol, index * 4)[0]
        address = struct.unpack_from(">I", dol, 0x48 + index * 4)[0]
        size = struct.unpack_from(">I", dol, 0x90 + index * 4)[0]
        if not size:
            continue
        require(offset >= 0x100 and offset + size <= len(dol), "DOL section outside the file")
        sections.append({
            "kind": "text" if index < 7 else "data",
            "slot": index,
            "dol_file_offset": offset,
            "guest_address": address,
            "file_size": size,
            "sha256": hashlib.sha256(dol[offset:offset + size]).hexdigest(),
        })
    bss_address, bss_size = struct.unpack_from(">II", dol, 0xD8)
    entry = struct.unpack_from(">I", dol, 0xE0)[0]
    return {"entry": entry, "sections": sections,
            "bss": {"address": bss_address, "size_bytes": bss_size}}


def reproduce(producer_dir):
    sources = {path: game_inputs.read_regular(path, cap) for path, cap in SOURCES}
    upstream = game_inputs.read_regular(UPSTREAM, UPSTREAM_CAP)
    entry, file_entry = upstream_entry()
    require(identity(upstream) == {"sha256": file_entry["sha256"], "size_bytes": file_entry["bytes"]},
            "the local upstream 2048.c differs from the admitted identity")
    zig, pins = resolve_compiler(producer_dir)
    products = []
    with tempfile.TemporaryDirectory(prefix="gamecubicle-2048-producer-",
                                     dir=build_game._private_temp_root()) as scratch:
        for run in range(2):
            work = Path(scratch) / str(run)
            work.mkdir(mode=0o700)
            products.append(build_once(zig, work, sources, upstream))
    first, second = products
    require(first[0] == second[0], "independent builds produced different ELF bytes")
    require(first[1] == second[1] and first[2] == second[2] and first[3] == second[3],
            "independent builds recorded different inputs or argv")
    elf = first[0]
    words = devkit_scan.scan_image(elf, devkit_scan.admitted_keys())
    dol, notes = devkit_dol.convert(elf)
    require(dol == devkit_dol.convert(second[0])[0], "independent builds produced different DOL bytes")
    mapping = dol_map(dol)
    require(mapping["entry"] == 0x80003100, "unexpected DOL entry")
    return dol, {
        "schema": "gamecubicle.game-2048-producer.v1",
        "profile": "homebrew-cpu-1",
        "source_inputs": {path: identity(data) for path, data in sources.items()},
        "upstream": {
            "path": UPSTREAM,
            "name": UPSTREAM_NAME,
            "commit": entry.get("commit"),
            "license": entry.get("license", {}).get("id"),
            **identity(upstream),
            "local_use": True,
        },
        "include_dirs": list(INCLUDE_DIRS),
        "include_inputs": first[1],
        "defines": {name: list(defines) for name, defines in COMPILE_ORDER if defines},
        "compile_argv": first[2],
        "link_argv": first[3],
        "libraries": [],
        "runtime": "none",
        "producer": {
            "release": pins["release"],
            "compiler_sha256": pins["compiler_sha256"],
            "pinned_by": "fixtures/compiled/admission.json",
            "mode": "extracted-directory",
        },
        "scanned_words": words,
        "elf": identity(elf),
        "dol": identity(dol),
        "dol_entry": mapping["entry"],
        "dol_sections": mapping["sections"],
        "dol_bss": mapping["bss"],
        "instruction_forms": instruction_forms(elf),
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
                    "2048 producer receipt changed")
        with args.output_dol.open("xb") as stream:
            stream.write(dol)
        print(json.dumps(receipt, indent=2, sort_keys=True))
    except (OSError, ValueError, struct.error, subprocess.TimeoutExpired,
            devkit_scan.Refused, devkit_dol.Refused) as error:
        parser.exit(1, "2048 DOL build refused: %s\n" % producer.describe_failure(error))


if __name__ == "__main__":
    main()
