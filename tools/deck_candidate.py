#!/usr/bin/env python3
"""Build and exercise one exact private Linux libretro preview archive."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile
import zlib

sys.dont_write_bytecode = True
from bounded_process import run_tool
from deck_build import build as build_core

ROOT = Path(__file__).resolve().parents[1]
TITLE = "GameCubicle Steam Deck Preview"
CORE = "gamecubicle_libretro.so"
PADDLE = "GameCubicle Paddle.dol"
ARCHIVE = "gamecubicle-steam-deck-preview-linux-x86_64.zip"
COMMAND = "~/.local/share/gamecubicle/launch-retroarch.sh %ROM%"
PATH = "/usr/local/bin:/usr/bin:/bin"

RETROARCH_CONFIG = """video_driver = "sdl2"
video_vsync = "false"
video_fullscreen = "false"
video_scale = "3.0"
video_smooth = "false"
video_font_enable = "false"
screenshot_gpu = "false"
audio_driver = "sdl2"
input_driver = "sdl2"
input_joypad_driver = "sdl2"
menu_driver = "rgui"
midi_driver = "null"
config_save_on_exit = "false"
savestate_auto_save = "false"
savestate_auto_load = "false"
cheevos_enable = "false"
log_verbosity = "true"
"""


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def command(argv, cwd, env, *, timeout=30, expect=None):
    status, output = run_tool(argv, cwd, env, timeout=timeout, output_limit=256 * 1024)
    if expect is None:
        require(status == 0, f"{Path(argv[0]).name} failed ({status})\n{output.strip()}")
    else:
        require(status == 1 and expect in output,
                f"expected refusal {expect!r}, got status {status}\n{output.strip()}")
    return output.strip()


def script(name, args, work, env, *, timeout=30, expect=None):
    return command([sys.executable, ROOT / "tools" / name, *args], work, env,
                   timeout=timeout, expect=expect)


def write_script(path, text):
    path.write_text(text)
    path.chmod(0o700)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_png(path, base_width, base_height):
    """Decode a bounded screenshot into width, height and rows of RGB bytes.

    The image must be the expected base geometry times one integer scale 1..16.
    """
    require(path.is_file() and 32 < path.stat().st_size <= 512 * 1024, "missing or oversized screenshot")
    png = path.read_bytes()
    require(png[:8] == b"\x89PNG\r\n\x1a\n", "screenshot is not PNG")
    width, height, encoded = 0, 0, bytearray()
    offset = 8
    ended = False
    while offset + 12 <= len(png):
        size, kind = struct.unpack_from(">I4s", png, offset)
        end = offset + 8 + size
        require(end + 4 <= len(png), "truncated screenshot chunk")
        data = png[offset + 8:end]
        require(zlib.crc32(kind + data) == struct.unpack_from(">I", png, end)[0], "screenshot chunk CRC")
        offset = end + 4
        if kind == b"IHDR":
            require(size == 13 and not width, "unexpected PNG header")
            width, height, *encoding = struct.unpack(">IIBBBBB", data)
            require(encoding == [8, 2, 0, 0, 0], "expected RGB8 noninterlaced screenshot")
        elif kind == b"IDAT":
            encoded.extend(data)
        elif kind == b"IEND":
            ended = not data and offset == len(png)
            break
    require(ended, "missing screenshot terminator")

    scale = width // base_width if base_width > 0 else 0
    require(base_width > 0 and base_height > 0 and 1 <= scale <= 16 and
            (width, height) == (base_width * scale, base_height * scale), "screenshot field geometry")
    stride = width * 3
    size = (stride + 1) * height
    decoded = zlib.decompressobj()
    image = decoded.decompress(encoded, size + 1)
    require(len(image) == size and decoded.eof and not decoded.unused_data, "screenshot scanline extent")
    previous = bytearray(stride)
    rows = []
    for start in range(0, size, stride + 1):
        mode = image[start]
        require(mode <= 4, "unknown PNG filter")
        row = bytearray(image[start + 1:start + 1 + stride])
        for index in range(stride):
            left = row[index - 3] if index >= 3 else 0
            above = previous[index]
            upper_left = previous[index - 3] if index >= 3 else 0
            if mode == 1:
                row[index] = (row[index] + left) & 255
            elif mode == 2:
                row[index] = (row[index] + above) & 255
            elif mode == 3:
                row[index] = (row[index] + (left + above) // 2) & 255
            elif mode == 4:
                estimate = left + above - upper_left
                predictor = min((left, above, upper_left), key=lambda value: abs(value - estimate))
                row[index] = (row[index] + predictor) & 255
        rows.append(row)
        previous = row
    return width, height, rows


def assert_picture(path):
    """Check guest palette counts independently of frontend screenshot pitch."""
    width, height, rows = read_png(path, 32, 12)
    scale, stride = width // 32, width * 3
    # The guest ready field has a 104-pixel border, 6-pixel paddle and
    # 2-pixel ball. The callback replay separately verifies positions.
    samples = Counter(bytes(row[i:i + 3]) for row in rows for i in range(0, stride, 3))
    expected = {bytes([value] * 3): count * scale * scale
                for value, count in ((0, 272), (56, 104), (205, 6), (255, 2))}
    require(samples == expected, "screenshot guest palette or counts mismatch")
    return {"width": width, "height": height, "sha256": sha(path)}


def observe_install(bundle, work, env):
    home = Path(env["HOME"])
    esde = home / "ES-DE data"
    roms = home / "ROM Library"
    settings = esde / "custom_systems" / "es_systems.xml"
    core_dir = home / ".local" / "share" / "gamecubicle"
    core, dol = core_dir / CORE, roms / "gamecubicle" / PADDLE
    installer = ["/bin/sh", bundle / "install-on-deck.sh", esde, roms]

    missing = work / "missing source"
    shutil.copytree(bundle, missing)
    (missing / PADDLE).unlink()
    command(["/bin/sh", missing / "install-on-deck.sh", esde, roms], work, env,
            expect="Preview file missing")
    require(not core_dir.exists() and not settings.exists(), "missing input left a partial install")
    command(installer, work, env)
    installed = {
        core: bundle / CORE,
        dol: bundle / PADDLE,
        settings: bundle / "es_systems.xml",
        core_dir / "launch-retroarch.sh": bundle / "launch-retroarch.sh",
        core_dir / "gamecubicle_libretro.info": bundle / "gamecubicle_libretro.info",
    }
    for _ in range(2):
        require(all(sha(dest) == sha(src) for dest, src in installed.items()), "installer changed a bundled file")
        command(installer, work, env)
    require(all(sha(dest) == sha(src) for dest, src in installed.items()), "repeated installer changed bytes")

    xml = ET.parse(settings).getroot()
    systems = xml.findall("system")
    require(xml.tag == "systemList" and len(systems) == 1, "unexpected ES-DE system roster")
    system = systems[0]
    template = system.findtext("command")
    require(system.findtext("name") == "gamecubicle" and system.findtext("path") == "%ROMPATH%/gamecubicle"
            and ".dol" in system.findtext("extension", "").split() and template == COMMAND,
            "unexpected ES-DE launch template")
    existing = b"<systemList><system><name>user-system</name></system></systemList>\n"
    settings.write_bytes(existing)
    note = command(installer, work, env)
    require(settings.read_bytes() == existing and "Add the GameCubicle <system> block" in note,
            "installer overwrote existing ES-DE XML or omitted merge guidance")
    launcher = core_dir / "launch-retroarch.sh"
    require(launcher.stat().st_mode & 0o111, "installed launcher is not executable")
    return launcher, core, dol


def observe_launchers(launcher, core, dol, work, env):
    probes = work / "probe bin"
    probes.mkdir()
    arguments = work / "argv.json"
    write_script(probes / "flatpak", """#!/bin/sh
