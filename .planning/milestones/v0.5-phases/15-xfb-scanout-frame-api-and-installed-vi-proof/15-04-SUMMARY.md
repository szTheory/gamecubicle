---
phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
plan: "04"
subsystem: verification-evidence
tags: [write-stream-fuzz, record-interpreter, store-shadow, store-timeline, non-vacuity-gates, planted-mutants, benchmark, ctest-timeout]

requires:
  - phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
    provides: "Plans 15-01 to 15-03: the field-end latch and frame API, tools/video_reference.py, the hand-program helpers and pattern memory model of tests/video_api.c, the compiled guest and its eleven passing cases"
provides:
  - "video_stream_fuzz, the twelfth video_api case: 48 seeded programs stream boundary-biased 16-bit stores into 16 picture and timing registers (and 7 storage-only ones) through a fixed record interpreter, under budgets 4096 and 17 and, for eight programs, budget 1 with a register-store shadow"
  - "A generator-side store timeline that checks every latch of all 48 programs (latch tick chain, the registers at the boundary, info and every byte) against the test's own writing of the geometry rule and the pattern memory model"
  - "Twenty planted mutants (M01 to M20) plus four extras, all detected by the twelve-case suite after an unmutated control"
  - "15-BENCHMARK.md: A/A noise floor, A/B against the pre-phase core with load, video_api runtimes in both lanes, CTest TIMEOUT 26 s, projected lane deltas against the +8 s / 60 s budget"
  - "Six more tagged facts derived by tools/video_reference.py (223 tags, 84 vectors)"
affects: [15-05, 15-06]

# Actuals (#2632): chars/4 over the added and removed lines of the production commits (tests and tools only; the benchmark record is not counted)
actuals:
  tokens: 8278
  tasks: 2
  commits: 3
plan_head_before: 32ddcd13aae22a0b8472da969945ebb61143562b
plan_head_after: 6b98c62bee013b0082b1ead99f07a7ff6d782d74

tech-stack:
  added: []
  patterns:
    - "One fixed text interpreter over a data-section record list: a record is (offset, value, delay) and retires 10 instructions plus its delay, its store being instruction number (instructions before it) + delay + 8, so the generator places any store at an exact retired index and seeds vary data only"
    - "Store timeline as an oracle: the registers at a latch are the stores up to instruction number latch_tick / 3, so every latch of every program is checked without reading registers; the budget-1 shadow (previous call's pc equal to the store word, then one register read) proves the timeline against the machine's own retirement"
    - "Latch tick chain: tick(s+1) = tick(s) + field_length(registers at latch s, parity of the new field) x 15,444, with the first latch at the nominal 8,108,100"
    - "A latch reads the live active-lines register and the next field starts at the same boundary with it, so a tall frame is always followed by a long field: tall programs latch once, short programs stream through many latches"

key-files:
  created:
    - .planning/phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-BENCHMARK.md
  modified:
    - tests/video_api.c
    - tools/video_reference.py

key-decisions:
  - "The interpreter uses twelve already-implemented forms (lis, ori, addi, lhz, lwz, cmplw, bc, add, mtctr, bdnz, sth, b) and 18 text words; the store word is word 14 and the end of the list is the record offset 0xFFFF"
  - "Every program is the same shape: a 12-store prelude that writes every register the geometry and the timing read, two or three stores from eight instructions before to four after the first field end (at least 11 apart), then for the 40 short programs 40 to 64 random records with delays from a burst to two half-lines; the 8 tall programs (every sixth) stop 64 instructions after their last store"
  - "The timeline check covers all 48 programs at budget 4096 and the shadowed eight at budget 1 (the plan asked for the content check on the shadowed eight only): it costs no extra execution and catches odd-base, x-offset and extent faults that the hash equality across budgets cannot"
  - "No cost lever applied: the measured sanitizer projection is +7.6 s against the +8 s budget (thin, 0.4 s margin, stated as a risk); 15-05 and 15-06 must re-measure the enrolled lanes"
  - "CTest TIMEOUT for video_api is 26 s, that is max(20, 4 x 6.48 s, the largest observed sanitizer runtime), applied by 15-05"

