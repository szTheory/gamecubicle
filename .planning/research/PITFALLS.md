# Domain Pitfalls

**Domain:** Nintendo GameCube emulator core, native embedding, and qualification  
**Researched:** 2026-11-09  
**Confidence:** MEDIUM

## Research Limits

This is a greenfield review: there is no implementation, test suite, CI timing, or qualified GameCube route to inspect. The official Nintendo overview identifies separate Gekko, Flipper, disc, and DSP hardware, but the public CPU manual found here is for the broader MPC750 family, not a Gekko specification. Exact Gekko/FPU/MMU/cache timing, Flipper behavior, and device edge cases remain open. LibFuturo fit is unqualified; do not flatten GameCube requirements to make an adapter fit.

The first milestone, exact retail profile, and license remain owner decisions. The comparisons below challenge candidate routes; they do not select one.

## Critical Pitfalls

### 1. A CPU test passes because its oracle repeats the emulator's mistake

**What goes wrong:** A diagnostic and its expected values are generated from the same interpreter, or success is only a matching output hash. A consistent wrong result then looks correct.

**Why it happens:** The first executable is small and deterministic, so implementation agreement is mistaken for hardware evidence. PPC-family manuals also separate instruction semantics from processor-specific timing; the MPC750 manual says timing varies across family implementations. It is useful background, not a Gekko timing contract. [NXP MPC750 User Manual](https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf), [Nintendo GameCube technical details](https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Nintendo-GameCube/Technical-Details/Technical-Details-627134.html).

**How to avoid:** Define the supported Gekko subset and initial state. Derive expected register/RAM/mailbox values independently from documented instruction semantics or a separately reviewed reference. Label retired-instruction limits as watchdog/work budgets, never hardware cycles. Keep instruction, guest-time, and device-event accounting distinct. In portable C, use explicit unsigned operations for wraparound and checked address math; C signed overflow is undefined and signed shifts have restrictions. Do not assume host floating point implements guest rounding, NaNs, exceptions, paired-single or quantized operations; avoid `-ffast-math` in correctness paths unless each relaxation is justified and covered. [WG14 C11 draft N1570](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf), [GCC floating-point options](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html).

**Warning signs:** Expected values were copied from emulator output; only hashes or interpreter/JIT agreement are asserted; unsupported instructions silently act as no-ops; “cycles” equal retired instructions; host `float` or compiler flags decide guest edge behavior.

**Phase to address:** First diagnostic/core phase; revisit when adding FPU, paired-single, translation, cache visibility, or device scheduling.

**Negative control:** Change one expected mailbox/register value and require failure. Run an unsupported opcode and require an explicit unsupported/fault result. A test that only checks repeatability must not satisfy semantic qualification.

### 2. Synthetic entry is reported as console boot or compatibility

**What goes wrong:** A program started at a hand-authored PC/register/RAM state is called “booted,” or its success is advertised as IPL, firmware, disc, libogc, or game compatibility.

**Why it happens:** All routes eventually execute PowerPC code, but they have different startup and device prerequisites. Dolphin's implementation illustrates the distinction: its GameCube BS2 emulation sets machine state and runs disc apploader work, while explicitly skipping IPL. This is implementation evidence, not a hardware specification. [Dolphin Boot_BS2Emu.cpp](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/Boot/Boot_BS2Emu.cpp).

**How to avoid:** Name each route and record its initial registers, memory map, translation state, profile, firmware/media prerequisites, and unsupported paths. Keep synthetic direct entry, source-built DOL/ELF, IPL HLE, and firmware/disc boot as separate acceptance claims. Make milestone and release notes state the tested route and profile. A direct-entry result is useful only if the roadmap has a concrete next slice toward useful homebrew/playability.

**Warning signs:** “GameCube boots” appears in a report without a route/profile; a loader test is used as evidence for firmware; a PPC test is called a game compatibility result; the diagnostic has no follow-on path.

**Phase to address:** First milestone discussion and diagnostic phase for claims; homebrew and boot/disc phases for expanded routes.

**Negative control:** Tag evidence with its boot route and reject a synthetic-entry run when the acceptance inventory requests IPL or disc boot. Keep “hardware-tested” and “release-ready” false unless those exact claims have their own evidence and authority.

### 3. A host framebuffer is mistaken for GX emulation

