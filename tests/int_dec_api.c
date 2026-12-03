/* CPU-04 decrementer evidence (stage 19c) for the homebrew-int-1 profile: the reset value, the closed-form reading
 * of SPR 22 through mfspr, the deadline edges, the latched request that a write does not cancel, the refused write with
 * the sign bit set, the test-clock rebase, the external-first priority, the stall across 2 to the 32 time-base epochs,
 * the reserved-bit neighbours of the two DEC words with the legacy-profile refusals, and the partition cases that cut a
 * DEC-driven run at the deadline instruction (the part of CPU-05 that the split stage 19s does not carry).
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image (a text section at the entry and one per vector
 * that the case needs) and created through gc_create_homebrew_ex. The words are tagged bases (a register load is a
 * tagged lis or ori base with the immediate or-ed in) or whole rows checked against the oracle's assembler. The private
 * seams (a state hash, a snapshot, the external test line, the clock rebase) exist only in the allocation-test variant
 * of the library, which this test links, and the pure decrementer functions come from src/interrupt.h.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a colon and
 * an id, with one tag per id. Each guest word row is a name string followed by a braced word list and is checked as a
 * whole. Every expected deadline index, reading, entry index, SRR0, SRR1, MSR, final pc, counter and refusal index
 * is an output of tools/irq_reference.py (the scenario block carries one tag per value) or a hand-computed literal
 * that is an input of the case (a written value, a line event, an epoch count); no expected value is computed from
 * emulator output. The oracle derives the decrementer from the manual's bit-0 transition rule as a brute-force
 * per-tick simulation checked against its closed form, and every delivery as an algorithm; it shares no code with src/
 * and never runs the emulator. When a derived value and a literal disagree, find which one is wrong from the tables; do
 * not edit either side to match the other. The command lines
 *
 *     python3 -I tools/irq_reference.py --check tests/int_dec_api.c
 *     python3 -I tools/irq_reference.py --self-test
 *
 * Every rule here is spec-derived, hardware-unverified: this proves rule-following under slicing, not hardware accuracy.
 * The write of a value with the sign bit set is refused before any mutation (a project deviation: the manual says such
 * a write signals a request by itself); the reset value is all ones (a project choice: the manual says all zeros).
 */
#include "gamecubicle/gamecubicle.h"
#include "interrupt.h"
#include "test_int.h"
#include "test_si.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Private hooks of the allocation-test variant (their header refuses to compile without the allocation macro, so the
 * prototypes are repeated here). */
int gc_test_time_set_ticks(gc_machine *machine, uint64_t ticks);
int gc_test_vi_consistent(const gc_machine *machine);

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)

static unsigned checks;
static const char *active = "int_dec";

/* Facts of the decrementer and the clock. */
#define DEC_RESET UINT32_C(0xFFFFFFFF) /* ref:dec_reset_value */
#define DEC_SIGN UINT32_C(0x80000000) /* ref:dec_sign_bit */
#define TB_TICKS 12u /* ref:ticks_per_tb */
#define K_TICKS 3u /* ref:ticks_per_retired */
#define ENTRY_TICKS 0u /* ref:entry_ticks */
#define VEC_EXT UINT32_C(0x80000500) /* ref:vec_ext */
#define VEC_DEC UINT32_C(0x80000900) /* ref:vec_dec */
#define MSR_EE UINT32_C(0x00008000) /* ref:msr_ee */
_Static_assert(GC_INT_ENTRY_TICKS == ENTRY_TICKS, "interrupt entry adds no ticks");
_Static_assert(GC_DEC_RESET == DEC_RESET && GC_DEC_SIGN == DEC_SIGN, "reset value and sign bit");
_Static_assert(GC_INT_VECTOR_BASE + GC_INT_OFFSET_EXT == VEC_EXT && GC_INT_VECTOR_BASE + GC_INT_OFFSET_DEC == VEC_DEC, "vectors");
_Static_assert(GC_MSR_EE == MSR_EE, "EE");

/* SPR numbers of the forms accepted by the profile, for the grammar of the neighbour sweep. */
#define SPR_DEC 22u /* ref:spr_dec */
#define SPR_SRR0 26u /* ref:spr_srr0 */
#define SPR_SRR1 27u /* ref:spr_srr1 */
#define SPR_LR 8u /* ref:spr_lr */
#define SPR_CTR 9u /* ref:spr_ctr */
#define SPR_TBL 268u /* ref:spr_tbl */
#define SPR_TBU 269u /* ref:spr_tbu */

/* Tagged words. */
#define W_LIS_R3 UINT32_C(0x3C600000) /* ref:w_lis_r3_i0 */
#define W_ORI_R3 UINT32_C(0x60630000) /* ref:w_ori_r3_r3_i0 */
#define W_NOP UINT32_C(0x60000000) /* ref:w_ori_r0_r0_i0 */
#define W_MTDEC_R3 UINT32_C(0x7C7603A6) /* ref:w_mtspr_dec_r3 */
#define W_MFDEC_R4 UINT32_C(0x7C9602A6) /* ref:w_mfspr_r4_dec */
#define W_RFI UINT32_C(0x4C000064) /* ref:w_rfi */
#define W_MFSPR_BASE UINT32_C(0x7C6002A6) /* ref:w_mfspr_r3_x0 */
#define W_MTSPR_BASE UINT32_C(0x7C6003A6) /* ref:w_mtspr_x0_r3 */

/* Deadlines, as the first fetch index at which the latched request is set (the oracle's closed form). The i0 forms
 * are the pure-function cases, the i2 forms are guest programs whose mtspr is retired index 2 (lis, ori, mtspr). */
#define DL_W0_I0 4u /* ref:dec_deadline_w0_i0 */
#define DL_W1_I0 8u /* ref:dec_deadline_w1_i0 */
#define DL_W10_I0 44u /* ref:dec_deadline_w10_i0 */
#define DL_W0_I2 4u /* ref:dec_deadline_w0_i2 */
#define DL_W1_I2 8u /* ref:dec_deadline_w1_i2 */
#define DL_W10_I2 44u /* ref:dec_deadline_w10_i2 */

typedef struct { const char *name; uint32_t words[16]; size_t n; } row;
typedef struct { uint32_t vec, before, srr0, srr1, msr; } dfact;
typedef struct {
    uint32_t retired, ticks, msr, pc, ext, dec;
    uint32_t refused_at; /* only the refusal scenario */
    dfact d[3];
} fact;
typedef struct { uint32_t at, level; } lev;
typedef struct { const row *prog, *ext, *dec; const lev *lines; size_t nlines; const fact *f; } scn;

