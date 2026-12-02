---
phase: 16-probe-device-seam-and-si-register-file
plan: "01"
subsystem: probe
tags: [probe, producer, cut-gate, ppc-forms, si]

requires:
  - phase: 13-seams-benchmark-and-measured-forms
    provides: probe_vi.py counting-rule mechanism and the pinned-producer acquisition pattern (copied, not imported)
provides:
  - tools/probe_si.py with the frozen v0.6 counting rule, offline check and self-test
  - Draft final SI guest source and its pinned probe report and product
  - 16-GATE-DECISION.md recording SEAM-02 as within-cut
affects: [16-02, 16-03, 16-04, 17, 18]

actuals:
  tokens: 20900
  tasks: 3
  commits: 3
plan_head_before: bf6a3dcdb075ce1ee9e43abd400813dd8da6e4e8
plan_head_after: b0f2bf6f7d299f4a5fa1586afed9bca8129651ce

tech-stack:
  added: []
  patterns:
    - "Frozen counting rule in a sentinel-delimited region, byte-identical at freeze, report and HEAD"
    - "Self-contained tool: helpers copied with provenance comments; only build_surface pin data imported"

key-files:
  created:
    - tools/probe_si.py
    - fixtures/si-probe/si_guest.c
    - fixtures/si-probe/start.s
    - fixtures/si-probe/link.ld
    - fixtures/si-probe/probe-report.json
    - fixtures/si-probe/probe.elf
    - .planning/phases/16-probe-device-seam-and-si-register-file/16-GATE-DECISION.md
  modified: []

key-decisions:
  - "SEAM-02 outcome is within-cut: the initial draft needs 3 new forms (bclr BO12, rlwimi, stwux), margin semantic=2 total=3"
  - "Compiled guest, consumer --pad route and GUEST-01, GUEST-02, PKG-01 stay in v0.6; ROADMAP and REQUIREMENTS untouched by the gate"
  - "Phase 18 admission must equal deciding_source_sha256 210bc3e5... or re-probe"

requirements-completed: [SEAM-01, SEAM-02]

coverage:
  - id: D1
    description: "Frozen-rule probe tool with self-test (planted over-cut, tampered source/report/product, helper symbol, FPU, link failure)"
    requirement: SEAM-01
    verification:
      - kind: unit
        ref: "python3 -I tools/probe_si.py --self-test (PROBE_SI_SELFTEST_PASS cases=18)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Draft final SI guest compiled by the pinned producer; report recomputes offline from probe.elf"
    requirement: SEAM-01
    verification:
      - kind: integration
        ref: "python3 -I tools/probe_si.py --check (PROBE_SI_CHECK_PASS, guest_producer_invocations 0) and --rebuild replay byte-identical"
        status: pass
    human_judgment: false
  - id: D3
    description: "Frozen accept table agrees with the engine over 184,768 distinct words"
    requirement: SEAM-01
    verification:
      - kind: other
        ref: "scratch one-instruction-DOL differential, 0 mismatches (not committed; counts in the gate note)"
        status: pass
    human_judgment: false
  - id: D4
    description: "SEAM-02 gate decision file with digests, rule ancestry and consequences"
    requirement: SEAM-02
    verification:
      - kind: other
        ref: "plan Task 3 verify commands (digest/outcome check and freeze-before-report ancestry check)"
        status: pass
    human_judgment: false

duration: "~45min (start time was not captured; estimated from file timestamps)"
completed: 2026-12-01
status: complete
---

# Phase 16 Plan 01: Probe tool, draft SI guest and SEAM-02 gate Summary

**The real draft SI guest compiles with the pinned Zig 0.17.1 producer to 3 new instruction forms (conditional bclr, rlwimi, stwux) against a cut of 5 semantic and 6 total, with no helper calls and 32-bit-only SI traffic, so the compiled guest stays in v0.6 (outcome within-cut).**

## Performance

