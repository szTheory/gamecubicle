#!/usr/bin/env python3
"""Original fixture generation and bounded, fail-closed local verification.

Literal source: thirteen independently documented PowerPC instruction words.
No decoder or interpreter code is imported to derive the expected guest result.

SI_STAGES enrolls the named native, installed and campaign evidence for each marker.
Preflight checks the closed historical registry prefix, independent landing pin,
and every registered mutation anchor before any build or campaign.
Inactive rows contribute no commands, bindings or inventory to a canonical lane.
"""
import argparse
import copy
import hashlib
from functools import lru_cache
import json
import os
import platform
import re
from pathlib import Path
import struct
import stat
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import shutil
import shlex
import importlib.util
import math
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bounded_process
import build_dol
import build_compiled
import build_surface
import build_vi
import game_inputs
import game_package_proof

BASE_CTEST_REQUIRED = {"native_api", "homebrew_api", "allocation_api", "harness_controls", "compiled_api",
                  "compiled_controls", "surface_api", "surface_controls", "forms_api", "time_mmio_api", "video_api",
                  "ai_api", "game_admission", "game_dol_api", "deck_archive_controls"}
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
MAX_PRODUCER_EVIDENCE_FILE_BYTES = 64 * 1024 * 1024


def timeout_scale(environ=None):
    """Honor the CTest timeout scale on slower hosts; a malformed value fails closed."""
    raw = (os.environ if environ is None else environ).get("GC_TEST_TIMEOUT_SCALE") or "1"
    if not re.fullmatch(r"[1-9][0-9]?", raw):
        raise ValueError("GC_TEST_TIMEOUT_SCALE must be 1-99")
    return int(raw)


try:
    SCALE = timeout_scale()
except ValueError as error:
    sys.exit("FAIL: " + str(error))


