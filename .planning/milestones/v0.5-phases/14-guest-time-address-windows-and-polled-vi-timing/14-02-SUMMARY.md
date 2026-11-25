---
phase: 14-guest-time-address-windows-and-polled-vi-timing
plan: "02"
subsystem: interpreter-core
tags: [portable-c, address-windows, mmio, vi-register-file, second-source-record, fault-postconditions, slow-path-seam]

requires:
  - phase: 13-seams-benchmark-and-measured-forms
    provides: refusing mem_*_slow stubs behind unchanged RAM fast paths, homebrew_family predicate and the poisoned-buffer and refusal-postcondition test styles
  - phase: 14-guest-time-address-windows-and-polled-vi-timing
    provides: "14-01: homebrew-vi-1 profile, m->windows flag from the descriptor row, model ticks, src/vi.h time constants and tests/time_mmio_api.c with six cases"
provides:
  - cached 0x80000000 and uncached 0xC0000000 windows as coherent aliases of the 24 MiB RAM on homebrew-vi-1 only, for 8-, 16- and 32-bit stores, 16- and 32-bit loads, dcbf and instruction fetch
  - hardware window 0xCC000000..0xCC00FFFF whose only device is the VI block at 0xCC002000; every other offset, width and alignment faults with GC_MEMORY_FAULT (GC_FETCH_FAULT with instruction 0 for fetch)
  - the literal 34-half VI register file in src/vi.h (mask, reset, kind, source tier per row), vi_reset, vi_lookup, vi_read16 and vi_write16 with the DI-high write rule (clears status, never sets it) and computed DPV and DPH
  - 14-VI-SOURCES.md, the VI-01 second-source record (retrieval date, both URLs and digests, 34 per-row fact and tier lines, conflict log, facts only)
  - tests/time_mmio_api.c with eleven cases (five new) and 129 new tagged literals for the 14-04 reference script
affects: [14-03, 14-04, 14-05, 14-06, 15-vi-scanout]

# Actuals (#2632): chars/4 over the added lines of the three production commits (src and tests)
actuals:
  tokens: 11618
  tasks: 3
  commits: 3
plan_head_before: d3ca14f1a4b5bf2f39cb099ef5693e933fb559aa
plan_head_after: 4ec376d981ab964dc90be2c6ab4b8b114486ea59

tech-stack:
  added: []
  patterns:
    - "Slow-path order per accessor: windows flag, natural alignment, uncached-alias RAM, hardware window, fault; fast paths and mapped() untouched"
    - "alias_offset range-checks the offset (o > RAM, size > RAM - o) before any pointer is formed, in modular 32-bit arithmetic"
    - "Fetch miss helper: the cached fetch condition text and hit-path read stay as they were; only the miss branch calls fetch_slow, which refuses unless windows is set and the pc is word aligned inside the alias"
    - "Register file as a 64-entry {mask, reset, kind} table indexed by offset/2, with a hole kind; reads and writes are one switch-free function pair"
    - "Fault helper takes a base eight below the target and an index of 8, so update-form loads and stores would visibly change the base register on a bug"

key-files:
  created:
    - .planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-VI-SOURCES.md
  modified:
    - src/vi.h
    - src/machine.c
    - tests/time_mmio_api.c

key-decisions:
  - "The 32-bit hardware-window access is two 16-bit halves, lower address first supplying the high 16 bits; both halves are looked up before either is accessed (project-defined, hardware-unverified)"
  - "dcbf accepts uncached-alias RAM and faults in the hardware window; instruction fetch accepts the uncached alias and faults in the hardware window with instruction 0; gc_read_memory stays cached-window only"
  - "DPV = 1 + frame_half_line / 2 and DPH = min(2 x HLW, 1 + (now - line_tick) / 36) are implemented now in vi_read16 with the beam fields at their tick-0 values, so they read 1 until the beam lands in 14-03"
  - "Tier policy for 14-VI-SOURCES.md: two-source only where both sources confirm offset, width and the kept fields; DI2 and DI3 (B touches only the status bit or nothing) and the offset-0x48 layout (A disagrees) are single-source; all eleven timing-critical rows are two-source"
  - "The flat and synthetic profiles are unchanged: every slow body returns the fault on !windows, the fetch helper refuses, and the RAM fast-path lines and the gc_read_memory body match BASE_REV"

patterns-established:
  - "Mutation-check each new test case with scratch copies of src/ before committing; a mutant that cannot be detected is recorded as equivalent instead of weakening the case"
  - "Known-answer words for new encoders come from words already pinned in other test files, with ref tags"

