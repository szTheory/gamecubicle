#!/usr/bin/env python3
"""Build and exercise the desktop player against initial and relocated installs."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True

import build_game_desktop as fixture
from check_game_desktop import read_dol


def run(args, *, env=None, expected=None):
    proc = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          env=env, timeout=30, check=False)
    if expected is None:
        if proc.returncode != 0:
            raise ValueError(f"{Path(args[0]).name} failed: {proc.stdout.strip()} {proc.stderr.strip()}")
    else:
        if proc.returncode != 1 or expected not in proc.stderr or proc.stdout:
            raise ValueError(f"expected {expected!r}, observed status {proc.returncode}: "
                             f"{proc.stdout.strip()} {proc.stderr.strip()}")
    return proc.stdout.strip()


def read_selection(build, prefix, sdl_dir):
    chosen = (build / "consumer-inputs-Release.txt").read_text().splitlines()
    package, archive, sdl = (Path(value).resolve(strict=True) for value in chosen)
    prefix = prefix.resolve(strict=True)
    # SDL_DIR is .../lib/cmake/SDL3 and the imported binary belongs to that SDL prefix.
    sdl_prefix = sdl_dir.resolve(strict=True).parents[2]
    if not package.is_relative_to(prefix) or not archive.is_relative_to(prefix):
        raise ValueError("GameCubicle import was outside the selected prefix")
    if not sdl.is_relative_to(sdl_prefix):
        raise ValueError("SDL import was outside the selected 3.4.22 prefix")
    return {"archive": archive.name, "sdl_library": sdl.name}


def build_player(source, build, prefix, sdl_dir):
    configs = list(prefix.glob("**/GameCubicleConfig.cmake"))
    if len(configs) != 1:
        raise ValueError("expected one installed GameCubicle CMake package")
    run(["cmake", "-S", source, "-B", build, "-DCMAKE_BUILD_TYPE=Release",
         f"-DGameCubicle_DIR={configs[0].parent}", f"-DSDL3_DIR={sdl_dir}",
         "-DGAMECUBICLE_DESKTOP_TESTS=ON"])
    run(["cmake", "--build", build, "--config", "Release"])
    return read_selection(build, prefix, sdl_dir)


def exercise(build, dol, malformed, unadmitted, *, controls):
    env = os.environ | {"SDL_VIDEO_DRIVER": "dummy", "SDL_AUDIO_DRIVER": "dummy"}
    smoke = build / "desktop_smoke"
    cli = build / "gamecubicle-desktop"
    line = run([smoke, dol], env=env)
    if not line.startswith("desktop_smoke_pass ") or "pcm_frames=4800 " not in line:
        raise ValueError("missing successful SDL smoke result")
    if controls:
        for control, diagnostic in {
            "state": "state",
            "pixels": "pixels",
            "missing-cue": "missing_guest_cue",
            "muted": "muted_delivery",
            "stale": "stale_audio",
            "unknown": "harness_control",
        }.items():
            run([smoke, dol, control], env=env, expected=f"desktop_smoke:{diagnostic}")
        run([cli, malformed], env=env, expected="load DOL: malformed content")
        run([cli, unadmitted], env=env, expected="file does not match the admitted game")
        run([cli, dol], env=env | {"SDL_VIDEO_DRIVER": "gamecubicle-test-missing"},
            expected="initialize video:")
        run([cli, dol], env=env | {"SDL_AUDIO_DRIVER": "gamecubicle-test-missing"},
            expected="initialize audio:")
    return line


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core-build", type=Path, required=True)
    parser.add_argument("--sdl-dir", type=Path, required=True)
    parser.add_argument("dol", type=Path)
    args = parser.parse_args()
    start = time.monotonic()
    try:
        dol = read_dol(args.dol)
        admission = json.loads((fixture.FIXTURE / "admission.json").read_text())
        fixture.require(fixture.identity(dol) == admission["producer"]["dol"], "DOL identity mismatch")
        with tempfile.TemporaryDirectory(prefix="gamecubicle-desktop-package-") as directory:
            root = Path(directory)
            source = root / "source"
            shutil.copytree(fixture.ROOT / "desktop", source)
            initial = root / "initial-prefix"
            relocated = root / "relocated-prefix"
            valid = root / "exact.dol"
            malformed = root / "malformed.dol"
            unadmitted = root / "unadmitted.dol"
            valid.write_bytes(dol)
            malformed.write_bytes(b"not a DOL")
            altered = bytearray(dol)
            altered[-1] ^= 1
            unadmitted.write_bytes(altered)
            run(["cmake", "--install", args.core_build.resolve(), "--prefix", initial, "--config", "Release"])
            first_build = root / "first-build"
            second_build = root / "relocated-build"
            first = build_player(source, first_build, initial, args.sdl_dir)
            first_result = exercise(first_build, valid, malformed, unadmitted, controls=False)
            initial.rename(relocated)
            if initial.exists():
                raise ValueError("old install prefix still exists")
            second = build_player(source, second_build, relocated, args.sdl_dir)
            second_result = exercise(second_build, valid, malformed, unadmitted, controls=True)
            if first != second or first_result != second_result:
                raise ValueError("relocated consumer observations changed")
            print(json.dumps({"result": first_result, "package": first, "install_builds": 2,
                              "negative_controls": 10, "host_seconds": round(time.monotonic()-start, 3)},
                             sort_keys=True))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as err:
        parser.exit(1, f"desktop package check failed: {err}\n")


if __name__ == "__main__":
    main()
