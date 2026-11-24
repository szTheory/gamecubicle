---
phase: 13-seams-benchmark-and-measured-forms
plan: "04"
subsystem: interpreter-core
tags: [portable-c, powerpc-integer-forms, independent-vectors, isa-reference, gate-enrollment, refusal-contracts]

requires:
  - phase: 13-seams-benchmark-and-measured-forms
    provides: 13-01 mem_read32/mem_write32 accessor seam and the homebrew family predicate
  - phase: 13-seams-benchmark-and-measured-forms
    provides: 13-03 gate decision whose single Implement line is the complete list of forms (twelve forms plus the refused time-base words)
provides:
  - lhz, stb, sth, stbx, lwzux, andi., cmpl, subf, or, sync, eieio and dcbf in step(), gated by the homebrew family and refused on the synthetic profile
  - mem_read16, mem_write16, mem_write8 and mem_probe accessors, each with a separate non-inlined slow path
  - tests/forms_api.c with twelve named cases, 224 ISA-derived vectors and a strict JSON inventory plus --wrong-result control
  - tools/forms_reference.py, a stdlib ISA pseudo-code port that re-derives every tagged literal (--check, --self-test), outside the canonical gate
  - forms_api enrolled in the canonical normal and sanitizer gates and the standalone package proof, with fixtures/original-sum.json re-admitted (source_sha256 only)
affects: [13-05, 14-time-and-mmio, 15-vi-scanout]

# Actuals (#2632): chars/4 over the added lines of the four production commits (src, tests, tools, CMake, admission)
actuals:
  tokens: 24700
  tasks: 3
  commits: 4
plan_head_before: 1dbaa9207bb3936e10f601a303eb21e410bc2d0b
plan_head_after: 0707d345cd2d4ea814b5e22dfc2c0d9504c9341a

tech-stack:
  added: []
  patterns:
    - "Every semantic expected value is a C literal tagged with a ref id; a separate Python ISA port derives each id and --check fails on any changed, missing, duplicated or unknown tag"
    - "Single-bit refusal masks: one tagged reserved/unsupported-bit mask per form, every bit flipped and required to refuse with state intact, sticky and identical after reset"
    - "Refuse, then EA, then access, then destination; update registers and CR change only after the access succeeded"

key-files:
  created:
    - tests/forms_api.c
    - tools/forms_reference.py
  modified:
    - src/machine.c
    - CMakeLists.txt
    - tools/check.py
    - tools/package_check.py
    - fixtures/original-sum.json

key-decisions:
  - "Exactly the Implement-line forms were added; carry, divide, XER and every neighbouring load/store/logical encoding stay refused, and forty neighbouring encodings are pinned as refused"
  - "Halfword and word accesses require natural alignment, byte accesses none; all alignment and mapping refusals go through the accessor slow paths (project policy, mirrors the existing word rule)"
  - "lwzux refuses RA=0 and RA=RD before the EA is computed and updates RA only after the load succeeded; stbx and lwzux refuse bit 31"
  - "sync and eieio retire as no-ops only as the exact words 0x7C0004AC and 0x7C0006AC; dcbf requires zero reserved fields and one mapped byte at (RA|0)+RB, otherwise GC_MEMORY_FAULT, and changes no data"
  - "andi. always records CR0 with SO zero; cmpl is CR0-only (crfD, L, reserved bit and bit 31 refuse); subf and or match the low 11 bits so OE and Rc refuse"
  - "The four time-base words (mfspr XO 339 and mftb XO 371 for TBR 268/269) stay refused on both profiles; value semantics are Phase 14 TIME-02, recorded as the SC4 exception in the gate decision"
  - "No carry form is on the Implement line, so no internal XER[CA] field was added and gc_registers stays 136 bytes"

patterns-established:
  - "A reference script outside the canonical gate (tools/forms_reference.py) is the committed derivation behind test literals; check.py never references it"
  - "Set-up registers for a vector come from lis/ori words composed in the test; only the instruction under test is a tagged literal"
  - "Refusal checks compare full RAM against the loaded image (zeros plus text and data) rather than a machine snapshot, so the expected state is not read back from the machine under test"

