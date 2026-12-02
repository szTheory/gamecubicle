---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 01
date: 2026-12-02
host: Darwin arm64 (Apple silicon laptop), Apple clang 21.0.0, cmake 4.4.3, Python 3.15.2
load_note: one-minute load average read just before each run; the host was busy (5.7 to 8.2) so these are upper bounds on quiet cost
---

# Phase 19 post-repair warm baseline

Taken on the repaired tree (gate green), existing build directories, rounds interleaved normal then sanitizer. Warm cost only: cold cost (first run after an edit) is measured separately by Phase 21 and is not claimed here. v0.6 close bounds (26.48 s normal, 29.70 s sanitizer) are quoted for context only.

| Round | Lane | Load (1 min) | total_seconds | native_controls_seconds | package_seconds |
|---|---|---|---|---|---|
| 1 | normal | 5.71 | 17.57 | 4.22 | 8.45 |
| 1 | sanitizer | 5.96 | 16.36 | 11.25 | 0.01 |
| 2 | normal | 6.20 | 18.28 | 4.42 | 8.55 |
| 2 | sanitizer | 7.29 | 16.94 | 11.78 | 0.01 |
| 3 | normal | 7.74 | 18.54 | 4.62 | 8.57 |
| 3 | sanitizer | 8.20 | 18.31 | 13.08 | 0.01 |

## Warm minima per lane

- Normal lane: total_seconds 17.57 (round 1), native_controls_seconds minimum 4.22, package_seconds minimum 8.45.
- Sanitizer lane: total_seconds 16.36 (round 1), native_controls_seconds minimum 11.25, package_seconds minimum 0.01 (the sanitizer lane skips the package stage).

Both lanes drifted upward across rounds while the load average rose, so the minima come from the lowest-load round.

## Hot-loop bench baseline and pre-registered decision rule

Written by plan 19-06 on 2026-12-02, before any candidate tree exists. Measured on the unmodified v0.6 core: `git diff --quiet 2734501 -- src include` exits 0 (2734501 is the last commit that touched either directory before v0.7) and no file under `src/`, `include/` or `tests/` changed in this plan.

baseline revision: 783b47cb9993fdd755d23b0e6269b851381b9f32

Host: Darwin arm64 (Apple M5 Pro laptop), Apple clang 21.0.0 (clang-2100.1.1.101), flags `-std=c17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror`, clock `CLOCK_MONOTONIC_RAW`, `tools/bench.py` at the revision above, run under `nice -n 10`. Reset untimed, post-reset cold cache per sample, one machine per workload.

Workloads (all on a tree that can run them; the others print `n/a`, which is not a failure):

| Workload | What runs | Retired per sample |
|---|---|---|
| surface | admitted surface fixture, one `gc_advance` | 1629 |
| store_loop | hand-assembled store/load loop, 200 advances of 4096 | 819200 |
| si_guest | admitted v0.6 compiled guest on `homebrew-si-1`, 64 advances of 4096 (end pc 0x800034cc, drift-checked) | 262144 |
| int_ee0 | same guest on `homebrew-int-1`, EE never set | n/a before the profile exists |
| int_isr | hand-assembled storm loop on `homebrew-int-1`, EE set, external line held asserted through the private test seam, every `rfi` re-enters the thin handler (entry, three handler instructions, rfi), 64 advances of 4096 | n/a before the profile exists |

`int_isr` is a hand-assembled storm loop standing in for the compiled ISR guest (the compiled guest of PROBE-01 is probed, not run, in this phase). Its number bounds delivery cost and makes no claim about the compiled guest. `int_ee0` and `int_isr` cannot be measured on this baseline because the profile does not exist; the first measurement of both is in 19-10 against the candidate, judged only by the same-tree ratios in the rule below.

### Procedure

