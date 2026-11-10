---
phase: 04-original-dol-through-the-native-api
plan: "01"
subsystem: core
requires: [v0.1-native-diagnostic]
provides: [original-dol-native-execution, flat-homebrew-profile, dol-refusal-evidence]
affects: [phase-5-elf, phase-6-installed-homebrew]
tech-stack:
  added: []
  patterns: [bounded-bytewise-reader, compact-owned-reset-plan, independent-mnemonic-goldens]
key-files:
  created: [src/dol.c, src/load_plan.h, tools/build_dol.py, fixtures/original-dol.s, fixtures/original-dol-golden.json, fixtures/original-dol.json, tests/homebrew_api.c, docs/homebrew-profile.md]
  modified: [src/machine.c, include/gamecubicle/gamecubicle.h, CMakeLists.txt, tools/check.py, tools/package_check.py, fixtures/original-sum.json]
requirements_completed: [PROFILE-01, PROFILE-02, DOL-01, DOL-02]
metrics:
  tasks_completed: 3
  dependencies_added: 0
---
# Phase 4 plan 1 outcome

An embedder can explicitly construct a flat homebrew instance from the original DOL,
inspect its startup/map identity and independently verify guest mailbox 21/21, expected
registers/decoy and ordinary budget exhaustion. The synthetic route retains exact old
native semantics and installed/relocated consumer results.

## Changes and evidence

- Task1 (a98ba8a): additive API/profile, bounded private DOL reader, compact owned reset
  payload and original mnemonic builder/goldens. Initial public native DOL test failed
  specifically with `homebrew DOL construction missing`; after implementation the same
  route succeeded. Source-built guest then matched independent words/maps and arithmetic.
- Task2 (fb5ece9): DOL ranges/truncation/header alias/guest overlap/BSS/entry/empty-slot
  cases, complete live RAM/refusal/future reset checks, sticky fault outcomes and isolated
  synthetic/homebrew instances. Legal boundaries and source-payload reuse are accepted.
- Task3 (857031d): separate strict ten-case homebrew inventory in canonical normal and
  real ASan/UBSan checks; independently wrong words/layout/result, short budget, missing
  output/contradictory admission controls; exact new input/artifact freshness and an
  actual changed-parser standalone rejection in an isolated source/build copy.

Fresh final commands executed after the last production edit:

```sh
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
git diff --check
```

Both canonical commands exited0. Native12, homebrew10 and host10 required inventories
were executed, including every new native source in real sanitizer compile/link/run.
Normal installed/relocated synthetic proof used two fresh consumer builds and zero helper
producer builds. New-route installed qualification is still phase6, not inferred here.

## Measured local workflow cost

| Stage (seconds) | Normal | ASan/UBSan |
|---|---:|---:|
| configure_seconds | 0.289 | 0.273 |
| build_seconds | 0.654 | 0.704 |
| native_controls_seconds | 0.765 | 1.290 |
| package_seconds | 1.781 | 0.009 |
| total_seconds | 3.490 | 2.277 |

Normal package work remains the largest local stage. The changed-parser probe runs only
freshness refusal in copied inputs; it does not configure or build a consumer. Final
positive package proof is run once by canonical orchestration, with no redundant standalone
positive run, new dependency, matrix, cache or concurrency. These are local observations;
no remote/provider/hosted run or cost exists.

## Deviations, review and limits

- Independent plan review removed an unnecessary repeat package run and deferred README
  editing to phase6 to keep this executing slice within its checked file surface.
- Harness-controls imports check.py by importlib, so its own sibling module needs an
  explicit script-directory import path; the actual harness exposed and verified the fix.
- Explicit reviewed re-admission changed only legacy generator source identity and observed
  Python version (3.14.4). Legacy words/bytes, expected results, rights and commands stayed
  identical. New fixture admission records exact original source/tool/golden/product hashes.
- Research summary validation mistook a future evidence-strategy paragraph for executed
  verification because its heading began with Verification; a scope-accurate heading
  resolves that heuristic ambiguity without changing research conclusions.
- Allocation-failure injection, full malformed campaign and ELF are phase5 work. No external
  producer/C/libogc interoperability, retail boot/state, aliases/MMU/cache, cycles/devices,
  hardware, hosted CI, publication/license/software-release or LibFuturo claim is made.
- Independent implementation/security/goal review follows this committed execution summary.

## Self-Check: PASSED

Created files exist; all three production commits exist; selected native and canonical
acceptance commands passed after the final production edit. No user action is needed.
