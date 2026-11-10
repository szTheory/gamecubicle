---
phase: 05-static-elf-and-transactional-loader-hardening
plan: "01"
subsystem: core
requires: [phase-4-dol]
provides: [static-elf-native-execution, independent-dual-container-fixture, bounded-parser-campaign]
affects: [phase-5-allocation-proof, phase-6-installed-homebrew]
key-files:
  created: [src/elf.c, tests/homebrew_support.h]
  modified: [src/machine.c, src/load_plan.h, include/gamecubicle/gamecubicle.h, tests/homebrew_api.c, tools/build_dol.py, tools/check.py, tools/package_check.py, CMakeLists.txt, fixtures/original-dol-golden.json, fixtures/original-dol.json, fixtures/original-sum.json, docs/homebrew-profile.md]
requirements_completed: [FIX-01, FIX-02, LIFE-02, ELF-01, ELF-02, ELF-03, SAFE-04, TEST-06]
metrics:
  tasks_completed: 3
  dependencies_added: 0
---
# Phase 5 plan 1 outcome

Original DOL and static ELF now use the same explicit homebrew machine/profile, owned
normalized plan and restricted integer interpreter. Both reach independently predicted
21/21 mailbox/register/decoy effects after32steps to ordinary idle exhaustion. Original
mnemonic source and DOL product remain byte-identical to their phase4 admission.

## Production commits and fresh evidence

- 42276c2: ELF source-to-native tracer. The first always-active ELF case failed precisely
  because explicit ELF construction was unsupported; after the reader it passed. Header,
  program table, segment extents/flags/alignment/paddr pairs/overlap and complete file-backed
  executable entry are checked before ownership. Known metadata and section tables are
  explicitly ignored without following pointers; other mechanisms are refused.
- 2ed7b0b: explicit policy and complete cross-format fault/reset refusal cases, plus shared
  full-state helpers and bounded campaigns. Private test helpers are not production headers.
- a3eb99b: required eighteen-case homebrew reports, independent ELF map/header/payload
  admission, wrong map/result/short-budget/missing/contradictory evidence controls, new
  source/artifact freshness and actual isolated stale/missing ELF probes.

```sh
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
git diff --check
```

Both canonical commands exited0 after final production edits. They retain exact legacy12,
homebrew18 and host10 inventories with active checks. Both real compiled/linked sanitizer
core/native executables ran. Normal package proof remains the existing installed/relocated
synthetic consumer, two fresh builds and no helper producer build; no new-route install
qualification is inferred. Both fixture admissions are read-only during verification.

## Campaign and local cost

Campaign record in both lanes: `{'seed': 1589686755, 'cases_per_format': 64, 'input_cap': 512, 'retired_cap': 16, 'dol': [25, 39, 0], 'elf': [29, 32, 3]}`.

Normal total 4.159s; sanitizer total 3.990s. Each format has64 supplied cases of at most512bytes and16retired instructions for an
admitted case. Known mutations have explicit acceptance expectations; other outcomes are
recorded as admitted/malformed/unsupported with state/reset invariants. Repeatability is
not hardware correctness. The normal lane performs one producer build and one positive
package proof; isolated freshness refusals perform no consumer build. No matrix/cache/new
dependency or hosted timing is added.

## Lessons, scope and remaining work

CTest's default passed-output limit truncated the expanded JSON report at1024bytes. The
actual executable passed, but strict parsing refused the incomplete report. Canonical
CTest now uses an explicit bounded1MiB passed-output allowance matching the strict JSON
reader, preserving exact inventories instead of accepting truncated evidence.

Explicit reviewed admissions changed builder/golden/product records to include ELF and
updated only the legacy generator source identity/observed-tool metadata as applicable;
legacy bytes/expectations/rights and original mnemonic/DOL bytes remain unchanged.

LIFE-01/SAFE-05 and complete TEST-05 evidence need05-02 allocation injection/exclusion;
this plan cannot close the phase alone. New-route installed consumption is phase6.
No external PPC producer/C/EABI/libogc, retail startup/boot, aliases/MMU/cache/devices,
hardware/cycles, hosted CI, LibFuturo adoption, publication or software-release claim.

## Self-Check: PASSED

All listed created files and production commits exist; final normal and instrumented
commands passed with exact report/campaign and refusal controls. Continue05-02 autonomously.
