---
phase: "15"
slug: "xfb-scanout-frame-api-and-installed-vi-proof"
status: verified
threats_open: 0
asvs_level: 1
created: "2026-11-25"
---

# Phase 15 — Security

> Threat register from the six PLAN `<threat_model>` blocks (T-15-01 to T-15-27 plus T-15-SC in each plan).
> Verdict: SECURED. 33 of 33 closed (27 mitigate, 6 accept). `block_on: high`, ASVS level 1.

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Guest program to VI picture registers | Guest-chosen base, stride, width, height and mode halves are hostile | register halves |
| Guest RAM to latch copy | The field-end copy reads guest-addressed RAM at a guest-chosen extent | pixel bytes |
| Caller to `gc_query_video` / `gc_read_video` | Caller-owned info struct, caller-set size, caller buffer and capacity | struct_size, buffer, cap |
| Producer archive to compile | Downloaded toolchain bytes are untrusted until authenticated | archive bytes |
| Fixture files to admission and check | Source, oracle, product and admission JSON parsed as untrusted input | JSON, ELF bytes |
| Caller file to consumer `--vi` | Fixture path and bytes are untrusted caller input | file bytes |
| Local evidence to public docs | Profile, qualification, README and LESSONS are committed and public | text, claims |

## Threat Register

