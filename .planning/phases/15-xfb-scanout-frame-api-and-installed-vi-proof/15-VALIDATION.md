---
phase: "15"
slug: xfb-scanout-frame-api-and-installed-vi-proof
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-11-25"
---

# Phase 15 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution. Source: the Validation Architecture section of [15-RESEARCH.md](15-RESEARCH.md).

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | CTest plus C executables printing strict JSON inventories; Python stdlib references; canonical `tools/check.py` |
| **Config file** | `CMakeLists.txt`, `.planning/config.json` `workflow.test_command` |
| **Quick run command** | `cmake --build build --target video_api && ./build/video_api` |
| **Full suite command** | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |
| **Estimated runtime** | under 60 seconds locally (native cost budget: at most +8 s over the pre-phase baseline) |

---

## Sampling Rate

- **After every task commit:** warnings-as-errors build, `./build/video_api` (or the touched executable) and `python3 -I tools/video_reference.py --check tests/video_api.c`
- **After every plan wave:** both canonical lanes (normal and ASan/UBSan)
- **Before `/gsd-verify-work`:** full suite green with normalized reports equal to the pre-phase baseline except the declared deltas (capabilities, case counts, archive digest, new symbols)
- **Max feedback latency:** 60 seconds

---

## Per-Task Verification Map

Filled by the planner per task; requirement-level map from research:

| Requirement | Behavior | Test Type | Automated Command | File Exists | Status |
|-------------|----------|-----------|-------------------|-------------|--------|
| VI-03 | latch geometry, blank matrix, page-offset rule, extents, timing, late write | native | `./build/video_api` cases `video_geometry`, `video_blank_matrix`, `video_poff_rule`, `video_extent_edges`, `video_latch_timing` | ❌ W0 | ⬜ pending |
| VI-03, PKG-02 | write-stream fuzz with non-vacuity gates | native (ASan lane) | case `video_stream_fuzz` | ❌ W0 | ⬜ pending |
| FRAME-01 | validation order, refusals, poison-fill postconditions, lifecycle | native | cases `video_arg_order`, `video_lifecycle` | ❌ W0 | ⬜ pending |
| FRAME-02 | capabilities 7719/1543/7, refusal on other profiles, layout asserts | native | case `video_layout_caps` | ❌ W0 | ⬜ pending |
| GUEST-01 | admitted guest source, recipe, product, forms, offline generation | script | `python3 tools/build_vi.py --check --build-dir build` and `--self-test` | ❌ W0 | ⬜ pending |
| GUEST-02 | eight fields byte-exact vs oracle; wrong-buffer, wrong-byte, late-write controls | native | cases `video_guest_oracle`, `video_controls` | ❌ W0 | ⬜ pending |
| GUEST-02 | independent derivation of every tag | script | `python3 -I tools/video_reference.py --check tests/video_api.c` and `--self-test` | ❌ W0 | ⬜ pending |
| PKG-02 | split invariance across budgets 1, 17, 4096 | native | case `video_split_invariance` | ❌ W0 | ⬜ pending |
| PKG-02 | latch-buffer allocation failure, no leak, failed replacement keeps frame | private variant | `./build/allocation_api` cases `alloc_ex_constructor`, `alloc_ex_lifecycle` (existing names, extended) | ✅ | ⬜ pending |
| PKG-01 | installed/relocated VI route and controls | package | `python3 tools/package_check.py --build-dir build` (inside the canonical run) | ❌ W0 | ⬜ pending |
| PKG-03 | docs state exact limits and LibFuturo gaps | script | `python3 tools/check.py` docs headings check | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/video_api.c`, `tools/video_reference.py`, `tools/build_vi.py`, `fixtures/vi/*` (source and `oracle.json` authored before any run), a baseline build directory, pinned-archive verification
- [ ] No new framework and no new dependency

---

## Manual-Only Verifications

All phase behaviors have automated verification. The idle-host benchmark re-measurement is local, non-gating evidence recorded with host load.

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 60 s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
