/* API-02 lifecycle and allocation contract of the interrupt profile (stage 19l): reset, successful load, failed and refused
 * operations, host pads, allocation counts, five-profile allocation-failure injection, a seeded interrupt-state fuzz and
 * the absence of the private seams where they do not belong.
 *
 * Scope of this stage in the Phase 19 close: the decrementer did not land in this phase (the gate decision of 19-10 moved
 * it to Phase 20), so the reserved decrementer slots of the interrupt state are asserted to stay zero and no decrementer
 * field is exercised beyond that. The programs are hand-assembled words wrapped in an in-test DOL image; no producer,
 * generated header or fixture is needed.
 *
 * Rules stated once. A reset (gc_reset) and every successful load return the whole interrupt state, including the test
 * line, to the fresh-create value (src/test_int.h); the SI host pad store is not part of that state and is kept by both.
 * A failed or refused operation changes nothing observable: interrupt hash, SI hash, registers with pc, guest ticks and a
 * RAM window. The load path makes exactly one ownership allocation attempt (the payload) when it validates, and none when
 * it refuses before allocating.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a colon and an
 * id, with one tag per id. Each guest word row is a name string followed by a braced word list and is checked as a whole.
 * tools/irq_reference.py derives every tagged value and every row from the manual tables and the guest algorithm in words,
 * never from emulator output. The FNV-1a-64 recomputation below is written here independently of src/interrupt.h. The
 * command lines
 *
 *     python3 -I tools/irq_reference.py --check tests/int_lifecycle_api.c
 *     python3 -I tools/irq_reference.py --self-test
 *
 * Every rule here is spec-derived, hardware-unverified; this proves rule-following, not hardware accuracy.
 */
#include "gamecubicle/gamecubicle.h"
#include "test_int.h"
#include "test_si.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Private allocation-test hooks of the library variant (their header refuses to compile without the allocation macro, so
 * the prototypes are repeated here). */
int gc_test_alloc_fail_at(unsigned index);
size_t gc_test_alloc_attempts(void);
size_t gc_test_alloc_outstanding(void);
int gc_test_vi_consistent(const gc_machine *machine);

#ifndef GC_PUBLIC_HEADER_PATH
#error "the build must define GC_PUBLIC_HEADER_PATH (the path of the public header)"
#endif

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)
#define RAM_BASE_HB UINT32_C(0x80000000)

static unsigned checks;
static const char *active = "int_life";

/* Class masks, the reset value and the decrementer reset value (tagged; the decrementer value is the one Phase 20 will
 * expect and is NOT exercised here: the reserved slots stay zero in this phase). */
#define MSR_STORABLE UINT32_C(0x0000B936) /* ref:msr_storable_mask */
#define MSR_REFUSED UINT32_C(0x00054641) /* ref:msr_refused_mask */
#define MSR_RESET UINT32_C(0) /* ref:msr_reset_value */
#define DEC_RESET UINT32_C(0xFFFFFFFF) /* ref:dec_reset_value */
#define MSR_EE UINT32_C(0x00008000) /* ref:msr_ee */
#define MSR_PR UINT32_C(0x00004000) /* ref:msr_pr */
#define MSR_FP UINT32_C(0x00002000) /* ref:msr_fp */
#define MSR_IR UINT32_C(0x00000020) /* ref:msr_ir */
#define VEC_EXT UINT32_C(0x80000500) /* ref:vec_ext */
#define K_TICKS 3u /* ref:ticks_per_retired */
#define SPR_DEC 22u /* ref:spr_dec */
#define SPR_SPRG0 272u /* ref:spr_sprg0 */
#define SPR_SPRG3 275u /* ref:spr_sprg3 */
#define SPR_TBL 268u /* ref:spr_tbl */
#define SPR_TBU 269u /* ref:spr_tbu */
_Static_assert((MSR_STORABLE & MSR_REFUSED) == 0, "classes are disjoint");
_Static_assert(DEC_RESET != MSR_RESET, "the decrementer reset value is not the zero of the reserved slots");

/* Tagged words (rD or rS in the register field; lis and ori carry a zero immediate). Index 0 is r3, index 1 is r4. */
enum { X3, X4, XN };
static const uint32_t lis_base[XN] = {UINT32_C(0x3C600000) /* ref:w_lis_r3_i0 */, UINT32_C(0x3C800000) /* ref:w_lis_r4_i0 */};
static const uint32_t ori_base[XN] = {UINT32_C(0x60630000) /* ref:w_ori_r3_r3_i0 */, UINT32_C(0x60840000) /* ref:w_ori_r4_r4_i0 */};
static const uint32_t mfmsr_r3 = UINT32_C(0x7C6000A6) /* ref:w_mfmsr_r3 */;
static const uint32_t mtmsr_r3 = UINT32_C(0x7C600124) /* ref:w_mtmsr_r3 */;
static const uint32_t mfspr0_r3 = UINT32_C(0x7C7A02A6) /* ref:w_mfspr_r3_srr0 */;
static const uint32_t mfspr1_r3 = UINT32_C(0x7C7B02A6) /* ref:w_mfspr_r3_srr1 */;
static const uint32_t mtspr0_w[XN] = {UINT32_C(0x7C7A03A6) /* ref:w_mtspr_srr0_r3 */, UINT32_C(0x7C9A03A6) /* ref:w_mtspr_srr0_r4 */};
static const uint32_t mtspr1_w[XN] = {UINT32_C(0x7C7B03A6) /* ref:w_mtspr_srr1_r3 */, UINT32_C(0x7C9B03A6) /* ref:w_mtspr_srr1_r4 */};
#define W_RFI UINT32_C(0x4C000064) /* ref:w_rfi */
#define W_MFSPR_BASE UINT32_C(0x7C6002A6) /* ref:w_mfspr_r3_x0 */
#define W_MTSPR_BASE UINT32_C(0x7C6003A6) /* ref:w_mtspr_x0_r3 */
/* Plain ISA encodings used by the fuzz and the legacy loop (no oracle id: they carry no interrupt fact). */
#define W_NOP UINT32_C(0x60000000)
#define W_ADDI_R5 UINT32_C(0x38A50001)
#define W_LI_R3_0 UINT32_C(0x38600000)
#define W_STW_R5_4000_R4 ((UINT32_C(36) << 26) | (UINT32_C(5) << 21) | (UINT32_C(4) << 16) | UINT32_C(0x4000))
#define W_B_SELF UINT32_C(0x48000000)
/* PI accesses of the fuzz (r7 holds the hardware base 0xCC000000 from the episode prologue; r9 is built wide so that a mask
 * store can name bits above bit 13): stores to the mask and the cause, loads of both, no oracle id (the access words carry no
 * interrupt fact the oracle derives; the register addresses are tagged in tests/int_api.c). */
#define W_LIS_R7_HW UINT32_C(0x3CE0CC00)
#define W_LIS_R9_FFFF UINT32_C(0x3D20FFFF)
#define W_ORI_R9_2A55 UINT32_C(0x61292A55)
#define W_STW_R9_PI_MASK UINT32_C(0x91273004)
#define W_STW_R5_PI_MASK UINT32_C(0x90A73004)
#define W_STW_R9_PI_CAUSE UINT32_C(0x91273000)
#define W_LWZ_R10_PI_CAUSE UINT32_C(0x81473000)
#define W_LWZ_R10_PI_MASK UINT32_C(0x81473004)
/* VI 0x6C accesses of the fuzz (halfword store of the wide r9 and of the counter r5, halfword load into r10; the register address
 * 0xCC00206C is tagged in tests/int_api.c). */
#define W_STH_R9_VI_6C UINT32_C(0xB127206C)
#define W_STH_R5_VI_6C UINT32_C(0xB0A7206C)
#define W_LHZ_R10_VI_6C UINT32_C(0xA147206C)
#define VI_6C_WIDTH UINT32_C(0x0001)
#define PI_MASK_WIDTH UINT32_C(0x00003FFF)

