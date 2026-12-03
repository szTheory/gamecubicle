# Roadmap: GameCubicle

## Milestones

- [x] **v0.1 — Bounded native diagnostic** — phases 1–3 complete locally. [Archive](milestones/v0.1-ROADMAP.md).
- [x] **v0.2 — Original DOL/ELF homebrew loading** — phases 4–6 complete locally. [Archive](milestones/v0.2-ROADMAP.md).
- [x] **v0.3 — Compiler-built homebrew execution** — phases 7–9 complete locally. [Archive](milestones/v0.3-ROADMAP.md).
- [x] **v0.4 — Compiler-built software framebuffer** — phases 10–12 complete locally. [Archive](milestones/v0.4-ROADMAP.md).
- [x] **v0.5 — Guest time, MMIO and VI scanout** — phases 13–15 complete locally. [Archive](milestones/v0.5-ROADMAP.md).
- [x] **v0.6 — SI standard-pad input and rumble** — phases 16–18 complete locally (shipped 2026-12-02, 21 of 21 requirements, audit `tech_debt`). [Archive](milestones/v0.6-ROADMAP.md).
- [ ] **v0.7 — Interrupt/exception substrate** — phases 19, 20, 20.1 and 21 complete locally (4 of 4 phases, 35 of 35 plans; audit `tech_debt`, no blockers); awaiting milestone completion. [Requirements](REQUIREMENTS.md).

These are local GSD planning checkpoints, not software releases or publication.
Evidence: [v0.6 audit](milestones/v0.6-MILESTONE-AUDIT.md),
[v0.6 requirements](milestones/v0.6-REQUIREMENTS.md), [milestone history](MILESTONES.md),
[public qualification](../docs/qualification.md).

## Current Position

v0.7 "Interrupt/exception substrate" has all four phases (19, 20, 20.1 and 21) complete and verified;
the [v0.7 audit](v0.7-MILESTONE-AUDIT.md) is `tech_debt` with no blockers and milestone completion is
next. Selection basis:
[v0.7 synthesis](research/v0.7-SYNTHESIS.md), [adversarial review](research/v0.7-ADVERSARIAL.md) and
[sequencing lens](research/v0.7-SEQUENCING-PRODUCT.md), adopted under AUTONOMY.md. v0.7 is a
machine-substrate milestone (an additive `homebrew-int-1` profile delivering external 0x500 and
decrementer 0x900 exceptions from PI/VI/SI lines), not a boot, libogc or retail-compatibility claim.
The compiled-guest fallback gate (PROBE-02) was decided in Phase 19 and did not fire: the compiled ISR
guest and its `--irq` consumer route shipped in Phase 21. The hot-loop bench failed (19-10), so DEC moved
to Phase 20. The canonical gate was repaired in Phase 19 and both canonical lanes pass. AI audio (v0.8), GX (v0.9) and a libogc boot target
(v0.10) are not authorized by this milestone. License, visibility, publication, release, remote
provisioning and physical testing retain their separate authority gates.

## Phases

- [x] **Phase 19: Gate repair, probe and CPU exception substrate** - Red canonical gate repaired first, one batched check admission, real-guest probe and fallback gate, independent interrupt oracle committed before implementation, additive `homebrew-int-1` profile with MSR/SRR/rfi, pre-fetch 0x500 delivery and reset/load lifecycle (the decrementer moved to Phase 20 by the 19-10 bench fallback) (completed 2026-12-02)
- [x] **Phase 20: Decrementer, PI, VI and SI interrupt lines** - decrementer exception (0x900, closed-form anchor, latch, SPR 22 forms, rebase seam), PI cause/mask registers, VI display-interrupt and SI level lines computed from device state, the VI 0x6C stored register and the read-only interrupt inspector, split-invariant under device-raised delivery (completed 2026-12-02)
- [x] **Phase 20.1: Physical RAM alias for data accesses on the interrupt profile (Phase 20 defect fix: the probed ISR guest faults at its first handler instruction)** (completed 2026-12-02)
- [x] **Phase 21: ISR guest, controls and installed evidence** - Original compiled ISR guest reproducing the v0.6 pixels and rumble, hand-assembled controls and planted mutants carrying delivery semantics, the `--irq` route in the two existing installed consumers, canonical inventories and public limits (completed 2026-12-03)

