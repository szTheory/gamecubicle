---
phase: "14"
slug: "guest-time-address-windows-and-polled-vi-timing"
status: verified
threats_open: 0
asvs_level: 1
created: "2026-11-25"
---

# Phase 14 — Security

> Threat register from the six PLAN `<threat_model>` blocks. Verdict: SECURED, 31 of 31 closed (25 mitigate, 6 accept).

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Guest to address windows and VI file | Hostile guest addresses, widths and register streams reach the alias, hardware-window and VI accessors | effective addresses, access widths, register values |
| Guest-programmed VI timing to the advance loop | Latched timing registers set half-line and field lengths that drive deadlines | line/field lengths, compare values |
| Caller to public API | Options structs, output structs, capability queries | struct_size, flags, profile id |
| Private test seam to normal archive | Test-only inspectors and tick setters | symbols in the library archive |
| Local tools to public artifacts | Reference scripts, docs, benchmark record | diagnostics, host description |

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-14-01 | Tampering | `gc_create_homebrew_ex` options | high | mitigate | size/flags/NULL/profile validated before allocation; negative ids wrap and are refused | closed |
| T-14-02 | Tampering | 64-bit tick/time-base math | medium | mitigate | uint64 ticks, constant divisors, wrap vectors via private seam | closed |
| T-14-03 | Info disclosure | `gc_read_guest_time` | low | mitigate | capability check before reading struct_size; undersized refused | closed |
| T-14-04 | Tampering | refused-call state | medium | mitigate | outputs written only at success tail; failure paths unwind; sentinel checks | closed |
| T-14-05 | EoP | time-base decode | medium | mitigate | exact masks, gated on timed profile, other TBR refused | closed |
| T-14-06 | Tampering | alias offset arithmetic | high | mitigate | offset test before any pointer; alignment first; edge vectors under sanitizers | closed |
| T-14-07 | Tampering | VI/hardware-window lookup | high | mitigate | odd/out-of-span/hole lookups return NULL; 64-entry table indexing guaranteed | closed |
| T-14-08 | Tampering | 32-bit window access | medium | mitigate | both halves looked up before either store; atomicity not claimed as tested | closed |
| T-14-09 | Info disclosure | `gc_read_memory` | medium | mitigate | body identical to the base revision; cached window only | closed |
| T-14-10 | EoP | alias fetch | medium | mitigate | fetch_slow requires windows, alignment, alias offset; hardware window not fetchable | closed |
| T-14-11 | DoS | VI timing misprogramming | high | mitigate | HLW clamp [342,511], field clamp [1,2047]; constant divisors; static assertion on one boundary per call | closed |
| T-14-12 | Tampering | slice-to-deadline loop | high | mitigate | uint64 room math, ceil bound, guaranteed progress per iteration, invariant seam | closed |
| T-14-13 | Tampering | VCT/HCT/DPV ranges | medium | mitigate | masks and range assertions | closed |
| T-14-14 | Info disclosure | benchmark record | low | mitigate | no host paths | closed |
| T-14-15 | Repudiation | reference independence | medium | mitigate | stdlib-only imports, no subprocess/ctypes/os; wired into the gate | closed |
| T-14-16 | Tampering | reference imports | low | mitigate | only the tracked encoder module via own directory | closed |
| T-14-17 | Tampering | write-stream fuzz | high | mitigate | three-schedule comparison, anti-vacuity tallies, sanitizer lane | closed |
| T-14-18 | Tampering | mutant runs | low | mitigate | scratch archive copies; setup mismatch stops | closed |
| T-14-19 | EoP | private seam in normal archive | high | mitigate | seam under `GC_TEST_ALLOCATIONS`; `nm` count 0 on the normal archive; header names none; gate enforces | closed |
| T-14-20 | Tampering | admission re-sign | medium | mitigate | diff is `source_sha256` only and equals the file digest | closed |
| T-14-21 | Repudiation | enrollment inventory | medium | mitigate | CTest enrollment, receipts carry time/allocation/reference keys | closed |
| T-14-22 | Info disclosure | public docs and sources | low | mitigate | host-path grep clean | closed |
| T-14-23 | Tampering | allocation/seam cases | medium | mitigate | invariants checked after each call, sanitizer lane | closed |
| T-14-24 | Info disclosure | README and docs | low | mitigate | only the three pre-existing generic install examples | closed |
| T-14-25 | Repudiation | tick-model wording | medium | mitigate | phrase checks in `docs()` for "never hardware cycles" and `model_version` | closed |
| T-14-26 | Tampering | forms evidence | medium | mitigate | forms vectors unchanged (224/651); diffs are comments only | closed |
| T-14-SC-01..06 | Tampering | supply chain, plans 14-01..06 | high | accept | stdlib Python, system compiler and CMake only; no dependency; third-party documents read-only | closed |

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-14-01 | T-14-SC-01..06 | No dependency is added; documents are study references only and nothing is vendored | plan-time disposition | 2026-11-24 |

Residual notes (not register threats): review info items IN-01..IN-06, IN-08 and IN-09 remain open
(cosmetic or tool-robustness); the half-hole 32-bit atomicity case is unreachable through the public
API and is not claimed as tested; the two timing deviations and the free-running beam are documented
project-defined choices, hardware-unverified.

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-11-25 | 31 | 31 | 0 | gsd-security-auditor (ASVS 1, block_on high) |

## Sign-Off

- [x] All threats have a disposition
- [x] Accepted risks documented
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set

**Approval:** verified 2026-11-25
