---
phase: 13
gate: FORM-02
date: 2026-11-23
probe_report_sha256: 2cae72ac45c42a9c6671de8ebb9b0607f27a4f9636fc47451f35f6507aa4e238
initial_probe_report_sha256: 2cae72ac45c42a9c6671de8ebb9b0607f27a4f9636fc47451f35f6507aa4e238
probe_elf_sha256: 42cbb4f2e5c5ede3ce1a80b23cc01dfc17f7ec6673e039ea90cff8aa050d5f2e
deciding_source_sha256: 142ba33edea0b0f89987d77610d7dfcba1b96c3d58a8933f91e0804fc925b265
producer: zig 0.17.1 aarch64-macos
---
# Phase 13: FORM-02 scanout cut gate decision

The pinned producer (Zig 0.17.1 aarch64-macOS, Clang 22.1.8, archive authenticated by size,
SHA-256 and minisign primary plus global signatures before extraction) compiled the deciding
draft of the Phase 15 VI guest. The recorded probe is `fixtures/vi-probe/probe-report.json`; it
regenerates offline from `fixtures/vi-probe/probe.elf` (`forms_verified_by: check`, zero guest
producer invocations) and by explicit `--rebuild` replay with the verified archive.

**Outcome:** within-cut

**Deciding variant:** initial vi_guest.c 142ba33edea0b0f89987d77610d7dfcba1b96c3d58a8933f91e0804fc925b265

**Margin:** semantic=1 total=0

**Time-base readings:** excluded=within-cut semantic=9 total=12; counted=over-cut semantic=10 total=13

**Implement:** andi. 28, stbx 31/215.rc0, cmpl 31/32.rc0.crfnz0.l0, subf 31/40.oe0.rc0, or 31/444.rc0, lwzux 31/55.rc0, sync 31/598.rc0, eieio 31/854.rc0, dcbf 31/86.rc0, stb 38, lhz 40, sth 44

The verdict is within the cut and the margin on the total bound is zero. Every alternative
reading of the two pre-registered deciding choices below would have been over the cut. The
recorded outcome follows the rule that was frozen before the probe existed, not a reading
chosen after seeing the result.

## Counting rule

Fixed in 13-02-PLAN.md (Decisions 1-5, "Decisions ratified in this plan (fixed before the
probe runs)") and frozen as module constants in `tools/probe_vi.py` in commit `bef3d39`, before
any probe report or draft guest existed. The tool was not edited by 13-03. Quoted from 13-02-PLAN.md:

> 1. **Interpreter set at phase start** (frozen in probe_vi.py as `INTERPRETER_AT_PHASE_START`, a
>    Python port of the acceptance conditions of `step()` at BASE_REV for the homebrew profile, not
>    its semantics): addi, addis, ori, rlwinm Rc=0, add OE=Rc=0, lwz, lwzx Rc=0, stw, stwu RA!=0,
>    cmpi and cmpli with crfD=0/L=0/reserved=0, b/bl with AA=0, bc with AA=LK=0 and BO 4/12 (any BI)
>    or BO 16, exact blr 0x4E800020, exact mflr/mtlr/mtctr (SPR 8/8/9, reserved and Rc zero).
> 2. **Counting rule:** a word is new when `INTERPRETER_AT_PHASE_START` refuses it. New words are
>    grouped into forms by encoding key: primary opcode, extended opcode, Rc, OE, plus the SPR number
>    for mfspr/mtspr/mftb, crfD!=0 or L for compares, and BO class for branches. Aliases collapse
>    naturally because keys are encodings (mr=or, sub=subf, cmplw=cmpl, slwi=rlwinm). A record form
>    (for example andi. or rlwinm.) is its own form.
> 3. **Time base:** mfspr XO 339 and mftb XO 371 with SPR/TBR 268 or 269 are classed
>    `time-base-phase-14`, recorded as raw words, excluded from the count, and stay refused in
>    Phase 13. Their encodings are pinned as refusal vectors in 13-04; value semantics are implemented
>    by Phase 14 TIME-02 with the model clock. Nothing runs the guest in Phase 13, so it never "needs
>    it now". This departs from the RESEARCH Open Question 1 recommendation to count a TB read once; the
>    exclusion is a pre-registered, reversible planning choice, and the 13-03 gate document must state the
>    verdict both with and without the TB read counted and name this exclusion as a deciding choice.
> 4. **Barriers:** sync, eieio, isync and dcbf are classed `no-op-class` and still counted.
> 5. **Hard zeros:** FPU opcodes (primary 4, 48-55, 59, 63, and primary 31 XO 535, 567, 599, 631,
>    663, 695, 727, 759, 983) = 0; undefined symbols = 0 (taken from the linked ELF when the link succeeds,
>    from the compiled object when it fails, which is the helper-call branch); unclassified words = 0
>    (extend the decoder table with an ISA-cited entry rather than leaving UNKNOWN).

