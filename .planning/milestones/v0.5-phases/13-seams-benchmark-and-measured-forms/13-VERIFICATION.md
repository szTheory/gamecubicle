---
phase: 13-seams-benchmark-and-measured-forms
verified: 2026-11-25T17:53:00Z
status: passed
score: 11/11 must-haves verified
covered_files:
  - ".planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-01-PLAN.md"
  - ".planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-01-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-02-PLAN.md"
  - ".planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-02-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-03-PLAN.md"
  - ".planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-03-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-04-PLAN.md"
  - ".planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-04-SUMMARY.md"
  - ".planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-05-PLAN.md"
  - ".planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-05-SUMMARY.md"
  - "CMakeLists.txt"
  - "docs/homebrew-profile.md"
  - "docs/qualification.md"
  - "fixtures/original-sum.json"
  - "fixtures/vi-probe/link.ld"
  - "fixtures/vi-probe/probe-report.json"
  - "fixtures/vi-probe/probe.elf"
  - "fixtures/vi-probe/start.s"
  - "fixtures/vi-probe/vi_guest.c"
  - "src/machine.c"
  - "tests/forms_api.c"
  - "tools/bench.py"
  - "tools/bench_advance.c"
  - "tools/check.py"
  - "tools/forms_reference.py"
  - "tools/package_check.py"
  - "tools/probe_vi.py"
  - "tools/producer.py"
covered_digest: v4:sha256:d77f48d90951b890e1e3282e70d23c121e5e2ee78ac41307f7422946a6275aef
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: passed
  previous_score: 11/11
  gaps_closed: []
  gaps_remaining: []
  regressions: []
---

# Phase 13: Seams, benchmark and measured forms Verification Report

**Phase Goal:** The interpreter has memory/profile seams that change no existing behavior, the baseline cost is known, and every compiled instruction form the real VI guest needs is measured and independently verified, or the scanout cut is triggered honestly.
**Verified:** 2026-11-25T17:53:00Z (re-attested at HEAD `25b8136`; the evidence below dates from the full regeneration at 2026-11-25T17:27:22Z, see the re-attestation note)
**Status:** passed
**Re-verification:** Yes - regeneration at HEAD (`4e217fb`). The previous report (2026-11-24, `passed` 11/11, no gaps) went stale because later phases 14 and 15 legitimately changed files it covered: `src/machine.c`, `CMakeLists.txt`, `tools/check.py`, `tools/package_check.py`, `docs/homebrew-profile.md`, `docs/qualification.md`, `fixtures/original-sum.json`, and (comment only) `tests/forms_api.c` and `tools/forms_reference.py`. There were no gaps to close. I judged every Phase 13 must-have again on current evidence.

## Re-attestation at HEAD (documentation/comment-only audit cleanup)

Re-attested 2026-11-25T17:53:00Z at HEAD `25b8136`. The regeneration above was written against `2176888`. A snapshot of `2176888` re-fingerprinted with this report's own covered-file list reproduces the digest this report carried before this note (`v4:sha256:befb0fb9...`), so the delta for covered files is exactly `git diff 2176888 HEAD`. Five commits (`7775b00 9700a4c 68c27f6 6a01304 25b8136`) touched four covered files; verdict, score (11/11) and every truth are unchanged.

