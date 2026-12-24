# Pre-FPU interpreter cost baseline and pre-registered lane bounds

This record shows that the interpreter cost of the unchanged core was measured
with a valid noise level, before any floating-point instruction work, and that
the oracle and lane bounds were measured on this host and committed before the
judged sitting. It publishes no benchmark score.

## What was measured

- Baseline revision: `de0d10ce0669521cf7f217d60b8857ff1567df2c`, the Phase 48
  start commit.
- Both sides hold the same core sources: `src/` and `include/` had no
  difference from the baseline revision. The candidate side is the Phase 48
  working tree, whose changes are fixtures and tools only.
- Tools: `tools/bench.py` for the runs and `tools/fpu_bench_verdict.py` for the
  verdict. The bounds are in [bounds.json](bounds.json) and were committed
  before the first judged invocation. `tools/fpu_oracle_check.py
  --check-runtime` re-times the checker modes against the same file.
- Runs: twelve alternating invocations of one round and 15 samples each, six
  A/A (baseline revision on both sides) and six candidate (baseline revision
  against the working tree). Minima are pooled per side over six invocations.
- Host class: Apple silicon macOS development host; host `Darwin arm64`,
  compiler `Apple clang version 21.0.0`.

## Ratios of pooled minima

| Workload | A/A | B over A | Bound | Gating |
|---|---|---|---|---|
| surface | 1.084 | 1.000 | 1.15 | yes |
| store_loop | 1.015 | 1.002 | 1.20 | yes |
| si_guest | 0.979 | 0.947 | 1.15 | yes |
| int_ee0 | 1.038 | 1.000 | 1.15 | yes |
| int_isr | 1.015 | 1.012 | 1.15 | yes |
| int_guest | 0.998 | 1.000 | none | no |
| fpu_guest | n/a | n/a | none | no |

A/A must lie from one over 1.10 through 1.10 for each gating workload, or the
sitting is invalid. `int_guest` and `fpu_guest` are recorded and not judged;
there is no FP workload yet, so `fpu_guest` has no row.

## Verdict

`BENCH_VERDICT decision=proceed`. Discarded sittings: 0.

## Runtime bounds measured before the sitting

Each value is the ceiling of three timed runs plus the observed spread, at
least one whole second. The oracle self-test independently measured five
seconds; the recorded 2.616 s to 3.360 s span is the measurement, not a copied
figure.

| Entry | Min (s) | Max (s) | Bound (s) |
|---|---:|---:|---:|
| `fpu_oracle_check_inventory` | 0.174 | 0.345 | 1 |
| `fpu_oracle_check_encodings` | 0.072 | 0.133 | 1 |
| `fpu_oracle_check_ledger` | 0.066 | 0.115 | 1 |
| `fpu_oracle_check_recipe` | 0.091 | 0.117 | 1 |
| `fpu_oracle_check_upstream` | 0.101 | 0.198 | 1 |
| `fpu_oracle_check_spike` | 0.064 | 0.132 | 1 |
| `fpu_oracle_check_public` | 0.161 | 0.270 | 1 |
| `fpu_oracle_check_self_test` | 2.616 | 3.360 | 5 |
| `fpu_bench_verdict_self_test` | 0.252 | 0.449 | 1 |

## Per-case lane prototype

A throwaway C harness outside the repository used only the public API: create
a homebrew machine, load a small admitted homebrew image and advance it. The
24 MiB zero in the load path dominates, so this gives a sound per-case cost
without any FPU C. Each count was timed three times.

| Proposed cases | Largest per-case cost (ms) |
|---|---:|
| 100 | 2.918 |
| 1400 | 2.624 |
| 300 | 2.512 |
| 4800 | 2.637 |
| 4096 | 2.681 |

The projection uses the largest observed per-case cost (2.918 ms) plus the
observed spread (1.982 ms), 4.900 ms per case. A throwaway exact-integer
rounding-kernel prototype timed 1700 literals at 0.0003 s and 4096 self-test
vectors at 0.0008 s, so the per-case cost is machine setup rather than kernel
arithmetic. From 4.900 ms per case: `fpu_api_normal` is 1700 cases (8.33 s,
bound 9 s), the sanitizer projection is four times it (36 s), and the CTest
timeout covers 4800 cases at the same cost and factor (94 s, bound 120 s).
These are projections, not measurements.

## What this does not claim

- No FP workload exists yet. `tools/bench.py` runs the six integer workloads
  only; the float lane is non-gating and no `fpu_guest` row is produced.
- No Steam Deck sitting is authorized or claimed, and no cost verdict or
  benchmark score is published.
- These are host timings of an interpreter, not hardware cycles, and they say
  nothing about hardware accuracy.
- A later candidate comparison takes its own A/A runs in the same sitting as
  the candidate. The ratios here do not stand in for them.
- The bounds were set from the prototype before the judged run. A miss is
  recorded and the bound is not edited.
