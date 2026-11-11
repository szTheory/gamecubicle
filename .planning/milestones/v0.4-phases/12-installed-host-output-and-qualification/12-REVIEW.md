---
phase: 12-installed-host-output-and-qualification
reviewed: 2026-11-11T02:16:01Z
depth: standard
files_reviewed: 10
files_reviewed_list:
  - README.md
  - consumer/main.c
  - docs/homebrew-profile.md
  - docs/qualification.md
  - fixtures/original-sum.json
  - fixtures/surface/admission.json
  - tests/surface_controls.py
  - tools/build_surface.py
  - tools/check.py
  - tools/package_check.py
findings:
  critical: 0
  warning: 0
  info: 0
  total: 0
  necessity: 0
status: clean
---

# Phase 12: Code Review Report

**Reviewed:** 2026-11-11T02:16:01Z  
**Depth:** standard  
**Files Reviewed:** 10  
**Status:** clean

## Summary

The initial review found WR-01: an early canonical failure could leave the old retained PGM after clearing its package proof. Focused re-review of commit `7b223a2` confirms canonical startup now removes that artifact with the other receipts, and the added isolated control exercises the forced early-failure path. The original-sum admission hash matches the updated checker source. The parent reports the configured normal and actual ASan/UBSan gates passed after the fix; they were not rerun during this focused review. No current findings remain.

## Narrative Findings (AI reviewer)

No open findings.

### Resolved WR-01: Canonical startup could leave a retained PGM without its current proof

**Original severity:** WARNING  
**File:** `tools/check.py:727-731`  
**Original issue:** A failed canonical rerun could invalidate `package-proof.json` but leave the PGM from the previous run.  
**Resolution:** `canonical()` now unlinks `installed-surface.pgm` before routing or other validation can fail. The new `canonical_startup_refusal()` control seeds all four prior receipts/artifacts, forces the routing check to fail, prevents process launch, and verifies all four were removed; monkeypatches are restored in `finally`. The updated original-sum source hash matches `tools/check.py`.

## Necessity Review

No necessity findings. The reviewed guards and validations operate on caller files, guest execution results, package artifacts, or qualification evidence and protect reachable inputs or trust boundaries.

---

_Reviewed: 2026-11-11T02:16:01Z_  
_Reviewer: the agent (gsd-code-reviewer)_  
_Depth: standard_
