#!/usr/bin/env python3
"""Original fixture generation and bounded, fail-closed local verification.

Literal source: thirteen independently documented PowerPC instruction words.
No decoder or interpreter code is imported to derive the expected guest result.

Phase 16 batched enrollment (one edit of this file, one reviewed admission). The canonical inventories are exact sets, so
the SI stages of Phases 16 to 18 are enrolled as marker-gated data in SI_STAGES: a stage is landed if and only if its
marker file exists in the tree. Landed stages add their CTest names, case inventories, exit-42 controls, reference
checks, private symbols, evidence sources and artifacts, document headings and phrases, package names, receipt keys and
tool hooks to the base sets through generic helpers. Rules: a landed stage whose required stage is not landed raises
"SI stage order", and a landed stage with a listed evidence source missing raises "SI stage incomplete". Stages 17, 18,
18g and 18m are inert data until their marker exists; the table keeps the 18g row even if the SEAM-02 outcome moves
the guest to v0.7 (it then becomes v0.7 data). Phase 17 and 18 rows and the DEBT-01 gate items (the libfuturo-fit
phrase gate, the probe self-test enrollment and the consumer_guest_time package name) are pre-enrolled data only:
DEBT-01 is closed and verified in Phase 18. Known weakness: deleting a marker file silently drops that stage.
Mitigation: 16-BASELINE.md pins the expected landed-stage set per phase close and each phase close compares it with
the receipt key si_stages_landed. A later change of any name here is a new reviewed admission.
"""
import argparse
import copy
import hashlib
import json
import os
import platform
import re
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import shutil
import shlex
import importlib.util
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_dol
import build_compiled
import build_surface
import build_vi

BASE_CTEST_REQUIRED = {"native_api", "homebrew_api", "allocation_api", "harness_controls", "compiled_api",
                  "compiled_controls", "surface_api", "surface_controls", "forms_api", "time_mmio_api", "video_api"}
BASE_PACKAGE_REQUIRED = {"initial_consumer", "relocated_consumer", "archive_identity", "compiled_header_identity",
    "ambient_conflict", "wrong_prefix_refused", "no_producer_paths", "private_controls_excluded",
    "initial_dol", "initial_elf", "relocated_dol", "relocated_elf", "dol_fixture_identity", "elf_fixture_identity",
    "missing_dol_refused", "missing_elf_refused", "wrong_dol_refused", "wrong_elf_refused",
    "initial_compiled", "relocated_compiled", "compiled_fixture_identity", "missing_compiled_argument_refused",
    "missing_compiled_refused", "wrong_compiled_refused", "compiled_reader_bounds", "compiled_wrong_result_refused",
    "surface_native_inventory", "surface_control_inventory", "surface_offline_generation",
    "initial_surface", "relocated_surface", "surface_fixture_identity", "surface_output_identity",
    "surface_input_refused", "surface_reader_bounds", "surface_wrong_result_refused",
    "surface_output_error_refused", "surface_existing_output_preserved",
    "surface_fixture_identity_refused",
    "vi_native_inventory", "vi_offline_generation", "initial_vi", "relocated_vi", "vi_fixture_identity",
    "vi_output_identity", "vi_input_refused", "vi_reader_bounds", "vi_wrong_result_refused",
    "vi_fixture_identity_refused"}


ROOT = Path(__file__).resolve().parents[1]
WORDS = (0x3CA00001, 0x60A50800, 0x38600005, 0x38800000, 0x7C841A14,
         0x3863FFFF, 0x2C030000, 0x4082FFF4, 0x90850000, 0x80C50000,
         0x90C50004, 0x48000008, 0x38E00063)
REQUIRED = {"original_sum", "unsupported_first", "lifecycle_copy_reset", "budget_edges",
            "split_repeatability", "inspection_edges", "arithmetic_branch_edges", "memory_fault_edges",
            "load_transaction", "capability_refusal", "machine_isolation", "bounded_generated_inputs"}
HOMEBREW_REQUIRED = {"dol_semantics", "profile_contract", "dol_file_bounds", "dol_guest_ranges",
                     "dol_overlaps", "dol_entry", "dol_empty_slots", "dol_copy_reset",
                     "dol_refusal_state", "profile_isolation", "elf_semantics", "elf_identity_tables",
                     "elf_segments", "elf_metadata", "elf_entry", "homebrew_cross_format",
                     "homebrew_fault_refusal", "homebrew_campaign"}
ALLOCATION_REQUIRED = {"alloc_constructor", "alloc_replacement", "alloc_reset_inspection", "alloc_isolation",
                       "alloc_ex_constructor", "alloc_ex_lifecycle", "private_time_wrap", "private_vi_stream"}
FORMS_REQUIRED = {"forms_byte_half_loads", "forms_byte_half_stores", "forms_update_indexed", "forms_logical",
                  "forms_arithmetic", "forms_compare_record", "forms_barriers", "forms_memory_edges",
                  "forms_memory_refusals", "forms_nonmemory_refusals", "forms_synthetic_refused",
                  "forms_time_base_refused"}
FORMS_WRONG_RESULT = "EXPECTED_FORMS_WRONG_RESULT observed=0x00008001 expected=0xffff8001"
FORMS_REFERENCE = ROOT / "tools/forms_reference.py"
FORMS_REFERENCE_C_FILE = ROOT / "tests/forms_api.c"
FORMS_REFERENCE_CHECK = re.compile(r"FORMS_REF_PASS vectors=([1-9][0-9]*) tags=([1-9][0-9]*)")
FORMS_REFERENCE_SELF_TEST = re.compile(r"FORMS_REF_SELFTEST_PASS cases=([1-9][0-9]*) known_answers=([1-9][0-9]*)")
TIME_MMIO_REQUIRED = {"time_profile_caps", "time_options_contract", "time_guest_time", "time_base_vectors",
                      "time_base_refusals", "time_base_split", "window_alias_matrix", "window_fault_postconditions",
                      "mmio_width_matrix", "flat_profile_unchanged", "vi_register_table", "vi_timing_closed_form",
                      "vi_split_invariance", "vi_one_deadline", "vi_misprogramming", "mmio_stream_fuzz"}
TIME_WRONG_RESULT = "EXPECTED_TIME_WRONG_RESULT observed=3000 expected=2000"
TIME_REFERENCE = ROOT / "tools/time_reference.py"
TIME_REFERENCE_C_FILE = ROOT / "tests/time_mmio_api.c"
TIME_REFERENCE_CHECK = re.compile(r"TIME_REF_PASS vectors=([1-9][0-9]*) tags=([1-9][0-9]*)")
TIME_REFERENCE_SELF_TEST = re.compile(r"TIME_REF_SELFTEST_PASS cases=([1-9][0-9]*) known_answers=([1-9][0-9]*)")
VIDEO_REQUIRED = {"video_layout_caps", "video_arg_order", "video_lifecycle", "video_geometry",
                  "video_blank_matrix", "video_poff_rule", "video_extent_edges", "video_latch_timing",
                  "video_guest_oracle", "video_split_invariance", "video_controls", "video_stream_fuzz"}
VIDEO_WRONG_RESULT = "EXPECTED_VIDEO_WRONG_RESULT observed=307200 expected=307201"
VIDEO_WRONG_BUFFER = "EXPECTED_VIDEO_WRONG_BUFFER serial=3 offset=0 observed=18 expected=16"
VIDEO_WRONG_BYTE = "EXPECTED_VIDEO_WRONG_BYTE serial=1 offset=76800 observed=80 expected=81"
VIDEO_REFERENCE = ROOT / "tools/video_reference.py"
VIDEO_REFERENCE_C_FILE = ROOT / "tests/video_api.c"
VIDEO_REFERENCE_CHECK = re.compile(r"VID_REF_PASS vectors=([1-9][0-9]*) tags=([1-9][0-9]*)")
VIDEO_REFERENCE_SELF_TEST = re.compile(r"VID_REF_SELFTEST_PASS cases=([1-9][0-9]*) known_answers=([1-9][0-9]*)")
VI_TOOL = ROOT / "tools/build_vi.py"
VI_SELF_TEST = re.compile(r"VI_SELFTEST_PASS cases=([1-9][0-9]*)")
VI_SELF_TEST_CASES = 25
VIDEO_PHRASES = ("field-end snapshot, not tear-accurate", "no color conversion", "XFB scanout, not GX/EFB",
                 "no calibrated color", "no hardware timing", "no interrupts, audio or PAL")
ADMISSION = ROOT / "fixtures/original-sum.json"
ORACLE = "Independent arithmetic: 5+4+3+2+1=15; 4 setup + 5*4 loop + 3 memory + 1 branch=28. Decoy/completion do not retire. See docs/synthetic-profile.md."
RIGHTS = {"instruction_source": "Original project-authored literal instruction sequence",
          "generator": "Original project-authored Python standard-library generator",
          "expectations": "Original arithmetic/path derivation independent of the decoder",
          "bytes": "Generated solely from the original literal words",
          "assets_and_dependencies": "No external assets, firmware, games, SDK or guest runtime",
          "distribution": "No project license or redistribution grant selected; admitted for local project validation"}
COMMANDS = {"generate": "python3 tools/check.py --build-dir build --generate",
            "check": "python3 tools/check.py --build-dir build --check-provenance"}
REGRESSION_COMMAND = "python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers"


SI_REQUIRED = {"si_profile_caps", "si_region_seam", "si_register_table", "si_width_matrix",
               "si_fault_postconditions", "si_status_w1c"}
SI_TRANSFER_REQUIRED = {"si_command_vectors", "si_refusals", "si_disconnected", "si_lock_rdst",
                        "si_tstart_sync", "si_stream_fuzz"}
PAD_REQUIRED = {"pad_set_contract", "pad_set_refusals", "pad_port_isolation", "poll_schedule_nominal",
                "poll_schedule_reprogrammed", "poll_short_field_clamp", "poll_sampling_rule",
                "poll_split_invariance", "poll_wrong_split", "pad_output_motor", "pad_output_refusals",
                "pad_lifecycle", "pad_alloc_counts"}
SI_GUEST_REQUIRED = {"si_guest_layout", "si_guest_tape_neutral", "si_guest_tape_corners",
                     "si_guest_tape_trigger_click", "si_guest_tape_buttons", "si_guest_tape_four_ports",
                     "si_guest_tape_disconnect", "si_guest_rumble", "si_guest_split_invariance",
                     "si_guest_controls"}
SI_MUTANT_REQUIRED = {"unmutated_control", "latch_point", "ge_vs_gt", "port_stride", "stick_xy_swap",
                      "trigger_vs_click", "rumble_polarity", "write1_clear", "region_fall_through"}
SI_PAD_PACKAGE = ("initial_pad", "relocated_pad", "pad_native_inventory", "pad_offline_generation",
                  "pad_fixture_identity", "pad_output_identity", "pad_input_refused", "pad_reader_bounds",
                  "pad_wrong_result_refused", "pad_fixture_identity_refused", "pad_reset_keeps_pads",
                  "pad_partition_replay", "pad_wrong_split_refused", "pad_refusal_matrix", "pad_tstart_control")
SI_PHRASES = ("spec-derived, hardware-unverified", "rule-following, not hardware accuracy",
              "no SI interrupt delivery", "no libogc or retail compatibility claim")
SI_PROFILE_DOC = "docs/homebrew-si-profile.md"
SI_PROFILE_HEADINGS = ("Scope and non-claims", "Register file", "Standard-pad commands",
                       "Transfers, status and the read lock", "Oracle and independence",
                       "Project-defined choices and conflicts", "Verification inventory", "Sources")
SI_HEADER = "include/gamecubicle/gamecubicle.h"
SI_REFERENCE = ROOT / "tools/si_reference.py"
SI_REFERENCE_CHECK = re.compile(r"SI_REF_PASS vectors=([1-9][0-9]*) tags=([1-9][0-9]*)")
SI_REFERENCE_SELF_TEST = re.compile(r"SI_REF_SELFTEST_PASS cases=([1-9][0-9]*) known_answers=([1-9][0-9]*)")
SI_REFERENCE_DOC = re.compile(r"SI_REF_DOC_PASS conflicts=([1-9][0-9]*)")
SI_PROBE = ROOT / "tools/probe_si.py"
SI_PROBE_CHECK = re.compile(r"PROBE_SI_CHECK_PASS (\{.*\})")
SI_PROBE_SELF_TEST = re.compile(r"PROBE_SI_SELFTEST_PASS cases=([1-9][0-9]*)")
SI_MUTANTS_LINE = re.compile(r"SI_MUTANTS_PASS (\{.*\})")
SI_BUILD_SELF_TEST = re.compile(r"SI_BUILD_SELFTEST_PASS cases=([1-9][0-9]*)")
SI_PROOF_LINE = re.compile(r"SI_PROOF_PASS (\{.*\})")
SI_STAGE_PIN = "fixtures/si-stages.txt"
SI_GATE_DECISION = ".planning/milestones/v0.6-phases/16-probe-device-seam-and-si-register-file/16-GATE-DECISION.md"
SI_VERDICTS = {"within-cut": "within-cut", "constrained-reprobed": "within-cut", "moved-to-v0.7": "over-cut"}
# Load-bearing evidence sources that exist from Phase 16 on, whatever stage has landed.
SI_BASE_SOURCES = ("tools/probe_si.py", "tools/si_reference.py", "fixtures/si-probe/probe-report.json",
                   "fixtures/si-probe/si_guest.c", "fixtures/si-probe/probe.elf", SI_STAGE_PIN,
                   "docs/homebrew-si-profile.md")


def si_stage(id, marker, requires=None, ctest=(), inventories=None, exit42=(), reference=(),
             private_symbols=(), sources=(), artifacts=(), docs=None, phrases=None, package=(),
             receipt_keys=(), fixture_products=(), hooks=(), mutants=None):
    return {"id": id, "marker": marker, "requires": requires, "ctest": tuple(ctest),
            "inventories": dict(inventories or {}), "exit42": tuple(exit42), "reference": tuple(reference),
            "private_symbols": tuple(private_symbols), "sources": tuple(sources), "artifacts": tuple(artifacts),
            "docs": dict(docs or {}), "phrases": dict(phrases or {}), "package": tuple(package),
            "receipt_keys": tuple(receipt_keys), "fixture_products": tuple(fixture_products),
            "hooks": tuple(hooks), "mutants": mutants}


def si_regex_controls(*flags_and_tags):
    return tuple({"exe": exe, "flag": flag, "mode": "regex", "text": tag} for exe, flag, tag in flags_and_tags)


