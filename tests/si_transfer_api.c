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

static int build_profile(const uint32_t *words, size_t count, gc_profile_id profile, gc_machine **out) {
    if (!count || count > MAX_IMAGE_WORDS) return 0;
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, image_bytes, dol_image(words, count, image_bytes), out) == GC_OK;
}
static int build(const uint32_t *words, size_t count, gc_machine **out) {
    return build_profile(words, count, GC_PROFILE_HOMEBREW_SI, out);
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

/* cmd_id: index of each traced read */
static const uint32_t expect_cmd_id[] = {
    UINT32_C(0x80010300) /* ref:cmd_id_p0_csr */,
    UINT32_C(0x090000A5) /* ref:cmd_id_p0_buf0 */,
    UINT32_C(0x80010302) /* ref:cmd_id_p1_csr */,
    UINT32_C(0x090000A5) /* ref:cmd_id_p1_buf0 */,
    UINT32_C(0x80010304) /* ref:cmd_id_p2_csr */,
    UINT32_C(0x090000A5) /* ref:cmd_id_p2_buf0 */,
    UINT32_C(0x80010306) /* ref:cmd_id_p3_csr */,
    UINT32_C(0x090000A5) /* ref:cmd_id_p3_buf0 */,
    UINT32_C(0x00000000) /* ref:cmd_id_sisr_end */,
};
#define X_CMD_ID_P0_CSR 0
#define X_CMD_ID_P0_BUF0 1
#define X_CMD_ID_P1_CSR 2
#define X_CMD_ID_P1_BUF0 3
#define X_CMD_ID_P2_CSR 4
#define X_CMD_ID_P2_BUF0 5
#define X_CMD_ID_P3_CSR 6
#define X_CMD_ID_P3_BUF0 7
#define X_CMD_ID_SISR_END 8

/* cmd_alias: index of each traced read */
static const uint32_t expect_cmd_alias[] = {
    UINT32_C(0x80010300) /* ref:cmd_alias_p0_csr */,
    UINT32_C(0x090000A5) /* ref:cmd_alias_p0_buf0 */,
    UINT32_C(0x80010302) /* ref:cmd_alias_p1_csr */,
    UINT32_C(0x090000A5) /* ref:cmd_alias_p1_buf0 */,
    UINT32_C(0x80010304) /* ref:cmd_alias_p2_csr */,
    UINT32_C(0x090000A5) /* ref:cmd_alias_p2_buf0 */,
    UINT32_C(0x80010306) /* ref:cmd_alias_p3_csr */,
    UINT32_C(0x090000A5) /* ref:cmd_alias_p3_buf0 */,
};
#define X_CMD_ALIAS_P0_CSR 0
#define X_CMD_ALIAS_P0_BUF0 1
#define X_CMD_ALIAS_P1_CSR 2
#define X_CMD_ALIAS_P1_BUF0 3
#define X_CMD_ALIAS_P2_CSR 4
#define X_CMD_ALIAS_P2_BUF0 5
#define X_CMD_ALIAS_P3_CSR 6
#define X_CMD_ALIAS_P3_BUF0 7

/* cmd_poll: index of each traced read */
static const uint32_t expect_cmd_poll[] = {
    UINT32_C(0x80030800) /* ref:cmd_poll_p0_csr */,
    UINT32_C(0x01811020) /* ref:cmd_poll_p0_buf0 */,
    UINT32_C(0x30405060) /* ref:cmd_poll_p0_buf1 */,
    UINT32_C(0x80030802) /* ref:cmd_poll_p1_csr */,
    UINT32_C(0x1FFFFF00) /* ref:cmd_poll_p1_buf0 */,
    UINT32_C(0x7F81FF00) /* ref:cmd_poll_p1_buf1 */,
    UINT32_C(0x80030804) /* ref:cmd_poll_p2_csr */,
    UINT32_C(0x00C08080) /* ref:cmd_poll_p2_buf0 */,
    UINT32_C(0x808001FE) /* ref:cmd_poll_p2_buf1 */,
    UINT32_C(0x80030806) /* ref:cmd_poll_p3_csr */,
    UINT32_C(0x0AA801FE) /* ref:cmd_poll_p3_buf0 */,
    UINT32_C(0x02FD03FC) /* ref:cmd_poll_p3_buf1 */,
};
#define X_CMD_POLL_P0_CSR 0
#define X_CMD_POLL_P0_BUF0 1
#define X_CMD_POLL_P0_BUF1 2
#define X_CMD_POLL_P1_CSR 3
#define X_CMD_POLL_P1_BUF0 4
#define X_CMD_POLL_P1_BUF1 5
#define X_CMD_POLL_P2_CSR 6
#define X_CMD_POLL_P2_BUF0 7
#define X_CMD_POLL_P2_BUF1 8
#define X_CMD_POLL_P3_CSR 9
#define X_CMD_POLL_P3_BUF0 10
#define X_CMD_POLL_P3_BUF1 11

/* cmd_origin: index of each traced read */
static const uint32_t expect_cmd_origin[] = {
    UINT32_C(0x80010A00) /* ref:cmd_origin_p0_csr */,
    UINT32_C(0x00808080) /* ref:cmd_origin_p0_buf0 */,
    UINT32_C(0x80800000) /* ref:cmd_origin_p0_buf1 */,
    UINT32_C(0x0000A5A5) /* ref:cmd_origin_p0_buf2 */,
    UINT32_C(0x80010A02) /* ref:cmd_origin_p1_csr */,
    UINT32_C(0x00808080) /* ref:cmd_origin_p1_buf0 */,
    UINT32_C(0x80800000) /* ref:cmd_origin_p1_buf1 */,
    UINT32_C(0x0000A5A5) /* ref:cmd_origin_p1_buf2 */,
    UINT32_C(0x80010A04) /* ref:cmd_origin_p2_csr */,
    UINT32_C(0x00808080) /* ref:cmd_origin_p2_buf0 */,
    UINT32_C(0x80800000) /* ref:cmd_origin_p2_buf1 */,
    UINT32_C(0x0000A5A5) /* ref:cmd_origin_p2_buf2 */,
    UINT32_C(0x80010A06) /* ref:cmd_origin_p3_csr */,
    UINT32_C(0x00808080) /* ref:cmd_origin_p3_buf0 */,
    UINT32_C(0x80800000) /* ref:cmd_origin_p3_buf1 */,
    UINT32_C(0x0000A5A5) /* ref:cmd_origin_p3_buf2 */,
};
#define X_CMD_ORIGIN_P0_CSR 0
#define X_CMD_ORIGIN_P0_BUF0 1
#define X_CMD_ORIGIN_P0_BUF1 2
#define X_CMD_ORIGIN_P0_BUF2 3
#define X_CMD_ORIGIN_P1_CSR 4
#define X_CMD_ORIGIN_P1_BUF0 5
#define X_CMD_ORIGIN_P1_BUF1 6
#define X_CMD_ORIGIN_P1_BUF2 7
#define X_CMD_ORIGIN_P2_CSR 8
#define X_CMD_ORIGIN_P2_BUF0 9
#define X_CMD_ORIGIN_P2_BUF1 10
#define X_CMD_ORIGIN_P2_BUF2 11
#define X_CMD_ORIGIN_P3_CSR 12
#define X_CMD_ORIGIN_P3_BUF0 13
#define X_CMD_ORIGIN_P3_BUF1 14
#define X_CMD_ORIGIN_P3_BUF2 15

/* zero_fill: index of each traced read */
static const uint32_t expect_zero_fill[] = {
    UINT32_C(0x09000000) /* ref:zero_fill_wide_buf0 */,
    UINT32_C(0x00000000) /* ref:zero_fill_wide_buf1 */,
    UINT32_C(0xA5A5A5A5) /* ref:zero_fill_wide_buf2 */,
    UINT32_C(0x00808080) /* ref:zero_fill_trunc_buf0 */,
    UINT32_C(0xA5A5A5A5) /* ref:zero_fill_trunc_buf1 */,
    UINT32_C(0x80070306) /* ref:zero_fill_outlong_csr */,
    UINT32_C(0x090000A5) /* ref:zero_fill_outlong_buf0 */,
};
#define X_ZERO_FILL_WIDE_BUF0 0
#define X_ZERO_FILL_WIDE_BUF1 1
#define X_ZERO_FILL_WIDE_BUF2 2
#define X_ZERO_FILL_TRUNC_BUF0 3
#define X_ZERO_FILL_TRUNC_BUF1 4
#define X_ZERO_FILL_OUTLONG_CSR 5
#define X_ZERO_FILL_OUTLONG_BUF0 6

/* refusals: index of each traced read */
static const uint32_t expect_refusals[] = {
    UINT32_C(0xA0010300) /* ref:refusals_unk7e_csr */,
    UINT32_C(0x01000000) /* ref:refusals_unk7e_sisr */,
    UINT32_C(0x7E0000A5) /* ref:refusals_unk7e_buf0 */,
    UINT32_C(0x00000000) /* ref:refusals_unk7e_clr */,
    UINT32_C(0xA0030A02) /* ref:refusals_c42_csr */,
    UINT32_C(0x00010000) /* ref:refusals_c42_sisr */,
    UINT32_C(0x420300A5) /* ref:refusals_c42_buf0 */,
    UINT32_C(0x00000000) /* ref:refusals_c42_clr */,
    UINT32_C(0xA0030804) /* ref:refusals_mode0_csr */,
    UINT32_C(0x00000100) /* ref:refusals_mode0_sisr */,
    UINT32_C(0x400000A5) /* ref:refusals_mode0_buf0 */,
    UINT32_C(0x00000000) /* ref:refusals_mode0_clr */,
    UINT32_C(0xA0030806) /* ref:refusals_mode1_csr */,
    UINT32_C(0x00000001) /* ref:refusals_mode1_sisr */,
    UINT32_C(0x400100A5) /* ref:refusals_mode1_buf0 */,
    UINT32_C(0x00000000) /* ref:refusals_mode1_clr */,
    UINT32_C(0xA0030800) /* ref:refusals_mode2_csr */,
    UINT32_C(0x01000000) /* ref:refusals_mode2_sisr */,
    UINT32_C(0x400200A5) /* ref:refusals_mode2_buf0 */,
    UINT32_C(0x00000000) /* ref:refusals_mode2_clr */,
    UINT32_C(0xA0030802) /* ref:refusals_mode4_csr */,
    UINT32_C(0x00010000) /* ref:refusals_mode4_sisr */,
    UINT32_C(0x400400A5) /* ref:refusals_mode4_buf0 */,
    UINT32_C(0x00000000) /* ref:refusals_mode4_clr */,
    UINT32_C(0xA0030804) /* ref:refusals_mode7_csr */,
    UINT32_C(0x00000100) /* ref:refusals_mode7_sisr */,
    UINT32_C(0x400700A5) /* ref:refusals_mode7_buf0 */,
    UINT32_C(0x00000000) /* ref:refusals_mode7_clr */,
    UINT32_C(0xA0030806) /* ref:refusals_mode8_csr */,
    UINT32_C(0x00000001) /* ref:refusals_mode8_sisr */,
    UINT32_C(0x400800A5) /* ref:refusals_mode8_buf0 */,
    UINT32_C(0x00000000) /* ref:refusals_mode8_clr */,
    UINT32_C(0xA0030800) /* ref:refusals_modeff_csr */,
    UINT32_C(0x01000000) /* ref:refusals_modeff_sisr */,
    UINT32_C(0x40FF00A5) /* ref:refusals_modeff_buf0 */,
    UINT32_C(0x00000000) /* ref:refusals_modeff_clr */,
    UINT32_C(0xA0020802) /* ref:refusals_short_csr */,
    UINT32_C(0x00010000) /* ref:refusals_short_sisr */,
    UINT32_C(0x400300A5) /* ref:refusals_short_buf0 */,
    UINT32_C(0x00000000) /* ref:refusals_short_clr */,
};
#define X_REFUSALS_UNK7E_CSR 0
#define X_REFUSALS_UNK7E_SISR 1
#define X_REFUSALS_UNK7E_BUF0 2
#define X_REFUSALS_UNK7E_CLR 3
#define X_REFUSALS_C42_CSR 4
#define X_REFUSALS_C42_SISR 5
#define X_REFUSALS_C42_BUF0 6
#define X_REFUSALS_C42_CLR 7
#define X_REFUSALS_MODE0_CSR 8
#define X_REFUSALS_MODE0_SISR 9
#define X_REFUSALS_MODE0_BUF0 10
#define X_REFUSALS_MODE0_CLR 11
#define X_REFUSALS_MODE1_CSR 12
#define X_REFUSALS_MODE1_SISR 13
#define X_REFUSALS_MODE1_BUF0 14
#define X_REFUSALS_MODE1_CLR 15
#define X_REFUSALS_MODE2_CSR 16
#define X_REFUSALS_MODE2_SISR 17
#define X_REFUSALS_MODE2_BUF0 18
#define X_REFUSALS_MODE2_CLR 19
#define X_REFUSALS_MODE4_CSR 20
#define X_REFUSALS_MODE4_SISR 21
#define X_REFUSALS_MODE4_BUF0 22
#define X_REFUSALS_MODE4_CLR 23
#define X_REFUSALS_MODE7_CSR 24
#define X_REFUSALS_MODE7_SISR 25
#define X_REFUSALS_MODE7_BUF0 26
#define X_REFUSALS_MODE7_CLR 27
#define X_REFUSALS_MODE8_CSR 28
#define X_REFUSALS_MODE8_SISR 29
#define X_REFUSALS_MODE8_BUF0 30
#define X_REFUSALS_MODE8_CLR 31
#define X_REFUSALS_MODEFF_CSR 32
#define X_REFUSALS_MODEFF_SISR 33
#define X_REFUSALS_MODEFF_BUF0 34
#define X_REFUSALS_MODEFF_CLR 35
#define X_REFUSALS_SHORT_CSR 36
#define X_REFUSALS_SHORT_SISR 37
#define X_REFUSALS_SHORT_BUF0 38
#define X_REFUSALS_SHORT_CLR 39

/* disconnected: index of each traced read */
static const uint32_t expect_disconnected[] = {
    UINT32_C(0xA0010304) /* ref:disconnected_p2_csr */,
    UINT32_C(0x00000800) /* ref:disconnected_p2_sisr */,
    UINT32_C(0x000000A5) /* ref:disconnected_p2_buf0 */,
    UINT32_C(0xC0000000) /* ref:disconnected_p2_inh */,
    UINT32_C(0x00000000) /* ref:disconnected_p2_inl */,
    UINT32_C(0x00000000) /* ref:disconnected_p2_sisr_clr */,
    UINT32_C(0x80000000) /* ref:disconnected_p2_inh_clr */,
    UINT32_C(0x00000000) /* ref:disconnected_p2_inl_clr */,
    UINT32_C(0xA0010306) /* ref:disconnected_p3_csr */,
    UINT32_C(0x00000008) /* ref:disconnected_p3_sisr */,
    UINT32_C(0x000000A5) /* ref:disconnected_p3_buf0 */,
    UINT32_C(0xC0000000) /* ref:disconnected_p3_inh */,
    UINT32_C(0x00000000) /* ref:disconnected_p3_inl */,
    UINT32_C(0x00000000) /* ref:disconnected_p3_sisr_clr */,
    UINT32_C(0x80000000) /* ref:disconnected_p3_inh_clr */,
    UINT32_C(0x00000000) /* ref:disconnected_p3_inl_clr */,
};
#define X_DISCONNECTED_P2_CSR 0
#define X_DISCONNECTED_P2_SISR 1
#define X_DISCONNECTED_P2_BUF0 2
#define X_DISCONNECTED_P2_INH 3
#define X_DISCONNECTED_P2_INL 4
#define X_DISCONNECTED_P2_SISR_CLR 5
#define X_DISCONNECTED_P2_INH_CLR 6
#define X_DISCONNECTED_P2_INL_CLR 7
#define X_DISCONNECTED_P3_CSR 8
#define X_DISCONNECTED_P3_SISR 9
#define X_DISCONNECTED_P3_BUF0 10
#define X_DISCONNECTED_P3_INH 11
#define X_DISCONNECTED_P3_INL 12
#define X_DISCONNECTED_P3_SISR_CLR 13
#define X_DISCONNECTED_P3_INH_CLR 14
#define X_DISCONNECTED_P3_INL_CLR 15

/* lock_rdst: index of each traced read */
static const uint32_t expect_lock_rdst[] = {
    UINT32_C(0x00000000) /* ref:lock_rdst_quiet */,
    UINT32_C(0x20200000) /* ref:lock_rdst_both_rdst */,
    UINT32_C(0x10000000) /* ref:lock_rdst_rdstint_both */,
    UINT32_C(0x01811020) /* ref:lock_rdst_p0_inh */,
    UINT32_C(0x00200000) /* ref:lock_rdst_p1_rdst_only */,
    UINT32_C(0x10000000) /* ref:lock_rdst_rdstint_p1 */,
    UINT32_C(0x7F81FF00) /* ref:lock_rdst_p1_inl_clears */,
    UINT32_C(0x00000000) /* ref:lock_rdst_rdstint_none */,
    UINT32_C(0x00000000) /* ref:lock_rdst_skipped_poll_no_rdst */,
    UINT32_C(0x30405060) /* ref:lock_rdst_p0_inl_old */,
    UINT32_C(0x01811020) /* ref:lock_rdst_p0_inh_again */,
    UINT32_C(0x30405060) /* ref:lock_rdst_p0_inl_unlock */,
    UINT32_C(0x20000000) /* ref:lock_rdst_redelivered */,
    UINT32_C(0x1080AABB) /* ref:lock_rdst_p0_inh_new */,
    UINT32_C(0xCCDDEE11) /* ref:lock_rdst_p0_inl_new */,
};
#define X_LOCK_RDST_QUIET 0
#define X_LOCK_RDST_BOTH_RDST 1
#define X_LOCK_RDST_RDSTINT_BOTH 2
#define X_LOCK_RDST_P0_INH 3
#define X_LOCK_RDST_P1_RDST_ONLY 4
#define X_LOCK_RDST_RDSTINT_P1 5
#define X_LOCK_RDST_P1_INL_CLEARS 6
#define X_LOCK_RDST_RDSTINT_NONE 7
#define X_LOCK_RDST_SKIPPED_POLL_NO_RDST 8
#define X_LOCK_RDST_P0_INL_OLD 9
#define X_LOCK_RDST_P0_INH_AGAIN 10
#define X_LOCK_RDST_P0_INL_UNLOCK 11
#define X_LOCK_RDST_REDELIVERED 12
#define X_LOCK_RDST_P0_INH_NEW 13
#define X_LOCK_RDST_P0_INL_NEW 14

static const struct vector vectors[] = {
    /* pre: pad,0,store; segments: 9 */
    { "id_clean", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C808001, 0x60840301, 0x90830034, 0x80A30080, 0x90A60000, 0x48000000 },
      10 /* ref:id_clean_words */, { 9 /* ref:id_clean_seg0_words */ },
      expect_id_clean, COUNT(expect_id_clean) },
    /* pre: pad,0,store; segments: 58 */
    { "tstart_sync", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C800000, 0x60840000, 0x90830080, 0x3C808001, 0x60840301, 0x90830034, 0x80A30034, 0x90A60000, 0x80A30080, 0x90A60004, 0x3C808001, 0x60840300, 0x90830034, 0x80A30034, 0x90A60008, 0x3C800000, 0x60840000, 0x90830080, 0x3C808001, 0x60840303, 0x90830034, 0x80A30034, 0x90A6000C, 0x3C800000, 0x60840000, 0x90830080, 0x3C808001, 0x60840301, 0x90830034, 0x80A30034, 0x90A60010, 0x3C80C801, 0x60840301, 0x90830034, 0x80A30034, 0x90A60014, 0x3C80A5A5, 0x6084A5A5, 0x908300FC, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C800000, 0x60840000, 0x90830080, 0x3C808000, 0x60840001, 0x90830034, 0x80A30080, 0x90A60018, 0x80A30084, 0x90A6001C, 0x80A300FC, 0x90A60020, 0x48000000 },
      59 /* ref:tstart_sync_words */, { 58 /* ref:tstart_sync_seg0_words */ },
      expect_tstart_sync, COUNT(expect_tstart_sync) },
    /* pre: pad,0,store; pad,1,store; pad,2,store; pad,3,store; segments: 82 */
    { "cmd_id", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C800000, 0x608400A5, 0x90830080, 0x3C808001, 0x60840301, 0x90830034, 0x80A30034, 0x90A60000, 0x80A30080, 0x90A60004, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C800000, 0x608400A5, 0x90830080, 0x3C808001, 0x60840303, 0x90830034, 0x80A30034, 0x90A60008, 0x80A30080, 0x90A6000C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C800000, 0x608400A5, 0x90830080, 0x3C808001, 0x60840305, 0x90830034, 0x80A30034, 0x90A60010, 0x80A30080, 0x90A60014, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C800000, 0x608400A5, 0x90830080, 0x3C808001, 0x60840307, 0x90830034, 0x80A30034, 0x90A60018, 0x80A30080, 0x90A6001C, 0x80A30038, 0x90A60020, 0x48000000 },
      83 /* ref:cmd_id_words */, { 82 /* ref:cmd_id_seg0_words */ },
      expect_cmd_id, COUNT(expect_cmd_id) },
    /* pre: pad,0,store; pad,1,store; pad,2,store; pad,3,store; segments: 80 */
    { "cmd_alias", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C80FF00, 0x608400A5, 0x90830080, 0x3C808001, 0x60840301, 0x90830034, 0x80A30034, 0x90A60000, 0x80A30080, 0x90A60004, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C80FF00, 0x608400A5, 0x90830080, 0x3C808001, 0x60840303, 0x90830034, 0x80A30034, 0x90A60008, 0x80A30080, 0x90A6000C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C80FF00, 0x608400A5, 0x90830080, 0x3C808001, 0x60840305, 0x90830034, 0x80A30034, 0x90A60010, 0x80A30080, 0x90A60014, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C80FF00, 0x608400A5, 0x90830080, 0x3C808001, 0x60840307, 0x90830034, 0x80A30034, 0x90A60018, 0x80A30080, 0x90A6001C, 0x48000000 },
      81 /* ref:cmd_alias_words */, { 80 /* ref:cmd_alias_seg0_words */ },
      expect_cmd_alias, COUNT(expect_cmd_alias) },
    /* pre: pad,0,store; pad,1,store; pad,2,store; pad,3,store; segments: 88 */
    { "cmd_poll", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804003, 0x608400A5, 0x90830080, 0x3C808003, 0x60840801, 0x90830034, 0x80A30034, 0x90A60000, 0x80A30080, 0x90A60004, 0x80A30084, 0x90A60008, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804003, 0x608401A5, 0x90830080, 0x3C808003, 0x60840803, 0x90830034, 0x80A30034, 0x90A6000C, 0x80A30080, 0x90A60010, 0x80A30084, 0x90A60014, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804003, 0x608402A5, 0x90830080, 0x3C808003, 0x60840805, 0x90830034, 0x80A30034, 0x90A60018, 0x80A30080, 0x90A6001C, 0x80A30084, 0x90A60020, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804003, 0x608403A5, 0x90830080, 0x3C808003, 0x60840807, 0x90830034, 0x80A30034, 0x90A60024, 0x80A30080, 0x90A60028, 0x80A30084, 0x90A6002C, 0x48000000 },
      89 /* ref:cmd_poll_words */, { 88 /* ref:cmd_poll_seg0_words */ },
      expect_cmd_poll, COUNT(expect_cmd_poll) },
    /* pre: pad,0,store; pad,1,store; pad,2,store; pad,3,store; segments: 96 */
    { "cmd_origin", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804100, 0x608400A5, 0x90830080, 0x3C808001, 0x60840A01, 0x90830034, 0x80A30034, 0x90A60000, 0x80A30080, 0x90A60004, 0x80A30084, 0x90A60008, 0x80A30088, 0x90A6000C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804100, 0x608400A5, 0x90830080, 0x3C808001, 0x60840A03, 0x90830034, 0x80A30034, 0x90A60010, 0x80A30080, 0x90A60014, 0x80A30084, 0x90A60018, 0x80A30088, 0x90A6001C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804100, 0x608400A5, 0x90830080, 0x3C808001, 0x60840A05, 0x90830034, 0x80A30034, 0x90A60020, 0x80A30080, 0x90A60024, 0x80A30084, 0x90A60028, 0x80A30088, 0x90A6002C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804100, 0x608400A5, 0x90830080, 0x3C808001, 0x60840A07, 0x90830034, 0x80A30034, 0x90A60030, 0x80A30080, 0x90A60034, 0x80A30084, 0x90A60038, 0x80A30088, 0x90A6003C, 0x48000000 },
      97 /* ref:cmd_origin_words */, { 96 /* ref:cmd_origin_seg0_words */ },
      expect_cmd_origin, COUNT(expect_cmd_origin) },
    /* pre: pad,0,store; pad,1,store; pad,2,store; pad,3,store; segments: 63 */
    { "zero_fill", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C800000, 0x608400A5, 0x90830080, 0x3C808001, 0x60840803, 0x90830034, 0x80A30080, 0x90A60000, 0x80A30084, 0x90A60004, 0x80A30088, 0x90A60008, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804100, 0x608400A5, 0x90830080, 0x3C808001, 0x60840405, 0x90830034, 0x80A30080, 0x90A6000C, 0x80A30084, 0x90A60010, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C800000, 0x608400A5, 0x90830080, 0x3C808007, 0x60840307, 0x90830034, 0x80A30034, 0x90A60014, 0x80A30080, 0x90A60018, 0x48000000 },
      64 /* ref:zero_fill_words */, { 63 /* ref:zero_fill_seg0_words */ },
      expect_zero_fill, COUNT(expect_zero_fill) },
    /* pre: pad,0,store; pad,1,store; pad,2,store; pad,3,store; segments: 264 */
    { "refusals", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C807E00, 0x608400A5, 0x90830080, 0x3C808001, 0x60840301, 0x90830034, 0x80A30034, 0x90A60000, 0x80A30038, 0x90A60004, 0x80A30080, 0x90A60008, 0x3C800100, 0x60840000, 0x90830038, 0x80A30038, 0x90A6000C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804203, 0x608400A5, 0x90830080, 0x3C808003, 0x60840A03, 0x90830034, 0x80A30034, 0x90A60010, 0x80A30038, 0x90A60014, 0x80A30080, 0x90A60018, 0x3C800001, 0x60840000, 0x90830038, 0x80A30038, 0x90A6001C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804000, 0x608400A5, 0x90830080, 0x3C808003, 0x60840805, 0x90830034, 0x80A30034, 0x90A60020, 0x80A30038, 0x90A60024, 0x80A30080, 0x90A60028, 0x3C800000, 0x60840100, 0x90830038, 0x80A30038, 0x90A6002C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804001, 0x608400A5, 0x90830080, 0x3C808003, 0x60840807, 0x90830034, 0x80A30034, 0x90A60030, 0x80A30038, 0x90A60034, 0x80A30080, 0x90A60038, 0x3C800000, 0x60840001, 0x90830038, 0x80A30038, 0x90A6003C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804002, 0x608400A5, 0x90830080, 0x3C808003, 0x60840801, 0x90830034, 0x80A30034, 0x90A60040, 0x80A30038, 0x90A60044, 0x80A30080, 0x90A60048, 0x3C800100, 0x60840000, 0x90830038, 0x80A30038, 0x90A6004C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804004, 0x608400A5, 0x90830080, 0x3C808003, 0x60840803, 0x90830034, 0x80A30034, 0x90A60050, 0x80A30038, 0x90A60054, 0x80A30080, 0x90A60058, 0x3C800001, 0x60840000, 0x90830038, 0x80A30038, 0x90A6005C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804007, 0x608400A5, 0x90830080, 0x3C808003, 0x60840805, 0x90830034, 0x80A30034, 0x90A60060, 0x80A30038, 0x90A60064, 0x80A30080, 0x90A60068, 0x3C800000, 0x60840100, 0x90830038, 0x80A30038, 0x90A6006C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804008, 0x608400A5, 0x90830080, 0x3C808003, 0x60840807, 0x90830034, 0x80A30034, 0x90A60070, 0x80A30038, 0x90A60074, 0x80A30080, 0x90A60078, 0x3C800000, 0x60840001, 0x90830038, 0x80A30038, 0x90A6007C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C8040FF, 0x608400A5, 0x90830080, 0x3C808003, 0x60840801, 0x90830034, 0x80A30034, 0x90A60080, 0x80A30038, 0x90A60084, 0x80A30080, 0x90A60088, 0x3C800100, 0x60840000, 0x90830038, 0x80A30038, 0x90A6008C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C804003, 0x608400A5, 0x90830080, 0x3C808002, 0x60840803, 0x90830034, 0x80A30034, 0x90A60090, 0x80A30038, 0x90A60094, 0x80A30080, 0x90A60098, 0x3C800001, 0x60840000, 0x90830038, 0x80A30038, 0x90A6009C, 0x48000000 },
      265 /* ref:refusals_words */, { 264 /* ref:refusals_seg0_words */ },
      expect_refusals, COUNT(expect_refusals) },
    /* pre: pad,0,store; pad,1,store; segments: 72 */
    { "disconnected", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C800000, 0x608400A5, 0x90830080, 0x3C808001, 0x60840305, 0x90830034, 0x80A30034, 0x90A60000, 0x80A30038, 0x90A60004, 0x80A30080, 0x90A60008, 0x80A3001C, 0x90A6000C, 0x80A30020, 0x90A60010, 0x3C800000, 0x60840800, 0x90830038, 0x80A30038, 0x90A60014, 0x80A3001C, 0x90A60018, 0x80A30020, 0x90A6001C, 0x3C80A5A5, 0x6084A5A5, 0x90830084, 0x3C80A5A5, 0x6084A5A5, 0x90830088, 0x3C80A5A5, 0x6084A5A5, 0x9083008C, 0x3C800000, 0x608400A5, 0x90830080, 0x3C808001, 0x60840307, 0x90830034, 0x80A30034, 0x90A60020, 0x80A30038, 0x90A60024, 0x80A30080, 0x90A60028, 0x80A30028, 0x90A6002C, 0x80A3002C, 0x90A60030, 0x3C800000, 0x60840008, 0x90830038, 0x80A30038, 0x90A60034, 0x80A30028, 0x90A60038, 0x80A3002C, 0x90A6003C, 0x48000000 },
      73 /* ref:disconnected_words */, { 72 /* ref:disconnected_seg0_words */ },
      expect_disconnected, COUNT(expect_disconnected) },
    /* pre: pad,0,store; pad,1,store; poll,0; poll,1; pad,0,store; poll,0; poll,0; segments: 12,14,8,6 */
    { "lock_rdst", { 0x3C60CC00, 0x60636400, 0x3CC08000, 0x60C62000, 0x3C800040, 0x60840301, 0x90830000, 0x3C800040, 0x60840300, 0x9083000C, 0x80A30034, 0x90A60000, 0x80A30038, 0x90A60004, 0x80A30034, 0x90A60008, 0x80A30004, 0x90A6000C, 0x80A30038, 0x90A60010, 0x80A30034, 0x90A60014, 0x80A30014, 0x90A60018, 0x80A30034, 0x90A6001C, 0x80A30038, 0x90A60020, 0x80A30008, 0x90A60024, 0x80A30004, 0x90A60028, 0x80A30008, 0x90A6002C, 0x80A30038, 0x90A60030, 0x80A30004, 0x90A60034, 0x80A30008, 0x90A60038, 0x48000000 },
      41 /* ref:lock_rdst_words */, { 12 /* ref:lock_rdst_seg0_words */, 14 /* ref:lock_rdst_seg1_words */, 8 /* ref:lock_rdst_seg2_words */, 6 /* ref:lock_rdst_seg3_words */ },
      expect_lock_rdst, COUNT(expect_lock_rdst) },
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


