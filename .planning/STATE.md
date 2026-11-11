---
gsd_state_version: "1.0"
milestone: v0.4
milestone_name: Compiler-built software framebuffer
status: Awaiting next milestone
stopped_at: Owner-requested pause after v0.4 local closeout
last_updated: "2026-11-11T03:02:25.857Z"
last_activity: 2026-11-10
last_activity_desc: Verified local milestone archive and closeout
progress:
  total_phases: 3
  completed_phases: 3
  total_plans: 4
  completed_plans: 4
  percent: 100
current_phase: 12
---

# Project State

## Project Reference

See [PROJECT.md](PROJECT.md), [milestone history](MILESTONES.md) and
[AUTONOMY.md](AUTONOMY.md).
**Core value:** Run rights-cleared GameCube software faithfully through a deterministic
machine with reproducible behavior and integration evidence.
**Current focus:** No active milestone; v0.4 complete locally.

## Current Position

Phases 10–12, four plans and all ten selected requirements are verified complete.
Normal and actual ASan/UBSan checks, independent code/security/coverage/goal reviews,
cross-phase integration and milestone audit passed. All review findings are closed;
no human UAT, verification override or selected requirement remains open.

Archived evidence: [roadmap](milestones/v0.4-ROADMAP.md),
[requirements](milestones/v0.4-REQUIREMENTS.md),
[audit](milestones/v0.4-MILESTONE-AUDIT.md), [integration](v0.4-INTEGRATION.md),
[archive preservation](milestones/v0.4-ARCHIVE-VERIFICATION.json).
Local checkpoint `gsd/v0.4` is planning history, not a software release/publication.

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

Owner requested pause after local closeout. Resume with `$gsd-resume-work` using
[HANDOFF.json](HANDOFF.json), [.continue-here.md](.continue-here.md) and
[continue.md](continue.md). No active phase or implementation work remains.
Automated apps/tests stay background/headless to preserve desktop focus.
Next actor: owner, only if/when selecting a future milestone; numbering continues at13.
No user action is needed for this completed local work.