<details>
<summary>✅ v0.1 — v0.5 (Phases 1–15) — SHIPPED locally</summary>

Phase detail is in the milestone archives linked above.

</details>

<details>
<summary>✅ v0.6 SI standard-pad input and rumble (Phases 16–18) — SHIPPED 2026-12-02</summary>

- [x] Phase 16: Probe, device seam and SI register file (8/8 plans) — completed 2026-12-01
- [x] Phase 17: VI-clocked polling, host pad API and lifecycle (6/6 plans) — completed 2026-12-01
- [x] Phase 18: Input-driven compiled guest and installed evidence (12/12 plans) — completed 2026-12-02

Full phase detail: [v0.6 roadmap archive](milestones/v0.6-ROADMAP.md).

</details>

## Phase Details

### Phase 19: Gate repair, probe and CPU exception substrate

**Goal**: The red canonical gate is green again before any other work, the real final ISR guest is measured against the pinned producer before interrupt code exists, an independent interrupt oracle is committed before the first implementation commit, and an additive `homebrew-int-1` profile delivers the external exception to the guest at exact instruction boundaries on the model clock while every legacy profile stays byte-identical; the decrementer exception moved to Phase 20 when the hot-loop bench fell back (19-10). Devices raise no lines yet: the external line is reachable only through a private test seam.
**Depends on**: Nothing
**Requirements**: GATE-01, GATE-02, PROBE-01, PROBE-02, ORACLE-01, CPU-01, CPU-02 (DEC forms moved to Phase 20), CPU-03 (0x900 half moved to Phase 20), CPU-05 (DEC-deadline half moved to Phase 20), API-02
**Success Criteria** (what must be TRUE):
  1. Both canonical lanes (normal and ASan/UBSan) pass on main after the archived `16-GATE-DECISION.md` path is repointed in `tools/check.py`, `tools/build_si.py`, `tools/probe_si.py` and `CMakeLists.txt`; a `--preflight` path-existence check finishes in seconds and fails on a deliberately missing path; LESSONS carries the run-the-gate-after-archive-commits rule; and exactly one monotone batched `tools/check.py` admission lands the v0.6 debt (closed stage prefix embedded, SI proof hook payload parsed for `status == "passed"` and `guest_producer_invocations == 0`, new private seams enrolled) with no later edit needed in the milestone.
  2. The real final ISR guest is compiled by the pinned producer and probed with the counting rule frozen at the v0.6 close revision before any interrupt code exists; a recorded decision states it is within the cut (at most 5 semantic and 6 total new forms, at most 4 declared asm semantic forms, all privileged instructions in the admitted assembly start file, C source asm-free), or that the source was constrained first, or that a hand-assembled double ships and the compiled guest and consumer route moved to v0.8 with this roadmap updated; a hot-loop bench (legacy profiles, `homebrew-int-1` with EE=0, ISR guest; interleaved warm minima) is recorded before DEC lands; it failed the surface bound (B over A 1.377 against 1.15, 19-BASELINE.md) so DEC moved to Phase 20 by the fallback.
  3. `tools/irq_reference.py` (stdlib-only, no shared code, authored from the manual tables and the guest-source comment algorithm, hand-computed DEC literals, every project-defined rule labeled) is committed strictly before the first commit that touches interrupt code in `src/`, `include/` or interrupt tests, and the repository history shows that order.
  4. A caller can create `homebrew-int-1` (id 4, capability sum 15927 with `GC_CAP_INTERRUPT` 8192) while `homebrew-si-1`, `homebrew-vi-1`, flat and synthetic keep sums 7735, 7719, 1543 and 7 and all v0.1-v0.6 native, sanitizer and installed/relocated evidence passes byte-identical.
  5. A hand-assembled guest sees MSR/SRR0/SRR1 move through mtmsr, mfmsr, mtspr, mfspr and rfi per the sourced masks (entry SRR1 0x87C0FFFF, MSR clear 0x4EF36, rfi 0xFF73); a write setting PR, POW, SE, BE, IP, ILE or LE is refused with no mutation; with EE set, a test-seam external line enters 0x500 before the next fetch, SRR0 at the next instruction, zero ticks and zero retired instructions for entry, while every other fault stays a sticky host stop with unchanged state.
  6. The time base advances at the 1-per-12-ticks model clock; delivery is identical across partitions that cut at the boundary-reaching instruction, the EE-enable instruction, rfi and a one-instruction partition; an unacknowledged-source storm ends at the retire budget; and reset, successful load and failed operations match the private state hash (load equals reset, pads kept, allocation counts unchanged) with five-profile allocation-failure coverage passing under normal and actual ASan/UBSan.

