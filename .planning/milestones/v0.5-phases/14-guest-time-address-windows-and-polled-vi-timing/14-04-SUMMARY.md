---
phase: 14-guest-time-address-windows-and-polled-vi-timing
plan: "04"
subsystem: verification-tooling
tags: [independent-derivation, exact-rationals, ntsc-anchors, instruction-model, tag-check, self-test, write-stream-fuzz, planted-mutants]

requires:
  - phase: 14-guest-time-address-windows-and-polled-vi-timing
    provides: "14-01..14-03: tests/time_mmio_api.c with fifteen cases and 238 tagged literals (the lists in those summaries), the beam and the slice-to-deadline advance whose behavior the reference must reproduce"
provides:
  - tools/time_reference.py, a stdlib-only independent derivation of every tagged literal with --check (one TIME_REF_PASS line) and --self-test (four mutation classes and 14 known answers)
  - 258 tagged literals in tests/time_mmio_api.c (238 existing plus 20 added on program inputs and status or word-mask expectations), each derived once, with the independence rule and both command lines in the file header
  - the mmio_stream_fuzz case, the sixteenth and last case of time_mmio_api
  - fifteen planted mutants shown to fail for their intended reasons on git-archive scratch copies (gitignored log), plus two extra probes
affects: [14-05, 14-06]

# Actuals (#2632): chars/4 over the added lines of the tools and tests diff from plan_head_before to plan_head_after
actuals:
  tokens: 16162
  tasks: 3
  commits: 2
plan_head_before: 3221f0ca625f15659078bf86861203d65e77b5b1
plan_head_after: 76bf7f12fcec5d278b0b4f8667d579c6bb03a699

tech-stack:
  added: []
  patterns:
    - "A reference script imports the Phase 13 field encoders by explicit path (sys.path.insert of its own directory, bytecode off) because -I drops the script directory; its imports are checked by an AST gate (no subprocess, ctypes or os)"
    - "An instruction-level model of each guest program over a beam written from the stated rules, made fast by exact steady-state loop skipping: at a taken backward branch an iteration identical to the last one (same registers, no store, beam version unchanged) is repeated without execution up to the next beam event, never past a retired limit"
    - "Exact rationals only (fractions.Fraction): subcarrier 315/88 MHz asserted to round to the cited 3.579545, line rate 2 x subcarrier / 455 = 9/572 MHz, 30,888 ticks per line, 15,444 = 429 x 36 per half-line, field 8,108,100 = 486e6 x 1001 / 60000"
    - "A tag the reference cannot derive from a source is a missing derivation, not a literal to bend: the check prints MISSING, MISMATCH or UNKNOWN per id and exits 1"

key-files:
  created:
    - tools/time_reference.py
  modified:
    - tests/time_mmio_api.c

key-decisions:
  - "tools/time_reference.py shares no code with src/, never reads build output and never runs the emulator; it takes the beam rules from the 14-03 decisions (latch at field start, live display-interrupt compare, status set whatever ENB says, frame half-line restarts with the first-parity field) and its register layouts from the field descriptions in 14-VI-SOURCES.md"
  - "Program inputs and expectations that depend on them are tagged too (burner n at three places, the split total, the status read-backs 0x9003, 0x9107, 0x9001, 0x9108, 0x8003, the one-deadline reads, three composed word masks, the profile RAM base and size): 20 new ids, so a changed program no longer slips past an unchanged expectation"
  - "mmio_stream_fuzz: modes 0 and 2 close their 64 words with a branch back to the first word (not the plan's b .) so the VI is read after every half-line boundary; modes 1 and 3 spin on b ."
  - "Planted mutants run only against git archive HEAD copies; the log holds exactly the fifteen named mutants, and probes outside that set are logged apart"

patterns-established:
  - "Run the unmutated archive through the same harness first (MUTATION_SURVIVED means the suite passed): the control proves a survivor is not a harness fault"
  - "A guard defended twice (an alignment check and an odd-offset lookup) needs a mutant that removes both before the second defense is visible"

requirements-completed: [TIME-02, MMIO-01, VI-01, VI-02]

