---
phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
plan: "02"
subsystem: verification-evidence
tags: [independent-reference, tagged-literals, hand-assembled-guests, frame-api, field-end-latch, page-offset-rule, planted-mutants]

requires:
  - phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
    provides: "Plan 15-01: the field-end latch, gc_query_video / gc_read_video, vi_scan_geometry, tests/video_api.c with video_geometry and video_layout_caps, the gitignored baseline directory"
provides:
  - tools/video_reference.py, an independent stdlib derivation of 172 tagged values (71 vectors) with --check and --self-test
  - six more video_api cases (eight in total): video_arg_order, video_lifecycle, video_blank_matrix, video_poff_rule, video_extent_edges, video_latch_timing
  - 42 hand-assembled hostile-geometry scenes whose expected kind, required size and source address are reference-derived and whose register halves the reference checks
  - a DOL builder with data sections and a closed-form pattern memory model for hand guests
  - 14 planted mutants of the 15-01 code, all detected, plus 7 extras, and two equivalents confirmed to survive
affects: [15-03, 15-04, 15-05, 15-06]

# Actuals (#2632): chars/4 over the added and removed lines of the four production commits (tools and tests only)
actuals:
  tokens: 20412
  tasks: 4
  commits: 4
plan_head_before: 4084cfba4ad7cbe70b71f232a08e2582ec7eda7f
plan_head_after: 9a9a2cbf0e41df9efea2785499bc0bc3dfb075bd

tech-stack:
  added: []
  patterns:
    - "Table-driven hostile scenes: a row is eight register halves plus a data-section set; the reference composes the halves from a stated intent per row, checks the C row against them, and derives the tagged expected kind, required size and source address"
    - "Closed-form pattern memory model: byte(i) = ((i + seed) * 2654435761) >> 24 over the offset inside a data section, so a latched byte names the source address it came from"
    - "Delay-loop placement: lis/ori/mtctr plus a branch-to-self bdnz places the next store at an exact retired index (straight-line words before the loop, then the loop count)"
    - "Mutant harness on git archive HEAD copies: control first, one textual replacement matching exactly once, 60 s timeout counted as detected, every failing case recorded"

key-files:
  created:
    - tools/video_reference.py
  modified:
    - tests/video_api.c

key-decisions:
  - "The reference imports tools/time_reference.py read-only by explicit path for the NTSC anchors, EQU/PRB/PSB constants and the VI field layouts (the plan allowed it; both are in-repo, stdlib-only, independently verified); it has its own geometry(), scene table and tag derivations and no os/subprocess/ctypes/socket/urllib/http import"
  - "A scene row is tied to the reference twice: the reference states the intended kind per parity and fails if its own geometry() disagrees, and --check fails if the C row programs register halves other than the ones composed from the intent (VID_REF_ROW_MISMATCH)"
  - "A flagged base is stored shifted right by 5 and an unflagged base as is; a bottom register that the top flag governs is given as an explicit raw field, because flag 0 beside a flagged top is the pre-shifted libogc layout"
  - "Timing registers apply at the next field start and picture registers are read at the field end: the mid-field active-lines case latches height 100 at the nominal first field end and then fields of 245 half-lines (retired 3,963,960 and 5,225,220, ticks 11,891,880 and 15,675,660)"
  - "Mutants whose removal leaves a variable unused must keep it used (a mask of 0, a preserved parameter), because the strict build is -Werror; a build error is a harness fault, never a detection"

patterns-established:
  - "Poison the info before every query, including the one that expects GC_NO_FRAME: an uninitialised struct_size is GC_INVALID_ARGUMENT, not GC_NO_FRAME"
  - "Record every detecting case per mutant, not only the first in table order, so a dedicated case can be seen to carry its mutant"

requirements-completed: [VI-03, FRAME-01, FRAME-02]