SI_STAGES = (
    si_stage("16a", "tests/si_api.c", ctest=("si_api",), inventories={"si_api": SI_REQUIRED},
             exit42=({"exe": "si_api", "flag": "--wrong-result", "mode": "exact",
                      "text": "EXPECTED_SI_WRONG_RESULT observed=7735 expected=7736"},),
             reference=("tests/si_api.c",), private_symbols=("gc_test_si_set_pad", "gc_test_si_state_hash"),
             sources=("src/si.h", "src/test_si.h", "tests/si_api.c"), artifacts=("si_api",)),
    si_stage("16b", "tests/si_transfer_api.c", requires="16a", ctest=("si_transfer_api",),
             inventories={"si_transfer_api": SI_TRANSFER_REQUIRED},
             exit42=({"exe": "si_transfer_api", "flag": "--wrong-result", "mode": "id_word",
                      "file": "si_transfer_api.c", "tag": "id_word_port0"},),
             reference=("tests/si_transfer_api.c",), private_symbols=("gc_test_si_poll", "gc_test_si_events"),
             sources=("tests/si_transfer_api.c",), artifacts=("si_transfer_api",)),
    si_stage("17", "tests/pad_api.c", requires="16b", ctest=("pad_api",), inventories={"pad_api": PAD_REQUIRED},
             exit42=si_regex_controls(("pad_api", "--wrong-result", "PAD_WRONG_RESULT"),
                                      ("pad_api", "--wrong-split", "PAD_WRONG_SPLIT")),
             reference=("tests/pad_api.c",), sources=("tests/pad_api.c",), artifacts=("pad_api",),
             private_symbols=("gc_test_si_set_pad", "gc_test_si_state_hash", "gc_test_si_events"),
             docs={SI_PROFILE_DOC: ("Poll schedule", "Host pad API and lifecycle", "Rumble output")},
             phrases={SI_HEADER: (SI_PHRASES[0], SI_PHRASES[2])}),
    si_stage("18", "docs/si-deviations.md", requires="17", sources=("docs/si-deviations.md",),
             docs={"docs/si-deviations.md": ("Deviations", "Source-reading log", "libogc PAD_Init first contact",
                                             "Interrupt re-run in v0.7"),
                   "docs/qualification.md": ("SI qualification", "SI limits"),
                   "docs/libfuturo-fit.md": ("Input contract gaps",)},
             phrases={"docs/si-deviations.md": SI_PHRASES, "docs/qualification.md": SI_PHRASES},
             package=("consumer_guest_time",)),
    si_stage("18g", "fixtures/si/admission.json", requires="17", ctest=("si_guest_api",),
             inventories={"si_guest_api": SI_GUEST_REQUIRED},
             exit42=si_regex_controls(("si_guest_api", "--wrong-byte", "SI_GUEST_WRONG_BYTE"),
                                      ("si_guest_api", "--wrong-port", "SI_GUEST_WRONG_PORT"),
                                      ("si_guest_api", "--swap-trigger-click", "SI_GUEST_SWAP_TRIGGER_CLICK"),
                                      ("si_guest_api", "--swap-word", "SI_GUEST_SWAP_WORD")),
             reference=("tests/si_guest_api.c",),
             sources=("fixtures/si/si_guest.c", "fixtures/si/start.s", "fixtures/si/link.ld",
                      "fixtures/si/recipe.json", "fixtures/si/oracle.json", "fixtures/si/admission.json",
                      "fixtures/si/fixture.elf", "tools/build_si.py", "tests/si_guest_api.c"),
             artifacts=("si_guest_api", "generated/si.elf", "generated/si_fixture.h", "si-proof.json"),
             docs={"docs/qualification.md": ("Installed pad qualification",)},
             package=SI_PAD_PACKAGE, receipt_keys=("pad_output",),
             fixture_products=(("si.elf", "fixtures/si/admission.json", "product.sha256"),),
             hooks=({"script": "tools/build_si.py", "when": "prepare", "args": ("--build-dir", "{B}", "--prepare"),
                     "pattern": SI_PROOF_LINE},
                    {"script": "tools/build_si.py", "when": "generate",
                     "args": ("--build-dir", "{B}", "--generate-outputs"), "pattern": SI_PROOF_LINE},
                    {"script": "tools/build_si.py", "when": "check", "args": ("--build-dir", "{B}", "--check"),
                     "pattern": SI_PROOF_LINE},
                    {"script": "tools/build_si.py", "when": "self_test", "args": ("--self-test",),
                     "pattern": SI_BUILD_SELF_TEST})),
    si_stage("18m", "tools/si_mutants.py", requires="17", sources=("tools/si_mutants.py",),
             mutants=SI_MUTANT_REQUIRED,
             hooks=({"script": "tools/si_mutants.py", "when": "campaign", "isolated": True, "timeout": 900,
                     "args": ("--build-dir", "{B}", "--campaign")},)),
)
SI_HOOK_WHEN = ("prepare", "generate", "check", "self_test", "campaign")


def si_stage_table_problems(stages=SI_STAGES):
    problems = []
    seen = []
    for stage in stages:
        label = str(stage.get("id"))
        if stage.get("id") in seen:
            problems.append("duplicate stage " + label)
        if stage.get("requires") is not None and stage["requires"] not in seen:
            problems.append("stage %s requires a later or unknown stage" % label)
        if stage["marker"] not in stage["sources"]:
            problems.append("stage %s marker is not an evidence source" % label)
        if not set(stage["inventories"]) <= set(stage["ctest"]):
            problems.append("stage %s inventory without a CTest name" % label)
        if any(entry["exe"] not in stage["ctest"] for entry in stage["exit42"]):
            problems.append("stage %s exit-42 control without a CTest name" % label)
        if any(hook["when"] not in SI_HOOK_WHEN for hook in stage["hooks"]):
            problems.append("stage %s hook without a known phase" % label)
        if any(hook["when"] != "campaign" and hook.get("pattern") is None for hook in stage["hooks"]):
            problems.append("stage %s hook without a pass pattern" % label)
        seen.append(stage.get("id"))
    return problems


def si_stages_landed(root=ROOT, stages=SI_STAGES):
    # A stage is landed if and only if its marker file exists. canonical() compares the landed set with the tracked
    # pin (SI_STAGE_PIN), so deleting or adding a marker fails the gate.
    root = Path(root)
    landed = []
    for stage in stages:
        if not (root / stage["marker"]).exists():
            continue
        if stage["requires"] is not None and stage["requires"] not in landed:
            raise ValueError("SI stage order: %s requires %s" % (stage["id"], stage["requires"]))
        if any(not (root / name).exists() for name in stage["sources"]):
            raise ValueError("SI stage incomplete: " + stage["id"])
        landed.append(stage["id"])
    return landed


def si_pinned_stages(root=ROOT, stages=SI_STAGES):
    # The tracked plain-text pin (one id per line): the landed set is compared with it by canonical(), so a deleted
    # or added marker fails the gate itself. It is read on demand, never at import (package scratch copies import check).
    path = Path(root) / SI_STAGE_PIN
    if not path.is_file():
        raise ValueError("SI stage pin missing")
    ids = [line.strip() for line in path.read_text().splitlines() if line.strip()]
    if len(set(ids)) != len(ids):
        raise ValueError("SI stage pin duplicate id")
    if any(name not in {stage["id"] for stage in stages} for name in ids):
        raise ValueError("SI stage pin unknown id")
    return ids


def validate_si_stage_pin(landed, root=ROOT):
    pinned = si_pinned_stages(root)
    if set(landed) != set(pinned):
        raise ValueError("SI stage set differs from the pin: landed %s pinned %s" % (sorted(landed), sorted(pinned)))


def si_requirements(root=ROOT, landed=None, stages=SI_STAGES):
    landed = si_stages_landed(root, stages) if landed is None else list(landed)
    merged = {"ids": landed, "ctest": set(), "inventories": {}, "exit42": [], "reference": [],
              "private_symbols": set(), "sources": [], "artifacts": [], "docs": {}, "phrases": {},
              "package": set(), "receipt_keys": set(), "fixture_products": [], "hooks": [], "mutants": None}
    for stage in stages:
        if stage["id"] not in landed:
            continue
        merged["ctest"].update(stage["ctest"])
        merged["inventories"].update(stage["inventories"])
        merged["exit42"].extend(stage["exit42"])
        merged["reference"].extend(stage["reference"])
        merged["private_symbols"].update(stage["private_symbols"])
        merged["sources"].extend(stage["sources"])
        merged["artifacts"].extend(stage["artifacts"])
        merged["package"].update(stage["package"])
        merged["receipt_keys"].update(stage["receipt_keys"])
        merged["fixture_products"].extend(stage["fixture_products"])
        merged["hooks"].extend(stage["hooks"])
        for name, headings in stage["docs"].items():
            merged["docs"].setdefault(name, set()).update(headings)
        for name, phrases in stage["phrases"].items():
            have = merged["phrases"].setdefault(name, ())
            merged["phrases"][name] = have + tuple(p for p in phrases if p not in have)
        if stage["mutants"] is not None:
            merged["mutants"] = set(stage["mutants"])
    return merged


def si_case_names(merged):
    return set().union(*merged["inventories"].values()) if merged["inventories"] else set()


try:
    _SI_STAGE_PROBLEMS = si_stage_table_problems()
    if _SI_STAGE_PROBLEMS:
        raise ValueError("SI stage table malformed: " + "; ".join(_SI_STAGE_PROBLEMS))
    _SI_AT_IMPORT = si_requirements(ROOT)
except ValueError as _error:  # computed at import: a red stage must fail as one reportable line, not a traceback
    print("FAIL: " + str(_error), file=sys.stderr)
    sys.exit(1)
CTEST_REQUIRED = BASE_CTEST_REQUIRED | _SI_AT_IMPORT["ctest"]
PACKAGE_REQUIRED = BASE_PACKAGE_REQUIRED | _SI_AT_IMPORT["package"]


def ctest_jobs(environ=None, cpus=None):
    environ = os.environ if environ is None else environ
    flag = environ.get("GC_CTEST_SERIAL")
    if flag not in (None, "", "0", "1"):
        raise ValueError("GC_CTEST_SERIAL must be 1, 0, empty or unset")
    if flag == "1":
        return 1
    count = (os.cpu_count() or 1) if cpus is None else cpus
    return max(1, min(4, count))


def ctest_jobs_controls():
    checks = 0
    for environ in ({}, {"GC_CTEST_SERIAL": ""}, {"GC_CTEST_SERIAL": "0"}):
        for cpus in (None, 0, 1, 2, 3, 4, 5, 64):
            expected = max(1, min(4, (os.cpu_count() or 1) if cpus is None else cpus))
            if ctest_jobs(environ, cpus) != expected:
                raise ValueError("ctest job bound control failed: %r %r" % (environ, cpus))
            checks += 1
    for cpus in (None, 0, 1, 2, 64):
        if ctest_jobs({"GC_CTEST_SERIAL": "1"}, cpus) != 1:
            raise ValueError("serial ctest control failed")
        checks += 1
    for bad in ("2", "true", " 1", "01", "-1", "yes", "1 "):
        try: ctest_jobs({"GC_CTEST_SERIAL": bad}, 8)
        except ValueError as error:
            if str(error) != "GC_CTEST_SERIAL must be 1, 0, empty or unset":
                raise ValueError("ctest serial control rejected for wrong reason: " + str(error))
            checks += 1
        else:
            raise ValueError("invalid GC_CTEST_SERIAL accepted: " + bad)
    return checks


def run_si_reference(arguments, script=None):
    script = SI_REFERENCE if script is None else script
    return run_process([sys.executable, "-I", script] + [str(item) for item in arguments],
                       timeout=30, separate_stderr=True)


def validate_si_reference(result, pattern):
    # Exit 0, an empty stderr and exactly one line that is the nonzero pass inventory; anything else
    # (a mismatch, a missing script, a pass over zero vectors) is not evidence.
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    match = pattern.fullmatch(lines[0]) if len(lines) == 1 else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None:
        reason = (lines[0] if lines else (result.stderr or "").strip() or "no output")[:200]
        raise ValueError("independent SI derivation did not pass: " + reason)
    return tuple(int(value) for value in match.groups())


def si_tag_value(group, tag):
    result = run_si_reference(["--tags", "--file", group])
    if result.returncode != 0 or (result.stderr or "").strip():
        raise ValueError("independent SI tag table unavailable: " + group)
    for line in result.stdout.splitlines():
        name, _, literal = line.partition("=")
        if name == tag:
            match = re.fullmatch(r"(?:UINT32_C\()?(0[xX][0-9A-Fa-f]+|[0-9]+)\)?[uU]?", literal.strip())
            if match is None:
                raise ValueError("independent SI tag is not a plain literal: " + tag)
            return int(match[1], 16 if match[1][:2] in ("0x", "0X") else 10)
    raise ValueError("independent SI tag missing: " + tag)


def validate_si_exit42(result, entry):
    # Exit 42, an empty stdout and the exact stderr marker (the tag-derived marker for mode id_word).
    line = result.stderr.strip() if isinstance(result.stderr, str) else None
    ok = result.returncode == 42 and not result.stdout and line is not None
    if ok and entry["mode"] == "exact":
        ok = line == entry["text"]
    elif ok and entry["mode"] == "regex":
        ok = re.fullmatch("EXPECTED_" + entry["text"] + r"( [a-z_]+=[0-9A-Za-z_]+)+", line) is not None
    elif ok and entry["mode"] == "id_word":
        value = si_tag_value(entry["file"], entry["tag"])
        ok = line == "EXPECTED_SI_TRANSFER_WRONG_RESULT observed=0x%08x expected=0x%08x" % (value, value + 1)
    elif ok:
        ok = False
    if not ok:
        raise ValueError("SI failing control failed for unexpected reason: %s %s" % (entry["exe"], entry["flag"]))


def si_reference_controls(reference_files):
    # Validator-only controls first: none of these may be accepted as a passing derivation.
    passing = subprocess.CompletedProcess([], 0, "SI_REF_PASS vectors=1 tags=1\n", "")
    validate_si_reference(passing, SI_REFERENCE_CHECK)
    for bad in (subprocess.CompletedProcess([], 0, "SI_REF_PASS vectors=0 tags=0\n", ""),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "SI_REF_PASS vectors=1 tags=1\n", "warning"),
                subprocess.CompletedProcess([], 1, "SI_REF_PASS vectors=1 tags=1\n", ""),
                subprocess.CompletedProcess([], 0, "SI_REF_PASS vectors=1 tags=1\nextra\n", ""),
                subprocess.CompletedProcess([], 0, "SI_REF_SELFTEST_PASS cases=1 known_answers=1\n", "")):
        try: validate_si_reference(bad, SI_REFERENCE_CHECK)
        except ValueError: continue
        raise ValueError("SI derivation validator accepted a non-pass result")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-si-reference-controls-") as directory:
        temporary = Path(directory)
        # A profile document missing a conflict id fails for its own reason.
        document = (ROOT / SI_PROFILE_DOC).read_text()
        conflict = "rdst_polarity"
        if conflict not in document:
            raise ValueError("SI document control needs the conflict id " + conflict)
        (temporary / "profile.md").write_text(document.replace(conflict, "dropped_id"))
        result = run_si_reference(["--check-doc", temporary / "profile.md"])
        if result.returncode != 1 or not result.stdout.startswith("SI_REF_DOC_MISSING"):
            raise ValueError("SI document control failed for unexpected reason")
        try: validate_si_reference(result, SI_REFERENCE_DOC)
        except ValueError: pass
        else: raise ValueError("a profile document missing a conflict id was accepted")
        # Real runs against a changed literal and a dropped tag of each landed C file fail for their own reasons.
        for name in reference_files:
            text = (ROOT / name).read_text()
            flipped, count = re.subn(r"(0[xX][0-9A-Fa-f]*)([0-9A-Fa-f])(\)?[uU]?\s*/\*\s*ref:)",
                                     lambda m: m[1] + "%x" % (int(m[2], 16) ^ 1) + m[3], text, count=1)
            dropped = text.replace("/* ref:", "/* xref:", 1)
            if count != 1 or dropped == text:
                raise ValueError("SI derivation control could not build a mutation of " + name)
            mutated = temporary / Path(name).name
            for marker, changed in (("SI_REF_MISMATCH", flipped), ("SI_REF_MISSING", dropped)):
                mutated.write_text(changed)
                result = run_si_reference(["--check", mutated])
                if result.returncode != 1 or not result.stdout.startswith(marker):
                    raise ValueError("SI derivation control failed for unexpected reason: %s %s" % (name, marker))
                try: validate_si_reference(result, SI_REFERENCE_CHECK)
                except ValueError: continue
                raise ValueError("changed SI literal accepted: %s %s" % (name, marker))
        absent = run_si_reference(["--self-test"], temporary / "absent.py")
        try: validate_si_reference(absent, SI_REFERENCE_SELF_TEST)
        except ValueError: return
        raise ValueError("missing SI derivation script accepted")


def si_reference_stage(merged=None):
    # Python-only and independent of the build: the SI oracle's own self-test, the profile document tie and a
    # re-derivation of every tagged literal and word row of each landed C test file, then the stage refusals.
    merged = si_requirements() if merged is None else merged
    cases, known_answers = validate_si_reference(run_si_reference(["--self-test"]), SI_REFERENCE_SELF_TEST)
    (conflicts,) = validate_si_reference(run_si_reference(["--check-doc", ROOT / SI_PROFILE_DOC]), SI_REFERENCE_DOC)
    checks = {}
    for name in merged["reference"]:
        vectors, tags = validate_si_reference(run_si_reference(["--check", ROOT / name]), SI_REFERENCE_CHECK)
        checks[name] = {"vectors": vectors, "tags": tags}
    si_reference_controls(merged["reference"])
    return {"self_test_cases": cases, "known_answers": known_answers, "doc_conflicts": conflicts, "checks": checks}


def gate_outcome(root=ROOT):
    match = re.search(r"^outcome: (\S+)$", (Path(root) / SI_GATE_DECISION).read_text(), re.M)
    if match is None or match[1] not in SI_VERDICTS:
        raise ValueError("SEAM-02 gate decision outcome missing or unknown")
    return match[1]


