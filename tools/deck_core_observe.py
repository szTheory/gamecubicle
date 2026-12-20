#!/usr/bin/env python3
"""Install the core-only preview ZIP in an isolated home and check what it shows.

Run on Linux x86-64 from a trusted checkout, after deck_rehearse.sh. The Paddle
and Route DOLs are supplied by path and are never copied into the repository,
export or ZIP. --check-oracle runs on any host and needs no other argument.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import re
import shlex
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import zlib

sys.dont_write_bytecode = True

from deck_candidate import (COMMAND, CORE, PATH, RETROARCH_CONFIG, command, observe_launchers,
                            publish, read_png, require, sha, write_script)
import deck_export
from deck_package import (ARCHIVE_LIMIT, CORE_LIMIT, CORE_ONLY, TEXT_LIMIT, admitted_dol,
                          identity, read_input)
from game_inputs import strict_json


ROOT = Path(__file__).resolve().parents[1]
INFO = "gamecubicle_libretro.info"
LAUNCHER = "launch-retroarch.sh"
SETTINGS = "es_systems.xml"
SMOKE = "libretro_smoke"
# The observer's own inputs outside the export; the receipt records their bytes.
OBSERVER_SOURCES = (
    "tools/deck_core_observe.py",
    "tools/deck_candidate.py",
    "tests/desktop_guest.c",
    "tests/route_guest.c",
    "fixtures/game-desktop/admission.json",
    "fixtures/game-desktop/expectations.json",
    "fixtures/game-route/producer.json",
    "fixtures/game-2048/producer.json",
    "fixtures/game-2048/oracle.json",
    "fixtures/game-2048/tape.json",
    "fixtures/game-2048/contract.json",
)
PADDLE_PASS = "libretro_smoke_pass frames=103 cue=4800 partial_batch=handled"
ROUTE_PASS = "libretro_route_smoke_pass"
GAME_2048_PASS = "libretro_2048_smoke_pass"
SCRIPTED_TIMEOUT = 90
# The guest latches a fresh edge on each SI poll, so a key held across fields
# would move once per field. Advance exactly one frame with the key down and
# one with it up, all from the frontend, while the emulator is paused.
FRAME_WAIT = 0.5
KEYS = {"left": "Left", "right": "Right", "up": "Up", "down": "Down"}
# RetroArch 1.14.0 reads this key, not screenshot_gpu. With its default the PNG
# is the scaled window surface, saved upside down, not the frame it was given.
FRONTEND_CONFIG = RETROARCH_CONFIG + 'video_gpu_screenshot = "false"\n'
LOAD_MESSAGES = {
    "Paddle": "Loaded the exact Paddle demo through homebrew-gx-audio-1.",
    "Route": "Loaded the exact Route puzzle through homebrew-si-1.",
    "2048": "Loaded the exact 2048 game through homebrew-cpu-1.",
}


def admit(path, expected):
    """Refuse a DOL that is not the admitted size and digest."""
    data = read_input(path, TEXT_LIMIT)
    require(identity(data) == expected, f"DOL does not match the admission: {path.name}")
    return data


def refused(reason, call, *args):
    """A negative control: the call must refuse, and for the stated reason."""
    try:
        call(*args)
    except ValueError as exc:
        require(reason in str(exc), f"control refused for another reason: {exc}")
        return str(exc)
    raise ValueError(f"control was accepted, expected: {reason}")


def flipped_byte(data):
    return data[:-1] + bytes([data[-1] ^ 1])


def admitted(paddle_dol, route_dol, game_2048_dol, work):
    """Every DOL by size and digest, with a byte-flipped copy of each refused."""
    route = strict_json(read_input(ROOT / "fixtures/game-route/producer.json", TEXT_LIMIT))["dol"]
    game = strict_json(read_input(ROOT / "fixtures/game-2048/producer.json", TEXT_LIMIT))["dol"]
    dols = {}
    for title, path, expected in (("Paddle", paddle_dol, admitted_dol()), ("Route", route_dol, route),
                                  ("2048", game_2048_dol, game)):
        dols[title] = admit(path, expected)
        changed = work / f"changed {title}.dol"
        changed.write_bytes(flipped_byte(dols[title]))
        refused("DOL does not match the admission", admit, changed, expected)
    return dols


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


def route_oracle():
    """The ready board as tests/route_guest.c writes it, never from a run."""
    source = read_input(ROOT / "tests/route_guest.c", TEXT_LIMIT).decode("utf-8")
    match = re.search(r"static const char board\[6\]\[9\] = \{(.*?)\};", source, re.DOTALL)
    require(match, "route board missing from tests/route_guest.c")
    board = re.findall(r'"([^"]*)"', match.group(1))
    require(len(board) == 6 and all(len(row) == 8 and set(row) <= set("#.SG") for row in board),
            "route board is not six rows of eight cells")

    # Cells are 4x2 pixels, the lumas are check_field's and the ready step
    # puts the player in cell (1, 1).
    def luma(x, y):
        cell_x, cell_y = x // 4, y // 2
        if (cell_x, cell_y) == (1, 1):
            return 235
        return {"#": 48, "G": 144}.get(board[cell_y][cell_x], 16)

    return [[gray(luma(x, y)) for x in range(32)] for y in range(12)]


def game_2048_oracle():
    """Every 128x128 grey checkpoint from the frozen 2048 derivation, never a run."""
    import game_2048_reference
    value = game_2048_reference.check()
    contract = game_2048_reference._load_contract()
    width, height = contract["geometry"]["width"], contract["geometry"]["height"]
    checkpoints = []
    for checkpoint in value["checkpoints"]:
        grey = game_2048_reference._grey_bytes(checkpoint["board"], contract)
        rows = [list(grey[offset:offset + width]) for offset in range(0, len(grey), width)]
        require(len(rows) == height and all(len(row) == width for row in rows),
                "2048 oracle frame is not the contracted geometry")
        checkpoints.append((checkpoint["name"], rows))
    return checkpoints


def write_png(path, rows, scale=1):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    lines = b"".join((b"\0" + bytes(value for value in row for _ in range(3 * scale))) * scale
                     for row in rows)
    header = struct.pack(">IIBBBBB", len(rows[0]) * scale, len(rows) * scale, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
                     chunk(b"IDAT", zlib.compress(lines)) + chunk(b"IEND", b""))


def scaled(rows, scale):
    return [[value for value in row for _ in range(scale)] for row in rows for _ in range(scale)]


def check_oracle():
    """Feed the comparison synthetic right and wrong pictures. Return the case counts."""
    oracles = {"Paddle": paddle_oracle(), "Route": route_oracle()}
    checkpoints = game_2048_oracle()
    require(Counter(value for row in oracles["Paddle"] for value in row) ==
            {0: 272, 56: 104, 205: 6, 255: 2}, "Paddle oracle counts differ from assert_picture")
    cases = game_cases = 0
    with tempfile.TemporaryDirectory(prefix="gamecubicle-core-oracle-") as scratch:
        png = Path(scratch) / "picture.png"
        for title, oracle in oracles.items():
            write_png(png, oracle)
            check_picture(png, oracle)
            cases += 1
            write_png(png, oracle, 3)
            check_picture(png, oracle)
            cases += 1
            wrong_pixel = [list(row) for row in oracle]
            wrong_pixel[5][7] ^= 1
            other = next(rows for name, rows in oracles.items() if name != title)
            for rows, reason in ((oracle[::-1], "screen mismatch"),
                                 (wrong_pixel, "screen mismatch at x=7 y=5"),
                                 (other, "screen mismatch")):
                write_png(png, rows)
                refused(reason, check_picture, png, oracle)
                cases += 1
        for name, oracle in checkpoints:
            write_png(png, oracle)
            check_picture(png, oracle)
            cases += 1
            game_cases += 1
            write_png(png, oracle, 3)
            check_picture(png, oracle)
            cases += 1
            game_cases += 1
            wrong_pixel = [list(row) for row in oracle]
            wrong_pixel[5][7] ^= 1
            corrupt = scaled(oracle, 3)
            corrupt[20 * 3 + 2][10 * 3 + 1] ^= 1
            other = next((rows for other_name, rows in checkpoints
                          if other_name != name and rows != oracle), None)
            require(other is not None, f"2048 checkpoint {name} has no distinct picture")
            for rows, reason in ((oracle[::-1], "screen mismatch"),
                                 (wrong_pixel, "screen mismatch at x=7 y=5"),
                                 (corrupt, "screen mismatch at x=10 y=20 block=1,2"),
                                 (other, "screen mismatch")):
                write_png(png, rows)
                refused(reason, check_picture, png, oracle)
                cases += 1
                game_cases += 1
        # A 32x12 picture cannot satisfy the 128x128 oracle's base geometry.
        write_png(png, oracles["Paddle"])
        refused("screenshot field geometry", check_picture, png, checkpoints[0][1])
        cases += 1
        game_cases += 1
        # The size cap refuses before any chunk or pixel is examined.
        png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * (600 * 1024))
        refused("missing or oversized screenshot", read_png, png, 128, 128)
        cases += 1
    return cases, len(checkpoints), game_cases


def check_picture(path, oracle):
    """Require every base pixel, and its whole scale block, to equal the oracle."""
    base_width, base_height = len(oracle[0]), len(oracle)
    width, height, rows = read_png(path, base_width, base_height)
    scale = width // base_width
    for y in range(base_height):
        for x in range(base_width):
            expected = (oracle[y][x],) * 3
            for dy in range(scale):
                row = rows[y * scale + dy]
                for dx in range(scale):
                    start = 3 * (x * scale + dx)
                    actual = tuple(row[start:start + 3])
                    where = f"x={x} y={y}" if scale == 1 else f"x={x} y={y} block={dx},{dy}"
                    require(actual == expected,
                            f"screen mismatch at {where}: expected {expected}, actual {actual}")
    return {"width": width, "height": height, "scale": scale, "sha256": sha(path)}


def observer_sources(rows, root):
    """What can be proven about the observer's tree, which holds no commit.

    Every exported file in it equals the verified export. The digests of the
    observer and its oracle sources are returned for comparison with a commit.
    """
    for rel, row in sorted(rows.items()):
        data = deck_export.read_regular(root / rel, deck_export.MAX_SOURCE_SIZE)
        require(deck_export.identity(data) == row, f"observer tree differs from the export: {rel}")
    return {rel: identity(read_input(root / rel, TEXT_LIMIT))["sha256"] for rel in OBSERVER_SOURCES}


def bundle_members(extracted):
    return {path.relative_to(extracted).as_posix(): sha(path)
            for path in sorted((extracted / CORE_ONLY.package_dir).iterdir())}


def callback_replay(bundle, build, record, dols, work, env):
    """Replay every tape on the extracted core, and refuse changed content."""
    smoke = bundle / SMOKE
    data = read_input(build / SMOKE, CORE_LIMIT)
    require(identity(data) == record.get("smoke"), "replay harness differs from the Linux build record")
    smoke.write_bytes(data)
    smoke.chmod(0o700)
    paths = {title: work / f"replay {title}.dol" for title in dols}
    for title, path in paths.items():
        path.write_bytes(dols[title])
    changed = work / "replay changed Route.dol"
    changed.write_bytes(flipped_byte(dols["Route"]))

    smoke_env = env | {"LD_LIBRARY_PATH": str(bundle)}
    linked = command(["ldd", smoke], work, smoke_env)
    require(f"{CORE} => {bundle / CORE}" in linked, "replay harness resolved a different core")
    outputs = {"paddle": command([smoke, paths["Paddle"]], work, smoke_env),
               "paddle_and_route": command([smoke, paths["Paddle"], paths["Route"]], work, smoke_env),
               "paddle_route_2048": command([smoke, paths["Paddle"], paths["Route"], paths["2048"]],
                                            work, smoke_env)}
    require(PADDLE_PASS in outputs["paddle"] and PADDLE_PASS in outputs["paddle_and_route"] and
            ROUTE_PASS in outputs["paddle_and_route"] and GAME_2048_PASS in outputs["paddle_route_2048"],
            "callback replay markers missing")
    control = command([smoke, paths["Paddle"], changed], work, smoke_env,
                      expect="libretro_smoke:paddle_to_route")
    wrong_tape = command([smoke, "--wrong-tape", paths["Paddle"], paths["Route"], paths["2048"]],
                         work, smoke_env, expect="libretro_smoke:2048_digest")
    smoke.unlink()
    command(["sha256sum", "-c", "SHA256SUMS"], bundle, env)
    return outputs, control, wrong_tape


def install_cases(bundle, work, env, dols, verified):
    """Run the bundle's installer and add each DOL the way a tester would.

    verified maps each member name to its digest, taken before any code from
    the bundle ran. The installer can write to the bundle, so the files in it
    are not a reference.
    """
    home = Path(env["HOME"])
    esde, roms = home / "ES-DE data", home / "ROM Library"
    settings = esde / "custom_systems" / SETTINGS
    core_dir = home / ".local" / "share" / "gamecubicle"
    installed = {core_dir / name: name for name in (CORE, INFO, LAUNCHER)}
    installed[settings] = SETTINGS
    installer = ["/bin/sh", bundle / "install-on-deck.sh", esde, roms]

    def unchanged():
        require(all(sha(dest) == verified[name] for dest, name in installed.items()),
                "installed file differs from the verified bytes")

    for name in (CORE, INFO, LAUNCHER, SETTINGS):
        missing = work / f"missing {name}"
        shutil.copytree(bundle, missing)
        (missing / name).unlink()
        command(["/bin/sh", missing / "install-on-deck.sh", esde, roms], work, env,
                expect="Preview file missing")
        # A cache is not an install target, and amd64 emulation creates one.
        require(not [path for path in home.iterdir() if path.name != ".cache"],
                "missing input left a partial install")

    command(installer, work, env)
    unchanged()
    require((core_dir / LAUNCHER).stat().st_mode & 0o111, "installed launcher is not executable")
    require(not list((roms / "gamecubicle").iterdir()), "fresh ROM folder is not empty")
    xml = ET.parse(settings).getroot()
    systems = xml.findall("system")
    require(xml.tag == "systemList" and len(systems) == 1, "unexpected ES-DE system roster")
    system = systems[0]
    require(system.findtext("name") == "gamecubicle" and
            system.findtext("path") == "%ROMPATH%/gamecubicle" and
            ".dol" in system.findtext("extension", "").split() and
            system.findtext("command") == COMMAND, "unexpected ES-DE launch template")

    content = {}
    for title, data in dols.items():
        content[title] = roms / "gamecubicle" / f"GameCubicle {title}.dol"
        content[title].write_bytes(data)

    def untouched():
        unchanged()
        require(all(content[title].read_bytes() == data for title, data in dols.items()),
                "installer changed a supplied DOL")

    for _ in range(2):
        command(installer, work, env)
        untouched()

    existing = b"<systemList><system><name>user-system</name></system></systemList>\n"
    settings.write_bytes(existing)
    note = command(installer, work, env)
    require(settings.read_bytes() == existing and "Add the GameCubicle <system> block" in note,
            "installer overwrote existing ES-DE XML or omitted merge guidance")
    del installed[settings]
    untouched()
    require({path.name: sha(path) for path in bundle.iterdir()} == verified,
            "installer left the bundle changed")
    cases = ["missing_input", "fresh", "repeated", "keep_existing_xml", "paths_with_spaces"]
    return core_dir / LAUNCHER, core_dir / CORE, content, cases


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


def free_port():
    """Pick a free loopback port by binding and closing a socket."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def require_xdotool(work, env):
    """xdotool must be provisioned while the container still has its network."""
    if shutil.which("xdotool", path=PATH):
        return
    try:
        command(["apt-get", "install", "-y", "xdotool"], work, env, timeout=120)
    except (subprocess.SubprocessError, ValueError):
        pass
    require(shutil.which("xdotool", path=PATH), "observer:xdotool_missing")


