---
phase: 12
slug: installed-host-output-and-qualification
status: validated
nyquist_compliant: true
wave_0_complete: true
created: 2026-11-10
---
# Phase 12 Validation

## Canonical verification

The configured headless gate is:

```sh
python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

This re-audit used the persisted current receipts and read-only checks; it did not rerun either canonical command or mutate the shared build artifacts. Both `check-report.json` files say `passed`. Both JUnit reports contain exactly the eight configured CTest targets and have no failed, errored, or skipped cases. In each build, the copied surface reports exactly match the `surface_api` and `surface_controls` JUnit output. The normal producer-evidence record matches the current 48 source and 23 artifact files. The normal package proof validates against the retained PGM, and the identical package receipt is embedded in the normal `check-report.json`.

The strict surface inventories are 11 native cases and 12 control cases in both lanes. The native inventory retains all earlier cases and adds no CTest target. The 12 controls are `surface_offline_identity`, `surface_admission_drift`, `surface_generated_missing`, `surface_report_drift`, `surface_build_enrollment`, `surface_semantic_negatives`, `surface_chroma_mismatch`, `surface_guest_fault`, `surface_recipe_drift`, `surface_tool_drift`, `surface_pgm_controls`, and `surface_output_receipt_controls`. Missing, duplicate, skipped, malformed, unknown, or zero-check rows fail validation. The normal package receipt enforces its exact 39-name inventory, exactly two consumer builds, and zero producer builds.

The sanitizer cache is `GAMECUBICLE_SANITIZERS=ON`. All five native compile commands and link commands carry `-fsanitize=address,undefined`; compile commands also carry `-fno-sanitize-recover=all`. The sanitizer receipt passed after running the complete native/control CTest inventory and reports no consumer package proof. This establishes instrumented native and control execution; the installed host writer itself is only qualified against the normal archive.

## Requirement evidence

| Requirement | Automated command and evidence | Result and limit |
|---|---|---|
| FB-07 | `python3 tools/check.py --build-dir build`; `build/package-proof.json`, `build/check-report.json`, `build/ctest-results.xml`. | **green** — The initial and relocated installed consumers use the exact caller-owned surface ELF, installed public header, and selected archive. Before each positive surface invocation the package gate rechecks caller, header, and archive identities. The consumer requires the exact 1,080-byte input, bounds execution at 4,096 retirements, requires mailbox/idle completion at 1,629, and compares all 6,144 raw bytes to literal expectations. Package identity, missing/wrong input, exact reader bounds, and a same-size wrong palette reaching raw offset 0 are refused for the expected reasons. Existing legacy routes remain in the same two consumer runs. |
| FB-08 | Normal command above; `tests/surface_controls.py`, `build/installed-surface.pgm`, and the post-generation package receipt. | **green** — Both complete initial/relocated files are 3,085 bytes and match the independent fixed `P5\n64 48\n255\n` header plus literal 3,072-byte direct-Y raster; the files also match each other. PGM controls reject missing, wrong-header, short, trailing, and altered-raster files. Receipt controls reject malformed fields, missing/tampered output, and a tampered output whose receipt digest is updated to match it. Non-creatable output is refused, existing bytes are preserved, and invalid input does not alter an existing destination. |
| FB-09 | Combined canonical command above; both current `ctest-results.xml` and `surface-proof.json` files, normal `producer-evidence.json`, `package-proof.json`, and `check-report.json`. | **green** — Normal and sanitizer lanes enforce the 11/12 surface inventories, current reports and offline fixture identity without downloading or invoking the guest producer. Normal freshness covers 48 current source and 23 artifact identities, including the test JUnit, and isolated stale/missing probes require refusal before a consumer build while clearing seeded pass receipts. The `surface_output_receipt_controls` case seeds all four prior pass files, forces a failure at the first canonical guard, traps any subprocess launch, and verifies the exact failure plus removal of every seeded file. `tools/check.py` now removes the retained PGM with its receipts before any canonical checks. After both consumer outputs pass, the retained PGM is independently validated, bound by path/size/SHA-256 in the package receipt, and embedded in the check receipt. Current receipts report zero guest-producer calls; the package proof reports two consumer builds and zero producer builds. The explicit Phase 10 replay remains historical: its receipt records one producer call and the same exact product digest as the current admission. The replay compares bytes and does not re-admit output; Phase 12 did not replay it. |
| FB-10 | Both canonical commands run document-section checks; source freshness checks bind the public docs. Reviewed `README.md`, `docs/homebrew-profile.md`, and `docs/qualification.md`. | **green** — Public instructions identify the exact fixture and command, direct Y-code mapping, provenance and rights limits, local evidence, and concrete VI/GX prerequisites. They do not claim calibrated color, display, scanout, hardware, hosted, cross-host, or performance qualification. Current receipts record 34.518 s normal total / 15.320 s package stage and 32.811 s sanitizer total / 0.035 s refusal stage; these are single-run local timings, not hosted cost or emulator performance. |

## Package and artifact behavior

`tools/package_check.py` copies the exact admitted `surface.elf` into caller-owned temporary storage, outside producer, consumer-source, build, and install trees. It builds the existing initial and relocated consumers once each, verifies the actual installed header/archive and prefix selection, and runs the surface route through both. Each consumer finishes raw-byte validation before it exclusively opens its new PGM path. The verifier checks the complete files before retaining `build/installed-surface.pgm`. `tools/check.py` bounds retained-file reads and independently verifies the literal oracle and receipt digest. The generated PGM does not enter the fingerprint assembled before package generation, so no freshness cycle is introduced.

The offline surface receipt records `generated_outputs_checked: true` and zero guest-producer invocations in both builds. The normal package receipt records 39 exact evidence names, two consumer builds and zero producer builds. The package helper clears the retained PGM and package receipt before importing validators, and removes the current retained PGM on failure after generation begins. The `canonical_startup_refusal` check covers an earlier failure too: it seeds all four prior receipts/artifacts, forces a failure before process launch, and verifies complete cleanup. The sanitizer command runs actual instrumented native/control targets and refuses installation of sanitizer artifacts; it does not build duplicate installed consumers.

## Limits and Wave 0

The writer checks `fwrite` and `fclose`, and attempts to remove an incomplete file created by that invocation. No portable libc fault seam forces either post-open failure, so those branches are expressly unobserved. Successful full-file writes, open failures, no-overwrite behavior, and destination preservation are covered. Human image inspection is unnecessary for these byte-level criteria. Historical producer replay/authentication is not refreshed by the offline gates.

Existing C17/CMake/CTest, Python standard-library controls, and the two canonical build directories cover the phase requirements. **Wave 0 and Nyquist validation are complete.** Parent reran the direct surface controls and both canonical lanes after the cleanup fix. This re-audit did not rerun canonical gates or mutate shared build artifacts. The writer's post-open libc fault branches remain explicitly unobserved, and installed host writing remains normal-only.
