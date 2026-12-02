---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 03
subsystem: probe
tags: [probe, isr-guest, counting-rule, PROBE-01]
requires: [19-02]
provides:
  - "tools/probe_irq.py with a counting rule frozen before any guest existed (--generate, --check, --rebuild, --self-test)"
  - "draft final-shape ISR guest (guest.c, start.s, link.ld) whose guest.c header is the algorithm the 19-05 oracle is authored from"
  - "recorded probe report and product: within-cut on the first pinned compile"
affects: [19-04, 19-05, 19-07, 19-09, 19-13]
tech-stack:
  added: []
  patterns: [freeze-then-guest-then-report commit order, output-section attribution of declared versus compiled forms]
key-files:
  created:
    - tools/probe_irq.py
    - fixtures/irq-probe/guest.c
    - fixtures/irq-probe/start.s
    - fixtures/irq-probe/link.ld
    - fixtures/irq-probe/probe-report.json
    - fixtures/irq-probe/probe.elf
key-decisions:
  - "Freezing commit is 2d08c9a64dab1808552b24544b37cc55f863914f; the frozen region is unchanged since"
  - "Counting rule table re-read from step() at 2734501 (adds rlwimi Rc 0, stwux, bclr BO 12 versus the v0.6 table)"
  - "Handlers use the physical rA=0 alias of cached 0x80000A00 for the state block; entry state is project-defined and hardware-unverified"
  - "Spurious-entry count is 1 - (VI bit or SI bit) of the PI cause, branch-free with existing forms only"
requirements-completed: [PROBE-01]
duration: 120min
completed: 2026-12-02
status: complete
commits: 3
plan_head_before: 0e102581445b369b58c49d5717f605c5a0308b29
plan_head_after: 1c3b9dff49f32fccc08d677d2d3142711b0233db
actuals:
  tokens: 40000
  tasks: 3
  commits: 3
---

# Phase 19 Plan 03: Probe counting rule, ISR guest and recorded probe Summary

The real final-shape ISR guest compiled within the cut on the first pinned compile: three new semantic forms (rfi, mtmsr, mtspr DEC), all declared assembly, with zero new forms emergent from compiled C. The deciding variant is recorded; the decision itself is 19-04.

## Commits
- 2d08c9a `test(19-03)`: freeze v0.7 probe counting rule (`tools/probe_irq.py` only).
- 35e71e0 `feat(19-03)`: draft final-shape ISR guest source (`guest.c`, `start.s`, `link.ld`; no report in the tree).
- 1c3b9df `feat(19-03)`: record the ISR guest probe (`probe-report.json`, `probe.elf`).
Order verified with merge-base: freeze is an ancestor of the guest commit, which precedes the report commit.

## Results
- Pinned compiles used: 1 of 3 (ITERATION_BUDGET). Variant hashes: `guest.c` f09b93f2...ce15f, `start.s` 1ca48f47...194a, `link.ld` 7020272e...1858, product `probe.elf` e1dfb905...1900, report ea6bec00...8bf (full digests in `probe-report.json`). No earlier variant exists.
- `new_form_count_semantic` 3, `new_form_count` 3 (no isync), declared-assembly semantic 3 (cap 4), compiled-emergent semantic 0, margins semantic 2, total 3, declared 1. Hard zeros all empty (`fpu_opcodes`, `undefined_symbols`, `unclassified`, `attribution_missing`, `c_inline_asm`). `cut_verdict` within-cut.
- Section attribution: `.vec_ext` 1 word, `.vec_dec` 1 word, `.text.asm` 91 words (4 counted: rfi x2, mtmsr, mtspr SPR 22), `.text` 352 words (0 counted). Product is loader compatible.
- Offline `--check` passes with `guest_producer_invocations` 0; one explicit `--rebuild` reproduced report and product byte for byte; `--self-test` passes 25 cases.
- `python3 tools/check.py --preflight` and `--stage-controls` pass; `gate-decision.json` does not exist (19-04).

## Engine differential (for the 19-04 note)
Throwaway driver (scratchpad, not committed): one-instruction DOL per word, `gc_load_homebrew` plus one `gc_advance` of budget 1 on `GC_PROFILE_HOMEBREW_SI`; refused means `GC_UNSUPPORTED` with zero retirements. Engine revision of `src/` and `include/`: 2734501. Words: 118,291 distinct (36,845 accepted): every table row with three random fills and their single and double bit flips, 40 random words per primary opcode, every extended opcode times Rc for primaries 31 and 19 (two fills each), all BO/AA/LK combinations for primaries 16 and 18 and bclr, every SPR number for mfspr, mftb and mtspr, 30,000 random words, exact sync, eieio, blr, isync, rfi and bclr neighbours with single and double flips. Result: zero mismatches against the Python table before the freeze commit. Negative control: dropping the stwux row produces 479 mismatches.

## Deviations from Plan
**1. [Rule 1 - Bug] Decoder misnamed rfi.** The copied `XL_NAMES` table named extended opcode 18 `rfi` (that is `rfid`); rfi is 19/50. Left alone, the declared `rfi` would have been `UNKNOWN(19,50)` and tripped the `unclassified` hard zero. Fixed in the freeze commit with a self-test control (`decoder_names_privileged_forms`); the table is decoder naming, not the counting rule.

**2. [Rule 3 - Blocking] Gate-decision pin verification removed from the copy.** `probe_si.py` ran `check_pins` against the v0.6 prose decision on every `--check`. The copy drops that block (and its self-test case); 19-04 adds decision verification outside the frozen region, as its plan states.

**3. [Design choice within Task 2] Counters and save area in a fixed low-memory block, handler counters copied to the mailbox at the end.** The mailbox needs a base register the two-register handler cannot spare; the mailbox grew to 28 words (size ASSERT 112) with the v0.6 words unchanged.

No other deviations. `tools/check.py` was not edited.

## Known Stubs
None. The guest is probe input and is not run; it is not admitted.

## Threat Flags
None. Reads only the pinned cached producer archive (authenticated before extraction), no network, no protected content.

## Self-Check: PASSED
`tools/probe_irq.py`, the six `fixtures/irq-probe` files exist; commits 2d08c9a, 35e71e0 and 1c3b9df are ancestors of HEAD; `commits: 3` measured from the plan ledger.
