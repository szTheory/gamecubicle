#!/usr/bin/env python3
"""Verify exact GX admission and run selected local integration evidence."""

import argparse
from contextlib import ExitStack, redirect_stdout
import io
import json
import math
import os
from pathlib import Path
import shlex
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import bounded_process
import build_game
import build_game_dol
import build_game_gx
import check_game_dol_admission
import game_gx_reference as reference
import game_gx_stage_reference as stage_reference
import game_history
import game_inputs
import game_reference
import materialize_game_replay
import probe_game_gx


ROOT = game_inputs.ROOT
ADMISSION = "fixtures/game-gx/admission.json"
SCHEMA = "gamecubicle.game-gx.admission.v1"
PRODUCER_COMMIT = "81d72b5363d35b172ae4bab295a3eacd32551496"
FREEZE_COMMIT = "af48da88965e026df39647841a439f8de36d47ad"
ROLES = (
    ("authored_source", build_game_gx.GX_GUEST),
    ("baseline_guest_rules", build_game_gx.ORIGINAL_GUEST),
    ("shared_startup", "fixtures/game-probe/start.s"),
    ("shared_linker", "fixtures/game-probe/link.ld"),
    ("authenticated_producer_recipe", build_game_gx.RECIPE),
    ("producer_driver", "tools/build_game_gx.py"),
    ("exact_producer_receipt", probe_game_gx.RECEIPT_PATH),
    ("local_rights", build_game_gx.RIGHTS),
    ("exact_elf", probe_game_gx.ELF_PATH),
    ("exact_dol", probe_game_gx.DOL_PATH),
    ("static_proof", probe_game_gx.REPORT_PATH),
    ("static_probe_and_controls", "tools/probe_game_gx.py"),
    ("converter", "tools/build_game_dol.py"),
    ("equivalent_dol_map", probe_game_gx.MAP_PATH),
    ("gfx_source_contract", reference.CONTRACT),
    ("source_only_reference_and_controls", reference.REFERENCE),
    ("source_only_freeze", reference.FREEZE),
    ("source_only_observations", reference.EXPECTED),
    ("historical_game_evidence", game_history.LEDGER),
    ("literal_tape", game_reference.TAPE_PATH),
    ("unchanged_state_contract", game_reference.CONTRACT_PATH),
    ("prior_dol_admission", game_history.DOL_ADMISSION),
    ("prior_elf_admission", game_history.ELF_ADMISSION),
    ("prior_source_freeze", game_history.FREEZE),
)
FOCUSED = {
    "tracer": ("boot_fifo_efb_xfb_vi", "legacy_fifo_refusal"),
    "protocol": ("fifo_fragment_and_fault", "primitive_and_copy_refusals", "copy_vi_order", "bounded_prefix"),
    "replay": ("literal_tape_and_partitions", "lifecycle_isolation", "profile_audio_inheritance",
               "stage_terminal_and_pcm", "stage_public_refusals"),
}
CASE_PASS = "GAME_GX_CASE_PASS "
GUEST_STOP = "GAME_GX_GUEST_STOP "
SEMANTIC_FAILURE = "GAME_GX_ASSERT "
FOCUSED_CONTROLS = {
    "protocol": (("wrong_fifo", "fifo_trace"), ("wrong_efb", "efb_pixels"), ("wrong_xfb", "xfb_ram"),
                 ("wrong_vi", "vi_latch"), ("wrong_bound", "copy_bound")),
    "replay": (("wrong_mailbox", "mailbox"), ("wrong_no_copy", "no_copy_or_stale_output"),
               ("wrong_stage_mailbox", "stage_mailbox"), ("wrong_stage_pcm", "stage_pcm"),
               ("wrong_stage_audio_timing", "stage_audio_timing")),
}
NATIVE_ARTIFACTS = (
    "gx_api", "libgamecubicle_alloc_test.a", "libgamecubicle.a", "generated/gx_fixture_generated.h",
    "CMakeCache.txt", "compile_commands.json", "CMakeFiles/gx_api.dir/link.txt", "ctest-results.xml",
)
COMPILE_TARGETS = (("gx_api", "gx_api.c"), ("gamecubicle_alloc_test", "machine.c"),
                   ("gamecubicle_alloc_test", "dol.c"), ("gamecubicle_alloc_test", "elf.c"))
