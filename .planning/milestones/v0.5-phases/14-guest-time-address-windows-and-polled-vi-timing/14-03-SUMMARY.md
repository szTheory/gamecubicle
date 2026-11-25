---
phase: 14-guest-time-address-windows-and-polled-vi-timing
plan: "03"
subsystem: interpreter-core
tags: [portable-c, vi-beam, slice-to-deadline, polled-timing, split-invariance, misprogramming, closed-form-vectors, benchmark]

requires:
  - phase: 14-guest-time-address-windows-and-polled-vi-timing
    provides: "14-01 model ticks (K = 3) and the timed flag; 14-02 the address windows, the 34-half VI register file, vi_read16 with the computed DPV and DPH and the DI-high write rule"
provides:
  - the polled VI beam in src/vi.h (vi_latch, vi_boundary, vi_reset latching the reset registers), with HLW clamp [342, 511] else 429, field length [1, 2047] else 525, the one-boundary-per-call static assertion and the 59.94 Hz integer anchor
  - the slice-to-deadline outer loop in gc_advance around the unchanged single step() call site (the untimed profiles run one slice of the whole budget)
  - DPV, DPH and the four DI interrupt statuses that follow model time, closed-form and split-invariant
  - four new time_mmio_api cases (15 in total) with 77 new tagged literals for the 14-04 reference script
  - 14-BENCHMARK.md, the dated local A/B record against the pre-phase core
affects: [14-04, 14-05, 14-06, 15-vi-scanout]

# Actuals (#2632): chars/4 over the added lines of the src, include, tests and CMake diff from plan_head_before to plan_head_after
actuals:
  tokens: 11287
  tasks: 3
  commits: 3
plan_head_before: f604c21a7bd81c2fbeed4aacfeab87818b93a3cd
plan_head_after: c0c3bae9ab8fe246a9e43825dce79f33a72eed82

tech-stack:
  added: []
  patterns:
    - "Observe-before, accumulate-after with eager slicing: the slice ends at the instruction whose end tick reaches next_tick, the boundary is processed once with its own tick, so an instruction that starts at tick >= T sees the boundary at T"
    - "Exact-count method for every pinned retired count: calls of min(cap, N - retired), the control state at N - 1 and the exit state at N read through the public registers and guest time"
    - "A word read (lwz) of DPV and DPH gives one consistent beam sample; the host samples at a fixed loop phase so consecutive samples are exactly one call of ticks apart"
    - "Each misprogramming run is one machine: the exact method to the field start, whole 4096 calls to the last call, which is split as N - 1 and 1; the call count from the field start is pinned and bounded"

key-files:
  created:
    - .planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-BENCHMARK.md
  modified:
    - src/vi.h
    - src/machine.c
    - tests/time_mmio_api.c

key-decisions:
  - "The beam latches HLW from HTR0 low (clamp [342, 511], else 429) and the field length from VTR and VTO or VTE by parity (clamp [1, 2047], else 525) only at reset and at each field start; the five timing registers read back at once, HTR0 high and HTR1 have no timing consumer yet"
  - "DI0..DI3 VCT/HCT compare live on entering each half-line against the latched width; INT status is set whatever ENB says and a store can only clear it; the compare is not evaluated at tick 0 (project-defined, hardware-unverified)"
  - "The beam free-runs from tick 0 with DCR.ENB = 0 at reset; disabled means scanout not enabled (Phase 15 gates scanout on ENB), not that polled time stops (third documented deviation)"
  - "gc_advance keeps exactly one step() call site: the outer loop only chooses the slice end (ceil(room / 3) when the deadline falls inside the remaining budget) and calls vi_boundary once with an if, never a while"

patterns-established:
  - "Mutation-check each new case with scratch copies of src/ before committing; a mutant that cannot be detected is recorded as equivalent with its reason instead of weakening the case"
  - "Add a vector for every surviving non-equivalent mutant (here: field length 2047 and 2048, the latched width in the second field, a status with ENB clear)"

requirements-completed: [VI-02, TIME-02]

