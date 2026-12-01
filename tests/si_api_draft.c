/* SI-01 public-API checks for the homebrew-si-1 profile: the SI register file at 0xCC006400 behind the
 * input-gated region row, reached by aligned 32-bit accesses only.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through
 * gc_create_homebrew_ex; no producer, generated header or fixture is needed. The encoder macros follow
 * the PowerPC field layouts and share nothing with src/. The two private seams (a host pad store and a
 * state hash, plus a poll instant) come from src/test_si.h and exist only in the allocation-test
 * variant of the library, which this test links without defining its allocation macro.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word
 * ref, a colon and an id, with one tag per id. Each guest word row is a name string followed by a braced word list and is
 * checked as a whole. tools/si_reference.py derives every tagged value and every row from the SI tables
 * (register map, bit fields, write rules) with its own register-level model, never from emulator output;
 * it shares no code with src/ and never runs the emulator. When a derived value and a literal disagree,
 * find which one is wrong from the tables; do not edit either side to match the other. The command lines
 *
 *     python3 -I tools/si_reference.py --check tests/si_api.c
 *     python3 -I tools/si_reference.py --self-test
 *
 * Every rule here is spec-derived, hardware-unverified; this proves rule-following, not hardware accuracy.
 */
#include "gamecubicle/gamecubicle.h"
#include "test_si.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Private allocation-test hooks of the library variant (their header refuses to compile without the
 * allocation macro, so the three prototypes are repeated here). */
int gc_test_alloc_fail_at(unsigned index);
size_t gc_test_alloc_attempts(void);
size_t gc_test_alloc_outstanding(void);

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)
#define TRACE_BASE UINT32_C(0x80002000)
#define WINDOW_BYTES 0x1200u

static unsigned checks;
static const char *active = "si";

/* Capability sums (static per profile) and the address facts of the SI block. */
#define CAPS_SYNTHETIC 7u /* ref:caps_synthetic */
#define CAPS_FLAT 1543u /* ref:caps_flat */
#define CAPS_VI 7719u /* ref:caps_vi */
#define CAPS_SI 7735u /* ref:caps_si */
#define SI_BASE UINT32_C(0xCC006400) /* ref:si_base */
#define VI_BASE UINT32_C(0xCC002000) /* ref:vi_base_addr */
#define OFF_SIPOLL UINT32_C(0x00000030) /* ref:off_sipoll */
#define MASK_SIPOLL UINT32_C(0x03FFFFFF) /* ref:mask_sipoll */

/* Instruction encoders: primary opcode in bits 0-5, the standard D, X and XFX layouts. */
#define OP_D(op, rt, ra, imm) (((uint32_t)(op) << 26) | ((uint32_t)(rt) << 21) | \
                               ((uint32_t)(ra) << 16) | ((uint32_t)(imm) & UINT32_C(0xffff)))
#define LIS(rt, imm) OP_D(15, rt, 0, imm)
#define ORI(ra, rs, imm) OP_D(24, rs, ra, imm)
#define LWZ(rt, ra, d) OP_D(32, rt, ra, d)
#define LHZ(rt, ra, d) OP_D(40, rt, ra, d)
#define STH(rs, ra, d) OP_D(44, rs, ra, d)
#define STB(rs, ra, d) OP_D(38, rs, ra, d)
#define STW(rs, ra, d) OP_D(36, rs, ra, d)
#define STWU(rs, ra, d) OP_D(37, rs, ra, d)
#define CMPWI(ra, imm) OP_D(11, 0, ra, imm)
#define X31(xo, rt, ra, rb) ((UINT32_C(31) << 26) | ((uint32_t)(rt) << 21) | ((uint32_t)(ra) << 16) | \
                             ((uint32_t)(rb) << 11) | ((uint32_t)(xo) << 1))
#define LWZX(rt, ra, rb) X31(23, rt, ra, rb)
#define LWZUX(rt, ra, rb) X31(55, rt, ra, rb)
#define STBX(rs, ra, rb) X31(215, rs, ra, rb)
#define DCBF(ra, rb) X31(86, 0, ra, rb)
#define BLR UINT32_C(0x4e800020)
#define B_SELF UINT32_C(0x48000000)
#define LADDR(rt, a) LIS(rt, (a) >> 16), ORI(rt, rt, (a) & UINT32_C(0xffff))
#define XFX(xo, rt, spr) ((UINT32_C(31) << 26) | ((uint32_t)(rt) << 21) | \
                          (((uint32_t)(spr) & 31u) << 16) | (((uint32_t)(spr) >> 5) << 11) | \
                          ((uint32_t)(xo) << 1))
#define MTLR(rs) XFX(467, rs, 8)
#define MTCTR(rs) XFX(467, rs, 9)

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}
static uint32_t get(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | (uint32_t)p[3];
}

