---
phase: "18"
slug: "input-driven-compiled-guest-and-installed-evidence"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-12-01"
---

# Phase 18 — Validation Strategy

> Full detail: Validation Architecture in 18-RESEARCH.md (requirement-to-check map, wave table).

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | CTest C executables (`si_guest_api` 10 cases, forms/time/video suites), Python tools (`si_reference.py`, `build_si.py`, `si_mutants.py`, `package_check.py`), canonical gate `tools/check.py` (one more admission in this phase only) |
| **Full suite command** | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |

## Sampling Rate

- After every task commit: targeted ctest and tool self-tests
- After every wave: one normal canonical lane (green at every commit; stages land only by marker commits)
- Phase close: both lanes three times plus one serial each; milestone cost bound (baseline minima 18.48 s / 21.70 s + 8 s) on the gated -j4 lane with >= 5 interleaved runs and load recorded

## Requirement-to-Check Map

| Requirement | Check |
|-------------|-------|
| GUEST-01 | `build_si.py --check`/`--self-test`, admission digest binding, literal oracle committed before product |
| GUEST-02 | `si_guest_api` ten cases + four exit-42 controls vs literal tape |
| ORACLE-02 | oracle `--check tests/si_guest_api.c`, `--tape-digest`, labeling/source-reading log doc gate |
| PKG-01 | installed/relocated consumers `--pad` route: 15 enrolled evidence names, receipt `pad_output` |
| PKG-02 | stage 18m mutant campaign (8 mutants + unmutated control), inventories, cost bound |
| PKG-03 | `docs/si-deviations.md`, qualification, libfuturo headings and phrases (docs gate) |
| DEBT-01 | `consumer_guest_time`, libfuturo phrase gate, probe self-test enrollment |

## Wave 0 Requirements

- [ ] 18-00 SEAM-02 amendment: OUTBUF-arming fix in the deciding guest, pinned re-probe (compile 2 of 3), `probe_si.py --check` green with the amended pins
- [ ] guest model/oracle amendment, forms (bclr BO12, rlwimi, stwux) with independent vectors
- [ ] `tools/build_si.py`, draft `fixtures/si/` admission; second check.py admission before any landing

## Manual-Only Verifications

All phase behaviors have automated verification; hosted CI and physical hardware are unavailable and stated as limits.

## Validation Sign-Off

- [ ] `nyquist_compliant: true` set after close

**Approval:** pending

## Second admission

admission_edit_commit: db4efcbc552cb0e15fb24bcb85abd55bcf6ebdf3
admission_commit: 9a6879f0cde5c294544effcf4859cc0f725bc080

- Rehearsal in a scratch copy of the whole tree (green in both lanes with `si_stages_landed` 16a, 16b, 17):
  `REHEARSAL_RED_PIN_MISSING` gave `FAIL: SI stage set differs from the pin: landed ['16a', '16b', '17'] pinned ['16a', '16b']`;
  `REHEARSAL_RED_PIN_EXTRA` (stub `tools/si_mutants.py` lands 18m) gave `FAIL: SI stage set differs from the pin: landed ['16a', '16b', '17', '18m'] pinned ['16a', '16b', '17']`.
- Edit commit: tools/check.py and fixtures/si-stages.txt only; the admission commit changes `source_sha256` only (the incidental `reference_tools.python` rewrite 3.14.4 to 3.15.2 was reverted). No canonical lane ran between the two commits.
- Post-admission totals, all green with stages 16a, 16b, 17 (wall seconds, host load average before to after; load was elevated by other host activity): round 1 normal 12 s, sanitizers 12 s; round 2 normal 14 s, sanitizers 12 s; round 3 normal 14 s, sanitizers 12 s; serial normal 21 s, serial sanitizers 28 s. Load averages ran 4.9 to 9.7 (see build-phase18/18-04-post-runs.log).
- tools/check.py and fixtures/original-sum.json are frozen for the rest of v0.6.
