---
phase: 21-isr-guest-controls-and-installed-evidence
verified: 2026-12-03T00:00:00Z
status: human_needed
score: 5/5 roadmap success criteria verified (SC4 with a registered cold-budget miss awaiting an owner decision)
covered_files:
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-00-PLAN.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-00-SUMMARY.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-01-PLAN.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-01-SUMMARY.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-02-PLAN.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-02-SUMMARY.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-03-PLAN.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-03-SUMMARY.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-03.1-PLAN.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-03.1-SUMMARY.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-04-PLAN.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-04-SUMMARY.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-05-PLAN.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-05-SUMMARY.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-06-PLAN.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-06-SUMMARY.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-07-PLAN.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-07-SUMMARY.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-08-PLAN.md"
  - ".planning/phases/21-isr-guest-controls-and-installed-evidence/21-08-SUMMARY.md"
  - "consumer/main.c"
  - "docs/homebrew-int-profile.md"
  - "fixtures/irq/fixture.elf"
  - "fixtures/irq/guest.c"
  - "include/gamecubicle/gamecubicle.h"
  - "tests/irq_guest_api.c"
  - "tests/irq_unit_api.c"
  - "tools/build_irq.py"
  - "tools/irq_mutants.py"
  - "tools/package_check.py"
covered_digest: "v4:sha256:f401d349f7dbb4fd7763883ef948613dc2c5fec15d96ae437a13bebf4ffbc638"
behavior_unverified: 0
overrides_applied: 0
human_verification:
  - test: "Owner decision on the registered normal-lane cold budget miss (99.99 s and 97.13 s against 82.17 s)"
    expected: "Owner accepts or waives the miss (or re-registers the budget by a dated amendment); PKG-02 and the Complete mark in REQUIREMENTS.md then stand on an explicit decision"
    why_human: "Only the owner can waive a registered cost budget; the verifier will not rewrite it"
  - test: "Owner confirmation of the A-02 reword of ROADMAP success criterion 1"
    expected: "Owner confirms (or reverses) that the guest clears the SI source bit by a PI-mask store, never writes SICOMCSR and never raises an SI interrupt, with SI delivery proven by hand controls and mutants only"
    why_human: "A scope-narrowing edit to the roadmap contract must be confirmed by the owner; it is recorded as owner-visible in 21-EVIDENCE.md"
---

# Phase 21: ISR guest, controls and installed evidence Verification Report

**Phase Goal:** A consumer holding only the installed header and archive can replay the v0.6 pad tape into an original compiled ISR guest that owns the XFB flip and acknowledges SI and VI by interrupt, and read back the same pixels and rumble, while hand-assembled controls and planted mutants, not the guest, carry the proof of delivery semantics and every project-defined interrupt item and limit is stated exactly.
**Verified:** 2026-12-03
**Status:** human_needed (no blocking gap; two owner decisions outstanding)
**Re-verification:** No, initial verification

All results below were produced by running commands in this verification, not read from SUMMARY files.

## Goal Achievement