requirements-completed: [MMIO-01, VI-01]

coverage:
  - id: D1
    description: "Cached and uncached windows are coherent aliases of the 24 MiB RAM for widths 1, 2 and 4 at the first words and the last word, half and byte, in both directions, plus lwzx, lwzux, dcbf and instruction fetch from the alias; gc_read_memory refuses the uncached and hardware windows with a poisoned buffer untouched and model time and VI state unchanged"
    requirement: "MMIO-01"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api case window_alias_matrix (498 checks; normal and ASan/UBSan): passed"
        status: pass
      - kind: other
        ref: "14 scratch mutants of the window code (alias write lost, size check dropped, byte offset flipped, dcbf accepting the hardware window, fetch alias off, alignment dropped, hardware fetch accepted, fetch fault word recorded, update-before-access) all detected"
        status: pass
    human_judgment: false
  - id: D2
    description: "Unmapped addresses, other device blocks, misaligned accesses and byte accesses in the hardware window fault on every load and store form with the word recorded and registers, CR, LR, CTR, RAM and model time unchanged, sticky until reset; fetch outside RAM and from the hardware window ends in GC_FETCH_FAULT with instruction 0"
    requirement: "MMIO-01"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api cases window_fault_postconditions (5,626 checks) and mmio_width_matrix (1,492 checks): passed in normal and ASan/UBSan builds"
        status: pass
    human_judgment: false
  - id: D3
    description: "The flat homebrew profile still faults at 0xC0000000, 0xCC000000 and 0xCC002000 and on alias fetch, still runs at 0x80003100, reports capabilities 1543 and refuses gc_read_guest_time with the output untouched; synthetic stays 7"
    requirement: "MMIO-01"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api case flat_profile_unchanged (1,524 checks): passed; RAM fast-path line counts 2/2/1/1, fetch condition and hit-path read counts 1/1 and the gc_read_memory body equal to BASE_REV"
        status: pass
    human_judgment: false
  - id: D4
    description: "All 34 VI register halves read their reset value, store under their mask (all ones reads back the mask, a mixed pattern its masked bits, zero reads back zero), leave both neighbours alone, DPV and DPH ignore stores, a DI-high store never sets the status bit, every other even offset of the 256-byte block faults, and gc_reset restores the file"
    requirement: "VI-01"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api case vi_register_table (2,705 checks; normal and ASan/UBSan): passed"
        status: pass
      - kind: other
        ref: "13 scratch mutants of the table and write rules (mask, reset, status set by store, DPV writable, extra register, reset omitted, neighbour corruption, DPH and DPV off by one, swapped word halves) detected; 1 equivalent (status bit position, unobservable until the beam sets it)"
        status: pass
    human_judgment: false
  - id: D5
    description: "The VI-01 second-source record lists retrieval date, both URLs with digests, 34 per-row confirmed-facts lines with a tier word, and a conflict log; the eleven timing-critical rows are two-source"
    requirement: "VI-01"
    verification:
      - kind: other
        ref: "record validator from the plan (34 offsets, tier word starts the last cell, timing rows two-source, both URLs, Retrieved line, Conflict log section, no host path): exit 0; vi.h, the test table and the record agree on all 34 masks and resets by script"
        status: pass
    human_judgment: false
  - id: D6
    description: "Existing evidence is unchanged: both canonical lanes pass and normalized reports equal the pre-phase baseline; CTest inventory is still 9 and no frozen test, tool, public header, CMake or consumer file differs from the plan start"
    requirement: "MMIO-01"
    verification:
      - kind: other
        ref: "python3 tools/check.py --build-dir build and --build-dir build-sanitizers --sanitizers: status passed; normalized comparison against build-phase14-baseline with allocation_cases 4; ctest -N = 9; the five existing tests pass"
        status: pass
    human_judgment: false

duration: 20min
completed: 2026-11-24
status: complete
---

# Phase 14 Plan 02: Address windows and the VI register file Summary

**homebrew-vi-1 now has coherent cached and uncached RAM windows, a hardware window holding only the VI block, and the literal 34-half VI register file (mask, reset, DI-high rule, computed DPV and DPH) with a two-source record whose eleven timing-critical rows both public sources confirm; the flat profile and both canonical lanes are unchanged.**

## Performance

- **Duration:** 20 min (start 2026-11-25T02:41:16Z, last task committed 2026-11-25T02:59Z, UTC)
- **Tasks:** 3 (one tracer, two auto)
- **Commits:** 3 production commits, one per task
- **Files:** 4 (1 created, 3 modified)

