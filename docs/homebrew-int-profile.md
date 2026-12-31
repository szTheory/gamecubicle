# The interrupt profile (`homebrew-int-1`)

## Scope and non-claims

`homebrew-int-1` (`GC_PROFILE_HOMEBREW_INT`, profile id 4, created only through `gc_create_homebrew_ex`) is the
fifth profile of the core and the only one that delivers interrupts. It has everything `homebrew-si-1` has (see
[the SI profile](homebrew-si-profile.md), [the VI profile](homebrew-vi-profile.md) and
[the flat profile](homebrew-profile.md)) and adds the `GC_CAP_INTERRUPT` capability (bit value 8192): a processor
status register (MSR) with two save registers (SRR0 and SRR1), the `mtmsr`, `mfmsr` and `rfi` forms, `mtspr` and
`mfspr` of the decrementer (DEC), SRR0 and SRR1, the external exception, the decrementer exception, the
processor-interface (PI) cause and mask registers, and a read-only inspector, `gc_read_interrupt_state`. The
capability sum is 15927 (the SI profile's 7735 plus 8192); the legacy sums 7, 1543, 7719 and 7735 are unchanged,
and the four legacy profiles refuse every new form and register exactly as before.

Every rule below is spec-derived where a public source fixes it and otherwise a labeled project rule, and the whole
profile is hardware-unverified: agreement between the C code and the independent oracle shows
rule-following, not hardware accuracy, which is all it shows. What is not claimed:

- no libogc or retail compatibility claim: a raw-register guest passing says nothing about library code or any game.
- no hardware accuracy: nothing here was compared with a console, and the processor manuals cited describe the
  750 family, not the console processor.
- no hardware timing: delivery latency zero is a project rule, and time is model ticks of retired work.
- no DSP, audio, GX, PAL, EXI or disc behavior, no host injection (no function raises, drops or sets a line from
  the host) and no new stop value: a guest that waits for an interrupt runs out its budget like any spin.
- only external and decrementer exceptions vector. Every other fault stays a sticky terminal stop, and no other
  exception source (program, system call, trace, floating point or any check exception) exists.

The interrupt-service guest that exercises this profile (an original freestanding C program, admitted as a
compiled product and replayed through the installed package) never writes SICOMCSR, so it never raises an SI
interrupt. It acknowledges the SI source with a store to the PI mask, and the SI status bits that the earlier pad
guest polled are still polled. SI interrupt delivery is therefore not exercised by the guest. The SI line derivation and its delivery are covered
by the native line tests (`int_lines_api`, scenarios `lines_si_tc`, `lines_si_tc_nomask`, `lines_si_poll` and
`lines_si_poll_nomask`, and the `int_si_line_tracer` case of `int_api`). The unit controls (`irq_unit_api`) cover
delivery of the external interrupt by level, mask and priority with no SI source, and the planted mutants cover the
delivery, return and priority rules; none of them touches the SI line derivation. The guest does reproduce the
earlier pad guest's literal tape, pixels and rumble records under interrupt delivery, driven by the video-interface display interrupts and the PI mask; the
decrementer is armed far beyond the run and never fires in it.

Version v0.8 is planned as AI audio without DSP execution and reuses the PI line substrate described here; none of
it exists yet.

## Exception model

Taking an exception (project-defined entry, spec-derived where the manuals agree):

1. At a fetch, if EE (MSR bit 16) is set and a source is present, the exception is taken before the instruction at
   that address runs. A clear EE delays recognition of both exceptions. The external exception goes first when
   both are present.
2. SRR0 receives the address of the instruction that would have run next. SRR1 receives the copied MSR bits
   (bit 0, bits 5 to 9 and bits 16 to 31, masked to the bits the profile stores).
3. The MSR is changed to clear POW, EE, PR, FP, FE0, SE, BE, FE1, IR, DR, PM and RI, and LE takes the value of ILE;
   ME, ILE and IP are unaltered.
4. The next fetch is at 0x80000500 (external) or 0x80000900 (decrementer), the cached address plus the manual's
   vector offset rather than the manual's physical base. These are the only two vectors; every other fault stays
   a sticky terminal stop.

`rfi` restores MSR bits 16 to 23, 25 to 27 and 30 to 31 from SRR1 and continues at SRR0 with its two low bits clear.
Delivery latency zero is a project rule: entry adds no model ticks and retires nothing, and the first fetch after
the source is present is the one that vectors. A call that exhausts its instruction budget delivers at the first
fetch of the next call, so splitting a run into calls at any boundary leaves the result unchanged (the split
properties are named in the verification inventory).

The external request is a level, not an edge: taking the exception does not drop it. A handler that does not
acknowledge its source re-enters at every fetch after its `rfi` while EE is set, bounded only by the retire budget;
no stored line, queue or edge exists. The decrementer request is the opposite: it is latched when bit 0 of the
register changes from 0 to 1, at most one request is pending, and taking the exception cancels it.

The decrementer resets to 0xFFFFFFFF and counts down one per time-base tick (model ticks over 12; 3 ticks per
retired instruction). A guest write is anchored at the time base as it was before the writing instruction. A write
does not cancel an already latched request. A write with the sign bit set (0x80000000 or any value with bit 0 set)
is refused and stops the core before anything changes, including a write-back of a value just read; the stop is
the existing unsupported-operation stop. This is a project rule, the sign bit write refusal, labeled below.

## Registers and forms

Instruction forms added on this profile only (each refused at its own index on the four legacy profiles before any
state changes):

| Form | Behavior |
|------|----------|
| `mfmsr` | reads the stored MSR |
| `mtmsr` | stores the MSR; values that set PR, POW, SE, BE, IP, ILE or LE are refused before any change; reserved bits are masked to zero; EE takes effect for the next fetch |
| `rfi` | restores the MSR bits listed above from SRR1 and jumps to SRR0; refused before any change if SRR1 carries a refused bit |
| `mtspr` and `mfspr` of SRR0 (26), SRR1 (27) | store and read the raw 32 bits, so garbage is observable at the next `rfi` |
| `mtspr` and `mfspr` of DEC (22) | write and read the decrementer as described above |

Every other special-purpose register number from 0 to 1023, and every other form of the same primary opcodes, is
refused. The MSR resets to 0. IR and DR are stored but inert, and the profile has no BAT or MMU model: SPRG, BAT
and any address translation remain absent.

The profile also adds one data-access rule, labeled in the table below: a naturally aligned 32-bit load or store
below 0x80000000 whose word lies inside the 24 MiB of RAM reaches the same bytes as the cached address
0x80000000 plus that address (label `mem_phys_alias_data_words`, project-defined, hardware-unverified, supported
only by the guest's own header comment). It is about the access, so it covers `lwz`, `lwzx`, `lwzux`, `stw`,
`stwu` and `stwux` (update forms write RA only after the access succeeds). Halfword and byte accesses, misaligned
words, instruction fetch at those addresses, `gc_read_memory` and all four legacy profiles fault at low addresses
as before.

## Lines and PI

The external line is derived from device state each time it is looked at; acknowledging at the source clears it.

- PI cause (0xCC003000) and mask (0xCC003004) are reachable with aligned 32-bit accesses only. A 32-bit store to
  the cause changes nothing. The mask stores bits 0 to 13 and resets to 0; with the mask at zero the line stays low
  whatever the cause holds. Cause bit 16 reads 1 and never takes part in the mask intersection (the bit 16 rule;
  sources disagree on its polarity).
- Video interface: the line is the OR over the four display interrupts DI0 to DI3 of (status bit AND its enable
  bit), and cause bit 8 mirrors it. A DI store keeps enable and target and clears the status when bit 15 of the
  value is clear; it never sets a status. The register at VI offset 0x6C is a stored 16-bit register on this
  profile (value mask 0x0001, reset 0, no timing effect, the hole at 0x6E unchanged), see the 0x6C reset conflict
  below.
- Serial interface: the line is (RDSTINT AND the read-status mask bit) OR (TCINT AND the transfer-complete mask
  bit), and cause bit 3 mirrors it. A manual transfer completes inside the SICOMCSR store, so the line is visible
  at the first fetch after that store. Reading the high input word clears that channel's RDST.
- Acknowledging at the source: the guest stores to all four DI high registers (enable and target kept, status bit
  clear) and clears or restores the SI bit in the PI mask. A guest must program and acknowledge all four DI
  registers before it stores the PI mask and enables EE, because DI0 and DI1 reset enabled and an unacknowledged
  source storms.
- Inspector: `gc_read_interrupt_state` returns MSR, SRR0, SRR1, the decrementer value a guest read would return now,
  the PI cause a guest load would return, the stored mask, a pending word (external 1, decrementer 2, deliverable
  4) and the counts of exceptions taken, in a frozen 56-byte struct. It changes nothing and clears nothing.

## Oracle and independence

The expected values of the tests come from `tools/irq_reference.py`, a standard-library-only script that imports no
repository module and shares no code with `src/`. It derives every value from the cited manual tables, the public
profile documents and the algorithm written in the header comment of the guest source; the emulator never runs
there. Its output is process-independent, not source-independent: values prove rule-following, not hardware
accuracy. Its self-test (162 cases, 75 known answers) rejects planted mutations of its own rules, `--check-history`
verifies that the oracle's first implementation commit precedes every test or source change that uses a rule, and
each model change landed as its own commit before the code that uses it. A value is never edited to match the
emulator; when a derived value and a C literal disagree, the tables decide which is wrong.

The physical RAM alias rule is carried by oracle rows (the word-access and bounds rows, the fault rows at the
bounds and the legacy-profile rows) and by five rejected mutants of the rule.

## Project-defined choices and conflicts

Every behavior that no cited source fixes is a project rule and carries one of these labels. Kind
`architecture-fact` means the processor manuals cited agree on it; `single-source` means exactly one cited source
supports it; `project-defined` means the project chose it. The source count is documentation consistency, not
hardware evidence. Every project-defined and single-source item is hardware-unverified. The table has one row for
each label the oracle prints with `python3 -I tools/irq_reference.py --labels`.

| Label | Kind | Sources | Rule |
|-------|------|---------|------|
| `msr_bit_numbers` | architecture-fact | 2 | The status-register bit numbers (EE 16, PR 17, FP 18, ME 19, FE0 20, SE 21, BE 22, FE1 23, IP 25, IR 26, DR 27, RI 30, LE 31 and the others) follow the processor manuals' tables [M1][M2]; the manuals describe the 750 family, not the console processor. |
| `srr1_entry_copy_list` | architecture-fact | 2 | Exception entry copies bit 0, bits 5 to 9 and bits 16 to 31 of the status register to SRR1 [M1]; the second manual lists fewer bits [M2], and the project masks the extra bits because reserved bits are never stored. |
| `entry_msr_cleared_bits` | architecture-fact | 2 | Entry clears POW, EE, PR, FP, FE0, SE, BE, FE1, IR, DR, PM and RI, and LE takes the value of ILE [M1][M2]. |
| `rfi_restore_list` | architecture-fact | 1 | rfi restores bits 16 to 23, 25 to 27 and 30 to 31 of the status register from SRR1 [M2]; the other manual says only that rfi copies SRR1 back. |
| `vector_offsets_0500_0900` | architecture-fact | 2 | The external exception uses vector offset 0x500 and the decrementer exception 0x900 [M1][M2]. |
| `srr0_is_next_instruction` | architecture-fact | 1 | On entry SRR0 holds the address of the instruction that would have run next [M2]. |
| `ee_gates_external_and_dec` | architecture-fact | 2 | A clear EE bit delays recognition of both the external and the decrementer exception [M1][M2]. |
| `priority_external_over_decrementer` | architecture-fact | 2 | When both are pending, the external exception is taken before the decrementer exception [M1][M2]. |
| `external_request_not_cancelled_by_entry` | architecture-fact | 2 | Taking the external exception does not drop the request: the line level stays until the source drops it [M1][M2]. |
| `dec_bit0_transition_request` | architecture-fact | 2 | The decrementer request is signaled when bit 0 of the register changes from 0 to 1 [M1][M2]. |
| `dec_stall_epochs_one_request` | project-defined | 1 | A time-base jump over one, two or three whole 2^32 epochs leaves exactly one latched request and the next crossing is exactly 2^32 counts after the last one; the manual names one pending request but gives no count, so the counting rule is the project's. |
| `dec_one_pending_cancelled_when_taken` | architecture-fact | 1 | At most one decrementer request is pending and taking the exception cancels it [M2]. |
| `spr_numbers_srr0_srr1_dec` | architecture-fact | 2 | The special-purpose register numbers are SRR0 26, SRR1 27 and DEC 22 [M1][M2]. |
| `opcode_xo_mfmsr_mtmsr_mfspr_mtspr_rfi` | architecture-fact | 2 | The encodings are mfmsr XO 83, mtmsr XO 146, mfspr XO 339, mtspr XO 467 and rfi primary opcode 19 with XO 50 [M1][M2]. |
| `spr_field_half_swap` | architecture-fact | 2 | The two five-bit halves of the SPR field of mfspr and mtspr are swapped in the encoding [M1][M2]. |
| `delivery_latency_and_entry_cost_zero` | project-defined | 0 | Delivery adds no model ticks and retires nothing: this is the zero-latency rule the profile uses and no source fixes it. |
| `vector_base_cached_alias` | project-defined | 0 | Vectors are reached at 0x80000000 plus the offset (the cached address) instead of the manual's physical base selected by the IP bit. |
| `dec_write_does_not_cancel_latched_request` | project-defined | 0 | A write to the decrementer does not cancel an already latched request; the manuals are silent on this. |
| `dec_refused_sign_bit_write` | project-defined | 0 | A decrementer write with bit 0 set (the sign bit, 0x80000000) is refused and stops the core, including a write-back of a value that was just read. |
| `dec_reset_value_all_ones` | project-defined | 0 | The decrementer resets to 0xFFFFFFFF so a fresh system has no near deadline; the manual gives all zeros. |
| `model_clock_3_ticks_12_per_tb` | project-defined | 1 | The model clock advances 3 ticks per retired instruction and the time base is ticks over 12, as in the video-interface profile document; never hardware cycles. |
| `dec_anchor_before_writing_instruction` | project-defined | 1 | A decrementer write is anchored at the time base as it was before the writing instruction, consistent with the time-base read rule of the video-interface profile document. |
| `refused_msr_bit_set_by_mtmsr` | project-defined | 0 | mtmsr refuses a value that sets PR, POW, SE, BE, IP, ILE or LE, before any state changes. |
| `srr1_refusal_at_rfi` | project-defined | 0 | rfi refuses, before any state changes, when SRR1 carries any of those refused bits. |
| `srr1_write_stores_raw` | project-defined | 0 | mtspr to SRR1 keeps all 32 bits so that garbage is observable at the next rfi. |
| `reserved_bit_masking` | project-defined | 0 | mtmsr keeps behavior bits and stored-inert bits only and masks reserved bits to zero. |
| `msr_reset_value_zero` | project-defined | 1 | The status register resets to 0, so EE is clear after reset; the second manual also gives all zeros [M2]. |
| `capability_bits` | project-defined | 1 | The capability sums are 7, 1543, 7719, 7735 and 15927 for the five profiles, as stated in the profile documents. |
| `guest_constants` | project-defined | 1 | The constants of the interrupt guest (PI mask 0x108, SI acknowledge 0x100, decrementer arm value 0x00F00000, the display-interrupt programs) come from the header comment of the guest source [G]. |
| `test_seam_line` | project-defined | 0 | The external line can be raised directly only through a private test seam that the public library does not export. |
| `pi_cause_write_ignored` | project-defined | 0 | A 32-bit store to the PI cause register changes nothing; one source labels it read-only and another clears written one-bits, and no source fixes console behavior. |
| `pi_bit16_constant` | project-defined | 0 | PI cause bit 16 reads 1 and never takes part in the mask intersection; one source says 1 means pressed and another says 1 means unpressed. |
| `pi_mask_width_3fff` | project-defined | 1 | The PI mask stores bits 0 to 13 only (0x3FFF); bits without a device behind them are stored and never fire [Y]. |
| `pi_mask_reset_zero` | project-defined | 1 | The PI mask resets to 0, so nothing can fire before the guest unmasks a source; one source initializes it to 0 and none gives a reset [L]. |
| `vi_line_formula` | single-source | 1 | The VI line is the OR over DI0 to DI3 of (status AND enable) and PI cause bit 8 mirrors it [D]; the enable bit, which gated nothing in the video-interface profile, gates the line here. |
| `vi_di_target_width` | project-defined | 0 | The DI target line and column keep 10 bits each in the register file while one source declares 11; the difference is unobservable at the four programmed targets, so this is the DI target width choice. |
| `si_line_formula` | single-source | 1 | The SI line is (RDSTINT AND the read-status mask bit) OR (TCINT AND the transfer-complete mask bit) and PI cause bit 3 mirrors it [D]; it is recomputed from stored SI state and never stored as a line. |
| `si_line_tcint_at_store` | project-defined | 1 | A manual transfer completes inside the SICOMCSR store, so its line is visible at the first fetch after that store; the microsecond transfer latency of hardware is not modeled. |
| `vi_clock_jump_reanchor` | project-defined | 1 | A test-seam clock jump re-anchors the beam: boundaries up to the jump are processed, the current half-line starts at the new tick and the next boundary is one latched half-line width later. |
| `vi_timing_latch_field_start` | single-source | 1 | A guest-written half-line width or field length applies from the next field start, as the video-interface profile document says; no second source. |
| `vi_field_start_compare_width` | project-defined | 0 | Whether the display-interrupt compare at the boundary that starts a reprogrammed field uses the old or the new width is not fixed; the oracle refuses any schedule that depends on it. |
| `vi_di_compare_half_line_granularity` | single-source | 1 | A display-interrupt status is set when the beam enters frame half-line 2 x (VCT - 1) plus one if HCT exceeds the latched width, not at tick 0; a target of half-line 0 first fires at the frame wrap. |
| `si_line_poll_set_rule` | project-defined | 1 | A poll rides the VI half-line boundary at start plus (15 + 2 x max(X, 7) x j) half-lines of the latched width and sets RDST for an attached port with an unlocked input buffer; SIPOLL is latched by the first field that starts after the storing instruction. |
| `si_line_rdstint_or_of_rdst` | single-source | 1 | RDSTINT is the OR of the four per-channel RDST bits and reading the high input word clears that channel's bit; RDST polarity differs between sources. |
| `vi_level_reentry_without_ack` | project-defined | 0 | A handler that does not acknowledge its source re-enters at every fetch after its rfi while EE is set and the line is asserted, bounded only by the retire budget; no stored line, queue or edge exists. |
| `vi_disabled_source_status_readable` | project-defined | 0 | A DI source whose enable is clear still sets its status and reads it back through bit 15 of the DI high half, while the cause bit and the line stay clear. |
| `vi_di_reset_enables` | project-defined | 2 | DI0 resets enabled with line 263 and column 430 and DI1 resets enabled with line 1 and column 1 (reset enabled, per the video-interface profile document); a guest that never programs them sees the DI0 status at tick 8,108,100 and the DI1 status at the frame wrap. |
| `vi_di_store_clears_status_only` | single-source | 1 | A store to a DI high half keeps enable and target, clears the status when bit 15 of the value is clear, leaves it when bit 15 is set and never sets it. |
| `pi_mask_zero_blocks_line` | project-defined | 0 | With the PI mask at zero the external line stays low whatever the cause holds, while the cause bit still mirrors the device line. |
| `int_state_pi_mask_in_hash` | project-defined | 0 | The stored PI mask is part of the state hash and of the snapshot data, so a stale mask cannot survive a reset or load unseen. |
| `vi_reg_6c_mask` | single-source | 1 | VI offset 0x6C is a stored 16-bit register on this profile only [L][D]; the bit-0 value mask, the absence of any timing effect and the unchanged hole at 0x6E are project rules; the 54 MHz mode and the sampling-rate doubling of the library are not modeled. |
| `vi_reg_6c_reset` | single-source | 1 | The 0x6C register resets to 0 and reads its reset value after a reset or load; no source gives the console value. |
| `vi_reg_6c_reset_source_conflict` | project-defined | 2 | Sources conflict on the 0x6C reset value (libogc 0, Dolphin 1); the project picks 0 so a guest that stores nothing reads 0. |
| `int_state_layout_contract` | project-defined | 0 | gc_read_interrupt_state fills a 56-byte read-only struct (32-bit fields at offsets 0 to 36, 64-bit counters at 40 and 48) with pending bits 1, 2 and 4; this is an interface contract with no hardware counterpart. |
| `no_delivery_at_budget_end` | project-defined | 0 | A call that exhausts its budget delivers any pending exception at the first fetch of the next call. |
| `mem_phys_alias_data_words` | project-defined | 0 | On this profile only, a naturally aligned 32-bit data load or store below 0x80000000 whose word lies inside the 24 MiB of RAM reaches the same bytes as the cached address 0x80000000 plus that address, whatever MSR.DR holds; supported only by the guest's own header comment; halfword and byte forms, instruction fetch and the other four profiles fault as before. |
| `legacy_profile_refuses_exception_forms` | project-defined | 0 | The four profiles below the interrupt profile do not implement mtmsr, rfi or the SRR0, SRR1 and decrementer moves; each is refused before any state changes. |

Items worth reading by name, each a project-defined or conflicting choice:

- the sign bit write refusal of the decrementer (a write with bit 0 set stops the core, including writing back a
  value just read);
- a decrementer write does not cancel a latched request;
- PI cause and mask write semantics and the bit 16 rule;
- the VI 0x6C reset conflict (libogc 0 against Dolphin 1; the project picks 0);
- VI DI0 and DI1 reset enabled, with the guest corollary that a guest must program and acknowledge all four DI
  registers before it stores the PI mask and enables EE, or it takes a first-frame-wrap interrupt, and an
  unacknowledged source storms;
- the DI target width (10 bits stored, one source declares 11);
- the entry and `rfi` masks, and the refused MSR and SRR1 bits;
- the zero-latency delivery rule and entry cost;
- only the two vectors, and no SPRG, BAT or MMU model;
- the physical RAM alias rule (label `mem_phys_alias_data_words`; project-defined, supported by one source, the
  guest's own header comment, hardware-unverified);
- the guest's flip table: the compiled guest owns the XFB flip through a sixteen-set table indexed by the frame
  word, so that the final field of the 19-field run shows the same buffer as the earlier pad guest; this is a
  project-defined design fact of the guest, hardware-unverified, with no digest of hardware and no hardware claim.

## Verification inventory

Run in both canonical lanes (`python3 tools/check.py --build-dir build` and the same with
`--build-dir build-sanitizers --sanitizers`); counts are the cases the passing runs report.

| Stage test | Cases | What it covers |
|------------|-------|----------------|
| `int_api` | 17 | profile capability sums, legacy sums, tracer round trips, wrong-profile refusals, the alias word, bounds, legacy and DR cases |
| `int_forms_api` | 9 | encodings, MSR classes, reserved masking, refused `mtmsr` leaves state unchanged, `rfi` masks, SPR round trip, neighbour and legacy refusals |
| `int_delivery_api` | 10 | EE gate, SRR0 cases, entry masks, zero cost, level re-entry, storm bound, terminal state, other faults sticky |
| `int_split_api` | 8 | cut at the boundary, at EE enable and at `rfi`, one-instruction calls, a seeded random split property, a wrong-split control |
| `int_lifecycle_api` | 8 | reset, load equals reset, failed operations leave the hash alone, pads kept, allocation counts, a seeded state fuzz |
| `int_dec_api` | 10 | reset value, closed form, deadline edges, latch not cancelled, sign bit refusal, priority, stall, forms refusals, split at the deadline |
| `int_lines_api` | 10 | PI registers and widths, legacy faults, VI and SI lines, level re-entry, the 0x6C register, split invariance, a wrong-split control |
| `int_state_api` | 5 | inspector layout, refusals, values, counters, consumers |
| `irq_unit_api` | 17 | hand-assembled controls (EE gate, vectors, SRR round trip, level acknowledge, decrementer edge, priority, reset state, split, late-enable and starved-handler guards, wrong-profile refusal) |
| `irq_guest_api` | 6 | guest layout, pixels, rumble, cross-guest equality with the pad guest, split invariance, controls |

Planted-mutant campaign (stage with `tools/irq_mutants.py`): 15 names, one unmutated control that must pass and
14 mutants that must each be detected by a named first failing case: `ee_gate`, `vector_offset`, `srr0_off4`,
`srr1_restore`, `rfi_no_msr`, `mask_polarity`, `edge_vs_level_ext`, `level_vs_edge_dec`, `dec_reload`, `prio_swap`,
`entry_keeps_ee`, `ack_not_cleared`, `delivery_late`, `refused_state_leak`. The campaign runs in the native lane only;
the stage tests above run in both.

Installed route: the package flow builds and runs an independent consumer in an initial and a relocated install and
checks `--irq <file> <partition>` (nominal, fine and mixed partitions, plus wrong-partition, raw-flip and
starved-handler failure controls). The receipt names are `initial_irq`, `relocated_irq`, `irq_native_inventory`,
`irq_offline_generation`, `irq_fixture_identity`, `irq_output_identity`, `irq_cross_guest_equal`,
`irq_wrong_split_refused`, `irq_wrong_profile_refused`, `irq_starved_isr_guarded`, `irq_partition_replay` and
`irq_counter_control`. The receipt's interrupt output (19 fields, 5,836,800 bytes) equals the pad guest's output of
the same run. The counters the consumer prints (vi 18, si 0, dec 0, spurious 0, frame 9, taken external 19) are its
own report, compared with literals, and are not an independent measurement. The window-end inspector state it prints
(nothing pending, MSR and SRR1 equal to 0x8000, SRR0 at the guest's spin address, the decrementer read inside the
bounds the oracle derives, and 28 sets with 28 guest-time reads) is also checked by the consumer and again by the
package verifier against literals that the oracle states.

Not covered: hardware behavior of every project-defined and single-source item, SI interrupt delivery by the guest,
other hosts and compilers, and any library or retail software.

## libogc first contact

This list says what the libogc initialization paths would touch that this project does not have. It is a
first-contact list drawn from reading public sources, not a compatibility claim; no libogc code ran.

- No PAD_Init claim and no SYS_Init claim is made. Nothing here shows that either call, or any handler
  registration, callback table or asynchronous type-query layer of the library, would run.
- SPRG registers, BAT registers and any MMU or address-translation setup are still missing; so are cache controls
  beyond the forms already documented, the low-memory globals the library owns and any system-time or alarm layer.
- The library's SIEXILK write and its read of the VI 0x6C register are not modeled as behavior beyond what the
  other profile documents and the table above state.

Nothing in this document is a libogc claim; see [the deviations page](si-deviations.md) for the pad-initialization
first-contact list.

## Sources

Public pages were read for facts only; nothing is vendored or quoted beyond short fragments, and no source is an
expected-value source. Retrieval dates are UTC. The oracle tags are derived from the first two manuals and the
profile documents; the other sources corroborate or conflict and are labeled as such above.

| Tag | Source | Retrieved | Used for |
|-----|--------|-----------|----------|
| M1 | MPC750 RISC Microprocessor Family User's Manual, MPC750UM/D Rev. 1 (12/2001), https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf | 2026-12-02 | MSR bits, entry list, vector offsets, priorities, SPR numbers, opcodes |
| M2 | Programming Environments Manual for 32-Bit Implementations of the PowerPC Architecture, MPCFPE32B Rev. 3 (9/2005), read from a public archive snapshot of https://www.nxp.com/docs/en/reference-manual/MPCFPE32B.pdf (the current address no longer serves it) | 2026-12-02 | `rfi`, entry register settings, decrementer semantics, priorities |
| Y | Community GameCube register document, chapter 5 (YAGCD), https://hitmen.c02.at/files/yagcd/yagcd/chap5.html | 2026-12-02 | PI, VI and SI register descriptions |
| L | libogc, https://github.com/devkitPro/libogc (master) and the libogc2 fork, https://github.com/extremscorner/libogc2 | 2026-12-02 | how library code programs the interrupt, video and serial registers (facts only) |
| D | Dolphin emulator, https://github.com/dolphin-emu/dolphin (processor-interface, video-interface and serial-interface files) | 2026-12-02 | facts only: which constants and rules a working emulator uses; GPL-2.0-or-later, no code, comment or table copied |
| P | this repository's profile documents ([VI](homebrew-vi-profile.md), [SI](homebrew-si-profile.md)) and the header comment of the interrupt guest source | 2026-12-02 | model clock, time-base read rule, capability sums, guest constants |

The Gekko processor manual and the 750CL data sheet have no public primary copy that was found, so everything above
that names the console processor rests on the 750-family manuals plus facts read from library and emulator
sources, and is labeled hardware-unverified.
