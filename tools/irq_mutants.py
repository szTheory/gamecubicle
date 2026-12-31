#!/usr/bin/env python3
"""Canonical interrupt planted-mutant campaign (stage 21m marker: the existence of tools/irq_mutants.py).

Usage: python3 -I tools/irq_mutants.py --build-dir <B> --campaign [--only name,name]
       python3 -I tools/irq_mutants.py --self-check          (no build; refusal controls for the verdict rules)
Environment: GC_IRQ_MUTANTS_FRESH=1 ignores the warm cache and re-measures cold (a cold run rewrites the cache).

Prints exactly one stdout line `SI_MUTANTS_PASS {"outcomes": {...}}` (the prefix is the frozen gate's) and exits 0
when every mutant was detected; a survivor, wrong detection, timeout, build error, crash or a failing unmutated control
is a harness fault: one stderr line naming it and a non-zero exit, so the gate can never read a weakened campaign as a
pass. `--only` prints `SI_MUTANTS_PARTIAL {...}` (never accepted by the gate, never cached, never fails on a wrong case).

Mutants run on a pool of min(4, CPUs) workers (GC_MUTANT_JOBS=1-8 overrides); results are written in table order.

The campaign never writes the working tree: each worker copies the tree (git ls-files --cached --others
--exclude-standard) into its own scratch directory, builds and runs an unmutated control first (every case of every campaign binary must pass), then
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
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

VERSION = "3"
ROOT = Path(__file__).resolve().parent.parent


def timeout_scale(environ=None):
    """Honor the CTest timeout scale on slower hosts; a malformed value fails closed."""
    raw = (os.environ if environ is None else environ).get("GC_TEST_TIMEOUT_SCALE") or "1"
    if not re.fullmatch(r"[1-9][0-9]?", raw):
        raise ValueError("GC_TEST_TIMEOUT_SCALE must be 1-99")
    return int(raw)


SCALE = timeout_scale()
# check.yml gives the whole job 20 minutes. The campaign runs late in the gate, so its own ceiling leaves room
# for the remaining stages instead of consuming the job timeout.
CAMPAIGN_BUDGET_CAP = 600
MAX_WORKERS = 4
RUN_TIMEOUT = 60 * SCALE
BUILD_TIMEOUT = 180 * SCALE
GLOBAL_BUDGET = min(840 * SCALE, CAMPAIGN_BUDGET_CAP)
BINARIES = ("irq_unit_api", "int_delivery_api", "int_lines_api", "int_dec_api", "int_lifecycle_api")
REQUIRED = ("unmutated_control", "ee_gate", "vector_offset", "srr0_off4", "srr1_restore", "rfi_no_msr", "mask_polarity",
            "edge_vs_level_ext", "level_vs_edge_dec", "dec_reload", "prio_swap", "entry_keeps_ee", "ack_not_cleared",
            "delivery_late", "refused_state_leak", "si_line_to_pi")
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
     "    m->registers.pc = intr_enter_preserve(&m->intr, m->registers.pc, vector, fp);\n",
     "    m->registers.pc = intr_enter_preserve(&m->intr, m->registers.pc, vector, fp);\n"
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
     "    s->msr &= ~(GC_MSR_ENTRY_CLEAR & ~(preserve_fp ? GC_MSR_FP : 0u));\n",
     "    s->msr &= ~(GC_MSR_ENTRY_CLEAR & ~(GC_MSR_EE | (preserve_fp ? GC_MSR_FP : 0u)));\n",
     "irq_unit_ee_set_with_pending", UNIT + ("int_delivery_api",)),
    ("ack_not_cleared", "src/vi.h",
     "        v->int_status &= (uint8_t)~(1u << ((offset - 0x30u) >> 2));\n",
     "        v->int_status |= (uint8_t)0u;\n",
     "irq_unit_level_ack_missing", UNIT + ("int_lines_api",)),
    ("delivery_late", "src/machine.c",
     "            const uint32_t vector = pending_vector(m);\n            if (vector) deliver_exception(m, vector, fp);\n",
     "            const uint32_t vector = pending_vector(m);\n"
     "            if (vector && m->intr.dec_armed) { m->intr.dec_armed = 0; deliver_exception(m, vector, fp); }\n"
     "            else m->intr.dec_armed = vector != 0;\n",
     "irq_unit_ee_set_with_pending", UNIT + ("int_delivery_api",)),
    ("refused_state_leak", "src/cpu.h",
     "        return GC_UNSUPPORTED;\n    case 19:\n",
     "        r->gpr[0] += 1u;\n        return GC_UNSUPPORTED;\n    case 19:\n",
     "irq_unit_wrong_profile_refusal", UNIT + ("int_lifecycle_api",)),
    ("si_line_to_pi", "src/machine.c",
     "    if (!external && m->intr.pi_mask) external = (pi_device_bits(m) & m->intr.pi_mask) != 0;",
     "    if (!external && m->intr.pi_mask) external = (pi_device_bits(m) & m->intr.pi_mask & ~GC_PI_CAUSE_SI) != 0;",
     "int_pi_registers", UNIT + ("int_lines_api",)),
)


class Fault(Exception):
    pass


def worker_count(mutants, environ=None, cpus=None):
    """GC_MUTANT_JOBS (1-8) or min(4, CPUs), and never more workers than mutants. A malformed value fails closed."""
    raw = (os.environ if environ is None else environ).get("GC_MUTANT_JOBS") or ""
    if raw and not re.fullmatch(r"[1-8]", raw):
        raise Fault("GC_MUTANT_JOBS must be 1-8")
    wanted = int(raw) if raw else min(MAX_WORKERS, cpus or os.cpu_count() or 1)
    return max(1, min(wanted, mutants))


def pooled(rows, states, prepare, apply, stop=None):
    """One thread per state: prepare(state), its unmutated control, then apply(state, row) until the rows run out.
    Results come back in row order. The first exception stops the handing out of rows and is raised here. An interrupt
    of this thread sets stop, which ends the handing out too, and is raised once every worker has ended, so the caller
    never removes a tree that is still being built in."""
    lock, failures, results, pending = threading.Lock(), [], [None] * len(rows), iter(enumerate(rows))
    stop = threading.Event() if stop is None else stop

    def work(state, ended):
        try:
            prepare(state)
            while True:
                with lock:
                    item = None if failures or stop.is_set() else next(pending, None)
                if item is None:
                    return
                results[item[0]] = apply(state, item[1])
        except BaseException as error:  # no worker may swallow a fault
            with lock:
                failures.append(error)
        finally:
            ended.set()

    # The waits are on events: before Python 3.13 an interrupted join() can leave a running thread marked as ended.
    ends = [threading.Event() for _ in states]
    threads = [threading.Thread(target=work, args=pair) for pair in zip(states, ends)]
    try:
        for thread in threads:
            thread.start()
        for ended in ends:
            ended.wait()
    except BaseException:
        stop.set()
        for thread, ended in zip(threads, ends):
            if thread.ident is not None:  # it was started
                ended.wait()
        raise
    if failures:
        raise failures[0]
    return results


def interrupted_pool():
    """SIGINT reaches the waiting caller while two workers each hold a row. Returns the rows begun and ended when the
    interrupt leaves the pool, which must be two and two; None if it never does."""
    states, stop = (0, 1), threading.Event()
    lock, begun, ended = threading.Lock(), [], []

    def apply(state, row):
        with lock:
            begun.append(row)
            if len(begun) == len(states):
                time.sleep(0.2)  # the caller is in its wait by now, as in a campaign
                signal.pthread_kill(threading.main_thread().ident, signal.SIGINT)
        stop.wait(5)  # the pool sets it
        # Still at work when a pool that does not wait would return; longest the one the caller waits for first.
        time.sleep(0.4 if state == 0 else 0.1)
        ended.append(row)

    previous = signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        pooled(MUTANTS, states, lambda _: None, apply, stop)
    except KeyboardInterrupt:
        return len(begun), len(ended)
    finally:
        signal.signal(signal.SIGINT, previous)
        stop.set()  # leaves no worker waiting if the pool did not set it
    return None


def assemble(rows, results):
    """Outcomes and details in the declared row order, whatever order the workers finished in."""
    details = {row[0]: detail for row, detail in zip(rows, results)}
    outcomes = {"unmutated_control": "passed"}
    outcomes.update((name, detail["outcome"]) for name, detail in details.items())
    return outcomes, details


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(text):
    """Decode JSON while refusing duplicate keys and non-standard constants."""
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError("non-standard JSON constant " + value)

    return json.loads(text, object_pairs_hook=unique_object, parse_constant=invalid_constant)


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
            and all(outcomes.get(row[0]) == "detected:" + row[4] for row in MUTANTS))


def valid_line(line):
    match = LINE.fullmatch(line) if isinstance(line, str) else None
    if match is None:
        return False
    try:
        payload = strict_json(match[1])
    except (ValueError, KeyError, TypeError):
        return False
    if type(payload) is not dict or set(payload) != {"outcomes"}:
        return False
    outcomes = payload["outcomes"]
    return fully_detected(outcomes)


def record_agrees(line, record):
    """A cache hit must prove a green control and each named first failure on declared binaries."""
    try:
        outcomes = strict_json(LINE.fullmatch(line)[1])["outcomes"]
        mutants = record["mutants"]
        inventories = known_case_inventories()
        if (type(record.get("control_binaries")) is not list or record["control_binaries"] != list(BINARIES) or
                type(record.get("control")) is not dict or set(record["control"]) != set(BINARIES) or
                any(result != "passed" for result in record["control"].values()) or
                type(record.get("control_cases")) is not dict or set(record["control_cases"]) != set(BINARIES) or
                record.get("inventory") != [row[0] for row in MUTANTS] or
                type(mutants) is not dict or set(mutants) != set(REQUIRED) - {"unmutated_control"}):
            return False
        for binary in BINARIES:
            names = record["control_cases"][binary]
            required = inventories.get(binary)
            if (type(names) is not list or not names or any(type(name) is not str or not name for name in names) or
                    len(names) != len(set(names)) or required is None or
                    (set(names) != required if not isinstance(required, frozenset) else not required <= set(names))):
                return False
        for row in MUTANTS:
            name, primary, binaries_run = row[0], row[4], list(row[5])
            detail = mutants[name]
            failing = detail.get("failing") if type(detail) is dict else None
            binaries = detail.get("binaries") if type(detail) is dict else None
            case_reports = detail.get("case_reports") if type(detail) is dict else None
            if (type(detail) is not dict or detail.get("outcome") != outcomes[name] or
                    detail.get("primary") != primary or detail.get("primary_hit") is not True or
                    detail.get("first_failure") != primary or
                    detail.get("binaries_run") != binaries_run or
                    type(failing) is not list or not failing or failing[0] != primary or
                    type(binaries) is not dict or set(binaries) != set(binaries_run) or
                    type(case_reports) is not dict or set(case_reports) != set(binaries_run)):
                return False
            observed_failures = []
            for binary in binaries_run:
                cases = case_reports[binary]
                if (type(cases) is not list or
                        [case.get("name") for case in cases if type(case) is dict] != record["control_cases"][binary]):
                    return False
                failed = []
                for case in cases:
                    if (type(case) is not dict or set(case) != {"name", "checks", "status"} or
                            type(case.get("checks")) is not int or case["checks"] < 1 or
                            case.get("status") not in ("passed", "failed")):
                        return False
                    if case["status"] == "failed":
                        failed.append(case["name"])
                if binaries[binary] != ("failed" if failed else "passed"):
                    return False
                observed_failures.extend(failed)
            if observed_failures != failing or observed_failures[0] != primary:
                return False
        ordered = record.get("ordered_results")
        if type(ordered) is not list or len(ordered) != len(MUTANTS):
            return False
        for row, entry in zip(MUTANTS, ordered):
            detail = mutants[row[0]]
            if (type(entry) is not dict or entry.get("name") != row[0] or entry.get("primary") != row[4] or
                    any(entry.get(field) != detail.get(field) for field in
                        ("outcome", "failing", "first_failure", "binaries", "binaries_run", "case_reports"))):
                return False
        return True
    except (OSError, ValueError, KeyError, TypeError, AttributeError, SystemExit):
        return False


def read_cache(path, key):
    try:
        data = strict_json(path.read_text())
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
    if count != 1 or search == replace:
        raise Fault("mutant %s search text matches %d times in %s (exactly once required)" % (name, count, relative))
    return text.replace(search, replace)


def validate_mutation_table(root=ROOT):
    for mutant in MUTANTS:
        name, relative, search, replace = mutant[:4]
        apply_replacement(name, relative, (Path(root) / relative).read_text(encoding="utf-8"), search, replace)
    return len(MUTANTS)


def classify(primary, failing, timed, crashed):
    """The verdict of one mutated run. Only a first failing case equal to the primary is a detection."""
    if timed:
        return "timeout"
    if crashed:
        return "crashed"
    if failing:
        return "detected:" + primary if failing[0] == primary else "wrong_case:" + failing[0]
    return "survived"


def known_case_inventories():
    """The frozen gate's per-binary requirements, preserving exact sets and Floor supersets."""
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import check  # the frozen gate; imported only to read its inventory, never to run a lane
    finally:
        sys.path.pop(0)
    return dict(check.si_requirements(check.ROOT, check.marker_ids(check.ROOT))["inventories"])