/* BEGIN rows and scenario outputs of tools/irq_reference.py (one tag per value); never edit by hand */
static const row R_INT_DEC_MAIN = {"int_dec_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38600000), UINT32_C(0x7C7603A6), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 11};
static const row R_INT_DEC_HANDLER = {"int_dec_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 2};
static const row R_INT_DEC_LATCH_MAIN = {"int_dec_latch_main", {UINT32_C(0x3C600000), UINT32_C(0x60630000), UINT32_C(0x7C7603A6), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x3C607FFF), UINT32_C(0x6063FFFF), UINT32_C(0x7C7603A6), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 16};
static const row R_INT_DEC_SIGN_MAIN = {"int_dec_sign_main", {UINT32_C(0x3C608000), UINT32_C(0x60630000), UINT32_C(0x7C7603A6), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 6};
static const lev L_NONE[] = {{0, 0}};
static const lev L_PRIO[] = {{8, 1}, {9, 0}, {10, 1}, {11, 0}};
static const fact F_TRACER = {
    .retired = UINT32_C(0x0000000B) /* ref:sc_dec_tracer_retired */,
    .ticks = UINT32_C(0x00000021) /* ref:sc_dec_tracer_ticks */,
    .msr = UINT32_C(0x00008000) /* ref:sc_dec_tracer_msr */,
    .pc = UINT32_C(0x80003124) /* ref:sc_dec_tracer_pc */,
    .ext = UINT32_C(0x00000000) /* ref:sc_dec_tracer_ext */,
    .dec = UINT32_C(0x00000001) /* ref:sc_dec_tracer_dec */,
    .d[0].vec = UINT32_C(0x80000900) /* ref:sc_dec_tracer_d0_vec */,
    .d[0].before = UINT32_C(0x00000008) /* ref:sc_dec_tracer_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003120) /* ref:sc_dec_tracer_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_dec_tracer_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_dec_tracer_d0_msr */,
};
static const fact F_LATCH = {
    .retired = UINT32_C(0x00000010) /* ref:sc_dec_latch_retired */,
    .ticks = UINT32_C(0x00000030) /* ref:sc_dec_latch_ticks */,
    .msr = UINT32_C(0x00008000) /* ref:sc_dec_latch_msr */,
    .pc = UINT32_C(0x80003138) /* ref:sc_dec_latch_pc */,
    .ext = UINT32_C(0x00000000) /* ref:sc_dec_latch_ext */,
    .dec = UINT32_C(0x00000001) /* ref:sc_dec_latch_dec */,
    .d[0].vec = UINT32_C(0x80000900) /* ref:sc_dec_latch_d0_vec */,
    .d[0].before = UINT32_C(0x0000000C) /* ref:sc_dec_latch_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003130) /* ref:sc_dec_latch_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_dec_latch_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_dec_latch_d0_msr */,
};
static const fact F_PRIO = {
    .retired = UINT32_C(0x00000010) /* ref:sc_dec_prio_guest_retired */,
    .ticks = UINT32_C(0x00000030) /* ref:sc_dec_prio_guest_ticks */,
    .msr = UINT32_C(0x00008000) /* ref:sc_dec_prio_guest_msr */,
    .pc = UINT32_C(0x80003128) /* ref:sc_dec_prio_guest_pc */,
    .ext = UINT32_C(0x00000002) /* ref:sc_dec_prio_guest_ext */,
    .dec = UINT32_C(0x00000001) /* ref:sc_dec_prio_guest_dec */,
    .d[0].vec = UINT32_C(0x80000500) /* ref:sc_dec_prio_guest_d0_vec */,
    .d[0].before = UINT32_C(0x00000008) /* ref:sc_dec_prio_guest_d0_before */,
    .d[0].srr0 = UINT32_C(0x80003120) /* ref:sc_dec_prio_guest_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_dec_prio_guest_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_dec_prio_guest_d0_msr */,
    .d[1].vec = UINT32_C(0x80000500) /* ref:sc_dec_prio_guest_d1_vec */,
    .d[1].before = UINT32_C(0x0000000A) /* ref:sc_dec_prio_guest_d1_before */,
    .d[1].srr0 = UINT32_C(0x80003120) /* ref:sc_dec_prio_guest_d1_srr0 */,
    .d[1].srr1 = UINT32_C(0x00008000) /* ref:sc_dec_prio_guest_d1_srr1 */,
    .d[1].msr = UINT32_C(0x00000000) /* ref:sc_dec_prio_guest_d1_msr */,
    .d[2].vec = UINT32_C(0x80000900) /* ref:sc_dec_prio_guest_d2_vec */,
    .d[2].before = UINT32_C(0x0000000C) /* ref:sc_dec_prio_guest_d2_before */,
    .d[2].srr0 = UINT32_C(0x80003120) /* ref:sc_dec_prio_guest_d2_srr0 */,
    .d[2].srr1 = UINT32_C(0x00008000) /* ref:sc_dec_prio_guest_d2_srr1 */,
    .d[2].msr = UINT32_C(0x00000000) /* ref:sc_dec_prio_guest_d2_msr */,
};
static const fact F_SIGN = {
    .retired = UINT32_C(0x00000002) /* ref:sc_dec_sign_refused_retired */,
    .ticks = UINT32_C(0x00000006) /* ref:sc_dec_sign_refused_ticks */,
    .msr = UINT32_C(0x00000000) /* ref:sc_dec_sign_refused_msr */,
    .pc = UINT32_C(0x80003108) /* ref:sc_dec_sign_refused_pc */,
    .ext = UINT32_C(0x00000000) /* ref:sc_dec_sign_refused_ext */,
    .dec = UINT32_C(0x00000000) /* ref:sc_dec_sign_refused_dec */,
    .refused_at = UINT32_C(0x00000002) /* ref:sc_dec_sign_refused_refused_at */,
};
/* END rows and scenario outputs */

#define S(name, mainrow, extrow, decrow, lines) \
    static const scn S_##name = {&(mainrow), (extrow), (decrow), (lines), COUNT(lines), &F_##name}
S(TRACER, R_INT_DEC_MAIN, NULL, &R_INT_DEC_HANDLER, L_NONE);
S(LATCH, R_INT_DEC_LATCH_MAIN, NULL, &R_INT_DEC_HANDLER, L_NONE);
S(PRIO, R_INT_DEC_MAIN, &R_INT_DEC_HANDLER, &R_INT_DEC_HANDLER, L_PRIO);

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

#define IMAGE_BYTES 2048u
#define MAX_WORDS 100u
/* DOL image: header (256 bytes), a text section at ENTRY of the main words, then optional sections at the external and
 * decrementer vectors. */
static size_t dol_image(const uint32_t *mn, size_t nmain, const uint32_t *ext, size_t next, const uint32_t *dec,
                        size_t ndec, uint8_t *bytes) {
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
    put(bytes + 0xe0, ENTRY);
    return off;
}

static int build_words(const uint32_t *mn, size_t nmain, const uint32_t *ext, size_t next, const uint32_t *dec,
                       size_t ndec, gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_DOL};
    if (!nmain || nmain + next + ndec > MAX_WORDS) return 0;
    return gc_create_homebrew_ex(&options, bytes, dol_image(mn, nmain, ext, next, dec, ndec, bytes), out) == GC_OK;
}

static int build_scn(const scn *s, gc_machine **out) {
    return build_words(s->prog->words, s->prog->n, s->ext ? s->ext->words : NULL, s->ext ? s->ext->n : 0,
                       s->dec ? s->dec->words : NULL, s->dec ? s->dec->n : 0, out);
}

/* A program without handlers. */
static int build_plain(const uint32_t *words, size_t n, gc_machine **out) { return build_words(words, n, NULL, 0, NULL, 0, out); }

/* The guest register load of r3: lis then ori with the halves or-ed into the tagged bases. */
static size_t load_r3(uint32_t *w, size_t n, uint32_t value) {
    w[n++] = W_LIS_R3 | (value >> 16);
    w[n++] = W_ORI_R3 | (value & UINT32_C(0xFFFF));
    return n;
}

/* Everything observable at one point: registers (with pc), the interrupt snapshot, the state hash, guest time and a RAM
 * window over the program and both vectors. */
#define WINDOW 0x40u
typedef struct { gc_registers regs; uint32_t snap[16]; uint64_t hash, ticks; uint8_t ram[3][WINDOW]; } state;

static int capture(gc_machine *m, state *s) {
    gc_guest_time t;
    memset(s, 0, sizeof(*s));
    CHECK(gc_read_registers(m, &s->regs) == GC_OK);
    CHECK(gc_test_int_snapshot(m, s->snap) == 1);
    s->hash = gc_test_int_state_hash(m);
    memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
    CHECK(gc_read_guest_time(m, &t) == GC_OK);
    s->ticks = t.ticks;
    CHECK(gc_read_memory(m, ENTRY, s->ram[0], WINDOW) == GC_OK);
    CHECK(gc_read_memory(m, VEC_EXT, s->ram[1], WINDOW) == GC_OK);
    CHECK(gc_read_memory(m, VEC_DEC, s->ram[2], WINDOW) == GC_OK);
    return 0;
}

static int same_state(const state *a, const state *b) {
    return memcmp(&a->regs, &b->regs, sizeof(a->regs)) == 0 && memcmp(a->snap, b->snap, sizeof(a->snap)) == 0 &&
           a->hash == b->hash && a->ticks == b->ticks && memcmp(a->ram, b->ram, sizeof(a->ram)) == 0;
}

/* Snapshot words: 0 MSR, 1 SRR0, 2 SRR1, 3 line, 4 5 external-taken, 6 7 decrementer-taken, 8 DEC value at the anchor,
 * 9 10 anchor (time base), 11 latched request, 12 reserved. */
static uint64_t ext_taken(const state *s) { return (uint64_t)s->snap[4] | ((uint64_t)s->snap[5] << 32); }
static uint64_t dec_taken(const state *s) { return (uint64_t)s->snap[6] | ((uint64_t)s->snap[7] << 32); }

static int advance_exact(gc_machine *m, uint32_t n) {
    gc_progress pr;
    const gc_status status = gc_advance(m, n, &pr);
    if (status != GC_OK || pr.retired != n || pr.stop != GC_BUDGET_EXHAUSTED)
        fprintf(stderr, "advance %u: status %d retired %u stop %d pc %08X word %08X\n", (unsigned)n, (int)status,
                (unsigned)pr.retired, (int)pr.stop, (unsigned)pr.pc, (unsigned)pr.instruction);
    CHECK(status == GC_OK && pr.retired == n && pr.stop == GC_BUDGET_EXHAUSTED);
    return 0;
}

static int snap_of(gc_machine *m, uint32_t snap[16]) {
    CHECK(gc_test_int_snapshot(m, snap) == 1);
    return 0;
}

static int reg4_of(gc_machine *m, uint32_t *value) {
    gc_registers r;
    CHECK(gc_read_registers(m, &r) == GC_OK);
    *value = r.gpr[4];
    return 0;
}

/* The reset snapshot of the interrupt state: MSR, SRR0, SRR1, line, taken counters and the decrementer slots. */
static int is_reset_snap(const uint32_t snap[16]) {
    for (unsigned i = 0; i < 8; ++i) if (snap[i]) return 0;
    return snap[8] == DEC_RESET && snap[9] == 0 && snap[10] == 0 && snap[11] == 0 && snap[12] == 0;
}

/* int_dec_reset_value: a guest mfspr of SPR 22 reads all ones after create and after reset, the pending slot is zero,
 * and a reset after a write and after a latched request returns the state to the created one. */
static int int_dec_reset_value(void) {
    /* mfspr first, then a write of 0x1234 at index 3 (lis, ori, mtspr) and a read at index 4. */
    uint32_t w[8], snap[16], got = 0;
    gc_machine *m = NULL, *fresh = NULL;
    size_t n = 0;
    w[n++] = W_MFDEC_R4;
    n = load_r3(w, n, UINT32_C(0x1234));
    w[n++] = W_MTDEC_R3;
    w[n++] = W_MFDEC_R4;
    /* the read of the written value one time-base tick later: the oracle's closed form */
    const uint32_t read_after_write = UINT32_C(0x00001233); /* ref:dec_read_w4660_i3_n4 */
    CHECK(build_plain(w, n, &m) && build_plain(w, n, &fresh));
    CHECK(snap_of(m, snap) == 0 && is_reset_snap(snap));
    CHECK(advance_exact(m, 1) == 0 && reg4_of(m, &got) == 0 && got == DEC_RESET);
    CHECK(snap_of(m, snap) == 0 && is_reset_snap(snap));
    const uint64_t created_hash = gc_test_int_state_hash(fresh);
    CHECK(created_hash != 0 && gc_test_int_state_hash(m) == created_hash);
    CHECK(advance_exact(m, 4) == 0 && reg4_of(m, &got) == 0 && got == read_after_write);
    CHECK(snap_of(m, snap) == 0 && snap[8] == UINT32_C(0x1234) && snap[11] == 0);
    CHECK(gc_test_int_state_hash(m) != created_hash);
    /* After reset: the created state, and the same first read. */
    CHECK(gc_reset(m) == GC_OK && snap_of(m, snap) == 0 && is_reset_snap(snap));
    CHECK(gc_test_int_state_hash(m) == created_hash);
    CHECK(advance_exact(m, 1) == 0 && reg4_of(m, &got) == 0 && got == DEC_RESET);
    gc_destroy(m); gc_destroy(fresh); m = NULL;
    /* A latched request is cleared by reset too. */
    CHECK(build_scn(&S_LATCH, &m) && advance_exact(m, DL_W0_I2) == 0);
    CHECK(snap_of(m, snap) == 0 && snap[11] == 1);
    CHECK(gc_reset(m) == GC_OK && snap_of(m, snap) == 0 && is_reset_snap(snap));
    gc_destroy(m);
    return 0;
}

/* A write at index 2 of `value` and a read at index n: lis, ori, mtspr, nops, mfspr r4. */
static int read_case(uint32_t value, unsigned n, uint32_t expected) {
    uint32_t w[64], got = 0;
    gc_machine *m = NULL;
    size_t k = load_r3(w, 0, value);
    w[k++] = W_MTDEC_R3;
    CHECK(n >= 3u && n + 1u <= COUNT(w));
    while (k < n) w[k++] = W_NOP;
    w[k++] = W_MFDEC_R4;
    CHECK(build_plain(w, k, &m) && advance_exact(m, (uint32_t)k) == 0 && reg4_of(m, &got) == 0);
    CHECK(got == expected);
    gc_destroy(m);
    return 0;
}

/* int_dec_closed_form: guest reads at successive instructions equal the oracle's closed form, including the read
 * after the crossing through zero. */
static int int_dec_closed_form(void) {
    CHECK(read_case(0, 3, UINT32_C(0x00000000) /* ref:dec_read_w0_i2_n3 */) == 0);
    CHECK(read_case(0, 5, UINT32_C(0xFFFFFFFF) /* ref:dec_read_w0_i2_n5 */) == 0);
    CHECK(read_case(0, 9, UINT32_C(0xFFFFFFFE) /* ref:dec_read_w0_i2_n9 */) == 0);
    CHECK(read_case(1, 7, UINT32_C(0x00000000) /* ref:dec_read_w1_i2_n7 */) == 0);
    CHECK(read_case(1, 11, UINT32_C(0xFFFFFFFF) /* ref:dec_read_w1_i2_n11 */) == 0);
    CHECK(read_case(10, 14, UINT32_C(0x00000007) /* ref:dec_read_w10_i2_n14 */) == 0);
    CHECK(read_case(UINT32_C(0x7FFFFFFF), 3, UINT32_C(0x7FFFFFFF) /* ref:dec_read_w2147483647_i2_n3 */) == 0);
    CHECK(read_case(UINT32_C(0x7FFFFFFF), 10, UINT32_C(0x7FFFFFFD) /* ref:dec_read_w2147483647_i2_n10 */) == 0);
    return 0;
}

/* Machine level, EE clear: the settled pending slot is 0 one instruction before the oracle's deadline and 1 at it. */
static int deadline_machine(uint32_t value, uint32_t deadline) {
    uint32_t w[64], snap[16];
    gc_machine *m = NULL;
    size_t k = load_r3(w, 0, value);
    w[k++] = W_MTDEC_R3;
    CHECK(deadline >= 4u && deadline + 2u <= COUNT(w));
    while (k < COUNT(w)) w[k++] = W_NOP;
    CHECK(build_plain(w, k, &m));
    CHECK(advance_exact(m, deadline - 1u) == 0 && snap_of(m, snap) == 0 && snap[11] == 0 && snap[6] == 0 && snap[0] == 0);
    CHECK(advance_exact(m, 1) == 0 && snap_of(m, snap) == 0 && snap[11] == 1 && snap[6] == 0);
    gc_destroy(m);
    return 0;
}

/* Pure level: ticks = K_TICKS x index, time base ticks / TB_TICKS. */
static int deadline_pure(uint32_t value, uint32_t write_index, uint32_t deadline) {
    gc_intr s;
    intr_reset(&s);
    CHECK(intr_dec_write(&s, (uint64_t)K_TICKS * write_index / TB_TICKS, value) == 1);
    for (uint32_t index = deadline - 1u; index <= deadline; ++index) {
        const uint64_t tb = (uint64_t)K_TICKS * index / TB_TICKS;
        const gc_intr settled = intr_dec_settled(&s, tb);
        CHECK(settled.dec_pending == (index >= deadline ? 1u : 0u));
        gc_intr ee = s;
        ee.msr = GC_MSR_EE;
        CHECK(intr_pending(&ee, tb) == (index >= deadline ? VEC_DEC : 0u));
    }
    return 0;
}

/* int_dec_deadline_edges: values 0, 1 and 10, one instruction either side of the oracle's index. */
static int int_dec_deadline_edges(void) {
    CHECK(deadline_machine(0, DL_W0_I2) == 0);
    CHECK(deadline_machine(1, DL_W1_I2) == 0);
    CHECK(deadline_machine(10, DL_W10_I2) == 0);
    CHECK(deadline_pure(0, 0, DL_W0_I0) == 0);
    CHECK(deadline_pure(1, 0, DL_W1_I0) == 0);
    CHECK(deadline_pure(10, 0, DL_W10_I0) == 0);
    CHECK(deadline_pure(0, 2, DL_W0_I2) == 0);
    return 0;
}

/* int_dec_latch_no_cancel: the request latched with EE clear survives a write of a large positive value, is taken
 * exactly once when EE is set (vector 0x900, taken counter), and does not enter again without a new crossing. */
static int int_dec_latch_no_cancel(void) {
    const fact *f = &F_LATCH;
    gc_machine *m = NULL; gc_progress pr; uint32_t snap[16];
    CHECK(build_scn(&S_LATCH, &m));
    CHECK(advance_exact(m, DL_W0_I2 - 1u) == 0 && snap_of(m, snap) == 0 && snap[11] == 0);
    CHECK(advance_exact(m, 1) == 0 && snap_of(m, snap) == 0 && snap[11] == 1 && snap[6] == 0 && snap[0] == 0);
    /* run through the write of 0x7FFFFFFF (index 8): the latch is still set, the anchor moved to time base 2 */
    CHECK(advance_exact(m, 5) == 0 && snap_of(m, snap) == 0 && snap[11] == 1 && snap[6] == 0 && snap[8] == UINT32_C(0x7FFFFFFF) && snap[9] == 2u);
    /* the mtmsr (index 11) sets EE with the request latched: nothing entered at the end of that call */
    CHECK(advance_exact(m, f->d[0].before - 9u) == 0 && snap_of(m, snap) == 0);
    CHECK(snap[0] == MSR_EE && snap[11] == 1 && snap[6] == 0 && snap[4] == 0);
    /* the next call enters at the decrementer vector before its first fetch, and the handler's addi retires there */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == f->d[0].vec + 4u);
    CHECK(snap_of(m, snap) == 0 && snap[6] == 1 && snap[7] == 0 && snap[4] == 0 && snap[11] == 0);
    CHECK(snap[1] == f->d[0].srr0 && snap[2] == f->d[0].srr1 && snap[0] == f->d[0].msr);
    /* the rfi restores EE and returns; the rest of the program runs with no second entry */
    CHECK(advance_exact(m, 1) == 0 && snap_of(m, snap) == 0 && snap[0] == MSR_EE && snap[11] == 0);
    CHECK(advance_exact(m, f->retired - f->d[0].before - 2u) == 0);
    CHECK(snap_of(m, snap) == 0 && snap[6] == f->dec && snap[4] == f->ext && snap[11] == 0 && snap[0] == f->msr);
    {
        gc_registers r;
        gc_guest_time t;
        CHECK(gc_read_registers(m, &r) == GC_OK && r.pc == f->pc);
        memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK && t.ticks == f->ticks);
    }
    gc_destroy(m);
    return 0;
}

