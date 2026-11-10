---
phase: 10-compiled-surface-tracer
verified: 2026-11-10T23:14:43Z
status: passed
score: 10/10 must-haves verified
covered_files:
  - .planning/phases/10-compiled-surface-tracer/10-01-PLAN.md
  - .planning/phases/10-compiled-surface-tracer/10-01-SUMMARY.md
  - .planning/phases/10-compiled-surface-tracer/10-02-PLAN.md
  - .planning/phases/10-compiled-surface-tracer/10-02-SUMMARY.md
  - .planning/phases/10-compiled-surface-tracer/10-REVIEW-DISPOSITION.md
  - .planning/phases/10-compiled-surface-tracer/10-REVIEW.md
  - .planning/phases/10-compiled-surface-tracer/10-SECURITY.md
  - .planning/phases/10-compiled-surface-tracer/10-VALIDATION.md
  - CMakeLists.txt
  - build-sanitizers/check-report.json
  - build-sanitizers/ctest-results.xml
  - build-sanitizers/generated/surface.elf
  - build-sanitizers/generated/surface_fixture.h
  - build-sanitizers/surface-api-report.json
  - build-sanitizers/surface-controls-report.json
  - build-sanitizers/surface-proof.json
  - build-sanitizers/surface_api
  - build-surface-replay/surface-rebuild-proof.json
  - build/check-report.json
  - build/ctest-results.xml
  - build/generated/surface.elf
  - build/generated/surface_fixture.h
  - build/package-proof.json
  - build/producer-evidence.json
  - build/surface-api-report.json
  - build/surface-controls-report.json
  - build/surface-proof.json
  - build/surface_api
  - docs/homebrew-profile.md
  - fixtures/original-sum.json
  - fixtures/surface/admission.json
  - fixtures/surface/fixture.elf
  - fixtures/surface/link.ld
  - fixtures/surface/oracle.json
  - fixtures/surface/recipe.json
  - fixtures/surface/start.s
  - fixtures/surface/surface.c
  - include/gamecubicle/gamecubicle.h
  - src/machine.c
  - tests/compiled_api.c
  - tests/surface_api.c
  - tests/surface_controls.py
  - tools/build_surface.py
  - tools/check.py
  - tools/package_check.py
covered_digest: "v4:sha256:c4d63e0fcfc448997becc5d8cd378ba155c7002a329a1545a9b068aac4beb92f"
behavior_unverified: 0
overrides_applied: 0
decision_coverage:
  honored: 0
  total: 0
  not_honored: []
---

# Phase 10: Compiled surface tracer Verification Report

