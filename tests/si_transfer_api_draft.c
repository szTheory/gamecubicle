/* SI-02 and SI-03 public-API checks for the homebrew-si-1 profile: standard-pad transfers at the
 * SICOMCSR store, the poll delivery function, the INBUF read lock and RDST.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through
 * gc_create_homebrew_ex; no producer, generated header or fixture is needed. The encoder macros follow
 * the PowerPC field layouts and share nothing with src/. The private seams (a host pad store, a state
 * hash, a poll instant and the event counters) come from src/test_si.h and exist only in the
 * allocation-test variant of the library, which this test links without defining its allocation macro.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word
 * ref, a colon and an id, with one tag per id. Each guest word row is a name string followed by a braced word list and is
 * checked as a whole. tools/si_reference.py derives every tagged value and every row from the SI tables
 * (commands, response layouts, refusal and no-response markers, lock and RDST rules) with its own
 * register-level model, never from emulator output; it shares no code with src/ and never runs the
 * emulator. When a derived value and a literal disagree, find which one is wrong from the tables; do not
 * edit either side to match the other. The command lines
 *
 *     python3 -I tools/si_reference.py --check tests/si_transfer_api.c
 *     python3 -I tools/si_reference.py --self-test
 *
 * Every rule here is spec-derived, hardware-unverified; this proves rule-following, not hardware accuracy.
 */
#include "gamecubicle/gamecubicle.h"
#include "test_si.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)

static unsigned checks;
static const char *active = "si_transfer";

#define SI_BASE UINT32_C(0xCC006400) /* ref:si_base */
#define TRACE_BASE UINT32_C(0x80002000) /* ref:trace_base_addr */
#define POISON UINT32_C(0xA5A5A5A5) /* ref:poison_word */
#define ID_WORD_PORT0 UINT32_C(0x09000000) /* ref:id_word_port0 */

/* Register offsets and bit positions of this test's own programs (the layout is the one the oracle's
 * rows were assembled from). */
#define OFF_OUTBUF(ch) (12u * (ch))
#define OFF_INBUFH(ch) (12u * (ch) + 4u)
#define OFF_INBUFL(ch) (12u * (ch) + 8u)
#define OFF_SICOMCSR 0x34u
#define OFF_SISR 0x38u
#define OFF_SIBUF(word) (0x80u + 4u * (word))
#define CSR_TCINT (UINT32_C(1) << 31)
#define CSR_COMERR (UINT32_C(1) << 29)
#define CSR_TSTART UINT32_C(1)

/* Instruction encoders: primary opcode in bits 0-5, the standard D layout. */
#define OP_D(op, rt, ra, imm) (((uint32_t)(op) << 26) | ((uint32_t)(rt) << 21) | \
                               ((uint32_t)(ra) << 16) | ((uint32_t)(imm) & UINT32_C(0xffff)))
#define LIS(rt, imm) OP_D(15, rt, 0, imm)
#define ORI(ra, rs, imm) OP_D(24, rs, ra, imm)
#define LWZ(rt, ra, d) OP_D(32, rt, ra, d)
#define LHZ(rt, ra, d) OP_D(40, rt, ra, d)
#define STH(rs, ra, d) OP_D(44, rs, ra, d)
#define STW(rs, ra, d) OP_D(36, rs, ra, d)
#define B_SELF UINT32_C(0x48000000)

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}
static uint32_t get(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | (uint32_t)p[3];
}

/* DOL image of literal words at ENTRY: header (256 bytes, one text section and the entry point)
 * followed by the words. The caller supplies a buffer of 256 + 4 * count bytes. */
static size_t dol_image(const uint32_t *words, size_t count, uint8_t *bytes) {
    memset(bytes, 0, 256 + 4 * count);
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4);
    put(bytes + 0xe0, ENTRY);
    return 256 + count * 4;
}

#define MAX_IMAGE_WORDS 24000u
static uint8_t image_bytes[256 + 4 * MAX_IMAGE_WORDS];

static int build(const uint32_t *words, size_t count, gc_machine **out) {
    if (!count || count > MAX_IMAGE_WORDS) return 0;
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_SI, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, image_bytes, dol_image(words, count, image_bytes), out) == GC_OK;
}