/* The two words of a program run: build it, put the four host stores on the first `pads` ports. The
 * program ends in a branch to itself after `total` instructions. */
static int start_machine(struct prog *p, unsigned pads, gc_machine **m) {
    p_emit(p, B_SELF);
    CHECK(build(p->w, p->n, m));
    for (unsigned port = 0; port < pads; ++port) RUN(set_pad(*m, port, &stores[port]));
    return 0;
}

/* The state hash after a pad 0 command with the given motor byte, by the manual path or the poll path (the
 * poll path rewrites OUTBUF with the neutral word afterwards, so only the motor level can differ). */
static int motor_hash(int poll_path, uint8_t value, uint64_t *hash) {
    static struct prog p;
    memset(&p, 0, sizeof(p));
    p_prologue(&p);
    uint32_t first = 0;
    if (!poll_path) {
        p_write(&p, OFF_SIBUF(0), UINT32_C(0x40030000) | ((uint32_t)value << 8));
        p_write(&p, OFF_SICOMCSR, csr_word(0, 3, 8, 1, 1, 0, 0));
    } else {
        p_write(&p, OFF_OUTBUF(0), UINT32_C(0x00400300) | value);
        first = (uint32_t)p.n;
        p_write(&p, OFF_OUTBUF(0), UINT32_C(0x00400300));
    }
    const uint32_t total = (uint32_t)p.n;
    gc_machine *m = NULL;
    RUN(start_machine(&p, 1, &m));
    if (poll_path) {
        RUN(run_n(m, first));
        CHECK(gc_test_si_poll(m, 0) == 1);
        RUN(run_n(m, total - first));
    } else {
        RUN(run_n(m, total));
    }
    *hash = gc_test_si_state_hash(m);
    gc_destroy(m);
    return 0;
}