patterns-established:
  - "A struct that gains a member forces every positional initializer to name it under -Wextra -Werror (-Wmissing-field-initializers); a literal-bytes member on struct blob let the record list and the interpreter text be modeled as RAM sections"
  - "Mutant harness: git archive HEAD copies in the gitignored baseline directory, one replacement matching exactly once (a dry run of the match counts first), control first, four parallel builds (22 s for 25 builds)"

requirements-completed: [VI-03, PKG-02]

coverage:
  - id: D1
    description: "VI-03: streamed hostile programming of the picture and timing registers never produces an API error, an out-of-bounds read or an unbounded latch; after every call the status is GC_OK or GC_NO_FRAME, required_bytes is at most 829,440 and equals stride_bytes x height, serials never skip or decrease, blank frames read as zeros; 48 programs, 308 latches, including 5 frames of 100 lines or more and a 720 x 576 frame, under ASan and UBSan"
    requirement: "VI-03"
    verification:
      - kind: integration
        ref: "./build/video_api case video_stream_fuzz (69,656,366 checks) and ./build-sanitizers/video_api (12 cases passed); counters from a -DVIDEO_FUZZ_COUNTS build: latches 308, non-blank 110, blank with geometry 25, blank zero-size 173, GC_BUFFER_TOO_SMALL observed 135, height >= 100 5, 829,440-byte frame 1, programs with more than one latch 38"
        status: pass
    human_judgment: false
  - id: D2
    description: "Per-latch hashes (info and FNV-1a-64 of the bytes) are identical under budgets 4096 and 17 for all 48 programs and under budget 1 for the first eight"
    requirement: "PKG-02"
    verification:
      - kind: integration
        ref: "video_stream_fuzz cross-schedule hash comparison; mutants M10, M11, M12, M14 and X05 detected by it alongside the dedicated cases"
        status: pass
    human_judgment: false
  - id: D3
    description: "Content: every latch of all 48 programs equals the latch tick chain, the geometry rule and the data pattern at the computed address from the program's own store timeline; for the eight budget-1 programs the registers seen retiring equal the timeline's at every latch (40 latches: 21 non-blank, 3 blank with geometry, 16 blank zero-size, 9 page-offset, 2 of 100 lines or more); 59 page-offset frames in all"
    requirement: "VI-03"
    verification:
      - kind: integration
        ref: "video_stream_fuzz non-vacuity gates (modeled equals latches, every class above zero in both groups); mutants M01 to M04, M07 to M09, M15, X06 and X07 detected by the case"
        status: pass
    human_judgment: false
  - id: D4
    description: "Twenty planted mutants (the fourteen of 15-02 and six more: too-small read writing pixels, NO_FRAME after the buffer rule, the valid flag kept by reset, an oversize struct_size accepted, the capability after the size check, the serial not restarted by reset) are each detected by the twelve-case suite after an unmutated control; none survived and none timed out"
    requirement: "PKG-02"
    verification:
      - kind: other
        ref: "build-phase15-baseline/mutations-15-04.log (CONTROL passed, M01 to M20 and X01, X05, X06, X07 detected); the plan's log gate prints exit 0"
        status: pass
    human_judgment: false
  - id: D5
    description: "Cost: video_api runs 1.90 to 1.99 s normal and 6.06 to 6.48 s under ASan and UBSan on a loaded shared host; CTest TIMEOUT 26 s; projected canonical delta +2.9 s (normal) and +7.6 s (sanitizers) against the +8 s budget, local and non-gating; both canonical lanes pass at the plan boundary with normalized reports equal to the baseline and the CTest inventory unchanged at 10"
    requirement: "PKG-02"
    verification:
      - kind: other
        ref: "15-BENCHMARK.md (gate grep passes, path-free); python3 tools/check.py --build-dir build; python3 tools/check.py --build-dir build-sanitizers --sanitizers; normalized-report comparison against build-phase15-baseline"
        status: pass
    human_judgment: true
    rationale: "The projection assumes the enrolled lanes add no more than the measured video_api, control-mode and Python-tool times; the sanitizer margin is 0.4 s on a noisy host, so only the enrolled measurement of 15-05 and 15-06 settles it"

# Metrics
duration: 17min
completed: 2026-11-25
status: complete
---