/* The host pad stores: four distinct ones for the four ports and one replacement. buttons is the 16-bit
 * wire word and axes the six wire bytes (stick x, stick y, c-stick x, c-stick y, left trigger, right
 * trigger). These are test inputs, not expected results. */
struct pad_store { uint32_t buttons; uint8_t axes[6]; };
static const struct pad_store stores[4] = {
    {0x0101, {0x10, 0x20, 0x30, 0x40, 0x50, 0x60}},
    {0x1F7F, {0xFF, 0x00, 0x7F, 0x81, 0xFF, 0x00}},
    {0x0040, {0x80, 0x80, 0x80, 0x80, 0x01, 0xFE}},
    {0x0A28, {0x01, 0xFE, 0x02, 0xFD, 0x03, 0xFC}},
};
static const struct pad_store store_new = {0x1000, {0xAA, 0xBB, 0xCC, 0xDD, 0xEE, 0x11}};

static int set_pad(gc_machine *m, unsigned port, const struct pad_store *s) {
    CHECK(gc_test_si_set_pad(m, port, 1, s->buttons, s->axes) == 1);
    return 0;
}

/* SICOMCSR value of the oracle's rows: TCINT, the two masks, the lengths, the channel and TSTART. */
static uint32_t csr_word(unsigned ch, unsigned out_len, unsigned in_len, unsigned tstart, unsigned tcint,
                         unsigned tcintmsk, unsigned rdstmsk) {
    return ((uint32_t)tcint << 31) | ((uint32_t)tcintmsk << 30) | ((uint32_t)rdstmsk << 27) |
           ((uint32_t)(out_len & 0x7Fu) << 16) | ((uint32_t)(in_len & 0x7Fu) << 8) | ((uint32_t)ch << 1) | tstart;
}

/* Guest programs built here (not rows of the oracle) use the same conventions as the oracle's rows: r3
 * holds the SI block base, r6 the trace base, and a read stores its value at the next trace word. */
struct prog { uint32_t w[420]; size_t n; unsigned slots; };

static void p_emit(struct prog *p, uint32_t word) { p->w[p->n++] = word; }
static void p_prologue(struct prog *p) {
    p_emit(p, LIS(3, SI_BASE >> 16)); p_emit(p, ORI(3, 3, SI_BASE & 0xffffu));
    p_emit(p, LIS(6, TRACE_BASE >> 16)); p_emit(p, ORI(6, 6, TRACE_BASE & 0xffffu));
}
static void p_write(struct prog *p, uint32_t offset, uint32_t value) {
    p_emit(p, LIS(4, value >> 16)); p_emit(p, ORI(4, 4, value & 0xffffu)); p_emit(p, STW(4, 3, offset));
}
static void p_read(struct prog *p, uint32_t offset) {
    p_emit(p, LWZ(5, 3, offset)); p_emit(p, STW(5, 6, 4u * p->slots)); ++p->slots;
}

