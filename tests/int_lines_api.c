/* Stage 20l: PI cause and mask, the VI and SI interrupt lines, level re-entry, the VI 0x6C register and device-line split
 * invariance for the homebrew-int-1 profile (requirements PI-01, PI-02 and VI-01). The guests are oracle rows or short
 * literal programs; the machine is driven only through the public interface (gc_advance, gc_read_registers,
 * gc_read_guest_time, gc_read_interrupt_state, gc_set_pad_port) plus the private seams of the allocation-test library
 * variant that this test links: the state hash and snapshot of src/test_int.h, the host test line of the same header (used
 * only by the test-line case) and the clock jump gc_test_time_set_ticks of src/machine.c, whose semantics are the oracle's
 * explicit project-defined rule labeled vi_clock_jump_reanchor.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a colon and an
 * id, one tag per id. Each guest word row is a name string followed by a braced word list and is checked as a whole. Every
 * expected entry index, SRR0, SRR1, MSR, cause value, probe field, final pc, counter, tick and time base below is an output
 * of tools/irq_reference.py (the generated block carries one tag per value); none is copied from an observed run. The oracle
 * derives every VI and SI schedule from the public timing documents as closed forms cross-checked by half-line stepping, and
 * every delivery from the manual tables as an algorithm; it shares no code with src/ and never runs the emulator. When a
 * derived value and a literal disagree, find which one is wrong from the tables; do not edit either side to match the
 * other. The command lines
 *
 *     python3 -I tools/irq_reference.py --check tests/int_lines_api.c
 *     python3 -I tools/irq_reference.py --self-test
 *     python3 -I tools/irq_reference.py --labels
 *
 * Every rule here is spec-derived or project-defined and hardware-unverified: this proves rule-following under slicing, not
 * hardware accuracy. The single-source and conflicting items (cause write semantics, bit 16, the DI target width, the 0x6C
 * reset) are the label table of the int_lines_labels case: `int_lines_api --labels` prints the ids and kinds, to be compared with the
 * oracle's `--labels` registry for the prefixes pi_, vi_, si_line_ and int_state_ (the gate's report schema takes no extra case keys).
 *
 * Probes: the oracle's probe k is the inspector read after n retired instructions, before the delivery check of fetch n; a
 * delivery taken at the first fetch of the next call is therefore visible only after that call. The decrementer value is not
 * compared with the oracle here (the clock-jump rebase of the decrementer is a seam rule the oracle does not model); it is
 * compared between partitions instead.
 *
 * The one control of the width-matrix case is a negative one inside the case: the same access program with a good form must
 * retire where every bad form faults, so a harness that faulted everything would fail.
 */
#include "gamecubicle/gamecubicle.h"
#include "interrupt.h"
#include "test_int.h"
#include "test_si.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Private hooks of the allocation-test library variant (their header refuses to compile without the allocation macro, so the
 * prototype is repeated here). */
int gc_test_time_set_ticks(gc_machine *machine, uint64_t ticks);

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)

static unsigned checks;
static const char *active = "int_lines";

/* Spec and profile constants (tagged). */
#define VEC_EXT UINT32_C(0x80000500) /* ref:vec_ext */
#define MSR_EE UINT32_C(0x00008000) /* ref:msr_ee */
#define PI_CAUSE_ADDR UINT32_C(0xCC003000) /* ref:pi_cause_addr */
#define PI_MASK_ADDR UINT32_C(0xCC003004) /* ref:pi_mask_addr */
#define PI_SI_BIT UINT32_C(0x00000008) /* ref:pi_si_bit */
#define PI_VI_BIT UINT32_C(0x00000100) /* ref:pi_vi_bit */
#define PI_BIT16 UINT32_C(0x00010000) /* ref:pi_bit16 */
#define PI_MASK_WIDTH UINT32_C(0x00003FFF) /* ref:pi_mask_width */
#define PI_MASK_RESET 0u /* ref:pi_mask_reset */
#define PI_MASK_ALL_ONES_STORED UINT32_C(0x00003FFF) /* ref:pi_mask_store_all_ones */
#define PI_MASK_BOTH UINT32_C(0x00000108) /* ref:pi_mask_on */
#define DI_ENABLE_BIT UINT32_C(0x00001000) /* ref:di_enable_bit */
#define VI_6C_OFFSET 0x6Cu /* ref:vi_6c_offset */
#define VI_6C_ADDR UINT32_C(0xCC00206C) /* ref:vi_6c_addr */
#define VI_6C_MASK UINT32_C(0x00000001) /* ref:vi_6c_mask */
#define VI_6C_RESET 0u /* ref:vi_6c_reset */
#define VI_6E_HOLE 0x6Eu /* ref:vi_6e_hole */
#define VI_6C_READ_1 1u /* ref:vi_6c_readback_1 */
#define VI_6C_READ_2 0u /* ref:vi_6c_readback_2 */
#define VI_6C_READ_3 1u /* ref:vi_6c_readback_3 */
#define BIT_EXTERNAL UINT32_C(1) /* ref:int_pending_external */
#define BIT_DECREMENTER UINT32_C(2) /* ref:int_pending_decrementer */
#define BIT_DELIVERABLE UINT32_C(4) /* ref:int_pending_deliverable */
#define K_TICKS 3u /* ref:ticks_per_retired */
#define ENTRY_TICKS 0u /* ref:entry_ticks */
#define VI_HALF_LINE_NOMINAL 429u /* ref:vi_half_line_samples */
#define JUMP_NOMINAL_RETIRED UINT32_C(10400) /* ref:lines_jump_nominal_retired */
#define JUMP_NOMINAL_TICK UINT32_C(40000) /* ref:lines_jump_nominal_tick */
#define JUMP_REPROG_RETIRED UINT32_C(2706900) /* ref:lines_jump_reprog_retired */
#define JUMP_REPROG_TICK UINT32_C(8200000) /* ref:lines_jump_reprog_tick */
#define REPROG_HLW 342u /* ref:vi_reprog_hlw */
#define REPROG_FIELD_LENGTH 53u /* ref:vi_reprog_field_length */
#define REPROG_VTR UINT32_C(0x00000046) /* ref:vi_reprog_vtr */
/* Closed-form schedule facts that the machine scenarios do not reach directly. */
#define DI0_FIRST_FETCH UINT32_C(10296) /* ref:di_fetch_v2_h1_w429_n0 */
#define DI0_SECOND_FETCH UINT32_C(5415696) /* ref:di_fetch_v2_h1_w429_n1 */
#define SI_POLL_FETCH_NOMINAL UINT32_C(2779920) /* ref:si_poll_fetch_x246_w429_n0 */
#define SI_POLL_FETCH_342 UINT32_C(2216160) /* ref:si_poll_fetch_x246_w342_n0 */
_Static_assert(PI_MASK_ADDR == PI_CAUSE_ADDR + 4u, "the mask follows the cause");
_Static_assert(PI_MASK_ALL_ONES_STORED == PI_MASK_WIDTH && VI_6E_HOLE == VI_6C_OFFSET + 2u, "mask width and the 0x6C hole");
_Static_assert(GC_VI_6C_OFFSET == VI_6C_OFFSET && GC_VI_6C_MASK == VI_6C_MASK, "the library constants follow the tagged ones");
_Static_assert(GC_INT_ENTRY_TICKS == ENTRY_TICKS && ENTRY_TICKS == 0u, "interrupt entry adds no ticks");
_Static_assert(GC_INT_EXTERNAL_PENDING == BIT_EXTERNAL && GC_INT_DECREMENTER_PENDING == BIT_DECREMENTER, "pending bits");
_Static_assert(GC_INT_DELIVERABLE == BIT_DELIVERABLE, "deliverable bit");
/* The one-boundary-per-call argument of src/vi.h, unchanged: one call spans fewer ticks than the narrowest half-line. */
_Static_assert((uint64_t)K_TICKS * GC_MAX_BUDGET < (uint64_t)36u * REPROG_HLW, "at most one VI half-line boundary can fall inside one advance call at the narrowest width");

typedef struct { const char *name; uint32_t words[24]; size_t n; } row;
typedef struct { uint32_t before, srr0, srr1, msr, cause; } dfact;
typedef struct { uint32_t n, msr, srr0, srr1, intsr, intmr, pending, ext, di0; } pfact;
typedef struct {
    uint32_t deliveries, retired, ticks, tb, msr, srr0, srr1, pc, ext;
    dfact d[2];
    pfact p[4];
} fact;
typedef struct { const char *name; const row *main, *handler; const fact *f; unsigned pad; uint32_t jump_r; uint32_t jump_t; } scn;
typedef struct { const char *id, *kind; } label;

