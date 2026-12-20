# `homebrew-audio-1` profile

## Scope and non-claims

`homebrew-audio-1` is an opt-in, project-defined GameCube AI/audio model created with
`gc_create_homebrew_ex`. It adds a sample counter, AI DMA and a bounded native PCM
read API to the interrupt-capable homebrew machine. The implementation is
hardware-unverified. It provides raw sample data only: no DSP execution, ARAM
transfers, audio decoding, playback, host clock, or host device access. Passing its
tests establishes agreement with the frozen project rules and independent literals;
it does not establish a physical GameCube clock, retail audio qualification, or
hardware compatibility.

The separately admitted 1,240-byte guest is original project software with integer-
generated sample values and no external audio assets. Its exact identity and rights
limits are in [`fixtures/ai/admission.json`](../fixtures/ai/admission.json). That
admission grants no redistribution permission. This work includes no firmware,
games, protected SDK content, hardware run, listening test, hosted CI run, or public
release claim.

## AI and AI DMA

The AI block is exposed in the GameCube hardware window. The model implements the
four aligned 32-bit AI words at offsets `0x00` through `0x0c`, with explicit masks
for writable and read-only bits. The AICR subset controls sample-counter enable,
AISFR, compare interrupt mask and AIDFR; compare status is write-one-to-clear and
SCRESET is a write-only action. AIVR retains its low 16 bits, AISCNT is a wrapping
read-only 32-bit sample counter, and AIIT holds the compare target. Unsupported
bits and mixed operations that cannot be modeled refuse atomically.

AISFR and AIDFR select independent clocks. The sample compare cause is PI source bit
5; the DMA completion cause is PI source bit 6. Each source combines its latched
status with its own device mask before the global PI mask is applied. A masked source
still latches status. The DSPCSR subset is halted and accepts only the modeled
read/write fields; it does not execute DSP instructions, service mailboxes, transfer
ARAM, or invent responses for unsupported requests.

## Timing and capture

The profile uses a 486,000,000 model-tick-per-second rate. This is a project time
base, not a measured hardware frequency. Sample-frame periods are 10,116 or 15,174
ticks; AI DMA transfers eight stereo frames at once, so its block periods are 80,928
or 121,392 ticks. AISFR set selects 10,116 ticks for the sample counter, while
AIDFR set independently selects 15,174 ticks for DMA. Clearing each bit selects the
other period. Exact rational rates are reported as `486000000 / ticks_per_frame`;
they are not rounded nominal-Hz promises.

At a guest instruction's model tick, the order is AI compare, DMA capture and reload,
then VI/SI processing. A store at that tick participates in the documented device
ordering. A pending block keeps its already scheduled deadline and frame spacing if
AIDFR changes; the following block uses the new setting. Sample-counter rate changes
settle elapsed old-rate samples and discard fractional phase at the store tick.

The programmed DMA address halves are combined and masked to 26-bit physical
address space (`0x03ff` high bits and `0xffe0` low bits), yielding a 32-byte-aligned
address. Each event reads one complete 32-byte block from modeled RAM at that event
tick, not when the address is programmed. A complete block must fit in the modeled
24 MiB RAM. An invalid block produces eight timed silent frames and increments the
refusal counter once; it makes no RAM read. A disabled device or an active zero-length
run also produces timed silence with its own source kind, but does not generate a
DMA completion interrupt. Disabling cancels the run; re-enabling latches the current
programmed fields.

`first_frame_tick` is the first returned sample's position on the sample-rate
sequence. It is distinct from the time a later DMA block is captured. In the admitted
guest's expected output, the first returned PCM frame is at tick 169,965; a later
block is captured at tick 240,777. Those values and the full scheduled tape are
recorded in [`fixtures/ai/oracle.json`](../fixtures/ai/oracle.json) and derived by
[`tools/ai_reference.py`](../tools/ai_reference.py).

## PCM layout and lifecycle

The ring retains up to 16,384 complete frames. A frame is two host-native `int16_t`
values interleaved left then right. `gc_query_audio` reports the capacity, current
generation, oldest retained serial, exclusive end serial, and invalid-block refusal
count. A new machine begins at generation 1 and serial 0. Reset and successful
replacement discard buffered frames, advance the generation, and invalidate prior
cursors. Sticky completion/fault stops keep already-retained samples readable.

