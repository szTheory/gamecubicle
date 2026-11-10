# Roadmap: GameCubicle

## Milestones

- [x] [v0.1 — Bounded native diagnostic](milestones/v0.1-ROADMAP.md) — phases 1–3 complete locally, 2026-11-10; all 22 requirements verified.
- [x] [v0.2 — Original DOL/ELF homebrew loading](milestones/v0.2-ROADMAP.md) — phases 4–6 complete locally, 2026-11-10; all 19 requirements verified.

Both are local GSD planning checkpoints, not software releases or publication.
Evidence: [v0.2 audit](milestones/v0.2-MILESTONE-AUDIT.md),
[integration](v0.2-INTEGRATION.md), [milestone history](MILESTONES.md).

## Current Position

No active milestone or phase. Owner selects the next milestone when ready; phase
numbering continues at 7. No implementation is authorized for the candidates below.
[AUTONOMY.md](AUTONOMY.md) retains the owner’s research fan-out, small-dependency,
automated verification and measured CI-efficiency preferences for future work.
License, visibility, publication, remote provisioning, release and physical hardware
remain separately gated. No user action is needed for the completed local work.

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
