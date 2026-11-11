# Phase 11: State and failure integrity - Context

**Gathered:** 2026-11-10
**Status:** Ready for planning

<domain>
## Phase Boundary
FB-04–06: independent instruction/state/failure evidence for the selected surface.
</domain>
<decisions>
## Implementation Decisions
- Reuse all Phase10 producer/source/format/API/capability decisions; no graphics rescoping.
- Full state includes RAM/GPR/CR/PC/LR/CTR, terminal behavior and owned future-reset image.
- Independent hand-word operand/alias/boundary tests cover all5new forms; public IBM semantics, not compiler/emulator-derived oracle.
- Preserve accepted forms and synthetic refusals; fix actual defects exposed within selected contract.
- Exact full6144 bytes baseline/alternate and semantic done+idle, bounded work; no digest-only oracle.
- Refused operations prove continuation after partial progress and repeated reset after terminal state.
- Specific guestfault/luma/chroma/shortbudget/source/product/oracle/recipe/report/freshness negatives require intended failure markers.
- Extend existing tests/reports, avoid duplicate build lanes/campaigns. No humanUAT needed.
- No runtime dependencies/downloads/guestproducer invocation/newconsumerbuilds. Inspect measured stage costs; preserve distinct coverage.
### Agent discretion
Exact independent vectors/campaign bounds/organization and small fixes within selected contract.
</decisions>
<code_context>
## Existing Code Insights
Phase10 adds general homebrew rlwinmRc0,lwzxRc0,mtctrSPR9,BO16relativebdnz,
cmpliCR0/L0 and additiveCTR inspector. surface_api9cases/surface_controls6cases;
compiled_api full-state helpers now trackCTR. check/package enforce current normal
source/artifact fingerprints and requiredJUnit. Sanitizer lane independently
rebuilds/instruments; do not invent duplicate package manifest requirement.
</code_context>
<specifics>
## Specific Ideas
Saved lessons: continuation after refusal, future-reset identity, configured-target
enrollment, syntax-preserving stale probes, exactstatus enum. Phase10 independent
reviews found no production gap; deeper selected proof is now needed.
</specifics>
<deferred>
## Deferred Ideas
Installedsurface/PGM inPhase12; actualVI/GX/time/devices later milestone.
</deferred>
