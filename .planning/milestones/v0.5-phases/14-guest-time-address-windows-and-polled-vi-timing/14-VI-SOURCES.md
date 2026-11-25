# Phase 14 VI register second-source record (VI-01)

Retrieved: 2026-11-25

The retrieval date is the UTC date of the single fetch session. Both documents were fetched once over HTTPS
(status 200), read from local copies, and are not vendored. Notes below are in project words: only facts
(offsets, widths, field positions, documented defaults) are recorded, never source text, tables or macro names.

| Id | Source | URL | Fetched |
|----|--------|-----|---------|
| A | Community register document, chapter 5, section 5.3 (VI) | https://hitmen.c02.at/files/yagcd/yagcd/chap5.html | 549,780 bytes, sha256 bba6982d206d4a1d567a656bb0fd4cc5005334c420944d207bad93cf9e20678f |
| B | Homebrew library video code that ran on hardware (default-branch head at fetch; the digest identifies the bytes read) | https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/video.c | 77,575 bytes, sha256 b17c222e1ff9492e4333674a2a603a6cc25f8ba0368c2d1c68270525c275eb11 |

License status of both sources (read-only study, no copying) is carried from the phase research and was not
re-checked in this session.

## Method and tier rule

B addresses the block as an array of 16-bit words, so its word index times two is the byte offset used below.
A lists each register as 2 or 4 bytes; every row here is one 16-bit half, with a 4-byte register split into a
high half (lower address) and a low half. Tier of a row:

- two-source: both sources confirm the offset, the 16-bit access and the field positions the project keeps.
  A part only one source describes is named in the facts cell.
- single-source: only one source confirms the row (or its field layout); the cell says which and why.
- project-defined: neither source fixes the stored layout of the row.

Reset values are always project-defined (no firmware or console-state claim); each facts cell says whether the
documented defaults agree. The eleven timing-critical rows (VTR 0x00, HTR0 0x04 and 0x06, VTO 0x0C and 0x0E,
VTE 0x10 and 0x12, DPV 0x2C, DPH 0x2E, DI0 0x30 and 0x32) must be two-source for VI-01 to close.

## Register rows

