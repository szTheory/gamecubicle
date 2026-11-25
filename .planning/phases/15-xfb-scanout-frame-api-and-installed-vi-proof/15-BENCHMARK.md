# Phase 15 benchmark and cost record: field-end latch, frame API and the video_api suite

**Measured:** 2026-11-25 (local, UTC)
**Requirements:** PKG-02 (cost bound of the enrolled suite)
**Status:** local and non-gating (open question OQ-4): not a CTest case, not part of `tools/check.py` or CI. Nothing here
is a hardware speed, timing-accuracy or emulator-performance claim.

## What was compared

| Label | Tree | Meaning |
|-------|------|---------|
| A | commit `111e41c` (BASE_REV) | the core as Phase 15 started: model ticks, address windows and the polled VI beam, no latch and no frame API |
| B | commit `6a95ca8` (working tree) | the Phase 15 core after plan 15-01 (field-end latch, `gc_query_video`, `gc_read_video`, latch buffer); `src/` and `include/` have not changed since that plan, plans 15-02 to 15-04 added tests, tools and fixtures only |

For an A/A run both sides are the same code (`--rev` the current commit, `--tree .`), so the spread of its ratios is the
noise floor of the host and the tool; any A/B difference smaller than that spread is not a finding.

## Method

- Command: `python3 tools/bench.py --rev <A> --tree . --rounds 5 --json-out <file>` for the repeated runs (45 samples per
  tree and workload) and `python3 tools/bench.py --rev <BASE_REV> --tree . --json-out <file>` with the default 3 rounds
  (27 samples) for the first A/B run. Rounds are interleaved A, B, A, B; reset is untimed; the numbers are post-reset,
  cold-cache.
- Host line: Darwin arm64 (a shared development computer), Apple clang version 21.0.0 (clang-2100.1.1.101). Flags:
  `cc -std=c17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror`, equal to the CMake Release flags. Clock source:
  `CLOCK_MONOTONIC_RAW`, read only inside the benchmark tool.
- Load: the host was shared and busy throughout. The one-minute load average read 9.5 to 9.9 before and after every
  invocation of the series below (the readings repeat because each invocation lasts under a second and the average moves
  slowly), and 9.9 before and after the first A/B run; the three-minute average read 10.8 to 11.2 and the fifteen-minute
  average about 11.2. The 15-01 A/A run was taken at a one-minute load of 11.6 to 11.8.
- What the tool exercises: the flat (`surface`) and synthetic (`store_loop`) profiles through the public API. It does not
  build a `homebrew-vi-1` machine, so the timed slice loop, the field-end latch and the 829,440-byte copy are not in these
  numbers; they appear only in the `video_api` runtimes further down.

## Results

Minimum and median nanoseconds per timed window (`surface` 1629 retirements, `store_loop` 819200), tree A then tree B, and
the ratio B / A (1.000 is equal). None of the eight invocations was dropped.

| Run | surface min A | B | ratio | surface median A | B | ratio | store_loop min A | B | ratio | store_loop median A | B | ratio |
|-----|--------------:|--:|------:|-----------------:|--:|------:|-----------------:|--:|------:|--------------------:|--:|------:|
| A/A 0 (15-01, 27 samples) | 5083 | 5125 | 1.008 | 5625 | 5250 | 0.933 | 2416542 | 2384875 | 0.987 | 2664333 | 2610542 | 0.980 |
| A/A 1 | 3834 | 3875 | 1.011 | 4417 | 4667 | 1.057 | 1600083 | 1667208 | 1.042 | 1997875 | 1860500 | 0.931 |
| A/A 2 | 3958 | 3708 | 0.937 | 4500 | 4417 | 0.982 | 1642541 | 1670750 | 1.017 | 1993375 | 1977709 | 0.992 |
| A/A 3 | 4208 | 4500 | 1.069 | 4541 | 4708 | 1.037 | 1581166 | 1657958 | 1.049 | 1929167 | 1996625 | 1.035 |
| A/B 0 (27 samples) | 4042 | 4000 | 0.990 | 4417 | 4417 | 1.000 | 1501916 | 1511583 | 1.006 | 1652333 | 1738500 | 1.052 |
| A/B 1 | 3834 | 3792 | 0.989 | 4417 | 4750 | 1.075 | 1715708 | 1798458 | 1.048 | 1991209 | 1949291 | 0.979 |
| A/B 2 | 3750 | 4250 | 1.133 | 4708 | 4583 | 0.973 | 1675834 | 1852625 | 1.105 | 1973583 | 1931375 | 0.979 |
| A/B 3 | 4083 | 3833 | 0.939 | 4625 | 4666 | 1.009 | 1629959 | 1617792 | 0.993 | 1954875 | 1971833 | 1.009 |

Reading: on two identical trees the ratio of the minimum moved between 0.937 and 1.069 (`surface`) and between 0.987 and
1.049 (`store_loop`), and the ratio of the median between 0.931 and 1.057. The four A/B invocations sit in the same
ranges except one: A/B 2 read 1.105 on the `store_loop` minimum, just above the +10% line Phase 14 used, in an
invocation whose A minimum (1675834) was higher than those of runs 0 and 3 (1501916 and 1629959) and whose B minimum
(1852625) was the highest of the seven B minima taken in this session. The other three A/B `store_loop` minima read 0.993 to 1.048 and all four medians read
0.979 to 1.052. No cause is inferred from one noisy invocation; nothing here separates the Phase 15 core from the
pre-phase core on the two profiles the tool can build, and nothing here measures the timed path.

