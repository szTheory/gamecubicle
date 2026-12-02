---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
reviewed: 2026-12-02T00:00:00Z
depth: standard
files_reviewed: 24
files_reviewed_list:
  - CMakeLists.txt
  - include/gamecubicle/gamecubicle.h
  - src/interrupt.h
  - src/machine.c
  - src/test_int.h
  - tests/int_api.c
  - tests/int_delivery_api.c
  - tests/int_forms_api.c
  - tests/int_lifecycle_api.c
  - tests/int_split_api.c
  - tests/time_mmio_api.c
  - tools/bench.py
  - tools/bench_advance.c
  - tools/build_si.py
  - tools/check.py
  - tools/irq_reference.py
  - tools/probe_irq.py
  - tools/probe_si.py
  - fixtures/irq-probe/guest.c
  - fixtures/irq-probe/start.s
  - fixtures/irq-probe/link.ld
  - fixtures/irq-probe/gate-decision.json
  - fixtures/original-sum.json
  - fixtures/si-stages.txt
findings:
  critical: 0
  warning: 1
  info: 4
  total: 5
  necessity: 0
status: issues_found
---

# Phase 19: Code Review Report

**Reviewed:** 2026-12-02
**Depth:** standard
**Files Reviewed:** 24
**Status:** issues_found

## Summary

I read the exception substrate in `src/interrupt.h` and `src/machine.c` against the encodings and masks it claims.

- **Encodings.** The opcodes for mfmsr (0x7c0000a6), mtmsr (0x7c000124), rfi (0x4c000064) and mfspr/mtspr (XO 339/467) are correct. Their reserved-bit pinning is correct. The SPR split-field decode (`ra | rb<<5`) is correct.
- **MSR masks.** I recomputed the masks by hand and they match the test constants: STORABLE 0xB936, REFUSED 0x54641 and ENTRY_CLEAR 0x4EF36.
- **Entry and rfi.** SRR1 is captured before the MSR clear. rfi only restores bits that are storable, so the "MSR is always storable" invariant holds.
- **Refusals.** mtmsr and rfi refuse before any mutation. Delivery sits before the fetch inside the loop, so it never fires in a terminal state. Entry adds zero ticks, so the one-boundary-per-call proof in `vi.h` is preserved.
- **Lifecycle.** `gc_reset` and `gc_load_homebrew` reset the interrupt state. The profile table is bounds-checked in `gc_create_homebrew_ex`. The allocation-failure paths free in the correct order.
- **Test status.** I built the tree and ran CTest in a scratch directory. All 20 tests pass.
- **Path leaks.** I grepped src, include, tests, tools, CMakeLists.txt and fixtures/irq-probe for personal paths and found none. The `/Users/Jane Doe` strings in `tools/probe_*.py` are synthetic self-test inputs. The CMake `GC_PUBLIC_HEADER_PATH` absolute path lands only in a local test binary, not in a public artifact.

I found no correctness, memory-safety or security defects in the core. The authorized items were not re-reported: the legacy constant 4->5 in `time_mmio_api.c`, DEC deferred to Phase 20, and the 1.377x surface bench result. The findings below are gate-logic weaknesses and documentation or quality issues.

## Warnings

### WR-01: IRQ tape-digest cross-check is silently skipped on any nonzero oracle exit

**File:** `tools/check.py:895-905` (`irq_output_expected`)
**Issue:** The independent-derivation comparison runs only when `tools/irq_reference.py --tape-digest` exits 0. Any nonzero exit is treated as "oracle does not answer the flag" and is not consulted. A crash, a Python exception, a syntax error or a timeout-style failure in the oracle therefore turns the check into a pass. The gate then falls back to the pad derivation alone and weakens the independent-ancestry evidence the project requires. The comment justifies the skip only for the not-yet-implemented flag, which is the one case that should be tolerated.
**Fix:** Tolerate only the specific unknown-flag outcome, for example argparse exit 2 with "unrecognized arguments" on stderr or a dedicated exit code. Raise `ValueError("independent IRQ tape digest oracle failed")` for every other nonzero exit. Once Phase 21 lands the flag, remove the tolerance and require exit 0.

## Info

### IN-01: Public header overstates decrementer behavior for homebrew-int-1

**File:** `include/gamecubicle/gamecubicle.h:131` (within the `gc_create_homebrew_ex` comment)
**Issue:** The text says "Only the external and decrementer exceptions vector". In this release no decrementer exists (the slots are reserved zeros) and only the external exception vectors, driven by the private test line. The next sentence says no device raises a line, but a consumer reading the public header could infer a working decrementer exception.
**Fix:** Reword to "Only the external exception vectors in this release (the decrementer exception is reserved for a later release); every other fault stays a sticky terminal stop."

### IN-02: int_isr bench drift check is far weaker than the workload invariant

**File:** `tools/bench_advance.c:~188` (`int_isr_sample`: `taken[4] < ISR_CALLS`)
**Issue:** Each 4096-instruction advance performs about 1024 entries, so about 65536 entries are expected per sample, but the check only requires 64. A regression that delivers once per call, or stops re-entering, would still pass. The "storm must really have delivered" intent is not enforced.
**Fix:** Assert the exact expected count (`taken[4] == ISR_CALLS * GC_MAX_BUDGET / 4`) or at least `>= ISR_CALLS * GC_MAX_BUDGET / 4 - 1`. Read the 64-bit counter from slots 4 and 5 rather than only the low word.

### IN-03: bench_advance argument handling accepts flags that do nothing in some variants

**File:** `tools/bench_advance.c:~245-262`
**Issue:** The `--corrupt-handler` flag is accepted silently by the non-seam binary, where it has no effect. The seam binary ignores `--si-fixture` and does not require the surface fixture to exist. The `i -= 1; continue;` flag-only trick inside a `i += 2` loop is easy to misread. None of this is wrong today, but a self-test control could pass vacuously if aimed at the wrong binary.
**Fix:** In the non-seam build, refuse `--corrupt-handler` with `BENCH_ARGS` and exit 2. Parse flag-only options in their own branch, not by decrementing the loop counter.

### IN-04: Test-registration block splits the native_api timeout from its context

**File:** `CMakeLists.txt:~236-240`
**Issue:** The five int-test blocks were inserted between the `native_api` target block and its `set_tests_properties(native_api PROPERTIES TIMEOUT 10)` line, which is now detached from the native_api definition and its comment. This is functionally harmless but misleading for later edits.
**Fix:** Move the `native_api` timeout line back next to the native_api registration, ahead of the new int blocks.

---

_Reviewed: 2026-12-02_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_

## Disposition (orchestrator, 2026-12-02)

- WR-01: deferred, not fixed. The fix edits `tools/check.py`, which would force a third `fixtures/original-sum.json` admission and break the GATE-02 "no later edit in the milestone" property. Fold the fix into the first unavoidable gate edit (or a Phase 21 gate-hardening plan), then make the oracle `--tape-digest` check raise on any nonzero exit other than unknown-flag. The cross-check is not yet exercised: `irq_output` lands in Phase 21.
- IN-01..IN-04: not applied (Info is outside the default fix scope). IN-01 (header comment wording) should be corrected when Phase 20 lands the decrementer.
