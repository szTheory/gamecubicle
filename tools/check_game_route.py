#!/usr/bin/env python3
"""Replay the admitted route puzzle using an explicit GameCubicle C archive."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

from build_game import _read_external

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/game-route"
REPLAY = ROOT / "tests/route_guest.c"
DOL_CAP = 64 * 1024


def identity(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}


def verified_dol(path):
    admission = json.loads((FIXTURE / "admission.json").read_text())
    if admission["schema"] != "gamecubicle.route-admission.v1":
        raise ValueError("unexpected route admission schema")
    receipt = (FIXTURE / "producer.json").read_bytes()
    for label, data in (
        ("producer", receipt),
        ("rights", (FIXTURE / "rights.json").read_bytes()),
        ("replay", REPLAY.read_bytes()),
    ):
        if admission[label] != identity(data):
            raise ValueError(f"changed route {label} evidence")
    producer = json.loads(receipt)
    if producer["schema"] != "gamecubicle.route-producer.v1" or producer["profile"] != "homebrew-si-1":
        raise ValueError("unexpected route producer receipt")
    paths = ("guest.c", "start.s", "link.ld")
    sources = {f"fixtures/game-route/{name}": identity((FIXTURE / name).read_bytes()) for name in paths}
    if producer["source_inputs"] != sources:
        raise ValueError("changed route source inputs")
    data = _read_external(path, DOL_CAP)
    if not 0 < len(data) <= DOL_CAP or identity(data) != producer["dol"]:
        raise ValueError("changed or unsupported route DOL")
    return data


def run_replay(args, data):
    with tempfile.TemporaryDirectory(prefix="gamecubicle-route-replay-") as directory:
        work = Path(directory)
        binary = work / "route_guest"
        dol = work / "verified.dol"
        dol.write_bytes(data)
        cmd = [args.cc, "-std=c17", "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Werror"]
        if args.sanitizers:
            cmd += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
        cmd += ["-I", args.include.resolve(), REPLAY, args.library.resolve(), "-o", binary]
        subprocess.run(cmd, check=True, timeout=30)
        for mode, marker in (("wrong-state", "route state "), ("wrong-pixel", "route pixel ")):
            result = subprocess.run([binary, dol, mode], text=True, capture_output=True, timeout=30)
            if result.returncode != 42 or result.stdout or not result.stderr.startswith(marker):
                raise ValueError(f"route replay control failed: {mode}, {result.stderr.strip()}")
        result = subprocess.run([binary, dol], check=True, text=True, capture_output=True, timeout=30)
        required = {(route, partition) for route in ("upper", "lower") for partition in ("4096", "997")}
        observed = set()
        lines = result.stdout.splitlines()
        if not lines or lines.pop() != "route_isolation_pass":
            raise ValueError("missing route machine/reset isolation result")
        for line in lines:
            prefix, route, partition, fields, work = line.split()
            if prefix != "route_guest_pass" or fields != "fields=23" or not work.startswith("update_work_upper="):
                raise ValueError(f"unexpected route replay result: {line}")
            if not 0 < int(work.split("=", 1)[1]) <= 4096:
                raise ValueError(f"route replay missed its update work bound: {line}")
            observed.add((route.removeprefix("route="), partition.removeprefix("partition=")))
        if result.stderr or len(lines) != len(required) or observed != required:
            raise ValueError("incomplete route replay inventory")
        print(result.stdout, end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dol", type=Path)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--include", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--sanitizers", action="store_true")
    args = parser.parse_args()
    try:
        run_replay(args, verified_dol(args.dol))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        stderr = getattr(error, "stderr", None)
        detail = f"\n{stderr.strip()}" if stderr else ""
        parser.exit(1, f"route replay refused: {error}{detail}\n")


if __name__ == "__main__":
    main()
