#!/usr/bin/env python3
"""Install the core-only preview ZIP in an isolated home and check what it shows.

Run on Linux x86-64 from a trusted checkout, after deck_rehearse.sh. The DOL is
supplied by path and is never copied into the repository, export or ZIP.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

sys.dont_write_bytecode = True

from deck_candidate import (CORE, PATH, RETROARCH_CONFIG, command, publish, read_png, require,
                            sha, write_script)
import deck_export
from deck_package import (ARCHIVE_LIMIT, CORE_ONLY, TEXT_LIMIT, admitted_dol, identity,
                          read_input)
from game_inputs import strict_json


ROOT = Path(__file__).resolve().parents[1]
INFO = "gamecubicle_libretro.info"
LAUNCHER = "launch-retroarch.sh"
# RetroArch 1.14.0 reads this key, not screenshot_gpu. With its default the PNG
# is the scaled window surface, saved upside down, not the frame it was given.
FRONTEND_CONFIG = RETROARCH_CONFIG + 'video_gpu_screenshot = "false"\n'
LOAD_MESSAGES = {
    "Paddle": "Loaded the exact Paddle demo through homebrew-gx-audio-1.",
}


def admit(path, expected):
    """Refuse a DOL that is not the admitted size and digest."""
    data = read_input(path, TEXT_LIMIT)
    require(identity(data) == expected, f"DOL does not match the admission: {path.name}")
    return data


def gray(luma):
    """core.c capture_frame: limited-range luma to one gray channel."""
    return max(0, min(255, (298 * (luma - 16) + 128) // 256))


def paddle_oracle():
    """The ready field from the frozen state row and lumas, never from a run.

    Positions follow expected_luma in tests/desktop_guest.c.
    """
    record = strict_json(read_input(ROOT / "fixtures/game-desktop/expectations.json", TEXT_LIMIT))
    state, lumas = record["state"][0], record["pixels"]
    _, paddle, ball_x, ball_y, score, _, _ = state

    def luma(x, y):
        if x // 2 == ball_x and y == ball_y:
            return lumas["ball_luma"]
        if y == 10 and paddle - 1 <= x // 2 <= paddle + 1:
            return lumas["paddle_luma"]
        if y == 1 and x % 4 < 2 and 0 < x // 4 <= min(score, 3):
            return lumas["score_luma"]
        if x < 2 or x >= 30 or y in (0, 11):
            return lumas["border_luma"]
        return lumas["background_luma"]

    return [[gray(luma(x, y)) for x in range(32)] for y in range(12)]


def check_picture(path, oracle):
    """Require the raw 32x12 frame, equal to the oracle at every pixel."""
    width, height, rows = read_png(path)
    require((width, height) == (32, 12), f"screenshot is {width}x{height}, expected the 32x12 frame")
    for y in range(12):
        for x in range(32):
            actual = tuple(rows[y][3 * x:3 * x + 3])
            expected = (oracle[y][x],) * 3
            require(actual == expected,
                    f"screen mismatch at x={x} y={y}: expected {expected}, actual {actual}")
    return {"width": width, "height": height, "sha256": sha(path)}


def install(bundle, work, env, dols):
    """Run the bundle's installer, then add each DOL the way a tester would."""
    home = Path(env["HOME"])
    esde, roms = home / "ES-DE data", home / "ROM Library"
    core_dir = home / ".local" / "share" / "gamecubicle"
    installed = {core_dir / name: bundle / name for name in (CORE, INFO, LAUNCHER)}

    command(["/bin/sh", bundle / "install-on-deck.sh", esde, roms], work, env)
    content = {}
    for title, data in dols.items():
        content[title] = roms / "gamecubicle" / f"GameCubicle {title}.dol"
        content[title].write_bytes(data)
    require(all(sha(dest) == sha(src) for dest, src in installed.items()),
            "installer changed a bundled file")
    return core_dir / LAUNCHER, core_dir / CORE, content


