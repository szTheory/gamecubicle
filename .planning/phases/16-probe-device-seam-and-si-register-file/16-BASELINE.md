---
base_rev: 93d66733e9520b3aeb6e8fad58f71cf84a58ab94
cpu_count: 18
runs_per_lane: 5
normal_min_total_seconds: 18.4832
sanitizer_min_total_seconds: 21.6954
normal_min_native_controls_seconds: 9.0087
sanitizer_min_native_controls_seconds: 19.0260
load_min: 10.58
load_max: 31.22
hosted_ci: unavailable
jobs: 4
flake_parallel_runs: 6
flake_unresolved_failures: 0
serial_runs: 2
max_parallel_test_seconds: 9.03
---

# Phase 16 baseline and cost record

**Measured:** 2026-12-01 (local)
**Requirement:** SEAM-04 (measurement half)
**Status:** local and non-gating. Nothing here is a hardware speed or emulator performance claim. No gate file was edited
(`tools/check.py` and `fixtures/original-sum.json` still equal `3795f13`).

## What was compared

| Label | Tree | Meaning |
|-------|------|---------|
| base | `git archive` export of `93d6673` (BASE_REV) in a scratch directory, its own `build` and `build-sanitizers` | the tree before any Phase 16 gate edit or enrolled SI test; plans 16-01 and 16-02 added tools and docs only |
| work | this working tree at the same commit, its existing `build` and `build-sanitizers` | the interleaved control partner; both trees are identical in tracked content |

Because base and work hold the same content, a base/work difference is noise, not a finding. The minima below are taken
over the **work** runs (Decision 1); the base runs show the host spread.

## Method

- Command per run: `python3 <tree>/tools/check.py --build-dir <tree>/build` (normal) and
  `python3 <tree>/tools/check.py --build-dir <tree>/build-sanitizers --sanitizers` (sanitizer lane).
- Order: one untimed warm-up of each base lane (cold build of the export; shown as `warm`), then five rounds of
  base normal, work normal, base sanitizer, work sanitizer. Driver ran headless in the background; no other job of mine
  ran at the same time.
- Host: Apple M5 Pro, arm64, 18 logical CPUs, Apple clang 21.0.0, CMake 4.4.3. Shared development computer.
- Load: `uptime` one, five and fifteen minute averages read immediately before and after each run, listed per run.
  `load_min` and `load_max` in the frontmatter are the lowest and highest one-minute readings over the five rounds
  (the warm-up is excluded). The host stayed above its 18 CPUs for most of the series: one-minute load fell from about
  30 to about 11 across the series, so late rounds are the quietest and carry the minima.
- `native_controls_seconds` and `total_seconds` are the `timings` fields of the receipt each run wrote. The frontmatter minima are truncated (not rounded) to four decimals so that no recorded minimum exceeds the copied receipt; the tables round to two decimals.

## Every run

Seconds are the receipt values. Load columns are one, five and fifteen minute averages before and after the run.

| Round | Tree | Lane | total_seconds | native_controls_seconds | Load before | Load after |
|-------|------|------|---------------|-------------------------|-------------|------------|
| warm | base | normal | 28.95 | 13.21 | 24.27 30.07 29.01 | 24.92 29.72 28.92 |
| warm | base | sanitizer | 33.71 | 24.62 | 24.92 29.72 28.92 | 23.08 28.83 28.63 |
| 1 | base | normal | 24.48 | 13.05 | 23.08 28.83 28.63 | 24.55 28.67 28.57 |
| 1 | work | normal | 22.60 | 11.73 | 24.55 28.67 28.57 | 24.55 28.36 28.46 |
| 1 | base | sanitizer | 32.70 | 29.39 | 24.55 28.36 28.46 | 29.49 29.23 28.77 |
| 1 | work | sanitizer | 29.51 | 25.53 | 29.49 29.23 28.77 | 25.32 28.27 28.45 |
| 2 | base | normal | 20.76 | 10.44 | 25.32 28.27 28.45 | 24.40 27.84 28.29 |
| 2 | work | normal | 22.16 | 11.52 | 24.40 27.84 28.29 | 23.12 27.33 28.09 |
| 2 | base | sanitizer | 33.06 | 29.54 | 23.12 27.33 28.09 | 23.69 26.94 27.92 |
| 2 | work | sanitizer | 40.62 | 36.41 | 23.69 26.94 27.92 | 31.22 28.40 28.40 |
| 3 | base | normal | 31.47 | 13.98 | 31.22 28.40 28.40 | 27.70 27.93 28.23 |
| 3 | work | normal | 28.10 | 13.62 | 27.70 27.93 28.23 | 25.91 27.51 28.07 |
| 3 | base | sanitizer | 31.09 | 27.29 | 25.91 27.51 28.07 | 20.91 26.17 27.57 |
| 3 | work | sanitizer | 30.53 | 27.05 | 20.91 26.17 27.57 | 19.07 25.29 27.20 |
| 4 | base | normal | 22.26 | 11.11 | 19.07 25.29 27.20 | 16.36 24.14 26.73 |
| 4 | work | normal | 23.86 | 12.03 | 16.36 24.14 26.73 | 20.29 24.51 26.80 |
| 4 | base | sanitizer | 31.85 | 27.33 | 20.29 24.51 26.80 | 17.60 23.32 26.27 |
| 4 | work | sanitizer | 35.11 | 30.14 | 17.60 23.32 26.27 | 16.81 22.46 25.83 |
| 5 | base | normal | 20.81 | 11.24 | 16.81 22.46 25.83 | 16.36 21.98 25.58 |
| 5 | work | normal | 18.48 | 9.01 | 16.36 21.98 25.58 | 15.30 21.36 25.28 |
| 5 | base | sanitizer | 22.13 | 19.41 | 15.30 21.36 25.28 | 13.12 20.47 24.86 |
| 5 | work | sanitizer | 21.70 | 19.03 | 13.12 20.47 24.86 | 10.58 19.27 24.31 |

