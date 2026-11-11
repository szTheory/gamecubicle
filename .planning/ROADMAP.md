# Roadmap: GameCubicle

## Milestones

- [x] [v0.1 — Bounded native diagnostic](milestones/v0.1-ROADMAP.md) — phases1–3 complete locally,2026-11-10;22 selected requirements verified.
- [x] [v0.2 — Original DOL/ELF homebrew loading](milestones/v0.2-ROADMAP.md) — phases4–6 complete locally,2026-11-10;19 selected requirements verified.
- [x] [v0.3 — Compiler-built homebrew execution](milestones/v0.3-ROADMAP.md) — phases7–9 complete locally,2026-11-10;12 selected requirements verified.
- [ ] **v0.4 — Compiler-built software framebuffer** — phases 10–12 selected for autonomous local implementation.

These are local GSD planning checkpoints, not software releases or publication.
Evidence: [v0.3 audit](milestones/v0.3-MILESTONE-AUDIT.md),
[integration](v0.3-INTEGRATION.md), [milestone history](MILESTONES.md),
[public qualification](../docs/qualification.md).

## Current Position

v0.4 is selected; Phase 10 Plans 10-01 and 10-02 passed independent review.
The owner authorized autonomous local implementation, verification, review, fixes
and closeout through Phase 12 under [AUTONOMY.md](AUTONOMY.md). Phase 11 Plan 11-01
and its normal and actual sanitizer gates passed; parent code, security, coverage,
and goal-backward reviews are pending before Phase 11 closes or Phase 12 advances.
No repeated scope approval is needed. License, visibility, publication, release,
remote provisioning, physical testing and a subsequent milestone retain their
separate authority gates. Prior milestone evidence remains archived above.

## v0.4 — Compiler-built software framebuffer

**Milestone Goal:** A developer can execute an original compiler-built,
runtime-input-driven software surface and inspect exact guest-produced bytes
through the native and installed package, with a deterministic host visualization.

The fixed diagnostic contract is a 64×48 packed YUYV-compatible surface in guest
RAM: 128-byte rows, 6,144 bytes, top-to-bottom groups `Y0,U,Y1,V`. Dimensions,
palette and addresses belong to the fixture/host contract. Existing
`gc_read_memory`, profile identity, public layouts and capability ABI stay unchanged;
there is no new core image API or `GC_CAP_VIDEO`. Retirements remain bounded work,
not time. GX/EFB/VI, MMIO, guest clocks, retail modes and physical display are
outside this milestone. A host PGM maps stored Y codes directly and does not
establish calibrated YUV conversion or device scanout.

## Phases

- [x] **Phase 10: Compiled surface tracer** - Execute the real compiled loop and compare baseline and alternate-input surfaces against independent bytes. (completed 2026-11-10)
- [x] **Phase 11: State and failure integrity** - Preserve complete execution/reset state and reject incorrect results and evidence for the intended reasons. (completed 2026-11-10)
- [x] **Phase 12: Installed host output and qualification** - Prove exact installed/relocated consumption, host PGM output and offline qualification. (completed 2026-11-10)

## Phase Details

### Phase 10: Compiled surface tracer

**Goal**: A native caller can execute an admitted original compiler-built loop and inspect independently expected software-surface bytes from runtime input.
**Depends on**: Phase 9 (v0.3 complete locally)
**Requirements**: FB-01, FB-02, FB-03
**Success Criteria** (what must be TRUE):
  1. A developer can reproduce the exact original C/startup/linker ELF with the pinned producer and inspect its source, recipe, segments, symbols, emitted forms and separate source/tool/product/oracle rights records; the guest has no linked runtime, external assets or embedded finished surface.
  2. A native caller can load the exact ELF through `gc_create_homebrew`, run its actual loop with an explicit cumulative-work ceiling and calls within the existing 4,096-retirement cap, and copy all 6,144 baseline bytes plus the completion marker; every byte matches an oracle derived independently from the literal surface specification.
  3. Before execution the surface is zero; a bounded partial run changes guest output while remaining visibly incomplete and cannot be accepted as a completed result.
  4. Changing only admitted runtime input data while preserving compiled text produces a distinct complete surface whose every byte matches a separately specified independent alternate oracle.
**Plans**: 2/2 plans complete
- [x] 10-01-PLAN.md
- [x] 10-02-PLAN.md

**First planning action:** Perform a bounded real compile with the already pinned
producer, verify its available identity, and inspect emitted forms, loop retention,
helpers, code/segment/symbol inventory, input/surface/mailbox/stack separation and
completion path before freezing the implementation plan. Derive the work bound
from the observed product. Implement only the measured ordinary integer forms,
with general operand semantics. Record any credible source/options adjustment;
do not substitute inline assembly for the C loop, hand-patch compiler output or
special-case its PC/registers/destination. A broad new CPU/system need reopens
scope; ordinary measured integer forms are within the selected work. Research
has not yet established the new product's feasibility or instruction inventory.

### Phase 11: State and failure integrity