#define IMAGE_BYTES 2048u
#define MAX_WORDS ((IMAGE_BYTES - 256u) / 4u)
/* DOL image of literal words at ENTRY: header (256 bytes, one text section and the entry point)
 * followed by the words. Returns the image size. */
static size_t dol_image(const uint32_t *words, size_t count, uint8_t *bytes) {
    memset(bytes, 0, IMAGE_BYTES);
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4);
    put(bytes + 0xe0, ENTRY);
    return 256 + count * 4;
}

/* Any of the four profiles from literal words: synthetic through gc_create, the rest through the
 * options constructor. */
static int build(const uint32_t *words, size_t count, gc_profile_id profile, gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    if (!count || count > MAX_WORDS) return 0;
    if (profile == GC_PROFILE_SYNTHETIC) {
        uint8_t small[256] = {0};
        if (count > 64) return 0;
        for (size_t i = 0; i < count; ++i) put(small + 4 * i, words[i]);
        return gc_create(small, count * 4, out) == GC_OK;
    }
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, bytes, dol_image(words, count, bytes), out) == GC_OK;
}

static const gc_profile_id all_profiles[] = {GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI,
                                             GC_PROFILE_HOMEBREW_SI};

static const uint8_t axes_a[6] = {0x10, 0x20, 0x30, 0x40, 0x50, 0x60};
static const uint8_t axes_b[6] = {0xFF, 0x00, 0x7F, 0x81, 0xFF, 0x00};

/* Everything a refused access must leave alone: registers (including CR and PC), LR, CTR, the model
 * time where the profile has one, a RAM window and the SI state hash (0 on a profile without input). */
struct snapshot {
    gc_registers registers; uint32_t lr, ctr; uint64_t ticks; uint64_t hash; uint8_t ram[WINDOW_BYTES];
};

static int take_snapshot(gc_machine *m, struct snapshot *s) {
    gc_control_registers lr; gc_count_registers ctr; gc_guest_time t; uint32_t caps;
    CHECK(gc_read_registers(m, &s->registers) == GC_OK && gc_read_control_registers(m, &lr) == GC_OK &&
          gc_read_count_registers(m, &ctr) == GC_OK && gc_query_capabilities(m, &caps) == GC_OK);
    s->lr = lr.lr; s->ctr = ctr.ctr; s->ticks = 0;
    if (caps & GC_CAP_GUEST_TIME) {
        memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK);
        s->ticks = t.ticks;
    }
    s->hash = gc_test_si_state_hash(m);
    CHECK(gc_read_memory(m, TRACE_BASE, s->ram, WINDOW_BYTES) == GC_OK);
    return 0;
}

static int snapshot_equals(gc_machine *m, const struct snapshot *want) {
    static struct snapshot now;
    RUN(take_snapshot(m, &now));
    CHECK(memcmp(&now.registers, &want->registers, sizeof(now.registers)) == 0);
    CHECK(now.lr == want->lr && now.ctr == want->ctr && now.ticks == want->ticks && now.hash == want->hash);
    CHECK(memcmp(now.ram, want->ram, WINDOW_BYTES) == 0);
    return 0;
}

/* The load and store forms a data fault is injected into: r3 holds the data, r4 the base (eight below
 * the target address), r5 the load destination and r6 the index (8), so every form addresses the target
 * and the update forms would visibly change r4. Byte loads are not implemented, so width 1 is stores only. */
static const struct access_form { uint32_t word; unsigned width; } access_forms[] = {
    {LWZ(5, 4, 8), 4}, {LWZX(5, 4, 6), 4}, {LWZUX(5, 4, 6), 4}, {LHZ(5, 4, 8), 2},
    {STW(3, 4, 8), 4}, {STWU(3, 4, 8), 4}, {STH(3, 4, 8), 2}, {STB(3, 4, 8), 1}, {STBX(3, 4, 6), 1},
};

#define POISON_DATA UINT32_C(0xdeadbeef)
#define POISON_DEST UINT32_C(0x0badf00d)

/* A word that must fault, run after a set-up that makes the data, base, destination and index
 * registers, CR, LR and CTR nonzero. With dirty set (homebrew-si-1 only) the set-up also stores into
 * SIPOLL, OUTBUF0 and the first SIBUF word, and the host side stores a pad and polls an empty port, so
 * the SI state hash is far from its reset value. Nothing retires, the stop and word are recorded,
 * everything in the snapshot is unchanged, the fault is sticky, and the same holds after gc_reset. */
