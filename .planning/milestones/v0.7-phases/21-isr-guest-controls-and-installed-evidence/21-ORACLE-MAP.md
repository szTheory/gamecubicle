# Phase 21 Oracle Map (floor to oracle id)

Owner: plan 21-01. Consumers: plan 21-02 (tags every expected value of `tests/irq_unit_api.c` with an id listed here), plan 21-03 to 21-05 (guest counters, helper rows), plan 21-06 (mutant primary cases).

Status of the evidence: this file is a planning record. Every id below resolves in `tools/irq_reference.py` as of the amendment commits named in the last section (checked by command, see "Checks"). Values are rule-following derivations from the oracle's closed forms and cited manual tables, hardware-unverified, never read from `src/`, a test or a run of a guest (L-07).

## Stage 21u floors (17, contract order)

The kind column is `scenario` (a key of `SCENARIOS`; read its fields with `python3 -I tools/irq_reference.py --tags --file <test file>` once a file carries ids of the form `sc_<scenario>_<field>`), `row` (a key of `ROWS`) or `tag` (a static id). The note column lists the field ids the test should tag and the rows that run the scenario.

| floor | kind | id | note |
|---|---|---|---|
| irq_unit_ee0_no_delivery | scenario | ee_clear | EE stored then cleared, line raised at 6: `sc_ee_clear_deliveries` is 0 and the run ends at the budget 8; with ee_gate, `sc_ee_gate_d0_before` shows no entry before the mtmsr at 3 (entry before fetch 4). Row int_dlv_ee_clear |
| irq_unit_ee_set_with_pending | scenario | ee_gate | line held from fetch 0, EE stored by the mtmsr at 3: `sc_ee_gate_d0_before`, `sc_ee_gate_d0_srr0`, `sc_ee_gate_d0_vec`. Row int_dlv_ee_gate with handler int_dlv_handler_nops |
| irq_unit_vector_ext | tag | vec_ext | 0x80000500; `vec_off_ext` is the offset |
| irq_unit_vector_dec | tag | vec_dec | 0x80000900; `vec_off_dec` is the offset; scenario dec_tracer shows the entry |
| irq_unit_srr0_next_instr | scenario | srr0_b | SRR0 after a taken branch: `sc_srr0_b_d0_srr0`; the same rule through bdnz and blr in srr0_bdnz and srr0_blr, and `sc_entry_line_d0_srr0` for the fall-through case. Rows int_dlv_srr0_b, int_dlv_srr0_bdnz, int_dlv_srr0_blr |
| irq_unit_srr1_msr_roundtrip | scenario | tracer | entry SRR1 `sc_tracer_d0_srr1`, MSR after entry `sc_tracer_d0_msr`, MSR after the rfi `sc_tracer_msr`; masks `msr_entry_clear`, `srr1_entry_mask`, `rfi_restore_mask`; second entry through reentry3. Rows int_tracer_main, int_tracer_handler |
| irq_unit_rfi_target_alignment | scenario | rfi_align | added by the second model amendment: the handler stores SRR0 0x80003143 and the rfi continues at 0x80003140. Ids `sc_rfi_align_d0_before`, `sc_rfi_align_d0_srr0`, `sc_rfi_align_srr0`, `sc_rfi_align_pc`, `sc_rfi_align_msr`, `sc_rfi_align_retired`. Rows int_dlv_main_ee, irq_unit_rfi_align_handler |
| irq_unit_level_ack_missing | scenario | lines_reentry_noack | a handler that never acknowledges re-enters at every third fetch: `sc_lines_reentry_noack_ext`, `sc_lines_reentry_noack_retired`; storm3 shows the one-instruction handler form (`sc_storm3_ext`). Rows int_lines_reentry_main, int_lines_handler_noack |
| irq_unit_level_ack_one_of_two | scenario | lines_or | two DI sources, the handler acknowledges both after a delay; the line stays up through the second: `sc_lines_or_p1_pending`, `sc_lines_or_p2_pending`, `sc_lines_or_d0_before`. Rows int_lines_or_main, int_lines_or_handler |
| irq_unit_dec_edge | scenario | dec_tracer | one decrementer entry, no re-entry after the rfi without a rewrite: `sc_dec_tracer_d0_before`, `sc_dec_tracer_p0_dectaken`; the latch kept across a positive write in dec_latch (`sc_dec_latch_p1_dectaken`). Rows int_dec_main, int_dec_handler, int_dec_latch_main |
| irq_unit_mask_off | scenario | lines_mask_zero | PI mask 0, status set, EE set: `sc_lines_mask_zero_deliveries` is 0 and `sc_lines_mask_zero_p0_intsr` shows the cause bit set without delivery. Row int_lines_maskzero_main |
| irq_unit_ext_over_dec | scenario | dec_prio_guest | external first, the decrementer request stays latched, then enters: `sc_dec_prio_guest_d2_before`, `sc_dec_prio_guest_pc`. Rows int_dec_main, int_dec_handler |
| irq_unit_reset_state | scenario | lines_idle | idle machine after reset: `sc_lines_idle_ext`, `sc_lines_idle_p0_pending`; statics `msr_reset_value`, `dec_reset_value`, `pi_mask_reset`, `pi_bit16`, `int_state_size` |
| irq_unit_split_invariance | scenario | split_boundary | the line raised so that a handler rfi ends on the first VI boundary tick; `split_raise`, `split_drop`, `ticks_per_retired`, `entry_ticks`; `sc_split_boundary_retired` and `sc_split_boundary_ext` for the end state; split_storm adds the held-line storm across the boundary. Rows int_split_main, int_tracer_handler |
| irq_unit_late_enable_hang_guard | scenario | late_enable_storm | added by the second model amendment: EE stored at index 104 after a 100-pass loop with a held unacknowledged line; 95 entries, run ends at the retire budget 200. Ids `sc_late_enable_storm_deliveries`, `sc_late_enable_storm_retired`, `sc_late_enable_storm_pc`, `sc_late_enable_storm_msr`. Rows irq_unit_late_enable_main, int_dlv_handler_rfi |
| irq_unit_starved_isr_guard | scenario | starved_isr | added by the second model amendment: DI0 source never acknowledged, 500 entries, run ends at the retire budget 11796. Ids `sc_starved_isr_ext`, `sc_starved_isr_retired`, `sc_starved_isr_pc`. Rows irq_guest_starved_main, irq_guest_starved_handler |
| irq_unit_wrong_profile_refusal | scenario | wrong_profile | added by the second model amendment: on a legacy profile the mtmsr of word 2 is refused at index 2 with nothing changed. Ids `sc_wrong_profile_refused`, `sc_wrong_profile_refused_at`, `sc_wrong_profile_retired`, `sc_wrong_profile_msr`, `sc_wrong_profile_pc`, `sc_wrong_profile_deliveries`. Row irq_guest_wrong_profile_main |

