---
phase: 11
slug: state-and-failure-integrity
status: secured
threats_open: 0
asvs_level: 1
created: 2026-11-11
---
# Phase 11 — Security

Independent audit verifies all authored mitigation dispositions against actual
source/current evidence. Trust boundaries: caller/guest→native machine,
nativeprocess→controlharness, fixture/report/buildtree→validator/package.

## Threat Register

| Threat ID | Category | Severity | Disposition | Mitigation evidence | Status |
|---|---|---|---|---|---|
| T-11-01 | Tampering | high | mitigate | tests/surface_api.c fullRAM/register/profile snapshots, atomic refusal and terminal/owned-reset/isolation scenarios; src/machine.c pre-mutation guards | closed |
| T-11-02 | Spoofing | medium | mitigate | tests/surface_api.c shared comparator/completion/fault paths; tests/surface_controls.py exact exit42/emptystdout/specificstderr; four fresh semantic processes passed | closed |
| T-11-03 | Tampering | high | mitigate | tools/build_surface.py exact inventories; tools/check.py full fingerprints and actual copied-tree stale/missing probes; tools/package_check.py prior receipt cleanup before validator import and validation before consumer work | closed |
| T-11-04 | Denial of service | medium | mitigate | Finite vectors/cumulative guest bounds, released heap snapshots and existing subprocess/CTest timeouts; no extra buildlane | closed |
| T-11-SC | Tampering | high | mitigate | No dependency/download/install/newguestproduct or target; reviewed identity-only admissions, offlineproducer0 and exactly2consumers | closed |

## Accepted Risks Log
None. No risk acceptance, transfer, owner waiver or missing-check override.

## Security Audit Trail

| Date | Unique threats | Closed | Open | Run by |
|---|---|---|---|---|
| 2026-11-11 | 5 | 5 | 0 | Independent security auditor; parent persists |

Auditor independently validated admission, current normal fingerprints, both
lanes' exact11native/10controlJUnit plus matching reports, sanitizer compile/link
flags and fresh native/four semanticnegative executions. No shared receipt was
mutated. Missing validator specifically produces importfailure while clearing
old package proof and proving no consumer configure/build. No unregistered flag.

Code review separately required stronger interleaved reset-image/terminal proof;
parent added only that test coverage after this audit. Fresh targeted gate passed;
canonical gates and re-review precede goal verification. No production boundary,
product/API/ISA/dependency change accompanied that correction.

## Sign-Off
All5authored threats mitigated; threats_open0. Selected software-surface contract
only, with hardware/devices/generalcompatibility/publication remaining unqualified.