### Observable Truths (ROADMAP success criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Original ISR guest admitted with source, recipe, producer, product and ancestry; matches every v0.6 pixel field and rumble; labeled smoke; guest never writes SICOMCSR so SI delivery rests on controls and mutants, and the guest record, profile doc and roadmap say so | VERIFIED | `fixtures/irq/{guest.c,link.ld,start.s,fixture.elf}` byte-equal to `fixtures/irq-probe` (cmp). Product sha256 `be23c324...c896`. `build_irq.py --self-test` PASS (60 cases); `build_irq.py --check` PASS (0 producer invocations). `probe_irq.py --check` PASS (within-cut, declared asm 3, emergent 0). Guest source holds exact DI constants (0x1001), a DEC timeout (`DEC_TIMEOUT`, 0x900 handler), no libogc/SDK text. `irq_reference.py --check-history` PASS (oracle 63233ecc precedes first impl 782f9ec). Installed run: fields=19, fnv1a64 015c5382976e4725, rumble 1c7eb80bd0d93265. SICOMCSR statement present in `docs/homebrew-int-profile.md` lines 28-35. |
| 2 | At least 15 hand-assembled unit controls and planted mutants each detected by a named primary case, with unmutated control, no timeout as detection, starved-ISR guard, wrong-profile refusal | VERIFIED | `irq_unit_api` passes in both lanes (37 case names, 17 floors); `irq_reference.py --check tests/irq_unit_api.c` PASS (25 vectors, 218 tags). Fresh cold campaign (GC_IRQ_MUTANTS_FRESH=1, 29.0 s): 14 mutants detected, each by its primary case (ack_not_cleared:level_ack_missing, dec_reload:dec_edge, delivery_late/entry_keeps_ee/srr0_off4/vector_offset:ee_set_with_pending, edge_vs_level_ext:level_ack_missing, ee_gate:ee0_no_delivery, level_vs_edge_dec:dec_edge, mask_polarity:mask_off, prio_swap:ext_over_dec, refused_state_leak:wrong_profile_refusal, rfi_no_msr/srr1_restore:srr1_msr_roundtrip), `unmutated_control` passed; 15 names total. `irq_mutants.py --self-check` PASS (12 cases). Starved and wrong-profile controls are in package evidence (`irq_starved_isr_guarded`, `irq_wrong_profile_refused`). |
| 3 | Same two installed/relocated consumer builds gain `--irq` with three partitions plus wrong-split control; `irq_output` equals v0.6; per-counter control per counter; legacy routes unchanged; no third build | VERIFIED | Normal lane exit 0; receipt `package.status: passed`, `consumer_builds: 2`, `producer_builds: 0`, evidence includes `initial_irq`, `relocated_irq`, `irq_partition_replay`, `irq_wrong_split_refused`, `irq_counter_control`, `irq_cross_guest_equal`, `irq_output_identity`; `irq_output` = `pad_output` = {19 fields, 5836800 bytes, 015c5382976e4725, rumble 1c7eb80bd0d93265}. I built `consumer/main.c` against `build/libgamecubicle.a` and ran `--irq` independently for nominal/fine/mixed: identical digests, ext_taken=19, dec_taken=0, vi_isr=18, si_isr=0, dec_isr=0, spurious=0, frame=9, pending=0, inspector read ok, size/null/wrong-profile refusals reported; `wrong` exits non-zero with `CONSUMER_IRQ_RESULT_FAIL reason=rumble`. Oracle `--guest-counters`: vi 18, si 0, dec 0, spurious 0, frame 9, ext 19. |
| 4 | Canonical offline normal and ASan/UBSan checks include interrupt inventories, five-profile alloc coverage, seeded fuzz with controls and split invariance, no guest rebuild; cost bound stated as warm minima plus gated cold budget; compile-only mutants; no new cache/dependency/cell | VERIFIED with a registered budget miss | Both lanes exit 0 (normal 34.8 s wall, sanitizer 31.6 s wall); sanitizer lane prints "actual ASan+UBSan compile/link and full native execution". `docs/qualification.md` maps inventory names; `int_life_alloc_failure_five_profiles` and `int_life_state_fuzz` (200 seeded episodes) named. `guest_producer_invocations` 0. Warm bounds hold (30.89 and 29.20 s vs 36.98 and 45.41 s) and my own warm runs (about 35 s and 32 s wall) agree. Cold normal budget MISSED (see Cost below); the bound is stated and the miss is recorded, not hidden. |
| 5 | Public docs: `docs/homebrew-int-profile.md`, scoped narrowing of "no interrupts", labels on single-source/conflicting items, corrected libogc first-contact list, refreshed LibFuturo gaps, v0.8 is AI audio | VERIFIED | Nine headings present; labeled project-defined table (`si_line_tcint_at_store` etc.); libogc list says "No PAD_Init claim and no SYS_Init claim", SPRG/BAT/MMU still missing; v0.8 AI audio without DSP execution at line 36; narrowed lines in README, qualification, VI/SI profile docs, si-deviations, libfuturo-fit and header comment now read "no interrupts on homebrew-vi-1 or earlier profiles". Stage 21d landed; both lanes green. Grep over the nine public files: zero planning-internal ids, plan numbers or absolute personal paths; only `/tmp/gamecubicle-example` install prefix in a README build example. No hardware-accuracy claim; the document says "the whole profile is hardware-unverified". |

**Score:** 5/5 truths verified; 0 behavior-unverified.

### Verification targets from the request

