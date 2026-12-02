---
phase: 20-decrementer-pi-vi-and-si-interrupt-lines
plan: 01
subsystem: bench-hot-loop
tags: [bench, pre-registered-rule, capability-split, hot-loop, CPU-04]
requires: [19-10]
provides:
  - "tools/bench_verdict.py: machine verdict of the frozen six-rule procedure, with a 33-case self-test"
  - "exact int_isr entries-per-sample drift check (65536) with a handler-length control"
  - "capability-split gc_advance: legacy profiles run a loop with no delivery test"
  - "20-BENCH.md ending with overhead_decision: proceed 2026-12-02"
affects: [20-02, 20-03, 20-08]
key-files:
  created:
    - tools/bench_verdict.py
    - .planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-BENCH.md
  modified:
    - tools/bench.py
    - tools/bench_advance.c
    - src/machine.c
key-decisions:
  - "The 19-10 regression reproduced at valid noise (surface 1.286 against 1.15); the diagnosis attributes it to the per-instruction delivery test, not to the interrupt decode forms; the mechanism below that is unestablished"
  - "Fix attempt A (capability split, run_slice and step always-inline with a constant capability argument, instantiated twice) passed every frozen rule at valid noise; attempt B was not needed and no stored pending flag was added"
  - "The int_isr versus int_ee0 relation (0.867x in 19-10, 0.931x and 0.855x here) has no established cause and stays labeled unestablished"
requirements-completed: []
duration: 55min
completed: 2026-12-02
status: complete
commits: 3
plan_head_before: 321c43249dfd004c48f86343ac54ec9f703abb21
plan_head_after: c37a6eb88aeb6347f88ed800e0412d8d91afaeeb
actuals:
  tokens: 14000
  tasks: 3
  commits: 3
---

# Phase 20 Plan 01: Hot-loop overhead diagnosis and fix Summary

The 19-10 surface regression reproduced (1.286) and was removed by compiling the slice loop twice on the interrupt capability, so legacy profiles no longer test for delivery per instruction; the frozen rule now passes in full and `overhead_decision: proceed` is recorded for plan 02.

## Outcome

overhead_decision: proceed (attempt A; attempt B not needed). Measured ratios, one macOS arm64 host, warm minima, pooled over six interleaved rounds of 15 samples, one sitting each, valid A/A each time:

| Workload | 19-10 (candidate df36be0) | Reproduction at a24d49f | After attempt A | Bound |
|---|---|---|---|---|
| surface B/A | 1.377 | 1.286 (fail) | 0.975 | 1.15 |
| store_loop B/A | 1.131 | 1.195 | 0.918 | 1.20 |
| si_guest B/A | 1.134 | 1.126 | 1.050 | 1.15 |
| int_ee0 vs si_guest ns/instr | 1.026 | 0.959 | 1.079 | 1.20 |
| int_isr vs int_ee0 ns/instr | 0.867 | 0.931 | 0.855 | 1.5 |

A/A of the final sitting: surface 1.013, store_loop 1.043, si_guest 0.952 (noise bound 1.10). Final verdict line printed by the tool: `BENCH_VERDICT rule1=pass rule2=pass rule3=pass rule4=pass rule5=pass noise=valid decision=proceed`. These are local regression measurements, not hardware cycles; one sitting passes, and the small surface window (about 3 microseconds) varies by tens of percent round to round.

## What was done

- Task 1 (commit 49e9b9d): `tools/bench_verdict.py` (standard library, frozen constants as exact fractions, A side pinned to the baseline revision, five-way exit status, self-test with boundary cases, refusals and one mutant per constant in both directions; it reproduces the 19-10 verdict from the 19-10 raw files). `tools/bench_advance.c` now asserts exact `ISR_ENTRIES` (derived in a comment, 65536) on the 64-bit counter instead of a floor of 64, adds the `--short-handler` control, and the non-seam binary refuses handler controls; `tools/bench.py --self-test` gained the entry-count case (10 cases). Reproduction recorded in `20-BENCH.md` with the int_isr entries section.
- Task 2 (commit bad85a3): four scratch variants, own A/A. Removing the delivery call returns surface/store_loop/si_guest to about 1.0 (1.026, 1.008, 1.018); removing only the interrupt decode forms leaves the regression (1.208, 1.252, 1.129). The delivery test carries it; the machine-level mechanism is unestablished. Code observations: `step` is inlined, `gc_advance` size does not track the slowdown.
- Task 3 (commit c37a6eb): `run_slice` and `step` always-inline with a constant `intr`, selected once per call, two instantiations; both canonical lanes green on exactly that code, then the frozen procedure.

## Deviations from Plan

### Auto-fixed Issues

None to correct. Two executor choices inside the plan's latitude, stated so they are visible:

1. **Diagnosis variants measured legacy workloads only.** X1 and X3 never deliver and X2 and X3 cannot run the int_isr handler, so the int workloads fail drift by construction. A scratch copy of `tools/` with the int workloads switched off drove them, and the four rows were pooled with the verdict tool's own pooling functions rather than printed as a verdict line (stated in `20-BENCH.md`). The scratch copy is outside the repository.
2. **Diagnosis used its own A/A.** Load during the diagnosis sitting (3.97 to 4.25) was higher than during the reproduction (2.48 to 2.66), so the plan's "fresh A/A when load is not comparable" branch was taken.

Scope notes: the `.planning/state.json` modification that existed before this plan was left as found (STATE.md and state.json are updated by the standard state commands). `tools/check.py` and `fixtures/original-sum.json` were not touched. `src/vi.h`, the entry-ticks assertion and the delivery order are unchanged.

## Auth gates

None.

## Known Stubs

None.

## Threat Flags

None: no new network, auth, file or schema surface.

## Requirements

CPU-04 is delivered by plan 03, not here. The completion tooling may mark it complete; per the plan the checkbox and traceability Status were restored to Pending afterwards (see the final commit).

## Verification run

- `python3 -I tools/bench_verdict.py --self-test` prints `BENCH_VERDICT_SELFTEST_PASS cases=33`; `python3 -I tools/bench.py --self-test` prints `BENCH_SELFTEST_PASS cases=10`.
- `python3 tools/check.py --build-dir build` and `python3 tools/check.py --build-dir build-sanitizers --sanitizers` both PASS on the final code state (c37a6eb).
- The recorded verdict line equals the tool output for the same raw files; `git diff --quiet a24d49f -- src/vi.h` exits 0; no addition mentions a stored pending flag.

## Self-Check: PASSED
