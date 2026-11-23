# GameCubicle autonomous workflow

Prepared 2026-11-09 local / 2026-11-10 UTC. The owner requested the established
emulator-project setup pattern for GameCubicle, a GameCube emulator. This
carries forward portable C, routine autonomous GSD progress, source-grounded
milestone research, a rolling roadmap, automated evidence and releases when
ready and authorized. The owner selected the recommended bounded native diagnostic milestone on
2026-11-09 ("follow ur recs"). Its three roadmap phases are authorized for local
planning, implementation and required verification. Later milestone selection
and publication remain separate gates. Do not inherit a sibling's selected milestone or active chain.

## Initialization and milestone work

On 2026-11-10 the owner requested this fresh `$gsd-new-milestone` kickoff to
select the next useful slice through focused upstream fan-out, primary sources
and adversarial review, automatically follow the coherent recommendation, and
run `$gsd-autonomous` through implementation, verification, reviews, fixes and
local closeout, continuing phase numbering at 10. The selected recommendation
is **Compiler-built software framebuffer** (v0.4): original runtime-input-driven
compiled pixels in guest RAM, existing memory inspection, and an installed host
luma-code export. This authorizes its routine local work and producer feasibility
probe. It does not qualify or authorize VI/GX, timed video, physical testing,
publication or a subsequent milestone. No repeated scope acceptance is needed.

Use `$gsd-new-project --auto @.planning/bootstrap/PROJECT-SEED.md` for an
uninitialized project. After GSD creates and validates its roadmap, use
`$gsd-autonomous` for the selected milestone. Later milestones use the installed
new-milestone flow, then autonomous execution within the selected scope.

On 2026-11-10 the owner selected original DOL/ELF homebrew loading for the next
milestone and explicitly requested upstream research fan-out, adoption of the
synthesized recommendations, and `$gsd-autonomous` through that milestone.
This authorizes its bounded local discussion, planning, implementation, checks,
review, fixes and closeout. It does not authorize publication or a later milestone.

On 2026-11-10 the owner selected **Compiler-built homebrew execution** for the
next milestone, explicitly requested focused upstream fan-out and adversarial
review, authorized automatic adoption of the synthesized recommendations, and
requested `$gsd-autonomous` through implementation, automated verification,
reviews and local closeout. This covers routine reversible producer acquisition
and local tooling within that scope; publication, license, physical testing and
subsequent milestones retain their separate gates. No repeated acceptance of
the same recommended scope or phase choices is required.

At each milestone discussion, read current decisions, state, roadmap,
requirements, lessons, source, tests, CI and qualification gaps. Recheck only
sibling/LibFuturo evidence that can change the decision. Research independent
questions across hardware, API/host/media, verification/rights, performance,
security and user value. The owner explicitly authorizes focused subagent fan-out
for discussion and research, including adversarial review, across future sessions
in this project. Delegate independent decisions with clear file ownership; use
additional rounds only while they can change the decision or verification. For lightweight
delegation, use the active runtime's light tier from `.planning/config.json`
(Claude: Haiku 5.5 at xhigh; Codex: GPT-6 Luna at xhigh); reserve stronger
synthesis/review for consequential tradeoffs. Include an adversarial pass and
stop adding research when it no longer changes the recommendation or test.

### Discussion and recommendation protocol

1. Load current project/phase decisions, actual source and prior evidence first.
   Enumerate unresolved decisions and group independent questions for fan-out.
2. Apply relevant lenses: hardware/timing, native API/ownership, adopter/product,
   security/untrusted input, testing/oracles/rights, portability/build/package,
   audio/raster and performance/CI. Add UI/UX or other specialties only when the
   current scope needs them; unrelated role lists are not a research requirement.
3. For each decision compare viable choices, practical examples, pros/cons,
   dependencies, patterns, anti-patterns, footguns and reusable lessons. Prefer
   reputable primary sources, current official contracts and actual source.
   Label inference, uncertain edge behavior and historical/implementation evidence.
4. Synthesize one coherent recommendation set, resolve interactions between
   recommendations, and challenge it with an adversarial pass. Investigate further
   only where a material uncertainty could change the result; there is no promise
   of a perfect one-shot design or exhaustive knowledge.
5. Automatically adopt the synthesized recommendations for routine reversible
   decisions within selected scope. Record the decision, rationale, alternatives,
   evidence/limits and conditions for reopening in phase CONTEXT.md and the
   discussion log. The owner does not need to paste the boilerplate or accept
   each question again. Ask only for a materially new scope/authority/risk/cost
   consequence or an applicable milestone boundary.
