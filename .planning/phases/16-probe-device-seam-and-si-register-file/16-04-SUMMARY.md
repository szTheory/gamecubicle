---
phase: 16-probe-device-seam-and-si-register-file
plan: "04"
subsystem: gate
tags: [check-py, ctest-j, stage-gating, admission, enrollment]

requires:
  - phase: 16-probe-device-seam-and-si-register-file
    provides: probe_si, si_reference and the SI profile document (16-01, 16-02), baseline minima and flake probe (16-03)
provides:
  - tools/check.py with ctest -j min(4, cpu_count), GC_CTEST_SERIAL fallback and marker-gated SI stage enrollment for Phases 16-18
  - reworded frame non-claim phrase in the header, VI profile, qualification and LibFuturo note
  - single reviewed admission of tools/check.py
  - pinned landed-stage expectations for the Phase 16 and Phase 18 closes
affects: [16-05, 16-06, 16-07, 16-08, 17, 18]

actuals:
  tokens: 100000
  tasks: 2
  commits: 3
plan_head_before: 17637dbaeaf915d87366f9ce195724de8f62f63d
plan_head_after: 75a3a84891f4b1723462b9472144ab2cff264ec6

tech-stack:
  added: []
  patterns:
    - "Marker-gated stage table (a stage is landed iff its marker file exists) merged by generic helpers"
    - "Scratch-tree rehearsal of a frozen-gate edit, then identical bytes applied to the real tree"

key-files:
  created: []
  modified:
    - tools/check.py
    - fixtures/original-sum.json
    - include/gamecubicle/gamecubicle.h
    - docs/homebrew-vi-profile.md
    - docs/qualification.md
    - docs/libfuturo-fit.md
    - .planning/phases/16-probe-device-seam-and-si-register-file/16-BASELINE.md

key-decisions:
  - "Stage rows are plain dict data built by a small si_stage() helper; the table is validated at import and a malformed or red stage fails as one FAIL line, not a traceback"
  - "The 16b exit-42 marker is derived from the independent oracle tag id_word_port0 at check time (observed=0x<id> expected=0x<id+1>), not hard-coded"
  - "--admit also rewrote reference_tools.python (3.14.4 to 3.15.2); that one line was reverted by hand so the reviewed diff is source_sha256 only"
  - "Expected landed-stage sets are pinned in 16-BASELINE.md: Phase 16 close [16a, 16b]; Phase 18 close all six stages (SEAM-02 outcome within-cut)"

requirements-completed: [SEAM-04]

coverage:
  - id: D1
    description: "One batched check.py edit: ctest_jobs, SI_STAGES (16a, 16b, 17, 18, 18g, 18m), generic merge, probe_si and si_reference stages, SI headings and phrases, libfuturo-fit phrase gate, receipt keys, reworded frame phrase"
    requirement: SEAM-04
    verification:
      - kind: command
        ref: "plan Task 1 verify: direct gate functions (docs, docs_controls 24, ctest_jobs_controls 36, si_stage_controls 46, probe_si_stage, si_reference_stage, validate_private_build) and the phrase count gate"
        status: pass
    human_judgment: false
  - id: D2
    description: "Single reviewed admission changing source_sha256 only, equal to the committed check.py digest"
    requirement: SEAM-04
    verification:
      - kind: command
        ref: "plan Task 2 verify part 1 (pinned to the 3795f13 digest)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Three consecutive green runs per lane plus one GC_CTEST_SERIAL=1 run per lane; normalized receipts equal the 16-03 baseline; no stage landed"
    requirement: SEAM-04
    verification:
      - kind: command
        ref: "plan Task 2 verify part 2 (GC_CTEST_SERIAL=2 refusal, receipt inspection)"
        status: pass
    human_judgment: false
  - id: D4
    description: "Expected landed-stage sets pinned before any stage lands"
    requirement: SEAM-04
    verification:
      - kind: command
        ref: "plan Task 2 verify part 2 (pinned lines compared with the SEAM-02 outcome)"
        status: pass
    human_judgment: false

