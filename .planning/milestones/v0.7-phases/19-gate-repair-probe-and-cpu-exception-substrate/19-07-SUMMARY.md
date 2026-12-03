---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 07
subsystem: cpu-exception
tags: [interrupt, mtmsr, rfi, tracer, homebrew-int-1, stage-19i, CPU-01]
requires: [19-05, 19-06]
provides:
  - "homebrew-int-1 (id 4, GC_HOMEBREW_INT_PROFILE, GC_CAP_INTERRUPT 8192, sum 15927) in the public header and the profile table"
  - "src/interrupt.h: gc_intr state, MSR constants built from bit numbers, derived masks, intr_reset, entry and rfi helpers, GC_INT_ENTRY_TICKS (0, static assertion), FNV hash"
  - "src/test_int.h plus gc_test_int_state_hash, gc_test_int_snapshot (reserved DEC slots), gc_test_int_set_line in the allocation-test archive only"
  - "mtmsr, rfi and pre-fetch external delivery in gc_advance; tests/int_api.c and CTest int_api; stage 19i landed in both lanes"
affects: [19-08, 19-09, 19-10, 19-11, 19-12, 19-13, 20, 21]
key-files:
  created:
    - src/interrupt.h
    - src/test_int.h
    - tests/int_api.c
  modified:
    - include/gamecubicle/gamecubicle.h
    - src/machine.c
    - tests/time_mmio_api.c
    - tools/bench_advance.c
    - CMakeLists.txt
    - fixtures/si-stages.txt
key-decisions:
  - "rfi refuses when SRR1 names any refused bit (the oracle's srr1_refusal_at_rfi label), not only refused bits inside the restore mask as the plan text said; invisible in this plan (SRR1 only comes from entry) but binding for 19-08 where mtspr SRR1 stores raw bits"
  - "Entry is a cold GC_NOINLINE helper in machine.c over a static-inline state function in interrupt.h; the delivery test is a single has_intr/EE/line chain at the top of the inner loop, ahead of the fetch"
  - "int_api includes src/interrupt.h only to tie its three derived mask macros to tagged literals by static assertion; behavior assertions use literals and the public API plus the seams"
requirements-completed: [CPU-01]
duration: 70min
completed: 2026-12-02
status: complete
commits: 3
plan_head_before: 0c5dd217c484439bbedaccd3474df12140d96b39
plan_head_after: 3c954e8416eeb62147b7894677601c7a2161c655
actuals:
  tokens: 24000
  tasks: 2
  commits: 3
---

# Phase 19 Plan 07: homebrew-int-1 tracer Summary

The additive `homebrew-int-1` profile exists and one hand-assembled guest round-trips an external exception: EE set by `mtmsr`, the private test line raised, entry at `0x80000500` before the next fetch with SRR0 at the next instruction, `rfi` back, guest continues. Stage 19i is landed and both canonical lanes are green.

## What was built

- Public header (additive): `GC_HOMEBREW_INT_PROFILE`, `GC_PROFILE_HOMEBREW_INT` = 4, `GC_CAP_INTERRUPT` = 8192, updated `gc_create_homebrew_ex` and capability comments. No `gc_test_` name appears in the header. Capability sums: synthetic 7, flat 1543, vi 7719, si 7735, int 15927 (static assertion in `src/machine.c`).
- `src/interrupt.h`: state, MSR bit constants from IBM bit numbers, masks `GC_MSR_STORABLE`, `GC_MSR_REFUSED`, `GC_SRR1_ENTRY_MASK` (0x87C0FFFF), `GC_MSR_ENTRY_CLEAR` (0x4EF36), `GC_RFI_RESTORE_MASK` (0xFF73), all matching the oracle; `GC_INT_ENTRY_TICKS` 0 under a static assertion next to a comment naming the `src/vi.h` one-boundary-per-call proof (24 ticks of slack).
- `src/machine.c`: `intr` profile column and `has_intr`, embedded `gc_intr`, `intr_reset` in `gc_reset`, `mtmsr` (exact decode, refused source bits refuse before mutation, reserved bits masked), `rfi`, `deliver_external`, delivery check before the fetch (capability, EE, line).
- Seams in the allocation-test archive only: `nm` shows 0 `gc_test_` symbols in `libgamecubicle.a` and exactly 3 `gc_test_int_` text symbols in `libgamecubicle_alloc_test.a`.
- `tests/int_api.c` with the four floor cases (`int_profile_caps` 23 checks, `int_legacy_sums` 18, `int_tracer_roundtrip` 28, `int_wrong_profile_refusal` 66), 23 oracle tags and 2 word rows (`--check` prints `IRQ_REF_PASS vectors=2 tags=23`), `--wrong-result` exit 42 with `EXPECTED_INT_WRONG_RESULT observed=15927 expected=15928` on stderr and empty stdout.
- CMake target `int_api` (TIMEOUT 10: 0.01 s normal, 0.09 s under ASan/UBSan, so the 10 s floor), sanitizer lists extended; `19i` appended to `fixtures/si-stages.txt`.

