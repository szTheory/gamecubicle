# GameCubicle

## What This Is

GameCubicle is a new Nintendo GameCube emulator for people who want faithful,
useful play and developers who need an embeddable, deterministic machine.
The core should be portable C, with a clear native interface and independently
verified host integration. Playable rights-cleared software and broader
compatibility remain the product direction beyond early diagnostic milestones.

## Current State

Two milestones are complete locally. The C17 deterministic native core preserves
its original synthetic integer route and now loads original DOL and static ELF32
big-endian PowerPC fixtures through the bounded `homebrew-flat-mem1-1` profile.
Checked transactional parsing, owned reset images, complete refusal preservation,
private allocation-failure tests, actual ASan/UBSan and independently copied
installed/relocated C consumers have current evidence. All 22 v0.1 and all 19 v0.2
selected requirements passed independent verification and integration.

v0.3 Compiler-built homebrew execution is selected. The completed original standard-library-built assembly
fixtures do not qualify external compilers, C/EABI/libogc, retail startup/boot,
hardware timing, devices, games, other hosts or hosted CI. No license, visibility,
software release or publication is selected.

## Current Milestone: v0.3 Compiler-built homebrew execution

**Goal:** An adopter can run one admitted externally compiled original freestanding C
program through the deterministic native API and installed/relocated package.

**Target features:**
- Pinned Zig producer with original C caller/callee, explicit startup and stack,
  real static ELF output, strict provenance and byte-for-byte rebuild evidence.
- Only the measured PowerPC call/return/integer/stack forms required by that guest,
  with independent architectural vectors and preserved synthetic behavior.
- Offline canonical semantic/sanitizer checks, complete reset/refusal evidence and
  exact installed/relocated caller-owned ELF consumption.

Scope follows the upstream producer/architecture/verification research and adversarial
review in `research/v0.3-*.md`, under the owner's instruction to adopt the synthesized
recommendations. General EABI/CRT/libogc, devkitPPC/GCC, retail boot, hardware timing,
devices, publication and license selection remain outside this milestone.

## Core Value

Run rights-cleared GameCube software faithfully through a deterministic machine
whose behavior and integration claims are supported by reproducible evidence.

## Requirements

### Validated

- Verified complete compiled RAM/GPR/CR/PC/LR fault/refusal/reset/continuation and profile/instance boundaries under normal and real sanitizers — v0.3 Phase8.

- Verified pinned external compiler-built original C-to-C stack/LR ELF execution, strict offline admission/reproduction and native normal/ASan evidence — v0.3 Phase7.

- Verified installed/relocated DOL and ELF consumption, exact current input/artifact
  receipts, specific failure controls, useful canonical CI routing and public
  qualification with no human UAT — v0.2 Phase 6.

- Verified static ELF32 BE PowerPC and unchanged DOL fixture, independent semantics, complete cross-format refusal/reset, bounded campaigns and private actual-source allocation-failure/instrumentation/exclusion proof — Phase 5.

- Verified original project-assembled DOL through the explicit 24 MiB flat homebrew native route, exact startup/map, bounded independent mailbox result, DOL refusals, reset/ownership and legacy regression — Phase 4.

- Verified original synthetic guest through a deterministic native C API with independently expected results, copied-content lifecycle, bounded progress and inspection — Phase 1.
- Verified local strict-C17 Release workflow with named evidence/failure controls and original-fixture provenance — Phase 1.
- Completed early LibFuturo fit assessment; adoption remains unqualified — Phase 1.
- Verified transactional load/refusal, independent instances, strict harness failures and actual ASan/UBSan native execution — Phase 2.

- Verified byte-identical installed/relocated package through an independent C consumer, stale-evidence refusal, locally executed CI commands and measured workflow cost — Phase 3.

### Active

- [ ] An admitted external producer builds a real original freestanding C ELF with
  runtime input and compiled C-to-C call/return/stack behavior.
- [ ] The bounded native machine implements the required measured CPU subset,
  preserving startup, ownership, reset, refusal and synthetic contracts.
- [ ] Independent semantic/architecture/negative evidence and installed/relocated
  exact-artifact consumption qualify that one fixture with explicit limits.

### Out of Scope

- Wii, Triforce, Game Boy Player and special/network peripherals are separate
  candidates, outside the baseline retail GameCube scope.
