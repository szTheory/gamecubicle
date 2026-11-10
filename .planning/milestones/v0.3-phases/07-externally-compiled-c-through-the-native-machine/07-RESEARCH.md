# Phase 7 implementation research

Reuse the focused upstream findings and synthesized/adversarial dispositions in
`../../research/v0.3-SUMMARY.md`, `v0.3-PRODUCER.md`, `v0.3-ARCHITECTURE.md`,
`v0.3-VERIFICATION.md`, and `v0.3-ADVERSARIAL.md`. No repeated ecosystem survey is needed.

The producer actually linked a preliminary C ELF and executed it through the current
native API. Final two-C-translation-unit stack/LR fixture is not yet qualified. Planning
must inspect actual emitted code (temporary compile probes allowed) before freezing the
minimal instruction forms. MPC750 manual and EABI sources in upstream research supply
architectural references; neither compiler output nor emulator agreement is an oracle.

Actual source seams: `src/machine.c` shared strict decoder and reset; public `gc_registers`
layout cannot change; `src/elf.c` already accepts two PT_LOAD ELF with e_flags=0. Current
native/package receipt inventories explicitly enumerate all sources/products/tests and
must grow together. `tools/check.py` itself is hashed in legacy original-sum admission;
reviewed explicit re-admission after edits must preserve all old words/oracle/rights.

## Validation Architecture

Wave zero is the first meaningful native tracer/independent instruction vectors, followed
by fail-closed source/product/receipt negatives. Native tests use exact admitted ELF bytes
without producer availability. Explicit isolated rebuild verifies archive/tool/source and
byte identity. Canonical normal+actual ASan/UBSan gate remains config.workflow.test_command.
Both existing old native inventories and installed synthetic/DOL/ELF proof must survive;
new compiled installed qualification is Phase 9. Phase 8 expands concrete LR/stack/new
state boundary checks. No human UAT is needed for these programmatically observable claims.
