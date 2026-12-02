/* CPU-02 form checks (stage 19f) for the homebrew-int-1 profile: mfmsr, mtmsr, rfi, and mfspr and mtspr of SRR0 and
 * SRR1, the MSR class matrix for mtmsr and the rfi restore path, every reserved-bit and Rc neighbour of each word,
 * every SPR number from 0 to 1023, and the refusal of each new word on the four legacy profiles.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through gc_create_homebrew_ex.
 * The encoders share nothing with src/: every base word is a literal in a tagged table (a register load is a tagged
 * lis or ori base with the immediate or-ed in), and expected outcomes are computed in the test from the tagged
 * masks and the tagged per-bit values, never from emulator output. The private seams (a state hash, a snapshot
 * and the external test line) come from src/test_int.h and the SI state hash from src/test_si.h; both exist only
 * in the allocation-test variant of the library, which this test links without defining its allocation macro.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a
 * colon and an id, with one tag per id. Each guest word row is a name string followed by a braced word list and
 * is checked as a whole. tools/irq_reference.py derives every tagged value and every row from the manual tables
 * (MSR bit numbers, the entry and rfi lists, SPR numbers, the field layouts) and from the guest algorithm in
 * words, never from emulator output; it shares no code with src/ and never runs the emulator. When a derived
 * value and a literal disagree, find which one is wrong from the tables; do not edit either side to match the
 * other. The command lines
 *
 *     python3 -I tools/irq_reference.py --check tests/int_forms_api.c
 *     python3 -I tools/irq_reference.py --self-test
 *
 * Every rule here is spec-derived, hardware-unverified; the manuals describe the 750 family, not the console
 * processor, so this proves rule-following, not hardware accuracy.
 */
#include "gamecubicle/gamecubicle.h"
#include "test_int.h"
#include "test_si.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int gc_test_alloc_fail_at(unsigned index);
size_t gc_test_alloc_attempts(void);
size_t gc_test_alloc_outstanding(void);

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)

static unsigned checks;
static const char *active = "int_forms";

/* MSR bit values, tagged one by one (IBM numbering, from the oracle's table). */
#define MSR_POW UINT32_C(0x00040000) /* ref:msr_pow */
#define MSR_ILE UINT32_C(0x00010000) /* ref:msr_ile */
#define MSR_EE UINT32_C(0x00008000) /* ref:msr_ee */
#define MSR_PR UINT32_C(0x00004000) /* ref:msr_pr */
#define MSR_FP UINT32_C(0x00002000) /* ref:msr_fp */
#define MSR_ME UINT32_C(0x00001000) /* ref:msr_me */
#define MSR_FE0 UINT32_C(0x00000800) /* ref:msr_fe0 */
#define MSR_SE UINT32_C(0x00000400) /* ref:msr_se */
#define MSR_BE UINT32_C(0x00000200) /* ref:msr_be */
#define MSR_FE1 UINT32_C(0x00000100) /* ref:msr_fe1 */
#define MSR_IP UINT32_C(0x00000040) /* ref:msr_ip */
#define MSR_IR UINT32_C(0x00000020) /* ref:msr_ir */
#define MSR_DR UINT32_C(0x00000010) /* ref:msr_dr */
#define MSR_PM UINT32_C(0x00000004) /* ref:msr_pm */
#define MSR_RI UINT32_C(0x00000002) /* ref:msr_ri */
#define MSR_LE UINT32_C(0x00000001) /* ref:msr_le */
/* Class masks and the reset value, tagged and tied below to the per-bit values by static assertions. */
#define MSR_STORABLE UINT32_C(0x0000B936) /* ref:msr_storable_mask */
#define MSR_REFUSED UINT32_C(0x00054641) /* ref:msr_refused_mask */
#define MSR_RESET UINT32_C(0) /* ref:msr_reset_value */
#define RFI_RESTORE UINT32_C(0x0000FF73) /* ref:rfi_restore_mask */
#define SPR_LR 8u /* ref:spr_lr */
#define SPR_CTR 9u /* ref:spr_ctr */
#define SPR_DEC 22u /* ref:spr_dec */
#define SPR_SRR0 26u /* ref:spr_srr0 */
#define SPR_SRR1 27u /* ref:spr_srr1 */
#define SPR_TBL 268u /* ref:spr_tbl */
#define SPR_TBU 269u /* ref:spr_tbu */
#define SPR_SPRG0 272u /* ref:spr_sprg0 */
#define SPR_SPRG1 273u /* ref:spr_sprg1 */
#define SPR_SPRG2 274u /* ref:spr_sprg2 */
#define SPR_SPRG3 275u /* ref:spr_sprg3 */

