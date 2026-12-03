# Phase 20 oracle source log (model amendments)

Kind of record: newly executed evidence (Phase 20 amendments to `tools/irq_reference.py`). Sources A to E
and the authoring discipline are those of `19-ORACLE-SOURCES.md` in the Phase 19 directory; this file lists
only what each Phase 20 amendment added. The amendments are derived from the same manual tables and the
project clock rule, never from `src/` or any test, and each lands as its own commit whose subject starts
`model amendment` and touches only the oracle. Source count is documentation consistency, not hardware
evidence; the manuals describe the 750 family, not the console processor.

## Amendments

| Plan | Commit subject | What was added |
|------|----------------|----------------|
| 20-02 | model amendment: guest-level decrementer rows and dec_tracer scenario | rows `int_dec_main`, `int_dec_handler`; scenario `dec_tracer`; three known answers; two hand cases |
| 20-03 | model amendment: guest-level decrementer scenarios and rows for stage 19c | rows `int_dec_latch_main`, `int_dec_sign_main`; scenarios `dec_latch`, `dec_prio_guest`, `dec_sign_refused`; five known answers; REQUIRED tags of `int_dec_api.c` |
| 20-04 | model amendment: PI constants, VI line scenario and labels | PI tags (cause and mask addresses, SI bit 0x8, VI bit 0x100, bit 16, mask width 0x3FFF, reset 0), `sth` encoder, `vi_di_first_fetch`, rows `int_vi_main` and `int_vi_handler`, scenario `vi_tracer`, two known answers plus the first-fetch answers, six labels, REQUIRED tags of `int_api.c` |
| 20-05 | model amendment: VI 0x6C register tags, rows and labels | tags (offset, address 0xCC00206C, mask 0x0001, reset 0, hole 0x6E, three readbacks 1, 0, 1), `lhz` encoder (primary opcode 40), row `int_vi6c_main`, two known answers and two hand cases, three labels, REQUIRED tags of `int_api.c` |
| 20-05 | model amendment: inspector layout tags, pending bits and probe scenarios | layout tags (size 56, twelve offsets), pending bit values 1, 2 and 4 with the pending rule, scenario probes (state after n retired instructions) for `vi_tracer`, `dec_tracer` and `dec_latch`, two known answers per probe family, one label, REQUIRED tags of `int_api.c` |
| 20-06 | model amendment: VI and SI schedule closed forms with brute-force cross-check | timing regimes, DI raise closed form and half-line brute force with one clock jump, SI poll schedule and transfer completion with brute forces, grids wired into the self-test (with an off-by-one control), seven hand-computed known answers, six labels (`vi_clock_jump_reanchor`, `vi_timing_latch_field_start`, `vi_field_start_compare_width`, `vi_di_compare_half_line_granularity`, `si_line_poll_set_rule`, `si_line_rdstint_or_of_rdst`) |
| 20-06 | model amendment: evaluator clock events, spin runs and device-derived lines | event kinds `clock`, `spin` and the `dev_*` device events (DI set and store, PI mask store, SICOMCSR store, INBUFH read, RDST set); the external line derived through `vi_line`, `si_line`, `pi_cause` and `ext_line`; an evaluation cache; no existing output changed |
| 20-06 | model amendment: device-line and split scenarios, labels and REQUIRED sets for 20l and 20n | scenarios `lines_di0` to `lines_di3`, `lines_or`, `lines_disabled`, `lines_mask_zero`, `lines_ee_gate`, `lines_reentry_noack`, `lines_reentry_ack`, `lines_6c_access`, `lines_6c_noop`, `lines_si_tc`, `lines_si_tc_nomask`, `lines_si_poll`, `lines_si_poll_nomask`, `lines_split_nominal`, `lines_split_reprogrammed`, `lines_idle`; guest rows `int_lines_*`; tag patterns `di_fetch_v.._h.._w.._n..`, `di_tick_...`, `si_poll_fetch_x.._w.._n..`, `si_poll_tick_...`; jump tags; REQUIRED sets of `int_lines_api.c` (68 tags) and `int_state_api.c` (32 tags); four labels; twelve known answers |

## Per-fact table