**What goes wrong:** A colored buffer, drawn triangle, or screenshot is presented as proof of Flipper/GX behavior even though guest FIFO commands, state, EFB operations, and VI scanout were bypassed.

**Why it happens:** Host presentation is easy to observe; command processing and guest-visible graphics state are harder to validate. Nintendo identifies Flipper as a distinct system LSI with embedded frame-buffer hardware, so a host buffer is only an output surface, not evidence of that machine path. [Nintendo GameCube technical details](https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Nintendo-GameCube/Technical-Details/Technical-Details-627134.html).

**How to avoid:** Keep GX command/state processing, EFB/copy behavior, VI scanout, and host presentation as explicit boundaries. In a graphics phase, assert guest-visible state or known pixels produced through the guest command path; call a software renderer a reference path only for the behaviors it actually covers.

**Warning signs:** Tests write directly to the output buffer; a renderer screenshot is the only oracle; no test distinguishes GX output from VI timing/scanout or presentation conversion.

**Phase to address:** GX/VI phase, after the bounded CPU/native boundary exists.

**Negative control:** Directly clear or overwrite the host buffer while leaving guest graphics state unchanged; the guest-scene assertion must fail.

### 4. Host devices collapse distinct guest machine boundaries

**What goes wrong:** Host axes/buttons are treated as raw SI behavior; host audio playback stands in for DSP/Ai output; RAM copies stand in for ARAM DMA; a file path stands in for DI semantics; or card persistence is merged with snapshots/configuration.

**Why it happens:** A demo can be made to look responsive by wiring host callbacks directly into convenient buffers. That hides port identity, sampling time, protocol packing, transfer completion/errors, interrupt ordering, card identity, and guest-visible refusal behavior.

**How to avoid:** Model DSP/sample generation, ARAM transfers, VI scanout, SI polling, EXI cards, and DI reads as separate observable boundaries with deterministic guest-time completion. Keep physical mappings, clocks, filesystem access, presentation, and durable writes in the host. Make four pad ports, analog axes/triggers, digital trigger clicks, rumble, disconnect/origin, media identity, and persistence policy explicit when their phases arrive. Dolphin's SI code is useful implementation evidence for origin and mode-dependent packing, not a hardware oracle. [Dolphin SI controller implementation](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/HW/SI/SI_DeviceGCController.cpp).

**Warning signs:** One “frame” call hides unbounded device work; input is sampled from wall-clock callbacks mid-advance; card writes are immediately durable; audio/video output is treated as proof of guest timing; a DI error leaves a partially changed machine.

**Phase to address:** Native contract now; separate input, GX/VI/audio, disc, and persistence phases as each capability is implemented.

**Negative control:** For each boundary, inject one wrong port, absent device/media, failed transfer, or refused write and verify the documented error, guest progress, and state/output postconditions. Unsupported routes must report unsupported instead of returning plausible success.

### 5. Loader/parser errors overflow or partially mutate the machine

**What goes wrong:** Untrusted executable/container/state lengths overflow during offset arithmetic, sections escape guest RAM, entry points land outside loaded executable bytes, or rejection occurs after memory/state has already changed.

**Why it happens:** Format fields are trusted before range checks; `offset + size` is computed in a narrow/signed type; a loader mixes parsing with writes; refusal behavior is unspecified.

**How to avoid:** Set explicit input and output caps. Validate file length, alignment, section ranges, entry point, and total allocation using checked arithmetic before forming pointers or committing state. Parse/validate first, then commit; define which state/output fields remain unchanged on refusal. Keep firmware, disc, and snapshot readers on the same bounded-input discipline.

**Warning signs:** Direct casts from input bytes; unchecked `offset + length`; allocation driven by guest metadata; malformed load can change PC, RAM, A/V, or prior machine state.

**Phase to address:** First loader/API phase; repeat for each later format and snapshot importer.

**Negative control:** Exercise truncated headers, overflow-sized sections, unaligned/out-of-range addresses, invalid entries, and inputs over the cap. For every refusal, assert no partial guest-state or output mutation.

### 6. Fixture rights and expected-result ancestry are assumed

**What goes wrong:** A top-level repository license is treated as permission for unrelated firmware/game/save/SDK bytes, generated artifacts, assets, or copied emulator code; expected output has no independent provenance.

