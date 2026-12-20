#!/usr/bin/env python3
"""Build the locally verifiable Linux x86-64 libretro candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from bounded_process import run_tool


ROOT = Path(__file__).resolve().parents[1]
CORE_NAME = "gamecubicle_libretro.so"
SMOKE_NAME = "libretro_smoke"
MAX_BINARY_SIZE = 32 * 1024 * 1024
MAX_SOURCE_SIZE = 1024 * 1024
MAX_CRYPTO_ARCHIVE_SIZE = 64 * 1024 * 1024
MAX_GLIBC = (2, 34)
OPENSSL_NOTICE = Path("/usr/share/doc/libssl-dev/copyright")
EXPORTS = {
    "retro_api_version", "retro_cheat_reset", "retro_cheat_set", "retro_deinit",
    "retro_get_memory_data", "retro_get_memory_size", "retro_get_region",
    "retro_get_system_av_info", "retro_get_system_info", "retro_init",
    "retro_load_game", "retro_load_game_special", "retro_reset", "retro_run",
    "retro_serialize", "retro_serialize_size", "retro_set_audio_sample",
    "retro_set_audio_sample_batch", "retro_set_controller_port_device",
    "retro_set_environment", "retro_set_input_poll", "retro_set_input_state",
    "retro_set_video_refresh", "retro_unload_game", "retro_unserialize",
}


def read_regular(path, limit):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
            raise ValueError(f"expected a nonempty bounded regular file: {path.name}")
        data = stream.read(limit + 1)
        if len(data) != info.st_size:
            raise ValueError(f"file changed while reading: {path.name}")
    return data


def identity(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}


def run(command, *, cwd=None, env=None, timeout=30):
    status, output = run_tool(
        command, cwd, env, timeout=timeout, output_limit=256 * 1024
    )
    if status != 0:
        raise ValueError(f"{Path(command[0]).name} exited {status}: {output.strip()}")
    return output


def inspect_core(path, *, env=None):
    """Validate the file's shared-object ABI without loading it."""
    path = Path(path).absolute()
    data = read_regular(path, MAX_BINARY_SIZE)
    # ELF64, little endian, current version, ET_DYN, EM_X86_64.
    if len(data) < 64 or data[:7] != b"\x7fELF\x02\x01\x01" or data[16:20] != b"\x03\x00\x3e\x00":
        raise ValueError("expected a Linux x86-64 ELF shared object")
    if env is None:
        env = {**os.environ, "LC_ALL": "C"}
    program = run(["readelf", "-W", "-l", path], env=env)
    if re.search(r"(?m)^\s*INTERP\s", program):
        raise ValueError("an executable interpreter is not allowed in the core")
    dynamic = run(["readelf", "-W", "-d", path], env=env)
    needed = re.findall(r"\(NEEDED\).*?\[([^\]\n]+)\]", dynamic)
    if needed != ["libc.so.6"]:
        raise ValueError(f"unapproved dynamic dependencies: {needed!r}")
    if re.search(r"\((?:RPATH|RUNPATH|TEXTREL)\)", dynamic):
        raise ValueError("embedded runtime library search path or text relocation is not allowed")
    version_info = run(["readelf", "-W", "-V", path], env=env)
    versions = set(re.findall(r"\bName:\s+(\S+)", version_info))
    if not versions or any(not re.fullmatch(r"GLIBC_\d+(?:\.\d+)+", version) for version in versions):
        raise ValueError("expected only numbered glibc requirements")
    greatest = max(tuple(map(int, version[6:].split("."))) for version in versions)
    if greatest > MAX_GLIBC:
        raise ValueError(f"glibc requirement exceeds {'.'.join(map(str, MAX_GLIBC))}")
    symbols = run(["nm", "-D", "-g", "--defined-only", "--format=posix", path], env=env)
    rows = [line.split() for line in symbols.splitlines() if line.strip()]
    exports = {row[0] for row in rows}
    if len(rows) != len(EXPORTS) or exports != EXPORTS or any(len(row) < 2 or row[1] != "T" for row in rows):
        missing = ", ".join(sorted(EXPORTS - exports))
        extra = ", ".join(sorted(exports - EXPORTS))
        raise ValueError(f"wrong libretro export surface (missing: {missing}; extra: {extra})")
    if identity(read_regular(path, MAX_BINARY_SIZE)) != identity(data):
        raise ValueError("core changed during ABI inspection")
    return {
        "format": "ELF64",
        "architecture": "x86_64",
        "dynamic_dependencies": needed,
        "minimum_glibc": ".".join(map(str, greatest)),
        "exports": sorted(exports),
    }