- Protected firmware, games, raw saves and SDK material cannot be acquired or
  committed as part of kickoff. Fixture code, tools, assets, generated bytes and
  redistribution require separate provenance and rights evidence.
- Remote creation, publication, paid services and physical testing require their
  applicable authority. No license, visibility or release channel is selected.
- Sibling-project changes and inherited qualification claims are excluded.

## Context

The owner selected the name GameCubicle and the Nintendo GameCube product
direction. Name selection does not establish trademark clearance. The bootstrap
is dated research input, not a frozen ABI, dependency, license or milestone.
Existing emulator prior art must inform concrete adopter value and verification;
agreement with another emulator alone does not establish hardware accuracy.

The repository initially contained instructions, an autonomy policy and planning
configuration, with no source, tests, remote or formal project records. No
hardware, firmware or game qualification has been performed. The original
synthetic fixture now has local semantic evidence; this does not qualify retail hardware. Research
must independently check material public claims and distinguish observations,
proposals, decisions and unknowns.

The owner selected the recommended first milestone on 2026-11-09: a small original PowerPC diagnostic under an
explicit synthetic direct-entry state, semantic RAM/mailbox assertions, bounded
execution and a public C API consumed from an installed/relocated package.
The libogc-first and firmware-first alternatives remain deferred. Diagnostic success must never be
described as console boot, cycle accuracy, GX emulation or game compatibility.

## Constraints

- **Language:** Prefer portable C; select edition/toolchain from evidence. Reopen
  Rust/C++ only for a concrete need. Host acceleration belongs behind boundaries.
- **Machine:** One deterministic machine owns guest state and scheduling. Host
  clocks, files, devices, presentation and durable writes stay outside.
- **Interface:** Specify ownership, lifecycle, input sampling, bounded progress,
  raw A/V, content/firmware, media, snapshots and refusal postconditions before
  claiming each capability. In-process embedding is not a security sandbox.
- **Evidence:** Use original or admitted fixtures, independent expected results,
  explicit test inventories and negative controls. Retired instructions are not
  hardware cycles; repeatability is not hardware correctness.
- **Dependencies:** Prefer small flat dependencies; justify runtime and build
  roles separately. No speculative downloads or unqualified API adoption.
- **Workflow:** Follow AUTONOMY.md. Routine reversible choices proceed within
  selected scope, including required verification, review and bounded fixes.
  Preserve real milestone, rights, publication, cost and safety gates.
- **Public artifacts:** Use self-contained public citations; omit private paths,
  cross-project history, protected content, credentials and business identifiers.

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Name and target: GameCubicle, Nintendo GameCube | Explicit owner direction | Accepted |
| Prefer portable C and a deterministic native machine boundary | Explicit owner direction | Implemented C17 native boundary with declared synthetic and flat original-homebrew capabilities |
| Preserve existing autonomous configuration | Established project workflow; avoid duplicate onboarding | Accepted |
| First milestone: original synthetic direct-entry diagnostic, bounded native C API and installed consumer | Owner accepted the recommendation ("follow ur recs") | Locally verified; retail region/revision/firmware/video remain deferred and unqualified |
| v0.2 explicit bounded DOL/static ELF through a project-defined flat profile | Original assembly first establishes observable loading; distinct from retail boot or C runtime | Good — independent native and installed/relocated evidence |
| Original standard-library fixture builder and separate goldens/oracle | No installed PPC producer exists; avoid downloads, dependencies or unsupported interoperability claims | Good — reproducible admitted DOL/ELF, external producer remains unqualified |
| Owned normalized plans and private actual-source failure injection | Preserve complete live/future-reset state and keep test controls outside installed API | Good — normal and actual sanitizer proof |
| Exact inventories, source/artifact freshness and meaningful CMake regression routing | Missing or stale evidence and the language-sniff no-op must fail closed | Good — specific negative controls and local CI syntax/checks |
| LibFuturo adoption | Requires current contract fit and installed consumer evidence | Pending; no dependency selected |
| License, visibility and first publication | Material owner decisions; local work can proceed separately | Open |

## Evolution

At each phase transition, move verified requirements to Validated, remove or
defer invalidated requirements with reasons, record new evidence and decisions,
and update the current description. At milestone boundaries, review all
sections, the core value and exclusions, keeping future playable software and
compatibility visible. Follow AUTONOMY.md for subsequent milestone research.

---
*Last updated: 2026-11-10 for selected v0.3 compiler-built homebrew milestone.*
