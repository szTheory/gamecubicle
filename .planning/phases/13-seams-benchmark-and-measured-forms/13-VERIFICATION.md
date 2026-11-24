---
phase: 13-seams-benchmark-and-measured-forms
verified: 2026-11-24T04:38:04Z
status: passed
score: 11/11 must-haves verified
covered_files:
  - ".planning/phases/13-seams-benchmark-and-measured-forms/13-01-PLAN.md"
  - ".planning/phases/13-seams-benchmark-and-measured-forms/13-01-SUMMARY.md"
  - ".planning/phases/13-seams-benchmark-and-measured-forms/13-02-PLAN.md"
  - ".planning/phases/13-seams-benchmark-and-measured-forms/13-02-SUMMARY.md"
  - ".planning/phases/13-seams-benchmark-and-measured-forms/13-03-PLAN.md"
  - ".planning/phases/13-seams-benchmark-and-measured-forms/13-03-SUMMARY.md"
  - ".planning/phases/13-seams-benchmark-and-measured-forms/13-04-PLAN.md"
  - ".planning/phases/13-seams-benchmark-and-measured-forms/13-04-SUMMARY.md"
  - ".planning/phases/13-seams-benchmark-and-measured-forms/13-05-PLAN.md"
  - ".planning/phases/13-seams-benchmark-and-measured-forms/13-05-SUMMARY.md"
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
covered_digest: "v4:sha256:4d754a8d44a5a0fc970c1fe4123c07ee0cd7e4c0125b090eacc39cb2b2f7298c"
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: passed
  previous_score: 11/11
  gaps_closed: []
  gaps_remaining: []
  regressions: []
deferred:
  - truth: "Time-base read (mfspr XO 339 / mftb XO 371, SPR/TBR 268 and 269) executes with model-clock value semantics"
    addressed_in: "Phase 14"
    evidence: "Phase 14 SC2: 'A guest reading the time base (mftb/TBL/TBU) sees closed-form model-clock values, including 32-bit wrap, identical across advance budgets of 1, 17 and 4096'; requirement TIME-02. Phase 13 verifies the four encodings only as refused-and-pinned plus ISA-field classification (13-GATE-DECISION.md '## Exceptions to SC4')."
---

# Phase 13: Seams, benchmark and measured forms Verification Report

**Phase Goal:** The interpreter has memory/profile seams that change no existing behavior, the baseline cost is known, and every compiled instruction form the real VI guest needs is measured and independently verified, or the scanout cut is triggered honestly.
**Verified:** 2026-11-24T04:38:04Z
**Status:** passed
**Re-verification:** Yes - regenerated after the orchestrator applied my own advisories (commit `bffd8a3`). The previous report was `passed` 11/11 with no gaps, so there are no gaps to close; the purpose here is to confirm the documentation-only advisory commit changed no verified input and to refresh the covered-input fingerprint.

Stance taken: assume the goal was missed until code and re-executed evidence say otherwise. Nothing below rests on SUMMARY.md prose; every VERIFIED row cites something I read in the tree or executed myself.

## Re-verification Scope (what was and was not re-executed)

The advisory commit `bffd8a3` changed exactly six files: `.planning/ROADMAP.md` (one Phase 14 success-criterion sentence), `13-GATE-DECISION.md` (candor note, corrected `probe_vi.py` sentence), `13-VALIDATION.md` (self-test counts), `docs/homebrew-profile.md` and `docs/qualification.md` ("forty" to "forty-four"), plus the previous `13-VERIFICATION.md`. I read the full diff.

Confirmed unchanged since my last report (so the earlier code-level evidence is carried forward, not re-claimed as freshly executed):

- `git diff --stat HEAD~1 HEAD -- src tests include tools fixtures CMakeLists.txt` is empty, and `git status --short` over those paths plus `docs` is empty. The last commit that touched `src/` or `tests/` is `009b885` (22:40, 13-04), before the previous report.
- `git diff --stat 2e944d0 HEAD -- include/` is empty (public header untouched across the phase).
- Between the commit before the previous report (`2c26dea`) and HEAD the only changes are the six files above.