coverage:
  - id: D1
    description: "tools/video_reference.py derives every tagged literal of tests/video_api.c (172 tags, 71 vectors) from the register layouts, the pinned geometry rule and the NTSC anchors without emulator bytes, and its self-test rejects a flipped literal, a renamed tag, an unknown tag, a duplicated tag and a changed scene-row register half"
    requirement: "VI-03"
    verification:
      - kind: other
        ref: "python3 -I tools/video_reference.py --check tests/video_api.c (VID_REF_PASS vectors=71 tags=172); --self-test (VID_REF_SELFTEST_PASS cases=5 known_answers=18); AST import gate; changed 2702700 literal rejected"
        status: pass
    human_judgment: false
  - id: D2
    description: "FRAME-01: every argument combination of both calls follows the fixed order (NULL, capability, struct_size, NO_FRAME, then the buffer rules); only GC_OK and the read's GC_BUFFER_TOO_SMALL write info; every other status leaves the 0xA5 info and buffer and the machine byte-identical; reset and a successful replacement clear the frame and restart the serial; a failed replacement keeps frame, serial and run; a never-queried peer ends in the same state"
    requirement: "FRAME-01"
    verification:
      - kind: integration
        ref: "./build/video_api cases video_arg_order (14,140,047 checks) and video_lifecycle (327,642 checks): passed, normal and ASan/UBSan; mutants X01 to X04 detected"
        status: pass
    human_judgment: false
  - id: D3
    description: "VI-03: guest misprogramming gives a flagged blank frame with GC_OK, never an API error and never an out-of-bounds read; mode and bounds failures report zero geometry, address and extent failures keep it, the first failing tier decides; the extent trio at the RAM end, the exact-extent double field (top 0x0176A000, bottom top + 1280 valid, top + 1312 blank), 720 x 576 and stride 0 behave as the closed forms say"
    requirement: "VI-03"
    verification:
      - kind: integration
        ref: "./build/video_api cases video_blank_matrix (26 scenes), video_poff_rule (8) and video_extent_edges (8): passed, normal and ASan/UBSan (the 829,440-byte pictures run under the sanitizers)"
        status: pass
    human_judgment: false
  - id: D4
    description: "The page-offset rule (the top-left flag and x offset govern both parities, all 24 bits, bottom flag ignored) is pinned by hand vectors P1 to P7 and reference known answers"
    requirement: "VI-03"
    verification:
      - kind: integration
        ref: "video_poff_rule passed; mutants M02 (lost shift) and M03 (per-register flag) detected by it"
        status: pass
    human_judgment: true
    rationale: "The rule is project-defined and hardware-unverified (two public sources differ on which register carries the flag): the vectors show the code follows the rule, not that hardware does"
  - id: D5
    description: "Latch timing: serial s appears at exactly 2,702,700 x s retired with latch_tick 8,108,100 x s and parity (s - 1) mod 2, with no gap across 4096-instruction calls; a store after a latch changes RAM but not the latched frame until the next field of that parity; a base store after the previous wrap applies to the field ending now; a mid-field active-lines store gives that height; one-half-line fields advance the serial every 5,148 retired"
    requirement: "VI-03"
    verification:
      - kind: integration
        ref: "./build/video_api case video_latch_timing (720,243 checks): passed, normal and ASan/UBSan"
        status: pass
    human_judgment: false
  - id: D6
    description: "Fourteen planted mutants are detected after an unmutated control; both canonical lanes pass at the plan boundary with normalized reports equal to the baseline and the CTest inventory unchanged at 10"
    requirement: "VI-03, FRAME-01"
    verification:
      - kind: other
        ref: "build-phase15-baseline/mutations-15-02.log (CONTROL passed, M01 to M14 detected, no survivor); python3 tools/check.py --build-dir build; python3 tools/check.py --build-dir build-sanitizers --sanitizers; normalized-report comparison"
        status: pass
    human_judgment: false

# Metrics
duration: 13min
completed: 2026-11-25
status: complete
---

# Phase 15 Plan 02: Independent video reference, hostile-geometry matrices and latch timing Summary

**tools/video_reference.py now derives 172 tagged values of tests/video_api.c without emulator bytes, six more hand-assembled cases (eight in total) pin the frame API order, the blank tiers, the page-offset rule, the exact RAM-end extent and the latch timing, and all fourteen planted mutants of the 15-01 code are detected; the 15-01 code needed no change.**

## Performance

- **Duration:** 13 min (786 s wall clock)
- **Started:** 2026-11-25T14:57:49Z
- **Completed:** 2026-11-25T15:11:00Z (last task commit 15:10; metadata commits follow)
- **Tasks:** 4 of 4
- **Files:** 1 new tracked file (`tools/video_reference.py`) and 1 modified (`tests/video_api.c`, 884 lines added); `src/` untouched

## Accomplishments

