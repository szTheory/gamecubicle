/* FORM-01 vectors: independent ISA-derived checks for the measured homebrew integer forms.
 *
 * Every instruction word and every semantic expected value in the tables below is a literal
 * followed by a tag comment of the form ref and an id. tools/forms_reference.py is a separate
 * Python port of the PowerPC PEM pseudo-code and the MPC750UM field layouts; it shares no code
 * with src/machine.c and never reads emulator output. Running it with --check re-derives every
 * tagged literal and fails if one differs, is missing or is not defined there. Register set-up
 * for each vector uses the already-qualified lis/ori forms; only the instruction under test is
 * a tagged literal. Time-base words are refused-and-pinned only on these two profiles (roadmap SC4
 * exception recorded in the Phase 13 gate decision); they stay refused here and are implemented
 * on homebrew-vi-1, whose values tests/time_mmio_api.c verifies.
 */
#include "gamecubicle/gamecubicle.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)
#define SENTINEL UINT32_C(0xdeadbeef)
#define CR_LT UINT32_C(0x80000000)
#define CR_GT UINT32_C(0x40000000)
#define CR_EQ UINT32_C(0x20000000)

static unsigned checks;
static const char *active = "forms";

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

/* Homebrew machine from literal words with an optional one-word data section, or a synthetic one. */
static int build(const uint32_t *words, size_t count, int synthetic, int with_data,
                 uint32_t data_address, uint32_t data_word, gc_machine **out) {
    uint8_t bytes[1024] = {0};
    size_t size = 256 + count * 4;
    if (!count || count > 64) return 0;
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    if (synthetic) return gc_create(bytes + 256, count * 4, out) == GC_OK;
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4);
    put(bytes + 0xe0, ENTRY);
    if (with_data) {
        put(bytes + 0x1c, (uint32_t)size); put(bytes + 0x64, data_address); put(bytes + 0xac, 4);
        put(bytes + size, data_word); size += 4;
    }
    return gc_create_homebrew(GC_CONTENT_DOL, bytes, size, out) == GC_OK;
}

struct rv { unsigned reg; uint32_t value; };

static int cr_supported(uint32_t cr) { return cr == 0 || cr == CR_LT || cr == CR_GT || cr == CR_EQ; }

/* Set-up program: lis/ori per register (addis with RA=0, ori), then one cmpwi on r31 (always 0)
 * to put the requested value in CR0. These forms were qualified before Phase 13. */
static size_t prologue(uint32_t *w, const struct rv *in, unsigned count, uint32_t cr) {
    size_t n = 0;
    for (unsigned i = 0; i < count; ++i) {
        w[n++] = UINT32_C(0x3c000000) | ((uint32_t)in[i].reg << 21) | (in[i].value >> 16);
        w[n++] = UINT32_C(0x60000000) | ((uint32_t)in[i].reg << 21) | ((uint32_t)in[i].reg << 16) |
                 (in[i].value & UINT32_C(0xffff));
    }
    if (cr == CR_LT) w[n++] = UINT32_C(0x2c1f0001);
    else if (cr == CR_GT) w[n++] = UINT32_C(0x2c1fffff);
    else if (cr == CR_EQ) w[n++] = UINT32_C(0x2c1f0000);
    return n;
}

static int regs_are(gc_machine *m, const uint32_t gpr[32], uint32_t cr, uint32_t pc) {
    gc_registers r; gc_control_registers lr; gc_count_registers ctr;
    CHECK(gc_read_registers(m, &r) == GC_OK && gc_read_control_registers(m, &lr) == GC_OK &&
          gc_read_count_registers(m, &ctr) == GC_OK);
    for (unsigned i = 0; i < 32; ++i) CHECK(r.gpr[i] == gpr[i]);
    CHECK(r.cr == cr && r.pc == pc && lr.lr == 0 && ctr.ctr == 0);
    return 0;
}

/* The loaded image: text words at ENTRY plus an optional data word. Everything else is zero. */
struct image { const uint32_t *words; size_t count; int with_data; uint32_t data_address, data_word; };

static int overlaps(uint32_t base, uint32_t size, uint32_t start, uint32_t length) {
    return start < base + size && base < start + length;
}

/* RAM equals the loaded image. full scans all of RAM; otherwise only the first and last chunks and
 * every chunk holding image bytes are compared (the chunk size is 64 KiB). */
static int ram_is_image(gc_machine *m, const struct image *im, int full) {
    static uint8_t actual[65536], expected[65536];
    const uint32_t chunk = (uint32_t)sizeof(actual);
    for (uint32_t offset = 0; offset < GC_HOMEBREW_RAM_SIZE; offset += chunk) {
        const uint32_t base = GC_HOMEBREW_RAM_BASE + offset;
        const int text = overlaps(base, chunk, ENTRY, (uint32_t)im->count * 4u);
        const int data = im->with_data && overlaps(base, chunk, im->data_address, 4);
        if (!full && offset && offset + chunk < GC_HOMEBREW_RAM_SIZE && !text && !data) continue;
        CHECK(gc_read_memory(m, base, actual, chunk) == GC_OK);
        memset(expected, 0, chunk);
        for (size_t i = 0; i < im->count; ++i) {
            const uint32_t address = ENTRY + 4u * (uint32_t)i;
            if (address >= base && address - base < chunk) put(expected + (address - base), im->words[i]);
        }
        if (data && im->data_address >= base && im->data_address - base < chunk)
            put(expected + (im->data_address - base), im->data_word);
        CHECK(memcmp(actual, expected, chunk) == 0);
    }
    return 0;
}

/* Execute a refused or faulting word after its set-up: no retirement, the faulting word recorded,
 * registers and RAM unchanged, sticky on repeat, and identical after gc_reset. */
static int refuse(uint32_t word, const struct rv *in, unsigned count, gc_stop stop, int full) {
    struct rv setup[6]; unsigned total = 0; int has_r3 = 0;
    uint32_t words[16], pre[32] = {0};
    for (unsigned i = 0; i < count; ++i) { setup[total++] = in[i]; if (in[i].reg == 3) has_r3 = 1; }
    if (!has_r3) setup[total++] = (struct rv){3, SENTINEL};
    const size_t n = prologue(words, setup, total, 0);
    for (unsigned i = 0; i < total; ++i) pre[setup[i].reg] = setup[i].value;
    words[n] = word;
    const struct image im = {words, n + 1, 0, 0, 0};
    const uint32_t pc = ENTRY + 4u * (uint32_t)n;
    gc_machine *m = NULL; gc_progress p;
    CHECK(build(words, n + 1, 0, 0, 0, 0, &m));
    CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);
    CHECK(regs_are(m, pre, 0, pc) == 0 && ram_is_image(m, &im, 0) == 0);
    for (unsigned pass = 0; pass < 2; ++pass) {
        CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == stop &&
              p.pc == pc && p.instruction == word);
        CHECK(regs_are(m, pre, 0, pc) == 0 && ram_is_image(m, &im, full && !pass) == 0);
    }
    CHECK(gc_reset(m) == GC_OK);
    CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK && p.retired == n && regs_are(m, pre, 0, pc) == 0);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 0 && p.stop == stop && p.pc == pc &&
          p.instruction == word);
    CHECK(regs_are(m, pre, 0, pc) == 0 && ram_is_image(m, &im, full) == 0);
    gc_destroy(m);
    return 0;
}

/* The same word on the synthetic profile is refused with nothing changed. */
static int synthetic_refuse(uint32_t word) {
    gc_machine *m = NULL; gc_progress p; gc_registers r; gc_profile_info info; uint32_t caps;
    uint8_t ram[GC_RAM_SIZE];
    CHECK(build(&word, 1, 1, 0, 0, 0, &m));
    CHECK(gc_query_profile(m, &info) == GC_OK && info.id == GC_PROFILE_SYNTHETIC);
    CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == 7u);
    for (unsigned pass = 0; pass < 2; ++pass)
        CHECK(gc_advance(m, pass ? 5u : 1u, &p) == GC_OK && p.retired == 0 && p.stop == GC_UNSUPPORTED &&
              p.pc == GC_RAM_BASE && p.instruction == word);
    CHECK(gc_read_registers(m, &r) == GC_OK && r.pc == GC_RAM_BASE && r.cr == 0);
    for (unsigned i = 0; i < 32; ++i) CHECK(r.gpr[i] == 0);
    CHECK(gc_read_memory(m, GC_RAM_BASE, ram, sizeof(ram)) == GC_OK);
    for (size_t i = 0; i < sizeof(ram); ++i) {
        const uint8_t expected = i < 4 ? (uint8_t)(word >> (24 - 8 * i)) : 0;
        CHECK(ram[i] == expected);
    }
    gc_destroy(m);
    return 0;
}

/* Data word and its neighbours: bytes within 16 either side of the word hold only the word. */
static int data_word_is(gc_machine *m, uint32_t address, uint32_t value) {
    uint8_t bytes[36];
    uint32_t low = address - 16u, high = address + 20u;
    if (low < GC_HOMEBREW_RAM_BASE) low = GC_HOMEBREW_RAM_BASE;
    if (high > GC_HOMEBREW_RAM_BASE + GC_HOMEBREW_RAM_SIZE) high = GC_HOMEBREW_RAM_BASE + GC_HOMEBREW_RAM_SIZE;
    CHECK(gc_read_memory(m, low, bytes, high - low) == GC_OK);
    for (uint32_t a = low; a < high; ++a) {
        const uint8_t expected = (a >= address && a < address + 4u) ? (uint8_t)(value >> (24 - 8 * (a - address))) : 0;
        CHECK(bytes[a - low] == expected);
    }
    return 0;
}

enum { VG_LOADS, VG_STORES, VG_INDEXED, VG_EDGES, VG_LOGICAL, VG_ARITH, VG_COMPARE, VG_BARRIERS };

struct vector {
    unsigned group;
    uint32_t word;
    struct rv in[4]; unsigned nin;
    uint32_t cr_in;
    uint32_t data_address, mem_in;
    struct rv out[3]; unsigned nout;
    uint32_t cr_out, mem_out;
};

/* One successful instruction: set-up, check the pre-state, retire the word, check every register,
 * CR, the data word and its neighbours. Registers without an output must not change. */
static int run_vector(const struct vector *v) {
    uint32_t words[16], pre[32] = {0}, post[32];
    gc_machine *m = NULL; gc_progress p;
    CHECK(cr_supported(v->cr_in));
    const size_t n = prologue(words, v->in, v->nin, v->cr_in);
    words[n] = v->word;
    for (unsigned i = 0; i < v->nin; ++i) pre[v->in[i].reg] = v->in[i].value;
    memcpy(post, pre, sizeof(post));
    for (unsigned i = 0; i < v->nout; ++i) post[v->out[i].reg] = v->out[i].value;
    CHECK(build(words, n + 1, 0, v->data_address != 0, v->data_address, v->mem_in, &m));
    CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);
    CHECK(regs_are(m, pre, v->cr_in, ENTRY + 4u * (uint32_t)n) == 0);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 1 && p.stop == GC_BUDGET_EXHAUSTED &&
          p.pc == ENTRY + 4u * (uint32_t)(n + 1) && p.instruction == 0);
    CHECK(regs_are(m, post, v->cr_out, ENTRY + 4u * (uint32_t)(n + 1)) == 0);
    if (v->data_address) CHECK(data_word_is(m, v->data_address, v->mem_out) == 0);
    gc_destroy(m);
    return 0;
}

