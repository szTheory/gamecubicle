---
phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
plan: "03"
subsystem: verification-evidence
tags: [original-guest, pinned-probe, implemented-form-gate, literal-oracle, admission, split-invariance, failing-controls, byte-exact-fields]

requires:
  - phase: 15-xfb-scanout-frame-api-and-installed-vi-proof
    provides: "Plans 15-01 and 15-02: the field-end latch, gc_query_video / gc_read_video, tools/video_reference.py, the hand-program helpers of tests/video_api.c"
provides:
  - "fixtures/vi: an original double-buffering VI guest (A/B flip at the frame wrap through DI0 and DPV polling, XFB B above 16 MiB through the page-offset path), its startup, linker script and pinned recipe"
  - "A pinned re-probe of the final source: new forms or, lwzux, lhz, sth plus the barriers sync, eieio, dcbf (4 semantic, 7 total), all inside the twelve implemented forms; zero constrained re-probes"
  - "fixtures/vi/oracle.json (literal band specification, committed alone before admission and before any execution), admission.json and the admitted product fixture.elf (2,128 bytes)"
  - "tools/build_vi.py: --probe, --admit, --rebuild (explicit archive), offline --check, --generate, --self-test (20 refusal cases), and the prepare, generation, generated, enrolled, implemented_forms and gate helpers for check.py"
  - "Three more video_api cases (eleven in total) and three exit-42 control modes; tools/video_reference.py derives 217 tags (83 vectors) including the nine guest digests"
affects: [15-04, 15-05, 15-06]

# Actuals (#2632): chars/4 over the added and removed lines of the five production commits (text files only; the binary product is not counted)
actuals:
  tokens: 21272
  tasks: 3
  commits: 5
plan_head_before: c88314463aacf73d3da00ddf9e278e96b4605546
plan_head_after: 45921be252d675bf208de651515aea4f5020de9d

tech-stack:
  added: []
  patterns:
    - "Constrain-then-stop gate: the compiled guest's new forms must be a subset of the implemented set read from the Phase 13 report (never retyped), within the frozen counting rule and cut; a gate failure exits 3 and writes nothing"
    - "Oracle-first admission: the literal oracle is its own commit, a strict git ancestor of the commit that adds the product, which is an ancestor of the first commit that contains a guest case (all three checked)"
    - "Per-latch hash (serial, parity, flags, format, geometry, latch tick, FNV-1a-64 of the bytes) compared across call schedules 1, 17, 4096 and 1, 17, 4096, 3, 4095"
    - "Failing-control modes print one stderr line built from runtime values (not constants), so a mode that trips for another reason prints different numbers"

key-files:
  created:
    - fixtures/vi/vi_guest.c
    - fixtures/vi/start.s
    - fixtures/vi/link.ld
    - fixtures/vi/recipe.json
    - fixtures/vi/oracle.json
    - fixtures/vi/admission.json
    - fixtures/vi/fixture.elf
    - tools/build_vi.py
  modified:
    - tools/video_reference.py
    - tests/video_api.c
    - CMakeLists.txt

key-decisions:
  - "The guest keeps every base-register half and the frame buffer choice as compile-time constants with explicit branches (no table in read-only data), so the linker script can assert .input is exactly the 128-byte palette and the compiled forms stay inside the implemented set"
  - "tools/build_vi.py --check treats generated outputs as optional ('equal when present', partial presence is an error) while prepare() mirrors build_surface (enrolled build must have them); the plan's verify order runs --check before the CMake build"
  - "admission.json binds source, recipe and oracle digests, the probe record and gate rule, the implemented-set source digest, the producer identity, the rights text and the product record; the tool script itself is not bound (PRODUCT_SHA is pinned in the tool)"
  - "The oracle carries its own timing anchors and register values; tools/video_reference.py cross-checks them against the NTSC closed forms and the project geometry rule instead of copying them (the base halves of both buffers decode to 0x00100000 and 0x01000000 with the bottom one row above)"

patterns-established:
  - "A mutation spot-check harness on rsync copies must anchor its excludes (/build*), because an unanchored build* also removes tools/build_*.py and the failure looks like a detection; a build error is never a detection"

