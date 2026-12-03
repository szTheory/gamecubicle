---
phase: 20-decrementer-pi-vi-and-si-interrupt-lines
reviewed: 2026-12-02T00:00:00Z
depth: standard
files_reviewed: 16
files_reviewed_list:
  - CMakeLists.txt
  - include/gamecubicle/gamecubicle.h
  - src/interrupt.h
  - src/machine.c
  - src/si.h
  - src/test_int.h
  - tests/int_api.c
  - tests/int_dec_api.c
  - tests/int_forms_api.c
  - tests/int_lifecycle_api.c
  - tests/int_lines_api.c
  - tests/int_state_api.c
  - tools/bench.py
  - tools/bench_advance.c
  - tools/bench_verdict.py
  - tools/irq_reference.py
findings:
  critical: 0
  warning: 2
  info: 5
  total: 7
  necessity: 2
status: issues_found
---

# Phase 20: Code Review Report

**Reviewed:** 2026-12-02
**Depth:** standard (deep reading of src/interrupt.h, src/machine.c, the public header, the capability split, tools/bench_verdict.py and the DEC/PI parts of tools/irq_reference.py)
**Files Reviewed:** 16
**Status:** issues_found

## Summary

Traced and found correct: the DEC closed form (read = value - (tb - anchor) mod 2^32; crossing = anchor + value + 1 in 64 bits, no overflow for any reachable tb), the settle epoch advance (`(tb - crossing) >> 32 << 32` is idempotent and order-independent, so two settle schedules reach the same canonical state, which is what the hash and snapshot rely on), the latch (one bit, a write settles first and never clears it, entry clears it), the sign-bit refusal (checked before any mutation, via the same exact-mask decode as SPR 26/27), delivery order (capability by instantiation, EE, external, then DEC, with DEC settled only after the external test), the PI mask width 0x3FFF excluding the constant bit 16, snapshot slots 13/14 and their hash coverage, the VI 0x6C 16-bit-only access (32-bit at 0x6C faults because the table lookup of 0x6C is NULL; PI 16-bit and byte accesses fault because the 16-bit slow path is VI-only), device-line derivation (pure, no side effects, so evaluating it at the delivery check cannot change behavior), and the clock-seam rebase (no write before the refusal, reading and latch preserved).

`gc_read_interrupt_state` follows the stated order (NULL, capability before `struct_size` is read, exact size), writes the whole 56-byte struct with one compound-literal assignment (no padding: u64 at 40 and size 56 are fixed by the static asserts), and leaves `*out` untouched on every refusal. It reads through a settled copy, so it is const in fact. The always-inline `step(m, word, intr)` has no remaining `has_intr` test, so the legacy instantiation (`intr == 0`) contains no interrupt decode and no delivery test; the only residual legacy cost is `needs_intr` in the cold region search.

No critical issues. Two warnings concern the verification tooling, not the emulator core. Tests are oracle-derived (tagged scenario outputs, brute-force DEC, static asserts tying library constants to tagged ones) rather than copied from the implementation, with the exceptions noted below.

## Warnings

### WR-01: bench_verdict.py compares raw min_ns across sides without checking retired_per_sample agrees between A and B

**File:** `tools/bench_verdict.py:119-133`
**Issue:** `pooled()` verifies that `retired_per_sample` is identical across files for one (side, workload), but never that side A and side B ran the same amount of work. Rules 1-3 and the noise bound use `min_ns(B) / min_ns(A)` as a time ratio. If the workload on B drifts (a changed fixture, or a different loop count), the ratio silently becomes a ratio of different workloads. The harness's own drift check (exit 3 in bench_advance) guards against some of this at run time, but the verdict tool is documented as the machine verdict over pooled files and should refuse inconsistent input itself, as it does for every other malformed case. A workload that got shorter would make a regression pass rule 1-3.
**Fix:** In `judge`, for each w in LEGACY (both the A/A and candidate sets) compare `pooled(docs, 'A', w)[1]` with `pooled(docs, 'B', w)[1]` and `refuse('retired_per_sample differs between sides for %s' % w)` on mismatch. Add one self-test case with a mismatched side.

### WR-02: The 2^32 epoch and stall paths of the decrementer are validated only against the implementation's own closed form

**File:** `tests/int_dec_api.c:535-570` (and the oracle at `tools/irq_reference.py:768-802`)
**Issue:** `int_dec_stall_one_request` calls `intr_dec_settled`, `intr_pending`, `intr_dec_crossing` and `intr_dec_read` from src/interrupt.h and checks them against `epoch = 2^32` expectations that are the same closed form the implementation encodes. The oracle's brute-force counter is bounded by `HORIZON = 1600` fetches, and its random values are below 300 (80 percent) or below 2^31, so for large values `dec_brute_first_pending` and `dec_closed_first_pending` both return None. Neither the machine-level tests nor the oracle exercise a wrap with an independent counter. The wrap logic (`>> 32 << 32`, re-anchor, next-crossing = anchor + 2^32) is correct on my trace, but nothing independent would catch an off-by-one in the epoch step.
**Fix:** Add an oracle row that brute-force simulates a small-width analogue is not possible with the fixed 32-bit width, so instead compute the expected anchor and crossing in the oracle as an independent Python function (arbitrary-precision, per-epoch loop) and emit the expected `dec_anchor`, `dec_pending` and next crossing for stalls of 1, 2 and 3 epochs plus the exact boundary `tb - crossing == 2^32`, tagged and checked like the other oracle outputs, instead of hand-written `k * epoch` literals in the C test.