def run_probe_si(arguments, script=None):
    script = SI_PROBE if script is None else script
    return run_process([sys.executable, "-I", script] + [str(item) for item in arguments],
                       timeout=60, separate_stderr=True)


def validate_probe_si_check(result, verdict):
    # Exit 0, an empty stderr and exactly one line carrying the report; the producer never ran and the verdict is
    # the one the recorded SEAM-02 outcome class requires.
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    match = SI_PROBE_CHECK.fullmatch(lines[0]) if len(lines) == 1 else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None:
        reason = (lines[0] if lines else (result.stderr or "").strip() or "no output")[:200]
        raise ValueError("SI guest probe check did not pass: " + reason)
    report = strict_json(match[1])
    if (not isinstance(report, dict) or type(report.get("guest_producer_invocations")) is not int
            or report["guest_producer_invocations"] != 0 or report.get("cut_verdict") != verdict):
        raise ValueError("SI guest probe report does not match the recorded gate decision")
    return report


def validate_probe_si_self_test(result):
    # Exit 0, an empty stderr and a last line that is the pass marker over a nonzero case count.
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    match = SI_PROBE_SELF_TEST.fullmatch(lines[-1]) if lines else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None:
        reason = (lines[-1] if lines else (result.stderr or "").strip() or "no output")[:200]
        raise ValueError("SI guest probe self-test did not pass: " + reason)
    return int(match[1])


def probe_si_controls(verdict):
    other = "over-cut" if verdict == "within-cut" else "within-cut"
    line = 'PROBE_SI_CHECK_PASS {"cut_verdict": "%s", "guest_producer_invocations": %s}\n'
    validate_probe_si_check(subprocess.CompletedProcess([], 0, line % (verdict, 0), ""), verdict)
    for bad in (subprocess.CompletedProcess([], 0, line % (other, 0), ""),
                subprocess.CompletedProcess([], 0, line % (verdict, 1), ""),
                subprocess.CompletedProcess([], 0, line % (verdict, "true"), ""),
                subprocess.CompletedProcess([], 0, line % (verdict, 0), "warning"),
                subprocess.CompletedProcess([], 1, line % (verdict, 0), ""),
                subprocess.CompletedProcess([], 0, line % (verdict, 0) + "extra\n", ""),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "PROBE_SI_CHECK_PASS {not json}\n", "")):
        try: validate_probe_si_check(bad, verdict)
        except ValueError: continue
        raise ValueError("SI probe check validator accepted a non-pass result")
    validate_probe_si_self_test(subprocess.CompletedProcess([], 0, "PROBE_SI_CASE a\nPROBE_SI_SELFTEST_PASS cases=1\n", ""))
    for bad in (subprocess.CompletedProcess([], 0, "PROBE_SI_SELFTEST_PASS cases=0\n", ""),
                subprocess.CompletedProcess([], 0, "PROBE_SI_CASE a\n", ""),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "PROBE_SI_SELFTEST_PASS cases=1\n", "warning"),
                subprocess.CompletedProcess([], 1, "PROBE_SI_SELFTEST_PASS cases=1\n", "")):
        try: validate_probe_si_self_test(bad)
        except ValueError: continue
        raise ValueError("SI probe self-test validator accepted a non-pass result")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-si-probe-controls-") as directory:
        failing = Path(directory) / "failing.py"
        failing.write_text("import sys\nsys.exit(3)\n")
        for script in (failing, Path(directory) / "absent.py"):
            for arguments, validator in ((["--check"], lambda r: validate_probe_si_check(r, verdict)),
                                         (["--self-test"], validate_probe_si_self_test)):
                try: validator(run_probe_si(arguments, script))
                except ValueError: continue
                raise ValueError("missing or failing SI probe script accepted: " + script.name)


def probe_si_stage():
    # The SI guest probe is recomputed offline (the producer never runs): the recorded report must match the
    # SEAM-02 decision, and the probe's own self-test must pass. Pre-enrolls the DEBT-01 probe self-test item.
    verdict = SI_VERDICTS[gate_outcome()]
    validate_probe_si_check(run_probe_si(["--check"]), verdict)
    cases = validate_probe_si_self_test(run_probe_si(["--self-test"]))
    probe_si_controls(verdict)
    return {"self_test_cases": cases, "verdict": verdict}


def run_si_hook(hook, build):
    arguments = [str(build) if item == "{B}" else item for item in hook["args"]]
    command = [sys.executable] + (["-I"] if hook.get("isolated") else []) + [ROOT / hook["script"]] + arguments
    return run_process(command, timeout=hook.get("timeout", 120), separate_stderr=True)


def validate_si_hook(result, hook):
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    pattern = hook.get("pattern")
    ok = (pattern is not None and result.returncode == 0 and not (result.stderr or "").strip()
          and bool(lines) and pattern.fullmatch(lines[-1]) is not None)
    if not ok:
        raise ValueError("SI tool hook did not pass: %s %s" % (hook["script"], hook["when"]))


def run_si_hooks(when, merged, build):
    for hook in merged["hooks"]:
        if hook["when"] == when:
            validate_si_hook(run_si_hook(hook, build), hook)


def validate_si_mutants(result, required, case_names):
    # Exactly one stdout line carrying the campaign; the unmutated control passed and every mutant was detected by a
    # named case of a landed inventory. A timeout, build error or survivor is never a detection.
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    match = SI_MUTANTS_LINE.fullmatch(lines[0]) if len(lines) == 1 else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None:
        raise ValueError("SI mutant campaign did not pass")
    report = strict_json(match[1])
    outcomes = report.get("outcomes") if isinstance(report, dict) else None
    if type(outcomes) is not dict or set(outcomes) != set(required) or outcomes.get("unmutated_control") != "passed":
        raise ValueError("SI mutant campaign inventory or unmutated control wrong")
    for name, outcome in outcomes.items():
        if name != "unmutated_control" and not (
                type(outcome) is str and outcome.startswith("detected:") and outcome[len("detected:"):] in case_names):
            raise ValueError("SI mutant not detected by a landed case: " + name)
    return outcomes


_SI_PAD_OUTPUT = []


def si_pad_output_expected():
    # Computed once per process: the model subprocess is the cost, the strict parse and key check stay as they were.
    if not _SI_PAD_OUTPUT:
        result = run_si_reference(["--tape-digest"])
        lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
        if result.returncode != 0 or (result.stderr or "").strip() or len(lines) != 1:
            raise ValueError("independent SI tape digest unavailable")
        value = strict_json(lines[0])
        if not isinstance(value, dict) or set(value) != {"fields", "bytes", "fnv1a64", "rumble_fnv1a64"}:
            raise ValueError("independent SI tape digest malformed")
        _SI_PAD_OUTPUT.append(value)
    return copy.deepcopy(_SI_PAD_OUTPUT[0])


def si_stage_controls():
    checks = 0
    def expect(label, condition):
        nonlocal checks
        if not condition:
            raise ValueError("SI stage control failed: " + label)
        checks += 1
    def expect_error(label, action, message):
        nonlocal checks
        try: action()
        except ValueError as error:
            if str(error) != message:
                raise ValueError("SI stage control rejected for wrong reason: %s: %s" % (label, error))
            checks += 1
        else:
            raise ValueError("SI stage control accepted: " + label)
    def populate(root, stage_ids):
        for stage in SI_STAGES:
            if stage["id"] in stage_ids:
                for name in stage["sources"]:
                    (root / name).parent.mkdir(parents=True, exist_ok=True)
                    (root / name).write_text("stub\n")
    ids = [stage["id"] for stage in SI_STAGES]
    expect("stage ids", ids == ["16a", "16b", "17", "18", "18g", "18m"])
    expect("table is well formed", si_stage_table_problems() == [])
    for label, mutate in (("marker not a source", lambda s: s.update(sources=())),
                          ("unknown requirement", lambda s: s.update(requires="zz")),
                          ("inventory without CTest name", lambda s: s.update(inventories={"zz": {"a"}}))):
        broken = [dict(stage) for stage in SI_STAGES]
        mutate(broken[1])
        expect("malformed table: " + label, si_stage_table_problems(broken) != [])
    unpatterned = [dict(stage) for stage in SI_STAGES]
    unpatterned[4]["hooks"] = ({"script": "tools/build_si.py", "when": "check", "args": ()},)
    expect("malformed table: hook without a pass pattern", si_stage_table_problems(unpatterned) != [])
    with tempfile.TemporaryDirectory(prefix="gamecubicle-si-stages-") as directory:
        root = Path(directory)
        expect("no marker gives no stage", si_stages_landed(root) == [])
        empty = si_requirements(root)
        expect("no stage adds nothing", not empty["ctest"] and not empty["package"] and not empty["sources"])
        populate(root, {"16a"})
        expect("16a landed", si_stages_landed(root) == ["16a"])
        expect("16a CTest name", si_requirements(root)["ctest"] == {"si_api"})
        (root / "src/si.h").unlink()
        expect_error("16a missing source", lambda: si_stages_landed(root), "SI stage incomplete: 16a")
        (root / "src/si.h").write_text("stub\n")
        for name in ("src/si.h", "src/test_si.h", "tests/si_api.c"):
            (root / name).unlink()
        populate(root, {"16b"})
        expect_error("16b without 16a", lambda: si_stages_landed(root), "SI stage order: 16b requires 16a")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-si-stages-") as directory:
        root = Path(directory)
        populate(root, set(ids))
        expect("all stages landed", si_stages_landed(root) == ids)
        merged = si_requirements(root)
        expect("merged CTest set", merged["ctest"] == {"si_api", "si_transfer_api", "pad_api", "si_guest_api"})
        expect("merged package set", merged["package"] == {"consumer_guest_time"} | set(SI_PAD_PACKAGE))
        expect("merged receipt key", merged["receipt_keys"] == {"pad_output"})
        expect("merged mutants", merged["mutants"] == SI_MUTANT_REQUIRED)
        expect("merged case names", si_case_names(merged) == SI_REQUIRED | SI_TRANSFER_REQUIRED | PAD_REQUIRED
               | SI_GUEST_REQUIRED)
        (root / "tests/pad_api.c").unlink()
        expect_error("17 marker deleted under 18", lambda: si_stages_landed(root), "SI stage order: 18 requires 17")
    expect("base sets unchanged without markers", CTEST_REQUIRED >= BASE_CTEST_REQUIRED)
    # The tracked stage pin: absent, duplicate and unknown files are refused; the set comparison ignores order and
    # refuses a landed stage missing from the pin and a pinned stage that has not landed.
    with tempfile.TemporaryDirectory(prefix="gamecubicle-si-pin-") as directory:
        root = Path(directory)
        (root / "fixtures").mkdir()
        pin = root / SI_STAGE_PIN
        expect_error("pin absent", lambda: si_pinned_stages(root), "SI stage pin missing")
        pin.write_text("16a\n16b\n16a\n")
        expect_error("pin duplicate id", lambda: si_pinned_stages(root), "SI stage pin duplicate id")
        pin.write_text("16a\nzz\n")
        expect_error("pin unknown id", lambda: si_pinned_stages(root), "SI stage pin unknown id")
        pin.write_text("17\n16a\n\n16b\n")
        expect("pin order independent", validate_si_stage_pin(["16a", "16b", "17"], root) is None)
        pin.write_text("16a\n16b\n")
        expect_error("landed stage missing from the pin", lambda: validate_si_stage_pin(["16a", "16b", "17"], root),
                     "SI stage set differs from the pin: landed ['16a', '16b', '17'] pinned ['16a', '16b']")
        pin.write_text("16a\n16b\n17\n")
        expect_error("pinned stage not landed", lambda: validate_si_stage_pin(["16a", "16b"], root),
                     "SI stage set differs from the pin: landed ['16a', '16b'] pinned ['16a', '16b', '17']")
    # Exit-42 marker controls (the tag-derived marker of the transfer test comes from the independent oracle).
    def completed(code, err, out=""):
        return subprocess.CompletedProcess([], code, out, err)
    exact = SI_STAGES[0]["exit42"][0]
    expect("exact marker accepted", validate_si_exit42(completed(42, exact["text"] + "\n"), exact) is None)
    for label, bad in (("wrong code", completed(1, exact["text"])), ("stdout", completed(42, exact["text"], "x")),
                       ("wrong text", completed(42, "EXPECTED_SI_WRONG_RESULT observed=7735 expected=7737"))):
        expect_error("exact marker " + label, lambda: validate_si_exit42(bad, exact),
                     "SI failing control failed for unexpected reason: si_api --wrong-result")
    regex = {"exe": "pad_api", "flag": "--wrong-split", "mode": "regex", "text": "PAD_WRONG_SPLIT"}
    expect("regex marker accepted",
           validate_si_exit42(completed(42, "EXPECTED_PAD_WRONG_SPLIT serial=1 offset=12\n"), regex) is None)
    for label, text in (("no field", "EXPECTED_PAD_WRONG_SPLIT"), ("upper-case field", "EXPECTED_PAD_WRONG_SPLIT A=1"),
                        ("other tag", "EXPECTED_PAD_WRONG_RESULT a=1"), ("trailing text", "EXPECTED_PAD_WRONG_SPLIT a=1 !")):
        expect_error("regex marker " + label, lambda: validate_si_exit42(completed(42, text), regex),
                     "SI failing control failed for unexpected reason: pad_api --wrong-split")
    identity = SI_STAGES[1]["exit42"][0]
    value = si_tag_value(identity["file"], identity["tag"])
    expect("id word marker accepted",
           validate_si_exit42(completed(42, "EXPECTED_SI_TRANSFER_WRONG_RESULT observed=0x%08x expected=0x%08x\n"
                                        % (value, value + 1)), identity) is None)
    for label, text in (("same value", "observed=0x%08x expected=0x%08x" % (value, value)),
                        ("short digits", "observed=0x%x expected=0x%x" % (value, value + 1))):
        expect_error("id word marker " + label,
                     lambda: validate_si_exit42(completed(42, "EXPECTED_SI_TRANSFER_WRONG_RESULT " + text), identity),
                     "SI failing control failed for unexpected reason: si_transfer_api --wrong-result")
    # The 18m campaign line: every mutant detected by a landed case passes; the rest never does.
    cases = {"si_status_w1c", "si_command_vectors"}
    outcomes = {name: "detected:si_status_w1c" for name in SI_MUTANT_REQUIRED if name != "unmutated_control"}
    outcomes["unmutated_control"] = "passed"
    line = lambda value: "SI_MUTANTS_PASS " + json.dumps({"outcomes": value}) + "\n"
    expect("campaign accepted", validate_si_mutants(completed(0, "", line(outcomes)), SI_MUTANT_REQUIRED, cases) == outcomes)
    for label, changed in (("timeout", {**outcomes, "latch_point": "timeout"}),
                           ("build error", {**outcomes, "latch_point": "build_error"}),
                           ("survivor", {**outcomes, "ge_vs_gt": "survived"}),
                           ("unknown case", {**outcomes, "ge_vs_gt": "detected:zz"}),
                           ("missing control", {k: v for k, v in outcomes.items() if k != "unmutated_control"}),
                           ("control not passed", {**outcomes, "unmutated_control": "failed"}),
                           ("extra mutant", {**outcomes, "extra": "detected:si_status_w1c"})):
        expect_error("campaign " + label,
                     lambda: validate_si_mutants(completed(0, "", line(changed)), SI_MUTANT_REQUIRED, cases),
                     "SI mutant campaign inventory or unmutated control wrong" if label in (
                         "missing control", "control not passed", "extra mutant")
                     else "SI mutant not detected by a landed case: " + {"timeout": "latch_point",
                     "build error": "latch_point", "survivor": "ge_vs_gt", "unknown case": "ge_vs_gt"}[label])
    expect_error("campaign second line", lambda: validate_si_mutants(completed(0, "", line(outcomes) + "extra\n"),
                 SI_MUTANT_REQUIRED, cases), "SI mutant campaign did not pass")
    # Tool hooks: a hook without a pass pattern, a failing exit, stderr and a wrong or missing marker are refused.
    plain = {"script": "tools/build_si.py", "when": "check", "args": ()}
    proof = {"script": "tools/build_si.py", "when": "check", "args": (), "pattern": SI_PROOF_LINE}
    selftest = {"script": "tools/build_si.py", "when": "self_test", "args": (), "pattern": SI_BUILD_SELF_TEST}
    expect("proof hook accepted", validate_si_hook(completed(0, "", 'SI_PROOF_PASS {"a": 1}\n'), proof) is None)
    expect("self-test hook accepted",
           validate_si_hook(completed(0, "", "SI_BUILD_SELFTEST_PASS cases=3\n"), selftest) is None)
    for label, hook, result in (("without a pattern", plain, completed(0, "", "done\n")),
                                ("failing exit", proof, completed(1, "", "")),
                                ("proof stderr", proof, completed(0, "warning", 'SI_PROOF_PASS {}\n')),
                                ("proof no marker", proof, completed(0, "", "done\n")),
                                ("proof trailing text", proof, completed(0, "", 'SI_PROOF_PASS {}\nextra\n')),
                                ("zero cases", selftest, completed(0, "", "SI_BUILD_SELFTEST_PASS cases=0\n")),
                                ("no marker", selftest, completed(0, "", "done\n")),
                                ("stderr", selftest, completed(0, "warning", "SI_BUILD_SELFTEST_PASS cases=3\n"))):
        expect_error("hook " + label, lambda: validate_si_hook(result, hook),
                     "SI tool hook did not pass: tools/build_si.py " + hook["when"])
    return checks


