---
phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
reviewed: 2026-12-01T00:00:00Z
depth: standard
files_reviewed: 10
files_reviewed_list:
  - src/si.h
  - src/test_si.h
  - src/machine.c
  - include/gamecubicle/gamecubicle.h
  - CMakeLists.txt
  - tests/pad_api.c
  - tools/si_reference.py
  - docs/homebrew-si-profile.md
  - docs/qualification.md
  - README.md
findings:
  critical: 0
  warning: 0
  info: 2
  total: 2
  necessity: 0
status: issues_found
---

# Phase 17: Code Review Report

**Reviewed:** 2026-12-01
**Depth:** standard (cross-file reasoning on the C core)
**Files Reviewed:** 10
**Status:** issues_found (two Info items, no Critical or Warning)

## Summary

I traced the poll hook, the public pad API, the lifecycle paths and the motor and generation logic against the
17-CONTEXT decisions and found no correctness or security defects.

- **Poll hook.** `si_boundary` runs right after `vi_boundary` in `gc_advance`, using the boundary's own tick. A field
  end only latches SIPOLL. A plain half-line polls when `half_line == poll_next`, and `half_line` is 0 after a field
  end, so the first poll is at half-line 15. A field of 15 or fewer half-lines never reaches `poll_next` (the wrap to 0
  precedes it).
  - EN bit 7 maps to port 0 via `3 - port`, and X is masked to 10 bits and clamped to 7.
  - `poll_next` is at most about 4100, so it cannot wrap.
  - The all-zero latch after `si_reset` never fires, and SIPOLL also resets to 0, so the "first field never polls" claim
    is consistent.
  - The hook is gated by `m->input` inside the timed block. Slice ends are exact multiples of 3 ticks, so a call that
    ends at the poll tick has processed it, which matches the sampling rule and the `poll_wrong_split` literals.
- **Public API.** `gc_set_pad_port` and `gc_read_pad_output` refuse in the documented order. The capability check
  precedes the `struct_size` read, and the commit happens only after the last check. The wire conversion
  `(int)v + 128` covers -128 to 127. The output struct is written whole, with reserved 0 and no padding (24 bytes with
  static asserts), and a refusal leaves `*out` untouched.
- **Motor and generation.** Both go through the single `si_motor_deliver` path, which changes on a level change only.
  The poll writes only when `motor_set`, which is the 0x40 mode-3 path. The NONE set stops a running level at
  `m->ticks`. Reset and load zero the whole `gc_si`, including the generation and change tick, and keep the separate
  host pad store. `gc_load_homebrew` fails before touching state.
- **State hash.** The hash now covers the generation, change tick, EN, step and next fields. Events stay unhashed, as
  documented.
- **Private seams.** `nm` on a fresh normal archive shows no `gc_test_*` symbols. The two new public functions are the
  only new `T` symbols. `test_si.h` is not referenced from the public header.
- **Local runs.**
  - A fresh Debug build ran `pad_api` with all 13 cases passing.
  - `--wrong-split` and `--wrong-result` each exit 42 with their exact markers.
  - `si_reference.py --check tests/pad_api.c` gives `SI_REF_PASS vectors=19 tags=407`.
  - Mutating a tagged literal (`231660` to `231661`, and `0x1080AA55` to `0x1080AA56`) gives `SI_REF_MISMATCH`.
  - Removing a tag gives `SI_REF_MISSING`. The check is not vacuous for those cases.
- **Docs.** The closed-form worked values re-derive correctly (507 half-lines x 15444 = 7 830 108; the HLW 342 ticks
  8 292 780, 14 350 284 and 14 571 900). Every claim is labeled spec-derived, hardware-unverified. Nothing claims
  hardware accuracy or libogc/retail compatibility, and "no SI interrupt delivery" is stated consistently.

## Info

### IN-01: Run-on header comment on `si_poll_port`

**File:** `src/si.h:334`
**Issue:** The edit that replaced "Phase 17 calls this from VI boundary processing" put a sentence break mid-line. The
comment now reads "(si_boundary calls this at each poll instant). The result is written at the call, never lazily..." on
one very long line, after which the original wrapped paragraph continues. It is harmless, but it breaks the file's
wrapped-comment convention and makes the first line hard to read.
**Fix:** Re-wrap the comment so the first line ends after "poll instant)." and the remainder starts on the next line.

### IN-02: `change_tick == 0` doubles as "no change", and the documentation relies on `generation` to disambiguate

**File:** `include/gamecubicle/gamecubicle.h:289` (the `gc_pad_output.change_tick` comment) and `src/si.h:160-166`
**Issue:** The header says `change_tick` is 0 "if none since create or reset". A delivered change at model tick 0 would
be indistinguishable by `change_tick` alone.
- A TSTART transfer cannot reach tick 0, because the SICOMCSR store needs several instructions before it. A poll cannot
  reach it either, because the first boundary is at least 15 half-lines in. A NONE set can only stop a running level,
  and a running level needs a prior tick greater than 0.
- Today the case is therefore unreachable, and a host can still key off `generation`.
- This is a contract subtlety rather than a defect. It breaks silently if a later phase adds a delivery path that
  can occur at tick 0.

**Fix:** Optionally add one sentence to the header comment: "use generation, not change_tick, to detect that a change
happened".

---

_Reviewed: 2026-12-01_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