| Covered file | Change since `2176888` | Effect on Phase 13 must-haves |
|--------------|------------------------|-------------------------------|
| `CMakeLists.txt` | three entries added to the `DEPENDS` of the `build_vi.py --generate` command (`tools/probe_vi.py`, `tools/build_surface.py`, `fixtures/vi-probe/probe-report.json`; all exist) | Build graph only. No `add_test`, sanitizer or enrollment line touched; `forms_api` enrollment (truth 10) intact |
| `docs/homebrew-profile.md` | allocation-case count "four" to "eight" and "three per constructor" to three flat / four `homebrew-vi-1`; the "Phase 13 gate decision / success criterion 4" sentence restated self-contained and pointing at `fixtures/vi-probe/probe-report.json` | Wording and counts made true (`ALLOCATION_REQUIRED` has 8 names; `tests/allocation_api.c` uses `attempts = pi ? 4u : 3u`). All twelve Implement-list mnemonics still present (truth 11). The SC4 time-base exception is unchanged and still recorded in `13-GATE-DECISION.md`, which this cleanup did not touch |
| `docs/qualification.md` | "exactly two new symbols" to four against v0.4 | `nm -gU build/libgamecubicle.a` = 20 symbols, 0 `gc_test_`; the header functions added since `gsd/v0.4` are exactly `gc_create_homebrew_ex`, `gc_read_guest_time`, `gc_query_video`, `gc_read_video` |
| `tools/probe_vi.py` | module docstring rewording only (+1 line) | AST of the file equals the `2176888` AST once docstrings are dropped, so no executable change. Re-run at HEAD: `--check` `PROBE_CHECK_PASS` (within-cut, 9 semantic / 12 total, 0 producer invocations, report sha `2cae72ac...`), `--self-test` `cases=13`, and the real replay `--rebuild --archive <cache>` `PROBE_REBUILD_PASS` (2 producer invocations, same sha, `undefined_symbols: []`; tree clean afterwards) |

Also re-run at HEAD: `ctest --test-dir build` 11/11; `forms_reference.py --check tests/forms_api.c` `FORMS_REF_PASS vectors=224 tags=651` (file unchanged). Both canonical lane receipts (`build/check-report.json` 12:47:10, `build-sanitizers/check-report.json` 12:47:37) post-date the last covered-file edit (12:46:42) and read `status: passed`, `forms_cases` 12, `allocation_cases` 8, `guest_producer_invocations` 0; I read them and did not re-run `check.py`. Superseded by this note: the "Lane receipts for HEAD source" row below (point-in-time, `7fb80f3`), and the "unchanged since Phase 13 close" wording for `tools/probe_vi.py`, which is now "docstring-only change". Debt-marker and private-path scans over the four changed files are clean. No must-have regressed.

Stance: assume the goal was missed until the tree and re-executed commands say otherwise. Nothing below rests on SUMMARY.md prose.

## Regeneration scope: point-in-time evidence versus current evidence

Phase 13's behavior-preservation claims (SC1, truth 1) were originally proven by point-in-time comparisons: a pre-seam baseline build (`build-phase13-baseline/`, BASE_REV `07aea5f`), a base-vs-seam differential of 1,012,416 output lines, and normalized receipt equality. Those measurements are **historical evidence retained in the phase artifacts** (13-01/13-05 SUMMARY, 13-VALIDATION, 13-BENCHMARK, and the ignored local baseline directory). I did not re-run the differential and do not re-claim it as fresh. The same claims are now **continuously checked by the unchanged-golden canonical lanes**: since `2e944d0` (before Phase 13) no existing test source, golden or fixture has been edited (below), so a behavior change in the seam would fail the same assertions every later phase has run. I verified that successor evidence instead.

Executed or read in this pass:

| Check | Command or source | Result |
|-------|-------------------|--------|
| Lane receipts for HEAD source | `build/check-report.json` (12:18:26) and `build-sanitizers/check-report.json` (12:18:48), from `python3 tools/check.py --build-dir build` and `... --build-dir build-sanitizers --sanitizers` | both `status: passed`, `sanitizers` false/true, `forms_cases` 12. Last code commit `7fb80f3` is 12:14:22 and `git diff --stat 7fb80f3 HEAD -- src tests tools include CMakeLists.txt fixtures docs cmake consumer` is empty, so the receipts describe HEAD source. I did not re-run `check.py` itself (the orchestrator ran it minutes ago); I read the receipts. |
| Normal-lane CTest, run by me | `ctest --test-dir build` | 11/11 pass (9 at phase 13 close; `time_mmio_api` and `video_api` added by Phases 14 and 15) |
| Existing tests and goldens unchanged since pre-phase 13 | `git diff --stat 2e944d0 HEAD -- tests/native_api.c tests/homebrew_api.c tests/surface_api.c tests/compiled_api.c tests/homebrew_support.h fixtures/original-dol-golden.json fixtures/original-dol.json fixtures/original-dol.s fixtures/surface fixtures/compiled` | empty. `tests/allocation_api.c` grew additively (321 lines; the only removed line is a registration-table line re-flowed to add cases) |
| Receipts versus the pre-seam baseline | script over `build-phase13-baseline/check-report*.json` and the two current receipts | `campaign`, `native_cases`, `homebrew_cases`, `surface_cases`, `compiled_cases`, `*_control_cases`, `surface_product_sha256`, `compiled_product_sha256`, `status`, `sanitizers` (matching lane) all EQUAL in both lanes. Only differences: `allocation_cases` 4 to 8 (Phase 14/15 third-profile cases), and in the normal lane `package` (`header_sha256` and `evidence` list: every baseline item retained, 10 `*_vi*` items added; `fixture_sha256`: every baseline digest retained and equal, `vi.elf` added) |
| Probe offline replay | `python3 -I tools/probe_vi.py --check` | `PROBE_CHECK_PASS`, within-cut, 9 semantic / 12 total, 0 producer invocations, report sha `2cae72ac...` |
| Probe real replay | `python3 -I tools/probe_vi.py --rebuild --archive ~/.cache/gamecubicle-producer/zig-0.17.1/zig-aarch64-macos-0.17.1.tar.xz` | `PROBE_REBUILD_PASS`, 2 real producer invocations, same report sha, `undefined_symbols: []`; repo tree untouched |
| Producer admission | `producer.py verify --archive <cache>`; `producer.py --self-test` | `PRODUCER_VERIFY_PASS` (size 54001240, sha256 `75f1bc7a...`, key id `863aad8d55e700d9`); `PRODUCER_SELFTEST_PASS cases=42` |
| Other controls | `probe_vi.py --self-test`; `bench.py --self-test`; `forms_reference.py --self-test` | `cases=13`; `cases=6`; `cases=4 known_answers=13` |
| Independent forms derivation | `python3 -I tools/forms_reference.py --check tests/forms_api.c` | `FORMS_REF_PASS vectors=224 tags=651` (unchanged from phase close) |
| forms_api and wrong-result control | `ctest -R '^forms_api$'`; `./build/forms_api`; `./build/forms_api --wrong-result` | pass; the 12 named cases `forms_byte_half_loads` ... `forms_time_base_refused` all run (checks 560 to 798248); exit 42 |
| Mutation sample, scratch copies | my own script on copies of current `src/machine.c` (repo untouched), compiled against `tests/forms_api.c` | 23 of 23 mutants killed (subf operand order, or destination slot, andi. GT/EQ swap and ungated, cmpl signed compare and crfD/L unmasked, lwzux RA=0 and RA=RD, stbx byte and RA=0 base, sth endianness, lhz sign extension and unsigned displacement and destination-written-before-fault, byte-store bound off by one (killed by crash), dcbf never faulting, sync stray bit, eieio ungated, stb/sth ungated, subf OE, time base accepted on flat, halfword alignment dropped, word-fast-path alignment dropped) |
| Benchmark | `python3 -I tools/bench.py --tree . --rounds 1` | table with `A surface` and `A store_loop`, 9 samples, min/median ns and ns/instr, `CLOCK_MONOTONIC_RAW`; no tracked file changed |
| Own ELF decode | stdlib script, does not import `probe_vi.py` | 105 executable words, entry `0x80003100`, no primary opcode 4 or 48-63, opcode-31 XOs `{32,40,55,86,215,339x2,444,467,598,854}`, time-base words `0x7c0c42a6`, `0x7fcc42a6` |
| Fixture digests versus gate | `shasum -a 256`; `git diff --stat b7c22d1 HEAD -- fixtures/vi-probe` | report `2cae72ac...`, ELF `42cbb4f2...`, source `142ba33e...` equal the gate frontmatter; `fixtures/vi-probe` unchanged since Phase 13 close |
| Debt markers | `grep -E '\b(TBD\|FIXME\|XXX)\b'` and TODO/HACK over every covered implementation file | none |

