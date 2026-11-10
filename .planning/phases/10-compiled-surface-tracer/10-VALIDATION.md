---
phase: 10
slug: compiled-surface-tracer
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-11-10
---
# Phase 10 Validation Strategy

Canonical gates: `python3 tools/check.py --build-dir build` and
`python3 tools/check.py --build-dir build-sanitizers --sanitizers`.
First native surface seam establishes FB01–03; exact baseline/alternate6144-byte
oracles, initial zero, partial incompleteness, bounded total work and real retained
loop. Strict offline admitted inputs and explicit isolated byte-replay are separate.
Named case inventories and source freshness must enroll new tests/files without
weakening legacy coverage. Basic instruction refusals precede phase11 adversarial
vectors/state campaign. No human UAT is necessary for exact bytes.

| Requirement | Verification | Timing |
|---|---|---|
| FB-01 | exact source/tool/product/map/symbol/forms/rights; real explicit replay | admission then final |
| FB-02 | baseline full bytes/marker/idle and bounded runner | native and sanitizer |
| FB-03 | zero/partial and alternate palette with identical text/full bytes | native and sanitizer |

Fail for wrong bytes, missing product, changed inputs, insufficient budget and
unsupported guest, preserving each failure reason. Tests may be split by phase
while native positive gates run immediately. Full source-level tests and package
integration remain canonical closeout gates. Record actual stage timing from
receipts and preserve2 consumer builds; remote execution is unavailable.
