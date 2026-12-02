/* CPU-05 split invariance of delivery (stage 19s) for the homebrew-int-1 profile: the same guest, the same host line
 * events at the same retired counts and a different cutting of the run into advance calls must end in the same
 * registers, pc, taken counters, guest ticks, interrupt hash and a RAM window. The cut sets include the instruction
 * whose end tick reaches the first VI half-line boundary, the mtmsr that sets EE with the line pending and the rfi
 * (with the line asserted, dropped and cleared in SRR1), a one-instruction partition and seeded random partitions.
 * A host line event is applied between calls at the retired count the oracle names, so every partition contains the
 * event counts as cuts; the cuts under test are added to them. The decrementer-deadline cut is not here: the
 * decrementer is not part of this phase (see the stage 19c note of the admission contract).
 *
 * The line is raised and dropped only through the private seam of src/test_int.h, which exists only in the
 * allocation-test variant of the library that this test links.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a colon and
 * an id, with one tag per id. Each guest word row is a name string followed by a braced word list and is checked as a
 * whole. Every expected delivery index, SRR0, SRR1, MSR, final pc, counter and the retired count of the first VI
 * boundary below is an output of tools/irq_reference.py (the generated block carries one tag per value and the line
 * events that the scenario feeds); no expected value is computed from emulator output. The oracle derives the boundary
 * from the 486 MHz core clock, the 13.5 MHz sample clock and the 858-sample NTSC line, and every delivery from the
 * manual tables as an algorithm; it shares no code with src/ and never runs the emulator. When a derived value and a
 * literal disagree, find which one is wrong from the tables; do not edit either side to match the other. The command
 * lines
 *
 *     python3 -I tools/irq_reference.py --check tests/int_split_api.c
 *     python3 -I tools/irq_reference.py --self-test
 *
 * Every rule here is spec-derived, hardware-unverified: this proves rule-following under slicing, not hardware accuracy.
 * The VI beam itself is not read back by this test (it has no seam into the interrupt hash); it is crossed so that the
 * boundary processing sits inside the slices under test.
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
#define VEC_EXT UINT32_C(0x80000500) /* ref:vec_ext */

static unsigned checks;
static const char *active = "int_split";

/* The model clock and the VI timing, tied to the library constants at compile time. */
#define K_TICKS 3u /* ref:ticks_per_retired */
#define ENTRY_TICKS 0u /* ref:entry_ticks */
#define VI_SAMPLE_TICKS 36u /* ref:vi_sample_ticks */
#define VI_HALF_LINE_SAMPLES 429u /* ref:vi_half_line_samples */
#define VI_FIRST_BOUNDARY_TICKS 15444u /* ref:vi_first_boundary_ticks */
#define VI_FIRST_BOUNDARY_RETIRED 5148u /* ref:vi_first_boundary_retired */
#define SPLIT_RAISE 5102u /* ref:split_raise */
#define SPLIT_DROP 5152u /* ref:split_drop */
_Static_assert(GC_INT_ENTRY_TICKS == ENTRY_TICKS, "interrupt entry adds no ticks");
_Static_assert(ENTRY_TICKS == 0u, "the one-boundary-per-call argument of vi.h rests on zero entry cost");
_Static_assert((uint64_t)K_TICKS * GC_MAX_BUDGET < (uint64_t)VI_SAMPLE_TICKS * VI_HALF_LINE_SAMPLES,
               "at most one VI half-line boundary can fall inside one advance call");
_Static_assert(VI_SAMPLE_TICKS * VI_HALF_LINE_SAMPLES == VI_FIRST_BOUNDARY_TICKS, "first boundary tick");
_Static_assert((VI_FIRST_BOUNDARY_TICKS + K_TICKS - 1u) / K_TICKS == VI_FIRST_BOUNDARY_RETIRED, "first boundary retired count");

typedef struct { uint32_t at, level; } lev;
typedef struct { const char *name; uint32_t words[8]; size_t n; } row;
typedef struct { uint32_t before, srr0, srr1, msr; } dfact;
typedef struct {
    uint32_t deliveries, retired, ticks, msr, srr0, srr1, pc, ext;
    dfact d[1];
} fact;
typedef struct { const row *main, *handler; const lev *lines; size_t nlines; const fact *f; } scn;

