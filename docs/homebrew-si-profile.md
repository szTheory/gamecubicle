# homebrew-si-1: the serial-interface register file and standard-pad transfers

## Scope and non-claims

`homebrew-si-1` (`GC_PROFILE_HOMEBREW_SI`, created only through `gc_create_homebrew_ex`) is a fourth,
additive profile beside the synthetic profile, the flat `homebrew-flat-mem1-1` profile and the
`homebrew-vi-1` profile described in [the homebrew profile](homebrew-profile.md) and
[the video-interface profile](homebrew-vi-profile.md). It runs the same restricted instruction subset,
the same original DOL/ELF loading, the same 24 MiB of RAM, the same guest time and the same video
interface, and adds one device behind the hardware window: a serial-interface (SI) register file with
four controller ports and manual standard-pad transfers. Capabilities are static per profile: this
profile reports everything `homebrew-vi-1` reports plus `GC_CAP_INPUT` (16), a sum of 7735 (7719 + 16);
the video profile stays 7719, the flat profile 1543 and the synthetic profile 7, and none of them
accepts `GC_CAP_INPUT`.

This profile covers the SI register file and standard-pad transfers only. It has no poll scheduling
and no public pad or rumble API yet; the poll-delivery path described below exists only behind a private
test seam and is not a public or scheduled capability. Scheduling and the public API arrive in later phases (17 and 18) and are not described
here as available. Nothing in this profile has been compared with hardware. What it does not claim:

- spec-derived, hardware-unverified: every behavior below that no cited source fixes is a project rule.
- rule-following, not hardware accuracy: agreement between the C code and the oracle shows that the rules are applied as written.
- no SI interrupt delivery: the masks are stored and the status bits are set, but no line is computed.
- no libogc or retail compatibility claim: a raw-register guest passing says nothing about library pad code or any game.

Also out of scope: devices other than the standard pad, analog modes 0-2 and 4, command 0x42, command
0x43, the EXI side of SIEXILK and any timing of a transfer.

## Register file

One 256-byte block of 32-bit registers at 0xCC006400. Only aligned 32-bit accesses reach a register;
8-bit and 16-bit accesses, misaligned words, the holes and every offset past the block fault with no
state change. The block is the second region behind the hardware window; the video block stays the first,
and an address in the window that no region claims faults.

| Offset | Name | Access | Stored bits | Reset |
|--------|------|--------|-------------|-------|
| 0x00 + 0x0C n | OUTBUF n | read/write | 23:0 (command 23:16, output byte 0 15:8, output byte 1 7:0); 31:24 read 0 | 0 |
| 0x04 + 0x0C n | INBUFH n | read-only, a store is accepted and ignored | ERRSTAT 31, ERRLATCH 30, data 29:0 | 0 |
| 0x08 + 0x0C n | INBUFL n | read-only, a store is accepted and ignored | data 31:0 | 0 |
| 0x30 | SIPOLL | read/write | 25:0 (X 25:16, Y 15:8, EN 7:4, VBCPY 3:0); stored only, nothing is scheduled | 0 |
| 0x34 | SICOMCSR | mixed | see below | 0 |
| 0x38 | SISR | mixed | see below | 0 |
| 0x3C | SIEXILK | read/write | bit 31 only; stored, no behavior | 0 |
| 0x40..0x7C | holes | fault | none | none |
| 0x80..0xFC | SIBUF | read/write, 32 words | all 32 bits; byte 0 of a buffer is the top byte of the word at 0x80 | 0 |

SICOMCSR fields: TCINT 31 (write 1 clears), TCINTMSK 30 and RDSTINTMSK 27 (stored only), COMERR 29
(read-only), RDSTINT 28 (read-only, the OR of the four RDST bits), OUTLNGTH 22:16, INLNGTH 14:8, CHANNEL
2:1 and TSTART 0. The writable fields are exactly the mask 0x487F7F06; TSTART is never stored and never
reads set. Bits 26:24, 7 and 6 are not stored.