## Goal Achievement

### Observable Truths

| #  | Truth | Status | Evidence |
|----|-------|--------|----------|
| 1  | SC1: v0.1-v0.4 native, sanitizer and installed/relocated evidence passes byte-identical after the refactor, with no public header, capability or golden change | VERIFIED | Phase 13 span: `git diff --stat 2e944d0 b7c22d1 -- include/` is empty (re-run this pass); the only golden-adjacent change in the span was the one-line `fixtures/original-sum.json` `source_sha256`. Historical measurements (base-vs-seam differential, normalized receipts vs `07aea5f`) are retained in the phase artifacts. **Current successor evidence:** both canonical lanes pass at HEAD (receipts above), every pre-existing test source and golden is byte-unchanged since `2e944d0`, and the legacy receipt keys are EQUAL to the pre-seam baseline in both lanes (differences additive only, listed above). Capabilities 7 and 1543 are still asserted by the unchanged `native_api.c:258` and `homebrew_api.c:31`, which pass. The public header was later changed **additively by Phases 14 and 15** (third profile id, `GC_CAP_GUEST_TIME` 2048, `GC_CAP_MMIO` 4096, `GC_BUFFER_TOO_SMALL` 6, `GC_NO_FRAME` 7, video types): existing enumerator values and the 7/1543 values are unchanged, and that change belongs to those phases, not to Phase 13's claim. `fixtures/original-sum.json` differs from `2e944d0` only in `source_sha256`, which equals `shasum -a 256 tools/check.py` (`e6d6f6c3...`). |
| 2  | SC2: a local manual benchmark reports min/median guest-execution time separate from reset on the admitted surface fixture, in no CI gate | VERIFIED | `tools/bench_advance.c` read: `gc_reset` precedes `now_ns(&start)` (lines 80-83, 96-102), only `gc_advance` is timed, `MIN_SAMPLES 9`, drift exit 3. Ran `bench.py --tree . --rounds 1` and `--self-test` (6 cases) this pass. `grep -rniE bench CMakeLists.txt tools/check.py tools/package_check.py tests .github`: no match. `tools/bench.py` and `bench_advance.c` are unchanged since Phase 13 close (`git diff --stat b7c22d1 HEAD`). The dated 2026-11-23 A/B table in `13-BENCHMARK.md` is a historical local baseline (not a speed or hardware claim); later phases re-used the tool for their own A/B records. |
| 3  | SC3: pinned producer reacquired through hash/signature-checked admission, compiles the real VI guest source, and a recorded probe lists forms, helper calls and volatile-MMIO output before any new form is implemented | VERIFIED | Re-executed this pass: `producer.py verify` on the cached archive passes, `probe_vi.py --rebuild` runs the pinned compiler twice and reproduces the committed report sha `2cae72ac...` with a linked ELF and no undefined symbols, `--check` regenerates offline with 0 producer invocations, self-tests pass (42 and 13). My independent ELF decode matches the report's form set. Ordering is historical git fact: probe tool `bef3d39`, probe commit `a9f1579`, first form commit `6b062f4`; `git log` for `fixtures/vi-probe` shows no change after Phase 13. No archive, signature or toolchain file is tracked. |
| 4  | SC4: each form the probe shows is required passes independent hand-word vectors (operands, aliasing, address edges) and unsupported variants fault preserving faulting-instruction state | VERIFIED (12 of 12 Implement-list forms; time-base semantics delivered by Phase 14, see Deferred Items) | `forms_api` passes with all 12 named cases; `forms_reference.py --check` re-derives 224 vectors / 651 tags independently; wrong-result control exits 42; the 23-mutant sample on the **current** `machine.c` is fully killed, including fault-before-commit (`lhz fault writes dest first`), update-after-access, RA=0 base and refusal-gating mutants. Source read: each new `step()` case (`andi.` 28, `stbx`, `lwzux`, `subf`, `or`, `cmpl`, barriers, `dcbf`, `stb`/`sth` 38/44, `lhz` 40) is gated on `family`, validates before writing a destination, and refuses reserved bits. No form beyond the Implement line exists in `step()` for the flat profiles. The four time-base encodings are still refused on the synthetic and flat homebrew profiles (`forms_time_base_refused` passes; the "time base accepted on flat" mutant is killed). |
| 5  | SC5: a recorded gate decision states within-cut / constrained / scanout-moved | VERIFIED | `13-GATE-DECISION.md` (changed only by `3e4b341` and `bffd8a3`, both in Phase 13): line-anchored markers appear once each (`**Outcome:** within-cut`, `**Deciding variant:**`, `**Margin:** semantic=1 total=0`, `**Time-base readings:**`, `**Implement:**`) plus one each of `## Exceptions to SC4`, `## Deciding choices`, `## Outcome rationale` (other grep hits are backticked prose references). Frontmatter digests equal fresh `shasum`: report `2cae72ac...`, ELF `42cbb4f2...`, source `142ba33e...`. Verdict re-derived by `probe_vi.py --check` and `--rebuild`. **Successor evidence that the verdict was honest and sufficient:** Phase 15's admitted compiled guest (`fixtures/vi/admission.json`) records `implemented_forms` bound to this very report digest `2cae72ac...`, its own pinned probe is within-cut with 7 new forms (all inside the Implement set), `fpu_opcodes: []`, `undefined_symbols: []`, and `video_api` runs that guest to byte-exact frames. The zero total margin remains disclosed in the gate document. |
| 6  | 13-01 structure: guest data accesses go through `mem_read32/mem_write32` fast path plus separate non-inlined slow path; one profile-family predicate; instruction fetch and `gc_read_memory` stay direct | VERIFIED | `src/machine.c` read: `mem_read32/16`, `mem_write32/16/8`, `mem_probe` each test the mapped RAM window first and otherwise call a `GC_NOINLINE` `*_slow` function (lines 150-249); the comment at lines 144-149 states fetch and `gc_read_memory` do not use them, and `gc_advance` fetches with its own `mapped()` test and `fetch_slow` (lines 636-641), `gc_read_memory` at line 720. `grep -c GC_PROFILE_HOMEBREW src/machine.c` = 1 (the constructor `create_homebrew(GC_PROFILE_HOMEBREW,...)`, line 363); `homebrew_family()` (line 92) is `profile != GC_PROFILE_SYNTHETIC`, identical to its Phase 13 definition (`git show b7c22d1:src/machine.c`). Phase 14 made the slow paths additive for the windowed profile (`m->windows` gate; flat profiles return fault exactly as the Phase 13 stubs did, pinned by the unchanged `memory_fault_edges` tests). |
| 7  | 13-02: producer admission is fail-closed (size, SHA-256, BLAKE2b-512 primary + global Ed25519, key id, signed filename, verify-then-extract from one buffer) with a per-case-marker self-test that fails when any marker differs | VERIFIED | `producer.py --self-test` `PRODUCER_SELFTEST_PASS cases=42` with distinct `PRODUCER_FAIL:` markers; `producer.py verify` on the real cached archive passes (identity values above). `tools/producer.py` unchanged since Phase 13 close. |
| 8  | 13-03: deciding source is original, freestanding and unadmitted; helper-symbol failure is a report not an abort; initial probe committed before any constraint | VERIFIED | `fixtures/vi-probe/vi_guest.c` unchanged since Phase 13 close, digest equals the gate; registers and bits remain explicitly `PLACEHOLDER` (5 markers, self-declared, unadmitted); `elf_linked: true`; the `elf_linked: false` branch is exercised by `probe_vi.py --self-test` (13 cases). Single probe commit `a9f1579`, no constrained re-probe exists. |
| 9  | 13-04: only Implement-list forms are added; synthetic profile refuses each with state unchanged; four time-base encodings stay refused on both profiles; unsupported variants return GC_UNSUPPORTED/GC_MEMORY_FAULT with retired 0, sticky, unchanged state, word recorded | VERIFIED | `forms_synthetic_refused` (798,248 checks) and `forms_time_base_refused` pass in my CTest run and in both lane receipts; mutants "stb/sth ungated on synthetic", "andi ungated on synthetic", "eieio ungated on synthetic" and "time base accepted on flat" all killed on current code. |
| 10 | 13-04: derivation independent of the emulator and mandatory in the canonical gate; exact inventory; one-field re-admission | VERIFIED | `forms_reference.py` is stdlib-only and never reads emulator output (`--check` and `--self-test` pass). `tools/check.py` line 62 `FORMS_REQUIRED` is the exact 12-name set, validated through `validate_report`/`report_controls` (line 1218), and the forms derivation is a canonical stage (receipt carries `forms_reference`, `forms_cases` 12 in both lanes). `forms_api` is enrolled in the sanitizer foreach/link lists in `CMakeLists.txt`. Admission: `fixtures/original-sum.json` `source_sha256` equals the current digest of `tools/check.py`; the diff against `2e944d0` is that single line. |
| 11 | 13-05: docs name every Implement-line form with policies and limits; capability values 7 and 1543 unchanged; lessons recorded; no local paths | VERIFIED | All twelve mnemonics occur in `docs/homebrew-profile.md`; `check.docs()` is part of the passing canonical lanes at HEAD, so the Phase 14/15 doc edits still satisfy the required-section inventory. 7 and 1543 asserted by passing unchanged tests (truth 1). `.planning/LESSONS.md` line 153 `## Phase 13 seams, probe and forms lessons`. Path scan over docs, tools, `fixtures/vi-probe` and LESSONS finds only the synthetic `/Users/Jane Doe/...` self-test strings in `tools/probe_vi.py:852,857` (lines shifted by one by the docstring rewording) (intentional control inputs). |