def digest_regular_bounded(path, cap=MAX_PRODUCER_EVIDENCE_FILE_BYTES):
    """Hash one bounded regular file from a no-follow descriptor, detecting replacement during the read."""
    target = Path(path)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    nonblock = getattr(os, "O_NONBLOCK", 0)
    if not nofollow or not nonblock or type(cap) is not int or not 0 <= cap <= MAX_PRODUCER_EVIDENCE_FILE_BYTES:
        raise ValueError("safe producer evidence reads are unavailable")
    flags = os.O_RDONLY | nofollow | nonblock | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(target, flags)
    except OSError as error:
        raise ValueError("producer evidence file missing, linked, or unreadable: " + str(target)) from error
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError("producer evidence file is not regular or exceeds its bound: " + str(target))
        hasher = hashlib.sha256()
        total = 0
        while True:
            chunk = os.read(fd, min(65536, cap + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            if total > cap:
                raise ValueError("producer evidence file exceeds its bound: " + str(target))
            hasher.update(chunk)
        after = os.fstat(fd)
        identity_before = (before.st_dev, before.st_ino, before.st_mode, before.st_size,
                           before.st_mtime_ns, before.st_ctime_ns)
        identity_after = (after.st_dev, after.st_ino, after.st_mode, after.st_size,
                          after.st_mtime_ns, after.st_ctime_ns)
        if identity_before != identity_after or total != before.st_size:
            raise ValueError("producer evidence file changed while hashing: " + str(target))
        return hasher.hexdigest()
    except OSError as error:
        raise ValueError("producer evidence file read failed: " + str(target)) from error
    finally:
        os.close(fd)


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
SI_PRIMARY = {
    "latch_point": "pad_set_contract", "ge_vs_gt": "pad_set_refusals", "port_stride": "si_status_w1c",
    "stick_xy_swap": "pad_set_contract", "trigger_vs_click": "pad_set_contract", "rumble_polarity": "pad_port_isolation",
    "write1_clear": "si_status_w1c", "region_fall_through": "si_region_seam", "bclr_bo12": "forms_compare_record",
    "rlwimi_merge": "forms_logical", "stwux_update_order": "forms_memory_refusals",
}
SI_MUTANT_REQUIRED = {"unmutated_control"} | set(SI_PRIMARY)
SI_PAD_PACKAGE = ("initial_pad", "relocated_pad", "pad_native_inventory", "pad_offline_generation",
                  "pad_fixture_identity", "pad_output_identity", "pad_input_refused", "pad_reader_bounds",
                  "pad_wrong_result_refused", "pad_fixture_identity_refused", "pad_reset_keeps_pads",
                  "pad_partition_replay", "pad_wrong_split_refused", "pad_refusal_matrix", "pad_tstart_control",
                  "pad_counter_controls")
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
SI_GATE_DECISION = "fixtures/si-probe/gate-decision.md"
SI_VERDICTS = {"within-cut": "within-cut", "constrained-reprobed": "within-cut", "moved-to-v0.7": "over-cut"}
# Load-bearing evidence sources that exist from Phase 16 on, whatever stage has landed.
SI_BASE_SOURCES = ("tools/probe_si.py", "tools/si_reference.py", "fixtures/si-probe/probe-report.json",
                   "fixtures/si-probe/si_guest.c", "fixtures/si-probe/probe.elf", SI_STAGE_PIN,
                   "docs/homebrew-si-profile.md")


# Registry traversal and the actual historical landing order differ at the v0.6 docs stage.
SI_V06_TABLE = ("16a", "16b", "17", "18", "18g", "18m")
IRQ_TABLE = ("19p", "19o", "19i", "19f", "19d", "19s", "19l", "19c", "20l", "20n", "21u", "21g", "21m", "21d")
SI_CLOSED_PREFIX = SI_V06_TABLE + IRQ_TABLE
HISTORICAL_PIN = ("16a", "16b", "17", "18g", "18m", "18") + IRQ_TABLE
AUDIO_ORDER = ("22o", "22p", "23d", "24a", "25g", "25m", "25d", "27g", "28g", "28p")
GAME_GX_STAGE = "31g"
CPU_STAGE_ORDER = ("46c", "46s", "46f", "46o", "46r")
CPU_PROFILE_HEADINGS = ("Scope and non-claims", "Instruction subset", "Memory and alignment",
                        "Devices and profile inheritance", "Pad, video and time", "Oracle and independence",
                        "Project-defined choices and conflicts", "Verification inventory",
                        "2048 play evidence and limits", "Sources")
QUAL_02_PHRASES = ("cpu_api 22.919 s", "cpu_sweep_api 20.148 s", "cpu_fuzz_api 19.559 s",
                   "cpu_api 30.564 s", "oracle 0.696 s", "relative cost is unmeasured",
                   "the pre-registered bounds and stop rule are unchanged",
                   "no further Deck sitting is authorized")
EXTENDED_STAGE_ORDER = AUDIO_ORDER + (GAME_GX_STAGE,) + CPU_STAGE_ORDER + ("47p",) + (
    "48p", "48i", "48b", "48r", "49c", "49s", "49f", "49o", "49r", "50p", "51p", "52g", "53p", "54p", "55p", "56p", "57s", "57p", "60r", "65s", "75p", "76p")
GAME_GX_CTEST_CASES = {"boot_fifo_efb_xfb_vi", "legacy_fifo_refusal", "fifo_fragment_and_fault",
                      "primitive_and_copy_refusals", "copy_vi_order", "bounded_prefix",
                      "literal_tape_and_partitions", "lifecycle_isolation", "profile_audio_inheritance",
                      "stage_terminal_and_pcm", "stage_public_refusals"}
GAME_GX_CTEST_TIMEOUT = 30
GAME_GX_PACKAGE = ("initial_game_gx", "relocated_game_gx", "game_gx_fixture_identity", "game_gx_output_identity")
GAME_GX_ADMISSION = "fixtures/game-gx/admission.json"
GAME_GX_SOURCES = (
    "CMakeLists.txt", "include/gamecubicle/gamecubicle.h", "src/machine.c", "src/cpu.h", "src/gx.h", "src/si.h", "src/test_si.h",
    "src/test_ai.h",
    "src/vi.h", "src/ai.h", "src/audio_ring.h", "tests/gx_api.c", "tests/int_api.c", "tools/check.py",
    "tools/check_game_gx.py", "tools/game_gx_package_proof.py", "tools/package_check.py", "tools/build_game_gx.py",
    "tools/probe_game_gx.py", "tools/game_gx_reference.py", "tools/game_reference.py", "tools/game_inputs.py",
    "tools/game_history.py", "tools/build_game_dol.py", "tools/check_game_dol_admission.py", "tools/build_game.py",
    "tools/probe_game.py", "tools/bounded_process.py", "tools/producer_bounded.py", "tools/producer.py",
    "tools/materialize_game_replay.py", "consumer/CMakeLists.txt", "consumer/main.c", "consumer/game_gx_replay.c",
    "consumer/game_gx_replay.h", "fixtures/game-history.json", "fixtures/game-history-planning-migration.json", "fixtures/si-stages.txt", "fixtures/original-sum.json",
    GAME_GX_ADMISSION, "fixtures/game-gx/guest.c", "fixtures/game-gx/fixture.elf", "fixtures/game-gx/fixture.dol",
    "fixtures/game-gx/contract.json", "fixtures/game-gx/oracle.json", "fixtures/game-gx/freeze.json",
    "tools/game_gx_stage_reference.py", "fixtures/game-gx-stage/oracle.json",
    "fixtures/game-gx-stage/freeze.json",
    "fixtures/game-gx/map.json", "fixtures/game-gx/rights.json", "fixtures/game-gx/recipe.json",
    "fixtures/game-gx/static-report.json", "fixtures/game-gx/producer-receipt.json",
    "fixtures/game/recipe.json", "fixtures/game/dol-admission.json", "fixtures/game/dol-map.json",
    "fixtures/game/dol-oracle.json", "fixtures/game/dol-recipe.json", "fixtures/game/fixture.dol",
    "fixtures/game/admission.json", "fixtures/game/fixture.elf", "fixtures/game-oracle/freeze.json",
    "fixtures/game-oracle/contract.json", "fixtures/game-oracle/tape.json", "fixtures/game-oracle/oracle.json",
    "fixtures/game-probe/guest.c", "fixtures/game-probe/start.s", "fixtures/game-probe/link.ld",
    "fixtures/game-probe/form-rule.json", "fixtures/game-probe/probe-report.json", "fixtures/game-probe/probe.elf",
    "fixtures/methane/rights.json",
)
GAME_GX_ARTIFACTS = ("gx_api", "generated/gx_fixture_generated.h", "CMakeFiles/gx_api.dir/link.txt")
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
IRQ_PRIMARY = {
    "ee_gate": "irq_unit_ee0_no_delivery", "vector_offset": "irq_unit_ee_set_with_pending",
    "srr0_off4": "irq_unit_ee_set_with_pending", "srr1_restore": "irq_unit_srr1_msr_roundtrip",
    "rfi_no_msr": "irq_unit_srr1_msr_roundtrip", "mask_polarity": "irq_unit_mask_off",
    "edge_vs_level_ext": "irq_unit_level_ack_missing", "level_vs_edge_dec": "irq_unit_dec_edge",
    "dec_reload": "irq_unit_dec_edge", "prio_swap": "irq_unit_ext_over_dec",
    "entry_keeps_ee": "irq_unit_ee_set_with_pending", "ack_not_cleared": "irq_unit_level_ack_missing",
    "delivery_late": "irq_unit_ee_set_with_pending", "refused_state_leak": "irq_unit_wrong_profile_refusal",
    "si_line_to_pi": "int_pi_registers",
}
IRQ_MUTANT_REQUIRED = {"unmutated_control"} | set(IRQ_PRIMARY)
IRQ_PROFILE_DOC = "docs/homebrew-int-profile.md"
IRQ_PROFILE_HEADINGS = ("Scope and non-claims", "Exception model", "Registers and forms", "Lines and PI",
                        "Oracle and independence", "Project-defined choices and conflicts", "Verification inventory",
                        "libogc first contact", "Sources")
IRQ_PROFILE_PHRASES = ("spec-derived", "hardware-unverified", "rule-following, not hardware accuracy",
                       "delivery latency zero is a project rule", "no libogc or retail compatibility claim",
                       "only external and decrementer exceptions vector")


AI_REFERENCE_SCRIPT = "tools/ai_reference.py"
AI_VECTORS = "fixtures/ai-oracle/vectors.json"
AI_FREEZE = "fixtures/ai-oracle/freeze.json"
AI_FREEZE_SHA256 = "04fda2b5eff9db4ba5ba083e2ca34b3dc1684819e1bcabc27195963c8e41ac76"
AI_SOURCES = "fixtures/ai-oracle/source-inventory.md"
AI_RECORDED_SOURCES = ".planning/phases/22-gate-cost-and-oracle/22-ORACLE-SOURCES.md"
AI_PHASE_ENTRY = "fixtures/ai-oracle/phase-entry.txt"
AI_ORACLE_INPUTS = (AI_REFERENCE_SCRIPT, AI_VECTORS, AI_SOURCES, AI_FREEZE)
AI_LABELS = {
    "source-fact": "Register locations, widths and DMA block units in YAGCD and libogc.",
    "software-observation": "Dolphin divider and reversed mixer word order; no hardware measurements.",
    "arithmetic": "Exact integer consequences of the selected clock and original tape formula.",
    "project-defined": "Selected event, channel, refusal and cursor rules; hardware-unverified.",
}
AI_ORACLE_PASS = {"status": "passed", "ai_model_version": 1, "cases": 106}
AI_PROBE_SCRIPT = "tools/probe_ai.py"
AI_PROBE_MARKER = "fixtures/ai-probe/gate-decision.json"
AI_PROBE_INPUTS = tuple("fixtures/ai-probe/" + name for name in
                        ("form-rule.json", "guest.c", "start.s", "link.ld", "fallback.s",
                         "probe.elf", "probe-report.json", "gate-decision.json"))
AI_FALLBACK = "fixtures/ai-probe/fallback.elf"
AI_ROUTES = {"within-cut": "selected-compiled", "over-cut": "selected-original-assembly"}
AI_PRIMARY = {
    "aisfr_wrong_clock": "ai_rate_matrix", "aidfr_wrong_clock": "ai_rate_matrix",
    "rate_polarity": "ai_rate_matrix", "compare_off_by_one": "ai_compare_edges",
    "pi_source_mixup": "ai_pi_sources", "pi_mask_ignored": "ai_pi_masks",
    "startup_latch": "ai_dma_startup", "reload_latch": "ai_dma_reload",
    "same_tick_order": "ai_same_tick_order", "deadline_store": "ai_deadline_store",
    "partition_dependence": "ai_split_invariance", "stale_ram_capture": "ai_ram_capture",
    "late_ram_capture": "ai_ram_capture", "dma_bounds": "ai_dma_bounds",
    "generation_reuse": "audio_generation", "partial_refusal": "audio_atomic_refusal",
    "byte_swap": "audio_guest_pcm", "channel_swap": "audio_guest_channels",
}
CAMPAIGN_PRIMARY = {"si_mutants": SI_PRIMARY, "irq_mutants": IRQ_PRIMARY, "ai_mutants": AI_PRIMARY}
AI_MUTANTS_LINE = re.compile(r"AI_MUTANTS_PASS (\{.*\})")
AI_BINARIES = ("ai_device_api", "audio_api", "audio_guest_api")
AI_PACKAGE = ("initial_audio", "relocated_audio", "audio_fixture_identity", "audio_pcm_identity",
              "audio_metadata_identity", "audio_partition_replay", "audio_missing_refused",
              "audio_truncated_refused", "audio_wrong_byte_refused", "audio_swapped_channels_refused",
              "audio_stale_refused", "audio_wrong_receipt_refused")
REFERENCE_KINDS[AI_REFERENCE_SCRIPT] = {
    "check": re.compile(r"AI_REF_PASS vectors=([1-9][0-9]*) tags=([1-9][0-9]*)"),
    "self_test": re.compile(r'\{"ai_model_version":1,"cases":([1-9][0-9]*),"status":"passed"\}'),
    "mismatch": "AI_REF_MISMATCH", "missing": "AI_REF_MISSING", "label": "AI"}
RECEIPT_KEY_LABELS["audio_output"] = "audio"
RECEIPT_KEY_LABELS["game_output"] = "game_output"
RECEIPT_KEY_LABELS["game_gx_output"] = "GX package"

GAME_OUTPUT_PACKAGE = ("initial_game_output", "relocated_game_output", "game_fixture_identity",
                       "game_output_identity", "game_wrong_video", "game_wrong_audio", "game_wrong_rumble",
                       "game_short_elf", "game_short_expectations", "game_output_refused")
GAME_OUTPUT_PACKAGE_REQUIRED_SOURCES = {
    "LICENSE", "fixtures/game/recipe.json", "fixtures/game-probe/form-rule.json",
    "fixtures/game-probe/link.ld", "fixtures/game-probe/probe.elf", "fixtures/game-probe/start.s",
    "tools/bounded_process.py", "tools/producer_bounded.py",
}


def audio_test_row(stage_id, binary, predecessor, cases, flags, **fields):
    source = "tests/" + binary + ".c"
    return si_stage(stage_id, fields.pop("marker", source), requires=predecessor,
                    ctest=(binary,), inventories={binary: Floor(cases)},
                    exit42=si_regex_controls(*((binary, "--" + flag, binary.upper() + "_" + flag.upper().replace("-", "_"))
                                              for flag in flags)),
                    reference=(source,), reference_script=AI_REFERENCE_SCRIPT,
                    sources=(source,) + fields.pop("sources", ()), artifacts=(binary,) + fields.pop("artifacts", ()),
                    **fields)


def audio_hook(script, when, args, tag, sample, **fields):
    pattern = re.compile(re.escape(tag) + (r"(\{.*\})" if isinstance(sample, dict) else r"cases=([1-9][0-9]*)"))
    line = tag + (json.dumps(sample, sort_keys=True) if isinstance(sample, dict) else sample)
    return dict(script=script, when=when, isolated=True, args=args, pattern=pattern, sample=line,
                single_line=True, **fields)


def audio_probe_sample(verdict):
    route = AI_ROUTES[verdict]
    paths = (AI_REFERENCE_SCRIPT, AI_VECTORS, AI_RECORDED_SOURCES, AI_FREEZE, AI_PROBE_SCRIPT) + AI_PROBE_INPUTS
    if verdict == "over-cut":
        paths += (AI_FALLBACK,)
    return dict(status="passed", guest_producer_invocations=0, cut_verdict=verdict, selected_route=route,
                bindings_sha256={path: "a" * 64 for path in paths})



# Phase 46 rows (QUAL-01): the homebrew-cpu-1 native tests, the offline oracle checks and the developer-kit and workload
# controls. Each native test prints one pass line and one JSON report line; the report is parsed with cpu_report_json.
CPU_ORACLE_FILES = tuple("fixtures/cpu-oracle/" + name for name in (
    "inventory.tsv", "vectors.txt", "known-answers.txt", "sweep-verdicts.txt", "encodings.json", "encodings.s",
    "manual-mnemonics.txt", "freeze.json", "amendments.json", "bounds.json", "baseline.md", "source-inventory.md"))
CPU_COMMON_SOURCES = ("CMakeLists.txt", "include/gamecubicle/gamecubicle.h", "src/cpu.h", "src/machine.c")
CPU_ORACLE_SCRIPT = "tools/cpu_oracle_check.py"
CPU_SWEEP_SCRIPT = "tools/cpu_sweep_gen.py"
CPU_MODEL_SCRIPT = "tools/cpu_reference.py"
CPU_HISTORY_VERIFIED = "oracle_before_core_verified"
CPU_API_CASES = Floor((
    "cpu_profile_contract", "cpu_legacy_refusals", "cpu_legacy_alignment", "cpu_edge_table", "cpu_known_answers",
    "cpu_arithmetic", "cpu_logical", "cpu_rotate_shift", "cpu_compare", "cpu_cr", "cpu_spr", "cpu_branch",
    "cpu_load", "cpu_multiple", "cpu_store", "cpu_cache", "cpu_sync", "cpu_trap", "cpu_system", "cpu_time_base",
    "cpu_float", "cpu_paired_single", "cpu_mmu", "cpu_string", "cpu_atomic", "cpu_external", "cpu_other"))
CPU_API_FIELDS = ("xer", "gpr", "cr", "lr", "ctr", "pc", "mem", "stop")
CPU_SWEEP_CASES = Floor(("cpu_sweep_verdicts", "cpu_sweep_primaries", "cpu_sweep_extended", "cpu_sweep_key_table"))
CPU_FUZZ_CASES = Floor(("cpu_fuzz_words", "cpu_fuzz_partitions", "cpu_fuzz_rechecks", "cpu_fuzz_full_ram"))
# Phase 50 (50p): the fpu_api report's exact case inventory and the four wrong-result fields. The names are the
# measured output of tests/fpu_api.c: the fixed policy/state groups, the refusal class, the tracer/refusal pairs
# and one case per supported form. FPU_API_CASES_50 is the frozen 50p snapshot (the 44 names that landed with
# 50p); Phase 51 adds the double groups and forms to FPU_API_CASES, and 51p declares that extended set. Keeping
# the two separate stops the 50p row's historical inventory from growing when a later phase extends the constant.
FPU_API_CASES_50 = Floor((
    "fpu_inspector_seam", "fpu_handler_fadds", "fpu_profile4_entry", "fpu_guest_clear_refusals",
    "fpu_enabled_exception_policy", "fpu_lfsu_update_alias", "fpu_address_policy",
    "fpu_extreme_fma_alignment", "fpu_refusal_class", "fpu_profile8_tracer",
    "fpu_profile7_refusal", "fpu_profile7_load_refusal",
    "fpu_fadds", "fpu_fsubs", "fpu_fmuls", "fpu_fdivs", "fpu_fmadds", "fpu_fmsubs", "fpu_fnmadds",
    "fpu_fnmsubs", "fpu_fsel", "fpu_fabs", "fpu_fneg", "fpu_fnabs", "fpu_fmr", "fpu_frsp", "fpu_fctiw",
    "fpu_fctiwz", "fpu_fcmpo", "fpu_fcmpu", "fpu_mffs", "fpu_mtfsf", "fpu_mtfsfi", "fpu_mtfsb0",
    "fpu_mtfsb1", "fpu_mcrfs", "fpu_lfs", "fpu_lfsu", "fpu_stfs", "fpu_stfsu", "fpu_lfsx", "fpu_lfsux",
    "fpu_stfsx", "fpu_stfsux"))
FPU_API_DOUBLE_CASES = Floor((
    "fpu_double_address_policy", "fpu_double_update_alias", "fpu_profile7_double_refusal",
    "fpu_lfd", "fpu_lfdu", "fpu_lfdx", "fpu_lfdux", "fpu_stfd", "fpu_stfdu", "fpu_stfdx", "fpu_stfdux",
    "fpu_stfiwx", "fpu_fadd", "fpu_fsub", "fpu_fmul", "fpu_fdiv", "fpu_fmadd", "fpu_fmsub", "fpu_fnmadd",
    "fpu_fnmsub"))
FPU_API_CASES = Floor(FPU_API_CASES_50 | FPU_API_DOUBLE_CASES)
FPU_API_FIELDS = ("fpr", "fpscr", "msr", "stop")
# The FPU profile page's load-bearing boundaries and phrases (51p), mirroring the 47p/IRQ profile rows.
FPU_PROFILE_DOC = "docs/homebrew-fpu-profile.md"
FPU_PROFILE_HEADINGS = ("Scope and non-claims", "Registers and state", "Forms", "Behavior",
                        "The hard-float devkit", "The two workloads", "Verification inventory", "Sources")
FPU_PROFILE_PHRASES = ("hardware-unverified", "no float printf", "130679")
# Native tests whose pass line precedes one JSON report line, and the fixture arguments their exit-42 controls need.
FPU_RENDER_CASES = Floor("fpu_render_" + name for name in (
    "buffer", "profile8", "stream", "frame_geometry", "frame_bytes", "nonblank"))
FPU_RENDER_FILES = tuple("fixtures/fpu-oracle/render/" + name for name in (
    "buffer.bin", "frame.yuyv", "expectation.json"))
FPU_LIMITS_PHRASES = (
    "spec-derived, not hardware-exact", "Gekko double is inference", "25-bit", "fmul(s)",
    "fres", "frsqrte", "exact tables", "refused forms", "enabled floating-point exception condition",
    "refuses the instruction with no mutation", "no float printf", "no paired singles", "GQR",
    "SysV ABI", "not the libogc EABI", "no libogc/SDK, hardware, retail or third-party GameCube compatibility claim")
# Phase 75 (75p): the developer kit's platform layer on its committed frame guest. The harness prints a pass line and a
# report line; its three failing controls take the same three files as its CTest.
PLATFORM_CASES = Floor(("platform_sequence", "platform_tear_detected", "platform_cadence", "platform_pad",
                        "platform_no_pad"))
PLATFORM_FILES = tuple("fixtures/platform/" + name for name in ("frames.dol", "frames-tear.dol", "expected.tsv"))
# Phase 76 (76p): the committed Anarch image against the frames of its host build. The harness prints a pass line and a
# report line; its three failing controls take the same four files as its CTest. It reports the two full-run cases only
# after the whole tape, so a prefix run is told apart by their absence (anarch_lane_problems).
ANARCH_CASES = Floor(("anarch_sequence", "anarch_cadence", "anarch_milestones"))
ANARCH_FULL_RUN_CASES = ("anarch_coverage", "anarch_levels")
# Frames anarch_api compares in each lane (keyed by sanitizers), the checks of its case anarch_cadence: the whole tape
# natively, under sanitizers the --prefix that CMakeLists.txt gives it.
ANARCH_LANE_FRAMES = {False: 4350, True: 300}
ANARCH_FILES = tuple("fixtures/anarch/" + name for name in ("anarch.dol", "anarch-slow.dol", "tape.txt", "expected.tsv"))
CPU_REPORT_PASS = {"fpu_render_api": "FPU_RENDER_PASS ","cpu_api": "CPU_API_PASS ", "cpu_sweep_api": "CPU_SWEEP_PASS ",
                   "cpu_fuzz_api": "CPU_FUZZ_PASS ", "fpu_api": "FPU_API_PASS ", "platform_api": "PLATFORM_PASS ",
                   "anarch_api": "ANARCH_PASS "}
CPU_CONTROL_ARGS = {
    "anarch_api": ANARCH_FILES,
    "platform_api": PLATFORM_FILES,
    "fpu_render_api": FPU_RENDER_FILES[:2],
    "cpu_api": tuple("fixtures/cpu-oracle/" + name for name in ("inventory.tsv", "vectors.txt", "known-answers.txt")),
    "cpu_sweep_api": ("fixtures/cpu-oracle/sweep-verdicts.txt",),
    "cpu_fuzz_api": ("fixtures/cpu-oracle/vectors.txt",),
    "fpu_api": tuple("fixtures/fpu-oracle/" + name for name in
                     ("inventory.tsv", "vectors.txt", "known-answers.txt"))}
CPU_PYTHON_CTEST = frozenset({"runner_controls", "devkit_controls", "workload_controls",
                              "deck_core_observe_controls", "deck_core_oracle", "fpu_controls",
                              "fpu_oracle_controls", "fpu_workload_controls", "fpu_render_controls",
                              "stage_timings_controls"})
CPU_NATIVE_CTEST = frozenset(CPU_REPORT_PASS)
# Phase 48 rows: the FPU oracle ledgers and records, the producer-spike verdict, the pre-FPU bounds and the profile-8
# scan controls. The nine oracle files are the evidence set the checker reads and that 48i lands; the pre-FPU bounds
# and baseline belong to the later 48b row, so 48i never names a later stage's output. The script is listed separately.
FPU_ORACLE_FILES = tuple("fixtures/fpu-oracle/" + name for name in (
    "semantics-ledger.tsv", "contradiction-ledger.tsv", "inventory.tsv", "encodings.s", "encodings.json",
    "source-inventory.md", "upstream.json", "recipe-fpu.json", "producer-spike.json"))
PAIRED_FREEZE_SHA256 = "9eb759b32163181bd363b6e83a41702a34a445a791768fed14f9bd44608fde6b"
FPU_ORACLE_SCRIPT = "tools/fpu_oracle_check.py"
FPU_WORKLOAD_SOURCES = tuple("fixtures/fpu-oracle/workloads/" + name for name in (
    "abi/abi_probe.c", "hmm/hmm_subset.c", "kit/libc.c", "kit/devkit/link.ld", "kit/devkit/start.s",
    "kit/devkit/include/getopt.h", "kit/devkit/include/math.h", "kit/devkit/include/stdio.h",
    "kit/devkit/include/stdlib.h", "mandel/mandel_main.c"))


def cpu_hook(script, args, tag, sample):
    # An offline checker hook: one pass line made of the tag and positive counts or names.
    pattern = re.compile(re.escape(tag) + r"(?: [a-z_]+=(?:[1-9][0-9]*|[a-z_]+))*")
    return dict(script=script, when="self_test", isolated=True, args=args, pattern=pattern, sample=sample,
                exact_line=True)


def fixed_hook(script, args, line):
    # A checker hook whose counts are fixed: exactly this one pass line, so a lost mutant, variant or frame is refused.
    return dict(script=script, when="self_test", isolated=True, args=args, pattern=re.compile(re.escape(line)),
                sample=line, exact_line=True)


# The FPU checker self-test names every caught fault in one comma-joined `caught=` payload, so its hook needs a value
# pattern wider than the plain positive-count/name one. The sample is the exact measured line.
FPU_ORACLE_SELF_TEST_LINE = re.compile(
    r"FPU_ORACLE_PASS mode=self-test cases=([1-9][0-9]*) caught=[a-z0-9_,]+")


def cpu_exact_controls(exe, flags_and_markers, **limit):
    # limit: timeout=seconds for a control that cannot keep the default of the exit-42 run (10 s, scaled).
    return tuple({"exe": exe, "flag": flag, "mode": "exact", "text": marker, **limit}
                 for flag, marker in flags_and_markers)


def cpu_stage_sources(*names):
    return CPU_COMMON_SOURCES + tuple(names)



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
                     "args": ("--build-dir", "{B}", "--campaign")},
                    # The pool, row-order and cache controls; no build.
                    fixed_hook("tools/si_mutants.py", ("--self-check",), "SI_MUTANTS_SELF_CHECK_PASS"))),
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
                     "args": ("--build-dir", "{B}", "--campaign")},
                    # One line per refusal, then this count: a lost control is refused. No build.
                    {"script": "tools/irq_mutants.py", "when": "self_test", "isolated": True, "args": ("--self-check",),
                     "pattern": re.compile(r"IRQ_MUTANTS_SELFCHECK_PASS cases=28"),
                     "sample": "IRQ_MUTANTS_SELFCHECK_PASS cases=28"})),
    si_stage("21d", IRQ_PROFILE_DOC, requires="21u", sources=(IRQ_PROFILE_DOC,),
             docs={IRQ_PROFILE_DOC: IRQ_PROFILE_HEADINGS}, phrases={IRQ_PROFILE_DOC: IRQ_PROFILE_PHRASES}),
    si_stage("22o", AI_FREEZE, requires="21d", sources=AI_ORACLE_INPUTS,
             hooks=tuple(audio_hook(AI_REFERENCE_SCRIPT, "self_test", (arg,), "", payload, payload=payload)
                         for arg, payload in (("--check", AI_ORACLE_PASS), ("--self-test", AI_ORACLE_PASS),
                                              ("--labels", dict(AI_ORACLE_PASS, labels=AI_LABELS))))),
    si_stage("22p", AI_PROBE_MARKER, requires="22o", sources=(AI_PROBE_SCRIPT,) + AI_PROBE_INPUTS,
             hooks=(audio_hook(AI_PROBE_SCRIPT, "self_test", ("--self-test",), "PROBE_AI_SELFTEST_PASS ", "cases=1"),
                    audio_hook(AI_PROBE_SCRIPT, "self_test", ("--check",), "PROBE_AI_CHECK_PASS ",
                               audio_probe_sample("within-cut"), audio_probe=True))),
    audio_test_row("23d", "ai_device_api", "22p",
                   ("ai_profile_caps", "ai_register_widths", "ai_rate_matrix", "ai_compare_edges", "ai_pi_sources",
                    "ai_pi_masks", "ai_dma_startup", "ai_dma_reload", "ai_same_tick_order", "ai_deadline_store",
                    "ai_split_invariance", "ai_ram_capture", "ai_dma_bounds", "ai_disabled_silence",
                    "ai_dsp_refusals"), ("wrong-result", "wrong-split", "wrong-capture"),
                   sources=("src/ai.h", "src/test_ai.h"),
                   private_symbols=("gc_test_ai_snapshot", "gc_test_ai_set_ticks")),
    audio_test_row("24a", "audio_api", "23d",
                   ("audio_cursor", "audio_overrun", "audio_homogeneous", "audio_sample_ticks", "audio_channels",
                    "audio_generation", "audio_atomic_refusal", "audio_failed_load", "audio_generation_overflow",
                    "audio_allocations", "audio_isolation", "audio_hash_exclusion"),
                   ("wrong-result", "wrong-generation"), sources=("src/audio_ring.h",),
                   private_symbols=("gc_test_audio_set_generation", "gc_test_audio_ring_hash")),
    audio_test_row("25g", "audio_guest_api", "24a",
                   ("audio_guest_layout", "audio_guest_pcm", "audio_guest_channels", "audio_guest_metadata",
                    "audio_guest_interrupts", "audio_guest_buffer_handoff", "audio_guest_split_invariance"),
                   ("wrong-byte", "wrong-channel", "wrong-tick"), marker="fixtures/ai/admission.json",
                   sources=("fixtures/ai/admission.json", "fixtures/ai/recipe.json", "fixtures/ai/oracle.json",
                            "tools/build_ai.py"),
                   artifacts=("generated/ai.elf", "generated/ai_fixture.h", "ai-proof.json"), package=AI_PACKAGE,
                   receipt_keys=("audio_output",), fixture_products=(("ai.elf", "fixtures/ai/admission.json", "product.sha256"),),
                   hooks=tuple(audio_hook("tools/build_ai.py", when, ("--build-dir", "{B}", arg), "AI_PROOF_PASS ",
                                          SI_PROOF_PAYLOAD, payload=SI_PROOF_PAYLOAD)
                               for when, arg in (("prepare", "--prepare"), ("generate", "--generate-outputs"),
                                                 ("check", "--check"))) +
                         (audio_hook("tools/build_ai.py", "self_test", ("--self-test",), "AI_BUILD_SELFTEST_PASS ", "cases=1"),)),
    si_stage("25m", "tools/ai_mutants.py", requires="25g", sources=("tools/ai_mutants.py",),
             campaign_key="ai_mutants", mutants=set(AI_PRIMARY) | {"unmutated_control"},
             hooks=({"script": "tools/ai_mutants.py", "when": "self_test", "isolated": True,
                     "args": ("--preflight",), "pattern": re.compile(r"AI_MUTANTS_PREFLIGHT_PASS mutants=18"),
                     "sample": "AI_MUTANTS_PREFLIGHT_PASS mutants=18"},
                    {"script": "tools/ai_mutants.py", "when": "campaign", "isolated": True, "timeout": 900,
                     "args": ("--build-dir", "{B}", "--campaign")})),
    si_stage("25d", "docs/homebrew-audio-profile.md", requires="25m", sources=("docs/homebrew-audio-profile.md",),
             docs={"docs/homebrew-audio-profile.md": ("Scope and non-claims", "AI and AI DMA", "Timing and capture",
                                                      "PCM layout and lifecycle", "Verification inventory", "Sources"),
                   "docs/qualification.md": ("Installed audio qualification",)},
             phrases={"docs/homebrew-audio-profile.md": ("hardware-unverified", "no DSP execution", "left then right"),
                      "docs/qualification.md": ("hardware-unverified", "no retail audio qualification")}),
    si_stage("27g", "tests/game_guest_api.c", requires="25d", ctest=("game_guest_api",),
             inventories={"game_guest_api": {"game_guest_replay", "game_guest_unsupported_entry"}},
             exit42=({"exe": "game_guest_api", "flag": "--wrong-mailbox", "mode": "exact",
                      "text": "EXPECTED_GAME_WRONG_MAILBOX checkpoint=boot word=score observed=0 expected=1"},
                     {"exe": "game_guest_api", "flag": "--unsupported-entry", "mode": "exact",
                      "text": "EXPECTED_GAME_UNSUPPORTED_ENTRY pc=80003100 instruction=00000000 retired=0 sticky=1"}),
             sources=("CMakeLists.txt", "tests/game_guest_api.c", "tools/materialize_game_replay.py",
                      "tools/game_inputs.py", "tools/game_reference.py", "tools/build_game.py",
                      "tools/probe_game.py", "fixtures/game/fixture.elf", "fixtures/game/admission.json",
                      "fixtures/game-oracle/contract.json", "fixtures/game-oracle/tape.json",
                      "fixtures/game-oracle/oracle.json", "fixtures/game-oracle/freeze.json",
                      "fixtures/game-probe/guest.c", "fixtures/game-probe/probe-report.json",
                      "docs/homebrew-audio-profile.md", "docs/homebrew-si-profile.md",
                      "include/gamecubicle/gamecubicle.h", "src/vi.h", "src/si.h", "src/ai.h",
                      "src/audio_ring.h", "src/machine.c", "src/cpu.h"),
             artifacts=("game_guest_api", "generated/game_replay_fixture.h")),
    si_stage("28g", "tests/game_output_api.c", requires="27g", ctest=("game_output_api",),
             inventories={"game_output_api": {"game_output_replay", "game_output_malformed_elf",
                                              "game_output_short_budget", "game_output_no_progress",
                                              "game_output_refusals"}},
             exit42=tuple({"exe": "game_output_api", "flag": flag, "mode": "exact", "text": marker}
                          for flag, marker in (("--wrong-video",
                              "EXPECTED_GAME_OUTPUT_WRONG_VIDEO checkpoint=boot byte=0"),
                             ("--wrong-audio",
                              "EXPECTED_GAME_OUTPUT_WRONG_AUDIO checkpoint=boot serial=0 channel=left"),
                             ("--wrong-rumble",
                              "EXPECTED_GAME_OUTPUT_WRONG_RUMBLE checkpoint=complete_rumble member=motor"))),
             sources=("CMakeLists.txt", "tests/game_output_api.c", "consumer/game_replay.c",
                      "consumer/game_replay.h", "tools/materialize_game_replay.py", "tools/game_reference.py",
                      "tools/game_inputs.py", "tools/build_game.py", "tools/probe_game.py",
                      "fixtures/game/fixture.elf", "fixtures/game/admission.json",
                      "fixtures/game-oracle/contract.json", "fixtures/game-oracle/tape.json",
                      "fixtures/game-oracle/oracle.json", "fixtures/game-oracle/freeze.json",
                      "fixtures/game-probe/guest.c", "fixtures/game-probe/probe-report.json",
                      "docs/homebrew-audio-profile.md", "docs/homebrew-si-profile.md",
                      "include/gamecubicle/gamecubicle.h", "src/vi.h", "src/si.h", "src/ai.h",
                      "src/audio_ring.h", "src/machine.c", "src/cpu.h"),
             artifacts=("game_output_api", "generated/game-expectations.bin")),
    si_stage("28p", "tools/game_package_proof.py", requires="28g",
             sources=("tools/game_package_proof.py", "consumer/CMakeLists.txt", "consumer/main.c",
                      "consumer/game_replay.c", "consumer/game_replay.h", "tools/package_check.py",
                      "tools/check.py", "tools/materialize_game_replay.py",
                      "fixtures/si-stages.txt",
                      "fixtures/original-sum.json", "fixtures/game/admission.json", "fixtures/game/fixture.elf",
                      "LICENSE", "fixtures/game/recipe.json", "fixtures/game-probe/form-rule.json",
                      "fixtures/game-probe/link.ld", "fixtures/game-probe/probe.elf",
                      "fixtures/game-probe/start.s", "tools/bounded_process.py", "tools/producer_bounded.py",
                      "docs/qualification.md", "docs/game-probe-profile.md"),
             docs={"docs/qualification.md": ("Installed game qualification",),
                   "docs/game-probe-profile.md": ("Synthetic direct entry for the admitted game",)},
             phrases={"docs/qualification.md": ("scripted headless embedding", "hardware-unverified"),
                      "docs/game-probe-profile.md": ("scripted headless embedding", "hardware-unverified")},
             package=GAME_OUTPUT_PACKAGE, receipt_keys=("game_output",)),
    si_stage(GAME_GX_STAGE, "tools/game_gx_package_proof.py", requires="28p",
             ctest=("gx_api",), inventories={"gx_api": GAME_GX_CTEST_CASES},
             sources=GAME_GX_SOURCES, artifacts=GAME_GX_ARTIFACTS,
             private_symbols=("gc_test_gx_snapshot", "gc_test_si_port0_reply"),
             package=GAME_GX_PACKAGE, receipt_keys=("game_gx_output",)),
    si_stage("46c", "tests/cpu_api.c", requires=GAME_GX_STAGE, ctest=("cpu_api",),
             inventories={"cpu_api": CPU_API_CASES},
             exit42=cpu_exact_controls("cpu_api", (("--wrong-result" + ("" if field == "xer" else "=" + field),
                                                    "EXPECTED_CPU_API_WRONG_RESULT case=subfc/1")
                                                   for field in CPU_API_FIELDS)),
             sources=cpu_stage_sources("tests/cpu_api.c", "fixtures/cpu-oracle/inventory.tsv",
                                       "fixtures/cpu-oracle/vectors.txt", "fixtures/cpu-oracle/known-answers.txt"),
             artifacts=("cpu_api",)),
    si_stage("46s", "tests/cpu_sweep_api.c", requires="46c", ctest=("cpu_sweep_api",),
             inventories={"cpu_sweep_api": CPU_SWEEP_CASES},
             exit42=si_regex_controls(("cpu_sweep_api", "--wrong-verdict", "CPU_SWEEP_WRONG_VERDICT"),
                                      ("cpu_sweep_api", "--wrong-key-table", "CPU_SWEEP_WRONG_KEY_TABLE")),
             sources=cpu_stage_sources("tests/cpu_sweep_api.c", CPU_SWEEP_SCRIPT, CPU_MODEL_SCRIPT,
                                       "fixtures/cpu-oracle/sweep-verdicts.txt"),
             artifacts=("cpu_sweep_api",),
             hooks=(cpu_hook(CPU_SWEEP_SCRIPT, ("--check",), "CPU_SWEEP_GEN_PASS", "CPU_SWEEP_GEN_PASS words=8750"),
                    cpu_hook(CPU_SWEEP_SCRIPT, ("--self-test",), "CPU_SWEEP_GEN_SELFTEST_PASS",
                             "CPU_SWEEP_GEN_SELFTEST_PASS"))),
    si_stage("46f", "tests/cpu_fuzz_api.c", requires="46s", ctest=("cpu_fuzz_api",),
             inventories={"cpu_fuzz_api": CPU_FUZZ_CASES},
             exit42=si_regex_controls(("cpu_fuzz_api", "--wrong-leak", "CPU_FUZZ_WRONG_LEAK"),
                                      ("cpu_fuzz_api", "--wrong-leak=ram", "CPU_FUZZ_WRONG_LEAK")),
             sources=cpu_stage_sources("tests/cpu_fuzz_api.c", "fixtures/cpu-oracle/vectors.txt"),
             artifacts=("cpu_fuzz_api",)),
    si_stage("46o", CPU_ORACLE_SCRIPT, requires="46f", sources=(CPU_ORACLE_SCRIPT, CPU_MODEL_SCRIPT) + CPU_ORACLE_FILES,
             hooks=tuple(cpu_hook(CPU_ORACLE_SCRIPT, (flag,), "CPU_ORACLE_PASS mode=" + flag[2:],
                                  "CPU_ORACLE_PASS mode=%s rows=1" % flag[2:])
                         for flag in ("--check-inventory", "--check-words", "--check-encodings", "--check-vectors",
                                      "--check-public"))),
    si_stage("46r", "tests/runner_controls.py", requires="46o",
             ctest=("runner_controls", "devkit_controls", "workload_controls"),
             sources=("CMakeLists.txt", "tests/runner_controls.py", "tests/devkit_controls.py",
                      "tests/workload_controls.py", "tools/gcrun.c", "tools/devkit_scan.py", "tools/devkit_dol.py",
                      "tools/devkit_build.py", "tools/upstream_fetch.py", "tools/run_workloads.py",
                      "fixtures/upstream/admission.json", "fixtures/workloads/admission.json"),
             hooks=(cpu_hook("tools/devkit_scan.py", ("--self-test",), "DEVKIT_SCAN_SELF_TEST_PASS",
                             "DEVKIT_SCAN_SELF_TEST_PASS keys=117"),
                    cpu_hook("tools/devkit_dol.py", ("--self-test",), "DEVKIT_DOL_SELF_TEST_PASS",
                             "DEVKIT_DOL_SELF_TEST_PASS"),
                    cpu_hook("tools/devkit_build.py", ("check",), "DEVKIT_CHECK_PASS", "DEVKIT_CHECK_PASS sources=13"),
                    cpu_hook("tools/devkit_build.py", ("--self-test",), "DEVKIT_SELF_TEST_PASS", "DEVKIT_SELF_TEST_PASS"),
                    cpu_hook("tools/upstream_fetch.py", ("--self-test",), "UPSTREAM_SELF_TEST_PASS",
                             "UPSTREAM_SELF_TEST_PASS cases=8"),
                    cpu_hook("tools/run_workloads.py", ("check",), "WORKLOADS_CHECK_PASS", "WORKLOADS_CHECK_PASS programs=13"),
                    cpu_hook("tools/run_workloads.py", ("--self-test",), "WORKLOADS_SELF_TEST_PASS",
                             "WORKLOADS_SELF_TEST_PASS cases=13"))),
    si_stage("47p", "docs/homebrew-cpu-profile.md", requires="46r",
             ctest=("deck_core_observe_controls", "deck_core_oracle"),
             sources=("docs/homebrew-cpu-profile.md", "README.md", "docs/steam-deck.md",
                      "libretro/deck/README.md", "libretro/deck-core/README.md",
                      "docs/upstream-workloads.md", "docs/devkit.md", "docs/qualification.md",
                      "tools/game_2048_reference.py", "tools/build_game_2048.py",
                      "tools/deck_core_observe.py", "tools/deck_candidate.py",
                      "libretro/core.c", "libretro/smoke.c", "CMakeLists.txt", "fixtures/si-stages.txt",
                      "tests/deck_core_observe_controls.py",
                      "fixtures/game-2048/admission.json", "fixtures/game-2048/contract.json",
                      "fixtures/game-2048/freeze.json", "fixtures/game-2048/oracle.json",
                      "fixtures/game-2048/producer.json", "fixtures/game-2048/recipe.json",
                      "fixtures/game-2048/rights.json", "fixtures/game-2048/tape.json",
                      "fixtures/game-2048/guest.c", "fixtures/game-2048/link.ld",
                      "fixtures/game-2048/start.s"),
             globs=("fixtures/game-2048/include/*.h",),
             docs={"docs/homebrew-cpu-profile.md": CPU_PROFILE_HEADINGS,
                   "docs/qualification.md": ("Installed 2048 play qualification",)},
             phrases={"docs/homebrew-cpu-profile.md": ("homebrew-cpu-1", "65143", "hardware-unverified"),
                      "README.md": ("Paddle, Route, 2048, Vector Relay and Anarch", "homebrew-cpu-1"),
                      "libretro/deck/README.md": ("Paddle, Route, 2048, Vector Relay and Anarch",),
                      "libretro/deck-core/README.md": ("Paddle, Route, 2048, Vector Relay and Anarch",),
                      "docs/steam-deck.md": QUAL_02_PHRASES + ("five exact DOLs", "per-title geometry"),
                      "docs/qualification.md": QUAL_02_PHRASES,
                      "docs/upstream-workloads.md": ("test mode", "playable guest"),
                      "docs/devkit.md": ("playable guest",)},
             hooks=(cpu_hook("tools/game_2048_reference.py", ("--check",), "GAME_2048_REFERENCE_PASS",
                             "GAME_2048_REFERENCE_PASS checkpoints=7"),
                    cpu_hook("tools/game_2048_reference.py", ("--self-test",),
                             "GAME_2048_REFERENCE_SELF_TEST_PASS",
                             "GAME_2048_REFERENCE_SELF_TEST_PASS mutants=5"))),
    # Phase 48 rows (v1.6): the producer-spike verdict, the FPU oracle ledger and inventory, the pre-FPU bounds and the
    # profile-8 scan controls. A stop spike record intentionally fails the 48p hook; the phase is then blocked.
    si_stage("48p", "fixtures/fpu-oracle/producer-spike.json", requires="47p",
             sources=("fixtures/fpu-oracle/producer-spike.json", "fixtures/fpu-oracle/upstream.json",
                      "fixtures/fpu-oracle/recipe-fpu.json", "tools/fpu_producer_spike.py", FPU_ORACLE_SCRIPT,
                      "fixtures/compiled/admission.json", "fixtures/compiled/recipe.json") + FPU_WORKLOAD_SOURCES,
             hooks=(cpu_hook(FPU_ORACLE_SCRIPT, ("--check-spike",), "FPU_ORACLE_PASS mode=check-spike",
                             "FPU_ORACLE_PASS mode=check-spike verdict=pass workloads=2 forms=4"),)),
    si_stage("48i", "fixtures/fpu-oracle/inventory.tsv", requires="48p",
             sources=FPU_ORACLE_FILES + (FPU_ORACLE_SCRIPT, "tools/devkit_scan.py",
                                         "fixtures/cpu-oracle/inventory.tsv", "fixtures/cpu-oracle/encodings.json"),
             hooks=(cpu_hook(FPU_ORACLE_SCRIPT, ("--check-inventory",), "FPU_ORACLE_PASS mode=check-inventory",
                             "FPU_ORACLE_PASS mode=check-inventory rows=65 admit=49 refuse=16 keys=166"),
                    cpu_hook(FPU_ORACLE_SCRIPT, ("--check-encodings",), "FPU_ORACLE_PASS mode=check-encodings",
                             "FPU_ORACLE_PASS mode=check-encodings words=13 not_assembled=1"),
                    cpu_hook(FPU_ORACLE_SCRIPT, ("--check-ledger",), "FPU_ORACLE_PASS mode=check-ledger",
                             "FPU_ORACLE_PASS mode=check-ledger rules=31 resolved=22 project_defined=9 "
                             "contradictions=13 superseded=13"),
                    cpu_hook(FPU_ORACLE_SCRIPT, ("--check-recipe",), "FPU_ORACLE_PASS mode=check-recipe",
                             "FPU_ORACLE_PASS mode=check-recipe base=18 added=2 total=20 forbidden=7 link=5"),
                    cpu_hook(FPU_ORACLE_SCRIPT, ("--check-upstream",), "FPU_ORACLE_PASS mode=check-upstream",
                             "FPU_ORACLE_PASS mode=check-upstream upstreams=2 files=15 licenses=2"),
                    cpu_hook(FPU_ORACLE_SCRIPT, ("--check-public",), "FPU_ORACLE_PASS mode=check-public",
                             "FPU_ORACLE_PASS mode=check-public files=38"),
                    {"script": FPU_ORACLE_SCRIPT, "when": "self_test", "isolated": True,
                     "args": ("--self-test",), "pattern": FPU_ORACLE_SELF_TEST_LINE,
                     "sample": "FPU_ORACLE_PASS mode=self-test cases=58 caught=duplicate_form_id,wrong_admit_count,key_collision,missing_float_row,wrong_word,private_path,spike_missing_floor,spike_wrong_producer,spike_tests_sum,spike_private_path,ledger_unresolved,ledger_missing_rule,ledger_resolved_project_cite,ledger_project_manual_cite,ledger_private_path,contradiction_missing_rule,contradiction_wrong_status,contradiction_missing_claim,bounds_missing_runtime_key,bounds_nonpositive,receipt_missing,receipt_no_archive_hash,receipt_private_path,receipt_generated_case,receipt_divergence_no_resolution,receipt_qemu_pass_without_model,receipt_table_sum,receipt_case_count_line,receipt_total_row,receipt_zero_exclusion,spike_stop_refused,spike_expect_stop_pass,spike_stop_malformed,vector_changed_line,vector_form_without_case,vector_policy_label_without_case,vector_label_stop_mismatch,vector_missing_mode,known_without_derivation,known_count_below_60,known_unknown_cite,known_edge_without_answer,known_missing_form,known_model_disagrees,bulk_flipped_digest,bulk_cases_255,bulk_crlf_block,sweep_flipped_word,sweep_profile7_accept,sweep_missing_form_word,sweep50_flipped_word,sweep50_missing_form_word,history_frozen_input_changed,history_phase_start_reordered,history_amendments_not_empty,history_missing_freeze_commit,history_shallow_unavailable,history_export_unavailable",
                     "exact_line": True})),
    si_stage("48b", "fixtures/fpu-oracle/bounds.json", requires="48i",
             sources=("fixtures/fpu-oracle/bounds.json", "fixtures/fpu-oracle/baseline.md",
                      "tools/fpu_bench_verdict.py", "tools/bench.py", "tools/bench_verdict.py", FPU_ORACLE_SCRIPT),
             hooks=(cpu_hook("tools/fpu_bench_verdict.py", ("--self-test",), "FPU_BENCH_VERDICT_SELFTEST_PASS",
                             "FPU_BENCH_VERDICT_SELFTEST_PASS cases=134"),
                    cpu_hook("tools/fpu_bench_verdict.py", ("--check-bounds",), "FPU_BOUNDS_PASS",
                             "FPU_BOUNDS_PASS fields=9"))),
    si_stage("48r", "tests/fpu_controls.py", requires="48b", ctest=("fpu_controls",),
             sources=("tests/fpu_controls.py", "tools/devkit_scan.py", FPU_ORACLE_SCRIPT, "CMakeLists.txt",
                      "fixtures/fpu-oracle/encodings.s", "fixtures/fpu-oracle/encodings.json",
                      "fixtures/cpu-oracle/inventory.tsv", "fixtures/cpu-oracle/encodings.json"),
             hooks=(cpu_hook("tools/devkit_scan.py", ("--self-test", "--profile", "8"), "DEVKIT_SCAN_SELF_TEST_PASS",
                             "DEVKIT_SCAN_SELF_TEST_PASS profile=8 keys=166"),)),
    # Later v1.6 rows are pre-declared and inert: a marker-only source and a chained requires, with no hooks, CTest
    # cases or inventories, so a row cannot activate evidence before its marker exists. Each owning phase extends its
    # own row and appends its marker to fixtures/si-stages.txt in that phase.
    si_stage("49c", "fixtures/fpu-oracle/vectors.txt", requires="48r",
             sources=("fixtures/fpu-oracle/vectors.txt",),
             hooks=(cpu_hook("tools/fpu_reference.py", ("--check",), "FPU_REF_PASS",
                             "FPU_REF_PASS forms=64 cases=2169 known=77 bulk=16"),)),
    si_stage("49s", "fixtures/fpu-oracle/known-answers.txt", requires="49c",
             sources=("fixtures/fpu-oracle/known-answers.txt",),
             hooks=(cpu_hook(FPU_ORACLE_SCRIPT, ("--check-known",), "FPU_ORACLE_PASS mode=check-known",
                             "FPU_ORACLE_PASS mode=check-known known=77 forms=49"),)),
    si_stage("49f", "fixtures/fpu-oracle/freeze.json", requires="49s",
             sources=("fixtures/fpu-oracle/freeze.json", "fixtures/fpu-oracle/amendments.json",
                      "fixtures/fpu-oracle/model-baseline.md", "fixtures/fpu-oracle/testfloat-receipt.md",
                      "fixtures/fpu-oracle/host-differential-receipt.md", "fixtures/fpu-oracle/qemu-receipt.md"),
             hooks=(cpu_hook(FPU_ORACLE_SCRIPT, ("--check-history",), "FPU_ORACLE_PASS mode=check-history",
                             "FPU_ORACLE_PASS mode=check-history status=oracle_before_core_verified pinned=17 amendments=5"),
                    cpu_hook(FPU_ORACLE_SCRIPT, ("--check-receipts",), "FPU_ORACLE_PASS mode=check-receipts",
                             "FPU_ORACLE_PASS mode=check-receipts receipts=3 divergences=none"))),
    si_stage("49o", "tools/fpu_reference.py", requires="49f",
             sources=("tools/fpu_reference.py", "tools/fpu_sweep_gen.py"),
             hooks=(cpu_hook("tools/fpu_reference.py", ("--check-ast",), "FPU_REF_AST_PASS",
                             "FPU_REF_AST_PASS files=1"),
                    dict(cpu_hook("tools/fpu_reference.py", ("--self-test",), "FPU_REF_SELFTEST_PASS",
                                  "FPU_REF_SELFTEST_PASS cases=77 mutants=4"), exact_line=False),
                    cpu_hook("tools/fpu_sweep_gen.py", ("--check",), "FPU_SWEEP_GEN_PASS",
                             "FPU_SWEEP_GEN_PASS words=231"),
                    cpu_hook("tools/fpu_sweep_gen.py", ("--self-test",), "FPU_SWEEP_GEN_SELFTEST_PASS",
                             "FPU_SWEEP_GEN_SELFTEST_PASS"))),
    si_stage("49r", "tests/fpu_oracle_controls.py", requires="49o", ctest=("fpu_oracle_controls",),
             sources=("tests/fpu_oracle_controls.py", "CMakeLists.txt"),
             hooks=(cpu_hook("tests/fpu_oracle_controls.py", (), "FPU_ORACLE_CONTROLS_PASS",
                             "FPU_ORACLE_CONTROLS_PASS cases=10"),)),
    si_stage("50p", "tests/fpu_phase50_controls.py", requires="49r", ctest=("fpu_api",),
             inventories={"fpu_api": FPU_API_CASES_50},
             exit42=cpu_exact_controls("fpu_api", tuple(
                 ("--wrong-result=" + field, "EXPECTED_FPU_API_WRONG_RESULT") for field in FPU_API_FIELDS)),
             sources=("src/fpu.h", "src/fpu_exec.h", "src/test_fpu.h", "src/cpu.h", "src/machine.c",
                      "src/interrupt.h", "include/gamecubicle/gamecubicle.h", "tests/fpu_api.c",
                      "tests/fpu_phase50_controls.py", "tests/cpu_sweep_api.c", "tests/cpu_fuzz_api.c",
                      "tests/int_api.c", "tests/allocation_api.c", "tests/cpu_api.c",
                      "tools/fpu_sweep_gen.py", "tools/fpu_oracle_check.py", "CMakeLists.txt",
                      "fixtures/fpu-oracle/inventory.tsv", "fixtures/fpu-oracle/vectors.txt",
                      "fixtures/fpu-oracle/known-answers.txt", "fixtures/fpu-oracle/sweep-verdicts-50.txt",
                      "fixtures/fpu-oracle/sweep-verdicts.txt"),
             hooks=(cpu_hook("tools/fpu_sweep_gen.py", ("--check-phase50",), "FPU_SWEEP_GEN_PHASE50_PASS",
                             "FPU_SWEEP_GEN_PHASE50_PASS words=231 accept=32"),
                    {"script": "tests/fpu_phase50_controls.py", "when": "check", "isolated": True,
                     "args": ("{B}",), "timeout": 70,
                     "pattern": re.compile(r"FPU_PHASE50_CONTROLS_PASS cases=[1-9][0-9]*"),
                     "sample": "FPU_PHASE50_CONTROLS_PASS cases=8"})),
    si_stage("51p", "docs/homebrew-fpu-profile.md", requires="50p",
             ctest=("fpu_api", "fpu_workload_controls"),
             inventories={"fpu_api": FPU_API_CASES},
             exit42=cpu_exact_controls("fpu_api", tuple(
                 ("--wrong-result=" + field, "EXPECTED_FPU_API_WRONG_RESULT") for field in FPU_API_FIELDS)),
             sources=("docs/homebrew-fpu-profile.md", "src/fpu.h", "src/fpu_exec.h", "src/cpu.h",
                      "src/machine.c", "tests/fpu_api.c", "tests/cpu_sweep_api.c", "tests/cpu_fuzz_api.c",
                      "tests/fpu_phase50_controls.py", "tests/fpu_workload_controls.py",
                      "tools/fpu_producer_spike.py", "tools/fpu_oracle_check.py", "tools/fpu_sweep_gen.py",
                      "tools/gcrun.c", "tools/run_workloads.py", "CMakeLists.txt",
                      "fixtures/fpu-oracle/producer-spike.json", "fixtures/fpu-oracle/workload-results.json",
                      "fixtures/fpu-oracle/upstream.json", "fixtures/fpu-oracle/recipe-fpu.json",
                      "fixtures/fpu-oracle/inventory.tsv", "fixtures/fpu-oracle/vectors.txt",
                      "fixtures/fpu-oracle/known-answers.txt", "fixtures/fpu-oracle/sweep-verdicts.txt",
                      "fixtures/fpu-oracle/sweep-verdicts-50.txt") + FPU_WORKLOAD_SOURCES + (
                      "fixtures/si-stages.txt", "fixtures/original-sum.json"),
             docs={"docs/homebrew-fpu-profile.md": FPU_PROFILE_HEADINGS},
             phrases={"docs/homebrew-fpu-profile.md": FPU_PROFILE_PHRASES},
             hooks=(cpu_hook("tests/fpu_workload_controls.py", (), "FPU_WORKLOAD_CONTROLS_PASS",
                             "FPU_WORKLOAD_CONTROLS_PASS cases=12"),)),
    si_stage("52g", "fixtures/fpu-oracle/render/expectation.json", requires="51p",
             ctest=("fpu_render_api", "fpu_render_controls"),
             inventories={"fpu_render_api": FPU_RENDER_CASES},
             exit42=cpu_exact_controls("fpu_render_api", (("--wrong-result", "EXPECTED_FPU_RENDER_WRONG_RESULT"),)),
             artifacts=("fpu_render_api",),
             sources=FPU_RENDER_FILES + ("tools/fpu_render_reference.py", "tests/fpu_render_api.c",
                      "tests/fpu_render_controls.py", "CMakeLists.txt", FPU_PROFILE_DOC,
                      "docs/qualification.md", "README.md", "include/gamecubicle/gamecubicle.h",
                      "fixtures/si-stages.txt", "fixtures/original-sum.json"),
             docs={FPU_PROFILE_DOC: ("Gekko FP hardware quirks and limits", "The third-party render"),
                   "docs/qualification.md": ("Floating-point qualification",)},
             phrases={FPU_PROFILE_DOC: FPU_LIMITS_PHRASES,
                      "docs/qualification.md": QUAL_02_PHRASES + ("release 0.2.0", "spec-derived",
                          "hardware-unverified", "the capped audio timing sitting remains closed"),
                      "README.md": ("homebrew-fpu-1", "third-party float"),
                      "include/gamecubicle/gamecubicle.h": (
                          "every binary64 arithmetic, load/store, move and conversion form listed above is admitted",)},
             hooks=(cpu_hook("tools/fpu_render_reference.py", ("--check",), "FPU_RENDER_REF_PASS",
                             "FPU_RENDER_REF_PASS buffer=192 frame=768 runs=37"),
                    cpu_hook("tools/fpu_render_reference.py", ("--self-test",), "FPU_RENDER_REF_SELFTEST_PASS",
                             "FPU_RENDER_REF_SELFTEST_PASS cases=4"),
                    cpu_hook("tests/fpu_render_controls.py", (), "FPU_RENDER_CONTROLS_PASS",
                             "FPU_RENDER_CONTROLS_PASS cases=8"))),
    si_stage("53p", "fixtures/paired-oracle/freeze.json", requires="52g",
             sources=(
                 "fixtures/paired-oracle/freeze.json",
                 "fixtures/paired-oracle/baseline.md",
                 "fixtures/paired-oracle/bounds.json",
                 "fixtures/paired-oracle/encodings.json",
                 "fixtures/paired-oracle/guest-scan.json",
                 "fixtures/paired-oracle/ledger.md",
                 "fixtures/paired-oracle/native.tsv",
                 "fixtures/paired-oracle/transitions.tsv",
                 "fixtures/paired-oracle/vectors.json",
                 "fixtures/paired-guest/encodings.json",
                 "fixtures/paired-guest/fixture.dol",
                 "fixtures/paired-guest/oracle.json",
                 "fixtures/paired-guest/provenance.md",
                 "fixtures/paired-guest/tape.json",
                 "tools/paired_check.py",
                 "tools/paired_reference.py",
                 "tools/fpu_reference.py",
                 "tools/paired_guest.py",
                 "tests/paired_reference_controls.py",
                 "tests/paired_guest_controls.py",
             ),
             hooks=(cpu_hook("tools/paired_check.py", (), "PAIRED_CHECK_PASS", "PAIRED_CHECK_PASS"),
                    cpu_hook("tests/paired_reference_controls.py", (), "PAIRED_REF_CONTROLS_PASS",
                             "PAIRED_REF_CONTROLS_PASS vectors=8309 controls=9"),
                    cpu_hook("tests/paired_guest_controls.py", (), "PAIRED_GUEST_CONTROLS_PASS",
                             "PAIRED_GUEST_CONTROLS_PASS cases=2"),)),
    si_stage("54p", "tests/paired_state.c", requires="53p",
             sources=(
                 "tests/paired_state.c",
                 "src/paired.h",
                 "src/machine.c",
                 "src/cpu.h",
                 "src/fpu_exec.h",
                 "src/test_fpu.h",
                 "include/gamecubicle/gamecubicle.h",
                 "CMakeLists.txt",
                 "fixtures/paired-oracle/transitions.tsv",
             ),
             ctest=("paired_state",), inventories={"paired_state": {"transitions", "controls", "lifecycle", "toggle", "legacy"}}),
    si_stage("55p", "tests/paired_vectors.c", requires="54p",
             sources=(
                 "tests/paired_vectors.c",
                 "src/paired.h",
                 "src/machine.c",
                 "src/cpu.h",
                 "CMakeLists.txt",
                 "fixtures/paired-oracle/native.tsv",
             ),
             ctest=("paired_vectors",), inventories={"paired_vectors": {"transfer_vectors", "memory_faults"}}),
    si_stage("56p", "src/paired_add.h", requires="55p",
             sources=(
                 "src/paired_add.h",
                 "tests/paired_vectors.c",
                 "src/fpu.h",
                 "src/fpu_exec.h",
                 "src/machine.c",
                 "src/cpu.h",
                 "CMakeLists.txt",
             ),
             ctest=("paired_add",), inventories={"paired_add": {"add_vectors", "add_refusals"}}),
    si_stage("57s", "tests/paired_sweep.c", requires="56p",
             sources=(
                 "tests/paired_sweep.c",
                 "CMakeLists.txt",
                 "src/paired.h",
                 "src/paired_add.h",
             ),
             ctest=("paired_sweep", "paired_fuzz"),
             inventories={"paired_sweep": {"paired_primary_sweep", "paired_spr_neighbors"},
                          "paired_fuzz": {"paired_fuzz_cases", "paired_fuzz_partitions"}},
             exit42=tuple({"exe": "paired_sweep", "flag": flag, "mode": "exact",
                           "text": "EXPECTED_PAIRED_SWEEP_CONTROL"}
                          for flag in ("--wrong-verdict", "--wrong-mask", "--wrong-leak"))),
    si_stage("57p", "consumer/paired_replay.c", requires="57s",
             sources=(
                 "consumer/paired_replay.c",
                 "CMakeLists.txt",
                 "consumer/CMakeLists.txt",
                 "tools/paired_replay.py",
                 "fixtures/paired-guest/replay.tsv",
                 "fixtures/paired-guest/fixture.dol",
                 "tools/package_check.py",
             ),
             package=("initial_paired_replay", "relocated_paired_replay"),
             hooks=(cpu_hook("tools/paired_replay.py", (), "PAIRED_REPLAY_INPUT_PASS", "PAIRED_REPLAY_INPUT_PASS"),),
             ctest=("paired_replay",), inventories={"paired_replay": {"paired_public_replay", "wrong_input_rejected", "lane_order_rejected", "changed_frame_rejected"}}),
    si_stage("60r", "tests/relay.c", requires="57p",
             sources=("tests/relay.c", "tools/relay_guest.py", "tools/relay_check.py",
                      "tools/relay_reference.py", "fixtures/vector-relay/rules.md",
                      "fixtures/vector-relay/frames.tsv", "fixtures/vector-relay/game.dol",
                      "fixtures/vector-relay/game.json", "fixtures/vector-relay/probe.dol",
                      "fixtures/vector-relay/probe.json"),
             ctest=("relay_timing", "relay_game"),
             inventories={"relay_timing": {"relay_timing", "relay_reset"}, "relay_game": {"relay_game", "suppressed_update"}}),
    si_stage("65s", "tests/save_state.c", requires="60r",
             sources=("tests/save_state.c", "src/state.h", "src/state_digest.h",
                      "docs/save-state.md", "fixtures/save-state/replay.tsv",
                      "fixtures/save-state/README.md"),
             ctest=("save_state",),
             inventories={"save_state": {"state_replay", "state_refusal", "state_partial",
                                         "state_interrupt", "state_reset"}}),
    si_stage("75p", "tools/platform_reference.py", requires="65s",
             ctest=("platform_api", "stage_timings_controls"),
             inventories={"platform_api": PLATFORM_CASES},
             exit42=cpu_exact_controls("platform_api", (("--wrong-frame", "EXPECTED_PLATFORM_WRONG_FRAME"),
                                                        ("--wrong-tape", "EXPECTED_PLATFORM_WRONG_TAPE"),
                                                        ("--wrong-cadence", "EXPECTED_PLATFORM_WRONG_CADENCE"))),
             artifacts=("platform_api",),
             hooks=(cpu_hook("tools/platform_reference.py", ("--check",), "PLATFORM_REFERENCE_PASS",
                             "PLATFORM_REFERENCE_PASS fields=34 frames=14"),
                    cpu_hook("tools/platform_reference.py", ("--self-test",), "PLATFORM_REFERENCE_SELF_TEST_PASS",
                             "PLATFORM_REFERENCE_SELF_TEST_PASS mutants=8")),
             sources=("tools/platform_reference.py", "tests/platform_api.c", "devkit/platform.c",
                      "devkit/include/gc_platform.h", "devkit/include/stdint.h", "devkit/examples/frames.c")
                     + PLATFORM_FILES + ("fixtures/devkit/admission.json", "tools/stage_timings.py",
                      "tests/stage_timings_controls.py")),
    si_stage("76p", "tools/anarch_reference.py", requires="75p",
             ctest=("anarch_api",),
             inventories={"anarch_api": ANARCH_CASES},
             # Each control emulates up to about a hundred game frames: 9.4 s under ASan/UBSan on a busy host.
             exit42=cpu_exact_controls("anarch_api", (("--wrong-frame", "EXPECTED_ANARCH_WRONG_FRAME"),
                                                      ("--wrong-tape", "EXPECTED_ANARCH_WRONG_TAPE"),
                                                      ("--wrong-cadence", "EXPECTED_ANARCH_WRONG_CADENCE")), timeout=40),
             artifacts=("anarch_api",),
             hooks=(fixed_hook("tools/anarch_reference.py", ("--check",),
                               "ANARCH_REFERENCE_PASS files=9 frames=4350 segments=12"),
                    fixed_hook("tools/anarch_reference.py", ("--check-table",),
                               "ANARCH_TABLE_PASS frames=4350 variants=15"),
                    fixed_hook("tools/anarch_reference.py", ("--self-test",), "ANARCH_SELF_TEST_PASS mutants=16")),
             sources=("tools/anarch_reference.py", "tests/anarch_api.c", "tests/anarch_host.c", "games/anarch/anarch.c")
                     + tuple("third_party/anarch/" + name for name in (
                         "LICENSE", "PROVENANCE.md", "constants.h", "game.h", "images.h", "levels.h", "palette.h",
                         "raycastlib.h", "settings.h", "texts.h"))
                     + ANARCH_FILES + ("fixtures/anarch/record.json", "tools/devkit_build.py", "devkit/platform.c",
                      "devkit/include/gc_platform.h", "fixtures/anarch/xrgb.tsv", "tools/anarch_xrgb.py",
                      "tests/anarch_xrgb_host.c")),
)
SI_HOOK_WHEN = ("prepare", "generate", "check", "self_test", "campaign")
AI_PRIMARY_BINARY = {case: binary for row in SI_STAGES for binary, floor in row["inventories"].items()
                     if binary in AI_BINARIES for case in floor}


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
        if not (root / stage["marker"]).is_file():
            continue
        if stage["requires"] is not None and stage["requires"] not in landed:
            raise ValueError("SI stage order: %s requires %s" % (stage["id"], stage["requires"]))
        if any(not (root / name).is_file() for name in stage["sources"]):
            raise ValueError("SI stage incomplete: " + stage["id"])
        landed.append(stage["id"])
    return landed


