/* CPU-03 delivery rules (stage 19d) for the homebrew-int-1 profile: EE gating, SRR0 as the next instruction in program
 * order, the entry masks, zero entry cost, the level re-entry rule, the storm bound at each call, terminal states, the
 * sticky host-stop contract of every other fault, and a fault in vector content.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through gc_create_homebrew_ex. The
 * external line is raised and dropped only through the private seam between calls (src/test_int.h), at the retired
 * count the oracle names. The seams and the interrupt state hash exist only in the allocation-test variant of the
 * library, which this test links without defining its allocation macro.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a colon and
 * an id, with one tag per id. Each guest word row is a name string followed by a braced word list and is checked as a
 * whole. Every expected delivery index, SRR0, SRR1, MSR after entry, final pc and counter below is an oracle scenario
 * output from tools/irq_reference.py (the generated block carries one tag per value and the line events that the
 * scenario feeds); no expected value is computed from emulator output. The oracle derives every tagged value and every
 * row from the manual tables and from the delivery rules written as an algorithm; it shares no code with src/ and never
 * runs the emulator. When a derived value and a literal disagree, find which one is wrong from the tables; do not edit
 * either side to match the other. The command lines
 *
 *     python3 -I tools/irq_reference.py --check tests/int_delivery_api.c
 *     python3 -I tools/irq_reference.py --self-test
 *
 * Every rule here is spec-derived, hardware-unverified; the manuals describe the 750 family, not the console
 * processor, so this proves rule-following, not hardware accuracy.
 *
 * Call-boundary rule: a call that ends exactly before a delivery leaves the pc at the instruction preceding entry;
 * entry happens at the first fetch of the next call. The cases that cut a run at every possible call boundary prove
 * that the final machine state does not depend on where the cuts fall.
 */
#include "gamecubicle/gamecubicle.h"
#include "interrupt.h"
#include "test_int.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)

static unsigned checks;
static const char *active = "int_delivery";

/* Derived masks, tied to the macros of src/interrupt.h at compile time. */
_Static_assert(GC_MSR_ENTRY_CLEAR == UINT32_C(0x0004EF36) /* ref:msr_entry_clear */, "entry clear mask");
_Static_assert(GC_SRR1_ENTRY_MASK == UINT32_C(0x87C0FFFF) /* ref:srr1_entry_mask */, "SRR1 entry mask");

/* MSR bit values (IBM numbering, from the oracle's table) and the class mask. */
#define MSR_EE UINT32_C(0x00008000) /* ref:msr_ee */
#define MSR_FP UINT32_C(0x00002000) /* ref:msr_fp */
#define MSR_ME UINT32_C(0x00001000) /* ref:msr_me */
#define MSR_FE0 UINT32_C(0x00000800) /* ref:msr_fe0 */
#define MSR_FE1 UINT32_C(0x00000100) /* ref:msr_fe1 */
#define MSR_IR UINT32_C(0x00000020) /* ref:msr_ir */
#define MSR_DR UINT32_C(0x00000010) /* ref:msr_dr */
#define MSR_PM UINT32_C(0x00000004) /* ref:msr_pm */
#define MSR_RI UINT32_C(0x00000002) /* ref:msr_ri */
#define MSR_STORABLE UINT32_C(0x0000B936) /* ref:msr_storable_mask */
_Static_assert(MSR_STORABLE == (MSR_EE | MSR_FP | MSR_ME | MSR_FE0 | MSR_FE1 | MSR_IR | MSR_DR | MSR_PM | MSR_RI),
               "storable class is EE plus the stored-inert bits");
/* The model clock: three ticks per retired instruction, zero ticks per entry. */
#define K_TICKS 3u /* ref:ticks_per_retired */
#define ENTRY_TICKS 0u /* ref:entry_ticks */
/* The two exception vectors; only the external one is taken in this stage. */
#define VEC_EXT UINT32_C(0x80000500) /* ref:vec_ext */
#define VEC_DEC UINT32_C(0x80000900) /* ref:vec_dec */
_Static_assert(VEC_EXT != VEC_DEC, "two vectors");

/* Tagged words. */
#define W_LIS_R3 UINT32_C(0x3C600000) /* ref:w_lis_r3_i0 */
#define W_ORI_R3 UINT32_C(0x60630000) /* ref:w_ori_r3_r3_i0 */
#define W_MTMSR_R3 UINT32_C(0x7C600124) /* ref:w_mtmsr_r3 */
#define W_NOP UINT32_C(0x60000000) /* ref:w_nop */
#define W_SC UINT32_C(0x44000002) /* ref:w_sc */
#define W_LIS_R5_FAR UINT32_C(0x3CA01000) /* ref:w_lis_r5_i4096 */
#define W_LWZ_R4_R5 UINT32_C(0x80850000) /* ref:w_lwz_r4_i0_r5 */
#define W_B_FAR UINT32_C(0x49FFF000) /* ref:w_b_x1fff000 */
/* An arbitrary word outside the implemented set (primary opcode 63); not a spec fact. */
#define W_ILLEGAL UINT32_C(0xFFFFFFFF)

typedef struct { uint32_t at, level; } lev;
typedef struct { const char *name; uint32_t words[8]; size_t n; } row;
typedef struct { uint32_t before, srr0, srr1, msr; } dfact;
typedef struct {
    uint32_t deliveries, retired, ticks, msr, srr0, srr1, pc, ext;
    dfact d[4];
} fact;
typedef struct {
    const row *main, *handler;
    const lev *lines; size_t nlines;
    const fact *f;
    int msr_probe; /* the handler's first instruction leaves the MSR alone, so MSR after entry is observable */
} scn;