requirements-completed: [GUEST-01, GUEST-02, PKG-02]

coverage:
  - id: D1
    description: "GUEST-01: an original freestanding C guest compiled once by the pinned producer emits only implemented forms (or, lwzux, lhz, sth, sync, eieio, dcbf; 4 semantic, 7 total) with no FPU, undefined symbol, unclassified or time-base word; the product is admitted with its probe record, gate rule, oracle digest and rights text"
    requirement: "GUEST-01"
    verification:
      - kind: other
        ref: "python3 tools/build_vi.py --build-dir build --probe --archive <cached archive> (VI_PROBE_PASS) and the independent re-check of build/vi-probe.json against fixtures/vi-probe/probe-report.json; python3 tools/build_vi.py --build-dir build --check (VI_PROOF_PASS, guest_producer_invocations 0); --self-test (VI_SELFTEST_PASS cases=20)"
        status: pass
    human_judgment: false
  - id: D2
    description: "GUEST-02: all 2,457,600 latched bytes of the eight fields equal the literal band specification; serials 1 to 8 are contiguous with parity (s-1) mod 2 and latch tick 8,108,100 x s; the nine FNV-1a-64 digests equal the tagged reference digests; the mailbox reads 4, 0, 0, 1, 1, 1, 0, 0 and the guest idles at retired 21,621,622 (bound 22,000,000)"
    requirement: "GUEST-02"
    verification:
      - kind: integration
        ref: "./build/video_api case video_guest_oracle (2,470,059 checks), normal and ASan/UBSan; python3 -I tools/video_reference.py --check tests/video_api.c (VID_REF_PASS vectors=83 tags=217)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Split invariance: per-latch hashes of the guest and four hand programs are identical under budgets 1, 17, 4096 and the mix 1, 17, 4096, 3, 4095, with the guest's bytes equal to the oracle digests"
    requirement: "PKG-02"
    verification:
      - kind: integration
        ref: "./build/video_api case video_split_invariance (116,023,567 checks); spot-check mutant G7 (slice-to-deadline removed) detected by it"
        status: pass
    human_judgment: false
  - id: D4
    description: "Failing controls: a flip between the two fields of a pair is rejected by the untorn comparison (pairs flipped between frames pass); serial 3 against frame 1 mismatches at offset 0 (18 vs 16); byte 76,800 planted to 81 mismatches there (80 vs 81); the three modes print one exact stderr marker, nothing on stdout, and exit 42"
    requirement: "GUEST-02"
    verification:
      - kind: integration
        ref: "./build/video_api case video_controls (18,520 checks); ./build/video_api --wrong-result, --wrong-buffer, --wrong-byte (exit 42, exact markers, empty stdout)"
        status: pass
    human_judgment: false
  - id: D5
    description: "The explicit isolated replay with the pinned producer reproduces fixtures/vi/fixture.elf byte for byte, and both canonical lanes pass at the plan boundary with normalized reports equal to the baseline and zero guest-producer invocations"
    requirement: "PKG-02"
    verification:
      - kind: other
        ref: "python3 tools/build_vi.py --build-dir build --rebuild --archive <cached archive> (VI_REBUILD_PROOF_PASS); python3 tools/check.py --build-dir build; python3 tools/check.py --build-dir build-sanitizers --sanitizers; normalized-report comparison; ./build-sanitizers/video_api"
        status: pass
    human_judgment: false

# Metrics
duration: 22min
completed: 2026-11-25
status: complete
---

# Phase 15 Plan 03: Original compiled VI guest, literal oracle and byte-exact field proof Summary

**An original freestanding C guest double-buffers four frames between XFB A and XFB B (above 16 MiB, page-offset path) driven by DI0 and DPV polling; the pinned compile emits only the seven already-implemented forms (4 semantic, 7 total, zero re-probes needed), the guest is admitted behind a literal oracle committed before admission, and all 2,457,600 latched bytes of its eight fields equal that oracle, with split invariance across four call schedules, failing controls with exact markers and a byte-identical pinned replay.**

