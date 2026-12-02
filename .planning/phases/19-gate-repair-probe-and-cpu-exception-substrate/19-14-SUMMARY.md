---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 14
subsystem: gate
tags: [admission-contract, stage-rows, GATE-02]
requires: [19-01]
provides:
  - 19-ADMISSION-CONTRACT.md (14 row tables, landing orders, campaigns, receipt derivations, requirement walk-through)
affects: [19-02]
key-files:
  created:
    - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-ADMISSION-CONTRACT.md
decisions:
  - "19c requires 19d (not 19l), admitting both DEC landing orders"
status: complete
commits: 1
plan_head_before: d305928124936085757fc5de3adae6db7358904e
plan_head_after: 48c97b27df0f8830af0726aa6719bee0921bdf70
actuals:
  tokens: 9000
  tasks: 2
  commits: 1
completed: 2026-12-02
---

# Phase 19 Plan 14: Admission Contract Summary

Wrote the binding admission contract for the v0.7 stage rows (19p to 21d) as one document, ready for 19-02 to transcribe into `tools/check.py`.

## Outcome
- 14 `### Row <id>` tables in table order, both landing orders, the `19c requires 19d` edge, separate 18m (`si_mutants`) and 21m (`irq_mutants`, 15-name set) campaigns, receipt derivation registry, and a requirement walk-through with GUEST-01 and the PKG-01 `--irq` rows marked conditional on the 19-04 gate decision.
- Only the one document was committed (48c97b2). No tool, fixture, source or test file was touched.
- All plan acceptance commands passed (row order, names, 280 table lines, conditional markers, no private paths, single-file commit).

## Deviations from Plan
None. Tasks 1 and 2 were committed together as the plan specifies (one commit for the document). plan_head_before is the ledger value (HEAD before the commit).

## Known Stubs
None. The `## Admission record` section intentionally says Pending until 19-02.

## Self-Check: PASSED
