---
phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
verified: 2026-11-25T17:53:00Z
status: passed
score: 10/10 must-haves verified
covered_files:
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-01-PLAN.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-01-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-02-PLAN.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-02-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-03-PLAN.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-03-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-04-PLAN.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-04-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-05-PLAN.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-05-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-06-PLAN.md"
  - ".planning/milestones/v0.5-phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-06-SUMMARY.md"
  - "CMakeLists.txt"
  - "README.md"
  - "consumer/main.c"
  - "docs/homebrew-profile.md"
  - "docs/homebrew-vi-profile.md"
  - "docs/libfuturo-fit.md"
  - "docs/qualification.md"
  - "fixtures/original-sum.json"
  - "fixtures/vi/admission.json"
  - "fixtures/vi/fixture.elf"
  - "fixtures/vi/link.ld"
  - "fixtures/vi/oracle.json"
  - "fixtures/vi/recipe.json"
  - "fixtures/vi/start.s"
  - "fixtures/vi/vi_guest.c"
  - "include/gamecubicle/gamecubicle.h"
  - "src/machine.c"
  - "src/vi.h"
  - "tests/allocation_api.c"
  - "tests/surface_controls.py"
  - "tests/time_mmio_api.c"
  - "tests/video_api.c"
  - "tools/build_vi.py"
  - "tools/check.py"
  - "tools/package_check.py"
  - "tools/time_reference.py"
  - "tools/video_reference.py"
covered_digest: v4:sha256:1a9c497c78711436745633be8fef79c09bd245c4a34733e8cf1b689451199797
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: passed
  previous_score: 10/10
  gaps_closed: []
  gaps_remaining: []
  regressions: []
---

# Phase 15: XFB Scanout, Frame API and Installed VI Proof Verification Report

**Phase Goal:** A consumer holding only the installed header and archive can run an original compiled guest that double-buffers across several frames and read every flipped frame back as raw YUYV, with limits stated exactly.
**Verified:** 2026-11-25T17:53:00Z (re-attested at HEAD `25b8136`; the evidence below dates from the original verification at HEAD `e3baa2b`, see the re-attestation note)
**Status:** passed
**Re-verification:** Initial verification at HEAD `e3baa2b`; re-attested at HEAD `25b8136` after a documentation/comment-only audit cleanup (no gaps to close, none opened)

## Goal Achievement

Verified against the code at HEAD `e3baa2b`, not against SUMMARY claims. Both canonical lanes were run by the orchestrator on HEAD (exit 0). I re-ran the cheap spot-checks myself (below) and read the production code, the guest, the oracle and the consumer.

### Re-attestation at HEAD (documentation/comment-only audit cleanup)

Re-attested 2026-11-25T17:53:00Z at HEAD `25b8136`. The original verdict below was written against `e3baa2b`; the digest it carried until this note (`v4:sha256:473b40a0...`) is reproduced exactly by a snapshot of `2176888` fingerprinted with this report's covered-file list, so the delta for covered files is exactly `git diff 2176888 HEAD`. (The original frontmatter stamp `2026-11-25T18:10:00Z` post-dates the commit that carries it, `abd9e48` at 17:22:11Z, so it was not a clock reading; it is replaced by the real re-attestation time.) Five commits (`7775b00 9700a4c 68c27f6 6a01304 25b8136`) touched nine covered files; verdict, score (10/10) and every truth are unchanged.

