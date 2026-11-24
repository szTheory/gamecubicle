---
phase: 13-seams-benchmark-and-measured-forms
plan: "01"
subsystem: interpreter-core
tags: [portable-c, interpreter-seam, benchmark, differential-equivalence, mutation-probes]

requires:
  - phase: 12-compiled-surface-tracer
    provides: admitted surface fixture, canonical gate and installed/relocated package evidence the seam is measured against
provides:
  - tools/bench_advance.c and tools/bench.py local manual A/B benchmark (surface and store_loop workloads)
  - mem_read32/mem_write32 internal accessors (RAM fast path, separate non-inlined slow path) and one homebrew_family predicate in src/machine.c
  - pre-seam baseline evidence under gitignored build-phase13-baseline/ (BASE_REV, two canonical reports, public symbols, bench-head, differential, mutations)
  - 13-BENCHMARK.md dated A/B record and a non-gating benchmark note in docs/qualification.md
affects: [13-02, 13-04, 13-05, 14-time-and-mmio, 15-vi-scanout]

# Actuals (#2632): chars/4 over the committed diff of this plan's code and docs (tools, src, docs, 13-BENCHMARK.md)
actuals:
  tokens: 8900
  tasks: 3
  commits: 3
plan_head_before: 65adcc1c6a5cbbe1dcf5b49f9a5eedc2463e3a41
plan_head_after: 31dc742c201f53ada09f98a8d48b127d14f5bb77

tech-stack:
  added: []
  patterns:
    - "Guest data access goes through internal accessors with an aligned-RAM fast path and a non-inlined slow path that Phase 14 extends with window decode"
    - "One profile-family predicate (profile != synthetic) replaces per-site profile comparisons"
    - "Throwaway differential harness plus archive-copy mutation probes as the equivalence oracle for a no-behavior-change refactor"

key-files:
  created:
    - tools/bench_advance.c
    - tools/bench.py
    - .planning/phases/13-seams-benchmark-and-measured-forms/13-BENCHMARK.md
  modified:
    - src/machine.c
    - docs/qualification.md

key-decisions:
  - "Seam is internal static code only; instruction fetch and the gc_read_memory inspector stay direct so inspectors never execute guest reads"
  - "gc_query_profile is unchanged because it holds no homebrew-profile comparison (it selects the name with a synthetic ternary); the CONTEXT predicate-site list over-counts it"
  - "Benchmark lives outside CMake, CTest, tools/check.py and CI; exit is nonzero only for harness failure or workload drift"
  - "Baseline canonical reports are captured at the benchmark commit (BASE_REV) before the seam, because equivalence cannot be measured against a later capture"

patterns-established:
  - "A/B benchmark compares two source trees built with identical flags outside the repo, interleaved A,B,A,B, within one invocation only"
  - "Normalized canonical report equality drops timings, forms_cases and package.archive_sha256 and nothing else"

requirements-completed: [SEAM-01, SEAM-02]

coverage:
  - id: D1
    description: "Local manual benchmark (public-API driver plus builder) reporting min/median of at least 9 samples for surface and store_loop with reset untimed, drift guards and negative controls"
    requirement: SEAM-02
    verification:
      - kind: other
        ref: "python3 -I tools/bench.py --self-test prints BENCH_SELFTEST_PASS cases=4"
        status: pass
      - kind: other
        ref: "python3 -I tools/bench.py --tree . --rounds 1 table has A surface and A store_loop rows, no BENCH_FAIL"
        status: pass
      - kind: other
        ref: "no 'bench' match in tools/check.py, CMakeLists.txt, .github/workflows/check.yml"
        status: pass
    human_judgment: false
  - id: D2
    description: "No-behavior-change interpreter seam: accessors plus one family predicate, GC_PROFILE_HOMEBREW occurs once, seam commit touches only src/machine.c, public symbols equal"
    requirement: SEAM-01
    verification:
      - kind: integration
        ref: "ctest -R native_api|homebrew_api|allocation_api|compiled_api|surface_api|harness_controls (6 tests, all passed)"
        status: pass
      - kind: other
        ref: "git diff --name-only BASE_REV 4a6a424 equals src/machine.c; nm -gU symbol diff empty; grep count of GC_PROFILE_HOMEBREW is 1"
        status: pass
    human_judgment: false
  - id: D3
    description: "Equivalence evidence: byte-identical differential output (normal and ASan/UBSan, 1,012,416 lines), five detected mutation probes, both canonical gates passed with normalized reports equal to the pre-seam baseline"
    requirement: SEAM-01
    verification:
      - kind: integration
        ref: "cmp base.out seam.out and base-asan.out seam-asan.out; mutations.log has 5 MUTATION_DETECTED"
        status: pass
      - kind: integration
        ref: "python3 tools/check.py --build-dir build and --build-dir build-sanitizers --sanitizers: status passed; normalized reports equal baseline"
        status: pass
    human_judgment: false
  - id: D4
    description: "Dated A/B baseline record and benchmark note, free of local paths, with check.docs() passing"
    requirement: SEAM-02
    verification:
      - kind: other
        ref: "path grep over 13-BENCHMARK.md and docs/qualification.md empty; check.docs() passes"
        status: pass
    human_judgment: false

