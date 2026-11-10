---
phase: 6
status: validated
nyquist_compliant: true
wave_0_complete: true
---
# Phase 6 validation strategy

Tracer: initial copied standalone C consumer must execute synthetic/DOL/ELF through the
installed header/archive, then repeat after prefix relocation with old prefix absent.
Build exactly twice; malformed/missing fixture and wrong-prefix controls reuse existing
artifacts or fail configure early. Exact receipt inventory includes every route and actual
fixture/archive/header identities. Missing/stale inputs cannot create or retain pass receipts.

Final canonical normal and real sanitizer lanes are the configured bounded regression gate;
source/code/security/goal review and cross-phase audit follow. Local actionlint verifies
prepared CI syntax if available. Inspect measured stages/counts; hosted execution/hardware
remain unobserved. Automate every selected observable outcome; no user UAT is expected.

## Requirement-to-task coverage audit

| Plan/task | Requirements | Automated evidence | Status |
|---|---|---|---|
| 06-01/1 | PKG-04 | consumer/main.c + tools/package_check.py: actual installed/relocated three-route semantics, archive/header/fixture identities and wrong-prefix refusal | COVERED |
| 06-01/2 | PKG-05 | tools/check.py + tools/package_check.py: exact evidence map, specific missing/wrong input failures, stale/missing source/artifact and no-op regression routing refusals | COVERED |
| 06-01/3 | TEST-07, DOC-02 | canonical normal + ASan/UBSan, actionlint, source-bound public reproduction docs, receipt stage/build counts and SUMMARY cost review | COVERED |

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
