---
phase: 03-installed-consumer-and-scoped-qualification
verified: 2026-11-10T06:36:33Z
status: passed
score: 4/4 must-haves verified
covered_files:
  - .github/workflows/check.yml
  - .planning/milestones/v0.1-phases/03-installed-consumer-and-scoped-qualification/03-01-PLAN.md
  - .planning/milestones/v0.1-phases/03-installed-consumer-and-scoped-qualification/03-01-SUMMARY.md
  - CMakeLists.txt
  - README.md
  - cmake/GameCubicleConfig.cmake.in
  - consumer/CMakeLists.txt
  - consumer/main.c
  - docs/qualification.md
  - docs/synthetic-profile.md
  - fixtures/original-sum.json
  - tools/check.py
  - tools/package_check.py
covered_digest: "v4:sha256:7089712b06466a993228a716bd069b2d85a1e512721e656844834b6a2b22464a"
behavior_unverified: 0
overrides_applied: 0
decision_coverage:
  honored: 0
  total: 0
  not_honored: []
human_verification: []
---

# Phase 3: Installed consumer and scoped qualification — Verification Report

**Phase Goal:** As a C developer, I want to discover, link and run the installed diagnostic after relocation, so that I can trust its package boundary and scoped evidence.
**Verified:** 2026-11-10T06:36:33Z
**Status:** passed
**Re-verification:** No — initial verification

## User Flow Coverage

| Step | Expected | Evidence | Status |
|------|----------|----------|--------|
| Discover and run | An independent C project finds the installed public target and runs the diagnostic. | Current normal canonical command built and ran the copied consumer using the installed target/header; expected guest output matched. | ✓ |
| Relocate | A fresh consumer still works after moving the prefix and removing the old path. | Relocation, archive/header identity, producer-path exclusion, ambient conflict and specific wrong-prefix refusal passed. | ✓ |
| Review evidence | Local CI commands, costs and limitations are clear. | Public qualification report includes reproduction, evidence, measured local stages, public citations and unqualified boundaries. | ✓ |
| Outcome | Package boundary and scoped evidence are trustworthy for this diagnostic. | Both canonical lanes and actionlint passed; hosted and hardware qualification remain explicitly unavailable. | ✓ |

## Goal Achievement

| # | Observable truth | Status | Evidence |
|---|------------------|--------|----------|
| 1 | An independent C caller discovers and executes the installed diagnostic with public artifacts only. | ✓ VERIFIED | Consumer uses installed find_package target and public header; its output confirmed synthetic profile, 28 instructions and mailbox 15/15. |
| 2 | The same consumer works after relocation with source/build lookup excluded and actual package/header/archive identity checked. | ✓ VERIFIED | Two fresh consumer builds passed after the old prefix was removed; real compiled header and imported archive paths/hashes matched the selected prefix/artifacts. |
| 3 | Local CI commands align with the canonical check; hosted status and duplicate work are reported honestly. | ✓ VERIFIED | Both workflow commands passed locally and actionlint passed. Receipts show one producer invocation, two consumer builds, no extra producer build, and hosted_ci unavailable. |
| 4 | A self-contained public report distinguishes synthetic/package results from unavailable hardware, boot and game evidence and labels future candidates unselected. | ✓ VERIFIED | docs/qualification.md and linked profile/report sections match source and receipts, contain public citations, and expose no private workspace locator. |

**Score:** 4/4 truths verified (0 behavior-unverified)

### Required Artifacts and Links

Plan artifact query passed 5/5; all declared artifacts are substantive and wired.

| Artifact/link | Status | Evidence |
|---------------|--------|----------|
| Relocatable config and exported target | ✓ VERIFIED | Installed package config loads exported GameCubicle target. |
| Independent consumer | ✓ VERIFIED | Original guest words, always-on value checks, public API only. |
| Package proof helper | ✓ VERIFIED | Bounded subprocesses, isolated owned temp tree, seven exact evidence items. |
| Workflow | ✓ VERIFIED | Single Ubuntu job, pinned checkout, read-only permission and verified canonical commands. |
| Qualification report | ✓ VERIFIED | Self-contained evidence, limits, costs and public sources. |
| Consumer → package target | WIRED | Expected-prefix CMake checks passed on initial and relocated builds. |
| Canonical runner → package helper | WIRED | Normal run invokes helper after fresh producer/test evidence; sanitizer run verifies install refusal. |
| Workflow → canonical runner | WIRED | Both normal and ASan/UBSan commands executed locally; actionlint passed. |

