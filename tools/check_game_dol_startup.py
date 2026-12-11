#!/usr/bin/env python3
"""Offline-gated, isolated focused check for the admitted DOL startup tracer."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bounded_process

PREFLIGHT = (
    ([sys.executable, "-I", str(ROOT / "tools/check_game_dol_admission.py"), "--offline-suite"],
     "DOL_ADMISSION_OFFLINE_SUITE_PASS"),
    ([sys.executable, str(ROOT / "tools/check.py"), "--preflight"], "PASS: preflight"),
)

REPORT_SCHEMA = "gamecubicle.dol-startup.v1"
REPLAY_CALL_LIMIT = 10000
REPLAY_CASES = {
    "dol_replay_burst": ("large", 5, 4, 3691116),
    "dol_replay_partitioned": ("small", 5, 4, 3691116),
}
CONTROL_MARKERS = {
    "--wrong-score": "EXPECTED_DOL_WRONG_RESULT checkpoint=boot word=score observed=0 expected=1",
    "--wrong-bound": "EXPECTED_DOL_WRONG_BOUND checkpoint=return_one tick=11073348",
    "--malformed-dol": "EXPECTED_DOL_MALFORMED cases=3 preserved=1",
    "--unsupported-form": "EXPECTED_DOL_UNSUPPORTED_FORM pc=80003100 retired=0 sticky=1",
    "--unsupported-service": "EXPECTED_DOL_UNSUPPORTED_SERVICE pc=80003108 retired=2 cases=3 sticky=1",
}
CONTROL_TIMEOUT = 10


def valid_bounded_seconds(value, limit):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= limit


def expected_route_marker():
    route_path = ROOT / "fixtures/game/dol-oracle.json"
    raw = route_path.read_bytes()
    if len(raw) > 128 * 1024:
        raise RuntimeError("DOL route manifest exceeds its offline read bound")
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise RuntimeError("DOL route manifest contains a duplicate field")
            result[key] = value
        return result
    route = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    digest = route.get("artifacts", {}).get("dol", {}).get("sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise RuntimeError("DOL route manifest has no admitted SHA256")
    return f"GAME_REF_DOL_ROUTE_PASS checkpoints=15 dol_sha256={digest}"


def validate_control(row):
    if (type(row) is not dict or set(row) != {"mode", "returncode", "expected_marker", "observed_output",
                                              "timeout_seconds", "timed_out"}):
        raise ValueError("DOL semantic control receipt schema mismatch")
    mode = row["mode"]
    if type(mode) is not str or type(row["expected_marker"]) is not str or type(row["observed_output"]) is not str:
        raise ValueError("DOL semantic control receipt fields are not strings")
    marker = CONTROL_MARKERS.get(mode)
    if (marker is None or row["expected_marker"] != marker or type(row["returncode"]) is not int or
            row["returncode"] != 42 or row["observed_output"].strip().splitlines() != _control_lines(mode, marker) or
            type(row["timeout_seconds"]) not in (int, float) or row["timeout_seconds"] != CONTROL_TIMEOUT or
            row["timed_out"] is not False):
        raise ValueError("DOL semantic control failed or timed out: " + str(mode))


def _control_lines(mode, marker):
    if mode == "--wrong-score":
        return [
            "DOL_API_ENTRY_PASS profile=5 ticks=0 sections=2 bss=1320 ram=25165824 generation=1",
            "DOL_API_STARTUP_PASS services=10 dsp_status=00000004 si_status=00000000 capture_tick=80946 pcm_tick=10134 source=PCM refused=0",
            marker,
        ]
    return [marker]


def validate_report(report):
    if type(report) is not dict or set(report) != {"schema", "build_type", "route_marker", "cases", "controls"}:
        raise ValueError("DOL startup report schema mismatch")
    if (report["schema"] != REPORT_SCHEMA or report["build_type"] != "Release" or
            report["route_marker"] != expected_route_marker()):
        raise ValueError("DOL startup report identity or build type mismatch")
    cases = report["cases"]
    if type(cases) is not list or len(cases) != 7:
        raise ValueError("DOL startup case inventory is empty or incomplete")
    by_name = {}
    for case in cases:
        if type(case) is not dict or type(case.get("name")) is not str or case.get("name") in by_name:
            raise ValueError("DOL startup case identity is malformed or duplicated")
        name = case.get("name")
        expected_fields = {"name", "checks", "status"} | ({"checkpoints", "samples", "retired", "calls"} if name in REPLAY_CASES else set())
        if set(case) != expected_fields or case.get("status") != "passed" or type(case.get("checks")) is not int or case["checks"] <= 0:
            raise ValueError("DOL startup case failed, skipped, or has no checks")
        by_name[name] = case
    expected_names = {"dol_entry_reset", "dol_startup_services", "dol_malformed_replacement",
                      "dol_unsupported_form", "dol_unsupported_service", *REPLAY_CASES}
    if set(by_name) != expected_names:
        raise ValueError("DOL startup case roster mismatch")
    for name, (_, checkpoints, samples, retired) in REPLAY_CASES.items():
        case = by_name[name]
        if (any(type(case[field]) is not int for field in ("checkpoints", "samples", "retired", "calls")) or
                case["calls"] <= 0 or case["calls"] > REPLAY_CALL_LIMIT or
                (case["checkpoints"], case["samples"], case["retired"]) != (checkpoints, samples, retired)):
            raise ValueError("DOL replay checkpoint, sample, or retirement evidence mismatch: " + name)
    controls = report["controls"]
    if type(controls) is not list or len(controls) != len(CONTROL_MARKERS):
        raise ValueError("DOL semantic-control roster missing or malformed")
    seen = set()
    for row in controls:
        validate_control(row)
        if row["mode"] in seen:
            raise ValueError("DOL semantic-control roster duplicated")
        seen.add(row["mode"])
    if seen != set(CONTROL_MARKERS):
        raise ValueError("DOL semantic-control roster mismatch")


def report_from_output(output, controls):
    if not isinstance(output, str) or not output.strip() or "DOL_API_FAIL" in output:
        raise ValueError("DOL startup CTest output is empty or reports a harness failure")
    expected = Counter({
        "DOL_API_ENTRY_PASS profile=5 ticks=0 sections=2 bss=1320 ram=25165824 generation=1": 1,
        "DOL_API_ENTRY_PASS profile=5 ticks=0 sections=2 bss=1320 ram=25165824 generation=2": 1,
        "DOL_API_STARTUP_PASS services=10 dsp_status=00000004 si_status=00000000 capture_tick=80946 pcm_tick=10134 source=PCM refused=0": 2,
        "DOL_API_BOOT_PASS tick=8108100 retired=2702700 mailbox=10 software_xfb=768": 2,
        "DOL_API_RESET_PASS owned_image=1 generation=2 reboot=1": 1,
        CONTROL_MARKERS["--malformed-dol"]: 1,
        CONTROL_MARKERS["--unsupported-form"]: 1,
        CONTROL_MARKERS["--unsupported-service"]: 1,
    })
    semantic_lines = []
    for line in output.splitlines():
        candidate = re.sub(r"^\s*\d+:\s?", "", line)
        if candidate.startswith(("DOL_API_", "EXPECTED_DOL_")):
            semantic_lines.append(candidate)
    observed_lines = semantic_lines
    observed = Counter(observed_lines)
    replay_calls = {}
    replay_lines = [line for line in observed_lines if line.startswith("DOL_API_REPLAY_PASS ")]
    for line in replay_lines:
        match = re.fullmatch(r"DOL_API_REPLAY_PASS partition=(large|small) checkpoints=5 samples=4 retired=3691116 calls=([1-9][0-9]*)", line)
        if match is None or match[1] in replay_calls or int(match[2]) > REPLAY_CALL_LIMIT:
            raise ValueError("DOL replay marker changed, duplicated, or has no bounded call count")
        replay_calls[match[1]] = int(match[2])
    non_replay = [line for line in observed_lines if not line.startswith("DOL_API_REPLAY_PASS ")]
    if Counter(non_replay) != expected or set(replay_calls) != {"large", "small"} or len(replay_lines) != 2:
        missing = list((expected - Counter(non_replay)).elements())
        unexpected = list((Counter(non_replay) - expected).elements())
        context = [line for line in output.splitlines() if "DOL_API_" in line or "EXPECTED_DOL_" in line]
        raise ValueError("DOL startup output marker mismatch; missing=%r unexpected=%r observed=%r" %
                         (missing, unexpected, context[:20]))
    cases = [
        {"name": "dol_entry_reset", "checks": 3, "status": "passed"},
        {"name": "dol_startup_services", "checks": 20, "status": "passed"},
        {"name": "dol_replay_burst", "checks": 9, "checkpoints": 5, "samples": 4, "retired": 3691116, "calls": replay_calls["large"], "status": "passed"},
        {"name": "dol_replay_partitioned", "checks": 9, "checkpoints": 5, "samples": 4, "retired": 3691116, "calls": replay_calls["small"], "status": "passed"},
        {"name": "dol_malformed_replacement", "checks": 3, "status": "passed"},
        {"name": "dol_unsupported_form", "checks": 1, "status": "passed"},
        {"name": "dol_unsupported_service", "checks": 3, "status": "passed"},
    ]
    report = {"schema": REPORT_SCHEMA, "build_type": "Release", "route_marker": expected_route_marker(),
              "cases": cases, "controls": controls}
    validate_report(report)
    return report


def run_controls(executable, execute):
    controls = []
    for mode, marker in CONTROL_MARKERS.items():
        try:
            returncode, output = execute([str(executable), mode], CONTROL_TIMEOUT)
            timed_out = False
        except subprocess.TimeoutExpired:
            returncode, output, timed_out = None, "", True
        controls.append({"mode": mode, "returncode": returncode, "expected_marker": marker,
                         "observed_output": output, "timeout_seconds": CONTROL_TIMEOUT,
                         "timed_out": timed_out})
    return controls


def self_test():
    lines = [
        "DOL_API_ENTRY_PASS profile=5 ticks=0 sections=2 bss=1320 ram=25165824 generation=1",
        "DOL_API_ENTRY_PASS profile=5 ticks=0 sections=2 bss=1320 ram=25165824 generation=2",
        "DOL_API_STARTUP_PASS services=10 dsp_status=00000004 si_status=00000000 capture_tick=80946 pcm_tick=10134 source=PCM refused=0",
        "DOL_API_STARTUP_PASS services=10 dsp_status=00000004 si_status=00000000 capture_tick=80946 pcm_tick=10134 source=PCM refused=0",
        "DOL_API_BOOT_PASS tick=8108100 retired=2702700 mailbox=10 software_xfb=768",
        "DOL_API_BOOT_PASS tick=8108100 retired=2702700 mailbox=10 software_xfb=768",
        "DOL_API_RESET_PASS owned_image=1 generation=2 reboot=1",
        "DOL_API_REPLAY_PASS partition=large checkpoints=5 samples=4 retired=3691116 calls=957",
        "DOL_API_REPLAY_PASS partition=small checkpoints=5 samples=4 retired=3691116 calls=4929",
        *[CONTROL_MARKERS[mode] for mode in ("--malformed-dol", "--unsupported-form", "--unsupported-service")],
    ]
    controls = [{"mode": mode, "returncode": 42, "expected_marker": marker,
                 "observed_output": "\n".join(_control_lines(mode, marker)),
                 "timeout_seconds": CONTROL_TIMEOUT, "timed_out": False}
                for mode, marker in CONTROL_MARKERS.items()]
    good = report_from_output("\n".join(lines), controls)
    validate_report(good)
    at_limit_lines = list(lines)
    at_limit_lines[7] = at_limit_lines[7].replace("calls=957", f"calls={REPLAY_CALL_LIMIT}")
    at_limit = report_from_output("\n".join(at_limit_lines), controls)
    if at_limit["cases"][2]["calls"] != REPLAY_CALL_LIMIT:
        raise ValueError("DOL replay call limit positive self-test was not accepted")
    bad = []
    missing = json.loads(json.dumps(good)); missing["cases"].pop(); bad.append(missing)
    changed = json.loads(json.dumps(good)); changed["cases"][2]["retired"] += 1; bad.append(changed)
    no_progress = json.loads(json.dumps(good)); no_progress["cases"][2]["retired"] = 0; bad.append(no_progress)
    skipped = json.loads(json.dumps(good)); skipped["cases"][0]["status"] = "skipped"; bad.append(skipped)
    duplicate = json.loads(json.dumps(good)); duplicate["cases"].append(duplicate["cases"][0]); bad.append(duplicate)
    empty = json.loads(json.dumps(good)); empty["cases"] = []; bad.append(empty)
    wrong_marker = json.loads(json.dumps(good)); wrong_marker["controls"][0]["observed_output"] = "wrong"; bad.append(wrong_marker)
    crashed = json.loads(json.dumps(good)); crashed["controls"][0]["returncode"] = -11; bad.append(crashed)
    timeout = json.loads(json.dumps(good)); timeout["controls"][0]["timed_out"] = True; bad.append(timeout)
    unknown = json.loads(json.dumps(good)); unknown["controls"][0]["mode"] = "--unknown"; bad.append(unknown)
    over_limit_report = json.loads(json.dumps(good)); over_limit_report["cases"][2]["calls"] = REPLAY_CALL_LIMIT + 1; bad.append(over_limit_report)
    for sample in bad:
        try:
            validate_report(sample)
        except (TypeError, ValueError):
            continue
        raise ValueError("DOL startup report negative self-test was accepted")
    for output in ("", "unrelated output", "DOL_API_FAIL case=crash"):
        try:
            report_from_output(output, controls)
        except ValueError:
            continue
        raise ValueError("DOL startup empty or harness-failure output was accepted")
    over_limit_marker = list(lines)
    over_limit_marker[8] = over_limit_marker[8].replace("calls=4929", f"calls={REPLAY_CALL_LIMIT + 1}")
    try:
        report_from_output("\n".join(over_limit_marker), controls)
    except ValueError:
        pass
    else:
        raise ValueError("DOL replay marker above the call limit was accepted")
    print("DOL_STARTUP_SELFTEST_PASS cases=7 controls=5 negatives=15")


def run(argv, timeout=120):
    try:
        code, output = bounded_process.run_tool(argv, ROOT,
            {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C", "HOME": os.environ.get("HOME", "")},
            timeout=timeout, output_limit=65536)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("subprocess timeout: deadline exceeded; distinct from guest no-progress") from error
    return code, output


def preflight():
    for argv, marker in PREFLIGHT:
        code, output = run(argv, timeout=45)
        if code != 0 or marker not in output:
            raise RuntimeError("offline preflight failed: " + marker + "\n" + output[-3000:])
    argv = [sys.executable, "-I", str(ROOT / "tools/game_reference.py"), "--check-dol-route"]
    code, output = run(argv, timeout=45)
    if code != 0 or output.strip() != expected_route_marker():
        raise RuntimeError("offline source-route preflight failed\n" + output[-3000:])


def focused():
    started = time.monotonic()
    preflight()
    with tempfile.TemporaryDirectory(prefix="gamecubicle-dol-startup-") as temporary:
        build = Path(temporary) / "build"
        code, output = run(["cmake", "-S", str(ROOT), "-B", str(build), "-DCMAKE_BUILD_TYPE=Release"], 90)
        if code != 0:
            raise RuntimeError("focused CMake configuration failed\n" + output[-5000:])
        code, output = run(["cmake", "--build", str(build), "--target", "game_dol_api", "--parallel", "2"], 180)
        if code != 0:
            raise RuntimeError("focused Release build failed\n" + output[-5000:])
        ctest = ["ctest", "--test-dir", str(build), "-R", "^game_dol_api$", "--output-on-failure", "-V"]
        code, inventory = run(["ctest", "--test-dir", str(build), "-N", "-R", "^game_dol_api$"], 30)
        if code != 0 or not re.search(r"Total Tests:\s*1\b", inventory):
            raise RuntimeError("focused CTest discovery missing or ambiguous\n" + inventory[-3000:])
        code, output = run(ctest, 120)
        if code != 0 or not re.search(r"1/1 Test #\d+: game_dol_api.*Passed", output):
            raise RuntimeError("focused DOL CTest failed or omitted semantic receipt\n" + output[-5000:])
        executable = build / "game_dol_api"
        if not executable.is_file():
            raise RuntimeError("focused DOL executable missing")
        controls = run_controls(executable, lambda argv, timeout: run(argv, timeout))
        report = report_from_output(output, controls)
    elapsed = time.monotonic() - started
    print("DOL_STARTUP_REPORT " + json.dumps(report, sort_keys=True, separators=(",", ":")))
    print(f"GAME_DOL_STARTUP_FOCUSED_PASS entry=1 boot=1 replay_partitions=2 refusals=3 wrong_score=1 wrong_bound=1 elapsed_seconds={elapsed:.3f}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--focused", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        if args.self_test:
            self_test()
        elif args.focused:
            focused()
        else:
            parser.error("--focused or --self-test is required")
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
        print("GAME_DOL_STARTUP_FOCUSED_FAIL: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
