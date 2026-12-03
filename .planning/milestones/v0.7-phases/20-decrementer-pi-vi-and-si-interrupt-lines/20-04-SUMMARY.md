---
phase: 20-decrementer-pi-vi-and-si-interrupt-lines
plan: 04
subsystem: interrupt-device-lines
tags: [pi, vi, si, external-line, level, oracle, tracer, lifecycle]
requires: [20-03]
provides:
  - "PI cause (0xCC003000) and mask (0xCC003004) as 32-bit region rows behind a needs_intr gate; derived SI and VI cause bits, constant bit 16, mask stored under 0x3FFF"
  - "VI and SI line derivation at the delivery check (no stored line, no queue); intr_select keeps the priority order in one place"
  - "pi_mask in gc_intr, hash field after the decrementer fields, snapshot slot 13, lifecycle fuzz and violation control"
  - "oracle: PI tags, sth encoder, vi_di_first_fetch, si_tcint_first_fetch, rows int_vi_*/int_si_*, scenarios vi_tracer and si_tracer, nine labels"
  - "tests/int_api.c cases int_lines_tracer, int_si_line_tracer, int_pi_legacy_faults_tracer"
affects: [20-05, 20-06, 20-07, 20-08]
key-files:
  created: []
  modified:
    - tools/irq_reference.py
    - src/interrupt.h
    - src/machine.c
    - src/test_int.h
    - src/si.h
    - include/gamecubicle/gamecubicle.h
    - tests/int_api.c
    - tests/int_lifecycle_api.c
    - .planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-ORACLE-SOURCES.md
key-decisions:
  - "intr_pending(s, tb) keeps its signature for the existing tests and is now the test-line-only wrapper over the new intr_select(s, tb, external); src/machine.c computes the external level after the EE test (test line, then device lines only when pi_mask is nonzero)"
  - "The VI and SI line helpers and the PI rows live in src/machine.c; src/vi.h is untouched and src/si.h changed in comments only"
  - "The lifecycle checker mirror of the hash (fnv_put of s[13]) and the slot-13 validity rule were updated in Task 1 so the normal lane stayed green at that commit; the violation control, fuzz words and mutant control came in Task 2"
requirements-completed: []
duration: 60min
completed: 2026-12-02
status: complete
commits: 5
plan_head_before: eba0c39c37d5fde7ad3e9f46a812debccea921e5
plan_head_after: 2da31c54e06daefe89f6eecbd6445f7985b59da0
actuals:
  tokens: 18000
  tasks: 2
  commits: 5
---

# Phase 20 Plan 04: PI rows and the VI and SI device lines Summary

Real devices now raise the external line on homebrew-int-1: a DI0 display interrupt and an SI transfer completion each reach 0x500 through the PI mask at oracle-derived fetch indexes, with the lines computed from existing device state at the delivery check and nothing stored or queued. Both canonical lanes are green.

## Outcome

