#!/usr/bin/env python3
"""Original fixture generation and bounded, fail-closed local verification.

Literal source: thirteen independently documented PowerPC instruction words.
No decoder or interpreter code is imported to derive the expected guest result.
"""
import argparse
import copy
import json
from pathlib import Path
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
WORDS = (0x3CA00001, 0x60A50800, 0x38600005, 0x38800000, 0x7C841A14,
         0x3863FFFF, 0x2C030000, 0x4082FFF4, 0x90850000, 0x80C50000,
         0x90C50004, 0x48000008, 0x38E00063)
REQUIRED = {"original_sum", "unsupported_first", "lifecycle_copy_reset", "budget_edges",
            "split_repeatability", "inspection_edges", "arithmetic_branch_edges", "memory_fault_edges"}


def fixture():
    return b"".join(struct.pack(">I", w) for w in WORDS)


def outputs(build):
    data = fixture()
    header = ("/* Generated from tools/check.py; original fixture, no external assets. */\n"
              "static const unsigned char original_sum_bytes[] = {\n    " +
              ", ".join("0x%02x" % n for n in data) + "\n};\n").encode()
    return {build / "generated/original-sum.bin": data,
            build / "generated/original_sum.h": header}


def generation(build, write=False):
    for path, expected in outputs(build).items():
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(expected)
        elif not path.is_file() or path.read_bytes() != expected:
            raise ValueError("generated artifact missing or changed: " + path.name)


def run(args, timeout=60):
    result = subprocess.run([str(x) for x in args], cwd=ROOT, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    if result.returncode:
        raise ValueError("command failed (%s):\n%s" % (args[0], result.stdout))
    return result.stdout


def validate_report(report):
    if not isinstance(report, dict) or report.get("ndebug") is not True:
        raise ValueError("optimized always-on checks not established")
    cases = report.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("empty evidence inventory")
    names = []
    for case in cases:
        if not isinstance(case, dict) or case.get("status") != "passed":
            raise ValueError("failed/skipped/malformed case")
        n = case.get("checks")
        if type(n) is not int or n < 1:
            raise ValueError("case has no executed checks")
        names.append(case.get("name"))
    if len(names) != len(set(names)) or set(names) != REQUIRED:
        raise ValueError("missing/duplicate/unexpected evidence case")


def report_controls(report):
    bad = []
    empty = copy.deepcopy(report); empty["cases"] = []; bad.append(empty)
    missing = copy.deepcopy(report); missing["cases"].pop(); bad.append(missing)
    skipped = copy.deepcopy(report); skipped["cases"][0]["status"] = "skipped"; bad.append(skipped)
    duplicate = copy.deepcopy(report); duplicate["cases"].append(duplicate["cases"][0]); bad.append(duplicate)
    disabled = copy.deepcopy(report); disabled["ndebug"] = False; bad.append(disabled)
    for sample in bad:
        try:
            validate_report(sample)
        except ValueError:
            continue
        raise ValueError("report negative control was accepted")


def canonical(build):
    if (build / "CMakeCache.txt").exists() or any(p.exists() for p in outputs(build)):
        generation(build)
    else:
        generation(build, True)
    run(["cmake", "-S", ROOT, "-B", build, "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_TESTING=ON",
         "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON"])
    run(["cmake", "--build", build])
    generation(build)
    commands = json.loads((build / "compile_commands.json").read_text())
    if not commands or any("-std=c17" not in row["command"] and "/std:c17" not in row["command"] for row in commands):
        raise ValueError("explicit strict C17 not established")
    inventory = json.loads(run(["ctest", "--test-dir", build, "--show-only=json-v1"]))
    if [t["name"] for t in inventory["tests"]] != ["native_api"]:
        raise ValueError("CTest required inventory mismatch")
    report_path = build / "ctest-results.xml"
    report_path.unlink(missing_ok=True)
    result = run(["ctest", "--test-dir", build, "--output-on-failure", "--no-tests=error",
                  "--output-junit", report_path])
    xml = ET.parse(report_path).getroot()
    cases = xml.findall(".//testcase")
    if len(cases) != 1 or cases[0].get("name") != "native_api" or any(cases[0].find(x) is not None for x in ("failure", "error", "skipped")):
        raise ValueError("missing/failed/skipped CTest evidence")
    report = json.loads(cases[0].findtext("system-out", ""))
    validate_report(report); report_controls(report)
    exe = build / ("native_api.exe" if sys.platform == "win32" else "native_api")
    control = subprocess.run([str(exe), "--wrong-result"], capture_output=True, text=True, timeout=10)
    if control.returncode != 42 or control.stderr.strip() != "EXPECTED_WRONG_RESULT observed=15 expected=16":
        raise ValueError("wrong-result control failed for unexpected reason")
    print(result.strip())
    print("PASS: required semantic inventory, strict C17/NDEBUG, report controls and wrong-result rejection")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, default=ROOT / "build")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--generate", action="store_true")
    group.add_argument("--check-generation", action="store_true")
    args = parser.parse_args()
    build = args.build_dir.resolve()
    if args.generate or args.check_generation:
        generation(build, args.generate)
        print("PASS: generation" if args.generate else "PASS: check-only generation")
    else:
        canonical(build)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired, ET.ParseError) as exc:
        print("FAIL: " + str(exc), file=sys.stderr)
        sys.exit(1)