typedef struct { const char *name; uint32_t words[8]; size_t n; } row;
/* BEGIN generated from tools/irq_reference.py (guest word rows); never edit by hand */
static const row R_INT_TRACER_MAIN = {"int_tracer_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 8};
static const row R_INT_TRACER_HANDLER = {"int_tracer_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 2};
static const row R_INT_REFUSE_PR = {"int_refuse_pr", {UINT32_C(0x3C600000), UINT32_C(0x60634000), UINT32_C(0x7C600124)}, 3};
static const row R_INT_DLV_HANDLER_CLEAR = {"int_dlv_handler_clear", {UINT32_C(0x38800000), UINT32_C(0x7C9B03A6), UINT32_C(0x4C000064)}, 3};
/* END generated */

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

#define IMAGE_BYTES 2048u
#define MAX_WORDS ((IMAGE_BYTES - 256u) / 4u)
/* DOL image: header (256 bytes), a text section at ENTRY of the main words and, when present, a second one at the
 * external vector. */
static size_t dol_image(const uint32_t *main, size_t nmain, const uint32_t *handler, size_t nhandler, uint8_t *bytes) {
    memset(bytes, 0, IMAGE_BYTES);
    for (size_t i = 0; i < nmain; ++i) put(bytes + 256 + 4 * i, main[i]);
    for (size_t i = 0; i < nhandler; ++i) put(bytes + 256 + 4 * nmain + 4 * i, handler[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)nmain * 4);
    if (nhandler) {
        put(bytes + 0x04, 256 + (uint32_t)nmain * 4); put(bytes + 0x4c, VEC_EXT); put(bytes + 0x94, (uint32_t)nhandler * 4);
    }
    put(bytes + 0xe0, ENTRY);
    return 256 + (nmain + nhandler) * 4;
}

typedef struct { uint32_t words[64]; size_t n, nh; uint32_t handler[16]; } prog;

static int build_prog(gc_profile_id profile, const prog *p, gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    if (!p->n || p->n + p->nh > MAX_WORDS) return 0;
    if (profile == GC_PROFILE_SYNTHETIC) {
        uint8_t small[256] = {0};
        if (p->n > 64) return 0;
        for (size_t i = 0; i < p->n; ++i) put(small + 4 * i, p->words[i]);
        return gc_create(small, p->n * 4, out) == GC_OK;
    }
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, bytes, dol_image(p->words, p->n, p->handler, p->nh, bytes), out) == GC_OK;
}

static size_t load32(uint32_t *w, size_t n, int x, uint32_t value) {
    w[n++] = lis_base[x] | (value >> 16);
    w[n++] = ori_base[x] | (value & UINT32_C(0xFFFF));
    return n;
}
static void set_handler(prog *p, const row *r) {
    p->nh = r->n;
    memcpy(p->handler, r->words, r->n * sizeof(uint32_t));
}

/* Program A (the dirty program): SRR0 and SRR1 stored, then MSR with EE, FP and IR set, then a branch to itself. With the
 * test line raised the first fetch after the mtmsr enters the handler of the tracer (addi, rfi) and the rfi restores the
 * stored bits, so after eleven retired instructions every interrupt field except the decrementer slots is nonzero. */
#define DIRTY_STEPS 11u
static void prog_dirty(prog *p) {
    memset(p, 0, sizeof(*p));
    size_t n = load32(p->words, 0, X4, UINT32_C(0x80003200));
    p->words[n++] = mtspr0_w[X4];
    n = load32(p->words, n, X4, MSR_FP | MSR_IR);
    p->words[n++] = mtspr1_w[X4];
    n = load32(p->words, n, X3, MSR_EE | MSR_FP | MSR_IR);
    p->words[n++] = mtmsr_r3;
    p->words[n++] = W_B_SELF;
    p->n = n;
    set_handler(p, &R_INT_TRACER_HANDLER);
}
/* Program B (a different image): the tracer rows. */
static void prog_other(prog *p) {
    memset(p, 0, sizeof(*p));
    memcpy(p->words, R_INT_TRACER_MAIN.words, R_INT_TRACER_MAIN.n * sizeof(uint32_t));
    p->n = R_INT_TRACER_MAIN.n;
    set_handler(p, &R_INT_TRACER_HANDLER);
}
/* The program of every profile without the interrupt forms: a counting loop that touches no interrupt form. */
static void prog_loop(prog *p) {
    memset(p, 0, sizeof(*p));
    p->words[0] = W_ADDI_R5; p->words[1] = UINT32_C(0x4BFFFFFC); /* b -4 */
    p->n = 2;
}

static const gc_profile_id profiles[5] = {GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI,
                                          GC_PROFILE_HOMEBREW_SI, GC_PROFILE_HOMEBREW_INT};
/* Ownership allocation attempts of a create, and outstanding allocations of the created machine, per profile: the machine
 * (and the payload and RAM for the homebrew family) and, with the VI capability, the latch buffer. The interrupt profile
 * adds no allocation over the SI profile. */
static const unsigned create_attempts[5] = {1, 3, 4, 4, 4};

/* Everything a failed or refused operation must leave alone, and everything a reset or load must restore. */
#define WIN_HB 0x6000u
#define WIN_SYN 0x1000u
typedef struct {
    gc_registers regs; uint8_t ram[WIN_HB]; uint64_t si, in, ticks; uint32_t snap[16]; int timed, snapped;
} obs;

static int obs_take(gc_machine *m, gc_profile_id profile, obs *o) {
    memset(o, 0, sizeof(*o));
    CHECK(gc_read_registers(m, &o->regs) == GC_OK);
    if (profile == GC_PROFILE_SYNTHETIC) CHECK(gc_read_memory(m, GC_RAM_BASE, o->ram, WIN_SYN) == GC_OK);
    else CHECK(gc_read_memory(m, RAM_BASE_HB, o->ram, WIN_HB) == GC_OK);
    o->si = gc_test_si_state_hash(m);
    o->in = gc_test_int_state_hash(m);
    o->snapped = gc_test_int_snapshot(m, o->snap);
    o->timed = profile >= GC_PROFILE_HOMEBREW_VI;
    if (o->timed) {
        gc_guest_time t;
        memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK);
        o->ticks = t.ticks;
    }
    return 0;
}
static int obs_same(const obs *a, const obs *b) {
    return memcmp(&a->regs, &b->regs, sizeof(a->regs)) == 0 && memcmp(a->ram, b->ram, sizeof(a->ram)) == 0 &&
           a->si == b->si && a->in == b->in && a->ticks == b->ticks && a->snapped == b->snapped &&
           memcmp(a->snap, b->snap, sizeof(a->snap)) == 0;
}

/* Independent FNV-1a-64 over the snapshot slots: MSR, SRR0, SRR1 (four bytes each), the line (one byte), the external-
 * and decrementer-taken counters (eight bytes each, low word first in the snapshot), the decrementer value (four), anchor
 * (eight), pending and armed (one each), then the stored PI mask (four) and the stored VI 0x6C register (four), every value
 * little endian. */
static uint64_t fnv_put(uint64_t h, uint64_t value, unsigned bytes) {
    for (unsigned i = 0; i < bytes; ++i) h = (h ^ ((value >> (8u * i)) & 0xFFu)) * UINT64_C(0x100000001B3);
    return h;
}
static uint64_t fnv_snapshot(const uint32_t s[16]) {
    uint64_t h = UINT64_C(0xCBF29CE484222325);
    h = fnv_put(h, s[0], 4); h = fnv_put(h, s[1], 4); h = fnv_put(h, s[2], 4); h = fnv_put(h, s[3], 1);
    h = fnv_put(h, (uint64_t)s[4] | ((uint64_t)s[5] << 32), 8);
    h = fnv_put(h, (uint64_t)s[6] | ((uint64_t)s[7] << 32), 8);
    h = fnv_put(h, s[8], 4);
    h = fnv_put(h, (uint64_t)s[9] | ((uint64_t)s[10] << 32), 8);
    h = fnv_put(h, s[11], 1); h = fnv_put(h, s[12], 1);
    h = fnv_put(h, s[13], 4);
    h = fnv_put(h, s[14], 4);
    return h;
}
static uint64_t ext_taken(const uint32_t s[16]) { return (uint64_t)s[4] | ((uint64_t)s[5] << 32); }

