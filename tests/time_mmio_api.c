/* TIME-01, TIME-02 and MMIO-02 public-API checks for the homebrew-vi-1 profile.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through
 * gc_create_homebrew_ex; no producer, generated header or fixture is needed. The encoder
 * macros follow the PowerPC field layouts and share nothing with src/machine.c. A literal
 * that carries a spec fact is followed by a tag comment of the form ref and an id; one tag
 * per id, and a later plan re-derives every tagged value from the clock definitions and the
 * ISA with tools/time_reference.py. Ticks are model ticks of retired work, never hardware
 * cycles, and no timing accuracy is claimed.
 */
#include "gamecubicle/gamecubicle.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)

/* The published model (model_version 1): K model ticks per retired instruction and one time-base
 * tick per 12 model ticks. Capability sums are the static per-profile sets. */
#define MODEL_K 3u /* ref:time_ticks_per_retired */
#define MODEL_TB_DIVISOR 12u /* ref:time_timebase_divisor */
#define CAPS_SYNTHETIC 7u /* ref:time_caps_synthetic */
#define CAPS_FLAT 1543u /* ref:time_caps_flat */
#define CAPS_VI 7687u /* ref:time_caps_vi */

static unsigned checks;
static const char *active = "time";

/* Instruction encoders: primary opcode in bits 0-5, the standard D, B, I and XFX layouts. */
#define OP_D(op, rt, ra, imm) (((uint32_t)(op) << 26) | ((uint32_t)(rt) << 21) | \
                               ((uint32_t)(ra) << 16) | ((uint32_t)(imm) & UINT32_C(0xffff)))
#define LIS(rt, imm) OP_D(15, rt, 0, imm)
#define ORI(ra, rs, imm) OP_D(24, rs, ra, imm)
#define LWZ(rt, ra, d) OP_D(32, rt, ra, d)
#define BC(bo, bi, disp) ((UINT32_C(16) << 26) | ((uint32_t)(bo) << 21) | ((uint32_t)(bi) << 16) | \
                          ((uint32_t)(disp) & UINT32_C(0xfffc)))
#define BDNZ(disp) BC(16, 0, disp)
#define B(disp) ((UINT32_C(18) << 26) | ((uint32_t)(disp) & UINT32_C(0x03fffffc)))
#define XFX(xo, rt, spr) ((UINT32_C(31) << 26) | ((uint32_t)(rt) << 21) | \
                          (((uint32_t)(spr) & 31u) << 16) | (((uint32_t)(spr) >> 5) << 11) | \
                          ((uint32_t)(xo) << 1))
#define MFSPR(rt, spr) XFX(339, rt, spr)
#define MTSPR(spr, rs) XFX(467, rs, spr)
#define MTCTR(rs) MTSPR(9, rs)

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

/* DOL image of literal words at ENTRY: header (256 bytes, one text section and the entry point)
 * followed by the words. The buffer holds 1024 bytes; at most 64 words. Returns the image size. */
static size_t dol_image(const uint32_t *words, size_t count, uint8_t *bytes) {
    memset(bytes, 0, 1024);
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4);
    put(bytes + 0xe0, ENTRY);
    return 256 + count * 4;
}

/* Homebrew machine from literal words through the options constructor. */
static int build_ex(const uint32_t *words, size_t count, gc_profile_id profile, gc_machine **out) {
    uint8_t bytes[1024];
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    if (!count || count > 64) return 0;
    return gc_create_homebrew_ex(&options, bytes, dol_image(words, count, bytes), out) == GC_OK;
}

/* Any of the three profiles from literal words: synthetic through gc_create, the rest through the
 * options constructor. */
static int build_any(const uint32_t *words, size_t count, gc_profile_id profile, gc_machine **out) {
    uint8_t bytes[256] = {0};
    if (profile != GC_PROFILE_SYNTHETIC) return build_ex(words, count, profile, out);
    if (!count || count > 64) return 0;
    for (size_t i = 0; i < count; ++i) put(bytes + 4 * i, words[i]);
    return gc_create(bytes, count * 4, out) == GC_OK;
}