#define MSR_INERT (MSR_IR | MSR_DR | MSR_FP | MSR_ME | MSR_FE0 | MSR_FE1 | MSR_PM | MSR_RI)
_Static_assert(MSR_STORABLE == (MSR_EE | MSR_INERT), "storable class is EE plus the stored-inert bits");
_Static_assert(MSR_REFUSED == (MSR_PR | MSR_POW | MSR_SE | MSR_BE | MSR_IP | MSR_ILE | MSR_LE), "refused class");
_Static_assert((MSR_STORABLE & MSR_REFUSED) == 0, "classes are disjoint");
/* POW and ILE are refused bits that lie outside the rfi restore mask (the 19-07 hand-off). */
_Static_assert(((MSR_POW | MSR_ILE) & RFI_RESTORE) == 0 && ((MSR_POW | MSR_ILE) & MSR_REFUSED) == (MSR_POW | MSR_ILE),
               "POW and ILE are refused and outside the restore mask");
#define MSR_RESERVED (~(MSR_STORABLE | MSR_REFUSED))

/* Tagged base words (rD or rS in the register field; lis and ori carry a zero immediate). Index order: r0, r3, r4,
 * r31. */
enum { X0, X3, X4, X31, XN };
static const unsigned regnum[XN] = {0u, 3u, 4u, 31u};
static const uint32_t lis_base[XN] = {
    UINT32_C(0x3C000000) /* ref:w_lis_r0_i0 */, UINT32_C(0x3C600000) /* ref:w_lis_r3_i0 */,
    UINT32_C(0x3C800000) /* ref:w_lis_r4_i0 */, UINT32_C(0x3FE00000) /* ref:w_lis_r31_i0 */};
static const uint32_t ori_base[XN] = {
    UINT32_C(0x60000000) /* ref:w_ori_r0_r0_i0 */, UINT32_C(0x60630000) /* ref:w_ori_r3_r3_i0 */,
    UINT32_C(0x60840000) /* ref:w_ori_r4_r4_i0 */, UINT32_C(0x63FF0000) /* ref:w_ori_r31_r31_i0 */};
static const uint32_t mfmsr_w[XN] = {
    UINT32_C(0x7C0000A6) /* ref:w_mfmsr_r0 */, UINT32_C(0x7C6000A6) /* ref:w_mfmsr_r3 */,
    UINT32_C(0x7C8000A6) /* ref:w_mfmsr_r4 */, UINT32_C(0x7FE000A6) /* ref:w_mfmsr_r31 */};
static const uint32_t mtmsr_w[XN] = {
    UINT32_C(0x7C000124) /* ref:w_mtmsr_r0 */, UINT32_C(0x7C600124) /* ref:w_mtmsr_r3 */,
    UINT32_C(0x7C800124) /* ref:w_mtmsr_r4 */, UINT32_C(0x7FE00124) /* ref:w_mtmsr_r31 */};
static const uint32_t mfspr0_w[XN] = {
    UINT32_C(0x7C1A02A6) /* ref:w_mfspr_r0_srr0 */, UINT32_C(0x7C7A02A6) /* ref:w_mfspr_r3_srr0 */,
    UINT32_C(0x7C9A02A6) /* ref:w_mfspr_r4_srr0 */, UINT32_C(0x7FFA02A6) /* ref:w_mfspr_r31_srr0 */};
static const uint32_t mfspr1_w[XN] = {
    UINT32_C(0x7C1B02A6) /* ref:w_mfspr_r0_srr1 */, UINT32_C(0x7C7B02A6) /* ref:w_mfspr_r3_srr1 */,
    UINT32_C(0x7C9B02A6) /* ref:w_mfspr_r4_srr1 */, UINT32_C(0x7FFB02A6) /* ref:w_mfspr_r31_srr1 */};
static const uint32_t mtspr0_w[XN] = {
    UINT32_C(0x7C1A03A6) /* ref:w_mtspr_srr0_r0 */, UINT32_C(0x7C7A03A6) /* ref:w_mtspr_srr0_r3 */,
    UINT32_C(0x7C9A03A6) /* ref:w_mtspr_srr0_r4 */, UINT32_C(0x7FFA03A6) /* ref:w_mtspr_srr0_r31 */};
static const uint32_t mtspr1_w[XN] = {
    UINT32_C(0x7C1B03A6) /* ref:w_mtspr_srr1_r0 */, UINT32_C(0x7C7B03A6) /* ref:w_mtspr_srr1_r3 */,
    UINT32_C(0x7C9B03A6) /* ref:w_mtspr_srr1_r4 */, UINT32_C(0x7FFB03A6) /* ref:w_mtspr_srr1_r31 */};
#define W_RFI UINT32_C(0x4C000064) /* ref:w_rfi */
/* SPR number zero (a refused number) as the base for the number sweep; the split field is or-ed in. */
#define W_MFSPR_BASE UINT32_C(0x7C6002A6) /* ref:w_mfspr_r3_x0 */
#define W_MTSPR_BASE UINT32_C(0x7C6003A6) /* ref:w_mtspr_x0_r3 */

/* Guest word rows, each checked as a whole against the oracle's assembler. */
static const struct { const char *name; uint32_t words[8]; } msr_row =
    {"int_msr_roundtrip", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x7C8000A6),
                           UINT32_C(0x38600000), UINT32_C(0x7C600124), UINT32_C(0x7CA000A6), UINT32_C(0x60000000)}};
