---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 10
subsystem: bench-decision
tags: [bench, pre-registered-rule, dec-decision, fallback, PROBE-02]
requires: [19-06, 19-09]
provides:
  - "Candidate comparison section and `dec_decision: move 2026-12-02` as the last line of 19-BASELINE.md"
  - "Fallback applied: CPU-04 and the DEC halves of CPU-02, CPU-03, CPU-05 moved to Phase 20 in ROADMAP and REQUIREMENTS"
affects: [19-11, 19-12, 19-13, 20]
key-files:
  modified:
    - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-BASELINE.md
    - .planning/ROADMAP.md
    - .planning/REQUIREMENTS.md
key-decisions:
  - "Surface B over A is 1.377 against the pre-registered 1.15: rule 1 fails outside the noise, and the pre-registered allowance says rules 1 to 3 have no redesign path, so no redesign was tried and dec_decision is move"
  - "The plan's Task 2 text says any exceeded bound allows one redesign; the original 19-06 paragraph restricts it to rules 4 and 5. The original rule was applied (threat T-19-29)"
  - "CPU-02 and CPU-03 were reopened (unchecked, traceability Partial) because their DEC halves now live in Phase 20"
requirements-completed: [PROBE-02]
duration: 25min
completed: 2026-12-02
status: complete
commits: 2
plan_head_before: df36be08b7c74ddb67cc8fc7e4edc799d0d0d418
plan_head_after: 4786a573779028ab4b0e6036918c369dfd24630d
actuals:
  tokens: 14000
  tasks: 2
  commits: 2
---

# Phase 19 Plan 10: Hot-loop candidate comparison Summary

The candidate tree failed the pre-registered surface bound (B over A 1.377 against 1.15), so `dec_decision: move` is recorded and DEC, with CPU-04, moves to Phase 20.

## Measurement

Twelve interleaved single-round invocations of 15 samples (six A/A, six candidate, alternating), pooled minima over 90 samples each, `nice -n 10`, headless, load 3.78 to 4.38 (one-minute, coarse). A/A of the same sitting valid: surface 1.013, store_loop 0.969, si_guest 1.033, all within the 1.10 noise condition.

| Workload | A min ns | B min ns | Ratio or ns/instr | Bound | Result |
|---|---|---|---|---|---|
| surface | 3208 | 4417 | 1.377 | 1.15 | FAIL |
| store_loop | 1641083 | 1856833 | 1.131 | 1.20 | pass |
| si_guest | 565917 | 641625 | 1.134 | 1.15 | pass |
| int_ee0 | n/a | 658417 | 1.026 x si_guest | 1.20 | pass |
| int_isr | n/a | 570917 | 0.867 x int_ee0 | 1.5 | pass |

Every one of the six surface candidate rounds is at least 1.124, above the largest A/A round (1.110), so the failure is outside the noise. The surface window is about 3 microseconds (about 1.2 microseconds absolute added cost per advance).

## Branch taken

No redesign (the pre-registered allowance covers rules 4 and 5 only). Fallback applied: ROADMAP Phase 19 (phase-list bullet, Goal, Requirements line, criteria 2, 5 and 6, planning notes, plan-list line, Current Position) and Phase 20 (title, phase-list bullet, Goal, Requirements gain CPU-04, new criterion 6, planning note: the first plan is the decrementer); REQUIREMENTS (CPU-02, CPU-03, CPU-04 row, CPU-05, placement note). Coverage counts unchanged (20 total, 20 mapped). `src/`, `include/`, `tests/` untouched; gate row 19c untouched; `tools/check.py` untouched. Both canonical lanes pass.

## Deviations from Plan

Plan Task 1 asked for 5 rounds of 9 samples; the pre-registered rule requires at least six rounds of 15, which is what was run (stricter, rule governs). Plan Task 2 allows a redesign on any failed bound; the original rule does not for rule 1, so none was taken. No code, bench-tool or tolerance changes.

## Known Stubs

None.

## Notes for the orchestrator

STATE.md plan counter reads one ahead (19-14 ran out of order); left to the standard commands. 19-11 is deferred to Phase 20 by this decision; 19-12 and 19-13 must not assume DEC.

## Self-Check: PASSED
