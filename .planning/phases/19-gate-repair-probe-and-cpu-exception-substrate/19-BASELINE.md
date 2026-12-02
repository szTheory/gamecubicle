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

## Phase 19 close

Collected once from the final tree of plan 19-13 (stage 19l landed), 2026-12-02, one macOS arm64 host. Branch taken: `dec_decision: move`, so the decrementer, stage 19c and the DEC halves of CPU-02, CPU-03 and CPU-05 belong to Phase 20.

### 1. Interleaved warm minima (normal, sanitizer, normal, sanitizer, normal, sanitizer)

Existing build directories, `python3 tools/check.py --build-dir build` and `--build-dir build-sanitizers --sanitizers`, `timings` of each lane receipt. Load is the one-minute `uptime` figure read just before each run. Round 1 of both lanes is cold: a comment edit to `CMakeLists.txt` after the previous lane run forced a rebuild, so round 1 is shown but its native-controls cost is not a warm figure. Cold cost is not claimed here (Phase 21 gates it).

| Round | Lane | Load (1 min) | total_seconds | native_controls_seconds | package_seconds |
|---|---|---|---|---|---|
| 1 | normal | 3.97 | 64.42 | 47.48 | 9.57 |
| 1 | sanitizer | 5.33 | 65.11 | 57.94 | 0.01 |
| 2 | normal | 4.59 | 22.06 | 4.87 | 9.91 |
| 2 | sanitizer | 4.15 | 21.86 | 14.60 | 0.01 |
| 3 | normal | 4.51 | 22.16 | 4.87 | 9.90 |
| 3 | sanitizer | 4.33 | 22.13 | 14.79 | 0.01 |

Per-lane minima over the three runs against the post-repair minima of plan 19-01 (17.57 and 16.36 total, 4.22 and 11.25 native controls, 8.45 and 0.01 package):

- Normal lane: total_seconds 22.06 (+4.49 s over 17.57), native_controls_seconds 4.87 (+0.65 s over 4.22), package_seconds 9.57 (+1.12 s over 8.45).
- Sanitizer lane: total_seconds 21.86 (+5.50 s over 16.36), native_controls_seconds 14.60 (+3.35 s over 11.25), package_seconds 0.0075 (skipped stage).

The 19-01 figures were taken at load 5.7 to 8.2 and these at 4.0 to 5.3, so the increase is not explained by host load; it is the cost of the Phase 19 stage set (13 landed stages against 6 at the v0.6 close, five new native test programs, the oracle, probe and hook checks). The new interrupt tests themselves are cheap: `int_lifecycle_api` runs in about 0.04 s normally and 0.27 s under ASan and UBSan. Both lanes stay inside the v0.6 close bounds quoted for context in 19-01 (26.48 s normal, 29.70 s sanitizer) once warm. Scope: warm minima, one host, recorded load, local regression evidence and not hardware cycles.

### 2. Stage set

The landed set of both receipts (`si_stages_landed`) equals the pin file `fixtures/si-stages.txt` and is exactly 16a, 16b, 17, 18, 18g, 18m (the v0.6 set, pin order 16a, 16b, 17, 18g, 18m, 18), then 19p, 19o, 19i, 19f, 19d, 19s, 19l. Stage 19c is absent by design (the decrementer moved to Phase 20) and the admission contract's "DEC moved" landing order (19p, 19o, 19i, 19f, 19d, 19s, 19l, 19c, ...) holds.

### 3. Ancestry

`python3 -I tools/irq_reference.py --check-history` prints `IRQ_REF_HISTORY_PASS oracle=63233eccf617 first_impl=782f9ec2af7e`: the oracle commit (plan 19-05) is a strict ancestor of the first implementation commit (plan 19-07). Every later change to the oracle is a separate commit whose subject starts `model amendment` and touches only the oracle (33b6da9, c3d1451, 14d2369, 6b7ed70, 7cddc18). Stage 19l needed no oracle change: `python3 -I tools/irq_reference.py --check tests/int_lifecycle_api.c` prints `IRQ_REF_PASS vectors=4 tags=30`.

### 4. Legacy identity