6. At later phases read existing decisions rather than restarting resolved
   discussions. Reopen only on new contradictory evidence or changed requirements.

The owner reaffirmed this protocol on 2026-11-10: apply it upstream when scoping
milestones as well as at phase discussion. Give each independent question enough
breadth and depth to change a decision, synthesize compatible recommendations,
and use targeted follow-up fan-out only for unresolved consequential questions.
Treat the requested one-shot recommendation as a coherent decision set with
explicit evidence limits; perfection is not a completion criterion.

### Reaffirmed defaults for the next kickoff

After v0.3 closeout, the owner reaffirmed these as standing defaults for both
milestone scoping and phase discussion: focused subagent fan-out across relevant
stakeholder specialties, breadth and depth for each unresolved decision, reputable
primary sources, adversarial challenge and one coherent recommendation set.
Compare other products or ecosystems where their actual patterns, failures or
tradeoffs can change the decision. Use emulator/CPU/rendering/host/build/security/
adopter lenses when relevant; use UI/UX conventions and least-surprise principles
when the selected scope contains an interface. An unrelated role or language list
is not a checklist. Stop at diminishing returns; do not promise perfection.

Automatically follow supported reversible recommendations within the selected
scope. The next fresh-context kickoff should use `$gsd-new-milestone` to select
and scope the next useful GameCube product slice, then `$gsd-autonomous` through
implementation, useful automated verification, reviews, fixes and local closeout.
This records the requested next-session workflow; it does not initialize a
milestone now or remove material scope/authority/risk/cost gates.

The owner also reaffirmed useful automation at the earliest verification seam,
including throwaway probes, with a target of zero human UAT wherever automated evidence can establish the
outcome. Retain CI checks only for recurring value, record evidence/lessons to prevent repeated
investigation, and inspect measured CI/CD bottlenecks before and after runs while
preserving distinct coverage. Prefer small flat dependencies and clear original
or rights-reviewed copied mechanisms when that tradeoff wins. Do not force
automation without useful feedback or add a dependency/cache/matrix by habit.

### Standing `$gsd-new-milestone` procedure (owner-set 2026-11-23)

Every `$gsd-new-milestone` run, with or without arguments, does this without asking
"what do you want to build next?":

1. Load project, roadmap, state, lessons, source, tests and qualification gaps.
2. Refresh `## Rolling Horizons` in ROADMAP.md (near/mid/long term) from what the last
   milestone proved and what is newly unblocked.
3. Select the next milestone yourself: coherent, toward playable rights-cleared play, not a toy.
4. Fan out subagents (context efficiency) with the owner's boilerplate: for each decision
   point consider breadth and depth across relevant role lenses (architecture, API,
   security, verification/rights, build/CI/performance, domain/hardware, product/adopter;
   UI/UX only when an interface is in scope), pros/cons, patterns/anti-patterns/footguns,
   other emulators/ecosystems, reputable primary sources (label sourced vs recalled vs
   inference), an adversarial pass, diminishing-returns stopping; synthesize one coherent
   recommendation set and auto-follow it for routine reversible choices.
5. Prefer small copied/owned mechanisms over dependencies; run cheap consistency checks
   before long suites; find bottlenecks and low-hanging fruit rather than repeating failures.
6. Skip the "research?" and scope-confirmation prompts (research is step 4), create
   requirements and roadmap, commit, then tell the owner the single command to run after
   `/clear` for the whole milestone end to end: `/gsd-autonomous`.

Material scope, authority, risk, cost, publication, license, hardware or irreversible
actions still need the owner. Recalled (unfetched) facts must be verified before a phase freezes.

### Dependencies

Prefer a small, flat dependency tree. A small amount of clear project-owned code
or a rights-reviewed copied mechanism can be preferable to a new dependency when
it meets the need without duplicating complex maintenance or security work.
For a proposed dependency record its concrete value, alternatives, transitive
tree, license/provenance, update burden and runtime versus development role.
Use a dependency when that tradeoff wins; avoid speculative abstractions and
automatic downloads. Copying code still requires applicable rights and attribution.
Keep the machine's runtime dependency set minimal.

Distinguish accepted direction, reversible defaults, proposals and open material
choices. Recommend a concrete path with evidence and practical consequences.
Ask only where the answer changes scope, authority, risk, cost, an irreversible
action or a required milestone boundary. Once authorized, carry the selected
phase through implementation, appropriate local builds/tests, CI, review, fixes
and bounded retests. Runtime length alone is not an approval gate. Preserve
specific resource caps, no-retry rules and unresolved safety stops.

