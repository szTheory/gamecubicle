---
phase: 20-decrementer-pi-vi-and-si-interrupt-lines
verified: 2026-12-02T21:00:00Z
status: passed
score: 6/6 must-haves verified
covered_files: [".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-01-PLAN.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-01-SUMMARY.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-02-PLAN.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-02-SUMMARY.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-03-PLAN.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-03-SUMMARY.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-04-PLAN.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-04-SUMMARY.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-05-PLAN.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-05-SUMMARY.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-06-PLAN.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-06-SUMMARY.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-07-PLAN.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-07-SUMMARY.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-08-PLAN.md", ".planning/phases/20-decrementer-pi-vi-and-si-interrupt-lines/20-08-SUMMARY.md", "include/gamecubicle/gamecubicle.h", "src/interrupt.h", "src/machine.c", "tests/int_dec_api.c", "tests/int_lines_api.c", "tests/int_state_api.c", "tools/bench_advance.c", "tools/bench_verdict.py", "tools/irq_reference.py"]
covered_digest: "v4:sha256:41b169816a7b50112b9d2545b1ecd50b75c00512365b1801d499975f9dc2042a"
behavior_unverified: 0
overrides_applied: 0
advisory:
  - finding: "API-01 is marked Complete in REQUIREMENTS.md although its text names the installed --irq route, which is owned by Phase 21 (PKG-01 and ROADMAP Phase 21 SC3)"
    category: other
    reason: "Traceability wording only; Phase 20 SC4 asks only for named consumers in native tests, and those exist and pass. Recommend Partial (or reword) until PKG-01 lands"
    evidence_status: "REQUIREMENTS.md line 35 versus ROADMAP.md Phase 20 SC4 and Phase 21 SC3"
---

# Phase 20: Decrementer, PI, VI and SI interrupt lines Verification Report

**Phase Goal:** Decrementer exception first, then real devices raise the external line (PI cause/mask, VI and SI levels computed from device state), VI 0x6C stored register, read-only interrupt inspector, split-invariant under device-raised delivery.
**Status:** passed (one traceability advisory on API-01)
**Re-verification:** Yes, re-run on the current tree after review fixes f7f8bcf, f7a7d5c, e8e34a8, fe2bb37 (prior report 2aa98ea had no gaps)

## Re-verification after review fixes (current HEAD fe2bb37)

- normal lane `python3 tools/check.py --build-dir build`: exit 0; stage table includes 19c, 20l, 20n.
- sanitizer lane `python3 tools/check.py --build-dir build-sanitizers --sanitizers`: exit 0; "actual ASan+UBSan compile/link and full native execution" PASS.
- `irq_reference.py --check`: int_api (10 vectors, 143 tags), int_lifecycle_api (4, 30), int_dec_api (4, 120; was 88, +32 = the 8 new stall rows x 4 fields), int_lines_api (32, 584), int_state_api (16, 182): all IRQ_REF_PASS. `--self-test`: 116 cases, 57 known answers, pass.
- `bench_verdict.py --self-test`: 36 cases pass. Re-derivation from build/bench-20-08-aa1..6 and c1..6: `BENCH_VERDICT rule1=pass rule2=pass rule3=pass rule4=pass rule5=pass noise=valid decision=proceed`, identical to the line in 20-BENCH.md.
- Frozen files: `git diff a24d49f -- tools/check.py fixtures/original-sum.json` empty.
- src/include: no change after 2aa98ea (nothing since f7f8bcf^); changes since 321c432 are exactly commits of plans 20-01..20-05 (c37a6eb, 242f802, 5e4adf9, def5c39, 2da31c5, 7783827, 22a1841).
- Model amendments: all 14 `model amendment` commits since a24d49f (including f7a7d5c) touch only tools/irq_reference.py.
- WR-02 rows are oracle-sourced: each STALL row in tests/int_dec_api.c carries `ref:dec_stall_eN_*` tags resolved by irq_reference.py `dec_epoch_state` (independent big-integer epoch walk, cross-checked against per-tick `dec_epoch_brute` at width 8 and hand cases in `hand_cases`); only the tb column is a test input; the tag checker passes and counts the 32 new tags. The values do not come from src.
- WR-01: bench_verdict.py now refuses input whose retired work differs between sides (self-test covers it); bench_advance.c change is a comment only.
- No TBD/FIXME/XXX in modified files.

## Gate lanes (original run, retained)