/* Run n retired instructions that must all retire. */
static int run_n(gc_machine *m, uint32_t n) {
    gc_progress p;
    CHECK(gc_advance(m, n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);
    return 0;
}

static int read_trace(gc_machine *m, unsigned slots, uint32_t *out) {
    uint8_t raw[4 * 64];
    CHECK(slots <= 64u && gc_read_memory(m, TRACE_BASE, raw, 4u * slots) == GC_OK);
    for (unsigned i = 0; i < slots; ++i) out[i] = get(raw + 4u * i);
    return 0;
}

#define VECTOR_WORDS 272u
struct vector {
    const char *name;
    uint32_t words[VECTOR_WORDS];
    unsigned count, seg[4];
    const uint32_t *expect;
    size_t expect_count;
};

/* id_clean: index of each traced read */
static const uint32_t expect_id_clean[] = {
    UINT32_C(0x09000000) /* ref:id_clean_buf0 */,
};
#define X_ID_CLEAN_BUF0 0

/* tstart_sync: index of each traced read */
static const uint32_t expect_tstart_sync[] = {
    UINT32_C(0x80010300) /* ref:tstart_sync_id_csr */,
    UINT32_C(0x09000000) /* ref:tstart_sync_id_buf0 */,
    UINT32_C(0x00010300) /* ref:tstart_sync_after_w1c */,
    UINT32_C(0xA0010302) /* ref:tstart_sync_noresp_csr */,
    UINT32_C(0x80010300) /* ref:tstart_sync_again_csr */,
    UINT32_C(0xE8010300) /* ref:tstart_sync_masks_stored */,
    UINT32_C(0x09000000) /* ref:tstart_sync_wide_buf0 */,
    UINT32_C(0x00000000) /* ref:tstart_sync_wide_buf1 */,
    UINT32_C(0x00000000) /* ref:tstart_sync_wide_buf31 */,
};
#define X_TSTART_SYNC_ID_CSR 0
#define X_TSTART_SYNC_ID_BUF0 1
#define X_TSTART_SYNC_AFTER_W1C 2
#define X_TSTART_SYNC_NORESP_CSR 3
#define X_TSTART_SYNC_AGAIN_CSR 4
#define X_TSTART_SYNC_MASKS_STORED 5
#define X_TSTART_SYNC_WIDE_BUF0 6
#define X_TSTART_SYNC_WIDE_BUF1 7
#define X_TSTART_SYNC_WIDE_BUF31 8

static const struct vector vectors[] = {
    /* pre: pad,0,store; segments: 9 */
    { "id_clean", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C808001, 0x60840301, 0x90830034, 0x80A30080, 0x90A60000, 0x48000000 },
      10 /* ref:id_clean_words */, { 9 /* ref:id_clean_seg0_words */ },
      expect_id_clean, COUNT(expect_id_clean) },
    /* pre: pad,0,store; segments: 58 */
    { "tstart_sync", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C800000, 0x60840000, 0x90830080, 0x3C808001, 0x60840301, 0x90830034, 0x80A30034, 0x90A60000, 0x80A30080, 0x90A60004, 0x3C808001, 0x60840300, 0x90830034, 0x80A30034, 0x90A60008, 0x3C800000, 0x60840000, 0x90830080, 0x3C808001, 0x60840303, 0x90830034, 0x80A30034, 0x90A6000C, 0x3C800000, 0x60840000, 0x90830080, 0x3C808001, 0x60840301, 0x90830034, 0x80A30034, 0x90A60010, 0x3C80C801, 0x60840301, 0x90830034, 0x80A30034, 0x90A60014, 0x3C80A5A5, 0x6084A5A5, 0x908300FC, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C800000, 0x60840000, 0x90830080, 0x3C808000, 0x60840001, 0x90830034, 0x80A30080, 0x90A60018, 0x80A30084, 0x90A6001C, 0x80A300FC, 0x90A60020, 0x48000000 },
      59 /* ref:tstart_sync_words */, { 58 /* ref:tstart_sync_seg0_words */ },
      expect_tstart_sync, COUNT(expect_tstart_sync) },
};


static const struct vector *find_vector(const char *name) {
    for (size_t i = 0; i < COUNT(vectors); ++i)
        if (strcmp(vectors[i].name, name) == 0) return &vectors[i];
    return NULL;
}

/* The host side of a vector segment (the oracle lists these as the row's pre operations). */
static int host_ops(const char *name, unsigned segment, gc_machine *m) {
    if (strcmp(name, "lock_rdst") == 0) {
        if (segment == 0) { RUN(set_pad(m, 0, &stores[0])); RUN(set_pad(m, 1, &stores[1])); }
        else if (segment == 1) { CHECK(gc_test_si_poll(m, 0) == 1 && gc_test_si_poll(m, 1) == 1); }
        else if (segment == 2) { RUN(set_pad(m, 0, &store_new)); CHECK(gc_test_si_poll(m, 0) == 1); }
        else CHECK(gc_test_si_poll(m, 0) == 1);
    } else if (segment == 0) {
        const unsigned ports = (strcmp(name, "id_clean") == 0 || strcmp(name, "tstart_sync") == 0) ? 1u
                             : strcmp(name, "disconnected") == 0 ? 2u : 4u;
        for (unsigned p = 0; p < ports; ++p) RUN(set_pad(m, p, &stores[p]));
    }
    return 0;
}

/* One oracle row on a fresh homebrew-si-1 machine: run each segment's retired instructions after its host
 * operations, then compare the whole guest trace with the tagged expectations. The machine is returned
 * for further checks when out is not NULL. */
