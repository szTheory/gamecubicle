/* Stage 20n: the public interrupt inspector gc_read_interrupt_state (requirement API-01) for the homebrew-int-1 profile, with
 * named native consumers. Five cases: the frozen 56-byte layout, the refusal order and its postconditions, the values of every
 * field, the two counters, and three consumer functions that use only the public inspector. The guests are oracle rows; the
 * machine is driven only through the public interface (gc_advance, gc_reset, gc_read_registers, gc_read_guest_time,
 * gc_read_interrupt_state) plus the private seams of the allocation-test library variant that this test links: the state hash and
 * snapshot and the host test line of src/test_int.h (used only by the priority scenario of the counters case, as the oracle's
 * scenario prescribes) and the clock jump gc_test_time_set_ticks of src/machine.c (the one clock event of the split scenarios,
 * the oracle's explicit project-defined rule labeled vi_clock_jump_reanchor).
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a colon and an id, one
 * tag per id. Each guest word row is a name string followed by a braced word list and is checked as a whole. Every expected MSR,
 * SRR0, SRR1, decrementer value, PI cause, PI mask, pending word, counter, retired count and tick below is an output of
 * tools/irq_reference.py (the generated block carries one tag per value); none is copied from an observed run. The layout (size,
 * the twelve offsets, the three pending bits) is a project-defined interface contract with no hardware counterpart, held by
 * the oracle as constants (label int_state_layout_contract) and asserted by the library at build time. When a derived value and
 * a literal disagree, find which one is wrong from the tables; do not edit either side to match the other. The command lines
 *
 *     python3 -I tools/irq_reference.py --check tests/int_state_api.c
 *     python3 -I tools/irq_reference.py --self-test
 *
 * Every rule here is spec-derived or project-defined and hardware-unverified: this proves rule-following, not hardware accuracy.
 * The decrementer field is the value a guest read would return at the instant of the call, compared with the oracle's closed
 * form at the oracle's probe instants; where a scenario moves the clock by a seam jump the decrementer is compared between
 * partitions only (the rebase is a seam rule the oracle does not model).
 *
 * Probes: the oracle's probe k is the inspector read after n retired instructions, before the delivery check of fetch n.
 * Consumers of record for API-01: classify_run, watch_refusal and compare_partitions below. The installed --irq route is the
 * inspector's second named consumer; it is exercised by the installed package flow, not by this file.
 */
#include "gamecubicle/gamecubicle.h"
#include "test_int.h"
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Private hook of the allocation-test library variant (its header refuses to compile without the allocation macro). */
int gc_test_time_set_ticks(gc_machine *machine, uint64_t ticks);

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)

static unsigned checks;
static const char *active = "int_state";

/* Spec, profile and layout constants (tagged). */
#define VEC_EXT UINT32_C(0x80000500) /* ref:vec_ext */
#define VEC_DEC UINT32_C(0x80000900) /* ref:vec_dec */
#define MSR_RESET 0u /* ref:msr_reset_value */
#define DEC_RESET UINT32_C(0xFFFFFFFF) /* ref:dec_reset_value */
#define PI_BIT16 UINT32_C(0x00010000) /* ref:pi_bit16 */
#define PI_MASK_RESET 0u /* ref:pi_mask_reset */
#define STATE_SIZE 56u /* ref:int_state_size */
#define OFF_STRUCT_SIZE 0u /* ref:int_state_off_struct_size */
#define OFF_FLAGS 4u /* ref:int_state_off_flags */
#define OFF_MSR 8u /* ref:int_state_off_msr */
#define OFF_SRR0 12u /* ref:int_state_off_srr0 */
#define OFF_SRR1 16u /* ref:int_state_off_srr1 */
#define OFF_DEC 20u /* ref:int_state_off_dec */
#define OFF_INTSR 24u /* ref:int_state_off_intsr */
#define OFF_INTMR 28u /* ref:int_state_off_intmr */
#define OFF_PENDING 32u /* ref:int_state_off_pending */
#define OFF_RESERVED 36u /* ref:int_state_off_reserved */
#define OFF_TAKEN_EXT 40u /* ref:int_state_off_taken_ext */
#define OFF_TAKEN_DEC 48u /* ref:int_state_off_taken_dec */
#define BIT_EXTERNAL UINT32_C(1) /* ref:int_pending_external */
#define BIT_DECREMENTER UINT32_C(2) /* ref:int_pending_decrementer */
#define BIT_DELIVERABLE UINT32_C(4) /* ref:int_pending_deliverable */
#define MSR_EE UINT32_C(0x00008000)

typedef struct { const char *name; uint32_t words[24]; size_t n; } row;
typedef struct { uint32_t n, msr, srr0, srr1, dec, intsr, intmr, pending, ext, dectaken; } pfact;

