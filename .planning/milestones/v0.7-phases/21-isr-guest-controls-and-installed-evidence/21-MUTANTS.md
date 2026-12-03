# Phase 21 planted-mutant campaign (stage 21m)

Tool: `tools/irq_mutants.py`, hook command `python3 -I tools/irq_mutants.py --build-dir <B> --campaign`, run by `tools/check.py` as an isolated hook with the 900 s timeout once the pin line `21m` is present. Plan 21-06, decisions D-07 and D-08, requirement GUEST-02 (stage 21u is the other half).

## What the campaign does

- One unmutated control first: the five campaign executables (`irq_unit_api`, `int_delivery_api`, `int_lines_api`, `int_dec_api`, `int_lifecycle_api`) are built in a scratch copy of the tree and every case must pass.
- Then 14 planted mutants, serially, each one exact-once textual replacement in the scratch copy only (zero or several matches abort), a compile of only the executables that mutant needs (the unit executable first, then one neighbouring stage test), a run with a 60 s timeout per executable, and the failing cases read from the JSON report. Mutants are compile-only and serial; no mutated source is ever executed outside the scratch copy.
- Detection means the first failing case of the ordered run equals the mutant's primary case. A first failure in another case, a timeout, a build error, a crash and a survivor are each recorded as such and fail the campaign (the tool exits non-zero, the gate sees no passing line).
- The tool checks by digest that tracked `src/`, `include/`, `tests/`, `tools/` and `CMakeLists.txt` are unchanged after the run, and writes its cache only for a fully detected campaign. The primary cases are checked at run time against the frozen validator's case set (`check.si_case_names` over the landed stage inventories), not against a private list.
- `src/` and `include/` are unchanged since `2e68a2d` (checked by diff).

## Table

First failing case is the first entry of the ordered failing list of the observed run. "Also fails" lists the sharper or neighbouring unit cases that the same mutant fails later in the same run (observed, not required).

| mutant | replaced construct | primary case | observed first failing case | detected | also fails (unit floors) |
|---|---|---|---|---|---|
| ee_gate | the EE test in front of the delivery selection is removed, so a pending source enters with EE clear | irq_unit_ee0_no_delivery | irq_unit_ee0_no_delivery | yes | irq_unit_ee_set_with_pending, irq_unit_vector_ext, irq_unit_srr1_msr_roundtrip and others |
| vector_offset | the external vector offset 0x500 becomes 0x600 | irq_unit_ee_set_with_pending | irq_unit_ee_set_with_pending | yes | irq_unit_vector_ext |
| srr0_off4 | entry saves the next instruction address plus 4 in SRR0 | irq_unit_ee_set_with_pending | irq_unit_ee_set_with_pending | yes | irq_unit_srr0_next_instr |
| srr1_restore | the MSR image saved in SRR1 drops the FE0 bit, so the rfi restore cannot return it | irq_unit_srr1_msr_roundtrip | irq_unit_srr1_msr_roundtrip | yes | none other in the unit executable |
| rfi_no_msr | rfi takes the restore bits from the current MSR instead of SRR1, so the MSR is not restored | irq_unit_srr1_msr_roundtrip | irq_unit_srr1_msr_roundtrip | yes | irq_unit_rfi_target_alignment |
| mask_polarity | a zero PI mask is treated as all sources open (the mask gate is inverted at zero) | irq_unit_mask_off | irq_unit_mask_off | yes | none other in the unit executable |
| edge_vs_level_ext | taking an external exception consumes the device request (VI status cleared at entry), as an edge would | irq_unit_level_ack_missing | irq_unit_level_ack_missing | yes | irq_unit_starved_isr_guard |
| level_vs_edge_dec | taking the decrementer exception no longer clears the latched request, so it behaves as a level | irq_unit_dec_edge | irq_unit_dec_edge | yes | irq_unit_ext_over_dec |
| dec_reload | taking the decrementer exception reloads the register with 0, so the request fires again at once | irq_unit_dec_edge | irq_unit_dec_edge | yes | irq_unit_ext_over_dec |
| prio_swap | the decrementer is selected ahead of the external source | irq_unit_ext_over_dec | irq_unit_ext_over_dec | yes | none other in the unit executable |
| entry_keeps_ee | entry does not clear EE, so a held level line nests | irq_unit_ee_set_with_pending | irq_unit_ee_set_with_pending | yes | irq_unit_srr1_msr_roundtrip |
| ack_not_cleared | an acknowledging store to the VI interrupt register no longer drops the status bit | irq_unit_level_ack_missing | irq_unit_level_ack_missing | yes | irq_unit_level_ack_one_of_two |
| delivery_late | delivery waits one extra fetch after the source first pends | irq_unit_ee_set_with_pending | irq_unit_ee_set_with_pending | yes | irq_unit_srr0_next_instr, irq_unit_vector_ext |
| refused_state_leak | a refused word of the legacy-profile mtmsr path changes a register | irq_unit_wrong_profile_refusal | irq_unit_wrong_profile_refusal | yes | none other in the unit executable |