/* BEGIN generated from tools/irq_reference.py (rows, scenario outputs, label ids and guest access words); never edit by hand */
static const row R_INT_LINES_DI0_MAIN = {"int_lines_di0_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_INT_LINES_DI0_HANDLER = {"int_lines_di0_handler", {UINT32_C(0x81073000), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0x4C000064)}, 4};
static const row R_INT_LINES_DI1_MAIN = {"int_lines_di1_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872036), UINT32_C(0x38801003), UINT32_C(0xB0872034), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_INT_LINES_DI1_HANDLER = {"int_lines_di1_handler", {UINT32_C(0x81073000), UINT32_C(0x39201003), UINT32_C(0xB1272034), UINT32_C(0x4C000064)}, 4};
static const row R_INT_LINES_DI2_MAIN = {"int_lines_di2_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB087203A), UINT32_C(0x38801004), UINT32_C(0xB0872038), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_INT_LINES_DI2_HANDLER = {"int_lines_di2_handler", {UINT32_C(0x81073000), UINT32_C(0x39201004), UINT32_C(0xB1272038), UINT32_C(0x4C000064)}, 4};
static const row R_INT_LINES_DI3_MAIN = {"int_lines_di3_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB087203E), UINT32_C(0x38801005), UINT32_C(0xB087203C), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_INT_LINES_DI3_HANDLER = {"int_lines_di3_handler", {UINT32_C(0x81073000), UINT32_C(0x39201005), UINT32_C(0xB127203C), UINT32_C(0x4C000064)}, 4};
static const row R_INT_LINES_OR_MAIN = {"int_lines_or_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x388001AE), UINT32_C(0xB0872036), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0xB0872034), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 14};
static const row R_INT_LINES_OR_HANDLER = {"int_lines_or_handler", {UINT32_C(0x81073000), UINT32_C(0x38801770), UINT32_C(0x7C8903A6), UINT32_C(0x42000000), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0xB1272034), UINT32_C(0x4C000064)}, 8};
static const row R_INT_LINES_DISABLED_MAIN = {"int_lines_disabled_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38800002), UINT32_C(0xB0872030), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38802EE0), UINT32_C(0x7C8903A6), UINT32_C(0x42000000), UINT32_C(0xA1472030), UINT32_C(0x38809002), UINT32_C(0xB0872030), UINT32_C(0x48000000)}, 17};
static const row R_INT_VI_HANDLER = {"int_vi_handler", {UINT32_C(0x81073000), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0x4C000064)}, 4};
static const row R_INT_LINES_MASKZERO_MAIN = {"int_lines_maskzero_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600000), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_INT_LINES_EE_MAIN = {"int_lines_ee_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x38802EE0), UINT32_C(0x7C8903A6), UINT32_C(0x42000000), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 14};
static const row R_INT_LINES_REENTRY_MAIN = {"int_lines_reentry_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_INT_LINES_HANDLER_NOACK = {"int_lines_handler_noack", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 3};
static const row R_INT_LINES_HANDLER_VI_ACK = {"int_lines_handler_vi_ack", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0x4C000064)}, 5};
static const row R_INT_LINES_6C_ACCESS_MAIN = {"int_lines_6c_access_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x38600001), UINT32_C(0xB067206C), UINT32_C(0xA107206C), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 14};
static const row R_INT_LINES_6C_NOOP_MAIN = {"int_lines_6c_noop_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 14};
static const row R_INT_SI_MAIN = {"int_si_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600008), UINT32_C(0x90673004), UINT32_C(0x3C604003), UINT32_C(0x60630801), UINT32_C(0x3C800000), UINT32_C(0x60848000), UINT32_C(0x7C800124), UINT32_C(0x90676434), UINT32_C(0x48000000)}, 10};
static const row R_INT_SI_HANDLER = {"int_si_handler", {UINT32_C(0x81073000), UINT32_C(0x3D20C000), UINT32_C(0x91276434), UINT32_C(0x4C000064)}, 4};
static const row R_INT_LINES_SI_NOMASK_MAIN = {"int_lines_si_nomask_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600008), UINT32_C(0x90673004), UINT32_C(0x3C600003), UINT32_C(0x60630801), UINT32_C(0x3C800000), UINT32_C(0x60848000), UINT32_C(0x7C800124), UINT32_C(0x90676434), UINT32_C(0x48000000)}, 10};
static const row R_INT_LINES_SI_POLL_MAIN = {"int_lines_si_poll_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600008), UINT32_C(0x90673004), UINT32_C(0x3C600040), UINT32_C(0x60630300), UINT32_C(0x90676400), UINT32_C(0x3C6000F6), UINT32_C(0x606302F0), UINT32_C(0x90676430), UINT32_C(0x3C600800), UINT32_C(0x90676434), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 15};
static const row R_INT_LINES_SI_POLL_HANDLER = {"int_lines_si_poll_handler", {UINT32_C(0x81073000), UINT32_C(0x81276404), UINT32_C(0x81476408), UINT32_C(0x4C000064)}, 4};
static const row R_INT_LINES_SI_POLL_NOMASK_MAIN = {"int_lines_si_poll_nomask_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600008), UINT32_C(0x90673004), UINT32_C(0x3C600040), UINT32_C(0x60630300), UINT32_C(0x90676400), UINT32_C(0x3C6000F6), UINT32_C(0x606302F0), UINT32_C(0x90676430), UINT32_C(0x3C600000), UINT32_C(0x90676434), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 15};
static const row R_INT_LINES_SPLIT_NOMINAL_MAIN = {"int_lines_split_nominal_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0xB0872036), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x38801003), UINT32_C(0xB0872034), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 14};
static const row R_INT_LINES_SPLIT_NOMINAL_HANDLER = {"int_lines_split_nominal_handler", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0x39201003), UINT32_C(0xB1272034), UINT32_C(0x4C000064)}, 7};
static const row R_INT_LINES_SPLIT_REPROG_MAIN = {"int_lines_split_reprog_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800046), UINT32_C(0xB0872000), UINT32_C(0x38800156), UINT32_C(0xB0872006), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0xB0872036), UINT32_C(0x38801108), UINT32_C(0xB0872030), UINT32_C(0x38801109), UINT32_C(0xB0872034), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 18};
static const row R_INT_LINES_SPLIT_REPROG_HANDLER = {"int_lines_split_reprog_handler", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x39201108), UINT32_C(0xB1272030), UINT32_C(0x39201109), UINT32_C(0xB1272034), UINT32_C(0x4C000064)}, 7};
static const row R_INT_TRACER_MAIN = {"int_tracer_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 8};
static const row R_INT_TRACER_HANDLER = {"int_tracer_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 2};
static const row R_INT_VI6C_MAIN = {"int_vi6c_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600001), UINT32_C(0xB067206C), UINT32_C(0xA107206C), UINT32_C(0x3860FFFE), UINT32_C(0xB067206C), UINT32_C(0xA127206C), UINT32_C(0x3860FFFF), UINT32_C(0xB067206C), UINT32_C(0xA147206C), UINT32_C(0x60000000)}, 11};
static const fact F_DI0 = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_di0_deliveries */,
    .retired = UINT32_C(0x00002840) /* ref:sc_lines_di0_retired */,
    .ticks = UINT32_C(0x000078C0) /* ref:sc_lines_di0_ticks */,
    .tb = UINT32_C(0x00000A10) /* ref:sc_lines_di0_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_di0_msr */,
    .srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di0_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di0_srr1 */,
    .pc = UINT32_C(0x80003128) /* ref:sc_lines_di0_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_di0_ext */,
    .d[0].before = UINT32_C(0x00002838) /* ref:sc_lines_di0_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di0_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di0_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_di0_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_di0_d0_cause */,
    .p[0].n = UINT32_C(0x00002838) /* ref:sc_lines_di0_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_di0_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_di0_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_di0_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_di0_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di0_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000005) /* ref:sc_lines_di0_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_di0_p0_ext */,
    .p[1].n = UINT32_C(0x00002839) /* ref:sc_lines_di0_p1_n */,
    .p[1].msr = UINT32_C(0x00000000) /* ref:sc_lines_di0_p1_msr */,
    .p[1].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di0_p1_srr0 */,
    .p[1].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di0_p1_srr1 */,
    .p[1].intsr = UINT32_C(0x00010100) /* ref:sc_lines_di0_p1_intsr */,
    .p[1].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di0_p1_intmr */,
    .p[1].pending = UINT32_C(0x00000001) /* ref:sc_lines_di0_p1_pending */,
    .p[1].ext = UINT32_C(0x00000001) /* ref:sc_lines_di0_p1_ext */,
    .p[2].n = UINT32_C(0x00002840) /* ref:sc_lines_di0_p2_n */,
    .p[2].msr = UINT32_C(0x00008000) /* ref:sc_lines_di0_p2_msr */,
    .p[2].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di0_p2_srr0 */,
    .p[2].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di0_p2_srr1 */,
    .p[2].intsr = UINT32_C(0x00010000) /* ref:sc_lines_di0_p2_intsr */,
    .p[2].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di0_p2_intmr */,
    .p[2].pending = UINT32_C(0x00000000) /* ref:sc_lines_di0_p2_pending */,
    .p[2].ext = UINT32_C(0x00000001) /* ref:sc_lines_di0_p2_ext */,
};
static const fact F_DI1 = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_di1_deliveries */,
    .retired = UINT32_C(0x00005078) /* ref:sc_lines_di1_retired */,
    .ticks = UINT32_C(0x0000F168) /* ref:sc_lines_di1_ticks */,
    .tb = UINT32_C(0x0000141E) /* ref:sc_lines_di1_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_di1_msr */,
    .srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di1_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di1_srr1 */,
    .pc = UINT32_C(0x80003128) /* ref:sc_lines_di1_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_di1_ext */,
    .d[0].before = UINT32_C(0x00005070) /* ref:sc_lines_di1_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di1_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di1_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_di1_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_di1_d0_cause */,
    .p[0].n = UINT32_C(0x00005070) /* ref:sc_lines_di1_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_di1_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_di1_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_di1_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_di1_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di1_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000005) /* ref:sc_lines_di1_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_di1_p0_ext */,
    .p[1].n = UINT32_C(0x00005071) /* ref:sc_lines_di1_p1_n */,
    .p[1].msr = UINT32_C(0x00000000) /* ref:sc_lines_di1_p1_msr */,
    .p[1].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di1_p1_srr0 */,
    .p[1].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di1_p1_srr1 */,
    .p[1].intsr = UINT32_C(0x00010100) /* ref:sc_lines_di1_p1_intsr */,
    .p[1].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di1_p1_intmr */,
    .p[1].pending = UINT32_C(0x00000001) /* ref:sc_lines_di1_p1_pending */,
    .p[1].ext = UINT32_C(0x00000001) /* ref:sc_lines_di1_p1_ext */,
    .p[2].n = UINT32_C(0x00005078) /* ref:sc_lines_di1_p2_n */,
    .p[2].msr = UINT32_C(0x00008000) /* ref:sc_lines_di1_p2_msr */,
    .p[2].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di1_p2_srr0 */,
    .p[2].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di1_p2_srr1 */,
    .p[2].intsr = UINT32_C(0x00010000) /* ref:sc_lines_di1_p2_intsr */,
    .p[2].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di1_p2_intmr */,
    .p[2].pending = UINT32_C(0x00000000) /* ref:sc_lines_di1_p2_pending */,
    .p[2].ext = UINT32_C(0x00000001) /* ref:sc_lines_di1_p2_ext */,
};
static const fact F_DI2 = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_di2_deliveries */,
    .retired = UINT32_C(0x000078B0) /* ref:sc_lines_di2_retired */,
    .ticks = UINT32_C(0x00016A10) /* ref:sc_lines_di2_ticks */,
    .tb = UINT32_C(0x00001E2C) /* ref:sc_lines_di2_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_di2_msr */,
    .srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di2_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di2_srr1 */,
    .pc = UINT32_C(0x80003128) /* ref:sc_lines_di2_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_di2_ext */,
    .d[0].before = UINT32_C(0x000078A8) /* ref:sc_lines_di2_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di2_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di2_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_di2_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_di2_d0_cause */,
    .p[0].n = UINT32_C(0x000078A8) /* ref:sc_lines_di2_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_di2_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_di2_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_di2_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_di2_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di2_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000005) /* ref:sc_lines_di2_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_di2_p0_ext */,
    .p[1].n = UINT32_C(0x000078A9) /* ref:sc_lines_di2_p1_n */,
    .p[1].msr = UINT32_C(0x00000000) /* ref:sc_lines_di2_p1_msr */,
    .p[1].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di2_p1_srr0 */,
    .p[1].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di2_p1_srr1 */,
    .p[1].intsr = UINT32_C(0x00010100) /* ref:sc_lines_di2_p1_intsr */,
    .p[1].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di2_p1_intmr */,
    .p[1].pending = UINT32_C(0x00000001) /* ref:sc_lines_di2_p1_pending */,
    .p[1].ext = UINT32_C(0x00000001) /* ref:sc_lines_di2_p1_ext */,
    .p[2].n = UINT32_C(0x000078B0) /* ref:sc_lines_di2_p2_n */,
    .p[2].msr = UINT32_C(0x00008000) /* ref:sc_lines_di2_p2_msr */,
    .p[2].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di2_p2_srr0 */,
    .p[2].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di2_p2_srr1 */,
    .p[2].intsr = UINT32_C(0x00010000) /* ref:sc_lines_di2_p2_intsr */,
    .p[2].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di2_p2_intmr */,
    .p[2].pending = UINT32_C(0x00000000) /* ref:sc_lines_di2_p2_pending */,
    .p[2].ext = UINT32_C(0x00000001) /* ref:sc_lines_di2_p2_ext */,
};
static const fact F_DI3 = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_di3_deliveries */,
    .retired = UINT32_C(0x0000A0E8) /* ref:sc_lines_di3_retired */,
    .ticks = UINT32_C(0x0001E2B8) /* ref:sc_lines_di3_ticks */,
    .tb = UINT32_C(0x0000283A) /* ref:sc_lines_di3_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_di3_msr */,
    .srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di3_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di3_srr1 */,
    .pc = UINT32_C(0x80003128) /* ref:sc_lines_di3_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_di3_ext */,
    .d[0].before = UINT32_C(0x0000A0E0) /* ref:sc_lines_di3_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di3_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di3_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_di3_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_di3_d0_cause */,
    .p[0].n = UINT32_C(0x0000A0E0) /* ref:sc_lines_di3_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_di3_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_di3_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_di3_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_di3_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di3_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000005) /* ref:sc_lines_di3_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_di3_p0_ext */,
    .p[1].n = UINT32_C(0x0000A0E1) /* ref:sc_lines_di3_p1_n */,
    .p[1].msr = UINT32_C(0x00000000) /* ref:sc_lines_di3_p1_msr */,
    .p[1].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di3_p1_srr0 */,
    .p[1].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di3_p1_srr1 */,
    .p[1].intsr = UINT32_C(0x00010100) /* ref:sc_lines_di3_p1_intsr */,
    .p[1].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di3_p1_intmr */,
    .p[1].pending = UINT32_C(0x00000001) /* ref:sc_lines_di3_p1_pending */,
    .p[1].ext = UINT32_C(0x00000001) /* ref:sc_lines_di3_p1_ext */,
    .p[2].n = UINT32_C(0x0000A0E8) /* ref:sc_lines_di3_p2_n */,
    .p[2].msr = UINT32_C(0x00008000) /* ref:sc_lines_di3_p2_msr */,
    .p[2].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_di3_p2_srr0 */,
    .p[2].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_di3_p2_srr1 */,
    .p[2].intsr = UINT32_C(0x00010000) /* ref:sc_lines_di3_p2_intsr */,
    .p[2].intmr = UINT32_C(0x00000100) /* ref:sc_lines_di3_p2_intmr */,
    .p[2].pending = UINT32_C(0x00000000) /* ref:sc_lines_di3_p2_pending */,
    .p[2].ext = UINT32_C(0x00000001) /* ref:sc_lines_di3_p2_ext */,
};
static const fact F_OR = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_or_deliveries */,
    .retired = UINT32_C(0x00003FB4) /* ref:sc_lines_or_retired */,
    .ticks = UINT32_C(0x0000BF1C) /* ref:sc_lines_or_ticks */,
    .tb = UINT32_C(0x00000FED) /* ref:sc_lines_or_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_or_msr */,
    .srr0 = UINT32_C(0x80003134) /* ref:sc_lines_or_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_or_srr1 */,
    .pc = UINT32_C(0x80003134) /* ref:sc_lines_or_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_or_ext */,
    .d[0].before = UINT32_C(0x00002838) /* ref:sc_lines_or_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_or_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_or_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_or_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_or_d0_cause */,
    .p[0].n = UINT32_C(0x00002838) /* ref:sc_lines_or_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_or_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_or_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_or_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_or_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_or_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000005) /* ref:sc_lines_or_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_or_p0_ext */,
    .p[1].n = UINT32_C(0x00003FAD) /* ref:sc_lines_or_p1_n */,
    .p[1].msr = UINT32_C(0x00000000) /* ref:sc_lines_or_p1_msr */,
    .p[1].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_or_p1_srr0 */,
    .p[1].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_or_p1_srr1 */,
    .p[1].intsr = UINT32_C(0x00010100) /* ref:sc_lines_or_p1_intsr */,
    .p[1].intmr = UINT32_C(0x00000100) /* ref:sc_lines_or_p1_intmr */,
    .p[1].pending = UINT32_C(0x00000001) /* ref:sc_lines_or_p1_pending */,
    .p[1].ext = UINT32_C(0x00000001) /* ref:sc_lines_or_p1_ext */,
    .p[2].n = UINT32_C(0x00003FAE) /* ref:sc_lines_or_p2_n */,
    .p[2].msr = UINT32_C(0x00000000) /* ref:sc_lines_or_p2_msr */,
    .p[2].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_or_p2_srr0 */,
    .p[2].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_or_p2_srr1 */,
    .p[2].intsr = UINT32_C(0x00010000) /* ref:sc_lines_or_p2_intsr */,
    .p[2].intmr = UINT32_C(0x00000100) /* ref:sc_lines_or_p2_intmr */,
    .p[2].pending = UINT32_C(0x00000000) /* ref:sc_lines_or_p2_pending */,
    .p[2].ext = UINT32_C(0x00000001) /* ref:sc_lines_or_p2_ext */,
    .p[3].n = UINT32_C(0x00003FB4) /* ref:sc_lines_or_p3_n */,
    .p[3].msr = UINT32_C(0x00008000) /* ref:sc_lines_or_p3_msr */,
    .p[3].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_or_p3_srr0 */,
    .p[3].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_or_p3_srr1 */,
    .p[3].intsr = UINT32_C(0x00010000) /* ref:sc_lines_or_p3_intsr */,
    .p[3].intmr = UINT32_C(0x00000100) /* ref:sc_lines_or_p3_intmr */,
    .p[3].pending = UINT32_C(0x00000000) /* ref:sc_lines_or_p3_pending */,
    .p[3].ext = UINT32_C(0x00000001) /* ref:sc_lines_or_p3_ext */,
};
static const fact F_DISABLED = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_disabled_deliveries */,
    .retired = UINT32_C(0x00002EF8) /* ref:sc_lines_disabled_retired */,
    .ticks = UINT32_C(0x00008CE8) /* ref:sc_lines_disabled_ticks */,
    .tb = UINT32_C(0x00000BBE) /* ref:sc_lines_disabled_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_disabled_msr */,
    .srr0 = UINT32_C(0x80003140) /* ref:sc_lines_disabled_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_disabled_srr1 */,
    .pc = UINT32_C(0x80003140) /* ref:sc_lines_disabled_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_disabled_ext */,
    .d[0].before = UINT32_C(0x00002EEF) /* ref:sc_lines_disabled_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003140) /* ref:sc_lines_disabled_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_disabled_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_disabled_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_disabled_d0_cause */,
    .p[0].n = UINT32_C(0x00002EEC) /* ref:sc_lines_disabled_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_disabled_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_disabled_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_disabled_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010000) /* ref:sc_lines_disabled_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_disabled_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000000) /* ref:sc_lines_disabled_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_disabled_p0_ext */,
    .p[1].n = UINT32_C(0x00002EEF) /* ref:sc_lines_disabled_p1_n */,
    .p[1].msr = UINT32_C(0x00008000) /* ref:sc_lines_disabled_p1_msr */,
    .p[1].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_disabled_p1_srr0 */,
    .p[1].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_disabled_p1_srr1 */,
    .p[1].intsr = UINT32_C(0x00010100) /* ref:sc_lines_disabled_p1_intsr */,
    .p[1].intmr = UINT32_C(0x00000100) /* ref:sc_lines_disabled_p1_intmr */,
    .p[1].pending = UINT32_C(0x00000005) /* ref:sc_lines_disabled_p1_pending */,
    .p[1].ext = UINT32_C(0x00000000) /* ref:sc_lines_disabled_p1_ext */,
    .p[2].n = UINT32_C(0x00002EF8) /* ref:sc_lines_disabled_p2_n */,
    .p[2].msr = UINT32_C(0x00008000) /* ref:sc_lines_disabled_p2_msr */,
    .p[2].srr0 = UINT32_C(0x80003140) /* ref:sc_lines_disabled_p2_srr0 */,
    .p[2].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_disabled_p2_srr1 */,
    .p[2].intsr = UINT32_C(0x00010000) /* ref:sc_lines_disabled_p2_intsr */,
    .p[2].intmr = UINT32_C(0x00000100) /* ref:sc_lines_disabled_p2_intmr */,
    .p[2].pending = UINT32_C(0x00000000) /* ref:sc_lines_disabled_p2_pending */,
    .p[2].ext = UINT32_C(0x00000001) /* ref:sc_lines_disabled_p2_ext */,
    .p[0].di0 = UINT32_C(0x00008002) /* ref:sc_lines_disabled_p0_di0 */,
};
static const fact F_MASK_ZERO = {
    .deliveries = UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_deliveries */,
    .retired = UINT32_C(0x0000284C) /* ref:sc_lines_mask_zero_retired */,
    .ticks = UINT32_C(0x000078E4) /* ref:sc_lines_mask_zero_ticks */,
    .tb = UINT32_C(0x00000A13) /* ref:sc_lines_mask_zero_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_mask_zero_msr */,
    .srr0 = UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_srr0 */,
    .srr1 = UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_srr1 */,
    .pc = UINT32_C(0x80003128) /* ref:sc_lines_mask_zero_pc */,
    .ext = UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_ext */,
    .p[0].n = UINT32_C(0x0000284C) /* ref:sc_lines_mask_zero_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_mask_zero_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_mask_zero_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_mask_zero_p0_ext */,
};
static const fact F_EE_GATE = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_ee_gate_deliveries */,
    .retired = UINT32_C(0x00002EF5) /* ref:sc_lines_ee_gate_retired */,
    .ticks = UINT32_C(0x00008CDF) /* ref:sc_lines_ee_gate_ticks */,
    .tb = UINT32_C(0x00000BBD) /* ref:sc_lines_ee_gate_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_ee_gate_msr */,
    .srr0 = UINT32_C(0x80003134) /* ref:sc_lines_ee_gate_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_ee_gate_srr1 */,
    .pc = UINT32_C(0x80003134) /* ref:sc_lines_ee_gate_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_ee_gate_ext */,
    .d[0].before = UINT32_C(0x00002EEC) /* ref:sc_lines_ee_gate_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_ee_gate_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_ee_gate_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_ee_gate_d0_cause */,
    .p[0].n = UINT32_C(0x00002EEB) /* ref:sc_lines_ee_gate_p0_n */,
    .p[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_ee_gate_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_ee_gate_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000001) /* ref:sc_lines_ee_gate_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p0_ext */,
    .p[1].n = UINT32_C(0x00002EEC) /* ref:sc_lines_ee_gate_p1_n */,
    .p[1].msr = UINT32_C(0x00008000) /* ref:sc_lines_ee_gate_p1_msr */,
    .p[1].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p1_srr0 */,
    .p[1].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p1_srr1 */,
    .p[1].intsr = UINT32_C(0x00010100) /* ref:sc_lines_ee_gate_p1_intsr */,
    .p[1].intmr = UINT32_C(0x00000100) /* ref:sc_lines_ee_gate_p1_intmr */,
    .p[1].pending = UINT32_C(0x00000005) /* ref:sc_lines_ee_gate_p1_pending */,
    .p[1].ext = UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p1_ext */,
    .p[2].n = UINT32_C(0x00002EF5) /* ref:sc_lines_ee_gate_p2_n */,
    .p[2].msr = UINT32_C(0x00008000) /* ref:sc_lines_ee_gate_p2_msr */,
    .p[2].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_ee_gate_p2_srr0 */,
    .p[2].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_ee_gate_p2_srr1 */,
    .p[2].intsr = UINT32_C(0x00010000) /* ref:sc_lines_ee_gate_p2_intsr */,
    .p[2].intmr = UINT32_C(0x00000100) /* ref:sc_lines_ee_gate_p2_intmr */,
    .p[2].pending = UINT32_C(0x00000000) /* ref:sc_lines_ee_gate_p2_pending */,
    .p[2].ext = UINT32_C(0x00000001) /* ref:sc_lines_ee_gate_p2_ext */,
};
static const fact F_REENTRY_NOACK = {
    .deliveries = UINT32_C(0x0000000A) /* ref:sc_lines_reentry_noack_deliveries */,
    .retired = UINT32_C(0x00002856) /* ref:sc_lines_reentry_noack_retired */,
    .ticks = UINT32_C(0x00007902) /* ref:sc_lines_reentry_noack_ticks */,
    .tb = UINT32_C(0x00000A15) /* ref:sc_lines_reentry_noack_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_reentry_noack_msr */,
    .srr0 = UINT32_C(0x80003128) /* ref:sc_lines_reentry_noack_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_reentry_noack_srr1 */,
    .pc = UINT32_C(0x80003128) /* ref:sc_lines_reentry_noack_pc */,
    .ext = UINT32_C(0x0000000A) /* ref:sc_lines_reentry_noack_ext */,
    .d[0].before = UINT32_C(0x00002838) /* ref:sc_lines_reentry_noack_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_reentry_noack_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_reentry_noack_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_reentry_noack_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_reentry_noack_d0_cause */,
    .d[1].before = UINT32_C(0x0000283B) /* ref:sc_lines_reentry_noack_d1_before */,
    .d[1].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_reentry_noack_d1_srr0 */,
    .d[1].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_reentry_noack_d1_srr1 */,
    .d[1].msr = UINT32_C(0x00000000) /* ref:sc_lines_reentry_noack_d1_msr */,
    .d[1].cause = UINT32_C(0x00010100) /* ref:sc_lines_reentry_noack_d1_cause */,
    .p[0].n = UINT32_C(0x00002856) /* ref:sc_lines_reentry_noack_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_reentry_noack_p0_msr */,
    .p[0].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_reentry_noack_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_reentry_noack_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_reentry_noack_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_reentry_noack_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000005) /* ref:sc_lines_reentry_noack_p0_pending */,
    .p[0].ext = UINT32_C(0x0000000A) /* ref:sc_lines_reentry_noack_p0_ext */,
};
static const fact F_REENTRY_ACK = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_reentry_ack_deliveries */,
    .retired = UINT32_C(0x00002842) /* ref:sc_lines_reentry_ack_retired */,
    .ticks = UINT32_C(0x000078C6) /* ref:sc_lines_reentry_ack_ticks */,
    .tb = UINT32_C(0x00000A10) /* ref:sc_lines_reentry_ack_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_reentry_ack_msr */,
    .srr0 = UINT32_C(0x80003128) /* ref:sc_lines_reentry_ack_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_reentry_ack_srr1 */,
    .pc = UINT32_C(0x80003128) /* ref:sc_lines_reentry_ack_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_reentry_ack_ext */,
    .d[0].before = UINT32_C(0x00002838) /* ref:sc_lines_reentry_ack_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_reentry_ack_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_reentry_ack_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_reentry_ack_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_reentry_ack_d0_cause */,
    .p[0].n = UINT32_C(0x00002842) /* ref:sc_lines_reentry_ack_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_reentry_ack_p0_msr */,
    .p[0].srr0 = UINT32_C(0x80003128) /* ref:sc_lines_reentry_ack_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_reentry_ack_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010000) /* ref:sc_lines_reentry_ack_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_reentry_ack_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000000) /* ref:sc_lines_reentry_ack_p0_pending */,
    .p[0].ext = UINT32_C(0x00000001) /* ref:sc_lines_reentry_ack_p0_ext */,
};
static const fact F_SIX_ACCESS = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_6c_access_deliveries */,
    .retired = UINT32_C(0x00002840) /* ref:sc_lines_6c_access_retired */,
    .ticks = UINT32_C(0x000078C0) /* ref:sc_lines_6c_access_ticks */,
    .tb = UINT32_C(0x00000A10) /* ref:sc_lines_6c_access_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_6c_access_msr */,
    .srr0 = UINT32_C(0x80003134) /* ref:sc_lines_6c_access_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_6c_access_srr1 */,
    .pc = UINT32_C(0x80003134) /* ref:sc_lines_6c_access_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_6c_access_ext */,
    .d[0].before = UINT32_C(0x00002838) /* ref:sc_lines_6c_access_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_6c_access_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_6c_access_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_6c_access_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_6c_access_d0_cause */,
    .p[0].n = UINT32_C(0x00002838) /* ref:sc_lines_6c_access_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_6c_access_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_6c_access_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_6c_access_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_6c_access_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_6c_access_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000005) /* ref:sc_lines_6c_access_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_6c_access_p0_ext */,
    .p[1].n = UINT32_C(0x00002840) /* ref:sc_lines_6c_access_p1_n */,
    .p[1].msr = UINT32_C(0x00008000) /* ref:sc_lines_6c_access_p1_msr */,
    .p[1].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_6c_access_p1_srr0 */,
    .p[1].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_6c_access_p1_srr1 */,
    .p[1].intsr = UINT32_C(0x00010000) /* ref:sc_lines_6c_access_p1_intsr */,
    .p[1].intmr = UINT32_C(0x00000100) /* ref:sc_lines_6c_access_p1_intmr */,
    .p[1].pending = UINT32_C(0x00000000) /* ref:sc_lines_6c_access_p1_pending */,
    .p[1].ext = UINT32_C(0x00000001) /* ref:sc_lines_6c_access_p1_ext */,
};
static const fact F_SIX_NOOP = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_6c_noop_deliveries */,
    .retired = UINT32_C(0x00002840) /* ref:sc_lines_6c_noop_retired */,
    .ticks = UINT32_C(0x000078C0) /* ref:sc_lines_6c_noop_ticks */,
    .tb = UINT32_C(0x00000A10) /* ref:sc_lines_6c_noop_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_6c_noop_msr */,
    .srr0 = UINT32_C(0x80003134) /* ref:sc_lines_6c_noop_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_6c_noop_srr1 */,
    .pc = UINT32_C(0x80003134) /* ref:sc_lines_6c_noop_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_6c_noop_ext */,
    .d[0].before = UINT32_C(0x00002838) /* ref:sc_lines_6c_noop_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_6c_noop_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_6c_noop_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_6c_noop_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_6c_noop_d0_cause */,
    .p[0].n = UINT32_C(0x00002838) /* ref:sc_lines_6c_noop_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_6c_noop_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_6c_noop_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_6c_noop_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_6c_noop_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_6c_noop_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000005) /* ref:sc_lines_6c_noop_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_6c_noop_p0_ext */,
    .p[1].n = UINT32_C(0x00002840) /* ref:sc_lines_6c_noop_p1_n */,
    .p[1].msr = UINT32_C(0x00008000) /* ref:sc_lines_6c_noop_p1_msr */,
    .p[1].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_6c_noop_p1_srr0 */,
    .p[1].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_6c_noop_p1_srr1 */,
    .p[1].intsr = UINT32_C(0x00010000) /* ref:sc_lines_6c_noop_p1_intsr */,
    .p[1].intmr = UINT32_C(0x00000100) /* ref:sc_lines_6c_noop_p1_intmr */,
    .p[1].pending = UINT32_C(0x00000000) /* ref:sc_lines_6c_noop_p1_pending */,
    .p[1].ext = UINT32_C(0x00000001) /* ref:sc_lines_6c_noop_p1_ext */,
};
static const fact F_SI_TC = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_si_tc_deliveries */,
    .retired = UINT32_C(0x00000011) /* ref:sc_lines_si_tc_retired */,
    .ticks = UINT32_C(0x00000033) /* ref:sc_lines_si_tc_ticks */,
    .tb = UINT32_C(0x00000004) /* ref:sc_lines_si_tc_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_si_tc_msr */,
    .srr0 = UINT32_C(0x80003124) /* ref:sc_lines_si_tc_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_si_tc_srr1 */,
    .pc = UINT32_C(0x80003124) /* ref:sc_lines_si_tc_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_si_tc_ext */,
    .d[0].before = UINT32_C(0x00000009) /* ref:sc_lines_si_tc_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003124) /* ref:sc_lines_si_tc_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_si_tc_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_si_tc_d0_msr */,
    .d[0].cause = UINT32_C(0x00010008) /* ref:sc_lines_si_tc_d0_cause */,
    .p[0].n = UINT32_C(0x00000011) /* ref:sc_lines_si_tc_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_si_tc_p0_msr */,
    .p[0].srr0 = UINT32_C(0x80003124) /* ref:sc_lines_si_tc_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_si_tc_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010000) /* ref:sc_lines_si_tc_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000008) /* ref:sc_lines_si_tc_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000000) /* ref:sc_lines_si_tc_p0_pending */,
    .p[0].ext = UINT32_C(0x00000001) /* ref:sc_lines_si_tc_p0_ext */,
};
static const fact F_SI_TC_NOMASK = {
    .deliveries = UINT32_C(0x00000000) /* ref:sc_lines_si_tc_nomask_deliveries */,
    .retired = UINT32_C(0x00000011) /* ref:sc_lines_si_tc_nomask_retired */,
    .ticks = UINT32_C(0x00000033) /* ref:sc_lines_si_tc_nomask_ticks */,
    .tb = UINT32_C(0x00000004) /* ref:sc_lines_si_tc_nomask_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_si_tc_nomask_msr */,
    .srr0 = UINT32_C(0x00000000) /* ref:sc_lines_si_tc_nomask_srr0 */,
    .srr1 = UINT32_C(0x00000000) /* ref:sc_lines_si_tc_nomask_srr1 */,
    .pc = UINT32_C(0x80003124) /* ref:sc_lines_si_tc_nomask_pc */,
    .ext = UINT32_C(0x00000000) /* ref:sc_lines_si_tc_nomask_ext */,
    .p[0].n = UINT32_C(0x00000011) /* ref:sc_lines_si_tc_nomask_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_si_tc_nomask_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_si_tc_nomask_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_si_tc_nomask_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010000) /* ref:sc_lines_si_tc_nomask_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000008) /* ref:sc_lines_si_tc_nomask_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000000) /* ref:sc_lines_si_tc_nomask_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_si_tc_nomask_p0_ext */,
};
static const fact F_SI_POLL = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_lines_si_poll_deliveries */,
    .retired = UINT32_C(0x002A6B19) /* ref:sc_lines_si_poll_retired */,
    .ticks = UINT32_C(0x007F414B) /* ref:sc_lines_si_poll_ticks */,
    .tb = UINT32_C(0x000A9AC6) /* ref:sc_lines_si_poll_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_si_poll_msr */,
    .srr0 = UINT32_C(0x80003138) /* ref:sc_lines_si_poll_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_si_poll_srr1 */,
    .pc = UINT32_C(0x80003138) /* ref:sc_lines_si_poll_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_lines_si_poll_ext */,
    .d[0].before = UINT32_C(0x002A6B10) /* ref:sc_lines_si_poll_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003138) /* ref:sc_lines_si_poll_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_si_poll_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_si_poll_d0_msr */,
    .d[0].cause = UINT32_C(0x00010108) /* ref:sc_lines_si_poll_d0_cause */,
    .p[0].n = UINT32_C(0x002A6B19) /* ref:sc_lines_si_poll_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_si_poll_p0_msr */,
    .p[0].srr0 = UINT32_C(0x80003138) /* ref:sc_lines_si_poll_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_si_poll_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_si_poll_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000008) /* ref:sc_lines_si_poll_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000000) /* ref:sc_lines_si_poll_p0_pending */,
    .p[0].ext = UINT32_C(0x00000001) /* ref:sc_lines_si_poll_p0_ext */,
};
static const fact F_SI_POLL_NOMASK = {
    .deliveries = UINT32_C(0x00000000) /* ref:sc_lines_si_poll_nomask_deliveries */,
    .retired = UINT32_C(0x002A6B19) /* ref:sc_lines_si_poll_nomask_retired */,
    .ticks = UINT32_C(0x007F414B) /* ref:sc_lines_si_poll_nomask_ticks */,
    .tb = UINT32_C(0x000A9AC6) /* ref:sc_lines_si_poll_nomask_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_si_poll_nomask_msr */,
    .srr0 = UINT32_C(0x00000000) /* ref:sc_lines_si_poll_nomask_srr0 */,
    .srr1 = UINT32_C(0x00000000) /* ref:sc_lines_si_poll_nomask_srr1 */,
    .pc = UINT32_C(0x80003138) /* ref:sc_lines_si_poll_nomask_pc */,
    .ext = UINT32_C(0x00000000) /* ref:sc_lines_si_poll_nomask_ext */,
    .p[0].n = UINT32_C(0x002A6B19) /* ref:sc_lines_si_poll_nomask_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_si_poll_nomask_p0_msr */,
    .p[0].srr0 = UINT32_C(0x00000000) /* ref:sc_lines_si_poll_nomask_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00000000) /* ref:sc_lines_si_poll_nomask_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010100) /* ref:sc_lines_si_poll_nomask_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000008) /* ref:sc_lines_si_poll_nomask_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000000) /* ref:sc_lines_si_poll_nomask_p0_pending */,
    .p[0].ext = UINT32_C(0x00000000) /* ref:sc_lines_si_poll_nomask_p0_ext */,
};
static const fact F_SPLIT_NOMINAL = {
    .deliveries = UINT32_C(0x00000002) /* ref:sc_lines_split_nominal_deliveries */,
    .retired = UINT32_C(0x000050E4) /* ref:sc_lines_split_nominal_retired */,
    .ticks = UINT32_C(0x0001150C) /* ref:sc_lines_split_nominal_ticks */,
    .tb = UINT32_C(0x00001716) /* ref:sc_lines_split_nominal_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_split_nominal_msr */,
    .srr0 = UINT32_C(0x80003134) /* ref:sc_lines_split_nominal_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_split_nominal_srr1 */,
    .pc = UINT32_C(0x80003134) /* ref:sc_lines_split_nominal_pc */,
    .ext = UINT32_C(0x00000002) /* ref:sc_lines_split_nominal_ext */,
    .d[0].before = UINT32_C(0x00002838) /* ref:sc_lines_split_nominal_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_split_nominal_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_split_nominal_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_split_nominal_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_split_nominal_d0_cause */,
    .d[1].before = UINT32_C(0x000050D8) /* ref:sc_lines_split_nominal_d1_before */,
    .d[1].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_split_nominal_d1_srr0 */,
    .d[1].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_split_nominal_d1_srr1 */,
    .d[1].msr = UINT32_C(0x00000000) /* ref:sc_lines_split_nominal_d1_msr */,
    .d[1].cause = UINT32_C(0x00010100) /* ref:sc_lines_split_nominal_d1_cause */,
    .p[0].n = UINT32_C(0x000050E4) /* ref:sc_lines_split_nominal_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_split_nominal_p0_msr */,
    .p[0].srr0 = UINT32_C(0x80003134) /* ref:sc_lines_split_nominal_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_split_nominal_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010000) /* ref:sc_lines_split_nominal_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_split_nominal_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000000) /* ref:sc_lines_split_nominal_p0_pending */,
    .p[0].ext = UINT32_C(0x00000002) /* ref:sc_lines_split_nominal_p0_ext */,
};
static const fact F_SPLIT_REPROG = {
    .deliveries = UINT32_C(0x00000002) /* ref:sc_lines_split_reprogrammed_deliveries */,
    .retired = UINT32_C(0x00296DF0) /* ref:sc_lines_split_reprogrammed_retired */,
    .ticks = UINT32_C(0x007D7F94) /* ref:sc_lines_split_reprogrammed_ticks */,
    .tb = UINT32_C(0x000A754C) /* ref:sc_lines_split_reprogrammed_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_lines_split_reprogrammed_msr */,
    .srr0 = UINT32_C(0x80003144) /* ref:sc_lines_split_reprogrammed_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_lines_split_reprogrammed_srr1 */,
    .pc = UINT32_C(0x80003144) /* ref:sc_lines_split_reprogrammed_pc */,
    .ext = UINT32_C(0x00000002) /* ref:sc_lines_split_reprogrammed_ext */,
    .d[0].before = UINT32_C(0x00294D74) /* ref:sc_lines_split_reprogrammed_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003144) /* ref:sc_lines_split_reprogrammed_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_split_reprogrammed_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_lines_split_reprogrammed_d0_msr */,
    .d[0].cause = UINT32_C(0x00010100) /* ref:sc_lines_split_reprogrammed_d0_cause */,
    .d[1].before = UINT32_C(0x00296DE4) /* ref:sc_lines_split_reprogrammed_d1_before */,
    .d[1].srr0 = UINT32_C(0x80003144) /* ref:sc_lines_split_reprogrammed_d1_srr0 */,
    .d[1].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_split_reprogrammed_d1_srr1 */,
    .d[1].msr = UINT32_C(0x00000000) /* ref:sc_lines_split_reprogrammed_d1_msr */,
    .d[1].cause = UINT32_C(0x00010100) /* ref:sc_lines_split_reprogrammed_d1_cause */,
    .p[0].n = UINT32_C(0x00296DF0) /* ref:sc_lines_split_reprogrammed_p0_n */,
    .p[0].msr = UINT32_C(0x00008000) /* ref:sc_lines_split_reprogrammed_p0_msr */,
    .p[0].srr0 = UINT32_C(0x80003144) /* ref:sc_lines_split_reprogrammed_p0_srr0 */,
    .p[0].srr1 = UINT32_C(0x00008000) /* ref:sc_lines_split_reprogrammed_p0_srr1 */,
    .p[0].intsr = UINT32_C(0x00010000) /* ref:sc_lines_split_reprogrammed_p0_intsr */,
    .p[0].intmr = UINT32_C(0x00000100) /* ref:sc_lines_split_reprogrammed_p0_intmr */,
    .p[0].pending = UINT32_C(0x00000000) /* ref:sc_lines_split_reprogrammed_p0_pending */,
    .p[0].ext = UINT32_C(0x00000002) /* ref:sc_lines_split_reprogrammed_p0_ext */,
};
static const fact F_TRACER = {
    .deliveries = UINT32_C(0x00000001) /* ref:sc_tracer_deliveries */,
    .retired = UINT32_C(0x00000006) /* ref:sc_tracer_retired */,
    .ticks = UINT32_C(0x00000012) /* ref:sc_tracer_ticks */,
    .tb = UINT32_C(0x00000001) /* ref:sc_tracer_tb */,
    .msr = UINT32_C(0x00008000) /* ref:sc_tracer_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_tracer_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_tracer_srr1 */,
    .pc = UINT32_C(0x80003110) /* ref:sc_tracer_pc */,
    .ext = UINT32_C(0x00000001) /* ref:sc_tracer_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_tracer_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_tracer_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_tracer_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_tracer_d0_msr */,
    .d[0].cause = UINT32_C(0x00010000) /* ref:sc_tracer_d0_cause */,
};
static const uint32_t P_PI_REGS[] = {
    UINT32_C(0x3CE0CC00) /* lis r7,0xCC00 */,
    UINT32_C(0x81073000) /* lwz r8,0x3000(r7) */,
    UINT32_C(0x81273004) /* lwz r9,0x3004(r7) */,
    UINT32_C(0x3C60FFFF) /* lis r3,0xFFFF */,
    UINT32_C(0x6063FFFF) /* ori r3,r3,0xFFFF */,
    UINT32_C(0x90673000) /* stw r3,0x3000(r7) */,
    UINT32_C(0x81473000) /* lwz r10,0x3000(r7) */,
    UINT32_C(0x90673004) /* stw r3,0x3004(r7) */,
    UINT32_C(0x81673004) /* lwz r11,0x3004(r7) */,
    UINT32_C(0x38600108) /* li r3,0x108 */,
    UINT32_C(0x90673004) /* stw r3,0x3004(r7) */,
    UINT32_C(0x81873004) /* lwz r12,0x3004(r7) */,
    UINT32_C(0x60000000) /* nop */};