**Plans**: 14/14 plans complete

Plans:
- [x] 19-01-PLAN.md — Repair the red canonical gate (repoint the archived gate-decision path, `--preflight` with a missing-path control, repair admission, both lanes green, LESSONS rule, post-repair baseline)
- [x] 19-14-PLAN.md — Admission contract document for the v0.7 stage rows (wave 2, directly after the gate repair, before the admission; documentation only)
- [x] 19-02-PLAN.md — The one batched `tools/check.py` admission (closed v0.6 prefix, strict hook payload parse, floor inventories, per-campaign mutant sets, per-key receipt derivations, v0.7 stage rows transcribed from the contract and enrolled inert)
- [x] 19-03-PLAN.md — Freeze the probe counting rule, write the real final-shape ISR guest, compile with the pinned producer and record the report
- [x] 19-04-PLAN.md — PROBE-01 gate decision (machine-read in fixtures, prose note), land stage 19p, apply the PROBE-02 fallback to ROADMAP and REQUIREMENTS if over the cut
- [x] 19-05-PLAN.md — Independent stdlib-only interrupt and DEC oracle `tools/irq_reference.py` committed strictly before any implementation, stage 19o
- [x] 19-06-PLAN.md — Hot-loop bench workloads and the baseline plus pre-registered decision rule against the unmodified core
- [x] 19-07-PLAN.md — Tracer: `homebrew-int-1` (id 4, sum 15927), state and private seams, mtmsr, rfi, entry and pre-fetch external delivery end to end, stage 19i
- [x] 19-08-PLAN.md — MSR and SRR forms completed (mfmsr, mfspr/mtspr SRR0/SRR1), class matrix, neighbour and legacy refusals, stage 19f
- [x] 19-09-PLAN.md — Delivery rules proved (EE gate, SRR0, masks, zero cost, level re-entry, storm bound, terminal state, sticky host faults), stage 19d
- [x] 19-10-PLAN.md — Hot-loop candidate comparison under the pre-registered rule and the `dec_decision` (proceed, or one redesign, or DEC moves to Phase 20)
- [x] 19-11-PLAN.md — Decrementer: closed-form anchor, latch, SPR 22 forms, external-first priority, seam rebase, DEC-deadline partitions, stage 19c (deferred to Phase 20: bench decision is move, not executed in Phase 19)
- [x] 19-12-PLAN.md — Split invariance of delivery (boundary, EE-enable, rfi and one-instruction partitions, wrong-split control, storm bound), stage 19s
- [x] 19-13-PLAN.md — Lifecycle and five-profile allocation coverage with a seeded state fuzz, stage 19l, and the Phase 19 close evidence