def digest(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(text):
    if not isinstance(text, str) or len(text) > 1024*1024:
        raise ValueError("invalid or excessive JSON report")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = value
        return result
    def constant(value):
        raise ValueError("nonfinite JSON value: " + value)
    return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)


def same_value(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return set(actual) == set(expected) and all(same_value(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(same_value(a, b) for a, b in zip(actual, expected))
    return actual == expected


def admission():
    return {
        "schema": 1, "profile": "synthetic-integer-1", "source": "tools/check.py",
        "source_sha256": digest(Path(__file__).read_bytes()),
        "binary_sha256": digest(fixture()), "binary_size": 52, "byte_order": "big",
        "words": ["%08X" % w for w in WORDS],
        "initial": {"ram_base": 65536, "ram_size": 4096, "entry_pc": 65536,
                    "completion_pc": 65588, "gpr": [0]*32, "cr": 0, "ram_fill": 0},
        "forms": ["addi", "addis", "ori", "add/OE=Rc=0", "lwz", "stw",
                  "cmpwi/CR0/L=0", "b/AA=LK=0", "bc/BO=4,12/AA=LK=0"],
        "expected": {"mailbox": [15, 15], "mailbox_address": 67584,
                     "retired": 28, "r3": 0, "r4": 15, "r6": 15, "r7": 0},
        "oracle": ORACLE, "rights": RIGHTS, "commands": COMMANDS,
        "reference_tools": {"python": platform.python_version(),
                            "compiler": run(["clang", "--version"]).splitlines()[0],
                            "cmake": run(["cmake", "--version"]).splitlines()[0],
                            "host": platform.system() + " " + platform.machine()},
    }


def validate_provenance(obj):
    if not isinstance(obj, dict):
        raise ValueError("malformed fixture admission")
    expected = {"schema": 1, "profile": "synthetic-integer-1", "source": "tools/check.py",
                "source_sha256": digest(Path(__file__).read_bytes()),
                "binary_sha256": digest(fixture()), "binary_size": 52, "byte_order": "big",
                "words": ["%08X" % w for w in WORDS],
                "oracle": ORACLE, "rights": RIGHTS, "commands": COMMANDS,
                "forms": ["addi", "addis", "ori", "add/OE=Rc=0", "lwz", "stw",
                          "cmpwi/CR0/L=0", "b/AA=LK=0", "bc/BO=4,12/AA=LK=0"],
                "expected": {"mailbox": [15, 15], "mailbox_address": 67584,
                             "retired": 28, "r3": 0, "r4": 15, "r6": 15, "r7": 0},
                "initial": {"ram_base": 65536, "ram_size": 4096, "entry_pc": 65536,
                            "completion_pc": 65588, "gpr": [0]*32, "cr": 0, "ram_fill": 0}}
    for key, value in expected.items():
        if not same_value(obj.get(key), value):
            raise ValueError("fixture admission mismatch: " + key)
    for key in ("rights", "commands", "reference_tools"):
        if not isinstance(obj.get(key), dict) or not obj[key] or any(not isinstance(v, str) or not v.strip() for v in obj[key].values()):
            raise ValueError("missing fixture admission field: " + key)
    required_keys = {"rights": {"instruction_source", "generator", "expectations", "bytes",
                                 "assets_and_dependencies", "distribution"},
                     "commands": {"generate", "check"},
                     "reference_tools": {"python", "compiler", "cmake", "host"}}
    for key, names in required_keys.items():
        if set(obj[key]) != names:
            raise ValueError("incomplete fixture admission fields: " + key)
    patterns = {"python": r"\d+\.\d+\.\d+",
                "compiler": r"(?:Apple clang|clang) version \d+\.\d+\.\d+(?: \([^\n]+\))?",
                "cmake": r"cmake version \d+\.\d+\.\d+(?:-[\w.-]+)?",
                "host": r"(?:Darwin|Linux|Windows) (?:arm64|aarch64|x86_64|AMD64)"}
    for key, pattern in patterns.items():
        if not re.fullmatch(pattern, obj["reference_tools"][key]):
            raise ValueError("invalid reference tool description: " + key)


def provenance(build):
    generation(build)
    validate_provenance(strict_json(ADMISSION.read_text()))


TIME_PHRASES = ("never hardware cycles", "model_version")


def docs(root=ROOT, landed=None):
    merged = si_requirements(root, landed)
    required = {"README.md": {"Build and check", "Evidence limits", "Reproduce the fixture"},
                "docs/synthetic-profile.md": {"Initial state", "Instruction subset", "Oracle and provenance",
                                              "API contract", "Qualification", "Edge dispositions", "Sources"},
                "docs/libfuturo-fit.md": {"Current decision", "Boundary matrix", "Qualification gate"}}
    required["docs/qualification.md"] = {"Scope and result", "Reproduction", "Evidence inventory",
                                         "Installed surface qualification", "Surface error and fault limits",
                                         "Installed VI qualification",
                                         "Local cost and CI", "Limits and next scope", "VI/GX prerequisites", "Sources"}
    required["README.md"].add("Export the admitted surface PGM")
    required["docs/homebrew-profile.md"] = {"Scope", "Initial state", "Native API and ownership",
        "DOL subset and bounds", "Static ELF subset", "Fixture and independent expectations", "Reproduction and automated evidence",
        "Private allocation evidence", "Surface fixture provenance", "Installed surface output contract",
        "VI and GX prerequisites", "Edge dispositions", "Qualification limits and sources"}
    required["docs/homebrew-vi-profile.md"] = {"Scope and non-claims", "Guest time model", "Address windows",
        "VI register table", "Polled timing", "XFB latch and frame API", "Frame limits",
        "Project-defined choices and conflicts", "Verification inventory", "Sources"}
    required[SI_PROFILE_DOC] = set(SI_PROFILE_HEADINGS)
    for name, headings in merged["docs"].items():
        required.setdefault(name, set()).update(headings)
    for name, headings in required.items():
        text = (Path(root) / name).read_text()
        actual = {line[3:].strip() for line in text.splitlines() if line.startswith("## ")}
        if not headings <= actual:
            raise ValueError("missing documented boundary in " + name)
    # TIME-03 wording: model ticks are never hardware cycles and carry a model_version. Headings alone prove
    # inventory only, so the public header and the profile document must keep both phrases.
    for name in ("include/gamecubicle/gamecubicle.h", "docs/homebrew-vi-profile.md"):
        text = (Path(root) / name).read_text()
        if not all(phrase in text for phrase in TIME_PHRASES):
            raise ValueError("missing documented boundary in " + name)
    # FRAME-02 wording: the two contract phrases and the four non-claim phrases of the frame API stay in the
    # public header, the profile document and the qualification document, each on one line.
    # docs/libfuturo-fit.md carries the same frame non-claims (DEBT-01 mechanical phrase gate, pre-enrolled).
    for name in ("include/gamecubicle/gamecubicle.h", "docs/homebrew-vi-profile.md", "docs/qualification.md",
                 "docs/libfuturo-fit.md"):
        text = (Path(root) / name).read_text()
        if not all(phrase in text for phrase in VIDEO_PHRASES):
            raise ValueError("missing documented boundary in " + name)
    # SI wording: the four profile phrases stay in the SI profile document; landed stages add their own files.
    text = (Path(root) / SI_PROFILE_DOC).read_text()
    if not all(phrase in text for phrase in SI_PHRASES):
        raise ValueError("missing documented boundary in " + SI_PROFILE_DOC)
    for name, phrases in merged["phrases"].items():
        text = (Path(root) / name).read_text()
        if not all(phrase in text for phrase in phrases):
            raise ValueError("missing documented boundary in " + name)
    # Section checks prove document inventory only. Internal review checks claim accuracy.


def docs_controls():
    controlled = {
        "README.md": {"Export the admitted surface PGM"},
        "docs/homebrew-profile.md": {"Surface fixture provenance", "Installed surface output contract",
                                     "VI and GX prerequisites"},
        "docs/qualification.md": {"Installed surface qualification", "Surface error and fault limits",
                                  "VI/GX prerequisites", "Installed VI qualification"},
        "docs/homebrew-vi-profile.md": {"Guest time model", "Polled timing", "XFB latch and frame API",
                                        "Frame limits"},
        SI_PROFILE_DOC: set(SI_PROFILE_HEADINGS),
    }
    header = "include/gamecubicle/gamecubicle.h"
    landed = si_stages_landed()
    merged = si_requirements(ROOT, landed)
    for name, headings in merged["docs"].items():
        controlled.setdefault(name, set()).update(headings)
    all_docs = {"README.md", "docs/synthetic-profile.md", "docs/libfuturo-fit.md",
                "docs/homebrew-profile.md", "docs/qualification.md", "docs/homebrew-vi-profile.md", header,
                SI_PROFILE_DOC} | set(merged["docs"]) | set(merged["phrases"])
    checks = 0
    with tempfile.TemporaryDirectory(prefix="gamecubicle-doc-controls-") as directory:
        temporary = Path(directory)
        for name in all_docs:
            target = temporary / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        docs(temporary, landed)
        for name, headings in controlled.items():
            target = temporary / name
            original = target.read_text()
            for heading in sorted(headings):
                target.write_text("\n".join(line for line in original.splitlines()
                                              if line.strip() != "## " + heading) + "\n")
                try:
                    docs(temporary, landed)
                except ValueError as error:
                    if str(error) != "missing documented boundary in " + name:
                        raise ValueError("documentation control rejected for wrong reason: " + str(error))
                    checks += 1
                else:
                    raise ValueError("missing documentation section accepted: " + name + "/" + heading)
            target.write_text(original)
        target = temporary / header
        original = target.read_text()
        if not all(phrase in original for phrase in TIME_PHRASES):
            raise ValueError("documentation control needs the TIME-03 phrases in the public header")
        target.write_text(original.replace(TIME_PHRASES[0], "never hardware"))
        try:
            docs(temporary, landed)
        except ValueError as error:
            if str(error) != "missing documented boundary in " + header:
                raise ValueError("documentation control rejected for wrong reason: " + str(error))
            checks += 1
        else:
            raise ValueError("missing TIME-03 phrase accepted: " + header)
        target.write_text(original)
        if not all(phrase in original for phrase in VIDEO_PHRASES):
            raise ValueError("documentation control needs the FRAME-02 phrases in the public header")
        target.write_text(original.replace(VIDEO_PHRASES[0], "field-end snapshot"))
        try:
            docs(temporary, landed)
        except ValueError as error:
            if str(error) != "missing documented boundary in " + header:
                raise ValueError("documentation control rejected for wrong reason: " + str(error))
            checks += 1
        else:
            raise ValueError("missing FRAME-02 phrase accepted: " + header)
        target.write_text(original)
        # One removal control per added phrase gate: the SI profile phrases, the LibFuturo note's frame non-claims
        # and the first phrase of every landed stage file.
        removals = [(SI_PROFILE_DOC, SI_PHRASES[0], "SI"), ("docs/libfuturo-fit.md", VIDEO_PHRASES[5], "FRAME-02")]
        removals += [(name, phrases[0], "stage") for name, phrases in merged["phrases"].items()]
        for name, phrase, label in removals:
            target = temporary / name
            original = target.read_text()
            if phrase not in original:
                raise ValueError("documentation control needs the %s phrase in %s" % (label, name))
            target.write_text(original.replace(phrase, phrase.rsplit(" ", 1)[0]))
            try:
                docs(temporary, landed)
            except ValueError as error:
                if str(error) != "missing documented boundary in " + name:
                    raise ValueError("documentation control rejected for wrong reason: " + str(error))
                checks += 1
            else:
                raise ValueError("missing %s phrase accepted: %s" % (label, name))
            target.write_text(original)
    return checks


def artifact_controls():
    with tempfile.TemporaryDirectory(prefix="gamecubicle-control-") as path:
        temporary = Path(path)
        generation(temporary, True)
        next(iter(outputs(temporary))).unlink()
        try:
            generation(temporary)
        except ValueError:
            pass
        else:
            raise ValueError("missing-output control accepted")
    base = strict_json(ADMISSION.read_text())
    mutations = [("binary_sha256", None, "wrong"), ("oracle", None, "Independent arithmetic: decoder-derived value"),
                 ("rights", "instruction_source", "third-party protected SDK"),
                 ("reference_tools", "compiler", "not a compiler"),
                 ("commands", "check", "true")]
    for field, key, value in mutations:
        invalid = copy.deepcopy(base)
        if key is None: invalid[field] = value
        else: invalid[field][key] = value
        try:
            validate_provenance(invalid)
        except ValueError:
            continue
        raise ValueError("malformed-provenance control accepted: " + field)


def homebrew_controls():
    image = build_dol.product()
    golden = strict_json(build_dol.GOLD.read_text())
    for field in ("words", "layout", "semantic"):
        bad = copy.deepcopy(golden)
        if field == "words": bad[field][1] = "00000000"
        elif field == "layout": bad[field]["entry"] += 4
        else: bad[field]["mailbox"][0] = 22
        try: build_dol.validate_golden(image, bad)
        except ValueError: continue
        raise ValueError("wrong homebrew golden accepted: " + field)
    elf = build_dol.product(format="elf")
    for field in ("entry", "phoff", "program_headers"):
        bad = copy.deepcopy(golden)
        if field == "program_headers": bad["elf_layout"][field][1][4] += 4
        else: bad["elf_layout"][field] += 4
        try: build_dol.validate_elf_golden(elf, bad)
        except ValueError: continue
        raise ValueError("wrong independent ELF map accepted: " + field)
    for invalid in ("unknown r3, r4", ".include other", "addi r3, r0, 99999", "b missing"):
        text = build_dol.SOURCE.read_text().replace("addi r4, r0, 0", invalid)
        try: build_dol.product(text)
        except ValueError: continue
        raise ValueError("unsupported fixture grammar accepted")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-homebrew-controls-") as path:
        temporary = Path(path)
        for missing in ("original-dol.dol", "original_dol.h", "original-homebrew.elf", "original_elf.h"):
            build_dol.generation(temporary, True)
            (temporary / "generated" / missing).unlink()
            try: build_dol.generation(temporary)
            except ValueError: continue
            raise ValueError("missing homebrew artifact accepted")
    manifest = strict_json(build_dol.ADMISSION.read_text())
    for field in ("schema", "sources", "products", "oracle", "rights", "commands", "reference_tools"):
        bad = copy.deepcopy(manifest); bad[field] = {} if isinstance(bad[field], dict) else "wrong"
        try: build_dol.validate_provenance(bad)
        except ValueError: continue
        raise ValueError("contradictory homebrew admission accepted: " + field)


def run_forms_reference(arguments, script=None):
    script = FORMS_REFERENCE if script is None else script
    return run_process([sys.executable, "-I", script] + [str(item) for item in arguments],
                       timeout=30, separate_stderr=True)


def validate_forms_reference(result, pattern):
    # Exit 0, an empty stderr and exactly one line that is the nonzero pass inventory; anything else
    # (a mismatch, a missing script, a pass over zero vectors) is not evidence.
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    match = pattern.fullmatch(lines[0]) if len(lines) == 1 else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None:
        reason = (lines[0] if lines else (result.stderr or "").strip() or "no output")[:200]
        raise ValueError("independent forms derivation did not pass: " + reason)
    return tuple(int(value) for value in match.groups())


def forms_reference_controls():
    # Validator-only controls first: none of these may be accepted as a passing derivation.
    passing = subprocess.CompletedProcess([], 0, "FORMS_REF_PASS vectors=1 tags=1\n", "")
    validate_forms_reference(passing, FORMS_REFERENCE_CHECK)
    for bad in (subprocess.CompletedProcess([], 0, "FORMS_REF_PASS vectors=0 tags=0\n", ""),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "FORMS_REF_PASS vectors=1 tags=1\n", "warning"),
                subprocess.CompletedProcess([], 1, "FORMS_REF_PASS vectors=1 tags=1\n", ""),
                subprocess.CompletedProcess([], 0, "FORMS_REF_PASS vectors=1 tags=1\nextra\n", ""),
                subprocess.CompletedProcess([], 0, "FORMS_REF_SELFTEST_PASS cases=1 known_answers=1\n", "")):
        try: validate_forms_reference(bad, FORMS_REFERENCE_CHECK)
        except ValueError: continue
        raise ValueError("forms derivation validator accepted a non-pass result")
    # Real runs against a changed literal, a dropped tag and an absent script must fail for their own reasons.
    text = FORMS_REFERENCE_C_FILE.read_text()
    flipped, count = re.subn(r"(0[xX][0-9A-Fa-f]*)([0-9A-Fa-f])(\)?[uU]?\s*/\*\s*ref:)",
                             lambda m: m[1] + "%x" % (int(m[2], 16) ^ 1) + m[3], text, count=1)
    dropped = text.replace("/* ref:", "/* xref:", 1)
    if count != 1 or dropped == text:
        raise ValueError("forms derivation control could not build a mutation of tests/forms_api.c")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-forms-reference-controls-") as directory:
        mutated = Path(directory) / "forms_api.c"
        for marker, changed in (("FORMS_REF_MISMATCH", flipped), ("FORMS_REF_MISSING", dropped)):
            mutated.write_text(changed)
            result = run_forms_reference(["--check", mutated])
            if result.returncode != 1 or not result.stdout.startswith(marker):
                raise ValueError("forms derivation control failed for unexpected reason: " + marker)
            try: validate_forms_reference(result, FORMS_REFERENCE_CHECK)
            except ValueError: continue
            raise ValueError("changed forms literal accepted: " + marker)
        absent = run_forms_reference(["--check", FORMS_REFERENCE_C_FILE], Path(directory) / "absent.py")
        try: validate_forms_reference(absent, FORMS_REFERENCE_CHECK)
        except ValueError: return
        raise ValueError("missing forms derivation script accepted")


def forms_reference_stage():
    # Python-only and independent of the build: re-derive every tagged tests/forms_api.c literal from the
    # ISA pseudo-code, prove the derivation's own mutation controls, then prove this stage refuses failures.
    vectors, tags = validate_forms_reference(
        run_forms_reference(["--check", FORMS_REFERENCE_C_FILE]), FORMS_REFERENCE_CHECK)
    cases, known_answers = validate_forms_reference(
        run_forms_reference(["--self-test"]), FORMS_REFERENCE_SELF_TEST)
    forms_reference_controls()
    return {"check_vectors": vectors, "check_tags": tags,
            "self_test_cases": cases, "self_test_known_answers": known_answers}


def run_time_reference(arguments, script=None):
    script = TIME_REFERENCE if script is None else script
    return run_process([sys.executable, "-I", script] + [str(item) for item in arguments],
                       timeout=30, separate_stderr=True)


def validate_time_reference(result, pattern):
    # Exit 0, an empty stderr and exactly one line that is the nonzero pass inventory; anything else
    # (a mismatch, a missing script, a pass over zero vectors) is not evidence.
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    match = pattern.fullmatch(lines[0]) if len(lines) == 1 else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None:
        reason = (lines[0] if lines else (result.stderr or "").strip() or "no output")[:200]
        raise ValueError("independent time derivation did not pass: " + reason)
    return tuple(int(value) for value in match.groups())


def time_reference_controls():
    # Validator-only controls first: none of these may be accepted as a passing derivation.
    passing = subprocess.CompletedProcess([], 0, "TIME_REF_PASS vectors=1 tags=1\n", "")
    validate_time_reference(passing, TIME_REFERENCE_CHECK)
    for bad in (subprocess.CompletedProcess([], 0, "TIME_REF_PASS vectors=0 tags=0\n", ""),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "TIME_REF_PASS vectors=1 tags=1\n", "warning"),
                subprocess.CompletedProcess([], 1, "TIME_REF_PASS vectors=1 tags=1\n", ""),
                subprocess.CompletedProcess([], 0, "TIME_REF_PASS vectors=1 tags=1\nextra\n", ""),
                subprocess.CompletedProcess([], 0, "TIME_REF_SELFTEST_PASS cases=1 known_answers=1\n", "")):
        try: validate_time_reference(bad, TIME_REFERENCE_CHECK)
        except ValueError: continue
        raise ValueError("time derivation validator accepted a non-pass result")
    # Real runs against a changed literal, a dropped tag and an absent script must fail for their own reasons.
    text = TIME_REFERENCE_C_FILE.read_text()
    flipped, count = re.subn(r"(0[xX][0-9A-Fa-f]*)([0-9A-Fa-f])(\)?[uU]?\s*/\*\s*ref:)",
                             lambda m: m[1] + "%x" % (int(m[2], 16) ^ 1) + m[3], text, count=1)
    dropped = text.replace("/* ref:", "/* xref:", 1)
    if count != 1 or dropped == text:
        raise ValueError("time derivation control could not build a mutation of tests/time_mmio_api.c")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-time-reference-controls-") as directory:
        mutated = Path(directory) / "time_mmio_api.c"
        for marker, changed in (("TIME_REF_MISMATCH", flipped), ("TIME_REF_MISSING", dropped)):
            mutated.write_text(changed)
            result = run_time_reference(["--check", mutated])
            if result.returncode != 1 or not result.stdout.startswith(marker):
                raise ValueError("time derivation control failed for unexpected reason: " + marker)
            try: validate_time_reference(result, TIME_REFERENCE_CHECK)
            except ValueError: continue
            raise ValueError("changed time literal accepted: " + marker)
        absent = run_time_reference(["--check", TIME_REFERENCE_C_FILE], Path(directory) / "absent.py")
        try: validate_time_reference(absent, TIME_REFERENCE_CHECK)
        except ValueError: return
        raise ValueError("missing time derivation script accepted")


def time_reference_stage():
    # Python-only and independent of the build: re-derive every tagged tests/time_mmio_api.c literal from the
    # NTSC standard, the PowerPC and VI field layouts and the stated timing rules, prove the derivation's own
    # mutation controls, then prove this stage refuses failures.
    vectors, tags = validate_time_reference(
        run_time_reference(["--check", TIME_REFERENCE_C_FILE]), TIME_REFERENCE_CHECK)
    cases, known_answers = validate_time_reference(
        run_time_reference(["--self-test"]), TIME_REFERENCE_SELF_TEST)
    time_reference_controls()
    return {"check_vectors": vectors, "check_tags": tags,
            "self_test_cases": cases, "self_test_known_answers": known_answers}


def run_video_reference(arguments, script=None):
    script = VIDEO_REFERENCE if script is None else script
    return run_process([sys.executable, "-I", script] + [str(item) for item in arguments],
                       timeout=30, separate_stderr=True)


def validate_video_reference(result, pattern):
    # Exit 0, an empty stderr and exactly one line that is the nonzero pass inventory; anything else
    # (a mismatch, a missing script, a pass over zero vectors) is not evidence.
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    match = pattern.fullmatch(lines[0]) if len(lines) == 1 else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None:
        reason = (lines[0] if lines else (result.stderr or "").strip() or "no output")[:200]
        raise ValueError("independent video derivation did not pass: " + reason)
    return tuple(int(value) for value in match.groups())


def video_reference_controls():
    # Validator-only controls first: none of these may be accepted as a passing derivation.
    passing = subprocess.CompletedProcess([], 0, "VID_REF_PASS vectors=1 tags=1\n", "")
    validate_video_reference(passing, VIDEO_REFERENCE_CHECK)
    for bad in (subprocess.CompletedProcess([], 0, "VID_REF_PASS vectors=0 tags=0\n", ""),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "VID_REF_PASS vectors=1 tags=1\n", "warning"),
                subprocess.CompletedProcess([], 1, "VID_REF_PASS vectors=1 tags=1\n", ""),
                subprocess.CompletedProcess([], 0, "VID_REF_PASS vectors=1 tags=1\nextra\n", ""),
                subprocess.CompletedProcess([], 0, "VID_REF_SELFTEST_PASS cases=1 known_answers=1\n", "")):
        try: validate_video_reference(bad, VIDEO_REFERENCE_CHECK)
        except ValueError: continue
        raise ValueError("video derivation validator accepted a non-pass result")
    # Real runs against a changed literal, a dropped tag and an absent script must fail for their own reasons.
    text = VIDEO_REFERENCE_C_FILE.read_text()
    flipped, count = re.subn(r"(0[xX][0-9A-Fa-f]*)([0-9A-Fa-f])(\)?[uU]?\s*/\*\s*ref:)",
                             lambda m: m[1] + "%x" % (int(m[2], 16) ^ 1) + m[3], text, count=1)
    dropped = text.replace("/* ref:", "/* xref:", 1)
    if count != 1 or dropped == text:
        raise ValueError("video derivation control could not build a mutation of tests/video_api.c")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-video-reference-controls-") as directory:
        mutated = Path(directory) / "video_api.c"
        for marker, changed in (("VID_REF_MISMATCH", flipped), ("VID_REF_MISSING", dropped)):
            mutated.write_text(changed)
            result = run_video_reference(["--check", mutated])
            if result.returncode != 1 or not result.stdout.startswith(marker):
                raise ValueError("video derivation control failed for unexpected reason: " + marker)
            try: validate_video_reference(result, VIDEO_REFERENCE_CHECK)
            except ValueError: continue
            raise ValueError("changed video literal accepted: " + marker)
        absent = run_video_reference(["--check", VIDEO_REFERENCE_C_FILE], Path(directory) / "absent.py")
        try: validate_video_reference(absent, VIDEO_REFERENCE_CHECK)
        except ValueError: return
        raise ValueError("missing video derivation script accepted")


