/* TIME-01, TIME-02, MMIO-01, MMIO-02, VI-01 and VI-02 public-API checks for the homebrew-vi-1 profile.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through
 * gc_create_homebrew_ex; no producer, generated header or fixture is needed. The encoder
 * macros follow the PowerPC field layouts and share nothing with src/machine.c. Ticks are
 * model ticks of retired work, never hardware cycles, and no timing accuracy is claimed.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of
 * the word ref, a colon and an id, with one tag per id. tools/time_reference.py derives every
 * tagged value from the NTSC broadcast standard (exact rationals), the PowerPC instruction
 * field layouts, the documented VI register layouts and the project's polled-timing rules,
 * never from emulator output; it shares no code with src/ and never runs the emulator. When
 * a derived value and a literal disagree, find which one is wrong from those sources; do not
 * edit either side to match the other. The two command lines are
 *
 *     python3 -I tools/time_reference.py --check tests/time_mmio_api.c
 *     python3 -I tools/time_reference.py --self-test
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
#define CAPS_VI 7719u /* ref:time_caps_vi */

/* The address map of the windowed profile (project-defined, hardware-unverified): the cached and
 * uncached windows alias the same 24 MiB of RAM, and the hardware window holds only the VI block. */
#define CACHED_BASE UINT32_C(0x80000000) /* ref:win_cached_base */
#define UNCACHED_BASE UINT32_C(0xC0000000) /* ref:win_uncached_base */
#define HW_BASE UINT32_C(0xCC000000) /* ref:win_hw_base */
#define VI_BASE UINT32_C(0xCC002000) /* ref:win_vi_base */
#define RAM_BYTES UINT32_C(0x01800000) /* ref:win_ram_size */

static unsigned checks;
static const char *active = "time";

/* Instruction encoders: primary opcode in bits 0-5, the standard D, B, I and XFX layouts. */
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
#define ADDI(rt, ra, imm) OP_D(14, rt, ra, imm)
#define ANDI_(ra, rs, imm) OP_D(28, rs, ra, imm)
#define CMPLWI(ra, imm) OP_D(10, 0, ra, imm)
#define OR(ra, rs, rb) X31(444, rs, ra, rb)
#define X31(xo, rt, ra, rb) ((UINT32_C(31) << 26) | ((uint32_t)(rt) << 21) | ((uint32_t)(ra) << 16) | \
                             ((uint32_t)(rb) << 11) | ((uint32_t)(xo) << 1))
#define LWZX(rt, ra, rb) X31(23, rt, ra, rb)
#define LWZUX(rt, ra, rb) X31(55, rt, ra, rb)
#define STBX(rs, ra, rb) X31(215, rs, ra, rb)
#define DCBF(ra, rb) X31(86, 0, ra, rb)
#define BLR UINT32_C(0x4e800020)
/* Load a 32-bit constant: two words (lis, ori), usable inside a word-array initializer. */
#define LADDR(rt, a) LIS(rt, (a) >> 16), ORI(rt, rt, (a) & UINT32_C(0xffff))
#define BC(bo, bi, disp) ((UINT32_C(16) << 26) | ((uint32_t)(bo) << 21) | ((uint32_t)(bi) << 16) | \
                          ((uint32_t)(disp) & UINT32_C(0xfffc)))
#define BDNZ(disp) BC(16, 0, disp)
#define BLT(disp) BC(12, 0, disp)
#define BGE(disp) BC(4, 0, disp)
#define BEQ(disp) BC(12, 2, disp)
#define B(disp) ((UINT32_C(18) << 26) | ((uint32_t)(disp) & UINT32_C(0x03fffffc)))
#define XFX(xo, rt, spr) ((UINT32_C(31) << 26) | ((uint32_t)(rt) << 21) | \
                          (((uint32_t)(spr) & 31u) << 16) | (((uint32_t)(spr) >> 5) << 11) | \
                          ((uint32_t)(xo) << 1))
#define MFSPR(rt, spr) XFX(339, rt, spr)
#define MFTB(rt, tbr) XFX(371, rt, tbr)
#define MTSPR(spr, rs) XFX(467, rs, spr)
#define MFLR(rt) MFSPR(rt, 8)
#define MTLR(rs) MTSPR(8, rs)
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

/* TIME-01 and MMIO-02: ids, names, ranges and static capability sets of the time/MMIO profiles. */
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
    CHECK(info.ram_base == UINT32_C(0x80000000) /* ref:time_info_ram_base */ &&
          info.ram_size == UINT32_C(0x01800000) /* ref:time_info_ram_size */);
    CHECK(gc_query_capabilities(vi, &caps) == GC_OK && caps == CAPS_VI);
    CHECK(gc_require_capabilities(vi, CAPS_VI) == GC_OK);
    CHECK(gc_require_capabilities(vi, GC_CAP_GUEST_TIME) == GC_OK);
    CHECK(gc_require_capabilities(vi, GC_CAP_MMIO) == GC_OK);
    CHECK(gc_require_capabilities(vi, GC_CAP_VIDEO) == GC_OK);
    CHECK(gc_require_capabilities(vi, GC_CAP_BOOT) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_require_capabilities(vi, UINT32_C(0x80000000)) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_require_capabilities(vi, CAPS_VI | UINT32_C(0x80000000)) == GC_UNSUPPORTED_CAPABILITY);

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
    gc_machine *audio = NULL;
    const gc_create_options audio_options = {sizeof(audio_options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&audio_options, bytes, size, &audio) == GC_OK && audio);
    CHECK(gc_query_profile(audio, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW_AUDIO &&
          strcmp(info.name, "homebrew-audio-1") == 0);
    CHECK(gc_query_capabilities(audio, &caps) == GC_OK && caps == 15991u);
    gc_destroy(audio);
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
    const int profiles[] = {GC_PROFILE_SYNTHETIC, 99};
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
    const uint32_t n = 1000003u /* ref:time_burner_n */;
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

/* RAM equals the loaded words at ENTRY and zero elsewhere. full scans all of RAM in 64 KiB chunks;
 * otherwise only the first chunk (which holds the words) and the last chunk are compared. */
static int ram_is_image(gc_machine *m, const uint32_t *words, size_t count, int full) {
    static uint8_t actual[65536], expected[65536];
    const uint32_t chunk = (uint32_t)sizeof(actual);
    for (uint32_t offset = 0; offset < GC_HOMEBREW_RAM_SIZE; offset += chunk) {
        if (!full && offset && offset + chunk < GC_HOMEBREW_RAM_SIZE) continue;
        CHECK(gc_read_memory(m, GC_HOMEBREW_RAM_BASE + offset, actual, chunk) == GC_OK);
        memset(expected, 0, chunk);
        if (!offset)
            for (size_t i = 0; i < count; ++i) put(expected + (ENTRY - GC_HOMEBREW_RAM_BASE) + 4 * i, words[i]);
        CHECK(memcmp(actual, expected, chunk) == 0);
    }
    return 0;
}

static int registers_equal(gc_machine *m, const gc_registers *want) {
    gc_registers r; gc_control_registers lr; gc_count_registers ctr;
    CHECK(gc_read_registers(m, &r) == GC_OK && gc_read_control_registers(m, &lr) == GC_OK &&
          gc_read_count_registers(m, &ctr) == GC_OK);
    CHECK(memcmp(&r, want, sizeof(r)) == 0 && lr.lr == 0 && ctr.ctr == 0);
    return 0;
}

/* A word the profile must refuse after two set-up instructions: nothing retires, the word is
 * recorded, registers, LR, CTR, RAM and (on the timed profile) model time are unchanged, the refusal
 * is sticky on repeat calls, and the same holds after gc_reset. */
static int refuse(uint32_t word, gc_profile_id profile) {
    const uint32_t sentinel = UINT32_C(0xdeadbeef);
    const uint32_t words[] = {LIS(3, sentinel >> 16), ORI(3, 3, sentinel & UINT32_C(0xffff)), word};
    const uint32_t pc = ENTRY + 8u;
    gc_machine *m = NULL; gc_progress p; gc_registers before; gc_guest_time t;
    const int timed = profile == GC_PROFILE_HOMEBREW_VI;
    CHECK(build_any(words, COUNT(words), profile, &m));
    CHECK(gc_advance(m, 2, &p) == GC_OK && p.retired == 2 && p.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &before) == GC_OK && before.gpr[3] == sentinel && before.pc == pc);
    for (unsigned pass = 0; pass < 2; ++pass) {
        CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_UNSUPPORTED &&
              p.pc == pc && p.instruction == word);
        RUN(registers_equal(m, &before));
        RUN(ram_is_image(m, words, COUNT(words), !pass));
        if (timed) { RUN(read_time(m, &t)); CHECK(t.ticks == 2u * MODEL_K); }
    }
    CHECK(gc_reset(m) == GC_OK);
    CHECK(gc_advance(m, 2, &p) == GC_OK && p.retired == 2);
    RUN(registers_equal(m, &before));
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 0 && p.stop == GC_UNSUPPORTED && p.pc == pc &&
          p.instruction == word);
    RUN(registers_equal(m, &before));
    RUN(ram_is_image(m, words, COUNT(words), 1));
    if (timed) { RUN(read_time(m, &t)); CHECK(t.ticks == 2u * MODEL_K); }
    gc_destroy(m);
    return 0;
}

/* The same word on the synthetic profile is refused with nothing changed. */
static int synthetic_refuse(uint32_t word) {
    gc_machine *m = NULL; gc_progress p; gc_registers r;
    CHECK(build_any(&word, 1, GC_PROFILE_SYNTHETIC, &m));
    for (unsigned pass = 0; pass < 2; ++pass)
        CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_UNSUPPORTED &&
              p.pc == GC_RAM_BASE && p.instruction == word);
    CHECK(gc_read_registers(m, &r) == GC_OK && r.pc == GC_RAM_BASE && r.cr == 0);
    for (unsigned i = 0; i < 32; ++i) CHECK(r.gpr[i] == 0);
    gc_destroy(m);
    return 0;
}

/* Burner: CTR counts down from n, then one read, then a branch to self. The read is instruction
 * index n + 3. Runs on the profile and returns the machine at the branch. */
static int burn_to_read(uint32_t n, uint32_t read_word, gc_profile_id profile, gc_machine **out) {
    const uint32_t words[] = {
        LIS(3, n >> 16), ORI(3, 3, n & UINT32_C(0xffff)), MTCTR(3), BDNZ(0), read_word, B(0)
    };
    uint64_t total = 0;
    CHECK(build_any(words, COUNT(words), profile, out));
    RUN(advance_to(*out, ENTRY + 4u * 5u, 4096, &total));
    return 0;
}

/* TIME-02: the time base. TBL = floor(K * i / 12) = floor(i / 4) for the read at instruction index
 * i, TBU = its high word (zero here), through both spellings, any destination register. */
static int time_base_vectors(void) {
    /* Known answers: the encoder macros reproduce words pinned independently in tests/forms_api.c,
     * so a shared macro and decoder mistake cannot cancel. */
    CHECK(LHZ(3, 4, 0) == 0xA0640000u /* ref:kat_lhz_3_0_4 */);
    CHECK(MFSPR(3, 268) == 0x7C6C42A6u /* ref:kat_mfspr_tbl */);
    CHECK(MFSPR(3, 269) == 0x7C6D42A6u /* ref:kat_mfspr_tbu */);
    CHECK(MFTB(3, 268) == 0x7C6C42E6u /* ref:kat_mftb_tbl */);
    CHECK(MFTB(3, 269) == 0x7C6D42E6u /* ref:kat_mftb_tbu */);

    /* n + 3 = 1,000,006 gives TBL 250,001 through all four spellings and three destinations. */
    const uint32_t n = 1000003u /* ref:time_vec_n */;
    const struct { unsigned xo, number; uint32_t expected; } spellings[] = {
        {339, 268, 250001u /* ref:time_vec_mfspr_tbl */}, {339, 269, 0u /* ref:time_vec_mfspr_tbu */},
        {371, 268, 250001u /* ref:time_vec_mftb_tbl */}, {371, 269, 0u /* ref:time_vec_mftb_tbu */},
    };
    const unsigned destinations[] = {0u, 3u, 31u};
    for (size_t i = 0; i < COUNT(spellings); ++i)
        for (size_t j = 0; j < COUNT(destinations); ++j) {
            gc_machine *m = NULL; gc_registers r;
            RUN(burn_to_read(n, XFX(spellings[i].xo, destinations[j], spellings[i].number),
                             GC_PROFILE_HOMEBREW_VI, &m));
            CHECK(gc_read_registers(m, &r) == GC_OK);
            CHECK(r.gpr[destinations[j]] == spellings[i].expected);
            if (destinations[j] != 3u) CHECK(r.gpr[3] == n);
            gc_destroy(m);
        }

    /* A read at instruction index i of straight-line code: TBL = floor(i / 4), both spellings. */
    const struct { unsigned index; uint32_t expected; } straight[] = {
        {0, 0u /* ref:time_tbl_at_0 */}, {1, 0u /* ref:time_tbl_at_1 */}, {3, 0u /* ref:time_tbl_at_3 */},
        {4, 1u /* ref:time_tbl_at_4 */}, {7, 1u /* ref:time_tbl_at_7 */}, {8, 2u /* ref:time_tbl_at_8 */},
    };
    const uint32_t reads[] = {MFSPR(4, 268), MFTB(4, 268)};
    for (size_t i = 0; i < COUNT(straight); ++i)
        for (size_t j = 0; j < COUNT(reads); ++j) {
            uint32_t words[16]; gc_machine *m = NULL; gc_progress p; gc_registers r;
            for (unsigned k = 0; k < straight[i].index; ++k) words[k] = ORI(5, 5, 0);
            words[straight[i].index] = reads[j];
            words[straight[i].index + 1] = B(0);
            CHECK(build_ex(words, straight[i].index + 2u, GC_PROFILE_HOMEBREW_VI, &m));
            CHECK(gc_advance(m, straight[i].index + 1u, &p) == GC_OK && p.retired == straight[i].index + 1u);
            CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[4] == straight[i].expected && r.gpr[5] == 0);
            gc_destroy(m);
        }

    /* Neighbour control: mflr, mtlr and mtctr behave on the timed profile as on the flat profile. */
    const uint32_t moves[] = {
        LIS(3, 0x1234), ORI(3, 3, 0x5678), MTLR(3), MTCTR(3), MFLR(5), B(0)
    };
    gc_machine *vi = NULL, *flat = NULL; gc_progress pv, pf;
    gc_registers rv, rf; gc_control_registers lv, lf; gc_count_registers cv, cf;
    CHECK(build_any(moves, COUNT(moves), GC_PROFILE_HOMEBREW_VI, &vi));
    CHECK(build_any(moves, COUNT(moves), GC_PROFILE_HOMEBREW, &flat));
    CHECK(gc_advance(vi, 50, &pv) == GC_OK && gc_advance(flat, 50, &pf) == GC_OK);
    CHECK(pv.retired == 50 && pv.retired == pf.retired && pv.stop == pf.stop && pv.pc == pf.pc);
    CHECK(gc_read_registers(vi, &rv) == GC_OK && gc_read_registers(flat, &rf) == GC_OK);
    CHECK(gc_read_control_registers(vi, &lv) == GC_OK && gc_read_control_registers(flat, &lf) == GC_OK);
    CHECK(gc_read_count_registers(vi, &cv) == GC_OK && gc_read_count_registers(flat, &cf) == GC_OK);
    CHECK(memcmp(&rv, &rf, sizeof(rv)) == 0 && lv.lr == lf.lr && cv.ctr == cf.ctr);
    CHECK(lv.lr == UINT32_C(0x12345678) && cv.ctr == UINT32_C(0x12345678) && rv.gpr[5] == UINT32_C(0x12345678));
    gc_destroy(vi); gc_destroy(flat);
    return 0;
}

/* TIME-02: every other time-base or SPR spelling stays refused on the timed profile with the
 * refusal postconditions, and the four pinned words stay refused on the flat and synthetic profiles. */
