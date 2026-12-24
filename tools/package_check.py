#!/usr/bin/env python3
"""Prove the normal installed C package from independent copied consumer sources."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

# Invalidate any prior pass receipt before imports that may fail, including a
# missing/stale validator module. This keeps startup failures fail-closed.
def clear_package_outputs(build):
    for name in ("package-proof.json", "installed-surface.pgm", "installed-audio.s16be"):
        (build / name).unlink(missing_ok=True)


def clear_prior_package_proof():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--build-dir", type=Path,
                        default=Path(__file__).resolve().parents[1] / "build")
    args, _unknown = parser.parse_known_args(sys.argv[1:])
    clear_package_outputs(args.build_dir.resolve())


clear_prior_package_proof()

import check
import game_package_proof

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = check.PACKAGE_REQUIRED
SYNTHETIC_LINE = "CONSUMER_PASS profile=synthetic-integer-1 retired=28 mailbox=15,15"
DOL_LINE = "CONSUMER_PASS format=DOL profile=homebrew-flat-mem1-1 retired=64 mailbox=21,21"
ELF_LINE = "CONSUMER_PASS format=ELF profile=homebrew-flat-mem1-1 retired=64 mailbox=21,21"
COMPILED_LINE = "CONSUMER_PASS format=COMPILED profile=homebrew-flat-mem1-1 retired=25 mailbox=29"
SURFACE_LINE = "CONSUMER_PASS route=SURFACE profile=homebrew-flat-mem1-1 retired=1629 pgm=64x48"
VI_LINE = re.compile(r"CONSUMER_PASS route=VI profile=homebrew-vi-1 fields=8 frames=4 bytes=2457600 fnv1a64=([0-9a-f]{16})\n")
VI_SIZE = 2128
VI_RAW_FAILURE = "CONSUMER_VI_RESULT_FAIL reason=raw serial=1 offset=0 observed=17 expected=16"
# The --pad route (phase 18). Every PAD_STAGE_RUNS entry runs in the initial AND the relocated installed build; the
# PAD_INITIAL_ONLY controls exercise the consumer's own argument parser and reader and the verifier's caller-fixture
# check before the installed archive is used, so they cannot differ between the two builds (CONTEXT Amendment).
PAD_LINE = re.compile(r"CONSUMER_PASS route=PAD profile=homebrew-si-1 partition=([a-z]+) fields=([0-9]+) bytes=([0-9]+) "
                      r"fnv1a64=([0-9a-f]{16}) rumble_fnv1a64=([0-9a-f]{16}) sets=([0-9]+) guest_time_reads=([0-9]+) "
                      r"reset=([0-9]+) refusals=([0-9]+) tstart=([0-9]+)\n")
PAD_SIZE = 2556
PAD_STAGE_RUNS = ("nominal", "fine", "mixed", "wrong", "palette")
PAD_INITIAL_ONLY = ("argument", "open", "size", "load", "reader_bounds", "fixture_identity")
PAD_REFUSALS = 11
PAD_CONTROL_FIELDS = ("fields", "bytes", "sets", "guest_time_reads", "reset", "refusals", "tstart")
PAD_WRONG_FAILURE = "CONSUMER_PAD_RESULT_FAIL reason=rumble field=15 port=2 offset=0 observed=0 expected=2"
PAD_RAW_FAILURE = "CONSUMER_PAD_RESULT_FAIL reason=raw field=3 port=0 offset=3 observed=161 expected=160"

# The --irq route (phase 21). Every IRQ_STAGE_RUNS entry runs in the initial AND the relocated installed build; the
# IRQ_INITIAL_ONLY controls exercise the consumer's own argument parser and reader and the verifier's caller-fixture check.
IRQ_SIZE = 3728
IRQ_STAGE_RUNS = ("nominal", "fine", "mixed", "wrong", "palette", "starved")
IRQ_INITIAL_ONLY = ("argument", "open", "size", "load", "reader_bounds", "fixture_identity")
IRQ_WRONG_FAILURE = "CONSUMER_IRQ_RESULT_FAIL reason=rumble field=15 port=2 offset=0 observed=0 expected=2"
IRQ_RAW_FAILURE = "CONSUMER_IRQ_RESULT_FAIL reason=raw field=3 port=0 offset=3 observed=161 expected=160"
IRQ_STARVED_FAILURE = "CONSUMER_IRQ_FAIL reason=starved margin=8 fields=19"


def pad_parse_line(line):
    """Parse the installed PAD pass line into named fields for independent output checks."""
    match = PAD_LINE.fullmatch(line)
    if match is None:
        raise ValueError("pad consumer semantic output missing or changed")
    partition, fields, size, fnv, rumble, sets, reads, reset, refusals, tstart = match.groups()
    return {"partition": partition, "fields": int(fields), "bytes": int(size), "fnv1a64": fnv,
            "rumble_fnv1a64": rumble, "sets": int(sets), "guest_time_reads": int(reads),
            "reset": int(reset), "refusals": int(refusals), "tstart": int(tstart)}


def pad_expected_counts():
    """Derive replay counters from the independent SI tape and the one reset-time read."""
    import json
    tape_path = ROOT / "fixtures/si/oracle.json"
    try:
        tape = json.loads(tape_path.read_text(encoding="utf-8"))["tape"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ValueError("pad tape schedule unavailable: " + error.__class__.__name__)
    if type(tape) is not list or not tape:
        raise ValueError("pad tape schedule malformed")
    # The consumer reads guest time once immediately after reset, in addition to one read before each tape set.
    return {"sets": len(tape), "guest_time_reads": len(tape) + 1,
            "reset": 1, "refusals": PAD_REFUSALS, "tstart": 1}


def pad_counter_controls(line, expected=None, counts=None):
    """Require independent pad metadata/counters and reject one changed output field at a time by name."""
    fields = pad_parse_line(line)
    expected = check.si_pad_output_expected() if expected is None else expected
    oracle = dict(expected)
    oracle.update(pad_expected_counts() if counts is None else counts)

    def compare(candidate):
        for name, want in oracle.items():
            if candidate[name] != want:
                raise ValueError("pad output %s differs: observed %r expected %r" % (name, candidate[name], want))

    compare(fields)
    controls = 0
    for name in PAD_CONTROL_FIELDS:
        changed = dict(fields)
        changed[name] += 1
        try:
            compare(changed)
        except ValueError as error:
            if name not in str(error):
                raise ValueError("pad counter control rejected without naming " + name)
            controls += 1
            continue
        raise ValueError("pad counter control accepted a changed " + name)
    return controls


def irq_parse_line(line):
    """Parse the pass line of the consumer's --irq route into ordered fields (pure, standard library only)."""
    import re
    decimal, hex16, hex8 = "[0-9]+", "[0-9a-f]{16}", "[0-9a-f]{8}"
    layout = (("partition", "[a-z]+"), ("fields", decimal), ("bytes", decimal), ("fnv1a64", hex16),
              ("rumble_fnv1a64", hex16), ("ext_taken", decimal), ("dec_taken", decimal), ("vi_isr", decimal),
              ("si_isr", decimal), ("dec_isr", decimal), ("spurious", decimal), ("frame", decimal),
              ("pending", decimal), ("msr", hex8), ("srr0", hex8), ("srr1", hex8), ("dec_value", hex8),
              ("sets", decimal), ("guest_time_reads", decimal))
    pattern = ("CONSUMER_PASS route=IRQ profile=homebrew-int-1 " +
               " ".join("%s=(%s)" % item for item in layout) +
               " reset_read=ok size_refusal=invalid null_refusal=invalid wrong_profile=capability\n")
    match = re.fullmatch(pattern, line if line.endswith("\n") else line + "\n")
    if match is None:
        raise ValueError("irq pass line missing or changed: " + repr(line))
    fields = {}
    for (name, shape), value in zip(layout, match.groups()):
        fields[name] = int(value) if shape == decimal else value
    return fields


def irq_counter_controls(line, expected=None, reference=None, literals=None, end_state=None):
    """Compare a real pass line field by field, then change each field alone and require a rejection naming it.

    expected: the oracle counters of `tools/irq_reference.py --guest-counters` (run here with -I when absent).
    reference: the parsed fields of another real run; the inspector fields (pending, msr, srr0, srr1, dec_value) and the
    set and read counts must equal it (the line's own fields when absent) in addition to the independent values below.
    literals: independent values for fields, bytes, fnv1a64 and rumble_fnv1a64. end_state: the oracle's window end state
    of `tools/irq_reference.py --guest-end-state` (run here with -I when absent): pending, msr, srr0 and srr1 must equal
    it, dec_value must lie in its inclusive bounds (and equal the reference run), and sets and guest_time_reads must
    equal the v0.6 tape length of fixtures/si/oracle.json. The counters are the consumer's own report: they prove the
    installed consumer printed them, not that an outside observer saw each internal event (as for the v0.6 counters).
    Returns the number of single-field controls that were rejected."""
    import json
    import subprocess
    import sys
    if expected is None:
        out = subprocess.run([sys.executable, "-I", "tools/irq_reference.py", "--guest-counters"], text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=True)
        expected = json.loads(out.stdout)
    if end_state is None:
        out = subprocess.run([sys.executable, "-I", "tools/irq_reference.py", "--guest-end-state"], text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=True)
        end_state = json.loads(out.stdout)
    with open(ROOT / "fixtures/si/oracle.json", encoding="utf-8") as handle:
        tape_length = len(json.load(handle)["tape"])
    fields = irq_parse_line(line)
    base = dict(reference) if reference is not None else dict(fields)
    oracle = {"vi_isr": expected["vi_entries"], "si_isr": expected["si_entries"], "dec_isr": expected["dec_entries"],
              "spurious": expected["spurious_entries"], "frame": expected["frame_word"],
              "ext_taken": expected["ext_entries"], "dec_taken": expected["dec_entries"]}
    oracle.update({"pending": end_state["pending"], "msr": "%08x" % end_state["msr"], "srr0": "%08x" % end_state["srr0"],
                   "srr1": "%08x" % end_state["srr1"], "sets": tape_length, "guest_time_reads": tape_length})
    oracle.update(literals or {})

    def compare(candidate):
        for name in candidate:
            if name == "partition":
                continue
            want = oracle[name] if name in oracle else base[name]
            if candidate[name] != want:
                raise ValueError("irq counter %s differs: observed %r expected %r" % (name, candidate[name], want))
        if not end_state["dec_value_min"] <= int(candidate["dec_value"], 16) <= end_state["dec_value_max"]:
            raise ValueError("irq counter dec_value outside the oracle bounds: %r" % (candidate["dec_value"],))

    compare(fields)
    controls = 0
    for name, value in fields.items():
        if name == "partition":
            continue
        changed = dict(fields)
        if isinstance(value, int):
            changed[name] = value + 1
        else:
            changed[name] = ("%0" + str(len(value)) + "x") % (int(value, 16) ^ 1)
        try:
            compare(changed)
        except ValueError as error:
            if name not in str(error):
                raise ValueError("irq counter control rejected without naming " + name)
            controls += 1
            continue
        raise ValueError("irq counter control accepted a changed " + name)
    return controls


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition: raise ValueError(message)


