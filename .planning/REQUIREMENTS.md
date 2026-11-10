# Requirements: GameCubicle

**Defined:** 2026-11-09
**Core Value:** Run rights-cleared GameCube software faithfully through a
deterministic machine with reproducible behavior and integration evidence.
**Status:** Proposed first milestone — owner selection pending. These
requirements make the recommendation reviewable; they do not authorize
implementation or publication. No requirement is verified yet.

## v1 Requirements

Here v1 means the initial diagnostic milestone, not a playable product release
or software-version promise. The proposed route is a named synthetic direct-entry
profile targeting a narrow Gekko-compatible integer subset. Region, board/firmware
revision and video mode remain unqualified and deferred because the route does
not exercise them. The profile must never imply retail reset/boot equivalence.

### Original guest execution

- [ ] **GUEST-01**: An embedding developer can identify the synthetic route's exact initial registers, memory layout, entry state, supported instruction subset and unsupported facilities from a versioned profile description.
- [ ] **GUEST-02**: A developer can reproduce an original guest's bytes from project-owned source or a documented literal instruction generator, with source/binary digests, build-tool versions, rights and an independently derived expected-result explanation.
- [ ] **GUEST-03**: A native caller can execute the diagnostic's documented integer, branch and aligned big-endian memory operations and observe the expected guest-written RAM/mailbox values.
- [ ] **GUEST-04**: A caller receives an explicit unsupported-operation result identifying the guest location when execution reaches behavior outside the declared subset.

### Native machine and bounded progress

- [ ] **CORE-01**: A C caller can create, reset and destroy a machine under documented ownership, content-lifetime and error rules without host filesystem, clock, presentation or physical-device dependencies inside guest execution.
- [ ] **CORE-02**: A caller can advance with a finite retired-instruction work budget and distinguish completion, budget exhaustion and faults with exact reported progress; zero and excessive budgets have documented bounded behavior.
- [ ] **CORE-03**: A caller can inspect declared registers and RAM without triggering guest I/O side effects or changing machine state.
- [ ] **CORE-04**: A caller can repeat or split a diagnostic run into bounded advances and obtain the same final semantic state under the same declared inputs; reports label work counts as instructions rather than hardware cycles.
- [ ] **CORE-05**: A caller can operate two machines independently and reset one without changing the other or leaving stale prior-run state.
- [ ] **CORE-06**: A caller can query the synthetic route's supported capabilities and receive documented refusal for unavailable boot, input, A/V, media and snapshot operations without placeholder success.

### Bounded untrusted input and refusal

- [ ] **SAFE-01**: A caller can submit bounded direct-entry content with checked size/address/alignment/entry arithmetic, and invalid, truncated, overflowing or out-of-range input is rejected before execution.
- [ ] **SAFE-02**: A rejected load or invalid API request preserves the machine and caller outputs according to explicit, tested transactional postconditions.
- [ ] **SAFE-03**: A looping or non-completing guest returns at the declared work bound, while an external harness deadline detects a stuck core or harness and reports failure.

### Installed integration

- [ ] **PKG-01**: An independent C consumer can discover an installed GameCubicle package, link its public target and execute the diagnostic using only installed public artifacts.
- [ ] **PKG-02**: The same consumer works after the install prefix is relocated, with source/build-tree lookup excluded and package/header/library identity checked against the chosen prefix.
- [ ] **PKG-03**: A developer can build the core in explicit C17 using the canonical local workflow, with documented tool versions, tested host coverage and unavailable proposed coverage clearly separated.
- [ ] **FIT-01**: An adopter can review an early LibFuturo fit assessment covering ownership, bounded time, analog controls/ports/rumble, raw A/V, firmware, disc sources and media/state identity; adoption remains unqualified unless a current reviewable contract and installed consumer establish the actual route.

### Meaningful qualification

- [ ] **TEST-01**: A developer can run one canonical local check that requires a named evidence inventory and fails on missing, empty or all-skipped required checks, including optimized builds with always-on assertions.
- [ ] **TEST-02**: The qualification harness demonstrates rejection of deliberately wrong guest results, missing output, malformed input/report, guest failure, timeout/no progress and harness failure, rather than reporting false success.
- [ ] **TEST-03**: A developer can run targeted memory/undefined-behavior checks at implemented native/load/execute seams, with failures and unavailable tools reported explicitly.
- [ ] **TEST-04**: Maintainers have locally verified CI commands aligned with the canonical check, and any hosted execution/timing evidence is reported only when a configured authorized provider actually runs it; measured duplicate work is addressed before speculative matrix/caching growth.
- [ ] **DOC-01**: A user can read a self-contained capability/evidence report distinguishing synthetic guest semantics, package integration, unavailable hardware/boot/game evidence and the next playable-software milestones, without private locators or unsupported accuracy claims.

