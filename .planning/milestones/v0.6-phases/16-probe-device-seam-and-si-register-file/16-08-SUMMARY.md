---
phase: 16-probe-device-seam-and-si-register-file
plan: "08"
subsystem: verification
tags: [mutation, phase-close, si, cost-record, validation, lessons]

requires:
  - phase: 16-probe-device-seam-and-si-register-file
    provides: stages 16a and 16b, SI register file and transfers (16-05 to 16-07), pinned stage expectations (16-04), baseline minima (16-03)
provides:
  - two scratch-copy mutant campaigns (register file and transfers) with no survivor
  - completed SI profile verification inventory and bounded README and qualification mentions
  - phase close record (three green rounds per lane plus one serial run per lane), frozen-file and symbol diffs
  - signed-off validation contract and Phase 16 lessons
affects: [17, 18]

actuals:
  tokens: 40000
  tasks: 3
  commits: 2
plan_head_before: 02639e26ae7403f93c44205fbc28643a33885461
plan_head_after: 2e4657f

key-files:
  created: []
  modified:
    - docs/homebrew-si-profile.md
    - README.md
    - docs/qualification.md
    - .planning/phases/16-probe-device-seam-and-si-register-file/16-BASELINE.md
    - .planning/phases/16-probe-device-seam-and-si-register-file/16-VALIDATION.md
    - .planning/LESSONS.md

key-decisions:
  - "Close evidence is local only: hosted CI unavailable; -j bound measured locally only"
  - "The serial sanitizer fallback measured 31.87 s (above baseline plus 8 s) in one run; recorded as an open item for Phase 18, which checks the bound on the -j lanes"

requirements-completed: [SEAM-03, SEAM-04, SI-01, SI-02, SI-03]

duration: "one session; start time not captured"
completed: 2026-12-01
status: complete
---

# Phase 16 Plan 08: Mutant campaigns and phase close Summary

**Thirteen planted SI mutants were each detected by a named failing case after green controls, public wording was bounded to the evidence, and Phase 16 closed with three green rounds per lane plus one serial run per lane, landed stages equal to the pinned set, frozen files equal to the phase base and no new exported symbol.**

## Mutant campaigns (scratch copies of committed HEAD, outside canonical scope)

Head `02639e26ae7403f93c44205fbc28643a33885461` (contains both stage markers). Bound: one control and the named mutants per campaign, one build each, `--timeout 120` per targeted ctest, objects and test executables deleted after every mutation. Records: `build-phase16-baseline/16-08-si-register-mutants.json` and `16-08-si-transfer-mutants.json` (gitignored). No survivor, no timeout, no fix needed.

| Campaign | Mutant | Detecting cases |
|----------|--------|-----------------|
| register (`si_api`, `time_mmio_api`) | needs_input_off | window_fault_postconditions, si_region_seam |
| register | hole_rw | si_width_matrix, si_fault_postconditions |
| register | sisr_write_through | si_status_w1c |
| register | reset_keeps_sibuf | si_register_table, si_fault_postconditions |
| register | outbuf_mask_wide | si_register_table |
| register | first_row_for_any | si_region_seam, si_register_table, si_width_matrix, si_fault_postconditions, si_status_w1c |
| transfer (`si_api`, `si_transfer_api`) | lock_off | si_lock_rdst, si_stream_fuzz |
| transfer | rdst_kept | si_lock_rdst, si_stream_fuzz |
| transfer | tcint_stored | si_status_w1c, si_tstart_sync, si_stream_fuzz |
| transfer | norep_unrun_swap | si_status_w1c, si_refusals, si_disconnected, si_stream_fuzz |
| transfer | stride_0x10 | ten cases incl. si_command_vectors, si_lock_rdst |
| transfer | trigger_click_swap | si_command_vectors, si_lock_rdst, si_stream_fuzz |
| transfer | zero_fill_off | si_command_vectors, si_tstart_sync, si_stream_fuzz |

