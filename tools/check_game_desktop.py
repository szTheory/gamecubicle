#!/usr/bin/env python3
"""Check the admitted desktop DOL against independent expectations using the public C API."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

import build_game_desktop as fixture


def render_header(expectations):
    pixel = expectations["pixels"]
    cue = expectations["cue"]
    names = dict(zip(("WIDTH", "HEIGHT", "STRIDE"), pixel["geometry"]))
    names.update({key.upper(): value for key, value in pixel.items() if key != "geometry"})
    names.update({
        "CUE_FIELD": cue["field"],
        "CUE_FRAMES": cue["frames"],
        "PCM_PERIOD": cue["period_ticks"],
        "WAVE_PERIOD": cue["sample_period"],
        "WAVE_STEP": cue["amplitude_step"],
        "END_FIELD": expectations["end_field"],
        "STATE_SLACK": expectations["state_deadline_slack_ticks"],
        "TICKS_PER_FIELD": expectations["ticks_per_field"],
    })
    header = ["/* Generated from the pre-observation desktop expectations. */"]
    header.extend(f"#define {key} {value}" for key, value in names.items())
    for name, columns, data in (("tape", 2, "input"), ("states", 7, "state")):
        header.append(f"static const unsigned {name}[][{columns}] = {{")
        for row in expectations[data]:
            header.append("    {" + ", ".join(str(value) for value in row) + "},")
        header.append("};")
    return "\n".join(header) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dol", type=Path)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--sanitizers", action="store_true")
    parser.add_argument("--candidate-receipt", type=Path)
    args = parser.parse_args()
    admission = (fixture.FIXTURE / "admission.json"
                 if not args.candidate_receipt else args.candidate_receipt)
    try:
        inputs = fixture.frozen_inputs()
        receipt = json.loads(admission.read_text())
        if not args.candidate_receipt:
            receipt = receipt["producer"]
        dol = read_dol(args.dol)
        actual = fixture.identity(dol)
        fixture.require(actual == receipt["dol"], "desktop DOL identity mismatch")
        for name, raw in inputs.items():
            fixture.require(fixture.identity(raw) == receipt["source_inputs"][name],
                            f"desktop source identity mismatch: {name}")
        expectations = json.loads(inputs["fixtures/game-desktop/expectations.json"])
        with tempfile.TemporaryDirectory(prefix="gamecubicle-desktop-replay-") as directory:
            work = Path(directory)
            (work / "desktop_expectations.h").write_text(render_header(expectations))
            binary = work / "desktop_guest"
            cmd = [args.cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
            if args.sanitizers:
                cmd.extend(("-fsanitize=address,undefined", "-fno-sanitize-recover=all"))
            cmd.extend(("-I", str(work), "-I", str(fixture.ROOT / "include"),
                        str(fixture.ROOT / "tests/desktop_guest.c"), str(args.library.resolve()),
                        "-o", str(binary)))
            subprocess.run(cmd, check=True, timeout=30)
            verified = work / "verified.dol"
            verified.write_bytes(dol)
            subprocess.run([binary, verified], check=True, timeout=120)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, f"desktop guest check failed: {error}\n")


def read_dol(path):
    with path.open("rb") as stream:
        data = stream.read(64 * 1024 + 1)
    fixture.require(0 < len(data) <= 64 * 1024, "desktop DOL size")
    return data


if __name__ == "__main__":
    main()
