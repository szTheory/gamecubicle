---
phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
reviewed: 2026-11-25T17:06:03Z
depth: standard
files_reviewed: 17
files_reviewed_list:
  - src/machine.c
  - src/vi.h
  - include/gamecubicle/gamecubicle.h
  - consumer/main.c
  - CMakeLists.txt
  - fixtures/vi/vi_guest.c
  - fixtures/vi/start.s
  - fixtures/vi/link.ld
  - tools/build_vi.py
  - tools/package_check.py
  - tools/check.py
  - tools/video_reference.py
  - tests/video_api.c
  - tests/allocation_api.c
  - tests/time_mmio_api.c
  - tests/surface_controls.py
  - tools/time_reference.py
findings:
  critical: 0
  warning: 2
  info: 5
  total: 7
  necessity: 1
status: issues_found
---

# Phase 15: Code Review Report

**Reviewed:** 2026-11-25T17:06:03Z
**Depth:** standard
**Files Reviewed:** 17
**Status:** issues_found

## Summary

I reviewed the Phase 15 diff against `111e41c` for the field-end latch, the frame API, the original VI guest,
the installed `--vi` consumer route and the Python verification tooling. I treated guest registers, XFB
addresses, caller buffers and ELF/DOL inputs as hostile.

The C core held up. I traced each of these and found no defect:

- **Extent and base math.** `vi_scan_geometry` masks every field. The base is at most 24 bits shifted by 5, so it
  stays under 2^29. The extent is formed in `uint64_t` and compared against `ram_size - base` only after
  `base <= ram_size`. The last row ends at or before `base + extent <= ram_size`.
- **Latch buffer bound.** Width is 16..720 and height is 1..576, so `required_bytes` is at most 829,440, which
  equals `GC_VIDEO_LATCH_BYTES`. `video_latch` writes exactly `required_bytes`, so `gc_read_video` never reads a
  stale or uninitialised byte.
- **Caller buffer.** The copy is skipped when `required_bytes` is 0 (no NULL memcpy). Otherwise it writes at most
  `required_bytes <= cap`. A blank frame is zero-filled, so no old pixel leaks.
- **Validation order and postconditions.** The order is NULL, then capability, then `struct_size`, then
  `NO_FRAME`, then buffer rules. Every refusal returns before `*info` is written. The single documented
  `GC_BUFFER_TOO_SMALL` carve-out writes `*info` only.
- **Allocation paths.** The fourth attempt frees RAM, payload and machine. `gc_reset` and a successful
  `gc_load_homebrew` clear only `video_valid`. A failed replacement keeps the frame.
- **Split invariance.** The boundary is processed once per call after the slice that reaches the deadline.
  The pre-flip parity and the boundary's own tick are captured before `vi_boundary`. The static assertion
  `K * 4096 < 36 * 342` keeps a second boundary out of one call.

Checks I ran, all in the scratchpad with no repository change:

- **Sanitizer build.** I built with `-DGAMECUBICLE_SANITIZERS=ON`. `allocation_api` and the three `video_api`
  failing-control modes passed with the exact exit-42 markers. `video_api` ran clean to completion (12 cases)
  with no ASan or UBSan report.
- **Sanitizer lane cost (known and accepted, not a finding).** Under `ctest`, `video_api` hit its 26 s timeout on
  this host. Run directly it took 39 s on the loaded host, against the 6.5 s recorded in `CMakeLists.txt`.
- **Offline tools.** `video_reference.py --check` (84 vectors, 223 tags) and `--self-test` passed.
  `build_vi.py --check` and `--self-test` (20 cases) passed.
- **Fixture identity.** The fixture SHA-256 matches the pin.

The two warnings are verification-coverage and validator-robustness gaps in `tools/build_vi.py`, not product
defects. The five info items are stale comments, dead names and one necessity note. I raised no Critical items.

## Warnings

### WR-01: The 20-case `build_vi.py --self-test` is claimed as evidence but never run by the gate

**File:** `tools/check.py:1161` (also `CMakeLists.txt:111-122`, `tools/build_vi.py:457-568`)
**Issue:** `docs/qualification.md:208` and `docs/homebrew-vi-profile.md:480` cite a 20-case `--self-test` that
refuses planted drift in the sources, recipe, oracle, product, admission, generated copies and the
implemented-form gate. Nothing executes it:

