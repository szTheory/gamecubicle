---
phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
plan: "06"
subsystem: documentation-and-phase-close
tags: [public-docs, libfuturo-refresh, capability-7719, cost-minima, phase-close, lessons, validation-signoff]

requires:
  - phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
    provides: "Plans 15-01 to 15-05: the field-end latch and frame API, the independent reference, the admitted VI guest, the write-stream fuzz, the installed --vi route, the batched enrollment and its single admission, the profile and qualification sections"
provides:
  - "docs/libfuturo-fit.md: the Raw video row (field-granular raw YUYV copy-out on homebrew-vi-1 only, with the format gap) and a refresh note dated 2026-11-25 stating the observed LibFuturo input, video, audio and sampling facts, the missing analog, four-port, disconnect and rumble contract, and that adoption stays unqualified; the six frame-API limits on one line each"
  - "README.md, docs/homebrew-profile.md and docs/qualification.md brought to capability 7719, the field-end snapshot and raw frame API with its limits, the admitted guest's probed forms and counts, the --vi install example and the exact 2128-byte VI reader cap, and the Phase 15 lane-cost paragraph"
  - "Phase close: both canonical lanes ran six times each (all green), the final normalized comparison equals the pre-phase baseline apart from the declared video fields, exported symbols are the baseline plus gc_query_video and gc_read_video, cost minima recorded with host load, a Phase 15 section in LESSONS.md and a signed 15-VALIDATION.md"
affects: []

# Actuals (#2632): chars/4 over the added and removed lines of the two production commits (text files only)
actuals:
  tokens: 6470
  tasks: 2
  commits: 2
plan_head_before: 5cf774f40804457f09e18ee12fe5d8795af8a9f0
plan_head_after: 9e0d30b764e85fb32447304d009007d4d9a7e94a

tech-stack:
  added: []
  patterns:
    - "Cost bound on minima of repeated runs with the load average recorded before every run, one bounded repeat set, and the first set's result kept in the record"
    - "Doc edits land and commit before the closing canonical runs, so the producer-evidence digests of README.md and the documents are the ones the runs recorded; measured numbers that exist only after the runs go to the planning records, not to digest-bound prose"
    - "Frozen-file gate run under the shell it was written for, with the one file that differs isolated and explained"

key-files:
  created: []
  modified:
    - README.md
    - docs/libfuturo-fit.md
    - docs/qualification.md
    - docs/homebrew-profile.md
    - .planning/LESSONS.md
    - .planning/phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-VALIDATION.md

key-decisions:
  - "The LibFuturo note carries facts and the date 2026-11-25 only: no sibling path, commit or checkout state appears in docs, include or README (negated grep over all three passes); it records that a GameCube route needs a contract extension under separate authority and that adoption stays unqualified"
  - "The qualification cost paragraph states the 15-05 paired measurements and says the phase-close minima live in the execution record: close-run numbers cannot be put into digest-bound prose after the closing runs without invalidating them"
  - "tools/check.py was not edited and nothing was admitted: every edit of this plan is in files whose digests are recomputed on each canonical run, plus planning records"
  - "The fuzz-size levers (48 to 36 programs, 8 to 4 shadowed) stayed unapplied: the minimum over six sanitizer runs is inside the bound, and applying a lever would change tagged counters, documents and the mutant batch for no measured need"

patterns-established:
  - "Run plan verification commands in the shell they were written for: an unquoted variable expanded into a pathspec list is one word under zsh and the quiet diff then passes vacuously"

requirements-completed: [PKG-03, FRAME-02, PKG-02]

