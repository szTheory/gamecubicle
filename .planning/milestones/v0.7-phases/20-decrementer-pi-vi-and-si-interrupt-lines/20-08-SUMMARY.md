---
phase: 20-decrementer-pi-vi-and-si-interrupt-lines
plan: 08
subsystem: interrupt-tests
tags: [stage-20n, inspector, gc_read_interrupt_state, consumers, phase-close, hot-loop, bench-verdict]
requires: [20-07]
provides:
  - "tests/int_state_api.c: stage 20n with the five floor cases, the --wrong-result control and three named consumers of the public inspector"
  - "CTest int_state_api, sanitizer entries, measured TIMEOUT, pin line 20n after 20l"
  - "20-BENCH.md Phase 20 close: final hot-loop verdict decision=proceed, gate times, ancestry, legacy identity, admission count, claims, phase_close_decision: proceed 2026-12-02"
  - "LESSONS.md Phase 20 lessons section"
affects: [21]
key-files:
  created:
    - tests/int_state_api.c
  modified:
    - CMakeLists.txt
    - fixtures/si-stages.txt
    - .planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-BENCH.md
    - .planning/LESSONS.md
key-decisions:
  - "No oracle amendment and no src/ change were needed: the oracle already carried every row, probe and constant of stage 20n, and the inspector (plan 05) passed all five cases on the first run; its power was shown by six mutants instead"
  - "The consumers are named static functions in the test (classify_run, watch_refusal, compare_partitions) that use only the public inspector, gc_read_registers and gc_advance; the split scenarios' clock jump uses the test-library seam, the observation is the inspector only"
  - "A fourth run class (held: a source asserting with nothing taken, EE clear) was added to classify_run beside idle, serviced and storm, because the oracle's ee_gate probe is exactly that state"
requirements-completed: [API-01]
duration: 120min
completed: 2026-12-02
status: complete
commits: 2
plan_head_before: 7f197cdf530817824e78125a86ecddf36f397b74
plan_head_after: e4b3914cd8294890ac9e94c74ff3f2ccf0a2442f
actuals:
  tokens: 19000
  tasks: 2
  commits: 2
---

# Phase 20 Plan 08: Stage 20n inspector proof and Phase 20 close Summary

Stage 20n is landed: `tests/int_state_api.c` proves the 56-byte `gc_read_interrupt_state` layout, refusal order and read-only behavior, every field and both counters against the independent oracle, and carries three named native consumers. The final hot-loop measurement under the frozen rule is `decision=proceed`, and the Phase 20 close evidence records `phase_close_decision: proceed 2026-12-02`. Both canonical lanes are green (normal and ASan/UBSan, exit 0), with `SI stage table (landed [... '19l', '19c', '20l', '20n'])`.

## Outcome

