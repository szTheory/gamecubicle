# Phase 4 discussion record

The owner selected original DOL/ELF loading and on 2026-11-10 explicitly requested
upstream research fan-out, adoption of recommendations and autonomous delivery.
No repeated ordinary-decision approval is pending.

Completed independent branches: loader/hardware/API architecture; fixture build/tool/rights;
adopter/product/test/CI seams; adversarial parser/ownership/oracle challenge. Detailed
comparisons and public sources are in .planning/research. Synthesis settled all routine
phase-4 decisions. No further fan-out can presently change the recommendation or test.

| Decision | Adopted recommendation and reason | Alternative / reopen condition |
|---|---|---|
| Native route | Add explicit calls and runtime identity; keep old behavior | Overloaded autodetect breaks raw-byte contract; reopen for a concrete consumer need |
| RAM | Flat cached 24 MiB plus compact owned payload; normal link window without a second full snapshot | Smaller arbitrary window only if measured resource cost demands it |
| Guest build | Narrow original Python mnemonic assembler/container builder; no new dependencies | Real cross toolchain when actual producer/C/libogc interoperability enters scope |
| DOL policy | Bytewise ranges, nonoverlap, zero BSS, entry inside complete text instruction | Permissive overlap/retail semantics needs independently admitted evidence |
| Completion | Ordinary mailbox plus idle loop and budget exhaustion | Synthetic PC/exit would invent completion behavior |
| Verification | Independent words/maps/semantics; canonical native/sanitizer inventory now | Generator/emulator-derived expected results would be circular |

Limits: DOL is grounded in public tool implementation conventions, not a located normative
Nintendo spec. Flat startup is project policy. No current external PPC producer exists locally.
Retired work is not cycles; no boot/device/game claim or publication is made.
