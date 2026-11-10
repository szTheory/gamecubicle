---
phase: 08-reliable-compiled-execution-and-state-boundaries
verified: 2026-11-10T19:35:11Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - .github/workflows/check.yml
  - .planning/milestones/v0.3-phases/08-reliable-compiled-execution-and-state-boundaries/08-01-PLAN.md
  - .planning/milestones/v0.3-phases/08-reliable-compiled-execution-and-state-boundaries/08-01-SUMMARY.md
  - CMakeLists.txt
  - README.md
  - build-sanitizers/CMakeFiles/compiled_api.dir/link.txt
  - build-sanitizers/check-report.json
  - build-sanitizers/compile_commands.json
  - build-sanitizers/ctest-results.xml
  - build/check-report.json
  - build/compiled-rebuild-proof.json
  - build/ctest-results.xml
  - build/package-proof.json
  - build/producer-evidence.json
  - consumer/main.c
  - docs/homebrew-profile.md
  - docs/qualification.md
  - fixtures/compiled/admission.json
  - fixtures/compiled/callee.c
  - fixtures/compiled/caller.c
  - fixtures/compiled/fixture.elf
  - fixtures/compiled/link.ld
  - fixtures/compiled/oracle.json
  - fixtures/compiled/recipe.json
  - fixtures/compiled/start.s
  - fixtures/original-sum.json
  - include/gamecubicle/gamecubicle.h
  - src/machine.c
  - tests/compiled_api.c
  - tests/compiled_controls.py
  - tools/build_compiled.py
  - tools/check.py
  - tools/package_check.py
covered_digest: "v4:sha256:1b83de42259a8324226587861f51dc4d5fdcaf5d87e636d596c1e750ee93c3c0"
behavior_unverified: 0
overrides_applied: 0
decision_coverage:
  honored: 5
  total: 5
  not_honored: []
---

# Phase 8: Reliable Compiled Execution and State Boundaries — Verification

**Phase Goal:** An embedder can rely on the compiled route's new architectural state, whole-instruction fault behavior, reset and refusal guarantees under independently checked execution.
**Verified:** 2026-11-10T19:35:11Z
**Status:** passed
**Re-verification:** No

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | Independent branch/LR/stack results retire whole instructions and preserve faulting destinations and PC. | ✓ VERIFIED | `compiled_branch_edges`, `compiled_lr_fetch_sequence`, `compiled_stwu_boundaries`, and `compiled_fault_atomicity` assert literal PCs, LR, retirement, and complete state. |
| 2 | Partial and terminal compiled execution reset to identical owned ELF startup after caller bytes are destroyed, then repeat result 29. | ✓ VERIFIED | `compiled_partial_reset` and `compiled_terminal_reset` compare all mapped RAM and exposed registers/LR before and after repeated resets; both destroy caller storage. |
| 3 | Refused loads, invalid APIs, faults, and unsupported forms preserve live/output/future-reset state; profiles and instances remain isolated. | ✓ VERIFIED | Full-state comparisons, sticky checks, post-refusal continuation, future-reset comparisons, and interleaved compiled/synthetic machines pass. |
| 4 | Normal and actual ASan/UBSan gates enforce exact inventories and current admitted bytes without a producer replay. | ✓ VERIFIED | Current receipts report 17 compiled cases, 10 controls, six CTest entries, zero guest producer calls; package proof has two consumers. Current source/artifact hashes match. |
| 5 | Wrong-result, short-budget, missing/stale evidence controls fail specifically and clear seeded success receipts. | ✓ VERIFIED | `tools/check.py` executes exact semantic markers and isolated package stale/missing probes; `compiled_controls` rejects omitted/historical reports. |

**Score:** 5/5 truths verified; all four planned requirements are covered.

### Required Artifacts

| Artifact | Expected | Status | Evidence |
|---|---|---|---|
| `tests/compiled_api.c` | Seventeen native architectural and state cases | ✓ VERIFIED | Substantive full-RAM/register snapshot helpers; compiled into and executed by `compiled_api` in both modes. |
| `tests/compiled_controls.py` | Exact report rejection controls | ✓ VERIFIED | Wired to the `compiled_controls` CTest entry; canonical report records all 10 controls. |
| `tools/build_compiled.py` | Exact compiled case inventory and report validator | ✓ VERIFIED | `NATIVE_REQUIRED` has 17 unique names; CMake/check paths use its validator; admission binds its current hash. |

