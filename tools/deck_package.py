#!/usr/bin/env python3
"""Assemble or validate the private GameCubicle preview ZIPs."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import stat
import struct
import sys
import tempfile
import zipfile
import zlib

sys.dont_write_bytecode = True

from deck_build import inspect_core, libretro_notice
import deck_export
from game_inputs import strict_json


ROOT = Path(__file__).resolve().parents[1]
CORE = "gamecubicle_libretro.so"
DOL = "GameCubicle Paddle.dol"
MANIFEST = "SHA256SUMS"
HEADER_SHA256 = "bd3398d29c3763d18617087020ff56b5450a48a63123403a4b674f8e79947acb"
TEXT_LIMIT = 512 * 1024
CORE_LIMIT = 16 * 1024 * 1024
ARCHIVE_LIMIT = 17 * 1024 * 1024
EXECUTABLES = frozenset(("install-on-deck.sh", "launch-retroarch.sh"))


@dataclass(frozen=True)
class Profile:
    """One closed archive layout: its root directory and where members come from."""

    package_dir: str
    repo_members: dict
    has_dol: bool

    @property
    def members(self):
        return frozenset((*self.repo_members, CORE, "LIBRETRO-NOTICE.txt", "OPENSSL-NOTICE.txt",
                          *((DOL,) if self.has_dol else ())))


PREVIEW = Profile("GameCubicle Steam Deck Preview", {
    "LICENSE": "LICENSE",
    "README.md": "libretro/deck/README.md",
    "es_systems.xml": "libretro/deck/es_systems.xml",
    "gamecubicle_libretro.info": "libretro/gamecubicle_libretro.info",
    "install-on-deck.sh": "libretro/deck/install-on-deck.sh",
    "launch-retroarch.sh": "libretro/deck/launch-retroarch.sh",
}, has_dol=True)
CORE_ONLY = Profile("GameCubicle Core Preview", {
    "LICENSE": "LICENSE",
    "README.md": "libretro/deck-core/README.md",
    "es_systems.xml": "libretro/deck/es_systems.xml",
    "gamecubicle_libretro.info": "libretro/gamecubicle_libretro.info",
    "install-on-deck.sh": "libretro/deck-core/install-on-deck.sh",
    "launch-retroarch.sh": "libretro/deck-core/launch-retroarch.sh",
}, has_dol=False)
PROFILES = {"preview": PREVIEW, "core-only": CORE_ONLY}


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


def manifest(payloads, profile=PREVIEW):
    return "".join(
        f"{identity(payloads[name])['sha256']}  {name}\n" for name in sorted(profile.members)
    ).encode("ascii")


def check_export_binding(record, export_sha256):
    require(record.get("source_export") == {"inventory_sha256": export_sha256},
            "build record does not come from this source export")


def validate_members(payloads, build=None, profile=PREVIEW):
    require(set(payloads) == profile.members | {MANIFEST}, "archive member inventory mismatch")
    actual_rows = payloads[MANIFEST].splitlines()
    require(sorted(actual_rows) == sorted(manifest(payloads, profile).splitlines()),
            "archive member checksum mismatch")
    if profile.has_dol:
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
        for name, source in profile.repo_members.items():
            require(payloads[name] == read_input(ROOT / source, TEXT_LIMIT),
                    f"archive member differs from the launch source: {name}")


def check_layout(data):
    """Refuse any byte that the member records do not account for.

    zipfile itself skips prepended bytes and bytes after a member's deflate
    stream, so a file could travel in either without being a member.
    """
    def expect(condition):
        require(condition, "archive layout carries bytes outside its members")

    end = len(data) - 22
    expect(end >= 0)
    signature, disk, start_disk, disk_count, count, size, directory, comment = struct.unpack(
        "<4s4H2LH", data[end:])
    expect(signature == b"PK\x05\x06" and disk == start_disk == comment == 0 and disk_count == count
           and directory + size == end)
    central, local = directory, 0
    for _ in range(count):
        expect(central + 46 <= end)
        (signature, _, _, flags, method, _, _, crc, packed, unpacked, name_size, extra, comment,
         disk, _, _, offset) = struct.unpack_from("<4s6H3L5H2L", data, central)
        expect(signature == b"PK\x01\x02" and flags == extra == comment == disk == 0 and offset == local)
        name = data[central + 46:central + 46 + name_size]
        central += 46 + name_size
        expect(central <= end and local + 30 + name_size <= directory)
        header = struct.unpack_from("<4s5H3L2H", data, local)
        expect(header[:4:2] == (b"PK\x03\x04", 0) and header[3] == method and
               header[6:] == (crc, packed, unpacked, name_size, 0) and
               data[local + 30:local + 30 + name_size] == name)
        start = local + 30 + name_size
        local = start + packed
        expect(local <= directory)
        if method == zipfile.ZIP_DEFLATED:
            inflater = zlib.decompressobj(-zlib.MAX_WBITS)
            inflater.decompress(data[start:local], CORE_LIMIT + 1)
            expect(inflater.eof and not inflater.unused_data)
        else:
            expect(method == zipfile.ZIP_STORED and packed == unpacked)
    expect(central == end and local == directory)


def read_archive(data, build=None, profile=PREVIEW):
    """Verify exact names and file data before creating any filesystem entries."""
    if not profile.has_dol:
        check_layout(data)
    with zipfile.ZipFile(BytesIO(data)) as archive:
        payloads = {}
        seen = set()
        for entry in archive.infolist():
            name = entry.filename.removeprefix(profile.package_dir + "/")
            require(entry.orig_filename == entry.filename and entry.filename not in seen,
                    "invalid or duplicate archive member")
            seen.add(entry.filename)
            if entry.filename == profile.package_dir + "/":
                require(entry.file_size == 0 and entry.external_attr >> 16 == stat.S_IFDIR | 0o755,
                        "invalid archive root directory")
                continue
            require(entry.filename == f"{profile.package_dir}/{name}" and name in profile.members | {MANIFEST},
                    f"unexpected archive member: {entry.filename}")
            require(entry.create_system == 3 and entry.external_attr >> 16 == stat.S_IFREG | mode_for(name),
                    f"archive file type or mode mismatch: {name}")
            cap = CORE_LIMIT if name == CORE else TEXT_LIMIT
            require(0 < entry.file_size <= cap and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and not entry.flag_bits & 1, f"archive member outside supported bounds: {name}")
            with archive.open(entry) as stream:
                payload = stream.read(cap + 1)
            require(len(payload) == entry.file_size, f"archive member size mismatch: {name}")
            payloads[name] = payload
    validate_members(payloads, build, profile)
    return payloads


def extract(payloads, target, profile=PREVIEW):
    """Create a new private destination and materialize only verified members."""
    target.mkdir(mode=0o700)
    try:
        root = target / profile.package_dir
        root.mkdir(mode=0o755)
        for name, payload in payloads.items():
            path = root / name
            with path.open("xb") as stream:
                stream.write(payload)
                os.fchmod(stream.fileno(), mode_for(name))
    except BaseException:
        shutil.rmtree(target)
        raise


def write_archive(path, payloads, build, profile=PREVIEW):
    """Publish the fully validated archive without overwriting an existing file."""
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".deck-package-") as temporary:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name in sorted(payloads):
                entry = zipfile.ZipInfo(f"{profile.package_dir}/{name}")
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | mode_for(name)) << 16
                archive.writestr(entry, payloads[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        temporary.flush()
        temporary.seek(0)
        data = temporary.read(ARCHIVE_LIMIT + 1)
        require(len(data) <= ARCHIVE_LIMIT, "ZIP exceeds archive size bound")
        read_archive(data, build, profile)
        os.link(temporary.name, path)
        return data


def assemble(build, dol, header, openssl_notice, profile=PREVIEW, export_sha256=None):
    if not profile.has_dol:
        deck_export.verify(ROOT, export_sha256)
    payloads = {name: read_input(ROOT / source, TEXT_LIMIT) for name, source in profile.repo_members.items()}
    material = build_material(build)
    record, payloads[CORE] = material
    if profile.has_dol:
        payloads[DOL] = read_input(dol, TEXT_LIMIT)
    else:
        check_export_binding(record, export_sha256)
    header_bytes = read_input(header, TEXT_LIMIT)
    require(identity(header_bytes) == record["libretro_header"], "libretro header differs from the Linux build record")
    payloads["LIBRETRO-NOTICE.txt"] = libretro_notice(header_bytes)
    notice = read_input(openssl_notice, TEXT_LIMIT)
    require(identity(notice) == record["openssl"]["notice"], "OpenSSL notice differs from the Linux build record")
    payloads["OPENSSL-NOTICE.txt"] = notice
    payloads[MANIFEST] = manifest(payloads, profile)
    validate_members(payloads, material, profile)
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
    parser.add_argument("--profile", choices=sorted(PROFILES), default="preview",
                        help="archive layout; never inferred from the ZIP")
    parser.add_argument("--export-sha256", help="source export the core-only build must come from")
    args = parser.parse_args()
    profile = PROFILES[args.profile]
    if not profile.has_dol and args.dol:
        parser.error("core-only packaging accepts no --dol")
    if profile.has_dol and args.export_sha256:
        parser.error("--export-sha256 applies only to the core-only profile")
    if args.verify:
        if any((args.dol, args.libretro_header, args.openssl_notice, args.output, args.export_sha256)):
            parser.error("--verify accepts only --profile, optional --build and --extract-to")
        if not profile.has_dol and not args.build:
            parser.error("core-only verification requires the trusted --build directory")
        if args.extract_to and not args.build:
            parser.error("verified extraction requires the trusted --build directory")
    else:
        inputs = [args.build, args.libretro_header, args.openssl_notice, args.output,
                  args.dol if profile.has_dol else args.export_sha256]
        if args.extract_to or not all(inputs):
            own = "--dol" if profile.has_dol else "--export-sha256"
            parser.error(f"assembly requires --build, {own}, --libretro-header, --openssl-notice and --output")
    try:
        if args.verify:
            data = read_input(args.verify, ARCHIVE_LIMIT)
            material = build_material(args.build) if args.build else None
            payloads = read_archive(data, material, profile)
            if args.extract_to:
                extract(payloads, args.extract_to, profile)
        else:
            payloads, material = assemble(args.build, args.dol, args.libretro_header, args.openssl_notice,
                                          profile, args.export_sha256)
            data = write_archive(args.output, payloads, material, profile)
    except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile, zlib.error) as error:
        parser.exit(1, f"Deck package refused: {error}\n")
    report = {**identity(data), "core": identity(payloads[CORE]), "members": sorted(payloads)}
    if profile.has_dol:
        report["dol"] = identity(payloads[DOL])
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
