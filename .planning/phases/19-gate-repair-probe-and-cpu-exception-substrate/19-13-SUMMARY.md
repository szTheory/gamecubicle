---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 13
subsystem: interrupt-lifecycle
tags: [lifecycle, allocation-failure, seeded-fuzz, stage-19l, phase-close, dec-moved]
requires: [19-12]
provides:
  - "tests/int_lifecycle_api.c (CTest int_lifecycle_api, stage 19l) with the eight floor cases and the --wrong-result exit-42 control"
  - "Phase 19 close section in 19-BASELINE.md (warm minima, stage set, ancestry, legacy identity, admissions, claims)"
affects: [20, 21]
key-files:
  created:
    - tests/int_lifecycle_api.c
  modified:
    - CMakeLists.txt
    - fixtures/si-stages.txt
    - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-BASELINE.md
    - .planning/LESSONS.md
key-decisions:
  - "DEC-moved branch: lifecycle, fuzz and allocation coverage over the state that exists; the reserved decrementer slots are asserted zero and no DEC field is exercised beyond that"
  - "No src/ change and no fix(19-13) commit: the single whole-struct intr_reset already serves reset and load, and no case revealed a defect"
  - "Requirement states left as the move branch has them: CPU-02 and CPU-03 Partial, CPU-04 and CPU-05 Pending; only API-02 marked complete"
requirements-completed: [API-02]
duration: 75min
completed: 2026-12-02
status: complete
commits: 2
plan_head_before: 6b7d11ce3f9e17354893051734fad82b4dbacce4
plan_head_after: 365b1795756c3ca4e3b33ced307a608d90afee3f
actuals:
  tokens: 16000
  tasks: 2
  commits: 2
---

# Phase 19 Plan 13: Lifecycle, Allocation Failure, Fuzz and Phase Close Summary

Stage 19l proves that reset, successful load, failed and refused operations, host pads and allocation behave as one contract on the interrupt profile (and on all five profiles for allocation), under both canonical lanes, and the Phase 19 close evidence is recorded. API-02 is complete. CPU-05 stays Pending (its DEC-deadline half is Phase 20).

## Branch taken

19-10 recorded `dec_decision: move`; 19-11 was deferred and no stage 19c exists. The landing order is the admission contract's "DEC moved" order (19p, 19o, 19i, 19f, 19d, 19s, 19l). No decrementer field is exercised: the reserved slots of the private snapshot are asserted zero in every case and by the fuzz checker, and the tagged decrementer reset value (all ones, `dec_reset_value`) is carried only because the oracle group requires it for Phase 20.

## What was built