static const struct vector vectors[] = {
    /* lhz 3,0(4) */
    { VG_LOADS, 0xA0640000u /* ref:lhz_zext_hi.word */,
      { {4, 0x80004000u /* ref:lhz_zext_hi.in.r4 */} }, 1,
      0x00000000u /* ref:lhz_zext_hi.in.cr */,
      0x80004000u /* ref:lhz_zext_hi.mem_addr */, 0x8001ABCDu /* ref:lhz_zext_hi.in.mem */,
      { {3, 0x00008001u /* ref:lhz_zext_hi.out.r3 */} }, 1,
      0x00000000u /* ref:lhz_zext_hi.out.cr */, 0x8001ABCDu /* ref:lhz_zext_hi.out.mem */ },
    /* lhz 3,2(4) */
    { VG_LOADS, 0xA0640002u /* ref:lhz_low_half.word */,
      { {4, 0x80004000u /* ref:lhz_low_half.in.r4 */} }, 1,
      0x00000000u /* ref:lhz_low_half.in.cr */,
      0x80004000u /* ref:lhz_low_half.mem_addr */, 0x8001ABCDu /* ref:lhz_low_half.in.mem */,
      { {3, 0x0000ABCDu /* ref:lhz_low_half.out.r3 */} }, 1,
      0x00000000u /* ref:lhz_low_half.out.cr */, 0x8001ABCDu /* ref:lhz_low_half.out.mem */ },
    /* lhz 3,-1(4) */
    { VG_LOADS, 0xA064FFFFu /* ref:lhz_disp_neg1.word */,
      { {4, 0x80004001u /* ref:lhz_disp_neg1.in.r4 */} }, 1,
      0x00000000u /* ref:lhz_disp_neg1.in.cr */,
      0x80004000u /* ref:lhz_disp_neg1.mem_addr */, 0x8001ABCDu /* ref:lhz_disp_neg1.in.mem */,
      { {3, 0x00008001u /* ref:lhz_disp_neg1.out.r3 */} }, 1,
      0x00000000u /* ref:lhz_disp_neg1.out.cr */, 0x8001ABCDu /* ref:lhz_disp_neg1.out.mem */ },
    /* lhz 3,32767(4) */
    { VG_LOADS, 0xA0647FFFu /* ref:lhz_disp_max.word */,
      { {4, 0x7FFFC001u /* ref:lhz_disp_max.in.r4 */} }, 1,
      0x00000000u /* ref:lhz_disp_max.in.cr */,
      0x80004000u /* ref:lhz_disp_max.mem_addr */, 0x8001ABCDu /* ref:lhz_disp_max.in.mem */,
      { {3, 0x00008001u /* ref:lhz_disp_max.out.r3 */} }, 1,
      0x00000000u /* ref:lhz_disp_max.out.cr */, 0x8001ABCDu /* ref:lhz_disp_max.out.mem */ },
    /* lhz 4,0(4) */
    { VG_LOADS, 0xA0840000u /* ref:lhz_rd_eq_ra.word */,
      { {4, 0x80004000u /* ref:lhz_rd_eq_ra.in.r4 */} }, 1,
      0x00000000u /* ref:lhz_rd_eq_ra.in.cr */,
      0x80004000u /* ref:lhz_rd_eq_ra.mem_addr */, 0x8001ABCDu /* ref:lhz_rd_eq_ra.in.mem */,
      { {4, 0x00008001u /* ref:lhz_rd_eq_ra.out.r4 */} }, 1,
      0x00000000u /* ref:lhz_rd_eq_ra.out.cr */, 0x8001ABCDu /* ref:lhz_rd_eq_ra.out.mem */ },
    /* lhz 3,0(4) */
    { VG_EDGES, 0xA0640000u /* ref:lhz_first_half.word */,
      { {4, 0x80000000u /* ref:lhz_first_half.in.r4 */} }, 1,
      0x00000000u /* ref:lhz_first_half.in.cr */,
      0x80000000u /* ref:lhz_first_half.mem_addr */, 0xA1B2C3D4u /* ref:lhz_first_half.in.mem */,
      { {3, 0x0000A1B2u /* ref:lhz_first_half.out.r3 */} }, 1,
      0x00000000u /* ref:lhz_first_half.out.cr */, 0xA1B2C3D4u /* ref:lhz_first_half.out.mem */ },
    /* lhz 3,0(4) */
    { VG_EDGES, 0xA0640000u /* ref:lhz_last_half.word */,
      { {4, 0x817FFFFEu /* ref:lhz_last_half.in.r4 */} }, 1,
      0x00000000u /* ref:lhz_last_half.in.cr */,
      0x817FFFFCu /* ref:lhz_last_half.mem_addr */, 0xA1B2C3D4u /* ref:lhz_last_half.in.mem */,
      { {3, 0x0000C3D4u /* ref:lhz_last_half.out.r3 */} }, 1,
      0x00000000u /* ref:lhz_last_half.out.cr */, 0xA1B2C3D4u /* ref:lhz_last_half.out.mem */ },
    /* sth 3,0(4) */
    { VG_STORES, 0xB0640000u /* ref:sth_hi_half.word */,
      { {3, 0x12345678u /* ref:sth_hi_half.in.r3 */}, {4, 0x80004000u /* ref:sth_hi_half.in.r4 */} }, 2,
      0x00000000u /* ref:sth_hi_half.in.cr */,
      0x80004000u /* ref:sth_hi_half.mem_addr */, 0xA1B2C3D4u /* ref:sth_hi_half.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:sth_hi_half.out.cr */, 0x5678C3D4u /* ref:sth_hi_half.out.mem */ },
    /* sth 3,2(4) */
    { VG_STORES, 0xB0640002u /* ref:sth_low_half.word */,
      { {3, 0x12345678u /* ref:sth_low_half.in.r3 */}, {4, 0x80004000u /* ref:sth_low_half.in.r4 */} }, 2,
      0x00000000u /* ref:sth_low_half.in.cr */,
      0x80004000u /* ref:sth_low_half.mem_addr */, 0xA1B2C3D4u /* ref:sth_low_half.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:sth_low_half.out.cr */, 0xA1B25678u /* ref:sth_low_half.out.mem */ },
    /* sth 3,-2(4) */
    { VG_STORES, 0xB064FFFEu /* ref:sth_disp_neg2.word */,
      { {3, 0x12345678u /* ref:sth_disp_neg2.in.r3 */}, {4, 0x80004002u /* ref:sth_disp_neg2.in.r4 */} }, 2,
      0x00000000u /* ref:sth_disp_neg2.in.cr */,
      0x80004000u /* ref:sth_disp_neg2.mem_addr */, 0xA1B2C3D4u /* ref:sth_disp_neg2.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:sth_disp_neg2.out.cr */, 0x5678C3D4u /* ref:sth_disp_neg2.out.mem */ },
    /* sth 3,32767(4) */
    { VG_STORES, 0xB0647FFFu /* ref:sth_disp_max.word */,
      { {3, 0x12345678u /* ref:sth_disp_max.in.r3 */}, {4, 0x7FFFC001u /* ref:sth_disp_max.in.r4 */} }, 2,
      0x00000000u /* ref:sth_disp_max.in.cr */,
      0x80004000u /* ref:sth_disp_max.mem_addr */, 0xA1B2C3D4u /* ref:sth_disp_max.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:sth_disp_max.out.cr */, 0x5678C3D4u /* ref:sth_disp_max.out.mem */ },
    /* sth 4,0(4) */
    { VG_STORES, 0xB0840000u /* ref:sth_rs_eq_ra.word */,
      { {4, 0x80004000u /* ref:sth_rs_eq_ra.in.r4 */} }, 1,
      0x00000000u /* ref:sth_rs_eq_ra.in.cr */,
      0x80004000u /* ref:sth_rs_eq_ra.mem_addr */, 0xA1B2C3D4u /* ref:sth_rs_eq_ra.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:sth_rs_eq_ra.out.cr */, 0x4000C3D4u /* ref:sth_rs_eq_ra.out.mem */ },
    /* stb 3,0(4) */
    { VG_STORES, 0x98640000u /* ref:stb_byte0.word */,
      { {3, 0x12345678u /* ref:stb_byte0.in.r3 */}, {4, 0x80004000u /* ref:stb_byte0.in.r4 */} }, 2,
      0x00000000u /* ref:stb_byte0.in.cr */,
      0x80004000u /* ref:stb_byte0.mem_addr */, 0xA1B2C3D4u /* ref:stb_byte0.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stb_byte0.out.cr */, 0x78B2C3D4u /* ref:stb_byte0.out.mem */ },
    /* stb 3,1(4) */
    { VG_STORES, 0x98640001u /* ref:stb_byte1.word */,
      { {3, 0x12345678u /* ref:stb_byte1.in.r3 */}, {4, 0x80004000u /* ref:stb_byte1.in.r4 */} }, 2,
      0x00000000u /* ref:stb_byte1.in.cr */,
      0x80004000u /* ref:stb_byte1.mem_addr */, 0xA1B2C3D4u /* ref:stb_byte1.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stb_byte1.out.cr */, 0xA178C3D4u /* ref:stb_byte1.out.mem */ },
    /* stb 3,2(4) */
    { VG_STORES, 0x98640002u /* ref:stb_byte2.word */,
      { {3, 0x12345678u /* ref:stb_byte2.in.r3 */}, {4, 0x80004000u /* ref:stb_byte2.in.r4 */} }, 2,
      0x00000000u /* ref:stb_byte2.in.cr */,
      0x80004000u /* ref:stb_byte2.mem_addr */, 0xA1B2C3D4u /* ref:stb_byte2.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stb_byte2.out.cr */, 0xA1B278D4u /* ref:stb_byte2.out.mem */ },
    /* stb 3,3(4) */
    { VG_STORES, 0x98640003u /* ref:stb_byte3.word */,
      { {3, 0x12345678u /* ref:stb_byte3.in.r3 */}, {4, 0x80004000u /* ref:stb_byte3.in.r4 */} }, 2,
      0x00000000u /* ref:stb_byte3.in.cr */,
      0x80004000u /* ref:stb_byte3.mem_addr */, 0xA1B2C3D4u /* ref:stb_byte3.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stb_byte3.out.cr */, 0xA1B2C378u /* ref:stb_byte3.out.mem */ },
    /* stb 3,-1(4) */
    { VG_STORES, 0x9864FFFFu /* ref:stb_disp_neg1.word */,
      { {3, 0x12345678u /* ref:stb_disp_neg1.in.r3 */}, {4, 0x80004001u /* ref:stb_disp_neg1.in.r4 */} }, 2,
      0x00000000u /* ref:stb_disp_neg1.in.cr */,
      0x80004000u /* ref:stb_disp_neg1.mem_addr */, 0xA1B2C3D4u /* ref:stb_disp_neg1.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stb_disp_neg1.out.cr */, 0x78B2C3D4u /* ref:stb_disp_neg1.out.mem */ },
    /* stb 4,0(4) */
    { VG_STORES, 0x98840000u /* ref:stb_rs_eq_ra.word */,
      { {4, 0x80004000u /* ref:stb_rs_eq_ra.in.r4 */} }, 1,
      0x00000000u /* ref:stb_rs_eq_ra.in.cr */,
      0x80004000u /* ref:stb_rs_eq_ra.mem_addr */, 0xA1B2C3D4u /* ref:stb_rs_eq_ra.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stb_rs_eq_ra.out.cr */, 0x00B2C3D4u /* ref:stb_rs_eq_ra.out.mem */ },
    /* stbx 3,4,5 */
    { VG_STORES, 0x7C6429AEu /* ref:stbx_basic.word */,
      { {3, 0x12345678u /* ref:stbx_basic.in.r3 */}, {4, 0x80004000u /* ref:stbx_basic.in.r4 */}, {5, 0x00000003u /* ref:stbx_basic.in.r5 */} }, 3,
      0x00000000u /* ref:stbx_basic.in.cr */,
      0x80004000u /* ref:stbx_basic.mem_addr */, 0xA1B2C3D4u /* ref:stbx_basic.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stbx_basic.out.cr */, 0xA1B2C378u /* ref:stbx_basic.out.mem */ },
    /* stbx 3,0,5 */
    { VG_INDEXED, 0x7C6029AEu /* ref:stbx_ra0.word */,
      { {0, 0x00000003u /* ref:stbx_ra0.in.r0 */}, {3, 0x12345678u /* ref:stbx_ra0.in.r3 */}, {5, 0x80004000u /* ref:stbx_ra0.in.r5 */} }, 3,
      0x00000000u /* ref:stbx_ra0.in.cr */,
      0x80004000u /* ref:stbx_ra0.mem_addr */, 0xA1B2C3D4u /* ref:stbx_ra0.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stbx_ra0.out.cr */, 0x78B2C3D4u /* ref:stbx_ra0.out.mem */ },
    /* stbx 3,4,4 */
    { VG_INDEXED, 0x7C6421AEu /* ref:stbx_ra_eq_rb.word */,
      { {3, 0x12345678u /* ref:stbx_ra_eq_rb.in.r3 */}, {4, 0x40002000u /* ref:stbx_ra_eq_rb.in.r4 */} }, 2,
      0x00000000u /* ref:stbx_ra_eq_rb.in.cr */,
      0x80004000u /* ref:stbx_ra_eq_rb.mem_addr */, 0xA1B2C3D4u /* ref:stbx_ra_eq_rb.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stbx_ra_eq_rb.out.cr */, 0x78B2C3D4u /* ref:stbx_ra_eq_rb.out.mem */ },
    /* stbx 4,4,5 */
    { VG_INDEXED, 0x7C8429AEu /* ref:stbx_rs_eq_ra.word */,
      { {4, 0x80003FF0u /* ref:stbx_rs_eq_ra.in.r4 */}, {5, 0x00000010u /* ref:stbx_rs_eq_ra.in.r5 */} }, 2,
      0x00000000u /* ref:stbx_rs_eq_ra.in.cr */,
      0x80004000u /* ref:stbx_rs_eq_ra.mem_addr */, 0xA1B2C3D4u /* ref:stbx_rs_eq_ra.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stbx_rs_eq_ra.out.cr */, 0xF0B2C3D4u /* ref:stbx_rs_eq_ra.out.mem */ },
    /* stbx 5,4,5 */
    { VG_INDEXED, 0x7CA429AEu /* ref:stbx_rs_eq_rb.word */,
      { {4, 0x80003FF8u /* ref:stbx_rs_eq_rb.in.r4 */}, {5, 0x00000008u /* ref:stbx_rs_eq_rb.in.r5 */} }, 2,
      0x00000000u /* ref:stbx_rs_eq_rb.in.cr */,
      0x80004000u /* ref:stbx_rs_eq_rb.mem_addr */, 0xA1B2C3D4u /* ref:stbx_rs_eq_rb.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stbx_rs_eq_rb.out.cr */, 0x08B2C3D4u /* ref:stbx_rs_eq_rb.out.mem */ },
    /* lwzux 3,4,5 */
    { VG_INDEXED, 0x7C64286Eu /* ref:lwzux_basic.word */,
      { {4, 0x80003FF8u /* ref:lwzux_basic.in.r4 */}, {5, 0x00000008u /* ref:lwzux_basic.in.r5 */} }, 2,
      0x00000000u /* ref:lwzux_basic.in.cr */,
      0x80004000u /* ref:lwzux_basic.mem_addr */, 0xA1B2C3D4u /* ref:lwzux_basic.in.mem */,
      { {3, 0xA1B2C3D4u /* ref:lwzux_basic.out.r3 */}, {4, 0x80004000u /* ref:lwzux_basic.out.r4 */} }, 2,
      0x00000000u /* ref:lwzux_basic.out.cr */, 0xA1B2C3D4u /* ref:lwzux_basic.out.mem */ },
    /* lwzux 3,4,4 */
    { VG_INDEXED, 0x7C64206Eu /* ref:lwzux_ra_eq_rb.word */,
      { {4, 0x40002000u /* ref:lwzux_ra_eq_rb.in.r4 */} }, 1,
      0x00000000u /* ref:lwzux_ra_eq_rb.in.cr */,
      0x80004000u /* ref:lwzux_ra_eq_rb.mem_addr */, 0xA1B2C3D4u /* ref:lwzux_ra_eq_rb.in.mem */,
      { {3, 0xA1B2C3D4u /* ref:lwzux_ra_eq_rb.out.r3 */}, {4, 0x80004000u /* ref:lwzux_ra_eq_rb.out.r4 */} }, 2,
      0x00000000u /* ref:lwzux_ra_eq_rb.out.cr */, 0xA1B2C3D4u /* ref:lwzux_ra_eq_rb.out.mem */ },
    /* lwzux 5,4,5 */
    { VG_INDEXED, 0x7CA4286Eu /* ref:lwzux_rd_eq_rb.word */,
      { {4, 0x80003FF8u /* ref:lwzux_rd_eq_rb.in.r4 */}, {5, 0x00000008u /* ref:lwzux_rd_eq_rb.in.r5 */} }, 2,
      0x00000000u /* ref:lwzux_rd_eq_rb.in.cr */,
      0x80004000u /* ref:lwzux_rd_eq_rb.mem_addr */, 0xA1B2C3D4u /* ref:lwzux_rd_eq_rb.in.mem */,
      { {4, 0x80004000u /* ref:lwzux_rd_eq_rb.out.r4 */}, {5, 0xA1B2C3D4u /* ref:lwzux_rd_eq_rb.out.r5 */} }, 2,
      0x00000000u /* ref:lwzux_rd_eq_rb.out.cr */, 0xA1B2C3D4u /* ref:lwzux_rd_eq_rb.out.mem */ },
    /* sth 3,0(4) */
    { VG_EDGES, 0xB0640000u /* ref:sth_last_half.word */,
      { {3, 0x12345678u /* ref:sth_last_half.in.r3 */}, {4, 0x817FFFFEu /* ref:sth_last_half.in.r4 */} }, 2,
      0x00000000u /* ref:sth_last_half.in.cr */,
      0x817FFFFCu /* ref:sth_last_half.mem_addr */, 0xA1B2C3D4u /* ref:sth_last_half.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:sth_last_half.out.cr */, 0xA1B25678u /* ref:sth_last_half.out.mem */ },
    /* stb 3,0(4) */
    { VG_EDGES, 0x98640000u /* ref:stb_first_byte.word */,
      { {3, 0x12345678u /* ref:stb_first_byte.in.r3 */}, {4, 0x80000000u /* ref:stb_first_byte.in.r4 */} }, 2,
      0x00000000u /* ref:stb_first_byte.in.cr */,
      0x80000000u /* ref:stb_first_byte.mem_addr */, 0xA1B2C3D4u /* ref:stb_first_byte.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stb_first_byte.out.cr */, 0x78B2C3D4u /* ref:stb_first_byte.out.mem */ },
    /* stb 3,0(4) */
    { VG_EDGES, 0x98640000u /* ref:stb_last_byte.word */,
      { {3, 0x12345678u /* ref:stb_last_byte.in.r3 */}, {4, 0x817FFFFFu /* ref:stb_last_byte.in.r4 */} }, 2,
      0x00000000u /* ref:stb_last_byte.in.cr */,
      0x817FFFFCu /* ref:stb_last_byte.mem_addr */, 0xA1B2C3D4u /* ref:stb_last_byte.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stb_last_byte.out.cr */, 0xA1B2C378u /* ref:stb_last_byte.out.mem */ },
    /* stbx 3,0,5 */
    { VG_EDGES, 0x7C6029AEu /* ref:stbx_last_byte_ra0.word */,
      { {0, 0x00000001u /* ref:stbx_last_byte_ra0.in.r0 */}, {3, 0x12345678u /* ref:stbx_last_byte_ra0.in.r3 */}, {5, 0x817FFFFFu /* ref:stbx_last_byte_ra0.in.r5 */} }, 3,
      0x00000000u /* ref:stbx_last_byte_ra0.in.cr */,
      0x817FFFFCu /* ref:stbx_last_byte_ra0.mem_addr */, 0xA1B2C3D4u /* ref:stbx_last_byte_ra0.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:stbx_last_byte_ra0.out.cr */, 0xA1B2C378u /* ref:stbx_last_byte_ra0.out.mem */ },
    /* lwzux 3,4,5 */
    { VG_EDGES, 0x7C64286Eu /* ref:lwzux_first_word.word */,
      { {4, 0x7FFFFFF0u /* ref:lwzux_first_word.in.r4 */}, {5, 0x00000010u /* ref:lwzux_first_word.in.r5 */} }, 2,
      0x00000000u /* ref:lwzux_first_word.in.cr */,
      0x80000000u /* ref:lwzux_first_word.mem_addr */, 0xA1B2C3D4u /* ref:lwzux_first_word.in.mem */,
      { {3, 0xA1B2C3D4u /* ref:lwzux_first_word.out.r3 */}, {4, 0x80000000u /* ref:lwzux_first_word.out.r4 */} }, 2,
      0x00000000u /* ref:lwzux_first_word.out.cr */, 0xA1B2C3D4u /* ref:lwzux_first_word.out.mem */ },
    /* lwzux 3,4,5 */
    { VG_EDGES, 0x7C64286Eu /* ref:lwzux_last_word.word */,
      { {4, 0x817FFFF0u /* ref:lwzux_last_word.in.r4 */}, {5, 0x0000000Cu /* ref:lwzux_last_word.in.r5 */} }, 2,
      0x00000000u /* ref:lwzux_last_word.in.cr */,
      0x817FFFFCu /* ref:lwzux_last_word.mem_addr */, 0xA1B2C3D4u /* ref:lwzux_last_word.in.mem */,
      { {3, 0xA1B2C3D4u /* ref:lwzux_last_word.out.r3 */}, {4, 0x817FFFFCu /* ref:lwzux_last_word.out.r4 */} }, 2,
      0x00000000u /* ref:lwzux_last_word.out.cr */, 0xA1B2C3D4u /* ref:lwzux_last_word.out.mem */ },
    /* or 3,4,5 */
    { VG_LOGICAL, 0x7C832B78u /* ref:or_basic.word */,
      { {4, 0x0F0F00FFu /* ref:or_basic.in.r4 */}, {5, 0x00FFF000u /* ref:or_basic.in.r5 */} }, 2,
      0x00000000u /* ref:or_basic.in.cr */,
      0u, 0u,
      { {3, 0x0FFFF0FFu /* ref:or_basic.out.r3 */} }, 1,
      0x00000000u /* ref:or_basic.out.cr */, 0u },
    /* or 4,4,5 */
    { VG_LOGICAL, 0x7C842B78u /* ref:or_ra_eq_rs.word */,
      { {4, 0x0F0F00FFu /* ref:or_ra_eq_rs.in.r4 */}, {5, 0x00FFF000u /* ref:or_ra_eq_rs.in.r5 */} }, 2,
      0x00000000u /* ref:or_ra_eq_rs.in.cr */,
      0u, 0u,
      { {4, 0x0FFFF0FFu /* ref:or_ra_eq_rs.out.r4 */} }, 1,
      0x00000000u /* ref:or_ra_eq_rs.out.cr */, 0u },
    /* or 5,4,5 */
    { VG_LOGICAL, 0x7C852B78u /* ref:or_ra_eq_rb.word */,
      { {4, 0x0F0F00FFu /* ref:or_ra_eq_rb.in.r4 */}, {5, 0x00FFF000u /* ref:or_ra_eq_rb.in.r5 */} }, 2,
      0x00000000u /* ref:or_ra_eq_rb.in.cr */,
      0u, 0u,
      { {5, 0x0FFFF0FFu /* ref:or_ra_eq_rb.out.r5 */} }, 1,
      0x00000000u /* ref:or_ra_eq_rb.out.cr */, 0u },
    /* or 4,4,4 */
    { VG_LOGICAL, 0x7C842378u /* ref:or_all_same.word */,
      { {4, 0x0F0F00FFu /* ref:or_all_same.in.r4 */} }, 1,
      0x00000000u /* ref:or_all_same.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x00000000u /* ref:or_all_same.out.cr */, 0u },
    /* mr 3,4 */
    { VG_LOGICAL, 0x7C832378u /* ref:or_mr.word */,
      { {4, 0x0F0F00FFu /* ref:or_mr.in.r4 */} }, 1,
      0x00000000u /* ref:or_mr.in.cr */,
      0u, 0u,
      { {3, 0x0F0F00FFu /* ref:or_mr.out.r3 */} }, 1,
      0x00000000u /* ref:or_mr.out.cr */, 0u },
    /* or 3,0,5 */
    { VG_LOGICAL, 0x7C032B78u /* ref:or_rs_r0.word */,
      { {0, 0xFFFF0000u /* ref:or_rs_r0.in.r0 */}, {5, 0x0000FFFFu /* ref:or_rs_r0.in.r5 */} }, 2,
      0x00000000u /* ref:or_rs_r0.in.cr */,
      0u, 0u,
      { {3, 0xFFFFFFFFu /* ref:or_rs_r0.out.r3 */} }, 1,
      0x00000000u /* ref:or_rs_r0.out.cr */, 0u },
    /* andi. 3,0,0xf0 */
    { VG_LOGICAL, 0x700300F0u /* ref:andi_rs_r0.word */,
      { {0, 0xFFFFFFFFu /* ref:andi_rs_r0.in.r0 */} }, 1,
      0x00000000u /* ref:andi_rs_r0.in.cr */,
      0u, 0u,
      { {3, 0x000000F0u /* ref:andi_rs_r0.out.r3 */} }, 1,
      0x40000000u /* ref:andi_rs_r0.out.cr */, 0u },
    /* subf 3,4,5 */
    { VG_ARITH, 0x7C642850u /* ref:subf_basic.word */,
      { {4, 0x00000005u /* ref:subf_basic.in.r4 */}, {5, 0x00000003u /* ref:subf_basic.in.r5 */} }, 2,
      0x00000000u /* ref:subf_basic.in.cr */,
      0u, 0u,
      { {3, 0xFFFFFFFEu /* ref:subf_basic.out.r3 */} }, 1,
      0x00000000u /* ref:subf_basic.out.cr */, 0u },
    /* subf 3,4,5 */
    { VG_ARITH, 0x7C642850u /* ref:subf_ra_zero_value.word */,
      { {5, 0x00000007u /* ref:subf_ra_zero_value.in.r5 */} }, 1,
      0x00000000u /* ref:subf_ra_zero_value.in.cr */,
      0u, 0u,
      { {3, 0x00000007u /* ref:subf_ra_zero_value.out.r3 */} }, 1,
      0x00000000u /* ref:subf_ra_zero_value.out.cr */, 0u },
    /* subf 3,4,5 */
    { VG_ARITH, 0x7C642850u /* ref:subf_equal.word */,
      { {4, 0x12345678u /* ref:subf_equal.in.r4 */}, {5, 0x12345678u /* ref:subf_equal.in.r5 */} }, 2,
      0x00000000u /* ref:subf_equal.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x00000000u /* ref:subf_equal.out.cr */, 0u },
    /* subf 3,4,5 */
    { VG_ARITH, 0x7C642850u /* ref:subf_int_min.word */,
      { {4, 0x80000000u /* ref:subf_int_min.in.r4 */} }, 1,
      0x00000000u /* ref:subf_int_min.in.cr */,
      0u, 0u,
      { {3, 0x80000000u /* ref:subf_int_min.out.r3 */} }, 1,
      0x00000000u /* ref:subf_int_min.out.cr */, 0u },
    /* subf 4,4,5 */
    { VG_ARITH, 0x7C842850u /* ref:subf_rd_eq_ra.word */,
      { {4, 0x00000005u /* ref:subf_rd_eq_ra.in.r4 */}, {5, 0x00000003u /* ref:subf_rd_eq_ra.in.r5 */} }, 2,
      0x00000000u /* ref:subf_rd_eq_ra.in.cr */,
      0u, 0u,
      { {4, 0xFFFFFFFEu /* ref:subf_rd_eq_ra.out.r4 */} }, 1,
      0x00000000u /* ref:subf_rd_eq_ra.out.cr */, 0u },
    /* subf 5,4,5 */
    { VG_ARITH, 0x7CA42850u /* ref:subf_rd_eq_rb.word */,
      { {4, 0x00000005u /* ref:subf_rd_eq_rb.in.r4 */}, {5, 0x00000003u /* ref:subf_rd_eq_rb.in.r5 */} }, 2,
      0x00000000u /* ref:subf_rd_eq_rb.in.cr */,
      0u, 0u,
      { {5, 0xFFFFFFFEu /* ref:subf_rd_eq_rb.out.r5 */} }, 1,
      0x00000000u /* ref:subf_rd_eq_rb.out.cr */, 0u },
    /* subf 3,4,4 */
    { VG_ARITH, 0x7C642050u /* ref:subf_ra_eq_rb.word */,
      { {4, 0x12345678u /* ref:subf_ra_eq_rb.in.r4 */} }, 1,
      0x00000000u /* ref:subf_ra_eq_rb.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x00000000u /* ref:subf_ra_eq_rb.out.cr */, 0u },
    /* subf 3,0,5 */
    { VG_ARITH, 0x7C602850u /* ref:subf_r0_operand.word */,
      { {0, 0x00000002u /* ref:subf_r0_operand.in.r0 */}, {5, 0x00000009u /* ref:subf_r0_operand.in.r5 */} }, 2,
      0x00000000u /* ref:subf_r0_operand.in.cr */,
      0u, 0u,
      { {3, 0x00000007u /* ref:subf_r0_operand.out.r3 */} }, 1,
      0x00000000u /* ref:subf_r0_operand.out.cr */, 0u },
    /* andi. 3,4,0xff */
    { VG_COMPARE, 0x708300FFu /* ref:andi_low_mask.word */,
      { {4, 0xF0F0F0F0u /* ref:andi_low_mask.in.r4 */} }, 1,
      0x00000000u /* ref:andi_low_mask.in.cr */,
      0u, 0u,
      { {3, 0x000000F0u /* ref:andi_low_mask.out.r3 */} }, 1,
      0x40000000u /* ref:andi_low_mask.out.cr */, 0u },
    /* andi. 3,4,0xffff */
    { VG_COMPARE, 0x7083FFFFu /* ref:andi_zero_result.word */,
      { {4, 0xFFFF0000u /* ref:andi_zero_result.in.r4 */} }, 1,
      0x00000000u /* ref:andi_zero_result.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x20000000u /* ref:andi_zero_result.out.cr */, 0u },
    /* andi. 3,4,0x8000 */
    { VG_COMPARE, 0x70838000u /* ref:andi_no_sign_extension.word */,
      { {4, 0xFFFFFFFFu /* ref:andi_no_sign_extension.in.r4 */} }, 1,
      0x00000000u /* ref:andi_no_sign_extension.in.cr */,
      0u, 0u,
      { {3, 0x00008000u /* ref:andi_no_sign_extension.out.r3 */} }, 1,
      0x40000000u /* ref:andi_no_sign_extension.out.cr */, 0u },
    /* andi. 4,4,0xff00 */
    { VG_COMPARE, 0x7084FF00u /* ref:andi_ra_eq_rs.word */,
      { {4, 0x12345678u /* ref:andi_ra_eq_rs.in.r4 */} }, 1,
      0x00000000u /* ref:andi_ra_eq_rs.in.cr */,
      0u, 0u,
      { {4, 0x00005600u /* ref:andi_ra_eq_rs.out.r4 */} }, 1,
      0x40000000u /* ref:andi_ra_eq_rs.out.cr */, 0u },
    /* andi. 3,4,0xff */
    { VG_COMPARE, 0x708300FFu /* ref:andi_cr0_from_lt.word */,
      { {4, 0x00000001u /* ref:andi_cr0_from_lt.in.r4 */} }, 1,
      0x80000000u /* ref:andi_cr0_from_lt.in.cr */,
      0u, 0u,
      { {3, 0x00000001u /* ref:andi_cr0_from_lt.out.r3 */} }, 1,
      0x40000000u /* ref:andi_cr0_from_lt.out.cr */, 0u },
    /* andi. 3,4,0xf00 */
    { VG_COMPARE, 0x70830F00u /* ref:andi_cr0_from_gt.word */,
      { {4, 0x000000FFu /* ref:andi_cr0_from_gt.in.r4 */} }, 1,
      0x40000000u /* ref:andi_cr0_from_gt.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x20000000u /* ref:andi_cr0_from_gt.out.cr */, 0u },
    /* cmplw 3,4 */
    { VG_COMPARE, 0x7C032040u /* ref:cmpl_gt_unsigned.word */,
      { {3, 0xFFFFFFFFu /* ref:cmpl_gt_unsigned.in.r3 */}, {4, 0x00000001u /* ref:cmpl_gt_unsigned.in.r4 */} }, 2,
      0x00000000u /* ref:cmpl_gt_unsigned.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x40000000u /* ref:cmpl_gt_unsigned.out.cr */, 0u },
    /* cmplw 3,4 */
    { VG_COMPARE, 0x7C032040u /* ref:cmpl_lt_unsigned.word */,
      { {3, 0x00000001u /* ref:cmpl_lt_unsigned.in.r3 */}, {4, 0xFFFFFFFFu /* ref:cmpl_lt_unsigned.in.r4 */} }, 2,
      0x00000000u /* ref:cmpl_lt_unsigned.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x80000000u /* ref:cmpl_lt_unsigned.out.cr */, 0u },
    /* cmplw 3,4 */
    { VG_COMPARE, 0x7C032040u /* ref:cmpl_eq.word */,
      { {3, 0x00000007u /* ref:cmpl_eq.in.r3 */}, {4, 0x00000007u /* ref:cmpl_eq.in.r4 */} }, 2,
      0x00000000u /* ref:cmpl_eq.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x20000000u /* ref:cmpl_eq.out.cr */, 0u },
    /* cmplw 3,4 */
    { VG_COMPARE, 0x7C032040u /* ref:cmpl_high_bit.word */,
      { {3, 0x80000000u /* ref:cmpl_high_bit.in.r3 */}, {4, 0x7FFFFFFFu /* ref:cmpl_high_bit.in.r4 */} }, 2,
      0x00000000u /* ref:cmpl_high_bit.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x40000000u /* ref:cmpl_high_bit.out.cr */, 0u },
    /* cmplw 3,3 */
    { VG_COMPARE, 0x7C031840u /* ref:cmpl_same_reg.word */,
      { {3, 0x12345678u /* ref:cmpl_same_reg.in.r3 */} }, 1,
      0x00000000u /* ref:cmpl_same_reg.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x20000000u /* ref:cmpl_same_reg.out.cr */, 0u },
    /* cmplw 3,4 */
    { VG_COMPARE, 0x7C032040u /* ref:cmpl_zero_operands.word */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:cmpl_zero_operands.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x20000000u /* ref:cmpl_zero_operands.out.cr */, 0u },
    /* cmplw 3,4 */
    { VG_COMPARE, 0x7C032040u /* ref:cmpl_cr0_overwrite.word */,
      { {3, 0x00000001u /* ref:cmpl_cr0_overwrite.in.r3 */}, {4, 0x00000002u /* ref:cmpl_cr0_overwrite.in.r4 */} }, 2,
      0x20000000u /* ref:cmpl_cr0_overwrite.in.cr */,
      0u, 0u,
      { {0, 0u} }, 0,
      0x80000000u /* ref:cmpl_cr0_overwrite.out.cr */, 0u },
    /* sync */
    { VG_BARRIERS, 0x7C0004ACu /* ref:sync_noop.word */,
      { {3, 0x12345678u /* ref:sync_noop.in.r3 */} }, 1,
      0x00000000u /* ref:sync_noop.in.cr */,
      0x80004000u /* ref:sync_noop.mem_addr */, 0xA1B2C3D4u /* ref:sync_noop.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:sync_noop.out.cr */, 0xA1B2C3D4u /* ref:sync_noop.out.mem */ },
    /* eieio */
    { VG_BARRIERS, 0x7C0006ACu /* ref:eieio_noop.word */,
      { {3, 0x12345678u /* ref:eieio_noop.in.r3 */} }, 1,
      0x00000000u /* ref:eieio_noop.in.cr */,
      0x80004000u /* ref:eieio_noop.mem_addr */, 0xA1B2C3D4u /* ref:eieio_noop.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:eieio_noop.out.cr */, 0xA1B2C3D4u /* ref:eieio_noop.out.mem */ },
    /* dcbf 4,5 */
    { VG_BARRIERS, 0x7C0428ACu /* ref:dcbf_mapped.word */,
      { {4, 0x80003FF8u /* ref:dcbf_mapped.in.r4 */}, {5, 0x00000008u /* ref:dcbf_mapped.in.r5 */} }, 2,
      0x00000000u /* ref:dcbf_mapped.in.cr */,
      0x80004000u /* ref:dcbf_mapped.mem_addr */, 0xA1B2C3D4u /* ref:dcbf_mapped.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:dcbf_mapped.out.cr */, 0xA1B2C3D4u /* ref:dcbf_mapped.out.mem */ },
    /* dcbf 0,5 */
    { VG_BARRIERS, 0x7C0028ACu /* ref:dcbf_ra0.word */,
      { {0, 0x7FFFFFFFu /* ref:dcbf_ra0.in.r0 */}, {5, 0x80004000u /* ref:dcbf_ra0.in.r5 */} }, 2,
      0x00000000u /* ref:dcbf_ra0.in.cr */,
      0x80004000u /* ref:dcbf_ra0.mem_addr */, 0xA1B2C3D4u /* ref:dcbf_ra0.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:dcbf_ra0.out.cr */, 0xA1B2C3D4u /* ref:dcbf_ra0.out.mem */ },
    /* dcbf 4,5 */
    { VG_BARRIERS, 0x7C0428ACu /* ref:dcbf_unaligned.word */,
      { {4, 0x80004000u /* ref:dcbf_unaligned.in.r4 */}, {5, 0x00000001u /* ref:dcbf_unaligned.in.r5 */} }, 2,
      0x00000000u /* ref:dcbf_unaligned.in.cr */,
      0x80004000u /* ref:dcbf_unaligned.mem_addr */, 0xA1B2C3D4u /* ref:dcbf_unaligned.in.mem */,
      { {0, 0u} }, 0,
      0x00000000u /* ref:dcbf_unaligned.out.cr */, 0xA1B2C3D4u /* ref:dcbf_unaligned.out.mem */ },
    /* stwux 3,4,5 */
    { VG_INDEXED, 0x7C64296Eu /* ref:stwux_basic.word */,
      { {3, 0x12345678u /* ref:stwux_basic.in.r3 */}, {4, 0x80003FF8u /* ref:stwux_basic.in.r4 */}, {5, 0x00000008u /* ref:stwux_basic.in.r5 */} }, 3,
      0x00000000u /* ref:stwux_basic.in.cr */,
      0x80004000u /* ref:stwux_basic.mem_addr */, 0xA1B2C3D4u /* ref:stwux_basic.in.mem */,
      { {4, 0x80004000u /* ref:stwux_basic.out.r4 */} }, 1,
      0x00000000u /* ref:stwux_basic.out.cr */, 0x12345678u /* ref:stwux_basic.out.mem */ },
    /* stwux 4,4,5 */
    { VG_INDEXED, 0x7C84296Eu /* ref:stwux_rs_eq_ra.word */,
      { {4, 0x80003FF0u /* ref:stwux_rs_eq_ra.in.r4 */}, {5, 0x00000010u /* ref:stwux_rs_eq_ra.in.r5 */} }, 2,
      0x00000000u /* ref:stwux_rs_eq_ra.in.cr */,
      0x80004000u /* ref:stwux_rs_eq_ra.mem_addr */, 0xA1B2C3D4u /* ref:stwux_rs_eq_ra.in.mem */,
      { {4, 0x80004000u /* ref:stwux_rs_eq_ra.out.r4 */} }, 1,
      0x00000000u /* ref:stwux_rs_eq_ra.out.cr */, 0x80003FF0u /* ref:stwux_rs_eq_ra.out.mem */ },
    /* stwux 5,4,5 */
    { VG_INDEXED, 0x7CA4296Eu /* ref:stwux_rs_eq_rb.word */,
      { {4, 0x80003FF8u /* ref:stwux_rs_eq_rb.in.r4 */}, {5, 0x00000008u /* ref:stwux_rs_eq_rb.in.r5 */} }, 2,
      0x00000000u /* ref:stwux_rs_eq_rb.in.cr */,
      0x80004000u /* ref:stwux_rs_eq_rb.mem_addr */, 0xA1B2C3D4u /* ref:stwux_rs_eq_rb.in.mem */,
      { {4, 0x80004000u /* ref:stwux_rs_eq_rb.out.r4 */} }, 1,
      0x00000000u /* ref:stwux_rs_eq_rb.out.cr */, 0x00000008u /* ref:stwux_rs_eq_rb.out.mem */ },
    /* stwux 3,4,4 */
    { VG_INDEXED, 0x7C64216Eu /* ref:stwux_ra_eq_rb.word */,
      { {3, 0x12345678u /* ref:stwux_ra_eq_rb.in.r3 */}, {4, 0x40002000u /* ref:stwux_ra_eq_rb.in.r4 */} }, 2,
      0x00000000u /* ref:stwux_ra_eq_rb.in.cr */,
      0x80004000u /* ref:stwux_ra_eq_rb.mem_addr */, 0xA1B2C3D4u /* ref:stwux_ra_eq_rb.in.mem */,
      { {4, 0x80004000u /* ref:stwux_ra_eq_rb.out.r4 */} }, 1,
      0x00000000u /* ref:stwux_ra_eq_rb.out.cr */, 0x12345678u /* ref:stwux_ra_eq_rb.out.mem */ },
    /* stwux 20,21,22 */
    { VG_INDEXED, 0x7E95B16Eu /* ref:stwux_other_regs.word */,
      { {20, 0xCAFEF00Du /* ref:stwux_other_regs.in.r20 */}, {21, 0x80004100u /* ref:stwux_other_regs.in.r21 */}, {22, 0xFFFFFF00u /* ref:stwux_other_regs.in.r22 */} }, 3,
      0x00000000u /* ref:stwux_other_regs.in.cr */,
      0x80004000u /* ref:stwux_other_regs.mem_addr */, 0xA1B2C3D4u /* ref:stwux_other_regs.in.mem */,
      { {21, 0x80004000u /* ref:stwux_other_regs.out.r21 */} }, 1,
      0x00000000u /* ref:stwux_other_regs.out.cr */, 0xCAFEF00Du /* ref:stwux_other_regs.out.mem */ },
    /* stwux 0,4,5 */
    { VG_INDEXED, 0x7C04296Eu /* ref:stwux_rs_r0.word */,
      { {0, 0x12345678u /* ref:stwux_rs_r0.in.r0 */}, {4, 0x80003FFCu /* ref:stwux_rs_r0.in.r4 */}, {5, 0x00000004u /* ref:stwux_rs_r0.in.r5 */} }, 3,
      0x00000000u /* ref:stwux_rs_r0.in.cr */,
      0x80004000u /* ref:stwux_rs_r0.mem_addr */, 0xA1B2C3D4u /* ref:stwux_rs_r0.in.mem */,
      { {4, 0x80004000u /* ref:stwux_rs_r0.out.r4 */} }, 1,
      0x00000000u /* ref:stwux_rs_r0.out.cr */, 0x12345678u /* ref:stwux_rs_r0.out.mem */ },
    /* stwux 3,4,5 */
    { VG_INDEXED, 0x7C64296Eu /* ref:stwux_first_word.word */,
      { {3, 0x12345678u /* ref:stwux_first_word.in.r3 */}, {4, 0x7FFFFFF0u /* ref:stwux_first_word.in.r4 */}, {5, 0x00000010u /* ref:stwux_first_word.in.r5 */} }, 3,
      0x00000000u /* ref:stwux_first_word.in.cr */,
      0x80000000u /* ref:stwux_first_word.mem_addr */, 0xA1B2C3D4u /* ref:stwux_first_word.in.mem */,
      { {4, 0x80000000u /* ref:stwux_first_word.out.r4 */} }, 1,
      0x00000000u /* ref:stwux_first_word.out.cr */, 0x12345678u /* ref:stwux_first_word.out.mem */ },
    /* stwux 3,4,5 */
    { VG_INDEXED, 0x7C64296Eu /* ref:stwux_last_word.word */,
      { {3, 0x12345678u /* ref:stwux_last_word.in.r3 */}, {4, 0x817FFFF0u /* ref:stwux_last_word.in.r4 */}, {5, 0x0000000Cu /* ref:stwux_last_word.in.r5 */} }, 3,
      0x00000000u /* ref:stwux_last_word.in.cr */,
      0x817FFFFCu /* ref:stwux_last_word.mem_addr */, 0xA1B2C3D4u /* ref:stwux_last_word.in.mem */,
      { {4, 0x817FFFFCu /* ref:stwux_last_word.out.r4 */} }, 1,
      0x00000000u /* ref:stwux_last_word.out.cr */, 0x12345678u /* ref:stwux_last_word.out.mem */ },
    /* rlwimi 3,4,0,8,15 */
    { VG_LOGICAL, 0x5083021Eu /* ref:rlwimi_sh0_mid.word */,
      { {3, 0xA5A5A5A5u /* ref:rlwimi_sh0_mid.in.r3 */}, {4, 0x12345678u /* ref:rlwimi_sh0_mid.in.r4 */} }, 2,
      0x00000000u /* ref:rlwimi_sh0_mid.in.cr */,
      0u, 0u,
      { {3, 0xA534A5A5u /* ref:rlwimi_sh0_mid.out.r3 */} }, 1,
      0x00000000u /* ref:rlwimi_sh0_mid.out.cr */, 0u },
    /* rlwimi 3,4,31,0,31 */
    { VG_LOGICAL, 0x5083F83Eu /* ref:rlwimi_sh31_full_mask.word */,
      { {3, 0xFFFFFFFFu /* ref:rlwimi_sh31_full_mask.in.r3 */}, {4, 0x12345679u /* ref:rlwimi_sh31_full_mask.in.r4 */} }, 2,
      0x00000000u /* ref:rlwimi_sh31_full_mask.in.cr */,
      0u, 0u,
      { {3, 0x891A2B3Cu /* ref:rlwimi_sh31_full_mask.out.r3 */} }, 1,
      0x00000000u /* ref:rlwimi_sh31_full_mask.out.cr */, 0u },
    /* rlwimi 3,4,4,16,16 */
    { VG_LOGICAL, 0x50832420u /* ref:rlwimi_mb_eq_me.word */,
      { {3, 0x00000000u /* ref:rlwimi_mb_eq_me.in.r3 */}, {4, 0x0FFFFFFFu /* ref:rlwimi_mb_eq_me.in.r4 */} }, 2,
      0x00000000u /* ref:rlwimi_mb_eq_me.in.cr */,
      0u, 0u,
      { {3, 0x00008000u /* ref:rlwimi_mb_eq_me.out.r3 */} }, 1,
      0x00000000u /* ref:rlwimi_mb_eq_me.out.cr */, 0u },
    /* rlwimi 3,4,7,5,4 */
    { VG_LOGICAL, 0x50833948u /* ref:rlwimi_mb_eq_me_plus1.word */,
      { {3, 0xA5A5A5A5u /* ref:rlwimi_mb_eq_me_plus1.in.r3 */}, {4, 0x13579BDFu /* ref:rlwimi_mb_eq_me_plus1.in.r4 */} }, 2,
      0x00000000u /* ref:rlwimi_mb_eq_me_plus1.in.cr */,
      0u, 0u,
      { {3, 0xABCDEF89u /* ref:rlwimi_mb_eq_me_plus1.out.r3 */} }, 1,
      0x00000000u /* ref:rlwimi_mb_eq_me_plus1.out.cr */, 0u },
    /* rlwimi 3,4,12,28,3 */
    { VG_LOGICAL, 0x50836706u /* ref:rlwimi_wrap_mask.word */,
      { {3, 0x0F0F0F0Fu /* ref:rlwimi_wrap_mask.in.r3 */}, {4, 0xFEDCBA98u /* ref:rlwimi_wrap_mask.in.r4 */} }, 2,
      0x00000000u /* ref:rlwimi_wrap_mask.in.cr */,
      0u, 0u,
      { {3, 0xCF0F0F0Du /* ref:rlwimi_wrap_mask.out.r3 */} }, 1,
      0x00000000u /* ref:rlwimi_wrap_mask.out.cr */, 0u },
    /* rlwimi 3,4,0,12,19 */
    { VG_LOGICAL, 0x50830326u /* ref:rlwimi_preserve_outside.word */,
      { {3, 0xFFFFFFFFu /* ref:rlwimi_preserve_outside.in.r3 */}, {4, 0x00000000u /* ref:rlwimi_preserve_outside.in.r4 */} }, 2,
      0x00000000u /* ref:rlwimi_preserve_outside.in.cr */,
      0u, 0u,
      { {3, 0xFFF00FFFu /* ref:rlwimi_preserve_outside.out.r3 */} }, 1,
      0x00000000u /* ref:rlwimi_preserve_outside.out.cr */, 0u },
    /* rlwimi 21,20,9,10,25 */
    { VG_LOGICAL, 0x52954AB2u /* ref:rlwimi_other_regs.word */,
      { {20, 0x89ABCDEFu /* ref:rlwimi_other_regs.in.r20 */}, {21, 0x76543210u /* ref:rlwimi_other_regs.in.r21 */} }, 2,
      0x00000000u /* ref:rlwimi_other_regs.in.cr */,
      0u, 0u,
      { {21, 0x765BDF10u /* ref:rlwimi_other_regs.out.r21 */} }, 1,
      0x00000000u /* ref:rlwimi_other_regs.out.cr */, 0u },
    /* rlwimi 4,4,8,0,23 */
    { VG_LOGICAL, 0x5084402Eu /* ref:rlwimi_rs_eq_ra.word */,
      { {4, 0x12345678u /* ref:rlwimi_rs_eq_ra.in.r4 */} }, 1,
      0x00000000u /* ref:rlwimi_rs_eq_ra.in.cr */,
      0u, 0u,
      { {4, 0x34567878u /* ref:rlwimi_rs_eq_ra.out.r4 */} }, 1,
      0x00000000u /* ref:rlwimi_rs_eq_ra.out.cr */, 0u },
    /* rlwimi 0,5,3,2,29 */
    { VG_LOGICAL, 0x50A018BAu /* ref:rlwimi_ra_r0.word */,
      { {0, 0xC0000003u /* ref:rlwimi_ra_r0.in.r0 */}, {5, 0x2468ACE0u /* ref:rlwimi_ra_r0.in.r5 */} }, 2,
      0x00000000u /* ref:rlwimi_ra_r0.in.cr */,
      0u, 0u,
      { {0, 0xE3456703u /* ref:rlwimi_ra_r0.out.r0 */} }, 1,
      0x00000000u /* ref:rlwimi_ra_r0.out.cr */, 0u },
    /* rlwimi 3,29,0,29,26 */
    { VG_LOGICAL, 0x53A30774u /* ref:rlwimi_compiled_r29_mb29.word */,
      { {3, 0xFEDCBA98u /* ref:rlwimi_compiled_r29_mb29.in.r3 */}, {29, 0x13579BC7u /* ref:rlwimi_compiled_r29_mb29.in.r29 */} }, 2,
      0x00000000u /* ref:rlwimi_compiled_r29_mb29.in.cr */,
      0u, 0u,
      { {3, 0x13579BDFu /* ref:rlwimi_compiled_r29_mb29.out.r3 */} }, 1,
      0x00000000u /* ref:rlwimi_compiled_r29_mb29.out.cr */, 0u },
    /* rlwimi 3,29,0,30,27 */
    { VG_LOGICAL, 0x53A307B6u /* ref:rlwimi_compiled_r29_mb30.word */,
      { {3, 0xFEDCBA9Fu /* ref:rlwimi_compiled_r29_mb30.in.r3 */}, {29, 0x2468ACE0u /* ref:rlwimi_compiled_r29_mb30.in.r29 */} }, 2,
      0x00000000u /* ref:rlwimi_compiled_r29_mb30.in.cr */,
      0u, 0u,
      { {3, 0x2468ACECu /* ref:rlwimi_compiled_r29_mb30.out.r3 */} }, 1,
      0x00000000u /* ref:rlwimi_compiled_r29_mb30.out.cr */, 0u },
    /* rlwimi 3,30,0,29,26 */
    { VG_LOGICAL, 0x53C30774u /* ref:rlwimi_compiled_r30_mb29.word */,
      { {3, 0x71B8D2F9u /* ref:rlwimi_compiled_r30_mb29.in.r3 */}, {30, 0x3C96E1A5u /* ref:rlwimi_compiled_r30_mb29.in.r30 */} }, 2,
      0x00000000u /* ref:rlwimi_compiled_r30_mb29.in.cr */,
      0u, 0u,
      { {3, 0x3C96E1BDu /* ref:rlwimi_compiled_r30_mb29.out.r3 */} }, 1,
      0x00000000u /* ref:rlwimi_compiled_r30_mb29.out.cr */, 0u },
    /* rlwimi 3,30,0,30,27 */
    { VG_LOGICAL, 0x53C307B6u /* ref:rlwimi_compiled_r30_mb30.word */,
      { {3, 0x0F1E2D3Fu /* ref:rlwimi_compiled_r30_mb30.in.r3 */}, {30, 0xC3E16930u /* ref:rlwimi_compiled_r30_mb30.in.r30 */} }, 2,
      0x00000000u /* ref:rlwimi_compiled_r30_mb30.in.cr */,
      0u, 0u,
      { {3, 0xC3E1693Cu /* ref:rlwimi_compiled_r30_mb30.out.r3 */} }, 1,
      0x00000000u /* ref:rlwimi_compiled_r30_mb30.out.cr */, 0u },
};