**Why it happens:** Build outputs look like project-owned data, and a public test repository or emulator license is mistaken for both fixture permission and hardware authority.

**How to avoid:** Admit only original or explicitly rights-cleared fixtures. Record source/revision, toolchain/build recipe, source and binary digests, dependencies/assets/notices, route/profile preconditions, expected-result source, and redistribution rights per fixture. Never infer hardware correctness from matching another emulator. Keep protected firmware, games, raw saves, and SDK material out of the repository. Repository licensing documentation is a starting point for examining the actual license, not proof for every included artifact. [GitHub repository licensing documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).

**Warning signs:** “Generated” is the only provenance; expected values came from the implementation under test; a fixture has no per-file notice or authoring recipe; a download is presented as an admitted test asset.

**Phase to address:** Fixture admission before the first diagnostic; repeat at each new fixture, dependency, content, or release artifact.

**Negative control:** Remove or invalidate one fixture manifest field and require admission/qualification to fail. Flip an expected semantic result and require the guest test to fail.

### 7. The installed consumer accidentally uses the source or build tree

**What goes wrong:** The public C header compiles in-tree, but a downstream consumer fails after install/relocation or silently imports headers/libraries from the checkout.

**Why it happens:** Build-tree include paths leak into exported targets, absolute paths are embedded in package metadata, or the consumer test is built with the producer's include/library directories still visible. CMake documents separate build/install interfaces and warns that build-directory paths are invalid for downstream projects. [CMake Importing and Exporting Guide](https://cmake.org/cmake/help/latest/guide/importing-exporting/index.html).

**How to avoid:** Export relocatable install targets and build a separate consumer from the installed package prefix. Relocate that prefix and ensure source/build directories are absent from include and library resolution. Verify the selected package/library path, public lifecycle, refusal semantics, and ownership contract through that consumer.

**Warning signs:** Consumer includes `../src` or generated build headers; package metadata contains checkout paths; only an adapter compile or source-tree example is tested.

**Phase to address:** First native API/package phase, alongside the diagnostic.

**Negative control:** Make source/build-tree headers unavailable to the consumer and put a conflicting package on another prefix; require the relocated package alone to supply the expected API/library identity.

### 8. The test suite goes green without checking the result

**What goes wrong:** `assert` checks disappear in optimized builds, test discovery finds no tests, all required tests skip, or a broken harness converts guest failure into success.

