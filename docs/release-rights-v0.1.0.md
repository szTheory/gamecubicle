# Release rights decision — v0.1.0

Owner decision recorded 2026-12-20, before the first public release.

## Decision

The owner authorized publication of the project-authored fixtures already present
on the public repository branch, for the v0.1.0 source history and release. This
is a per-fixture outgoing-inventory decision under the
[Phase 43 release disposition](../.planning/milestones/v1.4-phases/43-local-installation-dual-demo-replay-and-release-decision/43-RELEASE-DISPOSITION.md).

## Exact outgoing inventory

Project-authored fixtures covered by this authorization:

- `fixtures/game-gx/fixture.elf`, `fixtures/game-gx/fixture.dol` and the
  `fixtures/game-gx/*.json` records derived from them.
- `fixtures/game-route/guest.c`, `link.ld`, `start.s` and its `*.json` records.
- `fixtures/game/fixture.dol`, `fixtures/game/fixture.elf` and their records.

Their existing `rights.json` files stay unchanged: they record the original
local-use disposition, and the gates assert that disposition. This document is
the separate publication authorization; it does not rewrite the evidence.

## Not covered

- Any game DOL produced from the upstream 2048 source (`fixtures/game-2048/*.dol`,
  `*.elf`) or the upstream `2048.c` itself. Both stay local.
- The Steam Deck preview ZIP that bundles the Paddle DOL.
- `.local/` content, the authenticated producer archive, and any retail or
  protected material.

## Release assets

The v0.1.0 release publishes the DOL-free core-only Linux x86-64 ZIP, its
`SHA256SUMS`, the release notes and the source tag. It publishes no game content.
