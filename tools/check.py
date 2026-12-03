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
                 "no calibrated color", "no hardware timing",
                 ("no interrupts, audio or PAL", "no interrupts on homebrew-vi-1 or earlier profiles, no audio or PAL"))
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
              ("no SI interrupt delivery", "no SI interrupt delivery on homebrew-si-1 or earlier profiles"),
              "no libogc or retail compatibility claim")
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


# Phase 19 batched admission constants (GATE-02). The closed prefix is the six v0.6 stage ids in table order: the
# tracked pin may only append later stages, so a prefix marker deleted together with its pin line fails the gate.
SI_CLOSED_PREFIX = ("16a", "16b", "17", "18", "18g", "18m")
SI_CLOSED_PREFIX_MESSAGE = "SI closed stage prefix missing or reordered"
SI_PROOF_PAYLOAD = {"status": "passed", "guest_producer_invocations": 0}
SI_REFERENCE_SCRIPT = "tools/si_reference.py"
IRQ_REFERENCE_SCRIPT = "tools/irq_reference.py"
IRQ_REFERENCE_CHECK = re.compile(r"IRQ_REF_PASS vectors=([1-9][0-9]*) tags=([1-9][0-9]*)")
IRQ_REFERENCE_SELF_TEST = re.compile(r"IRQ_REF_SELFTEST_PASS cases=([1-9][0-9]*) known_answers=([1-9][0-9]*)")
PROBE_IRQ_CHECK = re.compile(r"PROBE_IRQ_CHECK_PASS (\{.*\})")
PROBE_IRQ_SELF_TEST = re.compile(r"PROBE_IRQ_SELFTEST_PASS cases=([1-9][0-9]*)")
IRQ_PROOF_LINE = re.compile(r"IRQ_PROOF_PASS (\{.*\})")
IRQ_BUILD_SELF_TEST = re.compile(r"IRQ_BUILD_SELFTEST_PASS cases=([1-9][0-9]*)")
# Per reference script: the pass and self-test patterns and the markers of the changed-literal and dropped-tag
# controls. Only the SI script owns a profile document check; a script is exercised only when a landed stage names it.
REFERENCE_KINDS = {
    SI_REFERENCE_SCRIPT: {"check": SI_REFERENCE_CHECK, "self_test": SI_REFERENCE_SELF_TEST,
                          "mismatch": "SI_REF_MISMATCH", "missing": "SI_REF_MISSING", "label": "SI"},
    IRQ_REFERENCE_SCRIPT: {"check": IRQ_REFERENCE_CHECK, "self_test": IRQ_REFERENCE_SELF_TEST,
                           "mismatch": "IRQ_REF_MISMATCH", "missing": "IRQ_REF_MISSING", "label": "IRQ"}}
# Receipt keys with an independent derivation and the label of their failure message (derivations: RECEIPT_DERIVATIONS).
RECEIPT_KEY_LABELS = {"pad_output": "pad", "irq_output": "irq"}
PACKAGE_RECEIPT_BASE_KEYS = {"status", "evidence", "archive_sha256", "header_sha256", "fixture_sha256",
                             "producer_builds", "consumer_builds", "surface_output", "vi_output"}
SI_LANDING_ORDERS = {
    "dec-proceeds": ("19p", "19o", "19i", "19f", "19d", "19c", "19s", "19l", "20l", "20n", "21u", "21g", "21m", "21d"),
    "dec-moved": ("19p", "19o", "19i", "19f", "19d", "19s", "19l", "19c", "20l", "20n", "21u", "21g", "21m", "21d")}


class Floor(frozenset):
    """A required case-name set that a report may exceed (a superset passes, a missing name never does)."""


def phrase_alternatives(entry):
    # A phrase gate is a string or a tuple of alternatives; a document satisfies it when it holds any alternative.
    return (entry,) if isinstance(entry, str) else tuple(entry)


def phrase_present(text, entry):
    return any(alternative in text for alternative in phrase_alternatives(entry))


def si_stage(id, marker, requires=None, ctest=(), inventories=None, exit42=(), reference=(),
             private_symbols=(), sources=(), artifacts=(), docs=None, phrases=None, package=(),
             receipt_keys=(), fixture_products=(), hooks=(), mutants=None, globs=(), reference_script=None,
             campaign_key=None):
    return {"id": id, "marker": marker, "requires": requires, "ctest": tuple(ctest),
            "inventories": dict(inventories or {}), "exit42": tuple(exit42), "reference": tuple(reference),
            "private_symbols": tuple(private_symbols), "sources": tuple(sources), "artifacts": tuple(artifacts),
            "docs": dict(docs or {}), "phrases": dict(phrases or {}), "package": tuple(package),
            "receipt_keys": tuple(receipt_keys), "fixture_products": tuple(fixture_products),
            "hooks": tuple(hooks), "mutants": mutants, "globs": tuple(globs),
            "reference_script": reference_script or SI_REFERENCE_SCRIPT, "campaign_key": campaign_key}


def si_regex_controls(*flags_and_tags):
    return tuple({"exe": exe, "flag": flag, "mode": "regex", "text": tag} for exe, flag, tag in flags_and_tags)


# Phase 19 to 21 rows (GATE-02): inert marker-gated data transcribed one-to-one from 19-ADMISSION-CONTRACT.md. A row
# lands only when its marker file exists, so nothing below changes a v0.6 receipt or evidence value.
def irq_test_stage(id, name, requires, floor, flags, sources=(), **extra):
    return si_stage(id, "tests/%s.c" % name, requires=requires, ctest=(name,), inventories={name: Floor(floor)},
                    exit42=si_regex_controls(*((name, flag, tag) for flag, tag in flags)),
                    reference=("tests/%s.c" % name,), reference_script=IRQ_REFERENCE_SCRIPT,
                    sources=("tests/%s.c" % name,) + tuple(sources), artifacts=(name,), **extra)


IRQ_PROBE_VERDICTS = frozenset({"within-cut", "over-cut"})
IRQ_PACKAGE = ("initial_irq", "relocated_irq", "irq_native_inventory", "irq_offline_generation",
               "irq_fixture_identity", "irq_output_identity", "irq_cross_guest_equal", "irq_wrong_split_refused",
               "irq_wrong_profile_refused", "irq_starved_isr_guarded", "irq_partition_replay", "irq_counter_control")
IRQ_MUTANT_REQUIRED = {"unmutated_control", "ee_gate", "vector_offset", "srr0_off4", "srr1_restore", "rfi_no_msr",
                       "mask_polarity", "edge_vs_level_ext", "level_vs_edge_dec", "dec_reload", "prio_swap",
                       "entry_keeps_ee", "ack_not_cleared", "delivery_late", "refused_state_leak"}
IRQ_PROFILE_DOC = "docs/homebrew-int-profile.md"
IRQ_PROFILE_HEADINGS = ("Scope and non-claims", "Exception model", "Registers and forms", "Lines and PI",
                        "Oracle and independence", "Project-defined choices and conflicts", "Verification inventory",
                        "libogc first contact", "Sources")