Freshly re-executed in this pass (inputs that could be affected by the advisory commit):

| Check | Command | Result |
|-------|---------|--------|
| Probe offline replay | `python3 -I tools/probe_vi.py --check` | exit 0, `PROBE_CHECK_PASS` within-cut, 9 semantic / 12 total, `guest_producer_invocations: 0`, report sha `2cae72ac...` |
| Probe controls | `python3 -I tools/probe_vi.py --self-test` | `PROBE_SELFTEST_PASS cases=13` |
| Producer controls | `python3 -I tools/producer.py --self-test` | `PRODUCER_SELFTEST_PASS cases=42` |
| Bench controls | `python3 -I tools/bench.py --self-test` | `BENCH_SELFTEST_PASS cases=6` |
| Independent forms derivation | `python3 -I tools/forms_reference.py --check tests/forms_api.c` | `FORMS_REF_PASS vectors=224 tags=651` |
| Canonical normal lane incl. docs check | `python3 tools/check.py --build-dir build` | exit 0, 9/9 CTest, every stage PASS, including "required surface documentation sections and missing-section controls", "check-only fixture/provenance/doc inventory", "independent ISA re-derivation of every tagged forms_api literal ..." and the independent installed/relocated consumer |
| forms_api and its wrong-result control | `ctest -R '^forms_api$'`; `./build/forms_api --wrong-result` | pass; exit 42 |
| Seam predicate count | `grep -c GC_PROFILE_HOMEBREW src/machine.c` | 1 |

Not re-run (inputs unchanged, so I do not count them as new evidence): the sanitizer lane, `probe_vi.py --rebuild` replay, the 24-mutant sweep, the base-vs-seam differential, the baseline receipt normalization, `producer.py verify`. Their results below are the ones I recorded in the previous run on byte-identical code.

## Goal Achievement

### Observable Truths

