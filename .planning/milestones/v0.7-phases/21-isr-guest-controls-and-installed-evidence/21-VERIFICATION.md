---
phase: 21-isr-guest-controls-and-installed-evidence
verified: 2026-12-03T00:00:00Z
status: passed
score: 5/5 roadmap success criteria verified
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
  - "tools/bench.py"
  - "tools/build_irq.py"
  - "tools/irq_mutants.py"
  - "tools/irq_reference.py"
  - "tools/package_check.py"
covered_digest: "v4:sha256:c38bb0b735daf2657c01984679cadd2220f2be7aa0a23f6cdc9e3678db14beb4"
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: human_needed
  previous_score: 5/5 (two owner items open)
  gaps_closed:
    - "Cold normal-lane budget miss: waived by the owner, registered literal unedited (commit 4bf739b)"
    - "SC1 narrowing (guest never raises SI; SI delivery by controls and mutants): confirmed by the owner, Goal sentence aligned (commit 4bf739b)"
  gaps_remaining: []
  regressions: []
---

# Phase 21: ISR guest, controls and installed evidence Verification Report (post-review)

**Phase Goal:** A consumer holding only the installed header and archive can replay the v0.6 pad tape into an original compiled ISR guest that owns the XFB flip and acknowledges SI and VI by interrupt, and read back the same pixels and rumble, while hand-assembled controls and planted mutants, not the guest, carry the proof of delivery semantics and every project-defined interrupt item and limit is stated exactly. (Goal sentence as aligned with the confirmed SC1 narrowing in 4bf739b; see ROADMAP.md.)
**Verified:** 2026-12-03
**Status:** passed
**Re-verification:** Yes, after the code-review fixes (170e5b5, eab0331, b06af2a, ba30ecd, 612d0d2, 8fd48da, 802c9a0) and the owner dispositions (4bf739b)

All results below come from commands run in this verification, not from SUMMARY or REVIEW claims.

## Goal Achievement

| # | Truth (ROADMAP success criterion) | Status | Evidence |
|---|-----------------------------------|--------|----------|
| 1 | Original ISR guest admitted with source, recipe, producer, product and ancestry; matches every v0.6 pixel field and rumble; guest never writes SICOMCSR, so SI delivery rests on controls and mutants (stated in guest record, profile doc, roadmap) | VERIFIED | `fixtures/irq/fixture.elf` sha256 `be23c3246b958c0780c377083d34b5c838eb78bbf9cf022d400c5c31c66cc896` (unchanged); `guest.c` equals `fixtures/irq-probe/guest.c`; `build_irq.py --self-test` PASS (60 cases); `--check` PASS (0 producer invocations); `probe_irq.py --check` PASS (within-cut, declared asm 3, emergent 0). Installed run: 19 fields, fnv1a64 `015c5382976e4725`, rumble `1c7eb80bd0d93265`. Owner confirmed the SC1 narrowing. |
| 2 | At least 15 hand-assembled controls and planted mutants, each detected by a named primary case, with unmutated control, starved-ISR guard and wrong-profile refusal | VERIFIED | Cold campaign (`GC_IRQ_MUTANTS_FRESH=1 irq_mutants.py --build-dir build --campaign`, 29.0 s): 14 mutants detected by their primary cases plus the passing unmutated control; `--self-check` PASS (12 cases). `irq_reference.py --check tests/irq_unit_api.c` PASS (25 vectors, 218 tags, same counts as before the amendment); `--check tests/irq_guest_api.c` PASS (3 vectors, 16 tags). `irq_starved_isr_guarded` and `irq_wrong_profile_refused` present in package evidence. |
| 3 | Two existing installed/relocated consumer builds gain `--irq` (three partitions plus wrong-split control); `irq_output` equals v0.6; per-counter controls; legacy routes unchanged; no third build | VERIFIED | Normal lane receipt: `package.status passed`, `consumer_builds 2`, `producer_builds 0`, evidence `initial_irq`, `relocated_irq`, `irq_partition_replay`, `irq_wrong_split_refused`, `irq_counter_control`, `irq_cross_guest_equal`, `irq_output_identity`. `irq_output` = {fields 19, bytes 5836800, fnv1a64 015c5382976e4725, rumble 1c7eb80bd0d93265} equal to `pad_output`. My own build of `consumer/main.c` against `build/libgamecubicle.a`: nominal, fine and mixed all print identical digests with ext_taken 19, dec_taken 0, vi_isr 18, si_isr 0, dec_isr 0, spurious 0, frame 9, pending 0, msr 00008000, srr0 8000310c, srr1 00008000, dec_value 002c1c56, sets 28, guest_time_reads 28; `wrong` fails with `reason=rumble`. |
| 4 | Canonical offline normal and ASan/UBSan checks include inventories, five-profile alloc coverage, fuzz with controls, no guest rebuild; cost bound stated as warm minima plus gated cold budget; compile-only mutants | VERIFIED | `python3 tools/check.py --build-dir build` exit 0; `python3 tools/check.py --build-dir build-sanitizers --sanitizers` exit 0 (run sequentially). Both receipts: `si_stages_landed` = 16a 16b 17 18 18g 18m 19p 19o 19i 19f 19d 19s 19l 19c 20l 20n 21u 21g 21m 21d; sanitizer lane prints "actual ASan+UBSan compile/link and full native execution". The registered cold normal budget miss (99.99 s and 97.13 s against 82.17 s) is waived by the owner with the literal unedited; no gate depends on it. |
| 5 | Public docs: `docs/homebrew-int-profile.md`, scoped narrowing of "no interrupts", labels, corrected libogc list, refreshed LibFuturo gaps, v0.8 is AI audio | VERIFIED | Hygiene scan of lines added since 2e68a2d in `docs/*`, `README.md`, the header, `consumer/main.c`, `tests/irq_unit_api.c`, `tests/irq_guest_api.c`, plus whole-file scans of the three source files and the main docs: zero planning ids (WR/IN/A-02/G-01), plan numbers, requirement ids, absolute personal paths or hostnames. Older "Phase N" prose in `homebrew-si-profile.md` and `synthetic-profile.md` predates this phase (not in the Phase 21 diff). IN-01 comment-only removal confirmed. |