IRQ_PROFILE_PHRASES = ("spec-derived", "hardware-unverified", "rule-following, not hardware accuracy",
                       "delivery latency zero is a project rule", "no libogc or retail compatibility claim",
                       "only external and decrementer exceptions vector")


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
                     "pattern": SI_PROOF_LINE,
                     "payload": SI_PROOF_PAYLOAD},
                    {"script": "tools/build_si.py", "when": "generate",
                     "args": ("--build-dir", "{B}", "--generate-outputs"), "pattern": SI_PROOF_LINE,
                     "payload": SI_PROOF_PAYLOAD},
                    {"script": "tools/build_si.py", "when": "check", "args": ("--build-dir", "{B}", "--check"),
                     "pattern": SI_PROOF_LINE,
                     "payload": SI_PROOF_PAYLOAD},
                    {"script": "tools/build_si.py", "when": "self_test", "args": ("--self-test",),
                     "pattern": SI_BUILD_SELF_TEST})),
    si_stage("18m", "tools/si_mutants.py", requires="17", sources=("tools/si_mutants.py",),
             mutants=SI_MUTANT_REQUIRED, campaign_key="si_mutants",
             hooks=({"script": "tools/si_mutants.py", "when": "campaign", "isolated": True, "timeout": 900,
                     "args": ("--build-dir", "{B}", "--campaign")},)),
    # Phase 19 rows.
    si_stage("19p", "fixtures/irq-probe/gate-decision.json",
             sources=("tools/probe_irq.py", "fixtures/irq-probe/guest.c", "fixtures/irq-probe/start.s",
                      "fixtures/irq-probe/link.ld", "fixtures/irq-probe/probe-report.json",
                      "fixtures/irq-probe/probe.elf", "fixtures/irq-probe/gate-decision.json"),
             hooks=({"script": "tools/probe_irq.py", "when": "self_test", "isolated": True, "args": ("--self-test",),
                     "pattern": PROBE_IRQ_SELF_TEST, "sample": "PROBE_IRQ_SELFTEST_PASS cases=7"},
                    {"script": "tools/probe_irq.py", "when": "check", "isolated": True, "args": ("--check",),
                     "pattern": PROBE_IRQ_CHECK,
                     "payload": {"cut_verdict": IRQ_PROBE_VERDICTS, "guest_producer_invocations": 0},
                     "sample": 'PROBE_IRQ_CHECK_PASS {"cut_verdict": "within-cut", "guest_producer_invocations": 0}'})),
    si_stage("19o", "tools/irq_reference.py", requires="19p", sources=("tools/irq_reference.py",),
             hooks=({"script": "tools/irq_reference.py", "when": "self_test", "isolated": True,
                     "args": ("--self-test",), "pattern": IRQ_REFERENCE_SELF_TEST,
                     "sample": "IRQ_REF_SELFTEST_PASS cases=30 known_answers=12"},)),
    irq_test_stage("19i", "int_api", "19o",
                   ("int_profile_caps", "int_legacy_sums", "int_tracer_roundtrip", "int_wrong_profile_refusal"),
                   (("--wrong-result", "INT_WRONG_RESULT"),),
                   sources=("src/interrupt.h", "src/test_int.h"),
                   private_symbols=("gc_test_int_state_hash", "gc_test_int_snapshot", "gc_test_int_set_line"),
                   globs=("src/interrupt*.h",)),
    irq_test_stage("19f", "int_forms_api", "19i",
                   ("int_forms_encodings", "int_msr_classes", "int_msr_reserved_masked", "int_mtmsr_refused_unchanged",
                    "int_rfi_masks", "int_spr_srr_roundtrip", "int_neighbour_refusals", "int_legacy_form_refusals"),
                   (("--wrong-result", "INT_FORMS_WRONG_RESULT"),)),
    irq_test_stage("19d", "int_delivery_api", "19f",
                   ("int_delivery_ee_gate", "int_delivery_srr0_cases", "int_delivery_entry_masks",
                    "int_delivery_zero_cost", "int_delivery_level_reentry", "int_delivery_storm_bound",
                    "int_delivery_terminal_state", "int_delivery_other_faults_sticky",
                    "int_delivery_vector_content_fault", "int_delivery_ee_enable_timing"),
                   (("--wrong-result", "INT_DELIVERY_WRONG_RESULT"),)),
    irq_test_stage("19s", "int_split_api", "19d",
                   ("int_split_cut_boundary", "int_split_cut_ee_enable", "int_split_cut_rfi",
                    "int_split_one_instruction", "int_split_random", "int_split_wrong_split",
                    "int_split_storm_ticks", "int_split_static_assertions"),
                   (("--wrong-result", "INT_SPLIT_WRONG_RESULT"), ("--wrong-split", "INT_SPLIT_WRONG_SPLIT"))),
    irq_test_stage("19l", "int_lifecycle_api", "19s",
                   ("int_life_reset", "int_life_load_equals_reset", "int_life_failed_ops_hash", "int_life_pads_kept",
                    "int_life_alloc_counts", "int_life_alloc_failure_five_profiles", "int_life_state_fuzz",
                    "int_life_seam_absence"),
                   (("--wrong-result", "INT_LIFE_WRONG_RESULT"),)),
    # 19c (decrementer) requires 19d, not 19l: it lands before 19s and 19l when the DEC gate proceeds and after them
    # when it moves to Phase 20; the DEC-deadline partition cases live here so 19s never depends on DEC.
    irq_test_stage("19c", "int_dec_api", "19d",
                   ("int_dec_reset_value", "int_dec_closed_form", "int_dec_deadline_edges", "int_dec_latch_no_cancel",
                    "int_dec_sign_bit_refusal", "int_dec_rebase_seam", "int_dec_priority_external_first",
                    "int_dec_stall_one_request", "int_dec_forms_refusals", "int_dec_split_cut_deadline"),
                   (("--wrong-result", "INT_DEC_WRONG_RESULT"),)),
    # Phase 20 rows.
    irq_test_stage("20l", "int_lines_api", "19l",
                   ("int_pi_registers", "int_pi_width_matrix", "int_pi_legacy_faults", "int_vi_line", "int_si_line",
                    "int_level_reentry", "int_vi_6c", "int_lines_split_invariance", "int_lines_wrong_split",
                    "int_lines_labels"),
                   (("--wrong-result", "INT_LINES_WRONG_RESULT"), ("--wrong-split", "INT_LINES_WRONG_SPLIT"))),
    irq_test_stage("20n", "int_state_api", "20l",
                   ("int_state_layout", "int_state_refusals", "int_state_values", "int_state_counters",
                    "int_state_consumers"),
                   (("--wrong-result", "INT_STATE_WRONG_RESULT"),)),
    # Phase 21 rows. 21g never lands under the PROBE-02 fallback and no other row may depend on it.
    irq_test_stage("21u", "irq_unit_api", "20n",
                   ("irq_unit_ee0_no_delivery", "irq_unit_ee_set_with_pending", "irq_unit_vector_ext",
                    "irq_unit_vector_dec", "irq_unit_srr0_next_instr", "irq_unit_srr1_msr_roundtrip",
                    "irq_unit_rfi_target_alignment", "irq_unit_level_ack_missing", "irq_unit_level_ack_one_of_two",
                    "irq_unit_dec_edge", "irq_unit_mask_off", "irq_unit_ext_over_dec", "irq_unit_reset_state",
                    "irq_unit_split_invariance", "irq_unit_late_enable_hang_guard", "irq_unit_starved_isr_guard",
                    "irq_unit_wrong_profile_refusal"),
                   (("--wrong-result", "IRQ_UNIT_WRONG_RESULT"),)),
    si_stage("21g", "fixtures/irq/admission.json", requires="21u", ctest=("irq_guest_api",),
             inventories={"irq_guest_api": Floor(("irq_guest_layout", "irq_guest_pixels", "irq_guest_rumble",
                                                  "irq_guest_cross_guest_equal", "irq_guest_split_invariance",
                                                  "irq_guest_controls"))},
             exit42=si_regex_controls(("irq_guest_api", "--wrong-byte", "IRQ_GUEST_WRONG_BYTE"),
                                      ("irq_guest_api", "--wrong-split", "IRQ_GUEST_WRONG_SPLIT")),
             reference=("tests/irq_guest_api.c",), reference_script=IRQ_REFERENCE_SCRIPT,
             sources=("fixtures/irq/admission.json", "tools/build_irq.py", "tests/irq_guest_api.c"),
             artifacts=("irq_guest_api", "generated/irq.elf", "generated/irq_fixture.h", "irq-proof.json"),
             package=IRQ_PACKAGE, receipt_keys=("irq_output",),
             fixture_products=(("irq.elf", "fixtures/irq/admission.json", "product.sha256"),),
             hooks=({"script": "tools/build_irq.py", "when": "prepare", "args": ("--build-dir", "{B}", "--prepare"),
                     "pattern": IRQ_PROOF_LINE, "payload": SI_PROOF_PAYLOAD,
                     "sample": 'IRQ_PROOF_PASS {"guest_producer_invocations": 0, "status": "passed"}'},
                    {"script": "tools/build_irq.py", "when": "generate",
                     "args": ("--build-dir", "{B}", "--generate-outputs"), "pattern": IRQ_PROOF_LINE,
                     "payload": SI_PROOF_PAYLOAD,
                     "sample": 'IRQ_PROOF_PASS {"guest_producer_invocations": 0, "status": "passed"}'},
                    {"script": "tools/build_irq.py", "when": "check", "args": ("--build-dir", "{B}", "--check"),
                     "pattern": IRQ_PROOF_LINE, "payload": SI_PROOF_PAYLOAD,
                     "sample": 'IRQ_PROOF_PASS {"guest_producer_invocations": 0, "status": "passed"}'},
                    {"script": "tools/build_irq.py", "when": "self_test", "args": ("--self-test",),
                     "pattern": IRQ_BUILD_SELF_TEST, "sample": "IRQ_BUILD_SELFTEST_PASS cases=3"})),
    si_stage("21m", "tools/irq_mutants.py", requires="21u", sources=("tools/irq_mutants.py",),
             mutants=IRQ_MUTANT_REQUIRED, campaign_key="irq_mutants",
             hooks=({"script": "tools/irq_mutants.py", "when": "campaign", "isolated": True, "timeout": 900,
                     "args": ("--build-dir", "{B}", "--campaign")},)),
    si_stage("21d", IRQ_PROFILE_DOC, requires="21u", sources=(IRQ_PROFILE_DOC,),
             docs={IRQ_PROFILE_DOC: IRQ_PROFILE_HEADINGS}, phrases={IRQ_PROFILE_DOC: IRQ_PROFILE_PHRASES}),
)
SI_HOOK_WHEN = ("prepare", "generate", "check", "self_test", "campaign")


