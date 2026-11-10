# Project Research Summary

**Project:** GameCubicle  
**Domain:** Portable Nintendo GameCube emulator core and host integration  
**Researched:** 2026-11-09  
**Confidence:** MEDIUM

## Executive Summary

GameCubicle is a greenfield emulator for faithful play and an embeddable machine core. Eventual playability depends on distinct CPU/memory, graphics/video, audio, controller, boot/content and persistence paths. Public sources establish broad hardware blocks, not complete Gekko/Flipper timing, implementation correctness, or adopter demand for this API.

Recommend taking a **small original synthetic direct-entry diagnostic with a bounded native machine and a separately built, installed/relocated C consumer** to the owner as the first-milestone candidate. Use an explicit initial state, a deliberately narrow CPU subset, bounded progress, semantic RAM/mailbox checks from an independent oracle, malformed/timeout/wrong-result controls, and refusal postconditions. This yields a useful core/package integration proof without protected content. It must be reported as synthetic entry: it does not prove DOL/ELF loading, IPL or disc boot, GX, cycle accuracy, hardware correctness, or game compatibility. Keep source-built homebrew, a playable rights-cleared A/V/input path, disc and boot routes, and persistent media on the rolling roadmap.

Use portable C17 and a host build/package setup that can prove downstream installation. Keep guest execution and device events deterministic and bounded; keep clocks, physical devices, files, presentation and durable writes in the host. Highest risks are self-confirming test oracles, overclaiming what a synthetic route proves, host shortcuts that bypass guest devices, malformed-input mutation/overflow, and accidental reliance on source-tree headers. Mitigate these with independent expected results, route/profile labels, explicit device boundaries, bounded validation-before-mutation, and a real relocated consumer. No builds, tests, hardware checks, or fixture qualification were performed in this research; LibFuturo's GameCube contract remains unverified.

## Key Findings

### Recommended Stack

Adopt C17 as the proposed explicit core dialect (`C_EXTENSIONS OFF`) and CMake as the proposed host build/install/test system. The proposed CMake 3.24 floor and compiler support matrix are not validated here; current compiler/release examples are research-date observations, not support commitments. CTest can run project-owned semantic checks without a runtime dependency. Keep the diagnostic headless; use sanitizers as focused development/CI diagnostics. Use devkitPPC and optional libogc for guest fixtures, not as host-core dependencies. Renderer choice belongs to later GX work; a software reference path is not a pixel-accuracy guarantee. See [STACK.md](STACK.md).

**Core technologies:**
- **C17:** portable core/API direction with an explicit dialect rather than compiler defaults.
- **CMake + CTest:** target-based builds, install/export, named checks, and a separate consumer; minimum version needs validation.
- **GCC, Clang, MSVC:** proposed host coverage; the exact supported host/CPU matrix remains open.
- **devkitPPC / libogc:** optional guest-side homebrew toolchain/runtime after fixture scope and provenance are set.

### Expected Features

The eventual playable product needs scoped boot/profile claims, growing Gekko and memory behavior, GX/VI output, DSP/audio, standard pad input, content/disc support, persistence, and honest compatibility reporting. These are product-direction capabilities, not first-milestone requirements. The first slice differentiates through a deterministic native machine, installed consumer, and original fixture with independent expected results; adopter demand is unvalidated. See [FEATURES.md](FEATURES.md).

**Must have for eventual playability:** named target/route; CPU and memory semantics; guest graphics/video, audio and controller behavior; content and save behavior; accurate, scoped compatibility claims.

**Should have:** portable embeddable C boundary; bounded progress and explicit ownership/refusal behavior; independent installed consumer; reproducible, rights-cleared fixtures and evidence inventory.

**Defer:** firmware/disc boot, broad title compatibility, JIT/host acceleration, multiple renderers, Wii/Triforce/Game Boy Player and special peripherals. Do not include firmware, games, raw saves, or SDK assets without separate rights and provenance evidence.

### Architecture Approach

Build one deterministic machine behind a portable C interface. The machine owns guest state and guest-time ordering; the host supplies immutable identified content and logical input, paces bounded advances, presents raw A/V, maps physical devices, and decides durable writes. Route-specific startup state and device boundaries are explicit. Treat implementation precedents such as Dolphin as design evidence only, not as a hardware oracle.

