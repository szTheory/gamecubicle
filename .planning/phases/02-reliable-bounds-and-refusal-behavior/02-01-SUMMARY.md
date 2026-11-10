---
phase: 02-reliable-bounds-and-refusal-behavior
plan: "01"
subsystem: native-safety
tags: [transactional-load, capabilities, isolation, sanitizers, harness]
requires: [phase-1]
provides: [transactional-refusal, isolated-instances, instrumented-input-campaign]
affects: [phase-3]
requirements-completed: [CORE-05, CORE-06, SAFE-01, SAFE-02, SAFE-03, TEST-02, TEST-03]
key-files:
  created: [tests/harness_controls.py]
  modified: [include/gamecubicle/gamecubicle.h, src/machine.c, tests/native_api.c, tools/check.py, CMakeLists.txt, fixtures/original-sum.json, README.md, docs/synthetic-profile.md]
metrics:
  tasks_completed: 3
  runtime_dependencies: 0
---

# Phase 2 plan 1 — Transactional refusal qualification

## Delivered behavior

Live raw-image load validates before mutation, copies content and resets the same
synthetic profile. Refused loads preserve public state, sticky completion/fault
and the original retained image used by reset. Tests interleave two machines,
including destruction/reset/load/refusal of one while the other continues.
Capabilities expose only implemented synthetic entry, bounded advance and
inspection; unavailable/unknown requirements explicitly refuse without devices.

The canonical harness strictly parses evidence, rejects ambiguity and false
success, and exercises actual child exit/missing-output/process/deadline behavior.
A fixed-seed 256-input native campaign runs with at most 32 instructions per
advance. The complete suite passed both normal and actual ASan+UBSan execution.

## Task commits and executed evidence

| Task | Commit | Evidence |
|------|--------|----------|
| 1 RED | c1f2650 | New public cases failed expected live-load and supported-capability assertions against temporary stubs; old cases remained green |
| 1 GREEN | 042dd13 | Canonical Release/NDEBUG run passed load_transaction, capability_refusal, machine_isolation and all eight prior cases |
| 2 | 22ceb50 | Normal and instrumented canonical commands passed twelve native cases, ten required host controls and all existing controls |
| 3 | 45a7025 | Both lanes and whitespace check passed after public contract/limits updates |

Commands run from checkout root:

```sh
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
git diff --check
```

Actual compile commands and native executable link command contain ASan+UBSan
flags with nonrecovering undefined-behavior handling. Actual instrumented guests
and generated inputs completed without sanitizer findings on macOS arm64,
Apple Clang 21.0.0, CMake/CTest 4.4.3 and Python 3.9.6. No other host or CMake-floor
qualification is implied. Each CTest lane took about half a second locally;
this is not a hosted CI or emulated-throughput measurement.

Original guest bytes, expected result/oracle and rights scope remained unchanged.
Explicit reviewed re-admission updated only the source digest after script edits;
verification never calls admission or repairs stored data.

## Review notes and deviations

- First public API extension has observed RED→GREEN evidence. Host-control
  regressions were added with their helper refactor; no separate RED claim is
  made for that task. TDD mode remains off; no evidence is fabricated.
- Strict type/value comparison now rejects boolean admission schema values as
  well as contradictory metadata, preserving the Phase 1 review remedy.
- Instrumentation link-command inspection currently supports the tested
  Makefiles generator. Missing inspection fails qualification explicitly.
- Same-machine concurrency, inaccessible native pointers, descendant process
  trees, async interruption recovery and exhaustive fuzzing remain unqualified.
  Timeout evidence proves kill/reap of the attributable direct host-double child.
- No new hardware/device/boot, package installation, remote, paid service,
  protected content, license or publication scope was added.

## Regression evidence

All eight Phase 1 native cases and its original semantic/provenance/control
checks remain required and passed in both lanes. Changed source will stale the
older verification fingerprint; final milestone verification must refresh prior
reports against the final code rather than blindly rewriting their digests.

## Self-Check: PASSED

All planned artifacts exist, task commits are on this branch and both canonical
lanes passed after the last source/document changes. Independent code review and
goal verification remain before requirement/phase completion promotion.