/* The motor byte of a 0x40 command is decoded into guest state (1 run, 2 stop-hard, every other value
 * stop): after otherwise identical transfers two motor bytes give equal hashes exactly when the decoded
 * levels are equal. The key is the motor byte, the tagged value its decoded level. */
static const struct { uint8_t value; unsigned level; } motor_cases[] = {
    {0, 0 /* ref:motor_decode_v0 */}, {1, 1 /* ref:motor_decode_v1 */}, {2, 2 /* ref:motor_decode_v2 */},
    {3, 0 /* ref:motor_decode_v3 */}, {4, 0 /* ref:motor_decode_v4 */}, {255, 0 /* ref:motor_decode_v255 */},
};

static int motor_decode(void) {
    for (int poll_path = 0; poll_path < 2; ++poll_path) {
        uint64_t h[COUNT(motor_cases)];
        for (size_t i = 0; i < COUNT(motor_cases); ++i) RUN(motor_hash(poll_path, motor_cases[i].value, &h[i]));
        for (size_t i = 0; i < COUNT(motor_cases); ++i)
            for (size_t j = i + 1; j < COUNT(motor_cases); ++j)
                CHECK((h[i] == h[j]) == (motor_cases[i].level == motor_cases[j].level));
    }
    return 0;
}

/* si_command_vectors: manual transfers of 0x00, its alias 0xFF, 0x40 mode 3 and 0x41 on four ports holding
 * four different host stores, every response byte and the zero-filled tail against tags, the poisoned
 * SIBUF showing no stale byte, the motor decode, and the rule that a manual response never touches INBUF. */
