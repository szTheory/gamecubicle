---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 01
subsystem: gate-tooling
tags: [gate, preflight, admission, baseline]
requires: []
provides:
  - repointed archived gate-decision path (4 sites)
  - "--preflight / --preflight-probe and preflight_controls() in tools/check.py"
  - 19-BASELINE.md post-repair warm minima
affects: [19-02, 19-06, 19-10, 19-13]
tech-stack:
  added: []
  patterns: [derived path-existence preflight with negative controls inside canonical]
key-files:
  created:
    - .planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-BASELINE.md
  modified:
    - tools/check.py
    - tools/build_si.py
    - tools/probe_si.py
    - CMakeLists.txt
    - fixtures/original-sum.json
    - .planning/LESSONS.md
key-decisions:
  - "Repoint to the archived v0.6 decision path rather than copy it into fixtures (public-artifact rule)"
requirements-completed: [GATE-01]
duration: 40min
completed: 2026-12-02
status: complete
actuals:
  tokens: 14000
  tasks: 3
  commits: 3
plan_head_before: 41fe2d55343c7092003eb5eb247f6cceeaef431b
plan_head_after: 968bcc3378db050fe10d59231b8e0f41fa5f7dfd
commits: 3
---

# Phase 19 Plan 01: Gate repair Summary

The canonical gate is green again on both lanes after repointing the archived 16-GATE-DECISION.md path in four files, with a seconds-long `--preflight` and its missing-path controls added to `tools/check.py`.

## Commits
- 0bef701 repoint build_si.py, probe_si.py, CMakeLists.txt
- c26e8ce check.py repoint, --preflight, controls, single admission
- 968bcc3 LESSONS rule and 19-BASELINE.md

## What was done
- Task 1: three files repointed; probe check, probe self-test and build self-test pass offline; no fixture/include/src/tests change.
- Task 2: `SI_GATE_DECISION` repointed; `--preflight` (about 0.05 s) derives its set from the SI gate decision, base sources, landed stage sources, CMake DEPENDS tokens, GATE-DECISION literals in the three tools and tools run by check.py. `--preflight-probe PATH` adds a path; the old pre-archive path and a nonexistent path both exit 1 with `FAIL: preflight missing path: <path>`. `preflight_controls()` (real tree accepted; missing base source, missing DEPENDS file, old pre-archive path built from parts, unreadable path rejected) runs inside `canonical()` after the pin checks, and the real preflight runs at its very start. `--admit` ran once; the diff is the `source_sha256` line only (live python version line restored by hand as the plan prescribes). Both lanes passed (exit 0, status passed).
- Task 3: LESSONS section added; six interleaved warm rounds recorded (normal minimum total 17.57 s, sanitizer 16.36 s, at host load 5.7 to 8.2).

## Deviations from Plan
**1. [Rule 1 - Bug] Preflight scan false positives.** The first derivation regexes matched deliberate-absent control strings inside check.py itself (`tools/absent.py`, the old path literal). Narrowed the tool scan to `ROOT / "tools/x.py"` forms and built the old-path control string in parts. Fixed before the admission; no other effect.

The baseline load was higher than a quiet machine (5.7 to 8.2), so the recorded minima are upper bounds; noted in the file.

## Known Stubs
None.

## Threat Flags
None.

## Self-Check: PASSED
Commits 0bef701, c26e8ce, 968bcc3 are ancestors of HEAD; 19-BASELINE.md exists; admission digest equals sha256 of tools/check.py.
