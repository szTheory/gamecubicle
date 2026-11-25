# Roadmap: GameCubicle

## Milestones

- [x] **v0.1 — Bounded native diagnostic** — phases 1–3 complete locally. [Archive](milestones/v0.1-ROADMAP.md).
- [x] **v0.2 — Original DOL/ELF homebrew loading** — phases 4–6 complete locally. [Archive](milestones/v0.2-ROADMAP.md).
- [x] **v0.3 — Compiler-built homebrew execution** — phases 7–9 complete locally. [Archive](milestones/v0.3-ROADMAP.md).
- [x] **v0.4 — Compiler-built software framebuffer** — phases 10–12 complete locally. [Archive](milestones/v0.4-ROADMAP.md).
- [x] **v0.5 — Guest time, MMIO and VI scanout** — phases 13–15 complete locally. [Archive](milestones/v0.5-ROADMAP.md).

These are local GSD planning checkpoints, not software releases or publication.
Evidence: [v0.5 audit](milestones/v0.5-MILESTONE-AUDIT.md),
[integration](v0.5-INTEGRATION.md), [milestone history](MILESTONES.md),
[public qualification](../docs/qualification.md).

## Current Position

No milestone is active. v0.5 closed locally with an audit of 20 of 20 requirements, three
verified phases (13–15) and five accepted, non-blocking tech-debt items recorded in the
[audit](milestones/v0.5-MILESTONE-AUDIT.md). The next milestone is selected through the
standing `$gsd-new-milestone` procedure (rolling candidates below: v0.6 SI input and
rumble, v0.7 GX clear and EFB copy). License, visibility, publication, release, remote
provisioning and physical testing retain their separate authority gates.

## Rolling Horizons

Refreshed 2026-11-23 at v0.5 kickoff from the [v0.5 synthesis](research/v0.5-SYNTHESIS.md); v0.5 completed 2026-11-25.
Horizons are direction, not commitments: no phase numbers or requirement mappings
until a milestone is selected through the saved fan-out protocol. Each milestone
refreshes this section. Local sequencing steps are not a product ceiling.

### Near term (next one to three milestones)

- **v0.5 Guest time, MMIO and VI scanout** (complete locally 2026-11-25; [archive](milestones/v0.5-ROADMAP.md)):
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