SANITIZER_FLAGS = {"-fsanitize=address,undefined", "-fno-sanitize-recover=all"}


class AdmissionError(ValueError):
    pass


class HarnessError(ValueError):
    pass


def classify_process(code, output, mode):
    """Keep guest semantics distinct from process and evidence failures."""
    if code < 0:
        return "crash_or_signal"
    if not output.strip():
        return "missing_output"
    lines = output.splitlines()
    if any(line.startswith(SEMANTIC_FAILURE) for line in lines):
        return "semantic_mismatch"
    stops = [line[len(GUEST_STOP):].lower() for line in lines if line.startswith(GUEST_STOP)]
    if stops:
        joined = " ".join(stops)
        if "malformed" in joined:
            return "malformed_input"
        if "unsupported" in joined:
            return "unsupported_guest_form_or_service"
        if "no_progress" in joined or "budget" in joined:
            return "budget_or_no_progress"
        return "guest_stop"
    if code != 0:
        return "harness_error"
    expected = [CASE_PASS + case for case in FOCUSED[mode]]
    return "passed" if lines == expected else "missing_or_invalid_evidence"


def require(ok, reason):
    if not ok:
        raise AdmissionError(reason)


def validate_document(raw, expected):
    try:
        document = game_inputs.strict_json(raw)
    except game_inputs.InputError as error:
        raise AdmissionError(f"admission JSON: {error}") from error
    require(type(document) is dict and set(document) == set(expected), "admission document fields")
    require(type(document["entries"]) is list and len(document["entries"]) == len(expected["entries"]),
            "admission role roster size")
    for got, wanted in zip(document["entries"], expected["entries"]):
        require(type(got) is dict and got.get("role") == wanted["role"] and got.get("path") == wanted["path"],
                "admission role or path: " + wanted["role"])
        require(game_inputs.canonical_json(got) == game_inputs.canonical_json(wanted),
                "admission role identity: " + wanted["role"])
    require(raw == game_inputs.canonical_json(expected), "admission schema, scope, chronology or canonical encoding")
    return document


def expected_admission(root=ROOT):
    entries = [{"role": role, "path": path, **reference.digest(reference.read(path, root))}
               for role, path in ROLES]
    return {
        "schema": SCHEMA, "entries": entries,
        "route": {"profile": "homebrew-gx-audio-1", "profile_id": 6, "content_kind": "DOL",
                  "entry": 0x80003100, "evidence_class": "project-defined and hardware-unverified"},
        "scope": {"local_use": True, "redistribution": False, "publication": False,
                  "third_party_compatibility": False, "hardware_qualification": False},
        "chronology": {"static_producer_evidence_commit": PRODUCER_COMMIT, "source_freeze_commit": FREEZE_COMMIT,
                       "source_only_freeze_committed_before_native_observation": True},
    }


def crosscheck(contract, oracle, report):
    fifo = report["fifo"]
    require(fifo["trace_digest_sha256"] == oracle["all_trace_sha256"] and
            fifo["case_count"] == oracle["all_trace_case_count"], "source and emitted FIFO trace disagree")
    limits = contract["fifo"]
    require((fifo["address"], fifo["width_bytes"], fifo["max_stores_per_render"],
             fifo["max_commands_per_render"], fifo["vertex_bytes"]) ==
            (limits["address"], limits["access_bytes"], limits["render_max_bytes"],
             limits["render_max_commands"], limits["attributes"]["vertex_bytes"]),
            "source and emitted FIFO access or bounds disagree")
    require(report["no_cpu_xfb_stores"] is True and fifo["completion_poll_loads"] == 0 and
            report["runtime_execution_performed"] is False and report["hardware_accuracy_claim"] is False,
            "static XFB, polling or chronology scope disagrees")
    cadence, timing = contract["cadence"], report["timing"]
    require((cadence["ticks_per_retired"], cadence["boot_copy_bound_model_ticks"],
             cadence["poll_to_copy_bound_model_ticks"]) ==
            (timing["ticks_per_retired"], timing["boot_model_ticks_bound"], timing["sample_model_ticks_bound"])
            and timing["model_ticks_headroom"] > 0, "source and static cadence disagree")
    destination = next(item for item in oracle["copy_commands_hex"] if item.startswith("614b"))
    copy_address = int(destination[4:], 16) << 5
    require(copy_address == contract["copy"]["xfb_physical"] and
            report["objects"]["__game_xfb"] == {"address": contract["copy"]["xfb_virtual"],
                                                 "size_bytes": contract["copy"]["extent_bytes"]},
            "source and static copy destination disagree")