static const struct { const char *name; uint32_t words[6]; } srr_row =
    {"int_srr_roundtrip", {UINT32_C(0x38601234), UINT32_C(0x7C7A03A6), UINT32_C(0x7C9A02A6), UINT32_C(0x7C7B03A6),
                           UINT32_C(0x7CBB02A6), UINT32_C(0x60000000)}};
static const struct { const char *name; uint32_t words[8]; } tracer_main_row =
    {"int_tracer_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38A50001),
                         UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x60000000), UINT32_C(0x60000000)}};
static const struct { const char *name; uint32_t words[2]; } tracer_handler_row =
    {"int_tracer_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}};
#define VEC_EXT UINT32_C(0x80000500) /* ref:vec_ext */
#define D0_SRR0 UINT32_C(0x8000310C) /* ref:sc_tracer_d0_srr0 */
#define D0_SRR1 UINT32_C(0x00008000) /* ref:sc_tracer_d0_srr1 */
#define D0_MSR UINT32_C(0x00000000) /* ref:sc_tracer_d0_msr */
#define END_MSR UINT32_C(0x00008000) /* ref:sc_tracer_msr */
#define END_PC UINT32_C(0x80003110) /* ref:sc_tracer_pc */

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

#define IMAGE_BYTES 2048u
#define MAX_WORDS ((IMAGE_BYTES - 256u) / 8u)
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

static int build(const uint32_t *words, size_t count, const uint32_t *handler, size_t handler_count,
                 gc_profile_id profile, gc_machine **out) {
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

/* Guest register load: lis then ori with the halves or-ed into the tagged bases. */
static size_t load32(uint32_t *w, size_t n, int x, uint32_t value) {
    w[n++] = lis_base[x] | (value >> 16);
    w[n++] = ori_base[x] | (value & UINT32_C(0xFFFF));
    return n;
}

static const gc_profile_id legacy_profiles[] = {GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI,
                                                GC_PROFILE_HOMEBREW_SI};

/* Everything a refusal must leave alone: registers (with pc), a RAM window, the SI hash, the interrupt hash and
 * guest time on the timed profiles. */
typedef struct { gc_registers regs; uint8_t window[128]; uint64_t si, in; uint64_t ticks; int timed; } observation;

static int observe(gc_machine *m, gc_profile_id profile, observation *o) {
    memset(o, 0, sizeof(*o));
    CHECK(gc_read_registers(m, &o->regs) == GC_OK);
    CHECK(gc_read_memory(m, profile == GC_PROFILE_SYNTHETIC ? GC_RAM_BASE : ENTRY, o->window, sizeof(o->window)) == GC_OK);
    o->si = gc_test_si_state_hash(m);
    o->in = gc_test_int_state_hash(m);
    o->timed = profile >= GC_PROFILE_HOMEBREW_VI;
    if (o->timed) {
        gc_guest_time t;
        memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK);
        o->ticks = t.ticks;
    }
    return 0;
}

static int same(const observation *a, const observation *b) {
    return memcmp(&a->regs, &b->regs, sizeof(a->regs)) == 0 && memcmp(a->window, b->window, sizeof(a->window)) == 0 &&
           a->si == b->si && a->in == b->in && a->ticks == b->ticks;
}

/* Run exactly `steps` words, each of which must retire. */
static int run_steps(gc_machine *m, uint64_t steps) {
    gc_progress pr;
    CHECK(gc_advance(m, steps, &pr) == GC_OK && pr.retired == steps && pr.stop == GC_BUDGET_EXHAUSTED);
    return 0;
}

static int snap_of(gc_machine *m, uint32_t snap[16]) {
    CHECK(gc_test_int_snapshot(m, snap) == 1);
    return 0;
}

static int regs_of(gc_machine *m, gc_registers *r) {
    CHECK(gc_read_registers(m, r) == GC_OK);
    return 0;
}

static int int_forms_encodings(void) {
    gc_machine *m = NULL; gc_registers r; uint32_t snap[16];
    const uint32_t pattern = UINT32_C(0xA5C3965A);
    for (int x = 0; x < XN; ++x) {
        const uint32_t rd = regnum[x] << 21;
        CHECK((mfmsr_w[x] & UINT32_C(0x03E00000)) == rd && (mtmsr_w[x] & UINT32_C(0x03E00000)) == rd);
        CHECK((mfspr0_w[x] & UINT32_C(0x03E00000)) == rd && (mfspr1_w[x] & UINT32_C(0x03E00000)) == rd);
        CHECK((mtspr0_w[x] & UINT32_C(0x03E00000)) == rd && (mtspr1_w[x] & UINT32_C(0x03E00000)) == rd);
        /* mfmsr reads the stored MSR (EE and FP set through r3). */
        uint32_t w[16]; size_t n = load32(w, 0, X3, MSR_EE | MSR_FP);
        w[n++] = mtmsr_w[X3]; w[n++] = mfmsr_w[x];
        CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && regs_of(m, &r) == 0);
        CHECK(r.gpr[regnum[x]] == (MSR_EE | MSR_FP));
        gc_destroy(m); m = NULL;
        /* mtmsr rS takes any of the four registers. */
        n = load32(w, 0, x, MSR_EE | MSR_RI); w[n++] = mtmsr_w[x];
        CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && snap_of(m, snap) == 0);
        CHECK(snap[0] == (MSR_EE | MSR_RI) && snap[1] == 0 && snap[2] == 0);
        gc_destroy(m); m = NULL;
        /* mtspr stores the register in the named SPR only; mfspr reads it back into any register. */
        n = load32(w, 0, x, pattern); w[n++] = mtspr0_w[x];
        CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && snap_of(m, snap) == 0);
        CHECK(snap[1] == pattern && snap[2] == 0 && snap[0] == 0);
        gc_destroy(m); m = NULL;
        n = load32(w, 0, x, pattern); w[n++] = mtspr1_w[x];
        CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && snap_of(m, snap) == 0);
        CHECK(snap[2] == pattern && snap[1] == 0 && snap[0] == 0);
        gc_destroy(m); m = NULL;
        n = load32(w, 0, X3, pattern); w[n++] = mtspr0_w[X3]; w[n++] = mfspr0_w[x];
        CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && regs_of(m, &r) == 0);
        CHECK(r.gpr[regnum[x]] == pattern);
        gc_destroy(m); m = NULL;
        n = load32(w, 0, X3, ~pattern); w[n++] = mtspr1_w[X3]; w[n++] = mfspr1_w[x];
        CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && regs_of(m, &r) == 0);
        CHECK(r.gpr[regnum[x]] == ~pattern);
        gc_destroy(m); m = NULL;
    }
    /* The two guest rows run to the values the oracle's assembler words imply. */
    CHECK(sizeof(msr_row.words) / 4 == 8 && sizeof(srr_row.words) / 4 == 6);
    CHECK(build(msr_row.words, 8, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, 8) == 0 && regs_of(m, &r) == 0);
    CHECK(r.gpr[4] == MSR_EE && r.gpr[5] == 0);
    gc_destroy(m); m = NULL;
    CHECK(build(srr_row.words, 6, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, 6) == 0 && regs_of(m, &r) == 0);
    CHECK(r.gpr[4] == UINT32_C(0x1234) && r.gpr[5] == UINT32_C(0x1234));
    gc_destroy(m);
    return 0;
}