static int fault_access(gc_profile_id profile, uint32_t address, uint32_t word, int dirty) {
    uint32_t words[24];
    size_t n = 0;
    const uint32_t head[] = {LADDR(3, POISON_DATA), LADDR(4, address - 8u), LADDR(5, POISON_DEST), ORI(6, 6, 8),
                             MTLR(3), MTCTR(4), CMPWI(3, 0)};
    memcpy(words, head, sizeof(head)); n = COUNT(head);
    if (dirty) {
        const uint32_t more[] = {LADDR(7, SI_BASE), STW(3, 7, OFF_SIPOLL), STW(3, 7, 0), STW(3, 7, 0x80)};
        memcpy(words + n, more, sizeof(more)); n += COUNT(more);
    }
    words[n++] = word;
    const size_t setup = n - 1u;
    const uint32_t pc = ENTRY + 4u * (uint32_t)setup;
    gc_machine *m = NULL; gc_progress p; struct snapshot before, pad_only;
    CHECK(build(words, n, profile, &m));
    if (dirty) CHECK(gc_test_si_set_pad(m, 0, 1, 0x1F7F, axes_a) && gc_test_si_set_pad(m, 2, 1, 0, axes_b));
    RUN(take_snapshot(m, &pad_only));
    for (unsigned round = 0; round < 2; ++round) {
        CHECK(gc_advance(m, (uint32_t)setup, &p) == GC_OK && p.retired == setup && p.stop == GC_BUDGET_EXHAUSTED);
        if (dirty) CHECK(gc_test_si_poll(m, 1));
        if (!round) {
            RUN(take_snapshot(m, &before));
            CHECK(before.registers.cr != 0 && before.lr != 0 && before.ctr != 0 && before.registers.pc == pc);
            CHECK(!dirty || before.hash != pad_only.hash);
        } else {
            RUN(snapshot_equals(m, &before));
        }
        for (unsigned pass = 0; pass < 2; ++pass) {
            CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_MEMORY_FAULT &&
                  p.pc == pc && p.instruction == word);
            RUN(snapshot_equals(m, &before));
        }
        CHECK(gc_reset(m) == GC_OK);
        CHECK(gc_test_si_state_hash(m) == pad_only.hash); /* guest state reset, the host store kept */
    }
    gc_destroy(m);
    return 0;
}

/* An instruction fetch from the target (reached by blr) ends in GC_FETCH_FAULT with instruction 0 and the
 * program counter at the target; nothing else changes. */
static int fetch_fault(gc_profile_id profile, uint32_t target) {
    const uint32_t words[] = {LADDR(3, target), MTLR(3), BLR};
    gc_machine *m = NULL; gc_progress p; struct snapshot before;
    CHECK(build(words, COUNT(words), profile, &m));
    CHECK(gc_advance(m, 4, &p) == GC_OK && p.retired == 4 && p.stop == GC_BUDGET_EXHAUSTED && p.pc == target);
    RUN(take_snapshot(m, &before));
    for (unsigned pass = 0; pass < 2; ++pass) {
        CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_FETCH_FAULT &&
              p.pc == target && p.instruction == 0);
        RUN(snapshot_equals(m, &before));
    }
    gc_destroy(m);
    return 0;
}

/* si_profile_caps: the profile row, its static capability sum, the INPUT requirement and the allocation
 * count (embedded SI state adds none). */
static int si_profile_caps(void) {
    const uint32_t words[] = {B_SELF};
    const uint32_t want[] = {CAPS_SYNTHETIC, CAPS_FLAT, CAPS_VI, CAPS_SI};
    for (size_t i = 0; i < COUNT(all_profiles); ++i) {
        gc_machine *m = NULL; uint32_t caps = 0;
        CHECK(build(words, COUNT(words), all_profiles[i], &m));
        CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == want[i]);
        CHECK(gc_require_capabilities(m, GC_CAP_INPUT) == (all_profiles[i] == GC_PROFILE_HOMEBREW_SI ? GC_OK : GC_UNSUPPORTED_CAPABILITY));
        CHECK(gc_require_capabilities(m, 0) == GC_OK);
        /* The state hash seam is live only where the input flag is set. */
        CHECK((gc_test_si_state_hash(m) != 0) == (all_profiles[i] == GC_PROFILE_HOMEBREW_SI));
        gc_destroy(m);
    }
    CHECK(gc_test_si_state_hash(NULL) == 0);

    gc_machine *m = NULL; gc_profile_info info; gc_progress p;
    CHECK(gc_test_alloc_fail_at(0) == 1);
    CHECK(build(words, COUNT(words), GC_PROFILE_HOMEBREW_SI, &m));
    CHECK(gc_test_alloc_attempts() == 4u); /* the same four attempts as homebrew-vi-1 */
    CHECK(gc_query_profile(m, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW_SI &&
          strcmp(info.name, GC_HOMEBREW_SI_PROFILE) == 0 && strcmp(info.name, "homebrew-si-1") == 0);
    const size_t outstanding = gc_test_alloc_outstanding();
    CHECK(gc_advance(m, 1000, &p) == GC_OK && gc_reset(m) == GC_OK && gc_advance(m, 1000, &p) == GC_OK);
    CHECK(gc_test_alloc_attempts() == 4u && gc_test_alloc_outstanding() == outstanding); /* running allocates nothing */
    gc_destroy(m);
    CHECK(gc_test_alloc_outstanding() == 0);

    /* A failure at each of the four attempts leaves no output and nothing outstanding. */
    for (unsigned at = 1; at <= 4; ++at) {
        m = NULL;
        CHECK(gc_test_alloc_fail_at(at) == 1);
        CHECK(!build(words, COUNT(words), GC_PROFILE_HOMEBREW_SI, &m) && m == NULL);
        CHECK(gc_test_alloc_outstanding() == 0);
    }
    CHECK(gc_test_alloc_fail_at(0) == 1);
    return 0;
}