def _verified_inputs(root):
    build_game.verify_admission(root, verify_independent=False)
    check_game_dol_admission.check(root)
    with redirect_stdout(io.StringIO()):
        game_reference.check_dol_route(root)
    oracle = reference.check(root)
    contract = game_inputs.strict_json(reference.read(reference.CONTRACT, root))
    report = probe_game_gx.check(root)
    crosscheck(contract, oracle, report)
    return oracle


def preflight(root=ROOT):
    directory = "fixtures/game-gx"
    known = [Path(path).name for _, path in ROLES if Path(path).parent.as_posix() == directory]
    build_game._inventory_directory(root, directory, (*known, Path(ADMISSION).name))
    validate_document(reference.read(ADMISSION, root), expected_admission(root))
    return _verified_inputs(root)


def stage_preflight():
    stage_reference.check(ROOT)
    print("GAME_GX_STAGE_PREFLIGHT_PASS")


def freeze_admission():
    _verified_inputs(ROOT)
    data = game_inputs.canonical_json(expected_admission())
    game_inputs.write_new(ADMISSION, data)


def _c_bytes(name, raw):
    rows = ["    " + ", ".join(f"0x{byte:02x}" for byte in raw[offset:offset + 16]) + ","
            for offset in range(0, len(raw), 16)]
    return f"static const unsigned char {name}[] = {{\n" + "\n".join(rows) + "\n};\n"


def materialize_header(output):
    oracle = preflight()
    stage = game_inputs.strict_json(stage_reference.read(stage_reference.EXPECTED))
    render_oracle = stage
    chunks = [
        "/* Generated from the source-only GX freeze and separately admitted DOL. */",
        "#ifndef GAMECUBICLE_GAME_GX_FIXTURE_H",
        "#define GAMECUBICLE_GAME_GX_FIXTURE_H",
        "#include <stddef.h>",
        "#include <stdint.h>",
        "struct game_gx_field {",
        "    uint64_t latch_tick, field_serial;",
        "    uint32_t parity, flags, format, width, height, stride_bytes, required_bytes;",
        "};",
        "struct game_gx_render {",
        "    const char *name;",
        "    const unsigned char *fifo, *rgb, *xfb, *prior_xfb, *mailbox;",
        "    size_t fifo_size, commands;",
        "    struct game_gx_field field;",
        "    uint64_t input_tick, poll_tick;",
        "    uint32_t si_high, si_low, rdst_mask, buttons;",
        "    int stick_x;",
        "};",
        _c_bytes("game_gx_dol", reference.read(probe_game_gx.DOL_PATH)),
        _c_bytes("game_gx_before_first_copy", bytes(768)),
        _c_bytes("game_gx_fifo_setup", b"".join(bytes.fromhex(command) for command in oracle["prefix_commands_hex"])),
        _c_bytes("game_gx_fifo_copy", b"".join(bytes.fromhex(command) for command in oracle["copy_commands_hex"])),
    ]
    chunks.append(_c_bytes("game_gx_stage_pcm_be", bytes.fromhex(stage["audio"]["pcm_be_hex"])))
    chunks.append("struct game_gx_audio_segment { const char *name; uint64_t generation, serial_start, serial_end, first_tick; uint32_t source, numerator, period, frames; size_t pcm_offset; };")
    segments = []
    for segment in stage["capture"]["segments"]:
        segments.append("    {\"%s\", %d, %d, %d, %d, GC_AUDIO_SOURCE_PCM, %d, %d, %d, %d}," %
                        (segment["checkpoint"], segment["generation"], segment["serial_start"],
                         segment["serial_end"], segment["first_frame_tick"], segment["rate_numerator"],
                         stage["audio"]["ticks_per_frame"], segment["frame_count"], segment["serial_start"] * 4))
    chunks += ["static const struct game_gx_audio_segment game_gx_audio_segments[] = {", *segments, "};"]
    values = []
    for index, row in enumerate(render_oracle["renders"]):
        for field, kind in (("fifo_bytes_hex", "fifo"), ("efb_rgb_hex", "rgb"), ("xfb_yuyv_hex", "xfb")):
            chunks.append(_c_bytes(f"gx_{kind}_{index}", bytes.fromhex(row[field])))
        chunks.append(_c_bytes(f"gx_mailbox_{index}", bytes.fromhex(row["mailbox"]["be_hex"])))
        field = row["vi"]
        numbers = ", ".join(str(field[key]) for key in (
            "latch_tick", "field_serial", "parity", "flags", "format", "width", "height", "stride_bytes", "required_bytes"))
        si = row["si"] or {}
        event_data = [si.get(key, 0) for key in ("input_tick", "poll_tick", "high_word", "low_word", "rdst_mask")]
        event_data.extend((256 if si.get("a_pressed") else 0, si.get("stick_x", 0)))
        event = ", ".join(str(value) for value in event_data)
        prior = f"gx_xfb_{index - 1}" if index else "game_gx_before_first_copy"
        values.append(f'    {{"{row["name"]}", gx_fifo_{index}, gx_rgb_{index}, gx_xfb_{index}, {prior}, '
                      f'gx_mailbox_{index}, sizeof(gx_fifo_{index}), {row["fifo_command_count"]},\n'
                      f"     {{{numbers}}}, {event}}},")
    chunks += ["static const struct game_gx_render game_gx_renders[] = {", *values, "};", "#endif", ""]
    materialize_game_replay.publish(output, "\n".join(chunks).encode())