duration: "about 12 min of agent time plus background lane runs (start 2026-12-01T22:38:58Z, end 22:50Z)"
completed: 2026-12-01
status: complete
---

# Phase 16 Plan 04: Batched check.py enrollment and admission Summary

**One edit of tools/check.py now bounds canonical ctest at `-j min(4, cpu_count)` (`GC_CTEST_SERIAL=1` for serial) and enrolls every Phase 16-18 SI inventory as marker-gated data; both lanes are green three times each plus a serial control, with whole-gate time 5 to 10 s below the 16-03 minima.**

## Performance

- **Tasks:** 2 of 2 (tracer Task 1, auto Task 2)
- **Commits:** 3 (`a590cda` edit and phrase reword, `d6e10cc` admission, `75a3a84` baseline record)
- **Gate window:** the canonical gate was red from `a590cda` to `d6e10cc` by construction; no canonical run happened inside it, edited functions were called directly.

## Accomplishments

- `ctest_jobs(environ, cpus)`: unset, empty or `0` gives `max(1, min(4, cpus))`, `1` gives 1, anything else raises `GC_CTEST_SERIAL must be 1, 0, empty or unset`. `canonical()` computes it first, so `GC_CTEST_SERIAL=2` exits 1 before any generation or build. The ctest call carries `-j N` and `timeout=180`. `ctest_jobs_controls()` makes 36 assertions.
- Stage-gated enrollment. `SI_STAGES` rows as committed (marker, requires, CTest names with their case inventories, exit-42 controls, reference file, private symbols, sources and artifacts, docs, package names, hooks):

| Stage | Marker | Requires | CTest and inventory | Exit-42 controls | Other data |
|-------|--------|----------|---------------------|------------------|------------|
| 16a | tests/si_api.c | none | si_api, SI_REQUIRED (6) | exact `EXPECTED_SI_WRONG_RESULT observed=7735 expected=7736` | reference tests/si_api.c; symbols gc_test_si_set_pad, gc_test_si_state_hash; sources src/si.h, src/test_si.h, tests/si_api.c |
| 16b | tests/si_transfer_api.c | 16a | si_transfer_api, SI_TRANSFER_REQUIRED (6) | `EXPECTED_SI_TRANSFER_WRONG_RESULT observed=0x<id> expected=0x<id+1>`, id from oracle tag `id_word_port0` (0x09000000) | symbol gc_test_si_poll |
| 17 | tests/pad_api.c | 16b | pad_api, PAD_REQUIRED (13) | regex tags PAD_WRONG_RESULT, PAD_WRONG_SPLIT | profile headings Poll schedule, Host pad API and lifecycle, Rumble output; header phrases 1 and 3 |
| 18 | docs/si-deviations.md | 17 | none | none | headings in si-deviations, qualification (SI qualification, SI limits), libfuturo-fit (Input contract gaps); four SI phrases in two files; package name consumer_guest_time |
| 18g | fixtures/si/admission.json | 17 | si_guest_api, SI_GUEST_REQUIRED (10) | regex tags SI_GUEST_WRONG_BYTE, _WRONG_PORT, _SWAP_TRIGGER_CLICK, _SWAP_WORD | 15 pad package names, fixture product si.elf from fixtures/si/admission.json `product.sha256`, receipt key pad_output (equal to `si_reference.py --tape-digest`), build_si.py hooks (prepare, generate, check, self-test) |
| 18m | tools/si_mutants.py | 17 | none (SI_MUTANT_REQUIRED, 9, with unmutated_control) | none | campaign hook run outside ctest and serial; one `SI_MUTANTS_PASS {...}` line, unmutated control `passed`, every mutant `detected:<landed case>`; timeout, build_error and survived rejected; receipt key si_mutants |

  A landed stage with a missing required stage raises `SI stage order: <s> requires <r>`; a landed stage with a missing listed source raises `SI stage incomplete: <s>`. `si_stage_controls()` makes 46 assertions (no marker, 16a landed, incomplete, order, all six, merged CTest set exactly gaining si_api, si_transfer_api, pad_api and si_guest_api, 18m parser accept and reject cases, exit-42 marker accept and reject cases, tool-hook refusals, malformed-table cases). Module-level `CTEST_REQUIRED` (11) and `PACKAGE_REQUIRED` (49) are the base sets unioned with landed rows at import, so `tools/package_check.py` is unchanged.
