---
phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
plan: "01"
subsystem: interpreter-core
tags: [portable-c, public-api, vi-scanout, field-end-latch, yuyv, size-prefixed-output, allocation-failure, baseline-capture]

requires:
  - phase: 14-guest-time-address-windows-and-polled-vi-timing
    provides: homebrew-vi-1 profile, polled VI beam and register table, size-prefixed output pattern, descriptor table, baseline-first practice
provides:
  - gc_query_video, gc_read_video, GC_BUFFER_TOO_SMALL (6), GC_NO_FRAME (7), GC_VIDEO_BLANK, GC_VIDEO_YUYV422 and the 48-byte gc_video_info in the public header, with the frame-contract text
  - field-end latch of the programmed picture on homebrew-vi-1 (vi_boundary reports a field end; machine.c latches in the same advance call, before the next guest instruction)
  - vi_scan_geometry, the pure register-to-geometry rule with the three blank tiers, in src/vi.h
  - capability 7719 on homebrew-vi-1 only (flat 1543 and synthetic 7 unchanged, both refuse GC_CAP_VIDEO)
  - latch buffer as the fourth owned allocation of the VI profile (829,440 bytes), freed with RAM, payload and machine on failure
  - tests/video_api.c with video_geometry and video_layout_caps, built in both lanes and not registered with CTest
  - gitignored pre-phase baseline in build-phase15-baseline/ reused by every later Phase 15 plan
affects: [15-02, 15-03, 15-04, 15-05, 15-06, 16-vi-follow-on]

# Actuals (#2632): chars/4 over the added and removed lines of the three production commits (header, src, tests, CMake, tools)
actuals:
  tokens: 9654
  tasks: 3
  commits: 3
plan_head_before: 111e41c3fddbde6ae9532d89ea9c2bb0be626cdc
plan_head_after: 68eb6d58f21938397b52d1d4d4e19338a1adc317

tech-stack:
  added: []
  patterns:
    - "Capture the pre-phase canonical reports, symbol list and A/A bench before the first edit; compare normalized reports (drop timings and the two digests that change with any core edit) at the plan boundary"
    - "Latch at the single boundary site: read the boundary tick and the pre-flip parity before vi_boundary, latch only when it returns 1 and the buffer exists"
    - "Pure pointer-free geometry helper with tiered blanks; all arithmetic on masked fields and the extent formed in uint64_t before any pointer exists"
    - "One shared gate (video_gate) for both frame calls: NULL arguments, capability before struct_size is read, exact struct_size, then no frame"
    - "Video lifecycle steps added to an existing allocation case through a helper, so the exact-set allocation inventory stays unchanged"

key-files:
  created:
    - tests/video_api.c
  modified:
    - include/gamecubicle/gamecubicle.h
    - src/vi.h
    - src/machine.c
    - CMakeLists.txt
    - tests/allocation_api.c
    - tests/time_mmio_api.c
    - tools/time_reference.py

key-decisions:
  - "OQ-1 acknowledged and implemented as CONTEXT line 29 states it (the stale copy inside RESEARCH loses): the TOP-left high half's page-offset flag (bit 12) and x-offset (bits 11:8) govern BOTH parities; all 24 base bits are used (field = ((hi & 0xFF) << 16) | lo; address = flag ? field << 5 : field); the bottom-left high bits 12:8 are stored and ignored; a nonzero top x-offset is a mode failure. Project-defined and hardware-unverified; the vectors that pin the divergent cases (top 1 / bottom 0 and the reverse) land in 15-02"
  - "Public names, values and layout follow CONTEXT [Public frame API] verbatim; the research's optional maximum-size constants are NOT added (not in the CONTEXT name set); consumers size buffers from required_bytes, and the header carries no static assertion (extern C guards), the layout assertions live in src/machine.c and tests/video_api.c"
  - "Latch placement: at = m->vi.next_tick and the pre-flip parity are read before vi_boundary; the latch runs only when it returns 1 and m->video is non-NULL; field_serial = m->vi.fields after the call and latch_tick = at"
  - "Allocation order on the VI profile is payload 1, machine 2, RAM 3, latch 4 (only when the descriptor row has GC_CAP_VIDEO); the latch failure frees RAM, payload and machine; gc_reset clears only video_valid, so no video call and no reset allocates"
  - "Internal names (reversible): gc_vi_scan {blank, width, height, stride_bytes, required_bytes, base, step}, vi_scan_geometry, GC_VIDEO_LATCH_BYTES = 829,440 in src/vi.h; machine members video, video_info, video_valid; video_latch GC_NOINLINE; video_gate shared by both public calls"
  - "Both video-lifecycle assertions of the allocation variant live in a helper called by alloc_ex_lifecycle rather than a new case, because ALLOCATION_REQUIRED is an exact set that tools/check.py (not touched in this plan) owns"