`git diff --name-only 017c01a HEAD` over the legacy fixtures (`fixtures/compiled`, `fixtures/surface`, `fixtures/vi`, `fixtures/si`, `fixtures/si-probe`, `fixtures/vi-probe`, `fixtures/original-dol.s`, `fixtures/original-dol.json`, `fixtures/original-dol-golden.json`), `docs`, `consumer`, `README.md` and the ten legacy tests (`tests/allocation_api.c`, `native_api.c`, `homebrew_api.c`, `si_api.c`, `si_transfer_api.c`, `pad_api.c`, `si_guest_api.c`, `time_mmio_api.c`, `video_api.c`, `forms_api.c`) lists exactly one path, `tests/time_mmio_api.c`. Its diff is exactly one removed line (`const int profiles[] = {GC_PROFILE_SYNTHETIC, 4, 99};`) and one added line (`... GC_PROFILE_SYNTHETIC, 5, 99};`), line 223, nothing else. The unassigned-id probe constant moved because id 4 is now `homebrew-int-1`; id 99 is unchanged and the behavior of every legacy profile is byte-identical. The amendment was made in commit 782f9ec (plan 19-07). The four tagged capability sums 7, 1543, 7719 and 7735 and the new profile's 15927 are checked by the `int_api` cases `int_profile_caps` and `int_legacy_sums` (both pass in both lanes); `tests/allocation_api.c` is unchanged since 017c01a.

### 5. Admission count

`git log 017c01a..HEAD -- fixtures/original-sum.json` lists exactly two commits: c26e8ce (plan 19-01, the gate-path repair) and 9f25d33 (plan 19-02, the batched admission). `tools/check.py` changed only in those two commits; no gate edit since the 19-02 admission (`git diff` of `tools/check.py` and `fixtures/original-sum.json` against 9f25d33 is empty).

### 6. Bench verdict and what the interrupt bench figures are

The hot-loop bench of plan 19-10 failed its pre-registered Rule 1: surface workload B over A 1.377 against the 1.15 limit, outside the A/A noise (1.013); that failure is the cause of the move of CPU-04 and the decrementer to Phase 20. It is stated here as measured and was not re-run or re-judged. The `int_isr` figures (2.178 ns per instruction, 0.867 times `int_ee0`) are measurements of the hand-assembled storm loop that stands in for the compiled ISR guest. The compiled guest is probed in this phase (PROBE-01, within the cut) and is not run until Phase 21 if and when it lands; the figures bound delivery cost of the hand-assembled loop only and are not a measurement of that guest.

### 7. Requirement state at the close (move branch)

CPU-02 and CPU-03 are Partial (the SRR0 and SRR1 and 0x500 halves are evidenced in Phase 19; DEC forms and the 0x900 entry are Phase 20). CPU-04 is Pending in Phase 20 and its checkbox is open; the completion tooling of 19-11, 19-12 and this plan did not mark it complete and no restoring edit was needed. CPU-05 stays Pending: its non-DEC half (boundary, EE-enable, rfi and one-instruction partitions, bounded storm) is evidenced by stage 19s, its DEC-deadline cut is Phase 20. API-02 is finished by stage 19l in both lanes.

### 8. Claims

Phase 19 proves, as rule-following against a manual-derived oracle and not as hardware behavior: hand-assembled delivery semantics (external vector 0x500 before the next fetch, EE gate, SRR0 and SRR1 contents, entry and rfi masks, level re-entry, sticky other faults, zero entry cost) checked by independent literals; split invariance of delivery for cuts at the VI-boundary-reaching instruction, the EE-enabling mtmsr and the rfi, with a one-instruction partition, seeded random partitions, a wrong-split control and the bounded storm; and the lifecycle and allocation contract: one `intr_reset` serving reset and every successful load, failed and refused operations leaving the interrupt hash, SI hash, registers and RAM identical, pads kept, no allocation after create, five-profile allocation-failure coverage under the normal lane and actual ASan and UBSan, and a seeded interrupt-state fuzz (200 episodes, 40 calls each, fixed seed) with non-vacuity gates and a violation control.

It does not prove: any device raising a line (the only source is a private test line), PI registers, an interrupt inspector, a running ISR guest, any libogc or retail software claim, hardware accuracy, or a decrementer. The fuzz and lifecycle cases exercise no decrementer field beyond asserting the reserved slots stay zero. Entry cost zero is a project rule, not a measurement.

Project-defined and hardware-unverified items, as labeled by `--labels`: delivery latency and entry cost zero; the vector base at the cached RAM alias; refusal of the MSR bits PR, POW, SE, BE, IP, ILE and LE at mtmsr and of a refused SRR1 bit at rfi; raw storage of SRR1; reserved-bit masking; the zero MSR reset value; the model clock of 3 ticks per retired instruction and 12 ticks per time-base unit; the capability sums; the test-line seam; and the rule that a call that exhausts its budget delivers at the first fetch of the next call. The decrementer-related labels (write not cancelling a latched request, refused sign-bit write, reset value all ones, anchor before the writing instruction) are recorded for Phase 20 and unexercised here. The architecture facts (MSR bit numbers, entry copy and clear lists, rfi restore list, vector offsets, SRR0 as next instruction, EE gating, priority, external request not cancelled by entry) come from two 750-family manuals, not the console processor.

dec_decision: move 2026-12-02
