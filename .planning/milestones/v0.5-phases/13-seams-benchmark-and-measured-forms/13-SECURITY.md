---
phase: "13"
slug: "seams-benchmark-and-measured-forms"
status: verified
threats_open: 0
asvs_level: 1
created: "2026-11-24"
---

# Phase 13 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.
> Register source: the five PLAN `<threat_model>` blocks. Verdict: SECURED, 28 of 28 closed.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Guest image to interpreter | Untrusted guest code and addresses reach the new byte/halfword/indexed/update accessors | guest addresses, instruction words |
| Network to producer cache | One pinned official compiler archive is fetched, verified, extracted | archive bytes, signature sidecar |
| Verified archive to compiler execution | The authenticated compiler binary runs under an allowlist environment | draft guest source, flags, object/ELF bytes |
| Local tools to public artifacts | Reports, docs and the gate document are committed | build diagnostics, host description |
| Gate and admission | `check.py` enrollment and the one-field re-admission bind tools to evidence | digests, inventories |

---

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-13-01 | Tampering | `src/machine.c` accessors | high | mitigate | `mapped()` before every pointer formation; ASan/UBSan lane; 5/5 mutation probes | closed |
| T-13-02 | Info disclosure | benchmark record | low | mitigate | host recorded without paths; path grep clean | closed |
| T-13-03 | Tampering | `tools/bench.py` rev handling | low | mitigate | rev validated, 40-hex only, `filter='data'` extraction into a temp dir | closed |
| T-13-04 | DoS | CI/gate cost | low | mitigate | benchmark referenced by no gate, CMake or CI file | closed |
| T-13-05 | Tampering | producer tar extraction | high | mitigate | absolute/`..`/link/device members refused; `filter='data'` | closed |
| T-13-06 | Tampering | verify/extract TOCTOU | high | mitigate | one read, extract from the verified bytes | closed |
| T-13-07 | Spoofing | signature downgrade / filename swap | high | mitigate | legacy `Ed` refused, key id and signed filename pinned | closed |
| T-13-08 | Tampering | archive in transit | high | mitigate | size, SHA-256, BLAKE2b-512 Ed25519 and global signature against the repo-pinned key; https and redirect pins | closed |
| T-13-09 | EoP | running the compiler | high | mitigate | binary hash checked before first run; allowlist environment (WR-03); timeouts and output caps | closed |
| T-13-10 | DoS | decompression bomb | medium | mitigate | member and total-size caps before extraction | closed |
| T-13-11 | Tampering | archive committed or inside repo | medium | mitigate | identity-based containment (WR-01); history and tree hold no archive | closed |
| T-13-12 | Info disclosure | probe diagnostics | medium | mitigate | fail-closed path reduction (WR-02); report has no paths | closed |
| T-13-13 | DoS | malformed ELF in probe | medium | mitigate | bounds checks mapped to `PROBE_FAIL: malformed elf` | closed |
| T-13-14 | Repudiation | gate document binding | medium | mitigate | digests recomputed and equal; one Outcome line | closed |
| T-13-15 | Spoofing | LibreSSL used for Ed25519 | medium | mitigate | OpenSSL 3 required, LibreSSL refused | closed |
| T-13-16 | Tampering | new forms bounds | high | mitigate | every access bounds-checked before EA use; edge/wrap/RA=0 vectors under sanitizers | closed |
| T-13-17 | Tampering | refused-instruction state | medium | mitigate | refusal harness asserts unchanged registers/RAM, sticky, reset-stable | closed |
| T-13-18 | DoS | arithmetic UB | high | mitigate | no divide/variable shift/multiply-high; uint32_t arithmetic; UBSan lane | closed |
| T-13-19 | Tampering | admission re-sign | medium | mitigate | each re-admission diff is one `source_sha256` line | closed |
| T-13-20 | Repudiation | enrollment inventory | medium | mitigate | `FORMS_REQUIRED` exact set; derivation stage in the canonical gate (WR-05) | closed |
| T-13-21 | Info disclosure | docs and lessons | low | mitigate | path grep clean | closed |
| T-13-22 | Repudiation | blocked-fetch record | medium | mitigate | acquisition succeeded; no `13-BLOCKED.md` | closed |
| T-13-23 | Tampering | frozen probe constants | medium | mitigate | no change since the freeze commit; initial and final report digests equal | closed |
| T-13-SC-01 | Tampering | supply chain, plan 13-01 | high | accept | stdlib Python and system compiler only; no manifest | closed |
| T-13-SC-02 | Tampering | supply chain, plan 13-02 | high | mitigate | sole external artifact authenticated by hash and signature, never committed | closed |
| T-13-SC-03 | Tampering | supply chain, plan 13-03 | high | mitigate | compiler runs only from `load_verified` bytes | closed |
| T-13-SC-04 | Tampering | supply chain, plan 13-04 | high | accept | stdlib Python and system compiler only; no manifest | closed |
| T-13-SC-05 | Tampering | supply chain, plan 13-05 | high | accept | documentation-only plan; no manifest | closed |

*Status: open · closed. Only open threats at or above `block_on: high` count toward `threats_open`.*

---

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-13-01 | T-13-SC-01, -04, -05 | No dependency is added: standard-library Python and the system compiler only; no package manifest is tracked | plan-time disposition | 2026-11-23 |

Residual notes (not register threats): `tools/build_surface.py` and `tools/build_compiled.py` keep
denylist compiler environments (admitted tools; changing them needs a separate admission decision).
T-13-01, -16 and -17 depend on re-running the sanitizer lane whenever `src/machine.c` changes.

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-11-24 | 28 | 28 | 0 | gsd-security-auditor (ASVS 1, block_on high) |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-11-24