patterns-established:
  - "Mutation probes: delete the compiled object files (and the test executables) after every restore, not just touch the source"
  - "Tag every closed-form literal once through a named macro (FIELD_RETIRED, FIELD_TICKS, PIC_WIDTH and so on) so a later reference tool derives each id exactly once"

requirements-completed: [VI-03, FRAME-01, FRAME-02, PKG-02]

coverage:
  - id: D1
    description: "A homebrew-vi-1 guest that programs the left bases at physical 0x00100000 / 0x00100500, stride 0x2850 and DCR 0x0001 gets, at the first field end (2,702,700 retired), the exact closed-form frame description (flags 0, YUYV, 640 x 240, stride 1280, 307,200 bytes, parity 0, serial 1, latch_tick 8,108,100) and exactly those latched bytes through gc_read_video; before the field end both calls return GC_NO_FRAME; the second field is serial 2, parity 1, latch_tick 16,216,200 and all zero"
    requirement: "VI-03, FRAME-01"
    verification:
      - kind: integration
        ref: "./build/video_api case video_geometry (normal, and ASan/UBSan in build-sanitizers): passed, 618,439 checks"
        status: pass
      - kind: other
        ref: "scratch mutants of src/vi.h and src/machine.c (bottom field reading the top base, forced serial) detected by video_geometry; two allocation mutants detected by allocation_api"
        status: pass
    human_judgment: false
  - id: D2
    description: "Layout and value pins (48 bytes, offsets 32 and 40, statuses 6 and 7, GC_CAP_VIDEO 32), capability 7719 on homebrew-vi-1 and refusal by flat (1543) and synthetic (7), capability refusal before the struct_size check, NULL machine or info invalid on every profile, and poison-fill postconditions (info, buffer and machine state byte-identical after each refusal)"
    requirement: "FRAME-01, FRAME-02"
    verification:
      - kind: integration
        ref: "./build/video_api case video_layout_caps (normal and ASan/UBSan): passed, 549 checks; a mutant that checks struct_size before the capability is detected"
        status: pass
    human_judgment: false
  - id: D3
    description: "The latch buffer is the only new allocation: four owned allocations on homebrew-vi-1 and three on the flat profile; a failure at each index frees everything (outstanding count back at baseline); the frame API, reset and the latching advance make zero attempts; a failed replacement keeps frame and serial; reset and a successful replacement give GC_NO_FRAME"
    requirement: "PKG-02"
    verification:
      - kind: integration
        ref: "./build/allocation_api cases alloc_ex_constructor and alloc_ex_lifecycle (normal and ASan/UBSan): passed; exact eight-name inventory unchanged; leak and stale-flag mutants detected"
        status: pass
    human_judgment: false
  - id: D4
    description: "The public header states the frame contract: a frame is one latched field, raw YUYV with no color conversion, field-end snapshot not tear-accurate, serial and latch_tick meaning, exact struct_size, validation order, the single BUFFER_TOO_SMALL info-write carve-out, blank-is-not-black, and the four non-claims; both TIME-03 phrases are kept and no unsettled constant is added"
    requirement: "FRAME-02"
    verification:
      - kind: other
        ref: "grep of the six exact phrases plus never hardware cycles, model_version, GUEST_TIME|MMIO|VIDEO and GC_BUFFER_TOO_SMALL; check.docs() passes; zero static assertions and no GC_VIDEO_MAX in the header"
        status: pass
    human_judgment: true
    rationale: "The checks prove the exact phrases and the section inventory are present, not that the prose is accurate and complete; accuracy review belongs to the phase review and the 15-06 documentation pass"
  - id: D5
    description: "At the plan boundary both canonical lanes pass, normalized reports equal the pre-phase baseline (allocation_cases 8, time_cases 16), the CTest inventory is still 10, and the exported symbols are the 18-line baseline plus exactly gc_query_video and gc_read_video"
    requirement: "PKG-02"
    verification:
      - kind: other
        ref: "python3 tools/check.py --build-dir build; python3 tools/check.py --build-dir build-sanitizers --sanitizers; normalized-report comparison against build-phase15-baseline; nm symbol diff; ctest -N"
        status: pass
    human_judgment: false