requirements-completed: [FORM-01]

coverage:
  - id: D1
    description: "Memory forms lhz, stb, sth, stbx, lwzux execute through the accessors with ISA-derived vectors for operands, aliasing, RA=0 base, EA wrap and RAM edges; refusals preserve state"
    requirement: FORM-01
    verification:
      - kind: integration
        ref: "ctest -R forms_api (normal and ASan/UBSan): forms_byte_half_loads, forms_byte_half_stores, forms_update_indexed, forms_memory_edges, forms_memory_refusals all passed with nonzero checks"
        status: pass
      - kind: other
        ref: "python3 -I tools/forms_reference.py --check tests/forms_api.c prints FORMS_REF_PASS vectors=224 tags=651"
        status: pass
    human_judgment: false
  - id: D2
    description: "Non-memory forms andi., cmpl, subf, or, sync, eieio, dcbf with operand, aliasing, CR0 and barrier vectors; Rc, OE, reserved-bit, crfD, L and unmapped-EA variants refused"
    requirement: FORM-01
    verification:
      - kind: integration
        ref: "ctest -R forms_api: forms_logical, forms_arithmetic, forms_compare_record, forms_barriers, forms_nonmemory_refusals passed"
        status: pass
      - kind: other
        ref: "44 scratch mutation probes over stb/sth/stbx/lwzux and the non-memory forms with their family gating, all 44 detected (plus 6 of 7 lhz probes; the seventh is an equivalent mutant)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Synthetic profile refuses every new word and variant; the four time-base encodings stay refused on both profiles; forty unlisted neighbouring forms stay refused"
    requirement: FORM-01
    verification:
      - kind: integration
        ref: "forms_api cases forms_synthetic_refused and forms_time_base_refused; forms_nonmemory_refusals neighbour pins"
        status: pass
    human_judgment: false
  - id: D4
    description: "forms_api is a mandatory, exactly-inventoried, negatively controlled part of both canonical gates and the package proof, with producer evidence binding and stale/missing probes; admission diff is source_sha256 only"
    requirement: FORM-01
    verification:
      - kind: integration
        ref: "python3 tools/check.py --build-dir build and --build-dir build-sanitizers --sanitizers: status passed, nine CTest names, forms_cases 12 in each receipt"
        status: pass
      - kind: other
        ref: "git diff of fixtures/original-sum.json against BASE_REV contains only the source_sha256 line; normalized receipts equal the pre-seam baseline"
        status: pass
    human_judgment: false

duration: 10min
completed: 2026-11-24
status: complete
---

# Phase 13 Plan 04: Measured forms with independent vectors and gate enrollment Summary

**The twelve Implement-line forms run on the homebrew profile through four new accessors, proven by 224 ISA-derived vectors whose literals are re-derived by a separate Python port of the PEM pseudo-code, refused on the synthetic profile, and enrolled as an exactly-inventoried forms_api case set in both canonical gates and the package proof.**

## Performance

- **Duration:** 10 min (start 2026-11-24T03:31:27Z, canonical gates green 2026-11-24T03:41Z)
- **Tasks:** 3 (one tracer, two auto)
- **Commits:** 4 production commits (Task 3 is two commits: forms, then the single batched enrollment)
- **Files modified:** 7 (2 created, 5 modified)

## Accomplishments