**Score:** 11/11 truths verified (0 present-but-behavior-unverified, 0 overrides)

Behavior-dependent truths (fault-before-commit, sticky refusal, update-register-after-access, reset isolation of the benchmark window) each have a passing behavioral test I ran this pass (`forms_api`, full normal CTest, `bench.py --self-test`), and the mutation sample shows those tests fail when the invariant is broken, so none rests on presence alone.

### Deferred Items

None open. The one item Phase 13 deferred is now delivered, so it is no longer carried in frontmatter.

| # | Item | Addressed In | Evidence |
|---|------|--------------|----------|
| 1 | Positive value semantics of the time-base read (`mfspr` XO 339 SPR 268/269 and ISA `mftb` XO 371) | Phase 14 (delivered) | REQUIREMENTS `TIME-02` is `[x]`/Complete; `14-VERIFICATION.md` is `passed` 12/12; `tests/time_mmio_api.c` carries `time_base_vectors`, `time_base_refusals` and `time_base_split` (e.g. `MFTB(3, 268) == 0x7C6C42E6`) and passes at HEAD. Phase 13 still pins the words as refused on the two flat profiles, which is the recorded SC4 exception (`13-GATE-DECISION.md` `## Exceptions to SC4`) and remains true. |

### Advisory (New Scope, Unevidenced)

