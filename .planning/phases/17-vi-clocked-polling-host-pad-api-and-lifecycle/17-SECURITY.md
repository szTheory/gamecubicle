---
phase: "17"
slug: "vi-clocked-polling-host-pad-api-and-lifecycle"
status: verified
threats_open: 0
asvs_level: 1
created: "2026-12-01"
---

# Phase 17 — Security

> Threat register, accepted risks and audit trail. Verified by a security auditor against the implementation on 2026-12-01 (ASVS level 1, block on high).

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Guest SIPOLL/SICOMCSR writes to poll scheduling | Guest-controlled X, EN, VBCPY values arm VI-clocked polls | 32-bit register values |
| Host API to machine | `gc_set_pad_port`, `gc_read_pad_output` arguments | Structs, port index, sizes, reserved bits |
| Host pad store to SI state | Host device state separate from machine SI state across reset/load | Button/axis bytes, motor level |
| Test seams and tools | Private seams, oracle, canonical gate | Symbols, tags, receipts |

## Threat Register

Thirty-three threats (T-17-01..T-17-31 and T-17-SC), all closed; per-threat evidence is in the auditor verdict summarized in 17-VERIFICATION.md.

| Threat group | IDs | Severity | Disposition | Mitigation | Status |
|--------------|-----|----------|-------------|------------|--------|
| Oracle independence, model-first ordering, vacuous model, frozen gate files | T-17-01..T-17-05, T-17-31 | high/med | mitigate | stdlib-only oracle with import gate; `model_commit` ancestor of first src commit; five named model variants must fail; frozen file diff empty | closed |
| Poll arithmetic and latch state | T-17-06..T-17-09 | high/med | mitigate | X clamped to 7 with 10-bit mask, no divide; latch only at field end; zero latch never fires; state hash covers new fields | closed |
| Seams, regression | T-17-10, T-17-11 | med | mitigate | draft unregistered until landing commit; no `gc_test_*` in normal archive; Phase 16 evidence green | closed |
| Public API arguments and output | T-17-12..T-17-17 | high/med/low | mitigate | ordered refusals (NULL, capability before struct_size, size, port, flags, reserved, device, buttons); commit only after checks; whole-struct output write after checks; port bounded; no private symbols in header | closed |
| Lifecycle and split invariance | T-17-19..T-17-24 | high/med/low | mitigate | reset keeps host store and clears SI state; split-invariance case with exit-42 wrong-split control; no allocation after create; scratch mutants outside the repo | closed |
| Docs, landing, drift, cost | T-17-25..T-17-30 | high/med/low | mitigate | enrolled headings/phrases; marker and registration in one commit; pinned stage set; declared edit list | closed (residual noted) |
| Accepted | T-17-18 rapid rumble toggling; T-17-SC supply chain | low/high | accept | host rate-limits haptics (documented in the header); no new packages | closed |

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-17-01 | T-17-18 | No queue or callback; host rate-limits its own haptics, stated in the header | project autonomy policy | 2026-12-01 |
| AR-17-02 | T-17-SC | No new packages; stdlib-only tools | project autonomy policy | 2026-12-01 |
| AR-17-03 | T-17-26 residual | Marker deletion dropping stage 17 is only guarded by the pinned stage set compared at close; mechanical comparison needs a check.py edit scheduled in the Phase 18 admission (LESSONS.md) | project autonomy policy | 2026-12-01 |

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-12-01 | 33 | 33 | 0 | gsd-security-auditor |

## Sign-Off

- [x] All threats have a disposition
- [x] Accepted risks documented
- [x] `threats_open: 0` confirmed
