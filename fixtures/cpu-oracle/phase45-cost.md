# Interpreter cost after the Phase 45 CPU forms

This record shows the cost added to the existing interpreter workloads by the
`homebrew-cpu-1` forms (Phase 45). It publishes no benchmark score.

## What was measured

- Baseline revision: `5dd3535a72e4a623bf630894ee6292194727b0cb`.
- Candidate: the working tree of the sitting, taken when `d54d1ab` was the
  latest commit. The sitting did not record a tree hash or a clean-tree check, so
  it is not claimed that the measured tree equalled `d54d1ab` byte for byte,
  including any uncommitted edit. What is checked afterwards: `git diff
  d54d1ab..f679261 -- src include` is empty, so the core sources at `d54d1ab` are
  the core sources of the commit that recorded this verdict. Later review-fix
  commits touch `src/` only in comments and one local variable of the `mulhw`
  case, with no change of behavior; they were not re-measured.
- Tools: `tools/bench.py` for the runs and `tools/cpu_bench_verdict.py` for the
  verdict, with the frozen bounds in [bounds.json](bounds.json). No bound or tool
  was edited.
- Runs: twelve alternating invocations of one round and 15 samples each, six
  A/A (baseline against baseline) and six candidate (baseline against working
  tree), taken in one sitting of their own. Minima are pooled per side.
- Host class: Apple silicon macOS development host. The host was busy with
  unrelated work from other projects for the whole sitting, so the plan's
  condition of an otherwise idle host was not met; the A/A runs of the same
  sitting are what judge whether the sitting is usable.

## Ratios of pooled minima

| Workload | A/A | B over A | Bound | Gating |
|---|---|---|---|---|
| surface | 1.000 | 1.100 | 1.15 | yes |
| store_loop | 1.010 | 0.983 | 1.20 | yes |
| si_guest | 1.017 | 0.976 | 1.15 | yes |
| int_ee0 | 0.998 | 1.005 | 1.15 | yes |
| int_isr | 0.977 | 1.052 | 1.15 | yes |
| int_guest | 0.999 | 1.002 | none | no |

A/A must be within 1.10 in either direction for each gating workload, or the
sitting is invalid.

## Verdict

`BENCH_VERDICT decision=proceed`. Discarded sittings: 0.

`surface` is the closest to its bound (1.100 against 1.15). Phase 46 should
watch it.

## What this does not claim

- No profile 7 (`homebrew-cpu-1`) workload is measured. This is the cost added
  to the workloads above, which run earlier profiles.
- These are host timings of an interpreter, not hardware cycles.
- The host was not idle. A quieter rerun may move the ratios; the valid A/A
  noise is the evidence that this sitting could still judge them.
- Phase 46 takes the milestone's before and after comparison.