static int si_command_vectors(void) {
    static const char *const names[] = {"cmd_id", "cmd_alias", "cmd_poll", "cmd_origin", "zero_fill"};
    for (size_t i = 0; i < COUNT(names); ++i) RUN(run_vector(names[i], NULL));
    for (unsigned p = 0; p < 4; ++p) {
        const uint32_t id = expect_cmd_id[2 * p + 1];
        CHECK(id == expect_cmd_alias[2 * p + 1] && expect_cmd_id[2 * p] == expect_cmd_alias[2 * p]);
        CHECK((id & ~UINT32_C(0xFF)) == ID_WORD_PORT0 && (id & UINT32_C(0xFF)) == (POISON & UINT32_C(0xFF)));
        /* The four ports answer a poll command with four different pairs, the origin is the same everywhere. */
        for (unsigned q = p + 1; q < 4; ++q)
            CHECK(expect_cmd_poll[3 * p + 1] != expect_cmd_poll[3 * q + 1] || expect_cmd_poll[3 * p + 2] != expect_cmd_poll[3 * q + 2]);
        for (unsigned w = 1; w < 4; ++w) CHECK(expect_cmd_origin[4 * p + w] == expect_cmd_origin[w]);
    }
    CHECK(expect_zero_fill[X_ZERO_FILL_WIDE_BUF0] == ID_WORD_PORT0 && expect_zero_fill[X_ZERO_FILL_WIDE_BUF1] == 0);
    CHECK(expect_zero_fill[X_ZERO_FILL_WIDE_BUF2] == POISON && expect_zero_fill[X_ZERO_FILL_TRUNC_BUF1] == POISON);
    RUN(motor_decode());

    /* A manual 0x40 transfer on channel 1 fills SIBUF and leaves INBUF, the lock and every status bit alone. */
    static struct prog p;
    memset(&p, 0, sizeof(p));
    p_prologue(&p);
    p_write(&p, OFF_SIBUF(0), UINT32_C(0x40030000));
    p_write(&p, OFF_SICOMCSR, csr_word(1, 3, 8, 1, 1, 0, 0));
    p_read(&p, OFF_SIBUF(0)); p_read(&p, OFF_SIBUF(1));
    p_read(&p, OFF_INBUFH(1)); p_read(&p, OFF_INBUFL(1)); p_read(&p, OFF_SISR);
    const uint32_t total = (uint32_t)p.n;
    gc_machine *m = NULL; uint32_t trace[5];
    RUN(start_machine(&p, 4, &m));
    RUN(run_n(m, total));
    RUN(read_trace(m, 5, trace));
    CHECK(trace[0] == expect_cmd_poll[X_CMD_POLL_P1_BUF0] && trace[1] == expect_cmd_poll[X_CMD_POLL_P1_BUF1]);
    CHECK(trace[2] == 0 && trace[3] == 0 && trace[4] == 0);
    gc_destroy(m);
    return 0;
}