**Score:** 5/5 truths verified; 0 behavior-unverified.

## WR-03 scrutiny: oracle `--guest-end-state` and the consumer end-state checks

`python3 -I tools/irq_reference.py --guest-end-state` prints pending 0, msr 32768 (0x8000), srr0 2147496204 (0x8000310C), srr1 32768, dec_value_min 2890815 (0x002C1C3F), dec_value_max 2915815 (0x002C7DE7).

1. **Derivation is sound and independent of src/ and the compiled guest.** The function `guest_end_state` computes from the oracle's own DI raise schedule (`vi_di_raise_fetches` for DI0 (1,1) and DI1 (263,1)), the entry and rfi rules (`entry`, `rfi` with MSR 0x8000), and the decrementer closed form; it never reads src/ or runs the guest. Its guard `require` calls refuse the derivation if the last raise is too close to the window end for the 66-word handler to return, if the guest could not have reached its spin, or if the decrementer would fire inside the window. The hand known answer I read recomputes the numbers a second way: the last raise is DI1 at fetch 51346152, 5148 before the window end 51351300; window 154053900 ticks / 12 = time base 12837825 = 19 fields x 675675 (40.5 MHz / 59.94, my own arithmetic agrees); 0x00F00000 minus 12837825 = 2890815; plus 25000 (100000 retired setup bound) = 2915815. Spin address = `_start` word 4 (`idle: b idle` after `lis`, `ori`, `bl irq_main`), 0x80003100 + 12 = 0x8000310C; I confirmed `fixtures/irq/start.s` has exactly that layout, a 66-instruction `isr_ext`, and that `guest.c` arms with 0x00F00000. MSR and SRR1: entry masks MSR 0x8000 into SRR1 0x8000 and the rfi restores 0x8000, with nothing pending because the last raise is long returned. These are consistent with the compiled guest's observed end state, which is a cross-check and not the source of the numbers.
2. **Decrementer range is justified and not vacuous.** Lower bound assumes arming at retired index 0, upper bound at the registered 100000-instruction setup bound (already enforced by the model's setup guards). The width is 25000 ticks, 0.86 percent of the armed value, so it rejects an unarmed or never-advanced decrementer (0, 0xFFFFFFFF, 0x00F00000), a wrong time-base conversion and any value an order of magnitude off. Honest limit: the observed value is 0x002C1C56, 23 ticks above the minimum, so the real arming is about 92 retired instructions in and the upper 24977 ticks are slack that a very late arming would hide. That slack is one-sided and inherited from the registered setup bound; judged acceptable. Exact dec_value equality is additionally enforced between the two real runs (initial and relocated) by the package controls.
3. **Amendment scope and ordering.** `b06af2a` changed only `tools/irq_reference.py` (51 insertions, 0 deletions: the function, a line printer, the `--guest-end-state` flag and one hand known answer). It was committed 14:13:07, before its first user `ba30ecd` (consumer and package_check, 14:15:33). `--self-test` PASS (162 cases, 75 known answers, was 74), `--check-history` PASS (oracle 63233eccf617 precedes first implementation 782f9ec2af7e), and the unit and guest test tag counts are unchanged.
4. **Each check can fail.** I ran `irq_counter_controls` from `tools/package_check.py` on the real consumer line: 18 single-field controls rejected, and each of pending 1, msr 0, srr0 +1, srr1 0, sets 27 and guest_time_reads 27 is rejected by name against the oracle literal. dec_value 0x002C1C3E and 0x002C7DE8 are rejected as outside the bounds; 0x002C1C3F and 0x002C7DE7 are accepted (inclusive). I also compiled three mutated copies of `consumer/main.c` (DEC max lowered to 0x002C1C40, SRR0 literal 0x80003110, set count off by one): each exits with `CONSUMER_IRQ_RESULT_FAIL reason=state`.

## WR-02 baseline-side skip

`python3 tools/bench.py --self-test` PASS (13 cases) including "baseline-side int_guest skip (not_applicable, no drift)" and "verdict ignores extra row (identical report with and without int_guest, and with a not_applicable record)". The code gates the workload on the label `mem_phys_alias_data_words` in the tree's `src/machine.c`, builds the driver with `-DBENCH_NO_INT_GUEST` on trees without it, records an explicit `not_applicable` outcome and leaves the result row null. The current tree contains the label (workload runs). `tools/bench_verdict.py` has no diff against 2e68a2d.

## Frozen discipline

- `tools/check.py` and `fixtures/original-sum.json`: `git diff 1524fa4e5a773aa3448d5627d405872edbdb5f22 HEAD` empty.
- `tools/bench_verdict.py` and `src/`: no diff against 2e68a2d.
- `include/gamecubicle/gamecubicle.h`: comment-only; `cc -E -P` output sha256 `da419a79...d462` identical at 2e68a2d and HEAD.
- Fixture admission unchanged (product sha256 above); no protected content added.

## Requirements Coverage

| Requirement | Status | Evidence |
|-------------|--------|----------|
| API-01 | SATISFIED | Installed `--irq` reads the inspector (pending, msr, srr0, srr1, dec_value, counters) and now asserts them against oracle literals; size, null and wrong-profile refusals reported. |
| GUEST-01 | SATISFIED | SC1. |
| GUEST-02 | SATISFIED | SC2. |
| PKG-01 | SATISFIED | SC3. |
| PKG-02 | SATISFIED | SC4; the cold budget miss is waived by the owner with the literal unedited. |
| PKG-03 | SATISFIED | SC5. |

No orphaned requirements.

## Anti-Patterns Found

None blocking. Observation only: `irq_counter_controls` flips dec_value by +1 and expects equality with the reference run, so the range check itself is covered by the consumer's own literal check and by my out-of-range probes above, not by a built-in package control. This is not a gap.

## Human Verification Required

None. Both previous owner items are decided (cold budget waived, SC1 narrowing confirmed).

## Gaps Summary

No gaps. The WR-03 end-state checks are derived from the oracle's model, bounded tightly enough to be meaningful, and demonstrably able to fail.

---

_Verified: 2026-12-03_
_Verifier: Claude (gsd-verifier)_
