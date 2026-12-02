---
phase: "17"
slug: "vi-clocked-polling-host-pad-api-and-lifecycle"
status: validated
nyquist_compliant: true
wave_0_complete: true
created: "2026-12-01"
---

# Phase 17 — Validation Strategy

> Full detail: Validation Architecture in 17-RESEARCH.md.

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | CTest C executable `pad_api` (13 enrolled cases, exit-42 controls), Python oracle `tools/si_reference.py`, canonical gate `tools/check.py` (frozen) |
| **Quick run command** | `cmake --build build && ctest --test-dir build -R 'pad_api\|si_api\|si_transfer_api\|time_mmio_api\|video_api\|allocation_api' -j4 --output-on-failure` and `python3 -I tools/si_reference.py --check tests/pad_api.c` (after the marker lands) |
| **Full suite command** | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |

## Sampling Rate

- After every task commit: targeted ctest and `si_reference.py --self-test` when the oracle changes
- After every wave: one normal canonical lane (stage 17 is landed only by the final task)
- Phase close: both lanes green three times each plus one serial run; cost vs baseline minima (+8 s bound checked in Phase 18)

## Requirement-to-Check Map

| Requirement | Check |
|-------------|-------|
| POLL-01 | `poll_schedule_nominal`, `poll_schedule_reprogrammed`, `poll_short_field_clamp` vs oracle closed form; one-boundary-per-call static assertion intact |
| POLL-02 | `poll_sampling_rule` (set before/at/after poll tick; TSTART samples at store; no other reader) |
| POLL-03 | `poll_split_invariance` (budgets 1, 17, 4096, seeded randomized containing set ticks, nominal and reprogrammed), `poll_wrong_split` and `--wrong-split` exit-42 |
| PAD-01 | `pad_set_contract`, `pad_set_refusals`, `pad_port_isolation` |
| PAD-02 | `pad_output_motor`, `pad_output_refusals` |
| PAD-03 | `pad_lifecycle`, `pad_alloc_counts`; SI state-hash equality in every refusal case |
| ORACLE-02 (ordering) | model plan git-order check before any poll code (closes in Phase 18) |

## Wave 0 Requirements

- [x] oracle model for poll schedule and results (`tools/si_reference.py`), conflict rows in docs
- [x] `tests/pad_api_draft.c` (renamed to `tests/pad_api.c` only in the final task, commit `aba1528`), CMake target without `add_test` until then

## Manual-Only Verifications

All phase behaviors have automated verification.

## Validation Sign-Off

- [x] All tasks have automated verify or Wave 0 dependencies
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** validated 2026-12-02 (17-06). Every requirement row above is covered by an enrolled `pad_api` case or the model-order check, and both canonical lanes run all thirteen cases, both exit-42 controls and the oracle check. The ORACLE-02 ordering row is checked at this close (model commit before the first src commit) and the canonical campaign stays in Phase 18.

## Stage pin

expected_stages_phase17_close: ["16a", "16b", "17"]

The Phase 17 close compares every close receipt's si_stages_landed with this pin, because a deleted marker can drop a stage silently (LESSONS Phase 16, WR-02 deferred to the Phase 18 admission).

## Phase close

Measured 2026-12-02 (local), headless, run one after another by one script, with nothing else of mine running. The host carried other work (one-minute load 13 to 24, higher than the 10 to 18 of the Phase 16 close), so the numbers are noisy. Receipts are copied to the gitignored `build-phase17/close-<n>-{normal,sanitizers}.json` (rounds 1 to 3, `-j4`) and `close-serial-normal.json`, `close-serial-sanitizers.json` (`GC_CTEST_SERIAL=1`, `ctest_jobs` 1). Every run exited 0 with receipt `status: passed` and the expected `sanitizers` flag. Landing commit: `aba152861bc3620e7b08c8edeb35a06cefc124f3`; no file under `src`, `include`, `tests`, `tools`, `fixtures`, `CMakeLists.txt`, `docs` or `README.md` changed after the first close receipt was written.

hosted CI unavailable; -j bound measured locally only

| Run | Lane | Jobs | total_seconds | native_controls_seconds | package_seconds | Load before (1 5 15 min) | Load after |
|-----|------|------|---------------|-------------------------|-----------------|--------------------------|------------|
| round 1 | normal | 4 | 19.82 | 5.54 | 7.53 | 13.60 13.87 13.60 | 14.89 14.13 13.70 |
| round 1 | sanitizer | 4 | 15.61 | 9.69 | 0.01 | 14.89 14.13 13.70 | 16.06 14.44 13.82 |
| round 2 | normal | 4 | 13.87 | 3.94 | 5.94 | 16.06 14.44 13.82 | 18.30 15.04 14.04 |
| round 2 | sanitizer | 4 | 14.76 | 10.72 | 0.01 | 18.30 15.04 14.04 | 19.22 15.39 14.19 |
| round 3 | normal | 4 | 23.24 | 5.25 | 9.72 | 19.22 15.39 14.19 | 20.08 15.88 14.39 |
| round 3 | sanitizer | 4 | 14.97 | 10.13 | 0.01 | 20.08 15.88 14.39 | 19.85 16.03 14.47 |
| serial | normal | 1 | 26.48 | 11.11 | 11.42 | 19.85 16.03 14.47 | 20.40 16.51 14.69 |
| serial | sanitizer | 1 | 44.17 | 38.19 | 0.01 | 20.40 16.51 14.69 | 23.82 17.80 15.24 |

close_normal_min_total_seconds: 13.87
close_sanitizer_min_total_seconds: 14.76

(Both are truncated to two decimals from the receipts' 13.8778 and 14.7645, never rounded up.)

| Lane | Baseline minimum (16-BASELINE.md) | Close minimum (3 rounds) | Delta | Bound (baseline + 8 s) |
|------|-----------------------------------|--------------------------|-------|------------------------|
| normal | 18.48 s | 13.87 s | -4.61 s | 26.48 s |
| sanitizer | 21.70 s | 14.76 s | -6.94 s | 29.70 s |

- The milestone bound (baseline plus 8 s) is checked in Phase 18 as the minimum of at least five interleaved runs; this is a three-round local check, and both minima are below the bounds. Round spread was 9.4 s (normal) and 1.2 s (sanitizer).
- The serial runs are the fallback configuration, not the gated one. Serial normal (26.4865 s) is just above the baseline plus 8 s of 26.48 s; serial sanitizer (44.18 s, `native_controls_seconds` 38.19 s) is well above its 29.70 s bound, against a Phase 16 serial sanitizer value of 31.87 s (25.71 s native controls) and with one-minute load 20 to 24 against 12 to 13 then. The new `pad_api` case accounts for about 3 s of that under sanitizers (2.8 to 3.5 s in three runs) and the rest is unattributed host load. No CMake `TIMEOUT` fired. Recorded as an open measurement for Phase 18, as in Phase 16.
- `pad_api` TIMEOUT: three sanitizer runs of 3.466, 3.249 and 2.766 s at load 13 give 14 s (max(10, ceil(4 x 3.466))); the runs inside the lanes passed under it.

**Pinned against landed stages.** The pin `expected_stages_phase17_close: ["16a", "16b", "17"]` is above and unchanged. Every one of the eight close receipts lists `si_stages_landed` equal to it, with `si_inventories` `{"si_api": 6, "si_transfer_api": 6, "pad_api": 13}` and an oracle check of `tests/pad_api.c` with more than 60 tags (T-17-26).
