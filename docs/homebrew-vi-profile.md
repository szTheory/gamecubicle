# homebrew-vi-1: guest time, address windows and polled video-interface timing

## Scope and non-claims

`homebrew-vi-1` (`GC_PROFILE_HOMEBREW_VI`, created only through `gc_create_homebrew_ex`) is a
third, additive profile beside the synthetic profile and the flat `homebrew-flat-mem1-1` profile
described in [the homebrew profile](homebrew-profile.md). It runs the same restricted instruction
subset, the same original DOL/ELF loading and the same 24 MiB of RAM, and adds three things: a
deterministic model clock readable through the PowerPC time base and `gc_read_guest_time`, cached,
uncached and hardware address windows with one device behind the hardware window, and a polled
video-interface (VI) register file whose line and interrupt-status registers follow closed-form
NTSC arithmetic over model time. Capabilities are static per profile: this profile reports
`GC_CAP_DIRECT_ENTRY`, `GC_CAP_BOUNDED_ADVANCE`, `GC_CAP_INSPECTION`, `GC_CAP_DOL_LOAD`,
`GC_CAP_ELF_LOAD`, `GC_CAP_GUEST_TIME` (2048) and `GC_CAP_MMIO` (4096), a sum of 7687; the flat
profile stays 1543 and the synthetic profile 7. `gc_create_homebrew` still creates the flat
profile, and `gc_load_homebrew` accepts both homebrew profiles and keeps the machine's profile.

This profile proves neither retail startup nor general GameCube homebrew compatibility. Nothing in it
has been compared with hardware. What it does not do:

- No interrupt or exception delivery: the VI status bits are polled; nothing is raised.
- No decrementer, no time-base writes, no `mtspr` beyond the existing link and count registers.
- No SI, audio, DSP, EXI, DI or GX, no PAL, no horizontal scaling behavior, no progressive or 54 MHz
  mode, no light-gun latches.
- No picture scanout, no frame API and no field-end picture latch (the picture base registers only
  store); these are a later step and no capability for them is reported.
- No cache model and no MMU or BAT model: addresses are windows, not translations.

Every behavior that no cited source fixes is labeled project-defined in the sections below, and
every project-defined behavior is hardware-unverified.

## Guest time model

Model time is counted in ticks. The numbers below are published through `gc_read_guest_time` and
through the time base.

| Quantity | Value | Basis |
|----------|-------|-------|
| `ticks_per_second` | 486,000,000 | the 486 MHz core clock figure |
| `ticks_per_retired` | 3 (K) | one fixed model constant; project-defined |
| `model_version` | 1 | changes whenever the mapping from retired instructions to ticks changes |
| `ticks` | 3 x instructions retired since reset or replacement | 64-bit |
| `timebase` | `ticks / 12` (integer division) | time base is bus clock / 4: 162 MHz / 4 = 40.5 MHz = 486 MHz / 12 |
| time base at reset and at replacement | 0 | project-defined; no firmware or console-state claim |

Ticks are model ticks of retired work, never hardware cycles. They are not a measure of how long
the guest would take on a console, and this profile makes no timing-accuracy and no compute-margin
claim. `model_version` is the contract for the mapping: any change to K, the time-base divisor or
the tick rate raises it, and every time-derived expectation moves with it.

K = 3 is arbitrary in the sense that matters: it is a model choice, not a measurement of the
processor. Any K up to 3 keeps one VI deadline inside one advance call (see Polled timing); 3 was
picked because the measured advance-only throughput on the development host was well above the
486 / 3 = 162 million instructions per second that real-time play would need at that K. Changing K
bumps `model_version`.

The time base follows the processor documentation: it increments at one quarter of the bus clock,
and the 162 MHz bus and 486 MHz core figures agree between the public library header and the
public emulator source cited in Sources. That the console's own processor matches the documented
750-family time base is an assumption (its own manual is not public), recorded as project-defined.

Reads of the time base, on this profile only:

- Both spellings are accepted: `mfspr` (extended opcode 339) and the ISA-named `mftb` (extended
  opcode 371), with time-base register 268 (low word, TBL) or 269 (high word, TBU), any destination
  register and all reserved bits zero. A compiler is free to spell the low read either way.