/* Advance in calls of the given budget until the pc equals the target; total counts retirements. */
static int advance_to(gc_machine *m, uint32_t target, uint32_t budget, uint64_t *total) {
    gc_progress p;
    for (unsigned guard = 0; guard < 2000; ++guard) {
        CHECK(gc_advance(m, budget, &p) == GC_OK);
        *total += p.retired;
        if (p.pc == target) return 0;
        CHECK(p.stop == GC_BUDGET_EXHAUSTED);
    }
    CHECK(0);
    return 1;
}

/* A guest-time output pre-filled with a pattern, so any write is visible byte for byte. */
static void poison(gc_guest_time *t, uint32_t size) {
    memset(t, 0xa5, sizeof(*t));
    t->struct_size = size;
}

/* Time as the caller sees it, from a correctly sized output. */
static int read_time(const gc_machine *m, gc_guest_time *t) {
    memset(t, 0, sizeof(*t)); t->struct_size = (uint32_t)sizeof(*t);
    CHECK(gc_read_guest_time(m, t) == GC_OK);
    return 0;
}

/* TIME-01 and MMIO-02: ids, names, ranges and static capability sets of the three profiles; the new
 * bits exist only on homebrew-vi-1. */
static int time_profile_caps(void) {
    _Static_assert(sizeof(gc_guest_time) == 32, "public guest-time layout changed");
    _Static_assert(GC_CAP_GUEST_TIME == 2048u /* ref:time_cap_guest_time */ &&
                   GC_CAP_MMIO == 4096u /* ref:time_cap_mmio */, "capability bit values changed");
    _Static_assert(GC_MAX_BUDGET == 4096u, "work-call cap changed");
    _Static_assert(GC_PROFILE_SYNTHETIC == 0 && GC_PROFILE_HOMEBREW == 1 && GC_PROFILE_HOMEBREW_VI == 2,
                   "profile ids changed");
    _Static_assert(GC_MEMORY_FAULT == 4, "stop values changed");
    const uint32_t words[] = {B(0)};
    uint8_t bytes[1024];
    const size_t size = dol_image(words, COUNT(words), bytes);
    gc_machine *vi = NULL, *flat = NULL, *syn = NULL, *legacy = NULL;
    gc_profile_info info; uint32_t caps = 0;
    CHECK(build_any(words, COUNT(words), GC_PROFILE_HOMEBREW_VI, &vi));
    CHECK(gc_query_profile(vi, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW_VI);
    CHECK(strcmp(info.name, "homebrew-vi-1") == 0 && strcmp(info.name, GC_HOMEBREW_VI_PROFILE) == 0);
    CHECK(info.ram_base == UINT32_C(0x80000000) && info.ram_size == UINT32_C(0x01800000));
    CHECK(gc_query_capabilities(vi, &caps) == GC_OK && caps == CAPS_VI);
    CHECK(gc_require_capabilities(vi, CAPS_VI) == GC_OK);
    CHECK(gc_require_capabilities(vi, GC_CAP_GUEST_TIME) == GC_OK);
    CHECK(gc_require_capabilities(vi, GC_CAP_MMIO) == GC_OK);
    CHECK(gc_require_capabilities(vi, GC_CAP_VIDEO) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_require_capabilities(vi, GC_CAP_BOOT) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_require_capabilities(vi, UINT32_C(0x80000000)) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_require_capabilities(vi, CAPS_VI | GC_CAP_VIDEO) == GC_UNSUPPORTED_CAPABILITY);

    CHECK(build_any(words, COUNT(words), GC_PROFILE_HOMEBREW, &flat));
    CHECK(gc_query_profile(flat, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW);
    CHECK(strcmp(info.name, "homebrew-flat-mem1-1") == 0 && strcmp(info.name, GC_HOMEBREW_PROFILE) == 0);
    CHECK(gc_query_capabilities(flat, &caps) == GC_OK && caps == CAPS_FLAT);
    CHECK(gc_require_capabilities(flat, CAPS_FLAT) == GC_OK);
    CHECK(gc_require_capabilities(flat, GC_CAP_GUEST_TIME) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_require_capabilities(flat, GC_CAP_MMIO) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_create_homebrew(GC_CONTENT_DOL, bytes, size, &legacy) == GC_OK);
    CHECK(gc_query_profile(legacy, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW);
    CHECK(gc_query_capabilities(legacy, &caps) == GC_OK && caps == CAPS_FLAT);

    CHECK(build_any(words, COUNT(words), GC_PROFILE_SYNTHETIC, &syn));
    CHECK(gc_query_profile(syn, &info) == GC_OK && info.id == GC_PROFILE_SYNTHETIC);
    CHECK(strcmp(info.name, GC_PROFILE) == 0);
    CHECK(gc_query_capabilities(syn, &caps) == GC_OK && caps == CAPS_SYNTHETIC);
    CHECK(gc_require_capabilities(syn, CAPS_SYNTHETIC) == GC_OK);
    CHECK(gc_require_capabilities(syn, GC_CAP_GUEST_TIME) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_require_capabilities(syn, GC_CAP_MMIO) == GC_UNSUPPORTED_CAPABILITY);
    gc_destroy(vi); gc_destroy(flat); gc_destroy(syn); gc_destroy(legacy);
    return 0;
}

/* gc_create_homebrew_ex: every argument error is GC_INVALID_ARGUMENT with *out untouched; a larger
 * struct_size is accepted; content errors keep their statuses; the flat profile through the options
 * form equals gc_create_homebrew; replacement keeps the profile and restarts model time. */
static int time_options_contract(void) {
    uint32_t words[] = {LIS(3, 0), ORI(3, 3, 1000), MTCTR(3), BDNZ(0), B(0)};
    uint8_t bytes[1024];
    const size_t size = dol_image(words, COUNT(words), bytes);
    static int marker;
    gc_machine *const sentinel = (gc_machine *)&marker;
    gc_machine *out = sentinel;
    gc_create_options o = {sizeof(o), 0, GC_PROFILE_HOMEBREW_VI, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(NULL, bytes, size, &out) == GC_INVALID_ARGUMENT && out == sentinel);
    CHECK(gc_create_homebrew_ex(&o, bytes, size, NULL) == GC_INVALID_ARGUMENT);
    for (size_t i = 0; i < 2; ++i) {
        o.struct_size = i ? 0 : sizeof(o) - 1;
        CHECK(gc_create_homebrew_ex(&o, bytes, size, &out) == GC_INVALID_ARGUMENT && out == sentinel);
    }
    o.struct_size = sizeof(o);
    const uint32_t flags[] = {1u, UINT32_C(0x80000000)};
    for (size_t i = 0; i < COUNT(flags); ++i) {
        o.flags = flags[i];
        CHECK(gc_create_homebrew_ex(&o, bytes, size, &out) == GC_INVALID_ARGUMENT && out == sentinel);
    }
    o.flags = 0;
    const int profiles[] = {GC_PROFILE_SYNTHETIC, 3, 99};
    for (size_t i = 0; i < COUNT(profiles); ++i) {
        o.profile = (gc_profile_id)profiles[i];
        CHECK(gc_create_homebrew_ex(&o, bytes, size, &out) == GC_INVALID_ARGUMENT && out == sentinel);
    }
    o.profile = GC_PROFILE_HOMEBREW_VI;
    CHECK(gc_create_homebrew_ex(&o, NULL, size, &out) == GC_INVALID_ARGUMENT && out == sentinel);

    /* A larger struct_size is accepted and the trailing bytes are ignored. */
    struct { gc_create_options options; uint8_t tail[16]; } wide;
    memset(&wide, 0xff, sizeof(wide));
    wide.options = (gc_create_options){sizeof(wide), 0, GC_PROFILE_HOMEBREW_VI, GC_CONTENT_DOL};
    gc_machine *m = NULL; gc_profile_info info; uint32_t caps;
    CHECK(gc_create_homebrew_ex(&wide.options, bytes, size, &m) == GC_OK && m);
    CHECK(gc_query_profile(m, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW_VI);
    gc_destroy(m); m = NULL;

    /* Content errors keep their statuses and leave *out untouched. */
    o.format = (gc_content_format)99;
    CHECK(gc_create_homebrew_ex(&o, bytes, size, &out) == GC_UNSUPPORTED_CONTENT && out == sentinel);
    o.format = GC_CONTENT_DOL;
    uint8_t zeros[16] = {0};
    CHECK(gc_create_homebrew_ex(&o, zeros, 0, &out) == GC_MALFORMED_CONTENT && out == sentinel);
    CHECK(gc_create_homebrew_ex(&o, zeros, sizeof(zeros), &out) == GC_MALFORMED_CONTENT && out == sentinel);

    /* The flat profile through the options form is gc_create_homebrew. */
    gc_machine *flat = NULL, *legacy = NULL;
    gc_registers a, b; gc_progress pa, pb;
    o.profile = GC_PROFILE_HOMEBREW;
    CHECK(gc_create_homebrew_ex(&o, bytes, size, &flat) == GC_OK);
    CHECK(gc_create_homebrew(GC_CONTENT_DOL, bytes, size, &legacy) == GC_OK);
    CHECK(gc_query_profile(flat, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW &&
          strcmp(info.name, "homebrew-flat-mem1-1") == 0);
    CHECK(gc_query_capabilities(flat, &caps) == GC_OK && caps == CAPS_FLAT);
    CHECK(gc_advance(flat, 3000, &pa) == GC_OK && gc_advance(legacy, 3000, &pb) == GC_OK);
    CHECK(pa.retired == 3000 && pa.retired == pb.retired && pa.stop == pb.stop && pa.pc == pb.pc);
    CHECK(gc_read_registers(flat, &a) == GC_OK && gc_read_registers(legacy, &b) == GC_OK);
    CHECK(memcmp(&a, &b, sizeof(a)) == 0 && a.gpr[3] == 1000u && a.pc == ENTRY + 16u);

    /* gc_load is synthetic-only; gc_load_homebrew replaces content on the VI profile, keeps its
     * profile and capabilities and restarts model time. */
    const uint8_t image[4] = {0, 0, 0, 0};
    gc_guest_time t;
    o.profile = GC_PROFILE_HOMEBREW_VI;
    CHECK(gc_create_homebrew_ex(&o, bytes, size, &m) == GC_OK);
    CHECK(gc_load(m, image, sizeof(image)) == GC_UNSUPPORTED_CONTENT);
    CHECK(gc_advance(m, 3000, &pa) == GC_OK && pa.retired == 3000);
    RUN(read_time(m, &t));
    CHECK(t.ticks == MODEL_K * 3000u);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, size) == GC_OK);
    CHECK(gc_query_profile(m, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW_VI &&
          strcmp(info.name, "homebrew-vi-1") == 0);
    CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == CAPS_VI);
    RUN(read_time(m, &t));
    CHECK(t.ticks == 0 && t.timebase == 0);
    CHECK(gc_read_registers(m, &a) == GC_OK && a.pc == ENTRY && a.gpr[3] == 0);
    CHECK(gc_load_homebrew(m, (gc_content_format)99, bytes, size) == GC_UNSUPPORTED_CONTENT);
    gc_destroy(m); gc_destroy(flat); gc_destroy(legacy);
    return 0;
}

/* TIME-01: the guest-time inspector. The first block is the tracer vector: one VI-profile guest
 * reads TBL through the new constructor, the core decode and gc_read_guest_time. The burner counts
 * CTR down from n, so the mfspr is instruction index n + 3 and TBL = floor(K * (n + 3) / 12) =
 * (n + 3) / 4. */
static int time_guest_time(void) {
    const uint32_t n = 1000003u;
    const uint32_t words[] = {
        LIS(3, n >> 16), ORI(3, 3, n & UINT32_C(0xffff)), MTCTR(3), BDNZ(0),
        MFSPR(4, 268), B(0)
    };
    gc_machine *m = NULL; gc_registers r; gc_guest_time t;
    uint64_t total = 0;
    CHECK(build_ex(words, COUNT(words), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(advance_to(m, ENTRY + 4u * 5u, 4096, &total));
    CHECK(gc_read_registers(m, &r) == GC_OK);
    CHECK(r.gpr[4] == 250001u /* ref:time_burner_tbl */);
    RUN(read_time(m, &t));
    CHECK(t.struct_size == 32u /* ref:time_struct_size */);
    CHECK(t.ticks_per_second == 486000000u /* ref:time_ticks_per_second */);
    CHECK(t.ticks_per_retired == MODEL_K);
    CHECK(t.model_version == 1u /* ref:time_model_version */);
    CHECK(t.ticks == MODEL_K * total);
    CHECK(t.timebase == t.ticks / MODEL_TB_DIVISOR);
    gc_destroy(m);

    /* Argument errors, and the capability refusal that precedes the size check. */
    const uint32_t spin[] = {B(0)};
    gc_machine *vi = NULL, *flat = NULL, *syn = NULL;
    gc_guest_time out, copy;
    CHECK(build_any(spin, COUNT(spin), GC_PROFILE_HOMEBREW_VI, &vi));
    CHECK(build_any(spin, COUNT(spin), GC_PROFILE_HOMEBREW, &flat));
    CHECK(build_any(spin, COUNT(spin), GC_PROFILE_SYNTHETIC, &syn));
    poison(&out, (uint32_t)sizeof(out)); copy = out;
    CHECK(gc_read_guest_time(NULL, &out) == GC_INVALID_ARGUMENT && memcmp(&out, &copy, sizeof(out)) == 0);
    CHECK(gc_read_guest_time(vi, NULL) == GC_INVALID_ARGUMENT);
    const uint32_t small[] = {31u, 0u};
    for (size_t i = 0; i < COUNT(small); ++i) {
        poison(&out, small[i]); copy = out;
        CHECK(gc_read_guest_time(vi, &out) == GC_INVALID_ARGUMENT && memcmp(&out, &copy, sizeof(out)) == 0);
    }
    gc_machine *const unsupported[] = {flat, syn};
    const uint32_t sizes[] = {0u, 31u, 32u};
    for (size_t i = 0; i < COUNT(unsupported); ++i)
        for (size_t j = 0; j < COUNT(sizes); ++j) {
            poison(&out, sizes[j]); copy = out;
            CHECK(gc_read_guest_time(unsupported[i], &out) == GC_UNSUPPORTED_CAPABILITY &&
                  memcmp(&out, &copy, sizeof(out)) == 0);
        }
    gc_destroy(vi); gc_destroy(flat); gc_destroy(syn);

    /* Zero at creation and after reset; K ticks per retirement whatever the call split. */
    gc_progress p;
    CHECK(build_ex(spin, COUNT(spin), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(read_time(m, &t));
    CHECK(t.ticks == 0 && t.timebase == 0);
    const uint32_t budgets[] = {1u, 17u, 4096u};
    uint64_t retired = 0;
    for (size_t i = 0; i < COUNT(budgets); ++i) {
        CHECK(gc_advance(m, budgets[i], &p) == GC_OK && p.retired == budgets[i]);
        retired += p.retired;
        RUN(read_time(m, &t));
        CHECK(t.ticks == MODEL_K * retired && t.timebase == t.ticks / MODEL_TB_DIVISOR);
    }
    CHECK(gc_advance(m, 0, &p) == GC_OK && p.retired == 0);
    RUN(read_time(m, &t));
    CHECK(t.ticks == MODEL_K * retired);
    CHECK(gc_reset(m) == GC_OK);
    RUN(read_time(m, &t));
    CHECK(t.ticks == 0 && t.timebase == 0);
    gc_destroy(m);

    /* A refused or faulting word adds no model time and sticky calls add none either. A zero word
     * is refused (GC_UNSUPPORTED); a load from address 0 is a memory fault. */
    const uint32_t refused[] = {ORI(3, 3, 0), 0u};
    const uint32_t faulting[] = {ORI(3, 3, 0), LWZ(4, 0, 0)};
    const uint32_t *const programs[] = {refused, faulting};
    const gc_stop stops[] = {GC_UNSUPPORTED, GC_MEMORY_FAULT};
    for (size_t i = 0; i < COUNT(programs); ++i) {
        CHECK(build_ex(programs[i], 2, GC_PROFILE_HOMEBREW_VI, &m));
        CHECK(gc_advance(m, 10, &p) == GC_OK && p.retired == 1 && p.stop == stops[i]);
        RUN(read_time(m, &t));
        CHECK(t.ticks == MODEL_K && t.timebase == 0);
        for (unsigned call = 0; call < 3; ++call) {
            CHECK(gc_advance(m, call ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == stops[i]);
            RUN(read_time(m, &t));
            CHECK(t.ticks == MODEL_K);
        }
        CHECK(gc_reset(m) == GC_OK);
        RUN(read_time(m, &t));
        CHECK(t.ticks == 0);
        CHECK(gc_advance(m, 10, &p) == GC_OK && p.retired == 1);
        RUN(read_time(m, &t));
        CHECK(t.ticks == MODEL_K);
        gc_destroy(m);
    }
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"time_profile_caps", time_profile_caps},
        {"time_options_contract", time_options_contract},
        {"time_guest_time", time_guest_time},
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