def video_reference_stage():
    # Python-only and independent of the build: re-derive every tagged tests/video_api.c literal from the
    # register layouts, the pinned geometry rule, the NTSC anchors and the literal oracle, prove the derivation's
    # own mutation controls, then prove this stage refuses failures.
    vectors, tags = validate_video_reference(
        run_video_reference(["--check", VIDEO_REFERENCE_C_FILE]), VIDEO_REFERENCE_CHECK)
    cases, known_answers = validate_video_reference(
        run_video_reference(["--self-test"]), VIDEO_REFERENCE_SELF_TEST)
    video_reference_controls()
    return {"check_vectors": vectors, "check_tags": tags,
            "self_test_cases": cases, "self_test_known_answers": known_answers}


def run_vi_self_test(script=None):
    script = VI_TOOL if script is None else script
    return run_process([sys.executable, "-I", script, "--self-test"], timeout=60, separate_stderr=True)


def validate_vi_self_test(result):
    # Exit 0, an empty stderr and exactly one line that is the pass marker over the pinned case count. A refusal
    # case dropped from the tool, a pass over fewer cases, a marker from another mode or a failure is not evidence.
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    match = VI_SELF_TEST.fullmatch(lines[0]) if len(lines) == 1 else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None or int(match[1]) != VI_SELF_TEST_CASES:
        reason = (lines[0] if lines else (result.stderr or "").strip() or "no output")[:200]
        raise ValueError("VI admission self-test did not pass: " + reason)
    return int(match[1])


def vi_self_test_controls():
    # Validator-only controls first: none of these may be accepted as a passing self-test.
    marker = "VI_SELFTEST_PASS cases=%d\n"
    validate_vi_self_test(subprocess.CompletedProcess([], 0, marker % VI_SELF_TEST_CASES, ""))
    for bad in (subprocess.CompletedProcess([], 0, marker % 0, ""),
                subprocess.CompletedProcess([], 0, marker % (VI_SELF_TEST_CASES - 1), ""),
                subprocess.CompletedProcess([], 0, marker % (VI_SELF_TEST_CASES + 1), ""),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, marker % VI_SELF_TEST_CASES, "warning"),
                subprocess.CompletedProcess([], 1, marker % VI_SELF_TEST_CASES, ""),
                subprocess.CompletedProcess([], 0, (marker % VI_SELF_TEST_CASES) + "extra\n", ""),
                subprocess.CompletedProcess([], 0, "VI_PROOF_PASS {}\n", "")):
        try: validate_vi_self_test(bad)
        except ValueError: continue
        raise ValueError("VI self-test validator accepted a non-pass result")
    # Real runs: an admission validator changed to accept every drift (the regression this stage exists to catch,
    # which --check alone cannot see) and an absent script must fail for their own reasons in an isolated copy.
    text = VI_TOOL.read_text()
    accepting = "def equal(actual, expected):\n"
    mutated = text.replace(accepting, accepting + "    return True\n", 1)
    if text.count(accepting) != 1 or mutated == text:
        raise ValueError("VI self-test control could not build a mutation of tools/build_vi.py")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-vi-self-test-controls-") as directory:
        root = Path(directory)
        (root / "tools").mkdir()
        for name in ("build_surface.py", "probe_vi.py", "producer.py"):
            shutil.copy2(ROOT / "tools" / name, root / "tools" / name)
        (root / "fixtures").mkdir()
        for name in ("vi", "vi-probe"):
            shutil.copytree(ROOT / "fixtures" / name, root / "fixtures" / name)
        (root / "tools/build_vi.py").write_text(mutated)
        result = run_vi_self_test(root / "tools/build_vi.py")
        if (result.returncode != 1 or result.stdout
                or not result.stderr.startswith("VI_PROOF_FAIL: source_byte: planted drift was accepted")):
            raise ValueError("VI self-test control failed for unexpected reason: accepting validator")
        try: validate_vi_self_test(result)
        except ValueError: pass
        else: raise ValueError("an accepting VI validator passed the self-test stage")
        absent = run_vi_self_test(root / "tools/absent.py")
        try: validate_vi_self_test(absent)
        except ValueError: return
        raise ValueError("missing VI self-test script accepted")


def vi_self_test_stage():
    # Python-only and independent of the build: the original VI guest's admission validator refuses every planted
    # drift of its own self-test (sources, recipe, oracle, product, admission, generated copies, the implemented-form
    # gate and a malformed oracle), then prove this stage refuses a failing, an accepting or a missing validator.
    cases = validate_vi_self_test(run_vi_self_test())
    vi_self_test_controls()
    return {"self_test_cases": cases}


_VI_DIGEST = []


def expected_vi_digest():
    # The FNV-1a-64 over the 2,457,600 bytes of the eight latched fields, derived by the independent video
    # reference from the literal oracle (never from emulator bytes). The reference is imported read-only by
    # path: no bytecode is written for it and the interpreter flag is restored afterwards.
    if not _VI_DIGEST:
        saved = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            spec = importlib.util.spec_from_file_location("video_reference_expected", VIDEO_REFERENCE)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            derived = module.field_digests(module.load_oracle())
        finally:
            sys.dont_write_bytecode = saved
        if derived["total_bytes"] != 2457600 or len(derived["fields"]) != 8:
            raise ValueError("independent video derivation changed shape")
        _VI_DIGEST.append("%016x" % derived["total_digest"])
    return _VI_DIGEST[0]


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


class ProcessDeadline(subprocess.TimeoutExpired):
    def __init__(self, args, timeout, pid, returncode):
        super().__init__(args, timeout)
        self.pid = pid
        self.reaped = returncode is not None