def si_stage_table_problems(stages=SI_STAGES):
    problems = []
    seen = []
    campaign_keys = []
    reserved_keys = PACKAGE_RECEIPT_BASE_KEYS | {key for stage in stages for key in stage["receipt_keys"]}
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
        if any(hook.get("payload") is not None and (hook.get("pattern") is None or hook["pattern"].groups < 1)
               for hook in stage["hooks"]):
            problems.append("stage %s hook payload without a pattern group" % label)
        campaigns = [hook for hook in stage["hooks"] if hook["when"] == "campaign"]
        if stage["mutants"] is not None and (len(campaigns) != 1 or not stage["campaign_key"]):
            problems.append("stage %s mutant set without exactly one campaign hook and a campaign key" % label)
        if stage["mutants"] is None and (campaigns or stage["campaign_key"]):
            problems.append("stage %s campaign hook or key without a mutant set" % label)
        if stage["campaign_key"]:
            if stage["campaign_key"] in campaign_keys:
                problems.append("stage %s duplicate campaign key" % label)
            if stage["campaign_key"] in reserved_keys:
                problems.append("stage %s campaign key equals a package receipt key" % label)
            campaign_keys.append(stage["campaign_key"])
        if any(key not in RECEIPT_KEY_LABELS for key in stage["receipt_keys"]):
            problems.append("stage %s receipt key without a registered derivation" % label)
        if stage["reference"] and stage["reference_script"] not in REFERENCE_KINDS:
            problems.append("stage %s reference script unknown" % label)
        if any(not isinstance(name, str) or not name for name in stage["globs"]):
            problems.append("stage %s malformed glob" % label)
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


def validate_si_closed_prefix(landed):
    # The six v0.6 stage ids stay landed, in table order, whatever the tracked pin says (WR-02).
    if tuple(landed[:len(SI_CLOSED_PREFIX)]) != SI_CLOSED_PREFIX:
        raise ValueError(SI_CLOSED_PREFIX_MESSAGE)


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


def si_landed_checked(root=ROOT):
    # The landed set as canonical() consumes it: markers in table order, the closed prefix, then the tracked pin.
    landed = si_stages_landed(root)
    validate_si_closed_prefix(landed)  # the six v0.6 stages stay landed whatever the pin says
    validate_si_stage_pin(landed, root)  # a deleted or added marker fails here, before any generation or build
    return landed


def si_requirements(root=ROOT, landed=None, stages=SI_STAGES):
    landed = si_stages_landed(root, stages) if landed is None else list(landed)
    merged = {"ids": landed, "ctest": set(), "inventories": {}, "exit42": [], "reference": [],
              "private_symbols": set(), "sources": [], "artifacts": [], "docs": {}, "phrases": {},
              "package": set(), "receipt_keys": set(), "fixture_products": [], "hooks": [], "mutants": None,
              "globs": [], "campaigns": []}
    for stage in stages:
        if stage["id"] not in landed:
            continue
        merged["ctest"].update(stage["ctest"])
        merged["inventories"].update(stage["inventories"])
        merged["exit42"].extend(stage["exit42"])
        merged["reference"].extend((stage["reference_script"], name) for name in stage["reference"])
        merged["globs"].extend(stage["globs"])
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
            # One entry per landed campaign stage, each with its own required set, hook and receipt key. There is no
            # merged union of floors; "mutants" is the first landed campaign's set (18m, the v0.6 value) and nothing
            # validates against it.
            hook = next(item for item in stage["hooks"] if item["when"] == "campaign")
            merged["campaigns"].append({"id": stage["id"], "required": stage["mutants"], "hook": hook,
                                        "key": stage["campaign_key"]})
            if merged["mutants"] is None:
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


def validate_si_reference(result, pattern, label="SI"):
    # Exit 0, an empty stderr and exactly one line that is the nonzero pass inventory; anything else
    # (a mismatch, a missing script, a pass over zero vectors) is not evidence.
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    match = pattern.fullmatch(lines[0]) if len(lines) == 1 else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None:
        reason = (lines[0] if lines else (result.stderr or "").strip() or "no output")[:200]
        raise ValueError("independent %s derivation did not pass: %s" % (label, reason))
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


def si_reference_validator_controls(kind):
    # Validator-only controls first: none of these may be accepted as a passing derivation.
    stem = kind["mismatch"][:-len("_MISMATCH")]
    check, label = kind["check"], kind["label"]
    passing = subprocess.CompletedProcess([], 0, stem + "_PASS vectors=1 tags=1\n", "")
    validate_si_reference(passing, check, label)
    for bad in (subprocess.CompletedProcess([], 0, stem + "_PASS vectors=0 tags=0\n", ""),
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, stem + "_PASS vectors=1 tags=1\n", "warning"),
                subprocess.CompletedProcess([], 1, stem + "_PASS vectors=1 tags=1\n", ""),
                subprocess.CompletedProcess([], 0, stem + "_PASS vectors=1 tags=1\nextra\n", ""),
                subprocess.CompletedProcess([], 0, stem + "_SELFTEST_PASS cases=1 known_answers=1\n", "")):
        try: validate_si_reference(bad, check, label)
        except ValueError: continue
        raise ValueError("%s derivation validator accepted a non-pass result" % label)


def si_reference_controls(pairs):
    # pairs: (reference script, C test file) for every landed stage reference. The SI validator and document controls
    # always run; another script (the IRQ oracle) is exercised only when a landed stage names it.
    scripts = list(dict.fromkeys(script for script, _name in pairs))
    if SI_REFERENCE_SCRIPT not in scripts:
        scripts.insert(0, SI_REFERENCE_SCRIPT)
    for script in scripts:
        si_reference_validator_controls(REFERENCE_KINDS[script])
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
        for script, name in pairs:
            kind = REFERENCE_KINDS[script]
            label = kind["label"]
            text = (ROOT / name).read_text()
            flipped, count = re.subn(r"(0[xX][0-9A-Fa-f]*)([0-9A-Fa-f])(\)?[uU]?\s*/\*\s*ref:)",
                                     lambda m: m[1] + "%x" % (int(m[2], 16) ^ 1) + m[3], text, count=1)
            dropped = text.replace("/* ref:", "/* xref:", 1)
            if count != 1 or dropped == text:
                raise ValueError("%s derivation control could not build a mutation of %s" % (label, name))
            mutated = temporary / Path(name).name
            for marker, changed in ((kind["mismatch"], flipped), (kind["missing"], dropped)):
                mutated.write_text(changed)
                result = run_si_reference(["--check", mutated], ROOT / script)
                if result.returncode != 1 or not result.stdout.startswith(marker):
                    raise ValueError("%s derivation control failed for unexpected reason: %s %s" % (label, name, marker))
                try: validate_si_reference(result, kind["check"], label)
                except ValueError: continue
                raise ValueError("changed %s literal accepted: %s %s" % (label, name, marker))
        for script in scripts:
            kind = REFERENCE_KINDS[script]
            absent = run_si_reference(["--self-test"], temporary / "absent.py")
            try: validate_si_reference(absent, kind["self_test"], kind["label"])
            except ValueError: continue
            raise ValueError("missing %s derivation script accepted" % kind["label"])