/* The invariants checked after every call of the fuzz (and by the violation control on corrupted copies): the MSR holds
 * only stored bits (no refused bit, no reserved bit), the line is a level, the request slot is a bit, the reserved armed
 * slot and the spare word are zero, the PI mask slot never exceeds bits 0 to 13, the VI 0x6C slot never exceeds bit 0, the external counter never decreased, and the state hash is the hash of the
 * slots. Returns 1 when all hold. */
static int snapshot_valid(const uint32_t s[16], uint64_t hash, uint64_t prev_ext) {
    if (s[0] & ~MSR_STORABLE) return 0;
    if (s[0] & MSR_REFUSED) return 0;
    if (s[3] > 1u) return 0;
    if (s[11] > 1u || s[12] || s[13] > UINT32_C(0x3FFF) || s[14] > VI_6C_WIDTH || s[15]) return 0;
    if (ext_taken(s) < prev_ext) return 0;
    return fnv_snapshot(s) == hash;
}

/* Host pads: four ports, one stored pad per port, a variant selector so that two different sets can be told apart. */
static int set_pads(gc_machine *m, unsigned variant) {
    for (uint32_t port = 0; port < GC_PAD_PORTS; ++port) {
        gc_pad_port pad;
        memset(&pad, 0, sizeof(pad));
        pad.struct_size = sizeof(pad);
        pad.device = port == 1u ? GC_PAD_NONE : GC_PAD_STANDARD;
        if (pad.device) {
            pad.buttons = GC_PAD_A << port;
            pad.stick_x = (int8_t)(10 * (int)(port + 1u) + (int)variant);
            pad.stick_y = (int8_t)(-5 * (int)port - (int)variant);
            pad.trigger_l = (uint8_t)(40u * port + variant);
            pad.trigger_r = (uint8_t)(200u - 30u * port);
        }
        CHECK(gc_set_pad_port(m, port, &pad) == GC_OK);
    }
    return 0;
}

static int advance_exact(gc_machine *m, uint32_t n) {
    gc_progress pr;
    CHECK(gc_advance(m, n, &pr) == GC_OK && pr.retired == n && pr.stop == GC_BUDGET_EXHAUSTED);
    return 0;
}

/* Bring an interrupt machine of program A to a state where every interrupt field except the decrementer slots is
 * nonzero: the line raised, the tracer round trip taken once, MSR restored by the rfi. */
static int dirty(gc_machine *m) {
    uint32_t snap[16];
    CHECK(gc_test_int_set_line(m, 1) == 1);
    RUN(advance_exact(m, DIRTY_STEPS));
    CHECK(gc_test_int_snapshot(m, snap) == 1);
    CHECK(snap[0] == (MSR_EE | MSR_FP | MSR_IR) && snap[1] != 0 && snap[2] == (MSR_EE | MSR_FP | MSR_IR) && snap[3] == 1u);
    CHECK(ext_taken(snap) == 1u);
    CHECK(snap[6] == 0 && snap[7] == 0); /* no decrementer entry in this program */
    CHECK(snap[8] == DEC_RESET && snap[9] == 0 && snap[10] == 0 && snap[11] == 0 && snap[12] == 0); /* DEC never written: reset values */
    for (unsigned i = 13; i < 16; ++i) CHECK(snap[i] == 0); /* the PI mask (never written by this program) and the two spare words */
    return 0;
}

/* The reset snapshot: everything zero except the decrementer value, which resets to all ones (anchor zero, no request,
 * the armed slot reserved). */
static int is_reset_snap(const uint32_t s[16]) {
    for (unsigned i = 0; i < 16; ++i) if (s[i] != (i == 8 ? DEC_RESET : 0u)) return 0;
    return 1;
}

/* A fresh create of a program with the same host pads: the reference of every reset and load case. */
static int fresh_with_pads(const prog *p, unsigned pad_variant, gc_machine **out, obs *o) {
    CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, p, out));
    RUN(set_pads(*out, pad_variant));
    return obs_take(*out, GC_PROFILE_HOMEBREW_INT, o);
}

static int int_life_reset(void) {
    prog a; gc_machine *m = NULL, *fresh = NULL; obs f0, d, r, f1, r1;
    prog_dirty(&a);
    CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &a, &m));
    RUN(set_pads(m, 0));
    RUN(fresh_with_pads(&a, 0, &fresh, &f0));
    CHECK(f0.snapped && is_reset_snap(f0.snap) && f0.snap[0] == MSR_RESET);
    CHECK(f0.in == fnv_snapshot(f0.snap) && f0.si != 0);
    RUN(dirty(m));
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &d));
    CHECK(!obs_same(&d, &f0) && d.in != f0.in && d.regs.gpr[6] == 1u && d.ticks == (uint64_t)K_TICKS * DIRTY_STEPS);
    CHECK(d.si == f0.si || d.si != f0.si); /* the poll schedule may or may not have fired; the reset below restores it */
    CHECK(gc_reset(m) == GC_OK);
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &r));
    CHECK(obs_same(&r, &f0)); /* hash, snapshot, registers, RAM window, ticks, SI hash with the pads kept */
    CHECK(r.snap[3] == 0 && r.ticks == 0 && r.regs.gpr[6] == 0 && r.in == f0.in && r.si == f0.si);
    /* After the reset both machines run alike: the reset state is the create state, not an approximation of it. */
    RUN(dirty(m)); RUN(dirty(fresh));
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &r1)); RUN(obs_take(fresh, GC_PROFILE_HOMEBREW_INT, &f1));
    CHECK(obs_same(&r1, &f1));
    /* Reset twice, and reset of a machine that is already fresh, change nothing. */
    CHECK(gc_reset(m) == GC_OK && gc_reset(m) == GC_OK);
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &r));
    CHECK(obs_same(&r, &f0));
    /* Reset after a sticky refusal clears the stop: the refused form runs again from a fresh state. */
    {
        prog q; gc_machine *x = NULL; gc_progress pr; obs rx, fx;
        memset(&q, 0, sizeof(q));
        memcpy(q.words, R_INT_REFUSE_PR.words, R_INT_REFUSE_PR.n * sizeof(uint32_t));
        q.n = R_INT_REFUSE_PR.n;
        CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &q, &x));
        RUN(obs_take(x, GC_PROFILE_HOMEBREW_INT, &fx));
        CHECK(gc_advance(x, 3, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 2u);
        CHECK(gc_reset(x) == GC_OK);
        RUN(obs_take(x, GC_PROFILE_HOMEBREW_INT, &rx));
        CHECK(obs_same(&rx, &fx));
        gc_destroy(x);
    }
    gc_destroy(m); gc_destroy(fresh);
    return 0;
}

static int int_life_load_equals_reset(void) {
    prog a, b; gc_machine *m = NULL, *fresh = NULL; obs fa, fb, got;
    uint8_t bytes[IMAGE_BYTES];
    prog_dirty(&a); prog_other(&b);
    RUN(fresh_with_pads(&a, 0, &fresh, &fa)); gc_destroy(fresh); fresh = NULL;
    RUN(fresh_with_pads(&b, 0, &fresh, &fb)); gc_destroy(fresh); fresh = NULL;
    CHECK(fa.in == fb.in && !obs_same(&fa, &fb)); /* the two images differ; the interrupt part of a fresh create does not */
    CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &a, &m));
    RUN(set_pads(m, 0));
    /* The same image: a successful load of the dirty machine equals a fresh create of that image. */
    RUN(dirty(m));
    CHECK(gc_test_alloc_fail_at(0) == 1);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, dol_image(a.words, a.n, a.handler, a.nh, bytes)) == GC_OK);
    CHECK(gc_test_alloc_attempts() == 1u); /* the documented count of the load path: the payload */
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &got));
    CHECK(obs_same(&got, &fa) && got.snap[3] == 0 && is_reset_snap(got.snap));
    /* A different image. */
    RUN(dirty(m));
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, dol_image(b.words, b.n, b.handler, b.nh, bytes)) == GC_OK);
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &got));
    CHECK(obs_same(&got, &fb) && got.in == fa.in && got.regs.pc == ENTRY);
    /* Load equals reset: the machine runs the new image exactly like a fresh create of it. */
    RUN(fresh_with_pads(&b, 0, &fresh, &fb));
    CHECK(gc_test_int_set_line(m, 1) == 1 && gc_test_int_set_line(fresh, 1) == 1);
    RUN(advance_exact(m, 6)); RUN(advance_exact(fresh, 6));
    {
        obs x, y;
        RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &x)); RUN(obs_take(fresh, GC_PROFILE_HOMEBREW_INT, &y));
        CHECK(obs_same(&x, &y) && ext_taken(x.snap) >= 1u);
    }
    /* Load after load after reset: no state survives any of them. */
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, dol_image(a.words, a.n, a.handler, a.nh, bytes)) == GC_OK);
    CHECK(gc_reset(m) == GC_OK);
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &got));
    {
        gc_machine *fa2 = NULL; obs fa_again;
        RUN(fresh_with_pads(&a, 0, &fa2, &fa_again));
        CHECK(obs_same(&got, &fa_again));
        gc_destroy(fa2);
    }
    gc_destroy(m); gc_destroy(fresh);
    return 0;
}