static const uint32_t FORM_WORD[] = {
    UINT32_C(0x81073001) /* lwz r8,0x3001(r7) */,
    UINT32_C(0x90673001) /* stw r3,0x3001(r7) */,
    UINT32_C(0x81073002) /* lwz r8,0x3002(r7) */,
    UINT32_C(0x90673002) /* stw r3,0x3002(r7) */,
    UINT32_C(0x81073003) /* lwz r8,0x3003(r7) */,
    UINT32_C(0x90673003) /* stw r3,0x3003(r7) */,
    UINT32_C(0x81073005) /* lwz r8,0x3005(r7) */,
    UINT32_C(0x90673005) /* stw r3,0x3005(r7) */,
    UINT32_C(0x81073006) /* lwz r8,0x3006(r7) */,
    UINT32_C(0x90673006) /* stw r3,0x3006(r7) */,
    UINT32_C(0x81073007) /* lwz r8,0x3007(r7) */,
    UINT32_C(0x90673007) /* stw r3,0x3007(r7) */,
    UINT32_C(0x81073008) /* lwz r8,0x3008(r7) */,
    UINT32_C(0x90673008) /* stw r3,0x3008(r7) */,
    UINT32_C(0x8107300C) /* lwz r8,0x300C(r7) */,
    UINT32_C(0x9067300C) /* stw r3,0x300C(r7) */,
    UINT32_C(0x81073010) /* lwz r8,0x3010(r7) */,
    UINT32_C(0x90673010) /* stw r3,0x3010(r7) */,
    UINT32_C(0x81072FFC) /* lwz r8,0x2FFC(r7) */,
    UINT32_C(0x90672FFC) /* stw r3,0x2FFC(r7) */};
