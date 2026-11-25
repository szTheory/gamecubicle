---
phase: 14-guest-time-address-windows-and-polled-vi-timing
reviewed: 2026-11-25T04:52:39Z
depth: standard
files_reviewed: 17
files_reviewed_list:
  - CMakeLists.txt
  - README.md
  - docs/homebrew-profile.md
  - docs/homebrew-vi-profile.md
  - docs/qualification.md
  - fixtures/original-sum.json
  - include/gamecubicle/gamecubicle.h
  - src/machine.c
  - src/test_alloc.h
  - src/vi.h
  - tests/allocation_api.c
  - tests/forms_api.c
  - tests/time_mmio_api.c
  - tools/check.py
  - tools/forms_reference.py
  - tools/package_check.py
  - tools/time_reference.py
findings:
  critical: 0
  warning: 4
  info: 9
  total: 13
  necessity: 1
status: issues_found
---

# Phase 14: Code Review Report

**Reviewed:** 2026-11-25T04:52:39Z
**Depth:** standard
**Files Reviewed:** 17
**Status:** issues_found

## Summary

Scope: the Phase 14 diff (`baccdba..HEAD`) of the portable C core (`src/machine.c`, `src/vi.h`), the additive public
header, the new `time_mmio_api` / `allocation_api` tests, the independent derivation `tools/time_reference.py`, the
`tools/check.py` / `tools/package_check.py` enrollment, and the documentation.

No memory-safety, undefined-behavior, state-preservation or ABI defect was found in the C core. What I did to try to
break it (all in scratch copies outside the repository; the repository is unmodified):

- Read every new accessor, the slice-to-deadline loop in `gc_advance`, the VI register file, the constructor unwind
  paths and `gc_destroy`. Address-window arithmetic is range-checked before any pointer is formed, the single
  `step()` call site advances time only on success, divisors are constants, the 64-bit tick and time-base math cannot
  overflow in any reachable run, and every refused-call path leaves `*out` and machine state untouched.
- Ran two differential fuzzers of my own. First, under ASan/UBSan: 9,000 hostile instruction streams (RAM edges,
  alias edges, VI holes, odd widths) across call budgets 1, 17 and 4096. Second, optimized and without sanitizers:
  1,200 timing-register programs (random VTR, VTO, VTE, HTR0, DI0 to DI3, sampled and hashed in a loop) across six
  call budgets for 4.5 million retired instructions each. No sanitizer report, no schedule-dependent state,
  `ticks == 3 * retired` always.
- Ran both canonical lanes (`tools/check.py --build-dir build` and `--sanitizers`) on a clean archive of HEAD: both
  pass, including the time reference stage and its controls.
- Ran mutation testing (191 operator mutants of the changed lines plus about 30 targeted mutants; 27 operator mutants survived). Almost every survivor is
  equivalent (redundant range checks, `room <` versus `room <=`, `+`/`-` of a base that is `0x80000000`), and the
  documented equivalent-mutant list is accurate. The survivors that are not equivalent are the evidence for WR-01,
  WR-04, IN-07 and IN-09 below.

The defects found are in test strength, one false design comment, and documentation that claims more than the gates
enforce. They are listed below; none changes runtime behavior.

## Narrative Findings (AI reviewer)

## Warnings

### WR-01: DI2/DI3 beam compare, status read/clear indexing and status isolation have no oracle test

**File:** `tests/time_mmio_api.c:1327-1329` (also `1066-1073`), `src/vi.h:155-159,186,199-200`
**Issue:** Every beam-driven interrupt vector programs only DI0 and DI1 (`TAIL_INT0` and `TAIL_INT1` read `0x30` and
`0x34`; the one DI3 vector at `1066-1073` only proves that a store never sets the status bit). Each of these mutants
of a scratch copy of HEAD passed the entire ctest suite (all ten tests, including `time_mmio_api` and the private
`allocation_api` stream):

