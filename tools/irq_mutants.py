#!/usr/bin/env python3
"""Canonical interrupt planted-mutant campaign (stage 21m marker: the existence of tools/irq_mutants.py).

Usage: python3 -I tools/irq_mutants.py --build-dir <B> --campaign [--only name,name]
       python3 -I tools/irq_mutants.py --self-check          (no build; refusal controls for the verdict rules)
Environment: GC_IRQ_MUTANTS_FRESH=1 ignores the warm cache and re-measures cold (a cold run rewrites the cache).

Prints exactly one stdout line `SI_MUTANTS_PASS {"outcomes": {...}, ...}` (the prefix is the frozen gate's) and exits 0
when every mutant was detected; a survivor, wrong detection, timeout, build error, crash or a failing unmutated control
is a harness fault: one stderr line naming it and a non-zero exit, so the gate can never read a weakened campaign as a
pass. `--only` prints `SI_MUTANTS_PARTIAL {...}` (never accepted by the gate, never cached, never fails on a wrong case).

The campaign never writes the working tree: it copies the tree (git ls-files --cached --others --exclude-standard) into
a scratch directory, builds and runs an unmutated control first (every case of every campaign binary must pass), then
applies one exact-once source replacement per mutant in the scratch copy, builds only the executables that mutant needs,
runs them in order with a timeout and records the failing cases. Detection is by the mutant's named primary case: the
FIRST failing case of the ordered run must equal it. A first failure in any other case, a timeout, a build error, a crash
and a survivor are each recorded as such and are never a detection. The tool checks by digest that the tracked source,
test and tool files are unchanged after the run. The cache is written ONLY for a fully detected campaign, so a transient
failure under load can never become a permanent verdict. The only files written outside the scratch directory are
<B>/irq-mutants-cache.json and <B>/irq-mutants-record.json. Standard library only, self-contained.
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
BUILD_TIMEOUT = 180
GLOBAL_BUDGET = 840
SETTLE = 1.1
BINARIES = ("irq_unit_api", "int_delivery_api", "int_lines_api", "int_dec_api", "int_lifecycle_api")
CASE = re.compile(r'"name":"([^"]+)","checks":[0-9]+,"status":"failed"')
REQUIRED = ("unmutated_control", "ee_gate", "vector_offset", "srr0_off4", "srr1_restore", "rfi_no_msr", "mask_polarity",
            "edge_vs_level_ext", "level_vs_edge_dec", "dec_reload", "prio_swap", "entry_keeps_ee", "ack_not_cleared",
            "delivery_late", "refused_state_leak")
LINE = re.compile(r"SI_MUTANTS_PASS (\{.*\})")
CACHE_ROOTS = ("src/", "include/", "tests/", "CMakeLists.txt", "tools/irq_mutants.py", "fixtures/irq/")
GUARDED_ROOTS = ("src/", "include/", "tests/", "tools/", "CMakeLists.txt")
UNIT = ("irq_unit_api",)
# Each row: (name, file, exact-once search, replacement, primary case, binaries run in this order). Index 4 is the
# primary case: an inventory case name of a landed stage, never a private copy of the case list (the acceptance command
# and run() check membership against the frozen validator's set).
MUTANTS = (
    ("ee_gate", "src/machine.c",
     "    if (!(s->msr & GC_MSR_EE)) return 0;\n    return intr_select(s, m->ticks",
     "    return intr_select(s, m->ticks",
     "irq_unit_ee0_no_delivery", UNIT + ("int_delivery_api",)),
    ("vector_offset", "src/interrupt.h",
     "#define GC_INT_OFFSET_EXT UINT32_C(0x500)",
     "#define GC_INT_OFFSET_EXT UINT32_C(0x600)",
     "irq_unit_ee_set_with_pending", UNIT + ("int_delivery_api",)),
    ("srr0_off4", "src/interrupt.h",
     "    s->srr0 = pc;\n",
     "    s->srr0 = pc + 4u;\n",
     "irq_unit_ee_set_with_pending", UNIT + ("int_delivery_api",)),
    ("srr1_restore", "src/interrupt.h",
     "    s->srr1 = s->msr & GC_SRR1_ENTRY_MASK;\n",
     "    s->srr1 = s->msr & GC_SRR1_ENTRY_MASK & ~GC_MSR_FE0;\n",
     "irq_unit_srr1_msr_roundtrip", UNIT + ("int_delivery_api",)),
    ("rfi_no_msr", "src/interrupt.h",
     "    s->msr = (s->msr & ~GC_RFI_RESTORE_MASK) | (s->srr1 & GC_RFI_RESTORE_MASK);\n",
     "    s->msr = (s->msr & ~GC_RFI_RESTORE_MASK) | (s->msr & GC_RFI_RESTORE_MASK);\n",
     "irq_unit_srr1_msr_roundtrip", UNIT + ("int_delivery_api",)),
    ("mask_polarity", "src/machine.c",
     "    if (!external && m->intr.pi_mask) external = (pi_device_bits(m) & m->intr.pi_mask) != 0;\n",
     "    if (!external) external = (pi_device_bits(m) & (m->intr.pi_mask ? m->intr.pi_mask : UINT32_MAX)) != 0;\n",
     "irq_unit_mask_off", UNIT + ("int_lines_api",)),
    ("edge_vs_level_ext", "src/machine.c",
     "    m->registers.pc = intr_enter(&m->intr, m->registers.pc, vector);\n",
     "    m->registers.pc = intr_enter(&m->intr, m->registers.pc, vector);\n"
     "    if (vector == GC_INT_VECTOR_BASE + GC_INT_OFFSET_EXT) { m->vi.int_status = 0; }\n",
     "irq_unit_level_ack_missing", UNIT + ("int_lines_api",)),
    ("level_vs_edge_dec", "src/interrupt.h",
     "{ s->dec_pending = 0; ++s->taken_dec; }",
     "{ ++s->taken_dec; }",
     "irq_unit_dec_edge", UNIT + ("int_dec_api",)),
    ("dec_reload", "src/interrupt.h",
     "{ s->dec_pending = 0; ++s->taken_dec; }",
     "{ s->dec_pending = 0; s->dec_value = 0u; ++s->taken_dec; }",
     "irq_unit_dec_edge", UNIT + ("int_dec_api",)),
    ("prio_swap", "src/interrupt.h",
     "    if (external) return GC_INT_VECTOR_BASE + GC_INT_OFFSET_EXT;\n    intr_dec_settle(s, tb);\n"
     "    if (s->dec_pending) return GC_INT_VECTOR_BASE + GC_INT_OFFSET_DEC;\n    return 0;\n",
     "    intr_dec_settle(s, tb);\n    if (s->dec_pending) return GC_INT_VECTOR_BASE + GC_INT_OFFSET_DEC;\n"
     "    if (external) return GC_INT_VECTOR_BASE + GC_INT_OFFSET_EXT;\n    return 0;\n",
     "irq_unit_ext_over_dec", UNIT + ("int_dec_api", "int_delivery_api")),
    ("entry_keeps_ee", "src/interrupt.h",
     "    s->msr &= ~GC_MSR_ENTRY_CLEAR;\n",
     "    s->msr &= ~(GC_MSR_ENTRY_CLEAR & ~GC_MSR_EE);\n",
     "irq_unit_ee_set_with_pending", UNIT + ("int_delivery_api",)),
    ("ack_not_cleared", "src/vi.h",
     "        v->int_status &= (uint8_t)~(1u << ((offset - 0x30u) >> 2));\n",
     "        v->int_status |= (uint8_t)0u;\n",
     "irq_unit_level_ack_missing", UNIT + ("int_lines_api",)),
    ("delivery_late", "src/machine.c",
     "            const uint32_t vector = pending_vector(m);\n            if (vector) deliver_exception(m, vector);\n",
     "            const uint32_t vector = pending_vector(m);\n"
     "            if (vector && m->intr.dec_armed) { m->intr.dec_armed = 0; deliver_exception(m, vector); }\n"
     "            else m->intr.dec_armed = vector != 0;\n",
     "irq_unit_ee_set_with_pending", UNIT + ("int_delivery_api",)),
    ("refused_state_leak", "src/machine.c",
     "        return GC_UNSUPPORTED;\n    case 19:\n",
     "        r->gpr[0] += 1u;\n        return GC_UNSUPPORTED;\n    case 19:\n",
     "irq_unit_wrong_profile_refusal", UNIT + ("int_lifecycle_api",)),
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


def tool_identity():
    """First line of the compiler and cmake version strings; a missing tool is recorded as such."""
    found = {}
    for label, command in (("cc", [os.environ.get("CC") or "cc", "--version"]), ("cmake", ["cmake", "--version"])):
        try:
            out = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30,
                                 text=True, errors="replace").stdout
            found[label] = (out.splitlines() or ["unknown"])[0]
        except (OSError, subprocess.SubprocessError):
            found[label] = "unavailable"
    return found


def digest_of(names, roots):
    digest = hashlib.sha256()
    for name in names:
        if name.startswith(roots) or name in roots:
            digest.update(b"\0" + name.encode() + b"\0" + sha256((ROOT / name).read_bytes()).encode())
    return digest.hexdigest()


def cache_key(names):
    digest = hashlib.sha256()
    digest.update(json.dumps({"version": VERSION, "mutants": MUTANTS, "required": REQUIRED,
                              "tools": tool_identity()}, sort_keys=True).encode())
    digest.update(digest_of(names, CACHE_ROOTS).encode())
    return digest.hexdigest()


def fully_detected(outcomes):
    return (type(outcomes) is dict and set(outcomes) == set(REQUIRED) and outcomes["unmutated_control"] == "passed"
            and all(type(v) is str and v.startswith("detected:") for k, v in outcomes.items()
                    if k != "unmutated_control"))


def valid_line(line):
    match = LINE.fullmatch(line) if isinstance(line, str) else None
    if match is None:
        return False
    try:
        outcomes = json.loads(match[1])["outcomes"]
    except (ValueError, KeyError, TypeError):
        return False
    return fully_detected(outcomes)


def record_agrees(line, record):
    """A cache hit must agree with its own record: same mutants, same per-mutant outcomes."""
    try:
        outcomes = json.loads(LINE.fullmatch(line)[1])["outcomes"]
        mutants = record["mutants"]
        return (type(mutants) is dict and set(mutants) == set(REQUIRED) - {"unmutated_control"}
                and all(mutants[k].get("outcome") == outcomes[k] for k in mutants))
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def read_cache(path, key):
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if (type(data) is dict and data.get("version") == VERSION and data.get("key") == key
            and valid_line(data.get("line")) and type(data.get("record")) is dict
            and record_agrees(data["line"], data["record"])):
        return data
    return None


def write_json(path, value):
    temporary = path.with_name(path.name + ".tmp%d" % os.getpid())
    temporary.write_text(json.dumps(value, sort_keys=True, indent=1) + "\n")
    os.replace(temporary, path)


def apply_replacement(name, relative, text, search, replace):
    """Exact-once replacement; zero or several matches abort the campaign."""
    count = text.count(search)
    if count != 1:
        raise Fault("mutant %s search text matches %d times in %s (exactly once required)" % (name, count, relative))
    return text.replace(search, replace)


def classify(primary, failing, timed, crashed):
    """The verdict of one mutated run. Only a first failing case equal to the primary is a detection."""
    if timed:
        return "timeout"
    if failing:
        return "detected:" + primary if failing[0] == primary else "wrong_case:" + failing[0]
    return "crashed" if crashed else "survived"


def known_cases():
    """The frozen validator's case set for the landed stages (never a private copy), None when it cannot be read."""
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import check  # the frozen gate; imported only to read its inventory, never to run a lane
    finally:
        sys.path.pop(0)
    ids = [stage["id"] for stage in check.SI_STAGES if stage["id"] not in ("21m", "21d")]
    return check.si_case_names(check.si_requirements(check.ROOT, ids))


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

    def compile(self, binaries):
        jobs = str(max(1, min(4, os.cpu_count() or 1)))
        code, _, timed = self.spawn(["cmake", "--build", "build", "--parallel", jobs, "--target"] + list(binaries),
                                    BUILD_TIMEOUT)
        return "timeout" if timed else ("ok" if code == 0 else "build_error")

    def purge(self):
        # Objects, libraries and the campaign executables (the Phase 16 lesson).
        for path in self.build.rglob("*"):
            if path.is_file() and (path.suffix in (".o", ".a") or (path.parent == self.build and path.name in BINARIES)):
                path.unlink()

    def run_binaries(self, binaries):
        failing, timed, crashed, results = [], False, False, {}
        for binary in binaries:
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
        if self.compile(BINARIES) != "ok":
            raise Fault("unmutated control did not build")
        failing, timed, crashed, results = self.run_binaries(BINARIES)
        if failing or timed or crashed or set(results.values()) != {"passed"}:
            raise Fault("unmutated control did not pass: %s" % json.dumps(results, sort_keys=True))
        return results

    def mutant(self, row):
        name, relative, search, replace, primary, binaries = row
        path = self.tree / relative
        original = path.read_bytes()
        mutated = apply_replacement(name, relative, original.decode(), search, replace)
        began = time.monotonic()
        try:
            path.write_bytes(mutated.encode())
            time.sleep(SETTLE)
            os.utime(path)
            built = self.compile(binaries)
            if built != "ok":
                return {"outcome": built, "failing": [], "seconds": time.monotonic() - began}
            failing, timed, crashed, results = self.run_binaries(binaries)
        finally:
            path.write_bytes(original)
            if sha256(path.read_bytes()) != sha256(original):
                raise Fault("restore of %s not confirmed by digest" % relative)
            self.purge()
        return {"outcome": classify(primary, failing, timed, crashed), "failing": failing, "binaries": results,
                "primary": primary, "primary_hit": primary in failing, "seconds": time.monotonic() - began}


