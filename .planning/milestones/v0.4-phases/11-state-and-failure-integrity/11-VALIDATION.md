---
phase: 11
slug: state-and-failure-integrity
status: validated
nyquist_compliant: true
wave_0_complete: true
created: 2026-11-10
---
# Phase 11 Validation

## Canonical verification

The configured gate is:

```sh
python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

This audit used the persisted receipts and did not rerun the gate or mutate build
state. Both `check-report.json` receipts say `passed`; the normal receipt records
11 surface-native cases and 10 controls, zero guest-producer invocations, zero
package producer builds, and two consumer builds. The sanitizer receipt records
the same 11/10 inventories, and its compile and link commands contain
`-fsanitize=address,undefined`. Both JUnit reports have the exact eight CTest
targets with no failures, errors, or skips. In each build, the current copied
surface reports exactly match the `surface_api` and `surface_controls` JUnit
output. Both offline surface receipts say generated outputs were checked and
guest-producer invocations were zero.

The normal `producer-evidence.json` currently fingerprints 48 source files and
23 artifacts; every recorded digest matched the file on disk during this audit.
The normal package receipt is passed with zero producer builds and exactly two
consumer builds. The copied-tree package controls are part of the normal
canonical run. They include syntax-preserving stale-source/tool mutations,
changed source/product/oracle/recipe/report data, missing source/product/output/
reports/validator cases, seeded-receipt cleanup, and a marker proving refusal
before any consumer build. The missing-validator case is checked after
`package_check.py` clears the prior receipt before attempting validator imports.

| Requirement | Automated command | Actual evidence and limits |
|---|---|---|
| FB-04 | Canonical command above. | `surface_instruction_edges` passes in both native reports (147,800 checks). Literal hand-word cases cover all five selected forms: `rlwinm` rotate/mask and alias edges; `lwzx` zero/base/destination aliases and first/last, unaligned, and out-of-range addresses; `mtctr` nonzero and r0 sources; BO=16 `bdnz` BI/displacement/CTR boundaries; and CR0/L=0 `cmpli` LT/EQ/GT and immediate zero-extension. Unsupported classes compare complete pre/post state, exact fault results, and repeated positive-budget stickiness. This establishes the selected instruction subset, not general PowerPC or GameCube hardware accuracy. |
| FB-05 | Canonical command above. | `surface_state_integrity` passes in both native reports (258,364 checks). Heap snapshots compare all 24 MiB of mapped RAM in chunks, GPR/CR/PC/LR/CTR, profile and capabilities. The scenarios cover refusal then continuation, invalid memory-copy sentinels, split versus uninterrupted execution, partial and terminal repeated reset/replay, an owned idle-fault image, alternate-content replacement after caller-buffer clearing, and interleaved-instance isolation. The legacy synthetic, DOL, ELF, compiled and allocation CTest targets also pass in both runs. Coverage is limited to the public surface and existing routes in these tests. |
| FB-06 | Canonical command above. | The 10-control inventory passes in both current reports. Its real luma/chroma mismatch and short-work modes use the shared full-surface comparator and done+idle predicate; the guest-fault mode reaches the expected idle `GC_UNSUPPORTED` fault. These four semantic subprocess modes require the exact exit code, empty stdout, exact stderr marker, and bounded completion. Admission, recipe, validator-hash, report-shape, enrollment, and actual copied-tree freshness controls reject with their intended reason markers. `surface_report_drift` rejects the former nine-native/six-control inventories and malformed, missing, duplicate, unknown, empty, non-positive, failed, and stale rows. |

Phase 10's surface acceptance and Phase 12's installed-surface/PGM requirements
remain outside this validation map. No new test target, consumer build, producer
replay, dependency, or human UAT was added for Phase 11. The normal and sanitizer
receipt timings are single local measurements (11.740 s and 9.081 s total); they
do not establish hosted-CI, hardware, or emulator-performance claims.

Parent review delta: after WR-01 was fixed, fresh targeted and configured canonical
normal/actualsanitizer gates passed again. Paired reset-image and terminal-fault
isolation now have explicit independent assertions; focused code re-review is clean.
No new case count, dependency, target, product or oracle was required.