coverage:
  - id: D1
    description: "DPV and the DI interrupt status follow model time with the closed forms: DPV poll leaves after exactly 20,597 retired with r3 = 3 (controls at 20,594, 20,595 and 20,596 show the corrected states); INT0 poll leaves after exactly 10,299 (read at tick 30,888), clears on a store with bit 15 clear and re-sets at 16,247,088 (5,415,701 retired); the second field starts at 8,108,100 with DPV 263; the frame wraps at 16,216,200 with DPV 525 in the last two half-lines and 1 after; DPV advances with DCR ENB = 0"
    requirement: "VI-02"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api case vi_timing_closed_form (4,780 checks; normal and ASan/UBSan): passed"
        status: pass
      - kind: other
        ref: "35 of 40 scratch mutants of the beam and the slicing detected (off-by-one slice end, > for >=, no slicing, clamp edges, parity, HCT compare, K = 2, divisor 8, DPV and DPH formulas); the 5 survivors are equivalent and listed below"
        status: pass
    human_judgment: false
  - id: D2
    description: "At most one half-line boundary is processed per advance call: INT0 and INT1 on adjacent half-lines appear in successive calls, the static assertion ties K x 4096 = 12,288 below the 12,312-tick minimum half-line, and at HLW 342 the word-read frame half-line advances by 0 or 1 per call and equals its closed form over the whole second field"
    requirement: "VI-02"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api case vi_one_deadline (6,497 checks; normal and ASan/UBSan): passed; K = 4 mutant fails the static assertion at build time"
        status: pass
    human_judgment: false
  - id: D3
    description: "Guest misprogramming never hangs, divides or overruns: HLW 0, 1, 341 and 0x0200 latch 429, 342 and 511 are kept (0x03FF reads and latches 511), zero, all-maximum (4,137) and 2,048 field sums fall back to 525, 2,047 is kept, a field of one half-line alternates parity with DPV 1, VCT 0 and 1023 never fire in a frame, HCT 1023 selects the second half-line, and the HCT compare uses the latched width; each run reaches its next field boundary within the 800-call bound (660, 527 and 786 calls; the legitimately long 2,047 field takes 2,573)"
    requirement: "VI-02"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api case vi_misprogramming (34,745 checks; normal and ASan/UBSan): passed"
        status: pass
    human_judgment: false
  - id: D4
    description: "The timing registers (VTR, VTO, VTE, HTR0, HTR1) read back at once but take effect at the next field start (mid-field HTR0 store: DPV change at 8,120,412; mid-field VTR 0x0EF6: DPV 263 at the field start, 524 before and 1 at the frame wrap 16,185,312), while DI0..DI3 compare live (a mid-field DI0 write fires at tick 61,776 in the same field)"
    requirement: "VI-02"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api case vi_misprogramming (the latch-rule vectors): passed; the immediate-apply mutant is detected"
        status: pass
    human_judgment: false
  - id: D5
    description: "One frame (5,405,400 retired) under schedules all-1, all-17, all-4096 and the mix 1, 17, 4096, 3, 4095 gives identical registers, CR, PC, LR, CTR, stop, instruction, ticks, timebase and recorded table; the table holds exactly two TBL values, 2,574 and 675,676"
    requirement: "TIME-02"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api case vi_split_invariance (5,728,012 checks; normal and ASan/UBSan): passed"
        status: pass
    human_judgment: false
  - id: D6
    description: "Flat and synthetic behavior is unchanged: a public-API generated-program differential of the pre-phase commit against HEAD is byte-identical in normal and ASan/UBSan builds (1,012,971 lines each), a scratch copy with the flat window flag set differs in 112 lines, both canonical lanes pass and normalized reports equal the baseline; the diff of src/machine.c since the plan start touches only gc_advance"
    requirement: "VI-02"
    verification:
      - kind: other
        ref: "cmp base.out head.out and base-asan.out head-asan.out exit 0; mutant.out differs; python3 tools/check.py --build-dir build and --build-dir build-sanitizers --sanitizers: status passed; normalized comparison against build-phase14-baseline with allocation_cases 4"
        status: pass
    human_judgment: false
  - id: D7
    description: "The local advance-cost record 14-BENCHMARK.md: four invocations of tools/bench.py with A = the pre-phase commit; store_loop minimum 0.999 to 1.083 times A (limit 1.10), surface minimum 1.037 to 1.143 times A (limit 1.15), no run near the +20% reopen condition; B's medians read 5% to 23% above A in every run (host load 9 to 17, no cause inferred)"
    requirement: "VI-02"
    verification:
      - kind: other
        ref: "record verify command (workloads, median, Verdict line, no local path, store_loop minimum ratio 1.032 <= 1.20): exit 0"
        status: pass
    human_judgment: true
    rationale: "The stated tolerance is on the minimum and is met; whether the consistent median gap on a loaded shared host is acceptable, or worth a quieter-host remeasurement, is a judgement for the phase verifier"

