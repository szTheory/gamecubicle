#!/usr/bin/env python3
"""Manual slot integration for RetroArch 1.14 under isolated Linux Xvfb."""
import argparse
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time

from deck_core_observe import (check_picture, game_2048_oracle, gray,
                               scripted_config, free_port, ROOT)


def relay_oracle():
    images = []
    for line in (ROOT / "fixtures/vector-relay/frames.tsv").read_text().splitlines():
        fields = line.split()
        if fields[0] != "win":
            continue
        raw = bytes.fromhex(fields[-1])
        images.append([[gray(x) for x in raw[start:start + 64:2]]
                       for start in range(0, len(raw), 64)])
    return images


def wait_for(condition, reason):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.1)
    raise RuntimeError(reason)


def run(core, dol, work, actions):
    shots = work / "shots"
    shots.mkdir(exist_ok=True)
    port = free_port()
    cfg = work / "retroarch.cfg"
    scripted_config(cfg, port, shots)
    with cfg.open("a") as stream:
        stream.write(f'libretro_info_path = "{core.parent}"\n'
                     f'libretro_directory = "{core.parent}"\n'
                     f'savestate_directory = "{work}"\n'
                     'input_reset = "h"\n'
                     'input_save_state = "f2"\n'
                     'input_load_state = "f4"\n'
                     'savestate_auto_index = "false"\n'
                     'savestate_file_compression = "false"\n'
                     'savestate_thumbnail_enable = "false"\n')
    log = work / "frontend.log"
    env = dict(os.environ, HOME=str(work), SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software")
    slot = work / (dol.stem + ".state")
    with log.open("w") as output, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        process = subprocess.Popen(["retroarch", "--verbose", "--config", cfg, "-L", core, dol],
                                   cwd=work, env=env, stdout=output, stderr=subprocess.STDOUT)
        def send(command):
            sock.sendto(command.encode("ascii"), ("127.0.0.1", port))

        def logged(text):
            return text in log.read_text(errors="replace")

        def key(direction, action):
            subprocess.run(["xdotool", action, direction], check=True, timeout=5)

        try:
            wait_for(lambda: logged("Loaded the exact") or process.poll() is not None, "content startup")
            if process.poll() is not None:
                raise RuntimeError("RetroArch exited during load")
            window = subprocess.check_output(["xdotool", "search", "--sync", "--name", "RetroArch"],
                                             timeout=10).splitlines()[-1]
            subprocess.run(["xdotool", "windowfocus", window], check=True, timeout=5)
            time.sleep(0.5)
            send("PAUSE_TOGGLE")
            time.sleep(0.4)
            key("h", "keydown")
            send("FRAMEADVANCE")
            time.sleep(0.5)
            key("h", "keyup")
            time.sleep(0.5)
            for action, value in actions:
                if action == "frame":
                    if value:
                        key(value, "keydown")
                    send("FRAMEADVANCE")
                    time.sleep(0.5)
                    if value:
                        key(value, "keyup")
                elif action == "save":
                    key("F2", "keydown")
                    send("FRAMEADVANCE")
                    time.sleep(0.8)
                    key("F2", "keyup")
                    wait_for(lambda: logged("does not support save states") or slot.exists() and slot.stat().st_size >= 26327040, "slot write")
                    if not slot.exists():
                        raise RuntimeError("state unsupported")
                    time.sleep(0.5)
                    data = slot.read_bytes()
                    offset = data.index(b"GCSTATE1")
                    if offset != 16 or len(data) != 26327064:
                        raise ValueError("unexpected RetroArch 1.14 state container")
                elif action == "load":
                    key("F4", "keydown")
                    send("FRAMEADVANCE")
                    time.sleep(0.5)
                    key("F4", "keyup")
                    wait_for(lambda: logged("Loading state"), "slot load")
                    time.sleep(1)
                    if logged("Failed to load state") != value:
                        raise ValueError("unexpected slot load result")
                elif action == "check":
                    for p in shots.glob("*.png"):
                        p.unlink()
                    send("SCREENSHOT")
                    wait_for(lambda: any(shots.glob("*.png")), "screenshot")
                    time.sleep(0.2)
                    check_picture(next(shots.glob("*.png")), value)
                else:
                    raise ValueError(action)
            send("QUIT")
            if process.wait(timeout=10):
                raise RuntimeError("RetroArch did not exit cleanly")
        except Exception:
            print(log.read_text(errors="replace")[-4000:])
            raise
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    return slot


def qualify(core, dol, title, initial, branch, continuation, expected):
    with tempfile.TemporaryDirectory(prefix="gamecubicle-slot-") as directory:
        work = Path(directory)
        forward = [("frame", key) for key in continuation] + [("check", expected)]
        actions = [("frame", key) for key in initial] + [("save", None)]
        actions += [("frame", key) for key in branch] + [("load", False)] + forward
        slot = run(core, dol, work, actions)
        run(core, dol, work, [("load", False)] + forward)
        print(title, "slot and fresh process passed", flush=True)
        data = bytearray(slot.read_bytes())
        offset = data.index(b"GCSTATE1")
        data[offset + 4096] ^= 1
        slot.write_bytes(data)
        actions = [("frame", key) for key in initial] + [("load", True)] + forward
        run(core, dol, work, actions)
        print(title, "corrupt slot refusal passed", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("core", type=Path)
    parser.add_argument("board", type=Path)
    parser.add_argument("relay", type=Path)
    args = parser.parse_args()
    board = game_2048_oracle()
    qualify(args.core, args.board, "2048", ["Right", None], ["Left", None], ["Down", None], board[3][1])
    relay = relay_oracle()
    qualify(args.core, args.relay, "Relay", ["Right"] * 4, ["Left"] * 6, ["Right"] * 2, relay[7])


if __name__ == "__main__":
    main()