/* BEGIN generated from tools/irq_reference.py (rows, probe outputs and scenario facts); never edit by hand */
static const row R_VI_MAIN = {"int_vi_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_VI_HANDLER = {"int_vi_handler", {UINT32_C(0x81073000), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0x4C000064)}, 4};
static const row R_DEC_MAIN = {"int_dec_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38600000), UINT32_C(0x7C7603A6), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 11};
static const row R_DEC_HANDLER = {"int_dec_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 2};
static const row R_DEC_LATCH_MAIN = {"int_dec_latch_main", {UINT32_C(0x3C600000), UINT32_C(0x60630000), UINT32_C(0x7C7603A6), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x3C607FFF), UINT32_C(0x6063FFFF), UINT32_C(0x7C7603A6), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 16};
static const row R_DEC_SIGN_MAIN = {"int_dec_sign_main", {UINT32_C(0x3C608000), UINT32_C(0x60630000), UINT32_C(0x7C7603A6), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 6};
static const row R_REFUSE_PR = {"int_refuse_pr", {UINT32_C(0x3C600000), UINT32_C(0x60634000), UINT32_C(0x7C600124)}, 3};
static const row R_EE_MAIN = {"int_lines_ee_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x38802EE0), UINT32_C(0x7C8903A6), UINT32_C(0x42000000), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 14};
static const row R_SPLIT_MAIN = {"int_split_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 4};
static const row R_REENTRY_MAIN = {"int_lines_reentry_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_HANDLER_NOACK = {"int_lines_handler_noack", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 3};
static const row R_HANDLER_ACK = {"int_lines_handler_vi_ack", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0x4C000064)}, 5};
static const row R_SPLIT_NOMINAL_MAIN = {"int_lines_split_nominal_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0xB0872036), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x38801003), UINT32_C(0xB0872034), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 14};
static const row R_SPLIT_NOMINAL_HANDLER = {"int_lines_split_nominal_handler", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0x39201003), UINT32_C(0xB1272034), UINT32_C(0x4C000064)}, 7};
static const row R_SPLIT_REPROG_MAIN = {"int_lines_split_reprog_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800046), UINT32_C(0xB0872000), UINT32_C(0x38800156), UINT32_C(0xB0872006), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0xB0872036), UINT32_C(0x38801108), UINT32_C(0xB0872030), UINT32_C(0x38801109), UINT32_C(0xB0872034), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 18};
static const row R_SPLIT_REPROG_HANDLER = {"int_lines_split_reprog_handler", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x39201108), UINT32_C(0xB1272030), UINT32_C(0x39201109), UINT32_C(0xB1272034), UINT32_C(0x4C000064)}, 7};
static const pfact P_VI0 = {
    UINT32_C(0x00002838) /* ref:sc_vi_tracer_p0_n */,
    UINT32_C(0x00008000) /* ref:sc_vi_tracer_p0_msr */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p0_srr0 */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p0_srr1 */,
    UINT32_C(0xFFFFF5F1) /* ref:sc_vi_tracer_p0_dec */,
    UINT32_C(0x00010100) /* ref:sc_vi_tracer_p0_intsr */,
    UINT32_C(0x00000100) /* ref:sc_vi_tracer_p0_intmr */,
    UINT32_C(0x00000005) /* ref:sc_vi_tracer_p0_pending */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p0_ext */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p0_dectaken */};
static const pfact P_VI1 = {
    UINT32_C(0x00002839) /* ref:sc_vi_tracer_p1_n */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p1_msr */,
    UINT32_C(0x80003128) /* ref:sc_vi_tracer_p1_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_vi_tracer_p1_srr1 */,
    UINT32_C(0xFFFFF5F1) /* ref:sc_vi_tracer_p1_dec */,
    UINT32_C(0x00010100) /* ref:sc_vi_tracer_p1_intsr */,
    UINT32_C(0x00000100) /* ref:sc_vi_tracer_p1_intmr */,
    UINT32_C(0x00000001) /* ref:sc_vi_tracer_p1_pending */,
    UINT32_C(0x00000001) /* ref:sc_vi_tracer_p1_ext */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p1_dectaken */};
static const pfact P_VI2 = {
    UINT32_C(0x00002840) /* ref:sc_vi_tracer_p2_n */,
    UINT32_C(0x00008000) /* ref:sc_vi_tracer_p2_msr */,
    UINT32_C(0x80003128) /* ref:sc_vi_tracer_p2_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_vi_tracer_p2_srr1 */,
    UINT32_C(0xFFFFF5EF) /* ref:sc_vi_tracer_p2_dec */,
    UINT32_C(0x00010000) /* ref:sc_vi_tracer_p2_intsr */,
    UINT32_C(0x00000100) /* ref:sc_vi_tracer_p2_intmr */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p2_pending */,
    UINT32_C(0x00000001) /* ref:sc_vi_tracer_p2_ext */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p2_dectaken */};
static const pfact P_DEC = {
    UINT32_C(0x0000000B) /* ref:sc_dec_tracer_p0_n */,
    UINT32_C(0x00008000) /* ref:sc_dec_tracer_p0_msr */,
    UINT32_C(0x80003120) /* ref:sc_dec_tracer_p0_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_dec_tracer_p0_srr1 */,
    UINT32_C(0xFFFFFFFF) /* ref:sc_dec_tracer_p0_dec */,
    UINT32_C(0x00010000) /* ref:sc_dec_tracer_p0_intsr */,
    UINT32_C(0x00000000) /* ref:sc_dec_tracer_p0_intmr */,
    UINT32_C(0x00000000) /* ref:sc_dec_tracer_p0_pending */,
    UINT32_C(0x00000000) /* ref:sc_dec_tracer_p0_ext */,
    UINT32_C(0x00000001) /* ref:sc_dec_tracer_p0_dectaken */};
static const pfact P_LATCH0 = {
    UINT32_C(0x00000006) /* ref:sc_dec_latch_p0_n */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_msr */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_srr0 */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_srr1 */,
    UINT32_C(0xFFFFFFFF) /* ref:sc_dec_latch_p0_dec */,
    UINT32_C(0x00010000) /* ref:sc_dec_latch_p0_intsr */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_intmr */,
    UINT32_C(0x00000002) /* ref:sc_dec_latch_p0_pending */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_ext */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_dectaken */};
static const pfact P_LATCH1 = {
    UINT32_C(0x0000000C) /* ref:sc_dec_latch_p1_n */,
    UINT32_C(0x00008000) /* ref:sc_dec_latch_p1_msr */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p1_srr0 */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p1_srr1 */,
    UINT32_C(0x7FFFFFFE) /* ref:sc_dec_latch_p1_dec */,
    UINT32_C(0x00010000) /* ref:sc_dec_latch_p1_intsr */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p1_intmr */,
    UINT32_C(0x00000006) /* ref:sc_dec_latch_p1_pending */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p1_ext */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p1_dectaken */};
static const pfact P_EE0 = {
    UINT32_C(0x00002EEB) /* ref:sc_lines_ee_gate_p0_n */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p0_msr */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p0_srr0 */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p0_srr1 */,
    UINT32_C(0xFFFFF445) /* ref:sc_lines_ee_gate_p0_dec */,
    UINT32_C(0x00010100) /* ref:sc_lines_ee_gate_p0_intsr */,
    UINT32_C(0x00000100) /* ref:sc_lines_ee_gate_p0_intmr */,
    UINT32_C(0x00000001) /* ref:sc_lines_ee_gate_p0_pending */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p0_ext */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p0_dectaken */};
static const pfact P_EE1 = {
    UINT32_C(0x00002EEC) /* ref:sc_lines_ee_gate_p1_n */,
    UINT32_C(0x00008000) /* ref:sc_lines_ee_gate_p1_msr */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p1_srr0 */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p1_srr1 */,
    UINT32_C(0xFFFFF444) /* ref:sc_lines_ee_gate_p1_dec */,
    UINT32_C(0x00010100) /* ref:sc_lines_ee_gate_p1_intsr */,
    UINT32_C(0x00000100) /* ref:sc_lines_ee_gate_p1_intmr */,
    UINT32_C(0x00000005) /* ref:sc_lines_ee_gate_p1_pending */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p1_ext */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p1_dectaken */};
static const pfact P_EE2 = {
    UINT32_C(0x00002EF5) /* ref:sc_lines_ee_gate_p2_n */,
    UINT32_C(0x00008000) /* ref:sc_lines_ee_gate_p2_msr */,
    UINT32_C(0x80003134) /* ref:sc_lines_ee_gate_p2_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_lines_ee_gate_p2_srr1 */,
    UINT32_C(0xFFFFF442) /* ref:sc_lines_ee_gate_p2_dec */,
    UINT32_C(0x00010000) /* ref:sc_lines_ee_gate_p2_intsr */,
    UINT32_C(0x00000100) /* ref:sc_lines_ee_gate_p2_intmr */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p2_pending */,
    UINT32_C(0x00000001) /* ref:sc_lines_ee_gate_p2_ext */,
    UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p2_dectaken */};
static const pfact P_IDLE = {
    UINT32_C(0x00000040) /* ref:sc_lines_idle_p0_n */,
    UINT32_C(0x00008000) /* ref:sc_lines_idle_p0_msr */,
    UINT32_C(0x00000000) /* ref:sc_lines_idle_p0_srr0 */,
    UINT32_C(0x00000000) /* ref:sc_lines_idle_p0_srr1 */,
    UINT32_C(0xFFFFFFEF) /* ref:sc_lines_idle_p0_dec */,
    UINT32_C(0x00010000) /* ref:sc_lines_idle_p0_intsr */,
    UINT32_C(0x00000000) /* ref:sc_lines_idle_p0_intmr */,
    UINT32_C(0x00000000) /* ref:sc_lines_idle_p0_pending */,
    UINT32_C(0x00000000) /* ref:sc_lines_idle_p0_ext */,
    UINT32_C(0x00000000) /* ref:sc_lines_idle_p0_dectaken */};
static const pfact P_NOACK = {
    UINT32_C(0x00002856) /* ref:sc_lines_reentry_noack_p0_n */,
    UINT32_C(0x00008000) /* ref:sc_lines_reentry_noack_p0_msr */,
    UINT32_C(0x80003128) /* ref:sc_lines_reentry_noack_p0_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_lines_reentry_noack_p0_srr1 */,
    UINT32_C(0xFFFFF5EA) /* ref:sc_lines_reentry_noack_p0_dec */,
    UINT32_C(0x00010100) /* ref:sc_lines_reentry_noack_p0_intsr */,
    UINT32_C(0x00000100) /* ref:sc_lines_reentry_noack_p0_intmr */,
    UINT32_C(0x00000005) /* ref:sc_lines_reentry_noack_p0_pending */,
    UINT32_C(0x0000000A) /* ref:sc_lines_reentry_noack_p0_ext */,
    UINT32_C(0x00000000) /* ref:sc_lines_reentry_noack_p0_dectaken */};
static const pfact P_ACK = {
    UINT32_C(0x00002842) /* ref:sc_lines_reentry_ack_p0_n */,
    UINT32_C(0x00008000) /* ref:sc_lines_reentry_ack_p0_msr */,
    UINT32_C(0x80003128) /* ref:sc_lines_reentry_ack_p0_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_lines_reentry_ack_p0_srr1 */,
    UINT32_C(0xFFFFF5EF) /* ref:sc_lines_reentry_ack_p0_dec */,
    UINT32_C(0x00010000) /* ref:sc_lines_reentry_ack_p0_intsr */,
    UINT32_C(0x00000100) /* ref:sc_lines_reentry_ack_p0_intmr */,
    UINT32_C(0x00000000) /* ref:sc_lines_reentry_ack_p0_pending */,
    UINT32_C(0x00000001) /* ref:sc_lines_reentry_ack_p0_ext */,
    UINT32_C(0x00000000) /* ref:sc_lines_reentry_ack_p0_dectaken */};
static const pfact P_SPLIT_NOMINAL = {
    UINT32_C(0x000050E4) /* ref:sc_lines_split_nominal_p0_n */,
    UINT32_C(0x00008000) /* ref:sc_lines_split_nominal_p0_msr */,
    UINT32_C(0x80003134) /* ref:sc_lines_split_nominal_p0_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_lines_split_nominal_p0_srr1 */,
    0u /* the decrementer is compared between partitions only (clock-jump rebase is a seam rule) */,
    UINT32_C(0x00010000) /* ref:sc_lines_split_nominal_p0_intsr */,
    UINT32_C(0x00000100) /* ref:sc_lines_split_nominal_p0_intmr */,
    UINT32_C(0x00000000) /* ref:sc_lines_split_nominal_p0_pending */,
    UINT32_C(0x00000002) /* ref:sc_lines_split_nominal_p0_ext */,
    UINT32_C(0x00000000) /* ref:sc_lines_split_nominal_p0_dectaken */};
static const pfact P_SPLIT_REPROG = {
    UINT32_C(0x00296DF0) /* ref:sc_lines_split_reprogrammed_p0_n */,
    UINT32_C(0x00008000) /* ref:sc_lines_split_reprogrammed_p0_msr */,
    UINT32_C(0x80003144) /* ref:sc_lines_split_reprogrammed_p0_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_lines_split_reprogrammed_p0_srr1 */,
    0u /* the decrementer is compared between partitions only (clock-jump rebase is a seam rule) */,
    UINT32_C(0x00010000) /* ref:sc_lines_split_reprogrammed_p0_intsr */,
    UINT32_C(0x00000100) /* ref:sc_lines_split_reprogrammed_p0_intmr */,
    UINT32_C(0x00000000) /* ref:sc_lines_split_reprogrammed_p0_pending */,
    UINT32_C(0x00000002) /* ref:sc_lines_split_reprogrammed_p0_ext */,
    UINT32_C(0x00000000) /* ref:sc_lines_split_reprogrammed_p0_dectaken */};
#define IDLE_EXT UINT32_C(0x00000000) /* ref:sc_lines_idle_ext */
#define NOACK_EXT UINT32_C(0x0000000A) /* ref:sc_lines_reentry_noack_ext */
#define ACK_EXT UINT32_C(0x00000001) /* ref:sc_lines_reentry_ack_ext */
#define PRIO_RETIRED UINT32_C(0x00000010) /* ref:sc_dec_prio_guest_retired */
#define PRIO_EXT UINT32_C(0x00000002) /* ref:sc_dec_prio_guest_ext */
#define PRIO_DEC UINT32_C(0x00000001) /* ref:sc_dec_prio_guest_dec */
#define PRIO_D0_BEFORE UINT32_C(0x00000008) /* ref:sc_dec_prio_guest_d0_before */
#define PRIO_D1_BEFORE UINT32_C(0x0000000A) /* ref:sc_dec_prio_guest_d1_before */
#define PRIO_D2_BEFORE UINT32_C(0x0000000C) /* ref:sc_dec_prio_guest_d2_before */
#define SIGN_REFUSED_AT UINT32_C(0x00000002) /* ref:sc_dec_sign_refused_refused_at */
#define SIGN_MSR UINT32_C(0x00000000) /* ref:sc_dec_sign_refused_msr */
#define LATCH_DEC_CLOSED UINT32_C(0x7FFFFFFE) /* ref:dec_read_w2147483647_i8_n12 */
#define SPLIT_NOMINAL_RETIRED UINT32_C(0x000050E4) /* ref:sc_lines_split_nominal_retired */
#define SPLIT_NOMINAL_TICKS UINT32_C(0x0001150C) /* ref:sc_lines_split_nominal_ticks */
#define SPLIT_NOMINAL_EXT UINT32_C(0x00000002) /* ref:sc_lines_split_nominal_ext */
#define SPLIT_NOMINAL_JUMP_R UINT32_C(0x000028A0) /* ref:lines_jump_nominal_retired */
#define SPLIT_NOMINAL_JUMP_T UINT32_C(0x00009C40) /* ref:lines_jump_nominal_tick */
#define SPLIT_REPROG_RETIRED UINT32_C(0x00296DF0) /* ref:sc_lines_split_reprogrammed_retired */
#define SPLIT_REPROG_TICKS UINT32_C(0x007D7F94) /* ref:sc_lines_split_reprogrammed_ticks */
#define SPLIT_REPROG_EXT UINT32_C(0x00000002) /* ref:sc_lines_split_reprogrammed_ext */
#define SPLIT_REPROG_JUMP_R UINT32_C(0x00294DD4) /* ref:lines_jump_reprog_retired */
#define SPLIT_REPROG_JUMP_T UINT32_C(0x007D1F40) /* ref:lines_jump_reprog_tick */
/* END generated */

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

#define IMAGE_BYTES 2048u
#define MAX_WORDS ((IMAGE_BYTES - 256u) / 4u)
/* DOL image: header (256 bytes), a text section at ENTRY of the main words, then optional sections at the external and at the
 * decrementer vector. Returns the image size. */
static size_t dol_image(const row *main, const row *ext, const row *dec, uint8_t *bytes) {
    size_t off = 256;
    memset(bytes, 0, IMAGE_BYTES);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)main->n * 4);
    for (size_t i = 0; i < main->n; ++i) put(bytes + off + 4 * i, main->words[i]);
    off += main->n * 4;
    if (ext) {
        put(bytes + 0x04, (uint32_t)off); put(bytes + 0x4c, VEC_EXT); put(bytes + 0x94, (uint32_t)ext->n * 4);
        for (size_t i = 0; i < ext->n; ++i) put(bytes + off + 4 * i, ext->words[i]);
        off += ext->n * 4;
    }
    if (dec) {
        put(bytes + 0x08, (uint32_t)off); put(bytes + 0x50, VEC_DEC); put(bytes + 0x98, (uint32_t)dec->n * 4);
        for (size_t i = 0; i < dec->n; ++i) put(bytes + off + 4 * i, dec->words[i]);
        off += dec->n * 4;
    }
    put(bytes + 0xe0, ENTRY);
    return off;
}

/* An interrupt-profile machine from oracle rows. */
static int build_rows(const row *main, const row *ext, const row *dec, gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_DOL};
    CHECK(main->n + (ext ? ext->n : 0) + (dec ? dec->n : 0) <= MAX_WORDS);
    CHECK(gc_create_homebrew_ex(&options, bytes, dol_image(main, ext, dec, bytes), out) == GC_OK);
    return 0;
}