- `check.py` canonical runs only `build_vi.py --check` (line 1161), `prepare` and `generation`.
- `CTEST_REQUIRED` has no VI controls case.
- `package_check.py` never calls it.
- The surface analogue is covered by `tests/surface_controls.py`, which the plan froze. The VI replacement lives
  only in a CLI flag that no stage invokes.

The admission validator (`validate`, `expected_admission`, `check_product`, `equal`, `strict`) can therefore
regress to accept drift while the gate stays green. The `video_reference` self-test is enrolled correctly at
`check.py:558`, which makes the omission here an inconsistency rather than a design choice. I ran
`--self-test` by hand and it passes (`VI_SELFTEST_PASS cases=20`), so enrolling it costs only wall time.
**Fix:** Add a stage beside `video_reference_stage` that runs `build_vi.py --build-dir <build> --self-test`,
requires exactly one stdout line matching `VI_SELFTEST_PASS cases=20`, empty stderr and exit 0, and records the
case count in the check report. Add a validator control in the style of `video_reference_controls` that a
non-pass result is refused:

```python
def vi_selftest_stage(build):
    result = run_process([sys.executable, "-I", ROOT / "tools/build_vi.py",
                          "--build-dir", build, "--self-test"], timeout=60, separate_stderr=True)
    lines = result.stdout.splitlines()
    if result.returncode != 0 or result.stderr.strip() or lines != ["VI_SELFTEST_PASS cases=20"]:
        raise ValueError("VI admission self-test did not pass")
    return {"self_test_cases": 20}
```

### WR-02: `build_vi.py` validators subscript the oracle unchecked, so malformed input escapes as a raw traceback

**File:** `tools/build_vi.py:303-330` (and the handler at `tools/build_vi.py:624-630`)
**Issue:** The module's contract is that tool, input or producer failure exits 1 with `VI_PROOF_FAIL: <reason>`
on stderr. `check_product` indexes `oracle['entry']`, `['palette_address']`, `['mailbox_address']`,
`['mailbox_words']`, `['xfb_a']['virtual']`, `['xfb_a']['bytes']` and the `xfb_b` equivalents directly. The
`oracle` argument has only been checked to be a `dict`, so a missing or mistyped key raises `KeyError` or
`TypeError`.

I confirmed this. On a scratch copy of `fixtures/vi` with `xfb_b.virtual` deleted, `build_vi.validate(copy)`
raises `KeyError: 'virtual'`. The `__main__` handler catches only `ValueError, OSError, TimeoutExpired,
TarError, struct.error, JSONDecodeError`, so the user sees a traceback and the documented marker is absent.
`SelfTestFailure` (line 453) escapes the same way. The gate still fails closed on the non-zero exit, but a
validator that does not turn bad input into its own refusal weakens both the `--check` output contract and the
`refused()` self-test helper. That helper only treats `ValueError` as a refusal, so a drift that happens to
trigger `KeyError` crashes the self-test instead of being counted.
**Fix:** Validate the oracle shape up front, with the same `require` style used elsewhere, before any
subscripting:

```python
def check_product(oracle, product):
    require(type(oracle) is dict and all(key in oracle for key in
            ('entry', 'palette_words', 'palette_address', 'mailbox_address', 'mailbox_words',
             'xfb_a', 'xfb_b')), 'vi oracle shape')
    for name in ('xfb_a', 'xfb_b'):
        require(type(oracle[name]) is dict and type(oracle[name].get('virtual')) is int
                and type(oracle[name].get('bytes')) is int, 'vi oracle ' + name)
    ...
```

Add `KeyError, TypeError, IndexError, SelfTestFailure` to the `except` tuple, or convert them at the call site.
Add one `refused(...)` self-test case that deletes an oracle key.

## Info

### IN-01: Impossible-state guard in the latch call: `&& m->video`

