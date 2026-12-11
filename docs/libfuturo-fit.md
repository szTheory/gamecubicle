# LibFuturo fit assessment

## Current decision

Keep GameCubicle's native C boundary independent. No qualifying current public,
versioned GameCube contract was established in the research, so LibFuturo adoption
is **unqualified**. A search limitation does not prove a contract is absent.
No bridge, shared API change or sibling edit is selected. This phase assesses
the interface needs; it integrates no external API.

Refresh, 2026-11-25. A fresh read-only read of LibFuturo's public header found these
facts, which this note records as dated observations and not as a current-version claim:

- The input record is `{size_t struct_size; uint32_t buttons}`: one bitmask per port,
  with button bits defined per profile and at most two ports in the current profiles.
- Video formats are GRAY8, RGB24 and INDEX8. There is no YUYV and no YCbCr 4:2:2
  format, so the raw YUYV field copy-out of `homebrew-vi-1` has no matching format.
- Audio is S16 native interleaved samples.
- Input is sampled at the start of an advance call.
- There are no analog axes or triggers, no four-port identity, no disconnect state
  and no rumble output.

Refresh, 2026-12-04. A read-only observation of the sibling checkout's public header
at commit `d8461dd4672549b002e54b9924ea094ad703edc3` found its audio fields. That
checkout has no configured remote URL, so this records a dated local source-tree
observation and does not claim a currently published version or public permalink.
The API names S16 native interleaved samples, reports a rate numerator and
denominator and scalar produced sample count, and takes `audio_capacity_samples`
as the maximum number of scalar channel values for one run call. This header has
no per-sample model tick, partial source/rate/time range, caller cursor or loss
count, retained-history capacity, or reset call. Its public declarations do not
specify the GameCubicle audio API's exact refusal ordering or untouched-output
postconditions. These observations are limited to that commit; no sibling project
was changed or built.

A GameCube route would therefore need a LibFuturo contract extension (controller
identity and analog state, a YUYV or equivalent video format, and a rumble output),
which needs separate authority and is not requested or selected here. Adoption stays
unqualified. This note does not qualify a bridge, and a source-tree include or an
adapter compile would not either.

The frame API is a native one and carries its limits with it, each on one line:

- field-end snapshot, not tear-accurate
- no color conversion
- XFB scanout, not GX/EFB
- no calibrated color
- no hardware timing
- no interrupts on homebrew-vi-1 or earlier profiles, no audio or PAL

## Input contract gaps

Read-only observation, 2026-12-02: the public header of LibFuturo at commit 4177a43 (commit date 2026-11-23) was
read again for the input route that `homebrew-si-1` now exercises natively and through an installed consumer.
Nothing in the sibling project was changed, copied or built, and this is a dated observation of one commit, not a
claim about any current version. It repeats and extends the 2026-11-25 note above.

What that header's input contract lacks for this route:

- Analog axes: the input record is one 32-bit button mask. There is no main-stick or C-stick value.
- Analog triggers: no trigger value exists, so nothing can carry an analog trigger together with an independent
  digital click, which the GameCube route needs as separate values.
- Four-port identity: the bit layouts documented in the header use at most two ports of eight bits each, so a
  fourth port and per-port device identity have no place to live.
- Disconnect state: there is no way to say that a port has no device, held across a field, and then reattach it.
- Rumble output: the record is input only, and there is no output the host can read back per port.
- A video format: the formats are GRAY8, RGB24 and INDEX8, with no packed YUYV, so the raw field copy-out of the
  video profile has no matching format.
- Sampling point: the only input sampling rule is at the start of an advance call. The native route stores a pad
  at a named guest-time tick and the installed consumer cuts its calls at those ticks to land the store exactly; a
  start-of-advance sample can carry the same result only if the caller also cuts the budget at every change.

The native route does not wait for any of this: the installed consumer drives the same machine through the native
interface. Adoption stays unqualified and no extension is requested or selected here. A future contract would be
compared field by field under the qualification gate below.

## Boundary matrix

| Boundary | Native requirement | Implemented here | Evidence needed for an external route |
|----------|--------------------|------------------|---------------------------------------|
| Ownership/lifecycle | Instance ownership, copied/borrowed lifetime and refusal state | Copied image, opaque machine, reset/destroy | Versioned contract with compatible lifetime and refusal guarantees |
| Bounded guest progress | Named guest/work unit, limits, partial work and stops | Retired-instruction budgets, not cycles | Actual advance semantics and installed consumer; no relabeled NES clock |
| Four controller ports | Per-port identity, connection, main/C-stick axes | None | Analog axes, origin/disconnect and sampling contract without flattening |
| Triggers/rumble | Analog triggers plus digital clicks and rumble outputs | None | Separate values/events and output ownership |
| Raw video | Guest scanout identity/mode and buffer/capacity semantics | Field-granular raw YUYV copy-out on `homebrew-vi-1` only: `gc_query_video` and `gc_read_video` fill a `gc_video_info` (field serial, boundary tick, geometry) and copy the latched field into a caller-owned buffer, with a required-size refusal and no color conversion; none on the synthetic and flat profiles | Variable intervals/fields and exact output guarantees; observed format gap on 2026-11-25: LibFuturo video is GRAY8, RGB24 or INDEX8 with no YUYV, so a route needs a video format contract extension |
| Raw audio | Guest sample clock, capacity, format and partial production | `homebrew-audio-1` exposes a bounded 16,384-frame native-int16 stereo ring, per-frame sample-position tick, exact rational sample period, source/rate/time-bounded reads, caller generation/serial cursor, loss count and reset invalidation; it does not execute DSP or play audio | A versioned contract for sample-position timing, frame capacity and cursor/loss/reset semantics, with refusal postconditions and an installed consumer |
| Interrupts | Whether the embedding contract has any way to express guest interrupt delivery, host-visible interrupt state or a refused-operation postcondition for it | Delivery on `homebrew-int-1` only, behind a read-only 56-byte inspector (`gc_read_interrupt_state`) with no host injection and no new stop value; the legacy profiles remain interrupt-free; no LibFuturo route is qualified | An inspection contract that does not imply host-driven lines, and an installed consumer against it |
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