/* One program on a fresh machine with the four host stores: the stores of segment A, then the host poll of
 * `port` (when poll is nonzero), then the reads. Used by the refusal and disconnected cases. */
static int machine_after(struct prog *p, uint32_t first, int poll, unsigned port, gc_machine **m) {
    const uint32_t total = (uint32_t)p->n;
    RUN(start_machine(p, 4, m));
    RUN(run_n(*m, first));
    if (poll) CHECK(gc_test_si_poll(*m, port) == 1);
    RUN(run_n(*m, total - first));
    return 0;
}

/* The refusal marker: UNRUN for the channel, COMERR and TCINT on the manual path, with NOREP, ERRSTAT,
 * ERRLATCH, INBUF, RDST and SIBUF untouched. Both paths, every refusal of the oracle's catalogue. */
static int si_refusals(void) {
    RUN(run_vector("refusals", NULL));
    static const unsigned refusal_count = 10;
    const uint32_t *r = expect_refusals;
    for (unsigned i = 0; i < refusal_count; ++i) {
        const unsigned port = i % 4, base = 4 * i;
        const uint32_t csr = r[base], sisr = r[base + 1], staged = r[base + 2];
        CHECK((csr & CSR_TCINT) != 0 && (csr & CSR_COMERR) != 0 && (csr & CSR_TSTART) == 0);
        CHECK(sisr != 0 && r[base + 3] == 0);
        /* Manual path, replayed from the tagged command word and control word. */
        static struct prog p;
        memset(&p, 0, sizeof(p));
        p_prologue(&p);
        for (unsigned w = 1; w < 4; ++w) p_write(&p, OFF_SIBUF(w), POISON);
        p_write(&p, OFF_SIBUF(0), staged);
        p_write(&p, OFF_SICOMCSR, csr | CSR_TSTART);
        p_read(&p, OFF_SISR); p_read(&p, OFF_SICOMCSR);
        p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port));
        for (unsigned w = 0; w < 4; ++w) p_read(&p, OFF_SIBUF(w));
        gc_machine *m = NULL; uint32_t trace[8];
        RUN(machine_after(&p, (uint32_t)p.n, 0, 0, &m));
        RUN(read_trace(m, 8, trace));
        CHECK(trace[0] == sisr && trace[1] == csr && trace[2] == 0 && trace[3] == 0);
        CHECK(trace[4] == staged && trace[5] == POISON && trace[6] == POISON && trace[7] == POISON);
        gc_destroy(m);
    }
    /* Poll path: the command word is the staged word without its tail byte. The last catalogue entry (a
     * short output length) is a manual-only refusal, so it is left out; the commands that only a manual
     * transfer answers (identity and origin) are refused on this path as well. */
    const unsigned poll_refusals = refusal_count - 1u;
    uint32_t words[10 + 2];
    for (unsigned i = 0; i < poll_refusals; ++i) words[i] = r[4 * i + 2] >> 8;
    words[poll_refusals] = UINT32_C(0x00000000); /* identity */
    words[poll_refusals + 1] = UINT32_C(0x00410000); /* origin */
    for (unsigned i = 0; i < poll_refusals + 2; ++i) {
        const unsigned port = i < poll_refusals ? i % 4 : 0, ok_index = i < poll_refusals ? 4 * i + 1 : 1;
        static struct prog p;
        memset(&p, 0, sizeof(p));
        p_prologue(&p);
        p_write(&p, OFF_SIBUF(0), POISON);
        p_write(&p, OFF_OUTBUF(port), words[i]);
        const uint32_t first = (uint32_t)p.n;
        p_read(&p, OFF_SISR); p_read(&p, OFF_SICOMCSR);
        p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port)); p_read(&p, OFF_SIBUF(0));
        gc_machine *m = NULL; uint32_t trace[5];
        RUN(machine_after(&p, first, 1, port, &m));
        RUN(read_trace(m, 5, trace));
        CHECK(trace[0] == r[ok_index] && trace[1] == expect_lock_rdst[X_LOCK_RDST_QUIET]);
        CHECK(trace[2] == 0 && trace[3] == 0 && trace[4] == POISON);
        gc_destroy(m);
    }

    /* The poll seam refuses a NULL machine, a machine without input and a port of 4 or more, changing nothing. */
    const uint32_t spin[] = {B_SELF};
    gc_machine *m = NULL, *vi = NULL; uint32_t events[5] = {0};
    CHECK(build(spin, COUNT(spin), &m) && build_profile(spin, COUNT(spin), GC_PROFILE_HOMEBREW_VI, &vi));
    RUN(set_pad(m, 0, &stores[0]));
    const uint64_t before = gc_test_si_state_hash(m);
    CHECK(gc_test_si_poll(NULL, 0) == 0 && gc_test_si_poll(m, 4) == 0 && gc_test_si_poll(m, 255) == 0);
    CHECK(gc_test_si_poll(vi, 0) == 0 && gc_test_si_state_hash(m) == before);
    CHECK(gc_test_si_events(NULL, events) == 0 && gc_test_si_events(m, NULL) == 0 && gc_test_si_events(vi, events) == 0);
    CHECK(gc_test_si_events(m, events) == 1 && events[0] == 0 && events[1] == 0 && events[2] == 0 && events[3] == 0 && events[4] == 0);
    CHECK(gc_test_si_poll(m, 0) == 1 && gc_test_si_state_hash(m) != before); /* a real poll of a port without a command word: refusal marker */
    gc_destroy(vi);
    gc_destroy(m);
    return 0;
}

