---
phase: 16-probe-device-seam-and-si-register-file
reviewed: 2026-12-01T00:00:00Z
depth: standard
files_reviewed: 18
files_reviewed_list:
  - src/machine.c
  - src/si.h
  - src/test_si.h
  - include/gamecubicle/gamecubicle.h
  - CMakeLists.txt
  - tests/si_api.c
  - tests/si_transfer_api.c
  - tests/allocation_api.c
  - tests/time_mmio_api.c
  - tools/si_reference.py
  - tools/probe_si.py
  - tools/check.py
  - docs/homebrew-si-profile.md
  - docs/homebrew-vi-profile.md
  - docs/qualification.md
  - docs/libfuturo-fit.md
  - README.md
findings:
  critical: 0
  warning: 3
  info: 3
  total: 6
status: issues_found
---

# Phase 16: Code Review Report

**Reviewed:** 2026-12-01
**Depth:** standard, with cross-file reasoning on the C core
**Files Reviewed:** 17 (the 16 changed source and doc files plus README; the two large C test files and the two Python tools were read selectively)
**Status:** issues_found

## Summary

I found no Critical defect in the C core.

Checked and sound:

- **Offset validation.** `si_lookup` checks alignment and `offset >= GC_SI_SPAN` before forming any index. The `0x40..0x7C` holes return NULL, and `region_find` bounds the offset with `ea - base < span`.
- **Fault postconditions.** Every fault path in `si_read32` and `si_write32` returns before touching state. Only single-word accessors (`lwz`, `stw` and their indexed/update forms) reach the table. No multi-word instruction (`lmw`, `lfd`) can leave a partial INBUF side effect.
- **SIBUF bounds.** The SIBUF word index is at most 31, so `4 * word + 3` is at most 127. `si_length` maps an encoded 0 to 128, so the transfer loop never exceeds `sibuf[127]`.
- **TCINT and TSTART order.** The frozen store order (TCINT clear, then field store, then transfer) is implemented as written. TSTART is never stored.
- **SISR.** The channel shifts are correct. Bits 31 and 30 are ignored. W1C covers only the four error bits.
- **Reset.** `si_reset` zeroes the whole struct and `gc_reset` keeps the host pad store, as documented.
- **VI dispatch.** The region-table move preserves the pre-change VI behavior. The 16-bit slow paths still use the `ea - GC_VI_BASE < GC_VI_SPAN` form. An address below the VI base wraps to a large offset and faults.
- **Test seams.** The `gc_test_si_*` definitions sit inside the existing `#ifdef GC_TEST_ALLOCATIONS` block, are absent from the public header, and `validate_private_build` checks the normal archive for any `gc_test_*` symbol.
- **Allocation.** SI state is embedded, so the profile adds no allocation attempt.
- **Tool gates.** The `ctest_jobs` parsing and its controls are correct. The stage-ordering and `SI stage incomplete` logic is correct. Exit-42 validation is anchored with `fullmatch`.
- **Oracle and probe.** `si_reference.py --self-test`, `--check` on both C files and `probe_si.py --check` all ran and passed.

The findings are all about gate strength and documentation claims. I did not re-run the full canonical lanes.

## Warnings

### WR-01: SEAM-02 gate-decision hash pins are never enforced, and probe.elf is not in the producer evidence

**File:** `tools/check.py:458-462` (`gate_outcome`), `tools/check.py:158-159` (`SI_BASE_SOURCES`), `tools/probe_si.py:710-751` (`check`)
**Issue:** `gate_outcome` parses only the `outcome:` line of `16-GATE-DECISION.md`. The front-matter pins `probe_report_sha256`, `probe_elf_sha256`, `deciding_source_sha256` and `freezing_commit` are never compared with the committed report, the ELF or `si_guest.c`. `SI_BASE_SOURCES` lists `probe-report.json` and `si_guest.c` but not `fixtures/si-probe/probe.elf`. The package producer-evidence therefore does not cover the ELF that the report's `forms` come from.

Failure scenario: someone edits `si_guest.c`, regenerates the report and ELF so that the verdict stays `within-cut`, and leaves the decision file alone. `check()` recomputes everything consistently from the new bytes and passes. The "frozen" decision record now describes artifacts that no longer exist, and nothing fails.

**Fix:** In `probe_si_stage`, also parse the decision's pins and compare them. Add `fixtures/si-probe/probe.elf` to `SI_BASE_SOURCES`.
```python
pins = dict(re.findall(r"^(\w+): ([0-9a-f]{64})$", text, re.M))
if pins.get("probe_report_sha256") != report["report_sha256"]: raise ValueError("SEAM-02 pin: report")
if pins.get("probe_elf_sha256") != sha256(probe_elf_bytes): raise ValueError("SEAM-02 pin: elf")
```

