# Phase 17: VI-clocked polling, host pad API and lifecycle - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.

**Date:** 2026-12-01
**Phase:** 17-vi-clocked-polling-host-pad-api-and-lifecycle
**Areas discussed:** Phase 16 constraints, model-first ordering, poll scheduling, sampling rule, public API, lifecycle

No interactive questions were asked. The milestone fan-out (adopter/API, hardware sequencing, security/lifecycle, adversarial) and Phase 16's verified results already fixed the decision set; AUTONOMY.md forbids re-asking resolved decisions. The public API shape is the owner-authorized synthesis. The enrolled stage-17 gate data (names, cases, markers) from Phase 16 is binding.

## Alternatives considered (not re-asked)

| Area | Chosen | Alternatives not chosen |
|------|--------|-------------------------|
| Input sampling | Immediate host store; poll/TSTART samples at its tick | Advance-start latch (chunk-dependent replay); tick-stamped core queue |
| Poll clock | Inside vi_boundary on the half-line grid | Second deadline scalar; per-advance poll epochs |
| Pad read-back | none (`gc_read_pad_output` only) | `gc_read_pad_port` (cut) |
| Rumble | level + generation + change tick, pulled | callback; event ring |
| Lifecycle | pads persist across reset/load; SI state clears | pads cleared on reset |

## Decided autonomously

[auto] [Sched] — Q: "Where poll state lives" → Selected: "embedded gc_si struct, no allocation" (reversible technical)
[auto] [Sched] — Q: "Poll arithmetic representation" → Selected: "integer half-line counts per field" (reversible technical)
[auto] [API] — Q: "Button macro names" → Selected: "project-worded, mirrors profile doc map" (reversible technical)
[auto] [Test] — Q: "Randomized partition source" → Selected: "seeded xorshift recorded in the oracle" (reversible technical)
[auto] [Test] — Q: "Draft file naming" → Selected: "pad_api_draft.c then git mv last" (reversible technical)
[auto] [Docs] — Q: "Docs location" → Selected: "enrolled headings in homebrew-si-profile.md" (reversible technical)

## Deferred Ideas

Guest/consumer/packaging (Phase 18); interrupts (v0.7); read-back and queue APIs (future).