/* The classes of the oracle: EE behavior, eight stored-inert bits that round-trip, and the reset value. */
static int int_msr_classes(void) {
    static const uint32_t inert[] = {MSR_IR, MSR_DR, MSR_FP, MSR_ME, MSR_FE0, MSR_FE1, MSR_PM, MSR_RI};
    gc_machine *m = NULL; gc_registers r; uint32_t snap[16], w[16]; size_t n;
    CHECK(build(mfmsr_w, 1, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && snap_of(m, snap) == 0 && snap[0] == MSR_RESET);
    CHECK(run_steps(m, 1) == 0 && regs_of(m, &r) == 0 && r.gpr[0] == MSR_RESET);
    gc_destroy(m); m = NULL;
    for (size_t i = 0; i < COUNT(inert); ++i) {
        n = load32(w, 0, X3, inert[i]); w[n++] = mtmsr_w[X3]; w[n++] = mfmsr_w[X4];
        CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && regs_of(m, &r) == 0);
        CHECK(r.gpr[4] == inert[i] && snap_of(m, snap) == 0 && snap[0] == inert[i]);
        gc_destroy(m); m = NULL;
    }
    /* EE sets and clears; the whole stored class set round-trips at once. */
    n = load32(w, 0, X3, MSR_EE); w[n++] = mtmsr_w[X3]; w[n++] = mfmsr_w[X4];
    n = load32(w, n, X3, 0); w[n++] = mtmsr_w[X3]; w[n++] = mfmsr_w[X31];
    n = load32(w, n, X3, MSR_STORABLE); w[n++] = mtmsr_w[X3]; w[n++] = mfmsr_w[X0];
    CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && regs_of(m, &r) == 0);
    CHECK(r.gpr[4] == MSR_EE && r.gpr[31] == 0 && r.gpr[0] == MSR_STORABLE);
    /* A reset returns the MSR (and the SRRs) to the reset value. */
    CHECK(gc_reset(m) == GC_OK && snap_of(m, snap) == 0 && snap[0] == MSR_RESET && snap[1] == 0 && snap[2] == 0);
    gc_destroy(m);
    return 0;
}

/* One program: preset MSR, preset SRR0 and SRR1, then load rN with `value` and stop before the probe word. */
static size_t prep(uint32_t *w) {
    size_t n = load32(w, 0, X3, MSR_EE | MSR_IR);
    w[n++] = mtmsr_w[X3];
    n = load32(w, n, X4, UINT32_C(0x80003200));
    w[n++] = mtspr0_w[X4];
    n = load32(w, n, X4, MSR_IR);
    w[n++] = mtspr1_w[X4];
    return n;
}

