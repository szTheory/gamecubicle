# Kickoff record

Date: 2026-11-09 local.

## Outcome

Project context, existing configuration, four research dimensions plus synthesis,
proposed requirements, roadmap and resumable state are present. The proposed
diagnostic milestone has three phases; all 22 initial requirements map to
exactly one phase. No implementation or emulator qualification is complete.

## Required owner decision

Recommend the original synthetic direct-entry integer diagnostic, bounded native
C machine and independent installed/relocated consumer. This gives a small
semantic guest and integration proof without bringing firmware or a homebrew
runtime into the first implementation. It does not demonstrate boot or games.

Alternatives are a small source-built libogc program, which brings startup,
loader and runtime dependencies forward, or firmware-first, which needs lawful
inputs and a larger coupled boot/device scope. See
[research synthesis](research/SUMMARY.md) and [proposed roadmap](ROADMAP.md).

The source of this gate is the bootstrap's explicit statement that no first
milestone is selected and AUTONOMY.md's reservation of applicable milestone
boundaries. The automatic kickoff flag does not erase that project-specific
reservation. The owner selects scope next; then the agent resumes Phase 1
discussion/planning and authorized implementation/verification. No repeated
approval of routine steps is needed. New milestones remain separate choices.

The proposed synthetic profile selects no retail region, revision, video mode
or firmware. Those are unqualified and deferred until an observable route needs
them. License, visibility and publication remain separate owner decisions.

## Verification performed

- Checked all core artifacts are substantive and have no unfinished-write marker.
- Checked requirement uniqueness, exact one-phase coverage, consistent traceability,
  three MVP phases and two to five success criteria per phase.
- Checked saved state preserves the owner gate, has no completion claims and has
  no phase plans; automatic chain is inactive while general auto-advance remains enabled.
- GSD roadmap analysis recognizes all three phases with no completion conflicts.
  Initialization query reports all core artifacts present.
- Checked new public planning/research documents for personal absolute paths and
  checked whitespace with `git diff --check`.
- Instruction generation deliberately preserved the hand-written AGENTS.md.

These are planning checks. No emulator build, test, fixture admission, hardware
run, hosted CI, remote creation or publication occurred.

## Runtime observations

OpenGSD runtime identity reports package `@opengsd/gsd-core`, version 1.20.0.
The installed runtime warns that the extra config `preferences` key is ignored;
the substantive policy remains in AGENTS.md and AUTONOMY.md. It also warns about
static agent model configuration and overridden global defaults. This kickoff
used the resolver's explicit model and effort on each typed spawn, so it did
not rely on rebaking global agent definitions. No global installation was changed.

Public LibFuturo contract availability remains unverified, not evidence of its
absence. The requirement is an early fit assessment; no adoption or shared edit
was selected. Research citations identify implementation observations separately
from hardware qualification.

## Owner selection after kickoff

On 2026-11-09 the owner replied "follow ur recs", selecting the recommended
bounded native diagnostic milestone and its three phases. The former first-scope
stop is resolved. Continue routine authorized work autonomously; do not ask again
for this selection. Retail region/revision, firmware/video qualification, license
and publication remain deferred as specified in the selected roadmap.