static const uint32_t FORM_HALF[] = {
    UINT32_C(0xA1073000) /* lhz r8,0x3000(r7) */,
    UINT32_C(0xB0673000) /* sth r3,0x3000(r7) */,
    UINT32_C(0xA1073002) /* lhz r8,0x3002(r7) */,
    UINT32_C(0xB0673002) /* sth r3,0x3002(r7) */,
    UINT32_C(0xA1073004) /* lhz r8,0x3004(r7) */,
    UINT32_C(0xB0673004) /* sth r3,0x3004(r7) */,
    UINT32_C(0xA1073006) /* lhz r8,0x3006(r7) */,
    UINT32_C(0xB0673006) /* sth r3,0x3006(r7) */,
    UINT32_C(0xA1073008) /* lhz r8,0x3008(r7) */,
    UINT32_C(0xB0673008) /* sth r3,0x3008(r7) */};
static const uint32_t FORM_BYTE[] = {
    UINT32_C(0x98673000) /* stb r3,0x3000(r7) */,
    UINT32_C(0x98673001) /* stb r3,0x3001(r7) */,
    UINT32_C(0x98673004) /* stb r3,0x3004(r7) */,
    UINT32_C(0x98673005) /* stb r3,0x3005(r7) */};
static const uint32_t FORM_GOOD[] = {
    UINT32_C(0x81073000) /* lwz r8,0x3000(r7) */,
    UINT32_C(0x90673000) /* stw r3,0x3000(r7) */,
    UINT32_C(0x81073004) /* lwz r8,0x3004(r7) */,
    UINT32_C(0x90673004) /* stw r3,0x3004(r7) */};