def source_roster(source):
    """The closed list of files the candidate build reads from a source tree."""
    return (
        "VERSION",
        "CMakeLists.txt",
        "cmake/GameCubicleConfig.cmake.in",
        "include/gamecubicle/gamecubicle.h",
        "libretro/CMakeLists.txt",
        "libretro/core.c",
        "libretro/smoke.c",
        "tools/bounded_process.py",
        "tools/deck_build.py",
        *(p.relative_to(source).as_posix() for p in sorted((source / "src").glob("*.c"))),
        *(p.relative_to(source).as_posix() for p in sorted((source / "src").glob("*.h"))),
    )


def snapshot_sources(source, target):
    inputs = {}
    for rel in source_roster(source):
        data = read_regular(source / rel, MAX_SOURCE_SIZE)
        file = target / rel
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        inputs[rel] = identity(data)
    return inputs


def cache_path(build, key):
    cache = (build / "CMakeCache.txt").read_text(encoding="utf-8")
    match = re.search(rf"^{re.escape(key)}:FILEPATH=(.+)$", cache, re.MULTILINE)
    if not match:
        raise ValueError(f"CMake did not identify {key}")
    path = Path(match[1])
    if not path.is_absolute():
        raise ValueError(f"CMake did not select an absolute {key}")
    return path.resolve(strict=True)


def libretro_notice(header):
    lines = header.decode("utf-8").splitlines()
    first = lines.index(" * Copyright (C) 2010-2024 The RetroArch team")
    last = lines.index(" */", first)
    return ("\n".join(line.removeprefix(" *").removeprefix(" ") for line in lines[first:last]) + "\n").encode()


def packaged_openssl(crypto, notice, env):
    notice = notice.resolve(strict=True)
    package = "libssl-dev:amd64"
    for path in (crypto, notice):
        owner = run(["dpkg-query", "-S", path], env=env).strip()
        if owner != f"{package}: {path}":
            raise ValueError(f"OpenSSL archive and notice must belong to {package}: {path.name}")
    version = run(["dpkg-query", "-W", "-f=${Version}", package], env=env).strip()
    return {"package": package, "version": version, "notice": identity(read_regular(notice, MAX_SOURCE_SIZE))}