coverage:
  - id: D1
    description: "Every tagged literal in tests/time_mmio_api.c (instruction words, closed-form retired counts and ticks, time-base values, register offsets, masks and resets, fallback values, capability values) is re-derived by tools/time_reference.py from the NTSC broadcast standard, the PowerPC field layouts, the VI field layouts and the stated timing rules; no C literal needed correction"
    requirement: "TIME-02, VI-01, VI-02"
    verification:
      - kind: other
        ref: "python3 -I tools/time_reference.py --check tests/time_mmio_api.c: exactly one line, TIME_REF_PASS vectors=166 tags=258 (0.19 s); AST import gate over the script: no subprocess, ctypes or os"
        status: pass
    human_judgment: false
  - id: D2
    description: "The derivation proves it can fail: --self-test passes on the pristine file, 14 known answers hold (30,888 ticks per line, 15,444 = 429 x 36, 8,108,100, 16,216,200, lhz and mfspr words, DPV 525 at tick 16,216,199 and 1 at 16,216,200, the 20,597 and 10,299 poll counts, the controls 20,594 to 20,596, the re-fire tick), and a flipped literal, a renamed tag (missing and unknown) and a duplicated tag are each caught"
    requirement: "VI-02"
    verification:
      - kind: other
        ref: "python3 -I tools/time_reference.py --self-test: one line, TIME_REF_SELFTEST_PASS cases=4 known_answers=14 (0.20 s, empty stderr); a tagged hexadecimal literal exists for the canonical mutation control"
        status: pass
    human_judgment: false
  - id: D3
    description: "mmio_stream_fuzz: 192 deterministic 64-word programs (seed 0x5ec0b1e3, xorshift32) of pointer loads, value loads, stores of widths 1, 2 and 4, loads, indexed loads and addi, half touching only valid places and half pointing anywhere; each runs to 12,288 retired instructions or its first sticky stop under budgets 1, 17 and 4096 with identical registers, CR, PC, LR, CTR, stop, instruction, ticks, timebase and 4 KiB RAM window, ticks = 3 x retired, a repeat call after a stop retires 0 with state unchanged; 96 programs end in GC_MEMORY_FAULT, 96 exhaust their budget and all 96 valid-only programs do"
    requirement: "MMIO-01, VI-02"
    verification:
      - kind: integration
        ref: "./build/time_mmio_api case mmio_stream_fuzz (3,758,232 checks) and all sixteen cases pass in normal (0.89 s) and ASan/UBSan (3.8 to 5.2 s) builds"
        status: pass
    human_judgment: false
  - id: D4
    description: "Fifteen planted mutants (K 2 and 4, time-base divisor 8 and 16, skipped and duplicated boundary, > visibility, flipped HCT half, lost alias write, swapped 32-bit halves, DPV without the 1, accepted byte store and misaligned half, time added on a fault, removed HLW clamp) are each detected by time_mmio_api; none is claimed equivalent"
    requirement: "TIME-02, MMIO-01, VI-01, VI-02"
    verification:
      - kind: other
        ref: "build-phase14-baseline/mutations.log (gitignored): fifteen MUTATION_DETECTED lines, one per name; log validator exit 0; the unmutated archive through the same harness passes"
        status: pass
    human_judgment: false
  - id: D5
    description: "Existing evidence is unchanged at the plan boundary: both canonical lanes pass, normalized reports equal the pre-phase baseline with allocation_cases 4, ctest -N is 9, and the ASan/UBSan time_mmio_api runs all sixteen cases"
    requirement: "TIME-02"
    verification:
      - kind: other
        ref: "python3 tools/check.py --build-dir build and --build-dir build-sanitizers --sanitizers: status passed (12.9 s and 11.0 s wall); normalized comparison against build-phase14-baseline exit 0; copies are check-report-14-04.json and check-report-sanitizers-14-04.json"
        status: pass
    human_judgment: false

duration: 25min
completed: 2026-11-24
status: complete
---

# Phase 14 Plan 04: Independent derivation, write-stream fuzz and planted mutants Summary

**tools/time_reference.py re-derives all 258 tagged literals of tests/time_mmio_api.c from exact NTSC rationals, the PowerPC and VI field layouts and an instruction-level model of each polling guest over its own beam (no C literal needed correction), proves with a four-mutation self-test that it can fail, the sixteenth case fuzzes 192 MMIO and VI programs for split invariance, and fifteen planted mutants are each detected for their intended reason with both canonical lanes still green.**

## Performance

- **Duration:** 25 min (start about 2026-11-25T03:31Z, just after the 14-03 close-out commit; first task committed 03:46Z, SUMMARY committed 03:56Z, UTC)
- **Tasks:** 3 (one tracer, two auto)
- **Commits:** 2 production commits (Task 3 produced only gitignored evidence, so it has no commit)
- **Files:** 2 (1 created, 1 modified)

