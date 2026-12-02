---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "07"
subsystem: consumer
tags: [si, consumer, package-check, refusal-matrix, tstart, reader-bounds, guarded-verifier]
status: complete
requires: ["18-04", "18-06"]
provides:
  - "consumer --pad refusal matrix (11 entries), TSTART/TCINT control, input refusals, reader bounds, palette wrong result"
  - "tools/package_check.py guarded pad section: PAD_STAGE_RUNS in both installed builds, inert until 18g and 18 land"
  - "tests/surface_controls.py hand-built receipt gains pad_output when required"
key-files:
  modified:
    - consumer/main.c
    - tools/package_check.py
    - tests/surface_controls.py
decisions:
  - "Refusal matrix runs on the replay machine before the replay; the capability refusal uses a separate in-memory homebrew-vi-1 machine with a zero struct_size to prove it is refused before the size is read"
  - "TSTART control reads back through gc_read_registers (r5) after six retired words, so the DOL needs no trace memory"
  - "Failure reasons matrix and tstart added to the consumer (exit 1); input failures stay exit 2"
  - "The verifier's stage-level evidence names are written as literals (initial_pad / relocated_pad) so the plan's name-presence check holds"
actuals:
  tokens: 21000
  tasks: 3
  commits: 2
plan_head_before: 4947451c02863a07702b637b472553dec44d63f2
plan_head_after: 6887d3ce0c6bc9daff5eb2b2a772561ca71f0dec
completed: 2026-12-02
---

# Phase 18 Plan 07: Consumer --pad route part B and guarded package verifier Summary

The installed `--pad` route now runs an 11-entry API refusal matrix and a TSTART/TCINT control in every invocation, and tools/package_check.py carries a guarded section that runs nominal, fine, mixed, the wrong split and the palette-byte wrong result in both the initial and the relocated installed build; every new evidence name stays inert until stages 18g and 18 land.

## Commits

| Task | Commit | Subject |
|------|--------|---------|
| 1 | 0d60a3d | feat(18-07): consumer --pad refusal matrix and TSTART/TCINT control in every invocation |
| 2 | none | verified-only: the route paths of Task 2 already existed (see Deviations) |
| 3 | 6887d3c | feat(18-07): guarded package verifier runs the full pad replay set in both installed builds |

## Key results (newly executed)

Pass line (nominal; fine, mixed print the same with their name), digests unchanged from 18-06:

```
CONSUMER_PASS route=PAD profile=homebrew-si-1 partition=nominal fields=19 bytes=5836800 fnv1a64=015c5382976e4725 rumble_fnv1a64=1c7eb80bd0d93265 sets=28 guest_time_reads=29 reset=1 refusals=11 tstart=1
```

- Refusal count N = 11: gc_set_pad_port with NULL pad, struct size +1, port 4, flags 1, reserved 1, device 2, buttons above the mask, and the capability refusal on a homebrew-vi-1 machine (GC_UNSUPPORTED_CAPABILITY with struct_size 0); gc_read_pad_output with NULL, struct size - 1 and port 4 (output left byte-for-byte as the 0xA5 fill). After the matrix every port's rumble record still reads all zero.
- TSTART/TCINT guest words (DOL header: text offset 256 at 0x00, address 0x80003100 at 0x48, size 28 at 0x90, entry at 0xE0): `3CE0CC00 60E76400 3C800000 60840001 90870034 80A70034 48000000` (lis/ori SI base 0xCC006400, r4 = 1 = TSTART, stw SICOMCSR, lwz into r5, b .). Six words retire; r5 bit 31 (TCINT) reads set and bit 0 (TSTART) reads 0.
- Wrong split line byte-identical to 18-06: `CONSUMER_PAD_RESULT_FAIL reason=rumble field=15 port=2 offset=0 observed=0 expected=2` (exit 1, empty stdout).
- Palette line (one byte XOR 1 at the low byte of palette word 0; exit 1, empty stdout, one line; saved in build-phase18/18-07-t2-palette.err): `CONSUMER_PAD_RESULT_FAIL reason=raw field=3 port=0 offset=3 observed=161 expected=160`.
- Input refusals executed with exact lines and exit 2: no path, no partition, unknown partition, extra argument (`reason=argument`); missing file (`open`); lengths 0, size - 1 and size + 1 (`size`); exact-size copy with byte 0 changed (`load`); exact size 2556 accepted.
- Task 1 and 2 verify commands (as written, bash) exit 0. Consumer invocations take about 0.3 s each.

### PAD_ constants (tools/package_check.py)

