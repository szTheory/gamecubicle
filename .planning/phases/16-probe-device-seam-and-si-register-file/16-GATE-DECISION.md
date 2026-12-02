---
phase: 16
gate: SEAM-02
date: 2026-12-01
outcome: within-cut
probe_report_sha256: d4a2161611a6a2cdf41e5e1553885ff576b215599985b72d5788a02f2cc8ad9f
initial_probe_report_sha256: fa67cbc886408589455a373d10a18eea1392076d7b28a93c6947a6d1edc81113
probe_elf_sha256: 8b866709c3c75076d06c7fff2fe4194166f592ef88f54dc964dd2fa464e8ede8
initial_probe_elf_sha256: 7f21adc3bc2ce20c044ee6bff976f3b66884ae6843d0018baaa093e841d8008b
deciding_source_sha256: 829bfe20a5a527b9d504775a4b0a70e14a686bd5d1c168d33d1371eef1eb7849
initial_source_sha256: 210bc3e541747c55e67dc6989866959b3e6878aa5ec697242984aba2fed8eb60
amended: 2026-12-02
producer: zig 0.17.1 aarch64-macos
freezing_commit: aca7212414474bb75dfd156986bcbea936c0ea9e
---
# Phase 16: SEAM-02 SI guest cut gate decision

The pinned producer (Zig 0.17.1 aarch64-macOS, Clang 22.1.8, archive authenticated by size, SHA-256
and minisign primary plus global signatures before extraction) compiled the draft final SI guest
source. The recorded probe is `fixtures/si-probe/probe-report.json`. It recomputes offline from
`fixtures/si-probe/probe.elf` (`forms_verified_by: check`, `guest_producer_invocations: 0`) and by
explicit `--rebuild` replay against the verified archive (byte-identical report and product).

All register layouts, the poll value and the drawing rules in the draft are project-defined and
"spec-derived, hardware-unverified". The probe measures compiled instruction forms only. Nothing ran
the guest, and nothing here claims hardware accuracy.

**Outcome:** within-cut

**Deciding variant:** compile 2, the amended si_guest.c 829bfe20a5a527b9d504775a4b0a70e14a686bd5d1c168d33d1371eef1eb7849
(arms OUTBUF before SIPOLL; see the amendment section at the end of this note)

**Margin:** semantic=2 total=3

## Counting rule

Fixed in `16-01-PLAN.md` (Decisions 1-4 and 9) and frozen as module constants in `tools/probe_si.py`
in commit `aca7212414474bb75dfd156986bcbea936c0ea9e` (the `freezing_commit` above). That commit
precedes every draft guest, probe report and product; the report was first committed in
`bc2ea8940f03d9d23f2d3c57c52d22cb1afb7ea1`. No refreeze occurred, so the region between the sentinel
comment lines is byte-identical at the freezing commit, at the report commit and at HEAD. Quoted from
the plan:

> 1. **Accept table.** `INTERPRETER_AT_PHASE_START` is a Python port of the acceptance conditions of
>    `step()` at revision `3795f13` for the timed windowed profile: addi, addis, ori, rlwinm Rc=0,
>    andi., lwz, stw, stwu RA!=0, stb, lhz, sth, cmpi and cmpli (crfD=0, L=0), b/bl AA=0, bc AA=0 with
>    BO 4, 12 or 16, exact blr, and under primary 31: lwzx, cmpl (crfD=0, L=0), subf OE=Rc=0, lwzux,
>    dcbf, stbx, add OE=Rc=0, or Rc=0, exact sync and eieio, exact mflr/mtlr/mtctr, and mfspr XO 339 /
>    mftb XO 371 with TBR 268 or 269.
> 2. **Counting rule.** A word is new when the table refuses it; new words group by encoding key
>    (primary, extended, Rc, OE, SPR number, crfD/L, BO). isync (19/150) is the only remaining
>    no-op-class form (counted in the total, not in the semantic count).
> 3. **Cut.** `CUT_SEMANTIC_MAX = 5`, `CUT_TOTAL_MAX = 6`; hard zeros `fpu_opcodes`,
>    `undefined_symbols`, `unclassified`; a link failure is a failed bound.
> 4. **Iteration budget.** `ITERATION_BUDGET = 3` pinned compiles (the initial honest draft plus at
>    most two constrained re-probes); outcome classes within-cut, constrained-reprobed, moved-to-v0.7.

One deliberate refinement to Decision 1 was made before the freeze, while confirming each row against
`step()`: `lwzux` is also refused when rA equals rD (the engine returns unsupported), which no mask
expresses, so the frozen region carries one extra constant, `RA_DISTINCT_FROM_RT = ('lwzux',)`. The
time-base reads are accept-table rows (four rows: mfspr and mftb, TBL and TBU); the raw words remain
an informational report field and are not counted.

