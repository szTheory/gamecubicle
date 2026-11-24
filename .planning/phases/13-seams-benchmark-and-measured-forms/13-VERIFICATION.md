---
phase: 13-seams-benchmark-and-measured-forms
verified: 2026-11-24T04:34:00Z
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
covered_digest: "v4:sha256:fcb518a1ede2733290f10563a13134a1e8b2a3c79c249755dea37d3cd7a55738"
behavior_unverified: 0
overrides_applied: 0
deferred:
  - truth: "Time-base read (mfspr XO 339 / mftb XO 371, SPR/TBR 268 and 269) executes with model-clock value semantics"
    addressed_in: "Phase 14"
    evidence: "Phase 14 SC2: 'A guest reading the time base (mftb/TBL/TBU) sees closed-form model-clock values, including 32-bit wrap, identical across advance budgets of 1, 17 and 4096'; requirement TIME-02. Phase 13 verifies the four encodings only as refused-and-pinned plus ISA-field classification (13-GATE-DECISION.md '## Exceptions to SC4')."
---

# Phase 13: Seams, benchmark and measured forms Verification Report

**Phase Goal:** The interpreter has memory/profile seams that change no existing behavior, the baseline cost is known, and every compiled instruction form the real VI guest needs is measured and independently verified, or the scanout cut is triggered honestly.
**Verified:** 2026-11-24T04:34:00Z
**Status:** passed
**Re-verification:** No - initial verification

Stance taken: assume the goal was missed until code and re-executed evidence say otherwise. Nothing below rests on SUMMARY.md prose; every VERIFIED row cites something I read in the tree or executed myself in this session.

## Goal Achievement

### Observable Truths