# Metrics
duration: 8min
completed: 2026-11-25
status: complete
---

# Phase 15 Plan 01: Field-end latch and raw frame API Summary

**homebrew-vi-1 now latches the guest-programmed picture at every field end and returns it through gc_query_video / gc_read_video as raw YUYV (capability 7719), proven end to end by a hand-assembled guest, with the pre-phase baseline captured first and both canonical lanes still green.**

## Performance

- **Duration:** 8 min (about 494 s wall clock including the baseline runs)
- **Started:** 2026-11-25T14:40:27Z
- **Completed:** 2026-11-25T14:48:41Z (last task commit; metadata commits follow)
- **Tasks:** 3 of 3
- **Files modified:** 8 tracked files plus the new tests/video_api.c

## Baseline evidence (captured before the first edit)

- **Baseline commit (BASE_REV):** `111e41c3fddbde6ae9532d89ea9c2bb0be626cdc` (a docs-only head over the code state the plan names as 577212f). Both canonical lanes passed there; reports kept in the gitignored `build-phase15-baseline/` with the 18-line symbol list, three normal and three sanitizer runs and the load record (`load-runs.txt`, six lines).
- **A/A benchmark (noise floor, non-gating, OQ-4):** `tools/bench.py --rev BASE_REV --tree .` with identical code on both sides, 3 rounds x 9 samples, load averages 11.58 9.83 9.78 before and 11.77 9.90 9.80 after (loaded shared host, one macOS arm64 machine). Minimum / median ns, A then B: surface 5083 / 5625 then 5125 / 5250 (min ratio 1.008, median ratio 0.933); store_loop 2,416,542 / 2,664,333 then 2,384,875 / 2,610,542 (min ratio 0.987, median ratio 0.980). So on this host two identical trees differ by up to about 1% on the minimum and 7% on the median; any later slowdown claim below that is noise. The tool does not run a homebrew-vi-1 machine, so it cannot see the latch cost; the post-latch measurement belongs to later plans.
- **Plan-boundary canonical timings (single runs, loaded host, load average 8.99 9.82 9.86):** normal lane total 16.9 s against 12.0 s for baseline run 1; the difference is mostly the recompile of the changed core (build 2.6 s against 0.25 s) and the larger native stage (8.1 s against 5.6 s). No cause is inferred from one run; the 15-06 cost bound compares minima of three runs per lane.

## Accomplishments

- Public header: GC_BUFFER_TOO_SMALL and GC_NO_FRAME appended (6, 7), GC_VIDEO_BLANK, GC_VIDEO_YUYV422, the 48-byte gc_video_info (eight uint32_t then two uint64_t, no enum member) and the two const functions, with the frame-contract block and the exact phrases `field-end snapshot, not tear-accurate`, `no color conversion`, `XFB scanout, not GX/EFB`, `no calibrated color`, `no hardware timing` and `no interrupts, SI, audio or PAL` beside the kept `never hardware cycles` and `model_version`.
- `vi_boundary` returns 1 exactly at a field end; `vi_scan_geometry` implements the pinned rule and the three blank tiers (mode and bounds report zero geometry, address and extent report geometry) with the extent formed in uint64_t before any pointer.
- `machine.c` owns the latch buffer (fourth allocation, VI profile only), latches at the single boundary site with the pre-flip parity and the boundary's own tick, and implements both API calls through one shared gate; capability 7719 is static on homebrew-vi-1.
- `tests/video_api.c` (new): `video_geometry` (the tracer) and `video_layout_caps`; built by both lanes with strict C17 flags and sanitizer compile and link lines, deliberately not registered with CTest until 15-05.
- Existing pins moved on purpose: `CAPS_VI` and the time reference to 7719 together, the VI union refusal to a non-capability bit, and the allocation variant to four attempts for the VI profile (three for flat).

## Task Commits

1. **Task 1: Baseline, header, helper, latch, API and the tracer test** - `a8f2e2e` (feat)
2. **Task 2: Layout, capability and refusal pins and latch-buffer lifecycle** - `b74878a` (test)
3. **Task 3: Frame-contract header text and plan-boundary equivalence** - `68eb6d5` (docs)

**Plan metadata:** recorded in the two docs commits that follow this file (SUMMARY, then STATE and ROADMAP).

