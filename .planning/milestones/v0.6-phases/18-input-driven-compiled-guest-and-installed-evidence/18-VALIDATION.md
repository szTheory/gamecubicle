---
phase: "18"
slug: "input-driven-compiled-guest-and-installed-evidence"
status: validated
nyquist_compliant: true
wave_0_complete: true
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

- [x] 18-00 SEAM-02 amendment: OUTBUF-arming fix in the deciding guest, pinned re-probe (compile 2 of 3), `probe_si.py --check` green with the amended pins
- [x] guest model/oracle amendment, forms (bclr BO12, rlwimi, stwux) with independent vectors
- [x] `tools/build_si.py`, draft `fixtures/si/` admission; second check.py admission before any landing

## Manual-Only Verifications

All phase behaviors have automated verification; hosted CI and physical hardware are unavailable and stated as limits.

## Validation Sign-Off

- [x] `nyquist_compliant: true` set after close

**Approval:** validated at the 18-11 close

## Second admission

admission_edit_commit: db4efcbc552cb0e15fb24bcb85abd55bcf6ebdf3
admission_commit: 9a6879f0cde5c294544effcf4859cc0f725bc080

- Rehearsal in a scratch copy of the whole tree (green in both lanes with `si_stages_landed` 16a, 16b, 17):
  `REHEARSAL_RED_PIN_MISSING` gave `FAIL: SI stage set differs from the pin: landed ['16a', '16b', '17'] pinned ['16a', '16b']`;
  `REHEARSAL_RED_PIN_EXTRA` (stub `tools/si_mutants.py` lands 18m) gave `FAIL: SI stage set differs from the pin: landed ['16a', '16b', '17', '18m'] pinned ['16a', '16b', '17']`.
- Edit commit: tools/check.py and fixtures/si-stages.txt only; the admission commit changes `source_sha256` only (the incidental `reference_tools.python` rewrite 3.14.4 to 3.15.2 was reverted). No canonical lane ran between the two commits.
- Post-admission totals, all green with stages 16a, 16b, 17 (wall seconds, host load average before to after; load was elevated by other host activity): round 1 normal 12 s, sanitizers 12 s; round 2 normal 14 s, sanitizers 12 s; round 3 normal 14 s, sanitizers 12 s; serial normal 21 s, serial sanitizers 28 s. Load averages ran 4.9 to 9.7 (see build-phase18/18-04-post-runs.log).
- tools/check.py and fixtures/original-sum.json are frozen for the rest of v0.6.

## Phase close

Series measured on the final tree (HEAD at the stage 18 landing plus planning records only), headless, host with other
user activity, `-j4` = min(4, 18 cpus) on the gated rounds; receipts `build-phase18/close-*.json`, uptime lines in
`build-phase18/close-load.txt` (one before and one after each run, 32 lines including the two landing runs). Totals,
native-control and package seconds are truncated to two decimals; load is the one-minute average before to after.

| Run | Lane kind | Total (s) | Native controls (s) | Package (s) | Load before to after |
|-----|-----------|-----------|---------------------|-------------|----------------------|
| cold normal | not gated, -j4 | 61.74 | 48.37 | 8.02 | 8.00 to 6.53 |
| cold sanitizer | not gated, -j4 | 54.96 | 50.21 | 0.00 | 6.53 to 5.97 |
| warm 1 normal | gated -j4 | 18.38 | 4.48 | 8.61 | 5.97 to 6.38 |
| warm 1 sanitizer | gated -j4 | 17.50 | 12.26 | 0.00 | 6.38 to 8.76 |
| warm 2 normal | gated -j4 | 18.05 | 4.32 | 8.54 | 8.76 to 7.92 |
| warm 2 sanitizer | gated -j4 | 17.90 | 12.75 | 0.01 | 7.92 to 7.40 |
| warm 3 normal | gated -j4 | 19.03 | 4.31 | 8.16 | 7.40 to 6.91 |
| warm 3 sanitizer | gated -j4 | 17.63 | 12.56 | 0.00 | 6.91 to 8.20 |
| warm 4 normal | gated -j4 | 21.86 | 4.95 | 11.21 | 7.94 to 8.46 |
| warm 4 sanitizer | gated -j4 | 19.38 | 13.32 | 0.00 | 8.46 to 8.37 |
| warm 5 normal | gated -j4 | 24.19 | 4.72 | 14.10 | 8.37 to 7.89 |
| warm 5 sanitizer | gated -j4 | 19.94 | 13.83 | 0.01 | 7.89 to 9.50 |
| serial normal | not gated, -j1 | 30.83 | 12.08 | 8.36 | 9.50 to 7.33 |
| serial sanitizer | not gated, -j1 | 49.08 | 41.62 | 0.00 | 7.33 to 15.87 |