**Planning notes**:
  - Plan order: gate repair is plan one and nothing else starts before both lanes are green. The one reviewed `tools/check.py` admission follows in the same wave group, then the producer probe and gate decision, then the oracle commit, then the hot-loop bench baseline, then implementation (profile, MSR/SPR forms, delivery, DEC, lifecycle).
  - ORACLE-01 lives here, not in Phase 21, because its commit must strictly precede the first implementation commit, which occurs in this phase. Phase 20 and Phase 21 consume and extend the same oracle for the device lines and the guest; model changes after the Phase 19 commit need an explicit "model amendment" commit.
  - Phase 19 and 20 hand vectors prove their own requirements; GUEST-02 (Phase 21) consolidates them into the named inventory and mutant campaign and is not a prerequisite for either.
  - The per-mutant primary-case check, the bclr BO12, rlwimi and stwux mutants and consumer-counter controls live in the mutant harness and tests, not the gate, so the gate needs no fourth edit.
  - PROBE-01 gate decision recorded: within-cut on the first pinned compile (1 of 3), margins semantic 2, total 3, declared-assembly semantic 1; three new semantic forms (rfi, mtmsr, mtspr DEC; the DEC form is exercised in Phase 20 after the bench fallback moved the decrementer), all declared assembly, none emergent from compiled C, so the compiled guest and the `--irq` route stay in v0.7 (machine-read in `fixtures/irq-probe/gate-decision.json`, stage 19p landed).
  - If the probe forces the fallback, CPU, PI and device phases keep their hand-assembled evidence; GUEST-01 and the PKG-01 consumer route move to v0.8 and Phase 21 shrinks accordingly. The bench fallback was taken (19-10, `dec_decision: move`): CPU-04 and the DEC halves of CPU-02, CPU-03 and CPU-05 moved to Phase 20, and this roadmap and traceability were updated.

### Phase 20: Decrementer, PI, VI and SI interrupt lines

**Goal**: The decrementer exception (SPR 22 forms, closed-form anchor against the model clock, one latched request, 0x900 entry after external, test rebase seam) lands first, taken over from Phase 19 by the bench fallback. Then real devices raise the external line: a guest can read and mask PI cause bits, take a 0x500 exception when an unmasked VI display interrupt or SI transfer/read-status condition is asserted, and a host or test can read the resulting state through a read-only inspector, with every line computed from existing device state, never stored.
**Depends on**: Phase 19
**Requirements**: CPU-04, PI-01, PI-02, VI-01, API-01
**Success Criteria** (what must be TRUE):
  1. On `homebrew-int-1`, 32-bit reads of PI cause (0xCC003000) and mask (0xCC003004) return the SI bit 0x8 and VI bit 0x100 per the literal table with documented project-defined write semantics, while other widths, holes and the same addresses on every legacy profile fault exactly as before with no state change.
  2. A hand-assembled guest takes 0x500 exactly when (PI cause & mask) is nonzero and EE is set: the VI line is the OR over DI0-DI3 of (status & enable) and the SI line is (RDST & mask) or (TCINT & mask); a masked or disabled source never vectors, an asserted unacknowledged source re-enters after rfi (level, not edge), acknowledging at the source clears the line, status sets whether or not enabled, and no new queue or stored derived line exists.
  3. The VI 0x6C register reads and writes as a stored 16-bit value (mask 0x0001, reset 0, no timing effect) on the new profile only, with the Dolphin-versus-libogc reset conflict recorded and legacy profiles unchanged.
  4. `gc_read_interrupt_state` returns the frozen 56-byte read-only struct (capability checked before the size field, whole struct written, MSR, SRR0, SRR1, DEC, PI cause and mask, pending bits and taken counters) and refuses wrong capability, size and null arguments with no state change; no host injection API and no new `gc_stop` value exist; it has named consumers in native tests.
  5. Device-raised delivery matches `tools/irq_reference.py` and is identical across partitions 1/17/4096/random at nominal and reprogrammed (HLW 342, short field) timing, with the one-boundary-per-call static assertion intact, a wrong-split control failing, and every single-source or conflicting item (cause write semantics, bit 16, DI target width) labeled project-defined or hardware-unverified.
  6. The decrementer obligations moved from Phase 19 hold: DEC reads and writes through mtspr/mfspr (SPR 22), a DEC expiry enters 0x900 before the next fetch with external first, one latched request that a DEC write does not cancel, no second slicing deadline, delivery identical across partitions that cut at the DEC-deadline instruction, `int_dec_api` stage row 19c passing, and the DEC half of the `tools/irq_reference.py` scenarios matched.