/* Any profile from literal words (synthetic through gc_create, the rest through the options constructor). */
static int build_words(const uint32_t *words, size_t count, gc_profile_id profile, gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    row r;
    CHECK(count > 0 && count <= 24u);
    r.name = "literal"; r.n = count;
    memset(r.words, 0, sizeof(r.words));
    memcpy(r.words, words, count * sizeof(words[0]));
    if (profile == GC_PROFILE_SYNTHETIC) {
        uint8_t small[256] = {0};
        for (size_t i = 0; i < count; ++i) put(small + 4 * i, words[i]);
        CHECK(gc_create(small, count * 4, out) == GC_OK);
        return 0;
    } else {
        const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
        CHECK(gc_create_homebrew_ex(&options, bytes, dol_image(&r, NULL, NULL, bytes), out) == GC_OK);
        return 0;
    }
}

static const gc_profile_id legacy_profiles[] = {GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI,
                                                GC_PROFILE_HOMEBREW_SI};

static int advance_exact(gc_machine *m, uint32_t n) {
    gc_progress pr;
    const gc_status status = gc_advance(m, n, &pr);
    if (status != GC_OK || pr.retired != n || pr.stop != GC_BUDGET_EXHAUSTED)
        fprintf(stderr, "advance %u: status %d retired %u stop %d pc %08X word %08X\n", (unsigned)n, (int)status,
                (unsigned)pr.retired, (int)pr.stop, (unsigned)pr.pc, (unsigned)pr.instruction);
    CHECK(status == GC_OK && pr.retired == n && pr.stop == GC_BUDGET_EXHAUSTED);
    return 0;
}