def compile_candidate(work, header_bytes, header_record, openssl_notice, exported=None):
    source = work / "source"
    inputs = snapshot_sources(ROOT, source)
    if exported is not None:
        for rel, row in inputs.items():
            if exported.get(rel) != row:
                raise ValueError(f"export file changed after verification: {rel}")
    pin = re.search(
        r'if\(NOT header_sha STREQUAL "([0-9a-f]{64})"\)',
        (source / "libretro/CMakeLists.txt").read_text(encoding="utf-8"),
    )
    if not pin or header_record["sha256"] != pin[1]:
        raise ValueError("libretro.h differs from the reviewed libretro API pin")
    header_dir = work / "libretro-api"
    header_dir.mkdir()
    (header_dir / "libretro.h").write_bytes(header_bytes)
    for name in ("home", "tmp"):
        (work / name).mkdir()
    env = {
        "PATH": os.defpath,
        "LC_ALL": "C",
        "TZ": "UTC",
        "HOME": str(work / "home"),
        "TMPDIR": str(work / "tmp"),
    }
    compiler = shutil.which("cc", path=env["PATH"])
    if not compiler:
        raise ValueError("Linux C compiler cc is required")
    options = [
        "-G", "Unix Makefiles", "-DCMAKE_BUILD_TYPE=Release",
        f"-DCMAKE_C_COMPILER:FILEPATH={Path(compiler).resolve()}",
        "-DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF", "-DCMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY=OFF",
    ]

    def cmake(*args):
        run(["cmake", *args], cwd=work, env=env, timeout=120)

    native = work / "native"
    prefix = work / "prefix"
    cmake("-S", source, "-B", native, *options, "-DBUILD_TESTING=OFF",
          "-DGAMECUBICLE_SANITIZERS=OFF", "-DCMAKE_POSITION_INDEPENDENT_CODE=ON",
          "-DCMAKE_INSTALL_LIBDIR=lib")
    cmake("--build", native, "--target", "gamecubicle", "--parallel", "2")
    cmake("--install", native, "--prefix", prefix)
    package = prefix / "lib/cmake/GameCubicle"
    if not (package / "GameCubicleConfig.cmake").is_file():
        raise ValueError("expected the public GameCubicle package at the fresh prefix")
    adapter = work / "adapter"
    cmake("-S", source / "libretro", "-B", adapter, *options,
          f"-DGameCubicle_DIR={package}", f"-DLIBRETRO_INCLUDE_DIR={header_dir}",
          "-DGAMECUBICLE_LIBRETRO_TESTS=ON", "-DCMAKE_BUILD_RPATH_USE_ORIGIN=ON")
    cmake("--build", adapter, "--parallel", "2")

    core = adapter / CORE_NAME
    smoke = adapter / SMOKE_NAME
    core_bytes = read_regular(core, MAX_BINARY_SIZE)
    abi = inspect_core(core, env=env)
    if identity(read_regular(core, MAX_BINARY_SIZE)) != identity(core_bytes):
        raise ValueError("core changed before capture")
    crypto = cache_path(adapter, "OPENSSL_CRYPTO_LIBRARY")
    if crypto.suffix != ".a":
        raise ValueError("OpenSSL Crypto must be statically linked")
    record = {
        "schema": "gamecubicle.deck-build.v1",
        "source_inputs": inputs,
        "libretro_header": header_record,
        "libretro_notice": identity(libretro_notice(header_bytes)),
        "openssl": packaged_openssl(crypto, openssl_notice, env),
        "installed_archive": identity(read_regular(prefix / "lib/libgamecubicle.a", MAX_BINARY_SIZE)),
        "openssl_static_archive": identity(read_regular(crypto, MAX_CRYPTO_ARCHIVE_SIZE)),
        "tools": {
            name: run(command, cwd=work, env=env).splitlines()[0]
            for name, command in {
                "cc": [compiler, "--version"],
                "cmake": ["cmake", "--version"],
                "make": ["make", "--version"],
                "readelf": ["readelf", "--version"],
                "nm": ["nm", "--version"],
                "libc6-dev": ["dpkg-query", "-W", "-f=${Version}", "libc6-dev:amd64"],
            }.items()
        },
        "abi": abi,
        "core": identity(core_bytes),
        "smoke": identity(read_regular(smoke, MAX_BINARY_SIZE)),
    }
    return core_bytes, read_regular(smoke, MAX_BINARY_SIZE), record


def build(header, output, openssl_notice=OPENSSL_NOTICE, export_sha256=None):
    exported = None
    if export_sha256 is not None:
        from deck_export import verify  # local import: deck_export imports this module

        exported = verify(ROOT, export_sha256)
    if platform.system() != "Linux" or platform.machine() not in {"x86_64", "amd64"}:
        raise ValueError("candidate build requires Linux x86-64")
    if header.name != "libretro.h":
        raise ValueError("expected a path to libretro.h")
    output = output.parent.resolve(strict=True) / output.name
    if os.path.lexists(output):
        raise ValueError("candidate output directory already exists")
    header_bytes = read_regular(header, MAX_SOURCE_SIZE)
    with tempfile.TemporaryDirectory(prefix=".gamecubicle-deck-build-", dir=output.parent) as temporary:
        work = Path(temporary)
        core, smoke, record = compile_candidate(
            work, header_bytes, identity(header_bytes), openssl_notice, exported)
        if exported is not None:
            record["source_export"] = {"inventory_sha256": export_sha256}
        staging = work / "publish"
        staging.mkdir()
        (staging / CORE_NAME).write_bytes(core)
        (staging / SMOKE_NAME).write_bytes(smoke)
        (staging / SMOKE_NAME).chmod(0o755)
        (staging / "build.json").write_text(
            json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        # Reserve the destination with mkdir, so overlapping builds cannot replace it.
        output.mkdir(mode=0o700)
        try:
            staging.rename(output)
        except OSError:
            output.rmdir()
            raise
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--libretro-header", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--inspect", type=Path, metavar="CORE")
    parser.add_argument("--openssl-notice", type=Path, default=OPENSSL_NOTICE)
    parser.add_argument("--export-sha256", help="build from a verified source export")
    args = parser.parse_args()
    if args.inspect is not None and (args.libretro_header is not None or args.output is not None
                                     or args.export_sha256 is not None):
        parser.error("--inspect cannot be combined with build arguments")
    if args.inspect is None and (args.libretro_header is None or args.output is None):
        parser.error("build requires --libretro-header and --output")
    try:
        if args.inspect is not None:
            result = inspect_core(args.inspect)
        else:
            result = build(args.libretro_header, args.output, args.openssl_notice, args.export_sha256)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"deck build: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
