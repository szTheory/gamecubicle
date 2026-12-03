# Phase 21: ISR guest, controls and installed evidence - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md; this log preserves the alternatives considered.

**Date:** 2026-12-02
**Phase:** 21-ISR guest, controls and installed evidence
**Areas discussed:** ISR guest admission, controls and mutants, installed --irq route and packaging, hot-loop cost measurement, inventories and cost bound, documents, API-01 closure

No interactive questions were asked (`--auto`, single pass). The v0.7 research set, the frozen Phase 19 admission contract and Phase 20 evidence resolved the material decisions under AUTONOMY.md. Gray areas were verified against the repository (stage table in `tools/check.py`, probe sources, v0.6 consumer and package check) before choosing.

[--auto] Selected all gray areas: ISR guest admission, controls and mutants, installed --irq route and packaging, hot-loop cost, inventories and cost bound, documents, API-01 closure.

## ISR guest design and admission

| Option | Description | Selected |
|--------|-------------|----------|
| Admit the probed draft byte-identical | Copy probe sources to `fixtures/irq/`; no re-probe because bytes equal the deciding bytes; stale header comment stays as in v0.6 | ✓ |
| Edit the draft first (cleanup, header comment) | Cleaner source, but voids the gate decision digests and forces a re-probe | |
| Hand-assembled double only | Ships proof without a compiled guest; contradicts the within-cut gate decision and the roadmap goal | |

[auto] [Guest] - Q: "Which guest source is admitted?" -> Selected: "the probed draft, byte-identical, copied not moved" (recommended default; row 19p digest-binds the probe copies)
[auto] [Oracle] - Q: "Where do expected pixels, rumble and handler counters come from?" -> Selected: "v0.6 literals plus a model amendment adding `--tape-digest` and oracle-derived counters" (independent ancestry; the gate already consumes `--tape-digest`)
[auto] [Landing] - Q: "When does the 21g marker appear?" -> Selected: "last, after build tool, test, consumer route and package runs exist" (the marker turns hooks, ctest, package names and receipt key on at once; Phase 20 stage-file lesson)
Notes: the DI0/DI1 reset-enabled hazard is already handled by the draft's setup order; the plan must still confirm it against the oracle.

## Controls and mutants

| Option | Description | Selected |
|--------|-------------|----------|
| 17 contract floors in `irq_unit_api`, 14 planted mutants plus control, primary case enforced per mutant | Matches the frozen gate names and roadmap SC2 | ✓ |
| Only the 15-control minimum | Drops names the frozen row already requires; the gate would fail | |
| Extra mutants beyond the gate set | Allowed only as a superset; deferred unless a gap appears | |

[auto] [Controls] - Q: "How many unit controls and what guards?" -> Selected: "all 17 contract floors, hang guards bound by retire budget" (recommended default)
[auto] [Mutants] - Q: "Campaign design?" -> Selected: "copy `si_mutants.py` design, compile-only, serial after 18m, timeout 900, cache only on full detection, primary case enforced" (copy over dependency; a timeout is never a detection)

## Installed `--irq` route and packaging

| Option | Description | Selected |
|--------|-------------|----------|
| `--irq <elf> <partition>` mirroring `--pad` in the same two consumer builds | Reuses tape/drive code, same package machinery, no third build | ✓ |
| Separate consumer binary for interrupts | Violates the no-third-build cut | |
| Verifier-only check with no route | Does not satisfy PKG-01 or API-01 installed half | |

[auto] [Route] - Q: "Route shape?" -> Selected: "`--irq`, partitions nominal/fine/mixed plus wrong, exact-line failures, exit 2 for input errors" (recommended default)
[auto] [Counters] - Q: "Per-counter negative control form?" -> Selected: "verifier rejects a single changed field with that field named; counters labeled the consumer's own report" (same honesty as v0.6; no consumer rebuild)
[auto] [Equality] - Q: "Cross-guest equality?" -> Selected: "irq digests equal the independent v0.6 literals and the v0.6 `pad_output` receipt in the same run" (avoids running both guests in the consumer)
Notes: planners must first confirm the frozen `validate_package_receipt` accepts the enrolled names; a mismatch is a defect report, not a gate edit.

## Hot-loop cost measurement

| Option | Description | Selected |
|--------|-------------|----------|
| Measure the real ISR guest as a new non-gating workload with a bound pre-registered before the sitting | Closes the unmeasured device-derivation gap without moving frozen thresholds | ✓ |
| State it stays unmeasured | Honest but leaves a known gap when a cheap measurement exists | fallback only if the frozen tool would have to change |
| Add a sixth rule to the verdict tool | Edits a frozen rule set after seeing numbers | |

[auto] [Bench] - Q: "Measure or leave unmeasured?" -> Selected: "measure, non-gating, bound pre-registered (default at most 1.5x same-tree int_ee0), exact device-entry check; fallback to stating unmeasured" (measurement discipline from Phase 20)

## Inventories, fuzz and cost bound

[auto] [Inventories] - Q: "Add gate rows or a second fuzz?" -> Selected: "no new rows; map landed inventories, `int_life_state_fuzz` and five-profile allocation coverage to PKG-02 in a table; add a fuzz only if the mapping finds a gap" (no fourth check.py edit; avoids duplicate vacuous fuzz)
[auto] [Cost] - Q: "How to state the cost bound?" -> Selected: "warm minima vs the 19-BASELINE post-repair baseline plus a gated cold budget, cold rounds labeled" (CMakeLists edits force cold runs)

## Documents

[auto] [Docs] - Q: "How to narrow the no-interrupts lines?" -> Selected: "use the alternative phrases already enrolled in `tools/check.py` (SI and VI sets), update phrase-gated docs in the same plan as behavior" (no gate edit needed)
[auto] [Deviations] - Q: "Where do review deferrals land?" -> Selected: "DEC sign-bit-write refusal (IN-01) in the deviations list; README and consumer inspector call (IN-05) in this phase; IN-03, IN-04 and check.py WR-01 stay deferred (src and gate frozen)"

## API-01 closure

[auto] [API-01] - Q: "When is API-01 Complete?" -> Selected: "when the installed route has read the inspector in both builds and the receipt shows it, at the same moment as PKG-01" (verifier advisory from 20-VERIFICATION.md)

## Claude's Discretion

Plan count and order, internal layout of the new tools, mutant-to-case table, consumer counter names, fixture constants, prose beyond required headings and phrases.

## Deferred Ideas

v0.8 audio, v0.9 GX, SPRG, BAT/MMU, FPU, retail/IPL boot, libogc admission, `check.py` WR-01 hardening, review IN-03 and IN-04.