## v2 Requirements

Rolling candidates, outside the initial diagnostic milestone. Promote through
explicit milestone selection and focused research, not automatic phase advance.

- **BOOT-01**: Load one original source-built DOL/ELF program with route-specific startup state, provenance and independent semantic checks; qualify libogc services only as actually exercised.
- **CPU-01**: Expand Gekko instruction/system/FPU/paired-single behavior, translation, cache visibility and scheduling against independent documented expectations.
- **VIDEO-01**: Produce a narrow guest-command GX/EFB/copy-to-VI result with objective checks separate from host presentation.
- **INPUT-01**: Model four standard SI pad ports with main/C-stick axes, analog triggers, digital clicks, origin/disconnect and rumble; host mapping/calibration remains host policy.
- **AUDIO-01**: Produce guest-derived DSP/AI audio and observable ARAM transfers under deterministic scheduling, with separate host playback policy.
- **PLAY-01**: Run a small original rights-cleared program with an input-driven play loop and meaningful audio/video assertions.
- **DISC-01**: Add selected DI/container/disc/apploader behavior and boot routes with lawful inputs, media identity and explicit completion/error semantics.
- **MEDIA-01**: Add EXI cards, SRAM/RTC and deterministic time inputs with per-device identity and separate host durability semantics.
- **STATE-01**: Restore bounded identity-checked snapshots including scheduled events and device/media state, without conflating them with persistent card export.
- **PERF-01**: Improve measured correct-workload performance, considering JIT and host graphics acceleration only after profiling.
- **HOST-01**: Add a usable host frontend and optional bridges that preserve the native machine contract.

## Out of Scope

| Feature/action | Reason |
|----------------|--------|
| Retail firmware/disc boot or general game/libogc compatibility in v1 | Synthetic entry cannot prove these routes; broad coupled implementation and rights inputs are deferred |
| GX/VI, DSP/ARAM/audio, SI, DI and EXI implementations in v1 | Separate observable machine boundaries; outside the bounded integer diagnostic |
| Hardware-cycle or pixel-perfect claims | No independent target hardware qualification exists |
| Wii, Triforce, Game Boy Player and special/network peripherals | Separate product targets, not baseline GameCube scope |
| Protected firmware, games, SDKs or raw saves | No authority or fixture admission for protected content |
| Shared LibFuturo edits or assumed adoption | No qualified GameCube route or sibling-write authority |
| License selection, remote creation, visibility changes, first publication or release | Reserved material owner decisions; local work can proceed separately after scope selection |

## Traceability

Each proposed v1 requirement maps to exactly one proposed initial phase.
**Milestone gate: PENDING OWNER.** These mappings make the recommendation
reviewable; they do not select or authorize the milestone. No requirement is
verified. Future candidates have no initial phase numbers or mappings.

| Requirement | Phase | Status |
|-------------|-------|--------|
| GUEST-01 | Phase 1 | Pending owner selection |
| GUEST-02 | Phase 1 | Pending owner selection |
| GUEST-03 | Phase 1 | Pending owner selection |
| GUEST-04 | Phase 1 | Pending owner selection |
| CORE-01 | Phase 1 | Pending owner selection |
| CORE-02 | Phase 1 | Pending owner selection |
| CORE-03 | Phase 1 | Pending owner selection |
| CORE-04 | Phase 1 | Pending owner selection |
| CORE-05 | Phase 2 | Pending owner selection |
| CORE-06 | Phase 2 | Pending owner selection |
| SAFE-01 | Phase 2 | Pending owner selection |
| SAFE-02 | Phase 2 | Pending owner selection |
| SAFE-03 | Phase 2 | Pending owner selection |
| PKG-01 | Phase 3 | Pending owner selection |
| PKG-02 | Phase 3 | Pending owner selection |
| PKG-03 | Phase 1 | Pending owner selection |
| FIT-01 | Phase 1 | Pending owner selection |
| TEST-01 | Phase 1 | Pending owner selection |
| TEST-02 | Phase 2 | Pending owner selection |
| TEST-03 | Phase 2 | Pending owner selection |
| TEST-04 | Phase 3 | Pending owner selection |
| DOC-01 | Phase 3 | Pending owner selection |

**Proposed coverage:** 22/22 v1 requirements mapped exactly once; no orphans or duplicates.

---
*Last updated: 2026-11-09 after research; proposal pending owner milestone selection.*
