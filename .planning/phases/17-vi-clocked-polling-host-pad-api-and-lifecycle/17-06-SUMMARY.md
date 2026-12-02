---
phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
plan: "06"
subsystem: si
tags: [docs, stage-landing, phase-close, validation, cost-record]

requires:
  - phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
    provides: poll schedule, public pad API, rumble output, the thirteen-case draft and the frozen model (17-01 to 17-05)
provides:
  - public description of poll schedule, host pad API and lifecycle, and rumble output (profile document, README, qualification, header)
  - stage 17 landed in one commit (marker, draft deletion, CTest registration, TIMEOUT 14)
  - Phase 17 close record (three rounds per lane plus serial), validation sign-off and lessons
affects: [18]

requirements-completed: [POLL-01, POLL-02, POLL-03, PAD-01, PAD-02, PAD-03]

landing_commit: aba152861bc3620e7b08c8edeb35a06cefc124f3

key-decisions:
  - "Public wording labels every project rule spec-derived, hardware-unverified and says green tests are rule-following, not hardware accuracy; no SI interrupt delivery and no libogc or retail compatibility claim"
  - "TIMEOUT 14 s = max(10, ceil(4 x 3.466 s)) from three sanitizer runs at host load about 13"
  - "The 17-05 scratch-copy poll mutant table is documented as non-canonical evidence outside ctest, not a substitute for stage 18m"

actuals:
  tokens: 40000
  tasks: 3
  commits: 3
plan_head_before: 9fb4e16b9e9ec24cc9ec4c2d703d7a5dc5a2a439
plan_head_after: c1704329b0b29dabaebd1353659d47ff3edc44d7

duration: 60min
completed: 2026-12-02
status: complete
---

# Phase 17 Plan 06: Docs, stage 17 landing and phase close Summary

**Stage 17 is enforced by both canonical lanes (si_stages_landed `["16a","16b","17"]`, pad_api 13 cases, both exit-42 controls, oracle check), documented in the profile document with the new enrolled headings, and Phase 17 is closed with three green rounds per lane plus a serial run each.**

## Tasks and commits

| Task | Commit | What |
|------|--------|------|
| 1 | 71fc774 | `## Poll schedule`, `## Host pad API and lifecycle`, `## Rumble output`, rewritten scope paragraph, verification inventory and the non-canonical poll mutant table; README, qualification and header paragraph name `gc_set_pad_port` and `gc_read_pad_output` |
| 2 | none | Readiness: both builds, 13 cases, both controls, oracle SI_REF_PASS, TIMEOUT measurement |
| 3 (landing) | aba1528 | `git mv tests/pad_api_draft.c tests/pad_api.c`, target pointed at it, `add_test(NAME pad_api COMMAND pad_api)`, TIMEOUT 14 (marker, deletion and registration in one commit; header and a stale draft comment of the file updated) |
| 3 (records) | c170432 | 17-VALIDATION.md signed off with `## Phase close`, LESSONS.md Phase 17 section |

Task 1 normal lane receipt (`17-06-t1-normal.json`): passed, stages `["16a","16b"]`, 19.6 s wall. Landing lanes: normal 22.3 s and sanitizer 15.6 s, both `["16a","16b","17"]`, inventories si_api 6, si_transfer_api 6, pad_api 13.

## TIMEOUT measurement

Sanitizer `pad_api` three runs 3.466, 3.249, 2.766 s at load about 13 (earlier 17-05 runs were about 2.0 s at load 8 to 11); timeout = max(10, ceil(4 x 3.466)) = 14, written in the CMake comment with the measurement.

## Close results (receipt minima truncated, never rounded up)

