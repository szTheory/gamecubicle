---
phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
plan: "05"
subsystem: installed-package-proof
tags: [installed-consumer, vi-route, literal-band-spec, hashed-receipt, enrollment, admission, profile-docs, qualification-docs, cost-levers]

requires:
  - phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
    provides: "Plans 15-01 to 15-04: the field-end latch and frame API, tools/video_reference.py, the admitted VI guest (2,128 bytes) with tools/build_vi.py, the twelve-case video_api suite, the 26 s CTest timeout and the cost record"
provides:
  - "consumer --vi: an installed-header-and-archive route that reads all eight fields of the admitted guest through gc_read_video, compares all 2,457,600 bytes with its own literal band specification, prints CONSUMER_PASS route=VI profile=homebrew-vi-1 fields=8 frames=4 bytes=2457600 fnv1a64=83d3f1f296c72325 and runs three in-route interface controls"
  - "docs/homebrew-vi-profile.md: XFB latch and frame API, Frame limits, Four documented deviations, capability 7719, rewritten stale statements, video verification inventory and sources; docs/qualification.md: Installed VI qualification"
  - "One batched enrollment: video_api in CTest (11 tests, TIMEOUT 26), the twelve-case VIDEO_REQUIRED inventory and three exit-42 markers, the video reference stage, build_vi prepare/generation/--check, six VIDEO_PHRASES with controls (docs_controls 14), vi_output receipt, 49 package evidence names and stale-evidence bindings for every new source and artifact"
  - "A single reviewed admission refresh (source_sha256 only) and both canonical lanes green with normalized reports equal to the pre-phase baseline"
affects: [15-06]

# Actuals (#2632): chars/4 over the added and removed lines of the six production commits (text files; the benchmark record is not counted)
actuals:
  tokens: 20360
  tasks: 3
  commits: 7
plan_head_before: a395107fe0ec61ab5fc23cb64559d4820737a95c
plan_head_after: 25c039a4f5757dacdb10e1d509d5878a4014fdf8

tech-stack:
  added: []
  patterns:
    - "Installed route per guest: exact-size reader (cap + 1), create through the options constructor, literal specification inside the consumer (original application content), FNV-1a-64 receipt line, in-route controls that run on the latched frame, and package-side controls reusing the already-built initial executable (no extra build)"
    - "Receipt with an independently derived value: the package vi_output digest is compared with video_reference.field_digests over the literal oracle, imported read-only by path with the bytecode flag restored"
    - "Dress rehearsal in a scratch copy: the whole enrolled tree plus its own admission ran both lanes outside the repository before the one real admission, so a defect in the batched edit could not need a second admission"
    - "Paired interleaved cost measurement against an exported pre-change tree, because lane totals on a loaded host move more than the effect measured"

key-files:
  created: []
  modified:
    - consumer/main.c
    - docs/homebrew-vi-profile.md
    - docs/qualification.md
    - CMakeLists.txt
    - tools/check.py
    - tools/package_check.py
    - fixtures/original-sum.json
    - tests/surface_controls.py
    - tests/video_api.c
    - tools/build_vi.py
    - .planning/phases/15-xfb-scanout-frame-api-and-installed-vi-proof/15-BENCHMARK.md

key-decisions:
  - "The consumer route writes no file: PGM or RGB export is host policy and the hashed vi_output receipt (fields, bytes, FNV-1a-64) is the retained evidence (OQ-3; the optional consumer PGM of CONTEXT was deliberately dropped)"
  - "The profile and qualification sections landed here, not in 15-06, because docs() registers their headings and phrases in the single check.py edit (a heading added later would need a second edit and a second admission); 15-06 keeps README, the flat profile document, the LibFuturo fit note and the cost paragraph"
  - "producer evidence also binds tools/probe_vi.py, tools/producer.py, tools/forms_reference.py and fixtures/vi-probe/probe-report.json: tools/check.py now imports build_vi, which imports probe_vi and the producer tool, so the isolated stale-evidence copies must contain them or every probe fails with an import error instead of the intended marker"
  - "Cost levers: the guest's budget-1 schedule of video_split_invariance was bounded for every long program to its first two fields (budget 1 still runs in full for the one-half-line program; budgets 17, 4096 and the mix run everything in full), and tools/build_vi.py loads probe_vi on first use; the fuzz-size levers were left unapplied"
  - "The three exit-42 control modes, the expected_vi_digest import and the package stale probes follow the existing time-stage patterns; ALLOCATION_REQUIRED, TIME_MMIO_REQUIRED, REGRESSION_COMMAND, .planning/config.json and the CI workflow are untouched"

