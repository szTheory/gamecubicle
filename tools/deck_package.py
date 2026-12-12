#!/usr/bin/env python3
"""Assemble or validate the private GameCubicle Steam Deck preview ZIP."""

from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import zipfile
import zlib

sys.dont_write_bytecode = True

from deck_build import inspect_core, libretro_notice
from game_inputs import strict_json


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = "GameCubicle Steam Deck Preview"
CORE = "gamecubicle_libretro.so"
DOL = "GameCubicle Paddle.dol"
MANIFEST = "SHA256SUMS"
HEADER_SHA256 = "bd3398d29c3763d18617087020ff56b5450a48a63123403a4b674f8e79947acb"
TEXT_LIMIT = 512 * 1024
CORE_LIMIT = 16 * 1024 * 1024
ARCHIVE_LIMIT = 17 * 1024 * 1024
REPO_MEMBERS = {
    "LICENSE": "LICENSE",
    "README.md": "libretro/deck/README.md",
    "es_systems.xml": "libretro/deck/es_systems.xml",
    "gamecubicle_libretro.info": "libretro/gamecubicle_libretro.info",
    "install-on-deck.sh": "libretro/deck/install-on-deck.sh",
    "launch-retroarch.sh": "libretro/deck/launch-retroarch.sh",
}
MEMBERS = frozenset((*REPO_MEMBERS, CORE, DOL, "LIBRETRO-NOTICE.txt", "OPENSSL-NOTICE.txt"))
EXECUTABLES = frozenset(("install-on-deck.sh", "launch-retroarch.sh"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def mode_for(name):
    return 0o755 if name in EXECUTABLES else 0o644


def read_input(path, limit):
    """Bound the read and refuse a final symlink, FIFO, or changing file."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode), f"regular input required: {path.name}")
        require(0 < before.st_size <= limit, f"input outside size bounds: {path.name}")
        data = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        require(len(data) == before.st_size and before.st_size == after.st_size and
                before.st_mtime_ns == after.st_mtime_ns and before.st_ctime_ns == after.st_ctime_ns,
                f"input changed during read: {path.name}")
        return data


def identity(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}


def build_material(path):
    record = strict_json(read_input(path / "build.json", TEXT_LIMIT))
    core = read_input(path / CORE, CORE_LIMIT)
    require(isinstance(record, dict) and record.get("schema") == "gamecubicle.deck-build.v1" and
            identity(core) == record.get("core"), "core differs from the Linux build record")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-package-core-") as scratch:
        captured = Path(scratch) / CORE
        captured.write_bytes(core)
        require(inspect_core(captured) == record.get("abi"), "core ABI differs from the Linux build record")
    require(record.get("libretro_header", {}).get("sha256") == HEADER_SHA256 and
            record.get("openssl", {}).get("package") == "libssl-dev:amd64",
            "unrecognized build provenance")
    return record, core

def admitted_dol():
    admission = strict_json(read_input(ROOT / "fixtures/game-desktop/admission.json", TEXT_LIMIT))
    require(isinstance(admission, dict) and isinstance(admission.get("producer"), dict),
            "DOL admission record is invalid")
    return admission["producer"]["dol"]


def manifest(payloads):
    return "".join(
        f"{identity(payloads[name])['sha256']}  {name}\n" for name in sorted(MEMBERS)
    ).encode("ascii")


def validate_members(payloads, build=None):
    require(set(payloads) == MEMBERS | {MANIFEST}, "archive member inventory mismatch")
    actual_rows = payloads[MANIFEST].splitlines()
    require(sorted(actual_rows) == sorted(manifest(payloads).splitlines()), "archive member checksum mismatch")
    require(identity(payloads[DOL]) == admitted_dol(), "DOL does not match the local admission")
    core = payloads[CORE]
    require(core.startswith(b"\x7fELF\x02\x01") and core[16:20] == b"\x03\x00\x3e\x00",
            "Linux x86-64 ELF shared library required")
    if build is not None:
        record, expected_core = build
        require(payloads[CORE] == expected_core, "archive core differs from the Linux build record")
        require(identity(payloads["LIBRETRO-NOTICE.txt"]) == record.get("libretro_notice") and
                identity(payloads["OPENSSL-NOTICE.txt"]) == record["openssl"].get("notice"),
                "archive license notice differs from the Linux build record")
        for name, source in REPO_MEMBERS.items():
            require(payloads[name] == read_input(ROOT / source, TEXT_LIMIT),
                    f"archive member differs from the launch source: {name}")


def read_archive(data, build=None):
    """Verify exact names and file data before creating any filesystem entries."""
    with zipfile.ZipFile(BytesIO(data)) as archive:
        payloads = {}
        seen = set()
        for entry in archive.infolist():
            name = entry.filename.removeprefix(PACKAGE_DIR + "/")
            require(entry.orig_filename == entry.filename and entry.filename not in seen,
                    "invalid or duplicate archive member")
            seen.add(entry.filename)
            if entry.filename == PACKAGE_DIR + "/":
                require(entry.file_size == 0 and entry.external_attr >> 16 == stat.S_IFDIR | 0o755,
                        "invalid archive root directory")
                continue
            require(entry.filename == f"{PACKAGE_DIR}/{name}" and name in MEMBERS | {MANIFEST},
                    "unexpected archive member")
            require(entry.create_system == 3 and entry.external_attr >> 16 == stat.S_IFREG | mode_for(name),
                    f"archive file type or mode mismatch: {name}")
            cap = CORE_LIMIT if name == CORE else TEXT_LIMIT
            require(0 < entry.file_size <= cap and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and not entry.flag_bits & 1, f"archive member outside supported bounds: {name}")
            with archive.open(entry) as stream:
                payload = stream.read(cap + 1)
            require(len(payload) == entry.file_size, f"archive member size mismatch: {name}")
            payloads[name] = payload
    validate_members(payloads, build)
    return payloads


def extract(payloads, target):
    """Create a new private destination and materialize only verified members."""
    target.mkdir(mode=0o700)
    try:
        root = target / PACKAGE_DIR
        root.mkdir(mode=0o755)
        for name, payload in payloads.items():
            path = root / name
            with path.open("xb") as stream:
                stream.write(payload)
                os.fchmod(stream.fileno(), mode_for(name))
    except BaseException:
        shutil.rmtree(target)
        raise


def write_archive(path, payloads, build):
    """Publish the fully validated archive without overwriting an existing file."""
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".deck-package-") as temporary:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name in sorted(payloads):
                entry = zipfile.ZipInfo(f"{PACKAGE_DIR}/{name}")
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | mode_for(name)) << 16
                archive.writestr(entry, payloads[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        temporary.flush()
        temporary.seek(0)
        data = temporary.read(ARCHIVE_LIMIT + 1)
        require(len(data) <= ARCHIVE_LIMIT, "ZIP exceeds archive size bound")
        read_archive(data, build)
        os.link(temporary.name, path)
        return data


def assemble(build, dol, header, openssl_notice):
    payloads = {name: read_input(ROOT / source, TEXT_LIMIT) for name, source in REPO_MEMBERS.items()}
    material = build_material(build)
    record, payloads[CORE] = material
    payloads[DOL] = read_input(dol, TEXT_LIMIT)
    header_bytes = read_input(header, TEXT_LIMIT)
    require(identity(header_bytes) == record["libretro_header"], "libretro header differs from the Linux build record")
    payloads["LIBRETRO-NOTICE.txt"] = libretro_notice(header_bytes)
    notice = read_input(openssl_notice, TEXT_LIMIT)
    require(identity(notice) == record["openssl"]["notice"], "OpenSSL notice differs from the Linux build record")
    payloads["OPENSSL-NOTICE.txt"] = notice
    payloads[MANIFEST] = manifest(payloads)
    validate_members(payloads, material)
    return payloads, material


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, help="Linux build directory and build record")
    parser.add_argument("--dol", type=Path, help="explicit local Paddle DOL")
    parser.add_argument("--libretro-header", type=Path)
    parser.add_argument("--openssl-notice", type=Path)
    parser.add_argument("--output", type=Path, help="new ZIP file")
    parser.add_argument("--verify", type=Path, help="validate an existing ZIP")
    parser.add_argument("--extract-to", type=Path, help="new directory for validated extraction")
    args = parser.parse_args()
    if args.verify:
        if any((args.dol, args.libretro_header, args.openssl_notice, args.output)):
            parser.error("--verify accepts only optional --build and --extract-to")
        if args.extract_to and not args.build:
            parser.error("verified extraction requires the trusted --build directory")
    elif args.extract_to or not all((args.build, args.dol, args.libretro_header, args.openssl_notice, args.output)):
        parser.error("assembly requires --build, --dol, --libretro-header, --openssl-notice and --output")
    try:
        if args.verify:
            data = read_input(args.verify, ARCHIVE_LIMIT)
            payloads = read_archive(data, build_material(args.build) if args.build else None)
            if args.extract_to:
                extract(payloads, args.extract_to)
        else:
            payloads, material = assemble(args.build, args.dol, args.libretro_header, args.openssl_notice)
            data = write_archive(args.output, payloads, material)
    except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile, zlib.error) as error:
        parser.exit(1, f"Deck package refused: {error}\n")
    print(json.dumps({**identity(data), "core": identity(payloads[CORE]), "dol": identity(payloads[DOL]),
                      "members": sorted(payloads)}, sort_keys=True))


if __name__ == "__main__":
    main()
