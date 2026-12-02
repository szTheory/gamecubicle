# Phase 20: Decrementer, PI, VI and SI interrupt lines - Context

**Gathered:** 2026-12-02
**Status:** Ready for planning

<domain>
## Phase Boundary

Land the decrementer (CPU-04 plus the DEC halves of CPU-02, CPU-03 and CPU-05, moved here by the 19-10 bench fallback), then real device lines: PI cause/mask on homebrew-int-1, VI and SI level lines computed from device state, the VI 0x6C stored register and the read-only gc_read_interrupt_state inspector (CPU-04, PI-01, PI-02, VI-01, API-01). Phase 21 owns the ISR guest, controls and installed evidence.

</domain>

<decisions>
## Implementation Decisions

### Milestone-level decisions (adopted under AUTONOMY.md from the v0.7 research set and Phase 19 outcomes)
- All hardware, PI/VI/SI, inspector and DEC semantics are locked in research/v0.7-SYNTHESIS.md, REQUIREMENTS.md and the rewritten ROADMAP Phase 20 section; planners read them and the Phase 19 summaries instead of restarting the discussion.
- The oracle tools/irq_reference.py is committed and ancestor-checked; changes need a separate commit whose subject starts "model amendment". tools/check.py is frozen: the 19-02 admission pre-enrolled stage rows 19c, 20l, 20n (and 21u/21g/21m/21d) with fixed floor names in 19-ADMISSION-CONTRACT.md; a third admission is a defect, not a plan.
- The public inspector (API-01, 56 bytes) is a one-way contract; its layout is locked by research (API-LIFECYCLE-SECURITY) and must be implemented exactly.

### Phase 19 evidence that constrains this phase (code observations, newly executed)
- Pre-registered bench rule (19-BASELINE.md) FAILED on surface: B/A 1.377 vs 1.15 (store_loop 1.131, si_guest 1.134, int_ee0 1.026x si_guest, int_isr 0.867x int_ee0 passed). This was measured with NO decrementer code, so the regression comes from the delivery-check plumbing already in gc_advance (candidate df36be0). The decrementer plan must first diagnose and remove that overhead (e.g. keep the legacy loop free of the interrupt check via a capability-split loop or hoisted check, compare against 19-BASELINE.md baseline revision 783b47c), then re-measure with the same procedure (at least 6 interleaved invocations of 15 samples, A/A in the same sitting) BEFORE adding DEC cost; the bench rule thresholds are not to be moved after seeing numbers.
- int_isr was measured as 0.867x int_ee0 (cause not investigated); treat as an open measurement question, not a result.
- Stage rows 19c, 20l, 20n are inert in the gate until their markers land; the stage `requires` edges are 19c requires 19d, 20l requires 19l.
- Reserved zero DEC slots exist in the private snapshot (slots 8 to 12); 19-08 left the DEC named-refusal entry and DEC/SPRG skip lists to be flipped by the DEC plan.

### Decided autonomously
- [Order] Q: "Decrementer first or devices first?" → Selected: "decrementer plan first (per roadmap), preceded by the hot-loop overhead diagnosis" — roadmap-locked ordering, plan sequencing is cheap to change
- [Bench] Q: "How to treat the surface regression?" → Selected: "fix the plumbing first, keep thresholds frozen, re-measure with the same procedure" — measurement discipline, no contract change
- [Tests] Q: "Test layout" → Selected: "follow tests/int_*_api.c plus oracle-tagged literals pattern from Phase 19; extend the private state-hash, allocation-failure and fuzz seams" — internal structure

### Claude's Discretion
Plan sizing, internal data shapes, file layout, test naming and the exact hot-loop restructuring are at Claude's discretion within the locked constraints.

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- src/interrupt.h (intr_pending, intr_reset), src/test_int.h private seams, tests/int_api.c, int_forms_api.c, int_delivery_api.c, int_split_api.c, int_lifecycle_api.c, tools/irq_reference.py, tools/bench.py/bench_advance.c, 19-BASELINE.md.

### Established Patterns
- Additive profile gating on has_intr; oracle-tagged test literals checked with --check; stage rows with exit-42 wrong-result controls; model-amendment commits.

### Integration Points
- gc_advance delivery check, SI/VI device state for line derivation, MMIO region rows for PI, VI 0x6C, public header for gc_read_interrupt_state.

</code_context>

<specifics>
## Specific Ideas

No specific requirements beyond the research set and the Phase 19 constraints above; recalled facts must be verified against sources before they freeze.

</specifics>

<deferred>
## Deferred Ideas

ISR guest, hand-assembled controls and mutant campaign, installed --irq route, canonical inventories and public docs are Phase 21. The tools/check.py WR-01 hardening noted in the Phase 19 review is deferred until a gate edit is unavoidable.

</deferred>