/* BEGIN generated from tools/irq_reference.py (rows, line events and scenario outputs); never edit by hand */
static const row R_INT_TRACER_MAIN = {"int_tracer_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 8};
static const row R_INT_TRACER_HANDLER = {"int_tracer_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 2};
static const row R_INT_DLV_EE_GATE = {"int_dlv_ee_gate", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x60000000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 6};
static const row R_INT_DLV_EE_CLEAR = {"int_dlv_ee_clear", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38600000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 8};
static const row R_INT_DLV_SRR0_B = {"int_dlv_srr0_b", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000034)}, 4};
static const row R_INT_DLV_SRR0_BDNZ = {"int_dlv_srr0_bdnz", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38800002), UINT32_C(0x7C8903A6), UINT32_C(0x4200002C)}, 6};
static const row R_INT_DLV_SRR0_BLR = {"int_dlv_srr0_blr", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x3C808000), UINT32_C(0x60843140), UINT32_C(0x7C8803A6), UINT32_C(0x4E800020)}, 7};
static const row R_INT_DLV_MAIN_EE = {"int_dlv_main_ee", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 6};
static const row R_INT_DLV_HANDLER_NOPS = {"int_dlv_handler_nops", {UINT32_C(0x60000000), UINT32_C(0x60000000)}, 2};
static const row R_INT_DLV_HANDLER_RFI = {"int_dlv_handler_rfi", {UINT32_C(0x4C000064)}, 1};
static const row R_INT_DLV_HANDLER_CLEAR = {"int_dlv_handler_clear", {UINT32_C(0x38800000), UINT32_C(0x7C9B03A6), UINT32_C(0x4C000064)}, 3};
static const lev L_TRACER[] = {{3, 1}, {4, 0}};
static const lev L_EE_GATE[] = {{0, 1}};
static const lev L_EE_VANISH[] = {{0, 1}, {2, 0}};
static const lev L_EE_CLEAR[] = {{6, 1}};
static const lev L_SRR0_B[] = {{4, 1}};
static const lev L_SRR0_BDNZ[] = {{6, 1}};
static const lev L_SRR0_BLR[] = {{7, 1}};
static const lev L_STORM3[] = {{0, 1}};
static const lev L_REENTRY3[] = {{0, 1}};
static const lev L_VFAULT[] = {{0, 1}};
static const lev L_RFI_CLEAR[] = {{3, 1}};
static const lev L_EMASK_EE[] = {{3, 1}};
static const lev L_EMASK_IR[] = {{3, 1}};
static const lev L_EMASK_DR[] = {{3, 1}};
static const lev L_EMASK_FP[] = {{3, 1}};
static const lev L_EMASK_ME[] = {{3, 1}};
static const lev L_EMASK_FE0[] = {{3, 1}};
static const lev L_EMASK_FE1[] = {{3, 1}};
static const lev L_EMASK_PM[] = {{3, 1}};
static const lev L_EMASK_RI[] = {{3, 1}};
static const lev L_EMASK_ALL[] = {{3, 1}};
static const fact F_TRACER = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_tracer_deliveries */,
    .retired = UINT32_C(0x00000006) /* ref:sc_tracer_retired */,
    .ticks = UINT32_C(0x00000012) /* ref:sc_tracer_ticks */,
    .msr = UINT32_C(0x00008000) /* ref:sc_tracer_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_tracer_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_tracer_srr1 */,
    .pc = UINT32_C(0x80003110) /* ref:sc_tracer_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_tracer_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_tracer_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_tracer_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_tracer_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_tracer_d0_msr */,
};
static const fact F_EE_GATE = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_ee_gate_deliveries */,
    .retired = UINT32_C(0x00000006) /* ref:sc_ee_gate_retired */,
    .ticks = UINT32_C(0x00000012) /* ref:sc_ee_gate_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_ee_gate_msr */,
    .srr0 = UINT32_C(0x80003110) /* ref:sc_ee_gate_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_ee_gate_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_ee_gate_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_ee_gate_ext */,
    .d[0].before = UINT32_C(0x00000004) /* ref:sc_ee_gate_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003110) /* ref:sc_ee_gate_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_ee_gate_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_ee_gate_d0_msr */,
};
static const fact F_EE_VANISH = {
    .deliveries = UINT32_C(0x00000000) /* ref:sc_ee_vanish_deliveries */,
    .retired = UINT32_C(0x00000006) /* ref:sc_ee_vanish_retired */,
    .ticks = UINT32_C(0x00000012) /* ref:sc_ee_vanish_ticks */,
    .msr = UINT32_C(0x00008000) /* ref:sc_ee_vanish_msr */,
    .srr0 = UINT32_C(0x00000000) /* ref:sc_ee_vanish_srr0 */,
    .srr1 = UINT32_C(0x00000000) /* ref:sc_ee_vanish_srr1 */,
    .pc = UINT32_C(0x80003118) /* ref:sc_ee_vanish_pc */,
    .ext = UINT32_C(0x00000000) /* ref:sc_ee_vanish_ext */,
};
static const fact F_EE_CLEAR = {
    .deliveries = UINT32_C(0x00000000) /* ref:sc_ee_clear_deliveries */,
    .retired = UINT32_C(0x00000008) /* ref:sc_ee_clear_retired */,
    .ticks = UINT32_C(0x00000018) /* ref:sc_ee_clear_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_ee_clear_msr */,
    .srr0 = UINT32_C(0x00000000) /* ref:sc_ee_clear_srr0 */,
    .srr1 = UINT32_C(0x00000000) /* ref:sc_ee_clear_srr1 */,
    .pc = UINT32_C(0x80003120) /* ref:sc_ee_clear_pc */,
    .ext = UINT32_C(0x00000000) /* ref:sc_ee_clear_ext */,
};
static const fact F_SRR0_B = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_srr0_b_deliveries */,
    .retired = UINT32_C(0x00000006) /* ref:sc_srr0_b_retired */,
    .ticks = UINT32_C(0x00000012) /* ref:sc_srr0_b_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_srr0_b_msr */,
    .srr0 = UINT32_C(0x80003140) /* ref:sc_srr0_b_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_srr0_b_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_srr0_b_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_srr0_b_ext */,
    .d[0].before = UINT32_C(0x00000004) /* ref:sc_srr0_b_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003140) /* ref:sc_srr0_b_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_srr0_b_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_srr0_b_d0_msr */,
};
static const fact F_SRR0_BDNZ = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_srr0_bdnz_deliveries */,
    .retired = UINT32_C(0x00000008) /* ref:sc_srr0_bdnz_retired */,
    .ticks = UINT32_C(0x00000018) /* ref:sc_srr0_bdnz_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_srr0_bdnz_msr */,
    .srr0 = UINT32_C(0x80003140) /* ref:sc_srr0_bdnz_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_srr0_bdnz_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_srr0_bdnz_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_srr0_bdnz_ext */,
    .d[0].before = UINT32_C(0x00000006) /* ref:sc_srr0_bdnz_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003140) /* ref:sc_srr0_bdnz_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_srr0_bdnz_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_srr0_bdnz_d0_msr */,
};
static const fact F_SRR0_BLR = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_srr0_blr_deliveries */,
    .retired = UINT32_C(0x00000009) /* ref:sc_srr0_blr_retired */,
    .ticks = UINT32_C(0x0000001B) /* ref:sc_srr0_blr_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_srr0_blr_msr */,
    .srr0 = UINT32_C(0x80003140) /* ref:sc_srr0_blr_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_srr0_blr_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_srr0_blr_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_srr0_blr_ext */,
    .d[0].before = UINT32_C(0x00000007) /* ref:sc_srr0_blr_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003140) /* ref:sc_srr0_blr_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_srr0_blr_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_srr0_blr_d0_msr */,
};
static const fact F_STORM3 = {
    .deliveries = UINT32_C(0x0000003D) /* ref:sc_storm3_deliveries */,
    .retired = UINT32_C(0x00000040) /* ref:sc_storm3_retired */,
    .ticks = UINT32_C(0x000000C0) /* ref:sc_storm3_ticks */,
    .msr = UINT32_C(0x00008000) /* ref:sc_storm3_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_storm3_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_storm3_srr1 */,
    .pc = UINT32_C(0x8000310C) /* ref:sc_storm3_pc */,
    .ext = UINT32_C(0x0000003D) /* ref:sc_storm3_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_storm3_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_storm3_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_storm3_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_storm3_d0_msr */,
    .d[1].before = UINT32_C(0x00000004) /* ref:sc_storm3_d1_before */,
    .d[1].srr0 = UINT32_C(0x8000310C) /* ref:sc_storm3_d1_srr0 */,
    .d[1].srr1 = UINT32_C(0x00008000) /* ref:sc_storm3_d1_srr1 */,
    .d[1].msr = UINT32_C(0x00000000) /* ref:sc_storm3_d1_msr */,
    .d[2].before = UINT32_C(0x00000005) /* ref:sc_storm3_d2_before */,
    .d[2].srr0 = UINT32_C(0x8000310C) /* ref:sc_storm3_d2_srr0 */,
    .d[2].srr1 = UINT32_C(0x00008000) /* ref:sc_storm3_d2_srr1 */,
    .d[2].msr = UINT32_C(0x00000000) /* ref:sc_storm3_d2_msr */,
    .d[3].before = UINT32_C(0x00000006) /* ref:sc_storm3_d3_before */,
    .d[3].srr0 = UINT32_C(0x8000310C) /* ref:sc_storm3_d3_srr0 */,
    .d[3].srr1 = UINT32_C(0x00008000) /* ref:sc_storm3_d3_srr1 */,
    .d[3].msr = UINT32_C(0x00000000) /* ref:sc_storm3_d3_msr */,
};
static const fact F_REENTRY3 = {
    .deliveries = UINT32_C(0x00000004) /* ref:sc_reentry3_deliveries */,
    .retired = UINT32_C(0x00000007) /* ref:sc_reentry3_retired */,
    .ticks = UINT32_C(0x00000015) /* ref:sc_reentry3_ticks */,
    .msr = UINT32_C(0x00008000) /* ref:sc_reentry3_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_reentry3_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_reentry3_srr1 */,
    .pc = UINT32_C(0x8000310C) /* ref:sc_reentry3_pc */,
    .ext = UINT32_C(0x00000004) /* ref:sc_reentry3_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_reentry3_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_reentry3_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_reentry3_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_reentry3_d0_msr */,
    .d[1].before = UINT32_C(0x00000004) /* ref:sc_reentry3_d1_before */,
    .d[1].srr0 = UINT32_C(0x8000310C) /* ref:sc_reentry3_d1_srr0 */,
    .d[1].srr1 = UINT32_C(0x00008000) /* ref:sc_reentry3_d1_srr1 */,
    .d[1].msr = UINT32_C(0x00000000) /* ref:sc_reentry3_d1_msr */,
    .d[2].before = UINT32_C(0x00000005) /* ref:sc_reentry3_d2_before */,
    .d[2].srr0 = UINT32_C(0x8000310C) /* ref:sc_reentry3_d2_srr0 */,
    .d[2].srr1 = UINT32_C(0x00008000) /* ref:sc_reentry3_d2_srr1 */,
    .d[2].msr = UINT32_C(0x00000000) /* ref:sc_reentry3_d2_msr */,
    .d[3].before = UINT32_C(0x00000006) /* ref:sc_reentry3_d3_before */,
    .d[3].srr0 = UINT32_C(0x8000310C) /* ref:sc_reentry3_d3_srr0 */,
    .d[3].srr1 = UINT32_C(0x00008000) /* ref:sc_reentry3_d3_srr1 */,
    .d[3].msr = UINT32_C(0x00000000) /* ref:sc_reentry3_d3_msr */,
};
static const fact F_VFAULT = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_vfault_deliveries */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_vfault_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_vfault_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_vfault_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_vfault_d0_msr */,
};
static const fact F_RFI_CLEAR = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_rfi_clear_deliveries */,
    .retired = UINT32_C(0x00000008) /* ref:sc_rfi_clear_retired */,
    .ticks = UINT32_C(0x00000018) /* ref:sc_rfi_clear_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_rfi_clear_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_rfi_clear_srr0 */,
    .srr1 = UINT32_C(0x00000000) /* ref:sc_rfi_clear_srr1 */,
    .pc = UINT32_C(0x80003114) /* ref:sc_rfi_clear_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_rfi_clear_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_rfi_clear_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_rfi_clear_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_rfi_clear_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_rfi_clear_d0_msr */,
};
static const fact F_EMASK_EE = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_emask_ee_deliveries */,
    .retired = UINT32_C(0x00000005) /* ref:sc_emask_ee_retired */,
    .ticks = UINT32_C(0x0000000F) /* ref:sc_emask_ee_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_emask_ee_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_ee_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_emask_ee_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_emask_ee_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_emask_ee_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_emask_ee_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_ee_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_emask_ee_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_emask_ee_d0_msr */,
};
static const fact F_EMASK_IR = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_emask_ir_deliveries */,
    .retired = UINT32_C(0x00000005) /* ref:sc_emask_ir_retired */,
    .ticks = UINT32_C(0x0000000F) /* ref:sc_emask_ir_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_emask_ir_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_ir_srr0 */,
    .srr1 = UINT32_C(0x00008020) /* ref:sc_emask_ir_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_emask_ir_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_emask_ir_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_emask_ir_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_ir_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008020) /* ref:sc_emask_ir_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_emask_ir_d0_msr */,
};
static const fact F_EMASK_DR = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_emask_dr_deliveries */,
    .retired = UINT32_C(0x00000005) /* ref:sc_emask_dr_retired */,
    .ticks = UINT32_C(0x0000000F) /* ref:sc_emask_dr_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_emask_dr_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_dr_srr0 */,
    .srr1 = UINT32_C(0x00008010) /* ref:sc_emask_dr_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_emask_dr_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_emask_dr_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_emask_dr_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_dr_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008010) /* ref:sc_emask_dr_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_emask_dr_d0_msr */,
};
static const fact F_EMASK_FP = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_emask_fp_deliveries */,
    .retired = UINT32_C(0x00000005) /* ref:sc_emask_fp_retired */,
    .ticks = UINT32_C(0x0000000F) /* ref:sc_emask_fp_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_emask_fp_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_fp_srr0 */,
    .srr1 = UINT32_C(0x0000A000) /* ref:sc_emask_fp_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_emask_fp_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_emask_fp_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_emask_fp_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_fp_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x0000A000) /* ref:sc_emask_fp_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_emask_fp_d0_msr */,
};
static const fact F_EMASK_ME = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_emask_me_deliveries */,
    .retired = UINT32_C(0x00000005) /* ref:sc_emask_me_retired */,
    .ticks = UINT32_C(0x0000000F) /* ref:sc_emask_me_ticks */,
    .msr = UINT32_C(0x00001000) /* ref:sc_emask_me_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_me_srr0 */,
    .srr1 = UINT32_C(0x00009000) /* ref:sc_emask_me_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_emask_me_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_emask_me_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_emask_me_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_me_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00009000) /* ref:sc_emask_me_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00001000) /* ref:sc_emask_me_d0_msr */,
};
static const fact F_EMASK_FE0 = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_emask_fe0_deliveries */,
    .retired = UINT32_C(0x00000005) /* ref:sc_emask_fe0_retired */,
    .ticks = UINT32_C(0x0000000F) /* ref:sc_emask_fe0_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_emask_fe0_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_fe0_srr0 */,
    .srr1 = UINT32_C(0x00008800) /* ref:sc_emask_fe0_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_emask_fe0_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_emask_fe0_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_emask_fe0_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_fe0_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008800) /* ref:sc_emask_fe0_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_emask_fe0_d0_msr */,
};
static const fact F_EMASK_FE1 = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_emask_fe1_deliveries */,
    .retired = UINT32_C(0x00000005) /* ref:sc_emask_fe1_retired */,
    .ticks = UINT32_C(0x0000000F) /* ref:sc_emask_fe1_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_emask_fe1_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_fe1_srr0 */,
    .srr1 = UINT32_C(0x00008100) /* ref:sc_emask_fe1_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_emask_fe1_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_emask_fe1_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_emask_fe1_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_fe1_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008100) /* ref:sc_emask_fe1_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_emask_fe1_d0_msr */,
};
static const fact F_EMASK_PM = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_emask_pm_deliveries */,
    .retired = UINT32_C(0x00000005) /* ref:sc_emask_pm_retired */,
    .ticks = UINT32_C(0x0000000F) /* ref:sc_emask_pm_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_emask_pm_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_pm_srr0 */,
    .srr1 = UINT32_C(0x00008004) /* ref:sc_emask_pm_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_emask_pm_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_emask_pm_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_emask_pm_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_pm_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008004) /* ref:sc_emask_pm_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_emask_pm_d0_msr */,
};
static const fact F_EMASK_RI = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_emask_ri_deliveries */,
    .retired = UINT32_C(0x00000005) /* ref:sc_emask_ri_retired */,
    .ticks = UINT32_C(0x0000000F) /* ref:sc_emask_ri_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_emask_ri_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_ri_srr0 */,
    .srr1 = UINT32_C(0x00008002) /* ref:sc_emask_ri_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_emask_ri_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_emask_ri_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_emask_ri_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_ri_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008002) /* ref:sc_emask_ri_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_emask_ri_d0_msr */,
};
static const fact F_EMASK_ALL = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_emask_all_deliveries */,
    .retired = UINT32_C(0x00000005) /* ref:sc_emask_all_retired */,
    .ticks = UINT32_C(0x0000000F) /* ref:sc_emask_all_ticks */,
    .msr = UINT32_C(0x00001000) /* ref:sc_emask_all_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_all_srr0 */,
    .srr1 = UINT32_C(0x0000B936) /* ref:sc_emask_all_srr1 */,
    .pc = UINT32_C(0x80000508) /* ref:sc_emask_all_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_emask_all_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_emask_all_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_emask_all_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x0000B936) /* ref:sc_emask_all_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00001000) /* ref:sc_emask_all_d0_msr */,
};
/* END generated */