static int time_base_refusals(void) {
    const uint32_t timed_words[] = {
        MFSPR(3, 284), MFSPR(3, 285), MFSPR(3, 22), MFSPR(3, 287), MFSPR(3, 9),
        MFTB(3, 270),
        MTSPR(268, 3), MTSPR(269, 3), MTSPR(284, 3), MTSPR(285, 3),
        MFSPR(3, 268) | 1u, MFSPR(3, 269) | 1u, MFTB(3, 268) | 1u, MFTB(3, 269) | 1u,
    };
    for (size_t i = 0; i < COUNT(timed_words); ++i) RUN(refuse(timed_words[i], GC_PROFILE_HOMEBREW_VI));
    const uint32_t pinned[] = {MFSPR(3, 268), MFSPR(3, 269), MFTB(3, 268), MFTB(3, 269)};
    for (size_t i = 0; i < COUNT(pinned); ++i) {
        RUN(refuse(pinned[i], GC_PROFILE_HOMEBREW));
        RUN(synthetic_refuse(pinned[i]));
    }
    return 0;
}

/* The state a split-invariance comparison covers. */
struct final_state {
    gc_registers registers; uint32_t lr, ctr, instruction; gc_stop stop; uint64_t ticks, timebase;
};

/* Run the burner program to exactly total retired instructions under a repeating call schedule. */
static int run_schedule(const uint32_t *schedule, size_t length, uint64_t total, struct final_state *s) {
    static const uint32_t n = 1000003u /* ref:time_split_n */;
    const uint32_t words[] = {
        LIS(3, n >> 16), ORI(3, 3, n & UINT32_C(0xffff)), MTCTR(3), BDNZ(0), MTLR(3),
        MFSPR(4, 268), MFTB(5, 268), MFSPR(6, 269), MFTB(7, 269), B(0)
    };
    gc_machine *m = NULL; gc_progress p; gc_guest_time t;
    uint64_t retired = 0;
    CHECK(build_ex(words, COUNT(words), GC_PROFILE_HOMEBREW_VI, &m));
    for (size_t call = 0; retired < total; ++call) {
        uint32_t budget = schedule[call % length];
        if (budget > total - retired) budget = (uint32_t)(total - retired);
        CHECK(gc_advance(m, budget, &p) == GC_OK && p.retired == budget);
        retired += p.retired;
        s->stop = p.stop; s->instruction = p.instruction;
    }
    gc_control_registers lr; gc_count_registers ctr;
    CHECK(gc_read_registers(m, &s->registers) == GC_OK && gc_read_control_registers(m, &lr) == GC_OK &&
          gc_read_count_registers(m, &ctr) == GC_OK);
    s->lr = lr.lr; s->ctr = ctr.ctr;
    RUN(read_time(m, &t));
    s->ticks = t.ticks; s->timebase = t.timebase;
    gc_destroy(m);
    return 0;
}

static int same_state(const struct final_state *a, const struct final_state *b) {
    CHECK(memcmp(&a->registers, &b->registers, sizeof(a->registers)) == 0);
    CHECK(a->lr == b->lr && a->ctr == b->ctr && a->stop == b->stop && a->instruction == b->instruction);
    CHECK(a->ticks == b->ticks && a->timebase == b->timebase);
    return 0;
}

/* TIME-02: the call split changes nothing. The burner reads TBL and TBU at instruction indices
 * n + 4 to n + 7 and then spins; schedules of 1, 17, 4096 and an irregular mix reach the same total
 * and the same closed-form state. */
static int time_base_split(void) {
    const uint64_t total = 1000030u /* ref:time_split_total */; /* indices 0 to 1,000,029; the branch to self starts at 1,000,011 */
    const uint32_t mix[] = {1u, 17u, 4096u, 3u, 4095u};
    const uint32_t one[] = {1u}, seventeen[] = {17u}, cap[] = {4096u};
    const struct { const uint32_t *budgets; size_t length; } schedules[] = {
        {one, 1}, {seventeen, 1}, {cap, 1}, {mix, COUNT(mix)},
    };
    struct final_state first, now;
    for (size_t i = 0; i < COUNT(schedules); ++i) {
        RUN(run_schedule(schedules[i].budgets, schedules[i].length, total, i ? &now : &first));
        if (i) RUN(same_state(&first, &now));
    }
    CHECK(first.registers.gpr[4] == 250001u /* ref:time_split_r4 */);
    CHECK(first.registers.gpr[5] == 250002u /* ref:time_split_r5 */);
    CHECK(first.registers.gpr[6] == 0u /* ref:time_split_r6 */ && first.registers.gpr[7] == 0u /* ref:time_split_r7 */);
    CHECK(first.registers.gpr[3] == 1000003u && first.lr == 1000003u && first.ctr == 0);
    CHECK(first.registers.pc == ENTRY + 4u * 9u && first.registers.cr == 0);
    CHECK(first.stop == GC_BUDGET_EXHAUSTED && first.instruction == 0);
    CHECK(first.ticks == 3000090u /* ref:time_split_ticks */);
    CHECK(first.timebase == 250007u /* ref:time_split_timebase */);
    return 0;
}

/* Run a program on the profile for exactly its straight-line length (the last word is a branch to
 * self) and return the machine with every instruction retired. */
static int run_straight(const uint32_t *words, size_t count, gc_profile_id profile, gc_machine **out) {
    gc_progress p;
    CHECK(build_any(words, count, profile, out));
    CHECK(gc_advance(*out, (uint32_t)count - 1u, &p) == GC_OK);
    CHECK(p.retired == count - 1u && p.stop == GC_BUDGET_EXHAUSTED && p.pc == ENTRY + 4u * ((uint32_t)count - 1u));
    return 0;
}

/* One alias round trip: a store of the given width through store_base + offset, then a load
 * through load_base (lhz for halfwords, lwz for words, and for a byte store the aligned word that
 * holds it, since no byte load is implemented). The loaded value, the inspector view of the stored
 * bytes and the untouched bytes on both sides must all match. */
static int alias_roundtrip(unsigned width, uint32_t offset, uint32_t store_base, uint32_t load_base) {
    const uint32_t pattern = UINT32_C(0xa1b2c3d4);
    const uint32_t load_offset = width == 1 ? offset & ~UINT32_C(3) : offset;
    const uint32_t value = width == 4 ? pattern : (width == 2 ? pattern & UINT32_C(0xffff) : pattern & 0xffu);
    const uint32_t words[] = {
        LADDR(4, store_base + offset), LADDR(3, pattern),
        width == 4 ? STW(3, 4, 0) : (width == 2 ? STH(3, 4, 0) : STB(3, 4, 0)),
        LADDR(5, load_base + load_offset), width == 2 ? LHZ(6, 5, 0) : LWZ(6, 5, 0), B(0)
    };
    const uint32_t first = offset > 4u ? offset - 4u : 0u;
    const uint32_t end = offset + width + 4u < RAM_BYTES ? offset + width + 4u : RAM_BYTES;
    uint8_t seen[16];
    gc_machine *m = NULL; gc_registers r;
    RUN(run_straight(words, COUNT(words), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK);
    CHECK(r.gpr[6] == (width == 1 ? value << (8u * (3u - (offset & 3u))) : value));
    CHECK(end - first <= sizeof(seen));
    CHECK(gc_read_memory(m, CACHED_BASE + first, seen, end - first) == GC_OK);
    for (uint32_t at = first; at < end; ++at) {
        const uint32_t k = at - offset; /* wraps for bytes before the access, which are then >= width */
        const uint8_t want = at >= offset && k < width ? (uint8_t)(value >> (8u * (width - 1u - k))) : 0u;
        CHECK(seen[at - first] == want);
    }
    gc_destroy(m);
    return 0;
}

/* MMIO-01: the uncached window is a coherent alias of the cached RAM, for stores of widths 1, 2
 * and 4 at both ends and in the middle of RAM, in both directions, and for the indexed and
 * update loads, dcbf, instruction fetch and the inspector. */
static int window_alias_matrix(void) {
    /* Known answers: the access encoders reproduce words pinned independently in other tests. */
    CHECK(STB(3, 4, 0) == 0x98640000u /* ref:kat_stb_3_0_4 */);
    CHECK(STH(3, 4, 0) == 0xB0640000u /* ref:kat_sth_3_0_4 */);
    CHECK(STW(3, 5, 0) == 0x90650000u /* ref:kat_stw_3_0_5 */);
    CHECK(LWZ(4, 5, 0) == 0x80850000u /* ref:kat_lwz_4_0_5 */);
    CHECK(STBX(3, 4, 5) == 0x7C6429AEu /* ref:kat_stbx_3_4_5 */);
    CHECK(LWZUX(3, 4, 5) == 0x7C64286Eu /* ref:kat_lwzux_3_4_5 */);
    CHECK(DCBF(4, 5) == 0x7C0428ACu /* ref:kat_dcbf_4_5 */);
    CHECK(BLR == 0x4E800020u /* ref:kat_blr */);

    /* Store through one window, load through the other, both directions; the physical offsets are
     * the first words, a mid-RAM block and the last word, half and byte of the 24 MiB. */
    const uint32_t offsets[] = {0u, 4u, 0x10000u, RAM_BYTES - 4u, RAM_BYTES - 2u, RAM_BYTES - 1u};
    const unsigned widths[] = {1u, 2u, 4u};
    for (size_t i = 0; i < COUNT(offsets); ++i)
        for (size_t j = 0; j < COUNT(widths); ++j) {
            if (offsets[i] % widths[j]) continue;
            RUN(alias_roundtrip(widths[j], offsets[i], UNCACHED_BASE, CACHED_BASE));
            RUN(alias_roundtrip(widths[j], offsets[i], CACHED_BASE, UNCACHED_BASE));
        }

    /* lwzx and lwzux reach the alias; lwzux updates its base register to the effective address. */
    const uint32_t indexed[] = {
        LADDR(4, CACHED_BASE + 0x10000u), LADDR(3, UINT32_C(0x01234567)), STW(3, 4, 0),
        LADDR(9, UNCACHED_BASE + 0x10000u - 0x10u), ORI(10, 10, 0x10), LWZX(7, 9, 10), LWZUX(8, 9, 10), B(0)
    };
    gc_machine *m = NULL; gc_registers r;
    RUN(run_straight(indexed, COUNT(indexed), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK);
    CHECK(r.gpr[7] == UINT32_C(0x01234567) && r.gpr[8] == UINT32_C(0x01234567));
    CHECK(r.gpr[9] == UNCACHED_BASE + 0x10000u && r.gpr[10] == 0x10u);
    gc_destroy(m);

    /* dcbf accepts uncached-alias RAM. */
    const uint32_t flush[] = {LADDR(4, UNCACHED_BASE + 0x10000u), DCBF(0, 4), B(0)};
    RUN(run_straight(flush, COUNT(flush), GC_PROFILE_HOMEBREW_VI, &m));
    gc_destroy(m);

    /* Instruction fetch from the uncached alias: blr to 0xC0003110 runs the branch-to-self there,
     * and the program counter stays in the alias while retirement continues. */
    const uint32_t jump[] = {LADDR(3, UNCACHED_BASE + (ENTRY - CACHED_BASE) + 0x10u), MTLR(3), BLR, B(0)};
    gc_progress p;
    CHECK(build_any(jump, COUNT(jump), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_advance(m, 4, &p) == GC_OK && p.retired == 4 && p.stop == GC_BUDGET_EXHAUSTED &&
          p.pc == UINT32_C(0xC0003110) /* ref:win_alias_fetch_pc */);
    CHECK(gc_advance(m, 10, &p) == GC_OK && p.retired == 10 && p.stop == GC_BUDGET_EXHAUSTED &&
          p.pc == UINT32_C(0xC0003110) && p.instruction == 0);
    gc_destroy(m);

    /* The inspector accepts only the cached window: the uncached alias and the hardware window are
     * refused with the caller buffer untouched, and neither the model time nor the VI state moves. */
    const uint32_t store_vtr[] = {
        LADDR(4, VI_BASE), LIS(3, 0), ORI(3, 3, 0x0123), STH(3, 4, 0), LHZ(5, 4, 0), B(0)
    };
    const uint32_t refused[] = {UNCACHED_BASE, UNCACHED_BASE + 0x10000u, VI_BASE};
    uint8_t buffer[4]; gc_guest_time before, after;
    CHECK(build_any(store_vtr, COUNT(store_vtr), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_advance(m, 5, &p) == GC_OK && p.retired == 5);
    RUN(read_time(m, &before));
    for (size_t i = 0; i < COUNT(refused); ++i) {
        memset(buffer, 0x5a, sizeof(buffer));
        CHECK(gc_read_memory(m, refused[i], buffer, sizeof(buffer)) == GC_INVALID_ARGUMENT);
        for (size_t k = 0; k < sizeof(buffer); ++k) CHECK(buffer[k] == 0x5a);
    }
    RUN(read_time(m, &after));
    CHECK(memcmp(&before, &after, sizeof(before)) == 0);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 1);
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[5] == 0x0123u);
    RUN(read_time(m, &after));
    CHECK(after.ticks == before.ticks + MODEL_K);
    gc_destroy(m);
    return 0;
}

/* Everything a refused access must leave alone: registers (including CR and PC), LR, CTR and, on
 * the timed profile, the model time. */
struct snapshot { gc_registers registers; uint32_t lr, ctr; uint64_t ticks; };

static int take_snapshot(gc_machine *m, int timed, struct snapshot *s) {
    gc_control_registers lr; gc_count_registers ctr; gc_guest_time t;
    CHECK(gc_read_registers(m, &s->registers) == GC_OK && gc_read_control_registers(m, &lr) == GC_OK &&
          gc_read_count_registers(m, &ctr) == GC_OK);
    s->lr = lr.lr; s->ctr = ctr.ctr; s->ticks = 0;
    if (timed) { RUN(read_time(m, &t)); s->ticks = t.ticks; }
    return 0;
}

static int snapshot_equals(gc_machine *m, int timed, const struct snapshot *want) {
    struct snapshot now;
    RUN(take_snapshot(m, timed, &now));
    CHECK(memcmp(&now.registers, &want->registers, sizeof(now.registers)) == 0);
    CHECK(now.lr == want->lr && now.ctr == want->ctr && now.ticks == want->ticks);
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

/* A word that must fault, run after a ten-instruction set-up that makes the data, base, destination and
 * index registers, CR, LR and CTR nonzero: nothing retires, the stop and word are recorded, everything in the snapshot and the touched
 * RAM are unchanged, the fault is sticky, and the same holds after gc_reset (model time back at 0). */
static int fault_access(gc_profile_id profile, uint32_t address, uint32_t word, int full_ram) {
    const uint32_t words[] = {
        LADDR(3, POISON_DATA), LADDR(4, address - 8u), LADDR(5, POISON_DEST), ORI(6, 6, 8),
        MTLR(3), MTCTR(4), CMPWI(3, 0), word
    };
    const size_t setup = COUNT(words) - 1u;
    const uint32_t pc = ENTRY + 4u * (uint32_t)setup;
    const int timed = profile == GC_PROFILE_HOMEBREW_VI;
    gc_machine *m = NULL; gc_progress p; struct snapshot before; gc_guest_time t;
    CHECK(build_any(words, COUNT(words), profile, &m));
    for (unsigned round = 0; round < 2; ++round) {
        CHECK(gc_advance(m, (uint32_t)setup, &p) == GC_OK && p.retired == setup && p.stop == GC_BUDGET_EXHAUSTED);
        if (!round) {
            RUN(take_snapshot(m, timed, &before));
            CHECK(before.registers.cr != 0 && before.lr != 0 && before.ctr != 0 && before.registers.pc == pc);
            CHECK(!timed || before.ticks == MODEL_K * setup);
        }
        for (unsigned pass = 0; pass < 2; ++pass) {
            CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_MEMORY_FAULT &&
                  p.pc == pc && p.instruction == word);
            RUN(snapshot_equals(m, timed, &before));
            RUN(ram_is_image(m, words, COUNT(words), full_ram && !pass && !round));
        }
        CHECK(gc_reset(m) == GC_OK);
        if (timed) { RUN(read_time(m, &t)); CHECK(t.ticks == 0); }
    }
    gc_destroy(m);
    return 0;
}

/* An instruction fetch from the target (reached by blr) ends in GC_FETCH_FAULT with instruction 0 and
 * the program counter at the target; nothing else changes, the stop is sticky and clears only on reset. */
static int fetch_fault(gc_profile_id profile, uint32_t target) {
    const uint32_t words[] = {LADDR(3, target), MTLR(3), BLR};
    const int timed = profile == GC_PROFILE_HOMEBREW_VI;
    gc_machine *m = NULL; gc_progress p; struct snapshot before;
    CHECK(build_any(words, COUNT(words), profile, &m));
    for (unsigned round = 0; round < 2; ++round) {
        CHECK(gc_advance(m, 4, &p) == GC_OK && p.retired == 4 && p.stop == GC_BUDGET_EXHAUSTED && p.pc == target);
        if (!round) RUN(take_snapshot(m, timed, &before));
        for (unsigned pass = 0; pass < 2; ++pass) {
            CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_FETCH_FAULT &&
                  p.pc == target && p.instruction == 0);
            RUN(snapshot_equals(m, timed, &before));
            RUN(ram_is_image(m, words, COUNT(words), 0));
        }
        CHECK(gc_reset(m) == GC_OK);
    }
    gc_destroy(m);
    return 0;
}

/* MMIO-01: every unmapped, out-of-window, device-less and misaligned edge faults with full
 * postconditions, on every load and store form, and the faults are sticky until reset. */
static int window_fault_postconditions(void) {
    const uint32_t addresses[] = {
        UINT32_C(0x81800000) /* ref:win_fault_cached_end */, UINT32_C(0xC1800000) /* ref:win_fault_uncached_end */,
        UINT32_C(0x7FFFFFFC) /* ref:win_fault_below_cached */, UINT32_C(0xBFFFFFFC) /* ref:win_fault_below_uncached */,
        UINT32_C(0xCBFFFFFC) /* ref:win_fault_below_hw */, UINT32_C(0xCC010000) /* ref:win_fault_hw_end */,
        UINT32_C(0xCC000000) /* ref:win_fault_cp_block */, UINT32_C(0xCC006400) /* ref:win_fault_si_block */,
    };
    for (size_t i = 0; i < COUNT(addresses); ++i)
        for (size_t j = 0; j < COUNT(access_forms); ++j)
            RUN(fault_access(GC_PROFILE_HOMEBREW_VI, addresses[i], access_forms[j].word,
                             i < 2 && access_forms[j].word == STW(3, 4, 8)));

    /* Past each end of RAM, not only at it. The range check forms an offset before any pointer, so a bound
     * that is loose by a few bytes would let a store land past the allocation: every naturally aligned
     * address from one byte to one word past the cached and the uncached end faults for each load and store
     * width (a byte at 1 to 4, a halfword at 2 and 4, a word at 4), and so does dcbf at 1 to 4. The last byte
     * of the address space is a byte store and dcbf too. Nothing may retire, move or change. */
    const uint32_t ends[] = {CACHED_BASE + RAM_BYTES, UNCACHED_BASE + RAM_BYTES};
    for (size_t i = 0; i < COUNT(ends); ++i)
        for (uint32_t delta = 1; delta <= 4u; ++delta) {
            for (size_t j = 0; j < COUNT(access_forms); ++j)
                if (!(delta & (access_forms[j].width - 1u)))
                    RUN(fault_access(GC_PROFILE_HOMEBREW_VI, ends[i] + delta, access_forms[j].word, 0));
            RUN(fault_access(GC_PROFILE_HOMEBREW_VI, ends[i] + delta, DCBF(4, 6), 0));
        }
    RUN(fault_access(GC_PROFILE_HOMEBREW_VI, UINT32_C(0xFFFFFFFF), STB(3, 4, 8), 0));
    RUN(fault_access(GC_PROFILE_HOMEBREW_VI, UINT32_C(0xFFFFFFFF), STBX(3, 4, 6), 0));
    RUN(fault_access(GC_PROFILE_HOMEBREW_VI, UINT32_C(0xFFFFFFFF), DCBF(4, 6), 0));

    /* Natural alignment: a word at ...2 and a halfword at ...1 inside the alias window fault. */
    for (size_t j = 0; j < COUNT(access_forms); ++j) {
        if (access_forms[j].width == 4) RUN(fault_access(GC_PROFILE_HOMEBREW_VI,
                                                         UINT32_C(0xC0000002) /* ref:win_misaligned_word */,
                                                         access_forms[j].word, 0));
        if (access_forms[j].width == 2) RUN(fault_access(GC_PROFILE_HOMEBREW_VI,
                                                         UINT32_C(0xC0000001) /* ref:win_misaligned_half */,
                                                         access_forms[j].word, 0));
    }

    /* dcbf is not a device access: the hardware window faults. */
    RUN(fault_access(GC_PROFILE_HOMEBREW_VI, VI_BASE, DCBF(4, 6), 0));
    RUN(fault_access(GC_PROFILE_HOMEBREW_VI, UNCACHED_BASE + RAM_BYTES, DCBF(4, 6), 0));

    /* Fetch outside RAM and from the hardware window faults with instruction 0. */
    RUN(fetch_fault(GC_PROFILE_HOMEBREW_VI, VI_BASE));
    RUN(fetch_fault(GC_PROFILE_HOMEBREW_VI, CACHED_BASE + RAM_BYTES));
    RUN(fetch_fault(GC_PROFILE_HOMEBREW_VI, UNCACHED_BASE + RAM_BYTES));
    return 0;
}

/* The flat profile keeps its old map: the uncached and hardware windows fault for data and fetch,
 * the program at 0x80003100 still runs, and nothing the new profile added is visible. */
static int flat_profile_unchanged(void) {
    const uint32_t addresses[] = {UNCACHED_BASE, UNCACHED_BASE + 0x10000u, HW_BASE, VI_BASE};
    for (size_t i = 0; i < COUNT(addresses); ++i)
        for (size_t j = 0; j < COUNT(access_forms); ++j)
            RUN(fault_access(GC_PROFILE_HOMEBREW, addresses[i], access_forms[j].word, 0));
    RUN(fetch_fault(GC_PROFILE_HOMEBREW, UNCACHED_BASE + (ENTRY - CACHED_BASE) + 0x10u));
    RUN(fetch_fault(GC_PROFILE_HOMEBREW, VI_BASE));

    /* A cached-window program still runs: lhz of its own first word. */
    const uint32_t words[] = {LADDR(4, ENTRY), LHZ(5, 4, 0), B(0)};
    gc_machine *m = NULL; gc_registers r; uint32_t caps; gc_guest_time out, copy;
    RUN(run_straight(words, COUNT(words), GC_PROFILE_HOMEBREW, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[5] == (words[0] >> 16) && r.gpr[4] == ENTRY);
    CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == CAPS_FLAT);
    poison(&out, (uint32_t)sizeof(out)); copy = out;
    CHECK(gc_read_guest_time(m, &out) == GC_UNSUPPORTED_CAPABILITY && memcmp(&out, &copy, sizeof(out)) == 0);
    gc_destroy(m);

    CHECK(build_any(words, COUNT(words), GC_PROFILE_SYNTHETIC, &m));
    CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == CAPS_SYNTHETIC);
    gc_destroy(m);
    return 0;
}

