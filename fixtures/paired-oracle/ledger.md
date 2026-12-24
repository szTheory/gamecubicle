# Indexed paired-single contract

The [IBM 750CL manual](https://fail0verflow.com/media/files/ppc_750cl.pdf)
is the programming reference. [YAGCD §3.4](https://hitmen.c02.at/files/yagcd/yagcd/chap3.html)
independently describes the Gekko encodings. The [Linux PowerPC decoder](https://codebrowser.dev/linux/linux/arch/powerpc/lib/sstep.c.html)
provides an independent SPR field check. Gekko agreement on these encodings
supports the instruction selection. It does not establish hardware equivalence.

## Word admission

Manual Appendix B and YAGCD §§3.4.2–3.4.3 give these fixed bits.
Register fields D/S, A, B occupy bits 21, 16, 11 counting from the low end.
Indexed transfers have W at bit 10 and I at bits 9–7. The addition has
a reserved C field and the project admits only Rc=0.

| Instruction | Mask | Value |
|---|---|---|
| psq_lx | fc00007f | 1000000c |
| psq_stx | fc00007f | 1000000e |
| ps_add | fc0007ff | 1000002a |
| mfspr | fc0007ff | 7c0002a6 |
| mtspr | fc0007ff | 7c0003a6 |

For SPR forms restrict the new numbers to 912–920. The low five SPR bits
are at bit 16 and the upper five at bit 11. All other SPR instructions
retain the scalar profile's admission. Refuse indexed updates, displacement
forms, reserved fields, recording addition, other paired forms and HID4.

## State and transitions

Manual §§2.1.2.4, 2.1.2.11 and Table 4-9 specify supervisor registers
HID2 (920) and GQR0–7 (912–919), initially zero. PSE is IBM bit 2
(0x20000000). GQR fields are load scale/type at shifts 24/16 and store
scale/type at 8/0. Types 0, 4, 5, 6, 7 are float32, u8, u16, s8, s16.
Types 1–3 and bits outside 0x3f073f07 are reserved.

Project policy admits these supervisor moves in direct entry only under
profile 9. Writes must contain only PSE or valid GQR fields in both halves.
Refuse invalid values before changing state. Keep MSR[FP] and PSE required
for paired instructions. Assume the indexed facility available under PSE
without additional HID4, LSQE or cache controls. Preserve controls and
lanes on interrupt entry and PSE toggles. Reset and successful replacement
clear controls, lanes and FPSCR. A failed replacement preserves state.

The manual's paired format leaves its relationship to double storage
unspecified. The project stores each single exactly widened to binary64.
PS0 is the scalar register, PS1 is separate. A validity bit per register
indicates a usable pair. Reset produces valid zero pairs. A double-only
write invalidates the pair and clears PS1. Paired reads of invalid pairs
refuse. A scalar single write restores validity by duplication when PSE
is on. With PSE off it writes PS0 only and invalidates the pair.

| Operation | PSE on |
|---|---|
| lfs and single arithmetic | Duplicate PS0 into PS1 |
| frsp | Preserve PS1 if valid, otherwise refuse |
| fmr, fneg, fabs, fnabs, fsel | Scalar result only, invalidate pair |
| Double load/arithmetic, fctiw, mffs | Scalar result only, invalidate pair |
| Scalar stores, comparisons, FPSCR updates without FPR destination | Preserve both lanes |
| psq_lx, ps_add | Replace both lanes and set validity |
| psq_stx | Require a valid pair, read PS0 and, for W=0, PS1 |

Manual §2.2.4 and the individual frsp entry describe single duplication
and an undefined PS1 for frsp. Preservation and invalidation above are
project choices. Scalar stores consume PS0. Scalar calculations retain
the profile 8 rules, including its model for FPSCR and exceptions.

## Transfers and addition

Manual §2.3.4 and Appendix B specify indexed EA = (A or zero) + B.
Read and write big-endian elements in lane order. W=1 transfers just PS0
and loads PS1 as 1.0. Signed six-bit scale S applies as 2^(-S) on integer
loads and 2^S on integer stores. Truncate toward zero and saturate to the
destination, including sign-directed NaN and infinity saturation. Float
loads preserve subnormals, float stores flush them to zero. Transfers
leave FPSCR unchanged.

Project policy checks the full cached RAM span, nonwrapping address
addition and natural element alignment before touching memory. The
alignment restriction for integer transfers is stricter than the manual.
Reject aliases and device windows. No partial lane or memory updates.

Appendix B ps_add rounds each sum independently to single precision
under FPSCR[RN]. Classify PS0 and combine exceptions from both lanes.
Use the scalar oracle's NaN, tininess, sticky flags and enable rules.
The project combines FR and FI by OR across lanes. A write-only destination
may hold a double-only value before a paired result replaces it.
Snapshot operands before writing the destination. Refuse enabled
exceptions before committing either lane or FPSCR. Refused instructions
leave PC, guest time, registers, memory and device state unchanged.
