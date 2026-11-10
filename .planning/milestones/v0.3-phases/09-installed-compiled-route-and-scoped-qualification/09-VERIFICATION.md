---
phase: 09-installed-compiled-route-and-scoped-qualification
verified: 2026-11-10T20:07:59Z
status: passed
score: 4/4 roadmap success criteria verified
covered_files:
  - .github/workflows/check.yml
  - .planning/milestones/v0.3-phases/09-installed-compiled-route-and-scoped-qualification/09-01-PLAN.md
  - .planning/milestones/v0.3-phases/09-installed-compiled-route-and-scoped-qualification/09-01-SUMMARY.md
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
covered_digest: "v4:sha256:ec3db33f31fe00079132b573f0b5d3f8bc3fe2f667f2f26df02f272c41339763"
behavior_unverified: 0
overrides_applied: 0
decision_coverage:
  honored: 5
  total: 5
  not_honored: []
---

# Phase 9: Installed compiled route and scoped qualification — Verification

**Phase Goal:** An independent adopter can execute and reset the exact compiled fixture through installed and relocated packages and understand precisely what that evidence qualifies.
**Verified:** 2026-11-10T20:07:59Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | An independent C consumer checks the exact caller-owned ELF through the installed public header/archive before and after relocation, including result and reset. | ✓ VERIFIED | `consumer/main.c:93-128` reads with the 1024-byte bound, calls `gc_create_homebrew(GC_CONTENT_ELF, ...)`, destroys caller bytes, checks zero GPR/CR/LR and stack, requires literal mailbox 29 at retirement 25, inspects restored SP/LR, then resets twice and repeats. `package_check.py:100-156` checks the copied fixture digest before each route and uses the actual selected header/archive; current receipt records `initial_compiled` and `relocated_compiled`. |
| 2 | Package proof binds current sources, products and reports, and rejects stale/missing/wrong inputs while preserving two consumer builds. | ✓ VERIFIED | Recomputed producer evidence equals all 38 current source and 17 artifact hashes. `check.validate_package_receipt` accepts the exact receipt: 26 required evidence names, 3 fixture product hashes, 2 consumer builds, 0 guest-producer builds. Current canonical report passed; checker code removes seeded receipts on stale/missing controls, and package controls require specific failure markers. |
| 3 | Public instructions distinguish offline identity/semantic checks, explicit producer replay, installed proof and the limits of the exact fixture. | ✓ VERIFIED | `README.md`, `docs/homebrew-profile.md`, and `docs/qualification.md` identify the 796-byte Zig fixture, separate offline check from explicit pinned archive replay, describe installed/relocated `--compiled PATH`, reader caps, rights, and scoped EABI/CRT/libogc/hardware/hosted/publication limits. The profile includes all four native routes and all three homebrew fixtures. |
| 4 | Local closeout records measured cost and residual limits without claiming hosted execution, physical testing or publication. | ✓ VERIFIED | Current normal and actual ASan/UBSan receipts pass with six CTest entries, 17 compiled cases, 10 offline controls and zero guest-producer calls. Normal package evidence has two consumers and zero package producer builds; stage timings are recorded in receipts. `hosted_ci` is `unavailable`; docs and summary keep physical testing, publication and broader compatibility unqualified. `actionlint .github/workflows/check.yml` exited 0. |

**Score:** 4/4 roadmap success criteria verified (0 present, behavior-unverified)

### Required Artifacts

| Artifact | Expected | Status | Details |
|---|---|---|---|
| `consumer/main.c` | Public-API compiled ELF mode and semantic/reset assertions | ✓ VERIFIED | Substantive, compiled into each copied consumer, executed through both selected install prefixes. |
| `tools/package_check.py` | Installed/relocated proof, exact identities, input controls | ✓ VERIFIED | Imported by the canonical checker; runs the two consumers and asserts required outputs and negative markers. |
| `tools/check.py` | Current evidence and strict package receipt/freshness controls | ✓ VERIFIED | Configured canonical entry point; current 38/17 source/artifact evidence matches and package receipt validates. |
| `docs/qualification.md` | Reproducible scoped evidence and cost/limits | ✓ VERIFIED | Linked from README and homebrew profile; current prose separates observed local evidence from unsupported claims. |

### Key Link Verification