- **Duration:** about 45 min (estimate; the start timestamp was not captured)
- **Completed:** 2026-12-01
- **Tasks:** 3 of 3
- **Files created:** 7 (no existing file modified by the plan's own tasks)

## Accomplishments

- `tools/probe_si.py` freezes the v0.6 counting rule (accept table ported from `step()`, cut 5/6, iteration budget 3, hard zeros) in commit `aca7212`, before any draft guest or report existed. Self-test: 18 cases.
- The draft final SI guest (`fixtures/si-probe/si_guest.c`, original, `stdint.h` only, algorithm and source discipline stated in its header) was compiled once by the authenticated pinned producer. Report: 3 new forms, no FPU, no undefined symbol, no unclassified word, linked, loader-compatible. A `--rebuild` replay reproduced report and product byte for byte.
- `16-GATE-DECISION.md` records the outcome with digests bound to the committed report, product and source.
- The scratch differential confirmed the accept table against the engine: 184,768 distinct words, 0 mismatches.

## Task Commits

1. **Task 1: probe_si tool with frozen counting rule** - `aca7212414474bb75dfd156986bcbea936c0ea9e` (feat)
2. **Task 2: draft guest, pinned probe report and product** - `bc2ea8940f03d9d23f2d3c57c52d22cb1afb7ea1` (feat)
3. **Task 3: SEAM-02 gate decision** - `b0f2bf6f7d299f4a5fa1586afed9bca8129651ce` (docs)

## Accept-table confirmation against step()

Every row of `INTERPRETER_AT_PHASE_START` was read against `src/machine.c` lines 403-601 and then checked by the differential. One correction to plan Decision 1 was found and applied before the freeze (so no refreeze commit exists): `lwzux` is refused when rA equals rD as well as when rA is 0, which no mask can express. The frozen region therefore carries one extra constant, `RA_DISTINCT_FROM_RT = ('lwzux',)`, and `interpreter_accepts` honors it. The time-base reads are four accept-table rows (mfspr and mftb, TBL and TBU) rather than separate constants outside the region; the raw words remain an informational report field.

## Differential counts

Scratch driver outside the repository (not committed), one-instruction DOL per word on `GC_PROFILE_HOMEBREW_VI`, refused means `GC_UNSUPPORTED` with zero retirements. Neighbour set 184,503 words (run before the freeze), plus the 272 distinct text words of the deciding compile (7 overlap), 184,768 distinct in all, 128,208 refused in the neighbour set, 0 mismatches. Engine revision: `src/` and `include/` unchanged since `3795f13` at phase start `bf6a3dc`.

## Compile record

| Compile | Source sha256 | Report sha256 | Semantic | Total |
|---------|---------------|---------------|----------|-------|
| 1 (deciding) | `210bc3e541747c55e67dc6989866959b3e6878aa5ec697242984aba2fed8eb60` | `fa67cbc886408589455a373d10a18eea1392076d7b28a93c6947a6d1edc81113` | 3 | 3 |

Compiles 2 and 3 of the budget were not spent. The `--rebuild` replay is a determinism check, not an iteration. No scratch compile of any draft preceded compile 1 (no unpinned PowerPC compiler was available). Product sha256 `7f21adc3bc2ce20c044ee6bff976f3b66884ae6843d0018baaa093e841d8008b`, 348 text words, 2,520 bytes.

## Outcome and margins

within-cut. Semantic 3 of 5 (margin 2), total 3 of 6 (margin 3). New forms: conditional `bclr` BO 12 (1 word), `rlwimi` (2 words), `stwux` (1 word). Memory widths: 8-bit none; 16-bit stores 9, all video-register code (4 setup, 4 base halves in `flip`, 1 acknowledge); 32-bit 22 loads and 89 stores. Helper list empty.

## Decoder entries added

None. No word was unclassified.

## Refreeze commits

None. The frozen region is byte-identical at `aca7212`, at the first report commit `bc2ea89` and at HEAD (verified by the plan's Task 3 ancestry check).

## Helpers copied (never imported)

From `tools/probe_vi.py`: `require`, `interpreter_accepts` shape, `spr_field`, `is_fpu`, `barrier_name`, the decoder tables and `decode`, `classify`, `counts_from_rows`, `analyze`, `cut_verdict`, `read_bounded`, `cstring`, `parse_elf`, `loader_compatible`, `make_report`, `report_from_elf`, `report_from_object`, `canonical`, `strict_json`, `source_digests`, `private_directories`, `reduce_paths`, `first_error_line`, `generate`, `check`, `rebuild`, `summary`, `build_elf`, the encoder helpers and the self-test scaffolding.
From `tools/producer.py`: `tool_environment`, `run_tool`, `resolve_openssl`, `ed25519_verify`, `decode_base64`, `verify` (as `verify_archive`), `load_verified`, `compiler_environment`, `extract_toolchain`.
Read-only import: `build_surface` (`TOOLCHAIN` pins, `FLAGS`, `ARCHIVE_SHA`, `ROOT`). `tools/probe_vi.py`, `build_vi.py`, `producer.py` and `build_surface.py` remain byte-identical to `3795f13`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing critical] Accept table lacked the lwzux rA==rD refusal**
- **Found during:** Task 1 (confirming rows against `step()`)
- **Issue:** `step()` refuses `lwzux` when rA equals rD; a pure mask/nonzero table accepts those words, which would make the frozen rule disagree with the engine on exactly that encoding.
- **Fix:** Added `RA_DISTINCT_FROM_RT` inside the frozen region and checked it in `interpreter_accepts`; found before the freezing commit, so no refreeze was needed.
- **Files modified:** `tools/probe_si.py`
- **Commit:** `aca7212`

**2. [Rule 1 - Bug] Plan Task 2 verify compares list fields with the integer 0**
- **Found during:** Task 2
- **Issue:** the verify one-liner tests `r["fpu_opcodes"]==0 and r["unclassified"]==0`, but those report fields are lists (the copied probe_vi report shape), so the command exits 1 on a clean report.
- **Fix:** ran the equivalent logic with `not r["fpu_opcodes"]` and `not r["unclassified"]`; every other clause was run as written. The tool, report shape and frozen rule were not changed to fit the typo. Plan 16-04, which enrolls the check, should use the list-aware form.
- **Commit:** none (verification-only)

**3. [Process] Differential ordering**
- The plan says to run the differential "before the first pinned compile" over words from a compile of the draft, which cannot both hold. The neighbour set ran before the freeze; the compile's own words ran immediately after compile 1 and before any commit of the report. No mismatch, so nothing downstream moved.

**Total deviations:** 2 auto-fixed (1 missing critical, 1 plan-verify defect) plus 1 ordering clarification. **Impact:** none on the outcome or the frozen rule's decisions.

## Known Stubs

None. The draft guest is a probe input, not an admitted artifact, and says so in its header; it carries no placeholder data flowing to a UI.

## Threat Flags

None. No new network endpoint, auth path or trust-boundary file access beyond the plan's threat model (producer archive authenticated before extraction; ELF parsing bounded; host-path scrub grep clean).

## Self-Check: PASSED

All created files exist; commits `aca7212`, `bc2ea89` and `b0f2bf6` are ancestors of HEAD; `--self-test` prints `PROBE_SI_SELFTEST_PASS cases=18`; `--check` prints `PROBE_SI_CHECK_PASS` with zero producer invocations; both Task 3 verifies pass.

## Next Phase Readiness

Plans 16-02 onward are unblocked. The gate does not alter Phases 17-18. Phase 18 must assert `deciding_source_sha256` equals the admitted guest digest or re-probe, and owns implementing `bclr` BO 12, `rlwimi` and `stwux` under GUEST-01.