def parse_case_report(stdout, required, exact_cases=None):
    """Accept only strict, complete optimized case JSON matching required or green-control cases."""
    try:
        report = strict_json(stdout)
    except (TypeError, ValueError):
        return None
    if (type(report) is not dict or set(report) != {"ndebug", "cases"} or report.get("ndebug") is not True or
            type(report.get("cases")) is not list or not report["cases"]):
        return None
    names = []
    for case in report["cases"]:
        if (type(case) is not dict or set(case) != {"name", "checks", "status"} or
                type(case.get("name")) is not str or not case["name"] or
                type(case.get("checks")) is not int or case["checks"] < 1 or
                case.get("status") not in ("passed", "failed")):
            return None
        names.append(case["name"])
    named = set(names)
    if (len(names) != len(named) or
            (names != exact_cases if exact_cases is not None else
             (not required <= named if isinstance(required, frozenset) else named != required))):
        return None
    return report["cases"]


def report_status(cases, returncode):
    """Pair a valid report with its required process exit code; signals and empty output never pass."""
    if cases is None:
        return "invalid_report"
    has_failures = any(case["status"] == "failed" for case in cases)
    if has_failures:
        return "failed" if returncode == 1 else "invalid_report"
    return "passed" if returncode == 0 else "crashed"


class Campaign:
    def __init__(self, scratch, started, jobs=1):
        self.scratch = scratch.resolve()
        self.started = started
        self.jobs = jobs
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.scratch / "home"),
                    "TMPDIR": str(self.scratch / "tmp")}
        (self.scratch / "home").mkdir()
        (self.scratch / "tmp").mkdir()
        self.tree = (self.scratch / "tree").resolve()
        self.build = (self.tree / "build").resolve()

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
        code, _, timed = self.spawn(["cmake", "--build", "build", "--parallel", str(self.jobs), "--target"] +
                                    list(binaries), BUILD_TIMEOUT)
        return "timeout" if timed else ("ok" if code == 0 else "build_error")

    def purge(self):
        # Purge all compiler products and test executables, including multi-config subdirectories.
        removed = []
        for path in self.build.rglob("*"):
            if path.is_file() and (path.suffix in (".o", ".obj", ".a", ".lib") or path.name in BINARIES):
                removed.append(self.label(path))
                path.unlink()
        remaining = [p for p in self.build.rglob("*") if p.is_file() and
                     (p.suffix in (".o", ".obj", ".a", ".lib") or p.name in BINARIES)]
        if remaining:
            raise Fault("purge left build products: " + ", ".join(self.label(p) for p in remaining[:8]))
        return sorted(removed)

    def label(self, path):
        try:
            return path.relative_to(self.build).as_posix()
        except ValueError:
            raise Fault("build artifact escaped the build directory")

    def dep_inputs(self, depfile):
        try:
            raw = depfile.read_text(errors="replace").replace("\\\r\n", " ").replace("\\\n", " ")
        except OSError as error:
            raise Fault("cannot read compiler dependency file: " + error.__class__.__name__)
        _, separator, dependencies = raw.partition(":")
        if not separator:
            return set()
        found = set()
        for token in shlex.split(dependencies):
            try:
                found.add(Path(token).resolve())
            except OSError:
                continue
        return found

    def link_output(self, link_file):
        try:
            tokens = shlex.split(link_file.read_text(errors="replace"))
        except OSError:
            return None
        output = None
        for index, token in enumerate(tokens):
            if token == "-o" and index + 1 < len(tokens):
                output = tokens[index + 1]
                break
            if token.startswith("-o="):
                output = token[3:]
                break
            if token.startswith("-o") and len(token) > 2:
                output = token[2:]
                break
        if not output:
            output = next((token for token in tokens if token.endswith((".a", ".lib"))), None)
        if not output:
            return None
        path = Path(output)
        if not path.is_absolute():
            path = self.build / path
        path = path.resolve()
        try:
            path.relative_to(self.build.resolve())
        except ValueError:
            raise Fault("CMake link output escaped the build directory")
        return path

    def required_artifacts(self, relative, binaries):
        source = (self.tree / relative).resolve()
        dependent_objects = []
        for depfile in self.build.rglob("*.o.d"):
            if source in self.dep_inputs(depfile):
                obj = depfile.with_suffix("").resolve()
                if obj.suffix == ".o":
                    dependent_objects.append(obj)
        dependent_objects = sorted(set(dependent_objects))
        if not dependent_objects:
            raise Fault("no compiler object depends on mutant source " + relative)
        objects, archives, executables = set(), set(), set()
        for binary in binaries:
            link_files = [p for p in self.build.rglob("link.txt") if p.parent.name == binary + ".dir"]
            if not link_files:
                raise Fault("no CMake test executable path for " + binary)
            for link_file in link_files:
                output = self.link_output(link_file)
                if output is None:
                    raise Fault("no linked executable path for " + binary)
                executables.add(output)
                command_text = link_file.read_text(errors="replace")
                for obj in dependent_objects:
                    if self.label(obj) in command_text:
                        objects.add(obj)
                try:
                    tokens = shlex.split(command_text)
                except ValueError as error:
                    raise Fault("invalid CMake link command: " + error.__class__.__name__)
                for token in tokens:
                    if not token.endswith((".a", ".lib")):
                        continue
                    archive = Path(token)
                    if not archive.is_absolute():
                        archive = self.build / archive
                    archive = archive.resolve()
                    try:
                        archive.relative_to(self.build.resolve())
                    except ValueError:
                        continue
                    producer = next((p for p in self.build.rglob("link.txt")
                                     if self.link_output(p) == archive), None)
                    if producer is None:
                        continue
                    archive_command = producer.read_text(errors="replace")
                    affected = [obj for obj in dependent_objects if self.label(obj) in archive_command]
                    if affected:
                        archives.add(archive)
                        objects.update(affected)
        if not objects:
            raise Fault("no downstream object depends on mutant source for " + relative)
        if not archives:
            raise Fault("no downstream archive contains mutant object for " + relative)
        return {"objects": sorted(objects), "archives": sorted(archives),
                "executables": sorted(executables)}

    def missing_products(self, products):
        return [path for group in products.values() for path in group if not path.is_file()]

    def require_absent(self, products):
        present = [path for group in products.values() for path in group if path.exists()]
        if present:
            raise Fault("stale build products present before mutant compile: " +
                        ", ".join(self.label(path) for path in present[:8]))

    def product_record(self, products):
        return {kind: [self.label(path) for path in paths] for kind, paths in products.items()}

    def run_binaries(self, binaries, inventories, exact_cases=None):
        failing, timed, crashed, results, reports = [], False, False, {}, {}
        for binary in binaries:
            candidates = sorted(p for p in self.build.rglob(binary) if p.is_file())
            if not candidates:
                results[binary] = "missing_artifact"
                reports[binary] = []
                continue
            code, stdout, expired = self.spawn([str(candidates[0])], RUN_TIMEOUT)
            if expired:
                timed = True
                results[binary] = "timeout"
                reports[binary] = []
                continue
            cases = parse_case_report(stdout, inventories.get(binary, set()),
                                      None if exact_cases is None else exact_cases.get(binary))
            status = report_status(cases, code)
            results[binary] = status
            if cases is None:
                reports[binary] = []
            else:
                reports[binary] = cases
                failing.extend(case["name"] for case in cases if case["status"] == "failed")
            if status in ("invalid_report", "crashed"):
                crashed = True
        return failing, timed, crashed, results, reports

    def control(self, inventories):
        if self.compile(BINARIES) != "ok":
            raise Fault("unmutated control did not build")
        failing, timed, crashed, results, reports = self.run_binaries(BINARIES, inventories)
        if failing or timed or crashed or set(results.values()) != {"passed"}:
            raise Fault("unmutated control did not pass: %s" % json.dumps(results, sort_keys=True))
        return results, {binary: [case["name"] for case in reports[binary]] for binary in BINARIES}

    def prepare(self, names, inventories):
        """This worker's private tree: copy, configure and its own unmutated control, before it takes any mutant."""
        self.copy_tree(names)
        self.configure()
        self.control_results, self.control_cases = self.control(inventories)
        self.control_purged = self.purge()

    def mutant(self, row, inventories, control_cases):
        name, relative, search, replace, primary, binaries = row
        products = self.required_artifacts(relative, binaries)
        purged_before = self.purge()
        self.require_absent(products)
        path = self.tree / relative
        original = path.read_bytes()
        mutated = apply_replacement(name, relative, original.decode(), search, replace)
        began = time.monotonic()
        mutated_bytes = mutated.encode()
        try:
            path.write_bytes(mutated_bytes)
            source_after = sha256(path.read_bytes())
            if source_after != sha256(mutated_bytes) or source_after == sha256(original):
                raise Fault("mutated source digest mismatch for " + name)
            self.require_absent(products)
            built = self.compile(binaries)
            missing = self.missing_products(products)
            case_reports = {}
            if built != "ok":
                outcome, failing, timed, crashed, results = built, [], False, False, {}
            elif missing:
                outcome, failing, timed, crashed, results = "missing_artifact", [], False, False, {}
            else:
                failing, timed, crashed, results, case_reports = self.run_binaries(binaries, inventories, control_cases)
                outcome = ("missing_artifact" if "missing_artifact" in results.values() else
                           classify(primary, failing, timed, crashed))
            recreated = {kind: [self.label(p) for p in values if p.is_file()] for kind, values in products.items()}
        finally:
            path.write_bytes(original)
            restored = sha256(path.read_bytes())
            if restored != sha256(original):
                raise Fault("restore of %s not confirmed by digest" % relative)
            purged_after = self.purge()
        first_failure = failing[0] if failing else None
        return {"outcome": outcome, "failing": failing, "first_failure": first_failure, "binaries": results,
                "binaries_run": list(binaries), "case_reports": case_reports,
                "primary": primary, "primary_hit": bool(failing) and failing[0] == primary,
                "source": {"before": sha256(original), "mutated": source_after, "restored": restored},
                "artifacts": self.product_record(products), "recreated": recreated,
                "missing": [self.label(path) for path in missing],
                "freshness": {"purged_before_compile": purged_before,
                              "absent_before_compile": self.product_record(products),
                              "present_after_compile": recreated, "purged_after_run": purged_after},
                "seconds": time.monotonic() - began}