## Accomplishments

- **Windows (Task 1 and 2):** `alias_offset` plus real bodies for all six `mem_*_slow` stubs, in the planned order (windows flag, natural alignment, uncached-alias RAM, hardware window, fault). Instruction fetch gained a miss-only helper `fetch_slow`; the fetch condition text, the hit-path read and the single `step()` call site are as before. `gc_read_memory`, `mapped()` and every RAM fast-path line are byte-identical to the plan base.
- **VI register file (Task 1 and 3):** `src/vi.h` holds the 64-entry table with the 34 mapped halves, `gc_vi` state (beam fields at tick-0 values), `vi_reset`, `vi_lookup`, `vi_read16` and `vi_write16`. `gc_reset` calls `vi_reset` after zeroing ticks. A store to a DI-high half keeps ENB and the 10-bit line target and clears that interrupt status when bit 15 of the value is 0; it never sets it.
- **Tests:** `tests/time_mmio_api.c` now runs eleven cases in 0.17 s normal and well under a second under ASan/UBSan: `window_alias_matrix` (498 checks), `window_fault_postconditions` (5,626), `flat_profile_unchanged` (1,524), `vi_register_table` (2,705) and `mmio_width_matrix` (1,492), beside the six 14-01 cases. Known-answer checks tie the new encoders to words pinned in other test files.
- **VI-01 record:** `14-VI-SOURCES.md` was written from live reads of both documents (statuses 200, digests recorded). All 34 rows carry confirmed facts and a tier; 29 are two-source and 5 are single-source. No disagreement between the sources and the planner reading of offsets, widths, masks or field positions was found for any row.
- **Plan boundary:** both canonical lanes pass (normal 12.0 s wall, sanitizer 13.8 s wall, one run each on one shared host) and the normalized reports equal the pre-phase baseline with `allocation_cases` 4; copies are in `build-phase14-baseline/` (`check-report-14-02.json`, `check-report-sanitizers-14-02.json`).

## Task Commits

1. **Task 1: One uncached-alias round trip and one VI register round trip end to end (tracer)** - `5ee1245` (feat). Tracer gate in auto mode: both `<verify>` commands re-run and passed; logged `Tracer verified end-to-end - expanding`.
2. **Task 2: Complete window matrix, fetch alias, fault postconditions and flat-profile controls** - `436b71b` (feat)
3. **Task 3: Literal 34-half VI register table, width matrix and plan-boundary equivalence** - `4ec376d` (feat). The canonical lanes and the normalized comparison ran before this commit, as the plan orders it.

**Plan metadata:** committed with this SUMMARY and the state update (docs commits).

## Files Created/Modified

- `src/vi.h` - register table, `gc_vi`, reset, lookup and the 16-bit read and write rules (extended from the 14-01 time constants)
- `src/machine.c` - `alias_offset`, window and VI decode in the slow stubs, 32-bit halves helpers, `fetch_slow`, embedded `gc_vi` and its reset
- `tests/time_mmio_api.c` - five new cases, access encoders, fault and snapshot helpers, the literal register table
- `.planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-VI-SOURCES.md` - second-source record

## Decisions Made

See `key-decisions`. Judgement calls left to execution: the tier policy for the record (single-source where the second source touches only part of a row, even if the offset agrees), implementing the DPV and DPH formulas now rather than as constants, and using base-minus-8 addressing in the fault helper.

## Deviations from Plan

### Findings that change what the plan's vectors can prove

**1. [Plan defect, no code change] The atomicity vectors cannot reach the hole-in-one-half case.**
- **Found during:** Task 3 (`mmio_width_matrix`)
- **Issue:** The plan specifies `stw` at 0x4A (second half 0x4C a hole) and `stw` at 0x46 (first half a hole). Both addresses are 2 mod 4, so the natural-alignment rule faults them before any half is looked up. With this register file every 4-aligned pair of halves is either both mapped (0x00..0x3E, 0x48) or both holes (0x40, 0x44, 0x4C and above): no word-aligned access has exactly one unmapped half, so the "look up both halves first" path is defensive and currently unreachable. Separately, after any fault the machine is sticky and `gc_reset` restores the register file, so "register unchanged after the fault" cannot be observed through the public API at all.
- **What was done:** the vectors are kept as alignment and both-holes fault vectors (0x4A, 0x46, 0x2E, 0x4C, 0x40, 0x7C, 0x80 and 0xCC002002) with full fault postconditions; the code looks up both halves before any access (`hw_read32`, `hw_write32`). The test comment states the limit. T-14-08 is mitigated by construction and by these vectors, not by an observable partial-effect check.
- **For 14-04 and 14-05:** a mutant that removes the second `vi_lookup` in `hw_read32` or `hw_write32` is equivalent today (unreachable) and belongs in the justified-equivalent budget; the public doc must not claim the atomicity as tested. A future register with a lone 16-bit half at a word-aligned address would make it reachable.

