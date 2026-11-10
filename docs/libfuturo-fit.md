# LibFuturo fit assessment

## Current decision

Keep GameCubicle's native C boundary independent. No qualifying current public,
versioned GameCube contract was established in the research, so LibFuturo adoption
is **unqualified**. A search limitation does not prove a contract is absent.
No bridge, shared API change or sibling edit is selected. This phase assesses
the interface needs; it integrates no external API.

## Boundary matrix

| Boundary | Native requirement | Implemented here | Evidence needed for an external route |
|----------|--------------------|------------------|---------------------------------------|
| Ownership/lifecycle | Instance ownership, copied/borrowed lifetime and refusal state | Copied image, opaque machine, reset/destroy | Versioned contract with compatible lifetime and refusal guarantees |
| Bounded guest progress | Named guest/work unit, limits, partial work and stops | Retired-instruction budgets, not cycles | Actual advance semantics and installed consumer; no relabeled NES clock |
| Four controller ports | Per-port identity, connection, main/C-stick axes | None | Analog axes, origin/disconnect and sampling contract without flattening |
| Triggers/rumble | Analog triggers plus digital clicks and rumble outputs | None | Separate values/events and output ownership |
| Raw video | Guest scanout identity/mode and buffer/capacity semantics | None | Variable intervals/fields and exact output guarantees |
| Raw audio | Guest sample clock, capacity, format and partial production | None | Independent DSP/AI and host playback boundaries |
| Content/firmware | Independent identities, bounded provisioning and lifetimes | Original contiguous synthetic image only | Firmware/content spans and route-specific startup semantics |
| Disc sources | Large bounded source, deterministic guest completion, lid/eject/swap | None | Source ownership, requests, failures and stable media identity |
| Persistent media | Per-slot/card identity and writes distinct from host durability | None | Explicit media export/commit and refused-operation postconditions |
| Snapshots | Machine/device/event/media identity, bounded import | None | Version/build/profile identities and transactional rejection |

## Qualification gate

Reopen adoption when a current reviewable public contract and concrete GameCube
route can be compared field by field. Then build an independent consumer against
installed and relocated artifacts using the actual contract, with semantic and
negative controls. An adapter compile, source-tree include, or narrower console
profile does not qualify adoption. Shared-project edits require separate authority.

The [native profile](synthetic-profile.md) is the current machine contract and
states its exact limits. Public [Nintendo technical details](https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Nintendo-GameCube/Technical-Details/Technical-Details-627134.html)
establish broad hardware blocks, and [libogc's public pad API](https://github.com/devkitPro/libogc/blob/master/gc/ogc/pad.h)
illustrates four-port analog/button/motor needs. Neither source qualifies an
external embedding API or substitutes for device-specific hardware research.
