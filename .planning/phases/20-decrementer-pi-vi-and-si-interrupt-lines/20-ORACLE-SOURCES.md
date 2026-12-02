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

## Per-fact table

| Fact | Value | Source count | Sources | Label |
|------|-------|--------------|---------|-------|
| Guest-level DEC write index rule | a guest must load a register first, so the mtspr is retired index 4 of `int_dec_main`; the DEC anchor is the time base before the writing instruction | 1 | D (time-base read rule, profile document) | project-defined, hardware-unverified |
| Zero-value deadline arithmetic | write 0 at index 4: time base 1 before the write, crossing at 1 + 0 + 1 = 2, first fetch at time base 2 is index 8 (fetch index n has time base floor(n / 4)) | 2 | A, B (the register changes from 0 to all ones one time-base tick after reaching zero; Table 6-17, 2.3.13) | architecture-fact (closed form), clock rule project-defined |
| Entry values of the tracer | SRR0 0x80003120 (instruction about to be fetched), SRR1 0x8000, MSR after 0, vector 0x80000900 | 2 | A, B | architecture-fact (entry and vector), vector base project-defined |
| Sign-bit write refusal | a write with bit 0 set (mask 0x80000000) is refused before any mutation | 0 | none | project-defined, hardware-unverified (already labeled by `--labels`) |
| DEC reset value | 0xFFFFFFFF | 0 | none (B says all zeros) | project-defined, hardware-unverified (already labeled by `--labels`) |
