---
phase: 21-isr-guest-controls-and-installed-evidence
plan: "06"
subsystem: mutation-evidence
tags: [irq-mutants, stage-marker, 21m, primary-case, campaign, guest-02]
requires:
  - phase: 21-isr-guest-controls-and-installed-evidence
    provides: plan 21-02 irq_unit_api floors (stage 21u); plan 21-05 stage 21g; frozen gate row 21m and IRQ_MUTANT_REQUIRED
provides:
  - "tools/irq_mutants.py (stage 21m marker): unmutated control plus 14 planted mutants on a scratch copy, first failing case must equal the primary, self-check refusing 12 bad shapes, cache only for a fully detected campaign"
  - "fixtures/si-stages.txt pin line 21m after 21g"
  - "21-MUTANTS.md: mutant to primary table with observed first failing cases and the cost record"
affects: [21-07, 21-08]
status: complete
commits: 2
plan_head_before: f85f469788d7b0017b30f23cee740edb89ca9bd7
plan_head_after: 51ee793b59ac7ec25349f5fa363a068463790e3a
actuals:
  tokens: 45000
  tasks: 2
  commits: 2
tech-stack:
  added: []
  patterns: ["mutant rows are (name, file, search, replace, primary, binaries) with the primary at index 4 and checked at run time against check.si_case_names", "a campaign that is not fully detected exits non-zero instead of printing a failing line"]
key-files:
  created:
    - tools/irq_mutants.py
    - .planning/phases/21-isr-guest-controls-and-installed-evidence/21-MUTANTS.md
  modified:
    - fixtures/si-stages.txt
    - .planning/REQUIREMENTS.md
key-decisions:
  - "Detection is the first failing case of the ordered run (unit executable first) equal to the primary; four mutants whose entry facts are asserted by irq_unit_ee_set_with_pending (second case in the frozen order) take that case as primary, with the sharper cases checked to also fail."
  - "Mutants were sharpened by evidence, never weakened: srr1_restore drops an inert bit, mask_polarity changes only the zero-mask rule, dec_reload reloads after delivery, refused_state_leak changes a register (the interrupt-state hash is 0 on a legacy profile)."
requirements-completed: [GUEST-02]
---

# Phase 21 Plan 06: the planted-mutant campaign and the 21m marker

The campaign tool detects all 14 planted delivery mutants, each by its named primary case, with the unmutated control passing; stage 21m landed in one commit with its pin and both canonical lanes green, and GUEST-02 is Complete.

## What was built

**Task 1 and Task 2 (48afd45): tools/irq_mutants.py, pin 21m, 21-MUTANTS.md.** The tool is a copy of the 18m design (no import): scratch copy of the tree, control first (five executables: irq_unit_api, int_delivery_api, int_lines_api, int_dec_api, int_lifecycle_api), exact-once replacement per mutant (zero or several matches abort), build of only the executables that mutant needs, run with a 60 s timeout, verdict by `classify` (only a first failing case equal to the primary is a detection; wrong case, timeout, build error, crash and survivor are not), digest check that tracked src, include, tests, tools and CMakeLists.txt are unchanged after the run, cache only for a fully detected campaign. The primaries are checked at run time against the frozen validator's case set. Self-check: 12 refusals (survivor, timeout, crash, wrong primary, build error, failing control, extra and missing name, cache record disagreement, missing and duplicate replacement, real killed timeout). No CMake change was needed; the stage is the marker file plus the pin.

**Requirements (docs commit).** GUEST-02 ticked in the list and the traceability row set to Complete by hand, verified by grep; PKG-02 and PKG-03 stay Pending; GUEST-01, PKG-01 and API-01 stay Complete.

## Results

Per-mutant primary cases (observed first failing case equal in all 14):

| mutant | primary case |
|---|---|
| ee_gate | irq_unit_ee0_no_delivery |
| vector_offset | irq_unit_ee_set_with_pending |
| srr0_off4 | irq_unit_ee_set_with_pending |
| srr1_restore | irq_unit_srr1_msr_roundtrip |
| rfi_no_msr | irq_unit_srr1_msr_roundtrip |
| mask_polarity | irq_unit_mask_off |
| edge_vs_level_ext | irq_unit_level_ack_missing |
| level_vs_edge_dec | irq_unit_dec_edge |
| dec_reload | irq_unit_dec_edge |
| prio_swap | irq_unit_ext_over_dec |
| entry_keeps_ee | irq_unit_ee_set_with_pending |
| ack_not_cleared | irq_unit_level_ack_missing |
| delivery_late | irq_unit_ee_set_with_pending |
| refused_state_leak | irq_unit_wrong_profile_refusal |

- Cost (macOS arm64, `Darwin arm64`): cold campaign 31.45 s at load 13.3 (second forced cold 29.06 s; inside the sanitizer lane's own build directory 29.88 s), warm 0.0002 s; registered target 450 s, hook cap 900 s. Each mutant 1.8 to 2.1 s.
- Lanes: normal first run with 21m enrolled 69.71 s exit 0, sanitizer first run 106.11 s exit 0 (5.2 s over the 100.89 s cold budget (b) of 21-BENCH.md; reported, not a verdict, load 6 to 13, it is a first run with a cold campaign in its own build directory, not a build-file edit); warm reruns 31.25 s (normal) and 28.80 s (sanitizer), inside the warm bounds 36.98 s and 45.41 s from one round each. Plan 21-08 owns the final minima.
- Receipt: `irq_mutants` follows `si_mutants` in table order, 15 names, control passed, 14 `detected:`; stage list ends 21u, 21g, 21m.
- src and include unchanged since 2e68a2d; tools/check.py and fixtures/original-sum.json unchanged since the admission commit 1524fa4e5a773aa3448d5627d405872edbdb5f22; working tree unchanged after a campaign run (checked by the tool's digest and by git diff).

## Deviations from Plan

**1. [Plan text, not code] Receipt shape in an acceptance command.** The plan's acceptance command reads `r['irq_mutants']['outcomes']`, but the frozen gate stores the validated outcomes dict directly under `irq_mutants` (`run_si_campaigns` returns `validate_si_mutants` output, as for `si_mutants`). The equivalent check on `r['irq_mutants']` passes (15 names equal to IRQ_MUTANT_REQUIRED, control passed, 14 detected). The frozen files were not touched.

**2. [Rule 1 - sharper mutants] First plants adjusted by evidence.** srr1_restore, mask_polarity, dec_reload, edge_vs_level_ext and refused_state_leak were re-planted after a first run showed a different first failing case or, for refused_state_leak and the dec_reload settle variant, no unit-floor detection; the reasons are in 21-MUTANTS.md. No mutant was weakened and no test, oracle or src file was edited.

**3. Primary-case choices differ from the oracle map's provisional table** for vector_offset, srr0_off4, entry_keeps_ee, delivery_late (all `irq_unit_ee_set_with_pending`) and ack_not_cleared (`irq_unit_level_ack_missing`); the sharper cases were checked to also fail.

## Known Stubs

None.

## Threat Flags

None (no new endpoint, auth path or trust boundary; the tool writes only its scratch copy and the two files in the given build directory).

## Self-Check: PASSED

tools/irq_mutants.py, 21-MUTANTS.md and the pin line exist; commit 48afd45 holds the tool, the pin and 21-MUTANTS.md together; both lanes exit 0 with 21m landed.