| Fact | Value | Source count | Sources | Label |
|------|-------|--------------|---------|-------|
| Guest-level DEC write index rule | a guest must load a register first, so the mtspr is retired index 4 of `int_dec_main`; the DEC anchor is the time base before the writing instruction | 1 | D (time-base read rule, profile document) | project-defined, hardware-unverified |
| Zero-value deadline arithmetic | write 0 at index 4: time base 1 before the write, crossing at 1 + 0 + 1 = 2, first fetch at time base 2 is index 8 (fetch index n has time base floor(n / 4)) | 2 | A, B (the register changes from 0 to all ones one time-base tick after reaching zero; Table 6-17, 2.3.13) | architecture-fact (closed form), clock rule project-defined |
| Entry values of the tracer | SRR0 0x80003120 (instruction about to be fetched), SRR1 0x8000, MSR after 0, vector 0x80000900 | 2 | A, B | architecture-fact (entry and vector), vector base project-defined |
| Sign-bit write refusal | a write with bit 0 set (mask 0x80000000) is refused before any mutation | 0 | none | project-defined, hardware-unverified (already labeled by `--labels`) |
| DEC reset value | 0xFFFFFFFF | 0 | none (B says all zeros) | project-defined, hardware-unverified (already labeled by `--labels`) |
| Latch survives a write (guest level) | zero written at index 2 latches at fetch 4 with EE clear; a write of 0x7FFFFFFF at index 8 leaves it; EE set at index 11 enters once before fetch 12 (SRR0 0x80003130), no re-entry after the rfi | 1 | B 6.5.9 (one request while pending); the no-cancel rule is project-defined | architecture-fact (one request), no-cancel project-defined, hardware-unverified |
| External first, request held, taken after the rfi | both present at fetch 8: external first, DEC stays latched across the entry; after the rfi that restores EE the line asserted again goes first again; with the line low the held request enters before fetch 12 | 2 | A Table 4-2 and B Table 6-4 (priority order) | architecture-fact (priority), hold behavior project-defined |
| Sign-bit refusal at the writing instruction | write of 0x80000000 at index 2: 2 retired, pc 0x80003108 (the refused mtspr), 6 ticks, nothing mutated | 0 | none | project-defined, hardware-unverified |
| PI cause write | a 32-bit store to 0xCC003000 is ignored | 2 (conflict) | research S3 (read-only label) against S6 (write-1-clear); no source fixes hardware | project-defined, hardware-unverified (`pi_cause_write_ignored`) |
| PI cause bit 16 | reads 1, never in the mask intersection (the mask holds bits 0 to 13) | 2 (conflict) | S3 (1 when pressed) against S6 (1 is unpressed) | project-defined, hardware-unverified (`pi_bit16_constant`) |
| PI mask width and reset | stores bits 0 to 13 only (0x3FFF); resets to 0 | 1 | S3 lists bits 0 to 13; S6 initializes the mask to 0 | project-defined, hardware-unverified (`pi_mask_width_3fff`, `pi_mask_reset_zero`) |
| VI line | OR over DI0 to DI3 of (INT status and the enable bit 12 of the DI high half); cause bit 8 mirrors it | 1 | S6 only, consistent with libogc behavior | single-source (`vi_line_formula`) |
| DI target width | VCT and HCT keep 10 bits in the register file; S6 declares 11 | 2 (conflict) | profile document against S6 | project-defined, hardware-unverified (`vi_di_target_width`) |
| First status fetch of a DI program | frame half-line 2 x (VCT - 1) plus one when HCT is above the width 429; 15,444 ticks per half-line; the first fetch whose start tick (3 per instruction) reached the boundary; VCT 2, HCT 1 gives half-line 2, tick 30,888, fetch 10,296 | 1 | D (profile document, DI0 to DI3 rule and the worked poll that leaves after 10,299 = 10,296 + 3) | project-defined clock rule, hardware-unverified |
| `sth` encoding | primary opcode 44, D-form | 2 | A Table A-2, B instruction page | architecture-fact |
| VI 0x6C register | a stored 16-bit register on the interrupt profile only; a halfword store keeps bit 0 (0xFFFE reads 0, 0xFFFF reads 1), a load returns it; no timing effect; 0x6E stays a hole so a 32-bit access at 0x6C faults | 1 | S6 names the register, S4/S5 read it (research F7); mask and no-effect rule project-defined | single-source (`vi_reg_6c_mask`), hardware-unverified |
| VI 0x6C reset | 0 | 2 (conflict) | Dolphin resets to 1, libogc to 0 | project-defined, hardware-unverified (`vi_reg_6c_reset`, `vi_reg_6c_reset_source_conflict`) |
| `lhz` encoding | primary opcode 40, D-form | 2 | A Table A-2, B instruction page | architecture-fact |
| Inspector layout | `gc_read_interrupt_state`: 56 bytes, u32 fields at 0, 4, 8, 12, 16, 20, 24, 28, 32 and 36, u64 counters at 40 and 48 | 0 | the frozen contract of the API research (v0.7-API-LIFECYCLE-SECURITY) and CONTEXT | project-defined interface contract (`int_state_layout_contract`) |
| Pending bits | external 1 (line asserted, regardless of EE), decrementer 2 (latched request as of now), deliverable 4 (EE set and a source present) | 0 | the same contract | project-defined |
| Probe values | state after n retired instructions before the delivery check of fetch n; the DEC reading is the closed form (value minus the time base elapsed since the write, mod 2^32), the cause is the VI bit while the line is asserted plus bit 16, the mask is what the guest stored | 2 | A and B (DEC behavior), the project clock rule | architecture-fact (DEC closed form), clock rule project-defined |
| Half-line schedule | boundary k of a field is at start + k x 36 x width; fields chain; frame half-line of a second field is the first field's length plus the position; frame length 1,050 at reset | 1 | D (VI document, Polled timing: sample 36 ticks, half-line 15,444, field 525, frame 1,050) | project-defined clock rule, hardware-unverified |
| DI raise rule | frame half-line 2 x (VCT - 1) plus one when HCT is above the latched width; not at tick 0; target 0 first fires at the frame wrap; a later raise needs an acknowledge and comes at the next entry into the target | 1 | D (VI document, DI0 to DI3 rule and worked vectors 30,888, 8,108,100, 16,216,200, 16,247,088) | single-source (`vi_di_compare_half_line_granularity`) |
| Timing regime | width and field lengths apply from the next field start; field length 3 x eq + pre + 2 x active + post with VTO for the first field and VTE for the second; clamps 342 to 511 else 429 and 1 to 2047 else 525 | 1 | D (VI document, Latch and Clamps; the plan text says "next boundary", the document says "next field start" and the document governs) | single-source (`vi_timing_latch_field_start`) |
| Compare width at a field start | whether the compare at the boundary starting a reprogrammed field uses the old or the new width | 0 | none (the document is silent) | project-defined, refused by the oracle (`vi_field_start_compare_width`); the scenarios avoid it, so no checkpoint was needed |
| Clock jump | R retired, new tick J not before 3 R: boundaries at or before 3 R processed, current half-line starts at J, next boundary one width after J, position not advanced; instruction n at or after R starts at J + 3 (n - R) | 1 | the oracle's own timing model (VI document: boundaries are exactly one half-line width apart) plus the phase's test-seam contract | project-defined (`vi_clock_jump_reanchor`), hardware-unverified |
| SI completion | the SICOMCSR store of retired index s completes the transfer at tick 3 s; TCINT is first seen at fetch s + 1 | 1 | D (SI document, Transfers) | project-defined (`si_line_tcint_at_store`) |
| SI poll schedule | poll j at field start + (15 + 2 x max(X, 7) x j) half-lines while the position is at most the field length minus 1 and EN is nonzero; SIPOLL latched by the first field that starts after the storing instruction; values 8,339,760 and 15,938,208 (nominal), 8,292,780 and 14,350,284 (342) | 1 | D (SI document, Poll schedule and worked values) | project-defined (`si_line_poll_set_rule`) |
| RDSTINT | OR of the four RDST bits; an INBUFH read clears its channel's RDST | 1 | D (SI document) | single-source (`si_line_rdstint_or_of_rdst`) |
| DI store rule | an enabling store to a source whose status is set must carry bit 15 (0x9000 plus VCT), otherwise it clears the status; the acknowledge is a store with bit 15 clear | 1 | D (VI document, DI0 to DI3 rule) | single-source (`vi_di_store_clears_status_only`) |
| Disabled source | status sets whether or not enabled and reads back as 0x8000 plus VCT; the line and the cause bit stay clear until the enable is set with the status still set | 1 | D (VI document: status set whatever the enable says) plus the single-source line formula | project-defined (`vi_disabled_source_status_readable`) |
| Level re-entry | an unacknowledged asserted line re-enters at the fetch after every rfi, bounded by the retire budget: with a three-instruction handler from fetch 10,296 and budget 10,326 the entries are 10,296 + 3 j for j = 0 to 9 | 0 | none (follows from external_request_not_cancelled_by_entry and the level formula) | project-defined (`vi_level_reentry_without_ack`) |
| PI mask zero | the line stays low whatever the cause holds; the cause bit still mirrors the device line | 0 | none | project-defined (`pi_mask_zero_blocks_line`) |
| Split scenarios | nominal: raises at 10,296 and (after the jump of 10,400 to tick 40,000) 20,696; reprogrammed (VTR 0x0046, HTR0 low 342): raises at 2,706,804 and (after the jump of 2,706,900 to tick 8,200,000) 2,715,108; ticks, time base and retired counts include the jump skew | 1 | the oracle's own timing model and the schedule closed forms (brute-force checked) | project-defined (`vi_clock_jump_reanchor`) |

## Plan 06 start counters

plan06 start commit: 201974c
plan06 start cases: 93
plan06 start labels vi_si: 7
plan06 start labels prefixed: 13
plan06 task2 start labels prefixed: 19