SISR holds one six-bit field per channel n at shift 24 - 8n (channel 0 at 29:24, channel 3 at 5:0):
UNRUN 0, OVRUN 1, COLL 2, NOREP 3, WRST 4, RDST 5. The four error bits are write-1-clear, and clearing
NOREP of a channel also clears that channel's ERRLATCH. RDST and WRST ignore stores. Bit 31 is accepted,
reads 0 and has no effect. Every register, buffer, lock and status bit resets to 0.

## Standard-pad commands

A manual transfer reads its command bytes from SIBUF byte 0 onward and writes the response to SIBUF from
byte 0. The INBUF words are written only by the poll path, and OUTBUF is the command source of every
poll. Lengths are ((field - 1) & 0x7F) + 1, so 0 means 128.

| Command | Transmit bytes | Response bytes | Meaning |
|---------|----------------|----------------|---------|
| 0x00 and 0xFF | 1 | 3 | ID: 09 00 00 (third byte fixed at 0x00) |
| 0x40, mode byte 3 | 3 (command, mode, motor) | 8 | analog mode 3 poll from the host pad store |
| 0x41 | 1 | 10 | origin: neutral by project rule |
| 0x42 and everything else | n/a | n/a | refused |

Mode-3 response bytes: byte 0 is `0 0 N S Y X B A` with N always 0; byte 1 is `1 L R Z U D Rt Lt` with
bit 7 always 1; then stick X, stick Y, C-stick X, C-stick Y, left trigger, right trigger. Sticks and
triggers are unsigned wire bytes with 0x80 neutral for sticks. The digital trigger clicks and the analog
trigger bytes are independent. Button wire bits in the 16-bit word byte 0 << 8 | byte 1: A 0x0100,
B 0x0200, X 0x0400, Y 0x0800, Start 0x1000, Left 0x0001, Right 0x0002, Down 0x0004, Up 0x0008, Z 0x0010,
R 0x0020, L 0x0040; the host store keeps exactly the mask 0x1F7F. The neutral origin is: no buttons,
bit 7 of byte 1 set, sticks and C-stick 0x80, triggers 0, analog A and B 0. The motor byte decodes as
1 run, 2 stop-hard and every other value (including 3) stop.

Two marker families are kept apart. A disconnected port reports NOREP, ERRSTAT and ERRLATCH, with COMERR
and TCINT on a manual transfer and no RDST. An attached port that gets a request the profile cannot
serve (an unknown command, command 0x40 with a mode byte other than 3, command 0x42, or an out length
shorter than the command) sets UNRUN, with COMERR and TCINT on a manual transfer; NOREP, ERRSTAT and
ERRLATCH stay untouched, SIBUF stays untouched, and a poll writes no INBUF and sets no RDST.

## Transfers, status and the read lock

A manual transfer completes synchronously at the SICOMCSR store: TSTART never reads set and TCINT reads 1
after the store. The store order is fixed: clear TCINT if the stored word has bit 31 set, store the
writable fields, then run the transfer when bit 0 is set. COMERR is cleared at the start of every TSTART.
A success clears ERRSTAT of the channel. An out length longer than the command needs is ignored; an in
length shorter than the response truncates it; the bytes from the response length up to the in length
are written as zero.

The poll path takes the command from OUTBUF and accepts only 0x40 with mode 3. A successful poll writes
INBUFH (ERRSTAT 0, ERRLATCH unchanged, data bits 29:0 from response bytes 0 to 3 with the top two bits of
byte 0 dropped) and INBUFL (bytes 4 to 7), sets RDST of the channel and delivers the motor level. Reading
INBUFH locks the pair of that channel and clears its RDST; reading INBUFL releases the lock and clears
RDST. A poll while the lock is set is skipped: no write, no RDST, no queue and no replay slot; the next
poll instant retries. The alternative of applying the poll at unlock was rejected because it needs a
snapshot slot. RDST set means new data, and an INBUF read clears it.

## Oracle and independence

