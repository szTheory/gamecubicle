#!/usr/bin/env python3
"""Unattended Steam Deck qualification for Phase 46 QUAL-02.

Reads fixtures/deck-qualification/bounds.json, recorded before any Deck
measurement, checks the host and tree, runs the absolute runtime lanes, then
the relative-cost sitting with its own A/A control, and writes separate
runtime and cost verdicts.

Usage:
  python3 -I tools/deck_qualify.py --run [--output DIR]
  python3 -I tools/deck_qualify.py --runtime-only [--output DIR]
  python3 -I tools/deck_qualify.py --cost-only [--output DIR]
  python3 -I tools/deck_qualify.py --self-test
  python3 -I tools/deck_qualify.py --dry-run

Exit status:
  0  both verdicts pass (Phase 47 unblocked)
  1  a verdict fails (runtime miss, stop-regression, or invalid after retries)
  2  harness or precondition failure
  3  host not quiet, or the total budget was exceeded

Standard library only. The bounds file is never written by this tool.
"""
import argparse
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOUNDS = ROOT / "fixtures/deck-qualification/bounds.json"
COST_BOUNDS = ROOT / "fixtures/cpu-oracle/bounds.json"
BASELINE = "5dd3535"
RUNTIME_BINARIES = ("cpu_api", "cpu_sweep_api", "cpu_fuzz_api")
MODEL = ROOT / "tools/cpu_reference.py"
BENCH = ROOT / "tools/bench.py"
VERDICT = ROOT / "tools/cpu_bench_verdict.py"
COST_RUNS = 6
SAMPLES = 15
BOUND_KEYS = {"schema", "host_class", "recorded", "status", "basis", "runtime_seconds",
              "ctest_timeout_scale", "quiet", "budgets", "cost", "note"}
RUNTIME_KEYS = {"oracle_check_and_self_test", "integer_ctest_normal",
                "integer_ctest_sanitizer", "ctest_timeout"}
BUDGET_KEYS = {"total_seconds", "quiet_wait_seconds", "runtime_lane_attempts",
               "cost_sittings", "bench_timeout_seconds", "ctest_process_timeout_seconds"}
VERDICT_LINE = re.compile(r"BENCH_VERDICT decision=(proceed|stop-regression|invalid-noise)")


class Stop(Exception):
    def __init__(self, reason, code=2):
        super().__init__(reason)
        self.reason = reason
        self.code = code


def say(message):
    print(message, flush=True)


