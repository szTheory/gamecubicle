---
phase: 11-state-and-failure-integrity
verified: "2026-11-11T00:49:42Z"
status: passed
score: 5/5 must-haves verified
covered_files:
  - .planning/phases/11-state-and-failure-integrity/11-01-PLAN.md
  - .planning/phases/11-state-and-failure-integrity/11-01-SUMMARY.md
  - .planning/phases/11-state-and-failure-integrity/11-REVIEW-DISPOSITION.md
  - .planning/phases/11-state-and-failure-integrity/11-REVIEW.md
  - .planning/phases/11-state-and-failure-integrity/11-SECURITY.md
  - .planning/phases/11-state-and-failure-integrity/11-VALIDATION.md
  - build-sanitizers/check-report.json
  - build-sanitizers/compile_commands.json
  - build-sanitizers/ctest-results.xml
  - build-sanitizers/surface-api-report.json
  - build-sanitizers/surface-controls-report.json
  - build-sanitizers/surface-proof.json
  - build/check-report.json
  - build/ctest-results.xml
  - build/package-proof.json
  - build/producer-evidence.json
  - build/surface-api-report.json
  - build/surface-controls-report.json
  - build/surface-proof.json
  - fixtures/original-sum.json
  - fixtures/surface/admission.json
  - tests/surface_api.c
  - tests/surface_controls.py
  - tools/build_surface.py
  - tools/check.py
  - tools/package_check.py
covered_digest: "v4:sha256:6ce1a00790a099e5ce9ba5414cd7c3c666aa508e0257c869742d1f08e68e0484"
behavior_unverified: 0
overrides_applied: 0
decision_coverage: { honored: 0, total: 0, not_honored: [] }
---

# Phase 11: State and Failure Integrity Verification Report

**Phase Goal:** Native callers can trust software-surface execution, continuation and reset, and receive specific failures without corrupted machine or caller state.  
**Verified:** 2026-11-11T00:49:42Z — **Status:** passed — **Re-verification:** No

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | Hand-word vectors cover accepted operand/alias/boundary behavior; unsupported forms are atomic and sticky. | ✓ VERIFIED | Fresh normal and ASan/UBSan binaries pass `surface_instruction_edges` (147,800 checks), including `rlwinm`, `lwzx`, `mtctr`, `bdnz`, `cmpli`, and repeated full-state refusal checks (`tests/surface_api.c:276-460`). |
| 2 | Split continuation, reset/replay, replacement and interleaved machines preserve full state and owned future images; legacy routes remain intact. | ✓ VERIFIED | Fresh `surface_state_integrity` compares all 24 MiB RAM plus registers/profile/capabilities, caller-buffer changes, paired reset images, peer progress and sticky faults. Both JUnit inventories include eight passing legacy/current targets. |
| 3 | Refusals preserve machine and caller state under normal and actual sanitizers. | ✓ VERIFIED | Out-of-range reads retain sentinel buffers and all machine state; invalid advance/load preserve outputs/state. Both lanes pass; sanitizer compile/link flags, ASan runtime and UBSan references were confirmed. |
| 4 | Semantic and evidence failures emit their intended reasons; timeout/harness errors cannot qualify. | ✓ VERIFIED | Four fresh negative modes in both binaries returned exact code 42, empty stdout and expected marker. Fresh controls passed all 10 rows/110 checks; isolated package stale/missing controls refused before consumer builds and cleared seeded proof. |
| 5 | Exact inventories and current normal/sanitizer evidence are enforced offline, with zero guest producer and two normal consumers. | ✓ VERIFIED | Current normal source/artifact digests (48/23) validate; both receipts and 8-target JUnit reports pass and match 11 native/10 control report copies. Offline receipts show zero guest-producer invocations; normal package proof shows 0 producer and 2 consumer builds. |

**Score:** 5/5 truths verified (0 behavior-unverified).

### Required Artifacts

| Artifact | Status | Evidence |
|---|---|---|
| `tests/surface_api.c` | ✓ Substantive, wired | 11 exact cases; CMake links test to `GameCubicle::gamecubicle`; fresh 690,206 checks pass. |
| `tests/surface_controls.py` | ✓ Substantive, wired | 10 exact bounded controls; fresh 110 checks pass. |
| `tools/build_surface.py` | ✓ Substantive, wired | Enforces exact 11/10 inventories consumed by validators. |
| `tools/check.py` | ✓ Substantive, wired | Validates current evidence, JUnit/report equality and package freshness. |

**Artifacts:** 4/4 plan-declared artifacts verified. `tools/package_check.py` was also inspected and exercised as supplemental evidence.

### Key Links

| Link | Status | Evidence |
|---|---|---|
| `surface_api.c` → `src/machine.c` | ✓ Wired manually | Public API calls flow through CMake's `surface_api` link; core source list includes `src/machine.c`. GSD's direct-reference check missed this boundary. |
| `surface_controls.py` → `surface_api` | ✓ Wired | CTest invokes Python controls; they run the built binary with exact result checks. |
| `check.py` → `package_check.py` | ✓ Wired | Current fingerprint and copied-tree refusals precede normal consumer builds. |

### Data Flow

`gc_read_memory` reads guest-produced RAM from the admitted ELF/hand-word machine; expected bytes are independent literal vectors. No mock/static output feeds the assertions. Dynamic UI data is not applicable.

### Behavioral Spot-Checks

| Check | Result |
|---|---|
| Fresh normal + sanitizer `surface_api` binaries | 11 cases/690,206 checks passed in each. |
| Four exact semantic negatives in both binaries | All expected return codes and stderr markers passed. |
| `python3 tests/surface_controls.py --build-dir build` | 10 controls/110 checks passed. |
| Isolated copied-tree package freshness matrix | Stale/missing cases refused before consumer build; seeded receipt removed. |
| Current receipts/JUnit/reports/fingerprints | Both lanes passed; normal source/artifact hashes and both report copies match. |

No canonical full gate was rerun; fresh targeted checks did not mutate shared build receipts.

### Probe Execution

No phase-declared or conventional `probe-*.sh` was found. Fresh native, control and isolated freshness probes above were run directly.

### Requirements Coverage

| Requirement | Status | Evidence |
|---|---|---|
| FB-04 | ✓ Satisfied | Five-form literal vectors and atomic/sticky refusal checks pass. |
| FB-05 | ✓ Satisfied | Full-state continuation, ownership, reset and isolation tests pass in both lanes; legacy targets pass. |
| FB-06 | ✓ Satisfied | Exact semantic, admission, source/recipe/report and copied-tree failure controls pass. |

No Phase 11 requirements are orphaned. Decision coverage found no trackable CONTEXT decisions (0/0).

### Test Quality and Anti-Patterns

No skipped tests, circular expected-value generation, debt markers, placeholders or empty implementations were found in the changed test/implementation files. The expected surface comes from the independent row/band contract.

### Human Verification Required

None. This foundation/API phase has no UI, physical-device or external-service acceptance behavior; automated evidence covers its contract.

### Gaps Summary

**No gaps found.** Phase 12 installed output, PGM and qualification work is outside this phase. These results establish only the selected software-surface and instruction subset, not general GameCube compatibility or GX/VI/hardware behavior.

---

_Verified: 2026-11-11T00:49:42Z_  
_Verifier: the agent (gsd-verifier)_