| Covered file | Change since `2176888` | Effect on Phase 15 must-haves |
|--------------|------------------------|-------------------------------|
| `CMakeLists.txt` | `tools/probe_vi.py`, `tools/build_surface.py` and `fixtures/vi-probe/probe-report.json` added to the `DEPENDS` of the `build_vi.py --generate` command (`vi.elf`, `vi_fixture.h`) | Key link `CMakeLists.txt` to `tools/build_vi.py` stays WIRED and now also tracks the inputs `build_vi.py` imports or reads; all three files exist; `video_api` source list, `add_test` and sanitizer lines untouched |
| `docs/homebrew-profile.md`, `docs/homebrew-vi-profile.md`, `docs/qualification.md` | allocation counts (eight cases; failure sweep 1..3 flat, 1..4 `homebrew-vi-1`), exported symbols "two" to four against v0.4, "in this phase" to "in this profile", Phase 13 gate-decision sentence restated self-contained | Counts now agree with this report (P1, SC5: four owned allocations, 20 exports = 16 + 4). All six `VIDEO_PHRASES` still present in the header, profile doc, qualification doc and LibFuturo note (counted); the 34 VI register-table rows are column-identical; `video_api` rows quote 84 / 223, 25 cases, capability 7719 unchanged. `check.docs()` runs inside both passing lanes |
| `include/gamecubicle/gamecubicle.h` | comment only: `GC_NO_FRAME` comment now says "no field end since create, reset or a successful image replacement" (+1 line) | No enumerator, type or declaration changed. The comment matches `video_valid` ("0 from create, reset or successful replacement"; its only clear is in `gc_reset`, which `gc_create_homebrew_ex` and a successful `gc_load_homebrew` both call; set in `video_latch`; read for `GC_NO_FRAME`) and the contract paragraph at the declaration. Line cites in this report shifted by one and are corrected below |
| `tests/video_api.c` | header comment only (describes the compiled-guest case and the generated `vi_fixture.h`; drops "added by a later plan of this phase") | No code line changed (diff read). `video_reference.py --check tests/video_api.c` still `VID_REF_PASS vectors=84 tags=223`, so no tag was added, lost or altered; `./build/video_api` 12/12 with the same case names; CTest 11/11 |
| `tools/video_reference.py` | docstring and two comment locators reworded; unused `EDGE_LO`, `MAX` (tuple target) and `MIB` removed | AST differs from `2176888` only by those three unused assignment targets (no other reference in `tools/`, `tests/`, `docs/`; `check.py` imports the module for `field_digests` and `load_oracle`, neither touched). `--check` 84 / 223 and `--self-test` `VID_REF_SELFTEST_PASS cases=8 known_answers=25` re-run; receipt `vi_output` fnv1a64 `83d3f1f296c72325` unchanged |
| `tools/build_vi.py` | unused `import os` removed | AST differs only by that import; `os` is not referenced in the file. `--check --build-dir build` `VI_PROOF_PASS` (0 producer invocations, product sha `9ba84ed8...`); `--self-test` `VI_SELFTEST_PASS cases=25` |
| `tools/time_reference.py` | trailing comment and one docstring reworded | AST identical modulo docstrings; `TIME_REF_PASS vectors=174 tags=268`, `TIME_REF_SELFTEST_PASS cases=4 known_answers=14` |

