# Phase 15: XFB scanout, frame API and installed VI proof - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.

**Date:** 2026-11-25
**Phase:** 15-xfb-scanout-frame-api-and-installed-vi-proof
**Areas discussed:** Public frame API, Latch semantics, Original guest and oracle, Verification and packaging

No prompt was issued. The API names, status values and capability rules were already selected by the
owner-authorized v0.5 synthesis and adversarial review (`.planning/research/v0.5-SYNTHESIS.md`,
`v0.5-ADVERSARIAL.md`), which ran the standing fan-out protocol. AUTONOMY.md directs automatic adoption of
supported recommendations within the selected scope, so the remaining hard-to-reverse choices (struct layout,
call conventions, latch point, register-to-geometry rules) were drafted from those inputs and the current code
and put through one new adversarial review pass (read-only, against `src/vi.h`, `src/machine.c`, the header,
docs and tests). That pass found: the latch cannot live inside `vi_boundary` (no RAM access, parity flips first);
live-register reads at field end are a fourth documented deviation; the page-offset/low-address-bit source
conflicts must be pinned; NULL-buffer rules must not depend on guest data; the TOO_SMALL info write needs a header
carve-out and a pinned validation order; blank frames should store geometry only; the fixture must synchronize to
the frame wrap; existing allocation and capability pins change deliberately; package receipt and PKG-03 coverage
were missing. All were adopted into CONTEXT.md. Further research stops here: remaining facts (exact blank list,
page-offset rule, alignment) are research items for the plan phase against the two admitted sources.

## Decided autonomously

[auto] [Latch] — Q: "latch placement" → Selected: "machine.c after the boundary reports a field end" (reversible technical — internal placement)
[auto] [Latch] — Q: "copy cost" → Selected: "one bounded pass per field end; blank frames store geometry only" (reversible technical — benchmarked)
[auto] [Guest] — Q: "fixture geometry" → Selected: "standard NTSC field geometry unless cost says smaller" (reversible technical — fixture content before admission)
[auto] [Guest] — Q: "poll primitive and flip sync" → Selected: "DI0 status poll with DPV cross-check, synchronized to the frame wrap" (reversible technical — guest source)
[auto] [Verification] — Q: "reference tool layout" → Selected: "extend or add a sibling video reference with its own provenance" (reversible technical)
[auto] [Process] — Q: "enrollment" → Selected: "one batched check.py change and one admission refresh" (reversible technical — Phase 13/14 pattern)
[auto] [Docs] — Q: "where limits are stated" → Selected: "vi profile doc, qualification, libfuturo-fit and header comment together" (reversible technical)
[auto] [Consumer] — Q: "retained artifact" → Selected: "hashed receipt entry; optional consumer-side luma PGM" (reversible technical)
