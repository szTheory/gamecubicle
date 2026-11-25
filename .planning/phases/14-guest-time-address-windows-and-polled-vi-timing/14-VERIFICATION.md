---
phase: 14-guest-time-address-windows-and-polled-vi-timing
verified: 2026-11-25T06:03:13Z
status: passed
score: 12/12 must-haves verified
covered_files:
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-01-PLAN.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-01-SUMMARY.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-02-PLAN.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-02-SUMMARY.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-03-PLAN.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-03-SUMMARY.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-04-PLAN.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-04-SUMMARY.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-05-PLAN.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-05-SUMMARY.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-06-PLAN.md"
  - ".planning/phases/14-guest-time-address-windows-and-polled-vi-timing/14-06-SUMMARY.md"
  - "CMakeLists.txt"
  - "README.md"
  - "docs/homebrew-profile.md"
  - "docs/homebrew-vi-profile.md"
  - "docs/qualification.md"
  - "fixtures/original-sum.json"
  - "include/gamecubicle/gamecubicle.h"
  - "src/machine.c"
  - "src/test_alloc.h"
  - "src/vi.h"
  - "tests/allocation_api.c"
  - "tests/forms_api.c"
  - "tests/time_mmio_api.c"
  - "tools/check.py"
  - "tools/forms_reference.py"
  - "tools/package_check.py"
  - "tools/time_reference.py"
covered_digest: "v4:sha256:7f02456ab5e97c1bcc8b942a9cac32f75b6bbc8d9adbd4356efbbcd9faec2c8b"
behavior_unverified: 0
overrides_applied: 0
advisory:
  - finding: "Local advance-cost benchmark: the median of the Phase 14 core reads about 5% to 23% above the pre-phase core on both workloads, and the surface minimum exceeded its stated +15% tolerance in 2 of the 7 recorded runs (1.200, 1.195). The verifier's four extra runs on a host at load 8 to 9 read store_loop minimum 0.984 to 1.102 and surface minimum 1.012 to 1.061, medians 1.12 to 1.22."
    category: other
    reason: "Non-gating by requirement (SEAM-02: not a CI gate). The +20% reopen condition on the long store_loop workload was never met (highest minimum ratio seen in 11 runs: 1.102). An idle-host re-measurement with a longer surface window is recommended before Phase 15 adds scanout work to the same loop."
    evidence_status: "11 local runs (7 recorded in 14-BENCHMARK.md, 4 by this verifier), all on a shared loaded host; no cause inferred"
---

# Phase 14: Guest time, address windows and polled VI timing Verification Report

**Phase Goal:** A new additive profile gives a guest a deterministic model clock, cached/uncached/hardware address windows and a guest-programmable VI whose polled field and frame counts follow closed-form arithmetic, with every existing profile unchanged.
**Verified:** 2026-11-25T06:03:13Z (repository HEAD 05b0418, working tree clean before and after every check)
**Status:** passed
**Re-verification:** No, initial verification

Stance taken: SUMMARY.md claims were treated as unproven. Every truth below was re-checked against the source,
the public header, the built archive, freshly re-run canonical lanes, and a verifier-written driver that uses only
the public header and archive (outside the repository, in the session scratchpad).

## Goal Achievement

### Observable Truths (ROADMAP success criteria, then plan-level additions)