**Goal**: Native callers can trust software-surface execution, continuation and reset, and receive specific failures without corrupted machine or caller state.
**Depends on**: Phase 10
**Requirements**: FB-04, FB-05, FB-06
**Success Criteria** (what must be TRUE):
  1. Independent hand-word vectors show every added instruction's accepted operand, alias and relevant branch/address-boundary behavior; unsupported variants stop with unchanged faulting-instruction state and sticky terminal behavior.
  2. A caller gets identical complete RAM/GPR/CR/PC/LR results from split-budget continuation, repeated reset/replay and interleaved independent machines; copied-content replacement and later caller-buffer changes preserve ownership and future-reset behavior, with legacy routes unchanged.
  3. Faults and refused operations, including out-of-range memory copies, preserve the specified full live/future-reset state and untouched caller buffers under normal and actual ASan/UBSan execution.
  4. Wrong luma/chroma bytes, insufficient total work, specific guest faults, missing/changed fixtures, altered oracle/recipe/source and missing/stale reports produce their intended non-success markers; a timeout or generic harness error cannot count as a valid image or the expected guest failure.
**Plans**: 1/1 plan complete
- [x] 11-01-PLAN.md (execution and canonical checks complete; independent review pending)

Reuse Phase 10's producer, fixture and architecture decisions. Extend useful
full-state and report/admission controls without weakening earlier inventories
or refreshing expected results from emulator output. No graphics rescoping is
needed unless new contradictory evidence changes the selected boundary.

### Phase 12: Installed host output and qualification

**Goal**: A developer can consume exact guest-produced pixels through the installed package, export an independently checked host artifact and understand the evidence limits.
**Depends on**: Phase 11
**Requirements**: FB-07, FB-08, FB-09, FB-10
**Success Criteria** (what must be TRUE):
  1. The same two independently built installed and relocated consumers execute the exact caller-supplied ELF through the actual installed header/archive, compare every raw surface byte to independent expectations and reject package/input identity failures while retaining legacy invocation contracts.
  2. The installed host demo exports a deterministic binary PGM from copied guest Y bytes; automation verifies its complete fixed header and 3,072-byte raster before and after relocation and rejects missing or wrong output.
  3. The canonical offline normal and actual ASan/UBSan commands enforce the new named case/control inventories and source/artifact/report freshness while preserving all legacy coverage, with no guest download or producer invocation.
  4. Explicit producer replay byte-compares the exact admitted product without re-admission; the installed proof retains exactly two consumer builds and introduces no runtime dependency.
  5. Public usage and qualification explain the exact fixture, luma-code mapping and unqualified hardware/host routes, identify concrete later VI/GX prerequisites and record measured local stage costs; no extra build, cache, matrix or hosted/performance claim is introduced without evidence.
**Plans**: 1/1 plans complete
- [x] 12-01-PLAN.md

**UI hint**: yes

The keyword hint comes from package/PGM header terminology; this phase selects
host file output, with no interactive frontend or frontend design work.
Complete the selected milestone's review, security/goal verification, integration,
bounded fixes and local closeout using automated byte/file evidence. Human image
inspection is optional feedback, not an unobserved acceptance requirement.

## Progress

**Execution Order:** Phase 10 → Phase 11 → Phase 12.

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 10. Compiled surface tracer | v0.4 | 2/2 | Complete    | 2026-11-10 |
| 11. State and failure integrity | v0.4 | 1/1 | Complete    | 2026-11-10 |
| 12. Installed host output and qualification | v0.4 | 1/1 | Complete    | 2026-11-10 |

**Coverage:** All 10 selected requirements map exactly once: FB-01–03 to Phase 10,
FB-04–06 to Phase 11 and FB-07–10 to Phase 12. No requirement is deferred or orphaned.

## Unselected Rolling Candidates

These are future product horizons, without initial phase numbers or initial
requirement mappings. Each requires its own milestone selection and focused
evidence; the diagnostic is sequencing toward useful GameCube play.

- Broader devkitPPC/GCC, DOL conversion and homebrew startup beyond the selected exact Zig-produced C ELF; qualify EABI/CRT/libogc only for services actually exercised and admitted producer samples.
- Broader Gekko/system/FPU/paired-single, translation, cache visibility and scheduling behavior against independent expectations.
- Guest-derived GX/EFB/VI output and four-port SI standard-pad input, including analog axes/triggers, digital clicks and rumble, separate from host presentation and physical mapping.
- DSP/AI audio and ARAM transfers, followed by a small original rights-cleared playable input/audio/video loop.
- Separately selected firmware/boot and DI/disc routes with lawful inputs, exact retail profiles when relevant, and explicit media identities and errors.
- EXI cards, SRAM/RTC, host durability and identity-checked snapshots as distinct observable outcomes.
- A useful host frontend, optional contract-preserving bridges and performance improvements justified by measured correct workloads.

Research horizons in [SUMMARY.md](research/SUMMARY.md) do not authorize these
candidates. LibFuturo adoption remains unqualified until a current reviewable
contract and real installed consumer establish an actual route; assessment alone
does not authorize shared edits. Publication, license and release decisions remain
separate from future local implementation authorization.