/* The no-response marker: NOREP, ERRSTAT and ERRLATCH for the channel (INBUFH reads them in its top two
 * bits), COMERR and TCINT on the manual path only, never RDST; a SISR write-1-clear of NOREP clears
 * ERRLATCH and leaves ERRSTAT. The poll path gives the same SISR and INBUF bits. */
static int si_disconnected(void) {
    RUN(run_vector("disconnected", NULL));
    static const struct { unsigned sisr, inh, inl, sisr_clr, inh_clr, inl_clr; } d[2] = {
        {X_DISCONNECTED_P2_SISR, X_DISCONNECTED_P2_INH, X_DISCONNECTED_P2_INL, X_DISCONNECTED_P2_SISR_CLR,
         X_DISCONNECTED_P2_INH_CLR, X_DISCONNECTED_P2_INL_CLR},
        {X_DISCONNECTED_P3_SISR, X_DISCONNECTED_P3_INH, X_DISCONNECTED_P3_INL, X_DISCONNECTED_P3_SISR_CLR,
         X_DISCONNECTED_P3_INH_CLR, X_DISCONNECTED_P3_INL_CLR},
    };
    const uint32_t *t = expect_disconnected;
    for (unsigned k = 0; k < 2; ++k) {
        const unsigned port = 2 + k;
        const uint32_t csr = t[8 * k], sisr = t[d[k].sisr];
        CHECK((csr & CSR_TCINT) != 0 && (csr & CSR_COMERR) != 0 && sisr != 0);
        static struct prog p;
        memset(&p, 0, sizeof(p));
        p_prologue(&p);
        const uint32_t first = (uint32_t)p.n;
        p_read(&p, OFF_SISR); p_read(&p, OFF_SICOMCSR);
        p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port));
        p_write(&p, OFF_SISR, sisr); /* write-1-clear of the same bits */
        p_read(&p, OFF_SISR); p_read(&p, OFF_INBUFH(port)); p_read(&p, OFF_INBUFL(port));
        gc_machine *m = NULL; uint32_t trace[7];
        p_emit(&p, B_SELF);
        const uint32_t total = (uint32_t)p.n - 1u;
        CHECK(build(p.w, p.n, &m));
        RUN(set_pad(m, 0, &stores[0])); RUN(set_pad(m, 1, &stores[1]));
        RUN(run_n(m, first));
        CHECK(gc_test_si_poll(m, port) == 1);
        RUN(run_n(m, total - first));
        RUN(read_trace(m, 7, trace));
        CHECK(trace[0] == sisr && trace[1] == expect_lock_rdst[X_LOCK_RDST_QUIET]);
        CHECK(trace[2] == t[d[k].inh] && trace[3] == t[d[k].inl]);
        CHECK(trace[4] == t[d[k].sisr_clr] && trace[5] == t[d[k].inh_clr] && trace[6] == t[d[k].inl_clr]);
        gc_destroy(m);
    }
    return 0;
}

/* One channel's RDST bit as SISR carries it: the channel fields are a byte apart. */
#define SISR_CHANNEL_STRIDE 8u

/* si_lock_rdst: a poll sets RDST (and RDSTINT), an INBUFH read sets the lock and clears RDST, a poll during
 * the lock is skipped and never torn, an INBUFL read clears the lock and RDST, ports do not affect each
 * other, and a poll never touches SIBUF. */