**Phase Goal:** A native caller can execute an admitted original compiler-built loop and inspect independently expected software-surface bytes from runtime input.
**Verified:** 2026-11-10T23:14:43Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
| --- | --- | --- | --- |
| 1 | The exact original C/startup/linker ELF is admitted and reproducible with its pinned producer, with inspectable map/symbol/form inventory and separate rights/oracle records; no linked runtime, assets, or embedded finished surface are present. | ✓ VERIFIED | `fixtures/surface/admission.json` matches current source, builder, recipe, oracle and product hashes. `build_surface.elf_inventory()` checks the exact 4-segment map, symbols, 55 emitted words/forms, no undefined symbols/libraries, and zero file-backed surface bytes. The original C retains the runtime palette and row/band loops. `build-surface-replay/surface-rebuild-proof.json` records one replay from the pinned archive and the exact 1,080-byte product digest. Rights distinguish local validation from redistribution permission. |
| 2 | A native caller loads the admitted ELF, executes the actual guest loop within total and per-call bounds, and reads all 6,144 baseline bytes plus the completion marker against an independent oracle. | ✓ VERIFIED | `tests/surface_api.c` loads the generated exact fixture with `gc_create_homebrew`, advances in one-retirement calls (each below `GC_MAX_BUDGET`), stops only at mailbox `1` and idle PC, asserts exactly 1,629 retirements under the 4,096 total ceiling, and checks each byte against separately authored literal Y/chroma values. Both current normal and ASan/UBSan native reports pass `surface_baseline`. |
| 3 | Before execution the surface is zero; a bounded partial run writes some output while remaining incomplete and cannot be accepted as complete. | ✓ VERIFIED | `surface_initial_zero` checks all 6,144 bytes, mailbox, entry PC and initial CTR. `surface_partial_progress` advances 100 retirements, observes both changed and still-zero bytes, and requires mailbox `0` and PC not idle. The explicit bound cases also check 1,628 is incomplete and 1,629 is complete. |
| 4 | Changing only runtime input data preserves compiled text and produces a distinct complete surface whose every byte matches a separate independent oracle. | ✓ VERIFIED | `alternate_input` changes only fixture bytes 400–415, checks the full 220-byte text and every other ELF byte unchanged, then loads the modified ELF and compares all 6,144 bytes with the alternate literal oracle. Both current normal and sanitizer reports pass. |
| 5 | The five measured added instruction forms are restricted to the homebrew profile; CTR inspection is additive and existing public layouts, capabilities and synthetic behavior remain intact. | ✓ VERIFIED | `src/machine.c` implements the measured `rlwinm`, `lwzx`, exact `mtctr`, BO=16 `bdnz`, and restricted `cmpli` cases under the homebrew profile. `surface_isa_forms`, `surface_invalid_forms`, and `surface_profile_compatibility` pass in both builds. Compile-time assertions retain existing register struct sizes; capability equality checks include no video capability. Sanitizer compile and link evidence includes `surface_api`. This is basic Phase 10 coverage; exhaustive operand/boundary campaigns remain Phase 11. |
| 6 | Offline validation uses admitted bytes without invoking the guest producer; explicit replay compiles the admitted inputs in isolation, compares exact output, and cannot refresh admission. | ✓ VERIFIED | Normal and sanitizer `surface-proof.json` records are current and state `guest_producer_invocations: 0`; canonical receipts also record zero surface producer calls. `build_surface.py` checks archive/compiler identities and byte-compares replay output without admission writes. The isolated replay receipt records one invocation and product digest `c67bfbb…b9c8`; it postdates the final validator/admission commit. |
| 7 | Canonical normal and actual ASan/UBSan gates require the complete current native and control inventories. | ✓ VERIFIED | Current normal and sanitizer `check-report.json` files both say `passed`, with exactly 9 native and 6 control cases; their JUnit files and copied reports contain the exact required names, positive checks, and all-passed statuses. ASan/UBSan compile commands and the `surface_api` link command contain actual instrumentation flags. The parent ran the configured canonical command after the profile-doc correction; the persisted reports are timestamped 18:05:58 and 18:06:12 local time. |
| 8 | Admission/report checks reject representative source, product, oracle, rights, missing-output and semantic-result errors for specific reasons, without accepting stale pass evidence or re-admitting inputs. | ✓ VERIFIED | The six `surface_controls.py` cases pass in both current builds: offline identity, admission drift, generated output missing, report drift, build enrollment and semantic negatives. The controls check intended failure markers and report contract; the canonical output has no stale prior pass. These are representative controls, not the exhaustive Phase 11 mutation campaign. |
| 9 | New source and generated artifacts are fingerprinted in current evidence, and standalone package validation requires freshness before the existing two consumer builds. | ✓ VERIFIED | `build/producer-evidence.json` recomputed against current `tools/check.py` inputs matches every source and artifact hash. `package_check.py` imports `check.py`, validates that manifest, current JUnit/report copies and offline generation before building consumers. `build/package-proof.json` passes with exactly 2 consumer builds and zero producer builds. Sanitizer evidence is distinct: its current check/JUnit reports prove the actual instrumented rebuild and current native/control runs; that development-only lane has no package or separate `producer-evidence.json` manifest. |
| 10 | A fresh or genuinely pre-surface build enrolls the new target once, while a build already enrolled in surface checks fails closed if generated evidence is missing or changed. | ✓ VERIFIED | `build_surface.prepare()` distinguishes an existing surface target through CMake cache plus compile-command inventory; it permits first enrollment only without prior outputs and rejects missing/changed outputs after enrollment. `surface_build_enrollment` and `surface_generated_missing` pass as named controls in the current canonical reports. |

**Score:** 10/10 unique roadmap and plan must-haves verified (0 present, behavior-unverified).

### Required Artifacts

