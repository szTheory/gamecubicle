---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "05"
subsystem: native-guest-test
tags: [si, guest, tape, draft-test, split-invariance, exit-42, sanitizer]
status: complete
requires: ["18-01", "18-02", "18-03", "18-04"]
provides:
  - "tests/si_guest_api_draft.c: the stage 18g test under its draft name (shared guest run, ten enrolled cases, four exit-42 modes)"
  - "CMakeLists.txt: si.elf/si_fixture.h custom command, si_guest_api target, sanitizer compile and link entries (no add_test)"
key-files:
  created:
    - tests/si_guest_api_draft.c
  modified:
    - CMakeLists.txt
decisions:
  - "One guest run per process is cut at every tape tick and at nothing else (4096-instruction calls); the latched field and every port's rumble record are read after the call in which a field first shows, which is the record at the latch because no poll or set lies within 12,288 ticks after a field end"
  - "The reset replay (gc_reset after the shared run, no further store, pads kept) is part of the same process run and is checked in si_guest_rumble"
  - "The oracle's tagged wrong-split landing tick is used only for the claims that hold under every call grid (after the poll, within one call of the set); equality is not asserted, see Deviations"
  - "Task 1 and Task 2 share one commit because the oracle check demands every tag in the file and the unused tables of a half file fail -Werror"
actuals:
  tokens: 20000
  tasks: 3
  commits: 1
plan_head_before: d69cd96a7600d3fe85a72626c1de2577755a7103
plan_head_after: 863ef081ef32c46b8d054bd0e9ac9e728bf72de3
completed: 2026-12-02
---

# Phase 18 Plan 05: si_guest_api draft test Summary

The admitted compiled SI guest now has its native test under the draft name: `tests/si_guest_api_draft.c` runs the guest once per process on `homebrew-si-1` against the literal tape applied at its exact guest-time ticks, reports exactly the ten enrolled cases (all passed, checks > 0, both lanes) and answers the four planted-error modes with exit 42. It is built in both lanes and not enrolled: no `add_test`, no `tests/si_guest_api.c`, no `fixtures/si/admission.json`.

## Commits

| Task | Commit | Subject |
|------|--------|---------|
| 1 (tracer) and 2 | 863ef08 | feat(18-05): si_guest_api draft: shared guest run, ten cases, split invariance, four exit-42 modes |

Task 3 is evidence only (no diff). Tasks 1 and 2 are one commit: `--check` demands all 792 tags and the one word row in any version of the file, and the tag tables of a half-written file are unused statics that fail `-Wall -Wextra -Wpedantic -Werror`. The Task 1 verify passed on this commit before it was made and the Task 2 verify after it (both as written, run with bash; no verify defect).

## Key results (newly executed)

- Oracle check: `python3 -I tools/si_reference.py --check tests/si_guest_api_draft.c --as si_guest_api.c` prints `SI_REF_PASS vectors=1 tags=792` (every tag exactly once; the one row `guest_arm_poll`, 26 words, is executed as a program in `si_guest_layout`). The expected literals were emitted from the oracle's `--tags` and `--rows` output by a throwaway script; hex literals before `ref:` comments number far above 1.
- Checks per case (normal build; the sanitizer build prints the same counts): layout 1,228,898; tape_neutral 74,434; tape_corners 25; tape_trigger_click 29; tape_buttons 26; tape_four_ports 33; tape_disconnect 52; rumble 480; split_invariance 9,016,367; controls 37,261. All ten passed in `build` and `build-sanitizers`.
- Four mode lines (identical in both builds, exit 42, empty stdout, one stderr line):
  - `EXPECTED_SI_GUEST_WRONG_BYTE field=3 offset=0 observed=48 expected=49`
  - `EXPECTED_SI_GUEST_WRONG_PORT field=7 observed_port=0 expected_port=1 observed=1 expected=2`
  - `EXPECTED_SI_GUEST_SWAP_TRIGGER_CLICK field=7 port=0 observed=2 expected=1`
  - `EXPECTED_SI_GUEST_SWAP_WORD port=0 word=low observed=80800000 expected=00008080`