/* Run to the retired count `target` in calls of at most the budget limit; `pos` is the machine's retired count. */
static int run_to(gc_machine *m, uint32_t *pos, uint32_t target) {
    CHECK(target >= *pos);
    while (*pos < target) {
        uint32_t step = target - *pos;
        if (step > GC_MAX_BUDGET) step = GC_MAX_BUDGET;
        if (advance_exact(m, step)) return 1;
        *pos += step;
    }
    return 0;
}

/* The inspector read into a struct first filled with `fill` and given the size. */
static int read_state(const gc_machine *m, gc_interrupt_state *s, int fill) {
    memset(s, fill, sizeof(*s));
    s->struct_size = (uint32_t)sizeof(*s);
    CHECK(gc_read_interrupt_state(m, s) == GC_OK);
    return 0;
}

static uint32_t raw32(const void *base, size_t offset) {
    uint32_t v;
    memcpy(&v, (const unsigned char *)base + offset, sizeof(v));
    return v;
}

static uint64_t raw64(const void *base, size_t offset) {
    uint64_t v;
    memcpy(&v, (const unsigned char *)base + offset, sizeof(v));
    return v;
}

/* Everything observable of a machine outside the inspector: registers, guest time (where the profile has it), the private
 * hash and snapshot (which exist only on the interrupt profile). */
typedef struct { gc_registers regs; uint64_t hash, ticks; uint32_t snap[16]; } view;

static int observe(gc_machine *m, view *v) {
    gc_guest_time t;
    memset(v, 0, sizeof(*v));
    CHECK(gc_read_registers(m, &v->regs) == GC_OK);
    memset(&t, 0, sizeof(t)); t.struct_size = (uint32_t)sizeof(t);
    if (gc_read_guest_time(m, &t) == GC_OK) v->ticks = t.ticks;
    v->hash = gc_test_int_state_hash(m);
    (void)gc_test_int_snapshot(m, v->snap);
    return 0;
}

static int same_view(const view *a, const view *b) {
    return memcmp(&a->regs, &b->regs, sizeof(a->regs)) == 0 && a->hash == b->hash && a->ticks == b->ticks &&
           memcmp(a->snap, b->snap, sizeof(a->snap)) == 0;
}

/* The delivery rule on the inspector's own fields: the external bit equals a nonzero cause-and-mask intersection (the test
 * line is not used where this is called), the deliverable bit equals EE with a source present, the constant cause bit is set
 * and the mask is at most 14 bits wide. */
static int invariants(const gc_interrupt_state *s) {
    const int ext = (s->pi_intsr & s->pi_intmr) != 0;
    const int source = (s->pending & (BIT_EXTERNAL | BIT_DECREMENTER)) != 0;
    CHECK(((s->pending & BIT_EXTERNAL) != 0) == ext);
    CHECK(((s->pending & BIT_DELIVERABLE) != 0) == (((s->msr & MSR_EE) != 0) && source));
    CHECK((s->pi_intsr & PI_BIT16) != 0 && s->pi_intmr <= UINT32_C(0x3FFF));
    CHECK(s->pending <= (BIT_EXTERNAL | BIT_DECREMENTER | BIT_DELIVERABLE));
    return 0;
}

/* Read the inspector at the machine's current point (twice, with different fills, so a second read is shown to return the same
 * bytes), check that reading changed nothing else, and compare every field with the oracle's probe. `with_dec` selects whether the
 * decrementer is compared with the oracle. */
static int check_probe(gc_machine *m, const pfact *p, int with_dec) {
    gc_interrupt_state a, b;
    view before, after;
    CHECK(observe(m, &before) == 0);
    CHECK(read_state(m, &a, 0xA5) == 0 && read_state(m, &b, 0x5A) == 0);
    CHECK(memcmp(&a, &b, sizeof(a)) == 0);
    CHECK(observe(m, &after) == 0 && same_view(&before, &after));
    CHECK(a.struct_size == STATE_SIZE && a.flags == 0 && a.reserved == 0);
    CHECK(a.msr == p->msr && a.srr0 == p->srr0 && a.srr1 == p->srr1);
    if (with_dec) CHECK(a.dec == p->dec);
    CHECK(a.pi_intsr == p->intsr && a.pi_intmr == p->intmr && a.pending == p->pending);
    CHECK(a.taken_external == p->ext && a.taken_decrementer == p->dectaken);
    return 0;
}

/* ---- int_state_layout ------------------------------------------------------------------------------------------ */

