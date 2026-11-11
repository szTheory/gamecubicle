---
phase: 12-installed-host-output-and-qualification
verified: 2026-11-11T02:26:30Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - .planning/milestones/v0.4-phases/12-installed-host-output-and-qualification/12-01-PLAN.md
  - .planning/milestones/v0.4-phases/12-installed-host-output-and-qualification/12-01-SUMMARY.md
  - CMakeLists.txt
  - README.md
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
  - build/installed-surface.pgm
  - build/libgamecubicle.a
  - build/package-proof.json
  - build/producer-evidence.json
  - build/surface-api-report.json
  - build/surface-controls-report.json
  - build/surface-proof.json
  - consumer/CMakeLists.txt
  - consumer/main.c
  - docs/homebrew-profile.md
  - docs/qualification.md
  - fixtures/original-sum.json
  - fixtures/surface/admission.json
  - fixtures/surface/fixture.elf
  - fixtures/surface/oracle.json
  - include/gamecubicle/gamecubicle.h
  - tests/surface_controls.py
  - tools/build_surface.py
  - tools/check.py
  - tools/package_check.py
covered_digest: "v4:sha256:4e3e3533b70a5e59104ba0961ec3bf69d996410ce0efcff0a7060e846a8607c2"
behavior_unverified: 0
overrides_applied: 0
decision_coverage: { honored: 0, total: 0, not_honored: [] }
---

# Phase 12: Installed Host Output and Qualification Verification Report

**Phase Goal:** A developer can consume exact guest-produced pixels through the installed package, export an independently checked host artifact and understand the evidence limits.
**Verified:** 2026-11-11T02:26:30Z — **Status:** passed
**Re-verification:** No — initial verification; no prior Phase 12 verification report existed.

## Goal Achievement

### Observable Truths

| # | Truth | Status | Current evidence |
|---|---|---|---|
| 1 | The same two installed and relocated consumers execute the exact caller-supplied ELF through the installed header/archive, check all raw bytes, reject identity/input failures, and retain legacy routes. | ✓ VERIFIED | Normal `package-proof.json` has the exact 39-entry inventory, `consumer_builds: 2`, and passed initial/relocated surface evidence. It binds selected archive, public header and four fixture identities. `consumer/main.c` calls installed `gc_create_homebrew`, `gc_advance` and `gc_read_memory`; `package_check.py` rechecks identities around both runs. |
| 2 | Both consumers emit only the independently verified fixed PGM after all 6,144 raw guest bytes pass; missing/wrong outputs and existing destinations are handled safely. | ✓ VERIFIED | `build/installed-surface.pgm` is exactly 3,085 bytes. An independent reconstruction of `P5\n64 48\n255\n` plus all 3,072 literal direct-Y samples matches every byte and SHA-256 `e1d38caf0566647c9ad98c6987cc7f9adb8fc1513dd946f9efa40423fb86c6e3`. Current controls cover wrong/missing PGM, output open refusal and unchanged existing destinations. |
| 3 | Normal and actual sanitizer gates enforce current inventories/freshness and reject bad evidence offline without guest-producer invocation. | ✓ VERIFIED | Both final receipts are passed; each reports 11 native / 12 control cases, zero guest-producer invocations, and all eight CTest targets pass. Normal source/artifact fingerprints match all 48/23 current entries. Sanitizer compile/link records include ASan/UBSan instrumentation; its package route is correctly `not_applicable_development`. |
| 4 | The retained artifact is validated after generation and bound into package/check evidence, with exactly two consumers and no added runtime dependency. | ✓ VERIFIED | The package receipt binds the retained file's path, 3,085-byte size and digest; `check-report.json` embeds the identical receipt. The 39-name package inventory records two consumers and zero package producer builds. The Phase 10 exact producer replay receipt is historical and unchanged; no replay was run in this phase. |
| 5 | Public instructions identify the fixture, local usage/evidence and limits, with concrete later VI/GX prerequisites and no unsupported qualification claims. | ✓ VERIFIED | Current `README.md`, `docs/homebrew-profile.md` and `docs/qualification.md` document the exact fixture, source/recipe/oracle, direct-Y mapping, reproduction command, rights and hardware/host limits. The final local receipt records 34.518 s normal / 15.320 s package and 32.811 s sanitizer totals; these are single local measurements, not hosted or emulator-performance claims. |

**Score:** 5/5 must-haves verified (0 present, behavior-unverified).

### Required Artifacts and Links

All five plan-declared artifacts exist, are substantive and are wired into the package or canonical check. `consumer/main.c` validates profile/capabilities, runs to the explicit marker-plus-idle condition at 1,629 retirements, compares the complete copied raw surface, then opens the new output exclusively and checks writes/close. `tools/package_check.py` uses the same two installed consumers before and after relocation; `tools/check.py` independently validates output bytes and receipt. Generic key-link text matching missed dynamic API/receipt connections; manual source and receipt tracing confirms them.

| Connection | Status | Evidence |
|---|---|---|
| Consumer → installed API | ✓ WIRED (manual) | Installed public calls are in the surface route; package proof checks the actual imported header/archive before initial and relocated execution. |
| Package checker → PGM oracle/receipt | ✓ WIRED | Both complete files are checked against the independent oracle before retaining the artifact; strict receipt validation checks retained bytes and digest. |
| Canonical check → package evidence | ✓ WIRED | Package proof is validated after generation and embedded in the canonical report; startup invalidates prior receipts and retained output before checks. |

### Data Flow, Behavioral Evidence and Requirements

The admitted ELF supplies runtime palette data to the compiled loop, which writes guest RAM. The installed consumer copies raw RAM through the public API, checks every luma/chroma byte, and derives PGM samples from copied Y bytes. The independent checker derives its own literal expected header/raster; the retained file is not used to create expected output.

| Requirement | Status | Evidence |
|---|---|---|
| FB-07 | ✓ Satisfied | Exact caller ELF through two relocated installed consumers; raw bytes and package identities checked. |
| FB-08 | ✓ Satisfied | Complete 3,085-byte PGM oracle and output/missing/wrong/no-overwrite controls pass. |
| FB-09 | ✓ Satisfied | Current offline normal and instrumented sanitizer gates, exact inventories, freshness and receipt checks pass. |
| FB-10 | ✓ Satisfied | Public usage, local evidence costs, rights and VI/GX prerequisites state the observed boundaries. |

No phase-declared probe was found. The output-receipt control also reproduces the canonical early-failure path: seeded receipts and PGM are removed before any subprocess launch. The final controls and full canonical pair were run after this cleanup correction. Test-quality review found no skipped linked tests or circular output oracle. Decision coverage: no trackable CONTEXT decisions (0/0). Human verification: none; PGM acceptance is fully byte-based, and image inspection is optional feedback.

### Evidence Limits and Gaps

Post-open `fwrite`/`fclose` fault injection was not observed because there is no portable deterministic libc fault seam. The checked error and cleanup paths exist; this report does not claim those injected branches passed. The installed writer was exercised with the normal archive; ASan/UBSan qualification covers native/control execution, not the installed writer. Hosted CI is unavailable. No calibrated color, physical display, VI/GX, hardware, retail boot or general compatibility claim follows. These are recorded limits, not missing Phase 12 must-haves. **Gaps summary:** none.

---

_Verified: 2026-11-11T02:26:30Z_
_Verifier: the agent (gsd-verifier)_