def campaign(build_dir, only):
    names = tree_files()
    rows = [r for r in MUTANTS if only is None or r[0] in only]
    if only is not None and len(rows) != len(only):
        raise Fault("unknown mutant in --only")
    if only is None:
        known = known_cases()
        missing = sorted(r[0] for r in MUTANTS if r[4] not in known)
        if missing:
            raise Fault("primary case outside the frozen validator's inventory: " + ", ".join(missing))
    cache = build_dir / "irq-mutants-cache.json"
    record_path = build_dir / "irq-mutants-record.json"
    key = cache_key(names)
    began = time.monotonic()
    fresh = os.environ.get("GC_IRQ_MUTANTS_FRESH") == "1"
    if only is None and not fresh:
        hit = read_cache(cache, key)
        if hit is not None:
            record = dict(hit["record"])
            record["mode"] = "warm"
            record["warm_seconds"] = time.monotonic() - began
            write_json(record_path, record)
            payload = json.loads(LINE.fullmatch(hit["line"])[1])
            payload.update(mode="warm", total_seconds=hit["record"].get("total_seconds"),
                           warm_seconds=record["warm_seconds"])
            return "SI_MUTANTS_PASS " + json.dumps(payload, sort_keys=True), True
    guard_before = digest_of(names, GUARDED_ROOTS)
    scratch = Path(tempfile.mkdtemp(prefix="gamecubicle-irq-mutants-"))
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
    if digest_of(tree_files(), GUARDED_ROOTS) != guard_before:
        raise Fault("the working tree changed during the campaign")
    record = {"mode": "cold", "version": VERSION, "key": key, "control": control, "mutants": details,
              "total_seconds": total}
    write_json(record_path, record)
    if only is not None:
        return "SI_MUTANTS_PARTIAL " + json.dumps({"outcomes": outcomes}, sort_keys=True), True
    line = "SI_MUTANTS_PASS " + json.dumps({"outcomes": outcomes}, sort_keys=True)
    if not fully_detected(outcomes):  # never cache a survivor, wrong case, timeout, build error or crash
        cache.unlink(missing_ok=True)
        bad = ", ".join("%s=%s" % (k, v) for k, v in outcomes.items() if k != "unmutated_control"
                        and not str(v).startswith("detected:"))
        raise Fault("campaign not fully detected: " + bad)
    write_json(cache, {"version": VERSION, "key": key, "line": line, "record": record})
    payload = json.loads(line[len("SI_MUTANTS_PASS "):])
    payload.update(mode="cold", total_seconds=total, warm_seconds=None)
    return "SI_MUTANTS_PASS " + json.dumps(payload, sort_keys=True), True