Both canonical lane receipts (`build/check-report.json` 12:47:10, `build-sanitizers/check-report.json` 12:47:37) post-date the last covered-file edit (12:46:42) and read `status: passed`, `video_cases` 12, `allocation_cases` 8, `time_cases` 16, `guest_producer_invocations` 0, `video_reference` 84 / 223, `vi_self_test` 25, the same `vi_product_sha256` and `vi_output`; I read them and did not re-run `check.py`. `src/`, `consumer/`, `fixtures/vi/` and `tools/check.py`, `fixtures/original-sum.json` are byte-identical to `2176888`, so SC4's consumer and package evidence and the single admission are untouched. Debt-marker and private-path scans over the changed files are clean. The cost clause of SC5 (a minima rule) was not re-measured: the cleanup cannot move it, and the two single cleanup-run totals (19.65 s normal, 23.47 s sanitizers, host load averages about 5 to 6 shortly after) are under the 60 s bound and fall under Caveat 1, not against it. No must-have regressed.

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| SC1 | At field end the machine latches a copy of the guest-programmed XFB; zero, out-of-range or overflowing extents give a flagged blank frame, never an API error or host OOB | VERIFIED | `src/machine.c:608-618` `video_latch` and the single boundary site `:654-656` (pre-flip parity and boundary tick captured before `vi_boundary`; latch only when it returns 1). `src/vi.h:165-186` `vi_scan_geometry`: masked fields, width 1..720 and height 1..576 checked before any multiply, extent formed in `uint64_t`, `base > ram_size` and `extent > ram_size - base` give blank. Copy runs only when not blank. Cases `video_blank_matrix`, `video_extent_edges`, `video_poff_rule`, `video_latch_timing`, `video_stream_fuzz` pass (re-run: 12/12 `./build/video_api`; ASan/UBSan lane green). |
| SC2 | `gc_query_video`/`gc_read_video` copy raw YUYV; short buffer is `GC_BUFFER_TOO_SMALL` with required bytes and no pixels; `GC_NO_FRAME`; refusals preserve outputs and state; `GC_CAP_VIDEO` only on VI profile; no color conversion | VERIFIED | `src/machine.c:689-719`: fixed order NULL, capability (before `struct_size` is read), exact `struct_size`, `GC_NO_FRAME`, then `cap != 0 && !buf`, `cap < need` writes `*info` only. Descriptor row 3 alone has `GC_CAP_VIDEO` (`:110`); capability 7719 VI, 1543 flat, 7 synthetic pinned. Core copies latch bytes verbatim (`memcpy`), blanks are zeros by `memset`. Static asserts pin 48-byte layout, offsets 32/40, status values 6/7. Cases `video_layout_caps`, `video_arg_order` (poison-fill compare of info, buffer and machine state), `video_lifecycle` pass; `allocation_api` 8/8 pass (fourth allocation, failed replacement keeps frame). |
| SC3 | Original freestanding C guest (admitted with source, recipe, producer, product, independent oracle ancestry; no libogc/SDK/protected content) double-buffers at least three frames driven by DI/DPV polling; native tests match every raw pixel of each flipped frame to a literal oracle; tearing/wrong-buffer and wrong-byte controls fail as expected | VERIFIED | `fixtures/vi/vi_guest.c` is original (only `<stdint.h>`), flips XFB A (0x00100000) and XFB B (0x01000000, page-offset path) across 4 frames, polls the DI0 status bit for the frame wrap and reads DPV into the mailbox. `fixtures/vi/oracle.json` is a literal band spec committed in `530db92` (strict ancestor of the product commit `9a414b2`; the first guest case `45921be` is later). `python3 tools/build_vi.py --check --build-dir build` prints `VI_PROOF_PASS` (0 producer invocations); `--self-test` `VI_SELFTEST_PASS cases=25`; `video_reference.py --check` `VID_REF_PASS vectors=84 tags=223`, `--self-test` pass. `video_guest_oracle` compares 2,457,600 bytes (serials 1-8) and passes. Controls re-run: `--wrong-result`, `--wrong-buffer`, `--wrong-byte` each exit 42 with one exact stderr marker. Pinned probe: 4 semantic / 7 total new forms inside the recorded 12; zero re-probes. |
| SC4 | The same two installed/relocated consumer builds run the exact VI fixture through the installed header/archive, read frames through the VI API, compare all bytes; legacy routes and goldens unchanged | VERIFIED | `consumer/main.c` includes only `<gamecubicle/gamecubicle.h>`; `vi_route` (`:282-389`) reads every new serial, compares all 307,200 bytes per field to its own literal band function, prints `CONSUMER_PASS route=VI ... bytes=2457600 fnv1a64=83d3f1f296c72325`, plus in-route API controls. Package receipt (`build/check-report.json`): `initial_vi`, `relocated_vi`, `consumer_builds` 2, `vi_output` {8 fields, 2,457,600 bytes}, `vi.elf` identity. Normalized diff against the pre-phase baseline: only declared video fields differ (normal lane: ten added `vi_*` evidence names, `vi_output`, `vi.elf`; sanitizer lane: video fields only); no evidence name removed; legacy case counts unchanged. Legacy tests, goldens and fixtures equal the base revision. |
| SC5 | Canonical offline normal and ASan/UBSan pass with named inventories, third-profile allocation-failure coverage, MMIO/VI write-stream fuzz and split-invariance without rebuilding the guest, within +8 s and under 60 s; qualification, profile docs and the LibFuturo note state exact limits | VERIFIED (with recorded caveat, see Caveats) | Both lanes passed on HEAD (orchestrator). Exact inventories: 11 CTest tests, 12 `video_cases`, 8 `allocation_cases`, 16 `time_cases`; `guest_producer_invocations` 0. `alloc_ex_constructor` fails at every index 1..4 on the VI profile; `video_stream_fuzz` (48 programs, non-vacuity gates) and `video_split_invariance` (budgets 1, 17, 4096 and a mix) pass. Cost: total 17.1 s normal and 21.4 s sanitizer on HEAD, under 60 s. Phase-close minima of six runs: normal 16.17 s vs baseline 11.38 s (+4.79 s); sanitizer 20.65 s vs 13.50 s (+7.14 s). The six `VIDEO_PHRASES` appear verbatim in the header, profile doc, qualification doc and LibFuturo note (grep count at least 1 each); `docs/libfuturo-fit.md` carries the dated 2026-11-25 refresh (GRAY8/RGB24/INDEX8, no YUYV, no rumble); `docs/homebrew-vi-profile.md` has `XFB latch and frame API` and `Frame limits`; `docs/qualification.md` has `Installed VI qualification`. |
| P1 | (15-01) 7719 on VI only, four owned allocations with failure at the fourth freeing RAM, payload and machine, frame API/reset/latch allocate nothing, exports are baseline plus exactly two | VERIFIED | `src/machine.c:353-355` allocates the latch only when the descriptor row has `GC_CAP_VIDEO` and frees RAM, payload and machine on failure; `gc_destroy` frees it (`:317`); `gc_reset` clears only the valid flag (`:279`). `nm -gU` diff: baseline 18 symbols plus `gc_query_video`, `gc_read_video` exactly (SYMBOLS_OK). `./build/allocation_api` re-run: 8/8 passed. |
| P2 | (15-02) Independent reference derives every `ref:vid_*` literal; page-offset rule pinned with hand vectors; mutants detected | VERIFIED | `tools/video_reference.py --check` and `--self-test` re-run and pass. `build-phase15-baseline/mutations-15-02.log` (control passed; M01-M14 and X01-X07 detected) and `mutations-15-04.log` (M01-M20 and the X set detected, 0 survived). `src/vi.h:147-164` documents the single top-flag-governs-both-parities rule as project-defined and hardware-unverified. |
| P3 | (15-04) Write-stream fuzz with non-vacuity and shadow checks; benchmark and cost recorded | VERIFIED | `video_stream_fuzz` is the twelfth case and passes in both lanes; `15-BENCHMARK.md` records A/A noise floor, A/B, runtimes, CTest timeout and load before/after (local, non-gating). |
| P4 | (15-05) One batched enrollment, one admission, receipts and phrase gates | VERIFIED | `sha256(tools/check.py)` = `e6d6f6c3...` equals `fixtures/original-sum.json` `source_sha256`. CTest registers `video_api` (11 tests). Receipt keys `video_cases`, `video_reference`, `vi_self_test`, `vi_product_sha256`, `vi_output` present. |
| P5 | (15-06) Docs, LibFuturo refresh and lessons; no private paths in public artifacts | VERIFIED | `docs/libfuturo-fit.md` Raw video row filled with the format gap and the dated refresh. `.planning/LESSONS.md` has the Phase 15 section. Grep for `/Users/`, `/home/<user>`, `/private/` over README, docs, include, `fixtures/vi`, consumer and LESSONS returns nothing. |

