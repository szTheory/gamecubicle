---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 04
subsystem: probe
tags: [probe, gate-decision, PROBE-01, PROBE-02, stage-19p]
requires: [19-03]
provides:
  - "fixtures/irq-probe/gate-decision.json: machine-read PROBE-01 decision (within-cut), marker of stage 19p"
  - "19-GATE-DECISION.md prose note with the evidence trail"
  - "tools/probe_irq.py --check verifies every decision pin; --check-frozen-history is an explicit git-backed comparison outside the gate"
  - "stage 19p landed in fixtures/si-stages.txt; both canonical lanes green"
affects: [19-05, 19-10, 19-13, 21]
key-files:
  created:
    - fixtures/irq-probe/gate-decision.json
    - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-GATE-DECISION.md
  modified:
    - tools/probe_irq.py
    - fixtures/si-stages.txt
    - .planning/ROADMAP.md
    - .planning/LESSONS.md
key-decisions:
  - "Outcome within-cut by the frozen rule on the first pinned compile; compiled guest and --irq route stay in v0.7, REQUIREMENTS unchanged"
  - "emergent_semantic margin is recorded as headroom against the semantic cap (5 - 0 = 5) because the cut has no separate emergent bound"
  - "--check now demands the decision file; check() keeps it optional for synthetic self-test roots"
requirements-completed: [PROBE-01, PROBE-02]
duration: 40min
completed: 2026-12-02
status: complete
commits: 2
plan_head_before: bab1973fc7483bb4d0ea51e555dbf56c565974a5
plan_head_after: ed801ee794cb4b9bc2e18f96924f988bdd25fc7b
actuals:
  tokens: 14000
  tasks: 2
  commits: 2
---

# Phase 19 Plan 04: PROBE-01 gate decision and stage 19p Summary

Verdict: **within-cut** (compile 1 of 3, margins semantic 2, total 3, declared-assembly semantic 1; three new semantic forms, all declared assembly, none emergent from compiled C). The compiled ISR guest and the `--irq` route stay in v0.7; no scope text moved. Stage 19p is landed and both canonical lanes are green.

## Commits
- 6cd8b23 `docs(19-04)`: decision json and prose note, `probe_irq.py` decision verification, `19p` appended to `fixtures/si-stages.txt`.
- ed801ee `docs(19-04)`: ROADMAP decision sentence (exactly one occurrence of "PROBE-01 gate decision recorded:") and LESSONS observations.

## Verification
- `probe_irq.py --check` (decision_verified true, guest_producer_invocations 0), `--self-test` (30 cases, 5 new for decision pins, outcome/verdict mismatch, keys/format/duplicate key, file demanded and drifted on disk, frozen-region comparison), `--check-frozen-history` (PROBE_IRQ_HISTORY_PASS; frozen region identical to 2d08c9a).
- `check.py --preflight`, `--stage-controls`, `--check-docs` pass. Both lanes (`build`, `build-sanitizers --sanitizers`) exit 0; both receipts list landed `['16a','16b','17','18','18g','18m','19p']`.
- No `tools/check.py` or `fixtures/original-sum.json` change since the 19-02 admission (admission ranged check passes); no gate or CMake reference to `--check-frozen-history`.
- REQUIREMENTS.md requirement text equals 62d2f92 after normalizing checkbox and status cells.

## Deviations from Plan
None - plan executed as written. Notes: the plan's `initial_*` hashes for earlier variants do not exist (one compile), so the decision records `earlier_variants: []`; the plan's "margin ... emergent semantic" was recorded as headroom against the semantic cap and documented in the decision note.

## Known Stubs
None.

## Threat Flags
None.

## Self-Check: PASSED
`fixtures/irq-probe/gate-decision.json`, `19-GATE-DECISION.md`, commits 6cd8b23 and ed801ee are present and ancestors of HEAD; `commits: 2` measured from the plan ledger.
