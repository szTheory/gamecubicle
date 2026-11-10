---
phase: 02-reliable-bounds-and-refusal-behavior
verified: 2026-11-10T06:36:33Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - .planning/milestones/v0.1-phases/02-reliable-bounds-and-refusal-behavior/02-01-PLAN.md
  - .planning/milestones/v0.1-phases/02-reliable-bounds-and-refusal-behavior/02-01-SUMMARY.md
  - CMakeLists.txt
  - README.md
  - docs/synthetic-profile.md
  - fixtures/original-sum.json
  - include/gamecubicle/gamecubicle.h
  - src/machine.c
  - tests/harness_controls.py
  - tests/native_api.c
  - tools/check.py
covered_digest: "v4:sha256:1e1b27cea784f8d5204da4f331974354236a1b5fd425f1a0810a3bc374302338"
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: passed
  previous_score: 5/5
  gaps_closed: []
  gaps_remaining: []
  regressions: []
decision_coverage:
  honored: 0
  total: 0
  not_honored: []
---

# Phase 2: Reliable bounds and refusal behavior Verification Report

**Phase Goal:** As a native caller, I want to request bounded execution and transactional refusals, so that invalid content and broken harnesses cannot silently corrupt state or report success.
**Verified:** 2026-11-10T06:36:33Z
**Status:** passed
**Re-verification:** Yes — final-source recheck

## User Flow Coverage

User story: “As a native caller, I want to request bounded execution and transactional refusals, so that invalid content and broken harnesses cannot silently corrupt state or report success.”

| Step | Expected | Evidence | Status |
|------|----------|----------|--------|
| Load and run a synthetic guest through the native API | A valid image is owned by the machine; advances report completion or stop at their declared instruction budget. | `src/machine.c:31-57,127-147`; `tests/native_api.c:215-252,300-334`; normal and instrumented canonical lanes passed. | ✓ |
| Submit invalid loads, API arguments, or unsupported capability requirements | The API refuses explicitly and preserves machine state and sentinel outputs; unsupported capabilities do not invoke operations. | `tests/native_api.c:135-152,215-271`; `src/machine.c:53-68,154-157`. | ✓ |
| Run the qualification harness against broken child/report cases | Missing or malformed output, wrong results, child failure, and deadline expiry are rejected with specific checks. | `tests/harness_controls.py:25-96`; `tools/check.py:43-55,198-268,289-310`; both canonical lanes passed. | ✓ |
| Outcome: invalid content and broken harnesses cannot silently corrupt state or report success | Public API postconditions and harness failure discrimination are exercised by the required native and host-control inventories. | The two lane results below; 12 exact native cases and 10 host-control tests were present and passed in each lane. | ✓ |

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Two independently owned machines can be interleaved and reset without changing each other's state or restoring stale data. | ✓ VERIFIED | `tests/native_api.c:273-293` snapshots both machines around advance, load, reset, and destruction; `src/machine.c:5-12` keeps RAM, image, registers, and terminal state per instance. |
| 2 | Capability negotiation reports only implemented synthetic operations and explicitly refuses unavailable or unknown capabilities without performing them. | ✓ VERIFIED | `include/gamecubicle/gamecubicle.h:21-29,60-65`; `src/machine.c:59-68`; `capability_refusal` checks supported/empty masks, unavailable/unknown masks, unchanged state, and output sentinels at `tests/native_api.c:254-271`. |
| 3 | Invalid content and API requests are rejected before mutation, preserving machine state, caller outputs, and the image used by later reset. | ✓ VERIFIED | `valid_image` checks pointer/length bounds and word alignment before `gc_load` copies or resets (`src/machine.c:31-57`); `load_transaction` checks partial, complete, and faulted states, `SIZE_MAX`, misaligned/truncated/oversized inputs, caller-buffer ownership, shorter replacement clearing, and reset restoration (`tests/native_api.c:215-252`). `inspection_edges` checks out-of-range and overflowing reads and unchanged sentinels (`tests/native_api.c:135-152`). |
| 4 | Guest work is bounded, and the external harness deadline rejects and reaps a stuck direct child. | ✓ VERIFIED | The advance loop is capped by `budget` and refuses values above `GC_MAX_BUDGET` (`src/machine.c:127-147`); `budget_edges` exercises a 4096-instruction loop (`tests/native_api.c:96-115`). The real 0.1-second sleeping child is killed and waited; elapsed time and POSIX non-waitability are asserted (`tools/check.py:198-218`; `tests/harness_controls.py:68-75`). |
| 5 | Strict harness controls reject false success, and the full native suite and fixed-seed input campaign execute with ASan+UBSan when requested; unavailable instrumentation fails qualification. | ✓ VERIFIED | `strict_json`, exact report inventory checks, wrong-result validation, and sanitizer compile/link inspection are wired into `canonical` (`tools/check.py:43-55,228-314`). CMake applies ASan+UBSan to core and native targets and fails on unsupported compilers (`CMakeLists.txt:33-40`). `bounded_generated_inputs` executes 256 fixed-seed iterations with at most 32 guest instructions (`tests/native_api.c:300-334`). Both required commands passed below. |