- The value is the time base as it stood before the reading instruction: instruction index i of a
  guest started at reset reads TBL = floor(3 i / 12) = floor(i / 4).
- TBL is the low 32 bits and TBU the high 32 bits of the 64-bit time base, so TBL wraps at 2^32
  while TBU counts the wraps. A guest that needs a consistent 64-bit value uses the usual
  TBU, TBL, TBU retry sequence.
- Reads only. `mtspr` to a time-base register, `mfspr` of the supervisor numbers 284 and 285,
  `mftb` of any other register number, every other special-purpose register and any set reserved
  bit stay unsupported, as do these four words on the flat and synthetic profiles.
- A faulting or refused word retires nothing and adds no time. Time stops at a sticky stop; a
  reset or a successful `gc_load_homebrew` restarts it at 0.

`gc_read_guest_time(machine, out)` fills a 32-byte, size-prefixed structure (`struct_size`,
`ticks_per_second`, `ticks_per_retired`, `model_version`, `ticks`, `timebase`). The caller sets
`struct_size` first. A profile without `GC_CAP_GUEST_TIME` returns `GC_UNSUPPORTED_CAPABILITY`
before `struct_size` is read and leaves the output untouched; NULL arguments or a `struct_size`
below the v1 size return `GC_INVALID_ARGUMENT` with the output untouched.

`gc_create_homebrew_ex(options, content, size, out)` takes `{struct_size, flags, profile, format}`.
It returns `GC_INVALID_ARGUMENT` before any allocation for NULL `options` or `out`, a `struct_size`
below the v1 size, nonzero `flags`, or a profile other than the two homebrew profiles (including the
synthetic profile and unknown values); a larger `struct_size` is accepted with the tail ignored.
Content errors then follow `gc_create_homebrew`. Every failure leaves `*out` untouched.

TBL wraps after 2^34 = 17,179,869,184 retired instructions, which no black-box test can run.
The wrap is checked through a private test seam that moves model time directly; the seam exists
only in the separately compiled allocation-test library and neither the installed archive nor the
public header names it.

## Address windows

All three windows exist on `homebrew-vi-1` only; the flat profile still faults outside its one
cached window and its evidence is unchanged.

| Window | Range | Behavior |
|--------|-------|----------|
| cached | `0x80000000` to `0x817FFFFF` | the 24 MiB RAM, as on the flat profile |
| uncached | `0xC0000000` to `0xC17FFFFF` | the same 24 MiB through a second address |
| hardware | `0xCC000000` to `0xCC00FFFF` | one device, the VI register block at `0xCC002000`; every other offset faults |

- The cached and uncached windows are coherent aliases: a store through one is at once visible
  through the other for 8-, 16- and 32-bit stores, 16- and 32-bit loads, `dcbf` and instruction
  fetch. Real hardware keeps caches that need flushes; this model has none, so these aliases hide
  missing cache flushes in a guest. That difference is project-defined and hardware-unverified.
- Instruction fetch is allowed from the uncached alias (project-defined). Fetch from the hardware
  window, from outside the windows or from a misaligned address ends in `GC_FETCH_FAULT` with
  instruction 0, as for the flat profile.
- `dcbf` accepts uncached-alias RAM and faults in the hardware window.
- `gc_read_memory` keeps its contract: only the cached window is accepted. The uncached and hardware
  windows return `GC_INVALID_ARGUMENT` with the caller's buffer untouched, so the inspector never
  causes a device side effect. Loading content is unchanged and accepts cached-window addresses only.
- Everything else faults with `GC_MEMORY_FAULT` and the same postconditions as before: the word is
  recorded, registers, CR, LR, CTR, RAM, model time and the VI state are unchanged, the stop is
  sticky until reset, and update-form loads and stores do not change their base register.
- Address arithmetic is modular 32-bit, offsets are range-checked before any pointer is formed, and
  an alias access that crosses the end of RAM faults.

Widths in the hardware window (project-defined, hardware-unverified):