static int run_group(unsigned group) {
    for (size_t i = 0; i < COUNT(vectors); ++i)
        if (vectors[i].group == group) RUN(run_vector(&vectors[i]));
    return 0;
}

/* Conditional branch to LR: the program loads r6 with the LR value, sets CR0 (when nonzero), moves r6 to LR
 * with mtlr, then runs the word. The expected PC is a tagged literal; the word retires exactly once, and
 * every GPR, CR, LR and CTR stays as set. */
struct bvector { uint32_t word, cr_in, lr_in, pc_in, pc_out; };

static const struct bvector bvectors[] = {
    /* bclr 12,0 */
    { 0x4D800020u /* ref:bclr_bi0_taken.word */, 0x80000000u /* ref:bclr_bi0_taken.in.cr */, 0x80003207u /* ref:bclr_bi0_taken.in.lr */,
      0x80003110u /* ref:bclr_bi0_taken.in.pc */, 0x80003204u /* ref:bclr_bi0_taken.out.pc */ },
    /* bclr 12,0 */
    { 0x4D800020u /* ref:bclr_bi0_fall.word */, 0x40000000u /* ref:bclr_bi0_fall.in.cr */, 0x80003207u /* ref:bclr_bi0_fall.in.lr */,
      0x80003110u /* ref:bclr_bi0_fall.in.pc */, 0x80003114u /* ref:bclr_bi0_fall.out.pc */ },
    /* bclr 12,1 */
    { 0x4D810020u /* ref:bclr_bi1_taken.word */, 0x40000000u /* ref:bclr_bi1_taken.in.cr */, 0x80003D0Fu /* ref:bclr_bi1_taken.in.lr */,
      0x80003110u /* ref:bclr_bi1_taken.in.pc */, 0x80003D0Cu /* ref:bclr_bi1_taken.out.pc */ },
    /* bclr 12,1 */
    { 0x4D810020u /* ref:bclr_bi1_fall.word */, 0x20000000u /* ref:bclr_bi1_fall.in.cr */, 0x80003D0Fu /* ref:bclr_bi1_fall.in.lr */,
      0x80003110u /* ref:bclr_bi1_fall.in.pc */, 0x80003114u /* ref:bclr_bi1_fall.out.pc */ },
    /* bclr 12,2 */
    { 0x4D820020u /* ref:bclr_bi2_taken.word */, 0x20000000u /* ref:bclr_bi2_taken.in.cr */, 0x80004003u /* ref:bclr_bi2_taken.in.lr */,
      0x80003110u /* ref:bclr_bi2_taken.in.pc */, 0x80004000u /* ref:bclr_bi2_taken.out.pc */ },
    /* bclr 12,2 */
    { 0x4D820020u /* ref:bclr_bi2_fall.word */, 0x80000000u /* ref:bclr_bi2_fall.in.cr */, 0x80004003u /* ref:bclr_bi2_fall.in.lr */,
      0x80003110u /* ref:bclr_bi2_fall.in.pc */, 0x80003114u /* ref:bclr_bi2_fall.out.pc */ },
    /* bclr 12,2 */
    { 0x4D820020u /* ref:bclr_bi2_cr_clear.word */, 0x00000000u /* ref:bclr_bi2_cr_clear.in.cr */, 0x80004003u /* ref:bclr_bi2_cr_clear.in.lr */,
      0x8000310Cu /* ref:bclr_bi2_cr_clear.in.pc */, 0x80003110u /* ref:bclr_bi2_cr_clear.out.pc */ },
    /* bclr 12,3 */
    { 0x4D830020u /* ref:bclr_bi3_never.word */, 0x20000000u /* ref:bclr_bi3_never.in.cr */, 0x80004003u /* ref:bclr_bi3_never.in.lr */,
      0x80003110u /* ref:bclr_bi3_never.in.pc */, 0x80003114u /* ref:bclr_bi3_never.out.pc */ },
    /* bclr 12,4 */
    { 0x4D840020u /* ref:bclr_bi4_never.word */, 0x80000000u /* ref:bclr_bi4_never.in.cr */, 0x80004003u /* ref:bclr_bi4_never.in.lr */,
      0x80003110u /* ref:bclr_bi4_never.in.pc */, 0x80003114u /* ref:bclr_bi4_never.out.pc */ },
    /* bclr 12,31 */
    { 0x4D9F0020u /* ref:bclr_bi31_never.word */, 0x20000000u /* ref:bclr_bi31_never.in.cr */, 0x80004003u /* ref:bclr_bi31_never.in.lr */,
      0x80003110u /* ref:bclr_bi31_never.in.pc */, 0x80003114u /* ref:bclr_bi31_never.out.pc */ },
    /* bclr 12,0 */
    { 0x4D800020u /* ref:bclr_lr_zero.word */, 0x80000000u /* ref:bclr_lr_zero.in.cr */, 0x00000000u /* ref:bclr_lr_zero.in.lr */,
      0x80003110u /* ref:bclr_lr_zero.in.pc */, 0x00000000u /* ref:bclr_lr_zero.out.pc */ },
    /* bclr 12,1 */
    { 0x4D810020u /* ref:bclr_lr_all_ones.word */, 0x40000000u /* ref:bclr_lr_all_ones.in.cr */, 0xFFFFFFFFu /* ref:bclr_lr_all_ones.in.lr */,
      0x80003110u /* ref:bclr_lr_all_ones.in.pc */, 0xFFFFFFFCu /* ref:bclr_lr_all_ones.out.pc */ },
    /* bclr 12,2 */
    { 0x4D820020u /* ref:bclr_lr_low_bits.word */, 0x20000000u /* ref:bclr_lr_low_bits.in.cr */, 0x80003203u /* ref:bclr_lr_low_bits.in.lr */,
      0x80003110u /* ref:bclr_lr_low_bits.in.pc */, 0x80003200u /* ref:bclr_lr_low_bits.out.pc */ },
};

