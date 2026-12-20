# GameCubicle audio reference model 1

This specification defines the project's homebrew audio observations. Physical sample rate, event edges, RAM visibility, reload behavior and speaker wiring remain hardware-unverified. All expected bytes are original arithmetic examples. The reference uses no device implementation, guest output, emulator recording, DSP program or external audio asset.

## Source inventory

The following public sources were consulted on 2026-12-03. The source observations and arithmetic have different evidentiary weight.

- **Community register description.** YAGCD chapter 5 describes the PI cause bits, DSP halfword registers, four AI word registers, nominal rate names and sample-counter comparison. Its AISFR polarity conflicts with the software sources. [YAGCD hardware registers, sections 5.4, 5.6 and 5.10](https://hitmen.c02.at/files/yagcd/yagcd/chap5.html)
- **libogc software observation.** libogc accesses separate AI and DSP register banks. It programs address halves, length in 32-byte units, enable and two separate rate bits. [libogc audio.c](https://github.com/devkitPro/libogc/blob/d42482259d452f9e0743224fa4776bd6a24d4d5e/libogc/audio.c)
- **Dolphin clock observation.** Dolphin selects the GameCube divider 1124 × 2 and uses a 108 MHz mixer dividend. Its AISFR bit selects 48 kHz when set and its AIDFR bit selects 32 kHz when set. [AudioInterface.cpp](https://github.com/dolphin-emu/dolphin/blob/44f6a703cbf2c49cbb31264126afc28a0debd827/Source/Core/Core/HW/AudioInterface.cpp#L233-L246) · [divider](https://github.com/dolphin-emu/dolphin/blob/44f6a703cbf2c49cbb31264126afc28a0debd827/Source/Core/Core/HW/AudioInterface.cpp#L348-L357) · [mixer dividend](https://github.com/dolphin-emu/dolphin/blob/44f6a703cbf2c49cbb31264126afc28a0debd827/Source/Core/AudioCommon/Mixer.h#L60-L67)
- **Dolphin DMA observation.** Dolphin reads eight stereo frames per block, advances its RAM pointer and reloads on exhaustion. Its initial interrupt delay is explicitly provisional. The mixer interprets incoming words in right/left order. [DMA registers and startup](https://github.com/dolphin-emu/dolphin/blob/44f6a703cbf2c49cbb31264126afc28a0debd827/Source/Core/Core/HW/DSP.cpp#L314-L358) · [transfer](https://github.com/dolphin-emu/dolphin/blob/44f6a703cbf2c49cbb31264126afc28a0debd827/Source/Core/Core/HW/DSP.cpp#L424-L461) · [mixer order](https://github.com/dolphin-emu/dolphin/blob/44f6a703cbf2c49cbb31264126afc28a0debd827/Source/Core/AudioCommon/Mixer.cpp#L220-L232)

## Sample positions and tape

The project clock has 486,000,000 model ticks per second. The first model frame period is 486,000,000 × 2248 / 108,000,000 = 10,116 ticks. Multiplying by 3/2 gives 15,174 ticks at the other setting. The returned rate uses that original numerator and period denominator. Exactly 48,000 and 32,000 Hz would imply different periods of 10,125 and 15,187.5 ticks.

For enable at E and first-block period P, the DMA reads 32 guest RAM bytes at E + 8P. Zero-based frame j has guest position E + (j+1)P. A partial read returns the position of its first sample. A frame consists of two big-endian, two's-complement 16-bit words. The first is channel 0/left and the second is channel 1/right in the project interface. Readers receive native signed values. For portable oracle digests, serialize each signed pair back to big-endian left then right.

The 4,096-frame tape is defined over absolute frame number n. The left high byte and low byte are respectively n mod 256 and floor(n/256) mod 256. The right high byte is 0x40 for even floor(n/64) and 0xC0 for odd floor(n/64). The right low byte is n mod 256. The two low bytes recover the position. No sample file is needed.

The first trace starts the two-block run at tick 30 with guest RAM containing tape frames 125 through 140. The first block appears at 80,958. Its fourth frame begins the returned interval at 40,494 with bytes `80 00 40 80` and values −32,768 and 16,512. After the second capture a three-frame read starting at index seven spans both blocks. It begins at 80,958 with bytes `84 00 40 84`.

## Registers and event order

The following rows specify model version 1. Numeric addresses are effective guest addresses. Every access uses the listed width in bytes. Other widths, holes, misalignment, DSP mailboxes and ARAM DMA accesses refuse before changing device state. The model starts with all stored fields zero and DSP HALT asserted.

| Address | Width | Model operation |
| --- | ---: | --- |
| 0xCC006C00 | 4 | AICR stores PSTAT (bit 0), AISFR (1), compare mask (2), inert AIINTVLD (4) and AIDFR (6). Compare status (3) is W1C. SCRESET (5) resets count and sample phase and reads zero. High bits read zero. |
| 0xCC006C04 | 4 | AIVR retains the low 16 bits. Raw DMA samples bypass this streaming-volume register. |
| 0xCC006C08 | 4 | AISCNT reads the 32-bit wrapping sample count. Writes have no effect. |
| 0xCC006C0C | 4 | AIIT stores the 32-bit target. A newly reached value on a counting edge latches status. |
| 0xCC00500A | 2 | DSPCSR masks and refusal rules appear below. |
| 0xCC005030, 0xCC005032 | 2 | DMA start high and low fields use masks 0x03FF and 0xFFE0. |
| 0xCC005036 | 2 | Bit 15 enables DMA. Low 15 bits program the run length in blocks. |
| 0xCC00503A | 2 | Read max(current remaining blocks − 1, 0). Writes have no effect. |

DSPCSR read mask is 0x015C. HALT (0x0004) always reads one. AID status (0x0008) latches on reload and clears on W1C. The stored masks are 0x0150. Only the AID mask (0x0010) affects PI. The ARAM and DSP masks (0x0040 and 0x0100) retain their values with no source. Their status bits (0x00A0) always read zero and accept W1C as a no-op. The allowed write mask is 0x01FC with HALT required. Any set bit in 0xFE03 or any attempt to clear HALT refuses the entire word before masks or status change. This rejects reset, start, the PI-to-DSP request, busy/init fields and reserved bits. A mailbox read has no fabricated return value.

AISFR selects sample-counter periods 15,174 (clear) and 10,116 (set). AIDFR independently selects DMA frame periods 10,116 (clear) and 15,174 (set). PSTAT enables the sample counter. Count from the last anchor using whole elapsed periods. A change to PSTAT or AISFR settles elapsed old-rate samples and discards any fractional phase at the store tick. SCRESET takes priority over an edge at that tick. Compare status latches regardless of mask. Equality at the start of an interval requires a complete 32-bit wrap to count as another crossing. Bit 5 of PI is the AND of compare status and its device mask. Bit 6 is the AND of AID status and its mask. The PI mask filters the combined causes for delivery.

At a retiring instruction tick, apply its RAM or MMIO write, settle the AI match, capture and reload a due DMA block, process VI/SI, then expose the resulting lines to the next fetch. Earlier edges settle before the store. A same-tick target store can select that tick's count. A simultaneous W1C clears the old status before a new match. A programmed AIDFR change preserves the pending block's deadline and frame spacing. Its successor uses the new spacing.

Reset schedules a disabled block. A rising enable starts a fresh block interval, latches the programmed address and length, and emits no interrupt. On each due event, a nonempty active run reads one entire 32-byte block if its physical address is at most 24 MiB − 32. A block outside RAM yields eight silent frames, increments the refusal count once, and still progresses through the run. An empty active run and a disabled device each emit timed silence, perform zero RAM reads and generate zero completion interrupts. Disable cancels the active run. Re-enable latches the current programmed fields. Writes while active update the following reload. On exhaustion the device relatches those fields and latches AID status, so a store from the resulting ISR programs a subsequent reload. A zero run has no exhaustion transition. The next representable deadline is computed with a checked addition at the uint64 limit.

## Native observations

The model produces complete stereo frames only at block capture. Its retained window is [oldest, end), initially [0, 0), with room for 16,384 frames. Each read returns up to capacity, stopping at a change of sample spacing, continuity or source kind (PCM, disabled, zero-length or invalid-address silence). Samples whose value happens to be zero still carry their source kind. The first returned tick, rational rate, lost-frame count and next serial are explicit. A same-generation cursor behind oldest starts at oldest and reports the difference. An empty read returns zero frames, an unchanged or overrun-adjusted serial, and absent sample metadata. Query reports generation, oldest, end, window capacity and refused-block count.

Each host has its own cursor. Reads preserve the device and ring, and a sticky guest stop still permits draining. The model starts at generation one. Reset and successful replacement discard previous output and start a new empty generation. Failed load and exhausted generation preserve the old machine and output. Query and read reject null machine/info, then missing capability, then an incorrect structure size. Read also rejects positive capacity with a null sample buffer, a generation mismatch, or a serial beyond end. A zero capacity permits a null buffer. Refusals preserve output metadata and every sample. Success writes only returned frames. The ring, generation and reader cursors are outside the guest hash. This describes logical fields and postconditions. Phase 24 owns the public C types and ABI layout.

The machine-readable evidence labels are `source-fact`, `software-observation`, `arithmetic` and `project-defined`. Each literal ID has exactly one category. Source observations establish software usage. Their physical interpretation remains open. A later timing, channel or capture change needs a new version and retention of these model-1 literals and rules.

## History evidence

`--check-history` checks the complete committed version-1 freeze against the first Phase 22 context commit. All changes to tracked paths in `src/` or `include/` beyond that anchor count as possible device changes. Full history yields `oracle_frozen_awaiting_device` or `oracle_before_device_verified`. The latter requires the completed freeze to be a strict ancestor of every candidate production change. Identical timestamps, commit listing order and an unrelated branch cannot establish that relation. A shallow clone or a standalone/nested export returns `history_unavailable` and a reason. An invalid full history returns `history_error` with a failing exit code. Stage 22o admission has its own subsequent registry and pin change. The model freeze establishes chronology independently of admission.
