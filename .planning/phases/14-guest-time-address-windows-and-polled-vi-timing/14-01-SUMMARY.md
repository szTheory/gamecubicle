---
phase: 14-guest-time-address-windows-and-polled-vi-timing
plan: "01"
subsystem: interpreter-core
tags: [portable-c, public-api, profile-descriptor, model-clock, time-base, split-invariance, refusal-contracts]

requires:
  - phase: 13-seams-benchmark-and-measured-forms
    provides: homebrew_family predicate, memory accessor seams, refused-and-pinned time-base words and the baseline-capture practice
provides:
  - homebrew-vi-1 profile (GC_PROFILE_HOMEBREW_VI) with static capabilities 7687; flat stays 1543 and synthetic 7
  - gc_create_homebrew_ex with size-prefixed options and gc_read_guest_time with a size-prefixed 32-byte output
  - u64 model ticks (K = 3 per retired instruction, model_version 1) and the mfspr XO 339 / mftb XO 371 time-base reads (TBR 268 and 269)
  - three-row profile descriptor table (name, caps, family, timed, windows) and the private src/vi.h time constants
  - tests/time_mmio_api.c with six cases and a --wrong-result control, built (not registered) in both canonical lanes
  - gitignored pre-phase baseline in build-phase14-baseline/ reused by every later Phase 14 plan
affects: [14-02, 14-03, 14-04, 14-05, 14-06, 15-vi-scanout]

# Actuals (#2632): chars/4 over the added lines of the three production commits (include, src, tests, CMake)
actuals:
  tokens: 10270
  tasks: 3
  commits: 3
plan_head_before: 92e6fc05e97c4dd05052a448af9c94e71cae3c2a
plan_head_after: bfb0732f2b5f441cd520cac6231d2a475018759a

tech-stack:
  added: []
  patterns:
    - "Profile descriptor table indexed by gc_profile_id; behavior reads m->timed and m->windows, profile ids are compared only in option validation and the table"
    - "Observe-before, accumulate-after: step() reads m->ticks as it stood before the instruction, gc_advance adds K only after a successful retirement"
    - "Size-prefixed output refusal order: NULL arguments, then capability (before struct_size is read), then the caller-set size; refusals leave the output byte-identical"
    - "Tagged literals (ref ids) for every published constant and closed-form value, to be re-derived by tools/time_reference.py in 14-04"

key-files:
  created:
    - src/vi.h
    - tests/time_mmio_api.c
  modified:
    - include/gamecubicle/gamecubicle.h
    - src/machine.c
    - CMakeLists.txt

key-decisions:
  - "Public names, layouts and capability bits follow CONTEXT verbatim (one-way contract): GC_PROFILE_HOMEBREW_VI, gc_create_options, gc_create_homebrew_ex, gc_guest_time, gc_read_guest_time, GC_CAP_GUEST_TIME 2048, GC_CAP_MMIO 4096"
  - "ticks += 3 after every successful retirement on all three profiles (unobservable on flat and synthetic); TB = ticks / 12; both are reset to 0 by gc_reset and gc_load_homebrew (project-defined, no IPL claim)"
  - "The time-base decode sits after the three exact SPR8 moves and is gated on m->timed; mfspr numbers other than 268/269 (including 9, 22, 284, 285, 287), mftb with other numbers, any mtspr to 268/269/284/285 and a set bit 0 stay GC_UNSUPPORTED"
  - "gc_read_guest_time refuses with GC_UNSUPPORTED_CAPABILITY through gc_require_capabilities before out->struct_size is read; an undersized struct is GC_INVALID_ARGUMENT"
  - "gc_create_homebrew_ex validates in the order NULL options/out, struct_size, flags, range-checked descriptor row (family), all before any allocation; a larger struct_size is accepted with the tail ignored"
  - "RESEARCH 4.5 item 2 deviation: the time_mmio_api sanitizer compile/link lines were added with the target now (not at enrollment in 14-05), because the sanitizer lane rejects any compile command without -fsanitize=address,undefined; no CTest registration until 14-05"