#define S(name, mainrow, handlerrow, probe) \
    static const scn S_##name = {&(mainrow), (handlerrow), L_##name, COUNT(L_##name), &F_##name, (probe)}
S(TRACER, R_INT_TRACER_MAIN, &R_INT_TRACER_HANDLER, 0);
S(EE_GATE, R_INT_DLV_EE_GATE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EE_VANISH, R_INT_DLV_EE_GATE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EE_CLEAR, R_INT_DLV_EE_CLEAR, &R_INT_DLV_HANDLER_NOPS, 1);
S(SRR0_B, R_INT_DLV_SRR0_B, &R_INT_DLV_HANDLER_NOPS, 1);
S(SRR0_BDNZ, R_INT_DLV_SRR0_BDNZ, &R_INT_DLV_HANDLER_NOPS, 1);
S(SRR0_BLR, R_INT_DLV_SRR0_BLR, &R_INT_DLV_HANDLER_NOPS, 1);
S(STORM3, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_RFI, 0);
S(REENTRY3, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_RFI, 0);
S(VFAULT, R_INT_DLV_MAIN_EE, NULL, 1);
S(RFI_CLEAR, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_CLEAR, 0);
S(EMASK_EE, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EMASK_IR, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EMASK_DR, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EMASK_FP, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EMASK_ME, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EMASK_FE0, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EMASK_FE1, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EMASK_PM, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EMASK_RI, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_NOPS, 1);
S(EMASK_ALL, R_INT_DLV_MAIN_EE, &R_INT_DLV_HANDLER_NOPS, 1);

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

