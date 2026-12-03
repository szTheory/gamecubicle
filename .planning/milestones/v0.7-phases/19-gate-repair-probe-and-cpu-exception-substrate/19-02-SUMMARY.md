---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 02
subsystem: gate-tooling
tags: [gate, admission, stage-table, GATE-02]
requires: [19-01, 19-14]
provides:
  - "single batched admission of tools/check.py (closed v0.6 prefix, strict hook payload, Floor inventories, per-stage reference script, evidence globs, any-of phrases, per-campaign mutant sets and receipt keys, per-key receipt derivations)"
  - "14 inert marker-gated stage rows for Phases 19 to 21 transcribed from 19-ADMISSION-CONTRACT.md"
  - "--stage-controls flag (pure Python, about 0.6 s)"
affects: [19-03, 19-04, 19-05, 19-06, 19-07, 19-08, 19-09, 19-10, 19-11, 19-12, 19-13]
tech-stack:
  added: []
  patterns: [data-driven stage rows, per-campaign receipt keys, registry of independent receipt derivations]
key-files:
  modified:
    - tools/check.py
    - fixtures/original-sum.json
    - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-ADMISSION-CONTRACT.md
key-decisions:
  - "19p keeps requires none (contract binds); the closed prefix is enforced by validate_si_closed_prefix inside si_landed_checked, which canonical() uses"
  - "IRQ oracle and probe names are plain string constants, never ROOT / literal forms, so preflight does not demand files that land later"
  - "21d phrase list transcribed as six separate phrases split at the contract semicolons"
requirements-completed: [GATE-02]
duration: 75min
completed: 2026-12-02
status: complete
commits: 1
plan_head_before: ed2921e9cd261ae25d6b45895cb552f2c82373e6
plan_head_after: 9f25d33cf1a54a3669a32ab1d44f2a8317748d88
actuals:
  tokens: 26000
  tasks: 3
  commits: 1
---

# Phase 19 Plan 02: Batched check.py admission Summary

One reviewed admission of `tools/check.py` landed the whole v0.6 debt and enrolled every Phase 19 to 21 stage as inert marker-gated data, with both canonical lanes green and every v0.6 receipt value unchanged.

## Commits
- 9f25d33 `feat(19-02)`: tools/check.py, the one-line `source_sha256` pair of fixtures/original-sum.json, and the admission record appended to 19-ADMISSION-CONTRACT.md (Tasks 1 to 3 are one admitted pair by plan design).

## What was done
- Task 1, machinery: `SI_CLOSED_PREFIX` plus `validate_si_closed_prefix` and `si_landed_checked` (prefix, then pin; used by `canonical()`); strict hook `payload` parse (duplicate keys, bool versus int, empty object, missing group refused; the three SI proof hooks now carry status passed and zero producer invocations); `Floor` inventories (superset accepted, a missing name refused, plain sets exact; `report_controls` removes a required case); per-stage `reference_script` with (script, file) pairs and a per-script pattern registry (`REFERENCE_KINDS`, oracle never run unless landed); evidence `globs` (`si_glob_sources`, "SI stage glob matched nothing"); any-of phrase gates through `phrase_alternatives` / `phrase_present` for exactly the two interrupt phrases, including every string use inside `docs_controls()`; per-campaign mutant sets (`merged["campaigns"]`, `run_si_campaigns`, 18m keeps `si_mutants`, 21m writes `irq_mutants`); registry of per-key receipt derivations (`RECEIPT_DERIVATIONS`, `irq_output_expected`, pad message byte-identical); `--stage-controls`.
- Task 2, rows: 19p, 19o, 19i, 19f, 19d, 19s, 19l, 19c, 20l, 20n, 21u, 21g, 21m, 21d (20 rows total) with requires edges exactly as the contract (19c and 19s require 19d; 20l requires 19l; 21g, 21m, 21d require 21u). Table and contract agree (agreement command exits 0). Landed set still the six v0.6 ids; `fixtures/si-stages.txt` untouched.
- Task 3: full diff reviewed (only the removed lines of v0.6 code are the generalized ones listed below); `--admit`, python line of `reference_tools` restored by hand (3.14.4), `fixtures/original-sum.json` diff is exactly the `source_sha256` pair; `--preflight`, `--stage-controls`, then both lanes green.

## Controls and evidence
- `python3 tools/check.py --stage-controls` prints `PASS: stage controls` in about 0.6 s: 140 stage controls, 331 row controls (both landing orders step by step, requires-before-landing errors, every row's floor, exit-42, hook sample and payload alteration, campaign lines against each other's set, full-table monotone), 33 receipt-key controls, 10 campaign controls.
- Ten mutations of the new code (payload check skipped, exact floor, no-op prefix, 19c requiring 19l, always-true superset, merged campaign set, wrong label, bool as int, empty glob accepted, first-alternative-only phrases) were each rejected by `--stage-controls` (negative controls bite).
- `docs_controls()` returns 38 checks before and after (the canonical-only path with tuple phrases executed before the admission).
- Lane `build`: exit 0, about 67 s; lane `build-sanitizers`: exit 0, about 74 s. Both receipts: status passed, `si_stages_landed` the six v0.6 ids, `si_inventories` pad_api 13, si_api 6, si_guest_api 10, si_transfer_api 6 (unchanged), receipt keys `si_mutants` only.
- Admission digest of `tools/check.py`: `4449005cdccc2748329c64f1957f0b1898f8b4e2e377283549cfc6e05dd89f40`. Exactly two admissions of `fixtures/original-sum.json` exist since 017c01a (19-01 and this one). Any later need to edit `tools/check.py` in v0.7 is a defect to report.

## Deviations from Plan
**1. [Rule 2 - Missing critical functionality] Fixture-product admission files excluded generically from package-stale JSON probes.** `package_stale_control` excluded only the literal `fixtures/si/admission.json`. The enrolled 21g row has the same kind of admission file (`fixtures/irq/admission.json`), so the exclusion is now derived from every stage's `fixture_products`. Behavior for v0.6 is identical (the single excluded file is the same); without it a Phase 21 landing would have needed a third edit of the gate.

**2. [Rule 3 - Blocking] Literal of the closed-prefix message.** The acceptance criterion counts the literal at least twice, so the message constant is also asserted against the literal inside the prefix control.

No other deviations. The contract needed no amendment.

## Known Stubs
None (rows are inert data by design; each lands with the plan that creates its marker).

## Threat Flags
None. The new hook runner arguments are the same fixed-argument scripts; irq tool paths are repository constants.

## Self-Check: PASSED
Commit 9f25d33 is an ancestor of HEAD; `tools/check.py`, `fixtures/original-sum.json` and the contract exist and the admission digest equals the sha256 of `tools/check.py`; `commits: 1` measured from the plan ledger.