static int int_state_layout(void) {
    gc_machine *m = NULL;
    uint32_t pos = 0;
    gc_interrupt_state a, b;
    CHECK(sizeof(gc_interrupt_state) == STATE_SIZE && STATE_SIZE == 10u * 4u + 2u * 8u);
    CHECK(offsetof(gc_interrupt_state, struct_size) == OFF_STRUCT_SIZE && offsetof(gc_interrupt_state, flags) == OFF_FLAGS);
    CHECK(offsetof(gc_interrupt_state, msr) == OFF_MSR && offsetof(gc_interrupt_state, srr0) == OFF_SRR0);
    CHECK(offsetof(gc_interrupt_state, srr1) == OFF_SRR1 && offsetof(gc_interrupt_state, dec) == OFF_DEC);
    CHECK(offsetof(gc_interrupt_state, pi_intsr) == OFF_INTSR && offsetof(gc_interrupt_state, pi_intmr) == OFF_INTMR);
    CHECK(offsetof(gc_interrupt_state, pending) == OFF_PENDING && offsetof(gc_interrupt_state, reserved) == OFF_RESERVED);
    CHECK(offsetof(gc_interrupt_state, taken_external) == OFF_TAKEN_EXT && offsetof(gc_interrupt_state, taken_decrementer) == OFF_TAKEN_DEC);
    CHECK(OFF_STRUCT_SIZE % 4u == 0 && OFF_FLAGS % 4u == 0 && OFF_MSR % 4u == 0 && OFF_SRR0 % 4u == 0 && OFF_SRR1 % 4u == 0);
    CHECK(OFF_DEC % 4u == 0 && OFF_INTSR % 4u == 0 && OFF_INTMR % 4u == 0 && OFF_PENDING % 4u == 0 && OFF_RESERVED % 4u == 0);
    CHECK(OFF_TAKEN_EXT % 8u == 0 && OFF_TAKEN_DEC % 8u == 0 && OFF_TAKEN_DEC + 8u == STATE_SIZE);
    CHECK(GC_INT_EXTERNAL_PENDING == BIT_EXTERNAL && GC_INT_DECREMENTER_PENDING == BIT_DECREMENTER && GC_INT_DELIVERABLE == BIT_DELIVERABLE);
    CHECK((BIT_EXTERNAL & BIT_DECREMENTER) == 0 && (BIT_EXTERNAL & BIT_DELIVERABLE) == 0 && (BIT_DECREMENTER & BIT_DELIVERABLE) == 0);
    /* The reset machine: two calls over differently filled buffers give the same 56 bytes, so every byte is written (the layout has
     * no padding), and the raw offsets carry the reset fields. */
    CHECK(build_rows(&R_SPLIT_MAIN, NULL, NULL, &m) == 0);
    CHECK(read_state(m, &a, 0xA5) == 0 && read_state(m, &b, 0x5A) == 0 && memcmp(&a, &b, sizeof(a)) == 0);
    CHECK(raw32(&a, OFF_STRUCT_SIZE) == STATE_SIZE && raw32(&a, OFF_FLAGS) == 0 && raw32(&a, OFF_RESERVED) == 0);
    CHECK(raw32(&a, OFF_MSR) == MSR_RESET && raw32(&a, OFF_SRR0) == 0 && raw32(&a, OFF_SRR1) == 0);
    CHECK(raw32(&a, OFF_DEC) == DEC_RESET && raw32(&a, OFF_INTSR) == PI_BIT16 && raw32(&a, OFF_INTMR) == PI_MASK_RESET);
    CHECK(raw32(&a, OFF_PENDING) == 0 && raw64(&a, OFF_TAKEN_EXT) == 0 && raw64(&a, OFF_TAKEN_DEC) == 0);
    gc_destroy(m); m = NULL;
    /* The VI scenario inside the handler (every field nonzero): the raw offsets carry the oracle's values. */
    CHECK(build_rows(&R_VI_MAIN, &R_VI_HANDLER, NULL, &m) == 0);
    CHECK(run_to(m, &pos, P_VI1.n) == 0);
    CHECK(read_state(m, &a, 0xA5) == 0 && read_state(m, &b, 0x5A) == 0 && memcmp(&a, &b, sizeof(a)) == 0);
    CHECK(raw32(&a, OFF_STRUCT_SIZE) == STATE_SIZE && raw32(&a, OFF_FLAGS) == 0 && raw32(&a, OFF_RESERVED) == 0);
    CHECK(raw32(&a, OFF_MSR) == P_VI1.msr && raw32(&a, OFF_SRR0) == P_VI1.srr0 && raw32(&a, OFF_SRR1) == P_VI1.srr1);
    CHECK(raw32(&a, OFF_DEC) == P_VI1.dec && raw32(&a, OFF_INTSR) == P_VI1.intsr && raw32(&a, OFF_INTMR) == P_VI1.intmr);
    CHECK(raw32(&a, OFF_PENDING) == P_VI1.pending);
    CHECK(raw64(&a, OFF_TAKEN_EXT) == P_VI1.ext && raw64(&a, OFF_TAKEN_DEC) == P_VI1.dectaken);
    CHECK(raw32(&a, OFF_TAKEN_EXT + 4u) == 0 && raw32(&a, OFF_TAKEN_DEC + 4u) == 0);
    gc_destroy(m);
    return 0;
}

/* ---- int_state_refusals ---------------------------------------------------------------------------------------- */

/* One refused call: the status, the caller's struct byte for byte as it was, and the machine unchanged (registers, guest time,
 * private hash and snapshot). */
static int refused(gc_machine *m, const gc_machine *call_machine, gc_interrupt_state *out, uint32_t size, int set_size, gc_status expect) {
    gc_interrupt_state ref;
    view before, after;
    memset(&before, 0, sizeof(before)); memset(&after, 0, sizeof(after));
    if (m) CHECK(observe(m, &before) == 0);
    memset(out, 0xA5, sizeof(*out));
    if (set_size) out->struct_size = size;
    ref = *out;
    CHECK(gc_read_interrupt_state(call_machine, out) == expect);
    CHECK(memcmp(out, &ref, sizeof(ref)) == 0);
    if (m) CHECK(observe(m, &after) == 0 && same_view(&before, &after));
    return 0;
}

static int int_state_refusals(void) {
    static const uint32_t nop[] = {UINT32_C(0x60000000)};
    static const uint32_t illegal[] = {UINT32_C(0x00000000)};
    static const uint32_t sizes[] = {0u, 1u, 4u, 8u, 52u, 55u, 57u, 60u, 64u, 112u, 0x10000u, 0x80000000u, UINT32_C(0xFFFFFFFF)};
    gc_machine *m = NULL;
    gc_interrupt_state s, ok;
    gc_progress pr;
    view before, after;
    CHECK(build_words(nop, 1, GC_PROFILE_HOMEBREW_INT, &m) == 0);
    /* NULL machine or out: invalid argument, whatever the other argument is. */
    CHECK(refused(NULL, NULL, &s, STATE_SIZE, 1, GC_INVALID_ARGUMENT) == 0);
    CHECK(gc_read_interrupt_state(m, NULL) == GC_INVALID_ARGUMENT);
    CHECK(gc_read_interrupt_state(NULL, NULL) == GC_INVALID_ARGUMENT);
    CHECK(observe(m, &before) == 0);
    /* Every size other than 56 on the interrupt profile (the named ones and every value up to 255), garbage fill elsewhere. */
    for (size_t i = 0; i < COUNT(sizes); ++i) CHECK(refused(m, m, &s, sizes[i], 1, GC_INVALID_ARGUMENT) == 0);
    for (uint32_t size = 0; size < 256u; ++size) {
        if (size == STATE_SIZE) continue;
        CHECK(refused(m, m, &s, size, 1, GC_INVALID_ARGUMENT) == 0);
    }
    /* The right size succeeds on the same machine, so the loop above refused the size and nothing else. */
    CHECK(read_state(m, &ok, 0xA5) == 0 && ok.struct_size == STATE_SIZE);
    CHECK(observe(m, &after) == 0 && same_view(&before, &after));
    gc_destroy(m); m = NULL;
    /* Every legacy profile: the capability answer comes first, with a garbage size field and with the right one; the machine is
     * unchanged. */
    for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
        CHECK(build_words(nop, 1, legacy_profiles[i], &m) == 0);
        CHECK(refused(m, m, &s, 0, 0, GC_UNSUPPORTED_CAPABILITY) == 0);
        CHECK(refused(m, m, &s, STATE_SIZE, 1, GC_UNSUPPORTED_CAPABILITY) == 0);
        CHECK(refused(m, m, &s, 0, 1, GC_UNSUPPORTED_CAPABILITY) == 0);
        CHECK(refused(m, m, &s, UINT32_C(0xFFFFFFFF), 1, GC_UNSUPPORTED_CAPABILITY) == 0);
        gc_destroy(m); m = NULL;
    }
    /* After a sticky stop the inspector is still legal and still read-only, and a refusal still changes nothing. */
    CHECK(build_words(illegal, 1, GC_PROFILE_HOMEBREW_INT, &m) == 0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0);
    CHECK(observe(m, &before) == 0);
    CHECK(read_state(m, &ok, 0xA5) == 0 && ok.msr == MSR_RESET && ok.taken_external == 0 && ok.taken_decrementer == 0);
    CHECK(refused(m, m, &s, 0, 1, GC_INVALID_ARGUMENT) == 0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0);
    CHECK(read_state(m, &s, 0x5A) == 0 && memcmp(&ok, &s, sizeof(ok)) == 0);
    CHECK(observe(m, &after) == 0 && same_view(&before, &after));
    gc_destroy(m);
    return 0;
}

/* ---- int_state_values ------------------------------------------------------------------------------------------ */

