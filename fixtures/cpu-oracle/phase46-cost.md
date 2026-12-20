# Interpreter cost after the Phase 46 changes

This record states the outcome of the Phase 46 cost sitting. **No valid cost
verdict was obtained.** It publishes no benchmark score.

## What was measured

- Baseline revision: `5dd3535a72e4a623bf630894ee6292194727b0cb` (the frozen
  `baseline_revision` in [bounds.json](bounds.json)).
- Candidate: the working tree at commit `1231ee9490a8db0baeaa1c4d1cd683619222fd3e`,
  tree hash `c3359ff08de9064338b81019d8d8f88bb72c48f3`. The tree was clean
  before and after the sitting.
- Tools: `tools/bench.py` and `tools/cpu_bench_verdict.py`, with the frozen
  bounds. No bound or tool was edited.
- Runs: one sitting of twelve alternating invocations (one round, 15 samples
  each): six A/A and six candidate. Sittings taken: 1. Valid sittings: 0.
- Host class: Apple silicon macOS development host shared with unrelated work.

## Verdict

`BENCH_VERDICT decision=invalid-noise`

The A/A ratio for `int_isr` was outside the frozen 1.10 noise bound, so the
verdict tool takes no verdict. The sitting is recorded as invalid-host and kept
apart; its candidate ratios are not published as a cost result and are not
evidence for or against the bounds. The Phase 45 `surface` reading (1.100
against 1.15) therefore has no Phase 46 successor.

host quiet: no (invalid-host)

Quiet-host criterion, fixed before measuring: the one-minute system load figure is at
most one quarter of the logical CPU count at the start and end of every timed
run. A 30 minute wait for that condition did not produce it, and every run of
the sitting failed the criterion.

## What this does not claim

- QUAL-02 interpreter cost is not confirmed on a quiet host.
- No profile 7 compiled-C workload is measured.
- These are host timings of an interpreter, not hardware cycles; no absolute
  score is published.
- A rerun on a quiet host is still owed.