static int run_vector(const char *name, gc_machine **out) {
    const struct vector *v = find_vector(name);
    gc_machine *m = NULL; uint32_t trace[64];
    CHECK(v != NULL && v->count <= VECTOR_WORDS && v->expect_count <= 64u);
    CHECK(build(v->words, v->count, &m));
    for (unsigned seg = 0; seg < 4 && v->seg[seg]; ++seg) {
        RUN(host_ops(name, seg, m));
        RUN(run_n(m, v->seg[seg]));
    }
    RUN(read_trace(m, (unsigned)v->expect_count, trace));
    for (size_t i = 0; i < v->expect_count; ++i) CHECK(trace[i] == v->expect[i]);
    if (out) *out = m; else gc_destroy(m);
    return 0;
}

/* si_tstart_sync: a TSTART store completes the transfer inside the store. TCINT reads 1 right after it
 * (also when the same store wrote TCINT 1 to clear the previous completion), TSTART never reads set,
 * COMERR is clear after a response and set after no-response, a TCINT store without TSTART clears TCINT,
 * the mask bits survive, a 128-byte transfer ends at SIBUF, and the state hash moves at the store. */
static int si_tstart_sync(void) {
    RUN(run_vector("id_clean", NULL));
    RUN(run_vector("tstart_sync", NULL));
    const uint32_t *t = expect_tstart_sync;
    CHECK((t[X_TSTART_SYNC_ID_CSR] & CSR_TCINT) != 0);
    CHECK((t[X_TSTART_SYNC_ID_CSR] & CSR_TSTART) == 0 && (t[X_TSTART_SYNC_ID_CSR] & CSR_COMERR) == 0);
    CHECK(t[X_TSTART_SYNC_ID_BUF0] == ID_WORD_PORT0 && expect_id_clean[X_ID_CLEAN_BUF0] == ID_WORD_PORT0);
    CHECK(t[X_TSTART_SYNC_AFTER_W1C] == (t[X_TSTART_SYNC_ID_CSR] & ~CSR_TCINT));
    CHECK((t[X_TSTART_SYNC_NORESP_CSR] & CSR_TCINT) != 0 && (t[X_TSTART_SYNC_NORESP_CSR] & CSR_COMERR) != 0);
    CHECK((t[X_TSTART_SYNC_NORESP_CSR] & CSR_TSTART) == 0);
    CHECK((t[X_TSTART_SYNC_AGAIN_CSR] & CSR_TCINT) != 0 && (t[X_TSTART_SYNC_AGAIN_CSR] & CSR_COMERR) == 0);
    CHECK(t[X_TSTART_SYNC_WIDE_BUF1] == t[X_TSTART_SYNC_WIDE_BUF31]);

    /* The hash is quiet through the staging stores and moves at the TSTART store. */
    static struct prog p;
    memset(&p, 0, sizeof(p));
    p_prologue(&p);
    p_write(&p, OFF_SIBUF(0), 0);
    p_write(&p, OFF_SICOMCSR, csr_word(0, 1, 3, 1, 1, 0, 0));
    p_read(&p, OFF_SICOMCSR); /* reloaded straight after the store */
    p_read(&p, OFF_SIBUF(0));
    gc_machine *m = NULL; uint64_t h0, h1, h2;
    CHECK(build(p.w, p.n, &m));
    RUN(set_pad(m, 0, &stores[0]));
    RUN(run_n(m, 4));
    h0 = gc_test_si_state_hash(m);
    RUN(run_n(m, 3));
    h1 = gc_test_si_state_hash(m);
    RUN(run_n(m, 3));
    h2 = gc_test_si_state_hash(m);
    CHECK(h0 != 0 && h1 == h0 && h2 != h1);
    uint32_t trace[2];
    RUN(run_n(m, 4));
    RUN(read_trace(m, 2, trace));
    CHECK((trace[0] & CSR_TCINT) != 0 && (trace[0] & CSR_TSTART) == 0 && (trace[0] & CSR_COMERR) == 0);
    CHECK(trace[1] == ID_WORD_PORT0);
    gc_destroy(m);
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"si_tstart_sync", si_tstart_sync},
    };
    if (argc != 1) return 2;
    (void)argv;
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
