---
phase: 07-externally-compiled-c-through-the-native-machine
plan: "01"
subsystem: core
tags: [powerpc, compiled-c, provenance]
requires: [v0.2-static-elf]
provides: [compiled-c-native, measured-call-stack-forms, offline-compiler-evidence]
affects: [phase-8-state-boundaries, phase-9-installed-compiled]
key-files:
  created: [tools/build_compiled.py, tests/compiled_api.c, tests/compiled_controls.py, fixtures/compiled/fixture.elf]
  modified: [src/machine.c, include/gamecubicle/gamecubicle.h, CMakeLists.txt, tools/check.py, tools/package_check.py, docs/homebrew-profile.md]
requirements_completed: [PRODUCER-01, PRODUCER-02, COMPILED-01, COMPILED-02, CPU-01]
metrics:
  tasks_completed: 3
  dependencies_added: 0
---
# Phase 7 plan outcome

One real externally compiled original C ELF runs through the existing flat native
homebrew route. Compiled C calls a separately compiled noinline callee with volatile
runtime data, uses two stack frames and LR save/restore, resumes compiled post-call
work and publishes literal29 (input6) or40 (distinct caller-owned input17 variant).
The admitted default product remains exactly796 bytes. No loader broadening occurred.

## Changes and commits

| Task | Commit | Behavior |
|---|---|---|
| 1 | 478a2b1 | Original external ELF/admission/recipe/oracle, native tracer, five homebrew-only forms, additive LR inspector preserving gc_registers |
| 2 | 99eb537 | Offline source/product/schema/runtime/rights/report mutations and unverified-archive rejection |
| 3 | See local history: feat(checks) | Canonical exact six-test inventory, actual new-target sanitizers, compiled negatives and package freshness |

## Executed evidence

The unchanged core actually refused first BL at0x80003108 after2 retirements.
After implementation, native literal result/25-retirement/24-short-budget, stack
backchains/locals/saved LR, masked return/branch/link/update-store vectors, invalid
forms, synthetic refusal/capability7, public ABI offsets and reset/copy cases passed.
No assertion depends on NDEBUG. Supplemental compiler assembly/inventory does not
supply expected semantics; the source expression and independent literal words do.

Explicit archive-verified isolated rebuild after the final tool edit reproduced the
admitted bytes exactly in10.433s. Acquisition authenticated both Minisign-format
signatures with OpenSSL and rejected a tampered digest; reference Minisign CLI absent.
The explicit replay receipt is build/compiled-rebuild-proof.json, separate from offline
copy receipts. Rebuild checks archive/compiler identities and never writes admission.

Fresh configured regression after final production edits exited0 in normal and actual
ASan/UBSan modes. All six required CTest entries and full old inventories passed;
compiled8 and offline controls10 are required, with actual wrong-result/short-budget
markers and isolated stale/missing package refusals. Source/artifact receipts include
every new fixture input/tool/test and generated product. Existing installed synthetic,
DOL and ELF positives still use two consumer builds and zero helper producer builds.
Compiled installed positives remain Phase9, not inferred from package freshness.

## Measured local cost

| Stage seconds | Normal | ASan/UBSan |
|---|---:|---:|
| Configure | 0.297 | 0.283 |
| Build | 0.421 | 0.384 |
| Native and controls | 4.212 | 6.362 |
| Package | 3.224 | 0.012 |
| Total | 8.162 | 7.046 |

Both canonical modes invoke the guest producer zero times. Explicit replay is separate;
no downloads, extra consumer build, cache/dependency/matrix or hosted run was added.
Offline mutation controls take about2.6s per lane; they retain the locked full-inventory
contract. These are local observations, not hosted timing or guest performance.

## Deviations and limits

- Planning predicted unsupported mflr after3 instructions; actual unchanged-core evidence
  refused the earlier BL after2. The observed negative controls the implementation claim.
- Exact archive inspection found20,792 regular/directory members and388,055,077 payload
  bytes; the initial20,000-member cap correctly refused it. The reviewed cap is25,000
  with600MiB payload cap, retaining pinned size/hash before safe isolated extraction.
- A stale-source control appended C comments to a Python module and failed on syntax
  before digest checking. Python probes now append valid Python comments so rejection
  establishes freshness for the intended reason.
- Reviewed legacy admission maintenance changed only check.py source identity. Original
  fixture words/bytes/initial state/oracle/rights/expectations remain identical.
- Five new forms are homebrew-only; existing public gc_registers and synthetic behavior
  remain. Phase8 expands full new-state/fault/reset/refusal combinations. No arbitrary
  C, EABI/CRT/libogc/GCC/devkitPPC, retail startup, devices, hardware, hosted CI, license,
  publication or release qualification is claimed. Producer replay is pinned to its
  admitted aarch64-macOS host; offline fixture regression is independent of that tool.

## Self-Check: PASSED

Required products exist, production commits and the bounded review fix are recorded, fresh canonical normal
and real sanitizer gates passed, and explicit producer bytes matched. Independent code,
security and goal reviews follow; this summary does not substitute for their verdicts.

## Review fix evidence

Code review found that an older configured CMake build could not first-enroll the
new compiled outputs. `prepare` now recognizes the previous target inventory to
enroll once; a configured compiled target with both outputs deleted still refuses,
as do partial/stale outputs. Recurring offline controls cover both paths. The tool
also clears standalone stale copy receipts before generation checks. Only reviewed
tool/check identities changed; guest source/recipe/oracle/product stayed identical.

Fresh post-fix canonical normal/actual ASan gates passed in13.040s/10.635s (local
concurrent review load; no benchmark claim). A real baseline configured build then
upgraded through the canonical command and two-consumer proof, recorded in
`build/upgrade-proof.json`. The first reproduction preserved old source mtimes with
copy2 and correctly failed linking against its old library; fresh checkout mtimes
fixed the reproduction setup. No production workaround for that test setup was added.
