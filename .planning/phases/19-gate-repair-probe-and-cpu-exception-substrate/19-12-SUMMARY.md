---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 12
subsystem: interrupt-delivery
tags: [split-invariance, partitions, wrong-split-control, storm-bound, stage-19s, dec-moved]
requires: [19-09, 19-10]
provides:
  - "tests/int_split_api.c (CTest int_split_api, stage 19s) with the eight floor cases and the --wrong-result and --wrong-split exit-42 controls"
  - "Oracle additions: VI first-boundary timing tags, split_boundary and split_storm scenarios, int_split_main row"
affects: [19-13, 20, 21]
key-files:
  created:
    - tests/int_split_api.c
  modified:
    - tools/irq_reference.py
    - CMakeLists.txt
    - fixtures/si-stages.txt
key-decisions:
  - "DEC-moved branch: only the non-DEC partitions (boundary-reaching instruction, EE-enable instruction, rfi, one-instruction, random) and the storm bound are implemented; the DEC-deadline cut belongs to 19c/Phase 20 as 19-10 rewrote CPU-05"
  - "CPU-05 left Pending in REQUIREMENTS.md: its DEC-deadline half is open in Phase 20, so completion tooling was run without requirement ids"
  - "The unsliced reference of a long scenario is the coarsest legal slicing (calls of at most GC_MAX_BUDGET = 4096), because gc_advance refuses a larger budget"
requirements-completed: []
duration: 55min
completed: 2026-12-02
status: complete
commits: 3
plan_head_before: 8705b09e220b990ccd576e41113477135b5de87e
plan_head_after: cfa06595c6fb0cb8fcdf104d247394df3ce20ea4
actuals:
  tokens: 14000
  tasks: 2
  commits: 3
---

# Phase 19 Plan 12: Split Invariance Summary

Stage 19s proves that interrupt delivery does not depend on where the host cuts a run into advance calls, with explicit cuts at the VI-boundary-reaching instruction, the EE-enabling mtmsr and the rfi, plus a one-instruction partition, 64 seeded random partitions per scenario, a wrong-split control and the unacknowledged-line storm bound. The engine passed every case on the first correct run; no `src/` change was needed.

## Branch taken

19-10 recorded `dec_decision: move` and 19-11 was deferred, so there is no decrementer and no stage 19c. The plan's own text keeps 19s independent of DEC; the DEC-deadline partition cases (`int_dec_split_cut_deadline`) are 19c/Phase 20 work. The stage list lands `19s` after `19d` (the admission contract's "DEC moved" order). The check receipt shows landed stages through `19s`.

## What was built

- **Oracle amendment** (`model amendment: VI first-boundary timing...`, touches only `tools/irq_reference.py`): derives the first half-line boundary from 486 MHz / 13.5 MHz = 36 ticks per sample and an 858-sample NTSC line (429-sample half-line), so the boundary is at tick 15444 and the instruction that reaches it is retired number 5148 (K = 3). Adds the `split_boundary` scenario (line raised at 5102, dropped at 5152, handler addi+rfi pairs, so the boundary-reaching instruction is a handler rfi), the `split_storm` scenario (line held, 8192 retired, crosses the boundary), and the `int_split_main` row (EE set then a branch to itself). Oracle self-test passes (cases=74, known_answers=20).
- **Test** `tests/int_split_api.c`: a partition is a list of retired counts at which a call ends; the scenario's own line events also end calls, so every partition contains the mandatory event cuts. Compares registers with pc, the interrupt snapshot (MSR, SRR0, SRR1, line, taken counters), the state hash, guest ticks and a 64-byte RAM window at the program and at the vector.
  - `int_split_cut_boundary`: cuts one before, at and after retired count 5148 singly, as a triple and a pair, plus wider neighbourhood and raise/drop neighbours; checks the entry count and the tick identity at the call ends 5147, 5148, 5149.
  - `int_split_cut_ee_enable`: cuts around the mtmsr with the line pending; at the call end after the mtmsr nothing is taken, one instruction later the handler is entered.
  - `int_split_cut_rfi`: line dropped before the rfi (tracer), line asserted (level re-entry) and SRR1 cleared (rfi_clear).
  - `int_split_one_instruction`: every call retires one instruction, five scenarios including the 5160-instruction boundary scenario.
  - `int_split_random`: 64 seeded xorshift partitions per scenario (densities 1/2, 1/8, 1/64, 1/512), five scenarios.
  - `int_split_wrong_split`: the line raise moved one instruction late changes the outcome (tracer SRR0 and entry count; boundary scenario at the call end before the boundary-reaching instruction, because its end states converge).
  - `int_split_storm_ticks`: budgets 1, 17, 4096 and 16 random partitions of 64 budgets each over 8192 retired; each call retires exactly its budget, ticks equal 3 x retired, entry count equals retired minus 3 at every call end, final states equal across partitions.
  - `int_split_static_assertions`: compile-time `GC_INT_ENTRY_TICKS == 0`, the one-boundary inequality 3 x GC_MAX_BUDGET < 36 x 429 with the literals tagged, plus a run-time check that the largest call from tick 0 stops before the first boundary and 5148 retired reaches it.
  - `--wrong-result` and `--wrong-split`: stderr markers `EXPECTED_INT_SPLIT_WRONG_RESULT` / `EXPECTED_INT_SPLIT_WRONG_SPLIT observed=... expected=...`, exit 42, empty stdout.