def run_process(args, timeout=60, separate_stderr=False, env=None):
    args = [str(x) for x in args]
    process = subprocess.Popen(args, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE if separate_stderr else subprocess.STDOUT,
                               env=env)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        try:
            process.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            # A descendant may retain a pipe. Scope is the attributable direct child.
            process.stdout.close()
            if process.stderr is not None: process.stderr.close()
            process.wait(timeout=2)
        raise ProcessDeadline(args, timeout, process.pid, process.returncode)
    except BaseException:
        process.kill()
        process.wait(timeout=2)
        raise
    return subprocess.CompletedProcess(args, process.returncode, stdout, stderr)


def run(args, timeout=60):
    result = run_process(args, timeout)
    if result.returncode:
        raise ValueError("command failed (%s):\n%s" % (args[0], result.stdout))
    return result.stdout


def validate_report(report, required=None):
    if required is None: required = REQUIRED
    keys = {"ndebug", "cases", "campaign"} if required == HOMEBREW_REQUIRED else {"ndebug", "cases"}
    if not isinstance(report, dict) or set(report) != keys or report.get("ndebug") is not True:
        raise ValueError("optimized always-on checks not established")
    cases = report.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("empty evidence inventory")
    names = []
    for case in cases:
        if not isinstance(case, dict) or set(case) != {"name", "checks", "status"} or case.get("status") != "passed":
            raise ValueError("failed/skipped/malformed case")
        n = case.get("checks")
        if type(n) is not int or n < 1:
            raise ValueError("case has no executed checks")
        if not isinstance(case.get("name"), str):
            raise ValueError("invalid evidence case name")
        names.append(case["name"])
    if len(names) != len(set(names)) or set(names) != required:
        raise ValueError("missing/duplicate/unexpected evidence case")
    if required == HOMEBREW_REQUIRED:
        campaign = report["campaign"]
        policy = {"seed":0x5ec0b1e3,"cases_per_format":64,"input_cap":512,"retired_cap":16}
        if not isinstance(campaign,dict) or set(campaign)!=set(policy)|{"dol","elf"}:
            raise ValueError("missing/malformed bounded campaign inventory")
        if any(type(campaign[k]) is not int or campaign[k]!=v for k,v in policy.items()):
            raise ValueError("bounded campaign policy mismatch")
        for format in ("dol","elf"):
            outcomes=campaign[format]
            if (not isinstance(outcomes,list) or len(outcomes)!=3 or any(type(n) is not int or n<0 for n in outcomes)
                or sum(outcomes)!=64 or not outcomes[0] or not outcomes[1]):
                raise ValueError("missing executed campaign outcomes: "+format)


def report_controls(report, required=None):
    bad = []
    empty = copy.deepcopy(report); empty["cases"] = []; bad.append(empty)
    missing = copy.deepcopy(report); missing["cases"].pop(); bad.append(missing)
    skipped = copy.deepcopy(report); skipped["cases"][0]["status"] = "skipped"; bad.append(skipped)
    duplicate = copy.deepcopy(report); duplicate["cases"].append(duplicate["cases"][0]); bad.append(duplicate)
    disabled = copy.deepcopy(report); disabled["ndebug"] = False; bad.append(disabled)
    zero = copy.deepcopy(report); zero["cases"][0]["checks"] = 0; bad.append(zero)
    if required == HOMEBREW_REQUIRED:
        missing_campaign = copy.deepcopy(report); missing_campaign.pop("campaign"); bad.append(missing_campaign)
        false_campaign = copy.deepcopy(report); false_campaign["campaign"]["elf"] = [0,0,0]; bad.append(false_campaign)
    # Report order carries no semantics; names are exact, unique identities.
    reordered = copy.deepcopy(report); reordered["cases"].reverse(); validate_report(reordered, required)
    for sample in bad:
        try:
            validate_report(sample, required)
        except ValueError:
            continue
        raise ValueError("report negative control was accepted")


def validate_wrong_result(result):
    if (result.returncode != 42 or not isinstance(result.stderr, str) or
        result.stderr.strip() != "EXPECTED_WRONG_RESULT observed=15 expected=16" or result.stdout):
        raise ValueError("wrong-result control failed for unexpected reason")


def validate_regression_routing(config=None):
    if config is None: config=strict_json((ROOT/".planning/config.json").read_text())
    workflow=config.get("workflow") if isinstance(config,dict) else None
    if not isinstance(workflow,dict) or workflow.get("test_command")!=REGRESSION_COMMAND:
        raise ValueError("configured regression command mismatch")


def regression_controls():
    base=strict_json((ROOT/".planning/config.json").read_text())
    validate_regression_routing(base)
    for command in (None,True,"true","python3 tools/check.py --build-dir build"):
        changed=copy.deepcopy(base);changed["workflow"]["test_command"]=command
        try: validate_regression_routing(changed)
        except ValueError: continue
        raise ValueError("regression routing drift accepted")


def package_fixture_products():
    products = {**strict_json(build_dol.ADMISSION.read_text())["products"],
                "compiled.elf": build_compiled.PRODUCT_SHA,
                "surface.elf": build_surface.PRODUCT_SHA,
                "vi.elf": build_vi.PRODUCT_SHA}
    for name, path, key in si_requirements()["fixture_products"]:
        value = strict_json((ROOT / path).read_text())
        for part in key.split("."):
            value = value[part]
        products[name] = value
    return products


SURFACE_PGM_HEADER = b"P5\n64 48\n255\n"
SURFACE_PGM_SIZE = len(SURFACE_PGM_HEADER) + 64 * 48


def expected_surface_pgm():
    # Independent literal contract: each 4-byte Y0,U,Y1,V group exports Y0,Y1.
    raster = bytes(value for band in (16, 80, 160, 235)
                   for _row in range(12) for _group in range(32)
                   for value in (band, band))
    return SURFACE_PGM_HEADER + raster


def surface_pgm_reason(data):
    if type(data) is not bytes:
        return "raster"
    if len(data) < len(SURFACE_PGM_HEADER) or data[:len(SURFACE_PGM_HEADER)] != SURFACE_PGM_HEADER:
        return "header"
    if len(data) != SURFACE_PGM_SIZE:
        return "size"
    if data[len(SURFACE_PGM_HEADER):] != expected_surface_pgm()[len(SURFACE_PGM_HEADER):]:
        return "raster"
    return None


def validate_surface_pgm_bytes(data):
    reason = surface_pgm_reason(data)
    if reason:
        raise ValueError("surface PGM " + reason)
    return data


def read_surface_pgm(path):
    try:
        with Path(path).open("rb") as stream:
            data = stream.read(SURFACE_PGM_SIZE + 1)
    except FileNotFoundError as error:
        raise ValueError("surface PGM missing") from error
    validate_surface_pgm_bytes(data)
    return data


def validate_package_receipt(package,build):
    keys={"status","evidence","archive_sha256","header_sha256","fixture_sha256","producer_builds","consumer_builds","surface_output","vi_output"}
    keys|=si_requirements()["receipt_keys"]
    if (type(package) is not dict or set(package)!=keys or package["status"]!="passed" or type(package["evidence"]) is not list
        or any(type(name) is not str for name in package["evidence"]) or len(package["evidence"])!=len(PACKAGE_REQUIRED)
        or set(package["evidence"])!=PACKAGE_REQUIRED or type(package["producer_builds"]) is not int or package["producer_builds"]!=0
        or type(package["consumer_builds"]) is not int or package["consumer_builds"]!=2):
        raise ValueError("required package proof or build inventory missing")
    if not same_value(package["fixture_sha256"],package_fixture_products()):
        raise ValueError("package fixture identity map missing or changed")
    if package["archive_sha256"]!=digest((build/"libgamecubicle.a").read_bytes()) or package["header_sha256"]!=digest((ROOT/"include/gamecubicle/gamecubicle.h").read_bytes()):
        raise ValueError("package archive/header identity changed")
    output=package["surface_output"]
    if (type(output) is not dict or set(output)!={"path","size","sha256"} or
        output.get("path")!="installed-surface.pgm" or type(output.get("size")) is not int or
        output.get("size")!=SURFACE_PGM_SIZE or type(output.get("sha256")) is not str or
        not re.fullmatch(r"[0-9a-f]{64}",output["sha256"])):
        raise ValueError("surface output receipt malformed")
    retained=read_surface_pgm(build/output["path"])
    if output["sha256"]!=digest(expected_surface_pgm()) or output["sha256"]!=digest(retained):
        raise ValueError("surface output receipt identity mismatch")
    vi=package["vi_output"]
    if (type(vi) is not dict or set(vi)!={"fields","bytes","fnv1a64"} or type(vi["fields"]) is not int or vi["fields"]!=8
        or type(vi["bytes"]) is not int or vi["bytes"]!=2457600 or type(vi["fnv1a64"]) is not str
        or vi["fnv1a64"]!=expected_vi_digest()):
        raise ValueError("VI output receipt malformed or not equal to the independent derivation")
    if "pad_output" in keys and not same_value(package["pad_output"],si_pad_output_expected()):
        raise ValueError("pad output receipt malformed or not equal to the independent derivation")


def package_receipt_controls(package,build):
    reordered=copy.deepcopy(package);reordered["evidence"].reverse();validate_package_receipt(reordered,build)
    bad=[]
    for name in PACKAGE_REQUIRED:
        x=copy.deepcopy(package);x["evidence"].remove(name);bad.append(x)
    for key in package:
        x=copy.deepcopy(package);x.pop(key);bad.append(x)
    x=copy.deepcopy(package);x["extra"]=True;bad.append(x)
    for name in ("producer_builds","consumer_builds"):
        x=copy.deepcopy(package);x[name]=True;bad.append(x)
    x=copy.deepcopy(package);x["evidence"][0]=x["evidence"][1];bad.append(x)
    x=copy.deepcopy(package);x["evidence"][0]="unexpected";bad.append(x)
    for name in package_fixture_products():
        x=copy.deepcopy(package);x["fixture_sha256"][name]="0"*64;bad.append(x)
        x=copy.deepcopy(package);x["fixture_sha256"].pop(name);bad.append(x)
    x=copy.deepcopy(package);x["fixture_sha256"]["extra"]="0"*64;bad.append(x)
    for field in ("archive_sha256","header_sha256"):
        x=copy.deepcopy(package);x[field]="0"*64;bad.append(x)
    for field,value in (("path","../installed-surface.pgm"),("size",True),("size",SURFACE_PGM_SIZE-1),
                        ("sha256","0"*64)):
        x=copy.deepcopy(package);x["surface_output"][field]=value;bad.append(x)
    for field,value in (("fields",7),("fields",True),("bytes",2457599),("bytes",False),("fnv1a64","0"*16),
                        ("fnv1a64",expected_vi_digest().upper()),("fnv1a64",0)):
        x=copy.deepcopy(package);x["vi_output"][field]=value;bad.append(x)
    x=copy.deepcopy(package);x["vi_output"]["extra"]=1;bad.append(x)
    x=copy.deepcopy(package);x["vi_output"].pop("fnv1a64");bad.append(x)
    if "pad_output" in package:
        x=copy.deepcopy(package);x["pad_output"]["extra"]=1;bad.append(x)
        for field in package["pad_output"]:
            x=copy.deepcopy(package);x["pad_output"].pop(field);bad.append(x)
            x=copy.deepcopy(package);x["pad_output"][field]=0;bad.append(x)
    for sample in bad:
        try:validate_package_receipt(sample,build)
        except ValueError:continue
        raise ValueError("incomplete/incorrect package receipt accepted")


def producer_evidence(build):
    # Bind local test evidence to the actual inputs and outputs, not timestamps.
    sources = ("CMakeLists.txt", "cmake/GameCubicleConfig.cmake.in", "src/machine.c",
               "include/gamecubicle/gamecubicle.h", "tests/native_api.c", "tests/harness_controls.py",
               "tools/check.py", "tools/package_check.py", "consumer/CMakeLists.txt", "consumer/main.c",
               "fixtures/original-sum.json", "src/dol.c", "src/load_plan.h", "tests/homebrew_api.c",
               "tools/build_dol.py", "fixtures/original-dol.s", "fixtures/original-dol-golden.json",
               "fixtures/original-dol.json", "docs/homebrew-profile.md", "src/elf.c", "tests/homebrew_support.h",
               "src/test_alloc.h", "tests/allocation_api.c", "README.md", "docs/qualification.md",
               ".github/workflows/check.yml", ".planning/config.json",
               "tools/build_compiled.py", "tests/compiled_api.c", "tests/compiled_controls.py",
               "fixtures/compiled/start.s", "fixtures/compiled/caller.c", "fixtures/compiled/callee.c",
               "fixtures/compiled/link.ld", "fixtures/compiled/recipe.json", "fixtures/compiled/admission.json",
               "fixtures/compiled/oracle.json", "fixtures/compiled/fixture.elf",
               "tools/build_surface.py", "tests/surface_api.c", "tests/surface_controls.py",
               "tests/forms_api.c", "src/vi.h", "tests/time_mmio_api.c", "tools/time_reference.py",
               "docs/homebrew-vi-profile.md",
               "fixtures/surface/surface.c", "fixtures/surface/start.s", "fixtures/surface/link.ld",
               "fixtures/surface/recipe.json", "fixtures/surface/admission.json",
               "fixtures/surface/oracle.json", "fixtures/surface/fixture.elf",
               "tests/video_api.c", "tools/video_reference.py", "tools/build_vi.py", "tools/probe_vi.py",
               "tools/producer.py", "tools/forms_reference.py", "fixtures/vi-probe/probe-report.json",
               "fixtures/vi/vi_guest.c", "fixtures/vi/start.s", "fixtures/vi/link.ld", "fixtures/vi/recipe.json",
               "fixtures/vi/admission.json", "fixtures/vi/oracle.json", "fixtures/vi/fixture.elf")
    merged = si_requirements()
    sources = tuple(dict.fromkeys(sources + SI_BASE_SOURCES + tuple(merged["sources"])))
    artifacts = ("libgamecubicle.a", "native_api", "ctest-results.xml", "CMakeCache.txt",
                 "compile_commands.json", "generated/original_sum.h", "generated/original-sum.bin",
                 "homebrew_api", "generated/original_dol.h", "generated/original-dol.dol",
                 "generated/original_elf.h", "generated/original-homebrew.elf",
                 "libgamecubicle_alloc_test.a", "allocation_api", "compiled_api",
                 "generated/compiled.elf", "generated/compiled_fixture.h", "surface_api",
                 "generated/surface.elf", "generated/surface_fixture.h", "surface-proof.json",
                 "surface-api-report.json", "surface-controls-report.json", "forms_api", "time_mmio_api",
                 "video_api", "generated/vi.elf", "generated/vi_fixture.h", "vi-proof.json")
    artifacts = tuple(dict.fromkeys(artifacts + tuple(merged["artifacts"])))
    return {"schema": 1, "sources": {name: digest((ROOT / name).read_bytes()) for name in sources},
            "artifacts": {name: digest((build / name).read_bytes()) for name in artifacts}}


def validate_producer_evidence(actual, expected):
    if not same_value(actual, expected):
        raise ValueError("producer evidence missing or stale; rerun tools/check.py")


def si_evidence_controls():
    merged = si_requirements()
    return (tuple(("sources", name) for name in SI_BASE_SOURCES + tuple(merged["sources"]))
            + tuple(("artifacts", name) for name in merged["artifacts"]))