| Offset | Project name | Confirmed facts | Tier |
|--------|--------------|-----------------|------|
| 0x00 | VTR | A: 2-byte register at the block start; equalization length in half-lines in bits 3:0, active lines per field in bits 13:4; NTSC default 0x0F06. B: word 0, composed as active lines left-shifted 4 or-ed with the equalization count; its NTSC table has 6 and 240, which is 0x0F06. Project mask 0x3FFF, reset 0x0F06 (project-defined, equals both). | two-source |
| 0x02 | DCR | A: 2-byte register; enable bit 0, reset bit 1, non-interlace bit 2, 3D bit 3, two display-latch enables at 5:4 and 7:6, video format at 9:8. B: word 1; writes 0x02 then 0 to pulse reset, composes format<<8 with interlace<<2 and enable bit 0, sets 3D at bit 3, tests bit 0 for enable. The latch enables (7:4) are described by A only. Project mask 0x03FF, reset 0x0000 (VI disabled at reset by owner decision; A shows 0x0001 as its NTSC default, see conflict log); project-defined. | two-source |
| 0x04 | HTR0 high | A: 4-byte register at 0x04; burst start in register bits 30:24 and burst end in bits 22:16, i.e. high-half bits 14:8 and 6:0; NTSC default 0x476901AD. B: word 2 is start<<8 or-ed with end; its NTSC table has start 0x47 and end 0x69. Project mask 0x7F7F, reset 0x4769 (equals both). | two-source |
| 0x06 | HTR0 low | A: half-line width in bits 8:0 (9 bits), NTSC default 0x01AD. B: word 3 holds the half-line width (table value 0x1AD = 429), and its position code divides the horizontal count by it to pick the half-line. Project mask 0x01FF, reset 0x01AD (equals both). | two-source |
| 0x08 | HTR1 high | A: 4-byte register at 0x08; blank start is 10 bits at register bits 26:17 (high-half bits 10:1) and the top bit of blank end sits at register bit 16 (high-half bit 0); NTSC default 0x02EA5140. B: word 4 is the blank-end overflow bit or-ed with blank start left-shifted 1, derived from table values and the display origin. Project mask 0x07FF, reset 0x02EA (equals A; B's value depends on the mode set). | two-source |
| 0x0A | HTR1 low | A: low half carries the rest of blank end in bits 15:7 and a 7-bit sync width in bits 6:0; default 0x5140. B: word 5 is blank end left-shifted 7 or-ed with the sync width; B's table has sync width 0x40 and blank end 0xA2, and 0xA2<<7 or 0x40 is 0x5140. Project mask 0xFFFF, reset 0x5140. | two-source |
| 0x0C | VTO high | A: 4-byte register at 0x0C (odd-field vertical timing); post-blanking half-lines in register bits 25:16, i.e. high-half bits 9:0; NTSC default 0x00030018. B: word 6 carries the odd-field post-blanking count (its table has 3, adjusted for the display origin). Project mask 0x03FF, reset 0x0003 (equals both). | two-source |
| 0x0E | VTO low | A: pre-blanking half-lines in register bits 9:0 (low half). B: word 7 carries the odd-field pre-blanking count (its table has 24, adjusted for the display origin and active height). Project mask 0x03FF, reset 0x0018 (equals both). | two-source |
| 0x10 | VTE high | A: 4-byte register at 0x10 (even-field vertical timing); post-blanking in high-half bits 9:0; NTSC default 0x00020019. B: word 8 carries the even-field post-blanking count (its table has 2, adjusted). Project mask 0x03FF, reset 0x0002 (equals both). | two-source |
| 0x12 | VTE low | A: pre-blanking in low-half bits 9:0. B: word 9 carries the even-field pre-blanking count (its table has 25, adjusted). Project mask 0x03FF, reset 0x0019 (equals both). | two-source |
| 0x14 | BBEI high | A: 4-byte register at 0x14, burst-blanking start (5 bits, 4:0) and end (11 bits, 15:5) for the field 3 pair in the high half and the field 1 pair in the low half; NTSC default 0x410C410C; A's mnemonic for this register names the even field while its description says odd (naming conflict, see conflict log). B: word 10 is field-3 end<<5 or-ed with start; table end 0x208 and start 0x0C give 0x410C. Storage only. Project mask 0xFFFF, reset 0x410C (equals both). | two-source |
| 0x16 | BBEI low | A: the field 1 pair of the same register. B: word 11 is field-1 end<<5 or-ed with start; table values again give 0x410C. Storage only. Project mask 0xFFFF, reset 0x410C. | two-source |
| 0x18 | BBOI high | A: 4-byte register at 0x18, the same layout for the field 4 pair (high half) and field 2 pair (low half); NTSC default 0x40ED40ED; the mnemonic and description disagree here too. B: word 12 is field-4 end<<5 or-ed with start; table end 0x207 and start 0x0D give 0x40ED. Storage only. Project mask 0xFFFF, reset 0x40ED (equals both). | two-source |
| 0x1A | BBOI low | A: the field 2 pair. B: word 13 is field-2 end<<5 or-ed with start, again 0x40ED. Storage only. Project mask 0xFFFF, reset 0x40ED. | two-source |
| 0x1C | TFBL high | A: 4-byte register at 0x1C, top-field base for the left picture: bit 28 page-offset flag, bits 27:24 horizontal offset of the first pixel, bits 23:9 address, bits 31:29 zero, bits 8:0 documented as unused. B: word 14 is the flag at bit 12, the offset at bits 11:8 and address bits 23:16 in bits 7:0. Storage only, meaning is Phase 15. Project mask 0x1FFF, reset 0 (A shows a nonzero default, project-defined; see conflict log). | two-source |
| 0x1E | TFBL low | A: low half carries address bits 15:0 (low 9 documented as unused). B: word 15 is the low 16 bits of the address, all written. Project stores all 16 bits, mask 0xFFFF, reset 0 (conflict log). | two-source |
| 0x20 | TFBR high | A: 4-byte register at 0x20, top-field base for the right picture (3D mode only), address in register bits 23:9. B: word 16, address bits 23:16, written only in 3D mode. Project stores a superset mask 0x1FFF (wider than A, which has only the address bits), reset 0 (project-defined). | two-source |
| 0x22 | TFBR low | A: address bits 15:9 in the low half (bits 8:0 documented zero). B: word 17, address low 16 bits, written only in 3D mode. Project mask 0xFFFF superset, reset 0 (project-defined). | two-source |
| 0x24 | BFBL high | A: 4-byte register at 0x24, bottom-field base for the left picture, same layout as the top-field left register. B: word 18 is address bits 23:16 with no flag or offset bits (those are set only in the top register). Project mask 0x1FFF, reset 0 (A shows a nonzero default; conflict log). | two-source |
| 0x26 | BFBL low | A: address bits 15:0. B: word 19, low 16 bits of the address. Project mask 0xFFFF, reset 0. | two-source |
| 0x28 | BFBR high | A: 4-byte register at 0x28, bottom-field base for the right picture (3D mode only), address in register bits 23:9. B: word 20, address bits 23:16, written only in 3D mode. Project superset mask 0x1FFF, reset 0 (project-defined). | two-source |
| 0x2A | BFBR low | A: address bits 15:9 in the low half. B: word 21, low 16 bits, written only in 3D mode. Project superset mask 0xFFFF, reset 0 (project-defined). | two-source |
| 0x2C | DPV | A: 2-byte read-only register, 11-bit current line count, 1-based and counted per frame (1 at the start of pre-equalization; its example puts 264 at the first full line of the second field and 525 at the last line of the frame). B: word 22 read with an 11-bit mask, re-read until stable, and combined with DPH as twice (DPV minus 1) plus (DPH minus 1) divided by the half-line width to get the frame half-line. Both fit the project model 1 + frame half-line / 2. Computed on read, stores ignored, project-defined value 1 at tick 0 (A shows 0x0000 in its NTSC column; conflict log). | two-source |
| 0x2E | DPH | A: 2-byte read-only register, 11-bit horizontal count, 1-based, counting from 1 up to the number of samples per line and restarting each line. B: word 23 read with an 11-bit mask; its position code subtracts 1 and divides by the half-line width, so the count runs from 1 to twice the half-line width. Project: computed min(2 x half-line width, 1 + ticks since line start / 36), stores ignored, project-defined value 1 at tick 0 (A shows 0x0000; conflict log). | two-source |
| 0x30 | DI0 high | A: 4-byte register at 0x30; status in register bit 31 (cleared by writing zero there), enable bit 28, line target bits 25:16; NTSC default 0x110701AE. B: word 24 is enable (bit 12 of the half) or-ed with line target = half-lines per field / 2 + 1 = 263; word 24 is read and rewritten with bit 15 cleared to acknowledge. Project mask 0x13FF (enable and 10-bit line target; status is bit 15 and is not stored), reset 0x1107 (equals both). | two-source |
| 0x32 | DI0 low | A: column target in bits 9:0, default 0x01AE (430). B: word 25 is the half-line width plus 1 (430) when the half-line count is odd. Project mask 0x03FF, reset 0x01AE (equals both). | two-source |
| 0x34 | DI1 high | A: 4-byte register at 0x34 with the DI0 layout; NTSC default 0x10010001. B: word 26 is initialized to 0x1001 (enable, line 1) and acknowledged with bit 15 cleared. Project mask 0x13FF, reset 0x1001 (equals both). | two-source |
| 0x36 | DI1 low | A: column target bits 9:0, default 0x0001. B: word 27 is initialized to 0x0001. Project mask 0x03FF, reset 0x0001 (equals both). | two-source |
| 0x38 | DI2 high | A: 4-byte register at 0x38 with the DI0 layout; documented default 0x00010001. B only reads this half and rewrites it with bit 15 cleared; it never writes the enable or line fields. Project mask 0x13FF, reset 0x0000 (differs from A, project-defined; conflict log). | single-source (A confirms the line, enable and status fields; B confirms offset, width and the status bit only) |
| 0x3A | DI2 low | A: column target bits 9:0 with the DI0 layout. B never touches this half. Project mask 0x03FF, reset 0x0000. | single-source (A only; B never touches word 29) |
| 0x3C | DI3 high | A: 4-byte register at 0x3C with the DI0 layout; documented default 0x00010001. B reads and acknowledges bit 15 only. Project mask 0x13FF, reset 0x0000 (conflict log). | single-source (A confirms the line, enable and status fields; B confirms offset, width and the status bit only) |
| 0x3E | DI3 low | A: column target bits 9:0. B never touches this half. Project mask 0x03FF, reset 0x0000. | single-source (A only; B never touches word 31) |
| 0x48 | PICTURE_STRIDE | A: 2-byte register at 0x48 described as a source width in one 10-bit field, default 0x2850. B: word 36 is words-per-line left-shifted 8 or-ed with a stride (init 0x2828, and composed the same way when a mode is set), i.e. an 8-bit and a 7-bit field. A and B disagree on the field layout and the default (conflict log). Project name PICTURE_STRIDE, stride 7:0, words per line 14:8, mask 0x7FFF, reset 0x2828. | single-source (B fixes the layout and default; A confirms the offset and 2-byte width only) |
| 0x4A | HORIZONTAL_SCALE | A: 2-byte register at 0x4A; enable bit 12, 9-bit step bits 8:0 (unsigned fixed point, 8 fractional bits); default 0x0100. B: word 37 is 0x100 when not scaling and 0x1000 or-ed with the step when scaling. Project mask 0x11FF, reset 0x0100 (project-defined; both documents give this default or init value). | two-source |

## Confirmations that support the polled-timing plan

- Frame and field length: B's NTSC interlaced table has equalization 6, active lines 240, pre-blanking 24 and 25,
  post-blanking 3 and 2 and half-line width 0x1AD (429), so 3x6 + 24 + 2x240 + 3 = 525 and 3x6 + 25 + 2x240 + 2 =
  525 half-lines per field; the table's total half-line count is 0x20D = 525. A counts 525 lines (1050 half-lines)
  per NTSC frame. B's field test (half-line number below that count) puts the field boundary at 525 half-lines.
- DPV and DPH: B converts the pair into a frame half-line as 2 x (DPV - 1) + (DPH - 1) / half-line width, which is
  the inverse of the project model (DPV = 1 + frame half-line / 2, DPH from 1 to twice the half-line width). A's
  example (264 at the first full line of the second field, 525 at the last line) fits: that line starts at frame
  half-line 526, and 1 + 526 / 2 = 264; the last line starts at 1048, and 1 + 1048 / 2 = 525.
- DI0 target: A's NTSC default and B's composition both give enable, line 263 and column 430. With the project's
  compare rule (frame half-line = 2 x (line - 1) + (column above the half-line width)) that is half-line 525, the
  first half-line of the second field. When the beam sets the status bit, and at what granularity, is not stated by
  either source here; the polled timing plan labels it project-defined.

## Conflict log

Each entry is a difference between a source and the project value (or between the sources), with the resolution
applied in src/vi.h. Items marked "carried" come from the phase research comparison with a third implementation and
were not re-fetched in this session. The offsets, widths, masks and field positions of the eleven timing-critical
rows showed no disagreement between A, B and the planner reading.

- L1 Burst-blanking naming (A): the mnemonic of the register at 0x14 names the even field while its description
  says odd (and the reverse at 0x18). The field numbering in the contents (fields 3 and 1 at 0x14, fields 4 and 2 at
  0x18) and B's word usage agree with the descriptions. Resolution: keep the project names BBEI at 0x14 and BBOI at 0x18
  as labels only, describe them by field number, storage only, no behavior depends on it.
- L2 DCR reset: A shows 0x0001 (enabled) as its NTSC default and B enables the display when it configures a mode.
  Project reset is 0x0000 (VI disabled) by owner decision in the phase context; project-defined.
- L3 Offset 0x48 (carried C1 and confirmed live): A names it a 10-bit source width with default 0x2850; B composes
  words-per-line and stride (0x2828). Resolution: PICTURE_STRIDE, stride 7:0 and words per line 14:8, mask 0x7FFF,
  reset 0x2828; 0x2850 is the double-field stride and is not claimed.
- L4 Framebuffer low bits (carried C5, confirmed live): A calls address bits 8:0 unused; B writes all 16 low bits of
  the address. Resolution: store all 24 address bits.
- L5 Framebuffer flag and right-picture masks (carried C6): A places the page-offset flag and horizontal offset in
  both left registers and only the address in the right registers; B sets the flag only in the top-left register.
  Resolution: all four high halves store mask 0x1FFF, a superset; semantics are Phase 15 and flagged open there.
- L6 Framebuffer reset: A documents a nonzero default for the two left registers. Resolution: reset 0
  (project-defined).
- L7 DI2 and DI3 reset (carried C4, confirmed live): A documents 0x00010001; B never initializes the low halves and
  only acknowledges the status bit of the high halves. Resolution: reset 0 (disabled, line 0 never matches),
  project-defined; their enable, line and column fields are single-source (A).
- L8 DPV and DPH reset (carried C11): A shows 0x0000 in the NTSC column; the registers are dynamic here and read 1 at
  tick 0, matching A's statement that the count is 1 at the start of the frame; project-defined.
- L9 Half-line width size (carried C2): A gives 9 bits; B's values fit 9 bits; the third implementation uses 10 bits.
  Resolution: 9-bit mask 0x01FF, effective range checked by the beam plan. A's gloss on this field (a multiplier
  that yields 720) does not match its own default of 429 half-line samples and is not used.
- L10 Display-interrupt line and column width (carried C3): A gives 10 bits each; B's values fit; the third
  implementation uses 11 bits. Resolution: 10 bits (masks 0x03FF and 0x13FF).
- L11 DCR reset bit (carried C12): A says it clears all requests and idles the interface; B pulses it at init.
  Resolution: no effect, the bit reads back as written; project-defined.
- L12 Access size (carried C10): A lists a common access size of 4 for the block, with some registers 2 bytes; B only
  makes 16-bit accesses. Resolution: 16-bit native, 32-bit as two 16-bit halves (lower address first, supplying the
  high 16 bits), 8-bit faults; project-defined and hardware-unverified.