- 16-bit loads and stores are native and must be naturally aligned.
- A 32-bit access must be word aligned and is two sequential 16-bit accesses: the lower-address half
  first, supplying the high 16 bits of the word, then the next half. Composition is pinned both
  ways by the width vectors (a word read of a register pair equals the two half reads in that
  order; a word store of HTR0 sets its high and low halves), and a mutant that swaps the halves is
  detected. No register in this phase has a side effect that depends on the order, so the order
  is stated as the contract that a future order-sensitive device must keep.
- The implementation looks up both halves of a 32-bit access before touching either, so a fault
  leaves no partial effect. With the present register file no word-aligned access has exactly one
  mapped half, so this atomicity is not observable through the public API and is not claimed as tested.
- 8-bit accesses and any misaligned access fault, whether or not the address is mapped.
- Stores to DPV and DPH are ignored without a fault. Every offset that is not a listed register
  half faults.

## VI register table

The block starts at `0xCC002000`. A table row is one 16-bit half: a 32-bit register is a high half
at the lower offset and a low half at the next. Names are project names. The mask is the set of
bits a store keeps; a store reads back as `value & mask`. Reset values are project-defined and make
no claim about any firmware or console state. Source tiers: two-source means two public sources
agree on the offset, the 16-bit access and the field positions kept; single-source means only one
does (the table says which); A is the community register document and B is the video code of a
homebrew library that ran on hardware (see Sources). Facts were re-expressed; no layout text,
table or macro name was copied.