def _run(argv, timeout, root=ROOT):
    environment = {name: os.environ[name] for name in ("PATH", "HOME") if name in os.environ}
    environment["LC_ALL"] = "C"
    try:
        return bounded_process.run_tool(argv, root, environment, timeout=timeout, output_limit=65536)
    except subprocess.TimeoutExpired as exc:
        raise HarnessError("host subprocess timeout") from exc
    except (OSError, ValueError) as exc:
        raise HarnessError(f"host subprocess failure: {exc}") from exc


def receipt(code, output, mode):
    if code < 0:
        raise HarnessError("host subprocess signal")
    lines = output.splitlines()
    stops = [line[len(GUEST_STOP):] for line in lines if line.startswith(GUEST_STOP)]
    failures = [line[len(SEMANTIC_FAILURE):] for line in lines if line.startswith(SEMANTIC_FAILURE)]
    markers = [line[len(CASE_PASS):] for line in lines if line.startswith(CASE_PASS)]
    if stops:
        raise HarnessError("guest stop (" + classify_process(code, output, mode) + "): " + ", ".join(stops))
    if failures:
        raise HarnessError("semantic mismatch: " + ", ".join(failures))
    if code:
        raise HarnessError("host subprocess exit without classified guest result")
    if tuple(markers) != FOCUSED[mode] or len(lines) != len(markers):
        raise HarnessError("missing, duplicate, unordered or unclassified GX case marker")
    return {"mode": mode, "cases": markers}


def focused(mode):
    preflight()
    if mode == "replay":
        stage_preflight()
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="gamecubicle-gx-focused-", dir=build_game._private_temp_root()) as scratch:
        build = Path(scratch) / "build"
        commands = (
            ("configure", ["cmake", "-S", ROOT, "-B", build, "-DCMAKE_BUILD_TYPE=Release"], 90),
            ("build target", ["cmake", "--build", build, "--target", "gx_api", "--parallel", "2"], 180),
        )
        for stage, argv, timeout in commands:
            code, output = _run(argv, timeout)
            if code != 0:
                raise HarnessError(f"focused GX {stage} failed\n" + output[-5000:])
        result = receipt(*_run([build / "gx_api", mode], 90), mode)
        controls = []
        for control, marker in FOCUSED_CONTROLS.get(mode, ()):
            code, output = _run([build / "gx_api", control], 30)
            controls.append(controlled_failure(control, marker, code, output))
        if controls:
            result["controls"] = controls
    result["elapsed_seconds"] = round(time.monotonic() - started, 6)
    print("GAME_GX_FOCUSED_PASS " + json.dumps(result, separators=(",", ":"), sort_keys=True))


