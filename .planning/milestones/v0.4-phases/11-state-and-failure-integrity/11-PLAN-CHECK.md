## VERIFICATION PASSED

**Phase:** State and failure integrity
**Plans verified:** 1
**Status:** All checks passed

### Coverage Summary

| Requirement | Plans | Status |
|-------------|-------|--------|
| FB-04 — independent instruction edges and atomic refusals | 01 | Covered by Task 2 |
| FB-05 — complete state, continuation, reset, ownership and isolation | 01 | Covered by Task 1 and the canonical legacy suites |
| FB-06 — reason-specific semantic, admission and evidence failures | 01 | Covered by Tasks 2–3 |

### Plan Summary

| Plan | Tasks | Files | Wave | Status |
|------|-------|-------|------|--------|
| 01 | 3 | 7 | 1 | Valid |

The plan's three tasks map directly to the three requirements. The actions specify the eleven native cases and ten controls, preserve the existing nine-native/six-control inventories, and bind exact normal and actual ASan/UBSan evidence to current reports and copied-tree freshness checks. The single plan has no cross-plan dependency or same-wave race. Its estimate is 26,000 tokens against a 100,000-token budget; confidence is low because there are no calibrated phase actuals, while its task and file counts remain within the stated limits.

Context decisions are honored: full state includes CTR, terminal behavior and the owned future-reset image; vectors remain independent hand-word cases; the admitted producer, guest bytes and public contract remain fixed; no new lane, dependency, producer run, consumer build or deferred graphics work is introduced. The architectural responsibility map, existing file patterns, project canonical check command and validation plan align with the tasks. Research open questions state that none change scope and leave only bounded implementation checks.

The surface negative markers are checked by `tests/surface_controls.py` in the `surface_controls` CTest row consumed by `tools/check.py`, so the exact luma, chroma, short-work and guest-fault expectations reach both canonical gates. The old short-budget markers in `tools/check.py` apply to separate compiled and legacy homebrew controls and need no change for this surface work.

**No plan issues found.** Plans are ready for execution.