| From | To | Via | Status | Details |
|---|---|---|---|---|
| `tools/package_check.py` | `consumer/main.c` | Two consumers built from copied source and run with `--compiled PATH` | ✓ WIRED | Both use installed header/archive; compiled output and fixture identity are asserted before and after relocation. |
| `tools/check.py` | `tools/package_check.py` | Normal canonical package stage after evidence validation | ✓ WIRED | Current normal report is passed and contains all 26 exact package evidence names. |
| `README.md` | `docs/homebrew-profile.md`, `docs/qualification.md` | Public reproduction and qualification links | ✓ WIRED | Both documents are referenced from the public entry point; the profile also links the qualification section. |

### Data-Flow Trace

| Artifact | Data | Source to result | Status |
|---|---|---|---|
| Installed compiled consumer | Caller ELF and mailbox result | Admitted 796-byte product is copied outside producer/build/install trees, hash-checked before each positive run, loaded through the installed archive, then mailbox bytes are read after 25 retired instructions. | ✓ FLOWING — receipt binds the same fixture digest and records initial/relocated runs. |

### Behavioral Spot-Checks

| Behavior | Current evidence | Result |
|---|---|---|
| Normal native and installed/relocated package path | `build/check-report.json`, `build/ctest-results.xml`, `build/package-proof.json` | ✓ PASS — exact six CTest names; package receipt validates 26 evidence items, 3 products, 2 consumers, 0 guest-producer builds. |
| Actual ASan/UBSan native path | Sanitizer report, CTest inventory, compile commands and `compiled_api` link command | ✓ PASS — exact six CTest names, 17 compiled cases, 10 offline controls, 0 guest-producer calls; sanitizer compile and link flags are present. |
| Workflow syntax | `actionlint .github/workflows/check.yml` | ✓ PASS — exit code 0. |

### Test Quality Audit

Requirement-linked controls have no disabled or skipped tests. The compiled native and offline reports require exact inventories and positive checks; consumer controls assert literal output, exit code and stderr markers. Expected result 29 is independent fixture arithmetic, and the valid mutation's expected 30 is independently specified; no output oracle is generated by the implementation under test. No circular expected-value generation or insufficient assertion level found.

### Probe Execution

No phase-declared or repository `probe-*.sh` probe was present. Canonical current receipts and installed consumer controls provide the declared runnable evidence.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|---|---|---|---|---|
| ADOPTER-01 | 09-01 | Exact caller-owned compiled ELF through installed and relocated public C consumers, with runtime result and reset | ✓ SATISFIED | Both compiled route receipt names pass; code checks startup, mailbox 29/25, SP/LR, input destruction and repeated reset. |
| ADOPTER-02 | 09-01 | Current source/product/report evidence, specific refusal controls, exactly two consumer builds | ✓ SATISFIED | Current 38-source/17-artifact evidence matches; strict 26-name/3-product receipt validates; normal gate passed. |
| QUALIFY-01 | 09-01 | Self-contained reproduction and limits, separate offline/rebuild claims, measured local cost | ✓ SATISFIED | README/profile/qualification document exact fixture and rights/host limits; normal and sanitizer receipts record local stage cost and unavailable hosted execution. |

### Anti-Patterns Found

None in Phase 9 implementation or public documents. No unresolved debt markers, placeholder behavior, empty implementation, or disabled requirement-linked test was found.

### Decision Coverage

All five trackable decisions D-01 through D-05 are honored by the shipped consumer, package controls, exact receipts and public qualification (`honored: 5`, `total: 5`).

### Human Verification Required

None. This is a package/tooling and documentation phase; each selected criterion is established by current code and local automated evidence. Hosted execution, physical hardware, publication and broader compatibility are explicitly unclaimed boundaries, not outcomes asserted by this phase.

### Gaps Summary

No gaps. All four roadmap success criteria and the three assigned requirements are verified against current code and receipts. Phase 9 does not qualify arbitrary compiler output, general EABI/CRT/libogc, hardware behavior, hosted CI or publication.

---

_Verified: 2026-11-10T20:07:59Z_  
_Verifier: gsd-verifier_

## Archival path relocation

All35 phase artifact byte identities were checked immediately before/after SDK archival.
Only covered path prefixes and the CLI-derived digest were relocated after that exact
comparison; covered source/build/plan/summary bytes did not change. No behavior verdict
was waived or repeated by this path-only maintenance. See v0.3-ARCHIVE-VERIFICATION.json.