# Phase 15 Plan 04: MMIO/VI write-stream fuzz, planted-mutant batch and cost record Summary

**video_api has a twelfth case that streams hostile register stores through a fixed record interpreter (48 seeded programs, budgets 4096, 17 and, for eight, 1) and checks every one of its 308 latches against the programs' own store timeline, twenty planted mutants are all detected after an unmutated control, and 15-BENCHMARK.md records the cost (sanitizer runtime 6.48 s at most, CTest TIMEOUT 26 s) with no lever needed.**

## Performance

- **Duration:** 17 min (about 1,050 s wall clock)
- **Started:** 2026-11-25T15:43:46Z
- **Completed:** 2026-11-25T16:01Z (last task commit 15:59; metadata commits follow)
- **Tasks:** 2 of 2 (Task 1 is a tracer)
- **Files:** 1 new tracked file (`15-BENCHMARK.md`) and 2 modified (`tests/video_api.c`, `tools/video_reference.py`); `src/`, `include/`, `tools/check.py` and `CMakeLists.txt` untouched

## Accomplishments

- **Fuzz seam (Task 1, a tracer):** `video_stream_fuzz` writes into DCR, VTR, the stride and words-per-line half, HSR, all eight left and right picture-base halves, the four VTO and VTE blanking halves and seven storage-only registers. Values come from boundary pools (display enable, non-interlace, 3D and format bits; active lines 0, 1, 240, 576, 577, 1023; words per line 0, 1, 40, 45, 46, 127; step 0, 1, 80, 255; HSR bit 12; base halves with the page-offset flag on and off, x offset 0 and 1, odd addresses and addresses at and past the RAM end) or any 16-bit value, over closed-form pattern data (three sections of 512, 256 and 64 KiB and the interpreter's own text and record sections, all modeled). A store retires at an exact index the generator chooses, so two or three stores land from eight instructions before to four after the first field end.
- **Timeline oracle (strengthening, commit 6a95ca8):** the generator knows the retired index of every store, so at each latch the test derives the registers (the stores up to instruction number latch_tick / 3), the latch tick (the chain of field lengths), the info through its own writing of the geometry rule (modes, bounds, extent in 64 bits) and every byte from the pattern model. This runs on all 48 programs at budget 4096, and again, with the registers actually seen retiring, at budget 1; the two must be equal at every latch.
- **Gates:** after every call status, 829,440 bound, `required_bytes == stride_bytes x height`, serial monotone with no skip and blank bytes zero; a one-byte-short read per latch must return `GC_BUFFER_TOO_SMALL` with the description and no pixel written (135 observed); non-vacuity counters for non-blank, blank with geometry, blank zero-size, too-small, 100 lines or more, the 829,440-byte frame, multi-latch programs, page-offset frames, and equal counts of modeled and observed latches.
- **Reference:** `tools/video_reference.py` derives six more tags (picture width and height bound, RAM size, field-length range and nominal, ticks per retired instruction): `VID_REF_PASS vectors=84 tags=223`, self-test `cases=8 known_answers=25`.
- **Mutants and cost (Task 2):** see below; 15-BENCHMARK.md holds the full tables.

## Mutant table

Harness: `git archive HEAD` copies in the gitignored baseline directory, one textual replacement matching exactly once (match counts checked on HEAD before running), strict Release build of `video_api` only, 60 s run timeout counted as detected (none occurred), a build error never a detection. Log: `build-phase15-baseline/mutations-15-04.log` (first line `CONTROL passed`, 25 lines, no `survived`). Every failing case is listed in the log; the table shows the cases other than the fuzz and its overlap with the dedicated ones.

| Id | Mutation | Detected by (all cases in the log) |
|----|----------|-------------------------------------|
| M01 | parity base swapped | ten cases including `video_stream_fuzz` |
| M02 | page-offset shift lost | seven cases including `video_stream_fuzz` |
| M03 | per-register page-offset flag | `video_poff_rule`, `video_extent_edges`, `video_stream_fuzz` |
| M04 | extent comparison `>=` | `video_extent_edges`, `video_stream_fuzz` |
| M05 | extent as height x step | `video_extent_edges` |
| M06 | odd-base check removed | `video_blank_matrix` |
| M07 | horizontal-scale check removed | `video_blank_matrix`, `video_stream_fuzz` |
| M08 | x-offset check removed | `video_blank_matrix`, `video_poff_rule`, `video_stream_fuzz` |
| M09 | blank read returns latch bytes | `video_blank_matrix`, `video_extent_edges`, `video_stream_fuzz` |
| M10 | copy one row short | eight cases including `video_stream_fuzz` |
| M11 | serial minus one | ten cases including `video_stream_fuzz` |
| M12 | latch with the post-flip parity | ten cases including `video_stream_fuzz` |
| M13 | latch tick from the clock at the query | eleven cases including `video_stream_fuzz` |
| M14 | latch bytes not refreshed when valid | nine cases including `video_stream_fuzz` |
| M15 | too-small read copies pixels | `video_arg_order`, `video_stream_fuzz` |
| M16 | NO_FRAME checked after the buffer rule | `video_arg_order` |
| M17 | reset keeps the valid flag | `video_lifecycle` |
| M18 | oversize struct_size accepted | `video_layout_caps`, `video_arg_order` |
| M19 | capability checked after the size | `video_layout_caps` |
| M20 | serial not restarted by reset | `video_lifecycle` |
| X01 | NO_FRAME before the size check | `video_layout_caps`, `video_arg_order` |
| X05 | copy steps by stride instead of the picture step | `video_extent_edges`, `video_guest_oracle`, `video_split_invariance`, `video_controls`, `video_stream_fuzz` |
| X06 | width bound `>= 720` | `video_blank_matrix`, `video_extent_edges`, `video_stream_fuzz` |
| X07 | height bound `>= 576` | `video_blank_matrix`, `video_extent_edges`, `video_stream_fuzz` |

The first mutant run (before the timeline oracle) detected the same twenty-four, with M08 missing from the fuzz column. The two 15-02 equivalents (`latch_tick` from `m->ticks` instead of the boundary tick, and `required_bytes` from `width * 2 * height`) were not re-run: nothing changed their reasoning (a boundary tick is a multiple of 36 and a slice ends at the deadline; the two formulas are equal by construction). M05 and M06 are caught by the dedicated cases and not by the fuzz, whose pools rarely produce the exact extent-versus-step case and the odd-base-with-valid-registers case.

## Task Commits

1. **Task 1: MMIO/VI write-stream fuzz seam with shadow checks and non-vacuity gates (tracer)** - `91130a5` (test)
2. **Task 1 strengthening: every fuzz latch against the program's own store timeline** - `6a95ca8` (test)
3. **Task 2: Benchmark record, video_api runtimes, TIMEOUT and cost projection** - `6b98c62` (docs); the mutant batch and the canonical lanes produce local evidence only (gitignored)

**Plan metadata:** recorded in the docs commits that follow this file (SUMMARY, then STATE and ROADMAP).

## Files Created/Modified

- `tests/video_api.c` - the twelfth case (interpreter, generator, geometry rule, timeline, shadow, gates) and a literal-bytes member on `struct blob`
- `tools/video_reference.py` - six more derived tags
- `.planning/phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-BENCHMARK.md` - A/A, A/B, runtimes, TIMEOUT, projection

## Decisions Made

See `key-decisions` above. The ones later plans must carry: the CTest TIMEOUT for `video_api` is 26 s; the case set is now the twelve `VIDEO_REQUIRED` names (`video_stream_fuzz` last); the sanitizer margin to +8 s is thin and 15-05 must report the enrolled lane delta.

## Deviations from Plan

**1. [Rule 3 - Blocking] Existing blob initializers needed the new member**
- **Found during:** Task 1 build
- **Issue:** adding `const uint8_t *data` to `struct blob` (so the record list and the interpreter text could be data sections and model RAM bytes) made the 13 positional initializers of `blobs_*` fail `-Wmissing-field-initializers` under `-Wextra -Werror`
- **Fix:** each initializer names the member (`, NULL`); no value or behavior changed
- **Files modified:** `tests/video_api.c`
- **Commit:** `91130a5`

**2. [Rule 2 - Missing critical verification] The content check covers all 48 programs, not only the shadowed eight**
- **Found during:** Task 1, after the first mutant batch showed the fuzz missing the x-offset fault that the dedicated cases caught
- **Issue:** the plan shadows stores and checks content for the eight budget-1 programs only, so the forty others could not see geometry faults that behave identically under every call schedule (the cross-budget hash equality cannot)
- **Fix:** the generator's own store timeline gives the registers at every latch, so all programs are checked at budget 4096 at no extra execution cost, and the budget-1 shadow is tied to the timeline; the six non-vacuity groups remain
- **Files modified:** `tests/video_api.c`, `tools/video_reference.py` (one more tag)
- **Commit:** `6a95ca8`

**Points of interpretation (not deviations):** tall programs latch once (a tall frame is always followed by a long field), so 8 of 48 programs contribute one latch each; the mutant batch also ran four extras (X01, X05, X06, X07) beyond M01 to M20; no cost lever was applied because the measured projection fits the budget.

**Total deviations:** 2 auto-fixed (1 blocking build issue, 1 strengthening). **Impact:** none on the evidence level downward; the fuzz is stronger than specified.

## Issues Encountered

- Four parallel builds ran the 25-build mutant batch in 22 to 27 s; the host load average stayed between 9 and 12 throughout the plan, so every timing in 15-BENCHMARK.md is a loaded-host figure.
- The background launcher reported completion when its shell exited, not when the batch ended; the log file and the harness output were read after the batch finished.
- One A/B invocation read 1.105 on the `store_loop` minimum (above the +10% line Phase 14 used) in a series whose A/A runs moved the same ratio by up to 1.049; recorded in 15-BENCHMARK.md with no cause inferred, non-gating.

## Known Stubs

None. No hardcoded empty values, placeholder text or unwired data in the files changed by this plan. No entry was added to `.planning/WINDOWS.md` (no stub, skipped test or unrun verify).

## Threat Flags

None beyond the plan's register. T-15-16 (information disclosure under streamed hostile geometry): 48 programs under ASan and UBSan including a 720 x 576 frame, invariants after every call, content checked against the timeline for every program, the shadowed eight tied to the machine's own retirement, and six non-vacuity groups. T-15-17 (per-call cost with alternating tiny and huge fields): one latch per boundary, the 829,440 bound asserted after every call, runtimes and TIMEOUT recorded. T-15-18 (mutants surviving): control-first harness, exact single-match edits, none survived.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Ready for 15-05 (enrollment): `video_api` has twelve cases and still is not registered with CTest; `tools/check.py` is untouched; the fuzz case prints nothing extra on success (counters only under `-DVIDEO_FUZZ_COUNTS`). Facts: CTest `TIMEOUT 26` for `video_api`; the case checks 69,656,366 in the normal build; the three control flags are unchanged (0.09 to 0.12 s each under the sanitizers); `video_reference.py --check` prints `VID_REF_PASS vectors=84 tags=223` and `--self-test` `VID_REF_SELFTEST_PASS cases=8 known_answers=25`; plan-boundary lanes took 11.23 s (normal) and 14.56 s (sanitizers) with `video_api` not yet in them.
- Cost for 15-05 and 15-06: the sanitizer lane delta is projected at +7.6 s (budget +8 s), so the enrolled measurement decides whether a lever is needed (fuzz programs 48 to 36, budget-1 programs 8 to 4, or the guest's budget-1 schedule in `video_split_invariance`).
- The latch, the register rules and the API remain project-defined and hardware-unverified; nothing here is a hardware, GX or timing-accuracy claim. No blockers.

## Self-Check: PASSED

`tests/video_api.c`, `tools/video_reference.py`, `15-BENCHMARK.md`, the mutation log and this file exist; commits `91130a5`, `6a95ca8` and `6b98c62` are ancestors of HEAD; `git rev-list --count` from the plan base gives 3; `video_api` passes the twelve named cases normal and ASan/UBSan; the reference `--check` and `--self-test` pass; the mutation-log gate, the benchmark gate (path-free) and the lanes gate pass; both canonical lanes passed and their normalized reports equal the baseline; the CTest inventory is 10.

---
*Phase: 15-xfb-scanout-frame-api-and-installed-vi-proof*
*Completed: 2026-11-25*
