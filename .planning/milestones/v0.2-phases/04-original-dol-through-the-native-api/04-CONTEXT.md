# Phase 4: Original DOL through the native API - Context

**Gathered:** 2026-11-10
**Status:** Ready for planning

<domain>
## Phase Boundary
Execute original mnemonic-source DOL bytes through additive public native calls,
with independently expected mailbox effects, without changing the legacy profile.
PROFILE-01/02 and DOL-01/02 close here; cross-container hardening closes in phase 5.
</domain>

<decisions>
## Implementation Decisions

### Route and memory
- **D-01:** Preserve legacy synthetic raw create/load, capabilities, 4 KiB window and completion PC exactly. Add explicit homebrew format APIs, a runtime profile identity query and appended enum/capability values. Reject use of raw load on a homebrew instance and homebrew replacement on a synthetic instance unchanged.
- **D-02:** Name homebrew-flat-mem1-1 with one 24 MiB RAM allocation at [0x80000000,0x81800000), zero GPR/CR and file entry PC. No physical/uncached aliases, MMU/cache/retail startup or boot capability. Homebrew never uses synthetic completion; host observes mailbox after a bounded idle loop.
- **D-03:** Reuse the restricted integer interpreter, but map through instance profile. Flat RAM is writable/executable with immediate visibility. Do not add new instructions for this guest.

### Loading and reset
- **D-04:** Bound input to 32 MiB, DOL sections to fixed 7 text/11 data, mapped/loadable memory to 24 MiB. Parse bytewise BE with subtraction checks before arithmetic/pointers. Nonempty file ranges start after 0x100 header; reject overlapping guest destinations and BSS conflicts. Entry must be aligned and cover a complete file-backed text instruction. Ignore empty slots.
- **D-05:** Validate a local normalized plan, allocate/copy only file-backed payload, and commit only after validation/ownership succeeds. Reset clears RAM and reapplies the compact owned plan without allocation. Keep the old gc_load no-allocation guarantee. Refusal preserves outputs and old live/reset state. Allocation failure uses GC_OUT_OF_MEMORY; malformed content and unsupported subsets get appended distinct statuses.
- **D-06:** Advertise only DOL support here; explicit ELF selection is refused unsupported until phase 5. No successful stubs.

### Fixture and verification
- **D-07:** Build a small original mnemonic-source fixture with project-owned Python standard-library code. Restrict grammar to used subset and fixed layout. No compiler/download/runtime dependency. Independently maintain golden words/layout and hand-derived expected RAM/register result; fail wrong expectations. Source-authored/project-assembled is the precise claim, not GNU/LLVM/C/devkitPPC interoperability.
- **D-08:** Integrate DOL positive/negative inventories into canonical normal and real sanitizer checks now. Check load placement, BSS, startup, copy/reset and bounded result. Preserve existing synthetic/package checks. Phase 5 expands mutation/allocation/full transactional controls.

### Agent's Discretion
File split, additive API names and private plan representation may be chosen for clarity,
provided ownership, compatibility and refusal outcomes above remain explicit and tested.
</decisions>

<canonical_refs>
- .planning/REQUIREMENTS.md; .planning/ROADMAP.md — selected requirements and phase boundaries.
- .planning/AUTONOMY.md — owner's upstream fan-out, recommendation adoption and execution authority.
- .planning/research/SUMMARY.md; ARCHITECTURE.md; STACK.md; FEATURES.md; PITFALLS.md in that research directory — completed technical/tool/verification/adversarial investigation, evidence limits and reopen conditions.
- docs/synthetic-profile.md; include/gamecubicle/gamecubicle.h — legacy contract to preserve.
</canonical_refs>

<code_context>
## Existing Code Insights
- src/machine.c owns all machine state; mapped() and completion checks are global-profile assumptions needing per-instance behavior.
- tests/native_api.c has always-on exact semantic assertions/report inventory. tools/check.py owns generated fixture, report controls and canonical checks; tools/package_check.py binds source/artifact freshness.
- CMakeLists.txt builds strict C17 Release and real ASan/UBSan; existing copied consumer proves installed/relocated synthetic use.
</code_context>

<specifics>
Owner requested repeated focused fan-out through relevant lenses and adversarial synthesis,
then automatic adoption within scope. Upstream findings and this context answer the phase's
ordinary questions; repeat research only for new contradictory evidence. Useful automation
precedes handoff; only recurring useful checks belong in CI. See DISCUSSION-LOG.
</specifics>

<deferred>
ELF and comprehensive cross-format/allocation/campaign proof: phase 5. Installed new-route
qualification: phase 6. Real producer/C/libogc/device/boot/hardware claims and publication:
separate future scope/authority.
</deferred>
