# Roadmap: GameCubicle

## Milestones

- [x] **v0.1 — Bounded native diagnostic** — phases 1–3 complete locally. [Archive](milestones/v0.1-ROADMAP.md).
- [x] **v0.2 — Original DOL/ELF homebrew loading** — phases 4–6 complete locally. [Archive](milestones/v0.2-ROADMAP.md).
- [x] **v0.3 — Compiler-built homebrew execution** — phases 7–9 complete locally. [Archive](milestones/v0.3-ROADMAP.md).
- [x] **v0.4 — Compiler-built software framebuffer** — phases 10–12 complete locally. [Archive](milestones/v0.4-ROADMAP.md).
- [x] **v0.5 — Guest time, MMIO and VI scanout** — phases 13–15 complete locally. [Archive](milestones/v0.5-ROADMAP.md).
- [x] **v0.6 — SI standard-pad input and rumble** — phases 16–18 complete locally (shipped 2026-12-02, 21 of 21 requirements, audit `tech_debt`). [Archive](milestones/v0.6-ROADMAP.md).

These are local GSD planning checkpoints, not software releases or publication.
Evidence: [v0.6 audit](milestones/v0.6-MILESTONE-AUDIT.md),
[v0.6 requirements](milestones/v0.6-REQUIREMENTS.md), [milestone history](MILESTONES.md),
[public qualification](../docs/qualification.md).

## Current Position

No milestone is active. v0.6 is archived; the next milestone is not initialized. The
proposed v0.7 is listed under Rolling Horizons and needs the saved fan-out selection
protocol before any phase numbers (next free number: 19) or requirement mappings exist.
License, visibility, publication, release, remote provisioning and physical testing
retain their separate authority gates.

## Phases

<details>
<summary>✅ v0.1 — v0.5 (Phases 1–15) — SHIPPED locally</summary>

Phase detail is in the milestone archives linked above.

</details>

<details>
<summary>✅ v0.6 SI standard-pad input and rumble (Phases 16–18) — SHIPPED 2026-12-02</summary>

- [x] Phase 16: Probe, device seam and SI register file (8/8 plans) — completed 2026-12-01
- [x] Phase 17: VI-clocked polling, host pad API and lifecycle (6/6 plans) — completed 2026-12-01
- [x] Phase 18: Input-driven compiled guest and installed evidence (12/12 plans) — completed 2026-12-02

Full phase detail: [v0.6 roadmap archive](milestones/v0.6-ROADMAP.md).

</details>

## Rolling Horizons

Refreshed 2026-12-02 at v0.6 close from the [v0.6 audit](milestones/v0.6-MILESTONE-AUDIT.md)
and LESSONS.md; v0.6 shipped 2026-12-02.
Horizons are direction, not commitments: no phase numbers or requirement mappings
until a milestone is selected through the saved fan-out protocol. Each milestone
refreshes this section. Local sequencing steps are not a product ceiling.

### Near term (next one to three milestones)

- **v0.7 Interrupt/exception substrate with VI and SI delivery:** PI cause/mask,
  external interrupt, decrementer, MSR/rfi, mtspr/mfspr; re-run the same pad guest
  behavior (the v0.6 literal tape and oracle) under ISR delivery of VI and SI; close the
  libogc VI offset 0x6C hole. Carries a third reviewed `tools/check.py` admission for the
  deferred v0.6 gate gaps: a stage marker deleted together with its pin line
  (WR-02), the SI proof hook pattern that accepts any JSON payload (IN-03), the mutant
  campaign primary case enforced per mutant, mutants for the forms bclr BO12, rlwimi and
  stwux, and per-counter negative controls for consumer-reported pad counters. Details in
  LESSONS.md (Phase 18) and the v0.6 audit.
- **v0.8 AI DMA audio without DSP execution:** a lazy closed-form AI clock, AI registers
  in the DSP block, no DSP microcode execution.
- **v0.9 GX clear and EFB-to-XFB copy:** smallest honest FIFO/command slice that draws
  through VI; RGB-to-YUV encode has no hardware-measured source, so the encode is labeled
  project-defined and scoped to exact EFB RGB, copy semantics and neutral anchors.
- **v0.10 libogc boot target:** for example a Zlib-licensed controller-test homebrew after
  license verification, plus EXI SRAM/RTC and the DSP mailbox handshake that `SYS_Init`
  needs (including `PAD_Init` first-contact behavior); admit libogc/devkitPPC producer
  samples only for services actually exercised.

### Mid term

- Broader Gekko behavior against independent expectations: FPU and paired-single,
  BAT/MMU translation, cache visibility and scheduling, wider integer coverage.
- Performance: decoded-instruction cache or other measured improvements, justified
  by a correct benchmarked workload and the non-gating A/B baseline.
- Cost discipline: serial-lane and cold-cache canonical cost exceeded the v0.6 +8 s bound
  (owner accepted the warm-cache reading); revisit the bound or cut cold cost before the
  next large inventory lands.

### Long term

- Separately selected firmware/boot and DI/disc routes with lawful inputs, exact retail
  profiles when relevant, and explicit media identities and errors.
- EXI cards, SRAM/RTC, host durability and identity-checked snapshots.
- A useful host frontend, optional contract-preserving bridges (libretro, LibFuturo
  when a current contract and installed consumer exist), other hosts and hosted CI.
- Hardware-capture qualification where an owner decision and physical access exist; it
  would also settle the SI timing items labeled hardware-unverified.

Research horizons in [SUMMARY.md](research/SUMMARY.md) do not authorize these.
LibFuturo adoption remains unqualified: its current input contract has no analog
axes, port identity or rumble output, so a GameCube route needs a separately
authorized contract change. Publication, license and release stay separate gates.
