---
phase: 16-probe-device-seam-and-si-register-file
plan: "03"
subsystem: verification-cost
tags: [baseline, cost, ctest, flake-probe, measurement]

requires:
  - phase: 16-probe-device-seam-and-si-register-file
    provides: plans 16-01 and 16-02 (tools and docs only, no gate edit), so HEAD at task start is a valid pre-change base
provides:
  - 16-BASELINE.md with per-lane minima over five interleaved rounds, load per run, milestone bound and local-only note
  - ctest -j4 flake probe (three runs per lane) and -j1 control with per-test runtimes
affects: [16-04, 18]

actuals:
  tokens: 9000
  tasks: 2
  commits: 2
plan_head_before: 93d66733e9520b3aeb6e8fad58f71cf84a58ab94
plan_head_after: 3c36cd7853b0e2694aa4d5429a1c3cebcdc49bae

tech-stack:
  added: []
  patterns:
    - "Interleaved base-export and working-tree runs with load before and after each run; minima over rounds"

key-files:
  created:
    - .planning/phases/16-probe-device-seam-and-si-register-file/16-BASELINE.md
  modified: []

key-decisions:
  - "Baseline minima (work tree, five rounds): normal 18.48 s total / 9.01 s native controls, sanitizer 21.70 s total / 19.03 s native controls; milestone bound baseline plus 8 s is 26.48 s and 29.70 s"
  - "ctest -j4 is stable on this host (six parallel and two serial runs, zero failures, zero timeouts); no TIMEOUT widened because none fired"
  - "Sanitizer video_api and time_mmio_api keep only 2.9 times timeout headroom under -j4 (9.03 s and 8.38 s against 26 s and 24 s); recorded as an observation for 16-04, not changed"

requirements-completed: [SEAM-04]

coverage:
  - id: D1
    description: "Fresh pre-change per-lane minima from five interleaved rounds of an exported tree and the working tree, load recorded per run, milestone bound and hosted-CI note"
    requirement: SEAM-04
    verification:
      - kind: unit
        ref: "plan Task 1 automated verify (exit 0) plus git diff 3795f13 on check.py and original-sum.json clean"
        status: pass
    human_judgment: false
  - id: D2
    description: "ctest -j4 flake probe three times per lane plus -j1 per lane with per-test durations and TIMEOUT headroom analysis"
    requirement: SEAM-04
    verification:
      - kind: unit
        ref: "plan Task 2 automated verify (exit 0), CMakeLists.txt unmodified"
        status: pass
    human_judgment: false

duration: "about 40 min wall clock (start time not captured; estimate), mostly background runs"
completed: 2026-12-01
status: complete
---

# Phase 16 Plan 03: Baseline cost and ctest flake probe Summary

**Pre-change cost minima measured on this host (normal 18.48 s, sanitizer 21.70 s canonical gate) and `ctest -j4` shown stable in both lanes, with no gate file or CMake edit.**

## Performance

- **Tasks:** 2 of 2 (measurement only)
- **Files created:** 1 committed (`16-BASELINE.md`); gitignored receipts and logs in `build-phase16-baseline/`
- **Gate files:** `tools/check.py` and `fixtures/original-sum.json` still equal `3795f13`; `CMakeLists.txt` unchanged

## Baseline minima per lane (work tree, five interleaved rounds)

| Lane | min total_seconds | min native_controls_seconds | base-export min total (control) | bound (min + 8 s) |
|------|-------------------|-----------------------------|---------------------------------|-------------------|
| normal | 18.48 | 9.01 | 20.76 | 26.48 |
| sanitizer | 21.70 | 19.03 | 22.13 | 29.70 |

One-minute load across the five rounds read 10.58 to 31.22 (18-CPU host, Apple M5 Pro). Both minima fell in round 5, the quietest. Loaded
rounds ran 22 percent (normal median) and 41 percent (sanitizer median) above the minima, so later plans must compare minima of at least
five interleaved runs, never single runs. Base and work minima agree within 2.3 s (normal) and 0.5 s (sanitizer), the noise floor here.

## Flake probe

| Lane | -j4 wall (3 runs) | -j1 wall | Failures | Largest per-test under -j4 |
|------|-------------------|----------|----------|----------------------------|
| normal | 4.63, 4.17, 4.59 s | 12.06 s | 0 | `compiled_controls` 4.58 s |
| sanitizer | 8.49, 9.07, 8.71 s | 26.17 s | 0 | `video_api` 9.03 s (`time_mmio_api` 8.38 s) |

Overall largest per-test runtime under `-j4`: 9.03 s. Sanitizer tests slow 18 to 44 percent under `-j4` against `-j1`; normal-lane tests by less
than 0.4 s. Timeout headroom is smallest for the sanitizer `video_api` (26 s, 2.9 times) and `time_mmio_api` (24 s, 2.9 times), below the
four-times rule quoted in the existing CMake comments; no TIMEOUT fired, so per Decision 3 nothing was widened. If a later `-j4` run times out,
the recorded rule (four times the largest parallel runtime, about 36 s for `video_api`) applies with that measurement cited.

## Task Commits

1. **Task 1: interleaved baseline, five rounds per lane** - `55444b8` (docs)
2. **Task 2: ctest -j4 flake probe and -j1 control** - `3c36cd7` (docs)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Rounded frontmatter minimum exceeded the copied receipt**
- **Found during:** Task 1 verify
- **Issue:** the first draft wrote `sanitizer_min_total_seconds: 21.70`, but the receipt holds 21.6955; the plan verify (recorded minimum must not exceed the copied receipt total) exited 1.
- **Fix:** frontmatter minima are truncated to four decimals (18.4832, 21.6954, 9.0087, 19.0260); tables keep two-decimal rounded values and the record says so.
- **Files modified:** `16-BASELINE.md`; fixed before the Task 1 commit.

**2. [Process] Plan verify commands**
- Both `<automated>` blocks ran as written under bash after the truncation fix. Plan-text observation: Task 1 verify requires the minimum to be taken over a run no later than the copied receipt, which holds only because the minimum happened to fall in the last round (round 5). I copied the round-5 receipts; had the minimum fallen earlier, the plan's "last working-tree receipt" wording would have conflicted with the minimum rule. Later plans reusing this check should copy the minimum-run receipt instead.
- Warm-up: the plan did not mention one; I added an untimed cold-build run of each base lane before round 1 so all five rounds compare warm trees.

**Total deviations:** 1 auto-fixed (bug, recording precision), 2 process notes. **Impact:** none on scope.

## Known Stubs

None.

## Threat Flags

None. No new network, auth, file-access or schema surface; stdlib Python, ctest and the project's own check only.

## Self-Check: PASSED

`16-BASELINE.md` exists; commits `55444b8` and `3c36cd7` are ancestors of HEAD; `build-phase16-baseline/check-report.json` and `check-report-sanitizers.json` exist (status passed, sanitizers false/true); both plan verify commands exit 0; `git diff 3795f13 -- tools/check.py fixtures/original-sum.json` is empty; `git status -- CMakeLists.txt` is empty.
