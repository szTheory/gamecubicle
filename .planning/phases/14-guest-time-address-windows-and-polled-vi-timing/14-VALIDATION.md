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
| **Quick run command** | plans 14-01..14-04: `cmake --build build --target time_mmio_api && ./build/time_mmio_api` (exact case-set JSON check) plus `ctest --test-dir build -R '^(forms_api|native_api|homebrew_api|allocation_api|surface_api)$' --output-on-failure`; from 14-05 Task 3: `cmake --build build && ctest --test-dir build -R '^(time_mmio_api|allocation_api|forms_api|homebrew_api|native_api|surface_api|compiled_api)$' --output-on-failure` |
| **Full suite command** | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |
| **Estimated runtime** | quick about 8 s; full about 20 s (both lanes) |

## Sampling Rate

- **After every task commit:** quick run (warnings-as-errors build first)
- **After every plan wave:** `ctest --test-dir build --output-on-failure`
- **Before `/gsd-verify-work`:** both canonical lanes green and normalized receipts compared with the pre-phase baseline
- **Max feedback latency:** 60 seconds
- Documented deviation from CONTEXT [Verification] (as in Phase 13): canonical runs also occur before the first behavior change (baseline, 14-01 Task 1) and in the last task of every plan (plan-boundary equivalence and, in 14-05, enrollment), because equivalence and enrollment need them; cheap checks always run first. These canonical runs, the 14-03 differential/benchmark and the 14-04 mutation runs are the only over-30-second checks.
- Known red window: from the 14-05 Task 1 commit (allocation_api gains four cases and tools/check.py its allocation-half edits, so the admitted `source_sha256` no longer matches) to the 14-05 Task 3 admission refresh; the enrollment edits are split by concern across 14-05 Tasks 1-3 (allocation, documentation, inventory) with one admission after the last; no canonical run occurs inside the window (Tasks 1-2 call the edited check.py functions directly), and every plan boundary is green.
- Frozen- and admission-bound-file gates compare BASE_REV with the working tree (`git diff --quiet "$B" -- <files>` plus an empty `git status --porcelain -- <files>`), so an uncommitted edit fails before the task commit.

## Per-Task Verification Map

Six strictly sequential plans (waves 1-6). Until plan 14-05 Task 3 enrolls it, `time_mmio_api` is built by
both canonical lanes (and instrumented in the sanitizer lane) but is not a CTest test, so per-task checks run
the executable directly: `cmake --build build --target time_mmio_api && ./build/time_mmio_api` with an
exact-case-set JSON check. Each plan's `<fails_when>` lines state the failing direction of every command.