def command(args, env, separate_stderr=False, timeout=60, cwd=None):
    return subprocess.run([str(x) for x in args], text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE if separate_stderr else subprocess.STDOUT,
                          env=env, timeout=timeout, cwd=cwd)


def run(args, env):
    result = command(args, env)
    if result.returncode: raise ValueError("package command failed:\n" + result.stdout)
    return result.stdout


def inside(path, prefix):
    try: path.resolve().relative_to(prefix.resolve()); return True
    except ValueError: return False


def clean_environment():
    env = dict(os.environ)
    for name in ("CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "LIBRARY_PATH", "CMAKE_PREFIX_PATH",
                 "GameCubicle_DIR", "GameCubicle_ROOT", "CMAKE_TOOLCHAIN_FILE", "CMAKE_GENERATOR"):
        env.pop(name, None)
    return env


def refuse_audio_check(action, reason):
    try:
        action()
    except ValueError as error:
        require(str(error) == reason, "audio control failed for unexpected reason: " + str(error))
    else:
        raise ValueError("audio control was accepted: " + reason)


def audio_stage_proof(executable, fixture, fixture_sha256, directory, env):
    expected = check.audio_output_expected()
    require(fixture.stat().st_size == 1240 and sha(fixture) == fixture_sha256, "installed audio fixture identity mismatch")
    proven = {"audio_fixture_identity"}
    receipt_key = {"audio_output"}
    stem = expected["path"]
    schedules = (("bulk", "end"), ("bulk", "stream"), ("mixed", "end"), ("mixed", "stream"))
    outcomes = {}
    for partition, pull in schedules:
        route_dir = directory / (partition + "-" + pull)
        route_dir.mkdir(parents=True)
        output = route_dir / stem
        run = command([executable, "--audio", fixture, output, partition, pull], env, separate_stderr=True)
        fields = re.fullmatch(
            r"CONSUMER_AUDIO_PASS frames=([1-9][0-9]{0,4}) rate_numerator=([1-9][0-9]{0,9}) "
            r"rate_denominator=([1-9][0-9]{0,9}) first_frame_tick=([1-9][0-9]{0,19}) "
            r"channels=(left,right)\n", run.stdout)
        require(run.returncode == 0 and not run.stderr and fields is not None,
                "installed audio failed: " + run.stdout + run.stderr)
        pcm = check.validate_audio_pcm(route_dir, expected)
        actual = dict(path=output.name, frames=int(fields[1]), rate_numerator=int(fields[2]),
                      rate_denominator=int(fields[3]), first_frame_tick=int(fields[4]),
                      channels=fields[5].split(","), bytes=len(pcm), sha256=hashlib.sha256(pcm).hexdigest())
        check.validate_receipt_derivations({"audio_output": actual}, receipt_key)
        outcomes[partition, pull] = (actual, pcm)
    actual, pcm = outcomes["bulk", "end"]
    require(set(outcomes) == set(schedules) and all(row == (actual, pcm) for row in outcomes.values()),
            "installed audio partition/pull replay differs")
    proven.update(("audio_pcm_identity", "audio_metadata_identity", "audio_partition_replay"))

    control = directory / "controls"
    control.mkdir()
    output = control / stem
    missing = command([executable, "--audio", control / "missing.elf", output, "bulk", "end"],
                      env, separate_stderr=True)
    require(missing.returncode == 2 and not missing.stdout and
            missing.stderr == "CONSUMER_INPUT_FAIL route=AUDIO reason=open\n" and not output.exists(),
            "missing installed audio input was not refused")
    refuse_audio_check(lambda: check.validate_audio_pcm(control, actual), "installed audio PCM missing")
    proven.add("audio_missing_refused")
    output.write_bytes(pcm[:-1])
    refuse_audio_check(lambda: check.validate_audio_pcm(control, actual), "installed audio PCM length mismatch")
    proven.add("audio_truncated_refused")
    wrong_bytes = bytes((pcm[0] ^ 1,)) + pcm[1:]
    byte_swap = b"".join(pcm[i:i + 2][::-1] for i in range(0, len(pcm), 2))
    channel_swap = b"".join(pcm[i + 2:i + 4] + pcm[i:i + 2] for i in range(0, len(pcm), 4))
    for wrong in (wrong_bytes, byte_swap, channel_swap):
        require(len(wrong) == len(pcm) and wrong != pcm, "audio control needs a changed same-size tape")
        output.write_bytes(wrong)
        refuse_audio_check(lambda: check.validate_audio_pcm(control, actual),
                           "installed audio PCM bytes differ from the independent tape")
    proven.update(("audio_wrong_byte_refused", "audio_swapped_channels_refused"))

    # The real consumer must fail distinctly on an existing output path and
    # preserve the old bytes, even when the input and requested run are good.
    stale = command([executable, "--audio", fixture, output, "bulk", "end"], env, separate_stderr=True)
    require(stale.returncode == 1 and not stale.stdout and
            stale.stderr == "CONSUMER_AUDIO_FAIL reason=output-open\n" and output.read_bytes() == channel_swap,
            "stale installed audio output was not refused unchanged")
    proven.add("audio_stale_refused")

    message = "audio output receipt malformed or not equal to the independent derivation"
    for field, value in actual.items():
        wrong = dict(actual)
        wrong[field] = value + 1 if type(value) is int else 0
        refuse_audio_check(lambda: check.validate_receipt_derivations({"audio_output": wrong}, receipt_key), message)
        absent = dict(actual)
        del absent[field]
        refuse_audio_check(lambda: check.validate_receipt_derivations({"audio_output": absent}, receipt_key), message)
    refuse_audio_check(lambda: check.validate_receipt_derivations({}, receipt_key), message)
    proven.add("audio_wrong_receipt_refused")
    require(sha(fixture) == fixture_sha256, "installed audio fixture changed during proof")
    return actual, pcm, proven


def combined_audio_proof(stages):
    both = {"initial", "relocated"}
    require(set(stages) == both, "installed audio stage inventory missing")
    initial, pcm, initial_proven = stages["initial"]
    relocated, other_pcm, relocated_proven = stages["relocated"]
    controls = set(check.AI_PACKAGE) - {"initial_audio", "relocated_audio"}
    require(initial_proven == relocated_proven == controls, "installed audio checks missing from either prefix")
    require(initial == relocated and pcm == other_pcm and initial == check.audio_output_expected(),
            "initial/relocated installed audio evidence differs")
    return initial, pcm, set(check.AI_PACKAGE)


def publish_package_proof(build, receipt, pgm, pcm):
    created = []

    def write_new(name, data):
        path = build / name
        with path.open("xb") as stream:
            created.append(path)
            require(stream.write(data) == len(data), "short package output write: " + name)

    try:
        write_new("installed-surface.pgm", pgm)
        if pcm is not None:
            write_new("installed-audio.s16be", pcm)
        check.validate_package_receipt(receipt, build)
        write_new("package-proof.json", (json.dumps(receipt, indent=2) + "\n").encode())
    except Exception:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise


def audio_publication_control(directory, archive, receipt, pgm, pcm):
    directory.mkdir()
    copied = directory / archive.name
    shutil.copyfile(archive, copied)
    changed = receipt | {"audio_output": receipt["audio_output"] | {"first_frame_tick": 1}}
    refuse_audio_check(lambda: publish_package_proof(directory, changed, pgm, pcm),
                       "audio output receipt malformed or not equal to the independent derivation")
    require(set(directory.iterdir()) == {copied}, "failed audio publication left a receipt or retained output")


def game_publication_control(directory, archive, receipt, pgm, pcm):
    directory.mkdir()
    copied = directory / archive.name
    shutil.copyfile(archive, copied)
    changed_output = dict(receipt["game_output"])
    changed_output.pop("prefixes")
    changed = receipt | {"game_output": changed_output}
    refuse_audio_check(lambda: publish_package_proof(directory, changed, pgm, pcm),
                       "game_output output receipt malformed or not equal to the independent derivation")
    require(set(directory.iterdir()) == {copied},
            "failed game publication left a receipt or retained output")