static int si_lock_rdst(void) {
    RUN(run_vector("lock_rdst", NULL));
    const uint32_t *l = expect_lock_rdst;
    const uint32_t rdst1 = l[X_LOCK_RDST_P1_RDST_ONLY], rdst0 = rdst1 << SISR_CHANNEL_STRIDE;
    const uint32_t rdst2 = rdst1 >> SISR_CHANNEL_STRIDE, rdst3 = rdst2 >> SISR_CHANNEL_STRIDE;
    CHECK(l[X_LOCK_RDST_BOTH_RDST] == (rdst0 | rdst1));

    /* Four ports, four stores, one poll each, the stores rotated by one with port 2 locked in between. */
    static struct prog p;
    memset(&p, 0, sizeof(p));
    p_prologue(&p);
    for (unsigned w = 0; w < 4; ++w) p_write(&p, OFF_SIBUF(w), POISON);
    for (unsigned port = 0; port < 4; ++port) p_write(&p, OFF_OUTBUF(port), UINT32_C(0x00400300) | port);
    const uint32_t seg1 = (uint32_t)p.n;                       /* polls of ports 0..3 follow */
    p_read(&p, OFF_SISR);                                      /* trace 0: all four RDST */
    p_read(&p, OFF_INBUFH(2));                                 /* 1: locks port 2 */
    p_read(&p, OFF_SISR);                                      /* 2: RDST of port 2 gone */
    const uint32_t seg2 = (uint32_t)p.n;                       /* rotated stores, polls of ports 0..3 follow */
    p_read(&p, OFF_SISR);                                      /* 3: ports 0, 1 and 3 delivered again, 2 skipped */
    p_read(&p, OFF_INBUFH(0)); p_read(&p, OFF_INBUFL(0));      /* 4, 5 */
    p_read(&p, OFF_INBUFH(1)); p_read(&p, OFF_INBUFL(1));      /* 6, 7 */
    p_read(&p, OFF_INBUFH(3)); p_read(&p, OFF_INBUFL(3));      /* 8, 9 */
    p_read(&p, OFF_INBUFH(2)); p_read(&p, OFF_INBUFL(2));      /* 10, 11: the old pair, then unlocked */
    const uint32_t seg3 = (uint32_t)p.n;                       /* poll of port 2 follows */
    p_read(&p, OFF_INBUFH(2)); p_read(&p, OFF_INBUFL(2));      /* 12, 13: the newest store */
    for (unsigned w = 0; w < 4; ++w) p_read(&p, OFF_SIBUF(w)); /* 14..17: untouched by every poll */
    const uint32_t total = (uint32_t)p.n;
    gc_machine *m = NULL; uint32_t t[18], events[5];
    RUN(start_machine(&p, 4, &m));
    RUN(run_n(m, seg1));
    for (unsigned port = 0; port < 4; ++port) CHECK(gc_test_si_poll(m, port) == 1);
    RUN(run_n(m, seg2 - seg1));
    for (unsigned port = 0; port < 4; ++port) RUN(set_pad(m, port, &stores[(port + 1) % 4]));
    for (unsigned port = 0; port < 4; ++port) CHECK(gc_test_si_poll(m, port) == 1);
    RUN(run_n(m, seg3 - seg2));
    CHECK(gc_test_si_poll(m, 2) == 1);
    RUN(run_n(m, total - seg3));
    RUN(read_trace(m, 18, t));
    const uint32_t all = rdst0 | rdst1 | rdst2 | rdst3;
    CHECK(t[0] == all && t[2] == (all & ~rdst2) && t[3] == (all & ~rdst2));
    /* Port p holds the store of port p + 1 after the rotation, except port 2 which kept its first one. */
    CHECK(t[1] == expect_cmd_poll[X_CMD_POLL_P2_BUF0]);
    CHECK(t[4] == expect_cmd_poll[X_CMD_POLL_P1_BUF0] && t[5] == expect_cmd_poll[X_CMD_POLL_P1_BUF1]);
    CHECK(t[6] == expect_cmd_poll[X_CMD_POLL_P2_BUF0] && t[7] == expect_cmd_poll[X_CMD_POLL_P2_BUF1]);
    CHECK(t[8] == expect_cmd_poll[X_CMD_POLL_P0_BUF0] && t[9] == expect_cmd_poll[X_CMD_POLL_P0_BUF1]);
    CHECK(t[10] == expect_cmd_poll[X_CMD_POLL_P2_BUF0] && t[11] == expect_cmd_poll[X_CMD_POLL_P2_BUF1]);
    CHECK(t[12] == expect_cmd_poll[X_CMD_POLL_P3_BUF0] && t[13] == expect_cmd_poll[X_CMD_POLL_P3_BUF1]);
    for (unsigned w = 0; w < 4; ++w) CHECK(t[14 + w] == POISON);
    CHECK(gc_test_si_events(m, events) == 1 && events[2] == 1 && events[3] == 4 + 3 + 1 && events[4] == 0);
    gc_destroy(m);
    return 0;
}

/* si_stream_fuzz: one seeded stream of 64 generated guest programs against homebrew-si-1 (70% register
 * words, 20% SIBUF words, 10% holes, a 16-bit or misaligned access ending a program as a fault, TSTART in
 * one SICOMCSR store of eight), with one private poll of a generated port between programs and one fixed
 * four-port host store. The generator is the oracle's xorshift32 (shifts 13, 17, 5) with the oracle's
 * draw order; every read value and every outcome is folded into an FNV-1a-64 digest that must equal the
 * oracle's, and the six event counters must equal its counters (all nonzero). A fault is sticky for a
 * machine and changes no SI state, so a program that follows a fault runs on a fresh machine that first
 * replays the earlier programs (without their faulting access) and polls. */
#define FUZZ_SEED UINT32_C(0x51A0F00D) /* ref:si_fuzz_seed */
#define FUZZ_PROGRAMS 64u /* ref:si_fuzz_programs */
#define FUZZ_MAX_ACCESSES 48u /* ref:si_fuzz_max_accesses */
#define FUZZ_DIGEST UINT64_C(0x4E63F2594E9571B5) /* ref:si_fuzz_digest */
#define FUZZ_FAULTS 56u /* ref:si_fuzz_faults */
#define FUZZ_NOREP 4u /* ref:si_fuzz_norep */
#define FUZZ_UNRUN 14u /* ref:si_fuzz_unrun */
#define FUZZ_LOCKS 32u /* ref:si_fuzz_locks */
#define FUZZ_RDST 18u /* ref:si_fuzz_rdst */
#define FUZZ_TSTART 5u /* ref:si_fuzz_tstart */
#define FUZZ_BUTTON_MASK 0x1F7Fu

static uint32_t fz_next(uint32_t *state) {
    uint32_t x = *state;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    *state = x;
    return x;
}

enum { EV_WRITE = 0, EV_READ = 1, EV_FAULT = 2 };
struct fz_access { uint8_t write, fault; uint32_t off, value; };
struct fz_program {
    struct fz_access a[FUZZ_MAX_ACCESSES];
    unsigned n, port, reads, faulted;
    uint32_t words[3 * FUZZ_MAX_ACCESSES];
    unsigned nwords;
};
static struct fz_program fz_progs[FUZZ_PROGRAMS];
static uint32_t fz_image[MAX_IMAGE_WORDS];

static uint64_t fnv_byte(uint64_t h, uint8_t byte) { return (h ^ byte) * UINT64_C(0x100000001B3); }
static uint64_t fnv_u32(uint64_t h, uint32_t v) {
    for (unsigned i = 0; i < 4; ++i) h = fnv_byte(h, (uint8_t)(v >> (8u * i)));
    return h;
}

static void fz_emit(struct fz_program *p, uint32_t word) { p->words[p->nwords++] = word; }

/* One generated program: the oracle's draws for it, then its guest words (r3 SI base, r6 trace base). */
static void fz_generate(uint32_t *rng, struct fz_program *p) {
    memset(p, 0, sizeof(*p));
    const unsigned count = 1u + fz_next(rng) % FUZZ_MAX_ACCESSES;
    for (unsigned i = 0; i < count; ++i) {
        struct fz_access *a = &p->a[p->n++];
        const uint32_t k = fz_next(rng) % 10u;
        if (k < 7u) { const uint32_t pick = fz_next(rng) % 20u; a->off = pick >= 16u ? OFF_SICOMCSR : 4u * pick; }
        else if (k < 9u) a->off = OFF_SIBUF(fz_next(rng) % 32u);
        else a->off = 0x40u + 4u * (fz_next(rng) % 16u);
        a->write = (uint8_t)(fz_next(rng) & 1u);
        a->value = fz_next(rng);
        const uint32_t aux = fz_next(rng), shape = fz_next(rng) % 64u;
        if (a->write) {
            if ((a->off == OFF_OUTBUF(0) || a->off == OFF_OUTBUF(1) || a->off == OFF_OUTBUF(2) || a->off == OFF_OUTBUF(3)) && !(aux & 1u))
                a->value = UINT32_C(0x00400300) | ((aux >> 1) & 3u);
            else if (a->off == OFF_SICOMCSR) a->value = (a->value & ~UINT32_C(1)) | ((aux & 7u) == 0 ? 1u : 0u);
            else if (a->off == OFF_SIBUF(0) && !(aux & 3u))
                a->value = UINT32_C(0x40030000) | (((aux >> 2) & 3u) << 8) | ((aux >> 8) & 0xFFu);
        }
        const int hole = a->off >= 0x40u && a->off < OFF_SIBUF(0);
        a->fault = (uint8_t)(shape < 2u || hole);
        if (a->write) {
            fz_emit(p, LIS(4, a->value >> 16)); fz_emit(p, ORI(4, 4, a->value & 0xffffu));
            fz_emit(p, shape == 0 ? STH(4, 3, a->off) : STW(4, 3, shape == 1 ? a->off + 1u : a->off));
        } else {
            fz_emit(p, shape == 0 ? LHZ(5, 3, a->off) : LWZ(5, 3, shape == 1 ? a->off + 1u : a->off));
            if (!a->fault) { fz_emit(p, STW(5, 6, 4u * p->reads)); ++p->reads; }
        }
        if (a->fault) { p->faulted = 1; break; }
    }
    p->port = fz_next(rng) % 4u;
}