## Files Created/Modified

- `include/gamecubicle/gamecubicle.h` - status values, video constants, gc_video_info, the two functions and the frame contract
- `src/vi.h` - vi_boundary return value, GC_VIDEO_LATCH_BYTES, gc_vi_scan and vi_scan_geometry
- `src/machine.c` - latch buffer, video_latch, video_gate, both API functions, capability row, layout static assertions
- `tests/video_api.c` - new public-API executable (video_geometry, video_layout_caps)
- `CMakeLists.txt` - video_api target, sanitizer compile and link lines, no CTest registration
- `tests/allocation_api.c`, `tests/time_mmio_api.c`, `tools/time_reference.py` - deliberate 7719 and four-attempt pins

## Decisions Made

See `key-decisions` above. The OQ-1 acknowledgment is the one that matters downstream: the geometry helper reads the page-offset flag and x-offset only from the top-left high half and applies them to both parities. This is the CONTEXT rule (line 29); the "Locked Decisions" copy inside 15-RESEARCH.md still carries the older per-register wording and is stale on this point. The rule is project-defined and hardware-unverified, and 15-02 owns the hand vectors for top 1 / bottom 0 and top 0 / bottom 1.

Tags pinned in `tests/video_api.c` for the 15-02 reference tool to derive: `vid_field_retired`, `vid_field_ticks`, `vid_field2_ticks`, `vid_width`, `vid_height`, `vid_row_bytes`, `vid_frame_bytes`, `vid_caps_vi`, `vid_struct_size`, `vid_off_serial`, `vid_off_tick`, `vid_status_too_small`, `vid_status_no_frame` (13 ids, one tag each).

## Deviations from Plan

None - plan executed exactly as written. Two points of interpretation, neither a deviation: the Task 2 lifecycle assertions live in a helper that `alloc_ex_lifecycle` calls (the plan says "append the video steps ... after the existing assertions" and "case names stay unchanged"), and the canonical lanes ran in Task 1 (baseline) and Task 3 (boundary) only, the documented exception to the cheap-checks-first rule.

**Total deviations:** 0.

## Issues Encountered

- A first mutation probe appeared to leave a mutant undetected and a restored tree appeared to still fail. Cause: the incremental build did not rebuild the object or relink the test executable after a source edit that landed within the same second as the previous build output. Resolution: delete `machine.c.o` (both libraries) and the test executables after each mutation and after each restore; re-run showed the unmutated tree passing and every probed mutant detected (bottom field reading the top base, forced field serial, stale valid flag after reset, RAM leak on latch-allocation failure, struct_size checked before the capability). Not a core defect and no edit to the tree; recorded for the later mutation plan (15-04).
- The `video_api` bench-related cost is not yet measurable: `tools/bench.py` does not run a homebrew-vi-1 machine (carried from Phase 14), so the latch cost is covered by later plans, not this one.

## Known Stubs

None. No hardcoded empty values, placeholder text or unwired data in the files changed by this plan.

## Threat Flags

None beyond the plan's threat register. The new public functions and the latch copy are exactly the surfaces T-15-01 to T-15-06 cover: extent and base are checked in uint64_t before a pointer exists (T-15-01, T-15-02), exactly required_bytes are written and only after cap >= required_bytes with a 64-byte 0xA5 tail checked untouched (T-15-03), blank frames synthesize zeros (T-15-04), the fixed validation order and poison-fill checks cover refusals (T-15-05), and a failure at allocation attempt 4 leaves the outstanding count at baseline (T-15-06). Hostile-register matrices and fuzz are 15-02 and 15-04.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Ready for 15-02: the latch, both API functions, the `video_api` executable and the pinned tag ids exist; the hand matrices (blank tiers, page-offset vectors, extent edge trio, timing and split invariance) and `tools/video_reference.py` are next.
- `video_api` is not registered with CTest and `tools/check.py` is untouched, so the canonical gate stays green; enrollment is 15-05.
- No blockers.

## Self-Check: PASSED

All eight changed source files, `tests/video_api.c`, the baseline directory contents and this file exist; commits `a8f2e2e`, `b74878a` and `68eb6d5` are ancestors of HEAD; the CTest inventory is 10; both canonical lanes passed at the plan boundary; the exported symbols are the 18-line baseline plus `gc_query_video` and `gc_read_video`.

---
*Phase: 15-xfb-scanout-frame-api-and-installed-vi-proof*
*Completed: 2026-11-25*
