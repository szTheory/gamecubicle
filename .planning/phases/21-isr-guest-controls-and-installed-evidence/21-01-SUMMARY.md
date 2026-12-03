---
phase: 21-isr-guest-controls-and-installed-evidence
plan: 01
subsystem: oracle
tags: [irq_reference, model-amendment, tape-digest, guest-counters, oracle-map, bench-preregistration]
requires:
  - phase: 21-isr-guest-controls-and-installed-evidence
    provides: plan 21-00 owner-authorized gate admission (check.py and original-sum.json frozen again at admission_commit 1524fa4e5a773aa3448d5627d405872edbdb5f22)
provides:
  - "--tape-digest (the v0.6 pixel and rumble digest line) and --guest-counters (six ISR guest handler counters) in tools/irq_reference.py"
  - "oracle scenarios rfi_align, late_enable_storm, starved_isr, wrong_profile, five new hand-assembled rows, REQUIRED ids and REQUIRED_ROWS for the unit and guest test files"
  - "21-ORACLE-MAP.md (floor to oracle id map for plan 21-02, provisional mutant primary cases for plan 21-06)"
  - "21-BENCH.md (pre-registered int_guest bound and numeric cost budgets) and the CONTEXT planning amendments A-01 to A-06"
affects: [21-02, 21-03, 21-04, 21-05, 21-06, 21-07, 21-08]
status: complete
actuals:
  tokens: 11600
  tasks: 3
  commits: 4
plan_head_before: 6f7a8e11f970ce8de69266af130ade5589b780df
plan_head_after: fd9b9304ff1f0e68ec769ed15dae828f73badb4c
tech-stack:
  added: []
  patterns: ["oracle observation points stated per counter key", "legacy-profile refusal as a scenario flag of the oracle engine", "bench and cost bounds registered as numeric literals before any measured object exists"]
key-files:
  created:
    - .planning/phases/21-isr-guest-controls-and-installed-evidence/21-ORACLE-MAP.md
    - .planning/phases/21-isr-guest-controls-and-installed-evidence/21-BENCH.md
  modified:
    - tools/irq_reference.py
    - .planning/phases/21-isr-guest-controls-and-installed-evidence/21-CONTEXT.md
key-decisions:
  - "Counter observation points: vi, si, dec, spurious entries and the frame word are the values the guest publishes into its mailbox at done (18, 0, 0, 0, 9); ext_entries is the inspector's taken external counter at the end of the 19-field window (19)"
  - "SI entries are derived as 0 from the rule that the SI line needs a SICOMCSR mask bit and the guest never stores SICOMCSR"
  - "Wrong-profile refusal is modeled for the five exception forms (mtmsr, mtdec, mtsrr0, mtsrr1, rfi) at their own index, state unchanged; the wrong-profile guest row starts with the mtmsr prologue, refused at index 2"
requirements-completed: []
duration: 95min
completed: 2026-12-03
---

# Phase 21 Plan 01: Oracle amendments, floor map and bench pre-registration Summary

The independent oracle now answers the v0.6 tape digest line and the six ISR guest handler counters from its own closed forms, covers all 17 stage 21u floors with resolving ids, and the bench bound and cost budgets are committed as numeric literals before any Phase 21 measured object exists.

## What changed