- `src/vi.h:155` `k < 4` changed to `k < 2` (DI2 and DI3 are never compared);
- `src/vi.h:186` status-read index `(offset - 0x30u) >> 2` aliased to DI0/DI1 (`... & 1u`);
- `src/vi.h:200` status-clear index aliased the same way;
- `src/vi.h:198` any store to a read-write register clears every status;
- `src/vi.h:200` a DI-high clear clears every status instead of its own;
- a status that is held across a field start being cleared there;
- `src/vi.h:120` equalization mask `15u` changed to `7u` (no vector uses equalization 8 to 15; the all-maximum
  programming falls back to 525 either way).

The reference already models all four compares (`tools/time_reference.py:281-287`), so the oracle exists but no C
vector asks it. `docs/homebrew-vi-profile.md:228` and `docs/qualification.md:148` describe DI0 to DI3 as covered by
closed-form vectors.
**Fix:** Add tagged vectors and matching derivations: (1) program DI2 (VCT 4, HCT 1) and DI3 (VCT 5, HCT 1) and poll
`0x38` / `0x3C` to the exact retired counts; (2) hold two statuses set across a half-line boundary, clear one with its
own store and assert the other is still set; (3) store to a non-DI register (for example VTR) while a status is set
and assert it survives; (4) hold a status across a field start; (5) one VTR with equalization 8 to 15 and a small
active-line count so the field length is not clamped.

### WR-02: Comment claims profile ids are compared only in the constructor and the table, but behavior compares them at six sites

**File:** `src/machine.c:82-84` (claim), `src/machine.c:81,250,257,306,599,611` (counter-evidence)
**Issue:** The comment says "Profile ids are compared only in the constructor option validation and in this table;
behavior reads the descriptor flags copied into the machine (timed, windows), so a new profile cannot be missed at a
site." That is false. `homebrew_family()` (line 81) compares `m->profile != GC_PROFILE_SYNTHETIC`; it is called from `gc_destroy` (301),
`gc_load_homebrew` (357) and `step()` (389), where its result gates about twenty decode forms; lines 250, 257, 306, 599
and 611 compare `GC_PROFILE_SYNTHETIC` directly. The table's `family` column is read only in `gc_create_homebrew_ex` (line 351), never
copied into the machine, so a profile row with `family = 0` that is not the synthetic profile would be decoded and
destroyed as a homebrew machine. The comment gives false assurance for exactly the future change it describes.
**Fix:** Copy `family` into the machine next to `timed` and `windows`, make `homebrew_family()` read it, add a
`completes_at_pc` (or similar) descriptor flag for the synthetic completion and reset sites, and keep the sentence; or
correct the sentence to say which sites still compare `GC_PROFILE_SYNTHETIC`.

### WR-03: "Every expected value that carries a specification fact has an independent derivation" is not true of `allocation_api.c`, which holds the only non-zero TBU evidence

**File:** `docs/homebrew-vi-profile.md:310-312` (claim); `tests/allocation_api.c:167,239,264,279,298`; `tools/check.py:72`
**Issue:** `tools/time_reference.py` and its gate (`TIME_REFERENCE_C_FILE`, `check.py:72`) cover only
`tests/time_mmio_api.c`. `tests/allocation_api.c` carries untagged expected values that are spec facts or derived
from them: capability sums `7687u` / `1543u`, the VTR reset `0x0F06`, `486000000`, and the whole time-base wrap
vector set (`0xFFFFFFFE`, `4294967297`, `4294967298`, `51539607570`, `51539607579`, the TBL/TBU register tables).
These are the only checks that drive `(uint32_t)(timebase >> 32)` (`src/machine.c:482`) to a non-zero value: every
TBU expectation in `time_mmio_api.c` is 0. I recomputed the wrap literals by hand and they are correct, so this is an
ancestry gap, not a wrong value; but AGENTS.md asks for independent expected-result ancestry and the sentence says
all of them have it. A change to the TBU shift that is mirrored in the literals would pass.
**Fix:** Derive the wrap vectors in `time_reference.py` (it already interprets `mfspr` / `mftb` and the time base) and
either tag them in `allocation_api.c` and extend the check to that file, or move them to a tagged vector set. Until
then narrow the sentence to "every tagged literal of `tests/time_mmio_api.c`".

### WR-04: The 192-program MMIO fuzz cannot reach a field start or the timing-register latch, and its vacuity gate does not measure the VI states it exists for

