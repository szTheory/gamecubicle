---
phase: 06-installed-homebrew-route-and-scoped-qualification
plan: "01"
subsystem: integration
requires: [phase-4-dol, phase-5-elf-allocation]
provides: [installed-relocated-three-route-proof, complete-package-freshness, public-qualified-reproduction]
affects: [milestone-v0.2-audit]
key-files:
  created: []
  modified: [consumer/main.c, tools/package_check.py, tools/check.py, fixtures/original-sum.json, README.md, docs/qualification.md, docs/homebrew-profile.md]
requirements_completed: [PKG-04, PKG-05, TEST-07, DOC-02]
metrics:
  tasks_completed: 3
  dependencies_added: 0
---
# Phase 6 plan 1 outcome

An independently copied two-file C consumer now executes synthetic/DOL/ELF through the
actual installed public header/archive before and after prefix relocation, with old
prefix absent. Caller-owned input copies are independently hash-checked outside producer,
consumer and prefix trees. Both formats reproduce literal startup/caps/21-21/decoy/idle
and reset behavior with no producer test or generated headers included by the adopter.

## Production commits and fresh evidence

- 66855d2: installed-route tracer. The initial canonical run failed specifically with
  missing consumer semantic output because the old adopter emitted only the synthetic
  line. Full mode then passed all3 routes at both prefixes, retaining old noarg behavior.
- 3113092: exact missing/wrong-format exit2/marker/partial-output controls for both formats;
  reader0/512/513 boundaries; complete18-name package evidence and exact admitted fixture,
  actual archive/header identities; malformed/duplicate/incomplete/swapped-map controls;
  actual stale/missing consumer/doc/workflow/config/fixture refusal. A matching-digest
  receipt with a no-op command still refuses the regression-routing mismatch. Unexpected
  core failures/assertions/crashes cannot satisfy intended input-failure controls.
- c32e435: public README/profile/qualification now match actual local integration and
  distinguish the512-byte example reader from the32MiB core contract, project-built
  original fixtures from external producer/runtime compatibility, and local from hosted
  or hardware evidence. Exact per-run numbers stay in receipts/this summary to avoid a
  self-invalidating prose timing/hash/retest loop.

After the last production edit, the final commands executed were:

```sh
actionlint .github/workflows/check.yml
node "$HOME/.codex/gsd-core/bin/gsd-tools.cjs" run-with-timeout 600 -- bash -c 'python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers'
git diff --check
```

Exit0 for syntax, both canonical lanes and whitespace. Exact CTest/native evidence remains
four test entries with12legacy/18homebrew/4allocation/10host inventories, actual normal and
private sanitizer compilation/linkage/execution, strict reports, all fixture negatives and
both bounded campaign records. Normal archive/private-symbol/install exclusions remain
required. No remote/provider exists and no hosted run or timing was observed.

## Measured local critical path

| Stage seconds | Normal | ASan/UBSan |
|---|---:|---:|
| configure_seconds | 0.316 | 0.304 |
| build_seconds | 0.218 | 0.180 |
| native_controls_seconds | 1.445 | 3.372 |
| package_seconds | 2.868 | 0.012 |
| total_seconds | 4.852 | 3.872 |

Normal package proof remains the largest stage because the two fresh consumer builds
prove distinct discovery/relocation boundaries. The helper records two actual consumer
builds and zero producer builds, with one install/relocation cycle. Negative source/input
controls use early refusal or the existing initial executable, adding no build. Each
canonical lane invokes one producer build, deliberately compiling the private core variant
for distinct allocation evidence. The sanitizer lane has no duplicate package proof. No
cache, concurrency, matrix, dependency, remote setup, upload or publication was added.

## Receipt scope and review handoff

The18 exact package evidence identities cover the original8 plus each initial/relocated
DOL+ELF result, two fixture identities and four specific input controls. Archive/header
values equal current tested producer inputs; fixture maps equal independently admitted
products. Relevant workflow/config/doc/consumer/source/tool/test/artifact hashes are
mandatory and stale/missing evidence cannot retain a pass receipt. Checks never auto-admit;
reviewed legacy admission changed source identity only, preserving original bytes/oracle/
rights/commands. Exact current hashes remain in the receipts/admission artifacts.

Independent code/security/goal review and cross-phase audit follow this execution summary.
Earlier enduring DOL/ELF guarantees must be rechecked before refreshing historical report
fingerprints after integration changes. All19 selected requirements have implementation
and automated evidence; final milestone completion still depends on these parent gates.
No human UAT is needed for selected observable contracts. Hardware, external producer/
C/EABI/libogc, retail boot/devices/cycles, hosted/other-host qualification, license/visibility/
publication/release and a later milestone remain explicitly unselected/unqualified.

## Self-Check: PASSED

All three production commits exist; final syntax and meaningful canonical regression
commands passed after the final edit. Current complete receipts and public docs exist.
No user action is needed; continue independent review, verification and milestone audit.
