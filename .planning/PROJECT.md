# GameCubicle

## What This Is

GameCubicle is a new Nintendo GameCube emulator for people who want faithful,
useful play and developers who need an embeddable, deterministic machine.
The core should be portable C, with a clear native interface and independently
verified host integration. Playable rights-cleared software and broader
compatibility remain the product direction beyond early diagnostic milestones.

## Current State

Four milestones are complete locally through v0.4. The portable C17 machine runs
its synthetic integer route, original DOL/static ELF assembly, the admitted
compiled caller/callee, and an original compiler-built software surface through
`homebrew-flat-mem1-1`. The exact 1,080-byte surface ELF uses a real runtime-palette
loop to produce 6,144 bytes in 1,629 retirements. Baseline and alternate images,
zero/partial progress, five measured ordinary integer forms and additive CTR
inspection have independent native evidence.

Full RAM/GPR/CR/PC/LR/CTR continuation, refusals, owned reset/replacement images,
terminal behavior and peer isolation pass under normal and actual ASan/UBSan
checks. The same two installed/relocated consumer builds now prove five routes
and export an independently checked, receipt-bound direct-Y PGM through the
public header/archive. No runtime dependency or extra build lane was added.
Code, security, coverage, goal and cross-phase integration checks have no open
finding, selected requirement, human UAT or verification override.

This establishes software pixels in guest RAM and a host visualization, not
GX/EFB/VI, timed scanout, calibrated color or playable software. The installed
writer used the normal archive; post-open libc write/close failures were not
fault-injected. Historical explicit producer replay byte-matched the admitted
guest; current checks remain offline. General ABI/libogc/retail/hardware/cycles,
other hosts and hosted CI remain unqualified. No license, visibility, release or
publication is selected. GSD milestone labels are local planning checkpoints.

## Current Milestone: v0.5 Guest time, MMIO and VI scanout

**Goal:** Give the deterministic machine its first guest-visible device path: a
versioned guest-time model, an address-window/MMIO seam and a guest-programmed Video
Interface whose scanned-out XFB is read back as a raw frame by an installed consumer.

**Target features:**
- No-behavior-change interpreter seams, a local baseline benchmark and measured compiled
  byte/halfword/arithmetic forms found by probing the real fixture source with the pinned producer.
- A new additive profile with address windows, MMIO dispatch, model guest ticks and
  polled VI timing (DPV/DI); the flat profile and v0.1-v0.4 evidence stay unchanged.
- Field-end XFB latch and a pull-based raw YUYV frame API, plus an original compiled guest
  that double-buffers and flips frames, consumed through the two existing installed builds.

Scope cuts, fallback and verification list: [v0.5 synthesis](research/v0.5-SYNTHESIS.md)
and [adversarial review](research/v0.5-ADVERSARIAL.md). SI input (v0.6) and GX
clear/EFB copy (v0.7) stay on the rolling roadmap; v0.5 does not authorize them.

## Core Value

Run rights-cleared GameCube software faithfully through a deterministic machine
whose behavior and integration claims are supported by reproducible evidence.

## Requirements

### Validated

- Verified exact installed/relocated surface consumption, full independent raw/PGM
  bytes, no-overwrite errors, strict post-generation receipts and current offline
  qualification with the existing two consumer builds — v0.4 Phase 12.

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

Selected for v0.5 (IDs assigned in REQUIREMENTS.md): seams and benchmark, measured
compiled forms, guest time, address windows/MMIO, VI timing, XFB frame readback,
original compiled VI guest, installed-consumer proof and qualification. A future
milestone and publication/physical qualification retain their separate gates.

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
| v0.4 compiler-built software surface through existing memory inspection | Useful compiled loop and visible host artifact without inventing a device/frame API | Good — independent baseline/alternate, zero/partial, native and installed evidence |
| General measured homebrew forms and additive CTR inspector | Support actual compiled output while preserving existing layouts, profiles and capabilities | Good — literal instruction edges and complete state/failure checks |
| Fixed exclusive host PGM export and post-generation receipt | Preserve caller files, compare independent bytes and avoid a freshness cycle | Good — both installed consumers and semantic/output/receipt negatives |
| Invalidate receipts and retained artifacts before imports or canonical checks | Early harness failures must not leave stale success evidence | Good — isolated missing-validator and earliest-guard regressions |
| LibFuturo adoption | Requires current contract fit and installed consumer evidence | Pending; no dependency selected |
| License, visibility and first publication | Material owner decisions; local work can proceed separately | Open |

## Evolution

At each phase transition, move verified requirements to Validated, remove or
defer invalidated requirements with reasons, record new evidence and decisions,
and update the current description. At milestone boundaries, review all
sections, the core value and exclusions, keeping future playable software and
compatibility visible. Follow AUTONOMY.md for subsequent milestone research.

---
*Last updated: 2026-11-23 after starting milestone v0.5.*
