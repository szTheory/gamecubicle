# Feature Research

**Domain:** Nintendo GameCube emulator and embeddable machine core  
**Researched:** 2026-11-09  
**Confidence:** MEDIUM

## Scope and Evidence

This is a feature map for the rolling product direction, not a selection of the
first milestone. The owner still chooses that milestone, the exact retail
profile, license, visibility, and publication route. No GameCube hardware run,
firmware use, fixture qualification, or compatibility test was performed here.

**Observed:** Dolphin documents a mature GameCube/Wii emulator with broad title
compatibility, a title-level compatibility scale, host/controller guidance,
audio and graphics issues, and supported disc-image formats. Its public boot
code has distinct executable, IPL, and disc/apploader paths. devkitPro maintains
libogc as a GameCube/Wii C homebrew library, GameCube examples, and target build
rules that produce DOL from ELF.

**Confidence:** MEDIUM for these cross-checked official project observations;
LOW for any adoption-demand claim about the installed consumer, for which no
user evidence was found. The sequencing recommendation is a MEDIUM-confidence
proposal based on dependency scope, not observed implementation cost.

**Proposal:** Keep the first slice small enough to yield an independently
verifiable guest result and a real native-package consumer. Carry the roadmap
forward through homebrew, input, graphics/video, audio, retail boot, disc reads,
persistent media, and title compatibility. The established-emulator sources are
useful product signals, not user interviews or proof of hardware behavior.

## Feature Landscape

### Table Stakes for the Eventual Playable Product

These are the user-facing capabilities that make GameCubicle a useful emulator.
They are **not** all requirements for its first milestone.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Clearly named profile and boot/content routes | A user needs to know what can run and what setup it expects; Dolphin distinguishes individual title outcomes. | HIGH | Keep synthetic entry, homebrew loading, IPL, and disc boot as different claims. Record region/revision and unsupported behavior. |
| Gekko execution, memory behavior, and guest scheduling | Software depends on CPU/FPU semantics, memory visibility, exceptions, and timely device interaction. | HIGH | A useful diagnostic can cover a deliberately narrow subset; playable software requires a growing, explicitly tested subset. |
| GX command processing and VI/XFB scanout | A playable program needs correct guest graphics and a visible display path. | HIGH | A host window or copied framebuffer alone is not GX emulation. Keep graphics interpretation separate from host presentation. |
| DSP/audio and guest-timed sample production | Sound is part of normal play; Dolphin’s FAQ documents audio stutter and its relationship to emulation speed. | HIGH | Guest sound production and host audio buffering/resampling are separate features. |
| Standard controller input | Games expect the GameCube pad’s buttons, main/C sticks, analog triggers and trigger clicks; many use multiple ports. | MEDIUM–HIGH | Model guest sampling and four ports. Host device discovery, calibration, and mapping stay host policy. |
| Disc boot/read behavior and persistent saves | Retail play depends on game content and saving progress. | HIGH | DI behavior, image/container parsing, memory cards, SRAM/RTC, and host durability each need explicit boundaries. Do not conflate save states with memory cards. |
| Usable host path | Players need to launch supported content, map input, see video, hear audio, and stop/reset predictably. | MEDIUM–HIGH | The project has not selected a frontend or host-platform matrix; first prove a headless/native seam, then add the minimum useful host. |
| Honest compatibility reporting | A title that starts is not necessarily playable. Dolphin separates “starts,” menu-only, playable, and perfect outcomes. | MEDIUM | Report what was actually tested, by profile and boot route, with known limits. Do not publish percentages from an unqualified fixture set. |

### Differentiators

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Portable, deterministic, embeddable C machine | Gives tools and host applications a stable core without embedding host clocks, filesystems, devices, or presentation into guest behavior. | HIGH | Project direction; needs lifecycle, ownership, bounded progress, input, raw A/V, content, persistence, and refusal semantics. |
| Independently installed native consumer | Proves an external C consumer can find and use the shipped headers/library after installation or relocation. | LOW–MEDIUM | **LOW-confidence inference, not market evidence:** this catches package, include-path, ABI, and ownership problems that an in-tree build can hide. It proves integration quality, not emulation accuracy or demand. |
| Reproducible, rights-cleared guest fixtures with independent expected results | Lets contributors reproduce semantic failures and separates repeatability from hardware correctness. | MEDIUM | Preserve source/toolchain/version/digest and rights for source, assets, generated bytes, and redistribution. Add wrong-result, malformed-input, timeout, and harness-failure controls. |
| Explicit profile and route status | Makes unsupported instructions, incomplete peripherals, and synthetic startup state understandable to downstream users. | MEDIUM | A diagnostic should say exactly what it does not prove; later compatibility reports should stay scoped by title/profile/route. |

### Anti-Features and Exclusions

