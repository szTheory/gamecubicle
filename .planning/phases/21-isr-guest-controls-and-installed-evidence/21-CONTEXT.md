# Phase 21: ISR guest, controls and installed evidence - Context

**Gathered:** 2026-12-02
**Status:** Ready for planning

<domain>
## Phase Boundary

Close milestone v0.7. Admit an original compiled ISR guest and replay the v0.6 pad tape through it under interrupt delivery on `homebrew-int-1` (GUEST-01); consolidate hand-assembled unit controls and the planted-mutant campaign that carry the delivery semantics (GUEST-02); add the `--irq` route to the same two installed/relocated consumer builds, which also closes the installed half of API-01 (PKG-01); state the canonical inventories, interrupt-state fuzz and cost bound (PKG-02); and publish the interrupt profile document with the scoped narrowing of the "no interrupts" lines (PKG-03).

This phase adds no new hardware behavior. `src/` and `include/` are expected to stay unchanged: Phase 19 and 20 landed the substrate (profile id 4, `GC_CAP_INTERRUPT` 8192, sum 15927; DEC, PI cause/mask, VI/SI lines, VI 0x6C, 56-byte `gc_read_interrupt_state`). A needed `src/` change is a defect report against Phase 20, not a plan task, and re-opens the cap sums and the probe.

</domain>

<decisions>
## Implementation Decisions

### Locked inputs (owner/milestone decisions and landed evidence; verified against the repo, not re-derived)
- **L-01:** Profile `homebrew-int-1` (id 4, capability sum 15927); legacy sums 7735/7719/1543/7 are unchanged and must stay so. DEC, PI cause/mask, VI/SI lines, VI 0x6C and the 56-byte inspector are landed and verified (20-VERIFICATION.md, status passed). No host injection API and no new `gc_stop` value exist and none is added.
- **L-02:** Stages 19p, 19o, 19i, 19f, 19d, 19s, 19l, 19c, 20l, 20n are landed and pinned in `fixtures/si-stages.txt`. Rows 21u, 21g, 21m, 21d are pre-enrolled, inert until their marker file exists, with names fixed by `.planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-ADMISSION-CONTRACT.md` (a plan may add floor names or phrases, never drop or rename). Landing order is 21u, 21g, 21m, 21d (21g, 21m, 21d each require only 21u).
- **L-03 (amended by G-01):** `tools/check.py` and `fixtures/original-sum.json` are frozen again after exactly one owner-authorized admission, taken by plan 21-00 before any other plan of this phase (see Owner decision G-01 below). Before that admission and after it, a need to edit them is reported as a defect; no plan other than 21-00 edits either file. `tools/package_check.py`, `consumer/main.c`, `CMakeLists.txt`, tests, tools and docs are not frozen.
- **L-04:** `tools/irq_reference.py` changes only in separate commits whose subject starts `model amendment`. Expected-result ancestry stays independent of `src/`.
- **L-05 (hazard to design around):** DI0/DI1 reset ENABLED in the VI profile (oracle label `vi_di_reset_enables`). A guest that unmasks the PI VI bit and acknowledges only the source it programmed gets a DI1 interrupt at the first frame wrap (5,405,400 retired instructions), and an unacknowledged DI1 storms. The ISR guest must program and acknowledge DI0 and DI1 (and disable DI2/DI3) before storing the PI mask and enabling EE, and the ISR must acknowledge all four DI registers by exact constant stores.
- **L-06:** The hot-loop bench rule is frozen (`20-BENCH.md`, `tools/bench_verdict.py`: thresholds, A-side baseline 783b47c, retired-work equality check). The per-fetch device-line derivation with EE set and a nonzero PI mask is unmeasured by the frozen workloads (they drive `int_isr` from the test line). Phase 21 either measures it (D-12) or states it stays unmeasured.
- **L-07:** No protected content (firmware, games, SDKs, libogc) is committed; the guest and all controls are original, hand-assembled or compiled by the pinned producer from original source, each with independent expected-result ancestry. Public documents are self-contained with public citations and no personal paths.
- **L-08:** Compiled guest is an integration smoke. Delivery semantics are proven by hand-assembled controls and planted mutants; "same pixels" alone is never the proof. Compile-only mutant parallelism, a timeout is never a detection, no third consumer build, no new dependency, cache or matrix cell.
- **L-09:** The probe gate decision stands: within-cut on the first pinned compile (`fixtures/irq-probe/gate-decision.json`; margins semantic 2, total 3, declared asm semantic 1), so the compiled guest and the `--irq` route stay in v0.7. The producer is the pinned zig 0.17.1 aarch64-macos; offline checks run it zero times.

