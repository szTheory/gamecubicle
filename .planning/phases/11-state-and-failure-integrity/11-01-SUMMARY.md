---
phase: 11-state-and-failure-integrity
plan: "01"
subsystem: testing
tags: [C17, CMake, CTest, ASan, UBSan, PowerPC, evidence-freshness]
requires:
  - phase: 10-compiled-surface-tracer
    provides: [admitted surface ELF, literal baseline and alternate oracles, selected instruction forms, current evidence pipeline]
provides:
  - full-state surface continuation, refusal, reset, replacement, and peer-isolation evidence
  - independent accepted and refused operand-edge vectors for all five selected forms
  - real semantic-failure controls and exact current normal/sanitizer evidence inventories
affects: [phase-11-review, phase-12-installed-surface]
actuals:
  tokens: 11231
  tasks: 3
  commits: 4
plan_head_before: 447b7ad96755da140f94630a2b6e3ca671d0cfb5
plan_head_after: d3a36c4eb791c62b3701f5d54ab4d63dd8bbe907
tech-stack:
  added: []
  patterns: [heap-backed full-RAM snapshots, exact negative-process results, isolated copied-tree freshness probes]
key-files:
  created: [.planning/phases/11-state-and-failure-integrity/11-01-SUMMARY.md]
  modified: [tests/surface_api.c, tests/surface_controls.py, tools/build_surface.py, tools/check.py, tools/package_check.py, fixtures/surface/admission.json, fixtures/original-sum.json]
key-decisions:
  - "Keep the admitted ELF, guest source, recipe, oracle, rights, native API, capabilities, and selected ISA unchanged."
  - "Make negative modes reach the actual surface comparator, done-and-idle predicate, or guest fault before emitting exact markers."
  - "Clear prior package proof before validator imports so startup failures cannot retain an old pass receipt."
patterns-established:
  - "Compare all 24 MiB of mapped RAM in chunks alongside GPR, CR, PC, LR, CTR, profile, and capability state."
  - "Mutate only isolated copied inputs and require exact validator reasons before any consumer build."
requirements-completed: [FB-04, FB-05, FB-06]
coverage:
  - id: D1
    description: "Independent hand-word accepted and refused vectors cover operand, alias, boundary, and terminal behavior for the five selected instruction forms."
    requirement: FB-04
    verification:
      - kind: unit
        ref: "tests/surface_api.c#surface_instruction_edges; normal and sanitizer canonical CTest"
        status: pass
    human_judgment: false
  - id: D2
    description: "Surface continuation, refused operations, repeated reset, copied-content ownership, and peer isolation preserve complete observable state."
    requirement: FB-05
    verification:
      - kind: unit
        ref: "tests/surface_api.c#surface_state_integrity; normal and actual ASan/UBSan canonical CTest"
        status: pass
    human_judgment: false
  - id: D3
    description: "Actual luma/chroma mismatches, insufficient work, guest faults, admission drift, malformed reports, and copied-tree stale/missing evidence fail for their intended reasons."
    requirement: FB-06
    verification:
      - kind: integration
        ref: "tests/surface_controls.py#ten-control inventory; tools/check.py#package_stale_control"
        status: pass
      - kind: integration
        ref: "python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers"
        status: pass
    human_judgment: false
duration: 31min
completed: 2026-11-10
status: complete
---

# Phase 11 Plan 01: State and Failure Integrity Summary

**Full-state surface lifecycle proof, independent instruction-edge vectors, and exact semantic and evidence-freshness failures.**

## Performance

- **Duration:** 31 minutes
- **Started:** 2026-11-10T23:45:05Z
- **Completed:** 2026-11-11T00:15:54Z
- **Tasks:** 3
- **Implementation files modified:** 7

The final normal receipt measured 11.740 seconds total, including 5.749 seconds in native/control checks and 4.766 seconds in package checks. The actual ASan/UBSan receipt measured 9.081 seconds total, including 7.942 seconds in native/control checks. The preceding local receipts measured 16.675 and 14.702 seconds total. These are single local runs and show lower observed wall time without claiming stable CI or emulator performance.

## Accomplishments

- Added complete 24 MiB RAM and register/profile snapshots around partial and terminal refusals, split execution, repeated reset/replay, alternate-content replacement after caller-buffer mutation, and interleaved instances.
- Added independent literal vectors for rotate/mask, indexed loads, CTR moves, decrement-and-branch boundaries, and unsigned immediate compares. Unsupported encodings and unaligned/out-of-range indexed loads preserve the full pre-instruction state and remain sticky. No core defect required a `machine.c` change.
- Replaced marker-only semantic negatives with actual luma/chroma comparisons, the shared done-and-idle completion predicate, and the exact post-completion guest fault. Exact inventories now require eleven native cases and ten controls.
- Expanded report mutation tests and isolated package freshness probes. They exercise syntax-preserving source changes, valid JSON input/report changes, missing product/source/report/output cases, and fail before an instrumented consumer configure or build.
- Preserved the admitted 1,080-byte ELF and all guest inputs. Normal evidence reports zero guest-producer invocations, zero package producer builds, and exactly two installed consumer builds; actual sanitizer evidence covers the same eleven native and ten control cases.