**File:** `tests/time_mmio_api.c:1748-1763,1857-1891,1912-1914`
**Issue:** `FUZZ_RETIRED` is 12,288 retired instructions, which is 36,864 ticks, while the first field start is at
tick 8,108,100 (index 2,702,700). I instrumented a scratch copy (a print in `vi_boundary`) and ran only
`mmio_stream_fuzz`: the 576 runs (192 programs times 3 schedules) processed 576 half-line boundaries in total (wild
programs fault early), 0 field starts, and the beam set DI0 never, DI1 in 21 runs, DI2 and DI3 in 3 runs each (one
program). So the fuzz never exercises `vi_latch` after reset, the parity flip, the frame-counter reset or the clamps,
which are the project-defined deviations the profile document is built around. The non-vacuity gate
(`1912-1914`) counts only fault and exhausted outcomes, and the header comment (`1757-1759`) says the loops read the
device "after every half-line" as if that were exercised. The complementary `private_vi_stream`
(`tests/allocation_api.c:342`) does reach field starts but checks only `gc_test_vi_consistent` on a single schedule,
so no test compares randomly programmed timing registers across call splits. My out-of-tree differential run (item
2 in the Summary) found no divergence, so this is a coverage gap, not a defect.
**Fix:** Run the loop-mode programs for more than one field (about 2.8 million retired, or program a short field so
a field start falls inside 100,000 retired) under the same three schedules, and add a gate that counts programs
whose final registers show a nonzero boundary count, a set status and a field start, failing when any class is empty.

## Info

### IN-01: Impossible-state guard in `fetch_slow`; the documented misaligned-fetch fault cannot be exercised

**File:** `src/machine.c:240` (also `602`), `docs/homebrew-vi-profile.md:110-112`
**Category:** necessity
**Issue:** `(pc & 3u)` can never be true: `gc_plan_entry` rejects an entry with `entry & 3` (`src/load_plan.h:46`),
every next-pc value is `pc + 4`, `pc + displacement` with displacement masks `0x03fffffc` / `0xfffc`, or `lr & ~3`.
The mutant `3u` to `4u` at line 240 survives the whole suite for that reason, and the profile document states that a
fetch from a misaligned address ends in `GC_FETCH_FAULT`, which no program can reach. This rests partly on judgment
(a future branch-to-register form could change it), so Info.
**Fix:** Keep one check at the call site, record the invariant ("pc is always word aligned") in a comment, and drop
the misaligned-fetch sentence from the document or mark it as unreachable by construction.

### IN-02: `docs()` phrase check for `model_version` cannot fail, and its control covers one of four combinations

**File:** `tools/check.py:178,205,247-249`
**Issue:** `TIME_PHRASES` is `("never hardware cycles", "model_version")`, searched as substrings in the header and in
`docs/homebrew-vi-profile.md`. `model_version` is the name of a struct member in the header
(`include/gamecubicle/gamecubicle.h:160`) and of a table row in the document, so that half of the check cannot fail
unless the struct is deleted. `docs_controls` removes only `TIME_PHRASES[0]` and only from the header, so a change that
checked one phrase or one file would still pass its control.
**Fix:** Search for sentences instead of identifiers (for example "model_version changes whenever"), and have the
control remove each phrase from each file in turn, as the heading controls already do.

### IN-03: Size-prefix compatibility is tied to `sizeof` of the current struct

**File:** `include/gamecubicle/gamecubicle.h:154-155`, `src/machine.c:348,640`
**Issue:** The header says "v1 layout is 32 bytes" and the document says "below the v1 size", but the code and the
header sentence compare `struct_size < sizeof(gc_guest_time)` and `< sizeof(gc_create_options)`. The first time either
struct gains a field, every existing caller (who sets the old size) is refused instead of being served a prefix. The
two structs also use different widths for the prefix (`size_t` and `uint32_t`).
**Fix:** Name the minimum (`GC_GUEST_TIME_V1_SIZE`, `GC_CREATE_OPTIONS_V1_SIZE`), compare against those, and fill only
`min(struct_size, sizeof)` bytes; or state in the header that growth requires a new function.

### IN-04: Public sources reference private planning artifacts