duration: 13min
completed: 2026-11-23
status: complete
---

# Phase 13 Plan 01: Seams and local benchmark Summary

**Portable-C interpreter seam (aligned-RAM fast-path accessors, separate non-inlined slow path, one profile-family predicate) proven behavior-identical by byte-identical differential output, five detected mutations and equal canonical reports, plus a local non-gating A/B benchmark with a dated baseline.**

## Performance

- **Duration:** 13 min
- **Started:** 2026-11-24T02:38:33Z
- **Completed:** 2026-11-24T02:51:08Z (benchmark and seam work; metadata commit follows)
- **Tasks:** 3
- **Files modified:** 5 committed (3 created, 2 modified); throwaway evidence is gitignored

## Accomplishments

- **SEAM-02:** `tools/bench_advance.c` (public API only, guarded host clock, `surface` and `store_loop` workloads, drift guard exits 3) and `tools/bench.py` (identical-flag builds of one or two trees outside the repo, interleaved rounds, min/median, `--self-test` with four negative controls). It is not referenced by CMake, CTest, `tools/check.py` or CI and never fails for slowdown.
- **SEAM-01:** `src/machine.c` now routes every guest data load/store (word `lwz`/`stw`/`stwu` and `lwzx`) through `mem_read32`/`mem_write32`; `GC_PROFILE_HOMEBREW` appears exactly once (the constructor assignment). Seam commit touches only `src/machine.c`; public symbols equal the baseline; `mapped()` still precedes pointer formation.
- **Equivalence:** differential output is byte-identical between the pre-seam tree and the seam tree in normal and ASan/UBSan builds (1,012,416 lines each); both canonical gates passed and the normalized reports equal the pre-seam baseline (only `package.archive_sha256` differs, as the plan predicts); all five mutation probes were detected.
- **Baseline:** pre-seam evidence captured under gitignored `build-phase13-baseline/` for plans 13-04 and 13-05 (BASE_REV `07aea5f74894a0993fd8eba28843904a7884e842`).

## Task Commits

1. **Task 1: Benchmark tool end-to-end at HEAD and baseline capture (SEAM-02, tracer)** - `07aea5f` (feat)
2. **Task 2: Seam commit touching only src/machine.c (SEAM-01)** - `4a6a424` (refactor)
3. **Task 3: Equivalence evidence, A/B benchmark and benchmark note (SEAM-01, SEAM-02)** - `31dc742` (docs)

**Plan metadata:** the `docs(13-01)` completion commit follows this file.

Tracer gate (auto mode): after Task 1 the tracer `<verify>` commands were re-run end to end and passed before any expansion task ran (benchmark self-test and run, baseline files and passed reports, no gate/CI reference).

## Files Created/Modified

- `tools/bench_advance.c` - public-API driver: cap-plus-one fixture read, Apple `CLOCK_MONOTONIC_RAW` / POSIX `CLOCK_MONOTONIC` / C11 `timespec_get` fallback, warm-up plus drift guard, JSON per workload
- `tools/bench.py` - tree/revision builder (git archive extracted with `filter='data'`), interleaved runner, table and `--json-out` (refused inside the repo outside `build*/`), `--self-test`
- `src/machine.c` - `GC_NOINLINE`, `homebrew_family`, `mem_read32`/`mem_write32` and slow paths; 13 profile-comparison sites replaced
- `.planning/phases/13-seams-benchmark-and-measured-forms/13-BENCHMARK.md` - dated A/B record, host line, flags, clock source, sample counts
- `docs/qualification.md` - manual non-gating benchmark paragraph under "Local cost and CI"

## SEAM-01 predicate-site deviation (required record)

CONTEXT [Seams] lists `gc_query_profile` among the sites the family predicate replaces. `gc_query_profile` contains no `GC_PROFILE_HOMEBREW` comparison at all: it selects the profile name with a `GC_PROFILE_SYNTHETIC` ternary. It is therefore intentionally left unchanged. The predicate replaced the ten `step()` comparisons plus `gc_destroy`, `gc_load_homebrew` and `gc_query_capabilities` (13 sites); the synthetic-specific sites (`gc_reset`, `gc_load`, `gc_query_profile` name selection, `gc_advance`) and the constructor assignment are unchanged. Phase 14 must give `gc_query_profile` a per-profile name table rather than rely on the family predicate.

## Decisions Made

