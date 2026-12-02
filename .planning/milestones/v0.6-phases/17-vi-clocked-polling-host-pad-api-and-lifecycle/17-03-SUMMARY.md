---
phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
plan: "03"
subsystem: si
tags: [si, poll-schedule, vi-boundary, sampling-rule, rumble-record, draft-test]

requires:
  - phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
    provides: pad_api.c oracle group, timed model and the frozen model_commit (17-01, 17-02)
  - phase: 16-probe-device-seam-and-si-register-file
    provides: si_poll_port delivery, gc_si_host store, gc_test_si seams
provides:
  - VI-clocked poll schedule inside the existing boundary processing (latch at field start, first poll at half-line 15, step 2 x max(X, 7), EN per port)
  - tick argument through si_poll_port, si_transfer and si_write32, and si_motor_deliver (rumble generation and change tick)
  - tests/pad_api_draft.c with poll_schedule_nominal, poll_schedule_reprogrammed, poll_short_field_clamp, poll_sampling_rule, built as the pad_api executable in both configurations with no CTest registration
affects: [17-04, 17-05, 17-06]

requirements-completed: [POLL-01, POLL-02]

model_order:
  model_commit: 6b2574c623e408d4f5a7e29e8a391e337b2acaa8
  first_src_commit: 784ce70

tech-stack:
  added: []
  patterns:
    - "Poll hook after vi_boundary in gc_advance: si_boundary takes the half-line count and the boundary tick, so src/si.h does not include src/vi.h and src/vi.h is untouched"
    - "Exact-instant probe: run to one instruction before a poll tick (no outcome added, hash unchanged inside one field), one more (exactly one outcome per EN port, state changed)"
    - "Test programs extend the oracle's own guest rows (row words without the closing branch plus appended delay, store and read steps), builder verified by rebuilding read_pair_p1 word for word"
    - "Draft test source is generated from tagged expectations: every expected literal is an oracle tag, each id used once, shared values go through one macro"

key-files:
  created:
    - tests/pad_api_draft.c
  modified:
    - src/si.h
    - src/machine.c
    - src/test_si.h
    - CMakeLists.txt

key-decisions:
  - "si_boundary gates on poll_en != 0 and fires on half_line == poll_next; a lock skip still advances poll_next (a dedicated X = 7 case proves the next instant still polls)"
  - "Hash append order after the host fields: generation (4 bytes x 4), change_tick (8 bytes x 4), poll_en (1), poll_step (4), poll_next (4); si_reset stays the whole-struct zero"
  - "The region store passes m->ticks (the storing instruction's own start tick, read before its retire add); gc_test_si_poll passes m->ticks; the poll hook passes the boundary's own tick"

patterns-established:
  - "Mutation controls on the device source (first poll 14, X floor 6 and 8, no clamp, no EN gate, EN bit order, poll hook off, lock skip removed, lock skip stalls the schedule, latch point moved, TSTART sampling) each fail a named case"

duration: 40min
completed: 2026-12-02
status: complete

actuals:
  tokens: 15300
  tasks: 2
  commits: 2
plan_head_before: afbbde68c823d50d347af005b825004f9818e8f0
plan_head_after: db000ccd4183061bede533e9e8cf58b9a7f6b518
---

# Phase 17 Plan 03: VI-clocked poll schedule and the pad_api draft Summary

**Polls now ride the VI half-line boundary (latched SIPOLL, first poll at half-line 15, step 2 x max(X, 7), per-port EN) with no second deadline, and four draft cases prove the exact poll instants and the sampling rule against the frozen oracle in both builds.**

## What changed

- `src/si.h`: `gc_si` gains `poll_en`, `poll_step`, `poll_next`, `generation[4]`, `change_tick[4]` (all zero means nothing armed, so `si_reset` is unchanged). New `si_poll_latch`, `si_boundary` (half-line count, field-ended flag, boundary tick), `si_motor_deliver` (level change sets level, adds 1 to generation, records the tick; the same level changes nothing). `si_poll_port`, `si_transfer` and `si_write32` take the tick. `si_hash` appends generation, change tick, EN, step, next, in that order, after the host fields.
- `src/machine.c`: `gc_advance` keeps `at` and `parity` as read before the call, stores the `vi_boundary` result in `field_ended`, calls `si_boundary` when `m->input`, then `video_latch` only when `field_ended && m->video`. The region store passes `m->ticks`; `gc_test_si_poll` passes `m->ticks` (name, prototype and contract unchanged).
- `src/test_si.h`: comment only (the poll seam delivers at the current model tick). `src/vi.h`, `tools/check.py` and `fixtures/original-sum.json` are unchanged from the phase base.
- `CMakeLists.txt`: `pad_api` executable from `tests/pad_api_draft.c` (links `gamecubicle_alloc_test`, includes `src`, C17 with `-Wall -Wextra -Wpedantic -Werror`), in the sanitizer compile list with its own sanitizer link line, no `add_test`.
- `tests/pad_api_draft.c`: 17 oracle guest rows embedded (all but `arm_split_b` and `motor_poll`), 205 tags checked by the oracle (202 still missing for later plans, 2 rows missing, no mismatch and no unknown id).

