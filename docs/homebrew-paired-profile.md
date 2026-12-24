# Paired-single vector movement

Select `GC_PROFILE_HOMEBREW_PAIRED` (9) with `gc_create_homebrew_ex` for a
direct-entry DOL or ELF. The capability mask is 261751, adding
`GC_CAP_PAIRED` (131072) to profile 8. The default runner selects profile 7.
This is a hardware-unverified software model for a bounded set of instructions.

## Inspection and lifecycle

Initialize `gc_paired_registers.struct_size` to `sizeof(gc_paired_registers)`.
`gc_read_paired_registers` copies the 560-byte view. The first 16 bytes are
size, FPSCR, HID2 and a 32-bit validity mask. The eight GQRs follow at
offset 16, PS0 at 48 and PS1 at 304. Each lane is a binary32 encoding
widened exactly to binary64. Bit i indicates that both lanes are usable.
A scalar-only register holds its full scalar value in PS0 and zero in PS1.
The 264-byte scalar inspector reports the same PS0 file and FPSCR. Invalid
arguments, absent capability and size mismatch leave the result untouched.

Reset and successful replacement clear the controls, lanes and FPSCR and
mark all zero pairs valid. Failed replacement preserves state. Interrupt
entry preserves the paired controls and the inherited FP enable. The PSE
bit can be toggled without altering either lane. Single loads and single
arithmetic duplicate the result under PSE. The model preserves a valid
PS1 for frsp and refuses frsp with an invalid destination under PSE.
Double writes, scalar moves and conversions invalidate the destination.
Scalar stores consume PS0. The [transition ledger](../fixtures/paired-oracle/ledger.md)
details the choices and their sources.

## Instructions and refusal

Profile 9 admits supervisor SPR moves for GQR0–7 (912–919) and HID2 (920).
Only PSE (0x20000000) is writable in HID2. Each GQR has independent
six-bit signed load and store scales and type fields. Reserved bits or
types refuse the entire write. Paired execution requires MSR[FP] and PSE.

`psq_lx` and `psq_stx` use indexed cached RAM addresses with natural element
alignment. Float32 and signed or unsigned 8- and 16-bit elements are
big-endian. A single-element load sets PS1 to 1.0. Integer loads scale
by 2 to the power of minus the load scale. Stores use the positive store
exponent, truncate toward zero and clamp. The model checks the entire
span before accessing memory. A wrapped sum, misalignment, alias, device
address or incomplete span faults without a partial write.

`ps_add` rounds the two lanes independently under RN. The PS0 result
determines FPRF. Exceptions from either lane contribute to FPSCR. An
enabled exception refuses the entire instruction before any state commits.
Refusal or fault preserves the instruction PC and guest time. Update and
displacement forms, recording addition, other paired arithmetic, HID4,
LSQE and general privilege remain outside the profile.

## Verification

The [original marker](../fixtures/paired-guest/provenance.md) loads packed
position and direction, adds the pair, stores it and draws from the stored
coordinates. The tape moves right, up, diagonally back to the start and
then stops. The native and installed checks compare the initial frame and
four movements against the [frozen oracle](../fixtures/paired-guest/oracle.json).
The controls change the input, expected lane order and frame. The exact
test inventory includes all signed scales for the integer types, all
selectors, both W modes, all RN modes, overlap, fault and refusal checks,
a fixed paired-primary sweep and a seeded split-replay campaign.

Run the normal and sanitizer commands in [regression.json](../tools/regression.json).
Only normal builds are installable. The release package is core-only.
The historical Steam Deck runtime miss and unmeasured relative cost remain
limitations. The audio timing sitting remains closed. The tests cover
the project model, with no physical device, SDK, retail or firmware qualification.