patterns-established:
  - "A change to the package receipt key set must be followed through every hand-built receipt in tests (tests/surface_controls.py builds one); the scratch rehearsal found it before anything was admitted"
  - "Never edit tools/check.py after the admission: everything found late goes to a file the admission digest does not cover (tests, other tools, documents)"

requirements-completed: [PKG-01, PKG-02, PKG-03, FRAME-02]

coverage:
  - id: D1
    description: "PKG-01: a consumer built only against the installed header and archive runs --vi on the exact admitted guest through gc_create_homebrew_ex(GC_PROFILE_HOMEBREW_VI), sees GC_NO_FRAME before the first field, reads every new field through gc_read_video, compares all 2,457,600 bytes of serials 1 to 8 with its own literal band specification and prints the pass line with the digest that equals the independent derivation (83d3f1f296c72325); argument, open, size and load failures exit 2 with exact lines, a first-palette-byte mutation exits 1 with serial=1 offset=0 observed=17 expected=16, and the legacy routes print their existing lines"
    requirement: "PKG-01"
    verification:
      - kind: integration
        ref: "task verify against a scratch installation; python3 tools/check.py --build-dir build (initial_vi, relocated_vi, vi_input_refused, vi_reader_bounds, vi_wrong_result_refused, vi_fixture_identity_refused, vi_output_identity in the package receipt)"
        status: pass
    human_judgment: false
  - id: D2
    description: "PKG-03 and FRAME-02: the profile document states capability 7719, the latch point, the pinned page-offset rule with the logged source conflict, the blank tiers, the API contract, Frame limits, the four deviations and the video verification inventory, and the qualification document has Installed VI qualification, each with the six phrases on one line; no stale scanout statement or old capability value remains in either document"
    requirement: "PKG-03, FRAME-02"
    verification:
      - kind: unit
        ref: "task verify (heading, phrase, stale-statement and host-path checks) and check.docs() / check.docs_controls() (14 controls) inside both canonical lanes"
        status: pass
    human_judgment: true
    rationale: "The checks prove that headings and phrases exist and stale strings are gone, not that the prose is accurate and complete; the accuracy review belongs to the phase review and the 15-06 documentation pass (README, the flat profile document and the LibFuturo note still carry the old capability value and scanout statements)"
  - id: D3
    description: "PKG-02: one batched enrollment covers CMake, tools/check.py, tools/package_check.py and the surface-controls receipt; one admission after it changes source_sha256 only and equals the digest of the committed tools/check.py; both canonical lanes pass with 11 CTest tests, twelve video cases, the reference stage (84 vectors, 223 tags, self-test 8 cases and 25 known answers), the three exit-42 markers, 49 package evidence names, consumer_builds 2, zero guest-producer invocations and normalized reports equal to the pre-phase baseline"
    requirement: "PKG-02"
    verification:
      - kind: integration
        ref: "python3 tools/check.py --build-dir build; python3 tools/check.py --build-dir build-sanitizers --sanitizers; the plan's normalized-report comparison script (prints True); the admission-diff gate"
        status: pass
    human_judgment: false
  - id: D4
    description: "Cost: the enrolled lanes measured against the pre-enrollment tree in interleaved pairs; the normal lane is +4.1 to +5.4 s in the last series, the sanitizer lane +5.0 to +12.0 s over the six pairs after the first lever (median +7.1, mean +7.6) against the +8 s local budget; every enrolled lane total stays between 17 and 29 s"
    requirement: "PKG-02"
    verification:
      - kind: other
        ref: "15-BENCHMARK.md section Plan 15-05 (36 lane runs, all exit 0)"
        status: pass
    human_judgment: true
    rationale: "The budget is local and non-gating and the host load (9 to 12) moved the base lane by up to 8 s; the worst sanitizer pairs exceed +8 s, so 15-06 re-measures and decides on the unapplied levers"