def load_bounds():
    try:
        data = json.loads(BOUNDS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise Stop("cannot read the pre-registered Deck bounds: %s" % error)
    if not isinstance(data, dict) or set(data) != BOUND_KEYS:
        raise Stop("Deck bounds file has the wrong shape")
    if data["schema"] != "gamecubicle.deck-bounds.v1":
        raise Stop("Deck bounds schema is not gamecubicle.deck-bounds.v1")
    if data["status"] != "frozen-before-measurement":
        raise Stop("Deck bounds are not a frozen pre-registration")
    runtime = data["runtime_seconds"]
    if not isinstance(runtime, dict) or set(runtime) != RUNTIME_KEYS:
        raise Stop("Deck runtime bounds are incomplete")
    if not all(type(value) is int and value > 0 for value in runtime.values()):
        raise Stop("Deck runtime bounds must be positive integers")
    if type(data["ctest_timeout_scale"]) is not int or data["ctest_timeout_scale"] < 1:
        raise Stop("Deck CTest timeout scale is invalid")
    budgets = data["budgets"]
    if not isinstance(budgets, dict) or set(budgets) != BUDGET_KEYS:
        raise Stop("Deck budgets are incomplete")
    if not all(type(value) is int and value > 0 for value in budgets.values()):
        raise Stop("Deck budgets must be positive integers")
    if not isinstance(data["cost"], dict) or data["cost"].get("bounds_source") != "fixtures/cpu-oracle/bounds.json":
        raise Stop("Deck cost section must point at the frozen cost bounds")
    try:
        cost_bounds = json.loads(COST_BOUNDS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise Stop("cannot read the frozen cost bounds: %s" % error)
    if cost_bounds.get("baseline_revision") != data["cost"].get("baseline_revision"):
        raise Stop("Deck baseline revision differs from the frozen cost bounds")
    for key in RUNTIME_KEYS:
        if runtime[key] != cost_bounds["runtime_seconds"][key] * data["ctest_timeout_scale"]:
            raise Stop("Deck runtime bound %s does not equal the frozen bound times the scale" % key)
    return data


def load1():
    try:
        return float(os.getloadavg()[0])
    except (AttributeError, OSError):
        with open("/proc/loadavg", encoding="ascii") as handle:
            return float(handle.read().split()[0])


def quiet_ok(value, ncpu):
    return value <= ncpu / 4.0


def git(*args):
    result = subprocess.run(["git", "-C", str(ROOT)] + list(args), text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise Stop("git %s failed: %s" % (" ".join(args), result.stderr.strip()[-300:]))
    return result.stdout.strip()


def command(args, timeout, env=None, check=True):
    started = time.monotonic()
    try:
        result = subprocess.run([str(item) for item in args], cwd=ROOT, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, time.monotonic() - started
    if check and result.returncode != 0:
        detail = " | ".join(line.strip() for line in (result.stdout or "").splitlines() if line.strip())[-800:]
        raise Stop("command failed (%s): %s: %s" %
                   (result.returncode, " ".join(str(item) for item in args), detail))
    return result, time.monotonic() - started


def reading(tag, ncpu, logfile):
    value = load1()
    ok = quiet_ok(value, ncpu)
    line = "%s load1=%.2f ncpu=%d quiet=%s" % (tag, value, ncpu, "yes" if ok else "no")
    say("  " + line)
    with open(logfile, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    return ok


def performance_profile():
    governor = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
    preference = Path("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference")
    return (governor.read_text(encoding="ascii").strip() if governor.is_file() else None,
            preference.read_text(encoding="ascii").strip() if preference.is_file() else None)


def compiler_family():
    result = subprocess.run(["cc", "-dM", "-E", "-"], input="", text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if result.returncode != 0:
        return "unknown"
    if "__clang__" in result.stdout:
        return "clang"
    if "__GNUC__" in result.stdout:
        return "gcc"
    return "unknown"


def compiler_matches(family, required):
    return required == "any" or family == required


def preconditions(bounds, required_compiler="any"):
    if not sys.platform.startswith("linux") or platform.machine().lower() not in ("x86_64", "amd64"):
        raise Stop("registered for Linux x86-64 (Steam Deck); host is %s %s" %
                   (sys.platform, platform.machine()))
    if git("status", "--porcelain"):
        raise Stop("the working tree is not clean")
    verify = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify", BASELINE + "^{commit}"],
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if verify.returncode != 0:
        raise Stop("baseline revision %s is missing; clone with full history" % BASELINE)
    ancestor = subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", BASELINE, "HEAD"],
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if ancestor.returncode != 0:
        raise Stop("baseline revision %s is not an ancestor of HEAD" % BASELINE)
    for tool in (["cc", "--version"], ["cmake", "--version"]):
        result = subprocess.run(tool, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode != 0:
            raise Stop("%s is unavailable" % tool[0])
    family = compiler_family()
    if not compiler_matches(family, required_compiler):
        raise Stop("compiler family is %s, not the requested %s" % (family, required_compiler))
    ncpu = os.cpu_count() or 1
    if ncpu < 4:
        raise Stop("at least four logical CPUs are required; found %d" % ncpu)
    governor, preference = performance_profile()
    if governor != "performance" and preference != "performance":
        raise Stop("cpu performance profile is not active (governor=%s, epp=%s); set the Deck's "
                   "performance profile before the sitting" % (governor, preference), 3)
    return {"head": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}"),
            "ncpu": ncpu, "governor": governor, "energy_performance_preference": preference,
            "compiler_family": family,
            "cc": subprocess.run(["cc", "--version"], text=True, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT).stdout.splitlines()[0].strip()}


def output_dir(path):
    out = Path(path).expanduser().resolve() if path else Path.home() / "gamecubicle-deck-qualification"
    try:
        out.relative_to(ROOT)
    except ValueError:
        pass
    else:
        raise Stop("output directory must be outside the repository")
    out.mkdir(parents=True, exist_ok=True)
    return out


def configure(build, sanitizers, bounds):
    args = ["cmake", "-S", str(ROOT), "-B", str(build), "-DCMAKE_BUILD_TYPE=Release",
            "-DBUILD_TESTING=ON"]
    if sanitizers:
        args.append("-DGAMECUBICLE_SANITIZERS=ON")
    env = dict(os.environ, GC_TEST_TIMEOUT_SCALE=str(bounds["ctest_timeout_scale"]))
    result, elapsed = command(args, bounds["budgets"]["ctest_process_timeout_seconds"], env=env)
    say("configure %s in %.1f s" % (build.name, elapsed))


def build(build, bounds):
    result, elapsed = command(["cmake", "--build", str(build), "--target", *RUNTIME_BINARIES],
                              bounds["budgets"]["bench_timeout_seconds"])
    say("build %s in %.1f s" % (build.name, elapsed))


def runtime_lane(name, build_dir, bound, bounds, ncpu, logfile, deadline):
    attempts = bounds["budgets"]["runtime_lane_attempts"]
    process_timeout = bounds["budgets"]["ctest_process_timeout_seconds"]
    for attempt in range(1, attempts + 1):
        rows, quiet, failed = [], True, False
        for binary in RUNTIME_BINARIES:
            times = []
            for index in range(3):
                if time.monotonic() > deadline:
                    raise Stop("total budget exceeded during %s runtime" % name, 3)
                quiet = reading("%s before %s-%d" % (name, binary, index), ncpu, logfile) and quiet
                started = time.monotonic()
                try:
                    result = subprocess.run(["ctest", "-R", "^%s$" % binary, "--test-dir", str(build_dir),
                                             "--output-on-failure"], text=True,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                            timeout=process_timeout)
                    code, output = result.returncode, result.stdout
                except subprocess.TimeoutExpired:
                    code, output = None, "process timeout"
                times.append(time.monotonic() - started)
                say("  %s %s-%d %.3f s" % (name, binary, index, times[-1]))
                quiet = reading("%s after %s-%d" % (name, binary, index), ncpu, logfile) and quiet
                if code != 0:
                    say("  %s %s failed (exit %r): %s" % (name, binary, code, output[-400:]))
                    failed = True
            rows.append({"binary": binary, "seconds": [round(value, 3) for value in times],
                         "median": round(statistics.median(times), 3), "max": round(max(times), 3)})
        if not quiet and attempt < attempts:
            say("  %s attempt %d was not quiet; retrying" % (name, attempt))
            continue
        if not quiet:
            return {"status": "fail", "reason": "host-not-quiet", "rows": rows}
        if failed:
            return {"status": "fail", "reason": "ctest-failed", "rows": rows}
        missed = [row for row in rows if row["median"] > bound or row["max"] > bounds["runtime_seconds"]["ctest_timeout"]]
        return {"status": "fail" if missed else "pass",
                "reason": "runtime-bound-miss" if missed else None,
                "rows": rows, "bound": bound, "ctest_timeout": bounds["runtime_seconds"]["ctest_timeout"]}
    return {"status": "fail", "reason": "host-not-quiet", "rows": []}


def oracle_runtime(bound, bounds, ncpu, logfile, deadline):
    process_timeout = bounds["budgets"]["ctest_process_timeout_seconds"]
    for attempt in range(1, bounds["budgets"]["runtime_lane_attempts"] + 1):
        quiet = reading("oracle before", ncpu, logfile)
        total = 0.0
        failed = False
        for mode in ("--check", "--self-test"):
            if time.monotonic() > deadline:
                raise Stop("total budget exceeded during the oracle runtime", 3)
            started = time.monotonic()
            result = subprocess.run([sys.executable, "-I", "-B", str(MODEL), mode], cwd=ROOT, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=process_timeout)
            total += time.monotonic() - started
            if result.returncode != 0:
                say("  model %s failed (exit %s): %s" % (mode, result.returncode, result.stdout[-400:]))
                failed = True
        quiet = reading("oracle after", ncpu, logfile) and quiet
        if not quiet and attempt < bounds["budgets"]["runtime_lane_attempts"]:
            say("  oracle attempt %d was not quiet; retrying" % attempt)
            continue
        if not quiet:
            return {"status": "fail", "reason": "host-not-quiet", "seconds": round(total, 3)}
        if failed:
            return {"status": "fail", "reason": "model-failed", "seconds": round(total, 3)}
        return {"status": "fail" if total > bound else "pass",
                "reason": "runtime-bound-miss" if total > bound else None,
                "seconds": round(total, 3), "bound": bound}
    return {"status": "fail", "reason": "host-not-quiet", "seconds": None}


def cost_sitting(number, out, bounds, ncpu, logfile, deadline):
    raw = out / "raw" / ("sitting-%d" % number)
    raw.mkdir(parents=True, exist_ok=True)
    quiet = True
    for index in range(1, COST_RUNS + 1):
        for kind, extra in (("aa", ["--rev", BASELINE]), ("candidate", ["--tree", "."])):
            if time.monotonic() > deadline:
                raise Stop("total budget exceeded during cost sitting %d" % number, 3)
            quiet = reading("sitting %d before %s%d" % (number, kind, index), ncpu, logfile) and quiet
            target = raw / ("aa%d.json" % index if kind == "aa" else "b%d.json" % index)
            args = ["nice", "-n", "10", sys.executable, str(BENCH), "--rev", BASELINE] + extra + [
                "--rounds", "1", "--samples", str(SAMPLES), "--json-out", str(target)]
            result, elapsed = command(args, bounds["budgets"]["bench_timeout_seconds"], check=False)
            quiet = reading("sitting %d after %s%d" % (number, kind, index), ncpu, logfile) and quiet
            if result is None:
                return {"status": "fail", "reason": "bench-timeout", "quiet": quiet, "raw": str(raw)}
            if result.returncode != 0:
                say(result.stdout[-600:])
                return {"status": "fail", "reason": "bench-failed", "quiet": quiet, "raw": str(raw)}
            say("  sitting %d %s%d %.1f s" % (number, kind, index, elapsed))
    return {"status": "ok", "quiet": quiet, "raw": str(raw)}


def cost_verdict(raw):
    aa = sorted(raw.glob("aa*.json"))
    candidate = sorted(raw.glob("b*.json"))
    if len(aa) < COST_RUNS or len(candidate) < COST_RUNS:
        return {"status": "refused", "verdict_line": None, "reason": "missing-input-files"}
    result = subprocess.run([sys.executable, "-I", str(VERDICT), "--aa", *map(str, aa),
                             "--candidate", *map(str, candidate)], cwd=ROOT, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    lines = result.stdout.strip().splitlines()
    line = lines[-1] if lines else ""
    match = VERDICT_LINE.fullmatch(line)
    return {"status": match.group(1) if match else "refused", "verdict_line": line,
            "returncode": result.returncode, "stderr": result.stderr.strip()[-400:]}


def run_qualification(out, bounds, runtime_only=False, cost_only=False, required_compiler="any"):
    started = time.monotonic()
    deadline = started + bounds["budgets"]["total_seconds"]
    host = preconditions(bounds, required_compiler)
    ncpu, logfile = host["ncpu"], out / "load.txt"
    say("DECK_QUALIFY host=%s/%s ncpu=%d head=%s" % (platform.system(), platform.machine(), ncpu, host["head"]))
    report = {"schema": "gamecubicle.deck-qualification.v1", "host": host, "bounds": bounds,
              "runtime": {"status": "not-run"}, "cost": {"status": "not-run"},
              "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    try:
        waited = 0
        while not quiet_ok(load1(), ncpu):
            if waited >= bounds["budgets"]["quiet_wait_seconds"]:
                raise Stop("host-not-quiet after %d s" % waited, 3)
            say("  host is not quiet (load1=%.2f > %.2f); waiting 60 s" % (load1(), ncpu / 4.0))
            time.sleep(60)
            waited += 60
        if not cost_only:
            normal, san = out / "build-normal", out / "build-san"
            configure(normal, False, bounds)
            build(normal, bounds)
            normal_lane = runtime_lane("normal", normal, bounds["runtime_seconds"]["integer_ctest_normal"],
                                       bounds, ncpu, logfile, deadline)
            report["runtime"] = {"status": "running", "normal": normal_lane}
            say("RUNTIME_LANE normal %s" % " ".join(
                "%s=%.3f/%.3f" % (row["binary"], row["median"], row["max"]) for row in normal_lane["rows"]))
            configure(san, True, bounds)
            build(san, bounds)
            san_lane = runtime_lane("sanitizer", san, bounds["runtime_seconds"]["integer_ctest_sanitizer"],
                                    bounds, ncpu, logfile, deadline)
            report["runtime"] = {"status": "running", "normal": normal_lane, "sanitizer": san_lane}
            say("RUNTIME_LANE sanitizer %s" % " ".join(
                "%s=%.3f/%.3f" % (row["binary"], row["median"], row["max"]) for row in san_lane["rows"]))
            oracle = oracle_runtime(bounds["runtime_seconds"]["oracle_check_and_self_test"],
                                    bounds, ncpu, logfile, deadline)
            governor, preference = performance_profile()
            if governor != host["governor"] or preference != host["energy_performance_preference"]:
                raise Stop("cpu performance profile changed during the runtime lanes "
                           "(governor=%s, epp=%s)" % (governor, preference), 3)
            runtime_status = "pass" if all(item["status"] == "pass"
                                           for item in (normal_lane, san_lane, oracle)) else "fail"
            report["runtime"] = {"status": runtime_status, "normal": normal_lane, "sanitizer": san_lane,
                                 "oracle": oracle}
            say("RUNTIME_VERDICT status=%s normal=%s sanitizer=%s oracle=%s" % (
                runtime_status, normal_lane["status"], san_lane["status"], oracle["status"]))
            if runtime_status != "pass":
                report["cost"] = {"status": "not-run", "reason": "runtime failed"}
                return finish(out, report, started, 1)
        if not runtime_only:
            if report["runtime"].get("status") not in ("pass", "not-run"):
                return finish(out, report, started, 1)
            sittings = []
            for number in range(1, bounds["budgets"]["cost_sittings"] + 1):
                sitting = cost_sitting(number, out, bounds, ncpu, logfile, deadline)
                if sitting["status"] != "ok":
                    report["cost"] = {"status": "fail", "reason": sitting["reason"], "sittings": sittings}
                    return finish(out, report, started, 1)
                if not sitting["quiet"]:
                    archive = out / "raw" / ("invalid-host-%d" % number)
                    shutil.move(sitting["raw"], archive)
                    sittings.append({"sitting": number, "result": "invalid-host", "raw": str(archive)})
                    say("COST_SITTING %d invalid-host" % number)
                    continue
                verdict = cost_verdict(Path(sitting["raw"]))
                sittings.append({"sitting": number, "result": verdict["status"], "raw": sitting["raw"],
                                 "verdict_line": verdict["verdict_line"]})
                if verdict["status"] == "invalid-noise":
                    archive = out / "raw" / ("invalid-noise-%d" % number)
                    shutil.move(sitting["raw"], archive)
                    sittings[-1]["raw"] = str(archive)
                    say("COST_SITTING %d invalid-noise" % number)
                    continue
                report["cost"] = {"status": verdict["status"], "verdict_line": verdict["verdict_line"],
                                  "returncode": verdict["returncode"], "sittings": sittings,
                                  "raw": sitting["raw"]}
                say("COST_VERDICT status=%s line=%s" % (verdict["status"], verdict["verdict_line"]))
                break
            else:
                report["cost"] = {"status": "invalid-noise", "reason": "three invalid sittings",
                                  "sittings": sittings}
                say("COST_VERDICT status=invalid-noise sittings=%d" % len(sittings))
        return finish(out, report, started, 0 if report["cost"].get("status") == "proceed" else 1)
    except Stop as stop:
        report["stop_reason"] = stop.reason
        runtime = report.get("runtime", {})
        if runtime.get("status") == "running":
            lanes = [runtime.get("normal"), runtime.get("sanitizer"), runtime.get("oracle")]
            runtime["status"] = "fail" if any(lane and lane.get("status") == "fail" for lane in lanes) else "not-run"
        return finish(out, report, started, stop.code)


def finish(out, report, started, code):
    report["elapsed_seconds"] = round(time.monotonic() - started, 1)
    report["phase47_unblocked"] = (report["runtime"].get("status") == "pass"
                                   and report["cost"].get("status") == "proceed")
    (out / "deck-qualification.json").write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                                                 encoding="utf-8")
    summary = [
        "RUNTIME_VERDICT status=%s" % report["runtime"].get("status"),
        "COST_VERDICT status=%s" % report["cost"].get("status"),
        "PHASE47_UNBLOCKED %s" % ("yes" if report["phase47_unblocked"] else "no"),
        "elapsed_seconds=%s" % report["elapsed_seconds"],
    ]
    (out / "summary.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    if report.get("stop_reason"):
        say("STOP %s" % report["stop_reason"])
    for line in summary:
        say(line)
    return code


def self_test():
    bounds = load_bounds()
    cases = 0
    assert quiet_ok(2.0, 8) and not quiet_ok(2.01, 8) and quiet_ok(4.5, 18)
    cases += 3
    for line, expected in (("BENCH_VERDICT decision=proceed", "proceed"),
                           ("BENCH_VERDICT decision=stop-regression", "stop-regression"),
                           ("BENCH_VERDICT decision=invalid-noise", "invalid-noise"),
                           ("BENCH_VERDICT decision=other", None)):
        match = VERDICT_LINE.fullmatch(line)
        assert (match.group(1) if match else None) == expected
        cases += 1
    cost = json.loads(COST_BOUNDS.read_text(encoding="utf-8"))
    assert all(bounds["runtime_seconds"][key] == cost["runtime_seconds"][key] * bounds["ctest_timeout_scale"]
               for key in RUNTIME_KEYS)
    cases += 1
    assert bounds["budgets"]["runtime_lane_attempts"] >= 1 and bounds["budgets"]["cost_sittings"] >= 1
    cases += 1
    assert compiler_matches("gcc", "any") and compiler_matches("clang", "clang")
    assert not compiler_matches("gcc", "clang") and not compiler_matches("clang", "gcc")
    cases += 2
    assert compiler_family() in ("clang", "gcc", "unknown")
    cases += 1
    say("DECK_QUALIFY_SELFTEST_PASS cases=%d" % cases)


def dry_run():
    bounds = load_bounds()
    say("bounds=%s" % BOUNDS)
    say("host_class=%s" % bounds["host_class"])
    say("runtime_seconds=%s" % json.dumps(bounds["runtime_seconds"], sort_keys=True))
    say("ctest_timeout_scale=%d" % bounds["ctest_timeout_scale"])
    say("command: python3 -I tools/deck_qualify.py --run")
    say("runtime: configure/build %s then three ctest runs per binary per lane" % (", ".join(RUNTIME_BINARIES)))
    say("cost: %d A/A and %d candidate bench.py runs per sitting, up to %d sittings" %
        (COST_RUNS, COST_RUNS, bounds["budgets"]["cost_sittings"]))
    say("DECK_QUALIFY_DRY_RUN_PASS")


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--run", action="store_true", help="runtime lanes then the cost sitting")
    group.add_argument("--runtime-only", action="store_true")
    group.add_argument("--cost-only", action="store_true")
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--dry-run", action="store_true")
    parser.add_argument("--output", default=None)
    parser.add_argument("--compiler", choices=("any", "gcc", "clang"), default="any",
                        help="require this compiler family for the sitting")
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    if args.dry_run:
        dry_run()
        return 0
    out = output_dir(args.output)
    bounds = load_bounds()
    try:
        return run_qualification(out, bounds, runtime_only=args.runtime_only, cost_only=args.cost_only,
                                 required_compiler=args.compiler)
    except Stop as stop:
        say("STOP %s" % stop.reason)
        return stop.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
