---
phase: 14-guest-time-address-windows-and-polled-vi-timing
plan: "06"
subsystem: documentation-and-phase-close
tags: [public-docs, stale-prose, lessons, validation-signoff, phase-close, baseline-comparison, benchmark-caveat]

requires:
  - phase: 14-guest-time-address-windows-and-polled-vi-timing
    provides: "14-01..14-05: the homebrew-vi-1 profile, model clock, windows, VI beam, time_mmio_api (16 cases), tools/time_reference.py, the private seam, docs/homebrew-vi-profile.md, the enrolled gate and the pre-phase baseline in build-phase14-baseline/"
provides:
  - docs/homebrew-profile.md, docs/qualification.md and README.md state homebrew-vi-1, its non-claims and the unchanged capability values (7, 1543) with the new 7687
  - the stale Phase 13 time-base prose in tests/forms_api.c and tools/forms_reference.py corrected without moving a vector, tag or assertion (FORMS_REF_PASS vectors=224 tags=651)
  - the Phase 14 lessons section in .planning/LESSONS.md
  - 14-VALIDATION.md signed off from observed evidence (status validated, nyquist_compliant true, wave_0_complete true)
  - phase-close evidence - both canonical lanes green, normalized reports equal to the pre-phase baseline, two new exported symbols, frozen files untouched
affects: [15-vi-scanout]

# Actuals (#2632): chars/4 over the added lines of the plan's four commits (docs, README, comments, LESSONS, VALIDATION, benchmark addendum)
actuals:
  tokens: 7026
  tasks: 2
  commits: 4
plan_head_before: b81cfcf21676d62ff59e1df1cb56718671538e94
plan_head_after: 931f20b05893c5e6f6a46e694c31138da07037a8

tech-stack:
  added: []
  patterns:
    - "Digest-bound public documents are edited and committed before the single closing pair of canonical runs; the pure-Python reference checks and an exact diff-hunk range check (against BASE_REV, working tree) prove that comment-only edits moved no vector, tag or assertion"
    - "Phase-close comparison: the 14-01 normalization (drop timings, time_cases, time_reference, allocation_cases and the archive and header digests) with allocation_cases asserted at 8 and time_cases at 16, then the symbol delta and a diff plus porcelain check of the frozen set"

key-files:
  created: []
  modified:
    - README.md
    - docs/homebrew-profile.md
    - docs/qualification.md
    - docs/homebrew-vi-profile.md
    - tests/forms_api.c
    - tools/forms_reference.py
    - .planning/LESSONS.md
    - .planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-VALIDATION.md
    - .planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-BENCHMARK.md

key-decisions:
  - "The flat profile keeps its single cached window and its refusal of the time-base words; the public docs say the time-base words are refused on the synthetic and flat profiles and implemented only on homebrew-vi-1, the VI register map and polled timing exist for the new profile only, and scanout, frames, interrupts, SI, audio, GX and PAL stay absent"
  - "The three later benchmark runs at phase close are reported with the four recorded ones, including that the surface minimum exceeded its +15% tolerance in two of three runs; the verdict of 14-BENCHMARK.md is narrowed to runs 1 to 4 and an idle-host re-measure is left open for Phase 15"
  - "14-VALIDATION.md status is validated (as in Phase 13, and as the milestone audit reads it), not the plan's word complete"

patterns-established:
  - "State the benchmark verdict per run set: a verdict on the first runs is not repeated for later runs that read differently"

requirements-completed: [TIME-03, MMIO-01, MMIO-02]