### Key Link Verification

| From | To | Via | Status | Details |
|---|---|---|---|---|
| `tests/compiled_api.c` | `tools/build_compiled.py` | Native JSON case names and validator | ✓ WIRED | All 17 emitted cases are exact-set validated and require positive checks. |
| `tools/check.py` | `tools/package_check.py` | Current-source/artifact/JUnit receipts | ✓ WIRED | Canonical normal check builds evidence, runs package proof, and probes stale/missing inputs. |

### Data-Flow Trace (Level 4)

| Artifact | Data variable | Source | Produces real data | Status |
|---|---|---|---|---|
| `compiled_api` | `compiled_fixture` | Exact admitted `fixtures/compiled/fixture.elf` copied by `build_compiled.py` | Yes — pinned 796-byte ELF, SHA-256 `0007a716e9a126c116d30835f262d93c4c2f4886f324dfe483d97b4cc40e53a1` | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|---|---|---|---|
| Native compiled boundaries | `ctest --test-dir build -R '^compiled_api$' --output-on-failure --no-tests=error` | 1/1 passed | ✓ PASS |
| Instrumented compiled boundaries | `ctest --test-dir build-sanitizers -R '^compiled_api$' --output-on-failure --no-tests=error` | 1/1 passed; ASan/UBSan present at compile and link | ✓ PASS |

### Probe Execution

No phase-declared or conventional `scripts/*/tests/probe-*.sh` probe was present; the canonical CTest and package controls provide this phase's runnable evidence.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|---|---|---|---|---|
| CPU-02 | 08-01 | Independent instruction/branch/link/stack results and whole-instruction fault preservation | ✓ SATISFIED | Literal vectors, 17-case report, current normal and sanitizer runs. |
| STATE-01 | 08-01 | Reset identical owned startup after partial/terminal work and input destruction | ✓ SATISFIED | Full 24 MiB startup comparisons and repeated result 29. |
| STATE-02 | 08-01 | Refused operations preserve live/output/reset state and isolate instances/profiles | ✓ SATISFIED | Partial/terminal refusal, continuation/sticky checks, full state, synthetic isolation. |
| EVIDENCE-01 | 08-01 | Exact inventories, actual sanitizers, and specific stale/missing controls | ✓ SATISFIED | Fresh receipts, source/artifact hash audit, 10 controls, six CTest cases, two package consumers. |

No Phase 8 requirement is orphaned from the plan.

### Decision Coverage

The GSD decision-coverage check honored all five trackable decisions in `08-CONTEXT.md` (`honored: 5`, `total: 5`); it is non-blocking.

### Anti-Patterns Found

None. Changed implementation files contain no unresolved debt markers or stub implementations.

### Gaps Summary

No gaps. The normal and actual ASan/UBSan gates pass against the current test sources and exact admitted ELF. Installed compiled-positive adoption remains the explicitly scoped Phase 9 work.

---

_Verified: 2026-11-10T19:35:11Z_  
_Verifier: gsd-verifier_

## Phase 9 Final Regression Refresh — 2026-11-10

- Rechecked the original five Phase 8 truths against current source and receipts. Normal and actual ASan/UBSan inventories pass all six CTest entries, including all 17 compiled native cases and 10 offline controls; both reports record zero guest-producer calls.
- Current normal producer evidence matches all 38 source and 17 artifact hashes. The current package receipt validates 26 evidence names, three fixture products and exactly two consumer builds. Sanitizer compile and link commands contain ASan/UBSan instrumentation.
- No Phase 9 changes touched the core, public header, compiled guest source/startup/linker, recipe, oracle or 796-byte product. The legacy admission change is limited to the current `tools/check.py` identity; its admitted bytes and expected result remain unchanged. The historical producer replay receipt still matches the admitted archive/product identities; it was not repeated.
- Phase 9 adds installed-consumer and package-level evidence without changing the Phase 8 state/fault/reset claims or expanding hardware/compatibility claims.

## Archival path relocation

All35 phase artifact byte identities were checked immediately before/after SDK archival.
Only covered path prefixes and the CLI-derived digest were relocated after that exact
comparison; covered source/build/plan/summary bytes did not change. No behavior verdict
was waived or repeated by this path-only maintenance. See v0.3-ARCHIVE-VERIFICATION.json.