`tools/si_reference.py` holds the tables above as literals (T1 register map, T2 bit fields, T3 mode-3
layout, T4 refused modes, T5 commands and lengths, T6 ID and origin, T7 motor encodings, T8 button wire
map) and derives every tagged literal and every hand-assembled guest word of the SI test files from them
and from its own register-level model. It is stdlib-only, runs under `python3 -I`, rejects any import
outside an allow-list through an AST gate with planted-import controls, shares no code with the C core and
never reads build output. Each table row carries two or more source letters, or an explicit
single-source or project-defined tier, and a mechanical check enforces that. Independence is
process-level, not source-level: the sources share one lineage, so the letter count is documentation
consistency. Agreement shows rule-following, not hardware accuracy.

## Project-defined choices and conflicts

Where the sources disagree, or where only one source speaks, the project choice is written down and
labeled spec-derived, hardware-unverified. Source letters refer to the Sources section.

| Conflict id | Positions | Project choice |
|-------------|-----------|----------------|
| `rdst_polarity` | A reads inverted (set means no new data); B and D: set means new data, cleared by the read | set means new data; an INBUF read clears it |
| `inbuf_lock` | A: a high-word read locks both words until the low word is read; B needs no lock; D has none and clears RDST on either read | lock on a high read, released by a low read; a poll during the lock is skipped |
| `siexilk_bit` | A and B: lock is bit 31; D uses bit 0 | bit 31 stored, no behavior |
| `stick_range` | A: about 32 to 224; B: its own host clamp regions; D: center 0x80, radius 0x7F | wire bytes carried unchanged with 0x80 neutral; range and clamps are host policy |
| `poll_y_unit` | A: Y polls per frame; B writes 2; D ignores Y and its comment fits per field | Y stored only in this phase |
| `sicomcsr_channel_bits` | A unclear; B and D: bits 2:1 | bits 2:1 select the port |
| `sipoll_reset` | B init writes X 246, Y 2; D resets X to 492 | every register resets to 0 |
| `motor_value_3` | B masks the value with 3; D runs the motor only for 1 | 1 run, 2 stop-hard, every other value including 3 stops |
| `mode1_cy_anomaly` | one B line takes the mode-1 C-stick Y from a position inconsistent with the nibble layout; C and D agree with the layout | mode 1 is refused here, so no packing is adopted |
| `id_third_byte` | C: carries last analog mode, motor state and error bits; D returns 0 | third byte fixed at 0x00 |
| `poll_first_offset` | A states only a minimum of 7 lines before the first poll; D has a code constant of 15 half-lines after the field boundary | first poll 15 half-lines of the latched width after the field start (spec-derived, hardware-unverified) |
| `poll_x_unit` | A: X counts lines; D steps 2 x X half-lines | step 2 x X half-lines, with X below 7 treated as 7 (spec-derived, hardware-unverified) |
| `poll_en_gate` | D's poll path does not consult EN and reads every channel; A: EN enables each channel | a poll serves only the ports whose latched EN bit is set (spec-derived, hardware-unverified) |
| `motor_delivery_event` | D: output data reaches the devices through the SISR write that sets WR; A and B: OUTBUF then a SISR write | OUTBUF is read at the poll or at TSTART; the SISR write bit stays a no-op (spec-derived, hardware-unverified) |
| `poll_latch_point` | D reads the half-line width and field length at the field boundary | half-line width, field length and SIPOLL are latched at the field start (spec-derived, hardware-unverified) |

Further project-defined rules, each in the oracle with the tier project-defined: reset values all 0,
OUTBUF reserved bits read 0, INBUF stores ignored, the holes fault, the length rule, the refusal marker,
the poll-path restriction to 0x40 mode 3, the poll-during-lock skip, RDST cleared by either INBUF word,
N bit forced 0, the neutral origin, the motor decode and the SISR bit-31 no-op.

### Poll specification source checks

The roadmap named four open source checks for the poll specification. Each is resolved by a project rule or
logged as unresolved and project-defined. All dispositions are labeled spec-derived, hardware-unverified. Source
D is GPL-2.0-or-later: it was read for facts only, nothing is copied, and it is never an expected-value source.
The D files were read during Phase 17 research on 2026-12-01 and were not re-fetched while this section was
written.