**Plans**: 8/8 plans complete

Plans:
- [x] 20-01-PLAN.md — Hot-loop overhead: committed verdict tool for the frozen rule, exact int_isr drift check, reproduction of the 1.377, diagnosis and capability-split fix (at most two attempts), `overhead_decision` line
- [x] 20-02-PLAN.md — Decrementer: guest-level oracle rows (model amendment), closed-form anchor, latch, SPR 22 forms, 0x900 entry with external first, sign-bit refusal, seam rebase, settled hash and snapshot, `int_dec_tracer`
- [x] 20-03-PLAN.md — Post-DEC hot-loop re-measure and decision, `tests/int_dec_api.c` with the ten floors and DEC-deadline partitions, stage 19c (completes CPU-02 to CPU-05)
- [x] 20-04-PLAN.md — PI cause and mask rows on the new profile only, VI and SI lines derived from device state, stored mask in hash and snapshot, header comment rewrites, three tracer cases
- [x] 20-05-PLAN.md — VI 0x6C stored 16-bit register on the new profile only, `gc_read_interrupt_state` with the frozen 56-byte layout, two tracer cases
- [x] 20-06-PLAN.md — Oracle device-line catalog (model amendments): VI and SI schedule closed forms with brute force, line and split scenarios, label registry, REQUIRED sets for 20l and 20n
- [x] 20-07-PLAN.md — `tests/int_lines_api.c` with the ten floors, device-line split invariance at nominal and reprogrammed timing, both controls, label table, stage 20l (completes PI-01, PI-02, VI-01)
- [x] 20-08-PLAN.md — `tests/int_state_api.c` with the five floors and named consumers, stage 20n (completes API-01), final hot-loop measurement and Phase 20 close evidence

**Planning notes**:
  - Plan order is overhead fix and bench, decrementer, device lines, VI 0x6C and the inspector, the oracle catalog, then the two stage test files; a stage file lands complete in one plan because its marker turns the stage on, so earlier plans prove behavior with tracer cases in existing reports.
  - The first plan of this phase is the decrementer (CPU-04 and the DEC halves of CPU-02, CPU-03, CPU-05), carried over from Phase 19 by the 19-10 bench fallback; it keeps the pre-registered cost evidence in `19-BASELINE.md` as its starting point and must re-measure the hot loop after landing.
  - Lines are recomputed from device state at the delivery check; the decrementer is the only latched request. PI cause/mask registers are derived mirrors, not stored copies.
  - New write paths (PI, 0x6C, the inspector) extend the existing private state-hash, allocation-failure and fuzz seams from Phase 19 rather than adding new ones.

### Phase 20.1: Physical RAM alias for data accesses on the interrupt profile (Phase 20 defect fix: the probed ISR guest faults at its first handler instruction) (INSERTED)

