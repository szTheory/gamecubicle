---
phase: "13"
slug: "seams-benchmark-and-measured-forms"
status: validated
nyquist_compliant: true
wave_0_complete: true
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
| **Quick run command** | `cmake --build build && ctest --test-dir build -R '^(native_api\|homebrew_api\|allocation_api\|compiled_api\|surface_api\|harness_controls)$' --output-on-failure --no-tests=error` |
| **Full suite command** | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |
| **Estimated runtime** | quick about 6 s; full about 35 s normal plus sanitizer lane |

---

## Sampling Rate

- **After every task commit:** Run the quick command (warnings-as-errors build first)
- **After every plan wave:** `ctest --test-dir build --output-on-failure` (about 16 s); the orchestrator's post-wave
  gate additionally runs `workflow.test_command` (both canonical lanes). Every wave of this phase ends with that
  command passing: forms_api joins CTest in 13-04 Task 1 and is enrolled in `tools/check.py` (one batched edit plus
  `--admit`) in 13-04 Task 3, the final task of wave 4, so no wave boundary falls between the two. Inside 13-04,
  between those two commits, no step runs the canonical command.
- **Before `/gsd-verify-work`:** Both canonical commands green; normalized `check-report.json` compared to the pre-refactor baseline
- **Max feedback latency:** 60 seconds
- **Documented over-30-second exception:** the canonical normal command (about 34.5 s locally) plus the
  sanitizer lane, run in 13-01 Task 1 (pre-seam baseline at BASE_REV), 13-01 Task 3 (post-seam comparison),
  13-04 Task 3 (after the forms_api enrollment) and 13-05 Task 2 (phase close), and the throwaway
  differential/mutation runs of 13-01 Task 3, exceed 30 s by design. They are baseline, equivalence, enrollment and
  phase-close evidence, not per-task feedback. Every other per-task check (quick ctest set, self-tests, `--check`,
  structural greps, reference check) stays under 30 s.