None. This pass raised no new-scope finding.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `tools/bench_advance.c`, `tools/bench.py` | Public-API benchmark, untimed reset, drift guards | VERIFIED | Read and ran; unchanged since Phase 13 close |
| `src/machine.c` | Accessors, family predicate, 12 forms | VERIFIED | 724 lines at HEAD (475 at Phase 13 close; growth is Phase 14/15 windows, time and video, all behind `windows`/`timed`/`video` state); Phase 13 seam and forms intact and exercised |
| `tools/producer.py` | Fetch/verify/extract with controls | VERIFIED | `verify` and `--self-test` run |
| `tools/probe_vi.py` | Frozen rule, `--generate/--check/--rebuild/--self-test` | VERIFIED | `--check`, `--rebuild`, `--self-test` run; unchanged since Phase 13 close except a docstring-only rewording in the audit cleanup (AST identical modulo docstrings), re-run at HEAD |
| `fixtures/vi-probe/*` | Draft guest, start, linker script, ELF, report | VERIFIED | Digests equal the gate; ELF independently decoded; unchanged since Phase 13 close |
| `13-GATE-DECISION.md` | One outcome bound to report and source digests | VERIFIED | Structure and digests re-checked |
| `tests/forms_api.c`, `tools/forms_reference.py` | Tagged vectors + independent derivation | VERIFIED | 224 vectors, 651 tags; the only change since Phase 13 close is a comment noting time-base words are now implemented on `homebrew-vi-1` |
| `CMakeLists.txt`, `tools/check.py`, `tools/package_check.py`, `fixtures/original-sum.json` | Enrollment, exact inventory, re-admission | VERIFIED | Changes since Phase 13 are additive enrollment of `time_mmio_api`, `video_api` and the VI route, plus three `DEPENDS` entries on the VI generate command; `forms_api` enrollment intact |
| `docs/homebrew-profile.md`, `docs/qualification.md`, `.planning/LESSONS.md` | Forms/benchmark docs, lessons | VERIFIED | Docs check passes in both lanes, including after the audit-cleanup count and wording corrections |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `tools/bench.py` | `tools/bench_advance.c` | pinned `cc` flags per tree | WIRED | Ran end to end |
| `tools/probe_vi.py` | `tools/producer.py` | `load_verified` / `extract_toolchain` on the same bytes | WIRED | `--rebuild` exercised it |
| `13-GATE-DECISION.md` | `probe-report.json`, `vi_guest.c` | digest frontmatter | WIRED | Digests recomputed equal |
| `src/machine.c` | gate `**Implement:**` line | only listed forms | WIRED | 12 forms in `step()`; my ELF decode shows the same 12 in the guest |
| `CMakeLists.txt` / `tools/check.py` | `tests/forms_api.c` | add_test, `FORMS_REQUIRED`, sanitizer link | WIRED | Both lane receipts show `forms_cases` 12 |
| `tools/check.py` | `tools/forms_reference.py` | canonical stage | WIRED | Receipt field `forms_reference` present in both lanes |
| `fixtures/vi/admission.json` (Phase 15) | `fixtures/vi-probe/probe-report.json` | `implemented_forms.sha256` | WIRED | Equals `2cae72ac...`; successor consumer of the Phase 13 result |