/* int_dec_sign_bit_refusal: a write with the sign bit set stops at the writing instruction with GC_UNSUPPORTED and
 * changes nothing (deviation from the manual, labelled). */
static int int_dec_sign_bit_refusal(void) {
    const fact *f = &F_SIGN;
    gc_machine *m = NULL; gc_progress pr; state before, after;
    CHECK(R_INT_DEC_SIGN_MAIN.words[0] == (W_LIS_R3 | (DEC_SIGN >> 16)) && R_INT_DEC_SIGN_MAIN.words[2] == W_MTDEC_R3);
    CHECK(build_words(R_INT_DEC_SIGN_MAIN.words, R_INT_DEC_SIGN_MAIN.n, NULL, 0, NULL, 0, &m));
    CHECK(advance_exact(m, f->refused_at) == 0 && capture(m, &before) == 0);
    CHECK(before.regs.pc == f->pc && before.ticks == f->ticks && before.regs.pc == ENTRY + 4u * f->refused_at);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.pc == f->pc);
    CHECK(pr.instruction == W_MTDEC_R3);
    CHECK(capture(m, &after) == 0 && same_state(&before, &after));
    CHECK(after.hash == before.hash && memcmp(after.snap, before.snap, sizeof(after.snap)) == 0);
    CHECK(after.snap[8] == DEC_RESET && after.snap[11] == 0 && f->retired == f->refused_at);
    /* sticky, and still unchanged */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0);
    CHECK(capture(m, &after) == 0 && same_state(&before, &after));
    gc_destroy(m);
    /* the largest allowed value is accepted: only bit 0 is refused */
    {
        uint32_t w[8];
        size_t k = load_r3(w, 0, DEC_SIGN - 1u);
        w[k++] = W_MTDEC_R3;
        CHECK(build_plain(w, k, &m) && advance_exact(m, (uint32_t)k) == 0 && snap_of(m, after.snap) == 0);
        CHECK(after.snap[8] == DEC_SIGN - 1u);
        gc_destroy(m);
    }
    return 0;
}

