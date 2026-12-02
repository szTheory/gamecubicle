---
phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
plan: "02"
subsystem: oracle
tags: [oracle, self-test, model-variants, conflict-log, model-freeze]

requires:
  - phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
    provides: pad_api.c group, timed model and tag vocabulary (17-01)
provides:
  - self-test controls for the pad_api.c group including five named wrong-rule model variants
  - five poll conflict ids in the oracle and the profile document, plus the poll specification source checks
  - stage pin for the Phase 17 close and the pre-phase exported-symbol list
  - the frozen model anchor model_commit
affects: [17-03, 17-04, 17-05, 17-06]

model_commit: 6b2574c623e408d4f5a7e29e8a391e337b2acaa8

actuals:
  tokens: 9000
  tasks: 3
  commits: 3
plan_head_before: 0cefdf1779b32773bf7b5c63b09befa96768f49a
plan_head_after: a1a325448370c74894cf88f6431f4b3996387802

key-files:
  created: []
  modified:
    - tools/si_reference.py
    - docs/homebrew-si-profile.md
    - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-VALIDATION.md

key-decisions:
  - "Model variants run on a patched copy through run_variant: a table edit or a patched module global (PollBeam subclass, ORDER_SET), caught by a refused derivation, a failing known answer or a changed tag; the shipped tags are compared before and after"
  - "model_commit is the Task 2 commit, the last commit that changed tools/si_reference.py; later oracle changes need a commit subject containing 'model amendment'"

patterns-established:
  - "Wrong-rule variants as monkeypatched derivations with a shipped-model-unchanged check"

duration: 25min
completed: 2026-12-01
status: complete
---

# Phase 17 Plan 02: Model controls, conflict log and model freeze Summary

**The poll model is shown to reject five wrong rules, its five source conflicts are logged in oracle and document in one commit, and the model is frozen at `6b2574c623e408d4f5a7e29e8a391e337b2acaa8`.**

## Model freeze

`model_commit: 6b2574c623e408d4f5a7e29e8a391e337b2acaa8`. The model is frozen: any later change to `tools/si_reference.py` needs a commit whose subject contains `model amendment`, touching no file under src, include, tests or CMakeLists.txt, with its reason stated and listed in the SUMMARY of the plan that needed it. The two model plans (17-01, 17-02) changed exactly `tools/si_reference.py` and `docs/homebrew-si-profile.md` (plus planning files); `tools/check.py` and `fixtures/original-sum.json` equal the phase base.

## Counts

| Item | 17-01 close | After 17-02 |
|------|-------------|-------------|
| pad_api.c tags | 407 | 407 (unchanged) |
| pad_api.c vector rows | 19 | 19 (unchanged) |
| si_api.c / si_transfer_api.c tags | 144 / 176 | 144 / 176 |
| conflicts (`--check-doc`) | 10 | 15 |
| self-test cases | 26 | 34 |
| known answers | 39 | 39 |

## Self-test controls added (8 cases)

- A changed first literal of pad_api.c gives `SI_REF_MISMATCH <tag>`; a dropped `arm_nominal` row gives `SI_REF_MISSING row:arm_nominal`.
- Five variants, each derived on a patched copy and required to be caught:
  - `variant_first_poll_14` (first poll at 14 half-lines): a known answer fails.
  - `variant_step_x` (step X instead of 2X): the model refuses to derive (its nominal-schedule shape check trips).
  - `variant_clamp_6` (clamp to 6): a known answer fails (X = 6 no longer equals X = 7).
  - `variant_sipoll_at_poll` (SIPOLL read at the first poll instead of the field start): the model refuses to derive (field 0 would poll).
  - `variant_set_seen_at_tick` (a set at the poll tick seen by that poll): the model refuses to derive (the wrong-split pair would no longer differ).
- The wrong-split pair differs (expected and shifted INBUFH and set tick), and the shipped tags and known answers are unchanged after all variants ran.

Note on wording: three variants are caught earlier than the plan's "fail a known answer or change a tag" by the model's own shape requirements. That is a stricter catch of the same kind; the 17-01 note that a latch boundary off-by-one is not caught remains as recorded there (not a plan variant).

## Conflict rows

`poll_first_offset`, `poll_x_unit`, `poll_en_gate`, `motor_delivery_event` and `poll_latch_point`, each with positions, choice and the label spec-derived, hardware-unverified, added to `CONFLICTS` and to the document table by the same commit (`6b2574c`); `--check-doc` reports `SI_REF_DOC_PASS conflicts=15`.

## Source-check dispositions (`### Poll specification source checks`)

| Check | Disposition |
|-------|-------------|
| RDST clear point | Resolved by project rule: either INBUF word read clears RDST (one code source D agrees, B reads H then L) |
| INBUF lock vs a second code source | Unresolved, project-defined: lock stays, poll during lock skipped and retried |
| First-poll offset and X units | Adopted from the single code source D: 15 half-lines, step 2X half-lines, X floor 7; logged `poll_first_offset`, `poll_x_unit` |
| Motor-field delivery events | Project reads OUTBUF at poll and TSTART, SISR WR stays a no-op, EN honored; logged `motor_delivery_event`, `poll_en_gate`; `poll_latch_point` logged for the register latch |

The D files were read by Phase 17 research on 2026-12-01 and were not re-fetched here; the document says so. GPL source used for facts only.

## Commits

| Task | Commit | What |
|------|--------|------|
| 1 | 7e3afda | self-test controls and five variants (oracle only) |
| 2 | 6b2574c | five conflict rows, document rows and source checks (model_commit) |
| 3 | a1a3254 | stage pin in 17-VALIDATION.md |

## Lane receipt (normal canonical, at a1a3254)

`python3 tools/check.py --build-dir build` passed, 18.0 s wall, report total 17.92 s, si_stage 0.75 s, `si_stages_landed ["16a", "16b"]`, `si_inventories {"si_api": 6, "si_transfer_api": 6}`, sanitizers false. Host load average about 13 during the run (other work on the host). Receipt copied to `build-phase17/17-02-normal.json`. The pre-phase exported-symbol list (20 symbols) equals the Phase 16 list. Stage pin `expected_stages_phase17_close: ["16a", "16b", "17"]` is in 17-VALIDATION.md.

## Verification

All three plan verify commands passed as written (bash). Self-test `cases=34 known_answers=39`, `--check-doc conflicts=15`, SI checks of tests/si_api.c and tests/si_transfer_api.c ran in the lane.

## Deviations from Plan

None - plan executed as written. No plan verify defects. `.planning/state.json` was already modified before this plan and is not part of any task commit. No requirements were marked complete (model-only plan; implementing plans do that).

## Known Stubs

None.

## Threat Flags

None. Only an offline stdlib Python tool and documentation changed.

## Self-Check: PASSED

- tools/si_reference.py, docs/homebrew-si-profile.md and 17-VALIDATION.md present; commits 7e3afda, 6b2574c, a1a3254 are ancestors of HEAD; model_commit equals the last commit touching tools/si_reference.py.