- Model amendment 1 (`1724c71`, touches only `tools/irq_reference.py`): `--tape-digest` prints `{"bytes": 5836800, "fields": 19, "fnv1a64": "015c5382976e4725", "rumble_fnv1a64": "1c7eb80bd0d93265"}` (bytes derived from 19 fields x 1280 bytes x 240 rows; hashes are the v0.6 literals that the canonical gate cross-checks against the live SI derivation on every run). `--guest-counters` prints `{"dec_entries": 0, "ext_entries": 19, "frame_word": 9, "si_entries": 0, "spurious_entries": 0, "vi_entries": 18}`, derived from the DI0 and DI1 raise schedules (DI0 at 5,405,400 x k for k = 1..9, DI1 at 2,697,552 + 5,405,400 x k for k = 0..9) over the 51,351,300-instruction window, the decrementer deadline (62,914,564 at the earliest, beyond the window) and the SI mask rule. Tags `guest_*` and the REQUIRED group of `irq_guest_api.c` (3 to 9 ids).
- Model amendment 2 (`cb58478`, only the oracle): scenarios `rfi_align`, `late_enable_storm` (95 entries, budget 200), `starved_isr` (500 entries, budget 11,796) and `wrong_profile` (refused at index 2), the legacy-profile engine flag with label `legacy_profile_refuses_exception_forms`, rows `irq_unit_rfi_align_handler`, `irq_unit_late_enable_main`, `irq_guest_wrong_profile_main`, `irq_guest_starved_main`, `irq_guest_starved_handler`, `REQUIRED_ROWS` for `irq_guest_api.c`, REQUIRED ids for `irq_unit_api.c` (21 new), and two rfi mask mutants in the self-test.
- Oracle self-test: `IRQ_REF_SELFTEST_PASS cases=157 known_answers=72` (baseline 135 and 65).
- `21-ORACLE-MAP.md` (`e877a43`): the 17 floors, none left as a gap (13 map to ids that existed at plan start, 4 were added), the guest helper rows and counter tags, and the 15 provisional mutant primary cases.
- `21-BENCH.md` and the `21-CONTEXT.md` section "Planning amendments (2026-12-02)" (`fd9b930`): items A-01 to A-06.

## Cost budget literals (measured in this plan, one host, `Darwin arm64`)

Three warm rounds per lane (loads 5.96 to 10.59), start-of-phase warm minima 27.39 s (normal) and 33.63 s (sanitizer) `timings.total_seconds`. Registered: `warm_bound_normal_seconds: 36.98`, `warm_bound_sanitizer_seconds: 45.41`, `cold_budget_normal_seconds: 82.17`, `cold_budget_sanitizer_seconds: 100.89`, `campaign_cold_target_seconds: 450`. A first round at the plan's own tree state ran cold (69.12 s and 70.25 s, native controls stage about 40 s longer, likely a mutant campaign cache miss, not isolated); it is labeled cold and excluded from the minima.

## Hand-offs the next plans must know

- Counter observation points differ on purpose: a consumer that reads the inspector at the guest's done label sees 18 external entries, not 19. Plans 21-03 to 21-05 take `vi_isr`, `si_isr`, `dec_isr`, `spurious` and `frame` from the mailbox and `ext_taken` from the inspector at the window end; a disagreement is a defect checkpoint, never an oracle edit.
- The oracle models the legacy-profile refusal as a scenario flag (refused at the form's own index, nothing changed). It cannot state the stop-reason value or the state hash; plan 21-02 must compare the hash before and after and take only the refused index and retired count from the oracle. That the four legacy profiles refuse `mtdec`, `mtsrr0` and `mtsrr1` as well as `mtmsr` and `rfi` is a modeled rule (label `legacy_profile_refuses_exception_forms`, hardware-unverified); the wrong-profile guest row uses only the mtmsr prologue, so the floor does not rely on it.
- Code observation: the draft guest header says both DI0 and DI1 fire once per field. By the oracle's closed forms (target half-line within an even field) each fires once per frame, so together they give one entry per field and the frame word reaches 9 at the start of field 18 (the 19th latch). The counters above follow the closed forms.
- The unit and guest tests tag a value only with ids listed in `21-ORACLE-MAP.md`; the `REQUIRED` lists make the `--check` command fail if a new id is missing.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Reworded two local docs commits so the amendment-history check holds**
- **Found during:** final verification of Task 2 and 3 acceptance commands.
- **Issue:** `git log --grep='^model amendment'` matches any line of a commit message, and the first message of the map commit had a body line starting with the words "model amendment". The acceptance command (every model amendment commit touches only the oracle) therefore listed the map file.
- **Fix:** soft-reset the two unpushed docs commits (no hard reset, working tree untouched), re-committed them with bodies that never start a line with those words. Hashes `c135f17` and `9b5c73b` became `e877a43` and `fd9b930`; the two oracle commits were not touched.
- **Files modified:** none beyond the commit messages.

Other than that the plan ran as written; no checkpoint, auth gate or package install occurred.

## Known Stubs

None.

## Threat Flags

None. The only new surface is a read-only oracle mode (`--tape-digest`, `--guest-counters`) that reads no file.

## Self-Check: PASSED
