#!/usr/bin/env python3
"""Run Anarch in the installed libretro core under headless RetroArch and compare what it shows with the host table.

Linux x86-64 with retroarch, xvfb-run, xauth and xdotool. The core is installed by libretro/deck-core/install-on-deck.sh
into a HOME inside --work and started through the installed launch-retroarch.sh. RetroArch is paused, reset and then
advanced one frame at a time. Each screenshot checked here is compared, by digest, with a row of
fixtures/anarch/xrgb.tsv, which comes from the host build and from no run of the emulator. The checks, in order:

  1. an early row with colour, with no key held
  2. a later row that the game reaches only because A was pressed where the tape presses it
  3. a manual slot: save, go on until the picture changes, load, and see the saved row again
  4. the log: the installed core was loaded, the game was accepted and no libretro error was written

Only A is driven here. The other buttons and the stick are proven through the libretro input callbacks by
libretro_smoke --anarch; how RetroArch maps a physical pad to the RetroPad is not tested.

  --wrong-input  hold no A: the row of check 2 must not appear, and the exit status is then 42
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shlex
import shutil
import socket
import subprocess
import sys
import time
import zlib

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anarch_xrgb import HEIGHT, TABLE, WIDTH, fnv1a64  # noqa: E402
from bounded_process import run_tool  # noqa: E402
from deck_candidate import CORE, PATH, command, read_png, require, sha, write_script  # noqa: E402
from deck_core_observe import INFO, LAUNCHER, SETTINGS, free_port, scripted_config  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOL = ROOT / "fixtures/anarch/anarch.dol"
BUNDLE = {
    INFO: "libretro/gamecubicle_libretro.info",
    "install-on-deck.sh": "libretro/deck-core/install-on-deck.sh",
    LAUNCHER: "libretro/deck-core/launch-retroarch.sh",
    SETTINGS: "libretro/deck/es_systems.xml",
}
LOADED = "Loaded the exact Anarch game through homebrew-cpu-1."

# The alignment libretro_smoke --anarch measured: retro_run FIRST_RUN shows the first field of row 0, a row lasts two
# runs, and the run that shows row j gets the pad of tape entry j + PAD_OFFSET.
FIRST_RUN, PAD_OFFSET = 4, 2
PAD_A = 0x0100
NEUTRAL = 0x80
COLOUR_ROW = 1    # before the first A of the tape reaches the pad
PRESSED_ROW = 8   # in the menu, which only the A of entries 4 and 5 reaches this early
MOVED_ROW = 12    # a few frames on, another picture
STATE_BYTES, STATE_OFFSET = 26327064, 16  # RetroArch 1.14 puts the core's state after a 16 byte header

KEY_A, KEY_RESET, KEY_SAVE, KEY_LOAD = "x", "h", "F2", "F4"
FRAME_WAIT = 0.5  # seconds RetroArch gets to run one advanced frame
WAIT = 30         # seconds for any single thing RetroArch has to do
TOTAL = 600       # seconds for the whole run under xvfb-run
WRONG_PICTURE = 42
INSIDE = "GAMECUBICLE_ANARCH_XVFB"


class WrongPicture(Exception):
    """The row of check 2 did not appear when its A was left out."""


def coverage_rows(path):
    """[(buttons, stick x, stick y, digest)] of the coverage segment."""
    rows = []
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("#"):
            continue
        segment, frame, buttons, x, y, digest = line.split("\t")
        if segment == "coverage":
            require(int(frame) == len(rows), "the table's coverage rows are not numbered in order")
            rows.append((int(buttons, 16), int(x, 16), int(y, 16), int(digest, 16)))
    require(len(rows) > MOVED_ROW + PAD_OFFSET, "the table has too few coverage rows")
    # Only A is wired here, so nothing else may be held on the way.
    require(all(not buttons & ~PAD_A and x == NEUTRAL and y == NEUTRAL
                for buttons, x, y, _ in rows[:MOVED_ROW + PAD_OFFSET + 1]),
            "the tape holds something other than A in the rows driven here")
    return rows


def install(core, dol, work):
    """Install the built core as a user would and return (launcher, installed core, game in the ROM folder)."""
    bundle, home = work / "bundle", work / "home"
    bundle.mkdir()
    home.mkdir()
    shutil.copyfile(core, bundle / CORE)
    for name, source in BUNDLE.items():
        shutil.copyfile(ROOT / source, bundle / name)
    esde, roms = home / "ES-DE", home / "ROMs"
    command(["/bin/sh", bundle / "install-on-deck.sh", esde, roms], work,
            {"HOME": str(home), "PATH": PATH, "LC_ALL": "C"})
    installed = home / ".local/share/gamecubicle"
    require(sha(installed / CORE) == sha(core), "the installed core is not the built one")
    content = roms / "gamecubicle" / "anarch.dol"
    shutil.copyfile(dol, content)
    return installed / LAUNCHER, installed / CORE, content


class Frontend:
    """One paused RetroArch, started through the installed launcher and advanced frame by frame."""

    def __init__(self, launcher, core, content, work):
        self.log, self.shots, self.states = work / "frontend.log", work / "shots", work / "states"
        self.shots.mkdir()
        self.states.mkdir()
        self.slot = self.states / (content.stem + ".state")
        self.run, self.held = 0, False
        self.port = free_port()
        config = work / "retroarch.cfg"
        scripted_config(config, self.port, self.shots)
        with config.open("a") as stream:
            stream.write(f'libretro_info_path = "{core.parent}"\n'
                         f'libretro_directory = "{core.parent}"\n'
                         f'savestate_directory = "{self.states}"\n'
                         'sort_savestates_enable = "false"\n'
                         'sort_savestates_by_content_enable = "false"\n'
                         'savestate_auto_index = "false"\n'
                         'savestate_file_compression = "false"\n'
                         'savestate_thumbnail_enable = "false"\n'
                         f'input_player1_a = "{KEY_A}"\n'
                         f'input_reset = "{KEY_RESET}"\n'
                         f'input_save_state = "{KEY_SAVE.lower()}"\n'
                         f'input_load_state = "{KEY_LOAD.lower()}"\n')
        retroarch = shutil.which("retroarch", path=PATH)
        probes = work / "bin"
        probes.mkdir()
        write_script(probes / "flatpak", "#!/bin/sh\nexit 1\n")  # the launcher must take the native RetroArch
        write_script(probes / "retroarch", "#!/bin/sh\nexec " + shlex.join(
            [retroarch, "--verbose", "--config", str(config)]) + ' "$@"\n')
        env = {name: os.environ[name] for name in ("DISPLAY", "XAUTHORITY") if name in os.environ}
        env |= {"HOME": str(work / "home"), "PATH": f"{probes}:{PATH}", "LC_ALL": "C",
                "SDL_AUDIODRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        self.env = env
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.settimeout(0.2)
        with self.log.open("w") as output:
            self.process = subprocess.Popen([launcher, content], cwd=work, env=env, stdin=subprocess.DEVNULL,
                                            stdout=output, stderr=subprocess.STDOUT)

    def text(self):
        return self.log.read_text(errors="replace")

    def wait_for(self, condition, reason):
        deadline = time.monotonic() + WAIT
        while time.monotonic() < deadline:
            if condition():
                return
            require(self.process.poll() is None, f"RetroArch exited while waiting for {reason}")
            time.sleep(0.1)
        raise ValueError(f"no {reason} within {WAIT} s")

    def send(self, text):
        self.socket.sendto(text.encode("ascii"), ("127.0.0.1", self.port))

    def status(self):
        """RetroArch's answer to GET_STATUS, or an empty string while nothing answers."""
        self.send("GET_STATUS")
        try:
            return self.socket.recv(4096).decode("ascii", errors="replace")
        except TimeoutError:
            return ""

    def xdotool(self, *args):
        return subprocess.run(["xdotool", *args], env=self.env, check=True, timeout=WAIT,
                              capture_output=True).stdout

    def advance(self):
        self.send("FRAMEADVANCE")
        time.sleep(FRAME_WAIT)
        self.run += 1  # one advanced frame is one retro_run

    def hotkey(self, key):
        """Hold a hotkey over one advanced frame."""
        self.xdotool("keydown", key)
        self.advance()
        self.xdotool("keyup", key)
        time.sleep(FRAME_WAIT)

    def start(self):
        """Wait for the game, pause and reset. The reset frame is retro_run 0 of the restarted machine."""
        self.wait_for(lambda: LOADED in self.text(), "load message")
        window = self.xdotool("search", "--sync", "--name", "RetroArch").splitlines()[-1]
        self.xdotool("windowfocus", window.decode("ascii"))
        # A command sent before the port is open is lost without a trace, so wait for an answer first.
        self.wait_for(lambda: self.status().startswith("GET_STATUS "), "command port")
        self.send("PAUSE_TOGGLE")
        self.wait_for(lambda: self.status().startswith("GET_STATUS PAUSED"), "pause")
        time.sleep(FRAME_WAIT)
        self.hotkey(KEY_RESET)
        self.run = 0

    def advance_to(self, run, rows, press):
        """Advance to retro_run `run`, holding A on the runs where the tape has it."""
        while self.run < run:
            entry = (self.run + 1 - FIRST_RUN) // 2 + PAD_OFFSET if self.run + 1 >= FIRST_RUN else 0
            hold = press and bool(rows[entry][0] & PAD_A)
            if hold != self.held:
                self.xdotool("keydown" if hold else "keyup", KEY_A)
                self.held = hold
            self.advance()

    def picture(self):
        """(the table's digest of the current picture, whether it has colour)."""
        for old in self.shots.glob("*.png"):
            old.unlink()
        self.send("SCREENSHOT")
        sizes = [-1]

        def written():
            found = list(self.shots.glob("*.png"))
            size = found[0].stat().st_size if found else -1
            stable = size > 0 and size == sizes[-1]
            sizes.append(size)
            return stable

        self.wait_for(written, "screenshot")
        width, height, lines = read_png(next(self.shots.glob("*.png")), WIDTH, HEIGHT)
        require((width, height) == (WIDTH, HEIGHT), f"the screenshot is {width}x{height}, not {WIDTH}x{HEIGHT}")
        pixels = [line[x] << 16 | line[x + 1] << 8 | line[x + 2] for line in lines for x in range(0, len(line), 3)]
        colour = any(not value >> 16 == value >> 8 & 255 == value & 255 for value in pixels)
        return fnv1a64(pixels), colour

    def save_slot(self):
        require(not self.slot.exists(), "a slot file exists before the save")
        self.hotkey(KEY_SAVE)
        self.wait_for(lambda: self.slot.exists() and self.slot.stat().st_size >= STATE_BYTES, "slot file")
        data = self.slot.read_bytes()
        require(len(data) == STATE_BYTES and data.find(b"GCSTATE1") == STATE_OFFSET,
                f"unexpected RetroArch 1.14 state file: {len(data)} bytes")

    def load_slot(self):
        """Load, then advance once more so that the picture is one drawn by the loaded machine."""
        self.hotkey(KEY_LOAD)
        self.wait_for(lambda: "Loading state" in self.text(), "slot load")
        time.sleep(1)
        self.advance()
        require("Failed to load state" not in self.text(), "RetroArch failed to load the slot")

    def quit(self):
        self.send("QUIT")
        require(self.process.wait(timeout=WAIT) == 0, "RetroArch did not exit cleanly")

    def close(self):
        """Stop only the RetroArch this object started."""
        self.socket.close()
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait()