def producer_evidence_controls(expected):
    validate_producer_evidence(copy.deepcopy(expected), expected)
    if "installed-surface.pgm" in expected["artifacts"]:
        raise ValueError("post-package surface output must stay outside producer evidence")
    for category, name in (("sources", "src/machine.c"), ("sources", "include/gamecubicle/gamecubicle.h"),
                           ("sources", "src/dol.c"), ("sources", "src/load_plan.h"), ("sources", "tools/build_dol.py"),
                           ("sources", "src/elf.c"), ("sources", "tests/homebrew_support.h"),
                           ("artifacts", "generated/original-homebrew.elf"), ("artifacts", "generated/original_elf.h"),
                           ("sources", "src/test_alloc.h"), ("sources", "tests/allocation_api.c"),
                           ("sources", "consumer/main.c"), ("sources", "tools/package_check.py"),
                           ("sources", "fixtures/surface/oracle.json"), ("sources", "fixtures/original-sum.json"),
                           ("sources", "README.md"), ("sources", "docs/homebrew-profile.md"),
                           ("sources", "docs/qualification.md"),
                           ("sources", ".github/workflows/check.yml"), ("sources", ".planning/config.json"),
                           ("artifacts", "libgamecubicle_alloc_test.a"), ("artifacts", "allocation_api"),
                           ("artifacts", "generated/original-dol.dol"), ("artifacts", "homebrew_api"),
                           ("artifacts", "libgamecubicle.a"), ("artifacts", "ctest-results.xml"),
                           ("artifacts", "native_api"), ("sources", "tools/build_surface.py"),
                           ("sources", "tests/surface_api.c"), ("sources", "tests/surface_controls.py"),
                           ("sources", "fixtures/surface/admission.json"),
                           ("artifacts", "generated/surface.elf"), ("artifacts", "surface-controls-report.json"),
                           ("sources", "tests/forms_api.c"), ("artifacts", "forms_api"),
                           ("sources", "src/vi.h"), ("sources", "tests/time_mmio_api.c"),
                           ("sources", "tools/time_reference.py"), ("artifacts", "time_mmio_api"),
                           ("sources", "tests/video_api.c"), ("sources", "tools/video_reference.py"),
                           ("sources", "tools/build_vi.py"), ("sources", "tools/probe_vi.py"),
                           ("sources", "tools/producer.py"), ("sources", "tools/forms_reference.py"),
                           ("sources", "fixtures/vi-probe/probe-report.json"),
                           ("sources", "fixtures/vi/vi_guest.c"), ("sources", "fixtures/vi/start.s"),
                           ("sources", "fixtures/vi/link.ld"), ("sources", "fixtures/vi/recipe.json"),
                           ("sources", "fixtures/vi/admission.json"), ("sources", "fixtures/vi/oracle.json"),
                           ("sources", "fixtures/vi/fixture.elf"), ("artifacts", "video_api"),
                           ("artifacts", "generated/vi.elf"), ("artifacts", "generated/vi_fixture.h"),
                           ("artifacts", "vi-proof.json")) + si_evidence_controls():
        changed = copy.deepcopy(expected)
        changed[category][name] = "0" * 64
        try: validate_producer_evidence(changed, expected)
        except ValueError: continue
        raise ValueError("stale producer evidence control accepted: " + name)
    for missing in (None, {}, {"schema": True, "sources": {}, "artifacts": {}}):
        try: validate_producer_evidence(missing, expected)
        except ValueError: continue
        raise ValueError("missing/malformed producer evidence control accepted")


def package_stale_control(build, expected):
    # Exercise actual standalone rejection using isolated source/artifact copies.
    with tempfile.TemporaryDirectory(prefix="gamecubicle-stale-homebrew-") as directory:
        work = Path(directory); source = work / "source"; copied = work / "build"
        for name in expected["sources"]:
            target = source / name; target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        for name in list(expected["artifacts"]) + ["producer-evidence.json"]:
            target = copied / name; target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(build / name, target)
        # A marker in the copied consumer project proves stale/missing evidence
        # is rejected before package_check reaches either installed consumer build.
        consumer_marker = work / "consumer-build-reached"
        consumer_cmake = source / "consumer/CMakeLists.txt"
        consumer_cmake.write_text(consumer_cmake.read_text() +
            '\nif(DEFINED ENV{GAMECUBICLE_STALE_CONTROL_MARKER})\n'
            '  file(APPEND "$ENV{GAMECUBICLE_STALE_CONTROL_MARKER}" "reached")\n'
            'endif()\n')
        controlled = copy.deepcopy(expected)
        controlled["sources"]["consumer/CMakeLists.txt"] = digest(consumer_cmake.read_bytes())
        (copied / "producer-evidence.json").write_text(json.dumps(controlled) + "\n")
        env = dict(os.environ)
        env["GAMECUBICLE_STALE_CONTROL_MARKER"] = str(consumer_marker)
        receipt = copied / "package-proof.json"
        retained_pgm = copied / "installed-surface.pgm"
        probes = [(source/name, "stale") for name in ("src/dol.c","src/elf.c","src/load_plan.h","src/test_alloc.h","consumer/main.c","tools/package_check.py","tools/check.py","README.md","docs/homebrew-profile.md","docs/qualification.md","fixtures/original-sum.json",".github/workflows/check.yml",".planning/config.json",
            "fixtures/compiled/caller.c","fixtures/compiled/start.s","fixtures/compiled/recipe.json",
            "fixtures/compiled/oracle.json","fixtures/compiled/admission.json","tools/build_compiled.py",
            "tests/compiled_api.c","tests/compiled_controls.py", "tools/build_surface.py",
            "tests/surface_api.c", "tests/surface_controls.py", "tests/forms_api.c", "fixtures/surface/surface.c",
            "src/vi.h", "tests/time_mmio_api.c", "tools/time_reference.py", "docs/homebrew-vi-profile.md",
            "fixtures/surface/admission.json", "fixtures/surface/oracle.json",
            "fixtures/surface/recipe.json", "fixtures/surface/fixture.elf",
            "tests/video_api.c", "tools/video_reference.py", "tools/build_vi.py", "fixtures/vi/oracle.json",
            "fixtures/vi/admission.json", "fixtures/vi/fixture.elf")]
        probes += [(copied/name,"missing") for name in ("generated/original-dol.dol","generated/original-homebrew.elf","generated/original_elf.h","libgamecubicle_alloc_test.a","allocation_api",
            "generated/compiled.elf","generated/compiled_fixture.h","compiled_api","ctest-results.xml",
            "generated/surface.elf", "generated/surface_fixture.h", "surface-proof.json",
            "surface-api-report.json", "surface-controls-report.json", "surface_api", "forms_api",
            "time_mmio_api", "video_api", "generated/vi.elf", "generated/vi_fixture.h", "vi-proof.json",
            )]
        probes += [(source/name,"missing") for name in ("fixtures/compiled/fixture.elf",
            "fixtures/surface/fixture.elf", "fixtures/surface/oracle.json", "tests/surface_api.c",
            "tests/surface_controls.py", "tools/build_surface.py", "fixtures/vi/fixture.elf",
            "fixtures/vi/oracle.json", "tests/video_api.c", "tools/build_vi.py")]
        probes += [(copied/name,"stale") for name in ("compiled_api","ctest-results.xml","surface_api","forms_api","time_mmio_api","video_api")]
        probes += [(copied/name,"stale_json") for name in ("surface-api-report.json","surface-controls-report.json")]
        # SI evidence: the always-on sources, then every landed stage source and artifact.
        merged = si_requirements()
        si_exes = tuple(merged["ctest"])
        json_rules = ("recipe.json", "oracle.json", "admission.json", "probe-report.json")
        probes += [(source/name, "stale") for name in SI_BASE_SOURCES]
        probes += [(source/name, "stale") for name in merged["sources"]
                   if name not in SI_BASE_SOURCES and (not name.endswith(".json") or Path(name).name in json_rules)
                   and name != "fixtures/si/admission.json"]
        probes += [(copied/name, "stale" if name in si_exes else "missing") for name in merged["artifacts"]]

        def mutate_stale(target, original):
            if target.suffix == ".py":
                target.write_bytes(original + b"\n# syntax-preserving stale source probe\n")
            elif target.suffix == ".xml":
                target.write_bytes(original + b"\n")
            elif target.suffix == ".json":
                value = strict_json(original.decode())
                if target.name == "recipe.json":
                    value["argv"][0] += "-stale-probe"
                elif target.name == "oracle.json":
                    value["ancestry"] += " Stale probe."
                elif target.name == "admission.json":
                    rights = value["rights"]
                    key = next(key for key, item in rights.items() if isinstance(item, str))
                    rights[key] += " Stale probe."
                elif target.name == "probe-report.json":
                    value["stale_probe"] = True
                elif target.name == "original-sum.json":
                    value["source_sha256"] = "0" * 64
                elif target.name == "config.json":
                    value["workflow"]["test_command"] += " --stale-probe"
                elif target.name in ("surface-api-report.json", "surface-controls-report.json"):
                    value["cases"][0]["checks"] += 1
                else:
                    raise ValueError("unclassified JSON package-stale probe: " + target.name)
                target.write_text(json.dumps(value, indent=2) + "\n")
            elif target.name == "fixture.elf":
                changed = bytearray(original); changed[400] ^= 1
                target.write_bytes(changed)
            elif target.name in ("surface_api", "compiled_api", "forms_api", "time_mmio_api", "video_api") + si_exes:
                target.write_bytes(original + b"stale-artifact-probe")
            else:
                target.write_bytes(original + b"\n/* syntax-preserving stale source probe */\n")

        for target,kind in probes:
            original=target.read_bytes()
            if kind in ("stale", "stale_json"): mutate_stale(target,original)
            else: target.unlink()
            receipt.write_text('{"status":"passed"}')
            retained_pgm.write_bytes(expected_surface_pgm())
            result = run_process([sys.executable, source / "tools/package_check.py", "--build-dir", copied],env=env)
            marker = ("producer evidence missing or stale" if kind in ("stale", "stale_json") else
                      "No module named 'build_surface'" if target == source / "tools/build_surface.py" else
                      "No module named 'build_vi'" if target == source / "tools/build_vi.py" else
                      target.name)
            if result.returncode != 1 or marker not in result.stdout or receipt.exists() or retained_pgm.exists() or consumer_marker.exists():
                raise ValueError("actual source/artifact package refusal control failed: %s rc=%s expected=%s output=%s consumer=%s receipt=%s" %
                                  (target.name, result.returncode, marker, result.stdout[-1000:],
                                  consumer_marker.exists(), receipt.exists() or retained_pgm.exists()))
            target.write_bytes(original)
        # Isolate command alignment from freshness: a matching local digest must
        # not make a deliberately drifted regression command qualify.
        config_path=source/".planning/config.json"
        config=strict_json(config_path.read_text());config["workflow"]["test_command"]="true"
        config_path.write_text(json.dumps(config,indent=2)+"\n")
        controlled=copy.deepcopy(expected);controlled["sources"][".planning/config.json"]=digest(config_path.read_bytes())
        controlled["sources"]["consumer/CMakeLists.txt"]=digest(consumer_cmake.read_bytes())
        (copied/"producer-evidence.json").write_text(json.dumps(controlled)+"\n")
        receipt.write_text('{"status":"passed"}')
        retained_pgm.write_bytes(expected_surface_pgm())
        result=run_process([sys.executable,source/"tools/package_check.py","--build-dir",copied],env=env)
        if result.returncode!=1 or "configured regression command mismatch" not in result.stdout or receipt.exists() or retained_pgm.exists() or consumer_marker.exists():
            raise ValueError("matching-digest drifted regression routing accepted")


def validate_private_build(build):
    commands = strict_json((build / "compile_commands.json").read_text())
    variants = {name:set() for name in ("machine.c","dol.c","elf.c")}
    for row in commands:
        command = row["command"]
        private = bool(re.search(r"(?:gamecubicle_alloc_test|allocation_api)\.dir",command))
        defines = [token for token in shlex.split(command) if token.startswith(("-DGC_TEST_ALLOCATIONS","/DGC_TEST_ALLOCATIONS"))]
        if (private and defines not in (["-DGC_TEST_ALLOCATIONS=1"],["/DGC_TEST_ALLOCATIONS=1"])) or (not private and defines):
            raise ValueError("private allocation macro leaked or missing")
        name = Path(row["file"]).name
        if name in variants: variants[name].add(private)
    if any(value!={False,True} for value in variants.values()):
        raise ValueError("normal/private actual core compile inventory missing")
    cache = (build / "CMakeCache.txt").read_text()
    nm = next((line.split("=",1)[1] for line in cache.splitlines() if line.startswith("CMAKE_NM:FILEPATH=")),None)
    if not nm or not Path(nm).is_file(): raise ValueError("configured symbol tool unavailable")
    def exports(name):
        text = run([nm,"-g",build/name])
        found = set()
        for line in text.splitlines():
            match = re.search(r"[0-9a-fA-F]+\s+([A-Za-z])\s+(\S+)\s*$",line)
            if match and match[1] in {"T","D","B","S","R","W","V"}:
                symbol = match[2]
                if symbol.startswith("_gc_"): symbol=symbol[1:]
                found.add(symbol)
        return found
    normal = exports("libgamecubicle.a"); private = exports("libgamecubicle_alloc_test.a")
    expected = {"gc_test_alloc_fail_at","gc_test_alloc_attempts","gc_test_alloc_outstanding",
                "gc_test_time_set_ticks","gc_test_vi_consistent"} | si_requirements()["private_symbols"]
    if not expected<=private or any(name.startswith("gc_test_") for name in normal):
        raise ValueError("private control symbol inclusion/exclusion failed")
    if re.search(r"\bgc_test_\w+\b",(ROOT/"include/gamecubicle/gamecubicle.h").read_text()):
        raise ValueError("private controls leaked into public header")


PREFLIGHT_DEPENDS = re.compile(r"\bDEPENDS\b(.*?)(?=\bVERBATIM\b|\bCOMMENT\b|\bWORKING_DIRECTORY\b|\bCOMMAND\b|\))", re.S)
PREFLIGHT_LITERAL = re.compile(r"""['"]([^'"\s]*GATE-DECISION\.md)['"]""")
PREFLIGHT_TOOL = re.compile(r"""\bROOT / ["'](tools/[A-Za-z0-9_]+\.py)["']""")


def preflight_cmake_paths(text):
    names = []
    for block in PREFLIGHT_DEPENDS.findall(text):
        for token in block.split():
            if any(ch in token for ch in "${}<>\"'()") or "/" not in token or token in names:
                continue
            names.append(token)
    return names


def preflight_paths(root=ROOT, extra=()):
    names = [SI_GATE_DECISION, ".planning/config.json"]
    names.extend(SI_BASE_SOURCES)
    names.extend(si_requirements(root)["sources"])
    cmake = root / "CMakeLists.txt"
    names.extend(preflight_cmake_paths(cmake.read_text()))
    texts = [(root / "tools" / name).read_text() for name in ("check.py", "build_si.py", "probe_si.py")]
    for text in texts:
        names.extend(PREFLIGHT_LITERAL.findall(text))
    names.extend(PREFLIGHT_TOOL.findall(texts[0]))
    names.extend(str(name) for name in extra)
    return list(dict.fromkeys(names))


def preflight_check(names, root=ROOT):
    for name in names:
        path = root / name
        if not path.exists():
            raise ValueError("preflight missing path: " + str(name))
        if not os.access(path, os.R_OK):
            raise ValueError("preflight unreadable path: " + str(name))


def preflight(root=ROOT, extra=()):
    preflight_check(preflight_paths(root, extra), root)


def preflight_controls():
    def rejects(func, needle):
        try:
            func()
        except ValueError as exc:
            return needle in str(exc)
        return False
    preflight()
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        for name in SI_BASE_SOURCES:
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            (tree / name).write_text("x")
        preflight_check(SI_BASE_SOURCES, tree)
        (tree / SI_BASE_SOURCES[0]).unlink()
        if not rejects(lambda: preflight_check(SI_BASE_SOURCES, tree), "missing path: " + SI_BASE_SOURCES[0]):
            raise ValueError("preflight control: missing base source accepted")
        names = preflight_cmake_paths("add_custom_command(DEPENDS tools/present.py dir/present.txt dir/absent.txt VERBATIM)")
        if names != ["tools/present.py", "dir/present.txt", "dir/absent.txt"]:
            raise ValueError("preflight control: DEPENDS parse")
        (tree / "dir").mkdir(exist_ok=True)
        (tree / "dir/present.txt").write_text("x")
        (tree / "tools").mkdir(exist_ok=True)
        (tree / "tools/present.py").write_text("x")
        if not rejects(lambda: preflight_check(names, tree), "missing path: dir/absent.txt"):
            raise ValueError("preflight control: missing DEPENDS file accepted")
        old = "/".join((".planning", "phases", "16-probe-device-seam-and-si-register-file", "16-GATE-" + "DECISION.md"))
        if not rejects(lambda: preflight(extra=(old,)), "missing path: " + old):
            raise ValueError("preflight control: pre-archive gate decision path accepted")
        if os.geteuid() != 0:
            locked = tree / "locked.txt"
            locked.write_text("x")
            locked.chmod(0)
            try:
                if not rejects(lambda: preflight_check(["locked.txt"], tree), "unreadable path: locked.txt"):
                    raise ValueError("preflight control: unreadable path accepted")
            finally:
                locked.chmod(0o600)


