---
phase: 21-isr-guest-controls-and-installed-evidence
plan: 02
subsystem: tests
tags: [irq_unit_api, stage-21u, oracle-tagged-literals, hang-guards, legacy-profile-refusal]
requires:
  - phase: 21-isr-guest-controls-and-installed-evidence
    provides: plan 21-01 oracle amendments and 21-ORACLE-MAP.md (floor to oracle id map)
provides:
  - "tests/irq_unit_api.c: the 17 stage 21u floors as hand-assembled guest controls, every expected value an oracle-tagged literal"
  - "CMake irq_unit_api block (ctest TIMEOUT 10), both sanitizer lists, pin line 21u, landed together with the marker in one commit"
affects: [21-03, 21-04, 21-05, 21-06]
status: complete
actuals:
  tokens: 60000
  tasks: 2
  commits: 1
plan_head_before: 53d57e920d821a34adc9b4143c4572685ba463d3
plan_head_after: 70d25cf
tech-stack:
  added: []
  patterns: ["expected values as one generated define per oracle id (K_<ID>), rows and line events generated from the oracle", "device scenarios run by plain gc_advance with probes at oracle retired counts"]
key-files:
  created:
    - tests/irq_unit_api.c
  modified:
    - CMakeLists.txt
    - fixtures/si-stages.txt
key-decisions:
  - "Wrong-profile floor compares registers and guest time (state hash of a profile without the interrupt capability is the documented constant 0, asserted as such) and uses an interrupt-profile twin run to the refused index for the oracle's MSR and delivery count"
  - "rfi alignment floor places four nop words at 0x80003140 through an extra DOL section: the oracle row does not say what is at the aligned target, only that the run keeps going, and the emulator stops on a zero word"
requirements-completed: []
duration: 55min
completed: 2026-12-03
---

# Phase 21 Plan 02: Stage 21u unit controls Summary

Stage 21u is landed complete in one commit (`70d25cf`): 17 floors, all passing in both canonical lanes, expected values traced to oracle ids of 21-ORACLE-MAP.md (`--check`: `IRQ_REF_PASS vectors=25 tags=218`).

## Results

- Floors (contract order, all passed in both lanes): ee0_no_delivery, ee_set_with_pending, vector_ext, vector_dec, srr0_next_instr, srr1_msr_roundtrip, rfi_target_alignment, level_ack_missing, level_ack_one_of_two, dec_edge, mask_off, ext_over_dec, reset_state, split_invariance, late_enable_hang_guard, starved_isr_guard, wrong_profile_refusal. Receipt: `21u` in `si_stages_landed`, `si_inventories.irq_unit_api` = 17 in both reports.
- Controls: `--wrong-result` exits 42 with empty stdout and one stderr line `EXPECTED_IRQ_UNIT_WRONG_RESULT observed=2147496208 expected=2147496209`. A scratch copy with the `sc_srr0_b_d0_srr0` literal changed makes only `irq_unit_srr0_next_instr` fail. Changing the first tagged literal by 4 gives one oracle problem line.
- Lanes (both cold, because CMakeLists.txt changed; one host `Darwin arm64`, load about 5): normal `timings.total_seconds` 69.11 s (wall 69.2 s), sanitizer 84.02 s (wall 84.1 s), both exit 0. Test runtimes: irq_unit_api 0.01 s normal, 0.22 s under ASan/UBSan, against the 10 s safety-net timeout (a net only; the guards stop at the retire budget). The split-invariance case dominates (about 57,000 checks).
- Frozen files and src: `git diff` against admission commit 1524fa4 for tools/check.py and fixtures/original-sum.json is empty; src and include are unchanged from 2e68a2d.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Tail nops at the aligned rfi target**
- **Found during:** Task 1 (first scratch run of the rfi alignment floor).
- **Issue:** the oracle scenario continues at 0x80003140, outside the 6-word main row; the emulator stops with an unsupported-instruction stop on the zero word there, while the oracle model keeps going over zero memory.
- **Fix:** the test image gets a fourth DOL text section of four nop words at the oracle's aligned target (`scn.tail_at`). The oracle row set and scenario are unchanged; no oracle edit was needed. The retired count, pc, MSR and SRR0 expectations still come from the oracle.
- **Files modified:** tests/irq_unit_api.c.
- **Commit:** 70d25cf.

Otherwise the plan ran as written; no checkpoint, auth gate or package install. No implementation-versus-oracle disagreement was found.

## Notes for the next plans

- The test file is generated: its rows, line events and `K_<ID>` defines were produced by a throwaway script (kept out of the repository) from `tools/irq_reference.py`; the checked-in file is the artifact and `--check` is the arbiter. A new expected value needs its id in the oracle first.
- The legacy-profile refusal on all four legacy profiles stops with GC_UNSUPPORTED at the mtmsr (retired 2); that stop value is a public-interface observation, not an oracle output.
- The mutant campaign (plan 21-06) can use the provisional primary cases of 21-ORACLE-MAP.md; the 17 case names are the frozen ones.
- GUEST-02 is not complete (it completes in plan 21-06); no requirement was marked.

## Known Stubs

None.

## Threat Flags

None. The plan adds only a test program and its build wiring.

## Self-Check: PASSED

- tests/irq_unit_api.c exists and is committed; commit 70d25cf holds exactly CMakeLists.txt, fixtures/si-stages.txt and tests/irq_unit_api.c.