- **Reference (Task 1, a tracer):** `tools/video_reference.py` (stdlib only, imports `tools/time_reference.py` read-only for the NTSC anchors and register layouts) has its own `geometry()` (tiers mode, bounds, extent; top flag governs both parities; all 24 bits), the latch schedule, the capability bit table, the scene table and the timing derivations. `--check` prints `VID_REF_PASS vectors=71 tags=172`; `--self-test` prints `VID_REF_SELFTEST_PASS cases=5 known_answers=18` (flipped literal, renamed tag, unknown tag, duplicated tag, changed scene-row register half; the known answers include hand-written register halves for P1 to P6). Eight untagged spec literals of 15-01 (capability sums 7 and 1543, the status 5, `GC_CAP_VIDEO`, the blank flag, the format and the tracer stride and bottom base halves) are now tagged.
- **Validation order and lifecycle (Task 2):** `video_arg_order` runs a table over NULL machine, NULL info, five wrong sizes, every buffer and capacity rule, before the first field end, with a latched frame and with a latched zero-size blank (read with a NULL buffer). `video_lifecycle` covers reset, successful and failed replacement (malformed, wrong format, unsupported format, NULL), double reads, a never-queried peer machine across calls of 4096, 17 and 1 retired, and two machines latching independently.
- **Hostile geometry (Task 3):** 26 blank-matrix scenes (every mode bit, width 0/46/45, height 0/577/576, odd base, 2 mod 4 base, base at, past and far beyond the RAM end, four precedence trios, a blank after a valid frame), 8 page-offset scenes (P1 to P7) and 8 extent scenes (RAM end minus 32, exact, plus 32; the exact-extent double field and its +32 neighbour; 720 x 576 anywhere and at the RAM end; stride 0). A zero-size blank reads with a NULL buffer in every blank scene.
- **Latch timing (Task 4):** exact placement of serials 1 to 4 (one instruction earlier the previous serial is still latched), no gap and the boundary's own tick across 4096-calls, the late-write control, the live base flip, the mid-field active-lines store and 100 one-half-line fields.
- **Mutants (Task 4):** control first, then M01 to M14 all detected (table below), seven extras detected, and the two documented equivalents confirmed to survive.

## Mutant table

Harness: `git archive HEAD` copies under the gitignored `build-phase15-baseline/mutations/`, one textual replacement matching exactly once, strict Release build of `video_api` only, 60 s run timeout counted as detected (no timeout occurred). Log: `build-phase15-baseline/mutations-15-02.log` (first line `CONTROL passed`). Every failing case is listed.

| Id | Mutation | Detected by |
|----|----------|-------------|
| M01 | parity base swapped (top field reads the bottom base) | video_geometry, video_lifecycle, video_blank_matrix, video_poff_rule, video_extent_edges, video_latch_timing |
| M02 | page-offset shift lost | video_blank_matrix, video_poff_rule, video_extent_edges |
| M03 | per-register page-offset flag | video_poff_rule, video_extent_edges |
| M04 | extent comparison off by one (`>=`) | video_extent_edges |
| M05 | extent as height x step | video_extent_edges |
| M06 | odd-base check removed | video_blank_matrix |
| M07 | horizontal-scale check removed | video_blank_matrix |
| M08 | x-offset check removed | video_blank_matrix, video_poff_rule |
| M09 | a blank read returns the latch bytes | video_blank_matrix, video_extent_edges |
| M10 | copy one row short | video_blank_matrix, video_poff_rule, video_extent_edges, video_latch_timing |
| M11 | serial minus one | six cases (every case that reads a serial) |
| M12 | latch with the post-flip parity | six cases |
| M13 | latch_tick replaced by the clock at the query | seven cases, including video_arg_order |
| M14 | latch bytes not refreshed when a frame is already valid | video_geometry, video_blank_matrix, video_poff_rule, video_extent_edges, video_latch_timing |
| X01 | NO_FRAME checked before struct_size | video_layout_caps, video_arg_order |
| X02 | gc_read_video writes info before the NULL-buffer refusal | video_arg_order |
| X03 | BUFFER_TOO_SMALL copies pixels | video_arg_order |
| X04 | gc_reset keeps the frame valid | video_lifecycle |
| X05 | copy steps rows by stride_bytes instead of the picture step | video_extent_edges |
| X06 | width bound `>= 720` | video_blank_matrix, video_extent_edges |
| X07 | height bound `>= 576` | video_blank_matrix, video_extent_edges |

**Equivalents (documented, not claimed tested by the cases):** `latch_tick` from `m->ticks` instead of the boundary tick `at` (a boundary tick is a multiple of 36 and a slice ends exactly at the deadline, so the two are equal on every public-API run; the seam-only tick setter is the one place they can differ), and `required_bytes` from `width * 2 * height` instead of `stride_bytes * height`. Both were run as extra mutants (`E01`, `E02`, scratch log outside the repository) and survived as predicted; the survival is the evidence for the equivalence claim, not a gap.

## Task Commits

1. **Task 1: Independent reference end to end (tracer)** - `9c310a5` (test)
2. **Task 2: Validation order, refusal postconditions and lifecycle** - `faf8954` (test)
3. **Task 3: Blank tiers, page-offset rule and exact extent edges** - `3589a6e` (test)
4. **Task 4: Latch point, serial, tick, live registers and short fields** - `9a9a2cb` (test)

