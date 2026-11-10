# Phase 4 implementation research

Completed upstream research reused; no repeat ecosystem pass. Read ../.. /research (paths
are canonical in 04-CONTEXT.md). The source, tools, API, rights and independent test questions
were researched by separate agents and challenged adversarially before milestone scoping.

## Implementation guidance
- Extend the instance map; preserve synthetic constants and fixed-completion behavior only there.
- Keep DOL parsing in a bounded private reader/plan seam; file descriptors and host I/O stay outside.
- All validation and payload ownership must finish before reset/commit. Compact reset payload
  avoids a fixed second 24 MiB RAM image; reset remains allocation free.
- Original fixture can use addis/ori to form cached addresses and existing addi/add/lwz/stw/cmpwi/b/bc.
- Use text/data/BSS at independently named discontiguous addresses; verify startup and guest effects.
- Unknown/unsupported encodings retain existing PC/word/fault semantics and exact instruction bounds.

## Validation architecture
Canonical: python3 tools/check.py --build-dir build; instrumented:
python3 tools/check.py --build-dir build-sanitizers --sanitizers. Add a distinct loader inventory
rather than silently loosening legacy cases. Every expected-output assertion is always active
under NDEBUG. Builder goldens/layout are maintained outside builder code; test wrong values.

## Reopen conditions
Actual producer interoperability, broader instructions/runtime, alias/MMU/cache/boot/device
claims, material API contradiction or measured unacceptable resource cost. None currently applies.
