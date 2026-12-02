---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "11"
subsystem: phase-close
tags: [si, stage-18, landing, cost-series, close, validation, lessons]
status: complete
requires: ["18-08", "18-09", "18-10"]
provides:
  - "Stage 18 enforced by both canonical lanes: docs/si-deviations.md marker and pin 16a 16b 17 18 18g 18m"
  - "Cold mutant-campaign cost stated as a known limitation in docs/qualification.md ## SI limits"
  - "PKG-02 cost bound met on warm-cache minima: 18.05 s normal (bound 26.48 s), 17.50 s sanitizer (bound 29.70 s)"
  - "18-VALIDATION.md signed off with ## Phase close; LESSONS Phase 18 section"
affects: []
key-files:
  modified:
    - docs/qualification.md
    - docs/si-deviations.md
    - fixtures/si-stages.txt
    - .planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-VALIDATION.md
    - .planning/LESSONS.md
actuals:
  tokens: 9000
  tasks: 3
  commits: 3
plan_head_before: 921e16df8512e0b2f64480d52e329eb0901f1998
plan_head_after: e97ec7adef67b16880042f7042bb6af933e4a9b3
requirements-completed: [ORACLE-02, PKG-02, PKG-03, DEBT-01]
completed: 2026-12-02
---

# Phase 18 Plan 11: Stage 18 landing, cost series and phase close Summary

The deviations page landed as the stage 18 marker in one commit with the pin entry, both canonical lanes pass with all six stages, the gated warm minima are 18.05 s (normal) and 17.50 s (sanitizer) against 26.48 s and 29.70 s, and every phase-wide invariant check passed on the final tree.

## Commits

| Task | Commit | Subject |
|------|--------|---------|
| 1 (claim review) | 5eca521 | docs(18-11): claim review, state the cold mutant-campaign cost as a known limitation |
| 1 (landing) | 9da230a | feat(18-11): land stage 18: public SI limits and deviations page marker and pin (rename plus `18` in the pin) |
| 3 (records) | e97ec7a | docs(18-11): validation sign-off with cost series and close record, Phase 18 lessons |

Task 2 is evidence only (no commit; no cost lever was needed).

## Claim review

Every public statement added in phase 18 was read against the 18-08 and 18-09 receipts and summaries (case counts 6/6/13/10, four exit-42 controls, 792 tags, eight mutants, two installed builds, 2,556-byte guest, six refused words). No over-claim was found. Corrections in 5eca521: the `## SI limits` cold-cost paragraph now names the +8 s bound as measured with the mutant cache warm, cites the 18-09 cold round (57.37 s normal and 55.87 s sanitizer at load 13.35 to 9.50 and 9.50 to 7.26, against warm minima 17.23 s and 16.25 s) as not covered by the bound and the serial lane as a measured, not gated fallback; the campaign bullet now says all eight mutants were detected at the landing. No document cites the close series.

## Landing

A non-git scratch copy with the rename and pin applied passed the normal lane (receipt build-phase18/18-11-rehearsal-normal.json; package gains consumer_guest_time, 65 names, campaign via fallback enumeration). The landing commit 9da230a holds the rename and the pin entry only. Landing lanes (18-11-land-normal.json 18.25 s, 18-11-land-sanitizers.json 19.92 s) list all six stages.

## Cost series (final tree, -j4, headless; uptime before and after each run in build-phase18/close-load.txt, 32 lines)

| Run | Total (s) | Load before to after |
|-----|-----------|----------------------|
| cold normal (not gated) | 61.74 | 8.00 to 6.53 |
| cold sanitizer (not gated) | 54.96 | 6.53 to 5.97 |
| warm 1 normal / sanitizer | 18.38 / 17.50 | 5.97 to 6.38 / 6.38 to 8.76 |
| warm 2 | 18.05 / 17.90 | 8.76 to 7.92 / 7.92 to 7.40 |
| warm 3 | 19.03 / 17.63 | 7.40 to 6.91 / 6.91 to 8.20 |
| warm 4 | 21.86 / 19.38 | 7.94 to 8.46 / 8.46 to 8.37 |
| warm 5 | 24.19 / 19.94 | 8.37 to 7.89 / 7.89 to 9.50 |
| serial normal (not gated) | 30.83 | 9.50 to 7.33 |
| serial sanitizer (not gated) | 49.08 | 7.33 to 15.87 |

Gated warm minima (truncated): normal 18.05 s at most 26.48 s, sanitizer 17.50 s at most 29.70 s. The cold and serial-sanitizer totals are above those bounds, are reported as measured and are not gated; the cold cost is the documented limitation. Full table with native-control and package seconds is in 18-VALIDATION.md `## Phase close`. Hosted CI unavailable; -j bound measured locally only.

## Phase-wide checks (all exit 0 under bash)

- Declared edits since e0de117: 30 non-planning paths, all in the declared list; built-in control (src/machine.c removed from the allowed set) fails as required.
- Frozen files: src/si.h, src/vi.h, probe_si.py, si-probe start.s and link.ld, VI tools and fixtures, Phase 16-17 SI tests byte-equal to base (control with src/machine.c added differs); fixtures/si-probe changed only in the single 18-00 commit 50bb407; exactly two commits touch tools/check.py and fixtures/original-sum.json (db4efcb, 9a6879f) and HEAD equals the 18-04 admission 9a6879f for both.
- Symbols: exported symbols of the normal archive equal the pre-phase list.
- Order: oracle commits (0151685, c2dc790, c7c564d) are model amendments and precede the fixture.elf, admission.json and draft-test add commits and the consumer route commit.
- Oracle amendments after the first guest-test commit (863ef08): one, `oracle_amendment: c7c564d5749c59627beaaf3ce3a7ea5a8bca9117 rule: ...` (wrong-landing tick on the cut-restart call grid), recorded in 18-VALIDATION.md.
- Validation sign-off: status validated, nyquist_compliant true, wave_0_complete true.

## Requirements

Verified and marked complete: ORACLE-02 (labeling, source-reading log, oracle check), PKG-02 (campaign, inventories, cost bound on warm minima), PKG-03 (deviations page, qualification, LibFuturo headings and phrases enforced by stage 18), DEBT-01 (consumer_guest_time, LibFuturo phrase gate, probe self-test count positive in every receipt). GUEST-01, GUEST-02 and PKG-01 were already complete.

## Deviations from Plan

None. Plan verify commands passed as written under bash (Task 3's porcelain-clean clause only after the records commit, as intended). Note: the Task 2 first verify reads the recorded minima, so the VALIDATION record was written before that verify ran.

## Known Stubs

None.

## Threat Flags

None.

## Outcome

Phase 18 and the v0.6 phase set are complete. No blocker. Next actor: orchestrator (phase verification, milestone close); no user action needed. Uncommitted evidence stays in gitignored build-phase18/.

## Self-Check: PASSED

Commits 5eca521, 9da230a, e97ec7a are ancestors of HEAD; docs/si-deviations.md present, draft absent; all four plan verify commands exit 0.
