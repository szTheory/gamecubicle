---
phase: 16-probe-device-seam-and-si-register-file
plan: "02"
subsystem: oracle
tags: [oracle, si, python, tables, conflict-log, vectors]

requires:
  - phase: 14-time-and-vi
    provides: oracle pattern (tag inventory, c_rows/row_problems, import discipline) copied from video_reference.py and time_reference.py
provides:
  - tools/si_reference.py with tables T1-T8, CONFLICTS, a register-level model, hand-assembled vector catalogue, fuzz spec and import gate
  - docs/homebrew-si-profile.md with the eight final Phase-16 headings, four SI phrases and the conflict log
affects: [16-04, 16-06, 16-07, 16-08, 17, 18]

actuals:
  tokens: 19400
  tasks: 3
  commits: 3
plan_head_before: 0a2c6785c01633b3cc038437d2f4d6df79918a54
plan_head_after: 4f98fb25b40b53e2afb463e5eab28279c66c02f2

tech-stack:
  added: []
  patterns:
    - "Literal source-tagged tables plus a model written from the tables; every C literal and guest word re-derived"
    - "Vector rows as { name, { words } } with per-segment retired counts so host operations can sit between segments"

key-files:
  created:
    - tools/si_reference.py
    - docs/homebrew-si-profile.md
  modified: []

key-decisions:
  - "Manual transfers read command bytes from SIBUF byte 0 and write the response there; the poll path accepts only 0x40 mode 3 and every other poll command word is a refusal (UNRUN, no INBUF write, no RDST)"
  - "All project-defined freezes (reset values, length rule, refusal marker, lock skip, RDST clear on either word, motor decode, ID third byte, neutral origin, SISR bit 31 no-op) are decided in the oracle before any SI C code and labeled spec-derived, hardware-unverified"
  - "si_api.c vectors contain no TSTART store and no INBUF read after a poll; those live in si_transfer_api.c"

requirements-completed: [ORACLE-01]

coverage:
  - id: D1
    description: "Independent SI oracle: tables T1-T8 with source letters and tiers, check_rows, CONFLICTS, model, vectors, fuzz digest, import gate"
    requirement: ORACLE-01
    verification:
      - kind: unit
        ref: "python3 -I tools/si_reference.py --self-test (SI_REF_SELFTEST_PASS cases=25 known_answers=19)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Tag tables for the two SI test files, including caps_si 7735, si_base, id_word_port0 and the fuzz digest with six nonzero counters"
    requirement: ORACLE-01
    verification:
      - kind: unit
        ref: "plan Task 2 verify (V2): --tags for both files, 144 and 176 rows"
        status: pass
    human_judgment: false
  - id: D3
    description: "Profile document with eight headings, four phrases, ten conflict ids and one status line per source A-D; --check-doc ties it to the oracle"
    requirement: ORACLE-01
    verification:
      - kind: unit
        ref: "plan Task 3 verify (SI_REF_DOC_PASS conflicts=10, heading/phrase/source/host-path checks)"
        status: pass
    human_judgment: false

duration: "about 1h (start time not captured; estimate)"
completed: 2026-12-01
status: complete
---

# Phase 16 Plan 02: SI oracle and profile document Summary

**A stdlib-only SI oracle with 107 source-tagged table rows, a 10-entry conflict log and a register-level model now fixes every expected SI value, guest word and project-defined rule before any SI C code exists, and a public profile document with the final Phase-16 headings ties to it mechanically.**

## Performance

- **Tasks:** 3 of 3
- **Files created:** 2 (`tools/si_reference.py`, `docs/homebrew-si-profile.md`)
- **Self-test:** `SI_REF_SELFTEST_PASS cases=25 known_answers=19`, stderr empty; `--check-doc` prints `SI_REF_DOC_PASS conflicts=10`

## Accomplishments