duration: 27min
completed: 2026-11-24
status: complete
---

# Phase 14 Plan 03: The polled VI beam, slice-to-deadline advance and flat/synthetic equivalence Summary

**homebrew-vi-1 now runs a half-line beam against model time through one slice-to-deadline loop with a single step() call site: DPV and the four DI interrupt statuses match the closed forms (20,597, 10,299, 8,108,100, 16,216,200, 16,247,088) split-invariantly, at most one boundary is processed per call, guest misprogramming falls back deterministically, flat and synthetic behavior is byte-identical to the pre-phase core, and both canonical lanes pass.**

## Performance

- **Duration:** 27 min (start about 2026-11-25T03:03Z, last task committed 03:28Z, UTC)
- **Tasks:** 3 (one tracer, two auto)
- **Commits:** 3 production commits, one per task
- **Files:** 4 (1 created, 3 modified)

## Accomplishments

- **Beam (Task 1):** `vi_latch`, `vi_boundary` and a `vi_reset` that latches the reset registers are in `src/vi.h` with the HLW clamp [342, 511] (else 429), the field clamp [1, 2047] (else 525), the static assertion `3 x 4096 = 12,288 < 36 x 342 = 12,312` and the integer anchor `486,000,000 x 1001 = 36 x 429 x 525 x 60,000` (59.94 Hz). `gc_advance` cuts its loop into slices that end at `ceil(room / 3)` retirements before the next deadline and calls `vi_boundary` once per slice; the diff of `src/machine.c` since the plan start touches only `gc_advance`, and the RAM fast paths, `gc_read_memory` and the single `step(m, word)` call site (count 1) are unchanged.
- **Closed-form vectors (Tasks 1 and 2):** the DPV poll leaves after exactly 20,597 retired with r3 = 3; the INT0 poll after 10,299 (read at tick 30,888 exactly, which pins the `>=` visibility), clear and re-set at 16,247,088 after 5,415,701; VCT 263 / HCT 430 at the second field start (2,702,703 retired, DPV 263), VCT 1 / HCT 1 at the frame wrap (5,405,403, DPV 1), DPV 525 in the last two half-lines. Every count is observed by the exact-count method and every hand-derived value matched the implementation on the first run.
- **One deadline per call and misprogramming (Task 2):** the adjacent-interrupt pair, the HLW 342 word-read sample over the whole second field, seven HLW stores each observed by the exact count of the next DPV change (2,707,852, 2,706,808, 2,708,836), the wrap counts and call numbers (660, 527, 786), the zero, all-maximum, 2,047 and 2,048 field sums, a field of one half-line, VCT 0 and 1023 never firing for 1,400 calls, HCT selection and the latched width, and the latch-rule vectors (mid-field HTR0, mid-field VTR 0x0EF6, mid-field DI0).
- **Split invariance:** one frame under four schedules is identical in registers, CR, PC, LR, CTR, stop, instruction, ticks, timebase and the guest-recorded table, whose first entry (2,574) and second entry (675,676) equal their hand-derived values.
- **Tests:** `tests/time_mmio_api.c` runs fifteen cases: 0.6 to 0.8 s in the normal build and 2.6 to 3.3 s under ASan/UBSan (measured, one shared host), so the 14-05 CTest timeout of 20 s keeps a margin of about six.
- **Equivalence (Task 3):** the public-API generated-program differential (20,000 programs per profile, four budget patterns, plus the original fixtures and the zeroed-idle variant) is byte-identical for the pre-phase commit and HEAD in the normal and ASan/UBSan builds, and the scratch mutant that sets the flat window flag differs; both canonical lanes pass and the normalized reports equal the pre-phase baseline.

## Task Commits

1. **Task 1: Beam, slice-to-deadline and the DPV poll vector end to end (tracer)** - `adeb257` (feat). Tracer gate in auto mode: both `<verify>` commands re-run and passed; logged `Tracer verified end-to-end - expanding`.
2. **Task 2: DI INT polling, one-deadline property, misprogramming and split invariance** - `600816c` (test). `src/vi.h` needed no change: no case exposed a defect.
3. **Task 3: Flat/synthetic differential, benchmark A/B record and plan-boundary equivalence** - `c0c3bae` (docs; the record). The differential and the canonical runs are gitignored evidence.

**Plan metadata:** committed with this SUMMARY and the state update (docs commits).

## Files Created/Modified

