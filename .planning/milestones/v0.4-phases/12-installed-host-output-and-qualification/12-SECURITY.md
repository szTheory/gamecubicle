---
phase: 12
slug: installed-host-output-and-qualification
status: secured
threats_open: 0
asvs_level: 1
created: 2026-11-11
---
# Phase 12 — Security

Independent audit verifies authored mitigations across callerfiles→consumer,
validatedguestRAM→filesystem, source/report/output→qualification and installed/
publicmetadata→adopter boundaries.

## Threat Register

| Threat ID | Category | Severity | Disposition | Evidence | Status |
|---|---|---|---|---|---|
| T-12-01 | Tampering | high | mitigate | consumer/main.c exact cap-plus-one/exact1080 reader, semantic work/completion and all6144rawbytes before opening output; package caller identity before each positive | closed |
| T-12-02 | Denial of service | medium | mitigate | Fixed arrays/4096workcap/3085output, bounded retained-PGM read and subprocess deadlines | closed |
| T-12-03 | Tampering | high | mitigate | consumer exclusive wbx, checked fwrite/fclose and cleanup after owned creation; real open/nooverwrite/invalid-input destination-preservation controls | closed |
| T-12-04 | Spoofing | high | mitigate | Selected imported prefix/target and actual compiled header/archive identities; relocation/ambient/wrong-prefix checks | closed |
| T-12-05 | Repudiation | high | mitigate | Independent full PGM oracle and strict post-generation receipt; package entry invalidates old output/proof before imports, failed retention cleans output; current fingerprints and isolated stale/missing controls | closed |
| T-12-06 | Information disclosure | medium | mitigate | Install only normal archive/publicheader/CMake metadata; fixture/private/PGM exclusion and public path/claim review | closed |
| T-12-SC | Tampering | high | mitigate | No new dependency/download/install; validator inventory and reviewed hash changes only, original producer/source/product/recipe/rights unchanged | closed |

## Accepted Risks Log
None. No accepted/transferred risk or owner verification waiver.

## Security Audit Trail

| Date | Unique threats | Closed | Open | Run by |
|---|---|---|---|---|
| 2026-11-11 | 7 | 7 | 0 | Independent security auditor; parent persists |

Auditor read-only validation passed current admitted input, fingerprints, retained
PGM/receipt and isolated PGM/receipt mutations, including a forged digest matching
wrong output. Current normal/actualsanitizer receipts passed with zero producer.
Public claims distinguish directYcodes, historical replay and normal-only writer.
No personal path or unregistered flag found in the reviewed public scope.

Code/coverage review subsequently exposed canonical early-failure cleanup of a
previous retainedPGM. Parent added cleanup at canonical startup plus a regression
that first detected the bug, then confirmed receipt/output invalidation before
any process after correction. This strengthens the existing receipt boundary;
canonical gates and independent focused re-review precede phase advancement.

## Explicit Evidence Limits
Post-open fwrite/fclose fault injection remains unobserved; checked handling is
present and documented. The installed writer uses the normal archive and is not
sanitizer-qualified. Neither is labelled an observed passing branch or accepted
risk. No calibratedcolor/VI/GX/time/hardware/hosted/generalcompatibility claim.
