---
phase: 20-decrementer-pi-vi-and-si-interrupt-lines
plan: 02
subsystem: interrupt-decrementer
tags: [decrementer, interrupt, oracle, closed-form, latch, seam]
requires: [20-01]
provides:
  - "DEC as a closed form of the time base in src/interrupt.h (intr_dec_crossing, intr_dec_settle, intr_dec_read, intr_dec_write, intr_dec_settled)"
  - "mfspr/mtspr SPR 22 on homebrew-int-1 only; sign-bit write refused with GC_UNSUPPORTED and no mutation"
  - "0x900 entry after external in intr_pending, one latched request, taken counter, same entry masks"
  - "settled private hash and snapshot (slots 8 to 12), seam rebase in gc_test_time_set_ticks, interrupt invariants in gc_test_vi_consistent"
  - "oracle rows int_dec_main/int_dec_handler and scenario dec_tracer (separate model amendment)"
  - "20-ORACLE-SOURCES.md opened"
affects: [20-03, 20-05, 20-07, 20-08]
key-files:
  created:
    - .planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-ORACLE-SOURCES.md
  modified:
    - tools/irq_reference.py
    - src/interrupt.h
    - src/machine.c
    - src/test_int.h
    - tests/int_api.c
    - tests/int_forms_api.c
    - tests/int_lifecycle_api.c
key-decisions:
  - "intr_pending takes the time base (not ticks) so interrupt.h needs no dependency on vi.h; machine.c passes ticks / 12 at the delivery check"
  - "Settle runs after the EE test and after the external-line test, so legacy profiles and EE-clear loops add nothing and a held external line never settles the DEC"
  - "The seam re-anchors at the new time base with the old reading (plan rule); the settled form (anchor on the last crossing) is canonical only for the normal flow, not across a seam"
requirements-completed: []
duration: 40min
completed: 2026-12-02
status: complete
commits: 5
plan_head_before: b26c868
plan_head_after: 0d56518989dfa14cd847f15fd0e7d78c298f66de
actuals:
  tokens: 26000
  tasks: 2
  commits: 5
---

# Phase 20 Plan 02: Decrementer implementation Summary

The decrementer is live on homebrew-int-1 as a closed form of the time base with one latched request, a 0x900 entry after external, a sign-bit refusal, a seam rebase and a settled hash and snapshot; both canonical lanes are green.

## Outcome

- Oracle first (commit 16a0c76, oracle only): guest-realistic rows `int_dec_main` (EE, load zero, mtspr 22, no-ops) and `int_dec_handler`, scenario `dec_tracer`, three hand-derived known answers (deadline: write at index 4, time base 1, crossing 2, first fetch 8; entry: vector 0x80000900, SRR0 0x80003120, SRR1 0x8000, MSR 0; end state: 11 retired, pc 0x80003124, 33 ticks) and two hand cases. Self-test: 76 cases, 23 known answers (was 20).
- Tracer (242f802): `int_dec_tracer` in `tests/int_api.c` with 11 tagged `sc_dec_tracer_*` literals (tags 23 to 35 with the later cases); pc after the call and retired counts pin the entry index (not before 8, entered at 8); a control machine with no DEC write never enters.
- Completion (5e4adf9): priority and hold (external first, request stays latched across the entry and across a second external entry, taken after the EE-restoring rfi, cleared when taken), settle arithmetic by hand from the closed form (three-epoch stall yields one request, anchor on the last crossing; settling early or late hashes equal), seam rebase (refusal leaves the hash unchanged, no fabricated request, a latched request survives), snapshot slot map documented in `src/test_int.h`.
- A post-implementation model amendment (0d56518, oracle only) requires the `sc_dec_tracer_*` ids in the `int_api.c` tag group so deleting the tracer literals fails `--check`.
- Gate: `python3 tools/check.py --build-dir build` and `--build-dir build-sanitizers --sanitizers` both exit 0 at the final code. `src/vi.h` untouched, slice-end computation untouched, entry-ticks assertion intact, legacy instantiation of the capability-split loop has no delivery test (the DEC code lives in the `intr` branches only). The cost re-measure is plan 03.

## Mutant control

Lifecycle mutant (recorded in the commit message): dropping the `dec_anchor` field from the hash input in a scratch edit of `src/interrupt.h` made `int_lifecycle_api` fail (`int_life_reset`: hash against `fnv_snapshot`, and `int_life_state_fuzz`); the file was restored byte for byte and the case passes again.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Forms and lifecycle flips landed in the Task 1 commit**
- **Found during:** Task 1 verification
- **Issue:** The DEC reset value (0xFFFFFFFF, required by the tracer) makes every reset snapshot nonzero and the live SPR 22 forms contradict the "refused" assertions in `tests/int_forms_api.c` and `tests/int_lifecycle_api.c`, so the normal lane the Task 1 verify requires was red without them.
- **Fix:** The assertion flips (DEC out of the named block, both sweep skip lists and the lifecycle refused list; reset snapshot helper `is_reset_snap`; request slot and armed slot validity; DEC words in the legacy refusal list; new `int_dec_forms` case with the reset reading, a closed-form read-back and the sign-bit refusal) were made in commit 242f802. Task 2 kept the hash/snapshot settle, seam and the mutant control.
- **Files modified:** tests/int_forms_api.c, tests/int_lifecycle_api.c
- **Commit:** 242f802

**2. [Rule 2 - Missing critical functionality] Extra cases beyond the plan list**
- `int_dec_priority`, `int_dec_seam`, `int_dec_settle` in `tests/int_api.c`, and `int_dec_forms` in `tests/int_forms_api.c`, to give the latch, priority, rebase and refusal rules direct evidence in this plan (plan 03 adds the stage test).

### Scope notes

- The plan commit ledger (protocol 0c) was not created at the first commit; `plan_head_before` is the HEAD at plan start (b26c868) and `commits: 5` was measured with `git rev-list --count b26c868..HEAD`.
- `include/gamecubicle/gamecubicle.h` already said "the external and decrementer exceptions vector"; that sentence is now true, so it was left unchanged (the device sentence stays true).
- The `.planning/state.json` change that existed before this plan was left as found apart from the standard state commands. `tools/check.py` and `fixtures/original-sum.json` were not touched.
- CPU-04 is delivered by plan 03 and was restored to Pending after the completion tooling (see the final commit).

## Auth gates

None.

## Known Stubs

None.

## Threat Flags

None. The only new surface is the guest-visible SPR 22 forms, covered by T-20-05 to T-20-09 (sign-bit refusal before mutation, forms only in the interrupt branches, legacy refusal covered by `int_legacy_form_refusals`).

## Self-Check: PASSED

SUMMARY claims verified: the five commits (16a0c76, f3ed756, 242f802, 5e4adf9, 0d56518) are ancestors of HEAD; the oracle source log exists; both canonical lanes exited 0 at the final code.
