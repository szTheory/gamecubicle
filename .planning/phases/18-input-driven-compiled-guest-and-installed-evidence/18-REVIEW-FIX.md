---
phase: 18-input-driven-compiled-guest-and-installed-evidence
fixed_at: 2026-12-02T00:00:00Z
review_path: .planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-REVIEW.md
iteration: 1
findings_in_scope: 8
fixed: 6
skipped: 2
status: partial
---

# Phase 18: Code Review Fix Report

Verification ran in the main checkout (`workflow.use_worktrees` is false). Both canonical lanes passed
(`check.py --build-dir build`, and `--build-dir build-sanitizers --sanitizers`), with the SI stage table
`['16a', '16b', '17', '18', '18g', '18m']`. `git diff 9a6879f HEAD -- tools/check.py fixtures/original-sum.json` is empty.

## Fixed

- WR-01 (316e489): `tools/si_mutants.py` caches only a fully detected campaign; `GC_SI_MUTANTS_FRESH=1` is documented
  in the usage text; added `--self-check` negative controls; IN-02 cache key now includes cc and cmake version lines
  and a hit is cross-checked against its record; IN-01 `primary_hit` is recorded but NOT enforced (a neighbouring case
  may legitimately catch a mutant first; enforcing risks a flaky campaign).
- WR-03 (64cf8ce, 96cc4cd): the seven pad evidence names are noted only when their own assertion ran in both stages
  (`pad_proven`); counters were already compared with literals. docs/qualification.md states what the consumer-reported
  counters do and do not prove.
- WR-02 (96cc4cd): docs only. The gate compares the landed set with the working-tree pin; a marker deleted with its
  pin line is not caught. Known limitation deferred to v0.7; added to .planning/LESSONS.md.
- IN-04 (96cc4cd): docs state the campaign does not mutate bclr/rlwimi/stwux.
- IN-05 (96cc4cd): gate-decision file added to the CMake DEPENDS of the generated-header command.

## Skipped

- IN-03: tightening the SI proof hook needs an edit to the frozen `tools/check.py` (the hook accepts the payload as
  printed); deferred to the v0.7 admission and listed in LESSONS.md.
- Per-counter negative controls for WR-03: not feasible without a consumer variant or `check.py` change; documented instead.