static const label LABELS[] = {
    {"pi_cause_write_ignored", "project-defined"},
    {"pi_bit16_constant", "project-defined"},
    {"pi_mask_width_3fff", "project-defined"},
    {"pi_mask_reset_zero", "project-defined"},
    {"vi_line_formula", "single-source"},
    {"vi_di_target_width", "project-defined"},
    {"si_line_formula", "single-source"},
    {"si_line_tcint_at_store", "project-defined"},
    {"vi_clock_jump_reanchor", "project-defined"},
    {"vi_timing_latch_field_start", "single-source"},
    {"vi_field_start_compare_width", "project-defined"},
    {"vi_di_compare_half_line_granularity", "single-source"},
    {"si_line_poll_set_rule", "project-defined"},
    {"si_line_rdstint_or_of_rdst", "single-source"},
    {"vi_level_reentry_without_ack", "project-defined"},
    {"vi_disabled_source_status_readable", "project-defined"},
    {"vi_di_reset_enables", "project-defined"},
    {"vi_di_store_clears_status_only", "single-source"},
    {"pi_mask_zero_blocks_line", "project-defined"},
    {"int_state_pi_mask_in_hash", "project-defined"},
    {"vi_reg_6c_mask", "single-source"},
    {"vi_reg_6c_reset", "single-source"},
    {"vi_reg_6c_reset_source_conflict", "project-defined"},
    {"int_state_layout_contract", "project-defined"},
};
/* END generated */

#define S(id, scenario_name, mainrow, handlerrow, padflag, jr, jt) \
    static const scn S_##id = {scenario_name, &(mainrow), (handlerrow), &F_##id, (padflag), (jr), (jt)}
S(DI0, "lines_di0", R_INT_LINES_DI0_MAIN, &R_INT_LINES_DI0_HANDLER, 0, 0, 0);
S(DI1, "lines_di1", R_INT_LINES_DI1_MAIN, &R_INT_LINES_DI1_HANDLER, 0, 0, 0);
S(DI2, "lines_di2", R_INT_LINES_DI2_MAIN, &R_INT_LINES_DI2_HANDLER, 0, 0, 0);
S(DI3, "lines_di3", R_INT_LINES_DI3_MAIN, &R_INT_LINES_DI3_HANDLER, 0, 0, 0);
S(OR, "lines_or", R_INT_LINES_OR_MAIN, &R_INT_LINES_OR_HANDLER, 0, 0, 0);
S(DISABLED, "lines_disabled", R_INT_LINES_DISABLED_MAIN, &R_INT_VI_HANDLER, 0, 0, 0);
S(MASK_ZERO, "lines_mask_zero", R_INT_LINES_MASKZERO_MAIN, NULL, 0, 0, 0);
S(EE_GATE, "lines_ee_gate", R_INT_LINES_EE_MAIN, &R_INT_VI_HANDLER, 0, 0, 0);
S(REENTRY_NOACK, "lines_reentry_noack", R_INT_LINES_REENTRY_MAIN, &R_INT_LINES_HANDLER_NOACK, 0, 0, 0);
S(REENTRY_ACK, "lines_reentry_ack", R_INT_LINES_REENTRY_MAIN, &R_INT_LINES_HANDLER_VI_ACK, 0, 0, 0);
S(SIX_ACCESS, "lines_6c_access", R_INT_LINES_6C_ACCESS_MAIN, &R_INT_VI_HANDLER, 0, 0, 0);
S(SIX_NOOP, "lines_6c_noop", R_INT_LINES_6C_NOOP_MAIN, &R_INT_VI_HANDLER, 0, 0, 0);
S(SI_TC, "lines_si_tc", R_INT_SI_MAIN, &R_INT_SI_HANDLER, 0, 0, 0);
S(SI_TC_NOMASK, "lines_si_tc_nomask", R_INT_LINES_SI_NOMASK_MAIN, NULL, 0, 0, 0);
S(SI_POLL, "lines_si_poll", R_INT_LINES_SI_POLL_MAIN, &R_INT_LINES_SI_POLL_HANDLER, 1, 0, 0);
S(SI_POLL_NOMASK, "lines_si_poll_nomask", R_INT_LINES_SI_POLL_NOMASK_MAIN, NULL, 1, 0, 0);
S(SPLIT_NOMINAL, "lines_split_nominal", R_INT_LINES_SPLIT_NOMINAL_MAIN, &R_INT_LINES_SPLIT_NOMINAL_HANDLER, 0, JUMP_NOMINAL_RETIRED, JUMP_NOMINAL_TICK);
S(SPLIT_REPROG, "lines_split_reprogrammed", R_INT_LINES_SPLIT_REPROG_MAIN, &R_INT_LINES_SPLIT_REPROG_HANDLER, 0, JUMP_REPROG_RETIRED, JUMP_REPROG_TICK);
S(TRACER, "tracer", R_INT_TRACER_MAIN, &R_INT_TRACER_HANDLER, 0, 0, 0);

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

#define IMAGE_BYTES 2048u
#define MAX_WORDS ((IMAGE_BYTES - 256u) / 4u)
/* DOL image: header (256 bytes), a text section at ENTRY of the main words and, when handler words are given, a second text
 * section at the external vector. Returns the image size. */
static size_t dol_image(const uint32_t *words, size_t count, const uint32_t *handler, size_t handler_count, uint8_t *bytes) {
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

/* Any profile from literal words (synthetic through gc_create, the rest through the options constructor). */
static int build_words(const uint32_t *words, size_t count, const uint32_t *handler, size_t handler_count, gc_profile_id profile,
                       gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    if (!count || count + handler_count > MAX_WORDS) return 0;
    if (profile == GC_PROFILE_SYNTHETIC) {
        uint8_t small[256] = {0};
        if (count > 64) return 0;
        for (size_t i = 0; i < count; ++i) put(small + 4 * i, words[i]);
        return gc_create(small, count * 4, out) == GC_OK;
    }
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, bytes, dol_image(words, count, handler, handler_count, bytes), out) == GC_OK;
}

static int build_scn(const scn *s, gc_machine **out) {
    const row *h = s->handler;
    CHECK(build_words(s->main->words, s->main->n, h ? h->words : NULL, h ? h->n : 0u, GC_PROFILE_HOMEBREW_INT, out));
    if (s->pad) {
        gc_pad_port pad;
        memset(&pad, 0, sizeof(pad));
        pad.struct_size = (uint32_t)sizeof(pad); pad.device = GC_PAD_STANDARD;
        CHECK(gc_set_pad_port(*out, 0, &pad) == GC_OK); /* the read-status poll needs a responder on port 0 */
    }
    return 0;
}

static const gc_profile_id legacy_profiles[] = {GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI,
                                                GC_PROFILE_HOMEBREW_SI};

/* Everything observable at one point: registers, the public interrupt inspector, the private hash, guest ticks and time base. */
typedef struct { gc_registers regs; gc_interrupt_state is; uint64_t hash, ticks, timebase; } state;

static int read_is(const gc_machine *m, gc_interrupt_state *s) {
    memset(s, 0xA5, sizeof(*s));
    s->struct_size = (uint32_t)sizeof(*s);
    CHECK(gc_read_interrupt_state(m, s) == GC_OK);
    return 0;
}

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

/* A run position: the machine, the retired count, and the one clock jump of the scenario (applied at the retired count where
 * the host ends a call; `shift` moves it for the wrong-split model). */
typedef struct { gc_machine *m; const scn *s; uint32_t pos, jump_at; int jumped; } runner;

static int advance_exact(gc_machine *m, uint32_t n) {
    gc_progress pr;
    const gc_status status = gc_advance(m, n, &pr);
    if (status != GC_OK || pr.retired != n || pr.stop != GC_BUDGET_EXHAUSTED)
        fprintf(stderr, "advance %u: status %d retired %u stop %d pc %08X word %08X\n", (unsigned)n, (int)status,
                (unsigned)pr.retired, (int)pr.stop, (unsigned)pr.pc, (unsigned)pr.instruction);
    CHECK(status == GC_OK && pr.retired == n && pr.stop == GC_BUDGET_EXHAUSTED);
    return 0;
}

static int runner_open(runner *r, const scn *s, uint32_t shift) {
    memset(r, 0, sizeof(*r));
    r->s = s;
    r->jump_at = s->jump_r ? s->jump_r + shift : 0u;
    return build_scn(s, &r->m);
}

/* Run to retired count `target` in calls of at most `cap`. The jump point is a forced cut: a call never spans it, and the
 * jump is applied when the run stands on it. */
static int step_to(runner *r, uint32_t target, uint32_t cap) {
    if (cap > GC_MAX_BUDGET) cap = GC_MAX_BUDGET;
    while (r->pos < target) {
        uint32_t next = target;
        if (r->jump_at && !r->jumped && r->pos < r->jump_at && next > r->jump_at) next = r->jump_at;
        if (next - r->pos > cap) next = r->pos + cap;
        if (advance_exact(r->m, next - r->pos)) return 1;
        r->pos = next;
        if (r->jump_at && !r->jumped && r->pos == r->jump_at) {
            if (!gc_test_time_set_ticks(r->m, r->s->jump_t)) return 1;
            r->jumped = 1;
        }
    }
    return 0;
}

/* The inspector's pending word is the delivery rule on the cause and mask, never a stored line: the external bit equals a
 * nonzero cause-and-mask intersection (the test line is not used in the device runs) and the deliverable bit equals EE with a
 * source present. */
static int invariants(const gc_interrupt_state *s) {
    const int ext = (s->pi_intsr & s->pi_intmr) != 0;
    const int source = (s->pending & (BIT_EXTERNAL | BIT_DECREMENTER)) != 0;
    CHECK(((s->pending & BIT_EXTERNAL) != 0) == ext);
    CHECK(((s->pending & BIT_DELIVERABLE) != 0) == (((s->msr & MSR_EE) != 0) && source));
    CHECK((s->pi_intsr & PI_BIT16) != 0 && s->pi_intmr <= PI_MASK_WIDTH);
    return 0;
}