- Tracer (Task 1): one register row flowed from table to tag, checker and self-test, with the AST import gate rejecting planted `subprocess`, `ctypes`, `os`, `from os import` and relative imports.
- Tables T1-T8 (Task 2) with `check_rows` enforcing Amendment 4 (two or more distinct letters with tier `two-source`, or explicit `single-source` / `project-defined`), a coherence check (T4 refuses exactly every mode byte but 3; the host button mask equals the union of the button map) and the docstring header note.
- A model written from the tables (store order, write-1-clear, lock, RDST, length rule, refusal marker, disconnected signature, poll path) drives 9 `si_api.c` vectors and 10 `si_transfer_api.c` vectors; each vector is a straight-line word row encoded with `forms_reference.d_form`, with expected trace values as tags.
- The fuzz stream (xorshift32 13/17/5, seed 0x51A0F00D, 64 programs of at most 48 accesses) is specified draw by draw in the `run_fuzz` docstring and derives `si_fuzz_digest` plus six counters, all nonzero (faults 56, norep 4, unrun 14, locks 32, rdst 18, tstart 5).
- Profile document (Task 3) in project words with public citations and one status line per source.

## Task Commits

1. **Task 1: oracle tracer and import gate** - `e4ddeef` (feat)
2. **Task 2: tables, conflicts, model, vectors, fuzz** - `2dca20f` (feat)
3. **Task 3: profile document and `--check-doc`** - `4f98fb2` (docs)

## Numbers recorded for later plans

| Item | Value |
|------|-------|
| Tag rows, `si_api.c` | 144 (9 vectors) |
| Tag rows, `si_transfer_api.c` | 176 (10 vectors) |
| Table rows | 107: 71 two-source, 33 project-defined, 3 single-source (T1 18, T2 31, T3 13, T4 7, T5 12, T6 4, T7 6, T8 16) |
| Stdlib modules used | argparse, ast, json, pathlib, re, sys, tempfile, plus `forms_reference` (allow-list also names hashlib, struct, fractions; none needed, FNV-1a-64 is hand-coded) |
| Vector groups, `si_api.c` | reset_reads, rw_ones, rw_pattern, inbuf_store_ignored, comcsr_fields, siexilk_bit, sisr_w1c, sisr_rdst_ro, outbuf_stride |
| Vector groups, `si_transfer_api.c` | id_clean, cmd_id, cmd_alias, cmd_poll, cmd_origin, zero_fill, refusals, disconnected, lock_rdst, tstart_sync |

Conflict ids: `rdst_polarity`, `inbuf_lock`, `siexilk_bit`, `stick_range`, `poll_y_unit`, `sicomcsr_channel_bits`, `sipoll_reset`, `motor_value_3`, `mode1_cy_anomaly`, `id_third_byte`.

Interfaces for 16-04, 16-06 and 16-07: CLI `--check FILE [--as NAME]`, `--self-test`, `--check-doc FILE`, `--tags --file NAME`, and one extra, `--rows --file NAME`, which prints each vector row in C form with a leading comment naming the host operations before each segment and the retired-instruction count of each segment. Markers: `SI_REF_PASS vectors=N tags=M`, `SI_REF_SELFTEST_PASS cases=N known_answers=M`, `SI_REF_DOC_PASS conflicts=N`, `SI_REF_MISSING|MISMATCH|UNKNOWN` (rows are reported as `row:<name>`), `SI_REF_FAIL:` on stderr. Guest conventions fixed here: r3 = SI base, r6 = trace base 0x80002000 (tag `trace_base_addr`), reads stored at trace word k, row ends with `b .` (0x48000000); a vector with several segments is one concatenated word row, and the C test advances exactly `seg<i>_words` retired instructions per segment, applying the listed host operations (set pad, poll) between them. Every vector starts from a fresh machine.

## Project-defined freezes and their rows