Twelve single-round `tools/bench.py` invocations, alternating: six A/A (`--rev <baseline> --tree .`, one interleaved A,B pair each, 15 samples) and six baseline (`--tree .`, 15 samples), `aa1, base1, aa2, base2, ...`. Per workload each pooled figure below is therefore 90 samples from six rounds. The working tree content of `src/` and `include/` equals the baseline revision, so A and B of the A/A runs are the same source. Host load: `uptime` was read before each invocation; the one-minute figure read 2.79 before the first nine invocations and 3.36 before the last three (the readings repeated, so they have coarse resolution), and 5.07 after the last run (five-minute 4.59), on a laptop with other work running. These are upper bounds on quiet cost.

### Baseline (pooled over six baseline invocations, 90 samples each)

| Workload | min ns | median ns | ns/instr (min) | ns/instr (median) | per-round minima (ns) |
|---|---|---|---|---|---|
| surface | 3166 | 4083.0 | 1.944 | 2.506 | 3500, 3167, 4083, 3791, 3541, 3166 |
| store_loop | 1508459 | 1799688.0 | 1.841 | 2.197 | 1595708, 1708208, 1508459, 1515875, 1676167, 1645250 |
| si_guest | 531000 | 599792.0 | 2.026 | 2.288 | 531000, 574208, 586250, 584917, 564541, 565375 |
| int_ee0 | n/a | n/a | n/a | n/a | n/a |
| int_isr | n/a | n/a | n/a | n/a | n/a |

### A/A noise run (same source on both sides, B over A)

| Workload | pooled min A | pooled min B | ratio of minima (B/A) | ratio of medians | per-round ratios of minima |
|---|---|---|---|---|---|
| surface | 3208 | 3208 | 1.000 | 1.026 | 0.923, 1.124, 1.000, 0.917, 0.856, 1.285 |
| store_loop | 1572709 | 1514542 | 0.963 | 0.944 | 1.081, 0.958, 0.969, 0.976, 0.963, 0.945 |
| si_guest | 562125 | 556416 | 0.990 | 0.963 | 0.872, 0.997, 1.057, 0.905, 0.999, 0.955 |

Reading: pooled over six rounds every A/A ratio of minima is within 3.7% of 1, under the 1.10 noise condition below. A single round is not usable: the surface per-round A/A ratio ranged 0.856 to 1.285 (its window is about 3 microseconds), so a verdict from fewer than six rounds of 15 samples is not admissible.

### Pre-registered decision rule (applied by 19-10 to candidate tree B against baseline A)

Written now; not editable after the candidate measurement except by an explicit dated amendment paragraph below this section. Comparison uses pooled minima over at least six interleaved single-round invocations of 15 samples (`--rev <baseline revision> --tree <candidate>`), A is the baseline revision built from git, B the candidate.

1. surface: B over A at most 1.15.
2. store_loop: B over A at most 1.20.
3. si_guest: B over A at most 1.15 (the surface tolerance, because every profile now executes the added per-instruction branch; this is the primary regression workload).
4. int_ee0: B ns per instruction at most 1.20 times the same tree's si_guest ns per instruction.
5. int_isr: recorded against a project-chosen ceiling of 1.5 times the same tree's int_ee0 ns per instruction. This ceiling is a tolerance chosen before measurement, not a measured fact.
6. Noise condition: if the A/A ratio of minima exceeds 1.10 for any workload in the run, the run is invalid and is repeated at lower host load. Candidate verdicts are taken only from a valid run, with the A/A measured in the same sitting.

Redesign allowance: exactly one redesign step, a maintained pending flag set at the change points (MSR, line, decrementer) with a hash, a consistency check and a stale-flag mutant, only if rule 4 or rule 5 fails; then re-measure once. Rules 1 to 3 and 6 have no redesign path.

Fallback: if the rule still fails after the redesign, CPU-04 and DEC move to Phase 20, with ROADMAP and REQUIREMENTS updated in 19-10.

Scope of the claim: these are warm minima over interleaved rounds on one host at the recorded load, local regression evidence and not hardware cycles. Cold-cost measurement remains Phase 21's.

## Candidate comparison