### Data-Flow Trace

| Artifact | Data source | Status |
|----------|-------------|--------|
| Installed consumer | Independent literal guest bytes → public machine calls → checked register/RAM output | ✓ FLOWING |
| Package proof | Imported config, compiled header dependency and archive bytes | ✓ FLOWING |
| Public report | Current implementation, canonical receipts and public source links | ✓ FLOWING |

### Behavioral Spot-Checks

| Command | Result | Status |
|---------|--------|--------|
| python3 tools/check.py --build-dir build | Exit 0; 12 native cases, 10 host controls and all seven installed/relocated evidence items passed. Receipt: 2.881 s total, 2.025 s package stage, one producer invocation and two consumer builds. | ✓ PASS |
| python3 tools/check.py --build-dir build-sanitizers --sanitizers | Exit 0; 12 native cases and 10 host controls passed with actual ASan/UBSan compile, link and execution. Sanitizer install was specifically refused. | ✓ PASS |
| actionlint .github/workflows/check.yml | Exit 0. No hosted run was configured or claimed. | ✓ PASS |

### Package Evidence Freshness

The current producer receipt covers 11 source digests and 7 artifact digests, including CMake cache/compile configuration, test sources/report/executable, generated fixture and archive. The canonical runner tests changed source/header/archive/report/executable digests and missing/malformed receipt rejection. The helper deletes a previous package pass receipt before cache/evidence validation and recomputes exact receipt equality.

In an isolated copied tree, an actual source edit without rebuilding failed with “producer evidence missing or stale.” A planted old pass receipt plus an early missing-cache error also failed and left no pass receipt. No working source was mutated. The successful package receipt reports seven evidence items, two consumer builds and zero producer rebuilds. These local digests detect stale evidence; they are not authenticated attestation.

### Probe Execution

No executable probe is declared. The four 03-EDGE-PROBE.json rows are planning dispositions with current automated evidence; no runnable probe-*.sh is present.

### Requirements Coverage

| Requirement | Status | Evidence |
|-------------|--------|----------|
| PKG-01 | ✓ SATISFIED | Independent installed consumer ran expected semantics. |
| PKG-02 | ✓ SATISFIED | Relocation, old-prefix absence and package/header/archive identity checks passed. |
| TEST-04 | ✓ SATISFIED | Both canonical commands and local workflow lint passed; costs/build counts recorded; hosted run unavailable. |
| DOC-01 | ✓ SATISFIED | Public evidence report is self-contained, cited and source-checked. |

Across the three phase plans, all 22 v1 requirement IDs map exactly once with no duplicates or orphans.

### Test Quality and Anti-Patterns

The consumer checks independent expected values and package identity checks actual imported artifacts/dependencies. No disabled or circular requirement tests, unresolved debt markers or user-visible stubs were found. Historical review finding WR-01 is fixed and verified above.

### Human Verification Required

N/A — in-scope acceptance criteria are automated for this headless package phase. Real hardware, firmware, games, LibFuturo adoption and hosted execution were not available or in scope; no UAT is required.

### Decision Coverage

No trackable decisions in CONTEXT.md (0/0; non-blocking).

### Gaps Summary

No Phase 3 truth or requirement failed. Installed/relocated package behavior, local CI commands and public evidence limits are verified. Hardware/game qualification, hosted runs, license, publication and next-milestone selection remain separate.

---

_Verified: 2026-11-10T06:36:33Z_
_Verifier: the agent (gsd-verifier)_

## Archive relocation check

All covered input bytes were compared by SHA-256 with the saved pre-archive
identities and are unchanged. Only phase artifact paths moved to the milestone
archive. The CLI fingerprint above uses those relocated paths; no behavior verdict
was inferred from a digest refresh. Pre-archive digest: "v4:sha256:f7b62e291730e963d219abeb5393d67ea21ad794a573a6c6ce4bcd1a92ef9402".