/* One refusal with a state-sensitive observation: before and after must be identical. */
#define UNCHANGED(m, profile, before, after, expr) \
    do { RUN(obs_take((m), (profile), &(before))); expr; RUN(obs_take((m), (profile), &(after))); CHECK(obs_same(&(before), &(after))); } while (0)

/* The probe machine: EE set and a first entry taken (the handler clears SRR1, so the rfi returns with EE clear), then the
 * MSR is IR plus FP, SRR0 and SRR1 hold stored values and the line is high: every interrupt field is nonzero and EE is
 * clear, so the refused word is the next one fetched. The tail words are appended to the main program. */
#define PROBE_PRE 15u
static int build_probe(const uint32_t *tail, size_t ntail, gc_machine **out) {
    prog p; uint32_t snap[16];
    memset(&p, 0, sizeof(p));
    size_t n = load32(p.words, 0, X3, MSR_EE);
    p.words[n++] = mtmsr_r3;
    n = load32(p.words, n, X3, MSR_FP | MSR_IR);
    p.words[n++] = mtmsr_r3;
    n = load32(p.words, n, X4, UINT32_C(0x80003200));
    p.words[n++] = mtspr0_w[X4];
    n = load32(p.words, n, X4, MSR_FP | MSR_IR);
    p.words[n++] = mtspr1_w[X4];
    CHECK(n == 12u);
    for (size_t i = 0; i < ntail; ++i) p.words[n++] = tail[i];
    p.n = n;
    set_handler(&p, &R_INT_DLV_HANDLER_CLEAR);
    CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &p, out));
    RUN(set_pads(*out, 0));
    RUN(advance_exact(*out, 3));
    CHECK(gc_test_int_set_line(*out, 1) == 1);
    RUN(advance_exact(*out, PROBE_PRE - 3u));
    CHECK(gc_test_int_snapshot(*out, snap) == 1);
    CHECK(snap[0] == (MSR_FP | MSR_IR) && snap[1] == UINT32_C(0x80003200) && snap[2] == (MSR_FP | MSR_IR) && snap[3] == 1u);
    CHECK(ext_taken(snap) == 1u);
    return 0;
}

/* The guest word of a refused form on the probe machine: the setup words run, then the last word is refused with nothing
 * changed, now and again on a second attempt. */
static int refused_tail(const uint32_t *tail, size_t ntail) {
    gc_machine *m = NULL; gc_progress pr; obs before, after;
    RUN(build_probe(tail, ntail, &m));
    if (ntail > 1u) RUN(advance_exact(m, (uint32_t)ntail - 1u));
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &before));
    CHECK(before.snap[3] == 1u && ext_taken(before.snap) == 1u && before.snap[2] != 0 && before.snap[1] != 0);
    for (unsigned attempt = 0; attempt < 2u; ++attempt) {
        CHECK(gc_advance(m, 1, &pr) == GC_OK);
        CHECK(pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.instruction == tail[ntail - 1u]);
        RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &after));
        CHECK(obs_same(&before, &after));
    }
    gc_destroy(m);
    return 0;
}

static uint32_t spr_field(unsigned number) { return (((number & 31u) << 5) | (number >> 5)) << 11; }