**Score:** 10/10 truths verified (0 present-but-behavior-unverified). The behavior-dependent truths (field-end ordering, serial/parity/latch_tick closed forms, reset and replacement clearing the frame, failed replacement keeping it, refusal postconditions) are each exercised by a passing named case (`video_latch_timing`, `video_lifecycle`, `video_arg_order`, `alloc_ex_lifecycle`), not by presence alone.

### Deferred Items

None. No later phase exists in this milestone, and no gap was deferred.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `include/gamecubicle/gamecubicle.h` | Status 6/7, flags, 48-byte `gc_video_info`, two const functions, frame contract and six phrases | VERIFIED | Present at `:21-23`, `:172-224` (one line later than at original verification, after the `GC_NO_FRAME` comment edit); no header static assert; no unsettled constant. |
| `src/vi.h` | `vi_boundary` returns 1 at field end, `vi_scan_geometry` | VERIFIED | `:165-186`, `:199-220`. |
| `src/machine.c` | Latch, capability, API, layout asserts | VERIFIED | `:55-66`, `:110`, `:353-355`, `:608-618`, `:654-656`, `:689-719`. |
| `tests/video_api.c` | Twelve named cases and three exit-42 modes | VERIFIED | 12 cases passed, all `checks > 0`, `ndebug` true; the audit cleanup changed the header comment only. |
| `tools/video_reference.py` | Independent derivation, `--check`, `--self-test` | VERIFIED | Re-run passes (84 vectors, 223 tags; 8 cases, 25 known answers). |
| `fixtures/vi/*` and `tools/build_vi.py` | Source, recipe, oracle, admission, product, offline check | VERIFIED | `VI_PROOF_PASS`, `VI_SELFTEST_PASS cases=25`. |
| `consumer/main.c` | `--vi` route | VERIFIED | `:249-393`. |
| `docs/homebrew-vi-profile.md`, `docs/qualification.md`, `docs/libfuturo-fit.md`, `docs/homebrew-profile.md`, `README.md` | Exact limits and refresh | VERIFIED | Headings and phrases present; see SC5. |
| `tools/check.py`, `tools/package_check.py`, `fixtures/original-sum.json` | Enrollment, VI package route, single admission | VERIFIED | Digest match; evidence names present. |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `src/machine.c` | `src/vi.h` | `vi_boundary(...)` return gates `video_latch`; `vi_scan_geometry` | WIRED | `:656`, `:610`. |
| `tests/video_api.c` | header | public API only | WIRED | Case run against built archive. |
| `tools/video_reference.py` | `tests/video_api.c` | `ref:vid_*` tags | WIRED | `--check` pass, 223 tags. |
| `tools/build_vi.py` | `tools/probe_vi.py` | read-only import, implemented set from probe report | WIRED | Gate applied in `--check`. |
| `CMakeLists.txt` | `tools/build_vi.py` | `--generate` for `vi.elf`/`vi_fixture.h` | WIRED | `video_api` runs against generated product; `DEPENDS` now also lists `tools/probe_vi.py`, `tools/build_surface.py` and `fixtures/vi-probe/probe-report.json`. |
| `tools/check.py` | `tools/build_vi.py`, `video_reference.py` | stages and receipt | WIRED | `vi_self_test`, `video_reference`, `vi_product_sha256` in the receipt. |
| `tools/package_check.py` | `consumer/main.c` | `--vi` in initial and relocated stages | WIRED | `initial_vi`, `relocated_vi`. |
| `fixtures/original-sum.json` | `tools/check.py` | `source_sha256` | WIRED | Digests equal. |

