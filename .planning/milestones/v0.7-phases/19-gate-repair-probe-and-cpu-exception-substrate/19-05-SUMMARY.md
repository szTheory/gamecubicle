---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 05
subsystem: oracle
tags: [oracle, interrupt, decrementer, ORACLE-01, stage-19o]
requires: [19-04]
provides:
  - "tools/irq_reference.py: stdlib-only interrupt/MSR/DEC oracle with --self-test, --check, --tags, --labels and --check-history"
  - "19-ORACLE-SOURCES.md: source-reading log with retrieval dates, per-fact source counts and recorded conflicts"
  - "stage 19o landed in fixtures/si-stages.txt; both canonical lanes green with the oracle self-test running"
affects: [19-06, 19-07, 19-08, 19-09, 19-11, 19-12, 19-13, 21]
key-files:
  created:
    - tools/irq_reference.py
    - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-ORACLE-SOURCES.md
  modified:
    - fixtures/si-stages.txt
key-decisions:
  - "Masks are rebuilt from the manuals' bit lists and compared with the locked literals 0x87C0FFFF, 0x4EF36 and 0xFF73; all three agree, no conflict with the requirements"
  - "DEC write anchors at the time base before the writing instruction (same rule as a time-base read in the profile document); first pending fetch index is 4 x (floor(i/4) + value + 1)"
  - "SRR1 copy list taken from the 750 user manual (bits 0, 5-9, 16-31); the Programming Environments Manual lists fewer bits; difference is invisible because reserved bits are masked, except PM (bit 29), recorded as a source conflict"
  - "--check treats a mangled keyword before 'ref:' (for example xref:) as a dropped tag, so the gate's dropped-tag control is detected for any group regardless of its required set"
requirements-completed: [ORACLE-01]
duration: 75min
completed: 2026-12-02
status: complete
commits: 1
plan_head_before: 4bb51efc3ec7b2d3193fdc316f28a7344bd4c5a5
plan_head_after: 63233eccf61704ec8b4c8720b0044b9b91f427e2
actuals:
  tokens: 21000
  tasks: 2
  commits: 1
---

# Phase 19 Plan 05: Independent interrupt and DEC oracle Summary

Stdlib-only oracle `tools/irq_reference.py` (ORACLE-01), authored from the NXP 750-family user manual,
the 32-bit Programming Environments Manual and the guest.c header algorithm, committed in one commit
(`63233ec`) before any commit touching `src/`, `include/` or interrupt tests; stage 19o landed and both
canonical lanes pass.

## What was built

- Tables and pure functions: MSR bit table (IBM numbers, value = 1 << (31 - n)) with behavior, stored-inert,
  refused and reserved classes; entry SRR1, entry MSR clear and rfi restore masks rebuilt from bit lists
  (equal to the locked literals); encoders for mfmsr, mtmsr, rfi, mfspr, mtspr (split SPR field) and the
  helper forms; entry, rfi, delivery and refusal predicates; the model clock (3 ticks per retired instruction,
  time base ticks/12).
- DEC: brute-force per-time-base-tick simulation (bit 0 transition 0 to 1), closed form, and an agreement check
  over a boundary table plus 2,000 seeded random writes (also DEC reads). Hand-computed deadlines: write 0, 1,
  10 at index 0 give pending before index 4, 8, 44; write 0 at index 2 gives 4.
- Scenario catalog with an event-level evaluator: tracer, EE gate, enable with line pending, entry from a pending
  line, level re-entry, storm bounded by the retire budget (63 entries in 64 retired), decrementer then external
  priority, DEC deadline cut, refused mtmsr and refused rfi.
- Surface: `--self-test` (61 cases, 20 known answers, six mutants rejected: three mask bits, two DEC off-by-ones,
  swapped priority), `--check FILE` (IRQ_REF_PASS / MISMATCH / MISSING on stdout, exit 1), `--tags --file`,
  `--labels` (16 project-defined rules plus the independence sentence), `--check-history [--since REV]`.
  `--tape-digest` deliberately not added (reserved for a Phase 21 model amendment).

## Verification (newly executed)

- `--self-test`: `IRQ_REF_SELFTEST_PASS cases=61 known_answers=20`, exit 0, empty stderr.
- Import audit: only argparse, pathlib, re, subprocess, sys.
- Unknown tag id -> `IRQ_REF_MISSING no_such_tag_id` (exit 1); file without tags -> `IRQ_REF_MISSING no_tags`; a flipped
  hex digit -> `IRQ_REF_MISMATCH`; a dropped (xref) tag -> `IRQ_REF_MISSING`, all on a synthetic int_api.c built from `--tags`.
- `--check-history` -> `IRQ_REF_HISTORY_PASS oracle=63233eccf617 first_impl=none`.
- `tools/check.py --preflight` and `--stage-controls` pass; both lanes (`build`, `build-sanitizers --sanitizers`)
  exit 0, receipts list 19o, v0.6 counts unchanged. `git diff 017c01a HEAD -- src include tests` is empty;
  `tools/check.py` untouched.

## Deviations from Plan

None - plan executed as written. The two tasks were merged into one commit as the plan intends ("one commit for
the whole oracle"). The Programming Environments Manual was no longer served at its current NXP address, so a
public archive snapshot of that address was used and recorded in the source log.

## Hand-off notes for consumer plans (19-07 to 19-13)

- Required tag ids per test file name are in `REQUIRED` inside the tool (for example `int_api.c` needs the five capability
  sums, `cap_interrupt`, the three masks, `vec_ext`, `sc_tracer_d0_srr1` and `sc_tracer_d0_msr`). `--check` also
  requires at least one registered guest word row (row ids in `ROWS`) and at least one tag. Missing ids or rows are added
  by a commit whose message starts `model amendment`, touching only the oracle.
- Tag id families: static ids, `w_<mnemonic>_<operands>` words (for example `w_mtmsr_r3`), `sc_<scenario>_<field>`
  scenario outputs and `dec_deadline_w<value>_i<index>` / `dec_read_w<value>_i<index>_n<fetch>`.
- A literal may be followed by `;`, `,` or `)` before its `/* ref:id */` comment.
- Model rule worth a reviewer's eye: a call that exhausts its budget delivers an interrupt at the first fetch of the next
  call (no delivery at the budget boundary); the scenario evaluator follows that rule.

## Known Stubs

None.

## Threat Flags

None (a Python tool with no network or file access beyond reading its arguments and running read-only git commands).

## Self-Check: PASSED

- tools/irq_reference.py, 19-ORACLE-SOURCES.md and this summary exist; commit 63233ec is an ancestor of HEAD.
