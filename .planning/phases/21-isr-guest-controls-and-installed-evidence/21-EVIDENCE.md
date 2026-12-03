# Phase 21 Evidence

Newly executed evidence of Phase 21. Each recorded value is a single line pasted from a tool or driver output, never typed.

## Tracer (plan 21-03, task 1)

The guest is the byte-identical copy of the Phase 19 deciding product, run on profile homebrew-int-1 from the scratch output of `tools/build_irq.py --scratch`, with the v0.6 literal tape applied at its exact guest-time ticks, in calls of at most 4096 instructions, until the end of the 19-field window. The driver is a throwaway program kept outside the repository and is not committed; the agreement line below comes from the committed `--compare-counters` mode.

oracle_counters: {"dec_entries": 0, "ext_entries": 19, "frame_word": 9, "si_entries": 0, "spurious_entries": 0, "vi_entries": 18}
inspector_counters: {"vi_entries": 18, "si_entries": 0, "dec_entries": 0, "spurious_entries": 0, "ext_entries": 19, "frame_word": 9}
tracer_agreement: equal
tracer_retired: 51351300
tracer_final_stop: GC_BUDGET_EXHAUSTED
tracer_host: Darwin arm64

The counters other than ext_entries are the guest's handler counters read from its mailbox words 20 to 25; ext_entries is the inspector's taken_external count at the window end (the guest's own mailbox copy of it is 18 at the done label).

## Replay (plan 21-03, task 3)

The explicit compile replay of `tools/build_irq.py --rebuild` with the pinned, cached producer archive, in an isolated temporary directory, compared byte for byte with `fixtures/irq/fixture.elf`. The two values below are the product_sha256 and guest_producer_invocations members of the JSON the command printed. The archive is identified by its pinned digest only.

replay_product_sha256: e1dfb90558a5c07715f885d0ef0470f562c18472f4ae46cb491b99d2bfcb1900
replay_producer_invocations: 1
replay_archive_sha256: 75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d
replay_status: passed

## Revised guest, first run (plan 21-03.1, task 1)

Owner decision R-01 (2026-12-03) revised the guest once: the flip table is indexed by the frame word. The sections above are the first revision as executed and are superseded by this plan. The revised probe product (sha256 be23c3246b958c0780c377083d34b5c838eb78bbf9cf022d400c5c31c66cc896, 3728 bytes) is run on profile homebrew-int-1 with the v0.6 literal tape applied at its exact guest-time ticks (nominal partition, calls of at most 4096 instructions) for the 19-field window, comparing every field's pixels and every port's rumble record with the application's literal expectation. The control runs the same driver on the product of the preceding commit (the first revision). The driver is a throwaway program kept outside the repository; its source is not committed. The lines below are pasted from the driver output.

rev1_pixel_fnv1a64: 015c5382976e4725
rev1_rumble_fnv1a64: 1c7eb80bd0d93265
rev1_fields_equal: 19
rev1_control_old_product_first_mismatch_field: 19
rev1_host: Darwin arm64

Planning cross-check of the regenerated product and link script (observed in planning by a scratch compile with the same pinned producer; not a gate):

rev1_planning_crosscheck_product: equal
rev1_planning_crosscheck_linkld: equal

## Revised guest, admitted-copy path (plan 21-03.1, task 3)

The revised guest is run from the scratch output of `tools/build_irq.py --scratch` (the admitted-copy path) on profile homebrew-int-1 with the v0.6 literal tape applied at its exact guest-time ticks, under the three partitions nominal (calls of at most 4096 instructions), fine (17) and mixed (seeded random budgets), each comparing all 19 fields and every port's rumble record with the application's literal expectation. The counters line is the nominal run's: the guest's handler counters from mailbox words 20 to 25 and the inspector's taken external count for ext_entries. The agreement line is computed by `tools/build_irq.py --compare-counters`. The driver is a throwaway program outside the repository and is not committed. The explicit compile replay is `tools/build_irq.py --rebuild` with the pinned cached producer archive (identified by its pinned digest only), compared byte for byte with `fixtures/irq/fixture.elf`; the two replay values are the product_sha256 and guest_producer_invocations members of its JSON. These sections supersede the first-revision sections above.

rev_oracle_counters: {"dec_entries": 0, "ext_entries": 19, "frame_word": 9, "si_entries": 0, "spurious_entries": 0, "vi_entries": 18}
rev_inspector_counters: {"vi_entries": 18, "si_entries": 0, "dec_entries": 0, "spurious_entries": 0, "ext_entries": 19, "frame_word": 9}
rev_tracer_agreement: equal
rev_pixel_fnv1a64: 015c5382976e4725
rev_rumble_fnv1a64: 1c7eb80bd0d93265
rev_partitions_equal: 3
rev_retired: 51351300
rev_final_stop: GC_BUDGET_EXHAUSTED
rev_replay_product_sha256: be23c3246b958c0780c377083d34b5c838eb78bbf9cf022d400c5c31c66cc896
rev_replay_producer_invocations: 1
rev_replay_archive_sha256: 75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d
rev_replay_status: passed
rev_host: Darwin arm64

## Frozen validator and the package flow (plan 21-05, task 1)

The frozen `check.validate_package_receipt` was run in a scratch process with every stage listed as landed (the stage table passed as the landed list, the required-name set, the stage requirements and the fixture identity map replaced in that process only, no file touched) over a synthetic receipt carrying exactly the twelve names of `IRQ_PACKAGE` and an `irq_output` equal to the pad derivation. It accepted the receipt, and it rejected the same receipt with a changed `irq_output` digest (message: irq output receipt malformed or not equal to the independent derivation).

frozen_validator_accepts_irq_names: true
frozen_validator_rejects_changed_irq_output: true
irq_counter_controls_per_line: 18
irq_scratch_starved_line: CONSUMER_IRQ_FAIL reason=starved margin=8 fields=19
irq_scratch_raw_flip_line: CONSUMER_IRQ_RESULT_FAIL reason=raw field=3 port=0 offset=3 observed=161 expected=160
irq_host: Darwin arm64

The 18 controls are the single-field changes of the 18 reported fields other than the partition word; each was rejected by the comparator with a message naming the field. The starved line comes from a temporary byte-patched copy of the product (the immediate of the display-interrupt acknowledgement constant, found by parsing the ELF text segment), the raw line from a one-byte palette flip of a temporary copy. The package flow is inert until the stage marker lands.

## Marker landing and installed evidence (plan 21-05, task 2)

The stage marker `fixtures/irq/admission.json` was written last by `tools/build_irq.py --admit` from the cached pinned producer archive (identified by its pinned digest only): one compile, product sha256 be23c3246b958c0780c377083d34b5c838eb78bbf9cf022d400c5c31c66cc896, 3728 bytes, equal to the committed `fixtures/irq/fixture.elf` and the probe product. It is committed together with the pin line 21g, the final CMake block and a fix of the synthetic receipt of `tests/surface_controls.py` (the receipt there now carries `irq_output` once 21g is landed). Offline: `--check`, `--prepare` and `--self-test` (60 cases) passed with `guest_producer_invocations` 0.

admit_product_sha256: be23c3246b958c0780c377083d34b5c838eb78bbf9cf022d400c5c31c66cc896
irq_receipt_irq_output: {"fields": 19, "bytes": 5836800, "fnv1a64": "015c5382976e4725", "rumble_fnv1a64": "1c7eb80bd0d93265"}
irq_receipt_evidence_irq_names: initial_irq irq_counter_control irq_cross_guest_equal irq_fixture_identity irq_native_inventory irq_offline_generation irq_output_identity irq_partition_replay irq_starved_isr_guarded irq_wrong_profile_refused irq_wrong_split_refused relocated_irq
irq_receipt_consumer_builds: 2
irq_receipt_irq_output_equals_pad_output: true
legacy_capability_cases: int_profile_caps passed (23 checks), int_legacy_sums passed (18 checks)

Each pass line of the installed consumer (nominal, fine and mixed, in the initial and the relocated build) carries the oracle counters vi 18, si 0, dec 0, spurious 0, frame 9, taken external 19 and taken decrementer 0; the inspector fields, set count and read count equal across partitions and builds; the byte-patched starved-ISR copy ended with the exact starved line, the wrong split and the raw flip with their exact lines, in both builds. The legacy capability sums (7, 1543, 7719, 7735 and 15927) are asserted by the passing int_api cases above and are unchanged.

Lanes (macOS arm64, `uname -sm` only; load is the one-minute average at start):

| Lane | Run | Exit | Wall | Load |
| --- | --- | --- | --- | --- |
| `python3 tools/check.py --build-dir build` | cold (first full pass after the CMake edit) | 0 | 72.0 s | 8.3 |
| `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | cold (first after the edit) | 0 | 72.6 s | 5.7 |
| `python3 tools/check.py --build-dir build` | warm | 0 | 30.2 s | 4.5 |
| `python3 tools/check.py --build-dir build` | final, after the build_irq.py fix | 0 | 70.1 s | 3.6 |
| `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | final | 0 | 68.6 s | 3.4 |

Two things found while landing, both fixed in the marker commit: the stale `build/package-proof.json` of the pre-21g lane was removed first (the lane deletes it itself at start, and the first attempt failed at `surface_controls` because its synthetic receipt lacked `irq_output`); and `tools/build_irq.py` accepted `--fixture-dir` but ignored it in the offline modes, so the planned tampered-copy control could not fail; the directory is now passed through, and a tampered product byte in a scratch copy ends with `IRQ_PROOF_FAIL: irq product digest`.

## Scope of the installed evidence (plan 21-05, task 3)

API-01, GUEST-01 and PKG-01 were marked complete on the receipt: `build/package-proof.json` lists both `initial_irq` and `relocated_irq`, `irq_output` equals the v0.6 pad output of the same run and `consumer_builds` is 2. The limits of that evidence are these. The SI interrupt delivery is not exercised by this guest: it never writes SICOMCSR and the oracle derives zero SI entries, so the SI count in every pass line is the literal zero; delivery semantics are carried by the hand-assembled controls and mutants of stages 21u and 21m. The counters in the pass lines are the installed consumer's own report (they prove it printed them, not that an outside observer saw each internal event). The two installed builds, initial and relocated, are the only consumer builds.