### Data-Flow Trace (Level 4)

| Artifact | Data | Source | Produces Real Data | Status |
|----------|------|--------|--------------------|--------|
| `gc_read_video` output | latch bytes | guest RAM copied at field end from guest-programmed registers | Yes (guest-written pixels, byte-compared to the literal oracle) | FLOWING |
| Consumer `--vi` | field bytes | installed archive `gc_read_video` | Yes (all 2,457,600 bytes compared; FNV-1a-64 equals the independent derivation) | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| 12-case video suite | `./build/video_api` | 12/12 passed, `ndebug` true | PASS |
| Allocation inventory | `./build/allocation_api` | 8/8 passed | PASS |
| Independent reference | `python3 -I tools/video_reference.py --check tests/video_api.c` / `--self-test` | `VID_REF_PASS vectors=84 tags=223` / `VID_REF_SELFTEST_PASS cases=8 known_answers=25` | PASS |
| Offline guest admission | `python3 tools/build_vi.py --check --build-dir build` / `--self-test` | `VI_PROOF_PASS` (0 producer invocations) / `VI_SELFTEST_PASS cases=25` | PASS |
| Failing controls | `./build/video_api --wrong-result` / `--wrong-buffer` / `--wrong-byte` | each exit 42 with one exact marker | PASS |
| Exports | `nm -gU` diff vs baseline plus two | identical | PASS |
| Normalized reports vs pre-phase baseline | script over both `check-report.json` | only declared video fields differ | PASS |

### Probe Execution

No `scripts/*/tests/probe-*.sh` probes are declared by this phase. The phase's probe-style checks are the `video_reference.py` and `build_vi.py` commands above, run in my own process (SKIPPED for shell probes: none declared).

### Requirements Coverage

