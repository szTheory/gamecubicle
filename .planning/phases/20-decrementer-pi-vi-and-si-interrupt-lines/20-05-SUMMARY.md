---
phase: 20-decrementer-pi-vi-and-si-interrupt-lines
plan: 05
subsystem: interrupt-device-lines
tags: [vi-6c, inspector, public-api, oracle, tracer, lifecycle]
requires: [20-04]
provides:
  - "VI offset 0x6C as a stored 16-bit register (bit 0, reset 0) on homebrew-int-1 only: field vi_6c in gc_intr, hashed after the PI mask, snapshot slot 14"
  - "public gc_interrupt_state (56 bytes), GC_INT_EXTERNAL_PENDING 1, GC_INT_DECREMENTER_PENDING 2, GC_INT_DELIVERABLE 4 and gc_read_interrupt_state"
  - "oracle: 6C tags, lhz encoder, row int_vi6c_main, inspector layout and bit tags, scenario probes (vi_tracer, dec_tracer, dec_latch), four labels"
  - "tests/int_api.c cases int_vi_6c_tracer and int_state_tracer"
affects: [20-06, 20-07, 20-08]
key-files:
  created: []
  modified:
    - tools/irq_reference.py
    - src/interrupt.h
    - src/machine.c
    - src/test_int.h
    - include/gamecubicle/gamecubicle.h
    - tests/int_api.c
    - tests/int_lifecycle_api.c
    - .planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-ORACLE-SOURCES.md
key-decisions:
  - "The 0x6C register lives in gc_intr and is handled in the 16-bit slow read and write paths behind has_intr; src/vi.h is untouched and the 32-bit composition still faults because offset 0x6E stays a hole"
  - "The inspector reads a settled copy at the current time base; external_level in src/machine.c is the one formula for the external line and is shared by the delivery check and the inspector, so the reported external bit is exactly what delivery uses"
  - "The frozen layout, refusal order and bit values were implemented exactly; no decision checkpoint was needed"
requirements-completed: []
duration: 55min
completed: 2026-12-02
status: complete
commits: 7
plan_head_before: 08cfbb67555e6e548102857d86fd01ba386e8e4c
plan_head_after: 22a18418685820b837a9d0fd37343c66cc3185ab
actuals:
  tokens: 21000
  tasks: 2
  commits: 7
---

# Phase 20 Plan 05: VI 0x6C register and the interrupt inspector Summary

The new profile now stores and reads back the 16-bit VI register at 0x6C, and the public read-only inspector `gc_read_interrupt_state` returns the frozen 56-byte struct. Both canonical lanes are green (normal and ASan/UBSan, exit 0 at the final code).

## Outcome