| Offset | Name | Width | Reset | Mask | Meaning | Source tier |
|--------|------|-------|-------|------|---------|-------------|
| 0x00 | VTR | 16 | 0x0F06 | 0x3FFF | equalization half-lines (3:0), active lines per field (13:4); timing register | two-source |
| 0x02 | DCR | 16 | 0x0000 | 0x03FF | enable (0), reset (1, no effect), non-interlace (2), 3D (3), latch enables (7:4), video format (9:8); stored only | two-source |
| 0x04 | HTR0 high | 16 | 0x4769 | 0x7F7F | burst start (14:8), burst end (6:0); timing register, no consumer in this phase | two-source |
| 0x06 | HTR0 low | 16 | 0x01AD | 0x01FF | half-line width in sample periods (8:0); timing register, effective range 342 to 511, else 429 | two-source |
| 0x08 | HTR1 high | 16 | 0x02EA | 0x07FF | blank start (10:1), top bit of blank end (0); timing register, no consumer in this phase | two-source |
| 0x0A | HTR1 low | 16 | 0x5140 | 0xFFFF | rest of blank end (15:7), sync width (6:0); timing register, no consumer in this phase | two-source |
| 0x0C | VTO high | 16 | 0x0003 | 0x03FF | first-field post-blanking half-lines (9:0); timing register | two-source |
| 0x0E | VTO low | 16 | 0x0018 | 0x03FF | first-field pre-blanking half-lines (9:0); timing register | two-source |
| 0x10 | VTE high | 16 | 0x0002 | 0x03FF | second-field post-blanking half-lines (9:0); timing register | two-source |
| 0x12 | VTE low | 16 | 0x0019 | 0x03FF | second-field pre-blanking half-lines (9:0); timing register | two-source |
| 0x14 | BBEI high | 16 | 0x410C | 0xFFFF | burst blanking, fields 1 and 3: field 3 pair; storage only | two-source |
| 0x16 | BBEI low | 16 | 0x410C | 0xFFFF | burst blanking, fields 1 and 3: field 1 pair; storage only | two-source |
| 0x18 | BBOI high | 16 | 0x40ED | 0xFFFF | burst blanking, fields 2 and 4: field 4 pair; storage only | two-source |
| 0x1A | BBOI low | 16 | 0x40ED | 0xFFFF | burst blanking, fields 2 and 4: field 2 pair; storage only | two-source |
| 0x1C | TFBL high | 16 | 0x0000 | 0x1FFF | top-field picture base, left: page-offset flag (12), horizontal offset (11:8), address (23:16); storage only | two-source |
| 0x1E | TFBL low | 16 | 0x0000 | 0xFFFF | top-field picture base, left: address (15:0); storage only | two-source |
| 0x20 | TFBR high | 16 | 0x0000 | 0x1FFF | top-field picture base, right: superset of the documented bits; storage only | two-source |
| 0x22 | TFBR low | 16 | 0x0000 | 0xFFFF | top-field picture base, right: address (15:0); storage only | two-source |
| 0x24 | BFBL high | 16 | 0x0000 | 0x1FFF | bottom-field picture base, left: flag, offset and address as TFBL high; storage only | two-source |
| 0x26 | BFBL low | 16 | 0x0000 | 0xFFFF | bottom-field picture base, left: address (15:0); storage only | two-source |
| 0x28 | BFBR high | 16 | 0x0000 | 0x1FFF | bottom-field picture base, right: superset of the documented bits; storage only | two-source |
| 0x2A | BFBR low | 16 | 0x0000 | 0xFFFF | bottom-field picture base, right: address (15:0); storage only | two-source |
| 0x2C | DPV | 16 | 0x0001 | 0x07FF | current line, 1 + frame half-line / 2 (11 bits); computed on read, stores ignored | two-source |
| 0x2E | DPH | 16 | 0x0001 | 0x07FF | horizontal count in the current line, 1 + ticks since line start / 36 capped at twice the half-line width (11 bits); computed on read, stores ignored | two-source |
| 0x30 | DI0 high | 16 | 0x1107 | 0x13FF | status (15, read only), enable (12), line target VCT (9:0) | two-source |
| 0x32 | DI0 low | 16 | 0x01AE | 0x03FF | column target HCT (9:0) | two-source |
| 0x34 | DI1 high | 16 | 0x1001 | 0x13FF | as DI0 high | two-source |
| 0x36 | DI1 low | 16 | 0x0001 | 0x03FF | as DI0 low | two-source |
| 0x38 | DI2 high | 16 | 0x0000 | 0x13FF | as DI0 high | single-source: A gives the line, enable and status fields; B confirms only offset, width and the status bit |
| 0x3A | DI2 low | 16 | 0x0000 | 0x03FF | as DI0 low | single-source: A only; B never touches this half |
| 0x3C | DI3 high | 16 | 0x0000 | 0x13FF | as DI0 high | single-source: A gives the line, enable and status fields; B confirms only offset, width and the status bit |
| 0x3E | DI3 low | 16 | 0x0000 | 0x03FF | as DI0 low | single-source: A only; B never touches this half |
| 0x48 | PICTURE_STRIDE | 16 | 0x2828 | 0x7FFF | stride (7:0), words per line (14:8); storage only | single-source: B fixes the layout and default; A confirms only offset and width |
| 0x4A | HORIZONTAL_SCALE | 16 | 0x0100 | 0x11FF | enable (12), step (8:0); storage only, no scaling is modeled | two-source |

The eleven rows the polled timing depends on (VTR, HTR0 high and low, VTO and VTE high and low, DPV,
DPH, DI0 high and low) are all two-source. A DI high half keeps its enable and line-target bits when
written; its status bit (15) is read only (see Polled timing). Every other offset in the hardware
window faults, including the filter, latch, clock-select, status and border registers of the real
block: widening the table later is additive.

## Polled timing

Model time is divided by NTSC interlaced arithmetic only. The anchors are exact and need no
emulator constant but the clock:

| Quantity | Value | Derivation |
|----------|-------|------------|
| sample period | 36 ticks | 486 MHz / 13.5 MHz |
| half-line | 15,444 ticks | 429 sample periods x 36 |
| line | 30,888 ticks | 486,000,000 / (9 / 572 MHz), the NTSC line rate from the color-subcarrier definition |
| field | 8,108,100 ticks | 525 half-lines; 486,000,000 x 1001 / 60000, the 59.94 Hz field rate |
| frame | 16,216,200 ticks | 1,050 half-lines, two fields |

At K = 3 these are 5,148 retired instructions per half-line, 2,702,700 per field and 5,405,400 per
frame; the field is about 660 advance calls at the 4096-instruction cap. The field length also follows
from the register reset values: 3 x 6 + 24 + 2 x 240 + 3 = 525 half-lines for the first field and
3 x 6 + 25 + 2 x 240 + 2 = 525 for the second.