Keep a rolling roadmap toward playable rights-cleared GameCube software and
broader accuracy/performance. Narrow diagnostic milestones are sequencing,
not a permanent product ceiling. Consider native API quality and LibFuturo fit
from initial architecture; require actual consumer evidence for adoption.

## Verification and efficiency

### Background automation

Owner correction on 2026-11-10: launch automated apps and tests in the background
by default so the shared computer remains usable. Headless checks and shell
builds should keep desktop focus unchanged. Use foreground only when a specific
check genuinely requires it; explain the need before activation and bound the
foreground interval. Diagnose background failures within existing limits; a
timeout alone does not authorize taking focus. Preserve this preference across
future project sessions and any host/demo automation introduced here.

### Local commits with branch-none workflow

When the owner has selected `git.branching_strategy: none` and authorized the
current repository's local task commits on its current main branch, keep
`git.allow_default_branch_commits: true` enabled through GSD config. This resolves
the protected-branch commit guard for local workflow bookkeeping and task commits
only; it does not authorize a push, pull request, publication or release. If that
owner authorization is absent or withdrawn, retain the protected-branch stop.

The target is zero human verification/UAT where meaningful automated evidence
can establish the result. At every verification step, first identify what useful
feedback can be produced automatically, implement it as early as the behavior
exists, and run it before handing anything to the owner. This applies to review,
phase verification, milestone audit, installed consumers and release artifacts.
Use component/integration/end-to-end/smoke/seam checks according to the boundary.
Temporary probes and throwaway tools are welcome when they answer a concrete
question; retain a test in CI only when it has recurring value and practical cost.
Avoid brittle tests, redundant lanes and tests that only mirror implementation.

If an essential claim requires human perception, owner-held content, physical
hardware, inaccessible CI or another external capability, state exactly what
automated evidence exists, the remaining limitation and the smallest useful
human action. Never mark an unobserved result passed or silently waive an item.
Do not substitute repeated confirmation for unresolved evidence. Record the
outcome and reusable lesson in phase verification/summary and project lessons,
so later sessions use it without repeating the investigation.

- Establish one canonical local check aligned with required fast CI. Add tests
  at useful seams: component, deterministic headless guest, public API,
  installed/relocated package and host integration as those boundaries exist.
- Use fresh isolated state, named profiles, fixed logical input at guest-time
  boundaries, bounded execution, semantic guest progress and separate machine
  time, video, audio and host-presentation observations.
- Add meaningful negative controls: wrong expected result, missing output,
  malformed input, timeout, guest failure and harness failure. Report missing,
  skipped and unsupported evidence honestly. Hash agreement proves repeatability,
  and differential emulation proves agreement, not original hardware accuracy.
- Admit each fixture with exact source/revision, build recipe/toolchain,
  content digest, boot/profile prerequisites, expected-result source and rights
  for code, assets, generated binaries and redistribution. Do not infer all
  those rights from a repository's top-level license.
- Measure emulator throughput, latency, memory and CI critical path separately.
  Hold correct results constant. After each CI run inspect duplicate builds,
  setup/fetches, unnecessary matrix cells and slow jobs; optimize measured cost
  without losing distinct failure coverage. Avoid speculative caches/dependencies.
- At closeout keep main green, triage PRs, record remaining limits, update roadmap
  and lessons, and target a release of the exact tested artifact when rights,
  license, visibility, qualification and publication authority permit. Software
  versions and GSD milestone labels are distinct.

Before proposing CI/CD and after every run, inspect actual critical-path timing,
duplicate builds/checks, fetch/setup work, matrix coverage and artifact reuse.
Apply low-risk measured savings without losing distinct failure coverage. Keep
the canonical local command aligned with required CI, and test the exact artifact
intended for release. Add caches, concurrency or dependencies only when measured
benefit justifies complexity. When no remote/provider is configured, prepare
locally verifiable workflows and report remote execution as unavailable rather
than provisioning or publishing without authority.

## Material boundaries

License, repository visibility, first publication and release channel remain
open owner decisions. No protected firmware, games, saves or SDK material may
be committed or redistributed without documented permission. Physical hardware,
owner-held files, paid services/budgets, destructive actions and materially new
risk need their own applicable authority. Initial setup does not authorize any
of them, sibling modifications or a new milestone's execution. Continue useful
local work within scope while a separate publication/qualification gate is open.

## CMake regression routing

For this C core, `workflow.test_command` in config.json names the canonical normal
and sanitizer commands. Use it for regression gates; the installed generic language
sniffer otherwise falls back to a successful no-op for an unrecognized CMake project.
Run the meaningful bounded canonical gate, preserve its inventories, and record any
real failure before continuing. The command field is the routing source of truth.