- **Wiring**: CMake target `int_split_api` (alloc-test link, C17, warnings as errors, sanitizer compile and link entries), `19s` appended to `fixtures/si-stages.txt`.

## Cost record

| Lane | Runtime of int_split_api (3 runs) |
|------|-----------------------------------|
| normal (build) | 0.05, 0.05, 0.05 s |
| sanitizers | 0.95, 0.96, 0.98 s (first set); 0.82, 0.82, 0.86 s (second set) |

Host load average about 5 during the first set (one macOS arm64 machine, 2026-12-02). TIMEOUT 10 s is the repository rule's floor (4 x 0.98 s is under 10 s). Full canonical lane: normal CTest 2.59 s total, sanitizer CTest 8.42 s total. The one-instruction and random partitions were the cost items; no scenario shortening was needed.

## Verification

- `python3 -I tools/irq_reference.py --check tests/int_split_api.c` prints `IRQ_REF_PASS vectors=8 tags=82`; `--self-test` passes.
- `python3 tools/check.py --stage-controls`, `--preflight`, and both canonical lanes (`--build-dir build`, `--build-dir build-sanitizers --sanitizers`) pass; both receipts show 19s.
- Acceptance checks: both exit-42 controls, eight floor names present, `19s` once in `si-stages.txt`, landing order after 19d, TIMEOUT comment records load, every oracle commit after its adding commit starts with `model amendment`, no gate edit (`tools/check.py` and `fixtures/original-sum.json` unchanged since admission).

## Deviations from Plan

None - plan executed as written for the DEC-moved branch. The plan's wording about "if 19c lands" was resolved to the move branch as stated above.

## Limits and notes

- The test does not read the VI beam back (no seam exists into it from this test); it crosses the first boundary so boundary processing sits inside the slices under test. A mutant that breaks only VI state would not be caught here.
- The unsliced reference of a >4096-instruction scenario is itself cut at multiples of 4096; the one-instruction and random partitions compare against it, which is the intended property (any slicing agrees).
- REQUIREMENTS.md: CPU-05 stays unchecked/Pending (DEC-deadline half in Phase 20), CPU-02/CPU-03 Partial, CPU-04 Pending, exactly as 19-10 left them. The non-DEC half of CPU-05 is now evidenced by stage 19s.
- STATE.md plan counter reads off by one (19-14 ran out of order); not hand-edited by this plan.
- The pre-existing uncommitted `.planning/state.json` change was left alone.

## Known Stubs

None.

## Threat Flags

None.

## Self-Check: PASSED

Files tests/int_split_api.c, tools/irq_reference.py, CMakeLists.txt, fixtures/si-stages.txt exist; commits 7cddc18, ea57741 and cfa0659 are ancestors of HEAD.
