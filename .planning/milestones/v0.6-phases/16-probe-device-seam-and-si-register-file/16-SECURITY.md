---
phase: "16"
slug: "probe-device-seam-and-si-register-file"
status: verified
threats_open: 0
asvs_level: 1
created: "2026-12-01"
---

# Phase 16 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail. Verified by a security auditor against the implementation on 2026-12-01 (ASVS level 1, block on high).

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Guest MMIO to SI register file | Guest-controlled 32-bit loads/stores at the SI window (0xCC006400) | Register offsets, widths, alignment, transfer lengths, SIBUF contents |
| Host pad store to guest buffers | Private test seam feeds pad state to poll/transfer results | Button/axis values, device kind |
| Pinned producer acquisition | Toolchain archive fetched from a local cache, hash and signature checked | Archive bytes, compiled probe ELF |
| Tool inputs | Probe report, gate decision pins, oracle tables, docs | JSON, ELF, source text |
| Canonical gate | `tools/check.py` stage table, markers, admission digest | Inventories, receipts, phrases |

---

## Threat Register

Forty-one threats (T-16-01..T-16-40 and T-16-SC), deduplicated across the eight plans, all closed. Per-threat evidence (file and line, command, mutant record) is in the auditor verdict summarized in 16-VERIFICATION.md and the plan threat models.

| Threat group | IDs | Severity | Disposition | Mitigation | Status |
|--------------|-----|----------|-------------|------------|--------|
| Producer acquisition, path leakage, report drift, freeze integrity | T-16-01..T-16-05 | high/med/low | mitigate | size+SHA-256+Ed25519 verification before extraction; path reduction fail-closed; offline recompute and gate-decision pins; frozen region hash equal at freeze, report and HEAD | closed |
| Oracle independence, conflict log, rights, host paths, tier enforcement | T-16-06..T-16-10 | high/med/low | mitigate | AST import gate with planted-import control; ten logged source conflicts; per-source license status lines; tier check on every row | closed |
| Gate admission, stage markers, `-j` flake/timeouts, phrase reword, cost record | T-16-11..T-16-16, T-16-39, T-16-40 | high/med/low | mitigate | admission digest equals current check.py; stage order/completeness errors with controls; pinned expected stage set compared at close; ctest_jobs validation; 8 flake runs, 0 failures | closed (residual noted) |
| Region-table dispatch, profile row, allocation, private symbols | T-16-17..T-16-21, T-16-26..T-16-28, T-16-34 | high/med/low | mitigate | offset bounds before region match, alignment first, 32-bit only SI row; options validation before allocation; no `gc_test_*` in the normal archive or public header; seams validate inputs | closed |
| SI register file and transfer logic | T-16-22..T-16-25, T-16-29..T-16-33 | high/med | mitigate | alignment and span before indexing, NULL row faults without state change, 128-byte SIBUF bound, zero-fill, lock/RDST, default-refuse command switch; 13 planted mutants detected | closed |
| Docs/limits claims, scope, mutant records | T-16-35..T-16-38 | med/low | mitigate | phrase gate; declared edit list; mutant records with controls | closed |
| Supply chain | T-16-SC | high | accept | no new package or lock file; tools import only the standard library and repo modules | closed |

*Status: closed. No open threats at or above the block threshold.*

---

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-16-01 | T-16-12 / T-16-40 residual | Stages 17, 18, 18g, 18m are not landed in Phase 16; mechanical comparison of the pinned stage set inside `tools/check.py` (review WR-02) needs a new reviewed admission, scheduled in the Phase 18 admission. Stages 16a/16b are also protected by CMake configure failure and by pinned close receipts. | project autonomy policy (AUTONOMY.md) | 2026-12-01 |
| AR-16-02 | review IN-01, IN-02, `probe.elf` in `SI_BASE_SOURCES` | Below block threshold; need a check.py edit; deferred to the Phase 18 admission and recorded in LESSONS.md. `probe_si.py --check` pins the ELF digest meanwhile. | project autonomy policy (AUTONOMY.md) | 2026-12-01 |

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-12-01 | 41 | 41 | 0 | gsd-security-auditor |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