## Engine differential

Throwaway driver outside the repository (not committed): one-instruction DOL per word, loaded with
`gc_load_homebrew` on `GC_PROFILE_HOMEBREW_VI`, one `gc_advance` of budget 1. A word is refused when the
engine stops with `GC_UNSUPPORTED` and zero retirements; the table must agree.

- Engine revision: `src/` and `include/` are byte-identical to `3795f13` at the phase-start commit
  `bf6a3dc`.
- Words: 184,768 distinct. A neighbour set of 184,503 words (every table row with random fills, all
  single and double bit flips of each, 40 random words per primary opcode, every extended opcode times
  Rc for primaries 31, 19, 16 and 18, every SPR number for mfspr, mftb and mtspr, 30,000 random
  words, and exact barrier and blr neighbours) was run before the freezing commit. The 272 distinct
  text words of the deciding compile were run after it (seven are in both sets).
- Mismatches: 0 (128,208 refused in the neighbour set).

## Iterations

| Compile | Source sha256 | Report sha256 | Semantic | Total | Verdict |
|---------|---------------|---------------|----------|-------|---------|
| 1 (initial) | `210bc3e541747c55e67dc6989866959b3e6878aa5ec697242984aba2fed8eb60` | `fa67cbc886408589455a373d10a18eea1392076d7b28a93c6947a6d1edc81113` | 3 | 3 | within-cut (superseded: never armed OUTBUF) |
| 2 (OUTBUF-arming correctness re-probe, deciding) | `829bfe20a5a527b9d504775a4b0a70e14a686bd5d1c168d33d1371eef1eb7849` | `d4a2161611a6a2cdf41e5e1553885ff576b215599985b72d5788a02f2cc8ad9f` | 3 | 3 | within-cut |
| 3 (constrained re-probe) | not run | n/a | n/a | n/a | not needed |

The source was written to the discipline in its header comment and compiled once. No unpinned or
scratch compile of any draft preceded it. A `--rebuild` replay of compile 1 reproduced the report and
the product byte for byte; it is a determinism check, not an iteration.

## Hard-zero checks

| Check | Value |
|-------|-------|
| FPU opcodes (`fpu_opcodes`) | none |
| Undefined symbols (`undefined_symbols`, from the linked ELF) | none, so no compiler-runtime helper call |
| Unclassified words (`unclassified`) | none |
| `elf_linked` | true |
| `loader_compatible` | true |
| `cut_verdict` / `cut_failed_bounds` | within-cut / none |

## Volatile-MMIO output (Decision 6)

Recorded as the report's memory-width census plus the empty helper list. Linked text: 348 words.

| Width | Loads | Stores |
|-------|-------|--------|
| 8-bit | 0 | 0 |
| 16-bit | 0 | 9 |
| 32-bit | 22 | 89 |

Every 16-bit form is video-register code. The nine halfword stores are the four setup stores in
`si_main` (frame-wrap line target high and low halves, stride, enable), the four base-register halves
in `flip`, and the one acknowledge store in `wait_wrap`. No byte or halfword form touches the SI block
or a frame buffer: all SI accesses and all buffer stores are 32-bit words through fixed constant
pointers, and the buffers are fixed-address pointers, not arrays. SI traffic is 32-bit only.

## Implement list

Forms the deciding draft needs that `step()` refuses at the phase-start revision (all three are
semantic, none is no-op-class):

| Form | Encoding key | Words | Where it comes from |
|------|--------------|-------|---------------------|
| bclr (conditional, BO 12) | 19/16.lk0.bo12 | 1 | an early conditional return in one helper |
| rlwimi | 20.rc0 | 4 | a bit merge in the drawing helper |
| stwux | 31/183.rc0 | 1 | a pointer-update store in the block fill |

Phase 16 implements none of them: its hand-assembled vectors use only existing forms
(`lwz`, `stw`, `lwzx`, `lwzux`, `addi`, `ori`, `addis`, `b`). Phase 18 owns them under GUEST-01, and a
later change of the guest source may change this list (see Consequences).

## Consequences

- **Compiled guest stays in v0.6.** ROADMAP.md, REQUIREMENTS.md and the consumer `--pad` route are
  unchanged by this outcome: GUEST-01, GUEST-02 and PKG-01 remain in Phase 18.
- **Phase 18 admission** must assert that the admitted source digest equals `deciding_source_sha256`
  above, or re-probe with `tools/probe_si.py` and the pinned producer before admission. Any source
  edit, including a comment-only edit that changes the digest, voids this decision's digest binding.
  The margin is small in absolute terms (three forms of five), but a code edit can change forms, so
  re-probe rather than reason about it.
- **Phase 17** models the guest from the algorithm stated in the header comment of
  `fixtures/si-probe/si_guest.c`, not from the compiled code.