coverage:
  - id: D1
    description: "docs/homebrew-profile.md, docs/qualification.md and README.md name homebrew-vi-1 and its capability value 7687 with 7 and 1543 unchanged; the time-base words are refused on the synthetic and flat profiles and implemented only on homebrew-vi-1; the flat profile still has no aliases; the VI register map and polled timing exist for the new profile only; ticks are model ticks never hardware cycles; scanout, frames, interrupts, SI, audio, GX and PAL remain absent; the stale both-profiles refusal sentence is gone"
    requirement: "TIME-03, MMIO-01, MMIO-02"
    verification:
      - kind: other
        ref: "Task 1 automated verify (check.docs(), homebrew-vi-1 in the three documents, time_mmio_api and 7687 in qualification, stale sentence absent, host-path and /tmp/ gates, README /tmp/ count 3): exit 0, run before and after the commit; check.docs_controls() = 10; both canonical lanes re-ran the documentation checks"
        status: pass
    human_judgment: true
    rationale: "The checks prove headings, required phrases and path hygiene only; whether each sentence is accurate against the code and the cited sources is a judgement for the phase review (the facts were re-read against docs/homebrew-vi-profile.md and the earlier summaries while writing)"
  - id: D2
    description: "The stale Phase 13 prose in tests/forms_api.c (header comment) and tools/forms_reference.py (docstring) now says the time-base words stay refused on the two older profiles and are implemented on homebrew-vi-1; no vector, tag or assertion changed"
    requirement: "MMIO-02"
    verification:
      - kind: other
        ref: "tools/forms_reference.py --check tests/forms_api.c = FORMS_REF_PASS vectors=224 tags=651; --self-test passes; tools/time_reference.py --check passes; git diff -U0 against BASE_REV: hunks -9,2 in tests/forms_api.c (limit old line 12) and -20 in tools/forms_reference.py (limit old line 24)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Phase close: both canonical lanes pass (normal 13.6 s wall, sanitizer 17.1 s wall, one run each, shared loaded host) with time_cases 16, allocation_cases 8, ten CTest tests and the time reference at 166 vectors, 258 tags, 4 self-test cases and 14 known answers; normalized reports equal the pre-phase baseline in both lanes; exported symbols are the 16 baseline plus gc_create_homebrew_ex and gc_read_guest_time; the admission-bound, frozen, consumer, CI and Phase 15 files equal BASE_REV in the working tree with an empty porcelain status"
    requirement: "TIME-03, MMIO-01, MMIO-02"
    verification:
      - kind: other
        ref: "python3 tools/check.py --build-dir build and --build-dir build-sanitizers --sanitizers: exit 0, status passed; the plan's exact normalized-comparison command against build-phase14-baseline with allocation_cases 8: exit 0; symbol diff and frozen-file command: exit 0 (18 symbols); copies are check-report-14-06.json and check-report-sanitizers-14-06.json"
        status: pass
    human_judgment: false
  - id: D4
    description: "LESSONS.md carries the Phase 14 section (sanitizer lists, ALLOCATION_REQUIRED and the admission window, the 20,594 off-by-one, the word-load sample, the wrapper seam and mutation findings, the benchmark verdict with its caveat, the shadowed time module, the CTest timeout, two dates, comment-only digest edits, bounded public statements) without a local path; 14-VALIDATION.md is signed off from observed evidence"
    requirement: "TIME-03"
    verification:
      - kind: other
        ref: "Task 2 third automated verify (section heading, sanitizer, ALLOCATION_REQUIRED, 20,594, no host path or /tmp/, nyquist_compliant true, wave_0_complete true): exit 0"
        status: pass
    human_judgment: true
    rationale: "Whether the sign-off boxes and the benchmark caveat are acceptable is a judgement for the phase verifier; the evidence they cite was observed in this plan or recorded by 14-01..14-05"

duration: 7min
completed: 2026-11-24
status: complete
---

# Phase 14 Plan 06: Existing docs, stale prose, lessons and phase close Summary

**The three older public documents and two stale comments now describe homebrew-vi-1 exactly (time-base words refused on the synthetic and flat profiles and implemented only there, capability 7687 beside the unchanged 7 and 1543, model ticks never hardware cycles, scanout, frames, interrupts, SI, audio, GX and PAL still absent) with 224 vectors and 651 tags untouched, and Phase 14 closes with both canonical lanes green, normalized reports equal to the pre-phase baseline, exactly two new exported symbols, a Phase 14 lessons section and a signed-off validation file; a benchmark re-measure at close shows the surface minimum above its tolerance in two of three runs on a loaded host, reported rather than waved away.**

