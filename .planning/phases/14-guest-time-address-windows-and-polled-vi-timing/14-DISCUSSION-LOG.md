# Phase 14: Guest time, address windows and polled VI timing - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.

**Date:** 2026-11-24
**Phase:** 14-guest-time-address-windows-and-polled-vi-timing
**Areas discussed:** Public API and profile, Time model, Address windows and MMIO, VI register file and timing, Verification

No prompt was issued. The hard-to-reverse public-contract choices (profile id/name, constructor, time struct,
capability bits, status/contract invariants) were already selected as one coherent set by the owner-authorized
v0.5 synthesis and adversarial review (`.planning/research/v0.5-SYNTHESIS.md`, `v0.5-ADVERSARIAL.md`), which ran the
standing fan-out protocol (CPU/time, video, API/security, build/performance, verification/rights lenses with an
adversarial pass). AUTONOMY.md directs automatic adoption of supported recommendations within the selected scope,
so they are recorded with their reversibility rating instead of re-asked. The phase's own open facts (time-base
divisor, VI offsets against a second source, licenses) are research items, not preferences.

## Decided autonomously

[auto] [Time] — Q: "K value" → Selected: "K = 3" (costly, not prompted: pinned by the adopted invariant K*4096 < 15,444; alternatives K=1, K=2; real-time host requirement drove the choice; bump `model_version` to change)
[auto] [Time] — Q: "VI time evaluation" → Selected: "lazy pure function of ticks or one deadline scalar" (reversible technical — internal; behavior pinned by split-invariance)
[auto] [MMIO] — Q: "register table layout" → Selected: "static descriptor array plus switch" (reversible technical — internal)
[auto] [Seams] — Q: "MMIO entry point" → Selected: "replace Phase 13 slow-path stubs for the new profile only" (reversible technical — seam built for it)
[auto] [Verification] — Q: "fixture style" → Selected: "hand-assembled words, producer-built guest deferred to Phase 15" (reversible technical)
[auto] [Process] — Q: "test executable and enrollment" → Selected: "one new executable, one batched gate edit and one admission refresh" (reversible technical — Phase 13 pattern)