def si_reference_stage(merged=None):
    # Python-only and independent of the build: the SI oracle's own self-test, the profile document tie and a
    # re-derivation of every tagged literal and word row of each landed C test file, then the stage refusals. An
    # oracle that has not landed is never run here (its own self-test is a stage hook).
    merged = si_requirements() if merged is None else merged
    cases, known_answers = validate_si_reference(run_si_reference(["--self-test"]), SI_REFERENCE_SELF_TEST)
    (conflicts,) = validate_si_reference(run_si_reference(["--check-doc", ROOT / SI_PROFILE_DOC]), SI_REFERENCE_DOC)
    checks = {}
    for script, name in merged["reference"]:
        kind = REFERENCE_KINDS[script]
        vectors, tags = validate_si_reference(run_si_reference(["--check", ROOT / name], ROOT / script),
                                              kind["check"], kind["label"])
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


def si_payload_equal(actual, expected):
    # The same type and value (bool is never an int); a frozenset lists the allowed values.
    if isinstance(expected, frozenset):
        return any(si_payload_equal(actual, item) for item in expected)
    return type(actual) is type(expected) and actual == expected


def si_hook_payload_ok(match, payload):
    # The first capture group is a strict JSON object (duplicate keys refused) that carries every payload key.
    if not match.groups():
        return False
    try:
        value = strict_json(match.group(1))
    except ValueError:
        return False
    return (isinstance(value, dict) and bool(value)
            and all(key in value and si_payload_equal(value[key], expected) for key, expected in payload.items()))


def validate_si_hook(result, hook):
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    pattern = hook.get("pattern")
    match = pattern.fullmatch(lines[-1]) if pattern is not None and lines else None
    ok = (match is not None and result.returncode == 0 and not (result.stderr or "").strip())
    if ok and hook.get("payload") is not None:
        ok = si_hook_payload_ok(match, hook["payload"])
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
    if (type(outcomes) is not dict or outcomes.get("unmutated_control") != "passed"
            or (not set(required) <= set(outcomes) if isinstance(required, Floor) else set(outcomes) != set(required))):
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


def irq_digest_required(landed=None):
    # Stage 21g adds --tape-digest to the oracle, so from the moment 21g has landed the oracle must answer and agree.
    return "21g" in (si_stages_landed() if landed is None else landed)


def irq_output_expected(script=None, required=None):
    # The interrupt-service guest reproduces the v0.6 pad output, so the independent derivation is the pad-digest
    # derivation. Once the oracle is landed and answers --tape-digest (a Phase 21 model amendment, not delivered by
    # the oracle of Phase 19) the digest it prints must equal that derivation too. Before stage 21g has landed only an
    # absent oracle and the precise argparse refusal of the flag (exit 2 naming --tape-digest) are tolerated; every
    # other nonzero exit is a failure. The tolerance ends when 21g lands: then nothing is tolerated (WR-01).
    required = irq_digest_required() if required is None else required
    expected = si_pad_output_expected()
    path = ROOT / IRQ_REFERENCE_SCRIPT if script is None else Path(script)
    if not path.is_file():
        if required:
            raise ValueError("independent IRQ tape digest unavailable")
        return expected
    result = run_process([sys.executable, "-I", path, "--tape-digest"], timeout=30, separate_stderr=True)
    if result.returncode != 0:
        if (not required and result.returncode == 2
                and "unrecognized arguments: --tape-digest" in (result.stderr or "")):
            return expected
        raise ValueError("independent IRQ tape digest oracle failed")
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    if (result.stderr or "").strip() or len(lines) != 1:
        raise ValueError("independent IRQ tape digest malformed")
    if not same_value(strict_json(lines[0]), expected):
        raise ValueError("independent IRQ tape digest differs from the pad derivation")
    return expected


RECEIPT_DERIVATIONS = {"pad_output": (si_pad_output_expected, "pad"), "irq_output": (irq_output_expected, "irq")}


def validate_receipt_derivations(package, keys):
    # Every landed receipt key is compared with the independent derivation registered for it.
    for key, (derive, label) in RECEIPT_DERIVATIONS.items():
        if key in keys and not same_value(package.get(key), derive()):
            raise ValueError(label + " output receipt malformed or not equal to the independent derivation")


def validate_si_campaign_results(merged, results):
    expected = [campaign["key"] for campaign in merged["campaigns"]]
    if list(results) != expected:
        raise ValueError("SI mutant campaign missing or out of order: " + ", ".join(expected))


def run_si_campaigns(build, merged, case_names, runner=None):
    # One serial, isolated run per landed campaign stage, each validated against its own required set and written
    # under its own receipt key (18m: si_mutants, 21m: irq_mutants). A timeout is never a detection.
    runner = run_si_hook if runner is None else runner
    results = {}
    for campaign in merged["campaigns"]:
        results[campaign["key"]] = validate_si_mutants(runner(campaign["hook"], build), campaign["required"],
                                                       case_names)
    validate_si_campaign_results(merged, results)
    return results


class ControlCounter:
    """Counts passed controls; a control that accepts a bad input or rejects for another reason raises."""

    def __init__(self, family):
        self.family = family
        self.checks = 0

    def expect(self, label, condition):
        if not condition:
            raise ValueError("%s control failed: %s" % (self.family, label))
        self.checks += 1

    def expect_error(self, label, action, message):
        try: action()
        except ValueError as error:
            if str(error) != message:
                raise ValueError("%s control rejected for wrong reason: %s: %s" % (self.family, label, error))
            self.checks += 1
        else:
            raise ValueError("%s control accepted: %s" % (self.family, label))


def si_completed(code, err, out=""):
    return subprocess.CompletedProcess([], code, out, err)


def si_merged_superset(smaller, larger):
    # Landing one more stage only adds requirements: every merged key of the smaller set is contained in the larger
    # (the legacy "mutants" key is skipped; "campaigns" is a list that only grows).
    for key, value in smaller.items():
        if key == "mutants":
            continue
        other = larger[key]
        if isinstance(value, dict):
            if not all(name in other and set(item) <= set(other[name]) for name, item in value.items()):
                return False
        elif isinstance(value, list):
            if other[:len(value)] != value:
                return False
        elif not value <= other:
            return False
    return True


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
    v06 = ids[:len(SI_CLOSED_PREFIX)]
    expect("stage ids", v06 == ["16a", "16b", "17", "18", "18g", "18m"] and tuple(v06) == SI_CLOSED_PREFIX)
    expect("v0.7 stage ids", ids[len(v06):] == ["19p", "19o", "19i", "19f", "19d", "19s", "19l", "19c", "20l", "20n",
                                                "21u", "21g", "21m", "21d"])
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
        populate(root, set(v06))
        expect("all v0.6 stages landed", si_stages_landed(root) == v06)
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
    checks += si_admission_controls()
    return checks