**2. [Test refinement found by a mutant] Update forms were invisible at displacement 0.**
- **Found during:** Task 2 mutant check (a mutant that updated the base register before the access survived)
- **Fix:** the fault helper addresses the target as base + 8 or base + index 8 (base register eight below the target), so `lwzux` and `stwu` visibly move the base on a bug; the mutant is now detected.
- **Commit:** `436b71b` (the first version was never committed).

No Rule 1 to 3 code fix was needed: the Task 1 and 2 core code passed Task 3's vectors unchanged. **Total deviations:** 0 auto-fixed, 1 plan defect recorded, 1 test refinement.

### Planned items carried as stated

- Documented deviation from CONTEXT [Verification] (as in Phase 13 and 14-01): canonical runs happened only in Task 3 (plan boundary); cheap checks ran after every task.
- DPV and DPH are implemented in the final form (formulas in `vi_read16`) while the beam fields stay at tick-0 values, so until 14-03 DPV reads 1 and DPH grows by one per 36 ticks up to 858. The tests read only inside the first 36 ticks. 14-03 replaces the field updates, not the read functions.

## Issues Encountered

- A first draft of the fault helper used displacement 0 (see finding 2); a first draft of one scratch mutant was an identity edit and another corrupted a non-adjacent register. Both were replaced by real mutants before any conclusion was drawn; nothing wrong was committed.
- No fetch failure: both sources returned status 200 on the single attempt each.

## Evidence

- Verify commands as specified: the eight-, ten- and eleven-case JSON checks (exact name sets, all passed, positive check counts, ndebug true), the RAM fast-path line counts (2, 2, 1, 1) and `gc_read_memory` body equality against BASE_REV, the fetch counts (condition 1, hit-path read 1, `fetch_slow(m, pc, &word)` present, `step(m, word)` 1), the five existing tests (`Total Tests: 5`, passed), the record validator and the host-path scan, and both canonical lanes with the normalized comparison (`allocation_cases` 4).
- Scratch mutants (not committed, copies of `src/` built with the project warning flags): Task 1 round 2 detected and 1 equivalent (alias size on mid-RAM accesses); Task 2 round 14 detected and 1 equivalent (the hardware-window bound is redundant with `vi_lookup`); Task 3 round 12 detected and 1 equivalent (position of the status bit in a read, unobservable until the beam can set it). The formal mutation inventory is plan 14-04.
- Frozen files per the plan and its predecessors (`tests/forms_api.c`, `tools/forms_reference.py`, `tests/native_api.c`, `tests/homebrew_api.c`, `tests/allocation_api.c`, `tests/surface_api.c`, `tools/check.py`, `tools/package_check.py`, `consumer/`, public header, CMake, docs) have no diff against the plan start.

## Conflict List for 14-05 (full text in 14-VI-SOURCES.md)

No source disagreed with the planner reading of offsets, widths, masks or field positions. Differences recorded: L1 burst-blanking mnemonic versus description in the community document (labels only); L2 DCR default 0x0001 versus project reset 0 (owner decision); L3 offset 0x48 layout and default (PICTURE_STRIDE 0x2828, 0x2850 not claimed); L4 framebuffer low 9 bits (stored); L5 page-offset flag and right-picture masks (superset 0x1FFF, semantics Phase 15); L6 left-register framebuffer reset (0); L7 DI2 and DI3 reset (0, single-source fields); L8 DPV and DPH reset (computed, 1 at tick 0); L9 half-line width 9 bits (mask 0x01FF) and an unusable gloss in the community document; L10 display-interrupt line and column 10 bits; L11 DCR reset bit has no effect; L12 access size (16-bit native, 32-bit as two halves, 8-bit faults). Single-source rows: 0x38, 0x3A, 0x3C, 0x3E and 0x48.

## Tagged Literals for 14-04 (`tools/time_reference.py` must define each id once)

129 new ids (161 in total), one tag per literal in `tests/time_mmio_api.c`, same grammar as 14-01:

| Group | Ids |
|-------|-----|
| Known-answer words (pinned in other tests) | `kat_stb_3_0_4` (0x98640000), `kat_sth_3_0_4` (0xB0640000), `kat_stw_3_0_5` (0x90650000), `kat_lwz_4_0_5` (0x80850000), `kat_stbx_3_4_5` (0x7C6429AE), `kat_lwzux_3_4_5` (0x7C64286E), `kat_dcbf_4_5` (0x7C0428AC), `kat_blr` (0x4E800020) |
| Window bases and sizes | `win_cached_base` (0x80000000), `win_uncached_base` (0xC0000000), `win_hw_base` (0xCC000000), `win_vi_base` (0xCC002000), `win_ram_size` (0x01800000), `win_alias_fetch_pc` (0xC0003110) |
| Fault edges | `win_fault_cached_end` (0x81800000), `win_fault_uncached_end` (0xC1800000), `win_fault_below_cached` (0x7FFFFFFC), `win_fault_below_uncached` (0xBFFFFFFC), `win_fault_below_hw` (0xCBFFFFFC), `win_fault_hw_end` (0xCC010000), `win_fault_cp_block` (0xCC000000), `win_fault_si_block` (0xCC006400), `win_misaligned_word` (0xC0000002), `win_misaligned_half` (0xC0000001), `win_vi_misaligned_word` (0xCC002002), `win_vi_misaligned_half` (0xCC002001) |
| VI table, per row name N in vtr, dcr, htr0_hi, htr0_lo, htr1_hi, htr1_lo, vto_hi, vto_lo, vte_hi, vte_lo, bbei_hi, bbei_lo, bboi_hi, bboi_lo, tfbl_hi, tfbl_lo, tfbr_hi, tfbr_lo, bfbl_hi, bfbl_lo, bfbr_hi, bfbr_lo, dpv, dph, di0_hi, di0_lo, di1_hi, di1_lo, di2_hi, di2_lo, di3_hi, di3_lo, stride, hscale | `vi_N_off` (byte offset), `vi_N_mask` (stored-bit mask; for dpv and dph `vi_N_range`, the 11-bit field range 0x07FF), `vi_N_reset` (for dpv and dph `vi_N_early`, value 1 near tick 0): 102 ids |
| Word reset | `vi_htr0_word_reset` (0x476901AD) |

## Known Stubs

DPV and DPH read the tick-0 beam state until plan 14-03 advances `frame_half_line`, `line_tick` and the interrupt status (DPV is always 1, DPH grows with ticks to its cap). This is the plan's stated sequencing ("No beam yet"), not a placeholder in a final output path; 14-03 resolves it. The unused beam fields (`half_line`, `field_len`, `ticks_per_half_line`, `next_tick`, `fields`, `parity`) are forward fields for the same plan. Nothing was added to the broken-windows ledger for these.

## Threat Flags

None beyond the plan's register. The new decode surface is exactly T-14-06 (offset-first alias bounds, edge vectors, ASan run), T-14-07 (index only after `vi_lookup`, every hole faults), T-14-08 (see finding 1), T-14-09 (inspector body equal to the base) and T-14-10 (fetch miss helper accepts only alias RAM). No network, file, auth or schema surface.

## Next Phase Readiness

14-03 (wave 3) is the next writer of `src/machine.c`, `src/vi.h` and `tests/time_mmio_api.c`. It adds the beam (`vi_boundary`, the field-start latch, the DI compares and the one-deadline slice in `gc_advance`) on the existing state; `vi_read16` already takes the observed tick. Reusable test helpers: `run_straight`, `fault_access`, `fetch_fault`, `take_snapshot` and the `vi_rows` table. Program builder cap is 64 words; DPH reads stay at 1 inside the first 36 ticks, which fixes the instruction index of early-tick probes. Requirements MMIO-01 and VI-01 are declared again by 14-04 and 14-05/14-06; this plan delivers the windows, the table, the second-source cross-check and their evidence, so the shared-ID gate should leave them pending until those plans finish.

## Self-Check: PASSED

- Created and modified files exist: `src/vi.h`, `src/machine.c`, `tests/time_mmio_api.c`, `14-VI-SOURCES.md`; baseline copy `build-phase14-baseline/check-report-14-02.json` exists.
- Commits reachable from HEAD: `5ee1245`, `436b71b`, `4ec376d`; `gsd check evaluation-scope --plan 14-02 --commits-only` resolved them.
- Canonical gates: normal and sanitizer receipts `status: passed`; every task `<verify>` command re-run and passing.