**Plan metadata:** recorded in the two docs commits that follow this file (SUMMARY, then STATE and ROADMAP).

## Files Created/Modified

- `tools/video_reference.py` - new; `--check`, `--self-test`, markers `VID_REF_PASS`, `VID_REF_SELFTEST_PASS`, `VID_REF_ERROR`
- `tests/video_api.c` - six cases, the DOL data-section builder, the scene tables, the pattern memory model and the delay-loop placement helper

## Decisions Made

See `key-decisions` above. The two that matter downstream: a scene row is checked against the reference twice (intent versus derived kind, and the row's register halves versus the composed ones), so 15-04's fuzz seam and the 15-03 guest cases can reuse the pattern memory model and the scene runner; and every picture register is read at the field end while the timing registers apply at the next field start, which the mid-field case pins numerically.

## Deviations from Plan

None - plan executed exactly as written. Points of interpretation, none of them deviations: the plan's "the reference may import time_reference" was used; the self-test has five mutation cases (the plan required at least four) and eighteen known answers (at least five); two reference authoring errors and one test authoring error were fixed before any commit (see Issues Encountered); no 15-01 code defect was found, so `src/vi.h` and `src/machine.c` are unchanged.

**Total deviations:** 0.

## Issues Encountered

- **Reference authoring errors (fixed before commit):** the first scene table used one base convention for the unflagged bottom register beside a flagged top (the libogc pre-shifted layout needs an explicit raw field), and a far-base constant had the shift written the wrong way round; `scene_regs` then rejected both with "a flagged base is a multiple of 32" and "base field is 24 bits", which is the reference guarding itself.
- **Test authoring error (fixed before commit):** the first `video_latch_timing` run queried into an uninitialised `info` before the expected `GC_NO_FRAME`; the uninitialised `struct_size` is `GC_INVALID_ARGUMENT`, which is the contract working. The info is now poisoned before every such query.
- **Harness fault (fixed before the final log):** the first M07 replacement removed the only use of `hsr`, so the strict build failed with an unused variable. A build error is never a detection; the replacement now masks the term with 0 and the same note applies to the equivalent `latch_tick` variant.
- Evidence the matrices are not vacuous: all fourteen mutants and seven extras fail at least one case, and every blank scene is also read through a zero-length NULL buffer or a guarded exact-capacity buffer.

## Known Stubs

None. No hardcoded empty values, placeholder text or unwired data in the files changed by this plan.

## Threat Flags

None beyond the plan's register. T-15-07 (information disclosure at RAM edges): the edge trio, the exact-extent and +1312 cases, the base-beyond-RAM and 0xFFFFFF rows, the 829,440-byte pictures under ASan/UBSan, mutants M04 and M05. T-15-08 (refusals writing outputs): the poison-fill table over every argument combination plus the machine-state and peer comparisons, mutants X01 to X04. T-15-09 (expected values copied from emulator output): every spec-derived literal is tagged and derived by the reference, with the changed-literal control and the five self-test mutations. T-15-10 (one-half-line fields): 100 one-half-line fields with zero-size blanks and no serial gap.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Ready for 15-03 (the original compiled guest): the reference, the scene runner, the pattern memory model and the delay-loop helper exist in `tests/video_api.c`; `video_api` is still not registered with CTest and `tools/check.py` is untouched, so the canonical gate stays green (both lanes pass; normalized reports equal the baseline; CTest inventory 10).
- Facts for later plans: `video_api` runs in about 0.5 s normal and 1.4 s under ASan/UBSan on this loaded host (load average 20+ during the lanes); the plan-boundary lanes took 12.6 s (normal) and 14.8 s (sanitizers); the latch is correct for a 720 x 576 picture at the very end of the RAM; `tools/video_reference.py` reads `tests/video_api.c` by path only, so 15-03 and 15-04 add tags and scene rows to the same two files; the OQ-1 rule vectors that 15-01 deferred are now in place.
- No blockers.

## Self-Check: PASSED

`tools/video_reference.py`, `tests/video_api.c`, the mutation log and this file exist; commits `9c310a5`, `faf8954`, `3589a6e` and `9a9a2cb` are ancestors of HEAD; `git rev-list --count` from the plan base gives 4; `video_api` passes eight named cases normal and ASan/UBSan; `--check` and `--self-test` pass; the mutation log gate passes; both canonical lanes passed and their normalized reports equal the baseline.

---
*Phase: 15-xfb-scanout-frame-api-and-installed-vi-proof*
*Completed: 2026-11-25*