## Info

### IN-01: Writes of DEC values with the sign bit set stop the machine, including the idiom of writing back a value just read

**File:** `src/interrupt.h:122-129`, `src/machine.c:718`
**Issue:** The refusal is a documented project deviation (stated in the code comment and the plan). Consequence worth recording: after a wrap the register reads with bit 0 set, and any guest sequence `mfdec; ...; mtdec` that writes back a value at or above 0x80000000 (including the reset value 0xFFFFFFFF itself) ends in a terminal unsupported stop. Common real-world code writes 0x7FFFFFFF, but a read-modify-write handler would hit it.
**Fix:** None required while the deviation stays selected; list it in the profile document's deviations so a compatibility triage finds it quickly.

### IN-02: Stale comment on the short-handler control

**File:** `tools/bench_advance.c:255`
**Issue:** The comment says "addi, rfi: entry length 3", but the handler becomes `addi, rfi` (two instructions), so each entry is two retired instructions, not three. The self-test passes because it only requires drift to be detected.
**Fix:** Correct the comment to "entry length 2".

### IN-03: `intr_pending` is test-only and duplicates the production delivery gate

**File:** `src/interrupt.h:166-169`, `src/machine.c:884-888`
**Issue:** Production uses `pending_vector` (EE test, `external_level`, `intr_select`); `intr_pending` (EE test plus test-line-only) is called only from tests (`tests/int_dec_api.c`). The pure-function priority and latch tests therefore exercise a copy of the EE gate, not the one the machine runs. They agree today; a future change to one will not fail the other's tests unless a machine-level case covers it (the machine-level cases do, so this is Info).
**Category:** necessity
**Evidence:** `grep -n intr_pending src/*.c` has no production caller.
**Fix:** Either build `pending_vector` on `intr_pending`'s logic (a single EE-gated function taking the external level as a parameter) or note in the comment that it is a test mirror.

### IN-04: Unreachable branches in the PI region handlers; `dec_armed` is reserved and never nonzero

**File:** `src/machine.c:220-230`, `src/interrupt.h:93,197`
**Issue:** `pi_region_r32` and `pi_region_w32` are reached only for aligned offsets inside an 8-byte span (the slow path rejects `ea & 3`, `region_find` bounds the span), so `off` is always 0 or 4 and the `else return 1` and `off != 0u` branches cannot execute. Likewise `dec_armed` is hashed, snapshotted and consistency-checked but nothing ever sets it.
**Category:** necessity
**Evidence:** `mem_read32_slow`/`mem_write32_slow` check `ea & 3u`; `GC_PI_SPAN` is 8; no assignment to `dec_armed` outside reset.
**Fix:** Leave as defensive row-table hygiene, or drop the dead branches; keep `dec_armed` only if the frozen snapshot slot 12 requires it.

### IN-05: Tests derive some expectations from the inspector's own fields; new public API is absent from the consumer and docs

**File:** `tests/int_state_api.c:392-400`, `consumer/main.c`, `README.md`
**Issue:** `invariants()` checks the external bit against `pi_intsr & pi_intmr` from the same struct the function returned, so it proves internal consistency of the inspector, not the device derivation (that is covered by the oracle-tagged cases elsewhere in the file and in int_lines_api.c). Separately, `gc_read_interrupt_state` is documented only in the public header: README and docs have no interrupt-profile section, and the installed consumer exercises `gc_read_pad_output` but not the new inspector, so adoption of the new surface is not proved through the installed path.
**Fix:** Add a short interrupt-profile section to the docs and one consumer call (reset-state read, size refusal) when the consumer is next touched.

## Deferred (not for edit in this phase)

- WR-01 from Phase 19 (tools/check.py and fixtures/original-sum.json are frozen) remains deferred; nothing here changes it.

---

_Reviewed: 2026-12-02_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_

## Fixes applied

Fix pass, scope WR-01, WR-02 and IN-02 only.

- WR-01 fixed: `judge()` in `tools/bench_verdict.py` refuses (exit 2) when `retired_per_sample` differs between side A and side B for any legacy workload, in both the A/A and the candidate sets. The self-test gained two refusal cases and a mutant that switches the check off (36 cases, `BENCH_VERDICT_SELFTEST_PASS cases=36`). The recorded verdict re-derived from `build/bench-20-08-aa1..6.json` and `c1..6.json` is unchanged: `BENCH_VERDICT rule1=pass rule2=pass rule3=pass rule4=pass rule5=pass noise=valid decision=proceed`.
- WR-02 fixed: `tools/irq_reference.py` now derives the settled DEC anchor, pending bit, next crossing and read for stalls of 1, 2 and 3 epochs of 2^32, the exact boundary and the counts just before a crossing (ids `dec_stall_e<k>_<d|m><n>_<field>`), by a big-integer per-crossing walk cross-checked against a per-tick width-8 simulation, with label `dec_stall_epochs_one_request`. `tests/int_dec_api.c` compares the implementation against those tagged literals. Mutants of the epoch step in `src/interrupt.h` (an off-by-one in the wrap, a wrong epoch width) fail `int_dec_stall_one_request`; `src/` was restored byte for byte.
- IN-02 fixed: comment in `tools/bench_advance.c` now says entry length 2.
- IN-01, IN-03, IN-04, IN-05 deferred, noted only; no edit.