Four floors needed new oracle entries (rfi alignment, late enable, starved ISR, wrong profile); the other thirteen map to ids that existed at the plan start. The oracle does not model the stop reason value of a refusal or the state hash: the unit test compares the hash before and after, and takes the refused index and retired count from the oracle.

## ISR guest helper rows and counters

| id | kind | meaning |
|---|---|---|
| irq_guest_wrong_profile_main | row | the wrong-profile guest (same words as the EE-setting prologue; refused at word 2 on a legacy profile) |
| irq_guest_starved_main | row | the starved-ISR guest main program (DI0 for half-line 2, PI mask on the VI bit, EE, spin) |
| irq_guest_starved_handler | row | the handler that never acknowledges (cause load, addi, rfi) |
| guest_vi_entries | tag | VI entries the guest published at done (mailbox word 20): 9 DI0 plus 9 DI1 raises up to and including the ninth DI0 raise |
| guest_si_entries | tag | 0: the SI line needs a SICOMCSR mask and the guest never writes SICOMCSR (mailbox word 21) |
| guest_dec_entries | tag | 0: the decrementer armed with `dec_arm_guest` is due at fetch 62,914,564 at the earliest, beyond the 51,351,300-instruction window (mailbox word 22) |
| guest_spurious_entries | tag | 0: every entry shows the VI cause bit (mailbox word 23) |
| guest_ext_entries | tag | 19: the inspector's taken external-entry counter at the end of the 19-field window (9 DI0 plus 10 DI1 raises, the last DI1 raise at fetch 51,346,152); not the mailbox word 24 value, which is 18 at done |
| guest_frame_word | tag | 9: the frame word at done (mailbox word 25) |

Observation points differ on purpose (stated in the oracle source): five counters are the values published into the mailbox when the guest reaches its done label, `guest_ext_entries` is the inspector reading at the window end. A consumer that reads the inspector at the done label sees 18 external entries, not 19.

`python3 -I tools/irq_reference.py --tape-digest` prints the v0.6 pixel and rumble digest line (19 fields, 5,836,800 bytes). `python3 -I tools/irq_reference.py --guest-counters` prints the six counters as one JSON line.

## Mutants and provisional primary cases (15 names, provisional)

Plan 21-06 fixes the final table from detection evidence (D-08); the campaign names in D-07 are fixed by the frozen gate, the primary cases below are candidates only.

| mutant | provisional primary case | note |
|---|---|---|
| unmutated_control | none (every case passes) | control runs first |
| ee_gate | irq_unit_ee0_no_delivery | delivery without checking EE |
| vector_offset | irq_unit_vector_ext | irq_unit_vector_dec as the second candidate |
| srr0_off4 | irq_unit_srr0_next_instr | |
| srr1_restore | irq_unit_srr1_msr_roundtrip | |
| rfi_no_msr | irq_unit_srr1_msr_roundtrip | second delivery missing; irq_unit_rfi_target_alignment as a candidate |
| mask_polarity | irq_unit_mask_off | |
| edge_vs_level_ext | irq_unit_level_ack_missing | irq_unit_level_ack_one_of_two as the second candidate |
| level_vs_edge_dec | irq_unit_dec_edge | |
| dec_reload | irq_unit_dec_edge | |
| prio_swap | irq_unit_ext_over_dec | |
| entry_keeps_ee | irq_unit_srr1_msr_roundtrip | nested entry; irq_unit_starved_isr_guard changes entry count |
| ack_not_cleared | irq_unit_level_ack_missing | |
| delivery_late | irq_unit_srr0_next_instr | irq_unit_ee_set_with_pending as the second candidate |
| refused_state_leak | irq_unit_wrong_profile_refusal | irq_unit_reset_state as the second candidate |

## Amendment commits

Both oracle amendments are separate commits whose subject starts `model amendment` and which touch only `tools/irq_reference.py`: the first adds `--tape-digest`, `--guest-counters` and the `guest_*` tags; the second adds the four scenarios, the five rows, the legacy-profile rule, the label `legacy_profile_refuses_exception_forms` and the REQUIRED lists. List them with `git log --grep='^model amendment' --format='%h %s' -- tools/irq_reference.py`.

## Checks

Resolve every id of this map against the live oracle with the acceptance command of plan 21-01 task 2; a typed id that does not resolve is a defect of this file.
