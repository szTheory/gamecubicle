# Phase 2: Reliable bounds and refusal behavior - Context

**Gathered:** 2026-11-10
**Status:** Ready for planning

<domain>
## Phase Boundary
Qualify the native diagnostic's transactional load/refusal behavior, independent
instances, capability limits, hostile input and harness failure discrimination,
including targeted sanitizer evidence. Keep the fixed profile/integer semantics.
Installation/relocation remains Phase 3. No new owner decision is required.
</domain>

<decisions>
## Implementation Decisions
- Preserve Phase 1's public ownership, reset, bounds, zero/positive terminal
  budget and instruction/fault semantics. No new CPU/device scope.
- Add a live-machine raw-image load operation, reusing the create-time size
  bounds and owned copy. Validate everything before mutation; invalid load
  preserves all machine state including owned reset image and terminal status.
  Successful load resets to the declared initial state of the same profile.
- Expose capability discovery plus a requirements check that explicitly refuses
  unavailable boot/input/A/V/media/snapshot capabilities. These calls negotiate
  availability; they do not perform, stub or claim those device operations.
- Two separately owned machines must be independent. Same-machine concurrency
  remains caller-serialized; do not introduce threads or shared global state.
- Expand deterministic malformed/boundary/null/overflow input and invalid API
  tests. Use a fixed-seed bounded generated-input campaign at real seams, never
  protected fixture bytes. Expected failure preserves declared outputs/state.
- Retain real guest execution checks separately from host-double failure tests.
  Exercise strict report parsing, missing/skipped/duplicate/zero-check/malformed
  evidence, guest nonzero exit, missing process, wrong control marker/exit and a
  real subprocess deadline. A timeout must kill/reap its attributable child.
- Add optional ASan+UBSan development builds for the implemented C seams, with
  explicit unavailable-tool reporting on unsupported hosts. The existing local
  Clang toolchain has passed a tiny sanitizer compile/run probe; guest tests
  must still actually run instrumented. Keep one canonical check and flat lanes.
- Ordinary local builds/tests/reviews/fixes are already authorized. No installs,
  paid services, remote execution, protected content or publication are needed.
</decisions>

<code_context>
## Existing Code Insights
- gc_create/reset/advance/read functions in src/machine.c already bound all
  memory and instruction work; add loading at this seam instead of a second core.
- tests/native_api.c is a public-header caller with eight named cases and
  explicit whole-state snapshots. Reuse its helpers for transactional/isolation tests.
- tools/check.py already validates exact evidence inventory, fresh CTest XML,
  NDEBUG, source/byte digests and wrong-result/artifact controls. Refactor shared
  parsing/validation helpers as needed; preserve check-before-regenerate behavior.
- The original fixture source is inside tools/check.py. A reviewed script change
  requires explicit re-admission of its source digest even if guest bytes stay equal.
</code_context>

<canonical_refs>
## Canonical References
- AGENTS.md and .planning/AUTONOMY.md — authority and verification rules.
- .planning/ROADMAP.md and .planning/REQUIREMENTS.md — selected Phase 2 scope.
- .planning/phases/01-original-guest-through-the-native-api/01-CONTEXT.md — carried decisions.
- docs/synthetic-profile.md and include/gamecubicle/gamecubicle.h — current contract.
- .planning/phases/01-original-guest-through-the-native-api/01-VERIFICATION.md — verified baseline.
</canonical_refs>

<specifics>
No additional owner questions: implementation details are routine extensions of
the selected diagnostic. Keep public limits precise and failure tests bounded.
</specifics>

<deferred>
Guest devices/boot/media/state implementations, physical or hardware testing,
new regions/revisions, cross-host qualification and publication remain deferred.
</deferred>
