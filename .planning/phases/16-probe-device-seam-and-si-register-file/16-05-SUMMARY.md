---
phase: 16-probe-device-seam-and-si-register-file
plan: "05"
subsystem: machine
tags: [region-table, mmio-seam, profile, homebrew-si-1, equivalence, mutants]

requires:
  - phase: 16-probe-device-seam-and-si-register-file
    provides: marker-gated check.py enrollment and 16-04 receipts
provides:
  - region-table dispatch for 32-bit hardware-window accesses (VI is the only row)
  - fourth profile row homebrew-si-1 (capability 7735) with the input flag; no SI logic
  - equivalence evidence (normalized receipts, symbol diff) and a three-mutant region-table campaign
affects: [16-06, 16-07, 16-08, 17, 18]

actuals:
  tokens: 28000
  tasks: 3
  commits: 2
plan_head_before: 5241d612ea7e091933a173a54edf47846a6e904e
plan_head_after: d5343b95ce7c7dc1bf09867cea64dc4a8510260b

tech-stack:
  added: []
  patterns:
    - "Static const region table with read32/write32 handlers and an input-gated enable; linear region_find"
    - "Scratch-copy mutant campaign with unmutated control, outside ctest"

key-files:
  created: []
  modified:
    - src/machine.c
    - include/gamecubicle/gamecubicle.h
    - tests/time_mmio_api.c
    - tests/allocation_api.c

key-decisions:
  - "Only mem_read32_slow/mem_write32_slow dispatch through region_find; 16-bit slow paths are byte-identical to 3795f13 (CONTEXT Amendment 2)"
  - "No per-profile id comparison added; behavior reads the copied input flag only"

requirements-completed: [SEAM-03, SI-01]

coverage:
  - id: D1
    description: "Region table with VI row; hw_read32/hw_write32 removed; 16-bit slow paths byte-identical"
    requirement: SEAM-03
    verification:
      - kind: command
        ref: "plan Task 1 verify (with the ctest summary grep corrected, see Deviations)"
        status: pass
    human_judgment: false
  - id: D2
    description: "homebrew-si-1 row, capability 7735, id 4 refused, four allocation attempts covered"
    requirement: SI-01
    verification:
      - kind: command
        ref: "plan Task 2 verify (with the ctest summary grep corrected)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Both lanes green, normalized receipts equal 16-04, symbol diff empty, three VI-observable mutants detected after a green control"
    requirement: SEAM-03
    verification:
      - kind: command
        ref: "plan Task 3 verify (exit 0)"
        status: pass
    human_judgment: false

duration: "about 25 min including background lane and mutant runs"
completed: 2026-12-01
status: complete
---

# Phase 16 Plan 05: Region-table MMIO seam and homebrew-si-1 profile row Summary

**32-bit hardware-window accesses now dispatch through a static region table (VI the only row), and `homebrew-si-1` exists with capability 7735 and an `input` flag but no SI logic; all v0.1-v0.5 evidence is unchanged in both lanes.**

## Commits

- `b0c9013` refactor: `gc_region`, one-row `regions[]`, `region_find`, VI handlers moved verbatim (`vi_region_r32`/`vi_region_w32`), `hw_read32`/`hw_write32` deleted, `input` member added to `gc_machine`.
- `d5343b9` feat: `input` column in `gc_profile_desc`, copied at create; fourth row `{GC_HOMEBREW_SI_PROFILE, ... | GC_CAP_INPUT, 1, 1, 1, 1}`; header enum member, macro and the two comments; the two forced test edits.
- Task 3 is evidence only (gitignored receipts); `src/machine.c` was not edited in it.

## Forced test edits (deliberate edits of v0.5 tests)

- `tests/time_mmio_api.c` `time_options_contract`: invalid-profile list `{SYNTHETIC, 3, 99}` became `{SYNTHETIC, 4, 99}`.
- `tests/allocation_api.c`: `vi_info` picks the name by id for all three homebrew rows; `alloc_ex_constructor` loops over flat, vi and si with capabilities 1543, 7719, 7735 and attempts 3, 4, 4. ALLOCATION_REQUIRED and TIME_MMIO_REQUIRED case names are unchanged.

## Profile-enumeration grep

`git grep` over src, tools and consumer for the profile strings, `GC_PROFILE_HOMEBREW_VI` and the literals 1543/7719 (excluding the SI tools) found no site needing a change: consumer capability literals (1543, 7719) are unaffected, id comparisons in `src/machine.c` compare only against `GC_PROFILE_SYNTHETIC`, and the test sites `refuse` and the snapshot helper in `time_mmio_api.c` enumerate only the flat and VI profiles by design (they use `profile == GC_PROFILE_HOMEBREW_VI` to select time checks; the SI profile is not exercised there).