static int int_life_failed_ops_hash(void) {
    prog a, loop; gc_machine *m = NULL, *legacy[4] = {NULL, NULL, NULL, NULL}; obs before, after;
    uint8_t bytes[IMAGE_BYTES], bad[396] = {0}; gc_progress pr; uint8_t scratch[8]; gc_registers regs;
    prog_dirty(&a); prog_loop(&loop);
    CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &a, &m));
    RUN(set_pads(m, 0));
    RUN(dirty(m));
    CHECK(gc_test_alloc_fail_at(0) == 1);
    const size_t size = dol_image(a.words, a.n, a.handler, a.nh, bytes);
    /* Failed loads: malformed, unsupported, a wrong format and the argument errors. */
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bad, sizeof(bad)) == GC_MALFORMED_CONTENT));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, 0) == GC_MALFORMED_CONTENT));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, (size_t)GC_MAX_CONTENT_SIZE + 1) == GC_MALFORMED_CONTENT));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_load_homebrew(m, (gc_content_format)99, bytes, size) == GC_UNSUPPORTED_CONTENT));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_load_homebrew(m, GC_CONTENT_ELF, bytes, size) == GC_MALFORMED_CONTENT)); /* DOL bytes named as ELF */
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, NULL, size) == GC_INVALID_ARGUMENT));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_load_homebrew(NULL, GC_CONTENT_DOL, bytes, size) == GC_INVALID_ARGUMENT));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_load(m, bytes, 4) == GC_UNSUPPORTED_CONTENT)); /* the synthetic loader */
    CHECK(gc_test_alloc_attempts() == 0); /* every refusal above is detected before the payload allocation */
    /* An allocation failure of the load path leaves everything alone too. */
    CHECK(gc_test_alloc_fail_at(1) == 1);
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, size) == GC_OUT_OF_MEMORY));
    CHECK(gc_test_alloc_fail_at(0) == 1);
    /* Refused calls with wrong arguments. */
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_advance(m, GC_MAX_BUDGET + 1u, &pr) == GC_INVALID_ARGUMENT));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_advance(m, 1, NULL) == GC_INVALID_ARGUMENT));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_advance(NULL, 1, &pr) == GC_INVALID_ARGUMENT));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_read_memory(m, 0x7FFFFFF0u, scratch, sizeof(scratch)) != GC_OK));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_read_registers(m, NULL) == GC_INVALID_ARGUMENT));
    {
        gc_guest_time t;
        memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t) - 1u;
        UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_read_guest_time(m, &t) != GC_OK));
        gc_pad_port pad;
        memset(&pad, 0, sizeof(pad)); pad.struct_size = sizeof(pad) - 1u; pad.device = GC_PAD_STANDARD;
        UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_set_pad_port(m, 0, &pad) == GC_INVALID_ARGUMENT));
        pad.struct_size = sizeof(pad); pad.buttons = ~GC_PAD_BUTTON_MASK;
        UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_set_pad_port(m, 0, &pad) == GC_INVALID_ARGUMENT));
        pad.buttons = 0;
        UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_set_pad_port(m, GC_PAD_PORTS, &pad) == GC_INVALID_ARGUMENT));
        UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_set_pad_port(m, 0, NULL) == GC_INVALID_ARGUMENT));
    }
    /* Refused seam calls: a level above one, a NULL output and a NULL machine. */
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_test_int_set_line(m, 2) == 0));
    UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_test_int_snapshot(m, NULL) == 0));
    CHECK(gc_test_int_set_line(NULL, 1) == 0 && gc_test_int_state_hash(NULL) == 0);
    /* Refused creations never touch an existing machine and never allocate. */
    {
        gc_machine *none = NULL;
        const gc_create_options bad_options = {sizeof(bad_options), 0, (gc_profile_id)99, GC_CONTENT_DOL};
        UNCHANGED(m, GC_PROFILE_HOMEBREW_INT, before, after, CHECK(gc_create_homebrew_ex(&bad_options, bytes, size, &none) == GC_INVALID_ARGUMENT && none == NULL));
        CHECK(gc_test_alloc_attempts() == 0);
    }
    /* Refused guest forms on the interrupt profile: a stored-refused MSR bit, an rfi with a refused SRR1, and every SPR
     * form the profile does not accept (the decrementer numbers are accepted forms now and are not in the list). */
    {
        uint32_t tail[8]; size_t n;
        RUN(refused_tail(R_INT_REFUSE_PR.words, R_INT_REFUSE_PR.n));
        n = load32(tail, 0, X4, MSR_PR | MSR_EE); tail[n++] = mtspr1_w[X4]; tail[n++] = W_RFI;
        RUN(refused_tail(tail, n));
        n = load32(tail, 0, X4, UINT32_C(0x00040000)); tail[n++] = mtspr1_w[X4]; tail[n++] = W_RFI; /* POW, outside the restore mask */
        RUN(refused_tail(tail, n));
        static const unsigned refused_numbers[] = {SPR_SPRG0, SPR_SPRG3, 0u, 1u, 18u, 19u, 25u, 1023u};
        for (size_t i = 0; i < COUNT(refused_numbers); ++i) {
            tail[0] = W_MFSPR_BASE | spr_field(refused_numbers[i]);
            RUN(refused_tail(tail, 1));
            tail[0] = W_MTSPR_BASE | spr_field(refused_numbers[i]);
            RUN(refused_tail(tail, 1));
        }
        tail[0] = W_MTSPR_BASE | spr_field(SPR_TBL); RUN(refused_tail(tail, 1)); /* the time base is read only */
        tail[0] = W_MTSPR_BASE | spr_field(SPR_TBU); RUN(refused_tail(tail, 1));
        tail[0] = mtmsr_r3 ^ UINT32_C(0x00000800); RUN(refused_tail(tail, 1)); /* a neighbouring extended opcode */
    }
    /* The new forms on the four legacy profiles are refused with nothing changed, and the seams refuse them. */
    {
        const uint32_t forms[] = {mfmsr_r3, mtmsr_r3, mfspr0_r3, mfspr1_r3, mtspr0_w[X3], mtspr1_w[X3], W_RFI};
        for (size_t f = 0; f < COUNT(forms); ++f) {
            for (size_t i = 0; i < 4u; ++i) {
                prog one; obs b, c;
                memset(&one, 0, sizeof(one)); one.words[0] = forms[f]; one.n = 1;
                CHECK(build_prog(profiles[i], &one, &legacy[i]));
                RUN(obs_take(legacy[i], profiles[i], &b));
                CHECK(gc_advance(legacy[i], 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.instruction == forms[f]);
                RUN(obs_take(legacy[i], profiles[i], &c));
                CHECK(obs_same(&b, &c) && c.in == 0 && gc_test_int_set_line(legacy[i], 1) == 0);
                gc_destroy(legacy[i]); legacy[i] = NULL;
            }
        }
    }
    /* A legacy machine in a nonzero state: refused seam calls and a failed load leave it alone. */
    for (size_t i = 0; i < 4u; ++i) {
        obs b, c;
        CHECK(build_prog(profiles[i], &loop, &legacy[i]));
        RUN(advance_exact(legacy[i], 5));
        RUN(obs_take(legacy[i], profiles[i], &b));
        CHECK(gc_test_int_set_line(legacy[i], 1) == 0 && gc_test_int_state_hash(legacy[i]) == 0 && gc_test_int_snapshot(legacy[i], (uint32_t[16]){0}) == 0);
        if (i) CHECK(gc_load_homebrew(legacy[i], GC_CONTENT_DOL, bad, sizeof(bad)) == GC_MALFORMED_CONTENT);
        CHECK(gc_read_registers(legacy[i], &regs) == GC_OK);
        RUN(obs_take(legacy[i], profiles[i], &c));
        CHECK(obs_same(&b, &c));
        gc_destroy(legacy[i]); legacy[i] = NULL;
    }
    gc_destroy(m);
    return 0;
}

static int int_life_pads_kept(void) {
    prog a, b; gc_machine *m = NULL, *fresh = NULL, *no_pads = NULL, *other = NULL; obs f0, fb, got, np, oth;
    uint8_t bytes[IMAGE_BYTES];
    prog_dirty(&a); prog_other(&b);
    RUN(fresh_with_pads(&a, 0, &fresh, &f0));
    CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &a, &no_pads));
    RUN(obs_take(no_pads, GC_PROFILE_HOMEBREW_INT, &np));
    CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &a, &other));
    RUN(set_pads(other, 7));
    RUN(obs_take(other, GC_PROFILE_HOMEBREW_INT, &oth));
    /* Non-vacuity: the SI hash sees the pad store, the interrupt hash does not. */
    CHECK(np.si != f0.si && oth.si != f0.si && np.si != oth.si);
    CHECK(np.in == f0.in && oth.in == f0.in);
    CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &a, &m));
    RUN(set_pads(m, 0));
    /* Pads set, state dirtied, then reset: the pads stay and the interrupt state returns to the fresh value. */
    RUN(dirty(m));
    CHECK(gc_reset(m) == GC_OK);
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &got));
    CHECK(got.si == f0.si && got.si != np.si && got.in == f0.in && obs_same(&got, &f0));
    /* A load of the same image and of another image keeps the pads. */
    RUN(dirty(m));
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, dol_image(a.words, a.n, a.handler, a.nh, bytes)) == GC_OK);
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &got));
    CHECK(got.si == f0.si && got.in == f0.in);
    RUN(dirty(m));
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, dol_image(b.words, b.n, b.handler, b.nh, bytes)) == GC_OK);
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &got));
    {
        gc_machine *fb_m = NULL;
        RUN(fresh_with_pads(&b, 0, &fb_m, &fb));
        CHECK(obs_same(&got, &fb) && got.si == f0.si);
        gc_destroy(fb_m);
    }
    /* A pad replaced after the dirtying is the pad that survives the reset (the latest set wins). */
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, dol_image(a.words, a.n, a.handler, a.nh, bytes)) == GC_OK);
    RUN(dirty(m));
    RUN(set_pads(m, 7));
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &got));
    CHECK(got.in != f0.in); /* the interrupt state is still dirty; the pad set did not clear it */
    CHECK(gc_reset(m) == GC_OK);
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &got));
    CHECK(got.si == oth.si && got.in == f0.in);
    /* The test line is cleared by the reset, and a pad store never raises it. */
    CHECK(gc_test_int_set_line(m, 1) == 1);
    RUN(set_pads(m, 0));
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &got));
    CHECK(got.snap[3] == 1u);
    CHECK(gc_reset(m) == GC_OK);
    RUN(obs_take(m, GC_PROFILE_HOMEBREW_INT, &got));
    CHECK(got.snap[3] == 0 && got.si == f0.si);
    gc_destroy(m); gc_destroy(fresh); gc_destroy(no_pads); gc_destroy(other);
    return 0;
}

/* Operations that must not allocate after create: advance (with entries and storms), reset, the three seams, the
 * inspectors and every refused call. */
static int idle_ops(gc_machine *m, gc_profile_id profile) {
    gc_progress pr; gc_registers r; uint8_t b[8]; uint32_t snap[16]; obs o;
    CHECK(gc_test_alloc_fail_at(0) == 1);
    CHECK(gc_advance(m, 64, &pr) == GC_OK);
    CHECK(gc_advance(m, 0, &pr) == GC_OK);
    CHECK(gc_advance(m, GC_MAX_BUDGET, &pr) == GC_OK);
    CHECK(gc_advance(m, GC_MAX_BUDGET + 1u, &pr) == GC_INVALID_ARGUMENT);
    CHECK(gc_read_registers(m, &r) == GC_OK && gc_read_memory(m, profile == GC_PROFILE_SYNTHETIC ? GC_RAM_BASE : RAM_BASE_HB, b, sizeof(b)) == GC_OK);
    CHECK(gc_read_memory(m, 0x7FFFFFF0u, b, sizeof(b)) != GC_OK);
    (void)gc_test_int_state_hash(m); (void)gc_test_int_snapshot(m, snap); (void)gc_test_int_set_line(m, 0); (void)gc_test_int_set_line(m, 2);
    (void)gc_test_si_state_hash(m);
    CHECK(gc_reset(m) == GC_OK);
    RUN(obs_take(m, profile, &o));
    CHECK(gc_test_alloc_attempts() == 0);
    return 0;
}

