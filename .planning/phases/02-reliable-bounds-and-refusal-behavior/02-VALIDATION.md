---
phase: "02"
status: draft
nyquist_compliant: false
wave_0_complete: false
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
