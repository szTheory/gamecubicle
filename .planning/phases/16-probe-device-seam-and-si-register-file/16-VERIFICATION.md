---
phase: 16-probe-device-seam-and-si-register-file
verified: 2026-12-01T00:00:00Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-01-PLAN.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-01-SUMMARY.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-02-PLAN.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-02-SUMMARY.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-03-PLAN.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-03-SUMMARY.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-04-PLAN.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-04-SUMMARY.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-05-PLAN.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-05-SUMMARY.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-06-PLAN.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-06-SUMMARY.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-07-PLAN.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-07-SUMMARY.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-08-PLAN.md
  - .planning/phases/16-probe-device-seam-and-si-register-file/16-08-SUMMARY.md
  - src/machine.c
  - src/si.h
  - tests/si_api.c
  - tests/si_transfer_api.c
  - tools/check.py
  - tools/probe_si.py
  - tools/si_reference.py
covered_digest: "v4:sha256:1b17eb8fc67e2f7b0d4d7b60868dc45a1e19fde4131ec616b3d8a1165687f498"
behavior_unverified: 0
overrides_applied: 0
---

# Phase 16: Probe, device seam and SI register file Verification Report

**Phase Goal:** The real final SI guest source is measured against the pinned producer before any SI code is written, MMIO dispatch is a region table that changes no existing behavior, and a new additive profile exposes an SI register file whose standard-pad transfers match an independent literal-table oracle.
**Status:** passed (no gaps; advisories below)
**Re-verification:** No, initial verification

## Goal Achievement

Evidence was re-executed in this verification, not taken from SUMMARY files.

| # | Success criterion | Status | Evidence |
|---|-------------------|--------|----------|
| SC1 | Probe and gate decision before SI code, digests recorded | VERIFIED | `python3 -I tools/probe_si.py --check` gave `PROBE_SI_CHECK_PASS` (within-cut, 3 new forms, semantic 3, margins semantic 2 / total 3, `guest_producer_invocations: 0`, report sha256 `fa67cbc8...1113`). `16-GATE-DECISION.md` records outcome `within-cut` with report, ELF (`7f21adc3...8b`) and deciding-source (`210bc3e5...eb60`) digests. These match the report digest that `--check` just computed. The probe tool is frozen at `aca7212`, then report `bc2ea89`, then gate `b0f2bf6`. These all precede the first SI register code, `4abe712`. The cut is at most 6 forms and 5 semantic, and the measured 3/3 is inside it. |
| SC2 | v0.1-v0.5 evidence byte-identical after the region table; sums 7719/1543/7; 0xCC006400 fault on homebrew-vi-1 | VERIFIED | `src/machine.c` has a static `regions[]` table: the VI row plus an SI row gated by `needs_input`. The 32-bit slow paths use `region_find`. The 16-bit paths stay VI-only (lines 230 and 257). I re-ran the full `ctest -j4` on both existing trees: 13/13 passed in `build` and 13/13 in `build-sanitizers`. `tests/time_mmio_api.c` line 824 still asserts the `0xCC006400` fault on `GC_PROFILE_HOMEBREW_VI` for every access form (it passed). The sums 1543 and 7719 are asserted in homebrew_api, video_api, allocation_api and time_mmio_api. The synthetic sum 7 is covered by the native suite (13/13 passed). The 16-05 summary reports normalized receipts equal to 16-04 in both lanes, an empty symbol diff, and three VI-observable region mutants detected after a green control. |
| SC3 | `homebrew-si-1`, capability 7735, aligned-32-bit-only register file | VERIFIED | `tests/allocation_api.c` loops caps 1543/7719/7735. `tests/si_api.c` asserts `CAPS_SI 7735u`. The SI row has only `read32`/`write32` handlers (`si_region_r32`/`si_region_w32` call `si_read32`/`si_write32`). `src/si.h` documents a 0x100-byte block with holes at 0x40..0x7C. The row is skipped unless `m->input`, so `homebrew-vi-1` still faults. `si_api` passed in both lanes. Its width, misalignment, hole and fault-postcondition cases are tagged to the oracle. |
| SC4 | Commands 0x00/0x40 mode 3/0x41, no-response markers, INBUF lock/RDST/TCINT/W1C/TSTART match `si_reference.py`; conflicts logged | VERIFIED | `python3 -I tools/si_reference.py --self-test` gave `SI_REF_SELFTEST_PASS cases=25 known_answers=19`. `--check tests/si_api.c` gave `SI_REF_PASS vectors=9 tags=144`. `--check tests/si_transfer_api.c` gave `SI_REF_PASS vectors=10 tags=176`. `si_transfer_api` passed in both lanes. Its seeded 64-program stream fuzz digest `0x4E63F2594E9571B5` and six counters equal the oracle's. The oracle shares no code with the C. The conflict log (RDST polarity, INBUF lock, SIEXILK, stick range, poll Y unit, SICOMCSR channel bits) is recorded in the oracle, and `--check-doc` passes. The 16-08 summary reports 13 planted SI mutants, each detected by a named failing case after green controls. I did not re-run the mutants. |
| SC5 | ctest `-j` bounded `min(4,cpu)`, `GC_CTEST_SERIAL=1` fallback, three green runs per lane, one batched check.py edit and one admission | VERIFIED | `tools/check.py` has `ctest_jobs()` with the bound and the serial fallback. It has controls rejecting bad `GC_CTEST_SERIAL` values, and it runs `ctest_jobs()` before any build. `git log bf6a3dc..HEAD -- tools/check.py` shows exactly one edit commit (`a590cda`), followed by the admission re-pin (`d6e10cc`). The review-fix round left check.py unedited. I re-ran `python3 -I tools/check.py --build-dir build`: exit 0, receipt `status: passed`, `ctest_jobs: 4`, `si_stages_landed ['16a','16b']`. `16-BASELINE.md` records three consecutive green `-j4` rounds per lane at close, plus one serial run per lane, with `si_stages_landed` equal to the pinned set. I did not repeat all rounds; I re-ran one normal lane and the targeted ctest in both lanes. |

