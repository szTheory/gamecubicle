---
phase: 14-guest-time-address-windows-and-polled-vi-timing
plan: "05"
subsystem: verification-enrollment
tags: [private-test-seam, tbl-wrap, allocation-inventory, vi-invariant-stream, public-profile-doc, one-shot-enrollment, admission-refresh]

requires:
  - phase: 14-guest-time-address-windows-and-polled-vi-timing
    provides: "14-01..14-04: the homebrew-vi-1 profile, the model clock, the windows, the VI file and beam, tests/time_mmio_api.c with sixteen cases, tools/time_reference.py (166 vectors, 258 tags) and the pre-phase baseline in build-phase14-baseline/"
provides:
  - a private wrap and invariant seam (gc_test_time_set_ticks, gc_test_vi_consistent) compiled only into the allocation-test variant, with the symbol and header gates generalized to the gc_test_ prefix in both lanes
  - four allocation cases (eight in total): alloc_ex_constructor, alloc_ex_lifecycle, private_time_wrap, private_vi_stream
  - docs/homebrew-vi-profile.md, the public profile document with the eight required headings, registered and phrase-checked by tools/check.py docs() and docs_controls()
  - time_mmio_api (16 cases), the extended allocation inventory (8 cases) and the time reference stage enrolled in both canonical lanes and the package proof, with CTest at 10 tests
  - one reviewed admission refresh of fixtures/original-sum.json (source_sha256 only)
affects: [14-06]

# Actuals (#2632): chars/4 over the added lines of the plan's four production commits (src, tests, tools, docs, CMake, fixture manifest)
actuals:
  tokens: 16045
  tasks: 3
  commits: 4
plan_head_before: fbe6473711a13d595171e5f0aef4b2b65d6fc483
plan_head_after: ee7b0f820e81394391dbaaf1090d59dac6614d4e

tech-stack:
  added: []
  patterns:
    - "Private seam in a second GC_TEST_ALLOCATIONS block after the struct it touches; its names are checked by prefix (gc_test_) in the normal archive, the public header and the private archive"
    - "A time-wrap vector places the model clock at 12 x 0xFFFFFFFE through the seam and reads TBL/TBU at indexes 0, 4, 8 and 12, so the carry falls at a known instruction; the retry sequence (TBU, TBL, TBU) is shown to need its retry by reading the torn first pass"
    - "A seeded MMIO store stream of 48 random programs (10,752 stores) with the beam invariants checked after every advance call; only the long episodes reach the first field start where the stored timing registers are latched"
    - "Enrollment split by concern across three tasks (allocation, documentation, inventory) with direct calls of the edited check.py functions inside the red window, then one admission and both lanes"
    - "Scratch negative controls on a copy of the working tree: each mutant is one textual replacement that must match exactly once; a mutant that survives is checked for a misplaced edit before it is called equivalent"

key-files:
  created:
    - docs/homebrew-vi-profile.md
  modified:
    - src/test_alloc.h
    - src/machine.c
    - tests/allocation_api.c
    - tools/check.py
    - tools/package_check.py
    - CMakeLists.txt
    - fixtures/original-sum.json

key-decisions:
  - "The seam re-bases the beam at the new tick (next boundary one half-line later, line start now) and refuses, returning 0, a NULL machine, an untimed machine and a tick too large to re-base (ticks > UINT64_MAX - one half-line); gc_test_vi_consistent returns 0 for NULL and untimed machines so a consistency check on the flat profile cannot pass vacuously"
  - "gc_test_vi_consistent checks more than the plan's list: it also requires line_tick <= ticks, the tick count of a half-line equal to 36 x the latched width, the field length in [1, 2047], DPV in [1, 2047] and DPH in [1, 2 x width]; each holds in every state the stream and the wrap vectors reach"
  - "The CTest timeout of time_mmio_api is 24 s (4 x the largest sanitizer runtime observed, 5.8 s on a loaded host today; the 14-04 figure alone gave 20.8 s)"
  - "docs/homebrew-vi-profile.md labels the three documented deviations, states K = 3 is arbitrary, keeps the single-source tier labels of the register record, and says explicitly that the atomicity of 32-bit window accesses is not claimed as tested (the 14-02 finding)"
  - "tools/time_reference.py is digest-bound with its stale probe; tools/forms_reference.py stays unbound as before; PACKAGE_REQUIRED, REGRESSION_COMMAND, .planning/config.json and the CI workflow were not edited"