### Data-Flow Trace (Level 4)

Not applicable: no rendered or user-facing dynamic data. The nearest equivalent (expected value to assertion) is covered by the independent derivation and the mutation sample.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Full normal CTest | `ctest --test-dir build` | 11/11 | PASS |
| Canonical lanes (both) | `check.py` receipts at HEAD source | `status: passed` in both | PASS (receipts read, not re-run) |
| Forms derivation | `forms_reference.py --check tests/forms_api.c` | `FORMS_REF_PASS vectors=224 tags=651` | PASS |
| Forms wrong-result control | `./build/forms_api --wrong-result` | exit 42 | PASS |
| Forms mutation sample (mine, scratch) | 23 mutants vs `forms_api` | 23 killed | PASS |
| Seam predicate count | `grep -c GC_PROFILE_HOMEBREW src/machine.c` | 1 | PASS |
| Phase 13 span header unchanged | `git diff --stat 2e944d0 b7c22d1 -- include/` | empty | PASS |
| Benchmark | `bench.py --tree . --rounds 1` | table, 9 samples | PASS |

### Probe Execution

| Probe | Command | Result | Status |
|-------|---------|--------|--------|
| `tools/probe_vi.py` offline | `--check` | `PROBE_CHECK_PASS`, 0 producer invocations | PASS |
| `tools/probe_vi.py` replay | `--rebuild --archive <cache>` | `PROBE_REBUILD_PASS`, report sha equal | PASS |
| `tools/probe_vi.py` controls | `--self-test` | `PROBE_SELFTEST_PASS cases=13` | PASS |
| `tools/producer.py` | `verify`, `--self-test` | `PRODUCER_VERIFY_PASS`, `PRODUCER_SELFTEST_PASS cases=42` | PASS |

