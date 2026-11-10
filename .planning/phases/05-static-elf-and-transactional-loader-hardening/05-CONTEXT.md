# Phase 5: Static ELF and transactional loader hardening - Context

**Gathered:** 2026-11-10
**Status:** Ready for planning

<domain>
Close the 11 mapped cross-format fixture/lifecycle/ELF/bounded-input/allocation/automation
requirements with real ELF execution and strengthened DOL/ELF refusal evidence. Reuse the
verified DOL route. New installed-route proof remains phase6.
</domain>

<decisions>
## Implementation Decisions

### ELF subset and native compatibility
- **D-01:** Preserve synthetic APIs/status values/map/caps/completion; extend the existing explicit homebrew format call to ELF and append a distinct ELF-load capability (1024). Both formats use the same flat project profile and owned-reset seam. Homebrew caps add support only when implemented; the legacy mask remains7.
- **D-02:** ELF32 big-endian, EI_VERSION/e_version1, EM_PPC20, ET_EXEC2, SystemV OSABI0/ABIversion0 and e_flags0. Require 52-byte ELF header, 32-byte program headers, count1..32, table after header and wholly in file. Refuse unsupported identities/features deterministically. Do not implement relocation/dynamic linking.
- **D-03:** PT_LOAD uses p_vaddr in the cached 24MiB window; p_paddr must be0, equal virtual or corresponding physical offset. Check p_filesz<=p_memsz, file/memory extents, flags only PF_R/W/X, p_align0/1 or power-of-two with address/offset congruence. Reject memory overlap including zero tails. Aligned entry must cover a complete executable file-backed instruction. Permissions are entry metadata, not enforced page protections.
- **D-04:** Ignore PT_NULL/PT_NOTE/PT_PHDR fields without following payloads; reject dynamic/interpreter/TLS/unknown types. Ignore section-table metadata entirely without pointer formation, even absent/out-of-file sections. Empty PT_LOAD may be skipped only with both sizes0; document and test that policy. No section/relocation metadata is interpreted. Zero RAM plus plan replay gives segment tails/BSS.
- **D-05:** Keep32MiB input,32ph/32normalized-segment,18DOL-file-slot and24MiB mapped/payload caps; validate completely before allocation/copy/commit. The existing DOL policy and all old refusal outcomes remain exact.

### Original fixture and independent evidence
- **D-06:** Extend the original builder/golden/admission to emit ELF from the same unchanged mnemonic text/data. ELF uses independent literal header/program-map constants; code/data payloads agree with separately authored words, not emulator output. Use two PT_LOAD segments: text file0x100,60bytes at0x80003100, entry0x80003104; data file0x180,12bytes at0x80004000, memsz0x1010 including BSS through0x80005010. No external compiler/download/runtime/dependency.
- **D-07:** Both formats independently produce mailbox21/21, zero startup/BSS/tails, skipped decoy,32steps-to-idle and ordinary bounded idle exhaustion. Validate wrong words/ELF and DOL maps/semantic/short-budget/missing product/admission negatives. Explicit re-admission only after reviewed exact-source changes; legacy bytes/expectations/rights stay unchanged.

### Allocation and refusal proof
- **D-08:** Deterministic allocation controls stay in a separately compiled private test variant of the actual core, never the installed normal library/public header. Exercise every constructor ownership allocation and live replacement failure in relevant progressed/fault/prior-format states; whole RAM/register/profile/terminal/future-reset remain unchanged. Reset and inspection must make zero allocations. Test only allocation behavior changes; normal native/consumer still execute production core.
- **D-09:** Add fixed-seed bounded campaigns for both parsers, plus explicit acceptance/refusal boundary matrices (identity/table/count/overflow/addresspair/alignment/overlap/file-backed-entry/metadata/zero-tail). Campaigns have actual deterministic iteration/input/work caps and run under actual ASan/UBSan. Valid mutations have independently described expected mapping; unknown mutation outcomes are not hardware qualification. Include successful cross-format replacement, source-free/reset, two-instance independence and all sticky fault kinds.
- **D-10:** Extend exact canonical/standalone inventories and freshness to new files/artifacts and private test executable. Reuse one normal package proof; no redundant consumer builds, no new cache/matrix/tool downloads. Check that normal archive/public install excludes test controls. Publish only local evidence, not actual hardware/producer/hosted/boot claims.

### Agent's Discretion
Exact status distinction for unsupported identities versus malformed structural fields and
private allocation-test mechanics may follow the narrow documented policy, with tests.
Per-instance normalized plans remain primary; format-specific fields do not leak into CPU.
</decisions>

<canonical_refs>
- .planning/REQUIREMENTS.md; ROADMAP.md; AUTONOMY.md — mapped scope/authority and workflow.
- .planning/research/SUMMARY.md; ARCHITECTURE.md; STACK.md; PITFALLS.md — prior researched alternatives, primary ELF ABI sources, adversarial decisions and interoperability limits.
- .planning/phases/04-original-dol-through-the-native-api/04-CONTEXT.md; 04-01-SUMMARY.md; 04-VERIFICATION.md — established profile/ownership/parser/test seams and observed evidence.
- docs/homebrew-profile.md; src/load_plan.h; src/dol.c; src/machine.c; tools/build_dol.py — implementation and contract to extend.
</canonical_refs>

<code_context>
The phase4 normalized plan has32 slots, separate file/memory lengths, payload offsets and
entry validation, making PT_LOAD integration direct. prepare_homebrew is the format dispatch
and transactional copy seam. gc_reset clears RAM and replays compact bytes without allocation.
CMake, tools/check.py and package_check.py require three CTest entries and separate12/10/10
inventories; adding the private fault executable must update both helpers and artifact receipts.
</code_context>

<specifics>
Owner-authorized fan-out/adversarial synthesis already settled the ordinary scope. The only
new focused design question is private deterministic allocation injection: compare/test actual
production source while keeping controls absent from installed library. Adopt supported
reversible implementation choices automatically; no routine confirmation is pending.
</specifics>

<deferred>
External producer/C/EABI/libogc startup, aliases/MMU/cache/devices/boot/hardware/hosted execution
and publication remain unqualified. New installed homebrew qualification is phase6.
</deferred>