| Anti-Feature | Why Requested | Why Problematic | Alternative |
|--------------|---------------|-----------------|-------------|
| Call a direct-entry diagnostic “GameCube boot” or “game compatibility” | It produces an early success story. | It skips firmware, normal executable startup, GX/VI, audio, input, disc, and persistence; the label overstates evidence. | Name the synthetic initial state and semantic subset in every report. Promote each route with its own acceptance evidence. |
| Make firmware or commercial games a bundled dependency | Makes the demo appear complete. | Rights and provenance are separate from emulator code; protected firmware/game content is excluded from this project’s inputs. | Use original fixtures with separately reviewed provenance; keep any later firmware path user-provided and explicitly supported. |
| Treat libogc as the emulator core’s runtime dependency | It provides useful GameCube homebrew APIs and examples. | It is a guest-side SDK/runtime candidate, not a substitute for implementing the machine or its devices. | Use a pinned, source-built libogc guest as a later compatibility probe; keep the portable machine independent. |
| Pull Wii, Triforce, Game Boy Player, or special/network hardware into retail GameCube claims | Existing emulators cover adjacent systems and peripherals. | Each adds distinct hardware, software, and qualification scope. | Keep them as separate future candidates with explicit requirements and profile evidence. |
| Treat agreement with Dolphin as proof of original hardware accuracy | It is a practical reference emulator and test target. | Differential implementations can share errors and do not establish silicon behavior. | Use it as one comparison source; maintain independent semantic expectations and label hardware gaps. |
| Prioritize JIT, graphics enhancements, or multiple renderers before correct guest behavior | These are visible performance/features. | They amplify debugging and maintenance cost before accuracy and adopter value are established. | Start with a measured interpreter/reference path; add acceleration only against correct named workloads. |

## Candidate First-Milestone Comparison

The recommendation below is for roadmap discussion only. The first milestone is
still an owner decision.

| Candidate | Concrete Adopter Value | Complexity and Dependencies | Possible Acceptance Criteria | Limits / Promotion Gate |
|-----------|------------------------|----------------------------|------------------------------|-------------------------|
| **Original fixed-state direct-entry diagnostic + installed consumer** | Gives core integrators a usable C boundary and a reproducible guest-semantic result. It tests lifecycle, bounded execution, memory results, packaging, and downstream linkage early. | LOW–MEDIUM relative to the other candidates. Needs a named synthetic profile, explicit registers/memory/reset state, small CPU/RAM path, original diagnostic source/build provenance, documented C API, package install/relocation, and separate consumer. | Document exact initial state and supported instruction subset; execute the original guest under a declared budget; assert semantic RAM/mailbox output and explicit stop reason; make wrong-result, malformed-load, timeout/no-progress, and harness failures fail; verify a consumer links against an installed/relocated package without source-tree headers; assert refused operations preserve their documented state/output. | **Recommended candidate for owner discussion.** Does not prove DOL/ELF homebrew boot, IPL, retail disc boot, video, audio, game playability, cycle accuracy, or hardware correctness. Promotion requires the next guest route and device behavior to have separate evidence. |
| **Small source-built libogc homebrew slice** | Provides stronger early value to homebrew authors and tests a real guest ABI/runtime plus one observable device path. devkitPro’s maintained examples span system, graphics, devices, filesystem, and audio areas. | MEDIUM–HIGH, depending on the visible result. Needs pinned devkitPPC/libogc versions, fixture rights/provenance, ELF-to-DOL handling or an explicitly named loader path, runtime startup and enough CPU/cache/exception behavior; a visible/input-driven example adds GX/VI and SI/controller semantics. | Build a small original C guest from a documented source revision/toolchain; load it through a specifically named DOL or ELF route; assert an independently expected guest result. For a player-like slice, require a deterministic VI/GX status output and defined standard-pad response, with semantic checks and negative controls. Keep the built guest and toolchain/license inventory reproducible. | Better adopter-facing demonstration, but a minimal homebrew program can pull in broad startup, cache, exception, graphics, or input requirements. It still does not prove IPL/retail boot or broad libogc/game compatibility. Promote after the underlying CPU/memory and selected device seams are bounded. |
| **Firmware/IPL-first** | Could demonstrate a familiar console startup/menu and provide the route to a firmware-led user experience. | HIGH and externally constrained. Requires a lawful, user-provided firmware path with identity/provenance; region/revision-specific IPL mapping and startup state; firmware-visible devices; then a separate disc/DI/apploader path if games are the goal. | Before any implementation is claimed, define an admitted user-provided firmware input contract and target profile. Acceptance would have to show the named IPL reaches its expected menu/state, then separately verify disc identification/read/apploader/title progress with independent expected results and explicit failure behavior. | Defer. Firmware is not available as a project fixture, and the source/rights path is unresolved. Dolphin’s code has separate executable, IPL, and disc paths, so IPL is a product choice rather than a prerequisite for every later executable or disc route. It is not a compact first proof. |

### Suggested Roadmap Sequence (Proposal, Not Selection)