| #  | Truth | Status | Evidence |
|----|-------|--------|----------|
| 1  | SC1: a caller can create the new profile, read u64 ticks, K (<=3) and model version through `gc_read_guest_time`; `gc_advance`, `GC_MAX_BUDGET` and existing profiles behave as before; docs state ticks are not hardware cycles | VERIFIED | Verifier driver: `gc_create_homebrew_ex` with `GC_PROFILE_HOMEBREW_VI` gives id 2, name `homebrew-vi-1`, caps 7687; `gc_read_guest_time` returns struct_size 32, 486000000, K=3, model_version 1, ticks 0 at creation and 300/timebase 25 after 100 retired; flat and synthetic return `GC_UNSUPPORTED_CAPABILITY` with a poisoned `struct_size=0` output byte-identical. `GC_MAX_BUDGET` 4096 and all prior enum values are not in the header diff (46 insertions, 2 deletions, the two deletions are a reformatted enum line with the same values 0 and 1 plus a comment line). Header comment carries "never hardware cycles" and "model_version"; `docs/homebrew-vi-profile.md` lines 46-55 state it and that K=3 is arbitrary. Re-run differential (20,006 synthetic + 20,000 flat programs, 4 budget patterns, 1,012,971 lines) of pre-phase core vs HEAD is byte-identical. |
| 2  | SC2: guest time-base reads (`mftb`/`mfspr`, TBL/TBU) give closed-form model-clock values including 32-bit wrap, identical across budgets 1, 17, 4096 | VERIFIED | Decode at `src/machine.c:477-489`, gated on `m->timed`, after the exact SPR8 moves; `number = ra | (rb << 5)` hand-checked against 268/269 and the pinned words 0x7C6C42A6 / 0x7C6C42E6. Driver: all four spellings, rD in {3,4,5,6,8,31}, indices 0..8 give floor(i/4); burner n=1,000,003 reads 250,001 under schedules 1, 17, 4096 and 1/17/4096/3/4095, ticks = 3 x retired; flat refuses `mfspr 3,268` with retired 0 and the word recorded. Wrap: my own private-seam driver (compiled with `GC_TEST_ALLOCATIONS`, outside the repo) sets ticks to 12 x 0xFFFFFFFE and reads TBL 8 / TBU 1 at index 40 under all four schedules; `allocation_api` `private_time_wrap` (retry idiom, TBL 0xFFFFFFFE, 0xFFFFFFFF, 0, 1) passes in both lanes. |
| 3  | SC3: cached 0x80000000, uncached 0xC0000000 aliases and the 0xCC000000 hardware window; unmapped and misaligned/wrong-width access faults with existing semantics; flat profile still faults at 0xCC000000 | VERIFIED | `src/machine.c:105-247` (alias_offset range-checked before any pointer, `mem_*_slow` bodies, `fetch_slow`). Driver: store 0xCAFEBABE via cached, read via uncached, byte store through uncached seen via cached; VTR reads 0x0F06 at 0xCC002000; `gc_read_memory` accepts 0x80004000 and refuses 0xC0004000 and 0xCC002000 with the buffer untouched; word loads at 0x81800000, 0xC1800000, 0xCC010000, 0xCBFFFFFC, 0x7FFFFFFC fault `GC_MEMORY_FAULT` with the word recorded and rD unchanged; 8-bit store, misaligned half and hole offset in the VI block fault; flat profile faults at 0xCC000000 and 0xC0000000. `window_fault_postconditions` also sweeps every byte from one to one word past both RAM ends (IN-07 fix present at `tests/time_mmio_api.c:831-846`). |
| 4  | SC4: `GC_CAP_GUEST_TIME` 2048 and `GC_CAP_MMIO` 4096 only on the new profile; synthetic 7 and homebrew 1543 unchanged | VERIFIED | Descriptor table `src/machine.c:96-100`; driver asserts caps 7687 / 1543 / 7 and `gc_require_capabilities(synthetic, GC_CAP_MMIO)` refused; `time_profile_caps` passes; planted mutant dropping MMIO from the VI row is detected. |
| 5  | SC5: guest can program and read back VI timing, display-config and XFB-address registers per a literal table cross-checked against a second independent source; DPV/DI polling shows NTSC field and frame counts matching closed-form arithmetic (525 half-lines, 59.94 Hz anchor), split-invariant, at most one VI deadline per advance call | VERIFIED | Table `src/vi.h:58-93` has 34 mapped halves; a script cross-check of it against `14-VI-SOURCES.md` gives 34/34 rows, 0 mask or reset mismatches, 29 two-source and 5 single-source rows labeled, all 11 timing-critical rows two-source. Both sources were freshly re-fetched by the verifier and their SHA-256 digests (and sizes) equal the recorded ones (libogc `video.c` b17c222e..., 77,575 bytes; community document chapter 5 bba6982d..., 549,780 bytes); libogc's NTSC interlaced table gives equalization 6, 240 active, 24/25 pre, 3/2 post, 525 half-lines, half-line width 0x1AD (3x6+24+480+3 = 525 and 18+25+480+2 = 525), and its position code `2(vpos-1)+(hpos-1)/hlw` is the inverse of the project's DPV model. `_Static_assert` at `src/vi.h:44-46` proves 486e6 x 1001 = 36 x 429 x 525 x 60000 (59.94 Hz, field 8,108,100 ticks, frame 16,216,200). Driver (verifier-derived expectations): DPV poll to 2, 3 and 100 exits after exactly 10,301, 20,597 and 1,019,309 retired (and not one retirement earlier) under four schedules; DPV 525 then wrap to 1 at 5,405,405 retired (16,216,215 ticks); INT0 (reset VCT 263 / HCT 430) sets at 2,702,705 retired; a store with bit 15 set never sets INT, a bit-15-clear store clears it; VTR store reads back through mask 0x3FFF, DPV store ignored, DI0 mask 0x13FF. One boundary per call: `_Static_assert` at `src/vi.h:41-42` (K x 4096 = 12,288 < 36 x 342 = 12,312); a K=4 scratch mutant fails the build on that assertion. |
| 6  | Plan 01: `gc_create_homebrew_ex` option validation (NULL, short struct_size, nonzero flags, synthetic or unknown profile) refuses before allocation and leaves `*out` untouched | VERIFIED | `src/machine.c:351-358` (range-checked descriptor lookup is the only id validation); driver sentinel `*out` unchanged for synthetic, 99, flags 1, struct_size-1; `time_options_contract` (35 checks) and `alloc_ex_constructor` pass. |
| 7  | Plan 01: faulting or refused instruction adds no model time; `gc_reset` and `gc_load_homebrew` restart ticks at 0 | VERIFIED | `m->ticks += K` only after `++progress.retired` (`src/machine.c:613-614`); `gc_reset` zeroes ticks and calls `vi_reset`; planted "time added on fault" mutant detected; `allocation_api` checks a failed replacement preserves ticks and VI state and a successful one restarts both. |
| 8  | Plan 02: 34 VI halves read/write per the literal table; DPV/DPH stores ignored; a DI-high store can clear but never set INT; 32-bit access is two 16-bit halves (lower address first); no partial effect when either half is a hole | VERIFIED (atomicity clause is a disclosed non-claim) | Driver covers masks, DPV ignore, DI set/clear. `hw_read32`/`hw_write32` look up both halves before either access (`src/machine.c:120-132`). A script over `src/vi.h` shows no word-aligned offset has exactly one mapped half, so the no-partial-effect clause is unreachable through the public API; the docs state this (`docs/homebrew-vi-profile.md:132-134`) and it is not claimed as tested. Not counted as unverified: no human action or test can exercise it until a device with a half-mapped pair exists. |
| 9  | Plan 03: documented latch rule (timing registers VTR/VTO/VTE/HTR0/HTR1 latched at field start; DI0..3 compared live) and DCR ENB=0 with a free-running beam; misprogramming never divides by zero or reads out of bounds | VERIFIED | `src/vi.h:109-161` (clamps HLW [342,511], field [1,2047], nominal fallback, constant divisors); `vi_misprogramming` (35,518 checks) passes under ASan/UBSan; the HLW-clamp-removed and slice mutants are detected; the three deviations are in `docs/homebrew-vi-profile.md` "Project-defined choices and conflicts" and flagged hardware-unverified. |
| 10 | Plan 04: every tagged `time_mmio_api.c` literal is re-derived by `tools/time_reference.py` without emulator output; 16 named cases; planted mutants detected | VERIFIED | `python3 -I tools/time_reference.py --check tests/time_mmio_api.c` gives `TIME_REF_PASS vectors=174 tags=268`; `--self-test` gives `TIME_REF_SELFTEST_PASS cases=4 known_answers=14`. `./build/time_mmio_api` prints exactly the 16 expected cases (65,025,407 checks, ndebug true); `--wrong-result` exits 42 with stderr exactly `EXPECTED_TIME_WRONG_RESULT observed=3000 expected=2000`. Verifier planted 13 fresh mutants (K 3 to 2, divisor 12 to 8, HCT half flipped, DPV off by one, boundary `>` for `>=`, uncached word write lost, windows on the flat row, time on fault, TBU shift 32 to 31, MMIO cap dropped, SPR 270 accepted, misaligned VI half accepted, HLW clamp removed): 12 detected by `time_mmio_api` (one by timeout), and the TBU-shift survivor is caught by `allocation_api` `private_time_wrap` (the disclosed WR-03 ancestry split: only the private seam drives TBU nonzero). |
| 11 | Plan 05: private seam and allocation inventory (8 cases) enrolled; normal archive exports no `gc_test_` symbol; docs gate; one reviewed admission | VERIFIED | `ctest -N` lists 10 tests; `nm -gU build/libgamecubicle.a` = 18 symbols = the 16 baseline symbols plus exactly `gc_create_homebrew_ex` and `gc_read_guest_time`, 0 `gc_test_`; `fixtures/original-sum.json` diff is the single `source_sha256` line and equals `shasum -a 256 tools/check.py` (f6964daf...); both lanes pass with `allocation_cases` 8, `time_cases` 16. |
| 12 | Plan 06: existing docs point to the new profile and keep exact limits; stale Phase 13 prose fixed without changing a vector; existing evidence byte-identical | VERIFIED | `homebrew-vi-1` pointers in README (1), `docs/qualification.md` (6), `docs/homebrew-profile.md` (4) with the non-claims; `FORMS_REF_PASS vectors=224 tags=651`, forms self-test passes; `git diff 92e6fc0 HEAD` of `tests/forms_api.c` and `tools/forms_reference.py` is comments only; no diff at all for `consumer/`, `.github/`, `tools/bench.py`, `tools/build_surface.py`, `tests/native_api.c`, `tests/homebrew_api.c`, `tests/surface_api.c`, `docs/libfuturo-fit.md`. Normalized receipts of the freshly re-run lanes equal `build-phase14-baseline/` in both lanes, including `package.fixture_sha256`, `package.surface_output`, `forms_reference`, `campaign` and the compiled/surface product digests. |

