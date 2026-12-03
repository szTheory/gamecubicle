---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
verified: 2026-12-02T20:30:00Z
status: passed
score: 6/6 roadmap success criteria verified (as rewritten for the 19-10 DEC move)
covered_files:
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-01-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-01-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-02-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-02-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-03-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-03-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-04-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-04-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-05-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-05-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-06-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-06-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-07-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-07-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-08-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-08-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-09-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-09-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-10-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-10-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-11-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-11-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-12-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-12-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-13-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-13-SUMMARY.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-14-PLAN.md
  - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-14-SUMMARY.md
  - src/interrupt.h
  - src/machine.c
  - tests/int_api.c
  - tests/int_delivery_api.c
  - tools/irq_reference.py
covered_digest: "v4:sha256:c4ae8e1c8e73a4bf8f17ae0ddd1c990e4c6d74ae02bdd351c0f62a47a92a71dd"
behavior_unverified: 0
overrides_applied: 0
gaps: []
deferred:
  - truth: "Decrementer (CPU-04), SPR 22 forms, 0x900 entry, external-before-decrementer priority, DEC-deadline split cut, stage 19c"
    addressed_in: "Phase 20"
    evidence: "Phase 20 success criterion 6 and planning note 1 carry the decrementer obligations from the 19-10 bench fallback (dec_decision: move 2026-12-02)"
  - truth: "API-01 gc_read_interrupt_state"
    addressed_in: "Phase 20"
    evidence: "Phase 20 requirements CPU-04, PI-01, PI-02, VI-01, API-01; success criterion 4"
---

# Phase 19: Gate repair, probe and CPU exception substrate Verification Report

**Phase Goal:** Red canonical gate green first; real ISR guest probed before interrupt code; independent oracle committed before the first implementation commit; additive `homebrew-int-1` profile delivering the external exception at exact instruction boundaries while legacy profiles stay byte-identical. The decrementer moved to Phase 20 by the 19-10 bench fallback (roadmap as rewritten).
**Verified:** 2026-12-02
**Status:** passed
**Re-verification:** No, initial verification

## Evidence executed by the verifier (not taken from SUMMARYs)

