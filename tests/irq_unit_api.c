/* Stage 21u: hand-assembled unit controls for the exception semantics of the homebrew-int-1 profile (requirement GUEST-02, first
 * half; D-06 of the Phase 21 context). Seventeen floors, one named case each, in contract order. Every guest is a few
 * hand-assembled oracle rows, run through gc_advance on the interrupt profile; the machine is driven only through the public
 * interface plus the private seams of the allocation-test library variant that this test links (src/test_int.h: the host test
 * line, the state hash and the snapshot, and the clock jump of the split scenarios is not used here).
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a colon and an id, one
 * tag per id. Each guest word row is a name string followed by a braced word list and is checked as a whole against the oracle's
 * assembler. Every expected vector, SRR0, SRR1, MSR, entry index, entry count, pending word, PI cause, retired count and final pc
 * below is an output of tools/irq_reference.py (the generated block carries one define per value, named after its id). No expected
 * value is read back from src/, from a run of a guest, or from another test. The oracle never runs the emulator and shares no code
 * with it. When a derived value and a literal disagree, find which one is wrong from the tables; do not edit either side to match
 * the other. The command lines
 *
 *     python3 -I tools/irq_reference.py --check tests/irq_unit_api.c
 *     python3 -I tools/irq_reference.py --self-test
 *
 * Every rule here is spec-derived or project-defined and hardware-unverified: this proves rule-following, not hardware accuracy.
 * The oracle cannot state a stop reason or a state hash; the wrong-profile floor takes the refused index, the retired count and
 * the pc from the oracle, and compares the machine before and after the refusal by registers and guest time (the state hash of a
 * profile without the interrupt capability is the documented constant 0, asserted as such).
 *
 * Hang guards: the late-enable and starved-ISR floors stop at an explicit retire budget through gc_advance (every call must end on
 * GC_BUDGET_EXHAUSTED) and assert the exact oracle entry count; nothing here depends on a wall-clock timeout.
 *
 * Call-boundary rule (inherited from the delivery rules): a call that ends exactly before a delivery leaves the pc at the
 * instruction preceding entry; entry happens at the first fetch of the next call. A line event is applied between calls at the
 * retired count the oracle names.
 */
#include "gamecubicle/gamecubicle.h"
#include "test_int.h"
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))

static unsigned checks;
static const char *active = "irq_unit";

/* Spec and profile constants (tagged). The first tagged literal of the file is the external vector. */
#define VEC_EXT UINT32_C(0x80000500) /* ref:vec_ext */
#define VEC_DEC UINT32_C(0x80000900) /* ref:vec_dec */
#define ENTRY UINT32_C(0x80003100) /* ref:pc_entry */
#define BIT_EXTERNAL UINT32_C(1) /* ref:int_pending_external */
#define BIT_DECREMENTER UINT32_C(2) /* ref:int_pending_decrementer */
#define BIT_DELIVERABLE UINT32_C(4) /* ref:int_pending_deliverable */

typedef struct { const char *name; uint32_t words[24]; size_t n; } row;
typedef struct { uint32_t at, level; } lev;
/* `tail_at` (0 for none) places four nop words at that address, for a guest whose handler returns to an address outside the main
 * row (the oracle row does not say what is there, only that the run keeps going). */
typedef struct { const row *main, *ext, *dec; const lev *lines; size_t nlines; uint32_t tail_at; } scn;