## Performance

- **Duration:** 7 min (start 2026-11-25T04:19Z, last task committed about 04:25Z, UTC)
- **Tasks:** 2 (one tracer, one auto)
- **Commits:** 4 (Task 1, a benchmark-honesty documentation commit, the LESSONS commit, the validation sign-off)
- **Files:** 9 modified, none created (plus this SUMMARY)

## Accomplishments

- **Public documents (Task 1, tracer):** `docs/homebrew-profile.md` keeps the flat profile's single cached window and adds one pointer to the separate profile (aliases, hardware window, model clock, polled VI, capability 7687, flat 1543 and synthetic 7 unchanged); the time-base paragraph now says the four words and the producer's spelling are refused on the synthetic and flat profiles (pinned by `forms_time_base_refused`) and implemented only on `homebrew-vi-1`, and keeps the Phase 13 success-criterion-4 exception as history; "VI and GX prerequisites" says a VI register map and polled timing exist for `homebrew-vi-1` only while scanout, frames, interrupt delivery and GX remain absent. `docs/qualification.md` updates the measured-forms row, adds an evidence-inventory row for guest time, windows and polled VI (`time_mmio_api` sixteen cases in both lanes and the package proof, the `tools/time_reference.py` stage, the wrong-result control, the four new allocation cases, 7687 beside 7 and 1543), a scope sentence, the local-cost statement, the limits sentence and "VI/GX prerequisites". `README.md` "Evidence limits" names the third profile, its model clock, aliases and polled registers, and keeps "no scanout, frames, interrupt delivery, SI, audio, GX or PAL" explicit. No new `/tmp/` path: README still has its three install-prefix examples.
- **Stale prose (Task 1):** the header comment of `tests/forms_api.c` and the docstring of `tools/forms_reference.py` say the time-base words stay refused on the two older profiles and are implemented on `homebrew-vi-1`. Nothing else moved: `FORMS_REF_PASS vectors=224 tags=651`, hunks `-9,2` and `-20` against BASE_REV.
- **Tracer gate (Task 1):** in auto mode both `<verify>` commands were re-run on the committed state and passed; logged `Tracer verified end-to-end - expanding`.
- **Phase close (Task 2):** the LESSONS section was committed first, then both canonical lanes ran once after every digest-bound document edit was committed. Normal lane: status passed, 13.6 s wall, ten CTest tests (6.2 s). Sanitizer lane: status passed, 17.1 s wall. Both report `time_cases` 16, `allocation_cases` 8 and the time reference at 166 vectors, 258 tags, 4 self-test cases and 14 known answers.
- **Comparison:** the plan's exact normalized-comparison command (baseline reports against both fresh reports, `allocation_cases` 8) exits 0; `nm` shows 18 exported symbols, the 16 baseline ones plus `gc_create_homebrew_ex` and `gc_read_guest_time`, none named `gc_test_`; `git diff --quiet` against BASE_REV and an empty `git status --porcelain` hold for `tools/build_surface.py`, `tools/build_compiled.py`, `tools/build_dol.py`, `tools/probe_vi.py`, `tools/bench.py`, `tools/bench_advance.c`, `consumer`, `.github/workflows/check.yml` and `docs/libfuturo-fit.md`. `tools/check.py` was not edited, so no re-admission was needed (the 14-05 refresh stands).
- **Benchmark re-measure (not in the plan):** three more `tools/bench.py --rev <pre-phase commit> --tree . --rounds 5` runs at phase close: `store_loop` minimum 1.008, 0.987, 1.016; `surface` minimum 1.090, 1.200, 1.195; medians 1.069 to 1.095 and 1.214 to 1.226. See deviations.
- **Validation sign-off (Task 2):** `14-VALIDATION.md` has all 17 task rows green, the six Wave 0 boxes and the six sign-off boxes checked, `nyquist_compliant: true`, `wave_0_complete: true`, status `validated`, an evidence section separating what this plan re-observed from what earlier summaries recorded, and the benchmark caveat.