def validate_si_closed_prefix(landed):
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
        raise ValueError("SI stage set differs from the pin")
    if tuple(pinned) != (HISTORICAL_PIN + EXTENDED_STAGE_ORDER)[:len(pinned)]:
        raise ValueError("historical or audio stage pin missing or reordered")


def marker_ids(root, stages=SI_STAGES):
    return [stage["id"] for stage in stages if (Path(root) / stage["marker"]).is_file()]


def si_landed_checked(root=ROOT):
    # Report a lost historical marker before its dependent row or another path can mask the loss.
    validate_si_closed_prefix(marker_ids(root))
    landed = si_stages_landed(root)
    validate_si_stage_pin(landed, root)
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
    _SI_AT_IMPORT = si_requirements(ROOT, marker_ids(ROOT))  # standalone package imports have partial scratch trees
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


def cpu_report_json(output, name):
    # A cpu test prints its pass line and then exactly one JSON report line; anything else is refused.
    lines = output.splitlines() if isinstance(output, str) else []
    reports = [line for line in lines if line.startswith("{")]
    others = [line for line in lines if not line.startswith("{")]
    if (len(reports) != 1 or len(others) != 1 or not others[0].startswith(CPU_REPORT_PASS[name])
            or lines[-1] != reports[0]):
        raise ValueError("cpu test output is not one pass line and one report line: " + name)
    return reports[0]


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
    return same_value(actual, expected)


def si_hook_payload_ok(match, payload, exact=False):
    # The first capture group is a strict JSON object (duplicate keys refused) that carries every payload key.
    if not match.groups():
        return False
    try:
        value = strict_json(match.group(1))
    except ValueError:
        return False
    return (isinstance(value, dict) and bool(value)
            and (not exact or value.keys() == payload.keys())
            and all(key in value and si_payload_equal(value[key], expected) for key, expected in payload.items()))


def validate_si_hook(result, hook):
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    pattern = hook.get("pattern")
    match = pattern.fullmatch(lines[-1]) if pattern is not None and lines else None
    ok = (match is not None and result.returncode == 0 and not (result.stderr or "").strip())
    if ok and (hook.get("single_line") or hook.get("exact_line")):
        ok = len(lines) == 1
    if ok and hook.get("payload") is not None:
        ok = si_hook_payload_ok(match, hook["payload"], exact=hook.get("single_line", False))
    if ok and hook.get("audio_probe"):
        ok = valid_audio_probe(strict_json(match[1]))
    if not ok:
        raise ValueError("SI tool hook did not pass: %s %s" % (hook["script"], hook["when"]))


def valid_audio_probe(report):
    if not isinstance(report, dict) or type(report.get("cut_verdict")) is not str or report["cut_verdict"] not in AI_ROUTES:
        return False
    expected = audio_probe_sample(report["cut_verdict"])
    bindings = report.get("bindings_sha256")
    return (isinstance(bindings, dict) and bindings.keys() == expected["bindings_sha256"].keys()
            and all(type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v) for v in bindings.values())
            and same_value(report, dict(expected, bindings_sha256=bindings)))


def audio_binding_digest(root, path):
    if path == AI_RECORDED_SOURCES:
        path = AI_SOURCES
    data = (root / path).read_bytes()
    if path == AI_REFERENCE_SCRIPT:
        # Later stages extend the CLI after the frozen semantic model. The complete
        # current file still contributes to producer evidence on each build.
        delimiter = b"\n# End of frozen audio model v1.\n"
        if data.count(delimiter) != 1:
            raise ValueError("audio model delimiter missing or ambiguous")
        data = data.split(delimiter)[0] + delimiter
    return digest(data)


def validate_local_freeze(root):
    manifest = strict_json((root / AI_FREEZE).read_text())
    if (type(manifest) is not dict or set(manifest) != {"ai_model_version", "phase_start", "inputs_sha256"}
            or not same_value(manifest["ai_model_version"], 1) or type(manifest["phase_start"]) is not str
            or not re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", manifest["phase_start"])
            or type(manifest["inputs_sha256"]) is not dict
            or set(manifest["inputs_sha256"]) != {AI_REFERENCE_SCRIPT, AI_VECTORS, AI_RECORDED_SOURCES}):
        raise ValueError("audio freeze manifest malformed")
    if digest((root / AI_FREEZE).read_bytes()) != AI_FREEZE_SHA256:
        raise ValueError("audio freeze manifest differs from the reviewed admission")
    for path, pin in manifest["inputs_sha256"].items():
        if pin != audio_binding_digest(root, path):
            raise ValueError("audio freeze input differs: " + (AI_SOURCES if path == AI_RECORDED_SOURCES else path))


def verify_probe_bindings(root, report):
    if not valid_audio_probe(report):
        raise ValueError("audio probe receipt malformed")
    validate_local_freeze(root)
    for path, expected in report["bindings_sha256"].items():
        if audio_binding_digest(root, path) != expected:
            raise ValueError("audio probe file binding mismatch: " + path)
    decision = strict_json((root / AI_PROBE_MARKER).read_text())
    product = AI_FALLBACK if report["cut_verdict"] == "over-cut" else "fixtures/ai-probe/probe.elf"
    if (type(decision) is not dict or decision.get("cut_verdict") != report["cut_verdict"] or decision.get("selected_route") != report["selected_route"]
            or decision.get("selected_sha256") != report["bindings_sha256"][product]
            or (root / AI_FALLBACK).exists() != (product == AI_FALLBACK)):
        raise ValueError("audio probe disagrees with selected decision or product")


def history_checkout(root, env):
    def git(*args):
        return run_process(["git", "-C", root, *args], env=env, separate_stderr=True)
    identity = git("rev-parse", "--show-toplevel")
    gitdir = root / ".git"
    if not gitdir.exists() and not gitdir.is_symlink():
        if identity.returncode == 128 and "not a git repository" in identity.stderr:
            return "export"
        if identity.returncode == 0 and Path(identity.stdout.strip()).resolve() != root:
            return "nested_export"
    if identity.returncode or Path(identity.stdout.strip()).resolve() != root:
        raise ValueError("cannot establish oracle checkout identity")
    shallow = git("rev-parse", "--is-shallow-repository")
    if shallow.returncode or shallow.stdout.strip() not in ("true", "false"):
        raise ValueError("cannot establish oracle history depth")
    return "shallow" if shallow.stdout.strip() == "true" else "full"


def valid_audio_history_shape(report, mode, device):
    if mode != "full":
        return same_value(report, {"status": "history_unavailable", "reason": mode})
    if type(report) is not dict or set(report) != {"status", "phase_start", "freeze", "blobs", "first_production"}:
        return False
    def oid(value):
        return type(value) is str and re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", value)
    first = report["first_production"]
    if first is None:
        if device or report["status"] != "oracle_frozen_awaiting_device":
            return False
    elif not oid(first) or first == report["freeze"] or report["status"] != "oracle_before_device_verified":
        return False
    return (oid(report["phase_start"]) and oid(report["freeze"]) and report["phase_start"] != report["freeze"]
            and type(report["blobs"]) is dict and set(report["blobs"]) == set(AI_ORACLE_INPUTS)
            and all(oid(value) for value in report["blobs"].values()))