### ISR guest (GUEST-01)
- **D-01:** Admit the probed draft unchanged: copy `fixtures/irq-probe/guest.c`, `start.s`, `link.ld` byte-for-byte to `fixtures/irq/` (names `irq_guest.c`, `start.s`, `link.ld`); never move or edit the probe copies, because row 19p digest-binds them. Because the admitted bytes equal the deciding bytes, no re-probe is needed; any byte change forces a re-probe and a new decision record (the v0.5 and v0.6 lesson). The "draft, not admitted" header comment stays, as in the v0.6 precedent, and `admission.json` rights text says so. — **Reversibility:** costly — source digests, the fixture ELF size/digest, oracle literals and consumer constants all bind these bytes.
- **D-02:** Guest design is the draft's: thin branch-free 0x500 handler (two scratch registers through fixed low-memory words, no CR/LR/CTR), ISR owns the XFB flip from a flip table, SI acknowledged by a constant PI-mask store clearing source bit 0x8 (main loop restores mask 0x108 after its unchanged v0.6 status/INBUF reads), VI acknowledged by exact constant stores to all four DI high registers (DI0 `0x1001`, DI1 `0x1107`, DI2/DI3 disabled), 0x900 DEC timeout handler replaces the busy-wait limit, entry-state bytes are not recorded by the guest. All privileged forms live in `start.s`; C source is asm-free.
- **D-03:** Expected results are a literal oracle committed before the admission commit: pixels equal the v0.6 literals (same tape, same display), rumble equals the v0.6 rumble literals, and the handler counters (VI, SI, DEC, spurious, external entries, frame word) come from a `tools/irq_reference.py` model amendment that also adds `--tape-digest` (printing the digest `irq_output_expected` in `tools/check.py` already consumes). Counters are derived by the oracle from the algorithm comment and hand counting, never read from a run of the guest or `src/`.
- **D-04:** Build/admission tooling is `tools/build_irq.py` modeled on `tools/build_si.py` (copy the mechanism, not an import: small flat deps) with hooks `--prepare`, `--generate-outputs`, `--check`, `--self-test` (patterns `IRQ_PROOF_PASS {json}`, `IRQ_BUILD_SELFTEST_PASS cases=N`; payload `status == "passed"` and `guest_producer_invocations == 0` offline), `fixtures/irq/admission.json` (source, recipe, producer, product and oracle digests, rights text, `product.sha256` for `irq.elf`), `generated/irq.elf`, `generated/irq_fixture.h`, `irq-proof.json`, and `tests/irq_guest_api.c` with floors `irq_guest_layout`, `irq_guest_pixels`, `irq_guest_rumble`, `irq_guest_cross_guest_equal`, `irq_guest_split_invariance`, `irq_guest_controls` and controls `--wrong-byte` (`IRQ_GUEST_WRONG_BYTE`) and `--wrong-split` (`IRQ_GUEST_WRONG_SPLIT`). The record labels the test an integration smoke, not delivery proof.
- **D-05 (landing discipline):** The 21g marker `fixtures/irq/admission.json` switches on the gate hooks, the ctest, the package names and the `irq_output` receipt key all at once, so it is written LAST: only after `tools/build_irq.py`, `tests/irq_guest_api.c`, the consumer `--irq` route and the `tools/package_check.py` irq runs all exist and pass. Earlier plans prove behavior with the offline build tool, tracer cases and local runs that do not create the marker (the Phase 20 stage-file lesson). Append `21u`, `21g`, `21m`, `21d` to `fixtures/si-stages.txt` one at a time in that order, each in the plan that lands the row.