def si_admission_controls():
    # Phase 19 batched admission machinery (GATE-02): pure Python, no build, no repository file beyond the tables.
    c = ControlCounter("SI stage")
    ids = [stage["id"] for stage in SI_STAGES]
    v06 = list(SI_CLOSED_PREFIX)
    # Closed prefix (WR-02): the pin may only append, so a marker deleted together with its pin line fails.
    c.expect("closed prefix is the v0.6 table", ids[:len(v06)] == v06)
    c.expect("closed prefix message is fixed", SI_CLOSED_PREFIX_MESSAGE == "SI closed stage prefix missing or reordered")
    c.expect("closed prefix accepted", validate_si_closed_prefix(list(v06)) is None)
    c.expect("closed prefix accepts appended stages", validate_si_closed_prefix(v06 + ["19p"]) is None)
    c.expect_error("closed prefix reordered", lambda: validate_si_closed_prefix(["16a", "16b", "17", "18g", "18", "18m"]),
                   SI_CLOSED_PREFIX_MESSAGE)
    c.expect_error("closed prefix empty", lambda: validate_si_closed_prefix([]), SI_CLOSED_PREFIX_MESSAGE)
    with tempfile.TemporaryDirectory(prefix="gamecubicle-si-prefix-") as directory:
        root = Path(directory)
        for stage in SI_STAGES[:len(v06)]:
            for name in stage["sources"]:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text("stub\n")
        (root / SI_STAGE_PIN).write_text("\n".join(v06) + "\n")
        c.expect("a full tree passes the checked landing", si_landed_checked(root) == v06)
        (root / "docs/si-deviations.md").unlink()
        (root / SI_STAGE_PIN).write_text("\n".join(name for name in v06 if name != "18") + "\n")
        landed = si_stages_landed(root)
        c.expect("the shortened pin alone is consistent", validate_si_stage_pin(landed, root) is None)
        c.expect_error("prefix marker deleted with its pin line", lambda: si_landed_checked(root),
                       SI_CLOSED_PREFIX_MESSAGE)
    # Hook payload (IN-03).
    proof = {"script": "tools/build_si.py", "when": "check", "args": (), "pattern": SI_PROOF_LINE,
             "payload": SI_PROOF_PAYLOAD}
    ok = 'SI_PROOF_PASS {"guest_producer_invocations": 0, "status": "passed"}\n'
    c.expect("payload accepted", validate_si_hook(si_completed(0, "", ok), proof) is None)
    hook_message = "SI tool hook did not pass: tools/build_si.py check"
    for label, line in (("empty object", "SI_PROOF_PASS {}\n"),
                        ("wrong status", 'SI_PROOF_PASS {"guest_producer_invocations": 0, "status": "failed"}\n'),
                        ("count one", 'SI_PROOF_PASS {"guest_producer_invocations": 1, "status": "passed"}\n'),
                        ("count true", 'SI_PROOF_PASS {"guest_producer_invocations": true, "status": "passed"}\n'),
                        ("count float", 'SI_PROOF_PASS {"guest_producer_invocations": 0.0, "status": "passed"}\n'),
                        ("status number", 'SI_PROOF_PASS {"guest_producer_invocations": 0, "status": 1}\n'),
                        ("duplicate key", 'SI_PROOF_PASS {"status": "failed", "status": "passed", '
                                          '"guest_producer_invocations": 0}\n'),
                        ("status missing", 'SI_PROOF_PASS {"guest_producer_invocations": 0}\n'),
                        ("count missing", 'SI_PROOF_PASS {"status": "passed"}\n'),
                        ("nonfinite value", 'SI_PROOF_PASS {"guest_producer_invocations": NaN, "status": "passed"}\n'),
                        ("malformed json", "SI_PROOF_PASS {not json}\n")):
        c.expect_error("payload " + label, lambda: validate_si_hook(si_completed(0, "", line), proof), hook_message)
    anything = {"script": "tools/build_si.py", "when": "check", "args": (), "pattern": re.compile(r"X_PASS (.*)"),
                "payload": {"a": 1}}
    c.expect_error("payload non-object", lambda: validate_si_hook(si_completed(0, "", "X_PASS [1]\n"), anything),
                   hook_message)
    nogroup = {"script": "tools/build_si.py", "when": "check", "args": (), "pattern": re.compile(r"X_PASS ok"),
               "payload": {"a": 1}}
    c.expect_error("payload without a capture group", lambda: validate_si_hook(si_completed(0, "", "X_PASS ok\n"), nogroup),
                   hook_message)
    verdict = {"script": "tools/probe_irq.py", "when": "check", "args": (), "pattern": PROBE_IRQ_CHECK,
               "payload": {"cut_verdict": frozenset({"within-cut", "over-cut"}), "guest_producer_invocations": 0}}
    for name in ("within-cut", "over-cut"):
        line = 'PROBE_IRQ_CHECK_PASS {"cut_verdict": "%s", "guest_producer_invocations": 0}\n' % name
        c.expect("verdict set accepts " + name, validate_si_hook(si_completed(0, "", line), verdict) is None)
    c.expect_error("verdict set refuses another", lambda: validate_si_hook(si_completed(
        0, "", 'PROBE_IRQ_CHECK_PASS {"cut_verdict": "other", "guest_producer_invocations": 0}\n'), verdict),
        "SI tool hook did not pass: tools/probe_irq.py check")
    c.expect("v0.6 proof hooks carry the payload", all(
        hook.get("payload") == SI_PROOF_PAYLOAD for stage in SI_STAGES for hook in stage["hooks"]
        if hook.get("pattern") is SI_PROOF_LINE))
    # Floor inventories accept supersets and refuse a missing required name; plain sets stay exact.
    def report(names):
        return {"ndebug": True, "cases": [{"name": name, "checks": 1, "status": "passed"} for name in names]}
    floor, wrong = Floor({"a", "b"}), "missing/duplicate/unexpected evidence case"
    c.expect("floor exact accepted", validate_report(report(["a", "b"]), floor) is None)
    c.expect("floor superset accepted", validate_report(report(["a", "b", "c"]), floor) is None)
    c.expect_error("floor missing name", lambda: validate_report(report(["a", "c"]), floor), wrong)
    c.expect_error("floor duplicate name", lambda: validate_report(report(["a", "b", "b"]), floor), wrong)
    c.expect_error("exact set refuses a superset", lambda: validate_report(report(["a", "b", "c"]), {"a", "b"}), wrong)
    c.expect("floor report controls on an exact report", report_controls(report(["a", "b"]), floor) is None)
    c.expect("floor report controls on a superset report", report_controls(report(["a", "b", "c"]), floor) is None)
    campaign = "SI_MUTANTS_PASS " + json.dumps({"outcomes": {"unmutated_control": "passed", "m1": "detected:a",
                                                             "m2": "detected:a"}}) + "\n"
    c.expect("floor mutant set accepts a superset", validate_si_mutants(
        si_completed(0, "", campaign), Floor({"unmutated_control", "m1"}), {"a"}) is not None)
    c.expect_error("floor mutant set refuses a missing name", lambda: validate_si_mutants(
        si_completed(0, "", campaign), Floor({"unmutated_control", "m3"}), {"a"}),
        "SI mutant campaign inventory or unmutated control wrong")
    c.expect_error("exact mutant set refuses a superset", lambda: validate_si_mutants(
        si_completed(0, "", campaign), {"unmutated_control", "m1"}, {"a"}),
        "SI mutant campaign inventory or unmutated control wrong")
    # Any-of phrase gates: any alternative satisfies, none refuses, plain strings stay exact.
    c.expect("string entry is one alternative", phrase_alternatives("x") == ("x",))
    c.expect("tuple entry keeps its alternatives", phrase_alternatives(("x", "y")) == ("x", "y"))
    for entry in (SI_PHRASES[2], VIDEO_PHRASES[5]):
        c.expect("both listed alternatives satisfy", all(phrase_present("a " + alt + " b", entry) for alt in entry))
        c.expect("neither alternative refuses", not phrase_present("nothing of the kind", entry))
    c.expect("plain phrase exact", phrase_present("a spec-derived, hardware-unverified b", SI_PHRASES[0])
             and not phrase_present("spec-derived", SI_PHRASES[0]))
    c.expect("gated phrases are exactly the two interrupt phrases",
             [entry for entry in SI_PHRASES + VIDEO_PHRASES if not isinstance(entry, str)] == [SI_PHRASES[2], VIDEO_PHRASES[5]])
    # Per-stage reference script: a pair loop with its own patterns for the oracle.
    c.expect("reference kinds cover every stage script", all(
        stage["reference_script"] in REFERENCE_KINDS for stage in SI_STAGES))
    for kind in REFERENCE_KINDS.values():
        c.expect("reference validator controls " + kind["label"], si_reference_validator_controls(kind) is None)
    c.expect("IRQ reference patterns", IRQ_REFERENCE_CHECK.fullmatch("IRQ_REF_PASS vectors=3 tags=2") is not None
             and IRQ_REFERENCE_SELF_TEST.fullmatch("IRQ_REF_SELFTEST_PASS cases=30 known_answers=12") is not None
             and IRQ_REFERENCE_CHECK.fullmatch("IRQ_REF_PASS vectors=0 tags=2") is None)
    pairs = si_requirements(ROOT, ["16a", "19i"])["reference"]
    c.expect("reference pairs carry their script", pairs == [(SI_REFERENCE_SCRIPT, "tests/si_api.c"),
                                                              (IRQ_REFERENCE_SCRIPT, "tests/int_api.c")])
    # Evidence globs: a glob that matches nothing fails, matches are sorted and deduplicated against explicit sources.
    with tempfile.TemporaryDirectory(prefix="gamecubicle-si-glob-") as directory:
        root = Path(directory)
        c.expect_error("glob matched nothing", lambda: si_glob_sources(["src/interrupt*.h"], root),
                       "SI stage glob matched nothing")
        (root / "src").mkdir()
        for name in ("interrupt_b.h", "interrupt.h", "other.h"):
            (root / "src" / name).write_text("x")
        c.expect("glob union sorted", si_glob_sources(["src/interrupt*.h"], root) == ["src/interrupt.h", "src/interrupt_b.h"])
        c.expect("glob deduplicated against explicit sources",
                 si_glob_sources(["src/interrupt*.h"], root, ("src/interrupt.h",)) == ["src/interrupt_b.h"])
    # Table problems of the new fields.
    def broken(index, **changes):
        stages = [dict(stage) for stage in SI_STAGES]
        stages[index].update(changes)
        return si_stage_table_problems(stages)
    last = ids.index("18m")
    hook = SI_STAGES[last]["hooks"][0]
    c.expect("table problem: campaign hook without a mutant set", broken(last, mutants=None) != [])
    c.expect("table problem: mutant set without a campaign key", broken(last, campaign_key=None) != [])
    c.expect("table problem: mutant set without a campaign hook", broken(last, hooks=()) != [])
    c.expect("table problem: two campaign hooks", broken(last, hooks=(hook, hook)) != [])
    c.expect("table problem: campaign key equals a package receipt key", broken(last, campaign_key="archive_sha256") != [])
    c.expect("table problem: receipt key without a derivation", broken(ids.index("18g"), receipt_keys=("zz_output",)) != [])
    c.expect("table problem: unknown reference script", broken(0, reference_script="tools/other.py") != [])
    c.expect("table problem: payload without a pattern group", broken(ids.index("18g"), hooks=(
        {"script": "tools/build_si.py", "when": "check", "args": (), "pattern": re.compile(r"X"), "payload": {"a": 1}},)) != [])
    duplicate = [dict(stage) for stage in SI_STAGES]
    duplicate.append(dict(SI_STAGES[last], id="zz"))
    c.expect("table problem: duplicate campaign key", si_stage_table_problems(duplicate) != [])
    # Monotone: landing any prefix of the pre-declared table only adds requirements (no files needed).
    previous = None
    for count in range(1, len(ids) + 1):
        merged = si_requirements(ROOT, ids[:count])
        if previous is not None:
            c.expect("monotone requirements at stage " + ids[count - 1], si_merged_superset(previous, merged))
        previous = merged
    c.expect("monotone control refuses a shrunk set", not si_merged_superset(
        si_requirements(ROOT, ids[:7]), si_requirements(ROOT, ids[:6])))
    return c.checks


