# Project Research Summary

**Project:** GameCubicle  
**Domain:** Portable Nintendo GameCube emulator core and native integration
**Researched:** 2026-11-10
**Confidence:** MEDIUM

## Executive Summary

GameCubicle aims to become a faithful, useful GameCube emulator with a deterministic, embeddable native core. The owner selected original DOL/ELF homebrew loading as v0.2 and authorized autonomous local planning, implementation, verification, and closeout. PROJECT.md records the previous synthetic-core/API/package milestone as locally complete. Research recommends extending it with a separate, named homebrew direct-entry profile and explicit loaders while preserving the existing synthetic API and installed-consumer behavior.

Use one 24 MiB cached-window RAM allocation, bounded format-specific readers, and a compact owned reset plan that is committed only after validation and allocation succeed. Limit ELF to static ELF32 big-endian PowerPC ET_EXEC program-header loading, and DOL to its declared text/data/BSS/entry fields. Build original fixtures with a small project-owned Python-standard-library encoder and ELF/DOL writer, backed by independently authored instruction encodings, maps, and semantic results. The main risks are malformed-input mutation, a fixture pipeline validating itself, and claiming ordinary runtime or console boot. Explicit refusal guarantees, negative controls, and narrow claims address these risks. Real devkitPPC interoperability remains unproven but does not block this bounded milestone.

## Key Findings

### Authority, proposal, and evidence boundaries

- **Owner-selected:** GameCube product direction and the v0.2 original DOL/ELF milestone. This summary proposes phases within that authority; it does not authorize publication or another milestone.
- **Observed in repository:** v0.1 is recorded as locally verified. The synthetic route has a 4 KiB window at 0x10000, raw-image loading, a fixed profile identifier, and synthetic completion behavior. Research reviewed source and prior records but did not rerun them.
- **Proposed, not implemented:** Add a named homebrew profile at cached addresses [0x80000000, 0x81800000), with explicit DOL/ELF entrypoints. This is a project-defined flat profile, not a complete hardware map or retail startup state.
- **Local tool observation:** The inspected Apple Clang has no PowerPC backend, and devkitPPC tools were not found. This is evidence about this machine only. The proposed Python fixture builder avoids adding a toolchain dependency but does not prove third-party producer compatibility.

### Recommended Stack

Keep the host core in strict C17 with CMake, CTest, the existing installed-package consumer, and a distinct real ASan/UBSan build. Add no runtime dependency for parsing or fixture generation. Use a small Python-standard-library mnemonic encoder and ELF/DOL writer only for the original fixture. This replaces STACK.md's provisional devkitPPC/elf2dol fixture route, not its host-core recommendation. Proposed CMake/compiler floors still need build validation. See [STACK.md](STACK.md).

### Expected Features

Add explicit DOL and ELF APIs, per-instance route identity, documented memory and entry state, owned deterministic reset, bounded parsing, and installed-consumer coverage. Keep the old synthetic constructor, raw load, profile macro, capability behavior, and completion semantics unchanged.

Must-have behavior includes checked input/count/total-loadable caps; transactional load refusal preserving RAM, registers, PC, terminal state, route, previous reset plan, and caller outputs; copied fixture ownership; BSS/zero-tail initialization; and a guest result that is checked independently. Concrete numeric caps and exact public status names are project policy to settle in requirements. Defer dynamic ELF, relocations, compiler/libogc startup, firmware/IPL/disc boot, aliases/MMU/cache, devices, and broader compatibility. Adopter demand is inferred, not measured. See [FEATURES.md](FEATURES.md).

### Architecture and loader policy

Separate format readers from machine-state application. Each bounded reader produces a normalized candidate plan; the machine owns one 24 MiB RAM allocation and compact file-backed payload for reset. The host supplies a bounded byte span; the loader does no filesystem access. On success, clear RAM, copy initialized bytes, zero declared tails, set the validated entry and documented deterministic state, then replace the reset plan. Reset reapplies the plan without allocating.

