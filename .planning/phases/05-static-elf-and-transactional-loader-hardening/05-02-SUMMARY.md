---
phase: 05-static-elf-and-transactional-loader-hardening
plan: "02"
subsystem: verification
requires: [05-01-static-elf]
provides: [private-allocation-failure-proof, noallocation-reset-evidence, normal-private-exclusion]
affects: [phase-6-installed-qualification]
key-files:
  created: [src/test_alloc.h, tests/allocation_api.c]
  modified: [src/machine.c, CMakeLists.txt, tools/check.py, tools/package_check.py, fixtures/original-sum.json, docs/homebrew-profile.md, .planning/config.json, .planning/AUTONOMY.md]
requirements_completed: [LIFE-01, LIFE-02, SAFE-05, TEST-05]
metrics:
  tasks_completed: 2
  dependencies_added: 0
---
# Phase 5 plan 2 outcome

A separate noninstalled target compiles the actual core sources under a private allocation
macro. Production native tests and consumers continue linking the normal core. The private
four-case report proves every actual ownership allocation failure, cleanup, complete live
and future-reset preservation, allocation-free reset/inspect and independent instances.
No fault policy/control is present in normal installed artifacts.

## Production commits and executed evidence

- 53a8a2b: private constructor/replacement allocation seam and tests. First constructor test
  failed because the selected failure did not exist; the same test then passed. Each of
  three constructor allocations and the single replacement allocation is failed for both
  formats, with N+1 succeeding. Invalid content allocates nothing and retains precise status.
  Replacement crosses both prior/candidate formats and partial/unsupported/data/fetch states;
  full RAM/registers/profile/caps/faults and reset compare against an uninjected control.
  Outstanding owned allocations return to baseline/zero; actual sanitizers check cleanup.
- 5907bfe: exact allocation/normal/homebrew/host reports and fresh source/artifact controls,
  actual normal/private compile and parsed-global-symbol boundary, install-file exclusion,
  four-test CTest/JUnit inventory and meaningful CMake regression routing.

The final meaningful regression gate executed after the last production edit:

```sh
node "$HOME/.codex/gsd-core/bin/gsd-tools.cjs" run-with-timeout 600 -- bash -c 'python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers'
git diff --check
```

It exited0. Both lanes required native12, homebrew18, allocation4 and host10 inventories.
All actual normal/private core compilation and all three native executable links/runs had
sanitizer flags in the instrumented lane. Macro controls were confined to the private test
targets; the configured local nm parser found all three intended defined-global controls in
only the private archive, none in normal/public/install artifacts. A changed private-header
and missing variant/archive executable probe refused before consumer builds and removed old
pass receipts. The normal lane retained two fresh synthetic consumers and zero helper
producer builds; new-route installed execution remains phase6.

## Measured local workflow cost

| Stage seconds | Normal | ASan/UBSan |
|---|---:|---:|
| configure_seconds | 0.436 | 0.431 |
| build_seconds | 0.638 | 0.647 |
| native_controls_seconds | 1.875 | 4.328 |
| package_seconds | 2.977 | 0.009 |
| total_seconds | 5.933 | 5.420 |

One build invocation now builds the normal core and the deliberate private source variant;
that duplicate compilation gives distinct failure-injection evidence and does not replace
normal-library checks. Canonical normal orchestration invokes one positive package proof,
with exactly two fresh consumers and no helper producer rebuild. No speculative cache,
matrix/concurrency/dependency or hosted measurement is introduced.

## Workflow correction and limits

Inspection of installed GSD regression routing showed an unrecognized CMake project would
fall back to `true`. Configure workflow.test_command to the actual normal+sanitizer canonical
commands and record the cause in AUTONOMY.md. This supported reversible workflow fix adds
meaningful regression evidence and no owner gate or new test dependency. The final gate
ran those commands under the existing600-second default; it did not run a no-op.

05-01 plus05-02 now implement the11 selected phase requirements; independent code/security/
goal review follows. Public docs remove the completed allocation/campaign deferrals while
retaining installed-homebrew, external producer/libogc/hardware/boot/hosted/publication limits.
The existing Unix archive/Makefiles package layout remains an explicit unqualified-host gap.

## Self-Check: PASSED

Both production commits and created files exist; normal/instrumented canonical regression,
allocation/legacy/fixture controls and normal/private symbol/install exclusion passed after
final production edits. No user action is needed; continue independent phase review.
