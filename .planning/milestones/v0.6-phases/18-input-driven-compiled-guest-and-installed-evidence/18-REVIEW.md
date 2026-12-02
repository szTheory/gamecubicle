---
phase: 18-input-driven-compiled-guest-and-installed-evidence
reviewed: 2026-12-02T00:00:00Z
depth: standard
files_reviewed: 22
files_reviewed_list:
  - src/machine.c
  - CMakeLists.txt
  - tests/forms_api.c
  - tests/si_guest_api.c
  - tests/surface_controls.py
  - consumer/main.c
  - tools/build_si.py
  - tools/si_mutants.py
  - tools/package_check.py
  - tools/forms_reference.py
  - tools/si_reference.py
  - tools/check.py
  - fixtures/si-stages.txt
  - fixtures/si/admission.json
  - fixtures/si/recipe.json
  - fixtures/si/oracle.json
  - fixtures/si/si_guest.c
  - docs/qualification.md
  - docs/si-deviations.md
  - docs/homebrew-si-profile.md
  - docs/homebrew-profile.md
  - README.md
findings:
  critical: 0
  warning: 3
  info: 5
  total: 8
status: issues_found
---

# Phase 18: Code Review Report

**Reviewed:** 2026-12-02
**Depth:** standard (deep cross-file reasoning on the C core and new tools)
**Files Reviewed:** 22
**Status:** issues_found

## Summary

The C core change is correct. I traced the new forms against the PowerPC pseudo-code and the neighboring refusals:

- **bclr BO12:** the mask `word & ~0x001f0000 == 0x4d800020` leaves only BI free and keeps BO, reserved bits, BH, XO and LK pinned. The CR bit test is `cr >> (31-BI)`. CTR is untouched and LR is masked to a word boundary. Fall-through uses the default `pc+4`, and the non-family profile still refuses.
- **rlwimi:** `rotate_and_mask` is shared with rlwinm and wraps MB>ME correctly. RA is read as a register, never as `(RA|0)`, and Rc is refused.
- **stwux:** RA=0 is refused. The store is attempted before RA is replaced, so a fault leaves RA and memory unchanged, and RS=RA stores the old RA.

I found no defect in the interpreter, the consumer `--pad` route (reader cap, exit codes, exact-line failure controls, palette and wrong-split controls) or build_si.py (digest pins, archive extraction filter, size caps).

The remaining issues are in the gate and evidence machinery. They are robustness and overclaim problems in the mutant-cache and evidence-token logic, not wrong results on the emulator.

## Warnings

### WR-01: Mutant cache stores non-detections, so a transient timeout becomes a permanent red gate

**File:** `tools/si_mutants.py:296-300` (write at `campaign()`, read at 266-275)

**Issue:**
- `campaign()` writes `si-mutants-cache.json` for any complete campaign, whatever the outcomes. The unmutated control is the only outcome that is required to pass.
- `docs/qualification.md` records host load averages up to 35 and `RUN_TIMEOUT = 60`. A mutant run that hits a timeout, or a spurious `build_error` or `crashed` under load, is therefore cached under the input-digest key.
- Every later run on the same tree takes the warm path and replays that verdict. `validate_si_mutants` then fails with "SI mutant not detected by a landed case" on every canonical run until a source file changes.
- The only escape is the undocumented `GC_SI_MUTANTS_FRESH=1`. That variable appears in no doc, README or gate message.
- Failure scenario: one loaded-CI run times out `latch_point`, and all later runs of the identical tree fail without re-measuring. A cached non-pass cannot tell a genuine survivor from load noise.

**Fix:** Cache only a fully detected campaign, and say how to force a fresh run:
```python
if all(v.startswith("detected:") for k, v in outcomes.items() if k != "unmutated_control"):
    write_json(cache, {...})
```
Also name `GC_SI_MUTANTS_FRESH` in the gate failure text, or retry non-detected mutants once cold before recording them.

### WR-02: The stage pin does not bind the landed set, and the docs overclaim "a deleted marker file fails the gate"

**File:** `tools/check.py:275-293`, `fixtures/si-stages.txt`, `docs/qualification.md` ("Stage pin" bullet)

**Issue:**
- `si_pinned_stages` reads the working-tree file `fixtures/si-stages.txt`. Nothing compares it with git HEAD or with any recorded close receipt.
- Deleting a stage marker together with its line in the pin passes silently. Only the single-file case is caught, and the pin sits in the same directory tree as the marker it guards.
- The comment says "a tracked pin", but the gate never checks that the file is tracked or unmodified. The qualification doc states without qualification that a deleted marker fails the gate. That is true only if the pin is left alone.
- Failure scenario: a refactor drops the 18m marker `tools/si_mutants.py`, with its stage, and edits the pin in the same commit. The canonical gate stays green with no mutant campaign and no hint of the loss.
- The existing "stage 18 requires 17" ordering check and the `SI_BASE_SOURCES` entry for the pin do not close this.

**Fix:** Do one of:
- Compare the pin with a digest recorded in a separate admitted artifact. The close receipt already records the landed set, so it can be that artifact.
- Reword the docs to the true guarantee: "a marker deleted without the same edit to the pin fails the gate; the pin is review-controlled".

