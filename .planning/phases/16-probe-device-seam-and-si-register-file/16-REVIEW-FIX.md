---
phase: 16-probe-device-seam-and-si-register-file
fixed_at: 2026-12-01T00:00:00Z
review_path: .planning/phases/16-probe-device-seam-and-si-register-file/16-REVIEW.md
iteration: 1
findings_in_scope: 6
fixed: 2
skipped: 4
status: partial
---

# Phase 16: Code Review Fix Report

Constraint: `tools/check.py` and `fixtures/original-sum.json` were not edited (the single reviewed
admission is spent). Verification ran in the main checkout (no worktree).

## Fixed Issues

### WR-01: SEAM-02 gate-decision hash pins are never enforced

**Files modified:** `tools/probe_si.py`
**Commit:** 4b0e141
**Applied fix:** `probe_si.py --check` now compares `probe_report_sha256`, `probe_elf_sha256` and
`deciding_source_sha256` from `16-GATE-DECISION.md` with the committed report, ELF and `si_guest.c`, failing with
`PROBE_SI_FAIL: SEAM-02 pin mismatch: <pin>`. New self-test case `gate_decision_pins_enforced` (tampered report, ELF,
source and pin, a missing pin, an absent decision file). Self-test is 19 cases; marker formats unchanged. The frozen
counting-rule region is byte-identical to commit aca7212. Manual negative control against a tampered decision copy
exited 1. Partial: `probe.elf` is still absent from `SI_BASE_SOURCES` (needs check.py; see below).
Status: fixed (logic change, requires human verification of the pin-set choice; `initial_probe_report_sha256` and
`freezing_commit` are not compared).

### WR-03: README and phase wording overstate poll delivery

**Files modified:** `README.md`, `docs/qualification.md`, `docs/homebrew-si-profile.md`
**Commit:** 8f3956f
**Applied fix:** Poll delivery, the read lock and the RDST rules are described as existing only behind a private test
seam, not as a public or scheduled capability. `si_reference.py --check-doc` passes (conflicts=10).

## Skipped Issues

### WR-02: marker-deletion mitigation is not mechanical
**File:** `tools/check.py:12-18`, `tools/check.py:251-264`
**Reason:** needs a check.py edit; deferred to the Phase 18 admission (recorded in `.planning/LESSONS.md`, f26f474).

### IN-01: `validate_si_hook` accepts any exit-0 hook without a pattern
**File:** `tools/check.py:547-554`
**Reason:** needs a check.py edit; deferred to the Phase 18 admission.

### IN-02: `gc_test_si_events` not enrolled in `private_symbols`
**File:** `tools/check.py:181,187`
**Reason:** needs a check.py edit; deferred to the Phase 18 admission.

### IN-03: unused parameter and redundant guards in `src/si.h`
**File:** `src/si.h:226-229,303,112`
**Reason:** skipped by instruction (judgment; necessity finding).

## Verification

- `python3 tools/check.py --build-dir build`: pass; `si_stages_landed` ['16a', '16b'].
- `python3 tools/check.py --build-dir build-sanitizers --sanitizers`: pass; `si_stages_landed` ['16a', '16b'].

---

_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