## Equivalence evidence

- Both canonical lanes ran headless; copies are `build-phase16-baseline/16-05-normal.json` and `16-05-sanitizers.json`. Normal total 17.68 s, sanitizer total 18.09 s, both within the milestone bound (baseline minima 18.48 s and 21.70 s plus 8 s).
- Normalized comparison against `check-report-16-04.json` and `check-report-sanitizers-16-04.json` (timings, ctest_jobs, SI receipt keys and package archive/header digests dropped): equal in both lanes. `si_stages_landed` is `[]`; allocation_cases 8, time_cases 16; the sanitizer receipt has `sanitizers: true`.
- Defined exported symbols of `build/libgamecubicle.a` (20 symbols) diff against `symbols-base.txt` recorded before the edit: empty.
- `tools/time_reference.py --check tests/time_mmio_api.c` and `tools/video_reference.py --check tests/video_api.c` pass (TIME_REF_PASS, VID_REF_PASS).
- `mem_read16_slow` and `mem_write16_slow` compare byte-identical to `3795f13`; `gc_region` carries no 16-bit handler.

## Mutant campaign (scratch copy of HEAD, outside canonical scope)

Bound: one unmutated control and three mutants, one build each, `--timeout 120` per targeted ctest (time_mmio_api, video_api, allocation_api). No build error and no timeout occurred; no rerun was needed. Record: `build-phase16-baseline/16-05-mutants.json`.

| Mutant | Result | Expected case present |
|--------|--------|-----------------------|
| control (unmutated) | passed (3/3) | n/a |
| `vi_span_shrunk_to_0x3c` | detected: mmio_width_matrix, private_vi_stream | mmio_width_matrix |
| `window_miss_no_fault` | detected: window_fault_postconditions, mmio_width_matrix | window_fault_postconditions |
| `vi_read32_halves_swapped` | detected: mmio_width_matrix, vi_one_deadline, video_guest_oracle, video_split_invariance, video_controls | mmio_width_matrix |

Equivalents (recorded, not run, not counted):

- `vi_span_off_by_one` (row span 0x7F or 0x81): an aligned word start is at most 0x7C, offsets 0x4C..0x7C are holes in `gc_vi_table`, and a grown span is masked by the moved `off >= GC_VI_SPAN` guard and by `vi_lookup`.
- `window_any_to_vi_row` (any window address handed to the VI row): with VI the only row, the verbatim guard faults every address outside the VI block, so the result is identical. Its detection is assigned to 16-08 Task 1 (mutant `first_row_for_any`, detected by `si_api` `si_region_seam`).

This scratch-copy campaign is outside canonical scope; the canonical mutant campaign is stage 18m in Phase 18.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Plan verify defect: ctest summary grep**
- **Found during:** Task 1 and Task 2 verify
- **Issue:** both verify commands grep `100% tests passed, 0 tests failed out of N`; this host's ctest prints `100% tests passed out of N` (ctest 4 wording), so the grep fails although all tests pass.
- **Fix:** ran the verify with the grep relaxed to `100% tests passed.*out of N`; everything else verbatim. No file change.
- **Files modified:** none
- **Commit:** n/a

**2. [Rule 3 - Blocking] `input` member introduced in Task 1**
- **Found during:** Task 1
- **Issue:** `region_find` reads `m->input`, but the plan introduces the flag in Task 2, so Task 1 would not compile.
- **Fix:** added the `input` member to `struct gc_machine` in Task 1 (always 0, calloc); the descriptor column and the copy at create landed in Task 2 as planned.
- **Files modified:** src/machine.c
- **Commit:** b0c9013

**Total deviations:** 2 (both blocking-class, no scope impact).

## Notes

- The scratch mutant directory under `/tmp` was left in place (the sandbox refused the recursive removal); it is outside the repo and holds no tracked state.
- Plan commits were made on `main` as directed by the sequential-execution instruction.

## Known Stubs

None. The `homebrew-si-1` SI block deliberately faults like any unmapped window address until 16-06.

## Threat Flags

None. The only new surface is the profile id 4 row, range-checked by the existing lookup (T-16-19); id 4 and 99 refusal remain covered.

## Self-Check: PASSED

- `b0c9013` and `d5343b9` are ancestors of HEAD; src/machine.c, the header, both tests and the receipts exist.
- Task 3 verify exited 0 after the last tracked-file edit.
