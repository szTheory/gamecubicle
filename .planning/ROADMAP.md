# Roadmap: GameCubicle

## Milestones

- [x] [v0.1 — Bounded native diagnostic](milestones/v0.1-ROADMAP.md) — phases1–3 complete locally,2026-11-10;22 selected requirements verified.
- [x] [v0.2 — Original DOL/ELF homebrew loading](milestones/v0.2-ROADMAP.md) — phases4–6 complete locally,2026-11-10;19 selected requirements verified.
- [x] [v0.3 — Compiler-built homebrew execution](milestones/v0.3-ROADMAP.md) — phases7–9 complete locally,2026-11-10;12 selected requirements verified.

These are local GSD planning checkpoints, not software releases or publication.
Evidence: [v0.3 audit](milestones/v0.3-MILESTONE-AUDIT.md),
[integration](v0.3-INTEGRATION.md), [milestone history](MILESTONES.md),
[public qualification](../docs/qualification.md).

## Current Position

No active milestone or phase. v0.3 is complete with no selected requirement, open
review/security item, human UAT or verification override remaining. Phase numbering
continues at10 after the owner selects the next milestone. AUTONOMY.md retains
focused/adversarial upstream scoping, automatic reversible adoption and full local
verification/review/closeout within selected scope. No user action is needed for
completed work. License, visibility, publication, release, remote provisioning and
physical testing keep their separate authority gates.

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
