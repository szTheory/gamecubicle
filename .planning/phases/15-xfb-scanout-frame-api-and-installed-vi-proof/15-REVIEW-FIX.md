---
phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
fixed_at: 2026-11-25T17:14:30Z
review_path: .planning/phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-REVIEW.md
iteration: 1
findings_in_scope: 2
fixed: 2
skipped: 0
status: all_fixed
---

# Phase 15: Code Review Fix Report

**Fixed at:** 2026-11-25T17:14:30Z
**Source review:** .planning/phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 2 (`fix_scope: critical_warning`: WR-01 and WR-02; the five Info findings are out of scope)
- Fixed: 2
- Skipped: 0

Verification ran in the main checkout, because `workflow.use_worktrees` is `false`, so no worktree was created.
The enrollment and its admission were also rehearsed first in a scratch copy outside the repository. That copy is
gone after this run and is not reproducible from the repository. The numbers below come from the main checkout.

## Fixed Issues

### WR-02: `build_vi.py` validators subscript the oracle unchecked, so malformed input escapes as a raw traceback

**Files modified:** `tools/build_vi.py`, `docs/qualification.md`, `docs/homebrew-vi-profile.md`
**Commit:** 5fdea21
**Applied fix:**
- New `oracle_shape()`, called first in `check_product`, refuses a non-object oracle and a missing or mistyped
  `entry`, `palette_address`, `mailbox_address`, `palette_words`, `mailbox_words`, `xfb_a` or `xfb_b` (with
  `virtual` and `bytes` as exact `int`) with `vi oracle shape: <key>`. The old standalone dict check in
  `expected_admission` moved into it.
- `strict()` maps a parser `RecursionError` to `vi JSON nesting`. I found this second escape while probing: a
  well-formed but deeply nested JSON document under the 1 MiB text limit crashed every strict reader.
- The `__main__` handler now includes `SelfTestFailure`, so a failed control exits 1 with `VI_PROOF_FAIL: <reason>`.
  I did not add `KeyError`, `TypeError` or `IndexError` to the tuple, because shape validation removes their cause
  and catching them would hide real programming errors.
- `refused()` reports any non-`ValueError` exception from the validator as a failed control (`validator crashed
  with <type> instead of refusing`) instead of crashing the self-test.
- Five new cases take `--self-test` from 20 to 25: a deleted nested key (`xfb_b.virtual`, the reviewer's
  reproduction), a deleted top-level key, a mistyped value, a non-object oracle and a 1,000,000-byte nested document.
  The two documents that cite the count say 25.
- Negative control: before the fix, the new cases made the self-test report `validator crashed with KeyError ...` and
  exit 1 with a raw traceback. After it, all 25 pass. A scratch tree with `xfb_b.virtual` deleted now prints
  `VI_PROOF_FAIL: vi oracle shape: xfb_b` and exits 1.

### WR-01: The 20-case `build_vi.py --self-test` is claimed as evidence but never run by the gate

**Files modified:** `tools/check.py`, `fixtures/original-sum.json`, `docs/qualification.md`, `docs/homebrew-vi-profile.md`
**Commit:** 7fb80f3
**Applied fix:**
- New `vi_self_test_stage()` runs `python3 -I tools/build_vi.py --self-test` beside the video reference stage in
  `canonical()`, so both lanes run it. It requires exit 0, an empty stderr and exactly one line, `VI_SELFTEST_PASS
  cases=25`. The count is pinned (`VI_SELF_TEST_CASES = 25`) so a dropped refusal case is caught. It is recorded in
  `check-report.json` as `vi_self_test` with a `vi_self_test_seconds` timing (about 0.17 s) and printed as one more
  PASS line.
- `vi_self_test_controls()` follows the `video_reference_controls` style. Validator-only controls refuse counts 0,
  24 and 26, empty output, stderr noise, a nonzero exit, an extra line and another mode's marker. Two real-run
  controls use an isolated copy of the tool. One has `equal()` changed to accept everything, which is the
  regression the finding describes. `--check` still passes on that copy, but `--self-test` must fail with `VI_PROOF_FAIL: source_byte:
  planted drift was accepted`. The other points at a missing script.
- Admission: after the `check.py` edit I ran exactly one `python3 tools/check.py --admit`. The diff of
  `fixtures/original-sum.json` is the `source_sha256` key only, from `59c38f4b...` to `e6d6f6c3...`, and equals the
  SHA-256 of the committed `tools/check.py`. The rehearsal produced a byte-identical file. No canonical run occurred
  inside the red window. It was committed together with the edit, so no commit on the branch is red.
- Both documents now say the canonical lanes run the self-test.

## Gate results

| Run | Result |
|-----|--------|
| `python3 tools/check.py --build-dir build` | exit 0, 11/11 CTest, 16.7 s wall |
| `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | exit 0, 11/11 CTest, 21.3 s wall |
| `python3 -I tools/build_vi.py --self-test` | `VI_SELFTEST_PASS cases=25` |

## Timeout re-measurement (not reproduced, timeout unchanged)

The reviewer saw `video_api` hit its 26 s CTest `TIMEOUT` under ASan/UBSan (39 s run directly) on a loaded host.
I re-measured on this host, where the load average was 4.9 to 7.2 on 18 cores (CPU-bound but not oversubscribed):

| Measurement | Time | Share of the 26 s limit |
|-------------|------|-------------------------|
| sanitizer binary run directly, three runs | 4.87, 4.87, 4.99 s | about 19% |
| sanitizer lane through CTest (scratch rehearsal, then repo) | 4.61 s, 4.71 s | about 18% |
| normal build run directly and through CTest | 1.65 s, 1.61 s | about 6% |

This is far below the 70% threshold, so I did not change the `TIMEOUT 26` in `CMakeLists.txt`. The recorded
6.1 to 6.5 s in its comment is now conservative. The reviewer's 39 s is about eight times a quiet-host run, which
points to host contention rather than a slow test. The gate fails closed on a timeout, never falsely green. The residual risk is a spurious red on a
heavily contended machine, not a missed defect. A raise would need a reproduction under comparable load. A
documented multiple would be four times 39 s, about 156 s.

## Skipped Issues

None.

## Out of scope (left in 15-REVIEW.md)

IN-01 to IN-05 (including the necessity note on `&& m->video`) were not attempted under `fix_scope: critical_warning`.
IN-03 touches `tools/build_vi.py`, which this run edited, and its unused `import os` is still present.
`CMakeLists.txt` is unchanged, including the IN-04 `DEPENDS` list and the `video_api` timeout.

---

_Fixed: 2026-11-25T17:14:30Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
