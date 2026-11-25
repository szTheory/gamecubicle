---
phase: 14-guest-time-address-windows-and-polled-vi-timing
fixed_at: 2026-11-25T05:23:00Z
review_path: .planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-REVIEW.md
iteration: 1
findings_in_scope: 5
fixed: 5
skipped: 0
status: all_fixed
---

# Phase 14: Code Review Fix Report

**Fixed at:** 2026-11-25T05:23:00Z
**Source review:** .planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 5 (WR-01, WR-02, WR-03, WR-04 and, by orchestrator extension, IN-07)
- Fixed: 5
- Skipped: 0

Scope note: the requested scope was the four warnings plus IN-07 (a bounds-check test gap at a window
edge). Info findings IN-01 to IN-06, IN-08 and IN-09 were outside it and remain open (listed at the end).
No finding touched logic of the core; WR-02 is a comment and the other four are test, reference and
documentation changes, so none is marked as requiring human verification of logic. Fixes ran in the main
checkout (`workflow.use_worktrees` is false in `.planning/config.json`), one local commit each on `main`,
nothing pushed.

## Fixed Issues

### WR-01: DI2/DI3 beam compare, status read/clear indexing and status isolation have no oracle test

**Files modified:** `tests/time_mmio_api.c`, `tools/time_reference.py`, `docs/homebrew-vi-profile.md`, `docs/qualification.md`
**Commit:** 06a3217
**Applied fix:** Two vectors added inside existing cases (no new case, `time_cases` stays 16, no change to
`tools/check.py`, so no re-admission):