- Seam stays a portable switch with internal static accessors; no computed goto, decode cache or JIT (CONTEXT Seams).
- 8/16-bit accessors were not added in this commit (`-Wunused-function` is an error); they arrive with their first caller in plan 13-04.
- Baseline canonical reports are captured at the benchmark commit, the last commit before the seam, so SEAM-01 equivalence is measured against the exact pre-seam state.

## Deviations from Plan

### Documented deviations carried by the plan

1. **Canonical gates run twice before phase close** (plan Objective, VALIDATION "Sampling Rate"): once at BASE_REV (Task 1 baseline) and once after the seam (Task 3 equivalence proof), instead of only at phase close. Both runs passed; normal about 10 s and sanitizer about 16 s on this host, well under the plan's 34.5 s estimate.
2. **`gc_query_profile` unchanged** (see the SEAM-01 section above), recorded as the plan requires.

### Auto-fixed Issues

None. No deviation rule was triggered.

### Execution notes (within plan latitude)

- The plan asked for at least three detected mutation probes; five ran (predicate forced false, `mapped` size bound `<=` to `<`, `mapped` offset bound `<=` to `<`, read32 alignment dropped, write32 alignment dropped) and all five were detected. The offset-bound probe is caught by `native_api` and `homebrew_api` (the zero-length one-past inspector read).
- The differential harness hashes registers byte-wise with FNV-1a/64 and RAM windows (64 KiB window plus last 4 KiB; full RAM for every 64th program and each fixture) with FNV-style mixing over 8-byte lanes, for speed. Both trees use the same hash, so equality is unaffected. It also ran each of 20,000 programs per profile through four budget patterns, a sticky-terminal check, inspector edge reads and profile-gate statuses (`gc_load_homebrew` on synthetic, `gc_load` on homebrew, capability requirements). Generated programs mix a "valid mode" (reaches deep states) and a "chaos mode" (refusals and faults); stop reasons and RAM-change counts were identical across all four runs (homebrew 7,051 programs changed RAM; synthetic 674).
- To show the harness itself has teeth, three mutated trees (alignment, offset bound, predicate) were also run through it and each produced different output from the baseline.
- `bench.py` refuses `--samples` below 9 itself in addition to the driver's exit 2, so the self-test control exercises the real CLI.

## Issues Encountered

- A first benchmark capture (`bench-head.json`, taken immediately after the canonical sanitizer lane) read about twice as slow as an idle run. This is machine-load noise on a shared computer; `13-BENCHMARK.md` states that A and B are comparable only within one invocation, and the recorded A/B runs were taken on an idle machine.
- zsh did not word-split an unquoted flag variable in one ad hoc command (my shell invocation, not repo code); the throwaway builds moved to a small bash script.

## Limits and Unknowns

- The non-Apple clock branches of `bench_advance.c` were compiled and run only by undefining `__APPLE__` on this host (it reported `CLOCK_MONOTONIC` with microsecond-quantized samples as the research predicted); no Linux or GCC run exists. The benchmark is a local tool that CI never runs.
- ASan leak detection is unsupported on this macOS host, so ownership correctness for the `gc_destroy` predicate site rests on the pinned allocation inventory (unchanged and passing) rather than leak reports.
- Differential equivalence covers the generated programs and fixtures listed above; it demonstrates agreement between the two trees, not conformance to PowerPC hardware.

## Known Stubs

None. Nothing in the files created or modified is a placeholder or unwired data path.

## Threat Flags

None. No new network endpoint, auth path, file access pattern or schema change at a trust boundary was added; `bench.py --rev` reads only a local git archive (`rev-parse --verify`, temp directory outside the repo, `filter='data'`).

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Plan 13-02 (producer reacquisition and probe tooling) can proceed; it may not edit `tools/build_surface.py` or `tools/build_compiled.py` (admission digests).
- Plans 13-04 and 13-05 reuse `build-phase13-baseline/` (BASE_REV, `check-report*.json`, `symbols.txt`); the directory is gitignored and must not be deleted before phase close.
- Phase 14 slots window decode into `mem_read32_slow`/`mem_write32_slow` and needs a per-profile name table in `gc_query_profile`.

## Self-Check: PASSED

- Created files exist: `tools/bench_advance.c`, `tools/bench.py`, `13-BENCHMARK.md`, `13-01-SUMMARY.md`.
- Commits reachable from HEAD: `07aea5f`, `4a6a424`, `31dc742`.
- Plan-level verification re-run: `GC_PROFILE_HOMEBREW` count 1, seam diff equals `src/machine.c`, no benchmark reference in gate/build/CI files, `ctest -N` lists the unchanged 8 tests, public symbols equal the baseline.

---
*Phase: 13-seams-benchmark-and-measured-forms*
*Completed: 2026-11-23*
