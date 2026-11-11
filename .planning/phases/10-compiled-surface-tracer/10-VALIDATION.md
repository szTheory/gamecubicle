---
phase: 10
slug: compiled-surface-tracer
status: validated
nyquist_compliant: true
wave_0_complete: true
created: 2026-11-10
---
# Phase 10 Validation

The persisted normal and ASan/UBSan canonical receipts both passed for:

```sh
python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

Both JUnit reports contain the exact eight-case CTest inventory, with no skipped or failed cases. Each has all nine named surface native cases and six surface controls. The sanitizer build is configured with sanitizers enabled; its compile commands and five native link commands contain ASan+UBSan instrumentation. The current JUnit surface output matches the copied report files in both builds. The normal producer-evidence fingerprints match all recorded current source and artifact files; its package proof passed with exactly two consumer builds. Offline receipts report zero guest-producer invocations.

| Requirement | Automated command and evidence | Result and limit |
|---|---|---|
| FB-01 | `python3 tools/build_surface.py --build-dir build --check`; `python3 tools/build_surface.py --build-dir build-surface-replay --rebuild --archive "$GAMECUBICLE_SURFACE_ARCHIVE"`. Evidence: `build/surface-proof.json`, `build-surface-replay/surface-rebuild-proof.json`, the admitted `fixtures/surface/admission.json`, and the canonical gates above. | **green** — Offline validation checks the separately pinned source, recipe, product, ELF map/symbol/form inventory, oracle and rights records without compiling. The explicit isolated replay receipt records one producer invocation and byte-identical 1,080-byte product (`c67bfbb…b9c8`) from the pinned archive/compiler (`75f1bc7…9dd8`). Offline generation records zero producer calls. Rights records limit this to local validation; no publication or redistribution grant is implied. |
| FB-02 | Canonical command above. Evidence: `build/surface-api-report.json`, `build-sanitizers/surface-api-report.json`, and each build's `ctest-results.xml` and `check-report.json`. | **green** — `surface_baseline` checks all 6,144 bytes against literal independent expectations, mailbox and idle PC; `surface_work_bounds` establishes incomplete state at 1,628 and completion at exactly 1,629 retirements within the 4,096 total bound. |
| FB-03 | Canonical command above. Evidence: the same current surface reports and JUnit records. | **green** — `surface_initial_zero` checks the full zeroed surface, mailbox, entry PC and initial CTR. `surface_partial_progress` checks a 100-retirement call leaves a mixed zero/changed surface without completion. `surface_alternate_input` changes only the 16 palette bytes, verifies all 220 text bytes and all other fixture bytes are unchanged, then checks all 6,144 alternate bytes. |

The nine native cases also smoke-test the measured new instruction forms, unsupported-form state preservation, synthetic-profile refusals, unchanged profile/capability behavior, and additive CTR inspection. The six named controls exercise offline identity, source/product/oracle/rights drift, partial generated output, report contract, build enrollment, and real wrong-pixel/short-budget failures. These are the Phase 10 basic checks; exhaustive instruction vectors, full-state/reset campaigns and broader failure mutations remain Phase 11 work. Installed surface/PGM behavior remains Phase 12. No human UAT is needed for the exact byte comparisons. No canonical gate was rerun during this receipt audit.
