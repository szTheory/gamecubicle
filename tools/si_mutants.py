#!/usr/bin/env python3
"""Canonical SI planted-mutant campaign (stage 18m marker once it is named tools/si_mutants.py).

Usage: python3 -I tools/si_mutants.py --build-dir <B> --campaign [--only name,name]

Prints exactly one stdout line `SI_MUTANTS_PASS {"outcomes": {...}}` (sorted keys) and exits 0 even when a mutant
survived (the gate names the survivor); a harness fault exits non-zero with one stderr line. `--only` prints
`SI_MUTANTS_PARTIAL {...}` instead (never accepted by the gate, never cached).

The campaign never writes the working tree: it copies the tree (git ls-files --cached --others --exclude-standard)
into a scratch directory, runs an unmutated control first, then applies one exact-once source replacement per mutant,
builds the four SI test binaries, runs them with a timeout and records the first failing case. The only files written
outside the scratch directory are <B>/si-mutants-cache.json and <B>/si-mutants-record.json. A timeout, build error,
crash or survivor is recorded as such and is never a detection. Standard library only, self-contained.
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VERSION = "1"
ROOT = Path(__file__).resolve().parent.parent
RUN_TIMEOUT = 60
BUILD_TIMEOUT = 120
GLOBAL_BUDGET = 600
SETTLE = 1.1
BINARIES = ("si_api", "si_transfer_api", "pad_api", "si_guest_api")
CASE = re.compile(r'"name":"([^"]+)","checks":[0-9]+,"status":"failed"')
REQUIRED = ("unmutated_control", "latch_point", "ge_vs_gt", "port_stride", "stick_xy_swap", "trigger_vs_click",
            "rumble_polarity", "write1_clear", "region_fall_through")
LINE = re.compile(r"SI_MUTANTS_PASS (\{.*\})")
CACHE_EXCLUDED_DIRS = ("docs/", ".planning/")
CACHE_EXCLUDED_FILES = ("README.md", "fixtures/si-stages.txt")

# (name, file, exact-once search, replacement, expected primary case)
MUTANTS = (
    ("latch_point", "src/si.h",
     "if (field_ended) { si_poll_latch(s); return; }",
     "if (field_ended) return;\n    if (half_line == 1u) si_poll_latch(s);",
     "poll_schedule_nominal"),
    ("ge_vs_gt", "src/machine.c",
     "pad->struct_size!=sizeof(gc_pad_port) || port>=GC_PAD_PORTS",
     "pad->struct_size!=sizeof(gc_pad_port) || port>GC_PAD_PORTS",
     "pad_set_refusals"),
    ("port_stride", "src/si.h",
     "<< (24u - 8u * ch)",
     "<< (24u - 7u * ch)",
     "si_status_w1c"),
    ("stick_xy_swap", "src/machine.c",
     "(uint8_t)((int)pad->stick_x+128),(uint8_t)((int)pad->stick_y+128),",
     "(uint8_t)((int)pad->stick_y+128),(uint8_t)((int)pad->stick_x+128),",
     "pad_set_contract"),
    ("trigger_vs_click", "src/machine.c",
     "pad->trigger_l,pad->trigger_r};",
     "(uint8_t)((pad->buttons & GC_PAD_L_CLICK) ? 255 : 0),(uint8_t)((pad->buttons & GC_PAD_R_CLICK) ? 255 : 0)};",
     "pad_set_contract"),
    ("rumble_polarity", "src/si.h",
     "byte == 1u ? 1u : byte == 2u ? 2u : 0u",
     "byte == 1u ? 2u : byte == 2u ? 1u : 0u",
     "pad_output_motor"),
    ("write1_clear", "src/si.h",
     "s->sisr[ch] = (uint8_t)(s->sisr[ch] & ~(field & GC_SISR_W1C));",
     "s->sisr[ch] = (uint8_t)((s->sisr[ch] & ~GC_SISR_W1C) | (field & GC_SISR_W1C));",
     "si_status_w1c"),
    ("region_fall_through", "src/machine.c",
     "(!r->needs_input || m->input)",
     "(!r->needs_input || m->input || !m->input)",
     "si_region_seam"),
)


class Fault(Exception):
    pass


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def tree_files():
    """Working-tree file list: git ls-files when ROOT is a work tree, else a walk skipping only build dirs."""
    git = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    inside = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if git.returncode == 0 and inside.returncode == 0 and Path(inside.stdout.decode().strip()).resolve() == ROOT:
        names = [n for n in git.stdout.decode().split("\0") if n]
    else:
        names = []
        for directory, dirs, files in os.walk(ROOT):
            relative = Path(directory).relative_to(ROOT)
            dirs[:] = [d for d in dirs if d != "__pycache__" and not (
                relative == Path(".") and (d == "build" or d.startswith("build-")))]
            names.extend(str(relative / f) if str(relative) != "." else f for f in files)
    return sorted(n for n in set(names) if (ROOT / n).is_file())


def cache_key(names):
    digest = hashlib.sha256()
    digest.update(json.dumps({"version": VERSION, "mutants": MUTANTS, "required": REQUIRED},
                             sort_keys=True).encode())
    for name in names:
        if name.startswith(CACHE_EXCLUDED_DIRS) or name in CACHE_EXCLUDED_FILES:
            continue
        digest.update(b"\0" + name.encode() + b"\0" + sha256((ROOT / name).read_bytes()).encode())
    return digest.hexdigest()


def valid_line(line):
    match = LINE.fullmatch(line) if isinstance(line, str) else None
    if match is None:
        return False
    try:
        outcomes = json.loads(match[1])["outcomes"]
    except (ValueError, KeyError, TypeError):
        return False
    return type(outcomes) is dict and set(outcomes) == set(REQUIRED) and outcomes["unmutated_control"] == "passed"


def read_cache(path, key):
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if (type(data) is dict and data.get("version") == VERSION and data.get("key") == key
            and valid_line(data.get("line")) and type(data.get("record")) is dict):
        return data
    return None


def write_json(path, value):
    temporary = path.with_name(path.name + ".tmp%d" % os.getpid())
    temporary.write_text(json.dumps(value, sort_keys=True, indent=1) + "\n")
    os.replace(temporary, path)


class Campaign:
    def __init__(self, scratch, started):
        self.scratch = scratch
        self.started = started
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(scratch / "home"),
                    "TMPDIR": str(scratch / "tmp")}
        (scratch / "home").mkdir()
        (scratch / "tmp").mkdir()
        self.tree = scratch / "tree"
        self.build = self.tree / "build"

    def budget(self):
        if time.monotonic() - self.started > GLOBAL_BUDGET:
            raise Fault("campaign exceeded the %d s global budget" % GLOBAL_BUDGET)

    def spawn(self, args, timeout):
        """(returncode, stdout, timed_out); the child gets its own process group, killed on timeout."""
        self.budget()
        process = subprocess.Popen(args, cwd=self.tree, env=self.env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                   errors="replace", start_new_session=True)
        try:
            stdout, _ = process.communicate(timeout=timeout)
            return process.returncode, stdout, False
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            return None, "", True

    def copy_tree(self, names):
        for name in names:
            target = self.tree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)

    def configure(self):
        code, _, timed = self.spawn(["cmake", "-S", ".", "-B", "build", "-DCMAKE_BUILD_TYPE=Release",
                                     "-DBUILD_TESTING=ON"], BUILD_TIMEOUT)
        if timed or code != 0:
            raise Fault("scratch configure failed")

    def compile(self):
        code, _, timed = self.spawn(["cmake", "--build", "build", "--target"] + list(BINARIES), BUILD_TIMEOUT)
        return "timeout" if timed else ("ok" if code == 0 else "build_error")

    def purge(self):
        # Objects, libraries and the four executables (the Phase 16 lesson); the generated guest product stays.
        for path in self.build.rglob("*"):
            if path.is_file() and (path.suffix in (".o", ".a") or (path.parent == self.build and path.name in BINARIES)):
                path.unlink()

    def run_binaries(self):
        failing, timed, crashed, results = [], False, False, {}
        for binary in BINARIES:
            code, stdout, expired = self.spawn([str(self.build / binary)], RUN_TIMEOUT)
            if expired:
                timed = True
                results[binary] = "timeout"
                continue
            cases = CASE.findall(stdout)
            failing.extend(cases)
            results[binary] = "failed" if cases else ("passed" if code == 0 else "crashed")
            if code != 0 and not cases:
                crashed = True
        return failing, timed, crashed, results

    def control(self):
        if self.compile() != "ok":
            raise Fault("unmutated control did not build")
        failing, timed, crashed, results = self.run_binaries()
        if failing or timed or crashed or set(results.values()) != {"passed"}:
            raise Fault("unmutated control did not pass: %s" % json.dumps(results, sort_keys=True))
        return results

    def mutant(self, row):
        name, relative, search, replace, primary = row
        path = self.tree / relative
        original = path.read_bytes()
        text = original.decode()
        if text.count(search) != 1:
            raise Fault("mutant %s search text matches %d times in %s (exactly once required)"
                        % (name, text.count(search), relative))
        began = time.monotonic()
        try:
            path.write_bytes(text.replace(search, replace).encode())
            time.sleep(SETTLE)
            os.utime(path)
            built = self.compile()
            if built != "ok":
                return {"outcome": built, "failing": [], "seconds": time.monotonic() - began}
            failing, timed, crashed, results = self.run_binaries()
        finally:
            path.write_bytes(original)
            if sha256(path.read_bytes()) != sha256(original):
                raise Fault("restore of %s not confirmed by digest" % relative)
            self.purge()
        if timed:
            outcome = "timeout"
        elif failing:
            outcome = "detected:" + (primary if primary in failing else failing[0])
        elif crashed:
            outcome = "crashed"
        else:
            outcome = "survived"
        return {"outcome": outcome, "failing": failing, "binaries": results, "seconds": time.monotonic() - began}


def campaign(build_dir, only):
    names = tree_files()
    rows = [r for r in MUTANTS if only is None or r[0] in only]
    if only is not None and len(rows) != len(only):
        raise Fault("unknown mutant in --only")
    cache = build_dir / "si-mutants-cache.json"
    record_path = build_dir / "si-mutants-record.json"
    key = cache_key(names)
    began = time.monotonic()
    fresh = os.environ.get("GC_SI_MUTANTS_FRESH") == "1"
    if only is None and not fresh:
        hit = read_cache(cache, key)
        if hit is not None:
            record = dict(hit["record"])
            record["mode"] = "warm"
            record["warm_seconds"] = time.monotonic() - began
            write_json(record_path, record)
            return hit["line"]
    scratch = Path(tempfile.mkdtemp(prefix="gamecubicle-si-mutants-"))
    try:
        run = Campaign(scratch, began)
        run.copy_tree(names)
        run.configure()
        control = run.control()
        run.purge()
        outcomes, details = {"unmutated_control": "passed"}, {}
        for row in rows:
            details[row[0]] = run.mutant(row)
            outcomes[row[0]] = details[row[0]]["outcome"]
        total = time.monotonic() - began
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    record = {"mode": "cold", "version": VERSION, "key": key, "control": control, "mutants": details,
              "total_seconds": total}
    write_json(record_path, record)
    if only is not None:
        return "SI_MUTANTS_PARTIAL " + json.dumps({"outcomes": outcomes}, sort_keys=True)
    line = "SI_MUTANTS_PASS " + json.dumps({"outcomes": outcomes}, sort_keys=True)
    write_json(cache, {"version": VERSION, "key": key, "line": line, "record": record})
    return line


def main(argv):
    build_dir, only, run = None, None, False
    arguments = list(argv)
    while arguments:
        item = arguments.pop(0)
        if item == "--build-dir" and arguments:
            build_dir = Path(arguments.pop(0))
        elif item == "--campaign":
            run = True
        elif item == "--only" and arguments:
            only = [n for n in arguments.pop(0).split(",") if n]
        else:
            raise Fault("usage: si_mutants.py --build-dir <B> --campaign [--only names]")
    if not run or build_dir is None or not build_dir.is_dir():
        raise Fault("usage: si_mutants.py --build-dir <existing B> --campaign [--only names]")
    print(campaign(build_dir.resolve(), only))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Fault as fault:
        print("si_mutants: " + str(fault), file=sys.stderr)
        sys.exit(2)
    except (OSError, subprocess.SubprocessError) as error:
        print("si_mutants: harness fault: %s" % error.__class__.__name__, file=sys.stderr)
        sys.exit(2)