# Metrics
duration: 36min
completed: 2026-11-25
status: complete
---

# Phase 15 Plan 05: Installed VI consumer route, video docs and the batched enrollment Summary

**The installed consumer reads and byte-checks every flipped field of the admitted VI guest (all 2,457,600 bytes against its own literal band specification, digest 83d3f1f296c72325) in both installed and relocated builds, the profile and qualification documents state the frame contract and its limits with enforced phrases, and one reviewed admission refresh enrolls the whole video inventory in both canonical lanes with legacy evidence unchanged.**

## Performance

- **Duration:** 36 min (started 2026-11-25T16:03:53Z, completed 2026-11-25T16:40Z; metadata commits follow)
- **Tasks:** 3 of 3 (Task 1 is a tracer)
- **Files:** 11 modified (7 plan-listed plus `tests/surface_controls.py`, `tests/video_api.c`, `tools/build_vi.py` and the benchmark record); no new tracked file

## Accomplishments

- **Consumer `--vi` (Task 1, a tracer):** reads the file with the exact admitted size (2,128 bytes, cap plus one), creates through `gc_create_homebrew_ex`, requires profile `homebrew-vi-1`, capability 7719, `GC_CAP_VIDEO` and a first query of `GC_NO_FRAME`, then advances in 4096-instruction calls and queries after each. For every serial it requires serial = last + 1, parity (serial - 1) mod 2, latch tick 8,108,100 x serial, flags 0, YUYV, 640 x 240 / 1280 / 307,200, reads into a static 829,440-byte buffer, compares every byte with the literal formula (first mismatch prints `CONSUMER_VI_RESULT_FAIL reason=raw serial=.. offset=.. observed=.. expected=..`, exit 1) and folds the bytes into FNV-1a-64. After the guest idles it checks the eight mailbox words and runs three controls on the latched frame (one byte short gives `GC_BUFFER_TOO_SMALL` with every pixel untouched, a NULL buffer with capacity 0 gives `GC_BUFFER_TOO_SMALL` and 307,200, a `struct_size` of 47 gives `GC_INVALID_ARGUMENT` with the output untouched). Argument, open, size and load failures exit 2 with exact lines; the first run printed the pass line and the digest equal to the tagged total of `tests/video_api.c`. The route runs in about 0.07 s and writes no file.
- **Documents (Task 2):** the profile document gained `XFB latch and frame API` (latch point and serial, 829,440-byte buffer as the fourth owned allocation, the geometry table, the pinned page-offset rule with the community-document, library and emulator-source disagreement, tier precedence, the three blank tiers, struct layout and validation order with the single info-write carve-out, raw YUYV, a frame is one field) and `Frame limits`; the scope paragraph, the register-table rows, the polled-timing enable bullet, the choices and conflicts tables and the inventory were rewritten; `Four documented deviations` adds the picture registers read live at the field wrap and rewrites the enable deviation (the one-line sentence ending `the polled beam keeps counting model time regardless of ENB.` is kept). The qualification document gained `Installed VI qualification` and had its capability value, scope, installed-adoption, limits and prerequisites statements brought up to date.
- **Enrollment and admission (Task 3):** one commit (CMake, `tools/check.py`, `tools/package_check.py`, `tests/surface_controls.py`) and one admission commit whose diff is exactly the `source_sha256` line, equal to the SHA-256 of the committed `tools/check.py`. `docs_controls()` returns 14, `PACKAGE_REQUIRED` has 49 names, CTest has 11 tests, `ALLOCATION_REQUIRED` stays 8 and `TIME_MMIO_REQUIRED` 16. The receipt keys `video_cases` (12), `video_reference`, `vi_product_sha256` and the package `vi_output` ({fields 8, bytes 2,457,600, fnv1a64 83d3f1f296c72325}, compared with `video_reference.field_digests` over the literal oracle) are in both lanes' reports. The package proof runs `--vi` in the initial and relocated consumer builds after identity re-assertion, and on the initial build also runs the argument, missing-file and wrong-container (a DOL padded to 2,128 bytes) refusals, the reader bounds at 0, 2,127, 2,128 and 2,129, the first-palette-byte mutation located through the ELF program headers, and the identity mutation of the copied caller file. `consumer_builds` stays 2.
- **Results:** both lanes pass; the plan's normalized comparison against the pre-phase baseline prints True (drops `timings`, `video_cases`, `video_reference`, `vi_product_sha256`, the package digests, `vi_output`, `vi.elf` and the ten `vi` evidence names); legacy package evidence and `consumer_builds` are unchanged.

