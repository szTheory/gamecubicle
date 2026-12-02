# Phase 19: Gate repair, probe and CPU exception substrate - Context

**Gathered:** 2026-12-02
**Status:** Ready for planning

<domain>
## Phase Boundary

Repair the red canonical gate first, admit one batched check.py change, probe the real final ISR guest against the pinned producer, commit the independent interrupt oracle before any interrupt code, then add the additive homebrew-int-1 profile (id 4, GC_CAP_INTERRUPT 8192, capability sum 15927) with MSR/SRR0/SRR1/DEC, mtmsr/mfmsr/mtspr/mfspr/rfi, pre-fetch 0x500/0x900 delivery, the DEC model clock and the reset/load lifecycle. Devices raise no lines; the external line is reachable only through a private test seam. Covers GATE-01, GATE-02, PROBE-01, PROBE-02, ORACLE-01, CPU-01..05, API-02.

</domain>

<decisions>
## Implementation Decisions

### Milestone-level decisions (adopted under AUTONOMY.md from the v0.7 research set)
- All hardware, profile, delivery, DEC, MSR-mask, scope-cut, PI, inspector and gate decisions are locked in research/v0.7-SYNTHESIS.md "Resolved decisions" and REQUIREMENTS.md; planners must read them, the lens reports and the adversarial review rather than restart the discussion. Reopen only on contradictory evidence.
- Ordering is locked by the roadmap planning notes: gate repair (plan one, both lanes green) then one batched check.py admission, then producer probe and gate decision, then oracle commit (strictly before the first commit touching src/, include/ or interrupt tests), then hot-loop bench baseline, then implementation.
- Fallbacks are locked: if the probe exceeds the form cut after constraining the source, a hand-assembled double ships and GUEST-01 plus the PKG-01 --irq route move to v0.8 with ROADMAP and REQUIREMENTS updated; if the hot-loop bench fails, CPU-04 moves to Phase 20 with traceability updated.
- Public API surface in this phase: the new profile id and capability bit only (one-way once published; locked by research). gc_read_interrupt_state is Phase 20.
- Model amendments after the oracle commit need an explicit "model amendment" commit.

### Decided autonomously
- [Gate] Q: "How is the archived gate-decision path repaired?" → Selected: "Repoint to the archived location in check.py, build_si.py, probe_si.py and CMakeLists.txt and add a seconds-long --preflight existence check with a deliberately-missing-path negative control" — local tooling edit, trivially reverted
- [Gate] Q: "Lesson wording" → Selected: "LESSONS gains a rule to run the canonical gate after any archive commit" — documentation only
- [Oracle] Q: "Oracle language and sharing" → Selected: "stdlib-only Python, no shared code with the C core, authored from manual tables and the guest-source comment algorithm, hand-computed DEC literals" — a tool file, replaceable
- [Tests] Q: "Test layout" → Selected: "Follow existing tests/*_api.c plus Python controls pattern; extend the private state-hash, allocation-failure and fuzz seams" — internal test structure
- [Bench] Q: "Bench method" → Selected: "Interleaved warm minima over legacy profiles, int-1 with EE=0 and the ISR guest, recorded before DEC lands" — measurement procedure only

### Claude's Discretion
Plan wave sizing, internal data shapes, file naming (src/ interrupt module layout), and test-case naming are at Claude's discretion within the locked constraints and the existing C style.

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- src/machine.c with private seams (si.h, vi.h, test_si.h, test_alloc.h) and tools/check.py, tools/probe_si.py, tools/build_si.py, tools/si_reference.py, tools/si_mutants.py, tools/bench.py from v0.6.

### Established Patterns
- Additive profiles keep legacy capability sums byte-identical; independent stdlib Python references; hand-assembled controls plus planted mutants; private state hash and allocation-failure coverage.

### Integration Points
- Profile creation in the public header and machine.c, instruction decode/execute loop (pre-fetch delivery point), time/slicing model, reset/load paths, check.py inventory.

</code_context>

<specifics>
## Specific Ideas

No specific requirements beyond the research set; planners must verify recalled facts against sources before they freeze.

</specifics>

<deferred>
## Deferred Ideas

PI/VI/SI lines, inspector, ISR guest and installed route are Phases 20-21. SPRG, other exception classes, BAT/MMU and AI/GX are later milestones.

</deferred>