/* VI-01: the literal register table of the 34 mapped 16-bit halves (byte offsets from 0xCC002000, project
 * names). Per row: the stored-bit mask (a store of all ones reads back exactly the mask) and the reset
 * value. DPV and DPH are computed: a store is ignored, they read 1 near tick 0, and the mask column is
 * the 11-bit range of the field. The values are written from the two public sources recorded in the
 * phase's source record, not read back from the core. */
enum { K_RW, K_RO, K_DI };
static const struct vi_row { const char *name; uint32_t offset; int kind; uint32_t mask, reset; } vi_rows[] = {
    {"vtr", 0x00 /* ref:vi_vtr_off */, K_RW, 0x3FFF /* ref:vi_vtr_mask */, 0x0F06 /* ref:vi_vtr_reset */},
    {"dcr", 0x02 /* ref:vi_dcr_off */, K_RW, 0x03FF /* ref:vi_dcr_mask */, 0 /* ref:vi_dcr_reset */},
    {"htr0_hi", 0x04 /* ref:vi_htr0_hi_off */, K_RW, 0x7F7F /* ref:vi_htr0_hi_mask */, 0x4769 /* ref:vi_htr0_hi_reset */},
    {"htr0_lo", 0x06 /* ref:vi_htr0_lo_off */, K_RW, 0x01FF /* ref:vi_htr0_lo_mask */, 0x01AD /* ref:vi_htr0_lo_reset */},
    {"htr1_hi", 0x08 /* ref:vi_htr1_hi_off */, K_RW, 0x07FF /* ref:vi_htr1_hi_mask */, 0x02EA /* ref:vi_htr1_hi_reset */},
    {"htr1_lo", 0x0A /* ref:vi_htr1_lo_off */, K_RW, 0xFFFF /* ref:vi_htr1_lo_mask */, 0x5140 /* ref:vi_htr1_lo_reset */},
    {"vto_hi", 0x0C /* ref:vi_vto_hi_off */, K_RW, 0x03FF /* ref:vi_vto_hi_mask */, 0x0003 /* ref:vi_vto_hi_reset */},
    {"vto_lo", 0x0E /* ref:vi_vto_lo_off */, K_RW, 0x03FF /* ref:vi_vto_lo_mask */, 0x0018 /* ref:vi_vto_lo_reset */},
    {"vte_hi", 0x10 /* ref:vi_vte_hi_off */, K_RW, 0x03FF /* ref:vi_vte_hi_mask */, 0x0002 /* ref:vi_vte_hi_reset */},
    {"vte_lo", 0x12 /* ref:vi_vte_lo_off */, K_RW, 0x03FF /* ref:vi_vte_lo_mask */, 0x0019 /* ref:vi_vte_lo_reset */},
    {"bbei_hi", 0x14 /* ref:vi_bbei_hi_off */, K_RW, 0xFFFF /* ref:vi_bbei_hi_mask */, 0x410C /* ref:vi_bbei_hi_reset */},
    {"bbei_lo", 0x16 /* ref:vi_bbei_lo_off */, K_RW, 0xFFFF /* ref:vi_bbei_lo_mask */, 0x410C /* ref:vi_bbei_lo_reset */},
    {"bboi_hi", 0x18 /* ref:vi_bboi_hi_off */, K_RW, 0xFFFF /* ref:vi_bboi_hi_mask */, 0x40ED /* ref:vi_bboi_hi_reset */},
    {"bboi_lo", 0x1A /* ref:vi_bboi_lo_off */, K_RW, 0xFFFF /* ref:vi_bboi_lo_mask */, 0x40ED /* ref:vi_bboi_lo_reset */},
    {"tfbl_hi", 0x1C /* ref:vi_tfbl_hi_off */, K_RW, 0x1FFF /* ref:vi_tfbl_hi_mask */, 0 /* ref:vi_tfbl_hi_reset */},
    {"tfbl_lo", 0x1E /* ref:vi_tfbl_lo_off */, K_RW, 0xFFFF /* ref:vi_tfbl_lo_mask */, 0 /* ref:vi_tfbl_lo_reset */},
    {"tfbr_hi", 0x20 /* ref:vi_tfbr_hi_off */, K_RW, 0x1FFF /* ref:vi_tfbr_hi_mask */, 0 /* ref:vi_tfbr_hi_reset */},
    {"tfbr_lo", 0x22 /* ref:vi_tfbr_lo_off */, K_RW, 0xFFFF /* ref:vi_tfbr_lo_mask */, 0 /* ref:vi_tfbr_lo_reset */},
    {"bfbl_hi", 0x24 /* ref:vi_bfbl_hi_off */, K_RW, 0x1FFF /* ref:vi_bfbl_hi_mask */, 0 /* ref:vi_bfbl_hi_reset */},
    {"bfbl_lo", 0x26 /* ref:vi_bfbl_lo_off */, K_RW, 0xFFFF /* ref:vi_bfbl_lo_mask */, 0 /* ref:vi_bfbl_lo_reset */},
    {"bfbr_hi", 0x28 /* ref:vi_bfbr_hi_off */, K_RW, 0x1FFF /* ref:vi_bfbr_hi_mask */, 0 /* ref:vi_bfbr_hi_reset */},
    {"bfbr_lo", 0x2A /* ref:vi_bfbr_lo_off */, K_RW, 0xFFFF /* ref:vi_bfbr_lo_mask */, 0 /* ref:vi_bfbr_lo_reset */},
    {"dpv", 0x2C /* ref:vi_dpv_off */, K_RO, 0x07FF /* ref:vi_dpv_range */, 1 /* ref:vi_dpv_early */},
    {"dph", 0x2E /* ref:vi_dph_off */, K_RO, 0x07FF /* ref:vi_dph_range */, 1 /* ref:vi_dph_early */},
    {"di0_hi", 0x30 /* ref:vi_di0_hi_off */, K_DI, 0x13FF /* ref:vi_di0_hi_mask */, 0x1107 /* ref:vi_di0_hi_reset */},
    {"di0_lo", 0x32 /* ref:vi_di0_lo_off */, K_RW, 0x03FF /* ref:vi_di0_lo_mask */, 0x01AE /* ref:vi_di0_lo_reset */},
    {"di1_hi", 0x34 /* ref:vi_di1_hi_off */, K_DI, 0x13FF /* ref:vi_di1_hi_mask */, 0x1001 /* ref:vi_di1_hi_reset */},
    {"di1_lo", 0x36 /* ref:vi_di1_lo_off */, K_RW, 0x03FF /* ref:vi_di1_lo_mask */, 1 /* ref:vi_di1_lo_reset */},
    {"di2_hi", 0x38 /* ref:vi_di2_hi_off */, K_DI, 0x13FF /* ref:vi_di2_hi_mask */, 0 /* ref:vi_di2_hi_reset */},
    {"di2_lo", 0x3A /* ref:vi_di2_lo_off */, K_RW, 0x03FF /* ref:vi_di2_lo_mask */, 0 /* ref:vi_di2_lo_reset */},
    {"di3_hi", 0x3C /* ref:vi_di3_hi_off */, K_DI, 0x13FF /* ref:vi_di3_hi_mask */, 0 /* ref:vi_di3_hi_reset */},
    {"di3_lo", 0x3E /* ref:vi_di3_lo_off */, K_RW, 0x03FF /* ref:vi_di3_lo_mask */, 0 /* ref:vi_di3_lo_reset */},
    {"stride", 0x48 /* ref:vi_stride_off */, K_RW, 0x7FFF /* ref:vi_stride_mask */, 0x2828 /* ref:vi_stride_reset */},
    {"hscale", 0x4A /* ref:vi_hscale_off */, K_RW, 0x11FF /* ref:vi_hscale_mask */, 0x0100 /* ref:vi_hscale_reset */},
};

/* One fresh machine per register half. The program reads the reset value, stores all ones, stores a
 * mixed pattern and stores zero, reading back after each; every read happens before model tick 36, so
 * DPH is still in its first column. */
