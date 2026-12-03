# Phase 21 bench and cost pre-registration

Written by plan 21-01 on 2026-12-03, before any Phase 21 workload, test, fixture or tool that it measures exists (the check is by command: this file's first commit contains no `tests/irq_unit_api.c`, `tools/build_irq.py`, `tools/irq_mutants.py` or `fixtures/irq/`). Decisions D-13 and D-14. A later sitting reports against these numbers and never edits them; a change is a dated amendment paragraph at the end of the file, written before the data it concerns.

Host for every number below, `uname -sm`: `Darwin arm64`. Local evidence from one host, not hardware cycles. Every run was headless under `nice -n 10`; the one-minute load average was read just before each run (`uptime`, coarse resolution) and is recorded because the machine had other work running.

## Frozen inputs

| Item | Value |
|---|---|
| Plan start revision | `2e68a2d` (the interrupt substrate of Phases 19 and 20; `src/` and `include/` equal it at this plan) |
| Frozen verdict tool | `tools/bench_verdict.py`, last changed in commit `f7f8bcf`, sha256 `a7f794196b59480ac2efd1caade12bce2af897e83856d4a509ff10f924036970` at plan start; `git diff --quiet 2e68a2d -- tools/bench_verdict.py` exits 0 |
| Verdict rules and noise bound | rules 1 to 5 and the noise bound 1.10 exactly as in `19-BASELINE.md` and `20-BENCH.md`; none is moved by this phase |
| A-side baseline revision | `783b47cb9993fdd755d23b0e6269b851381b9f32` (the tool refuses any other A side) |
| Retired-work equality | the tool's check that side A and side B retire the same work per sample for the three legacy workloads stays as it is |

Code observation (newly read at this plan, not a measurement): in `tools/bench_verdict.py`, `parse` keeps every workload name it finds under `results` (rows with a usable `min_ns` and `retired_per_sample`), and `judge` reads only `surface`, `store_loop`, `si_guest`, `int_ee0` and `int_isr` by name. A further row on side B is therefore accepted and ignored by the verdict. Whether `tools/bench.py` can emit it without editing the verdict tool is settled by plan 21-07. If it cannot, no edit is made to `tools/bench_verdict.py`: the close record then states that the per-fetch device-line derivation with EE set and a nonzero PI mask stays unmeasured by the frozen verdict, and raw pooled minima are reported.

## Workload int_guest (candidate side only, non-gating)

- What runs: the admitted compiled ISR guest (`fixtures/irq/`) on profile `homebrew-int-1`, with the v0.6 literal pad tape applied as the guest test applies it, advanced for the whole 19-field window of 51,351,300 retired instructions per sample (the window of `python3 -I tools/irq_reference.py --guest-counters`). It runs in the normal binary: the private test-line seam is not linked, so every entry is raised by the device lines.
- It is reported as an extra row on side B of the invocation files. It is not a rule of the frozen verdict and does not gate the phase; the outcome is stated in the close record either way.
- Comparison row: `int_ee0` of the same tree and the same sitting (the compiled v0.6 guest with EE never set).

## Procedure

At least 6 interleaved invocations of 15 samples each (`aa1, c1, ..., aa6, c6`, an A/A invocation then a candidate invocation), under `nice -n 10`, headless, load read before each invocation, host described with `uname -sm` only. The A/A control runs in the same sitting. Pooled minima over the invocations are the figures. A sitting whose A/A ratio of minima for `surface`, `store_loop` or `si_guest` exceeds 1.10 is invalid and is repeated; no bound is judged from it.

## Bound (registered now)

The `int_guest` per-retired-instruction pooled minimum is at most 1.5 times the same-tree `int_ee0` per-retired-instruction pooled minimum.

- Noise rule: the sitting must be valid under the A/A rule above; the A/A spread of the sitting is quoted beside the result. A ratio inside the A/A spread of the bound is reported as inconclusive and is not rounded in either direction.
- Outcome stated either way: pass, fail or inconclusive is written in the close record with the raw pooled minima. A fail is a finding about the per-fetch device derivation, not a reason to move any frozen threshold.
- Exact entry check: after each sample the taken external-entry counter read through `gc_read_interrupt_state` equals the oracle's `ext_entries` for the same window (19 for the 19-field window) and the taken decrementer counter equals the oracle's `dec_entries` for the full window (0). These are device-raised entries; the count of any test-line entry is never used. A drift aborts the sample, as the `int_isr` exact check does.

## Cost budget

Start-of-phase warm baseline, newly executed in this plan on the tree at the plan's own commits (oracle amendments only, no `src/`, `include/` or CMake change): `python3 tools/check.py --build-dir build` and `python3 tools/check.py --build-dir build-sanitizers --sanitizers`, interleaved normal then sanitizer, `nice -n 10`. The timing keys are the lane receipt's `timings.total_seconds`, `timings.native_controls_seconds` and `timings.package_seconds` (`build/check-report.json` and `build-sanitizers/check-report.json`).

| Round | Lane | Load (1 min) | total_seconds | native_controls_seconds | package_seconds | Reading |
|---|---|---|---|---|---|---|
| 1 | normal | 6.74 | 69.12 | 47.10 | 10.02 | cold (the native controls stage ran 38 to 42 s longer than in later rounds; a mutant campaign cache miss is the likely cause and is not isolated) |
| 1 | sanitizer | 6.23 | 70.25 | 57.94 | 0.01 | cold (same reading) |
| 2 | normal | 5.96 | 30.33 | 5.60 | 12.17 | warm |
| 2 | sanitizer | 7.13 | 34.38 | 19.49 | 0.01 | warm |
| 3 | normal | 9.00 | 34.21 | 6.18 | 13.46 | warm |
| 3 | sanitizer | 10.50 | 37.32 | 21.65 | 0.01 | warm |
| 4 | normal | 10.59 | 27.39 | 4.69 | 10.84 | warm |
| 4 | sanitizer | 9.07 | 33.63 | 19.86 | 0.01 | warm |

Three warm rounds per lane were taken (rounds 2 to 4); round 1 is reported as cold and is not used for a warm minimum. Warm minimum per lane at the start of the phase (the lowest total_seconds of the three warm rounds): normal 27.39 s (round 4), sanitizer 33.63 s (round 4). The load was between 6 and 10.6, so these are upper bounds on quiet cost, as in `19-BASELINE.md`.

For context only: the Phase 19 post-repair baseline (`19-BASELINE.md`) read 17.57 s (normal) and 16.36 s (sanitizer) warm. Phases 19 and 20 added stages and campaign work since, so the start-of-phase minima above are the reference of this phase; the figures differ by about 1.6 times (normal) and 2.1 times (sanitizer).

Registered literals (each is the start-of-phase warm minimum times the stated factor, rounded up to 0.01 s):

- (a) Warm bound: the final warm minimum of each lane is at most 1.35 times its start-of-phase warm minimum.
- (b) Cold budget: the first run after a build-file (`CMakeLists.txt`) or new-test edit is at most 3 times the start-of-phase warm minimum of the same lane.
- (c) Mutant campaign: the cold run (empty campaign cache) and the warm run (cache hit) are both reported; the `tools/check.py` hook timeout of 900 seconds is the only hard cap, and the registered target for the cold campaign is at most 450 seconds.

```
warm_bound_normal_seconds: 36.98
warm_bound_sanitizer_seconds: 45.41
cold_budget_normal_seconds: 82.17
cold_budget_sanitizer_seconds: 100.89
campaign_cold_target_seconds: 450
```

The observed first-round cold runs (69.12 s and 70.25 s) are inside these cold budgets. They were not caused by a build-file edit, so they are an observation about cache misses, not a measurement of the budgeted cold case.

## Reading rule

Cold rounds are labeled cold and never enter a warm minimum. A `CMakeLists.txt` edit forces the next lane run cold, and a new test file enrolled in CMake does too; that run is the cold figure of the budget (b). Scope is one host and local evidence, not hardware cycles. A number reported against this file names the receipt timing key it comes from. Warm figures are minima over at least three rounds per lane with the load of each round recorded.

## Results

None yet. Plan 21-07 appends the sitting for the `int_guest` bound and plan 21-08 appends the final lane minima against the literals above, each below a dated heading, without editing anything above.

### Sitting for the int_guest bound (plan 21-07, 2026-12-03)

Host `uname -sm`: `Darwin arm64`. Local evidence from one host, not hardware cycles. The workload is the admitted ISR guest on `homebrew-int-1`, 51,351,300 retired instructions per sample, v0.6 pad tape applied between calls, run in the normal binary (no private seam); its driver-side check after every sample requires the taken external count to equal the oracle's `ext_entries` (19) and the taken decrementer count to equal `dec_entries` (0). The frozen verdict tool is byte-for-byte the registered one (sha256 `a7f794196b59480ac2efd1caade12bce2af897e83856d4a509ff10f924036970`, `git diff --quiet 2e68a2d -- tools/bench_verdict.py` exits 0).

Procedure as registered: `nice -n 10 python3 -I tools/bench.py --rev 783b47cb9993fdd755d23b0e6269b851381b9f32 --rev 783b47cb9993fdd755d23b0e6269b851381b9f32 --rounds 1 --samples 15 --json-out build/bench-21-07-s2-aa<k>.json` and the candidate form with `--rev 783b47cb9993fdd755d23b0e6269b851381b9f32 --tree .`, six pairs interleaved (aa1, c1, ..., aa6, c6). The raw JSON files stay in the build directory (`build/bench-21-07-s2-*.json`, not committed).

Sitting 1 (files `build/bench-21-07-s1-*.json`) was invalid and is not judged: the A/A ratio of `surface` was 1.121 against the noise bound 1.10 (store_loop 1.013, si_guest 0.977; the verdict tool exited 4, `invalid-noise`, load 6.7 to 7.6). Its pooled `int_guest` over `int_ee0` ratio (1.49) is quoted for completeness only and is not used for any decision. The sitting was repeated as the registration requires; sitting 2 is the one recorded below.

Load (one-minute figure read just before each invocation, coarse resolution): 7.31 (aa1), 7.29 (c1, aa2), 7.11 (c2), 7.10 (aa3, c3), 6.85 (aa4, c4), 6.70 (aa5, c5), 6.96 (aa6, c6); the machine had other work running, so these are upper bounds on quiet cost.

```
rounds: 6
samples_per_round: 15
aa_spread: 0.076
entry_check: all samples equal
int_guest_ns_per_retired: 3.439
int_ee0_ns_per_retired: 2.575
int_guest_decision: within_bound
```

Reading. `aa_spread` is the largest absolute deviation from 1.000 of the pooled A/A ratios of minima (surface 0.965, store_loop 0.924, si_guest 1.021); the sitting is valid. `entry_check` is the driver's per-sample check described above: every one of the 16 samples per invocation (one untimed warm-up and 15 timed) of the six candidate invocations passed, since a mismatch ends the invocation with exit 3 and `BENCH_DRIFT int_guest`, and no invocation failed. The decision line is computed from the two figures above and the registered bound (`int_guest` at most 1.5 times `int_ee0`): the pooled ratio is 1.336, and the A/A spread of this sitting places the bound edge at between 1.386 and 1.614, so the ratio is outside the spread of the bound and the outcome is conclusive. The per-invocation ratios of the invocation minima ranged 1.31 to 1.49 (1.38, 1.49, 1.43, 1.31, 1.35, 1.40), which is wider than the A/A spread; the pooled minimum is the registered figure and the per-invocation range is quoted so that the margin to the bound is not overstated. Pooled minima per sample: `int_guest` 176582875 ns, `int_ee0` 674916 ns.

Frozen verdict over the same six pairs, unchanged (the extra row is ignored): rule1 surface B/A 1.000, rule2 store_loop B/A 1.092, rule3 si_guest B/A 1.003, rule4 `int_ee0` 1.121 times `si_guest`, rule5 `int_isr` 0.826 times `int_ee0`, noise valid.

```
BENCH_VERDICT rule1=pass rule2=pass rule3=pass rule4=pass rule5=pass noise=valid decision=proceed
```

Scope: one host, warm minima at the recorded load, local regression evidence and not hardware cycles; each invocation builds fresh trees, so the first sample of an invocation is the untimed warm-up. The result is a measurement of the per-fetch device-line derivation of the real guest with EE set and a nonzero PI mask against the same tree's EE-never-set guest. It moves no frozen threshold.

### Cost results (plan 21-07, 2026-12-03)

Host `uname -sm`: `Darwin arm64`. Local evidence from one host, not hardware cycles; headless, `nice -n 10`, tree at the plan's own commits (`src/` and `include/` equal `2e68a2d`; only tools, tests, fixtures and planning files changed). Numbers are the lane receipt key `timings.total_seconds` (`build/check-report.json`, `build-sanitizers/check-report.json`); the wall time of the same run is within 0.1 s of it. One-minute load average read just before each run (`uptime`, coarse resolution); the machine had other work running, so the figures are upper bounds on quiet cost, and the load fell from about 8 to about 3 during the sitting.

Warm rounds, interleaved normal then sanitizer (`python3 tools/check.py --build-dir build`, then `python3 tools/check.py --build-dir build-sanitizers --sanitizers`):

| Round | Lane | Load (1 min) | total_seconds | native_controls_seconds | package_seconds | Reading |
|---|---|---|---|---|---|---|
| 1 | normal | 5.70 | 38.30 | 6.34 | 16.29 | first run after tool edits, not used for the warm minimum |
| 1 | sanitizer | 8.13 | 77.18 | 61.78 | 0.01 | cold (the native controls stage ran about 44 s longer than later rounds: the mutant campaign cache of this build directory was empty after the tool edits); not used |
| 2 | normal | 6.76 | 32.64 | 5.84 | 13.57 | warm |
| 2 | sanitizer | 6.72 | 30.50 | 17.67 | 0.01 | warm |
| 3 | normal | 6.64 | 30.89 | 5.43 | 12.94 | warm |
| 3 | sanitizer | 5.58 | 29.63 | 17.32 | 0.01 | warm |
| 4 | normal | 5.29 | 30.96 | 5.42 | 12.92 | warm |
| 4 | sanitizer | 4.60 | 29.20 | 16.95 | 0.01 | warm |

Warm minima are taken over the three warm rounds 2 to 4 of each lane, as the start-of-phase minima were.

Cold runs: the budget (b) case, the first run after a build-file edit. A comment-only line was appended to `CMakeLists.txt` in the working tree, each lane was run once in its existing build directory, and the file was restored from a copy afterwards (`git diff --quiet HEAD -- CMakeLists.txt` exits 0 after every cold sitting). The edit forces a reconfigure; the native controls stage then ran about 70 s (normal) and 66 s (sanitizer) longer than in warm rounds, which is consistent with the mutant campaigns rerunning from an empty cache (not isolated further).

| Sitting | Lane | Load (1 min) | total_seconds | native_controls_seconds | package_seconds | Reading |
|---|---|---|---|---|---|---|
| cold 1 | normal | 4.99 | 99.99 | 74.62 | 12.82 | cold, the budgeted figure |
| cold 1 | sanitizer | 4.13 | 95.70 | 83.51 | 0.01 | cold, the budgeted figure |
| cold 2 (repeat, same method) | normal | 3.91 | 97.13 | 72.83 | 12.41 | cold, quoted for repeatability only |
| cold 2 (repeat, same method) | sanitizer | 2.89 | 96.03 | 84.09 | 0.01 | cold, quoted for repeatability only |

The budgeted cold figure of each lane is its first measurement (cold 1); the repeat is quoted for repeatability and replaces nothing. The campaign cold figure is the 31.45 s of `21-MUTANTS.md` (warm 0.0002 s, a cache hit; the hook cap of 900 s is the only hard cap).

```
warm_min_normal_seconds: 30.89
warm_min_sanitizer_seconds: 29.20
cold_normal_seconds: 99.99
cold_sanitizer_seconds: 95.70
campaign_cold_seconds: 31.45
warm_bound_normal_check: pass
warm_bound_sanitizer_check: pass
cold_budget_normal_check: fail
cold_budget_sanitizer_check: pass
campaign_cold_target_check: pass
```

Reading. The warm bounds hold in both lanes (normal 30.89 s against 36.98 s, sanitizer 29.20 s against 45.41 s). The cold budget of the sanitizer lane holds (95.70 s against 100.89 s, 5.19 s under; the repeat 96.03 s). The cold budget of the normal lane is MISSED: 99.99 s against 82.17 s, over by 17.82 s (the repeat read 97.13 s, over by 14.96 s). The miss is reproduced and is not a load effect (the load was lower in the repeat). The registered budget, the literals and the frozen files are not changed to make it pass; the miss is reported for an owner decision. The budget text defined the cold case as at most 3 times the start-of-phase warm minimum of the same lane; the start-of-phase normal minimum (27.39 s) was a low single round, and the same lane's warm minimum now reads 30.89 s, 1.13 times it (inside the 1.35 times warm bound). The observed cause of the cold excess is the native controls stage (74.62 s and 72.83 s against 5.4 s warm), which reruns the mutant campaigns after the build-file edit; this is an observation, not an isolated cause. The first sanitizer lane run with the campaign cold (106.11 s) and the normal lane first run (69.71 s) reported by `21-MUTANTS.md` were not build-file edits and are not the budgeted case.

Scope: one host, minima over three warm rounds at the recorded load, local evidence and not hardware cycles or a hosted estimate. Plan 21-08 owns the final minima of the phase.

### Final lane minima (plan 21-08, 2026-12-03)

Host `uname -sm`: `Darwin arm64`. Local evidence from one host, not hardware cycles. Lane receipts after stage 21d landed, tree at the plan's own commits (`src/` equals `2e68a2d`; `include/` differs by comments only). Warm rounds, load read just before each run:

| Lane | Load (1 min) | total_seconds | Reading |
|---|---|---|---|
| normal | 4.72 | about 32 (wall, integer seconds) | warm, the 21d landing run |
| normal | 11.90 | 33.48 | warm, the close-record run |
| sanitizer | 8.70 | 31.60 | warm, the close-record run |

The first sanitizer run after the comment-only header edit read 126 s of wall time and is cold (the header change invalidates the compiled inputs and the campaign cache digest); it is not a warm figure and not the budgeted build-file-edit case.

Against the registered literals: warm bound normal 36.98 s (final warm minimum about 32 s to 33.48 s, holds) and sanitizer 45.41 s (31.60 s, holds). The registered cold normal-lane budget of 82.17 s stays missed as recorded by plan 21-07 (99.99 s and 97.13 s) and is unchanged; no budget or frozen file was edited. Both lanes are loaded-host figures and upper bounds on quiet cost.

## Owner disposition (2026-12-03)

The owner waived the normal-lane cold budget miss (99.99 s and 97.13 s against the registered 82.17 s). The registered literal is left unedited. Basis: the budget was derived from an atypically fast 27.39 s start-of-phase warm round; the measured cost is warm about 32 s and cold about 97 to 100 s. No gate depends on the cold figure.

The owner also confirmed the narrowed Phase 21 success criterion 1 (SI delivery is exercised by controls and mutants, the guest never writes SICOMCSR) and the Goal sentence was aligned to it.
