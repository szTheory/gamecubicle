---
phase: 21-isr-guest-controls-and-installed-evidence
reviewed: 2026-12-03T00:00:00Z
depth: standard
files_reviewed: 28
files_reviewed_list:
  - consumer/main.c
  - tests/irq_unit_api.c
  - tests/irq_guest_api.c
  - tests/surface_controls.py
  - tools/build_irq.py
  - tools/irq_mutants.py
  - tools/package_check.py
  - tools/bench.py
  - tools/bench_advance.c
  - tools/irq_reference.py
  - tools/probe_irq.py
  - tools/check.py
  - fixtures/original-sum.json
  - fixtures/irq/guest.c
  - fixtures/irq/start.s
  - fixtures/irq/link.ld
  - fixtures/irq/recipe.json
  - fixtures/irq/oracle.json
  - fixtures/irq/admission.json
  - fixtures/irq-probe/guest.c
  - fixtures/irq-probe/start.s
  - fixtures/irq-probe/link.ld
  - fixtures/si-stages.txt
  - CMakeLists.txt
  - include/gamecubicle/gamecubicle.h
  - docs/homebrew-int-profile.md
  - README.md
  - docs/si-deviations.md
findings:
  critical: 0
  warning: 3
  info: 6
  total: 9
  necessity: 0
status: issues_found
---

# Phase 21: Code Review Report

**Reviewed:** 2026-12-03
**Depth:** standard
**Files Reviewed:** 28
**Status:** issues_found

## Summary

Reviewed the --irq consumer route, the admit and build tool, the planted-mutant campaign, the package proof additions, the
bench int_guest workload, the oracle amendments, the two new native tests, the CMake guards and the public docs. I also ran
the offline self-tests (irq_reference --self-test: 162 cases and 74 known answers; irq_mutants --self-check: 12 cases;
build_irq --self-test: 60 cases; build_irq --check passes). All of these match the numbers the docs state.

No correctness bug or security hole was found in the consumer reader (cap plus one read, exact size check, static buffer
sized cap plus one), the ELF parsing and patched-copy offsets (all bounds-checked, struct errors are caught by the entry
point, patch targets are located by parsing and asserted unique), the tar extraction (members vetted, then filter='data'),
or the mutant tool (first failing case must equal the named primary; the cache is written only for a fully detected
campaign; restore is digest-confirmed and objects are purged between mutants). The oracle evaluate cache key includes every
Params field the delivery model reads (alias is used only by the separate alias_evaluate). The one authorized gate edit
matches its pin (fixtures/original-sum.json equals the SHA-256 of tools/check.py). The fixtures/irq sources and product are
byte-equal to fixtures/irq-probe. No planning ids, absolute paths or hostnames appear in the public docs.

The findings below are one doc inaccuracy, one bench scoping gap, one independence gap in the installed-route evidence, and
smaller items.

## Warnings

### WR-01: docs/si-deviations.md says the decrementer drives the ISR guest, which contradicts the oracle and the profile doc

**File:** `docs/si-deviations.md:118`
**Issue:** The text says the guest reproduces the tape "under interrupt delivery, driven by the decrementer and the
video-interface display interrupts". The decrementer is armed at 0x00F00000, its first deadline (retired 62,914,564) is past
the window end (51,351,300), and every checked counter is `dec_entries 0` / `taken_decrementer 0`
(tools/irq_reference.py guest_counters, tests/irq_guest_api.c, consumer/main.c). docs/homebrew-int-profile.md states
correctly that "the decrementer is armed far beyond the run and never fires in it". This is a public claim about what ran
that the evidence refutes.
**Fix:** Replace "driven by the decrementer and the video-interface display interrupts" with "driven by the video-interface
display interrupts (the decrementer is armed beyond the window and never fires)".

### WR-02: int_guest is documented as candidate-side only but runs on every tree that defines the int macro, including a baseline rev

**File:** `tools/bench.py:35-36,176-178`, `tools/bench_advance.c:482`
**Issue:** The comment says int_guest is "candidate-side only and non-gating", but `tree_workloads()` adds `INT_WORKLOADS`
for any tree whose header defines `GC_HOMEBREW_INT_PROFILE`, and `bench_advance.c` runs `int_guest` unconditionally under
that macro with the working-tree `fixtures/irq/fixture.elf`. A baseline tree built from an older rev that has the int
macro but not the physical RAM alias rule (the guest depends on it) will make `int_guest_sample` hit the exact-entry check
and call `drift("int_guest")`, which exits 3 and fails the whole A/B comparison, including the gating rows. Today the
baseline presumably predates the macro, so this is latent.
**Fix:** Make the scoping real: run int_guest only for the candidate tree (for example pass a candidate flag or key it on the
tree index in `benchmark()`), or treat a drift on a non-candidate tree as n/a. Add a self-test with a header-only int tree
that lacks the alias rule.

### WR-03: The installed route never pins the final inspector state (msr, srr0, srr1, dec_value, pending) or the set and read counts to any independent value

