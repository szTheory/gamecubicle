---
phase: 01-original-guest-through-the-native-api
plan: "01"
subsystem: native-core
tags: [c17, powerpc, synthetic, native-api, deterministic]
requires: []
provides: [bounded-integer-machine, original-fixture, canonical-check]
affects: [phase-2, phase-3]
requirements-completed: [GUEST-01, GUEST-02, GUEST-03, GUEST-04, CORE-01, CORE-02, CORE-03, CORE-04, PKG-03, FIT-01, TEST-01]
key-files:
  created: [CMakeLists.txt, include/gamecubicle/gamecubicle.h, src/machine.c, tests/native_api.c, tools/check.py, fixtures/original-sum.json, docs/synthetic-profile.md, docs/libfuturo-fit.md, README.md]
  modified: []
metrics:
  tasks_completed: 3
  runtime_dependencies: 0
---

# Phase 1 plan 1 — Native integer diagnostic

## Delivered behavior

The public C caller executes the original 13-word guest and observes mailbox
words 15/15, final PC 0x10034, exactly 28 retired instructions, expected GPRs and
CR, and the skipped decoy. A single-threaded strict C17 interpreter owns copied
content, RAM and registers. Budget, completion, unsupported/data/fetch faults,
reset and side-effect-free inspection have explicit contracts and tests.

The original generator, admission record with real digests, independent
arithmetic/path oracle, profile and LibFuturo assessment are public and
self-contained. No external contract was adopted and no device behavior is claimed.

## Task commits

| Task | Commit | Evidence |
|------|--------|----------|
| Tracer RED | 9f8fbb3 | Release caller failed expected completion/unsupported assertions against the temporary scaffold; NDEBUG checks remained active |
| 1 — runnable guest | dffda42 | Canonical check passed original result, unsupported encoding, input basics, inventory and wrong-result controls |
| 2 — contract edges | 08a3cc8 | Expanded public tests passed ownership/reset, budgets, splits, inspectors, signed/branch and memory/fetch edges |
| 3 — provenance/limits | 2b6d175 | Canonical check, generation/provenance/doc modes and public-path scan passed |

## Verification executed

- `python3 tools/check.py --build-dir build`: passed after every task. Named
  C evidence cases are original_sum, unsupported_first, lifecycle_copy_reset,
  budget_edges, split_repeatability, inspection_edges, arithmetic_branch_edges
  and memory_fault_edges. All have executed always-on checks under NDEBUG.
- `--check-generation`, `--check-provenance`, `--check-docs`: passed. Read-only
  checks never rewrite admitted hashes or repair prior generated artifacts.
- Harness controls reject deliberately wrong expected results with the exact
  marker/exit, empty/missing/skipped/duplicate evidence, disabled checks, missing
  generated output and malformed provenance. Reordered unique names remain valid.
- `git diff --check`: passed; new public docs/admission contain no personal
  absolute paths. Internal review still needs to assess prose truth and source quality.

The local compiler was Apple Clang 21.0.0, CMake/CTest 4.4.3, Python 3.9.6 on
macOS arm64. One canonical CTest pass took about 0.2 seconds once built; this is
local harness time, not emulator throughput or hosted CI critical-path evidence.
No other host, floor-version build, hardware, hosted CI or installed consumer ran.

## Deviations and decisions

- Used the installed inline execution route with a three-task threshold and
  sequential checkout execution. There is one plan with shared files; extra
  executor/worktree overhead offers no independent parallel work here.
- The researcher saved its outputs after interruption; the orchestrator recovered
  and checked them rather than restarting the full research. The remaining BO
  assumption was checked against the Motorola manual's tables and indexed IBM
  documentation. Public-path leaks in the research were corrected before commit.
- Task 2 added contract tests before considering further source changes. Existing
  implementation already satisfied them, so no artificial failing run or new
  production change was introduced. Only the tracer has a real RED→GREEN claim.
- Documentation checks validate structured admission and section inventories,
  not the truth of prose. Independent internal review is still required before
  phase acceptance. No owner UAT or perception test is needed for scoped claims.

## Remaining limits

Post-review correction: WR-01 was reproduced and fixed in 5efd11e. The harness
now rejects contradictory stable rights/oracle/command metadata and invalid tool
descriptions. Targeted mutation probes and the full canonical check passed. The
public contract separates schema/digest verification from historical truth and
rights review. No implementation-core change or extra scope was required.

The fixed synthetic profile and instruction subset are not a retail GameCube
startup, complete Gekko model, cycle oracle, homebrew loader or game compatibility.
No selected license, publication or redistribution grant exists. Phase 2 expands
hostile/refusal/isolation/deadline/sanitizer qualification; Phase 3 proves installed
and relocated consumption and prepares CI without assuming a remote/provider.
All fifteen planning probe rows have dispositions in the profile; raw probe
classification remains historical, not proof of missing hardware behavior.

## Self-Check: PASSED

All nine planned code/document artifacts exist, production/task commits are on
this branch, and the canonical check passed after the final source change.
Plan implementation is ready for independent code/security review and goal
verification. Requirements are not promoted in REQUIREMENTS.md until that gate.