def frontend(title, launcher, core, dol, work, env, oracle):
    """Start the installed launcher with real RetroArch under Xvfb."""
    retroarch = shutil.which("retroarch", path=PATH)
    xvfb = shutil.which("xvfb-run", path=PATH)
    require(retroarch and xvfb, "real RetroArch and xvfb-run are required")
    config = work / "retroarch.cfg"
    config.write_text(FRONTEND_CONFIG)
    png = work / f"retroarch-{title.lower()}.png"
    args = [retroarch, "--verbose", "--config", config, "--max-frames=120", "--max-frames-ss",
            f"--max-frames-ss-path={png}"]
    probes = work / "frontend bin"
    probes.mkdir(exist_ok=True)
    write_script(probes / "flatpak", "#!/bin/sh\nexit 1\n")
    write_script(probes / "retroarch", "#!/bin/sh\nexec " + shlex.join(map(str, args)) + ' "$@"\n')
    headless_env = env | {"PATH": f"{probes}:{PATH}", "SDL_AUDIODRIVER": "dummy",
                          "SDL_RENDER_DRIVER": "software"}
    output = command([xvfb, "-a", launcher, dol], work, headless_env, timeout=45)
    require(f'Loading dynamic libretro core from: "{core}"' in output and
            LOAD_MESSAGES[title] in output and
            "Content ran for a total of:" in output and "Unloading core symbols" in output and
            "[libretro ERROR]" not in output and "Failed to initialize audio driver" not in output,
            f"RetroArch did not load, run and unload the installed core for {title}")
    log = work / f"retroarch-{title.lower()}.log"
    log.write_text(output + "\n")
    return check_picture(png, oracle), [(png, png.name), (log, log.name)]


def observe(args):
    output = args.output.absolute()
    require(not output.exists() and not output.is_symlink(), "observation output already exists")
    require(re.fullmatch(r"[0-9a-f]{40}", args.commit), "--commit must be 40 hex characters")
    export, build = args.export.resolve(), args.build.resolve()
    start = time.monotonic()
    timings = {}

    def timed(stage, since):
        timings[stage] = round(time.monotonic() - since, 3)
        return time.monotonic()

    with tempfile.TemporaryDirectory(prefix="gamecubicle-core-observe-") as scratch:
        work = Path(scratch)
        env = {"HOME": str(work / "isolated home"), "PATH": PATH, "LC_ALL": "C",
               "TMPDIR": str(work / "tmp")}
        Path(env["HOME"]).mkdir()
        Path(env["TMPDIR"]).mkdir()

        dols = {"Paddle": admit(args.paddle_dol, admitted_dol())}
        oracles = {"Paddle": paddle_oracle()}

        # The checkout vouches for the export before anything in it runs.
        deck_export.verify(export, args.export_sha256)
        archive = work / args.zip.name
        archive.write_bytes(read_input(args.zip, ARCHIVE_LIMIT))
        record_path = work / "build.json"
        record_path.write_bytes(read_input(build / "build.json", TEXT_LIMIT))
        extracted = work / "extracted"
        report = json.loads(command(
            [sys.executable, "-E", "-s", "-B", export / "tools" / "deck_package.py",
             "--profile", "core-only", "--verify", archive, "--export-sha256", args.export_sha256,
             "--build", build, "--extract-to", extracted], work, env))
        require(report["sha256"] == sha(archive), "archive receipt digest mismatch")
        bundle = extracted / CORE_ONLY.package_dir
        members = {path.relative_to(extracted).as_posix(): sha(path)
                   for path in sorted(bundle.iterdir())}
        mark = timed("verify_extract", start)

        launcher, core, content = install(bundle, work, env, dols)
        mark = timed("install", mark)

        pictures, artifacts = {}, []
        for title, dol in content.items():
            pictures[title], files = frontend(title, launcher, core, dol, work, env, oracles[title])
            artifacts += files
            mark = timed(f"frontend_{title.lower()}", mark)

        retroarch_version = command(["retroarch", "--version"], work, env).splitlines()[0]
        timings["total"] = round(time.monotonic() - start, 3)
        receipt = {
            "status": "passed",
            "commit": args.commit,
            "export_inventory_sha256": args.export_sha256,
            "archive": {key: report[key] for key in ("sha256", "size_bytes", "members")},
            "members_sha256": members,
            "core_sha256": sha(core),
            "build_record_sha256": sha(record_path),
            "dol_sha256": {title: identity(data)["sha256"] for title, data in dols.items()},
            "pictures": pictures,
            "retroarch_version": retroarch_version,
            "python_version": platform.python_version(),
            "timings_seconds": timings,
        }
        receipt_path = work / "candidate.json"
        receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        publish(output, [(archive, archive.name), (record_path, "build.json"),
                         (receipt_path, "candidate.json"), *artifacts])
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", required=True, type=Path, help="source export directory")
    parser.add_argument("--export-sha256", required=True, help="inventory digest the caller recorded")
    parser.add_argument("--build", required=True, type=Path, help="Linux build directory")
    parser.add_argument("--zip", required=True, type=Path, help="core-only ZIP to install")
    parser.add_argument("--paddle-dol", required=True, type=Path)
    parser.add_argument("--commit", required=True, help="commit the export came from")
    parser.add_argument("--output", required=True, type=Path, help="new observation directory")
    args = parser.parse_args()
    try:
        result = observe(args)
    except (OSError, EOFError, ValueError, KeyError, IndexError, subprocess.SubprocessError,
            zlib.error) as exc:
        parser.exit(1, f"Core observation refused: {exc}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