coverage:
  - id: D1
    description: "PKG-03: docs/libfuturo-fit.md fills the Raw video row (gc_query_video, gc_read_video, gc_video_info, homebrew-vi-1 only, required-size refusal, no color conversion) and the observed format gap, and adds a refresh note dated 2026-11-25 with the input record, at most two ports, GRAY8, RGB24 and INDEX8 with no YUYV, S16 audio, sampling at advance start and the absent analog axes and triggers, four-port identity, disconnect state and rumble; adoption stays unqualified; no sibling commit, path or checkout state in any public file"
    requirement: "PKG-03"
    verification:
      - kind: unit
        ref: "task 1 verify (check.docs(), check.docs_controls() == 14, dated and format greps, negated sibling-locator grep over docs, include and README.md, Raw video row greps, six phrases in the header and three documents)"
        status: pass
    human_judgment: true
    rationale: "The greps prove the facts and phrases are present and no locator leaked, not that the prose is complete or that the facts still hold for later LibFuturo versions; the note is dated for that reason and the accuracy review belongs to the phase review"
  - id: D2
    description: "FRAME-02: README, the flat profile document and the qualification document state capability 7719 for homebrew-vi-1 (7 and 1543 unchanged), the field-end XFB snapshot and raw frame API on that profile only, the admitted guest's probed forms and counts, the --vi install example and every remaining non-claim (interrupts, SI, audio, GX/EFB, PAL, color conversion or calibration, hardware timing, tear accuracy); the old value 7687 is gone from all four documents; no host path"
    requirement: "FRAME-02"
    verification:
      - kind: unit
        ref: "task 1 verify (7719 greps, 7687 negated grep, the exact --vi example line, three generic install-prefix examples in README, host-path and temporary-path greps) and the docs() checks inside both canonical lanes"
        status: pass
    human_judgment: true
    rationale: "Phrase and value checks do not establish that every sentence matches the evidence; the probed-form counts were copied from the admission record and the cost numbers from the 15-05 record, and a reader should confirm them"
  - id: D3
    description: "PKG-02: per lane the minimum total_seconds of repeated phase-close runs is under 60 s and at most 8 s above the minimum of the three 15-01 baseline runs: normal 16.17 s against 11.38 s (+4.79 s), sanitizers 20.65 s against 13.50 s (+7.14 s) over six runs each; the first set of three sanitizer runs read +8.31 s (above the bound) and only the plan's one repeat set brought the minimum inside it; host load was recorded before every run"
    requirement: "PKG-02"
    verification:
      - kind: other
        ref: "the plan's cost-minima script over build-phase15-baseline/close-run1..6.json, close-sanitizers-run1..6.json and load-close.txt (12 lines): prints min normal 11.4->16.2 sanitizer 13.5->20.6, exit 0"
        status: pass
    human_judgment: true
    rationale: "The close runs saw a lighter load (one-minute 4.7 to 8.7) than the baseline runs (10.3 to 13.4), and the 15-05 paired series put the sanitizer delta at +5.0 to +12.0 s with a median of +7.1 s, so the lane sits at the boundary; the minima rule is the plan's, not a load-independent bound"
  - id: D4
    description: "Phase close: both lanes passed in 12 of 12 runs with video_cases 12; the plan's normalized comparison prints True for run 3 and for the last run; the exported symbols are the baseline 18 plus gc_query_video and gc_read_video; every frozen tool, legacy test, legacy fixture, the CI workflow and the consumer and package templates equal the base revision except one added line in tests/surface_controls.py (plan 15-05 deviation 1)"
    requirement: "PKG-02"
    verification:
      - kind: integration
        ref: "python3 tools/check.py --build-dir build and python3 tools/check.py --build-dir build-sanitizers --sanitizers (six runs each); the plan's normalized-report script; the symbol diff; the frozen-file command under bash (exit 1 for the one documented line, exit 0 with that file removed from the list)"
        status: pass
    human_judgment: true
    rationale: "The frozen-file command exits 1 as written because of the single documented line; the exception is recorded in the validation record and the lessons and needs a reviewer to accept it, so the gate is not reported green"

# Metrics
duration: 13min
completed: 2026-11-25
status: complete
---

# Phase 15 Plan 06: Public documents, LibFuturo refresh and phase close Summary

**The remaining public documents now state capability 7719, the field-end XFB snapshot and raw frame API and every remaining limit; docs/libfuturo-fit.md records a dated 2026-11-25 refresh (LibFuturo has no YUYV, analog, four-port or rumble contract, adoption unqualified); both canonical lanes ran six times each green with the final baseline comparison clean, two new symbols, and cost minima of +4.79 s (normal) and +7.14 s (sanitizers, after one repeat set), with lessons and a signed validation record.**

## Performance

- **Duration:** about 13 min (an estimate from commit and run timestamps; the start was not recorded at the first tool call)
- **Tasks:** 2 of 2 (Task 1 is a tracer)
- **Files:** 6 modified (README.md, docs/libfuturo-fit.md, docs/qualification.md, docs/homebrew-profile.md, .planning/LESSONS.md, 15-VALIDATION.md); no code, no test, no tool and no fixture changed, `tools/check.py` untouched, no admission