The beam keeps one scalar deadline (the next half-line boundary) and a few counters. Rules:

- **Observation.** An instruction observes the device as of the model ticks accumulated before it. A
  boundary at tick T is therefore seen by every instruction that starts at tick T or later. This
  makes every reading a pure function of model time, independent of how the caller splits the run
  into `gc_advance` calls (the evidence runs budgets 1, 17, 4096 and irregular mixes and compares
  complete machine state).
- **One boundary per call.** One call retires at most 4096 instructions, which is 12,288 ticks, and
  the shortest permitted half-line is 36 x 342 = 12,312 ticks, so at most one half-line boundary falls
  inside any call. A compile-time assertion ties the two numbers together; this is also why K may not
  exceed 3. `gc_advance` cuts its run at the instruction whose end tick reaches the deadline and
  processes the boundary once.
- **DPV.** One plus the frame half-line divided by two, so 1 at tick 0, 263 at the start of the second
  field and 525 in the last two half-lines of the frame, then 1 again at the frame wrap.
- **DPH.** One plus the whole sample periods since the start of the current line, capped at twice the
  latched half-line width (project-defined; one source marks the meaning uncertain, and it is tested
  only for constant timing).
- **DI0 to DI3.** A status bit is set when the beam enters frame half-line 2 x (VCT - 1) +
  (1 if HCT is above the latched half-line width, else 0), for VCT of at least 1. The compare reads the
  live VCT and HCT of each register at every half-line boundary, is not evaluated at tick 0 (so a
  target of frame half-line 0 first fires at the frame wrap, tick 16,216,200), and is set whatever
  the enable bit says. A store to a DI high half can only clear its status: bit 15 of the value
  clear clears it, bit 15 set leaves it; a store never sets it. The reset programming
  (VCT 263, HCT 430 for DI0) therefore sets DI0 at tick 8,108,100, the start of the second field,
  and a program of VCT 2, HCT 1 sets it at tick 30,888.
- **Latch of the timing registers.** The five timing registers named exactly
  VTR, VTO, VTE, HTR0 and HTR1 read back at once but take effect for timing at the next field start.
  The beam consumes the equalization and active-line fields of VTR, the pre- and post-blanking halves of
  VTO (first field) or VTE (second field) and the half-line width of HTR0 low; HTR0 high and HTR1 have
  no consumer in this phase. A store in the middle of a field changes the next field, not the current one.
- **Clamps.** A latched half-line width outside 342 to 511 becomes 429; a latched field length
  (3 x equalization + pre + 2 x active lines + post) outside 1 to 2047 becomes 525. No guest
  programming gives a zero or unbounded interval, a division by a guest value or an out-of-range line
  count; a field of one half-line alternates parity and keeps DPV at 1.
- **No dependence on enable.** DCR resets to ENB = 0, so the display/scanout is not enabled. The
  beam itself does not consult ENB: the polled beam keeps counting model time regardless of ENB.

Worked polled vectors (derived independently, see Verification inventory): a guest polling DPV
for a value of at least 3 leaves its loop after exactly 20,597 retired instructions; a guest polling
the DI0 status bit programmed for VCT 2, HCT 1 leaves after 10,299, reads the bit set at tick 30,888
exactly, clears it with a store and sees it set again at tick 16,247,088 (5,415,701 retired). The four
statuses are checked as independent: a guest that programs DI0 to DI3 for frame half-lines 2, 5, 7 and 8
leaves a poll of DI2 after 36,040 retired instructions and a poll of DI3 after 41,188, clears one status
with its own store, stores to VTR and to DI0 low, and still reads the other three set, also after the start
of the second field.

## Project-defined choices and conflicts

Three documented deviations from the simple rule "every register write takes effect at the next
field start":

1. The timing registers (VTR, VTO, VTE, HTR0 and HTR1) are latched at the next field start for timing
   purposes, but read back as written at once.
2. DI0 to DI3 are compared live at every half-line boundary; a store to them is effective at once.
   They are not timing registers.
