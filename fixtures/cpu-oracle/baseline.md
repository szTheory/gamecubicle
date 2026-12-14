# Interpreter cost baseline before the CPU widening

This record shows that the interpreter cost of the unchanged core was measured
with a valid noise level, before any instruction work for the next profile. It
publishes no benchmark score.

## What was measured

- Baseline revision: `5dd3535a72e4a623bf630894ee6292194727b0cb`.
- Both sides hold the same core sources: `src/` and `include/` had no
  difference from the baseline revision.
- Tools: `tools/bench.py` for the runs and `tools/cpu_bench_verdict.py` for the
  verdict. The bounds are in [bounds.json](bounds.json) and were committed
  before the first run.
- Runs: twelve alternating invocations of one round and 15 samples each, six
  A/A (baseline revision on both sides) and six same-tree (baseline revision
  against the working tree). Minima are pooled per side over six invocations.
- Host class: Apple silicon macOS development host, busy with other work for
  the whole sitting.

## Ratios of pooled minima

| Workload | A/A | B over A | Bound | Gating |
|---|---|---|---|---|
| surface | 0.969 | 1.031 | 1.15 | yes |
| store_loop | 0.949 | 0.984 | 1.20 | yes |
| si_guest | 0.962 | 0.953 | 1.15 | yes |
| int_ee0 | 0.999 | 0.944 | 1.15 | yes |
| int_isr | 1.037 | 1.000 | 1.15 | yes |
| int_guest | 0.981 | 1.054 | none | no |

A/A must be at most 1.10 for each gating workload, or the sitting is invalid.

## Verdict

`BENCH_VERDICT decision=proceed`. Discarded sittings: 0.

## What this does not claim

- No profile 7 (`homebrew-cpu-1`) workload exists yet. A later comparison shows
  only cost added to the workloads above.
- These are host timings of an interpreter, not hardware cycles.
- A later candidate comparison takes its own A/A runs in the same sitting as
  the candidate. The ratios here do not stand in for them.
- Single invocations varied by more than the pooled ratios, so fewer than six
  rounds give no verdict.
