# Phase 12 Validation Architecture

This phase adds no core image API or new external dependency. Keep verification headless and in the existing normal plus actual ASan/UBSan gates. The configured test workflow is enabled and points to the two commands below. `[VERIFIED: .planning/config.json:26,50; tools/check.py:60-63]`

## Commands

Canonical normal gate:

```sh
python3 tools/check.py --build-dir build
```

Actual ASan/UBSan gate:

```sh
python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

Configured combined command:

```sh
python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

Installed PGM usage from a separately built consumer:

```sh
<installed-consumer> --surface fixtures/surface/fixture.elf build/surface.pgm
```

The package checker must run this route through its existing initial and relocated consumer executables, using separate fresh output paths outside source/build/install trees. It checks both complete outputs and retains one independently validated copy under `build/installed-surface.pgm`. Do not add a third consumer build or invoke the guest producer.

## Test Framework and Current Inventory

The current canonical CTest target inventory is recorded as:

```python
CTEST_REQUIRED = {"native_api", "homebrew_api", "allocation_api", "harness_controls", "compiled_api",
                  "compiled_controls", "surface_api", "surface_controls"}
```

`[VERIFIED: tools/check.py:28-29]`

| Property | Value |
|---|---|
| Framework | Strict C17, CMake/CTest, Python standard library |
| Config | Root `CMakeLists.txt`; exact runtime report/inventory enforced in `tools/check.py` and `tools/package_check.py` |
| Current CTest inventory | `native_api`, `homebrew_api`, `allocation_api`, `harness_controls`, `compiled_api`, `compiled_controls`, `surface_api`, `surface_controls` `[VERIFIED: tools/check.py:28-29]` |
| Canonical normal | `python3 tools/check.py --build-dir build` |
| Actual sanitizer | `python3 tools/check.py --build-dir build-sanitizers --sanitizers` |

The configuration already lists the canonical combined command verbatim:

```text
"test_command": "python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers"
```

`[VERIFIED: .planning/config.json:20-28]`

## Phase Requirements → Evidence

| Requirement | Behavior | Evidence and command | Type |
|---|---|---|---|
| FB-07 | Both installed consumers accept the exact caller ELF, read through the installed header/archive, verify every raw byte and refuse missing/wrong identity/input. | Package proof from the normal canonical command; assert archive/header and fixture hashes before each positive run; preserve existing legacy modes. | Integration |
| FB-08 | Consumer emits the fixed P5 header plus every direct Y code; missing, wrong, short, overlong or unwritable output fails specifically. | Same package proof: validate complete bytes against an independent Python oracle for initial and relocated consumer runs; exercise missing/wrong output and destination-preservation controls. | Integration/control |
| FB-09 | Normal and actual sanitizer lanes enforce exact native/control inventories, source/product/report freshness and zero producer invocation; explicit replay remains separate. | Run both canonical commands. Extend current `surface_controls` JSON inventory and `PACKAGE_REQUIRED` evidence names; validate the retained PGM from the post-package receipt only. | Regression/integration |
| FB-10 | Public docs identify exact fixture reproduction, direct code mapping, rights/qualification limits, concrete later VI/GX prerequisites and measured local costs. | Doc-section and source/artifact fingerprint checks in both canonical commands; verify wording does not claim hardware, cross-host, hosted CI or performance qualification. | Documentation/freshness |

## Required Positive and Negative Controls

- Raw surface: compare every byte against the literal baseline contract before export; require semantic completion and the fixed work bound. Existing native surface cases remain mandatory in both lanes.
- PGM oracle: independently construct expected header and raster from geometry plus literal band values; compare file length and every byte. Do not derive expected PGM bytes from the consumer's file or from observed guest RAM.
- PGM refusal controls: missing output, wrong header, truncated/extra raster data and a mutated raster byte each fail for the intended reason; missing/wrong files must not leave a pass receipt.
- Consumer I/O: a non-creatable destination returns nonzero, writes an exact stderr error and no stdout success marker. A pre-existing output file is refused unchanged. Invalid/missing ELF also leaves an existing destination unchanged because output creation follows guest validation.
- Package identity: check caller input digest, installed header/archive identity and selected prefix before each positive route; check both PGM files against the independent oracle and each other after relocation.
- Freshness: include new consumer/checker/oracle/control/doc inputs in source freshness; bind the retained PGM digest to `package-proof.json` and `check-report.json`. Keep the generated PGM out of the producer fingerprint assembled before package generation to avoid a circular input requirement. A missing/tampered retained PGM or receipt must fail validation.
- Provenance/exclusions: caller ELF and temporary PGM paths stay outside producer, consumer-source, install and package trees. Copy one verified PGM to the ignored build directory only after both package consumers pass. Preserve installed-header/archive identities; fixture/test/private/source headers remain excluded from installation.

Suggested named additions to the existing exact inventories: PGM missing/header/raster controls inside the current surface-control report; `initial_surface`, `relocated_surface`, `surface_output_identity`, `surface_output_error_refused`, and `surface_existing_output_preserved` in the package evidence set. Keep the legacy names and exact count of two consumer builds. Existing source/artifact/report freshness controls should cover the added source and receipt fields before package consumers run.

The package helper retains the existing build-count check:

```python
require(consumer_builds==2,"consumer build inventory changed")
```

`[VERIFIED: tools/package_check.py:243-249]`

## Sampling and Cost

- Per implementation task: run only the directly affected existing CTest/control target in the normal build, then the same targeted target under `build-sanitizers` once the control exists.
- Per phase gate: run both canonical commands above. The normal command owns the two installed/relocated consumers; the sanitizer lane retains actual ASan/UBSan execution and installation refusal, with no duplicate package proof.
- Pre-change saved receipts (not rerun for research): normal total 10.455 s, package stage 4.973 s; sanitizer total 10.613 s, package/refusal stage 0.086 s. These are local single-run values, not hosted CI or product performance. `[VERIFIED: build/check-report.json:1-12; build-sanitizers/check-report.json:1-12]`
- After the phase gate, compare stage receipts, consumer build count and producer invocation count. The normal package stage currently buys two fresh consumers and performs zero helper producer builds; hosted cost is unavailable. Do not add caches, matrices, dependencies or duplicate builds unless measured results show a concrete need. `[VERIFIED: tools/package_check.py:243-249; docs/qualification.md:127-139]`

## Wave 0 Gaps

None. Existing C17/CMake/CTest, Python standard-library checks, normal and sanitizer build directories, installed-package proof and report-freshness framework cover the phase. Extend the current surface-control/package inventories instead of adding another build lane or consumer executable.