/* BEGIN generated from tools/irq_reference.py (rows, line events and scenario outputs); never edit by hand */
static const row R_INT_TRACER_MAIN = {"int_tracer_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 8};
static const row R_INT_TRACER_HANDLER = {"int_tracer_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 2};
static const row R_INT_DLV_EE_GATE = {"int_dlv_ee_gate", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x60000000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 6};
static const row R_INT_DLV_HANDLER_NOPS = {"int_dlv_handler_nops", {UINT32_C(0x60000000), UINT32_C(0x60000000)}, 2};
static const row R_INT_DLV_MAIN_EE = {"int_dlv_main_ee", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 6};
static const row R_INT_DLV_HANDLER_RFI = {"int_dlv_handler_rfi", {UINT32_C(0x4C000064)}, 1};
static const row R_INT_DLV_HANDLER_CLEAR = {"int_dlv_handler_clear", {UINT32_C(0x38800000), UINT32_C(0x7C9B03A6), UINT32_C(0x4C000064)}, 3};
static const row R_INT_SPLIT_MAIN = {"int_split_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 4};
static const lev L_TRACER[] = {{3, 1}, {4, 0}};
static const lev L_EE_GATE[] = {{0, 1}};
static const lev L_REENTRY3[] = {{0, 1}};
static const lev L_RFI_CLEAR[] = {{3, 1}};
static const lev L_SPLIT_BOUNDARY[] = {{5102, 1}, {5152, 0}};
static const lev L_SPLIT_STORM[] = {{0, 1}};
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
static const fact F_SPLIT_BOUNDARY = {
    .deliveries = UINT32_C(0x00000019) /* ref:sc_split_boundary_deliveries */,
    .retired = UINT32_C(0x00001428) /* ref:sc_split_boundary_retired */,
    .ticks = UINT32_C(0x00003C78) /* ref:sc_split_boundary_ticks */,
    .msr = UINT32_C(0x00008000) /* ref:sc_split_boundary_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_split_boundary_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_split_boundary_srr1 */,
    .pc = UINT32_C(0x8000310C) /* ref:sc_split_boundary_pc */,
    .ext = UINT32_C(0x00000019) /* ref:sc_split_boundary_ext */,
    .d[0].before = UINT32_C(0x000013EE) /* ref:sc_split_boundary_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_split_boundary_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_split_boundary_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_split_boundary_d0_msr */,
};
static const fact F_SPLIT_STORM = {
    .deliveries = UINT32_C(0x00001FFD) /* ref:sc_split_storm_deliveries */,
    .retired = UINT32_C(0x00002000) /* ref:sc_split_storm_retired */,
    .ticks = UINT32_C(0x00006000) /* ref:sc_split_storm_ticks */,
    .msr = UINT32_C(0x00008000) /* ref:sc_split_storm_msr */,
    .srr0 = UINT32_C(0x8000310C) /* ref:sc_split_storm_srr0 */,
    .srr1 = UINT32_C(0x00008000) /* ref:sc_split_storm_srr1 */,
    .pc = UINT32_C(0x8000310C) /* ref:sc_split_storm_pc */,
    .ext = UINT32_C(0x00001FFD) /* ref:sc_split_storm_ext */,
    .d[0].before = UINT32_C(0x00000003) /* ref:sc_split_storm_d0_before */,
    .d[0].srr0 = UINT32_C(0x8000310C) /* ref:sc_split_storm_d0_srr0 */,
    .d[0].srr1 = UINT32_C(0x00008000) /* ref:sc_split_storm_d0_srr1 */,
    .d[0].msr = UINT32_C(0x00000000) /* ref:sc_split_storm_d0_msr */,
};
/* END generated */

#define S(name, mainrow, handlerrow) \
    static const scn S_##name = {&(mainrow), &(handlerrow), L_##name, COUNT(L_##name), &F_##name}
S(TRACER, R_INT_TRACER_MAIN, R_INT_TRACER_HANDLER);
S(EE_GATE, R_INT_DLV_EE_GATE, R_INT_DLV_HANDLER_NOPS);
S(REENTRY3, R_INT_DLV_MAIN_EE, R_INT_DLV_HANDLER_RFI);
S(RFI_CLEAR, R_INT_DLV_MAIN_EE, R_INT_DLV_HANDLER_CLEAR);
S(SPLIT_BOUNDARY, R_INT_SPLIT_MAIN, R_INT_TRACER_HANDLER);
S(SPLIT_STORM, R_INT_DLV_MAIN_EE, R_INT_DLV_HANDLER_RFI);

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

#define IMAGE_BYTES 2048u
/* DOL image: header (256 bytes), a text section at ENTRY of the main words and a second one at the external vector. */
static size_t dol_image(const row *main, const row *handler, uint8_t *bytes) {
    memset(bytes, 0, IMAGE_BYTES);
    for (size_t i = 0; i < main->n; ++i) put(bytes + 256 + 4 * i, main->words[i]);
    for (size_t i = 0; i < handler->n; ++i) put(bytes + 256 + 4 * main->n + 4 * i, handler->words[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)main->n * 4);
    put(bytes + 0x04, 256 + (uint32_t)main->n * 4); put(bytes + 0x4c, VEC_EXT); put(bytes + 0x94, (uint32_t)handler->n * 4);
    put(bytes + 0xe0, ENTRY);
    return 256 + (main->n + handler->n) * 4;
}

static int build_scn(const scn *s, gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, bytes, dol_image(s->main, s->handler, bytes), out) == GC_OK;
}

/* Everything observable at one point: registers (with pc), the interrupt snapshot, the state hash, guest time and a
 * RAM window over the program and the vector (the handler counter lives in a register, the window catches stray writes). */
#define WINDOW 0x40u
typedef struct { gc_registers regs; uint32_t snap[16]; uint64_t hash, ticks; uint8_t ram[2][WINDOW]; } state;

static int capture(gc_machine *m, state *s) {
    memset(s, 0, sizeof(*s));
    CHECK(gc_read_registers(m, &s->regs) == GC_OK);
    CHECK(gc_test_int_snapshot(m, s->snap) == 1);
    s->hash = gc_test_int_state_hash(m);
    gc_guest_time t;
    memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
    CHECK(gc_read_guest_time(m, &t) == GC_OK);
    s->ticks = t.ticks;
    CHECK(gc_read_memory(m, ENTRY, s->ram[0], WINDOW) == GC_OK);
    CHECK(gc_read_memory(m, VEC_EXT, s->ram[1], WINDOW) == GC_OK);
    return 0;
}

static int same_state(const state *a, const state *b) {
    return memcmp(&a->regs, &b->regs, sizeof(a->regs)) == 0 && memcmp(a->snap, b->snap, sizeof(a->snap)) == 0 &&
           a->hash == b->hash && a->ticks == b->ticks && memcmp(a->ram, b->ram, sizeof(a->ram)) == 0;
}

/* The snapshot words used here: 0 MSR, 1 SRR0, 2 SRR1, 3 line, 4 and 5 external-taken, 6 and 7 decrementer-taken. */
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

/* A partition is a strictly increasing list of retired counts inside (0, budget) at which the host ends a call. The
 * scenario's own line events end calls too: an event at the count is applied before the next call. `events` is the
 * line list in force (the scenario's, or a deliberately shifted copy). A span longer than the call limit is run in
 * calls of at most GC_MAX_BUDGET, so the "unsliced" reference of a long scenario is the coarsest legal slicing. */
static int run_part(const scn *s, const lev *events, const uint32_t *cuts, size_t ncuts, uint32_t budget, gc_machine **out) {
    gc_machine *m = NULL;
    CHECK(build_scn(s, &m));
    uint32_t pos = 0;
    size_t ci = 0;
    while (pos < budget) {
        uint32_t next = budget;
        for (size_t i = 0; i < s->nlines; ++i) {
            if (events[i].at == pos) CHECK(gc_test_int_set_line(m, events[i].level) == 1);
            if (events[i].at > pos && events[i].at < next) next = events[i].at;
        }
        while (ci < ncuts && cuts[ci] <= pos) ++ci;
        if (ci < ncuts && cuts[ci] < next) next = cuts[ci];
        /* One call holds at most GC_MAX_BUDGET instructions, so the reference run is cut at multiples of that too. */
        if (next - pos > GC_MAX_BUDGET) next = pos + GC_MAX_BUDGET;
        if (advance_exact(m, next - pos)) { gc_destroy(m); return 1; }
        pos = next;
    }
    *out = m;
    return 0;
}

static int whole_run(const scn *s, state *st) {
    gc_machine *m = NULL;
    CHECK(run_part(s, s->lines, NULL, 0, s->f->retired, &m) == 0);
    int rc = capture(m, st);
    gc_destroy(m);
    return rc;
}

/* The final state against the oracle's scenario outputs. */
static int expect_end(const scn *s, const state *st) {
    const fact *f = s->f;
    CHECK(st->regs.pc == f->pc);
    CHECK(st->snap[0] == f->msr && st->snap[1] == f->srr0 && st->snap[2] == f->srr1);
    CHECK(ext_taken(st) == f->ext && dec_taken(st) == 0 && f->deliveries == f->ext);
    CHECK(st->ticks == (uint64_t)K_TICKS * f->retired + (uint64_t)ENTRY_TICKS * f->ext);
    CHECK(st->ticks == f->ticks);
    return 0;
}

/* One partition against the unsliced run. */
static int equals_whole(const scn *s, const state *whole, const uint32_t *cuts, size_t ncuts) {
    gc_machine *m = NULL; state st;
    CHECK(run_part(s, s->lines, cuts, ncuts, s->f->retired, &m) == 0);
    int rc = capture(m, &st);
    gc_destroy(m);
    if (rc) return 1;
    CHECK(same_state(whole, &st));
    return 0;
}

/* The state at a call end after exactly n retired instructions: the clock identity and the delivery count the oracle
 * gives (a delivery happens at the first fetch of the next call, so none is taken at the end of a call that stops at
 * the fetch point of the entry). */
static int state_at(const scn *s, uint32_t n, uint64_t expect_ext, state *st) {
    gc_machine *m = NULL;
    CHECK(run_part(s, s->lines, NULL, 0, n, &m) == 0);
    int rc = capture(m, st);
    gc_destroy(m);
    if (rc) return 1;
    CHECK(st->ticks == (uint64_t)K_TICKS * n + (uint64_t)ENTRY_TICKS * ext_taken(st));
    CHECK(ext_taken(st) == expect_ext);
    return 0;
}

/* The cuts one before, at and after count c, one by one and all together, each equal to the unsliced run. */
static int around(const scn *s, const state *whole, uint32_t c) {
    uint32_t one[1];
    const uint32_t last = s->f->retired - 1u; /* the largest cut that still leaves a call to run */
    CHECK(c >= 2u && c <= last);
    for (int d = -1; d <= 1; ++d) {
        one[0] = c + (uint32_t)d;
        if (one[0] > last) continue; /* the count one after is the end of the run */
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

/* Cut at the instruction whose end tick reaches the first VI half-line boundary, with a handler running across it. */
static int int_split_cut_boundary(void) {
    const scn *s = &S_SPLIT_BOUNDARY;
    const uint32_t b = VI_FIRST_BOUNDARY_RETIRED;
    state whole, st;
    CHECK(s->f->d[0].before == SPLIT_RAISE && s->f->retired > b + 2u && SPLIT_DROP > b && SPLIT_RAISE < b);
    /* The raised line spans the boundary, and the instruction that reaches it (index b - 1) is a handler rfi: the
     * handler starts at SPLIT_RAISE with an addi and alternates with rfi. */
    CHECK(((b - 1u) - (SPLIT_RAISE + 1u)) % 2u == 0u);
    CHECK(whole_run(s, &whole) == 0 && expect_end(s, &whole) == 0);
    /* Entries taken at the end of a call that stops after n retired instructions are the deliveries whose fetch
     * point is below n; the deliveries are at SPLIT_RAISE + 2k. */
    for (uint32_t n = b - 1u; n <= b + 1u; ++n) {
        const uint64_t expect = n > SPLIT_RAISE ? (uint64_t)((n - SPLIT_RAISE + 1u) / 2u) : 0u;
        CHECK(state_at(s, n, expect, &st) == 0);
    }
    CHECK(around(s, &whole, b) == 0);
    /* Wider neighbourhood, including the raise and drop events. */
    for (uint32_t c = b - 3u; c <= b + 3u; ++c) {
        const uint32_t one[1] = {c};
        CHECK(equals_whole(s, &whole, one, 1) == 0);
    }
    CHECK(around(s, &whole, SPLIT_RAISE) == 0);
    CHECK(around(s, &whole, SPLIT_DROP) == 0);
    const uint32_t all[] = {SPLIT_RAISE - 1u, SPLIT_RAISE, SPLIT_RAISE + 1u, b - 1u, b, b + 1u, SPLIT_DROP - 1u, SPLIT_DROP, SPLIT_DROP + 1u};
    CHECK(equals_whole(s, &whole, all, COUNT(all)) == 0);
    return 0;
}

/* Cut around the mtmsr that sets EE while the line is already pending. */
static int int_split_cut_ee_enable(void) {
    const scn *s = &S_EE_GATE;
    const uint32_t m = s->f->d[0].before - 1u; /* the mtmsr retires just before entry */
    state whole, st;
    CHECK(whole_run(s, &whole) == 0 && expect_end(s, &whole) == 0);
    CHECK(around(s, &whole, m) == 0);
    CHECK(around(s, &whole, m + 1u) == 0);
    /* Not delivered at the end of the call that retires the mtmsr, delivered at the first fetch after it. */
    CHECK(state_at(s, m + 1u, 0, &st) == 0 && st.snap[0] == UINT32_C(0x00008000) /* ref:msr_ee */ && st.snap[3] == 1u);
    CHECK(state_at(s, m + 2u, 1, &st) == 0 && st.regs.pc == VEC_EXT + 4u);
    return 0;
}

/* Cut around the rfi: the line dropped before it (tracer), asserted through it (level re-entry) and SRR1 cleared. */
static int int_split_cut_rfi(void) {
    static const struct { const scn *s; uint32_t rfi_offset; } cases[] = {
        {&S_TRACER, 1}, {&S_REENTRY3, 0}, {&S_RFI_CLEAR, 2}};
    for (size_t i = 0; i < COUNT(cases); ++i) {
        const scn *s = cases[i].s;
        const uint32_t r = s->f->d[0].before + cases[i].rfi_offset; /* retired index of the first rfi */
        state whole;
        CHECK(whole_run(s, &whole) == 0 && expect_end(s, &whole) == 0);
        CHECK(around(s, &whole, r) == 0);
        CHECK(around(s, &whole, r + 1u) == 0);
    }
    return 0;
}

/* Every call ends after one instruction. */
static int int_split_one_instruction(void) {
    static const scn *list[] = {&S_TRACER, &S_EE_GATE, &S_REENTRY3, &S_RFI_CLEAR, &S_SPLIT_BOUNDARY};
    static uint32_t cuts[8192];
    for (size_t i = 0; i < COUNT(list); ++i) {
        const scn *s = list[i];
        state whole;
        CHECK(whole_run(s, &whole) == 0 && expect_end(s, &whole) == 0);
        CHECK(s->f->retired - 1u <= COUNT(cuts));
        for (uint32_t c = 1; c < s->f->retired; ++c) cuts[c - 1u] = c;
        CHECK(equals_whole(s, &whole, cuts, s->f->retired - 1u) == 0);
    }
    return 0;
}

static uint32_t rng_state = UINT32_C(0x9E3779B9);
static uint32_t rng(void) {
    rng_state ^= rng_state << 13; rng_state ^= rng_state >> 17; rng_state ^= rng_state << 5;
    return rng_state;
}

/* At least 64 seeded random partitions per scenario; density runs from nearly every instruction to a few cuts. */
static int int_split_random(void) {
    static const scn *list[] = {&S_TRACER, &S_EE_GATE, &S_REENTRY3, &S_RFI_CLEAR, &S_SPLIT_BOUNDARY};
    static const uint32_t density[] = {2u, 8u, 64u, 512u};
    static uint32_t cuts[8192];
    rng_state = UINT32_C(0x9E3779B9);
    for (size_t i = 0; i < COUNT(list); ++i) {
        const scn *s = list[i];
        state whole;
        CHECK(whole_run(s, &whole) == 0 && expect_end(s, &whole) == 0);
        for (unsigned round = 0; round < 64u; ++round) {
            size_t n = 0;
            const uint32_t d = density[round % COUNT(density)];
            for (uint32_t c = 1; c < s->f->retired; ++c) if (rng() % d == 0) cuts[n++] = c;
            CHECK(equals_whole(s, &whole, cuts, n) == 0);
        }
    }
    return 0;
}

/* Copy of the scenario's events with the first event (the line raise) moved `by` retired counts later. */
static void shifted(const scn *s, uint32_t by, lev *out) {
    for (size_t i = 0; i < s->nlines; ++i) out[i] = s->lines[i];
    out[0].at += by;
}

/* The deliberately wrong split: the line raise one instruction late. The harness must see a different outcome. */
static int wrong_split_outcome(const scn *s, state *whole, state *late) {
    lev moved[4];
    gc_machine *m = NULL;
    CHECK(s->nlines <= COUNT(moved));
    shifted(s, 1u, moved);
    CHECK(whole_run(s, whole) == 0);
    CHECK(run_part(s, moved, NULL, 0, s->f->retired, &m) == 0);
    int rc = capture(m, late);
    gc_destroy(m);
    return rc;
}

static int int_split_wrong_split(void) {
    state whole, late;
    CHECK(wrong_split_outcome(&S_TRACER, &whole, &late) == 0);
    CHECK(!same_state(&whole, &late));
    /* The tracer's SRR0 follows the raise: one instruction later is the next address. */
    CHECK(whole.snap[1] == S_TRACER.f->srr0 && late.snap[1] != S_TRACER.f->srr0);
    /* Across the VI boundary the two runs meet again at the end (the handler pairs line up), so the difference is
     * sought where the raise matters: at the call end just before the boundary-reaching instruction retires. */
    const scn *s = &S_SPLIT_BOUNDARY;
    lev moved[4];
    gc_machine *m = NULL, *n = NULL;
    shifted(s, 1u, moved);
    CHECK(run_part(s, s->lines, NULL, 0, VI_FIRST_BOUNDARY_RETIRED - 1u, &m) == 0 && capture(m, &whole) == 0);
    CHECK(run_part(s, moved, NULL, 0, VI_FIRST_BOUNDARY_RETIRED - 1u, &n) == 0 && capture(n, &late) == 0);
    gc_destroy(m); gc_destroy(n);
    CHECK(!same_state(&whole, &late) && ext_taken(&whole) != ext_taken(&late));
    return 0;
}

/* The unacknowledged line over many calls: each call retires exactly its budget, the ticks are three per retired
 * instruction whatever the entry count, and the entries and final state are the same for every partition. */
static int storm(const scn *s, const uint32_t *budgets, size_t nbudgets, uint32_t uniform, state *end) {
    gc_machine *m = NULL; state st;
    CHECK(build_scn(s, &m) && gc_test_int_set_line(m, 1) == 1);
    uint64_t total = 0;
    size_t call = 0;
    while (total < s->f->retired) {
        uint32_t b = uniform ? uniform : budgets[call++ % nbudgets];
        if (b > s->f->retired - total) b = (uint32_t)(s->f->retired - total);
        gc_progress pr;
        CHECK(gc_advance(m, b, &pr) == GC_OK && pr.stop == GC_BUDGET_EXHAUSTED && pr.retired == b);
        total += pr.retired;
        CHECK(capture(m, &st) == 0);
        CHECK(st.ticks == (uint64_t)K_TICKS * total + (uint64_t)ENTRY_TICKS * ext_taken(&st));
        CHECK(ext_taken(&st) == (total > s->f->d[0].before ? total - s->f->d[0].before : 0u));
    }
    CHECK(expect_end(s, &st) == 0);
    *end = st;
    gc_destroy(m);
    return 0;
}

static int int_split_storm_ticks(void) {
    const scn *s = &S_SPLIT_STORM;
    static const uint32_t uniform[] = {1u, 17u, 4096u};
    uint32_t budgets[64];
    state first, st;
    CHECK(s->f->retired > VI_FIRST_BOUNDARY_RETIRED); /* the storm crosses the first VI boundary */
    for (size_t i = 0; i < COUNT(uniform); ++i) {
        CHECK(storm(s, NULL, 0, uniform[i], &st) == 0);
        if (i) CHECK(same_state(&first, &st)); else first = st;
    }
    rng_state = UINT32_C(0x2545F491);
    for (unsigned round = 0; round < 16u; ++round) {
        for (size_t k = 0; k < COUNT(budgets); ++k) budgets[k] = 1u + rng() % GC_MAX_BUDGET;
        CHECK(storm(s, budgets, COUNT(budgets), 0, &st) == 0);
        CHECK(same_state(&first, &st));
    }
    return 0;
}

/* Compile-time facts are the _Static_assert lines above; here the same inequality is checked at run time against a
 * live machine: the largest call from tick 0 stops before the first boundary tick and the first boundary is reached
 * by the oracle's retired count. */
static int int_split_static_assertions(void) {
    gc_machine *m = NULL; state st;
    CHECK(build_scn(&S_SPLIT_BOUNDARY, &m));
    CHECK(advance_exact(m, GC_MAX_BUDGET) == 0 && capture(m, &st) == 0);
    CHECK(st.ticks == (uint64_t)K_TICKS * GC_MAX_BUDGET && st.ticks < VI_FIRST_BOUNDARY_TICKS);
    CHECK(advance_exact(m, VI_FIRST_BOUNDARY_RETIRED - GC_MAX_BUDGET) == 0 && capture(m, &st) == 0);
    CHECK(st.ticks == (uint64_t)K_TICKS * VI_FIRST_BOUNDARY_RETIRED && st.ticks >= VI_FIRST_BOUNDARY_TICKS);
    CHECK(st.ticks - K_TICKS < VI_FIRST_BOUNDARY_TICKS);
    gc_destroy(m);
    return 0;
}

/* Negative controls (enrolled in the canonical gate): each compares a measured value with a deliberately wrong
 * expectation, so the process must fail with exit status 42, exactly one marker line on stderr and empty stdout. */
static int wrong_result(void) {
    state st;
    active = "wrong_result";
    CHECK(whole_run(&S_TRACER, &st) == 0);
    ++checks;
    if (st.ticks != (uint64_t)S_TRACER.f->ticks + 1u) {
        fprintf(stderr, "EXPECTED_INT_SPLIT_WRONG_RESULT observed=%u expected=%u\n", (unsigned)st.ticks, (unsigned)(S_TRACER.f->ticks + 1u));
        return 42;
    }
    return 0;
}

/* The observed value comes from the shifted partition; the expectation is the oracle's entry count. */
static int wrong_split(void) {
    state whole, late;
    active = "wrong_split";
    CHECK(wrong_split_outcome(&S_TRACER, &whole, &late) == 0);
    ++checks;
    if (ext_taken(&late) != S_TRACER.f->ext) {
        fprintf(stderr, "EXPECTED_INT_SPLIT_WRONG_SPLIT observed=%u expected=%u\n", (unsigned)ext_taken(&late), (unsigned)S_TRACER.f->ext);
        return 42;
    }
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"int_split_cut_boundary", int_split_cut_boundary},
        {"int_split_cut_ee_enable", int_split_cut_ee_enable},
        {"int_split_cut_rfi", int_split_cut_rfi},
        {"int_split_one_instruction", int_split_one_instruction},
        {"int_split_random", int_split_random},
        {"int_split_wrong_split", int_split_wrong_split},
        {"int_split_storm_ticks", int_split_storm_ticks},
        {"int_split_static_assertions", int_split_static_assertions},
    };
    if (argc == 2 && strcmp(argv[1], "--wrong-result") == 0) return wrong_result();
    if (argc == 2 && strcmp(argv[1], "--wrong-split") == 0) return wrong_split();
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