3. The display is not enabled at reset, and enable does not gate the beam:
   DCR resets to ENB = 0: the display is not enabled, and the polled beam keeps counting model time regardless of ENB.
   Only a later scanout step is expected to be gated on ENB; DCR.ENB has no effect at all in this phase.

All three are project-defined and hardware-unverified.

Project-defined choices (no cited source fixes them; none is verified on hardware):

| Choice | Value |
|--------|-------|
| tick model | K = 3 ticks per retired instruction, `model_version` 1; K is arbitrary; changing it bumps `model_version` |
| time base | ticks / 12; 0 at reset and replacement; read only; no decrementer |
| processor time base equals the documented 750-family time base | assumed; the console processor's own manual is not public |
| window coherence | the cached and uncached windows are coherent aliases; cache flushes are ignored |
| fetch | allowed from the uncached alias; faults from the hardware window |
| access widths | 16-bit native; 32-bit as two halves, lower address first supplying the high 16 bits; 8-bit and misaligned fault |
| unlisted offsets | fault; DPV and DPH stores ignored |
| register reset values | every value in the table, including DCR 0 (not enabled), DPV and DPH 1 at tick 0, DI2 and DI3 0 and every picture base 0 |
| interrupt status | set by the beam whatever ENB says; a store can clear it and never set it |
| DI compare | half-line granularity: frame half-line 2 x (VCT - 1) + (HCT above the width ? 1 : 0); not at tick 0 |
| DPH | 1 + whole sample periods since line start, capped at twice the latched width |
| DCR | reset (1) has no effect; format and interlace do not change timing; ENB gates nothing |
| beam clamps | half-line width 342 to 511 else 429; field length 1 to 2047 else 525 |
| picture bases | all 24 address bits and the page-offset flag are stored in all four base registers; what the hardware ignores is a scanout question |
| tick rate | 486 MHz (a public manufacturer page rounds the core clock to 485 MHz; the library header and the emulator source use 486, which is three times the 162 MHz bus) |

Conflicts between the sources and the choice made for each:

| Item | What differs | Choice |
|------|--------------|--------|
| offset 0x48 | A calls it a 10-bit scaling width with default 0x2850; B composes words per line and a stride (default 0x2828); the third implementation agrees with B | `PICTURE_STRIDE`, stride 7:0 and words per line 14:8, mask 0x7FFF, reset 0x2828; 0x2850 is the double-field stride and is not claimed |
| half-line width field size | A 9 bits; the third implementation 10 bits; B's values fit either | 9 bits (mask 0x01FF); effective range 342 to 511 else 429; A's gloss on this field does not match its own default and is unused |
| DI line and column sizes | A 10 bits each; the third implementation 11 bits | 10 bits each (masks 0x03FF and 0x13FF) |
| DI2 and DI3 reset | A documents 0x00010001; B never initializes them; the third implementation uses 0 | 0 (disabled, line 0 never matches) |
| picture base low bits | A calls address bits 8:0 unused; B writes all 16 low bits | store all 24 bits |
| page-offset flag and right-picture masks | A puts the flag in both left registers and only an address in the right ones; B sets the flag only in the top-left register | all four high halves store mask 0x1FFF, a superset; semantics are a scanout question |
| left picture base reset | A documents a nonzero default | 0 |
| active-line unit | A's note is uncertain between lines and half-lines | lines per field; field half-lines = 3 x equalization + pre + 2 x active + post |
| blanking registers in the library's black configuration | pre and post values differ from the normal ones | the normal values are the reset; both configurations sum to 525 half-lines |
| access size | A lists a common size of 4 for the block, with some registers 2 bytes; B performs only 16-bit accesses | 16-bit native, 32-bit as two halves, 8-bit faults |
| DPV and DPH reset | A shows 0 | computed; 1 at tick 0 |
| DCR reset bit | A: clears all requests and idles the interface; B pulses it at init; the third implementation clears the DI registers | no effect, reads back as written |
| DCR default | A shows 0x0001 (enabled) and B enables the display when it sets a mode | 0x0000, the display is not enabled |
| burst-blanking names | A's mnemonic names the even field where its description says odd, and the reverse at the next register | names BBEI (0x14) and BBOI (0x18) are labels only; the rows are described by field number and nothing depends on them |
| core clock | a public page says 485 MHz; the library header and the emulator source say 486 MHz | 486,000,000 |