**Major components:**
1. **Native API and profile/route layer** — instance lifecycle, capabilities, ownership, bounded operations, results and explicit synthetic/DOL/ELF/IPL/disc setup.
2. **Machine core** — deterministic scheduler, Gekko/memory/bus behavior and guest-owned device state.
3. **Guest devices and content boundaries** — GX/EFB/VI, DSP/AI/ARAM, SI, DI, EXI, bounded parsers, stable media identity and snapshot behavior as their phases arrive.
4. **Host integration** — installed consumer first; later frontend/adapters, clocks, physical mapping, presentation, filesystem access and persistence policy.

Follow [ARCHITECTURE.md](ARCHITECTURE.md) for ownership and data flow. Keep host services outside guest execution; define bounds and refusal behavior before adding loaders or state imports.

### Critical Pitfalls

1. **Self-derived oracle or repeatability mistaken for correctness** — derive semantic expectations independently; include wrong-result and unsupported-opcode controls. An instruction budget is not hardware cycles.
2. **Synthetic entry overclaimed as boot or compatibility** — label route/profile/state; distinguish direct entry, DOL/ELF, IPL HLE and firmware/disc boot.
3. **Host output mistaken for guest-device behavior** — test GX/VI, DSP/AI and SI through guest paths; keep presentation and physical mappings downstream.
4. **Untrusted input overflows or partially mutates state** — check bounds, alignment and entry points before changing machine state or caller buffers.
5. **Fixture/package evidence is misleading** — track fixture source, toolchain, digest and rights; test an installed/relocated consumer without source/build paths. Fail on empty/skipped test inventories and test controls under `NDEBUG`.

See [PITFALLS.md](PITFALLS.md) for warning signs and per-boundary negative controls.

## Implications for Roadmap

The direct-entry diagnostic is the strongest first-milestone recommendation, **not a selected milestone**. Keep each phase tied to an observable guest or adopter result, and split later device/content work at planning when its acceptance scope is too broad.

**Scope clarification:** The four stages below are rolling product horizons,
not four phases authorized for the initial milestone. The proposed initial
roadmap decomposes only the bounded diagnostic into guest execution,
adversarial API/bounds behavior, and independent installed-consumer evidence.
Homebrew, graphics/input, audio/playability and later media work require their
own milestone selections. No retail region/revision or video/firmware profile
is qualified by a synthetic diagnostic; the proposal defers those choices until
they affect an observable route.

**Viable alternatives:** A source-built libogc slice offers more homebrew value but brings toolchain, startup, runtime and loader/device assumptions forward; choose it only if the guest and independent result stay bounded. Firmware-first is more familiar but highly coupled and rights-dependent; defer pending lawful user content, exact profile and separate IPL/disc acceptance. Neither is selected here.

### Phase 1: Bounded machine and native-consumer proof
**Rationale:** It establishes machine/API ownership and package usability before host UI or device breadth multiplies coupling.  
**Delivers:** strict-C17 host library, synthetic state, bounded execution, independent semantic checks and installed/relocated consumer.  
**Avoids:** self-confirming output, cycle claims, source-tree-only success and boot overclaims.  
**Research:** light; settle acceptance/profile after milestone selection. Verify build-tool floors during implementation.

### Phase 2: Source-built homebrew route
**Rationale:** This is the next useful guest-program claim after the direct-entry contract and exercises real startup/loading needs.  
**Delivers:** one original DOL or ELF fixture, bounded loader, route-specific state and independent guest expectations.  
**Avoids:** implying synthetic entry proves a loader, or one libogc program proves general support. Record toolchain, source, binary and asset provenance/rights.  
**Research:** research the selected loader format, profile startup and any libogc services before planning.

### Phase 3: Guest-visible graphics and controller path
**Rationale:** A visible, input-driven guest result is a concrete step toward play, provided device semantics remain observable.  
**Delivers:** narrow GX-to-EFB/VI output and standard-pad sampling with defined ports/axes/triggers; raw output stays separate from presentation.  
**Avoids:** calling a host framebuffer GX, or confusing host controls with SI protocol.  
**Research:** deeper research is needed for GX/VI behavior, SI packing and timing, and independent expected results.

### Phase 4: Audio, playability, and route expansion
**Rationale:** Complete a small rights-cleared play loop, then extend content and persistence only against chosen user value and route.  
**Delivers:** DSP/AI/ARAM audio and a small playable original program. Sequence DI/disc reads, boot routes, EXI cards and snapshots as separate outcomes.  
**Avoids:** conflating host playback, DI, IPL, card durability and snapshots in one omnibus phase.  
**Research:** high need for device timing, rights-cleared input routes, boot/profile state, persistence and refusal semantics. Firmware-first requires a separate lawful input decision.