#define IMAGE_BYTES 2048u
/* DOL image: header (256 bytes), a text section at ENTRY of the main words and, when handler words are given, a
 * second text section at the external vector. Returns the image size. */
static size_t dol_image(const uint32_t *words, size_t count, const uint32_t *handler, size_t handler_count,
                        uint8_t *bytes) {
    memset(bytes, 0, IMAGE_BYTES);
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    for (size_t i = 0; i < handler_count; ++i) put(bytes + 256 + 4 * count + 4 * i, handler[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4);
    if (handler_count) {
        put(bytes + 0x04, 256 + (uint32_t)count * 4); put(bytes + 0x4c, VEC_EXT); put(bytes + 0x94, (uint32_t)handler_count * 4);
    }
    put(bytes + 0xe0, ENTRY);
    return 256 + (count + handler_count) * 4;
}

static int build_words(const uint32_t *words, size_t count, const uint32_t *handler, size_t handler_count,
                       gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    if (!count || count + handler_count > (IMAGE_BYTES - 256u) / 4u) return 0;
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, bytes, dol_image(words, count, handler, handler_count, bytes), out) == GC_OK;
}

static int build_scn(const scn *s, gc_machine **out) {
    return build_words(s->main->words, s->main->n, s->handler ? s->handler->words : NULL, s->handler ? s->handler->n : 0, out);
}