| Source check | Disposition |
|--------------|-------------|
| RDST clear point | Resolved by project rule. D clears RDST on a read of either INBUF word and has no lock; B reads the high then the low word with interrupts off. The Phase 16 rule stands: an INBUF read of either word clears RDST. |
| INBUF lock against a second code source | Unresolved, project-defined. The lock is described by one document (A); the second code source (D) has no lock and B does not need one. The `inbuf_lock` rule stands: a poll during the lock is skipped and the next instant retries. |
| First-poll offset and X units | Adopted from the one code source: first poll 15 half-lines of the latched width after the field start, step 2 x X half-lines, X floor 7. A states lines and a minimum of 7. Logged as `poll_first_offset` and `poll_x_unit`; Y stays stored-only (`poll_y_unit`). |
| Motor-field delivery events | D delivers output data only through the SISR write that sets WR and its poll path does not consult EN. The project reads OUTBUF at each poll and at TSTART, honors the latched EN bit and keeps the SISR bit-31 write a no-op. Logged as `motor_delivery_event` and `poll_en_gate`. The register-latch rule is logged as `poll_latch_point`. |

Public sources (retrieval 2026-12-01 by research; the A and B pages were not re-fetched):

- D, poll constants and step: https://raw.githubusercontent.com/dolphin-emu/dolphin/master/Source/Core/Core/HW/VideoInterface.cpp
- D, INBUF reads and output path: https://raw.githubusercontent.com/dolphin-emu/dolphin/master/Source/Core/Core/HW/SI/SI.cpp
- A, SIPOLL text: https://hitmen.c02.at/files/yagcd/yagcd/chap5.html
- B, motor sequence and read order: https://github.com/devkitPro/libogc (the motor sequence is recalled, not verified, and not load-bearing)

## Verification inventory

- `python3 -I tools/si_reference.py --self-test`: the oracle's own controls (changed literal, renamed
  and duplicated tags, changed and dropped vector rows, a removed conflict, a changed table mask, a row
  with too few sources, planted imports) and the independent known answers.
- `python3 -I tools/si_reference.py --tags --file NAME` and `--rows --file NAME`: the tag table and the
  guest word rows each C test must carry.
- `python3 -I tools/si_reference.py --check-doc docs/homebrew-si-profile.md`: this document names every
  conflict id and carries the four non-claim phrases.
- `build/si_api` (`tests/si_api.c`, six cases): `si_profile_caps` 41 checks, `si_region_seam` 875,
  `si_register_table` 153, `si_width_matrix` 460, `si_fault_postconditions` 9010, `si_status_w1c` 63. Its
  oracle check prints `SI_REF_PASS vectors=9 tags=144`.
- `build/si_transfer_api` (`tests/si_transfer_api.c`, six cases): `si_command_vectors` 207, `si_refusals` 296,
  `si_disconnected` 44, `si_lock_rdst` 64, `si_tstart_sync` 38 and `si_stream_fuzz` 4151. Its oracle check
  prints `SI_REF_PASS vectors=10 tags=176`. Both executables run through the allocation-test library
  and its private seams, which are absent from the installed archive and the public header.
- `si_stream_fuzz`: seed 0x51A0F00D, 64 programs of at most 48 accesses, each replayed on a fresh machine
  after a fault. The final state digest 0x4E63F2594E9571B5 and the six event counters (faults 56,
  no-response 4, refusals 14, locks 32, RDST 18, TSTART 5) equal the oracle's, and every counter is nonzero.
- Two exit-42 controls: `si_api --wrong-result` and `si_transfer_api --wrong-result` each print
  `EXPECTED_SI_WRONG_RESULT` on stderr and exit 42, so a harness that reported success there would be
  shown to prove nothing. The gate accepts only that exact marker and code.
- The gate enrolls the two executables by stage: stage 16a (`si_api`) and stage 16b (`si_transfer_api`), each
  landed by a marker file and its CTest name in one commit. A receipt lists the landed stages, and phase
  close compares them with the expected set recorded in the baseline.
- Probe and gate outcome: one pinned compile of the draft guest gave the outcome within-cut with a margin of 2
  semantic and 3 total forms (the margin is small, a code edit can change the forms, so re-probe rather than
  reason). The recorded report is `fixtures/si-probe/probe-report.json`. It measures compiled
  instruction forms only; nothing ran the guest.