**Score:** 5/5 roadmap success criteria verified; 0 behavior-unverified (the behavior-dependent transfer and lock truths are exercised by `si_transfer_api` against oracle vectors and the fuzz digest).

### Requirements Coverage

Plan frontmatter declares: SEAM-04 (16-03, 16-04), SEAM-03 + SEAM-04 + SI-01 + SI-02 + SI-03 (16-04), ORACLE-01 (16-02), SEAM-01 + SEAM-02 (16-01), SI-02 + SI-03 + ORACLE-01 (16-07), SEAM-03 + SI-01 (16-05, 16-06). All eight IDs are claimed by at least one plan, and none are orphaned. REQUIREMENTS.md maps exactly these eight to Phase 16, all marked Complete.

| Requirement | Status | Evidence |
|-------------|--------|----------|
| SEAM-01 | SATISFIED | SC1 |
| SEAM-02 | SATISFIED | SC1 (within-cut, so no v0.7 move was needed; the roadmap keeps the compiled guest in Phase 18) |
| SEAM-03 | SATISFIED | SC2 |
| SEAM-04 | SATISFIED | SC5 |
| SI-01 | SATISFIED | SC3 |
| SI-02 | SATISFIED | SC4 |
| SI-03 | SATISFIED | SC4 |
| ORACLE-01 | SATISFIED | SC4 |

### Anti-Patterns

No debt markers or stubs found in the SI-related files that I inspected. `git status` shows only `.planning/state.json` modified.

### Advisory Items (non-blocking, recorded honestly)

1. **Serial sanitizer lane over baseline+8 s once.** The close-record serial sanitizer run took 31.87 s. The `-j4` runs (14.41 to 17.13 s sanitizer) are far inside the bound. The milestone bound is checked in Phase 18 as the minimum of at least five runs. The gated lane is `-j4`, so this is not a Phase 16 gap. Hosted CI timing is not claimed.
2. **Review items WR-02, IN-01 and IN-02 are deferred to the Phase 18 admission.** WR-01 and WR-03 were fixed in `4b0e141` and `8f3956f`. One residual: `probe.elf` is not yet in `SI_BASE_SOURCES`, which needs a `tools/check.py` change and would be a new reviewed admission. Deleting a stage marker silently drops that stage (a known weakness). It is mitigated by the pinned landed-stage set at phase close.
3. **Hardware status.** All SI behavior beyond the cited sources (register layouts, poll value, lock and RDST rules, drawing rules) is project-defined and "spec-derived, hardware-unverified". This phase claims oracle agreement and nothing about hardware accuracy.
4. **Poll delivery** exists only behind a private test seam in this phase. The public `gc_set_pad_port` and the poll schedule belong to Phase 17.
5. I did not independently re-run the 13 planted mutants or the repeated timing rounds. I relied on the recorded receipts, `build-phase16-baseline/*` (gitignored), for those.

### Human Verification Required

None. Automated evidence establishes every criterion, in line with AUTONOMY.md.

---

_Verified: 2026-12-01_
_Verifier: Claude (gsd-verifier)_
