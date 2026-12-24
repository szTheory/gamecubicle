# Manual state format v1

A state belongs to a loaded DOL under homebrew-cpu-1 (7) or homebrew-paired-1 (9).
Identity is the profile, original file length and SHA-256 of the complete DOL,
including unused bytes. Cache it at successful creation or replacement. Keep
the live reset plan, host pads, profile flags, address bounds and allocations.
Synthetic image storage and test counters (SI events, AI compare and settle
counts, scheduler diagnostics and private interrupt line) are outside the
format. Clear those diagnostics on restore.

All integers are big endian. Widths below are bytes. Arrays are in index
order, including nested arrays. Fields within each row are packed in listed
order. Unused bytes, reserved space and inactive profile fields are zero.
Boolean values are 0 or 1. Total length is **26,327,040 bytes**.

| Offset | Length | Fields |
|---:|---:|---|
| 0 | 64 | ASCII GCSTATE1, version 4 (1), length 4, profile 4, DOL length 4, digest 32, CRC32 4, reserved 4 |
| 64 | 192 | gpr[32] 4, cr pc lr ctr xer terminal fault_instruction 4, ticks 8 |
| 256 | 576 | fpr[32] 8, fpscr 4, ps1[32] 8, gqr[8] 4, hid2 paired_valid 4 |
| 832 | 64 | msr srr0 srr1 4, taken_ext taken_dec 8, dec_value 4, dec_anchor 8, dec_pending dec_armed 1, pi_mask vi_6c 4 |
| 896 | 192 | r[64] 2, int_status parity next_tick_valid 1, hlw field_len ticks_per_half_line half_line frame_half_line 4, fields next_tick line_tick 8 |
| 1088 | 320 | outbuf[4] inbuf[4][2] 4, errstat[4] errlatch[4] lock[4] motor[4] sisr[4] 1, tcint tcintmsk comerr rdstintmsk outlngth inlngth channel 1, sipoll siexilk 4, sibuf[128] 1, poll_en 1, poll_step poll_next generation[4] 4, change_tick[4] 8 |
| 1408 | 64 | video_valid 1, flags format width height stride_bytes required_bytes parity 4, field_serial latch_tick 8. Reconstruct struct_size locally |
| 1472 | 192 | control count compare volume 4, anchor 8, pending 1, dma_start dma_length dma_remaining 4, dma_current dma_due dma_period 8, dma_scheduled_period 4, dsp_masks 2, dma_enabled dma_status dma_due_valid 1, pcm[32] 1, captures dma_refusals end_serial 8 |
| 1664 | 2432 | rgb[1152] pending[53] pending_size config_index quads phase 1, stores commands 2, completed_copies 8, active_trace[644] completed_trace[644] 1, completed_stores completed_commands 2 |
| 4096 | 25165824 | RAM from 0x80000000 |
| 25169920 | 829440 | Latched YUYV bytes, zero beyond required_bytes and throughout for blank or absent frames |
| 25999360 | 327680 | Up to 16384 chronological frames, each tick 8, period source_kind 4, left right signed two's complement 2 |

CRC32 uses the reflected IEEE polynomial 0xedb88320 with initial and final
XOR 0xffffffff over the entire image with bytes 56–59 zero. It detects
accidental corruption. Treat inputs as untrusted. Save the settled decrementer
at ticks / 12. Keep only the pending GX prefix, active stores and last completed
trace. Use zero for invalid PS1 lanes and unused audio records. The oldest PCM
serial is max(0, end_serial − 16384). Restore by serial modulo capacity.

Size, save and restore require a supported machine and distinct caller storage.
Save accepts extra capacity and leaves the tail untouched. Restore requires
exact length. Refusal preserves caller output, live machine, reset behavior
and audio cursors. Stage and validate before committing. Success advances
the local audio generation once, invalidating all old cursors. Refuse exhaustion.
The next sample comes from current host inputs. The state includes guest RAM
and may expose guest code and data. Keep it private and dispose of it securely.

