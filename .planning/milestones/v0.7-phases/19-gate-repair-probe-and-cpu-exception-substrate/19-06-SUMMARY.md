---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 06
subsystem: bench
tags: [bench, baseline, decision-rule, PROBE-02]
requires: [19-05]
provides:
  - "tools/bench.py and tools/bench_advance.c: si_guest, int_ee0 and int_isr workloads, per-tree workload sets, n/a for workloads a tree cannot run"
  - "19-BASELINE.md: hot-loop baseline against the unmodified v0.6 core, A/A noise run, pre-registered decision rule"
affects: [19-07, 19-10, 19-11, 21]
key-files:
  created: []
  modified:
    - tools/bench.py
    - tools/bench_advance.c
    - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-BASELINE.md
key-decisions:
  - "Admissibility needs at least six interleaved single-round invocations of 15 samples: the surface A/A ratio of one round ranged 0.856 to 1.285, so a smaller run cannot decide a verdict"
  - "int_isr runs in a separate seam-only binary (allocation-test macro plus the tree's private src directory), built only for trees that define GC_HOMEBREW_INT_PROFILE"
  - "si_guest and int_ee0 are 64 advances of 4096 retired (262144 per sample) with a drift check on retired, stop reason and end pc 0x800034cc"
requirements-completed: [PROBE-02]
duration: 55min
completed: 2026-12-02
status: complete
commits: 2
plan_head_before: 6dd38da40de4760e0eeac83683bef7975e9608ec
plan_head_after: 9a48276e7d7b3c72253a3b75626722cd2f02fd64
actuals:
  tokens: 9000
  tasks: 2
  commits: 2
---

# Phase 19 Plan 06: Bench workloads and baseline Summary

The local bench tool gained the three workloads of the regression gate, the baseline was measured on the unmodified v0.6 core, and the pass rule for 19-10 was written down before any candidate exists.

## What was built

- `tools/bench_advance.c`: `si_guest` (admitted v0.6 compiled guest on `homebrew-si-1`, 64 advances of 4096, drift on retired, stop and end pc), `int_ee0` (same guest on `homebrew-int-1`, compiled only under `GC_HOMEBREW_INT_PROFILE`), `int_isr` (hand-assembled storm loop, seam-only build, `--corrupt-handler` drift control). The driver comment states that `int_isr` stands in for the compiled ISR guest, bounds delivery cost and makes no claim about that guest, and derives every hand-assembled word. New optional argument `--si-fixture`.
- `tools/bench.py`: workload set per tree from the tree's own public header, a second seam binary for int trees, `n/a` rows, `--si-fixture` (size-capped). Interleaving, cold reset per sample, JSON keys and the surface and store_loop rows are unchanged in shape.
- Self-test grew from 6 to 8 cases here (9 on a tree with the int profile): si drift control (zeroed ELF entry word, exit 3), n/a and legacy-row-shape control; the int_isr drift control runs only on a tree that has the profile (skip is printed).
- `19-BASELINE.md`: baseline revision `783b47cb9993fdd755d23b0e6269b851381b9f32`, baseline minima, A/A run, six tolerances, noise condition, redesign allowance, fallback.

## Measured (unmodified core, six rounds of 15 samples, pooled minima)

| Workload | baseline min ns | ns/instr (min) | A/A ratio of minima |
|---|---|---|---|
| surface | 3166 | 1.944 | 1.000 |
| store_loop | 1508459 | 1.841 | 0.963 |
| si_guest | 531000 | 2.026 | 0.990 |

`int_ee0` and `int_isr` are `n/a`: the profile does not exist yet. No A/A ratio exceeds 1.10 pooled. Single-round surface ratios ranged 0.856 to 1.285, which is why the rule requires at least six rounds.

## Deviations from Plan

None in scope. Two notes:

- The plan asked for "at least five rounds" interleaved; the measurement used twelve single-round invocations alternating A/A and baseline (six each), so baseline-only invocations are not interleaved between trees, only alternated with the A/A runs. Recorded in the baseline section.
- `uptime` readings repeated across invocations (2.79 for nine, then 3.36), so per-run load has coarse resolution; recorded as such.

## Unverified here

- The `int_ee0` and `int_isr` source cannot be compiled or run until 19-07 adds the profile and seam. I validated the two-section DOL packaging of the storm image by running a scratch copy on `homebrew-si-1` (the loader accepts a handler section at 0x80000500 and the guest retires the first two words before refusing `mtmsr`). The seam name `gc_test_int_set_line`, `gc_test_int_snapshot` (slot 4 as the external-taken low word) and header `test_int.h` are taken from the 19-07 plan; 19-07 Task 3 step 6 smoke-runs and repairs these.

## Known Stubs

None.

## Threat Flags

None.

## Notes for the orchestrator

- STATE.md plan counter may read one ahead because 19-14 ran out of order; not edited by hand.
- Pre-existing uncommitted `.planning/state.json` change was left untouched.
- `tools/check.py` and everything under `src/`, `include/`, `tests/` are unchanged (`git diff --quiet 017c01a -- src include tests` exits 0).

## Self-Check: PASSED