## Verification inventory

Evidence is automated and headless. Every tagged literal of `tests/time_mmio_api.c` has an independent
derivation by `tools/time_reference.py`. `tests/allocation_api.c` is outside that script: its capability
sums (7687 and 1543), the VTR reset 0x0F06, the 486,000,000 tick rate and the time-base wrap literals
carry no tag. The wrap literals are the only checks that drive the high word of the time base to a
nonzero value (every high-word expectation in `time_mmio_api.c` is 0), and they have no script behind
them; they rest on hand-checked arithmetic recorded beside them in the test. The anchor is
12 x 0xFFFFFFFE = 51,539,607,528 ticks (a compile-time assertion), each retired instruction adds 3 ticks
and the time base is the ticks over 12, so after 14 retired instructions the ticks are 51,539,607,570 and
the time base is 0x100000001, and after 17 they are 51,539,607,579 and 0x100000002. The capability,
reset and rate values are also tagged and derived in `time_mmio_api.c`. All counts and numbers below were
observed on the development host (macOS on Arm); the benchmark is a local record, not a gate.

| Evidence | What it covers |
|----------|----------------|
| `time_mmio_api`, sixteen named cases | `time_profile_caps`, `time_options_contract`, `time_guest_time`, `time_base_vectors`, `time_base_refusals`, `time_base_split`, `window_alias_matrix`, `window_fault_postconditions`, `mmio_width_matrix`, `flat_profile_unchanged`, `vi_register_table`, `vi_timing_closed_form`, `vi_split_invariance`, `vi_one_deadline`, `vi_misprogramming`, `mmio_stream_fuzz` (192 short seeded programs of register-file access that end before the first field start, and six long clean-loop programs that run past it with randomly programmed timing registers, each compared across call budgets 1, 17 and 4096 and gated on a set interrupt status and a changed beam being reached); exact inventory, strict JSON, `--wrong-result` control (exit 42, empty stdout, marker `EXPECTED_TIME_WRONG_RESULT observed=3000 expected=2000`) |
| `allocation_api`, four added cases | `alloc_ex_constructor` (both homebrew profiles, both formats, failure at allocation 1 to 3, argument errors with zero attempts), `alloc_ex_lifecycle` (reset, inspection, time reads, MMIO stores and advance allocate nothing; a failed replacement keeps profile, capabilities, ticks and VI state), `private_time_wrap` (TBL 0xFFFFFFFE, 0xFFFFFFFF, 0, 1 with TBU 0 then 1 at indexes 0, 4, 8 and 12, and the retry sequence), `private_vi_stream` (more than 10,000 seeded MMIO stores and random advance budgets with the beam invariants checked after every call) |
| `tools/time_reference.py --check` | re-derives every tagged literal of `tests/time_mmio_api.c` from exact NTSC rationals, the PowerPC field layouts and an instruction-level model of each guest over its own beam, without reading the source or running the emulator; 174 vectors and 268 tags at the time of writing |
| `tools/time_reference.py --self-test` | four cases (the pristine file passes; a flipped literal, a renamed tag, reported both missing and unknown, and a duplicated tag are each caught) and fourteen known answers prove the derivation can fail |
| planted mutants | fifteen one-time mutants (K 2 and 4, time-base divisor 8 and 16, skipped and duplicated boundary, a strict instead of inclusive visibility test, a flipped HCT half, a lost alias write, swapped 32-bit halves, DPV without the 1, an accepted byte store and misaligned half, time added on a fault, a weakened half-line width clamp) were each detected on scratch copies; the unmutated tree passed the same harness |
| equivalent mutants | not detectable through the public API, each with its reason: `ceil` replaced by `floor` in the slice end (every boundary offset divides evenly by K), a `while` instead of an `if` for the boundary (a second boundary cannot be due), `room <=` for `<`, a boundary skipped when the slice ends exactly on the budget (it runs first in the next call), pre- and post-blanking halves swapped in the field-length sum (only their sum is used), and removal of the second lookup of a 32-bit access (see Address windows) |
| local benchmark (non-gating) | `tools/bench.py` against the pre-phase commit: `store_loop` minimum ratio 0.999 to 1.083 (limit 1.10), `surface` minimum ratio 1.037 to 1.143 (limit 1.15); medians read 5% to 23% higher on a shared, loaded host and no cause is inferred; three later runs at phase close read 0.987 to 1.016 (`store_loop`) and 1.090 to 1.200 (`surface`, a window of only 3.4 to 5.5 microseconds, above its +15% tolerance in two of the three runs); the timed path is not exercised by the tool and an idle-host re-measurement is still open |
| canonical gate | `python3 tools/check.py --build-dir build` and `python3 tools/check.py --build-dir build-sanitizers --sanitizers` enroll the inventories above, the reference stage, the documentation headings and the private-symbol check, and bind sources and artifacts into the package evidence |