| Threat ID | Category | Severity | Disposition | Evidence | Status |
|-----------|----------|----------|-------------|----------|--------|
| T-15-01 | Info disclosure | high | mitigate | `src/vi.h:165-186` `vi_scan_geometry`: masked fields, width 1..720 and height 1..576 rejected before use, extent in `uint64_t`, `base > ram_size` and `extent > ram_size - base` refuse to blank; `src/machine.c:613-616` copies only when not blank; `video_api` and `allocation_api` pass under ASan/UBSan (re-run during this audit) | CLOSED |
| T-15-02 | Tampering | high | mitigate | `src/vi.h:171-181` bounds precede every multiplication; `src/vi.h:136` and `src/machine.c:66` static assertion on 720 x 576 x 2 = 829,440 | CLOSED |
| T-15-03 | Tampering | high | mitigate | `src/machine.c:707-719` writes exactly `required_bytes`, only after `cap >= need`; `cap != 0 && !buf` refused (line 710); `tests/video_api.c:138-176` `video_geometry` checks a 64-byte 0xA5 tail untouched | CLOSED |
| T-15-04 | Info disclosure | medium | mitigate | `src/machine.c:715` blank frames `memset` zeros and never read the latch; `src/machine.c:279` reset clears `video_valid`, `src/machine.c:696` returns `GC_NO_FRAME` before first field end; `video_lifecycle` | CLOSED |
| T-15-05 | Tampering | medium | mitigate | `src/machine.c:691-697` `video_gate` fixed order (NULL, capability, exact size, no frame); one `BUFFER_TOO_SMALL` carve-out (`:712-713`); `tests/video_api.c:221-245` poison-fill `refused()` and `video_layout_caps` | CLOSED |
| T-15-06 | DoS | medium | mitigate | `src/machine.c:354-355` attempt-4 failure frees ram, payload and machine; `tests/allocation_api.c:172-186` fail at every index 1..4 with outstanding equal to baseline | CLOSED |
| T-15-07 | Info disclosure | high | mitigate | `tests/video_api.c` `edge_scenes` (end_minus_32, exact_end, end_plus_32, exact_extent, exact_extent_plus_32, max_picture_at_end), `base_past_ram_end`; mutants M04/M05 detected by `video_extent_edges` (`build-phase15-baseline/mutations-15-02.log`, `-15-04.log`); sanitizer lane pass | CLOSED |
| T-15-08 | Tampering | medium | mitigate | `tests/video_api.c:221-245` `refused()` poison table with machine-state comparison; `arg_matrix` (`:337`), `peer_advance` (`:439`); mutants X01-X04 detected | CLOSED |
| T-15-09 | Repudiation | medium | mitigate | `tools/video_reference.py` derives every tag from layouts; `--check` printed `VID_REF_PASS vectors=84 tags=223`, `--self-test` `VID_REF_SELFTEST_PASS cases=8 known_answers=25` (re-run); wired in `tools/check.py:501-562` with changed-literal, missing-tag and missing-script controls; import set re-checked now: no os, subprocess, ctypes, socket, urllib, http | CLOSED |
| T-15-10 | DoS | low | mitigate | `src/machine.c:611-613` zero-size blank stores flag and geometry only; one latch per boundary (`:656`, static assertion `src/vi.h:41`); one-half-line scene in `video_latch_timing` | CLOSED |
| T-15-11 | Tampering | high | mitigate | `tools/build_vi.py:213-258` `compile_guest`: archive size and SHA-256 pin, compiler SHA-256, `zig version`, safe tar member checks plus `filter='data'`, resource limits, cleaned allowlist environment in an isolated temp directory; offline modes never invoke the producer. The Ed25519 signature check is the separate `tools/producer.py verify` step, performed before each compile session (15-03-SUMMARY), not re-run by `build_vi.py` | CLOSED |
| T-15-12 | Tampering | high | mitigate | `tools/build_vi.py:350-388` `expected_admission`/`validate` with `PRODUCT_SHA` pin (`:58`); `--check` and `--self-test` re-run during this audit: `VI_PROOF_PASS`, `VI_SELFTEST_PASS cases=25`; `tools/check.py` pins 25 cases (`VI_SELF_TEST_CASES`) and runs the self-test in both lanes (review fix WR-01, commit 7fb80f3) | CLOSED |
| T-15-13 | EoP | high | mitigate | `tools/build_vi.py:167-185` `gate()` against the recorded 12-form implemented set (`implemented_forms`, `:157`), FPU, time-base, undefined-symbol and unclassified refusals; applied by `expected_admission` and therefore by every `--check` | CLOSED |
| T-15-14 | Repudiation | medium | mitigate | `fixtures/vi/oracle.json` added alone in 530db92, a strict git ancestor (`git merge-base --is-ancestor`) of 9a414b2 which added `fixture.elf`; digests re-derived by `tools/video_reference.py`; wrong-buffer/byte/result controls (`tools/check.py:83-85`) | CLOSED |
| T-15-15 | DoS | low | mitigate | `fixtures/vi/vi_guest.c:48,114` `WAIT_LIMIT 4000000u` bounded poll; `tests/video_api.c:1195,1314` retired bound 22,000,000 asserted | CLOSED |
| T-15-16 | Info disclosure | high | mitigate | `tests/video_api.c:1956-2045` `video_stream_fuzz` (48 programs, invariants after every call, `required_bytes <= MAX_FRAME`, non-vacuity counts); `video_api` passes under ASan/UBSan (re-run: 4.80 s) | CLOSED |
| T-15-17 | DoS | medium | mitigate | one latch per boundary (`src/machine.c:656`); `required_bytes` bound asserted per call (`tests/video_api.c:1993`); runtimes and `TIMEOUT 26` recorded in `15-BENCHMARK.md` and `CMakeLists.txt:125` | CLOSED |
| T-15-18 | Repudiation | medium | mitigate | `build-phase15-baseline/mutations-15-02.log` (CONTROL passed; M01-M14, X01-X07 all detected) and `mutations-15-04.log` (M01-M20 detected, none survived) | CLOSED |
| T-15-19 | Tampering | high | mitigate | `consumer/main.c:46-56` `read_fixture` reads `cap + 1`, exact-size check (`:285-286`); `tools/package_check.py:395-424` reader bounds at 0, N-1, N, N+1, identity-mutation and wrong-result controls, identity re-assertion before each positive run | CLOSED |
| T-15-20 | Tampering | medium | mitigate | `consumer/main.c:262-267` static 829,440-byte buffer; `:362-375` too-small and zero-capacity controls | CLOSED |
| T-15-21 | Tampering | medium | mitigate | `tools/check.py:130-170` `validate_provenance` fixes every field and ties `source_sha256` to the live `check.py` digest; `fixtures/original-sum.json` digest equals the `check.py` digest (verified) | CLOSED |
| T-15-22 | Repudiation | medium | mitigate | `tools/check.py:30-31,60-80` exact required sets (11 CTest, 12 video, 8 allocation, 16 time); `report_controls`; exit-42 markers (`:83-85`, `:1238-1270`); stale-evidence probes for the new sources and artifacts (`:1016-1066`) | CLOSED |
| T-15-23 | Info disclosure | low | mitigate | Host-path, temporary-path and home-path greps over `README.md`, `docs/`, `include/`, `fixtures/vi/*` and `.planning/LESSONS.md` return nothing; links are repository-relative or public | CLOSED |
| T-15-24 | Repudiation | medium | mitigate | `tools/check.py:93-94,229-234,288-290` six `VIDEO_PHRASES` enforced in header, profile doc and qualification doc with a removal control; "Frame limits" and "Installed VI qualification" headings required | CLOSED |
| T-15-25 | Info disclosure | low | mitigate | Same greps as T-15-23 clean; `README.md` has only its generic install-prefix examples (two lines, one temporary-prefix name); no sibling locators in docs, header or LESSONS | CLOSED |
| T-15-26 | Repudiation | medium | mitigate | `docs()` (`tools/check.py:222-234`) enforces `TIME_PHRASES` and `VIDEO_PHRASES` with removal controls; adoption left unqualified in `docs/libfuturo-fit.md` | CLOSED |
| T-15-27 | Tampering | medium | mitigate | Diff against `build-phase15-baseline/BASE_REV` over frozen fixtures, references and tests: only the declared capability-sum change in `tests/time_mmio_api.c` and `tools/time_reference.py`; `src/` diff limited to `machine.c` and `vi.h` | CLOSED |
| T-15-SC (15-01..15-06) | Tampering | high | accept | See accepted risks log AR-15-01. No package manifest exists in the repository or in the phase diff; no `pip`, `npm` or `cargo` install in `.github`, `tools`, `tests` or `CMakeLists.txt` | CLOSED |

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-15-01 | T-15-SC (plans 15-01..15-06) | No dependency is added: system compiler, CMake and standard-library Python only. The pinned Zig archive is a digest-verified development tool kept outside the repository and never a gate dependency | plan-time disposition | 2026-11-25 |

## Residual Notes (not register threats, non-blocking)

- T-15-09: the "AST gate on imports" ran as a plan task verification and is not a permanent gate in `tools/check.py`. It was re-run for this audit and passes. Consider enrolling it if the reference grows.
- T-15-11: the Ed25519 signature verification lives in `tools/producer.py verify` and is a procedural precondition. `build_vi.py` enforces the size, SHA-256 pins and compiler version in code.
- T-15-27: the frozen-evidence diff is not an automated gate in the repository. It was a close-out check against the baseline revision and was reproduced here.
- Verification depth is ASVS level 1 (mitigation present at the cited location). The gate was not re-run end to end in this audit; `video_api` and `allocation_api` were re-run under ASan/UBSan, and `build_vi.py --check`/`--self-test` and the video reference were re-run. Recorded `check-report.json` in both lanes shows `passed`.

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-11-25 | 33 | 33 | 0 | gsd-security-auditor (ASVS 1, block_on high) |

## Sign-Off

- [x] All threats have a disposition
- [x] Accepted risks documented
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set

**Approval:** verified 2026-11-25