| #  | Truth | Status | Evidence |
|----|-------|--------|----------|
| 1  | SC1: v0.1-v0.4 native, sanitizer and installed/relocated evidence passes byte-identical after the refactor, with no public header, capability or golden change | VERIFIED | `git diff --stat 2e944d0 HEAD -- include/` and vs pre-v0.5 `6065a9b^`: empty (re-confirmed this pass for `2e944d0`). `python3 tools/check.py --build-dir build`: exit 0, 9/9 CTest, installed-consumer stage PASS (re-run this pass). Sanitizer lane `python3 tools/check.py --build-dir build-sanitizers --sanitizers` exit 0, 9/9, "actual ASan+UBSan compile/link and full native execution" PASS (previous run; `src/`, `tests/`, `tools/`, `CMakeLists.txt` byte-unchanged since). I normalized both lane receipts against `build-phase13-baseline/` (BASE_REV `07aea5f`, pre-seam) dropping only `timings`, `forms_cases`, `forms_reference`, `package.archive_sha256`: equal in both lanes (previous run). Public archive symbols equal the baseline list (16). The only golden-adjacent diff in the phase is `fixtures/original-sum.json` `source_sha256` (one line, the admitted digest of `tools/check.py`); no existing test file, oracle, admission or golden was edited (`git diff --stat 2e944d0 HEAD -- tests` shows only the new `forms_api.c`). The recorded base-vs-seam differential outputs (1,012,416 lines, normal and ASan/UBSan) `cmp` identical and three of three mutated seams differ from base. |
| 2  | SC2: a local manual benchmark reports min/median guest-execution time separate from reset on the admitted surface fixture, in no CI gate | VERIFIED | Read `tools/bench_advance.c`: `gc_reset` runs before `now_ns(&start)`; only `gc_advance` is inside the window; drift guard on retired/stop/pc (exit 3, never on slowdown); minimum 9 samples enforced. Ran `python3 -I tools/bench.py --tree . --rounds 1` (previous run): table with `A surface` and `A store_loop` rows, min/median ns and ns/instr, `CLOCK_MONOTONIC_RAW`. `bench.py --self-test`: `BENCH_SELFTEST_PASS cases=6` (re-run this pass). `grep -rniE bench CMakeLists.txt tools/check.py tools/package_check.py .github tests`: no match, so it is in no CTest, check.py, build or workflow file. Dated A/B record in `13-BENCHMARK.md` (labels the numbers a local regression baseline, not a speed or hardware claim). |
| 3  | SC3: pinned producer reacquired through hash/signature-checked admission, compiles the real VI guest source, and a recorded probe lists forms, helper calls and volatile-MMIO output before any new form is implemented | VERIFIED | Previous run: `python3 -I tools/producer.py verify` on the cached archive: `PRODUCER_VERIFY_PASS` (size 54001240, sha256 `75f1bc7a...`, key id `863aad8d55e700d9`, signed file name); `python3 -I tools/probe_vi.py --rebuild --archive <cache archive>`: `PROBE_REBUILD_PASS`, two real producer invocations, committed `probe.elf` and `probe-report.json` reproduced byte for byte (report sha `2cae72ac...`, linked, `undefined_symbols: []`). This pass: `producer.py --self-test` `PRODUCER_SELFTEST_PASS cases=42`; `probe_vi.py --check` `PROBE_CHECK_PASS`, zero producer invocations; `probe_vi.py --self-test` 13 cases. I decoded `probe.elf` with my own script that does not import `probe_vi.py` (previous run): 105 words, the same form multiset as the report, zero words in primary opcodes 4/48-63, time-base words `7c0c42a6` and `7fcc42a6`. Ordering from git: probe tool frozen `bef3d39` (22:08) before probe commit `a9f1579` (22:15) before the first form commit `6b062f4` (22:38); `git diff 4a6a424 a9f1579 -- src` is empty. No archive, signature or toolchain file is tracked or untracked-ignored in the repo (the archive lives in the producer cache outside it). |
| 4  | SC4: each form the probe shows is required passes independent hand-word vectors (operands, aliasing, address edges) and unsupported variants fault preserving faulting-instruction state | VERIFIED (12 of 12 Implement-list forms; time-base value semantics deferred, see Deferred Items) | `ctest -R forms_api` passes this pass (12 named cases). `python3 -I tools/forms_reference.py --check tests/forms_api.c`: `FORMS_REF_PASS vectors=224 tags=651` (this pass). `./build/forms_api --wrong-result` exits 42 with the expected marker (this pass). Previous run: my own mutation sweep on a scratch copy of `src/machine.c` (repo untouched), 24 of 24 mutants killed by `forms_api` (subf operand order, or destination slot, andi. GT/EQ swap and un-gated, cmpl signed compare and L=1 accepted, lwzux RA==RT and early RA update, stbx byte choice and RA=0, sth endianness and odd address, lhz sign extension, byte-store bound off by one, dcbf never faulting and reserved bits, sync with a stray bit, eieio un-gated, subf OE and or Rc accepted, stb un-gated, lhz displacement, time-base accepted). I read each new `step()` case against the PEM definitions (andi. CR0, subf = RB-RA, or writes RA, cmpl unsigned, lwzux invalid RA=0/RA=RD, stbx low byte, lhz zero-extend) and recomputed the `sync`/`eieio`/`dcbf`/`mfspr 268` word values by hand (`0x7C0004AC`, `0x7C0006AC`, `0x7C0000AC`+, `0x7C6C42A6`). No form beyond the Implement line was added. The "forty-four" neighbouring-forms figure the advisory commit wrote into the docs is exact: `neighbor_words[]` in `tests/forms_api.c` holds 44 entries, each with a distinct `ref:neighbor_*` tag the independent derivation re-checks. Behavior corroboration (not in the suite): loading `probe.elf` through `gc_create_homebrew` returns `GC_OK`, runs 20 instructions and stops with `GC_MEMORY_FAULT` at `sth r5,-40(r4)` into the unmapped placeholder window, where the pre-forms interpreter stopped `GC_UNSUPPORTED` (13-RESEARCH records that), i.e. the byte/halfword forms are now accepted and only the Phase 14 MMIO window is missing. |
| 5  | SC5: a recorded gate decision states within-cut / constrained / scanout-moved | VERIFIED (honestly recorded; one optional wording residue, see Advisory A) | `13-GATE-DECISION.md` re-read in full after the advisory edit: exactly one each of `**Outcome:**` (line 19, `within-cut`), `**Deciding variant:**`, `**Implement:**`, `**Margin:**`, `**Time-base readings:**`, plus one each of `## Exceptions to SC4`, `## Deciding choices`, `## Outcome rationale` (grep counts all 1). Frontmatter digests equal fresh `shasum -a 256`: `probe-report.json` `2cae72ac...` (both `probe_report_sha256` and `initial_probe_report_sha256`), `probe.elf` `42cbb4f2...`, `vi_guest.c` `142ba33e...` (also the `**Deciding variant:**` line). Margin math checks (10-9=1, 12-12=0). The verdict is re-derived by `probe_vi.py --check` this pass. The advisory edit's new claim ("the frozen counting rule, cut bounds and interpreter rule table in `tools/probe_vi.py` are byte-identical to their 13-02 commit; WR-02 changed only the diagnostic path-reduction code") is true: lines 1-456 of `tools/probe_vi.py` (every frozen constant, `INTERPRETER_AT_PHASE_START`, `CUT_SEMANTIC_MAX`/`CUT_TOTAL_MAX`, `HARD_ZERO_FIELDS`, `interpreter_accepts`, `cut_verdict`) hash identically at `bef3d39` and HEAD (`64bc76d6...`), and every changed hunk begins at line 457 or later, in `report_from_build`, `first_error_line` (new `private` parameter), `producer_build` and `self_test`, i.e. diagnostic path handling and added controls. The new candor note matches 13-RESEARCH: the indicative Homebrew LLVM 21.1.8 compile of the constrained-plus-barriers draft gave 9 semantic + 3 no-op forms + a TB read, "total 12 (margin 0) without the TB read and 13 (over) with it" (Open Question 1), before the rule was ratified; the document now also says the pinned probe is the first pinned-producer evidence and reproduced those counts. Zero total margin, both deciding choices, all three over-cut alternative readings and the never-run constrained re-probe remain disclosed. ROADMAP/REQUIREMENTS outcome content correctly unchanged (only a scanout-moved result edits them). |
| 6  | 13-01 structure: guest data accesses go through `mem_read32/mem_write32` fast path plus separate non-inlined slow path; one profile-family predicate; instruction fetch and `gc_read_memory` stay direct | VERIFIED | `grep -c GC_PROFILE_HOMEBREW src/machine.c` = 1 (this pass; the constructor assignment). `homebrew_family()` is `profile != SYNTHETIC`; slow paths are `GC_NOINLINE`. Read the whole seam diff (`4a6a424`, one file, `src/machine.c`) in the previous run: every replaced load/store keeps the original order (mapped check before any destination, address-update register or PC change; `stwu` writes memory before updating RA). Fetch (`gc_advance`) and `gc_read_memory` untouched. Slow paths are deliberate no-behavior-change fault stubs for the Phase 14 MMIO seam, exercised by the existing memory-fault edge tests. |
| 7  | 13-02: producer admission is fail-closed (size, SHA-256, BLAKE2b-512 primary + global Ed25519, key id, signed filename, verify-then-extract from one buffer) with a per-case-marker self-test that fails when any marker differs | VERIFIED | `producer.py --self-test` 42 cases pass this pass with distinct `PRODUCER_FAIL:` markers (e.g. `archive sha256`, `destination inside repository`); `producer.py verify` and `probe_vi.py --rebuild` exercised the real archive offline in the previous run. Review fixes WR-01..WR-04 present in the executed tool (identity-based containment, allowlist compiler environment, 22 to 42 controls). |
| 8  | 13-03: deciding source is original, freestanding and unadmitted; helper-symbol failure is a report not an abort; initial probe committed before any constraint | VERIFIED | `fixtures/vi-probe/vi_guest.c` (123 lines) read: only `<stdint.h>`, no SDK text, registers/bits explicitly PLACEHOLDER, barriers via `__asm__ volatile` `eieio`/`sync`/`dcbf`; `elf_linked: true`, `loader_compatible: true` (confirmed by loading through `gc_create_homebrew`, previous run). Report and ELF were committed once (`a9f1579`), no constrained re-probe exists. The `elf_linked: false` branch is exercised by `probe_vi.py --self-test` (`PROBE_SELFTEST_PASS cases=13`, this pass). |
| 9  | 13-04: only Implement-list forms are added; synthetic profile refuses each with state unchanged; four time-base encodings stay refused on both profiles; unsupported variants return GC_UNSUPPORTED/GC_MEMORY_FAULT with retired 0, sticky, unchanged GPR/CR/LR/CTR/PC/RAM, word recorded | VERIFIED | `step()` gates every new case on `family`; `forms_synthetic_refused` (caps 7, profile id, all RAM) and `forms_time_base_refused` pass in the 9/9 CTest run this pass; my "time base accepted" and "stb gated off synthetic" mutants were killed (previous run). The shared `refuse()` helper checks no retirement, recorded word, unchanged registers and RAM, sticky repeat and identical behavior after `gc_reset`. |
| 10 | 13-04: derivation independent of the emulator and mandatory in the canonical gate; exact inventory; one-field re-admission | VERIFIED | `forms_reference.py` imports only stdlib, never reads emulator output; the canonical run this pass printed "PASS: independent ISA re-derivation of every tagged forms_api literal with changed-literal, missing-tag and missing-script controls" as a stage; `FORMS_REQUIRED` is the exact 12-name set validated with `report_controls` and a `--wrong-result` control; package proof binds the same inventory (`package_check.py`). `git diff 2e944d0 HEAD -- fixtures/original-sum.json` is the single `source_sha256` line. |
| 11 | 13-05: docs name every Implement-line form with policies and limits; capability values 7 and 1543 unchanged; lessons recorded; no local paths | VERIFIED | All twelve mnemonics present in `docs/homebrew-profile.md`; `check.docs()` is part of the passing canonical run this pass, run after the "forty-four" edit, so the edited docs still satisfy the inventory (the four docs-related stage lines above all PASS). `forms_synthetic_refused` asserts caps 7 and existing suites keep 1543. `LESSONS.md` has "Phase 13 seams, probe and forms lessons". A path scan over every phase-changed file (previous run) found only the grep-gate patterns, a synthetic `Jane Doe` self-test string and a `<home>` placeholder. The docs state no hardware observation exists. `13-VALIDATION.md` evidence counts now read 6, 42 and 13 for the bench, producer and probe self-tests and the per-task map says 42 (22 at plan close), matching what this pass printed. |

