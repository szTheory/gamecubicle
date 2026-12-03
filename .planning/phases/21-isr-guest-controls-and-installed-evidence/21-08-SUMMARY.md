---
phase: 21-isr-guest-controls-and-installed-evidence
plan: "08"
subsystem: public-documentation-and-close
tags: [docs, interrupt-profile, stage-21d, pkg-03, close-record]
requires:
  - phase: 21-isr-guest-controls-and-installed-evidence
    provides: plans 21-00 to 21-07 (admitted gate, guest, controls, campaign, bench, cost record)
provides:
  - "docs/homebrew-int-profile.md: nine contract headings, six contract phrases, one row per oracle label (57), corrected libogc first-contact list, public sources"
  - "scoped no-interrupts statements in the VI, SI, flat-profile, deviation, qualification and LibFuturo documents and the README, with the README interrupt section"
  - "comment-only header edit (physical RAM alias rule, label mem_phys_alias_data_words)"
  - "stage 21d landed with its pin in one commit; close record in 21-EVIDENCE.md; Phase 21 lessons"
affects: []
status: complete
commits: 4
plan_head_before: a63b122fc7063a709082c2f78298785344fc1f20
plan_head_after: b9de54bf133a8ae81330d2144f5d20b6930116dd
actuals:
  tokens: 45000
  tasks: 3
  commits: 4
tech-stack:
  added: []
  patterns: ["label table generated from the oracle's --labels output so ids, kinds and source counts cannot drift from the registry"]
key-files:
  created:
    - docs/homebrew-int-profile.md
  modified:
    - README.md
    - docs/homebrew-profile.md
    - docs/homebrew-si-profile.md
    - docs/homebrew-vi-profile.md
    - docs/libfuturo-fit.md
    - docs/qualification.md
    - docs/si-deviations.md
    - include/gamecubicle/gamecubicle.h
    - fixtures/si-stages.txt
    - .planning/REQUIREMENTS.md
    - .planning/LESSONS.md
    - .planning/phases/21-isr-guest-controls-and-installed-evidence/21-EVIDENCE.md
    - .planning/phases/21-isr-guest-controls-and-installed-evidence/21-BENCH.md
key-decisions:
  - "The header edit was made (not deferred): comment-only, preprocessed token stream equal to the 2e68a2d header."
  - "The close-record decision line is computed by the stricter predicate the plan text states, not the literal acceptance command, which reads any include/ diff as hold."
requirements-completed: [PKG-03]
---

# Phase 21 Plan 08: the interrupt profile document, scoped narrowing and the phase close

The interrupt profile is published with every project-defined or conflicting item labeled, every "no interrupts" line now names the profile it describes, stage 21d landed in one commit with its pin and both canonical lanes green, and PKG-03 (and with it all six Phase 20 and 21 interrupt requirements) is Complete.

## What was built

