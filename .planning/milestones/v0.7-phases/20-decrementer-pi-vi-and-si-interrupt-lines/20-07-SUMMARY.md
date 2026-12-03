---
phase: 20-decrementer-pi-vi-and-si-interrupt-lines
plan: 07
subsystem: interrupt-tests
tags: [stage-20l, pi, vi-line, si-line, level-reentry, vi-6c, split-invariance, wrong-split, labels]
requires: [20-06]
provides:
  - "tests/int_lines_api.c: stage 20l with the ten floor cases, wrong-result and wrong-split controls and a label table (--labels)"
  - "CTest int_lines_api, sanitizer entries, measured TIMEOUT, pin line 20l after 19c"
  - "oracle: probe retired-count tag p<k>_n and the reset-enabled DI0 and DI1 model with label vi_di_reset_enables"
affects: [20-08]
key-files:
  created:
    - tests/int_lines_api.c
  modified:
    - CMakeLists.txt
    - fixtures/si-stages.txt
    - tools/irq_reference.py
    - .planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-ORACLE-SOURCES.md
key-decisions:
  - "The label table is printed by `int_lines_api --labels`, not by the default report: the frozen gate admits exactly name, checks and status per case, so a labels key in the default report fails validate_report (REVISION note, no gate edit)"
  - "Oracle gap found by the first stage run: the VI document resets DI0 and DI1 to enabled, so the VI cause bit is set at the SI poll entry; fixed by a labeled model amendment, not by editing an expected value"
  - "The second-frame DI0 check runs a variant of the oracle row with two inserted words that clear DI1 (reset-enabled, would storm at the frame wrap); the raise index is a tick rule so insertion does not move it"
requirements-completed: [PI-01, PI-02, VI-01]
duration: 150min
completed: 2026-12-02
status: complete
commits: 4
plan_head_before: 1de54c6598a3ff7d9f2271fdb7bcaab3b580362e
plan_head_after: 7d5ab7795497dccf709aa2721bdc2d0ada7cd0f9
actuals:
  tokens: 30000
  tasks: 2
  commits: 4
---

# Phase 20 Plan 07: Stage 20l interrupt lines Summary

Stage 20l is landed: `tests/int_lines_api.c` proves PI cause and mask, the VI and SI lines, level re-entry, the VI 0x6C register and device-line split invariance at nominal and reprogrammed timing against the independent oracle. Both canonical lanes are green (normal and ASan/UBSan, exit 0), with `PASS: SI stage table (landed [... '19l', '19c', '20l'])`. PI-01, PI-02 and VI-01 are complete; API-01 stays Pending until plan 08.

## Outcome

- Commits: 9142c55 (model amendment, probe tag), cfd39a2 (model amendment, reset DI state), 1eb2c91 (the feat commit: test, CMake target, sanitizer entries, TIMEOUT, pin line), 7d5ab77 (docs, oracle source log). Both amendment commits touch only `tools/irq_reference.py`.
- The test: 10 floor cases, 32 oracle rows and 584 tagged values checked by `python3 -I tools/irq_reference.py --check tests/int_lines_api.c` (`IRQ_REF_PASS vectors=32 tags=584`); every REQUIRED tag present. Case check counts: pi_registers 68, pi_width_matrix 581, pi_legacy_faults 1240, vi_line 1833, si_line 1495, level_reentry 92, vi_6c 433, split_invariance 14,650,529, wrong_split 1261, labels 325.
- Split invariance: nominal and reprogrammed (HLW 342, VTR 0x0046) scenarios, each with two device raises, the acknowledging handler and one forced clock jump through `gc_test_time_set_ticks`; partitions of one instruction (with the delivery-rule invariants read at every call end), 17, 4096, 4095, 1000 and seeded random (16 rounds nominal, 4 reprogrammed), all equal to the single-call run, which equals the oracle's tagged outputs. The reprogrammed scenario needs 2,715,120 retired instructions.
- Controls: `--wrong-result` prints `EXPECTED_INT_LINES_WRONG_RESULT observed=70924 expected=70925`; `--wrong-split` (clock jump applied one instruction late) prints `EXPECTED_INT_LINES_WRONG_SPLIT observed=70921 expected=70924`; both exit 42 with empty stdout.
- Label table: 24 ids with kinds from `--labels`; the registry comparison (prefixes pi_, vi_, si_line_, int_state_) is equal.

## Measured run times

One macOS arm64 machine, 2026-12-02, load average about 6.4. Timings taken after the cold rebuild the CMake edit forced (the gate runs that built the target are not counted).