/* Each field of the struct moving by itself through the oracle's scenarios:
 *  - the reset machine: MSR 0, SRR 0, DEC 0xFFFFFFFF, cause with only the constant bit, mask 0, nothing pending, no entries;
 *  - vi_tracer: the EE store (MSR), the external line from the VI source with EE set (cause bit, mask, pending external and
 *    deliverable, the decrementer before any guest write), then inside the handler after the entry (SRR0, SRR1, MSR cleared,
 *    external pending and not deliverable), then after the acknowledge and the rfi (cause back to the constant bit);
 *  - dec_tracer: the decrementer entry taken (counter);
 *  - dec_latch: the decrementer request latched with EE clear (pending 2, not deliverable), the decrementer after a guest write
 *    against the oracle's closed form, and the same request deliverable with EE set (pending 6);
 *  - lines_ee_gate: the external line asserted with EE clear (pending 1), then deliverable (5), then served;
 *  - lines_idle: EE set and nothing asserting (pending 0, and the decrementer as time passed). */
static int int_state_values(void) {
    gc_machine *m = NULL;
    uint32_t pos = 0;
    gc_interrupt_state s;
    static const pfact reset = {0, 0, 0, 0, DEC_RESET, PI_BIT16, PI_MASK_RESET, 0, 0, 0};
    CHECK(build_rows(&R_SPLIT_MAIN, NULL, NULL, &m) == 0);
    CHECK(check_probe(m, &reset, 1) == 0);
    gc_destroy(m); m = NULL;
    CHECK(build_rows(&R_VI_MAIN, &R_VI_HANDLER, NULL, &m) == 0);
    CHECK(P_VI1.n == P_VI0.n + 1u && P_VI2.n > P_VI1.n);
    CHECK(run_to(m, &pos, P_VI0.n) == 0 && check_probe(m, &P_VI0, 1) == 0);
    CHECK(read_state(m, &s, 0xA5) == 0 && invariants(&s) == 0 && (s.pending & BIT_DELIVERABLE) != 0);
    CHECK(run_to(m, &pos, P_VI1.n) == 0 && check_probe(m, &P_VI1, 1) == 0);
    CHECK(read_state(m, &s, 0xA5) == 0 && invariants(&s) == 0 && (s.pending & BIT_DELIVERABLE) == 0 && (s.pending & BIT_EXTERNAL) != 0);
    CHECK(run_to(m, &pos, P_VI2.n) == 0 && check_probe(m, &P_VI2, 1) == 0);
    CHECK(P_VI2.dec < P_VI0.dec); /* model time passed between the probes, so the decrementer fell */
    gc_destroy(m); m = NULL; pos = 0;
    CHECK(build_rows(&R_DEC_MAIN, NULL, &R_DEC_HANDLER, &m) == 0);
    CHECK(run_to(m, &pos, P_DEC.n) == 0 && check_probe(m, &P_DEC, 1) == 0);
    gc_destroy(m); m = NULL; pos = 0;
    CHECK(build_rows(&R_DEC_LATCH_MAIN, NULL, &R_DEC_HANDLER, &m) == 0);
    CHECK(run_to(m, &pos, P_LATCH0.n) == 0 && check_probe(m, &P_LATCH0, 1) == 0);
    CHECK(read_state(m, &s, 0xA5) == 0 && invariants(&s) == 0 && (s.pending & BIT_DECREMENTER) != 0 && (s.pending & BIT_DELIVERABLE) == 0);
    CHECK(run_to(m, &pos, P_LATCH1.n) == 0 && check_probe(m, &P_LATCH1, 1) == 0);
    CHECK(read_state(m, &s, 0xA5) == 0 && invariants(&s) == 0 && (s.pending & BIT_DELIVERABLE) != 0);
    CHECK(s.dec == LATCH_DEC_CLOSED && P_LATCH1.dec == LATCH_DEC_CLOSED);
    gc_destroy(m); m = NULL; pos = 0;
    CHECK(build_rows(&R_EE_MAIN, &R_VI_HANDLER, NULL, &m) == 0);
    CHECK(run_to(m, &pos, P_EE0.n) == 0 && check_probe(m, &P_EE0, 1) == 0);
    CHECK(read_state(m, &s, 0xA5) == 0 && invariants(&s) == 0 && (s.pending & BIT_EXTERNAL) != 0 && (s.pending & BIT_DELIVERABLE) == 0);
    CHECK(run_to(m, &pos, P_EE1.n) == 0 && check_probe(m, &P_EE1, 1) == 0);
    CHECK(read_state(m, &s, 0xA5) == 0 && invariants(&s) == 0 && (s.pending & BIT_DELIVERABLE) != 0);
    CHECK(run_to(m, &pos, P_EE2.n) == 0 && check_probe(m, &P_EE2, 1) == 0);
    gc_destroy(m); m = NULL; pos = 0;
    CHECK(build_rows(&R_SPLIT_MAIN, NULL, NULL, &m) == 0);
    CHECK(run_to(m, &pos, P_IDLE.n) == 0 && check_probe(m, &P_IDLE, 1) == 0 && P_IDLE.ext == IDLE_EXT);
    gc_destroy(m);
    return 0;
}

/* ---- int_state_counters ---------------------------------------------------------------------------------------- */

/* Step a machine to `target` in calls of the sizes listed (cycled), reading the inspector after each call: both counters only
 * grow, the high words are zero, one call never takes more entries than it retired instructions (the retire-budget bound of a
 * storm), and the delivery-rule fields stay consistent. Returns through `prev` the last struct. */
static int watch_counters(gc_machine *m, uint32_t *pos, uint32_t target, gc_interrupt_state *prev) {
    static const uint32_t sizes[] = {GC_MAX_BUDGET, 13u, 1u, 997u, 3u};
    size_t i = 0;
    while (*pos < target) {
        gc_interrupt_state now;
        uint32_t step = sizes[i++ % COUNT(sizes)];
        if (step > target - *pos) step = target - *pos;
        CHECK(advance_exact(m, step) == 0);
        *pos += step;
        CHECK(read_state(m, &now, 0xA5) == 0 && invariants(&now) == 0);
        CHECK(now.taken_external >= prev->taken_external && now.taken_decrementer >= prev->taken_decrementer);
        CHECK(now.taken_external - prev->taken_external <= step && now.taken_decrementer - prev->taken_decrementer <= step);
        CHECK(raw32(&now, OFF_TAKEN_EXT + 4u) == 0 && raw32(&now, OFF_TAKEN_DEC + 4u) == 0);
        *prev = now;
    }
    return 0;
}