- Commits: 7f8dcea (the stage: test, CMake target, sanitizer entries, TIMEOUT, pin line 20n) and e4b3914 (close evidence and lessons).
- The test: `python3 -I tools/irq_reference.py --check tests/int_state_api.c` gives `IRQ_REF_PASS vectors=16 tags=182`, every REQUIRED tag present. Case check counts: int_state_layout 39, int_state_refusals 2034, int_state_values 235, int_state_counters 366, int_state_consumers 2,920,724.
- Cases: layout (size, twelve offsets and three pending bits against oracle tags and library asserts; two calls over differently filled buffers give the same 56 bytes, so every byte is written; raw offsets carry the oracle's VI-handler values); refusals (NULL machine or out, four legacy profiles with garbage and correct size, every size 0 to 255 except 56 plus 0x10000, 0x80000000 and 0xFFFFFFFF, a machine after a sticky stop; sentinel struct byte for byte, registers, guest time, private hash and snapshot unchanged, success also read-only); values (reset, vi_tracer entry point, in the handler and after the acknowledge, dec_tracer, dec_latch held and deliverable with the closed-form decrementer, lines_ee_gate EE clear then deliverable, lines_idle); counters (decrementer entry, device-driven unacknowledged storm bounded per call, acknowledging handler, the host-line priority scenario with mixed external and decrementer entries, monotonic growth, zero high words, reset clears both); consumers.
- Consumers of record: `classify_run` (idle, held, serviced, storm from the pending bits and counter deltas, checked on the oracle's idle, ee_gate, acknowledged and unacknowledged runs), `watch_refusal` (decrementer sign-bit refusal, mtmsr with a refused bit, an illegal word: repeated calls leave the struct and registers identical) and `compare_partitions` (single call, one instruction, 17, 4096, 1000 and two seeded random partitions of the nominal and reprogrammed two-source scenarios with one clock jump each: identical structs equal to the tagged outputs, decrementer compared between partitions only). The installed `--irq` route stays Phase 21.
- Control: `build/int_state_api --wrong-result` prints `EXPECTED_INT_STATE_WRONG_RESULT observed=2147496232 expected=2147496233`, exit 42, empty stdout.
- Mutant evidence (scratch copies of src, not committed), all six fail the finished test: capability and size checks swapped, a partial write of `flags` on a size refusal, the deliverable bit set without EE, the two counters swapped, `flags` written 1, the decrementer read at a stale instant.

## Final hot-loop verdict

Frozen procedure of plan 01, one sitting (no repeat), A side baseline 783b47c in all twelve files, re-derived by `tools/bench_verdict.py` from `build/bench-20-08-*.json`:

BENCH_VERDICT rule1=pass rule2=pass rule3=pass rule4=pass rule5=pass noise=valid decision=proceed

| Workload | ratio or ns/instr | bound |
|---|---|---|
| surface | B/A 1.024 | <= 1.15 |
| store_loop | B/A 0.994 | <= 1.20 |
| si_guest | B/A 1.026 | <= 1.15 |
| int_ee0 | 2.455 ns/instr = 1.074 x si_guest | <= 1.20 x |
| int_isr | 2.013 ns/instr = 0.820 x int_ee0 | <= 1.5 x |

A/A of the sitting: surface 1.049, store_loop 0.957, si_guest 0.996 (noise valid, bound 1.10). Host load about 10 (busier than earlier sittings; noise rule still met). int_isr entry count exact (65536 per sample). `phase_close_decision: proceed 2026-12-02`.

## Measured run times

One macOS arm64 machine, 2026-12-02, one-minute load about 7 to 12. Per-test runs of `int_state_api` after the cold rebuild that the CMake edit forced:

| Lane | Run 1 | Run 2 | Run 3 |
|------|-------|-------|-------|
| normal | 0.09 s | 0.08 s | 0.08 s |
| ASan/UBSan | 0.37 s | 0.37 s | 0.37 s |

TIMEOUT = max(10 s, ceil(4 x 0.37 s)) = 10 s, the floor (figures and date are in the CMake comment).

Gate wall times, interleaved normal, sanitizer rounds: round 1 cold (71.49 s, 74.24 s, a CMake comment edit forced a rebuild), round 2 29.76 s and 28.93 s, round 3 29.09 s and 36.94 s; warm minima normal 29.09 s, sanitizer 28.93 s.

## Deviations from Plan

### Auto-fixed Issues

None. No defect was found by any stage 20n case, so no `fix(20-08)` commit exists, no oracle amendment was needed, and the bench covers the unchanged `src/`.

### Scope and wording notes

- The plan's task 1 verify allows a model amendment commit only if a row is missing; none was, so the amendment-only gate still holds over the 18 amendments since the Phase 19 start (all touch only `tools/irq_reference.py`).
- The plan commit ledger was created at the first commit, `plan_head_before` is the HEAD at plan start (7f197cd) and `commits: 2` is measured with `git rev-list --count 7f197cd..HEAD` before the docs commit.
- The pre-existing uncommitted `.planning/state.json` change was left as found apart from the standard state commands.
- The 20-ORACLE-SOURCES.md and `src/` files named in the plan's file list were not touched (no oracle or implementation change).
- REVISION note carried from plan 07: the frozen report schema accepts exactly name, checks and status per case, so the label table rides on `int_lines_api --labels`; no gate edit and no third admission (`git diff a24d49f -- tools/check.py fixtures/original-sum.json` is empty; two commits touch the sum since 017c01a).

## API-01 note for the orchestrator

API-01's requirement text says the inspector is kept only with named consumers "(native tests and the installed `--irq` route)". This plan proves the layout, refusal order, read-only behavior, oracle-tagged values and counters and the native consumers, and the plan instructs marking API-01 complete; the installed `--irq` consumer is a Phase 21 deliverable and remains an open obligation of that phase, not something proved here.

## Known Stubs

None.

## Threat Flags

None (a test file, CMake wiring and planning evidence only; no new endpoint, auth path or trust boundary). Mitigations exercised: T-20-32 and T-20-33 by sentinel buffers, state before and after every call, layout against oracle tags and library assertions; T-20-34 by the committed verdict tool, a recorded decision and a claims section limited to rule-following; T-20-35 by the admission count and the deferred-path diffs (both empty).

## Self-Check: PASSED

- tests/int_state_api.c, the CMake target, fixtures/si-stages.txt line 20n, 20-BENCH.md `## Phase 20 close` with `phase_close_decision: proceed 2026-12-02`, LESSONS.md Phase 20 section present; commits 7f8dcea and e4b3914 are ancestors of HEAD.
- Both lanes exit 0 at the final tree; stage controls and preflight pass; the three controls exit 42; the five floor names are in the report; the verdict re-derived from the twelve files equals the recorded line.