Scratch-copy mutation checks (each ran on an archive copy of the committed tree outside the repository, after an
unmutated control that passed, with one build and a targeted CTest run limited to 120 s; a build error or a
timeout never counted as a detection). They are outside the canonical check; the canonical mutation campaign is
planned for a later phase.

| Campaign | Mutant | Detecting cases |
|----------|--------|-----------------|
| region table | `vi_span_shrunk_to_0x3c` | `mmio_width_matrix`, `private_vi_stream` |
| region table | `window_miss_no_fault` | `window_fault_postconditions`, `mmio_width_matrix` |
| region table | `vi_read32_halves_swapped` | `mmio_width_matrix`, `vi_one_deadline`, `video_guest_oracle`, `video_split_invariance`, `video_controls` |
| register file | `needs_input_off` | `window_fault_postconditions`, `si_region_seam` |
| register file | `hole_rw` | `si_width_matrix`, `si_fault_postconditions` |
| register file | `sisr_write_through` | `si_status_w1c` |
| register file | `reset_keeps_sibuf` | `si_register_table`, `si_fault_postconditions` |
| register file | `outbuf_mask_wide` | `si_register_table` |
| register file | `first_row_for_any` | `si_region_seam`, `si_register_table`, `si_width_matrix`, `si_fault_postconditions`, `si_status_w1c` |
| transfers | `lock_off` | `si_lock_rdst`, `si_stream_fuzz` |
| transfers | `rdst_kept` | `si_lock_rdst`, `si_stream_fuzz` |
| transfers | `tcint_stored` | `si_status_w1c`, `si_tstart_sync`, `si_stream_fuzz` |
| transfers | `norep_unrun_swap` | `si_status_w1c`, `si_refusals`, `si_disconnected`, `si_stream_fuzz` |
| transfers | `stride_0x10` | ten cases, including `si_command_vectors` and `si_lock_rdst` |
| transfers | `trigger_click_swap` | `si_command_vectors`, `si_lock_rdst`, `si_stream_fuzz` |
| transfers | `zero_fill_off` | `si_command_vectors`, `si_tstart_sync`, `si_stream_fuzz` |

Equivalent mutants, recorded and not counted: `vi_span_off_by_one` (an aligned word start is at most 0x7C, offsets
0x4C to 0x7C are holes in the video table, and a grown span is masked by the moved offset guard and by the table
lookup, so every access result is identical). The earlier equivalent `window_any_to_vi_row` was equivalent only
while the video block was the sole region; with the SI region present it is `first_row_for_any` above and is
detected. In `stride_0x10` the displaced SIPOLL, SICOMCSR and SISR registers are dropped, so it is a crude
layout mutant; its detection shows the offsets are checked, not that each register moved in isolation.
`trigger_click_swap` exchanges the two analog trigger bytes and the two digital click bits together.

## Sources

Public sources read for facts only. Nothing is vendored or quoted; offsets, bit positions and byte
layouts are re-expressed in project words and the project's own table layout. No page was fetched while
this document was written; every source line below is marked as not re-fetched.

- A: community GameCube register document, serial-interface, processor-interface and joy-bus chapters, https://hitmen.c02.at/files/yagcd/yagcd/chap5.html and https://hitmen.c02.at/files/yagcd/yagcd/chap9.html. License status: no license text found. Retrieval: not re-fetched.
- B: homebrew library code that ran on hardware, `si.c`, `pad.c` and their headers, https://github.com/devkitPro/libogc. License status: zlib-style repository license, with BSD notices on some portions; the pad and serial-interface files carried no per-file header in the copy read. Retrieval: not re-fetched.
- C: joybus header library, https://github.com/loopj/libjoybus. License status: MIT. Retrieval: not re-fetched.
- D: emulator source, SI and processor-interface files, https://github.com/dolphin-emu/dolphin, corroboration only. License status: GPL-2.0-or-later per file, so facts only: no code, comment or table copied and never an expected-value source. Retrieval: not re-fetched.
