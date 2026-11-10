# Phase 8: Reliable compiled execution and state boundaries - Context

**Gathered:** 2026-11-10
**Status:** Ready for planning after Phase7 verification

<domain>
## Phase Boundary
Close concrete architectural/fault/reset/refusal boundaries introduced by the Phase7
LR and stack path, with complete independent automated state/evidence checks.
</domain>
<decisions>
## Implementation Decisions
### Fixed architecture and ownership
- **D-01:** Reuse the admitted exact ELF, five measured forms and unchanged flat profile.
  No new instruction, ABI/profile, toolchain or runtime dependency is selected.
- **D-02:** Expand independent hand-word cases for signed branch/link/modular arithmetic,
  captured/masked LR targets and stack old-source/update ordering, including alignment,
  mapped edges, invalid forms, fetch-fault sequencing and whole-instruction retirement.
- **D-03:** Snapshot complete24MiB RAM, GPR/CR/PC and LR around refused operations after
  partial and terminal work. Verify sticky stop/instruction and future-reset content,
  repeated reset, source destruction, separate instances and synthetic isolation.
### Evidence and cost
- **D-04:** Extend the existing named compiled native inventory and its validators,
  canonical current-source/artifact receipts and negative controls. Real normal and
  ASan/UBSan execution remain mandatory; no toolchain replay/download per regression.
- **D-05:** Keep the native API unchanged unless a real failing boundary proves a
  production fix necessary. Use targeted failures then bounded canonical retests;
  installed compiled-positive proof belongs to Phase9.
### the agent's Discretion
Choose concise reusable test helpers and useful distinct boundary combinations.
Avoid broad random campaigns that duplicate the existing ELF loader campaign.
</decisions>
<code_context>
## Existing Code Insights
### Reusable Assets
`tests/compiled_api.c` already provides hand-word DOL envelopes, stack/LR and literal
semantic checks; `gc_read_control_registers` exposes LR without changing gc_registers.
### Established Patterns
Always-active checks, exact inventories, validate-before-effects, copied reset payload,
strict source/artifact freshness and negative markers.
### Integration Points
Compiled native tests and report required names in `tools/build_compiled.py` (self-bound
admission), CMake generated dependency handling, canonical/package source identities.
</code_context>
<specifics>
## Specific Ideas
Focused upstream/adversarial research already settled the scope. This phase closes new
state guarantees, rather than reopening toolchain or general EABI questions. Owner
requested automatic adoption and delivery through this phase and milestone closeout.
</specifics>
<deferred>
## Deferred Ideas
General CPU/ABI/runtime/devices/hardware/boot remain rolling candidates outside v0.3.
</deferred>