patterns-established:
  - "A local variable named time inside canonical() would shadow the time module for the whole function; name enrollment locals time_report and time_case"
  - "Run the unmutated tree through the mutant harness first; then, for a survivor, re-read the edit before concluding equivalence (the first failed-replacement mutant sat after the early return and was a no-op)"

requirements-completed: [TIME-01, TIME-02, VI-01, VI-02]

coverage:
  - id: D1
    description: "Allocation failures of the new constructor for both homebrew profiles and both formats (failure at attempts 1 to 3 return GC_OUT_OF_MEMORY with *out untouched and outstanding allocations at baseline; attempt 4 succeeds with exactly 3 attempts; NULL options, struct_size one short, nonzero flags, the synthetic profile and an unknown profile return GC_INVALID_ARGUMENT with zero attempts); reset, inspection, time reads, MMIO stores and advance on a VI machine attempt no allocation; a failed replacement keeps profile id 2, capabilities 7687, ticks, registers, RAM and the stored VTR value, and a successful one restarts ticks at 0 and reads VTR 0x0F06"
    requirement: "TIME-01, VI-01"
    verification:
      - kind: integration
        ref: "./build/allocation_api cases alloc_ex_constructor (98,489 checks) and alloc_ex_lifecycle (6,197 checks): passed; ASan/UBSan lane passes all eight cases (0.89 s)"
        status: pass
      - kind: other
        ref: "scratch mutants: allocation before argument validation, machine or payload leak on a failed constructor, a failed replacement that resets the machine or only its ticks, reset keeping ticks or the VI file: all detected"
        status: pass
    human_judgment: false
  - id: D2
    description: "The 32-bit TBL wrap is reached through the private seam: with the clock at 12 x 0xFFFFFFFE a guest reads TBL 0xFFFFFFFE, 0xFFFFFFFF, 0 and 1 at instruction indexes 0, 4, 8 and 12 with TBU 0 before and 1 after the carry (both schedules, one call and fourteen calls), the TBU, TBL, TBU sequence is torn on the first pass (0, 0, 1) and consistent after the retry (1, 1, 1, join 0x100000001), and gc_read_guest_time equals the closed forms (ticks 51,539,607,570 and time base 4,294,967,297 after 14 retired; 51,539,607,579 and 4,294,967,298 after 17); the seam refuses NULL, the flat profile and an unrepresentable tick"
    requirement: "TIME-02"
    verification:
      - kind: integration
        ref: "./build/allocation_api case private_time_wrap (6,767 checks; normal and ASan/UBSan): passed"
        status: pass
      - kind: other
        ref: "scratch mutants: TBU returning the low word, the time base truncated to 32 bits in the instruction, in gc_read_guest_time and in the tick accumulation, TBL shifted by one: all detected only by the wrap case (the 14-04 suite never reaches 2^32)"
        status: pass
    human_judgment: false
  - id: D3
    description: "A seeded stream of 10,752 random MMIO stores (16- and 32-bit, a quarter of them to the timing registers, values biased to zero and all ones) over 48 programs and at least 5,000 random advance calls keeps every beam invariant after every call, including 8 long episodes that pass the first field start and latch the stored timing registers, with clock starts moved by the seam in every third episode"
    requirement: "VI-02"
    verification:
      - kind: integration
        ref: "./build/allocation_api case private_vi_stream (33,773 checks; normal and ASan/UBSan): passed"
        status: pass
      - kind: other
        ref: "scratch mutants: half-line width lower clamp removed, field-length upper clamp removed, half-line count not reset at a field start, seam without the re-base: all detected by the stream (the first three only by it)"
        status: pass
    human_judgment: false
  - id: D4
    description: "The normal archive exports no gc_test_ symbol, the public header names none, the private archive carries both seam symbols, exported symbols are the 16 baseline plus gc_create_homebrew_ex and gc_read_guest_time, and validate_private_build checks the gc_test_ prefix in both lanes"
    requirement: "TIME-02, VI-02"
    verification:
      - kind: other
        ref: "nm -gU build/libgamecubicle.a: 18 T symbols, diff against build-phase14-baseline/symbols.txt is exactly the two public additions, zero gc_test_; check.validate_private_build(Path('build')) passes; both canonical lanes run it"
        status: pass
    human_judgment: false
  - id: D5
    description: "docs/homebrew-vi-profile.md states the scope and non-claims, the guest time model (model ticks never hardware cycles, model_version, K = 3 arbitrary, no timing-accuracy or compute-margin claim), the address windows (aliases hide cache flushes, hardware-unverified; the 32-bit half order as a project-defined contract; atomicity not claimed as tested), the 34-row VI register table in project names with source tiers, the polled-timing closed forms, the timing-register list VTR, VTO, VTE, HTR0 and HTR1 latched at the next field start, the live DI compare, the third deviation on one line, every project-defined choice and source conflict, the verification inventory and public sources with license notes and retrieval dates"
    requirement: "TIME-03, VI-01, VI-02"
    verification:
      - kind: other
        ref: "plan phrase and heading check over the document (exit 0), local-path grep (no match), check.docs() passes and check.docs_controls() returns 10 (two heading removals and one phrase removal added to the seven existing controls)"
        status: pass
    human_judgment: true
    rationale: "The checks prove inventory and exact phrases only; whether each sentence of the document is accurate against the code and the sources is a judgement for the phase review (the facts were re-read against src/vi.h, the width vectors and the earlier summaries while writing)"
  - id: D6
    description: "time_mmio_api (16 cases), the eight-case allocation inventory and the time reference stage are enrolled in both canonical lanes and the package proof by one batched edit set and one reviewed admission refresh; both lanes pass with ctest -N at 10, 16 time cases, 8 allocation cases and the reference stage reporting 166 vectors, 258 tags, 4 self-test cases and 14 known answers; normalized reports equal the pre-phase baseline apart from timings, the added case counts and the reference fields"
    requirement: "TIME-01, TIME-02, VI-01, VI-02"
    verification:
      - kind: other
        ref: "python3 tools/check.py --build-dir build (14.1 s wall) and --build-dir build-sanitizers --sanitizers (21.3 s wall): status passed; the plan's exact normalized-comparison command against build-phase14-baseline exit 0; admission diff command exit 0 (only source_sha256 changed and it equals the SHA-256 of the committed tools/check.py); copies are check-report-14-05.json and check-report-sanitizers-14-05.json"
        status: pass
    human_judgment: false