patterns-established:
  - "Baseline first: build-phase14-baseline/ (BASE_REV, both canonical reports, symbols, bench) is captured before the first edit and kept until phase close"
  - "Each refusal case re-checks registers, LR, CTR, RAM and (timed profile) ticks on a first call, a sticky repeat and after gc_reset"
  - "Encoder macros are validated by a known-answer check against words pinned independently in tests/forms_api.c, so a shared macro and decoder mistake cannot cancel"

requirements-completed: [TIME-01, TIME-02, TIME-03, MMIO-02]

coverage:
  - id: D1
    description: "homebrew-vi-1 is creatable through gc_create_homebrew_ex and reports id 2, name homebrew-vi-1, base 0x80000000, size 0x01800000 and capabilities 7687; flat stays 1543 and synthetic 7, and the new bits are refused on both; every options argument error leaves the caller output untouched"
    requirement: "TIME-01, MMIO-02"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api cases time_profile_caps and time_options_contract (normal and ASan/UBSan): passed with positive check counts"
        status: pass
      - kind: other
        ref: "15 scratch mutants of src/machine.c and src/vi.h (K, divisor, gating, refusal order, reset, caps, options validation), all 15 detected by time_mmio_api"
        status: pass
    human_judgment: false
  - id: D2
    description: "gc_read_guest_time returns struct_size 32, 486000000, 3, 1, ticks = 3 x retired and timebase = ticks/12; refuses with GC_UNSUPPORTED_CAPABILITY before reading struct_size on flat and synthetic; refused and faulting words add no model time; reset and replacement restart ticks at 0"
    requirement: "TIME-01"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api case time_guest_time (normal and ASan/UBSan): passed"
        status: pass
    human_judgment: false
  - id: D3
    description: "A VI-profile guest reads TBL/TBU through mfspr XO 339 and mftb XO 371, any destination register, with TBL = floor(i/4) for instruction index i, identical across budgets 1, 17, 4096 and an irregular mix; every other time-base or SPR spelling stays refused and the four pinned words stay refused on flat and synthetic"
    requirement: "TIME-02"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api cases time_base_vectors, time_base_refusals, time_base_split (normal and ASan/UBSan): passed"
        status: pass
      - kind: other
        ref: "./build/time_mmio_api --wrong-result: exit 42, empty stdout, stderr exactly EXPECTED_TIME_WRONG_RESULT observed=3000 expected=2000"
        status: pass
    human_judgment: false
  - id: D4
    description: "The public header carries the TIME-03 wording (never hardware cycles, model_version, no timing accuracy or compute margin, caller sets struct_size first, refusal leaves the output untouched); docs and the check.docs() phrase check are 14-05 and 14-06"
    requirement: "TIME-03"
    verification:
      - kind: other
        ref: "grep -c 'never hardware cycles' include/gamecubicle/gamecubicle.h = 1 and grep -c model_version = 3"
        status: pass
    human_judgment: false
  - id: D5
    description: "Existing evidence is unchanged: both canonical lanes pass, normalized reports equal the pre-phase baseline, exported symbols are the baseline plus exactly gc_create_homebrew_ex and gc_read_guest_time, CTest inventory is still 9, and no frozen test, tool or consumer file differs from BASE_REV"
    requirement: "TIME-01"
    verification:
      - kind: other
        ref: "python3 tools/check.py --build-dir build and --build-dir build-sanitizers --sanitizers: status passed; normalized comparison against build-phase14-baseline (allocation_cases 4); nm diff = 2 added symbols; ctest -N = 9"
        status: pass
    human_judgment: false

duration: 10min
completed: 2026-11-24
status: complete
---

# Phase 14 Plan 01: Baseline, homebrew-vi-1 profile, model clock and time-base reads Summary

**The third profile `homebrew-vi-1` exists behind an options constructor and a three-row descriptor table, advances a u64 model clock of 3 ticks per retired instruction readable through `gc_read_guest_time` and through `mfspr` XO 339 / `mftb` XO 371 (TBL = floor(i/4), split-invariant across budgets 1, 17, 4096), with both canonical lanes green, normalized reports equal to the pre-phase baseline and exactly two new exported symbols.**

## Performance