static int int_state_counters(void) {
    gc_machine *m = NULL;
    uint32_t pos = 0;
    gc_interrupt_state prev, s;
    gc_progress pr;
    /* A decrementer entry. */
    CHECK(build_rows(&R_DEC_MAIN, NULL, &R_DEC_HANDLER, &m) == 0);
    CHECK(read_state(m, &prev, 0xA5) == 0 && prev.taken_external == 0 && prev.taken_decrementer == 0);
    CHECK(watch_counters(m, &pos, P_DEC.n, &prev) == 0);
    CHECK(prev.taken_decrementer == P_DEC.dectaken && prev.taken_external == P_DEC.ext && P_DEC.dectaken == 1u);
    /* A reset clears both counters and the interrupt state (the machine runs the same program again to the same entry). */
    CHECK(gc_reset(m) == GC_OK && read_state(m, &s, 0xA5) == 0);
    CHECK(s.msr == MSR_RESET && s.srr0 == 0 && s.srr1 == 0 && s.dec == DEC_RESET && s.pi_intsr == PI_BIT16 && s.pi_intmr == PI_MASK_RESET);
    CHECK(s.pending == 0 && s.taken_external == 0 && s.taken_decrementer == 0);
    pos = 0; prev = s;
    CHECK(watch_counters(m, &pos, P_DEC.n, &prev) == 0 && check_probe(m, &P_DEC, 1) == 0);
    gc_destroy(m); m = NULL; pos = 0;
    /* A device-driven storm: the VI source is never acknowledged, so the handler (load, add, rfi) is entered again at every
     * return; the count at the oracle's instant is the oracle's, and the pending word says the source is still asserted. */
    CHECK(build_rows(&R_REENTRY_MAIN, &R_HANDLER_NOACK, NULL, &m) == 0);
    CHECK(read_state(m, &prev, 0xA5) == 0);
    CHECK(watch_counters(m, &pos, P_NOACK.n, &prev) == 0);
    CHECK(prev.taken_external == NOACK_EXT && prev.taken_decrementer == 0 && NOACK_EXT == P_NOACK.ext);
    CHECK(check_probe(m, &P_NOACK, 1) == 0);
    CHECK(gc_reset(m) == GC_OK && read_state(m, &s, 0xA5) == 0);
    CHECK(s.taken_external == 0 && s.taken_decrementer == 0 && s.pending == 0 && s.msr == MSR_RESET && s.pi_intmr == PI_MASK_RESET);
    CHECK(s.pi_intsr == PI_BIT16);
    gc_destroy(m); m = NULL; pos = 0;
    /* The acknowledging handler: exactly one entry. */
    CHECK(build_rows(&R_REENTRY_MAIN, &R_HANDLER_ACK, NULL, &m) == 0);
    CHECK(read_state(m, &prev, 0xA5) == 0);
    CHECK(watch_counters(m, &pos, P_ACK.n, &prev) == 0);
    CHECK(prev.taken_external == ACK_EXT && prev.taken_decrementer == 0 && ACK_EXT == P_ACK.ext);
    gc_destroy(m); m = NULL; pos = 0;
    /* Mixed external and decrementer entries (the oracle's priority scenario, the external line from the host test line): the
     * request latches at the deadline, the external line is raised at the deadline fetch (external first, the request stays
     * latched), dropped, raised again, dropped, and the held request is then taken. */
    CHECK(build_rows(&R_DEC_MAIN, &R_DEC_HANDLER, &R_DEC_HANDLER, &m) == 0);
    CHECK(read_state(m, &prev, 0xA5) == 0);
    CHECK(run_to(m, &pos, PRIO_D0_BEFORE) == 0 && read_state(m, &s, 0xA5) == 0);
    CHECK((s.pending & BIT_DECREMENTER) != 0 && s.taken_external == 0 && s.taken_decrementer == 0);
    CHECK(gc_test_int_set_line(m, 1) == 1 && read_state(m, &s, 0xA5) == 0 && (s.pending & BIT_EXTERNAL) != 0 && (s.pending & BIT_DELIVERABLE) != 0);
    CHECK(advance_exact(m, 1) == 0 && read_state(m, &s, 0xA5) == 0 && s.taken_external == 1 && s.taken_decrementer == 0);
    CHECK((s.pending & BIT_DECREMENTER) != 0); /* held, not cancelled */
    pos = PRIO_D0_BEFORE + 1u;
    CHECK(gc_test_int_set_line(m, 0) == 1 && advance_exact(m, 1) == 0);
    pos += 1u;
    CHECK(pos == PRIO_D1_BEFORE && read_state(m, &s, 0xA5) == 0 && s.taken_external == 1 && s.taken_decrementer == 0);
    CHECK(gc_test_int_set_line(m, 1) == 1 && advance_exact(m, 1) == 0 && read_state(m, &s, 0xA5) == 0);
    CHECK(s.taken_external == 2 && s.taken_decrementer == 0 && (s.pending & BIT_DECREMENTER) != 0);
    pos += 1u;
    CHECK(gc_test_int_set_line(m, 0) == 1 && advance_exact(m, 1) == 0);
    pos += 1u;
    CHECK(pos == PRIO_D2_BEFORE);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1);
    pos += 1u;
    CHECK(read_state(m, &s, 0xA5) == 0 && s.taken_decrementer == 1 && (s.pending & BIT_DECREMENTER) == 0);
    prev = s;
    CHECK(watch_counters(m, &pos, PRIO_RETIRED, &prev) == 0);
    CHECK(prev.taken_external == PRIO_EXT && prev.taken_decrementer == PRIO_DEC);
    CHECK(gc_reset(m) == GC_OK && read_state(m, &s, 0xA5) == 0 && s.taken_external == 0 && s.taken_decrementer == 0 && s.pending == 0);
    gc_destroy(m);
    return 0;
}

/* ---- int_state_consumers --------------------------------------------------------------------------------------- */

/* Consumer of record 1 (API-01): classify what a run did from two inspector structs. Idle: nothing taken and nothing
 * asserting; held: a source asserting with nothing taken (EE clear); serviced: one entry and nothing still deliverable; storm:
 * more than one entry, or a source still deliverable after an entry (an unacknowledged level source). Uses only the public
 * struct. */
typedef enum { RUN_IDLE, RUN_HELD, RUN_SERVICED, RUN_STORM } run_class;

static run_class classify_run(const gc_interrupt_state *before, const gc_interrupt_state *after) {
    const uint64_t taken = (after->taken_external - before->taken_external) + (after->taken_decrementer - before->taken_decrementer);
    const int open = (after->pending & (GC_INT_EXTERNAL_PENDING | GC_INT_DECREMENTER_PENDING)) != 0;
    if (taken == 0) return open ? RUN_HELD : RUN_IDLE;
    if (taken > 1 || (after->pending & GC_INT_DELIVERABLE)) return RUN_STORM;
    return RUN_SERVICED;
}

/* Consumer of record 2: a machine that has stopped at a refusal answers every further call with the same stop, nothing retired,
 * and the inspector (and the registers) stay identical before and after. Uses the inspector, gc_read_registers and gc_advance. */