- **Forms (FORM-01):** `src/machine.c` gained `lhz`, `stb`, `sth`, `stbx`, `lwzux`, `andi.`, `cmpl`, `subf`, `or`, `sync`, `eieio` and `dcbf`, each gated by the precomputed family flag, validated before any write, and nothing else. `GC_PROFILE_HOMEBREW` still occurs once, the public header and capability values (7 and 1543) are unchanged, and `gc_registers` stays 136 bytes (no carry form was probed, so no internal XER[CA]).
- **Independent vectors:** `tests/forms_api.c` runs 12 named cases (no `forms_carry`: no carry form is on the Implement line). Every instruction word under test and every semantic expectation (inputs, outputs, CR, memory words, EA outcomes, refusal stops, single-bit refusal masks, time-base and neighbour words) is a literal tagged with a `ref` id. `tools/forms_reference.py` is a separate stdlib port of the PEM pseudo-code and MPC750UM field layouts (IBM bit numbering, Python integers, no code or output shared with the core). `--check tests/forms_api.c` re-derived all 651 tags (`FORMS_REF_PASS vectors=224 tags=651`); `--self-test` proves a changed literal (MISMATCH), a missing tag (MISSING), an unknown tag (UNKNOWN) and a duplicated tag are caught, and replays 13 manual-quoted known answers against the evaluator.
- **Refusal contract (T-13-16, T-13-17):** for every refusal variant the run asserts stop, retired 0, PC, the faulting word, unchanged GPR/CR/LR/CTR and RAM (full 24 MiB compare against the loaded image), a sticky second advance, and identical behaviour after `gc_reset`. Memory-edge faults cover 13 boundary addresses times 6 memory-touching forms (first byte, last byte/halfword/word, past end, below RAM, EA wrap, misaligned mapped addresses) plus RA=0 base with `d=0x7FFF` and `-1` while r0 holds a mapped address, to catch a base that wrongly reads r0.
- **Time base (SC4 exception):** `0x7C6C42A6`, `0x7C6D42A6`, `0x7C6C42E6`, `0x7C6D42E6` are refused with full state unchanged on both profiles; the reference composes each from its fields and classifies it (mfspr/mftb, TBL/TBU). No time-base semantics were added.
- **Gate enrollment (T-13-19, T-13-20):** one batched edit of `tools/check.py` and `tools/package_check.py` added `forms_api` to `CTEST_REQUIRED`, the exact `FORMS_REQUIRED` twelve-name set with `validate_report`/`report_controls`, a forms wrong-result control with its exact marker, sanitizer link evidence, producer-evidence source and artifact binding with stale/missing probes (source, binary), and `forms_cases` in the receipt. `python3 tools/check.py --admit` changed only `source_sha256`. Both canonical gates passed (nine CTest tests; `forms_cases` 12 in each receipt); the normalized receipts equal the pre-seam baseline except `forms_cases` and the archive digest. No Phase 13 local tool, probe fixture or the reference script is referenced by `check.py`.

## Task Commits

1. **Task 1: First gated memory form end to end (tracer)** - `6b062f4` (feat). Tracer gate re-ran `<verify>` end to end in auto mode: all four commands passed, logged `Tracer verified end-to-end - expanding`.
2. **Task 2: Remaining memory forms** - `8994c96` (feat)
3. **Task 3: Non-memory forms** - `009b885` (feat)
4. **Task 3 final step: batched gate enrollment and re-admission** - `0707d34` (test)

**Plan metadata:** committed with this SUMMARY (docs: complete plan).

## Files Created/Modified

- `src/machine.c` - twelve new step() forms, `mem_read16`, `mem_write16`, `mem_write8`, `mem_probe` with slow paths
- `tests/forms_api.c` - vector tables, edge matrix, refusal machinery, synthetic and time-base pins, strict JSON inventory, `--wrong-result`
- `tools/forms_reference.py` - ISA pseudo-code port, vector definitions, `--check`, `--self-test`
- `CMakeLists.txt` - forms_api executable, test (timeout 10), sanitizer compile and link options
- `tools/check.py`, `tools/package_check.py` - enrollment; `fixtures/original-sum.json` - re-recorded `source_sha256`

## Decisions Made

See `key-decisions`. Ratified Decisions A2 (halfword alignment), A3 (not exercised: no divide form), A4/dcbf (EA validation) and the update-form rules of the plan were applied as written. `mem_probe` is a fourth accessor (one mapped byte, no transfer) so a future window decode for dcbf lands in the same seam as data accesses.

## Deviations from Plan

