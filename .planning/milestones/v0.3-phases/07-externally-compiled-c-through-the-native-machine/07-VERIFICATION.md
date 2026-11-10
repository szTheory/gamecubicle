---
phase: 07-externally-compiled-c-through-the-native-machine
verified: 2026-11-10T19:40:46Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - .github/workflows/check.yml
  - .planning/milestones/v0.3-phases/07-externally-compiled-c-through-the-native-machine/07-01-PLAN.md
  - .planning/milestones/v0.3-phases/07-externally-compiled-c-through-the-native-machine/07-01-SUMMARY.md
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
covered_digest: "v4:sha256:2ae33a16e47e4c7eacff5dd482b930a4ece020a7be09b47872ffe302dfac17cf"
behavior_unverified: 0
overrides_applied: 0
decision_coverage:
  honored: 6
  total: 6
  not_honored: []
---

# Phase 7: Externally compiled C through the native machine — Verification Report

**Phase Goal:** A developer can reproduce one admitted original compiler-built ELF and an embedder can execute its meaningful compiled C path through the existing native homebrew route.
**Verified:** 2026-11-10T19:08:06Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

| # | Observable truth | Status | Evidence |
|---|---|---|---|
| 1 | Explicit pinned-producer rebuild reproduces the exact admitted ELF and cannot rewrite admission; offline checks do not acquire or execute the guest compiler. | ✓ VERIFIED | `build/compiled-rebuild-proof.json` records the pinned archive and product digests, byte-match success and 10.433s. The review fix only changed generation/enrollment, not `rebuild()` or the recipe. Current normal and ASan/UBSan reports each record zero guest-producer invocations. |
| 2 | Source, startup, linker, recipe, tool/archive/product identities, linked symbols/runtime forms, rights and independent oracle ancestry are inspectable and drift is refused. | ✓ VERIFIED | Current `admission.json` binds source and tool hashes, pinned archive/compiler identities, exact 796-byte ELF inventory, rights and oracle. Fresh CTest reports execute all 10 offline controls, including schema, duplicate-key, product, inventory, rights/oracle and invalid-rebuild mutations. |
| 3 | The native homebrew API runs the real admitted ELF with volatile runtime input and produces the independent mailbox result within a fixed budget. | ✓ VERIFIED | `compiled_api` executes the exact admitted product: input 6 produces 29 at mailbox `0x80004004` on retirement 25; caller-owned input 17 produces 40. The wrong-result and 24-step short-budget controls require their exact failure markers. |
| 4 | Guest startup creates an aligned, nonoverlapping stack; compiled caller/callee frames, LR save/return and post-call work reach an ordinary bounded idle loop. | ✓ VERIFIED | Linked symbols and words show caller at `0x80003118`, callee at `0x8000314c`, nested `bl` at `0x80003134`, and idle at `0x80003114`. Tests assert saved backchains, local values, LR linkage, restored SP, retirement 25 and stable idle PC. |
| 5 | Only the measured added PPC750 forms execute in homebrew while the public register ABI, synthetic behavior/refusals and capability value 7 remain intact. | ✓ VERIFIED | `machine.c` gates linked `b`, canonical `blr`, SPR8 `mflr`/`mtlr`, and `stwu` to homebrew. Compiled vectors cover positives, malformed forms, update/fault ordering and synthetic refusal; ABI offsets and capability 7 are asserted, with the pre-existing native/homebrew suites passing. |

**Score:** 5/5 truths verified (0 present, behavior-unverified)

## Required Artifacts

| Artifact | Expected | Status | Details |
|---|---|---|---|
| `fixtures/compiled/fixture.elf` | Exact admitted external ELF32 BE PPC product | ✓ VERIFIED | 796 bytes; SHA-256 `0007a716e9a126c116d30835f262d93c4c2f4886f324dfe483d97b4cc40e53a1`; current generated copy matches. |
| `tools/build_compiled.py` | Offline checks and explicit verified rebuild | ✓ VERIFIED | Strict admission comparison, exact byte generation, explicitly supplied archive for rebuild, and no admission-writing mode. |
| `fixtures/compiled/admission.json` | Closed producer/product/provenance/rights inventory | ✓ VERIFIED | Current script/source/archive/compiler/product hashes and exact linked symbol/runtime inventory match. |
| `fixtures/compiled/oracle.json` | Independent literal semantic/startup/stack expectations | ✓ VERIFIED | Source-level `(x+5)+7+11` cases 6→29 and 17→40 plus entry, idle, mailbox, retirement and reserved stack. |
| `tests/compiled_api.c` | Native path and independent hand-word instruction evidence | ✓ VERIFIED | Eight named nonempty cases exercise compiled execution, stack/LR forms, refusal/compatibility and basic reset. |
| `tests/compiled_controls.py` | Bounded offline provenance/report controls | ✓ VERIFIED | Ten exact named controls; mutations use isolated fixture copies and verify refusals without running a producer. |