static int watch_refusal(gc_machine *m) {
    gc_interrupt_state a, b;
    gc_registers ra, rb;
    gc_progress pr;
    CHECK(read_state(m, &a, 0xA5) == 0 && gc_read_registers(m, &ra) == GC_OK);
    for (unsigned round = 0; round < 3; ++round) {
        CHECK(gc_advance(m, round ? GC_MAX_BUDGET : 1u, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0);
        CHECK(read_state(m, &b, round % 2 ? 0x5A : 0xA5) == 0 && memcmp(&a, &b, sizeof(a)) == 0);
        CHECK(gc_read_registers(m, &rb) == GC_OK && memcmp(&ra, &rb, sizeof(ra)) == 0 && pr.pc == ra.pc);
    }
    return 0;
}

typedef struct { const row *main, *handler; const pfact *p; uint32_t retired, ticks, ext, jump_r, jump_t; } split_scn;

/* One run of a split scenario in calls of `cap` instructions (or, with cap 0, seeded random sizes in 1 to `density`); the clock
 * jump is a forced cut and is applied when the run stands on it. The result is the public inspector and the guest time. */
static int run_split(const split_scn *s, uint32_t cap, uint32_t density, uint32_t seed, gc_interrupt_state *out, uint64_t *ticks) {
    gc_machine *m = NULL;
    gc_guest_time t;
    uint32_t pos = 0;
    int jumped = 0;
    CHECK(build_rows(s->main, s->handler, NULL, &m) == 0);
    while (pos < s->retired) {
        uint32_t next;
        if (cap) next = pos + cap;
        else { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; next = pos + 1u + seed % density; }
        if (next > s->retired) next = s->retired;
        if (!jumped && pos < s->jump_r && next > s->jump_r) next = s->jump_r;
        if (next - pos > GC_MAX_BUDGET) next = pos + GC_MAX_BUDGET;
        if (advance_exact(m, next - pos)) { gc_destroy(m); return 1; }
        pos = next;
        if (!jumped && pos == s->jump_r) {
            if (!gc_test_time_set_ticks(m, s->jump_t)) { gc_destroy(m); return 1; }
            jumped = 1;
        }
    }
    CHECK(jumped);
    memset(&t, 0, sizeof(t)); t.struct_size = (uint32_t)sizeof(t);
    if (read_state(m, out, 0xA5) || gc_read_guest_time(m, &t) != GC_OK) { gc_destroy(m); return 1; }
    *ticks = t.ticks;
    gc_destroy(m);
    return 0;
}

/* Consumer of record 3: the inspector structs of a single-call run and of the one-instruction, 17-instruction, 4096-instruction
 * and seeded random partitions of one scenario are identical, and equal to the oracle's tagged outputs (the decrementer only
 * between partitions, see the header). */
static int compare_partitions(const split_scn *s) {
    static const uint32_t caps[] = {1u, 17u, 4096u, 1000u};
    gc_interrupt_state whole, other;
    uint64_t whole_ticks;
    CHECK(s->p->n == s->retired && s->p->ext == s->ext);
    CHECK(run_split(s, GC_MAX_BUDGET, 0, 0, &whole, &whole_ticks) == 0);
    CHECK(whole.struct_size == STATE_SIZE && whole.flags == 0 && whole.reserved == 0 && invariants(&whole) == 0);
    CHECK(whole.msr == s->p->msr && whole.srr0 == s->p->srr0 && whole.srr1 == s->p->srr1);
    CHECK(whole.pi_intsr == s->p->intsr && whole.pi_intmr == s->p->intmr && whole.pending == s->p->pending);
    CHECK(whole.taken_external == s->ext && whole.taken_decrementer == 0 && whole_ticks == s->ticks);
    for (size_t i = 0; i < COUNT(caps); ++i) {
        uint64_t t;
        CHECK(run_split(s, caps[i], 0, 0, &other, &t) == 0);
        CHECK(memcmp(&whole, &other, sizeof(whole)) == 0 && t == whole_ticks);
    }
    for (unsigned round = 0; round < 2; ++round) {
        uint64_t t;
        CHECK(run_split(s, 0, round ? 4096u : 300u, UINT32_C(0x9E3779B9) + 0x01000193u * (round + 1u), &other, &t) == 0);
        CHECK(memcmp(&whole, &other, sizeof(whole)) == 0 && t == whole_ticks);
    }
    return 0;
}

static int int_state_consumers(void) {
    typedef struct { const row *main, *handler; uint32_t n; run_class expected; const pfact *p; uint32_t ext; } cls;
    const cls cases[] = {
        {&R_SPLIT_MAIN, NULL, P_IDLE.n, RUN_IDLE, &P_IDLE, IDLE_EXT},
        {&R_EE_MAIN, &R_VI_HANDLER, P_EE0.n, RUN_HELD, &P_EE0, 0},
        {&R_VI_MAIN, &R_VI_HANDLER, P_VI1.n, RUN_SERVICED, &P_VI1, P_VI1.ext},
        {&R_REENTRY_MAIN, &R_HANDLER_ACK, P_ACK.n, RUN_SERVICED, &P_ACK, ACK_EXT},
        {&R_REENTRY_MAIN, &R_HANDLER_NOACK, P_NOACK.n, RUN_STORM, &P_NOACK, NOACK_EXT},
    };
    const split_scn splits[] = {
        {&R_SPLIT_NOMINAL_MAIN, &R_SPLIT_NOMINAL_HANDLER, &P_SPLIT_NOMINAL, SPLIT_NOMINAL_RETIRED, SPLIT_NOMINAL_TICKS, SPLIT_NOMINAL_EXT,
         SPLIT_NOMINAL_JUMP_R, SPLIT_NOMINAL_JUMP_T},
        {&R_SPLIT_REPROG_MAIN, &R_SPLIT_REPROG_HANDLER, &P_SPLIT_REPROG, SPLIT_REPROG_RETIRED, SPLIT_REPROG_TICKS, SPLIT_REPROG_EXT,
         SPLIT_REPROG_JUMP_R, SPLIT_REPROG_JUMP_T},
    };
    gc_machine *m = NULL;
    gc_progress pr;
    gc_interrupt_state first, last;
    /* classify_run against the oracle's idle, held, serviced (in handler and acknowledged) and unacknowledged-storm runs. */
    for (size_t i = 0; i < COUNT(cases); ++i) {
        uint32_t pos = 0;
        CHECK(build_rows(cases[i].main, cases[i].handler, NULL, &m) == 0);
        CHECK(read_state(m, &first, 0xA5) == 0 && classify_run(&first, &first) == RUN_IDLE);
        CHECK(run_to(m, &pos, cases[i].n) == 0 && read_state(m, &last, 0xA5) == 0);
        CHECK(classify_run(&first, &last) == cases[i].expected);
        CHECK(last.taken_external == cases[i].ext && cases[i].ext == cases[i].p->ext && last.pending == cases[i].p->pending);
        gc_destroy(m); m = NULL;
    }
    /* watch_refusal on three kinds of refusal: the decrementer sign bit, a machine status value with a refused bit, an
     * illegal word. Each leaves the oracle's state (the reset machine status, nothing taken). */
    CHECK(build_rows(&R_DEC_SIGN_MAIN, NULL, NULL, &m) == 0);
    {
        uint32_t pos = 0;
        CHECK(run_to(m, &pos, SIGN_REFUSED_AT) == 0 && read_state(m, &first, 0xA5) == 0);
        CHECK(first.msr == SIGN_MSR && first.dec == DEC_RESET && first.taken_decrementer == 0);
        CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0);
        CHECK(watch_refusal(m) == 0 && read_state(m, &last, 0xA5) == 0 && memcmp(&first, &last, sizeof(first)) == 0);
    }
    gc_destroy(m); m = NULL;
    CHECK(build_rows(&R_REFUSE_PR, NULL, NULL, &m) == 0);
    {
        uint32_t pos = 0;
        CHECK(run_to(m, &pos, (uint32_t)R_REFUSE_PR.n - 1u) == 0 && read_state(m, &first, 0xA5) == 0);
        CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0);
        CHECK(watch_refusal(m) == 0 && read_state(m, &last, 0xA5) == 0 && memcmp(&first, &last, sizeof(first)) == 0);
        CHECK(last.msr == MSR_RESET && last.taken_external == 0 && last.taken_decrementer == 0);
    }
    gc_destroy(m); m = NULL;
    {
        static const uint32_t illegal[] = {UINT32_C(0x00000000)};
        CHECK(build_words(illegal, 1, GC_PROFILE_HOMEBREW_INT, &m) == 0);
        CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0);
        CHECK(watch_refusal(m) == 0);
        gc_destroy(m); m = NULL;
    }
    /* compare_partitions on the oracle's nominal and reprogrammed two-source scenarios with one clock jump each. */
    for (size_t i = 0; i < COUNT(splits); ++i) CHECK(compare_partitions(&splits[i]) == 0);
    return 0;
}

/* ---- control --------------------------------------------------------------------------------------------------- */

/* Negative control (enrolled in the canonical gate): the saved SRR0 read inside the VI handler is compared with the oracle's value
 * plus one, a deliberately wrong expectation, so the process must fail with exit status 42, one marker line on stderr and empty
 * stdout; a harness that reported success here would prove nothing. */
static int wrong_result(void) {
    gc_machine *m = NULL;
    gc_interrupt_state s;
    uint32_t pos = 0;
    active = "wrong_result";
    CHECK(build_rows(&R_VI_MAIN, &R_VI_HANDLER, NULL, &m) == 0);
    CHECK(run_to(m, &pos, P_VI1.n) == 0 && read_state(m, &s, 0xA5) == 0);
    ++checks;
    if (s.srr0 != P_VI1.srr0 + 1u) {
        fprintf(stderr, "EXPECTED_INT_STATE_WRONG_RESULT observed=%u expected=%u\n", (unsigned)s.srr0, (unsigned)(P_VI1.srr0 + 1u));
        gc_destroy(m);
        return 42;
    }
    gc_destroy(m);
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"int_state_layout", int_state_layout},
        {"int_state_refusals", int_state_refusals},
        {"int_state_values", int_state_values},
        {"int_state_counters", int_state_counters},
        {"int_state_consumers", int_state_consumers},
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

