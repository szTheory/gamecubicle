---
gsd_state_version: "1.0"
milestone: v0.5
current_phase: 13
current_phase_name: Seams, benchmark and measured forms
status: planning
last_updated: "2026-11-24T02:37:19.355Z"
last_activity: 2026-11-23
last_activity_desc: v0.5 roadmap created (phases 13-15, 20/20 requirements mapped)
state_head: 2e944d021aec7ae74ac50cbd43df0468a5a3bc75
progress:
  total_phases: 3
  completed_phases: 0
  total_plans: 5
  completed_plans: 0
milestone_name: Guest time, MMIO and VI scanout
---

# Project State

## Project Reference

See [PROJECT.md](PROJECT.md), [milestone history](MILESTONES.md) and
[AUTONOMY.md](AUTONOMY.md).
**Core value:** Run rights-cleared GameCube software faithfully through a deterministic
machine with reproducible behavior and integration evidence.
**Current focus:** Phase 13 — Seams, benchmark and measured forms (v0.5, 0 of 3 phases).

## Current Position

Phase: 13 (Seams, benchmark and measured forms) — READY TO EXECUTE
Plan: —
Status: Roadmap created; ready to plan Phase 13
Last activity: 2026-11-23 — v0.5 roadmap created (phases 13-15, 20/20 requirements mapped)

Progress: [░░░░░░░░░░] 0% (0 of 3 phases)

## Accumulated Context

The original compiled loop produces independently checked baseline/alternate software
pixels in guest RAM through existing memory inspection. Complete RAM/GPR/CR/PC/LR/CTR,
continuation, owned reset/replacement images, refusals and peer isolation are checked.
The same two installed/relocated consumer builds prove five routes and a retained,
fully checked direct-Y PGM in `build/installed-surface.pgm`.

Current regressions are offline, with zero guest-producer invocations and no runtime
dependency. The explicit pinned-producer replay is historical byte-identical evidence.
Normal package evidence binds current sources/artifacts; actual ASan/UBSan flags and
execution qualify native/control checks. The installed host writer used normal builds.
Post-open libc write/close failures were handled but not fault-injected.

v0.5 decisions in force (from the synthesis and adversarial review): ticks are a
deterministic model of retired work (K<=3), never hardware cycles; one VI deadline
scalar, no general event queue; capabilities are static per profile with `GC_NO_FRAME`
for no frame yet; VI latch points, reset values and edge behavior without independent
sources are labeled project-defined. Phase 13 probes the real VI guest source with the
pinned producer; FORM-02 is the fallback gate that can move scanout to the next milestone.

## Blockers and Limits

No blocker. Pre-phase checks still open: pinned-producer reacquisition (Zig is not
installed locally), core clock/time-base ratio, VI offsets/widths and half-line
constants against a second source, and YAGCD/libogc license status. GX/EFB, interrupts,
SI, audio, calibrated color, general ABI/libogc, retail boot, hardware/cycle accuracy,
other hosts, hosted CI, LibFuturo adoption and playable-game compatibility remain
unqualified. License, visibility, publication, release and physical testing remain
separate gates.

## Deferred Items

No selected v0.5 requirement is deferred. If FORM-02 triggers, the scanout requirements
move to the next milestone with the roadmap updated. [ROADMAP.md](ROADMAP.md) preserves
unselected rolling candidates (SI v0.6, GX v0.7) toward useful play.

## Session Continuity

Milestone v0.5 started 2026-11-23; roadmap written with phases 13-15.
Automated apps/tests stay background/headless to preserve desktop focus.
Next actor: GSD workflow, `/gsd-plan-phase 13` (discuss first if desired).
No user action is needed for this planning work.