static int int_msr_reserved_masked(void) {
    gc_machine *m = NULL; gc_registers r; uint32_t snap[16], w[32]; size_t n;
    uint32_t values[34]; size_t count = 0;
    for (unsigned p = 0; p < 32; ++p) {
        const uint32_t v = UINT32_C(1) << p;
        if (v & MSR_RESERVED) values[count++] = v;
    }
    values[count++] = MSR_RESERVED;
    values[count++] = MSR_RESERVED | MSR_EE;
    CHECK(count == 18u); /* 32 positions minus 9 stored and 7 refused, plus the two combinations */
    for (size_t i = 0; i < count; ++i) {
        const uint32_t expect = values[i] & MSR_EE;
        /* mtmsr path: reserved bits mask to zero. */
        n = load32(w, 0, X3, values[i]); w[n++] = mtmsr_w[X3]; w[n++] = mfmsr_w[X4];
        CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && regs_of(m, &r) == 0);
        CHECK(r.gpr[4] == expect && snap_of(m, snap) == 0 && snap[0] == expect);
        gc_destroy(m); m = NULL;
        /* rfi path: reserved bits of SRR1 are never restored (they lie outside the restore mask). */
        n = load32(w, 0, X3, values[i]); w[n++] = mtspr1_w[X3];
        n = load32(w, n, X4, UINT32_C(0x80003200)); w[n++] = mtspr0_w[X4]; w[n++] = W_RFI; w[n++] = mfmsr_w[X4];
        CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n - 1) == 0);
        CHECK(snap_of(m, snap) == 0 && snap[0] == (values[i] & RFI_RESTORE & MSR_STORABLE) && snap[2] == values[i]);
        CHECK(snap[0] == expect);
        gc_destroy(m); m = NULL;
    }
    return 0;
}

static int int_mtmsr_refused_unchanged(void) {
    uint32_t values[48]; size_t count = 0;
    for (unsigned p = 0; p < 32; ++p) values[count++] = UINT32_C(1) << p;
    for (unsigned p = 0; p < 32; ++p) {
        const uint32_t v = UINT32_C(1) << p;
        if (v & MSR_REFUSED) values[count++] = v | MSR_EE;
    }
    values[count++] = MSR_REFUSED;
    values[count++] = MSR_REFUSED | MSR_STORABLE;
    values[count++] = UINT32_C(0xFFFFFFFF);
    values[count++] = MSR_EE;
    for (size_t i = 0; i < count; ++i) {
        gc_machine *m = NULL; gc_progress pr; observation before, after; uint32_t snap[16], w[40];
        const uint32_t v = values[i];
        const int refused = (v & MSR_REFUSED) != 0;
        size_t n = prep(w);
        n = load32(w, n, X3, v);
        w[n++] = mtmsr_w[X3];
        CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n - 1) == 0);
        CHECK(observe(m, GC_PROFILE_HOMEBREW_INT, &before) == 0 && snap_of(m, snap) == 0);
        CHECK(snap[0] == (MSR_EE | MSR_IR) && snap[1] == UINT32_C(0x80003200) && snap[2] == MSR_IR);
        CHECK(gc_advance(m, 1, &pr) == GC_OK);
        if (refused) {
            CHECK(pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.pc == before.regs.pc && pr.instruction == mtmsr_w[X3]);
            CHECK(observe(m, GC_PROFILE_HOMEBREW_INT, &after) == 0 && same(&before, &after));
            CHECK(snap_of(m, snap) == 0 && snap[0] == (MSR_EE | MSR_IR));
        } else {
            CHECK(pr.stop == GC_BUDGET_EXHAUSTED && pr.retired == 1);
            CHECK(snap_of(m, snap) == 0 && snap[0] == (v & MSR_STORABLE) && snap[1] == UINT32_C(0x80003200) && snap[2] == MSR_IR);
        }
        gc_destroy(m);
    }
    return 0;
}

/* rfi program: preset MSR, SRR1, SRR0, then the rfi. The first n-1 words run before the observation. */
static size_t rfi_program(uint32_t *w, uint32_t preset, uint32_t srr1, uint32_t srr0) {
    size_t n = load32(w, 0, X3, preset);
    w[n++] = mtmsr_w[X3];
    n = load32(w, n, X3, srr1);
    w[n++] = mtspr1_w[X3];
    n = load32(w, n, X4, srr0);
    w[n++] = mtspr0_w[X4];
    w[n++] = W_RFI;
    return n;
}

