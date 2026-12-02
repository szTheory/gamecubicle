---
phase: 16-probe-device-seam-and-si-register-file
plan: "06"
subsystem: machine
tags: [si, register-file, region-table, private-seams, stage-16a, si_api]

requires:
  - phase: 16-probe-device-seam-and-si-register-file
    provides: region table and homebrew-si-1 row (16-05), SI oracle and vector rows (16-02), marker-gated gate (16-04)
provides:
  - SI register file (src/si.h) behind the input-gated SI region row, 32-bit aligned access only
  - private seams gc_test_si_set_pad, gc_test_si_state_hash and gc_test_si_poll (allocation-test archive only), src/test_si.h
  - tests/si_api.c (stage 16a marker) with six oracle-checked cases and the exit-42 control, registered with CTest
affects: [16-07, 16-08, 17, 18]

actuals:
  tokens: 17500
  tasks: 3
  commits: 3
plan_head_before: fdac5d825beb2e0f50e9728d19683b510c5b04b1
plan_head_after: 14f13e5291d045ca88c15df6cbe474da8f337e61

tech-stack:
  added: []
  patterns:
    - "Row table with kind and store mask per T1 word plus one ranged SIBUF row; validate the row first, act after"
    - "FNV-1a-64 state hash computed field by field at explicit width, joined to every refusal test"
    - "Draft file under a non-marker name, then one commit that renames to the marker and registers CTest"

key-files:
  created:
    - src/si.h
    - src/test_si.h
    - tests/si_api.c
  modified:
    - src/machine.c
    - include/gamecubicle/gamecubicle.h
    - CMakeLists.txt

key-decisions:
  - "SI state is embedded in gc_machine (gc_si si, gc_si_host si_host); no allocation is added, homebrew-si-1 create takes four attempts like homebrew-vi-1. This supersedes the earlier CONTEXT wording 'State lives in a private struct allocated at create for the new profile only' (CONTEXT Profile and register file), per the CONTEXT Planning-time resolution 'SI state is embedded in gc_machine'. Allocation counts for existing profiles are unchanged."
  - "A minimal poll delivery (si_poll_port, gc_test_si_poll) lands here, because two of the nine oracle si_api.c vectors (sisr_w1c, sisr_rdst_ro) have a poll host operation that sets NOREP and RDST"
  - "si_read32 takes a non-const gc_si so the INBUF read side effects of the transfer plan act at the same call site"

requirements-completed: [SI-01, SEAM-03]

coverage:
  - id: D1
    description: "SI register file: literal T1 table, W1C status rules, holes and other widths fault with no state change"
    requirement: SI-01
    verification:
      - kind: command
        ref: "build/si_api (six cases passed) and python3 -I tools/si_reference.py --check tests/si_api.c (SI_REF_PASS vectors=9 tags=144)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Stage 16a enrolled: marker and CTest name in one commit, both lanes green, exit-42 control exact, normal archive symbols unchanged"
    requirement: SEAM-03
    verification:
      - kind: command
        ref: "plan Task 3 verify (T3_VERIFY_OK)"
        status: pass
    human_judgment: false

duration: "about 10 min of wall clock for the task work plus two lane pairs"
completed: 2026-12-01
status: complete
---

# Phase 16 Plan 06: SI register file and stage 16a Summary

**The SI register file now sits behind the input-gated region row of homebrew-si-1 and follows the oracle's literal table: aligned 32-bit accesses read and write the registers, and every other width, misalignment and hole faults with the SI state hash and every guest-visible field unchanged. Stage 16a is enrolled and both canonical lanes enforce `si_api`.**

## Performance

- **Tasks:** 3 of 3, three commits, no intermediate canonical-red commit.
- **si_api cases (checks):** si_profile_caps 41, si_region_seam 875, si_register_table 153, si_width_matrix 460, si_fault_postconditions 9010, si_status_w1c 63. All passed in both lanes.
- **Oracle:** `SI_REF_PASS vectors=9 tags=144` against `tests/si_api.c`. A planted change of one tagged literal (`caps_si` 7736) is reported as `SI_REF_MISMATCH`.
- **Lanes (receipt `total_seconds`):** the first pair after the rename measured normal 19.87 s and sanitizer 23.75 s. The final pair, rerun after a comment-only CMake edit with warm build products, measured 14.33 s and 12.13 s. Bound is baseline minimum plus 8 s (normal 26.48 s, sanitizer 29.70 s); both pairs are inside it.
- **Receipt stage list:** `si_stages_landed ["16a"]`, `si_inventories {"si_api": 6}` in both receipts. Intermediate receipt after Task 2: `si_stages_landed []`, status passed (`build-phase16-baseline/16-06-t2-normal.json`).
- **TIMEOUT:** provisional floor 10 s; the sanitizer `si_api` runtime was 2.13 s (normal 0.15-0.18 s), so max(10, ceil(4 x 2.13) = 9) = 10 and the value did not change. The comment now records the measurement.
- **Private-symbol check:** `gc_test_si_set_pad`, `gc_test_si_state_hash` and `gc_test_si_poll` exist in the allocation-test archive only; the public header has no `gc_test_` text (count 0) and the exported symbols of `build/libgamecubicle.a` equal `symbols-base.txt` (diff empty).

## Accomplishments