**Goal**: The probed ISR guest (`fixtures/irq-probe/probe.elf`, byte-identical) runs to completion on `homebrew-int-1` instead of memory-faulting at its first handler instruction. Exception entry runs with address translation off, so the guest's `rA=0` low-address scratch saves and state block (0x80000A00 physical alias) must reach RAM; the machine currently decodes only the cached 0x80000000, uncached 0xC0000000 and hardware 0xCC000000 windows. Defect found while planning Phase 21; no Phase 19 or 20 test ran the real guest.
**Requirements**: none new (defect fix to the Phase 19/20 substrate; no requirement closes here)
**Depends on:** Phase 20
**Success criteria** (what must be TRUE):
  1. A physical RAM alias for data accesses below RAM size exists on the interrupt profile only, inside the existing cold slow paths; the fast path, every legacy capability sum (7, 1543, 7719, 7735) and the 15927 sum are unchanged, and legacy profiles fault at low addresses exactly as before.
  2. The rule is project-defined and hardware-unverified: it is labeled, covered by a hand-assembled test whose expected values come from the oracle (a `model amendment` commit first), with negative controls, and the probed guest runs to completion with no stop and no storm.
  3. The frozen hot-loop verdict rule is re-run after the `src/` change and passes (or the phase stops with a checkpoint); both canonical lanes are green; `tools/check.py` and `fixtures/original-sum.json` are unchanged.
  4. The phase records the Phase 21 handoff facts: the probed guest never raises an SI interrupt (it never writes SICOMCSR), so SI delivery stays proven by hand controls only; the scratch feasibility evidence is recorded as planning evidence, not oracle input.
**Plans:** 3/3 plans complete

Plans:
- [x] 20.1-01-PLAN.md — Oracle model amendment (alias rule, rows, tags, label `mem_phys_alias_data_words`, rejected mutants) first, then four alias cases in `tests/int_api.c` recorded red against the unpatched source, and the rule record for Phase 21
- [x] 20.1-02-PLAN.md — The bounded low-address word alias in the two cold slow paths of `src/machine.c`, int_api green, scratch evidence (pre-fix control, real guest to completion under 4096 and 17 partitions, eight mutants), both canonical lanes
- [x] 20.1-03-PLAN.md — Frozen hot-loop verdict re-run on the patched tree (`20.1-BENCH.md` with its own decision line), phase close evidence, lessons

### Phase 21: ISR guest, controls and installed evidence

**Goal**: A consumer holding only the installed header and archive can replay the v0.6 pad tape into an original compiled ISR guest that owns the XFB flip and acknowledges VI by interrupt (it clears the SI source bit by a PI-mask store but never writes SICOMCSR, so SI delivery is exercised by controls and mutants), and read back the same pixels and rumble, while hand-assembled controls and planted mutants, not the guest, carry the proof of delivery semantics and every project-defined interrupt item and limit is stated exactly.
**Depends on**: Phase 20
**Requirements**: GUEST-01, GUEST-02, PKG-01, PKG-02, PKG-03
**Success Criteria** (what must be TRUE):
  1. An original ISR guest, admitted with source, recipe, producer, product and independent ancestry (no libogc, SDK or protected content, literal oracle committed before admission), clears the SI source bit by a PI-mask store and VI by exact constant DI stores, owns the XFB flip and uses a DEC timeout in place of the busy-wait limit; native tests match every v0.6 pixel field and the rumble output to the literal tape, and the record labels it an integration smoke, not proof of delivery semantics. The guest never writes SICOMCSR, so it never raises an SI interrupt: SI delivery is proven by the hand-assembled controls and planted mutants only, and the guest record, the profile document and this roadmap say so.
  2. At least 15 hand-assembled unit controls and the planted mutants (ee_gate, vector_offset, srr0_off4, srr1_restore, rfi_no_msr, mask_polarity, edge_vs_level, dec_reload, prio_swap and others) are each detected by a named primary case enforced per mutant inside the campaign, with an unmutated control and no timeout counted as detection; a starved-ISR hang guard stops at the retire budget and a wrong-profile guest is refused with unchanged state.
  3. The same two installed/relocated consumer builds gain an `--irq` route that replays the tape under ISR delivery with three partitions plus a wrong-split control; receipts carry `irq_output` and equality with the v0.6 guest's output, a per-counter negative control fails for each consumer-reported counter, legacy routes and goldens are unchanged, and no third consumer build exists.
  4. Canonical offline normal and actual ASan/UBSan checks include named interrupt inventories, five-profile allocation-failure coverage, one seeded interrupt-state fuzz with controls and split-invariance properties without rebuilding the guest; the cost bound is stated as warm minima plus an explicit gated cold budget, with compile-only mutant parallelism and no new cache, dependency or matrix cell.
  5. Public documents add `docs/homebrew-int-profile.md` and scoped narrowing of the "no interrupts" lines in the VI/SI/deviation docs (phrase gates updated in the same plan as the behavior), label every single-source or conflicting hardware item, record a corrected libogc first-contact list (no `PAD_Init` or `SYS_Init` claim; SPRG and BAT/MMU still missing), refresh the LibFuturo gaps and state that v0.8 is AI audio.