def scripted_config(path, port, shots):
    path.write_text(FRONTEND_CONFIG + (
        'pause_nonactive = "false"\n'
        'quit_press_twice = "false"\n'
        'network_cmd_enable = "true"\n'
        f'network_cmd_port = "{port}"\n'
        f'screenshot_directory = "{shots}/"\n'
        'auto_screenshot_filename = "false"\n'
        'input_player1_left = "left"\n'
        'input_player1_right = "right"\n'
        'input_player1_up = "up"\n'
        'input_player1_down = "down"\n'
    ))


def scripted_script(log, shots, port, launcher, dol, directions):
    keys = shlex.join(KEYS[direction] for direction in directions)
    load = shlex.quote(LOAD_MESSAGES["2048"])
    return f"""#!/bin/sh
set -eu
log={shlex.quote(str(log))}
shots={shlex.quote(str(shots))}
port={port}
launcher={shlex.quote(str(launcher))}
dol={shlex.quote(str(dol))}
"$launcher" "$dol" >"$log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
i=0
while [ "$i" -lt 600 ]; do
    if grep -qF {load} "$log" 2>/dev/null; then break; fi
    if ! kill -0 "$pid" 2>/dev/null; then break; fi
    sleep 0.1
    i=$((i+1))
done
grep -qF {load} "$log" || {{ echo "scripted: load line missing" >&2; exit 1; }}
wid=$(xdotool search --sync --name RetroArch 2>/dev/null | tail -1)
[ -n "$wid" ] || {{ echo "scripted: window not found" >&2; exit 1; }}
xdotool windowfocus "$wid"
sleep 0.5
python3 - "$port" "$shots" {keys} <<'PY'
import glob, os, socket, subprocess, sys, time
port = int(sys.argv[1])
shots = sys.argv[2]
keys = sys.argv[3:]
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
def send(text):
    sock.sendto(text.encode("ascii"), ("127.0.0.1", port))
def advance():
    send("FRAMEADVANCE")
    time.sleep({FRAME_WAIT})
send("PAUSE_TOGGLE")
time.sleep(0.3)
for key in keys:
    subprocess.run(["xdotool", "keydown", key], check=True)
    advance()
    subprocess.run(["xdotool", "keyup", key], check=True)
    advance()
send("SCREENSHOT")
deadline = time.monotonic() + 30
seen = None
while time.monotonic() < deadline:
    files = glob.glob(os.path.join(shots, "*.png"))
    if files:
        size = os.path.getsize(files[0])
        if seen == size:
            break
        seen = size
    time.sleep(0.1)
time.sleep(0.3)
send("QUIT")
PY
wait "$pid"
"""