Not covered: hardware accuracy of the clock and of every project-defined behavior, any physical
timing or video output, interrupt delivery, other hosts and compilers, and atomicity of 32-bit
window accesses (see Address windows).

## Sources

Public sources read for facts only. Nothing is vendored or quoted; register layouts, constants and
behavior are re-expressed in project words. Retrieval dates are for the reads recorded while the
profile was specified: the register community document and the library video code were each fetched
once in a single session at the end of 2026-11-24 local time (2026-11-25 UTC); the other pages on 2026-11-24.

| Source | Use | License note |
|--------|-----|--------------|
| A: community GameCube register document, chapter 5 (VI) and chapter 1: https://hitmen.c02.at/files/yagcd/yagcd/chap5.html and https://hitmen.c02.at/files/yagcd/yagcd/chap1.html | offsets, widths, field positions, documented defaults, line counts | no license grant; its legal note claims the content was reverse-engineered for interoperability; read-only study, facts re-expressed |
| B: homebrew library video code that ran on hardware: https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/video.c and https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/video.h | register indexes, the NTSC interlaced mode table, init and retrace use, access sizes, split order | the repository license (https://raw.githubusercontent.com/devkitPro/libogc/master/LICENSE) is a zlib-style license with BSD portions; the source file carries a BSD-3-clause header; read-only study, no code or macro names copied |
| library clock header: https://raw.githubusercontent.com/devkitPro/libogc/master/gc/tuxedo/ppc/clock.h | core clock 486 MHz, bus clock 162 MHz, time-base clock = bus / 4 | SPDX Zlib; constants re-expressed |
| emulator source, corroboration only: https://raw.githubusercontent.com/dolphin-emu/dolphin/master/Source/Core/Core/HW/VideoInterface.cpp and https://raw.githubusercontent.com/dolphin-emu/dolphin/master/Source/Core/Core/HW/SystemTimers.cpp | cross-check of field widths, the half-line compare and the 486 MHz and 12:1 ratios | GPL-2.0-or-later: never copied and never an expected-value source |
| processor manual: https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf | time base increments at one quarter of the bus clock; TBL and TBU numbers 268 and 269; `mfspr` and `mftb` treated alike; reset value 0 | read-only study of a public manual |
| NTSC line rate and the 13.5 MHz sampling rate: https://en.wikipedia.org/wiki/NTSC and https://en.wikipedia.org/wiki/Rec._601 | the 9 / 572 MHz line rate, 30,888 ticks per line, 858 samples per line | facts re-derived with exact rationals |
| console clock figures: https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Nintendo-GameCube/Technical-Details/Technical-Details-627134.html | 485 MHz CPU and 162 MHz bus as the manufacturer states them | cited as the rounding that the 486 MHz figure replaces |

The recalled-but-unfetched assumption is the exact color-subcarrier fraction 315 / 88 MHz behind the
cited decimal 3.579545 MHz; the reference script asserts that the fraction rounds to the cited figure.
Real-hardware behavior of interrupt status versus enable, DPH, the DCR reset bit and 32-bit window
accesses is not documented by these sources and is project-defined above.