**Task 1 (14aaeca): scoped narrowing, README section, header.** The VI, SI, flat-profile, deviations, qualification and LibFuturo documents and the README now say interrupts exist only on `homebrew-int-1` and that earlier profiles stay interrupt-free, using the alternatives the frozen gate already accepts (`no interrupts on homebrew-vi-1 or earlier profiles, no audio or PAL`, `no SI interrupt delivery on homebrew-si-1 or earlier profiles`). The gated heading `Interrupt re-run in v0.7` stays; its body now states what ran and what did not: the same tape, pixels and rumble are reproduced under interrupt delivery, the guest never writes SICOMCSR, SI delivery is proven by hand-assembled controls and planted mutants only. The README gained an interrupt-profile section (capability 15927, read-only 56-byte `gc_read_interrupt_state`, no host injection, the `--irq` route, counters are the consumer's own report). The LibFuturo document gained an Interrupts gap row and states v0.8 as AI audio without DSP execution. The header comment block gained the physical RAM alias rule with the label `mem_phys_alias_data_words` and the scoped video non-claim line; `cc -E -P` output equals the 2e68a2d header (diff: 6 comment lines added, 2 changed).

**Task 2 (af31349): the marker.** `docs/homebrew-int-profile.md` (nine headings in order, six phrases, 57 label rows with kinds checked against `--labels`, the named items: sign-bit write refusal, latched request, bit 16, 0x6C conflict, DI reset enabled and its guest corollary, DI target width, zero-latency delivery, SPRG and BAT absent, the alias rule, the guest's frame-word-indexed flip table as a plain design fact), `fixtures/si-stages.txt` line `21d`, and a README wording fix, in one commit. Both lanes green with all four Phase 21 stages landed.

**Task 3 (8a80159, b9de54b): close.** 21-EVIDENCE.md close record (lanes, frozen diffs, header decision, admission lines, ancestry, receipts, deferred items, unknowns, computed `phase_close_decision: proceed`, Owner-visible ROADMAP edit), REQUIREMENTS.md (PKG-03 Complete, checkbox and traceability row), LESSONS.md Phase 21 section, final warm minima appended to 21-BENCH.md.

## Results

- Document checks: nine headings equal `IRQ_PROFILE_HEADINGS`; 6 of 6 phrases; label coverage 0 missing; 10 of 10 named items; no planning id, no owner-decision wording, no absolute path, no host-name stem.
- Lanes after 21d (`uname -sm`: Darwin arm64): normal `exit=0 wall=33.6s load=11.90 warm` (landing run about 32 s at load 4.7), sanitizer `exit=0 wall=31.7s load=8.70 warm`. Warm bounds 36.98 s and 45.41 s hold. The first sanitizer run after the header edit was 126 s (cold, not a warm figure). The registered cold normal-lane budget miss of plan 21-07 (99.99 s and 97.13 s against 82.17 s) is unchanged and unedited.
- Frozen: `src/` and `tools/bench_verdict.py` equal 2e68a2d; `tools/check.py` and `fixtures/original-sum.json` equal admission commit 1524fa4e5a773aa3448d5627d405872edbdb5f22; `include/` differs by comments only.
- Requirements: API-01, GUEST-01, GUEST-02, PKG-01, PKG-02, PKG-03 all read Complete (grep count 6).

## Owner-visible ROADMAP edit

Phase 21 success criterion 1 was reworded at planning time (amendment A-02, planning commit a54dbf6): the baseline said the guest "acknowledges SI with a PI-mask store"; it now says the guest clears the SI source bit by a PI-mask store, never writes SICOMCSR and so never raises an SI interrupt, so SI delivery is proven by the hand-assembled controls and planted mutants only. The change narrows what the guest itself demonstrates and is for the owner to confirm or reverse. The statement is carried in docs/homebrew-int-profile.md, docs/si-deviations.md, docs/qualification.md, the README and 21-EVIDENCE.md.

## Deviations from Plan

**1. [Rule 3 - Check defect] Close-record decision command vs. the header branch.** The plan's literal acceptance command computes `hold` whenever `include/` differs from 2e68a2d, which contradicts its own comment-only header branch. The recorded line is computed by the stricter predicate the plan text states (src and bench_verdict equal, header token stream equal, frozen gate files equal to the admission commit, both lane lines exit 0) and reads `proceed`; the literal command would print 0. Recorded in 21-EVIDENCE.md.

**2. [Rule 3 - Check defect] Host-name substring checks.** The host name is `Mac`; the plan's case-insensitive substring checks match it inside ordinary words (machine, macOS). The new document, the README addition and the lessons avoid the stem; the older committed lines of 21-EVIDENCE.md (for example the lane descriptions) cannot pass that check and are not rewritten.

**3. [Rule 2 - Missing record] 21-BENCH.md append.** The bench record states that this plan appends the final lane minima, but 21-BENCH.md is not in the plan's file list; a short dated section was appended without editing anything above it.

**4. Plan size.** The plan modified 14 files (13 planned plus 21-BENCH.md); split points were green commits.

## Known Stubs

None.

## Threat Flags

None. No network endpoint, auth path or file-access surface was added.

## Self-Check: PASSED

- docs/homebrew-int-profile.md, fixtures/si-stages.txt line 21d, 21-EVIDENCE.md close record: present.
- Commits 14aaeca, af31349, 8a80159, b9de54b: ancestors of HEAD.
