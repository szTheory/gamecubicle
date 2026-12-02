---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 08
subsystem: cpu-exception
tags: [mfmsr, mfspr, mtspr, SRR0, SRR1, msr-matrix, stage-19f, CPU-02]
requires: [19-07]
provides:
  - "mfmsr and mfspr/mtspr of SPR 26 and 27 (exact masks, has_intr only, raw 32-bit SRR stores) in src/machine.c"
  - "tests/int_forms_api.c, CTest int_forms_api, stage 19f landed in both lanes"
  - "oracle tags spr_lr, spr_ctr, spr_dec, spr_srr0, spr_srr1, spr_tbl, spr_tbu, spr_sprg0 to spr_sprg3"
affects: [19-09, 19-11, 20, 21]
key-files:
  created:
    - tests/int_forms_api.c
  modified:
    - src/machine.c
    - tools/irq_reference.py
    - CMakeLists.txt
    - fixtures/si-stages.txt
key-decisions:
  - "SRR number test sits before the time-base block (which refuses every number other than 268 and 269 itself); mfspr XO 339 and mtspr XO 467 only, so mftb with SRR numbers stays refused"
  - "Neighbour test uses an independent grammar classifier in the test; flips of the primary opcode (bits 26 to 31 of the shifted value) can name older legitimate instructions (addis), so they assert the interrupt hash is unchanged and refusals change nothing instead of demanding refusal"
requirements-completed: [CPU-02]
duration: 55min
completed: 2026-12-02
status: complete
commits: 3
plan_head_before: bb281d6d0874b863660af9982d39431ed6154dcf
plan_head_after: 2e8e368909ff76a5225194a8044a90ea2a717289
actuals:
  tokens: 14000
  tasks: 2
  commits: 3
---

# Phase 19 Plan 08: MSR and SRR forms, class matrix, stage 19f Summary

mfmsr and mfspr/mtspr of SRR0 and SRR1 exist on homebrew-int-1 only; the MSR class matrix, every reserved-bit neighbour, every SPR number 0 to 1023 and the four legacy profiles are covered by `int_forms_api` (eight floor cases, about 34,900 checks), stage 19f is landed and both canonical lanes are green.

## What was built

- `src/machine.c`: mfmsr (rD free, all else pinned) and mfspr/mtspr of SPR 26 and 27, matched before the time-base block. mtspr stores all 32 bits raw (oracle label `srr1_write_stores_raw`); refusal of refused SRR1 bits happens only at rfi. DEC (22), SPRG (272 to 275), HID and every other number stay refused with no mutation; LR, CTR and time-base reads unchanged. No change to `src/interrupt.h` was needed.
- `tests/int_forms_api.c`: floor cases `int_forms_encodings`, `int_msr_classes`, `int_msr_reserved_masked`, `int_mtmsr_refused_unchanged`, `int_rfi_masks`, `int_spr_srr_roundtrip`, `int_neighbour_refusals`, `int_legacy_form_refusals`. Expected outcomes come from the tagged storable, refused and restore masks and tagged per-bit values (static assertions tie the masks to the bits). Every refusal compares registers, pc, a RAM window, SI hash, interrupt hash and guest time. `--wrong-result` prints `EXPECTED_INT_FORMS_WRONG_RESULT observed=32768 expected=32769` on stderr, exit 42, empty stdout.
- Oracle check: `IRQ_REF_PASS vectors=4 tags=72`; self-test passes; `--check-history` passes.
- CMake target with TIMEOUT 22 (0.25 s normal, 5.2 to 5.3 s under ASan/UBSan, three runs each; 4 x 5.31 s rounded up). `19f` appended to `fixtures/si-stages.txt`.

## Verification (newly executed)

- Task 1 normal lane green before its commit; final: `--stage-controls`, `--preflight`, `--build-dir build` and `--build-dir build-sanitizers --sanitizers` all pass; receipt lists 19f; 17 of 17 CTest in both lanes. v0.6 counts unchanged.
- Exit-42 control confirmed by hand; one engine mutant (SRR path also accepting SPR 22) was caught by the neighbour test and reverted before any commit.
- Gate unedited since 19-02 (`tools/check.py`, `fixtures/original-sum.json` unchanged); no commit touches the oracle together with `src/`.

## Deviations from Plan

### Plan addition (from the 19-07 hand-off)

POW and ILE in SRR1 at rfi: covered by the 32-position SRR1 matrix, explicit cases (POW, ILE, each with EE), and a static assertion that both lie outside the restore mask yet inside the refused mask.

### Model amendment (plan-permitted, tag id missing)

Commit `33b6da9` (subject starts `model amendment`, touches only `tools/irq_reference.py`) added SPR-number tags so the SPR sweep and named refusals carry no untagged spec literals. No existing oracle value changed; self-test and the 19i check unaffected.

### Auto-fixed

**1. [Rule 1 - test bug] Synthetic RAM window address.** Found at the first run: the legacy observation helper read address 0 on the synthetic profile instead of `GC_RAM_BASE`. Fixed in the test before its commit.

### Notes

- The 1024 SPR range (ten-bit field) is the only untagged derived literal in the sweep; it is mechanical and commented.
- Opcode-flip neighbours are asserted weaker than other flips, as recorded in key-decisions.

## Known Stubs

None. DEC forms (SPR 22) are refused by design until 19-11, which flips the single named-refusal assertion in `int_neighbour_refusals` (the DEC loop entry) and the sweep skip lists.

## Threat Flags

None. T-19-22 (matrix on mtmsr and rfi), T-19-23 (`has_intr` gate, exact masks, neighbour and legacy refusals) and T-19-24 (full observation on every refusal) mitigated as planned.

## Notes for the orchestrator

- STATE.md plan counter may read one ahead because 19-14 ran out of order; not hand-edited.
- Pre-existing uncommitted `.planning/state.json` change left untouched.

## Self-Check: PASSED
