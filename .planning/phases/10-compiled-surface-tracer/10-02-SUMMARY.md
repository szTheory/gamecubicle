---
phase: 10-compiled-surface-tracer
plan: "02"
subsystem: testing
tags: [C17, CMake, CTest, ASan, UBSan, ELF, PowerPC]

requires:
  - phase: 10-01
    provides: [admitted 1080-byte compiler-built surface, nine named native cases]
provides:
  - Six strict offline admission, report, enrollment, and semantic controls.
  - Current native, control, source, artifact, and report evidence in canonical and package checks.
  - An isolated exact-byte producer replay receipt for the admitted surface ELF.
affects: [11-state-and-failure-integrity, 12-installed-host-output-and-qualification]

actuals:
  tokens: 8694
  tasks: 2
  commits: 2

tech-stack:
  added: []
  patterns: [fail-closed CMake target enrollment, current source/artifact/JUnit fingerprinting, explicit isolated producer replay]

key-files:
  created: [tests/surface_controls.py]
  modified:
    - tools/build_surface.py
    - fixtures/surface/admission.json
    - CMakeLists.txt
    - tools/check.py
    - tools/package_check.py
    - fixtures/original-sum.json

key-decisions:
  - "Detect a configured surface build from CMakeCache plus the strict compile command inventory for surface_api.c; an enrolled build with missing generated evidence fails closed."
  - "Require the exact nine native cases and six representative controls, with complete current source, generated artifact, and report fingerprints in standalone package proof."
  - "Keep producer replay explicit, isolated, and byte-comparing; regression and package checks remain offline and never re-admit inputs."

patterns-established:
  - "Only a genuinely fresh or pre-surface configured build with no generated surface artifacts can enroll the new target."
  - "Current JUnit inventories and their copied report records are both checked before the existing two installed consumer builds."

requirements-completed: [FB-01, FB-02, FB-03]

coverage:
  - id: D1
    description: "Canonical normal and actual ASan/UBSan checks require all nine current surface native cases and six representative controls."
    requirement: FB-02
    verification:
      - kind: integration
        ref: "python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers"
        status: pass
    human_judgment: false
  - id: D2
    description: "Standalone package proof requires current native/control JUnit evidence, offline generation, and full source/artifact fingerprints while retaining two consumers."
    requirement: FB-01
    verification:
      - kind: integration
        ref: "normal canonical package proof and copied-tree stale-source/missing-artifact controls"
        status: pass
    human_judgment: false
  - id: D3
    description: "The pinned producer replay reproduces the exact admitted 1080-byte ELF in an isolated temporary environment."
    requirement: FB-03
    verification:
      - kind: integration
        ref: "build-surface-replay/surface-rebuild-proof.json"
        status: pass
    human_judgment: false

duration: 22min
completed: 2026-11-10
status: complete
plan_head_before: 2d14bc1f605881e1c43627b6cebf94f9961fc6f9
plan_head_after: ab58428b9465898f7417dc196c9c7f3bf9489890
commits: 2
---

# Phase 10 Plan 02: Current compiled surface evidence

**The admitted software surface is now required by current normal, sanitizer, and installed-package evidence, with an exact isolated producer replay.**

## Performance

- **Duration:** 22 min
- **Started:** 2026-11-10T22:35:05Z
- **Completed:** 2026-11-10T22:56:49Z
- **Tasks:** 2
- **Files modified:** 7

| Stage | Normal | ASan/UBSan |
|---|---:|---:|
| Prepare | 0.007 s | 0.008 s |
| Configure | 0.304 s | 0.374 s |
| Build | 0.222 s | 0.891 s |
| Native/control verification | 6.379 s | 11.224 s |
| Package stage | 5.297 s | 0.013 s |
| Total canonical command | 12.209 s | 12.510 s |
| CTest | 6.21 s | 10.31 s |

The explicit compiler replay took 18.667 s. Normal package proof still built exactly two consumers; sanitizer package/install proof stayed development-only. Both canonical reports recorded zero offline guest-producer calls.

## Accomplishments

