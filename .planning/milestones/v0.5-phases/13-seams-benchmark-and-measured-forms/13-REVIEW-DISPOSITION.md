# Phase 13 code review disposition

Source: `13-REVIEW.md` (standard depth, 17 files; 0 critical, 5 warning, 6 info). Fix report:
`13-REVIEW-FIX.md` (iteration 1, one commit per finding, local only). A second re-review pass was
not run; the fixes are covered by their own negative controls, a producer-guard mutation sweep
(19 of 19 killed), a real offline `probe_vi.py --rebuild`, and both canonical gates green.

| Finding | Severity | Disposition | Evidence |
|---------|----------|-------------|----------|
| WR-01 containment guard compared path strings | Warning | fixed (f4cb506) | identity-based check; symlink-alias and case-variant self-test cases in producer and bench |
| WR-02 probe link diagnostic leaked a path with a space | Warning | fixed (e012613) | literal substitution then fail-closed; spaced-path self-test case |
| WR-03 compiler environment was a denylist | Warning | fixed (db01bee) | allowlist environment; self-test case; real rebuild with hostile ZIG_LIB_DIR/ZIG_LIBC/DYLD set |
| WR-04 producer self-test lacked supply-chain controls | Warning | fixed (b97c521) | 22 to 42 cases; 19 of 19 guard-deletion mutants killed |
| WR-05 independent derivation ran in no gate | Warning | fixed (16a0cc6) | `forms_reference.py` check and self-test run as a canonical stage; one-field re-admission |
| IN-01 dead Rc test in `lwzx` (pre-existing) | Info | open | out of fix scope; behavior-neutral |
| IN-02 docs say "forty" neighbouring forms, there are 44 | Info | open | doc wording |
| IN-03 unused include and import | Info | open | cosmetic |
| IN-04 probe decoder-table labels (rfi XO, FPU primary set, stwcx. width) | Info | open | mislabel only; committed verdict unchanged since unclassified words fail the cut |
| IN-05 unlinked check path reports `forms_verified_by: rebuild` | Info | open | reporting nuance |
| IN-06 acquire leaves partial directories if private-dir creation fails midway | Info | open | local tool robustness |

WR-01 and WR-02 change guard logic; both carry executed negative controls rather than a human check.
Carry-forward note: `build_surface.py` and `build_compiled.py` keep denylist compiler environments
(admitted tools; changing them needs a separate explicit admission decision).