## video_api runtimes (measured, not a gate)

Whole process, `/usr/bin/time -p`, three runs per lane at a one-minute load of about 11.3 (11.0 to 11.6 before and after):

| Lane | Run 1 | Run 2 | Run 3 | Largest |
|------|------:|------:|------:|--------:|
| normal (`build`, Release) | 1.94 s | 1.99 s | 1.90 s | 1.99 s |
| ASan and UBSan (`build-sanitizers`) | 6.06 s | 6.21 s | 6.48 s | 6.48 s |

Per case, seconds, range over three timed runs of a scratch copy that prints each case's wall time (same flags):

| Case | normal | sanitizers |
|------|-------:|-----------:|
| `video_geometry` | 0.010 to 0.011 | 0.021 to 0.025 |
| `video_layout_caps` | 0.002 to 0.003 | 0.003 to 0.004 |
| `video_arg_order` | 0.012 to 0.015 | 0.030 to 0.033 |
| `video_lifecycle` | 0.058 to 0.061 | 0.131 to 0.140 |
| `video_blank_matrix` | 0.117 to 0.120 | 0.312 to 0.342 |
| `video_poff_rule` | 0.037 to 0.041 | 0.102 to 0.116 |
| `video_extent_edges` | 0.047 to 0.050 | 0.126 to 0.140 |
| `video_latch_timing` | 0.078 to 0.082 | 0.190 to 0.214 |
| `video_guest_oracle` | 0.055 to 0.057 | 0.147 to 0.158 |
| `video_split_invariance` | 0.650 to 0.668 | 2.354 to 2.426 |
| `video_controls` | 0.053 to 0.055 | 0.148 to 0.163 |
| `video_stream_fuzz` | 0.658 to 0.666 | 2.054 to 2.156 |

The three failing-control modes (`--wrong-result`, `--wrong-buffer`, `--wrong-byte`) took 0.09 to 0.12 s each under the
sanitizers. The Python tools the lanes will add run in 0.3 s (`video_reference.py --check`), 0.3 s (`--self-test`) and
0.1 s each (`build_vi.py --check` and `--self-test`), 0.8 s in total per lane.

## CTest TIMEOUT for video_api

`TIMEOUT` = max(20, 4 x the largest sanitizer runtime observed) = max(20, 4 x 6.48) = 25.9, so **26 seconds**. Plan 15-05
applies this value when it registers `video_api`; it is recorded here because it depends on this plan's final case set.

## Projected cost of the enrolled suite against the budget (+8 s of native cost, under 60 s in total)

The baseline lane totals are the three pre-phase runs kept from plan 15-01 (`timings.total_seconds`): normal 11.96, 11.61
and 11.38 s; sanitizers 14.96, 13.50 and 18.47 s (the spread is itself the host's noise).

| Lane | Added work (largest observed) | Projected delta | Against +8 s | Projected total on the smallest baseline |
|------|-------------------------------|----------------:|-------------:|-----------------------------------------:|
| normal | `video_api` 1.99 s, Python tools 0.8 s, control modes about 0.1 s | about +2.9 s | inside | 11.38 + 2.9 = 14.3 s |
| sanitizers | `video_api` 6.48 s, control modes 0.3 s, Python tools 0.8 s | about +7.6 s | inside, 0.4 s of margin | 13.50 + 7.6 = 21.1 s |

Both totals stay far below the 60 s ceiling. The sanitizer margin to +8 s is thin, so it is stated as a risk, not as a
pass with room to spare: `video_stream_fuzz` is 2.1 s and `video_split_invariance` 2.4 s of the 6.5 s. The projection
does not include plan 15-05's own additions (the VI route of the installed consumer, its relocated run and controls),
which sit in the package stage of the normal lane only, and 15-05 and 15-06 must re-measure the enrolled lanes and apply a
lever if the measured sanitizer delta exceeds +8 s.

**Levers applied by this plan: none.** The measured sanitizer projection is below the budget, so the 48 programs, the
two call budgets and the eight budget-1 programs of the plan stay. The levers if a later measurement needs them, with
estimates taken from the case timings above (not measured): fewer fuzz programs (48 to 36 saves about 0.5 s under the
sanitizers), fewer budget-1 programs (8 to 4), and the budget-1 run of the guest in `video_split_invariance`.

## Caveats

- The host was a shared, loaded computer; Phase 14 saw the minimum move by up to 50% between invocations and this phase
  saw 1.105 against 0.993 on the same ratio, so a single run decides nothing and no cause is inferred.
- A/B compares two commits inside one invocation only; invocation-to-invocation numbers are not comparable (the A minima
  of `store_loop` taken in this session range from 1.50 to 1.72 million ns across invocations).
- The tool measures model work (retired instructions with tick accounting and one deadline check per call), not hardware
  cycles. It does not exercise `homebrew-vi-1`, so the latch cost is covered only by the `video_api` runtimes, which by
  construction are dominated by interpreting the 2.7 million idle instructions every fuzz program starts with (not
  separately profiled), not by the 829,440-byte copy.
- This local comparison is not a CI A/B job.