/* int_dec_rebase_seam: gc_test_time_set_ticks keeps the reading and the pending state across a jump over a pending
 * crossing and over a not-yet-reached crossing, and a refused jump changes nothing. */
static int int_dec_rebase_seam(void) {
    gc_machine *m = NULL; uint32_t snap[16]; state before, after; gc_progress pr;
    const uint32_t entry_index = F_TRACER.d[0].before;
    /* not-yet-reached crossing: the write (index 4) has retired at 5 and the crossing is at time base 2 */
    CHECK(build_scn(&S_TRACER, &m) && advance_exact(m, 5) == 0 && capture(m, &before) == 0);
    CHECK(gc_test_time_set_ticks(m, UINT64_MAX) == 0 && capture(m, &after) == 0 && same_state(&before, &after));
    CHECK(gc_test_time_set_ticks(m, (uint64_t)TB_TICKS * 1000u) == 1 && gc_test_vi_consistent(m) == 1);
    CHECK(snap_of(m, snap) == 0 && snap[11] == 0 && snap[8] == 0 && snap[9] == 1000u && snap[10] == 0);
    CHECK(advance_exact(m, DL_W0_I0 - 1u) == 0 && snap_of(m, snap) == 0 && snap[6] == 0 && snap[11] == 0);
    CHECK(advance_exact(m, 1) == 0 && snap_of(m, snap) == 0 && snap[6] == 0 && snap[11] == 1);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == VEC_DEC + 4u);
    CHECK(snap_of(m, snap) == 0 && snap[6] == 1 && snap[11] == 0);
    gc_destroy(m); m = NULL;
    /* crossing reached but not yet settled (the call ended at the deadline fetch): the request survives the jump once */
    CHECK(build_scn(&S_TRACER, &m) && advance_exact(m, entry_index) == 0);
    CHECK(snap_of(m, snap) == 0 && snap[11] == 1 && snap[6] == 0);
    CHECK(gc_test_time_set_ticks(m, (uint64_t)TB_TICKS * 5000u) == 1 && gc_test_vi_consistent(m) == 1);
    CHECK(snap_of(m, snap) == 0 && snap[11] == 1 && snap[6] == 0 && snap[9] == 5000u);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == VEC_DEC + 4u);
    CHECK(snap_of(m, snap) == 0 && snap[6] == 1 && snap[7] == 0 && snap[11] == 0);
    CHECK(advance_exact(m, 1) == 0 && advance_exact(m, 1) == 0);
    CHECK(snap_of(m, snap) == 0 && snap[6] == 1 && snap[11] == 0 && snap[0] == MSR_EE); /* no second request */
    gc_destroy(m); m = NULL;
    /* a jump over many epochs: the request is neither fabricated nor multiplied */
    CHECK(build_scn(&S_TRACER, &m) && advance_exact(m, 5) == 0);
    CHECK(gc_test_time_set_ticks(m, (uint64_t)TB_TICKS << 33) == 1 && gc_test_vi_consistent(m) == 1);
    CHECK(snap_of(m, snap) == 0 && snap[11] == 0 && snap[8] == 0 && snap[9] == 0 && snap[10] == 2u);
    CHECK(advance_exact(m, DL_W0_I0 - 1u) == 0 && snap_of(m, snap) == 0 && snap[11] == 0 && snap[6] == 0);
    CHECK(advance_exact(m, 1) == 0 && snap_of(m, snap) == 0 && snap[11] == 1);
    CHECK(advance_exact(m, 1) == 0 && advance_exact(m, 1) == 0 && snap_of(m, snap) == 0 && snap[6] == 1 && snap[11] == 0);
    gc_destroy(m);
    return 0;
}