/* Everything observable at one point: registers (with pc), the interrupt snapshot, the state hash and guest time. */
typedef struct { gc_registers regs; uint32_t snap[16]; uint64_t hash, ticks; } state;

static int capture(gc_machine *m, state *s) {
    memset(s, 0, sizeof(*s));
    CHECK(gc_read_registers(m, &s->regs) == GC_OK);
    CHECK(gc_test_int_snapshot(m, s->snap) == 1);
    s->hash = gc_test_int_state_hash(m);
    gc_guest_time t;
    memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
    CHECK(gc_read_guest_time(m, &t) == GC_OK);
    s->ticks = t.ticks;
    return 0;
}

static int same_state(const state *a, const state *b) {
    return memcmp(&a->regs, &b->regs, sizeof(a->regs)) == 0 && memcmp(a->snap, b->snap, sizeof(a->snap)) == 0 &&
           a->hash == b->hash && a->ticks == b->ticks;
}

/* The snapshot words used here: 0 MSR, 1 SRR0, 2 SRR1, 3 line, 4 and 5 external-taken, 6 and 7 decrementer-taken. */
static uint64_t ext_taken(const state *s) { return (uint64_t)s->snap[4] | ((uint64_t)s->snap[5] << 32); }
static uint64_t dec_taken(const state *s) { return (uint64_t)s->snap[6] | ((uint64_t)s->snap[7] << 32); }

/* One call that must retire exactly n instructions and stop only on the budget. */
static int advance_exact(gc_machine *m, uint32_t n) {
    gc_progress pr;
    CHECK(gc_advance(m, n, &pr) == GC_OK && pr.retired == n && pr.stop == GC_BUDGET_EXHAUSTED);
    return 0;
}

/* Run the scenario to `budget` retired instructions. The line events of the oracle are applied between calls at their
 * retired counts (an event at or beyond the budget is never applied); `cut` (0 for none) adds one more call boundary.
 * Returns the live machine. */
static int run_scn(const scn *s, uint32_t budget, uint32_t cut, gc_machine **out) {
    gc_machine *m = NULL;
    CHECK(build_scn(s, &m));
    uint32_t pos = 0;
    while (pos < budget) {
        uint32_t next = budget;
        for (size_t i = 0; i < s->nlines; ++i) {
            if (s->lines[i].at == pos) CHECK(gc_test_int_set_line(m, s->lines[i].level) == 1);
            if (s->lines[i].at > pos && s->lines[i].at < next) next = s->lines[i].at;
        }
        if (cut > pos && cut < next) next = cut;
        if (advance_exact(m, next - pos)) { gc_destroy(m); return 1; }
        pos = next;
    }
    *out = m;
    return 0;
}

/* The final state against the oracle's scenario outputs. */
static int expect_end(const scn *s, const state *st) {
    const fact *f = s->f;
    CHECK(st->regs.pc == f->pc);
    CHECK(st->snap[0] == f->msr && st->snap[1] == f->srr0 && st->snap[2] == f->srr1);
    CHECK(ext_taken(st) == f->ext && dec_taken(st) == 0);
    CHECK(f->deliveries == f->ext);
    CHECK(st->ticks == (uint64_t)K_TICKS * f->retired + (uint64_t)ENTRY_TICKS * f->ext);
    CHECK(st->ticks == f->ticks);
    return 0;
}

/* Each of the first deliveries (up to four) against the oracle: just before the fetch point nothing has entered, and
 * one retired instruction later the exception is taken with the oracle's SRR0 and SRR1 (and its MSR after entry when
 * the handler's first instruction cannot have changed it). */
static int expect_deliveries(const scn *s) {
    const fact *f = s->f;
    const size_t count = f->deliveries < 4u ? f->deliveries : 4u;
    for (size_t k = 0; k < count; ++k) {
        gc_machine *m = NULL; state st;
        CHECK(f->d[k].before < f->retired);
        CHECK(run_scn(s, f->d[k].before, 0, &m) == 0 && capture(m, &st) == 0);
        CHECK(ext_taken(&st) == k && st.regs.pc != VEC_EXT);
        gc_destroy(m); m = NULL;
        CHECK(run_scn(s, f->d[k].before + 1, 0, &m) == 0 && capture(m, &st) == 0);
        CHECK(ext_taken(&st) == k + 1 && st.snap[1] == f->d[k].srr0 && st.snap[2] == f->d[k].srr1);
        if (s->msr_probe) CHECK(st.snap[0] == f->d[k].msr && (st.snap[0] & MSR_EE) == 0);
        gc_destroy(m);
    }
    return 0;
}

/* The final state with no cut, then with a call boundary at every retired count: identical machine state each time. */
static int expect_all_cuts(const scn *s) {
    const uint32_t budget = s->f->retired;
    gc_machine *m = NULL; state whole, part;
    CHECK(run_scn(s, budget, 0, &m) == 0 && capture(m, &whole) == 0);
    gc_destroy(m); m = NULL;
    CHECK(expect_end(s, &whole) == 0);
    for (uint32_t cut = 1; cut < budget; ++cut) {
        CHECK(run_scn(s, budget, cut, &m) == 0 && capture(m, &part) == 0);
        CHECK(same_state(&whole, &part));
        gc_destroy(m); m = NULL;
    }
    return 0;
}

static int expect_scenario(const scn *s) {
    CHECK(expect_deliveries(s) == 0);
    CHECK(expect_all_cuts(s) == 0);
    return 0;
}

/* EE gating. The line is asserted from the start; EE is clear for the first instructions, so nothing enters and the
 * guest is unaffected; the mtmsr that sets EE is followed by an entry before the next instruction. */