def compare_history_ids(audio, anchor, freeze, blobs, first):
    if audio["phase_start"] != anchor or audio["freeze"] != freeze:
        raise ValueError("audio history commits differ from the anchored freeze")
    if not same_value(audio["blobs"], blobs):
        raise ValueError("audio history blob identities differ from the freeze tree")
    if audio["first_production"] != first:
        raise ValueError("audio history first production differs from the checkout")


def checked_history_claims(root, env, audio, irq):
    def git(*args):
        result = run_process(["git", "-C", root, *args], env=env, separate_stderr=True)
        if result.returncode:
            raise ValueError("oracle history object or ancestry unavailable: " + args[0])
        return result.stdout.strip()
    def ancestor(older, newer):
        if older == newer:
            raise ValueError("oracle history requires strict ancestry")
        git("merge-base", "--is-ancestor", older, newer)
    manifest = strict_json((root / AI_FREEZE).read_text())
    anchors = git("log", "--full-history", "--diff-filter=A", "--format=%H", "HEAD", "--", AI_PHASE_ENTRY).splitlines()
    if len(anchors) != 1 or git("show", anchors[0]+":"+AI_PHASE_ENTRY) != manifest["phase_start"]:
        raise ValueError("audio history requires one committed phase entry bound to the historical freeze")
    anchor = anchors[0]
    freeze_ids = git("log", "--full-history", "--diff-filter=A", "--format=%H", "HEAD", "--", AI_FREEZE).splitlines()
    if len(freeze_ids) != 1:
        raise ValueError("audio history requires one committed freeze introduction")
    freeze = freeze_ids[0]
    ancestor(anchor, freeze)
    blobs = {}
    for line in git("ls-tree", "-r", freeze, "--", *AI_ORACLE_INPUTS).splitlines():
        mode, kind, oid, path = line.split()
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError("audio history requires ordinary blobs")
        blobs[path] = oid
    candidates = git("rev-list", "--full-history", "--reverse", "--topo-order", anchor+"..HEAD",
                     "--", "src", "include").splitlines()
    compare_history_ids(audio, anchor, freeze, blobs, next(iter(candidates), None))
    for commit in candidates:
        ancestor(freeze, commit)
    # The v0.7 implementation has landed. These independently observed Git objects
    # retain their identities when later commits add more implementation paths.
    irq_oracle = "190d3d3b6805a3059a42dca1d9eea74fb13dd182"
    irq_device = "0a7e87bb11986c9c1d6da0858fa305a003331412"
    if (irq["oracle"], irq["first_impl"]) != (irq_oracle[:12], irq_device[:12]):
        raise ValueError("IRQ history identities differ from the closed v0.7 proof")
    ancestor(irq_oracle, irq_device)
    git("merge-base", "--is-ancestor", irq_device, "HEAD")


def oracle_history(root, device):
    # The legacy IRQ checker assumes full Git history. Never let it inspect an enclosing
    # repository from an export or misinterpret a shallow boundary as the original oracle.
    root = root.resolve()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0", LC_ALL="C")
    validate_local_freeze(root)
    mode = history_checkout(root, env)
    def history(script):
        result = run_process([sys.executable, "-I", root / script, "--check-history"], env=env, separate_stderr=True)
        if result.returncode or result.stderr or len(result.stdout.splitlines()) != 1:
            raise ValueError("oracle history failed: " + script + " " + (result.stdout or result.stderr).strip()[:200])
        return result.stdout.splitlines()[0]
    audio = strict_json(history(AI_REFERENCE_SCRIPT))
    if not valid_audio_history_shape(audio, mode, device):
        raise ValueError("audio history evidence contradicts checkout or stage")
    if mode == "full":
        line = history(IRQ_REFERENCE_SCRIPT)
        match = re.fullmatch(r"IRQ_REF_HISTORY_PASS oracle=([0-9a-f]{12}) first_impl=([0-9a-f]{12})", line)
        if not match or match[1] == match[2]:
            raise ValueError("IRQ history evidence malformed")
        irq = dict(status="oracle_before_device_verified", oracle=match[1], first_impl=match[2])
        checked_history_claims(root, env, audio, irq)
    else:
        irq = dict(status="history_unavailable", reason=mode)
    return {"audio": audio, "irq": irq}


def run_si_hooks(when, merged, build, receipt=None):
    for hook in merged["hooks"]:
        if hook["when"] == when:
            result = run_si_hook(hook, build)
            validate_si_hook(result, hook)
            if hook.get("audio_probe"):
                verify_probe_bindings(ROOT, strict_json(hook["pattern"].fullmatch(result.stdout.strip())[1]))
            if receipt is not None and hook.get("single_line"):
                value = hook["pattern"].fullmatch(result.stdout.strip())[1]
                receipt[" ".join((hook["script"], *hook["args"]))] = strict_json(value) if value.startswith("{") else int(value)


def validate_audio_campaign_runs(runs, inventories):
    if type(runs) is not list or len(runs) != len(AI_BINARIES) + len(AI_PRIMARY):
        raise ValueError("audio mutant execution inventory wrong")
    control = runs[:len(AI_BINARIES)]
    if not same_value(control, [dict(name="unmutated_control", binary=b, returncode=0, failures=[]) for b in AI_BINARIES]):
        raise ValueError("audio mutant green control missing or out of order")
    seen = set()
    for row in runs[len(control):]:
        if type(row) is not dict or set(row) != {"name", "binary", "returncode", "failures"}:
            raise ValueError("audio mutant run malformed")
        name, binary, failures = row["name"], row["binary"], row["failures"]
        if (type(name) is not str or name not in AI_PRIMARY or name in seen or type(binary) is not str or binary not in AI_BINARIES
                or type(row["returncode"]) is not int or row["returncode"] != 1 or type(failures) is not list
                or not failures or failures[0] != AI_PRIMARY[name] or binary != AI_PRIMARY_BINARY[AI_PRIMARY[name]]
                or not all(type(case) is str and case in inventories[binary] for case in failures)
                or len(set(failures)) != len(failures)):
            raise ValueError("audio mutant first failure or executable wrong")
        seen.add(name)


def campaign_failure_detail(result):
    detail = (result.stderr or "").strip() or (result.stdout or "").strip() or "no output"
    return " | ".join(line.strip() for line in detail.splitlines() if line.strip())[:600]


def validate_si_mutants(result, required, case_names, campaign=None, inventories=None, elapsed=None, stage=None):
    # Exactly one stdout line carrying the campaign; the unmutated control passed and every mutant was detected by a
    # named case of a landed inventory. A timeout, build error or survivor is never a detection.
    label = campaign or "si_mutants"
    where = " ".join(part for part in (label + " campaign", "stage " + stage if stage else "",
                                       "after %.1f s" % elapsed if elapsed is not None else "") if part)
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    pattern = AI_MUTANTS_LINE if campaign == "ai_mutants" else SI_MUTANTS_LINE
    match = pattern.fullmatch(lines[0]) if len(lines) == 1 else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None:
        raise ValueError("%s failed (exit %r): %s" % (where, result.returncode, campaign_failure_detail(result)))
    report = strict_json(match[1])
    outcomes = report.get("outcomes") if isinstance(report, dict) else None
    keys = {"outcomes", "runs"} if campaign == "ai_mutants" else {"outcomes"}
    if not isinstance(report, dict) or set(report) != keys:
        raise ValueError("SI mutant campaign inventory or unmutated control wrong")
    primary = CAMPAIGN_PRIMARY.get(campaign, {})
    if campaign == "si_mutants":
        case_names = case_names | FORMS_REQUIRED  # validated separately from the staged CTest binaries
    if campaign == "ai_mutants":
        validate_audio_campaign_runs(report["runs"], inventories)
    if (type(outcomes) is not dict or outcomes.get("unmutated_control") != "passed"
            or (not set(required) <= set(outcomes) if isinstance(required, Floor) else set(outcomes) != set(required))):
        raise ValueError("SI mutant campaign inventory or unmutated control wrong")
    for name, outcome in outcomes.items():
        if name == "unmutated_control":
            continue
        if not (type(outcome) is str and outcome.startswith("detected:") and outcome[len("detected:"):] in case_names):
            kind = outcome if type(outcome) is str and outcome else "malformed"
            raise ValueError("%s: mutant %s outcome=%s (not a detection)" % (where, name, kind))
        if name in primary and outcome != "detected:" + primary[name]:
            raise ValueError("%s: mutant %s attributed to the wrong primary case" % (where, name))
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


