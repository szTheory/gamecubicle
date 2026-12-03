# Phase 19 Admission Contract (v0.7 stage rows)

Plan 19-14 output. Documentation only. Plan 19-02 transcribes each table below one-to-one into `SI_STAGES` of `tools/check.py` as an inert marker-gated row and checks agreement with a python command. Where table and contract differ, the contract binds and the table is the defect.

## Purpose and conventions

- Names in this contract are binding. A later plan may add a floor name, package name or phrase (a superset is allowed) but never drop or rename one.
- Field vocabulary of a row table: `id`, `marker` (the file whose presence turns the row on), `requires` (the row that must already have landed), `ctest` (CTest name), `floor` (required inventory names the test executable must print), `exit42` (negative-control flags and the regex tag each prints on a deliberate wrong result), `reference` (the C file plus the independent oracle), `hooks` (script, phase `prepare|generate|check|self_test|campaign`, args, output `pattern`, `payload`, `sample`), `private symbols` (test-only symbols that must not appear in public headers), `sources` and `globs` (digest-bound files), `artifacts`, `package names`, `receipt keys`, `fixture products` (name, admission file, key), `docs and phrases`, `mutants and campaign key`.
- Test-executable rows share one shape: reference pair is `tests/<name>.c` with the oracle `tools/irq_reference.py`, artifacts equal the executable, and the CTest name equals the executable.
- Hardware statements are limited to what the cited sources of the row say. This contract adds no new hardware claim.

## Requires edges and landing orders

Each row requires the previous row in table order (19p, 19o, 19i, 19f, 19d, 19s, 19l, 19c, 20l, 20n, 21u, 21g, 21m, 21d) except these:

- 19c requires 19d, NOT 19l.
- 20l requires 19l.
- 21g, 21m and 21d require 21u. No other row may depend on 21g: it is the compiled-guest row that never lands under the PROBE-02 fallback.

Two landing orders are real:

- DEC proceeds: 19p, 19o, 19i, 19f, 19d, 19c, 19s, 19l, 20l, 20n, 21u, 21g, 21m, 21d.
- DEC moved to Phase 20: 19p, 19o, 19i, 19f, 19d, 19s, 19l, 19c, 20l, 20n, 21u, 21g, 21m, 21d.

19c requires 19d admits both orders. The DEC row lands in 19-11 before 19s and 19l land in 19-12 and 19-13, so a 19l requirement would fail `si_stages_landed` with "SI stage order: 19c requires 19l". The table neighbours 19s requires 19d and 19l requires 19s still admit both orders (19s and 19l land after 19d whichever way DEC goes; 19s never depends on DEC because the DEC-deadline partition cases live in 19c).

## Phase 19 rows

### Row 19p

| field | value |
|-------|-------|
| id | 19p |
| marker | `fixtures/irq-probe/gate-decision.json` |
| requires | none (first row; the previous gate row is 18m) |
| ctest | none |
| floor | none |
| exit42 | none |
| reference | none |
| hooks | `tools/probe_irq.py --self-test` (when self_test, pattern `PROBE_IRQ_SELFTEST_PASS cases=N`); `tools/probe_irq.py --check` (when check, pattern `PROBE_IRQ_CHECK_PASS {json}`, payload `guest_producer_invocations` 0 and `cut_verdict` in the set of the two verdicts) |
| private symbols | none |
| sources | `tools/probe_irq.py`, `fixtures/irq-probe/guest.c`, `fixtures/irq-probe/start.s`, `fixtures/irq-probe/link.ld`, `fixtures/irq-probe/probe-report.json`, `fixtures/irq-probe/probe.elf`, `fixtures/irq-probe/gate-decision.json` |
| globs | none |
| artifacts | none |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |

### Row 19o

| field | value |
|-------|-------|
| id | 19o |
| marker | `tools/irq_reference.py` |
| requires | 19p |
| ctest | none |
| floor | none |
| exit42 | none |
| reference | none |
| hooks | `tools/irq_reference.py --self-test` (when self_test, pattern `IRQ_REF_SELFTEST_PASS cases=N known_answers=M`) |
| private symbols | none |
| sources | `tools/irq_reference.py` |
| globs | none |
| artifacts | none |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |

### Row 19i

| field | value |
|-------|-------|
| id | 19i |
| marker | `tests/int_api.c` |
| requires | 19o |
| ctest | `int_api` |
| floor | `int_profile_caps`, `int_legacy_sums`, `int_tracer_roundtrip`, `int_wrong_profile_refusal` |
| exit42 | `--wrong-result` regex tag `INT_WRONG_RESULT` |
| reference | `tests/int_api.c` with oracle `tools/irq_reference.py` |
| hooks | none |
| private symbols | `gc_test_int_state_hash`, `gc_test_int_snapshot`, `gc_test_int_set_line` |
| sources | `src/interrupt.h`, `src/test_int.h`, `tests/int_api.c` |
| globs | `src/interrupt*.h` |
| artifacts | `int_api` |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |

### Row 19f

| field | value |
|-------|-------|
| id | 19f |
| marker | `tests/int_forms_api.c` |
| requires | 19i |
| ctest | `int_forms_api` |
| floor | `int_forms_encodings`, `int_msr_classes`, `int_msr_reserved_masked`, `int_mtmsr_refused_unchanged`, `int_rfi_masks`, `int_spr_srr_roundtrip`, `int_neighbour_refusals`, `int_legacy_form_refusals` |
| exit42 | `--wrong-result` regex tag `INT_FORMS_WRONG_RESULT` |
| reference | `tests/int_forms_api.c` with oracle `tools/irq_reference.py` |
| hooks | none |
| private symbols | none |
| sources | `tests/int_forms_api.c` |
| globs | none |
| artifacts | `int_forms_api` |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |

### Row 19d

| field | value |
|-------|-------|
| id | 19d |
| marker | `tests/int_delivery_api.c` |
| requires | 19f |
| ctest | `int_delivery_api` |
| floor | `int_delivery_ee_gate`, `int_delivery_srr0_cases`, `int_delivery_entry_masks`, `int_delivery_zero_cost`, `int_delivery_level_reentry`, `int_delivery_storm_bound`, `int_delivery_terminal_state`, `int_delivery_other_faults_sticky`, `int_delivery_vector_content_fault`, `int_delivery_ee_enable_timing` |
| exit42 | `--wrong-result` regex tag `INT_DELIVERY_WRONG_RESULT` |
| reference | `tests/int_delivery_api.c` with oracle `tools/irq_reference.py` |
| hooks | none |
| private symbols | none |
| sources | `tests/int_delivery_api.c` |
| globs | none |
| artifacts | `int_delivery_api` |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |

### Row 19s

| field | value |
|-------|-------|
| id | 19s |
| marker | `tests/int_split_api.c` |
| requires | 19d (never DEC) |
| ctest | `int_split_api` |
| floor | `int_split_cut_boundary`, `int_split_cut_ee_enable`, `int_split_cut_rfi`, `int_split_one_instruction`, `int_split_random`, `int_split_wrong_split`, `int_split_storm_ticks`, `int_split_static_assertions` |
| exit42 | `--wrong-result` regex tag `INT_SPLIT_WRONG_RESULT`; `--wrong-split` regex tag `INT_SPLIT_WRONG_SPLIT` |
| reference | `tests/int_split_api.c` with oracle `tools/irq_reference.py` |
| hooks | none |
| private symbols | none |
| sources | `tests/int_split_api.c` |
| globs | none |
| artifacts | `int_split_api` |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |

### Row 19l

| field | value |
|-------|-------|
| id | 19l |
| marker | `tests/int_lifecycle_api.c` |
| requires | 19s |
| ctest | `int_lifecycle_api` |
| floor | `int_life_reset`, `int_life_load_equals_reset`, `int_life_failed_ops_hash`, `int_life_pads_kept`, `int_life_alloc_counts`, `int_life_alloc_failure_five_profiles`, `int_life_state_fuzz`, `int_life_seam_absence` |
| exit42 | `--wrong-result` regex tag `INT_LIFE_WRONG_RESULT` |
| reference | `tests/int_lifecycle_api.c` with oracle `tools/irq_reference.py` |
| hooks | none |
| private symbols | none |
| sources | `tests/int_lifecycle_api.c` |
| globs | none |
| artifacts | `int_lifecycle_api` |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |

### Row 19c

| field | value |
|-------|-------|
| id | 19c |
| marker | `tests/int_dec_api.c` |
| requires | 19d, NOT 19l (19c requires 19d: admits both landing orders) |
| ctest | `int_dec_api` |
| floor | `int_dec_reset_value`, `int_dec_closed_form`, `int_dec_deadline_edges`, `int_dec_latch_no_cancel`, `int_dec_sign_bit_refusal`, `int_dec_rebase_seam`, `int_dec_priority_external_first`, `int_dec_stall_one_request`, `int_dec_forms_refusals`, `int_dec_split_cut_deadline` |
| exit42 | `--wrong-result` regex tag `INT_DEC_WRONG_RESULT` |
| reference | `tests/int_dec_api.c` with oracle `tools/irq_reference.py` |
| hooks | none |
| private symbols | none |
| sources | `tests/int_dec_api.c` |
| globs | none |
| artifacts | `int_dec_api` |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |
| note | The DEC-deadline partition cases live here (`int_dec_split_cut_deadline`) so row 19s never depends on DEC. |

## Phase 20 rows

### Row 20l

| field | value |
|-------|-------|
| id | 20l |
| marker | `tests/int_lines_api.c` |
| requires | 19l |
| ctest | `int_lines_api` |
| floor | `int_pi_registers`, `int_pi_width_matrix`, `int_pi_legacy_faults`, `int_vi_line`, `int_si_line`, `int_level_reentry`, `int_vi_6c`, `int_lines_split_invariance`, `int_lines_wrong_split`, `int_lines_labels` |
| exit42 | `--wrong-result` regex tag `INT_LINES_WRONG_RESULT`; `--wrong-split` regex tag `INT_LINES_WRONG_SPLIT` |
| reference | `tests/int_lines_api.c` with oracle `tools/irq_reference.py` |
| hooks | none |
| private symbols | none |
| sources | `tests/int_lines_api.c` |
| globs | none |
| artifacts | `int_lines_api` |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |

### Row 20n

| field | value |
|-------|-------|
| id | 20n |
| marker | `tests/int_state_api.c` |
| requires | 20l |
| ctest | `int_state_api` |
| floor | `int_state_layout`, `int_state_refusals`, `int_state_values`, `int_state_counters`, `int_state_consumers` |
| exit42 | `--wrong-result` regex tag `INT_STATE_WRONG_RESULT` |
| reference | `tests/int_state_api.c` with oracle `tools/irq_reference.py` |
| hooks | none |
| private symbols | none |
| sources | `tests/int_state_api.c` |
| globs | none |
| artifacts | `int_state_api` |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |

## Phase 21 rows

### Row 21u

| field | value |
|-------|-------|
| id | 21u |
| marker | `tests/irq_unit_api.c` |
| requires | 20n |
| ctest | `irq_unit_api` |
| floor | `irq_unit_ee0_no_delivery`, `irq_unit_ee_set_with_pending`, `irq_unit_vector_ext`, `irq_unit_vector_dec`, `irq_unit_srr0_next_instr`, `irq_unit_srr1_msr_roundtrip`, `irq_unit_rfi_target_alignment`, `irq_unit_level_ack_missing`, `irq_unit_level_ack_one_of_two`, `irq_unit_dec_edge`, `irq_unit_mask_off`, `irq_unit_ext_over_dec`, `irq_unit_reset_state`, `irq_unit_split_invariance`, `irq_unit_late_enable_hang_guard`, `irq_unit_starved_isr_guard`, `irq_unit_wrong_profile_refusal` |
| exit42 | `--wrong-result` regex tag `IRQ_UNIT_WRONG_RESULT` |
| reference | `tests/irq_unit_api.c` with oracle `tools/irq_reference.py` |
| hooks | none |
| private symbols | none |
| sources | `tests/irq_unit_api.c` |
| globs | none |
| artifacts | `irq_unit_api` |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | none |

### Row 21g