static int branch_state_is(gc_machine *m, const struct bvector *v, uint32_t pc) {
    gc_registers r; gc_control_registers lr; gc_count_registers ctr;
    CHECK(gc_read_registers(m, &r) == GC_OK && gc_read_control_registers(m, &lr) == GC_OK &&
          gc_read_count_registers(m, &ctr) == GC_OK);
    for (unsigned i = 0; i < 32; ++i) CHECK(r.gpr[i] == (i == 6 ? v->lr_in : 0u));
    CHECK(r.pc == pc && r.cr == v->cr_in && lr.lr == v->lr_in && ctr.ctr == 0);
    return 0;
}

static int run_branch(const struct bvector *v) {
    const struct rv in[1] = {{6, v->lr_in}};
    uint32_t words[16];
    gc_machine *m = NULL; gc_progress p;
    CHECK(cr_supported(v->cr_in));
    size_t n = prologue(words, in, 1, v->cr_in);
    words[n++] = UINT32_C(0x7c0803a6) | (6u << 21); /* mtlr r6 */
    words[n] = v->word;
    CHECK(ENTRY + 4u * (uint32_t)n == v->pc_in);
    CHECK(build(words, n + 1, 0, 0, 0, 0, &m));
    CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);
    CHECK(branch_state_is(m, v, v->pc_in) == 0);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 1 && p.stop == GC_BUDGET_EXHAUSTED && p.pc == v->pc_out);
    CHECK(branch_state_is(m, v, v->pc_out) == 0);
    gc_destroy(m);
    return 0;
}

