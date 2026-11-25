---
phase: "15"
slug: xfb-scanout-frame-api-and-installed-vi-proof
status: complete
nyquist_compliant: true
wave_0_complete: true
created: "2026-11-25"
signed_off: "2026-11-25"
---

# Phase 15 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution. Source: the Validation Architecture section of [15-RESEARCH.md](15-RESEARCH.md). Signed off in plan 15-06 from evidence observed in this phase only.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | CTest plus C executables printing strict JSON inventories; Python stdlib references; canonical `tools/check.py` |
| **Config file** | `CMakeLists.txt`, `.planning/config.json` `workflow.test_command` |
| **Quick run command** | `cmake --build build --target video_api && ./build/video_api` |
| **Full suite command** | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |
| **Estimated runtime** | under 60 seconds locally (native cost budget: at most +8 s over the pre-phase baseline) |
| **Observed runtime at close** | normal lane 16.2 to 18.4 s, sanitizer lane 20.6 to 22.9 s (six runs each, see Phase-close gates) |

---

## Sampling Rate

- **After every task commit:** warnings-as-errors build, `./build/video_api` (or the touched executable) and `python3 -I tools/video_reference.py --check tests/video_api.c`
- **After every plan wave:** both canonical lanes (normal and ASan/UBSan)
- **Before `/gsd-verify-work`:** full suite green with normalized reports equal to the pre-phase baseline except the declared deltas (capabilities, case counts, archive digest, new symbols)
- **Max feedback latency:** 60 seconds

---

## Per-Task Verification Map

Each row is green only on evidence observed in this phase: the case or script ran in both canonical lanes at phase close (12 passing runs, `video_cases` 12 in every report) and, where named, directly in plan 15-06.

| Requirement | Behavior | Test Type | Plan / task | Automated Command | File Exists | Status |
|-------------|----------|-----------|-------------|-------------------|-------------|--------|
| VI-03 | latch geometry, blank matrix, page-offset rule, extents, timing, late write | native | 15-01 T1; 15-02 T3, T4 | `./build/video_api` cases `video_geometry`, `video_blank_matrix`, `video_poff_rule`, `video_extent_edges`, `video_latch_timing` | ✅ | ✅ green |
| VI-03, PKG-02 | write-stream fuzz with non-vacuity gates | native (ASan lane) | 15-04 T1 (and its strengthening) | case `video_stream_fuzz` (48 programs, 308 latches, each latch against the program's own store timeline) | ✅ | ✅ green |
| FRAME-01 | validation order, refusals, poison-fill postconditions, lifecycle | native | 15-01 T2; 15-02 T2 | cases `video_arg_order`, `video_lifecycle` | ✅ | ✅ green |
| FRAME-02 | capabilities 7719/1543/7, refusal on other profiles, layout asserts; public wording | native, script | 15-01 T2, T3; 15-05 T2; 15-06 T1 | case `video_layout_caps`; `check.docs()` and `check.docs_controls()` (14 controls) | ✅ | ✅ green |
| GUEST-01 | admitted guest source, recipe, product, forms, offline generation | script | 15-03 T1, T2b | `python3 tools/build_vi.py --check --build-dir build` (VI_PROOF_PASS, zero producer invocations) and `--self-test` (VI_SELFTEST_PASS cases=25) | ✅ | ✅ green |
| GUEST-02 | eight fields byte-exact vs oracle; wrong-buffer, wrong-byte, late-write controls | native | 15-03 T3 | cases `video_guest_oracle` (2,457,600 bytes), `video_controls` (three exit-42 modes) | ✅ | ✅ green |
| GUEST-02 | independent derivation of every tag | script | 15-02 T1; 15-03 T3; 15-04 T1 | `python3 -I tools/video_reference.py --check tests/video_api.c` (VID_REF_PASS vectors=84 tags=223) and `--self-test` (cases=8, known answers=25) | ✅ | ✅ green |
| PKG-02 | split invariance across budgets 1, 17, 4096 | native | 15-03 T3; 15-05 T3 (bounded budget-1 schedule) | case `video_split_invariance` | ✅ | ✅ green |
| PKG-02 | latch-buffer allocation failure, no leak, failed replacement keeps frame | private variant | 15-01 T2 | `./build/allocation_api` cases `alloc_ex_constructor`, `alloc_ex_lifecycle` (existing names, extended; eight cases unchanged) | ✅ | ✅ green |
| PKG-01 | installed/relocated VI route and controls | package | 15-05 T1, T3 | `python3 tools/check.py --build-dir build` package stage: `vi_output` {fields 8, bytes 2,457,600, fnv1a64 83d3f1f296c72325}, consumer_builds 2, 49 evidence names | ✅ | ✅ green |
| PKG-02 | cost: lane time within +8 s of the pre-phase minima and under 60 s | script | 15-04 T2; 15-05 T3; 15-06 T2 | minima of repeated runs, see Phase-close gates | ✅ | ✅ green (minima; see caveats) |
| PKG-03 | docs state exact limits and LibFuturo gaps | script | 15-05 T2; 15-06 T1 | `python3 tools/check.py` docs headings and phrase checks; the Task 1 grep gates (dated 2026-11-25 note, GRAY8, YUYV, rumble, six phrases, capability 7719, host-path and sibling-locator greps) | ✅ | ✅ green |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Phase-close gates (plan 15-06 Task 2)

| Gate | Observed | Result |
|------|----------|--------|
| Both canonical lanes | 12 of 12 runs exited 0 (six per lane), status `passed`, `video_cases` 12 | pass |
| Final normalized comparison | the plan's script prints True against the pre-phase baseline for both lanes, on run 3 (the plan's reference run) and on run 6 (the last run); declared deltas only: timings, `video_cases`, `video_reference`, `vi_product_sha256`, package digests, `vi_output`, `vi.elf`, the ten `vi` evidence names | pass |
| Exported symbols | pre-phase symbol list plus exactly `gc_query_video` and `gc_read_video` (20 symbols, 18 before) | pass |
| Cost, normal lane | minimum total over six runs 16.17 s against a baseline minimum of 11.38 s: +4.79 s; under 60 s | within the +8 s bound |
| Cost, sanitizer lane | the first set of three gave 22.92, 21.81 and 22.90 s (minimum 21.81 s, +8.31 s over the baseline minimum of 13.50 s: above the bound); one bounded repeat set gave 20.65, 21.96 and 22.71 s; minimum over six 20.65 s: +7.14 s; under 60 s | within the +8 s bound only after the repeat set |
| Frozen tools, legacy tests, fixtures, CI workflow | every listed file equals the phase base revision, no untracked file, except one line of `tests/surface_controls.py` (see exception below) | pass with one documented exception |