- **The hand-assembled word-vector double** remains the SI evidence in every outcome.
- **Loader:** `loader_compatible` is true for this linked layout; that mirrors only the PT_LOAD
  alignment rule of `src/elf.c` and is not a loader acceptance claim.

## Amendment 2026-12-02: OUTBUF arming re-probe (compile 2 of 3)

**Defect.** The compile-1 draft never wrote a poll command to a port's output register before storing the poll word
to the SI poll register. The output register resets to 0 and the poll path accepts only command 0x40 with mode 3, so
every poll was refused, the read-status bit never set and the guest would have ignored every pad. The Phase 18 tape
would have been vacuous. The 18-01 executor found it by a read-only model check of the draft.

**Change.** In `si_main`, four lines `port_stop(PORT0);` to `port_stop(PORT3);` now precede the SIPOLL store, and the
header comment's step 2 is rewritten as "Arming and polling" (output word 0x00400300, the mode-3 poll command with a
zero motor byte, written to each port with the write request, then the poll word). `port_stop` is an existing
noinline helper. No other code line changed. This is an owner-authorized routine scope fix (Phase 18 CONTEXT
Amendment, execution finding 2026-12-02), and it is compile 2 of 3.

**Commits.** The source-and-report commit is `50bb4070463e9ef2c44aa08ff80a23558515822f`: amended source, compile-2 report, compile-2 ELF and the three
updated front-matter pins in one atomic commit, because `--check` reads all three pins (WR-01) and every split fails
the canonical lane. This amendment commit comes strictly after it and cites its hash, which only exists once that
commit does. Both are strictly after the freezing commit `aca7212414474bb75dfd156986bcbea936c0ea9e`.

**Digests.**

| Item | Compile 1 | Compile 2 (deciding) |
|------|-----------|----------------------|
| si_guest.c | `210bc3e541747c55e67dc6989866959b3e6878aa5ec697242984aba2fed8eb60` | `829bfe20a5a527b9d504775a4b0a70e14a686bd5d1c168d33d1371eef1eb7849` |
| probe-report.json | `fa67cbc886408589455a373d10a18eea1392076d7b28a93c6947a6d1edc81113` | `d4a2161611a6a2cdf41e5e1553885ff576b215599985b72d5788a02f2cc8ad9f` |
| probe.elf | `7f21adc3bc2ce20c044ee6bff976f3b66884ae6843d0018baaa093e841d8008b` | `8b866709c3c75076d06c7fff2fe4194166f592ef88f54dc964dd2fa464e8ede8` |

**Result.** Cut verdict within-cut, no failed bound. New forms are the same three (19/16.lk0.bo12, 20.rc0,
31/183.rc0), new_form_count 3 and new_form_count_semantic 3, margins semantic=2 total=3 (unchanged). Hard zeros stay
none (no FPU opcode, no undefined symbol, no unclassified word); `elf_linked` and `loader_compatible` are true.
`text_words` grew from 348 to 357. The memory-width census is unchanged (8-bit 0 loads and 0 stores; 16-bit 0 loads and
9 stores; 32-bit 22 loads and 89 stores). The implement list keeps its three forms; only the rlwimi word count changed
(2 to 4).

**Refused-word change.** The compile-1 refused set 0x4d820020, 0x53a30774, 0x53a307b6, 0x7c83396e grew to six words:
0x4d820020, 0x53a30774, 0x53a307b6, 0x53c30774, 0x53c307b6, 0x7c83396e. The two extra words are the rS r30 variants
of the two rlwimi words (a register-allocation shift, no new encoding key). They are accepted under the relaxed stop
rule of the Phase 18 CONTEXT Amendment (execution finding 2): same forms and counts, every refused word equal to a
compile-1 refused word modulo register fields (rS and rA for primaries 20 and 21, rS, rA and rB for primary 31).

**Budget position.** Compile 2 was consumed by the first 18-00 attempt; its preserved outputs were copied without
regeneration after SHA-256 checks, so one compile left and no further compile was used by this amendment. A later
`--rebuild` replay is a determinism check, not an iteration. `tools/probe_si.py` is unchanged: the frozen region is
byte-identical to freezing commit aca7212414474bb75dfd156986bcbea936c0ea9e and the report's counting rule digest equals it.

**Engine differential.** Not re-run. Code observation: the two new words have primary opcode 20 and `step()` in
`src/machine.c` at the phase base has no `case 20`, so the engine refuses every primary-20 word; the Phase 16
neighbour set already included random primary-20 words with zero mismatches.

**Outcome class.** The class stays within-cut. `constrained-reprobed` is the class reached by constraining the source
after a cut overrun (16-01 Decision 4); compile 1 was within the cut and compile 2 is a correctness amendment that is
also within the cut. Both classes map to the same canonical verdict.

Nothing ran the guest, and nothing here claims hardware accuracy.