def controlled_failure(control, expected, code, output):
    if code != 1 or output.splitlines() != [SEMANTIC_FAILURE + expected]:
        raise HarnessError(f"{control} did not reach semantic failure {expected}\n" + output[-2000:])
    return control


def native_cases(output, elapsed, timeout):
    expected = [case for group in FOCUSED.values() for case in group]
    require(type(elapsed) in (float, int) and math.isfinite(elapsed) and 0 < elapsed <= timeout,
            "GX native timing outside registered bound")
    require(output.splitlines() == [CASE_PASS + case for case in expected], "GX native case inventory or marker")
    return expected


def instrumentation(commands, link_text, sanitizers):
    require(type(commands) is list and type(sanitizers) is bool, "GX compile/link evidence shape")
    rows = {}
    for target, filename in COMPILE_TARGETS:
        matches = [row for row in commands if type(row) is dict and type(row.get("file")) is str and
                   type(row.get("command")) is str and Path(row["file"]).name == filename and
                   f"CMakeFiles/{target}.dir/" in row["command"]]
        require(len(matches) == 1, f"GX compile evidence absent or ambiguous: {target}/{filename}")
        flags = set(shlex.split(matches[0]["command"]))
        require({"-DNDEBUG", "-DGC_TEST_ALLOCATIONS=1", "-std=c17"} <= flags,
                f"GX Release private compile scope: {target}/{filename}")
        require((SANITIZER_FLAGS <= flags if sanitizers else not flags & SANITIZER_FLAGS),
                f"GX compile instrumentation: {target}/{filename}")
        rows[f"{target}/{filename}"] = sorted(flags & SANITIZER_FLAGS)
    linker_flags = shlex.split(link_text)
    require(any(Path(argument).name == "libgamecubicle_alloc_test.a" for argument in linker_flags),
            "GX test link to private archive missing")
    flags = set(linker_flags) & SANITIZER_FLAGS
    require(flags == (SANITIZER_FLAGS if sanitizers else set()), "GX link sanitizer instrumentation")
    return {"compile": rows, "link": sorted(flags), "uses_private_archive": True}


def actual_native_report(build, sanitizers, case, source_paths, timeout):
    import check
    require(case.get("name") == "gx_api" and all(case.find(tag) is None for tag in ("failure", "error", "skipped")),
            "missing successful GX CTest execution")
    elapsed = float(case.get("time", "nan"))
    names = native_cases(case.findtext("system-out", ""), elapsed, timeout)
    compile_data = game_inputs.strict_json(reference.read("compile_commands.json", build))
    link_data = reference.read("CMakeFiles/gx_api.dir/link.txt", build).decode("utf-8")
    cache = reference.read("CMakeCache.txt", build).decode("utf-8")
    wanted = "ON" if sanitizers else "OFF"
    require(f"GAMECUBICLE_SANITIZERS:BOOL={wanted}" in cache.splitlines() and
            "CMAKE_BUILD_TYPE:STRING=Release" in cache.splitlines(), "GX build mode")
    return {"schema": "gamecubicle.game-gx.native.v1", "cases": names, "ctest_seconds": elapsed,
            "ctest_timeout_seconds": timeout, "sanitizers": sanitizers,
            "instrumentation": instrumentation(compile_data, link_data, sanitizers),
            "sources_sha256": {name: check.digest_regular_bounded(ROOT / name) for name in source_paths},
            "artifacts_sha256": {name: check.digest_regular_bounded(build / name) for name in NATIVE_ARTIFACTS}}


def _expected_controls():
    return {mode: {"exit": 1, "expected_marker": SEMANTIC_FAILURE + marker, "timed_out": False, "timeout_seconds": 30}
            for group in FOCUSED_CONTROLS.values() for mode, marker in group}