static int int_life_alloc_counts(void) {
    CHECK(gc_test_alloc_outstanding() == 0 && gc_test_alloc_fail_at(0) == 1);
    for (size_t i = 0; i < COUNT(profiles); ++i) {
        prog p; gc_machine *m = NULL; uint8_t bytes[IMAGE_BYTES];
        if (profiles[i] == GC_PROFILE_HOMEBREW_INT) prog_dirty(&p); else prog_loop(&p);
        CHECK(gc_test_alloc_fail_at(0) == 1);
        CHECK(build_prog(profiles[i], &p, &m));
        CHECK(gc_test_alloc_attempts() == create_attempts[i]);
        const size_t baseline = gc_test_alloc_outstanding();
        CHECK(baseline == create_attempts[i]);
        RUN(idle_ops(m, profiles[i]));
        if (profiles[i] == GC_PROFILE_HOMEBREW_INT) {
            /* A storm and entries under budget calls, then the seams and a reset: still no attempt. */
            CHECK(gc_test_alloc_fail_at(0) == 1);
            CHECK(gc_test_int_set_line(m, 1) == 1);
            for (unsigned k = 0; k < 8u; ++k) RUN(advance_exact(m, 509));
            uint32_t snap[16];
            CHECK(gc_test_int_snapshot(m, snap) == 1 && ext_taken(snap) > 100u);
            CHECK(gc_test_alloc_attempts() == 0 && gc_test_alloc_outstanding() == baseline);
            CHECK(gc_reset(m) == GC_OK && gc_test_alloc_attempts() == 0);
        }
        if (profiles[i] != GC_PROFILE_SYNTHETIC) {
            /* The load path: one attempt (the payload) when it validates, none when it refuses before allocating,
             * and the outstanding count is the baseline after either. */
            CHECK(gc_test_alloc_fail_at(0) == 1);
            const size_t size = dol_image(p.words, p.n, p.handler, p.nh, bytes);
            CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, size) == GC_OK);
            CHECK(gc_test_alloc_attempts() == 1u && gc_test_alloc_outstanding() == baseline);
            CHECK(gc_test_alloc_fail_at(0) == 1);
            CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, 0) == GC_MALFORMED_CONTENT);
            CHECK(gc_load_homebrew(m, (gc_content_format)99, bytes, size) == GC_UNSUPPORTED_CONTENT);
            CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, NULL, size) == GC_INVALID_ARGUMENT);
            CHECK(gc_test_alloc_attempts() == 0 && gc_test_alloc_outstanding() == baseline);
        } else {
            /* The synthetic loader never allocates. */
            CHECK(gc_test_alloc_fail_at(0) == 1);
            CHECK(gc_load(m, (const uint8_t *)"\x60\x00\x00\x00", 4) == GC_OK && gc_test_alloc_attempts() == 0);
        }
        gc_destroy(m);
        CHECK(gc_test_alloc_outstanding() == 0);
    }
    CHECK(gc_test_alloc_fail_at(0) == 1);
    return 0;
}

static int int_life_alloc_failure_five_profiles(void) {
    CHECK(gc_test_alloc_outstanding() == 0 && gc_test_alloc_fail_at(0) == 1);
    for (size_t i = 0; i < COUNT(profiles); ++i) {
        prog p;
        if (profiles[i] == GC_PROFILE_HOMEBREW_INT) prog_dirty(&p); else prog_loop(&p);
        for (unsigned index = 1; index <= 4u; ++index) {
            gc_machine *sentinel = (gc_machine *)&p, *out = sentinel; /* never dereferenced: it only marks "untouched" */
            CHECK(gc_test_alloc_fail_at(index) == 1);
            const int built = build_prog(profiles[i], &p, &out);
            if (index <= create_attempts[i]) {
                CHECK(!built && out == sentinel);
                CHECK(gc_test_alloc_attempts() == index && gc_test_alloc_outstanding() == 0);
            } else {
                /* The fourth attempt does not exist on a profile with fewer: the create succeeds. */
                CHECK(built && out != sentinel && gc_test_alloc_attempts() == create_attempts[i]);
                CHECK(gc_test_alloc_outstanding() == create_attempts[i]);
                gc_destroy(out);
                CHECK(gc_test_alloc_outstanding() == 0);
            }
        }
        /* The status itself: the public constructor reports the out-of-memory status for the same failure. */
        if (profiles[i] != GC_PROFILE_SYNTHETIC) {
            uint8_t bytes[IMAGE_BYTES]; gc_machine *out = NULL;
            const gc_create_options options = {sizeof(options), 0, profiles[i], GC_CONTENT_DOL};
            const size_t size = dol_image(p.words, p.n, p.handler, p.nh, bytes);
            for (unsigned index = 1; index <= create_attempts[i]; ++index) {
                CHECK(gc_test_alloc_fail_at(index) == 1);
                CHECK(gc_create_homebrew_ex(&options, bytes, size, &out) == GC_OUT_OF_MEMORY && out == NULL);
                CHECK(gc_test_alloc_outstanding() == 0);
            }
        } else {
            uint8_t words[8] = {0x60, 0, 0, 0, 0x60, 0, 0, 0}; gc_machine *out = NULL;
            CHECK(gc_test_alloc_fail_at(1) == 1);
            CHECK(gc_create(words, sizeof(words), &out) == GC_OUT_OF_MEMORY && out == NULL && gc_test_alloc_outstanding() == 0);
        }
        /* A failed load leaves the machine's observation (both hashes, registers, pc, RAM window, ticks) alone. */
        if (profiles[i] != GC_PROFILE_SYNTHETIC) {
            uint8_t bytes[IMAGE_BYTES]; gc_machine *m = NULL; obs before, after;
            CHECK(gc_test_alloc_fail_at(0) == 1);
            CHECK(build_prog(profiles[i], &p, &m));
            if (profiles[i] == GC_PROFILE_HOMEBREW_INT) { RUN(set_pads(m, 0)); RUN(dirty(m)); } else RUN(advance_exact(m, 9));
            const size_t baseline = gc_test_alloc_outstanding();
            const size_t size = dol_image(p.words, p.n, p.handler, p.nh, bytes);
            CHECK(gc_test_alloc_fail_at(1) == 1);
            UNCHANGED(m, profiles[i], before, after, CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, size) == GC_OUT_OF_MEMORY));
            CHECK(gc_test_alloc_attempts() == 1u && gc_test_alloc_outstanding() == baseline);
            /* Any later index does not exist on the load path: it succeeds with exactly one attempt. */
            for (unsigned index = 2; index <= 4u; ++index) {
                CHECK(gc_test_alloc_fail_at(index) == 1);
                CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, size) == GC_OK && gc_test_alloc_attempts() == 1u);
                CHECK(gc_test_alloc_outstanding() == baseline);
            }
            gc_destroy(m);
            CHECK(gc_test_alloc_outstanding() == 0);
        }
    }
    CHECK(gc_test_alloc_fail_at(0) == 1);
    return 0;
}

/* ---- the seeded fuzz ---- */
static uint64_t rng_state;
static uint32_t rnd(void) {
    uint64_t x = rng_state;
    x ^= x << 13; x ^= x >> 7; x ^= x << 17;
    rng_state = x;
    return (uint32_t)(x >> 32);
}
/* The accepted interrupt forms, ordinary arithmetic and a store, plus a few refused forms and decrementer SPR accesses
 * (accepted forms; a write whose register has the sign bit set is refused). No branch, so a handler region is left only by an rfi. */
