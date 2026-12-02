---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 09
subsystem: cpu-exception
tags: [delivery, EE-gate, SRR0, entry-masks, storm-bound, terminal-state, stage-19d, CPU-03]
requires: [19-08]
provides:
  - "intr_pending in src/interrupt.h: the one place the delivery priority order is written (EE, external, marked decrementer slot)"
  - "tests/int_delivery_api.c, CTest int_delivery_api, stage 19d landed in both lanes"
  - "oracle scenarios ee_clear, ee_vanish, srr0_b, srr0_bdnz, srr0_blr, storm3, reentry3, vfault, rfi_clear and emask_* (ten), event jump, bdnz and sc encoders, stage 19d program rows"
affects: [19-10, 19-11, 20, 21]
key-files:
  created:
    - tests/int_delivery_api.c
  modified:
    - src/interrupt.h
    - src/machine.c
    - tools/irq_reference.py
    - CMakeLists.txt
    - fixtures/si-stages.txt
key-decisions:
  - "The call site in gc_advance keeps the capability test (m->has_intr) as its hot-loop guard and makes one call, intr_pending, which tests EE then the external line then the decrementer slot; the slot contributes nothing until 19-11"
  - "Oracle scenarios that put the mtmsr at index 0 describe the model only (a guest cannot start with a loaded register); stage 19d uses scenarios with the three-word EE preamble, and REQUIRED for int_delivery_api.c now names sc_storm3_ext"
  - "Per-delivery SRR0/SRR1/MSR are observed by stopping one retired instruction after the oracle's delivery index; MSR after entry is asserted only where the handler's first word cannot change it"
requirements-completed: [CPU-03]
duration: 80min
completed: 2026-12-02
status: complete
commits: 5
plan_head_before: 500f633d6b60076fb65b802e8d61f23facee59bb
plan_head_after: 811435adccee36c9f86a1310ce95118fbb0e97a8
actuals:
  tokens: 40000
  tasks: 2
  commits: 5
---

# Phase 19 Plan 09: Delivery rules, stage 19d Summary

The pending-vector selection is a single function and the delivery rules of CPU-03 (EE gate, SRR0 at the next instruction in program order, entry masks, zero cost, level re-entry, storm bound, terminal state, sticky other faults, vector content fault) are proved by `int_delivery_api` against oracle scenario outputs in both canonical lanes.

## What was built

- `src/interrupt.h` and `src/machine.c`: `intr_pending(const gc_intr *)` returns the vector to take or 0, in the locked order. The delivery site in `gc_advance` is one flag test and one call, still the only place delivery is decided, still after the terminal-state loop condition and before the fetch. Behavior unchanged; audited: positive budget in a terminal state delivers nothing, budget zero returns before the loop, entry bumps one taken counter and writes SRR0, SRR1, MSR and pc only. The entry-tick comment now states that entry adds no ticks and names the 24-tick slack of the one-boundary proof.
- `tests/int_delivery_api.c`: ten floor cases (`int_delivery_ee_gate`, `_srr0_cases`, `_entry_masks`, `_zero_cost`, `_level_reentry`, `_storm_bound`, `_terminal_state`, `_other_faults_sticky`, `_vector_content_fault`, `_ee_enable_timing`), 4321 checks. 285 tags and 11 rows checked by the oracle (`IRQ_REF_PASS vectors=11 tags=285`). Scenario outputs, line events and rows are emitted by a generator that reads the oracle; every case also re-runs its scenario with a call boundary at every retired count and requires identical machine state. The storm case runs budgets 1, 17 and 4096 and asserts exactly budget retired per call, ticks three times retired, and entries equal to retired minus the first delivery index. `--wrong-result` prints `EXPECTED_INT_DELIVERY_WRONG_RESULT observed=32768 expected=32769`, exit 42, empty stdout.
- CMake target with TIMEOUT 10 (0.03 s normal, 0.50 to 0.51 s under ASan/UBSan, three runs each; the 10 s floor applies). `19d` appended to `fixtures/si-stages.txt`.

## Verification (newly executed)

- Task 1: normal lane green before its commit. Final: `--stage-controls`, `--preflight`, `--build-dir build` and `--build-dir build-sanitizers --sanitizers` all pass; receipt lists 19d; 18 of 18 CTest in both lanes; oracle self-test (74 cases) and `--check-history` pass.
- Engine mutants (each reverted before any commit) caught by this test: EE gate removed, SRR0 off by 4, entry keeps EE, entry costing 3 ticks, delivery one fetch late (found by the cut-invariance check), delivery in a terminal state.
- Gate unedited since the 19-02 admission (`tools/check.py`, `fixtures/original-sum.json`).

## Deviations from Plan

### Model amendments (plan-permitted, scenarios and encoders missing)

Four commits, each subject starting `model amendment` and touching only `tools/irq_reference.py`: `c3d1451` (scenarios, `jump` event, `bdnz` encoder, program rows, REQUIRED for this file), `14d2369` (`sc` encoder), `6b7ed70` (`ee_vanish`). No existing oracle value changed. Reason: the catalog's `storm`, `reentry`, `enable_pending` and `entry_line` put the mtmsr at instruction index 0, which no guest program can execute (registers start at zero), and the plan's SRR0, vector-fault and EE-clear cases had no scenario.

### Plan wording adjusted

The plan asks the selection function to test the capability flag first. The flag stays at the call site as the hot-loop guard (the legacy profiles never call the function); the function tests EE then sources. The locked order is unchanged and is stated in both comments.

## Known Stubs

None. The decrementer slot in `intr_pending` is a marked empty slot by design; 19-11 fills it and the priority-against-DEC rule is proved there.

## Threat Flags

None. T-19-25 (storm bound at budgets 1, 17 and 4096), T-19-26 (SRR0 across sequential, b, bdnz, blr, enable-timing and every call boundary), T-19-27 (terminal state and other faults unchanged, counters zero) and T-19-28 (zero-cost identity at every call boundary) mitigated as planned.

## Notes for the orchestrator

- STATE.md plan counter may read one ahead because 19-14 ran out of order; not hand-edited.
- Pre-existing uncommitted `.planning/state.json` change left untouched.
- The tag-heavy block of `tests/int_delivery_api.c` is generated from the oracle (marked BEGIN/END generated); regenerate rather than edit by hand if the catalog changes.

## Self-Check: PASSED