static int vi_row_probe(const struct vi_row *row) {
    const uint32_t pattern = 0xa5a5u;
    const uint32_t words[] = {
        LADDR(4, VI_BASE + row->offset), ORI(7, 7, 0xFFFF), ORI(8, 8, 0xA5A5),
        LHZ(3, 4, 0), STH(7, 4, 0), LHZ(5, 4, 0), STH(8, 4, 0), LHZ(9, 4, 0), STH(0, 4, 0), LHZ(6, 4, 0), B(0)
    };
    gc_machine *m = NULL; gc_registers r;
    RUN(run_straight(words, COUNT(words), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK);
    if (row->kind == K_RO) {
        CHECK(r.gpr[3] == row->reset && r.gpr[5] == row->reset && r.gpr[9] == row->reset && r.gpr[6] == row->reset);
        CHECK(r.gpr[3] <= row->mask);
    } else {
        CHECK(r.gpr[3] == row->reset);                  /* reset value (a status bit never reads set here) */
        CHECK(r.gpr[5] == row->mask);                   /* all ones keeps exactly the mask */
        CHECK(r.gpr[9] == (pattern & row->mask));       /* a mixed pattern keeps its masked bits */
        CHECK(r.gpr[6] == 0u);                          /* zero clears every stored bit */
        if (row->kind == K_DI) CHECK(!(r.gpr[5] & 0x8000u) && !(r.gpr[9] & 0x8000u)); /* a store never sets status */
    }
    gc_destroy(m);
    return 0;
}

/* A store to one half must not disturb either neighbour (an indexing error would). */
static int vi_row_neighbours(size_t index) {
    const struct vi_row *row = &vi_rows[index];
    const struct vi_row *before = index && vi_rows[index - 1].offset == row->offset - 2u ? &vi_rows[index - 1] : NULL;
    const struct vi_row *after = index + 1 < COUNT(vi_rows) && vi_rows[index + 1].offset == row->offset + 2u ?
                                 &vi_rows[index + 1] : NULL;
    uint32_t words[8]; size_t n = 0;
    gc_machine *m = NULL; gc_registers r;
    words[n++] = LIS(4, (VI_BASE + row->offset) >> 16); words[n++] = ORI(4, 4, (VI_BASE + row->offset) & 0xffffu);
    words[n++] = ORI(7, 7, 0xFFFF); words[n++] = STH(7, 4, 0);
    if (before) words[n++] = LHZ(5, 4, -2);
    if (after) words[n++] = LHZ(6, 4, 2);
    words[n++] = B(0);
    RUN(run_straight(words, n, GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK);
    if (before) CHECK(r.gpr[5] == before->reset);
    if (after) CHECK(r.gpr[6] == after->reset);
    gc_destroy(m);
    return 0;
}

/* A load and a store at an unmapped half each fault, on a fresh machine: nothing retires after the
 * set-up, the word is recorded, and registers and model time are unchanged. */
static int vi_hole_fault(uint32_t address) {
    const uint32_t access[] = {LHZ(5, 4, 0), STH(3, 4, 0)};
    for (size_t i = 0; i < COUNT(access); ++i) {
        const uint32_t words[] = {LADDR(3, POISON_DATA), LADDR(4, address), access[i], B(0)};
        gc_machine *m = NULL; gc_progress p; struct snapshot before;
        CHECK(build_any(words, COUNT(words), GC_PROFILE_HOMEBREW_VI, &m));
        CHECK(gc_advance(m, 4, &p) == GC_OK && p.retired == 4 && p.stop == GC_BUDGET_EXHAUSTED);
        RUN(take_snapshot(m, 1, &before));
        CHECK(gc_advance(m, 5, &p) == GC_OK && p.retired == 0 && p.stop == GC_MEMORY_FAULT &&
              p.pc == ENTRY + 16u && p.instruction == access[i]);
        RUN(snapshot_equals(m, 1, &before));
        gc_destroy(m);
    }
    return 0;
}

/* VI-01: every mapped half reads its reset value and stores under its mask, DPV and DPH ignore stores,
 * a status bit is never set by a store, every other offset of the 256-byte block faults, and reset
 * restores the register file. */
static int vi_register_table(void) {
    _Static_assert(COUNT(vi_rows) == 34, "the register file is 34 halves");
    /* First vector: a halfword stored to VTR reads back, and a fresh machine reads the reset value. */
    const uint32_t stored[] = {
        LADDR(4, VI_BASE), LIS(3, 0), ORI(3, 3, 0x0123), STH(3, 4, 0), LHZ(5, 4, 0), B(0)
    };
    const uint32_t fresh[] = {LADDR(4, VI_BASE), LHZ(5, 4, 0), B(0)};
    gc_machine *m = NULL; gc_registers r; gc_progress p;
    RUN(run_straight(stored, COUNT(stored), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[5] == 0x0123u);
    gc_destroy(m);
    RUN(run_straight(fresh, COUNT(fresh), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[5] == vi_rows[0].reset);
    gc_destroy(m);

    /* Reset restores the register file: read, store, read; after gc_reset the first read is the
     * reset value again. */
    const uint32_t twice[] = {LADDR(4, VI_BASE), LHZ(5, 4, 0), LIS(3, 0), ORI(3, 3, 0x0123), STH(3, 4, 0), LHZ(6, 4, 0), B(0)};
    CHECK(build_any(twice, COUNT(twice), GC_PROFILE_HOMEBREW_VI, &m));
    for (unsigned round = 0; round < 2; ++round) {
        CHECK(gc_advance(m, (uint32_t)COUNT(twice) - 1u, &p) == GC_OK && p.retired == COUNT(twice) - 1u);
        CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[5] == vi_rows[0].reset && r.gpr[6] == 0x0123u);
        CHECK(gc_reset(m) == GC_OK);
    }
    gc_destroy(m);

    for (size_t i = 0; i < COUNT(vi_rows); ++i) {
        RUN(vi_row_probe(&vi_rows[i]));
        RUN(vi_row_neighbours(i));
    }

    /* Every even offset of the 256-byte block that is not a mapped half faults for loads and stores; the
     * halves just outside the block and an odd offset fault too. */
    for (uint32_t offset = 0; offset < 0x100u; offset += 2u) {
        int mapped = 0;
        for (size_t i = 0; i < COUNT(vi_rows); ++i) mapped |= vi_rows[i].offset == offset;
        if (!mapped) RUN(vi_hole_fault(VI_BASE + offset));
    }
    RUN(vi_hole_fault(VI_BASE - 2u));
    RUN(vi_hole_fault(VI_BASE + 0x100u));
    const uint32_t holes[] = {0x40u, 0x4Cu, 0x7Eu, 0x80u, 0xFEu};
    for (size_t i = 0; i < COUNT(holes); ++i) {
        RUN(fault_access(GC_PROFILE_HOMEBREW_VI, VI_BASE + holes[i], LHZ(5, 4, 8), 0));
        RUN(fault_access(GC_PROFILE_HOMEBREW_VI, VI_BASE + holes[i], STH(3, 4, 8), 0));
    }
    return 0;
}

/* MMIO-01: widths and alignment inside the VI block. A 32-bit access is two 16-bit halves, the lower
 * address supplying the high 16 bits; 8-bit accesses and misaligned accesses fault; the indexed and
 * update loads reach the block like lwz. */
static int mmio_width_matrix(void) {
    gc_machine *m = NULL; gc_registers r;

    /* DPV and DPH read as one word: DPV in the high half, DPH in the low half (both 1 near tick 0). */
    const uint32_t position[] = {LADDR(4, VI_BASE), LWZ(3, 4, 0x2C), B(0)};
    RUN(run_straight(position, COUNT(position), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[3] == UINT32_C(0x00010001) /* ref:vi_dpv_dph_word_early */);
    gc_destroy(m);

    /* HTR0 (high half at 0x04, low half at 0x06) with distinct halves, so a swapped composition fails:
     * the word stores and reads back as written, and each half sits at its own address. */
    const uint32_t htr0[] = {
        LADDR(4, VI_BASE), LADDR(7, UINT32_C(0x2B3C0155)), STW(7, 4, 4), LWZ(3, 4, 4), LHZ(5, 4, 4), LHZ(6, 4, 6),
        LADDR(8, UINT32_C(0xFFFFFFFF)), STW(8, 4, 4), LWZ(9, 4, 4),
        STW(0, 4, 4), LWZ(10, 4, 4),
        LADDR(11, UINT32_C(0x476901AD) /* ref:vi_htr0_word_reset */), STW(11, 4, 4), LWZ(12, 4, 4), B(0)
    };
    RUN(run_straight(htr0, COUNT(htr0), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK);
    CHECK(r.gpr[3] == UINT32_C(0x2B3C0155) && r.gpr[5] == 0x2B3Cu && r.gpr[6] == 0x0155u);
    CHECK(r.gpr[9] == UINT32_C(0x7F7F01FF) /* ref:vi_htr0_word_mask */); /* all ones keeps each half's mask */
    CHECK(r.gpr[10] == 0u);
    CHECK(r.gpr[12] == UINT32_C(0x476901AD));
    gc_destroy(m);

    /* DI3 (high half at 0x3C, low half at 0x3E): the status bit is never set by a store. */
    const uint32_t di3[] = {
        LADDR(4, VI_BASE), LADDR(8, UINT32_C(0xFFFFFFFF)), STW(8, 4, 0x3C), LWZ(3, 4, 0x3C),
        STW(0, 4, 0x3C), LWZ(5, 4, 0x3C), B(0)
    };
    RUN(run_straight(di3, COUNT(di3), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK);
    CHECK(r.gpr[3] == UINT32_C(0x13FF03FF) /* ref:vi_di3_word_mask */ && r.gpr[5] == 0u);
    gc_destroy(m);

    /* lwzx and lwzux reach the block like lwz; lwzux leaves the effective address in its base. */
    const uint32_t indexed[] = {LADDR(4, VI_BASE), ORI(6, 6, 0x2C), LWZX(3, 4, 6), LWZUX(5, 4, 6), B(0)};
    RUN(run_straight(indexed, COUNT(indexed), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK);
    CHECK(r.gpr[3] == UINT32_C(0x00010001) && r.gpr[5] == UINT32_C(0x00010001) && r.gpr[4] == VI_BASE + 0x2Cu);
    gc_destroy(m);

    /* Words need natural alignment: 0x4A and 0x46 straddle two registers but are not word aligned, so
     * they fault before any half is touched. No word-aligned pair in this register file has exactly one
     * unmapped half, so a hole in only one half of a word is not reachable here; the halves are still
     * looked up before either is accessed. */
    const uint32_t word_faults[] = {
        VI_BASE + 0x4Au, VI_BASE + 0x46u, UINT32_C(0xCC002002) /* ref:win_vi_misaligned_word */, VI_BASE + 0x2Eu,
        VI_BASE + 0x4Cu, VI_BASE + 0x40u, VI_BASE + 0x7Cu, VI_BASE + 0x80u,
    };
    for (size_t i = 0; i < COUNT(word_faults); ++i) {
        RUN(fault_access(GC_PROFILE_HOMEBREW_VI, word_faults[i], LWZ(5, 4, 8), 0));
        RUN(fault_access(GC_PROFILE_HOMEBREW_VI, word_faults[i], STW(3, 4, 8), 0));
    }
    /* Halfwords need natural alignment too. */
    RUN(fault_access(GC_PROFILE_HOMEBREW_VI, UINT32_C(0xCC002001) /* ref:win_vi_misaligned_half */, LHZ(5, 4, 8), 0));
    RUN(fault_access(GC_PROFILE_HOMEBREW_VI, VI_BASE + 0x2Fu, STH(3, 4, 8), 0));
    /* Byte stores fault everywhere in the window, on mapped registers and holes alike. */
    const uint32_t byte_faults[] = {VI_BASE, VI_BASE + 0x01u, VI_BASE + 0x2Cu, VI_BASE + 0x4Au, VI_BASE + 0x40u, HW_BASE};
    for (size_t i = 0; i < COUNT(byte_faults); ++i) {
        RUN(fault_access(GC_PROFILE_HOMEBREW_VI, byte_faults[i], STB(3, 4, 8), 0));
        RUN(fault_access(GC_PROFILE_HOMEBREW_VI, byte_faults[i], STBX(3, 4, 6), 0));
    }
    return 0;
}

/* ---- VI-02: the polled beam. ----
 * Every expectation below is a closed form in model ticks, hand-derived from the clock definitions: a
 * half-line is 429 sample periods of 36 ticks, a field 525 half-lines, a frame two fields, and
 * instruction index i (the retired count before it) starts at tick 3 i. A poll loop reads the device at
 * the start of an instruction, so it sees an event at tick T on its first read whose index is at least
 * T / 3; the retired count at which the loop is left is the exit count pinned in each vector. The
 * exact-count method: to observe a pinned count N every call's budget is min(cap, N - retired), so the
 * last call is short and a schedule of whole calls cannot overshoot; a fresh machine advanced exactly
 * N - 1 stands one instruction before the exit. */
#define HALF_LINE_TICKS 15444u /* ref:vi_half_line_ticks */
#define FIELD_TICKS 8108100u /* ref:vi_field_ticks */
#define FRAME_TICKS 16216200u /* ref:vi_frame_ticks */
#define FIELD_RETIRED (FIELD_TICKS / MODEL_K)
_Static_assert(HALF_LINE_TICKS * 525u == FIELD_TICKS && 2u * FIELD_TICKS == FRAME_TICKS,
               "half-line, field and frame lengths are one identity");

/* Advance by the exact-count method until the retired count is target, in calls of at most cap. */
static int advance_exact(gc_machine *m, uint64_t *retired, uint64_t target, uint32_t cap) {
    gc_progress p;
    while (*retired < target) {
        const uint64_t left = target - *retired;
        const uint32_t budget = left < cap ? (uint32_t)left : cap;
        CHECK(gc_advance(m, budget, &p) == GC_OK && p.retired == budget && p.stop == GC_BUDGET_EXHAUSTED);
        *retired += budget;
    }
    return 0;
}

/* The state after exactly retired instructions: the pc is the instruction at index pc_index of the
 * program and model time is K ticks per retired instruction. */
static int at_count(gc_machine *m, uint64_t retired, unsigned pc_index, gc_registers *r) {
    gc_guest_time t;
    CHECK(gc_read_registers(m, r) == GC_OK);
    CHECK(r->pc == ENTRY + 4u * pc_index);
    RUN(read_time(m, &t));
    CHECK(t.ticks == MODEL_K * retired);
    return 0;
}

/* Leave a polling loop at exactly n retired on a running machine: the exact-count method to n - 1
 * stands at control_index (the loop's last branch), one more instruction reaches exit_index. */
static int leave_loop(gc_machine *m, uint64_t *retired, uint64_t n, unsigned control_index, unsigned exit_index,
                      gc_registers *r) {
    RUN(advance_exact(m, retired, n - 1u, 4096));
    RUN(at_count(m, *retired, control_index, r));
    RUN(advance_exact(m, retired, n, 4096));
    RUN(at_count(m, *retired, exit_index, r));
    return 0;
}

/* A polling guest on a fresh machine left at exactly n retired; the machine at exit is returned for the
 * caller's register checks. */
static int run_poll(const uint32_t *words, size_t count, uint64_t n, unsigned control_index, unsigned exit_index,
                    gc_machine **out) {
    gc_machine *m = NULL; gc_registers r; uint64_t retired = 0;
    CHECK(build_ex(words, count, GC_PROFILE_HOMEBREW_VI, &m));
    RUN(leave_loop(m, &retired, n, control_index, exit_index, &r));
    *out = m;
    return 0;
}

/* The tracer vector: a guest polls DPV until it reads 3. DPV is 1 for ticks [0, 30888), 2 until 61776
 * and 3 from there, so the first read of 3 is the first poll iteration whose index 2 + 3 i is at least
 * 61776 / 3 = 20592, i = 6864 (index 20594, tick 61782); the loop is left after 2 + 3 (6864 + 1) = 20597
 * retired, at the final branch to self, with r3 = 3. */
static int closed_dpv3(void) {
    CHECK(LIS(4, 0xCC00) == 0x3C80CC00u /* ref:kat_lis_4_cc00 */);
    CHECK(ORI(4, 4, 0x2000) == 0x60842000u /* ref:kat_ori_4_4_2000 */);
    CHECK(LHZ(3, 4, 0x2C) == 0xA064002Cu /* ref:kat_lhz_3_2c_4 */);
    CHECK(CMPLWI(3, 3) == 0x28030003u /* ref:kat_cmplwi_3_3 */);
    CHECK(BLT(-8) == 0x4180FFF8u /* ref:kat_blt_m8 */);
    CHECK(B(0) == 0x48000000u /* ref:kat_b_self */);
    const uint32_t poll[] = {LADDR(4, VI_BASE), LHZ(3, 4, 0x2C), CMPLWI(3, 3), BLT(-8), B(0)};
    gc_machine *m = NULL; gc_registers r;
    RUN(run_poll(poll, COUNT(poll), 20597u /* ref:vi_dpv3_retired */, 4, 5, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[3] == 3u /* ref:vi_dpv3_value */);
    gc_destroy(m);

    /* Off-by-one controls from fresh machines advanced exactly: the loop is at its first load with the
     * previous reading (2), then at the compare and at the branch with the new reading (3). */
    const struct { uint64_t retired; unsigned index; uint32_t r3; } controls[] = {
        {20594u /* ref:vi_dpv3_ctl_load */, 2, 2u /* ref:vi_dpv3_prior_value */},
        {20595u /* ref:vi_dpv3_ctl_compare */, 3, 3u /* ref:vi_dpv3_ctl_compare_value */},
        {20596u /* ref:vi_dpv3_ctl_branch */, 4, 3u /* ref:vi_dpv3_ctl_branch_value */},
    };
    for (size_t i = 0; i < COUNT(controls); ++i) {
        uint64_t retired = 0;
        CHECK(build_ex(poll, COUNT(poll), GC_PROFILE_HOMEBREW_VI, &m));
        RUN(advance_exact(m, &retired, controls[i].retired, 4096));
        RUN(at_count(m, retired, controls[i].index, &r));
        CHECK(r.gpr[3] == controls[i].r3);
        gc_destroy(m);
    }

    /* The poll holds no VI store and the display-control register reads 0 (ENB clear) at reset: the beam
     * counts model time with ENB = 0 (project-defined, hardware-unverified). */
    const uint32_t dcr[] = {LADDR(4, VI_BASE), LHZ(5, 4, 0x02), B(0)};
    RUN(run_straight(dcr, COUNT(dcr), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[5] == 0u /* ref:vi_enb_reset_zero */);
    gc_destroy(m);
    return 0;
}

/* The INT0 poll. DI0 is programmed to VCT 2 and HCT 1, frame half-line 2 * (2 - 1) + 0 = 2, so INT0 is
 * set at tick 2 x 15444 = 30888, which is index 10296; the loop reads at index 6 + 3 i, so i = 3430 reads at
 * tick 30888 exactly (a strict comparison would see it one iteration later) and the loop is left after
 * 6 + 3 (3430 + 1) = 10299 retired. A store with bit 15 clear clears the status, the re-read is 0x1002,
 * and the beam sets it again one frame later, at tick 30888 + 16216200 = 16247088 (index 5415696): the
 * second loop reads at index 10301 + 3 j, j = 1801799 reads at 5415698 and the loop is left after
 * 10301 + 3 (1801799 + 1) = 5415701 retired. No interrupt is delivered; a guest only polls. */
static int closed_int0(void) {
    CHECK(ADDI(5, 0, 0x1002) == 0x38A01002u /* ref:kat_addi_5_0_1002 */);
    CHECK(STH(5, 4, 0x30) == 0xB0A40030u /* ref:kat_sth_5_30_4 */);
    CHECK(ADDI(6, 0, 1) == 0x38C00001u /* ref:kat_addi_6_0_1 */);
    CHECK(STH(6, 4, 0x32) == 0xB0C40032u /* ref:kat_sth_6_32_4 */);
    CHECK(LHZ(3, 4, 0x30) == 0xA0640030u /* ref:kat_lhz_3_30_4 */);
    CHECK(ANDI_(0, 3, 0x8000) == 0x70608000u /* ref:kat_andi_0_3_8000 */);
    CHECK(BEQ(-8) == 0x4182FFF8u /* ref:kat_beq_m8 */);
    CHECK(2u * HALF_LINE_TICKS == 30888u /* ref:vi_int0_tick */);
    CHECK(30888u + FRAME_TICKS == 16247088u /* ref:vi_int0_refire_tick */);
    const uint32_t seen = 0x9002u /* ref:vi_di0_seen */, clear = 0x1002u /* ref:vi_di0_clear */;
    const uint32_t program[] = {
        LADDR(4, VI_BASE), ADDI(5, 0, 0x1002), STH(5, 4, 0x30), ADDI(6, 0, 1), STH(6, 4, 0x32),
        LHZ(3, 4, 0x30), ANDI_(0, 3, 0x8000), BEQ(-8),
        STH(5, 4, 0x30), LHZ(7, 4, 0x30),
        LHZ(8, 4, 0x30), ANDI_(0, 8, 0x8000), BEQ(-8), B(0)
    };
    gc_machine *m = NULL; gc_registers r; uint64_t retired = 0;
    CHECK(build_ex(program, COUNT(program), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(leave_loop(m, &retired, 10299u /* ref:vi_int0_retired */, 8, 9, &r));
    CHECK(r.gpr[3] == seen && r.gpr[0] == 0x8000u);
    RUN(advance_exact(m, &retired, 10301u, 4096));
    RUN(at_count(m, retired, 11, &r));
    CHECK(r.gpr[7] == clear);
    RUN(leave_loop(m, &retired, 5415701u /* ref:vi_int0_refire_retired */, 13, 14, &r));
    CHECK(r.gpr[8] == seen);
    gc_destroy(m);
    return 0;
}

/* The second field, the end of the frame and the wrap. A DI0 of VCT 263 and HCT 430 targets frame
 * half-line 2 * 262 + 1 = 525, the start of the second field, tick 8108100 = index 2702700: the poll
 * reads at index 6 + 3 i, i = 900898 reads exactly there and the loop is left after 2702703 retired; the
 * DPV read one instruction later (tick 8108109) is 1 + 525 / 2 = 263. VCT 1 and HCT 1 target half-line 0,
 * set at the frame wrap, tick 16216200 = index 5405400, left after 5405403 retired, and the DPV read
 * after it is 1 again. DPV is 524 until frame half-line 1048 (tick 1048 x 15444 = 16185312, index
 * 5395104), then 525 for the last two half-lines: a poll for DPV of at least 525 reads at index 2 + 3 i,
 * i = 1798368 reads at 5395106 and is left after 5395109 retired with 525; the next poll, for DPV below
 * 525, reads at index 5395110 + 3 k, k = 3430 reads at the wrap tick exactly and is left after 5405403
 * retired with 1. */
static int closed_beam_edges(void) {
    const uint32_t second[] = {
        LADDR(4, VI_BASE), ADDI(5, 0, 0x1107), STH(5, 4, 0x30), ADDI(6, 0, 0x1AE), STH(6, 4, 0x32),
        LHZ(3, 4, 0x30), ANDI_(0, 3, 0x8000), BEQ(-8), LHZ(7, 4, 0x2C), B(0)
    };
    const uint32_t wrap[] = {
        LADDR(4, VI_BASE), ADDI(5, 0, 0x1001), STH(5, 4, 0x30), ADDI(6, 0, 1), STH(6, 4, 0x32),
        LHZ(3, 4, 0x30), ANDI_(0, 3, 0x8000), BEQ(-8), LHZ(7, 4, 0x2C), B(0)
    };
    const struct { const uint32_t *words; uint64_t retired; uint32_t seen, dpv; } edges[] = {
        {second, 2702703u /* ref:vi_second_field_retired */, 0x9107u /* ref:vi_second_seen */,
         263u /* ref:vi_dpv_second_field */},
        {wrap, 5405403u /* ref:vi_wrap_retired */, 0x9001u /* ref:vi_wrap_seen */,
         1u /* ref:vi_dpv_after_wrap */},
    };
    gc_machine *m = NULL; gc_registers r; uint64_t retired;
    for (size_t i = 0; i < COUNT(edges); ++i) {
        CHECK(build_ex(edges[i].words, COUNT(second), GC_PROFILE_HOMEBREW_VI, &m));
        retired = 0;
        RUN(leave_loop(m, &retired, edges[i].retired, 8, 9, &r));
        CHECK(r.gpr[3] == edges[i].seen);
        RUN(advance_exact(m, &retired, edges[i].retired + 1u, 4096));
        RUN(at_count(m, retired, 10, &r));
        CHECK(r.gpr[7] == edges[i].dpv);
        gc_destroy(m);
    }

    const uint32_t last_lines[] = {
        LADDR(4, VI_BASE), LHZ(3, 4, 0x2C), CMPLWI(3, 525), BLT(-8), ORI(7, 3, 0),
        LHZ(3, 4, 0x2C), CMPLWI(3, 525), BGE(-8), B(0)
    };
    CHECK(build_ex(last_lines, COUNT(last_lines), GC_PROFILE_HOMEBREW_VI, &m));
    retired = 0;
    RUN(leave_loop(m, &retired, 5395109u /* ref:vi_dpv525_retired */, 4, 5, &r));
    CHECK(r.gpr[3] == 525u /* ref:vi_dpv_last_lines */);
    RUN(advance_exact(m, &retired, retired + 1u, 4096));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[7] == 525u);
    RUN(leave_loop(m, &retired, 5405403u, 8, 9, &r));
    CHECK(r.gpr[3] == 1u);
    gc_destroy(m);
    return 0;
}

/* The four display-interrupt statuses are independent. DI0 (VCT 2, HCT 1), DI1 (VCT 3, HCT 430), DI2 (VCT 4,
 * HCT 430) and DI3 (VCT 5, HCT 1) target frame half-lines 2, 5, 7 and 8 (2 (VCT - 1), plus 1 when HCT is above
 * the width 429), ticks 30888, 77220, 108108 and 123552, indexes 10296, 25740, 36036 and 41184; the HCT values
 * alternate so that no register can borrow the one two places away. The guest polls DI2, reading at index
 * 16 + 3 i: i = 12007 reads at 36037 (tick 108111; i = 12006 reads at 36034, tick 108102, too early), and the
 * loop is left after 36037 + 3 = 36040 retired. It then polls DI3, reading at index 36040 + 3 j: j = 1715 reads
 * at 41185 (tick 123555; j = 1714 reads at 41182, tick 123546), left after 41188 retired. By then DI0, DI1 and
 * DI2 have been held set across half-line boundaries. It reads those three, clears DI2 only with a store of
 * bit 15 clear, reads all four, stores VTR (with its own reset value) and DI0 low (unchanged) and reads all
 * four again: the sixteen instructions from index 22 end at index 38, after 41204 retired. Only DI2 changed,
 * and only by its own store. It then polls DPV for 264, reading at index 41204 + 3 k: the DPV change is at
 * frame half-line 526, tick 8123544 (index 2707848), k = 888882 reads at 2707850, left after 2707853 retired;
 * the four reads that follow see the statuses held across the field start, with DI2 still clear. A status index that aliases two registers, a clear or a store that reaches
 * another status, and a field start that drops a status each change one of these readings. */
static int closed_di_isolation(void) {
    const uint32_t set0 = 0x9002u /* ref:vi_iso_di0_set */, set1 = 0x9003u /* ref:vi_iso_di1_set */;
    const uint32_t set2 = 0x9004u /* ref:vi_iso_di2_set */, set3 = 0x9005u /* ref:vi_iso_di3_seen */;
    const uint32_t clear2 = 0x1004u /* ref:vi_iso_di2_cleared */;
    const uint32_t program[] = {
        LADDR(4, VI_BASE),
        ADDI(5, 0, 0x1002), STH(5, 4, 0x30), ADDI(6, 0, 1), STH(6, 4, 0x32),
        ADDI(5, 0, 0x1003), STH(5, 4, 0x34), ADDI(7, 0, 430), STH(7, 4, 0x36),
        ADDI(5, 0, 0x1004), STH(5, 4, 0x38), STH(7, 4, 0x3A),
        ADDI(5, 0, 0x1005), STH(5, 4, 0x3C), STH(6, 4, 0x3E),
        /* 16 */ LHZ(3, 4, 0x38), ANDI_(0, 3, 0x8000), BEQ(-8),
        /* 19 */ LHZ(8, 4, 0x3C), ANDI_(0, 8, 0x8000), BEQ(-8),
        /* 22 */ LHZ(9, 4, 0x30), LHZ(10, 4, 0x34), LHZ(11, 4, 0x38),
        ADDI(12, 0, 0x1004), STH(12, 4, 0x38),
        LHZ(13, 4, 0x30), LHZ(14, 4, 0x34), LHZ(15, 4, 0x38), LHZ(16, 4, 0x3C),
        ADDI(17, 0, 0x0F06), STH(17, 4, 0x00), STH(6, 4, 0x32),
        LHZ(18, 4, 0x30), LHZ(19, 4, 0x34), LHZ(20, 4, 0x38), LHZ(21, 4, 0x3C),
        /* 38 */ LHZ(3, 4, 0x2C), CMPLWI(3, 264), BLT(-8),
        /* 41 */ LHZ(22, 4, 0x30), LHZ(23, 4, 0x34), LHZ(24, 4, 0x38), LHZ(25, 4, 0x3C),
        B(0)
    };
    _Static_assert(COUNT(program) == 46, "the status isolation guest is 46 words");
    gc_machine *m = NULL; gc_registers r; uint64_t retired = 0;
    CHECK(build_ex(program, COUNT(program), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(leave_loop(m, &retired, 36040u /* ref:vi_iso_di2_retired */, 18, 19, &r));
    CHECK(r.gpr[3] == set2);
    RUN(leave_loop(m, &retired, 41188u /* ref:vi_iso_di3_retired */, 21, 22, &r));
    CHECK(r.gpr[8] == set3);
    RUN(advance_exact(m, &retired, retired + 16u, 4096));
    RUN(at_count(m, retired, 38, &r));
    CHECK(r.gpr[9] == set0 && r.gpr[10] == set1 && r.gpr[11] == set2);
    CHECK(r.gpr[13] == set0 && r.gpr[14] == set1 && r.gpr[15] == clear2 && r.gpr[16] == set3);
    CHECK(r.gpr[18] == set0 && r.gpr[19] == set1 && r.gpr[20] == clear2 && r.gpr[21] == set3);
    RUN(leave_loop(m, &retired, 2707853u /* ref:vi_iso_dpv_retired */, 40, 41, &r));
    RUN(advance_exact(m, &retired, retired + 4u, 4096));
    RUN(at_count(m, retired, 45, &r));
    CHECK(r.gpr[22] == set0 && r.gpr[23] == set1 && r.gpr[24] == clear2 && r.gpr[25] == set3);
    gc_destroy(m);
    return 0;
}

/* VI-02: DPV and the display-interrupt status follow model time. */
static int vi_timing_closed_form(void) {
    RUN(closed_dpv3());
    RUN(closed_int0());
    RUN(closed_beam_edges());
    RUN(closed_di_isolation());
    return 0;
}

/* A guest program: LADDR r4 = the VI block, one addi r5 and one sth r5 per store (a store value must fit a
 * signed 16-bit immediate), then a four-word tail. Returns the word count, or 0 when it does not fit. */
struct store { uint32_t offset, value; };

static size_t guest_program(uint32_t *words, const struct store *stores, size_t count, const uint32_t *tail) {
    size_t n = 0;
    if (2u + 2u * count + 4u > 64u) return 0;
    words[n++] = LIS(4, VI_BASE >> 16);
    words[n++] = ORI(4, 4, VI_BASE & UINT32_C(0xffff));
    for (size_t i = 0; i < count; ++i) {
        if (stores[i].value > 0x7fffu) return 0;
        words[n++] = ADDI(5, 0, stores[i].value);
        words[n++] = STH(5, 4, stores[i].offset);
    }
    for (size_t i = 0; i < 4; ++i) words[n++] = tail[i];
    return n;
}

/* The four-word tails: a loop that reads once per iteration and is left by falling through to the branch
 * to self. INT0 and INT1 are the status bits of DI0 and DI1; DPV264 waits for DPV of at least 264. */
static const uint32_t TAIL_INT0[4] = {LHZ(3, 4, 0x30), ANDI_(0, 3, 0x8000), BEQ(-8), B(0)};
static const uint32_t TAIL_INT1[4] = {LHZ(3, 4, 0x34), ANDI_(0, 3, 0x8000), BEQ(-8), B(0)};
static const uint32_t TAIL_DPV264[4] = {LHZ(3, 4, 0x2C), CMPLWI(3, 264), BLT(-8), B(0)};

/* One program with stores then a polling tail, left at exactly n retired with r3 as given. */
static int poll_vector(const struct store *stores, size_t count, const uint32_t *tail, uint64_t n, uint32_t r3) {
    uint32_t words[64]; gc_machine *m = NULL; gc_registers r;
    const size_t size = guest_program(words, stores, count, tail);
    const unsigned loop = 2u + 2u * (unsigned)count;
    CHECK(size);
    RUN(run_poll(words, size, n, loop + 2u, loop + 3u, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[3] == r3);
    gc_destroy(m);
    return 0;
}

#define HLW_NOMINAL 429u /* ref:vi_hlw_nominal */
#define HLW_MIN 342u /* ref:vi_hlw_min */
#define HLW_MAX 511u /* ref:vi_hlw_max */
_Static_assert(MODEL_K * 4096u < 36u * HLW_MIN, "one advance call is shorter than the shortest half-line");

/* VI-02: at most one half-line boundary is processed per advance call. Two interrupt targets on adjacent
 * half-lines (DI0 at frame half-line 4, tick 61776; DI1 at half-line 5, tick 77220) with the guest positioned
 * three ticks before the first: one call of 4096 shows INT0 and not INT1, the next call shows INT1. At the
 * shortest permitted half-line (HLW 342, latched from the second field at tick 8108100, 12312 ticks long)
 * the frame half-line a guest derives from one word read of DPV and DPH, 2 (DPV - 1) + (DPH > 342), advances
 * by 0 or 1 after every call of 4096 and equals its closed form: the last read of a call is the lwz at index
 * 4096 k - 2, tick 12288 k - 6, so consecutive samples are exactly 12288 ticks apart, less than a half-line. */
static int vi_one_deadline(void) {
    CHECK(4u * HALF_LINE_TICKS == 61776u /* ref:vi_di0_boundary_tick */);
    CHECK(5u * HALF_LINE_TICKS == 77220u /* ref:vi_di1_boundary_tick */);
    const uint32_t pair[] = {
        LADDR(4, VI_BASE), ADDI(8, 0, 0x1003), STH(8, 4, 0x30), ADDI(9, 0, 1), STH(9, 4, 0x32),
        STH(8, 4, 0x34), ADDI(9, 0, 430), STH(9, 4, 0x36),
        LHZ(3, 4, 0x30), LHZ(5, 4, 0x34), B(-8)
    };
    gc_machine *m = NULL; gc_registers r; gc_guest_time t; gc_progress p; uint64_t retired = 0;
    CHECK(build_ex(pair, COUNT(pair), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(advance_exact(m, &retired, 20591u /* ref:vi_one_deadline_start */, 4096));
    RUN(read_time(m, &t));
    CHECK(t.ticks == 61773u /* ref:vi_one_deadline_start_tick */);
    CHECK(gc_advance(m, 4096, &p) == GC_OK && p.retired == 4096u);
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[3] == 0x9003u /* ref:vi_one_deadline_seen_first */ &&
          r.gpr[5] == 0x1003u /* ref:vi_one_deadline_clear */);
    RUN(read_time(m, &t));
    CHECK(t.ticks == 61773u + 12288u);
    CHECK(gc_advance(m, 4096, &p) == GC_OK && p.retired == 4096u);
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[3] == 0x9003u &&
          r.gpr[5] == 0x9003u /* ref:vi_one_deadline_seen_second */);
    gc_destroy(m);

    const uint32_t sample[] = {LADDR(4, VI_BASE), ADDI(8, 0, 342), STH(8, 4, 0x06), LWZ(3, 4, 0x2C), B(-4)};
    CHECK(build_ex(sample, COUNT(sample), GC_PROFILE_HOMEBREW_VI, &m));
    uint64_t previous = 0, increments = 0, equal = 0;
    for (uint64_t call = 1; call <= 1190u; ++call) {
        CHECK(gc_advance(m, 4096, &p) == GC_OK && p.retired == 4096u && p.stop == GC_BUDGET_EXHAUSTED);
        CHECK(gc_read_registers(m, &r) == GC_OK && r.pc == ENTRY + 16u);
        RUN(read_time(m, &t));
        CHECK(t.ticks == 3u * 4096u * call);
        const uint64_t at = t.ticks - 6u;
        const uint32_t dpv = r.gpr[3] >> 16, dph = r.gpr[3] & 0xffffu;
        if (at < FIELD_TICKS) {
            CHECK(dpv == 1u + (at / HALF_LINE_TICKS) / 2u);
            continue;
        }
        const uint64_t after = at - FIELD_TICKS, wrap = 525u * 12312u;
        const uint64_t expected = after < wrap ? 525u + after / 12312u : (after - wrap) / 12312u;
        const uint64_t derived = 2u * (dpv - 1u) + (dph > HLW_MIN ? 1u : 0u);
        CHECK(derived == expected);
        if (previous && derived >= previous) {
            CHECK(derived - previous <= 1u);
            if (derived == previous) ++equal; else ++increments;
        }
        previous = derived;
    }
    CHECK(increments > 500u && equal >= 1u && previous < 20u);
    gc_destroy(m);
    return 0;
}

/* A guest programs timing registers and polls INT1 (DI1 resets to VCT 1 and HCT 1: frame half-line 0, set
 * at the frame wrap). The field that starts at tick 8108100 (index 2702700) latches the programming, so the
 * wrap is at 8108100 plus that field's length times its half-line. One machine: the exact-count method to the
 * field start, then whole calls of 4096 while more than a call remains before the exit count n, then the
 * last call, short, split as n - 1 and 1 so the pc is seen at the loop's last branch and at the exit. The
 * number of calls from the field start (the short one counts as one) is pinned and bounded; every call
 * before the last leaves the pc inside the loop. */
static int field_boundary(const struct store *stores, size_t count, uint64_t n, unsigned calls, unsigned bound) {
    uint32_t words[64]; gc_machine *m = NULL; gc_registers r; gc_progress p;
    uint64_t retired = 0; unsigned used = 0;
    const size_t size = guest_program(words, stores, count, TAIL_INT1);
    const unsigned loop = 2u + 2u * (unsigned)count;
    CHECK(size);
    CHECK(build_ex(words, size, GC_PROFILE_HOMEBREW_VI, &m));
    RUN(advance_exact(m, &retired, FIELD_RETIRED, 4096));
    while (n - retired > 4096u) {
        CHECK(gc_advance(m, 4096, &p) == GC_OK && p.retired == 4096u && p.stop == GC_BUDGET_EXHAUSTED);
        retired += 4096u; ++used;
        CHECK(gc_read_registers(m, &r) == GC_OK && r.pc >= ENTRY + 4u * loop && r.pc <= ENTRY + 4u * (loop + 2u));
    }
    ++used;
    RUN(advance_exact(m, &retired, n - 1u, 4096));
    RUN(at_count(m, retired, loop + 2u, &r));
    RUN(advance_exact(m, &retired, n, 4096));
    RUN(at_count(m, retired, loop + 3u, &r));
    CHECK(used == calls && used <= bound);
    gc_destroy(m);
    return 0;
}

/* A store to HTR0's low half reads back masked to 9 bits at once. */
static int readback_hlw(uint32_t value, uint32_t expected) {
    const uint32_t words[] = {LADDR(4, VI_BASE), ADDI(5, 0, value), STH(5, 4, 0x06), LHZ(6, 4, 0x06), B(0)};
    gc_machine *m = NULL; gc_registers r;
    RUN(run_straight(words, COUNT(words), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[6] == expected);
    gc_destroy(m);
    return 0;
}

/* The nominal half-line is 429 x 36 = 15444 ticks; HLW 342 gives 12312 and HLW 511 gives 18396. A store
 * takes effect at the next field start (tick 8108100, index 2702700). At the new field the frame half-line
 * is 525, so DPV is 263 until the first half-line of the new field has passed, and the next DPV change (to
 * 264, frame half-line 526) is at 8108100 + the new half-line: 8123544, 8120412 and 8126496. A poll for DPV of
 * at least 264 (reads at index 4 + 3 i) is left after 2707852, 2706808 and 2708836 retired. */
#define HLW429_DPV_RETIRED 2707852u /* ref:vi_hlw429_dpv_retired */
#define HLW342_DPV_RETIRED 2706808u /* ref:vi_hlw342_dpv_retired */
#define HLW511_DPV_RETIRED 2708836u /* ref:vi_hlw511_dpv_retired */
/* The next field boundary is the frame wrap, 525 half-lines after the field start: at 16216200, 14571900 and
 * 17766000. The poll for INT1 (reads at index 4 + 3 i) is left after 5405404, 4857304 and 5922004 retired,
 * which is call 660, 527 and 786 counted from the field start in calls of 4096; the longest planned field is
 * 525 x 18396 = 9657900 ticks, 9657900 / 12288 rounded up = 786 calls, inside the bound of 800. */
#define HLW429_WRAP_RETIRED 5405404u /* ref:vi_hlw429_wrap_retired */
#define HLW342_WRAP_RETIRED 4857304u /* ref:vi_hlw342_wrap_retired */
#define HLW511_WRAP_RETIRED 5922004u /* ref:vi_hlw511_wrap_retired */
#define HLW429_CALLS 660u /* ref:vi_hlw429_calls */
#define HLW342_CALLS 527u /* ref:vi_hlw342_calls */
#define HLW511_CALLS 786u /* ref:vi_hlw511_calls */
#define CALL_BOUND 800u /* ref:vi_call_bound */
/* With the nominal 525 half-lines the longest field is HLW 511: ceil(525 x 18396 / 12288) = 786. */
_Static_assert(525u * 36u * 511u / (MODEL_K * 4096u) + 1u <= CALL_BOUND, "the longest planned field fits the call bound");

/* VI-02: the timing registers (VTR, VTO, VTE, HTR0, HTR1) read back at once but take effect for timing at
 * the next field start, while the display-interrupt registers are compared live at every half-line. */
static int vi_latch_rules(void) {
    gc_machine *m = NULL; gc_registers r; uint64_t retired = 0;

    /* Mid-field HTR0: the guest waits for DPV 100 (frame half-line 198, tick 198 x 15444 = 3057912, loop left
     * after 1019309 retired), stores HLW 342, reads it back at once (342), and waits for DPV 264. The current
     * field keeps its 15444-tick half-lines, so the second field still starts at 8108100 and its first half-line
     * is the shortened 12312: the DPV change is at 8120412 and the loop is left after 2706809 retired. */
    const uint32_t htr0[] = {
        LADDR(4, VI_BASE),
        LHZ(3, 4, 0x2C), CMPLWI(3, 100), BLT(-8),
        ADDI(5, 0, 342), STH(5, 4, 0x06), LHZ(6, 4, 0x06),
        LHZ(3, 4, 0x2C), CMPLWI(3, 264), BLT(-8), B(0)
    };
    CHECK(build_ex(htr0, COUNT(htr0), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(leave_loop(m, &retired, 1019309u /* ref:vi_midhtr0_gate_retired */, 4, 5, &r));
    CHECK(r.gpr[3] == 100u);
    RUN(leave_loop(m, &retired, 2706809u /* ref:vi_midhtr0_retired */, 10, 11, &r));
    CHECK(r.gpr[6] == 342u && r.gpr[3] == 264u);
    gc_destroy(m);

    /* Mid-field VTR: a store of 0x0EF6 (equalization 6, active 239) after DPV 2 (loop left after 10301
     * retired, so the store is at tick 30906, inside the first field) reads back 0x0EF6 at once. The first
     * field keeps 525 half-lines: INT0 (VCT 263, HCT 430 from reset, half-line 525) is seen at the field start
     * (left after 2702705 retired) and DPV is then 263. The second field latches 3 x 6 + 25 + 2 x 239 + 2 =
     * 523 half-lines, so DPV reads 524 from frame half-line 1046 (tick 16154424, a poll for 524 or more is
     * left after 5384811 retired) until the frame wraps at 8108100 + 523 x 15444 = 16185312, where DPV reads 1
     * (left after 5395107 retired); applying the write at once would wrap at 1046 x 15444 = 16154424 and
     * ignoring it at 16216200. */
    const uint32_t vtr[] = {
        LADDR(4, VI_BASE),
        LHZ(3, 4, 0x2C), CMPLWI(3, 2), BLT(-8),
        ADDI(5, 0, 0x0EF6), STH(5, 4, 0x00), LHZ(6, 4, 0x00),
        LHZ(3, 4, 0x30), ANDI_(0, 3, 0x8000), BEQ(-8),
        LHZ(7, 4, 0x2C),
        LHZ(3, 4, 0x2C), CMPLWI(3, 524), BLT(-8),
        LHZ(3, 4, 0x2C), CMPLWI(3, 524), BGE(-8),
        B(0)
    };
    retired = 0;
    CHECK(build_ex(vtr, COUNT(vtr), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(leave_loop(m, &retired, 10301u /* ref:vi_midvtr_gate_retired */, 4, 5, &r));
    RUN(advance_exact(m, &retired, retired + 3u, 4096));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[6] == 0x0EF6u /* ref:vi_midvtr_readback */);
    RUN(leave_loop(m, &retired, 2702705u /* ref:vi_midvtr_int0_retired */, 10, 11, &r));
    RUN(advance_exact(m, &retired, retired + 1u, 4096));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[7] == 263u /* ref:vi_midvtr_dpv_field_start */);
    RUN(leave_loop(m, &retired, 5384811u /* ref:vi_midvtr_dpv524_retired */, 14, 15, &r));
    CHECK(r.gpr[3] == 524u /* ref:vi_midvtr_dpv_before_wrap */);
    RUN(leave_loop(m, &retired, 5395107u /* ref:vi_midvtr_wrap_retired */, 17, 18, &r));
    CHECK(r.gpr[3] == 1u);
    gc_destroy(m);

    /* Mid-field DI0: after DPV 2 (left after 10301 retired) the guest stores DI0 = VCT 3, HCT 1, frame
     * half-line 4. The compare is live, so INT0 is seen at tick 61776 in the same field (index 20592, left
     * after 20595 retired); latching the display-interrupt registers at the field start would delay it to
     * 16216200 + 61776 = 16277976. */
    const uint32_t di0[] = {
        LADDR(4, VI_BASE),
        LHZ(3, 4, 0x2C), CMPLWI(3, 2), BLT(-8),
        ADDI(5, 0, 0x1003), STH(5, 4, 0x30), ADDI(6, 0, 1), STH(6, 4, 0x32),
        LHZ(3, 4, 0x30), ANDI_(0, 3, 0x8000), BEQ(-8), B(0)
    };
    retired = 0;
    CHECK(build_ex(di0, COUNT(di0), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(leave_loop(m, &retired, 10301u, 4, 5, &r));
    RUN(leave_loop(m, &retired, 20595u /* ref:vi_middi0_retired */, 11, 12, &r));
    CHECK(r.gpr[3] == 0x9003u);
    gc_destroy(m);
    return 0;
}

/* VI-02: guest misprogramming never divides by zero, hangs or reads out of bounds. */
static int vi_misprogramming(void) {
    /* HTR0 low reads back masked to 9 bits at once. */
    const struct { uint32_t stored, read; } readbacks[] = {
        {0u, 0u}, {1u, 1u}, {341u, 341u}, {342u, 342u}, {511u, 511u}, {0x0200u, 0u}, {0x03FFu, 0x01FFu}
    };
    for (size_t i = 0; i < COUNT(readbacks); ++i) RUN(readback_hlw(readbacks[i].stored, readbacks[i].read));

    /* Half-line width: values below 342 (and the masked 0x0200) latch the nominal 429; 342 and 511 are
     * kept; the masked 0x03FF is 511. Each is observed by the exact count of the next DPV change. */
    const struct { uint32_t stored; uint64_t dpv_retired; } widths[] = {
        {0u, HLW429_DPV_RETIRED}, {1u, HLW429_DPV_RETIRED}, {341u, HLW429_DPV_RETIRED},
        {0x0200u, HLW429_DPV_RETIRED}, {HLW_MIN, HLW342_DPV_RETIRED}, {HLW_MAX, HLW511_DPV_RETIRED},
        {0x03FFu, HLW511_DPV_RETIRED},
    };
    for (size_t i = 0; i < COUNT(widths); ++i) {
        const struct store stores[] = {{0x06, widths[i].stored}};
        RUN(poll_vector(stores, 1, TAIL_DPV264, widths[i].dpv_retired, 264u));
    }

    /* The field that follows the latch reaches its end within the call bound, with the exact exit count. */
    const struct store w0[] = {{0x06, 0u}}, w342[] = {{0x06, HLW_MIN}}, w511[] = {{0x06, HLW_MAX}};
    RUN(field_boundary(w0, 1, HLW429_WRAP_RETIRED, HLW429_CALLS, CALL_BOUND));
    RUN(field_boundary(w342, 1, HLW342_WRAP_RETIRED, HLW342_CALLS, CALL_BOUND));
    RUN(field_boundary(w511, 1, HLW511_WRAP_RETIRED, HLW511_CALLS, CALL_BOUND));

    /* Field length: all-zero timing registers and the all-maximum programming (3 x 15 + 1023 + 2 x 1023 +
     * 1023 = 4137 half-lines, over 2047) both latch 525, so the wrap stays at 16216200 and the poll for INT1
     * (reads at index 12 + 3 i) is left after 5405403 retired, call 660. */
    const struct store zero[] = {{0x00, 0}, {0x0C, 0}, {0x0E, 0}, {0x10, 0}, {0x12, 0}};
    const struct store maximum[] = {{0x00, 0x3FFF}, {0x0C, 0x3FF}, {0x0E, 0x3FF}, {0x10, 0x3FF}, {0x12, 0x3FF}};
    RUN(field_boundary(zero, COUNT(zero), 5405403u /* ref:vi_fallback_wrap_retired */, HLW429_CALLS, CALL_BOUND));
    RUN(field_boundary(maximum, COUNT(maximum), 5405403u, HLW429_CALLS, CALL_BOUND));

    /* The largest kept field is 2047 half-lines (VTR active 1 for 2, VTE post 1022 and pre 1023: 2 + 1022 +
     * 1023 = 2047), so the wrap is at 8108100 + 2047 x 15444 = 39721968 (index 13240656; the poll reads at
     * index 8 + 3 i, i = 4413550 reads at 13240658, left after 13240661 retired, call 2573 from the field
     * start, a legitimately long field and so outside the 800-call bound of the fallbacks). One more half-line
     * (post 1023, sum 2048) falls back to 525, so the wrap is at 16216200 and the poll is left after
     * 5405405 retired, call 660. */
    const struct store longest[] = {{0x00, 0x0010}, {0x10, 0x03FE}, {0x12, 0x03FF}};
    const struct store over[] = {{0x00, 0x0010}, {0x10, 0x03FF}, {0x12, 0x03FF}};
    RUN(field_boundary(longest, COUNT(longest), 13240661u /* ref:vi_field2047_retired */,
                       2573u /* ref:vi_field2047_calls */, 2600u));
    RUN(field_boundary(over, COUNT(over), 5405405u /* ref:vi_field2048_retired */, HLW429_CALLS, CALL_BOUND));

    /* Equalization is a four-bit field: VTR 0x004F (equalization 15, active 4) makes the second field 3 x 15 +
     * 25 + 2 x 4 + 2 = 80 half-lines, so the wrap is at 8108100 + 80 x 15444 = 9343620 (index 3114540; the poll
     * reads at index 4 + 3 i, i = 1038179 reads at 3114541, tick 9343623), left after 3114544 retired. A field
     * latched from a three-bit equalization (7) would be 56 half-lines and wrap at 8972964. */
    const struct store equalization[] = {{0x00, 0x004F}};
    RUN(poll_vector(equalization, 1, TAIL_INT1, 3114544u /* ref:vi_eq15_wrap_retired */,
                    0x9001u /* ref:vi_eq15_seen */));

    /* The interrupt compare: VCT 3 and HCT 0, 429, 430 and 1023. The target is frame half-line 2 x 2 +
     * (HCT > 429): half-line 4, tick 61776 (index 20592, left after 20595 retired) for HCT 0 and 429, half-line
     * 5, tick 77220 (index 25740, left after 25743) for 430 and 1023. The half-line width compared against is
     * the latched one: with HLW 342 stored but not yet latched, HCT 400 still selects half-line 4 (an
     * immediate HLW would select half-line 5): left after 20597 retired (reads at index 8 + 3 i). */
    const struct { uint32_t hct; uint64_t retired; } targets[] = {
        {0u /* ref:vi_hct_zero */, 20595u /* ref:vi_vct3_first_retired */},
        {429u /* ref:vi_hct_nominal */, 20595u},
        {430u /* ref:vi_hct_past */, 25743u /* ref:vi_vct3_second_retired */},
        {1023u /* ref:vi_hct_max */, 25743u},
    };
    for (size_t i = 0; i < COUNT(targets); ++i) {
        const struct store stores[] = {{0x30, 0x1003}, {0x32, targets[i].hct}};
        RUN(poll_vector(stores, 2, TAIL_INT0, targets[i].retired, 0x9003u /* ref:vi_vct3_seen */));
    }
    const struct store latched[] = {{0x06, HLW_MIN}, {0x30, 0x1003}, {0x32, 400}};
    RUN(poll_vector(latched, 3, TAIL_INT0, 20597u /* ref:vi_hct_latched_retired */, 0x9003u));
    /* In the second field the latched width is 342: VCT 264 and HCT 400 (400 > 342) select frame half-line
     * 2 x 263 + 1 = 527, tick 8108100 + 2 x 12312 = 8132724 (index 2710908; reads at index 8 + 3 i, i = 903634
     * reads at 2710910, left after 2710913 retired); the nominal 429 would select half-line 526. */
    const struct store field1[] = {{0x06, HLW_MIN}, {0x30, 0x1108}, {0x32, 400}};
    RUN(poll_vector(field1, 3, TAIL_INT0, 2710913u /* ref:vi_hct_field1_retired */,
                    0x9108u /* ref:vi_field1_seen */));
    /* The status is set by the beam whether or not the enable bit is: ENB clear, VCT 3, HCT 1 is seen at 61776. */
    const struct store disabled[] = {{0x30, 0x0003}, {0x32, 1}};
    RUN(poll_vector(disabled, 2, TAIL_INT0, 20595u, 0x8003u /* ref:vi_disabled_seen */));

    /* VCT 0 and VCT 1023 never fire within a frame (and a frame and a bit more here): the guest polls both
     * DI0 (VCT 0) and DI1 (VCT 1023) for 1400 calls, longer than a frame (16216200 / 12288 = 1320 calls), and
     * never sees a status bit. The VCT 1 and HCT 1 control that does fire at the wrap is in vi_timing_closed_form. */
    const uint32_t none[] = {
        LADDR(4, VI_BASE), ADDI(5, 0, 0x1000), STH(5, 4, 0x30), ADDI(6, 0, 1), STH(6, 4, 0x32),
        ADDI(5, 0, 0x13FF), STH(5, 4, 0x34), STH(6, 4, 0x36),
        LHZ(3, 4, 0x30), LHZ(8, 4, 0x34), OR(7, 3, 8), ANDI_(0, 7, 0x8000), BEQ(-16), B(0)
    };
    gc_machine *m = NULL; gc_registers r; gc_progress p; gc_guest_time t;
    CHECK(build_ex(none, COUNT(none), GC_PROFILE_HOMEBREW_VI, &m));
    for (unsigned call = 1; call <= 1400u; ++call) {
        CHECK(gc_advance(m, 4096, &p) == GC_OK && p.retired == 4096u && p.stop == GC_BUDGET_EXHAUSTED);
        CHECK(gc_read_registers(m, &r) == GC_OK && r.pc >= ENTRY + 36u && r.pc <= ENTRY + 52u);
        CHECK(!(r.gpr[3] & 0x8000u) && !(r.gpr[8] & 0x8000u));
    }
    RUN(read_time(m, &t));
    CHECK(t.ticks == 3u * 4096u * 1400u && t.ticks > FRAME_TICKS);
    gc_destroy(m);

    /* A field of one half-line: VTR zero and the odd and even registers summing to 1 give fields of one
     * half-line, so the parity alternates at every boundary from the field start. INT1 (VCT 1, HCT 1:
     * half-line 0) is set whenever the parity returns to 0: at 8108100 + 15444 = 8123544 (index 2707848;
     * the poll reads at index 12 + 3 i, i = 902612 reads there exactly, left after 2707851 retired),
     * cleared by a store of 0x1001 (re-read 0x1001), and again two half-lines later, at 8108100 + 3 x 15444
     * = 8154432 (index 2718144; the second poll reads at index 2707853 + 3 j, j = 3431 reads at 2718146,
     * left after 2718149 retired). DPV reads 1 there and stays below 2 for 1500 more calls, far beyond a
     * frame. */
    const uint32_t one[] = {
        LADDR(4, VI_BASE),
        ADDI(5, 0, 0), STH(5, 4, 0x00), STH(5, 4, 0x0C), ADDI(5, 0, 1), STH(5, 4, 0x0E),
        ADDI(5, 0, 0), STH(5, 4, 0x10), ADDI(5, 0, 1), STH(5, 4, 0x12),
        ADDI(9, 0, 0x1001),
        LHZ(3, 4, 0x34), ANDI_(0, 3, 0x8000), BEQ(-8),
        STH(9, 4, 0x34), LHZ(7, 4, 0x34),
        LHZ(8, 4, 0x34), ANDI_(0, 8, 0x8000), BEQ(-8),
        LHZ(10, 4, 0x2C),
        LHZ(3, 4, 0x2C), CMPLWI(3, 2), BLT(-8), B(0)
    };
    uint64_t retired = 0;
    CHECK(build_ex(one, COUNT(one), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(leave_loop(m, &retired, 2707851u /* ref:vi_sum1_first_retired */, 14, 15, &r));
    CHECK(r.gpr[3] == 0x9001u);
    RUN(advance_exact(m, &retired, retired + 2u, 4096));
    RUN(at_count(m, retired, 17, &r));
    CHECK(r.gpr[7] == 0x1001u);
    RUN(leave_loop(m, &retired, 2718149u /* ref:vi_sum1_second_retired */, 19, 20, &r));
    CHECK(r.gpr[8] == 0x9001u);
    RUN(advance_exact(m, &retired, retired + 1u, 4096));
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[10] == 1u);
    for (unsigned call = 0; call < 1500u; ++call) {
        CHECK(gc_advance(m, 4096, &p) == GC_OK && p.retired == 4096u && p.stop == GC_BUDGET_EXHAUSTED);
        CHECK(gc_read_registers(m, &r) == GC_OK && r.pc >= ENTRY + 4u * 21u && r.pc <= ENTRY + 4u * 23u);
        CHECK(r.gpr[3] == 1u);
    }
    gc_destroy(m);
    return vi_latch_rules();
}

/* The table of INT status words a frame-long polling guest records. A guest polls DI0 (VCT 2, HCT 1: half-line
 * 2, tick 30888) and DI1 (VCT 263, HCT 430: half-line 525, tick 8108100); at each detection it stores TBL into
 * a RAM table and clears that status. */
#define TABLE_ADDRESS (CACHED_BASE + UINT32_C(0x10000))
static const uint32_t split_program[] = {
    LADDR(4, VI_BASE), LADDR(9, TABLE_ADDRESS),
    ADDI(5, 0, 0x1002), STH(5, 4, 0x30), ADDI(6, 0, 1), STH(6, 4, 0x32),
    ADDI(11, 0, 0x1107), STH(11, 4, 0x34), ADDI(12, 0, 0x1AE), STH(12, 4, 0x36),
    /* 12 */ LHZ(3, 4, 0x30), ANDI_(0, 3, 0x8000), BEQ(20),
    MFSPR(7, 268), STW(7, 9, 0), ADDI(9, 9, 4), STH(5, 4, 0x30),
    /* 19 */ LHZ(3, 4, 0x34), ANDI_(0, 3, 0x8000), BEQ(-36),
    MFSPR(7, 268), STW(7, 9, 0), ADDI(9, 9, 4), STH(11, 4, 0x34), B(-56)
};

struct frame_state { struct final_state state; uint8_t table[16]; };

/* Run the program for exactly total retired instructions under a repeating schedule; each call's budget is
 * min(schedule value, instructions left), so every schedule stops at exactly the same total. */
static int run_frame(const uint32_t *schedule, size_t length, uint64_t total, struct frame_state *s) {
    gc_machine *m = NULL; gc_progress p; gc_guest_time t; gc_control_registers lr; gc_count_registers ctr;
    uint64_t retired = 0;
    CHECK(build_ex(split_program, COUNT(split_program), GC_PROFILE_HOMEBREW_VI, &m));
    for (size_t call = 0; retired < total; ++call) {
        uint32_t budget = schedule[call % length];
        if (budget > total - retired) budget = (uint32_t)(total - retired);
        CHECK(gc_advance(m, budget, &p) == GC_OK && p.retired == budget);
        retired += p.retired;
        s->state.stop = p.stop; s->state.instruction = p.instruction;
    }
    CHECK(gc_read_registers(m, &s->state.registers) == GC_OK && gc_read_control_registers(m, &lr) == GC_OK &&
          gc_read_count_registers(m, &ctr) == GC_OK);
    s->state.lr = lr.lr; s->state.ctr = ctr.ctr;
    RUN(read_time(m, &t));
    s->state.ticks = t.ticks; s->state.timebase = t.timebase;
    CHECK(gc_read_memory(m, TABLE_ADDRESS, s->table, sizeof(s->table)) == GC_OK);
    gc_destroy(m);
    return 0;
}

/* VI-02 and TIME-02: the call split changes nothing. One frame (5405400 retired, 16216200 ticks) under the
 * schedules all-1, all-17, all-4096 and the repeating mix gives the same registers, CR, PC, LR, CTR, stop,
 * instruction, ticks, timebase and recorded table. The first detection: the DI0 poll reads at index 12 + 6 i,
 * i = 1714 reads at 10296 (tick 30888 exactly), andi and the not-taken branch follow and the mfspr is index
 * 10299, so TBL = floor(10299 / 4) = 2574 (a strict comparison would record 2576); the second: the DI1 poll
 * reads at index 10309 + 6 j, j = 448732 reads at 2702701 (tick 8108103), the mfspr is index 2702704 and
 * TBL = floor(2702704 / 4) = 675676. Exactly two detections happen in the frame. */
static int vi_split_invariance(void) {
    const uint64_t total = 2u * FIELD_RETIRED; /* 5405400, one frame */
    const uint32_t mix[] = {1u, 17u, 4096u, 3u, 4095u};
    const uint32_t one[] = {1u}, seventeen[] = {17u}, cap[] = {4096u};
    const struct { const uint32_t *budgets; size_t length; } schedules[] = {
        {one, 1}, {seventeen, 1}, {cap, 1}, {mix, COUNT(mix)},
    };
    struct frame_state first, now;
    for (size_t i = 0; i < COUNT(schedules); ++i) {
        RUN(run_frame(schedules[i].budgets, schedules[i].length, total, i ? &now : &first));
        if (i) {
            RUN(same_state(&first.state, &now.state));
            CHECK(memcmp(first.table, now.table, sizeof(first.table)) == 0);
        }
    }
    uint32_t entries[4];
    for (size_t i = 0; i < COUNT(entries); ++i)
        entries[i] = ((uint32_t)first.table[4 * i] << 24) | ((uint32_t)first.table[4 * i + 1] << 16) |
                     ((uint32_t)first.table[4 * i + 2] << 8) | first.table[4 * i + 3];
    CHECK(entries[0] == 2574u /* ref:split_first_entry */);
    CHECK(entries[1] == 675676u /* ref:split_second_entry */);
    CHECK(entries[2] == 0u && entries[3] == 0u);
    CHECK(first.state.registers.gpr[9] == TABLE_ADDRESS + 8u);
    CHECK(first.state.ticks == 3u * total && first.state.ticks == FRAME_TICKS);
    CHECK(first.state.stop == GC_BUDGET_EXHAUSTED && first.state.instruction == 0);
    return 0;
}


/* ---- MMIO-01 and VI-02: the write-stream fuzz. ----
 * A fixed seed (the seed of the Phase 13 homebrew campaign) drives xorshift32 and builds FUZZ_PROGRAMS guest programs of
 * 64 words from pointer loads, value loads, stores of widths 1, 2 and 4, loads, indexed loads and small
 * arithmetic. Programs of the first two modes touch only valid places (mapped VI halves and aligned RAM
 * through both aliases) and either loop back to their first word or spin; programs of the last two modes
 * point at anything (odd offsets, VI holes, other devices, the RAM edges, any address). Each program runs to
 * FUZZ_RETIRED retired instructions, or to its first sticky stop, under the schedules all-1, all-17 and
 * all-4096. There is no per-program oracle: the three runs must agree in every register, CR, PC, LR, CTR, stop,
 * instruction, ticks, timebase and the RAM window; ticks are K per retired instruction; a stop is one of the
 * four existing values and a sticky stop retires nothing on a repeat call. Counting the outcome classes
 * keeps the campaign from being vacuous.
 *
 * Reach. FUZZ_RETIRED is 36864 ticks, far short of the first field start (tick 8108100, index 2702700), so
 * the short campaign covers the register file under three call splits and the first few half-line boundaries
 * (the display-interrupt compares), and it never reaches a field start or a timing-register latch. A second,
 * long campaign does: FUZZ_LONG_PROGRAMS programs of the clean loop kind run a counted loop for
 * FUZZ_LONG_LOOP retired instructions, past the first field start and tens of half-lines into the second
 * field, then read the four display-interrupt registers and DPV once and spin, under the same three schedules.
 * Its non-vacuity gate counts the programs whose final registers show a set interrupt status and the programs
 * whose DPV departs from the nominal beam (so a programmed timing register was latched at the field start and
 * a changed half-line width was in force), and fails when either class is empty. */
#define FUZZ_SEED UINT32_C(0x5ec0b1e3)
#define FUZZ_PROGRAMS 192u
#define FUZZ_RETIRED 12288u
#define FUZZ_WINDOW 4096u
#define FUZZ_LONG_SEED UINT32_C(0x1b873593)
#define FUZZ_LONG_PROGRAMS 6u
#define FUZZ_LONG_LOOP (FIELD_RETIRED + 150000u)
#define FUZZ_LONG_RETIRED (FUZZ_LONG_LOOP + 64u)

static uint32_t next_input(uint32_t *seed) {
    uint32_t x = *seed;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    *seed = x; return x;
}

struct fuzz_program { uint32_t words[64]; size_t n; uint32_t seed; char kind[16]; };

static void fz_emit(struct fuzz_program *f, uint32_t word) { f->words[f->n++] = word; }

static void fz_address(struct fuzz_program *f, unsigned reg, uint32_t address) {
    fz_emit(f, LIS(reg, address >> 16));
    fz_emit(f, ORI(reg, reg, address & UINT32_C(0xffff)));
}

/* Anywhere a wild program may point: mapped and unmapped, aligned and not. */
static uint32_t fz_wild_address(uint32_t *seed) {
    const uint32_t pick = next_input(seed) % 8u;
    const uint32_t r = next_input(seed);
    switch (pick) {
    case 0: return VI_BASE + (r % 0x80u) * 2u;
    case 1: return VI_BASE + r % 0x100u;
    case 2: return UNCACHED_BASE + 0x10000u + r % FUZZ_WINDOW;
    case 3: return CACHED_BASE + 0x10000u + r % FUZZ_WINDOW;
    case 4: return UNCACHED_BASE + RAM_BYTES - 4u + r % 8u;
    case 5: return HW_BASE + r % 0x10000u;
    case 6: return CACHED_BASE - 4u + r % 8u;
    default: return r;
    }
}

/* A valid place: a mapped VI half (kind V) or an aligned word of RAM in the 4 KiB window (kind R). */
static void fz_pointer(struct fuzz_program *f, unsigned reg, int clean) {
    uint32_t *seed = &f->seed;
    if (!clean) { f->kind[reg] = 0; fz_address(f, reg, fz_wild_address(seed)); return; }
    const uint32_t pick = next_input(seed), r = next_input(seed);
    if (pick & 1u) {
        f->kind[reg] = 'V';
        fz_address(f, reg, VI_BASE + vi_rows[r % COUNT(vi_rows)].offset);
    } else {
        f->kind[reg] = 'R';
        fz_address(f, reg, ((pick & 2u) ? UNCACHED_BASE : CACHED_BASE) + 0x10000u + (r % (FUZZ_WINDOW / 4u)) * 4u);
    }
}

/* One operation of one to three words. r4..r7 hold pointers, r8..r11 data, r12 the index, r13 and r14 arithmetic,
 * r16..r19 load destinations. In clean programs r12 stays 0 and every access is valid for the pointer's kind. */
static void fz_op(struct fuzz_program *f, int clean) {
    uint32_t *seed = &f->seed;
    const unsigned ptr = 4u + next_input(seed) % 4u;
    const unsigned data = 8u + next_input(seed) % 4u;
    const uint32_t pick = next_input(seed) % 6u;
    const uint32_t a = next_input(seed), b = next_input(seed);
    const int half_only = clean && f->kind[ptr] == 'V';
    const uint32_t d = clean ? 0u : a % 12u - 4u;
    switch (pick) {
    case 0: fz_pointer(f, ptr, clean); break;
    case 1: fz_address(f, data, a); break;
    case 2: fz_emit(f, ADDI(data, 0, a % 4u | ((b & 1u) << 12))); break;
    case 3: {
        const unsigned width = half_only ? 2u : 1u << (a % 3u);
        fz_emit(f, width == 1u ? STB(data, ptr, d) : (width == 2u ? STH(data, ptr, d) : STW(data, ptr, d)));
        break;
    }
    case 4: {
        const unsigned dest = 16u + b % 4u;
        const unsigned form = half_only ? 0u : a % 3u;
        fz_emit(f, form == 0u ? LHZ(dest, ptr, d) : (form == 1u ? LWZ(dest, ptr, d) : LWZX(dest, ptr, 12)));
        break;
    }
    default: fz_emit(f, ADDI(13u + a % 2u, data, b % 64u)); break;
    }
}

static void fz_build(uint32_t *seed, unsigned mode, uint32_t *words) {
    struct fuzz_program f;
    const int clean = mode < 2u, loop = mode % 2u == 0u;
    memset(&f, 0, sizeof(f));
    f.seed = *seed;
    for (unsigned reg = 4; reg < 8; ++reg) fz_pointer(&f, reg, clean);
    const uint32_t index = next_input(&f.seed) % 16u;
    fz_emit(&f, ADDI(12, 0, clean ? 0u : index));
    while (f.n + 3u <= 63u) fz_op(&f, clean);
    while (f.n < 63u) fz_emit(&f, ORI(0, 0, 0));
    fz_emit(&f, loop ? B(-4 * 63) : B(0));
    memcpy(words, f.words, sizeof(f.words));
    *seed = f.seed;
}

struct fuzz_end { struct final_state state; uint64_t retired; uint8_t window[FUZZ_WINDOW]; };

/* One program on a fresh machine to limit retired or its first sticky stop, in calls of at most budget. */
static int fuzz_run(const uint32_t *words, uint32_t budget, uint64_t limit, struct fuzz_end *e) {
    gc_machine *m = NULL; gc_progress p; gc_guest_time t; gc_control_registers lr; gc_count_registers ctr;
    uint64_t retired = 0;
    CHECK(build_ex(words, 64, GC_PROFILE_HOMEBREW_VI, &m));
    e->state.stop = GC_BUDGET_EXHAUSTED; e->state.instruction = 0;
    while (retired < limit) {
        uint32_t call = budget;
        if (call > limit - retired) call = (uint32_t)(limit - retired);
        CHECK(gc_advance(m, call, &p) == GC_OK && p.retired <= call);
        retired += p.retired;
        e->state.stop = p.stop; e->state.instruction = p.instruction;
        CHECK(p.stop == GC_BUDGET_EXHAUSTED || p.stop == GC_UNSUPPORTED || p.stop == GC_MEMORY_FAULT ||
              p.stop == GC_FETCH_FAULT);
        if (p.stop != GC_BUDGET_EXHAUSTED) break;
        CHECK(p.retired == call);
    }
    e->retired = retired;
    CHECK(gc_read_registers(m, &e->state.registers) == GC_OK && gc_read_control_registers(m, &lr) == GC_OK &&
          gc_read_count_registers(m, &ctr) == GC_OK);
    e->state.lr = lr.lr; e->state.ctr = ctr.ctr;
    RUN(read_time(m, &t));
    e->state.ticks = t.ticks; e->state.timebase = t.timebase;
    CHECK(t.ticks == MODEL_K * retired && t.timebase == t.ticks / MODEL_TB_DIVISOR);
    CHECK(gc_read_memory(m, CACHED_BASE + 0x10000u, e->window, FUZZ_WINDOW) == GC_OK);
    if (e->state.stop != GC_BUDGET_EXHAUSTED) { /* sticky: a repeat call retires nothing and changes nothing */
        gc_registers again; gc_guest_time later;
        CHECK(gc_advance(m, 7, &p) == GC_OK && p.retired == 0 && p.stop == e->state.stop &&
              p.instruction == e->state.instruction);
        CHECK(gc_read_registers(m, &again) == GC_OK && memcmp(&again, &e->state.registers, sizeof(again)) == 0);
        RUN(read_time(m, &later));
        CHECK(later.ticks == t.ticks);
    }
    gc_destroy(m);
    return 0;
}

/* A long clean program: r3 = the iteration count; r30 = the VI block and six stores of random in-range values
 * to the timing registers (VTR, the odd and even blanking halves and HTR0 low, so a field start latches a
 * beam of another shape; later random stores of the loop may overwrite them); then a counted loop (bdnz) over
 * the pointer loads, the index and random valid operations of the clean kind; then, after the loop, one read
 * each of DI0 to DI3 (r20 to r23) and DPV (r24) and a spin. The counted loop runs iterations x (loop length)
 * <= FUZZ_LONG_LOOP retired instructions; *dpv_index is the retired count before the DPV read, so the beam
 * position of that read is known. */
static void fz_build_long(uint32_t *seed, uint32_t *words, uint64_t *dpv_index) {
    struct fuzz_program f;
    const size_t counter = 3;
    memset(&f, 0, sizeof(f));
    f.seed = *seed;
    f.n = counter; /* the iteration count is patched in below */
    fz_address(&f, 30, VI_BASE);
    const uint32_t r = next_input(&f.seed), s = next_input(&f.seed);
    const struct { uint32_t offset, value; } timing[] = {
        {0x00, ((1u + r % 300u) << 4) | (s % 16u)}, {0x0C, (r >> 9) % 8u}, {0x0E, (r >> 12) % 64u},
        {0x10, (s >> 9) % 8u}, {0x12, (s >> 12) % 64u}, {0x06, HLW_MIN + (r >> 20) % (HLW_MAX - HLW_MIN + 1u)},
    };
    for (size_t i = 0; i < COUNT(timing); ++i) {
        fz_emit(&f, ADDI(31, 0, timing[i].value));
        fz_emit(&f, STH(31, 30, timing[i].offset));
    }
    const size_t start = f.n;
    for (unsigned reg = 4; reg < 8; ++reg) fz_pointer(&f, reg, 1);
    fz_emit(&f, ADDI(12, 0, 0));
    while (f.n + 3u <= 64u - 1u - 8u) fz_op(&f, 1);
    while (f.n < 64u - 1u - 8u) fz_emit(&f, ORI(0, 0, 0));
    const size_t loop_length = f.n + 1u - start; /* the bdnz is the last word of the loop */
    const uint32_t iterations = (uint32_t)(FUZZ_LONG_LOOP / loop_length);
    fz_emit(&f, BDNZ(-4 * (int)(loop_length - 1u)));
    fz_address(&f, 4, VI_BASE);
    fz_emit(&f, LHZ(20, 4, 0x30)); fz_emit(&f, LHZ(21, 4, 0x34));
    fz_emit(&f, LHZ(22, 4, 0x38)); fz_emit(&f, LHZ(23, 4, 0x3C));
    fz_emit(&f, LHZ(24, 4, 0x2C));
    fz_emit(&f, B(0));
    f.words[0] = LIS(3, iterations >> 16); f.words[1] = ORI(3, 3, iterations & UINT32_C(0xffff));
    f.words[2] = MTCTR(3);
    *dpv_index = start + (uint64_t)iterations * loop_length + 2u + 4u;
    memcpy(words, f.words, sizeof(f.words));
    *seed = f.seed;
}

/* The long campaign: every program must agree under the three schedules (registers, CR, PC, LR, CTR, ticks,
 * time base and the RAM window), run past the first field start, and the gate counts what it reached. */
static int fuzz_long(void) {
    static struct fuzz_end ends[3];
    const uint32_t budgets[3] = {1u, 17u, 4096u};
    uint32_t seed = FUZZ_LONG_SEED;
    unsigned status_set = 0, timing_changed = 0;
    for (unsigned program = 0; program < FUZZ_LONG_PROGRAMS; ++program) {
        uint32_t words[64]; uint64_t dpv_index;
        fz_build_long(&seed, words, &dpv_index);
        for (size_t i = 0; i < COUNT(ends); ++i) RUN(fuzz_run(words, budgets[i], FUZZ_LONG_RETIRED, &ends[i]));
        for (size_t i = 1; i < COUNT(ends); ++i) {
            RUN(same_state(&ends[0].state, &ends[i].state));
            CHECK(ends[0].retired == ends[i].retired);
            CHECK(memcmp(ends[0].window, ends[i].window, FUZZ_WINDOW) == 0);
        }
        const struct final_state *s = &ends[0].state;
        CHECK(s->stop == GC_BUDGET_EXHAUSTED && ends[0].retired == FUZZ_LONG_RETIRED);
        CHECK(s->ticks == MODEL_K * FUZZ_LONG_RETIRED && s->ticks > FIELD_TICKS + 20u * HALF_LINE_TICKS);
        for (unsigned reg = 20; reg < 24; ++reg) if (s->registers.gpr[reg] & 0x8000u) { ++status_set; break; }
        const uint64_t nominal = 1u + ((MODEL_K * dpv_index / HALF_LINE_TICKS) % 1050u) / 2u;
        if (s->registers.gpr[24] != nominal) ++timing_changed;
    }
    /* Not vacuous: some program ended with an interrupt status set, and some program's programmed timing was
     * latched at the field start (its beam no longer follows the nominal one). */
    CHECK(status_set >= 1u && timing_changed >= 1u);
    return 0;
}

static int mmio_stream_fuzz(void) {
    static struct fuzz_end ends[3];
    const uint32_t budgets[3] = {1u, 17u, 4096u};
    uint32_t seed = FUZZ_SEED;
    unsigned faults = 0, exhausted = 0, other = 0, clean_exhausted = 0;
    for (unsigned program = 0; program < FUZZ_PROGRAMS; ++program) {
        uint32_t words[64];
        fz_build(&seed, program % 4u, words);
        for (size_t i = 0; i < COUNT(ends); ++i) RUN(fuzz_run(words, budgets[i], FUZZ_RETIRED, &ends[i]));
        for (size_t i = 1; i < COUNT(ends); ++i) {
            RUN(same_state(&ends[0].state, &ends[i].state));
            CHECK(ends[0].retired == ends[i].retired);
            CHECK(memcmp(ends[0].window, ends[i].window, FUZZ_WINDOW) == 0);
        }
        if (ends[0].state.stop == GC_MEMORY_FAULT) ++faults;
        else if (ends[0].state.stop == GC_BUDGET_EXHAUSTED) { ++exhausted; if (program % 4u < 2u) ++clean_exhausted; }
        else ++other;
    }
    /* Not vacuous: the campaign reaches both outcomes, and the programs that touch only valid places never fault. */
    CHECK(faults >= 1u && exhausted >= 1u);
    CHECK(clean_exhausted == FUZZ_PROGRAMS / 2u);
    CHECK(faults + exhausted + other == FUZZ_PROGRAMS);
    return fuzz_long();
}

/* Deliberately wrong expectation for the harness: 1000 retired instructions are 3000 model ticks,
 * not twice the retired count. */
static int wrong_result(void) {
    const uint32_t words[] = {B(0)};
    gc_machine *m = NULL; gc_progress p; gc_guest_time t;
    active = "wrong_result";
    CHECK(build_ex(words, COUNT(words), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(gc_advance(m, 1000, &p) == GC_OK && p.retired == 1000 && p.stop == GC_BUDGET_EXHAUSTED);
    RUN(read_time(m, &t));
    ++checks;
    if (t.ticks != 2u * p.retired) {
        fprintf(stderr, "EXPECTED_TIME_WRONG_RESULT observed=%llu expected=%llu\n",
                (unsigned long long)t.ticks, (unsigned long long)(2u * p.retired));
        gc_destroy(m); return 42;
    }
    gc_destroy(m); return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"time_profile_caps", time_profile_caps},
        {"time_options_contract", time_options_contract},
        {"time_guest_time", time_guest_time},
        {"time_base_vectors", time_base_vectors},
        {"time_base_refusals", time_base_refusals},
        {"time_base_split", time_base_split},
        {"window_alias_matrix", window_alias_matrix},
        {"window_fault_postconditions", window_fault_postconditions},
        {"flat_profile_unchanged", flat_profile_unchanged},
        {"vi_register_table", vi_register_table},
        {"mmio_width_matrix", mmio_width_matrix},
        {"vi_timing_closed_form", vi_timing_closed_form},
        {"vi_split_invariance", vi_split_invariance},
        {"vi_one_deadline", vi_one_deadline},
        {"vi_misprogramming", vi_misprogramming},
        {"mmio_stream_fuzz", mmio_stream_fuzz},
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
