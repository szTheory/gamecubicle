# Phase 8 implementation research

Reuse verified Phase7 source, summary, instruction probe and independent reviews plus
upstream v0.3 synthesis. Five added homebrew-only forms are relative BL, canonical BLR,
SPR8 MFLR/MTLR and STWU. New private state is only LR; reset explicitly zeroes it and
additive inspection preserves the original public register ABI. Native evidence currently
covers basic vectors and reset, while this phase must cover complete live/future-reset
state and fault sequencing after partial and terminal new-state execution.

## Validation Architecture

Add meaningful independently expected cases to the existing compiled native test; extend
its exact required inventory and report mutation controls. Snapshot complete mapped RAM
and every exposed architectural field, plus compare sticky progress and future reset.
Use hand-authored word vectors at mapped edges for modular control flow and stack faults.
No new producer rebuild is needed if recipe/source/product remain unchanged; a tool-script
inventory edit requires explicit reviewed script-hash maintenance only, never guest-byte
or oracle updates. Canonical gates remain configured normal and actual ASan/UBSan checks.
No human UAT or broader ecosystem research is needed for these observable boundaries.