`first_row_for_any` closes the fall-through detection that 16-05 had to record as equivalent while VI was the only row. One rerun: `first_row_for_any` first failed to compile (unused-parameter error under `-Werror`, a mutant-construction defect, not a detection); the mutation was corrected and the register campaign rerun whole from its control. `stride_0x10` displaces SIPOLL, SICOMCSR and SISR (a table with fixed offsets cannot move one register alone), so it is broad evidence. These scratch campaigns are outside canonical scope; the canonical campaign is stage 18m in Phase 18. Scratch directories `/tmp/gc16-08-reg-YpgIec` and `/tmp/gc16-08-tra-8Hu5a1` remain (the sandbox refused the recursive removal); they hold no tracked state.

## Close runs (receipts `build-phase16-baseline/close-*.json`, headless, all status passed)

| Run | Lane | total_seconds | Load before (1 min) |
|-----|------|---------------|---------------------|
| round 1 | normal / sanitizer | 24.56 / 17.13 | 14.21 / 14.08 |
| round 2 | normal / sanitizer | 21.68 / 14.92 | 15.79 / 18.14 |
| round 3 | normal / sanitizer | 16.85 / 14.41 | 17.46 / 16.08 |
| serial | normal / sanitizer | 23.80 / 31.87 | 15.36 / 13.06 |

- Close minima 16.85 s (normal, baseline 18.48 s, delta -1.63 s) and 14.41 s (sanitizer, baseline 21.70 s, delta -7.29 s), both under the bounds 26.48 s and 29.70 s. The serial sanitizer run (31.87 s) exceeds baseline plus 8 s; the serial lane is the fallback, the run was single, and it is carried to Phase 18.
- `si_stages_landed` equals the pinned `expected_stages_phase16_close: ["16a", "16b"]` in all eight receipts; normalized receipts equal the 16-04 receipts of their lane; serial receipts have `ctest_jobs` 1.
- `hosted CI unavailable; -j bound measured locally only`.
- Frozen-file check (bash, against `3795f13`): exit 0, 0 untracked files; negative control with `tests/time_mmio_api.c` added made the diff exit 1. Every tracked difference outside the frozen list is on the declared edit list.
- Exported symbols of `build/libgamecubicle.a` equal `symbols-base.txt` (diff empty).
- `16-VALIDATION.md` signed off (`nyquist_compliant: true`, `wave_0_complete: true`, real names `si_api` and `si_transfer_api`); LESSONS has the Phase 16 section including the deleted-marker residual risk.

## Task Commits

1. **Task 1: mutant campaigns** - no commit (evidence only, gitignored records; no fix needed)
2. **Task 2: inventory, README, qualification** - `30749eb`
3. **Task 3: close record, validation sign-off, lessons** - `2e4657f`

## Deviations from Plan

### Auto-fixed Issues

**1. [Process] first_row_for_any mutant failed to compile** - corrected the mutation (parameters kept used) and reran the campaign; recorded in the mutant record's `reruns`.

**2. [Process] Plan verify defects** - none of the three tasks' verify commands failed as written; Task 1's first run under `bash -c` with embedded double quotes was re-run from a script file with the plan's text verbatim (exit 0). The plan's `100% tests passed, 0 tests failed` grep problem did not arise here (no such grep in this plan). The Task 1 verify requires the porcelain to be clean for `src include tests CMakeLists.txt tools`, which it was.

**3. [Process] Scratch removal refused** - `rm -rf` of the two /tmp scratch directories was refused by the sandbox; left in place and reported.

No source, test, gate or CMake file changed in this plan; `tools/check.py` was not edited.

## Known Stubs

None.

## Threat Flags

None.

## Self-Check: PASSED

Verified: both mutant records present and the plan's Task 1 verify exit 0; Task 3 receipt check exit 0; frozen-file, negative-control and symbol checks as above; commits `30749eb` and `2e4657f` are ancestors of HEAD.