**Score:** 12/12 truths verified (0 present-but-behavior-unverified, 0 overrides)

### Deferred Items

None. Nothing failed, so nothing was matched against Phase 15.

### Advisory (New Scope, Unevidenced)

| # | Finding | Category | Why Advisory |
|---|---------|----------|--------------|
| 1 | Benchmark medians read about 5% to 23% above the pre-phase core; surface minimum exceeded +15% in 2 of 7 recorded runs; verifier's 4 extra runs: store_loop min 0.984 to 1.102, surface min 1.012 to 1.061 | other | SEAM-02 makes the benchmark non-gating; the +20% reopen condition on the long workload is not met; idle-host re-measure recommended before Phase 15 touches the same loop |

### Required Artifacts

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `include/gamecubicle/gamecubicle.h` | additive profile, options, guest-time, capabilities | VERIFIED | `gsd verify.artifacts` 5/5 for plan 01; diff additive |
| `src/vi.h` | time constants, 64-row descriptor table, beam, clamps, assertions | VERIFIED | 204 lines, all static, read in full |
| `src/machine.c` | descriptor rows, windows, fetch alias, slice-to-deadline, time-base decode, `gc_read_guest_time` | VERIFIED | read in full; one `step()` call site; RAM fast-path lines unchanged |
| `src/test_alloc.h` | private seam declarations | VERIFIED | guarded by `#error` unless `GC_TEST_ALLOCATIONS` |
| `tests/time_mmio_api.c` | 16 cases + `--wrong-result` | VERIFIED | 2,138 lines; enrolled with `add_test` (timeout 24) and sanitizer lines |
| `tests/allocation_api.c` | 8 cases incl. private wrap and VI stream | VERIFIED | passes in both lanes |
| `tools/time_reference.py` | stdlib-only independent derivation | VERIFIED | check and self-test pass |
| `docs/homebrew-vi-profile.md` | eight required headings, TIME-03 phrases, non-claims | VERIFIED | 361 lines, read lines 1-135 and grep of the rest; `check.docs()` passes in both lanes |
| `14-VI-SOURCES.md` | per-row second-source record | VERIFIED | 34 rows, digests re-confirmed against fresh fetches |
| `14-BENCHMARK.md` | dated A/B record with candid caveat | VERIFIED | records the runs that exceeded the surface tolerance instead of dropping them |
| `CMakeLists.txt`, `tools/check.py`, `tools/package_check.py`, `fixtures/original-sum.json` | enrollment | VERIFIED | see truth 11 |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | -- | --- | ------ | ------- |
| `tests/time_mmio_api.c` | `include/gamecubicle/gamecubicle.h` | `#include "gamecubicle/gamecubicle.h"` (line 19) | WIRED | the tool reported "not referenced" only because it matches the full `include/` path string |
| `src/machine.c` | `src/vi.h` | `#include "vi.h"`, `vi_reset`, `vi_boundary`, `vi_read16/write16` | WIRED | |
| `src/machine.c` slow paths | `vi_read16`/`vi_write16` | `ea - GC_VI_BASE < GC_VI_SPAN` | WIRED | driver reads/writes VI through guest `lhz`/`sth` |
| `gc_advance` | `vi_boundary` | slice end `ceil(room/3)`, one call after the slice | WIRED | |
| `src/vi.h` | `tests/time_mmio_api.c` | behavioral (DPV/DI observed by guest polls) | WIRED | verified by the case set and by the verifier driver; no textual reference is expected |
| `tools/package_check.py` | `tools/check.py` | `check.validate_report(..., check.TIME_MMIO_REQUIRED)` (line 98) | WIRED | tool false negative on path string |
| `tests/allocation_api.c` | `src/test_alloc.h` | `#include "test_alloc.h"`, `gc_test_time_set_ticks`, `gc_test_vi_consistent` | WIRED | |
| `CMakeLists.txt` | `tests/time_mmio_api.c` | `add_executable`, `add_test`, sanitizer foreach and link options | WIRED | CTest inventory 10 |
| `tools/time_reference.py` | `tests/time_mmio_api.c` | tag regex over `/* ref:<id> */` | WIRED | 268 tags |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| -------- | ------------- | ------ | ------------------ | ------ |
| `gc_read_guest_time` | `ticks`, `timebase` | `m->ticks` incremented in `gc_advance` | Yes (300 after 100 retired) | FLOWING |
| guest `mfspr`/`mftb` | `r->gpr[rt]` | `m->ticks / 12` before the instruction | Yes | FLOWING |
| guest `lhz` of DPV/DPH/DI | `*out` in `vi_read16` | `frame_half_line`, `line_tick`, `int_status` advanced by `vi_boundary` | Yes (exact retired counts above) | FLOWING |
| alias loads | `m->ram + off` | same RAM as cached window | Yes | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| -------- | ------- | ------ | ------ |
| Normal canonical lane | `python3 tools/check.py --build-dir build` | exit 0, 10/10 CTest, all ten stage lines PASS | PASS |
| Sanitizer canonical lane | `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | exit 0, "actual ASan+UBSan compile/link and full native execution" PASS; `time_mmio_api` 4.00 s | PASS |
| Normalized receipts vs baseline | JSON compare (drop timings, time_cases, time_reference, allocation_cases, archive and header digests) | equal in both lanes; `allocation_cases` 8, `time_cases` 16 | PASS |
| Exported symbols | `nm -gU build/libgamecubicle.a` vs baseline + 2 | diff empty, 18 symbols, 0 `gc_test_` | PASS |
| Time reference | `time_reference.py --check` / `--self-test` | `TIME_REF_PASS vectors=174 tags=268` / `TIME_REF_SELFTEST_PASS cases=4 known_answers=14` | PASS |
| Forms reference | `forms_reference.py --check` / `--self-test` | `FORMS_REF_PASS vectors=224 tags=651` / self-test pass | PASS |
| Case inventory + control | `./build/time_mmio_api`, `--wrong-result` | 16 cases passed; exit 42 with the exact marker | PASS |
| Flat/synthetic differential | BASE_REV vs HEAD generated programs, normal build, run by the verifier | byte-identical (1,012,971 lines), equals stored head.out | PASS |
| Verifier public-API driver | scratchpad C program against `libgamecubicle.a` | 0 failures (caps, guest time, time base, windows, flat faults, VI masks, DPV/DI closed forms, 4 schedules) | PASS |
| Verifier wrap driver | private-seam build, schedules 1/17/4096/mix | TBL 8, TBU 1 under all four | PASS |
| Verifier mutants | 13 planted mutants | 13/13 detected across `time_mmio_api` and `allocation_api` | PASS |
| K=4 | scratch build | `_Static_assert` "at most one VI half-line boundary can fall inside one advance call" fires | PASS |

(Verifier-written drivers and mutant harnesses live under the session scratchpad, outside the repository; the working tree was clean before and after all runs.)

### Probe Execution

Step 7c: SKIPPED. No `scripts/*/tests/probe-*.sh` exists and no plan declares a shell probe; the phase's probes are the C
case executables and Python reference scripts covered above.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| ----------- | ----------- | ----------- | ------ | -------- |
| TIME-01 | 14-01, 14-05 | new profile, u64 ticks, fixed K<=3, `gc_read_guest_time`; existing behavior unchanged | SATISFIED | truths 1, 6, 7 |
| TIME-02 | 14-01, 14-03, 14-04, 14-05 | time base reads model clock, closed forms, wrap, split-invariant 1/17/4096 | SATISFIED | truth 2, 10 |
| TIME-03 | 14-01, 14-05, 14-06 | docs and API say ticks are not hardware cycles, carry a model version, no compute-margin claim | SATISFIED | header comment, `docs/homebrew-vi-profile.md:46-55`, `check.docs()` gate |
| MMIO-01 | 14-02, 14-04, 14-06 | cached/uncached aliases and 0xCC000000 window; faults; flat still faults | SATISFIED | truth 3, 8 |
| MMIO-02 | 14-01, 14-05, 14-06 | caps 2048/4096 only on new profile; 7 and 1543 unchanged | SATISFIED | truth 4 |
| VI-01 | 14-02, 14-04, 14-05 | literal table, second independent source, project words | SATISFIED | truth 5 (29 two-source, 5 single-source labeled, 11 timing-critical all two-source) |
| VI-02 | 14-03, 14-04, 14-05 | DPV/DI polling NTSC closed form, split-invariant, one deadline per call | SATISFIED | truth 5, 9 |

The union of `requirements:` across the six PLAN frontmatters is exactly {TIME-01, TIME-02, TIME-03, MMIO-01, MMIO-02, VI-01, VI-02}, which equals the seven IDs the ROADMAP lists for Phase 14. REQUIREMENTS.md maps no further ID to Phase 14: no orphaned requirement. VI-03, FRAME-01/02, GUEST-01/02, PKG-01..03 are Phase 15 and correctly remain pending.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |
| (all phase-modified source, tests, tools, docs) | - | `TBD`, `FIXME`, `XXX`, `TODO`, `HACK`, `PLACEHOLDER`, "not yet implemented" | none found | clean |
| (public sources) | - | host-identifying paths | none found | clean |
| `src/vi.h` | 138 | "a later plan latches the picture base here" (private planning locator in a public source; open review IN-04) | Info | AGENTS.md self-contained-artifact preference; no behavior impact |
| `tests/time_mmio_api.c` | 1830 | "the seed of the Phase 13 homebrew campaign" (IN-04) | Info | same |
| `tools/time_reference.py` | 4, 49, 54, 230 | "[ASSUMED A2]", "the plan states", "polled-timing plan" (IN-04) | Info | same |
| `docs/homebrew-vi-profile.md` | 110-112 | says a misaligned fetch ends in `GC_FETCH_FAULT`; unreachable by construction (IN-01) | Info | harmless over-statement of an unreachable case |

Open review items (all disclosed, none touches a must-have): IN-01, IN-02 (the `model_version` half of the docs phrase check cannot fail; the header and doc do carry both phrases, verified by grep), IN-03 (size-prefix tied to `sizeof`), IN-04, IN-05, IN-06 (not gated, but verified by this run: exactly two new symbols), IN-08 (the "VI state unchanged on fault" sentence has no test; true by inspection since faulting accessors return before any VI write), IN-09. WR-01..WR-04 and IN-07 were fixed and the fixes are present in the tree (`closed_di_isolation`, `fz_build_long`, the end-of-RAM sweep, the corrected WR-02 comment, the narrowed WR-03 claim).

### Human Verification Required

None. Hardware accuracy of the model clock, the address windows and the VI edge behavior is explicitly not claimed: every
unsourced choice is labeled project-defined and hardware-unverified in the header, `docs/homebrew-vi-profile.md`,
`docs/qualification.md` and `14-VALIDATION.md`, and the requirements themselves (REQUIREMENTS.md header: "project-defined")
do not ask for it. The half-hole 32-bit atomicity case cannot be exercised by a human either, since no register pair has
exactly one mapped half. No hosted CI exists for this phase (stated in `14-VALIDATION.md`); that is an environment limit,
not a missing check.

### Gaps Summary

No gaps. Every ROADMAP success criterion and every plan-level must-have holds in the actual code, not only in the
summaries. The independent evidence agrees with the recorded evidence at the point of precise numbers (20,597 retired for
DPV 3, 2,702,705 for the second-field INT, 5,405,405 for the frame wrap, 250,001 for the burner TBL, 18 exported symbols,
16 cases, 174/268 reference vectors/tags, byte-identical differential).

Things a reader should hold in mind rather than fixes needed:

1. TBU is nonzero only in the private wrap seam (`tests/allocation_api.c`), not in `time_mmio_api.c`; the public docs now
   say so (WR-03), and a verifier mutant of the TBU shift was caught only there. Both are enrolled in both lanes.
2. The wrap vectors in `allocation_api.c` run two call schedules (single steps and one call), not literally 1, 17, 4096;
   the verifier closed that literal reading with its own seam driver under 1, 17, 4096 and a mix. The time base is a pure
   function of retirement count, so this is structural as well.
3. The baseline directory `build-phase14-baseline/` that the normalized comparison reads is gitignored local evidence; a
   fresh clone regenerates it from `git archive 92e6fc0` plus the plan 14-01 commands.
4. Bookkeeping for the orchestrator (not a phase gap): `.planning/ROADMAP.md` still shows Phase 14 unchecked and its
   "Current Position" paragraph still says v0.5 is at Phase 13; REQUIREMENTS.md already marks the seven IDs complete.
5. Benchmark advisory (see frontmatter): recommended idle-host re-measure before Phase 15.

---

_Verified: 2026-11-25T06:03:13Z_
_Verifier: Claude (gsd-verifier)_