- Added six named controls for exact offline product/header identity, representative source/product/oracle/rights drift, missing generated output, report shape/inventory, build enrollment, and the two expected semantic failures.
- Made all nine existing native surface cases and six controls mandatory in normal and actual ASan/UBSan CTest evidence. Reports reject missing/unknown/duplicate cases, malformed fields, non-positive counts, booleans in integer fields, and unsuccessful statuses while accepting row reordering.
- Bound current surface source files, fixture inputs, generated ELF/header, native executable, JUnit output, and current report copies into canonical and standalone package freshness evidence. Package validation still performs exactly two installed consumer builds and checks the new guest artifacts do not leak into the installation.
- Replayed the pinned producer from the already verified archive in an isolated temporary directory. Archive and compiler identities/version matched; one producer invocation produced bytes identical to the admitted product SHA-256 `c67bfbbad04d31af4a5fda35aabb846d5d42669d544a7dea629bed5fc810b9c8`. The replay receipt records only public identities and elapsed time.
- Kept exhaustive malformed-schema, per-file mutation, guest-fault, and installed surface/PGM work assigned to Phases 11 and 12.

## Task Commits

1. **Task 1 RED: complete surface control report contract** — `532872d` (`test`)
2. **Task 1 GREEN: require current surface evidence** — `ab58428` (`feat`)

Task 2 produced the ignored local replay receipt and changed no tracked implementation files. The plan metadata is recorded in the separate documentation commit.

## Files Created/Modified

- `tests/surface_controls.py` — six named offline and native semantic controls, plus the TDD report-contract assertion.
- `tools/build_surface.py` — strict native/control report validation and fail-closed target enrollment.
- `CMakeLists.txt` — bounded `surface_controls` CTest target.
- `tools/check.py` — mandatory normal/sanitizer inventories and complete source/artifact/report evidence.
- `tools/package_check.py` — standalone evidence/freshness requirements before the unchanged two consumers.
- `fixtures/surface/admission.json` — reviewed validator-script identity only; fixture, product, recipe, oracle, toolchain, and rights identities remain unchanged.
- `fixtures/original-sum.json` — refreshed only the checker source hash using its existing admission maintenance command.

## Decisions Made

- Use the configured compile command inventory to distinguish an actually surface-enrolled build from an older compiled-only build before CMake reconfiguration. Do not recreate missing outputs in an enrolled build.
- Keep the native and control report contracts exact and current, while treating row order as immaterial.
- Keep generated surface evidence local and offline; the actual producer runs only through the explicit pinned replay route and cannot refresh admission.

## TDD Gate Compliance

- **RED:** `test_control_report_accepts_complete_exact_inventory` failed on its intended assertion because the existing validator rejected the complete six-case control report. The unchanged unittest report was classified `RED_EVIDENCE_OK` (`target_test_failed`); semantic inspection confirmed an assertion failure rather than a load or syntax failure.
- **GREEN:** The strict control-report validator made the test pass. The full normal CTest/package gate and the normal plus actual ASan/UBSan tracer recheck passed afterward.
- **REFACTOR:** None was needed.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Corrected enrollment helper scope**
- **Found during:** Task 1 targeted controls
- **Issue:** The first implementation referenced CLI arguments from the reusable build enrollment function.
- **Fix:** Kept CLI mode handling in `main` and made `prepare` inspect its supplied build directory only.
- **Files modified:** `tools/build_surface.py`
- **Verification:** All six targeted controls and both canonical gates passed.
- **Committed in:** `ab58428`

**2. [Rule 1 - Bug] Initialize package evidence before recording surface checks**
- **Found during:** Task 1 normal canonical package proof
- **Issue:** The new package evidence names were added before the evidence set existed.
- **Fix:** Initialize the set before validating current surface reports and offline generation.
- **Files modified:** `tools/package_check.py`
- **Verification:** The complete normal canonical command passed, including the two consumers and copied-tree stale/missing controls.
- **Committed in:** `ab58428`

**Total deviations:** 2 auto-fixed bugs. Both were directly in the task implementation and were resolved before the final normal/sanitizer receipts.

## Issues Encountered

The oracle mutation control initially expected the generic admission mismatch marker; the real strict validator reported the more specific `surface oracle contract` refusal. The control was aligned with that intended reason and then passed. No verification remains unrun.

## User Setup Required

None.

## Threat Flags

None beyond the admission/report, generated-evidence, and bounded explicit producer-replay boundaries already covered by the plan threat model.

## Next Phase Readiness

Plan 10-02 evidence is recorded, but Phase 10 is **not yet marked complete**. Parent code, security, and goal reviews must run before the phase advances. Once those reviews pass, Phase 11 can address exhaustive state, malformed-input, and guest-failure campaigns; Phase 12 remains responsible for installed surface/PGM output and qualification. This plan does not qualify hardware video, retail boot, devices, publication, or other hosts.

## Self-Check: PASSED

The summary, both task commits, and the local replay receipt exist; commits
`532872d` and `ab58428` are ancestors of the current plan head.

---
*Phase: 10-compiled-surface-tracer*
*Completed: 2026-11-10*