## Exact-instant probe results

Every probe: no outcome and (inside one field) an unchanged state hash at the retired count one before the tick, exactly one outcome per EN port and a changed hash at the tick. All passed in the normal and the sanitizer build.

| Case | Instants probed |
|------|-----------------|
| nominal | field 0 no poll; field 1 at 8339760 and 15938208; field 2 at 16447860 and 24046308 |
| nominal, mid-field SIPOLL store (X = 8, reads back at once) | field 1 second poll unchanged; field 2 first poll unchanged, then 16 half-lines apart (two probes) |
| per-port EN (ports {2}, {0,3}) | first poll delivers only the enabled ports; the others keep INBUF, SISR |
| reprogrammed (HLW 342) | 8292780, 14350284, field 2 at 14756580; out-of-range 341 first poll at 8339760 |
| reprogrammed mid-field store | field 1 nominal, field 2 starts at the nominal tick and polls at the 342-wide instants |
| short fields | 15 half-lines: no poll; 16: one poll at 8756748; field 1 (27) one poll |
| X = 0, 1, 6, 7, 8, 1023 | every poll instant of field 1 probed (37, 37, 37, 37, 32, 1 polls); X = 8 differs |
| EN = 0 | no outcome in two fields, state hash equal to the one after the field-1 start |
| sampling rule | set at one instruction before the poll tick seen, set at and after it not seen (seen by the next poll); idle INBUF equals the poll-time words; TSTART samples the store at the storing instruction; lock skip with retry (counter 1, old words kept, next instant delivers the then-current store, RDST set); X = 7 retry after a skip |

Guest-visible words (guest INBUF reads from the oracle's `read_pair_p1` row and from extended programs) match the oracle tags for all four ports and SISR.

## Lane and timing evidence

| Receipt | Result |
|---------|--------|
| `build-phase17/17-03-t1-normal.json` (at 784ce70) | passed, sanitizers false, `si_stages_landed ["16a","16b"]`, inventories si_api 6 and si_transfer_api 6, 15.1 s wall |
| `build-phase17/17-03-normal.json` (at db000cc) | passed, same stages and inventories, 14.8 s wall |

Host load average about 11 to 14 during all runs (other work on the machine). `pad_api` takes 0.04 s normal and 0.9 s wall under ASan/UBSan. Case checks: 6266, 3830, 13553, 6079.

## Model-first order check

The 17-02 `model_commit` 6b2574c is an ancestor of the first src commit 784ce70 and not the reverse; the model commit touched only `tools/si_reference.py` and the profile document; no oracle commit exists after it, so no model amendment was needed. Both plan verify commands passed as written (bash).

## Source fixes found by cases

None. No case exposed a defect in the implementation, and the oracle was not changed.

## Mutation controls run (each reverted, source touched and rebuilt after restore)

First poll 14 half-lines, X floor 6, X floor 8, step X, no clamp (2X + 2), no EN gate, EN bits reversed, hook disabled, lock skip removed, SIPOLL latched at half-line 1, TSTART sampled once: all fail a named case. A mutation that stalls the schedule on a lock skip first passed because the lock row's skipped poll is the last poll of its field; the `sampling_lock_retry` case was added so it now fails. A one-tick change to a tagged literal gives `SI_REF_MISMATCH` and the oracle check no longer counts as missing-only.

## Gaps for later plans

- The rumble generation and change tick are in the hash and updated, but no case reads them yet (the public read arrives in 17-04); the tick argument is therefore checked only through the hash changing at a poll. The "EN-cleared port leaves its motor untouched" part is covered for EN = 0 by hash equality and per port for INBUF and SISR; the per-port motor/generation read comes with 17-04.
- The `nogate` mutation (poll_en gate removed) only changes `poll_next` for EN = 0, and is caught by the EN = 0 hash equality, not by a poll count.

## Deviations from Plan

None - plan executed as written. No plan verify defects. `.planning/state.json` was modified before this plan and is not part of any task commit. POLL-01 and POLL-02 are marked complete here (behavior implemented and checked against the oracle); enrollment of the cases in the canonical gate is 17-06's final task.

## Known Stubs

None.

## Threat Flags

None. The new surface is the poll hook inside existing boundary processing; the plan's T-17-06 to T-17-11 mitigations are in place and covered (X floor and clamp cases, latch only on the field-end path, EN gate, hash and reset coverage, no CTest registration and no marker, Phase 16 tests and full normal lane green).

## Self-Check: PASSED

- src/si.h, src/machine.c, src/test_si.h, CMakeLists.txt and tests/pad_api_draft.c present; commits 784ce70 and db000cc are ancestors of HEAD; tests/pad_api.c does not exist; `add_test(NAME pad_api ` count 0.