- `src/si.h`: `gc_si`, `gc_si_host`, one row per T1 word plus a ranged SIBUF row (kind, store mask, channel), `si_reset`, `si_read32`, `si_write32`, `si_poll_port`, `si_hash`. SISR error bits are write-1-clear and clearing NOREP clears ERRLATCH; RDST and WRST ignore stores; SICOMCSR stores apply TCINT write-1-clear and then store the writable fields, never TSTART; COMERR and RDSTINT read as status.
- `src/machine.c`: second region row `{GC_SI_BASE, GC_SI_SPAN, 1, si_region_r32, si_region_w32}` with 32-bit handlers only, embedded state, `si_reset` in `gc_reset` (whole guest struct, host store kept), the three seams in the `GC_TEST_ALLOCATIONS` block.
- `tests/si_api.c`: guest programs are the oracle's vector rows plus programs of this test built from the tagged offsets, shifts and bit numbers. The fault cases run each refused access twice, then reset and again, comparing registers, PC, LR, CTR, ticks, a 4.6 KiB RAM window and the state hash, with the state made nonzero first (guest stores, host pads, a poll of an empty port).
- Negative controls run by hand before the commit (scratch edits, reverted): SI row without the input requirement (detected by `si_region_seam`), NOREP clear not clearing ERRLATCH and an error-bit clear that also clears status bits (both detected by `si_status_w1c`), reset keeping SIBUF and a hole opened at 0x40 (both detected by `si_register_table` and `si_fault_postconditions`). The scratch-copy mutant campaign proper is 16-08 Task 1.

## Task Commits

1. **Task 1 (tracer): SI row, si.h, seams, draft with two cases, CMake target** - `4abe712`
2. **Task 2: four more cases in the draft; normal lane green with no stage landed** - `2c78298`
3. **Task 3: rename to marker, CTest registration, exit-42 control, header sentence** - `14f13e5` (marker and `add_test` first appear in this one commit)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Poll delivery pulled forward from 16-07**
- **Found during:** Task 1 (reading the oracle rows)
- **Issue:** the oracle's `sisr_w1c` and `sisr_rdst_ro` vectors carry host operations `poll,1; poll,2` and `pad,0,store; poll,0`; the plan lists only two seams and gives no way to set NOREP or RDST. `--check` requires both rows and their tags, and the cases need those status bits.
- **Fix:** added `si_poll_port` to `src/si.h` and the seam `gc_test_si_poll` (declared in `src/test_si.h`). It implements only what the oracle's `poll` does: skip during the lock, NOREP/ERRSTAT/ERRLATCH for a port without a pad, UNRUN for any word that is not command 0x40 with mode 3, otherwise mode-3 packing into INBUFH/INBUFL, RDST set, ERRSTAT cleared. It does not touch SIBUF.
- **Hand-off for 16-07:** `si_poll_port`, its mode-3 packing and `gc_test_si_poll` already exist. 16-07 Task 2 should extend them (motor level, INBUF read lock and RDST clear in `si_read32`) rather than re-add them. The lock array is already part of `gc_si` and the hash, and `si_read32` already takes a non-const state pointer. `check.py` requires the stage's private symbols as a subset of the archive, so the early symbol does not trip stage 16a.
- **Files modified:** src/si.h, src/test_si.h, src/machine.c
- **Commit:** `4abe712`

**2. [Process] si.h is complete in the Task 1 commit**
- The plan stages si.h (plain RW first in Task 1, the other kinds in Task 2). The whole header was written once and committed in Task 1; Task 2 changed only the draft test. The Task 1 verify only exercises SIPOLL and the region seam, so no check depended on the split.

**3. [Process] Plan verify defect**
- Task 1's verify greps `100% tests passed, 0 tests failed out of 2`; this ctest prints `100% tests passed out of 2`. Ran it with `100% tests passed.*out of 2`; everything else verbatim and exit 0. Task 2 and Task 3 verifies passed as written.

**4. [Process] A comment-only CMake edit forced a second lane pair**
- The TIMEOUT measurement comment was written after the first lane pair, which made `CMakeLists.txt` newer than the receipts. Both lanes were rerun so the copied receipts postdate every tracked source (the Task 3 staleness check passes).

**5. [Rule 3 - Blocking] Oracle row pattern in a comment**
- A test-file comment containing a name string followed by a braced list matched the oracle's row pattern and made `--check` raise a parse error; the comment was reworded. The tool was not edited.

**Total deviations:** 5 (one scope addition from the next plan, four process notes). `tools/check.py` was not edited.

## Notes for later plans

- `tests/si_api.c` reads INBUFH of ports 0 and 1 after polls (to observe ERRSTAT and ERRLATCH). Values stay valid under 16-07's lock (the read value does not change and later polls are not issued). Its literal values `0xC0000000` and `0x80000000` are not oracle tags; they were confirmed against the oracle's own `Model` before use.
- The SICOMCSR store step 3 (TSTART) is a comment in `si_write32`; nothing in this plan stores bit 0.
- Fixture of the SIBUF poison program in `si_register_table` writes every SIBUF word, so a reset that keeps any SIBUF byte changes the state hash.

## Known Stubs

None. TSTART starts nothing yet by design; the transfer path is 16-07 Task 1 and is not a stub of this plan's goal.

## Threat Flags

None beyond the plan's threat register: the SI block is the only new guest-reachable surface and it is validated row-first (T-16-22, T-16-23); the 16-bit paths stay VI-only (T-16-24); reset assigns the whole guest struct (T-16-25); the seams are absent from the normal archive and the public header (T-16-26); seam arguments are range-checked with refusals leaving the hash unchanged (T-16-27); the hash is field by field (T-16-28).

The register-file mutant campaign is run by 16-08 Task 1 on a scratch copy outside canonical scope; the canonical campaign is stage 18m in Phase 18.

## Self-Check: PASSED

- `src/si.h`, `src/test_si.h`, `tests/si_api.c` exist; `tests/si_api_draft.c` does not.
- Commits `4abe712`, `2c78298`, `14f13e5` are ancestors of HEAD.
- Task 1, Task 2 and Task 3 verify commands exit 0 (Task 1 with the relaxed ctest grep).