| Check | Result |
|-------|--------|
| (1) Both lanes | `python3 tools/check.py --build-dir build` exit 0; `--build-dir build-sanitizers --sanitizers` exit 0. Both receipts: `si_stages_landed` = 16a 16b 17 18 18g 18m 19p 19o 19i 19f 19d 19s 19l 19c 20l 20n 21u 21g 21m 21d. |
| (2) `--irq` installed route | See SC3. The sanitizer lane's package block is `not_applicable_development` by design; installed evidence lives in the normal lane. |
| (3) Guest admission | copies match; sha256 be23c324...c896; `build_irq --self-test`/`--check`, `probe_irq --check`, `irq_reference --self-test` (162 cases, 74 known answers), `--check-history`, and `--check` on both test files all pass. |
| (4) Mutants | 14 detected by primary case plus control; `--self-check` passes. |
| (5) Frozen discipline | `git diff 1524fa4 HEAD` on `tools/check.py` and `fixtures/original-sum.json`: empty. `git log 1524fa4^..HEAD` on those files: only 1524fa4 (the G-01 admission) in the phase. check.py sha256 983f2b85...0f equals `source_sha256` in original-sum.json. `src/` and `tools/bench_verdict.py`: no diff against 2e68a2d. `include/gamecubicle/gamecubicle.h`: diff is two comment edits; `cc -E -P` output is byte-identical to 2e68a2d. No protected content: added binaries are the original guest ELF only. |
| (6) Docs gate | See SC5. |
| (7) Bench | `int_guest` non-gating, ratio 1.336 vs bound 1.5, `int_guest_decision: within_bound`, A/A spread 0.076, frozen verdict unchanged (all five rules pass). Cold normal budget miss recorded verbatim in `21-BENCH.md` (99.99 s, repeat 97.13 s vs 82.17 s), literals unedited. |
| (8) A-02 | Surfaced as an owner-visible edit in `21-EVIDENCE.md` line 159 and the 21-08 summary, with planning commit a54dbf6. Still awaiting owner confirmation. |
| (9) Requirements | See below. |

### Requirements Coverage

| Requirement | Status | Evidence |
|-------------|--------|----------|
| API-01 | SATISFIED | Installed `--irq` reads the inspector in initial and relocated builds (pending, msr, srr0, srr1, dec_value, taken counters) with size/null/wrong-profile refusals; native tests from Phase 20 exist. |
| GUEST-01 | SATISFIED | See SC1. |
| GUEST-02 | SATISFIED | See SC2. |
| PKG-01 | SATISFIED | See SC3. |
| PKG-02 | SATISFIED on content, flagged on cost | Inventories, five-profile alloc coverage, fuzz, split invariance, compile-only mutants and warm minima are present and green. The explicit cold budget for the normal lane was missed; REQUIREMENTS.md marks Complete while saying the miss "awaits an owner decision". |
| PKG-03 | SATISFIED | See SC5. |

No orphaned requirements.

### Cost (PKG-02) assessment

The cold normal-lane run after a `CMakeLists.txt` edit read 99.99 s and 97.13 s against the registered 82.17 s (3 times a 27.39 s start-of-phase warm minimum that `21-BENCH.md` itself calls a low single round). It is reproduced and is not a load artifact; the sanitizer cold run passed (95.70 s vs 100.89 s) and both warm bounds hold. The cause is the mutant campaign cache rerunning (about 30 s fresh in my run, a pre-registered compile-only campaign well under its 450 s target). This is a documented miss of a registered cost budget. It does not materially affect the goal or the functional content of PKG-02 or the success criteria, because the requirement asks that the bound be stated and the budget registered, which it is. It is not a gate, so nothing blocks on it. The only defect is bookkeeping: PKG-02 is marked Complete with an undecided owner item.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Installed `--irq` nominal/fine/mixed | consumer built from `consumer/main.c` + `build/libgamecubicle.a` | digests and counters as required | PASS |
| Wrong split control | `--irq ... wrong` | non-zero, rumble field mismatch | PASS |
| Oracle counters | `irq_reference.py --guest-counters` | vi 18, si 0, dec 0, spurious 0, frame 9, ext 19 | PASS |
| Mutant campaign fresh | `GC_IRQ_MUTANTS_FRESH=1 irq_mutants.py --campaign` | 14 detected, control passed | PASS |

### Anti-Patterns Found

None blocking. A debt-marker scan was not required to flag anything; the lanes include their own phrase and inventory gates.

| Severity | Item |
|----------|------|
| Info | ROADMAP.md still shows Phase 21 unchecked and "In Progress" (10/10 plans) and the Goal sentence still says the guest "acknowledges SI and VI by interrupt", while SC1 (post-A-02) says SI is never raised by the guest. The SC1 wording and profile document are explicit, so the goal sentence is only loosely worded. Close-out bookkeeping for the orchestrator. |
| Info | README build example uses `/tmp/gamecubicle-example` as an install prefix (generic, not personal). |

### Human Verification Required

1. **Cold budget miss decision.** Owner accepts or waives the registered normal-lane cold budget miss (or amends the budget by a dated paragraph). Expected: PKG-02's Complete mark stands on an explicit decision.
2. **A-02 confirmation.** Owner confirms or reverses the narrowed SC1 wording (SI never raised by the guest; SI delivery proven by controls and mutants only).

### Gaps Summary

No blocking gaps. Every roadmap success criterion is evidenced by commands run in this verification. Two items need the owner, neither of which is a defect in the code: the recorded cold-budget miss and the A-02 roadmap rewording. Hardware accuracy is not claimed anywhere; all interrupt rules remain labeled project-defined or hardware-unverified.

---

_Verified: 2026-12-03_
_Verifier: Claude (gsd-verifier)_
