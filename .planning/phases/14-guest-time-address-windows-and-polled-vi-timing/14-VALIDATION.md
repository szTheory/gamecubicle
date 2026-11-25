---
phase: "14"
slug: "guest-time-address-windows-and-polled-vi-timing"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-11-24"
---

# Phase 14 — Validation Strategy

> Per-phase validation contract. Full detail: `14-RESEARCH.md` § Validation Architecture.

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | CTest + C native executables printing strict JSON inventories; Python controls; canonical orchestrator `tools/check.py` |
| **Config file** | `CMakeLists.txt`; `workflow.test_command` in `.planning/config.json` |
| **Quick run command** | `cmake --build build && ctest --test-dir build -R '^(time_mmio_api|allocation_api|forms_api|homebrew_api|native_api|surface_api|compiled_api)$' --output-on-failure` |
| **Full suite command** | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |
| **Estimated runtime** | quick about 8 s; full about 20 s (both lanes) |

## Sampling Rate

- **After every task commit:** quick run (warnings-as-errors build first)
- **After every plan wave:** `ctest --test-dir build --output-on-failure`
- **Before `/gsd-verify-work`:** both canonical lanes green and normalized receipts compared with the pre-phase baseline
- **Max feedback latency:** 60 seconds
- Documented deviation from CONTEXT [Verification] (as in Phase 13): canonical runs also occur before the first behavior change (baseline) and at the enrollment task, because equivalence and enrollment need them; cheap checks always run first.

## Per-Task Verification Map

Filled by the planner with real task IDs (requirements TIME-01..03, MMIO-01..02, VI-01..02 each with an automated command and stated failing direction).

## Wave 0 Requirements

- [ ] Baseline capture at HEAD (normalized canonical receipts, benchmark numbers) before behavior changes
- [ ] `tests/time_mmio_api.c` and its single batched enrollment (CMake, `tools/check.py`, `tools/package_check.py`, then `python3 tools/check.py --admit` with the diff reviewed)
- [ ] `tools/time_reference.py` independent derivation with `--check` and `--self-test`
- [ ] Private test seam compiled only into the allocation-test variant (TBL wrap, VI invariants)
- [ ] Docs: profile docs, qualification limits, header comments

## Manual-Only Verifications

All phase behaviors have automated verification. Hardware accuracy of the time model and VI edge behavior is out of scope and labeled project-defined.

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 60s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