## Key Link Verification

The structural key-link query recognized 1/5 because four links cross build products, ELF symbols, or independently repeated literals rather than naming the target file in source. I traced each through the actual build and executed product:

| From | To | Via | Status | Details |
|---|---|---|---|---|
| `fixtures/compiled/caller.c` | `fixtures/compiled/callee.c` | Compiler-generated non-tail call with volatile runtime value | ✓ WIRED | `compiled_caller` calls the external `compiled_callee`; the admitted text word at `0x80003134` branches to symbol address `0x8000314c`, and the runtime frame/result assertions pass. |
| `tools/build_compiled.py` | `fixtures/compiled/admission.json` | Closed schema and exact identity validation | ✓ WIRED | `validate()` parses the manifest strictly and compares it to the computed expected object before generation/check/rebuild. |
| `fixtures/compiled/fixture.elf` | `src/machine.c` | Existing ELF homebrew loader and bounded execution | ✓ WIRED | CMake generates the test header from validated admitted bytes; `compiled_api` passes those bytes to `gc_create_homebrew(GC_CONTENT_ELF, ...)` and advances the machine. |
| `tests/compiled_api.c` | `fixtures/compiled/oracle.json` | Independent literal semantic expectations | ✓ WIRED | The test independently asserts the same literal input/result, entry, idle, mailbox and retirement values; it does not derive its oracle from producer output or emulator behavior. |
| `tools/check.py` | `tools/package_check.py` | Current reports/inputs before installed package proof | ✓ WIRED | Normal canonical check creates current source/artifact/report evidence, runs package freshness controls, then invokes the package checker. |

## Data-Flow Trace (Level 4)

| Artifact | Data variable | Source | Produces real data | Status |
|---|---|---|---|---|
| `compiled_api` | Guest RAM and mailbox | Exact admitted ELF copied into the existing ELF load plan, then executed by the native decoder | Yes — mailbox values 29 and 40 are read from guest RAM after the run | ✓ FLOWING |
| Installed package proof | Consumer-visible results | Existing caller-owned DOL/assembly-ELF fixtures through installed, then relocated, archive/header | Yes — independent consumer output and fixture identity checks | ✓ FLOWING; compiled installed execution is Phase 9 |

## Behavioral Spot-Checks

| Behavior | Command/evidence | Result | Status |
|---|---|---|---|
| Canonical normal proof, six exact tests, compiled 8-case and offline 10-case inventories | `python3 tools/check.py --build-dir build`; current `build/check-report.json` and `build/ctest-results.xml` | Passed; no guest producer; normal package proof retains exactly two consumer builds | ✓ PASS |
| Actual ASan/UBSan proof and new-target instrumentation | `python3 tools/check.py --build-dir build-sanitizers --sanitizers`; current sanitizer check report | Passed; six exact tests and both compiled inventories; sanitizer artifacts refused installation | ✓ PASS |
| First enrollment from pre-Phase-7 configured build | `build/upgrade-proof.json` | Passed from baseline `237c216`; 8 compiled cases and 2 consumer builds | ✓ PASS |
| Explicit producer byte replay | `build/compiled-rebuild-proof.json` | Passed; pinned archive hash and exact product hash; admission unchanged | ✓ PASS |

The rebuild receipt predates the review-only generation/enrollment fix; the reviewed diff leaves `rebuild()` and its recipe unchanged. The current admission and both current canonical runs bind the final tool script identity.

## Probe Execution

No phase probe was declared and no `probe-*.sh` script was found in the repository.

## Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|---|---|---|---|---|
| PRODUCER-01 | 07-01 | Explicit pinned external rebuild byte-matches admitted ELF without rewriting admission | ✓ SATISFIED | Explicit rebuild receipt plus read-only canonical modes with zero producer invocations. |
| PRODUCER-02 | 07-01 | Strict, inspectable source/tool/product/symbol/runtime/rights/oracle provenance | ✓ SATISFIED | Current admission and 10 negative controls. |
| COMPILED-01 | 07-01 | Real external ELF executes runtime input and returns literal independent result | ✓ SATISFIED | `compiled_semantics`, `compiled_runtime_input`, wrong-result and short-budget controls. |
| COMPILED-02 | 07-01 | Aligned stack and compiled C caller/callee return/post-call path | ✓ SATISFIED | `compiled_call_stack`, pinned symbol/word inventory, stack and LR assertions. |
| CPU-01 | 07-01 | Minimal measured forms work only in homebrew; synthetic contract preserved | ✓ SATISFIED | LR/stack/invalid-form/profile vectors and existing six-test canonical gate. |

