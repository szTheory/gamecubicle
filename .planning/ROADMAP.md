# Roadmap: GameCubicle

## Milestones

- [x] **v0.1 — Bounded native diagnostic** — phases 1–3 complete locally. [Archive](milestones/v0.1-ROADMAP.md).
- [x] **v0.2 — Original DOL/ELF homebrew loading** — phases 4–6 complete locally. [Archive](milestones/v0.2-ROADMAP.md).
- [x] **v0.3 — Compiler-built homebrew execution** — phases 7–9 complete locally. [Archive](milestones/v0.3-ROADMAP.md).
- [x] **v0.4 — Compiler-built software framebuffer** — phases 10–12 complete locally. [Archive](milestones/v0.4-ROADMAP.md).
- [ ] **v0.5 — Guest time, MMIO and VI scanout** — phases 13–15, in progress (0 of 3 complete). [Requirements](REQUIREMENTS.md).

These are local GSD planning checkpoints, not software releases or publication.
Evidence: [v0.4 audit](milestones/v0.4-MILESTONE-AUDIT.md),
[integration](v0.4-INTEGRATION.md), [milestone history](MILESTONES.md),
[public qualification](../docs/qualification.md).

## Current Position

v0.5 "Guest time, MMIO and VI scanout" is active; Phases 13 and 14 are complete and verified
locally, Phase 15 (XFB scanout, frame API, installed VI proof) is next. Selection basis:
[v0.5 synthesis](research/v0.5-SYNTHESIS.md) and
[adversarial review](research/v0.5-ADVERSARIAL.md), adopted under AUTONOMY.md.
The Phase 13 scanout gate (FORM-02) resolved within-cut with zero margin on the total form
bound, so scanout stays in Phase 15; Phase 15 must re-probe if the draft guest source changes.
No later milestone is initialized. License, visibility, publication, release,
remote provisioning and physical testing retain their separate authority gates.

## Phases

- [x] **Phase 13: Seams, benchmark and measured forms** - No-behavior-change interpreter seams, a local benchmark, a real-guest producer probe and independently verified compiled forms (completed 2026-11-23)
- [x] **Phase 14: Guest time, address windows and polled VI timing** - Additive profile with model clock, MMIO dispatch and guest-programmed VI registers polled against closed-form timing (completed 2026-11-25)
- [x] **Phase 15: XFB scanout, frame API and installed VI proof** - Field-end XFB latch, raw frame API, original double-buffering guest and installed-consumer qualification (completed 2026-11-25)

## Phase Details

### Phase 13: Seams, benchmark and measured forms
**Goal**: The interpreter has memory/profile seams that change no existing behavior, the baseline cost is known, and every compiled instruction form the real VI guest needs is measured and independently verified, or the scanout cut is triggered honestly.
**Depends on**: Nothing (first phase of v0.5; builds on v0.4 evidence)
**Requirements**: SEAM-01, SEAM-02, SEAM-03, FORM-01, FORM-02
**Success Criteria** (what must be TRUE):
  1. All v0.1-v0.4 native, sanitizer and installed/relocated evidence passes byte-identical after the refactor, with no public header, capability or golden change.
  2. A developer can run a local manual benchmark that reports min/median guest-execution time, separate from reset, on the admitted surface fixture; it is not part of any CI gate.
  3. The pinned producer is reacquired through hash/signature-checked admission, compiles the real VI guest source, and a recorded probe lists the emitted instruction forms, helper calls and volatile-MMIO output before any new form is implemented.
  4. Each form the probe shows is required passes independent hand-word vectors (operands, aliasing, address edges), and unsupported variants fault while preserving faulting-instruction state.
  5. A recorded gate decision states that the probe is within the cut (about ten new forms, no FPU or compiler-runtime helpers), or that the guest source was constrained, or that scanout requirements moved to the next milestone with this roadmap updated.
**Plans**: 5/5 plans complete (sequential waves 1-5: 13-01, 13-02, 13-03, 13-04, 13-05)

Plans:
**Wave 1**
- [x] 13-01-PLAN.md — Benchmark tool and pre-seam baseline, seam commit (accessors + family predicate), equivalence evidence (SEAM-01, SEAM-02)

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 13-02-PLAN.md — Producer admission tool and probe tool with frozen counting rule, pinned-producer reacquisition or BLOCKED record (SEAM-03)

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 13-03-PLAN.md — Barrier-bearing draft VI guest probe and FORM-02 gate decision (SEAM-03, FORM-02)

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 13-04-PLAN.md — Probed forms with independent hand-word vectors and committed ISA reference, memory forms first, then the single check.py enrollment and re-admission (FORM-01)

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 13-05-PLAN.md — Forms docs, Phase 13 lessons, phase-close canonical gates and baseline comparison (FORM-01, SEAM-01)

