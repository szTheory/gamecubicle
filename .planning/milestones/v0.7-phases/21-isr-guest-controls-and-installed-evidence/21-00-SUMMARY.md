---
phase: 21-isr-guest-controls-and-installed-evidence
plan: 00
subsystem: gate
tags: [check.py, admission, phrase-damage, tape-digest, WR-01, G-01]
requires:
  - phase: 19-gate-repair-probe-and-cpu-exception-substrate
    provides: the closed gate, source_sha256 admission and review item WR-01
provides:
  - damage_phrase helper (one-word stage phrases can be damaged, a no-op damage is refused)
  - strict irq_output_expected with irq_digest_required (tolerance ends when stage 21g lands)
  - the one owner-authorized admission (G-01) of tools/check.py
affects: [21-01, 21-02, 21-03, 21-04, 21-05, 21-06, 21-07, 21-08]
status: complete
actuals:
  tokens: 9000
  tasks: 3
  commits: 2
plan_head_before: 416e7dc252b44cb326003f4df7d76837108107ec
plan_head_after: 1524fa4e5a773aa3448d5627d405872edbdb5f22
tech-stack:
  added: []
  patterns: ["admission by text replacement of source_sha256 only, edit and admission in one commit"]
key-files:
  created: []
  modified: [tools/check.py, fixtures/original-sum.json, .planning/REQUIREMENTS.md, .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-ADMISSION-CONTRACT.md]
key-decisions:
  - "A one-word phrase is damaged by dropping its last character; a multi-word phrase loses its last word; a damage that changes nothing or leaves the gate satisfied raises one message"
  - "Before stage 21g only an absent oracle and argparse exit 2 naming --tape-digest are tolerated; once 21g has landed nothing is"
requirements-completed: []
duration: 25min
completed: 2026-12-03
---

# Phase 21 Plan 00: Owner-authorized gate admission Summary

The single batched edit of `tools/check.py` (owner decision G-01) repairs the stage phrase-damage control so the one-word phrase `spec-derived` of row 21d can be damaged, and closes Phase 19 review item WR-01 so a crashing IRQ oracle can no longer be skipped silently.

## What changed

- `tools/check.py`: functions `docs_controls`, `irq_output_expected` and `si_receipt_key_controls` changed; helpers `damage_phrase` and `irq_digest_required` added; no module-level statement, stage row, name, floor, tag, pin or hook changed (AST comparison against 2e68a2d passes).
- `fixtures/original-sum.json`: `source_sha256` only (one line), by text replacement; `--admit` was not run.
- Control counts: `docs_controls` 38 to 43, `si_receipt_key_controls` 33 to 41.
- Decision records: GATE-02 extension note in REQUIREMENTS.md (status stays Complete), G-01 entry under Amendments in the Phase 19 admission contract.

From this commit on `tools/check.py` and `fixtures/original-sum.json` are frozen again. Every guard of plans 21-01 to 21-08 compares them with the `admission_commit` line below (never with a bare HEAD). A further need to edit either file is a defect to report.

## Evidence

admission_commit: 1524fa4e5a773aa3448d5627d405872edbdb5f22
admission_source_sha256: 983f2b855400c8ad3a16ba48b455a27a8a818671a51b0c62161a98a2c350f80f
admission_count_v07: 3
tables_diff: TABLES_DIFF changed=0 added=0 names=94
mutants_detected: 3
lane_normal: exit=0
lane_sanitizer: exit=0
host: Darwin arm64

## Deviations from Plan

### Auto-fixed Issues

None to code. One note on the checker concern about the control-count threshold: the plan's `si_receipt_key_controls() >= 40` was kept unchanged and is honestly met by the final count of 41 (10 new oracle controls replace the 2 old ones: 2 required-state, 2 tolerated, 6 refused). `docs_controls() >= 43` is met exactly (5 new controls). No gate was lowered.

The `mutant` mode of the proof helper counts any ValueError as detected. The mutants were also checked for reason: `required_ignored` is refused by "an unknown-flag oracle once required" accepted, `damage_noop` by "cannot damage the phrase gate", and `tolerate_any_exit` by a ValueError from the very first tolerated-oracle control (the AST gate and the plan's own acceptance commands carry the rest).

## Known Stubs

None.

## Threat Flags

None.

## Self-Check: PASSED