| Artifact | Expected | Status | Details |
| --- | --- | --- | --- |
| `fixtures/surface/admission.json` | Current exact fixture, source/toolchain/recipe/oracle/product inventory and rights | ✓ VERIFIED | Strict admission validation passes against current inputs; ELF inventory records the 220-byte text, 16-byte input, zero-file 6,144-byte surface, zero-file 4-byte mailbox, symbols, forms and no helpers. |
| `fixtures/surface/fixture.elf` | Actual compiler-built runtime-input loop | ✓ VERIFIED | Exists, is 1,080 bytes, matches admitted SHA-256, and matches both normal and sanitizer generated copies byte-for-byte. |
| `tools/build_surface.py` | Strict offline validator/generator and isolated explicit replay | ✓ VERIFIED | Substantive parser/inventory/schema checks, bounded archive extraction, pinned compiler checks, exact replay comparison, and no re-admission path. |
| `tests/surface_api.c` | Native baseline, alternate, zero/partial, bound, form and profile evidence | ✓ VERIFIED | Nine named executable cases; literal expectations and full-byte comparisons. Current reports pass in both configurations. |
| `include/gamecubicle/gamecubicle.h` | Additive CTR inspector without changing existing register layouts | ✓ VERIFIED | Adds a separate count-register type/API; test static assertions preserve prior struct sizes and capability set. |
| `tests/surface_controls.py` | Six representative strict-admission/report/enrollment/semantic controls | ✓ VERIFIED | Six named controls appear and pass in both canonical JUnit/report inventories. |
| `tools/check.py` | Required current surface inventories, offline validation and actual sanitizer checks | ✓ VERIFIED | Imports and invokes the surface builder, validates exact native/control reports, and checks compile/link instrumentation in the sanitizer lane. |
| `tools/package_check.py` | Freshness and current surface reports before existing installed proof | ✓ VERIFIED | Calls `check` freshness/report validators before the package path; normal receipt confirms exactly two consumers. Surface remains excluded from installed execution proof. |

### Key Link Verification

| From | To | Via | Status | Details |
| --- | --- | --- | --- | --- |
| `fixtures/surface/surface.c` | `fixtures/surface/fixture.elf` | Pinned recipe, source hashes, isolated compile and byte comparison | ✓ WIRED | `build_surface.py` copies the exact C/startup/linker sources into the isolated work directory, invokes the admitted command and compares output to the fixture bytes. The replay receipt confirms that route ran. |
| `tools/build_surface.py` | `tests/surface_api.c` | Generated `surface_fixture.h` dependency | ✓ WIRED | CMake invokes the builder to generate the exact ELF/header; `surface_api` includes that generated header and receives it as a build dependency. |
| `tests/surface_api.c` | `src/machine.c` | Public native calls linked through the library target | ✓ WIRED | The test calls `gc_create_homebrew`, `gc_advance`, `gc_read_memory` and inspectors; CMake links `GameCubicle::gamecubicle`, whose library contains `src/machine.c`. |
| `CMakeLists.txt` | `tests/surface_controls.py` | Bounded CTest target and JUnit output | ✓ WIRED | `surface_controls` is registered with a 45-second timeout and an explicit build directory; both JUnit inventories include it. |
| `tools/check.py` | `tools/build_surface.py` | Preparation, generation, report validation and offline proof | ✓ WIRED | Imported as `build_surface`; canonical checks invoke its prepare/generation/validation paths. |
| `tools/package_check.py` | `tools/check.py` | Current evidence validation before package proof | ✓ WIRED | `package_check.py` imports `check`, recomputes producer evidence, validates CTest output and checks copied report records before consumer builds. |
| `tools/build_surface.py` | `fixtures/surface/fixture.elf` | Exact output comparison without admission refresh | ✓ WIRED | Replay reads the expected product and requires byte equality; no admission write occurs. |