static int probe_matches(const gc_interrupt_state *s, const pfact *p) {
    CHECK(s->msr == p->msr && s->srr0 == p->srr0 && s->srr1 == p->srr1);
    CHECK(s->pi_intsr == p->intsr && s->pi_intmr == p->intmr && s->pending == p->pending);
    CHECK(s->taken_external == p->ext && s->taken_decrementer == 0);
    CHECK(s->flags == 0 && s->reserved == 0);
    return 0;
}

/* The final state against the oracle's scenario outputs. */
static int expect_end(const scn *s, const state *st) {
    const fact *f = s->f;
    CHECK(st->regs.pc == f->pc);
    CHECK(st->is.msr == f->msr && st->is.srr0 == f->srr0 && st->is.srr1 == f->srr1);
    CHECK(st->is.taken_external == f->ext && st->is.taken_decrementer == 0 && f->deliveries == f->ext);
    CHECK(st->ticks == f->ticks && st->timebase == f->tb);
    CHECK(invariants(&st->is) == 0);
    return 0;
}

/* One partition: calls of `step` instructions (uniform), or a seeded random size in 1 to `density` (random); the jump point is
 * forced into every partition. With `check` every call end is checked against the invariants of the delivery rule. */
typedef struct { uint32_t uniform, density, seed; } part;

static uint32_t part_next(part *p) {
    if (p->uniform) return p->uniform;
    p->seed ^= p->seed << 13; p->seed ^= p->seed >> 17; p->seed ^= p->seed << 5;
    return 1u + p->seed % p->density;
}

static int run_part(const scn *s, part p, uint32_t shift, int check, state *out) {
    runner r;
    CHECK(runner_open(&r, s, shift) == 0);
    while (r.pos < s->f->retired) {
        uint32_t next = r.pos + part_next(&p);
        if (next > s->f->retired) next = s->f->retired;
        if (step_to(&r, next, GC_MAX_BUDGET)) { gc_destroy(r.m); return 1; }
        if (check) {
            gc_interrupt_state is;
            if (read_is(r.m, &is) || invariants(&is)) { gc_destroy(r.m); return 1; }
        }
    }
    CHECK(r.jumped == (s->jump_r != 0u));
    int rc = capture(r.m, out);
    gc_destroy(r.m);
    return rc;
}

/* One scenario against every oracle output with the machine stopped at the oracle's points: at each probe the inspector equals the
 * oracle's probe; just before delivery k the entry is not yet taken; one retired handler instruction after it the entry is taken
 * with the oracle's SRR0, SRR1 and MSR, the vector's second word is the next pc and r8 holds the cause the oracle derived (every
 * handler of these scenarios starts by loading the PI cause into r8); at the end the registers and counters equal the oracle's.
 * `out` receives the end state of this single-call run. */
typedef struct { uint32_t n; int kind; unsigned k; } obs;

static int obs_less(const obs *a, const obs *b) { return a->n < b->n; }

static int scn_observed(const scn *s, state *out) {
    obs list[16];
    size_t count = 0;
    const fact *f = s->f;
    const unsigned nd = f->deliveries < 2u ? f->deliveries : 2u;
    runner r;
    uint32_t snap[16];
    for (unsigned k = 0; k < nd; ++k) {
        list[count++] = (obs){f->d[k].before, 1, k};
        list[count++] = (obs){f->d[k].before + 1u, 2, k};
    }
    for (unsigned k = 0; k < COUNT(f->p); ++k)
        if (f->p[k].n) list[count++] = (obs){f->p[k].n, 0, k};
    for (size_t i = 1; i < count; ++i)
        for (size_t j = i; j > 0 && obs_less(&list[j], &list[j - 1]); --j) { obs t = list[j]; list[j] = list[j - 1]; list[j - 1] = t; }
    CHECK(runner_open(&r, s, 0) == 0);
    for (size_t i = 0; i < count; ++i) {
        gc_interrupt_state is;
        gc_registers regs;
        CHECK(list[i].n <= f->retired);
        if (step_to(&r, list[i].n, GC_MAX_BUDGET)) { gc_destroy(r.m); return 1; }
        if (read_is(r.m, &is)) { gc_destroy(r.m); return 1; }
        if (list[i].kind == 0) {
            const pfact *p = &f->p[list[i].k];
            if (probe_matches(&is, p) || invariants(&is)) { gc_destroy(r.m); return 1; }
        } else if (list[i].kind == 1) {
            CHECK(is.taken_external == list[i].k);
        } else {
            const dfact *d = &f->d[list[i].k];
            CHECK(is.taken_external == list[i].k + 1u && is.taken_decrementer == 0);
            CHECK(is.srr0 == d->srr0 && is.srr1 == d->srr1 && is.msr == d->msr);
            CHECK(gc_read_registers(r.m, &regs) == GC_OK && regs.pc == VEC_EXT + 4u && regs.gpr[8] == d->cause);
        }
    }
    CHECK(step_to(&r, f->retired, GC_MAX_BUDGET) == 0 && r.jumped == (s->jump_r != 0u));
    CHECK(gc_test_int_snapshot(r.m, snap) == 1 && snap[3] == 0 && snap[13] <= PI_MASK_WIDTH); /* the host test line was never used */
    {
        int rc = capture(r.m, out);
        gc_destroy(r.m);
        if (rc) return 1;
    }
    CHECK(expect_end(s, out) == 0);
    return 0;
}

/* Run a scenario's main row with one word replaced (a variant of the oracle row) to its budget and report the entry count. */
static int variant_entries(const scn *s, size_t word, uint32_t value, uint64_t *entries) {
    row v = *s->main;
    gc_machine *m = NULL;
    uint32_t pos = 0;
    gc_interrupt_state is;
    const row *h = s->handler;
    CHECK(word < v.n);
    v.words[word] = value;
    CHECK(build_words(v.words, v.n, h ? h->words : NULL, h ? h->n : 0u, GC_PROFILE_HOMEBREW_INT, &m));
    while (pos < s->f->retired) {
        const uint32_t left = s->f->retired - pos;
        const uint32_t step = left > GC_MAX_BUDGET ? GC_MAX_BUDGET : left;
        if (advance_exact(m, step)) { gc_destroy(m); return 1; }
        pos += step;
    }
    CHECK(read_is(m, &is) == 0);
    *entries = is.taken_external;
    gc_destroy(m);
    return 0;
}

/* One access in a fresh machine of `profile`: r7 holds the hardware base, r3 holds all ones, an optional store before it, then
 * the access word. A faulting access stops with a memory fault at that instruction: nothing retired, registers, interrupt hash,
 * SI hash and ticks unchanged. `expect_fault` false asserts the access retires. Returns 0 when the outcome is as expected. */
static int access_outcome(gc_profile_id profile, uint32_t pre_word, int slot, uint32_t slot_value, uint32_t access_word, int expect_fault) {
    gc_machine *m = NULL; gc_progress pr; gc_registers before, after; uint32_t snap[16]; uint64_t hash_int, hash_si, t0 = 0, t1 = 0;
    uint32_t words[6] = {UINT32_C(0x3CE0CC00) /* lis r7,0xCC00 */, UINT32_C(0x3C60FFFF) /* lis r3,0xFFFF */,
                         UINT32_C(0x6063FFFF) /* ori r3,r3,0xFFFF */, 0, 0, UINT32_C(0x60000000) /* nop */};
    size_t n = 3;
    if (pre_word) words[n++] = pre_word;
    words[n++] = access_word;
    words[n++] = UINT32_C(0x60000000);
    CHECK(build_words(words, n, NULL, 0, profile, &m));
    CHECK(gc_advance(m, (uint32_t)(n - 2), &pr) == GC_OK && pr.retired == n - 2 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &before) == GC_OK && before.gpr[7] == UINT32_C(0xCC000000) && before.gpr[3] == UINT32_C(0xFFFFFFFF));
    hash_int = gc_test_int_state_hash(m); hash_si = gc_test_si_state_hash(m);
    if (profile >= GC_PROFILE_HOMEBREW_VI) {
        gc_guest_time t;
        memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK);
        t0 = t.ticks;
    }
    CHECK(gc_advance(m, 1, &pr) == GC_OK);
    if (expect_fault) {
        CHECK(pr.stop == GC_MEMORY_FAULT && pr.retired == 0 && pr.instruction == access_word && pr.pc == before.pc);
        CHECK(gc_read_registers(m, &after) == GC_OK && memcmp(&before, &after, sizeof(before)) == 0);
        CHECK(gc_test_int_state_hash(m) == hash_int && gc_test_si_state_hash(m) == hash_si);
        if (profile >= GC_PROFILE_HOMEBREW_VI) {
            gc_guest_time t;
            memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
            CHECK(gc_read_guest_time(m, &t) == GC_OK);
            t1 = t.ticks;
            CHECK(t1 == t0);
        }
        if (profile == GC_PROFILE_HOMEBREW_INT && slot >= 0) CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[slot] == slot_value);
    } else {
        CHECK(pr.stop == GC_BUDGET_EXHAUSTED && pr.retired == 1);
        (void)t0; (void)t1; (void)snap; (void)slot; (void)slot_value;
    }
    gc_destroy(m);
    return 0;
}

/* PI cause and mask registers on the interrupt profile: reset reads, cause writes ignored, the mask stored under 0x3FFF, the
 * cause bits following their sources exactly, and a mask naming both sources enabling each of them. */
static int int_pi_registers(void) {
    gc_machine *m = NULL; gc_progress pr; gc_registers regs; uint32_t snap[16]; uint64_t hash;
    CHECK(sizeof(P_PI_REGS) / 4 == 13);
    CHECK(build_words(P_PI_REGS, COUNT(P_PI_REGS), NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[13] == PI_MASK_RESET);
    CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[8] == PI_BIT16 && regs.gpr[9] == PI_MASK_RESET && regs.gpr[7] + 0x3000u == PI_CAUSE_ADDR);
    CHECK(gc_advance(m, 2, &pr) == GC_OK && pr.retired == 2);
    hash = gc_test_int_state_hash(m);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && gc_test_int_state_hash(m) == hash); /* cause store: nothing changes */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[10] == PI_BIT16);
    CHECK(gc_advance(m, 2, &pr) == GC_OK && pr.retired == 2);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[11] == PI_MASK_ALL_ONES_STORED && regs.gpr[11] <= PI_MASK_WIDTH);
    CHECK(gc_test_int_state_hash(m) != hash && gc_test_int_snapshot(m, snap) == 1 && snap[13] == PI_MASK_ALL_ONES_STORED);
    CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[12] == PI_MASK_BOTH);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[13] == PI_MASK_BOTH && (snap[13] & ~PI_MASK_WIDTH) == 0);
    CHECK(gc_reset(m) == GC_OK && gc_test_int_snapshot(m, snap) == 1 && snap[13] == PI_MASK_RESET);
    gc_destroy(m); m = NULL;
    /* The VI bit appears exactly at the raise, one instruction after the mask and the source are programmed, and not before. */
    {
        runner r;
        gc_interrupt_state is;
        CHECK(runner_open(&r, &S_DI0, 0) == 0);
        CHECK(step_to(&r, S_DI0.f->d[0].before - 1u, GC_MAX_BUDGET) == 0 && read_is(r.m, &is) == 0);
        CHECK(is.pi_intsr == PI_BIT16 && is.pi_intmr == PI_VI_BIT && (is.pending & BIT_EXTERNAL) == 0);
        CHECK(step_to(&r, S_DI0.f->d[0].before, GC_MAX_BUDGET) == 0 && read_is(r.m, &is) == 0);
        CHECK(is.pi_intsr == (PI_BIT16 | PI_VI_BIT) && (is.pending & BIT_EXTERNAL) != 0);
        gc_destroy(r.m);
        /* The SI bit appears at the first fetch after the transfer-start store, and not before. */
        CHECK(runner_open(&r, &S_SI_TC, 0) == 0);
        CHECK(step_to(&r, S_SI_TC.f->d[0].before - 1u, GC_MAX_BUDGET) == 0 && read_is(r.m, &is) == 0);
        CHECK(is.pi_intsr == PI_BIT16 && is.pi_intmr == PI_SI_BIT && (is.pending & BIT_EXTERNAL) == 0);
        CHECK(step_to(&r, S_SI_TC.f->d[0].before, GC_MAX_BUDGET) == 0 && read_is(r.m, &is) == 0);
        CHECK(is.pi_intsr == (PI_BIT16 | PI_SI_BIT) && (is.pending & BIT_EXTERNAL) != 0);
        gc_destroy(r.m);
    }
    /* A mask naming both sources enables each: the VI program and the SI program with the mask word li r3,0x108 enter at the
     * oracle's index (one entry), and a mask naming only the other source never enters. */
    {
        uint64_t entries = 0;
        CHECK(R_INT_LINES_DI0_MAIN.words[1] == UINT32_C(0x38600100) /* li r3,0x100 */);
        CHECK(variant_entries(&S_DI0, 1, UINT32_C(0x38600108) /* li r3,0x108 */, &entries) == 0 && entries == S_DI0.f->ext);
        CHECK(variant_entries(&S_DI0, 1, UINT32_C(0x38600008) /* li r3,8 */, &entries) == 0 && entries == 0u);
        CHECK(R_INT_SI_MAIN.words[1] == UINT32_C(0x38600008) /* li r3,8 */);
        CHECK(variant_entries(&S_SI_TC, 1, UINT32_C(0x38600108) /* li r3,0x108 */, &entries) == 0 && entries == S_SI_TC.f->ext);
        CHECK(variant_entries(&S_SI_TC, 1, UINT32_C(0x38600100) /* li r3,0x100 */, &entries) == 0 && entries == 0u);
    }
    return 0;
}