| #  | Truth | Status | Evidence |
|----|-------|--------|----------|
| 1  | SC1: v0.1-v0.4 native, sanitizer and installed/relocated evidence passes byte-identical after the refactor, with no public header, capability or golden change | VERIFIED | `git diff --stat 2e944d0 HEAD -- include/` and vs pre-v0.5 `6065a9b^`: empty. `python3 tools/check.py --build-dir build`: exit 0, 9/9 CTest, package/installed consumer stage PASS (10.0 s wall). `python3 tools/check.py --build-dir build-sanitizers --sanitizers`: exit 0, 9/9, "actual ASan+UBSan compile/link and full native execution" PASS (8.8 s). I normalized both fresh receipts against `build-phase13-baseline/` (BASE_REV `07aea5f`, pre-seam) dropping only `timings`, `forms_cases`, `forms_reference`, `package.archive_sha256`: equal in both lanes. Public archive symbols equal the baseline list (16). The only golden-adjacent diff in the phase is `fixtures/original-sum.json` `source_sha256` (one line, the admitted digest of `tools/check.py`); no existing test file, oracle, admission or golden was edited (`git diff --stat 2e944d0 HEAD -- tests` shows only the new `forms_api.c`). The recorded base-vs-seam differential outputs (1,012,416 lines, normal and ASan/UBSan) `cmp` identical and three of three mutated seams differ from base. |
| 2  | SC2: a local manual benchmark reports min/median guest-execution time separate from reset on the admitted surface fixture, in no CI gate | VERIFIED | Read `tools/bench_advance.c`: `gc_reset` runs before `now_ns(&start)`; only `gc_advance` is inside the window; drift guard on retired/stop/pc (exit 3, never on slowdown); minimum 9 samples enforced. Ran `python3 -I tools/bench.py --tree . --rounds 1`: table with `A surface` and `A store_loop` rows, min/median ns and ns/instr, `CLOCK_MONOTONIC_RAW`. `bench.py --self-test`: `BENCH_SELFTEST_PASS cases=6`. `grep -rniE bench CMakeLists.txt tools/check.py tools/package_check.py .github tests`: no match, so it is in no CTest, check.py, build or workflow file. Dated A/B record in `13-BENCHMARK.md` (labels the numbers a local regression baseline, not a speed or hardware claim). |
| 3  | SC3: pinned producer reacquired through hash/signature-checked admission, compiles the real VI guest source, and a recorded probe lists forms, helper calls and volatile-MMIO output before any new form is implemented | VERIFIED | Ran `python3 -I tools/producer.py verify` on the cached archive: `PRODUCER_VERIFY_PASS` (size 54001240, sha256 `75f1bc7a...`, key id `863aad8d55e700d9`, signed file name). `producer.py --self-test`: `PRODUCER_SELFTEST_PASS cases=42`. Ran `python3 -I tools/probe_vi.py --rebuild --archive <cache archive>`: `PROBE_REBUILD_PASS`, two real producer invocations, committed `probe.elf` and `probe-report.json` reproduced byte for byte (report sha `2cae72ac...`, linked, `undefined_symbols: []`). `--check` offline: `PROBE_CHECK_PASS`, zero producer invocations. I decoded `probe.elf` with my own script that does not import `probe_vi.py` (read `.text` via section headers): 105 words, the same form multiset as the report, zero words in primary opcodes 4/48-63, time-base words `7c0c42a6` and `7fcc42a6`. The report lists forms, `undefined_symbols`, `fpu_opcodes`, barriers, `memory_width_forms` (the volatile 16/32-bit accesses). Ordering from git: probe tool frozen `bef3d39` (22:08) before probe commit `a9f1579` (22:15) before the first form commit `6b062f4` (22:38); `git diff 4a6a424 a9f1579 -- src` is empty. No archive, signature or toolchain file is tracked or untracked-ignored in the repo (the archive lives in the producer cache outside it). |
| 4  | SC4: each form the probe shows is required passes independent hand-word vectors (operands, aliasing, address edges) and unsupported variants fault preserving faulting-instruction state | VERIFIED (12 of 12 Implement-list forms; time-base value semantics deferred, see Deferred Items) | `ctest -R forms_api` passes: 12 named cases, 974,074 checks. `python3 -I tools/forms_reference.py --check tests/forms_api.c`: `FORMS_REF_PASS vectors=224 tags=651`. `./build/forms_api --wrong-result` exits 42 with the expected marker. I ran my own mutation sweep on a scratch copy of `src/machine.c` (repo untouched): 24 of 24 mutants killed by `forms_api` (subf operand order, or destination slot, andi. GT/EQ swap and un-gated, cmpl signed compare and L=1 accepted, lwzux RA==RT and early RA update, stbx byte choice and RA=0, sth endianness and odd address, lhz sign extension, byte-store bound off by one, dcbf never faulting and reserved bits, sync with a stray bit, eieio un-gated, subf OE and or Rc accepted, stb un-gated, lhz displacement, time-base accepted). I read each new `step()` case against the PEM definitions (andi. CR0, subf = RB-RA, or writes RA, cmpl unsigned, lwzux invalid RA=0/RA=RD, stbx low byte, lhz zero-extend) and `sync`/`eieio`/`dcbf`/`mfspr 268` word values recomputed by hand (`0x7C0004AC`, `0x7C0006AC`, `0x7C0000AC`+, `0x7C6C42A6`). No form beyond the Implement line was added. Behavior corroboration (not in the suite): loading `probe.elf` through `gc_create_homebrew` returns `GC_OK`, runs 20 instructions and stops with `GC_MEMORY_FAULT` at `sth r5,-40(r4)` into the unmapped placeholder window, where the pre-forms interpreter stopped `GC_UNSUPPORTED` (13-RESEARCH records that), i.e. the byte/halfword forms are now accepted and only the Phase 14 MMIO window is missing. |
| 5  | SC5: a recorded gate decision states within-cut / constrained / scanout-moved | VERIFIED (honestly recorded; see Advisory A) | `13-GATE-DECISION.md` has exactly one each of `**Outcome:**` (within-cut), `**Deciding variant:**`, `**Implement:**`, `**Margin:**`, `**Time-base readings:**`, plus `## Exceptions to SC4`, `## Deciding choices`, `## Outcome rationale`. Frontmatter digests equal fresh `shasum -a 256` of `probe-report.json` (`2cae72ac...`) and `vi_guest.c` (`142ba33e...`). Margin math checks (10-9=1, 12-12=0). The verdict is re-derived by `probe_vi.py --check`. The frozen counting-rule block (`INTERPRETER_AT_PHASE_START` through `HARD_ZERO_FIELDS`) and every function from `interpreter_accepts` to `cut_verdict` are byte-identical between `bef3d39` and HEAD (diffed). The document states zero total margin, that every alternative reading (TB counted, single unwidened bound) is over-cut, and that the constrained re-probe was never run so its counts are unmeasured. ROADMAP/REQUIREMENTS correctly unchanged (only scanout-moved edits them). |
| 6  | 13-01 structure: guest data accesses go through `mem_read32/mem_write32` fast path plus separate non-inlined slow path; one profile-family predicate; instruction fetch and `gc_read_memory` stay direct | VERIFIED | `grep -c GC_PROFILE_HOMEBREW src/machine.c` = 1 (the constructor assignment). `homebrew_family()` is `profile != SYNTHETIC`; slow paths are `GC_NOINLINE`. Read the whole seam diff (`4a6a424`, one file, `src/machine.c`): every replaced load/store keeps the original order (mapped check before any destination, address-update register or PC change; `stwu` writes memory before updating RA). Fetch (`gc_advance`) and `gc_read_memory` are untouched. Slow paths are deliberate no-behavior-change fault stubs for the Phase 14 MMIO seam and are exercised by the existing memory-fault edge tests. |
| 7  | 13-02: producer admission is fail-closed (size, SHA-256, BLAKE2b-512 primary + global Ed25519, key id, signed filename, verify-then-extract from one buffer) with a per-case-marker self-test that fails when any marker differs | VERIFIED | `producer.py --self-test` 42 cases pass with distinct `PRODUCER_FAIL:` markers (e.g. `archive sha256`, `destination inside repository`); `producer.py verify` and `probe_vi.py --rebuild` both exercised the real archive offline. Review fixes WR-01..WR-04 are present in the executed tool (identity-based containment, allowlist compiler environment, 22 to 42 controls). |
| 8  | 13-03: deciding source is original, freestanding and unadmitted; helper-symbol failure is a report not an abort; initial probe committed before any constraint | VERIFIED | `fixtures/vi-probe/vi_guest.c` read: only `<stdint.h>`, no SDK text, registers/bits explicitly PLACEHOLDER; `elf_linked: true`, `loader_compatible: true` (confirmed by loading through `gc_create_homebrew`). Report and ELF were committed once (`a9f1579`), no constrained re-probe exists. The `elf_linked: false` branch is exercised by the `probe_vi.py --self-test` (`PROBE_SELFTEST_PASS cases=13`). |
| 9  | 13-04: only Implement-list forms are added; synthetic profile refuses each with state unchanged; four time-base encodings stay refused on both profiles; unsupported variants return GC_UNSUPPORTED/GC_MEMORY_FAULT with retired 0, sticky, unchanged GPR/CR/LR/CTR/PC/RAM, word recorded | VERIFIED | `step()` gates every new case on `family`; `forms_synthetic_refused` (caps 7, profile id, all RAM) and `forms_time_base_refused` pass; my "time base accepted" and "stb gated off synthetic" mutants were killed. The shared `refuse()` helper checks no retirement, recorded word, unchanged registers and RAM, sticky repeat and identical behavior after `gc_reset`. |
| 10 | 13-04: derivation independent of the emulator and mandatory in the canonical gate; exact inventory; one-field re-admission | VERIFIED | `forms_reference.py` imports only stdlib, never reads emulator output; `check.py` runs it as a canonical stage in both lanes with changed-literal, dropped-tag, absent-script and zero-vector controls (WR-05); `FORMS_REQUIRED` is the exact 12-name set validated with `report_controls` and a `--wrong-result` control; package proof binds the same inventory (`package_check.py`). `git diff 2e944d0 HEAD -- fixtures/original-sum.json` is the single `source_sha256` line. |
| 11 | 13-05: docs name every Implement-line form with policies and limits; capability values 7 and 1543 unchanged; lessons recorded; no local paths | VERIFIED | All twelve mnemonics present in `docs/homebrew-profile.md`; `check.docs()` is part of the passing canonical run; `forms_synthetic_refused` asserts caps 7 and existing suites keep 1543. `LESSONS.md` has "Phase 13 seams, probe and forms lessons". A path scan over every phase-changed file found only the grep-gate patterns, a synthetic `Jane Doe` self-test string and a `<home>` placeholder. The docs state no hardware observation exists. |