static int int_delivery_ee_gate(void) {
    const fact *f = &F_EE_GATE;
    const uint32_t mtmsr_index = f->d[0].before - 1u; /* the instruction that sets EE retires just before entry */
    gc_machine *m = NULL; state st;
    /* Before the mtmsr: line asserted, EE clear, r3 already loaded, pc at the mtmsr, no entry. */
    CHECK(run_scn(&S_EE_GATE, mtmsr_index, 0, &m) == 0 && capture(m, &st) == 0);
    CHECK(st.snap[3] == 1u && st.snap[0] == 0 && ext_taken(&st) == 0 && st.snap[1] == 0 && st.snap[2] == 0);
    CHECK(st.regs.gpr[3] == MSR_EE && st.regs.pc == ENTRY + 4u * mtmsr_index);
    gc_destroy(m); m = NULL;
    /* After the mtmsr: EE set and the request deliverable, but the call ended first, so the pc still precedes entry. */
    CHECK(run_scn(&S_EE_GATE, f->d[0].before, 0, &m) == 0 && capture(m, &st) == 0);
    CHECK(st.snap[0] == MSR_EE && ext_taken(&st) == 0 && st.regs.pc == ENTRY + 4u * f->d[0].before);
    gc_destroy(m); m = NULL;
    /* One instruction later it has entered before the instruction after the mtmsr: the handler word retired, not the
     * main one, and the pc is inside the handler. */
    CHECK(run_scn(&S_EE_GATE, f->d[0].before + 1u, 0, &m) == 0 && capture(m, &st) == 0);
    CHECK(ext_taken(&st) == 1u && st.regs.pc == VEC_EXT + 4u && st.regs.gpr[3] == MSR_EE);
    gc_destroy(m); m = NULL;
    CHECK(expect_scenario(&S_EE_GATE) == 0);
    /* The line stays asserted through the handler and EE stays clear after entry: one entry only. */
    CHECK(run_scn(&S_EE_GATE, f->retired, 0, &m) == 0 && capture(m, &st) == 0);
    CHECK(st.snap[3] == 1u && ext_taken(&st) == f->ext && (st.snap[0] & MSR_EE) == 0);
    gc_destroy(m); m = NULL;
    /* EE set and then cleared again by a later mtmsr while the line is low; the line is raised afterwards: the request
     * is merely delayed forever and nothing enters. */
    CHECK(expect_scenario(&S_EE_CLEAR) == 0);
    CHECK(run_scn(&S_EE_CLEAR, F_EE_CLEAR.retired, 0, &m) == 0 && capture(m, &st) == 0);
    CHECK(st.snap[3] == 1u && ext_taken(&st) == 0 && st.snap[0] == 0 && F_EE_CLEAR.deliveries == 0);
    gc_destroy(m);
    return 0;
}

static int int_delivery_srr0_cases(void) {
    /* Sequential, a taken b, a taken bdnz, a taken blr and a request first seen between two instructions (the
     * tracer), each with a call boundary at every retired count. */
    const scn *list[] = {&S_TRACER, &S_EE_GATE, &S_SRR0_B, &S_SRR0_BDNZ, &S_SRR0_BLR};
    for (size_t i = 0; i < COUNT(list); ++i) CHECK(expect_scenario(list[i]) == 0);
    /* The three branch cases name the same target; SRR0 is the branch target, not the branch address plus 4. */
    CHECK(F_SRR0_B.d[0].srr0 == F_SRR0_BDNZ.d[0].srr0 && F_SRR0_B.d[0].srr0 == F_SRR0_BLR.d[0].srr0);
    CHECK(F_SRR0_B.d[0].srr0 != ENTRY + 4u * F_SRR0_B.d[0].before);
    return 0;
}

static int int_delivery_entry_masks(void) {
    /* EE alone, each stored-inert bit with EE (EE is needed to deliver), and every storable bit together. */
    static const struct { const scn *s; uint32_t value; } cases[] = {
        {&S_EMASK_EE, MSR_EE}, {&S_EMASK_IR, MSR_EE | MSR_IR}, {&S_EMASK_DR, MSR_EE | MSR_DR},
        {&S_EMASK_FP, MSR_EE | MSR_FP}, {&S_EMASK_ME, MSR_EE | MSR_ME}, {&S_EMASK_FE0, MSR_EE | MSR_FE0},
        {&S_EMASK_FE1, MSR_EE | MSR_FE1}, {&S_EMASK_PM, MSR_EE | MSR_PM}, {&S_EMASK_RI, MSR_EE | MSR_RI},
        {&S_EMASK_ALL, MSR_STORABLE}};
    for (size_t i = 0; i < COUNT(cases); ++i) {
        const uint32_t value = cases[i].value;
        scn local = *cases[i].s;
        row main;
        gc_machine *m = NULL; state st;
        memset(&main, 0, sizeof(main));
        main.words[0] = W_LIS_R3; main.words[1] = W_ORI_R3 | value; main.words[2] = W_MTMSR_R3;
        main.words[3] = W_NOP; main.words[4] = W_NOP; main.n = 5;
        local.main = &main;
        /* The stored MSR before entry is the value, then entry copies it under the SRR1 mask and clears EE. */
        CHECK(run_scn(&local, 3, 0, &m) == 0 && capture(m, &st) == 0);
        CHECK(st.snap[0] == value && ext_taken(&st) == 0);
        gc_destroy(m); m = NULL;
        CHECK(local.f->deliveries == 1u && (local.f->d[0].srr1 & MSR_EE) != 0 && (local.f->d[0].msr & MSR_EE) == 0);
        CHECK(local.f->d[0].srr1 == (value & GC_SRR1_ENTRY_MASK));
        CHECK(expect_scenario(&local) == 0);
    }
    return 0;
}

static int int_delivery_zero_cost(void) {
    gc_machine *m = NULL; state st; gc_progress pr;
    /* The tracer: six retired instructions with one entry cost eighteen ticks, the progress count excludes the entry,
     * and the identity holds at every call boundary. */
    CHECK(expect_all_cuts(&S_TRACER) == 0);
    CHECK(build_scn(&S_TRACER, &m));
    for (uint32_t done = 0; done < F_TRACER.retired; ++done) {
        for (size_t i = 0; i < S_TRACER.nlines; ++i)
            if (S_TRACER.lines[i].at == done) CHECK(gc_test_int_set_line(m, S_TRACER.lines[i].level) == 1);
        CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.stop == GC_BUDGET_EXHAUSTED);
        CHECK(capture(m, &st) == 0);
        CHECK(st.ticks == (uint64_t)K_TICKS * (done + 1u) + (uint64_t)ENTRY_TICKS * ext_taken(&st));
    }
    CHECK(expect_end(&S_TRACER, &st) == 0);
    gc_destroy(m); m = NULL;
    /* The storm: sliced three ways, the same ticks (three per retired instruction), entries and pc each time. */
    static const uint32_t slices[] = {1u, 16u, 64u};
    state first;
    for (size_t i = 0; i < COUNT(slices); ++i) {
        CHECK(build_scn(&S_STORM3, &m) && gc_test_int_set_line(m, 1) == 1);
        for (uint32_t done = 0; done < F_STORM3.retired; done += slices[i]) {
            CHECK(gc_advance(m, slices[i], &pr) == GC_OK && pr.retired == slices[i] && pr.stop == GC_BUDGET_EXHAUSTED);
            CHECK(capture(m, &st) == 0);
            CHECK(st.ticks == (uint64_t)K_TICKS * (done + slices[i]) + (uint64_t)ENTRY_TICKS * ext_taken(&st));
        }
        CHECK(expect_end(&S_STORM3, &st) == 0);
        if (i) CHECK(same_state(&first, &st)); else first = st;
        gc_destroy(m); m = NULL;
    }
    CHECK(F_STORM3.ext == F_STORM3.retired - F_STORM3.d[0].before);
    return 0;
}