/* int_dec_priority_external_first: both sources present at the deadline fetch, 0x500 first, the request stays latched,
 * it is taken after the rfi that restores EE, and with the line asserted again the external entry goes first again. */
static int int_dec_priority_external_first(void) {
    const fact *f = &F_PRIO;
    gc_machine *m = NULL; gc_progress pr; uint32_t snap[16];
    uint32_t retired = 0;
    CHECK(build_scn(&S_PRIO, &m));
    CHECK(advance_exact(m, f->d[0].before) == 0 && snap_of(m, snap) == 0);
    retired = f->d[0].before;
    CHECK(snap[11] == 1 && snap[4] == 0 && snap[6] == 0 && snap[0] == MSR_EE); /* latched, nothing taken yet */
    CHECK(gc_test_int_set_line(m, L_PRIO[0].level) == 1 && L_PRIO[0].at == retired);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == f->d[0].vec + 4u);
    retired += 1u;
    CHECK(snap_of(m, snap) == 0 && snap[4] == 1 && snap[6] == 0 && snap[11] == 1); /* held, not cancelled */
    CHECK(snap[1] == f->d[0].srr0 && snap[2] == f->d[0].srr1 && snap[0] == f->d[0].msr);
    /* drop the line, run the rfi: EE restored, back at SRR0 */
    CHECK(gc_test_int_set_line(m, L_PRIO[1].level) == 1 && L_PRIO[1].at == retired);
    CHECK(advance_exact(m, 1) == 0);
    retired += 1u;
    CHECK(snap_of(m, snap) == 0 && snap[0] == MSR_EE && snap[11] == 1 && snap[4] == 1 && snap[6] == 0);
    /* the line asserted again: external first again, the request still held */
    CHECK(L_PRIO[2].at == retired && f->d[1].before == retired && gc_test_int_set_line(m, L_PRIO[2].level) == 1);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == f->d[1].vec + 4u);
    retired += 1u;
    CHECK(snap_of(m, snap) == 0 && snap[4] == 2 && snap[6] == 0 && snap[11] == 1 && snap[1] == f->d[1].srr0);
    CHECK(snap[2] == f->d[1].srr1 && snap[0] == f->d[1].msr);
    /* the line dropped, the rfi restores EE, and the held request is taken at the decrementer vector */
    CHECK(L_PRIO[3].at == retired && gc_test_int_set_line(m, L_PRIO[3].level) == 1);
    CHECK(advance_exact(m, 1) == 0);
    retired += 1u;
    CHECK(f->d[2].before == retired);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == f->d[2].vec + 4u);
    retired += 1u;
    CHECK(snap_of(m, snap) == 0 && snap[4] == 2 && snap[6] == 1 && snap[11] == 0 && snap[1] == f->d[2].srr0);
    CHECK(snap[2] == f->d[2].srr1 && snap[0] == f->d[2].msr);
    /* the rest: the rfi and the two main-line words */
    CHECK(advance_exact(m, f->retired - retired) == 0);
    CHECK(snap_of(m, snap) == 0 && snap[4] == f->ext && snap[6] == f->dec && snap[11] == 0 && snap[0] == f->msr);
    {
        gc_registers r;
        gc_guest_time t;
        CHECK(gc_read_registers(m, &r) == GC_OK && r.pc == f->pc);
        memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK && t.ticks == f->ticks);
    }
    gc_destroy(m);
    return 0;
}