All 22 runs exited 0 with receipt `status: passed` and the expected `sanitizers` flag.

## Minima (five rounds, the numbers later plans cite)

| Lane | work min total_seconds | work min native_controls_seconds | base min total_seconds (control) | base min native_controls_seconds (control) |
|------|------------------------|----------------------------------|----------------------------------|--------------------------------------------|
| normal | 18.48 | 9.01 | 20.76 | 10.44 |
| sanitizer | 21.70 | 19.03 | 22.13 | 19.41 |

Reading the numbers: both minima sit in round 5, the quietest round (one-minute load 10.6 to 16.8). The
work medians are 22 percent (normal) and 41 percent (sanitizer) above the minima, so a single run on this host is a poor cost measure. Base and work
minima agree within 2.3 s (normal) and 0.5 s (sanitizer), which is the noise floor for this host and series. The
planning-time receipts (normal 19.7 s, sanitizer 23.5 s) sit just above these minima, as expected for a lightly loaded run.

The last working-tree receipts (round 5) are copied to the gitignored `build-phase16-baseline/check-report.json` (normal)
and `build-phase16-baseline/check-report-sanitizers.json` (sanitizer) for later normalized comparisons. All ten
per-round receipts and the raw driver table are in the same directory.

## Milestone cost bound

The milestone bound is the baseline minimum plus 8 s per lane, checked in Phase 18 against the minimum of at least five
interleaved runs under the same method:

| Lane | Baseline minimum | Bound for `total_seconds` |
|------|------------------|---------------------------|
| normal | 18.48 s | 26.48 s |
| sanitizer | 21.70 s | 29.70 s |

## Hosted CI limitation (CONTEXT Amendment 4)

Hosted CI is unavailable: every receipt carries `hosted_ci: unavailable`. Everything in this record, including the `-j`
bound `min(4, cpu_count)` and the flake probe, is measured on this host only. No hosted-runner timing is claimed.

## Flake probe

**Question:** is `ctest -jN` with `N = min(4, cpu_count) = 4` stable on this host before 16-04 turns it on?

**Method:** `ctest --test-dir <tree> -jN --output-on-failure` on the working build trees (`build`, `build-sanitizers`),
three consecutive runs at `-j4` and one at `-j1` per lane, run headless in the background after the baseline series
finished and with nothing else of mine running. Load read before and after each run. Raw ctest output is kept in the
gitignored `build-phase16-baseline/ctest-<lane>-<run>.txt` and the table in `flake.tsv`.

| Lane | Run | Jobs | ctest exit | Wall seconds | Load before | Load after |
|------|-----|------|-----------|--------------|-------------|------------|
| normal | 1 | 4 | 0 | 4.63 | 15.86 18.80 23.74 | 15.63 18.70 23.67 |
| normal | 2 | 4 | 0 | 4.17 | 15.63 18.70 23.67 | 15.63 18.70 23.67 |
| normal | 3 | 4 | 0 | 4.59 | 15.63 18.70 23.67 | 16.86 18.91 23.72 |
| normal | 4 | 1 | 0 | 12.06 | 16.86 18.91 23.72 | 16.03 18.62 23.53 |
| sanitizer | 1 | 4 | 0 | 8.49 | 16.03 18.62 23.53 | 15.48 18.42 23.40 |
| sanitizer | 2 | 4 | 0 | 9.07 | 15.48 18.42 23.40 | 17.85 18.86 23.53 |
| sanitizer | 3 | 4 | 0 | 8.71 | 17.85 18.86 23.53 | 19.99 19.29 23.62 |
| sanitizer | 4 | 1 | 0 | 26.17 | 19.99 19.29 23.62 | 18.69 19.05 23.41 |

All eight runs passed 11 of 11 tests with no retries. Unresolved failures: 0. Timeouts: 0. The host's one-minute load was
16 to 20 (above its 18 CPUs at times) during the probe.