def self_check():
    """No build: every bad shape must be refused by the rules the campaign applies."""
    cases = 0

    def refuse(label, condition):
        nonlocal cases
        assert condition, label + " was not refused"
        cases += 1
        print("refused: " + label)

    good = {k: "detected:x" for k in REQUIRED}
    good["unmutated_control"] = "passed"
    line = "SI_MUTANTS_PASS " + json.dumps({"outcomes": good}, sort_keys=True)
    record = {"mutants": {k: {"outcome": v} for k, v in good.items() if k != "unmutated_control"}}
    assert valid_line(line) and record_agrees(line, record), "all-detected campaign must be cacheable"
    assert len(MUTANTS) == 14 and {r[0] for r in MUTANTS} | {"unmutated_control"} == set(REQUIRED)
    assert all(len(r) == 6 and r[5][0] == "irq_unit_api" for r in MUTANTS), "rows are name,file,search,replace,primary,bins"
    # the verdict of one run
    refuse("survivor", classify("p", [], False, False) == "survived" and not fully_detected(dict(good, ee_gate="survived")))
    refuse("timeout", classify("p", [], True, False) == "timeout" and not fully_detected(dict(good, ee_gate="timeout")))
    refuse("crash", classify("p", [], False, True) == "crashed" and not fully_detected(dict(good, ee_gate="crashed")))
    refuse("wrong primary", classify("p", ["q", "p"], False, False) == "wrong_case:q"
           and not fully_detected(dict(good, ee_gate="wrong_case:q")))
    refuse("build error", not fully_detected(dict(good, ee_gate="build_error")))
    refuse("failing unmutated control", not fully_detected(dict(good, unmutated_control="failed")))
    refuse("extra name", not fully_detected(dict(good, extra_name="detected:x")))
    refuse("missing name", not fully_detected({k: v for k, v in good.items() if k != "ee_gate"}))
    assert classify("p", ["p", "q"], False, False) == "detected:p"
    # a record that disagrees with the line is refused
    skewed = {"mutants": {k: dict(v) for k, v in record["mutants"].items()}}
    skewed["mutants"]["ee_gate"]["outcome"] = "survived"
    refuse("cache record disagreement", not record_agrees(line, skewed))
    # temporary copies: a missing and a duplicate replacement abort, an exact one applies once
    with tempfile.TemporaryDirectory(prefix="gamecubicle-irq-selfcheck-") as temporary:
        sample = Path(temporary) / "sample.c"
        sample.write_text("a = 1;\nb = 2;\nb = 2;\n")
        text = sample.read_text()
        for label, search in (("missing replacement", "c = 3;"), ("duplicate replacement", "b = 2;")):
            try:
                apply_replacement("sample", "sample.c", text, search, "x")
            except Fault:
                refuse(label, True)
            else:
                refuse(label, False)
        assert apply_replacement("sample", "sample.c", text, "a = 1;", "a = 9;").count("a = 9;") == 1
        # a timeout is real: a sleeping child is killed and reported as timed out
        scratch = Path(temporary) / "scratch"
        scratch.mkdir()
        run = Campaign(scratch, time.monotonic())
        run.tree.mkdir()
        _, _, expired = run.spawn([sys.executable, "-c", "import time; time.sleep(30)"], 1)
        refuse("real timeout", expired)
    print("IRQ_MUTANTS_SELFCHECK_PASS cases=%d" % cases)


def main(argv):
    if list(argv) == ["--self-check"]:
        self_check()
        return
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
            raise Fault("usage: irq_mutants.py --build-dir <B> --campaign [--only names]")
    if not run or build_dir is None or not build_dir.is_dir():
        raise Fault("usage: irq_mutants.py --build-dir <existing B> --campaign [--only names]")
    line, _ = campaign(build_dir.resolve(), only)
    print(line)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Fault as fault:
        print("irq_mutants: " + str(fault), file=sys.stderr)
        sys.exit(2)
    except (OSError, subprocess.SubprocessError) as error:
        print("irq_mutants: harness fault: %s" % error.__class__.__name__, file=sys.stderr)
        sys.exit(2)