**File:** `src/vi.h:138`, `tests/time_mmio_api.c:882,1749`, `tools/time_reference.py:4,49,54,230`
**Issue:** AGENTS.md asks that public artifacts be self-contained. These comments point to locators a public reader
cannot resolve: "a later plan latches the picture base here", "the phase's source record", "the seed of the Phase 13
homebrew campaign", "[ASSUMED A2]", "the plan states", "polled-timing plan".
**Fix:** Replace them with the fact itself or a public citation (the sources table already in
`docs/homebrew-vi-profile.md`), and name the seed's origin in the comment instead of a phase.

### IN-05: `tools/forms_reference.py` is a dependency of the time derivation but is not bound into producer evidence

**File:** `tools/time_reference.py:33`, `tools/check.py:697-709,796`
**Issue:** `time_reference.py` imports `forms_reference.py` for the instruction encoders, so a wrong encoder changes
every tagged word. Phase 14 added `tools/time_reference.py` to the evidence sources and stale probes but not its
import, so an edit to `forms_reference.py` leaves the recorded producer evidence valid for the standalone package
check. The canonical run re-executes both scripts, so this affects the stored receipt only.
**Fix:** Add `tools/forms_reference.py` to `producer_evidence` sources, `producer_evidence_controls` and the stale
probes.

### IN-06: "The normal archive exports exactly two new symbols" is true but not gated

**File:** `docs/qualification.md:148`, `tools/check.py:897-904`
**Issue:** `validate_private_build` checks that the private symbols exist in the private archive and that no `gc_test_*`
symbol is in the normal one. Nothing records the normal archive's exact export list, so a leaked helper that does not
start with `gc_test_` would pass. I confirmed with `nm -g` that today exactly `gc_create_homebrew_ex` and
`gc_read_guest_time` were added.
**Fix:** Assert the normal archive's exact public symbol set, or reword to "no `gc_test_` symbol".

### IN-07: The alias end-of-RAM tests probe only the exact boundary

**File:** `tests/time_mmio_api.c:820-825`, `src/machine.c:108`
**Issue:** The fault vectors use `0x81800000` and `0xC1800000`. The mutant `o > GC_HOMEBREW_RAM_SIZE` to
`o > GC_HOMEBREW_RAM_SIZE + 4u` survives: for a byte store at `0xC1800001` to `0xC1800004` the unsigned `RAM_SIZE - o`
wraps and the store would write up to four bytes past the allocation. Removing the first check entirely is caught
(the hardware-window addresses reach it), so the guard is exercised but not at its edge, which is the case the
header comment (`"offsets are range-checked before any pointer is formed"`) is about.
**Fix:** Add `0xC1800001`, `0xC1800004`, `0x81800001` and `0xFFFFFFFF` to the byte-store and `dcbf` vectors in
`window_fault_postconditions`.

### IN-08: "VI state ... unchanged" on every fault is not observable by any test

**File:** `docs/homebrew-vi-profile.md:117-119`, `tests/time_mmio_api.c:730-749`
**Issue:** The snapshot compares registers, LR, CTR and ticks, and `ram_is_image` compares RAM; none reads the VI
file, and after a sticky fault the guest cannot run, while `gc_reset` clears the VI file. The claim is true by
inspection of the accessors but has no evidence behind the sentence that says it does.
**Fix:** Use the private seam: a `gc_test_vi_digest` compared across a fault, or soften the sentence to "by
construction".

### IN-09: Unused tagged macro and an always-true condition

**File:** `tests/time_mmio_api.c:1343`, `src/vi.h:117`
**Issue:** `HLW_NOMINAL` carries `ref:vi_hlw_nominal` but nothing reads it (one occurrence in the file), so the tag
verifies a value no check uses. In `vi_latch`, `hlw <= GC_VI_HLW_MAX` is always true because `hlw` is masked to nine
bits and `GC_VI_HLW_MAX` is 511; the mutant that widens the mask is equivalent for that reason.
**Fix:** Use `HLW_NOMINAL` in the `HLW429_*` vectors or drop it; drop the dead comparison or move the bound into a
`_Static_assert` next to the mask.

---

_Reviewed: 2026-11-25T04:52:39Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
