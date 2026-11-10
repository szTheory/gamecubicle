---
phase: "02"
status: validated
nyquist_compliant: true
wave_0_complete: true
created: "2026-11-10"
---

# Phase 2 validation strategy

Use the existing canonical `python3 tools/check.py --build-dir build` and a
separate instrumented build selected by the new sanitizer option. Required
case inventory must expand with the new public-contract tests. Always-on checks
remain active in Release/NDEBUG; retain all prior semantic evidence.

| Requirement | Planned evidence |
|-------------|------------------|
| CORE-05 | Interleaved create/load/advance/reset/refusal on two machines, full state comparisons |
| CORE-06 | Supported capabilities and unavailable/unknown/empty requests with no mutation |
| SAFE-01 | Boundary/null/non-word/oversized input and fixed-seed generated inputs at actual API seams |
| SAFE-02 | Rejected live load/invalid call preserves machine, caller outputs and original reset image |
| SAFE-03 | Real bounded guest loop plus attributable host-double timeout/reap |
| TEST-02 | Child exit/missing executable, wrong control marker/exit and strict malformed/missing/skipped/duplicate reports |
| TEST-03 | Entire native suite and input campaign compiled/run with ASan+UBSan |

Wave 0: add the public load/capability tests and host-double controls in the first
relevant slice. Run canonical checks after each task and both normal/instrumented
checks before verification. All scoped evidence is automated; no manual-only
or owner-held content is required. Do not mark this strategy validated before runs.

## Task verification map

| Plan task | Requirements | Automated command | Failure signal |
|-----------|--------------|-------------------|----------------|
| 02-01 task 1 | CORE-05, CORE-06, SAFE-01, SAFE-02 | `python3 tools/check.py --build-dir build` | New load_transaction/capability_refusal/machine_isolation cases or any prior case fail; state/output/reset image changes on refusal |
| 02-01 task 2 | SAFE-01, SAFE-03, TEST-02, TEST-03 | `python3 tools/check.py --build-dir build` and `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | Required host controls/campaign fail or disappear, child cleanup fails, instrumentation unavailable/missing or sanitizer findings occur |
| 02-01 task 3 | All seven Phase 2 requirements | Both canonical lanes above and `git diff --check` | Evidence/doc inventory fails; claims exceed actual qualification or edge dispositions remain missing |

Wave 0 tests are created within tasks 1 and 2 before their behavior changes.
Explicit reviewed `--admit` maintenance belongs in implementation actions only;
none of these verification commands may repair digests. Status remains draft
until the planned normal and instrumented guest checks actually execute.

## Validation Audit

- Gaps found: 0
- Resolved: 0
- Escalated: 0
- All seven scoped requirements have executed native/host-control/instrumented evidence. Both canonical commands passed with all prior cases retained. No manual-only verification is required. See 02-01-SUMMARY.md.
