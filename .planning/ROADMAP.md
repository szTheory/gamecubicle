# Roadmap: GameCubicle

## Milestones

- [x] [v0.1 — Bounded native diagnostic](milestones/v0.1-ROADMAP.md) — phases 1–3 complete locally, 2026-11-10. All 22 requirements verified; no software release/publication.
- [x] **v0.2 — Original DOL/ELF homebrew loading** — phases 4–6 complete and independently verified locally; all 19 requirements satisfied.

## Overview

Execute an original source-built DOL first, extend the same explicit native route
to a bounded static PowerPC ELF subset, then prove both through an independent
installed/relocated consumer. Preserve the existing synthetic route throughout.
The owner authorized local discussion, planning, implementation, verification,
review, fixes and closeout under [AUTONOMY.md](AUTONOMY.md); no further routine
approval is needed. License, visibility, publication, remote provisioning,
physical hardware and later milestones retain their separate authority gates.

The `homebrew-flat-mem1-1` profile is a project-defined 24 MiB window at
`[0x80000000, 0x81800000)`, with zero GPR/CR startup and a validated entry PC.
It is neither retail startup nor evidence of aliases, MMU/cache, firmware/disc
boot, devices, general libogc support, hardware timing or game compatibility.
Exact selected scope is [REQUIREMENTS.md](REQUIREMENTS.md). Research supplies
input; its proposed contract-first phase split is replaced by the executing DOL
delivery boundary below.

## Phases

- [x] **Phase 4: Original DOL through the native API** - Execute an original mnemonic-source DOL with an independent semantic mailbox result through an additive homebrew route. (completed 2026-11-10)
- [x] **Phase 5: Static ELF and transactional loader hardening** - Execute both admitted containers and establish complete bounded parsing, ownership, refusal and instrumented evidence. (completed 2026-11-10)
- [x] **Phase 6: Installed homebrew route and scoped qualification** - Prove both formats from installed/relocated artifacts with fresh provenance, canonical checks and honest qualification. (completed 2026-11-10)

## Phase Details

### Phase 4: Original DOL through the native API
**Goal**: An embedder can execute an original source-built DOL through the public homebrew route and inspect an independently predicted guest result while existing synthetic callers retain their behavior.
**Depends on**: Phase 3 (complete; see the v0.1 archive)
**Requirements**: PROFILE-01, PROFILE-02, DOL-01, DOL-02
**Success Criteria** (what must be TRUE):
  1. An embedder explicitly selects and inspects `homebrew-flat-mem1-1`, observes its project-defined 24 MiB address window, zero GPR/CR state and validated entry, and cannot mistake its identity or capabilities for retail boot.
  2. A developer builds an original mnemonic-source DOL with the existing Python standard library; a caller loads its declared text/data and zeroed BSS, advances it under a fixed instruction budget, and observes an independently authored mailbox/register result with the decoy skipped and ordinary budget exhaustion in its idle loop.
  3. A caller receives refusal for truncated/out-of-bounds DOL input, conflicting text/data/BSS destinations and an entry outside a complete file-backed text instruction, without a replacement being admitted.
  4. Existing synthetic consumers retain their constructors, raw-load behavior, capability values, 4 KiB window and synthetic completion; additive homebrew calls and appended values describe only operations actually supported at this phase.
**Plans**: 1/1 complete; see archived phase plans and summaries at milestone closeout.

This phase includes the fixture, owned-state and verification work necessary for
the executing DOL slice. Profile/API stubs alone cannot complete it. The full
two-container fixture, lifecycle, caps, allocation-failure and campaign
requirements remain mapped exclusively to phase 5; supporting work here is not
a completion claim for those IDs. Do not advertise ELF support before phase 5.