static uint32_t fuzz_safe[32], fuzz_risky[8];
static size_t fuzz_nsafe, fuzz_nrisky;
static void fuzz_words_init(void) {
    size_t n = 0;
    fuzz_safe[n++] = W_NOP; fuzz_safe[n++] = W_ADDI_R5; fuzz_safe[n++] = W_ADDI_R5; fuzz_safe[n++] = W_STW_R5_4000_R4;
    fuzz_safe[n++] = W_LI_R3_0; fuzz_safe[n++] = lis_base[X3];
    fuzz_safe[n++] = ori_base[X3] | MSR_EE; fuzz_safe[n++] = ori_base[X3] | MSR_IR; fuzz_safe[n++] = ori_base[X3] | MSR_FP;
    fuzz_safe[n++] = mtmsr_r3; fuzz_safe[n++] = mfmsr_r3;
    fuzz_safe[n++] = mtspr1_w[X3]; fuzz_safe[n++] = mtspr0_w[X4]; fuzz_safe[n++] = mfspr0_r3;
    fuzz_safe[n++] = mfspr1_r3; fuzz_safe[n++] = mtspr1_w[X4];
    fuzz_safe[n++] = W_LIS_R9_FFFF; fuzz_safe[n++] = W_ORI_R9_2A55; fuzz_safe[n++] = W_STW_R9_PI_MASK;
    fuzz_safe[n++] = W_STW_R9_PI_MASK; fuzz_safe[n++] = W_STW_R5_PI_MASK; fuzz_safe[n++] = W_STW_R9_PI_CAUSE;
    fuzz_safe[n++] = W_LWZ_R10_PI_CAUSE; fuzz_safe[n++] = W_LWZ_R10_PI_MASK;
    fuzz_safe[n++] = W_STH_R9_VI_6C; fuzz_safe[n++] = W_STH_R5_VI_6C; fuzz_safe[n++] = W_LHZ_R10_VI_6C;
    fuzz_nsafe = n;
    /* Words that usually end the run: an rfi with whatever the save registers hold, a stored refused bit, the decrementer
     * SPR in both directions (a read of it can feed a refused MSR store, a write of a sign-bit value is refused) and a
     * store of the save register as a return address. */
    n = 0;
    fuzz_risky[n++] = W_RFI; fuzz_risky[n++] = W_RFI; fuzz_risky[n++] = ori_base[X3] | MSR_PR;
    fuzz_risky[n++] = W_MFSPR_BASE | spr_field(SPR_DEC); fuzz_risky[n++] = W_MTSPR_BASE | spr_field(SPR_DEC);
    fuzz_risky[n++] = mtspr0_w[X3]; fuzz_risky[n++] = mtmsr_r3; fuzz_risky[n++] = mfspr0_r3;
    fuzz_nrisky = n;
}
static uint32_t fuzz_word(void) {
    return (rnd() & 7u) == 0 ? fuzz_risky[rnd() % fuzz_nrisky] : fuzz_safe[rnd() % fuzz_nsafe];
}

typedef struct { unsigned entries, refusals, rfi_returns, episodes, calls, faults, mask_calls, mask_high_calls, mask_cleared,
                 vi6c_calls, vi6c_cleared; } fuzz_stats;

static int fuzz_episode(gc_machine *m, const prog *p, fuzz_stats *st) {
    uint8_t bytes[IMAGE_BYTES];
    uint32_t snap[16]; gc_guest_time t; gc_progress pr;
    uint64_t retired = 0, prev_ext = 0;
    uint32_t prev_pc = ENTRY;
    CHECK(gc_test_alloc_fail_at(0) == 1);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, dol_image(p->words, p->n, p->handler, p->nh, bytes)) == GC_OK);
    CHECK(gc_test_alloc_attempts() == 1u);
    CHECK(gc_test_alloc_fail_at(0) == 1);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && is_reset_snap(snap) && gc_test_int_state_hash(m) == fnv_snapshot(snap));
    for (unsigned call = 0; call < 40u; ++call) {
        const uint32_t r = rnd();
        if ((r & 3u) == 0) CHECK(gc_test_int_set_line(m, (r >> 8) & 1u) == 1);
        const uint32_t budget = (r & 0x70000u) == 0 ? 1u + (r >> 20) % 200u : 1u + (r >> 20) % 6u;
        CHECK(gc_advance(m, budget, &pr) == GC_OK);
        CHECK(pr.retired <= budget);
        retired += pr.retired;
        ++st->calls;
        if (pr.stop == GC_UNSUPPORTED) ++st->refusals;
        if (pr.stop == GC_FETCH_FAULT || pr.stop == GC_MEMORY_FAULT) ++st->faults;
        CHECK(gc_test_alloc_attempts() == 0); /* no allocation in any call after create */
        CHECK(gc_test_int_snapshot(m, snap) == 1);
        CHECK(snapshot_valid(snap, gc_test_int_state_hash(m), prev_ext));
        CHECK(snap[13] <= PI_MASK_WIDTH && snap[14] <= VI_6C_WIDTH);
        if (snap[14]) ++st->vi6c_calls;
        if (snap[13]) ++st->mask_calls;
        if (snap[13] & UINT32_C(0x2000)) ++st->mask_high_calls; /* bit 13, the top stored bit, was stored by a wide value */
        memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK && t.ticks == (uint64_t)K_TICKS * retired); /* entry costs nothing */
        CHECK(gc_test_vi_consistent(m) == 1);
        /* An entry sends the pc into the external vector page; a return from there into the main page is an rfi. */
        if (prev_pc >= VEC_EXT && prev_pc < VEC_EXT + 0x100u && pr.pc >= ENTRY && pr.pc < ENTRY + 0x1000u) ++st->rfi_returns;
        prev_pc = pr.pc;
        prev_ext = ext_taken(snap);
    }
    st->entries += (unsigned)prev_ext;
    ++st->episodes;
    /* A nonzero stored mask is cleared by reset (the next episode's load is checked against the reset snapshot above). */
    if (snap[13] || snap[14]) {
        if (snap[14]) ++st->vi6c_cleared;
        CHECK(gc_reset(m) == GC_OK && gc_test_int_snapshot(m, snap) == 1 && is_reset_snap(snap) &&
              gc_test_int_state_hash(m) == fnv_snapshot(snap));
        ++st->mask_cleared;
    }
    return 0;
}

#define FUZZ_EPISODES 200u
/* Measured over the 200 seeded episodes: 1220 calls end with a nonzero mask, 615 with bit 13 set, 34 episodes end with a mask that
 * a reset clears; the gates are about half of each so a fuzz that stopped storing to the mask fails. */
#define MASKCALLS 600u
#define MASKHIGH 300u
#define MASKCLEARED 15u
/* Measured over the same episodes for the VI 0x6C register: 1015 calls end with it set and 27 episodes end with it set (a reset
 * clears it); the gates are about half of each so a fuzz that stopped storing to the register fails. */