- `closed_di_isolation` (called from `vi_timing_closed_form`): a 46-word guest programs DI0 to DI3 for frame
  half-lines 2, 5, 7 and 8 (HCT values alternate 1 and 430 so no register can borrow a neighbour's), polls DI2
  and then DI3 to exact retired counts (36,040 and 41,188), reads the three earlier statuses held across half-line
  boundaries, clears DI2 only, reads all four, stores VTR (its reset value) and DI0 low while statuses are set,
  reads all four again, polls DPV to 264 (past the field start, retired 2,707,853) and reads all four a last time.
- an equalization vector in `vi_misprogramming`: VTR 0x004F (equalization 15, active 4) gives an 80-half-line
  second field, so the INT1 poll leaves after 3,114,544 retired.

All ten new expected values are `ref:` tagged and derived by `tools/time_reference.py` from its own instruction
model and beam (the hand derivations in the C comments, 36,040, 41,188, 2,707,853 and 3,114,544, agree with the
script). The reference reports 174 vectors and 268 tags (was 166 and 258); the two public documents now say so.
No reference extension was needed beyond the new derivation block.

Scratch mutants of a copy of `src/vi.h` (harness outside the repository), run against the previous test file
(HEAD before the fixes) and the new one:

| Mutant | Before | After |
|--------|--------|-------|
| `k < 4` to `k < 2` (DI2 and DI3 never compared) | survived | detected |
| status-read index aliased to DI0/DI1 (`... & 1u`) | survived | detected |
| status-clear index aliased to DI0/DI1 | survived | detected |
| any store to a read-write register clears every status | survived | detected |
| a DI-high clear clears every status | survived | detected |
| a field start clears held statuses | survived | detected |
| equalization mask `15u` to `7u` | survived | detected |
| HCT register index aliased (`k & 1u`) | survived | detected |

### WR-02: Comment claims profile ids are compared only in the constructor and the table, but behavior compares them at six sites

**Files modified:** `src/machine.c`
**Commit:** a9f7a77
**Applied fix:** Chose to correct the sentence, not the code (no behavior change). The comment now says that
`timed` and `windows` are the only per-profile flags behavior reads, that `family` is read only by the
constructor validation, that the decode forms read `homebrew_family()` (which compares the id with the synthetic
profile), and lists the other sites that compare it (`gc_destroy`, `gc_reset`, `gc_load`, `gc_load_homebrew` and
the two completion-pc tests in `gc_advance`). The listed sites were checked against the source. The diff hunk
contains only comment lines; the core builds with `-Werror` and the tests pass.

### WR-03: "Every expected value that carries a specification fact has an independent derivation" is not true of `allocation_api.c`

**Files modified:** `docs/homebrew-vi-profile.md`, `tests/allocation_api.c`
**Commit:** 14c3635
**Applied fix:** Chose to reword, not to derive the wrap literals. Deriving them would need the reference
checker to cover a second C file and a re-admission of `tools/check.py`, which is not cheap or clean here. The
Verification inventory now says every tagged literal of `tests/time_mmio_api.c` has a script derivation and that
`tests/allocation_api.c` does not (capability sums 7687 and 1543, VTR reset 0x0F06, 486,000,000 and the time-base
wrap literals), that the wrap literals are the only checks that drive the time-base high word nonzero, and what
the hand-checked basis is (12 x 0xFFFFFFFE = 51,539,607,528 ticks, 3 ticks per retired instruction, divisor 12:
51,539,607,570 and 0x100000001 after 14 retired, 51,539,607,579 and 0x100000002 after 17). The same basis is
recorded in a comment beside `VI_WRAP_TICKS`. Prose and a comment only.

### WR-04: The 192-program MMIO fuzz cannot reach a field start or the timing-register latch

**Files modified:** `tests/time_mmio_api.c`, `docs/homebrew-vi-profile.md`, `docs/qualification.md`
**Commit:** ebc3a8c
**Applied fix:** Chose to add long-run seeds (and to say plainly what the short ones cover), inside the existing
`mmio_stream_fuzz` case. Six long clean-loop programs (`fz_build_long`): six random in-range timing-register
stores (VTR, the four blanking halves, HTR0 low), a counted loop of the usual clean random operations for
`FIELD_RETIRED + 150,000` retired instructions (past the first field start by about 29 half-lines), then one read
of DI0 to DI3 and DPV and a spin, each run under call budgets 1, 17 and 4096 and compared in registers, CR, PC,
LR, CTR, ticks, time base and the RAM window. The gate asserts, per program, no stop, 2,852,764 retired and ticks
past the field start plus 20 half-lines; across programs it requires at least one program ending with a set
interrupt status and at least one whose final DPV departs from the nominal beam (so a programmed width or field
length was latched and in force). Observed: statuses set in 3 of 6 programs, timing changed in 5 of 6. The
header comment and both documents now state that the 192 short programs end 36,864 ticks in and never reach a
field start. Cost: `time_mmio_api` runs in 1.61 s in the normal lane and 4.44 s under ASan/UBSan in the CTest
lane (timeout 24 s). Gate controls on scratch copies: dropping the timing stores (empty timing class) and ending
the loop before the field start each fail the case. The long programs have no per-program oracle (agreement across
the three schedules only), as before; no divergence was found.

### IN-07: The alias end-of-RAM tests probe only the exact boundary

**Files modified:** `tests/time_mmio_api.c`
**Commit:** cfe5968
**Applied fix:** `window_fault_postconditions` now also runs, with the full existing postconditions (nothing
retires, registers, CR, LR, CTR, model time and RAM unchanged, sticky, same after reset), every naturally aligned
access from one byte to one word past both the cached (0x81800000) and the uncached (0xC1800000) end: byte
stores and `stbx` at +1 to +4, halfword loads and stores at +2 and +4, word loads and stores (and update forms)
at +4, `dcbf` at +1 to +4, and 0xFFFFFFFF for `stb`, `stbx` and `dcbf`. Scratch mutants of a copy of
`src/machine.c`:

| Mutant | Before | After |
|--------|--------|-------|
| uncached bound `o > RAM_SIZE + 4u` | survived | detected (the loosened core also crashed) |
| uncached bound `o > RAM_SIZE + 1u` | survived | detected |
| cached `mapped()` bound `<= ram_size + 4u` | survived | detected |

## Skipped Issues

None.

## Verification

All runs were in the main checkout (no worktree), after the last fix commit, on the development host (macOS on
Arm). Real output:

- `python3 tools/check.py --build-dir build`: exit 0, all stage lines PASS; CTest 10 of 10, `time_mmio_api` 1.61 s,
  `allocation_api` 0.33 s; the report's own total is 21.07 s.
- `python3 tools/check.py --build-dir build-sanitizers --sanitizers`: exit 0, all PASS including the actual
  ASan+UBSan compile and run; CTest 10 of 10, `time_mmio_api` 4.44 s of its 24 s timeout, `allocation_api` 0.99 s;
  the report's own total is 16.6 s.
- `python3 -I tools/time_reference.py --check tests/time_mmio_api.c`: `TIME_REF_PASS vectors=174 tags=268`.
- `python3 -I tools/time_reference.py --self-test`: `TIME_REF_SELFTEST_PASS cases=4 known_answers=14`.
- `python3 -I tools/forms_reference.py --check tests/forms_api.c`: `FORMS_REF_PASS vectors=224 tags=651`.
- The 14-06 normalized comparison against `build-phase14-baseline/` (normal and sanitizer reports, ignoring only
  timings, `time_cases`, `time_reference`, `allocation_cases` and the archive and header digests): exit 0, both
  normalized reports equal the baseline, both statuses `passed`, `allocation_cases` 8 and `time_cases` 16 in both.
  The `time_reference` receipt reads 174 vectors, 268 tags in both lanes.
- Exported symbols: the 16 baseline ones plus `gc_create_homebrew_ex` and `gc_read_guest_time` (18), none named
  `gc_test_`. `tools/build_surface.py`, `tools/build_compiled.py`, `tools/build_dol.py`, `tools/probe_vi.py`,
  `tools/bench.py`, `tools/bench_advance.c`, `consumer`, `.github/workflows/check.yml` and `docs/libfuturo-fit.md`
  equal BASE_REV in the working tree. `tools/check.py` and `fixtures/original-sum.json` are unchanged by these
  fixes, so no re-admission was needed. Working tree clean after the lanes.

Not observed: hosted CI, other hosts and compilers, and any hardware behavior. All new vectors are model-time
vectors of project-defined behavior; none claims hardware accuracy or tested atomicity of 32-bit window accesses.
`.planning/LESSONS.md` still quotes the historical 166 vectors and 258 tags from the phase close; it was not edited.

## Open (out of scope for this iteration)

Info findings from the review, not attempted: IN-01 (impossible-state fetch guard, necessity), IN-02 (`model_version`
phrase check cannot fail), IN-03 (size-prefix compatibility tied to `sizeof`), IN-04 (private planning locators in
public sources), IN-05 (`forms_reference.py` not bound into producer evidence), IN-06 (normal archive export list
not gated), IN-08 ("VI state unchanged on fault" not observable), IN-09 (unused `HLW_NOMINAL` tag and an
always-true comparison). IN-02, IN-05 and IN-06 would need an edit to `tools/check.py` and its one re-admission.

---

_Fixed: 2026-11-25T05:23:00Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