- **Memory profile:** Use cached effective addresses 0x80000000 through 0x817fffff (exclusive end 0x81800000). Do not accept uncached/physical aliases or imply BAT/MMU translation, cache behavior, devices, exceptions, firmware, or retail state.
- **DOL:** Parse the fixed 0x100-byte header, at most 7 text and 11 data slots, BSS range, and entry. Ignore empty slots; validate file and guest ranges with checked arithmetic; reject section overlap and BSS conflicts; require an aligned entry in file-backed nonempty text.
- **ELF:** Require ELF32, big-endian, current version, EM_PPC, ET_EXEC, supported header sizes, and a bounded program-header table. Load PT_LOAD only; ignore section-table metadata without dereferencing it. Allow only explicitly harmless PT_NULL/PT_NOTE/PT_PHDR; reject other unsupported segment types. Require p_filesz <= p_memsz, valid file/memory ranges and alignment congruence, no overlapping PT_LOAD memory ranges, and aligned entry within file-backed executable bytes.
- **Address fields:** Use p_vaddr as the placement address. As a narrow project rule, accept p_paddr equal to zero, p_vaddr, or p_vaddr minus 0x80000000 when p_vaddr lies in the selected window; reject other pairs. The fixture can use equal addresses. The actual devkitPPC convention is unqualified; this rule enables the project fixture without claiming interoperability.
- **Guest completion:** Preserve the synthetic completion PC only for the synthetic route. The homebrew fixture writes a sentinel-checked mailbox and loops; the host checks it after a bounded advance that reports ordinary budget exhaustion.

These are proposed subset rules, not format-wide or hardware claims. See [ARCHITECTURE.md](ARCHITECTURE.md).

### Critical Pitfalls

1. **Changing or overclaiming the old route:** keep synthetic APIs and behavior stable; use explicit new calls and do not advertise boot capability.
2. **Malformed data escapes bounds or mutates live state:** cap input and work; check arithmetic before pointer formation; validate and own a complete candidate plan before commit.
3. **Fixture tooling becomes its own oracle:** maintain golden instruction words, expected format maps, and a hand-derived mailbox/register result separately from the encoder, writer, and emulator. Include wrong-word, wrong-header, and wrong-result controls.
4. **A tiny integer guest is called normal homebrew:** document the direct-entry profile and unmodeled CRT, stack, FPU, exception, cache, device, firmware, and OS state.
5. **Evidence misses consumer/provenance/cost:** extend the installed and relocated consumer, require exact fixture source/tool/hash/oracle/rights records, fail on missing or skipped checks, and measure actual CI work.

See [PITFALLS.md](PITFALLS.md) for details and additional controls.

## Implications for Roadmap

These are proposed phases inside the selected v0.2 milestone, ordered by dependency.

### Phase 4: Homebrew profile and additive native contract

**Rationale:** Loader acceptance depends on settled memory, startup, API, lifecycle, and refusal semantics.
**Delivers:** the 24 MiB named profile, deterministic exposed state, explicit DOL/ELF APIs and route identity, policy caps, owned reset-plan seam, and unchanged synthetic regression.
**Addresses:** route selection, address window, startup, and state ownership.
**Avoids:** widening the 4 KiB route or implying aliases/MMU/retail state.
**Research:** existing evidence is enough for this project-defined profile; settle exact initial state and numeric caps in requirements/planning. Reopen only if a new hardware-dependent claim is added.

### Phase 5: Bounded loaders and independent guest result

**Rationale:** Build both readers against the fixed profile and transaction contract, with semantic evidence independent of the loaders.
**Delivers:** the named DOL/ELF subsets, Python-built original fixture pair, BSS/zero-fill and entry checks, reset, and refusal controls.
**Addresses:** homebrew-format loading, ownership, malformed-input behavior, and source-built fixture evidence.
**Avoids:** generic ELF scope, header-order-dependent overlap, synthetic completion, and self-confirming oracle.
**Research:** no broad pass needed. Do targeted research only if a real producer or expanded fixture scope changes the chosen subset.

### Phase 6: Installed route qualification and measured CI

**Rationale:** The route is an adopter-facing capability only when an independent consumer can use the installed package.
**Delivers:** installed/relocated consumer coverage for both formats, fixture receipts, legacy regression, required normal/sanitizer inventories, and measured workflow results where CI is configured.
**Addresses:** package integrity, freshness, negative controls, and CI efficiency.
**Avoids:** source-tree leakage, stale evidence, silent skips, or presenting local timing as hosted CI.
**Research:** installed-consumer patterns are established; investigate only concrete failures.

### Evidence strategy and phase ordering

