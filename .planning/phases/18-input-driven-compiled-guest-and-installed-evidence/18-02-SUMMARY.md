---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "02"
subsystem: interpreter
tags: [interpreter, bclr, rlwimi, stwux, forms-reference, refusal-neighbours]
status: complete
requires: ["18-01"]
provides:
  - "src/machine.c: stwux (case 31), rlwimi (case 20) and conditional bclr BO 12 (case 19) as general field-decoded encodings"
  - "static rotate_and_mask helper shared by rlwinm and rlwimi"
  - "tools/forms_reference.py: independent semantics, branch vector type, vectors, known answers and nine refusal neighbours for the three forms"
  - "tests/forms_api.c: tagged vectors and refusals inside the same twelve enrolled cases"
key-files:
  modified:
    - src/machine.c
    - tools/forms_reference.py
    - tests/forms_api.c
decisions:
  - "Neighbours that now decode (stwux. and stwux with RA 0) are checked as 'executes as unsupported' in the reference, not as 'decode returns None'"
  - "Branch vectors carry a tagged in.pc: the C test asserts the branch address, so the reference may state pc+4 for the fall-through without knowing the prologue"
  - "stwux gets no edge-matrix row (edge_run's store check is byte/half only); first word, last word, misaligned, wrap, past-end and below-RAM vectors cover the window instead"
actuals:
  tokens: 8200
  tasks: 3
  commits: 3
plan_head_before: 539a49fce902ca331b9bbec6115b0e3baaae4365
plan_head_after: c9255237a74b56299286e3582e6e1115dab36046
completed: 2026-12-02
---

# Phase 18 Plan 02: Three interpreter forms Summary

The interpreter now executes conditional `bclr` BO 12, `rlwimi` (Rc 0) and `stwux` (Rc 0, RA != 0) on the homebrew-family profiles, each decoded from its instruction fields, so the six words the compile-2 guest was refused on (0x4d820020, 0x53a30774, 0x53a307b6, 0x53c30774, 0x53c307b6, 0x7c83396e) now execute instead of stopping. Each form has independent vectors from the PowerPC manual pseudo-code and tagged refusal neighbours; nothing in the interpreter compares against a compiled guest word.

## Commits

| Task | Commit | Subject |
|------|--------|---------|
| 1 (tracer) | b72d2a9 | feat(18-02): stwux as a general form with independent vectors, neighbour moved from refusal to vector |
| 2 | 2734501 | feat(18-02): rlwimi and conditional bclr BO 12 as general forms with independent vectors |
| 3 | c925523 | test(18-02): refusal neighbours for the three forms, synthetic refusal and mask forms |

Only src/machine.c, tools/forms_reference.py and tests/forms_api.c changed. tools/probe_si.py, src/si.h, src/vi.h, tools/check.py, fixtures/original-sum.json and fixtures/si-probe are unchanged since the phase base (the latest commit touching fixtures/si-probe is the 18-00 commit).

## Counts

| Item | Phase base | After |
|------|-----------|-------|
| `forms_reference.py --check` vectors | 224 | 275 |
| tags | 651 | 902 |
| self-test known answers | 13 | 20 (self-test cases 4) |
| `forms_api` cases | 12 | 12 (names unchanged) |
| `ref:stwux_` tag occurrences | 0 | 93 |
| `ref:rlwimi_` tag occurrences | 0 | 77 (13 vectors) |
| `ref:bclr_` tag occurrences | 0 | 65 (13 branch vectors) |

- Vectors added: 8 stwux (basic, RS = RA stores the old RA, RS = RB, RA = RB, registers 20/21/22 with a wrapping RA+RB sum, RS r0, first word, last word), 4 stwux fault refusals (misaligned, wrap, past end, below RAM), 13 rlwimi (SH 0 and 31, MB == ME, MB == ME+1 full mask, wrap, bits outside the mask kept, registers 20/21, RS == RA, RA = r0 as a register rather than zero, and the four compiled words in separate vectors), 13 bclr (BI 0, 1, 2 taken and not taken, BI 3, 4 and 31 never set, LR low bits cleared, LR 0, LR all ones), three mask forms (stwux, rlwimi Rc bit; bclr BO, reserved, BH and LK bits).
- Known answers (hand-computed, in a comment of the reference): rlwimi 0x53a30774 with rS r29 RS 0x13579BC7, RA 0xFEDCBA98 gives 0x13579BDF (mask 0xFFFFFFE7); 0x53a307b6 with RS 0x2468ACE0, RA 0xFEDCBA9F gives 0x2468ACEC (mask 0xFFFFFFF3); 0x53c30774 (rS r30) RS 0x3C96E1A5, RA 0x71B8D2F9 gives 0x3C96E1BD; 0x53c307b6 (rS r30) RS 0xC3E16930, RA 0x0F1E2D3F gives 0xC3E1693C; bclr 0x4d820020 with CR0 EQ and LR 0x80003207 branches to 0x80003204, with CR0 LT falls through; plus one stwux answer (stwux 4,4,5 stores the old r4). Each answer shares only the word with its vector; the register values differ per variant so the r29 and r30 variants are checked independently.

## Refusal neighbours

