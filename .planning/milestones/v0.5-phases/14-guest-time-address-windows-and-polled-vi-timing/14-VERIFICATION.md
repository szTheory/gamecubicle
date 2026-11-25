---
phase: 14-guest-time-address-windows-and-polled-vi-timing
verified: 2026-11-25T17:53:00Z
status: passed
score: 12/12 must-haves verified
covered_files:
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-01-PLAN.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-01-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-02-PLAN.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-02-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-03-PLAN.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-03-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-04-PLAN.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-04-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-05-PLAN.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-05-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-06-PLAN.md"
  - ".planning/milestones/v0.5-phases/14-guest-time-address-windows-and-polled-vi-timing/14-06-SUMMARY.md"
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
covered_digest: v4:sha256:fa8bfeb5825dc5972a8e9fd96ff9ae46e7b94632ed4d517ed081d3109a754b5c
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: passed
  previous_score: 12/12
  gaps_closed: []
  gaps_remaining: []
  regressions: []
advisory:
  - finding: "Local advance-cost benchmark: the median of the Phase 14 core read about 5% to 23% above the pre-phase core on both workloads, and the surface minimum exceeded its stated +15% tolerance in 2 of the 7 recorded Phase 14 runs (1.200, 1.195); the verifier's four extra Phase 14 runs on a loaded host read store_loop minimum 0.984 to 1.102 and surface minimum 1.012 to 1.061. Phase 15 recorded further local A/A and A/B runs in 15-BENCHMARK.md, again on a host at load average about 10; this regeneration did not re-measure."
    category: other
    reason: "Non-gating by requirement (SEAM-02: not a CI gate). The +20% reopen condition on the long store_loop workload was never met (highest minimum ratio seen in the Phase 14 runs: 1.102). An idle-host re-measurement with a longer surface window is still open."
    evidence_status: "local runs on a shared loaded host only; no cause inferred; not re-measured here"
---

# Phase 14: Guest time, address windows and polled VI timing Verification Report

**Phase Goal:** A new additive profile gives a guest a deterministic model clock, cached/uncached/hardware address windows and a guest-programmable VI whose polled field and frame counts follow closed-form arithmetic, with every existing profile unchanged.
**Verified:** 2026-11-25T17:53:00Z (re-attested at HEAD `25b8136`, covered files equal HEAD; the evidence below dates from the full regeneration at 2026-11-25T17:33:53Z against HEAD 4e217fb, see the re-attestation note)
**Status:** passed
**Re-verification:** Yes. This is a regeneration at HEAD, not a gap closure: the previous report (status passed, 12/12, written against HEAD 05b0418) went stale because Phase 15 legitimately modified files it covered (`src/machine.c`, `src/vi.h`, `include/gamecubicle/gamecubicle.h`, `tests/time_mmio_api.c`, `tests/allocation_api.c`, `tools/time_reference.py`, `tools/check.py`, `tools/package_check.py`, `fixtures/original-sum.json`, `CMakeLists.txt`, README and three documents). Every Phase 14 must-have was judged again on current code and current runs.