**Score:** 11/11 truths verified (0 present-but-behavior-unverified, 0 overrides)

Behavior-dependent truths (cancellation/ordering/state-transition invariants: fault-before-commit, sticky refusal, update-register-after-access, reset isolation of the benchmark window) each have a passing behavioral test I ran (`forms_api` and the existing suites this pass; the benchmark self-test this pass), so none is left presence-only.

### Deferred Items

| # | Item | Addressed In | Evidence |
|---|------|--------------|----------|
| 1 | Positive value semantics of the time-base read (`mfspr` XO 339 SPR 268 as emitted by the pinned producer, plus ISA `mftb` XO 371 and TBU 269) | Phase 14 | ROADMAP Phase 14 SC2 and REQUIREMENTS TIME-02 ("Guest-readable time base (`mftb`/TBL/TBU) reads the model clock, with closed-form expected values and 32-bit wrap checks"). Phase 14 SC2 in ROADMAP now also states that both spellings (`mfspr` XO 339 with SPR 268/269 and `mftb` XO 371) must be accepted and that Phase 13 pins them as refused only (added by the advisory commit; confirmed at `ROADMAP.md` line 69). A model clock does not exist until TIME-01, so no honest expected value can be derived earlier. Phase 13 verifies refusal plus ISA-field classification only, recorded in `13-GATE-DECISION.md` `## Exceptions to SC4`. |