### Controls and mutants (GUEST-02)
- **D-06:** `tests/irq_unit_api.c` (row 21u, ctest `irq_unit_api`, marker lands complete in one plan) carries the 17 contract floors (at least 15 controls): `irq_unit_ee0_no_delivery`, `irq_unit_ee_set_with_pending`, `irq_unit_vector_ext`, `irq_unit_vector_dec`, `irq_unit_srr0_next_instr`, `irq_unit_srr1_msr_roundtrip`, `irq_unit_rfi_target_alignment`, `irq_unit_level_ack_missing`, `irq_unit_level_ack_one_of_two`, `irq_unit_dec_edge`, `irq_unit_mask_off`, `irq_unit_ext_over_dec`, `irq_unit_reset_state`, `irq_unit_split_invariance`, `irq_unit_late_enable_hang_guard`, `irq_unit_starved_isr_guard`, `irq_unit_wrong_profile_refusal`; `--wrong-result` exit 42 tag `IRQ_UNIT_WRONG_RESULT`. Guests are hand-assembled words with oracle-tagged literals (`reference` pair with `tools/irq_reference.py`), each expected value traced to the oracle or the manual tables, not to `src/` or to Phase 19/20 test code. Hang guards stop at the retire budget (never a wall-clock timeout); the wrong-profile control runs a guest on a legacy profile and checks refusal with unchanged state.
- **D-07:** `tools/irq_mutants.py` (row 21m, marker complete in one plan) is a compile-only campaign copied in design from `tools/si_mutants.py` (scratch tree copy, unmutated control first, exact-once source replacement per mutant, build, run with a timeout, record first failing case; a timeout, build error, crash or survivor is never a detection; cache written only for a fully detected campaign; `GC_...` fresh override as in si_mutants). Required set is fixed by the gate: `unmutated_control`, `ee_gate`, `vector_offset`, `srr0_off4`, `srr1_restore`, `rfi_no_msr`, `mask_polarity`, `edge_vs_level_ext`, `level_vs_edge_dec`, `dec_reload`, `prio_swap`, `entry_keeps_ee`, `ack_not_cleared`, `delivery_late`, `refused_state_leak` (14 planted plus control; extra mutants may be added only as a superset). Each mutant has a NAMED primary case (an `irq_unit_*`, `int_*` stage case or guest floor) and the campaign enforces per mutant that the first failure is that case, not merely any failure. Runs serially after the 18m campaign, isolated, timeout 900, output `SI_MUTANTS_LINE` shape validated against the 21m set only, receipt key `irq_mutants` beside unchanged `si_mutants`. Mutate only the scratch copy of `src/`; `git diff` of the working tree is empty after a run.
- **D-08:** Which executables each mutant builds (only the stage tests it needs, to keep cost down) and which source line each mutation edits is Claude's discretion within D-07, provided every mutant is detected by its named primary case against an unmutated control that passes. Mutant parallelism stays compile-only.