**Plans**: 10/10 plans complete

Plans:
- [x] 21-00-PLAN.md — The one owner-authorized `tools/check.py` admission (decision G-01): the documentation phrase-damage control damages a one-word stage phrase for real so stage 21d can land green, and the Phase 19 WR-01 tape-digest cross-check raises on any nonzero oracle exit except the precise unknown-flag outcome before stage 21g; negative controls and three planted mutations, one commit with the `source_sha256` admission, tables and pin unchanged, the admission commit recorded for every later guard
- [x] 21-01-PLAN.md — Oracle model amendments (`--tape-digest`, ISR guest handler counters with SI derived as 0, unit-control gaps, guest helper rows), the floor map, and the pre-registered bench and cost bounds
- [x] 21-02-PLAN.md — `tests/irq_unit_api.c` with the 17 contract floors, CMake and sanitizer wiring and the pin line, landing stage 21u complete
- [x] 21-03-PLAN.md — Tracer first: byte-identical `fixtures/irq/` copies, scratch output and one run to completion with oracle counters, `tools/build_irq.py` offline tool and self-test, compile replay equal to the probe product (no marker)
- [x] 21-03.1-PLAN.md — Guest revision (owner decision R-01, reopens D-01 once): the flip table is indexed by the frame word so all 19 fields equal the v0.6 digest, one re-probe with the pinned compiler and a re-decided gate record, a separate `model amendment` for the oracle's flip-table derivation first, `fixtures/irq/` copies and pins re-synced with a byte-equal replay, no gate file touched
- [x] 21-04-PLAN.md — `--irq` route in the installed consumer and `tests/irq_guest_api.c` (six floors, two exit-42 controls), proven on scratch output with a marker-guarded CMake block
- [x] 21-05-PLAN.md — `tools/package_check.py` irq runs and per-counter controls, admission marker written last with the pin, both lanes green, API-01, GUEST-01 and PKG-01 closed together (stage 21g)
- [x] 21-06-PLAN.md — `tools/irq_mutants.py` with exactly the 15 gate names and per-mutant primary-case enforcement, cold and warm cost recorded (stage 21m)
- [x] 21-07-PLAN.md — Non-gating `int_guest` bench workload with the pre-registered bound, warm and cold cost against the registered budgets, interrupt inventory mapping table (PKG-02)
- [x] 21-08-PLAN.md — `docs/homebrew-int-profile.md`, scoped narrowing of the no-interrupts lines, README, header decision, close record (stage 21d, PKG-03)