| Requirement | Source Plan(s) | Description | Status | Evidence |
|-------------|----------------|-------------|--------|----------|
| VI-03 | 15-01, 15-02, 15-04 | Field-end latch; blank frame on misprogramming | SATISFIED | SC1. |
| FRAME-01 | 15-01, 15-02 | Query/read API, `BUFFER_TOO_SMALL`, `NO_FRAME`, refusal postconditions | SATISFIED | SC2. |
| FRAME-02 | 15-01, 15-02, 15-05, 15-06 | `GC_CAP_VIDEO` static on VI only, documented limits, no conversion | SATISFIED | SC2, SC5. |
| GUEST-01 | 15-03 | Original admitted guest, DI/DPV polling, three or more frames | SATISFIED | SC3. |
| GUEST-02 | 15-03 | Every pixel vs literal oracle, tearing/wrong-byte controls | SATISFIED | SC3. |
| PKG-01 | 15-05 | Installed/relocated consumer VI route, legacy unchanged | SATISFIED | SC4. |
| PKG-02 | 15-01, 15-03, 15-04, 15-05, 15-06 | Inventories, third-profile allocation failure, fuzz, split invariance, cost | SATISFIED (with caveat) | SC5. |
| PKG-03 | 15-05, 15-06 | Qualification, profile docs, LibFuturo note state exact limits and refresh | SATISFIED | SC5. |

All eight IDs appear in PLAN frontmatter and in REQUIREMENTS.md (all marked Complete, mapped to Phase 15). No orphaned requirement.

### Anti-Patterns Found

None. `TBD`/`FIXME`/`XXX`/`TODO`/`HACK`/`PLACEHOLDER` count is 0 in every production, tool, test, fixture and doc file listed above. No stubs: the latch, API, consumer route and tools are substantive and wired.

### Caveats (documented, not blockers)

1. **Sanitizer-lane cost margin is thin.** The +8 s bound was met on the minima rule only after one bounded repeat set: first set minimum 21.81 s (+8.31 s over the 13.50 s baseline minimum, above the bound), repeat set gave 20.65 s, six-run minimum +7.14 s. Baseline and close runs were taken at different host loads (10 to 13 vs 4.7 to 8.7), so the margin is partly host noise. A single HEAD sanitizer run read 21.39 s (+7.89 s), after the review-fix self-test stage was added; the bound is a minima comparison, not a load-independent guarantee. Normal lane has comfortable margin (+4.79 s). Recorded in `15-VALIDATION.md`.
2. **`tests/surface_controls.py` has one added line** (hand-built receipt key `vi_output`, commit `ede3600`) although the plan listed it frozen. It was forced by the new required receipt key; documented as a deviation and in LESSONS. All other frozen tools, legacy tests, fixtures and the CI workflow equal the base revision.
3. **LibFuturo refresh** is a fresh read-only read recorded as facts and a date (2026-11-25) only; adoption stays unqualified. No sibling path or commit is named in public docs.
4. **Latch semantics are project-defined and hardware-unverified by design** (page-offset flag from the top-left register for both parities; live register read at the field wrap; step in 32-byte units). The header, profile doc and qualification doc state this as a non-claim.
5. **CTest `TIMEOUT 26` for `video_api`** can go red on a heavily contended host (review observed 39 s sanitizer run; re-measured at about 4.9 s on a normal-load host). The gate fails closed, so the residual risk is a spurious red, not a missed defect.
6. **Stale count in planning docs:** `15-VALIDATION.md` (and the `15-03-SUMMARY.md` record) cite `VI_SELFTEST_PASS cases=20`; after review fix WR-01/WR-02 the tool and the gate report 25. Documentation drift only; the code, gate and public docs are correct.

### Human Verification Required

None. Every must-have was checked programmatically; nothing here is visual, real-time or external-service behavior. Hardware, GX, color and timing accuracy are explicit non-claims, not verification gaps.

### Gaps Summary

No gaps. All five ROADMAP success criteria and the plan-level must-haves are met on observed evidence. Phase 13 and 14 evidence is preserved: the normalized canonical reports equal the pre-phase baseline apart from the declared video fields, the capability pins moved only as planned (7687 to 7719 on the VI profile; 1543 and 7 unchanged), and exported symbols are the baseline plus exactly two.

---

_Verified: 2026-11-25T17:53:00Z (re-attestation; original verification written against HEAD e3baa2b)_
_Verifier: Claude (gsd-verifier)_