def si_alter_sample(hook):
    # A copy of the hook's sample line with its payload altered (a payload key set to a list, never an allowed value).
    line = hook["sample"]
    match = hook["pattern"].fullmatch(line)
    if hook.get("payload") is None or match is None or not match.groups():
        return line + " extra"
    value = strict_json(match.group(1))
    value[sorted(hook["payload"])[0]] = []
    return line[:match.start(1)] + json.dumps(value, sort_keys=True) + line[match.end(1):]


def si_campaign_line(required, case):
    outcomes = {name: "detected:" + case for name in required if name != "unmutated_control"}
    outcomes["unmutated_control"] = "passed"
    return "SI_MUTANTS_PASS " + json.dumps({"outcomes": outcomes}, sort_keys=True) + "\n"


def si_stage_row_controls():
    # Every enrolled row validates against synthetic input derived from its own data and the table admits both real
    # landing orders, so the claim "no later edit of this file is needed" is checkable in seconds, with no build.
    c = ControlCounter("SI stage row")
    by_id = {stage["id"]: stage for stage in SI_STAGES}
    ids = [stage["id"] for stage in SI_STAGES]
    v06 = list(SI_CLOSED_PREFIX)
    rows = [stage for stage in SI_STAGES if stage["id"] not in SI_CLOSED_PREFIX]
    def land(root, stage_id):
        for name in by_id[stage_id]["sources"]:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text("stub\n")
    c.expect("the table carries the v0.6 prefix then the rows", ids == v06 + [row["id"] for row in rows] and bool(rows))
    # (a) both real landing orders, step by step.
    for order_name, order in SI_LANDING_ORDERS.items():
        c.expect(order_name + " order covers every row once", sorted(order) == sorted(row["id"] for row in rows))
        with tempfile.TemporaryDirectory(prefix="gamecubicle-si-rows-") as directory:
            root = Path(directory)
            for stage_id in v06:
                land(root, stage_id)
            pinned = list(v06)
            def write_pin():
                (root / SI_STAGE_PIN).parent.mkdir(parents=True, exist_ok=True)
                (root / SI_STAGE_PIN).write_text("\n".join(pinned) + "\n")
            write_pin()
            for stage_id in order:
                land(root, stage_id)
                pinned.append(stage_id)
                write_pin()
                landed = si_landed_checked(root)  # order, closed prefix and the pin written in landing order
                c.expect("%s: %s lands in table order" % (order_name, stage_id),
                         stage_id in landed and landed == [name for name in ids if name in landed])
                c.expect("%s: requirements build after %s" % (order_name, stage_id),
                         si_requirements(root, landed)["ids"] == landed)
            c.expect(order_name + ": the whole table landed", si_landed_checked(root) == ids)
    # A row landed before the row it requires fails with the order error; a row landed without the prefix fails the prefix.
    for row in rows:
        if row["requires"] is None:
            continue
        with tempfile.TemporaryDirectory(prefix="gamecubicle-si-order-") as directory:
            root = Path(directory)
            for stage_id in v06:
                land(root, stage_id)
            land(root, row["id"])
            c.expect_error("row %s before %s" % (row["id"], row["requires"]), lambda: si_stages_landed(root),
                           "SI stage order: %s requires %s" % (row["id"], row["requires"]))
    with tempfile.TemporaryDirectory(prefix="gamecubicle-si-order-") as directory:
        root = Path(directory)
        land(root, rows[0]["id"])
        c.expect_error("first row without the closed prefix",
                       lambda: si_landed_checked(root), SI_CLOSED_PREFIX_MESSAGE)
    # (b) synthetic input derived from each row's own data.
    case = lambda name: {"name": name, "checks": 1, "status": "passed"}
    all_merged = si_requirements(ROOT, ids)
    case_names = si_case_names(all_merged)
    for row in rows:
        label = row["id"]
        for name, required in row["inventories"].items():
            c.expect("%s inventory %s is a floor" % (label, name), isinstance(required, Floor) and bool(required))
            names = sorted(required)
            report = {"ndebug": True, "cases": [case(item) for item in names]}
            c.expect("%s inventory %s accepted" % (label, name), validate_report(report, required) is None
                     and report_controls(report, required) is None)
            c.expect("%s inventory %s accepts a superset" % (label, name), validate_report(
                {"ndebug": True, "cases": report["cases"] + [case("zz_extra_case")]}, required) is None)
            for missing in names:
                short = {"ndebug": True, "cases": [case(item) for item in names if item != missing]}
                c.expect_error("%s inventory %s without %s" % (label, name, missing),
                               lambda: validate_report(short, required), "missing/duplicate/unexpected evidence case")
        for entry in row["exit42"]:
            where = "%s %s %s" % (label, entry["exe"], entry["flag"])
            refused = "SI failing control failed for unexpected reason: %s %s" % (entry["exe"], entry["flag"])
            if entry["mode"] == "regex":
                stderr = "EXPECTED_%s serial=1 offset=2\n" % entry["text"]
                changed = "EXPECTED_%s_CHANGED serial=1 offset=2\n" % entry["text"]
            else:
                stderr = entry["text"] + "\n"
                changed = entry["text"] + "0\n"
            c.expect("exit-42 accepted " + where, validate_si_exit42(si_completed(42, stderr), entry) is None)
            c.expect_error("exit-42 changed tag " + where, lambda: validate_si_exit42(si_completed(42, changed), entry),
                           refused)
            c.expect_error("exit-42 wrong code " + where, lambda: validate_si_exit42(si_completed(1, stderr), entry),
                           refused)
            c.expect_error("exit-42 stdout " + where, lambda: validate_si_exit42(si_completed(42, stderr, "x"), entry),
                           refused)
        for hook in row["hooks"]:
            where = "%s %s %s" % (label, hook["script"], hook["when"])
            refused = "SI tool hook did not pass: %s %s" % (hook["script"], hook["when"])
            if hook["when"] == "campaign":
                continue
            c.expect("hook sample present " + where, isinstance(hook.get("sample"), str))
            c.expect("hook sample accepted " + where,
                     validate_si_hook(si_completed(0, "", hook["sample"] + "\n"), hook) is None)
            c.expect_error("hook payload altered " + where,
                           lambda: validate_si_hook(si_completed(0, "", si_alter_sample(hook) + "\n"), hook), refused)
            c.expect_error("hook trailing text " + where, lambda: validate_si_hook(
                si_completed(0, "", hook["sample"] + "\nextra\n"), hook), refused)
            c.expect_error("hook stderr " + where, lambda: validate_si_hook(
                si_completed(0, "warning", hook["sample"] + "\n"), hook), refused)
    # A campaign line synthesized from a row's own mutant set passes for that row and fails for every other campaign.
    case_name = sorted(case_names)[0]
    campaigns = all_merged["campaigns"]
    c.expect("both campaigns enrolled", [item["key"] for item in campaigns] == ["si_mutants", "irq_mutants"])
    for item in campaigns:
        line = si_campaign_line(item["required"], case_name)
        c.expect("campaign line accepted for " + item["id"],
                 validate_si_mutants(si_completed(0, "", line), item["required"], case_names) is not None)
        for other in campaigns:
            if other is not item:
                c.expect_error("campaign %s line against the %s set" % (item["id"], other["id"]),
                               lambda: validate_si_mutants(si_completed(0, "", line), other["required"], case_names),
                               "SI mutant campaign inventory or unmutated control wrong")
    # (c) the whole table landed in table order: the merged requirements grow at every step.
    with tempfile.TemporaryDirectory(prefix="gamecubicle-si-table-") as directory:
        root = Path(directory)
        previous = None
        for stage_id in ids:
            land(root, stage_id)
            merged = si_requirements(root)
            if previous is not None:
                c.expect("full-table monotone at " + stage_id, si_merged_superset(previous, merged))
            previous = merged
        c.expect("full table lands", previous["ids"] == ids)
    return c.checks