## Task Commits

1. **Task 1: Existing docs and stale prose updated through the docs and reference checks (tracer)** - `daca34f` (docs)
2. **Task 2a: Benchmark runs recorded beside the earlier four** - `de23d28` (docs; see deviations)
3. **Task 2b: Phase 14 lessons** - `2a98047` (docs)
4. **Task 2c: Validation sign-off after both lanes** - `931f20b` (docs)

**Plan metadata:** committed with this SUMMARY and the state update (docs commits).

## Files Created/Modified

- `README.md`, `docs/homebrew-profile.md`, `docs/qualification.md` - the profile statements and limits
- `docs/homebrew-vi-profile.md` - one table row (the local-benchmark row) now carries the later runs and the caveat
- `tests/forms_api.c`, `tools/forms_reference.py` - comment and docstring only
- `.planning/LESSONS.md` - the Phase 14 section
- `.planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-VALIDATION.md` - sign-off and evidence
- `.planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-BENCHMARK.md` - addendum with runs 5 to 7

## Decisions Made

See `key-decisions`. Judgement calls left to execution: the wording of the profile statements, the extra scope and limits sentences in `docs/qualification.md`, naming 7687 in all three older documents (the plan's truth list asks for it although its verify command checks only qualification), and the benchmark reporting.

## Deviations from Plan

**1. [Rule 2 - honest claims] Benchmark runs and addendum outside the plan's file list.** The task instruction asked that the benchmark caveat be recorded honestly in the lessons and validation record. The figures that instruction quoted (surface minimum 1.01 to 1.25, `store_loop` 1.015 to 1.10) are not reproduced by any invocation kept in `build-phase14-baseline/` (the eight kept A/B-style files give `store_loop` 0.941 to 1.112 and `surface` 0.865 to 1.143). I therefore ran three more invocations at phase close, kept their JSON, and report what they read. They show the `surface` minimum above its +15% tolerance in two of three runs (1.200, 1.195), which the earlier "within tolerance in all four runs" verdict did not cover. I added a dated addendum to `14-BENCHMARK.md` that narrows that verdict to runs 1 to 4, and updated the local-cost sentence in `docs/qualification.md` and the benchmark row of `docs/homebrew-vi-profile.md` (both digest-bound; the lanes ran after). The benchmark is non-gating, the `store_loop` reopen condition (+20%) was never near, and an idle-host re-measurement is left open for Phase 15. Commit `de23d28`.

**2. [Plan wording] `14-VALIDATION.md` status is `validated`, not `complete`.** The plan says status `complete`; Phase 13 used `validated`, `LESSONS.md` says Nyquist reports use `validated`, and the milestone audit reads `status: validated` with `nyquist_compliant: true` as compliant. The plan's verify command checks only `nyquist_compliant` and `wave_0_complete`.

**3. [Refinement] Some statements went beyond the plan's list.** The qualification "Scope and result" section got one sentence (native-only evidence for the third profile), the "Limits and next scope" paragraph replaced "GX/VI" with "GX, VI scanout or frames, interrupt delivery, PAL" and states that the polled register file and clock are project-defined, and the local-cost addition is several sentences, not one. The README, the profile document and qualification each name 7687, as the plan's truth list says.

**4. [Plan estimate] The plan expected two tasks of about 54,000 tokens; the measured actual is 7,026 tokens of added text (chars/4, same scale as the estimate).**

No Rule 1 or 3 fix was needed and no source file under `src/` or `include/` changed. **Total deviations:** 0 auto-fixed, 1 Rule 2 addition, 1 plan-wording difference, 1 refinement, 1 estimate note.

## Issues Encountered

- The shared host was loaded throughout (load average 12 to 14), which affects timings only; no result depends on it.
- The orchestrator's quoted benchmark ranges could not be matched to a file (see deviation 1); the observed values are the ones reported.

## Known Stubs

None. The edited files are documents, comments and planning records.

## Threat Flags

None. T-14-24: host-identifying path gates (`/Users/`, `/home/`, `/private/`, `/var/folders`) pass over the three edited public files, the profile document and `LESSONS.md`; `/tmp/` is absent from the two profile and qualification documents and README keeps exactly its three existing install-prefix examples. T-14-25: `check.docs()` still requires `never hardware cycles` and `model_version` in the public header and the profile document, and every new statement repeats the non-claims (model ticks, project-defined, hardware-unverified, 32-bit window atomicity not claimed as tested). T-14-26: exact `FORMS_REF_PASS vectors=224 tags=651`, hunks confined to comment lines, and the normalized receipts (including `forms_reference`) equal the baseline. T-14-SC-06: no package install.

## Requirements

TIME-03, MMIO-01 and MMIO-02 are the plan's closure set and are justified by evidence, not by the plan text alone. TIME-03: ticks are documented as model ticks that are never hardware cycles and carry `model_version` in the public header (14-01), the profile document (14-05) and the three older documents (this plan), and `check.docs()` requires both phrases in the header and the profile document. MMIO-01: the three windows, the faults and the unchanged flat profile are covered by `time_mmio_api` (`window_alias_matrix`, `window_fault_postconditions`, `mmio_width_matrix`, `flat_profile_unchanged`, `mmio_stream_fuzz`) in both lanes, with the mutants of 14-04. MMIO-02: capability values 7687 for the new profile and 7 and 1543 unchanged are pinned by `time_profile_caps` and stated in the three documents. VI-01 was already marked complete by an earlier plan; for the verifier, its second-source record has 29 two-source rows and 5 single-source rows (DI2 high and low, DI3 high and low, PICTURE_STRIDE), all eleven timing-critical rows being two-source, and the single-source rows are labeled in `docs/homebrew-vi-profile.md`.

## Next Phase Readiness

Phase 14 is ready for verification. Phase 15 (VI scanout) starts from: the beam and register file in `src/vi.h`, the frozen `tools/probe_vi.py` and `fixtures/vi-probe` (re-probe if the draft guest source changes; the total form bound had zero margin), the private seam, `docs/libfuturo-fit.md` (untouched, Phase 15 owns the boundary row), and the open items below. `build-phase14-baseline/` is kept (it now also holds `check-report-14-06.json`, `check-report-sanitizers-14-06.json` and the three phase-close benchmark files) until the orchestrator says otherwise. Open: an idle-host benchmark re-measurement with a longer `surface` window before scanout work lands in the same loop; the single-source register rows and every project-defined behavior stay hardware-unverified; hosted CI and other hosts remain unobserved.

## Self-Check: PASSED

- Modified files exist: `README.md`, `docs/homebrew-profile.md`, `docs/qualification.md`, `docs/homebrew-vi-profile.md`, `tests/forms_api.c`, `tools/forms_reference.py`, `.planning/LESSONS.md`, `14-VALIDATION.md`, `14-BENCHMARK.md`; local evidence exists: `check-report-14-06.json`, `check-report-sanitizers-14-06.json`, `bench-close.json`, `bench-close-2.json`, `bench-close-3.json`.
- Commits reachable from HEAD: `daca34f`, `de23d28`, `2a98047`, `931f20b`.
- Verification re-run and passing: the two Task 1 commands (before and after the commit), `check.docs()` and `check.docs_controls()` = 10, the Task 2 third command, both canonical lanes, the exact normalized comparison, the symbol delta and the frozen-file command; the working tree was clean after the lanes.