Tagged in both files: `neighbor_bclr_bo4` (0x4c820020), `neighbor_bclr_lk1` (0x4d820021), `neighbor_bcctr` (0x4d820420), `neighbor_rlwimi_rc1` (0x53a307b7), `neighbor_bclr_bo16` (0x4e020020), `neighbor_bclr_bo18` (0x4e420020), `neighbor_bclr_bo13` (0x4da20020), `neighbor_bclr_bo15` (0x4de20020), `neighbor_bclr_bh1` (0x4d820820), `neighbor_stwux_rc1` (0x7c83396f) and `neighbor_stwux_ra0`. The old plain `stwux 3,4,5` neighbour and its test entry left both refusal lists in the commit that implements stwux (b72d2a9, which also changes src/machine.c). Every vector, branch and neighbour word is also refused on the synthetic profile (`forms_synthetic_refused`). `compiled_api` still passes, so bclrl 0x4e800021 and bcctr 0x4e800420 stay refused.

## Helper refactor and guard

The rotate and mask lines of `rlwinm` moved into the static `rotate_and_mask` helper shared with `rlwimi`. No exported symbol changed. Guards: `compiled_api` (all cases pass) and the existing rlwinm vectors of `forms_api` and the guest probes, all green in the normal and sanitizer lanes. The base exported-symbol list for the 18-11 check is at build-phase18/symbols-base.txt (22 names; the macOS `nm` prefix is an underscore, so `_gc_set_pad_port` is present).

## Negative controls (executed)

Each mutated src/machine.c was rebuilt, run and restored (touch, wait, rebuild):

- stwux updating RA before the store: `forms_update_indexed` and `forms_memory_refusals` fail (RS = RA vector, RA-unchanged-on-fault refusals).
- rlwimi without preserving the bits outside the mask: `forms_logical` fails.
- rlwimi accepting only rS r29: `forms_logical` fails (r30 variants and other registers).
- bclr reading a fixed CR bit instead of BI: `forms_compare_record` fails.
- bclr mask admitting LK, or admitting a changed BO: `forms_nonmemory_refusals` fails.

## Lane results

- Normal lane (`tools/check.py --build-dir build`), receipt build-phase18/18-02-t3-normal.json (copy of build/check-report.json): status passed, sanitizers false, forms_cases 12, si_stages_landed [16a, 16b, 17], forms_reference check_vectors 275, check_tags 902, self_test_known_answers 20, total 16.6 s wall, host load average about 5.4 (the lane was 11.3 to 12.1 s at earlier plans under load about 4.3 to 7.5).
- Sanitizer lane (`--sanitizers`, log build-phase18/18-02-t3-san.log): passed, 11.9 s wall, load average about 4.9.
- `forms_api` in the build and build-sanitizers trees: twelve passed cases with checks in each.

## Deviations from Plan

### Plan verify defect (corrected equivalent run, no tool altered)

**1. [Task 1 verify] Over-broad neighbour grep.** The pattern `grep -c '"stwux", "stwux 3,4,5"' tools/forms_reference.py` is meant to prove the old neighbour entry is gone, but it also matches the plan-required stwux mask form `("stwux", "stwux 3,4,5", stwux(3, 4, 5), [31])`, so the command as written exits 1 after a correct implementation. I ran the equivalent that matches only the neighbour entry's body, `grep -c 'x_form(31, 3, 4, 5, 183)'` (0 after the change; 1 at the phase base), and every other clause as written; the command then exited 0. Nothing in tools or tests was edited to satisfy the grep. Tasks 2 and 3 verifies passed as written.

### Design choices within the plan (not rule deviations)

- `derive_neighbor` now requires that a neighbour execute as `unsupported` rather than that `decode` return None, because stwux. and stwux with RA 0 decode as stwux but are refused by policy.
- The unmarked `mtlr r6` program word of the branch vectors is not a tagged literal (the instruction under test is the tagged word); the C test asserts the branch address equals the tagged `in.pc`.
- No stwux row in the edge matrix; the dedicated vectors cover the same window edges.
- The C table rows were rendered from the reference definitions by a scratch script (not committed); the reference remains the only place the expected values are derived, and `--check` re-derives every tag.
- Make's dependency check twice left a stale test binary after restoring a mutated source in the same second; every restore was followed by a touch, a wait and a rebuild, and the final binaries were confirmed green.

## Known Stubs

None.

## Threat Flags

None. T-18-05 (guest-controlled store): the EA goes through `mem_write32`, RA changes only after success, RA 0 and Rc 1 are refused, fault, last-word and misaligned vectors pass under ASan/UBSan. T-18-06: exact masks, nine tagged neighbours plus mask forms, synthetic refusals. T-18-07: the reference derives every new tag from the manual and carries hand-computed known answers for all six refused words' forms. T-18-50: vectors on registers other than r3, r29 and r30 and separate r29 and r30 vectors fail a decode that matches literal words (executed control above).

## Self-Check: PASSED

- Files present: src/machine.c, tools/forms_reference.py, tests/forms_api.c, build-phase18/symbols-base.txt, 18-02-t1.json, 18-02-t2.json, 18-02-t3-normal.json.
- Commits b72d2a9, 2734501 and c925523 are ancestors of HEAD; `git rev-list --count 539a49f..HEAD` is 3 at SUMMARY time.
- Verify commands of Tasks 1 (corrected equivalent), 2 and 3 exit 0.
- GUEST-01 is intentionally not marked complete: it needs the compiled guest running on these forms (18-03 onward) and the native guest tests.