### Phase 5: Static ELF and transactional loader hardening
**Goal**: An embedder can execute the admitted DOL and static ELF with independent results, reliable owned reset state and bounded refusals that preserve the previous machine.
**Depends on**: Phase 4
**Requirements**: FIX-01, FIX-02, LIFE-01, LIFE-02, ELF-01, ELF-02, ELF-03, SAFE-04, SAFE-05, TEST-05, TEST-06
**Success Criteria** (what must be TRUE):
  1. A developer reproduces both original containers using only the existing Python standard library and verifies separately authored instruction words/layout constants, source/tool/output digests, commands and local rights/oracle ancestry; wrong words/maps, missing products and contradictory provenance fail verification.
  2. An embedder loads the documented ELF32 big-endian EM_PPC ET_EXEC PT_LOAD subset with discontiguous code/data and zero tails. Section metadata is ignored without dereferencing it; only PT_NULL/PT_NOTE/PT_PHDR metadata is ignored. Unsupported load mechanisms, invalid identities/sizes/extents/flags/alignment/congruence/overlaps/entries and unsupported address pairs are refused. Placement uses p_vaddr, accepting p_paddr only as zero, equal virtual or matching physical offset.
  3. A caller observes independently predicted mailbox/register results, the skipped decoy and correct BSS/zero tails from both formats after bounded execution and an ordinary budget-exhausting idle loop; wrong semantic expectations, insufficient execution and missing output cannot produce a pass.
  4. A caller can free/change accepted source bytes, replace content and reset repeatedly without allocation across independent instances. Every rejected replacement, including each deterministically injected allocation failure, preserves complete RAM, registers, PC, terminal/fault state, profile and future-reset content; constructor outputs also stay untouched, and failure controls are absent from the installed API.
  5. Canonical normal and actual ASan/UBSan checks require explicit positive/negative loader inventories, a bounded fixed-seed malformed-input campaign and legacy native/harness regression. Callers encounter enforced caps of 32 MiB input, 32 ELF program headers, 18 DOL sections and 24 MiB mapped/loadable memory before unsafe arithmetic, pointer formation, copying or allocation; loaders perform no filesystem I/O and unsupported checks remain visible.
**Plans**: 2/2 complete; see archived phase plans and summaries at milestone closeout.

Use the established research and phase 4 execution evidence. Reopen research
only for a concrete contradiction or newly admitted producer that could change
the selected subset. No external compiler/toolchain interoperability is implied.

### Phase 6: Installed homebrew route and scoped qualification
**Goal**: An adopter can reproduce and trust both admitted loading routes using the exact installed package and evidence whose scope and freshness are explicit.
**Depends on**: Phase 5
**Requirements**: TEST-07, PKG-04, PKG-05, DOC-02
**Success Criteria** (what must be TRUE):
  1. An independent copied C consumer executes both admitted containers using installed public headers/archive before and after prefix relocation, verifies actual artifact identity, refuses the wrong prefix and retains the existing synthetic consumer proof.
  2. A developer receives a package pass receipt only after every new core/header/fixture/tool input and required provenance/artifact is bound to fresh evidence; stale or missing inputs are refused before a receipt is created.
  3. A developer can run the same canonical commands used by prepared CI with distinct useful normal/sanitizer coverage and fresh stage/build counts. Measured critical-path cost is reviewed for duplicate work; unavailable hosted execution is recorded honestly, without adding unmeasured caches, matrices or dependencies.
  4. A reader can reproduce the route and distinguish project-built assembly/container evidence from unproven external-toolchain/libogc interoperability, retail startup/boot, hardware/cycle correctness, device support and unexecuted hosted CI.
**Plans**: 1/1 complete; see archived phase plans and summaries at milestone closeout.

## Progress

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 4. Original DOL through the native API | 1/1 | Complete    | 2026-11-10 |
| 5. Static ELF and transactional loader hardening | 2/2 | Complete    | 2026-11-10 |
| 6. Installed homebrew route and scoped qualification | 1/1 | Complete    | 2026-11-10 |

All 19 selected v0.2 requirements map exactly once: 4 to phase 4, 11 to phase 5,
and 4 to phase 6. Implementation, independent verification and integration are complete for all selected requirements.

## Unselected Rolling Candidates

These are future product horizons, without initial phase numbers or initial
requirement mappings. Each requires its own milestone selection and focused
evidence; the diagnostic is sequencing toward useful GameCube play.

- Actual external-toolchain/compiler-produced DOL/ELF and broader homebrew startup; qualify libogc only for services actually exercised and admitted producer samples.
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
