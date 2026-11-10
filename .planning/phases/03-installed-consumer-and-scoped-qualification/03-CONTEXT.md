# Phase 3: Installed consumer and scoped qualification - Context

**Gathered:** 2026-11-10
**Status:** Ready for planning

<domain>
## Phase Boundary
Prove an independent C caller against installed and relocated public artifacts,
preserve exact package-prefix identity, prepare locally verifiable lean CI and
produce an honest milestone capability/evidence report. No new guest behavior,
hardware, host matrix, remote or publication is selected.
</domain>

<decisions>
## Implementation Decisions
- Export the existing static C17 target and public header as a relocatable CMake
  config package. Preserve the native contract; do not add runtime dependencies.
- Build a standalone consumer from a copied two-file source project in a fresh
  temporary directory outside producer source/build trees. It uses only the
  installed header/target plus original application-provided guest bytes, checks
  exact semantics and fails if package/library/header paths escape the chosen prefix.
- Install the already tested normal artifact, run a consumer, move the prefix,
  remove the old location and build/run the consumer afresh. Verify library hash
  identity and exported metadata has no producer source/build or old-prefix paths.
- Put a conflicting package in ambient search and prove explicit selected-prefix
  discovery wins. Deliberately select the wrong package and require a specific
  prefix-identity rejection; arbitrary configure failures are not valid controls.
- Add the normal package proof to the canonical workflow without rebuilding the
  producer redundantly. Instrumented development checks retain their separate
  native coverage; they do not need a second installed-package claim. Refuse
  installation of sanitizer-only development artifacts explicitly if appropriate.
- Record local configure/build/test/package and total timing, then inspect actual
  duplicate work. Keep one flat CI job and two distinct normal/instrumented commands;
  no speculative caches, extra matrices, artifact upload or package installation.
- No remote exists. Prepare GitHub Actions using current official syntax, a pinned
  official checkout action and preinstalled Ubuntu tools; validate with existing
  local actionlint. Hosted runs/timing remain unavailable, not passed or waived.
- All required local work/reviews/fixes are authorized. License, visibility,
  publication and the next milestone remain owner choices after this milestone.
</decisions>

<code_context>
## Existing Code Insights
- CMake target GameCubicle::gamecubicle already has separate build/install include
  interfaces and a static core. Add target exports/config and header installation.
- tools/check.py already builds once and checks strict native/host-control evidence.
  Extend orchestration to a separate stdlib package proof helper; explicit reviewed
  source-digest re-admission remains separate from verification.
- The independent consumer must not include generated fixture headers or private
  core helpers. Original caller-supplied instruction words are application input.
- Current normal and ASan/UBSan checks pass with twelve native cases and ten host
  controls. Preserve both while checking the same normal installed artifact.
</code_context>

<canonical_refs>
## Canonical References
- AGENTS.md, .planning/AUTONOMY.md, .planning/PROJECT.md, .planning/ROADMAP.md,
  .planning/REQUIREMENTS.md — authority, selected scope and requirements.
- include/gamecubicle/gamecubicle.h, docs/synthetic-profile.md — current native contract.
- Phase 1/2 CONTEXT, SUMMARY and VERIFICATION files — carried decisions and actual evidence.
- docs/libfuturo-fit.md — assessment remains unqualified, no external adoption.
</canonical_refs>

<specifics>
An installed/relocated consumer is the adopter proof. It does not qualify hardware
or LibFuturo. CI must use the same canonical commands and report the absence of
hosted execution plainly. No human UAT is needed for these automated seams.
</specifics>

<deferred>
Actual hosted CI, other hosts/compiler floors, publication/license and the next
homebrew or device milestone are outside selected authority/evidence.
</deferred>