- Always-on stages: `probe_si_stage()` (`--check` one `PROBE_SI_CHECK_PASS` line, `guest_producer_invocations` 0, verdict from the 16-GATE-DECISION outcome class; `--self-test` ends with `PROBE_SI_SELFTEST_PASS cases=18`; missing-script and failing-exit controls) and `si_reference_stage()` (`--self-test` 25 cases and 19 known answers, `--check-doc` 10 conflicts, `--check` per landed C file, with changed-literal, dropped-tag, missing-conflict-id and missing-script controls).
- Docs: eight SI profile headings and the four SI phrases are required in docs/homebrew-si-profile.md; `docs/libfuturo-fit.md` joins the VIDEO_PHRASES loop (DEBT-01 gate pre-enrolled, not closed); `docs_controls()` returns 24 (14 at HEAD) with no stage landed.
- Producer evidence gained the five always-on sources (probe_si.py, si_reference.py, probe-report.json, si_guest.c, the profile document) with controls and stale probes (a JSON stale rule for probe-report.json); landed stages add their own. Sanitizer `link_files`, private symbols, package receipt keys and fixture products merge the landed rows. Receipt keys added: `ctest_jobs`, `si_stages_landed`, `probe_si`, `si_reference`, `si_inventories` (and `si_mutants` once 18m lands).
- Phrase reword: `no interrupts, SI, audio or PAL` became `no interrupts, audio or PAL` in the header, docs/homebrew-vi-profile.md (both lines; the scope line also says SI exists only on `homebrew-si-1`), docs/qualification.md and docs/libfuturo-fit.md, in the same commit; the old phrase count over include, docs, README and tools fell from 6 to 0. The README profile-scoped sentence stays.

## Scratch rehearsal

`git archive HEAD` into a scratch directory, edit applied there, its own `--admit`, both canonical lanes green (run twice: after the first edit and again on the final bytes). With stub `src/si.h`, `src/test_si.h` and `tests/si_api.c` the gate went red as intended: `REHEARSAL_RED_16A FAIL: independent SI derivation did not pass: SI_REF_MISSING caps_flat` (log `build-phase16-baseline/16-04-rehearsal.log`). The guard mutations from the plan reproduced: a stub 16a marker makes CTEST_REQUIRED 12, stubs for 16a to 18 make PACKAGE_REQUIRED 50; a stub 16b marker without 16a prints `FAIL: SI stage order: 16b requires 16a`. A synthetic 16a C file generated by the oracle exercised the changed-literal and dropped-tag controls, and the full producer-evidence stale-probe path ran green with a stub 16a executable.

## Admission diff

`python3 tools/check.py --build-dir build --admit` once. `source_sha256` changed from `e6d6f6c3...97d63` (the 3795f13 digest) to `209df15f04b10e30e2f41a8289fc7b6d6c89feecedb0043613f671c3ce327020`, which equals the committed tools/check.py. `--admit` also rewrote `reference_tools.python` from 3.14.4 to 3.15.2 (the host Python advanced since the last admission); the plan allows source_sha256 only, so that one line was reverted by hand (see Deviations).

## Post-enrollment totals (details in 16-BASELINE.md)