| field | value |
|-------|-------|
| id | 21g |
| marker | `fixtures/irq/admission.json` |
| requires | 21u (no other row may depend on 21g) |
| ctest | `irq_guest_api` |
| floor | `irq_guest_layout`, `irq_guest_pixels`, `irq_guest_rumble`, `irq_guest_cross_guest_equal`, `irq_guest_split_invariance`, `irq_guest_controls` |
| exit42 | `--wrong-byte` regex tag `IRQ_GUEST_WRONG_BYTE`; `--wrong-split` regex tag `IRQ_GUEST_WRONG_SPLIT` |
| reference | `tests/irq_guest_api.c` with oracle `tools/irq_reference.py` |
| hooks | `tools/build_irq.py` prepare (`--build-dir {B} --prepare`), generate (`--build-dir {B} --generate-outputs`), check (`--build-dir {B} --check`), each with pattern `IRQ_PROOF_PASS {json}` and the same status and invocation payload as the SI proof; self_test (`--self-test`) with pattern `IRQ_BUILD_SELFTEST_PASS cases=N` |
| private symbols | none |
| sources | `fixtures/irq/admission.json`, `tools/build_irq.py`, `tests/irq_guest_api.c` |
| globs | none |
| artifacts | `irq_guest_api`, `generated/irq.elf`, `generated/irq_fixture.h`, `irq-proof.json` |
| package names | `initial_irq`, `relocated_irq`, `irq_native_inventory`, `irq_offline_generation`, `irq_fixture_identity`, `irq_output_identity`, `irq_cross_guest_equal`, `irq_wrong_split_refused`, `irq_wrong_profile_refused`, `irq_starved_isr_guarded`, `irq_partition_replay`, `irq_counter_control` |
| receipt keys | `irq_output` (derivation `irq_output_expected`, see Receipt derivations) |
| fixture products | `irq.elf` from `fixtures/irq/admission.json` key `product.sha256` |
| docs and phrases | none |
| mutants and campaign key | none |
| note | The `--irq` package rows are conditional on the 19-04 gate decision. |

### Row 21m

| field | value |
|-------|-------|
| id | 21m |
| marker | `tools/irq_mutants.py` |
| requires | 21u |
| ctest | none |
| floor | none |
| exit42 | none |
| reference | none |
| hooks | `tools/irq_mutants.py --build-dir {B} --campaign` (when campaign, isolated, timeout 900, run serially after the 18m campaign; output line keeps the single-line `SI_MUTANTS_LINE` shape and is validated against the 21m set only) |
| private symbols | none |
| sources | `tools/irq_mutants.py` |
| globs | none |
| artifacts | none |
| package names | none |
| receipt keys | `irq_mutants` beside the unchanged `si_mutants` |
| fixture products | none |
| docs and phrases | none |
| mutants and campaign key | campaign_key `irq_mutants`; own required set, disjoint from the 18m set: `unmutated_control`, `ee_gate`, `vector_offset`, `srr0_off4`, `srr1_restore`, `rfi_no_msr`, `mask_polarity`, `edge_vs_level_ext`, `level_vs_edge_dec`, `dec_reload`, `prio_swap`, `entry_keeps_ee`, `ack_not_cleared`, `delivery_late`, `refused_state_leak` |

### Row 21d

| field | value |
|-------|-------|
| id | 21d |
| marker | `docs/homebrew-int-profile.md` |
| requires | 21u |
| ctest | none |
| floor | none |
| exit42 | none |
| reference | none |
| hooks | none |
| private symbols | none |
| sources | `docs/homebrew-int-profile.md` |
| globs | none |
| artifacts | none |
| package names | none |
| receipt keys | none |
| fixture products | none |
| docs and phrases | `docs/homebrew-int-profile.md` headings: Scope and non-claims, Exception model, Registers and forms, Lines and PI, Oracle and independence, Project-defined choices and conflicts, Verification inventory, libogc first contact, Sources. Phrases: spec-derived; hardware-unverified; rule-following, not hardware accuracy; delivery latency zero is a project rule; no libogc or retail compatibility claim; only external and decrementer exceptions vector. |
| mutants and campaign key | none |