- **Duration:** 10 min (start 2026-11-25T02:27:48Z, canonical gates green and last task committed by 2026-11-25T02:37Z, UTC)
- **Tasks:** 3 (one tracer, two auto)
- **Commits:** 3 production commits, one per task
- **Files:** 5 (2 created, 3 modified)

## Accomplishments

- **Baseline (Task 1 step A, before any edit):** `build-phase14-baseline/` holds `BASE_REV` (92e6fc0), the passed normal and sanitizer canonical reports, the 16-line underscore-stripped symbol list and `bench-head.json/.txt`. Both canonical lanes were green at that commit (allocation_cases 4, forms_cases 12, forms_reference 224 vectors / 651 tags).
- **Public contract (TIME-01, MMIO-02, header half of TIME-03):** additive header only. `GC_PROFILE_HOMEBREW_VI` is the last `gc_profile_id` value; `gc_create_options` follows both enums; `gc_create_homebrew_ex` sits beside `gc_create_homebrew`; `gc_guest_time` (32 bytes, no padding) and `gc_read_guest_time` sit beside `gc_read_count_registers`; `GC_CAP_GUEST_TIME` 2048 and `GC_CAP_MMIO` 4096 follow `GC_CAP_SNAPSHOT`. The comments state the options rules, the refusal order and the TIME-03 wording; "Work units are retired instructions, never cycles." is untouched.
- **Core:** a static three-row `profile_desc` table `{name, caps, family, timed, windows}` feeds `gc_query_profile` and `gc_query_capabilities`; `create_homebrew(profile, ...)` keeps the exact payload, machine, RAM unwind order (3 allocation attempts) and copies `timed`/`windows` from the row; `gc_create_homebrew` is a thin wrapper. `gc_advance` adds `m->ticks += GC_TICKS_PER_RETIRED` right after `++progress.retired` (one `step()` call site, success path only). `step()` case 31 decodes `mfspr`/`mftb` after the three exact SPR8 moves, gated on `m->timed`, with `number = ra | (rb << 5)`; TBL is the low 32 bits and TBU the high word of `ticks / 12` as it stood before the instruction.
- **Tests:** `tests/time_mmio_api.c` runs six cases in 0.09 s (normal) and 0.32 s (ASan/UBSan): `time_profile_caps` (29 checks), `time_options_contract` (35), `time_guest_time` (568), `time_base_vectors` (5,962), `time_base_refusals` (28,236) and `time_base_split` (1,059,740, over four schedules to 1,000,030 retired). The known-answer check proves the encoder macros reproduce the four time-base words and `lhz 3,0(4)` pinned independently in `tests/forms_api.c`.
- **Gates:** CMake gains the `time_mmio_api` target (C17, `-Wall -Wextra -Wpedantic -Werror`) and, in the sanitizer lane, the compile-list entry and the link-options line. No `add_test`; `ctest -N` is 9 in both build directories.

## Task Commits

1. **Task 1: Baseline, then one VI-profile time-base read end to end (tracer)** - `4a5a750` (feat). Tracer gate in auto mode: all three `<verify>` commands re-run and passed; logged `Tracer verified end-to-end - expanding`.
2. **Task 2: Profile, options and guest-time contract cases** - `92504e4` (test). No change to `src/machine.c` was needed.
3. **Task 3: Time-base vectors, refusals, split invariance and the wrong-result control** - `bfb0732` (test). Plan-boundary equivalence ran before this commit, as the plan orders it.

**Plan metadata:** committed with this SUMMARY (docs: complete plan).

## Files Created/Modified

- `include/gamecubicle/gamecubicle.h` - additive profile, options, guest-time and capability declarations and wording
- `src/vi.h` - private time-model constants (`GC_TICKS_PER_RETIRED` 3, `GC_TICKS_PER_TIMEBASE` 12, `GC_TIME_MODEL_VERSION` 1, `GC_TICKS_PER_SECOND` 486000000); extended by 14-02 and 14-03
- `src/machine.c` - descriptor table, shared constructor and options validation, tick accounting, `gc_read_guest_time`, time-base decode
- `tests/time_mmio_api.c` - six cases, strict JSON inventory, `--wrong-result`
- `CMakeLists.txt` - `time_mmio_api` target and sanitizer lines

