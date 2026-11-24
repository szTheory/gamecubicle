---
phase: "13"
slug: "seams-benchmark-and-measured-forms"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-11-23"
---

# Phase 13 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution. Full detail:
> `13-RESEARCH.md` § Validation Architecture.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | CTest + C native executables printing strict JSON inventories; Python `unittest` controls; canonical orchestrator `tools/check.py` |
| **Config file** | `CMakeLists.txt`; `workflow.test_command` in `.planning/config.json` |
| **Quick run command** | `cmake --build build && ctest --test-dir build -R '^(native_api\|allocation_api\|compiled_api\|surface_api\|harness_controls)$' --output-on-failure` |
| **Full suite command** | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |
| **Estimated runtime** | quick about 6 s; full about 35 s normal plus sanitizer lane |

---

## Sampling Rate

- **After every task commit:** Run the quick command (warnings-as-errors build first)
- **After every plan wave:** `ctest --test-dir build --output-on-failure` (about 16 s)
- **Before `/gsd-verify-work`:** Both canonical commands green; normalized `check-report.json` compared to the pre-refactor baseline
- **Max feedback latency:** 60 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 13-XX-XX | TBD by planner | TBD | SEAM-01 | — | no behavior change; bounds checked before pointer formation | existing inventories + differential + mutation probes | quick run; `python3 tools/check.py --build-dir build`; `test "$(grep -c GC_PROFILE_HOMEBREW src/machine.c)" = 1` | ✅ existing / ❌ W0 differential | ⬜ pending |
| 13-XX-XX | TBD | TBD | SEAM-02 | — | not a gate; workload drift detected | tool run + control | `python3 tools/bench.py --tree .`; corrupted fixture exits nonzero | ❌ W0 | ⬜ pending |
| 13-XX-XX | TBD | TBD | SEAM-03 | T: supply chain, tar traversal, TOCTOU | verified fetch, isolated, never committed | tool + offline check | `python3 tools/producer.py verify`; `python3 tools/probe_vi.py --check` | ❌ W0 | ⬜ pending |
| 13-XX-XX | TBD | TBD | FORM-01 | — | unsupported variants refuse with state unchanged | native executable | `ctest --test-dir build -R forms_api --output-on-failure`; `forms_api --wrong-result` exits 42 | ❌ W0 | ⬜ pending |
| 13-XX-XX | TBD | TBD | FORM-02 | — | honest recorded gate outcome | document check | `grep -c '^\*\*Outcome:\*\*' 13-GATE-DECISION.md` equals 1; probe-report digest matches | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] Baseline capture at HEAD (normalized canonical report, benchmark numbers) before the refactor lands
- [ ] `tools/bench_advance.c` and `tools/bench.py`
- [ ] `tools/producer.py` (with throwaway-key self-test), `tools/probe_vi.py`, `fixtures/vi-probe/*`
- [ ] Throwaway differential harness and mutation-probe recipe (scratch, not retained)
- [ ] `tests/forms_api.c` and one batched `CMakeLists.txt`/`tools/check.py` edit followed by `python3 tools/check.py --admit`
- [ ] Docs: `docs/homebrew-profile.md` measured forms, `docs/qualification.md` benchmark note

---

## Manual-Only Verifications

All phase behaviors have automated verification. Producer download availability is an external
capability: if unreachable, SEAM-03 stays open and is reported, never marked passed.

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 60s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