duration: 19min
completed: 2026-11-24
status: complete
---

# Phase 14 Plan 05: Private wrap seam, allocation inventory, profile document and one-shot enrollment Summary

**A private-variant seam reaches the 32-bit TBL wrap (TBL 0xFFFFFFFE, 0xFFFFFFFF, 0, 1 with the TBU carry and a torn-then-consistent 64-bit join) and checks the beam invariants after every call of a 10,752-store random MMIO stream; the allocation inventory covers the new constructor; docs/homebrew-vi-profile.md publishes the model, windows, register table, polled timing and every project-defined choice; and time_mmio_api, the eight-case allocation inventory and the time reference stage are enrolled in both canonical lanes and the package proof after one reviewed admission refresh, with both lanes green and the baseline comparison equal.**

## Performance

- **Duration:** 19 min (start 2026-11-25T03:58Z, final verification about 04:17Z, UTC)
- **Tasks:** 3 (one tracer, two auto)
- **Commits:** 4 production commits (Task 1, Task 2, Task 3 inventory half, the admission refresh)
- **Files:** 8 (1 created, 7 modified)

## Accomplishments

- **Seam (Task 1, tracer):** `gc_test_time_set_ticks` and `gc_test_vi_consistent` sit in a second `#ifdef GC_TEST_ALLOCATIONS` block after `gc_reset`; `src/test_alloc.h` declares them and says they exist only in the private variant. The normal archive exports 18 `T` symbols (the 16 baseline plus the two public additions) and none starts with `gc_test_`; the public header names none; `validate_private_build` now expects both seam symbols in the private archive and tests the `gc_test_` prefix and the header regex.
- **Allocation cases (Task 1):** `alloc_ex_constructor`, `alloc_ex_lifecycle`, `private_time_wrap` and `private_vi_stream` (see coverage). The file copies the DOL word builder under the name `vi_program` with its own entry constant (the shared support header's entry is `0x80003104`, the builder's is `0x80003100`), so the two do not collide. `allocation_api` runs in 0.22 s normal and 0.66 s under ASan/UBSan; the stream is cheap enough to keep 8 long episodes (3.3 million retired instructions each) in the sanitizer lane.
- **Tracer gate (Task 1):** in auto mode the three `<verify>` commands were re-run on the committed state and passed; logged `Tracer verified end-to-end - expanding`.
- **Profile document (Task 2):** `docs/homebrew-vi-profile.md` (349 lines, eight `##` headings) with the register table generated row by row from `src/vi.h` and the source tiers of the second-source record, so no number was retyped. `docs()` registers its headings and requires `never hardware cycles` and `model_version` in it and in the public header; `docs_controls()` returns 10.
- **Enrollment (Task 3):** one commit for `CMakeLists.txt` (the `add_test` and `TIMEOUT 24`), `tools/check.py` (CTest set, `TIME_MMIO_REQUIRED`, `TIME_WRONG_RESULT`, the time reference stage, report validation and controls, the wrong-result control, receipt fields, producer evidence and stale probes) and `tools/package_check.py` (the JUnit validation); then one `--admit` and one commit.
- **Plan boundary:** both lanes pass (normal 14.1 s wall, sanitizer 21.3 s wall, one run each on one shared, loaded host; `time_mmio_api` took 0.65 s normal and 5.6 s under ASan/UBSan inside the sanitizer lane); the receipts carry `time_cases` 16, `allocation_cases` 8 and `time_reference` of 166 vectors, 258 tags, 4 self-test cases and 14 known answers.