## Performance

- **Duration:** 22 min (about 1,300 s wall clock)
- **Started:** 2026-11-25T15:14:22Z
- **Completed:** 2026-11-25T15:36Z (last production commit 15:31; metadata commits follow)
- **Tasks:** 3 of 3 (Task 1 is a tracer)
- **Files:** 8 new tracked files (seven under `fixtures/vi/`, `tools/build_vi.py`) and 3 modified (`tools/video_reference.py`, `tests/video_api.c`, `CMakeLists.txt`); `src/`, `tools/check.py` and every frozen tool unchanged

## Accomplishments

- **Probe and gate (Task 1, tracer):** the final source compiled once with the pinned producer to 237 text words. New forms: `or` x26 (`31/444.rc0`), `lwzux` x1 (`31/55.rc0`), `lhz` x3 (`40`), `sth` x9 (`44`) plus the barriers `sync` x4, `eieio` x1, `dcbf` x1; everything else is an existing form (`addi addis b bc bclr bl cmpi cmpli lwz mflr mtlr mtctr ori rlwinm stw stwu`). That is 4 semantic and 7 total against the cut of 10 and 12, every new form inside the twelve recorded in `fixtures/vi-probe/probe-report.json`, no FPU, undefined symbol, unclassified or time-base word, linked and loader compatible. The first probe passed, so the constrain-then-stop loop ran **zero** constrained re-probes and `15-GATE-DECISION.md` was never needed. The independent re-check of `build/vi-probe.json` agrees. (The research's indicative LLVM 21 count was `sth` x21; the pinned Clang 22.1.8 emits 9.)
- **Oracle first, then admission (Task 2):** `fixtures/vi/oracle.json` (640 x 240, four 60-row bands, Y/Cb/Cr progressions, the 32 palette words, the serial rule, the A/B base halves, mailbox words, timing anchors) is commit `530db92`, alone. `tools/build_vi.py --admit` then wrote `fixture.elf` and `admission.json` (`9a414b2`, a descendant). `--check` recomputes every digest, re-analyses the product's text words through the frozen probe rule, checks the five PT_LOAD segments and the palette bytes against the oracle, and compares generated outputs when present; `--self-test` refuses 20 planted drifts.
- **Reference (Task 2 and 3):** `tools/video_reference.py` re-derives the 32 palette words from the band formula (and requires them equal to the oracle literals), builds the eight 307,200-byte fields row by row, and takes FNV-1a-64 per field and over the 2,457,600-byte concatenation with the standard basis and prime. It also decodes the oracle's base-register halves of both buffers through its own geometry rule (A at 0x00100000, B at 0x01000000 with the flag, the bottom one row above) and derives the control numbers. 45 new tags: 217 tags, 83 vectors; its self-test now has 8 mutation cases (three of them flip guest literals) and 25 known answers (FNV-1a-64 of the empty input, "a" and "foobar").
- **Byte-exact fields (Task 3):** `video_guest_oracle` runs the admitted product through `gc_create_homebrew_ex`; serials 1 to 8 are contiguous, parity `(s-1) mod 2`, latch tick `8,108,100 x s`, each latch call crosses the closed-form boundary, every byte equals the band formula, the digests equal the tagged ones, and the guest idles at retired 21,621,622 (the last wrap at 21,621,600) with the mailbox `4, 0, 0, 1, 1, 1, 0, 0`.
- **Split invariance and controls (Task 3):** `video_split_invariance` (guest, tracer, late-write, live-flip and one-half-line programs, four schedules) and `video_controls` (tearing, wrong buffer, wrong byte, wrong result) pass; the three modes print exactly `EXPECTED_VIDEO_WRONG_RESULT observed=307200 expected=307201`, `EXPECTED_VIDEO_WRONG_BUFFER serial=3 offset=0 observed=18 expected=16` and `EXPECTED_VIDEO_WRONG_BYTE serial=1 offset=76800 observed=80 expected=81`, each with empty stdout and exit 42.
- **Replay:** `tools/build_vi.py --rebuild` with the cached verified archive reproduced `fixtures/vi/fixture.elf` byte for byte in an isolated compile (13.2 s; receipt `build/vi-rebuild-proof.json`).

## Admitted product and derived digests

- Product: `fixtures/vi/fixture.elf`, **2,128 bytes**, SHA-256 `9ba84ed82410217629c6e373bffc56f66d301d764b049f8b7ec0e9339f930bfe` (identical across the three probe compiles, the admission compile and the replay). Segments: text 948 bytes at 0x80003100; `.input` 128 bytes at 0x80004000; `.mailbox` 32 bytes at 0x80008000, `.xfb_a` 614,400 bytes at 0x80100000 and `.xfb_b` 614,400 bytes at 0x81000000, all three loader-cleared. 15-05's consumer pins the 2,128-byte size.
- Derived FNV-1a-64 (standard basis `0xcbf29ce484222325`, prime `0x100000001b3`), all **matching the research cross-check values** (the cross-check was done in this session; the tool does not embed them): s1 `9237cfc6a72fe325`, s2 `f2822221ec490325`, s3 `f5919c25e1556325`, s4 `db2d77bccfd6c325`, s5 `4d0c804655b46325`, s6 `f7179619ea9d8325`, s7 `76c21722bc73e325`, s8 `282f93b8524b4325`, total `83d3f1f296c72325`.

## Tool dependencies

- `tools/build_vi.py` imports `tools/build_surface.py` (the pinned `FLAGS` by file-name substitution, `TOOLCHAIN`, `ARCHIVE_SHA`, `COMPILER_SHA`, `ROOT`: one source of the producer pins) and `tools/probe_vi.py` (`analyze`, `parse_elf`, `loader_compatible`, `make_report`, `canonical`, `CUT_SEMANTIC_MAX`, `CUT_TOTAL_MAX`, `object_argv`, `first_error_line`, `private_directories`, `build_elf` in the self-test: the gate must use the frozen Phase 13 counting rule, and a copy would fork it). Both are in-repo, stdlib-only and untouched. Importing `probe_vi` loads `tools/producer.py` as a module (its own import) but no `producer` function is called; `producer.py verify` was run only as the separate command.
- Copied locally: `sha`, `require`, `strict`, `equal`, `read`, a bounded `run_tool`, the authenticated extraction and compile routine (modeled on `build_surface.rebuild`, with an allowlist environment), and `header`, `generation`, `enrolled`, `prepare`.
- `tools/video_reference.py` still imports only `tools/time_reference.py` (read-only, for the NTSC anchors and register layouts) plus the standard library (`json` added); it reads `fixtures/vi/oracle.json` and `fixtures/vi/start.s` by path, shares no code with `src/`, and has no `os`, `subprocess` or `ctypes` import (re-checked with an AST listing).

## Task Commits

1. **Task 1: Guest source, startup, linker script, recipe and the pinned probe with the gate (tracer)** - `da37d7c` (feat)
2. **Task 2a: Literal band specification, alone, before admission** - `530db92` (test)
3. **Task 2b: Admission, offline check and self-test, build generation, field digests** - `9a414b2` (feat)
4. **Fix of Task 2b: generation needs no compile command inventory** - `81f5517` (fix)
5. **Task 3: Byte-exact fields, split invariance, failing controls and the guest tags** - `45921be` (test)

**Plan metadata:** recorded in the docs commits that follow this file (SUMMARY, then STATE and ROADMAP).

## Files Created/Modified

- `fixtures/vi/vi_guest.c`, `start.s`, `link.ld`, `recipe.json` - original source, startup, linker script with address and size assertions (including B's end inside the 24 MiB RAM) and the pinned recipe
- `fixtures/vi/oracle.json`, `admission.json`, `fixture.elf` - the literal specification, the admission record and the admitted product
- `tools/build_vi.py` - probe, admission, replay and offline verification (markers `VI_PROBE_PASS`, `VI_PROBE_OVER_GATE`, `VI_ADMIT_PASS`, `VI_PROOF_PASS`, `VI_SELFTEST_PASS`, `VI_REBUILD_PROOF_PASS`, `VI_PROOF_FAIL`)
- `tools/video_reference.py` - `field_digests`, `guest_idle` and `derive_guest`
- `tests/video_api.c` - the three cases, the control modes, the tear program and the shared hand-program helpers
- `CMakeLists.txt` - `generated/vi.elf` and `generated/vi_fixture.h` through `tools/build_vi.py --generate` (zero producer invocations); `video_api` depends on the header and still is not registered with CTest

## Decisions Made

See `key-decisions` above. The ones later plans must know: `--check` leaves generated outputs optional but `prepare()` and `generation()` are strict, `PRODUCT_SHA` is pinned in the tool, and the oracle's timing anchors are cross-checked by the reference rather than trusted.

## Deviations from Plan

**1. [Rule 3 - plan-internal conflict] The Task 1 content guard forbids the word `libogc` anywhere in the guest and the tool**
- **Found during:** Task 1 verification
- **Issue:** the guard `! grep -Ei 'libogc|...' fixtures/vi/* tools/build_vi.py` also matches a statement that the project uses no such library, and both the guest header comment and the plan's own RIGHTS wording ("no SDK/CRT/libogc") contained it
- **Fix:** reworded to "no SDK, CRT or third-party homebrew library" in the guest comment and in `RIGHTS['startup_linker']`; the guard itself is unchanged and passes. The source change after the first probe was comment-only; the final source was re-probed (same product digest)
- **Files modified:** `fixtures/vi/vi_guest.c`, `tools/build_vi.py`
- **Commit:** `da37d7c` (before the first commit)

**2. [Rule 1 - Bug] `--generate` failed in a build configured without exported compile commands**
- **Found during:** Task 3, while building scratch copies for spot-check mutants (the canonical `build/` exports them, so no lane showed it)
- **Issue:** `tools/build_vi.py --generate`, the CMake custom command, read the compile command inventory to report enrollment, so an ordinary developer build failed with "vi compile command inventory missing"; `build_surface.py` reads the inventory only for `--check`
- **Fix:** only `--check` reads it; the offline operation is a function (`offline`) and two new self-test cases pin both behaviors (self-test 18 to 20 cases)
- **Files modified:** `tools/build_vi.py`
- **Verification:** scratch build without compile commands generates the exact bytes; `--check`, `--self-test`, both canonical lanes
- **Commit:** `81f5517`

**3. [Rule 1 - Bug, test authoring] Two tag mistakes fixed before commit**
- **Found during:** Task 3 reference check
- **Issue:** the tearing control reused the id `vid_flip_required` (a duplicated tag) and one tag comment carried prose after the id, so the reference reported a mismatch and a missing tag
- **Fix:** the literal moved into one macro (`SMALL_REQUIRED`) used by both the live-flip case and the tear program, and the comment was shortened to the bare tag
- **Files modified:** `tests/video_api.c`
- **Commit:** `45921be`

**Points of interpretation (not deviations):** `--check` tolerates absent generated outputs (the plan says "equal when present"; the plan's own verify runs it before the CMake build); the late-write, live-flip and half-line programs of `video_latch_timing` became shared helpers (check count unchanged at 720,243); `--self-test` reports 20 cases against the required 7; the Task 1 probe compiled three times (initial, the verify run, the re-probe after the comment rewording), plus one admission compile and one replay.

**Total deviations:** 3 auto-fixed (1 plan-internal conflict, 2 bugs). **Impact:** none on the evidence; no 15-01 or 15-02 code changed.

## Issues Encountered

- Spot-check mutants first all "detected" because the harness rsync excluded `build*` unanchored and so dropped `tools/build_vi.py`; the missing binary was a harness fault, not a detection. After anchoring the excludes, five mutants of the latch code (lost POFF shift, swapped parity base, stale bytes, one row short, serial minus one) failed `video_guest_oracle` and the slice-to-deadline removal failed `video_split_invariance`. The `latch_tick`-at-query variant is the documented 15-02 equivalent and was not re-run. These spot checks are local scratch evidence (not retained in the repository).
- The sanitizer `video_api` run takes about 5.2 to 5.6 s and the normal run about 1.3 to 1.7 s on a host with load average 12 to 14; `video_split_invariance` (116 million checks, dominated by the one-instruction budget) is most of it.

## Known Stubs

None. No hardcoded empty values, placeholder text or unwired data in the files changed by this plan. No entry was added to `.planning/WINDOWS.md` (no stub, skipped test or unrun verify).

## Threat Flags

None beyond the plan's register. T-15-11 (producer archive): `producer.py verify` ran before use and `compile_guest` re-checks the archive size, SHA-256, compiler SHA-256 and `zig version` in an isolated allowlist environment. T-15-12 (admission drift): `--check` recomputes every digest and the 20 self-test cases refuse changed source, startup, linker, oracle, recipe, product, admission keys, an unset pin, a generated header and a generated product. T-15-13 (over-cut forms): the gate plus its independent re-check, the offline re-analysis in `--check`, and four synthetic refusals (a form outside the set, an FPU word, a time-base word, an unclassified word) and two over-count refusals. T-15-14 (expected bytes from emulator output): the oracle commit is a strict ancestor of the product commit, which precedes the first guest case commit (all three verified by `git merge-base`); digests are re-derived by the reference; the controls fail as designed. T-15-15 (unbounded waits): 4,000,000-iteration bounded poll with a mailbox timeout flag, and the 22,000,000 retired bound is asserted.

## User Setup Required

The pinned producer archive had to be present in the local producer cache (it was, and `tools/producer.py verify` passed offline before every compile session); it is never committed and never a gate dependency. No other external configuration.

## Next Phase Readiness

- Ready for 15-04 (allocation inventory, fuzz seam and mutants): `video_api` has eleven cases, the hand-program helpers (`late_write_words`, `flip_words`, `half_line_words`, `tear_words`, `build_data`, `delayed_words`) and `log_run` for per-latch hashing are reusable; `tools/check.py` is still untouched and `video_api` is not registered with CTest.
- Facts for 15-05: the consumer should pin the product size **2,128** and expect `fields=8 frames=4 bytes=2457600 fnv1a64=83d3f1f296c72325`; the retained digests above are the per-field and total values; `tools/check.py` needs `build_vi.PRODUCT_SHA`, `build_vi.prepare(build)` before configure, `build_vi.generation(build)` after the build, and a `--check` that tolerates missing generated outputs only outside an enrolled build; `tools/video_reference.py --self-test` now prints `VID_REF_SELFTEST_PASS cases=8 known_answers=25` and `--check` prints `VID_REF_PASS vectors=83 tags=217`; the failing-control markers are exact (see above).
- Facts for CTest enrollment: `video_api` runs 1.3 to 1.7 s normal and 5.2 to 5.6 s under ASan/UBSan on this loaded host, so the planned `TIMEOUT 40` (about 7 times the sanitizer figure) has margin.
- The guest completes (idle loop) at retired 21,621,622 and its mailbox reads 4, 0, 0, 1, 1, 1, 0, 0; serial 8 latches at 21,621,600. Compiler-dependent offsets after each wrap are not pinned anywhere.
- The latch, the register rules and the API remain project-defined and hardware-unverified; nothing here is a hardware, GX or timing-accuracy claim. No blockers.

## Self-Check: PASSED

The seven `fixtures/vi` files, `tools/build_vi.py`, `tools/video_reference.py`, `tests/video_api.c` and `CMakeLists.txt` exist; commits `da37d7c`, `530db92`, `9a414b2`, `81f5517` and `45921be` are ancestors of HEAD; `git rev-list --count` from the plan base gives 5; `video_api` passes the eleven named cases normal and ASan/UBSan; `--check`, `--self-test` (20 cases), the reference `--check` and `--self-test` pass; the oracle-before-product-before-guest-case ancestry holds; the pinned replay is byte-identical; both canonical lanes passed and their normalized reports equal the baseline with zero guest-producer invocations.

---
*Phase: 15-xfb-scanout-frame-api-and-installed-vi-proof*
*Completed: 2026-11-25*