- Serials covered: the six tape cases compare every byte of all 19 latched fields and each field's FNV-1a-64 (neutral serials 1-6 including the all-zero first buffer, corners 7-8, trigger_click 9-10, buttons 11-12, four_ports 13-14, disconnect 15-19). The tagged draw of every frame and port is also re-derived from the tape tuple's wire words by the guest's drawing rule written in the test (frame 7 and 8 on port 3 keep frame 6's words: pending-response and no-device bodies). The total pixel digest equals the tagged `guest_fnv1a64`; the rumble digest over every serial and port equals `guest_rumble_fnv1a64`.
- Layout case: product size 2556 and SHA-256 `8b866709...` equal the admitted product, ELF header and the three PT_LOAD segments (text r-x at the entry, 65-word input table rw-, mailbox filesize 0 memsize 80), profile `homebrew-si-1`, capability word 7735, loaded text equals the file bytes, input table equals the tagged palette, row offsets and command word, mailbox and both XFBs zero before the run.
- Rumble case: all 19 serials x 4 ports (motor, generation, change tick) equal the tags, including the no-device stop of port 3 at tick 90,733,500 (generation 2) and its stale redelivery after reattach at tick 129,451,608 (generation 3); the reset replay (`gc_reset`, `gc_query_video` GC_NO_FRAME, ticks 0, no further store) shows first movement at serial 3, the steady records through serial 18, the final records at 19, sample counters 7,7,7,7, and the last field equal to the four reset blocks.
- Split invariance (no rebuild of the guest): nominal 4096 (12,541 calls), fine 17 (3,020,669), mixed seed 0x2F6B1D93 cap 4096 (25,198) all cut at every set and give identical per-field digests, rumble records and 20 mailbox words (the call counts equal the tags). The wrong partition (4096, the port 2 set at tick 113,235,405 left uncut, one instruction before its poll at 113,235,408) differs first in rumble at serial 15 and in pixels at serial 17, only on port 2 (rumble records of other ports unchanged, every differing byte inside port 2's band), as the oracle derives.
- TIMEOUT record (`build-phase18/18-05-timeout.json`, not committed): sanitizer runs 2.275, 2.303, 2.326 s, normal 0.797 s, load `5.40 8.60 9.52`; rule max(10, ceil(4 x 2.326)) = **10** for 18-08's `set_tests_properties`.
- Lane receipts (`build-phase18/18-05-t3-normal.json`, `18-05-t3-sanitizers.json`): normal and sanitizer canonical lanes passed, `si_stages_landed` `["16a","16b","17"]`, `si_inventories` pad_api, si_api, si_transfer_api only (si_guest_api not enrolled), sanitizer receipt `sanitizers: true`. The normal lane also passed before the commit (12.5 s wall, load about 6.4). Sanitizer compile row of the draft carries `-fsanitize=address,undefined`; `build/generated/si.elf` equals `fixtures/si/fixture.elf`.
- Model-first and frozen files: first oracle commit 0151685 (a `model amendment`) is a strict ancestor of 863ef08; no oracle commit after the draft; tools/check.py and fixtures/original-sum.json differ from the 18-04 admission commit by nothing and exactly two commits touch them since the phase base.

## Deviations from Plan

### Finding: the oracle's `guest_wrong_landing_tick` is inconsistent with its own call counts (not fixed)

**Found during:** Task 2 (split invariance).
**Issue:** the tag `guest_wrong_landing_tick` (113,246,208) is computed by `guest_wrong_summary` on a call grid counted from tick 0, while the tagged call counts (`guest_partition_wrong_calls` 12,540, and the nominal, fine and mixed counts) come from `split_calls`, which restarts the call sequence after every cut, as `tests/pad_api.c` `drive_to` does. The real wrong schedule (restart rule, call count equals the tag 12,540) lands the set at tick 113,241,156 (guest time read before the store). Both landing ticks are after the poll at 113,235,408 and before any later poll, so the derived effects (changed port 2, first changed rumble serial 15, first changed pixel serial 17) hold under both and are asserted.
**Action:** the test asserts what is true under every grid (landing after set tick + 3, inside one 4096-instruction call of the set; the tagged landing also inside that window) and does not assert equality with the tag. Equality would need either a different call count or an oracle amendment. An amendment of `tools/si_reference.py` (and `fixtures/si/oracle.json`, whose `partitions[3].landing_tick` is compared with the derived value) must carry a `Rule:` line; it also changes the oracle digest that `fixtures/si/admission.draft.json` binds, so it needs a re-admission of the draft name and belongs to a plan that already touches the admission (18-08, the landing and rename). No source rule was broken by the C or the test; recorded for the orchestrator to decide.
**Files:** tests/si_guest_api_draft.c (assertion block in `si_guest_split_invariance`).

### Plan shape

Tasks 1 and 2 were committed together (reason above). No auto-fix rule triggered; no C defect, test defect or oracle defect other than the finding above; no package-manager install; no CLAUDE.md conflict.

## Oracle amendments

none (no oracle commit after the first draft-test commit 863ef08).

## Known Stubs

None. The unused-by-the-gate `WRONG_LANDING_TICK` macro is used only in the two window assertions described above.

## Threat Flags

None. The test opens no file or network surface; the guest bytes come from the generated header; T-18-17 (wrong-result acceptance) is covered by the four modes plus `si_guest_controls` (each plant detected, each unplanted comparison clean), T-18-18 by the three agreeing partitions and the differing wrong split, T-18-19 by bounded loops and a measured 2.3 s sanitizer runtime against the TIMEOUT 10 recorded for 18-08.

## Self-Check: PASSED

- tests/si_guest_api_draft.c present; tests/si_guest_api.c and fixtures/si/admission.json absent; no `add_test(NAME si_guest_api` in CMakeLists.txt.
- Commit 863ef08 is an ancestor of HEAD; `git rev-list --count d69cd96..HEAD` is 1 at SUMMARY time.
- Verify commands of Tasks 1, 2 and 3 exit 0 (run with bash after the commit; the Task 1 body also before it).
- GUEST-02 and PKG-02 are intentionally not marked complete: GUEST-02 closes when 18-08 registers and renames the test, PKG-02 with the inventories, mutants and cost series.