**Score:** 5/5 truths verified (0 present, behavior-unverified)

### Required Artifacts

The installed artifact check passed all 4 declared paths (`all_passed: true`, 4/4). Source and wiring were also inspected directly.

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `include/gamecubicle/gamecubicle.h` | Transactional load and capability contracts | ✓ VERIFIED | Substantive public signatures, ownership/postcondition comments, capability bits, and refusal semantics; used by the native tests and implementation. |
| `tests/native_api.c` | Public API preservation, isolation, and bounded-input evidence | ✓ VERIFIED | 12 named cases and always-on checks; registered and linked to the core through CMake. |
| `tests/harness_controls.py` | Strict parsing and attributable child failure/deadline controls | ✓ VERIFIED | 10 exact controls; imports production helpers from `tools/check.py` and is registered with CTest. |
| `docs/synthetic-profile.md` | Actual qualification, refusal, and edge dispositions | ✓ VERIFIED | Documents the tested API behavior and limits; its required sections are checked by the canonical harness and it is linked from README. |

### Key Link Verification

The installed lexical key-link query did not recognize these target references; manual tracing confirmed all three links:

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `tests/native_api.c` | `src/machine.c` | Public API calls and snapshots | WIRED | CMake builds `src/machine.c` into `gamecubicle`, links `native_api` to `GameCubicle::gamecubicle`, and the test invokes the public functions declared in the shared header (`CMakeLists.txt:5-10,25-30`). |
| `tools/check.py` | `tests/harness_controls.py` | Required canonical inventory | WIRED | `check.py` configures/builds and runs CTest, verifies the exact two-test inventory and `HARNESS_CONTROLS_PASS`; CMake registers the Python control file, which imports `check.py` helpers (`tools/check.py:271-310`; `CMakeLists.txt:31-32`; `tests/harness_controls.py:12-14,89-97`). |
| `tools/check.py` | `CMakeLists.txt` | Sanitizer option and instrumented compile/link/run evidence | WIRED | The script explicitly configures `GAMECUBICLE_SANITIZERS=ON/OFF`, builds, inspects compile and link flags, then runs the complete CTest inventory (`tools/check.py:277-314`). CMake applies flags to the core and native executable (`CMakeLists.txt:33-40`). |

### Data-Flow Trace (Level 4)

This native API phase has no rendered UI or database-backed values. The tested data paths are concrete caller and child-process inputs:

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `tests/native_api.c` | Guest image and machine snapshots | Literal words in `tools/check.py` generate `original_sum_bytes`; tests pass caller buffers into `gc_create`/`gc_load` and read actual RAM/register state. | Yes; the guest executes and observed state is compared with independent arithmetic expectations. | ✓ FLOWING |
| `tools/check.py` | Child output and CTest report | Native executable stdout, child exit/deadline, and CTest XML; strict parsers validate actual outputs and statuses. | Yes; production process output is consumed, with deliberate negative controls. | ✓ FLOWING |

### Behavioral Spot-Checks