/* int_dec_stall_one_request: no seam may move the clock without rebasing (the clock seam re-anchors the register), so
 * a stall across whole 2^32 time-base epochs is proved on the pure functions of src/interrupt.h, which the machine calls
 * unchanged: a jump over one, two or three epochs leaves exactly one pending bit, one entry clears it with none before
 * the next crossing, and the re-anchored crossing is the closed form of the next epoch. */
typedef struct { uint64_t tb, anchor; uint32_t pending; uint64_t crossing; uint32_t read; } stall_fact;
/* Expected settled state after a stall to time base tb from the reset (all ones anchored at 0), every value an output of
 * the oracle's epoch walk (python big integers, one crossing at a time, cross-checked against a per-tick simulation).
 * The first six rows sit five counts after, and exactly on, the crossing of epoch k; the last two are the count before the
 * first crossing, where nothing has latched, and before the second. Only the tb column is an input of the case. */
static const stall_fact STALL[] = {
    {UINT64_C(0x100000005) /* tb = 1 x 2^32 + 5 */, UINT64_C(0x100000000) /* ref:dec_stall_e1_d5_anchor */, 1 /* ref:dec_stall_e1_d5_pending */,
     UINT64_C(0x200000000) /* ref:dec_stall_e1_d5_crossing */, UINT32_C(0xFFFFFFFA) /* ref:dec_stall_e1_d5_read */},
    {UINT64_C(0x200000005) /* tb = 2 x 2^32 + 5 */, UINT64_C(0x200000000) /* ref:dec_stall_e2_d5_anchor */, 1 /* ref:dec_stall_e2_d5_pending */,
     UINT64_C(0x300000000) /* ref:dec_stall_e2_d5_crossing */, UINT32_C(0xFFFFFFFA) /* ref:dec_stall_e2_d5_read */},
    {UINT64_C(0x300000005) /* tb = 3 x 2^32 + 5 */, UINT64_C(0x300000000) /* ref:dec_stall_e3_d5_anchor */, 1 /* ref:dec_stall_e3_d5_pending */,
     UINT64_C(0x400000000) /* ref:dec_stall_e3_d5_crossing */, UINT32_C(0xFFFFFFFA) /* ref:dec_stall_e3_d5_read */},
    {UINT64_C(0x100000000) /* tb = 1 x 2^32 + 0 */, UINT64_C(0x100000000) /* ref:dec_stall_e1_d0_anchor */, 1 /* ref:dec_stall_e1_d0_pending */,
     UINT64_C(0x200000000) /* ref:dec_stall_e1_d0_crossing */, UINT32_C(0xFFFFFFFF) /* ref:dec_stall_e1_d0_read */},
    {UINT64_C(0x200000000) /* tb = 2 x 2^32 + 0 */, UINT64_C(0x200000000) /* ref:dec_stall_e2_d0_anchor */, 1 /* ref:dec_stall_e2_d0_pending */,
     UINT64_C(0x300000000) /* ref:dec_stall_e2_d0_crossing */, UINT32_C(0xFFFFFFFF) /* ref:dec_stall_e2_d0_read */},
    {UINT64_C(0x300000000) /* tb = 3 x 2^32 + 0 */, UINT64_C(0x300000000) /* ref:dec_stall_e3_d0_anchor */, 1 /* ref:dec_stall_e3_d0_pending */,
     UINT64_C(0x400000000) /* ref:dec_stall_e3_d0_crossing */, UINT32_C(0xFFFFFFFF) /* ref:dec_stall_e3_d0_read */},
    {UINT64_C(0xFFFFFFFF) /* tb = 2^32 - 1 */, UINT64_C(0x0) /* ref:dec_stall_e1_m1_anchor */, 0 /* ref:dec_stall_e1_m1_pending */,
     UINT64_C(0x100000000) /* ref:dec_stall_e1_m1_crossing */, UINT32_C(0x00000000) /* ref:dec_stall_e1_m1_read */},
    {UINT64_C(0x1FFFFFFFF) /* tb = 2 x 2^32 - 1 */, UINT64_C(0x100000000) /* ref:dec_stall_e2_m1_anchor */, 1 /* ref:dec_stall_e2_m1_pending */,
     UINT64_C(0x200000000) /* ref:dec_stall_e2_m1_crossing */, UINT32_C(0x00000000) /* ref:dec_stall_e2_m1_read */},
};

static int int_dec_stall_one_request(void) {
    for (size_t i = 0; i < sizeof(STALL) / sizeof(STALL[0]); ++i) {
        const stall_fact *f = &STALL[i];
        gc_intr s, a, settled;
        intr_reset(&s);
        settled = intr_dec_settled(&s, f->tb);
        CHECK(settled.dec_pending == f->pending && settled.dec_anchor == f->anchor);
        CHECK(intr_dec_crossing(&settled) == f->crossing && intr_dec_read(&settled, f->tb) == f->read);
        CHECK(intr_dec_settled(&settled, f->tb).dec_anchor == f->anchor); /* idempotent at one time base */
        if (!f->pending) {
            a = s;
            a.msr = GC_MSR_EE;
            CHECK(intr_pending(&a, f->tb) == 0 && a.dec_pending == 0);
            continue;
        }
        a = s;
        CHECK(intr_pending(&a, f->tb) == 0); /* EE clear: gated, nothing changes the latch rule */
        a.msr = GC_MSR_EE;
        CHECK(intr_pending(&a, f->tb) == VEC_DEC && a.dec_pending == f->pending && a.dec_anchor == f->anchor);
        CHECK(a.dec_value == DEC_RESET && intr_dec_crossing(&a) == f->crossing);
        CHECK(intr_enter(&a, 0x80003120u, VEC_DEC) == VEC_DEC && a.dec_pending == 0 && a.taken_dec == 1 && a.taken_ext == 0);
        a.msr = GC_MSR_EE;
        /* no second request at the same time base or any time base before the next crossing */
        CHECK(intr_pending(&a, f->tb) == 0 && intr_pending(&a, f->crossing - 1u) == 0 && a.dec_pending == 0);
        /* and exactly one at the next crossing, the oracle's */
        CHECK(intr_pending(&a, f->crossing) == VEC_DEC && a.dec_pending == 1 && a.dec_anchor == f->crossing);
        /* settling late equals settling early: the same hash */
        gc_intr early = intr_dec_settled(&s, UINT64_C(1) << 32), late = intr_dec_settled(&s, f->tb);
        early = intr_dec_settled(&early, f->tb);
        CHECK(intr_hash(&early) == intr_hash(&late));
    }
    return 0;
}

static const gc_profile_id legacy_profiles[] = {GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI,
                                                GC_PROFILE_HOMEBREW_SI};

