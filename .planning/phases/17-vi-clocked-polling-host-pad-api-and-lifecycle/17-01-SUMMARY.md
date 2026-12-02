---
phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
plan: "01"
subsystem: oracle
tags: [oracle, poll-schedule, host-pad-api, rumble, model-first]

requires:
  - phase: 16-probe-device-seam-and-si-register-file
    provides: tools/si_reference.py Model, vector builder, Rng and import gate; the guest header comment algorithm
provides:
  - pad_api.c group in tools/si_reference.py (PollBeam, timed model, T9 rules, 407 tags, 19 vector rows)
  - literal expectations for POLL-01, POLL-02, PAD-01, PAD-02 and the split scenarios of POLL-03
affects: [17-02, 17-03, 17-04, 17-05, 17-06]

actuals:
  tokens: 10200
  tasks: 3
  commits: 3
plan_head_before: 8acca031649b64bf395e2b3a0cc207d1b56775ae
plan_head_after: 258fc1b01157377b0b8183b594df65e3651cbdd8

tech-stack:
  added: []
  patterns:
    - "Event-driven closed-form VI beam inside the oracle (no import of time_reference, no per-instruction stepping)"
    - "Timed model event order at one tick: polls, probes after polls, host sets, probes after sets, guest accesses, probes after accesses"
    - "Guest rows built from steps (w, h, r, d, until) so every access carries its retired index and expectations are read off the same program"

key-files:
  created: []
  modified:
    - tools/si_reference.py

key-decisions:
  - "T9 rule table (project-defined, spec-derived, hardware-unverified) holds the VI reset values, 15-half-line first poll, 2 half-lines per X unit, X floor 7, sampling rule, motor record and the pad API layout; PollBeam reads them from the table"
  - "The five 17-02 conflict ids and model_commit appear nowhere in the oracle (grep clean); T9 rows use other names"
  - "Model gained generation and change_tick with one deliver_motor helper used by poll and TSTART; Phase 16 groups still check unchanged"
  - "Split cut points are the set instruction indices; set ticks are all multiples of 3, checked by the oracle"
  - "Checkpoint digest of a split scenario = FNV-1a-64 over, per poll checkpoint in time order, 4-byte little-endian words: per port INBUFH, INBUFL, level, generation, change tick, then SISR"

patterns-established:
  - "Model-only plan: only tools/si_reference.py changed; git history proves no src, include, tests, docs or CMake edit before the model"

requirements-completed: [POLL-01, POLL-02, POLL-03, PAD-01, PAD-02]

duration: 40min
completed: 2026-12-02
status: complete
---

# Phase 17 Plan 01: Poll model and pad API vocabulary in the oracle Summary

**Independent timed model of VI-clocked polling, the sampling rule, rumble records and the pad API vocabulary in `tools/si_reference.py`, committed before any poll code exists.**

No `model_commit` is recorded here; the model freezes at the end of 17-02, which records it.

## Accomplishments

- `PollBeam`: reset VI rows, HLW/field-length/SIPOLL latched at field start, closed-form poll instants. Nominal first poll of field 1 at 8339760 and second at 15938208; HLW 342 from field 1 gives 8292780 and 14350284, field 2 at 14571900.
- Timed `simulate` with the strict-after-T sampling rule, INBUF lock skip, TSTART sampling at the storing instruction and rumble triples (level, generation, change tick).
- 19 vector rows (`arm_nominal`, six X rows, three EN rows, `arm_reprog`, `arm_hlw341`, `arm_short15/16`, `arm_split_b`, `read_pair_p1`, `lock_probe`, `motor_poll`, `tstart_motor`). The `("h", off, value)` and counted-delay (`d`, `until`) kinds are added to the new builder only; the Phase 16 builder is unchanged.
- API constants, twelve button masks, wire samples, four API-level pads with their INBUF words, two split schedules (nominal and HLW 342 plus short field), seeded partition digest, call counts for budgets 1, 17, 4096 and the seeded partition, and the wrong-split pair (expected 0x1080AA55/0xAC532E2F, shifted 0x01811020/0x30405060).

## Counts

| Item | Before | After |
|------|--------|-------|
| `--tags --file pad_api.c` tags | absent | 407 |
| `--rows --file pad_api.c` rows | absent | 19 |
| self-test cases | 25 | 26 |
| known answers | 19 | 39 (20 added, all hand-stated) |
| self-test time | n/a | 0.09 s |

Known answers added: 15 x 15444, 525 x 15444, 8108100 + 231660, 8108100 + 507 x 15444, SIPOLL 0x00F602F0 decode, the four HLW 342 values, X clamp equivalence, short-field 15/16, sampling rule words, first-poll rumble triple, TSTART tick 33, wire samples -128 to 0 and 127 to 255, API pads equal the Phase 16 stores, L click 0x40 and R click 0x20 summing to 0x1F7F, encodings of mtctr, bdnz and sth, wrong-split pair, split call arithmetic.

## Commits

| Task | Commit | What |
|------|--------|------|
| 1 (tracer) | 683b3f8 | group, T9, PollBeam, build_timed, nominal tags, arm_nominal |
| 2 | 27787aa | HLW 342, short fields, X clamp, EN, sampling, lock, rumble |
| 3 | 258fc1b | API constants, pad words, split scenarios, partition, wrong split |

## Verification

All three plan verify commands passed after their commits (bash). Phase 16 checks still pass: `--check tests/si_api.c` (vectors=9 tags=144), `--check tests/si_transfer_api.c` (vectors=10 tags=176), `--check-doc` (conflicts=10). `git diff 1c42563..HEAD` outside tools/si_reference.py is empty for src, include, tests, fixtures, docs, CMake and tools/check.py. Tracer gate: `<verify>` is automated-only and passed end to end before expansion.

Negative controls run on scratch copies: first-poll offset 16 is caught by the known answers (exit 1). A latch boundary off-by-one (store at the field-start tick counted as before it) is NOT caught by this plan's self-test; the named model variants that catch it belong to 17-02.

## Deviations from Plan

None - plan executed as written. Plan verify commands ran as written with no defects. Note: `.planning/state.json` was already modified before this plan and is not part of any task commit.

## Known Stubs

None.

## Threat Flags

None. Only an offline Python tool changed; stdlib imports unchanged and the import gate still passes.

## Self-Check: PASSED

- tools/si_reference.py present; commits 683b3f8, 27787aa, 258fc1b are ancestors of HEAD.