| Task ID | Plan | Wave | Requirement | Threat Ref | Test Type | Automated Command (summary) | File Exists | Status |
|---------|------|------|-------------|------------|-----------|-----------------------------|-------------|--------|
| 14-01-T1 | 01 | 1 | TIME-01, TIME-02, TIME-03 | T-14-01, T-14-02 | baseline + component | baseline files/status/16 symbols; `./build/time_mmio_api` = {time_guest_time}; `ctest -N` = 9, target + sanitizer lines, no CTest registration | W0 (created) | pending |
| 14-01-T2 | 01 | 1 | TIME-01, MMIO-02 | T-14-01, T-14-03, T-14-04 | component | case set {time_profile_caps, time_options_contract, time_guest_time}; no homebrew-id equality compare in src/machine.c | yes | pending |
| 14-01-T3 | 01 | 1 | TIME-02 | T-14-02, T-14-05 | component + canonical | six-case set + `--wrong-result` exit 42 with exact marker; existing tests/tools byte-identical to BASE_REV and 5 existing tests pass; both canonical lanes, ASan time_mmio_api, normalized reports (allocation 4), symbols = baseline + 2 | yes | pending |
| 14-02-T1 | 02 | 2 | MMIO-01, VI-01 | T-14-06, T-14-07 | component | eight-case set; RAM fast-path lines (2/2/1/1) and gc_read_memory body unchanged vs BASE_REV | yes | pending |
| 14-02-T2 | 02 | 2 | MMIO-01 | T-14-06, T-14-09, T-14-10 | component | ten-case set; fetch fast test, hit-path read expression and single step() call site unchanged, fetch_slow miss helper present; 5 existing tests pass | yes | pending |
| 14-02-T3 | 02 | 2 | VI-01, MMIO-01 | T-14-07, T-14-08 | component + record + canonical | eleven-case set; 14-VI-SOURCES.md with retrieval date, both URLs, exactly 34 offset rows each with its tier word in the last cell, VTR/HTR0/VTO/VTE/DPV/DPH/DI0 rows two-source, conflict log; both canonical lanes, ASan time_mmio_api, normalized reports | W0 (record created) | pending |
| 14-03-T1 | 03 | 3 | VI-02 | T-14-11, T-14-12 | component | twelve-case set incl. DPV poll 20,597 (last call budget min(4096, N - retired)) and DPV advancing with DCR ENB = 0 at reset; one step() call site; static assertion and clamp present | yes | pending |
| 14-03-T2 | 03 | 3 | VI-02, TIME-02 | T-14-11, T-14-13 | component | fifteen-case set incl. INT poll 10,299 by the same exact-count method, mid-field VTR latch (wrap 16,185,312), live DI0 compare (61,776) and the computed 800-call bound (worst 786); normal-build runtime < 10 s | yes | pending |
| 14-03-T3 | 03 | 3 | VI-02 (flat/synthetic unchanged) | T-14-12, T-14-14 | differential + benchmark + canonical | BASE_REV vs HEAD differential identical (normal, ASan), mutant.out (scratch archive copy with flat windows=1) differs; 14-BENCHMARK.md with Verdict and store_loop ratio <= 1.20; both canonical lanes, normalized reports | W0 (created) | pending |
| 14-04-T1 | 04 | 4 | VI-01, VI-02, TIME-02 | T-14-15, T-14-16 | static derivation | `python3 -I tools/time_reference.py --check tests/time_mmio_api.c` = one TIME_REF_PASS line (per-frame DPV model, wrap vectors); no subprocess/ctypes/os import; fifteen-case set | W0 (created) | pending |
| 14-04-T2 | 04 | 4 | VI-01, VI-02, MMIO-01 | T-14-15, T-14-17 | static + component | `--self-test` = TIME_REF_SELFTEST_PASS cases=4; tagged hex literal present; final sixteen-case set; reference still passes | yes | pending |
| 14-04-T3 | 04 | 4 | TIME-02, MMIO-01, VI-02 | T-14-17, T-14-18 | mutation + canonical | fifteen named mutants each logged once as detected (at most one justified equivalent); both canonical lanes, ASan sixteen cases, normalized reports | W0 (created) | pending |
| 14-05-T1 | 05 | 5 | TIME-01, TIME-02, VI-02 | T-14-19, T-14-23 | component (private variant) | allocation_api eight-case set; no gc_test_ symbol in the normal archive or header; both seam symbols in the private archive; `ALLOCATION_REQUIRED` = 8 names and direct `validate_private_build(Path("build"))` passes (known red window: no canonical run) | yes | pending |
| 14-05-T2 | 05 | 5 | TIME-03, VI-01, VI-02 | T-14-22 | static docs | eight headings, TIME-03 phrases, `arbitrary`, the timing-register list, the ENB = 0 free-running-beam sentence and anchors in docs/homebrew-vi-profile.md; no local path; direct `check.docs()` and `check.docs_controls()` = 10 | W0 (created) | pending |
| 14-05-T3 | 05 | 5 | all seven | T-14-20, T-14-21 | enrollment + canonical | `ctest -N` = 10; exact CTEST/TIME/ALLOCATION sets and marker; admission diff only source_sha256 = sha256(tools/check.py); both canonical lanes with time_cases 16, allocation_cases 8, time_reference self_test_cases 4, normalized reports | yes | pending |
| 14-06-T1 | 06 | 6 | TIME-03, MMIO-01, MMIO-02 | T-14-24, T-14-25, T-14-26 | static docs + reference | check.docs(); homebrew-vi-1 pointers, time_mmio_api and 7687 in qualification, stale sentence gone, no host-identifying paths, no `/tmp/` in the two docs, README `/tmp/` count held at its 3 install examples; FORMS_REF_PASS vectors=224 tags=651 and working-tree diff hunks confined to comments | yes | pending |
| 14-06-T2 | 06 | 6 | all seven (close) | T-14-24, T-14-25 | canonical + closeout | both canonical lanes, final normalized comparison (allocation 8, time 16), symbols = baseline + 2, frozen/admission-bound/Phase 15 files unchanged in the working tree (diff + porcelain), LESSONS section, validation sign-off | yes | pending |

Requirement coverage: TIME-01 (14-01, 14-05), TIME-02 (14-01, 14-03, 14-04, 14-05), TIME-03 (14-01 header,
14-05 doc and phrase check, 14-06), MMIO-01 (14-02, 14-04, 14-06), MMIO-02 (14-01, 14-05, 14-06), VI-01 (14-02,
14-04, 14-05), VI-02 (14-03, 14-04, 14-05).

## Wave 0 Requirements

- [ ] Baseline capture at HEAD (normalized canonical receipts, symbols, benchmark numbers) before behavior changes (14-01-T1)
- [ ] `tests/time_mmio_api.c` (14-01..14-04) and its enrollment in one plan (tools/check.py allocation half 14-05-T1, documentation half 14-05-T2, CMake `add_test`, inventory half and `tools/package_check.py` 14-05-T3, then one `python3 tools/check.py --admit` with the diff reviewed) (14-05-T1..T3)
- [ ] VI-01 second-source record `14-VI-SOURCES.md` (14-02-T3)
- [ ] `tools/time_reference.py` independent derivation with `--check` and `--self-test` (14-04-T1/T2)
- [ ] Private test seam compiled only into the allocation-test variant (TBL wrap, VI invariants) (14-05-T1)
- [ ] Docs: header comments (14-01), `docs/homebrew-vi-profile.md` (14-05-T2), profile docs and qualification limits (14-06-T1)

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
