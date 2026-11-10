---
phase: 5
status: validated
nyquist_compliant: true
wave_0_complete: true
---
# Phase 5 validation

First tracer: admitted ELF bytes through public native API to independent mailbox21/21.
Then explicit ELF metadata/bounds/alignment/entry matrices and DOL/ELF bounded campaigns;
then deterministic private allocation failures with complete state and future-reset comparison.
Canonical normal and actual ASan commands must include exact native/homebrew/allocation/host
inventories and all test variant source compile/link evidence; missing/skip/wrong-result,
wrong-golden/map/short-budget/provenance/stale receipt controls remain fail closed.
No human UAT is needed for selected observable claims. Installed new-route proof follows6.

## Executed evidence

Both source-to-ELF and private allocation tracers first failed for their missing behavior,
then passed. Final bounded canonical regression passed normal and real ASan/UBSan with
exact native12/homebrew18/allocation4/host10 inventories, independent fixture negatives,
complete refusal/reset and bounded campaign records, and normal/private symbol/install
exclusion. Summaries record current commands/cost and remaining installed-route scope.

## Requirement-to-task coverage audit

| Plan/task | Requirements | Automated evidence | Status |
|---|---|---|---|
| 05-01/1 | FIX-01, FIX-02, ELF-01 | tools/build_dol.py + tests/homebrew_api.c: independent golden/container/semantic tracer | COVERED |
| 05-01/2 | ELF-02, ELF-03, SAFE-04, LIFE-01, LIFE-02, TEST-05 | tests/homebrew_api.c: metadata/bounds/ownership/reset/fault-state matrices and fixed-seed bounded campaigns | COVERED |
| 05-01/3 | FIX-01, TEST-05, TEST-06 | tools/check.py + tests/harness_controls.py: exact inventories, wrong-result/golden/layout/provenance/freshness controls | COVERED |
| 05-02/1 | LIFE-01, LIFE-02, SAFE-05 | tests/allocation_api.c: every actual allocation failure, full live/future-reset comparisons and cleanup | COVERED |
| 05-02/2 | SAFE-05, TEST-05 | tools/check.py + tools/package_check.py: private/normal compile and symbol boundaries, actual ASan/UBSan, normal install exclusion | COVERED |

All mapped behaviors have executed automated feedback in the final current normal and
ASan/UBSan lanes recorded in 06-01-SUMMARY.md. No missing or partial test coverage was
found; no additional mirror tests were added. Independent goal/security/code reviews
remain separate gates. No manual-only requirement or human UAT is required.

## Validation Audit 2026-11-10

| Metric | Count |
|---|---|
| Gaps found | 0 |
| Resolved | 0 |
| Escalated | 0 |