## Task Commits

1. **Task 1: Installed consumer `--vi` route end to end against a scratch installation (tracer)** - `717dd5c` (feat)
2. **Task 2: Profile video sections, rewritten stale statements and the installed VI qualification section** - `8ee93ac` (docs)
3. **Task 3: One batched enrollment edit** - `ede3600` (test), **single reviewed admission refresh** - `b1e840a` (test)
4. **Cost levers after measurement:** `871f772` (test: bound the one-instruction split schedule), `0c7b01b` (perf: load probe_vi on first use)
5. **Benchmark record** - `25c039a` (docs)

**Plan metadata:** recorded in the docs commits that follow this file (SUMMARY, then STATE, ROADMAP and REQUIREMENTS).

## Admission diff review

`cp fixtures/original-sum.json build/original-sum.before.json`, then one `python3 tools/check.py --build-dir build --admit`. The diff is one line: `source_sha256` `f6964dafc4581128aacfe1614dd180c18e4efa78e1bece094b616b448e5e69dd` to `59c38f4bda02e21b51c84d703676159e86a8b8bbf0bdabd7c275c3f4eb072394`, which equals the SHA-256 of the committed `tools/check.py`; the key set and every other value are identical (checked by the plan's script). No canonical run happened between the enrollment commit and the admission; the edited functions were called directly (`docs`, `docs_controls`, constants, `package_fixture_products`).

## Measured lane timings (full tables in 15-BENCHMARK.md)

Paired interleaved runs against the pre-enrollment tree on a shared, loaded host (one-minute load 9 to 12); 36 lane runs, all exit 0.

| Series | Lane | Paired deltas (s) |
|--------|------|-------------------|
| 1, after enrollment | normal | +13.7, +11.2, +6.3 |
| 1 | sanitizers | +9.3, +10.4, +7.5 |
| 2, after the split-invariance lever | normal | +9.9, +7.6, +7.6 |
| 2 | sanitizers | +7.5, +5.0, +5.4 |
| 3, after the lazy import | normal | +5.4, +5.1, +4.1 |
| 3 | sanitizers | +12.0, +9.0, +6.6 |

Enrolled lane totals in series 3 were 18.0 to 22.1 s (normal) and 22.0 to 28.5 s (sanitizers), against base totals of 13.9 to 17.0 and 15.4 to 16.6 s. The video reference stage costs 1.3 to 1.7 s per lane, `video_api` 1.75 to 2.0 s (normal) and 5.0 to 6.1 s (sanitizers) in these runs.

## Decisions Made

See `key-decisions` above. The ones 15-06 must carry: `tools/check.py` is admitted and must not be edited again without a new reviewed admission; the sanitizer-lane delta is inside the +8 s budget on the median and mean of the six post-lever pairs and above it on the two worst pairs, so the fuzz-size levers (48 to 36 programs, 8 to 4 shadowed) remain available but would need the mutant batch re-run.

## Deviations from Plan

**1. [Rule 3 - Blocking] The package receipt key set changed, so a hand-built receipt in the surface controls broke**
- **Found during:** Task 3, in the scratch rehearsal (the `surface_controls` CTest case failed with "required package proof or build inventory missing")
- **Issue:** `tests/surface_controls.py` builds a package receipt by hand and expects `validate_package_receipt` to accept it; the new required key `vi_output` made it fail. The plan does not list the file
- **Fix:** the receipt gains `"vi_output": {"fields": 8, "bytes": 2457600, "fnv1a64": check.expected_vi_digest()}`; no negative case changed (the surface checks run before the VI check)
- **Files modified:** `tests/surface_controls.py`
- **Committed in:** `ede3600`

**2. [Rule 3 - Blocking] The isolated stale-evidence copies need the import chain of build_vi**
- **Found during:** Task 3 planning of the evidence sources
- **Issue:** `tools/check.py` now imports `build_vi`, which imports `probe_vi` and the producer tool; `package_stale_control` copies only the files bound in producer evidence, so every probe would have failed with an import error instead of the intended marker
- **Fix:** sources also bind `tools/probe_vi.py`, `tools/producer.py`, `tools/forms_reference.py` (the import chain of the independent reference) and `fixtures/vi-probe/probe-report.json` (read by the gate); the probe for a missing `tools/build_vi.py` expects `No module named 'build_vi'`
- **Files modified:** `tools/check.py`
- **Committed in:** `ede3600`

**3. [Cost] Two cost changes beyond the plan, after the enrolled lanes measured above +8 s**
- **Found during:** the lane measurements of Task 3 (series 1: normal +10.4 s, sanitizers +9.0 s mean against the pre-enrollment tree)
- **Fix:** (a) the documented lever of the guest's budget-1 schedule, extended to every long program: budget 1 now covers the first two fields of the guest, tracer, late-write and live-flip programs and the one-half-line program in full; the other schedules are unchanged and the logs are compared over the latches both saw (check count 116,023,567 to 55,809,450). The planted split-dependent mutants (no slice to the deadline, no latch when a call ends on the boundary, a budget-dependent tick) are still detected by `video_split_invariance`; (b) `tools/build_vi.py` loads `probe_vi` on first use (import of `tools/check.py` 0.055 s to 0.03 s)
- **Files modified:** `tests/video_api.c`, `docs/homebrew-vi-profile.md` (the inventory row), `tools/build_vi.py`
- **Committed in:** `871f772`, `0c7b01b`

**Plan-stated deviation and a dropped option (not new):** the profile and qualification sections landed here instead of 15-06 (the plan's own note: `docs()` registers their headings and phrases in the single edit), and the optional consumer PGM of CONTEXT was deliberately dropped.

**Method addition (not a deviation):** the whole enrolled tree, with its own `--admit`, ran both lanes in a scratch directory outside the repository before the real admission, and the cost series used an exported pre-enrollment tree; nothing in the repository was admitted twice.

**Total deviations:** 3 (2 blocking fixes, 1 cost lever set). **Impact:** none on evidence strength except the bounded budget-1 split schedule (documented, mutant-checked); the enrolled inventories are exactly the planned ones.

## Issues Encountered

- A first scratch run failed on `surface_controls` (deviation 1); the same run showed every new inventory, control marker and stale probe otherwise passing.
- Lane totals on the shared host varied by up to 8 s between runs of the same tree, so no single run decides the cost question; the paired series are the evidence and the worst sanitizer pairs exceed the budget.
- After the enrollment the 15-04 projection (+7.6 s sanitizers, +2.9 s normal) proved too low for the normal lane because it left out the package stage (fifteen new stale probes, VI consumer runs, two digest derivations) and the two control runs of the video reference.

## Known Stubs

None. No hardcoded empty values, placeholder text or unwired data in the files changed by this plan. No entry was added to `.planning/WINDOWS.md`.

## Threat Flags

None beyond the plan's register. T-15-19 (consumer reader): exact-size reader with the cap-plus-one read, bounds controls at 0, N-1, N and N+1, wrong-container and identity-mutation controls, identity re-assertion before each positive run. T-15-20 (frame buffer): static 829,440-byte buffer, exact capacity, in-route small-buffer control with the poison intact. T-15-21 (admission): one explicit `--admit`, a diff gate that allows `source_sha256` only and requires it to equal the committed digest. T-15-22 (silently dropped evidence): exact sets (11, 12, 49, 8, 16), report controls, three exit-42 markers, receipt controls on `vi_output`, stale probes for the new sources and artifacts. T-15-23 (public docs): host and temporary path greps pass; URLs are public; facts re-expressed. T-15-24 (over-claiming): six phrases enforced in the header and both documents with removal controls (all six phrases checked in both documents in a rehearsal).

## User Setup Required

None - no external service configuration required. The pinned producer archive was not needed (all guest generation is offline from the committed product).

## Next Phase Readiness

- Ready for 15-06 (documentation close, LibFuturo fit refresh, cost bound and phase gates). Facts: `video_api` is registered with CTest (TIMEOUT 26); `tools/check.py` digest `59c38f4b...` is admitted and any further edit needs a new reviewed admission; the receipt carries `video_cases`, `video_reference`, `vi_product_sha256` and `package.vi_output`; the scratch-comparable baseline is `build-phase15-baseline/check-report.json` and `check-report-sanitizers.json`, with the enrolled reports kept as `check-report-15-05.json` and `check-report-sanitizers-15-05.json`.
- Still stale for 15-06 (outside this plan's file list): `README.md` (capability 7687 and the "no scanout, frames" sentence, the installed example block without `--vi`), `docs/homebrew-profile.md` (line 25 capability 7687 and the probed-forms section of the draft guest), `docs/libfuturo-fit.md` (the Raw video row and a dated refresh note). `docs/qualification.md` is edited again in 15-06 (the cost paragraph); any documentation edit changes producer-evidence digests, so the canonical lanes run again after it. The six phrases are already enforced in the header, the profile document and the qualification document; the LibFuturo note is to be grepped by 15-06.
- Cost: the sanitizer lane is inside the +8 s budget on the median and mean of six paired deltas and above it on the two worst; 15-06 re-measures with paired runs and decides on the unapplied levers (fuzz programs 48 to 36, shadowed programs 8 to 4).
- Candidate lessons for the phase close: a receipt key change must be followed through every hand-built receipt in tests; a newly imported tool's own imports belong in the isolated stale-evidence copies; rehearse a batched admitted edit in a scratch copy so the single admission stands; measure lane cost in interleaved pairs against an exported pre-change tree.
- The latch, the register rules, the API and the consumer route remain project-defined and hardware-unverified; nothing here is a hardware, GX, color or timing-accuracy claim. No blockers.

## Self-Check: PASSED

`consumer/main.c`, `docs/homebrew-vi-profile.md`, `docs/qualification.md`, `CMakeLists.txt`, `tools/check.py`, `tools/package_check.py`, `fixtures/original-sum.json`, `tests/surface_controls.py`, `tests/video_api.c`, `tools/build_vi.py` and `15-BENCHMARK.md` exist; commits `717dd5c`, `8ee93ac`, `ede3600`, `b1e840a`, `871f772`, `0c7b01b` and `25c039a` are ancestors of HEAD; `git rev-list --count` from the plan base gives 7; the task-1 and task-2 verify commands pass; the plan's normalized-report comparison prints True for both lanes; the admission-diff gate and the clean-enrollment-files gate pass; CTest lists 11 tests; both lanes passed in every one of the 36 measured runs.

---
*Phase: 15-xfb-scanout-frame-api-and-installed-vi-proof*
*Completed: 2026-11-25*