/* Everything a refusal must leave alone: registers (with pc), a RAM window, the SI hash, the interrupt hash and guest
 * time on the timed profiles. */
typedef struct { gc_registers regs; uint8_t window[128]; uint64_t si, in, ticks; } observation;

static int observe(gc_machine *m, gc_profile_id profile, observation *o) {
    memset(o, 0, sizeof(*o));
    CHECK(gc_read_registers(m, &o->regs) == GC_OK);
    CHECK(gc_read_memory(m, profile == GC_PROFILE_SYNTHETIC ? GC_RAM_BASE : ENTRY, o->window, sizeof(o->window)) == GC_OK);
    o->si = gc_test_si_state_hash(m);
    o->in = gc_test_int_state_hash(m);
    if (profile >= GC_PROFILE_HOMEBREW_VI) {
        gc_guest_time t;
        memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK);
        o->ticks = t.ticks;
    }
    return 0;
}

static int same_obs(const observation *a, const observation *b) {
    return memcmp(&a->regs, &b->regs, sizeof(a->regs)) == 0 && memcmp(a->window, b->window, sizeof(a->window)) == 0 &&
           a->si == b->si && a->in == b->in && a->ticks == b->ticks;
}

static int build_legacy(uint32_t word, gc_profile_id profile, gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    if (profile == GC_PROFILE_SYNTHETIC) {
        uint8_t small[256] = {0};
        put(small, word);
        return gc_create(small, 4, out) == GC_OK;
    }
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, bytes, dol_image(&word, 1, NULL, 0, NULL, 0, bytes), out) == GC_OK;
}

/* The accepted grammar of the SPR forms, written from the field layout (rD or rS free, every other bit pinned; the SPR
 * number is the low five bits of the rA slot plus the high five of the rB slot shifted up). */
static int form_accepted(uint32_t word) {
    if ((word & UINT32_C(0xFC1FFFFF)) == UINT32_C(0x7C0000A6)) return 1; /* mfmsr */
    if ((word & UINT32_C(0xFC1FFFFF)) == UINT32_C(0x7C000124)) return 1; /* mtmsr */
    if (word == W_RFI) return 1;
    const uint32_t kind = word & UINT32_C(0xFC0007FF);
    const unsigned number = ((word >> 16) & 31u) | (((word >> 11) & 31u) << 5);
    if (kind == UINT32_C(0x7C0002A6))
        return number == SPR_SRR0 || number == SPR_SRR1 || number == SPR_DEC || number == SPR_LR || number == SPR_CTR ||
               number == SPR_TBL || number == SPR_TBU;
    if (kind == UINT32_C(0x7C0003A6))
        return number == SPR_SRR0 || number == SPR_SRR1 || number == SPR_DEC || number == SPR_LR || number == SPR_CTR;
    return 0;
}

/* A probe word after a program that loads r3 with a small positive value: refused words change nothing. */
static int probe(uint32_t word, int expect_accept, int opcode_flip) {
    gc_machine *m = NULL; gc_progress pr; observation before, after; uint32_t w[8];
    size_t n = load_r3(w, 0, UINT32_C(0x1000));
    w[n++] = word;
    CHECK(build_plain(w, n, &m) && advance_exact(m, (uint32_t)n - 1u) == 0);
    CHECK(observe(m, GC_PROFILE_HOMEBREW_INT, &before) == 0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK);
    CHECK(observe(m, GC_PROFILE_HOMEBREW_INT, &after) == 0);
    if (expect_accept) {
        CHECK(pr.retired == 1 && pr.stop == GC_BUDGET_EXHAUSTED);
    } else if (opcode_flip) {
        /* A flip of the primary opcode can name another legitimate instruction; it must never touch the interrupt
         * state, and when it is refused it must change nothing. */
        CHECK(before.in == after.in);
        if (pr.stop == GC_UNSUPPORTED) CHECK(pr.retired == 0 && same_obs(&before, &after));
    } else {
        CHECK(pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.pc == before.regs.pc && pr.instruction == word);
        CHECK(same_obs(&before, &after));
    }
    gc_destroy(m);
    return 0;
}

/* int_dec_forms_refusals: every single-bit neighbour of the two DEC words (the Rc bit is bit 31, flipped like the
 * rest) is refused with unchanged state unless the grammar accepts it, every other SPR number is refused for both
 * kinds, and the DEC words themselves are refused unchanged on the four legacy profiles. */
static int int_dec_forms_refusals(void) {
    const uint32_t words[] = {W_MFDEC_R4, W_MTDEC_R3};
    for (size_t i = 0; i < COUNT(words); ++i) {
        CHECK(form_accepted(words[i]));
        for (unsigned b = 0; b < 32; ++b) {
            const uint32_t w = words[i] ^ (UINT32_C(1) << b);
            CHECK(probe(w, form_accepted(w), b >= 26u) == 0);
        }
    }
    /* The numbers one bit away from 22 in the ten-bit field are refused for both kinds (an explicit sweep of the
     * neighbours of the SPR field alone, apart from the whole-word flips above). */
    for (unsigned bit = 0; bit < 10u; ++bit) {
        const unsigned number = SPR_DEC ^ (1u << bit);
        const uint32_t field = ((number & 31u) << 5 | (number >> 5)) << 11;
        CHECK(!form_accepted(W_MFSPR_BASE | field) && !form_accepted(W_MTSPR_BASE | field));
        CHECK(probe(W_MFSPR_BASE | field, 0, 0) == 0 && probe(W_MTSPR_BASE | field, 0, 0) == 0);
    }
    for (size_t f = 0; f < COUNT(words); ++f) {
        for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
            gc_machine *m = NULL; gc_progress pr; observation before, after;
            CHECK(build_legacy(words[f], legacy_profiles[i], &m));
            CHECK(observe(m, legacy_profiles[i], &before) == 0);
            CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.instruction == words[f]);
            CHECK(observe(m, legacy_profiles[i], &after) == 0 && same_obs(&before, &after) && pr.pc == before.regs.pc);
            CHECK(gc_test_int_state_hash(m) == 0 && gc_test_int_set_line(m, 1) == 0);
            gc_destroy(m);
        }
    }
    return 0;
}

/* A partition is a strictly increasing list of retired counts inside (0, budget) at which the host ends a call. The
 * scenario's own line events end calls too. `events` is the line list in force. A span longer than the call limit is run
 * in calls of at most GC_MAX_BUDGET. */
static int run_part(const scn *s, const lev *events, size_t nevents, const uint32_t *cuts, size_t ncuts, uint32_t budget,
                    gc_machine **out) {
    gc_machine *m = NULL;
    uint32_t pos = 0;
    size_t ci = 0;
    CHECK(build_scn(s, &m));
    while (pos < budget) {
        uint32_t next = budget;
        for (size_t i = 0; i < nevents; ++i) {
            if (events[i].at == pos && s->lines != L_NONE) CHECK(gc_test_int_set_line(m, events[i].level) == 1);
            if (events[i].at > pos && events[i].at < next && s->lines != L_NONE) next = events[i].at;
        }
        while (ci < ncuts && cuts[ci] <= pos) ++ci;
        if (ci < ncuts && cuts[ci] < next) next = cuts[ci];
        if (next - pos > GC_MAX_BUDGET) next = pos + GC_MAX_BUDGET;
        if (advance_exact(m, next - pos)) { gc_destroy(m); return 1; }
        pos = next;
    }
    *out = m;
    return 0;
}