## Mutant campaigns

- Row 18m keeps its required set and receipt key `si_mutants`.
- Row 21m has its OWN required set (listed in its table, disjoint from the 18m set) and `campaign_key` `irq_mutants`. It has one campaign hook, isolated, run serially after the 18m campaign.
- Each campaign is validated against its own set only, never a merged union. The receipt carries `irq_mutants` beside the unchanged `si_mutants`.

## Receipt derivations

Registry from receipt key to an independent derivation and a failure label:

| receipt key | derivation | failure label |
|-------------|------------|---------------|
| `pad_output` | the existing pad-digest derivation | `pad` |
| `irq_output` | `irq_output_expected`: the same pad-digest derivation (the ISR guest reproduces the v0.6 pad output); once Phase 21 adds the oracle flag `--tape-digest` to `tools/irq_reference.py` as a model amendment (not delivered by 19-05), the printed digest as well | `irq` |
| `si_mutants` | the 18m campaign line validated against the 18m set | `si_mutants` |
| `irq_mutants` | the 21m campaign line validated against the 21m set | `irq_mutants` |

## Requirement walk-through

| requirement | gating row or plan | note |
|-------------|--------------------|------|
| GATE-01 | 19-01 | preflight and repair; no stage row |
| GATE-02 | this contract and 19-02 | batched admission transcribes this contract |
| PROBE-01 | 19p | probe tool, fixture and gate decision |
| PROBE-02 | 19p decision and the 19-10 bench gate | no row |
| ORACLE-01 | 19o | independent oracle self-test |
| CPU-01 | 19i | profile caps, interrupt state API |
| CPU-02 | 19f | forms and MSR classes |
| CPU-03 | 19d | delivery |
| CPU-04 | 19c | DEC; row moves in landing order only |
| CPU-05 | 19s | split invariance |
| API-02 | 19l | lifecycle |
| PI-01 | 20l | PI registers |
| PI-02 | 20l | PI width matrix and legacy faults |
| VI-01 | 20l | VI line |
| API-01 | 20n | state API |
| GUEST-01 | 21g and 21u | conditional on the 19-04 gate decision |
| GUEST-02 | 21u and 21m | unit controls and IRQ mutants |
| PKG-01 | 21g | the `--irq` rows are conditional on the 19-04 gate decision |
| PKG-02 | 19l, 19s and 21m inventories and the 19-10 cost record | inventories and cost |
| PKG-03 | 21d | homebrew interrupt profile doc |

## Amendments

- G-01 (2026-12-03, owner decision): the last bullet of the Admission record (any later need to edit `tools/check.py` is a defect, not a third admission) is amended for exactly one admission, taken by plan 21-00 of Phase 21. It makes two fixes: the documentation phrase-damage control damages a one-word stage phrase for real (stage 21d), and the IRQ `--tape-digest` cross-check refuses every nonzero oracle exit except the unknown-flag outcome before stage 21g lands (Phase 19 review item WR-01). No stage row, name, floor, tag or pin changes.

## Admission record

Admitted by plan 19-02 (single batched admission of `tools/check.py`; the repair admission of 19-01 is the only other one in Phase 19).

- `tools/check.py` sha256 after admission: `4449005cdccc2748329c64f1957f0b1898f8b4e2e377283549cfc6e05dd89f40` (equal to `source_sha256` in `fixtures/original-sum.json`).
- Stage table: six v0.6 rows (closed prefix `SI_CLOSED_PREFIX`) plus the 14 rows of this contract, in the contract's table order, all inert (landed set unchanged: 16a, 16b, 17, 18, 18g, 18m; `fixtures/si-stages.txt` unchanged).
- Table and contract agree one-to-one (checked by the Task 2 agreement command). Transcription notes: the 19p row keeps `requires` none per this contract (the closed prefix is enforced by `validate_si_closed_prefix` in `si_landed_checked`); the 21d phrase list is transcribed as six separate phrases split at the semicolons; the verdict set of 19p is `within-cut` and `over-cut`.
- Any later need to edit `tools/check.py` in v0.7 is a defect to report, not a third admission to take.