def run_canonical_controls(executable):
    records = {}
    for group in FOCUSED_CONTROLS.values():
        for control, marker in group:
            code, output = _run([executable, control], 30)
            controlled_failure(control, marker, code, output)
            records[control] = {"exit": code, "expected_marker": output.strip(), "timed_out": False, "timeout_seconds": 30}
    return records


def validate_native_receipt(record, current):
    require(type(record) is dict and "controls" in record, "GX lane receipt or control inventory missing")
    require(game_inputs.canonical_json(record["controls"]) == game_inputs.canonical_json(_expected_controls()),
            "GX standalone control evidence changed")
    actual = {key: value for key, value in record.items() if key != "controls"}
    require(game_inputs.canonical_json(actual) == game_inputs.canonical_json(current),
            "GX lane receipt stale source/artifact, wrong instrumentation or incorrect cases")


def verify_receipts(normal, sanitizer):
    import check
    for build, sanitizers in ((normal, False), (sanitizer, True)):
        build = build.resolve(strict=True)
        report = game_inputs.strict_json(reference.read("check-report.json", build))
        require(report.get("status") == "passed" and report.get("sanitizers") is sanitizers and
                report.get("game_producer_build_invocations") == 0 and
                check.GAME_GX_STAGE in report.get("si_stages_landed", ()), "canonical GX lane provenance")
        root = ET.fromstring(reference.read("ctest-results.xml", build))
        cases = root.findall(".//testcase")
        require(len(cases) == len(check.CTEST_REQUIRED) and {case.get("name") for case in cases} == check.CTEST_REQUIRED and
                all(case.find(tag) is None for case in cases for tag in ("failure", "error", "skipped")),
                "canonical CTest case inventory or execution missing")
        case = next(case for case in cases if case.get("name") == "gx_api")
        current = actual_native_report(build, sanitizers, case, check.GAME_GX_SOURCES, check.GAME_GX_CTEST_TIMEOUT)
        validate_native_receipt(report.get("game_gx_api"), current)
        timings = report.get("timings", {})
        for key in ("game_gx_api_seconds", "game_gx_controls_seconds", "package_seconds", "total_seconds"):
            value = timings.get(key)
            require(type(value) in (float, int) and math.isfinite(value) and value > 0, "GX lane timing: " + key)
        require(timings["game_gx_api_seconds"] == current["ctest_seconds"], "GX lane timing differs from JUnit")
        if sanitizers:
            require(report.get("package") ==
                    {"status": "not_applicable_development", "consumer_builds": 0, "producer_builds": 0},
                    "sanitizer package boundary")
        else:
            package = game_inputs.strict_json(reference.read("package-proof.json", build))
            require(game_inputs.canonical_json(package) == game_inputs.canonical_json(report.get("package")),
                    "GX normal package receipt differs from executed report")
            check.validate_package_receipt(package, build)
            evidence = game_inputs.strict_json(reference.read("producer-evidence.json", build))
            check.validate_producer_evidence(evidence, check.producer_evidence(build))
    print("GAME_GX_RECEIPTS_PASS normal=true address_undefined=true prefixes=initial,relocated")