- **Documented deviation from CONTEXT [Verification]:** CONTEXT says the canonical normal and sanitizer gates run at
  phase close. This phase also runs them in 13-01 Task 1 (the pre-seam baseline SEAM-01 equivalence is measured
  against; it cannot be captured after the seam), 13-01 Task 3 (the equivalence proof) and 13-04 Task 3 (proving
  wave 4 ends passing after enrollment); the orchestrator's post-wave gate also runs `workflow.test_command` after
  every wave. Cheap-first still holds: the warnings-as-errors build and quick native cases run before each long run.

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 13-01-01 | 13-01 | 1 | SEAM-02 | T-13-02, T-13-03, T-13-04 | not a gate; drift and identity refusals; baseline captured before the seam | tool run + self-test controls + canonical baseline (both lanes) | `python3 -I tools/bench.py --self-test` output has `BENCH_SELFTEST_PASS cases=6`; `--tree . --rounds 1` table has `A surface` and `A store_loop` rows; baseline files and passed baseline reports under `build-phase13-baseline/` | ✅ created | ✅ green |
| 13-01-02 | 13-01 | 1 | SEAM-01 | T-13-01 | no behavior change; bounds checked before pointer formation | quick suite + structural | quick run with `ctest -N` count 6; GC_PROFILE_HOMEBREW match count 1; seam commit diff = `src/machine.c` only; `nm -gU` symbol diff empty | ✅ existing | ✅ green |
| 13-01-03 | 13-01 | 1 | SEAM-01, SEAM-02 | T-13-01, T-13-02 | byte-identical evidence; suite has teeth | differential + mutation probes + canonical + A/B bench | `cmp` differential outputs (normal + ASan); 3 `MUTATION_DETECTED`; both canonical gates; normalized report equality | ✅ throwaway, gitignored | ✅ green |
| 13-02-01 | 13-02 | 2 | SEAM-03 | T-13-05..T-13-11, T-13-15, T-13-SC-02 | fail-closed verify-then-extract from one byte buffer; each refusal has its own marker | offline self-test (throwaway key) | `python3 -I tools/producer.py --self-test` prints 42 `PRODUCER_CASE <name> <marker>` lines and `PRODUCER_SELFTEST_PASS cases=42` (22 at plan close; 42 after the review fixes) | ✅ created | ✅ green |
| 13-02-02 | 13-02 | 2 | SEAM-03 | T-13-13 | counting rule and cut bounds frozen before any probe; link failure yields a report | offline self-test | `python3 -I tools/probe_vi.py --self-test`; frozen `CUT_SEMANTIC_MAX`/`CUT_TOTAL_MAX`; `--check` on an empty root fails | ✅ created | ✅ green |
| 13-02-03 | 13-02 | 2 | SEAM-03 | T-13-08, T-13-09, T-13-11, T-13-22 | verified fetch into the producer cache outside repo, never committed; at most two attempts per acquisition run | network tool + verify, or BLOCKED record | `python3 -I tools/producer.py verify --archive ...` or complete 13-BLOCKED.md; `git status --ignored --untracked-files=all` has no archive | ✅ created | ✅ green (acquisition succeeded on attempt 1 of 2; BLOCKED terminal state not entered) |
| 13-03-01 | 13-03 | 3 | SEAM-03 | T-13-12, T-13-23, T-13-SC-03 | barrier-bearing deciding draft; report path-free; initial probe committed first; `--check` claim matches the `elf_linked` state | offline check + replay | `--check`, `--rebuild --archive ...`, `--self-test` outputs carry `PROBE_CHECK_PASS`, `PROBE_REBUILD_PASS`, `PROBE_SELFTEST_PASS`; `forms_verified_by` is `check` when linked, `rebuild` when not; report fields incl. both counts | ✅ created | ✅ green |
| 13-03-02 | 13-03 | 3 | FORM-02 | T-13-14, T-13-23 | honest gate outcome bound to report and deciding-source digests, consistent with the verdict; deciding choices disclosed | document check | one `**Outcome:**`, `**Deciding variant:**`, `**Implement:**`, `**Margin:**` and `**Time-base readings:**` line (verdict with and without the TB read, checked against the report); `## Exceptions to SC4`, `## Deciding choices`, `## Outcome rationale`; digests match; margin equals bounds minus final counts; outcome-vs-verdict check; ROADMAP/REQUIREMENTS edited only for scanout-moved | ✅ created | ✅ green |
| 13-04-01 | 13-04 | 4 | FORM-01 | T-13-16 | first probed form end to end; synthetic refuses; TB words refused; expected values re-derivable | native executable + reference check | `ctest --test-dir build -R '^forms_api$'`; `./build/forms_api --wrong-result` exits 42 with `EXPECTED_FORMS_WRONG_RESULT`; `python3 -I tools/forms_reference.py --check tests/forms_api.c` | ✅ created | ✅ green |
| 13-04-02 | 13-04 | 4 | FORM-01 | T-13-16, T-13-17 | memory edges fault before commit; ASan/UBSan clean | native + sanitizer | `ctest -N` count 7 then normal run; `build-sanitizers` forms_api; always-present cases in the inventory; reference check | ✅ created | ✅ green |
| 13-04-03 | 13-04 | 4 | FORM-01 | T-13-17, T-13-18, T-13-19, T-13-20 | refusal variants preserve faulting-instruction state; no C UB; forms evidence mandatory in gate; admission diff source_sha256 only; wave 4 ends passing | native + sanitizer + admission diff + both canonical gates | forms_api normal (`ctest -N` count 7) + sanitizer; `forms_nonmemory_refusals` present; reference check; FORMS_REQUIRED equals executed names; `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` with status passed and forms_cases | ✅ existing harness | ✅ green |
| 13-05-01 | 13-05 | 5 | FORM-01 | T-13-21 | forms and policies documented; no local paths | docs check | `check.docs()`; forms_api and TIME-02 named; every Implement-line mnemonic named in docs/homebrew-profile.md | ✅ existing | ✅ green |
| 13-05-02 | 13-05 | 5 | FORM-01, SEAM-01 | T-13-21 | phase closes green; seam equivalence still holds; lessons recorded | both canonical gates + normalized comparison + structural | `workflow.test_command` with status passed; normalized report equality vs baseline; LESSONS.md Phase 13 section; `nyquist_compliant: true` | ✅ existing | ✅ green |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky. All thirteen rows are green at phase close; the evidence behind each is listed under "Evidence at phase close".*

---

## Wave 0 Requirements

