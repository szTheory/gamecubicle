---
phase: 20-decrementer-pi-vi-and-si-interrupt-lines
plan: 06
subsystem: interrupt-oracle
tags: [oracle, vi-schedule, si-schedule, brute-force, clock-jump, scenarios, labels]
requires: [20-05]
provides:
  - "oracle: VI DI-raise and SI poll/transfer closed forms with half-line stepping brute forces, wired into --self-test with an off-by-one control"
  - "oracle: evaluator extension (clock, spin and device events) that derives the external line through vi_line, si_line, pi_cause and ext_line"
  - "oracle: the scenario catalog stage 20l asserts (lines_di0..3, lines_or, lines_disabled, lines_mask_zero, lines_ee_gate, lines_reentry_noack/ack, lines_6c_access/noop, lines_si_tc/_nomask, lines_si_poll/_nomask, lines_split_nominal/reprogrammed) and lines_idle for stage 20n"
  - "oracle: REQUIRED sets for int_lines_api.c (68 tags) and int_state_api.c (32 tags), schedule tag patterns and ten new labels"
affects: [20-07, 20-08]
key-files:
  created: []
  modified:
    - tools/irq_reference.py
    - .planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-ORACLE-SOURCES.md
key-decisions:
  - "Timing registers apply from the next field start (VI document), not the next half-line boundary as the plan text says; the document governs, logged as label vi_timing_latch_field_start"
  - "The DI compare width at a field-start boundary of a reprogrammed field is not fixed by the document: the oracle refuses such schedules (label vi_field_start_compare_width) and the scenarios avoid them, so no checkpoint was needed"
  - "The clock-jump rule is implemented literally (label vi_clock_jump_reanchor): a jump re-anchors the current half-line even when J equals the unjumped tick; the jump does not advance the beam position, so the split scenarios bound their length with two sources and a jump between the raises rather than by skipping half-lines"
requirements-completed: []
duration: 95min
completed: 2026-12-03
status: complete
commits: 7
plan_head_before: 201974c
plan_head_after: 5f3ed3162535308f8da9db612d22dac5eeb336e5
actuals:
  tokens: 25000
  tasks: 2
  commits: 7
---

# Phase 20 Plan 06: Oracle catalog for the device lines Summary

The independent oracle now holds the schedules, scenarios, labels and REQUIRED sets that stages 20l and 20n will assert, with each closed form cross-checked against a half-line stepping brute force. Nothing under src, include or tests moved. Both canonical lanes are green (normal and ASan/UBSan, exit 0 at the final tree). This plan completes no requirement (PI-01, PI-02, VI-01 and API-01 stay Pending).

## Outcome

- Counters (6bc6722, docs): plan-06 start commit 201974c, 93 cases, 7 vi_/si_line_ labels, 13 prefixed labels recorded before any change.
- Model amendment 1 (9e5444f, oracle only): timing regimes (`vi_regime`: width and field lengths from HTR0 low, VTR, VTO, VTE per the VI document), the brute force `vi_half_lines`/`vi_brute_raise_ticks` and the closed form `vi_di_raise_ticks` with one optional clock jump (R, J), `vi_fetch_index`, the SI poll schedule (`si_poll_ticks` against `si_brute_poll_ticks`) and transfer completion. Grids in the self-test: VCT 1, 2, 3, 263, 264, 525; HCT 1, at and above each width; widths 342, 429, 511 plus a clamped 300 and two reprogrammed regimes; five jump settings; SI X in 0, 1, 7, 8, 246, 300, 1023 with EN 0, 1, 0xF and four store ticks. A mutated closed form (one tick off) is caught by 615 grid failures. Six new labels, seven known answers derived by hand from the documents' worked examples (30,888, 8,108,100, 16,216,200, 16,247,088; 14,571,900 for HLW 342; the SI poll ticks 8,339,760, 15,938,208, 8,292,780, 14,350,284). Self-test 93 -> 102 cases.
- Model amendment 2 (7a6b185, oracle only): `evaluate` gains `clock`, `spin` (fast-forwarded branch-to-self runs) and the `dev_*` device events; the external line is derived from DI status and enable, the PI mask and SI state through the oracle's own formulas. Existing scenario outputs, known answers and the six existing test checks are unchanged.
- Model amendment 3 (f1fba2a, oracle only): hand-assembled rows `int_lines_*`, the scenario catalog, tag patterns (`di_fetch_v.._h.._w.._n..`, `di_tick_*`, `si_poll_fetch_x.._w.._n..`, `si_poll_tick_*`), jump tags, four labels (`vi_level_reentry_without_ack`, `vi_disabled_source_status_readable`, `vi_di_store_clears_status_only`, `pi_mask_zero_blocks_line`), REQUIRED sets. Twelve more known answers, hand-computed (for example: single DI0 to DI3 raises at 10,296, 20,592, 30,888 and 41,184; split nominal raises at 10,296 and 20,696 with 70,924 ticks and time base 5,910; split reprogrammed raises at 2,706,804 and 2,715,108 with 8,224,660 ticks and time base 685,388). Self-test 102 -> 114 cases, 57 known answers.
- Docs commits (75419db, 4565c4f, 5f3ed31): sources, per-fact table and the counters section in `20-ORACLE-SOURCES.md`.