- Preserve the existing installed synthetic consumer; compile a copied out-of-tree consumer against installed headers/libraries, then retest after relocation with the old prefix absent.
- Assert exact loaded bytes/ranges, BSS and ELF zero tails, entry and initial state, independent guest mailbox/register results, input-copy ownership, and reset restoration.
- Cover malformed identity/tables/ranges, arithmetic overflow, caps, alignment, overlap, BSS conflict, invalid entry (including zero-fill/data), wrong format, unsupported header and p_paddr pairs. Test refusal from partially run, faulted, and prior-homebrew states and compare all machine/output postconditions.
- Add wrong golden word/map/result, short budget, missing fixture, malformed provenance, stale receipt, and harness-failure controls. Run the bounded fixed-seed malformed-input campaign in a real ASan/UBSan build. This is not exhaustive fuzzing or hardware qualification.
- Maintain explicit required-test inventory and fail on missing, empty, skipped, or unsupported checks. Record exact fixture source, tool, command, digest, oracle, and rights separately.
- Measure critical-path time, duplicate builds, setup/fetch work, and failure coverage after CI runs. The previous 3.073 s normal, 1.412 s instrumented, and 1.729 s package timings are historical local v0.1 measurements only; hosted CI was not observed. Do not add matrix cells, caches, or concurrency without measured need.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | MEDIUM | Official sources support C17/CMake/sanitizer direction; fixture builder is a bounded project recommendation. Local tool availability is machine-specific. |
| Features | MEDIUM | ABI and ecosystem evidence support loader needs; adopter demand is LOW because it is inferred. |
| Architecture | MEDIUM | 24 MiB cached-window conventions are documented, but the flat profile and address policy are project choices, not hardware qualification. |
| Pitfalls | MEDIUM | Parser, ownership, oracle, and harness risks are well grounded; no implementation or hardware run was performed here. |

**Overall confidence:** MEDIUM.

### Gaps to Address

- No actual current devkitPPC ELF output was available. Implement the documented p_vaddr placement and narrow p_paddr accepted-pair rule; refuse unsupported pairs rather than blocking the original fixture. Widen only after independently admitting a real producer sample.
- The Python-built fixture proves only its emitted encoding/container subset. It is not compiler-built, devkitPPC-built, libogc-compatible, or general interoperability evidence.
- Choose concrete input, header, segment, and loadable-byte caps and exact initial-state/status fields during requirements and phase planning.
- DOL behavior is based on devkitPro and Dolphin implementation evidence, not a located normative Nintendo DOL specification.
- No builds, tests, hardware runs, or protected-content acquisition were performed in this synthesis. Nothing establishes retail boot or game compatibility.
- Gekko/FPU, memory translation/cache, GX/VI, DSP/ARAM/audio, SI, DI, EXI, persistence, and other boot routes remain separate roadmap research.

## Sources

- [ELF Generic ABI: Program Headers](https://refspecs.linuxfoundation.org/elf/gabi4+/ch5.pheader.html) and [PowerPC ELF ABI supplement](https://refspecs.linuxfoundation.org/elf/elfspec_ppc.pdf) — program loading, zero-fill, and PPC ELF conventions.
- [Nintendo GameCube specifications](https://www.nintendo.co.jp/ngc/specific/index.html) and [devkitPro libogc system definitions](https://github.com/devkitPro/libogc/blob/master/gc/ogc/system.h) — hardware overview and common MEM1/cached-address conventions.
- [devkitPro GameCube rules](https://github.com/devkitPro/devkitppc-rules/blob/master/gamecube_rules) and [elf2dol source](https://github.com/devkitPro/gamecube-tools/blob/master/elftool/elf2dol.c) — ecosystem implementation evidence only.
- [CMake package import/export guide](https://cmake.org/cmake/help/latest/guide/importing-exporting/index.html), [GCC C standards](https://gcc.gnu.org/projects/c-status.html), and [Clang AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html) — build, language mode, and sanitizer guidance.
- [NXP MPC750 manual](https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf) — PPC-family background, not a Gekko qualification source.
- [Dolphin ELF reader](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/ElfReader.cpp) and [DOL reader](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/DolReader.cpp) — implementation examples only, not normative specifications or hardware oracles.
- Detailed findings: [STACK.md](STACK.md), [FEATURES.md](FEATURES.md), [ARCHITECTURE.md](ARCHITECTURE.md), [PITFALLS.md](PITFALLS.md).

---
*Research completed: 2026-11-10*
*Ready for requirements and roadmap planning: yes*