def campaign(build_dir, only):
    names = tree_files()
    rows = [r for r in MUTANTS if only is None or r[0] in only]
    if only is not None and len(rows) != len(only):
        raise Fault("unknown mutant in --only")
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
            return hit["line"], True
    inventories = known_case_inventories()
    missing_binaries = sorted(set(BINARIES) - set(inventories))
    if missing_binaries:
        raise Fault("case inventory missing for campaign binaries: " + ", ".join(missing_binaries))
    missing = sorted(row[0] for row in MUTANTS if not any(row[4] in inventories.get(binary, ()) for binary in row[5]))
    if missing:
        raise Fault("primary case outside its declared binary inventory: " + ", ".join(missing))
    guard_before = digest_of(names, GUARDED_ROOTS)
    workers = worker_count(len(rows))
    scratch = Path(tempfile.mkdtemp(prefix="gamecubicle-irq-mutants-"))
    try:
        runs = []
        for index in range(workers):
            private = scratch / ("worker%d" % index)
            private.mkdir()
            runs.append(Campaign(private, began, max(1, (os.cpu_count() or 1) // workers)))
        results = pooled(rows, runs, lambda run: run.prepare(names, inventories),
                         lambda run, row: run.mutant(row, inventories, run.control_cases))
        outcomes, details = assemble(rows, results)
        control, control_cases = runs[0].control_results, runs[0].control_cases
        control_purged = runs[0].control_purged
        total = time.monotonic() - began
    except BaseException:
        cache.unlink(missing_ok=True)  # a failed cold run leaves no cache entry
        raise
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    if digest_of(tree_files(), GUARDED_ROOTS) != guard_before:
        raise Fault("the working tree changed during the campaign")
    record = {"mode": "cold", "version": VERSION, "key": key, "control": control,
              "control_binaries": list(BINARIES), "control_cases": control_cases,
              "control_purged": control_purged, "inventory": [row[0] for row in rows],
              "ordered_results": [{"name": row[0], "primary": row[4], **details[row[0]]} for row in rows],
              "mutants": details, "total_seconds": total}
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
    return line, True


def timeout_scale_controls():
    if timeout_scale({}) != 1 or timeout_scale({"GC_TEST_TIMEOUT_SCALE": "4"}) != 4:
        raise Fault("timeout scale control failed")
    for bad in ("0", "-1", "100", " 1", "x", "1.0"):
        try:
            timeout_scale({"GC_TEST_TIMEOUT_SCALE": bad})
        except ValueError as error:
            if str(error) != "GC_TEST_TIMEOUT_SCALE must be 1-99":
                raise Fault("timeout scale control rejected for wrong reason: " + bad)
        else:
            raise Fault("timeout scale accepted a malformed value: " + bad)


def worker_count_controls():
    if (worker_count(20, {}, 18), worker_count(20, {}, 2), worker_count(3, {}, 18),
            worker_count(20, {"GC_MUTANT_JOBS": "1"}, 18), worker_count(20, {"GC_MUTANT_JOBS": "8"}, 2),
            worker_count(0, {}, 18)) != (4, 2, 3, 1, 8, 1):
        raise Fault("worker count control failed")
    for bad in ("0", "9", "04", " 2", "x", "1.0"):
        try:
            worker_count(20, {"GC_MUTANT_JOBS": bad}, 8)
        except Fault as error:
            if str(error) != "GC_MUTANT_JOBS must be 1-8":
                raise Fault("worker count control rejected for wrong reason: " + bad)
        else:
            raise Fault("worker count accepted a malformed value: " + bad)


def self_check():
    """No build: every bad shape must be refused by the rules the campaign applies."""
    timeout_scale_controls()
    worker_count_controls()
    cases = 0

    def refuse(label, condition):
        nonlocal cases
        assert condition, label + " was not refused"
        cases += 1
        print("refused: " + label)

    good = {row[0]: "detected:" + row[4] for row in MUTANTS}
    good["unmutated_control"] = "passed"
    line = "SI_MUTANTS_PASS " + json.dumps({"outcomes": good}, sort_keys=True)
    inventories = known_case_inventories()
    control_cases = {binary: sorted(inventories[binary]) for binary in BINARIES}
    details = {}
    for row in MUTANTS:
        name, primary, binaries_run = row[0], row[4], list(row[5])
        primary_binary = next(binary for binary in binaries_run if primary in control_cases[binary])
        reports = {
            binary: [{"name": case, "checks": 1, "status": "passed"} for case in control_cases[binary]]
            for binary in binaries_run
        }
        next(case for case in reports[primary_binary] if case["name"] == primary)["status"] = "failed"
        binary_results = {binary: ("failed" if binary == primary_binary else "passed") for binary in binaries_run}
        details[name] = {"outcome": good[name], "primary": primary, "primary_hit": True,
                         "first_failure": primary, "failing": [primary], "binaries_run": binaries_run,
                         "binaries": binary_results, "case_reports": reports}
    record = {"control_binaries": list(BINARIES), "control": {binary: "passed" for binary in BINARIES},
              "control_cases": control_cases, "inventory": [row[0] for row in MUTANTS], "mutants": details}
    record["ordered_results"] = [{"name": row[0], "primary": row[4], **details[row[0]]} for row in MUTANTS]
    assert valid_line(line) and record_agrees(line, record), "all-detected campaign must be cacheable"
    assert len(MUTANTS) == 15 and {r[0] for r in MUTANTS} | {"unmutated_control"} == set(REQUIRED)
    assert all(len(r) == 6 and r[5][0] == "irq_unit_api" for r in MUTANTS), "rows are name,file,search,replace,primary,bins"
    assert {row[0]: row[4] for row in MUTANTS}["si_line_to_pi"] == "int_pi_registers"
    green_report = {"ndebug": True,
                    "cases": [{"name": name, "checks": 1, "status": "passed"}
                              for name in control_cases["int_lines_api"]]}
    green_json = json.dumps(green_report, separators=(",", ":"))
    parsed_green = parse_case_report(green_json, inventories["int_lines_api"])
    assert parsed_green is not None and report_status(parsed_green, 0) == "passed"
    assert parse_case_report(green_json, inventories["int_lines_api"], control_cases["int_lines_api"]) is not None
    assert parse_case_report(green_json, inventories["int_lines_api"],
                             list(reversed(control_cases["int_lines_api"]))) is None
    assert parse_case_report("", inventories["int_lines_api"]) is None and report_status(None, 0) == "invalid_report"
    duplicate_json = green_json.replace('{"ndebug":true,', '{"ndebug":true,"ndebug":true,', 1)
    assert parse_case_report(duplicate_json, inventories["int_lines_api"]) is None
    failed_report = json.loads(green_json)
    failed_report["cases"][0]["status"] = "failed"
    parsed_failed = parse_case_report(json.dumps(failed_report), inventories["int_lines_api"])
    assert parsed_failed is not None and report_status(parsed_failed, 1) == "failed"
    assert report_status(parsed_failed, 0) == "invalid_report"
    assert report_status(parsed_green, -11) == "crashed"
    extra_payload = "SI_MUTANTS_PASS " + json.dumps({"outcomes": good, "mode": "warm"}, sort_keys=True)
    duplicate_payload = "SI_MUTANTS_PASS {\"outcomes\":{},\"outcomes\":{}}"
    assert not valid_line(extra_payload) and not valid_line(duplicate_payload)
    # planted results through the pool and the assembly the campaign uses
    states = (0, 1, 2, 3)

    def planted(survivor):
        def apply(_, row):
            return {"outcome": classify(row[4], [] if row[0] == survivor else [row[4]], False, False)}
        return apply

    def verdict(survivor):
        return assemble(MUTANTS, pooled(MUTANTS, states, lambda _: None, planted(survivor)))[0]

    clean = verdict(None)
    assert fully_detected(clean) and list(clean)[1:] == [row[0] for row in MUTANTS], "planted detections must pass"
    survived = verdict("ee_gate")
    refuse("pool survivor", survived["ee_gate"] == "survived" and not fully_detected(survived))

    def raise_on_mutant(_, row):
        if row[0] == "ee_gate":
            raise Fault("planted worker failure")
        return {"outcome": "detected:" + row[4]}

    def raise_on_control(state):
        if state == 1:
            raise Fault("planted control failure")

    for label, prepare, apply, message in (
            ("pool raising worker", lambda _: None, raise_on_mutant, "planted worker failure"),
            ("pool failing worker control", raise_on_control, planted(None), "planted control failure")):
        try:
            pooled(MUTANTS, states, prepare, apply)
        except Fault as error:
            refuse(label, str(error) == message)
        else:
            refuse(label, False)
    refuse("pool work after an interrupt", interrupted_pool() == (2, 2))
    # the verdict of one run
    refuse("survivor", classify("p", [], False, False) == "survived" and not fully_detected(dict(good, ee_gate="survived")))
    refuse("timeout", classify("p", [], True, False) == "timeout" and not fully_detected(dict(good, ee_gate="timeout")))
    refuse("crash", classify("p", [], False, True) == "crashed" and not fully_detected(dict(good, ee_gate="crashed")))
    refuse("wrong primary", classify("p", ["q", "p"], False, False) == "wrong_case:q"
           and not fully_detected(dict(good, ee_gate="wrong_case:q")))
    refuse("simultaneous crash", classify("p", ["p"], False, True) == "crashed"
           and not fully_detected(dict(good, ee_gate="crashed")))
    refuse("build error", not fully_detected(dict(good, ee_gate="build_error")))
    refuse("missing artifact", not fully_detected(dict(good, ee_gate="missing_artifact")))
    refuse("failing unmutated control", not fully_detected(dict(good, unmutated_control="failed")))
    refuse("extra name", not fully_detected(dict(good, extra_name="detected:x")))
    refuse("missing name", not fully_detected({k: v for k, v in good.items() if k != "ee_gate"}))
    assert classify("p", ["p", "q"], False, False) == "detected:p"
    # a record that disagrees with the line is refused
    clone = lambda value: json.loads(json.dumps(value))
    skewed = clone(record)
    skewed["mutants"]["ee_gate"]["outcome"] = "survived"
    refuse("cache record disagreement", not record_agrees(line, skewed))
    wrong_earlier = clone(record)
    wrong_earlier["mutants"]["si_line_to_pi"].update(
        outcome="wrong_case:earlier_case", primary_hit=False, first_failure="earlier_case",
        failing=["earlier_case", "int_si_line"])
    refuse("cache wrong earlier case", not record_agrees(line, wrong_earlier))
    crashed_together = clone(record)
    crashed_together["mutants"]["si_line_to_pi"]["binaries"]["irq_unit_api"] = "crashed"
    refuse("cache primary with crash", not record_agrees(line, crashed_together))
    failed_green = clone(record)
    failed_green["control"]["int_lines_api"] = "invalid_report"
    refuse("cache failing green control", not record_agrees(line, failed_green))
    arbitrary_binary = clone(record)
    arbitrary_binary["mutants"]["si_line_to_pi"]["binaries_run"] = ["unlisted_api"]
    arbitrary_binary["mutants"]["si_line_to_pi"]["binaries"] = {"unlisted_api": "failed"}
    arbitrary_binary["mutants"]["si_line_to_pi"]["case_reports"] = {"unlisted_api": []}
    refuse("cache undeclared executable", not record_agrees(line, arbitrary_binary))
    with tempfile.TemporaryDirectory(prefix="gamecubicle-irq-cache-selfcheck-") as temporary:
        cache = Path(temporary) / "cache.json"
        cache.write_text(json.dumps({"version": VERSION, "key": "self-check", "line": line, "record": record}))
        assert read_cache(cache, "self-check") is not None, "an exact green cache record should be reusable"
        cache.write_text(json.dumps({"version": VERSION, "key": "self-check", "line": extra_payload,
                                     "record": record}))
        refuse("cache extra pass field", read_cache(cache, "self-check") is None)
        malformed_outer = json.dumps({"version": VERSION, "key": "self-check", "line": line, "record": record},
                                     separators=(",", ":"))
        cache.write_text(malformed_outer.replace('"version":"%s",' % VERSION,
                                                  '"version":"%s","version":"%s",' % (VERSION, VERSION), 1))
        refuse("cache duplicate outer field", read_cache(cache, "self-check") is None)
        for label, bad_record in (("wrong earlier case", wrong_earlier), ("simultaneous crash", crashed_together),
                                  ("failing green control", failed_green), ("undeclared executable", arbitrary_binary)):
            cache.write_text(json.dumps({"version": VERSION, "key": "self-check", "line": line,
                                         "record": bad_record}))
            refuse("cached " + label, read_cache(cache, "self-check") is None)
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
    if list(argv) == ["--preflight"]:
        print("IRQ_MUTANTS_PREFLIGHT_PASS mutants=%d" % validate_mutation_table())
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
