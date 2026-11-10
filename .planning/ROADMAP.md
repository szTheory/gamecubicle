# Roadmap: GameCubicle

## Milestones

- [x] [v0.1 — Bounded native diagnostic](milestones/v0.1-ROADMAP.md) — phases 1–3 complete locally, 2026-11-10; all 22 requirements verified.
- [x] [v0.2 — Original DOL/ELF homebrew loading](milestones/v0.2-ROADMAP.md) — phases 4–6 complete locally, 2026-11-10; all 19 requirements verified.
- [ ] **v0.3 — Compiler-built homebrew execution** — phases 7–9 selected and authorized for autonomous local delivery.

Milestones are local GSD planning checkpoints, not software releases or publication.
Evidence: [v0.2 audit](milestones/v0.2-MILESTONE-AUDIT.md),
[integration](v0.2-INTEGRATION.md), [milestone history](MILESTONES.md).

## Current Position

v0.3 Phases7–9 are complete and independently verified; milestone integration/audit passed. The owner authorized adoption of the
synthesized recommendations and autonomous local delivery through implementation,
automated verification, review, fixes and milestone closeout under
[AUTONOMY.md](AUTONOMY.md). No selected requirement or human verification remains.
License, visibility, publication, remote provisioning, release and physical hardware
remain separately gated. No live safety stop exists. No user action is needed to
continue this milestone; the agent acts next.

## v0.3 — Compiler-built homebrew execution

**Milestone Goal:** An adopter can run one admitted externally compiled original
freestanding C program through the deterministic native API and installed/relocated
package, with independently predicted runtime results and exact artifact evidence.

The selected route is a pinned, verified Zig producer, original C caller/callee,
explicit startup and stack, and real static ELF32 big-endian PowerPC output through
`homebrew-flat-mem1-1`. Admission requires actual compatible output, no hidden
CRT/libc/libogc/compiler runtime, independently authored expectations and separate
source/tool/output rights dispositions. Only measured emitted CPU forms are added.
If the producer cannot meet the bounded contract, investigate that concrete failure
before reopening the producer or broadening the loader/CPU scope.

Canonical regression executes exact admitted bytes offline. An explicit producer
rebuild verifies and byte-compares output without rewriting admission. Current
research informs planning; proposed layouts, timings and toolchain probes are not
qualification. See [requirements](REQUIREMENTS.md),
[producer](research/v0.3-PRODUCER.md), [architecture](research/v0.3-ARCHITECTURE.md),
[verification](research/v0.3-VERIFICATION.md) and
[adversarial review](research/v0.3-ADVERSARIAL.md).

## Phases

- [x] **Phase 7: Externally compiled C through the native machine** - Admit the real producer product and run its C-to-C call, stack and runtime-result path with the minimum measured CPU support. (completed 2026-11-10)
- [x] **Phase 8: Reliable compiled execution and state boundaries** - Make new LR, branch, stack, fault, reset and refusal behavior independently observable through canonical evidence. (completed 2026-11-10)
- [x] **Phase 9: Installed compiled route and scoped qualification** - Prove the exact caller-owned ELF through installed and relocated packages and document the qualified claim and cost. (completed 2026-11-10)

## Phase Details

### Phase 7: Externally compiled C through the native machine

**Goal**: A developer can reproduce one admitted original compiler-built ELF and an embedder can execute its meaningful compiled C path through the existing native homebrew route.
**Depends on**: Phase 6 (completed v0.2 native and installed ELF route)
**Requirements**: PRODUCER-01, PRODUCER-02, COMPILED-01, COMPILED-02, CPU-01
**Success Criteria** (what must be TRUE):
  1. A developer can explicitly rebuild the fixture with the pinned verified external producer and byte-compare the exact admitted ELF; changed output does not rewrite admission, and offline admission rejects missing or drifted inputs.
  2. A reviewer can inspect source/startup/linker/recipe/tool/archive/product identities, actual linked symbols and runtime inventory, separate rights dispositions and independent expected-result ancestry without private host paths.
  3. An embedder can load the real externally linked ELF through the existing homebrew API, supply volatile guest runtime input and observe a literal independently predicted mailbox result within a fixed retired-instruction budget.
  4. The executed guest establishes an aligned nonoverlapping stack, uses a compiler-generated C caller-to-noinline-callee path with stack accesses, returns to compiled post-call work and reaches an ordinary bounded idle loop.
  5. Only the additional measured PPC750 forms required by the admitted guest execute in the homebrew profile; the public register ABI, historical synthetic instruction/refusal behavior and synthetic capability value remain intact.