/* PI cause and mask are 32-bit aligned rows only: every other width, every misaligned address, the other offsets of the block
 * and the address just below it fault exactly like an unmapped address, with nothing changed; the good forms retire. */
static int int_pi_width_matrix(void) {
    const uint32_t unmapped = UINT32_C(0x81077FF0) /* lwz r8,0x7FF0(r7) */;
    CHECK(access_outcome(GC_PROFILE_HOMEBREW_INT, 0, -1, 0, unmapped, 1) == 0);
    for (size_t i = 0; i < COUNT(FORM_GOOD); ++i) CHECK(access_outcome(GC_PROFILE_HOMEBREW_INT, 0, -1, 0, FORM_GOOD[i], 0) == 0);
    for (size_t i = 0; i < COUNT(FORM_WORD); ++i) CHECK(access_outcome(GC_PROFILE_HOMEBREW_INT, 0, -1, 0, FORM_WORD[i], 1) == 0);
    for (size_t i = 0; i < COUNT(FORM_HALF); ++i) CHECK(access_outcome(GC_PROFILE_HOMEBREW_INT, 0, -1, 0, FORM_HALF[i], 1) == 0);
    for (size_t i = 0; i < COUNT(FORM_BYTE); ++i) CHECK(access_outcome(GC_PROFILE_HOMEBREW_INT, 0, -1, 0, FORM_BYTE[i], 1) == 0);
    /* The same bad forms with the mask register already stored: still faults, and the stored mask is unchanged. */
    for (size_t i = 0; i < COUNT(FORM_HALF); ++i)
        CHECK(access_outcome(GC_PROFILE_HOMEBREW_INT, FORM_GOOD[3], 13, PI_MASK_ALL_ONES_STORED, FORM_HALF[i], 1) == 0);
    for (size_t i = 0; i < COUNT(FORM_BYTE); ++i)
        CHECK(access_outcome(GC_PROFILE_HOMEBREW_INT, FORM_GOOD[3], 13, PI_MASK_ALL_ONES_STORED, FORM_BYTE[i], 1) == 0);
    return 0;
}

/* Every PI address and width on each of the four legacy profiles faults exactly as it did before this phase (a memory fault at the
 * instruction, nothing retired, registers, interrupt hash, SI hash and ticks unchanged); the access sequences that succeed on the
 * interrupt profile (the four good forms) fault on every legacy profile. The synthetic profile has no halfword or byte forms, so
 * only its word accesses are exercised; the legacy profiles take no byte forms in guest programs either. */
static int int_pi_legacy_faults(void) {
    for (size_t p = 0; p < COUNT(legacy_profiles); ++p) {
        const gc_profile_id profile = legacy_profiles[p];
        for (size_t i = 0; i < COUNT(FORM_GOOD); ++i) CHECK(access_outcome(profile, 0, -1, 0, FORM_GOOD[i], 1) == 0);
        for (size_t i = 0; i < COUNT(FORM_WORD); ++i) CHECK(access_outcome(profile, 0, -1, 0, FORM_WORD[i], 1) == 0);
        if (profile != GC_PROFILE_SYNTHETIC)
            for (size_t i = 0; i < COUNT(FORM_HALF); ++i) CHECK(access_outcome(profile, 0, -1, 0, FORM_HALF[i], 1) == 0);
    }
    /* The same sequences succeed on the new profile. */
    for (size_t i = 0; i < COUNT(FORM_GOOD); ++i) CHECK(access_outcome(GC_PROFILE_HOMEBREW_INT, 0, -1, 0, FORM_GOOD[i], 0) == 0);
    return 0;
}

/* The host test line stays a source after this phase: a zero mask and a zero cause, the line raised at the oracle's index, the entry
 * at the oracle's index with the oracle's SRR0, SRR1 and MSR, dropped before the rfi, one entry in all. */
static int test_line_case(void) {
    const fact *f = S_TRACER.f;
    gc_machine *m = NULL;
    gc_interrupt_state is;
    gc_progress pr;
    gc_registers regs;
    state st;
    CHECK(build_scn(&S_TRACER, &m) == 0);
    CHECK(advance_exact(m, f->d[0].before) == 0);
    CHECK(gc_test_int_set_line(m, 1) == 1 && read_is(m, &is) == 0);
    CHECK(is.pi_intsr == PI_BIT16 && is.pi_intmr == PI_MASK_RESET && (is.pi_intsr & is.pi_intmr) == 0);
    CHECK((is.pending & BIT_EXTERNAL) != 0 && (is.pending & BIT_DELIVERABLE) != 0 && is.taken_external == 0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && gc_read_registers(m, &regs) == GC_OK && regs.pc == VEC_EXT + 4u);
    CHECK(read_is(m, &is) == 0 && is.taken_external == 1 && is.srr0 == f->d[0].srr0 && is.srr1 == f->d[0].srr1 && is.msr == f->d[0].msr);
    CHECK(gc_test_int_set_line(m, 0) == 1);
    CHECK(advance_exact(m, f->retired - f->d[0].before - 1u) == 0);
    CHECK(capture(m, &st) == 0);
    gc_destroy(m);
    CHECK(st.regs.pc == f->pc && st.is.msr == f->msr && st.is.taken_external == f->ext && st.ticks == f->ticks && st.timebase == f->tb);
    return 0;
}

/* The VI line: each of the four DI sources alone, two sources at different half-lines with one acknowledged while the other keeps the
 * line up, a source with status set and enable clear, PI mask zero, EE clear then set, the second frame, and the test line. */
static int int_vi_line(void) {
    static const scn *const list[] = {&S_DI0, &S_DI1, &S_DI2, &S_DI3, &S_OR, &S_DISABLED, &S_MASK_ZERO, &S_EE_GATE};
    state st;
    for (size_t i = 0; i < COUNT(list); ++i) CHECK(scn_observed(list[i], &st) == 0);
    /* The four sources are one half-line pair apart (VCT 2 to 5 at HCT 1) and none enters early or late. */
    CHECK(S_DI0.f->d[0].before == DI0_FIRST_FETCH);
    CHECK(S_DI0.f->d[0].before < S_DI1.f->d[0].before && S_DI1.f->d[0].before < S_DI2.f->d[0].before && S_DI2.f->d[0].before < S_DI3.f->d[0].before);
    /* Two sources: the line is up through the second one after the first is acknowledged (probe 1), down after both (probe 2). */
    CHECK(S_OR.f->p[1].n + 1u == S_OR.f->p[2].n && (S_OR.f->p[1].pending & BIT_EXTERNAL) != 0 && (S_OR.f->p[2].pending & BIT_EXTERNAL) == 0);
    CHECK(S_OR.f->ext == 1u);
    /* A disabled source: status readable through bit 15 of the DI high half, no cause bit, no entry until enabled. */
    {
        runner r;
        gc_registers regs;
        const pfact *p = &S_DISABLED.f->p[0];
        CHECK(p->di0 != 0 && (p->di0 & UINT32_C(0x8000)) != 0 && (p->di0 & DI_ENABLE_BIT) == 0);
        CHECK((p->intsr & PI_VI_BIT) == 0 && p->ext == 0u && (p->pending & BIT_EXTERNAL) == 0);
        CHECK(runner_open(&r, &S_DISABLED, 0) == 0);
        CHECK(step_to(&r, p->n + 1u, GC_MAX_BUDGET) == 0 && gc_read_registers(r.m, &regs) == GC_OK && regs.gpr[10] == p->di0);
        gc_destroy(r.m);
    }
    CHECK(S_MASK_ZERO.f->deliveries == 0u && S_MASK_ZERO.f->p[0].intmr == 0u && (S_MASK_ZERO.f->p[0].intsr & PI_VI_BIT) != 0);
    CHECK(S_EE_GATE.f->p[0].pending == BIT_EXTERNAL && S_EE_GATE.f->p[1].n == S_EE_GATE.f->d[0].before);
    /* The second frame: the acknowledged source rises again one frame later, at the oracle's index, and enters. The VI document resets
     * DI1 to enable set with target line 1 and column 1 (label vi_di_reset_enables), which would raise at the frame wrap and, never
     * acknowledged by this handler, storm; so this run uses the oracle row with two inserted words that clear DI1 high (li r4,0 and
     * sth r4,0x2034(r7)) after the hardware base is loaded. The raise index is a tick rule, so the insertion does not move it. */
    {
        runner r;
        gc_interrupt_state is;
        row v = R_INT_LINES_DI0_MAIN;
        scn s2 = S_DI0;
        CHECK(R_INT_LINES_DI0_MAIN.n + 2u <= COUNT(v.words) && R_INT_LINES_DI0_MAIN.words[0] == UINT32_C(0x3CE0CC00) /* lis r7,0xCC00 */);
        for (size_t i = v.n; i > 1; --i) v.words[i + 1] = v.words[i - 1];
        v.words[1] = UINT32_C(0x38800000) /* li r4,0 */;
        v.words[2] = UINT32_C(0xB0872034) /* sth r4,0x2034(r7): DI1 high cleared, enable off */;
        v.n += 2u;
        s2.main = &v;
        CHECK(DI0_SECOND_FETCH > DI0_FIRST_FETCH);
        CHECK(runner_open(&r, &s2, 0) == 0);
        CHECK(step_to(&r, DI0_SECOND_FETCH, GC_MAX_BUDGET) == 0 && read_is(r.m, &is) == 0);
        CHECK(is.taken_external == 1u && (is.pending & BIT_EXTERNAL) != 0 && (is.pi_intsr & PI_VI_BIT) != 0);
        CHECK(step_to(&r, DI0_SECOND_FETCH + 1u, GC_MAX_BUDGET) == 0 && read_is(r.m, &is) == 0 && is.taken_external == 2u);
        gc_destroy(r.m);
    }
    return test_line_case();
}

/* The SI line: transfer complete and read status, each with the mask bit on (entry at the oracle's index with the SI cause bit,
 * acknowledged at the source, no re-entry) and off (never vectors). */
static int int_si_line(void) {
    static const scn *const list[] = {&S_SI_TC, &S_SI_TC_NOMASK, &S_SI_POLL, &S_SI_POLL_NOMASK};
    state st;
    for (size_t i = 0; i < COUNT(list); ++i) CHECK(scn_observed(list[i], &st) == 0);
    CHECK(S_SI_TC.f->ext == 1u && S_SI_TC.f->d[0].cause == (PI_BIT16 | PI_SI_BIT));
    CHECK(S_SI_TC_NOMASK.f->deliveries == 0u && S_SI_POLL_NOMASK.f->deliveries == 0u);
    /* The poll entry runs after the reset-enabled DI0 raised its status (label vi_di_reset_enables), so the cause carries the VI bit
     * as well; the mask names the SI bit only, so exactly the SI line asserts. */
    CHECK(S_SI_POLL.f->ext == 1u && S_SI_POLL.f->d[0].cause == (PI_BIT16 | PI_VI_BIT | PI_SI_BIT) && S_SI_POLL.f->d[0].before == SI_POLL_FETCH_NOMINAL);
    CHECK(S_SI_POLL.f->p[0].intmr == PI_SI_BIT && S_SI_POLL_NOMASK.f->p[0].intsr == (PI_BIT16 | PI_VI_BIT));
    /* Oracle-internal check, not a machine observation: the poll schedule depends on the latched half-line width, so the width term
     * is not inert in the closed form (the guest cannot start a run at the reprogrammed width, which applies from field 1). */
    CHECK(SI_POLL_FETCH_342 < SI_POLL_FETCH_NOMINAL && REPROG_HLW < VI_HALF_LINE_NOMINAL);
    return 0;
}

/* Level re-entry: a handler that never acknowledges enters again after every rfi until the retire budget ends, with the oracle's
 * counters; the acknowledging handler enters once; both are device-driven (the host test line is never set). */
static int int_level_reentry(void) {
    state st;
    CHECK(scn_observed(&S_REENTRY_NOACK, &st) == 0 && st.is.taken_external == S_REENTRY_NOACK.f->ext && S_REENTRY_NOACK.f->ext > 1u);
    CHECK(S_REENTRY_NOACK.f->d[1].before == S_REENTRY_NOACK.f->d[0].before + (uint32_t)R_INT_LINES_HANDLER_NOACK.n);
    CHECK(scn_observed(&S_REENTRY_ACK, &st) == 0 && st.is.taken_external == 1u && S_REENTRY_ACK.f->ext == 1u);
    CHECK((st.is.pending & BIT_EXTERNAL) == 0 && st.is.pi_intsr == PI_BIT16);
    return 0;
}

/* The VI 0x6C register on the interrupt profile: a stored 16-bit value under mask 0x0001 and reset 0, every other form at 0x6C or its
 * neighbours faulting unchanged, the legacy profiles faulting at 0x6C unchanged, a reset restoring 0 and no effect on timing. */