| Lane | Run 1 | Run 2 | Run 3 |
|------|-------|-------|-------|
| normal | 0.18 s | 0.18 s | 0.18 s |
| ASan/UBSan | 0.96 s | 0.95 s | 0.96 s |

TIMEOUT = max(10 s, ceil(4 x 0.96 s)) = 10 s, the floor (figures and date are in the CMake comment). Coverage was not reduced: the one-instruction partition of the reprogrammed scenario (about 2.7 million calls) is run in full. Gate wall time for the sanitizer lane was about 69 s in total, the normal lane about 14 s on the cold build.

## Mutant evidence (scratch copies of src, not committed)

Five single-edit mutants of the library were run against the finished test; all five fail it: a PI cause store that writes the mask (int_pi_registers), the DI enable bit ignored in the line (int_vi_line), a zero PI mask treated as all ones (int_vi_line), the VI boundary slicing removed so processing waits for the call end (int_lines_split_invariance), and the clock jump not re-anchoring the next boundary (int_lines_split_invariance and others).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Oracle gap: reset-enabled DI0 and DI1**
- **Found during:** Task 1, first full run (int_si_line: the poll entry cause was 0x10108 against the oracle's 0x10008).
- **Issue:** the VI profile document resets DI0 to enable set (line 263, column 430) and DI1 to enable set (line 1, column 1); the oracle assumed all four sources disabled at reset. The read-status scenarios run past the DI0 raise tick 8,108,100, so the VI bit is in the cause. The implementation follows the document.
- **Fix:** labeled model amendment cfd39a2 (2026-12-02): reset table in the device evaluator, the DI0 status event in `lines_si_poll` and `lines_si_poll_nomask`, label `vi_di_reset_enables`, the hand-derived known answer updated (cause 0x10108 and 0x10100). The six existing interrupt tests still pass `--check`; no other scenario output changed.
- **Files modified:** tools/irq_reference.py
- **Commit:** cfd39a2

**2. [Rule 1 - Bug] Test-side faults found while debugging, not implementation defects**
- `lbz` is outside the instruction subset (stop GC_UNSUPPORTED, not a memory fault), so the byte forms are stores only (`stb`, as in the earlier PI test); the test's first width list was wrong.
- A second-frame check of DI0 collided with the reset-enabled DI1 firing at the frame wrap (see above); it now runs a variant that clears DI1.

### Plan wording versus the frozen gate (REVISION note, no gate edit)

**3. [Rule 3 - Blocking] Label table cannot ride in the default report**
- `validate_report` in the frozen `tools/check.py` requires exactly the keys name, checks and status per case, so a `labels` array in the default report fails the lane (observed: `FAIL: failed/skipped/malformed case`). The plan's acceptance command reads the labels from `build/int_lines_api` directly.
- **Fix:** the table is printed by `build/int_lines_api --labels` (same report with `labels` and `kinds` added to the labels case); the registry comparison uses that command. All other acceptance commands run as written. `tools/check.py` and `fixtures/original-sum.json` are untouched (`git diff a24d49f` empty).

### Other notes

- `si_poll_fetch_x246_w342_n0` (REQUIRED) has no machine counterpart, because a guest cannot start a run at the reprogrammed width. The test uses it only to show that the closed form depends on the width (an oracle-internal check, labeled as such in the test).
- Fixes needed in `src/`: none. No implementation defect was found by stage 20l.

## Finding for the Phase 21 guest

DI1 resets enabled (target line 1, column 1) and DI0 resets enabled (line 263, column 430). A guest that enables the PI VI mask and acknowledges only the source it programmed gets an interrupt from the other one (DI1 at the first frame wrap, 5,405,400 retired instructions after reset), and a DI1 status nobody acknowledges storms until acknowledged. Programs that use the VI line should clear or acknowledge DI1 and DI0 first. The oracle now records the fact (`vi_di_reset_enables`).

## Known Stubs

None.

## Threat Flags

None (a test file, CMake wiring and oracle edits only; no new endpoint, auth path or trust boundary). Threat T-20-27 to T-20-31 mitigations are exercised: width matrix over every width, alignment and neighbouring offset with state hash unchanged and the legacy faults case; per-source, OR, disabled and mask-zero cases against oracle schedules; partitions with forced seam cuts and a failing wrong-split control; the label table; no gate edit.

## Self-Check: PASSED

- tests/int_lines_api.c, CMakeLists.txt entry, fixtures/si-stages.txt line 20l present; commits 9142c55, cfd39a2, 1eb2c91 and 7d5ab77 are ancestors of HEAD.
- Both lanes exit 0 at the final tree; `--stage-controls` and `--preflight` pass; both controls exit 42 with their tags and empty stdout; the ten floor names are in the report; the label table equals the registry.