This is handled as a Step 9b deferral (specific later-phase success criterion), not as an override: no `accepted_by` identity exists for an override and I did not fabricate one.

### Advisory (New Scope, Unevidenced)

None. This pass raised no new-scope finding.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `tools/bench_advance.c`, `tools/bench.py` | Public-API benchmark, untimed reset, drift guards | VERIFIED | Read and ran; self-test 6 cases (this pass) |
| `src/machine.c` | Accessors, family predicate, 12 forms | VERIFIED | Read in full; 475 lines; wired into `step()`; byte-unchanged since last report |
| `tools/producer.py` | Fetch/verify/extract with controls | VERIFIED | `verify` (previous) and `--self-test` (this pass) |
| `tools/probe_vi.py` | Frozen rule, `--generate/--check/--rebuild/--self-test` | VERIFIED | `--check` and `--self-test` this pass; `--rebuild` previous; frozen region proven byte-identical to `bef3d39` |
| `fixtures/vi-probe/*` | Draft guest, start, linker script, ELF, report | VERIFIED | Digests recomputed this pass and equal the gate frontmatter; ELF independently decoded (previous) |
| `13-GATE-DECISION.md` | One outcome bound to report and source digests | VERIFIED | Structure and digests re-checked this pass |
| `tests/forms_api.c`, `tools/forms_reference.py` | Tagged vectors + independent derivation | VERIFIED | 224 vectors, 651 tags, 44 neighbour refusals |
| `CMakeLists.txt`, `tools/check.py`, `tools/package_check.py`, `fixtures/original-sum.json` | Enrollment, exact inventory, re-admission | VERIFIED | Canonical run passes |
| `docs/homebrew-profile.md`, `docs/qualification.md`, `.planning/LESSONS.md` | Forms/benchmark docs, lessons | VERIFIED | Docs check passes after the advisory edit |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `tools/bench.py` | `tools/bench_advance.c` | pinned `cc` flags per tree | WIRED | Ran end to end (previous run) |
| `tools/probe_vi.py` | `tools/producer.py` | `load_verified` / `extract_toolchain` on the same bytes | WIRED | `--rebuild` exercised it (previous run) |
| `tools/probe_vi.py` | `tools/build_surface.py` | read-only `TOOLCHAIN`/`FLAGS` import | WIRED | Pin matches `0.17.1`, size, key |
| `13-GATE-DECISION.md` | `probe-report.json`, `vi_guest.c` | digest frontmatter | WIRED | All digests recomputed equal this pass |
| `src/machine.c` | gate `**Implement:**` line | only listed forms | WIRED | 12 forms, none extra |
| `CMakeLists.txt` / `tools/check.py` | `tests/forms_api.c` | add_test, `FORMS_REQUIRED`, sanitizer link | WIRED | Normal lane executed this pass; sanitizer lane previous run |
| `tools/check.py` | `tools/forms_reference.py` | canonical stage | WIRED | Stage line printed this pass |

