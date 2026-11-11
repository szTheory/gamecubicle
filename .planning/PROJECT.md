# GameCubicle

## What This Is

GameCubicle is a new Nintendo GameCube emulator for people who want faithful,
useful play and developers who need an embeddable, deterministic machine.
The core should be portable C, with a clear native interface and independently
verified host integration. Playable rights-cleared software and broader
compatibility remain the product direction beyond early diagnostic milestones.

## Current State

Three milestones are complete locally; v0.4 Phases10–11 are independently verified.
The portable C17 deterministic core runs synthetic integer, original DOL/static
ELF assembly, original compiled caller/callee, and a separately admitted1080-byte
compiled software-surface guest through the explicit flat homebrew route.
The new real C loop writes6144 input-driven bytes in1629 retirements; baseline,
alternate, zero/partial progress, measured integer forms and separateCTR inspection
have normal/actualASan/UBSan evidence. Exact producer replay matched. This is
software pixels in RAM inspected through the native API, not GX/VI or scanout.

Phase11 verified independent instruction/state/failure campaigns, including paired
reset-image/terminal isolation and fail-closed package receipt cleanup. Phase12 adds actual
installed/relocated surface consumption and host PGM output. Existing installed
consumer evidence still qualifies prior routes only, using2consumer builds.
No license/visibility/publication is selected. Retail/devices/cycles/generalABI,
other hosts and hostedCI remain unqualified. v0.3 evidence stays archived.

## Current Milestone: v0.4 Compiler-built software framebuffer

**Goal:** Execute an original compiled runtime-input-driven software surface and
inspect its exact guest-produced bytes through the installed native package.

**Target features:**
- A real pinned-compiler 64×48 packed YUYV-compatible surface loop, independent
  baseline/alternate pixel oracles, and only measured ordinary integer forms.
- Full state/failure/reset/isolation evidence and useful automated negative controls.
- Existing memory-copy inspection and two installed/relocated consumer builds,
  plus a deterministic host PGM visualization of stored luma codes.

Focused CPU/product, graphics/architecture and verification research plus an
independent adversarial pass selected this coherent slice. No new core image API
or video capability is selected. This is software-produced image inspection,
not VI/GX, a retail video mode, timed scanout or playable software. Public research
and unresolved producer feasibility are recorded in research/v0.4-SYNTHESIS.md.

## Core Value

Run rights-cleared GameCube software faithfully through a deterministic machine
whose behavior and integration claims are supported by reproducible evidence.

## Requirements

### Validated

- Verified surface-specific full-state continuation/refusal/reset/replacement/instance isolation, independent instruction edges, actual semantic negatives and stale/missing evidence controls — v0.4 Phase11.

- Verified exact independently admitted/replayed original compiled surface, full baseline/alternate pixels, zero/partial progress and measured homebrew forms — v0.4 Phase10.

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

- Verified original compiler-built input-driven software surface through the native machine — v0.4 Phase10.
- Verified independent instruction, image, state and failure evidence with real sanitizers — v0.4 Phase11.
- [ ] Exact installed/relocated consumption and deterministic host luma-code export.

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
| Original standard-library fixture builder and separate goldens/oracle | No installed PPC producer existed at v0.2; avoid downloads, dependencies or unsupported interoperability claims | Good — reproducible admitted DOL/ELF, external producer remains unqualified |
| Owned normalized plans and private actual-source failure injection | Preserve complete live/future-reset state and keep test controls outside installed API | Good — normal and actual sanitizer proof |
| Exact inventories, source/artifact freshness and meaningful CMake regression routing | Missing or stale evidence and the language-sniff no-op must fail closed | Good — specific negative controls and local CI syntax/checks |
| Pinned Zig0.17.1 external producer and exact original C ELF | Small isolated development producer with authenticated archive, no linked runtime, strict source/product/oracle rights inventory and actual byte replay | Good — exact native and installed/relocated fixture verified |
| Five measured homebrew-only call/LR/update forms and separate LR inspector | Real compiled calls/frames without changing synthetic acceptance/refusals or existing gc_registers layout | Good — independent vectors, full-state refusal/reset/continuation and real sanitizers |
| Offline admitted bytes plus explicit non-admitting replay | Avoid downloads/guest rebuilding in canonical/sanitizer/package work while retaining actual external producer proof | Good — zero guest producer calls per regression, same two consumer builds now prove four routes |
| LibFuturo adoption | Requires current contract fit and installed consumer evidence | Pending; no dependency selected |
| License, visibility and first publication | Material owner decisions; local work can proceed separately | Open |

## Evolution

At each phase transition, move verified requirements to Validated, remove or
defer invalidated requirements with reasons, record new evidence and decisions,
and update the current description. At milestone boundaries, review all
sections, the core value and exclusions, keeping future playable software and
compatibility visible. Follow AUTONOMY.md for subsequent milestone research.

---
*Last updated: 2026-11-10 after v0.4 upstream and adversarial selection.*