## Legacy-test amendment (recorded, authorized by the plan)

`tests/time_mmio_api.c` line 223 was untagged (no `ref:` on it). One-line diff, in commit `782f9ec`, the same commit as the header change:

```
-    const int profiles[] = {GC_PROFILE_SYNTHETIC, 4, 99};
+    const int profiles[] = {GC_PROFILE_SYNTHETIC, 5, 99};
```

Reason: id 4 is now assigned to `homebrew-int-1`; 5 is the next unassigned id, 99 stays. `time_mmio_api` stays green in both lanes. 19-13 close should exempt exactly this one-constant change from its legacy byte-identical check.

## Verification (newly executed)

- Task 1 gate, normal lane: green before the commit (v0.6 counts unchanged).
- Final: `python3 tools/check.py --build-dir build` and `--build-dir build-sanitizers --sanitizers` both exit 0; 19i listed in the landed stages; `int_api` in the CTest inventory of both lanes (16 tests).
- `--stage-controls` and `--preflight` pass; `--check-history` prints `IRQ_REF_HISTORY_PASS oracle=63233eccf617 first_impl=782f9ec2af7e`; no gate edit since 19-02 (`tools/check.py` and `fixtures/original-sum.json` unchanged).
- Bench smoke (`python3 tools/bench.py --tree . --rounds 1 --samples 9`, one noisy round, not decision-bearing): numeric rows for surface (4833 ns), store_loop (1886333), si_guest (697291), int_ee0 (728916), int_isr (629875); `--self-test` passes with 9 cases. No tolerance, baseline or `19-BASELINE.md` change.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Bench driver did not compile in the seam-only binary**
- **Found during:** Task 2 step 6 (bench smoke run)
- **Issue:** `int_ee0_sample` is unused in the `BENCH_ISR_ONLY` binary once the profile macro exists, so `-Werror -Wunused-function` failed the build; this is exactly the first-compile defect 19-06 could not see.
- **Fix:** marked it `BENCH_UNUSED`, committed as `fix(19-07): bench workloads on the int profile` before the stage commit; nothing under `src/` or `include/` touched for a bench reason.
- **Files modified:** tools/bench_advance.c
- **Commit:** 2811d65

### Plan clarification (not a failure)

- **rfi refusal scope.** The plan text says refuse "when SRR1 has a refused bit inside the restore mask"; the oracle label `srr1_refusal_at_rfi` says any refused bit in SRR1. POW (bit 13) and ILE (bit 15) are refused but outside the restore mask. I followed the oracle (it is the authority tests are checked against, and no oracle amendment is needed). Not observable until 19-08 stores raw SRR1; 19-08 should test POW and ILE in SRR1 at `rfi`.

Task commits otherwise executed as written. The pending `TIMEOUT` comment in CMake was filled after the sanitizer measurement, inside the Task 2 commit.

## Known Stubs

The DEC fields of `gc_intr` and slots 8 to 12 of the snapshot are reserved and zero by design; 19-11 fills them. `taken_dec` is always 0. No UI or data stubs.

## Threat Flags

None. T-19-18 to T-19-21 mitigations applied: pc follows ordinary fetch rules, seams absent from the normal archive and header (checked), `has_intr` is 0 on the four legacy rows with a wrong-profile test on each, entry cost pinned to zero ticks with a test asserting ticks equal three times retired through entry.

## Notes for the orchestrator

- STATE.md plan counter may read one ahead because 19-14 ran out of order; not edited by hand.
- Pre-existing uncommitted `.planning/state.json` change was left untouched and uncommitted.

## Self-Check: PASSED