static int rfi_case(uint32_t preset, uint32_t srr1, uint32_t srr0) {
    gc_machine *m = NULL; gc_progress pr; observation before, after; uint32_t snap[16], w[32];
    const size_t n = rfi_program(w, preset, srr1, srr0);
    const int refused = (srr1 & MSR_REFUSED) != 0;
    CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n - 1) == 0);
    CHECK(observe(m, GC_PROFILE_HOMEBREW_INT, &before) == 0 && snap_of(m, snap) == 0);
    CHECK(snap[0] == (preset & MSR_STORABLE) && snap[1] == srr0 && snap[2] == srr1);
    CHECK(gc_advance(m, 1, &pr) == GC_OK);
    if (refused) {
        CHECK(pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.pc == ENTRY + 4 * (uint32_t)(n - 1) && pr.instruction == W_RFI);
        CHECK(observe(m, GC_PROFILE_HOMEBREW_INT, &after) == 0 && same(&before, &after));
    } else {
        CHECK(pr.stop == GC_BUDGET_EXHAUSTED && pr.retired == 1 && pr.pc == (srr0 & ~UINT32_C(3)));
        CHECK(snap_of(m, snap) == 0);
        CHECK(snap[0] == (((preset & MSR_STORABLE) & ~RFI_RESTORE) | (srr1 & RFI_RESTORE)));
        CHECK(snap[1] == srr0 && snap[2] == srr1);
    }
    gc_destroy(m);
    return 0;
}

static int int_rfi_masks(void) {
    const uint32_t presets[] = {0, MSR_STORABLE};
    for (size_t k = 0; k < COUNT(presets); ++k) {
        /* The 32-position matrix: each SRR1 bit alone. */
        for (unsigned p = 0; p < 32; ++p) CHECK(rfi_case(presets[k], UINT32_C(1) << p, UINT32_C(0x80003200)) == 0);
        /* Refused bits inside the restore mask and the two outside it (POW, ILE), alone and with EE. */
        static const uint32_t refused_cases[] = {MSR_POW, MSR_ILE, MSR_POW | MSR_EE, MSR_ILE | MSR_EE, MSR_PR | MSR_EE,
                                                  MSR_LE | MSR_STORABLE, MSR_REFUSED, UINT32_C(0xFFFFFFFF)};
        for (size_t i = 0; i < COUNT(refused_cases); ++i) CHECK(rfi_case(presets[k], refused_cases[i], UINT32_C(0x80003200)) == 0);
        /* Everything non-refused at once: only the restore bits arrive; the rest of the MSR stays. */
        CHECK(rfi_case(presets[k], ~MSR_REFUSED, UINT32_C(0x80003200)) == 0);
        CHECK(rfi_case(presets[k], MSR_STORABLE, UINT32_C(0x80003200)) == 0);
        CHECK(rfi_case(presets[k], MSR_EE, UINT32_C(0x80003200)) == 0);
        /* SRR0 low two bits are cleared on the way out. */
        for (uint32_t low = 0; low < 4; ++low) CHECK(rfi_case(presets[k], MSR_EE, UINT32_C(0x80003200) | low) == 0);
    }
    /* The entry and restore pair through the tracer's handler. */
    {
        gc_machine *m = NULL; gc_progress pr; uint32_t snap[16];
        CHECK(sizeof(tracer_main_row.words) / 4 == 8 && sizeof(tracer_handler_row.words) / 4 == 2);
        CHECK(build(tracer_main_row.words, 8, tracer_handler_row.words, 2, GC_PROFILE_HOMEBREW_INT, &m));
        CHECK(run_steps(m, 3) == 0 && gc_test_int_set_line(m, 1) == 1);
        CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.pc == VEC_EXT + 4 && snap_of(m, snap) == 0);
        CHECK(snap[0] == D0_MSR && snap[1] == D0_SRR0 && snap[2] == D0_SRR1);
        CHECK(gc_test_int_set_line(m, 0) == 1 && gc_advance(m, 1, &pr) == GC_OK && pr.pc == D0_SRR0 && snap_of(m, snap) == 0);
        CHECK(snap[0] == END_MSR && gc_advance(m, 1, &pr) == GC_OK && pr.pc == END_PC);
        gc_destroy(m);
    }
    return 0;
}

static int int_spr_srr_roundtrip(void) {
    const uint32_t pats[] = {0, UINT32_C(0xFFFFFFFF), UINT32_C(0x5A5A5A5A), UINT32_C(0xA5A5A5A5), MSR_REFUSED, MSR_POW,
                             MSR_ILE, UINT32_C(0x80000000), 1};
    for (size_t i = 0; i < COUNT(pats); ++i) {
        for (size_t j = 0; j < COUNT(pats); ++j) {
            gc_machine *m = NULL; gc_registers r; uint32_t snap[16], w[32];
            size_t n = load32(w, 0, X3, pats[i]);
            w[n++] = mtspr0_w[X3];
            n = load32(w, n, X4, pats[j]);
            w[n++] = mtspr1_w[X4];
            w[n++] = mfspr1_w[X0];
            w[n++] = mfspr0_w[X31];
            CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && regs_of(m, &r) == 0);
            /* Both are stored raw (a refused-bit pattern is accepted here and refused only at rfi); the two
             * registers are independent and the MSR is untouched. */
            CHECK(r.gpr[31] == pats[i] && r.gpr[0] == pats[j]);
            CHECK(snap_of(m, snap) == 0 && snap[1] == pats[i] && snap[2] == pats[j] && snap[0] == MSR_RESET);
            gc_destroy(m);
        }
    }
    return 0;
}