static int whole_run(const scn *s, state *st) {
    gc_machine *m = NULL;
    CHECK(run_part(s, s->lines, s->nlines, NULL, 0, s->f->retired, &m) == 0);
    int rc = capture(m, st);
    gc_destroy(m);
    return rc;
}

/* The final state against the oracle's scenario outputs. */
static int expect_end(const scn *s, const state *st) {
    const fact *f = s->f;
    CHECK(st->regs.pc == f->pc);
    CHECK(st->snap[0] == f->msr);
    CHECK(ext_taken(st) == f->ext && dec_taken(st) == f->dec && st->snap[11] == 0);
    CHECK(st->ticks == (uint64_t)K_TICKS * f->retired + (uint64_t)ENTRY_TICKS * (f->ext + f->dec));
    CHECK(st->ticks == f->ticks);
    return 0;
}

static int equals_whole(const scn *s, const state *whole, const uint32_t *cuts, size_t ncuts) {
    gc_machine *m = NULL; state st;
    CHECK(run_part(s, s->lines, s->nlines, cuts, ncuts, s->f->retired, &m) == 0);
    int rc = capture(m, &st);
    gc_destroy(m);
    if (rc) return 1;
    CHECK(same_state(whole, &st));
    return 0;
}

/* The cuts one before, at and after count c, one by one and all together, each equal to the unsliced run. */
static int around(const scn *s, const state *whole, uint32_t c) {
    uint32_t one[1];
    const uint32_t last = s->f->retired - 1u;
    CHECK(c >= 2u && c <= last);
    for (int d = -1; d <= 1; ++d) {
        one[0] = c + (uint32_t)d;
        if (one[0] > last) continue;
        CHECK(equals_whole(s, whole, one, 1) == 0);
    }
    if (c + 1u <= last) {
        const uint32_t three[3] = {c - 1u, c, c + 1u};
        CHECK(equals_whole(s, whole, three, 3) == 0);
        const uint32_t pair[2] = {c - 1u, c + 1u};
        CHECK(equals_whole(s, whole, pair, 2) == 0);
    }
    return 0;
}

static uint32_t rng_state = UINT32_C(0x9E3779B9);
static uint32_t rng(void) {
    rng_state ^= rng_state << 13; rng_state ^= rng_state >> 17; rng_state ^= rng_state << 5;
    return rng_state;
}

/* The state at a call end after exactly n retired instructions: the clock identity, and the entries so far. */
static int state_at(const scn *s, uint32_t n, uint64_t expect_dec, state *st) {
    gc_machine *m = NULL;
    CHECK(run_part(s, s->lines, s->nlines, NULL, 0, n, &m) == 0);
    int rc = capture(m, st);
    gc_destroy(m);
    if (rc) return 1;
    CHECK(st->ticks == (uint64_t)K_TICKS * n + (uint64_t)ENTRY_TICKS * (ext_taken(st) + dec_taken(st)));
    CHECK(dec_taken(st) == expect_dec);
    return 0;
}

/* int_dec_split_cut_deadline: delivery of the DEC-driven scenarios is identical across partitions that cut at the DEC
 * deadline instruction, one before and one after, the one-instruction partition and 64 seeded random partitions. */
static int int_dec_split_cut_deadline(void) {
    static const scn *list[] = {&S_TRACER, &S_LATCH, &S_PRIO};
    static uint32_t cuts[64];
    state whole, st;
    for (size_t i = 0; i < COUNT(list); ++i) {
        const scn *s = list[i];
        CHECK(whole_run(s, &whole) == 0 && expect_end(s, &whole) == 0);
        CHECK(s->f->retired - 1u <= COUNT(cuts));
        /* every cut at the entry instruction of each delivery (the DEC-deadline fetch where the request is taken) */
        for (size_t k = 0; k < COUNT(s->f->d); ++k)
            if (s->f->d[k].vec) CHECK(around(s, &whole, s->f->d[k].before) == 0);
        /* the latch scenario's request is set at fetch DL_W0_I2 with EE clear, long before its entry */
        if (s == &S_LATCH) CHECK(around(s, &whole, DL_W0_I2) == 0);
        /* the one-instruction partition */
        for (uint32_t c = 1; c < s->f->retired; ++c) cuts[c - 1u] = c;
        CHECK(equals_whole(s, &whole, cuts, s->f->retired - 1u) == 0);
    }
    /* the unsliced state at the deadline fetch: the request is set but not yet taken, one call later it is taken */
    CHECK(state_at(&S_TRACER, S_TRACER.f->d[0].before, 0, &st) == 0 && st.snap[11] == 1);
    CHECK(state_at(&S_TRACER, S_TRACER.f->d[0].before + 1u, 1, &st) == 0 && st.snap[11] == 0);
    CHECK(state_at(&S_LATCH, S_LATCH.f->d[0].before, 0, &st) == 0 && st.snap[11] == 1);
    CHECK(state_at(&S_LATCH, S_LATCH.f->d[0].before + 1u, 1, &st) == 0);
    /* 64 seeded random partitions per scenario; density runs from nearly every instruction to a few cuts */
    static const uint32_t density[] = {2u, 3u, 5u, 8u};
    rng_state = UINT32_C(0x9E3779B9);
    for (size_t i = 0; i < COUNT(list); ++i) {
        const scn *s = list[i];
        CHECK(whole_run(s, &whole) == 0);
        for (unsigned round = 0; round < 64u; ++round) {
            size_t n = 0;
            const uint32_t d = density[round % COUNT(density)];
            for (uint32_t c = 1; c < s->f->retired; ++c) if (rng() % d == 0) cuts[n++] = c;
            CHECK(equals_whole(s, &whole, cuts, n) == 0);
        }
    }
    return 0;
}

/* Negative control (enrolled in the canonical gate): a measured value is compared with a deliberately wrong
 * expectation, so the process must fail with exit status 42, one marker line on stderr and empty stdout. */
static int wrong_result(void) {
    state st;
    active = "wrong_result";
    CHECK(whole_run(&S_TRACER, &st) == 0);
    ++checks;
    if (st.ticks != (uint64_t)F_TRACER.ticks + 1u) {
        fprintf(stderr, "EXPECTED_INT_DEC_WRONG_RESULT observed=%u expected=%u\n", (unsigned)st.ticks, (unsigned)(F_TRACER.ticks + 1u));
        return 42;
    }
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"int_dec_reset_value", int_dec_reset_value},
        {"int_dec_closed_form", int_dec_closed_form},
        {"int_dec_deadline_edges", int_dec_deadline_edges},
        {"int_dec_latch_no_cancel", int_dec_latch_no_cancel},
        {"int_dec_sign_bit_refusal", int_dec_sign_bit_refusal},
        {"int_dec_rebase_seam", int_dec_rebase_seam},
        {"int_dec_priority_external_first", int_dec_priority_external_first},
        {"int_dec_stall_one_request", int_dec_stall_one_request},
        {"int_dec_forms_refusals", int_dec_forms_refusals},
        {"int_dec_split_cut_deadline", int_dec_split_cut_deadline},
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