| Freeze | Table row (tier) |
|--------|------------------|
| reset values all 0 | T1 `reset_zero` (project-defined) |
| OUTBUF reserved bits read 0, mask 0x00FFFFFF | T1 `outbuf_reserved_zero` (project-defined) |
| INBUF stores ignored | T1 `inbuf_store_ignored` (project-defined) |
| INBUFH read lock | T1 `inbuf_read_lock` (single-source A) |
| RDST cleared by either INBUF word | T1 `inbuf_read_rdst` (project-defined) |
| holes fault | T1 `holes_fault` (project-defined) |
| buffer roles (SIBUF manual, INBUF poll, OUTBUF poll source) | T1 `buffers` (project-defined) |
| SICOMCSR writable mask, store order, synchronous TSTART, COMERR cleared at TSTART | T2 `comcsr_writable`, `comcsr_store_order`, `comcsr_tstart_sync`, `comcsr_comerr_start` (project-defined) |
| SISR bit 31 no-op, UNRUN refusal marker, ERRLATCH coupling | T2 `sisr_bit31`, `sisr_refusal_marker` (project-defined), `sisr_errlatch_clear` (single-source A) |
| N bit forced 0 | T3 `mode3_n_forced0` (project-defined) |
| every mode byte but 3 refused, unknown command refused, 0x42 refused | T4 rows, T5 `cmd_calibrate` (project-defined) |
| length rule (out short refuses, in short truncates, zero fill, out long ignored) | T5 `len_*` (project-defined) |
| poll path accepts only 0x40 mode 3, poll skipped during lock | T5 `poll_mode3_only`, `poll_lock_skip` (project-defined) |
| ID third byte 0x00, neutral origin | T6 `id_third_byte`, `origin_neutral` (project-defined) |
| motor value 3 and decode rule | T7 `motor_3`, `motor_decode` (project-defined) |
| button mask 0x1F7F, N bit mask | T8 `host_button_mask`, `n_bit_forced0` (project-defined) |

## Sources

Per-source license status as observed and recorded in the document: A no license text found; B zlib-style repository license with BSD notices on some portions, pad and serial-interface files without per-file headers in the copy read; C MIT; D GPL-2.0-or-later per file, facts only. This plan fetched no page, so every source line says `not re-fetched`; the pages were read by the v0.6 research lens earlier on the same day.

## Disagreements between the lens report and the tables

- The lens report lists the INBUFH bit layout under sources A and D only; T3 rows follow that (AD) and the mode-3 byte meanings carry A, B and D.
- SIEXILK bit 31 is sourced A and B only; D's bit 0 is logged as a conflict rather than counted as agreement.
- The lens report's mode 0-4 packing rows (T4 in the research) have no hardware content in this profile, so T4 here is the refusal table, as RESEARCH Pattern 5 already stated.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fuzz spec as literally worded left counters at zero**
- **Found during:** Task 2
- **Issue:** the first draw order (uniform register choice, shape 1/16, OUTBUF valid 1/4) produced `si_fuzz_rdst` 0 and `si_fuzz_tstart` 2, so the nonvacuity requirement failed.
- **Fix:** register picks use `d % 20` with 16..19 selecting SICOMCSR, injected 16-bit or misaligned accesses use `d % 64`, and an OUTBUF store becomes a valid poll word when `aux & 1 == 0`. The 70/20/10 mix, 1/8 TSTART rate, seed and program bounds are unchanged. Final counters are all nonzero; the draw order is written out in the `run_fuzz` docstring for the C re-implementation.
- **Files modified:** `tools/si_reference.py`
- **Commit:** `2dca20f`

**2. [Rule 2 - Missing critical] Vector rows needed a host-operation and segment contract**
- **Found during:** Task 2
- **Issue:** the lock and RDST sequences (a poll during the lock, a store change between polls) need host operations between guest accesses, which a single straight-line row cannot express, and 16-06 forbids INBUF reads after a poll in the `si_api.c` group.
- **Fix:** vectors carry segments with host operations in front; rows are concatenated and segment lengths are tagged (`<vector>_seg<i>_words`). The `si_api.c` group avoids INBUF reads after a poll; all of those live in `si_transfer_api.c`. Added a `--rows` mode so the C author copies rows from the oracle.
- **Files modified:** `tools/si_reference.py`
- **Commit:** `2dca20f`

**3. [Process] Plan verify commands**
- No defect found in the three `<automated>` blocks; each passed as written under bash (`V1`, `V2`, `V3`).

**Total deviations:** 2 auto-fixed (1 bug, 1 missing critical). **Impact:** none on scope; both are internal to the oracle and are documented for 16-06 and 16-07.

## Known Stubs

None.

## Threat Flags

None. The oracle reads no build output and no emulator result; the document holds no host path (grep gate passes).

## Self-Check: PASSED

`tools/si_reference.py` and `docs/homebrew-si-profile.md` exist; commits `e4ddeef`, `2dca20f`, `4f98fb2` are ancestors of HEAD; the three plan verify commands pass; `--self-test` prints `SI_REF_SELFTEST_PASS cases=25 known_answers=19`.