/* The grammar of the new forms, written from the field layout (rD or rS free, every other bit pinned; the SPR
 * number is the low five bits of the rA slot plus the high five of the rB slot shifted up). */
static int new_form_accepted(uint32_t word) {
    if ((word & UINT32_C(0xFC1FFFFF)) == UINT32_C(0x7C0000A6)) return 1;
    if ((word & UINT32_C(0xFC1FFFFF)) == UINT32_C(0x7C000124)) return 1;
    if (word == W_RFI) return 1;
    const uint32_t kind = word & UINT32_C(0xFC0007FF);
    if (kind == UINT32_C(0x7C0002A6) || kind == UINT32_C(0x7C0003A6)) {
        const unsigned number = ((word >> 16) & 31u) | (((word >> 11) & 31u) << 5);
        return number == SPR_SRR0 || number == SPR_SRR1 || number == SPR_DEC;
    }
    return 0;
}

/* A probe word at the end of the preset program: refused words must leave everything unchanged. */
static int probe(uint32_t word, int expect_accept, int opcode_flip) {
    gc_machine *m = NULL; gc_progress pr; observation before, after; uint32_t w[32];
    size_t n = prep(w);
    w[n++] = word;
    CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n - 1) == 0);
    CHECK(observe(m, GC_PROFILE_HOMEBREW_INT, &before) == 0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK);
    CHECK(observe(m, GC_PROFILE_HOMEBREW_INT, &after) == 0);
    if (expect_accept) {
        CHECK(pr.retired == 1 && pr.stop == GC_BUDGET_EXHAUSTED);
    } else if (opcode_flip) {
        /* A flip of the primary opcode can name an older, legitimate instruction; it must still never touch the
         * interrupt state, and when it is refused it must change nothing. */
        CHECK(before.in == after.in);
        if (pr.stop == GC_UNSUPPORTED) CHECK(pr.retired == 0 && same(&before, &after));
    } else {
        CHECK(pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.pc == before.regs.pc && pr.instruction == word);
        CHECK(same(&before, &after));
    }
    gc_destroy(m);
    return 0;
}

static int int_neighbour_refusals(void) {
    const uint32_t words[] = {mfmsr_w[X3], mtmsr_w[X3], mfspr0_w[X3], mfspr1_w[X3], mtspr0_w[X3], mtspr1_w[X3], W_RFI};
    /* Every single-bit flip of every new word (the Rc bit is bit 31, flipped like the rest). */
    for (size_t i = 0; i < COUNT(words); ++i) {
        CHECK(new_form_accepted(words[i]));
        for (unsigned b = 0; b < 32; ++b) {
            const uint32_t w = words[i] ^ (UINT32_C(1) << b);
            CHECK(probe(w, new_form_accepted(w), b >= 26u) == 0);
        }
    }
    /* Every SPR number from 0 to 1023 (ten bits) other than the ones whose forms are accepted and tested
     * elsewhere: LR, CTR, DEC, SRR0, SRR1, and the time-base numbers for mfspr. */
    for (unsigned number = 0; number < 1024u; ++number) {
        const uint32_t field = ((number & 31u) << 5 | (number >> 5)) << 11;
        const int skip_mf = number == SPR_LR || number == SPR_CTR || number == SPR_DEC || number == SPR_SRR0 ||
                            number == SPR_SRR1 || number == SPR_TBL || number == SPR_TBU;
        const int skip_mt = number == SPR_LR || number == SPR_CTR || number == SPR_DEC || number == SPR_SRR0 ||
                            number == SPR_SRR1;
        if (!skip_mf) CHECK(probe(W_MFSPR_BASE | field, 0, 0) == 0);
        if (!skip_mt) CHECK(probe(W_MTSPR_BASE | field, 0, 0) == 0);
    }
    /* The named refusals, asserted again by name: the four SPRG numbers (DEC left this block when the decrementer
     * landed; its accepted forms and sign-bit refusal are int_dec_forms). */
    {
        const unsigned named[] = {SPR_SPRG0, SPR_SPRG1, SPR_SPRG2, SPR_SPRG3};
        for (size_t i = 0; i < COUNT(named); ++i) {
            const uint32_t field = ((named[i] & 31u) << 5 | (named[i] >> 5)) << 11;
            CHECK(probe(W_MFSPR_BASE | field, 0, 0) == 0 && probe(W_MTSPR_BASE | field, 0, 0) == 0);
        }
    }
    return 0;
}

/* The decrementer forms (SPR 22), and the tagged facts of the case below. The case reads DEC back after a write of
 * 0x7FFFFFFF at retired index 2 and a read at retired index 10 (the oracle's closed form), the reset reading, and
 * the sign-bit refusal. */