def si_receipt_key_controls():
    # Every registered derivation accepts its own value and every landed key survives the extra-field, field-dropped
    # and field-zeroed mutations by being rejected. The v0.6 pad message stays byte-identical.
    c = ControlCounter("SI receipt key")
    landed_keys = {key for stage in SI_STAGES for key in stage["receipt_keys"]}
    c.expect("registry covers every enrolled key", landed_keys <= set(RECEIPT_DERIVATIONS))
    c.expect("registry and labels agree", {key: label for key, (_f, label) in RECEIPT_DERIVATIONS.items()}
             == RECEIPT_KEY_LABELS)
    for key, (derive, label) in RECEIPT_DERIVATIONS.items():
        value = derive()
        message = label + " output receipt malformed or not equal to the independent derivation"
        c.expect("derivation accepts its own value: " + key, validate_receipt_derivations({key: value}, {key}) is None)
        c.expect("an unlanded key is not consulted: " + key, validate_receipt_derivations({}, set()) is None)
        mutations = [("extra field", {**value, "extra": 1})]
        mutations += [("dropped " + field, {k: v for k, v in value.items() if k != field}) for field in value]
        mutations += [("zeroed " + field, {**value, field: 0}) for field in value]
        mutations.append(("missing key", None))
        for name, changed in mutations:
            package = {} if changed is None else {key: changed}
            c.expect_error("%s %s" % (key, name), lambda: validate_receipt_derivations(package, {key}), message)
    c.expect_error("pad message is the v0.6 string", lambda: validate_receipt_derivations({"pad_output": {}}, {"pad_output"}),
                   "pad output receipt malformed or not equal to the independent derivation")
    c.expect_error("irq message uses the irq label", lambda: validate_receipt_derivations({"irq_output": {}}, {"irq_output"}),
                   "irq output receipt malformed or not equal to the independent derivation")
    # The oracle digest, once landed and answering --tape-digest, must equal the pad derivation too.
    expected = si_pad_output_expected()
    text = json.dumps(expected, sort_keys=True)
    wrong = json.dumps({**expected, "bytes": expected["bytes"] + 1}, sort_keys=True)
    with tempfile.TemporaryDirectory(prefix="gamecubicle-irq-digest-") as directory:
        root = Path(directory)
        scripts = {"good": "import sys\nsys.stdout.write(%r + '\\n')\n" % text,
                   "wrong": "import sys\nsys.stdout.write(%r + '\\n')\n" % wrong,
                   "silent": "import sys\nsys.exit(2)\n",
                   "crash": "import sys\nsys.exit(1)\n",
                   "unknown": "import sys\nsys.stderr.write('error: unrecognized arguments: --tape-digest\\n')\nsys.exit(2)\n",
                   "noisy": "import sys\nsys.stdout.write(%r + '\\n')\nsys.stderr.write('warning\\n')\n" % text}
        for name, source in scripts.items():
            (root / (name + ".py")).write_text(source)
        failed = "independent IRQ tape digest oracle failed"
        c.expect("the digest is not required before 21g", not irq_digest_required(["20l", "20n", "21u"]))
        c.expect("the digest is required once 21g is listed", irq_digest_required(["21u", "21g"]))
        c.expect("an absent oracle is tolerated when not required",
                 irq_output_expected(root / "absent.py", required=False) == expected)
        c.expect("an unknown-flag oracle is tolerated when not required",
                 irq_output_expected(root / "unknown.py", required=False) == expected)
        c.expect_error("a crashing oracle when not required", lambda: irq_output_expected(root / "crash.py", required=False), failed)
        c.expect_error("an exit 2 without the flag text when not required",
                       lambda: irq_output_expected(root / "silent.py", required=False), failed)
        c.expect_error("a crashing oracle once required", lambda: irq_output_expected(root / "crash.py", required=True), failed)
        c.expect_error("an exit 2 without the flag text once required",
                       lambda: irq_output_expected(root / "silent.py", required=True), failed)
        c.expect_error("an unknown-flag oracle once required", lambda: irq_output_expected(root / "unknown.py", required=True), failed)
        c.expect_error("an absent oracle once required", lambda: irq_output_expected(root / "absent.py", required=True),
                       "independent IRQ tape digest unavailable")
        c.expect("an oracle with the same digest is accepted", irq_output_expected(root / "good.py") == expected)
        c.expect_error("an oracle with another digest", lambda: irq_output_expected(root / "wrong.py"),
                       "independent IRQ tape digest differs from the pad derivation")
        c.expect_error("an oracle with stderr", lambda: irq_output_expected(root / "noisy.py"),
                       "independent IRQ tape digest malformed")
    return c.checks