| Command | Result |
| --- | --- |
| `python3 tools/check.py --build-dir build` | exit 0, 13 PASS lines (incl. required semantic, homebrew, allocation-failure, time/MMIO/VI, SI stage table with landed stages 16a..19l, installed/relocated consumer identity, ISA re-derivation controls) |
| `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | exit 0, 13 PASS lines incl. "actual ASan+UBSan compile/link and full native execution" |
| `python3 tools/check.py --preflight` | PASS in 0.05 s |
| `python3 tools/irq_reference.py --check-history` | `IRQ_REF_HISTORY_PASS oracle=63233ecc first_impl=782f9ec2` |
| `python3 tools/irq_reference.py --self-test` | `IRQ_REF_SELFTEST_PASS cases=74 known_answers=20`; known answers include capability_sums synthetic=7 flat=1543 vi=7719 si=7735 int=15927 |
| `python3 -I tools/probe_irq.py --check` | `PROBE_IRQ_CHECK_PASS`, within-cut, semantic margin 2, total 3, declared-asm 1, c_inline_asm none, `guest_producer_invocations: 0` |

## Observable Truths (ROADMAP Phase 19 success criteria, as rewritten)

| # | Truth | Status | Evidence |
| - | ----- | ------ | -------- |
| 1 | Both lanes green; `--preflight` fast and fails on missing path; one batched admission | VERIFIED | Both lanes executed green; preflight 0.05 s; SI stage table in the check names `19p 19o 19i 19f 19d 19s 19l` landed (19c correctly absent). Missing-path control is exercised inside the check (controls PASS lines). |
| 2 | Real ISR guest probed before interrupt code; decision recorded; bench recorded and DEC fallback taken | VERIFIED | `19-GATE-DECISION.md` within-cut; `probe_irq.py --check` passes; 19-BASELINE.md records `dec_decision: move 2026-12-02` (surface B/A 1.377 vs 1.15). Roadmap, requirements and Phase 20 consistently reflect the move. |
| 3 | Oracle committed strictly before first interrupt implementation commit | VERIFIED | `--check-history` PASS: oracle commit 63233ec (15:23:51) precedes first_impl 782f9ec (15:34:07). Subsequent oracle edits are labeled `model amendment:` commits. |
| 4 | `homebrew-int-1` id 4, sum 15927; legacy sums 7735/7719/1543/7; legacy evidence byte-identical | VERIFIED | `_Static_assert` in `src/machine.c:136`; `tests/int_api.c` CAPS_INT 15927; oracle known answers; both lanes (all pre-existing native and consumer tests) pass. The one authorized constant amendment (`tests/time_mmio_api.c` profile 4 to 5 as the invalid-profile probe) is present and benign. |
| 5 | MSR/SRR masks, refusals, external 0x500 pre-fetch delivery at zero ticks | VERIFIED | `GC_MSR_ENTRY_CLEAR 0x4EF36`, `GC_SRR1_ENTRY_MASK 0x87C0FFFF`, `GC_RFI_RESTORE_MASK 0xFF73` statically asserted against oracle-tagged literals in `tests/int_api.c`; `int_forms_api`, `int_delivery_api` registered in ctest and passed in both lanes; `intr_rfi` wired in `src/machine.c:665`; external vector 0x80000000+0x500 in `src/interrupt.h`. |
| 6 | Time base 1 per 12 ticks; split invariance across boundary/EE-enable/rfi/one-instruction with wrong-split control; storm bound; lifecycle, failed-op hash, five-profile allocation failure under ASan/UBSan | VERIFIED | `int_split_api`, `int_lifecycle_api` ctest entries pass in normal and ASan/UBSan lanes; oracle `storm_bound retired=64` and `clock retired=44 ticks=132 tb=11` known answers; allocation-failure inventory PASS in both lanes. |

Score: 6/6 (zero behavior-unverified; every behavior-dependent truth has a named passing ctest plus an independent oracle).

## Requirements Coverage (honest, consistent with rewritten roadmap)

| Requirement | Status | Evidence |
| --- | --- | --- |
| GATE-01, GATE-02 | SATISFIED | lanes green, preflight, batched admission |
| PROBE-01, PROBE-02 | SATISFIED | gate decision within-cut; bench fallback executed and recorded |
| ORACLE-01 | SATISFIED | history check |
| CPU-01 | SATISFIED | profile id 4, sum 15927 |
| CPU-02 | PARTIAL (by design) | SRR0/SRR1/MSR forms and masks done; SPR 22 forms move to Phase 20; box unchecked in REQUIREMENTS.md |
| CPU-03 | PARTIAL (by design) | 0x500 half done; 0x900 and priority move to Phase 20 |
| CPU-05 | PARTIAL (by design) | boundary, EE-enable, rfi, one-instruction cuts and storm bound done; DEC-deadline cut moves to Phase 20 |
| CPU-04 | NOT IN PHASE 19 | reassigned to Phase 20 (locked fallback, not a gap); only reserved decrementer slots exist in `src/test_int.h` |
| API-02 | SATISFIED | lifecycle test, five-profile allocation failures |

No orphaned requirements: REQUIREMENTS.md traceability maps CPU-04 and API-01 to Phase 20.

## Anti-patterns

No `TBD`/`FIXME`/`XXX`/`TODO`/"not yet implemented" markers in `src/`, `include/`, `tests/int_*.c`, `tools/irq_reference.py`, `tools/probe_irq.py`. The decrementer slots are documented reserved zeros pending Phase 20, not a stub claim; no Phase 19 criterion depends on them.

## Human verification

None required. Hardware accuracy is explicitly not claimed (all entry state, vector and layout items are labeled project-defined or hardware-unverified).

## Gaps Summary

None. CPU-02/03/05 remain only partially met and are tracked as Phase 20 work; this matches the rewritten roadmap and traceability table.

Advisory notes: `.planning/state.json` had an uncommitted modification before verification (not touched here).

---

_Verified: 2026-12-02_
_Verifier: Claude (gsd-verifier)_
