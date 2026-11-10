---
phase: 11
slug: state-and-failure-integrity
status: planned
nyquist_compliant: true
wave_0_complete: true
created: 2026-11-10
---
# Phase 11 Validation Plan

This file records the required gates and evidence shape for planned Phase 11 work. No Phase 11 implementation or verification ran during research.

## Canonical command

The configured command is:

```sh
python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

Run it after implementation to cover the normal and actual ASan/UBSan builds. Do not add a CTest target, install consumer, fixture replay, or producer invocation for this phase.

## Requirement map

| Requirement | Required evidence | Existing seam |
|-------------|-------------------|---------------|
| FB-04 | Literal hand-word accepted vectors for all five forms, including rotate/mask and indexed-load aliases, CTR/branch boundaries, unsigned compare outcomes, plus full-state refusal snapshots for unsupported variants and address faults. | Extend `tests/surface_api.c`; expand `NATIVE_REQUIRED` in `tools/build_surface.py`. |
| FB-05 | Full 24 MiB RAM + GPR/CR/PC/LR/CTR/profile state at split continuation, refused advance/load/read, content replacement and caller-buffer mutation; repeated reset after partial and terminal state; alternating baseline/alternate machine isolation; synthetic/DOL/ELF suites still pass. | Extend `tests/surface_api.c` using the heap-backed snapshot approach in `tests/compiled_api.c`. |
| FB-06 | Actual changed luma and chroma bytes rejected by the shared comparator; completion helper rejects 1,628 work; copied-ELF fault is observed at idle; source/product/oracle/recipe/tool-hash/report/freshness probes fail with exact reason markers. | Extend `tests/surface_controls.py`; reuse `tools/build_surface.py`, `tools/check.py`, and `tools/package_check.py`. |

## Inventory and freshness contract

- Preserve every existing native/control case and add only meaningful Phase 11 case names. `build_surface.validate_report` must reject missing, duplicate, unknown, empty, non-positive, failed, or malformed rows in both normal and sanitizer runs.
- Keep CTest at its existing native/control targets and require exact JUnit rows with no skipped/failing tests. Regenerate the copied surface reports from the current JUnit output and verify equality.
- Keep build enrollment fail-closed: first enrollment only for a fresh or verified pre-surface build; refuse missing or partial generated files once the target is enrolled.
- Keep source/artifact fingerprints current, including any new test helper. Exercise actual stale/missing file refusal in the isolated package freshness controls, not only an in-memory schema mutation.
- If `tools/build_surface.py` changes, review and update only its recorded admission tool hash deliberately. Do not change the fixture product, oracle, rights, recipe, or guest sources.
- Offline receipt must continue to say zero guest producer invocations. Normal package proof must retain zero producer builds and exactly two consumer builds. No replay is needed.

## Negative-control acceptance

Every expected negative must prove all of the following: bounded process completion, exact return code, empty stdout, exact stderr marker, and the expected reason-specific guest/API state. A timeout, launch failure, C CHECK failure, wrong PC/instruction, missing fixture, or generic harness error must not satisfy the expected-failure control.

Specific controls:

| Control | Mutation/action | Expected distinction |
|---------|-----------------|----------------------|
| Luma mismatch | Change byte 400 in a temporary ELF copy from baseline 16 to 17; run and compare with baseline literals. | Comparator reports byte 0: observed 17, expected 16. |
| Chroma mismatch | Change byte 401 in a temporary ELF copy from 128 to 129. | Comparator reports byte 1: observed 129, expected 128. |
| Short work | Stop at the existing 1,628-retirement boundary and invoke the normal done+idle predicate. | Predicate returns incomplete; do not require a particular mailbox value before both completion signals. |
| Guest fault at idle | Set copied ELF bytes 192–195 to zero; after ordinary done+idle, advance one more instruction. | Real unsupported-instruction fault reports PC `0x8000310c`, word `0x00000000`; no timeout/harness marker accepted. |
| Admission drift | Mutate copied source, product, oracle, rights and recipe fields independently. | Validator fails with its specific contract marker and removes seeded pass receipts. |
| Validator tool hash | Append a syntax-preserving comment to the isolated copied `build_surface.py`. | Existing admission tool hash mismatch is rejected; no re-admission occurs. |
| Report/freshness | Remove or alter a current report, generated output, source, tool, or required artifact in isolated copies. | Canonical/package checker refuses the intended missing/stale evidence; seeded package receipt is removed. |

## Cost and duplicate-work guard

The inspected local receipts report normal total 16.675 s (native/control 8.132 s, package 7.545 s) and sanitizer total 14.702 s (native/control 13.766 s, package 0.014 s) [VERIFIED: build/check-report.json:1-12; build-sanitizers/check-report.json:1-12]. The prior Phase 10 closeout records an earlier 12.209/12.510 s pair and 6.21/10.31 s CTest times [VERIFIED: .planning/phases/10-compiled-surface-tracer/10-02-SUMMARY.md:92-102]; treat the current receipts as the local cost reference for the next run, not as a same-run comparison.

The test/control stage is currently the largest stage in both inspected receipts. Keep the additional comparisons in existing targets, use a single reusable heap snapshot, and avoid re-running the same guest for each assertion where one completed or partial run can supply several checks. Preserve package consumer count at two; do not add a parallel matrix/cache/dependency without measured need. Compare actual before/after receipts after the canonical run.

## Phase gate

Phase 11 is complete only when all three requirements have named, positive-count rows in both normal and sanitizer receipts, every new refusal/failure control reports its intended marker, and existing inventories remain exact and green. No human UAT is needed for the specified byte/state comparisons.