#define W_MFDEC_R4 UINT32_C(0x7C9602A6) /* ref:w_mfspr_r4_dec */
#define W_MTDEC_R3 UINT32_C(0x7C7603A6) /* ref:w_mtspr_dec_r3 */
#define DEC_RESET UINT32_C(0xFFFFFFFF) /* ref:dec_reset_value */
#define DEC_SIGN UINT32_C(0x80000000) /* ref:dec_sign_bit */
#define DEC_READ_AT_10 UINT32_C(0x7FFFFFFD) /* ref:dec_read_w2147483647_i2_n10 */
static int int_dec_forms(void) {
    gc_machine *m = NULL; gc_progress pr; gc_registers regs; observation before, after; uint32_t w[32], snap[16]; size_t n;
    /* Reset reading: the first instruction reads all ones (time base zero). */
    w[0] = W_MFDEC_R4;
    CHECK(build(w, 1, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, 1) == 0 && regs_of(m, &regs) == 0);
    CHECK(regs.gpr[4] == DEC_RESET);
    gc_destroy(m); m = NULL;
    /* A write of 0x7FFFFFFF at index 2 is read back at index 10 as the closed form, and the forms never touch SRR0/1. */
    n = load32(w, 0, X3, UINT32_C(0x7FFFFFFF));
    w[n++] = W_MTDEC_R3;
    for (unsigned i = 0; i < 7u; ++i) w[n++] = UINT32_C(0x60000000);
    w[n++] = W_MFDEC_R4;
    CHECK(n == 11u && build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && regs_of(m, &regs) == 0);
    CHECK(regs.gpr[4] == DEC_READ_AT_10);
    CHECK(snap_of(m, snap) == 0 && snap[1] == 0 && snap[2] == 0 && snap[0] == MSR_RESET && snap[6] == 0);
    gc_destroy(m); m = NULL;
    /* The sign bit set: refused, sticky, nothing changed, nothing retired. */
    n = load32(w, 0, X3, DEC_SIGN);
    w[n++] = W_MTDEC_R3;
    CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n - 1u) == 0);
    CHECK(observe(m, GC_PROFILE_HOMEBREW_INT, &before) == 0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.instruction == W_MTDEC_R3);
    CHECK(observe(m, GC_PROFILE_HOMEBREW_INT, &after) == 0 && same(&before, &after) && pr.pc == before.regs.pc);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0);
    CHECK(snap_of(m, snap) == 0 && snap[8] == DEC_RESET && snap[9] == 0 && snap[10] == 0 && snap[11] == 0);
    gc_destroy(m);
    return 0;
}

static int int_legacy_form_refusals(void) {
    const uint32_t words[] = {mfmsr_w[X3], mtmsr_w[X3], mfspr0_w[X3], mfspr1_w[X3], mtspr0_w[X3], mtspr1_w[X3], W_RFI,
                              W_MFDEC_R4, W_MTDEC_R3};
    for (size_t f = 0; f < COUNT(words); ++f) {
        for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
            gc_machine *m = NULL; gc_progress pr; observation before, after;
            const uint32_t program[] = {words[f]};
            CHECK(build(program, 1, NULL, 0, legacy_profiles[i], &m));
            CHECK(observe(m, legacy_profiles[i], &before) == 0);
            CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0 && pr.instruction == words[f]);
            CHECK(observe(m, legacy_profiles[i], &after) == 0 && same(&before, &after) && pr.pc == before.regs.pc);
            CHECK(gc_test_int_state_hash(m) == 0 && gc_test_int_set_line(m, 1) == 0);
            gc_destroy(m);
        }
    }
    return 0;
}

/* Negative control (enrolled in the canonical gate): the stored MSR after an EE write is compared with a deliberately
 * wrong expectation, so the process must fail with exit status 42 and exactly the marker line on stderr. */
static int wrong_result(void) {
    gc_machine *m = NULL; uint32_t snap[16], w[8];
    size_t n = load32(w, 0, X3, MSR_EE);
    w[n++] = mtmsr_w[X3];
    active = "wrong_result";
    CHECK(build(w, n, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && run_steps(m, n) == 0 && snap_of(m, snap) == 0);
    ++checks;
    if (snap[0] != MSR_EE + 1u) {
        fprintf(stderr, "EXPECTED_INT_FORMS_WRONG_RESULT observed=%u expected=%u\n", (unsigned)snap[0], (unsigned)(MSR_EE + 1u));
        gc_destroy(m); return 42;
    }
    gc_destroy(m); return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"int_forms_encodings", int_forms_encodings},
        {"int_msr_classes", int_msr_classes},
        {"int_msr_reserved_masked", int_msr_reserved_masked},
        {"int_mtmsr_refused_unchanged", int_mtmsr_refused_unchanged},
        {"int_rfi_masks", int_rfi_masks},
        {"int_spr_srr_roundtrip", int_spr_srr_roundtrip},
        {"int_neighbour_refusals", int_neighbour_refusals},
        {"int_dec_forms", int_dec_forms},
        {"int_legacy_form_refusals", int_legacy_form_refusals},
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
