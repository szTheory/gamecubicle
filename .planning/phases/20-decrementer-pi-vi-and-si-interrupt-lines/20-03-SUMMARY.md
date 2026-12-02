---
phase: 20-decrementer-pi-vi-and-si-interrupt-lines
plan: 03
subsystem: interrupt-decrementer
tags: [decrementer, hot-loop, bench, stage-19c, oracle, partitions]
requires: [20-02]
provides:
  - "post-DEC hot-loop verdict and dec_cost_decision: proceed in 20-BENCH.md"
  - "tests/int_dec_api.c, CTest int_dec_api, stage 19c with the ten floor names and the exit-42 control"
  - "oracle rows int_dec_latch_main/int_dec_sign_main and scenarios dec_latch, dec_prio_guest, dec_sign_refused (separate model amendment)"
affects: [20-04, 20-05, 20-07, 20-08]
key-files:
  created:
    - tests/int_dec_api.c
  modified:
    - tools/irq_reference.py
    - CMakeLists.txt
    - fixtures/si-stages.txt
    - .planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-BENCH.md
    - .planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-ORACLE-SOURCES.md
key-decisions:
  - "Stage programs are built in the test from tagged word bases (lis, ori, mtspr, nop) for the parameterized write values; only the two guest programs with fixed shape became oracle rows"
  - "The stall across 2^32 epochs is proved on the pure functions of src/interrupt.h because no seam moves the clock without rebasing"
requirements-completed: [CPU-02, CPU-03, CPU-04, CPU-05]
duration: 70min
completed: 2026-12-02
status: complete
commits: 3
plan_head_before: c178769
plan_head_after: ecaf3106ec444f5b6cc165d622e9ccdef8d3a102
actuals:
  tokens: 60000
  tasks: 2
  commits: 3
---

# Phase 20 Plan 03: Post-DEC hot-loop verdict and stage 19c Summary

The hot-loop rule holds with the decrementer present (`dec_cost_decision: proceed`), and stage 19c (`tests/int_dec_api.c`, ten floors, wrong-result control, DEC-deadline partitions) is landed with both canonical lanes green.

## Outcome

- Task 1 (commit a202d2b): frozen procedure, one sitting, six A/A and six candidate invocations of 15 samples under `nice -n 10`, working tree equal to c178769 in `src/` and `include/`. Verdict printed by `tools/bench_verdict.py`: `BENCH_VERDICT rule1=pass rule2=pass rule3=pass rule4=pass rule5=pass noise=valid decision=proceed`. Ratios: surface B/A 1.000 (bound 1.15), store_loop 1.048 (1.20), si_guest 0.995 (1.15), int_ee0 / si_guest 1.094 (1.20), int_isr / int_ee0 0.869 (1.5); A/A noise: surface 1.000, store_loop 0.944, si_guest 1.092 (bound 1.10, 0.8% under). Host load was 8.2 to 8.6 (higher than plan 01's 2.5 to 4.7); the noise rule still passed. The exact `ISR_ENTRIES` check held for every int_isr sample. Line recorded: `dec_cost_decision: proceed 2026-12-02`. No source change in the task.
- Oracle first (commit 95f81c0, oracle only): rows `int_dec_latch_main` and `int_dec_sign_main`; scenarios `dec_latch`, `dec_prio_guest`, `dec_sign_refused`; five hand-derived known answers (self-test: 76 cases, 28 known answers, was 23); REQUIRED tags of `int_dec_api.c`. The oracle evaluator matched the hand derivations on the first run.
- Stage test (commit ecaf310): ten floor names exactly, 88 tagged values checked by `--check` (`IRQ_REF_PASS vectors=4 tags=88`), `--wrong-result` prints `EXPECTED_INT_DEC_WRONG_RESULT observed=33 expected=34` on stderr, exits 42, empty stdout. Cases: reset value (create, reset, latched request cleared by reset), closed-form reads (8 tagged reads including after the zero crossing), deadline edges (machine and pure level, one instruction either side for values 0, 1, 10), latch no cancel (taken once at 0x900, no re-entry), sign-bit refusal (retired, pc, hash, snapshot and ticks unchanged, sticky), rebase seam (not-yet-reached, unsettled-pending and many-epoch jumps, refused jump unchanged), priority (external first, held, taken after the EE-restoring rfi, external first again), stall (1, 2, 3 epochs on the pure functions), forms refusals (every single-bit neighbour of both DEC words, SPR-field neighbours, four legacy profiles) and split cut at the deadline (tracer, latch and priority scenarios: cuts at each entry fetch and one either side, one-instruction partition, 64 seeded random partitions each).
- CMake target `int_dec_api`, sanitizer foreach entry and link options, TIMEOUT 10 by the measured rule (normal 0.04 s x3, sanitizer 0.80 to 0.90 s x3, the 10 s floor), pin line `19c` appended last, `--stage-controls` and `--preflight` pass. `tools/check.py` and `fixtures/original-sum.json` untouched.
- Gate: `python3 tools/check.py --build-dir build` and `python3 tools/check.py --build-dir build-sanitizers --sanitizers` both exit 0; the receipt lists `19c` in the landed stages (cold rounds: the CMake edit forced a cold rebuild, 67 s and 68 s wall).

## Mutant controls

Scratch edits of `src/interrupt.h` (restored byte for byte, `git diff --quiet src` clean afterwards): (1) `intr_dec_write` clearing the latch made `int_dec_latch_no_cancel` and `int_dec_split_cut_deadline` fail; (2) settle advancing the anchor by one crossing instead of whole epochs made `int_dec_stall_one_request` fail; (3) DEC tested before the external line made `int_dec_priority_external_first` and `int_dec_split_cut_deadline` fail. A first pass of mutants 2 and 3 reused a stale binary because the restore and the edit fell within one second (make mtime granularity); they were rerun with a one-second gap and a touch, and the first-run lesson is recorded here.

## Deviations from Plan

### Auto-fixed Issues

None needed: no defect was found in `src/`, so no `fix(20-03)` commit exists and the bench measurement was not repeated.

### Scope notes

- Programs for the parameterized write values (0, 1, 10, 0x7FFFFFFF, reads at several indexes) are built in the test from tagged word bases rather than oracle rows, because the rows would multiply for no extra independence; the two guest programs with a fixed shape became oracle rows `int_dec_latch_main` and `int_dec_sign_main`, and the `int_dec_main` and `int_dec_handler` rows of plan 02 are reused.
- The plan commit ledger of protocol 0c was not created; `plan_head_before` is the HEAD at plan start (c178769) and `commits: 3` was measured with `git rev-list --count c178769..HEAD` before the docs commit.
- The pre-existing uncommitted `.planning/state.json` change was left as found apart from the standard state commands.
- REQUIREMENTS.md traceability rows are handled in the final commit (see below); PI-01, PI-02, VI-01 and API-01 stay Pending.

## Auth gates

None.

## Known Stubs

None.

## Threat Flags

None. No new surface beyond tests and an oracle amendment; T-20-10 to T-20-13 are mitigated as planned (tagged oracle outputs, no edited expectations, partitions at the deadline, no gate edit).

## Self-Check: PASSED

Verified: `tests/int_dec_api.c` exists; commits a202d2b, 95f81c0 and ecaf310 are ancestors of HEAD; both canonical lanes exited 0 at the final code; the exit-42 control, the ten floor names, the pin line, the landing order, the CTest inventory entry, the no-gate-edit diff and the oracle-only amendment check all pass.