### Data-Flow Trace (Level 4)

Not applicable: no rendered or user-facing dynamic data. The nearest equivalent (expected value -> assertion) is covered by the independent derivation and the mutation sweep.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Normal canonical lane (incl. docs) | `python3 tools/check.py --build-dir build` | exit 0, 9/9 tests (this pass) | PASS |
| Sanitizer canonical lane | `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | exit 0, 9/9 tests (previous run, inputs unchanged) | PASS (carried) |
| Probe offline check | `python3 -I tools/probe_vi.py --check` | `PROBE_CHECK_PASS` within-cut 9 semantic / 12 total (this pass) | PASS |
| Forms derivation | `python3 -I tools/forms_reference.py --check tests/forms_api.c` | `FORMS_REF_PASS vectors=224 tags=651` (this pass) | PASS |
| Profile predicate count | `grep -c GC_PROFILE_HOMEBREW src/machine.c` | 1 (this pass) | PASS |
| Public header unchanged | `git diff --stat 2e944d0 HEAD -- include/` | empty (this pass) | PASS |
| Forms wrong-result control | `./build/forms_api --wrong-result` | exit 42 with marker (this pass) | PASS |
| Forms mutation sweep (mine, scratch copy) | 24 mutants vs `forms_api` | 24 killed (previous run, inputs unchanged) | PASS (carried) |

### Probe Execution

| Probe | Command | Result | Status |
|-------|---------|--------|--------|
| `tools/probe_vi.py` offline | `--check` | `PROBE_CHECK_PASS`, 0 producer invocations (this pass) | PASS |
| `tools/probe_vi.py` replay | `--rebuild --archive <cache>` | `PROBE_REBUILD_PASS`, byte-identical ELF and report (previous run) | PASS (carried) |
| `tools/probe_vi.py` controls | `--self-test` | `PROBE_SELFTEST_PASS cases=13` (this pass) | PASS |
| `tools/producer.py` | `--self-test` (this pass), `verify` (previous run) | `PRODUCER_SELFTEST_PASS cases=42`, `PRODUCER_VERIFY_PASS` | PASS |

No `scripts/*/tests/probe-*.sh` exists and none is declared by a plan.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| SEAM-01 | 13-01, 13-05 | Accessors + RAM fast path + distinct slow path + one family predicate; v0.1-v0.4 evidence byte-identical, no public change | SATISFIED | Truths 1, 6 |
| SEAM-02 | 13-01 | Local manual benchmark, min/median, separate from reset, not a CI gate | SATISFIED | Truth 2 |
| SEAM-03 | 13-02, 13-03 | Pinned producer reacquired by hash/signature admission, compiles real guest source, forms/helpers/MMIO recorded before forms | SATISFIED | Truths 3, 7, 8 |
| FORM-01 | 13-04, 13-05 | Independent hand-word vectors for every required form, unsupported variants preserve state | SATISFIED | Truths 4, 9, 10, 11 (time-base value semantics deferred, Truth 4 note) |
| FORM-02 | 13-03 | Cut gate, constrain first, else move scanout | SATISFIED | Truth 5 (within-cut under the pre-registered rule; no constraint or move required) |

All five IDs appear in plan frontmatter (13-01: SEAM-01, SEAM-02; 13-02: SEAM-03; 13-03: SEAM-03, FORM-02; 13-04: FORM-01; 13-05: FORM-01, SEAM-01) and REQUIREMENTS.md maps exactly these five to Phase 13, `[x]`/Complete. No orphaned requirement.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| (all phase-modified files) | - | `TBD`/`FIXME`/`XXX`/`TODO`/`HACK` | none | Debt-marker gate clean (previous run; the advisory commit added no marker, only prose edits to files that already passed) |
| `fixtures/vi-probe/vi_guest.c` | 6, 22, 28, 39, 40 | `PLACEHOLDER` register indices, status bits, window base | Info | Intentional and self-declared: unadmitted probe input; Phase 14 VI-01 supplies the table. Not a deliverable stub |
| `.planning/phases/13-.../13-REVIEW.md` | IN-01, IN-03..IN-06 | Five remaining open info findings (dead `Rc` test in pre-existing `lwzx`, unused include/import, decoder-table label defects, `forms_verified_by` wording, partial dirs on acquire failure) | Info | None affects the committed verdict: the ELF contains no word in the opcode sets IN-04 says the decoder mislabels (no 56/57/60/61, no `stwcx.`, no `rfi`). IN-02 ("forty" vs 44) is now resolved by the advisory commit and verified exact |

### Human Verification Required

None. Every claim in this phase is a deterministic software property established by re-executed automated checks. The phase makes no hardware-accuracy claim (docs and LESSONS say so explicitly), so there is nothing here that real hardware or a person would need to confirm, and none is requested.

### Advisory (non-blocking; does not change status or score)

**A. Gate decision candor: applied; one optional wording residue.** My earlier advisory asked for a sentence saying the rule was fixed after, and with knowledge of, the indicative compile. The Outcome rationale now carries it (a "Candor note" that is accurate against 13-RESEARCH Open Question 1). Residue: the opening paragraph (lines 29-32) still reads "The recorded outcome follows the rule that was frozen before the probe existed, not a reading chosen after seeing the result" without the "pinned" qualifier that the rationale section now uses. A reader who stops at the top reads a slightly stronger claim than the candor note supports. Optional one-word fix ("before the pinned probe existed"); it does not change the verdict, the digests or the structure, and nothing is hidden because the note and the Threshold reconciliation paragraph both disclose the indicative compile.

**B. Stale after-the-fact statements: applied and verified.** The `probe_vi.py` sentence is now accurate (frozen region byte-identical, only diagnostic code changed; proven above). `13-VALIDATION.md` counts equal what the tools print at HEAD (6, 42, 13). Docs say "forty-four", which equals the 44 entries in `neighbor_words[]`.

**C. Forward-carry items.** (1) Phase 15 must re-probe if the guest source changes at all: the total bound has zero margin and the draft's indices are placeholders (the gate document says this). (2) Phase 14 time-base spellings: now stated in ROADMAP Phase 14 SC2 by the advisory commit (confirmed), so Phase 14 planning no longer depends on finding the gate document. (3) The ROADMAP Phase 13 SC4 text itself still carries no note of the time-base exception; the exception is recorded in the gate document and in this report's Deferred Items. Not a gap (the deferral points at a specific Phase 14 criterion), mentioned so a later reader of ROADMAP alone knows to look there.

**D. Bookkeeping (orchestrator, not a gap).** `ROADMAP.md` still shows the Phase 13 checkbox unticked (line 29, `- [ ] **Phase 13`) and the Progress row in progress; `phase.complete` closes that after this verdict. I did not edit ROADMAP.md.

**E. Limits (disclosed, not gaps).** One macOS arm64 host, no hosted CI run for this phase, ISA semantics derived from documents by a second implementation (agrees with the emulator by test, no hardware observed), benchmark numbers are a non-gating local baseline.

### Gaps Summary

No gaps. The phase goal is met: the seam is a behavior-preserving refactor proven by unchanged public header, unchanged goldens, equal normalized receipts in both canonical lanes and a differential harness that can fail; the baseline cost is measured by a non-gating tool; the pinned producer was re-authenticated and replayed byte for byte on the draft real guest source, with the probe recorded before the first form; all twelve required forms are implemented and pinned by independently derived vectors that killed 24 of 24 mutants I injected; and the FORM-02 gate decision is recorded, internally consistent, digest-bound and candid about its zero margin. The single disclosed exception (time-base value semantics) is deferred to a specific Phase 14 success criterion. The advisory commit changed only documentation and one ROADMAP sentence; no source, test, tool, fixture or public header changed, and every affected check re-ran green.

---

_Verified: 2026-11-24T04:38:04Z_
_Verifier: Claude (gsd-verifier)_