close_normal_min_total_seconds: 18.05
close_sanitizer_min_total_seconds: 17.50

- Gated warm minima over five interleaved rounds against the bound: normal 18.05 s at most 26.48 s (baseline minimum 18.48 s plus 8 s), sanitizer 17.50 s at most 29.70 s (baseline minimum 21.70 s plus 8 s). Both within bound; no lever was needed.
- Not gated, measured and reported (cache-miss cold campaign and the serial fallback lane):
  - cold: normal 61.74 s, sanitizer 54.96 s
  - serial: normal 30.83 s, sanitizer 49.08 s

close_cold_normal_total_seconds: 61.74
close_cold_sanitizer_total_seconds: 54.96
close_serial_normal_total_seconds: 30.83
close_serial_sanitizer_total_seconds: 49.08

The serial sanitizer run (49.08 s) and both cold runs (61.74 s and 54.96 s) are above the 29.70 s and 26.48 s bounds; they are not gated and are reported as measured. The cold cost is stated as a known limitation in `docs/qualification.md`. Rounds 4 and 5 normal ran slower (21.86 s and 24.19 s, package phase 11.21 s and 14.10 s) while host load was 8 to 9; the gate uses the minimum by design.

Every close receipt (cold, five warm, serial, both lanes) lists `si_stages_landed` `["16a","16b","17","18","18g","18m"]`, `si_inventories` si_api 6, si_transfer_api 6, pad_api 13, si_guest_api 10, nine `si_mutants` outcomes (control passed, eight detected), a positive probe self-test count, and for the normal lane 65 package names with `pad_output` equal to the oracle tape digest.

Pin comparison: `fixtures/si-stages.txt` holds 16a, 16b, 17, 18, 18g, 18m, equal as a set to the Phase 16 `expected_stages_phase18_close` `["16a","16b","17","18","18g","18m"]` and to every receipt.

oracle_amendment: c7c564d5749c59627beaaf3ce3a7ea5a8bca9117 rule: the guest-test wrong partition counts its calls from the previous cut (tests/pad_api.c drive_to; tools/si_reference.py split_calls), so the landing tick must use the same call sequence as guest_partition_wrong_calls.

Phase-wide checks (newly executed at close): only the declared 30 non-planning paths changed since base e0de117 (declared-edit check with its control: removing src/machine.c from the allowed set fails); src/si.h, src/vi.h, tools/probe_si.py, fixtures/si-probe start.s and link.ld, the VI tools and fixtures, and the Phase 16-17 SI tests are byte-equal to the base; fixtures/si-probe changed only in the one 18-00 re-probe commit (50bb407); exactly two commits touch tools/check.py and fixtures/original-sum.json (db4efcb, 9a6879f) and HEAD equals the 18-04 admission commit 9a6879f for both; the normal archive exports exactly the pre-phase symbol list; the oracle commits (including c7c564d, the only one after the first guest-test commit 863ef08) are all model amendments and precede the product, admission and draft-test add commits and the consumer route commit.

Hosted CI was not run. Requirement coverage: GUEST-01, GUEST-02, ORACLE-02, PKG-01, PKG-02, PKG-03 and DEBT-01 are covered by the checks in the map above on the final tree.

hosted CI unavailable; -j bound measured locally only
