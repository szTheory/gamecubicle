---
phase: "16"
slug: "probe-device-seam-and-si-register-file"
status: validated
nyquist_compliant: true
wave_0_complete: true
created: "2026-12-01"
---

# Phase 16 — Validation Strategy

> Per-phase validation contract. Full detail: the Validation Architecture section of 16-RESEARCH.md.

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | CTest-registered C executables with JSON case inventories, Python reference tools with marker lines, canonical gate `tools/check.py` |
| **Config file** | `CMakeLists.txt`, `tools/check.py`, `.planning/config.json` (`workflow.test_command`) |
| **Quick run command** | `cmake --build build && ctest --test-dir build -R 'si_api\|time_mmio_api\|allocation_api' -j4 --output-on-failure` and `python3 -I tools/si_reference.py --check tests/si_api.c` |
| **Full suite command** | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |
| **Estimated runtime** | normal ~20 s, sanitizer ~24 s (local receipts) |

## Sampling Rate

- **After every task commit:** targeted `ctest -R`, `si_reference.py --self-test` and `probe_si.py --self-test` when those tools change
- **After every plan wave:** one normal canonical lane (stage-gated gate stays green at every wave)
- **Before verify-work / phase close:** both canonical lanes green three times each plus one `GC_CTEST_SERIAL=1` run
- **Max feedback latency:** ~30 s

## Per-Task Verification Map

Task IDs are assigned by the planner; requirement-to-check mapping is fixed here.

| Requirement | Behavior | Test Type | Automated Command |
|-------------|----------|-----------|-------------------|
| SEAM-01 | probe report recomputes offline; counts equal report | offline recompute | `python3 -I tools/probe_si.py --check` |
| SEAM-01 | tool refuses drifts | self-test | `python3 -I tools/probe_si.py --self-test` |
| SEAM-02 | gate decision recorded, digests agree | file + hash check | gate note digests equal files (probe_si --check) |
| SEAM-03 | existing behavior byte-identical, `0xCC006400` fault on homebrew-vi-1 | regression + unit | full canonical both lanes; `si_api` `si_region_seam`; frozen-file diff against `3795f13` |
| SEAM-03 | no new exported symbol | symbol diff | check.py symbol baseline |
| SEAM-04 | `-j` bounded, serial fallback, inventory intact | unit controls + runs | `ctest_jobs` controls; 3 green runs per lane; one serial run |
| SI-01 | caps 7735, register table, width/alignment/hole matrix, no state change, alloc failure | unit + hash + alloc | `si_api` cases `si_profile_caps`, `si_register_table`, `si_width_matrix`, `si_fault_postconditions`; `allocation_api` |
| SI-02 | command vectors four ports, refusal vs disconnected markers | unit | `si_transfer_api` `si_command_vectors`, `si_refusals`, `si_disconnected` |
| SI-03 | lock, RDST, TCINT, W1C, synchronous TSTART, stream fuzz | unit + fuzz | `si_transfer_api` `si_lock_rdst`, `si_tstart_sync`, `si_stream_fuzz`; `si_api` `si_status_w1c` |
| ORACLE-01 | tagged C literals re-derived; independence and conflict log | cross-check + self-test | `python3 -I tools/si_reference.py --check tests/si_api.c` and `--check tests/si_transfer_api.c`, and `--self-test` |

## Wave 0 Requirements

- [x] `tools/probe_si.py`, `fixtures/si-probe/*`, gate decision note
- [x] `tools/si_reference.py` (tables, conflict log, import gate)
- [x] `tests/si_api.c`, `tests/si_transfer_api.c`, `src/si.h`, `src/test_si.h`, CMake registration
- [x] `docs/homebrew-si-profile.md` skeleton with final headings
- [x] stage-gated enrollment + `ctest_jobs` in `tools/check.py`, one admission
- [x] baseline/flake measurement record

## Manual-Only Verifications

All phase behaviors have automated verification. The pinned-producer rebuild replay is a recorded manual step, not a gate.

## Validation Sign-Off

- [x] All tasks have automated verify or Wave 0 dependencies
- [x] No 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** signed off 2026-12-01 at Phase 16 close. Evidence: three consecutive green runs per lane and one serial
run per lane (`16-BASELINE.md`, Phase close), every close receipt's landed stages equal to the pinned `["16a", "16b"]`,
the two scratch-copy mutant campaigns detected, frozen files equal to the phase base with a failing negative control, and
the exported symbols unchanged. Not established: the milestone cost bound on the serial sanitizer fallback (31.87 s, above
baseline plus 8 s in one run); it is carried to Phase 18, which checks the bound on the `-j` lanes. Hosted CI is
unavailable; the `-j` bound was measured locally only.