**File:** `consumer/main.c:1219-1240`, `tools/package_check.py:87-130`
**Issue:** The consumer checks mailbox words 0, 1, 20-23, 25, the two external/decrementer counters and the two digests, but
prints `pending`, `msr`, `srr0`, `srr1`, `dec_value`, `sets` and `guest_time_reads` without asserting any of them.
`irq_counter_controls` then compares those fields only with the first real run (`reference`), and bounds `sets` and
`guest_time_reads` with `1 <= sets <= reads`. A consumer or core that is consistently wrong about the end state (for example
a wrong SRR1 or a leftover pending bit) passes, because the first run is the reference. The oracle already supplies the tape
size (28 sets, so 28 reads), and the final MSR, SRR and pending values are derivable (EE set, pending 0 or the deliverable
state, `dec` between 0 and the arm value). The docs honestly call the counters "the consumer's own report", but the
per-field "rejected by name" controls give an impression of independence for fields that have none.
**Fix:** Assert `sets == 28` and `reads == sets` in the consumer (the tape count is a literal there), and add oracle or
literal expectations for `pending`, `msr` and a range for `dec_value`. Otherwise list these fields in the docs as
cross-run-consistency only.

## Info

### IN-01: Planning identifiers in public source comments

**File:** `consumer/main.c:928,932,1122`, `tests/irq_unit_api.c:1-2`, `tests/irq_guest_api.c:1,5,21,28,99`
**Issue:** Comments cite private workspace labels ("D-09, D-10, Phase 21", "plan 21-05", "requirement GUEST-02", "D-06 of the
Phase 21 context", "L-08", "A-02", "R-01"). AGENTS.md asks for self-contained public artifacts without private workspace
history. Earlier phases left similar tags (for example "review finding IN-02" in bench_advance.c), so this is consistent
but still not self-contained.
**Fix:** Replace each tag with the rule it names (for example "the pad tape replay", "the flip table is indexed by the frame
word") or drop it.

### IN-02: Consumer diagnostic reports the wrong expected value for a bad mailbox word 1

**File:** `consumer/main.c:1219-1220`
**Issue:** When `mailbox[0] == PAD_FRAMES` but `mailbox[1] != 0`, the failure line reports `observed=<mailbox[1]>
expected=PAD_FRAMES (8)`; the expected value of word 1 is 0. The exit status and the reason are right, only the printed
expectation is wrong.
**Fix:** Pass `run.mailbox[0] != PAD_FRAMES ? PAD_FRAMES : 0` as the expected argument.

### IN-03: Starved-guard failure line also fires on any early excess entry and is named only for starvation

**File:** `consumer/main.c:1034-1038`
**Issue:** The check `taken_external > serial + IRQ_EXT_MARGIN` is an upper bound that detects an unacknowledged-source
storm (the failure token is `reason=starved`). It is evaluated only at field latches, so it works for the patched copy,
but a core that took too few entries is caught only at the final `taken_external == 19` check with reason `counters`. The
naming is slightly misleading and there is no lower bound at the latch. Not a correctness bug.
**Fix:** Rename the reason to `entry_excess` or document the one-sided intent in the comment.

### IN-04: Weak either-or assertion on the PI mask at the window end

**File:** `tests/irq_guest_api.c:500-502`
**Issue:** `pi_intmr == PI_MASK_ON || pi_intmr == PI_ACK_SI_MASK` accepts both values although the comment states that the
window ends in the second. The oracle can state which one; the either-or lets a handler that stopped acknowledging SI pass.
The two consecutive comment lines at 500-501 are also duplicates.
**Fix:** Assert `== PI_ACK_SI_MASK` (the oracle's `pi_ack_si_mask`) and delete one of the duplicate comments.

### IN-05: Native test helpers leak the machine on a failed CHECK

**File:** `tests/irq_guest_api.c:361-395` (run_guest, observe), `tests/irq_unit_api.c` (wrong_profile and several floors)
**Issue:** `CHECK` returns without `gc_destroy`, so a failing case leaks the machine under the sanitizer lanes. Failures
already fail the gate, so this only adds LeakSanitizer noise on top of the real failure.
**Fix:** Route failures through a cleanup label, or accept and note it.

### IN-06: Generated-output rule does not depend on every file the generator reads

**File:** `CMakeLists.txt:318-322`
**Issue:** The `irq.elf` / `irq_fixture.h` custom command lists `build_irq.py` and the `fixtures/irq` files, but
`build_irq.py` also reads `tools/probe_irq.py`, `tools/build_surface.py`, `tools/irq_reference.py` (live counters) and
`fixtures/irq-probe/*`. Changing one of them will not regenerate or re-validate the header on an incremental build, so a
stale validation is possible until a clean configure. The canonical gate re-checks offline, so this affects local builds
only. `tools/irq_mutants.py` has the same shape for its cache key (CACHE_ROOTS omits `tools/irq_reference.py`), which is
harmless because the mutant binaries consume only the generated test blocks under `tests/`.
**Fix:** Add the extra files to DEPENDS.

---

_Reviewed: 2026-12-03_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