## Task Commits

1. **Task 1: Private wrap seam end to end, the extended allocation inventory and its check.py half (tracer)** - `9c98ca2` (test)
2. **Task 2: Public profile document and its check.py documentation half** - `4e44296` (docs)
3. **Task 3 (inventory half): enrollment of time_mmio_api, the time reference stage and the evidence bindings** - `22a3b87` (test)
4. **Task 3 (admission): single reviewed refresh of fixtures/original-sum.json** - `ee7b0f8` (chore)

**Plan metadata:** committed with this SUMMARY and the state update (docs commits).

## Files Created/Modified

- `src/test_alloc.h`, `src/machine.c` - the two seam functions (private variant only)
- `tests/allocation_api.c` - the word builder, helpers and four cases; eight in the inventory
- `docs/homebrew-vi-profile.md` - public profile document
- `tools/check.py` - allocation half (Task 1), documentation half (Task 2), inventory half (Task 3)
- `tools/package_check.py`, `CMakeLists.txt` - the JUnit validation and the CTest registration
- `fixtures/original-sum.json` - `source_sha256` only

## Decisions Made

See `key-decisions`. Judgement calls left to execution: the extra invariants in the consistency check, the seam's overflow guard (with a vector), the structure of the stream (episodes, with only the long ones reaching a field start), the CTest timeout, and how to word the atomicity limit in the document.

## Deviations from Plan

### Planned deviations carried as stated

- **RESEARCH 4.4 placement (recorded as the plan requires):** the private seam and the four allocation cases were scheduled for 14-04 in the research; they are here, because there they would have left the 14-04 boundary red (the exact `ALLOCATION_REQUIRED` set and the admitted digest of `tools/check.py`). The known red window ran from the Task 1 commit `9c98ca2` to the admission commit `ee7b0f8`; no canonical command ran inside it. Tasks 1 and 2 verified with the executables and direct calls of `validate_private_build`, `docs` and `docs_controls`; Task 3 called `time_reference_stage()` directly before the admission, which needs no admission digest. The first canonical run came after the admission and passed.
- **Documented deviation from CONTEXT [Verification]:** Task 3 ran both canonical lanes to prove the wave boundary after enrollment.