static int run_branches(void) {
    for (size_t i = 0; i < COUNT(bvectors); ++i) RUN(run_branch(&bvectors[i]));
    return 0;
}

/* Refused or faulting single instructions. memory selects the case that owns the vector. */
struct refusal {
    int memory;
    uint32_t word;
    struct rv in[3]; unsigned nin;
    gc_stop stop;
};

static const struct refusal refusals[] = {
    /* lhz 3,0(0) */
    { 1, 0xA0600000u /* ref:lhz_ra0_zero_base.word */, { {0, 0x80004000u /* ref:lhz_ra0_zero_base.in.r0 */} }, 1, GC_MEMORY_FAULT /* ref:lhz_ra0_zero_base.stop */ },
    /* lhz 3,32767(0) */
    { 1, 0xA0607FFFu /* ref:lhz_ra0_dmax.word */, { {0, 0x80004000u /* ref:lhz_ra0_dmax.in.r0 */} }, 1, GC_MEMORY_FAULT /* ref:lhz_ra0_dmax.stop */ },
    /* lhz 3,-1(0) */
    { 1, 0xA060FFFFu /* ref:lhz_ra0_dneg1.word */, { {0, 0x80004000u /* ref:lhz_ra0_dneg1.in.r0 */} }, 1, GC_MEMORY_FAULT /* ref:lhz_ra0_dneg1.stop */ },
    /* lhz 3,1(4) */
    { 1, 0xA0640001u /* ref:lhz_wrap.word */, { {4, 0xFFFFFFFFu /* ref:lhz_wrap.in.r4 */} }, 1, GC_MEMORY_FAULT /* ref:lhz_wrap.stop */ },
    /* lhz 3,1(4) */
    { 1, 0xA0640001u /* ref:lhz_odd_disp.word */, { {4, 0x80004000u /* ref:lhz_odd_disp.in.r4 */} }, 1, GC_MEMORY_FAULT /* ref:lhz_odd_disp.stop */ },
    /* sth 3,0(0) */
    { 1, 0xB0600000u /* ref:sth_ra0_zero_base.word */, { {0, 0x80004000u /* ref:sth_ra0_zero_base.in.r0 */} }, 1, GC_MEMORY_FAULT /* ref:sth_ra0_zero_base.stop */ },
    /* sth 3,32767(0) */
    { 1, 0xB0607FFFu /* ref:sth_ra0_dmax.word */, { {0, 0x80004000u /* ref:sth_ra0_dmax.in.r0 */} }, 1, GC_MEMORY_FAULT /* ref:sth_ra0_dmax.stop */ },
    /* sth 3,-1(0) */
    { 1, 0xB060FFFFu /* ref:sth_ra0_dneg1.word */, { {0, 0x80004000u /* ref:sth_ra0_dneg1.in.r0 */} }, 1, GC_MEMORY_FAULT /* ref:sth_ra0_dneg1.stop */ },
    /* sth 3,1(4) */
    { 1, 0xB0640001u /* ref:sth_wrap.word */, { {4, 0xFFFFFFFFu /* ref:sth_wrap.in.r4 */} }, 1, GC_MEMORY_FAULT /* ref:sth_wrap.stop */ },
    /* sth 3,1(4) */
    { 1, 0xB0640001u /* ref:sth_odd_disp.word */, { {4, 0x80004000u /* ref:sth_odd_disp.in.r4 */} }, 1, GC_MEMORY_FAULT /* ref:sth_odd_disp.stop */ },
    /* stb 3,0(0) */
    { 1, 0x98600000u /* ref:stb_ra0_zero_base.word */, { {0, 0x80004000u /* ref:stb_ra0_zero_base.in.r0 */} }, 1, GC_MEMORY_FAULT /* ref:stb_ra0_zero_base.stop */ },
    /* stb 3,32767(0) */
    { 1, 0x98607FFFu /* ref:stb_ra0_dmax.word */, { {0, 0x80004000u /* ref:stb_ra0_dmax.in.r0 */} }, 1, GC_MEMORY_FAULT /* ref:stb_ra0_dmax.stop */ },
    /* stb 3,-1(0) */
    { 1, 0x9860FFFFu /* ref:stb_ra0_dneg1.word */, { {0, 0x80004000u /* ref:stb_ra0_dneg1.in.r0 */} }, 1, GC_MEMORY_FAULT /* ref:stb_ra0_dneg1.stop */ },
    /* stb 3,1(4) */
    { 1, 0x98640001u /* ref:stb_wrap.word */, { {4, 0xFFFFFFFFu /* ref:stb_wrap.in.r4 */} }, 1, GC_MEMORY_FAULT /* ref:stb_wrap.stop */ },
    /* stbx 3,0,5 */
    { 1, 0x7C6029AEu /* ref:stbx_ra0_unmapped.word */, { {0, 0x80004000u /* ref:stbx_ra0_unmapped.in.r0 */}, {5, 0x81800000u /* ref:stbx_ra0_unmapped.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:stbx_ra0_unmapped.stop */ },
    /* stbx 3,4,5 */
    { 1, 0x7C6429AEu /* ref:stbx_wrap.word */, { {4, 0xFFFFFFFFu /* ref:stbx_wrap.in.r4 */}, {5, 0x00000001u /* ref:stbx_wrap.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:stbx_wrap.stop */ },
    /* lwzux 3,0,5 */
    { 1, 0x7C60286Eu /* ref:lwzux_ra0.word */, { {0, 0x80004000u /* ref:lwzux_ra0.in.r0 */}, {5, 0x80004000u /* ref:lwzux_ra0.in.r5 */} }, 2, GC_UNSUPPORTED /* ref:lwzux_ra0.stop */ },
    /* lwzux 4,4,5 */
    { 1, 0x7C84286Eu /* ref:lwzux_ra_eq_rd.word */, { {4, 0x80003FF8u /* ref:lwzux_ra_eq_rd.in.r4 */}, {5, 0x00000008u /* ref:lwzux_ra_eq_rd.in.r5 */} }, 2, GC_UNSUPPORTED /* ref:lwzux_ra_eq_rd.stop */ },
    /* lwzux 3,4,5 */
    { 1, 0x7C64286Eu /* ref:lwzux_misaligned.word */, { {4, 0x80004000u /* ref:lwzux_misaligned.in.r4 */}, {5, 0x00000001u /* ref:lwzux_misaligned.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:lwzux_misaligned.stop */ },
    /* lwzux 3,4,5 */
    { 1, 0x7C64286Eu /* ref:lwzux_wrap.word */, { {4, 0xFFFFFFFFu /* ref:lwzux_wrap.in.r4 */}, {5, 0x00000001u /* ref:lwzux_wrap.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:lwzux_wrap.stop */ },
    /* lwzux 3,4,5 */
    { 1, 0x7C64286Eu /* ref:lwzux_past_end.word */, { {4, 0x817FFFFCu /* ref:lwzux_past_end.in.r4 */}, {5, 0x00000004u /* ref:lwzux_past_end.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:lwzux_past_end.stop */ },
    /* dcbf 4,5 */
    { 0, 0x7C0428ACu /* ref:dcbf_past_end.word */, { {4, 0x81800000u /* ref:dcbf_past_end.in.r4 */} }, 1, GC_MEMORY_FAULT /* ref:dcbf_past_end.stop */ },
    /* dcbf 4,5 */
    { 0, 0x7C0428ACu /* ref:dcbf_below_ram.word */, { {4, 0x7FFFFFFFu /* ref:dcbf_below_ram.in.r4 */} }, 1, GC_MEMORY_FAULT /* ref:dcbf_below_ram.stop */ },
    /* dcbf 4,5 */
    { 0, 0x7C0428ACu /* ref:dcbf_wrap.word */, { {4, 0xFFFFFFFFu /* ref:dcbf_wrap.in.r4 */}, {5, 0x00000001u /* ref:dcbf_wrap.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:dcbf_wrap.stop */ },
    /* dcbf 0,5 */
    { 0, 0x7C0028ACu /* ref:dcbf_ra0_unmapped.word */, { {0, 0x80004000u /* ref:dcbf_ra0_unmapped.in.r0 */}, {5, 0x81800000u /* ref:dcbf_ra0_unmapped.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:dcbf_ra0_unmapped.stop */ },
    /* stwux 3,4,5 */
    { 1, 0x7C64296Eu /* ref:stwux_misaligned.word */, { {4, 0x80004000u /* ref:stwux_misaligned.in.r4 */}, {5, 0x00000001u /* ref:stwux_misaligned.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:stwux_misaligned.stop */ },
    /* stwux 3,4,5 */
    { 1, 0x7C64296Eu /* ref:stwux_wrap.word */, { {4, 0xFFFFFFFFu /* ref:stwux_wrap.in.r4 */}, {5, 0x00000001u /* ref:stwux_wrap.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:stwux_wrap.stop */ },
    /* stwux 3,4,5 */
    { 1, 0x7C64296Eu /* ref:stwux_past_end.word */, { {4, 0x817FFFFCu /* ref:stwux_past_end.in.r4 */}, {5, 0x00000004u /* ref:stwux_past_end.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:stwux_past_end.stop */ },
    /* stwux 3,4,5 */
    { 1, 0x7C64296Eu /* ref:stwux_below_ram.word */, { {4, 0x7FFFFFFCu /* ref:stwux_below_ram.in.r4 */}, {5, 0x00000000u /* ref:stwux_below_ram.in.r5 */} }, 2, GC_MEMORY_FAULT /* ref:stwux_below_ram.stop */ },
};

static int run_refusals(int memory) {
    for (size_t i = 0; i < COUNT(refusals); ++i)
        if (refusals[i].memory == memory)
            RUN(refuse(refusals[i].word, refusals[i].in, refusals[i].nin, refusals[i].stop, 1));
    return 0;
}

/* Single-bit variants of a base word: every bit in the mask is a reserved or unsupported field of the
 * encoding and must refuse with GC_UNSUPPORTED. */
struct mask_form { int memory; uint32_t word, mask; };

static const struct mask_form mask_forms[] = {
    /* stbx 3,4,5 */
    { 1, 0x7C6429AEu /* ref:mask_stbx.word */, 0x00000001u /* ref:mask_stbx.mask */ },
    /* lwzux 3,4,5 */
    { 1, 0x7C64286Eu /* ref:mask_lwzux.word */, 0x00000001u /* ref:mask_lwzux.mask */ },
    /* or 3,4,5 */
    { 0, 0x7C832B78u /* ref:mask_or.word */, 0x00000001u /* ref:mask_or.mask */ },
    /* subf 3,4,5 */
    { 0, 0x7C642850u /* ref:mask_subf.word */, 0x00000401u /* ref:mask_subf.mask */ },
    /* cmplw 3,4 */
    { 0, 0x7C032040u /* ref:mask_cmpl.word */, 0x03E00001u /* ref:mask_cmpl.mask */ },
    /* sync */
    { 0, 0x7C0004ACu /* ref:mask_sync.word */, 0x03FFF801u /* ref:mask_sync.mask */ },
    /* eieio */
    { 0, 0x7C0006ACu /* ref:mask_eieio.word */, 0x03FFF801u /* ref:mask_eieio.mask */ },
    /* dcbf 4,5 */
    { 0, 0x7C0428ACu /* ref:mask_dcbf.word */, 0x03E00001u /* ref:mask_dcbf.mask */ },
    /* stwux 3,4,5 */
    { 1, 0x7C64296Eu /* ref:mask_stwux.word */, 0x00000001u /* ref:mask_stwux.mask */ },
    /* rlwimi 3,4,5,6,7 */
    { 0, 0x5083298Eu /* ref:mask_rlwimi.word */, 0x00000001u /* ref:mask_rlwimi.mask */ },
    /* bclr 12,2 */
    { 0, 0x4D820020u /* ref:mask_bclr.word */, 0x03E0F801u /* ref:mask_bclr.mask */ },
};

static int run_masks(int memory) {
    const struct rv in[1] = {{4, UINT32_C(0x80004000)}};
    for (size_t i = 0; i < COUNT(mask_forms); ++i) {
        if (mask_forms[i].memory != memory) continue;
        for (unsigned bit = 0; bit < 32; ++bit)
            if (mask_forms[i].mask & (UINT32_C(1) << bit))
                RUN(refuse(mask_forms[i].word ^ (UINT32_C(1) << bit), in, 1, GC_UNSUPPORTED, 1));
    }
    return 0;
}

/* Effective-address classification: expected outcome by access width at each boundary address. */
struct edge_row { uint32_t ea; gc_stop byte, half, word; };

static const struct edge_row edge_rows[] = {
    { 0x80000000u /* ref:edge_first_byte.ea */, GC_BUDGET_EXHAUSTED /* ref:edge_first_byte.byte */, GC_BUDGET_EXHAUSTED /* ref:edge_first_byte.half */, GC_BUDGET_EXHAUSTED /* ref:edge_first_byte.word */ },
    { 0x80004001u /* ref:edge_mid_odd1.ea */, GC_BUDGET_EXHAUSTED /* ref:edge_mid_odd1.byte */, GC_MEMORY_FAULT /* ref:edge_mid_odd1.half */, GC_MEMORY_FAULT /* ref:edge_mid_odd1.word */ },
    { 0x80004002u /* ref:edge_mid_odd2.ea */, GC_BUDGET_EXHAUSTED /* ref:edge_mid_odd2.byte */, GC_BUDGET_EXHAUSTED /* ref:edge_mid_odd2.half */, GC_MEMORY_FAULT /* ref:edge_mid_odd2.word */ },
    { 0x80004003u /* ref:edge_mid_odd3.ea */, GC_BUDGET_EXHAUSTED /* ref:edge_mid_odd3.byte */, GC_MEMORY_FAULT /* ref:edge_mid_odd3.half */, GC_MEMORY_FAULT /* ref:edge_mid_odd3.word */ },
    { 0x817FFFFCu /* ref:edge_last_word.ea */, GC_BUDGET_EXHAUSTED /* ref:edge_last_word.byte */, GC_BUDGET_EXHAUSTED /* ref:edge_last_word.half */, GC_BUDGET_EXHAUSTED /* ref:edge_last_word.word */ },
    { 0x817FFFFDu /* ref:edge_last_word_p1.ea */, GC_BUDGET_EXHAUSTED /* ref:edge_last_word_p1.byte */, GC_MEMORY_FAULT /* ref:edge_last_word_p1.half */, GC_MEMORY_FAULT /* ref:edge_last_word_p1.word */ },
    { 0x817FFFFEu /* ref:edge_last_half.ea */, GC_BUDGET_EXHAUSTED /* ref:edge_last_half.byte */, GC_BUDGET_EXHAUSTED /* ref:edge_last_half.half */, GC_MEMORY_FAULT /* ref:edge_last_half.word */ },
    { 0x817FFFFFu /* ref:edge_last_byte.ea */, GC_BUDGET_EXHAUSTED /* ref:edge_last_byte.byte */, GC_MEMORY_FAULT /* ref:edge_last_byte.half */, GC_MEMORY_FAULT /* ref:edge_last_byte.word */ },
    { 0x81800000u /* ref:edge_past_end.ea */, GC_MEMORY_FAULT /* ref:edge_past_end.byte */, GC_MEMORY_FAULT /* ref:edge_past_end.half */, GC_MEMORY_FAULT /* ref:edge_past_end.word */ },
    { 0x7FFFFFFFu /* ref:edge_below_ram.ea */, GC_MEMORY_FAULT /* ref:edge_below_ram.byte */, GC_MEMORY_FAULT /* ref:edge_below_ram.half */, GC_MEMORY_FAULT /* ref:edge_below_ram.word */ },
    { 0x7FFFFFFCu /* ref:edge_below_aligned.ea */, GC_MEMORY_FAULT /* ref:edge_below_aligned.byte */, GC_MEMORY_FAULT /* ref:edge_below_aligned.half */, GC_MEMORY_FAULT /* ref:edge_below_aligned.word */ },
    { 0x00000000u /* ref:edge_zero.ea */, GC_MEMORY_FAULT /* ref:edge_zero.byte */, GC_MEMORY_FAULT /* ref:edge_zero.half */, GC_MEMORY_FAULT /* ref:edge_zero.word */ },
    { 0xFFFFFFFFu /* ref:edge_max_address.ea */, GC_MEMORY_FAULT /* ref:edge_max_address.byte */, GC_MEMORY_FAULT /* ref:edge_max_address.half */, GC_MEMORY_FAULT /* ref:edge_max_address.word */ },
};

enum { KIND_LOAD, KIND_STORE, KIND_TOUCH };
struct edge_form { uint32_t word; unsigned width, kind; };

static const struct edge_form edge_forms[] = {
    /* lhz 3,0(4) */
    { 0xA0640000u /* ref:edge_base.lhz.word */, 2, KIND_LOAD },
    /* sth 3,0(4) */
    { 0xB0640000u /* ref:edge_base.sth.word */, 2, KIND_STORE },
    /* stb 3,0(4) */
    { 0x98640000u /* ref:edge_base.stb.word */, 1, KIND_STORE },
    /* stbx 3,4,5 */
    { 0x7C6429AEu /* ref:edge_base.stbx.word */, 1, KIND_STORE },
    /* lwzux 3,4,5 */
    { 0x7C64286Eu /* ref:edge_base.lwzux.word */, 4, KIND_LOAD },
    /* dcbf 4,5 */
    { 0x7C0428ACu /* ref:edge_base.dcbf.word */, 1, KIND_TOUCH },
};

static uint32_t big_endian(const uint8_t *bytes, unsigned width) {
    uint32_t value = 0;
    for (unsigned i = 0; i < width; ++i) value = (value << 8) | bytes[i];
    return value;
}

static int edge_run(const struct edge_form *f, const struct edge_row *row) {
    const gc_stop expect = f->width == 1 ? row->byte : (f->width == 2 ? row->half : row->word);
    const struct rv in[2] = {{3, SENTINEL}, {4, row->ea}};
    uint32_t words[8];
    uint8_t bytes[4]; gc_machine *m = NULL; gc_progress p; gc_registers r;
    if (expect == GC_MEMORY_FAULT) return refuse(f->word, in, 2, GC_MEMORY_FAULT, 0);
    CHECK(expect == GC_BUDGET_EXHAUSTED);
    const size_t n = prologue(words, in, 2, 0);
    words[n] = f->word;
    CHECK(build(words, n + 1, 0, 0, 0, 0, &m));
    CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK && p.retired == n);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 1 && p.stop == GC_BUDGET_EXHAUSTED &&
          p.pc == ENTRY + 4u * (uint32_t)(n + 1) && p.instruction == 0);
    CHECK(gc_read_registers(m, &r) == GC_OK && r.pc == p.pc);
    CHECK(gc_read_memory(m, row->ea, bytes, f->width) == GC_OK);
    if (f->kind == KIND_LOAD) {
        CHECK(r.gpr[3] == big_endian(bytes, f->width));
    } else {
        CHECK(r.gpr[3] == SENTINEL);
        if (f->kind == KIND_STORE) CHECK(big_endian(bytes, f->width) == (SENTINEL & (f->width == 1 ? 0xffu : 0xffffu)));
    }
    CHECK(r.gpr[4] == row->ea);
    for (unsigned i = 0; i < 32; ++i) if (i != 3 && i != 4) CHECK(r.gpr[i] == 0);
    gc_destroy(m);
    return 0;
}

static int run_edge_matrix(void) {
    for (size_t row = 0; row < COUNT(edge_rows); ++row)
        for (size_t form = 0; form < COUNT(edge_forms); ++form)
            RUN(edge_run(&edge_forms[form], &edge_rows[row]));
    return 0;
}

/* The four time-base encodings: mfspr XO 339 and mftb XO 371 for TBR 268 and 269. */
static const uint32_t time_base_words[] = {
    /* mfspr 3,268 */
    0x7C6C42A6u /* ref:tb_mfspr_tbl.word */,
    /* mfspr 3,269 */
    0x7C6D42A6u /* ref:tb_mfspr_tbu.word */,
    /* mftb 3,268 */
    0x7C6C42E6u /* ref:tb_mftb_tbl.word */,
    /* mftb 3,269 */
    0x7C6D42E6u /* ref:tb_mftb_tbu.word */,
};

/* Neighbouring forms that are not on the Implement list stay refused. */
static const uint32_t neighbor_words[] = {
    /* lbz 3,0(4) */
    0x88640000u /* ref:neighbor_lbz.word */,
    /* lbzu 3,1(4) */
    0x8C640001u /* ref:neighbor_lbzu.word */,
    /* lhzu 3,2(4) */
    0xA4640002u /* ref:neighbor_lhzu.word */,
    /* lha 3,2(4) */
    0xA8640002u /* ref:neighbor_lha.word */,
    /* lhau 3,2(4) */
    0xAC640002u /* ref:neighbor_lhau.word */,
    /* stbu 3,1(4) */
    0x9C640001u /* ref:neighbor_stbu.word */,
    /* sthu 3,2(4) */
    0xB4640002u /* ref:neighbor_sthu.word */,
    /* lbzx 3,4,5 */
    0x7C6428AEu /* ref:neighbor_lbzx.word */,
    /* lhzx 3,4,5 */
    0x7C642A2Eu /* ref:neighbor_lhzx.word */,
    /* lhax 3,4,5 */
    0x7C642AAEu /* ref:neighbor_lhax.word */,
    /* sthx 3,4,5 */
    0x7C642B2Eu /* ref:neighbor_sthx.word */,
    /* stwx 3,4,5 */
    0x7C64292Eu /* ref:neighbor_stwx.word */,
    /* lbzux 3,4,5 */
    0x7C6428EEu /* ref:neighbor_lbzux.word */,
    /* lhzux 3,4,5 */
    0x7C642A6Eu /* ref:neighbor_lhzux.word */,
    /* stwux. 3,4,5 */
    0x7C64296Fu /* ref:neighbor_stwux_rc1.word */,
    /* stwux 3,0,5 */
    0x7C60296Eu /* ref:neighbor_stwux_ra0.word */,
    /* stbux 3,4,5 */
    0x7C6429EEu /* ref:neighbor_stbux.word */,
    /* sthux 3,4,5 */
    0x7C642B6Eu /* ref:neighbor_sthux.word */,
    /* lhbrx 3,4,5 */
    0x7C642E2Cu /* ref:neighbor_lhbrx.word */,
    /* sthbrx 3,4,5 */
    0x7C642F2Cu /* ref:neighbor_sthbrx.word */,
    /* and 3,4,5 */
    0x7C832838u /* ref:neighbor_and.word */,
    /* andc 3,4,5 */
    0x7C832878u /* ref:neighbor_andc.word */,
    /* xor 3,4,5 */
    0x7C832A78u /* ref:neighbor_xor.word */,
    /* nor 3,4,5 */
    0x7C8328F8u /* ref:neighbor_nor.word */,
    /* extsb 3,4 */
    0x7C830774u /* ref:neighbor_extsb.word */,
    /* extsh 3,4 */
    0x7C830734u /* ref:neighbor_extsh.word */,
    /* cntlzw 3,4 */
    0x7C830034u /* ref:neighbor_cntlzw.word */,
    /* slw 3,4,5 */
    0x7C832830u /* ref:neighbor_slw.word */,
    /* srw 3,4,5 */
    0x7C832C30u /* ref:neighbor_srw.word */,
    /* sraw 3,4,5 */
    0x7C832E30u /* ref:neighbor_sraw.word */,
    /* srawi 3,4,7 */
    0x7C833E70u /* ref:neighbor_srawi.word */,
    /* neg 3,4 */
    0x7C6400D0u /* ref:neighbor_neg.word */,
    /* subfc 3,4,5 */
    0x7C642810u /* ref:neighbor_subfc.word */,
    /* subfe 3,4,5 */
    0x7C642910u /* ref:neighbor_subfe.word */,
    /* addc 3,4,5 */
    0x7C642814u /* ref:neighbor_addc.word */,
    /* adde 3,4,5 */
    0x7C642914u /* ref:neighbor_adde.word */,
    /* mullw 3,4,5 */
    0x7C6429D6u /* ref:neighbor_mullw.word */,
    /* divwu 3,4,5 */
    0x7C642B96u /* ref:neighbor_divwu.word */,
    /* cmpw 3,4 */
    0x7C032000u /* ref:neighbor_cmp.word */,
    /* andis. 3,4,0xff */
    0x748300FFu /* ref:neighbor_andis.word */,
    /* xori 3,4,0xff */
    0x688300FFu /* ref:neighbor_xori.word */,
    /* mulli 3,4,-7 */
    0x1C64FFF9u /* ref:neighbor_mulli.word */,
    /* subfic 3,4,100 */
    0x20640064u /* ref:neighbor_subfic.word */,
    /* isync */
    0x4C00012Cu /* ref:neighbor_isync.word */,
    /* icbi 4,5 */
    0x7C042FACu /* ref:neighbor_icbi.word */,
    /* bclr 4,2 */
    0x4C820020u /* ref:neighbor_bclr_bo4.word */,
    /* bclrl 12,2 */
    0x4D820021u /* ref:neighbor_bclr_lk1.word */,
    /* bcctr 12,2 */
    0x4D820420u /* ref:neighbor_bcctr.word */,
    /* rlwimi. 3,29,0,30,27 */
    0x53A307B7u /* ref:neighbor_rlwimi_rc1.word */,
    /* bclr 16,2 */
    0x4E020020u /* ref:neighbor_bclr_bo16.word */,
    /* bclr 18,2 */
    0x4E420020u /* ref:neighbor_bclr_bo18.word */,
    /* bclr 13,2 */
    0x4DA20020u /* ref:neighbor_bclr_bo13.word */,
    /* bclr 15,2 */
    0x4DE20020u /* ref:neighbor_bclr_bo15.word */,
    /* bclr 12,2,1 */
    0x4D820820u /* ref:neighbor_bclr_bh1.word */,
};

static int forms_byte_half_loads(void) { return run_group(VG_LOADS); }
static int forms_byte_half_stores(void) { return run_group(VG_STORES); }
static int forms_update_indexed(void) { return run_group(VG_INDEXED); }
static int forms_logical(void) { return run_group(VG_LOGICAL); }
static int forms_arithmetic(void) { return run_group(VG_ARITH); }
static int forms_compare_record(void) {
    RUN(run_group(VG_COMPARE));
    return run_branches();
}
static int forms_barriers(void) { return run_group(VG_BARRIERS); }

static int forms_memory_edges(void) {
    RUN(run_group(VG_EDGES));
    return run_edge_matrix();
}

static int forms_memory_refusals(void) {
    RUN(run_refusals(1));
    RUN(run_masks(1));
    return 0;
}

static int forms_nonmemory_refusals(void) {
    RUN(run_refusals(0));
    RUN(run_masks(0));
    for (size_t i = 0; i < COUNT(neighbor_words); ++i) RUN(refuse(neighbor_words[i], NULL, 0, GC_UNSUPPORTED, 0));
    return 0;
}

static int forms_time_base_refused(void) {
    for (size_t i = 0; i < COUNT(time_base_words); ++i) {
        RUN(refuse(time_base_words[i], NULL, 0, GC_UNSUPPORTED, 1));
        RUN(synthetic_refuse(time_base_words[i]));
    }
    return 0;
}

/* Every new word, including every single-bit variant, is refused on the synthetic profile. */
static int forms_synthetic_refused(void) {
    static uint32_t words[2048];
    size_t n = 0;
#define ADD(w) do { CHECK(n < COUNT(words)); words[n++] = (w); } while (0)
    for (size_t i = 0; i < COUNT(vectors); ++i) ADD(vectors[i].word);
    for (size_t i = 0; i < COUNT(bvectors); ++i) ADD(bvectors[i].word);
    for (size_t i = 0; i < COUNT(refusals); ++i) ADD(refusals[i].word);
    for (size_t i = 0; i < COUNT(edge_forms); ++i) ADD(edge_forms[i].word);
    for (size_t i = 0; i < COUNT(time_base_words); ++i) ADD(time_base_words[i]);
    for (size_t i = 0; i < COUNT(mask_forms); ++i)
        for (unsigned bit = 0; bit < 32; ++bit)
            if (mask_forms[i].mask & (UINT32_C(1) << bit)) ADD(mask_forms[i].word ^ (UINT32_C(1) << bit));
    for (size_t i = 0; i < COUNT(neighbor_words); ++i) ADD(neighbor_words[i]);
#undef ADD
    for (size_t i = 0; i < n; ++i) RUN(synthetic_refuse(words[i]));
    return 0;
}

/* Loads a known halfword and compares it with a deliberately wrong expectation (sign extension). */
static int wrong_result(void) {
    const uint32_t words[] = {UINT32_C(0x3c808000), UINT32_C(0x60844000), UINT32_C(0xa0640000)};
    gc_machine *m = NULL; gc_progress p; gc_registers r;
    active = "wrong_result";
    CHECK(build(words, 3, 0, 1, UINT32_C(0x80004000), UINT32_C(0x8001abcd), &m));
    CHECK(gc_advance(m, 3, &p) == GC_OK && p.retired == 3 && p.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &r) == GC_OK);
    ++checks;
    if (r.gpr[3] != UINT32_C(0xffff8001)) {
        fprintf(stderr, "EXPECTED_FORMS_WRONG_RESULT observed=0x%08x expected=0x%08x\n",
                (unsigned)r.gpr[3], (unsigned)UINT32_C(0xffff8001));
        gc_destroy(m); return 42;
    }
    gc_destroy(m); return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"forms_byte_half_loads", forms_byte_half_loads},
        {"forms_byte_half_stores", forms_byte_half_stores},
        {"forms_update_indexed", forms_update_indexed},
        {"forms_logical", forms_logical},
        {"forms_arithmetic", forms_arithmetic},
        {"forms_compare_record", forms_compare_record},
        {"forms_barriers", forms_barriers},
        {"forms_memory_edges", forms_memory_edges},
        {"forms_memory_refusals", forms_memory_refusals},
        {"forms_nonmemory_refusals", forms_nonmemory_refusals},
        {"forms_synthetic_refused", forms_synthetic_refused},
        {"forms_time_base_refused", forms_time_base_refused},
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
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}",
               i ? "," : "", active, checks, rc ? "failed" : "passed");
    }
    puts("]}");
    return failed;
}
