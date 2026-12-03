---
phase: 19
gate: PROBE-01
date: 2026-12-02
outcome: within-cut
probe_report_sha256: ea6bec00a38b4a64861e6aaa97bf54d9e7536a2ffc767acc1233ba2b8afba8bf
probe_elf_sha256: e1dfb90558a5c07715f885d0ef0470f562c18472f4ae46cb491b99d2bfcb1900
deciding_sources_sha256:
  guest.c: f09b93f21e17fe2e168515881287403de33536edf99487f36d86d80be37ce15f
  start.s: 1ca48f475dca3283e154c17fcc655538d9481c6d3159b3bbc8c157eb7eb6194a
  link.ld: 7020272eb6c39d647bb014e9c7827187ea78959dbde614c13bea88b758511858
counting_rule_sha256: 2cc0b9142cef314384dc3e4542bb4522770e2f3979ce07b6c6b92829d694c812
producer: zig 0.17.1 aarch64-macos
freezing_commit: 2d08c9a64dab1808552b24544b37cc55f863914f
compiles_used: 1
# compiles_used is 2 after the guest revision: see the supersession note below and fixtures/irq-probe/gate-decision.json.
---
# Phase 19: PROBE-01 ISR guest cut gate decision

The pinned producer (Zig 0.17.1 aarch64-macOS, Clang 22.1.8, archive authenticated by size, SHA-256
and minisign primary plus global signatures before extraction) compiled the draft final-shape ISR
guest source. The recorded probe is `fixtures/irq-probe/probe-report.json`. It recomputes offline from
`fixtures/irq-probe/probe.elf` (`forms_verified_by: check`, `guest_producer_invocations: 0`) and a
single explicit `--rebuild` replay reproduced report and product byte for byte (19-03).

The machine-read form of this decision is `fixtures/irq-probe/gate-decision.json`; `python3 -I
tools/probe_irq.py --check` cross-verifies every pin below against the committed report, product,
sources and frozen region. This note is not read by any tool except that `--check-frozen-history`
looks for a line beginning `Refreeze:` (none exists).

All entry state, vector, handler and mailbox layouts in the draft are project-defined and
hardware-unverified. The probe measures compiled instruction forms only. Nothing ran the guest and
nothing here claims hardware accuracy.

**Outcome:** within-cut

**Deciding variant:** compile 1 (the only compile): guest.c `f09b93f2...ce15f`, start.s `1ca48f47...194a`,
link.ld `7020272e...1858`, product `e1dfb905...1900`, report `ea6bec00...8bf` (full digests above and in
the JSON).

Superseded for the guest revision: the statement above that compile 1 is the only compile no longer holds (see the owner decision R-01 and amendment A-08 in the Phase 21 CONTEXT; compiles_used 2 in fixtures/irq-probe/gate-decision.json, the digests above kept there as the one earlier variant).

**Margin:** semantic=2, total=3, declared-assembly semantic=1, emergent semantic=5 (headroom against the
semantic cap, since the cut has no separate emergent bound; the emergent count is 0).

## Counting rule

Frozen as module constants in `tools/probe_irq.py` in commit `2d08c9a64dab1808552b24544b37cc55f863914f`
(the `freezing_commit` above), which precedes every draft guest, report and product. No refreeze
occurred: the region between the sentinel comment lines is byte-identical at the freezing commit and at
this decision (`--check-frozen-history` passes). The frozen constants:

- `CUT_SEMANTIC_MAX = 5`, `CUT_TOTAL_MAX = 6`, `DECLARED_ASM_SEMANTIC_MAX = 4`, `ITERATION_BUDGET = 3`.
- Hard zeros: `fpu_opcodes`, `undefined_symbols`, `unclassified`, `attribution_missing`, `c_inline_asm`;
  a link failure is a failed bound.
- `INTERPRETER_AT_PHASE_START` is the Python port of the acceptance conditions of `step()` at revision
  2734501; a word is new when the table refuses it, grouped by encoding key. isync (19/150) is the only
  no-op-class form (counted in the total, not in the semantic count). mfmsr, mtmsr, rfi and mfspr/mtspr
  of any SPR other than LR, CTR and the time base are new semantic forms.
- Attribution reads output sections of the linked product: `.text.asm*` and `.vec*` are declared
  assembly, `.text` is compiled C.

## Engine differential

From 19-03: 118,291 distinct words (36,845 accepted) were compared against the engine at revision
2734501 with a throwaway driver; zero mismatches against the Python table before the freeze commit.
Negative control: dropping the stwux row produced 479 mismatches.

## Iterations

(Pointer: compiles_used is 2 after the guest revision; see the supersession note under the deciding variant above. The text below is the historical record at decision time.)

One pinned compile of three used. There is no earlier variant, so the decision file carries
`earlier_variants: []` and no `initial_*` hashes. No constraint was needed.

## Declared versus emergent forms

New semantic forms: 3 (`19/50.lk0` rfi, `31/146.rc0` mtmsr, `31/467.rc0.spr22` mtspr DEC), all declared
assembly (`.text.asm`: rfi x2, mtmsr, mtspr SPR 22). Compiled-emergent semantic forms: 0. New forms
total 3 (no isync). The compiled C section contributed no counted word. Product sections: `.vec_ext` 1
word, `.vec_dec` 1 word, `.text.asm` 91 words, `.text` 352 words; loader compatible.

## What the outcome means

- GUEST-01 stays in v0.7 Phase 21 as a compiled guest admitted from this source family; the final
  guest is admitted later and this probe is not its admission.
- GUEST-02 is unchanged: hand-assembled controls and mutants carry the exception semantics.
- PKG-01 keeps its `--irq` route in v0.7. No scope, ROADMAP phase or REQUIREMENTS text moves.
- PROBE-02 is closed except for the bench gate in 19-10; the over-cut fallback did not fire.