**What Phase 15 changed that touches Phase 14 wording.** The VI profile's capability sum is now 7719 (7687 plus `GC_CAP_VIDEO` 32, a deliberate Phase 15 change that 14-RESEARCH.md anticipated), so "7687" in the Phase 14 plans, summaries and the old report is superseded history. Success criterion 4 is unaffected, because it constrains only bits 2048 and 4096 and the synthetic 7 and homebrew 1543 values. The VI constructor now makes a fourth owned allocation (the latch buffer), so Plan 05's "failure index 1..3" is now 1..4 for that profile, with the test extended accordingly. The CTest inventory is 11 (Plan 01 and Plan 05 quoted 9 and 10 as point-in-time counts; `video_api` is Phase 15's). The exported-symbol set is 20 (the 16 baseline, Phase 14's two, Phase 15's `gc_query_video` and `gc_read_video`). Phase 14 code paths were not altered: the time-base decode, windows, VI table, beam, `vi_latch` and the slice-to-deadline loop read identically, and Phase 15 only added `vi_scan_geometry`, an `int` return on `vi_boundary` and the latch call after it.

## Re-attestation at HEAD (documentation/comment-only audit cleanup)

Re-attested 2026-11-25T17:53:00Z at HEAD `25b8136`. The regeneration above was written against `2176888`. A snapshot of `2176888` re-fingerprinted with this report's own covered-file list reproduces the digest this report carried before this note (`v4:sha256:d71d8e40...`), so the delta for covered files is exactly `git diff 2176888 HEAD`. Five commits (`7775b00 9700a4c 68c27f6 6a01304 25b8136`) touched six covered files; verdict, score (12/12) and every truth are unchanged.

| Covered file | Change since `2176888` | Effect on Phase 14 must-haves |
|--------------|------------------------|-------------------------------|
| `CMakeLists.txt` | three entries added to the `DEPENDS` of the `build_vi.py --generate` command | Build graph only; `time_mmio_api` enrollment (`add_test`, timeout 24, sanitizer lines) untouched; CTest inventory still 11 |
| `docs/homebrew-profile.md` | allocation counts corrected ("four" to "eight" cases; three allocations per flat constructor, four per `homebrew-vi-1`); Phase 13 gate-decision sentence restated self-contained | Matches truth 6 (failure index 1..3 flat, 1..4 VI) and truth 11 (`allocation_api` 8 cases; `ALLOCATION_REQUIRED` has 8 names) |
| `docs/homebrew-vi-profile.md` | `alloc_ex_constructor` sweep stated as 1 to 3 flat and 1 to 4 VI; "in this phase" to "in this profile" (four places) | Prose only. Parsed the 34 register-table rows of the old and new file: offset, name, width, reset, mask and source columns are identical (34 = 34), so truth 5's table cross-check stands. Case names, 174 / 268 and capability 7719 unchanged |
| `docs/qualification.md` | "exactly two new symbols" to four against v0.4 | 20 exported symbols = 16 baseline + `gc_create_homebrew_ex`, `gc_read_guest_time`, `gc_query_video`, `gc_read_video`; 0 `gc_test_` (truth 11); the header functions added since `gsd/v0.4` are exactly those four |
| `include/gamecubicle/gamecubicle.h` | comment only: the `GC_NO_FRAME` comment now reads "no field end since create, reset or a successful image replacement" (+1 line) | No enumerator, type or declaration changed (diff read); `src/machine.c` `_Static_assert`s on 6/7 and the 48-byte layout unchanged. Line cites below shifted by one |
| `tools/time_reference.py` | a trailing comment (`[ASSUMED A2]` removed) and the `anchors()` docstring ("the plan states" to "the model relies on") | AST equals the `2176888` AST once docstrings are dropped. `--check tests/time_mmio_api.c` `TIME_REF_PASS vectors=174 tags=268`; `--self-test` `TIME_REF_SELFTEST_PASS cases=4 known_answers=14` |

Also re-run at HEAD: `ctest --test-dir build` 11/11 (`time_mmio_api` 16 cases, `allocation_api` 8 cases); `nm -gU build/libgamecubicle.a` 20 symbols; both canonical lane receipts (12:47:10 normal, 12:47:37 sanitizers) post-date the last covered-file edit (12:46:42) and read `status: passed`, `time_cases` 16, `allocation_cases` 8, time reference 174 / 268; I read them and did not re-run `check.py`. `src/`, `tests/time_mmio_api.c` and `tests/allocation_api.c` are byte-identical to `2176888`, so the verifier-written driver, the pre-phase differential and the mutant results above are not weakened by this delta and were not repeated. Debt-marker and private-path scans over the changed files are clean; no `7687` in any public file. No must-have regressed.

Stance taken: SUMMARY.md claims and the old report were treated as unproven. Evidence below comes from the source read in full, the public header, the built archive, the regenerated receipts, and a verifier-written driver (outside the repository, in the session scratchpad) that uses only the public header and the HEAD archive and derives every expectation from NTSC arithmetic and PowerPC field layouts.

## Goal Achievement

### Observable Truths (ROADMAP success criteria, then plan-level additions)

| #  | Truth | Status | Evidence |
|----|-------|--------|----------|
| 1  | SC1: a caller can create the new profile, read u64 ticks, K (<=3) and model version through `gc_read_guest_time`; `gc_advance`, `GC_MAX_BUDGET` and existing profiles behave as before; docs state ticks are not hardware cycles | VERIFIED | Driver: `gc_create_homebrew_ex` with `GC_PROFILE_HOMEBREW_VI` gives id 2, name `homebrew-vi-1`, base 0x80000000, size 0x01800000; `gc_read_guest_time` returns struct_size 32, 486000000, K=3, model_version 1, ticks 0 at creation and 300 / timebase 25 after 100 retired, 0 after `gc_reset`; flat and synthetic return `GC_UNSUPPORTED_CAPABILITY` with a poisoned `struct_size=0` output byte-identical; short struct_size and NULL give `GC_INVALID_ARGUMENT`; `GC_MAX_BUDGET` is 4096 and 4097 is refused. Options validation (synthetic, id 99, flags 1, short struct, NULL) leaves `*out` untouched. Header deletions since 05b0418 are comment rewording and a comma on the last enum value; every earlier enum value is unchanged and `GC_BUFFER_TOO_SMALL` 6 and `GC_NO_FRAME` 7 are appended. Header comment (lines 153-160 at HEAD; 152-159 before the one-line `GC_NO_FRAME` comment edit) carries "never hardware cycles", "no timing accuracy or compute margin" and `model_version`; `docs/homebrew-vi-profile.md` states it in the time-model table and prose. Existing profiles unchanged: differential of the pre-phase core (92e6fc0) versus HEAD on 12,000 generated programs per profile (synthetic and flat) under call budgets 4096, 1 and 17, 72,000 program runs per library, every output line equal (terminal stops: synthetic 351 complete, 30,894 unsupported, 4,473 memory fault, 6 fetch; flat 9,162 unsupported, 22,704 memory fault, 2,679 fetch); stop reasons, retired counts, registers, LR, CTR and memory windows are all in the hash. |
| 2  | SC2: guest time-base reads (`mftb`/`mfspr`, TBL/TBU) give closed-form model-clock values including 32-bit wrap, identical across budgets 1, 17, 4096 | VERIFIED | Decode at `src/machine.c:493-505`, gated on `m->timed`, after the exact SPR8 moves; `number = ra | (rb << 5)` against 268/269 and the pinned words 0x7C6C42A6 / 0x7C6D42A6 / 0x7C6C42E6 / 0x7C6D42E6. Driver, schedules 1, 17, 4096 and a 1/17/4096/3/4095 mix: both spellings, rD in {3,4,5,6,8,31}, reads at instruction 40 to 45 give floor(i/4) (10, 10, 0, 0, 11, 11); a burner of n=1,000,003 reads TBL 250,001 in all four schedules with ticks = 3 x retired. Refusals: SPR 270, 284, 285, mtspr 268/269, mftb 8, SPR 1, Rc-bit and mutated-XO spellings all give `GC_UNSUPPORTED` with the word recorded; flat and synthetic refuse all four pinned words with 0 retired; the VI profile accepts all four. Wrap: private-seam driver (library compiled with `GC_TEST_ALLOCATIONS`, ASan+UBSan, outside the repo) sets ticks to 12 x 0xFFFFFFFE and reads TBL 0xFFFFFFFE, 0xFFFFFFFF, 0, 1 with TBU 0, 0, 1, 1 at indices 0, 4, 8, 12 under all four schedules, and `gc_test_vi_consistent` holds; `allocation_api` `private_time_wrap` passes. |
| 3  | SC3: cached 0x80000000, uncached 0xC0000000 aliases and the 0xCC000000 hardware window; unmapped and misaligned/wrong-width access faults with existing semantics; flat profile still faults at 0xCC000000 | VERIFIED | `src/machine.c:112-258` (`alias_offset` range-checked before any pointer, `mem_*_slow` bodies, `fetch_slow`). Driver: cached `stw` 0xCAFEBABE read through uncached, a byte stored through uncached seen through cached (0xCAFEBA5A), last word, half and byte of RAM through both windows, VTR reads 0x0F06 (`lhz`) and 0x0F060000 (`lwz`) at 0xCC002000; `blr` to 0xC0003110 fetches and runs from the uncached alias; `gc_read_memory` accepts 0x80004000 and refuses 0xC0004000 and 0xCC002000 with the buffer untouched. 16 unmapped word loads (0x81800000, 0xC1800000, 0xCC010000, 0xCBFFFFFC, 0x7FFFFFFC, 0xBFFFFFFC, 0xCC002040, 0xCC00207C, 0x80010002, 0xC0010001, 0xCC003000, 0xCC000000, 0xCC004000, 0xCD000000, 0, 0xFFFFFFFC) all give `GC_MEMORY_FAULT` with the word recorded, pc at the access, r3 unchanged, ticks counting only the retired instructions, sticky on re-advance; 8-bit store, misaligned half, hole halves and hole word at the VI block fault. Flat profile: `lwz`, `lhz` and `stw` at 0xC0000000, 0xC0010000, 0xCC000000, 0xCC002000, 0xCC00202C, 0xC17FFFFC all fault, 0x80010000 works, and a `blr` into the alias ends in `GC_FETCH_FAULT` with instruction 0. |
| 4  | SC4: `GC_CAP_GUEST_TIME` 2048 and `GC_CAP_MMIO` 4096 only on the new profile; synthetic 7 and homebrew 1543 unchanged | VERIFIED | Descriptor table `src/machine.c:107-111`; driver asserts caps 7719 on the VI profile (bits 2048 and 4096 set), 1543 on flat and 7 on synthetic with neither bit, and `gc_require_capabilities` refuses `GC_CAP_MMIO` on synthetic and `GC_CAP_GUEST_TIME` on flat; `time_profile_caps` passes; a planted mutant dropping MMIO from the VI row fails my driver (2 checks). The 7687 to 7719 move is bit 32 (`GC_CAP_VIDEO`), which flat (1543 = 0x607) does not carry. |
| 5  | SC5: guest can program and read back VI timing, display-config and XFB-address registers per a literal table cross-checked against a second independent source; DPV/DI polling shows NTSC field and frame counts matching closed-form arithmetic (525 half-lines, 59.94 Hz anchor), split-invariant, at most one VI deadline per advance call | VERIFIED | Table `src/vi.h:58-93` has 34 mapped halves and is byte-identical to the previously verified rows (the vi.h diff since 05b0418 touches nothing above `vi_reset`). Script cross-check: 29 two-source rows of `14-VI-SOURCES.md` agree with vi.h on mask and reset (0 mismatches; all 11 timing-critical rows two-source), the 5 single-source rows (DI2/DI3 halves, PICTURE_STRIDE) read by eye agree, and all 34 rows of the public table in `docs/homebrew-vi-profile.md` carry the vi.h mask and reset. The external sources were not re-fetched in this regeneration (nothing in the record or table changed; the previous report re-fetched both and matched their SHA-256 digests). Driver register file: VTR store 0xFFFF reads 0x3FFF, DCR 0x03FF, HTR0 high 0x7F7F, DI0 low 0x03FF, PICTURE_STRIDE 0x5555, DPV store ignored, `stw` 0x12345678 at VTR gives VTR 0x1234 and DCR 0x0278 (lower address supplies the high half), reset reads 0x01AD, 0x02EA, 0x0003, 0x0018. Polled timing, expectations built from half-line = 36 x 429 = 15,444 ticks at K = 3: a DPV poll to 2, 3 and 100 exits at exactly the retired count where the first read at tick >= 30,888 / 61,776 / 3,057,912 occurs, and not one retirement earlier, with the poll placed both off and exactly on the boundary tick, under all four schedules; DPV 525 then the wrap to 1 exits after 5,405,404 retired (tick 16,216,212, first read at or after 16,216,200 and not the read three instructions before); INT0 (reset VCT 263 / HCT 430 over HLW 429, half-line 525, tick 8,108,100) sets at the exact first read at or after that tick, a bit-15-clear store clears it (reads 0x1107), a bit-15-set store neither sets nor clears and the register reads 0x13FF. One boundary per call: `_Static_assert` at `src/vi.h:41-42` (3 x 4096 = 12,288 < 36 x 342 = 12,312); a K=4 scratch build fails to compile on that assertion; the NTSC identity assertion at lines 44-46 (486e6 x 1001 = 36 x 429 x 525 x 60000) holds. `time_mmio_api` 16 cases pass (vi_timing_closed_form 5,487 checks, vi_split_invariance 5,728,012, vi_one_deadline 6,497, vi_misprogramming 35,518, mmio_stream_fuzz 58,141,273). |
| 6  | Plan 01: `gc_create_homebrew_ex` option validation (NULL, short struct_size, nonzero flags, synthetic or unknown profile) refuses before allocation and leaves `*out` untouched | VERIFIED | `src/machine.c:367-374` (range-checked descriptor lookup is the only id validation); driver sentinel `*out` unchanged for NULL options, synthetic, id 99, flags 1, struct_size-1; `time_options_contract` (35 checks) and `alloc_ex_constructor` (failure index 1..3 for flat, 1..4 for the VI profile, `*out` untouched, outstanding allocations back to baseline, argument errors with zero attempts) pass. |
| 7  | Plan 01: faulting or refused instruction adds no model time; `gc_reset` and `gc_load_homebrew` restart ticks at 0 | VERIFIED | `m->ticks += K` only after `++progress.retired` (`src/machine.c:646-647`); driver: a faulting `lwz` after one retired instruction leaves ticks 3, a refused `mfspr 270` after one retired leaves ticks 3, `gc_reset` returns ticks 0; a planted "time added on fault" mutant fails 77 driver checks; `alloc_ex_lifecycle` checks a failed replacement preserves profile, caps 7719, ticks, registers and VI state and a successful one restarts ticks and restores VI reset values. |
| 8  | Plan 02: 34 VI halves read/write per the literal table; DPV/DPH stores ignored; a DI-high store can clear but never set INT; 32-bit access is two 16-bit halves (lower address first); no partial effect when either half is a hole | VERIFIED (atomicity and order-of-effect clauses are disclosed non-claims) | Driver covers masks, DPV store ignore, DI clear and no-set, and the high/low composition of 32-bit loads and stores. `hw_read32`/`hw_write32` look up both halves before either access (`src/machine.c:131-143`); no word-aligned offset has exactly one mapped half, so the no-partial-effect clause is unreachable through the public API, and the doc says it is not claimed as tested (`docs/homebrew-vi-profile.md`, atomicity paragraph). The write order of the two halves is unobservable (swapping it is an equivalent mutant: my driver and `time_mmio_api` both pass against it); the doc and the code comment say no register depends on the order yet. Not counted as unverified: no test or human action can exercise either clause until a device with a half-mapped pair or an order-sensitive pair exists. |
| 9  | Plan 03: documented latch rule (timing registers VTR/VTO/VTE/HTR0/HTR1 latched at field start; DI0..3 compared live) and DCR ENB=0 with a free-running beam; misprogramming never divides by zero or reads out of bounds | VERIFIED | `src/vi.h:109-124` (`vi_latch`: HLW clamp [342,511], field [1,2047], nominal fallbacks, constant divisors, called only at reset and field start) and `vi_boundary` (live VCT/HCT compare, `hct > hlw` half); the beam runs with DCR reading 0 in every driver poll (ENB 0 at reset); `vi_misprogramming` (35,518 checks) passes in both lanes; a planted HCT-half mutant (`>` to `>=`) is caught by `vi_misprogramming` (my driver does not reach the HCT == HLW case); the three deviations are documented as project-defined and hardware-unverified. |
| 10 | Plan 04: every tagged `time_mmio_api.c` literal is re-derived by `tools/time_reference.py` without emulator output; 16 named cases; planted mutants detected | VERIFIED | `python3 -I tools/time_reference.py --check tests/time_mmio_api.c` gives `TIME_REF_PASS vectors=174 tags=268`; `--self-test` gives `TIME_REF_SELFTEST_PASS cases=4 known_answers=14`; `./build/time_mmio_api` prints exactly the 16 expected cases and `--wrong-result` exits 42 with stderr exactly `EXPECTED_TIME_WRONG_RESULT observed=3000 expected=2000`. The only edits since 05b0418 are `CAPS_VI` 7687 to 7719 with the `GC_CAP_VIDEO` checks flipped, and the matching derivation in `derive_constants` (sum computed as 1543 | 2048 | 4096 | 32 and asserted 7719, bit-overlap check extended). Mutants this run (my driver plus the repository case set): K 3 to 2, time-base divisor 12 to 8, DPV off by one, boundary `>` for `>=` (hangs, caught by timeout), windows on the flat row, time added on a fault, SPR 270 accepted, uncached word write lost, byte access in the VI block accepted, MMIO cap dropped, HCT half flipped: 11 of 11 detected; K=4 fails the build on the one-deadline assertion; the swapped-halves mutant is equivalent (see truth 8). |
| 11 | Plan 05: private seam and allocation inventory (8 cases) enrolled; normal archive exports no `gc_test_` symbol; docs gate; one reviewed admission | VERIFIED | `ctest -N` lists 11 tests (Phase 15 added `video_api`); `allocation_api` 8 cases pass; `nm -gU build/libgamecubicle.a` = 20 symbols = the 16 baseline, Phase 14's `gc_create_homebrew_ex` and `gc_read_guest_time`, Phase 15's `gc_query_video` and `gc_read_video`, and 0 `gc_test_`; `fixtures/original-sum.json` `source_sha256` (e6d6f6c3...) equals `shasum -a 256 tools/check.py` at HEAD; `check.docs()` passes and `check.docs_controls()` runs 14 controls; both lane receipts at HEAD report status passed with `time_cases` 16, `allocation_cases` 8, time reference 174 / 268. |
| 12 | Plan 06: existing docs point to the new profile and keep exact limits; stale Phase 13 prose fixed without changing a vector; existing evidence byte-identical | VERIFIED | `homebrew-vi-1` pointers remain in README, `docs/qualification.md` and `docs/homebrew-profile.md` with the non-claims, now stating 7719 (no non-historical `7687` remains outside `.planning` history); `FORMS_REF_PASS vectors=224 tags=651`; `forms_api`, `native_api`, `homebrew_api` pass. Existing evidence versus the pre-phase baseline (`build-phase14-baseline/check-report.json` against the HEAD receipt): `status`, `native_cases`, `homebrew_cases`, `forms_cases`, `forms_reference`, `compiled_cases`, `compiled_control_cases`, `surface_cases`, `surface_control_cases`, `surface_product_sha256`, `compiled_product_sha256`, `campaign`, `host_controls`, `guest_producer_invocations` are all equal; the only differences are `allocation_cases` 4 to 8, the additive time and video fields (`time_cases`, `time_reference`, `video_cases`, `video_reference`, `vi_self_test`, `vi_product_sha256`), the package archive and header digests (new symbols and header text), ten added package evidence names, and one new fixture (`vi.elf`); the four older fixture digests (`original-dol.dol`, `original-homebrew.elf`, `compiled.elf`, `surface.elf`) are unchanged and no evidence name was removed. Plan 06's "Phase 15 files untouched at phase close" was a point-in-time claim about commit 931f20b and is not re-judged at HEAD, where Phase 15 has landed. |

**Score:** 12/12 truths verified (0 present-but-behavior-unverified, 0 overrides)

### Deferred Items

None. Nothing failed, so nothing was matched against Phase 15.

### Advisory (New Scope, Unevidenced)

| # | Finding | Category | Why Advisory |
|---|---------|----------|--------------|
| 1 | Benchmark medians read about 5% to 23% above the pre-phase core in Phase 14; surface minimum exceeded +15% in 2 of 7 recorded runs; Phase 15 added more local runs on a loaded host; not re-measured here | other | SEAM-02 makes the benchmark non-gating; the +20% reopen condition on the long workload was not met in Phase 14; an idle-host re-measure is still open |

### Required Artifacts

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `include/gamecubicle/gamecubicle.h` | additive profile, options, guest-time, capabilities | VERIFIED | Phase 14 declarations unchanged; Phase 15 additions are append-only; the audit cleanup changed one enum comment only |
| `src/vi.h` | time constants, 64-row descriptor table, beam, clamps, assertions | VERIFIED | 263 lines, read in full; table and beam unchanged, `vi_boundary` now returns the field-end flag |
| `src/machine.c` | descriptor rows, windows, fetch alias, slice-to-deadline, time-base decode, `gc_read_guest_time` | VERIFIED | 724 lines, read in full; one `step()` call site; RAM fast-path accessors unchanged |
| `src/test_alloc.h` | private seam declarations | VERIFIED | guarded by `#error` unless `GC_TEST_ALLOCATIONS` (confirmed: including it without the macro fails to compile) |
| `tests/time_mmio_api.c` | 16 cases + `--wrong-result` | VERIFIED | 2,138 lines; enrolled with `add_test` (timeout 24) and sanitizer lines in `CMakeLists.txt` |
| `tests/allocation_api.c` | 8 cases incl. private wrap and VI stream | VERIFIED | passes; constructor case extended to the fourth allocation |
| `tools/time_reference.py` | stdlib-only independent derivation | VERIFIED | check and self-test pass |
| `docs/homebrew-vi-profile.md` | required headings, TIME-03 phrases, non-claims | VERIFIED | `check.docs()` passes; Phase 15 sections appended |
| `14-VI-SOURCES.md` | per-row second-source record | VERIFIED | 34 rows (29 two-source, 5 single-source); unchanged |
| `14-BENCHMARK.md` | dated A/B record with candid caveat | VERIFIED | unchanged |
| `CMakeLists.txt`, `tools/check.py`, `tools/package_check.py`, `fixtures/original-sum.json` | enrollment | VERIFIED | see truth 11 |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | -- | --- | ------ | ------- |
| `tests/time_mmio_api.c` | `include/gamecubicle/gamecubicle.h` | `#include "gamecubicle/gamecubicle.h"` | WIRED | |
| `src/machine.c` | `src/vi.h` | `#include "vi.h"`, `vi_reset`, `vi_boundary`, `vi_read16/write16` | WIRED | |
| `src/machine.c` slow paths | `vi_read16`/`vi_write16` | `ea - GC_VI_BASE < GC_VI_SPAN` | WIRED | driver reads and writes VI through guest `lhz`/`sth`/`lwz`/`stw` |
| `gc_advance` | `vi_boundary` | slice end `ceil(room/3)`, one call after the slice | WIRED | exact retired counts above |
| `tools/package_check.py` | `tools/check.py` | `check.validate_report(..., check.TIME_MMIO_REQUIRED)` | WIRED | |
| `tests/allocation_api.c` | `src/test_alloc.h` | `gc_test_time_set_ticks`, `gc_test_vi_consistent` | WIRED | also used by my seam driver |
| `CMakeLists.txt` | `tests/time_mmio_api.c` | `add_executable`, `add_test`, sanitizer foreach and link options | WIRED | CTest inventory 11 |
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
| Phase 14 CTest cases | `ctest -R 'time_mmio_api\|allocation_api\|forms_api\|native_api\|homebrew_api'` in `build` | 5/5 passed in 1.9 s | PASS |
| Both canonical lanes | run by the orchestrator at HEAD (exit 0); receipts `build/check-report.json` and `build-sanitizers/check-report.json` read here | status passed, `time_cases` 16, `allocation_cases` 8, `video_cases` 12, time reference 174 / 268 in both; not re-run by this verifier | PASS (receipts) |
| Time and forms references | `time_reference.py --check` / `--self-test`, `forms_reference.py --check` | `TIME_REF_PASS vectors=174 tags=268` / `TIME_REF_SELFTEST_PASS cases=4 known_answers=14` / `FORMS_REF_PASS vectors=224 tags=651` | PASS |
| Case inventory + control | `./build/time_mmio_api`, `--wrong-result` | 16 cases passed; exit 42 with the exact marker | PASS |
| Exported symbols | `nm -gU build/libgamecubicle.a` | 20 symbols, 0 `gc_test_` | PASS |
| Existing-profile differential | pre-phase library (92e6fc0) versus HEAD library, one driver on the pre-phase public API, 12,000 programs x 2 profiles x 3 schedules | 144,008 lines in two files, byte-identical | PASS |
| Verifier public-API driver | scratchpad C program against the HEAD archive, schedules 1, 17, 4096, mix | 642 checks, 0 failures | PASS |
| Verifier seam driver | same driver plus wrap, library built with `GC_TEST_ALLOCATIONS` under ASan+UBSan | 690 checks, 0 failures | PASS |
| Verifier mutants | 12 mutants on a scratch copy against my driver, undetected ones against `time_mmio_api`, plus K=4 | 10 detected by my driver (one by hang), HCT half by `time_mmio_api`, swapped halves equivalent, K=4 build failure | PASS |
| Baseline comparison | HEAD receipt versus `build-phase14-baseline/check-report.json` | existing evidence equal; differences additive only | PASS |
| Docs gate | `check.docs()`, `check.docs_controls()` | ok, 14 controls | PASS |

(Verifier-written drivers, the pre-phase and mutant library builds and outputs live under `scratchpad/v14rv`, outside the repository. The covered files were not modified; the working tree carries two unrelated modified planning files, `.planning/state.json` and a Phase 13 verification report. The scratchpad directory `base` already existed from earlier session work and had a BASE_REV archive extracted over it by this run before the private `v14rv` directory was used; it is scratch only.)

### Probe Execution

Step 7c: SKIPPED. No `scripts/*/tests/probe-*.sh` exists and no plan declares a shell probe; the phase's probes are the C case executables and Python reference scripts covered above.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| ----------- | ----------- | ----------- | ------ | -------- |
| TIME-01 | 14-01, 14-05 | new profile, u64 ticks, fixed K<=3, `gc_read_guest_time`; existing behavior unchanged | SATISFIED | truths 1, 6, 7 |
| TIME-02 | 14-01, 14-03, 14-04, 14-05 | time base reads model clock, closed forms, wrap, split-invariant 1/17/4096 | SATISFIED | truths 2, 10 |
| TIME-03 | 14-01, 14-05, 14-06 | docs and API say ticks are not hardware cycles, carry a model version, no compute-margin claim | SATISFIED | header comment, `docs/homebrew-vi-profile.md`, `check.docs()` gate |
| MMIO-01 | 14-02, 14-04, 14-06 | cached/uncached aliases and 0xCC000000 window; faults; flat still faults | SATISFIED | truths 3, 8 |
| MMIO-02 | 14-01, 14-05, 14-06 | caps 2048/4096 only on new profile; 7 and 1543 unchanged | SATISFIED | truth 4 |
| VI-01 | 14-02, 14-04, 14-05 | literal table, second independent source, project words | SATISFIED | truth 5 (29 two-source, 5 single-source labeled, 11 timing-critical all two-source) |
| VI-02 | 14-03, 14-04, 14-05 | DPV/DI polling NTSC closed form, split-invariant, one deadline per call | SATISFIED | truths 5, 9 |

The union of `requirements:` across the six PLAN frontmatters is exactly {TIME-01, TIME-02, TIME-03, MMIO-01, MMIO-02, VI-01, VI-02}, which equals the seven IDs ROADMAP.md lists for Phase 14 and the seven REQUIREMENTS.md maps to Phase 14 (all checked). No orphaned requirement. VI-03, FRAME-01/02, GUEST-01/02 and PKG-01..03 belong to Phase 15.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |
| (phase-modified source, tests, tools, docs) | - | `TBD`, `FIXME`, `XXX`, `TODO`, `HACK`, `PLACEHOLDER`, "not yet implemented" | none found | clean |
| (public sources and docs) | - | host-identifying paths | none found | clean |
| `tests/time_mmio_api.c` | 1830 | "the seed of the Phase 13 homebrew campaign" (review IN-04) | Info | AGENTS.md self-contained-artifact preference; no behavior impact |
| `tools/time_reference.py` | 230 | "polled-timing plan" (IN-04); the "[ASSUMED A2]" and "the plan states" instances were reworded by the audit cleanup | Info | same; comment/docstring only |

The old `src/vi.h` "a later plan latches the picture base here" locator was removed by Phase 15's rewrite of the `vi_boundary` comment. Open review items IN-01..IN-09 (other than those noted) were not re-examined; none touches a must-have.

### Human Verification Required

None. Hardware accuracy of the model clock, the address windows and the VI edge behavior is explicitly not claimed: every unsourced choice is labeled project-defined and hardware-unverified in the header, `docs/homebrew-vi-profile.md`, `docs/qualification.md` and `14-VALIDATION.md`, and the requirements themselves ("project-defined") do not ask for it. The half-hole 32-bit atomicity case and the half-write order cannot be exercised by a human either (see truth 8). No hosted CI exists for this phase; that is an environment limit, not a missing check.

### Gaps Summary

No gaps. Every ROADMAP success criterion and every plan-level must-have holds in the code at HEAD, not only in the summaries. The independent evidence agrees with the recorded evidence at the point of precise numbers (the regenerated driver's own closed forms give the exact first-read tick for DPV 2, 3 and 100, the 5,405,404-retired frame wrap and the tick-8,108,100 INT0, with 174 vectors and 268 tags re-derived by the reference script, 20 exported symbols, 16 cases, and a byte-identical pre-phase differential).

Things a reader should hold in mind rather than fixes needed:

1. TBU is nonzero only in the private wrap seam (`tests/allocation_api.c`, and my seam driver), not in `time_mmio_api.c`; the public docs say so, and a TBU-shift mutant is caught only by the seam. Both are enrolled in both lanes. The seam sets the precondition that the production path reaches only after 2^34 retired instructions; it runs the production decode, so this is not a coincidental-reliance case.
2. The wrap vectors in `allocation_api.c` run two call schedules (single steps and one call), not literally 1, 17, 4096; my seam driver closed that literal reading under 1, 17, 4096 and a mix, and the time base is a pure function of retirement count.
3. The baseline directories (`build-phase14-baseline/` and its siblings) are gitignored local evidence; a fresh clone regenerates them from `git archive 92e6fc0` plus the plan 14-01 commands.
4. "7687" survives only in planning history (Phase 14 and Phase 15 plans, summaries and research, and `.planning/STATE.md`'s dated Phase 14 note); every public document, test and tool says 7719.
5. Benchmark advisory (see frontmatter): the idle-host re-measure is still open and was not repeated here.

---

_Verified: 2026-11-25T17:53:00Z (re-attestation; full regeneration 2026-11-25T17:33:53Z)_
_Verifier: Claude (gsd-verifier)_
