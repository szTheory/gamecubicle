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

## Diagnosis

Scratch variants built outside the repository from `git archive a24d49f src include` and never committed: X0 unchanged; X1 with the `deliver_external` call in the inner loop replaced by a bare reference to the function (so the cold function stays compiled and referenced); X2 with the four `m->has_intr` tests inside `step` (mfmsr, mfspr and mtspr of SRR0 and SRR1, mtmsr, rfi) replaced by constant 0; X3 both. The baseline side A is `git archive 783b47c` as a tree. The scratch copy of `tools/` used to drive them differs from the committed tool only in that the int workloads are switched off (the macro string `GC_HOMEBREW_INT_PROFILE` is not consulted, and the driver's int_ee0 block is disabled): X1 and X3 never deliver and X2 and X3 cannot execute the int_isr handler, so the int workloads would fail drift by construction. Only the three legacy workloads are therefore measured, and these four rows are judged by the pooled minima of the same files (the pooling functions of `tools/bench_verdict.py`), not by a verdict line: the full verdict is only meaningful for a tree with the int workloads and is applied to the final tree below. Procedure: one sitting, for k from 1 to 6 an A/A invocation then X0, X1, X2, X3, each a single round of 15 samples under `nice -n 10`. One-minute load before the rounds: 4.25, 4.25, 4.23, 4.23, 3.97, 4.06 (after 4.06), higher than the 2.5 to 2.7 of the reproduction sitting, so this diagnosis uses its own A/A rather than the reproduction's.

A/A of the diagnosis sitting (baseline tree against itself, pooled B over A): surface 0.950, store_loop 0.987, si_guest 0.912, all inside the noise bound (1.10); the sitting is valid.

| Variant | surface B/A | store_loop B/A | si_guest B/A | per-round surface ratios |
|---|---|---|---|---|
| X0 (unchanged) | 1.303 | 1.161 | 1.163 | 1.41, 1.08, 1.27, 1.39, 1.19, 1.41 |
| X1 (no delivery call) | 1.026 | 1.008 | 1.018 | 0.92, 0.95, 0.99, 1.17, 0.98, 1.08 |
| X2 (no interrupt forms in step) | 1.208 | 1.252 | 1.129 | 1.09, 1.38, 1.18, 1.14, 1.21, 1.27 |
| X3 (neither) | 1.000 | 0.887 | 0.962 | 1.21, 1.00, 1.17, 0.84, 1.10, 0.80 |

Reading. X0 reproduces the regression a second time (surface 1.303, a third independent figure after 1.377 and 1.286). Removing the delivery call (X1) removes it; removing only the interrupt-only decode forms (X2) does not, since X2 stays at the X0 level within the noise of the window. So the per-instruction delivery test (`m->has_intr && intr_pending(...)` in front of every fetch) carries the measured overhead; the interrupt forms in `step` do not. X3 is clean as expected. Newly executed measurement: that attribution. What no variant isolates is the machine-level mechanism of the delivery test (an extra load and branch per instruction, or its effect on register allocation and loop layout); that part is labeled unestablished.

Code observations (newly read, Apple clang 21.0.0, the bench flags, `-S` and `nm -n` of `src/machine.c`): `step` is inlined into `gc_advance` in the baseline, X0 and X1 (no `step` symbol, no call to it); `gc_advance` is 5572 bytes at the baseline, 5532 at X0 and 5876 at X1, so code size does not track the slowdown (the fastest variant is the largest); `deliver_external` is a separate 68-byte function at X0, called only on the delivery path. The size figures are code observations, not a cause.

Fix design chosen: attempt A, the capability split of the plan. Because the delivery test is isolated as the carrier and the interrupt decode forms are not, the split removes the test (and the interrupt-capability read) from the legacy per-instruction loop by compiling the slice loop twice from one always-inline body that takes the capability as a constant; the legacy instantiation then contains no delivery test at all. The interrupt-only decode forms stay where they are for attempt A (X2 says they are not the carrier); attempt B (cold decode of those forms) is held in reserve and, per X2, expected to add little, which is said here before the attempts and not adjusted afterwards.

## Fix attempt A

Design (capability split, as chosen in the Diagnosis): in `src/machine.c` the per-slice inner loop became the always-inline function `run_slice(m, progress, end, intr)` and the instruction function `step` became always-inline with a constant `intr` argument (it replaces the four `m->has_intr` tests in the interrupt-only decode forms). `gc_advance` reads `m->has_intr` once per call and instantiates `run_slice` twice, `run_slice(..., 1)` and `run_slice(..., 0)`, so the legacy instantiation has neither the delivery test in front of the fetch nor the interrupt-only decode forms. No stored flag was added: delivery still evaluates `intr_pending` (a pure function of the interrupt state) in the order capability, EE, sources. `src/vi.h`, the slice-end computation, the entry-ticks constant and its static assertion are untouched (diffed against a24d49f). The comment above the loop no longer claims a single `step` call site and says the split exists because the legacy loop must not pay for the interrupt feature.

Behavior check: both canonical lanes were run on exactly this code state before the measurement and pass (`python3 tools/check.py --build-dir build`, then `python3 tools/check.py --build-dir build-sanitizers --sanitizers`); stage reports, receipts and capability sums are as before.

Measurement: sitting 1 of attempt A, twelve single-round invocations of 15 samples (`aa1, c1, ..., aa6, c6`), `nice -n 10`, files `build/bench-20-01-a-aa<k>.json` and `build/bench-20-01-a-c<k>.json`. One-minute load before the invocations: 4.67 (aa1 to c3), 4.38 (aa4 to aa6), 4.34 (c6); after 4.34 (five-minute 3.79). Every `int_isr` sample also passed the exact entry-count check (65536 entries per sample).

A/A of this sitting (pooled B over A): surface 1.013 (per round 1.000, 0.928, 1.080, 1.083, 0.974, 1.061), store_loop 1.043 (1.296, 1.043, 0.921, 1.073, 1.087, 0.961), si_guest 0.952 (0.997, 1.004, 1.014, 0.949, 0.951, 0.950); all within the noise bound, the sitting is valid.

| Workload | A min (ns) | B min (ns) | ratio or ns/instr | bound | result |
|---|---|---|---|---|---|
| surface | 3291 | 3208 | B/A 0.975 (per round 0.934, 0.975, 1.096, 0.900, 1.000, 0.911) | <= 1.15 | pass |
| store_loop | 1627792 | 1494416 | B/A 0.918 (per round 0.883, 1.086, 1.026, 0.970, 0.918, 0.928) | <= 1.20 | pass |
| si_guest | 564333 | 592375 | B/A 1.050 (per round 1.017, 1.085, 0.923, 1.016, 1.015, 1.048) | <= 1.15 | pass |
| int_ee0 | n/a | 638916 | 2.437 ns/instr = 1.079 x same-tree si_guest 2.260 | <= 1.20 x | pass |
| int_isr | n/a | 546250 | 2.084 ns/instr = 0.855 x same-tree int_ee0 2.437 | <= 1.5 x | pass |

The regression of the reproduction (surface 1.286, store_loop 1.195, si_guest 1.126) is gone under the unchanged rule and thresholds. One sitting is the evidence; the per-round spread of the 3-microsecond surface window is large (0.900 to 1.096), which is why the rule pools six rounds. Scope: warm minima, one host, local regression evidence, not hardware cycles.

BENCH_VERDICT rule1=pass rule2=pass rule3=pass rule4=pass rule5=pass noise=valid decision=proceed

## Overhead decision

Attempt A passes every rule of the pre-registered procedure at a valid noise level with both canonical lanes green on the measured code. Attempt B was not needed. The decrementer plan may land on the split loop.

overhead_decision: proceed 2026-12-02

## After DEC (plan 03)
pre-task commit: c178769

Newly executed in plan 20-03 on the same macOS host (Darwin arm64, Apple clang 21.0.0, bench flags unchanged), working tree whose `src/` and `include/` equal commit c178769 (`git diff --quiet c178769 -- src include` exits 0): the capability-split loop of plan 01 with the decrementer of plan 02. Frozen procedure of plan 01, one sitting: twelve single-round invocations of 15 samples, `aa1, c1, ..., aa6, c6` (`--rev 783b47c --rev 783b47c` and `--rev 783b47c --tree .`), `nice -n 10`, files `build/bench-20-03-aa<k>.json` and `build/bench-20-03-c<k>.json`. Thresholds unchanged; no stored derived flag exists in the tree.

Load (one-minute `uptime` read before each invocation, coarse resolution): 8.17 (aa1 to c2), 8.56 (aa3 to c3, aa4), 8.59 (c4 to aa6), 8.54 (c6). The load was higher than in the plan 01 sittings (2.5 to 4.7) and the sitting passes the noise rule regardless; no desktop focus was taken.

A/A of this sitting (pooled B over A): surface 1.000 (per round 1.198, 1.031, 0.840, 1.274, 1.184, 0.924), store_loop 0.944 (0.944, 0.893, 0.987, 0.838, 0.882, 1.005), si_guest 1.092 (1.051, 0.995, 1.054, 1.014, 1.030, 1.159); all within the noise bound 1.10, the sitting is valid (si_guest 1.092 is 0.8% under the bound).

| Workload | A min (ns) | B min (ns) | ratio or ns/instr | bound | result |
|---|---|---|---|---|---|
| surface | 3500 | 3500 | B/A 1.000 (per round 0.930, 0.911, 1.097, 0.911, 1.286, 0.832) | <= 1.15 | pass |
| store_loop | 1487292 | 1558375 | B/A 1.048 (per round 1.126, 0.852, 0.896, 0.974, 1.154, 1.007) | <= 1.20 | pass |
| si_guest | 616167 | 612792 | B/A 0.995 (per round 1.062, 1.136, 0.979, 0.951, 0.978, 1.004) | <= 1.15 | pass |
| int_ee0 | n/a | 670250 | 2.557 ns/instr = 1.094 x same-tree si_guest | <= 1.20 x | pass |
| int_isr | n/a | 582500 | 2.222 ns/instr = 0.869 x same-tree int_ee0 | <= 1.5 x | pass |

int_isr entries per sample: every candidate-side int_isr sample (six invocations of 15 samples) passed the exact-count check of `tools/bench_advance.c` (65536 entries per sample, `ISR_ENTRIES`); the harness aborts a sample on drift, and all six candidate files carry int_isr results, so a storm that stopped delivering cannot produce these numbers. Per-invocation pooled minima of int_isr: 582500, 583916, 582708, 644667, 670417, 587208 ns (8.89 ns per entry at the best, four instructions each). int_ee0 minima per invocation: 732125, 692875, 670250, 721125, 720334, 722083 ns. The decrementer is not armed in any workload (DEC holds its reset value, crossing at time base 2^32), so these workloads measure the cost of the settle test in the EE-set path, not a DEC delivery.

BENCH_VERDICT rule1=pass rule2=pass rule3=pass rule4=pass rule5=pass noise=valid decision=proceed

Scope: warm minima, one host, local regression evidence, not hardware cycles. The decrementer adds work only inside the `intr` instantiation after the EE test, and the legacy instantiation has no delivery test, as measured here (surface 1.000, store_loop 1.048, si_guest 0.995).

dec_cost_decision: proceed 2026-12-02

## Phase 20 close

Newly executed in plan 20-08 on the same macOS host (Darwin arm64, Apple clang 21.0.0, bench flags unchanged), on the final code state: the working tree whose `src/` and `include/` equal commit 7f8dcea (`git diff --quiet 7f8dcea -- src include` exits 0; the stage 20n commit changed only a test, CMake and the pin file, and `src/` has been unchanged since plan 05). Frozen procedure of plan 01, one sitting, no repeat needed: twelve single-round invocations of 15 samples, `aa1, c1, ..., aa6, c6` (`--rev 783b47c --rev 783b47c` and `--rev 783b47c --tree .`), `nice -n 10`, headless, files `build/bench-20-08-aa<k>.json` and `build/bench-20-08-c<k>.json`. Thresholds unchanged; no stored derived flag exists in the tree. The A side of all twelve files is `rev 783b47cb9993` (checked by reading the files, and enforced by `tools/bench_verdict.py`).

### (1) Final measurement

Load (one-minute `uptime` read before each invocation, coarse resolution): 10.68 (aa1, c1), 10.22 (aa2 to c3), 10.04 (aa4 to c5, aa6), 9.64 (c6, after the last run; five-minute 9.77). The host was busier than in the plan 01 and 03 sittings (2.5 to 8.6) with other work running; the sitting passes the noise rule regardless and no desktop focus was taken.

A/A of this sitting (pooled B over A): surface 1.049 (per round 0.886, 1.022, 1.111, 0.924, 1.088, 1.043), store_loop 0.957 (1.009, 1.151, 0.852, 1.010, 0.981, 0.993), si_guest 0.996 (1.035, 0.997, 0.982, 0.925, 1.012, 0.951); all within the noise bound 1.10, the sitting is valid.

| Workload | A min (ns) | B min (ns) | ratio or ns/instr | bound | result |
|---|---|---|---|---|---|
| surface | 3459 | 3541 | B/A 1.024 (per round 1.265, 1.165, 0.905, 1.139, 0.914, 0.979) | <= 1.15 | pass |
| store_loop | 1472958 | 1464750 | B/A 0.994 (per round 1.036, 1.031, 0.862, 1.036, 1.047, 1.021) | <= 1.20 | pass |
| si_guest | 584458 | 599375 | B/A 1.026 (per round 0.997, 1.017, 0.958, 1.079, 0.951, 0.978) | <= 1.15 | pass |
| int_ee0 | n/a | 643458 | 2.455 ns/instr = 1.074 x same-tree si_guest | <= 1.20 x | pass |
| int_isr | n/a | 527625 | 2.013 ns/instr = 0.820 x same-tree int_ee0 | <= 1.5 x | pass |

BENCH_VERDICT rule1=pass rule2=pass rule3=pass rule4=pass rule5=pass noise=valid decision=proceed

The verdict line above is the last line printed by `python3 -I tools/bench_verdict.py --aa build/bench-20-08-aa{1..6}.json --candidate build/bench-20-08-c{1..6}.json` (exit status 0) and is copied verbatim; the Task 2 verify command re-derives it from the twelve files.

int_isr entries per sample: every candidate-side int_isr sample (six invocations of 15 samples) passed the exact-count check of `tools/bench_advance.c` (65536 entries per sample, `ISR_ENTRIES`; the harness aborts a sample on drift and all six candidate files carry int_isr results). Per-invocation pooled minima of int_isr: 603000, 583083, 577417, 527625, 587750, 591042 ns (8.05 ns per entry at the best, four instructions each); int_ee0 minima per invocation: 713916, 751625, 675792, 693083, 687750, 643458 ns.

The open int_isr question, as it stands: the relation of int_isr to int_ee0 reads 0.820 here (0.867 in 19-10, 0.931 and 0.855 in plan 01, 0.869 in plan 03). The figure stays under the 1.5 bound at every sitting, and the exact entry count shows a low figure is not a storm that stopped delivering, but the cause of the spread is unestablished: no control separating instruction mix (memory accesses, branches, device-register reads in int_ee0) from delivery cost was run.

Scope: warm minima, one host, local regression evidence, not hardware cycles. The decrementer and line code run only inside the `intr` instantiation after the EE test, and the legacy instantiation has no delivery test, as measured here (surface 1.024, store_loop 0.994, si_guest 1.026).

### (2) Gate wall times, interleaved warm rounds

`python3 tools/check.py --build-dir build` (normal) and `--build-dir build-sanitizers --sanitizers` (sanitizer), run normal, sanitizer, normal, sanitizer, normal, sanitizer, all exit 0, one-minute load 6.9 to 12.1. Round 1 was cold (a `CMakeLists.txt` comment edit after the lane builds forced a rebuild, labeled as in Phase 19) and is not counted.

| Round | normal | sanitizer |
|---|---|---|
| 1 (cold) | 71.49 s | 74.24 s |
| 2 | 29.76 s | 28.93 s |
| 3 | 29.09 s | 36.94 s |

Warm minima: normal 29.09 s, sanitizer 28.93 s (Phase 19 close: 22.06 s and 21.86 s at a quieter host; the increase is the Phase 20 stage set, the reprogrammed 2.7-million-instruction partitions of stage 20l, and a host load of about 10). Cost is local evidence, not a CI figure.

### (3) Stage set and controls

`fixtures/si-stages.txt` ends `19l 19c 20l 20n`; the canonical gate reports `SI stage table (landed [... '19l', '19c', '20l', '20n'])`. `python3 tools/check.py --stage-controls` and `--preflight` pass. Controls run for the Phase 20 rows: `int_lines_api --wrong-result` (exit 42, empty stdout, `EXPECTED_INT_LINES_WRONG_RESULT observed=70924 expected=70925`), `int_lines_api --wrong-split` (exit 42, `EXPECTED_INT_LINES_WRONG_SPLIT observed=70921 expected=70924`) and `int_state_api --wrong-result` (exit 42, `EXPECTED_INT_STATE_WRONG_RESULT observed=2147496232 expected=2147496233`). Stage 20n carries the five floor names (`int_state_layout` 39 checks, `int_state_refusals` 2034, `int_state_values` 235, `int_state_counters` 366, `int_state_consumers` 2,920,724) and three named consumers (`classify_run`, `watch_refusal`, `compare_partitions`).

Mutant evidence for stage 20n (scratch copies of `src/`, not committed; each fails the finished test): capability and size checks swapped, a partial write of `flags` on a size refusal, the deliverable bit set without EE, the two counters swapped, `flags` written 1, and the decrementer read at a stale instant.

### (4) Ancestry

`python3 -I tools/irq_reference.py --check-history` prints `IRQ_REF_HISTORY_PASS oracle=63233eccf617 first_impl=782f9ec2af7e`. The `model amendment` commits since the Phase 19 start commit 017c01a are eighteen (cfd39a2, 9142c55, f1fba2a, 7a6b185, 9e5444f, d94c5fc, ae97d7e, cae18a4, 17a3451, ef386bb, 95f81c0, 0d56518, 16a0c76, 7cddc18, 6b7ed70, 14d2369, c3d1451, 33b6da9); every one touches only `tools/irq_reference.py`. Plan 08 added no amendment: the oracle already carried every row, probe and constant of stage 20n. The oracle check of all eight interrupt tests passes (`IRQ_REF_PASS`: int_api 10 rows 143 tags, int_forms_api 4 and 77, int_delivery_api 11 and 285, int_split_api 8 and 82, int_lifecycle_api 4 and 30, int_dec_api 4 and 88, int_lines_api 32 and 584, int_state_api 16 and 182).

### (5) Legacy identity

The changed-file list of `git diff --name-only a24d49f HEAD` over `fixtures/compiled fixtures/surface fixtures/vi fixtures/si fixtures/si-probe fixtures/vi-probe fixtures/original-dol.s fixtures/original-dol.json fixtures/original-dol-golden.json docs consumer README.md` and the legacy test sources (`compiled_api`, `surface_api`, the three controls scripts, `allocation_api`, `native_api`, `homebrew_api`, `si_api`, `si_transfer_api`, `pad_api`, `si_guest_api`, `time_mmio_api`, `video_api`, `forms_api`) is empty. `src/vi.h` is unchanged since a24d49f. The capability sums read from the tagged `int_api` values are 7 (synthetic), 1543 (flat), 7719 (VI), 7735 (SI) and 15927 (interrupt); `int_profile_caps` and `int_legacy_sums` pass. No deferred path changed (`fixtures/irq-probe`, `fixtures/irq`, `docs`, `consumer`, `README.md`, `tools/check.py` have an empty diff).

### (6) Admission count

Exactly two commits touch `fixtures/original-sum.json` since 017c01a: c26e8ce (`fix(19-01)`) and 9f25d33 (`feat(19-02)`). `git diff --quiet a24d49f -- tools/check.py fixtures/original-sum.json` exits 0, so `tools/check.py` and the sum are unchanged in Phase 20. One REVISION note (plan 07): the frozen report schema admits exactly name, checks and status per case, so the label table is printed by `int_lines_api --labels`, not by the default report; reported as a defect of the plan wording, not repaired by a third admission.

### (7) Claims

Phase 20 proves, as rule-following against a manual-and-document-derived oracle and not as hardware behavior, the decrementer, the PI cause and mask registers, the VI and SI interrupt levels, the VI 0x6C register and the public inspector `gc_read_interrupt_state` on `homebrew-int-1`, with the delivery and split-invariance rules holding across call partitions (single call, one instruction, 17, 4096 and seeded random sizes), including one clock-jump seam at nominal and reprogrammed VI timing. The inspector has native consumers of record (`classify_run`, `watch_refusal`, `compare_partitions`); it has no injection function and added no stop value.

Phase 20 does not prove the ISR guest, hand-assembled controls, mutants, installed `--irq` evidence or public documents, which are Phase 21, and the `tools/check.py` hardening noted as WR-01 in the Phase 19 review stays deferred.

The frozen workloads do not measure the per-fetch device-line derivation with EE set and a nonzero PI mask: the int_isr storm is driven by the test line, and the legacy and EE-clear loops never reach the device derivation, so the cost of that path is unmeasured and is stated as such.

Single-source or conflicting facts are labeled in the oracle registry (`python3 -I tools/irq_reference.py --labels`) as project-defined or hardware-unverified and are not hardware claims: the PI cause write semantics, PI bit 16, the DI target width, the 0x6C reset conflict (libogc 0, Dolphin 1; the project resets to 0), the decrementer sign-bit write refusal, the vector base, the clock-jump re-anchor rule and the inspector layout. Finding for Phase 21: DI0 and DI1 reset enabled, so a guest that unmasks the PI VI bit must clear or acknowledge both before enabling EE (label `vi_di_reset_enables`).

phase_close_decision: proceed 2026-12-02