### Phase 14: Guest time, address windows and polled VI timing
**Goal**: A new additive profile gives a guest a deterministic model clock, cached/uncached/hardware address windows and a guest-programmable VI whose polled field and frame counts follow closed-form arithmetic, with every existing profile unchanged.
**Depends on**: Phase 13
**Requirements**: TIME-01, TIME-02, TIME-03, MMIO-01, MMIO-02, VI-01, VI-02
**Success Criteria** (what must be TRUE):
  1. A caller can create the new profile, read u64 model ticks, the fixed ticks-per-retirement constant (K<=3) and model version through `gc_read_guest_time`, while `gc_advance`, `GC_MAX_BUDGET` and existing profiles behave as before; docs state ticks are not hardware cycles.
  2. A guest reading the time base (`mftb`/TBL/TBU) sees closed-form model-clock values, including 32-bit wrap, identical across advance budgets of 1, 17 and 4096. Both spellings the pinned compiler and the ISA use (`mfspr` XO 339 with SPR 268/269, and `mftb` XO 371) must be accepted; Phase 13 pins them as refused only and defers their value semantics here.
  3. A guest reaches RAM through the cached 0x80000000 and uncached 0xC0000000 aliases and the 0xCC000000 hardware window; unmapped and misaligned/wrong-width access faults with existing fault semantics, and the flat profile still faults at 0xCC000000.
  4. `GC_CAP_GUEST_TIME` (2048) and `GC_CAP_MMIO` (4096) appear only on the new profile; synthetic 7 and homebrew 1543 capability values are unchanged.
  5. A guest can program and read back VI timing, display-configuration and XFB-address registers per a literal table cross-checked against a second independent source, and DPV/DI polling shows NTSC field and frame counts matching closed-form arithmetic (525 half-lines, 59.94 Hz anchor), split-invariant, with at most one VI deadline firing per advance call.
**Plans**: 6/6 plans complete (sequential waves 1-6: 14-01, 14-02, 14-03, 14-04, 14-05, 14-06)

Plans:
**Wave 1**
- [x] 14-01-PLAN.md — Pre-phase baseline; homebrew-vi-1 profile, gc_create_homebrew_ex, model clock, gc_read_guest_time and both time-base spellings (TIME-01, TIME-02, TIME-03, MMIO-02)

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 14-02-PLAN.md — Cached/uncached aliases, hardware window and the literal 34-half VI register file with width/atomicity rules (MMIO-01, VI-01)

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 14-03-PLAN.md — VI beam with slice-to-deadline, DPV/DI closed-form polling, one-deadline property, misprogramming; flat/synthetic differential and benchmark record (VI-02, TIME-02)

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 14-04-PLAN.md — Independent tools/time_reference.py derivation, write-stream fuzz case and planted mutants (TIME-02, MMIO-01, VI-01, VI-02)

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 14-05-PLAN.md — Private wrap/invariant seam, allocation inventory, docs/homebrew-vi-profile.md, one-shot enrollment with a single reviewed admission (TIME-01..03, MMIO-02, VI-01, VI-02)

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 14-06-PLAN.md — Existing docs and stale prose, phase-close canonical lanes and baseline comparison, lessons and validation sign-off (TIME-03, MMIO-01, MMIO-02)

### Phase 15: XFB scanout, frame API and installed VI proof
**Goal**: A consumer holding only the installed header and archive can run an original compiled guest that double-buffers across several frames and read every flipped frame back as raw YUYV, with limits stated exactly.
**Depends on**: Phase 14
**Requirements**: VI-03, FRAME-01, FRAME-02, GUEST-01, GUEST-02, PKG-01, PKG-02, PKG-03
**Success Criteria** (what must be TRUE):
  1. At field end the machine latches a copy of the guest-programmed XFB; a guest that programs zero, out-of-range or overflowing extents yields a flagged blank frame, never an API error or host out-of-bounds access.
  2. `gc_query_video` and `gc_read_video` copy raw YUYV into a caller buffer; a short buffer returns `GC_BUFFER_TOO_SMALL` with required bytes and writes no pixels, no frame yet returns `GC_NO_FRAME`, refusals preserve outputs and state, and `GC_CAP_VIDEO` is set only on the VI profile with the core doing no color conversion.
  3. An original freestanding C guest (admitted with source, recipe, producer, product and independent oracle ancestry; no libogc, SDK or protected content) programs VI and flips between two buffers across at least three frames driven by DI/DPV polling, and native tests match every raw pixel of each flipped frame to a literal independent oracle, with tearing/wrong-buffer and wrong-expected-byte controls failing as expected.
  4. The same two installed/relocated consumer builds run the exact VI fixture through the installed header/archive, read frames through the VI API and compare all bytes, with legacy routes and goldens unchanged.
  5. Canonical offline normal and actual ASan/UBSan checks pass with named inventories, third-profile allocation-failure coverage, MMIO/VI write-stream fuzz seams and split-invariance properties without rebuilding the guest, within +8 s native cost and under 60 s total locally; qualification, profile docs and the LibFuturo fit note state exact limits (no interrupts, SI, audio, GX/EFB, PAL, hardware timing or color calibration).
