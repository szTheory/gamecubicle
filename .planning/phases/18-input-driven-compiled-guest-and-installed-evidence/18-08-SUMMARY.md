---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "08"
subsystem: stage-landing
tags: [si, guest, stage-18g, landing, rehearsal, oracle-amendment, installed-pad]
status: complete
requires: ["18-04", "18-05", "18-06", "18-07"]
provides:
  - "Stage 18g enforced by both canonical lanes: tests/si_guest_api.c and fixtures/si/admission.json markers, CTest registration with TIMEOUT 14, pin 16a 16b 17 18g"
  - "docs/qualification.md ## Installed pad qualification"
  - "Oracle fix: guest_wrong_landing_tick 113,241,156 on the cut-restart call grid"
key-files:
  created: []
  modified:
    - tools/si_reference.py
    - fixtures/si/oracle.json
    - fixtures/si/admission.json
    - tests/si_guest_api.c
    - CMakeLists.txt
    - tools/build_si.py
    - fixtures/si-stages.txt
    - docs/qualification.md
decisions:
  - "TIMEOUT for si_guest_api is 14 s: max(10, ceil(4 x 3.40 s)), the largest sanitizer runtime in three series of runs (2.28-3.40 s at host load 5 to 35); the first value, 10, came from the quiet 18-05 measurement and was raised by the plan's rule before the landing commit was final"
  - "The draft admission name is gone from build_si.py; the both-names refusal case went with it (self-test 57 to 56 cases)"
  - "The draft admission was re-admitted by recomputing its oracle_sha256 only (no compile, no toolchain use); build_si.py --check accepts it"
actuals:
  tokens: 14000
  tasks: 2
  commits: 3
plan_head_before: ba2a6efa665ed33a559446ceced2f6432aec56d6
plan_head_after: 8ddbe9a274837c3606e8a6aa88e01baa3010a180
completed: 2026-12-02
---

# Phase 18 Plan 08: Stage 18g landing Summary

Stage 18g is landed: the guest test, the admission marker, the CTest registration and the pin entry arrived in one commit after a green scratch rehearsal that exercised the guarded package section (18-07) for the first time, and three consecutive green rounds per lane (two series, see below) show ten guest cases, 64 package evidence names, two consumer builds and a pad_output receipt equal to the oracle digest.

## Commits

| Commit | Subject |
|--------|---------|
| c7c564d | fix(18-08): model amendment: wrong-split landing tick derived on the cut-restart call grid |
| 32292f7 | docs(18-08): installed pad qualification section |
| 8ddbe9a | feat(18-08): land stage 18g: si_guest_api test, SI admission marker and pin |

Task 1 (tracer) produced the docs commit plus an uncommitted rehearsal; Task 2 is the landing commit.

## Oracle amendments

**c7c564d (`model amendment`, with `Rule:` line).** The 18-05 finding: `guest_wrong_landing_tick` was computed on a call grid counted from tick 0, while the tagged call counts restart the call sequence after every cut (as `split_calls` and the native drive loop do). `guest_wrong_summary` in tools/si_reference.py now derives the uncut set's landing tick from the same restarting grid (the end of the first call, counted from the previous cut, that ends at or after the set's instruction index). Result: 113,246,208 becomes 113,241,156, equal to what the native run observes. Touched: tools/si_reference.py, fixtures/si/oracle.json (`partitions[3].landing_tick`), fixtures/si/admission.draft.json (`oracle_sha256` now `de45459a...`, recomputed; `build_si.py --check` passes) and tests/si_guest_api_draft.c (tag literal; the test now asserts `wrong.landing == WRONG_LANDING_TICK` instead of two window checks). Oracle self-test passes (54 cases, 45 known answers); `--check` passes (`SI_REF_PASS vectors=1 tags=792`); the normal lane passed with the amendment before it was committed. The derived effects (changed port 2, first changed rumble serial 15 and pixel serial 17) were unchanged.

## Key results (newly executed)