**File:** `src/machine.c:656`
**Category:** necessity
**Issue:** `if (vi_boundary(&m->vi) && m->video) video_latch(...)`. Within the current profile table, the null
`m->video` state cannot occur on a timed machine. `profile_desc` (lines 107-111) sets `timed=1` only on the
`homebrew-vi-1` row. The same row carries `GC_CAP_VIDEO`, and `create_homebrew` (lines 353-356) allocates
`m->video` if and only if `row->caps & GC_CAP_VIDEO`, failing the create otherwise. So `m->timed` implies a
non-NULL `m->video` whenever this line runs.

The guard defends against a future timed profile without video, which no row or test instantiates. Because it
rests on an anticipated profile rather than on the repository, I rate it Info (judgment), not Warning.
**Fix:** Either keep it and say so in a one-line comment (`/* a timed profile without GC_CAP_VIDEO would have no
latch buffer */`), or key the call on the capability the allocation already uses (`profile_desc[m->profile].caps &
GC_CAP_VIDEO`) so the two sites cannot drift. Alternatively drop the test and `assert` the invariant in the test
variant. Either way the invariant should be written down in one place.

### IN-02: Header comment of `tests/video_api.c` contradicts the file

**File:** `tests/video_api.c:4-5` and `:11-12`
**Issue:** Line 4 says the programs are hand-assembled and "no producer, generated header or fixture is
needed". The file includes the generated `vi_fixture.h` (line 22) and runs the compiled guest in
`video_guest_oracle`, `video_split_invariance` and `video_controls`. Lines 11-12 say `tools/video_reference.py`
was "added by a later plan of this phase". It exists, is enrolled and is invoked by the gate. The comment
blocks that state the independence rule are the first thing a maintainer reads when a tagged literal disagrees
with the reference. Stale statements there invite the wrong fix.
**Fix:** Reword lines 4-5 to say "hand-assembled cases need no fixture; the compiled-guest cases use the
admitted `vi_fixture.h`". Delete "(added by a later plan of this phase)".

### IN-03: Dead names in the new Python tools

**File:** `tools/build_vi.py:25`; `tools/video_reference.py:146` and `:171`
**Issue:** `import os` in `build_vi.py` is never used; an AST scan confirms no `os.` reference. In
`video_reference.py`, `EDGE_LO` (tuple unpack at line 146), `MAX` (same tuple) and `MIB` (line 171) are assigned
and never read. The scene table refers to a blob set named `"MAX"` and `"EDGE"` as strings, which does not use
the variables.
**Fix:** Remove `import os`. Drop `EDGE_LO`, `MAX` and `MIB`, adjusting the tuple at line 146 to
`LOW, HIGH, TOP24, EXACT, MAX_END`.

### IN-04: CMake `--generate` command does not depend on every file the generator reads

**File:** `CMakeLists.txt:111-116`
**Issue:** `build_vi.py --generate` calls `validate()`. That reads `fixtures/vi-probe/probe-report.json` (its
SHA-256 is recorded in the admission and its twelve forms drive the gate). It also imports `tools/probe_vi.py`
(the counting rule and ELF analysis) and `tools/build_surface.py` (the pinned argv, toolchain pins and archive
digest). `DEPENDS` lists only `tools/build_vi.py` and the `fixtures/vi/*` files. Changing a pin in
`build_surface.py`, the cut in `probe_vi.py` or the probe report will not re-run generation in an incremental
build. The canonical lane re-validates through `build_vi.generation` and `--check`, so the gate is protected.
Only a plain `cmake --build` can keep a stale header after such a change.
**Fix:** Add `tools/probe_vi.py tools/build_surface.py fixtures/vi-probe/probe-report.json` to the `DEPENDS` list.

### IN-05: Public header organisation and one under-specified status comment

**File:** `include/gamecubicle/gamecubicle.h:22` and `:170-224`
**Issue:** `gc_read_memory` (line 224) now sits after the video block and its "Non-claims" list. A reader can
attach those non-claims to the memory inspector. It is also separated from the other inspectors that its own
comment (lines 143-148) describes. The enum comment `GC_NO_FRAME /* 7: ... before the first field end */`
omits the reset and replacement cases that the prose at line 189 includes.
**Fix:** Move `gc_read_memory` back beside the other inspectors, above the video section, or end the video block
with a clear marker. Extend the enum comment to "before the first field end since create, reset or a successful
replacement".

---

_Reviewed: 2026-11-25T17:06:03Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