class AdmissionControls(unittest.TestCase):
    def test_duplicate_role_refused(self):
        expected = {"schema": SCHEMA, "entries": [{"role": "authored_source", "path": build_game_gx.GX_GUEST}]}
        raw = json.dumps({"schema": expected["schema"], "entries": expected["entries"] * 2}).encode()
        with self.assertRaisesRegex(AdmissionError, "admission role"):
            validate_document(raw, expected)

    def test_offline_and_read_only(self):
        def forbidden(*_args, **_kwargs):
            self.fail("offline preflight attempted a process, network access, or write")
        real_open = os.open
        def read_only(path, flags, *args, **kwargs):
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                forbidden()
            return real_open(path, flags, *args, **kwargs)
        with ExitStack() as mocks:
            mocks.enter_context(mock.patch.object(subprocess, "Popen", forbidden))
            mocks.enter_context(mock.patch.object(socket, "socket", forbidden))
            mocks.enter_context(mock.patch.object(os, "open", read_only))
            mocks.enter_context(mock.patch.object(Path, "write_bytes", forbidden))
            mocks.enter_context(mock.patch.object(game_inputs, "write_new", forbidden))
            self.assertEqual(preflight()["public_checkpoints"], ["boot", "return_one"])

    def test_noncanonical_identity_and_permission_refused(self):
        expected = expected_admission()
        raw = game_inputs.canonical_json(expected)
        for marker, edited in (
                ("admission JSON", raw.replace(b'"entries":', b'"entries":[],"entries":', 1)),
                ("admission role identity", raw.replace(expected["entries"][0]["sha256"].encode(), b"0" * 64, 1)),
                ("canonical encoding", raw + b"\n"),
                ("scope", raw.replace(b'"redistribution":false', b'"redistribution":true', 1))):
            with self.subTest(marker=marker):
                with self.assertRaisesRegex(AdmissionError, marker):
                    validate_document(edited, expected)

    def test_tape_or_freeze_changed_and_linked_path(self):
        for path in (game_reference.TAPE_PATH, reference.FREEZE, probe_game_gx.DOL_PATH):
            with self.subTest(path=path), tempfile.TemporaryDirectory(
                    prefix="gamecubicle-gx-admit-", dir=build_game._private_temp_root()) as scratch:
                root = Path(scratch)
                for source in [name for _, name in ROLES] + [ADMISSION]:
                    target = root / source
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if source == path and source == probe_game_gx.DOL_PATH:
                        target.symlink_to(ROOT / path)
                    else:
                        target.write_bytes(reference.read(source) + (b"\n" if source == path else b""))
                if path == probe_game_gx.DOL_PATH:
                    with self.assertRaisesRegex((AdmissionError, ValueError), "regular|unsafe|linked"):
                        preflight(root)
                else:
                    with self.assertRaisesRegex(AdmissionError, "admission role identity"):
                        preflight(root)

    def test_crosscheck_requires_exact_copy_and_bytes(self):
        contract = game_inputs.strict_json(reference.read(reference.CONTRACT))
        oracle = game_inputs.strict_json(reference.read(reference.EXPECTED))
        report = game_inputs.strict_json(reference.read(probe_game_gx.REPORT_PATH))
        crosscheck(contract, oracle, report)
        command = next(index for index, value in enumerate(oracle["copy_commands_hex"]) if value.startswith("614b"))
        oracle["copy_commands_hex"][command] = "614b000881"
        with self.assertRaisesRegex(AdmissionError, "copy destination"):
            crosscheck(contract, oracle, report)
        oracle["all_trace_sha256"] = "0" * 64
        with self.assertRaisesRegex(AdmissionError, "FIFO trace"):
            crosscheck(contract, oracle, report)