### WR-02: The stated mitigation for marker-deletion drop is not mechanical

**File:** `tools/check.py:12-18` (docstring), `tools/check.py:251-264` (`si_stages_landed`)
**Issue:** The docstring says each phase close "compares" the `si_stages_landed` receipt key with `16-BASELINE.md`. Nothing in `check.py` or any tool reads `16-BASELINE.md`; grep finds it only in comments. For 16a and 16b the CMake `add_executable` fails if the marker is deleted, so those two are indirectly protected. Stages 17, 18, 18g and 18m have no such backstop.

Failure scenario: in Phase 17, deleting `tests/pad_api.c` silently drops that stage's CTest names, case inventories, exit-42 controls, package names and phrase gates. The "SI stage order" error fires only if a later stage's marker still exists. Deleting 18m's marker alone, or deleting stages 17 and 18 together, goes unnoticed. `check.py` stays green and the receipt records a shorter `si_stages_landed`.

**Fix:** Make the baseline machine-checked. Either add an `--expect-stages 16a,16b` argument (or a reader of a pinned file) that fails when `landed` is not exactly the expected list, or add a monotonic check. Failing when any stage's marker is absent but a `git ls-files` entry for it exists is the simplest form.

### WR-03: README and phase wording overstate what is reachable ("host-side poll delivery with the read lock")

**File:** `README.md:162-170`; related `docs/qualification.md:28-33`
**Issue:** The README says the profile "adds ... manual standard-pad transfers and a host-side poll delivery with the read lock and RDST rules". In the shipped archive, poll delivery exists only as `si_poll_port`, reachable through the private `gc_test_si_poll` seam, which is compiled only into the allocation-test variant. No public pad API exists, nothing schedules polls, and `gc_test_si_set_pad` is also private. With the normal library, INBUF always reads 0 and the lock can never matter. The same paragraph then correctly says poll scheduling and a public pad API are absent, so the document contradicts itself. A reader can infer an externally usable input path where there is none.

**Fix:** Reword the README. For example: "manual standard-pad transfers; poll delivery, the read lock and the RDST rules exist only as a private test-seam path and are not reachable from the public API in this release". Make `docs/qualification.md` match.

## Info

### IN-01: `validate_si_hook` accepts any exit-0 hook that has no `pattern`

**File:** `tools/check.py:547-554`
**Issue:** For a hook without a `pattern` (the 18g `prepare`, `generate` and `check` hooks of `tools/build_si.py`), `ok` is just `returncode == 0`. stdout and stderr are ignored. A `build_si.py --check` that exits 0 without checking anything passes. These hooks are inert until stage 18g lands, but the validator will then be the whole gate, unlike the strict `fullmatch` validators used for the other SI tools.
**Fix:** Require an empty stderr and a pass-marker line for every hook, as the `self_test` hook already does, or add an explicit `pattern` to each hook entry.

### IN-02: `gc_test_si_events` is not in the enrolled private-symbol set

**File:** `tools/check.py:181,187,1808-1809`; `src/machine.c:354`
**Issue:** `private_symbols` lists `gc_test_si_set_pad`, `gc_test_si_state_hash` and `gc_test_si_poll`. `gc_test_si_events` is used by the transfer tests but is not enrolled. `validate_private_build` still catches a leak into the normal archive (any `gc_test_*` name fails). It does not catch the symbol silently disappearing from the private variant, which would break `si_transfer_api` at link time anyway, so the practical risk is low.
**Fix:** Add `"gc_test_si_events"` to the 16b stage's `private_symbols`.

### IN-03: Unused parameter and redundant guards in `src/si.h`

**File:** `src/si.h:226-229` (`si_read32`'s `host` parameter, `(void)host`), `src/si.h:303` (`port >= GC_SI_PORTS` in `si_poll_port`), `src/si.h:112`
**Issue:**

- `si_read32` takes a `host` pointer it never uses (`(void)host`).
- The `port >= GC_SI_PORTS` guard in `si_poll_port` is unreachable. The only caller, `gc_test_si_poll`, already rejects `port >= GC_SI_PORTS`.
- The `offset >= GC_SI_SPAN` test in `si_lookup` is also redundant behind `region_find`'s span test.

Evidence for the first two: grep shows no other caller of `si_poll_port`, and the seam checks the port before calling. The `si_lookup` check is deliberate defence in depth, and `si.h` is documented as validating the offset itself, so it is fine to keep. Category: necessity (judgment, not provable harm).
**Fix:** Drop the unused parameter, or keep the guard and document it as the seam-independent contract for the Phase 17 caller.

---

_Reviewed: 2026-12-01_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