| Run | Lane | Jobs | total | native controls | package | Load before | Load after |
|-----|------|------|-------|-----------------|---------|-------------|------------|
| 1 | normal | 4 | 19.82 | 5.54 | 7.53 | 13.60 | 14.89 |
| 1 | sanitizer | 4 | 15.61 | 9.69 | 0.01 | 14.89 | 16.06 |
| 2 | normal | 4 | 13.87 | 3.94 | 5.94 | 16.06 | 18.30 |
| 2 | sanitizer | 4 | 14.76 | 10.72 | 0.01 | 18.30 | 19.22 |
| 3 | normal | 4 | 23.24 | 5.25 | 9.72 | 19.22 | 20.08 |
| 3 | sanitizer | 4 | 14.97 | 10.13 | 0.01 | 20.08 | 19.85 |
| serial | normal | 1 | 26.48 | 11.11 | 11.42 | 19.85 | 20.40 |
| serial | sanitizer | 1 | 44.17 | 38.19 | 0.01 | 20.40 | 23.82 |

All eight exited 0 with `status: passed`, correct `sanitizers` flag, `si_stages_landed` equal to the pin `["16a","16b","17"]`, inventories `{si_api 6, si_transfer_api 6, pad_api 13}`.

| Lane | Baseline min | Close min | Delta | Bound (baseline + 8 s, checked in Phase 18) |
|------|--------------|-----------|-------|------|
| normal | 18.48 | 13.87 | -4.61 | 26.48 |
| sanitizer | 21.70 | 14.76 | -6.94 | 29.70 |

Honest note: the serial runs, the fallback configuration, are above the baseline plus 8 s (normal 26.4865 s vs 26.48 s, sanitizer 44.18 s vs 29.70 s; the Phase 16 serial sanitizer run was 31.87 s) at host load 20 to 24 versus 12 to 13 then; about 3 s of the sanitizer gap is the new case, the rest is unattributed host load. Carried to the Phase 18 bound check. Hosted CI unavailable; -j bound measured locally only.

## Checks (bash, each with its negative control)

- Declared edits since base 1c42563 outside `.planning`: exactly CMakeLists.txt, README.md, docs/homebrew-si-profile.md, docs/qualification.md, include/gamecubicle/gamecubicle.h, src/machine.c, src/si.h, src/test_si.h, tests/pad_api.c, tools/si_reference.py. Control (src/si.h removed from the allowed set) fails as it must.
- Frozen files: tools/check.py, fixtures/original-sum.json and src/vi.h equal the base (exit 0). Control (adding tests/pad_api.c) differs as it must. A stray untracked test file made the porcelain count 1; removed.
- Symbols: normal archive defines the 20 pre-phase symbols plus exactly `gc_set_pad_port` and `gc_read_pad_output` (22); no private seam exported.
- Model-first order: model_commit 6b2574c is an ancestor of the first src commit 784ce70, not the reverse; no model amendment commit exists.
- Marker, draft deletion and `add_test` registration are the same commit; oracle check of tests/pad_api.c prints `SI_REF_PASS vectors=19 tags=407`.

## Deviations from Plan

None - plan executed as written. All three plan verify commands passed as written under bash; no defects. Minor note: the landing commit also edited two stale comments in the marker file's header (draft wording and the `--check ... --as` command line), comment-only. `.planning/state.json` was modified before this plan and is not part of any task commit. The Phase 17 poll mutant check of 17-05 is non-canonical evidence outside ctest (CONTEXT Amendment), not a substitute for the canonical SI campaign, stage 18m in Phase 18.

## Deferred (Phase 18 admission)

WR-02, IN-01, IN-02, the WR-01 remainder (see LESSONS), plus a new noted gap: stage 17 enrolls no private symbols for the pad_api seams.

## Known Stubs

None.

## Threat Flags

None. The only new public surface is the two functions added in 17-04; docs checks found no host path and the header names no private seam.

## Self-Check: PASSED

- tests/pad_api.c present, tests/pad_api_draft.c absent; commits 71fc774, aba1528, c170432 are ancestors of HEAD; 17-VALIDATION.md has `status: validated`.