## Decisions Made

See `key-decisions`. Two points the plan left to execution: the refusal list in `time_base_refusals` also pins `mfspr 3,9` (mfctr, refused identically on the flat profile), and the options case also pins a NULL content pointer and a replacement through `gc_load_homebrew` (profile, capabilities and ticks).

## Deviations from Plan

None that change the plan's contract; no Rule 1 to 3 fix was needed (the Task 1 core code passed Tasks 2 and 3 unchanged).

- **Planned deviation from RESEARCH 4.5 item 2 (recorded as the plan requires):** the sanitizer compile and link lines for `time_mmio_api` were added with the target in this plan, not at enrollment in 14-05. The sanitizer lane of `tools/check.py` rejects any compile command without `-fsanitize=address,undefined`, so deferring the lines would turn that lane red from this plan onward. The plan ends with both lanes green.
- **Documented deviation from CONTEXT [Verification] (as in Phase 13):** canonical runs happened in Task 1 (baseline at BASE_REV, which cannot be captured later) and Task 3 (plan-boundary equivalence); cheap checks always ran first.
- **Build-directory note:** after editing `CMakeLists.txt` the existing `build/` needed `cmake -S . -B build` before `cmake --build build --target time_mmio_api` (otherwise make reports "No rule to make target"); the canonical gate reconfigures by itself. Not a defect; recorded as a lesson candidate.

**Total deviations:** 0 auto-fixed. **Impact:** none.

## Issues Encountered

- A first draft of one `time_options_contract` assertion contained a meaningless expression; it was replaced before the first build by the real expectation (r3 = 1000, pc = ENTRY + 16 after 3,000 retired) and the case then passed. Nothing wrong was committed.
- All six cases passed on first build, so their teeth were checked with scratch mutants (not committed): K = 2, divisor 16, accumulate-before-step, decode ungated by `m->timed`, `struct_size` checked before the capability, ticks added before `step()` (refused word advances time), TBU returning TBL, `mftb` dropped, reset keeping ticks, any TBR accepted, flat capabilities gaining a new bit, the options form accepting the synthetic profile, nonzero flags and a short struct, and a wrong divisor in `gc_read_guest_time` only. All 15 were detected; none was an equivalent mutant. The formal mutation inventory is plan 14-04.

## Evidence

- Verify commands as specified: baseline presence and status, six-case JSON set, `--wrong-result` (exit 42, empty stdout, exact marker), `ctest -N` = 9 with the target and both sanitizer lines and no registration, no `(==|!=) *GC_PROFILE_HOMEBREW` in `src/machine.c` (count 0), the working-tree diff against BASE_REV and empty porcelain for `tests/forms_api.c`, `tools/forms_reference.py`, `tests/native_api.c`, `tests/homebrew_api.c`, `tests/allocation_api.c`, `tests/surface_api.c`, `tools/check.py`, `tools/package_check.py` and `consumer/main.c`, and the five existing tests (`Total Tests: 5`, all passed).
- Plan boundary: `python3 tools/check.py --build-dir build` and `--build-dir build-sanitizers --sanitizers` both exit 0 with `status: passed`; `build-sanitizers/time_mmio_api` (377 ASan symbols) passes all six cases; normalized normal and sanitizer reports equal the baseline with `allocation_cases` 4; `nm -gU` shows 18 symbols, the baseline plus `gc_create_homebrew_ex` and `gc_read_guest_time`; copies kept as `build-phase14-baseline/check-report-14-01.json` and `check-report-sanitizers-14-01.json`.
- Observed local cost (one shared macOS arm64 host, one run each, no cause inferred): normal gate 11.8 s wall (native and control stage 5.0 s, package stage 4.6 s), sanitizer gate 11.1 s wall (native stage 8.5 s); `time_mmio_api` 0.09 s normal, 0.32 s ASan/UBSan, so a CTest timeout of 20 s in 14-05 has wide margin.
- Frozen files per the plan (`tools/build_surface.py`, `tools/build_compiled.py`, `tools/build_dol.py`, `tools/probe_vi.py`, `tools/bench.py`, `tools/bench_advance.c`, `consumer/`, CI workflow, `docs/libfuturo-fit.md`) were not edited.