Each consumer owns a `gc_audio_cursor { generation, serial }`. A cursor that has
fallen behind is advanced to the oldest retained serial in that same read;
`lost_frames` reports exactly how many frames were skipped. A successful read returns
the next serial, so callers continue by assigning `cursor.serial = result.next_serial`.
Reads are bounded by the caller's frame capacity and stop at the first source, rate,
or time discontinuity. The unfilled buffer tail is not modified. An empty successful
read still reports cursor/loss metadata, with zero frames, zero first tick/rate, and
source kind `GC_AUDIO_SOURCE_NONE`.

```c
gc_audio_info available = { .struct_size = sizeof available };
gc_status status = gc_query_audio(machine, &available);
if (status == GC_OK) {
    int16_t samples[256 * 2]; /* 256 complete stereo frames */
    gc_audio_cursor cursor = {
        .generation = available.generation,
        .serial = available.oldest_serial
    };
    gc_audio_read_info result = { .struct_size = sizeof result };
    status = gc_read_audio(machine, cursor, &result, samples, 256);
    if (status == GC_OK) {
        /* samples[0] is left; samples[1] is right. */
        cursor.serial = result.next_serial;
    }
}
```

The API is synchronous. The `machine` and output structures must be valid and
accessible; the sample buffer must hold the requested number of pairs, be accessible,
and not overlap the machine or result structure. Positive capacity requires a
non-NULL sample pointer. Both calls validate NULL pointers, profile capability, and
exact structure size in that order. A refusal returns without changing output
structures or sample storage. Reads are serialized with all other machine calls.

## Verification inventory

The native AI inventory is `ai_device_api` (register widths, rate matrix, compare
edges, PI source and masks, DMA startup/reload, same-tick order, deadline stores,
split invariance, RAM capture and bounds, disabled silence, and DSP refusals),
`audio_api` (ring bounds, frame ranges, cursor loss, generation reset/replacement,
empty reads, and atomic refusal), and `audio_guest_api` (installed-facing guest
layout, PCM bytes, channel order, metadata, interrupts, buffer handoff, and split
invariance).

The admitted guest check binds fixture identity and all 16,384 PCM bytes against an
independent literal oracle. Package proof keys are `initial_audio` and
`relocated_audio`; controls cover fixture and PCM identity, metadata, call-partition
replay, missing/truncated input, wrong and swapped-channel PCM, stale inputs, and a
wrong receipt. The 18 registered mutation cases separately exercise AI rates,
compare, PI sources/masks, DMA latching/order/timing/capture/bounds, ring generation
and refusal, and guest byte/channel order. A mutation is useful evidence only when
its genuine unmodified control passes and the mutation is detected first by its
registered semantic case.

Run the local proof from the repository root:

```sh
python3 tools/build_ai.py --build-dir build --check
python3 -I tools/ai_reference.py --check tests/audio_guest_api.c
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

The first two commands check the pinned guest product and derive its expected
values independently. The normal and sanitizer commands prove the staged native
and installed consumers, including install-prefix relocation. The sanitizer lane
must actually instrument and execute ASan/UBSan binaries; a skipped or partial
instrumented lane is not a pass. The separate performance qualification is local,
one-shot evidence and is not part of recurring CI. See
[`qualification.md`](qualification.md#installed-audio-qualification) for the
installed evidence and its observed result.

## Sources

The source inventory and exact observation limits are recorded in the frozen
[Phase 22 AI source record](../fixtures/ai-oracle/source-inventory.md).
The [YAGCD register description](https://hitmen.c02.at/files/yagcd/yagcd/chap5.html)
documents public register locations, widths, DMA units, rate labels and PI causes.
The pinned [libogc audio implementation](https://github.com/devkitPro/libogc/blob/d42482259d452f9e0743224fa4776bd6a24d4d5e/libogc/audio.c)
and [Dolphin AI implementation](https://github.com/dolphin-emu/dolphin/blob/44f6a703cbf2c49cbb31264126afc28a0debd827/Source/Core/Core/HW/AudioInterface.cpp)
are software observations, not hardware measurements; the cited implementations
disagree with some selected project details. Exact arithmetic comes from the
frozen model and vectors. Choices for event order, channel interpretation, invalid
DMA behavior, cursor semantics, timing and refusal behavior remain project-defined
and hardware-unverified.
