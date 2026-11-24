# Phase 13 benchmark record: interpreter seam before and after

**Measured:** 2026-11-23
**Requirements:** SEAM-01 (no behavior change), SEAM-02 (local manual benchmark)
**Status:** local regression baseline; not a CI gate

## What was compared

| Label | Tree | Meaning |
|-------|------|---------|
| A | commit `07aea5f` | pre-seam core (the commit that added the benchmark tool; `src/machine.c` unchanged from before the seam) |
| B | commit `4a6a424` | seam commit: `mem_read32`/`mem_write32` accessors with a RAM fast path and a separate non-inlined slow path, plus one `homebrew_family` predicate |

Both trees were built by `tools/bench.py` with identical flags outside the repository and run with
rounds interleaved A,B,A,B so slow machine drift hits both equally.

## Method

- Command: `python3 tools/bench.py --rev <A commit> --tree .` (add `--rounds 5` for the second run).
- Host line: Darwin arm64, Apple clang version 21.0.0 (clang-2100.1.1.101).
- Flags: `cc -std=c17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror` (equal to the CMake Release flags) with
  `-I<tree>/include`, every `src/*.c` of the tree and `tools/bench_advance.c`.
- Clock source: `CLOCK_MONOTONIC_RAW` (Darwin's `CLOCK_MONOTONIC` is only microsecond granular, which would
  quantize a workload of a few microseconds). The host clock lives only in the benchmark tool, never in the core.
- Samples: 9 per driver run (the enforced minimum), pooled over the rounds; one untimed warm-up sample per run.
  Reset is never inside the timed window.
- Workloads (public API only):
  - `surface`: the admitted compiled surface ELF through `gc_create_homebrew`; per sample `gc_reset` untimed,
    then one timed `gc_advance(m, 1629, &p)`. Drift guard: `retired == 1629`, `stop == GC_BUDGET_EXHAUSTED`,
    `pc == 0x8000310c`.
  - `store_loop`: five literal synthetic-profile words (`lis`, `ori`, `stw`, `lwz`, `b .-8`) exercising the RAM
    fast path; per sample `gc_reset` untimed, then one timed window of 200 calls of
    `gc_advance(m, GC_MAX_BUDGET, &p)` (819200 retirements). Drift guard on every call.

## Results

Run 1: 3 rounds, 27 samples per tree and workload.

| Tree | Workload | min ns | median ns | ns per instruction (min) | ns per instruction (median) |
|------|----------|-------:|----------:|-------------------------:|----------------------------:|
| A | surface | 3708 | 3875.0 | 2.276 | 2.379 |
| A | store_loop | 1517833 | 1658834.0 | 1.853 | 2.025 |
| B | surface | 3583 | 3750.0 | 2.200 | 2.302 |
| B | store_loop | 1499750 | 1606750.0 | 1.831 | 1.961 |

Run 2: 5 rounds, 45 samples per tree and workload.

| Tree | Workload | min ns | median ns | ns per instruction (min) | ns per instruction (median) |
|------|----------|-------:|----------:|-------------------------:|----------------------------:|
| A | surface | 3625 | 3833.0 | 2.225 | 2.353 |
| A | store_loop | 1416958 | 1512167.0 | 1.730 | 1.846 |
| B | surface | 3416 | 3542.0 | 2.097 | 2.174 |
| B | store_loop | 1421917 | 1514625.0 | 1.736 | 1.849 |

## Reading the numbers

- The seam did not slow either workload in either run: the store loop is equal within noise (B 0.35% above A at the
  minimum in run 2, below A in run 1) and the surface fixture reads 3 to 6 percent lower for B. Differences of a few
  percent are within the spread between the two runs and are not a speedup claim.
- These are post-reset, cold-cache numbers from a shared computer. A capture taken straight after the canonical
  gates finished read about twice as slow, so compare A against B only inside one invocation, never across separate
  invocations.
- They are a local regression baseline, not hardware cycles and not an emulator speed claim. There is no absolute
  threshold, and the benchmark is not part of CTest, `tools/check.py`, the build files or CI.
- This local `--rev` before/after comparison is not the CI A/B base-build job, which stays deferred
  (CONTEXT Deferred Ideas).