| Constant | Value |
|----------|-------|
| PAD_STAGE_RUNS | ("nominal", "fine", "mixed", "wrong", "palette") |
| PAD_INITIAL_ONLY | ("argument", "open", "size", "load", "reader_bounds", "fixture_identity") |
| PAD_REFUSALS | 11 |
| PAD_SIZE | 2556 |
| PAD_WRONG_FAILURE | `CONSUMER_PAD_RESULT_FAIL reason=rumble field=15 port=2 offset=0 observed=0 expected=2` |
| PAD_RAW_FAILURE | `CONSUMER_PAD_RESULT_FAIL reason=raw field=3 port=0 offset=3 observed=161 expected=160` |

### The 15 names, plus consumer_guest_time and pad_output (all emitted only when in check.PACKAGE_REQUIRED; the whole section runs only when `initial_pad` is required, and `si.elf` joins the fixture inventory only when package_fixture_products has it)

| Name | Verifier step | Stage |
|------|---------------|-------|
| initial_pad | all five PAD_STAGE_RUNS passed | initial |
| relocated_pad | all five PAD_STAGE_RUNS passed | relocated |
| pad_partition_replay | nominal, fine, mixed digests agree within each stage (and across stages via pad_output_identity) | both |
| pad_wrong_split_refused | wrong run exits 1 with exactly PAD_WRONG_FAILURE | both |
| pad_wrong_result_refused | palette copy exits 1 with exactly PAD_RAW_FAILURE | both |
| pad_reset_keeps_pads, pad_refusal_matrix, pad_tstart_control | every pass line has reset=1, refusals=PAD_REFUSALS, tstart=1 | both |
| consumer_guest_time | every pass line has guest_time_reads >= sets >= 1 | both |
| pad_output_identity | initial and relocated digests equal and equal check.si_pad_output_expected() | both |
| pad_input_refused | four argument shapes, missing file, non-ELF exact-size copy | initial only |
| pad_reader_bounds | 0, size - 1, size + 1 refused; exact size accepted | initial only |
| pad_fixture_identity | fixture_identities() including si.elf (called before every run) | both |
| pad_fixture_identity_refused | last byte of copied si.elf flipped makes fixture_identities() raise | initial only |
| pad_native_inventory | validate_report(si_guest_api JUnit output, SI_GUEST_REQUIRED) | producer |
| pad_offline_generation | si-proof.json compared exactly as vi-proof.json is, plus build_si.generation | producer |
| pad_output (receipt key) | `{fields, bytes, fnv1a64, rumble_fnv1a64}` = the initial digest, written only if a required receipt key | receipt |

build_si is imported lazily inside the guarded block (no module-level import); consumer_builds stays 2; legacy lines and goldens unchanged (constant-line diff against e0de117 empty).

### Inert-state lane receipts (build-phase18/18-07-t3-normal.json, 18-07-t3-sanitizers.json)

- Both canonical lanes passed on the final tree (load averages 5 to 9): normal and sanitizer, stages 16a, 16b, 17, 49 base package names, consumer_builds 2, no pad_output key. Normal package_seconds 5.97, total 14.7 s.
- tools/check.py and fixtures/original-sum.json still equal admission commit 9a6879f.

## Deviations from Plan

### Task 2 produced no new commit

The 18-06 route (argument parse before reading, read_fixture's exact-size cap with refusals at 0, size - 1, size + 1, load refusal, single-line result failure) already satisfied every Decision 3 behavior; the Task 2 verify passed unchanged against the Task 1 commit with no source edit, so there was nothing to commit. Its evidence is build-phase18/18-07-t2-palette.err and the verify run.

### Rule 1 - verify-driven fix in Task 3

The plan's name-presence check greps each evidence name literally; `initial_pad` and `relocated_pad` were produced only through `stage+"_pad"`. Replaced with a literal selection and amended the (unpushed) Task 3 commit before the lanes were rerun on it. No tool or test was changed to satisfy a verify.

### Not exercised here (by plan)

The guarded section was not executed end-to-end; with 18g and 18 unlanded its pad branches are inert. The full run with the markers present is the 18-08 scratch rehearsal. Risk: runtime faults in the guarded section (for example in the si.elf fixture path) surface there, not here.

## Known Stubs

None.

## Threat Flags

None. T-18-20, T-18-22, T-18-23, T-18-24, T-18-41 and T-18-42 mitigations are in place as specified (T-18-22 is proven only for the inert state until the 18-08 rehearsal).

## Self-Check: PASSED

- consumer/main.c, tools/package_check.py, tests/surface_controls.py present; commits 0d60a3d and 6887d3c are ancestors of HEAD; `git rev-list --count 4947451..HEAD` is 2 before this summary.
- Task 1, 2 and 3 verify commands exit 0.
- Requirements: PKG-01 and DEBT-01 are not marked complete; both close with the landing plans (18-08 and later), when the guarded evidence is actually required and exercised.