**Plans**: 6/6 plans complete (sequential waves 1-6: 15-01, 15-02, 15-03, 15-04, 15-05, 15-06)

Plans:
**Wave 1**
- [x] 15-01-PLAN.md — Pre-phase baseline and A/A bench; field-end latch, gc_query_video/gc_read_video, capability 7719, latch-buffer ownership and header contract via a hand-assembled tracer guest (VI-03, FRAME-01, FRAME-02, PKG-02)

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 15-02-PLAN.md — Independent tools/video_reference.py; validation-order, lifecycle, blank-tier, page-offset (OQ-1) and extent matrices; latch timing; first mutant batch (VI-03, FRAME-01, FRAME-02)

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 15-03-PLAN.md — Original compiled double-buffering guest, pinned re-probe hard gate, oracle-first admission, byte-exact field comparison, controls and replay (GUEST-01, GUEST-02, PKG-02)

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 15-04-PLAN.md — VI write-stream fuzz seam, full mutant batch, measured cost and A/B benchmark record (VI-03, PKG-02)

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 15-05-PLAN.md — Installed consumer --vi route, profile and qualification video sections, one batched enrollment with a single reviewed admission (PKG-01, PKG-02, PKG-03, FRAME-02)

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 15-06-PLAN.md — Remaining docs and LibFuturo refresh, phase-close lanes, cost bound and baseline comparison, lessons and validation sign-off (PKG-03, FRAME-02, PKG-02)

## Progress

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 13. Seams, benchmark and measured forms | 5/5 | Complete    | 2026-11-23 |
| 14. Guest time, address windows and polled VI timing | 6/6 | Complete    | 2026-11-25 |
| 15. XFB scanout, frame API and installed VI proof | 6/6 | Complete    | 2026-11-25 |

## Rolling Horizons

Refreshed 2026-11-23 at v0.5 kickoff from the [v0.5 synthesis](research/v0.5-SYNTHESIS.md).
Horizons are direction, not commitments: no phase numbers or requirement mappings
until a milestone is selected through the saved fan-out protocol. Each milestone
refreshes this section. Local sequencing steps are not a product ceiling.

### Near term (next one to three milestones)

- **v0.5 Guest time, MMIO and VI scanout** (selected 2026-11-23; see current milestone):
  seam refactor, measured compiled byte/halfword/arithmetic forms, guest-time model,
  address-window/MMIO dispatch, guest-programmed VI timing and XFB scanout as a raw frame.
- **v0.6 SI standard-pad input and rumble output:** four ports through the MMIO seam,
  logical input sampled at advance start, analog axes/triggers plus digital clicks,
  an original guest that turns scripted input into scanned-out pixels.
- **v0.7 GX clear and EFB-to-XFB copy:** smallest honest FIFO/command slice that
  draws through VI; needs an independent oracle for RGB-to-YUV encode first.

### Mid term

- Interrupt/exception substrate (external interrupt, decrementer, MSR/rfi, PI) and the
  libogc VSync/PAD callback path; admit libogc/devkitPPC producer samples only for
  services actually exercised.
- Broader Gekko behavior against independent expectations: FPU and paired-single,
  BAT/MMU translation, cache visibility and scheduling, wider integer coverage.
- DSP/AI audio and ARAM transfers; then a small original rights-cleared playable
  input/audio/video loop.
- Performance: decoded-instruction cache or other measured improvements, justified
  by a correct benchmarked workload and the non-gating A/B baseline.

### Long term

- Separately selected firmware/boot and DI/disc routes with lawful inputs, exact retail
  profiles when relevant, and explicit media identities and errors.
- EXI cards, SRAM/RTC, host durability and identity-checked snapshots.
- A useful host frontend, optional contract-preserving bridges (libretro, LibFuturo
  when a current contract and installed consumer exist), other hosts and hosted CI.
- Hardware-capture qualification where an owner decision and physical access exist.

Research horizons in [SUMMARY.md](research/SUMMARY.md) do not authorize these.
LibFuturo adoption remains unqualified: its current input contract has no analog
axes, port identity or rumble output, so a GameCube route needs a separately
authorized contract change. Publication, license and release stay separate gates.