**Planning notes**:
  - Fallback: if Phase 19's PROBE-02 decision moved the compiled guest to v0.8, GUEST-01 and the PKG-01 `--irq` consumer route move with it; this phase then shrinks to the hand-assembled controls and mutants (GUEST-02), canonical inventories (PKG-02) and public documents (PKG-03), and the roadmap and traceability are updated.
  - Owner decision G-01 (2026-12-03): exactly one minimal `tools/check.py` admission (plan 21-00, first in the phase) repairs the stage 21d phrase-damage control, which cannot damage the one-word phrase `spec-derived`, and folds in Phase 19 review item WR-01. This amends the "no later gate edit" property for that one admission only; the gate files are frozen again afterwards and the milestone admission count of `fixtures/original-sum.json` becomes three.
  - Cuts kept from earlier milestones: no third consumer build, no new dependency or cache, mutant campaigns stay compile-only and out of ctest or use serial resource locks, and a timeout is never a detection.
  - Re-probe if the guest source changes after the Phase 19 gate decision (the v0.5 and v0.6 lesson).
  - Owner decision R-01 (2026-12-03): plan 21-04's executor found field 19 of the admitted guest on buffer B where the v0.6 digest expects A (the handler flips by frame word parity and the ninth DI0 raise falls at the end of field 18); the guest is revised once (sixteen-set flip table indexed by the frame word), re-probed and re-decided by plan 21-03.1, inserted before 21-04; the frozen check and every gate file stay untouched.

## Progress

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 19. Gate repair, probe and CPU exception substrate | 14/14 | Complete    | 2026-12-02 |
| 20. PI, VI and SI interrupt lines | 8/8 | Complete    | 2026-12-02 |
| 20.1. Physical RAM alias for data accesses on the interrupt profile | 3/3 | Complete    | 2026-12-02 |
| 21. ISR guest, controls and installed evidence | 10/10 | Complete    | 2026-12-03 |

## Rolling Horizons

Refreshed 2026-12-02 at v0.7 kickoff from the [v0.7 synthesis](research/v0.7-SYNTHESIS.md)
and LESSONS.md; v0.6 shipped 2026-12-02.
Horizons are direction, not commitments: no phase numbers or requirement mappings
until a milestone is selected through the saved fan-out protocol. Each milestone
refreshes this section. Local sequencing steps are not a product ceiling.

### Near term (next one to three milestones)

- **v0.8 AI DMA audio without DSP execution:** a lazy closed-form AI clock, AI registers
  in the DSP block, no DSP microcode execution; an AI interrupt would reuse the v0.7 PI line
  substrate. Inherits the compiled ISR guest and `--irq` route if the v0.7 probe fallback fires.
- **v0.9 GX clear and EFB-to-XFB copy:** smallest honest FIFO/command slice that draws
  through VI; RGB-to-YUV encode has no hardware-measured source, so the encode is labeled
  project-defined and scoped to exact EFB RGB, copy semantics and neutral anchors.
- **v0.10 libogc boot target:** for example a Zlib-licensed controller-test homebrew after
  license verification, plus EXI SRAM/RTC and the DSP mailbox handshake that `SYS_Init`
  needs (including `PAD_Init` first-contact behavior); admit libogc/devkitPPC producer
  samples only for services actually exercised.

### Mid term

- Broader Gekko behavior against independent expectations: FPU and paired-single,
  BAT/MMU translation, cache visibility and scheduling, wider integer coverage.
- Performance: decoded-instruction cache or other measured improvements, justified
  by a correct benchmarked workload and the non-gating A/B baseline.
- Cost discipline: serial-lane and cold-cache canonical cost exceeded the v0.6 +8 s bound
  (owner accepted the warm-cache reading); revisit the bound or cut cold cost before the
  next large inventory lands.

### Long term

- Separately selected firmware/boot and DI/disc routes with lawful inputs, exact retail
  profiles when relevant, and explicit media identities and errors.
- EXI cards, SRAM/RTC, host durability and identity-checked snapshots.
- A useful host frontend, optional contract-preserving bridges (libretro, LibFuturo
  when a current contract and installed consumer exist), other hosts and hosted CI.
- Hardware-capture qualification where an owner decision and physical access exist; it
  would also settle the SI timing items labeled hardware-unverified.

Research horizons in [SUMMARY.md](research/SUMMARY.md) do not authorize these.
LibFuturo adoption remains unqualified: its current input contract has no analog
axes, port identity or rumble output, so a GameCube route needs a separately
authorized contract change. Publication, license and release stay separate gates.