Written by plan 19-10 on 2026-12-02. Candidate tree B is the working tree at commit df36be0 (delivery rules of 19-07 to 19-09 committed, DEC not started, `git diff --quiet HEAD -- src include tests` exits 0). A is the baseline revision above built from git. Judged only by the pre-registered rule above; no tolerance, baseline or tool was changed.

Host: Darwin arm64 (Apple M5 Pro laptop), Apple clang 21.0.0 (clang-2100.1.1.101), flags `-std=c17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror`, clock `CLOCK_MONOTONIC_RAW`, `nice -n 10`, headless.

Procedure: twelve single-round `tools/bench.py` invocations of 15 samples, alternating A/A (`--rev <baseline> --rev <baseline>`) and candidate (`--rev <baseline> --tree .`), `aa1, c1, aa2, c2, ...`, so each pooled figure is 90 samples from six rounds. Load (one-minute `uptime`, coarse resolution) read before each invocation: 4.38 before the first candidate run, then 3.78, 3.78, 3.78, 3.80, 3.80, 3.90; after the last run 3.90 (five-minute 5.21). The baseline run of this document read 2.79 to 3.36 and its A/A was measured in its own sitting; the A/A below was measured in this sitting, as the rule requires. Raw output is under `build/bench-19-10-*.json` (untracked).

### A/A noise run of this sitting (baseline against itself, B over A)

| Workload | pooled min A (ns) | pooled min B (ns) | ratio | per-round ratios of minima | noise condition (<= 1.10) |
|---|---|---|---|---|---|
| surface | 3208 | 3250 | 1.013 | 0.919, 1.056, 1.110, 1.000, 0.850, 1.013 | met |
| store_loop | 1571500 | 1523333 | 0.969 | 0.828, 1.043, 0.991, 0.995, 0.800, 1.085 | met |
| si_guest | 580583 | 599542 | 1.033 | 1.106, 1.011, 1.038, 0.912, 1.025, 1.017 | met |

The run is valid (rule 6).

### Candidate against baseline

| Workload | A min (ns) | B min (ns) | ratio or ns/instr | bound | result |
|---|---|---|---|---|---|
| surface | 3208 | 4417 | B/A 1.377 (per round 1.176, 1.385, 1.124, 1.403, 1.178, 1.270) | <= 1.15 | FAIL |
| store_loop | 1641083 | 1856833 | B/A 1.131 (per round 1.231, 1.182, 1.159, 1.065, 1.131, 1.088) | <= 1.20 | pass |
| si_guest | 565917 | 641625 | B/A 1.134 (per round 1.094, 1.195, 1.093, 1.049, 1.113, 0.977) | <= 1.15 | pass |
| int_ee0 | n/a | 658417 | 2.512 ns/instr = 1.026 x same-tree si_guest 2.448 | <= 1.20 x si_guest | pass |
| int_isr | n/a | 570917 | 2.178 ns/instr = 0.867 x same-tree int_ee0 2.512 | <= 1.5 x int_ee0 | pass |

`int_isr` is a hand-assembled storm loop standing in for the compiled ISR guest (probed, not run, in this phase); it bounds delivery cost only. Its pooled minimum is below `int_ee0`; the cause was not investigated and the figure is recorded as measured, with no claim about the compiled guest.

### Verdict

Rule 1 (surface) fails: B over A is 1.377 against a bound of 1.15, outside the noise (A/A 1.013; every one of the six candidate rounds is at least 1.124, above the largest A/A round of 1.110). Rules 2 to 5 pass. The pre-registered redesign allowance applies only if rule 4 or rule 5 fails and says "Rules 1 to 3 and 6 have no redesign path", so no redesign step is taken. The pre-registered fallback applies: CPU-04 and DEC move to Phase 20. The surface window is about 3 microseconds, so this is a small absolute cost (about 1.2 microseconds for one advance), recorded as measured and judged by the original rule. Scope of the claim is the one above: warm minima, one host, recorded load, local regression evidence and not hardware cycles.

dec_decision: move 2026-12-02