**Plans**: 1 plan

Plans:
- [x] 07-01: Producer admission and native compiled C tracer, including minimum measured CPU behavior and independent vectors.

### Phase 8: Reliable compiled execution and state boundaries

**Goal**: An embedder can rely on the compiled route's new architectural state, whole-instruction fault behavior, reset and refusal guarantees under independently checked execution.
**Depends on**: Phase 7
**Requirements**: CPU-02, STATE-01, STATE-02, EVIDENCE-01
**Success Criteria** (what must be TRUE):
  1. An embedder can observe independently specified LR/link/return/branch and stack results, exact whole-instruction retirement, and destination/PC preservation for invalid forms and faulting stack or memory accesses, including refused update-store behavior.
  2. Reset after partial or terminal compiled execution restores the identical owned ELF startup and all new CPU state, then produces the same result after the caller's input bytes have been destroyed.
  3. Refused loads, unsupported instructions, invalid arguments and faults preserve their documented live state, output and future-reset postconditions; separate instances and synthetic/homebrew profiles cannot leak new CPU state into one another.
  4. Canonical normal and actual ASan/UBSan gates execute the exact admitted compiled bytes and require complete named compiled/architecture case inventories alongside existing regressions, without external-toolchain downloads or automatic re-admission.
  5. Wrong-result, short-budget, missing/stale product or provenance, and missing/stale report controls fail for their intended reasons and remove prior pass receipts rather than preserving stale success.
**Plans**: 1 plan

Plans:
- [x] 08-01: Concrete new CPU/state boundary hardening and canonical semantic, sanitizer and failure evidence.

### Phase 9: Installed compiled route and scoped qualification

**Goal**: An independent adopter can execute and reset the exact compiled fixture through installed and relocated packages and understand precisely what that evidence qualifies.
**Depends on**: Phase 8
**Requirements**: ADOPTER-01, ADOPTER-02, QUALIFY-01
**Success Criteria** (what must be TRUE):
  1. An independent C consumer opens the exact admitted caller-owned ELF outside source/build/install trees, verifies its identity before both runs, and checks runtime result and reset through the actual installed archive and public declarations before and after relocation.
  2. Package proof binds all new current sources, admitted bytes and executed reports; stale/missing fixtures and wrong package selection fail specifically and remove prior pass receipts while retaining exactly the existing two consumer builds.
  3. A developer can follow self-contained public reproduction and qualification instructions separating offline identity/semantic regression from explicit producer rebuilding, and distinguishing this exact fixture from general EABI/CRT/libogc, arbitrary compiler output, hardware, retail boot and hosted CI claims.
  4. Local closeout records current measured producer/native/package check cost, exact remaining qualification limits and complete selected-requirement evidence; unavailable hosted execution, physical testing and publication are not represented as passed or performed.
**Plans**: 1/1 plans complete

Plans:
- [x] 09-01: Extend installed/relocated compiled adoption, qualification and local milestone closeout.

## Progress

**Execution Order:** Phase 7 → Phase 8 → Phase 9. Each phase has one reviewed executable plan.

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 7. Externally compiled C through the native machine | v0.3 | 1/1 | Complete    | 2026-11-10 |
| 8. Reliable compiled execution and state boundaries | v0.3 | 1/1 | Complete    | 2026-11-10 |
| 9. Installed compiled route and scoped qualification | v0.3 | 1/1 | Complete    | 2026-11-10 |

**Coverage:** All 12 selected v0.3 requirements map to exactly one phase; no
orphans or duplicate assignments. See [traceability](REQUIREMENTS.md#traceability).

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