Primary-case reasoning where the oracle map's provisional candidate changed (D-08, "correct it from observed first failures"):

- vector_offset, srr0_off4, entry_keeps_ee, delivery_late: the case `irq_unit_ee_set_with_pending` runs second in the frozen order and itself asserts the first entry's vector word and SRR0 (`sc_ee_gate_d0_vec`, `sc_ee_gate_d0_srr0`) and, with a held line and a no-acknowledge handler, the entry count and entry fetch. Any change to those entry facts fails it before the later, sharper case can; the sharper cases (`irq_unit_vector_ext`, `irq_unit_srr0_next_instr`, `irq_unit_srr1_msr_roundtrip`) were checked and also fail for the same mutants (last column). The primary is the first case that intentionally observes the property, not an accident of ordering.
- ack_not_cleared and edge_vs_level_ext: `irq_unit_level_ack_missing` exercises the acknowledged and the never-acknowledged handler in one scenario, so it fails first when acknowledgement stops working or when the request is consumed at entry; `irq_unit_level_ack_one_of_two` also fails for ack_not_cleared.
- srr1_restore was first planted as a store-EE-drop and failed `irq_unit_ee_set_with_pending` first through the lost re-enable; the final mutant drops an inert bit (FE0) so only the SRR1 and MSR round-trip observes it.
- mask_polarity was first planted as an inverted intersection and failed `irq_unit_level_ack_missing` first; the final mutant changes only the zero-mask rule, which is exactly what `irq_unit_mask_off` states.
- dec_reload was first planted on the write form (`irq_unit_vector_dec` failed first by entry timing) and on the settle reload (only `int_dec_stall_one_request` failed, no unit floor); the final mutant reloads after delivery, which the unit floor `irq_unit_dec_edge` observes.
- refused_state_leak: the first plant wrote the interrupt-state SRR0 on a legacy profile, which the unit case cannot see (the interrupt-state hash is 0 on a legacy profile, by design of the seam); the final mutant changes a general register on the refused word, which the unit case observes through the register readback and the twin comparison. The interrupt-state variant is caught by `int_life_failed_ops_hash`, a stage case, not by the unit floor.

No oracle, expected value or test was edited and no mutant was weakened to obtain these rows.

## Cost

Host (`uname -sm`): `Darwin arm64`. Local evidence from one host, not hardware cycles. Registered target of `21-BENCH.md` item (c): cold campaign at most 450 seconds, hook timeout 900 seconds the only hard cap.

```
campaign_cold_seconds: 31.45
campaign_warm_seconds: 0.0002
```

- Cold run: forced by the fresh override, through the real hook command; one-minute load average 13.31 just before, observed 31.45 s total for the control plus 14 mutants (each mutant 1.8 to 2.1 s, so the build of a handful of executables dominates). A second forced cold run read 29.06 s at load 12; the cold campaign inside the sanitizer lane's own build directory read 29.88 s.
- Warm run: a cache hit, 0.0002 s (the tool prints the saved cold total beside it).
- The cold time is far under the registered 450 s target (about 7 percent of it) and under the 900 s hook cap.
- Lane totals around the landing (`timings.total_seconds` of the lane receipts): normal lane first run with the campaign enrolled 69.71 s (native controls 44.99 s), sanitizer lane first run 106.11 s (native controls 93.39 s, which includes the campaign cold in its own build directory); second runs, warm, 31.25 s (native controls 5.59 s, package 12.98 s) and 28.80 s (native controls 16.60 s). The sanitizer first-run figure is 5.2 s above the 100.89 s cold budget (b) of `21-BENCH.md` at one-minute loads of 6 to 13; it is the first run after a new campaign and a pin line, not a build-file edit, and is reported here as measured, not as a verdict on the budget. The warm figures are inside the warm bounds (a) of 36.98 s and 45.41 s from a single warm round each; plan 21-08 owns the final warm minima over at least three rounds.
- Mutants are compile-only and serial, and the campaign runs serially after the 18m campaign in isolation (the gate's `isolated` hook flag).