- Model amendment 1 (ef386bb, oracle only): PI constants as tags, an `sth` encoder (primary opcode 44, hand-checked words 0xB0872030 and 0x90673004), `vi_di_first_fetch` (frame half-line 2 x (VCT - 1) plus one when HCT is above the width, 15,444 ticks per half-line, first fetch whose start tick reached it), rows `int_vi_main` and `int_vi_handler`, scenario `vi_tracer` (DI0 for VCT 2, HCT 1: tick 30,888, fetch 10,296, acknowledge store at index 10,298, rfi 10,299, 10,304 retired, 30,912 ticks), hand-derived known answers (the doc's DI2 and DI3 polls cross-check at 36,036 and 41,184 fetches), six labels `pi_cause_write_ignored`, `pi_bit16_constant`, `pi_mask_width_3fff`, `pi_mask_reset_zero`, `vi_line_formula`, `vi_di_target_width`. Self-test 85 cases, 31 known answers. Facts recorded in 20-ORACLE-SOURCES.md (b3b1521).
- Task 1 (def5c39): `needs_intr` gate on the region table; one region of two 32-bit registers (span 8, so other offsets are unmapped holes); cause read derives the VI bit plus constant bit 16, cause stores are ignored, the mask stores `value & 0x3FFF`; `vi_line_level` (OR over DI0 to DI3 of INT status and enable bit 12) computed from `gc_vi` fields at the call; `pending_vector` (EE, then test line, then device lines only when `pi_mask` is nonzero, then DEC via `intr_select`); `pi_mask` hashed after `dec_armed` and carried in snapshot slot 13. `int_lines_tracer` runs the oracle rows through the real loop (entry before fetch 10,296 with SRR0 at the spin, cause 0x10100 read by the handler, acknowledge at the source, no re-entry) with two negative controls (a mask naming only the SI bit, DI0 with the enable bit clear).
- Model amendment 2 (17a3451, oracle only): `si_line`, `si_tcint_first_fetch` (the profile document completes a manual transfer inside the SICOMCSR store, so the first fetch after the store sees TCINT), rows `int_si_main` and `int_si_handler`, scenario `si_tracer` (entry before fetch 9, acknowledge store at index 11, 17 retired, 51 ticks, cause 0x10008), labels `si_line_formula`, `si_line_tcint_at_store`, `int_state_pi_mask_in_hash`. The profile document fixed every rule needed, so no checkpoint was raised.
- Task 2 (2da31c5): SI line helper (RDSTINT and read-status mask, or TCINT and transfer-complete mask) in the cause bit 3 and the external line; `int_si_line_tracer` with two controls (a VI-only mask, the transfer-complete mask bit clear); `int_pi_legacy_faults_tracer` (the cause load and mask store fault unchanged on the four legacy profiles; on the interrupt profile twelve malformed forms fault with registers, hashes and ticks unchanged; cause store ignored with the hash unchanged; mask all-ones reads back 0x3FFF; reset clears it); lifecycle violation control `bad[13]` above 0x3FFF, fuzz stores and loads of both PI registers (a wide register for masks above bit 13) with gates sized from measured counts (1,220 calls end with a nonzero mask, 615 with bit 13 set, 34 episodes end with a mask a reset clears; gates 600, 300, 15); comment rewrites in the public header, `src/si.h` and `src/interrupt.h`.
- Gate: `python3 tools/check.py --build-dir build` and `python3 tools/check.py --build-dir build-sanitizers --sanitizers` both exit 0 at the final code; `--check` passes for `tests/int_api.c` (vectors 8, tags 65) and `tests/int_lifecycle_api.c` (vectors 4, tags 30); `--check-history` passes; `src/vi.h`, docs, consumer and README are byte-identical to the phase base; `tools/check.py` and `fixtures/original-sum.json` were not touched.

## Mutant controls

Scratch edits (restored byte for byte, `git status` clean of src afterwards): (1) the VI line ignoring the enable bit made `int_lines_tracer` fail on the disabled-DI0 control; (2) dropping the mask from the hash made `int_lifecycle_api` fail (`int_life_reset`, `int_life_alloc_counts`) and `int_pi_legacy_faults_tracer` fail; (3) an inverted TCINT mask test made `int_si_line_tracer` fail at the entry. A first attempt at mutant 1 did not compile (unused variable under -Werror), so the old binary ran; it was redone with a form that compiles.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Lifecycle hash mirror moved into Task 1**
- **Found during:** Task 1 normal-lane run
- **Issue:** the hash gained the mask field in Task 1, so `int_lifecycle_api` (its own FNV mirror and slot-13-must-be-zero rule) failed and the plan's Task 1 requirement that the normal lane pass could not hold.
- **Fix:** `fnv_snapshot` appends `fnv_put(h, s[13], 4)` and `snapshot_valid` allows slot 13 up to 0x3FFF in the Task 1 commit; the violation control, fuzz words, gates and mutant control stayed in Task 2.
- **Files modified:** tests/int_lifecycle_api.c
- **Commit:** def5c39

**2. [Scope note] Transient red between the first amendment and the tracer**
- The first amendment extends `REQUIRED` for `int_api.c` before the tracer exists (oracle-first ordering), so `--check tests/int_api.c` was red at ef386bb and b3b1521 and green again from def5c39. Nothing was pushed.

**3. [Scope note] intr_pending split**
- `intr_pending` could not stay the single function because the device lines need the machine; it is now a wrapper over `intr_select`, which holds the priority order. The existing tests that call `intr_pending(&state, tb)` are unchanged and pass.

## Auth gates

None.

## Known Stubs

None. Bits 0 to 2, 4 to 7 and 9 to 13 of the PI mask are stored and never fire (no device behind them); this is the labeled rule, not a stub.

## Threat Flags

None. The new MMIO window is gated on the capability (T-20-14, proved by the legacy-fault case), no line is stored or queued (T-20-15, diff gate), the mask width and bit 16 are tagged (T-20-16), the mask is in hash, snapshot and fuzz with a dropped-field mutant control (T-20-17), and the stale comments are rewritten (T-20-18).

## Requirements

PI-01 and PI-02 stay Pending: this plan delivers the implementation half and the tracer cases; stage 20l (plan 07) proves them.

## Self-Check: PASSED

Verified: commits ef386bb, b3b1521, def5c39, 17a3451 and 2da31c5 are ancestors of HEAD; both amendment commits touch only `tools/irq_reference.py` and precede the matching source commits; the three tracer cases are in the `int_api` report; both canonical lanes exited 0; the public header, `src/si.h` diff is comment-only and the stale sentence is gone.
