---
phase: "18"
slug: "input-driven-compiled-guest-and-installed-evidence"
status: verified
threats_open: 0
asvs_level: 1
created: "2026-12-02"
---

# Phase 18 — Security

> Threat register, accepted risks and audit trail. Verified by a security auditor against the implementation on 2026-12-02 (ASVS level 1, block on high).

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Pinned producer and fixtures | Toolchain archive, compiled guest ELF, admission bindings | Archive bytes, ELF, digests |
| Consumer reader | `--pad` route reads a fixture file and replays a tape through the installed header and archive | File bytes (size capped), pad records, video and rumble output |
| Oracle and tools | si_reference, forms_reference, build_si, si_mutants, package_check | JSON, tags, receipts |
| Canonical gate | check.py stage set, pin file, hooks, mutant campaign | Inventories, receipts |
| Mutant campaign | Scratch copies of the tree | Source mutations (never the real tree) |

## Threat Register

Fifty-one threats (T-18-01..T-18-50 mitigate, T-18-SC accept), all closed. Per-threat evidence is in the auditor verdict summarized in 18-VERIFICATION.md.

| Threat group | IDs | Severity | Disposition | Status |
|--------------|-----|----------|-------------|--------|
| Oracle independence, model-first and amendment ordering | T-18-01..03, 48 | high/med | mitigate | closed |
| Guest source pins, SEAM-02 re-probe, producer acquisition, probe artifacts | T-18-04, 08..10, 43..47, 49 | high/med | mitigate | closed |
| Interpreter forms (bclr BO12, rlwimi, stwux) and independent vectors | T-18-05..07, 50 | high/med | mitigate | closed |
| Gate: second admission, stage pin, hooks, private seams, memoization | T-18-11..16, 27 | high/med | mitigate | closed (residual noted) |
| Guest tests, controls, partitions, runtime | T-18-17..19 | high/med | mitigate | closed |
| Consumer reader bounds, wrong-result refusal, evidence names, fixture identity, reset/refusal/TSTART | T-18-20..24, 40..42 | high/med/low | mitigate | closed |
| Landing atomicity, frozen files, declared edits, symbols | T-18-25, 26, 37, 38 | high/med | mitigate | closed |
| Mutant campaign isolation, cache, timeouts, outcomes | T-18-29..32 | high/med | mitigate | closed |
| Public docs claims, paths, license honesty, cost record | T-18-28, 33..36, 39 | high/med/low | mitigate | closed |
| Supply chain | T-18-SC | high | accept | closed |

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-18-01 | T-18-13 / T-18-26 residual | Pin file is read from the working tree; a marker deleted together with its pin line is not caught by the gate. Known limitation stated in docs; fix needs a reviewed admission (v0.7). | project autonomy policy (AUTONOMY.md) | 2026-12-02 |
| AR-18-02 | T-18-14 residual (IN-03) | SI proof hook pattern accepts any JSON payload; deferred to v0.7 admission. | project autonomy policy | 2026-12-02 |
| AR-18-03 | review IN-01 / IN-04, WR-03 | Mutant primary case not enforced; new forms not mutated (their evidence is the independent vectors); consumer counters are self-reported, documented. | project autonomy policy | 2026-12-02 |
| AR-18-04 | T-18-SC | No new packages; producer pinned and authenticated. | project autonomy policy | 2026-12-02 |

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-12-02 | 51 | 51 | 0 | gsd-security-auditor |

## Sign-Off

- [x] All threats have a disposition
- [x] Accepted risks documented
- [x] `threats_open: 0` confirmed