- [x] Baseline capture at HEAD (normalized canonical report, benchmark numbers) before the refactor lands
- [x] `tools/bench_advance.c` and `tools/bench.py`
- [x] `tools/producer.py` (with throwaway-key self-test and per-case markers), `tools/probe_vi.py` (frozen counting rule and cut bounds)
- [x] `fixtures/vi-probe/*` from the pinned producer, or `13-BLOCKED.md` as the BLOCKED terminal record (the fixtures exist; `13-BLOCKED.md` was never written)
- [x] Throwaway differential harness and mutation-probe recipe (scratch, not retained; the gitignored baseline directory holds the harness sources and logs)
- [x] `tests/forms_api.c` with `tools/forms_reference.py` (committed ISA derivation), `CMakeLists.txt` enrollment, then one batched `tools/check.py` edit followed by `python3 tools/check.py --admit`
- [x] Docs: `docs/homebrew-profile.md` measured forms, `docs/qualification.md` benchmark note; `.planning/LESSONS.md` Phase 13 lessons

---

## Manual-Only Verifications

All phase behaviors have automated verification. Producer download availability is an external
capability: if unreachable, SEAM-03 stays open and is reported, never marked passed.

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 60s (observed full canonical gates: normal 9.3 s, sanitizer 8.2 s)
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** validated 2026-11-24 from the local evidence below. No hosted CI run and no
physical hardware exist for this phase; nothing here establishes hardware accuracy.

---

## Evidence at phase close

Re-observed in 13-05 (executed 2026-11-24, this working tree at the commit of the docs task):

| Evidence | Observed result |
|----------|-----------------|
| `python3 tools/check.py --build-dir build` | exit 0, receipt status `passed`, `forms_cases` 12, nine CTest tests, total 9.3 s |
| `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | exit 0, receipt status `passed`, `forms_cases` 12, nine CTest tests, total 8.2 s |
| Normalized receipts vs `build-phase13-baseline/` (drop `timings`, `forms_cases`, `package.archive_sha256`) | equal in both lanes; the only differing top-level keys are `forms_cases`, `timings` and (normal lane) `package.archive_sha256` |
| `GC_PROFILE_HOMEBREW` occurrences in `src/machine.c` | 1 |
| `include/gamecubicle/gamecubicle.h` vs BASE_REV | unchanged |
| Public symbols of the normal archive vs the baseline list | equal (16) |
| Differential outputs (`cmp` base vs seam, normal and ASan/UBSan) | byte-identical (1,012,416 lines) |
| `tools/bench.py --self-test`; `tools/bench.py --tree . --rounds 1` | `BENCH_SELFTEST_PASS cases=6`; table with `A surface` and `A store_loop` rows (single 9-sample round, informational) |
| `tools/producer.py --self-test`; `tools/probe_vi.py --self-test`; `tools/probe_vi.py --check` | `PRODUCER_SELFTEST_PASS cases=42`; `PROBE_SELFTEST_PASS cases=13`; `PROBE_CHECK_PASS` (within-cut, 9 semantic, 12 total) |
| `tools/forms_reference.py --check tests/forms_api.c`; `--self-test` | `FORMS_REF_PASS vectors=224 tags=651`; `FORMS_REF_SELFTEST_PASS cases=4 known_answers=13` |
| `check.docs()` and the Implement-line mnemonic check over `docs/homebrew-profile.md` | pass; all twelve mnemonics present |

Recorded by the earlier plan summaries and not repeated here: the five detected mutation
probes of 13-01 (the log shows five `MUTATION_DETECTED` lines), the 13-04 mutation probes (all
44 mutants of the other forms and their family gating detected, and 6 of 7 for `lhz`, the
seventh being an equivalent mutant), the 259,415-word comparison of the probe tool's interpreter-set port with
the pre-seam interpreter, the dated A/B benchmark record, and the single network acquisition
of the pinned producer (attempt 1 of 2). `tools/probe_vi.py --rebuild` was not re-run in 13-05.

Limits: local, one macOS arm64 host; no hosted CI; the benchmark is non-gating and not a
hardware or speed claim; the forms are the measured subset for the probed draft guest, with
project-defined policies and no hardware observation; the time-base words are refused-and-pinned
only, with value semantics owned by Phase 14 TIME-02.