The frozen counting rule, cut bounds and interpreter rule table in `tools/probe_vi.py` are byte-identical to
their 13-02 commit; a later code-review fix (WR-02) changed only the diagnostic path-reduction code. No
unclassified word occurred, so no decoder entry was added and no frozen constant was touched.

## Threshold reconciliation

Quoted from 13-02-PLAN.md Decision 6:

> 6. **Cut threshold and the "about ten" reconciliation:** ROADMAP.md, REQUIREMENTS.md FORM-02 and CONTEXT
>    [Gate] state the cut as "about ten new forms, no FPU, no compiler-runtime helper". This plan fixes the
>    numeric reading before the probe as two bounds that must both hold: `new_form_count_semantic` (counted
>    forms excluding the `no-op-class` of Decision 4) <= 10, and `new_form_count` (all counted forms,
>    barriers included) <= 12, plus every hard zero of Decision 5. RESEARCH A1 proposed only the <= 12 total;
>    the added <= 10 bound keeps "about ten" from silently becoming twelve forms with semantics, while the two
>    extra slots admit only no-op-class barrier forms whose implementation is an exact-word match or a
>    one-byte EA check with no data effect.

So "about ten" maps to `new_form_count_semantic` <= 10 (`CUT_SEMANTIC_MAX`) and `new_form_count` <= 12
(`CUT_TOTAL_MAX`). Final counts of the committed report: `new_form_count_semantic` = 9 and
`new_form_count` = 12 (nine forms with semantics plus the three no-op-class barrier forms). The
margin of the final report is the single `**Margin:**` line above: semantic=1, total=0.

Before the probe, the indicative unpinned compile (Homebrew LLVM 21.1.8, not pinned-producer evidence)
of the RESEARCH constrained-plus-barriers draft gave 9 semantic plus 3 no-op-class forms plus the
time-base read. Its margin was semantic=1, total=0 with the time-base read excluded and semantic=0,
total=-1 (over the total bound) with it counted. The bounds therefore had zero total margin before the
probe and were not widened after it. The pinned compile of the deciding draft reproduced exactly
that form set.

## Deciding choices

Exactly two pre-registered choices can decide the outcome. Both were fixed in 13-02-PLAN.md before any
probe existed. The `**Time-base readings:**` line near the top applies the frozen bounds and hard zeros
to the final report with the time-base read excluded (the rule) and counted once (the RESEARCH rule).

1. **13-02 Decision 3: the time-base read is excluded from both counts.** It departs from the RESEARCH
   Open Question 1 recommendation to count it once. The report lists two time-base words. With the read
   excluded the verdict is within-cut. With it counted once the counts become semantic 10 (still within the
   bound) and total 13 (one over the bound of 12), so the verdict would be over-cut.
2. **13-02 Decision 6: "about ten" is read as two bounds, which widens the total from ten to twelve.**
   Read as the single bound `new_form_count` <= 10, the final total of 12 is over the cut. Read as the
   two bounds, the two slots beyond ten admit only no-op-class barrier forms. The deciding draft has
   nine semantic forms, so its three barrier forms (sync, eieio, dcbf) fill the one unused semantic
   slot and the two extra slots, which is why the total is exactly twelve.

## Outcome rationale

Under the pre-registered rule the deciding probe is within the cut: both bounds hold (semantic 9 <= 10,
total 12 <= 12), the three hard zeros hold (FPU opcodes none, undefined symbols none, unclassified words
none) and the link succeeded. Constrain-and-reprobe (13-02 Decision 6) is entered only when the deciding probe
is over the cut, so there was no re-probe and the initial and final report digests are equal. The outcome
is `within-cut`, not `constrained-reprobed`.

What each alternative reading would have produced on the same report:

| Reading | Counts applied | Verdict |
|---------|----------------|---------|
| Pre-registered rule (time-base excluded, two bounds) | semantic 9 <= 10, total 12 <= 12 | within-cut |
| Time-base read counted once | semantic 10 <= 10, total 13 > 12 | over-cut |
| Unwidened single bound `new_form_count` <= 10 | total 12 > 10 | over-cut |
| Time-base counted and unwidened single bound | total 13 > 10 | over-cut |