def scripted_frontend(checkpoint, directions, launcher, dol, work, env, oracle):
    """One headless RetroArch process per checkpoint, with frontend-delivered keys."""
    retroarch = shutil.which("retroarch", path=PATH)
    xvfb = shutil.which("xvfb-run", path=PATH)
    require(retroarch and xvfb, "real RetroArch and xvfb-run are required")
    probes = work / "scripted bin"
    probes.mkdir(exist_ok=True)
    write_script(probes / "flatpak", "#!/bin/sh\nexit 1\n")
    attempts = []
    for attempt in range(2):
        port = free_port()
        attempts.append(port)
        shots = work / f"scripted shots {checkpoint} {attempt}"
        shots.mkdir(exist_ok=True)
        log = work / f"scripted {checkpoint} {attempt}.log"
        config = work / f"scripted {checkpoint} {attempt}.cfg"
        scripted_config(config, port, shots)
        write_script(probes / "retroarch", "#!/bin/sh\nexec " + shlex.join(
            [retroarch, "--verbose", "--config", str(config)]) + ' "$@"\n')
        script = work / f"scripted {checkpoint} {attempt}.sh"
        write_script(script, scripted_script(log, shots, port, launcher, dol, directions))
        headless_env = env | {"PATH": f"{probes}:{PATH}", "SDL_AUDIODRIVER": "dummy",
                              "SDL_RENDER_DRIVER": "software"}
        started = time.monotonic()
        try:
            command([xvfb, "-a", script], work, headless_env, timeout=SCRIPTED_TIMEOUT)
        except (subprocess.SubprocessError, ValueError):
            text = log.read_text() if log.exists() else ""
            if attempt == 0 and "already in use" in text.lower():
                continue
            raise
        seconds = round(time.monotonic() - started, 3)
        text = log.read_text()
        if attempt == 0 and "already in use" in text.lower():
            continue
        require(LOAD_MESSAGES["2048"] in text, "scripted RetroArch did not load the 2048 game")
        require("SET_GEOMETRY: 128x128" in text,
                "scripted RetroArch did not report the 128x128 geometry")
        require("[libretro ERROR]" not in text, "scripted RetroArch logged a libretro error")
        pngs = sorted(shots.glob("*.png"))
        require(len(pngs) == 1, f"scripted run wrote {len(pngs)} screenshots")
        picture = check_picture(pngs[0], oracle)
        picture.update({"checkpoint": checkpoint, "seconds": seconds, "ports": attempts})
        return picture, pngs[0], [(pngs[0], f"scripted-{checkpoint}.png"),
                                  (log, f"scripted-{checkpoint}.log")]
    raise ValueError("scripted RetroArch could not bind its network command port")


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
        require_xdotool(work, env)

        dols = admitted(args.paddle_dol, args.route_dol, args.game_2048_dol, work)
        oracles = {"Paddle": paddle_oracle(), "Route": route_oracle()}

        # The checkout vouches for the export before anything in it runs.
        rows = deck_export.verify(export, args.export_sha256)
        sources = observer_sources(rows, ROOT)
        archive = work / args.zip.name
        archive.write_bytes(read_input(args.zip, ARCHIVE_LIMIT))
        record_path = work / "build.json"
        record_path.write_bytes(read_input(build / "build.json", TEXT_LIMIT))
        record = strict_json(record_path.read_bytes())
        extracted = work / "extracted"
        report = json.loads(command(
            [sys.executable, "-E", "-s", "-B", export / "tools" / "deck_package.py",
             "--profile", "core-only", "--verify", archive, "--export-sha256", args.export_sha256,
             "--build", build, "--extract-to", extracted], work, env))
        require(report["sha256"] == sha(archive), "archive receipt digest mismatch")
        bundle = extracted / CORE_ONLY.package_dir
        members = bundle_members(extracted)
        mark = timed("verify_extract", start)

        replays, harness_control, wrong_tape = callback_replay(bundle, build, record, dols, work, env)
        require(bundle_members(extracted) == members, "replay left the bundle changed")
        mark = timed("callback_replay", mark)

        verified = {Path(name).name: digest for name, digest in members.items()}
        launcher, core, content, installed_cases = install_cases(bundle, work, env, dols, verified)
        mark = timed("install", mark)

        observe_launchers(launcher, core, content["Paddle"], work, env)
        launcher_cases = ["native_arguments", "scoped_flatpak_arguments"]
        mark = timed("launchers", mark)

        pictures, artifacts = {}, []
        for title in ("Paddle", "Route"):
            pictures[title], files = frontend(title, launcher, core, content[title], work, env,
                                              oracles[title])
            artifacts += files
            launcher_cases.append(f"retroarch_xvfb_{title.lower()}")
            mark = timed(f"frontend_{title.lower()}", mark)

        # Each real capture must be refused upside down and as the other title.
        for title in ("Paddle", "Route"):
            png = work / f"retroarch-{title.lower()}.png"
            other = next(rows for name, rows in oracles.items() if name != title)
            for wrong in (oracles[title][::-1], other):
                refused("screen mismatch", check_picture, png, wrong)

        # 2048: one press first, then one process per frozen checkpoint.
        tape = strict_json(read_input(ROOT / "fixtures/game-2048/tape.json", TEXT_LIMIT))
        directions = [event["direction"] for event in tape["events"]]
        checkpoints = game_2048_oracle()
        require(len(checkpoints) == len(directions) + 1,
                "2048 tape and oracle checkpoints differ")
        scripted, scripted_paths, scripted_cases = {}, {}, []
        tracer_name, tracer_oracle = checkpoints[1]
        picture, png, files = scripted_frontend(tracer_name, directions[:1], launcher,
                                                content["2048"], work, env, tracer_oracle)
        require(checkpoints[0][1] != tracer_oracle, "the first tape press does not change the board")
        refused("screen mismatch", check_picture, png, checkpoints[0][1])
        scripted[tracer_name], scripted_paths[tracer_name] = picture, png
        scripted_cases.append(f"retroarch_scripted_2048_{tracer_name}")
        artifacts += files
        mark = timed("scripted_2048_tracer", mark)
        for index, (name, oracle) in enumerate(checkpoints):
            if index == 1:
                continue
            picture, png, files = scripted_frontend(name, directions[:index], launcher,
                                                    content["2048"], work, env, oracle)
            scripted[name], scripted_paths[name] = picture, png
            scripted_cases.append(f"retroarch_scripted_2048_{name}")
            artifacts += files
            mark = timed(f"scripted_2048_{name}", mark)
        pictures["2048"] = scripted

        # Every real 2048 capture must be refused upside down and as another checkpoint.
        for name, oracle in checkpoints:
            other = next((rows for other_name, rows in checkpoints
                          if other_name != name and rows != oracle), None)
            require(other is not None, f"2048 checkpoint {name} has no distinct picture")
            for wrong in (oracle[::-1], other):
                refused("screen mismatch", check_picture, scripted_paths[name], wrong)

        retroarch_version = command(["retroarch", "--version"], work, env).splitlines()[0]
        geometry = sorted({(p["width"], p["height"], p["scale"]) for p in scripted.values()})
        timings["total"] = round(time.monotonic() - start, 3)
        receipt = {
            "status": "passed",
            # The caller's word: nothing here can tie it to the export.
            "caller_commit": args.commit,
            "observer_sources_sha256": sources,
            "export_inventory_sha256": args.export_sha256,
            "archive": {key: report[key] for key in ("sha256", "size_bytes", "members")},
            "members_sha256": members,
            "core_sha256": sha(core),
            "build_record_sha256": sha(record_path),
            "dol_sha256": {title: identity(data)["sha256"] for title, data in dols.items()},
            "pictures": pictures,
            "picture_negative_controls": ["vertically_flipped", "other_title",
                                          "2048_vertically_flipped", "2048_other_checkpoint"],
            "scripted_cases": scripted_cases,
            "scripted_geometry": [{"width": w, "height": h, "scale": s}
                                  for w, h, s in geometry],
            "scripted_timings": {name: p["seconds"] for name, p in scripted.items()},
            "scripted_ports": {name: p["ports"] for name, p in scripted.items()},
            "callback_replay": replays,
            "harness_negative_control": harness_control,
            "wrong_tape_control": wrong_tape,
            "install_cases": installed_cases,
            "launcher_cases": launcher_cases,
            "source_export": record["source_export"],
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
    parser.add_argument("--check-oracle", action="store_true",
                        help="check the screen comparison on synthetic pictures and exit")
    run = [
        parser.add_argument("--export", type=Path, help="source export directory"),
        parser.add_argument("--export-sha256", help="inventory digest the caller recorded"),
        parser.add_argument("--build", type=Path, help="Linux build directory"),
        parser.add_argument("--zip", type=Path, help="core-only ZIP to install"),
        parser.add_argument("--paddle-dol", type=Path),
        parser.add_argument("--route-dol", type=Path),
        parser.add_argument("--game-2048-dol", type=Path),
        parser.add_argument("--commit", help="commit the caller says was used; recorded unverified"),
        parser.add_argument("--output", type=Path, help="new observation directory"),
    ]
    args = parser.parse_args()
    given = [action for action in run if getattr(args, action.dest) is not None]
    if args.check_oracle and given:
        parser.error("--check-oracle takes no other arguments")
    if not args.check_oracle and len(given) != len(run):
        parser.error("required: " + " ".join(action.option_strings[0] for action in run))
    try:
        if args.check_oracle:
            cases, checkpoints, game_cases = check_oracle()
            print(f"deck_core_oracle_pass cases={cases}")
            print(f"deck_core_oracle_2048_pass checkpoints={checkpoints} cases={game_cases}")
            return
        result = observe(args)
    except (OSError, EOFError, ValueError, KeyError, IndexError, subprocess.SubprocessError,
            zlib.error, ET.ParseError) as exc:
        parser.exit(1, f"Core observation refused: {exc}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