| Lane | Command | Result |
|---|---|---|
| normal | `python3 tools/check.py --build-dir build` | exit 0, ~29 s; stage table `[... '19l','19c','20l','20n']` |
| sanitizers | `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | exit 0; "actual ASan+UBSan compile/link and full native execution" PASS |
| ctest `int_` | 8 tests incl. int_dec_api, int_lines_api, int_state_api | 8/8 pass |
| oracle checks | `irq_reference.py --check` on int_lines_api (32 vectors, 584 tags), int_dec_api (4, 88), int_state_api (16, 182) | all IRQ_REF_PASS |
| wrong-result control | `build/int_state_api --wrong-result` | exit 42, as designed |

## Observable truths

| # | Success criterion | Status | Evidence |
|---|---|---|---|
| 1 | PI cause/mask 32-bit rows, bits 0x8 / 0x100, legacy profiles fault unchanged | VERIFIED | `src/interrupt.h` constants, `src/machine.c` PI read/write at off 0/4, mask width 0x3FFF; stage 20l passes under both lanes |
| 2 | 0x500 exactly when (cause & mask) != 0 and EE; level semantics; no stored derived line | VERIFIED | `pi_device_bits` / `external_level` derive from `m->vi` and `m->si` at look time; tests int_lines_api oracle-matched |
| 3 | VI 0x6C stored 16-bit, new profile only, conflict recorded | VERIFIED | `vi_6c` in interrupt state, hashed; header comment records libogc 0 versus Dolphin 1 |
| 4 | `gc_read_interrupt_state` frozen 56-byte struct, refusal order, no injection API, no new stop | VERIFIED | `_Static_assert` size 56 and offsets in `src/machine.c:82`; offsets 0,4,8,12,16,20,24,28,32,36,40,48 in header and test; pending bits 1/2/4; code order NULL, then `gc_require_capabilities`, then size; `*out` assigned only on success; header grep shows no raise/inject function and no new `GC_STOP_*`; test covers sizes 0..255 plus large values and legacy profiles with sentinel byte comparison |
| 5 | Device-raised delivery matches oracle, split-identical at nominal and reprogrammed timing, wrong-split control, labels | VERIFIED | stage 20l (`int_lines_api`, 1540 lines) passes both lanes, oracle tag check passes; stage 20n compare_partitions covers 1/17/4096/1000/random |
| 6 | DEC obligations, stage 19c | VERIFIED | `int_dec_api` passes, stage 19c pinned and landed, oracle check passes |

Behavior-dependent truths (delivery, latch, refusal postconditions) each have a passing named test; none left behavior-unverified.

## Specific checks requested

- Stages 19c, 20l, 20n: present in `fixtures/si-stages.txt` (diff against a24d49f adds exactly those three) and in the gate's landed list.
- Frozen files: `git diff a24d49f -- tools/check.py fixtures/original-sum.json` is empty.
- Legacy sums 7, 1543, 7719, 7735 are asserted in `tests/allocation_api.c`, `tests/homebrew_api.c`, `tests/int_api.c`; 15927 for homebrew-int-1 is a `_Static_assert` in `src/machine.c:147`; all pass in both lanes.
- Oracle amendments: all 13 `model amendment` commits since a24d49f touch only `tools/irq_reference.py`. Other `tools/` changes are bench-only (`bench.py`, `bench_advance.c`, new `bench_verdict.py`).
- Bench: `python3 -I tools/bench_verdict.py --aa build/bench-20-08-aa{1..6}.json --candidate build/bench-20-08-c{1..6}.json` re-derived `BENCH_VERDICT rule1=pass ... noise=valid decision=proceed` (int_isr/int_ee0 0.820), matching 20-BENCH.md. Baseline 783b47c per the document; the tool enforces the A side. The 20-01 `stop-rule123` reproduction (1.286) and the capability-split fix are documented, and the verdict for the final tree is a pass.
- Anti-patterns: no TBD/FIXME/XXX in the modified src, new tests or bench tool.

## API-01 question

- REQUIREMENTS.md API-01 text: "kept only with named consumers (native tests and the installed `--irq` route)".
- ROADMAP Phase 20 SC4 requires only "named consumers in native tests". The `--irq` route is in ROADMAP Phase 21 SC3 and REQUIREMENTS PKG-01 (Pending, Phase 21). Plan 08 itself says "the installed `--irq` route stays Phase 21".
- Three native consumers exist (`classify_run`, `watch_refusal`, `compare_partitions` in `tests/int_state_api.c`), so the Phase 20 contract is met.
- Precedent: CPU-05 had its moved half noted in the text and was held open until that half landed (marked Complete only after plan 03 delivered the DEC cut). API-01 differs in that its unlanded half belongs to a different requirement and phase.
- Recommendation: do not treat this as a Phase 20 gap, but make the record consistent. Preferred: set the API-01 traceability row to Partial (Phase 20 native half; `--irq` half closes with PKG-01 in Phase 21) and flip it to Complete when PKG-01 lands. Acceptable alternative: reword the API-01 text to "native tests", with the `--irq` consumer stated under PKG-01, and leave Complete. As written (Complete with unmodified text) it overstates.

## Requirements coverage

CPU-04, PI-01, PI-02, VI-01: SATISFIED. API-01: SATISFIED for the native-test half, see advisory. DEC halves of CPU-02/03/05: SATISFIED (stage 19c, int_dec_api). No orphaned requirements.

## Gaps

None blocking. API-01: still recommend Partial (Phase 20 native half done; `--irq` half is Phase 21 PKG-01). REQUIREMENTS.md not edited.

_Verifier: Claude (gsd-verifier)_