### Phase Ordering Rationale

- Prove the API/package and semantic guest result first; add a named homebrew route before claiming visible or playable behavior.
- Keep synthetic entry, DOL/ELF, IPL HLE and firmware/disc boot distinct; keep adjacent hardware out of baseline claims.
- Add device output through guest protocols and deterministic timing. Optimize only measured workloads with semantic checks retained.

### Research Flags

**Needs focused research:** Phase 2 loader/startup and fixture provenance; Phase 3 Gekko/cache visibility, GX/VI and SI; Phase 4 DSP/ARAM/audio, DI/disc, EXI/persistence and any selected boot path. Research only chosen scope.

**Standard patterns:** Phase 1 package export, C consumer and basic CMake/CTest structure are documented patterns. Domain-specific Gekko semantics and hardware qualification remain research gaps even in Phase 1.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | MEDIUM | Official compiler/build documentation supports the direction; proposed version floors and host matrix were not built or validated here. |
| Features | MEDIUM | Official emulator/homebrew docs support capability expectations; there is no direct adopter-demand evidence. |
| Architecture | MEDIUM | Nintendo documents broad component boundaries; detailed ABI and deterministic design are recommendations, and hardware timing remains unknown. |
| Pitfalls | MEDIUM | C/CMake behavior is source-backed; emulator implementation observations and broad hardware implications are not independent qualification. |

**Overall confidence:** MEDIUM.

### Gaps to Address

- **Owner choices remain open:** select the first milestone; select the exact retail GameCube profile/region/revision and accepted boot route; decide repository license, visibility and publication channel; decide whether to adopt LibFuturo only after its current public contract and real installed-consumer fit are verified. This summary makes none of those decisions.
- **LibFuturo is unqualified:** research did not establish a current versioned public contract that fits GameCube semantics. Preserve the native API and evaluate it early through an actual installed consumer; do not shape the core around an unverified adapter.
- **Hardware behavior is incomplete:** research Gekko FPU/paired-single, MMU/cache/DMA, GX/VI, DSP/ARAM, DI, SI, EXI and route-specific boot state from primary evidence as selected. Generic 750 material and Dolphin agreement do not establish correctness.
- **No implementation evidence exists yet:** no builds, tests, fixture builds/qualification, hardware runs or CI timing were performed. Validate proposed CMake/compiler floors, host matrix and test harness in the first implementation work. No protected firmware, games, SDKs or raw saves were obtained.

## Sources

### Primary and official documentation

- [Nintendo GameCube technical details](https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Nintendo-GameCube/Technical-Details/Technical-Details-627134.html) — broad component overview, not a complete programmer's reference.
- [GCC C standards](https://gcc.gnu.org/projects/c-status.html), [Clang C status](https://clang.llvm.org/c_status.html), and [Microsoft `/std` option](https://learn.microsoft.com/en-us/cpp/build/reference/std-specify-language-standard-version?view=msvc-170) — host C dialect support.
- [CMake importing/exporting guide](https://cmake.org/cmake/help/latest/guide/importing-exporting/index.html) and [CTest manual](https://cmake.org/cmake/help/latest/manual/ctest.1.html) — install interfaces and test-runner behavior.
- [WG14 C11 draft N1570](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf) and [GCC optimization options](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html) — integer, assertion and floating-point cautions.
- [NXP MPC750 manual](https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf) — base family reference only, not Gekko qualification.
- [devkitPro GameCube rules](https://github.com/devkitPro/devkitppc-rules/blob/master/gamecube_rules), [libogc](https://github.com/devkitPro/libogc), and [GameCube examples](https://github.com/devkitPro/gamecube-examples) — guest build/homebrew ecosystem.
- [Dolphin FAQ](https://dolphin-emu.org/docs/faq/) and [compatibility list](https://dolphin-emu.org/compat/) — product and user-facing feature signals, not GameCubicle demand evidence.

### Implementation observations only

- [Dolphin boot emulation](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/Boot/Boot_BS2Emu.cpp), [paired-single interpreter](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/PowerPC/Interpreter/Interpreter_Paired.cpp), [VI](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/HW/VideoInterface.cpp), and [SI controller](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/HW/SI/SI_DeviceGCController.cpp) — useful subsystem/route examples only; they are neither silicon specifications nor independent correctness oracles.

---
*Research completed: 2026-11-09*  
*Ready for roadmap: yes, after the owner selects the milestone and target profile.*