**Score:** 11/11 truths verified (0 present-but-behavior-unverified, 0 overrides)

Behavior-dependent truths (cancellation/ordering/state-transition invariants: fault-before-commit, sticky refusal, update-register-after-access, reset isolation of the benchmark window) each have a passing behavioral test that I ran (`forms_api`, the existing suites, benchmark self-test), so none is left presence-only.

### Deferred Items

| # | Item | Addressed In | Evidence |
|---|------|--------------|----------|
| 1 | Positive value semantics of the time-base read (`mfspr` XO 339 SPR 268 as emitted by the pinned producer, plus ISA `mftb` XO 371 and TBU 269) | Phase 14 | ROADMAP Phase 14 SC2 and REQUIREMENTS TIME-02 ("Guest-readable time base (`mftb`/TBL/TBU) reads the model clock, with closed-form expected values and 32-bit wrap checks"). A model clock does not exist until TIME-01, so no honest expected value can be derived earlier. Phase 13 verifies refusal plus ISA-field classification only, recorded in `13-GATE-DECISION.md` `## Exceptions to SC4`. |

This is handled as a Step 9b deferral (specific later-phase success criterion), not as an override: no `accepted_by` identity exists for an override and I did not fabricate one.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `tools/bench_advance.c`, `tools/bench.py` | Public-API benchmark, untimed reset, drift guards | VERIFIED | Read and ran; self-test 6 cases |
| `src/machine.c` | Accessors, family predicate, 12 forms | VERIFIED | Read in full; 475 lines; wired into `step()` |
| `tools/producer.py` | Fetch/verify/extract with controls | VERIFIED | `verify` and `--self-test` run |
| `tools/probe_vi.py` | Frozen rule, `--generate/--check/--rebuild/--self-test` | VERIFIED | `--check`, `--rebuild`, `--self-test` run |
| `fixtures/vi-probe/*` | Draft guest, start, linker script, ELF, report | VERIFIED | Digests match gate; ELF independently decoded |
| `13-GATE-DECISION.md` | One outcome bound to report and source digests | VERIFIED | Digests recomputed |
| `tests/forms_api.c`, `tools/forms_reference.py` | Tagged vectors + independent derivation | VERIFIED | 224 vectors, 651 tags |
| `CMakeLists.txt`, `tools/check.py`, `tools/package_check.py`, `fixtures/original-sum.json` | Enrollment, exact inventory, re-admission | VERIFIED | Diffs read |
| `docs/homebrew-profile.md`, `docs/qualification.md`, `.planning/LESSONS.md` | Forms/benchmark docs, lessons | VERIFIED | Diffs read |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `tools/bench.py` | `tools/bench_advance.c` | pinned `cc` flags per tree | WIRED | Ran end to end |
| `tools/probe_vi.py` | `tools/producer.py` | `load_verified` / `extract_toolchain` on the same bytes | WIRED | `--rebuild` exercised it |
| `tools/probe_vi.py` | `tools/build_surface.py` | read-only `TOOLCHAIN`/`FLAGS` import | WIRED | Pin matches `0.17.1`, size, key |
| `13-GATE-DECISION.md` | `probe-report.json`, `vi_guest.c` | digest frontmatter | WIRED | Both digests recomputed equal |
| `src/machine.c` | gate `**Implement:**` line | only listed forms | WIRED | 12 forms, none extra |
| `CMakeLists.txt` / `tools/check.py` | `tests/forms_api.c` | add_test, `FORMS_REQUIRED`, sanitizer link | WIRED | Both lanes execute it |
| `tools/check.py` | `tools/forms_reference.py` | canonical stage | WIRED | `forms_reference` receipt field |