def package_proof(build):
    clear_package_outputs(build)
    cache = (build / "CMakeCache.txt").read_text()
    require("CMAKE_PROJECT_NAME:STATIC=GameCubicle" in cache, "GameCubicle producer build required")
    require("GAMECUBICLE_SANITIZERS:BOOL=OFF" in cache, "normal tested build required; sanitizer artifacts are development-only")
    require("CMAKE_BUILD_TYPE:STRING=Release" in cache, "tested Release build required")
    check.validate_producer_evidence(check.strict_json((build / "producer-evidence.json").read_text()),
                                     check.producer_evidence(build))
    check.validate_regression_routing()
    report_file = build / "ctest-results.xml"
    cases = ET.parse(report_file).getroot().findall(".//testcase")
    evidence = set()
    require({c.get("name") for c in cases} == check.CTEST_REQUIRED and len(cases) == len(check.CTEST_REQUIRED),
            "required producer test inventory missing")
    require(not any(c.find(x) is not None for c in cases for x in ("failure", "error", "skipped")), "producer tests are not green")
    native = next(c for c in cases if c.get("name") == "native_api")
    check.validate_report(check.strict_json(native.findtext("system-out", "")))
    homebrew = next(c for c in cases if c.get("name") == "homebrew_api")
    check.validate_report(check.strict_json(homebrew.findtext("system-out", "")), check.HOMEBREW_REQUIRED)
    allocation = next(c for c in cases if c.get("name") == "allocation_api")
    check.validate_report(check.strict_json(allocation.findtext("system-out", "")), check.ALLOCATION_REQUIRED)
    forms = next(c for c in cases if c.get("name") == "forms_api")
    check.validate_report(check.strict_json(forms.findtext("system-out", "")), check.FORMS_REQUIRED)
    time_case = next(c for c in cases if c.get("name") == "time_mmio_api")
    check.validate_report(check.strict_json(time_case.findtext("system-out", "")), check.TIME_MMIO_REQUIRED)
    video_case = next(c for c in cases if c.get("name") == "video_api")
    check.validate_report(check.strict_json(video_case.findtext("system-out", "")), check.VIDEO_REQUIRED)
    evidence.add("vi_native_inventory")
    for name, controls in (("compiled_api",False),("compiled_controls",True)):
        row=next(c for c in cases if c.get("name")==name)
        check.build_compiled.validate_report(check.strict_json(row.findtext("system-out","")),controls)
    surface_native = check.strict_json(next(c for c in cases if c.get("name") == "surface_api").findtext("system-out", ""))
    surface_controls = check.strict_json(next(c for c in cases if c.get("name") == "surface_controls").findtext("system-out", ""))
    check.build_surface.validate_report(surface_native)
    check.build_surface.validate_report(surface_controls, True)
    native_report = check.strict_json((build / "surface-api-report.json").read_text())
    controls_report = check.strict_json((build / "surface-controls-report.json").read_text())
    require(check.same_value(native_report, surface_native) and
            check.same_value(controls_report, surface_controls),
            "surface current report copies do not match JUnit evidence")
    offline = check.strict_json((build / "surface-proof.json").read_text())
    require(check.same_value(offline, {
        "status": "passed", "mode": "offline", "product_sha256": check.build_surface.PRODUCT_SHA,
        "guest_producer_invocations": 0, "generated_outputs_checked": True, "surface_enrolled": True,
    }), "surface offline generation evidence missing or stale")
    check.build_surface.generation(build)
    evidence.update(("surface_native_inventory", "surface_control_inventory", "surface_offline_generation"))
    vi_offline = check.strict_json((build / "vi-proof.json").read_text())
    require(check.same_value(vi_offline, {
        "status": "passed", "mode": "offline", "product_sha256": check.build_vi.PRODUCT_SHA,
        "guest_producer_invocations": 0, "generated_outputs_checked": True, "vi_enrolled": True,
    }), "vi offline generation evidence missing or stale")
    check.build_vi.generation(build)
    evidence.add("vi_offline_generation")
    # The pad evidence is inert until the landed gate requires it (stages 18g and 18): a helper adds a name only then.
    pad_on = "initial_pad" in REQUIRED

    def note(name):
        if name in REQUIRED: evidence.add(name)

    if pad_on:
        import build_si  # lazy and guarded: only a landed 18g needs the SI admission module
        check.validate_report(check.strict_json(next(c for c in cases if c.get("name") == "si_guest_api").findtext("system-out", "")),
                              check.SI_GUEST_REQUIRED)
        note("pad_native_inventory")
        si_offline = check.strict_json((build / "si-proof.json").read_text())
        require(check.same_value(si_offline, {
            "status": "passed", "mode": "check", "product_sha256": build_si.PRODUCT_SHA,
            "guest_producer_invocations": 0, "generated_outputs_checked": True, "si_enrolled": True,
        }), "si offline generation evidence missing or stale")
        build_si.generation(build)
        note("pad_offline_generation")
    # The irq evidence is inert until the landed gate requires it (stage 21g): a helper adds a name only then.
    irq_on = "initial_irq" in REQUIRED
    require(not irq_on or pad_on, "irq cross-guest evidence needs the pad route")
    if irq_on:
        import build_irq  # lazy and guarded: only a landed 21g needs the interrupt-guest admission module
        check.validate_report(check.strict_json(next(c for c in cases if c.get("name") == "irq_guest_api").findtext("system-out", "")),
                              check.si_requirements()["inventories"]["irq_guest_api"])
        note("irq_native_inventory")
        irq_offline = check.strict_json((build / "irq-proof.json").read_text())
        require(check.same_value(irq_offline, {
            "status": "passed", "mode": "check", "product_sha256": build_irq.PRODUCT_SHA,
            "guest_producer_invocations": 0, "generated_outputs_checked": True, "irq_enrolled": True,
        }) and check.strict_json((ROOT / "fixtures/irq/admission.json").read_text())["product"]["sha256"] == build_irq.PRODUCT_SHA,
                "irq offline generation evidence missing or stale")
        build_irq.generation(build)
        note("irq_offline_generation")
        irq_oracle = check.strict_json(run([sys.executable, "-I", ROOT / "tools/irq_reference.py", "--guest-counters"],
                                           clean_environment()))
        irq_end_state = check.strict_json(run([sys.executable, "-I", ROOT / "tools/irq_reference.py", "--guest-end-state"],
                                              clean_environment()))
    audio_on = "initial_audio" in REQUIRED
    if audio_on:
        import build_ai
        audio_native = next(c for c in cases if c.get("name") == "audio_guest_api")
        check.validate_report(check.strict_json(audio_native.findtext("system-out", "")),
                              set(check.si_requirements()["inventories"]["audio_guest_api"]))
        build_ai.offline(build, "check")
    check.build_compiled.generation(build)
    check.validate_private_build(build)
    archive = build / "libgamecubicle.a"
    require(archive.is_file() and report_file.stat().st_mtime_ns >= archive.stat().st_mtime_ns, "fresh tested archive required")
    check.provenance(build)
    check.build_dol.generation(build)
    check.build_dol.validate_provenance(check.strict_json(check.build_dol.ADMISSION.read_text()))
    archive_sha = sha(archive)
    header_sha = sha(ROOT / "include/gamecubicle/gamecubicle.h")
    compiler = next(line.split("=",1)[1] for line in cache.splitlines() if line.startswith("CMAKE_C_COMPILER:"))
    consumer_builds = 0
    surface_outputs = {}
    vi_digests = {}
    pad_digests = {}
    pad_counts = {}
    irq_digests = {}
    irq_counts = {}
    irq_proven = {}  # stage -> evidence names whose own assertion actually ran and passed in that stage
    irq_reference = {}  # the first real run's parsed fields: inspector fields and counts must equal it in every run
    pad_proven = {}  # stage -> evidence names whose own assertion actually ran and passed in that stage
    audio_stages = {}
    game_on = "initial_game_output" in REQUIRED
    game_observations = {}
    game_controls = {}
    game_expectations = None
    game_expected_payload = None
    game_elf_digest = None
    game_elf_bytes = None
    gx_on = "initial_game_gx" in REQUIRED
    gx_stages = {}
    if gx_on:
        import game_gx_package_proof
        gx_dol, gx_replay = game_gx_package_proof.source_inputs()
    if game_on:
        admission_bytes = check.game_inputs.read_regular("fixtures/game/admission.json",
                                                         check.game_inputs.MAX_JSON_BYTES, root=ROOT)
        admission = check.game_inputs.strict_json(admission_bytes)
        entries = admission.get("entries") if type(admission) is dict else None
        admitted = ([row for row in entries if type(row) is dict and
                     row.get("role") == "admitted_game_product" and
                     row.get("locator") == "fixtures/game/fixture.elf"] if type(entries) is list else [])
        require(len(admitted) == 1, "admitted game ELF identity missing or ambiguous")
        game_elf_digest = admitted[0].get("sha256")
        game_elf_size = admitted[0].get("size_bytes")
        require(type(game_elf_size) is int and game_elf_size == game_package_proof.GAME_ELF_SIZE,
                "admitted game ELF size differs from the bounded consumer contract")
        game_elf_bytes = check.game_inputs.read_regular("fixtures/game/fixture.elf", game_elf_size, root=ROOT)
        require(type(game_elf_digest) is str and re.fullmatch(r"[0-9a-f]{64}", game_elf_digest) and
                hashlib.sha256(game_elf_bytes).hexdigest() == game_elf_digest,
                "admitted game ELF changed")
        game_expectations = game_package_proof.source_expectations()
        game_expected_payload = game_package_proof.expected_observation(game_expectations)
    env = clean_environment()
    if gx_on:
        symbols = run(["nm", "-g", archive], env)
        require("gc_test_gx_snapshot" not in symbols and "gc_test_si_port0_reply" not in symbols,
                "GX private observation symbol leaked into the installable archive")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-package-") as temporary:
        work = Path(temporary).resolve()
        require(not inside(work, ROOT), "consumer workspace must be outside producer tree")
        source = work / "consumer-source"; source.mkdir()
        for name in ("CMakeLists.txt", "main.c", "game_replay.c", "game_replay.h",
                     "game_gx_replay.c", "game_gx_replay.h", "paired_replay.c"):
            shutil.copy2(ROOT / "consumer" / name, source / name)
        prefix = work / "installed"
        caller = work / "caller-fixtures"; caller.mkdir()
        fixture_names = ("original-dol.dol","original-homebrew.elf","compiled.elf","surface.elf","vi.elf")
        guest_outputs = set(fixture_names) | {"fixture.elf", "surface.elf", "surface_fixture.h", "compiled_fixture.h",
                                              "installed-surface.pgm", "vi.elf", "vi_fixture.h"}
        paired_files = ("fixture.dol", "replay.tsv")
        paired_dir = ROOT / "fixtures/paired-guest"
        for name in paired_files:
            shutil.copy2(paired_dir / name, caller / name)
        guest_outputs.update(paired_files)
        expected_fixtures = check.package_fixture_products()
        require(("game.elf" in expected_fixtures) == game_on,
                "game fixture identity and installed-output evidence must land together")
        if game_on:
            require(expected_fixtures["game.elf"] == game_elf_digest,
                    "package game ELF identity differs from its admission")
            fixture_names += ("game.elf",)
            guest_outputs |= {"game.elf", "game-expectations.bin", "game-observed.bin"}
        if gx_on:
            fixture_names += (game_gx_package_proof.DOL_NAME,)
            guest_outputs.update((game_gx_package_proof.DOL_NAME, game_gx_package_proof.REPLAY_NAME,
                                  game_gx_package_proof.OUTPUT_NAME, "gx_fixture_generated.h"))
        require(("si.elf" in expected_fixtures) == pad_on, "si fixture product and pad evidence must land together")
        require("consumer_guest_time" not in REQUIRED or pad_on, "consumer_guest_time needs the pad route")
        if pad_on:
            fixture_names += ("si.elf",)
            guest_outputs |= {"si.elf", "si_fixture.h"}
        require(("irq.elf" in expected_fixtures) == irq_on, "irq fixture product and irq evidence must land together")
        if irq_on:
            fixture_names += ("irq.elf",)
            guest_outputs |= {"irq.elf", "irq_fixture.h"}
        require(("ai.elf" in expected_fixtures) == audio_on, "audio fixture product and audio evidence must land together")
        if audio_on:
            fixture_names += ("ai.elf",)
            guest_outputs |= {"ai.elf", "ai_fixture.h", "ai-proof.json", "installed-audio.s16be"}
        require(set(expected_fixtures)==set(fixture_names),"admitted fixture identity inventory missing")
        for name in fixture_names:
            if name == "game.elf":
                (caller / name).write_bytes(game_elf_bytes)
            elif gx_on and name == game_gx_package_proof.DOL_NAME:
                (caller / name).write_bytes(gx_dol)
            else:
                shutil.copy2(build / "generated" / name, caller / name)
        if game_on:
            (caller / "game-expectations.bin").write_bytes(game_expectations)
            require((caller / "game-expectations.bin").read_bytes() == game_expectations,
                    "staged game expectations differ from the source serializer")
        if gx_on:
            gx_dol_path = caller / game_gx_package_proof.DOL_NAME
            gx_replay_path = caller / game_gx_package_proof.REPLAY_NAME
            gx_replay_path.write_bytes(gx_replay)
            require(game_gx_package_proof.read_regular_exact(gx_dol_path, game_gx_package_proof.DOL_SIZE,
                                                              "caller GX DOL") == gx_dol and
                    game_gx_package_proof.read_regular_exact(gx_replay_path, game_gx_package_proof.REPLAY_SIZE,
                                                              "caller GX replay") == gx_replay,
                    "installed GX prefixes must share the exact caller-owned admitted bytes")
        forbidden = [ROOT,build,source,prefix,work/"relocated",work/"conflicting",work/"consumer-initial",work/"consumer-relocated",work/"consumer-wrong"]
        require(not any(inside(caller,path) for path in forbidden),"caller fixtures must be independent of producer/consumer/install trees")
        def fixture_identities():
            actual = {}
            for name in fixture_names:
                if name == "game.elf":
                    content = game_package_proof.read_regular_exact(
                        caller / name, game_package_proof.GAME_ELF_SIZE, "copied admitted game ELF")
                    actual[name] = hashlib.sha256(content).hexdigest()
                elif gx_on and name == game_gx_package_proof.DOL_NAME:
                    content = game_gx_package_proof.read_regular_exact(
                        caller / name, game_gx_package_proof.DOL_SIZE, "caller GX DOL")
                    actual[name] = hashlib.sha256(content).hexdigest()
                else:
                    actual[name] = sha(caller/name)
            require(actual==expected_fixtures,"copied fixture identity mismatch")
            evidence.update(("dol_fixture_identity","elf_fixture_identity","compiled_fixture_identity"))
            evidence.add("surface_fixture_identity")
            evidence.add("vi_fixture_identity")
            if pad_on: note("pad_fixture_identity")
            if irq_on: note("irq_fixture_identity")
            if game_on: note("game_fixture_identity")
            if gx_on: note("game_gx_fixture_identity")
            return actual
        run(["cmake", "--install", build, "--prefix", prefix], env)
        configs = list(prefix.rglob("GameCubicleConfig.cmake"))
        require(len(configs) == 1, "installed package inventory missing or ambiguous")
        config_relative = configs[0].parent.relative_to(prefix)
        conflict = work / "conflicting"; shutil.copytree(prefix, conflict)
        def metadata(chosen, forbidden):
            require(not any("alloc_test" in p.name or p.name == "test_alloc.h" for p in chosen.rglob("*")), "private allocation files leaked into installation")
            require(not any(p.name in guest_outputs for p in chosen.rglob("*")),"guest fixture leaked into installation")
            if gx_on:
                require(not any(p.name in ("gx.h", "test_si.h", "game_gx_replay.h")
                                for p in chosen.rglob("*")), "private GX headers leaked into installation")
            evidence.add("private_controls_excluded")
            files = list(chosen.rglob("*.cmake"))
            require(files, "installed metadata missing")
            for file in files:
                text = file.read_text()
                require(not any(str(path) in text for path in forbidden), "producer/old-prefix path leaked into installed metadata")
            evidence.add("no_producer_paths")
        def configure(chosen, consumer_build, selected=None):
            return command(["cmake", "-S", source, "-B", consumer_build, "-G", "Unix Makefiles",
                "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON", "-DCMAKE_C_COMPILER="+compiler,
                "-DEXPECTED_PREFIX="+str(chosen), "-DGameCubicle_DIR="+str((selected or chosen) / config_relative),
                "-DCMAKE_PREFIX_PATH="+str(conflict), "-DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF",
                "-DCMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY=OFF", "-DCMAKE_FIND_USE_CMAKE_ENVIRONMENT_PATH=OFF"], env)
        def consumer(chosen, consumer_build, stage):
            nonlocal consumer_builds
            result = configure(chosen, consumer_build)
            require(result.returncode == 0, "consumer configure failed:\n"+result.stdout)
            run(["cmake", "--build", consumer_build], env)
            consumer_builds += 1
            selected = (consumer_build / "selected-package.txt").read_text().splitlines()
            require(len(selected) == 2 and all(inside(Path(x), chosen) for x in selected), "selected package/archive escaped prefix")
            require(sha(Path(selected[1])) == archive_sha, "installed archive identity mismatch")
            evidence.add("archive_identity")
            headers_by_source = {}
            for translation_unit in ("main.c", "game_replay.c", "game_gx_replay.c", "paired_replay.c"):
                deps = list(consumer_build.rglob(translation_unit + ".o.d"))
                require(len(deps) == 1, "compiled %s dependency file missing" % translation_unit)
                tokens = shlex.split(deps[0].read_text().replace("\\\n", " "))
                headers = [Path(x) for x in tokens if x.endswith("/gamecubicle/gamecubicle.h")]
                require(len(headers) == 1 and inside(headers[0], chosen) and sha(headers[0]) == header_sha,
                        "actual compiled %s public-header identity mismatch" % translation_unit)
                headers_by_source[translation_unit] = headers[0]
            selected_archive = Path(selected[1])

            def installed_identity():
                require(inside(selected_archive, chosen) and sha(selected_archive) == archive_sha,
                        "installed surface archive identity mismatch")
                require(all(inside(header, chosen) and sha(header) == header_sha
                            for header in headers_by_source.values()),
                        "installed consumer public-header identity mismatch")

            evidence.add("compiled_header_identity")
            fixture_identities()
            for name in paired_files:
                require(sha(caller / name) == sha(paired_dir / name), "paired input identity mismatch")
            result = check.strict_json(run([consumer_build / "paired_replay", caller / "fixture.dol",
                                            caller / "replay.tsv"], env))
            check.validate_report(result, check.si_requirements()["inventories"]["paired_replay"])
            evidence.add(stage + "_paired_replay")
            executable = consumer_build / "gamecubicle_consumer"
            require(run([executable],env)==SYNTHETIC_LINE+"\n","legacy zero-argument consumer output changed")
            fixture_identities()
            output = run([executable,caller/fixture_names[0],caller/fixture_names[1]], env)
            require(output == "\n".join((SYNTHETIC_LINE,DOL_LINE,ELF_LINE))+"\n", "consumer semantic output missing or changed")
            evidence.update((stage+"_dol",stage+"_elf"))
            fixture_identities()
            require(run([executable,"--compiled",caller/"compiled.elf"],env)==COMPILED_LINE+"\n","compiled installed semantic output missing or changed")
            evidence.add(stage+"_compiled")
            if stage=="initial":
                for index,route in enumerate(("DOL","ELF")):
                    paths=[caller/name for name in fixture_names[:2]]
                    partial=SYNTHETIC_LINE+"\n"+(DOL_LINE+"\n" if index else "")
                    for kind,reason in (("missing","open"),("wrong","load")):
                        bad=list(paths);bad[index]=work/"not-created" if kind=="missing" else paths[1-index]
                        negative=command([executable]+bad,env,separate_stderr=True)
                        require(negative.returncode==2 and negative.stdout==partial and negative.stderr=="CONSUMER_INPUT_FAIL route="+route+" reason="+reason+"\n",
                                "consumer input control failed for unintended reason: "+route+"/"+kind)
                        evidence.add(kind+"_"+route.lower()+"_refused")
                    # Exercise the demonstration reader's exact boundary independently
                    # of the core's larger byte-span limit; no additional build.
                    bounded=work/(route+"-reader-control")
                    for length in (0,512,513):
                        data=paths[index].read_bytes()
                        bounded.write_bytes((data+bytes(513))[:length])
                        bad=list(paths);bad[index]=bounded
                        probe=command([executable]+bad,env,separate_stderr=True)
                        if length==512:
                            require(probe.returncode==0 and probe.stdout=="\n".join((SYNTHETIC_LINE,DOL_LINE,ELF_LINE))+"\n" and not probe.stderr,"consumer reader exact-cap acceptance failed")
                        else:
                            require(probe.returncode==2 and probe.stdout==partial and probe.stderr=="CONSUMER_INPUT_FAIL route="+route+" reason=size\n","consumer reader size refusal failed")
            if stage=="initial":
                def compiled_failure(args,code,marker):
                    probe=command([executable]+args,env,separate_stderr=True)
                    require(probe.returncode==code and not probe.stdout and probe.stderr==marker+"\n","compiled consumer control failed for unintended reason: "+marker)
                compiled_failure(["--compiled"],2,"CONSUMER_INPUT_FAIL route=COMPILED reason=argument")
                evidence.add("missing_compiled_argument_refused")
                compiled_failure(["--compiled",work/"missing-compiled"],2,"CONSUMER_INPUT_FAIL route=COMPILED reason=open")
                evidence.add("missing_compiled_refused")
                compiled_failure(["--compiled",caller/"original-dol.dol"],2,"CONSUMER_INPUT_FAIL route=COMPILED reason=load")
                evidence.add("wrong_compiled_refused")
                bounded=work/"compiled-reader-control"
                for length in (0,1024,1025):
                    bounded.write_bytes(((caller/"compiled.elf").read_bytes()+bytes(1025))[:length])
                    if length==1024:
                        require(run([executable,"--compiled",bounded],env)==COMPILED_LINE+"\n","compiled exact reader cap failed")
                    else:compiled_failure(["--compiled",bounded],2,"CONSUMER_INPUT_FAIL route=COMPILED reason=size")
                evidence.add("compiled_reader_bounds")
                mutated=bytearray((caller/"compiled.elf").read_bytes())
                require(mutated[172:176]==bytes.fromhex("3863000b"),"wrong-result instruction identity changed")
                mutated[175]=12;wrong=work/"compiled-wrong-result.elf";wrong.write_bytes(mutated)
                compiled_failure(["--compiled",wrong],1,"CONSUMER_COMPILED_RESULT_FAIL observed=30 expected=29")
                evidence.add("compiled_wrong_result_refused")

                def surface_failure(args, code, marker):
                    probe=command([executable,*args],env,separate_stderr=True)
                    require(probe.returncode==code and not probe.stdout and probe.stderr==marker+"\n",
                            "surface consumer control failed: expected status=%d stdout='' stderr=%r; got status=%d stdout=%r stderr=%r" %
                            (code,marker+"\n",probe.returncode,probe.stdout,probe.stderr))
                    return probe

                surface_failure(["--surface"],2,"CONSUMER_INPUT_FAIL route=SURFACE reason=argument")
                missing_output=work/"surface-missing-input.pgm"
                surface_failure(["--surface",work/"missing-surface.elf",missing_output],2,
                                "CONSUMER_INPUT_FAIL route=SURFACE reason=open")
                wrong_container_input=work/"surface-wrong-container.dol"
                dol_bytes=(caller/"original-dol.dol").read_bytes()
                require(len(dol_bytes)<1080,"surface wrong-container fixture unexpectedly exceeds exact route size")
                wrong_container_input.write_bytes(dol_bytes+bytes(1080-len(dol_bytes)))
                wrong_container=work/"surface-wrong-container.pgm"
                surface_failure(["--surface",wrong_container_input,wrong_container],2,
                                "CONSUMER_INPUT_FAIL route=SURFACE reason=load")
                require(not missing_output.exists() and not wrong_container.exists(),
                        "surface input refusal left an output file")
                evidence.add("surface_input_refused")

                surface_input=caller/"surface.elf"
                surface_bytes=surface_input.read_bytes()
                surface_id_mutation=bytearray(surface_bytes)
                require(len(surface_id_mutation)==1080 and
                        hashlib.sha256(surface_bytes).hexdigest()==expected_fixtures["surface.elf"],
                        "surface fixture identity changed before identity control")
                surface_id_mutation[-1]^=1
                surface_input.write_bytes(surface_id_mutation)
                refused=False
                try:
                    fixture_identities()
                except ValueError as error:
                    refused=str(error)=="copied fixture identity mismatch"
                finally:
                    surface_input.write_bytes(surface_bytes)
                require(refused,"surface fixture identity mutation was not specifically refused")
                evidence.add("surface_fixture_identity_refused")

                bounded=work/"surface-reader-control.elf"
                reader_output=work/"surface-reader-valid.pgm"
                for length in (0,1079,1080,1081):
                    bounded.write_bytes((surface_bytes+bytes(1081))[:length])
                    if length==1080:
                        fixture_identities();installed_identity()
                        require(run([executable,"--surface",bounded,reader_output],env)==SURFACE_LINE+"\n",
                                "surface exact reader cap did not accept 1080 bytes")
                        check.validate_surface_pgm_bytes(reader_output.read_bytes())
                        reader_output.unlink()
                    else:
                        surface_failure(["--surface",bounded,reader_output],2,
                                        "CONSUMER_INPUT_FAIL route=SURFACE reason=size")
                        require(not reader_output.exists(),"surface reader refusal left an output file")
                evidence.add("surface_reader_bounds")

                # Resolve the first PT_LOAD file offset for the admitted palette,
                # verify its literal bytes, then change only the first Y code.
                palette_address=0x80004000
                phoff=int.from_bytes(surface_bytes[28:32],"big")
                phentsize=int.from_bytes(surface_bytes[42:44],"big")
                phnum=int.from_bytes(surface_bytes[44:46],"big")
                require(phentsize==32,"surface ELF program-header width changed")
                palette_offset=None
                for index in range(phnum):
                    p_type,p_offset,p_vaddr,_paddr,p_filesz,_memsz,_flags,_align=struct.unpack_from(
                        ">8I",surface_bytes,phoff+index*phentsize)
                    if p_type==1 and p_vaddr<=palette_address and palette_address+4<=p_vaddr+p_filesz:
                        palette_offset=p_offset+(palette_address-p_vaddr);break
                require(palette_offset is not None and
                        surface_bytes[palette_offset:palette_offset+4]==bytes.fromhex("10801080"),
                        "surface baseline palette identity changed")
                wrong_surface=bytearray(surface_bytes);wrong_surface[palette_offset]=17
                wrong_surface_path=work/"surface-wrong-result.elf";wrong_surface_path.write_bytes(wrong_surface)
                wrong_output=work/"surface-wrong-result.pgm"
                surface_failure(["--surface",wrong_surface_path,wrong_output],1,
                    "CONSUMER_SURFACE_RESULT_FAIL reason=raw offset=0 observed=17 expected=16")
                require(not wrong_output.exists(),"surface wrong-result refusal left an output file")
                evidence.add("surface_wrong_result_refused")

                no_directory_output=work/"surface-no-such-directory"/"output.pgm"
                surface_failure(["--surface",surface_input,no_directory_output],3,
                                "CONSUMER_OUTPUT_FAIL route=SURFACE reason=open")
                require(not no_directory_output.exists(),"surface failed output path created an artifact")
                evidence.add("surface_output_error_refused")

                existing_output=work/"surface-existing-output.pgm"
                existing_bytes=b"preserve this existing output\n";existing_output.write_bytes(existing_bytes)
                surface_failure(["--surface",surface_input,existing_output],3,
                                "CONSUMER_OUTPUT_FAIL route=SURFACE reason=open")
                require(existing_output.read_bytes()==existing_bytes,
                        "surface existing output was changed on refusal")
                invalid_existing=work/"surface-invalid-input-existing-output.pgm"
                invalid_bytes=b"preserve before input refusal\n";invalid_existing.write_bytes(invalid_bytes)
                surface_failure(["--surface",wrong_container_input,invalid_existing],2,
                                "CONSUMER_INPUT_FAIL route=SURFACE reason=load")
                require(invalid_existing.read_bytes()==invalid_bytes,
                        "invalid surface input changed an existing output")
                evidence.add("surface_existing_output_preserved")

            # Reassert all copied caller input and the actual compiled header/archive
            # immediately before each installed/relocated positive surface run.
            fixture_identities();installed_identity()
            surface_output=work/(stage+"-surface.pgm")
            require(not surface_output.exists(),"surface positive output path was not fresh")
            require(run([executable,"--surface",caller/"surface.elf",surface_output],env)==SURFACE_LINE+"\n",
                    "installed surface consumer semantic output missing or changed")
            surface_data=check.validate_surface_pgm_bytes(surface_output.read_bytes())
            require(surface_data==check.expected_surface_pgm(),"installed surface output differs from independent oracle")
            surface_outputs[stage]=surface_data
            evidence.add(stage+"_surface")

            if game_on:
                def game_input_identity():
                    fixture_identities()
                    caller_game_elf = game_package_proof.read_regular_exact(
                        caller / "game.elf", game_package_proof.GAME_ELF_SIZE, "caller game ELF")
                    require(hashlib.sha256(caller_game_elf).hexdigest() == game_elf_digest,
                            "copied admitted game fixture changed before package route")
                    staged_expectations = game_package_proof.read_regular_exact(
                        caller / "game-expectations.bin", game_package_proof.EXPECTATION_SIZE,
                        "caller game expectations")
                    require(staged_expectations == game_expectations and
                            game_package_proof.sha256(staged_expectations) ==
                            game_package_proof.sha256(game_expectations),
                            "caller game expectations changed before package route")
                    installed_identity()

                if stage == "initial":
                    pristine_elf = game_package_proof.read_regular_exact(
                        caller / "game.elf", game_package_proof.GAME_ELF_SIZE, "pristine game ELF")
                    mutated_elf = bytearray(pristine_elf)
                    mutated_elf[-1] ^= 1
                    (caller / "game.elf").write_bytes(mutated_elf)
                    refused_elf = False
                    try:
                        try:
                            game_input_identity()
                        except ValueError as error:
                            refused_elf = str(error) == "copied fixture identity mismatch"
                    finally:
                        (caller / "game.elf").write_bytes(pristine_elf)
                    require(refused_elf, "stale copied game ELF was not rejected by its source identity")

                    pristine_expectations = game_package_proof.read_regular_exact(
                        caller / "game-expectations.bin", game_package_proof.EXPECTATION_SIZE,
                        "pristine game expectations")
                    mutated_expectations = bytearray(pristine_expectations)
                    mutated_expectations[-1] ^= 1
                    (caller / "game-expectations.bin").write_bytes(mutated_expectations)
                    refused_expectations = False
                    try:
                        try:
                            game_input_identity()
                        except ValueError as error:
                            refused_expectations = str(error) == \
                                "caller game expectations changed before package route"
                    finally:
                        (caller / "game-expectations.bin").write_bytes(pristine_expectations)
                    require(refused_expectations,
                            "stale caller game expectations were not rejected by their source identity")

                executable_game_output = work / (stage + "-game-observed.bin")
                require(not executable_game_output.exists(), "game positive output path is not fresh")
                game_input_identity()
                positive = command([executable, "--game", caller / "game.elf",
                                    caller / "game-expectations.bin", executable_game_output],
                                   env, separate_stderr=True, timeout=10)
                game_result = game_package_proof.validate_replay_process(
                    positive, executable_game_output, game_expected_payload)
                game_observations[stage] = game_result["observed"]
                evidence.add(stage + "_game_output")

                controls = []
                for flag in ("--wrong-video", "--wrong-audio", "--wrong-rumble"):
                    control_output = work / (stage + "-game-" + flag[2:] + ".bin")
                    game_input_identity()
                    probe = command([executable, "--game", caller / "game.elf",
                                     caller / "game-expectations.bin", control_output, flag],
                                    env, separate_stderr=True, timeout=10)
                    validated = game_package_proof.validate_control_process(probe, flag, control_output)
                    controls.append(validated["evidence"])

                short_elf = work / (stage + "-game-short.elf")
                short_elf.write_bytes((caller / "game.elf").read_bytes()[:51])
                short_elf_output = work / (stage + "-game-short-elf.bin")
                game_input_identity()
                probe = command([executable, "--game", short_elf, caller / "game-expectations.bin",
                                 short_elf_output], env, separate_stderr=True, timeout=10)
                validated = game_package_proof.validate_input_refusal(probe, "elf_size", short_elf_output)
                controls.append(validated["evidence"])

                short_expectations = work / (stage + "-game-short.expectations")
                short_expectations.write_bytes(game_expectations[:-1])
                short_expectations_output = work / (stage + "-game-short-expectations.bin")
                game_input_identity()
                probe = command([executable, "--game", caller / "game.elf", short_expectations,
                                 short_expectations_output], env, separate_stderr=True, timeout=10)
                validated = game_package_proof.validate_input_refusal(
                    probe, "expectations_size", short_expectations_output)
                controls.append(validated["evidence"])

                sentinel = work / (stage + "-game-existing-output.bin")
                sentinel_bytes = b"preserve existing game observation output\n"
                sentinel.write_bytes(sentinel_bytes)
                game_input_identity()
                probe = command([executable, "--game", caller / "game.elf",
                                 caller / "game-expectations.bin", sentinel],
                                env, separate_stderr=True, timeout=10)
                validated = game_package_proof.validate_output_refusal(probe, sentinel, sentinel_bytes)
                controls.append(validated["evidence"])
                require(sorted(set(controls)) == list(game_package_proof.CONTROL_EVIDENCE),
                        "installed game control inventory is incomplete")
                game_controls[stage] = sorted(controls)

            if gx_on:
                gx_work = work / ("game-gx-" + stage)

                def run_gx(dol, replay, output, timeout):
                    return command([executable, "--game-gx-dol", dol, replay, output], env,
                                   separate_stderr=True, timeout=timeout, cwd=gx_work)

                gx_stages[stage] = game_gx_package_proof.run_stage(
                    stage, gx_dol_path, gx_replay_path, gx_work, gx_dol, gx_replay, run_gx, installed_identity)
                evidence.add(stage + "_game_gx")

            if stage=="initial":
                def vi_failure(args,code,marker):
                    probe=command([executable,*args],env,separate_stderr=True)
                    require(probe.returncode==code and not probe.stdout and probe.stderr==marker+"\n",
                            "VI consumer control failed: expected status=%d stdout='' stderr=%r; got status=%d stdout=%r stderr=%r" %
                            (code,marker+"\n",probe.returncode,probe.stdout,probe.stderr))
                    return probe

                vi_failure(["--vi"],2,"CONSUMER_INPUT_FAIL route=VI reason=argument")
                vi_failure(["--vi",work/"missing-vi.elf"],2,"CONSUMER_INPUT_FAIL route=VI reason=open")
                vi_dol=(caller/"original-dol.dol").read_bytes()
                require(len(vi_dol)<VI_SIZE,"VI wrong-container fixture unexpectedly exceeds exact route size")
                vi_wrong_container=work/"vi-wrong-container.dol"
                vi_wrong_container.write_bytes(vi_dol+bytes(VI_SIZE-len(vi_dol)))
                vi_failure(["--vi",vi_wrong_container],2,"CONSUMER_INPUT_FAIL route=VI reason=load")
                evidence.add("vi_input_refused")

                vi_input=caller/"vi.elf"
                vi_bytes=vi_input.read_bytes()
                require(len(vi_bytes)==VI_SIZE and hashlib.sha256(vi_bytes).hexdigest()==expected_fixtures["vi.elf"],
                        "VI fixture identity changed before identity control")
                vi_id_mutation=bytearray(vi_bytes);vi_id_mutation[-1]^=1
                vi_input.write_bytes(vi_id_mutation)
                refused=False
                try:
                    fixture_identities()
                except ValueError as error:
                    refused=str(error)=="copied fixture identity mismatch"
                finally:
                    vi_input.write_bytes(vi_bytes)
                require(refused,"VI fixture identity mutation was not specifically refused")
                evidence.add("vi_fixture_identity_refused")

                vi_bounded=work/"vi-reader-control.elf"
                for length in (0,VI_SIZE-1,VI_SIZE,VI_SIZE+1):
                    vi_bounded.write_bytes((vi_bytes+bytes(VI_SIZE+1))[:length])
                    if length==VI_SIZE:
                        fixture_identities();installed_identity()
                        bounded_output=run([executable,"--vi",vi_bounded],env)
                        require(VI_LINE.fullmatch(bounded_output) is not None and
                                VI_LINE.fullmatch(bounded_output).group(1)==check.expected_vi_digest(),
                                "VI exact reader cap did not accept the admitted size")
                    else:
                        vi_failure(["--vi",vi_bounded],2,"CONSUMER_INPUT_FAIL route=VI reason=size")
                evidence.add("vi_reader_bounds")

                # Resolve the PT_LOAD file offset of the admitted palette, verify its literal first word
                # (Y0 16, Cb 96, Y1 16, Cr 160), then change only the first Y code.
                vi_palette_address=0x80004000
                vi_phoff=int.from_bytes(vi_bytes[28:32],"big")
                vi_phentsize=int.from_bytes(vi_bytes[42:44],"big")
                vi_phnum=int.from_bytes(vi_bytes[44:46],"big")
                require(vi_phentsize==32,"VI ELF program-header width changed")
                vi_palette_offset=None
                for index in range(vi_phnum):
                    p_type,p_offset,p_vaddr,_paddr,p_filesz,_memsz,_flags,_align=struct.unpack_from(
                        ">8I",vi_bytes,vi_phoff+index*vi_phentsize)
                    if p_type==1 and p_vaddr<=vi_palette_address and vi_palette_address+4<=p_vaddr+p_filesz:
                        vi_palette_offset=p_offset+(vi_palette_address-p_vaddr);break
                require(vi_palette_offset is not None and
                        vi_bytes[vi_palette_offset:vi_palette_offset+4]==bytes.fromhex("106010a0"),
                        "VI baseline palette identity changed")
                vi_wrong=bytearray(vi_bytes);vi_wrong[vi_palette_offset]=17
                vi_wrong_path=work/"vi-wrong-result.elf";vi_wrong_path.write_bytes(vi_wrong)
                vi_failure(["--vi",vi_wrong_path],1,VI_RAW_FAILURE)
                evidence.add("vi_wrong_result_refused")

            # Reassert all copied caller input and the actual compiled header/archive immediately before
            # each installed/relocated positive VI run, then require the digest of the independent derivation.
            fixture_identities();installed_identity()
            vi_output=run([executable,"--vi",caller/"vi.elf"],env)
            vi_match=VI_LINE.fullmatch(vi_output)
            require(vi_match is not None,"installed VI consumer semantic output missing or changed")
            require(vi_match.group(1)==check.expected_vi_digest(),
                    "installed VI consumer digest differs from the independent derivation")
            vi_digests[stage]=vi_match.group(1)
            evidence.add(stage+"_vi")

            if pad_on:
                pad_input = caller/"si.elf"
                pad_bytes = pad_input.read_bytes()
                require(len(pad_bytes) == PAD_SIZE and hashlib.sha256(pad_bytes).hexdigest() == expected_fixtures["si.elf"],
                        "pad fixture identity changed before the pad controls")

                def pad_failure(args, code, marker):
                    probe = command([executable, *args], env, separate_stderr=True)
                    require(probe.returncode == code and not probe.stdout and probe.stderr == marker+"\n",
                            "pad consumer control failed: expected status=%d stdout='' stderr=%r; got status=%d stdout=%r stderr=%r" %
                            (code, marker+"\n", probe.returncode, probe.stdout, probe.stderr))

                def pad_pass(path, partition):
                    fixture_identities(); installed_identity()
                    probe = command([executable, "--pad", path, partition], env, separate_stderr=True)
                    require(probe.returncode == 0 and not probe.stderr, "pad consumer run failed: %s\n%s" % (partition, probe.stderr))
                    parsed = pad_parse_line(probe.stdout)
                    require(parsed["partition"] == partition, "pad consumer partition changed")
                    counter_controls = pad_counter_controls(probe.stdout)
                    require(counter_controls == len(PAD_CONTROL_FIELDS), "pad single-field counter controls incomplete")
                    pad_proven.setdefault(stage, set()).update(
                        ("pad_reset_keeps_pads", "pad_refusal_matrix", "pad_tstart_control", "consumer_guest_time",
                         "pad_counter_controls"))
                    return {"fields": parsed["fields"], "bytes": parsed["bytes"], "fnv1a64": parsed["fnv1a64"],
                            "rumble_fnv1a64": parsed["rumble_fnv1a64"]}

                def pt_load_palette_offset(data):
                    phoff = int.from_bytes(data[28:32], "big")
                    require(int.from_bytes(data[42:44], "big") == 32, "pad ELF program-header width changed")
                    for index in range(int.from_bytes(data[44:46], "big")):
                        p_type, p_offset, p_vaddr, _pa, p_filesz, _ms, _fl, _al = struct.unpack_from(">8I", data, phoff+index*32)
                        if p_type == 1 and p_vaddr == 0x80004000: return p_offset
                    raise ValueError("pad palette segment missing")

                stage_runs = {}
                for run_name in PAD_STAGE_RUNS:
                    if run_name == "wrong":
                        fixture_identities(); installed_identity()
                        pad_failure(["--pad", pad_input, "wrong"], 1, PAD_WRONG_FAILURE)
                        pad_proven.setdefault(stage, set()).add("pad_wrong_split_refused")
                    elif run_name == "palette":
                        fixture_identities(); installed_identity()
                        flipped = bytearray(pad_bytes)
                        flipped[pt_load_palette_offset(pad_bytes)+3] ^= 1
                        palette_path = work/(stage+"-pad-palette.elf"); palette_path.write_bytes(flipped)
                        pad_failure(["--pad", palette_path, "nominal"], 1, PAD_RAW_FAILURE)
                        pad_proven.setdefault(stage, set()).add("pad_wrong_result_refused")
                    else:
                        stage_runs[run_name] = pad_pass(pad_input, run_name)
                    pad_counts.setdefault(stage, []).append(run_name)
                require(pad_counts[stage] == list(PAD_STAGE_RUNS), "pad stage run inventory changed")
                require(len({tuple(sorted(v.items())) for v in stage_runs.values()}) == 1,
                        "pad partitions disagree in the " + stage + " build")
                pad_proven.setdefault(stage, set()).add("pad_partition_replay")
                pad_digests[stage] = stage_runs["nominal"]
                note("initial_pad" if stage == "initial" else "relocated_pad")

                if stage == "initial":
                    for args in (["--pad"], ["--pad", pad_input], ["--pad", pad_input, "bogus"],
                                 ["--pad", pad_input, "nominal", "extra"]):
                        pad_failure(args, 2, "CONSUMER_INPUT_FAIL route=PAD reason=argument")
                    pad_failure(["--pad", work/"missing-pad.elf", "nominal"], 2, "CONSUMER_INPUT_FAIL route=PAD reason=open")
                    broken = bytearray(pad_bytes); broken[0] ^= 0xFF
                    broken_path = work/"pad-wrong-container.elf"; broken_path.write_bytes(broken)
                    pad_failure(["--pad", broken_path, "nominal"], 2, "CONSUMER_INPUT_FAIL route=PAD reason=load")
                    note("pad_input_refused")

                    pad_id_mutation = bytearray(pad_bytes); pad_id_mutation[-1] ^= 1
                    pad_input.write_bytes(pad_id_mutation)
                    refused = False
                    try:
                        fixture_identities()
                    except ValueError as error:
                        refused = str(error) == "copied fixture identity mismatch"
                    finally:
                        pad_input.write_bytes(pad_bytes)
                    require(refused, "pad fixture identity mutation was not specifically refused")
                    note("pad_fixture_identity_refused")

                    pad_bounded = work/"pad-reader-control.elf"
                    for length in (0, PAD_SIZE-1, PAD_SIZE, PAD_SIZE+1):
                        pad_bounded.write_bytes((pad_bytes+bytes(PAD_SIZE+1))[:length])
                        if length == PAD_SIZE:
                            require(pad_pass(pad_bounded, "nominal") == stage_runs["nominal"],
                                    "pad exact reader cap did not accept the admitted size")
                        else:
                            pad_failure(["--pad", pad_bounded, "nominal"], 2, "CONSUMER_INPUT_FAIL route=PAD reason=size")
                    note("pad_reader_bounds")

            if irq_on:
                irq_input = caller/"irq.elf"
                irq_bytes = irq_input.read_bytes()
                require(len(irq_bytes) == IRQ_SIZE and hashlib.sha256(irq_bytes).hexdigest() == expected_fixtures["irq.elf"],
                        "irq fixture identity changed before the irq controls")
                irq_literals = dict(check.irq_output_expected())

                def irq_failure(args, code, marker):
                    probe = command([executable, *args], env, separate_stderr=True)
                    require(probe.returncode == code and not probe.stdout and probe.stderr == marker+"\n",
                            "irq consumer control failed: expected status=%d stdout='' stderr=%r; got status=%d stdout=%r stderr=%r" %
                            (code, marker+"\n", probe.returncode, probe.stdout, probe.stderr))

                def irq_pass(path, partition):
                    fixture_identities(); installed_identity()
                    probe = command([executable, "--irq", path, partition], env, separate_stderr=True)
                    require(probe.returncode == 0 and not probe.stderr, "irq consumer run failed: %s\n%s" % (partition, probe.stderr))
                    fields = irq_parse_line(probe.stdout)
                    require(fields["partition"] == partition, "irq consumer partition word changed")
                    irq_reference.setdefault("fields", fields)
                    controls = irq_counter_controls(probe.stdout, irq_oracle, irq_reference["fields"], irq_literals, irq_end_state)
                    require(controls == len(fields) - 1, "irq single-field output controls incomplete")
                    irq_proven.setdefault(stage, set()).update(("irq_counter_control", "irq_wrong_profile_refused"))
                    return {"fields": fields["fields"], "bytes": fields["bytes"], "fnv1a64": fields["fnv1a64"],
                            "rumble_fnv1a64": fields["rumble_fnv1a64"]}

                def pt_load_offset(data, address, offset_in_segment=0):
                    phoff = int.from_bytes(data[28:32], "big")
                    require(int.from_bytes(data[42:44], "big") == 32, "irq ELF program-header width changed")
                    for index in range(int.from_bytes(data[44:46], "big")):
                        p_type, p_offset, p_vaddr, _pa, p_filesz, _ms, p_flags, _al = struct.unpack_from(">8I", data, phoff+index*32)
                        if p_type == 1 and p_vaddr == address: return p_offset
                    raise ValueError("irq segment missing")

                def isr_ack_offset(data):
                    # The ISR's display-interrupt acknowledgement is `li r12,0x1001` then `sth r12,0x2030(r11)` inside the
                    # executable segment at 0x80003100; the offset is found by parsing the ELF and searching that segment.
                    phoff = int.from_bytes(data[28:32], "big")
                    for index in range(int.from_bytes(data[44:46], "big")):
                        p_type, p_offset, p_vaddr, _pa, p_filesz, _ms, p_flags, _al = struct.unpack_from(">8I", data, phoff+index*32)
                        if p_type == 1 and p_flags & 1 and p_vaddr == 0x80003100:
                            text = data[p_offset:p_offset+p_filesz]
                            pair = bytes.fromhex("39801001b18b2030")
                            require(text.count(pair) == 1, "irq acknowledgement store identity changed")
                            return p_offset + text.index(pair)
                    raise ValueError("irq text segment missing")

                stage_runs = {}
                for run_name in IRQ_STAGE_RUNS:
                    fixture_identities(); installed_identity()
                    if run_name == "wrong":
                        irq_failure(["--irq", irq_input, "wrong"], 1, IRQ_WRONG_FAILURE)
                        irq_proven.setdefault(stage, set()).add("irq_wrong_split_refused")
                    elif run_name == "palette":
                        flipped = bytearray(irq_bytes)
                        flipped[pt_load_offset(irq_bytes, 0x80004000)+3] ^= 1
                        flipped_path = work/(stage+"-irq-palette.elf"); flipped_path.write_bytes(flipped)
                        irq_failure(["--irq", flipped_path, "nominal"], 1, IRQ_RAW_FAILURE)
                        irq_proven.setdefault(stage, set()).add("irq_raw_flip_refused")
                    elif run_name == "starved":
                        patched = bytearray(irq_bytes)
                        patched[isr_ack_offset(irq_bytes)+2] = 0x90  # li r12,0x9001: the status bit is written back set
                        patched_path = work/(stage+"-irq-starved.elf"); patched_path.write_bytes(patched)
                        irq_failure(["--irq", patched_path, "nominal"], 1, IRQ_STARVED_FAILURE)
                        irq_proven.setdefault(stage, set()).add("irq_starved_isr_guarded")
                    else:
                        stage_runs[run_name] = irq_pass(irq_input, run_name)
                    irq_counts.setdefault(stage, []).append(run_name)
                require(irq_counts[stage] == list(IRQ_STAGE_RUNS), "irq stage run inventory changed")
                require(len({tuple(sorted(v.items())) for v in stage_runs.values()}) == 1,
                        "irq partitions disagree in the " + stage + " build")
                irq_proven.setdefault(stage, set()).add("irq_partition_replay")
                irq_digests[stage] = stage_runs["nominal"]
                note("initial_irq" if stage == "initial" else "relocated_irq")

                if stage == "initial":
                    for args in (["--irq"], ["--irq", irq_input], ["--irq", irq_input, "bogus"],
                                 ["--irq", irq_input, "nominal", "extra"]):
                        irq_failure(args, 2, "CONSUMER_INPUT_FAIL route=IRQ reason=argument")
                    irq_failure(["--irq", work/"missing-irq.elf", "nominal"], 2, "CONSUMER_INPUT_FAIL route=IRQ reason=open")
                    broken = bytearray(irq_bytes); broken[0] ^= 0xFF
                    broken_path = work/"irq-wrong-container.elf"; broken_path.write_bytes(broken)
                    irq_failure(["--irq", broken_path, "nominal"], 2, "CONSUMER_INPUT_FAIL route=IRQ reason=load")

                    irq_id_mutation = bytearray(irq_bytes); irq_id_mutation[-1] ^= 1
                    irq_input.write_bytes(irq_id_mutation)
                    refused = False
                    try:
                        fixture_identities()
                    except ValueError as error:
                        refused = str(error) == "copied fixture identity mismatch"
                    finally:
                        irq_input.write_bytes(irq_bytes)
                    require(refused, "irq fixture identity mutation was not specifically refused")

                    irq_bounded = work/"irq-reader-control.elf"
                    for length in (0, IRQ_SIZE-1, IRQ_SIZE, IRQ_SIZE+1):
                        irq_bounded.write_bytes((irq_bytes+bytes(IRQ_SIZE+1))[:length])
                        if length == IRQ_SIZE:
                            require(irq_pass(irq_bounded, "nominal") == stage_runs["nominal"],
                                    "irq exact reader cap did not accept the admitted size")
                        else:
                            irq_failure(["--irq", irq_bounded, "nominal"], 2, "CONSUMER_INPUT_FAIL route=IRQ reason=size")
            if audio_on:
                installed_identity()
                audio_stages[stage] = audio_stage_proof(executable, caller / "ai.elf", expected_fixtures["ai.elf"],
                                                        work / ("audio-" + stage), env)
            evidence.add("ambient_conflict")
        metadata(prefix, [ROOT, build])
        consumer(prefix, work / "consumer-initial", "initial"); evidence.add("initial_consumer")
        relocated = work / "relocated"
        prefix.rename(relocated)
        require(not prefix.exists(), "old install prefix still exists")
        metadata(relocated, [ROOT, build, prefix])
        consumer(relocated, work / "consumer-relocated", "relocated"); evidence.add("relocated_consumer")
        rejected = configure(relocated, work / "consumer-wrong", conflict)
        require(rejected.returncode != 0 and "GC_PACKAGE_PREFIX_MISMATCH" in rejected.stdout,
                "wrong-prefix control did not reject specifically for identity")
        evidence.add("wrong_prefix_refused")
        if game_on:
            require(set(game_observations) == {"initial", "relocated"} and
                    game_observations["initial"] == game_expected_payload and
                    game_observations["relocated"] == game_expected_payload and
                    game_observations["initial"] == game_observations["relocated"],
                    "initial and relocated game outputs differ from the source oracle")
            require(set(game_controls) == {"initial", "relocated"} and
                    all(game_controls[prefix] == list(game_package_proof.CONTROL_EVIDENCE)
                        for prefix in ("initial", "relocated")),
                    "initial and relocated game controls are incomplete")
            for name in game_package_proof.CONTROL_EVIDENCE:
                note(name)
            note("game_output_identity")
        if gx_on:
            gx_output = game_gx_package_proof.build_receipt(gx_dol, gx_replay, gx_stages)
            note("game_gx_output_identity")
        require(surface_outputs.get("initial")==surface_outputs.get("relocated") and
                surface_outputs.get("initial")==check.expected_surface_pgm(),
                "initial/relocated surface output identity changed")
        evidence.add("surface_output_identity")
        require(vi_digests.get("initial")==vi_digests.get("relocated") and
                vi_digests.get("initial")==check.expected_vi_digest(),
                "initial/relocated VI output identity changed")
        evidence.add("vi_output_identity")
        if pad_on:
            require(set(pad_digests) == {"initial", "relocated"} and pad_digests["initial"] == pad_digests["relocated"] and
                    pad_digests["initial"] == check.si_pad_output_expected(),
                    "initial/relocated pad output differs from the independent derivation")
            note("pad_output_identity")
            # Each name below is noted only when its own assertion ran in BOTH stages (pad_proven): the pass-line
            # fields reset=1, refusals=PAD_REFUSALS, tstart=1 and guest_time_reads>=sets>=1 are parsed from the real
            # runs and compared to literals (pad_pass); the wrong split and the palette change failed with their exact
            # lines (pad_failure); the partitions agreed. The counters are the consumer's own report: they prove the
            # installed consumer printed them, not that an outside observer saw each refusal (docs/qualification.md).
            for name in ("pad_partition_replay", "pad_wrong_split_refused", "pad_wrong_result_refused",
                         "pad_reset_keeps_pads", "pad_refusal_matrix", "pad_tstart_control", "consumer_guest_time",
                         "pad_counter_controls"):
                require(all(name in pad_proven.get(st, ()) for st in ("initial", "relocated")),
                        "pad evidence %s was not established in both stages" % name)
                note(name)
        if irq_on:
            require(set(irq_digests) == {"initial", "relocated"} and irq_digests["initial"] == irq_digests["relocated"] and
                    irq_digests["initial"] == check.irq_output_expected(),
                    "initial/relocated irq output differs from the independent derivation")
            note("irq_output_identity")
            require(irq_digests["initial"] == pad_digests["initial"] and irq_digests["relocated"] == pad_digests["relocated"],
                    "irq digests differ from the pad digests of the same run")
            note("irq_cross_guest_equal")
            # Each name below is noted only when its own assertion ran in BOTH stages (irq_proven): the wrong split, the
            # raw flip and the byte-patched starved-ISR copy failed with their exact lines; the wrong-profile refusal and
            # the reset-read and size/NULL refusals are tokens of the real pass line (irq_parse_line); every counter of
            # every pass line equalled its oracle or cross-run value and a changed single field was rejected by name.
            # The counters are the consumer's own report (as for the v0.6 counters), not an outside observation.
            for name in ("irq_partition_replay", "irq_wrong_split_refused", "irq_raw_flip_refused",
                         "irq_wrong_profile_refused", "irq_starved_isr_guarded", "irq_counter_control"):
                require(all(name in irq_proven.get(st, ()) for st in ("initial", "relocated")),
                        "irq evidence %s was not established in both stages" % name)
                note(name)
        audio_receipt = audio_pcm = None
        if audio_on:
            audio_receipt, audio_pcm, audio_evidence = combined_audio_proof(audio_stages)
            evidence.update(audio_evidence)
        require(evidence == REQUIRED, "package evidence inventory incomplete")
        require(consumer_builds==2,"consumer build inventory changed")
        output_receipt={"path":"installed-surface.pgm","size":len(surface_outputs["initial"]),
                        "sha256":hashlib.sha256(surface_outputs["initial"]).hexdigest()}
        receipt = {"status": "passed", "evidence": sorted(evidence), "archive_sha256": archive_sha,
                   "header_sha256": header_sha, "fixture_sha256":expected_fixtures,
                   "producer_builds": 0, "consumer_builds": consumer_builds,
                   "surface_output":output_receipt,
                   "vi_output":{"fields":8,"bytes":2457600,"fnv1a64":vi_digests["initial"]}}
        if "pad_output" in check.si_requirements()["receipt_keys"]:
            receipt["pad_output"] = dict(pad_digests["initial"])
        if "irq_output" in check.si_requirements()["receipt_keys"]:
            receipt["irq_output"] = dict(irq_digests["initial"])
        if audio_on:
            receipt["audio_output"] = audio_receipt
        if gx_on:
            receipt["game_gx_output"] = gx_output
        if game_on:
            receipt["game_output"] = game_package_proof.build_game_output_receipt(
                game_expectations, game_observations, game_controls)
            game_publication_control(work / "game-publication-control", archive, receipt,
                                     surface_outputs["initial"], audio_pcm)
        if audio_on:
            audio_publication_control(work / "audio-publication-control", archive, receipt,
                                      surface_outputs["initial"], audio_pcm)
    publish_package_proof(build, receipt, surface_outputs["initial"], audio_pcm)
    print("PACKAGE_PROOF_PASS " + json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, default=ROOT / "build")
    args = parser.parse_args()
    try: package_proof(args.build_dir.resolve())
    except (ValueError, OSError, subprocess.TimeoutExpired, ET.ParseError, StopIteration) as exc:
        print("PACKAGE_PROOF_FAIL: " + str(exc), file=sys.stderr); raise SystemExit(1)