The pre-registered rule, frozen before the pinned probe, decides. Candor note: the rule was ratified after an
indicative compile of the same draft with a different compiler had already shown 9 semantic plus 3 no-op forms
and a time-base read (total 12 without it, 13 with it), as the research record's Open Question 1 shows; the
pinned probe is the first evidence from the pinned producer, and it reproduced those counts. The outcome is nevertheless sensitive to both
deciding choices: every alternative reading is over the cut, and the total bound has zero margin. Had an
alternative reading been the rule, the pre-registered path would have been the Decision 8 constraint of
13-03-PLAN.md (write the frame buffer through the uncached alias and drop the dcbf loop, sync and eieio)
followed by one re-probe. That constrained compile was NOT run, so its form counts are unmeasured. The
report's `new_form_count_semantic` of 9 shows only the deciding count without the no-op-class forms; a real
barrier-free compile can differ and is measured only by such a re-probe.

## Exceptions to SC4

Exceptions to SC4: time-base reads are refused-and-pinned in Phase 13; their value semantics are verified in Phase 14 TIME-02, as the guest does not need them to be executed until the time model exists.

Roadmap Phase 13 success criterion 4 asks that each required form be independently verified. For the
time-base read that criterion is met in Phase 13 only as refusal plus classification, and the value
semantics move to Phase 14 TIME-02. This is the rule fixed in 13-02 Decision 3 before the probe.

- Raw time-base words in the report (`time_base_words`): `7c0c42a6` (an `mfspr` XO 339 word reading
  SPR 268 into r0) and `7fcc42a6` (the same read into r30). Both are low time-base reads encoded as
  `mfspr` (XO 339), which is the observed pinned-producer spelling of the source's `mftb`. No upper
  time-base read and no ISA-named `mftb` word (XO 371) was emitted.
- Phase 13 evidence for them: the 13-04 `forms_time_base_refused` refusal pins (the four encodings
  `0x7C6C42A6`, `0x7C6D42A6`, `0x7C6C42E6`, `0x7C6D42E6` stay refused on both profiles with full state
  unchanged) and the ISA-derived classification vectors in `tools/forms_reference.py` that compose each
  word from its fields. No time-base semantics are added to `src/machine.c` in Phase 13.
- Every other form the probe shows is required (the Implement list below) is independently verified
  under ROADMAP Phase 13 success criterion 4.

## Pre-probe source choices

These are the Decision 8 choices of 13-03-PLAN.md, each a RESEARCH-recommended way to keep emitted
forms small and each made before the probe, not after seeing its result:

- the conventional barrier-bearing guest: the frame buffer is painted through the cached link-time
  address, flushed with a `dcbf 0,p` loop over every 32-byte line of the back buffer, `sync` follows the
  setup writes and the flush loop, `eieio` follows the four frame-address register writes; barriers are
  unconditional because the pinned argv takes no `-D`;
- two separate frame arrays instead of index scaling;
- literal palette words instead of packing math;
- volatile word fill loops instead of byte or halfword copies;
- 32-bit low time-base read only (no 64-bit counter read);
- no floating types;
- no 64-bit multiply, divide or modulo and no variable 64-bit shifts;
- no struct copies;
- every register index, status bit and the window base is a labeled PLACEHOLDER; Phase 14 VI-01
  supplies the literal table.

The draft is original, freestanding C with only `<stdint.h>`; no libogc, SDK or vendor header text.

## Deciding variant

The deciding variant is the initial `fixtures/vi-probe/vi_guest.c` with SHA-256
`142ba33edea0b0f89987d77610d7dfcba1b96c3d58a8933f91e0804fc925b265` (the single line above). It is the
source from which Phase 15 admission starts. If Phase 15 changes the guest source in any way (a different
loop shape, an uncached alias, another barrier placement, different register accesses), it must re-probe
with `tools/probe_vi.py` and the pinned producer rather than rely on this decision, because the total bound
has no margin.

## Probe results

Commit `a9f1579` holds the sources, the linked product and the report. Linked product: 1356 bytes,
four `PT_LOAD` segments, 105 text words. Frozen counting rule applied to the report:

| Form | Encoding key | Count | Class |
|------|--------------|-------|-------|
| andi. | 28 | 3 | new |
| stbx | 31/215.rc0 | 1 | new |
| cmpl | 31/32.rc0.crfnz0.l0 | 1 | new |
| subf | 31/40.oe0.rc0 | 1 | new |
| or | 31/444.rc0 | 5 | new |
| lwzux | 31/55.rc0 | 1 | new |
| stb | 38 | 1 | new |
| lhz | 40 | 2 | new |
| sth | 44 | 10 | new |
| sync | 31/598.rc0 | 2 | no-op-class |
| eieio | 31/854.rc0 | 1 | no-op-class |
| dcbf | 31/86.rc0 | 1 | no-op-class |
| mfspr(268) | 31/339.rc0.spr268 | 2 | time-base-phase-14 |
| cmpli | 10.crfnz0.res0.l0 | 1 | existing |
| addi | 14 | 22 | existing |
| addis | 15 | 10 | existing |
| bc | 16.bo12.aa0.lk0 | 1 | existing |
| bc | 16.bo16.aa0.lk0 | 5 | existing |
| bc | 16.bo4.aa0.lk0 | 3 | existing |
| b | 18.aa0.lk0 | 3 | existing |
| bl | 18.aa0.lk1 | 1 | existing |
| bclr | 19/16.lk0.bo20 | 1 | existing |
| rlwinm | 21.rc0 | 3 | existing |
| ori | 24 | 3 | existing |
| mtspr(9) | 31/467.rc0.spr9 | 5 | existing |
| lwz | 32 | 6 | existing |
| stw | 36 | 5 | existing |
| stwu | 37 | 5 | existing |

Memory-width forms in the linked text (loads, stores): 8-bit 0 and 2, 16-bit 2 and 10, 32-bit 7 and 10.
Barrier words: sync 2, eieio 1, dcbf 1, isync 0. Aliases collapse by encoding key as the counting rule
requires (the `or` row includes `mr`, the `cmpl` row includes `cmplw`, the `subf` row includes `sub`).

## Hard-zero checks

| Check | Value |
|-------|-------|
| FPU opcodes (`fpu_opcodes`) | none (0) |
| Undefined symbols (`undefined_symbols`, from the linked ELF) | none (0) |
| Unclassified words (`unclassified`) | none (0) |
| `elf_linked` | true |
| `loader_compatible` (PT_LOAD alignment rule of `src/elf.c`) | true |
| `cut_verdict` / `cut_failed_bounds` | within-cut / none |

No compiler-runtime helper was linked, so the helper-symbol failure branch of the probe (`elf_linked: false`)
did not occur.

## Iterations

| Iteration | Report sha256 | Semantic | Total | Barriers (sync/eieio/dcbf/isync) | Notes |
|-----------|---------------|----------|-------|----------------------------------|-------|
| Initial probe (commit `a9f1579`) | `2cae72ac45c42a9c6671de8ebb9b0607f27a4f9636fc47451f35f6507aa4e238` | 9 | 12 | 2 / 1 / 1 / 0 | within-cut; deciding |
| Constrained re-probe | not run | n/a | n/a | n/a | not needed; no responsible constructs to name |

The probe was committed before any constraint was considered, and no constraint was applied.

## Implement list

Plans 13-04 and 13-05 implement every counted new form of the final probe (13-02 Decision 7, within-cut
branch), and nothing else. Nine forms with semantics: `andi.`, `stbx`, `cmpl`, `subf`, `or`, `lwzux`, `stb`,
`lhz`, `sth`. Three no-op-class forms: `sync`, `eieio`, `dcbf`. The time-base read is not on the list
(Decision 3); it stays refused until Phase 14 TIME-02. The machine-readable list is the single
`**Implement:**` line above.

## Consequences

- **Phase 13 plans 13-04 and 13-05:** implement exactly the Implement list. No form outside the list is
  added (for example no carry, divide, FPU or further load/store forms).
- **Phase 14 TIME-02:** the pinned producer spells the low time-base read as `mfspr` XO 339 with SPR 268
  (words `7c0c42a6` and `7fcc42a6`), not as `mftb` XO 371. Phase 14 must therefore accept `mfspr` XO 339 with
  SPR/TBR 268 and 269 and the ISA-named `mftb` XO 371 with TBR 268 and 269 (the four encodings pinned by
  13-04). This is a 0.17.1 / Clang 22.1.8 observation for this one source, not a general claim.
- **Phase 15 loader:** `loader_compatible` is true for the deciding draft. The 32-byte aligned frame segment
  satisfies the `p_align` rule of `src/elf.c` at its linked file offset; that holds for this linked layout
  and is re-measured by any re-probe. It mirrors only the PT_LOAD alignment rule and is not a full loader
  acceptance claim.
- **Phase 15 admission:** starts from the deciding source digest in the frontmatter. The draft only decodes
  and counts instruction forms; nothing ran it, and its VI indices are placeholders.
- ROADMAP.md and REQUIREMENTS.md are unchanged by this outcome: scanout stays in Phase 15.
