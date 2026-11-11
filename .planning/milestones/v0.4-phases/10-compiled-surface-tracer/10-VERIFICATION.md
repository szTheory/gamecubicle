---
phase: 10-compiled-surface-tracer
verified: 2026-11-11T02:26:30Z
status: passed
score: 6/6 must-haves verified
covered_files:
  - .planning/milestones/v0.4-phases/10-compiled-surface-tracer/10-01-PLAN.md
  - .planning/milestones/v0.4-phases/10-compiled-surface-tracer/10-01-SUMMARY.md
  - .planning/milestones/v0.4-phases/10-compiled-surface-tracer/10-02-PLAN.md
  - .planning/milestones/v0.4-phases/10-compiled-surface-tracer/10-02-SUMMARY.md
  - CMakeLists.txt
  - build-sanitizers/CMakeCache.txt
  - build-sanitizers/CMakeFiles/surface_api.dir/link.txt
  - build-sanitizers/check-report.json
  - build-sanitizers/compile_commands.json
  - build-sanitizers/ctest-results.xml
  - build-sanitizers/surface-api-report.json
  - build-sanitizers/surface-controls-report.json
  - build-sanitizers/surface-proof.json
  - build-sanitizers/surface_api
  - build-surface-replay/surface-rebuild-proof.json
  - build/check-report.json
  - build/ctest-results.xml
  - build/libgamecubicle.a
  - build/package-proof.json
  - build/producer-evidence.json
  - build/surface-api-report.json
  - build/surface-controls-report.json
  - build/surface-proof.json
  - build/surface_api
  - docs/homebrew-profile.md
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
covered_digest: "v4:sha256:eea092203d11b6c9ecdc843fe8a5f251932faa849f2b4b0dee20dab157bb0db7"
behavior_unverified: 0
overrides_applied: 0
decision_coverage: { honored: 0, total: 0, not_honored: [] }
---

# Phase 10: Compiled Surface Tracer Verification Report

**Phase Goal:** A native caller can execute an admitted original compiler-built loop and inspect independently expected software-surface bytes from runtime input.
**Verified:** 2026-11-11T02:26:30Z — **Status:** passed
**Re-verification:** No — the earlier passed report had no gaps; this current-tree check replaces its stale fingerprint after shared evidence changes.

## Goal Achievement

### Observable Truths

| # | Truth | Status | Current evidence |
|---|---|---|---|
| 1 | The original source, startup, linker, exact product, recipe, oracle and separate rights record describe one admitted compiler-built fixture. | ✓ VERIFIED | `fixtures/surface/admission.json` validates the 1,080-byte `fixture.elf` and its source, recipe, oracle and rights identities. The separately retained replay receipt records one isolated producer invocation and the exact product digest; see the historical-evidence note below. |
| 2 | A native caller runs the real loop under bounded work and reads all 6,144 baseline bytes plus completion state against independent expectations. | ✓ VERIFIED | Current normal and ASan/UBSan native reports pass `surface_baseline` (6,150 checks); `surface_work_bounds` observes exact completion at 1,629 retirements, marker 1 and idle PC, within the 4,096 total bound. Expected bytes are literal oracle values. |
| 3 | Initial memory is zero and bounded partial execution changes some bytes while remaining incomplete. | ✓ VERIFIED | Both current native reports pass `surface_initial_zero` and `surface_partial_progress`; the 100-retirement check requires both changed and still-zero bytes, marker 0 and a non-idle PC. |
| 4 | Changing only admitted runtime palette data preserves compiled text and yields a distinct, fully checked alternate image. | ✓ VERIFIED | Both reports pass `surface_alternate_input` (7,214 checks): the 16 palette bytes change, all 220 text bytes remain equal, and every alternate output byte matches its separate literal expectation. |
| 5 | The five measured integer forms have general homebrew semantics, additive CTR inspection, and preserve prior ABI/profile/refusal contracts. | ✓ VERIFIED | `surface_isa_forms`, `surface_invalid_forms`, `surface_profile_compatibility` and `surface_ctr_inspection` pass. Existing public register layouts/capabilities remain asserted; all eight legacy/current CTest targets pass in both lanes. Deeper operand and boundary vectors are covered by Phase 11. |
| 6 | Offline fixture validation uses admitted bytes without producer invocation; explicit replay compares bytes without re-admission. | ✓ VERIFIED | Both offline `surface-proof.json` receipts report zero guest-producer invocations and checked generated outputs. The saved isolated replay receipt reports the exact admitted digest and one historical producer invocation; replay code compares bytes and does not rewrite admission. No new replay was run. |

**Score:** 6/6 must-haves verified (0 present, behavior-unverified).

The prior Phase 10 report passed, but its coverage digest predated later shared checker/report changes. This report re-establishes all roadmap criteria and plan must-haves against the current tree. The earlier explicit producer replay remains historical evidence, not a claim of a fresh compile in this verification.

### Required Artifacts and Links

| Artifact / connection | Status | Evidence |
|---|---|---|
| `fixtures/surface/{admission.json,fixture.elf,source,recipe,oracle}` | ✓ VERIFIED | Strict offline admission passes; product SHA-256 is `c67bfbbad04d31af4a5fda35aabb846d5d42669d544a7dea629bed5fc810b9c8`. Oracle ancestry is literal and independent. Rights records distinguish source, producer, product and local-only use. |
| `tools/build_surface.py` and generated fixture header | ✓ VERIFIED | Offline path validates identities and copies admitted bytes. CMake makes the generated header a dependency of `surface_api`; explicit replay is a separate isolated path. |
| `tests/surface_api.c` → `src/machine.c` | ✓ WIRED (manual) | The test calls public creation, advance, inspection and memory-read APIs; CMake links it to `GameCubicle::gamecubicle`, which contains `src/machine.c`. Generic key-link matching missed this API boundary. |
| Native/control validators → reports | ✓ WIRED (manual) | CMake registers `surface_api` and `surface_controls`; `tools/check.py` enforces both report inventories and current JUnit evidence in the canonical gates. |

### Data Flow and Behavioral Evidence

Admitted ELF palette bytes enter guest memory; the compiled guest loop writes the packed surface to guest RAM; `gc_read_memory` copies those actual bytes to the test, which compares all bytes to literal baseline or alternate expectations. No emulator output generates the oracle. Current final normal and actual ASan/UBSan receipts both pass all 8 configured CTest targets and the 11 native / 12 control reports; the original nine Phase 10 native cases remain present. The 48-source/23-artifact normal manifest matches current files with no digest mismatch. No phase-declared or conventional `probe-*.sh` was found. The report/debt scan found no unresolved debt markers or placeholders; no requirement-linked tests are disabled or generate their expected values from the emulator.

### Requirements Coverage

| Requirement | Status | Evidence |
|---|---|---|
| FB-01 | ✓ Satisfied | Admitted source/product/recipe/oracle/rights identities plus retained exact-byte replay receipt. |
| FB-02 | ✓ Satisfied | Current normal and sanitizer full-byte baseline, marker, idle and work-bound cases. |
| FB-03 | ✓ Satisfied | Current zero, 100-retirement partial and distinct complete alternate-input cases. |

Decision coverage: no trackable CONTEXT decisions (0/0). Human verification: none; the phase outcome is directly observed through deterministic native byte/state checks. **Gaps summary:** none for this phase. The result establishes the selected software RAM surface only; VI/GX, hardware timing, broader PowerPC/ABI, physical display and general GameCube compatibility remain unqualified.

---

_Verified: 2026-11-11T02:26:30Z_
_Verifier: the agent (gsd-verifier)_
