#!/usr/bin/env python3
"""Isolated AI/audio production mutation campaign.

The caller supplies an already-configured normal or ASan/UBSan build directory.
This runner reads its compiler and CMake configuration, copies the source tree to
one named scratch tree, prepares the admitted guest offline, builds the three
registered test binaries once as green controls, then applies each exact source
mutation to the scratch copy and rebuilds only the affected executable. Mutated
reports must preserve the green case prefix and stop at the required first
semantic failure. Scratch products are removed on every exit.

Mutants run on a pool of min(4, CPUs) workers (GC_MUTANT_JOBS=1-8 overrides),
each with its own scratch tree and green controls; results are written in table order.

Complete success prints one line: AI_MUTANTS_PASS {"outcomes": ..., "runs": ...}.
--only prints AI_MUTANTS_PARTIAL and can never satisfy the gate. Timings and the
observed run details are kept in <build-dir>/ai-mutants-record.json, separately
from the frozen stdout contract. No guest producer or external package is used.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BINARIES = ("ai_device_api", "audio_api", "audio_guest_api")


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
BUILD_TIMEOUT = 120 * SCALE
RUN_TIMEOUT = 45 * SCALE
GLOBAL_BUDGET = min(840 * SCALE, CAMPAIGN_BUDGET_CAP)
MAX_WORKERS = 4
SOURCE_ROOTS = ("src/", "include/", "tests/", "tools/", "consumer/", "CMakeLists.txt", "fixtures/si-stages.txt")

# (name, source, exact-once search, replacement, required primary, executable)
MUTANTS = (
    ("aisfr_wrong_clock", "src/ai.h",
     "return (a->control & 2u) ? GC_AI_PERIOD_FAST : GC_AI_PERIOD_SLOW;",
     "return (a->control & 2u) ? GC_AI_PERIOD_SLOW : GC_AI_PERIOD_FAST;",
     "ai_rate_matrix", "ai_device_api"),
    ("aidfr_wrong_clock", "src/ai.h",
     "return (a->control & 64u) ? GC_AI_PERIOD_SLOW : GC_AI_PERIOD_FAST;",
     "return (a->control & 64u) ? GC_AI_PERIOD_FAST : GC_AI_PERIOD_SLOW;",
     "ai_rate_matrix", "ai_device_api"),
    ("rate_polarity", "src/ai.h", "a->control=value&0x57u;", "a->control=value&0x55u;",
     "ai_rate_matrix", "ai_device_api"),
    ("compare_off_by_one", "src/ai.h",
     "steps >= (distance ? distance : (UINT64_C(1)<<32))",
     "steps > (distance ? distance : (UINT64_C(1)<<32))",
     "ai_compare_edges", "ai_device_api"),
    ("pi_source_mixup", "src/machine.c",
     "(m->ai.pending&&(m->ai.control&4u))?GC_PI_CAUSE_AI",
     "(m->ai.pending&&(m->ai.control&4u))?GC_AID_CAUSE",
     "ai_pi_sources", "ai_device_api"),
    ("pi_mask_ignored", "src/machine.c",
     "if (!external && m->intr.pi_mask) external = (pi_device_bits(m) & m->intr.pi_mask) != 0;",
     "if (!external) external = pi_device_bits(m) != 0;",
     "ai_pi_masks", "ai_device_api"),
    ("startup_latch", "src/ai.h",
     "        } else if(!was_enabled) {\n            a->dma_current=a->dma_start; a->dma_remaining=a->dma_length;",
     "        } else if(!was_enabled) {\n            a->dma_current=(uint64_t)a->dma_start+sizeof(a->pcm); a->dma_remaining=a->dma_length;",
     "ai_dma_startup", "ai_device_api"),
    ("reload_latch", "src/ai.h",
     "a->dma_status=1; a->dma_current=a->dma_start; a->dma_remaining=a->dma_length;",
     "a->dma_status=1; a->dma_current=(uint64_t)a->dma_start+32u; a->dma_remaining=a->dma_length;",
     "ai_dma_reload", "ai_device_api"),
    ("same_tick_order", "src/machine.c",
     "            ai_settle(&m->ai,m->ticks);\n#ifdef GC_TEST_ALLOCATIONS\n            if(m->ai.compare_events!=prior_compare_events&&m->ai_scheduler_order_len<sizeof(m->ai_scheduler_order))",
     "            if (!m->ai.dma_due_valid || m->ai.dma_due != m->ticks)\n                ai_settle(&m->ai,m->ticks);\n#ifdef GC_TEST_ALLOCATIONS\n            if(m->ai.compare_events!=prior_compare_events&&m->ai_scheduler_order_len<sizeof(m->ai_scheduler_order))",
     "ai_same_tick_order", "ai_device_api"),
    ("deadline_store", "src/machine.c",
     "static int ai_region_w32(gc_machine *m,uint32_t off,uint32_t value) { return ai_write32(&m->ai,off,value,m->ticks); }",
     "static int ai_region_w32(gc_machine *m,uint32_t off,uint32_t value) { return ai_write32(&m->ai,off,off==12u?value+1u:value,m->ticks); }",
     "ai_deadline_store", "ai_device_api"),
    ("partition_dependence", "src/machine.c",
     "if(m->ai.dma_due_valid&&m->ai.dma_due<=m->ticks) {",
     "if(m->ai.dma_due_valid&&m->ai.dma_due<=m->ticks && progress.retired!=budget) {",
     "ai_split_invariance", "ai_device_api"),
    ("stale_ram_capture", "src/machine.c",
     "ai_dma_event(&m->ai,m->ram,m->ram_size)",
     "ai_dma_event(&m->ai,m->ram+32u,m->ram_size-32u)",
     "ai_ram_capture", "ai_device_api"),
    ("late_ram_capture", "src/machine.c",
     "if(m->ai.dma_due_valid&&m->ai.dma_due<deadline)deadline=m->ai.dma_due;",
     "if(m->ai.dma_due_valid&&m->ai.dma_due<deadline) {\n                    const uint64_t late=m->ai.dma_due<=UINT64_MAX-GC_TICKS_PER_RETIRED ?\n                        m->ai.dma_due+GC_TICKS_PER_RETIRED : UINT64_MAX;\n                    if(late<deadline)deadline=late;\n                }",
     "ai_ram_capture", "ai_device_api"),
    ("dma_bounds", "src/ai.h",
     "sizeof(a->pcm)<=ram_size-off",
     "sizeof(a->pcm)<ram_size-off",
     "ai_dma_bounds", "ai_device_api"),
    ("generation_reuse", "src/machine.c", "++m->audio->generation;",
     "if(m->audio->generation<2u) ++m->audio->generation;",
     "audio_generation", "audio_api"),
    ("partial_refusal", "src/machine.c",
     "if ((capacity_frames && !samples) || cursor.generation!=ring->generation || cursor.serial>ring->end_serial)",
     "if (capacity_frames && !samples) *info=(gc_audio_read_info){.struct_size=sizeof(*info)};\n    if ((capacity_frames && !samples) || cursor.generation!=ring->generation || cursor.serial>ring->end_serial)",
     "audio_atomic_refusal", "audio_api"),
    ("byte_swap", "src/audio_ring.h",
     "const int32_t word = (int32_t)bytes[0] * 256 + bytes[1];",
     "const int32_t word = (int32_t)bytes[1] * 256 + bytes[0];",
     "audio_guest_pcm", "audio_guest_api"),
    ("channel_swap", "src/audio_ring.h",
     "audio_sample(pcm + 4u * j), audio_sample(pcm + 4u * j + 2u)",
     "audio_sample(pcm + 4u * j + 2u), audio_sample(pcm + 4u * j)",
     "audio_guest_channels", "audio_guest_api"),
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


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def bad_constant(value):
        raise ValueError("non-standard JSON constant " + value)

    return json.loads(text, object_pairs_hook=unique, parse_constant=bad_constant)


def tree_files():
    result = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return sorted(name for name in set(result.stdout.decode().split("\0")) if name and (ROOT / name).is_file())


def digest_files(names):
    h = hashlib.sha256()
    for name in names:
        if name.startswith(SOURCE_ROOTS) or name in SOURCE_ROOTS:
            data = (ROOT / name).read_bytes()
            h.update(b"\0" + name.encode() + b"\0" + sha(data).encode())
    return h.hexdigest()


def replacement(text, mutant):
    name, relative, needle, substitute, _, _ = mutant
    count = text.count(needle)
    if count != 1 or needle == substitute:
        raise Fault("%s source needle matches %d times or has no effect" % (name, count))
    return text.replace(needle, substitute, 1)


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


def validate_mutation_table(root=ROOT):
    timeout_scale_controls()
    for mutant in MUTANTS:
        relative = mutant[1]
        replacement((Path(root) / relative).read_text(encoding="utf-8"), mutant)
    return len(MUTANTS)


def cache_values(path):
    try:
        rows = path.read_text(errors="strict").splitlines()
    except OSError as error:
        raise Fault("cannot read caller CMake cache: " + str(error))
    values = {}
    for row in rows:
        if not row or row.startswith("//") or row.startswith("#") or ":" not in row or "=" not in row:
            continue
        key_type, value = row.split("=", 1)
        key = key_type.split(":", 1)[0]
        values[key] = value
    return values


def configure_args(config):
    compiler = config.get("CMAKE_C_COMPILER")
    build_type = config.get("CMAKE_BUILD_TYPE", "Release")
    if not compiler or not Path(compiler).is_file():
        raise Fault("caller build has no readable configured C compiler")
    args = ["cmake", "-S", ".", "-B", "build", "-DBUILD_TESTING=ON",
            "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON", "-DCMAKE_C_COMPILER=" + compiler,
            "-DCMAKE_BUILD_TYPE=" + build_type,
            "-DGAMECUBICLE_SANITIZERS=" + config.get("GAMECUBICLE_SANITIZERS", "OFF")]
    generator = config.get("CMAKE_GENERATOR")
    if generator:
        args.extend(["-G", generator])
    mapping = ("CMAKE_C_FLAGS", "CMAKE_C_FLAGS_DEBUG", "CMAKE_C_FLAGS_RELEASE",
               "CMAKE_C_FLAGS_RELWITHDEBINFO", "CMAKE_C_FLAGS_MINSIZEREL",
               "CMAKE_C_COMPILER_ARG1", "CMAKE_C_COMPILER_LAUNCHER", "CMAKE_TOOLCHAIN_FILE",
               "CMAKE_SYSROOT", "CMAKE_C_COMPILER_TARGET", "CMAKE_OSX_ARCHITECTURES",
               "CMAKE_OSX_DEPLOYMENT_TARGET", "CMAKE_OSX_SYSROOT", "CMAKE_MAKE_PROGRAM")
    for key in mapping:
        if config.get(key):
            args.append("-D" + key + "=" + config[key])
    return args


def require_detection(mutant, result, cases):
    """The failures of a mutated run that stopped first at the required primary case; anything else is a Fault."""
    name, _, _, _, primary, binary = mutant
    failures = [case["name"] for case in cases if case["status"] == "failed"]
    if (result["returncode"] != 1 or not failures or failures[0] != primary or
            cases[-1]["status"] != "failed" or any(case["status"] != "passed" for case in cases[:-1]) or
            not Campaign.valid_failure_stderr(result["stderr"], binary, primary)):
        raise Fault("%s did not fail first at %s (return=%s failures=%s stderr=%r)" %
                    (name, primary, result["returncode"], failures, result["stderr"][:200]))
    return failures


def pool_controls():
    """Planted process results through the pool and the detection rule the campaign uses: a survivor on one worker
    fails the whole campaign, and a raising worker or a failing worker control propagates. An interrupt of the caller
    ends the pool."""
    states = (0, 1, 2, 3)

    def planted(survivor):
        def apply(_, mutant):
            name, primary, hit = mutant[0], mutant[4], mutant[0] != survivor
            require_detection(mutant, {"returncode": 1 if hit else 0, "stderr": primary + ": planted" if hit else ""},
                              [{"name": primary, "checks": 1, "status": "failed" if hit else "passed"}])
            return name
        return apply

    if pooled(MUTANTS, states, lambda _: None, planted(None)) != [row[0] for row in MUTANTS]:
        raise Fault("pool control lost the mutant order")

    def raise_on_mutant(_, mutant):
        if mutant[0] == "byte_swap":
            raise Fault("planted worker failure")

    def raise_on_control(state):
        if state == 1:
            raise Fault("planted control failure")

    for prepare, apply, message in ((lambda _: None, planted("byte_swap"), "byte_swap did not fail first at "),
                                    (lambda _: None, raise_on_mutant, "planted worker failure"),
                                    (raise_on_control, planted(None), "planted control failure")):
        try:
            pooled(MUTANTS, states, prepare, apply)
        except Fault as error:
            if not str(error).startswith(message):
                raise Fault("pool control rejected for wrong reason: " + str(error))
        else:
            raise Fault("pool control accepted: " + message)
    seen = interrupted_pool()
    if seen != (2, 2):
        raise Fault("interrupted pool control failed: rows begun and ended %r" % (seen,))


class Campaign:
    def __init__(self, scratch, config, started, jobs=1):
        self.jobs = jobs
        self.scratch = scratch.resolve()
        self.tree = self.scratch / "tree"
        self.build = self.tree / "build"
        self.started = started
        self.config = config
        self.env = dict(os.environ)
        self.env.update(HOME=str(self.scratch / "home"), TMPDIR=str(self.scratch / "tmp"))
        # This is a semantic-detection run. A deliberate mutation can leak on its failing path, and
        # LeakSanitizer's exit report would replace the case report; the unmutated CTest lane still checks
        # leaks with the full sanitizer configuration.
        options = self.env.get("ASAN_OPTIONS", "")
        if "detect_leaks=" not in options:
            self.env["ASAN_OPTIONS"] = (options + ":detect_leaks=0").lstrip(":")
        (self.scratch / "home").mkdir(parents=True)
        (self.scratch / "tmp").mkdir(parents=True)
        self.timing = {"configured_sanitizers": config.get("GAMECUBICLE_SANITIZERS", "OFF"),
                       "configured_build_type": config.get("CMAKE_BUILD_TYPE", "Release"),
                       "configured_compiler": config.get("CMAKE_C_COMPILER"),
                       "mutants": []}

    def budget(self):
        if time.monotonic() - self.started > GLOBAL_BUDGET:
            raise Fault("campaign exceeded the %d second global budget" % GLOBAL_BUDGET)

    def spawn(self, args, timeout):
        self.budget()
        process = subprocess.Popen(args, cwd=self.tree, env=self.env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                   errors="replace", start_new_session=True)
        try:
            stdout, stderr = process.communicate(timeout=timeout)
            return process.returncode, stdout, stderr, False
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            return None, "", "", True

    def copy_tree(self, names):
        for name in names:
            source, target = ROOT / name, self.tree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

    def command(self, args, timeout, label):
        began = time.monotonic()
        code, stdout, stderr, timed = self.spawn(args, timeout)
        elapsed = time.monotonic() - began
        if timed:
            raise Fault(label + " timed out")
        if code != 0 or stderr:
            raise Fault("%s failed (%s): %s" % (label, code, (stderr or stdout).strip()[:240]))
        return stdout, elapsed

    def configure(self):
        _, self.timing["offline_prepare_s"] = self.command(
            [sys.executable, "-I", "tools/build_ai.py", "--build-dir", "build", "--prepare"],
            BUILD_TIMEOUT, "offline guest preparation")
        _, self.timing["configure_s"] = self.command(configure_args(self.config), BUILD_TIMEOUT, "scratch configure")
        _, self.timing["offline_check_s"] = self.command(
            [sys.executable, "-I", "tools/build_ai.py", "--build-dir", "build", "--check"],
            BUILD_TIMEOUT, "offline guest verification")
        self.verify_compile_configuration()

    def verify_compile_configuration(self):
        path = self.build / "compile_commands.json"
        try:
            commands = json.loads(path.read_text())
        except (OSError, ValueError) as error:
            raise Fault("configured compile command evidence missing: " + str(error))
        sanitized = self.config.get("GAMECUBICLE_SANITIZERS", "OFF").upper() in ("ON", "TRUE", "1")
        for suffix in ("src/machine.c", "tests/ai_device_api.c", "tests/audio_api.c", "tests/audio_guest_api.c"):
            matches = [row for row in commands if str(row.get("file", "")).replace("\\", "/").endswith(suffix)]
            if not matches:
                raise Fault("configured compile commands omit " + suffix)
            command = matches[0].get("command")
            if command is None:
                command = " ".join(matches[0].get("arguments", []))
            if sanitized and ("-fsanitize=address,undefined" not in command or
                              "-fno-sanitize-recover=all" not in command):
                raise Fault("sanitizer option did not reach " + suffix)
            if not sanitized and "-fsanitize=address,undefined" in command:
                raise Fault("caller normal lane unexpectedly has sanitizer flags in " + suffix)
        self.timing["instrumentation_verified"] = sanitized

    def compile(self, targets):
        _, elapsed = self.command(["cmake", "--build", "build", "--parallel", str(self.jobs), "--target", *targets],
                                 BUILD_TIMEOUT, "compile " + ",".join(targets))
        return elapsed

    def purge_products(self):
        for path in self.build.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix in (".o", ".obj", ".a", ".lib") or path.name in BINARIES:
                path.unlink()
        leftovers = [str(path.relative_to(self.build)) for path in self.build.rglob("*") if path.is_file() and
                     (path.suffix in (".o", ".obj", ".a", ".lib") or path.name in BINARIES)]
        if leftovers:
            raise Fault("stale objects, archives or test executables remain: " + ", ".join(leftovers[:8]))

    def executable(self, binary):
        paths = [path for path in self.build.rglob(binary) if path.is_file() and os.access(path, os.X_OK)]
        if len(paths) != 1:
            raise Fault("expected one fresh executable for " + binary)
        return paths[0]

    def run(self, binary, timeout=RUN_TIMEOUT):
        path = self.executable(binary)
        began = time.monotonic()
        code, stdout, stderr, timed = self.spawn([str(path)], timeout)
        return {"binary": binary, "path": str(path.relative_to(self.build)), "returncode": code,
                "stdout": stdout, "stderr": stderr, "timed_out": timed,
                "seconds": time.monotonic() - began}

    def inventories(self):
        sys.path.insert(0, str(self.tree / "tools"))
        try:
            import check
            landed = check.marker_ids(self.tree)
            merged = check.si_requirements(self.tree, landed)
        finally:
            sys.path.pop(0)
            sys.modules.pop("check", None)
        inventories = dict(merged["inventories"])
        if (tuple(check.AI_BINARIES) != BINARIES or set(check.AI_PRIMARY) != {row[0] for row in MUTANTS} or
                len(MUTANTS) != 18):
            raise Fault("campaign table differs from the frozen 25m mapping")
        for name, _, _, _, primary, binary in MUTANTS:
            if check.AI_PRIMARY[name] != primary or check.AI_PRIMARY_BINARY.get(primary) != binary:
                raise Fault("campaign mapping disagrees with the frozen first-case map for " + name)
            if binary not in inventories or primary not in inventories[binary]:
                raise Fault("required primary is absent from the landed inventory for " + name)
        return inventories

    def parse_report(self, stdout, binary, prefix=None, run=None):
        try:
            report = strict_json(stdout)
        except (ValueError, TypeError) as error:
            detail = ""
            if run is not None:
                stderr = " | ".join(line.strip() for line in run["stderr"].splitlines() if line.strip())[:400]
                detail = " (exit %r%s%s)" % (run["returncode"], ", timed out" if run["timed_out"] else "",
                                             ": " + stderr if stderr else "")
            raise Fault("%s emitted malformed case JSON%s: %s" % (binary, detail, error))
        if (type(report) is not dict or set(report) != {"ndebug", "cases"} or report["ndebug"] is not True or
                type(report["cases"]) is not list or not report["cases"]):
            raise Fault(binary + " did not emit a complete optimized case report")
        cases = report["cases"]
        names = []
        for case in cases:
            if (type(case) is not dict or set(case) != {"name", "checks", "status"} or
                    type(case.get("name")) is not str or not case["name"] or
                    type(case.get("checks")) is not int or case["checks"] < 1 or
                    case.get("status") not in ("passed", "failed")):
                raise Fault(binary + " reported malformed case data")
            names.append(case["name"])
        if len(names) != len(set(names)) or (prefix is not None and names != prefix[:len(names)]):
            raise Fault(binary + " omitted or reordered cases")
        return cases

    def green_controls(self, inventories):
        began = time.monotonic()
        self.compile(BINARIES)
        self.timing["control_build_s"] = time.monotonic() - began
        controls, prefix = [], {}
        times = {}
        for binary in BINARIES:
            result = self.run(binary)
            if result["timed_out"] or result["returncode"] != 0 or result["stderr"]:
                detail = " | ".join(line.strip() for line in result["stderr"].splitlines()
                                    if line.strip())[:400] or "no output"
                raise Fault("unmutated control failed: %s (exit %r%s): %s" % (
                    binary, result["returncode"], ", timed out" if result["timed_out"] else "", detail))
            cases = self.parse_report(result["stdout"], binary, run=result)
            names = [case["name"] for case in cases]
            if (set(names) != set(inventories[binary]) or len(names) != len(inventories[binary]) or
                    any(case["status"] != "passed" for case in cases)):
                raise Fault("unmutated control has an incomplete inventory or failed case: " + binary)
            controls.append({"name": "unmutated_control", "binary": binary, "returncode": 0, "failures": []})
            prefix[binary] = names
            times[binary] = result["seconds"]
        self.timing["control_run_s"] = times
        self.timing["control_total_s"] = time.monotonic() - began
        self.purge_products()
        return controls, prefix

    def invalidate(self):
        self.purge_products()

    @staticmethod
    def valid_failure_stderr(stderr, binary, primary):
        lines = stderr.splitlines()
        if not lines:
            return False
        for line in lines:
            match = re.fullmatch(
                r"(?:(?:.*[/\\])?tests/(?:ai_device_api|audio_api|audio_guest_api)\.c:[0-9]+\s)?"
                r"([a-z][a-z0-9_]*)(?::| )\s?.+", line)
            if match is None or match[1] != primary:
                return False
        return True

    def mutate(self, mutant, controls, prefix, inventories):
        name, relative, needle, substitute, primary, binary = mutant
        source = self.tree / relative
        original = source.read_bytes()
        try:
            mutated_text = replacement(original.decode("utf-8"), mutant)
        except UnicodeError as error:
            raise Fault(name + " source is not UTF-8: " + str(error))
        mutated = mutated_text.encode("utf-8")
        if mutated == original:
            raise Fault(name + " did not change production source")
        source.write_bytes(mutated)
        began = time.monotonic()
        try:
            self.invalidate()
            try:
                build_s = self.compile((binary,))
            except Fault as error:
                raise Fault("%s: %s" % (name, error))
            fresh = self.executable(binary)
            if fresh.stat().st_mtime_ns < source.stat().st_mtime_ns:
                raise Fault(name + " executable predates the applied source")
            result = self.run(binary)
            if result["timed_out"]:
                raise Fault(name + " timed out (not a semantic detection)")
            try:
                cases = self.parse_report(result["stdout"], binary, prefix[binary], run=result)
            except Fault as error:
                raise Fault("%s: %s" % (name, error))
            failures = require_detection(mutant, result, cases)
            item = {"name": name, "binary": binary, "returncode": 1, "failures": failures}
            self.timing["mutants"].append({"name": name, "binary": binary, "expected_first": primary,
                                           "observed_first": failures[0], "build_s": build_s,
                                           "run_s": result["seconds"], "cases_run": len(cases),
                                           "executable": str(fresh.relative_to(self.build))})
            return item
        finally:
            source.write_bytes(original)
            if source.read_bytes() != original:
                raise Fault("failed to restore source bytes for " + name)
            self.invalidate()


def execute(campaigns, rows, inventories):
    """Each worker configures its tree, runs its own green controls and then takes mutants from the shared table.
    Outcomes and runs follow the table order; the control entries are the first worker's."""
    def prepare(campaign):
        campaign.configure()
        campaign.controls, campaign.prefix = campaign.green_controls(inventories)

    items = pooled(rows, campaigns, prepare,
                   lambda campaign, row: campaign.mutate(row, campaign.controls, campaign.prefix, inventories))
    first = campaigns[0]
    outcomes = {"unmutated_control": "passed"}
    outcomes.update((row[0], "detected:" + row[4]) for row in rows)
    first.timing["status"] = "complete" if len(rows) == len(MUTANTS) else "partial"
    first.timing["total_s"] = time.monotonic() - first.started
    return outcomes, list(first.controls) + items


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path)
    parser.add_argument("--campaign", action="store_true")
    parser.add_argument("--preflight", action="store_true",
                         help="check every registered mutation needle without configuring or building")
    parser.add_argument("--only", nargs="+", metavar="MUTANT")
    args = parser.parse_args()
    if args.preflight:
        if args.build_dir is not None or args.campaign or args.only is not None:
            parser.error("--preflight cannot be combined with campaign arguments")
        count = validate_mutation_table()
        worker_count_controls()
        pool_controls()
        print("AI_MUTANTS_PREFLIGHT_PASS mutants=%d" % count)
        return
    if args.build_dir is None or not args.campaign:
        parser.error("--build-dir and --campaign are required")
    build_dir = args.build_dir.resolve()
    if not build_dir.is_dir() or not (build_dir / "CMakeCache.txt").is_file():
        raise Fault("--build-dir must name the configured caller lane")
    config = cache_values(build_dir / "CMakeCache.txt")
    rows = [row for row in MUTANTS if args.only is None or row[0] in args.only]
    if args.only is not None and (len(rows) != len(args.only) or len(set(args.only)) != len(args.only)):
        raise Fault("unknown or duplicate mutant in --only")
    validate_mutation_table()
    names = tree_files()
    root_before = digest_files(names)
    began = time.monotonic()
    scratch = Path(tempfile.mkdtemp(prefix="gamecubicle-25m-mutants-", dir=build_dir))
    campaigns = []
    try:
        workers = worker_count(len(rows))
        jobs = max(1, (os.cpu_count() or 1) // workers)
        campaigns = [Campaign(scratch / ("worker%d" % index), config, began, jobs) for index in range(workers)]
        for campaign in campaigns:
            campaign.copy_tree(names)
        inventories = campaigns[0].inventories()  # imports the gate, so once and before the workers start
        outcomes, runs = execute(campaigns, rows, inventories)
        report = {"outcomes": outcomes, "runs": runs}
        label = "AI_MUTANTS_PASS" if args.only is None else "AI_MUTANTS_PARTIAL"
        output = label + " " + json.dumps(report, sort_keys=True, separators=(",", ":"))
        campaigns[0].timing["output_schema"] = label
    finally:
        if campaigns:
            timing = campaigns[0].timing
            entries = {entry["name"]: entry for campaign in campaigns for entry in campaign.timing["mutants"]}
            timing["mutants"] = [entries[row[0]] for row in rows if row[0] in entries]
            timing["total_s"] = time.monotonic() - began
            try:
                record = build_dir / "ai-mutants-record.json"
                temp = record.with_name(record.name + ".tmp" + str(os.getpid()))
                temp.write_text(json.dumps(timing, sort_keys=True, indent=1) + "\n")
                os.replace(temp, record)
            except OSError:
                pass
        shutil.rmtree(scratch, ignore_errors=True)
    if digest_files(tree_files()) != root_before:
        raise Fault("the working tree changed during the isolated campaign")
    print(output)


if __name__ == "__main__":
    try:
        main()
    except (Fault, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        sys.exit("AI_MUTANTS_FAIL: " + str(error))