static int int_delivery_level_reentry(void) {
    /* The line left asserted: each rfi restores EE and the machine enters again at once, with SRR0 at the rfi target. */
    CHECK(expect_scenario(&S_REENTRY3) == 0);
    CHECK(F_REENTRY3.deliveries == 4u && F_REENTRY3.ext == 4u);
    for (size_t k = 1; k < 4; ++k) {
        CHECK(F_REENTRY3.d[k].before == F_REENTRY3.d[0].before + k && F_REENTRY3.d[k].srr0 == F_REENTRY3.d[0].srr0);
    }
    /* The line dropped before the rfi: no re-entry (the tracer). */
    CHECK(expect_scenario(&S_TRACER) == 0);
    CHECK(F_TRACER.ext == 1u);
    /* Dropped before delivery (EE still clear): the request vanishes and never enters. */
    CHECK(expect_scenario(&S_EE_VANISH) == 0);
    CHECK(F_EE_VANISH.deliveries == 0);
    gc_machine *m = NULL; state st;
    CHECK(run_scn(&S_EE_VANISH, F_EE_VANISH.retired, 0, &m) == 0 && capture(m, &st) == 0);
    CHECK(st.snap[3] == 0 && st.snap[0] == MSR_EE && ext_taken(&st) == 0);
    gc_destroy(m); m = NULL;
    /* A handler that never drops the line and never returns ends by budget, with the line still asserted. */
    CHECK(run_scn(&S_EE_GATE, F_EE_GATE.retired, 0, &m) == 0 && capture(m, &st) == 0);
    CHECK(st.snap[3] == 1u && ext_taken(&st) == 1u && st.regs.pc == F_EE_GATE.pc);
    gc_destroy(m);
    return 0;
}

/* Many calls of one budget with the line asserted forever and a one-rfi handler: each call returns exactly its budget. */
static int storm_run(uint32_t budget, uint32_t calls) {
    gc_machine *m = NULL; state st; gc_progress pr;
    CHECK(build_scn(&S_STORM3, &m) && gc_test_int_set_line(m, 1) == 1);
    uint64_t total = 0;
    for (uint32_t call = 0; call < calls; ++call) {
        CHECK(gc_advance(m, budget, &pr) == GC_OK && pr.stop == GC_BUDGET_EXHAUSTED && pr.retired == budget);
        total += pr.retired;
        CHECK(capture(m, &st) == 0);
        CHECK(ext_taken(&st) <= total + call + 1u);
        CHECK(st.ticks == (uint64_t)K_TICKS * total + (uint64_t)ENTRY_TICKS * ext_taken(&st));
    }
    /* The first fetch of the program that follows the EE-setting mtmsr is the first entry; every later retire is a
     * handler rfi preceded by one entry. */
    CHECK(total >= F_STORM3.d[0].before);
    CHECK(ext_taken(&st) == total - F_STORM3.d[0].before);
    CHECK(st.snap[1] == F_STORM3.d[0].srr0 && st.snap[3] == 1u);
    gc_destroy(m);
    return 0;
}

static int int_delivery_storm_bound(void) {
    CHECK(storm_run(1u, 128u) == 0);
    CHECK(storm_run(17u, 64u) == 0);
    CHECK(storm_run(4096u, 4u) == 0);
    return 0;
}

/* A program of the three EE-setting words followed by `tail`; runs until the first non-budget stop. */
static int build_ee(const uint32_t *tail, size_t tail_count, const uint32_t *handler, size_t handler_count, gc_machine **out) {
    uint32_t w[16] = {W_LIS_R3, W_ORI_R3 | MSR_EE, W_MTMSR_R3};
    if (tail_count > 13) return 0;
    for (size_t i = 0; i < tail_count; ++i) w[3 + i] = tail[i];
    return build_words(w, 3 + tail_count, handler, handler_count, out);
}

/* Terminal stop with the machine in the given state; then the line is raised and everything stays put. */
static int terminal_case(const uint32_t *tail, size_t tail_count, gc_stop stop, uint32_t retired) {
    gc_machine *m = NULL; gc_progress pr, again; state before, after;
    CHECK(build_ee(tail, tail_count, NULL, 0, &m));
    CHECK(gc_advance(m, 100, &pr) == GC_OK && pr.stop == stop && pr.retired == retired);
    CHECK(capture(m, &before) == 0 && ext_taken(&before) == 0);
    CHECK(gc_test_int_set_line(m, 1) == 1);
    CHECK(capture(m, &before) == 0);
    static const uint32_t budgets[] = {1u, 4096u};
    for (size_t i = 0; i < COUNT(budgets); ++i) {
        CHECK(gc_advance(m, budgets[i], &again) == GC_OK);
        CHECK(again.stop == stop && again.retired == 0 && again.pc == pr.pc && again.instruction == pr.instruction);
        CHECK(capture(m, &after) == 0 && same_state(&before, &after) && ext_taken(&after) == 0);
    }
    /* Budget zero changes nothing either. */
    CHECK(gc_advance(m, 0, &again) == GC_OK && again.retired == 0);
    CHECK(capture(m, &after) == 0 && same_state(&before, &after));
    gc_destroy(m);
    return 0;
}

static int int_delivery_terminal_state(void) {
    const uint32_t illegal[] = {W_ILLEGAL};
    const uint32_t memory[] = {W_LIS_R5_FAR, W_LWZ_R4_R5};
    const uint32_t fetch[] = {W_B_FAR};
    CHECK(terminal_case(illegal, COUNT(illegal), GC_UNSUPPORTED, 3) == 0);
    CHECK(terminal_case(memory, COUNT(memory), GC_MEMORY_FAULT, 4) == 0);
    CHECK(terminal_case(fetch, COUNT(fetch), GC_FETCH_FAULT, 4) == 0);
    /* Budget zero with a deliverable line mutates nothing (registers, state hash, guest time). */
    gc_machine *m = NULL; gc_progress pr; state before, after;
    const uint32_t nops[] = {W_NOP, W_NOP};
    CHECK(build_ee(nops, COUNT(nops), NULL, 0, &m) && advance_exact(m, 3) == 0);
    CHECK(gc_test_int_set_line(m, 1) == 1 && capture(m, &before) == 0);
    CHECK(gc_advance(m, 0, &pr) == GC_OK && pr.retired == 0 && pr.pc == before.regs.pc);
    CHECK(capture(m, &after) == 0 && same_state(&before, &after) && ext_taken(&after) == 0);
    gc_destroy(m);
    return 0;
}

