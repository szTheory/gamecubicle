# Roadmap: GameCubicle

## Milestones

- [x] **v0.1 — Bounded native diagnostic** — phases 1–3 complete locally. [Archive](milestones/v0.1-ROADMAP.md).
- [x] **v0.2 — Original DOL/ELF homebrew loading** — phases 4–6 complete locally. [Archive](milestones/v0.2-ROADMAP.md).
- [x] **v0.3 — Compiler-built homebrew execution** — phases 7–9 complete locally. [Archive](milestones/v0.3-ROADMAP.md).
- [x] **v0.4 — Compiler-built software framebuffer** — phases 10–12 complete locally. [Archive](milestones/v0.4-ROADMAP.md).

These are local GSD planning checkpoints, not software releases or publication.
Evidence: [v0.4 audit](milestones/v0.4-MILESTONE-AUDIT.md),
[integration](v0.4-INTEGRATION.md), [milestone history](MILESTONES.md),
[public qualification](../docs/qualification.md).

## Current Position

No active milestone. All selected v0.4 requirements, phase reviews and integration
checks passed; local closeout is complete without overrides or human UAT.
Future milestone selection uses the saved upstream/adversarial protocol and starts
at Phase 13. No later phase is initialized. License, visibility, publication, release,
remote provisioning and physical testing retain their separate authority gates.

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