/* si_region_seam: SIPOLL round-trips on homebrew-si-1 and faults at the same address on homebrew-vi-1
 * with nothing changed, while the video-interface block behaves identically on both profiles. */
static int si_region_seam(void) {
    const uint32_t seam[] = {
        LADDR(3, SI_BASE), LADDR(6, TRACE_BASE), LADDR(4, UINT32_C(0xFFFFFFFF)),
        STW(4, 3, OFF_SIPOLL), LWZ(5, 3, OFF_SIPOLL), STW(5, 6, 0), B_SELF,
    };
    gc_machine *m = NULL; gc_progress p; uint8_t trace[4];
    CHECK(build(seam, COUNT(seam), GC_PROFILE_HOMEBREW_SI, &m));
    CHECK(gc_advance(m, 9, &p) == GC_OK && p.retired == 9 && p.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_memory(m, TRACE_BASE, trace, 4) == GC_OK && get(trace) == MASK_SIPOLL);
    gc_destroy(m);

    /* The same words on homebrew-vi-1: the first SI access faults and nothing moves (the window refuses
     * the SI block without the input flag). */
    struct snapshot before;
    CHECK(build(seam, COUNT(seam), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_advance(m, 6, &p) == GC_OK && p.retired == 6 && p.stop == GC_BUDGET_EXHAUSTED);
    RUN(take_snapshot(m, &before));
    for (unsigned pass = 0; pass < 2; ++pass) {
        CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_MEMORY_FAULT &&
              p.instruction == STW(4, 3, OFF_SIPOLL));
        RUN(snapshot_equals(m, &before));
    }
    gc_destroy(m);
    for (size_t j = 0; j < COUNT(access_forms); ++j) {
        RUN(fault_access(GC_PROFILE_HOMEBREW_VI, SI_BASE, access_forms[j].word, 0));
        RUN(fault_access(GC_PROFILE_HOMEBREW, SI_BASE, access_forms[j].word, 0));
    }
    RUN(fetch_fault(GC_PROFILE_HOMEBREW_VI, SI_BASE));

    /* The VI block: half and word loads and stores, the beam registers included, give the same trace, the
     * same registers and the same model time on both profiles. */
    const uint32_t vi[] = {
        LADDR(3, VI_BASE), LADDR(6, TRACE_BASE), LADDR(4, UINT32_C(0x12345678)),
        LHZ(5, 3, 0x00), STW(5, 6, 0), LWZ(5, 3, 0x00), STW(5, 6, 4),
        STH(4, 3, 0x02), LWZ(5, 3, 0x00), STW(5, 6, 8),
        STW(4, 3, 0x04), LWZ(5, 3, 0x04), STW(5, 6, 12),
        LHZ(5, 3, 0x2C), STW(5, 6, 16), LWZ(5, 3, 0x2C), STW(5, 6, 20), B_SELF,
    };
    uint8_t first[24], second[24];
    struct snapshot a, b;
    for (unsigned side = 0; side < 2; ++side) {
        CHECK(build(vi, COUNT(vi), side ? GC_PROFILE_HOMEBREW_SI : GC_PROFILE_HOMEBREW_VI, &m));
        CHECK(gc_advance(m, COUNT(vi) - 1u, &p) == GC_OK && p.retired == COUNT(vi) - 1u && p.stop == GC_BUDGET_EXHAUSTED);
        CHECK(gc_read_memory(m, TRACE_BASE, side ? second : first, 24) == GC_OK);
        RUN(take_snapshot(m, side ? &b : &a));
        gc_destroy(m);
    }
    CHECK(memcmp(first, second, sizeof(first)) == 0);
    CHECK(memcmp(&a.registers, &b.registers, sizeof(a.registers)) == 0 && a.ticks == b.ticks && a.ticks != 0);
    CHECK(memcmp(a.ram, b.ram, WINDOW_BYTES) == 0);
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"si_profile_caps", si_profile_caps},
        {"si_region_seam", si_region_seam},
    };
    (void)argv;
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
