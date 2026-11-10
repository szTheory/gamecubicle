---
phase: 10
slug: compiled-surface-tracer
status: secured
threats_open: 0
asvs_level: 1
created: 2026-11-10
---
# Phase 10 — Security

Independent mitigation audit covers both authored plan registers and actual implementation.

## Trust Boundaries
Untrusted executable/instruction/data to host interpreter; machine state to caller;
fixture/oracle/producer to evidence; explicit tool archive/process to local host.

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation evidence | Status |
|---|---|---|---|---|---|---|
| T-10-01 | Tampering | lwzx/rlwinm/bdnz/cmpli/mtctr in src/machine.c | high | mitigate | src/machine.c:180–219,247–276; independent forms tests/surface_api.c:143–189; real sanitizer flags CMakeLists.txt:129–135 | closed |
| T-10-02 | Information disclosure | CTR inspector and refused operations | medium | mitigate | src/machine.c:72–86,111–146,321–327; CTR-inclusive snapshots tests/compiled_api.c:131–155; inspector refusals tests/surface_api.c:215–225 | closed |
| T-10-03 | Denial of service | Surface runner and producer replay | high | mitigate | tests/surface_api.c:56–80,124–140; per-call cap src/machine.c:290–303; replay deadline/output tools/build_surface.py:364–389 | closed |
| T-10-04 | Spoofing | Surface admission, oracle and native reports | high | mitigate | tools/build_surface.py:23–93,149–312; full independent bytes tests/surface_api.c:25–44,108–121 | closed |
| T-10-06 | Elevation of privilege | Explicit producer archive extraction/process | high | mitigate | tools/build_surface.py:375–410 pinned archive/compiler, safe resource-bounded extraction, isolated environment/cache and exact byte replay | closed |
| T-10-07 | Repudiation | Local rights and native result claims | low | mitigate | tools/build_surface.py:69–92,411–459 historical authentication separated from actual replay/offline receipts; both summaries | closed |
| T-10-SC | Tampering | npm/pip/cargo installs | high | mitigate | No dependency manifest/package-manager operation/download or new external linkage in phase diff; existing producer pinned and isolated. Generic absent install risk is not accepted residual risk. | closed |
| T-10-08 | Spoofing | Surface admission and reports | high | mitigate | tools/build_surface.py:285–312 exact report inventories/types; tests/surface_controls.py:67–177,224–233 specific refusal reasons | closed |
| T-10-09 | Tampering | Canonical/package evidence and configured enrollment | high | mitigate | tools/check.py:417–449,479–523,577 complete freshness/actual stale controls/pre-configure enrollment; tools/build_surface.py:337–361; tools/package_check.py:57–95 | closed |
| T-10-10 | Denial of service | Surface controls and producer replay | high | mitigate | tests/surface_controls.py:22–26,224–233 finite deadlines; CMakeLists.txt:92–96 CTest cap; tools/build_surface.py:430–460 explicit offline/rebuild separation | closed |
| T-10-11 | Elevation of privilege | Explicit producer extraction/process | high | mitigate | tools/build_surface.py:375–410; inspected exact isolated replay receipt with one producer invocation | closed |
| T-10-12 | Repudiation | Replay/offline receipts and local claims | low | mitigate | tools/build_surface.py:426–459 separate receipts; tools/check.py:674–684 inventories/offline count;10-02-SUMMARY cost/limits | closed |

## Accepted Risks Log
No accepted risks. The generic supply-chain register wording was corrected from
accept to mitigate: no install occurs; real producer handling has verified controls.

## Security Audit Trail

| Date | Total unique | Closed | Open | Run by |
|---|---|---|---|---|
| 2026-11-10 | 12 | 12 | 0 | Independent security auditor; parent persists report |

Fresh normal/sanitizer surface binaries, strict source/product/generated/report
validation, enrollment, source/artifact fingerprints and instrumentation checks
passed in this audit. Canonical and isolated replay receipts were inspected,
not rerun by the auditor. No implementation gap or unregistered flag found.
This report establishes selected software-surface boundaries only; no sandbox,
hardware/device, publication or general compatibility claim follows.

## Sign-Off
All authored threats have verified mitigations; threats_open0. No owner risk
acceptance or verification waiver was used. Parent performs final goal verification.