- Rehearsal (scratch copy of the working tree with the exact landing changes, fresh builds): normal lane passed in 26 s wall, sanitizer lane in 24 s (host load 35 at the start of the sanitizer run). The guarded package section ran green on its first real execution: 64 evidence names (49 base plus 15 pad), `consumer_builds` 2, `pad_output` `{fields 19, bytes 5836800, fnv1a64 015c5382976e4725, rumble_fnv1a64 1c7eb80bd0d93265}` equal to `si_reference.py --tape-digest`. With the pin reset to `16a 16b 17` the normal lane failed: `FAIL: SI stage set differs from the pin: landed ['16a', '16b', '17', '18g'] pinned ['16a', '16b', '17']`. Scratch directory removed. No runtime fault in the 18-07 guarded section; no package_check.py or surface_controls.py change was needed.
- Landing: one commit (8ddbe9a) adds tests/si_guest_api.c and fixtures/si/admission.json (renames), the unconditional `add_test(NAME si_guest_api ...)`, TIMEOUT 14 with its comment, the custom command DEPENDS on the real admission, removes every `admission.draft.json` mention from build_si.py and CMakeLists.txt, and appends `18g` to fixtures/si-stages.txt. The commit was amended twice (local, unpushed) to raise the TIMEOUT from 10 to 12 to 14 as measured runtimes rose; each raise was followed by three fresh rounds of both lanes.
- TIMEOUT measurement (build-phase18/18-05-timeout.json, not committed): sanitizer si_guest_api runtimes 2.275, 2.303, 2.326 (18-05, load 5-9), 2.72 (rehearsal, load 35), 2.73, 2.98, 2.58 (series 1, load 11-18), 2.69, 3.40, 2.56 (series 2, load 8-17); final series 2.99, 2.57, 2.49. Rule max(10, ceil(4 x 3.40)) = 14.
- Landing totals, final series (receipts build-phase18/18-08-land-{1,2,3}-{normal,sanitizers}.json, load log 18-08-land-load.log): six canonical runs, all `status passed`, `si_stages_landed` `["16a","16b","17","18g"]`, `si_inventories` si_api 6, si_transfer_api 6, pad_api 13, si_guest_api 10, the oracle check of tests/si_guest_api.c with 1 vector and 792 tags, the four exit-42 controls and four build_si hooks passed. Host load averages before each run 7 to 13 (1-minute 8 to 13), after 7 to 12. Normal package proof: 64 names, two consumer builds, pad_output equal to the oracle digest. Each lane took about 20-30 s wall.
- Both Task verify commands pass as written (bash): same-commit check over both marker adds, both draft deletes, the registration and the pin; TIMEOUT equals the record; frozen gate files equal admission commit 9a6879f with exactly two commits touching them; the oracle commit carries `Rule:`.
- Sizes: tools/build_si.py `--self-test` ends `SI_BUILD_SELFTEST_PASS cases=56`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Oracle landing tick** (the 18-05 finding, directed by the orchestrator): see Oracle amendments. Commit c7c564d.

**2. [Rule 3 - Blocking] TIMEOUT value revised twice before the landing was final.** The plan's rule ("if the sanitizer lane shows a longer runtime that changes the TIMEOUT value, update the value and the comment and rerun both lanes") applied: runtimes rose with host load. The landing commit was amended in place and the lanes rerun each time. Commit 8ddbe9a.

### Notes

- Re-admission of the draft admission edited only `oracle_sha256` (the other admission fields are unchanged); the toolchain compile (`--admit`) was not run, so no compile of the SEAM-02 budget was spent. `build_si.py --check` is the validation.
- Removing the draft name from build_si.py removed the `both_admission_names` self-test case (57 to 56), as the plan allows.
- Plan verify commands needed no correction. The task-1 package receipt python check passed against the rehearsal receipts.

## Known Stubs

None.

## Threat Flags

None. No new network, file or auth surface; the landing changes enrollment only. T-18-25 (split landing) is covered by the same-commit check and the rehearsal, T-18-26 by the red-pin rehearsal, T-18-27 by the frozen gate files check, T-18-28 by the doc heading, the four SI phrases and the host-path grep.

## Self-Check: PASSED

- tests/si_guest_api.c and fixtures/si/admission.json present; both drafts absent; commits c7c564d, 32292f7 and 8ddbe9a are ancestors of HEAD; `git rev-list --count ba2a6ef..HEAD` is 3 at SUMMARY time.
- Task 1 and Task 2 verify commands exit 0.