## Tagged Literals for 14-04 (`tools/time_reference.py` must define each id once)

32 ids, one tag per literal in `tests/time_mmio_api.c`, in the grammar of `tools/forms_reference.py` (literal immediately followed by `/* ref:<id> */`):

| Group | Ids (value) |
|-------|-------------|
| Known-answer words (pinned in forms_api.c) | `kat_lhz_3_0_4` (0xA0640000), `kat_mfspr_tbl` (0x7C6C42A6), `kat_mfspr_tbu` (0x7C6D42A6), `kat_mftb_tbl` (0x7C6C42E6), `kat_mftb_tbu` (0x7C6D42E6) |
| Published constants | `time_struct_size` (32), `time_ticks_per_second` (486000000), `time_ticks_per_retired` (3), `time_model_version` (1), `time_timebase_divisor` (12), `time_cap_guest_time` (2048), `time_cap_mmio` (4096), `time_caps_synthetic` (7), `time_caps_flat` (1543), `time_caps_vi` (7687) |
| Closed forms, burner n = 1,000,003, read at index n + 3 | `time_burner_tbl` (250001), `time_vec_mfspr_tbl` (250001), `time_vec_mfspr_tbu` (0), `time_vec_mftb_tbl` (250001), `time_vec_mftb_tbu` (0) |
| Straight-line TBL = floor(i/4) | `time_tbl_at_0` (0), `time_tbl_at_1` (0), `time_tbl_at_3` (0), `time_tbl_at_4` (1), `time_tbl_at_7` (1), `time_tbl_at_8` (2) |
| Split program, total 1,000,030 retired, reads at n + 4 to n + 7 | `time_split_r4` (250001), `time_split_r5` (250002), `time_split_r6` (0), `time_split_r7` (0), `time_split_ticks` (3000090), `time_split_timebase` (250007) |

## Known Stubs

None. `m->windows` is set from the descriptor row but not yet read: it is the flag plan 14-02 consumes, an intentional forward field and not a placeholder in any output path.

## Threat Flags

None. The new public entry points (`gc_create_homebrew_ex`, `gc_read_guest_time`) are the plan's T-14-01, T-14-03 and T-14-04 surface and are mitigated as planned (range-checked descriptor lookup before any allocation, capability refusal before the size is read, poisoned-output and sentinel comparisons after every refusal); T-14-02 (64-bit arithmetic) and T-14-05 (decode ordering, neighbour control) are covered by `time_base_split`, `time_base_vectors` and the mutants above. No new network, auth, file-access or schema surface.

## Next Phase Readiness

14-02 (wave 2) is the next writer of `src/machine.c`, `src/vi.h` and `tests/time_mmio_api.c`: it consumes `m->windows`, adds the address windows, MMIO decode and the VI register file. The baseline directory must be kept until phase close. Requirements TIME-01, TIME-02, TIME-03 and MMIO-02 are declared by this plan and by 14-03/14-04/14-05/14-06; what this plan delivers is the contract, the clock, the time-base reads and their evidence. Still open elsewhere: the 32-bit wrap vectors (private seam, 14-05), the docs and `check.docs()` phrase check (14-05, 14-06) and enrollment in the canonical inventory (14-05), so the shared-ID gate should leave them pending.

## Self-Check: PASSED

- Created files exist: `src/vi.h`, `tests/time_mmio_api.c`; modified files exist: `include/gamecubicle/gamecubicle.h`, `src/machine.c`, `CMakeLists.txt`; baseline files exist: `BASE_REV`, `check-report.json`, `check-report-sanitizers.json`, `symbols.txt`, `bench-head.json`, `check-report-14-01.json`.
- Commits reachable from HEAD: `4a5a750`, `92504e4`, `bfb0732`; `gsd check evaluation-scope --plan 14-01 --commits-only` resolved all three.
- Canonical gates: normal and sanitizer receipts `status: passed`; every task `<verify>` command re-run and passing.