def si_campaign_controls():
    # Each campaign is validated against its own required set and written under its own receipt key; with only 18m
    # landed the receipt carries exactly si_mutants (the v0.6 shape). Nothing builds and no hook runs.
    c = ControlCounter("SI campaign")
    ids = [stage["id"] for stage in SI_STAGES]
    only_18m = si_requirements(ROOT, list(SI_CLOSED_PREFIX))
    both = si_requirements(ROOT, ids)
    cases = si_case_names(both)
    def runner_for(merged, swap=False, drop=None):
        name = sorted(si_case_names(merged))[0]
        lines = {item["hook"]["script"]: si_campaign_line(item["required"], name) for item in merged["campaigns"]}
        def run(hook, build):
            script = hook["script"]
            if swap:
                script = next(name for name in lines if name != script)
            return si_completed(0, "", "" if script == drop else lines[script])
        return run
    result = run_si_campaigns(Path("."), only_18m, si_case_names(only_18m), runner_for(only_18m))
    c.expect("18m alone writes exactly si_mutants", list(result) == ["si_mutants"])
    c.expect("18m alone keeps the v0.6 set", only_18m["mutants"] == SI_MUTANT_REQUIRED
             and set(result["si_mutants"]) == set(SI_MUTANT_REQUIRED))
    result = run_si_campaigns(Path("."), both, cases, runner_for(both))
    c.expect("18m and 21m write both keys in table order", list(result) == ["si_mutants", "irq_mutants"])
    c.expect("each key holds its own set", all(set(result[item["key"]]) == set(item["required"])
                                              for item in both["campaigns"]))
    c.expect("the legacy mutants key stays the 18m set", both["mutants"] == SI_MUTANT_REQUIRED)
    c.expect_error("swapped campaign lines", lambda: run_si_campaigns(Path("."), both, cases, runner_for(both, swap=True)),
                   "SI mutant campaign inventory or unmutated control wrong")
    c.expect_error("a campaign without output", lambda: run_si_campaigns(
        Path("."), both, cases, runner_for(both, drop=both["campaigns"][1]["hook"]["script"])),
        "SI mutant campaign did not pass")
    c.expect_error("a missing campaign result", lambda: validate_si_campaign_results(both, {"si_mutants": {}}),
                   "SI mutant campaign missing or out of order: si_mutants, irq_mutants")
    c.expect_error("a reordered campaign result", lambda: validate_si_campaign_results(
        both, {"irq_mutants": {}, "si_mutants": {}}),
        "SI mutant campaign missing or out of order: si_mutants, irq_mutants")
    c.expect("campaigns are serial isolated hooks", all(
        item["hook"].get("isolated") is True and item["hook"].get("timeout", 0) >= 900 for item in both["campaigns"]))
    return c.checks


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
        if not all(phrase_present(text, phrase) for phrase in VIDEO_PHRASES):
            raise ValueError("missing documented boundary in " + name)
    # SI wording: the four profile phrases stay in the SI profile document; landed stages add their own files.
    text = (Path(root) / SI_PROFILE_DOC).read_text()
    if not all(phrase_present(text, phrase) for phrase in SI_PHRASES):
        raise ValueError("missing documented boundary in " + SI_PROFILE_DOC)
    for name, phrases in merged["phrases"].items():
        text = (Path(root) / name).read_text()
        if not all(phrase_present(text, phrase) for phrase in phrases):
            raise ValueError("missing documented boundary in " + name)
    # Section checks prove document inventory only. Internal review checks claim accuracy.


def damage_phrase(text, entry):
    # A multi-word alternative loses its last word, a one-word alternative its last character, so every alternative
    # of the gate entry the text carries is really damaged. A damage that changes nothing, or leaves the gate
    # satisfied, is refused: a control that damages nothing proves nothing.
    damaged = text
    for alternative in phrase_alternatives(entry):
        shortened = alternative.rsplit(" ", 1)[0]
        damaged = damaged.replace(alternative, shortened if shortened != alternative else alternative[:-1])
    if damaged == text or phrase_present(damaged, entry):
        raise ValueError("documentation control cannot damage the phrase gate")
    return damaged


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
        if not all(phrase_present(original, phrase) for phrase in VIDEO_PHRASES):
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
            if not phrase_present(original, phrase):
                raise ValueError("documentation control needs the %s phrase in %s" % (label, name))
            # A tuple entry is damaged in every alternative the document carries, so the gate must refuse it.
            target.write_text(damage_phrase(original, phrase))
            try:
                docs(temporary, landed)
            except ValueError as error:
                if str(error) != "missing documented boundary in " + name:
                    raise ValueError("documentation control rejected for wrong reason: " + str(error))
                checks += 1
            else:
                raise ValueError("missing %s phrase accepted: %s" % (label, name))
            target.write_text(original)
    # The damage helper itself: three samples are damaged for real, two are refused with one clear message.
    samples = [("alpha beta gamma", "beta gamma", "alpha beta"), ("x spec-derived y", "spec-derived", "x spec-derive y"),
               ("a one two b three", ("one two", "three"), "a one b thre")]
    for text, entry, wanted in samples:
        if damage_phrase(text, entry) != wanted:
            raise ValueError("documentation damage control wrong: " + repr(entry))
        checks += 1
    for text, entry in (("alpha", "beta gamma"), ("aaaa", "aa")):
        try:
            damage_phrase(text, entry)
        except ValueError as error:
            if str(error) != "documentation control cannot damage the phrase gate":
                raise ValueError("documentation control rejected for wrong reason: " + str(error))
            checks += 1
        else:
            raise ValueError("documentation damage that proves nothing accepted: " + repr(entry))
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
    # A Floor requirement accepts a superset (later plans may add cases, never drop one); a plain set stays exact.
    if len(names) != len(set(names)) or (not required <= set(names) if isinstance(required, Floor)
                                         else set(names) != required):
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
    # The missing-name control removes a case that is in the requirement (the last such case).
    missing = copy.deepcopy(report)
    index = max((i for i, case in enumerate(missing["cases"]) if required is None or case["name"] in required),
                default=len(missing["cases"]) - 1)
    missing["cases"].pop(index); bad.append(missing)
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
    validate_receipt_derivations(package,keys)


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
    for key in RECEIPT_DERIVATIONS:
        if key in package:
            x=copy.deepcopy(package);x[key]["extra"]=1;bad.append(x)
            for field in package[key]:
                x=copy.deepcopy(package);x[key].pop(field);bad.append(x)
                x=copy.deepcopy(package);x[key][field]=0;bad.append(x)
    for sample in bad:
        try:validate_package_receipt(sample,build)
        except ValueError:continue
        raise ValueError("incomplete/incorrect package receipt accepted")


def si_glob_sources(globs, root=ROOT, explicit=()):
    # Files matched by the landed stages' repository-relative globs, sorted and without the explicit sources. A glob
    # that matches nothing for a landed stage is a defect, not an empty set.
    found = []
    for pattern in globs:
        matches = sorted(path.relative_to(root).as_posix() for path in Path(root).glob(pattern) if path.is_file())
        if not matches:
            raise ValueError("SI stage glob matched nothing")
        found.extend(name for name in matches if name not in explicit and name not in found)
    return sorted(found)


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
    sources = sources + tuple(si_glob_sources(merged["globs"], ROOT, sources))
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
    explicit = SI_BASE_SOURCES + tuple(merged["sources"])
    return (tuple(("sources", name) for name in explicit)
            + tuple(("sources", name) for name in si_glob_sources(merged["globs"], ROOT, explicit))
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
                   and name not in {path for _name, path, _key in merged["fixture_products"]}]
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
    landed = si_landed_checked()  # a deleted or added marker, or a broken closed prefix, fails before any build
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
    si_stage_row_controls(); si_receipt_key_controls(); si_campaign_controls()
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
    # The planted-mutant campaigns run outside ctest and serial (never under -j); a timeout is never a detection.
    # Each landed campaign is validated against its own required set and written under its own receipt key.
    si_campaigns = run_si_campaigns(build, si, si_case_names(si), run_si_hook)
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
    receipt.update(si_campaigns)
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
    group.add_argument("--stage-controls", action="store_true", help="pure stage-table controls, no build")
    group.add_argument("--admit", action="store_true", help="explicitly record current original fixture admission; never part of verification")
    parser.add_argument("--preflight-probe", action="append", default=[], metavar="PATH", help="add one path to the preflight set")
    args = parser.parse_args()
    build = args.build_dir.resolve()
    if args.preflight:
        preflight(extra=args.preflight_probe); print("PASS: preflight")
    elif args.stage_controls:
        si_stage_controls(); si_stage_row_controls(); si_receipt_key_controls(); si_campaign_controls()
        print("PASS: stage controls")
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