class HarnessControls(unittest.TestCase):
    def test_process_result_classes_stay_distinct(self):
        cases = (
            (1, SEMANTIC_FAILURE + "stage_pcm\n", "semantic_mismatch"),
            (1, GUEST_STOP + "malformed_content\n", "malformed_input"),
            (1, GUEST_STOP + "unsupported_service\n", "unsupported_guest_form_or_service"),
            (1, GUEST_STOP + "no_progress\n", "budget_or_no_progress"),
            (-11, "", "crash_or_signal"), (0, "", "missing_output"),
            (1, "unclassified\n", "harness_error"),
        )
        for code, output, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(classify_process(code, output, "replay"), expected)

    def test_exact_marker_inventory(self):
        positive = "\n".join(CASE_PASS + case for case in FOCUSED["tracer"]) + "\n"
        self.assertEqual(receipt(0, positive, "tracer")["cases"], list(FOCUSED["tracer"]))
        for code, output, expected in (
                (0, "", "marker"), (0, positive + positive, "marker"),
                (0, positive + "unexpected diagnostic\n", "marker"),
                (1, "", "host subprocess exit"), (-11, positive, "host subprocess signal"),
                (2, GUEST_STOP + "no_progress", "guest stop"),
                (2, SEMANTIC_FAILURE + "xfb_byte", "semantic mismatch")):
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(HarnessError, expected):
                    receipt(code, output, "tracer")

    def test_host_timeout_remains_separate(self):
        with mock.patch.object(bounded_process, "run_tool",
                               side_effect=subprocess.TimeoutExpired(["mock"], 1)):
            with self.assertRaisesRegex(HarnessError, "host subprocess timeout"):
                _run(["mock"], 1)

    def test_expected_failure_is_semantic(self):
        self.assertEqual(controlled_failure("wrong_fifo", "fifo_trace", 1, SEMANTIC_FAILURE + "fifo_trace\n"),
                         "wrong_fifo")
        for code, output in ((-11, ""), (1, GUEST_STOP + "memory_fault"),
                             (1, SEMANTIC_FAILURE + "vi_latch"), (0, "")):
            with self.assertRaisesRegex(HarnessError, "did not reach semantic failure"):
                controlled_failure("wrong_fifo", "fifo_trace", code, output)

    def test_native_receipt_refuses_fabricated_evidence(self):
        good_output = "\n".join(CASE_PASS + name for names in FOCUSED.values() for name in names)
        names = native_cases(good_output, .2, 30)
        for bad_output, elapsed in (("", .2), (good_output + "\nunknown", .2), (good_output, 31), (good_output, True)):
            with self.assertRaisesRegex(AdmissionError, "timing|inventory"):
                native_cases(bad_output, elapsed, 30)
        commands = [{"file": filename, "command": f"cc -DNDEBUG -std=c17 -DGC_TEST_ALLOCATIONS=1 "
                     f"-fsanitize=address,undefined -fno-sanitize-recover=all -o CMakeFiles/{target}.dir/x.o"}
                    for target, filename in COMPILE_TARGETS]
        link = "cc -fsanitize=address,undefined -fno-sanitize-recover=all libgamecubicle_alloc_test.a"
        real_shape = instrumentation(commands, link, True)
        for changed, link_text in ((commands[:-1], link), (commands, "cc libgamecubicle_alloc_test.a"),
                                   (commands, link.replace("libgamecubicle_alloc_test.a", "libgamecubicle.a"))):
            with self.assertRaisesRegex(AdmissionError, "compile evidence|sanitizer instrumentation|private archive"):
                instrumentation(changed, link_text, True)
        current = {"cases": names, "sources_sha256": {"src/gx.h": "ab"}, "artifacts_sha256": {"gx_api": "cd"},
                   "instrumentation": real_shape}
        proof = {**current, "controls": _expected_controls()}
        validate_native_receipt(proof, current)
        for stale in ({"sources_sha256": {}}, {"artifacts_sha256": {"gx_api": "0"}},
                      {"cases": names[:-1]}, {"controls": {}}, {"instrumentation": False}):
            with self.assertRaisesRegex(AdmissionError, "stale|control evidence"):
                validate_native_receipt(proof | stale, current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--stage-preflight", action="store_true")
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--check-harness", action="store_true")
    mode.add_argument("--freeze-admission", action="store_true")
    mode.add_argument("--out-header", type=Path)
    mode.add_argument("--focused", choices=tuple(FOCUSED))
    mode.add_argument("--verify-receipts", action="store_true")
    parser.add_argument("--normal", type=Path)
    parser.add_argument("--sanitizer", type=Path)
    args = parser.parse_args()
    if args.verify_receipts and (args.normal is None or args.sanitizer is None):
        parser.error("--verify-receipts requires both --normal and --sanitizer")
    if not args.verify_receipts and (args.normal is not None or args.sanitizer is not None):
        parser.error("lane paths are accepted only for receipt verification")
    try:
        if args.self_test or args.check_harness:
            test_type = AdmissionControls if args.self_test else HarnessControls
            result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(test_type))
            if not result.wasSuccessful():
                return 1
            print("GAME_GX_ADMISSION_CONTROLS_PASS" if args.self_test else "GAME_GX_HARNESS_PASS")
        elif args.out_header:
            materialize_header(args.out_header)
        elif args.focused:
            focused(args.focused)
        elif args.verify_receipts:
            verify_receipts(args.normal, args.sanitizer)
        elif args.stage_preflight:
            stage_preflight()
        else:
            if args.freeze_admission:
                freeze_admission()
            oracle = preflight()
            print(f"GAME_GX_PREFLIGHT_PASS roles={len(ROLES)} renders={len(oracle['renders'])} local_only=true")
    except (ValueError, OSError, build_game_dol.Refusal, ET.ParseError) as error:
        parser.exit(1, f"GAME_GX_REFUSED: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