### Refinements and findings

**1. [Refinement] The consistency check is stricter than the plan's list.** It also requires `line_tick <= ticks`, a half-line of exactly 36 x the latched width, a field length in [1, 2047] and DPH in [1, 2 x width], and returns 0 for NULL and untimed machines. All hold in every state reached; each extra condition caught a mutant or guards the arithmetic the position registers rely on.

**2. [Refinement] The seam refuses a tick it cannot re-base.** `gc_test_time_set_ticks(m, UINT64_MAX)` returns 0 and changes nothing, so `next_tick` cannot wrap; `private_time_wrap` pins this, and a mutant that drops the guard is detected.

**3. [Refinement] CTest timeout 24 s.** The plan's rule (4 x the 14-04 sanitizer runtime, never below 20 s) gives 21 s. On the loaded host this session the sanitizer runs took 4.4 to 5.8 s, so 4 x 5.8 s = 23.2 s was rounded up to 24 s. The sanitizer lane then ran it in 5.6 s.

**4. [Self-caught defect, never committed] A local named `time` in `canonical()` would have shadowed the `time` module.** The first edit assigned `time = strict_json(...)`, which makes `time` local for the whole function and breaks the earlier `time.perf_counter()`. It was renamed to `time_report` (and `time_case` in `package_check.py`) before the first run.

**5. [Plan wording] The retrieval date in the document.** The plan names 2026-11-24 for the register sources; the record in 14-VI-SOURCES.md says 2026-11-25, the UTC date of the same evening session. The document gives both (end of 2026-11-24 local, 2026-11-25 UTC).

**6. [Finding, no change needed] A failing case leaves the next one failing.** A case that returns early on a failed check leaves machines undestroyed, so a later case fails its first outstanding-count check. In the mutant runs the first failing case in `tests[]` order is the one that detected the mutant; later failures are cascade. The stream case is the sole detector for the clamp and half-line-count mutants.

No Rule 1 to 3 code fix was needed in `src/` outside the seam. **Total deviations:** 0 auto-fixed, 2 planned, 5 refinements and findings.

## Admission Diff Review

`cp fixtures/original-sum.json build/original-sum.before.json`, then one `python3 tools/check.py --build-dir build --admit`. The diff is one line: `source_sha256` changed from `5b5c45204722cfa4...` to `f6964dafc4581128...`. The plan's check (same key set, every other key equal, the digest changed and equal to the SHA-256 of the committed `tools/check.py`, working tree clean for both files) exited 0. No other key moved, in particular not `reference_tools`, so no toolchain change was involved and no decision was needed.

## Negative Controls (scratch copies of the working tree; log in build-phase14-baseline/mutations-14-05.log, gitignored)

The unmutated tree passes the same harness. Eighteen mutants, each one textual replacement matching exactly once, all detected; none was equivalent.

| Mutant | Detected by | Why it must trip |
|--------|-------------|------------------|
| half-line width lower clamp 342 weakened to 1 | private_vi_stream only | a latched width below 342 leaves the invariant range |
| field-length upper clamp removed | private_vi_stream only | a latched length above 2047 leaves the range |
| half-line count not reset at a field start | private_vi_stream only | the count runs past the field length |
| seam without the beam re-base | private_time_wrap, private_vi_stream | the next boundary is not after the new clock |
| seam without the untimed gate | private_time_wrap, private_vi_stream | the flat machine would be accepted |
| seam without the overflow guard | private_time_wrap, private_vi_stream | `UINT64_MAX` would be accepted |
| reset keeps ticks | alloc_ex_lifecycle, private_time_wrap, private_vi_stream | replacement must restart the clock at 0 |
| reset keeps the VI file | alloc_ex_lifecycle, private_time_wrap, private_vi_stream | the fresh VTR read would show the stored value |
| allocation before argument validation | alloc_ex_constructor, alloc_ex_lifecycle, private_time_wrap, private_vi_stream | argument errors must perform zero attempts |
| machine leaked on RAM failure; payload leaked on machine failure | every case (outstanding count) | the failure index 3 and 2 vectors count allocations |
| failed replacement resets the machine; only its ticks | alloc_ex_lifecycle (first), plus cascade; the full reset also trips the earlier replacement cases | a failed replacement must change nothing |
| TBU returns the low word; TBL shifted by one | private_time_wrap, private_vi_stream (cascade) | the wrap vectors pin both words |
| time base truncated to 32 bits in the instruction, in gc_read_guest_time; ticks accumulated in 32 bits | private_time_wrap, private_vi_stream (cascade) | only a clock past 2^32 shows them |