**Per-test seconds** (largest of the three `-j4` runs; the three `-j4` values; the `-j1` value):

| Lane | Test | max -j4 | -j4 runs 1 2 3 | -j1 | CTest TIMEOUT |
|------|------|---------|----------------|-----|---------------|
| normal | allocation_api | 0.41 | 0.40 0.35 0.41 | 0.35 | 45 |
| normal | compiled_api | 0.13 | 0.11 0.10 0.13 | 0.11 | 10 |
| normal | compiled_controls | 4.58 | 4.58 4.14 4.56 | 4.24 | 20 |
| normal | forms_api | 0.39 | 0.39 0.39 0.39 | 0.35 | 10 |
| normal | harness_controls | 0.33 | 0.31 0.28 0.33 | 0.31 | 10 |
| normal | homebrew_api | 1.05 | 1.05 0.99 1.00 | 0.92 | 45 |
| normal | native_api | 0.01 | 0.01 0.01 0.01 | 0.01 | 10 |
| normal | surface_api | 0.30 | 0.28 0.24 0.30 | 0.25 | 45 |
| normal | surface_controls | 1.79 | 1.79 1.68 1.55 | 1.58 | 45 |
| normal | time_mmio_api | 1.28 | 1.28 1.21 1.11 | 1.26 | 24 |
| normal | video_api | 2.99 | 2.99 2.72 2.82 | 2.64 | 26 |
| sanitizer | allocation_api | 1.15 | 0.98 1.15 1.07 | 0.86 | 45 |
| sanitizer | compiled_api | 0.60 | 0.50 0.60 0.55 | 0.41 | 10 |
| sanitizer | compiled_controls | 5.31 | 5.31 5.21 5.04 | 3.68 | 20 |
| sanitizer | forms_api | 2.12 | 1.67 2.12 1.63 | 1.36 | 10 |
| sanitizer | harness_controls | 0.35 | 0.28 0.35 0.30 | 0.28 | 10 |
| sanitizer | homebrew_api | 3.66 | 3.66 3.30 3.40 | 2.82 | 45 |
| sanitizer | native_api | 0.11 | 0.08 0.11 0.10 | 0.09 | 10 |
| sanitizer | surface_api | 1.14 | 0.86 1.14 0.87 | 0.67 | 45 |
| sanitizer | surface_controls | 2.27 | 2.25 2.27 2.14 | 1.82 | 45 |
| sanitizer | time_mmio_api | 8.38 | 8.07 8.38 7.81 | 6.46 | 24 |
| sanitizer | video_api | 9.03 | 8.46 9.03 8.68 | 7.68 | 26 |

**Largest per-test runtime under -j4:** 9.03 s (`video_api`, sanitizer lane); next `time_mmio_api` at 8.38 s.

**Analysis.**

- No failure and no timeout occurred, so no load-induced timeout needs analysis and `CMakeLists.txt` is untouched (Decision 3
  widens a TIMEOUT only after a load-induced timeout, with a recorded reason).
- Parallel slowdown against `-j1` is visible only in the sanitizer lane: `time_mmio_api` 6.46 to 8.38 s (+30 percent),
  `video_api` 7.68 to 9.03 s (+18 percent), `compiled_controls` 3.68 to 5.31 s (+44 percent). Normal-lane tests change by
  less than 0.4 s. This is contention for cores and memory bandwidth, expected at `-j4`; it is not a flake.
- Wall time of one ctest invocation drops from 12.06 s to 4.4 s (normal, about 2.7 times) and from 26.17 s to 8.7 s
  (sanitizer, about 3.0 times). Because the canonical gate also does generation, builds and other checks, the whole-gate
  saving will be smaller than this; 16-04 must measure it.
- Remaining timeout headroom under `-j4` is the smallest for the two sanitizer tests: `video_api` 26 / 9.03 = 2.9 times and
  `time_mmio_api` 24 / 8.38 = 2.9 times. This is below the four-times rule the existing CMake comments state for the
  sanitizer lane (those comments quote serial runtimes of 4 to 6.5 s). It is an observation, not a failure: both stayed at
  or below 9.03 s with a one-minute load of 16 to 20, and no TIMEOUT fired. If 16-04 or later measurements show a timeout,
  the rule in Decision 3 (four times the largest observed parallel runtime, that is about 36 s for `video_api`) applies
  with the new measurement cited; a timeout is never a pass or a detection.
- Six parallel runs and two serial runs are a small sample on one host. They show no flake at this load, not that none
  can occur; 16-04 should rerun `-j4` after the gate edit and treat any timeout as a finding.

**Local-only note.** Hosted CI is unavailable (CONTEXT Amendment 4), so `jobs = min(4, cpu_count)` is measured here only,
on an 18-CPU host. On a host with fewer CPUs `-j` would be lower; this record makes no claim for such a host.