### Data-Flow Trace (Level 4)

Not applicable: no rendered or user-facing dynamic data. The nearest equivalent (expected value -> assertion) is covered by the independent derivation and the mutation sweep above.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Normal canonical lane | `python3 tools/check.py --build-dir build` | exit 0, 9/9 tests | PASS |
| Sanitizer canonical lane | `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | exit 0, 9/9 tests | PASS |
| Probe offline check | `python3 -I tools/probe_vi.py --check` | `PROBE_CHECK_PASS` within-cut 9 semantic / 12 total | PASS |
| Forms derivation | `python3 -I tools/forms_reference.py --check tests/forms_api.c` | `FORMS_REF_PASS vectors=224 tags=651` | PASS |
| Profile predicate count | `grep -c GC_PROFILE_HOMEBREW src/machine.c` | 1 | PASS |
| Public header unchanged | `git diff --stat 2e944d0 HEAD -- include/` | empty | PASS |
| Forms wrong-result control | `./build/forms_api --wrong-result` | exit 42 with marker | PASS |
| Forms mutation sweep (mine, scratch copy) | 24 mutants vs `forms_api` | 24 killed | PASS |

### Probe Execution

| Probe | Command | Result | Status |
|-------|---------|--------|--------|
| `tools/probe_vi.py` offline | `--check` | `PROBE_CHECK_PASS`, 0 producer invocations | PASS |
| `tools/probe_vi.py` replay | `--rebuild --archive <cache>` | `PROBE_REBUILD_PASS`, byte-identical ELF and report | PASS |
| `tools/probe_vi.py` controls | `--self-test` | `PROBE_SELFTEST_PASS cases=13` | PASS |
| `tools/producer.py` | `verify`, `--self-test` | `PRODUCER_VERIFY_PASS`, `PRODUCER_SELFTEST_PASS cases=42` | PASS |

No `scripts/*/tests/probe-*.sh` exists and none is declared by a plan.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| SEAM-01 | 13-01, 13-05 | Accessors + RAM fast path + distinct slow path + one family predicate; v0.1-v0.4 evidence byte-identical, no public change | SATISFIED | Truths 1, 6 |
| SEAM-02 | 13-01 | Local manual benchmark, min/median, separate from reset, not a CI gate | SATISFIED | Truth 2 |
| SEAM-03 | 13-02, 13-03 | Pinned producer reacquired by hash/signature admission, compiles real guest source, forms/helpers/MMIO recorded before forms | SATISFIED | Truths 3, 7, 8 |
| FORM-01 | 13-04, 13-05 | Independent hand-word vectors for every required form, unsupported variants preserve state | SATISFIED | Truths 4, 9, 10, 11 (time-base value semantics deferred, Truth 4 note) |
| FORM-02 | 13-03 | Cut gate, constrain first, else move scanout | SATISFIED | Truth 5 (within-cut under the pre-registered rule; no constraint or move required) |

All five IDs appear in plan frontmatter (13-01: SEAM-01, SEAM-02; 13-02: SEAM-03; 13-03: SEAM-03, FORM-02; 13-04: FORM-01; 13-05: FORM-01, SEAM-01) and REQUIREMENTS.md maps exactly these five to Phase 13, now `[x]`/Complete. No orphaned requirement.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| (all phase-modified files) | - | `TBD`/`FIXME`/`XXX`/`TODO`/`HACK` | none | Debt-marker gate clean |
| `fixtures/vi-probe/vi_guest.c` | 6, 22, 28, 39, 40 | `PLACEHOLDER` register indices, status bits, window base | Info | Intentional and self-declared: unadmitted probe input; Phase 14 VI-01 supplies the table. Not a deliverable stub |
| `.planning/phases/13-.../13-REVIEW.md` | IN-01..IN-06 | Six open info findings (dead `Rc` test in pre-existing `lwzx`, "forty" vs 44 neighbours in docs, unused include/import, decoder-table label defects, `forms_verified_by` wording, partial dirs on acquire failure) | Info | None affects the committed verdict: I confirmed the ELF contains no word in the opcode sets IN-04 says the decoder mislabels (no 56/57/60/61, no `stwcx.`, no `rfi`) |

### Human Verification Required

None. Every claim in this phase is a deterministic software property established by re-executed automated checks. The phase makes no hardware-accuracy claim (docs and LESSONS say so explicitly), so there is nothing here that real hardware or a person would need to confirm, and none is requested.

### Advisory (non-blocking; does not change status or score)

**A. Gate decision: recorded honestly, with one candor gap worth a sentence.** The within-cut verdict is real under the rule that was frozen in code before the probe, and the document discloses the zero total margin, both deciding choices, that all three alternative readings are over-cut, and that the constrained path was never measured. What it does not say plainly: the rule was ratified in 13-02 after the RESEARCH pre-probe compile of this same draft had already shown 9 semantic + 3 barrier forms (+ the time-base read), and 13-RESEARCH.md (resolved Open Question 1) records in advance that these exact choices yield "total 12 (margin 0) without the TB read and 13 (over) with it". So "frozen before the probe ... not a reading chosen after seeing the result" is true of the pinned probe but not of the indicative result; the choices were made knowing which side of the line they landed on. The gate document's "Threshold reconciliation" does mention the indicative compile and its margin, so nothing is hidden, but a reader has to join two paragraphs to see it. Suggested fix, optional: one sentence in the gate document stating the rule was fixed after, and with knowledge of, the indicative compile. Practical risk is low because all twelve forms are already implemented and verified and the cost of being "over" would only have been a constrain-and-reprobe.

**B. Stale after-the-fact statements (documentation only).** After the review fixes: `13-GATE-DECISION.md` says `tools/probe_vi.py` "is byte-identical to its 13-02 commit" (no longer literally true: `e012613` changed the diagnostic path-reduction code; I diffed the frozen constants block and the `interpreter_accepts` to `cut_verdict` functions against `bef3d39` and they are identical, so the counting rule is unchanged). `13-VALIDATION.md` evidence quotes `cases=4`, `22`, `12` for the bench, producer and probe self-tests; HEAD reports 6, 42 and 13. Docs say "forty" neighbouring pinned forms where the review counts 44 (IN-02).

**C. Forward-carry items.** (1) Phase 15 must re-probe if the guest source changes at all: the total bound has zero margin and the draft's indices are placeholders (the gate document says this). (2) Phase 14 must accept both time-base spellings (`mfspr` 339 with SPR 268/269 and `mftb` 371); that detail lives in the gate document, `docs/homebrew-profile.md` and LESSONS but not in the Phase 14 ROADMAP/REQUIREMENTS text, so Phase 14 planning must read the gate document. (3) ROADMAP Phase 13 SC4 text itself carries no note of the time-base exception.

**D. Bookkeeping.** `ROADMAP.md` still shows the Phase 13 checkbox unticked and the Progress row "5/5 In Progress"; the orchestrator closes that after this verdict.

**E. Limits (disclosed, not gaps).** One macOS arm64 host, no hosted CI run for this phase, ISA semantics derived from documents by a second implementation (agrees with the emulator by test, no hardware observed), benchmark numbers are a non-gating local baseline.

### Gaps Summary

No gaps. The phase goal is met: the seam is a behavior-preserving refactor proven by unchanged public header, unchanged goldens, equal normalized receipts in both canonical lanes and a differential harness that can fail; the baseline cost is measured by a non-gating tool; the pinned producer was re-authenticated and replayed byte for byte on the draft real guest source, with the probe recorded before the first form; all twelve required forms are implemented and pinned by independently derived vectors that killed 24 of 24 mutants I injected; and the FORM-02 gate decision is recorded, internally consistent, digest-bound and candid about its zero margin. The single disclosed exception (time-base value semantics) is deferred to a specific Phase 14 success criterion.

---

_Verified: 2026-11-24T04:34:00Z_
_Verifier: Claude (gsd-verifier)_