## Accomplishments

- **Independent derivation (Task 1, tracer):** `tools/time_reference.py` (1,086 lines, stdlib only) defines each id once in six families: words composed from the forms_reference field encoders plus new `lis`, `addi`, `ori`, `lwz`, `stw`, `cmplwi`, `bc`, `b`, `mfspr`, `mftb`, `mtspr`, `bclr` encoders; time constants (K 3 with the largest-K-that-keeps-one-deadline-per-call check, divisor 486e6 / (162e6 / 4) = 12, struct size from the layout); capability sums; the address map; the 34-half VI file as field lists whose union is the mask and whose defaults are the reset (VTR from EQU 6 and ACV 240, DI0 from 525 // 2 + 1 = 263 and HLW + 1 = 430, the field sums 525 for both parities); and the NTSC anchors as `Fraction` identities. Polling counts come from `Cpu`, a decoder and interpreter of the dozen words the programs use, over `Beam`, a half-line beam written from the stated rules; it is not a port of `src/machine.c` and the script never reads the source.
- **Exact steady-state loop skipping:** at a taken backward branch an iteration identical to the previous one (same registers, CR, CTR, LR, no store, beam version unchanged) is repeated without execution up to the next beam event and never past a retired limit. The 13,240,661-instruction field-2047 vector takes 15,446 interpreted steps; the whole derivation runs in about 0.1 s. Soundness is checked inside the script (the 20,597-instruction DPV poll retires the same count unskipped) and in scratch (the 2,702,703 second-field poll and the HLW 342 DPV poll are identical with skipping off).
- **Tags (Task 1):** 238 existing ids all matched on the first run; 20 new ids tag program inputs and expectations that had none (burner n at three places, the split total, seven status read-backs, three composed word masks, the DPV and DPH word, the profile RAM base and size). The header of `tests/time_mmio_api.c` now states the independence rule and both command lines. Output: `TIME_REF_PASS vectors=166 tags=258`.
- **Self-test and known answers (Task 2):** `TIME_REF_SELFTEST_PASS cases=4 known_answers=14`: the pristine file passes, the 14 known answers hold, a flipped literal gives MISMATCH, a renamed first tag gives MISSING and UNKNOWN, a duplicated tag gives MISMATCH. The tag grammar accepts `UINT64_C(...)` and `l`/`L` suffixes (no current tag exceeds 32 bits).
- **Write-stream fuzz (Task 2):** `mmio_stream_fuzz` (3,758,232 checks). The full run of all sixteen cases takes 0.89 s normal and 3.8 to 5.2 s under ASan/UBSan (three runs on a loaded shared host), so the 14-05 CTest timeout of 20 s keeps a margin of about four.
- **Planted mutants (Task 3):** fifteen scratch copies, each one textual replacement matching exactly once, each built in Release with only the `time_mmio_api` target; the control (unmutated archive, same harness) passes.
- **Plan boundary (Task 3):** both canonical lanes pass (normal 12.9 s, sanitizer 11.0 s wall, one run each on one shared host); normalized reports equal the pre-phase baseline; `allocation_cases` 4; `ctest -N` 9.

## Task Commits

1. **Task 1: Independent derivation of every tagged literal, end to end through --check (tracer)** - `93e589f` (feat). Tracer gate in auto mode: both `<verify>` commands re-run on the committed state and passed; logged `Tracer verified end-to-end - expanding`.
2. **Task 2: Reference self-test, known answers and the write-stream fuzz case** - `76bf7f1` (test).
3. **Task 3: Planted mutants on scratch copies and plan-boundary equivalence** - no commit: the runner, the log and the report copies live in the gitignored `build-phase14-baseline/`.

**Plan metadata:** committed with this SUMMARY and the state update (docs commits).

## Files Created/Modified

- `tools/time_reference.py` - independent derivation, `--check` and `--self-test`, `TIME_REF_*` markers
- `tests/time_mmio_api.c` - header note, 20 more tags, `mmio_stream_fuzz` and its generator (sixteen cases)

## Decisions Made

See `key-decisions`. Judgement calls left to execution: how deep to model the guests (an instruction-level interpreter rather than per-loop formulas, so program indices and r3 values come out of the model too), which untagged expectations to tag (those that are model outputs or program inputs, not the loop-control pc indices passed to `leave_loop`), and the loop-back closing branch in two fuzz modes.

## Deviations from Plan

### Refinements and findings

**1. [Reconciliation, beyond the plan's list] Twenty ids were added to the tagged set.** The plan says every spec literal carries exactly one tag; twenty expected values and program inputs had none (see Accomplishments). All twenty matched on the first derivation. Not tagged, on purpose: the `control_index` and `exit_index` arguments of `leave_loop` and the loop-length constants, which are program structure rather than spec facts (the model computes the exit counts from the program words, and the runtime test checks the pcs at `n - 1` and `n`).

**2. [Finding, no change needed] No tagged C literal disagreed with the derivation.** Every closed-form count the 14-03 hand derivations produced (20,597, 10,299, 5,415,701, 2,702,703, 5,405,403, 5,395,109, 2,707,852, 2,706,808, 2,708,836, 5,405,404, 4,857,304, 5,922,004, 13,240,661, 5,405,405, 2,710,913, 2,707,851, 2,718,149, 1,019,309, 2,706,809, 10,301, 2,702,705, 5,384,811, 5,395,107, 20,595, 20,597, 25,743, the split entries 2,574 and 675,676 and the rest) was reproduced by the independent model. The model and the emulator share the stated rules (project-defined latch, compare and visibility rules), so the agreement shows the implementation and the hand derivations follow those rules, not that the rules match hardware.

**3. [Plan description refined] The fuzz programs of modes 0 and 2 loop back instead of ending in `b .`.** A straight 64-word program reads the VI inside its first 190 ticks, before any half-line boundary, so only a loop makes the schedules disagree if a boundary is processed in a different place. Modes 1 and 3 close with `b .` as the plan states.

**4. [Mutant mechanism differs from the plan's wording] `mmio_misaligned_accepted` is detected through the uncached alias, not the VI half.** Dropping the alignment check from the 16-bit slow path leaves a halfword at 0xCC002001 refused anyway, because `vi_lookup` rejects every odd offset independently; the case that fails is `window_fault_postconditions` (an `lhz` at 0xC0000001). An extra probe that drops both guards fails `mmio_width_matrix` (0xCC002001) and `window_fault_postconditions`, so the VI half is covered, but only by removing the second defense too.

**5. [Plan boundary] Task 3 has no commit.** Its evidence is gitignored by design; the SUMMARY carries the table.

No Rule 1 to 3 code fix was needed and no source file under `src/` or `include/` changed. **Total deviations:** 0 auto-fixed, 1 reconciliation addition, 1 finding, 2 refinements.

## Issues Encountered

- A first draft of the interpreter retired one instruction too few for a self-branching `bdnz` (the remaining count was added without the current execution); the burner vector exposed it before any tag was compared and it was fixed in the closed form.
- The 14-04 plan's Task 1 and 2 split put `--self-test` in Task 2; the script was written whole and the Task 1 commit holds a reduced copy without the self-test code, so each commit matches its task.

## Planted Mutants (build-phase14-baseline/mutations.log; one line each, none equivalent)

| Mutant | Replacement | Detected by | Why it must trip |
|--------|-------------|-------------|------------------|
| k2 | ticks per retired instruction 3 to 2 | 14 cases (all but the two profile and register-count cases) | ticks are 3 x retired everywhere; the closed forms are in ticks |
| k4 | 3 to 4 | compile | `K x 4096 = 16,384` is not below the 12,312-tick minimum half-line; the static assertion fails |
| div8 | time-base divisor 12 to 8 | time_guest_time, time_base_vectors, time_base_split, vi_split_invariance, mmio_stream_fuzz | the burner TBL becomes 375,002 instead of 250,001 |
| div16 | 12 to 16 | the same five | TBL becomes 187,501 |
| skip_boundary | next deadline two half-lines later | vi_timing_closed_form, vi_split_invariance, vi_one_deadline, vi_misprogramming | the DPV poll retired count changes |
| dup_boundary | the boundary handler called twice per deadline | the same four | the DPV poll leaves early |
| gt_visibility | deadline test `>=` to `>` | timeout (60 s) | at tick equal to the deadline the slice has room 0, no progress and no boundary: no call returns |
| hct_flip | second-half selection inverted | the same four | an INT poll for HCT 1 targets half-line 3 instead of 2 |
| alias_write_lost | word store through the uncached alias skipped | window_alias_matrix | the cached read of an uncached store returns zero |
| halves_swapped | 32-bit MMIO write order of values swapped | mmio_width_matrix | HTR0 0x476901AD reads back with its halves exchanged and masked |
| dpv_no_one | DPV without the 1 | vi_register_table, mmio_width_matrix, vi_timing_closed_form, vi_one_deadline, vi_misprogramming | DPV reads 0 at reset where 1 is the contract |
| mmio_byte_accepted | byte store to the VI block performs a write | mmio_width_matrix | the byte fault vectors at mapped halves do not fault |
| mmio_misaligned_accepted | 16-bit load alignment check dropped | window_fault_postconditions | the halfword at 0xC0000001 must fault (see deviation 4) |
| fault_adds_time | tick increment before the result test | time_guest_time, time_base_refusals, window_fault_postconditions, vi_register_table, mmio_width_matrix, mmio_stream_fuzz | a refused or faulting word advances model time |
| clamp_removed | HLW lower clamp 342 replaced by 1 | vi_misprogramming | HLW 1 and 341 are kept instead of falling back to 429 |

Extra probes, logged apart (`mutations-extra.log`): both odd-half guards dropped, `vi_odd_half_both_guards`, detected by `window_fault_postconditions` and `mmio_width_matrix`; removal of the second `vi_lookup` in the 32-bit accessors, `second_lookup_removed`, **survives and is equivalent** (the hole-in-one-half case is unreachable, found in 14-02), so the 32-bit atomicity is still not claimed as tested.

## Tagged Literals Added for the Gate

20 ids: `time_burner_n`, `time_vec_n`, `time_split_n`, `time_split_total`, `time_info_ram_base`, `time_info_ram_size`, `vi_dpv3_ctl_compare_value`, `vi_dpv3_ctl_branch_value`, `vi_second_seen`, `vi_wrap_seen`, `vi_one_deadline_seen_first`, `vi_one_deadline_clear`, `vi_one_deadline_seen_second`, `vi_midvtr_dpv_field_start`, `vi_vct3_seen`, `vi_field1_seen`, `vi_disabled_seen`, `vi_htr0_word_mask`, `vi_di3_word_mask`, `vi_dpv_dph_word_early`.

## Known Stubs

None.

## Threat Flags

None beyond the plan's register. T-14-15: the script has no process, ctypes or os import (AST gate), reads only the C file and the imported forms_reference, and the self-test proves mismatches are caught. T-14-16: one explicit insert of the script's own directory, a tracked repo file imported read-only, bytecode suppressed. T-14-17: `mmio_stream_fuzz` runs in the ASan/UBSan build with outcome-class checks. T-14-18: every mutant runs on a `git archive` copy and each replacement must match exactly once. T-14-SC-04: no package install.

## Next Phase Readiness

14-05 enrolls `tools/time_reference.py` and `time_mmio_api` in the canonical gate. Facts it needs: the script prints exactly one stdout line and an empty stderr for each mode (`TIME_REF_PASS vectors=166 tags=258`, `TIME_REF_SELFTEST_PASS cases=4 known_answers=14`, each about 0.2 s wall, no build needed); the canonical flip control (the first hexadecimal literal before a tag, a `UINT32_C(0x80000000)` base) and the dropped-tag control (the first `ref` tag) each produce `TIME_REF_MISMATCH` and `TIME_REF_MISSING` as their first line; the script imports `tools/forms_reference.py` by path, so a digest binding of `tools/time_reference.py` alone does not cover its encoders (decide whether to bind `forms_reference.py` too); `time_mmio_api` takes 3.8 to 5.2 s under ASan/UBSan and 0.9 s normal, so a CTest timeout of 20 s fits; the sixteen case names are final. The private wrap seam and the allocation-inventory extension named in the research are not in this plan's scope and stay with 14-05. Requirements TIME-02, MMIO-01, VI-01 and VI-02 are declared again by 14-05 and 14-06, so the shared-ID gate leaves all four pending (nothing was marked complete).

## Self-Check: PASSED

- Created and modified files exist: `tools/time_reference.py`, `tests/time_mmio_api.c`; gitignored evidence exists: `mutations.log`, `mutations/run_mutants.py`, `check-report-14-04.json`, `check-report-sanitizers-14-04.json`.
- Commits reachable from HEAD: `93e589f`, `76bf7f1`; `gsd check evaluation-scope --plan 14-04 --commits-only` resolved both.
- Verification re-run and passing: the reference check and AST gate, the fifteen- and sixteen-case JSON checks, the self-test, the mutation log validator, both canonical lanes with the normalized comparison.