All roadmap Phase 7 requirements are represented in the plan; no orphaned Phase 7 requirement was found. Phase 8 and 9 requirements remain assigned to those later phases, not missing Phase 7 work.

## Anti-Patterns and Test Quality

No unresolved debt markers, implementation placeholders, empty-result stubs, or disabled tests were found in the phase files. Compiled expectations are literal/value-level assertions; the fixture mutation controls do not generate expected emulator output.

## Decision Coverage

All six trackable decisions D-01 through D-06 are honored in the shipped fixture, native decoder/API, validation controls and current receipts. The plan's predicted pre-change failure differed from observed behavior: the unchanged core refused the earlier linked `bl` at `0x80003108` after two retired startup instructions, and the summary records that observation accurately.

## Human Verification Required

N/A — this foundation/tooling and core behavior is established through automated native, architecture-vector, admission, normal/sanitizer and package checks. Hardware accuracy, general EABI/libogc compatibility and broader compiler output are outside Phase 7 claims.

## Gaps Summary

None. Phase 7’s five success criteria and five assigned requirements are verified. Phase 8’s expanded state/fault/reset combinations, Phase 9 compiled installed adoption, hosted CI, physical hardware, general EABI/libogc and retail boot remain unclaimed.

---

_Verified: 2026-11-10T19:08:06Z_
_Verifier: gsd-verifier_

## Phase 8 Regression Refresh — 2026-11-10

- Rechecked the original five Phase 7 truths against current sources, receipts, and unchanged inputs; all remain verified.
- The Phase 7 core, public header, guest sources, linker script, recipe, oracle, and 796-byte ELF are unchanged from Phase 8 entry. The compiled admission changes only `tool_script_sha256`; the legacy sum manifest changes only `tools/check.py`'s identity.
- The historical producer-rebuild receipt remains passed; its archive and product hashes match current admission. The builder diff only expands required native names; no producer replay was repeated.
- Current normal producer evidence matches all 38 source and 17 artifact digests. Normal and ASan/UBSan receipts pass with 17 compiled cases, 10 controls, six JUnit tests, and zero guest producer calls; normal package proof retains two consumers.
- The original eight compiled test bodies are unchanged and pass with positive checks in both reports; the 17-case inventory is their passing superset. Caller-input results remain 6→29 and 17→40.
- Phase 8 code review is clean, its security verdict is secured, and its verification passed. This refresh adds no installed compiled-consumer or hardware claim; installed compiled adoption remains Phase 9.

_Regression refreshed: 2026-11-10T19:40:46Z_

## Phase 9 Final Regression Refresh — 2026-11-10

- Rechecked the original five Phase 7 truths against current source and receipts. The current normal and actual ASan/UBSan inventories pass all six CTest entries, including the exact 17 compiled cases and 10 offline controls; the normal package receipt validates all 26 evidence names, three caller products, two consumer builds and zero guest-producer builds.
- The current normal producer-evidence receipt matches all 38 source and 17 artifact hashes. The 796-byte admitted ELF remains SHA-256 `0007a716e9a126c116d30835f262d93c4c2f4886f324dfe483d97b4cc40e53a1`; the historical producer receipt's archive digest matches current admission and its product digest matches this ELF. No producer replay was repeated.
- No Phase 9 changes touched `src/machine.c`, the public header, compiled guest source/startup/linker, producer recipe, oracle or compiled ELF. `fixtures/original-sum.json` changed only its `tools/check.py` source digest; bytes, binary digest and oracle remain unchanged.
- The Phase 9 installed consumer/package changes and scoped documentation preserve the earlier native claims. This refresh adds no general ABI, hardware, hosted-CI or publication claim.

## Archival path relocation

All35 phase artifact byte identities were checked immediately before/after SDK archival.
Only covered path prefixes and the CLI-derived digest were relocated after that exact
comparison; covered source/build/plan/summary bytes did not change. No behavior verdict
was waived or repeated by this path-only maintenance. See v0.3-ARCHIVE-VERIFICATION.json.