**Why it happens:** C `assert` is defined as a no-op when `NDEBUG` is set, and command-line CTest can treat “no tests” as normal unless configured otherwise. [WG14 C11 draft N1570](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf), [CTest `--no-tests` documentation](https://cmake.org/cmake/help/latest/manual/ctest.1.html).

**How to avoid:** Use always-on test checks that return failure independently of `NDEBUG`. Maintain an explicit required-test inventory and require each required case to report `PASS`; fail on empty or all-skipped runs. Separate guest failure, timeout/no-progress, malformed output, missing output, and harness failure in the report.

**Warning signs:** Assertions are the only checks; CI logs say zero tests or all skipped but exit zero; a timeout or malformed harness report is parsed as success; expected semantic outputs are never compared.

**Phase to address:** First test harness/CI phase; keep the check as a release gate.

**Negative control:** Compile and run the harness with `NDEBUG`; deliberately invert one check; remove all required tests; force all cases to skip; corrupt the guest result and harness report. Every control must make the job fail for the intended reason.

## Moderate Pitfalls

### CI cost grows before feedback is useful

**What goes wrong:** Duplicate configuration/build/fetch work or an oversized matrix slows iteration until developers bypass the canonical check.

**Prevention:** Begin with one fast local check aligned with required CI. After the first CI run, measure critical-path time, duplicate work, setup/fetches, and distinct failure coverage. Optimize measured waste without removing a unique check; add caches, concurrency, or dependencies only when measured value exceeds their complexity. No GameCubicle CI baseline exists yet.

**Warning signs:** Same target is rebuilt across lanes without distinct coverage; most time is setup; CI is materially slower than the local canonical check.

**Phase to address:** First CI setup and every closeout/release review.

**Negative control:** Remove a required semantic check from the inventory and confirm CI fails; efficiency changes must preserve that failure detection.

## Adversarial Milestone Comparison

| Candidate | What it can prove | Main trap | Evidence that would justify it |
|---|---|---|---|
| Original synthetic-entry diagnostic + installed native consumer | A bounded guest instruction subset, semantic RAM/mailbox results, and real install/relocation behavior | It can become a toy and says nothing about IPL, disc boot, GX, or game compatibility | Independent semantic oracle, malformed/timeout/wrong-result controls, explicit synthetic state, and a concrete follow-on path toward homebrew/playable software |
| Small libogc vertical slice | More adopter-facing startup/runtime behavior and a realistic homebrew route | CRT, OS calls, interrupts, devices, and implicit startup requirements can widen the milestone; a stubbed libogc service can overstate support | A source-built original program with pinned toolchain, explicit runtime/API dependencies, narrow guest-visible result, independent oracle, and the same installed consumer |
| Firmware-first boot | A route closer to user-facing console/disc startup | Requires lawful firmware/content provisioning and couples CPU, memory, IPL, drive, profile, and device behavior before a small semantic win | Owner-authorized rights-cleared inputs, exact profile/revision, independently evidenced boot expectations, and a bounded disc/firmware scope |

The direct-entry route is the smallest proof boundary, not an automatic best milestone. Prefer it only if its acceptance is meaningful to an API/core adopter and the roadmap immediately carries homebrew, GX/VI, audio, boot/disc, and persistence forward. Prefer libogc if a small reproducible vertical slice fits and delivers more adopter value without hidden stubs. Firmware-first needs a separate scope/rights decision; no protected content is part of this research.

## Phase-Specific Warnings

| Phase topic | Likely pitfall | Required mitigation/evidence |
|---|---|---|
| CPU + synthetic entry | Wrong host semantics, self-derived oracle, cycle overclaim | Named Gekko subset/state; checked C arithmetic; independent vectors; watchdog described as instruction budget |
| Native C API + package | Source-tree-only success or ambiguous refusal | Installed/relocated consumer; lifecycle and ownership checks; refusal postconditions |
| GX/VI + audio + input | Host outputs bypass guest devices | Guest command/protocol paths and deterministic guest-time assertions per boundary |
| DOL/ELF, IPL, disc | Loader success overclaimed as boot | Separate route/profile inventories and route-specific fixture/oracle provenance |
| EXI/persistence/snapshots | Guest writes confused with host durability | Stable media identity, bounded parsing, rejection without mutation, explicit durability guarantee |
| CI/release | Empty/compiled-out tests or claims broader than evidence | Required inventory, negative controls, measured CI critical path, exact tested artifact and authorized release scope |

## Confidence and Open Questions

Confidence is MEDIUM overall: C, GCC, CMake, and Nintendo public documentation directly support the portability/build/test cautions. The architecture warnings are reasoned boundaries and emulator-code observations, not hardware qualification. Gekko-specific timing, FPU edge behavior, MMU/cache/DMA visibility, Flipper/GX/VI timing, and device protocols need phase-specific primary evidence; generic PPC750 manuals and agreement with Dolphin are insufficient. The exact first milestone, retail revision/region, LibFuturo fit, license, visibility, and publication channel remain open decisions.

## Sources

- [Nintendo GameCube technical details](https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Nintendo-GameCube/Technical-Details/Technical-Details-627134.html) — manufacturer overview of the named processor/system components; not a complete programmer's reference.
- [NXP MPC750 RISC Microprocessor Family User Manual](https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf) — vendor CPU-family manual for instruction, timing, MMU, and cache distinctions; not a Gekko specification.
- [WG14 C11 committee draft N1570](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf) — C integer and `assert` semantics.
- [GCC Optimize Options](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html) — host floating-point optimization behavior.
- [CMake Importing and Exporting Guide](https://cmake.org/cmake/help/latest/guide/importing-exporting/index.html) — build-tree versus install-tree package interfaces.
- [CMake CTest manual](https://cmake.org/cmake/help/latest/manual/ctest.1.html) — no-tests behavior.
- [Dolphin GameCube BS2 emulation source](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/Boot/Boot_BS2Emu.cpp) and [SI controller implementation](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/HW/SI/SI_DeviceGCController.cpp) — useful implementation observations only; not independent hardware oracles.
- [GitHub repository licensing documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) — a prompt to inspect repository license terms; not fixture-specific rights evidence.

---
*Pitfalls research for: GameCubicle*  
*Researched: 2026-11-09*
