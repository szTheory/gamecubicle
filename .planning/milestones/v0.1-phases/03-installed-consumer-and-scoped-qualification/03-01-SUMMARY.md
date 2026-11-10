---
phase: 03-installed-consumer-and-scoped-qualification
plan: "01"
subsystem: native-package
tags: [cmake, installed-consumer, relocation, identity, ci]
requires: [phase-1, phase-2]
provides: [installed-relocated-consumer, local-ci-preparation, timed-qualification]
affects: [milestone-closeout]
requirements-completed: [PKG-01, PKG-02, TEST-04, DOC-01]
key-files:
  created: [cmake/GameCubicleConfig.cmake.in, consumer/CMakeLists.txt, consumer/main.c, tools/package_check.py, .github/workflows/check.yml, docs/qualification.md, .planning/LESSONS.md]
  modified: [CMakeLists.txt, tools/check.py, fixtures/original-sum.json, README.md, docs/synthetic-profile.md]
metrics:
  tasks_completed: 3
  runtime_dependencies: 0
---

# Phase 3 plan 1 — Independent installed integration

## Delivered behavior

The static C17 package installs an exported GameCubicle::gamecubicle target,
public header and relocatable config. A copied standalone two-file C project
outside producer trees executes exact original semantics against installed
artifacts before and after prefix relocation. Actual compiled-header and imported
archive paths/hashes match the expected prefix and tested normal artifacts.
Ambient conflicting discovery cannot replace explicit selection; deliberate
wrong-prefix selection fails specifically for identity. Old prefix is absent
and exported metadata contains no producer/old-prefix paths.

Normal canonical orchestration runs package proof once after native checks, with
zero extra producer builds and two fresh consumer builds. The instrumented lane
retains all prior native/host evidence and specifically refuses sanitizer-artifact
installation. Both lanes record monotonic local stage/build-count receipts.

## Commits and actual results

| Task | Commit | Evidence |
|------|--------|----------|
| 1 RED | 152c578 | Real package proof rejected missing install exports, as intended |
| 1 GREEN | 1b96a0b | Native baseline and all seven package evidence items passed after archive metadata cause was fixed |
| 2 | 059ca3a | Normal/instrumented canonical commands, actual timing receipts and actionlint passed; explicit admission changed only source digest |
| 3 | 9d91400 | Both lanes, docs inventory, public path/link scan and actionlint passed with final claims/lessons |

Executed commands:

```sh
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
python3 tools/package_check.py --build-dir build
python3 tools/check.py --build-dir build --check-docs
actionlint .github/workflows/check.yml
git diff --check
```

All twelve native cases and ten host controls remain required in both lanes.
Package proof has named initial/relocated, archive/header identity, ambient
conflict, specific wrong-prefix and producer-path exclusion evidence. Temporary
workspaces are owned/cleaned by the helper. No system install or new dependency
was needed. Normal archive/header hashes are recorded in ignored local receipts.

Representative timed run: normal 3.073 seconds total, including 1.729 seconds in
package proof; instrumented 1.412 seconds. The package stage's two fresh consumer
builds add distinct relocation evidence. It performs no redundant producer build,
so no cache/concurrency/matrix was added. These are local workflow timings, not
emulator throughput, hardware cycles or hosted CI cost.

## Cause investigation and bounded fix

The first install identity attempt found equal-size archives differing only at
five timestamp bytes in Darwin's symbol-table header. The generated install
script reran ranlib. A targeted probe showed install-time deterministic metadata
alone did not match the already nondeterministic producer artifact. Scoping
ZERO_AR_DATE to producer archiver commands and install ranlib made exact tested
artifact identity hold through both installs. The normal guest suite and package
proof then passed. No identity requirement was weakened, global environment
changed, runtime implementation changed or machine restart proposed.

## Limits and workflow notes

- Local host/tools: macOS arm64, Apple Clang 21.0.0, CMake/CTest 4.4.3, Python
  3.9.6 and actionlint 1.7.12. Makefiles/Unix static archive inspection is scoped;
  other hosts/compiler floors and cross-toolchain binary reproducibility remain
  unqualified.
- The single-job Ubuntu 24.04 workflow is prepared from current official syntax,
  a pinned official checkout action and published preinstalled-tool inventory.
  Local actionlint and actual command execution passed. No remote/provider is
  configured, so hosted runs and critical-path/setup timings are unavailable.
- The workflow skill's listed CI helper was missing; focused search found no
  copy. Official source checks and installed actionlint supported local work;
  no service or package was provisioned to bypass that gap.
- Corrected escaped shell operators in the prior command handoff without
  changing the accepted scope. Final verifier must reverify prior goals and
  fingerprint the final source, not silently refresh stale digests.
- Four raw unclassified edge-probe rows retain their historical classification
  with explicit tested boundary/limit dispositions attached.
- No hardware, boot/device/game qualification, LibFuturo adoption, license,
  visibility, publication, software release or next milestone was selected.

## Self-Check: PASSED

Independent review found a direct-helper stale-evidence gap despite the canonical
path rebuilding/testing correctly. Root bound package proof to exact current
source/header/configuration/archive/executable/report digests, removed old pass
receipts before validation and added recurring receipt mutation controls. An
isolated real source-edit/no-rebuild reproduction and early-cache-failure probe
now reject and remove prior package receipts. Both canonical lanes and actionlint
passed after remediation. This receipt detects ordinary staleness; it is not a
cryptographically authenticated execution statement.

All planned artifacts exist; production/task commits are on this branch; both
canonical lanes, package proof, docs inventory and actionlint passed after final
changes. Independent source review and final goal verification remain before
phase/milestone completion promotion.
