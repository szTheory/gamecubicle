---
gsd_state_version: "1.0"
milestone: v0.5
milestone_name: Guest time, MMIO and VI scanout
status: planning
last_updated: "2026-11-23T23:20:35.448Z"
last_activity: 2026-11-23
progress:
  total_phases: 0
  completed_phases: 0
  total_plans: 0
  completed_plans: 0
  percent: 0
---

# Project State

## Project Reference

See [PROJECT.md](PROJECT.md), [milestone history](MILESTONES.md) and
[AUTONOMY.md](AUTONOMY.md).
**Core value:** Run rights-cleared GameCube software faithfully through a deterministic
machine with reproducible behavior and integration evidence.
**Current focus:** No active milestone; v0.4 complete locally.

## Current Position

Phase: Not started (defining requirements)
Plan: —
Status: Defining requirements
Last activity: 2026-11-23 — Milestone v0.5 started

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

## Blockers and Limits

No blocker remains within the completed scope. GX/EFB/VI, timed scanout, calibrated
color, general ABI/libogc, retail boot, devices, hardware/cycle accuracy, other hosts,
hosted CI, LibFuturo adoption and playable-game compatibility remain unqualified.
These future product boundaries are not deferred selected requirements or waivers.
License, visibility, publication, release and physical testing remain separate gates.

## Deferred Items

No selected v0.4 requirement is deferred; zero acknowledged verification overrides.
[ROADMAP.md](ROADMAP.md) preserves unselected rolling candidates toward useful play.

## Session Continuity

Owner paused after local closeout, then resumed on 2026-11-23; the pause handoff was
consumed and the runtime switch to Claude was committed. See [continue.md](continue.md).
No active phase or implementation work remains.
Automated apps/tests stay background/headless to preserve desktop focus.
Next actor: owner, only if/when selecting a future milestone; numbering continues at13.
No user action is needed for this completed local work.