## Accomplishments

- **Documents (Task 1, a tracer):** the Raw video row of the boundary matrix names `gc_query_video`, `gc_read_video` and `gc_video_info`, the profile restriction, caller-owned buffers with a required-size refusal and the YUYV format gap. A refresh note dated 2026-11-25 lists the observed facts (input record `{size_t struct_size; uint32_t buttons}` with per-profile button bits and at most two ports; GRAY8, RGB24 and INDEX8 with no YUYV or YCbCr 4:2:2; S16 native interleaved audio; input sampled at the start of an advance call; no analog axes or triggers, no four-port identity, no disconnect state, no rumble output) and concludes that a GameCube route would need a LibFuturo contract extension under separate authority and that adoption stays unqualified. The six frame-API limits stand on one line each. README gained the capability 7719 statement, the snapshot and raw frame API with its limits, the intro sentence, the surface-and-VI routes in the build description, the `--vi` example after the surface line and the 2128-byte reader cap. The flat profile document points to 7719, adds a paragraph with the admitted guest's probe record (237 text words; seven new forms, four semantic and three no-op class, against bounds of ten and twelve; the already implemented forms with counts; no time-base word) and updates its scanout prerequisites. The qualification document gained the Phase 15 cost paragraph and the self-test and installed route in the video evidence row; its capability value, inventory rows, limits and prerequisites were already current from 15-05.
- **Phase close (Task 2):** six runs per lane, all passing. Final normalized comparison: True against the pre-phase baseline for run 3 (the plan's reference) and for run 6 (the last run). Symbols: the baseline's 18 plus exactly `gc_query_video` and `gc_read_video` (20). LESSONS.md has the Phase 15 section; 15-VALIDATION.md has every row mapped to plan and task ids and marked green from observed evidence, the phase-close gate table and the sign-off.

## Task Commits

1. **Task 1: Remaining public documents (tracer)** - `e02b8c8` (docs)
2. **Task 2: Lessons and the signed validation record** - `9e0d30b` (docs); the six canonical runs, the comparisons and the cost check produce local evidence only (gitignored baseline directory)

**Plan metadata:** recorded in the docs commits that follow this file (SUMMARY, then STATE, ROADMAP and REQUIREMENTS).

## Cost against the budget (PKG-02), repeated runs with host load recorded

Baseline (plan 15-01, one-minute load 10.3 to 13.4): normal 11.96, 11.61, 11.38 s; sanitizers 14.96, 13.50, 18.47 s. Baseline minima: 11.38 s and 13.50 s.

| Lane | First set of three (s) | Repeat set of three (s) | Minimum over six | Delta over baseline minimum | Bound (+8 s, under 60 s) |
|------|------------------------|--------------------------|-----------------:|----------------------------:|--------------------------|
| normal | 17.42, 17.57, 17.36 | 16.19, 16.17, 18.39 | 16.17 s | +4.79 s | inside |
| sanitizers | 22.92, 21.81, 22.90 | 20.65, 21.96, 22.71 | 20.65 s | +7.14 s | the first set alone read +8.31 s (above); inside after the one repeat set |

Close-run load (uptime before every run, 12 lines in the load record): one-minute 4.7 to 8.7, five-minute 7.6 to 8.1. Caveats stated in 15-VALIDATION.md: the close runs were at a lighter load than the baseline runs, both are loaded-host figures, the 15-05 paired series read +5.0 to +12.0 s (median +7.1 s) in the sanitizer lane, and the minima rule is the plan's, not a load-independent bound. The fuzz-size levers were not applied. The cost paragraph of docs/qualification.md states only what was measured before the closing runs (the 15-05 pairs); the minima above are in this record and in 15-VALIDATION.md.

## LibFuturo facts carried into the note (OQ-2)

From the fresh read-only read of 2026-11-25 recorded in 15-RESEARCH.md: input record `{size_t struct_size; uint32_t buttons}`, button bits per profile, at most two ports; video GRAY8, RGB24, INDEX8 (no YUYV, no YCbCr 4:2:2); audio S16 native interleaved; input sampled at advance start; no analog axes or triggers, no four-port identity, no disconnect state, no rumble output. The public text carries the facts and the date only. No sibling project was read during this plan.

## Decisions Made

See `key-decisions` above.

## Deviations from Plan

**1. [Rule 1 - Verification fault] The frozen-file gate fails on one documented line, and its quiet diff passed vacuously under zsh**
- **Found during:** Task 2, the symbol and frozen-file command
- **Issue:** the plan's command splits an unquoted `$F` into a pathspec list. Under the tool shell (zsh) the list stayed one word, git warned that it could not open a directory with that name and the quiet diff exited 0 without checking anything. Run under bash it exits 1: `tests/surface_controls.py` differs from the base revision by one added line, the `vi_output` key of its hand-built package receipt, committed in plan 15-05 (`ede3600`, deviation 1). The plan lists that file as frozen, but the receipt key set changed in 15-05 and the case fails without the line; making the key optional would need an edit of the admitted `tools/check.py`, which this plan may not admit again
- **Fix:** none to the code. The check was re-run under bash; with that one file removed from the list it exits 0 and the status is clean (no untracked file). The exception is stated in 15-VALIDATION.md and in LESSONS.md, and the gate is reported as passing with one documented exception, not as green
- **Files modified:** none (records only)
- **Verification:** `git diff <base> -- tests/surface_controls.py` shows exactly one added line

**2. [Interpretation, not a deviation] The first sanitizer set exceeded the bound and the plan's one repeat set was used**
- The first three close runs read a sanitizer minimum 8.31 s above the baseline minimum. The plan's rule allows one bounded set of three more runs and takes minima over all of them; the repeat set read 20.65 s (+7.14 s). Both sets are in the record above, and the load caveat is stated.

**Total deviations:** 1 (a verification fault found, carried exception documented), plus one stated interpretation. **Impact:** no evidence changed; the only open item is a reviewer's acceptance of the one-line frozen-file difference.

## Issues Encountered

- The sanitizer-lane cost passes the plan's minima rule only after the repeat set and sits at the +8 s boundary under comparable load; the host was shared throughout.
- The qualification cost paragraph could not carry the close-run numbers (they exist only after the digest-bound documents are final); it states the pre-close measurements and defers the minima to the planning records.

## Known Stubs

None. No hardcoded empty values, placeholder text or unwired data in the files changed by this plan. No entry was added to `.planning/WINDOWS.md`.

## Threat Flags

None beyond the plan's register. T-15-25 (public docs): host-path, temporary-path and sibling-locator greps pass on every edited public file and on LESSONS.md, and README keeps exactly its three generic install-prefix examples. T-15-26 (over-claiming): the six frame-API phrases are enforced in the header and the profile and qualification documents by `docs()` (with removal controls) and are also present, one per line, in the LibFuturo note; the note is dated, records facts only and keeps adoption unqualified. T-15-27 (silent change to frozen evidence): normalized reports equal the baseline apart from the declared video fields, the symbol diff is exactly two functions, and the frozen-file comparison found one documented line.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 15 plans are complete; the phase review and verification (`/gsd-verify-work`) can run. Open items for a reviewer: the one-line `tests/surface_controls.py` difference from the base revision, the sanitizer-lane cost at the boundary under comparable load (levers 48 to 36 fuzz programs and 8 to 4 shadowed programs remain available and would need the mutant batch re-run and the tagged counters, documents and reference updated), and a read of the new prose for accuracy.
- The latch, register rules, API and installed route remain project-defined and hardware-unverified; GX/EFB, interrupts, SI, audio, calibrated color, PAL, hardware timing, hosted CI and LibFuturo adoption remain unqualified. No blockers.

## Self-Check: PASSED

`README.md`, `docs/libfuturo-fit.md`, `docs/qualification.md`, `docs/homebrew-profile.md`, `.planning/LESSONS.md` and `15-VALIDATION.md` exist; commits `e02b8c8` and `9e0d30b` are ancestors of HEAD; `git rev-list --count` from the plan base gives 2; the task 1 verify command passes; the normalized comparison prints True for runs 3 and 6; the cost-minima script exits 0 (min normal 11.4 to 16.2, sanitizer 13.5 to 20.6) with 12 load lines; the symbol diff is empty against the baseline plus two functions; the LESSONS and validation checks pass. The frozen-file command exits 1 as written for the one documented line (deviation 1) and is not counted as a pass.

---
*Phase: 15-xfb-scanout-frame-api-and-installed-vi-proof*
*Completed: 2026-11-25*