def check(args):
    work = args.work.resolve()
    rows = coverage_rows(args.table)
    launcher, core, content = install(args.core.resolve(), args.dol.resolve(), work)
    press = not args.wrong_input

    def run_of(row):
        return FIRST_RUN + 2 * row

    frontend = Frontend(launcher, core, content, work)
    try:
        frontend.start()

        frontend.advance_to(run_of(COLOUR_ROW), rows, press)
        digest, colour = frontend.picture()
        require(not frontend.held and digest == rows[COLOUR_ROW][3], f"row {COLOUR_ROW} is not shown")
        require(colour, f"row {COLOUR_ROW} is shown without colour")

        frontend.advance_to(run_of(PRESSED_ROW), rows, press)
        digest, colour = frontend.picture()
        if digest != rows[PRESSED_ROW][3]:
            if args.wrong_input:
                raise WrongPicture(f"row {PRESSED_ROW} is not shown without its A press")
            raise ValueError(f"row {PRESSED_ROW} is not shown after its A press")
        require(colour, f"row {PRESSED_ROW} is shown without colour")

        frontend.save_slot()
        frontend.advance_to(run_of(MOVED_ROW), rows, press)
        digest, _ = frontend.picture()
        require(digest == rows[MOVED_ROW][3] != rows[PRESSED_ROW][3], f"row {MOVED_ROW} is not shown")

        frontend.load_slot()
        digest, _ = frontend.picture()
        require(digest == rows[PRESSED_ROW][3], f"the loaded slot does not show row {PRESSED_ROW} again")

        frontend.quit()
        log = frontend.text()
        require(f'Loading dynamic libretro core from: "{core}"' in log, "RetroArch ran another core")
        require(LOADED in log, "the load message is missing")
        require("[libretro ERROR]" not in log, "the core logged an error")
    except WrongPicture:
        raise
    except BaseException:
        print(frontend.text()[-4000:])
        raise
    finally:
        frontend.close()
    print(f"ANARCH_RETROARCH_PASS colour_row={COLOUR_ROW} pressed_row={PRESSED_ROW} slot_row={PRESSED_ROW} "
          f"moved_row={MOVED_ROW} slot_bytes={STATE_BYTES}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--core", type=Path, required=True, help="the built gamecubicle_libretro.so")
    parser.add_argument("--work", type=Path, required=True, help="new directory outside the repository")
    parser.add_argument("--dol", type=Path, default=DOL)
    parser.add_argument("--table", type=Path, default=TABLE)
    parser.add_argument("--wrong-input", action="store_true", help="hold no A; exit 42 when its row is missing")
    args = parser.parse_args()
    work = args.work.resolve()
    try:
        require(not work.is_relative_to(ROOT), "--work must be outside the repository")
        if os.environ.get(INSIDE) != "1":
            for tool in ("retroarch", "xvfb-run", "xauth", "xdotool"):
                require(shutil.which(tool, path=PATH), f"{tool} is required")
            # One process group under xvfb-run, so that the time limit also stops the X server and RetroArch.
            status, output = run_tool(["xvfb-run", "-a", sys.executable, "-B", Path(__file__).resolve(),
                                       *sys.argv[1:]], Path.cwd(), {"PATH": PATH, "LC_ALL": "C", INSIDE: "1"},
                                      timeout=TOTAL, output_limit=256 * 1024)
            sys.stdout.write(output)
            sys.exit(status)
        work.mkdir(parents=True)
        check(args)
    except WrongPicture as exc:
        print(f"anarch_retroarch: {exc}")
        sys.exit(WRONG_PICTURE)
    except (OSError, ValueError, subprocess.SubprocessError, zlib.error) as exc:
        parser.exit(1, f"anarch_retroarch: {exc}\n")


if __name__ == "__main__":
    main()