static int int_vi_6c(void) {
    static const uint32_t bad_forms[] = {
        UINT32_C(0x8107206C) /* lwz r8,0x206C(r7): a 32-bit load at 0x6C */,
        UINT32_C(0x9067206C) /* stw r3,0x206C(r7): a 32-bit store at 0x6C */,
        UINT32_C(0x81072068) /* lwz r8,0x2068(r7): the second half 0x6A is a hole */,
        UINT32_C(0x90672068) /* stw r3,0x2068(r7) */,
        UINT32_C(0xA107206E) /* lhz r8,0x206E(r7): the hole after the register */,
        UINT32_C(0xB067206E) /* sth r3,0x206E(r7) */,
        UINT32_C(0xA107206D) /* lhz r8,0x206D(r7): misaligned */,
        UINT32_C(0xB067206D) /* sth r3,0x206D(r7): misaligned */,
        UINT32_C(0x9867206C) /* stb r3,0x206C(r7): a byte store */,
    };
    const uint32_t store_all = UINT32_C(0xB067206C) /* sth r3,0x206C(r7) with r3 all ones: stores 1 */;
    gc_machine *m = NULL; gc_progress pr; gc_registers regs; uint32_t snap[16]; uint64_t hash0, hash1;
    state st_access, st_noop;
    CHECK(R_INT_VI6C_MAIN.n == 11 && VI_6C_ADDR == UINT32_C(0xCC002000) + VI_6C_OFFSET);
    CHECK(build_words(R_INT_VI6C_MAIN.words, R_INT_VI6C_MAIN.n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[14] == VI_6C_RESET && snap[15] == 0);
    hash0 = gc_test_int_state_hash(m);
    CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3 && gc_read_registers(m, &regs) == GC_OK && regs.gpr[7] + 0x206Cu == VI_6C_ADDR);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[14] == 1u);
    hash1 = gc_test_int_state_hash(m);
    CHECK(hash1 != hash0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && gc_read_registers(m, &regs) == GC_OK && regs.gpr[8] == VI_6C_READ_1);
    CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3 && gc_read_registers(m, &regs) == GC_OK && regs.gpr[9] == VI_6C_READ_2);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[14] == VI_6C_READ_2 && gc_test_int_state_hash(m) == hash0);
    CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3 && gc_read_registers(m, &regs) == GC_OK && regs.gpr[10] == VI_6C_READ_3);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[14] == VI_6C_READ_3 && (snap[14] & ~VI_6C_MASK) == 0 && gc_test_int_state_hash(m) == hash1);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && capture(m, &st_access) == 0);
    CHECK(st_access.ticks == (uint64_t)K_TICKS * 11u + (uint64_t)ENTRY_TICKS && st_access.is.taken_external == 0);
    CHECK(gc_reset(m) == GC_OK && gc_test_int_snapshot(m, snap) == 1 && snap[14] == VI_6C_RESET && gc_test_int_state_hash(m) == hash0);
    gc_destroy(m); m = NULL;
    for (size_t i = 0; i < COUNT(bad_forms); ++i) {
        CHECK(access_outcome(GC_PROFILE_HOMEBREW_INT, store_all, 14, 1u, bad_forms[i], 1) == 0);
        CHECK(access_outcome(GC_PROFILE_HOMEBREW_INT, 0, 14, VI_6C_RESET, bad_forms[i], 1) == 0);
    }
    for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
        if (legacy_profiles[i] != GC_PROFILE_SYNTHETIC) {
            CHECK(access_outcome(legacy_profiles[i], 0, -1, 0, UINT32_C(0xA107206C) /* lhz r8,0x206C(r7) */, 1) == 0);
            CHECK(access_outcome(legacy_profiles[i], 0, -1, 0, store_all, 1) == 0);
        }
        CHECK(access_outcome(legacy_profiles[i], 0, -1, 0, UINT32_C(0x8107206C) /* lwz r8,0x206C(r7) */, 1) == 0);
    }
    /* No timing effect: the same program with the three register-access words replaced by three no-ops has the same VI reads (the
     * cause the handler loads), the same entry index, the same ticks and counters. */
    CHECK(R_INT_LINES_6C_ACCESS_MAIN.n == R_INT_LINES_6C_NOOP_MAIN.n);
    CHECK(scn_observed(&S_SIX_ACCESS, &st_access) == 0 && scn_observed(&S_SIX_NOOP, &st_noop) == 0);
    CHECK(S_SIX_ACCESS.f->d[0].before == S_SIX_NOOP.f->d[0].before && S_SIX_ACCESS.f->d[0].cause == S_SIX_NOOP.f->d[0].cause);
    CHECK(S_SIX_ACCESS.f->ticks == S_SIX_NOOP.f->ticks && st_access.ticks == st_noop.ticks && st_access.timebase == st_noop.timebase);
    CHECK(st_access.is.taken_external == st_noop.is.taken_external && st_access.is.pi_intsr == st_noop.is.pi_intsr && st_access.regs.pc == st_noop.regs.pc);
    return 0;
}

/* Device-raised delivery is identical across partitions: one instruction, 17, 4096 and seeded random cuts, at nominal timing and at
 * the reprogrammed timing (half-line width 342, short field), with the single clock jump forced into every partition at the same
 * retired count. Every partition ends in the state of the single-call run, which equals the oracle's tagged outputs (the
 * single-call run is checked by scn_observed); at every call end of the one-instruction partition the inspector satisfies the
 * delivery-rule invariants, and the counts of boundaries seen with the line asserted and with an entry deliverable are bounded
 * below so the invariant loop cannot pass vacuously. */
static unsigned long seen_external, seen_deliverable;

static int split_scenario(const scn *s, unsigned rounds) {
    static const uint32_t density[] = {7u, 300u, 4096u, 64u};
    state whole, st;
    CHECK(scn_observed(s, &whole) == 0);
    CHECK(s->jump_r != 0u && s->jump_r < s->f->d[1].before && s->jump_r > s->f->d[0].before + 6u);
    {
        runner r;
        gc_interrupt_state is;
        uint32_t pos = 0;
        /* One instruction per call, the invariants read at every call end. */
        CHECK(runner_open(&r, s, 0) == 0);
        while (pos < s->f->retired) {
            ++pos;
            if (step_to(&r, pos, 1u) || read_is(r.m, &is) || invariants(&is)) { gc_destroy(r.m); return 1; }
            if (is.pending & BIT_EXTERNAL) ++seen_external;
            if (is.pending & BIT_DELIVERABLE) ++seen_deliverable;
        }
        {
            int rc = capture(r.m, &st);
            gc_destroy(r.m);
            if (rc) return 1;
        }
        CHECK(same_state(&whole, &st));
    }
    {
        const part fixed[] = {{17u, 0, 0}, {4096u, 0, 0}, {4095u, 0, 0}, {1000u, 0, 0}};
        for (size_t i = 0; i < COUNT(fixed); ++i) {
            CHECK(run_part(s, fixed[i], 0, 0, &st) == 0);
            CHECK(same_state(&whole, &st));
        }
    }
    for (unsigned round = 0; round < rounds; ++round) {
        const part p = {0u, density[round % COUNT(density)], UINT32_C(0x9E3779B9) + 0x01000193u * (round + 1u)};
        CHECK(run_part(s, p, 0, 0, &st) == 0);
        CHECK(same_state(&whole, &st));
    }
    return 0;
}

static int int_lines_split_invariance(void) {
    CHECK(R_INT_LINES_SPLIT_REPROG_MAIN.words[3] == (UINT32_C(0x38800000) | REPROG_VTR) /* li r4,0x46 */);
    CHECK(R_INT_LINES_SPLIT_REPROG_MAIN.words[5] == (UINT32_C(0x38800000) | REPROG_HLW) /* li r4,342 */);
    CHECK(REPROG_FIELD_LENGTH < 2u * 525u && JUMP_REPROG_TICK > (uint32_t)K_TICKS * JUMP_REPROG_RETIRED - 1u);
    CHECK(JUMP_NOMINAL_TICK > (uint32_t)K_TICKS * JUMP_NOMINAL_RETIRED);
    CHECK(split_scenario(&S_SPLIT_NOMINAL, 16u) == 0);
    CHECK(split_scenario(&S_SPLIT_REPROG, 4u) == 0);
    CHECK(seen_external >= 4u && seen_deliverable >= 2u);
    return 0;
}

/* The deliberately wrong partition model: the clock jump applied one instruction late (a cut that loses the seam). The outcome must
 * differ from the single-call run, proving the comparison can fail, while a correct partition still equals it. */
static int wrong_split_outcome(const scn *s, state *whole, state *late) {
    CHECK(run_part(s, (part){GC_MAX_BUDGET, 0, 0}, 0, 0, whole) == 0);
    CHECK(run_part(s, (part){GC_MAX_BUDGET, 0, 0}, 1u, 0, late) == 0);
    return 0;
}

static int int_lines_wrong_split(void) {
    state whole, late, right;
    CHECK(wrong_split_outcome(&S_SPLIT_NOMINAL, &whole, &late) == 0);
    CHECK(!same_state(&whole, &late) && late.ticks != whole.ticks);
    CHECK(whole.ticks == S_SPLIT_NOMINAL.f->ticks && late.ticks != S_SPLIT_NOMINAL.f->ticks);
    CHECK(run_part(&S_SPLIT_NOMINAL, (part){17u, 0, 0}, 0, 0, &right) == 0 && same_state(&whole, &right));
    return 0;
}

/* The single-source and conflicting items, printed by `--labels` (the default report cannot carry them, see main). The table is
 * generated from the oracle's registry (prefixes pi_, vi_, si_line_ and int_state_) and compared with it by a command, not trusted
 * here: the --labels output against `python3 -I tools/irq_reference.py --labels`. */
static int int_lines_labels(void) {
    static const char *const kinds[] = {"architecture-fact", "project-defined", "single-source", "hardware-unverified"};
    CHECK(COUNT(LABELS) > 0);
    for (size_t i = 0; i < COUNT(LABELS); ++i) {
        int known = 0;
        for (size_t k = 0; k < COUNT(kinds); ++k) known |= strcmp(LABELS[i].kind, kinds[k]) == 0;
        CHECK(known);
        for (size_t j = 0; j < i; ++j) CHECK(strcmp(LABELS[i].id, LABELS[j].id) != 0);
        CHECK(strncmp(LABELS[i].id, "pi_", 3) == 0 || strncmp(LABELS[i].id, "vi_", 3) == 0 ||
              strncmp(LABELS[i].id, "si_line_", 8) == 0 || strncmp(LABELS[i].id, "int_state_", 10) == 0);
    }
    return 0;
}

static void print_labels(void) {
    printf(",\"labels\":[");
    for (size_t i = 0; i < COUNT(LABELS); ++i) printf("%s\"%s\"", i ? "," : "", LABELS[i].id);
    printf("],\"kinds\":[");
    for (size_t i = 0; i < COUNT(LABELS); ++i) printf("%s\"%s\"", i ? "," : "", LABELS[i].kind);
    printf("]");
}

/* Negative controls (enrolled in the canonical gate): each compares a measured value with a deliberately wrong expectation, so the
 * process must fail with exit status 42, one marker line on stderr and empty stdout. */
static int wrong_result(void) {
    state st;
    active = "wrong_result";
    CHECK(run_part(&S_SPLIT_NOMINAL, (part){GC_MAX_BUDGET, 0, 0}, 0, 0, &st) == 0);
    ++checks;
    if (st.ticks != (uint64_t)S_SPLIT_NOMINAL.f->ticks + 1u) {
        fprintf(stderr, "EXPECTED_INT_LINES_WRONG_RESULT observed=%u expected=%u\n", (unsigned)st.ticks, (unsigned)(S_SPLIT_NOMINAL.f->ticks + 1u));
        return 42;
    }
    return 0;
}

/* The observed value comes from the late-jump partition; the expectation is the oracle's tick count. */
static int wrong_split(void) {
    state whole, late;
    active = "wrong_split";
    CHECK(wrong_split_outcome(&S_SPLIT_NOMINAL, &whole, &late) == 0);
    ++checks;
    if (late.ticks != (uint64_t)S_SPLIT_NOMINAL.f->ticks) {
        fprintf(stderr, "EXPECTED_INT_LINES_WRONG_SPLIT observed=%u expected=%u\n", (unsigned)late.ticks, (unsigned)S_SPLIT_NOMINAL.f->ticks);
        return 42;
    }
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); void (*extra)(void); } tests[] = {
        {"int_pi_registers", int_pi_registers, NULL},
        {"int_pi_width_matrix", int_pi_width_matrix, NULL},
        {"int_pi_legacy_faults", int_pi_legacy_faults, NULL},
        {"int_vi_line", int_vi_line, NULL},
        {"int_si_line", int_si_line, NULL},
        {"int_level_reentry", int_level_reentry, NULL},
        {"int_vi_6c", int_vi_6c, NULL},
        {"int_lines_split_invariance", int_lines_split_invariance, NULL},
        {"int_lines_wrong_split", int_lines_wrong_split, NULL},
        {"int_lines_labels", int_lines_labels, print_labels},
    };
    if (argc == 2 && strcmp(argv[1], "--wrong-result") == 0) return wrong_result();
    if (argc == 2 && strcmp(argv[1], "--wrong-split") == 0) return wrong_split();
    /* The gate's report schema admits only name, checks and status per case (and refuses any extra key), so the label table is not part
     * of the default report; `--labels` prints the same report with the label ids and kinds added to the labels case. */
    int with_labels = 0;
    if (argc == 2 && strcmp(argv[1], "--labels") == 0) with_labels = 1;
    else if (argc != 1) return 2;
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
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"", i ? "," : "", active, checks, rc ? "failed" : "passed");
        if (with_labels && tests[i].extra) tests[i].extra();
        printf("}");
    }
    puts("]}");
    return failed;
}
