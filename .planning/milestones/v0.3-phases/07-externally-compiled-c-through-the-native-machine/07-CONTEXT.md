# Phase 7: Externally compiled C through the native machine - Context

**Gathered:** 2026-11-10
**Status:** Ready for planning

<domain>
## Phase Boundary
Admit one real external compiler-built original freestanding C ELF and execute its
runtime-input C-to-C call/stack/return path through the existing native homebrew route.
</domain>

<decisions>
## Implementation Decisions

### Producer and admission
- **D-01:** Use pinned official Zig 0.17.1 LLVM/LLD producer, `powerpc-freestanding`,
  PPC750 CPU, original startup/C/linker inputs, no CRT/libraries/runtime helpers.
  Authenticated archive and exact reproduction are admission prerequisites.
- **D-02:** Keep the real linked ELF as a small checked-in admitted fixture. Offline
  canonical checks use those exact bytes; explicit rebuild compares without
  rewriting admission. Bind original sources, recipe, tool/archive/product,
  symbols, rights and independent oracle with strict schema and drift refusals.

### Meaningful C and CPU
- **D-03:** Startup sets a pinned nonoverlapping 16-byte-aligned stack, then calls a
  compiled caller that calls a separate noinline C callee with volatile runtime
  input, actually uses a frame/LR and resumes post-call work. Disable LTO and tail
  call collapse. Finish in ordinary bounded idle; no synthetic completion.
- **D-04:** Implement only actual emitted PPC750 forms. Keep additions homebrew-only,
  preserve historical synthetic acceptance/refusals and capability value 7,
  existing `gc_registers` layout and ELF startup profile. Deterministic internal
  LR resets to zero. Add a separate inspector only when observation needs it.
- **D-05:** Independent literal source-level semantic expectations and original
  hand-word instruction vectors establish results. Disassembly/inventory are
  supplemental producer evidence, never the semantic oracle.

### Verification and cost
- **D-06:** Shift useful native/negative/provenance checks into this tracer and retain
  exact inventories, bounded commands and real ASan/UBSan. Reuse canonical CMake
  routing, existing source/artifact receipts and no implicit tool acquisition.
  Later hardening/installed phases expand the same seams, without claiming them now.

### the agent's Discretion
Choose clear fixture arithmetic/layout and exact minimal instruction forms from actual
compiled output. Retain small flat Python-standard-library tooling and portable C17.
All selected choices are reversible local work under owner authorization.
</decisions>

<code_context>
## Existing Code Insights
### Reusable Assets
Existing `gc_create_homebrew` static ELF loader/owned reset plan, `homebrew_api`, strict
canonical reports and installed package proof already execute project-owned assembly.
### Established Patterns
Unsigned modular arithmetic; validate before mutation; always-active assertions;
independent expected values; check-only admission and exact failure inventories.
### Integration Points
`src/machine.c` shared step decoder; public header; CMake normal/private/sanitized source
sets; `tools/check.py`/`package_check.py` freshness; new fixture tool and native tests.
</code_context>

<specifics>
## Specific Ideas
Owner selected this milestone and explicitly requested upstream fan-out, adversarial
review, automatic adoption and autonomous implementation/reviews/closeout. This context
is the autonomous discuss result under that authority, not an unanswered questionnaire.
Research: `.planning/research/v0.3-*.md`; archive signature verified through OpenSSL,
reference Minisign CLI absent. Final recipe/output still requires executed proof.
</specifics>

<deferred>
## Deferred Ideas
General EABI/CRT/libogc/devkitPPC, DOL conversion, broader CPU/device/boot/hardware claims,
publication/license selection and future milestones remain outside selected scope.
</deferred>