- `tests/int_lifecycle_api.c`: hand-assembled programs in an in-test DOL image, tagged words and rows checked by `tools/irq_reference.py --check` (`IRQ_REF_PASS vectors=4 tags=30`), an independent FNV-1a-64 recomputation of the interrupt hash from the snapshot slots. Cases (the eight floor names, exact):
  - `int_life_reset`: dirty machine (MSR, SRR0, SRR1, line, counter, registers all nonzero) reset equals a fresh create (hash, snapshot, registers, RAM window, ticks, SI hash with pads); both then run alike; reset twice; reset after a sticky refusal.
  - `int_life_load_equals_reset`: successful load of the same and of a different image equals a fresh create of that image; load makes exactly one allocation attempt; the test line is cleared by reset and load (rule stated in the file header).
  - `int_life_failed_ops_hash`: failed loads (malformed, empty, oversized, unsupported format, wrong format, NULL, synthetic loader on a homebrew machine, allocation failure), refused calls with wrong arguments, refused seams, refused creates, refused guest forms (mtmsr with PR, rfi with PR or POW in SRR1, mfspr and mtspr of DEC, SPRG0, SPRG3, TBL, TBU and other numbers, a neighbouring opcode, each attempted twice) on a machine with every interrupt field nonzero and the line high, the new forms on the four legacy profiles, and legacy machines in nonzero state: interrupt hash, SI hash, registers with pc, ticks and a 24 KiB RAM window identical.
  - `int_life_pads_kept`: the SI hash sees the pad store and the interrupt hash does not; pads survive reset and loads; the latest pad set survives a reset; a pad store never raises the line.
  - `int_life_alloc_counts`: per profile, create attempt counts 1, 3, 4, 4, 4 and the same outstanding counts; advance (with entries and an 8 x 509 storm), reset, inspectors, seams and every refused call make zero attempts; load makes one when it validates and zero when it refuses; outstanding returns to zero after destroy.
  - `int_life_alloc_failure_five_profiles`: for each profile and each index 1 to 4, a failed create returns the out-of-memory status, leaves the output untouched and outstanding zero (an index beyond the profile's own count succeeds); failed load leaves the observation identical and later indexes do not exist on the load path. `tests/allocation_api.c` is untouched.
  - `int_life_state_fuzz`: fixed seed, 200 episodes of 40 calls with random programs (accepted forms, arithmetic, a store, risky and refused forms), random handlers, random line toggles and budgets, a load per episode. After every call: no allocation, ticks equal three times retired, MSR within the stored class, counters never decrease, decrementer slots and spare words zero, the VI consistency seam holds, hash equals the recomputed hash. Gates: at least 100 entries, 20 refusals and 40 rfi returns; violation control rejects seven corrupted snapshots and accepts the genuine one.
  - `int_life_seam_absence`: every seam returns its refusal value with nothing written or changed on the four legacy profiles and on NULL, exists on the interrupt profile, and the public header text (path from `GC_PUBLIC_HEADER_PATH`) names no private seam.
  - `--wrong-result`: stderr `EXPECTED_INT_LIFE_WRONG_RESULT observed=0 expected=1`, exit 42, empty stdout.
- Wiring: CMake target `int_lifecycle_api` (alloc-test link, C17, warnings as errors, sanitizer compile and link entries, TIMEOUT 10), `19l` appended to `fixtures/si-stages.txt`.
- Close section appended to `19-BASELINE.md` above the machine-read `dec_decision: move 2026-12-02` line (still the last line); lessons appended to `.planning/LESSONS.md`.

## Verification

- Both canonical lanes green with 19l landed (`python3 tools/check.py --build-dir build`, `--build-dir build-sanitizers --sanitizers`), plus `--stage-controls` and `--preflight`; both receipts list the 13 landed stages and equal the pin file.
- Mutants against `src/machine.c` (dropping the `intr_reset` call; a partial reset leaving line and SRR1) are rejected by `int_life_reset`, `int_life_load_equals_reset` and `int_life_pads_kept`; the file was restored.
- Cost: `int_lifecycle_api` 0.04 s normal, 0.26 to 0.27 s sanitizer (three runs); TIMEOUT 10 s floor.
- Close checks: `--check-history` passes (oracle 63233ec before first implementation 782f9ec); legacy diff against 017c01a lists only `tests/time_mmio_api.c`, whose diff is exactly the one-constant change 4 to 5 on line 223 (commit 782f9ec, 19-07); `fixtures/original-sum.json` changed in exactly two commits (c26e8ce, 9f25d33) and `tools/check.py` was not edited in this plan or any plan after 9f25d33.

## Deviations from Plan

None. The plan's DEC-proceeds wording was resolved to the move branch as the orchestrator directed. No lifecycle defect existed, so the optional `fix(19-13)` commit was not made.

## Close record notes

- Bench verdict stated as measured: surface B over A 1.377 against the 1.15 limit (cause of the move). The `int_isr` figures are labeled in the close section as the hand-assembled storm loop standing in for the compiled guest, not a measurement of that guest.
- Warm minima (three interleaved runs per lane): normal total 22.06 s, sanitizer 21.86 s, against 17.57 and 16.36 in 19-01; the increase is the Phase 19 stage set cost at lower host load than 19-01. Round 1 of each lane was cold because a `CMakeLists.txt` comment edit forced a rebuild; it is labeled in the record.
- Requirement states: CPU-02 and CPU-03 Partial, CPU-04 Pending (Phase 20, checkbox open, no restore needed), CPU-05 Pending, API-02 complete.
- `.planning/STATE.md` plan counter reads off by one because 19-14 ran out of order; not hand-edited. The pre-existing uncommitted `.planning/state.json` change was left alone.

## Known Stubs

None.

## Threat Flags

None. The only new surface is a test-only read of the public header path baked in by CMake, inside the test binary.

## Self-Check: PASSED

Files tests/int_lifecycle_api.c, CMakeLists.txt, fixtures/si-stages.txt, 19-BASELINE.md and LESSONS.md exist; commits 5dfce2c and 365b179 are ancestors of HEAD.