## Task Commits

1. **Task 1: Prove complete surface continuation and owned reset state** — `21ff587` (`test`)
2. **Task 2: Expand independent instruction edges and actual semantic failures** — `05e45b9` (`test`)
3. **Task 3: Require exact expanded evidence and actual stale/missing rejection** — `faed90e` (`test`)

**Plan deviation fix:** `d3a36c4` (`fix`) clears a previous package proof before validator imports.

## Files Created/Modified

- `tests/surface_api.c` — full-state lifecycle scenarios, independent instruction vectors, and real semantic-negative paths.
- `tests/surface_controls.py` — ten exact surface control rows and a strict native/control report mutation matrix.
- `tools/build_surface.py` — exact eleven-native/ten-control inventories.
- `tools/check.py` — current copied-tree source/artifact mutations and proof that refusals happen before consumer builds.
- `tools/package_check.py` — early stale-receipt removal before imports can fail.
- `fixtures/surface/admission.json` — only the reviewed surface validator hash changed.
- `fixtures/original-sum.json` — only the check.py source hash changed after explicit admission maintenance.

## Decisions Made

- Kept product bytes, guest sources, recipe, oracle, rights, public API, capabilities, and selected ISA unchanged.
- Used literal expected results and actual guest/comparator execution; no generated expected values, producer replay, new target, dependency, or consumer build was added.
- Kept phase status pending independent parent review even though this plan and its canonical gates are complete.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing critical] Clear stale package proof before validator imports**
- **Found during:** Task 3 copied-tree freshness verification.
- **Issue:** Removing `build_surface.py` caused Python to exit during `import check`, before `package_proof()` removed a seeded `package-proof.json`.
- **Fix:** Added an idempotent package-entry cleanup using the selected `--build-dir` before importing `check`; added the missing-validator case to the isolated probe and confirmed it reports the import failure, removes the receipt, and never reaches a consumer build.
- **Files modified:** `tools/package_check.py`, `tools/check.py`, `fixtures/original-sum.json`.
- **Verification:** Copied-tree stale/missing probe passed; canonical normal and actual ASan/UBSan commands passed.
- **Committed in:** `d3a36c4`.

**Total deviations:** 1 auto-fixed (Rule 2).
**Impact on plan:** The fix closes the planned stale-receipt invariant for validator startup failures; no product or API scope changed.

## Issues Encountered

- The first rlwinm test initially inspected r3 after the later vector had intentionally overwritten it. The test now inspects the aliased result immediately after its three instructions; public semantics and the core were unchanged.
- After expanding the exact native inventory, the old copied report correctly failed standalone freshness validation. It was refreshed from the current CTest result; the final canonical runs regenerated and cross-checked both current report copies against JUnit.

## User Setup Required

None — no external configuration or user action is required.

## Next Phase Readiness

Phase 11 implementation and normal plus actual sanitizer gates are ready for the parent’s independent code, security, coverage, and goal reviews. Phase 11 remains active pending those reviews; Phase 12 has not started. No user action is needed.

## Self-Check: PASSED

- Summary file and the four plan-range commits exist in the current history.
- All eleven native and ten control rows are positive-count passes in both final receipts; all eight CTest targets pass in each run.
- Normal package proof records two consumer builds and zero producer builds; offline surface proof records zero guest-producer invocations.

---
*Plan: 11-01*
*Execution completed: 2026-11-10 local time*

## Parent review remediation

Independent security and automatedcoverage audits passed. Standard code review
found WR-01: the interleaved peer case proved current state but missed competing
future-reset images and terminal coupling. Parent fixed it in a focused test
commit: retain independent baseline/alternate initial images, compare paired
resets after replacements, preserve one sticky fault across peer advance/reset/
replacement, and replay both owned images twice with full state and pixel checks.
Fresh targeted tests and the complete configured normal/actualsanitizer pair
passed after this change. Focused independent re-review closed WR-01; no open
finding/waiver remains. No production core, guest/product/oracle/recipe/API or
admission field changed for the review fix. WINDOWS receipt-cleanup deviation is
verified fixed, not waived. Phase advancement still awaits goal verification.