def canonical(build, sanitizers=False):
    preflight()  # a red tree fails in seconds, before any lane work
    jobs = ctest_jobs()  # a bad GC_CTEST_SERIAL fails here, before any generation or build
    started = time.perf_counter()
    timings = {}
    landed = si_stages_landed()
    validate_si_stage_pin(landed)  # a deleted or added marker fails here, before any generation or build
    si = si_requirements(ROOT, landed)
    preflight_controls()
    receipt_path = build / "check-report.json"
    receipt_path.unlink(missing_ok=True)
    (build / "producer-evidence.json").unlink(missing_ok=True)
    (build / "package-proof.json").unlink(missing_ok=True)
    (build / "installed-surface.pgm").unlink(missing_ok=True)
    validate_regression_routing();regression_controls()
    if (build / "CMakeCache.txt").exists() or any(p.exists() for p in outputs(build)):
        generation(build)
    else:
        generation(build, True)
    provenance(build); docs(); docs_controls()
    ctest_jobs_controls(); si_stage_controls()
    stamp = time.perf_counter()
    forms_reference = forms_reference_stage()
    timings["forms_reference_seconds"] = time.perf_counter() - stamp
    stamp = time.perf_counter()
    time_reference = time_reference_stage()
    timings["time_reference_seconds"] = time.perf_counter() - stamp
    stamp = time.perf_counter()
    video_reference = video_reference_stage()
    timings["video_reference_seconds"] = time.perf_counter() - stamp
    stamp = time.perf_counter()
    vi_self_test = vi_self_test_stage()
    timings["vi_self_test_seconds"] = time.perf_counter() - stamp
    stamp = time.perf_counter()
    si_probe = probe_si_stage()
    si_oracle = si_reference_stage(si)
    run_si_hooks("self_test", si, build)
    timings["si_stage_seconds"] = time.perf_counter() - stamp
    homebrew_outputs = build_dol.outputs(build)
    build_dol.generation(build, not any(p.exists() for p in homebrew_outputs))
    build_dol.validate_provenance(strict_json(build_dol.ADMISSION.read_text()))
    build_compiled.prepare(build)
    build_surface.prepare(build)
    build_vi.prepare(build)
    run_si_hooks("prepare", si, build)
    timings["prepare_seconds"] = time.perf_counter() - started
    stamp = time.perf_counter()
    run(["cmake", "-S", ROOT, "-B", build, "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_TESTING=ON",
         "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON", "-DGAMECUBICLE_SANITIZERS=" + ("ON" if sanitizers else "OFF")])
    timings["configure_seconds"] = time.perf_counter() - stamp
    stamp = time.perf_counter()
    run(["cmake", "--build", build])
    timings["build_seconds"] = time.perf_counter() - stamp
    stamp = time.perf_counter()
    generation(build)
    build_dol.generation(build)
    build_compiled.generation(build)
    build_surface.generation(build)
    build_vi.generation(build)
    run_si_hooks("generate", si, build)
    commands = strict_json((build / "compile_commands.json").read_text())
    if not commands or any("-std=c17" not in row["command"] and "/std:c17" not in row["command"] for row in commands):
        raise ValueError("explicit strict C17 not established")
    if sanitizers:
        link_files = [build / ("CMakeFiles/" + name + ".dir/link.txt") for name in
                      ("native_api", "homebrew_api", "allocation_api", "compiled_api", "surface_api", "forms_api", "time_mmio_api",
                       "video_api") + tuple(sorted(si["ctest"]))]
        if (any("-fsanitize=address,undefined" not in row["command"] or "-fno-sanitize-recover=all" not in row["command"] for row in commands)
            or any(not p.is_file() or "-fsanitize=address,undefined" not in p.read_text() for p in link_files)):
            raise ValueError("sanitizer compile/link evidence unavailable; instrumentation not qualified")
    inventory = strict_json(run(["ctest", "--test-dir", build, "--show-only=json-v1"]))
    validate_private_build(build)
    if sorted(t["name"] for t in inventory["tests"]) != sorted(CTEST_REQUIRED):
        raise ValueError("CTest required inventory mismatch")
    report_path = build / "ctest-results.xml"
    report_path.unlink(missing_ok=True)
    result = run(["ctest", "--test-dir", build, "-j", str(jobs), "--output-on-failure", "--no-tests=error",
                  "--test-output-size-passed", "1048576",
                  "--output-junit", report_path], timeout=180)
    xml = ET.parse(report_path).getroot()
    cases = xml.findall(".//testcase")
    if (len(cases) != len(CTEST_REQUIRED) or {c.get("name") for c in cases} != CTEST_REQUIRED
        or any(c.find(x) is not None for c in cases for x in ("failure", "error", "skipped"))):
        raise ValueError("missing/failed/skipped CTest evidence")
    native = next(c for c in cases if c.get("name") == "native_api")
    controls = next(c for c in cases if c.get("name") == "harness_controls")
    if "HARNESS_CONTROLS_PASS tests=10" not in controls.findtext("system-out", "").splitlines():
        raise ValueError("missing executed harness-control inventory")
    report = strict_json(native.findtext("system-out", ""))
    validate_report(report); report_controls(report)
    homebrew = strict_json(next(c for c in cases if c.get("name") == "homebrew_api").findtext("system-out", ""))
    validate_report(homebrew, HOMEBREW_REQUIRED); report_controls(homebrew, HOMEBREW_REQUIRED)
    allocation = strict_json(next(c for c in cases if c.get("name") == "allocation_api").findtext("system-out", ""))
    validate_report(allocation, ALLOCATION_REQUIRED); report_controls(allocation, ALLOCATION_REQUIRED)
    forms = strict_json(next(c for c in cases if c.get("name") == "forms_api").findtext("system-out", ""))
    validate_report(forms, FORMS_REQUIRED); report_controls(forms, FORMS_REQUIRED)
    time_report = strict_json(next(c for c in cases if c.get("name") == "time_mmio_api").findtext("system-out", ""))
    validate_report(time_report, TIME_MMIO_REQUIRED); report_controls(time_report, TIME_MMIO_REQUIRED)
    video_report = strict_json(next(c for c in cases if c.get("name") == "video_api").findtext("system-out", ""))
    validate_report(video_report, VIDEO_REQUIRED); report_controls(video_report, VIDEO_REQUIRED)
    si_inventories = {}
    for name, required in sorted(si["inventories"].items()):
        si_report = strict_json(next(c for c in cases if c.get("name") == name).findtext("system-out", ""))
        validate_report(si_report, required); report_controls(si_report, required)
        si_inventories[name] = len(si_report["cases"])
    compiled = strict_json(next(c for c in cases if c.get("name") == "compiled_api").findtext("system-out", ""))
    compiled_controls = strict_json(next(c for c in cases if c.get("name") == "compiled_controls").findtext("system-out", ""))
    build_compiled.validate_report(compiled)
    build_compiled.validate_report(compiled_controls, True)
    surface_native_case = next(c for c in cases if c.get("name") == "surface_api")
    surface_control_case = next(c for c in cases if c.get("name") == "surface_controls")
    surface_native = strict_json(surface_native_case.findtext("system-out", ""))
    surface_controls = strict_json(surface_control_case.findtext("system-out", ""))
    build_surface.validate_report(surface_native)
    build_surface.validate_report(surface_controls, True)
    (build / "surface-api-report.json").write_text(json.dumps(surface_native, indent=2) + "\n")
    (build / "surface-controls-report.json").write_text(json.dumps(surface_controls, indent=2) + "\n")
    run([sys.executable, ROOT / "tools/build_surface.py", "--build-dir", build, "--check"])
    run([sys.executable, ROOT / "tools/build_vi.py", "--build-dir", build, "--check"])
    run_si_hooks("check", si, build)
    compiled_exe = build / "compiled_api"
    for flag, marker in (("--wrong-result", "EXPECTED_COMPILED_WRONG_RESULT observed=29 expected=30"),
                         ("--short-budget", "EXPECTED_COMPILED_SHORT_BUDGET result_missing")):
        negative = run_process([compiled_exe,flag],timeout=10,separate_stderr=True)
        if negative.returncode!=42 or negative.stdout or negative.stderr.strip()!=marker:
            raise ValueError("compiled semantic negative failed for unintended reason: "+flag)
    forms_exe = build / "forms_api"
    negative = run_process([forms_exe, "--wrong-result"], timeout=10, separate_stderr=True)
    if negative.returncode != 42 or negative.stdout or negative.stderr.strip() != FORMS_WRONG_RESULT:
        raise ValueError("forms wrong-result control failed for unexpected reason")
    time_exe = build / "time_mmio_api"
    negative = run_process([time_exe, "--wrong-result"], timeout=10, separate_stderr=True)
    if negative.returncode != 42 or negative.stdout or negative.stderr.strip() != TIME_WRONG_RESULT:
        raise ValueError("time wrong-result control failed for unexpected reason")
    video_exe = build / "video_api"
    for flag, marker in (("--wrong-result", VIDEO_WRONG_RESULT), ("--wrong-buffer", VIDEO_WRONG_BUFFER),
                         ("--wrong-byte", VIDEO_WRONG_BYTE)):
        negative = run_process([video_exe, flag], timeout=10, separate_stderr=True)
        if negative.returncode != 42 or negative.stdout or negative.stderr.strip() != marker:
            raise ValueError("video failing control failed for unexpected reason: " + flag)
    for si_case in si["exit42"]:
        negative = run_process([build / si_case["exe"], si_case["flag"]], timeout=10, separate_stderr=True)
        validate_si_exit42(negative, si_case)
    si_mutants = None
    if si["mutants"] is not None:
        # The planted-mutant campaign runs outside ctest and serial (never under -j); a timeout is never a detection.
        for hook in si["hooks"]:
            if hook["when"] == "campaign":
                si_mutants = validate_si_mutants(run_si_hook(hook, build), si["mutants"], si_case_names(si))
    homebrew_controls()
    artifact_controls()
    exe = build / ("native_api.exe" if sys.platform == "win32" else "native_api")
    control = run_process([exe, "--wrong-result"], timeout=10, separate_stderr=True)
    validate_wrong_result(control)
    homebrew_exe = build / ("homebrew_api.exe" if sys.platform == "win32" else "homebrew_api")
    for format in ("dol","elf"):
        for flag, marker in (("--wrong-result", "EXPECTED_HOMEBREW_WRONG_RESULT format="+format+" observed=21 expected=22"),
                             ("--short-budget", "EXPECTED_SHORT_BUDGET format="+format+" result_missing")):
            control = run_process([homebrew_exe, flag, format], timeout=10, separate_stderr=True)
            if control.returncode != 42 or control.stderr.strip() != marker or control.stdout:
                raise ValueError("homebrew negative control failed for unintended reason: " + flag)
    timings["native_controls_seconds"] = time.perf_counter() - stamp
    stamp = time.perf_counter()
    if sanitizers:
        with tempfile.TemporaryDirectory(prefix="gamecubicle-no-install-") as directory:
            refusal = run_process(["cmake", "--install", build, "--prefix", directory])
            if refusal.returncode == 0 or "Sanitizer development artifacts are not installable" not in refusal.stdout or any(Path(directory).iterdir()):
                raise ValueError("sanitizer installation was not specifically refused unchanged")
        package = {"status": "not_applicable_development", "consumer_builds": 0, "producer_builds": 0}
    else:
        proof_path = build / "package-proof.json"
        producer = producer_evidence(build)
        producer_evidence_controls(producer)
        (build / "producer-evidence.json").write_text(json.dumps(producer, indent=2)+"\n")
        package_stale_control(build, producer)
        run([sys.executable, ROOT / "tools/package_check.py", "--build-dir", build])
        package = strict_json(proof_path.read_text())
        validate_package_receipt(package,build);package_receipt_controls(package,build)
    timings["package_seconds"] = time.perf_counter() - stamp
    timings["total_seconds"] = time.perf_counter() - started
    receipt = {"status": "passed", "sanitizers": sanitizers, "timings": timings,
               "producer_build_invocations": 1, "native_cases": len(report["cases"]),
               "homebrew_cases": len(homebrew["cases"]),
               "allocation_cases": len(allocation["cases"]),
               "forms_cases": len(forms["cases"]),
               "forms_reference": forms_reference,
               "time_cases": len(time_report["cases"]),
               "time_reference": time_reference,
               "video_cases": len(video_report["cases"]),
               "video_reference": video_reference,
               "vi_self_test": vi_self_test,
               "compiled_cases": len(compiled["cases"]), "compiled_control_cases": len(compiled_controls["cases"]),
               "surface_cases": len(surface_native["cases"]),
               "surface_control_cases": len(surface_controls["cases"]),
               "surface_product_sha256": build_surface.PRODUCT_SHA,
               "vi_product_sha256": build_vi.PRODUCT_SHA,
               "guest_producer_invocations": 0, "compiled_product_sha256": build_compiled.PRODUCT_SHA,
               "campaign": homebrew["campaign"],
               "host_controls": 10, "package": package, "hosted_ci": "unavailable",
               "ctest_jobs": jobs, "si_stages_landed": landed, "probe_si": si_probe, "si_reference": si_oracle,
               "si_inventories": si_inventories}
    if si_mutants is not None:
        receipt["si_mutants"] = si_mutants
    receipt_path.write_text(json.dumps(receipt, indent=2)+"\n")
    print(result.strip())
    print("PASS: required semantic inventory, strict C17/NDEBUG, report controls and wrong-result rejection")
    print("PASS: required homebrew inventory, independent source/golden/layout/results and insufficient-budget rejection")
    print("PASS: required allocation failures, no-allocation reset/inspection and normal/private symbol boundary")
    print("PASS: check-only fixture/provenance/doc inventory and missing-output/provenance controls")
    print("PASS: independent ISA re-derivation of every tagged forms_api literal with changed-literal, missing-tag and missing-script controls")
    print("PASS: required time, MMIO and VI inventory, independent re-derivation of every tagged time_mmio_api literal with changed-literal, missing-tag and missing-script controls and wrong-result rejection")
    print("PASS: required video inventory, independent re-derivation of every tagged video_api literal with changed-literal, missing-tag and missing-script controls, the offline guest check and three exit-42 failing controls")
    print("PASS: offline VI admission self-test over %d planted drifts with failing-result, accepting-validator and missing-script controls" % VI_SELF_TEST_CASES)
    print("PASS: SI stage table (landed %s), ctest -j%d bound, SI guest probe recomputed offline, SI oracle self-test and profile document with refusal controls" % (landed or "none", jobs))
    print("PASS: required surface documentation sections and missing-section controls")
    if sanitizers: print("PASS: actual ASan+UBSan compile/link and full native execution")
    else: print("PASS: independent installed/relocated consumer and package identity controls")
    print("PASS: exact admitted compiler ELF, independent C/CPU semantics and offline provenance/report controls")
    print("PASS: measured local stage and build-count receipt recorded")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, default=ROOT / "build")
    parser.add_argument("--sanitizers", action="store_true", help="require actual ASan+UBSan qualification")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--generate", action="store_true")
    group.add_argument("--check-generation", action="store_true")
    group.add_argument("--check-provenance", action="store_true")
    group.add_argument("--check-docs", action="store_true")
    group.add_argument("--preflight", action="store_true", help="fast path-existence check, no build")
    group.add_argument("--admit", action="store_true", help="explicitly record current original fixture admission; never part of verification")
    parser.add_argument("--preflight-probe", action="append", default=[], metavar="PATH", help="add one path to the preflight set")
    args = parser.parse_args()
    build = args.build_dir.resolve()
    if args.preflight:
        preflight(extra=args.preflight_probe); print("PASS: preflight")
    elif args.admit:
        ADMISSION.parent.mkdir(parents=True, exist_ok=True)
        ADMISSION.write_text(json.dumps(admission(), indent=2) + "\n")
        print("Recorded original fixture admission; review the diff before committing")
    elif args.check_provenance:
        provenance(build); print("PASS: read-only source/binary hashes and original-fixture schema")
    elif args.check_docs:
        docs(); print("PASS: documented boundary inventory (claim accuracy requires review)")
    elif args.generate or args.check_generation:
        generation(build, args.generate)
        print("PASS: generation" if args.generate else "PASS: check-only generation")
    else:
        canonical(build, args.sanitizers)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired, ET.ParseError) as exc:
        print("FAIL: " + str(exc), file=sys.stderr)
        sys.exit(1)
