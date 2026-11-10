---
phase: 01-original-guest-through-the-native-api
verified: 2026-11-10T06:36:33Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - .planning/milestones/v0.1-phases/01-original-guest-through-the-native-api/01-01-PLAN.md
  - .planning/milestones/v0.1-phases/01-original-guest-through-the-native-api/01-01-SUMMARY.md
  - CMakeLists.txt
  - README.md
  - docs/libfuturo-fit.md
  - docs/synthetic-profile.md
  - fixtures/original-sum.json
  - include/gamecubicle/gamecubicle.h
  - src/machine.c
  - tests/harness_controls.py
  - tests/native_api.c
  - tools/check.py
covered_digest: "v4:sha256:568ba6b432e0fb3a31dde26b71e9a395f97be853ed4f41047e5d1f0723fb1c41"
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: passed
  previous_score: 5/5
  gaps_closed: []
  gaps_remaining: []
  regressions: []
decision_coverage:
  honored: 0
  total: 0
  not_honored: []
human_verification: []
---

# Phase 1: Original guest through the native API — Verification Report

**Phase Goal:** As a C developer, I want to reproduce and run the original synthetic guest through the native API, so that I can inspect independently expected results and understand the route’s limits.
**Verified:** 2026-11-10T06:36:33Z
**Status:** passed
**Re-verification:** Yes — final-source recheck

## User Flow Coverage

| Step | Expected | Evidence | Status |
|------|----------|----------|--------|
| Reproduce | Literal words generate admitted big-endian bytes and digests. | Current read-only generation/provenance checks passed against tools/check.py and the fixture admission. | ✓ |
| Run and inspect | Public C calls observe guest mailbox/registers and unsupported guest location. | Current Release run passed the named native cases, including exact 15/15 mailbox, register/CR values, PC 0x10034, 28 instructions and unsupported PC 0x10000. | ✓ |
| Understand limits | Docs separate the synthetic subset from retail boot and unqualified hardware/API claims. | Profile, fit assessment and README state the limits. | ✓ |
| Outcome | Independent semantic results and route limits are reviewable. | Tests compare running output with the fixed independent arithmetic/path result and docs explain scope. | ✓ |

## Goal Achievement

| # | Observable truth | Status | Evidence |
|---|------------------|--------|----------|
| 1 | Original bytes, versioned initial state/subset, digests, tools, rights and independent result ancestry are identifiable. | ✓ VERIFIED | Admission/provenance checks passed; profile and fixture state exact fields and limits. |
| 2 | Public C execution, big-endian memory, inspection and unsupported-location reporting work. | ✓ VERIFIED | original_sum, unsupported_first, inspection_edges, arithmetic_branch_edges and memory_fault_edges passed. |
| 3 | Strict C17, lifecycle/content rules and active optimized canonical checks are established without host services in guest execution. | ✓ VERIFIED | Canonical runner verified C17, NDEBUG, exact nonempty named inventory and wrong-result rejection; core has no host service calls. |
| 4 | Work outcomes report exact retired-instruction progress, defined zero/excessive bounds and repeat/split determinism. | ✓ VERIFIED | budget_edges, split_repeatability and fault cases passed; docs define instructions, not cycles. |
| 5 | LibFuturo fit covers requested machine boundaries and leaves adoption/shared edits unqualified. | ✓ VERIFIED | Current fit matrix and qualification gate cover ownership, work, controls, A/V, firmware, disc and media/state. |

**Score:** 5/5 truths verified (0 behavior-unverified)

### Required Artifacts and Links

Plan artifact query passed 7/7; the public header, machine, native test, generator, admission fixture, profile and fit report are substantive and wired. All three plan key links were verified: native test to public header, runner to CMake/CTest, and fixture admission to check.py.

| Data flow | Evidence | Status |
|-----------|----------|--------|
| Literal words → generated fixture | Explicit big-endian serialization and read-only digest check | ✓ FLOWING |
| Executed guest → inspector | Owned RAM/register/progress returned by public copy APIs | ✓ FLOWING |
| Independent expectations → test | Fixed arithmetic/path values compared with API output | ✓ FLOWING |

### Behavioral Spot-Check

| Command | Result |
|---------|--------|
| python3 tools/check.py --build-dir build | Exit 0; 12 native cases, 10 host controls, NDEBUG, provenance and false-pass controls passed. |

### Probe Execution

No executable probe is declared; 01-EDGE-PROBE.json is a planning inventory and its edge dispositions are documented. No runnable probe-*.sh exists.

### Requirements Coverage

| Requirement | Status | Evidence |
|-------------|--------|----------|
| GUEST-01 | ✓ SATISFIED | Versioned state and subset. |
| GUEST-02 | ✓ SATISFIED | Reproducible bytes, digests, rights and independent oracle. |
| GUEST-03 | ✓ SATISFIED | Integer, branch and memory value assertions. |
| GUEST-04 | ✓ SATISFIED | Unsupported status and guest PC. |
| CORE-01 | ✓ SATISFIED | Copied image, lifecycle/reset checks, host-free core. |
| CORE-02 | ✓ SATISFIED | Finite work and exact completion/budget/fault progress. |
| CORE-03 | ✓ SATISFIED | State-preserving inspection. |
| CORE-04 | ✓ SATISFIED | Repeat/split full-state equality; units explicitly instructions. |
| PKG-03 | ✓ SATISFIED | C17 checked; local tool/host separated from unqualified coverage. |
| FIT-01 | ✓ SATISFIED | Required fit matrix, adoption unqualified. |
| TEST-01 | ✓ SATISFIED | Named inventory, optimized checks and rejection controls. |

All 11 Phase 1 IDs are covered; the cross-phase mapping audit found 22/22 v1 IDs exactly once, with no duplicates or orphans.

### Test Quality, Anti-Patterns and Human Verification

Native tests use active value and multi-step assertions with independent expected arithmetic. No disabled requirement tests, circular expected-result generation, unresolved debt markers or empty implementation were found.

N/A — headless native API scope is verified automatically. Hardware, games and external content are outside this phase.

### Decision Coverage

No trackable decisions in CONTEXT.md (0/0; non-blocking).

### Gaps Summary

No Phase 1 truth or requirement failed against final source. The phase qualifies only the synthetic integer route, not hardware boot, cycle accuracy, devices, games or external adoption.

---

_Verified: 2026-11-10T06:36:33Z_
_Verifier: the agent (gsd-verifier)_

## Archive relocation check

All covered input bytes were compared by SHA-256 with the saved pre-archive
identities and are unchanged. Only phase artifact paths moved to the milestone
archive. The CLI fingerprint above uses those relocated paths; no behavior verdict
was inferred from a digest refresh. Pre-archive digest: "v4:sha256:eefd16b67b78da4ed376eded9f041b3cb388662282da9448c0e14f0e4050a83e".
