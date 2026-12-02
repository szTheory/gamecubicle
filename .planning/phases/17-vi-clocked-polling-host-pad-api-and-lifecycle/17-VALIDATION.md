---
phase: "17"
slug: "vi-clocked-polling-host-pad-api-and-lifecycle"
status: draft
nyquist_compliant: false
wave_0_complete: false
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

- [ ] oracle model for poll schedule and results (`tools/si_reference.py`), conflict rows in docs
- [ ] `tests/pad_api_draft.c` (renamed to `tests/pad_api.c` only in the final task), CMake target without `add_test` until then

## Manual-Only Verifications

All phase behaviors have automated verification.

## Validation Sign-Off

- [ ] All tasks have automated verify or Wave 0 dependencies
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending

## Stage pin

expected_stages_phase17_close: ["16a", "16b", "17"]

The Phase 17 close compares every close receipt's si_stages_landed with this pin, because a deleted marker can drop a stage silently (LESSONS Phase 16, WR-02 deferred to the Phase 18 admission).
