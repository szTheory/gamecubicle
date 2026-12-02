# Phase 20 hot-loop measurement evidence

Newly executed in plan 20-01 on one macOS host (Darwin arm64, Apple clang 21.0.0, flags `-std=c17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror`, clock `CLOCK_MONOTONIC_RAW`, `nice -n 10`, headless). Warm minima over interleaved single-round invocations: local regression evidence, not hardware cycles. The rule, its six thresholds and the procedure are the pre-registered ones of `19-BASELINE.md` (baseline revision 783b47cb9993fdd755d23b0e6269b851381b9f32) and are not moved. Every verdict line below is printed by `tools/bench_verdict.py` from the raw invocation files (kept under `build/`, untracked) and copied verbatim.

## Reproduction at a24d49f

Tree under test: the working tree whose `src/` and `include/` equal commit a24d49f (`git diff --quiet a24d49f -- src include` exits 0; only `tools/bench.py` and `tools/bench_advance.c` differ, and both sides of every run use the same driver). Sitting 1, twelve single-round invocations of 15 samples, `aa1, c1, ..., aa6, c6`, files `build/bench-20-01-aa<k>.json` and `build/bench-20-01-c<k>.json`.

Load (one-minute `uptime` read before each invocation, coarse resolution): 2.66 (aa1, c1, aa2), 2.61 (c2, aa3, c3, aa4, c4, aa5), 2.48 (c5, aa6, c6); after the last run 2.48 (five-minute 3.20).

A/A of this sitting (baseline against itself, pooled B over A):

| Workload | pooled min A (ns) | pooled min B (ns) | ratio | per-round ratios of minima | noise (<= 1.10) |
|---|---|---|---|---|---|
| surface | 3208 | 3208 | 1.000 | 1.000, 1.000, 1.179, 0.778, 0.857, 1.000 | met |
| store_loop | 1445292 | 1434958 | 0.993 | 1.076, 1.069, 1.067, 1.082, 0.971, 0.923 | met |
| si_guest | 529250 | 557583 | 1.054 | 1.046, 1.054, 1.000, 0.935, 0.932, 0.951 | met |

Candidate against baseline:

| Workload | A min (ns) | B min (ns) | ratio or ns/instr | bound | result |
|---|---|---|---|---|---|
| surface | 3208 | 4125 | B/A 1.286 (per round 1.202, 1.000, 1.299, 1.369, 1.150, 1.369) | <= 1.15 | FAIL |
| store_loop | 1419834 | 1696417 | B/A 1.195 (per round 1.337, 1.201, 1.053, 1.228, 1.146, 1.283) | <= 1.20 | pass (0.5% under the bound) |
| si_guest | 545167 | 613625 | B/A 1.126 (per round 1.104, 1.240, 1.126, 1.064, 1.129, 1.111) | <= 1.15 | pass |
| int_ee0 | n/a | 588500 | 2.245 ns/instr = 0.959 x same-tree si_guest 2.341 | <= 1.20 x | pass |
| int_isr | n/a | 548083 | 2.091 ns/instr = 0.931 x same-tree int_ee0 2.245 | <= 1.5 x | pass |

The 19-10 measurement reproduced at a valid noise level: surface 1.286 against 1.15 (19-10 measured 1.377), outside the A/A of this sitting (1.000; per-round values of the A/A spread 0.778 to 1.179 because the surface window is about 3 microseconds). The verdict tool also reproduces the 19-10 verdict from the 19-10 raw files (`build/bench-19-10-*.json`): surface 1.377, rule 1 fail, decision stop-rule123, as a check that the tool and the hand-written table agree.

BENCH_VERDICT rule1=fail rule2=pass rule3=pass rule4=pass rule5=pass noise=valid decision=stop-rule123

## int_isr entries per sample

The strengthened drift check of `tools/bench_advance.c` (finding IN-02 of `19-REVIEW.md`) compares the 64-bit external-taken counter (snapshot slots 4 and 5) with the exact constant `ISR_ENTRIES`. Derivation: a sample retires 64 x 4096 = 262144 instructions; the first 3 (lis, ori, mtmsr) are the main line, the first entry is delivered right after the mtmsr and each later group of 4 (three additions and the rfi) is one entry, so the count is ceil((262144 - 3) / 4) = 65536 (a call that ends with its budget exhausted delivers at the first fetch of the next call, so no delivery falls outside the sample). The pristine storm passes the exact equality, so the observed count is 65536 entries per sample (newly executed, `tools/bench.py --self-test` case 9). Controls in the self-test: a zeroed first handler word (existing) and a three-instruction handler (new, `--short-handler`), which keeps the retired count and the budget stop valid but changes the entry count; the exact check refuses it with exit 3. The old test (`taken[4] < ISR_CALLS`, a floor of 64 entries) would have passed both a once-per-call delivery (64 entries) and a storm that delivered a thousand times fewer than it should.

Entries per sample and cost from sitting 1: pooled minimum 548083 ns per sample, so 548083 / 65536 = 8.36 ns per entry (four instructions, 2.091 ns per instruction). In 19-10 the same relation read 0.867 x int_ee0; in this sitting it reads 0.931 x. The relation of int_isr to int_ee0 has no established cause: int_isr is a hand-assembled storm of four add-or-return words, int_ee0 runs the compiled SI guest with a different instruction mix (memory accesses, branches, device-register reads), and no control separating instruction mix from delivery cost was run. Status: unestablished. What the exact count does establish is that the storm delivered the expected number of entries, so a low figure is not an artefact of a storm that stopped delivering.