| Lane | -j4 totals (3 runs) | Serial (`GC_CTEST_SERIAL=1`) | 16-03 minimum |
|------|---------------------|------------------------------|---------------|
| normal | 15.16, 13.50, 13.67 s | 18.66 s | 18.48 s |
| sanitizer | 16.19, 12.46, 11.72 s | 24.17 s | 21.70 s |

One-minute load during the series was 12.9 to 25.8 (18 CPUs). `-j` minimum is 4.98 s (normal) and 9.98 s (sanitizer) below the baseline minima; the serial control matches the baseline, so the saving is `-j`. The SI stages add 0.31 to 0.49 s. No test timeout fired; the 2.9 times sanitizer timeout headroom recorded by 16-03 is unchanged and no CMake TIMEOUT was edited. Normalized receipts equal the 16-03 baseline; `si_stages_landed` is `[]` in all eight.

## Pinned stage expectations

`expected_stages_phase16_close: ["16a", "16b"]` and `expected_stages_phase18_close: ["16a","16b","17","18","18g","18m"]` (SEAM-02 outcome `within-cut`, so stage 18g stays in v0.6). On `moved-to-v0.7` the 18g row would stay in the table as v0.7 data and the Phase 18 line would be `["16a","16b","17","18","18m"]`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] `--admit` rewrote a second manifest key**
- **Found during:** Task 2
- **Issue:** the reviewed diff must change `source_sha256` only, but `reference_tools.python` changed from 3.14.4 to 3.15.2 because the host Python moved on; the Task 2 verify (all other keys equal) would fail.
- **Fix:** recorded decision: revert that line by hand. It is a descriptive note (the validator accepts any version string, nothing is derived from it), and refreshing it is not part of this review.
- **Files modified:** fixtures/original-sum.json
- **Commit:** d6e10cc

**2. [Rule 2 - Missing critical] import-time stage failures must be one reportable line**
- **Found during:** Task 1 rehearsal
- **Issue:** `CTEST_REQUIRED` is computed at import, so an order or completeness error surfaced as a Python traceback.
- **Fix:** the import block catches ValueError and exits 1 with `FAIL: <message>`.
- **Files modified:** tools/check.py
- **Commit:** a590cda

**3. [Rule 2 - Missing critical] controls run in the canonical gate**
- **Found during:** Task 1
- **Issue:** the plan names the new controls only in the direct-call verify; unless `canonical()` runs them they do not guard anything.
- **Fix:** `canonical()` calls `ctest_jobs_controls()` and `si_stage_controls()` beside `docs_controls()`.
- **Files modified:** tools/check.py
- **Commit:** a590cda

**Total deviations:** 3 (one blocking, two missing-critical). **Impact:** none on scope; the diff of the manifest is the digest only.

## Verify notes (no plan defect found)

Both verify commands ran in bash and passed. The Task 1 commands return `docs_controls 24`, `ctest_jobs_controls 36` and `si_stage_controls 46`; the plan thresholds are 24, 8 and 8.

## Known Stubs

None. The Phase 17 and 18 stage rows are intentional inert data (CONTEXT Amendment 1); each activates when its marker file exists and is resolved by Phases 17 and 18. DEBT-01 is not satisfied here; its closing and verification stay in Phase 18.

## Threat Flags

None. The only new process surface is `GC_CTEST_SERIAL`, which fails closed (T-16-13).

## Next Phase Readiness

Ready for 16-05. Adding `src/si.h`, `src/test_si.h` and `tests/si_api.c` together lands stage 16a; the gate then requires the `si_api` CTest target, its six-case inventory, the exit-42 control, the two private symbols and the sanitizer link evidence in the same commit that adds the target.

## Self-Check: PASSED

- tools/check.py, fixtures/original-sum.json, the four reworded files and 16-BASELINE.md exist and are committed (`a590cda`, `d6e10cc`, `75a3a84` are ancestors of HEAD).
- Task verify commands re-run after the last commit: both Task 2 commands and the Task 1 phrase and porcelain commands pass.