One first draft of the failed-replacement mutant sat after the early return and was a no-op (it survived); it was redone on the failure path and detected. The record of each name is in the log.

## Issues Encountered

- A first draft of one mutant was misplaced (see above); no conclusion was drawn from it.
- The host was loaded (load average about 19) during the sanitizer timings, so the figures above are upper-end observations of one run each and no cause is inferred.

## Known Stubs

None.

## Threat Flags

None beyond the plan's register. T-14-19: the seam is defined only under `GC_TEST_ALLOCATIONS`; the normal archive has zero `gc_test_` symbols, the header names none, and `validate_private_build` checks the prefix in both lanes. T-14-20: one `--admit`, diff reviewed, only `source_sha256` changed and equals the committed digest. T-14-21: exact sets (10 CTest tests, 16 time cases, 8 allocation cases), report controls, the wrong-result control, the reference controls and stale probes for the four new sources and the new artifact (the lanes ran them). T-14-22: no local or temporary path in the document (grep). T-14-23: invariants after every call of the stream, in the sanitizer lane too. T-14-SC-05: no package install.

## Next Phase Readiness

14-06 (wave 6) edits the existing documents (`docs/homebrew-profile.md`, `docs/qualification.md`, `README.md`), the stale comments in `tests/forms_api.c` and `tools/forms_reference.py`, `.planning/LESSONS.md` and `14-VALIDATION.md`. Facts it needs: `docs/homebrew-vi-profile.md` and the three existing docs are digest-bound in the producer evidence, so any doc edit needs both canonical lanes again before the phase-close run; `tools/forms_reference.py` is not digest-bound, but `tests/forms_api.c` is (a comment-only edit changes its digest and needs the lanes too); the admission refresh is already done and should not be repeated unless `tools/check.py` changes again; the baseline directory (with `check-report-14-05.json` and `check-report-sanitizers-14-05.json`, the mutant log and runner) must stay until phase close; the normalized comparison command in Task 3 is the one to repeat at close; the time reference stage prints 166 vectors and 258 tags, so a docs-only plan leaves them unchanged. Requirements TIME-01, TIME-02, VI-01 and VI-02 are delivered with evidence enrolled in the canonical gate. TIME-03 (document and phrase check delivered here, pointers in the existing docs in 14-06) and MMIO-02 (capabilities from 14-01, docs in 14-06) are declared again by 14-06 and stay pending; MMIO-01 is 14-06's.

## Self-Check: PASSED

- Created and modified files exist: `src/test_alloc.h`, `src/machine.c`, `tests/allocation_api.c`, `docs/homebrew-vi-profile.md`, `tools/check.py`, `tools/package_check.py`, `CMakeLists.txt`, `fixtures/original-sum.json`; local evidence exists: `check-report-14-05.json`, `check-report-sanitizers-14-05.json`, `mutations-14-05.log`.
- Commits reachable from HEAD: `9c98ca2`, `4e44296`, `22a3b87`, `ee7b0f8`.
- Verification re-run and passing: the three Task 1 commands, the document phrase check and `check.docs()` / `check.docs_controls()` = 10, the Task 3 inventory command, the admission diff command and the exact two-lane normalized-comparison command; the working tree was clean after the lanes.
