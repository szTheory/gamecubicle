---
phase: 6
nyquist_compliant: false
wave_0_complete: false
---
# Phase 6 validation strategy

Tracer: initial copied standalone C consumer must execute synthetic/DOL/ELF through the
installed header/archive, then repeat after prefix relocation with old prefix absent.
Build exactly twice; malformed/missing fixture and wrong-prefix controls reuse existing
artifacts or fail configure early. Exact receipt inventory includes every route and actual
fixture/archive/header identities. Missing/stale inputs cannot create or retain pass receipts.

Final canonical normal and real sanitizer lanes are the configured bounded regression gate;
source/code/security/goal review and cross-phase audit follow. Local actionlint verifies
prepared CI syntax if available. Inspect measured stages/counts; hosted execution/hardware
remain unobserved. Automate every selected observable outcome; no user UAT is expected.