### WR-03: Package evidence names are asserted unconditionally and rest partly on self-reported consumer counters

**File:** `tools/package_check.py:605-608`, together with `pad_pass` at 508-519

**Issue:**
- Seven evidence names are added in one loop after the digest equality check: `pad_partition_replay`, `pad_wrong_split_refused`, `pad_wrong_result_refused`, `pad_reset_keeps_pads`, `pad_refusal_matrix`, `pad_tstart_control` and `consumer_guest_time`. None is tied to a specific executed assertion.
- `pad_reset_keeps_pads`, `pad_refusal_matrix`, `pad_tstart_control` and `consumer_guest_time` rest on counters the consumer prints about itself: `reset=1`, `refusals=11`, `tstart=1` and `guest_time_reads >= sets >= 1`.
- The pixel and rumble digests are independently verified, so the replay itself is not vacuous. Those four counters, however, are constants a broken consumer could print without running the matrix or the transfer-start control.
- Failure scenario: a refactor of the consumer hoists `++*refusals` out of its asserted branch. The installed gate stays green while the refusal matrix no longer asserts statuses. The eleven refusal outcomes are never observed from outside the consumer.
- The inline comment at 603-604 claims more than the code establishes.

**Fix:** Do one of:
- Add a negative control per counter, for example a consumer build or flag that skips the matrix and must change the printed line.
- Narrow the comment and doc wording to "consumer-reported counts, checked against fixed values".

## Info

### IN-01: A planted mutant counts as detected by any failing case, so the expected primary case is never enforced

**File:** `tools/si_mutants.py:236-241`

**Issue:**
- The outcome is `detected:<primary if primary in failing else failing[0]>`, and the gate accepts any name in the landed case set.
- A mutant meant to be caught by `si_region_seam` can be reported as detected by an unrelated case (say a refusal case that trips on a side effect), and the campaign never notices that the intended check stopped working.
- Weakens the claim that each named check can fail.

**Fix:** Record `primary_hit` as a boolean in the record, or fail the campaign when `primary not in failing`.

### IN-02: Cache key omits toolchain identity, and a hit is not cross-checked against its record

**File:** `tools/si_mutants.py:128-136` and `read_cache` at 150-157

**Issue:**
- The key covers the version, the mutants and the tree files. It omits the compiler and cmake identity of the scratch build.
- A compiler upgrade on the same tree replays the old verdict.
- `valid_line` checks only the outcome key set and the control, and does not compare outcomes with `record["mutants"]`. A hand-edited or poisoned cache file with a matching key and an all-detected line is accepted.
- The cache lives in the build directory, so exploiting this needs write access to it. That is why this is Info.

**Fix:** Add `cc --version` and `cmake --version` output to the key, and verify the line against the record's per-mutant outcomes on a hit.

### IN-03: The SI proof hook pattern accepts any JSON payload

**File:** `tools/check.py` (`SI_PROOF_LINE`, `validate_si_hook`) and the control at 756-758

**Issue:**
- `SI_PROOF_PASS (\{.*\})` is satisfied by `SI_PROOF_PASS {}`; the control itself feeds `{}` and expects acceptance.
- The hook therefore relies on exit code and stderr silence alone. The marker proves the line shape, not that `status` is `passed` or that `guest_producer_invocations` is 0.
- `package_check` does recheck `si-proof.json` field by field for the `check` mode. The `prepare` and `generate` hooks have no such recheck.

**Fix:** Parse the payload in `validate_si_hook` and require `status == "passed"` and `guest_producer_invocations == 0`.

### IN-04: No planted mutant touches the three new interpreter forms

**File:** `tools/si_mutants.py` (`MUTANTS`)

**Issue:**
- All eight mutants are in `src/si.h` or in `src/machine.c` pad and region code.
- bclr, rlwimi and stwux are covered by 275 vectors in `forms_api`. The mutant campaign gives no evidence that those vectors would catch, for instance, a flipped BI sense or an inverted rlwimi mask.
- The docs describe the campaign as "enrolled as the canonical stage 18m", and a reader may assume it covers the whole phase.

**Fix:** State the campaign's scope in `docs/qualification.md`, or add a form mutant on the existing exact-once harness, for example the BI test in `bclr` or the `~mask` term in `rlwimi`.

### IN-05: build_si.py reads a `.planning` file at generate time without declaring the dependency

**File:** `tools/build_si.py:55,271` and `CMakeLists.txt:185-189`

**Issue:**
- `validate()` calls `check_decision`, which reads `.planning/phases/16-.../16-GATE-DECISION.md`.
- `add_custom_command` runs `--generate`, but its `DEPENDS` omits that file.
- A source tree exported without `.planning` (a release archive, a public mirror) fails the `BUILD_TESTING` configure and build with a generic validation error.
- Editing the decision file does not retrigger generation.
- This matches the earlier probe tooling, so it is a consistency note and not a regression.

**Fix:** Add the decision path to `DEPENDS`. Optionally guard the check with an explicit "planning artifacts absent" message.

---

_Reviewed: 2026-12-02_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