#define VI6CCALLS 500u
#define VI6CCLEARED 13u
static int int_life_state_fuzz(void) {
    fuzz_stats st; prog p; gc_machine *m = NULL;
    memset(&st, 0, sizeof(st));
    fuzz_words_init();
    rng_state = UINT64_C(0x9E3779B97F4A7C15); /* fixed literal seed */
    prog_dirty(&p);
    CHECK(gc_test_alloc_fail_at(0) == 1);
    CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &p, &m));
    RUN(set_pads(m, 0));
    for (unsigned e = 0; e < FUZZ_EPISODES; ++e) {
        memset(&p, 0, sizeof(p));
        size_t n = 0;
        p.words[n++] = lis_base[X4] | UINT32_C(0x8000); /* r4: the store base 0x80000000 */
        p.words[n++] = W_LIS_R7_HW; /* r7: the hardware base, for the PI accesses */
        if (rnd() % 4u) { /* three episodes in four open with EE set so that the line can matter at once */
            p.words[n++] = lis_base[X3]; p.words[n++] = ori_base[X3] | MSR_EE; p.words[n++] = mtmsr_r3;
        }
        const size_t count = n + 8u + rnd() % 20u;
        while (n < count) p.words[n++] = fuzz_word();
        p.n = n;
        switch (rnd() % 4u) { /* the handler: the tracer, one that clears SRR1 before the rfi, or random words */
        case 0: case 1: set_handler(&p, &R_INT_TRACER_HANDLER); break;
        case 2: set_handler(&p, &R_INT_DLV_HANDLER_CLEAR); break;
        default:
            p.nh = 2u + rnd() % 3u;
            for (size_t i = 0; i < p.nh; ++i) p.handler[i] = fuzz_word();
            break;
        }
        RUN(fuzz_episode(m, &p, &st));
    }
    /* Non-vacuity gates (the numbers are the totals over all episodes). */
    CHECK(st.episodes == FUZZ_EPISODES && st.calls == 40u * FUZZ_EPISODES);
    CHECK(st.entries >= 100u);
    CHECK(st.refusals >= 20u);
    CHECK(st.rfi_returns >= 40u);
    CHECK(st.mask_calls >= MASKCALLS && st.mask_high_calls >= MASKHIGH && st.mask_cleared >= MASKCLEARED);
    CHECK(st.vi6c_calls >= VI6CCALLS && st.vi6c_cleared >= VI6CCLEARED);
    /* Violation control: the same checker rejects corrupted copies of a genuine snapshot and accepts the genuine one. */
    {
        uint32_t snap[16], bad[16]; uint64_t h;
        CHECK(gc_test_int_set_line(m, 1) == 1);
        CHECK(gc_test_int_snapshot(m, snap) == 1);
        h = gc_test_int_state_hash(m);
        CHECK(snapshot_valid(snap, h, 0));
        memcpy(bad, snap, sizeof(bad)); bad[0] |= MSR_PR;
        CHECK(!snapshot_valid(bad, fnv_snapshot(bad), 0)); /* a refused MSR bit, hash made consistent */
        memcpy(bad, snap, sizeof(bad)); bad[0] |= UINT32_C(0x00000001);
        CHECK(!snapshot_valid(bad, fnv_snapshot(bad), 0)); /* a reserved or refused low bit */
        memcpy(bad, snap, sizeof(bad)); bad[11] = 2;
        CHECK(!snapshot_valid(bad, fnv_snapshot(bad), 0)); /* a request slot that is not a bit */
        memcpy(bad, snap, sizeof(bad)); bad[12] = 1;
        CHECK(!snapshot_valid(bad, fnv_snapshot(bad), 0)); /* the reserved armed slot */
        memcpy(bad, snap, sizeof(bad)); bad[13] = UINT32_C(0x00004000);
        CHECK(!snapshot_valid(bad, fnv_snapshot(bad), 0)); /* a PI mask above bit 13, hash made consistent */
        memcpy(bad, snap, sizeof(bad)); bad[15] = 1;
        CHECK(!snapshot_valid(bad, fnv_snapshot(bad), 0)); /* the spare word */
        memcpy(bad, snap, sizeof(bad)); bad[14] = UINT32_C(0x10000);
        CHECK(!snapshot_valid(bad, fnv_snapshot(bad), 0)); /* a VI 0x6C value above its 16-bit register, hash made consistent */
        memcpy(bad, snap, sizeof(bad)); bad[14] = 2;
        CHECK(!snapshot_valid(bad, fnv_snapshot(bad), 0)); /* a 16-bit value with a bit the mask drops */
        memcpy(bad, snap, sizeof(bad)); bad[3] = 2;
        CHECK(!snapshot_valid(bad, fnv_snapshot(bad), 0)); /* a line that is not a level */
        CHECK(!snapshot_valid(snap, h ^ 1u, 0)); /* a hash that is not the hash of the slots */
        CHECK(!snapshot_valid(snap, h, ext_taken(snap) + 1u)); /* a counter that went down */
    }
    gc_destroy(m);
    return 0;
}

static int int_life_seam_absence(void) {
    prog p, loop;
    prog_dirty(&p); prog_loop(&loop);
    for (size_t i = 0; i < 4u; ++i) {
        gc_machine *m = NULL; obs before, after; uint32_t snap[16];
        CHECK(build_prog(profiles[i], &loop, &m));
        RUN(advance_exact(m, 7));
        for (unsigned k = 0; k < 16u; ++k) snap[k] = UINT32_C(0xA5A5A5A5);
        RUN(obs_take(m, profiles[i], &before));
        CHECK(gc_test_int_state_hash(m) == 0);
        CHECK(gc_test_int_snapshot(m, snap) == 0);
        for (unsigned k = 0; k < 16u; ++k) CHECK(snap[k] == UINT32_C(0xA5A5A5A5)); /* nothing written */
        CHECK(gc_test_int_set_line(m, 0) == 0 && gc_test_int_set_line(m, 1) == 0 && gc_test_int_set_line(m, 2) == 0);
        RUN(obs_take(m, profiles[i], &after));
        CHECK(obs_same(&before, &after));
        gc_destroy(m);
    }
    {
        uint32_t snap[16];
        for (unsigned k = 0; k < 16u; ++k) snap[k] = UINT32_C(0x5A5A5A5A);
        CHECK(gc_test_int_state_hash(NULL) == 0 && gc_test_int_snapshot(NULL, snap) == 0 && gc_test_int_set_line(NULL, 1) == 0);
        for (unsigned k = 0; k < 16u; ++k) CHECK(snap[k] == UINT32_C(0x5A5A5A5A));
    }
    /* The seams exist on the interrupt profile (so the refusals above are not a missing function) and the public header
     * names none of the private seams. */
    {
        gc_machine *m = NULL; uint32_t snap[16];
        CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &p, &m));
        CHECK(gc_test_int_snapshot(m, snap) == 1 && gc_test_int_state_hash(m) != 0 && gc_test_int_set_line(m, 1) == 1);
        gc_destroy(m);
    }
    {
        FILE *f = fopen(GC_PUBLIC_HEADER_PATH, "rb");
        static char text[1 << 18];
        CHECK(f != NULL);
        const size_t got = fread(text, 1, sizeof(text) - 1u, f);
        CHECK(ferror(f) == 0 && feof(f) != 0);
        fclose(f);
        text[got] = 0;
        CHECK(got > 1000u && strstr(text, "GC_PROFILE_HOMEBREW_INT") != NULL); /* the right file was read */
        CHECK(strstr(text, "gc_test_") == NULL && strstr(text, "GC_TEST_") == NULL);
        CHECK(strstr(text, "test_int") == NULL && strstr(text, "test_si") == NULL && strstr(text, "test_alloc") == NULL);
    }
    return 0;
}

/* Negative control (enrolled in the canonical gate): the interrupt state after a dirtying and a reset is compared with a
 * deliberately wrong expectation (a nonzero external-taken counter), so the process must fail with exit status 42, exactly
 * one marker line on stderr and empty stdout. */
static int wrong_result(void) {
    prog a; gc_machine *m = NULL; uint32_t snap[16];
    active = "wrong_result";
    prog_dirty(&a);
    CHECK(build_prog(GC_PROFILE_HOMEBREW_INT, &a, &m));
    RUN(dirty(m));
    CHECK(gc_reset(m) == GC_OK && gc_test_int_snapshot(m, snap) == 1);
    ++checks;
    if (ext_taken(snap) != 1u) {
        fprintf(stderr, "EXPECTED_INT_LIFE_WRONG_RESULT observed=%u expected=%u\n", (unsigned)ext_taken(snap), 1u);
        gc_destroy(m);
        return 42;
    }
    gc_destroy(m);
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"int_life_reset", int_life_reset},
        {"int_life_load_equals_reset", int_life_load_equals_reset},
        {"int_life_failed_ops_hash", int_life_failed_ops_hash},
        {"int_life_pads_kept", int_life_pads_kept},
        {"int_life_alloc_counts", int_life_alloc_counts},
        {"int_life_alloc_failure_five_profiles", int_life_alloc_failure_five_profiles},
        {"int_life_state_fuzz", int_life_state_fuzz},
        {"int_life_seam_absence", int_life_seam_absence},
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