/* Words of a program that retire on a fresh machine: all of them, except the faulting one. */
static unsigned fz_retiring(const struct fz_program *p) { return p->nwords - (p->faulted ? 1u : 0u); }

/* The poll outcome byte of the oracle's digest (ok 0, skipped 1, no-response 2, refused 3), read from the
 * event counters (no-response, refusals, skipped, delivered, TSTART) around the poll. */
static int fz_outcome(const uint32_t before[5], const uint32_t after[5], uint8_t *outcome) {
    CHECK(after[4] == before[4]);
    const unsigned norep = after[0] - before[0], unrun = after[1] - before[1], locks = after[2] - before[2],
                   rdst = after[3] - before[3];
    CHECK(norep + unrun + locks + rdst == 1u);
    *outcome = (uint8_t)(rdst ? 0u : locks ? 1u : norep ? 2u : 3u);
    return 0;
}

static int si_stream_fuzz(void) {
    uint32_t rng = FUZZ_SEED;
    struct pad_store host[4];
    unsigned attached[4];
    for (unsigned port = 0; port < 4; ++port) {
        const uint32_t attach = fz_next(&rng);
        host[port].buttons = fz_next(&rng) & FUZZ_BUTTON_MASK;
        for (unsigned i = 0; i < 6; ++i) host[port].axes[i] = (uint8_t)(fz_next(&rng) & 0xFFu);
        attached[port] = port != 3 && (attach & 3u) != 0;
    }
    for (unsigned i = 0; i < FUZZ_PROGRAMS; ++i) fz_generate(&rng, &fz_progs[i]);

    uint64_t digest = UINT64_C(0xCBF29CE484222325);
    unsigned faults = 0;
    uint32_t final_events[5] = {0};
    for (unsigned i = 0; i < FUZZ_PROGRAMS;) {
        unsigned last = i;
        while (last + 1u < FUZZ_PROGRAMS && !fz_progs[last].faulted) ++last;
        /* The image: prologue, the earlier programs without their faulting access, programs i..last. */
        struct prog pro;
        memset(&pro, 0, sizeof(pro));
        p_prologue(&pro);
        size_t n = 0;
        for (size_t w = 0; w < pro.n; ++w) fz_image[n++] = pro.w[w];
        for (unsigned j = 0; j < i; ++j)
            for (unsigned w = 0; w < fz_retiring(&fz_progs[j]); ++w) fz_image[n++] = fz_progs[j].words[w];
        const size_t first_new = n;
        for (unsigned j = i; j <= last; ++j)
            for (unsigned w = 0; w < fz_progs[j].nwords; ++w) fz_image[n++] = fz_progs[j].words[w];
        fz_image[n++] = B_SELF;
        gc_machine *m = NULL;
        CHECK(build(fz_image, n, &m));
        for (unsigned port = 0; port < 4; ++port) if (attached[port]) RUN(set_pad(m, port, &host[port]));
        RUN(run_n(m, (uint32_t)pro.n));
        for (unsigned j = 0; j < i; ++j) {
            RUN(run_n(m, fz_retiring(&fz_progs[j])));
            CHECK(gc_test_si_poll(m, fz_progs[j].port) == 1);
        }
        size_t position = first_new;
        for (unsigned j = i; j <= last; ++j) {
            const struct fz_program *p = &fz_progs[j];
            gc_progress pr;
            if (p->faulted) {
                CHECK(gc_advance(m, p->nwords, &pr) == GC_OK && pr.retired == p->nwords - 1u && pr.stop == GC_MEMORY_FAULT);
                CHECK(pr.pc == ENTRY + 4u * (uint32_t)(position + p->nwords - 1u) && pr.instruction == p->words[p->nwords - 1u]);
                ++faults;
            } else {
                RUN(run_n(m, p->nwords));
            }
            position += p->nwords;
            uint32_t trace[FUZZ_MAX_ACCESSES];
            RUN(read_trace(m, p->reads, trace));
            digest = fnv_u32(digest, j);
            digest = fnv_u32(digest, p->n);
            unsigned slot = 0;
            for (unsigned k = 0; k < p->n; ++k) {
                const struct fz_access *a = &p->a[k];
                digest = fnv_byte(digest, a->fault ? EV_FAULT : a->write ? EV_WRITE : EV_READ);
                digest = fnv_u32(digest, a->fault || a->write ? 0u : trace[slot++]);
            }
            uint32_t before[5], after[5];
            uint8_t outcome = 0;
            CHECK(gc_test_si_events(m, before) == 1 && gc_test_si_poll(m, p->port) == 1 && gc_test_si_events(m, after) == 1);
            RUN(fz_outcome(before, after, &outcome));
            digest = fnv_byte(fnv_byte(digest, (uint8_t)p->port), outcome);
            if (j == FUZZ_PROGRAMS - 1u) memcpy(final_events, after, sizeof(final_events));
        }
        gc_destroy(m);
        i = last + 1u;
    }
    CHECK(digest == FUZZ_DIGEST);
    CHECK(faults == FUZZ_FAULTS);
    CHECK(final_events[0] == FUZZ_NOREP && final_events[1] == FUZZ_UNRUN && final_events[2] == FUZZ_LOCKS);
    CHECK(final_events[3] == FUZZ_RDST && final_events[4] == FUZZ_TSTART);
    /* Not vacuous: every counter is nonzero. */
    CHECK(FUZZ_FAULTS > 0 && FUZZ_NOREP > 0 && FUZZ_UNRUN > 0 && FUZZ_LOCKS > 0 && FUZZ_RDST > 0 && FUZZ_TSTART > 0);
    return 0;
}

/* Negative control (enrolled in the canonical gate): a manual identity transfer on port 0 into a zeroed
 * SIBUF with a three-byte input length is compared with the tagged identity word plus one, a deliberately
 * wrong expectation, so the process must fail with exit status 42, an empty stdout and exactly the marker
 * line on stderr; a harness that reported success here would prove nothing. */
static int wrong_result(void) {
    static struct prog p;
    memset(&p, 0, sizeof(p));
    active = "wrong_result";
    p_prologue(&p);
    p_write(&p, OFF_SIBUF(0), 0);
    p_write(&p, OFF_SICOMCSR, csr_word(0, 1, 3, 1, 1, 0, 0));
    p_read(&p, OFF_SIBUF(0));
    const uint32_t total = (uint32_t)p.n;
    gc_machine *m = NULL; uint32_t observed[1];
    RUN(start_machine(&p, 1, &m));
    RUN(run_n(m, total));
    RUN(read_trace(m, 1, observed));
    ++checks;
    if (observed[0] != ID_WORD_PORT0 + 1u) {
        fprintf(stderr, "EXPECTED_SI_TRANSFER_WRONG_RESULT observed=0x%08x expected=0x%08x\n", (unsigned)observed[0],
                (unsigned)(ID_WORD_PORT0 + 1u));
        gc_destroy(m); return 42;
    }
    gc_destroy(m); return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"si_command_vectors", si_command_vectors},
        {"si_refusals", si_refusals},
        {"si_disconnected", si_disconnected},
        {"si_lock_rdst", si_lock_rdst},
        {"si_tstart_sync", si_tstart_sync},
        {"si_stream_fuzz", si_stream_fuzz},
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
