---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "04"
subsystem: gate
tags: [check-py, admission, stage-pin, hooks, pkg-02]
status: complete
requires: ["18-03"]
provides:
  - "tools/check.py: SI_STAGE_PIN, si_pinned_stages, validate_si_stage_pin (canonical() refuses a landed set that differs from the pin before any build), SI_PROOF_LINE, pattern-required hooks, gc_test_si_events enrolled, probe.elf and the pin as base sources, fixture.elf as an 18g source, memoized si_pad_output_expected"
  - "fixtures/si-stages.txt: tracked stage pin 16a, 16b, 17"
  - "fixtures/original-sum.json: second and last v0.6 admission of tools/check.py"
key-files:
  created:
    - fixtures/si-stages.txt
  modified:
    - tools/check.py
    - fixtures/original-sum.json
    - .planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-VALIDATION.md
decisions:
  - "No enrolled name needed correction: the rehearsal found no mismatch, so the edit is Decisions 1-6 exactly as planned"
  - "The pin reader raises distinct one-line messages (SI stage pin missing, duplicate id, unknown id); the set comparison message is SI stage set differs from the pin: landed [...] pinned [...] with sorted lists"
  - "si_pad_output_expected returns a deepcopy of the memoized value so a caller cannot corrupt the cache"
actuals:
  tokens: 9000
  tasks: 3
  commits: 3
plan_head_before: 96b17d39dbe116a3f74e64efb599a10fad44b320
plan_head_after: bc68a3875b412d828f124855b5a50c4c74dc5a3e
requirements-completed: []
completed: 2026-12-02
---

# Phase 18 Plan 04: Second admission of tools/check.py Summary

The canonical gate now compares the landed SI stage set with the tracked pin `fixtures/si-stages.txt` (16a, 16b, 17), so a deleted or added stage marker fails the gate itself before any build. The edit was rehearsed in a scratch copy of the whole tree, committed once, admitted once, and both lanes passed three rounds plus one serial run each.

## Commits

| Task | Commit | Subject |
|------|--------|---------|
| 1 (tracer) | none | Scratch rehearsal only; nothing in the real tree changed |
| 2 | db4efcbc552cb0e15fb24bcb85abd55bcf6ebdf3 | feat(18-04): second admission edit of tools/check.py (check.py and the pin only) |
| 3 | 9a6879f0cde5c294544effcf4859cc0f725bc080 | chore(18-04): second admission, `source_sha256` only |
| 3 | bc68a3875b412d828f124855b5a50c4c74dc5a3e | docs(18-04): record the second admission in 18-VALIDATION |

Exactly two commits since the phase base e0de117 touch tools/check.py or fixtures/original-sum.json (the edit and the admission). No canonical lane ran between them.

## The edit (Decisions 1-6)

1. Stage pin (WR-02): `SI_STAGE_PIN`, `si_pinned_stages` (absent file, duplicate id, unknown id refused), `validate_si_stage_pin`, called in `canonical()` right after `si_stages_landed()`; not evaluated at import.
2. Hook patterns (IN-01): `SI_PROOF_LINE`; `validate_si_hook` refuses a hook without a pattern, otherwise needs exit 0, empty stderr and a fullmatch of the last stdout line; the 18g prepare, generate and check hooks carry the pattern (four patterned 18g hooks with the self-test); `si_stage_table_problems` flags an unpatterned non-campaign hook.
3. `gc_test_si_events` joins 16b; stage 17 lists `gc_test_si_set_pad`, `gc_test_si_state_hash`, `gc_test_si_events` (the three seams tests/pad_api.c uses besides the allocation seams).
4. `fixtures/si-probe/probe.elf` and the pin join SI_BASE_SOURCES; `fixtures/si/fixture.elf` joins the 18g sources.
5. F15: `_SI_PAD_OUTPUT` memo; the second call starts no process.
6. No other change, no enrolled-name correction.

Stage controls: 46 at the phase base, 57 now (six pin controls, one table control for an unpatterned hook, hook controls replaced by a proof acceptance and eight refusals).

## Rehearsal (scratch copy of the whole tree, removed afterwards)

- Edit, `--admit`, `reference_tools` reverted, normal and sanitizer lanes: green, stages [16a, 16b, 17] (evidence: build-phase18/18-04-rehearsal.log).
- `REHEARSAL_RED_PIN_MISSING FAIL: SI stage set differs from the pin: landed ['16a', '16b', '17'] pinned ['16a', '16b']`
- `REHEARSAL_RED_PIN_EXTRA FAIL: SI stage set differs from the pin: landed ['16a', '16b', '17', '18m'] pinned ['16a', '16b', '17']`

## Admission diff

`fixtures/original-sum.json`: `source_sha256` 209df15f... to 5f613ccd22ddb4b56616c6f24e7cb8b2d579c36ba43351661b4dd0e45bfd1a36 (the digest of the committed check.py). The `reference_tools.python` rewrite by `--admit` (3.14.4 to 3.15.2) was reverted; diff is one line.

## Post-admission lanes (newly executed, all passed, stages 16a, 16b, 17, 49 package evidence names, si_inventories 6/6/13)

| Run | Wall | Load average before to after |
|-----|------|------------------------------|
| round 1 normal -j4 | 12 s | 4.87 to 5.42 |
| round 1 sanitizers -j4 | 12 s | 5.42 to 6.14 |
| round 2 normal | 14 s | 6.14 to 6.85 |
| round 2 sanitizers | 12 s | 6.85 to 7.39 |
| round 3 normal | 14 s | 7.39 to 8.38 |
| round 3 sanitizers | 12 s | 8.38 to 8.85 |
| serial normal (GC_CTEST_SERIAL=1) | 21 s | 8.85 to 9.03 |
| serial sanitizers | 28 s | 9.03 to 9.70 |

Host load was high from other activity. These are runs on an already warm build, not the gated cost-bound measurement (that is 18-11).

## Deviations from Plan

None - plan executed exactly as written. Plan verify commands passed as written (Task 1, Task 2, both Task 3 checks).

## Known Stubs

None. The 18g hooks (pattern-required) are inert until fixtures/si/admission.json exists, as planned.

## Threat Flags

None.

## Self-Check: PASSED

Commits db4efcb, 9a6879f, bc68a38 are ancestors of HEAD; fixtures/si-stages.txt and the receipts build-phase18/18-04-post-*.json exist.
