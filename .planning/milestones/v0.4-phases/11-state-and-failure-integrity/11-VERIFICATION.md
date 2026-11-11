---
phase: 11-state-and-failure-integrity
verified: 2026-11-11T02:26:30Z
status: passed
score: 4/4 must-haves verified
covered_files:
  - .planning/milestones/v0.4-phases/11-state-and-failure-integrity/11-01-PLAN.md
  - .planning/milestones/v0.4-phases/11-state-and-failure-integrity/11-01-SUMMARY.md
  - CMakeLists.txt
  - build-sanitizers/CMakeCache.txt
  - build-sanitizers/CMakeFiles/surface_api.dir/link.txt
  - build-sanitizers/check-report.json
  - build-sanitizers/compile_commands.json
  - build-sanitizers/ctest-results.xml
  - build-sanitizers/surface-api-report.json
  - build-sanitizers/surface-controls-report.json
  - build-sanitizers/surface-proof.json
  - build-sanitizers/surface_api
  - build/check-report.json
  - build/ctest-results.xml
  - build/libgamecubicle.a
  - build/package-proof.json
  - build/producer-evidence.json
  - build/surface-api-report.json
  - build/surface-controls-report.json
  - build/surface-proof.json
  - build/surface_api
  - fixtures/original-sum.json
  - fixtures/surface/admission.json
  - fixtures/surface/fixture.elf
  - fixtures/surface/oracle.json
  - src/machine.c
  - tests/surface_api.c
  - tests/surface_controls.py
  - tools/build_surface.py
  - tools/check.py
  - tools/package_check.py
covered_digest: "v4:sha256:dfb5e0bec9646060041cd978977d19998f0bfac9cd1debc4c0006e24d08e452b"
behavior_unverified: 0
overrides_applied: 0
decision_coverage: { honored: 0, total: 0, not_honored: [] }
---

# Phase 11: State and Failure Integrity Verification Report

**Phase Goal:** Native callers can trust software-surface execution, continuation and reset, and receive specific failures without corrupted machine or caller state.
**Verified:** 2026-11-11T02:26:30Z — **Status:** passed
**Re-verification:** No — the earlier passed report had no gaps; this current-tree check replaces its stale fingerprint after shared evidence changes.

## Goal Achievement

### Observable Truths

| # | Truth | Status | Current evidence |
|---|---|---|---|
| 1 | Independent hand-word vectors prove selected instruction operands, aliases and boundaries; unsupported forms preserve faulting state and remain terminal. | ✓ VERIFIED | Current normal and ASan/UBSan reports pass `surface_instruction_edges` (147,800 checks) and refusal cases. Literal vectors cover `rlwinm`, `lwzx`, `mtctr`, `bdnz` and `cmpli`; unsupported encodings require zero retirement, unchanged full state, exact fault PC/word and sticky positive-budget results. |
| 2 | Continuation, reset/replay, copied-content replacement and interleaved instances preserve complete observable state and each machine's future reset image. | ✓ VERIFIED | `surface_state_integrity` passes in both lanes (522,797 checks). The test compares all 24 MiB RAM plus GPR/CR/PC/LR/CTR, profile and capabilities across split/full runs, repeated resets, replacement after caller-buffer clearing, peer operations and terminal faults. |
| 3 | Refused operations and faults preserve live/future state and caller output buffers under normal and actual ASan/UBSan execution. | ✓ VERIFIED | Current named state/refusal tests check out-of-range copies, mapped-end crossings, invalid budgets/replacements, destination sentinels, continuation after refusal and repeated reset after terminal state. Both normal and instrumented CTest inventories pass. |
| 4 | Incorrect pixels, insufficient work, guest faults and changed/missing/stale evidence fail with specific reasons; generic harness failure cannot satisfy a negative. | ✓ VERIFIED | Both current control reports pass all 12 exact control names. The Phase 11 semantic luma/chroma/work/fault, recipe/tool/admission/report drift and copied-tree freshness controls remain present, require exact exit/output reasons, and reject stale/missing evidence. |

**Score:** 4/4 roadmap truths verified (0 present, behavior-unverified).

The prior Phase 11 report passed, but its coverage digest predates later shared checker/report changes. This report rechecks the current source and final v0.4 evidence. Its previous 11-native/10-control counts are not repeated as current claims: the final inventories are 11 native and 12 controls, with original Phase 11 names retained.

### Required Artifacts and Links

| Artifact / connection | Status | Evidence |
|---|---|---|
| `tests/surface_api.c` | ✓ VERIFIED | Eleven exact named native cases, including full-state instruction edge and reset/refusal cases; CMake links the executable to the library containing `src/machine.c`. |
| `tests/surface_controls.py` | ✓ VERIFIED | Twelve exact controls exercise native negatives, strict reports/admission, package freshness and PGM/output receipts; subprocess results require intended reason markers. |
| `tools/build_surface.py` / `tools/check.py` | ✓ VERIFIED | Exact current native/control inventory and report shape are checked before accepting normal or sanitizer evidence. |
| `tools/check.py` → `tools/package_check.py` | ✓ WIRED (manual) | Canonical checking validates source/artifact and JUnit freshness before invoking the normal package proof; sanitizer mode intentionally has no duplicate package manifest. |

The generic key-link checker misses the C API-to-core source boundary because the test names the public API, not `src/machine.c`; the actual CMake library and calls were traced manually. State data comes from the live machine through public inspection and memory-copy APIs; expected instruction outcomes are independent literal hand-word vectors, not emulator-derived snapshots.

### Behavioral Spot-Checks and Requirements

The current final configured normal and actual ASan/UBSan receipts both say `passed`; both JUnit files contain the same eight CTest targets without failure, error or skip. The normal evidence manifest contains 48 sources and 23 artifacts, all matching current digests. It records zero guest-producer invocations, zero package producer builds and exactly two normal consumers. The sanitizer lane confirms instrumented compile and link commands and executes the full native/control suite. No probe script was declared or found.

| Requirement | Status | Evidence |
|---|---|---|
| FB-04 | ✓ Satisfied | Independent operand/alias/boundary vectors and atomic unsupported-form checks pass. |
| FB-05 | ✓ Satisfied | Full-state continuation, ownership, repeated reset and peer isolation pass; legacy targets remain in the same CTest inventories. |
| FB-06 | ✓ Satisfied | Specific semantic and evidence refusals plus current/missing/stale freshness controls pass in both lanes. |

Test-quality and anti-pattern scans found no disabled linked test, circular expected-value generation, unresolved debt marker or placeholder. Decision coverage: no trackable CONTEXT decisions (0/0). Human verification: none; state and refusal outcomes are directly observable and exercised by named tests. **Gaps summary:** none for the selected contract. This does not establish general PowerPC/GameCube hardware accuracy, VI/GX, or physical-device behavior.

---

_Verified: 2026-11-11T02:26:30Z_
_Verifier: the agent (gsd-verifier)_