**Cost caveats (recorded, not argued away).** The close runs saw a one-minute load of 4.7 to 8.7 (five-minute 7.6 to 8.1); the baseline runs of plan 15-01 saw 10.3 to 13.4 (fifteen-minute about 9.7), so both sides of the comparison are loaded-host figures at different loads and the margin is partly host noise. The 15-05 paired interleaved series (same load on both sides) put the sanitizer delta at +5.0 to +12.0 s with a median of +7.1 s, so the sanitizer lane sits at the +8 s boundary and is not comfortably inside it. The minima comparison is the plan's rule; it is not a load-independent bound and not a hosted estimate. The two unapplied levers (fuzz programs 48 to 36, shadowed budget-1 programs 8 to 4) stayed unapplied: each changes the non-vacuity classes of `video_stream_fuzz`, its tagged counters and documents, and needs the planted-mutant batch re-run, and the plan's rule did not call for a lever once the repeat-set minimum was inside the bound.

**Frozen-file exception.** The plan's frozen-file command exits 1 as written: `tests/surface_controls.py` differs from the base revision by one added line, `"vi_output": {"fields": 8, "bytes": 2457600, "fnv1a64": check.expected_vi_digest()}` in its hand-built package receipt (commit `ede3600`, plan 15-05 deviation 1). The package receipt gained the required key `vi_output`, so without that line the `surface_controls` case fails; the alternative of making the key optional needs an edit of the admitted `tools/check.py`, which this phase may not admit twice. The command with that file removed from the list exits 0. The plan listed the file as frozen although the receipt key change forced the edit; this is recorded as a deviation and in LESSONS.

---

## Wave 0 Requirements

- [x] `tests/video_api.c`, `tools/video_reference.py`, `tools/build_vi.py`, `fixtures/vi/*` (source and `oracle.json` authored before any run: oracle commit `530db92` precedes the admitted product `9a414b2` and the first guest case `45921be`), a baseline build directory (kept outside version control), pinned-archive verification (the probe and the byte-identical replay of plan 15-03)
- [x] No new framework and no new dependency

---

## Manual-Only Verifications

All phase behaviors have automated verification. The idle-host benchmark re-measurement is local, non-gating evidence recorded with host load: the host was shared and loaded (one-minute load 5 to 14) during every measurement, so no idle-host figure exists; `tools/bench.py` does not run a `homebrew-vi-1` machine, and 15-BENCHMARK.md records the A/A noise floor and the loaded-host caveat.

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 60 s (full suite 16 to 23 s per lane on the loaded host)
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** signed off 2026-11-25 from observed evidence. Open items stated above: the sanitizer-lane cost passes the plan's minima rule only after the repeat set and with a load caveat, and one frozen-file line (`tests/surface_controls.py`) differs from the base revision for a documented reason. The latch, register rules, API and installed route remain project-defined and hardware-unverified; nothing here is a hardware, GX, color, timing-accuracy or LibFuturo-adoption claim.