/* One non-delivering fault with EE set, a handler installed and the line low: the stop is the existing one, the state
 * is exactly what it was before the faulting call, and no vectoring happened. */
static int sticky_fault(const uint32_t *tail, size_t tail_count, size_t before_faulting, gc_stop stop, uint32_t word) {
    const uint32_t handler[] = {W_NOP, W_NOP};
    gc_machine *m = NULL; gc_progress pr; state before, after;
    CHECK(build_ee(tail, tail_count, handler, COUNT(handler), &m));
    CHECK(advance_exact(m, (uint32_t)(3 + before_faulting)) == 0);
    CHECK(capture(m, &before) == 0 && before.snap[0] == MSR_EE);
    CHECK(gc_advance(m, 8, &pr) == GC_OK && pr.stop == stop && pr.retired == 0 && pr.instruction == word);
    CHECK(pr.pc == before.regs.pc);
    CHECK(capture(m, &after) == 0 && same_state(&before, &after));
    CHECK(ext_taken(&after) == 0 && dec_taken(&after) == 0);
    /* Sticky: the same answer again, still nothing taken. */
    CHECK(gc_advance(m, 8, &pr) == GC_OK && pr.stop == stop && pr.retired == 0 && pr.instruction == word);
    CHECK(capture(m, &after) == 0 && same_state(&before, &after));
    gc_destroy(m);
    return 0;
}

static int int_delivery_other_faults_sticky(void) {
    const uint32_t illegal[] = {W_ILLEGAL};
    const uint32_t load[] = {W_LIS_R5_FAR, W_LWZ_R4_R5};
    const uint32_t syscall[] = {W_SC};
    CHECK(sticky_fault(illegal, COUNT(illegal), 0, GC_UNSUPPORTED, W_ILLEGAL) == 0);
    CHECK(sticky_fault(load, COUNT(load), 1, GC_MEMORY_FAULT, W_LWZ_R4_R5) == 0);
    CHECK(sticky_fault(syscall, COUNT(syscall), 0, GC_UNSUPPORTED, W_SC) == 0);
    return 0;
}

static int int_delivery_vector_content_fault(void) {
    const fact *f = &F_VFAULT;
    gc_machine *m = NULL; gc_progress pr; state st, later;
    CHECK(build_scn(&S_VFAULT, &m) && gc_test_int_set_line(m, 1) == 1);
    /* The zeroed vector holds the word 0: sticky unsupported at the vector, with the entry committed. */
    CHECK(gc_advance(m, 8, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == f->d[0].before);
    CHECK(pr.instruction == 0 && pr.pc == VEC_EXT);
    CHECK(capture(m, &st) == 0);
    CHECK(st.regs.pc == VEC_EXT && ext_taken(&st) == 1u && f->deliveries == 1u);
    CHECK(st.snap[0] == f->d[0].msr && st.snap[1] == f->d[0].srr0 && st.snap[2] == f->d[0].srr1);
    CHECK(st.ticks == (uint64_t)K_TICKS * f->d[0].before + (uint64_t)ENTRY_TICKS);
    /* Sticky: again the same, no second entry although the line is still asserted. */
    CHECK(gc_advance(m, 8, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.instruction == 0);
    CHECK(capture(m, &later) == 0 && same_state(&st, &later) && st.snap[3] == 1u);
    gc_destroy(m);
    return 0;
}

static int int_delivery_ee_enable_timing(void) {
    /* mtmsr setting EE with the line pending: entry before the next instruction, SRR0 at the mtmsr address plus 4. */
    const uint32_t mtmsr_addr = ENTRY + 4u * (F_EE_GATE.d[0].before - 1u);
    CHECK(F_EE_GATE.d[0].srr0 == mtmsr_addr + 4u);
    CHECK(expect_scenario(&S_EE_GATE) == 0);
    /* rfi restoring EE with the line pending: it re-enters at once with SRR0 at the rfi target (the interrupted main
     * word), which is the same address every time. */
    CHECK(expect_scenario(&S_REENTRY3) == 0);
    CHECK(F_REENTRY3.d[1].before == F_REENTRY3.d[0].before + 1u);
    CHECK(F_REENTRY3.d[1].srr0 == F_REENTRY3.d[0].srr0 && F_REENTRY3.d[0].srr0 == ENTRY + 4u * F_REENTRY3.d[0].before);
    /* rfi leaving EE clear (SRR1 zeroed by the handler) does not re-enter although the line stays asserted: the
     * interrupted code resumes at the SRR0 address. */
    CHECK(expect_scenario(&S_RFI_CLEAR) == 0);
    CHECK(F_RFI_CLEAR.deliveries == 1u && F_RFI_CLEAR.msr == 0);
    gc_machine *m = NULL; state st;
    CHECK(run_scn(&S_RFI_CLEAR, F_RFI_CLEAR.retired, 0, &m) == 0 && capture(m, &st) == 0);
    CHECK(st.snap[3] == 1u && ext_taken(&st) == 1u && (st.snap[0] & MSR_EE) == 0 && st.regs.pc > ENTRY);
    gc_destroy(m);
    return 0;
}

/* Negative control (enrolled in the canonical gate): the stored MSR after an EE write is compared with a deliberately
 * wrong expectation, so the process must fail with exit status 42 and exactly the marker line on stderr. */
static int wrong_result(void) {
    gc_machine *m = NULL; state st;
    const uint32_t nops[] = {W_NOP};
    active = "wrong_result";
    CHECK(build_ee(nops, COUNT(nops), NULL, 0, &m) && advance_exact(m, 4) == 0 && capture(m, &st) == 0);
    ++checks;
    if (st.snap[0] != MSR_EE + 1u) {
        fprintf(stderr, "EXPECTED_INT_DELIVERY_WRONG_RESULT observed=%u expected=%u\n", (unsigned)st.snap[0], (unsigned)(MSR_EE + 1u));
        gc_destroy(m); return 42;
    }
    gc_destroy(m); return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"int_delivery_ee_gate", int_delivery_ee_gate},
        {"int_delivery_srr0_cases", int_delivery_srr0_cases},
        {"int_delivery_entry_masks", int_delivery_entry_masks},
        {"int_delivery_zero_cost", int_delivery_zero_cost},
        {"int_delivery_level_reentry", int_delivery_level_reentry},
        {"int_delivery_storm_bound", int_delivery_storm_bound},
        {"int_delivery_terminal_state", int_delivery_terminal_state},
        {"int_delivery_other_faults_sticky", int_delivery_other_faults_sticky},
        {"int_delivery_vector_content_fault", int_delivery_vector_content_fault},
        {"int_delivery_ee_enable_timing", int_delivery_ee_enable_timing},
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