- `src/vi.h` - beam constants, clamps, static assertions, `vi_latch`, `vi_reset`, `vi_boundary`
- `src/machine.c` - slice-to-deadline outer loop in `gc_advance` (only this function changed)
- `tests/time_mmio_api.c` - four new cases, the exact-count helpers, the guest-program builder and polling tails
- `.planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-BENCHMARK.md` - local A/B record

## Decisions Made

See `key-decisions`. Judgement calls left to execution: the one-deadline sample uses a single `lwz` of DPV and DPH (see deviations), the misprogramming runs share one machine for exactness and call count, and four extra vectors were added after scratch mutants survived.

## Deviations from Plan

### Corrections and refinements

**1. [Plan correction, recorded as the plan requires] RESEARCH 4.2 off-by-one.** After 20,594 retired the pc is at the `lhz` (r3 = 2); after 20,595 at the `cmplwi` (r3 = 3); after 20,596 at the `blt`; after 20,597 at `b .`. RESEARCH placed 20,594 at the `cmplwi`. The implementation matches the corrected values, not RESEARCH.

**2. [Test design refinement] The one-deadline sample is a word read.** The plan describes a guest DPV/DPH loop; two halfword reads straddle a line boundary when the boundary falls between them (a one-half-line glitch in the host-derived value), so the loop reads DPV and DPH with one `lwz`. 4096 is even and the loop two instructions long, so each sample is the last `lwz` at tick 12,288 k - 6 and consecutive samples are exactly 12,288 ticks apart, less than the 12,312-tick half-line; the test checks the closed form for every sample and the 0-or-1 step.

**3. [Added vectors beyond the plan] Four vectors were added after scratch mutants survived:** field sums 2,047 (kept; wrap at 39,721,968, exit 13,240,661, call 2,573 outside the 800-call bound because the field is legitimately long) and 2,048 (falls back, exit 5,405,405); VCT 264 / HCT 400 in the second field with HLW 342 (latched width, exit 2,710,913); a status with ENB clear (exit 20,595, r3 0x8003). They add about 18 million retired instructions.

**4. [Method note] Calls from the field start.** Each misprogramming run is one machine: the exact method to the field start (index 2,702,700), whole 4096 calls while more than a call remains, then the last short call split as N - 1 and 1 to observe the control state; the split counts as one call. The plan's call numbers (660, 527, 786) are reproduced exactly.

**5. [Benchmark] More invocations than asked, all reported.** The first run passed the store-loop tolerance, so no rerun was required; three more 5-round runs were taken because the surface minimum of run 1 (1.143) sat near its +15% limit, and four supplementary comparisons against the 14-01 and 14-02 commits were taken to see where a change entered. None was dropped.

No Rule 1 to 3 code fix was needed: the Task 1 core code passed every Task 2 vector unchanged. **Total deviations:** 0 auto-fixed, 1 plan correction, 2 refinements, 1 addition.

## Issues Encountered

- The first draft of one edge check used a meaningless expression for the expected r3; it was replaced by a per-vector `seen` value before the first build.
- The sum-1 program was first derived with the poll starting at index 13; it starts at 12 (the stores reuse r5), so its exit counts are 2,707,851 and 2,718,149. A scratch derivation script caught this before any commit.
- Under ASan/UBSan the interpreter runs about 20 times slower than normal (about 12 million instructions per second), which is why the retired-instruction total of the new cases (about 130 million) was kept to what the plan needs plus the four extra vectors.

## Benchmark and Equivalence Evidence

- Four `tools/bench.py` runs, `--rev 92e6fc0 --tree .`: `store_loop` minimum ratio 1.032, 1.013, 1.083 and 0.999 (limit 1.10); `surface` minimum ratio 1.143, 1.062, 1.037 and 1.072 (limit 1.15); medians of B above A by 5% to 13% (`store_loop`) and 17% to 23% (`surface`). Verdict in the record: within the stated tolerance on the minimum; the median gap is a recorded caveat on a loaded shared host, no cause inferred. The timed-profile path is not exercised by the tool (the research scratch measurement is historical).
- Differential: `base.out == head.out` and `base-asan.out == head-asan.out` (1,012,971 lines, stops and retired counts equal in the STATS lines), `mutant.out` differs from `head.out` in 112 lines; the mutant was a `git archive HEAD` scratch copy with only the flat descriptor row's `windows` field changed (one match), deleted afterwards.
- Canonical lanes: `python3 tools/check.py --build-dir build` and `--build-dir build-sanitizers --sanitizers` both `status: passed` (one run each, normal about 11 s and sanitizer about 12 s of the 23 s combined wall time); `build-sanitizers/time_mmio_api` passes all 15 cases; normalized reports equal `build-phase14-baseline` with `allocation_cases` 4; `ctest -N` is 9; copies are `check-report-14-03.json` and `check-report-sanitizers-14-03.json` in the baseline directory.
- Frozen files per the plan (`include/`, `CMakeLists.txt`, `tools/`, every other test, `consumer/`, docs) have no diff against the plan start: `git diff --stat` since the plan base shows exactly `src/machine.c`, `src/vi.h` and `tests/time_mmio_api.c`.