None that change the plan's contract. Choices within the plan's discretion, recorded for the reviewer:

- **Set-up words are composed, not literal.** The instruction under test is always a tagged literal, but registers are loaded by `lis`/`ori` words built in the test (`prologue`), and CR0 by one `cmpwi` on r31. These existing forms are validated by earlier phases and each vector asserts the exact pre-state before the instruction runs. A hand-written literal prologue per vector would have added several hundred untagged words with no independence gain.
- **Test tables were generated from the reference tables.** A throwaway scratch generator (not committed) printed the C tables from `tools/forms_reference.py` so literals and tags cannot drift by typing; `--check` then re-proves equality from the committed files alone. All 152 composed words were cross-checked against `llvm-mc -triple=powerpc -mcpu=750 -show-encoding` (LLVM 21.1.8): 150 matched; the two `mftb` words differ by design (LLVM assembles `mftb` as `mfspr`, XO 339, instead of the ISA's XO 371), the alias recorded in 13-RESEARCH Pitfall 4. The MPC750UM Table A-1 rows were compared in research; no PDF was re-read this session.
- **Forty unlisted neighbouring encodings are pinned as refused** (lbz, lha, lhzu, stbu, sthu, lbzx, lhzx, stwx, update/indexed siblings, byte-reverse, and/xor/nor, extsb/extsh/cntlzw, shifts, neg, carry arithmetic, mullw, divwu, cmp, andis., xori, mulli, subfic, isync, icbi). This is beyond the plan text; it makes "only Implement-line forms were added" a pinned property instead of a claim.
- **Task 3 is two commits** (forms, then the single `check.py` edit with `--admit`), as the plan's final-step wording describes. The canonical gates were not run between the Task 1 and enrollment commits.
- **Runtime cost:** forms_api runs in 0.09 s (normal) and 0.8 s (sanitizers), so the plan's 10 s timeout is kept.

## Issues Encountered

- A defect in the first generation of the reference script (`derive_vec` stored the data word into a throwaway copy of the state, so every expected output was zero) was caught immediately by the runtime test, which disagreed with the independently derived literals while the emulator was right. It was fixed before any commit; the committed script and tables are consistent. This is the intended two-way check working: the emulator cannot pass by agreeing with a faulty reference.
- One mutation was an equivalent mutant: widening the `lhz` window from 2 bytes to 1 cannot change behaviour while the alignment rule rejects the only odd edge address; no test gap.

## Evidence

- Mutation probes (scratch copies of `src/machine.c`, not committed): 7 for lhz (6 detected, 1 equivalent), 17 for stb/sth/stbx/lwzux, 27 for the non-memory forms and their family gating, including a mutant that implements one time-base word; every non-equivalent mutant failed `forms_api`.
- Quick set: forms_api, native_api, homebrew_api, allocation_api, compiled_api, surface_api, harness_controls pass (`Total Tests: 7`); sanitizer forms_api passes with `-fno-sanitize-recover=all`.
- Admission diff, FORMS_REQUIRED equals the executed case names, and the no-local-tool grep over `tools/check.py` all passed as specified in Task 3.

## Known Stubs

None. No placeholder values, empty data sources or hard-coded UI data in the created or modified files.

## Threat Flags

None. No new network endpoint, auth path, file-access pattern or trust-boundary schema was introduced; the reference script only reads the C file named on its command line.

## Next Phase Readiness

13-05 documents the forms and policies, records lessons and closes the validation record. Requirement FORM-01 is shared with 13-05, so it is marked complete only after 13-05's SUMMARY exists. Phase 14 TIME-02 must accept `mfspr` XO 339 and `mftb` XO 371 for TBR 268/269; the four refusal pins and their field-composed classification vectors are the starting point and will need updating on purpose.

## Self-Check: PASSED

- Created files exist: tests/forms_api.c, tools/forms_reference.py.
- Commits reachable from HEAD: 6b062f4, 8994c96, 009b885, 0707d34.
- Canonical gates: normal and sanitizer receipts `status: passed`, `forms_cases` 12.
