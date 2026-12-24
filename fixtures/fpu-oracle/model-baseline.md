# Measured full-model bounds

This record shows the full independent model was timed on this host, after the
vector set and the four mutants existed and before the freeze. The two bounds
here are measurements, not copies of the 5 s oracle figure or the 15-20 s
sanity-pass prediction.

## What was measured

- Entry `fpu_reference_check`: `python3 -I tools/fpu_reference.py --check`, which
  re-derives every literal vector and known answer and regenerates all sixteen
  structured bulk blocks, comparing every block digest.
- Entry `fpu_reference_self_test`: `python3 -I tools/fpu_reference.py --self-test`,
  which runs the negative controls, the `Fraction` cross-check and the four
  mutants (double-rounded FMA, canonical NaN, after-rounding tininess, RN-only).
- Host class: Apple silicon macOS development host; host `Darwin arm64`
  (Apple M5 Pro), compiler `Apple clang version 21.0.0`, Python `3.15.2`.
- Method: three wall-clock runs of each entry through a subprocess, timed with
  `time.monotonic`. The bound is the ceiling of the maximum plus the observed
  spread, and at least one whole second. The spread is `max - min` over the
  three runs.

## Measured bounds

| Entry | Min (s) | Max (s) | Bound (s) |
|---|---:|---:|---:|
| `fpu_reference_check` | 0.092 | 0.098 | 1 |
| `fpu_reference_self_test` | 0.114 | 0.117 | 1 |

The `--check` runs were 0.098 s, 0.095 s and 0.092 s; the `--self-test` runs
were 0.114 s, 0.116 s and 0.117 s. Both ceilings round up to the one-second
floor, so both bounds are 1 s. `tools/fpu_oracle_check.py --check-runtime`
re-times both entries and the nine existing entries against `bounds.json`, and
`tools/fpu_bench_verdict.py --check-bounds` keeps the mirror in lockstep.

## What this does not claim

- These are host timings of a Python model, not hardware cycles, and they say
  nothing about the accuracy of the future C.
- They are not lane costs and do not replace the per-case projection in
  [baseline.md](baseline.md).
- The bounds were pre-registered before the judged run. A later miss is
  recorded and the bound is not edited.
- The model was measured on one host class only; another host may need its own
  measurement, and this record does not claim a cross-host figure.
