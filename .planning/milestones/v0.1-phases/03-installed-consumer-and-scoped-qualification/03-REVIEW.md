---
phase: 03-installed-consumer-and-scoped-qualification
reviewed: 2026-11-10T06:24:50Z
depth: standard
files_reviewed: 11
files_reviewed_list:
  - .github/workflows/check.yml
  - CMakeLists.txt
  - README.md
  - cmake/GameCubicleConfig.cmake.in
  - consumer/CMakeLists.txt
  - consumer/main.c
  - docs/qualification.md
  - docs/synthetic-profile.md
  - fixtures/original-sum.json
  - tools/check.py
  - tools/package_check.py
findings:
  critical: 0
  warning: 1
  info: 0
  total: 1
  necessity: 0
status: fixed
---

# Phase 03: Code Review Report

**Reviewed:** 2026-11-10T06:24:50Z  
**Depth:** standard  
**Files Reviewed:** 11  
**Status:** issues_found

## Summary

Reviewed the Phase 3 package export and install rules, standalone consumer,
package and canonical-check helpers, workflow, fixture update, and user-facing
qualification claims. The CMake package and consumer path are coherent, and the
relocated consumer checks the actual compiled header and imported archive. The
local normal and ASan/UBSan canonical checks passed, as did `actionlint` for the
workflow. One warning remains: the package helper can issue a pass using stale
producer evidence when invoked directly against a reused build directory.

## Warnings

### WR-01: Package helper accepts stale producer evidence

**File:** `tools/package_check.py:55-69`

**Issue:** The freshness test only requires the CTest XML timestamp to be at
least as new as `libgamecubicle.a`; it does not bind the test report to the
archive or current implementation sources. The script exposes a direct CLI, so
it can pass against a reused build after source changes. I reproduced this in an
isolated copy: after a normal canonical run, I changed the source capability
mask in `src/machine.c` to `0` without rebuilding, then ran
`python3 tools/package_check.py --build-dir ...`. It still emitted
`PACKAGE_PROOF_PASS` using the old archive and CTest report. Also, the old proof
receipt is removed only after reading `CMakeCache.txt` (line 58), so an early
failure can leave a prior pass receipt in place. The canonical `tools/check.py`
path mitigates the first case by rebuilding, removing the CTest XML, and running
the tests before calling this helper; the gap affects direct helper/reused-build
use.

**Fix:** Remove `package-proof.json` before any validation. Bind the helper to a
fresh receipt produced by `tools/check.py` after the current build and CTest run;
include the tested archive hash and a digest of the relevant current sources and
header, then reject when those values differ. Alternatively, make the helper
non-standalone and accept those verified values only from the canonical runner.

---

_Reviewed: 2026-11-10T06:24:50Z_  
_Reviewer: the agent (gsd-code-reviewer)_  
_Depth: standard_

## Fix disposition

WR-01 fixed in the reviewed scope. The canonical runner clears prior receipts
before work and writes producer-evidence.json only after current build, CTest and
negative controls pass. The package helper removes its old pass receipt first,
then requires exact source/header/build-configuration/archive/test-executable/
test-report digest agreement. Canonical mutation controls reject missing,
malformed and changed source/header/archive/report/executable receipts.

Root verification: an isolated real canonical build followed by a source edit
without rebuilding now specifically fails with `producer evidence missing or
stale`; the prior package receipt is absent. Removing the cache after planting
a prior pass receipt also fails with that receipt removed. Both normal and
ASan/UBSan canonical commands, actionlint and diff whitespace checks pass after
the fix. Original finding above remains as historical independent review evidence;
this disposition records root remediation, not a claim of a second source review.