No `scripts/*/tests/probe-*.sh` exists and none is declared by a plan.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| SEAM-01 | 13-01, 13-05 | Accessors + RAM fast path + distinct slow path + one family predicate; v0.1-v0.4 evidence byte-identical, no public change | SATISFIED | Truths 1, 6 |
| SEAM-02 | 13-01 | Local manual benchmark, min/median, separate from reset, not a CI gate | SATISFIED | Truth 2 |
| SEAM-03 | 13-02, 13-03 | Pinned producer reacquired by hash/signature admission, compiles real guest source, forms/helpers/MMIO recorded before forms | SATISFIED | Truths 3, 7, 8 |
| FORM-01 | 13-04, 13-05 | Independent hand-word vectors for every required form, unsupported variants preserve state | SATISFIED | Truths 4, 9, 10, 11 |
| FORM-02 | 13-03 | Cut gate, constrain first, else move scanout | SATISFIED | Truth 5 (within-cut under the pre-registered rule; no constraint or move required) |

All five IDs appear in plan frontmatter (13-01: SEAM-01, SEAM-02; 13-02: SEAM-03; 13-03: SEAM-03, FORM-02; 13-04: FORM-01; 13-05: FORM-01, SEAM-01), and `REQUIREMENTS.md` maps exactly these five to Phase 13 as `[x]`/Complete. No orphaned requirement.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| (all covered implementation files) | - | `TBD`/`FIXME`/`XXX`/`TODO`/`HACK` | none | Debt-marker gate clean (this pass) |
| `fixtures/vi-probe/vi_guest.c` | 5 markers | `PLACEHOLDER` register indices, status bits, window base | Info | Intentional and self-declared: unadmitted probe input; Phase 15 admitted its own guest `fixtures/vi/vi_guest.c` with a literal table |
| `13-REVIEW.md` | IN-01, IN-03..IN-06 | Open info findings recorded in the review disposition | Info | None affects the committed verdict (unchanged from the previous report) |

### Human Verification Required

None. Every claim is a deterministic software property established by re-executed automated checks. The phase makes no hardware-accuracy claim, so nothing here needs real hardware or a person.

### Advisory (non-blocking; does not change status or score)

**A. Limits (disclosed, not gaps).** One macOS arm64 host and no hosted CI run (`hosted_ci: unavailable` in both receipts). ISA semantics are derived from documents by a second implementation (agrees with the emulator by test; no hardware observed). Benchmark numbers are a non-gating local baseline.

**B. Historical evidence is not freshly reproducible from git alone.** The pre-seam baseline comparison depends on the ignored local directory `build-phase13-baseline/` (BASE_REV `07aea5f`). The durable, reproducible successor evidence is the unchanged test sources and goldens plus the canonical lanes, which I verified. Nothing is lost for the verdict; it is noted so a later reader does not mistake the baseline directory for a tracked artifact.

**C. Gate-decision wording residue (optional, carried from the previous report).** The gate document's opening paragraph says the outcome follows the rule "frozen before the probe existed" without the "pinned" qualifier its candor note uses. It changes no digest, verdict or structure and nothing is hidden. Not changed here.

### Gaps Summary

No gaps. The phase goal holds at HEAD: the seams still route every guest data access through fast and non-inlined slow accessors under one family predicate and no existing test or golden has needed an edit across three phases; the benchmark tool runs and is in no gate; the pinned producer re-authenticates and replays the real-guest probe byte for byte; all twelve probed forms are implemented, pinned by independently derived vectors, and a fresh 23-mutant sample on the current source is fully killed; and the within-cut gate decision is digest-bound and was borne out when Phase 15's real compiled guest ran inside the implemented set. The single recorded exception (time-base values) was delivered by Phase 14. Phases 14 and 15 changed the shared files additively and the Phase 13 behavior is continuously re-checked by the canonical lanes.

---

_Verified: 2026-11-25T17:53:00Z (re-attestation; full regeneration 2026-11-25T17:27:22Z)_
_Verifier: Claude (gsd-verifier)_