The generic key-link query reported several false negatives because it searches for literal target names in source text; manual tracing above confirms the generated-header, library/API and imported-checker connections. No link is orphaned or partially connected.

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| --- | --- | --- | --- | --- |
| `fixtures/surface/fixture.elf` → `surface_fixture.h` | Guest ELF bytes | Admitted 1,080-byte product; offline generator copies exact bytes | Yes | ✓ FLOWING |
| `compiled_palette` / `.input` | Runtime palette words | ELF file-backed input segment; alternate test changes only these 16 bytes before machine creation | Yes | ✓ FLOWING |
| `compiled_surface` / `.surface` | 6,144 guest output bytes | Retained guest C loop loads runtime palette and writes packed YUYV-compatible groups in guest RAM | Yes | ✓ FLOWING |
| `gc_read_memory` output | `actual[6144]` | Native copy from guest RAM, checked byte-by-byte against independent source-level literal expectations | Yes | ✓ FLOWING |
| `compiled_done` / `.mailbox` | Completion marker | Guest stores `1` after the retained loops; native caller also requires idle PC and exact retirement count | Yes | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| --- | --- | --- | --- |
| Normal native surface behavior | `build/surface_api` | Exit 0; all nine named cases pass, including both complete byte images and zero/partial/bound checks. | ✓ PASS |
| Sanitized native surface behavior | `build-sanitizers/surface_api` | Exit 0; all nine named cases pass with ASan/UBSan-instrumented core and test binary. | ✓ PASS |
| Current canonical normal/sanitizer gates | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` | Parent-run current receipts both pass; exact inventories and zero producer counts verified from receipts/JUnit. | ✓ PASS (receipt corroborated) |
| Explicit producer replay | Read `build-surface-replay/surface-rebuild-proof.json` | Passed; one isolated producer invocation, pinned archive SHA, exact admitted product SHA, no re-admission. | ✓ PASS (receipt inspected) |

### Probe Execution

No phase-declared or conventional `scripts/*/tests/probe-*.sh` probe was present. The runnable acceptance checks are the native and canonical checks listed above; no separate probe substitute was used.

### Test Quality Audit

| Test File | Linked Req | Active | Circular | Assertion level | Verdict |
| --- | --- | --- | --- | --- | --- |
| `tests/surface_api.c` | FB-02, FB-03 | 9 named cases; no disabled tests | No; expected byte arrays are independent literal band values | Value and multi-step behavior: all 6,144 bytes, completion, input-only mutation, initial and partial states | PASS |
| `tests/surface_controls.py` | FB-01–03 supporting evidence | 6 named controls; no disabled tests | No; temporary file edits test rejection and do not generate expected surface values | Behavioral refusal markers, report inventories and enrollment outcomes | PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| --- | --- | --- | --- | --- |
| FB-01 | 10-01, 10-02 | Reproduce and inspect one separately admitted original C/startup/linker ELF, with separate rights and oracle records | ✓ SATISFIED | Current strict admission, product inventory, source/tool hashes and isolated exact-byte replay receipt. |
| FB-02 | 10-01, 10-02 | Execute the compiled loop within a total-work bound and inspect every baseline surface byte and completion marker against independent expectations | ✓ SATISFIED | Current normal/sanitizer baseline and work-bound cases; all 6,144 bytes plus marker checked. |
| FB-03 | 10-01, 10-02 | Observe initial zero, incomplete partial progress, and a complete alternate image from changed runtime data with unchanged text | ✓ SATISFIED | Current zero, 100-retirement partial and alternate-input cases; all 6,144 alternate bytes checked. |

No additional requirement is mapped to Phase 10 in `REQUIREMENTS.md`; there are no orphaned Phase 10 requirement IDs.

### Decision Coverage

No trackable decisions in `CONTEXT.md`.

### Anti-Patterns Found

None. Debt-marker and placeholder scans found no unresolved markers in changed implementation files. Empty-container matches were test/report collections populated by the same code path, not stubs. No disabled requirement-linked tests or circular expected-value generator was found.

### Human Verification Required

None. The phase outcome is exact guest-memory bytes and bounded machine state, which the current native checks observe directly. No visual, hardware, external-service or human-only acceptance condition is part of Phase 10.

### Gaps Summary

No blocking or uncertain gaps remain for FB-01–03. The result establishes a native software surface in the selected flat homebrew profile. It does not establish installed surface consumption or PGM export (Phase 12), the exhaustive instruction/state/failure campaigns (Phase 11), or general PowerPC/ABI, hardware timing, GX/EFB/VI, device, physical-display, publication or redistribution qualification.

---

_Verified: 2026-11-10T23:14:43Z_  
_Verifier: the agent (gsd-verifier)_
