# Phase 1: Original guest through the native API - Context

**Gathered:** 2026-11-09
**Status:** Ready for planning

<domain>
## Phase Boundary

Execute an original narrow integer guest through a bounded portable C machine,
inspect independent semantic results, reproduce the guest bytes and run a
meaningful canonical check. Assess LibFuturo fit early. Installation/relocation
is Phase 3; expanded hostile-input/isolation qualification is Phase 2. Basic
safe input validation is required from the first implementation.
</domain>

<decisions>
## Implementation Decisions

### Authority and claims
- The owner selected the recommended three-phase diagnostic milestone with
  "follow ur recs". Routine reversible implementation choices are delegated by
  AUTONOMY.md. This is the recorded resolution of the kickoff milestone gate.
- Name the synthetic route explicitly. It has a deliberately defined initial
  state, no retail reset/boot claim and no selected region, firmware or video mode.
- No firmware, games, external SDK/runtime or protected fixture bytes are needed.

### Machine and guest
- Use a small single-threaded interpreter as correctness baseline; research a
  minimal integer/conditional-branch/aligned-big-endian-load-store subset against
  the public base PowerPC reference. Reject unsupported encodings honestly.
- Use original documented literal instruction generation to avoid an external
  cross-compiler dependency for this diagnostic. Expected arithmetic/mailbox
  results must be derived independently from decoder implementation.
- Use explicit initial registers, bounded RAM, entry and completion state.
  Synthetic completion is part of the profile, not a fabricated guest instruction.
- Expose retired-instruction budgets/results, not hardware cycles. A caller can
  split execution without changing semantic results. Define zero/excessive work,
  guest faults, output writes, content lifetime and reset behavior precisely.
- Keep memory inspection separate from guest execution accesses. The machine
  owns copied content/state; host files, clocks, devices and presentation stay out.

### Portable interface and verification
- Use explicit C17, CMake/CTest and project-owned always-on C checks. Avoid runtime
  third-party dependencies. Validate the actual local toolchain; do not turn the
  research host matrix or CMake floor into unsupported qualification claims.
- Provide one canonical check from the first executable slice. It must require
  a named test inventory, reject empty/skipped evidence and exercise a deliberately
  wrong-result control under optimized/NDEBUG builds.
- Document profile/source/generator/tool/digests/rights and oracle ancestry. No
  project license or redistribution grant is selected by creating original code.
- LibFuturo work is a fit assessment, not adoption. If a public reviewable contract
  remains unavailable, record that limit and preserve the native machine boundary.

### Agent's Discretion
Exact API names, RAM size, addresses, minimal opcode subset, CMake floor, fixture
encoding and test names are reversible choices to settle from focused research.
Do not introduce unsupported device APIs merely to return success or build a bridge.
</decisions>

<code_context>
## Existing Code Insights
- Greenfield: no implementation, build configuration or tests exist yet.
- Reuse kickoff source-grounded research and its adversarial pitfalls. No codebase
  patterns require a mapper; an empty pattern map adds no evidence.
- The public native header and independent test callers will be the initial seams.
</code_context>

<canonical_refs>
## Canonical References
- AGENTS.md — engineering and communication constraints.
- .planning/AUTONOMY.md — autonomous choices, verification and material boundaries.
- .planning/PROJECT.md — selected milestone and product direction.
- .planning/REQUIREMENTS.md — Phase 1 requirements and later boundary mapping.
- .planning/ROADMAP.md — phase goal and success criteria.
- .planning/research/SUMMARY.md — existing evidence and unqualified claims.
- .planning/research/PITFALLS.md — adversarial test and oracle guidance.
</canonical_refs>

<specifics>
## Specific Ideas
Prefer a small sum/loop and guest-written RAM/mailbox with literal expected
results over a success hash. No human perception or physical hardware is needed
to verify this phase's scoped claims.
</specifics>

<deferred>
## Deferred Ideas
Full Gekko/FPU/paired-single/MMU/cache/device execution, DOL/ELF/libogc startup,
GX/VI, audio, controllers, disc/firmware, media/state and playable software remain
outside Phase 1. Preserve the rolling roadmap toward those capabilities.
</deferred>