1. **Core semantic proof and native adoption:** use the direct-entry diagnostic and installed consumer to settle the profile/reset contract, bounded machine behavior, fixture provenance, C lifecycle, and package usability.
2. **Guest-program proof:** admit an original source-built homebrew program. Start with the narrowest useful runtime result; expand to GX/VI output and controller input when their guest boundaries are ready. Do not label a homebrew slice as retail boot.
3. **Playable A/V/input loop:** build guest-timed GX/VI, DSP/audio, and standard-pad semantics as separate observable paths, then combine them in a small playable rights-cleared program.
4. **Content and persistence:** add the chosen DOL/ELF or disc routes with explicit startup state; define DI reads/apploader/disc changes and EXI memory-card/SRAM/RTC persistence independently.
5. **Boot and compatibility expansion:** add IPL only after the lawful input route is resolved, and grow title coverage with profile-specific, independently checked evidence. Keep performance work tied to measured correct workloads.

### Feature Dependencies

```text
Named profile + machine lifecycle + deterministic guest-time bounds
    └──> CPU/RAM semantics and explicit initial state
            └──> direct-entry diagnostic
                    └──> installed/relocated native consumer

CPU + memory/cache/exception startup + executable loader + libogc runtime
    └──> source-built homebrew slice
            ├──> GX command processing + VI/XFB scanout -> visible guest output
            ├──> SI protocol + sampling -> standard-pad input
            └──> DSP/ARAM timing -> guest audio

Disc source + DI commands/timing + boot/apploader path
    └──> retail disc software route

EXI protocol + separately identified card storage + host durability policy
    └──> memory-card saves

Lawful firmware input + IPL mapping/region state
    └──> IPL/menu route (separate from executable and disc routes)
```

Snapshots depend on full machine/device/event/media identity and should follow
the state model; they are not a shortcut to memory-card persistence or boot
qualification.

### Acceptance-Evidence Guidance

- Keep initial-state manifests and route names in test reports so a successful
  direct-entry run cannot be mistaken for an IPL or retail-disc run.
- Verify guest semantics with literal expected state/output derived independently
  from the fixture. A stable hash proves repeatability only; emulator agreement
  does not prove hardware fidelity.
- Track missing/skipped fixtures as failures of evidence inventory when the
  feature claims require them. Include wrong-output, malformed-input, timeout,
  no-progress, and harness-failure controls.
- Separate machine, package consumer, host presentation, firmware/content, and
  hardware evidence. A successful installed consumer says nothing about game
  compatibility; a video frame says nothing about GX accuracy without semantic
  checks.

## Competitor and Ecosystem Signals

| Signal | Public Evidence | GameCubicle Implication |
|--------|-----------------|-------------------------|
| Playability is title-specific | Dolphin’s compatibility list rates titles from broken/menu/start states through playable and perfect; its FAQ describes a high-compatibility GameCube/Wii emulator. | Publish scoped, useful compatibility evidence eventually; do not make compatibility the first milestone’s success metric. |
| Graphics, audio, controllers, and content formats shape user experience | Dolphin’s FAQ and guides document controller configuration, audio stutter, graphical issues, and supported dump formats. | These are future table stakes. Keep each guest device and the host integration observable as it is added. |
| Boot paths have distinct setup work | Dolphin’s public code handles DOL/ELF executables, IPL, and disc boot/apploader separately. | Preserve route-specific initial state and claims; direct entry is a valid early test seam but not an alias for retail boot. |
| Homebrew has an active C toolchain ecosystem | devkitPro documents libogc as a GameCube/Wii C library, publishes GameCube examples, and maintains target rules that compile/link ELF and convert it to DOL. | A homebrew fixture is a realistic later adopter probe. Treat toolchain/runtime as a guest test dependency, not an emulator-core runtime dependency. |

## Sources

- [Dolphin FAQ](https://dolphin-emu.org/docs/faq/) — product description, host support, controller, audio, graphics, and dump-format guidance (official project documentation; accessed 2026-11-09).
- [Dolphin Compatibility List](https://dolphin-emu.org/compat/) — title-level outcome categories and current examples (official project; accessed 2026-11-09).
- [Dolphin boot implementation](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/Boot.cpp) and [BS2/apploader implementation](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/Boot_BS2Emu.cpp) — implementation observations only, not a hardware specification (official source; accessed 2026-11-09).
- [devkitPro/libogc](https://github.com/devkitPro/libogc) — project description and public C library source (official project repository; accessed 2026-11-09).
- [devkitPro GameCube examples](https://github.com/devkitPro/gamecube-examples) and [release history](https://github.com/devkitPro/gamecube-examples/releases) — source examples and recent upstream changes (official project repository; accessed 2026-11-09).
- [devkitPPC GameCube build rules](https://github.com/devkitPro/devkitppc-rules/blob/master/gamecube_rules) — target flags, libogc paths, and ELF-to-DOL conversion (official project repository; accessed 2026-11-09).
- [devkitPro package repository](https://github.com/devkitPro/pacman-packages) — lists libogc and GameCube examples among installable packages (official project repository; accessed 2026-11-09).

---
*Feature research for: GameCubicle*
*Researched: 2026-11-09*