## Scratch Mutants for 14-04 (not committed; 40 mutants, 35 detected)

Detected: slice end late by one, early by one (hang), no slicing, `>` for `>=` (hang), HLW minimum and maximum made exclusive, no clamp, field zero accepted, no upper field bound, upper bound exclusive, VTO used for both parities, active-lines shift, equalization weight, HCT `>=`, HCT against the live register, HCT against the nominal width, VCT without minus one, frame count reset on the wrong parity, no latch at the field boundary, immediate apply of timing registers, line start on the odd half-line, compare skipped at a field boundary, fixed next interval, ENB required for the status, shifted next tick, K = 2, K = 4 (static assertion), time-base divisor 8, latch before the parity flip, `>` for `==` at the field end, DPV `+ 2`, DPV from the half-line count, DPH sample 35, DPH limit ignored (build), status cleared on read.

Equivalent, for the justified-equivalent budget (each unobservable through the public API, with its reason):

1. **`ceil` replaced by `floor` in the slice end:** every boundary offset is a multiple of 36 and K = 3 divides it, so `room` is always a multiple of 3 and both round the same; it matters only if K ever stops dividing 36.
2. **`while` instead of `if` for the boundary:** a second boundary cannot be due after a slice (static assertion 12,288 < 12,312).
3. **`room <=` instead of `<` in the slice test:** at equality both give `end = budget`.
4. **Boundary skipped when the slice ends exactly on the budget:** it is processed first thing in the next call, before any instruction (room 0, empty slice), so guest-visible behavior is identical.
5. **Pre and post blanking halves swapped in `vi_latch`:** only their sum is consumed; the distinction starts to matter when Phase 15 models blanking.

Also unchanged from 14-02: removal of the second `vi_lookup` in the 32-bit window accessors is equivalent (the hole-in-one-half case is unreachable); no atomicity is claimed as tested.

## Tagged Literals for 14-04 (`tools/time_reference.py` must define each id once)

77 new ids (238 in total), one tag per literal in `tests/time_mmio_api.c`, same grammar as 14-01 and 14-02:

| Group | Ids |
|-------|-----|
| Known-answer words (pinned in the research and re-encoded by the macros) | `kat_lis_4_cc00` (0x3C80CC00), `kat_ori_4_4_2000` (0x60842000), `kat_lhz_3_2c_4` (0xA064002C), `kat_cmplwi_3_3` (0x28030003), `kat_blt_m8` (0x4180FFF8), `kat_b_self` (0x48000000), `kat_addi_5_0_1002` (0x38A01002), `kat_sth_5_30_4` (0xB0A40030), `kat_addi_6_0_1` (0x38C00001), `kat_sth_6_32_4` (0xB0C40032), `kat_lhz_3_30_4` (0xA0640030), `kat_andi_0_3_8000` (0x70608000), `kat_beq_m8` (0x4182FFF8) |
| Beam lengths in ticks | `vi_half_line_ticks` (15,444), `vi_field_ticks` (8,108,100), `vi_frame_ticks` (16,216,200), `vi_int0_tick` (30,888), `vi_int0_refire_tick` (16,247,088), `vi_di0_boundary_tick` (61,776), `vi_di1_boundary_tick` (77,220), `vi_one_deadline_start_tick` (61,773) |
| DPV poll and controls | `vi_dpv3_retired` (20,597), `vi_dpv3_ctl_load` (20,594), `vi_dpv3_ctl_compare` (20,595), `vi_dpv3_ctl_branch` (20,596), `vi_dpv3_value` (3), `vi_dpv3_prior_value` (2), `vi_enb_reset_zero` (0) |
| INT poll, second field, wrap, last half-lines | `vi_int0_retired` (10,299), `vi_int0_refire_retired` (5,415,701), `vi_di0_seen` (0x9002), `vi_di0_clear` (0x1002), `vi_second_field_retired` (2,702,703), `vi_dpv_second_field` (263), `vi_wrap_retired` (5,405,403), `vi_dpv_after_wrap` (1), `vi_dpv525_retired` (5,395,109), `vi_dpv_last_lines` (525), `vi_one_deadline_start` (20,591) |
| Half-line width and field length | `vi_hlw_nominal` (429), `vi_hlw_min` (342), `vi_hlw_max` (511), `vi_hlw429_dpv_retired` (2,707,852), `vi_hlw342_dpv_retired` (2,706,808), `vi_hlw511_dpv_retired` (2,708,836), `vi_hlw429_wrap_retired` (5,405,404), `vi_hlw342_wrap_retired` (4,857,304), `vi_hlw511_wrap_retired` (5,922,004), `vi_hlw429_calls` (660), `vi_hlw342_calls` (527), `vi_hlw511_calls` (786), `vi_call_bound` (800), `vi_fallback_wrap_retired` (5,405,403), `vi_field2047_retired` (13,240,661), `vi_field2047_calls` (2,573), `vi_field2048_retired` (5,405,405) |
| Interrupt compare | `vi_hct_zero` (0), `vi_hct_nominal` (429), `vi_hct_past` (430), `vi_hct_max` (1023), `vi_vct3_first_retired` (20,595), `vi_vct3_second_retired` (25,743), `vi_hct_latched_retired` (20,597), `vi_hct_field1_retired` (2,710,913), `vi_sum1_first_retired` (2,707,851), `vi_sum1_second_retired` (2,718,149) |
| Latch rules | `vi_midhtr0_gate_retired` (1,019,309), `vi_midhtr0_retired` (2,706,809), `vi_midvtr_gate_retired` (10,301), `vi_midvtr_readback` (0x0EF6), `vi_midvtr_int0_retired` (2,702,705), `vi_midvtr_dpv524_retired` (5,384,811), `vi_midvtr_dpv_before_wrap` (524), `vi_midvtr_wrap_retired` (5,395,107), `vi_middi0_retired` (20,595) |
| Split invariance | `split_first_entry` (2,574), `split_second_entry` (675,676) |

Derivations are in the comments above each case: a poll reads at index p + 3 i, sees an event at tick T on the first read whose index is at least T / 3, and is left after p + 3 (i + 1) retired.

## Known Stubs

None in an output path. `gc_vi.fields` is incremented at every field boundary but nothing reads it yet (a forward field for the Phase 15 field-end latch). HTR0 high and HTR1 read back as written and have no timing consumer, as the plan states.

## Threat Flags

None beyond the plan's register. T-14-11 (zero or tiny programmed timing): clamps, no division by a guest value, the bounded-call vectors and one `if` per slice. T-14-12 (slice arithmetic): `room` is 64-bit and cast only after the comparison, `next_tick > ticks` after every boundary, four-schedule invariance and the ASan/UBSan run. T-14-13 (compare ranges): frame half-line below 2 x 2047 keeps DPV within 11 bits; VCT 0 and 1023 vectors. T-14-14: the record names only OS, architecture and compiler and passed the local-path scan. T-14-SC-03: no package install.

## Next Phase Readiness

14-04 (wave 4) writes `tools/time_reference.py`, the tags in `tests/time_mmio_api.c`, the mutation inventory and the private test seam; it consumes the tagged-literal and equivalent-mutant lists above. The baseline directory `build-phase14-baseline/` must be kept until phase close. Requirements VI-02 and TIME-02 are declared again by 14-04 and 14-05 (TIME-02 also by 14-01); this plan delivers the beam, the closed-form and split-invariant polling and their evidence, so the shared-ID gate should leave them pending until the independent reference derivation (14-04) and enrollment (14-05) finish.

## Self-Check: PASSED

- Created and modified files exist: `src/vi.h`, `src/machine.c`, `tests/time_mmio_api.c`, `14-BENCHMARK.md`; baseline evidence exists (`check-report-14-03.json`, the five differential outputs, `bench-ab.json`).
- Commits reachable from HEAD: `adeb257`, `600816c`, `c0c3bae`; `gsd check evaluation-scope --plan 14-03 --commits-only` resolved all three.
- Task verification re-run and passing: twelve-case and fifteen-case JSON checks, step() call-site count 1, runtime check (0.7 s), the differential comparison, the benchmark record check, and both canonical lanes with the normalized comparison.
