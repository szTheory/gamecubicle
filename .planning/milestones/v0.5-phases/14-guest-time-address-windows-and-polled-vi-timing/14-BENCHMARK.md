# Phase 14 benchmark record: advance cost with model ticks, address windows and the VI beam

**Measured:** 2026-11-24 (local evening; 2026-11-25 UTC)
**Requirements:** TIME-02 (per-instruction tick accounting), VI-02 (slice-to-deadline advance loop)
**Status:** local regression record; not a CI gate

## What was compared

| Label | Tree | Meaning |
|-------|------|---------|
| A | commit `92e6fc0` | the core as Phase 14 started (end of Phase 13; no tick accounting, windows or beam) |
| B | commit `600816c` | the Phase 14 core after plans 14-01 to 14-03: 64-bit model ticks added after every retired instruction, the window and VI-block slow paths behind the unchanged RAM fast paths, the VI register file and beam, and the slice-to-deadline outer loop around the single `step` call site |

Both trees were built by `tools/bench.py` with identical flags outside the repository and run with rounds
interleaved A,B,A,B so slow machine drift hits both equally. The stated tolerance (set before the measurement, from the
phase research and the milestone's adversarial review) is on the minimum of each workload: `store_loop` within +10%
(expected 0 to 3%), `surface` within +15% (a window of a few microseconds), and a `store_loop` minimum more than +20%
above A reopens the design decision.

## Method

- Command: `python3 tools/bench.py --rev <A commit> --tree .`, run four times: once with the default 3 rounds and three
  times with `--rounds 5`. The plan asked for a 5-round rerun only if the first store-loop ratio passed +10%; it did not,
  and the three extra runs were taken only because the surface minimum of run 1 sat near its limit. All four runs are
  tabulated; none was dropped.
- Host line: Darwin arm64, Apple clang version 21.0.0 (clang-2100.1.1.101).
- Flags: `cc -std=c17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror` (equal to the CMake Release flags) with
  `-I<tree>/include`, every `src/*.c` of the tree and `tools/bench_advance.c`.
- Clock source: `CLOCK_MONOTONIC_RAW`. The host clock lives only in the benchmark tool, never in the core.
- Samples: 9 per driver run, pooled over the rounds (27 for run 1, 45 for runs 2 to 4); one untimed warm-up sample per
  run. Reset is never inside the timed window.
- Load: the host was a shared computer; the one-minute load average read between 9 and 14 at the start of the runs.

## Workloads

The tool measures the flat (`surface`) and synthetic (`store_loop`) paths only, through the public API; it does not build
a `homebrew-vi-1` machine. The timed path (slices that end at every VI deadline) is therefore not exercised here.

- `surface`: the admitted compiled surface ELF through `gc_create_homebrew`; per sample `gc_reset` untimed, then one timed
  `gc_advance(m, 1629, &p)`. Drift guard: `retired == 1629`, `stop == GC_BUDGET_EXHAUSTED`, `pc == 0x8000310c`.
- `store_loop`: five literal synthetic-profile words (`lis`, `ori`, `stw`, `lwz`, `b .-8`) exercising the RAM fast path; per
  sample `gc_reset` untimed, then one timed window of 200 calls of `gc_advance(m, GC_MAX_BUDGET, &p)` (819200
  retirements). Drift guard on every call.

## Results

Minimum and median per tree and workload, nanoseconds per timed window (`surface`: 1629 retirements; `store_loop`: 819200).

| Run | Tree | surface min | surface median | store_loop min | store_loop median |
|-----|------|------------:|---------------:|---------------:|------------------:|
| 1 (3 rounds, 27 samples) | A | 3500 | 3667 | 1461417 | 1709208 |
| 1 | B | 4000 | 4458 | 1508458 | 1801292 |
| 2 (5 rounds, 45 samples) | A | 3375 | 3583 | 1519000 | 1622958 |
| 2 | B | 3584 | 4209 | 1539167 | 1831167 |
| 3 (5 rounds, 45 samples) | A | 3375 | 3625 | 1473750 | 1555750 |
| 3 | B | 3500 | 4458 | 1595625 | 1755042 |
| 4 (5 rounds, 45 samples) | A | 3459 | 3750 | 1481584 | 1564083 |
| 4 | B | 3708 | 4417 | 1480125 | 1732459 |

Ratio B / A (1.000 means equal):

| Run | store_loop min | store_loop median | surface min | surface median |
|-----|---------------:|------------------:|------------:|---------------:|
| 1 | 1.032 | 1.054 | 1.143 | 1.216 |
| 2 | 1.013 | 1.128 | 1.062 | 1.175 |
| 3 | 1.083 | 1.128 | 1.037 | 1.230 |
| 4 | 0.999 | 1.108 | 1.072 | 1.178 |

Nanoseconds per instruction at the minimum, `store_loop` (A then B): run 1 1.784 and 1.841, run 2 1.854 and 1.879,
run 3 1.799 and 1.948, run 4 1.809 and 1.807.

Four supplementary comparisons against earlier Phase 14 commits (5 rounds each, same tool, taken to see where a change
entered; they are not part of the tolerance): `bfb0732` (14-01, tick accounting only) against B gave `store_loop` minimum
1.112 and 1.023 and median 1.214 and 1.140; `f604c21` (14-02, windows and register file, no beam) against B gave `store_loop`
minimum 1.049 and 0.941 and median 1.139 and 1.007.

Verdict: within the stated tolerance on the minimum in all four runs. The `store_loop` minimum is between 0.999 and 1.083
times A (limit 1.10) and the `surface` minimum between 1.037 and 1.143 times A (limit 1.15); no run is near the +20%
reopen condition. The recorded caveat is the medians: B's median read 5% to 13% above A for `store_loop` and 17% to 23%
above A for `surface` in all four runs, while the minima sit close together. The host was shared and loaded, the
supplementary runs move by several percent in both directions, and no cause is inferred; the median gap is reported here,
not waved away, and is not covered by the stated tolerance.

## Reading the numbers

- These are post-reset, cold-cache numbers from a shared computer. Compare A against B only inside one invocation, never
  across separate invocations: A's own `store_loop` median moved by up to 10% between invocations (1.56 to 1.71 million ns).
- The `surface` window is only about 3.5 microseconds long, so a shift of a few hundred nanoseconds moves its ratio by
  several percent; run 1 (4000 against 3500) is the only run whose `surface` minimum is more than 10% above A.
- They measure model work (retired instructions with tick accounting and one deadline check per call), not hardware cycles
  and not an emulator speed claim. There is no absolute threshold, and the benchmark is not part of CTest,
  `tools/check.py`, the build files or CI.
- The timed-profile path is not exercised by `tools/bench.py`. The earlier research prototype of this loop shape with the
  timed path forced on (`store_loop` minimum 0.0% and +1.3% over two runs, 159 events per window) is a historical scratch
  measurement taken before the implementation and was not re-executed here.
- This local `--rev` before/after comparison is not a CI A/B base-build job, which stays deferred.

## Addendum: phase-close re-measurement (2026-11-24 local evening)

Three more invocations of the same command (`--rev <A commit> --tree .`, 5 rounds, 45 samples per tree and workload), taken
at phase close on the same shared host with the one-minute load average between 12 and 14, none dropped. Tree B is the
final Phase 14 tree (the documentation edits of plan 14-06 do not change the core). Ratio B / A:

| Run | store_loop min | store_loop median | surface min | surface median |
|-----|---------------:|------------------:|------------:|---------------:|
| 5 | 1.008 | 1.069 | 1.090 | 1.214 |
| 6 | 0.987 | 1.095 | 1.200 | 1.220 |
| 7 | 1.016 | 1.086 | 1.195 | 1.226 |

Reading: the `store_loop` minimum stays within its limit (0.987 to 1.016; limit 1.10) and far from the +20% reopen
condition. The `surface` minimum read 1.200 and 1.195 in two of these three runs, above its +15% tolerance, so the verdict
"within the stated tolerance on the minimum in all four runs" above holds for runs 1 to 4 only and is not repeated by
runs 6 and 7. The `surface` minimum window is 4.3 to 5.5 microseconds for B and 3.6 to 5.1 for A here, so a shift of 700 to
900 nanoseconds moves its ratio by 20%; the absolute minima of runs 5 and 6 are also about 30% to 50% above those of runs
1 to 4 (run 7 about 7% to 10% above), consistent with a busier host. No cause is inferred. The benchmark is not a gate and the reopen condition applies to `store_loop`; an
idle-host re-measurement, with a longer `surface` window, is still open and is recommended before Phase 15 adds scanout work
to the same loop.