if [ "$1" = info ]; then
    [ "$#" -eq 2 ] && [ "$2" = org.libretro.RetroArch ]
    exit
fi
exec python3 -c 'import json,os,sys; open(os.environ["ARGS"],"w").write(json.dumps(sys.argv[1:]))' "$@"
""")
    mock_env = env | {"PATH": f"{probes}:{PATH}", "ARGS": str(arguments)}
    command([launcher, dol], work, mock_env)
    expected = ["run", f"--filesystem={core.parent}:ro", f"--filesystem={dol.parent}:ro",
                "org.libretro.RetroArch", "-L", str(core), str(dol)]
    require(json.loads(arguments.read_text()) == expected, "Flatpak invocation or read-only scope mismatch")
    write_script(probes / "flatpak", "#!/bin/sh\nexit 1\n")
    write_script(probes / "retroarch", """#!/bin/sh
exec python3 -c 'import json,os,sys; open(os.environ["ARGS"],"w").write(json.dumps(sys.argv[1:]))' "$@"
""")
    command([launcher, dol], work, mock_env)
    require(json.loads(arguments.read_text()) == ["-L", str(core), str(dol)], "native fallback invocation mismatch")
    return probes


def observe_frontend(launcher, core, dol, work, env, probes):
    retroarch = shutil.which("retroarch", path=PATH)
    xvfb = shutil.which("xvfb-run", path=PATH)
    require(retroarch and xvfb, "real RetroArch and xvfb-run are required")
    config = work / "retroarch.cfg"
    config.write_text(RETROARCH_CONFIG)
    png = work / "retroarch-frame.png"
    args = [retroarch, "--verbose", "--config", config, "--max-frames=120", "--max-frames-ss",
            "--max-frames-ss-path", png]
    write_script(probes / "retroarch", "#!/bin/sh\nexec " + shlex.join(map(str, args)) + ' "$@"\n')
    headless_env = env | {"PATH": f"{probes}:{PATH}", "SDL_AUDIODRIVER": "dummy",
                          "SDL_RENDER_DRIVER": "software"}
    output = command([xvfb, "-a", launcher, dol], work, headless_env, timeout=45)
    require(f'Loading dynamic libretro core from: "{core}"' in output and
            "Loaded the exact Paddle demo through homebrew-gx-audio-1." in output and
            "Content ran for a total of:" in output and "Unloading core symbols" in output and
            "[libretro ERROR]" not in output and "Failed to initialize audio driver" not in output,
            "RetroArch did not load, run and unload the installed core with SDL audio")
    return {"picture": assert_picture(png), "log": output}


def archive_controls(archive, build, work, env):
    cases = {
        "missing": "archive member inventory mismatch",
        "extra": "unexpected archive member",
        "changed": "archive member checksum mismatch",
        "rehashed_launcher": "archive member differs from the launch source",
        "rehashed_notice": "archive license notice differs from the Linux build record",
    }
    for mode, reason in cases.items():
        bad = work / f"{mode}.zip"
        with zipfile.ZipFile(archive) as source, zipfile.ZipFile(bad, "w") as target:
            replaced = {
                "rehashed_launcher": "launch-retroarch.sh",
                "rehashed_notice": "OPENSSL-NOTICE.txt",
            }.get(mode)
            if replaced:
                original = source.read(TITLE + "/" + replaced)
                replacement = original + b"\nsubstituted member\n"
                old_hash = hashlib.sha256(original).hexdigest().encode("ascii")
                new_hash = hashlib.sha256(replacement).hexdigest().encode("ascii")
            for entry in source.infolist():
                if mode == "missing" and entry.filename.endswith("/" + PADDLE):
                    continue
                data = source.read(entry)
                if mode == "changed" and entry.filename.endswith("/" + CORE):
                    data = data[:-1] + bytes([data[-1] ^ 1])
                if replaced and entry.filename.endswith("/" + replaced):
                    data = replacement
                elif replaced and entry.filename.endswith("/SHA256SUMS"):
                    data = data.replace(old_hash, new_hash)
                target.writestr(entry, data)
            if mode == "extra":
                target.writestr(TITLE + "/extra.txt", b"unexpected")
        status, log = run_tool(
            [sys.executable, ROOT / "tools" / "deck_package.py", "--verify", bad, "--build", build],
            work, env)
        require(status == 1 and reason in log, f"{mode} archive control failed: {log}")
    return list(cases)


def publish(output, artifacts):
    output.mkdir(mode=0o700)
    try:
        for src, name in artifacts:
            shutil.copyfile(src, output / name)
            (output / name).chmod(0o600)
    except BaseException:
        shutil.rmtree(output)
        raise


def candidate(header, dol, openssl_notice, output):
    require(not output.exists() and not output.is_symlink(), "candidate output already exists")
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="gamecubicle-deck-candidate-") as scratch:
        work = Path(scratch)
        env = {"HOME": str(work / "isolated home"), "PATH": PATH, "LC_ALL": "C",
               "TMPDIR": str(work / "tmp")}
        Path(env["HOME"]).mkdir()
        Path(env["TMPDIR"]).mkdir()
        build, archive, extracted = work / "build", work / ARCHIVE, work / "extracted"
        build_core(header, build, openssl_notice)
        built = time.monotonic()
        script("deck_package.py", ["--build", build, "--dol", dol, "--libretro-header", header,
                                  "--openssl-notice", openssl_notice, "--output", archive], work, env)
        report = json.loads(script("deck_package.py", ["--verify", archive, "--build", build,
                                                        "--extract-to", extracted], work, env))
        require(report["sha256"] == sha(archive), "archive receipt digest mismatch")
        archive_cases = archive_controls(archive, build, work, env)
        bundle = extracted / TITLE
        smoke = bundle / "libretro_smoke"
        shutil.copyfile(build / smoke.name, smoke)
        smoke.chmod(0o700)
        smoke_env = env | {"LD_LIBRARY_PATH": str(bundle)}
        linked = command(["ldd", smoke], work, smoke_env)
        require(f"{CORE} => {bundle / CORE}" in linked, "callback harness resolved a different core")
        replay = command([smoke, bundle / PADDLE], work, smoke_env)
        smoke.unlink()
        require("libretro_smoke_pass frames=103 cue=4800 partial_batch=handled" in replay,
                "callback replay markers missing")

        launcher, core, installed_dol = observe_install(bundle, work, env)
        probes = observe_launchers(launcher, core, installed_dol, work, env)
        frontend = observe_frontend(launcher, core, installed_dol, work, env, probes)
        retroarch_version = command(["retroarch", "--version"], work, env).splitlines()[0]
        receipt = {
            "status": "passed", "archive": report,
            "installed_core_sha256": sha(core), "installed_dol_sha256": sha(installed_dol),
            "callback_replay": replay, "archive_negative_controls": archive_cases,
            "installer_cases": ["missing_input", "fresh", "repeated", "keep_existing_xml", "paths_with_spaces"],
            "launcher_cases": ["native", "scoped_flatpak_arguments", "real_retroarch_xvfb"],
            "retroarch_version": retroarch_version, "picture": frontend["picture"],
            "timings_seconds": {"build": round(built - start, 3),
                                 "total": round(time.monotonic() - start, 3)},
        }
        report_path = work / "candidate.json"
        report_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        log_path = work / "retroarch.log"
        log_path.write_text(frontend["log"] + "\n")
        publish(output, [(archive, ARCHIVE), (build / "build.json", "build.json"),
                         (report_path, "candidate.json"), (log_path, "retroarch.log"),
                         (work / "retroarch-frame.png", "retroarch-frame.png")])
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--libretro-header", required=True, type=Path)
    parser.add_argument("--dol", required=True, type=Path)
    parser.add_argument("--openssl-notice", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = candidate(args.libretro_header.resolve(), args.dol.resolve(),
                           args.openssl_notice.resolve(), args.output.absolute())
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError, zlib.error,
            zipfile.BadZipFile, ET.ParseError) as exc:
        parser.exit(1, f"Deck candidate refused: {exc}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