- Model amendment 1 (cae18a4, oracle only): tags `vi_6c_offset`, `vi_6c_addr` (0xCC00206C), `vi_6c_mask` (0x0001), `vi_6c_reset` (0), `vi_6e_hole`, three readbacks (1, 0, 1 by the bit-0 mask), an `lhz` encoder (primary opcode 40), row `int_vi6c_main`, hand cases and two known answers, labels `vi_reg_6c_mask`, `vi_reg_6c_reset` (single-source) and `vi_reg_6c_reset_source_conflict` (Dolphin 1 versus libogc 0, project-defined, hardware-unverified). Facts logged in 20-ORACLE-SOURCES.md (0a135ad).
- Task 1 (7783827): `vi_6c` in `gc_intr` (reset 0 through the whole-struct reset), hashed after the PI mask, snapshot slot 14 (slot 15 stays reserved). The 16-bit slow paths of `src/machine.c` handle offset 0x6C only when the machine has the interrupt capability (a store keeps bit 0); every other profile reaches the unchanged table lookup and faults as before. `int_vi_6c_tracer`: the oracle row through the real loop (readbacks 1, 0, 1, state and hash returning to the reset values, eleven instructions at exactly the model clock, no entry), reset restores 0, ten malformed forms (32-bit at 0x6C and 0x68, halfword at the 0x6E hole, misaligned, byte store) fault with registers, hashes, ticks and the stored register unchanged both with and without a prior store, and the halfword and word accesses fault unchanged on the legacy profiles. Lifecycle: slot 14 checked (at most bit 0), `fnv_snapshot` hashes `s[14]`, the spare-word control moved to slot 15, new controls for slot 14 above 16 bits and with a dropped bit, fuzz words for halfword stores and a load at 0x6C with gates sized from measured counts (1,015 calls end with the register set, 27 episodes end with it set; gates 500 and 13).
- Model amendment 2 (ae97d7e, oracle only): inspector layout tags (size 56 and the twelve offsets), the three pending bit values and the pending rule, scenario probes (state after n retired instructions, before the delivery check of fetch n) for `vi_tracer` (entry point, inside the handler, end), `dec_tracer` (end) and `dec_latch` (latched with EE clear, then with EE set), the DEC reading as a closed form independent of the emulator, label `int_state_layout_contract`. Hand-derived known answers: entry point pending 5, DEC 0xFFFFF5F1; handler pending 1 with EE clear; end pending 0, DEC 0xFFFFF5EF; latch pending 2 then 6. Logged (463abe3). A small follow-up amendment (d94c5fc, oracle only) made all nine fields of the `dec_latch` probes required tags.
- Task 2 (22a1841): public `gc_interrupt_state` (offsets 0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 48; size 56), three pending macros, `gc_read_interrupt_state` with its contract comment in the style of the pad output block (const, capability before struct_size, exact size, refusals leave `*out` untouched, whole struct written). Static assertions on size, every offset and the bit values sit beside the pad and video assertions. `int_state_tracer` checks the tagged offsets with `offsetof`, every field against the oracle probes (poisoned output so the zero flags and reserved words are proof), two reads returning the same bytes, hash and registers equal before and after each read, and the reset state; `int_state_refusals` (inside the same case) covers NULL, wrong sizes (0, 1, 54 to 111 and 0xFFFFFFFF), and the four legacy profiles with a garbage size field (the capability answer comes first).
- Gate: `python3 tools/check.py --build-dir build` and `python3 tools/check.py --build-dir build-sanitizers --sanitizers` both exit 0 at the final code; `--check` passes for `tests/int_api.c` (vectors 10, tags 143) and `tests/int_lifecycle_api.c` (vectors 4, tags 30); `--check-history` passes; oracle self-test 93 cases, 39 known answers; `src/vi.h`, docs, consumer, README, `tools/check.py` and `fixtures/original-sum.json` are byte-identical to the phase base; the `gc_stop` enum line is unchanged and the public header has no injection name.

## Mutant controls

Scratch edits, restored byte for byte: (1) dropping `vi_6c` from the hash failed `int_life_reset`, `int_life_alloc_counts`, `int_life_alloc_failure_five_profiles`, `int_life_state_fuzz` and `int_vi_6c_tracer`; (2) making the deliverable bit ignore EE failed `int_state_tracer`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Test-only corrections while writing `int_vi_6c_tracer`**
- **Found during:** Task 1 first run
- **Issue:** two of my own expectations were wrong: a byte load (`lbz`) is not an accepted instruction on this ISA subset (it stops unsupported, not with a memory fault), and the synthetic profile has no halfword forms.
- **Fix:** removed the `lbz` form and exercised the halfword forms on the VI, SI and flat profiles only (the synthetic profile still gets the word access). No library change and no expected oracle value was edited.
- **Commit:** 7783827

**2. [Scope note] Extra oracle amendment and oracle red windows**
- The first amendment of each task extends `REQUIRED` for `int_api.c` before the tracer exists (the oracle-first ordering of plan 04), so `--check tests/int_api.c` was red between the amendments and the matching source commits and green again at each feat commit. A third small amendment (d94c5fc) was needed because the `dec_latch` probe table in the test tags all nine fields. Nothing was pushed.

**3. [Process note] One-off oracle truncation**
- An edit script truncated `tools/irq_reference.py` before any commit; the file was restored from the committed amendment and the same edits re-applied from a saved script. No committed content was affected.

## Auth gates

None.

## Known Stubs

None.

## Threat Flags

None. The register is reachable only behind the capability in the 16-bit slow paths (T-20-22, legacy and 32-bit fault cases, `src/vi.h` untouched); the inspector is const with a settled-copy read and equal hashes before and after (T-20-19), writes the whole struct and refuses without touching `*out` (T-20-20), follows the NULL, capability, size order (T-20-21) and adds no injection function or stop value (T-20-23).

## Requirements

VI-01 and API-01 stay Pending: this plan delivers the implementation half and the tracer cases; stages 20l (plan 07) and 20n (plan 08) prove them. The checkboxes and traceability rows were restored after the completion tooling ran.

## Self-Check: PASSED

Verified: commits cae18a4, 0a135ad, 7783827, ae97d7e, 463abe3, d94c5fc and 22a1841 are ancestors of HEAD; every amendment commit touches only `tools/irq_reference.py` and precedes the matching source commit; `int_vi_6c_tracer` and `int_state_tracer` are in the `int_api` report; both canonical lanes exited 0.