/* BEGIN generated from tools/irq_reference.py (rows, line events and expected values); never edit by hand */
#define K_DEC_RESET_VALUE UINT32_C(0xFFFFFFFF) /* ref:dec_reset_value */
#define K_ENTRY_TICKS UINT32_C(0x00000000) /* ref:entry_ticks */
#define K_INT_STATE_SIZE UINT32_C(0x00000038) /* ref:int_state_size */
#define K_MSR_EE UINT32_C(0x00008000) /* ref:msr_ee */
#define K_MSR_ENTRY_CLEAR UINT32_C(0x0004EF36) /* ref:msr_entry_clear */
#define K_MSR_RESET_VALUE UINT32_C(0x00000000) /* ref:msr_reset_value */
#define K_MSR_STORABLE_MASK UINT32_C(0x0000B936) /* ref:msr_storable_mask */
#define K_PI_BIT16 UINT32_C(0x00010000) /* ref:pi_bit16 */
#define K_PI_MASK_RESET UINT32_C(0x00000000) /* ref:pi_mask_reset */
#define K_RFI_RESTORE_MASK UINT32_C(0x0000FF73) /* ref:rfi_restore_mask */
#define K_SC_DEC_LATCH_D0_BEFORE UINT32_C(0x0000000C) /* ref:sc_dec_latch_d0_before */
#define K_SC_DEC_LATCH_D0_MSR UINT32_C(0x00000000) /* ref:sc_dec_latch_d0_msr */
#define K_SC_DEC_LATCH_D0_SRR0 UINT32_C(0x80003130) /* ref:sc_dec_latch_d0_srr0 */
#define K_SC_DEC_LATCH_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_dec_latch_d0_srr1 */
#define K_SC_DEC_LATCH_DEC UINT32_C(0x00000001) /* ref:sc_dec_latch_dec */
#define K_SC_DEC_LATCH_MSR UINT32_C(0x00008000) /* ref:sc_dec_latch_msr */
#define K_SC_DEC_LATCH_P0_DECTAKEN UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_dectaken */
#define K_SC_DEC_LATCH_P0_N UINT32_C(0x00000006) /* ref:sc_dec_latch_p0_n */
#define K_SC_DEC_LATCH_P0_PENDING UINT32_C(0x00000002) /* ref:sc_dec_latch_p0_pending */
#define K_SC_DEC_LATCH_P1_DECTAKEN UINT32_C(0x00000000) /* ref:sc_dec_latch_p1_dectaken */
#define K_SC_DEC_LATCH_P1_N UINT32_C(0x0000000C) /* ref:sc_dec_latch_p1_n */
#define K_SC_DEC_LATCH_P1_PENDING UINT32_C(0x00000006) /* ref:sc_dec_latch_p1_pending */
#define K_SC_DEC_LATCH_PC UINT32_C(0x80003138) /* ref:sc_dec_latch_pc */
#define K_SC_DEC_LATCH_RETIRED UINT32_C(0x00000010) /* ref:sc_dec_latch_retired */
#define K_SC_DEC_LATCH_SRR0 UINT32_C(0x80003130) /* ref:sc_dec_latch_srr0 */
#define K_SC_DEC_LATCH_SRR1 UINT32_C(0x00008000) /* ref:sc_dec_latch_srr1 */
#define K_SC_DEC_PRIO_GUEST_D0_BEFORE UINT32_C(0x00000008) /* ref:sc_dec_prio_guest_d0_before */
#define K_SC_DEC_PRIO_GUEST_D0_MSR UINT32_C(0x00000000) /* ref:sc_dec_prio_guest_d0_msr */
#define K_SC_DEC_PRIO_GUEST_D0_SRR0 UINT32_C(0x80003120) /* ref:sc_dec_prio_guest_d0_srr0 */
#define K_SC_DEC_PRIO_GUEST_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_dec_prio_guest_d0_srr1 */
#define K_SC_DEC_PRIO_GUEST_D0_VEC UINT32_C(0x80000500) /* ref:sc_dec_prio_guest_d0_vec */
#define K_SC_DEC_PRIO_GUEST_D1_BEFORE UINT32_C(0x0000000A) /* ref:sc_dec_prio_guest_d1_before */
#define K_SC_DEC_PRIO_GUEST_D1_MSR UINT32_C(0x00000000) /* ref:sc_dec_prio_guest_d1_msr */
#define K_SC_DEC_PRIO_GUEST_D1_SRR0 UINT32_C(0x80003120) /* ref:sc_dec_prio_guest_d1_srr0 */
#define K_SC_DEC_PRIO_GUEST_D1_SRR1 UINT32_C(0x00008000) /* ref:sc_dec_prio_guest_d1_srr1 */
#define K_SC_DEC_PRIO_GUEST_D1_VEC UINT32_C(0x80000500) /* ref:sc_dec_prio_guest_d1_vec */
#define K_SC_DEC_PRIO_GUEST_D2_BEFORE UINT32_C(0x0000000C) /* ref:sc_dec_prio_guest_d2_before */
#define K_SC_DEC_PRIO_GUEST_D2_MSR UINT32_C(0x00000000) /* ref:sc_dec_prio_guest_d2_msr */
#define K_SC_DEC_PRIO_GUEST_D2_SRR0 UINT32_C(0x80003120) /* ref:sc_dec_prio_guest_d2_srr0 */
#define K_SC_DEC_PRIO_GUEST_D2_SRR1 UINT32_C(0x00008000) /* ref:sc_dec_prio_guest_d2_srr1 */
#define K_SC_DEC_PRIO_GUEST_D2_VEC UINT32_C(0x80000900) /* ref:sc_dec_prio_guest_d2_vec */
#define K_SC_DEC_PRIO_GUEST_DEC UINT32_C(0x00000001) /* ref:sc_dec_prio_guest_dec */
#define K_SC_DEC_PRIO_GUEST_EXT UINT32_C(0x00000002) /* ref:sc_dec_prio_guest_ext */
#define K_SC_DEC_PRIO_GUEST_MSR UINT32_C(0x00008000) /* ref:sc_dec_prio_guest_msr */
#define K_SC_DEC_PRIO_GUEST_PC UINT32_C(0x80003128) /* ref:sc_dec_prio_guest_pc */
#define K_SC_DEC_PRIO_GUEST_RETIRED UINT32_C(0x00000010) /* ref:sc_dec_prio_guest_retired */
#define K_SC_DEC_TRACER_D0_BEFORE UINT32_C(0x00000008) /* ref:sc_dec_tracer_d0_before */
#define K_SC_DEC_TRACER_D0_MSR UINT32_C(0x00000000) /* ref:sc_dec_tracer_d0_msr */
#define K_SC_DEC_TRACER_D0_SRR0 UINT32_C(0x80003120) /* ref:sc_dec_tracer_d0_srr0 */
#define K_SC_DEC_TRACER_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_dec_tracer_d0_srr1 */
#define K_SC_DEC_TRACER_D0_VEC UINT32_C(0x80000900) /* ref:sc_dec_tracer_d0_vec */
#define K_SC_DEC_TRACER_DEC UINT32_C(0x00000001) /* ref:sc_dec_tracer_dec */
#define K_SC_DEC_TRACER_EXT UINT32_C(0x00000000) /* ref:sc_dec_tracer_ext */
#define K_SC_DEC_TRACER_MSR UINT32_C(0x00008000) /* ref:sc_dec_tracer_msr */
#define K_SC_DEC_TRACER_P0_DECTAKEN UINT32_C(0x00000001) /* ref:sc_dec_tracer_p0_dectaken */
#define K_SC_DEC_TRACER_P0_EXT UINT32_C(0x00000000) /* ref:sc_dec_tracer_p0_ext */
#define K_SC_DEC_TRACER_P0_MSR UINT32_C(0x00008000) /* ref:sc_dec_tracer_p0_msr */
#define K_SC_DEC_TRACER_P0_N UINT32_C(0x0000000B) /* ref:sc_dec_tracer_p0_n */
#define K_SC_DEC_TRACER_P0_PENDING UINT32_C(0x00000000) /* ref:sc_dec_tracer_p0_pending */
#define K_SC_DEC_TRACER_P0_SRR0 UINT32_C(0x80003120) /* ref:sc_dec_tracer_p0_srr0 */
#define K_SC_DEC_TRACER_PC UINT32_C(0x80003124) /* ref:sc_dec_tracer_pc */
#define K_SC_DEC_TRACER_SRR0 UINT32_C(0x80003120) /* ref:sc_dec_tracer_srr0 */
#define K_SC_DEC_TRACER_SRR1 UINT32_C(0x00008000) /* ref:sc_dec_tracer_srr1 */
#define K_SC_EE_CLEAR_DELIVERIES UINT32_C(0x00000000) /* ref:sc_ee_clear_deliveries */
#define K_SC_EE_CLEAR_EXT UINT32_C(0x00000000) /* ref:sc_ee_clear_ext */
#define K_SC_EE_CLEAR_MSR UINT32_C(0x00000000) /* ref:sc_ee_clear_msr */
#define K_SC_EE_CLEAR_PC UINT32_C(0x80003120) /* ref:sc_ee_clear_pc */
#define K_SC_EE_CLEAR_RETIRED UINT32_C(0x00000008) /* ref:sc_ee_clear_retired */
#define K_SC_EE_CLEAR_SRR0 UINT32_C(0x00000000) /* ref:sc_ee_clear_srr0 */
#define K_SC_EE_CLEAR_SRR1 UINT32_C(0x00000000) /* ref:sc_ee_clear_srr1 */
#define K_SC_EE_GATE_D0_BEFORE UINT32_C(0x00000004) /* ref:sc_ee_gate_d0_before */
#define K_SC_EE_GATE_D0_MSR UINT32_C(0x00000000) /* ref:sc_ee_gate_d0_msr */
#define K_SC_EE_GATE_D0_SRR0 UINT32_C(0x80003110) /* ref:sc_ee_gate_d0_srr0 */
#define K_SC_EE_GATE_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_ee_gate_d0_srr1 */
#define K_SC_EE_GATE_D0_VEC UINT32_C(0x80000500) /* ref:sc_ee_gate_d0_vec */
#define K_SC_EE_GATE_EXT UINT32_C(0x00000001) /* ref:sc_ee_gate_ext */
#define K_SC_EE_GATE_MSR UINT32_C(0x00000000) /* ref:sc_ee_gate_msr */
#define K_SC_EE_GATE_PC UINT32_C(0x80000508) /* ref:sc_ee_gate_pc */
#define K_SC_EE_GATE_RETIRED UINT32_C(0x00000006) /* ref:sc_ee_gate_retired */
#define K_SC_EE_GATE_SRR0 UINT32_C(0x80003110) /* ref:sc_ee_gate_srr0 */
#define K_SC_EE_GATE_SRR1 UINT32_C(0x00008000) /* ref:sc_ee_gate_srr1 */
#define K_SC_EMASK_ALL_D0_BEFORE UINT32_C(0x00000003) /* ref:sc_emask_all_d0_before */
#define K_SC_EMASK_ALL_D0_MSR UINT32_C(0x00001000) /* ref:sc_emask_all_d0_msr */
#define K_SC_EMASK_ALL_D0_SRR0 UINT32_C(0x8000310C) /* ref:sc_emask_all_d0_srr0 */
#define K_SC_EMASK_ALL_D0_SRR1 UINT32_C(0x0000B936) /* ref:sc_emask_all_d0_srr1 */
#define K_SC_EMASK_ALL_EXT UINT32_C(0x00000001) /* ref:sc_emask_all_ext */
#define K_SC_LATE_ENABLE_STORM_D0_BEFORE UINT32_C(0x00000069) /* ref:sc_late_enable_storm_d0_before */
#define K_SC_LATE_ENABLE_STORM_D0_SRR0 UINT32_C(0x80003118) /* ref:sc_late_enable_storm_d0_srr0 */
#define K_SC_LATE_ENABLE_STORM_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_late_enable_storm_d0_srr1 */
#define K_SC_LATE_ENABLE_STORM_DELIVERIES UINT32_C(0x0000005F) /* ref:sc_late_enable_storm_deliveries */
#define K_SC_LATE_ENABLE_STORM_MSR UINT32_C(0x00008000) /* ref:sc_late_enable_storm_msr */
#define K_SC_LATE_ENABLE_STORM_PC UINT32_C(0x80003118) /* ref:sc_late_enable_storm_pc */
#define K_SC_LATE_ENABLE_STORM_RETIRED UINT32_C(0x000000C8) /* ref:sc_late_enable_storm_retired */
#define K_SC_LATE_ENABLE_STORM_SRR0 UINT32_C(0x80003118) /* ref:sc_late_enable_storm_srr0 */
#define K_SC_LATE_ENABLE_STORM_SRR1 UINT32_C(0x00008000) /* ref:sc_late_enable_storm_srr1 */
#define K_SC_LINES_IDLE_EXT UINT32_C(0x00000000) /* ref:sc_lines_idle_ext */
#define K_SC_LINES_IDLE_P0_PENDING UINT32_C(0x00000000) /* ref:sc_lines_idle_p0_pending */
#define K_SC_LINES_IDLE_RETIRED UINT32_C(0x00000040) /* ref:sc_lines_idle_retired */
#define K_SC_LINES_MASK_ZERO_DELIVERIES UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_deliveries */
#define K_SC_LINES_MASK_ZERO_EXT UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_ext */
#define K_SC_LINES_MASK_ZERO_MSR UINT32_C(0x00008000) /* ref:sc_lines_mask_zero_msr */
#define K_SC_LINES_MASK_ZERO_P0_INTMR UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_p0_intmr */
#define K_SC_LINES_MASK_ZERO_P0_INTSR UINT32_C(0x00010100) /* ref:sc_lines_mask_zero_p0_intsr */
#define K_SC_LINES_MASK_ZERO_P0_MSR UINT32_C(0x00008000) /* ref:sc_lines_mask_zero_p0_msr */
#define K_SC_LINES_MASK_ZERO_P0_N UINT32_C(0x0000284C) /* ref:sc_lines_mask_zero_p0_n */
#define K_SC_LINES_MASK_ZERO_P0_PENDING UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_p0_pending */
#define K_SC_LINES_MASK_ZERO_PC UINT32_C(0x80003128) /* ref:sc_lines_mask_zero_pc */
#define K_SC_LINES_MASK_ZERO_RETIRED UINT32_C(0x0000284C) /* ref:sc_lines_mask_zero_retired */
#define K_SC_LINES_MASK_ZERO_SRR0 UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_srr0 */
#define K_SC_LINES_MASK_ZERO_SRR1 UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_srr1 */
#define K_SC_LINES_OR_D0_BEFORE UINT32_C(0x00002838) /* ref:sc_lines_or_d0_before */
#define K_SC_LINES_OR_D0_MSR UINT32_C(0x00000000) /* ref:sc_lines_or_d0_msr */
#define K_SC_LINES_OR_D0_SRR0 UINT32_C(0x80003134) /* ref:sc_lines_or_d0_srr0 */
#define K_SC_LINES_OR_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_lines_or_d0_srr1 */
#define K_SC_LINES_OR_EXT UINT32_C(0x00000001) /* ref:sc_lines_or_ext */
#define K_SC_LINES_OR_MSR UINT32_C(0x00008000) /* ref:sc_lines_or_msr */
#define K_SC_LINES_OR_P1_EXT UINT32_C(0x00000001) /* ref:sc_lines_or_p1_ext */
#define K_SC_LINES_OR_P1_INTSR UINT32_C(0x00010100) /* ref:sc_lines_or_p1_intsr */
#define K_SC_LINES_OR_P1_MSR UINT32_C(0x00000000) /* ref:sc_lines_or_p1_msr */
#define K_SC_LINES_OR_P1_N UINT32_C(0x00003FAD) /* ref:sc_lines_or_p1_n */
#define K_SC_LINES_OR_P1_PENDING UINT32_C(0x00000001) /* ref:sc_lines_or_p1_pending */
#define K_SC_LINES_OR_P2_EXT UINT32_C(0x00000001) /* ref:sc_lines_or_p2_ext */
#define K_SC_LINES_OR_P2_INTSR UINT32_C(0x00010000) /* ref:sc_lines_or_p2_intsr */
#define K_SC_LINES_OR_P2_MSR UINT32_C(0x00000000) /* ref:sc_lines_or_p2_msr */
#define K_SC_LINES_OR_P2_N UINT32_C(0x00003FAE) /* ref:sc_lines_or_p2_n */
#define K_SC_LINES_OR_P2_PENDING UINT32_C(0x00000000) /* ref:sc_lines_or_p2_pending */
#define K_SC_LINES_OR_PC UINT32_C(0x80003134) /* ref:sc_lines_or_pc */
#define K_SC_LINES_OR_RETIRED UINT32_C(0x00003FB4) /* ref:sc_lines_or_retired */
#define K_SC_LINES_OR_SRR0 UINT32_C(0x80003134) /* ref:sc_lines_or_srr0 */
#define K_SC_LINES_OR_SRR1 UINT32_C(0x00008000) /* ref:sc_lines_or_srr1 */
#define K_SC_LINES_REENTRY_ACK_EXT UINT32_C(0x00000001) /* ref:sc_lines_reentry_ack_ext */
#define K_SC_LINES_REENTRY_ACK_RETIRED UINT32_C(0x00002842) /* ref:sc_lines_reentry_ack_retired */
#define K_SC_LINES_REENTRY_NOACK_D0_BEFORE UINT32_C(0x00002838) /* ref:sc_lines_reentry_noack_d0_before */
#define K_SC_LINES_REENTRY_NOACK_D0_MSR UINT32_C(0x00000000) /* ref:sc_lines_reentry_noack_d0_msr */
#define K_SC_LINES_REENTRY_NOACK_D0_SRR0 UINT32_C(0x80003128) /* ref:sc_lines_reentry_noack_d0_srr0 */
#define K_SC_LINES_REENTRY_NOACK_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_lines_reentry_noack_d0_srr1 */
#define K_SC_LINES_REENTRY_NOACK_D1_BEFORE UINT32_C(0x0000283B) /* ref:sc_lines_reentry_noack_d1_before */
#define K_SC_LINES_REENTRY_NOACK_D1_SRR0 UINT32_C(0x80003128) /* ref:sc_lines_reentry_noack_d1_srr0 */
#define K_SC_LINES_REENTRY_NOACK_EXT UINT32_C(0x0000000A) /* ref:sc_lines_reentry_noack_ext */
#define K_SC_LINES_REENTRY_NOACK_RETIRED UINT32_C(0x00002856) /* ref:sc_lines_reentry_noack_retired */
#define K_SC_REENTRY3_D0_BEFORE UINT32_C(0x00000003) /* ref:sc_reentry3_d0_before */
#define K_SC_REENTRY3_D0_SRR0 UINT32_C(0x8000310C) /* ref:sc_reentry3_d0_srr0 */
#define K_SC_REENTRY3_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_reentry3_d0_srr1 */
#define K_SC_REENTRY3_D1_BEFORE UINT32_C(0x00000004) /* ref:sc_reentry3_d1_before */
#define K_SC_REENTRY3_D1_SRR0 UINT32_C(0x8000310C) /* ref:sc_reentry3_d1_srr0 */
#define K_SC_REENTRY3_D1_SRR1 UINT32_C(0x00008000) /* ref:sc_reentry3_d1_srr1 */
#define K_SC_REENTRY3_EXT UINT32_C(0x00000004) /* ref:sc_reentry3_ext */
#define K_SC_REENTRY3_MSR UINT32_C(0x00008000) /* ref:sc_reentry3_msr */
#define K_SC_REENTRY3_PC UINT32_C(0x8000310C) /* ref:sc_reentry3_pc */
#define K_SC_REENTRY3_RETIRED UINT32_C(0x00000007) /* ref:sc_reentry3_retired */
#define K_SC_REENTRY3_SRR0 UINT32_C(0x8000310C) /* ref:sc_reentry3_srr0 */
#define K_SC_REENTRY3_SRR1 UINT32_C(0x00008000) /* ref:sc_reentry3_srr1 */
#define K_SC_RFI_ALIGN_D0_BEFORE UINT32_C(0x00000003) /* ref:sc_rfi_align_d0_before */
#define K_SC_RFI_ALIGN_D0_MSR UINT32_C(0x00000000) /* ref:sc_rfi_align_d0_msr */
#define K_SC_RFI_ALIGN_D0_SRR0 UINT32_C(0x8000310C) /* ref:sc_rfi_align_d0_srr0 */
#define K_SC_RFI_ALIGN_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_rfi_align_d0_srr1 */
#define K_SC_RFI_ALIGN_MSR UINT32_C(0x00008000) /* ref:sc_rfi_align_msr */
#define K_SC_RFI_ALIGN_PC UINT32_C(0x80003148) /* ref:sc_rfi_align_pc */
#define K_SC_RFI_ALIGN_RETIRED UINT32_C(0x00000009) /* ref:sc_rfi_align_retired */
#define K_SC_RFI_ALIGN_SRR0 UINT32_C(0x80003143) /* ref:sc_rfi_align_srr0 */
#define K_SC_SPLIT_BOUNDARY_EXT UINT32_C(0x00000019) /* ref:sc_split_boundary_ext */
#define K_SC_SPLIT_BOUNDARY_MSR UINT32_C(0x00008000) /* ref:sc_split_boundary_msr */
#define K_SC_SPLIT_BOUNDARY_PC UINT32_C(0x8000310C) /* ref:sc_split_boundary_pc */
#define K_SC_SPLIT_BOUNDARY_RETIRED UINT32_C(0x00001428) /* ref:sc_split_boundary_retired */
#define K_SC_SPLIT_BOUNDARY_SRR0 UINT32_C(0x8000310C) /* ref:sc_split_boundary_srr0 */
#define K_SC_SRR0_BDNZ_D0_BEFORE UINT32_C(0x00000006) /* ref:sc_srr0_bdnz_d0_before */
#define K_SC_SRR0_BDNZ_D0_MSR UINT32_C(0x00000000) /* ref:sc_srr0_bdnz_d0_msr */
#define K_SC_SRR0_BDNZ_D0_SRR0 UINT32_C(0x80003140) /* ref:sc_srr0_bdnz_d0_srr0 */
#define K_SC_SRR0_BDNZ_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_srr0_bdnz_d0_srr1 */
#define K_SC_SRR0_BLR_D0_BEFORE UINT32_C(0x00000007) /* ref:sc_srr0_blr_d0_before */
#define K_SC_SRR0_BLR_D0_MSR UINT32_C(0x00000000) /* ref:sc_srr0_blr_d0_msr */
#define K_SC_SRR0_BLR_D0_SRR0 UINT32_C(0x80003140) /* ref:sc_srr0_blr_d0_srr0 */
#define K_SC_SRR0_BLR_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_srr0_blr_d0_srr1 */
#define K_SC_SRR0_B_D0_BEFORE UINT32_C(0x00000004) /* ref:sc_srr0_b_d0_before */
#define K_SC_SRR0_B_D0_MSR UINT32_C(0x00000000) /* ref:sc_srr0_b_d0_msr */
#define K_SC_SRR0_B_D0_SRR0 UINT32_C(0x80003140) /* ref:sc_srr0_b_d0_srr0 */
#define K_SC_SRR0_B_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_srr0_b_d0_srr1 */
#define K_SC_STARVED_ISR_EXT UINT32_C(0x000001F4) /* ref:sc_starved_isr_ext */
#define K_SC_STARVED_ISR_MSR UINT32_C(0x00008000) /* ref:sc_starved_isr_msr */
#define K_SC_STARVED_ISR_P0_PENDING UINT32_C(0x00000005) /* ref:sc_starved_isr_p0_pending */
#define K_SC_STARVED_ISR_PC UINT32_C(0x80003128) /* ref:sc_starved_isr_pc */
#define K_SC_STARVED_ISR_RETIRED UINT32_C(0x00002E14) /* ref:sc_starved_isr_retired */
#define K_SC_STARVED_ISR_SRR0 UINT32_C(0x80003128) /* ref:sc_starved_isr_srr0 */
#define K_SC_STARVED_ISR_SRR1 UINT32_C(0x00008000) /* ref:sc_starved_isr_srr1 */
#define K_SC_STORM3_EXT UINT32_C(0x0000003D) /* ref:sc_storm3_ext */
#define K_SC_STORM3_RETIRED UINT32_C(0x00000040) /* ref:sc_storm3_retired */
#define K_SC_TRACER_D0_BEFORE UINT32_C(0x00000003) /* ref:sc_tracer_d0_before */
#define K_SC_TRACER_D0_MSR UINT32_C(0x00000000) /* ref:sc_tracer_d0_msr */
#define K_SC_TRACER_D0_SRR0 UINT32_C(0x8000310C) /* ref:sc_tracer_d0_srr0 */
#define K_SC_TRACER_D0_SRR1 UINT32_C(0x00008000) /* ref:sc_tracer_d0_srr1 */
#define K_SC_TRACER_EXT UINT32_C(0x00000001) /* ref:sc_tracer_ext */
#define K_SC_TRACER_MSR UINT32_C(0x00008000) /* ref:sc_tracer_msr */
#define K_SC_TRACER_PC UINT32_C(0x80003110) /* ref:sc_tracer_pc */
#define K_SC_TRACER_RETIRED UINT32_C(0x00000006) /* ref:sc_tracer_retired */
#define K_SC_TRACER_SRR0 UINT32_C(0x8000310C) /* ref:sc_tracer_srr0 */
#define K_SC_TRACER_SRR1 UINT32_C(0x00008000) /* ref:sc_tracer_srr1 */
#define K_SC_WRONG_PROFILE_DELIVERIES UINT32_C(0x00000000) /* ref:sc_wrong_profile_deliveries */
#define K_SC_WRONG_PROFILE_MSR UINT32_C(0x00000000) /* ref:sc_wrong_profile_msr */
#define K_SC_WRONG_PROFILE_PC UINT32_C(0x80003108) /* ref:sc_wrong_profile_pc */
#define K_SC_WRONG_PROFILE_REFUSED UINT32_C(0x00000001) /* ref:sc_wrong_profile_refused */
#define K_SC_WRONG_PROFILE_REFUSED_AT UINT32_C(0x00000002) /* ref:sc_wrong_profile_refused_at */
#define K_SC_WRONG_PROFILE_RETIRED UINT32_C(0x00000002) /* ref:sc_wrong_profile_retired */
#define K_SPLIT_DROP UINT32_C(0x00001420) /* ref:split_drop */
#define K_SPLIT_RAISE UINT32_C(0x000013EE) /* ref:split_raise */
#define K_SRR1_ENTRY_MASK UINT32_C(0x87C0FFFF) /* ref:srr1_entry_mask */
#define K_TICKS_PER_RETIRED UINT32_C(0x00000003) /* ref:ticks_per_retired */
#define K_VEC_BASE UINT32_C(0x80000000) /* ref:vec_base */
#define K_VEC_OFF_DEC UINT32_C(0x00000900) /* ref:vec_off_dec */
#define K_VEC_OFF_EXT UINT32_C(0x00000500) /* ref:vec_off_ext */
#define K_W_MTMSR_R3 UINT32_C(0x7C600124) /* ref:w_mtmsr_r3 */
#define K_W_NOP UINT32_C(0x60000000) /* ref:w_nop */
#define K_W_ORI_R3_R3_I0 UINT32_C(0x60630000) /* ref:w_ori_r3_r3_i0 */
static const row R_INT_DEC_HANDLER = {"int_dec_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 2};
static const row R_INT_DEC_LATCH_MAIN = {"int_dec_latch_main", {UINT32_C(0x3C600000), UINT32_C(0x60630000), UINT32_C(0x7C7603A6), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x3C607FFF), UINT32_C(0x6063FFFF), UINT32_C(0x7C7603A6), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 16};
static const row R_INT_DEC_MAIN = {"int_dec_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38600000), UINT32_C(0x7C7603A6), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 11};
static const row R_INT_DLV_EE_CLEAR = {"int_dlv_ee_clear", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38600000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 8};
static const row R_INT_DLV_EE_GATE = {"int_dlv_ee_gate", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x60000000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 6};
static const row R_INT_DLV_HANDLER_NOPS = {"int_dlv_handler_nops", {UINT32_C(0x60000000), UINT32_C(0x60000000)}, 2};
static const row R_INT_DLV_HANDLER_RFI = {"int_dlv_handler_rfi", {UINT32_C(0x4C000064)}, 1};
static const row R_INT_DLV_MAIN_EE = {"int_dlv_main_ee", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 6};
static const row R_INT_DLV_SRR0_B = {"int_dlv_srr0_b", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000034)}, 4};
static const row R_INT_DLV_SRR0_BDNZ = {"int_dlv_srr0_bdnz", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38800002), UINT32_C(0x7C8903A6), UINT32_C(0x4200002C)}, 6};
static const row R_INT_DLV_SRR0_BLR = {"int_dlv_srr0_blr", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x3C808000), UINT32_C(0x60843140), UINT32_C(0x7C8803A6), UINT32_C(0x4E800020)}, 7};
static const row R_INT_LINES_HANDLER_NOACK = {"int_lines_handler_noack", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 3};
static const row R_INT_LINES_HANDLER_VI_ACK = {"int_lines_handler_vi_ack", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0x4C000064)}, 5};
static const row R_INT_LINES_MASKZERO_MAIN = {"int_lines_maskzero_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600000), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_INT_LINES_OR_HANDLER = {"int_lines_or_handler", {UINT32_C(0x81073000), UINT32_C(0x38801770), UINT32_C(0x7C8903A6), UINT32_C(0x42000000), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0xB1272034), UINT32_C(0x4C000064)}, 8};
static const row R_INT_LINES_OR_MAIN = {"int_lines_or_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x388001AE), UINT32_C(0xB0872036), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0xB0872034), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 14};
static const row R_INT_LINES_REENTRY_MAIN = {"int_lines_reentry_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_INT_SPLIT_MAIN = {"int_split_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 4};
static const row R_INT_TRACER_HANDLER = {"int_tracer_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 2};
static const row R_INT_TRACER_MAIN = {"int_tracer_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 8};
static const row R_IRQ_GUEST_STARVED_HANDLER = {"irq_guest_starved_handler", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 3};
static const row R_IRQ_GUEST_STARVED_MAIN = {"irq_guest_starved_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_IRQ_GUEST_WRONG_PROFILE_MAIN = {"irq_guest_wrong_profile_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 6};
static const row R_IRQ_UNIT_LATE_ENABLE_MAIN = {"irq_unit_late_enable_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x38800064), UINT32_C(0x7C8903A6), UINT32_C(0x42000000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 8};
static const row R_IRQ_UNIT_RFI_ALIGN_HANDLER = {"irq_unit_rfi_align_handler", {UINT32_C(0x3C808000), UINT32_C(0x60843143), UINT32_C(0x7C9A03A6), UINT32_C(0x4C000064)}, 4};
static const lev L_DEC_PRIO_GUEST[] = {{8, 1}, {9, 0}, {10, 1}, {11, 0}};
static const lev L_EE_CLEAR[] = {{6, 1}};
static const lev L_EE_GATE[] = {{0, 1}};
static const lev L_EMASK_ALL[] = {{3, 1}};
static const lev L_LATE_ENABLE_STORM[] = {{0, 1}};
static const lev L_REENTRY3[] = {{0, 1}};
static const lev L_RFI_ALIGN[] = {{3, 1}, {4, 0}};
static const lev L_SRR0_B[] = {{4, 1}};
static const lev L_SRR0_BDNZ[] = {{6, 1}};
static const lev L_SRR0_BLR[] = {{7, 1}};
static const lev L_STORM3[] = {{0, 1}};
static const lev L_TRACER[] = {{3, 1}, {4, 0}};
/* END generated */

static const lev LS_SPLIT_BOUNDARY[] = {{K_SPLIT_RAISE, 1}, {K_SPLIT_DROP, 0}};
static const lev LS_NONE[] = {{UINT32_MAX, 0}}; /* a device scenario drives no host line; the event is never reached */

#define S(id, mainrow, extrow, decrow, linearray) \
    static const scn S_##id = {&(mainrow), (extrow), (decrow), (linearray), COUNT(linearray), 0}
S(EE_CLEAR, R_INT_DLV_EE_CLEAR, &R_INT_DLV_HANDLER_NOPS, NULL, L_EE_CLEAR);
S(EE_GATE, R_INT_DLV_EE_GATE, &R_INT_DLV_HANDLER_NOPS, NULL, L_EE_GATE);
S(SRR0_B, R_INT_DLV_SRR0_B, &R_INT_DLV_HANDLER_NOPS, NULL, L_SRR0_B);
S(SRR0_BDNZ, R_INT_DLV_SRR0_BDNZ, &R_INT_DLV_HANDLER_NOPS, NULL, L_SRR0_BDNZ);
S(SRR0_BLR, R_INT_DLV_SRR0_BLR, &R_INT_DLV_HANDLER_NOPS, NULL, L_SRR0_BLR);
S(TRACER, R_INT_TRACER_MAIN, &R_INT_TRACER_HANDLER, NULL, L_TRACER);
S(REENTRY3, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_RFI, NULL, L_REENTRY3);
S(STORM3, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_RFI, NULL, L_STORM3);
S(NOACK, R_INT_LINES_REENTRY_MAIN, &R_INT_LINES_HANDLER_NOACK, NULL, LS_NONE);
S(ACK, R_INT_LINES_REENTRY_MAIN, &R_INT_LINES_HANDLER_VI_ACK, NULL, LS_NONE);
S(OR, R_INT_LINES_OR_MAIN, &R_INT_LINES_OR_HANDLER, NULL, LS_NONE);
S(DEC_TRACER, R_INT_DEC_MAIN, NULL, &R_INT_DEC_HANDLER, LS_NONE);
S(DEC_LATCH, R_INT_DEC_LATCH_MAIN, NULL, &R_INT_DEC_HANDLER, LS_NONE);
S(DEC_PRIO, R_INT_DEC_MAIN, &R_INT_DEC_HANDLER, &R_INT_DEC_HANDLER, L_DEC_PRIO_GUEST);
S(MASK_ZERO, R_INT_LINES_MASKZERO_MAIN, NULL, NULL, LS_NONE);
S(IDLE, R_INT_SPLIT_MAIN, NULL, NULL, LS_NONE);
S(SPLIT, R_INT_SPLIT_MAIN, &R_INT_TRACER_HANDLER, NULL, LS_SPLIT_BOUNDARY);
S(LATE, R_IRQ_UNIT_LATE_ENABLE_MAIN, &R_INT_DLV_HANDLER_RFI, NULL, L_LATE_ENABLE_STORM);
S(STARVED, R_IRQ_GUEST_STARVED_MAIN, &R_IRQ_GUEST_STARVED_HANDLER, NULL, LS_NONE);

/* The aligned return address of the rfi alignment floor: the stored SRR0 with its two low bits cleared. */
static const scn S_RFI_ALIGN = {&R_INT_DLV_MAIN_EE, &R_IRQ_UNIT_RFI_ALIGN_HANDLER, NULL, L_RFI_ALIGN, COUNT(L_RFI_ALIGN),
                                K_SC_RFI_ALIGN_SRR0 & ~UINT32_C(3)};

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

#define IMAGE_BYTES 2048u
/* DOL image: header (256 bytes), a text section at ENTRY of the main words, then optional sections at the external and
 * decrementer vectors. Returns the image size. */
static size_t dol_image(const uint32_t *mn, size_t nmain, const uint32_t *ext, size_t next, const uint32_t *dec, size_t ndec,
                        uint32_t tail_at, uint8_t *bytes) {
    size_t off = 256;
    memset(bytes, 0, IMAGE_BYTES);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)nmain * 4);
    for (size_t i = 0; i < nmain; ++i) put(bytes + off + 4 * i, mn[i]);
    off += nmain * 4;
    if (next) {
        put(bytes + 0x04, (uint32_t)off); put(bytes + 0x4c, VEC_EXT); put(bytes + 0x94, (uint32_t)next * 4);
        for (size_t i = 0; i < next; ++i) put(bytes + off + 4 * i, ext[i]);
        off += next * 4;
    }
    if (ndec) {
        put(bytes + 0x08, (uint32_t)off); put(bytes + 0x50, VEC_DEC); put(bytes + 0x98, (uint32_t)ndec * 4);
        for (size_t i = 0; i < ndec; ++i) put(bytes + off + 4 * i, dec[i]);
        off += ndec * 4;
    }
    if (tail_at) {
        put(bytes + 0x0c, (uint32_t)off); put(bytes + 0x54, tail_at); put(bytes + 0x9c, 16);
        for (size_t i = 0; i < 4; ++i) put(bytes + off + 4 * i, K_W_NOP);
        off += 16;
    }
    put(bytes + 0xe0, ENTRY);
    return off;
}

static int build_row(const row *mn, const row *ext, const row *dec, uint32_t tail_at, gc_profile_id profile, gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    const size_t ne = ext ? ext->n : 0u, nd = dec ? dec->n : 0u;
    CHECK(mn->n && mn->n + ne + nd + (tail_at ? 4u : 0u) <= (IMAGE_BYTES - 256u) / 4u);
    if (profile == GC_PROFILE_SYNTHETIC) {
        uint8_t small[256] = {0};
        CHECK(mn->n <= 64);
        for (size_t i = 0; i < mn->n; ++i) put(small + 4 * i, mn->words[i]);
        CHECK(gc_create(small, mn->n * 4, out) == GC_OK);
        return 0;
    }
    {
        const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
        const size_t size = dol_image(mn->words, mn->n, ext ? ext->words : NULL, ne, dec ? dec->words : NULL, nd, tail_at, bytes);
        CHECK(gc_create_homebrew_ex(&options, bytes, size, out) == GC_OK);
    }
    return 0;
}

/* The machine and where it stands: the retired count and the oracle's line events of the scenario. */
typedef struct { gc_machine *m; const scn *s; uint32_t pos; } drv;

static int advance_exact(gc_machine *m, uint32_t n) {
    gc_progress pr;
    const gc_status status = gc_advance(m, n, &pr);
    if (status != GC_OK || pr.retired != n || pr.stop != GC_BUDGET_EXHAUSTED)
        fprintf(stderr, "advance %u: status %d retired %u stop %d pc %08X word %08X\n", (unsigned)n, (int)status,
                (unsigned)pr.retired, (int)pr.stop, (unsigned)pr.pc, (unsigned)pr.instruction);
    CHECK(status == GC_OK && pr.retired == n && pr.stop == GC_BUDGET_EXHAUSTED);
    return 0;
}

/* Line events of the oracle apply between calls, when the run stands on their retired count. */
static int apply_lines(drv *d) {
    for (size_t i = 0; i < d->s->nlines; ++i)
        if (d->s->lines[i].at == d->pos) CHECK(gc_test_int_set_line(d->m, d->s->lines[i].level) == 1);
    return 0;
}

static int open_scn(drv *d, const scn *s) {
    memset(d, 0, sizeof(*d));
    d->s = s;
    CHECK(build_row(s->main, s->ext, s->dec, s->tail_at, GC_PROFILE_HOMEBREW_INT, &d->m) == 0);
    return apply_lines(d);
}

/* Run to the retired count `target` in calls of at most `cap`; a call never spans a line event. */
static int drive(drv *d, uint32_t target, uint32_t cap) {
    if (cap > GC_MAX_BUDGET) cap = GC_MAX_BUDGET;
    while (d->pos < target) {
        uint32_t next = target;
        for (size_t i = 0; i < d->s->nlines; ++i)
            if (d->s->lines[i].at > d->pos && d->s->lines[i].at < next) next = d->s->lines[i].at;
        if (next - d->pos > cap) next = d->pos + cap;
        if (advance_exact(d->m, next - d->pos)) return 1;
        d->pos = next;
        if (apply_lines(d)) return 1;
    }
    return 0;
}

static void close_scn(drv *d) { gc_destroy(d->m); d->m = NULL; }

static int read_is(const gc_machine *m, gc_interrupt_state *s) {
    memset(s, 0xA5, sizeof(*s));
    s->struct_size = (uint32_t)sizeof(*s);
    CHECK(gc_read_interrupt_state(m, s) == GC_OK);
    return 0;
}

/* The inspector's pending word is the delivery rule on the cause, the mask and the test line, and EE (never a stored line). */
static int invariants(const gc_machine *m, const gc_interrupt_state *s) {
    uint32_t snap[16];
    CHECK(gc_test_int_snapshot(m, snap) == 1);
    {
        const int ext = snap[3] != 0 || (s->pi_intsr & s->pi_intmr) != 0;
        const int source = (s->pending & (BIT_EXTERNAL | BIT_DECREMENTER)) != 0;
        CHECK(((s->pending & BIT_EXTERNAL) != 0) == ext);
        CHECK(((s->pending & BIT_DELIVERABLE) != 0) == (((s->msr & K_MSR_EE) != 0) && source));
    }
    return 0;
}

/* Everything observable at one point: registers, the public inspector, the private hash, guest ticks and time base. */
typedef struct { gc_registers regs; gc_interrupt_state is; uint64_t hash, ticks, timebase; } state;

static int capture(gc_machine *m, state *s) {
    gc_guest_time t;
    memset(s, 0, sizeof(*s));
    CHECK(gc_read_registers(m, &s->regs) == GC_OK);
    CHECK(read_is(m, &s->is) == 0);
    s->hash = gc_test_int_state_hash(m);
    memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
    CHECK(gc_read_guest_time(m, &t) == GC_OK);
    s->ticks = t.ticks; s->timebase = t.timebase;
    return 0;
}

static int same_state(const state *a, const state *b) {
    return memcmp(&a->regs, &b->regs, sizeof(a->regs)) == 0 && memcmp(&a->is, &b->is, sizeof(a->is)) == 0 &&
           a->hash == b->hash && a->ticks == b->ticks && a->timebase == b->timebase;
}

/* One delivery against the oracle. Just before the oracle's fetch point nothing has entered (the counters are as before and,
 * with the source present and EE set, the inspector shows the entry as deliverable); one retired instruction later the entry is
 * taken, the counter of the vector's source has risen by one, SRR0 and SRR1 are the oracle's, and when the first handler
 * instruction is a plain one (it leaves the MSR and the pc alone) the pc is the vector plus four and the MSR after entry is the
 * oracle's. `ext_after` and `dec_after` are the counters after this entry. */
static int entry_at(drv *d, uint32_t before, uint32_t vec, uint32_t srr0, uint32_t srr1, uint32_t msr, int plain,
                    uint64_t ext_after, uint64_t dec_after) {
    gc_interrupt_state is;
    gc_registers regs;
    const int is_dec = vec == VEC_DEC;
    CHECK(vec == VEC_EXT || vec == VEC_DEC);
    CHECK(drive(d, before, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d->m, &is) == 0 && invariants(d->m, &is) == 0);
    CHECK(is.taken_external == ext_after - (is_dec ? 0u : 1u) && is.taken_decrementer == dec_after - (is_dec ? 1u : 0u));
    CHECK((is.pending & BIT_DELIVERABLE) != 0);
    CHECK(drive(d, before + 1u, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d->m, &is) == 0 && invariants(d->m, &is) == 0);
    CHECK(is.taken_external == ext_after && is.taken_decrementer == dec_after);
    CHECK(is.srr0 == srr0 && is.srr1 == srr1);
    if (plain) {
        CHECK(is.msr == msr);
        CHECK(gc_read_registers(d->m, &regs) == GC_OK && regs.pc == vec + 4u);
    }
    return 0;
}

/* The end of a run: pc, MSR, SRR0, SRR1 and the two counters against the oracle's outputs. */
static int expect_end(drv *d, uint32_t pc, uint32_t msr, uint32_t srr0, uint32_t srr1, uint64_t ext, uint64_t dec) {
    gc_interrupt_state is;
    gc_registers regs;
    CHECK(read_is(d->m, &is) == 0 && invariants(d->m, &is) == 0);
    CHECK(gc_read_registers(d->m, &regs) == GC_OK && regs.pc == pc);
    CHECK(is.msr == msr && is.srr0 == srr0 && is.srr1 == srr1);
    CHECK(is.taken_external == ext && is.taken_decrementer == dec);
    return 0;
}

/* ---- the floors ------------------------------------------------------------------------------------------------- */

/* EE clear never delivers: the line is raised while EE is clear (stored, then cleared again) and the run to the end of the
 * budget takes no entry. The inspector shows the external bit with the deliverable bit clear. */
static int irq_unit_ee0_no_delivery(void) {
    drv d;
    gc_interrupt_state is;
    CHECK(open_scn(&d, &S_EE_CLEAR) == 0);
    CHECK(drive(&d, K_SC_EE_CLEAR_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && invariants(d.m, &is) == 0);
    CHECK(is.taken_external == K_SC_EE_CLEAR_DELIVERIES && is.taken_decrementer == 0);
    CHECK(is.pending == BIT_EXTERNAL); /* asserted, not deliverable */
    CHECK(is.msr == K_SC_EE_CLEAR_MSR && is.srr0 == K_SC_EE_CLEAR_SRR0 && is.srr1 == K_SC_EE_CLEAR_SRR1);
    CHECK(expect_end(&d, K_SC_EE_CLEAR_PC, K_SC_EE_CLEAR_MSR, K_SC_EE_CLEAR_SRR0, K_SC_EE_CLEAR_SRR1, K_SC_EE_CLEAR_EXT, 0) == 0);
    close_scn(&d);
    return 0;
}

/* The line is up from fetch 0 and EE is stored by a later mtmsr: nothing enters before it, and the entry comes before the next
 * fetch with the oracle's SRR0 (the instruction after the mtmsr). */
static int irq_unit_ee_set_with_pending(void) {
    drv d;
    gc_interrupt_state is;
    CHECK(open_scn(&d, &S_EE_GATE) == 0);
    CHECK(drive(&d, K_SC_EE_GATE_D0_BEFORE - 1u, GC_MAX_BUDGET) == 0); /* the mtmsr is the next instruction */
    CHECK(read_is(d.m, &is) == 0 && is.taken_external == 0 && is.pending == BIT_EXTERNAL && is.msr == 0);
    CHECK(K_SC_EE_GATE_D0_VEC == VEC_EXT);
    CHECK(entry_at(&d, K_SC_EE_GATE_D0_BEFORE, VEC_EXT, K_SC_EE_GATE_D0_SRR0, K_SC_EE_GATE_D0_SRR1, K_SC_EE_GATE_D0_MSR, 1,
                   K_SC_EE_GATE_EXT, 0) == 0);
    CHECK(drive(&d, K_SC_EE_GATE_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(expect_end(&d, K_SC_EE_GATE_PC, K_SC_EE_GATE_MSR, K_SC_EE_GATE_SRR0, K_SC_EE_GATE_SRR1, K_SC_EE_GATE_EXT, 0) == 0);
    close_scn(&d);
    return 0;
}

/* The external exception vectors to the external vector only: the pc after the first handler instruction is the vector plus four
 * and the decrementer counter stays zero. The vector is the cached base plus the offset. */
static int irq_unit_vector_ext(void) {
    drv d;
    gc_interrupt_state is;
    gc_registers regs;
    CHECK(K_VEC_BASE + K_VEC_OFF_EXT == VEC_EXT);
    CHECK(open_scn(&d, &S_EE_GATE) == 0);
    CHECK(drive(&d, K_SC_EE_GATE_D0_BEFORE + 1u, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && is.taken_external == 1 && is.taken_decrementer == 0);
    CHECK(gc_read_registers(d.m, &regs) == GC_OK && regs.pc == VEC_EXT + 4u && regs.pc != VEC_DEC + 4u);
    close_scn(&d);
    return 0;
}

/* The decrementer exception vectors to the decrementer vector only (the external vector section is absent from this image). */
static int irq_unit_vector_dec(void) {
    drv d;
    gc_interrupt_state is;
    CHECK(K_VEC_BASE + K_VEC_OFF_DEC == VEC_DEC && K_SC_DEC_TRACER_D0_VEC == VEC_DEC);
    CHECK(open_scn(&d, &S_DEC_TRACER) == 0);
    CHECK(entry_at(&d, K_SC_DEC_TRACER_D0_BEFORE, VEC_DEC, K_SC_DEC_TRACER_D0_SRR0, K_SC_DEC_TRACER_D0_SRR1, K_SC_DEC_TRACER_D0_MSR,
                   1, K_SC_DEC_TRACER_EXT, K_SC_DEC_TRACER_DEC) == 0);
    CHECK(read_is(d.m, &is) == 0 && is.taken_external == 0 && is.taken_decrementer == 1);
    close_scn(&d);
    return 0;
}

/* SRR0 is the next instruction in program order: the fall-through case of the tracer, and the branch target when the instruction
 * before entry is a taken b, a taken bdnz or a blr. */
static int irq_unit_srr0_next_instr(void) {
    const struct { const scn *s; uint32_t before, srr0, srr1, msr; } cases[] = {
        {&S_TRACER, K_SC_TRACER_D0_BEFORE, K_SC_TRACER_D0_SRR0, K_SC_TRACER_D0_SRR1, K_SC_TRACER_D0_MSR},
        {&S_SRR0_B, K_SC_SRR0_B_D0_BEFORE, K_SC_SRR0_B_D0_SRR0, K_SC_SRR0_B_D0_SRR1, K_SC_SRR0_B_D0_MSR},
        {&S_SRR0_BDNZ, K_SC_SRR0_BDNZ_D0_BEFORE, K_SC_SRR0_BDNZ_D0_SRR0, K_SC_SRR0_BDNZ_D0_SRR1, K_SC_SRR0_BDNZ_D0_MSR},
        {&S_SRR0_BLR, K_SC_SRR0_BLR_D0_BEFORE, K_SC_SRR0_BLR_D0_SRR0, K_SC_SRR0_BLR_D0_SRR1, K_SC_SRR0_BLR_D0_MSR},
    };
    for (size_t i = 0; i < COUNT(cases); ++i) {
        drv d;
        CHECK(open_scn(&d, cases[i].s) == 0);
        CHECK(entry_at(&d, cases[i].before, VEC_EXT, cases[i].srr0, cases[i].srr1, cases[i].msr, 1, 1, 0) == 0);
        close_scn(&d);
    }
    return 0;
}

/* SRR1 holds the MSR image of the entry and the rfi restores it: the tracer's entry and its restored MSR; the masks of the entry
 * (what the entry clears, what SRR1 keeps) and of the rfi (what it restores) on a guest that stores every storable MSR bit; and a
 * second entry after the handler's rfi, because the restored EE lets the held line enter again. */
static int irq_unit_srr1_msr_roundtrip(void) {
    drv d;
    row v = R_INT_DLV_MAIN_EE;
    scn s;
    CHECK(open_scn(&d, &S_TRACER) == 0);
    CHECK(entry_at(&d, K_SC_TRACER_D0_BEFORE, VEC_EXT, K_SC_TRACER_D0_SRR0, K_SC_TRACER_D0_SRR1, K_SC_TRACER_D0_MSR, 1,
                   K_SC_TRACER_EXT, 0) == 0);
    CHECK(drive(&d, K_SC_TRACER_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(expect_end(&d, K_SC_TRACER_PC, K_SC_TRACER_MSR, K_SC_TRACER_SRR0, K_SC_TRACER_SRR1, K_SC_TRACER_EXT, 0) == 0);
    CHECK((K_SC_TRACER_SRR1 & K_RFI_RESTORE_MASK) == K_SC_TRACER_MSR); /* the MSR after the rfi is the restored SRR1 */
    close_scn(&d);
    /* every storable bit stored: the entry clears its mask and SRR1 keeps its own */
    v.words[1] = K_W_ORI_R3_R3_I0 | K_MSR_STORABLE_MASK;
    s = S_EE_GATE;
    s.main = &v; s.lines = L_EMASK_ALL; s.nlines = COUNT(L_EMASK_ALL);
    CHECK(open_scn(&d, &s) == 0);
    CHECK(entry_at(&d, K_SC_EMASK_ALL_D0_BEFORE, VEC_EXT, K_SC_EMASK_ALL_D0_SRR0, K_SC_EMASK_ALL_D0_SRR1, K_SC_EMASK_ALL_D0_MSR, 1,
                   K_SC_EMASK_ALL_EXT, 0) == 0);
    CHECK((K_MSR_STORABLE_MASK & ~K_MSR_ENTRY_CLEAR) == K_SC_EMASK_ALL_D0_MSR);
    CHECK((K_MSR_STORABLE_MASK & K_SRR1_ENTRY_MASK) == K_SC_EMASK_ALL_D0_SRR1);
    close_scn(&d);
    /* a held line and a handler of one rfi: the second entry follows the first rfi */
    CHECK(open_scn(&d, &S_REENTRY3) == 0);
    CHECK(entry_at(&d, K_SC_REENTRY3_D0_BEFORE, VEC_EXT, K_SC_REENTRY3_D0_SRR0, K_SC_REENTRY3_D0_SRR1, 0, 0, 1, 0) == 0);
    CHECK(entry_at(&d, K_SC_REENTRY3_D1_BEFORE, VEC_EXT, K_SC_REENTRY3_D1_SRR0, K_SC_REENTRY3_D1_SRR1, 0, 0, 2, 0) == 0);
    CHECK(drive(&d, K_SC_REENTRY3_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(expect_end(&d, K_SC_REENTRY3_PC, K_SC_REENTRY3_MSR, K_SC_REENTRY3_SRR0, K_SC_REENTRY3_SRR1, K_SC_REENTRY3_EXT, 0) == 0);
    close_scn(&d);
    return 0;
}

/* The rfi return target is word aligned: the handler stores SRR0 with its two low bits set, the rfi continues at the aligned
 * address, and SRR0 keeps the stored value. */
static int irq_unit_rfi_target_alignment(void) {
    drv d;
    gc_registers regs;
    CHECK(open_scn(&d, &S_RFI_ALIGN) == 0);
    CHECK(entry_at(&d, K_SC_RFI_ALIGN_D0_BEFORE, VEC_EXT, K_SC_RFI_ALIGN_D0_SRR0, K_SC_RFI_ALIGN_D0_SRR1, K_SC_RFI_ALIGN_D0_MSR, 1,
                   1, 0) == 0);
    CHECK(drive(&d, K_SC_RFI_ALIGN_D0_BEFORE + (uint32_t)R_IRQ_UNIT_RFI_ALIGN_HANDLER.n, GC_MAX_BUDGET) == 0); /* the rfi has retired */
    CHECK(gc_read_registers(d.m, &regs) == GC_OK && regs.pc == (K_SC_RFI_ALIGN_SRR0 & ~UINT32_C(3)) && (regs.pc & 3u) == 0);
    CHECK(drive(&d, K_SC_RFI_ALIGN_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(expect_end(&d, K_SC_RFI_ALIGN_PC, K_SC_RFI_ALIGN_MSR, K_SC_RFI_ALIGN_SRR0, K_SC_RFI_ALIGN_D0_SRR1, 1, 0) == 0);
    close_scn(&d);
    return 0;
}

/* An unacknowledged level source enters again after every handler: one entry every third fetch for a handler of three
 * instructions, 61 entries for a held line and a handler of one rfi; an acknowledging handler enters once. */
static int irq_unit_level_ack_missing(void) {
    drv d;
    CHECK(open_scn(&d, &S_NOACK) == 0);
    CHECK(entry_at(&d, K_SC_LINES_REENTRY_NOACK_D0_BEFORE, VEC_EXT, K_SC_LINES_REENTRY_NOACK_D0_SRR0,
                   K_SC_LINES_REENTRY_NOACK_D0_SRR1, K_SC_LINES_REENTRY_NOACK_D0_MSR, 1, 1, 0) == 0);
    CHECK(entry_at(&d, K_SC_LINES_REENTRY_NOACK_D1_BEFORE, VEC_EXT, K_SC_LINES_REENTRY_NOACK_D1_SRR0,
                   K_SC_LINES_REENTRY_NOACK_D0_SRR1, K_SC_LINES_REENTRY_NOACK_D0_MSR, 1, 2, 0) == 0);
    CHECK(drive(&d, K_SC_LINES_REENTRY_NOACK_RETIRED, GC_MAX_BUDGET) == 0);
    {
        gc_interrupt_state is;
        CHECK(read_is(d.m, &is) == 0 && is.taken_external == K_SC_LINES_REENTRY_NOACK_EXT && is.taken_decrementer == 0);
    }
    close_scn(&d);
    CHECK(open_scn(&d, &S_ACK) == 0);
    CHECK(drive(&d, K_SC_LINES_REENTRY_ACK_RETIRED, GC_MAX_BUDGET) == 0);
    {
        gc_interrupt_state is;
        CHECK(read_is(d.m, &is) == 0 && is.taken_external == K_SC_LINES_REENTRY_ACK_EXT && is.pending == 0);
    }
    close_scn(&d);
    CHECK(open_scn(&d, &S_STORM3) == 0);
    CHECK(drive(&d, K_SC_STORM3_RETIRED, GC_MAX_BUDGET) == 0);
    {
        gc_interrupt_state is;
        CHECK(read_is(d.m, &is) == 0 && is.taken_external == K_SC_STORM3_EXT && is.taken_decrementer == 0);
    }
    close_scn(&d);
    return 0;
}

/* Two sources, one acknowledgment is not enough: after the handler acknowledges the first source the line is still up, and it
 * falls only after the second acknowledgment. */
static int irq_unit_level_ack_one_of_two(void) {
    drv d;
    gc_interrupt_state is;
    CHECK(open_scn(&d, &S_OR) == 0);
    CHECK(entry_at(&d, K_SC_LINES_OR_D0_BEFORE, VEC_EXT, K_SC_LINES_OR_D0_SRR0, K_SC_LINES_OR_D0_SRR1, K_SC_LINES_OR_D0_MSR, 1, 1,
                   0) == 0);
    CHECK(drive(&d, K_SC_LINES_OR_P1_N, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && is.pending == K_SC_LINES_OR_P1_PENDING && is.pi_intsr == K_SC_LINES_OR_P1_INTSR);
    CHECK(is.msr == K_SC_LINES_OR_P1_MSR && is.taken_external == K_SC_LINES_OR_P1_EXT);
    CHECK(drive(&d, K_SC_LINES_OR_P2_N, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && is.pending == K_SC_LINES_OR_P2_PENDING && is.pi_intsr == K_SC_LINES_OR_P2_INTSR);
    CHECK(is.msr == K_SC_LINES_OR_P2_MSR && is.taken_external == K_SC_LINES_OR_P2_EXT);
    CHECK(drive(&d, K_SC_LINES_OR_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(expect_end(&d, K_SC_LINES_OR_PC, K_SC_LINES_OR_MSR, K_SC_LINES_OR_SRR0, K_SC_LINES_OR_SRR1, K_SC_LINES_OR_EXT, 0) == 0);
    close_scn(&d);
    return 0;
}

/* The decrementer is an edge: one entry, none after the rfi without a rewrite; a request latched while EE is clear is kept across
 * a positive write and enters once when EE is set. */
static int irq_unit_dec_edge(void) {
    drv d;
    gc_interrupt_state is;
    CHECK(open_scn(&d, &S_DEC_TRACER) == 0);
    CHECK(drive(&d, K_SC_DEC_TRACER_P0_N, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && invariants(d.m, &is) == 0);
    CHECK(is.taken_decrementer == K_SC_DEC_TRACER_P0_DECTAKEN && is.taken_external == K_SC_DEC_TRACER_P0_EXT);
    CHECK(is.msr == K_SC_DEC_TRACER_P0_MSR && is.srr0 == K_SC_DEC_TRACER_P0_SRR0 && is.pending == K_SC_DEC_TRACER_P0_PENDING);
    CHECK(expect_end(&d, K_SC_DEC_TRACER_PC, K_SC_DEC_TRACER_MSR, K_SC_DEC_TRACER_SRR0, K_SC_DEC_TRACER_SRR1, K_SC_DEC_TRACER_EXT,
                     K_SC_DEC_TRACER_DEC) == 0);
    close_scn(&d);
    CHECK(open_scn(&d, &S_DEC_LATCH) == 0);
    CHECK(drive(&d, K_SC_DEC_LATCH_P0_N, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && is.pending == K_SC_DEC_LATCH_P0_PENDING && is.taken_decrementer == K_SC_DEC_LATCH_P0_DECTAKEN);
    CHECK(drive(&d, K_SC_DEC_LATCH_P1_N, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && is.pending == K_SC_DEC_LATCH_P1_PENDING && is.taken_decrementer == K_SC_DEC_LATCH_P1_DECTAKEN);
    CHECK(entry_at(&d, K_SC_DEC_LATCH_D0_BEFORE, VEC_DEC, K_SC_DEC_LATCH_D0_SRR0, K_SC_DEC_LATCH_D0_SRR1, K_SC_DEC_LATCH_D0_MSR, 1, 0,
                   K_SC_DEC_LATCH_DEC) == 0);
    CHECK(drive(&d, K_SC_DEC_LATCH_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(expect_end(&d, K_SC_DEC_LATCH_PC, K_SC_DEC_LATCH_MSR, K_SC_DEC_LATCH_SRR0, K_SC_DEC_LATCH_SRR1, 0, K_SC_DEC_LATCH_DEC) == 0);
    close_scn(&d);
    return 0;
}

/* A zero PI mask never delivers: the cause shows the VI bit set, EE is set, and nothing enters. */
static int irq_unit_mask_off(void) {
    drv d;
    gc_interrupt_state is;
    CHECK(open_scn(&d, &S_MASK_ZERO) == 0);
    CHECK(drive(&d, K_SC_LINES_MASK_ZERO_P0_N, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && invariants(d.m, &is) == 0);
    CHECK(is.pi_intsr == K_SC_LINES_MASK_ZERO_P0_INTSR && is.pi_intmr == K_SC_LINES_MASK_ZERO_P0_INTMR);
    CHECK(is.pending == K_SC_LINES_MASK_ZERO_P0_PENDING && is.msr == K_SC_LINES_MASK_ZERO_P0_MSR);
    CHECK(is.taken_external == K_SC_LINES_MASK_ZERO_DELIVERIES && is.taken_decrementer == 0);
    CHECK(drive(&d, K_SC_LINES_MASK_ZERO_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(expect_end(&d, K_SC_LINES_MASK_ZERO_PC, K_SC_LINES_MASK_ZERO_MSR, K_SC_LINES_MASK_ZERO_SRR0, K_SC_LINES_MASK_ZERO_SRR1,
                     K_SC_LINES_MASK_ZERO_EXT, 0) == 0);
    close_scn(&d);
    return 0;
}

/* An external request beats a decrementer request, and the decrementer one stays latched: two external entries first (each rfi
 * restores EE while the request is still latched), then the decrementer entry. */
static int irq_unit_ext_over_dec(void) {
    drv d;
    CHECK(K_SC_DEC_PRIO_GUEST_D0_VEC == VEC_EXT && K_SC_DEC_PRIO_GUEST_D1_VEC == VEC_EXT && K_SC_DEC_PRIO_GUEST_D2_VEC == VEC_DEC);
    CHECK(open_scn(&d, &S_DEC_PRIO) == 0);
    CHECK(entry_at(&d, K_SC_DEC_PRIO_GUEST_D0_BEFORE, VEC_EXT, K_SC_DEC_PRIO_GUEST_D0_SRR0, K_SC_DEC_PRIO_GUEST_D0_SRR1,
                   K_SC_DEC_PRIO_GUEST_D0_MSR, 1, 1, 0) == 0);
    CHECK(entry_at(&d, K_SC_DEC_PRIO_GUEST_D1_BEFORE, VEC_EXT, K_SC_DEC_PRIO_GUEST_D1_SRR0, K_SC_DEC_PRIO_GUEST_D1_SRR1,
                   K_SC_DEC_PRIO_GUEST_D1_MSR, 1, 2, 0) == 0);
    CHECK(entry_at(&d, K_SC_DEC_PRIO_GUEST_D2_BEFORE, VEC_DEC, K_SC_DEC_PRIO_GUEST_D2_SRR0, K_SC_DEC_PRIO_GUEST_D2_SRR1,
                   K_SC_DEC_PRIO_GUEST_D2_MSR, 1, 2, 1) == 0);
    CHECK(drive(&d, K_SC_DEC_PRIO_GUEST_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(expect_end(&d, K_SC_DEC_PRIO_GUEST_PC, K_SC_DEC_PRIO_GUEST_MSR, K_SC_DEC_PRIO_GUEST_D2_SRR0, K_SC_DEC_PRIO_GUEST_D2_SRR1,
                     K_SC_DEC_PRIO_GUEST_EXT, K_SC_DEC_PRIO_GUEST_DEC) == 0);
    close_scn(&d);
    return 0;
}

/* The inspector fields of a machine after creation and after a reset: MSR, SRR0, SRR1, the decrementer, the PI cause and mask,
 * the pending word and the counters. An idle run with EE set takes nothing. A machine that has run an entry and holds the line
 * returns to exactly the fresh state (state hash included) after gc_reset. */
static int irq_unit_reset_state(void) {
    drv d, fresh;
    gc_interrupt_state is;
    state before, after;
    CHECK(sizeof(gc_interrupt_state) == K_INT_STATE_SIZE);
    CHECK(open_scn(&fresh, &S_IDLE) == 0);
    CHECK(read_is(fresh.m, &is) == 0);
    CHECK(is.struct_size == K_INT_STATE_SIZE && is.flags == 0 && is.reserved == 0);
    CHECK(is.msr == K_MSR_RESET_VALUE && is.srr0 == 0 && is.srr1 == 0 && is.dec == K_DEC_RESET_VALUE);
    CHECK(is.pi_intsr == K_PI_BIT16 && is.pi_intmr == K_PI_MASK_RESET && is.pending == 0);
    CHECK(is.taken_external == 0 && is.taken_decrementer == 0);
    CHECK(capture(fresh.m, &before) == 0);
    CHECK(open_scn(&d, &S_EE_GATE) == 0);
    CHECK(drive(&d, K_SC_EE_GATE_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && is.taken_external == K_SC_EE_GATE_EXT && is.srr0 == K_SC_EE_GATE_SRR0);
    CHECK(gc_reset(d.m) == GC_OK);
    CHECK(capture(d.m, &after) == 0);
    CHECK(same_state(&before, &after));
    CHECK(after.is.pending == 0 && after.is.msr == K_MSR_RESET_VALUE && after.is.dec == K_DEC_RESET_VALUE);
    close_scn(&d);
    close_scn(&fresh);
    CHECK(open_scn(&d, &S_IDLE) == 0);
    CHECK(drive(&d, K_SC_LINES_IDLE_RETIRED, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && is.pending == K_SC_LINES_IDLE_P0_PENDING && is.taken_external == K_SC_LINES_IDLE_EXT);
    close_scn(&d);
    return 0;
}

/* Where the host ends its calls is invisible: the same guest, line schedule and budget through uniform partitions of every size
 * and two seeded random ones end in byte-identical registers, inspector, state hash and guest time, and the invariants of the
 * delivery rule hold at every call end. The clock is three ticks per retired instruction and zero per entry. */
static uint32_t xorshift(uint32_t *seed) {
    *seed ^= *seed << 13; *seed ^= *seed >> 17; *seed ^= *seed << 5;
    return *seed;
}

static int split_run(uint32_t uniform, uint32_t density, uint32_t seed, state *out) {
    drv d;
    gc_guest_time t;
    CHECK(open_scn(&d, &S_SPLIT) == 0);
    while (d.pos < K_SC_SPLIT_BOUNDARY_RETIRED) {
        gc_interrupt_state is;
        const uint32_t step = uniform ? uniform : 1u + xorshift(&seed) % density;
        uint32_t target = d.pos + step;
        if (target > K_SC_SPLIT_BOUNDARY_RETIRED) target = K_SC_SPLIT_BOUNDARY_RETIRED;
        if (drive(&d, target, GC_MAX_BUDGET)) { close_scn(&d); return 1; }
        if (read_is(d.m, &is) || invariants(d.m, &is)) { close_scn(&d); return 1; }
    }
    memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
    CHECK(gc_read_guest_time(d.m, &t) == GC_OK);
    CHECK(t.ticks_per_retired == K_TICKS_PER_RETIRED);
    CHECK(t.ticks == (uint64_t)K_TICKS_PER_RETIRED * K_SC_SPLIT_BOUNDARY_RETIRED + (uint64_t)K_ENTRY_TICKS * K_SC_SPLIT_BOUNDARY_EXT);
    CHECK(capture(d.m, out) == 0);
    close_scn(&d);
    return 0;
}

static int irq_unit_split_invariance(void) {
    static const uint32_t uniform[] = {4096, 1000, 333, 64, 7, 2, 1};
    state ref, other;
    CHECK(split_run(GC_MAX_BUDGET, 0, 0, &ref) == 0);
    CHECK(ref.is.taken_external == K_SC_SPLIT_BOUNDARY_EXT && ref.is.taken_decrementer == 0 && ref.regs.pc == K_SC_SPLIT_BOUNDARY_PC);
    CHECK(ref.is.msr == K_SC_SPLIT_BOUNDARY_MSR && ref.is.srr0 == K_SC_SPLIT_BOUNDARY_SRR0);
    for (size_t i = 0; i < COUNT(uniform); ++i) {
        CHECK(split_run(uniform[i], 0, 0, &other) == 0);
        CHECK(same_state(&ref, &other));
    }
    CHECK(split_run(0, 50, UINT32_C(0x9E3779B9), &other) == 0 && same_state(&ref, &other));
    CHECK(split_run(0, 3, UINT32_C(0x2545F491), &other) == 0 && same_state(&ref, &other));
    return 0;
}

/* Hang guard, late enable: the line is held from fetch 0 and never acknowledged; EE is stored late, after a counted loop, and
 * every handler rfi restores it, so the line enters again before each following fetch. The run ends at the retire budget in one
 * call with the oracle's exact entry count (and in sevens, with the same end state); no stop other than the budget. */
static int irq_unit_late_enable_hang_guard(void) {
    drv d;
    state whole, parts;
    gc_interrupt_state is;
    CHECK(open_scn(&d, &S_LATE) == 0);
    CHECK(drive(&d, K_SC_LATE_ENABLE_STORM_D0_BEFORE - 1u, GC_MAX_BUDGET) == 0);
    CHECK(read_is(d.m, &is) == 0 && is.taken_external == 0 && is.pending == BIT_EXTERNAL); /* the loop ran with EE clear: no entry yet */
    CHECK(entry_at(&d, K_SC_LATE_ENABLE_STORM_D0_BEFORE, VEC_EXT, K_SC_LATE_ENABLE_STORM_D0_SRR0, K_SC_LATE_ENABLE_STORM_D0_SRR1, 0, 0,
                   1, 0) == 0);
    close_scn(&d);
    CHECK(open_scn(&d, &S_LATE) == 0);
    CHECK(advance_exact(d.m, K_SC_LATE_ENABLE_STORM_RETIRED) == 0); /* the whole budget in one call, ended by the budget */
    d.pos = K_SC_LATE_ENABLE_STORM_RETIRED;
    CHECK(read_is(d.m, &is) == 0 && is.taken_external == K_SC_LATE_ENABLE_STORM_DELIVERIES && is.taken_decrementer == 0);
    CHECK(expect_end(&d, K_SC_LATE_ENABLE_STORM_PC, K_SC_LATE_ENABLE_STORM_MSR, K_SC_LATE_ENABLE_STORM_SRR0, K_SC_LATE_ENABLE_STORM_SRR1,
                     K_SC_LATE_ENABLE_STORM_DELIVERIES, 0) == 0);
    CHECK(capture(d.m, &whole) == 0);
    close_scn(&d);
    CHECK(open_scn(&d, &S_LATE) == 0);
    CHECK(drive(&d, K_SC_LATE_ENABLE_STORM_RETIRED, 7) == 0);
    CHECK(capture(d.m, &parts) == 0 && same_state(&whole, &parts));
    close_scn(&d);
    return 0;
}

/* Hang guard, starved ISR: a device source that the handler never acknowledges enters 500 times and the run ends at the retire
 * budget (calls of at most one maximal budget, each ended by the budget), with the oracle's entry count and final pc. */
static int irq_unit_starved_isr_guard(void) {
    drv d;
    gc_interrupt_state is;
    CHECK(open_scn(&d, &S_STARVED) == 0);
    CHECK(drive(&d, K_SC_STARVED_ISR_RETIRED, GC_MAX_BUDGET) == 0 && d.pos == K_SC_STARVED_ISR_RETIRED);
    CHECK(read_is(d.m, &is) == 0 && invariants(d.m, &is) == 0);
    CHECK(is.taken_external == K_SC_STARVED_ISR_EXT && is.taken_decrementer == 0 && is.pending == K_SC_STARVED_ISR_P0_PENDING);
    CHECK(expect_end(&d, K_SC_STARVED_ISR_PC, K_SC_STARVED_ISR_MSR, K_SC_STARVED_ISR_SRR0, K_SC_STARVED_ISR_SRR1, K_SC_STARVED_ISR_EXT, 0) == 0);
    close_scn(&d);
    return 0;
}

/* The same guest on a legacy profile: the mtmsr is refused at the oracle's index with nothing changed. The registers and guest
 * time after the refusal equal those of a twin run to the same index, a repeated call refuses again at once and changes nothing,
 * the test line cannot be raised, and the state hash is the documented constant 0 before and after. The twin on the interrupt
 * profile shows the MSR and the counters at that index, and runs the same words on past it (so the refusal is the profile's). */
static const gc_profile_id legacy_profiles[] = {GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI, GC_PROFILE_HOMEBREW_SI};

static int irq_unit_wrong_profile_refusal(void) {
    const row *r = &R_IRQ_GUEST_WRONG_PROFILE_MAIN;
    gc_machine *m = NULL, *twin = NULL;
    gc_interrupt_state is;
    gc_progress pr;
    CHECK(K_SC_WRONG_PROFILE_REFUSED == 1 && K_SC_WRONG_PROFILE_REFUSED_AT == K_SC_WRONG_PROFILE_RETIRED);
    CHECK(r->words[K_SC_WRONG_PROFILE_REFUSED_AT] == K_W_MTMSR_R3);
    for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
        gc_registers start, now, again, mate;
        gc_guest_time t0, t1;
        const int timed = legacy_profiles[i] >= GC_PROFILE_HOMEBREW_VI;
        CHECK(build_row(r, NULL, NULL, 0, legacy_profiles[i], &m) == 0);
        CHECK(gc_read_registers(m, &start) == GC_OK);
        CHECK(gc_test_int_state_hash(m) == 0 && gc_test_int_set_line(m, 1) == 0);
        CHECK(gc_advance(m, (uint32_t)r->n, &pr) == GC_OK);
        CHECK(pr.stop == GC_UNSUPPORTED && pr.retired == K_SC_WRONG_PROFILE_REFUSED_AT && pr.instruction == K_W_MTMSR_R3);
        CHECK(pr.pc == start.pc + 4u * K_SC_WRONG_PROFILE_REFUSED_AT);
        if (legacy_profiles[i] != GC_PROFILE_SYNTHETIC) CHECK(pr.pc == K_SC_WRONG_PROFILE_PC);
        CHECK(gc_read_registers(m, &now) == GC_OK && now.pc == pr.pc);
        if (timed) { memset(&t0, 0, sizeof(t0)); t0.struct_size = sizeof(t0); CHECK(gc_read_guest_time(m, &t0) == GC_OK); }
        CHECK(gc_advance(m, 4, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.instruction == K_W_MTMSR_R3);
        CHECK(gc_read_registers(m, &again) == GC_OK && memcmp(&now, &again, sizeof(now)) == 0);
        if (timed) {
            memset(&t1, 0, sizeof(t1)); t1.struct_size = sizeof(t1);
            CHECK(gc_read_guest_time(m, &t1) == GC_OK && t1.ticks == t0.ticks && t1.timebase == t0.timebase);
        }
        CHECK(gc_test_int_state_hash(m) == 0);
        /* the twin: the same words on the same profile, stopped by the budget at the refused index, state equal */
        CHECK(build_row(r, NULL, NULL, 0, legacy_profiles[i], &twin) == 0);
        CHECK(gc_advance(twin, K_SC_WRONG_PROFILE_REFUSED_AT, &pr) == GC_OK && pr.stop == GC_BUDGET_EXHAUSTED);
        CHECK(gc_read_registers(twin, &mate) == GC_OK && memcmp(&mate, &now, sizeof(now)) == 0);
        gc_destroy(twin); twin = NULL;
        gc_destroy(m); m = NULL;
    }
    CHECK(build_row(r, NULL, NULL, 0, GC_PROFILE_HOMEBREW_INT, &twin) == 0);
    CHECK(gc_advance(twin, K_SC_WRONG_PROFILE_REFUSED_AT, &pr) == GC_OK && pr.retired == K_SC_WRONG_PROFILE_REFUSED_AT);
    CHECK(read_is(twin, &is) == 0 && is.msr == K_SC_WRONG_PROFILE_MSR && is.taken_external == K_SC_WRONG_PROFILE_DELIVERIES);
    CHECK(gc_advance(twin, (uint32_t)r->n - K_SC_WRONG_PROFILE_REFUSED_AT, &pr) == GC_OK && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(pr.retired == (uint32_t)r->n - K_SC_WRONG_PROFILE_REFUSED_AT);
    gc_destroy(twin);
    return 0;
}

/* ---- control ---------------------------------------------------------------------------------------------------- */

/* Negative control (enrolled in the canonical gate): the saved SRR0 read after the first entry is compared with the oracle's
 * value plus one, a deliberately wrong expectation, so the process must fail with exit status 42, one marker line on stderr and
 * empty stdout; a harness that reported success here would prove nothing. */
static int wrong_result(void) {
    drv d;
    gc_interrupt_state is;
    active = "wrong_result";
    CHECK(open_scn(&d, &S_EE_GATE) == 0);
    CHECK(drive(&d, K_SC_EE_GATE_D0_BEFORE + 1u, GC_MAX_BUDGET) == 0 && read_is(d.m, &is) == 0);
    ++checks;
    if (is.srr0 != K_SC_EE_GATE_D0_SRR0 + 1u) {
        fprintf(stderr, "EXPECTED_IRQ_UNIT_WRONG_RESULT observed=%u expected=%u\n", (unsigned)is.srr0,
                (unsigned)(K_SC_EE_GATE_D0_SRR0 + 1u));
        close_scn(&d);
        return 42;
    }
    close_scn(&d);
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"irq_unit_ee0_no_delivery", irq_unit_ee0_no_delivery},
        {"irq_unit_ee_set_with_pending", irq_unit_ee_set_with_pending},
        {"irq_unit_vector_ext", irq_unit_vector_ext},
        {"irq_unit_vector_dec", irq_unit_vector_dec},
        {"irq_unit_srr0_next_instr", irq_unit_srr0_next_instr},
        {"irq_unit_srr1_msr_roundtrip", irq_unit_srr1_msr_roundtrip},
        {"irq_unit_rfi_target_alignment", irq_unit_rfi_target_alignment},
        {"irq_unit_level_ack_missing", irq_unit_level_ack_missing},
        {"irq_unit_level_ack_one_of_two", irq_unit_level_ack_one_of_two},
        {"irq_unit_dec_edge", irq_unit_dec_edge},
        {"irq_unit_mask_off", irq_unit_mask_off},
        {"irq_unit_ext_over_dec", irq_unit_ext_over_dec},
        {"irq_unit_reset_state", irq_unit_reset_state},
        {"irq_unit_split_invariance", irq_unit_split_invariance},
        {"irq_unit_late_enable_hang_guard", irq_unit_late_enable_hang_guard},
        {"irq_unit_starved_isr_guard", irq_unit_starved_isr_guard},
        {"irq_unit_wrong_profile_refusal", irq_unit_wrong_profile_refusal},
    };
    if (argc == 2 && strcmp(argv[1], "--wrong-result") == 0) return wrong_result();
    if (argc != 1) return 2;
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[", ndebug);
    int failed = 0;
    for (size_t i = 0; i < COUNT(tests); ++i) {
        active = tests[i].name; checks = 0;
        int rc = tests[i].run();
        if (rc || !checks) failed = 1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}", i ? "," : "", active, checks, rc ? "failed" : "passed");
    }
    puts("]}");
    return failed;
}