### Installed `--irq` route (PKG-01, API-01)
- **D-09:** Add `--irq <irq.elf> <partition>` to `consumer/main.c` beside `--vi`, `--pad`, `--surface`, `--compiled`, mirroring `--pad`: same tape, same four-port drive and rumble comparison code where reusable, profile `homebrew-int-1`, partitions `nominal`, `fine`, `mixed` (three) plus `wrong` (wrong-split control that must fail with an exact line and exit 1), argument/open/size/load failures exit 2 with `CONSUMER_INPUT_FAIL route=IRQ reason=...`. A pass line `CONSUMER_PASS route=IRQ profile=homebrew-int-1 partition=... fields= bytes= fnv1a64= rumble_fnv1a64= ...` plus the consumer-reported counters. The route uses only the installed header and archive; it is added to the same initial and relocated consumer builds (`consumer_builds == 2`); legacy routes, goldens and the surface PGM stay unchanged; no new public symbol (archive exports unchanged against Phase 20). — **Reversibility:** costly — the line format is parsed by `tools/package_check.py` and bound into the receipt.
- **D-10:** The route calls `gc_read_interrupt_state` from the installed header: a reset-state read, a wrong-size refusal and a NULL refusal with byte-for-byte unchanged output, and a post-run read whose counters (taken external and decrementer entries, pending bits, MSR/SRR state per the frozen layout) are printed and compared with oracle literals. This is the second named consumer API-01 requires and discharges Phase 20 review IN-05 (consumer half; README/docs half is D-14).
- **D-11:** `tools/package_check.py` gains the irq runs (initial and relocated: three partitions, `wrong`, `palette`-style raw-result flip, wrong-profile load, starved-ISR guard, argument/open/size/load controls initial-only) and emits receipt key `irq_output` equal to the independent derivation (`check.irq_output_expected`, the pad derivation, with `--tape-digest` once amended), so cross-guest equality means: irq digests equal the independent v0.6 literals and the v0.6 `pad_output` receipt in the same run. Names noted only when asserted in both stages: `initial_irq`, `relocated_irq`, `irq_native_inventory`, `irq_offline_generation`, `irq_fixture_identity`, `irq_output_identity`, `irq_cross_guest_equal`, `irq_wrong_split_refused`, `irq_wrong_profile_refused`, `irq_starved_isr_guarded`, `irq_partition_replay`, `irq_counter_control`. `irq_counter_control` is a per-counter negative control: for each counter the consumer reports, the verifier shows that a changed value in that field alone is rejected with that field named (counters are the consumer's own report; docs say so, as for the v0.6 counters). Planners verify that the frozen `check.validate_package_receipt` already accepts exactly these names and key (it was admitted for them) before writing code; a mismatch is a defect to report, not a gate edit.
- **D-12 (API-01):** API-01 moves from Partial to Complete in REQUIREMENTS.md traceability only when the installed `--irq` route has read the inspector in both installed builds and the receipt shows it (the same moment PKG-01 completes). It stays Partial otherwise.

### Hot-loop cost of the real ISR guest (measurement)
- **D-13:** Measure it, non-gating, without moving any frozen threshold: add the admitted ISR guest as an extra workload to the bench harness (new workload name; the frozen five rules and the verdict tool's existing workloads are untouched), run under the same procedure (at least 6 interleaved invocations of 15 samples, A/A in the same sitting, same-tree `int_ee0`/SI-guest comparison), with a bound pre-registered in `21-BENCH.md` BEFORE the sitting (default: per-instruction cost at most 1.5 times the same-tree `int_ee0`, matching rule 5's style) and an exact check that device-raised entries (not test-line entries) occurred. If adding the workload would force a change to `tools/bench_verdict.py` rules 1-5 or its A-side check, do not change the tool: report raw pooled minima and state that the per-fetch device derivation stays unmeasured by the frozen verdict. Either outcome is stated in the close record. A `CMakeLists.txt` edit forces the next lane run cold: label cold rounds.

### Inventories, fuzz and cost (PKG-02)
- **D-14 (amended by G-01):** No new gate rows, no stage-row, name, floor, tag or pin change, and no `check.py` edit beyond the one owner-authorized admission of plan 21-00. PKG-02 is closed by (a) the named inventories of rows 19i-20n and 21u/21g (already enrolled), (b) a table in `docs/qualification.md` mapping each interrupt inventory name to its test file and stage, (c) the landed seeded fuzz `int_life_state_fuzz` (Phase 19, 200 episodes, non-vacuity gates) and five-profile allocation coverage `int_life_alloc_failure_five_profiles`, accepted as satisfying the fuzz and allocation clauses once a mapping table shows each required property (controls, split invariance, no guest rebuild) is met; a second fuzz is added only if the mapping finds a gap, and then in `irq_unit_api` (not a new file), and (d) the cost statement below. Cost bound: warm minima of both canonical lanes against the Phase 19 post-repair baseline (`19-BASELINE.md`), plus an explicit gated cold budget (cold = first run after a build-file or new-test edit), with mutant campaign cost reported cold and warm (cache), compile-only parallelism, no new cache, dependency or matrix cell. Numbers come from measured runs in this phase, with load recorded.

### Public documents (PKG-03)
- **D-15:** Add `docs/homebrew-int-profile.md` with exactly the nine contract headings (Scope and non-claims, Exception model, Registers and forms, Lines and PI, Oracle and independence, Project-defined choices and conflicts, Verification inventory, libogc first contact, Sources) and the six contract phrases (`spec-derived`, `hardware-unverified`, `rule-following, not hardware accuracy`, `delivery latency zero is a project rule`, `no libogc or retail compatibility claim`, `only external and decrementer exceptions vector`). Content is limited to what cited public sources say plus labeled project rules; no new hardware claim.
- **D-16:** Narrow, do not delete, the "no interrupts" lines using wording the frozen gate already accepts as alternatives: `no SI interrupt delivery on homebrew-si-1 or earlier profiles` (SI docs: `docs/si-deviations.md`, `docs/qualification.md`, SI header) and `no interrupts on homebrew-vi-1 or earlier profiles, no audio or PAL` (VI doc, `docs/homebrew-vi-profile.md` and the video phrase set). Also update `docs/homebrew-si-profile.md` (lines 25, 145), `docs/homebrew-profile.md` (flat profile interrupt note), `docs/libfuturo-fit.md` (line 36 gap list) and the `docs/si-deviations.md` "Interrupt re-run in v0.7" section (now run, with the evidence). Phrase gates and behavior ship in the same plan, and `check.py --build-dir build` is run after each docs edit.
- **D-17:** Deviation and conflict list must include: DEC sign-bit-write refusal (a write with bit 0 set stops the machine, including writing back a value just read; review IN-01), DEC write does not cancel a latched request, PI cause/mask write semantics and bit 16, the VI 0x6C reset conflict (libogc 0 versus Dolphin 1), VI DI0/DI1 reset-enabled and the guest corollary (L-05), DI target width, entry/rfi masks, zero-latency delivery, only 0x500 and 0x900 vector, SPRG and BAT/MMU absent. Every single-source or conflicting item is labeled project-defined or hardware-unverified, citing the existing `20-ORACLE-SOURCES.md`/`19-ORACLE-SOURCES.md` public sources.
- **D-18:** libogc first-contact list is corrected: no `PAD_Init` or `SYS_Init` claim; SPRG and BAT/MMU still missing. State that v0.8 is AI audio without DSP execution (it reuses the PI line substrate) and refresh the LibFuturo gap list (`docs/libfuturo-fit.md`). README gains a short interrupt-profile section naming `gc_read_interrupt_state` and the `--irq` route (review IN-05 docs half).

### Claude's Discretion
- Plan count, ordering and sizing (recommended order: oracle `--tape-digest` and guest-counter model amendment; `irq_unit_api` stage 21u; guest sources, `build_irq.py`, `irq_guest_api` and the consumer/package route with the marker written last for 21g; mutant campaign 21m; docs, inventories, cost and bench for 21d and close).
- Internal layout of `tools/build_irq.py`, `tools/irq_mutants.py`, the mutant-to-primary-case table, test names beyond the frozen floors, consumer counter set and field names, fixture byte-size constants.
- How `build_irq.py` and the consumer share tape/drive code with the v0.6 route (copy small mechanisms rather than add a dependency).
- Wording of document prose beyond the required headings, phrases and the items in D-17.

### Owner decision G-01 (2026-12-03): one minimal gate admission
- **G-01:** The owner authorized exactly one minimal, batched edit to `tools/check.py` plus the matching `source_sha256` admission in `fixtures/original-sum.json`, taken by plan 21-00 first in the phase. This amends L-03 and GATE-02's "no later edit" property for this one admission only; the milestone then returns to frozen. The edit contains exactly two fixes and nothing else: (1) the documentation phrase-damage control (`docs_controls`) damages a single-word landed-stage phrase by a real deterministic mutation, because `IRQ_PROFILE_PHRASES[0]` is the one-word phrase `spec-derived`, the old damage (drop the last word) leaves it unchanged, and stage 21d could therefore never land green (defect found by the Phase 21 plan checker on 2026-12-03); (2) Phase 19 review WR-01: the `--tape-digest` cross-check in `irq_output_expected` raises on any nonzero oracle exit except the precise unknown-flag outcome, and that tolerance exists only while stage 21g has not landed. No stage row, name, floor, tag, pin or hook is changed. After plan 21-00 every guard in this phase compares `tools/check.py` and `fixtures/original-sum.json` with the admission commit recorded in `21-00-SUMMARY.md` (`admission_commit:` line), never with a bare HEAD, and the milestone's admission count of `fixtures/original-sum.json` is three (19-01 repair, 19-02 batched, 21-00 owner-authorized).

### Deferred in this phase (recorded, not planned)
- `tools/check.py` WR-01 hardening (Phase 19 review) is no longer deferred: Owner decision G-01 folds it into the one admission of plan 21-00.
- Phase 20 review IN-03 (`intr_pending` test mirror) and IN-04 (dead PI branches, `dec_armed` reserved): `src/` is closed; leave as noted.
- Auto-decided, reopen only on evidence: the ISR guest stays byte-identical to the probed draft (D-01); reopen if the oracle finds the algorithm comment unimplementable on the landed substrate, which requires a re-probe.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project and workflow
- `AGENTS.md`, `CLAUDE.md`, `.planning/AUTONOMY.md` - project rules, autonomy protocol, public-artifact rules
- `.planning/PROJECT.md`, `.planning/REQUIREMENTS.md` (GUEST-01, GUEST-02, PKG-01, PKG-02, PKG-03, API-01 traceability), `.planning/ROADMAP.md` (Phase 21 goal, success criteria, planning notes), `.planning/STATE.md`
- `.planning/LESSONS.md` (Phase 19 and 20 lesson sections: stage files land complete in one plan, mutants prove tests, cold-vs-warm rounds, frozen report schema, model-amendment rule)

### Milestone research and decisions
- `.planning/research/v0.7-SYNTHESIS.md` - resolved decisions, sizing, out of scope
- `.planning/research/v0.7-VERIFICATION-ORACLE-GUEST.md` - oracle, controls, mutants, ISR guest design
- `.planning/research/v0.7-API-LIFECYCLE-SECURITY.md` - inspector layout, lifecycle, untrusted input
- `.planning/research/v0.7-BUILD-PERF.md` - cost bound, bench method
- `.planning/research/v0.7-HARDWARE-INTERRUPTS.md`, `v0.7-SEQUENCING-PRODUCT.md`, `v0.7-ADVERSARIAL.md` - hardware facts, sequencing, amendments

### Phase 19 and 20 evidence
- `.planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-ADMISSION-CONTRACT.md` - binding row, floor, package, mutant, receipt and docs names for 21u, 21g, 21m, 21d
- `.planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-GATE-DECISION.md`, `19-BASELINE.md`, `19-ORACLE-SOURCES.md`, `19-REVIEW.md`
- `.planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-VERIFICATION.md`, `20-REVIEW.md` (IN-01, IN-05 deferred items), `20-BENCH.md` (frozen rule, unmeasured device derivation), `20-ORACLE-SOURCES.md`, `20-CONTEXT.md`
- Phase 19 and 20 SUMMARY files (plan-level outcomes)

### Code and fixtures
- `fixtures/irq-probe/guest.c`, `start.s`, `link.ld`, `gate-decision.json`, `probe-report.json` - the draft guest to admit unchanged (algorithm comment is the oracle authoring source)
- `fixtures/si/` (`admission.json`, `recipe.json`, `oracle.json`, `si_guest.c`, `start.s`, `link.ld`), `tools/build_si.py`, `tests/si_guest_api.c` - the v0.6 pattern to copy
- `tools/check.py` lines 173-250, 296-402 - frozen stage table, `IRQ_PACKAGE`, `IRQ_MUTANT_REQUIRED`, doc headings/phrases, `irq_output_expected`
- `tools/irq_reference.py`, `tools/si_mutants.py`, `tools/package_check.py`, `consumer/main.c` (`pad_route`, `pad_drive`), `tools/bench.py`, `tools/bench_advance.c`, `tools/bench_verdict.py`
- `src/interrupt.h`, `src/machine.c`, `include/gamecubicle/gamecubicle.h` (`gc_read_interrupt_state`), `src/test_int.h`, `tests/int_*_api.c`
- `docs/homebrew-si-profile.md`, `homebrew-vi-profile.md`, `homebrew-profile.md`, `si-deviations.md`, `qualification.md`, `libfuturo-fit.md`, `README.md`

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- v0.6 SI guest pipeline (`tools/build_si.py`, `fixtures/si/`, `tests/si_guest_api.c`, `tools/si_mutants.py`): copy-in-design templates for `build_irq.py`, `irq_guest_api.c`, `irq_mutants.py`.
- `tools/irq_reference.py` already has the schedule closed forms, scenario catalog, label registry and `--check` tag verification; Phase 21 extends it by model amendment only.
- `consumer/main.c` `pad_route`/`pad_drive`/refusal macros and `tools/package_check.py` `PAD_*` stage-run machinery; `check.irq_output_expected` and receipt label `irq` are already in the frozen gate.
- `tests/int_state_api.c` named consumers (`classify_run`, `watch_refusal`, `compare_partitions`) and the 19/20 hand-assembled word helpers for the unit controls.

### Established Patterns
- Stage rows are inert until the marker exists and then require everything at once, so each marker lands last in a complete plan; exit-42 controls print a regex tag on a deliberate wrong result.
- Oracle-tagged literals checked by `--check`; model-amendment commits for oracle changes; mutants prove tests; warm minima plus labeled cold rounds.
- Installed evidence uses exactly two consumer builds (initial and relocated), initial-only argument/reader controls, receipt keys with independent derivations.

### Integration Points
- `fixtures/si-stages.txt` (append 21u, 21g, 21m, 21d in order), `CMakeLists.txt` (new tests, generated header), `tools/package_check.py` and `consumer/main.c` (irq runs), docs set listed in D-16, `REQUIREMENTS.md`/`ROADMAP.md` traceability at close.

</code_context>

<specifics>
## Specific Ideas

- The draft guest's SI path is one-shot per field (ISR clears mask bit 0x8, main loop restores 0x108); the controls, not the guest, must cover level re-entry when the source is unacknowledged.
- The first-frame-wrap DI1 storm is a ready-made negative control for `irq_unit_starved_isr_guard` and `irq_unit_late_enable_hang_guard` (stops at the retire budget).
- Unknowns carried honestly: why `int_isr` costs 0.82-0.93 of `int_ee0` per instruction is unestablished; real-hardware behavior of every single-source item stays hardware-unverified.

</specifics>

<deferred>
## Deferred Ideas

- v0.8 AI DMA audio without DSP execution (reuses the PI line substrate); v0.9 GX clear and EFB-to-XFB copy; SPRG, BAT/MMU, FPU/paired-single, retail/IPL boot, libogc/devkitPPC admission and any `PAD_Init`/`SYS_Init` compatibility claim remain out of scope.
- Phase 20 IN-03 and IN-04 (see decisions); WR-01 is closed by G-01.

</deferred>

---

*Phase: 21-ISR guest, controls and installed evidence*

## Planning amendments (2026-12-02)

Recorded by plan 21-01 without rewriting any decision above. Each item corrects or sharpens a decision against evidence found while checking the plans; the decision text stays as written.

- **A-01 (corrects D-07):** D-07's allowance for extra mutants as a superset is wrong against the frozen gate. `IRQ_MUTANT_REQUIRED` in `tools/check.py` requires exactly the 15 names (`unmutated_control` plus 14 planted), so exactly 15 names are emitted and no extra mutant. A further mutant would need a gate edit, which L-03 and G-01 forbid.
- **A-02 (sharpens D-02, D-03):** the ISR guest never writes SICOMCSR (its SI stores are the four output words, the poll word, the status or copy request and the handler's PI mask store), so both SI mask bits stay at their reset value 0, the SI line never rises and the guest never raises an SI interrupt. The oracle therefore derives the SI entry count as 0 from that rule, not as a typed literal. SI delivery is proven by the hand-assembled controls and the planted mutants only. The guest record, `docs/homebrew-int-profile.md` and the ROADMAP wording say so and must not claim an SI interrupt from the guest.
- **A-03 (header decision, sharpens D-16 for the SI header):** a comment-only edit of the `homebrew-int-1` block in `include/gamecubicle/gamecubicle.h` is made in plan 21-08 only if a `cc -E -P` comparison of the header against commit 2e68a2d shows an identical token stream and the gated phrases stay. Otherwise the edit is deferred with that stated reason. `src/` and `include/` are otherwise untouched.
- **A-04 (cites D-13, D-14):** the bench bound, the cost budgets and the measurement procedure are those of `21-BENCH.md`, which is committed before any Phase 21 workload, test or fixture exists. A number there is a pre-registration; a later sitting reports against it and never edits it.
- **A-05 (sharpens D-05):** before the 21g marker lands, the guest test and the package runs use `tools/build_irq.py` scratch output (`--scratch DIR`), which reads no admission file. The marker `fixtures/irq/admission.json` is written last, in plan 21-05, after the build tool, the guest test, the consumer `--irq` route and the package irq runs all pass.
- **A-06 (sharpens D-03):** the oracle's `--guest-counters` line has one observation point per key, stated in `tools/irq_reference.py` and in `21-ORACLE-MAP.md`: five keys are the values the guest publishes into its mailbox when it reaches its done label; `ext_entries` is the inspector's taken external-entry counter at the end of the 19-field window. The two differ by the one DI1 entry that falls after the guest went idle (18 versus 19).
- **A-07 (sharpens D-01, the file name; planned as A-06 in plan 21-03, renumbered because plan 21-01 already recorded A-06):** D-01 named the fixture copy `irq_guest.c`. The compiled product carries its source file name once as an ELF symbol-table file entry (the string `guest.c` occurs once in the probe product, `irq_guest.c` not at all), so a renamed copy would change the product bytes and force a re-probe under D-01's own rule. The copy therefore keeps the name `guest.c`, the product equals the probe product and the Phase 19 gate decision stays valid. Evidence: that string count, and the byte-equal compile replay recorded in `21-EVIDENCE.md` (`replay_product_sha256` equals the probe product digest). The decision text above is unchanged.