Final-source recheck on 2026-11-10 reran both commands below after Phase 3 package changes. Normal and ASan/UBSan lanes exited 0 with CTest 2/2, all 12 native cases and ten host controls.

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Required release/native and host-control evidence remains present and passes. | `python3 tools/check.py --build-dir build` | Exit 0; CTest 2/2. Exact 12-case native inventory, Release/NDEBUG evidence, strict report controls, wrong-result rejection, and 10 host controls passed. | ✓ PASS |
| Complete native suite and bounded campaign execute under actual ASan+UBSan. | `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | Exit 0; CTest 2/2. Compile and link instrumentation was inspected; all 12 native cases and 10 host controls passed. | ✓ PASS |

The instrumented CTest report lists the 12 native cases (`original_sum`, `unsupported_first`, `lifecycle_copy_reset`, `budget_edges`, `split_repeatability`, `inspection_edges`, `arithmetic_branch_edges`, `memory_fault_edges`, `load_transaction`, `capability_refusal`, `machine_isolation`, `bounded_generated_inputs`) and the host-control runner reports `HARNESS_CONTROLS_PASS tests=10`.

### Probe Execution

No executable probe is declared by the plan or summary. `02-EDGE-PROBE.json` is historical input with documented dispositions, not a runnable probe script.

| Probe | Command | Result | Status |
|-------|---------|--------|--------|
| None declared | N/A | No phase probe script to execute. | Not applicable |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| CORE-05 | `02-01-PLAN.md` | Independent machine state and reset | ✓ SATISFIED | `machine_isolation`; see truth 1. |
| CORE-06 | `02-01-PLAN.md` | Explicit supported-capability query and refusal | ✓ SATISFIED | `capability_refusal`; see truth 2. |
| SAFE-01 | `02-01-PLAN.md` | Checked bounds for direct-entry content | ✓ SATISFIED | `valid_image`, `load_transaction`, `inspection_edges`, and 256-input campaign; see truth 3. |
| SAFE-02 | `02-01-PLAN.md` | Transactional postconditions for rejected calls | ✓ SATISFIED | Snapshot/output/reset-image assertions; see truth 3. |
| SAFE-03 | `02-01-PLAN.md` | Bounded guest execution and external deadline | ✓ SATISFIED | 4096-instruction loop and direct-child kill/reap control; see truth 4. |
| TEST-02 | `02-01-PLAN.md` | Harness rejects bad results, malformed reports, and process failures | ✓ SATISFIED | Ten host controls and executed wrong-result control; see truth 5. |
| TEST-03 | `02-01-PLAN.md` | Targeted sanitizer checks at implemented native seams | ✓ SATISFIED | Actual ASan+UBSan compile/link inspection and complete native test execution; see truth 5. |

All seven IDs declared by Phase 2 map to this plan. REQUIREMENTS.md has no additional Phase 2 mappings to report as orphaned.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| None | — | No unreferenced debt markers, disabled tests, empty implementations, or user-visible stub data found in the scoped files. | — | No issue found. |

### Human Verification Required

None. This phase's claims are exercised by its native API and host-control checks; no owner-held content or physical hardware is needed for the scoped outcome. No UAT step is pending.

### Decision Coverage

The installed decision-coverage query returned: “No trackable decisions in CONTEXT.md.” This gate is non-blocking.

### Gaps Summary

No Phase 2 gap remains. This phase verifies bounded calls, refusal and harness behavior; installed/relocated package integration is verified separately by Phase 3. Hardware accuracy, same-instance concurrency, inaccessible-pointer sandboxing, descendant process-tree cleanup, exhaustive fuzzing, hosted CI and other-host qualification remain unclaimed.

---

_Verified: 2026-11-10T05:43:03Z_
_Verifier: the agent (gsd-verifier)_

## Archive relocation check

All covered input bytes were compared by SHA-256 with the saved pre-archive
identities and are unchanged. Only phase artifact paths moved to the milestone
archive. The CLI fingerprint above uses those relocated paths; no behavior verdict
was inferred from a digest refresh. Pre-archive digest: "v4:sha256:914ffedf278ffef8a75673b8dbee4497ad849205293498c8a6621752ae185735".