def audio_pcm():
    # Four thousand ninety-six asymmetric model-1 frames, serialized left/right, big endian.
    return b"".join(bytes((n & 255, n >> 8, 0x40 + 0x80 * ((n // 64) & 1), n & 255))
                    for n in range(4096))


@lru_cache(maxsize=1)
def audio_output_expected(root=ROOT):
    # Phase 25's independent guest schedule supplies the absolute start tick. The format,
    # rate, frame count and bytes are determined here and checked against the frozen tape.
    pcm = audio_pcm()
    vectors = strict_json((root / AI_VECTORS).read_text())
    frozen = next(row["expected"] for row in vectors["cases"] if row["id"] == "tape.digest_be")
    if digest(pcm) != frozen:
        raise ValueError("installed audio tape differs from the frozen oracle")
    result = run_si_reference(["--guest-output"], root / AI_REFERENCE_SCRIPT)
    match = re.fullmatch(r"AI_GUEST_OUTPUT first_frame_tick=([1-9][0-9]*)\n?", result.stdout)
    if result.returncode or result.stderr or not match or int(match[1]) > (1 << 64) - 1 - 4095 * 10116:
        raise ValueError("independent audio guest sample position unavailable")
    return dict(path="installed-audio.s16be", frames=4096, bytes=len(pcm), sha256=frozen,
                rate_numerator=486000000, rate_denominator=10116, first_frame_tick=int(match[1]),
                channels=["left", "right"])


def validate_audio_pcm(build, expected):
    path = build / expected["path"]
    if path.is_symlink() or not path.is_file():
        raise ValueError("installed audio PCM missing")
    with path.open("rb") as stream:
        pcm = stream.read(expected["bytes"] + 1)
    if len(pcm) != expected["bytes"]:
        raise ValueError("installed audio PCM length mismatch")
    if pcm != audio_pcm():
        raise ValueError("installed audio PCM bytes differ from the independent tape")
    return pcm


def expected_game_gx_output():
    import game_gx_package_proof
    return game_gx_package_proof.expected_receipt(*game_gx_package_proof.source_inputs())


RECEIPT_DERIVATIONS = {"pad_output": (si_pad_output_expected, "pad"), "irq_output": (irq_output_expected, "irq"),
                       "audio_output": (audio_output_expected, "audio"),
                       "game_output": (game_package_proof.game_output_receipt_expected, "game_output"),
                       "game_gx_output": (expected_game_gx_output, "GX package")}


def validate_receipt_derivations(package, keys, derivations=None):
    # Every landed receipt key is compared with the independent derivation registered for it.
    registry = RECEIPT_DERIVATIONS if derivations is None else derivations
    for key, (derive, label) in registry.items():
        if key in keys and not same_value(package.get(key), derive()):
            raise ValueError(label + " output receipt malformed or not equal to the independent derivation")


def validate_si_campaign_results(merged, results):
    expected = [campaign["key"] for campaign in merged["campaigns"]]
    if list(results) != expected:
        raise ValueError("SI mutant campaign missing or out of order: " + ", ".join(expected))


def run_si_campaigns(build, merged, case_names, runner=None, observed=None):
    # One serial, isolated run per landed campaign stage, each validated against its own required set and written
    # under its own receipt key (18m: si_mutants, 21m: irq_mutants). A timeout is never a detection.
    runner = run_si_hook if runner is None else runner
    results = {}
    for campaign in merged["campaigns"]:
        began = time.perf_counter()
        result = runner(campaign["hook"], build)
        elapsed = time.perf_counter() - began
        results[campaign["key"]] = validate_si_mutants(result, campaign["required"], case_names,
                                                       campaign["key"],
                                                       merged["inventories"] if observed is None else observed,
                                                       elapsed=elapsed, stage=campaign["id"])
    validate_si_campaign_results(merged, results)
    return results


# These scripts build their own plain Release scratch tree with a scrubbed environment, so a second lane repeats it.
NATIVE_ONLY_CAMPAIGNS = ("si_mutants", "irq_mutants")


def lane_campaigns(merged, sanitizers):
    # The campaigns this lane runs, and an explicit receipt entry for each one it leaves to the native lane.
    skipped = {campaign["key"]: {"status": "not_applicable", "reason": "plain-release-build-runs-in-native-lane"}
               for campaign in merged["campaigns"] if sanitizers and campaign["key"] in NATIVE_ONLY_CAMPAIGNS}
    return dict(merged, campaigns=[c for c in merged["campaigns"] if c["key"] not in skipped]), skipped


def validate_lane_campaign_results(results, sanitizers):
    # Whatever list the run was given, the sanitizer lane must not have produced a native-only result.
    ran = [key for key in NATIVE_ONLY_CAMPAIGNS if key in results]
    if sanitizers and ran:
        raise ValueError("sanitizer lane ran a native-only campaign: " + ", ".join(ran))


def campaigns_skipped(merged, sanitizers):
    # --campaigns skip: every campaign is named as left out. The sanitizer lane keeps its own reason for SI and IRQ.
    elsewhere = {"status": "not_applicable", "reason": "runs-in-mutants-job"}
    own = lane_campaigns(merged, sanitizers)[1]
    return {campaign["key"]: own.get(campaign["key"], elsewhere) for campaign in merged["campaigns"]}


def owed_campaigns(build, merged, sanitizers, runner=None, execute=None):
    # --campaigns only: this lane's campaigns, validated against the stage table. There is no CTest report here and none
    # is needed: each AI control refuses any difference between its binary's cases and the table.
    lane, skipped = lane_campaigns(merged, sanitizers)
    execute = run_si_campaigns if execute is None else execute
    results = execute(build, lane, si_case_names(merged), runner=runner)
    validate_lane_campaign_results(results, sanitizers)
    # The native lane owes the whole table, not only the list it was given.
    validate_si_campaign_results(lane if sanitizers else merged, results)
    return results, skipped


def anarch_lane_problems(cases, sanitizers):
    # cases is {case name: checks} of anarch_api's report, None before its stage has landed. The sanitizer lane replays a
    # prefix on purpose. The native lane owes the whole tape: a prefix run has neither full-run case and still passes the
    # stage inventory, so it is refused here. Each lane also owes its exact number of frames.
    if cases is None:
        return None
    missing = [] if sanitizers else [name for name in ANARCH_FULL_RUN_CASES if name not in cases]
    if missing:
        return "native lane ran only a prefix of anarch_api; missing: " + ", ".join(missing)
    frames, owed = cases.get("anarch_cadence"), ANARCH_LANE_FRAMES[sanitizers]
    return None if frames == owed else "anarch_api compared %s frames in this lane, not %d" % (frames, owed)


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
    v06 = list(SI_V06_TABLE)
    expect("registry stage sequence", tuple(ids) == SI_CLOSED_PREFIX + EXTENDED_STAGE_ORDER)
    expect("table is well formed", si_stage_table_problems() == [])
    expect("bounded child output and timeout controls",
           bounded_process.self_test() == ("exact_output_cap", "over_output_cap", "timeout_kills_process_group"))
    package_stage = next(stage for stage in SI_STAGES if stage["id"] == "28p")
    expect("28p package freshness sources are enrolled", game_output_package_stage_valid(package_stage))
    for source in sorted(GAME_OUTPUT_PACKAGE_REQUIRED_SOURCES):
        changed = dict(package_stage)
        changed["sources"] = tuple(path for path in package_stage["sources"] if path != source)
        expect("28p package freshness source omission refused: " + source,
               not game_output_package_stage_valid(changed))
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
    # Check pin parsing, historical order and membership separately.
    with tempfile.TemporaryDirectory(prefix="gamecubicle-si-pin-") as directory:
        root = Path(directory)
        (root / "fixtures").mkdir()
        pin = root / SI_STAGE_PIN
        expect_error("pin absent", lambda: si_pinned_stages(root), "SI stage pin missing")
        pin.write_text("16a\n16b\n16a\n")
        expect_error("pin duplicate id", lambda: si_pinned_stages(root), "SI stage pin duplicate id")
        pin.write_text("16a\nzz\n")
        expect_error("pin unknown id", lambda: si_pinned_stages(root), "SI stage pin unknown id")
        pin.write_text("17\n16a\n16b\n")
        expect_error("pin reorder", lambda: validate_si_stage_pin(["16a", "16b", "17"], root),
                     "historical or audio stage pin missing or reordered")
        pin.write_text("16a\n16b\n")
        expect_error("landed stage missing from the pin", lambda: validate_si_stage_pin(["16a", "16b", "17"], root),
                     "SI stage set differs from the pin")
        pin.write_text("16a\n16b\n17\n")
        expect_error("pinned stage not landed", lambda: validate_si_stage_pin(["16a", "16b"], root),
                     "SI stage set differs from the pin")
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
                     else "si_mutants campaign: mutant %s outcome=%s (not a detection)" % (
                         {"timeout": "latch_point", "build error": "latch_point",
                          "survivor": "ge_vs_gt", "unknown case": "ge_vs_gt"}[label],
                         {"timeout": "timeout", "build error": "build_error",
                          "survivor": "survived", "unknown case": "detected:zz"}[label]))
    second = line(outcomes) + "extra\n"
    expect_error("campaign second line", lambda: validate_si_mutants(completed(0, "", second), SI_MUTANT_REQUIRED, cases),
                 "si_mutants campaign failed (exit 0): " +
                 " | ".join(part.strip() for part in second.splitlines() if part.strip()))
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
    checks += audio_admission_controls()
    return checks


def si_admission_controls():
    # Phase 19 batched admission machinery (GATE-02): pure Python, no build, no repository file beyond the tables.
    c = ControlCounter("SI stage")
    ids = [stage["id"] for stage in SI_STAGES]
    c.expect("closed registry is independent of the historical pin", SI_CLOSED_PREFIX != HISTORICAL_PIN
             and set(SI_CLOSED_PREFIX) == set(HISTORICAL_PIN) and len(SI_CLOSED_PREFIX) == 20)
    c.expect_error("closed registry reorder", lambda: validate_si_closed_prefix(HISTORICAL_PIN),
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


def si_campaign_line(campaign, inventories):
    key = campaign["key"]
    primary = CAMPAIGN_PRIMARY[key]
    outcomes = {name: "detected:" + case for name, case in primary.items()}
    outcomes["unmutated_control"] = "passed"
    report = {"outcomes": outcomes}
    if key == "ai_mutants":
        runs = [dict(name="unmutated_control", binary=b, returncode=0, failures=[]) for b in AI_BINARIES]
        for name, case in primary.items():
            binary = next(b for b in AI_BINARIES if case in inventories[b])
            runs.append(dict(name=name, binary=binary, returncode=1, failures=[case]))
        report["runs"] = runs
    return ("AI_MUTANTS_PASS " if key == "ai_mutants" else "SI_MUTANTS_PASS ") + json.dumps(report) + "\n"


def shared_inventory_ok(landed, declared):
    # A shared CTest name is harmless only when the earlier landed stage's inventory is a frozen snapshot
    # (a Floor) and the absent row only adds cases: it may never drop or rename a required case, so nothing
    # the landed stage gates disappears and no new case is activated before the absent row lands. A plain
    # (non-floor) inventory stays exact. A missing declared inventory is refused, never iterated.
    if declared is None:
        return False
    if isinstance(landed, Floor):
        return set(landed) <= set(declared)
    return declared == landed


def si_stage_row_controls():
    # Rehearse exact historical and future prefixes with artificial markers, without building any future target.
    c = ControlCounter("SI stage row")
    by_id = {stage["id"]: stage for stage in SI_STAGES}
    ids = [stage["id"] for stage in SI_STAGES]
    rows = SI_STAGES[len(SI_V06_TABLE):]
    # WR-02: 50p declares the frozen historical inventory, so the double case names are demonstrably absent
    # before 51p, while 51p declares the extended set. A shared name may only add cases, never drop or rename.
    c.expect("50p inventory is the frozen pre-51p snapshot", FPU_API_CASES_50 < FPU_API_CASES)
    c.expect("50p inventory excludes the 51p double cases", not (FPU_API_CASES_50 & FPU_API_DOUBLE_CASES))
    c.expect("51p inventory includes the double cases", FPU_API_DOUBLE_CASES <= FPU_API_CASES)
    c.expect("shared inventory accepts an added case", shared_inventory_ok(Floor({"a"}), Floor({"a", "b"})))
    c.expect("shared inventory refuses a dropped case",
             not shared_inventory_ok(Floor({"a", "b"}), Floor({"a"})))
    c.expect("shared inventory refuses a renamed case", not shared_inventory_ok(Floor({"a"}), Floor({"b"})))
    c.expect("shared inventory refuses a missing declared inventory",
             not shared_inventory_ok(Floor({"a"}), None))
    def land(root, stage_id):
        for name in by_id[stage_id]["sources"]:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
    with tempfile.TemporaryDirectory(prefix="gamecubicle-stage-prefix-") as directory:
        root = Path(directory)
        pin = root / SI_STAGE_PIN
        def write_pin(ids):
            pin.write_text("\n".join(ids) + "\n")
        for stage_id in SI_CLOSED_PREFIX:
            land(root, stage_id)
        for count in range(len(EXTENDED_STAGE_ORDER) + 1):
            order = EXTENDED_STAGE_ORDER[:count]
            if order:
                land(root, order[-1])
            extended = tuple(si_stages_landed(root)[len(SI_CLOSED_PREFIX):])
            c.expect("rehearsed prefix " + str(count), tuple(extended) == EXTENDED_STAGE_ORDER[:len(extended)])
            write_pin(HISTORICAL_PIN + extended)
            landed = si_landed_checked(root)
            c.expect("complete prefix " + str(count), tuple(landed) == SI_CLOSED_PREFIX + extended)
            merged = si_requirements(root, landed)
            absent = SI_STAGES[len(landed):]
            def inactive_absent(row):
                # A shared CTest name is harmless only when an earlier landed stage already requires the same
                # inventory under it, so nothing new is activated early; a shared name that drops or renames a
                # required case is still refused. Additive cases (51p extending 50p's fpu_api) are allowed
                # because the landed inventory is the frozen snapshot and the extra names stay inactive.
                return (all(h not in merged["hooks"] for h in row["hooks"])
                        and all(merged["inventories"].get(name) is not None
                                and shared_inventory_ok(merged["inventories"].get(name),
                                                        row["inventories"].get(name))
                                for name in set(row["ctest"]) & merged["ctest"]))
            c.expect("inactive hooks and cases absent " + str(count),
                     all(inactive_absent(row) for row in absent))
        write_pin(HISTORICAL_PIN + EXTENDED_STAGE_ORDER[:-2] + EXTENDED_STAGE_ORDER[-2:][::-1])
        c.expect_error("audio reorder", lambda: si_landed_checked(root), "historical or audio stage pin missing or reordered")
        write_pin(SI_CLOSED_PREFIX + EXTENDED_STAGE_ORDER)
        c.expect_error("historical landing reorder", lambda: si_landed_checked(root), "historical or audio stage pin missing or reordered")
        write_pin(HISTORICAL_PIN + EXTENDED_STAGE_ORDER + ("unexpected",))
        c.expect_error("insertion", lambda: si_landed_checked(root), "SI stage pin unknown id")
        write_pin(HISTORICAL_PIN + EXTENDED_STAGE_ORDER[:-1])
        c.expect_error("pin deletion", lambda: si_landed_checked(root), "SI stage set differs from the pin")
        write_pin(HISTORICAL_PIN + EXTENDED_STAGE_ORDER)
        late_marker = root / by_id["22p"]["marker"]
        late_marker.unlink()
        c.expect_error("wrong predecessor", lambda: si_landed_checked(root), "SI stage order: 23d requires 22p")
        late_marker.touch()
        marker = root / by_id["21d"]["marker"]
        marker.unlink()
        c.expect_error("standalone historical marker deletion", lambda: preflight(root), SI_CLOSED_PREFIX_MESSAGE)
        write_pin(HISTORICAL_PIN[:-1] + EXTENDED_STAGE_ORDER)
        c.expect_error("paired 21d marker and pin deletion at canonical preflight", lambda: preflight(root), SI_CLOSED_PREFIX_MESSAGE)
        marker.touch()
        write_pin(HISTORICAL_PIN + EXTENDED_STAGE_ORDER)
        c.expect("restored historical marker and pin", si_landed_checked(root) == ids)
    # (b) synthetic input derived from each row's own data.
    case = lambda name: {"name": name, "checks": 1, "status": "passed"}
    all_merged = si_requirements(ROOT, ids)
    case_names = si_case_names(all_merged)
    for row in rows:
        label = row["id"]
        for name, required in row["inventories"].items():
            is_floor = isinstance(required, Floor)
            c.expect("%s inventory %s has a nonempty supported requirement" % (label, name),
                     isinstance(required, (set, frozenset)) and bool(required))
            names = sorted(required)
            report = {"ndebug": True, "cases": [case(item) for item in names]}
            c.expect("%s inventory %s accepted" % (label, name), validate_report(report, required) is None
                     and report_controls(report, required) is None)
            if is_floor:
                c.expect("%s inventory %s accepts a superset" % (label, name), validate_report(
                    {"ndebug": True, "cases": report["cases"] + [case("zz_extra_case")]}, required) is None)
            else:
                c.expect_error("%s inventory %s rejects a superset" % (label, name), lambda: validate_report(
                    {"ndebug": True, "cases": report["cases"] + [case("zz_extra_case")]}, required),
                    "missing/duplicate/unexpected evidence case")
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
    campaigns = all_merged["campaigns"]
    c.expect("campaign order", [item["key"] for item in campaigns] == list(CAMPAIGN_PRIMARY))
    for item in campaigns:
        line = si_campaign_line(item, all_merged["inventories"])
        def validate(line):
            return validate_si_mutants(si_completed(0, "", line), item["required"], case_names,
                                       item["key"], all_merged["inventories"])
        validate(line)
        name, primary = next(iter(CAMPAIGN_PRIMARY[item["key"]].items()))
        other = next(case for case in sorted(case_names) if case != primary)
        c.expect_error("wrong primary " + item["key"], lambda: validate(line.replace("detected:" + primary,
                       "detected:" + other, 1)),
                       "%s campaign: mutant %s attributed to the wrong primary case" % (item["key"], name))
        if item["key"] == "ai_mutants":
            actual = {b: set(inventory) for b, inventory in all_merged["inventories"].items()}
            runs = strict_json(line.split(" ", 1)[1])["runs"]
            runs[-1]["failures"].append("additional_documented_case")
            c.expect_error("unknown secondary failure", lambda: validate_audio_campaign_runs(runs, actual),
                           "audio mutant first failure or executable wrong")
            actual[runs[-1]["binary"]].add("additional_documented_case")
            validate_audio_campaign_runs(runs, actual)
            for label, mutate, message in (
                ("control failed", lambda r: r["runs"][0].update(returncode=1), "audio mutant green control missing or out of order"),
                ("missing run", lambda r: r["runs"].pop(), "audio mutant execution inventory wrong"),
                ("build error", lambda r: r["runs"][-1].update(returncode=2), "audio mutant first failure or executable wrong"),
                ("crash", lambda r: r["runs"][-1].update(returncode=-11), "audio mutant first failure or executable wrong"),
                ("timeout", lambda r: r["runs"][-1].update(returncode=124), "audio mutant first failure or executable wrong"),
                ("survivor", lambda r: r["runs"][-1].update(returncode=0), "audio mutant first failure or executable wrong"),
                ("earlier failure", lambda r: r["runs"][-1]["failures"].insert(0, other), "audio mutant first failure or executable wrong"),
                ("unknown mutant", lambda r: r["runs"][-1].update(name="unknown"), "audio mutant first failure or executable wrong")):
                damaged = strict_json(line.split(" ", 1)[1])
                mutate(damaged)
                c.expect_error("audio " + label, lambda: validate("AI_MUTANTS_PASS " + json.dumps(damaged)), message)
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


def audio_admission_controls():
    c = ControlCounter("audio admission")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-audio-admission-") as directory:
        root = Path(directory)
        hook = next(h for s in SI_STAGES for h in s["hooks"] if h.get("audio_probe"))
        def probe_line(payload):
            return si_completed(0, "", "PROBE_AI_CHECK_PASS " + json.dumps(payload) + "\n")
        for verdict, route in AI_ROUTES.items():
            report = audio_probe_sample(verdict)
            for path in (*report["bindings_sha256"], *AI_ORACLE_INPUTS):
                if path == AI_RECORDED_SOURCES:
                    continue
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text("probe control " + path)
            for path in AI_ORACLE_INPUTS:
                (root / path).write_bytes((ROOT / path).read_bytes())
            selected = AI_FALLBACK if verdict == "over-cut" else "fixtures/ai-probe/probe.elf"
            decision = dict(cut_verdict=verdict, selected_route=route, selected_sha256=digest((root / selected).read_bytes()))
            (root / AI_PROBE_MARKER).write_text(json.dumps(decision))
            report["bindings_sha256"] = {p: audio_binding_digest(root, p) for p in report["bindings_sha256"]}
            validate_si_hook(probe_line(report), hook)
            verify_probe_bindings(root, report)
            model = root / AI_REFERENCE_SCRIPT
            original = model.read_bytes()
            model.write_bytes(original + b"\n# later CLI extension\n")
            verify_probe_bindings(root, report)
            model.write_bytes(b"# altered frozen model\n" + original)
            c.expect_error("changed frozen model", lambda: verify_probe_bindings(root, report),
                           "audio freeze input differs: " + AI_REFERENCE_SCRIPT)
            model.write_bytes(original)
            bad = copy.deepcopy(report)
            bad["bindings_sha256"].pop(selected)
            for damaged in (bad, dict(report, guest_producer_invocations=False), dict(report, guest_producer_invocations=1),
                            dict(report, selected_route=next(r for r in AI_ROUTES.values() if r != route)),
                            dict(report, status="unknown"), dict(report, extra=0)):
                c.expect_error("forged probe " + verdict, lambda: validate_si_hook(probe_line(damaged), hook),
                               "SI tool hook did not pass: tools/probe_ai.py self_test")
            (root / selected).write_text("changed")
            c.expect_error("wrong selected bytes", lambda: verify_probe_bindings(root, report),
                           "audio probe file binding mismatch: " + selected)
        # Unavailable Git never waives the portable source, vectors or freeze manifest.
        (root / AI_FREEZE).write_text("{}")
        c.expect_error("malformed exported freeze", lambda: oracle_history(root, False), "audio freeze manifest malformed")
        (root / AI_FREEZE).write_bytes((ROOT / AI_FREEZE).read_bytes())
        (root / AI_SOURCES).write_text("changed")
        c.expect_error("damaged exported sources", lambda: oracle_history(root, False), "audio freeze input differs: " + AI_SOURCES)
        # A hypothetical later oracle CLI supplies sample position; the actual 25g hook and binaries stay inactive.
        (root / AI_VECTORS).write_bytes((ROOT / AI_VECTORS).read_bytes())
        (root / AI_REFERENCE_SCRIPT).write_text('print("AI_GUEST_OUTPUT first_frame_tick=10119")\n')
        expected = audio_output_expected(root)
        c.expect("first sample position", expected["first_frame_tick"] == 10119)
        registry = {"audio_output": (lambda: expected, "audio")}
        pcm = audio_pcm()
        artifact = root / expected["path"]
        c.expect_error("missing PCM", lambda: validate_audio_pcm(root, expected), "installed audio PCM missing")
        artifact.write_bytes(pcm)
        validate_audio_pcm(root, expected)
        for label, data, reason in (("truncated", pcm[:-1], "length mismatch"),
                                    ("changed byte", bytes([pcm[0] ^ 1]) + pcm[1:], "bytes differ from the independent tape"),
                                    ("channels swapped", b"".join(pcm[i+2:i+4] + pcm[i:i+2] for i in range(0, len(pcm), 4)),
                                     "bytes differ from the independent tape"),
                                    ("byte swapped", b"".join(pcm[i:i+2][::-1] for i in range(0, len(pcm), 2)),
                                     "bytes differ from the independent tape")):
            artifact.write_bytes(data)
            c.expect_error(label, lambda: validate_audio_pcm(root, expected), "installed audio PCM " + reason)
        for field in expected:
            for wrong in ({k: v for k, v in expected.items() if k != field}, dict(expected, **{field: False})):
                c.expect_error("audio receipt " + field, lambda: validate_receipt_derivations(
                    {"audio_output": wrong}, {"audio_output"}, registry),
                    "audio output receipt malformed or not equal to the independent derivation")
        c.expect_error("missing audio receipt", lambda: validate_receipt_derivations({}, {"audio_output"}, registry),
                       "audio output receipt malformed or not equal to the independent derivation")
        good = dict(status="oracle_frozen_awaiting_device", phase_start="a"*40, freeze="b"*40,
                    blobs={p: "c"*40 for p in AI_ORACLE_INPUTS}, first_production=None)
        c.expect("full awaiting", valid_audio_history_shape(good, "full", False))
        for field, wrong, reason in (
                ("phase_start", "0"*40, "commits differ from the anchored freeze"),
                ("freeze", "0"*40, "commits differ from the anchored freeze"),
                ("blobs", dict(good["blobs"], **{AI_FREEZE: "0"*40}), "blob identities differ from the freeze tree"),
                ("first_production", "0"*40, "first production differs from the checkout")):
            c.expect_error("shape-valid unrelated history " + field,
                           lambda: compare_history_ids(dict(good, **{field: wrong}), good["phase_start"],
                                                       good["freeze"], good["blobs"], None),
                           "audio history " + reason)
        c.expect("full verified", valid_audio_history_shape(dict(good, status="oracle_before_device_verified",
                 first_production="d"*40), "full", True))
        for bad in (dict(good, blobs={}), dict(good, status="history_error"), dict(good, first_production=False),
                    dict(good, phase_start=good["freeze"]), dict(good, status="oracle_before_device_verified")):
            c.expect("malformed history", not valid_audio_history_shape(bad, "full", False))
        c.expect("device cannot await itself", not valid_audio_history_shape(good, "full", True))
        for mode in ("shallow", "export", "nested_export"):
            unavailable = dict(status="history_unavailable", reason=mode)
            c.expect("availability " + mode, valid_audio_history_shape(unavailable, mode, True)
                     and not valid_audio_history_shape(unavailable, "full", False)
                     and not valid_audio_history_shape(good, mode, False))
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
        if key not in si_requirements()["receipt_keys"]:
            continue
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
    only_18m = si_requirements(ROOT, SI_V06_TABLE)
    both = si_requirements(ROOT, SI_CLOSED_PREFIX)
    cases = si_case_names(both)
    def runner_for(merged, swap=False, drop=None):
        lines = {item["hook"]["script"]: si_campaign_line(item, merged["inventories"]) for item in merged["campaigns"]}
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
    try:
        run_si_campaigns(Path("."), both, cases, runner_for(both, drop=both["campaigns"][1]["hook"]["script"]))
    except ValueError as error:
        c.expect("a campaign without output names the campaign, stage and elapsed time",
                 re.fullmatch(r"irq_mutants campaign stage 21m after [0-9.]+ s failed \(exit 0\): no output",
                              str(error)) is not None)
    else:
        raise ValueError("SI stage control accepted: a campaign without output")
    c.expect_error("a missing campaign result", lambda: validate_si_campaign_results(both, {"si_mutants": {}}),
                   "SI mutant campaign missing or out of order: si_mutants, irq_mutants")
    c.expect_error("a reordered campaign result", lambda: validate_si_campaign_results(
        both, {"irq_mutants": {}, "si_mutants": {}}),
        "SI mutant campaign missing or out of order: si_mutants, irq_mutants")
    c.expect("campaigns are serial isolated hooks", all(
        item["hook"].get("isolated") is True and item["hook"].get("timeout", 0) >= 900 for item in both["campaigns"]))
    return c.checks


def timeout_scale_controls():
    global SCALE
    c = ControlCounter("timeout scale")
    c.expect("an unset scale is 1", timeout_scale({}) == 1)
    c.expect("a scale of 4 is 4", timeout_scale({"GC_TEST_TIMEOUT_SCALE": "4"}) == 4)
    for bad in ("0", "100", "x"):
        c.expect_error("a scale of " + bad, lambda: timeout_scale({"GC_TEST_TIMEOUT_SCALE": bad}),
                       "GC_TEST_TIMEOUT_SCALE must be 1-99")
    child = [sys.executable, "-I", "-c", "import time; time.sleep(1)"]
    saved = SCALE
    try:
        SCALE = 40
        c.expect("a scaled limit lets the child finish", run_process(child, timeout=0.5).returncode == 0)
        try: run_process(child, timeout=0.5, scale=False)
        except ProcessDeadline: c.checks += 1
        else: raise ValueError("timeout scale control accepted: an unscaled limit was stretched")
    finally:
        SCALE = saved
    return c.checks


def lane_campaign_controls():
    # The sanitizer skip holds only while SI and IRQ configure a plain Release tree that inherits nothing from the lane.
    c = ControlCounter("lane campaigns")
    merged = si_requirements()
    before = copy.deepcopy(merged)
    native, native_skipped = lane_campaigns(merged, False)
    c.expect("the native lane keeps every campaign in order and skips none",
             [item["key"] for item in native["campaigns"]] == ["si_mutants", "irq_mutants", "ai_mutants"]
             and native_skipped == {})
    sanitized, skipped = lane_campaigns(merged, True)
    c.expect("the sanitizer lane keeps exactly ai_mutants",
             [item["key"] for item in sanitized["campaigns"]] == ["ai_mutants"])
    entry = {"status": "not_applicable", "reason": "plain-release-build-runs-in-native-lane"}
    c.expect("the sanitizer lane names exactly SI and IRQ as not applicable",
             skipped == {"si_mutants": entry, "irq_mutants": entry})
    c.expect("the merged stage table is not changed", merged == before)
    for name in NATIVE_ONLY_CAMPAIGNS:
        planted = {name: {}, "ai_mutants": {}}
        c.expect_error("a planted %s result under sanitizers" % name,
                       lambda: validate_lane_campaign_results(planted, True),
                       "sanitizer lane ran a native-only campaign: " + name)
        c.expect("the same %s result passes natively" % name,
                 validate_lane_campaign_results(planted, False) is None)
    c.expect("the sanitizer lane keeps its own campaign result",
             validate_lane_campaign_results({"ai_mutants": {}}, True) is None)
    # Planted reports of anarch_api: a prefix run lacks the two full-run cases, and each lane owes its number of frames.
    full = dict(dict.fromkeys(ANARCH_CASES | set(ANARCH_FULL_RUN_CASES), 1), anarch_cadence=4350)
    prefix = dict(dict.fromkeys(ANARCH_CASES, 1), anarch_cadence=300)
    refused = "native lane ran only a prefix of anarch_api; missing: "
    c.expect("a prefix-only report is refused by name in the native lane",
             anarch_lane_problems(prefix, False) == refused + "anarch_coverage, anarch_levels")
    for name in ANARCH_FULL_RUN_CASES:
        c.expect("a native report without %s is refused" % name, anarch_lane_problems(
            {case: checks for case, checks in full.items() if case != name}, False) == refused + name)
    c.expect("the same prefix report passes under sanitizers", anarch_lane_problems(prefix, True) is None)
    c.expect("a full report passes in the native lane", anarch_lane_problems(full, False) is None)
    for label, report, sanitizers, frames, owed in (("native", full, False, 4349, 4350),
                                                    ("sanitizer", prefix, True, 1, 300)):
        c.expect("a %s report of %d frames is refused" % (label, frames), anarch_lane_problems(
            dict(report, anarch_cadence=frames), sanitizers)
            == "anarch_api compared %d frames in this lane, not %d" % (frames, owed))
    # The three Anarch hooks take their exact counts: a smaller last count is refused.
    for hook in next(row for row in SI_STAGES if row["id"] == "76p")["hooks"]:
        short = re.sub(r"[0-9]+$", "1", hook["sample"])
        c.expect_error("a short count is refused: " + short,
                       lambda: validate_si_hook(si_completed(0, "", short + "\n"), hook),
                       "SI tool hook did not pass: %s self_test" % hook["script"])
    for name in NATIVE_ONLY_CAMPAIGNS:
        module = importlib.import_module(name)
        with tempfile.TemporaryDirectory(prefix="gamecubicle-plain-release-") as directory:
            campaign = module.Campaign(Path(directory), time.monotonic())
            calls = []
            def record(args, timeout):
                calls.append(list(args))
                return 0, "", False
            campaign.spawn = record
            campaign.configure()
            c.expect(name + " configures a plain-Release scratch tree with a scrubbed environment",
                     calls == [["cmake", "-S", ".", "-B", "build", "-DCMAKE_BUILD_TYPE=Release",
                                "-DBUILD_TESTING=ON"]] and set(campaign.env) == {"PATH", "HOME", "TMPDIR"})
    return c.checks


def campaign_mode_controls():
    # --campaigns skip names every campaign it leaves out, and --campaigns only refuses what the full gate refuses.
    # Stub runners throughout: nothing builds.
    c = ControlCounter("campaign mode")
    merged = si_requirements()
    before = copy.deepcopy(merged)
    keys = ["si_mutants", "irq_mutants", "ai_mutants"]
    elsewhere = {"status": "not_applicable", "reason": "runs-in-mutants-job"}
    own = {"status": "not_applicable", "reason": "plain-release-build-runs-in-native-lane"}
    c.expect("skip leaves every native campaign to the mutants job",
             campaigns_skipped(merged, False) == dict.fromkeys(keys, elsewhere))
    c.expect("skip keeps the sanitizer lane's own reason for SI and IRQ",
             campaigns_skipped(merged, True) == {"si_mutants": own, "irq_mutants": own, "ai_mutants": elsewhere})
    items = {item["key"]: item for item in merged["campaigns"]}
    lines = {item["hook"]["script"]: si_campaign_line(item, merged["inventories"]) for item in merged["campaigns"]}

    def runner(replaced={}):
        return lambda hook, build: si_completed(0, "", replaced.get(hook["script"], lines[hook["script"]]))

    def planted(key, change):
        label, payload = lines[items[key]["hook"]["script"]].split(" ", 1)
        report = strict_json(payload)
        change(report)
        return {items[key]["hook"]["script"]: label + " " + json.dumps(report) + "\n"}

    def dropping(key):
        def execute(build, lane, case_names, runner=None):
            results = run_si_campaigns(build, lane, case_names, runner=runner)
            del results[key]
            return results
        return execute

    def refused(label, sanitizers, pattern, **how):
        try:
            owed_campaigns(Path("."), merged, sanitizers, **how)
        except ValueError as error:
            c.expect("%s is refused for its own reason, not: %s" % (label, error), re.search(pattern, str(error)))
        else:
            raise ValueError("campaign mode control accepted: " + label)

    for sanitizers, ran, left in ((False, keys, {}),
                                  (True, ["ai_mutants"], {"si_mutants": own, "irq_mutants": own})):
        lane = "sanitizer" if sanitizers else "native"
        results, skipped = owed_campaigns(Path("."), merged, sanitizers, runner=runner())
        c.expect("the %s lane runs exactly %s" % (lane, ", ".join(ran)), list(results) == ran and skipped == left)
        for key in ran:
            name = next(iter(CAMPAIGN_PRIMARY[key]))
            refused("a %s survivor in the %s lane" % (key, lane), sanitizers,
                    "mutant %s outcome=survived \\(not a detection\\)" % name,
                    runner=runner(planted(key, lambda report: report["outcomes"].update({name: "survived"}))))
            refused("a failed %s control in the %s lane" % (key, lane), sanitizers,
                    "campaign inventory or unmutated control wrong",
                    runner=runner(planted(key, lambda report: report["outcomes"].update(unmutated_control="failed"))))
            refused("a dropped %s in the %s lane" % (key, lane), sanitizers,
                    "^SI mutant campaign missing or out of order: %s$" % ", ".join(ran),
                    runner=runner(), execute=dropping(key))
        # There is no CTest report in this mode, so a case is held to the stage table.
        refused("an AI failure outside the stage table in the %s lane" % lane, sanitizers,
                "audio mutant first failure or executable wrong",
                runner=runner(planted("ai_mutants", lambda report: report["runs"][-1]["failures"].append("no_such"))))
    c.expect("the merged stage table is not changed", merged == before)
    return c.checks


def current_profile_controls():
    # The SI profile keeps its admitted identity in the history ledger; admission must still refuse any edit to it.
    import build_game
    c = ControlCounter("current profile")
    refusal = "admission verification failed: historical game identity: current bytes of " + SI_PROFILE_DOC
    with tempfile.TemporaryDirectory(prefix="gamecubicle-current-profile-",
                                     dir=build_game._private_temp_root()) as directory:
        root = Path(directory)
        build_game._copy_control_tree(ROOT, root)
        verify = lambda: build_game.verify_admission(root, verify_independent=False)
        c.expect("admission accepts the pinned profile", verify()["game_execution_invocations"] == 0)
        profile = root / SI_PROFILE_DOC
        original = profile.read_bytes()
        for label, data in (("an appended junk line", original + b"junk\n"),
                            ("a profile replaced by one junk line", b"junk\n")):
            profile.write_bytes(data)
            c.expect_error(label, verify, refusal)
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


GAME_ADMISSION_MARKER = "GAME_ADMISSION_PASS "
GAME_ADMISSION_SHA256 = "9322f395666c1aff24fd88eda1585c44d7deb7d12c70fc23931c00f648061bb6"
GAME_ADMISSION_FREEZE_SHA256 = "99ab82649f3a6bf48254462cf86c94e89b7527424ad435f5a838c4b80938188b"
GAME_ADMISSION_CONTROL_INVENTORY = (
    "baseline_without_archive_or_compiler", "missing_record", "missing_file", "malformed_record",
    "duplicate_json_key", "changed_fixture_bytes", "reordered_roles", "adjacent_role_substitution",
    "symlink_parent", "symlink_leaf", "directory_input", "fifo_input", "socket_device_like_input",
    "empty_record", "oversized_record", "oversized_elf", "unknown_role",
    "wrong_positive_identity", "relative_path_traversal", "absolute_admitted_path",
    "extra_fixture_entry", "historical_role_substitution", "historical_digest_substitution",
    "evolving_historical_source", "live_tape_mutation", "git_sha1_object_id", "git_sha256_object_id",
    "external_reader_cap", "external_parent_symlink", "external_leaf_symlink",
    "private_directory_parent_symlink", "private_directory_positive", "output_directory_identity",
    "output_interrupted_write_rollback", "output_replacement_preserved",
    "second_publish_failure_rolls_back_first", "unowned_final_is_preserved",
    "destination_parent_symlink_refused", "destination_leaf_symlink_refused",
    "destination_traversal_refused", "destination_inside_repository_refused", "replaced_final_refused",
    "bounded_acquisition_offline_roundtrip", "destination_identity_replacement_refused",
)
GAME_ADMISSION_KEYS = {"admitted_elf_sha256", "freeze_sha256", "control_inventory",
                       "producer_invocations", "game_execution_invocations", "network_attempts",
                       "process_attempts", "write_attempts", "offline_seconds"}


def valid_bounded_seconds(value, maximum):
    if type(value) is int:
        return 0 < value <= maximum
    return type(value) is float and math.isfinite(value) and 0 < value <= maximum


def validate_game_admission_output(output, elapsed_seconds):
    if type(output) is not str:
        raise ValueError("game admission system-out missing")
    lines = output.splitlines()
    if len(lines) != 1 or not lines[0].startswith(GAME_ADMISSION_MARKER):
        raise ValueError("game admission requires exactly one executed success receipt")
    try:
        report = strict_json(lines[0][len(GAME_ADMISSION_MARKER):])
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError("game admission receipt JSON is invalid") from exc
    if type(report) is not dict or set(report) != GAME_ADMISSION_KEYS:
        raise ValueError("game admission receipt schema mismatch")
    if (report["admitted_elf_sha256"] != GAME_ADMISSION_SHA256 or
        report["freeze_sha256"] != GAME_ADMISSION_FREEZE_SHA256 or
        type(report["control_inventory"]) is not list or
        report["control_inventory"] != list(GAME_ADMISSION_CONTROL_INVENTORY)):
        raise ValueError("game admission receipt identity or control inventory mismatch")
    for field in ("producer_invocations", "game_execution_invocations", "network_attempts", "process_attempts", "write_attempts"):
        if type(report[field]) is not int or report[field] != 0:
            raise ValueError("game admission receipt reports forbidden work: " + field)

    if not valid_bounded_seconds(report["offline_seconds"], 15):
        raise ValueError("game admission receipt has invalid offline timing")
    if not valid_bounded_seconds(elapsed_seconds, 15):
        raise ValueError("game admission CTest timing is missing or outside its timeout")
    report["ctest_seconds"] = float(elapsed_seconds)
    return report


def game_admission_receipt_controls():
    good = {"admitted_elf_sha256": GAME_ADMISSION_SHA256,
            "freeze_sha256": GAME_ADMISSION_FREEZE_SHA256,
            "control_inventory": list(GAME_ADMISSION_CONTROL_INVENTORY),
            "producer_invocations": 0, "game_execution_invocations": 0,
            "network_attempts": 0, "process_attempts": 0, "write_attempts": 0,
            "offline_seconds": 0.01}
    valid = GAME_ADMISSION_MARKER + json.dumps(good, sort_keys=True, separators=(",", ":"))
    validate_game_admission_output(valid, 0.02)
    bad = []
    bad.append("")
    bad.append(valid + "\n" + valid)
    bad.append(valid + "\nextra")
    for field, value in (("admitted_elf_sha256", "0" * 64), ("freeze_sha256", "f" * 64),
                         ("producer_invocations", 1), ("game_execution_invocations", 1),
                         ("network_attempts", 1), ("process_attempts", 1), ("write_attempts", 1),
                         ("control_inventory", [])):
        changed = dict(good); changed[field] = value
        bad.append(GAME_ADMISSION_MARKER + json.dumps(changed, sort_keys=True, separators=(",", ":")))
    oversized_timing = dict(good); oversized_timing["offline_seconds"] = 10 ** 400
    bad.append(GAME_ADMISSION_MARKER + json.dumps(oversized_timing, sort_keys=True, separators=(",", ":")))
    bad.append(GAME_ADMISSION_MARKER + '{"schema":1,"schema":2}')
    for output in bad:
        try:
            validate_game_admission_output(output, 0.02)
        except ValueError:
            continue
        raise ValueError("game admission receipt negative control was accepted")
    try:
        validate_game_admission_output(valid, 10 ** 400)
    except ValueError:
        pass
    else:
        raise ValueError("game admission CTest timing overflow control was accepted")


GAME_REPLAY_CASES = {"game_guest_replay", "game_guest_unsupported_entry"}
GAME_REPLAY_RETIRED = {"game_guest_replay": 6162156, "game_guest_unsupported_entry": 0}
GAME_REPLAY_TIMEOUT = 5
GAME_DOL_STARTUP_TIMEOUT = 90
GAME_WRONG_MAILBOX_TICK = 8108100
GAME_TICKS_PER_RETIRED = 3
GAME_REPLAY_CONTROL_MARKERS = {
    "--wrong-mailbox": "EXPECTED_GAME_WRONG_MAILBOX checkpoint=boot word=score observed=0 expected=1",
    "--unsupported-entry": "EXPECTED_GAME_UNSUPPORTED_ENTRY pc=80003100 instruction=00000000 retired=0 sticky=1",
}
GAME_WRONG_MAILBOX_ASSERTED_RETIRED = GAME_WRONG_MAILBOX_TICK // GAME_TICKS_PER_RETIRED


def validate_game_replay_output(output, elapsed_seconds):
    if type(output) is not str:
        raise ValueError("game replay CTest output missing")
    lines = output.splitlines()
    if len(lines) != 1:
        raise ValueError("game replay requires exactly one CTest report line")
    try:
        report = strict_json(lines[0])
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError("game replay CTest report JSON is invalid") from exc
    if type(report) is not dict or set(report) != {"ndebug", "cases"} or report["ndebug"] is not True:
        raise ValueError("game replay optimized always-on report mismatch")
    cases = report["cases"]
    if type(cases) is not list or len(cases) != len(GAME_REPLAY_CASES):
        raise ValueError("game replay CTest case inventory mismatch")
    by_name = {}
    for case in cases:
        if type(case) is not dict or set(case) != {"name", "checks", "retired", "status"}:
            raise ValueError("game replay CTest case schema mismatch")
        name = case["name"]
        if type(name) is not str or name in by_name:
            raise ValueError("game replay CTest case identity mismatch")
        by_name[name] = case
    if set(by_name) != GAME_REPLAY_CASES:
        raise ValueError("game replay CTest case inventory mismatch")
    for name, expected_retired in GAME_REPLAY_RETIRED.items():
        case = by_name[name]
        if (case["status"] != "passed" or type(case["checks"]) is not int or case["checks"] <= 0 or
                type(case["retired"]) is not int or case["retired"] != expected_retired):
            raise ValueError("game replay CTest case result mismatch: " + name)
    if not valid_bounded_seconds(elapsed_seconds, GAME_REPLAY_TIMEOUT):
        raise ValueError("game replay CTest timing missing or outside its measured timeout")
    return {"status": "passed", "ctest_name": "game_guest_api", "ctest_seconds": float(elapsed_seconds),
            "cases": {name: {"checks": by_name[name]["checks"], "retired": by_name[name]["retired"],
                              "status": by_name[name]["status"]} for name in sorted(GAME_REPLAY_CASES)}}


def validate_game_replay_control(result, flag):
    marker = GAME_REPLAY_CONTROL_MARKERS.get(flag)
    if (marker is None or not isinstance(result, subprocess.CompletedProcess) or result.returncode != 42 or
            result.stdout != "" or result.stderr != marker + "\n"):
        raise ValueError("game replay control failed for unintended reason: " + str(flag))
    evidence = {"status": "expected", "returncode": 42, "stdout_empty": True, "stderr": marker,
                "process_timeout_seconds": 10 * SCALE}
    if flag == "--wrong-mailbox":
        evidence["asserted_retired"] = GAME_WRONG_MAILBOX_ASSERTED_RETIRED
        evidence["retirement_evidence"] = "harness_asserted_before_expected_exit"
        evidence["advance_chunk_limit"] = 4096
    else:
        evidence["retired"] = 0
        evidence["advance_budgets"] = [1, 4]
    return evidence


def game_replay_receipt_controls():
    good = {"ndebug": True, "cases": [
        {"name": "game_guest_replay", "checks": 1851, "retired": 6162156, "status": "passed"},
        {"name": "game_guest_unsupported_entry", "checks": 21, "retired": 0, "status": "passed"}]}
    valid = json.dumps(good, separators=(",", ":"))
    validate_game_replay_output(valid, 0.02)
    bad_reports = ["", valid + "\nextra", "not-json"]
    for mutate in (
        lambda r: r["cases"].pop(),
        lambda r: r["cases"].append({"name": "unexpected", "checks": 1, "retired": 0, "status": "passed"}),
        lambda r: r["cases"].append(copy.deepcopy(r["cases"][0])),
        lambda r: r["cases"][0].update(status="skipped"),
        lambda r: r["cases"][0].update(checks=0),
        lambda r: r["cases"][0].update(retired=6162155),
        lambda r: r.update(ndebug=False),
        lambda r: r.update(extra=True),
    ):
        changed = copy.deepcopy(good)
        mutate(changed)
        bad_reports.append(json.dumps(changed, separators=(",", ":")))
    for output in bad_reports:
        try:
            validate_game_replay_output(output, 0.02)
        except ValueError:
            continue
        raise ValueError("game replay missing/extra/duplicate/invalid report control was accepted")
    for elapsed in (0, -1, 20.01, 10 ** 400, float("nan"), float("inf")):
        try:
            validate_game_replay_output(valid, elapsed)
        except ValueError:
            continue
        raise ValueError("game replay timing control was accepted")
    for flag, marker in GAME_REPLAY_CONTROL_MARKERS.items():
        validate_game_replay_control(subprocess.CompletedProcess([], 42, "", marker + "\n"), flag)
        for changed in (subprocess.CompletedProcess([], 1, "", marker + "\n"),
                        subprocess.CompletedProcess([], -11, "", ""),
                        subprocess.CompletedProcess([], 124, "", marker + "\n"),
                        subprocess.CompletedProcess([], 42, "unexpected", marker + "\n"),
                        subprocess.CompletedProcess([], 42, "", marker + " changed\n")):
            try:
                validate_game_replay_control(changed, flag)
            except ValueError:
                continue
            raise ValueError("game replay crash/timeout/control-channel refusal was accepted")


GAME_OUTPUT_CASES = {
    "game_output_replay", "game_output_malformed_elf", "game_output_short_budget",
    "game_output_no_progress", "game_output_refusals",
}
GAME_OUTPUT_RETIRED = {
    "game_output_replay": 6162156,
    "game_output_malformed_elf": 0,
    "game_output_short_budget": 1,
    "game_output_no_progress": 0,
    "game_output_refusals": 2702700,
}
GAME_OUTPUT_TIMEOUT = 5
GAME_OUTPUT_CONTROL_MARKERS = {
    "--wrong-video": "EXPECTED_GAME_OUTPUT_WRONG_VIDEO checkpoint=boot byte=0",
    "--wrong-audio": "EXPECTED_GAME_OUTPUT_WRONG_AUDIO checkpoint=boot serial=0 channel=left",
    "--wrong-rumble": "EXPECTED_GAME_OUTPUT_WRONG_RUMBLE checkpoint=complete_rumble member=motor",
}
GAME_OUTPUT_CONTROL_RETIRED = {
    "--wrong-video": 2702700,
    "--wrong-audio": 2702700,
    "--wrong-rumble": 5915052,
}


def game_output_stage_valid(stage):
    if type(stage) is not dict:
        return False
    expected_markers = tuple({"exe": "game_output_api", "flag": flag, "mode": "exact", "text": marker}
                             for flag, marker in GAME_OUTPUT_CONTROL_MARKERS.items())
    required_sources = {
        "CMakeLists.txt", "tests/game_output_api.c", "consumer/game_replay.c", "consumer/game_replay.h",
        "tools/materialize_game_replay.py", "tools/game_reference.py", "tools/game_inputs.py",
        "fixtures/game/fixture.elf", "fixtures/game/admission.json", "fixtures/game-oracle/contract.json",
        "fixtures/game-oracle/tape.json", "fixtures/game-oracle/oracle.json", "fixtures/game-oracle/freeze.json",
        "include/gamecubicle/gamecubicle.h", "src/vi.h", "src/si.h", "src/ai.h", "src/audio_ring.h",
        "src/machine.c", "src/cpu.h",
    }
    return (stage.get("id") == "28g" and stage.get("requires") == "27g" and
            stage.get("marker") == "tests/game_output_api.c" and stage.get("ctest") == ("game_output_api",) and
            stage.get("inventories", {}).get("game_output_api") == GAME_OUTPUT_CASES and
            tuple(stage.get("exit42", ())) == expected_markers and
            set(stage.get("artifacts", ())) == {"game_output_api", "generated/game-expectations.bin"} and
            required_sources <= set(stage.get("sources", ())))


def game_output_package_stage_valid(stage):
    return (type(stage) is dict and stage.get("id") == "28p" and stage.get("requires") == "28g" and
            stage.get("marker") == "tools/game_package_proof.py" and
            stage.get("package") == GAME_OUTPUT_PACKAGE and
            stage.get("receipt_keys") == ("game_output",) and
            GAME_OUTPUT_PACKAGE_REQUIRED_SOURCES <= set(stage.get("sources", ())))


def validate_game_output_api_output(output, elapsed_seconds):
    if type(output) is not str:
        raise ValueError("game output API CTest output missing")
    lines = output.splitlines()
    if len(lines) != 1:
        raise ValueError("game output API requires exactly one CTest report line")
    try:
        report = strict_json(lines[0])
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError("game output API CTest report JSON is invalid") from exc
    if type(report) is not dict or set(report) != {"ndebug", "cases"} or report["ndebug"] is not True:
        raise ValueError("game output API optimized always-on report mismatch")
    cases = report["cases"]
    if type(cases) is not list or len(cases) != len(GAME_OUTPUT_CASES):
        raise ValueError("game output API CTest case inventory mismatch")
    by_name = {}
    for case in cases:
        if type(case) is not dict or set(case) != {"name", "checks", "retired", "status"}:
            raise ValueError("game output API CTest case schema mismatch")
        name = case["name"]
        if type(name) is not str or name in by_name:
            raise ValueError("game output API CTest case identity mismatch")
        by_name[name] = case
    if set(by_name) != GAME_OUTPUT_CASES:
        raise ValueError("game output API CTest case inventory mismatch")
    for name, expected_retired in GAME_OUTPUT_RETIRED.items():
        case = by_name[name]
        if (case["status"] != "passed" or type(case["checks"]) is not int or case["checks"] <= 0 or
                type(case["retired"]) is not int or case["retired"] != expected_retired):
            raise ValueError("game output API CTest case result mismatch: " + name)
    if not valid_bounded_seconds(elapsed_seconds, GAME_OUTPUT_TIMEOUT):
        raise ValueError("game output API CTest timing missing or outside its measured timeout")
    return {"status": "passed", "ctest_name": "game_output_api", "ctest_seconds": float(elapsed_seconds),
            "cases": {name: {"checks": by_name[name]["checks"], "retired": by_name[name]["retired"],
                              "status": by_name[name]["status"]} for name in sorted(GAME_OUTPUT_CASES)}}


def validate_game_output_api_control(result, flag):
    marker = GAME_OUTPUT_CONTROL_MARKERS.get(flag)
    if (marker is None or not isinstance(result, subprocess.CompletedProcess) or result.returncode != 42 or
            result.stdout != "" or result.stderr != marker + "\n"):
        raise ValueError("game output API control failed for unintended reason: " + str(flag))
    return {"status": "expected", "returncode": 42, "stdout_empty": True, "stderr": marker,
            "asserted_retired": GAME_OUTPUT_CONTROL_RETIRED[flag], "process_timeout_seconds": 10 * SCALE,
            "work_evidence": "native_replay_asserted_before_expected_exit"}


def game_output_api_receipt_controls():
    output_stage = next((stage for stage in SI_STAGES if stage["id"] == "28g"), None)
    if not game_output_stage_valid(output_stage):
        raise ValueError("game output API stage/case/source/control contract differs")
    for field, value in (("id", "zz"), ("requires", "25d"), ("marker", "tests/game_guest_api.c")):
        changed = dict(output_stage)
        changed[field] = value
        if game_output_stage_valid(changed):
            raise ValueError("game output API changed stage identity was accepted: " + field)
    changed = dict(output_stage)
    changed["inventories"] = {"game_output_api": GAME_OUTPUT_CASES - {"game_output_no_progress"}}
    if game_output_stage_valid(changed):
        raise ValueError("game output API missing stage case was accepted")
    changed = dict(output_stage)
    changed["exit42"] = tuple(output_stage["exit42"][:-1])
    if game_output_stage_valid(changed):
        raise ValueError("game output API missing stage control was accepted")
    good = {"ndebug": True, "cases": [
        {"name": "game_output_replay", "checks": 19046, "retired": 6162156, "status": "passed"},
        {"name": "game_output_malformed_elf", "checks": 9, "retired": 0, "status": "passed"},
        {"name": "game_output_short_budget", "checks": 7, "retired": 1, "status": "passed"},
        {"name": "game_output_no_progress", "checks": 6, "retired": 0, "status": "passed"},
        {"name": "game_output_refusals", "checks": 1330, "retired": 2702700, "status": "passed"}]}
    valid = json.dumps(good, separators=(",", ":"))
    validate_game_output_api_output(valid, 0.02)
    bad_reports = ["", valid + "\nextra", "not-json"]
    for mutate in (
        lambda r: r["cases"].pop(),
        lambda r: r["cases"].append({"name": "unexpected", "checks": 1, "retired": 0, "status": "passed"}),
        lambda r: r["cases"].append(copy.deepcopy(r["cases"][0])),
        lambda r: r["cases"][0].update(status="skipped"),
        lambda r: r["cases"][0].update(checks=0),
        lambda r: r["cases"][0].update(retired=6162155),
        lambda r: r.update(ndebug=False),
        lambda r: r.update(extra=True),
    ):
        changed = copy.deepcopy(good)
        mutate(changed)
        bad_reports.append(json.dumps(changed, separators=(",", ":")))
    for output in bad_reports:
        try:
            validate_game_output_api_output(output, 0.02)
        except ValueError:
            continue
        raise ValueError("game output API missing/extra/duplicate/invalid report control was accepted")
    for elapsed in (0, -1, 5.01, 10 ** 400, float("nan"), float("inf")):
        try:
            validate_game_output_api_output(valid, elapsed)
        except ValueError:
            continue
        raise ValueError("game output API timing control was accepted")
    wrong_context = {
        "--wrong-video": "EXPECTED_GAME_OUTPUT_WRONG_VIDEO checkpoint=next byte=0\n",
        "--wrong-audio": "EXPECTED_GAME_OUTPUT_WRONG_AUDIO checkpoint=boot serial=0 channel=right\n",
        "--wrong-rumble": "EXPECTED_GAME_OUTPUT_WRONG_RUMBLE checkpoint=complete_rumble member=generation\n",
    }
    for flag, marker in GAME_OUTPUT_CONTROL_MARKERS.items():
        validate_game_output_api_control(subprocess.CompletedProcess([], 42, "", marker + "\n"), flag)
        for changed in (subprocess.CompletedProcess([], 1, "", marker + "\n"),
                        subprocess.CompletedProcess([], -11, "", ""),
                        subprocess.CompletedProcess([], 124, "", marker + "\n"),
                        subprocess.CompletedProcess([], 42, "unexpected", marker + "\n"),
                        subprocess.CompletedProcess([], 42, "", marker + " changed\n"),
                        subprocess.CompletedProcess([], 42, "", wrong_context[flag])):
            try:
                validate_game_output_api_control(changed, flag)
            except ValueError:
                continue
            raise ValueError("game output API crash/timeout/source/marker/channel refusal was accepted")
    try:
        validate_game_output_api_control(subprocess.CompletedProcess([], 42, "", ""), "--unknown")
    except ValueError:
        pass
    else:
        raise ValueError("game output API unknown phase control was accepted")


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
        # Every phrase gate gets its own removal control, not just the first one: a phrase the
        # gate enforces but no control exercises is an unproven gate (#47 T-47-14).
        removals += [(name, phrase, "stage") for name, phrases in merged["phrases"].items()
                     for phrase in phrases]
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


def run_process(args, timeout=60, separate_stderr=False, env=None, scale=True):
    # The limits are safety nets measured on a fast host. scale=False keeps a limit that a report records as measured.
    args = [str(x) for x in args]
    if scale:
        timeout *= SCALE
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


def _run_dol_startup_control(command, timeout):
    result = run_process(command, timeout=timeout, separate_stderr=True, scale=False)  # the report records the bound
    output = result.stdout or ""
    if result.stderr:
        output += "\n" + result.stderr
    return result.returncode, output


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
    if config is None: config=strict_json((ROOT/"tools/regression.json").read_text())
    workflow=config.get("workflow") if isinstance(config,dict) else None
    if not isinstance(workflow,dict) or workflow.get("test_command")!=REGRESSION_COMMAND:
        raise ValueError("configured regression command mismatch")


def regression_controls():
    base=strict_json((ROOT/"tools/regression.json").read_text())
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
        if name == "ai.elf" and value != strict_json((ROOT / AI_PROBE_MARKER).read_text())["selected_sha256"]:
            raise ValueError("installed audio fixture differs from the selected probe product")
        products[name] = value
    if "28p" in marker_ids(ROOT):
        admission_bytes = game_inputs.read_regular("fixtures/game/admission.json", game_inputs.MAX_JSON_BYTES,
                                                   root=ROOT)
        admission = game_inputs.strict_json(admission_bytes)
        entries = admission.get("entries") if type(admission) is dict else None
        matches = ([entry for entry in entries if type(entry) is dict and
                    entry.get("role") == "admitted_game_product" and
                    entry.get("locator") == "fixtures/game/fixture.elf"] if type(entries) is list else [])
        if len(matches) != 1:
            raise ValueError("game admission must contain one admitted_game_product for fixtures/game/fixture.elf")
        record = matches[0]
        size = record.get("size_bytes")
        expected_digest = record.get("sha256")
        if (type(size) is not int or size != game_package_proof.GAME_ELF_SIZE or
                type(expected_digest) is not str or not re.fullmatch(r"[0-9a-f]{64}", expected_digest)):
            raise ValueError("game admission product identity is malformed")
        fixture = game_inputs.read_regular("fixtures/game/fixture.elf", size, root=ROOT)
        if len(fixture) != size or digest(fixture) != expected_digest:
            raise ValueError("admitted game fixture identity changed")
        products["game.elf"] = expected_digest
    if GAME_GX_STAGE in marker_ids(ROOT):
        admission = game_inputs.strict_json(game_inputs.read_regular(GAME_GX_ADMISSION, game_inputs.MAX_JSON_BYTES))
        rows = [row for row in admission["entries"] if row.get("role") == "exact_dol"]
        path = "fixtures/game-gx/fixture.dol"
        fixture = game_inputs.read_regular(path, 4520)
        actual = digest(fixture)
        if len(rows) != 1 or rows[0] != {"role": "exact_dol", "path": path, "size_bytes": 4520, "sha256": actual}:
            raise ValueError("package GX DOL identity differs from its admission")
        products["game-gx.dol"] = actual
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
    if "audio_output" in keys:
        validate_audio_pcm(build, package["audio_output"])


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


PRODUCER_NAME_PIN = "fixtures/producer-evidence-names.txt"
PRODUCER_SOURCES = ("VERSION", "CMakeLists.txt", "cmake/GameCubicleConfig.cmake.in", "src/machine.c", "src/cpu.h",
           "include/gamecubicle/gamecubicle.h", "tests/native_api.c", "tests/harness_controls.py",
           "tools/check.py", "tools/package_check.py", "consumer/CMakeLists.txt", "consumer/main.c",
           "fixtures/original-sum.json", "src/dol.c", "src/load_plan.h", "tests/homebrew_api.c",
           "tools/build_dol.py", "fixtures/original-dol.s", "fixtures/original-dol-golden.json",
           "fixtures/original-dol.json", "docs/homebrew-profile.md", "src/elf.c", "tests/homebrew_support.h",
           "src/test_alloc.h", "tests/allocation_api.c", "README.md", "docs/qualification.md",
           ".github/workflows/check.yml", "tools/regression.json",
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
           "fixtures/vi/admission.json", "fixtures/vi/oracle.json", "fixtures/vi/fixture.elf", PRODUCER_NAME_PIN)
# The real refusal runs of package_stale_control, as (root, name, kind); roots and names match the name pin. A missing
# file or module is refused by the reader or the import, so only the stale probes catch an accept-anything validator.
PACKAGE_REFUSAL_PROBES = (
    ("source", "src/dol.c", "stale"),
    ("source", "tools/package_check.py", "stale"),
    ("source", "fixtures/original-sum.json", "stale"),
    ("artifact", "compiled_api", "stale"),
    ("artifact", "ctest-results.xml", "stale"),
    ("artifact", "surface-api-report.json", "stale_json"),
    ("artifact", "generated/surface.elf", "missing"),
    ("source", "fixtures/compiled/fixture.elf", "missing"),
    ("source", "tools/build_surface.py", "missing"),
    ("source", "tools/build_vi.py", "missing"),
)


def producer_evidence_names():
    sources = PRODUCER_SOURCES
    merged = si_requirements()
    sources = tuple(dict.fromkeys(sources + SI_BASE_SOURCES + tuple(merged["sources"])))
    if "22p" in merged["ids"] and (ROOT / AI_FALLBACK).is_file():
        sources += (AI_FALLBACK,)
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
    return sources, artifacts


def producer_evidence(build):
    # Bind local test evidence to the actual inputs and outputs, not timestamps.
    sources, artifacts = producer_evidence_names()
    return {"schema": 1, "sources": {name: digest_regular_bounded(ROOT / name) for name in sources},
            "artifacts": {name: digest_regular_bounded(build / name) for name in artifacts}}


def pinned_producer_names(root=ROOT):
    # The hand-maintained expected names, one "source PATH" or "artifact NAME" line each. Read on demand, never at
    # import (package scratch copies import check).
    path = Path(root) / PRODUCER_NAME_PIN
    if not path.is_file():
        raise ValueError("producer evidence name pin missing")
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(set(lines)) != len(lines):
        raise ValueError("producer evidence name pin duplicate line")
    if any(not line.startswith(("source ", "artifact ")) for line in lines):
        raise ValueError("producer evidence name pin line is neither source nor artifact")
    return frozenset(lines)


def producer_name_problems(sources, artifacts, pinned):
    # Equality in both directions. The expected side comes only from the pin, never from the tables that build the
    # names, so a removed table row cannot vanish from both sides.
    actual = {"source " + name for name in sources} | {"artifact " + name for name in artifacts}
    return (["producer evidence name missing: " + line for line in sorted(pinned - actual)]
            + ["producer evidence name not in the pin: " + line for line in sorted(actual - pinned)])


def producer_digest_problems(evidence, build, root=ROOT):
    # Every digest again, without digest_regular_bounded: a reader that answers a constant for a file that no refusal
    # probe changes would agree with itself everywhere else.
    problems = []
    for category, base in (("sources", Path(root)), ("artifacts", Path(build))):
        for name, recorded in evidence[category].items():
            if recorded != hashlib.sha256((base / name).read_bytes()).hexdigest():
                problems.append("producer evidence digest differs: %s %s" % (category[:-1], name))
    return problems


def producer_name_controls():
    c = ControlCounter("producer names")
    pinned = pinned_producer_names()
    sources, artifacts = producer_evidence_names()
    problems = producer_name_problems(sources, artifacts, pinned)
    c.expect("the evidence names equal the pin: " + "; ".join(problems), not problems)
    c.expect("a dropped source is reported by name", producer_name_problems(
        tuple(name for name in sources if name != "tests/compiled_controls.py"), artifacts, pinned)
        == ["producer evidence name missing: source tests/compiled_controls.py"])
    c.expect("a dropped artifact is reported by name", producer_name_problems(
        sources, tuple(name for name in artifacts if name != "compiled_api"), pinned)
        == ["producer evidence name missing: artifact compiled_api"])
    c.expect("an unlisted name is reported", producer_name_problems(sources + ("unlisted.c",), artifacts, pinned)
             == ["producer evidence name not in the pin: source unlisted.c"])
    with tempfile.TemporaryDirectory(prefix="gamecubicle-name-pin-") as directory:
        root = Path(directory)
        c.expect_error("a missing pin", lambda: pinned_producer_names(root), "producer evidence name pin missing")
        pin = root / PRODUCER_NAME_PIN
        pin.parent.mkdir(parents=True)
        pin.write_text("source a\nsource a\n", encoding="utf-8")
        c.expect_error("a duplicate line", lambda: pinned_producer_names(root),
                       "producer evidence name pin duplicate line")
        pin.write_text("source a\nother b\n", encoding="utf-8")
        c.expect_error("an unknown line", lambda: pinned_producer_names(root),
                       "producer evidence name pin line is neither source nor artifact")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-evidence-digest-") as directory:
        root, build = Path(directory), Path(directory) / "build"
        for path, data in ((root / "src/elf.c", b"source bytes\n"), (build / "native_api", b"artifact bytes\n")):
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
        evidence = {"sources": {"src/elf.c": digest_regular_bounded(root / "src/elf.c")},
                    "artifacts": {"native_api": digest_regular_bounded(build / "native_api")}}
        c.expect("correct evidence has no digest difference",
                 producer_digest_problems(evidence, build, root) == [])
        for category, name in (("sources", "src/elf.c"), ("artifacts", "native_api")):
            constant = copy.deepcopy(evidence)
            constant[category][name] = "0" * 64
            c.expect("a constant digest is reported: " + name, producer_digest_problems(constant, build, root)
                     == ["producer evidence digest differs: %s %s" % (category[:-1], name)])
    c.expect("ten refusal probes without duplicates", len(PACKAGE_REFUSAL_PROBES) == 10
             and len({(root, name) for root, name, _ in PACKAGE_REFUSAL_PROBES}) == 10)
    c.expect("six refusal probes change a file", sum(
        kind in ("stale", "stale_json") for _, _, kind in PACKAGE_REFUSAL_PROBES) == 6)
    c.expect("every refusal probe targets a pinned name",
             all(root + " " + name in pinned for root, name, _ in PACKAGE_REFUSAL_PROBES))
    return c.checks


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
    if {"installed-surface.pgm", "installed-audio.s16be"} & expected["artifacts"].keys():
        raise ValueError("post-package outputs must stay outside producer evidence")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-producer-evidence-read-") as directory:
        root = Path(directory)
        exact = root / "exact.bin"
        exact_bytes = b"bounded source evidence\n"
        exact.write_bytes(exact_bytes)
        if digest_regular_bounded(exact, len(exact_bytes)) != hashlib.sha256(exact_bytes).hexdigest():
            raise ValueError("bounded producer evidence digest differs")
        linked = root / "linked.bin"
        linked.symlink_to(exact)
        oversized = root / "oversized.bin"
        oversized.write_bytes(exact_bytes + b"x")
        for label, candidate in (("symlink", linked), ("oversized", oversized), ("missing", root / "missing.bin")):
            try:
                digest_regular_bounded(candidate, len(exact_bytes))
            except ValueError:
                continue
            raise ValueError("producer evidence reader accepted " + label)
    for category, name in (("sources", "src/machine.c"), ("sources", "src/cpu.h"),
                           ("sources", "include/gamecubicle/gamecubicle.h"),
                           ("sources", "src/dol.c"), ("sources", "src/load_plan.h"), ("sources", "tools/build_dol.py"),
                           ("sources", "src/elf.c"), ("sources", "tests/homebrew_support.h"),
                           ("artifacts", "generated/original-homebrew.elf"), ("artifacts", "generated/original_elf.h"),
                           ("sources", "src/test_alloc.h"), ("sources", "tests/allocation_api.c"),
                           ("sources", "consumer/main.c"), ("sources", "tools/package_check.py"),
                           ("sources", "fixtures/surface/oracle.json"), ("sources", "fixtures/original-sum.json"),
                           ("sources", "README.md"), ("sources", "docs/homebrew-profile.md"),
                           ("sources", "docs/qualification.md"),
                           ("sources", ".github/workflows/check.yml"), ("sources", "tools/regression.json"),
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
        retained_pcm = copied / "installed-audio.s16be"
        roots = {"source": source, "artifact": copied}
        probes = [(roots[root] / name, kind) for root, name, kind in PACKAGE_REFUSAL_PROBES]
        audio_on = "audio_output" in si_requirements()["receipt_keys"]

        def mutate_stale(target, original):
            if target.suffix == ".py":
                target.write_bytes(original + b"\n# syntax-preserving stale source probe\n")
            elif target.suffix == ".xml":
                target.write_bytes(original + b"\n")
            elif target.suffix == ".json":
                value = strict_json(original.decode())
                if target.name == "original-sum.json":
                    value["source_sha256"] = "0" * 64
                elif target.name in ("surface-api-report.json", "surface-controls-report.json"):
                    value["cases"][0]["checks"] += 1
                else:
                    raise ValueError("unclassified JSON package-stale probe: " + target.name)
                target.write_text(json.dumps(value, indent=2) + "\n")
            elif target.name == "compiled_api":
                target.write_bytes(original + b"stale-artifact-probe")
            else:
                target.write_bytes(original + b"\n/* syntax-preserving stale source probe */\n")

        def seed_stale_products():
            receipt.write_text('{"status":"passed"}')
            retained_pgm.write_bytes(expected_surface_pgm())
            if audio_on:
                retained_pcm.write_bytes(audio_pcm())

        def stale_products_survive():
            return any(path.exists() for path in (receipt, retained_pgm, retained_pcm))

        for target,kind in probes:
            original=target.read_bytes()
            if kind in ("stale", "stale_json"): mutate_stale(target,original)
            else: target.unlink()
            seed_stale_products()
            result = run_process([sys.executable, source / "tools/package_check.py", "--build-dir", copied],env=env)
            marker = ("producer evidence missing or stale" if kind in ("stale", "stale_json") else
                      "No module named 'build_surface'" if target == source / "tools/build_surface.py" else
                      "No module named 'build_vi'" if target == source / "tools/build_vi.py" else
                      target.name)
            if result.returncode != 1 or marker not in result.stdout or stale_products_survive() or consumer_marker.exists():
                raise ValueError("actual source/artifact package refusal control failed: %s rc=%s expected=%s output=%s consumer=%s receipt=%s" %
                                  (target.name, result.returncode, marker, result.stdout[-1000:],
                                  consumer_marker.exists(), stale_products_survive()))
            target.write_bytes(original)
        # Isolate command alignment from freshness: a matching local digest must
        # not make a deliberately drifted regression command qualify.
        config_path=source/"tools/regression.json"
        config=strict_json(config_path.read_text());config["workflow"]["test_command"]="true"
        config_path.write_text(json.dumps(config,indent=2)+"\n")
        controlled=copy.deepcopy(expected);controlled["sources"]["tools/regression.json"]=digest(config_path.read_bytes())
        controlled["sources"]["consumer/CMakeLists.txt"]=digest(consumer_cmake.read_bytes())
        (copied/"producer-evidence.json").write_text(json.dumps(controlled)+"\n")
        seed_stale_products()
        result=run_process([sys.executable,source/"tools/package_check.py","--build-dir",copied],env=env)
        if result.returncode!=1 or "configured regression command mismatch" not in result.stdout or stale_products_survive() or consumer_marker.exists():
            raise ValueError("matching-digest drifted regression routing accepted")


def validate_private_build(build):
    commands = strict_json((build / "compile_commands.json").read_text())
    variants = {name:set() for name in ("machine.c","dol.c","elf.c")}
    for row in commands:
        command = row["command"]
        private = bool(re.search(r"(?:gamecubicle_alloc_test|allocation_api|gx_api|save_state)\.dir",command))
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
MUTANT_PREFLIGHTS = (
    ("18m", "tools/si_mutants.py", "SI_MUTANTS_PREFLIGHT_PASS mutants=11", "si_mutants", 11),
    ("21m", "tools/irq_mutants.py", "IRQ_MUTANTS_PREFLIGHT_PASS mutants=15", "irq_mutants", 15),
    ("25m", "tools/ai_mutants.py", "AI_MUTANTS_PREFLIGHT_PASS mutants=18", "ai_mutants", 18),
)


def preflight_cmake_paths(text):
    names = []
    for block in PREFLIGHT_DEPENDS.findall(text):
        for token in block.split():
            if any(ch in token for ch in "${}<>\"'()") or "/" not in token or token in names:
                continue
            names.append(token)
    return names


def active_mutant_preflights(root, landed):
    active_scripts = {campaign["hook"]["script"] for campaign in si_requirements(root, landed)["campaigns"]}
    return tuple(spec for spec in MUTANT_PREFLIGHTS if spec[1] in active_scripts)


def preflight_paths(root=ROOT, extra=(), landed=None):
    names = [SI_GATE_DECISION, "tools/regression.json", PRODUCER_NAME_PIN]
    names.extend(SI_BASE_SOURCES)
    names.extend(si_requirements(root, landed)["sources"])
    cmake = root / "CMakeLists.txt"
    names.extend(preflight_cmake_paths(cmake.read_text()))
    texts = [(root / "tools" / name).read_text() for name in ("check.py", "build_si.py", "probe_si.py")]
    for text in texts:
        names.extend(PREFLIGHT_LITERAL.findall(text))
    names.extend(PREFLIGHT_TOOL.findall(texts[0]))
    names.extend(spec[1] for spec in active_mutant_preflights(root, landed))
    names.extend((
        "tools/build_game.py", "tools/game_inputs.py", "tools/game_reference.py", "tools/probe_game.py", "tools/producer.py",
        "tools/check_game_dol_startup.py", "tests/game_dol_api.c",
        "fixtures/game/admission.json", "fixtures/game/fixture.elf", "fixtures/game/recipe.json",
        "fixtures/game/fixture.dol", "fixtures/game/dol-admission.json", "fixtures/game/dol-map.json",
        "fixtures/game/dol-recipe.json", "fixtures/game/dol-oracle.json", "tools/check_game_dol_admission.py",
        "fixtures/game-oracle/contract.json", "fixtures/game-oracle/freeze.json",
        "fixtures/game-oracle/oracle.json", "fixtures/game-oracle/tape.json",
        "fixtures/game-probe/form-rule.json", "fixtures/game-probe/guest.c", "fixtures/game-probe/link.ld",
        "fixtures/game-probe/probe-report.json", "fixtures/game-probe/probe.elf", "fixtures/game-probe/start.s",
    ))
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
    landed = si_landed_checked(root)
    preflight_check(preflight_paths(root, extra, landed), root)
    if "60r" in landed and root.resolve() == ROOT.resolve():
        result = subprocess.run([sys.executable, "-I", root / "tools/relay_check.py"],
                                capture_output=True, timeout=30 * SCALE, text=True)
        if result.returncode or result.stdout != "RELAY_CHECK_PASS\n":
            raise ValueError("Vector Relay offline admission failed: " + result.stderr)
    if "53p" in landed:
        manifest = (root / "fixtures/paired-oracle/freeze.json").read_bytes()
        if hashlib.sha256(manifest).hexdigest() != PAIRED_FREEZE_SHA256:
            raise ValueError("paired oracle freeze changed")
        for name, expected in strict_json(manifest.decode("ascii"))["files"].items():
            if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
                raise ValueError("paired oracle input changed: " + name)
    if root.resolve() == ROOT.resolve():
        if GAME_GX_STAGE not in landed and "add_executable(gx_api " in (root / "CMakeLists.txt").read_text():
            raise ValueError("GX canonical enrollment missing")
        if GAME_GX_STAGE in landed:
            gx_code, gx_output = bounded_process.run_tool(
                [sys.executable, "-I", root / "tools/check_game_gx.py", "--preflight"], root,
                {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C"},
                timeout=10 * SCALE, output_limit=4096)
            if gx_code != 0 or gx_output != "GAME_GX_PREFLIGHT_PASS roles=24 renders=5 local_only=true\n":
                raise ValueError("offline GX admission preflight failed: " + gx_output[-2000:].strip())
            stage_code, stage_output = bounded_process.run_tool(
                [sys.executable, "-I", root / "tools/check_game_gx.py", "--stage-preflight"], root,
                {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C"},
                timeout=10 * SCALE, output_limit=4096)
            if stage_code != 0 or stage_output != "GAME_GX_STAGE_PREFLIGHT_PASS\n":
                raise ValueError("offline GX stage preflight failed: " + stage_output[-2000:].strip())
        admission = subprocess.run([sys.executable, "-I", str(root / "tools/check_game_dol_admission.py"), "--check"],
                                   cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                   timeout=10 * SCALE)
        if (admission.returncode != 0 or admission.stderr.strip() or
                admission.stdout.strip() != "DOL_ADMISSION_PASS entries=20 mode=offline"):
            detail = (admission.stderr or admission.stdout or "no admission result").strip().splitlines()[-1]
            raise ValueError("offline DOL admission preflight failed: " + detail)
        route = subprocess.run([sys.executable, "-I", str(root / "tools/game_reference.py"), "--check-dol-route"],
                               cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               timeout=10 * SCALE)
        route_path = root / "fixtures/game/dol-oracle.json"
        route_bytes = route_path.read_bytes()
        if len(route_bytes) > 128 * 1024:
            raise ValueError("offline DOL source-route manifest exceeds its read bound")
        route_manifest = strict_json(route_bytes.decode("utf-8"))
        dol_sha = route_manifest.get("artifacts", {}).get("dol", {}).get("sha256")
        if type(dol_sha) is not str or not re.fullmatch(r"[0-9a-f]{64}", dol_sha):
            raise ValueError("offline DOL source-route manifest has no admitted SHA256")
        expected_route = "GAME_REF_DOL_ROUTE_PASS checkpoints=15 dol_sha256=" + dol_sha
        if route.returncode != 0 or route.stderr.strip() or route.stdout.strip() != expected_route:
            detail = (route.stderr or route.stdout or "no source-route result").strip().splitlines()[-1]
            raise ValueError("offline DOL source-route preflight failed: " + detail)
        for _, script, marker, _, _ in active_mutant_preflights(root, landed):
            result = subprocess.run([sys.executable, "-I", str(root / script), "--preflight"], cwd=root,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                    timeout=10 * SCALE)
            if result.returncode != 0 or result.stderr.strip() or result.stdout.strip() != marker:
                detail = (result.stderr or result.stdout or "no mutation preflight result").strip().splitlines()[-1]
                raise ValueError("mutation anchor preflight failed for %s: %s" % (script, detail))
    return landed


def mutation_anchor_controls():
    """Prove every mutation table's exact-once source-anchor rule rejects drift and ambiguity."""
    landed = si_landed_checked(ROOT)
    active = active_mutant_preflights(ROOT, landed)
    scopes = (
        (set(), set()),
        ({"18m"}, {"tools/si_mutants.py"}),
        ({"18m", "21m"}, {"tools/si_mutants.py", "tools/irq_mutants.py"}),
        ({"18m", "21m", "25m"}, {"tools/si_mutants.py", "tools/irq_mutants.py", "tools/ai_mutants.py"}),
    )
    for ids, expected in scopes:
        actual = {spec[1] for spec in active_mutant_preflights(ROOT, ids)}
        if actual != expected:
            raise ValueError("mutation preflight stage-scope control failed")
    for _, script, _, module_name, expected_count in active:
        module = importlib.import_module(module_name)
        try:
            if module.validate_mutation_table(ROOT) != expected_count:
                raise ValueError("mutation anchor inventory changed: " + module_name)
            row = module.MUTANTS[0]
            name, relative, needle = row[:3]
            with tempfile.TemporaryDirectory(prefix="gamecubicle-anchor-control-") as directory:
                tree = Path(directory)
                source = (ROOT / relative).read_text(encoding="utf-8")
                target = tree / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                for other in module.MUTANTS:
                    path = tree / other[1]
                    if path.exists():
                        continue
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text((ROOT / other[1]).read_text(encoding="utf-8"))
                target.write_text(source.replace(needle, "", 1))
                try:
                    module.validate_mutation_table(tree)
                except Exception as error:
                    if "matches 0 times" not in str(error):
                        raise ValueError("mutation missing-anchor control failed for " + module_name) from error
                else:
                    raise ValueError("mutation missing-anchor control accepted " + name)
                target.write_text(source + "\n" + needle)
                try:
                    module.validate_mutation_table(tree)
                except Exception as error:
                    if "matches 2 times" not in str(error):
                        raise ValueError("mutation duplicate-anchor control failed for " + module_name) from error
                else:
                    raise ValueError("mutation duplicate-anchor control accepted " + name)
        finally:
            sys.modules.pop(module_name, None)


def preflight_controls(already_preflighted=False):
    def rejects(func, needle):
        try:
            func()
        except ValueError as exc:
            return needle in str(exc)
        return False
    if not already_preflighted:
        preflight()
    game_admission_receipt_controls()
    game_replay_receipt_controls()
    game_output_api_receipt_controls()
    mutation_anchor_controls()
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
        if os.geteuid() != 0:
            locked = tree / "locked.txt"
            locked.write_text("x")
            locked.chmod(0)
            try:
                if not rejects(lambda: preflight_check(["locked.txt"], tree), "unreadable path: locked.txt"):
                    raise ValueError("preflight control: unreadable path accepted")
            finally:
                locked.chmod(0o600)


def configure(build, sanitizers):
    run(["cmake", "-S", ROOT, "-B", build, "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_TESTING=ON",
         "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON", "-DGAMECUBICLE_SANITIZERS=" + ("ON" if sanitizers else "OFF")])


def campaigns_only(build, sanitizers):
    # The mutant campaigns on their own, for the hosted mutants job. Preflight and one configure are all they need: SI
    # and IRQ workers copy the tree, and AI workers prepare their own copies from this lane's CMakeCache.txt.
    import stage_timings
    landed = preflight()
    (build / "check-report.json").unlink(missing_ok=True)  # this mode writes no gate receipt and leaves none behind
    receipt_path = build / "campaigns-report.json"
    receipt_path.unlink(missing_ok=True)
    configure(build, sanitizers)
    results, skipped = owed_campaigns(build, si_requirements(ROOT, landed), sanitizers)
    report = dict(status="passed", sanitizers=sanitizers, **skipped, **results)
    receipt_path.write_text(json.dumps(report, indent=2) + "\n")
    stage_timings.print_campaigns(build, report)
    print("PASS: mutant campaigns")


def canonical(build, sanitizers=False, campaigns=True):
    import check_game_dol_startup
    import check_game_gx
    landed = preflight()  # a red tree fails in seconds, before any lane work
    jobs = ctest_jobs()  # a bad GC_CTEST_SERIAL fails here, before any generation or build
    started = time.perf_counter()
    timings = {}
    si = si_requirements(ROOT, landed)
    gx_on = GAME_GX_STAGE in landed
    preflight_controls(already_preflighted=True)
    receipt_path = build / "check-report.json"
    receipt_path.unlink(missing_ok=True)
    (build / "producer-evidence.json").unlink(missing_ok=True)
    (build / "package-proof.json").unlink(missing_ok=True)
    (build / "installed-surface.pgm").unlink(missing_ok=True)
    if "25g" in landed:
        (build / "installed-audio.s16be").unlink(missing_ok=True)
    validate_regression_routing();regression_controls()
    if (build / "CMakeCache.txt").exists() or any(p.exists() for p in outputs(build)):
        generation(build)
    else:
        generation(build, True)
    provenance(build); docs(); docs_controls()
    ctest_jobs_controls(); si_stage_controls()
    si_stage_row_controls(); si_receipt_key_controls(); si_campaign_controls()
    cpu_wiring_controls()
    producer_name_controls(); lane_campaign_controls(); current_profile_controls(); timeout_scale_controls()
    campaign_mode_controls()
    history = oracle_history(ROOT, "23d" in landed) if "22o" in landed else None
    cpu_history = cpu_oracle_history(ROOT) if "46o" in landed else None
    if cpu_history is not None:
        # Measured over 30 s (plan 46-11 record), so the checker's own self-test is a named CI step, not a gate stage.
        print("CPU_ORACLE_SELFTEST status=SKIPPED reason=separate-ci-step")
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
    audio_hooks = {}
    run_si_hooks("self_test", si, build, audio_hooks)
    timings["si_stage_seconds"] = time.perf_counter() - stamp
    homebrew_outputs = build_dol.outputs(build)
    build_dol.generation(build, not any(p.exists() for p in homebrew_outputs))
    build_dol.validate_provenance(strict_json(build_dol.ADMISSION.read_text()))
    build_compiled.prepare(build)
    build_surface.prepare(build)
    build_vi.prepare(build)
    run_si_hooks("prepare", si, build, audio_hooks)
    timings["prepare_seconds"] = time.perf_counter() - started
    stamp = time.perf_counter()
    configure(build, sanitizers)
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
    run_si_hooks("generate", si, build, audio_hooks)
    commands = strict_json((build / "compile_commands.json").read_text())
    if not commands or any("-std=c17" not in row["command"] and "/std:c17" not in row["command"] for row in commands):
        raise ValueError("explicit strict C17 not established")
    if sanitizers:
        shared_targets = {"paired_add": "paired_vectors", "paired_fuzz": "paired_sweep",
                          "relay_game": "relay", "relay_timing": "relay"}
        targets = {shared_targets.get(name, name) for name in set(si["ctest"]) - CPU_PYTHON_CTEST}
        link_files = [build / ("CMakeFiles/" + name + ".dir/link.txt") for name in
                      ("native_api", "homebrew_api", "allocation_api", "compiled_api", "surface_api", "forms_api", "time_mmio_api",
                       "video_api", "ai_api", "game_dol_api") + tuple(sorted(targets))]
        if (any("-fsanitize=address,undefined" not in row["command"] or "-fno-sanitize-recover=all" not in row["command"] for row in commands)
            or any(not p.is_file() or "-fsanitize=address,undefined" not in p.read_text() for p in link_files)):
            raise ValueError("sanitizer compile/link evidence unavailable; instrumentation not qualified")
    inventory = strict_json(run(["ctest", "--test-dir", build, "--show-only=json-v1"]))
    validate_private_build(build)
    if sorted(t["name"] for t in inventory["tests"]) != sorted(CTEST_REQUIRED):
        raise ValueError("CTest required inventory mismatch")
    game_test_inventory = [test for test in inventory["tests"] if test.get("name") == "game_guest_api"]
    game_timeouts = [prop.get("value") for prop in game_test_inventory[0].get("properties", [])
                     if prop.get("name") == "TIMEOUT"] if len(game_test_inventory) == 1 else []
    if game_timeouts != [GAME_REPLAY_TIMEOUT]:
        raise ValueError("game replay CTest timeout differs from its measured bound")
    output_test_inventory = [test for test in inventory["tests"] if test.get("name") == "game_output_api"]
    output_timeouts = [prop.get("value") for prop in output_test_inventory[0].get("properties", [])
                       if prop.get("name") == "TIMEOUT"] if len(output_test_inventory) == 1 else []
    if output_timeouts != [GAME_OUTPUT_TIMEOUT]:
        raise ValueError("game output API CTest timeout differs from its measured bound")
    dol_test_inventory = [test for test in inventory["tests"] if test.get("name") == "game_dol_api"]
    dol_timeouts = [prop.get("value") for prop in dol_test_inventory[0].get("properties", [])
                    if prop.get("name") == "TIMEOUT"] if len(dol_test_inventory) == 1 else []
    if dol_timeouts != [GAME_DOL_STARTUP_TIMEOUT]:
        raise ValueError("DOL startup CTest timeout differs from its measured bound")
    if gx_on:
        gx_tests = [test for test in inventory["tests"] if test.get("name") == "gx_api"]
        gx_timeouts = [prop.get("value") for prop in gx_tests[0].get("properties", [])
                       if prop.get("name") == "TIMEOUT"] if len(gx_tests) == 1 else []
        if gx_timeouts != [GAME_GX_CTEST_TIMEOUT]:
            raise ValueError("GX CTest timeout differs from its enrolled bound")
    report_path = build / "ctest-results.xml"
    report_path.unlink(missing_ok=True)
    result = run(["ctest", "--test-dir", build, "-j", str(jobs), "--output-on-failure", "--no-tests=error",
                  "--test-output-size-passed", "1048576",
                  "--output-junit", report_path], timeout=420)
    xml = ET.parse(report_path).getroot()
    cases = xml.findall(".//testcase")
    if (len(cases) != len(CTEST_REQUIRED) or {c.get("name") for c in cases} != CTEST_REQUIRED
        or any(c.find(x) is not None for c in cases for x in ("failure", "error", "skipped"))):
        raise ValueError("missing/failed/skipped CTest evidence")
    game_case = next(c for c in cases if c.get("name") == "game_admission")
    try:
        game_admission = validate_game_admission_output(
            game_case.findtext("system-out", ""), float(game_case.get("time", "nan")))
    except (TypeError, ValueError) as exc:
        raise ValueError("missing or invalid executed game admission evidence") from exc
    timings["game_admission_seconds"] = game_admission["ctest_seconds"]
    game_guest_case = next(c for c in cases if c.get("name") == "game_guest_api")
    try:
        game_replay = validate_game_replay_output(
            game_guest_case.findtext("system-out", ""), float(game_guest_case.get("time", "nan")))
    except (TypeError, ValueError) as exc:
        raise ValueError("missing or invalid executed game replay evidence") from exc
    timings["game_guest_api_seconds"] = game_replay["ctest_seconds"]
    game_output_case = next(c for c in cases if c.get("name") == "game_output_api")
    try:
        game_output_api = validate_game_output_api_output(
            game_output_case.findtext("system-out", ""), float(game_output_case.get("time", "nan")))
    except (TypeError, ValueError) as exc:
        raise ValueError("missing or invalid executed game output API evidence") from exc
    timings["game_output_api_seconds"] = game_output_api["ctest_seconds"]
    game_dol_case = next(c for c in cases if c.get("name") == "game_dol_api")
    game_dol_output = game_dol_case.findtext("system-out", "")
    try:
        game_dol_elapsed = float(game_dol_case.get("time", "nan"))
        if not check_game_dol_startup.valid_bounded_seconds(game_dol_elapsed, GAME_DOL_STARTUP_TIMEOUT):
            raise ValueError("invalid or out-of-bound CTest duration")
    except (TypeError, ValueError) as exc:
        raise ValueError("missing or invalid executed DOL startup evidence") from exc
    timings["game_dol_startup_seconds"] = game_dol_elapsed
    gx_native = None
    if gx_on:
        gx_case = next(case for case in cases if case.get("name") == "gx_api")
        gx_native = check_game_gx.actual_native_report(
            build, sanitizers, gx_case, GAME_GX_SOURCES, GAME_GX_CTEST_TIMEOUT)
        timings["game_gx_api_seconds"] = gx_native["ctest_seconds"]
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
    observed_cases = {}
    anarch_checks = None
    for name, required in sorted(si["inventories"].items()):
        if name == "game_guest_api":
            # The dedicated game validator checks its extra retired-count evidence field as well as exact names.
            si_inventories[name] = len(GAME_REPLAY_CASES)
            observed_cases[name] = set(GAME_REPLAY_CASES)
            continue
        if name == "game_output_api":
            si_inventories[name] = len(GAME_OUTPUT_CASES)
            observed_cases[name] = set(GAME_OUTPUT_CASES)
            continue
        if name == "gx_api":
            si_inventories[name] = len(gx_native["cases"])
            observed_cases[name] = set(gx_native["cases"])
            continue
        output = next(c for c in cases if c.get("name") == name).findtext("system-out", "")
        si_report = strict_json(cpu_report_json(output, name) if name in CPU_REPORT_PASS else output)
        validate_report(si_report, required); report_controls(si_report, required)
        si_inventories[name] = len(si_report["cases"])
        observed_cases[name] = {case["name"] for case in si_report["cases"]}
        if name == "anarch_api":
            anarch_checks = {case["name"]: case["checks"] for case in si_report["cases"]}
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
    run_si_hooks("check", si, build, audio_hooks)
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
    game_controls = {}
    game_output_controls = {}
    for si_case in si["exit42"]:
        command = [build / si_case["exe"], si_case["flag"]]
        if si_case["exe"] == "game_output_api":
            command = [build / si_case["exe"], ROOT / "fixtures/game/fixture.elf",
                       build / "generated/game-expectations.bin", si_case["flag"]]
        elif si_case["exe"] in CPU_CONTROL_ARGS:
            command = [build / si_case["exe"], *(ROOT / name for name in CPU_CONTROL_ARGS[si_case["exe"]]), si_case["flag"]]
        negative = run_process(command, timeout=si_case.get("timeout", 10), separate_stderr=True)
        validate_si_exit42(negative, si_case)
        if si_case["exe"] == "game_guest_api":
            game_controls[si_case["flag"]] = validate_game_replay_control(negative, si_case["flag"])
        elif si_case["exe"] == "game_output_api":
            game_output_controls[si_case["flag"]] = validate_game_output_api_control(negative, si_case["flag"])
    if set(game_controls) != set(GAME_REPLAY_CONTROL_MARKERS):
        raise ValueError("game replay control inventory mismatch")
    stamp = time.perf_counter()
    game_dol_controls = check_game_dol_startup.run_controls(
        build / "game_dol_api", _run_dol_startup_control)
    game_dol_startup = check_game_dol_startup.report_from_output(game_dol_output, game_dol_controls)
    timings["game_dol_controls_seconds"] = time.perf_counter() - stamp
    game_dol_startup["ctest_seconds"] = game_dol_elapsed
    game_dol_startup["process_invocations"] = 1 + len(game_dol_controls)
    game_dol_startup["guest_producer_invocations"] = 0
    game_dol_startup["game_producer_build_invocations"] = 0
    if gx_on:
        stamp = time.perf_counter()
        gx_native["controls"] = check_game_gx.run_canonical_controls(build / "gx_api")
        timings["game_gx_controls_seconds"] = time.perf_counter() - stamp
    stamp = time.perf_counter()  # native_controls must not repeat the DOL or GX seconds: stage_timings.py adds them up
    game_replay["controls"] = {
        "wrong_mailbox": game_controls["--wrong-mailbox"],
        "unsupported_entry_standalone": game_controls["--unsupported-entry"],
    }
    game_replay["game_execution_invocations"] = 4
    game_replay["game_producer_build_invocations"] = 0
    game_replay["execution_counts"] = {
        "positive_replay_retired": game_replay["cases"]["game_guest_replay"]["retired"],
        "wrong_mailbox_asserted_retired": game_controls["--wrong-mailbox"]["asserted_retired"],
        "unsupported_entry_retired": {
            "ctest": game_replay["cases"]["game_guest_unsupported_entry"]["retired"],
            "standalone": game_controls["--unsupported-entry"]["retired"],
        },
    }
    if set(game_output_controls) != set(GAME_OUTPUT_CONTROL_MARKERS):
        raise ValueError("game output API control inventory mismatch")
    game_output_api["controls"] = {
        "wrong_video": game_output_controls["--wrong-video"],
        "wrong_audio": game_output_controls["--wrong-audio"],
        "wrong_rumble": game_output_controls["--wrong-rumble"],
    }
    game_output_api["process_invocations"] = 4
    game_output_api["machine_execution_invocations"] = 8
    game_output_api["game_producer_build_invocations"] = 0
    game_output_api["execution_counts"] = {
        "ctest_retired": {name: game_output_api["cases"][name]["retired"]
                          for name in sorted(GAME_OUTPUT_CASES)},
        "standalone_asserted_retired": {flag: game_output_controls[flag]["asserted_retired"]
                                         for flag in sorted(GAME_OUTPUT_CONTROL_MARKERS)},
    }
    anarch_problem = anarch_lane_problems(anarch_checks, sanitizers)
    if anarch_problem:
        raise ValueError(anarch_problem)
    # The planted-mutant campaigns run outside ctest and serial (never under -j); a timeout is never a detection.
    # Each landed campaign is validated against its own required set and written under its own receipt key.
    if campaigns:
        lane, skipped_campaigns = lane_campaigns(si, sanitizers)
        si_campaigns = run_si_campaigns(build, lane, si_case_names(si), observed=observed_cases)
        validate_lane_campaign_results(si_campaigns, sanitizers)
        if not sanitizers:
            # run_si_campaigns only compares with the list it was given. The native lane owes the whole table.
            validate_si_campaign_results(si, si_campaigns)
    else:
        si_campaigns, skipped_campaigns = {}, campaigns_skipped(si, sanitizers)
    adapter =adapter_stage(build) if "46c" in landed and not sanitizers else None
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
        problems = (producer_name_problems(producer["sources"], producer["artifacts"], pinned_producer_names())
                    + producer_digest_problems(producer, build))
        if problems:
            raise ValueError("; ".join(problems))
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
               "si_inventories": si_inventories,
               "game_admission": game_admission,
               "game_replay": game_replay,
               "game_dol_startup": game_dol_startup,
               "game_output_api": game_output_api,
               "game_producer_build_invocations": 0, "game_execution_invocations": 12}
    if history is not None:
        receipt["oracle_history"] = history
        receipt["audio_hooks"] = audio_hooks
    if gx_on:
        receipt["game_gx_api"] = gx_native
    if cpu_history is not None:
        receipt["cpu_oracle_history"] = cpu_history
        receipt["cpu_oracle_self_test"] = {"status": "SKIPPED", "reason": "separate-ci-step"}
    if adapter is not None:
        receipt["adapter_compile"] = adapter
    receipt.update(skipped_campaigns)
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


# ---- Phase 46 gate wiring (QUAL-01): cpu.h rosters, oracle history, adapter compile stage, CI workflow ------------------

CPU_HISTORY_LINE = re.compile(r"CPU_ORACLE_PASS mode=check-history status=([a-z_]+)(?: [a-z_]+=[0-9a-z_]+)*")
ADAPTER_HEADER_SHA256 = "bd3398d29c3763d18617087020ff56b5450a48a63123403a4b674f8e79947acb"
ADAPTER_HEADER_URL = ("https://raw.githubusercontent.com/libretro/RetroArch/69a4f0ea1e8aaf442ae4858f2e7f2b31a1776576/"
                      "libretro-common/include/libretro.h")
ADAPTER_PIN_FILE = "libretro/CMakeLists.txt"
ADAPTER_REASONS = ("host-not-linux-x86_64", "libretro-header-absent")
ADAPTER_LINE = re.compile(r"ADAPTER_COMPILE status=(PASS|SKIPPED)(?: reason=(host-not-linux-x86_64|libretro-header-absent))?")
CPU_WORKFLOW_FRAGMENTS = (
    "fetch-depth: 0", "persist-credentials: false", "GAMECUBICLE_REQUIRE_ADAPTER", "GAMECUBICLE_LIBRETRO_HEADER",
    ADAPTER_HEADER_URL, ADAPTER_HEADER_SHA256, "sha256sum -c", "name: CPU oracle checker self-test",
    "python3 -I tools/cpu_oracle_check.py --self-test", 'PYTHONUNBUFFERED: "1"',
    # One fragment per lane: a shared substring would not notice one lane losing its timing line.
    "python3 -I tools/stage_timings.py build\n", "python3 -I tools/stage_timings.py build-sanitizers\n",
    # The adapter lane's field-time steps. The Anarch one is pinned with its condition: it runs on dispatch only.
    "python3 -I tools/field_time.py --self-test", "python3 -I tools/field_time.py --require-host linux-x86_64",
    "if: github.event_name == 'workflow_dispatch'\n        run: |\n          started=$(date +%s)\n"
    "          python3 -I tools/field_time.py --workload anarch --require-host linux-x86_64\n",
    "GATE_STAGE name=adapter_compile ",
    # The gate lanes leave the campaigns out and the mutants job runs them: a lost or commented-out command is reported.
    "        run: python3 tools/check.py --build-dir build --campaigns skip\n",
    "        run: python3 tools/check.py --build-dir build-sanitizers --sanitizers --campaigns skip\n",
    "        run: python3 tools/check.py --build-dir build --campaigns only\n",
    "        run: python3 tools/check.py --build-dir build-sanitizers --sanitizers --campaigns only\n",
    # The release asset controls run on every change, not only when a release is built.
    "        run: python3 -I tools/release_assets.py --self-test\n",
    # The adapter lane's Anarch proof: core build, colour table, callback replay, RetroArch run and its control. Each
    # command keeps its indent and line end, so a commented-out or extended command does not match.
    '          python3 tools/deck_build.py --libretro-header "$RUNNER_TEMP/libretro-api/libretro.h" '
    '--output "$RUNNER_TEMP/anarch-core" >/dev/null\n',
    "          python3 tools/anarch_xrgb.py --self-test\n          python3 tools/anarch_xrgb.py --check\n",
    '          LD_LIBRARY_PATH="$RUNNER_TEMP/anarch-core" "$RUNNER_TEMP/anarch-core/libretro_smoke" --anarch \\\n'
    "            fixtures/anarch/anarch.dol fixtures/anarch/xrgb.tsv fixtures/vector-relay/game.dol\n",
    # The replay's own control: a wrong tape must fail at the planted row, with status 1.
    '          status=0\n          LD_LIBRARY_PATH="$RUNNER_TEMP/anarch-core" "$RUNNER_TEMP/anarch-core/libretro_smoke" '
    '--anarch-wrong-tape \\\n'
    "            fixtures/anarch/anarch.dol fixtures/anarch/xrgb.tsv fixtures/vector-relay/game.dol \\\n"
    '            2>"$RUNNER_TEMP/anarch-wrong-tape.log" || status=$?\n'
    '          cat "$RUNNER_TEMP/anarch-wrong-tape.log"\n'
    '          test "$status" -eq 1\n'
    "          grep -q 'anarch_digest segment=coverage row=87 ' \"$RUNNER_TEMP/anarch-wrong-tape.log\"\n",
    '          python3 tools/anarch_retroarch.py --core "$RUNNER_TEMP/anarch-core/gamecubicle_libretro.so" \\\n'
    '            --work "$RUNNER_TEMP/anarch-retroarch"\n',
    '          status=0\n          python3 tools/anarch_retroarch.py --core '
    '"$RUNNER_TEMP/anarch-core/gamecubicle_libretro.so" \\\n'
    '            --work "$RUNNER_TEMP/anarch-retroarch-wrong" --wrong-input || status=$?\n'
    '          test "$status" -eq 42\n')


def cpu_roster_problems(rosters):
    # Every roster that names src/machine.c must also name src/cpu.h: an edit to the CPU header must fail the gate.
    return ["roster without src/cpu.h: " + name for name, roster in rosters.items()
            if "src/machine.c" in roster and "src/cpu.h" not in roster]


def cpu_rosters():
    rosters = {"GAME_GX_SOURCES": GAME_GX_SOURCES, "PRODUCER_SOURCES": PRODUCER_SOURCES}
    rosters.update({"stage " + stage["id"]: stage["sources"] for stage in SI_STAGES})
    return rosters


def cpu_roster_controls():
    c = ControlCounter("cpu roster")
    c.expect("every roster that names src/machine.c names src/cpu.h", cpu_roster_problems(cpu_rosters()) == [])
    c.expect("rosters are not vacuous", sum("src/machine.c" in r for r in cpu_rosters().values()) >= 4)
    for name, roster in cpu_rosters().items():
        if "src/cpu.h" in roster:
            damaged = dict(cpu_rosters())
            damaged[name] = tuple(item for item in roster if item != "src/cpu.h")
            c.expect("removal from %s is reported" % name,
                     cpu_roster_problems(damaged) == ["roster without src/cpu.h: " + name])
    stage = next(row for row in SI_STAGES if row["id"] == "28g")
    c.expect("game output stage validator accepts the real row", game_output_stage_valid(stage))
    c.expect("game output stage validator refuses a row without src/cpu.h", not game_output_stage_valid(
        dict(stage, sources=tuple(item for item in stage["sources"] if item != "src/cpu.h"))))
    return c.checks


def cpu_history_required(environ):
    return environ.get("GAMECUBICLE_REQUIRE_HISTORY") == "1" or environ.get("GITHUB_ACTIONS") == "true"


def cpu_history_result(result, mode, required):
    # The only pass is status=oracle_before_core_verified on a full checkout. A lane without full history is a named,
    # visible gap (never a pass), and a failure where history is required. The checker itself exits 0 when history is
    # unavailable, so its exit status alone is never read as a pass.
    if mode != "full":
        if required:
            raise ValueError("CPU oracle history is required but unavailable: " + mode)
        return {"status": "history_unavailable", "reason": mode}
    lines = result.stdout.splitlines() if isinstance(result.stdout, str) else []
    match = CPU_HISTORY_LINE.fullmatch(lines[0]) if len(lines) == 1 else None
    if result.returncode != 0 or (result.stderr or "").strip() or match is None:
        raise ValueError("CPU oracle history check did not pass")
    if match[1] != CPU_HISTORY_VERIFIED:
        raise ValueError("CPU oracle history status is not " + CPU_HISTORY_VERIFIED + ": " + match[1])
    return {"status": match[1], "reason": None}


def cpu_oracle_history(root=ROOT, environ=None):
    environ = os.environ if environ is None else environ
    root = Path(root).resolve()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0", LC_ALL="C")
    mode = history_checkout(root, env)
    result = None
    if mode == "full":
        result = run_process([sys.executable, "-I", root / CPU_ORACLE_SCRIPT, "--check-history"], env=env,
                             separate_stderr=True)
    report = cpu_history_result(result, mode, cpu_history_required(environ))
    print("CPU_ORACLE_HISTORY status=%s%s" % (report["status"], " reason=" + report["reason"] if report["reason"] else ""))
    return report


def cpu_history_controls():
    c = ControlCounter("cpu history")
    good = si_completed(0, "", "CPU_ORACLE_PASS mode=check-history status=oracle_before_core_verified amendments=2 pinned=12\n")
    c.expect("verified status on a full checkout", cpu_history_result(good, "full", True)["status"] == CPU_HISTORY_VERIFIED)
    unavailable = si_completed(0, "", "CPU_ORACLE_PASS mode=check-history status=history_unavailable reason=shallow\n")
    c.expect_error("unavailable status on a full checkout", lambda: cpu_history_result(unavailable, "full", False),
                   "CPU oracle history status is not oracle_before_core_verified: history_unavailable")
    c.expect_error("other status", lambda: cpu_history_result(si_completed(
        0, "", "CPU_ORACLE_PASS mode=check-history status=oracle_after_core\n"), "full", False),
        "CPU oracle history status is not oracle_before_core_verified: oracle_after_core")
    for label, result in (("nonzero exit", si_completed(1, "", good.stdout)), ("stderr", si_completed(0, "warn", good.stdout)),
                          ("no status", si_completed(0, "", "CPU_ORACLE_PASS mode=check-history\n")),
                          ("two lines", si_completed(0, "", good.stdout + good.stdout)), ("empty", si_completed(0, "", ""))):
        c.expect_error(label, lambda: cpu_history_result(result, "full", False), "CPU oracle history check did not pass")
    gap = cpu_history_result(None, "shallow", False)
    c.expect("a shallow lane is a named gap, not a pass", gap == {"status": "history_unavailable", "reason": "shallow"})
    c.expect_error("a shallow lane where history is required", lambda: cpu_history_result(None, "shallow", True),
                   "CPU oracle history is required but unavailable: shallow")
    c.expect("required on CI", cpu_history_required({"GITHUB_ACTIONS": "true"}) and cpu_history_required(
        {"GAMECUBICLE_REQUIRE_HISTORY": "1"}) and not cpu_history_required({}))
    return c.checks


def adapter_decision(environ, system, machine, read_header):
    # ("RUN", header path) or ("SKIPPED", reason). A skip is a named gap; with GAMECUBICLE_REQUIRE_ADAPTER=1 (the CI Linux
    # lane) anything but a compile is a failure. A header whose digest differs from the pin is always a failure.
    required = environ.get("GAMECUBICLE_REQUIRE_ADAPTER") == "1"
    header = environ.get("GAMECUBICLE_LIBRETRO_HEADER")
    if system != "Linux" or machine not in ("x86_64", "amd64"):
        decision = ("SKIPPED", "host-not-linux-x86_64")
    elif not header or not Path(header).is_file():
        decision = ("SKIPPED", "libretro-header-absent")
    else:
        if digest(read_header(Path(header))) != ADAPTER_HEADER_SHA256:
            raise ValueError("libretro.h differs from the reviewed libretro API pin")
        decision = ("RUN", header)
    if required and decision[0] != "RUN":
        raise ValueError("adapter compile is required but skipped: " + decision[1])
    return decision


def adapter_stage(build, environ=None):
    environ = os.environ if environ is None else environ
    kind, detail = adapter_decision(environ, platform.system(), platform.machine(),
                                    lambda path: path.read_bytes())
    if kind == "SKIPPED":
        print("ADAPTER_COMPILE status=SKIPPED reason=" + detail)
        return {"status": "SKIPPED", "reason": detail}
    output = build / "adapter-candidate"
    if output.exists():
        shutil.rmtree(output)
    result = run_process([sys.executable, ROOT / "tools/deck_build.py", "--libretro-header", detail, "--output", output],
                         timeout=900, separate_stderr=True)
    if result.returncode:
        raise ValueError("adapter compile failed: " + (result.stderr or result.stdout).strip()[-300:])
    record = strict_json(result.stdout)
    if (type(record) is not dict or record.get("libretro_header", {}).get("sha256") != ADAPTER_HEADER_SHA256
            or "core" not in record or "abi" not in record):
        raise ValueError("adapter compile record malformed")
    print("ADAPTER_COMPILE status=PASS")
    return {"status": "PASS", "reason": None}


def adapter_controls():
    c = ControlCounter("adapter")
    good = b"pinned"
    with tempfile.TemporaryDirectory(prefix="gamecubicle-adapter-controls-") as directory:
        header = Path(directory) / "libretro.h"
        header.write_bytes(good)
        reader = lambda path: path.read_bytes()
        global ADAPTER_HEADER_SHA256
        saved = ADAPTER_HEADER_SHA256
        ADAPTER_HEADER_SHA256 = digest(good)
        try:
            env = {"GAMECUBICLE_LIBRETRO_HEADER": str(header)}
            c.expect("linux x86-64 with the pinned header runs", adapter_decision(env, "Linux", "x86_64", reader) == ("RUN", str(header)))
            c.expect("macOS is a named skip", adapter_decision(env, "Darwin", "arm64", reader) == ("SKIPPED", "host-not-linux-x86_64"))
            c.expect("linux arm64 is a named skip", adapter_decision(env, "Linux", "aarch64", reader) == ("SKIPPED", "host-not-linux-x86_64"))
            c.expect("absent header is a named skip", adapter_decision({}, "Linux", "x86_64", reader) == ("SKIPPED", "libretro-header-absent"))
            c.expect("missing header file is a named skip", adapter_decision(
                {"GAMECUBICLE_LIBRETRO_HEADER": str(header) + ".none"}, "Linux", "x86_64", reader) == ("SKIPPED", "libretro-header-absent"))
            required = dict(env, GAMECUBICLE_REQUIRE_ADAPTER="1")
            c.expect("required and compiled passes", adapter_decision(required, "Linux", "x86_64", reader)[0] == "RUN")
            c.expect_error("required on a non-linux host", lambda: adapter_decision(required, "Darwin", "arm64", reader),
                           "adapter compile is required but skipped: host-not-linux-x86_64")
            c.expect_error("required without a header", lambda: adapter_decision(
                {"GAMECUBICLE_REQUIRE_ADAPTER": "1"}, "Linux", "x86_64", reader),
                "adapter compile is required but skipped: libretro-header-absent")
            c.expect_error("wrong header digest", lambda: adapter_decision(env, "Linux", "x86_64", lambda path: b"other"),
                           "libretro.h differs from the reviewed libretro API pin")
            c.expect_error("wrong header digest, skip not required", lambda: adapter_decision(
                dict(env, GAMECUBICLE_REQUIRE_ADAPTER="0"), "Linux", "x86_64", lambda path: b"other"),
                "libretro.h differs from the reviewed libretro API pin")
        finally:
            ADAPTER_HEADER_SHA256 = saved
    pin = re.search(r'if\(NOT header_sha STREQUAL "([0-9a-f]{64})"\)', (ROOT / ADAPTER_PIN_FILE).read_text(encoding="utf-8"))
    c.expect("the gate pin equals the adapter build pin", pin is not None and pin[1] == ADAPTER_HEADER_SHA256)
    for line in ("ADAPTER_COMPILE status=PASS", "ADAPTER_COMPILE status=SKIPPED reason=host-not-linux-x86_64",
                 "ADAPTER_COMPILE status=SKIPPED reason=libretro-header-absent"):
        c.expect("named line " + line, ADAPTER_LINE.fullmatch(line) is not None)
    c.expect("an unnamed skip reason is refused", ADAPTER_LINE.fullmatch("ADAPTER_COMPILE status=SKIPPED reason=other") is None)
    return c.checks


def workflow_problems(text):
    problems = ["workflow lacks: " + fragment for fragment in CPU_WORKFLOW_FRAGMENTS if fragment not in text]
    if re.search(r"(?m)^\s*-\s*uses:\s*actions/checkout@(?![0-9a-f]{40}\b)", text):
        problems.append("workflow checkout is not pinned by commit")
    # The mutants job is the only place the campaigns run, so no part of it may be skipped or allowed to fail.
    block = re.search(r"(?ms)^  mutants:\n(.*?)(?=^  [^\s#]|\Z)", text)
    if block is None:
        problems.append("workflow lacks the mutants job")
    elif re.search(r"(?m)^\s*(- )?(if|continue-on-error)\s*:", block[1]):
        problems.append("mutants job carries if or continue-on-error")
    return problems


ROLLUP_FRAGMENTS = ("name: ci-ok", "if: always()", "needs: [native, sanitizers, adapter, mutants]",
                    'test "$NATIVE" = success', 'test "$SANITIZERS" = success', 'test "$ADAPTER" = success',
                    "MUTANTS: ${{ needs.mutants.result }}", 'test "$MUTANTS" = success')


def rollup_problems(text):
    # The only required check must fail closed: a skipped or cancelled lane is not a pass.
    return ["CI rollup lacks: " + fragment for fragment in ROLLUP_FRAGMENTS if fragment not in text]


# The publish job's guards, pinned as whole steps: a changed or added line inside one is reported.
RELEASE_CI_STEP = """\
      - name: Require a green main push run for this exact commit
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          # A dispatch runs from main; the commit under release is the checked-out tag. Only the push run on main counts:
          # a pull-request or hand-started run at the same commit does not show that main was green there.
          SHA="$(git rev-parse HEAD)"
          count="$(gh run list --workflow check.yml --commit "$SHA" --event push --branch main --status success \\
            --limit 20 --json conclusion,event,headBranch,headSha \\
            --jq "[.[] | select(.headSha == \\"$SHA\\" and .conclusion == \\"success\\"
              and .event == \\"push\\" and .headBranch == \\"main\\")] | length")"
          test "$count" -ge 1 || { echo "no successful push run of check.yml on main at $SHA"; exit 1; }

"""
RELEASE_REFUSE_STEP = """\
      - name: Refuse an existing release or draft, or a moved tag
        env:
          GH_TOKEN: ${{ github.token }}
          BUILT: ${{ needs.build.outputs.sha }}
        run: |
          # A draft counts: a second one could be created for the same tag, and download and publish go by tag name.
          # The list is read into a variable first, so a failed lookup stops the job instead of reading as "none".
          names="$(gh release list --limit 1000 --json tagName --jq '.[].tagName')"
          if grep -Fxq -- "$RELEASE_TAG" <<<"$names"; then
            echo "a release or draft for $RELEASE_TAG exists"; exit 1
          fi
          # The assets were built from BUILT. The tag is read from the remote: the local ref only shows what this job
          # checked out, so it cannot show a tag that was moved since.
          test "$(git rev-parse HEAD)" = "$BUILT" || { echo "this checkout is not the built commit"; exit 1; }
          remote="$(git ls-remote origin "refs/tags/$RELEASE_TAG^{}")"
          test "${remote%%[[:space:]]*}" = "$BUILT" || { echo "no annotated tag $RELEASE_TAG of $BUILT on origin"; exit 1; }

"""


RELEASE_FRAGMENTS = (
    RELEASE_CI_STEP,
    RELEASE_REFUSE_STEP,
    'gh release create "$RELEASE_TAG" --verify-tag ',
    "--draft", "sha256sum -c SHA256SUMS", "gh release download", "contents: write", "gh release edit",
    'test "$RELEASE_TAG" = "v$(cat VERSION)"',
    # The asset set: assembled, checked again before publication and both downloads compared with it, and the released
    # image played on the packaged core. Each command keeps its indent and line end, so a commented-out one is missed.
    "          python3 -I tools/release_assets.py assemble build/release/assets\n",
    "        run: python3 -I tools/release_assets.py verify release\n",
    "          python3 -I tools/release_assets.py compare release verify\n",
    "          python3 -I tools/release_assets.py compare release public\n",
    "--anarch build/release/assets/anarch.dol",
    # A release dispatch without a tag stops before the build, and a rehearsal never reaches the publish job.
    "        if: ${{ github.event_name == 'workflow_dispatch' && !inputs.rehearse }}\n        env:\n"
    '          INPUT_TAG: ${{ inputs.tag }}\n        run: test -n "$INPUT_TAG"\n',
    "  publish:\n    needs: build\n    if: ${{ !inputs.rehearse }}\n")


def release_problems(text):
    problems = ["release workflow lacks: " + fragment for fragment in RELEASE_FRAGMENTS if fragment not in text]
    if "--clobber" in text:
        problems.append("release workflow replaces a published asset")
    if "*.dol" in text:
        problems.append("release workflow takes DOLs by glob")
    return problems


def ci_workflow_controls():
    c = ControlCounter("CI workflow")
    text = (ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8")
    problems = workflow_problems(text)
    c.expect("the workflow has no problem: " + "; ".join(problems), not problems)
    for fragment in CPU_WORKFLOW_FRAGMENTS:
        c.expect("removing a fragment is reported: " + fragment, workflow_problems(text.replace(fragment, "")) ==
                 ["workflow lacks: " + fragment])
    c.expect("an unpinned checkout is reported", workflow_problems(text.replace(
        "actions/checkout@", "actions/checkout@v7 #", 1)) != [])
    for label, anchor, indent in (("a mutants step", "      - name: Mutant campaigns, native build\n", "        "),
                                  ("the mutants job", "  mutants:\n", "    ")):
        for line in ("if: false", "continue-on-error: true"):
            c.expect("%s on %s is reported" % (line, label), workflow_problems(text.replace(
                anchor, anchor + indent + line + "\n")) == ["mutants job carries if or continue-on-error"])
    c.expect("a lost mutants job is reported",
             "workflow lacks the mutants job" in workflow_problems(text.replace("\n  mutants:\n", "\n  other:\n")))
    c.expect("the CI rollup is fail-closed", rollup_problems(text) == [])
    for fragment in ROLLUP_FRAGMENTS:
        c.expect("removing a rollup fragment is reported: " + fragment,
                 rollup_problems(text.replace(fragment, "")) == ["CI rollup lacks: " + fragment])
    release = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    c.expect("the release workflow is draft-and-verify", release_problems(release) == [])
    for fragment in RELEASE_FRAGMENTS:
        c.expect("removing a release fragment is reported: " + fragment,
                 release_problems(release.replace(fragment, "")) == ["release workflow lacks: " + fragment])
    c.expect("an asset clobber is reported", release_problems(release + "\n--clobber\n") != [])
    c.expect("a DOL glob is reported", release_problems(release + "\nrelease/*.dol\n") ==
             ["release workflow takes DOLs by glob"])
    return c.checks


def cpu_wiring_controls():
    return cpu_roster_controls() + cpu_history_controls() + adapter_controls() + ci_workflow_controls()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, default=ROOT / "build")
    parser.add_argument("--sanitizers", action="store_true", help="require actual ASan+UBSan qualification")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--generate", action="store_true")
    group.add_argument("--check-generation", action="store_true")
    group.add_argument("--check-provenance", action="store_true")
    group.add_argument("--check-docs", action="store_true")
    group.add_argument("--preflight", action="store_true", help="fast path and mutation-anchor check, no build")
    group.add_argument("--stage-controls", action="store_true", help="pure stage-table controls, no build")
    group.add_argument("--admit", action="store_true", help="explicitly record current original fixture admission; never part of verification")
    parser.add_argument("--preflight-probe", action="append", default=[], metavar="PATH", help="add one path to the preflight set")
    parser.add_argument("--campaigns", choices=("run", "skip", "only"), default="run",
                        help="run the mutant campaigns with the gate, leave them out, or run them alone")
    args = parser.parse_args()
    if args.campaigns != "run" and any((args.generate, args.check_generation, args.check_provenance, args.check_docs,
                                        args.preflight, args.stage_controls, args.admit)):
        parser.error("--campaigns skip and only go with no other mode")
    build = args.build_dir.resolve()
    if args.preflight:
        preflight(extra=args.preflight_probe)
        print("PASS: exact local-only DOL admission (20 entries); Super Methane image remains separately blocked")
        print("PASS: preflight")
    elif args.stage_controls:
        mutation_anchor_controls()
        si_stage_controls(); si_stage_row_controls(); si_receipt_key_controls(); si_campaign_controls()
        cpu_wiring_controls()
        producer_name_controls(); lane_campaign_controls(); current_profile_controls(); timeout_scale_controls()
        campaign_mode_controls()
        game_replay_receipt_controls()
        game_output_api_receipt_controls()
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
    elif args.campaigns == "only":
        campaigns_only(build, args.sanitizers)
    else:
        canonical(build, args.sanitizers, args.campaigns == "run")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired, ET.ParseError) as exc:
        print("FAIL: " + str(exc), file=sys.stderr)
        sys.exit(1)