## Verification

- `python3 -I tools/irq_reference.py --self-test`: `IRQ_REF_SELFTEST_PASS cases=114 known_answers=57` (plan start 93; about 2.5 s).
- `--check-history`: `IRQ_REF_HISTORY_PASS`; `--check` passes for the six existing interrupt tests (tags 143, 77, 285, 82, 30, 88).
- `--labels`: 16 vi_/si_line_ labels (start 7) and 23 prefixed labels (task 2 start 19, plan start 13); `vi_clock_jump_reanchor`, `vi_level_reentry_without_ack`, `vi_disabled_source_status_readable` and `pi_mask_zero_blocks_line` present; every REQUIRED tag of both new groups resolves.
- All three model amendment commits touch only `tools/irq_reference.py`; `git diff 201974c -- src include tests tools/check.py fixtures/original-sum.json` is empty; the oracle imports only the standard library and opens no src or tests file.
- `python3 tools/check.py --build-dir build` and `python3 tools/check.py --build-dir build-sanitizers --sanitizers`: both exit 0.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Self-test runtime**
- **Found during:** Task 1
- **Issue:** the new grids ran again for each of the six mutant parameter sets, taking 14 s.
- **Fix:** the grid functions are cached with `functools.lru_cache` (they do not depend on the delivery parameters); the self-test is back to about 2.5 s.
- **Files modified:** tools/irq_reference.py
- **Commit:** 9e5444f

**2. [Rule 1 - Bug] Disabled-source scenario would have cleared its own status**
- **Found during:** Task 2 design
- **Issue:** an enabling store with bit 15 clear clears the DI status (VI document), so the "enable set later" case would never assert.
- **Fix:** the enabling store carries bit 15 (0x9002); the rule is labeled `vi_di_store_clears_status_only` and the scenario's guest row uses it.
- **Files modified:** tools/irq_reference.py
- **Commit:** f1fba2a

### Plan wording versus documents (not a defect of the oracle)

- The plan says a guest-written width applies "at its next boundary"; the VI document says the timing registers apply at the next field start. The oracle follows the document (label `vi_timing_latch_field_start`).
- The plan says the jump bounds the split scenarios' length. By the project-defined rule the position within the frame is not advanced, so a jump cannot skip half-lines. Both scenarios use two sources (DI0 and DI1) with the jump between the raises; the reprogrammed scenario still needs about 2.7 million guest instructions, because field 0 is always nominal and the reprogrammed timing starts with field 1. Plan 07 must account for that cost in its partition runs (the one-instruction partition and the sanitizer lane).

Otherwise the plan executed as written. No checkpoint was needed: every rule the closed forms use is fixed by the VI and SI documents, and the one unfixed combination (compare width at a reprogrammed field start) is refused and avoided.

## Hand-off notes for plan 07 and plan 08

- Rows are named `int_lines_*` (plus the existing `int_vi_*`, `int_si_*`, `int_split_main`); a test must use them by name with the oracle words. Scenario fields available through `sc_<scenario>_<field>`: `d<k>_vec|before|srr0|srr1|msr|cause`, `p<k>_msr|srr0|srr1|dec|intsr|intmr|pending|ext|dectaken|di0..di3`, and the simple fields (`ext`, `dec`, `retired`, `ticks`, `tb`, `msr`, `srr0`, `srr1`, `pc`, `deliveries`, `pending`, `cause`).
- The clock jump inputs are tags (`lines_jump_nominal_retired/_tick`, `lines_jump_reprog_retired/_tick`); the reprogrammed program stores VTR 0x0046 and HTR0 low 342 (tags `vi_reprog_vtr`, `vi_reprog_hlw`, `vi_reprog_field_length`).
- The SI read-status scenarios need the pad attached through the public pad API (a standard pad on port 0) so the poll succeeds.
- If a stage case disagrees with the oracle, it is a defect or a labeled dated amendment by its own commit, never an edit to match.

## Known Stubs

None (oracle-only plan; no UI or data stubs).

## Threat Flags

None (no code outside the oracle changed).

## Self-Check: PASSED

- tools/irq_reference.py and 20-ORACLE-SOURCES.md present; commits 9e5444f, 7a6b185 and f1fba2a (model amendments) and 6bc6722, 75419db, 4565c4f, 5f3ed31 (docs) are ancestors of HEAD.
