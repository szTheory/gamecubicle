/* Native evidence of the compiled ISR guest (stage 21g draft test, requirement GUEST-01, decision D-04): the admitted revised
 * guest runs on the homebrew-int-1 profile against the v0.6 literal tape and the exact interrupt delivery of the core, and the
 * test compares every raw byte of the nineteen latched fields and every rumble record with the v0.6 literals. Six floors and two
 * exit-42 controls. This file is an integration smoke of the admitted guest against the v0.6 literals; it is not a proof of
 * delivery semantics, which the unit controls of stage 21u and the planted mutants carry (L-08). Everything here is
 * spec-derived and hardware-unverified: it proves rule-following by a project-defined guest, not hardware accuracy.
 *
 * Independence rule: a literal that carries a spec fact of the interrupt oracle is followed by a tag comment made of the word
 * ref, a colon and an id, one tag per id. tools/irq_reference.py derives every tagged value, the hand-assembled starved-ISR and
 * wrong-profile rows, and the guest's counters from the guest's header comment algorithm and the exception rules, never from a
 * guest run or emulator bytes. The tape, draws, palette, row offsets, rumble records and digests below are the independent v0.6
 * literals of the compiled SI guest tests (untagged here: the interrupt oracle does not carry the tape ids); the table of
 * sixty-four flip words and the input words are copied from the committed oracle block of fixtures/irq/oracle.json. When a
 * derived value and a literal disagree, find which one is wrong from the rules; do not edit either side to match the other.
 * The check
 *
 *     python3 -I tools/irq_reference.py --check tests/irq_guest_api.c
 *
 * must print IRQ_REF_PASS.
 *
 * The guest never writes SICOMCSR, so SI delivery is not exercised here (A-02): the SI handler count is the literal zero of
 * guest_si_entries, and the vector 0x500 deliveries counted are the VI display interrupts of the guest. The decrementer is armed
 * with a deadline that is never reached in the window, so the DEC count is zero as well.
 *
 * Time and drawing rules are those of the SI guest test: a set at model tick T is applied after exactly T / 3 retired
 * instructions (K = 3 ticks per instruction), between two calls; the block of frame f and port p is eight words wide and eight
 * rows tall at row_offset[group] + column, buffer B for odd frames and A for even frames; a latched field shows the buffer rows
 * parity, parity + 2 and so on. The revised guest selects the displayed buffer by the frame word (R-01).
 *
 * Only the public interface is used: gc_create_homebrew_ex, gc_advance, gc_read_guest_time, gc_set_pad_port,
 * gc_read_pad_output, gc_query_video, gc_read_video, gc_read_memory, gc_read_registers and gc_read_interrupt_state. The compiled
 * guest bytes come from the generated headers (build_irq.py --generate and build_si.py --generate).
 */
#include "gamecubicle/gamecubicle.h"
#include "irq_fixture.h"
#include "si_fixture.h"
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PI_MASK_ON UINT32_C(0x00000108) /* ref:pi_mask_on */
#define PI_ACK_SI_MASK UINT32_C(0x00000100) /* ref:pi_ack_si_mask */
#define DEC_ARM_GUEST UINT32_C(0x00F00000) /* ref:dec_arm_guest */
#define GUEST_VI_ENTRIES UINT32_C(0x00000012) /* ref:guest_vi_entries */
#define GUEST_SI_ENTRIES UINT32_C(0x00000000) /* ref:guest_si_entries */
#define GUEST_DEC_ENTRIES UINT32_C(0x00000000) /* ref:guest_dec_entries */
#define GUEST_SPURIOUS_ENTRIES UINT32_C(0x00000000) /* ref:guest_spurious_entries */
#define GUEST_EXT_ENTRIES UINT32_C(0x00000013) /* ref:guest_ext_entries */
#define GUEST_FRAME_WORD UINT32_C(0x00000009) /* ref:guest_frame_word */
#define VEC_EXT UINT32_C(0x80000500) /* ref:vec_ext */
#define VEC_DEC UINT32_C(0x80000900) /* ref:vec_dec */
#define ENTRY UINT32_C(0x80003100) /* ref:pc_entry */
#define K_SC_STARVED_ISR_EXT UINT32_C(0x000001F4) /* ref:sc_starved_isr_ext */
#define K_SC_STARVED_ISR_RETIRED UINT32_C(0x00002E14) /* ref:sc_starved_isr_retired */
#define K_SC_WRONG_PROFILE_REFUSED_AT UINT32_C(0x00000002) /* ref:sc_wrong_profile_refused_at */
#define K_SC_WRONG_PROFILE_PC UINT32_C(0x80003108) /* ref:sc_wrong_profile_pc */

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))

static unsigned checks;
static const char *active = "irq_guest_api";

/* Layout facts of the admitted product (the committed oracle block and the link script), not interrupt-oracle facts. */
#define PRODUCT_BYTES 3728u
#define CAPABILITIES_SI 7735u
#define TICKS_PER_INSTRUCTION 3u
#define PORTS GC_PAD_PORTS
#define TAPE_COUNT 28u
#define FIELDS 19u
#define FRAMES 8u
#define FIELD_TICKS UINT64_C(8108100)
#define ROW_WORDS 320u
#define ROW_BYTES (4u * ROW_WORDS)
#define FIELD_ROWS 240u
#define FIELD_BYTES (ROW_BYTES * FIELD_ROWS)
#define END_RETIRED ((uint64_t)FIELDS * FIELD_TICKS / TICKS_PER_INSTRUCTION)
#define MAILBOX_ADDR UINT32_C(0x80008000)
#define MAILBOX_WORDS_INT 26u
#define MAILBOX_WORDS_SI 20u
#define FNV_BASIS UINT64_C(0xcbf29ce484222325)
#define FNV_PRIME UINT64_C(0x100000001b3)
#define FNV_TOTAL UINT64_C(0x015C5382976E4725)
#define FNV_RUMBLE_TOTAL UINT64_C(0x1C7EB80BD0D93265)
#define NOMINAL_BUDGET 4096u
#define FINE_BUDGET 17u
#define MIXED_SEED UINT32_C(0x2F6B1D93)
#define WRONG_SET_PORT 2u
#define WRONG_SET_TICK UINT64_C(113235405)
#define WRONG_FIRST_SERIAL_RUMBLE 15u
#define ARM_WORD UINT32_C(0x00400300)
#define INT_STATE_RESET_DEC UINT32_C(0xFFFFFFFF)
#define IMAGE_BYTES 2048u

/* The committed oracle block: the two vector words and the sixty-four flip-table words (sixteen sets indexed by the frame word,
 * R-01). */
#define VEC_EXT_WORD UINT32_C(1207970872)
#define VEC_DEC_WORD UINT32_C(1207970112)
static const uint32_t flip_table[64] = {
    16, 0, 16, 1280, 4104, 0, 4104, 40, 16, 0, 16, 1280, 4104, 0, 4104, 40,
    16, 0, 16, 1280, 4104, 0, 4104, 40, 16, 0, 16, 1280, 4104, 0, 4104, 40,
    16, 0, 16, 1280, 16, 0, 16, 1280, 16, 0, 16, 1280, 16, 0, 16, 1280,
    16, 0, 16, 1280, 16, 0, 16, 1280, 16, 0, 16, 1280, 16, 0, 16, 1280,
};

/* The v0.6 literal tables. */

struct v06_tuple { uint64_t tick; uint8_t port, device; uint16_t buttons; int8_t sx, sy, cx, cy; uint8_t tl, tr; };
struct v06_draw { uint16_t column; uint8_t group; uint32_t word; };
struct v06_rumble { uint8_t motor; uint32_t generation; uint64_t tick; };

static const uint16_t v06_band_origin[4] = {0, 80, 160, 240};

static const uint32_t v06_palette[32] = {
    UINT32_C(0x306030A0), UINT32_C(0x606060A0), UINT32_C(0x906090A0), UINT32_C(0xC060C0A0),
    UINT32_C(0x406040A0), UINT32_C(0x706070A0), UINT32_C(0xA060A0A0), UINT32_C(0xD060D0A0),
    UINT32_C(0x30A03060), UINT32_C(0x60A06060), UINT32_C(0x90A09060), UINT32_C(0xC0A0C060),
    UINT32_C(0x40A04060), UINT32_C(0x70A07060), UINT32_C(0xA0A0A060), UINT32_C(0xD0A0D060),
    UINT32_C(0x30503050), UINT32_C(0x60506050), UINT32_C(0x90509050), UINT32_C(0xC050C050),
    UINT32_C(0x40504050), UINT32_C(0x70507050), UINT32_C(0xA050A050), UINT32_C(0xD050D050),
    UINT32_C(0x30B030B0), UINT32_C(0x60B060B0), UINT32_C(0x90B090B0), UINT32_C(0xC0B0C0B0),
    UINT32_C(0x40B040B0), UINT32_C(0x70B070B0), UINT32_C(0xA0B0A0B0), UINT32_C(0xD0B0D0B0),
};
static const uint32_t v06_row_offset[32] = {
    0, 2560, 5120, 7680, 10240, 12800, 15360, 17920,
    20480, 23040, 25600, 28160, 30720, 33280, 35840, 38400,
    40960, 43520, 46080, 48640, 51200, 53760, 56320, 58880,
    61440, 64000, 66560, 69120, 71680, 74240, 76800, 79360,
};
static const struct v06_tuple v06_tape[TAPE_COUNT] = {
    {9652500, 0, 1, 0x0000, 0, 0, 0, 0, 0, 0},
    {9652500, 1, 1, 0x0000, 0, 0, 0, 0, 0, 0},
    {9652500, 2, 1, 0x0000, 0, 0, 0, 0, 0, 0},
    {9652500, 3, 1, 0x0000, 0, 0, 0, 0, 0, 0},
    {25868700, 0, 1, 0x0100, -128, -128, 0, 0, 0, 0},
    {25868700, 1, 1, 0x0200, -128, 127, 0, 0, 0, 0},
    {25868700, 2, 1, 0x0300, 127, -128, 0, 0, 0, 0},
    {25868700, 3, 1, 0x0000, 127, 127, 0, 0, 0, 0},
    {42084900, 0, 1, 0x0000, -64, 64, 0, 0, 0, 128},
    {42084900, 1, 1, 0x0000, 64, -64, 0, 0, 128, 0},
    {42084900, 2, 1, 0x0060, 0, 0, 0, 0, 0, 0},
    {42084900, 3, 1, 0x0000, 32, -32, 0, 0, 127, 127},
    {58301100, 0, 1, 0x1F7F, 127, -128, 0, 0, 0, 0},
    {58301100, 1, 1, 0x0100, -1, 1, 0, 0, 0, 0},
    {58301100, 2, 1, 0x0200, 1, -1, 0, 0, 0, 0},
    {58301100, 3, 1, 0x1C00, -127, 126, 0, 0, 0, 0},
    {74517300, 0, 1, 0x0104, -96, 96, -64, 32, 16, 32},
    {74517300, 1, 1, 0x0208, 96, -96, 64, -32, 48, 192},
    {74517300, 2, 1, 0x0610, 16, 48, 8, -8, 160, 64},
    {74517300, 3, 1, 0x1301, -16, -48, 120, -120, 255, 255},
    {90733500, 0, 1, 0x0400, 112, 112, 0, 0, 0, 128},
    {90733500, 1, 1, 0x0300, -32, 32, 0, 0, 128, 0},
    {90733500, 2, 1, 0x0001, 8, -8, 0, 0, 0, 0},
    {90733500, 3, 0, 0x0000, 0, 0, 0, 0, 0, 0},
    {106949700, 0, 1, 0x0000, -128, 127, 0, 0, 0, 0},
    {106949700, 1, 1, 0x0200, 127, 127, 0, 0, 0, 128},
    {113235405, 2, 1, 0x0100, -128, -128, 0, 0, 255, 127},
    {123165900, 3, 1, 0x0001, 0, 0, 0, 0, 0, 0},
};
static const struct v06_draw v06_draws[8][4] = {
    {{0, 0, UINT32_C(0x306030A0)}, {80, 0, UINT32_C(0x30A03060)}, {160, 0, UINT32_C(0x30503050)}, {240, 0, UINT32_C(0x30B030B0)}},
    {{32, 16, UINT32_C(0x306030A0)}, {112, 16, UINT32_C(0x30A03060)}, {192, 16, UINT32_C(0x30503050)}, {272, 16, UINT32_C(0x30B030B0)}},
    {{0, 0, UINT32_C(0x606060A0)}, {80, 31, UINT32_C(0x90A09060)}, {223, 0, UINT32_C(0xC050C050)}, {303, 31, UINT32_C(0x30B030B0)}},
    {{16, 24, UINT32_C(0x406040A0)}, {128, 8, UINT32_C(0x30A03060)}, {192, 16, UINT32_C(0x30503050)}, {280, 12, UINT32_C(0x30B030B0)}},
    {{63, 0, UINT32_C(0xC060C0A0)}, {111, 16, UINT32_C(0x60A06060)}, {192, 15, UINT32_C(0x90509050)}, {240, 31, UINT32_C(0x30B030B0)}},
    {{8, 28, UINT32_C(0x606060A0)}, {136, 4, UINT32_C(0xA0A0A060)}, {196, 22, UINT32_C(0x90509050)}, {268, 10, UINT32_C(0xD0B0D0B0)}},
    {{60, 30, UINT32_C(0x406040A0)}, {104, 20, UINT32_C(0xC0A0C060)}, {194, 15, UINT32_C(0x30503050)}, {268, 10, UINT32_C(0xD0B0D0B0)}},
    {{0, 31, UINT32_C(0x306030A0)}, {143, 31, UINT32_C(0xA0A0A060)}, {160, 0, UINT32_C(0x60506050)}, {268, 10, UINT32_C(0xD0B0D0B0)}},
};
static const struct v06_rumble v06_rumble_table[19][4] = {
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{1, 1, 48880260}, {2, 1, 48880260}, {0, 0, 0}, {0, 0, 0}},
    {{1, 1, 48880260}, {2, 1, 48880260}, {0, 0, 0}, {0, 0, 0}},
    {{0, 2, 65096460}, {0, 2, 65096460}, {0, 0, 0}, {0, 0, 0}},
    {{0, 2, 65096460}, {0, 2, 65096460}, {0, 0, 0}, {0, 0, 0}},
    {{0, 2, 65096460}, {1, 3, 81312660}, {2, 1, 81312660}, {1, 1, 81312660}},
    {{0, 2, 65096460}, {1, 3, 81312660}, {2, 1, 81312660}, {0, 2, 90733500}},
    {{1, 3, 97528860}, {2, 4, 97528860}, {0, 2, 97528860}, {0, 2, 90733500}},
    {{1, 3, 97528860}, {2, 4, 97528860}, {0, 2, 97528860}, {0, 2, 90733500}},
    {{0, 4, 113745060}, {1, 5, 113745060}, {2, 3, 113745060}, {0, 2, 90733500}},
    {{0, 4, 113745060}, {1, 5, 113745060}, {2, 3, 113745060}, {1, 3, 129451608}},
    {{0, 4, 113745060}, {1, 5, 113745060}, {2, 3, 113745060}, {1, 3, 129451608}},
    {{0, 4, 113745060}, {1, 5, 113745060}, {2, 3, 113745060}, {1, 3, 129451608}},
    {{0, 4, 113745060}, {0, 6, 146177460}, {0, 4, 146177460}, {0, 4, 146177460}},
};
static const uint8_t v06_displayed[19] = {0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 0};
static const uint8_t v06_completed[19] = {1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 8, 8, 8};

/* The hand-assembled rows of the interrupt oracle for the controls floor: the starved-ISR guest (DI0 for half-line 2, the PI
 * mask on the VI bit, EE, spin) with a handler that never acknowledges, and the wrong-profile guest (refused at word 2 on a
 * legacy profile). Each row is checked as a whole against the oracle's assembler. */
typedef struct { const char *name; uint32_t words[24]; size_t n; } row;
static const row R_IRQ_GUEST_STARVED_HANDLER = {"irq_guest_starved_handler", {UINT32_C(0x81073000), UINT32_C(0x38C60001), UINT32_C(0x4C000064)}, 3};
static const row R_IRQ_GUEST_STARVED_MAIN = {"irq_guest_starved_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001), UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}, 11};
static const row R_IRQ_GUEST_WRONG_PROFILE_MAIN = {"irq_guest_wrong_profile_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}, 6};

enum { POLICY_NOMINAL, POLICY_FINE, POLICY_MIXED, POLICY_WRONG, POLICY_FIXED };

/* One mismatch, recorded in place of a failed CHECK so that the two planted controls can report it. */
struct mismatch {
    int found;
    char kind[8];
    unsigned field, port;
    unsigned long long offset, observed, expected;
};

struct config {
    const unsigned char *image;
    size_t size;
    gc_profile_id profile;
    unsigned mailbox_words, policy;
    uint32_t budget; /* POLICY_FIXED only */
    int plant;       /* one wrong expected byte at field 3, offset 0 */
};

struct outcome {
    uint64_t digest, rumble_digest;
    uint32_t mailbox[MAILBOX_WORDS_INT];
    gc_interrupt_state end;
    struct mismatch mm;
};

struct drive {
    gc_machine *m;
    const struct config *cfg;
    struct outcome *out;
    uint32_t rng;
    uint64_t retired;
    unsigned next, seen, next_frame;
};

static uint8_t buffers[2][2u * FIELD_BYTES];
static uint8_t frame_bytes[FIELD_BYTES];

static void put32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}
static uint32_t get32(const uint8_t *p) {
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}
static uint32_t xorshift32(uint32_t *s) {
    uint32_t x = *s;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return *s = x;
}
static uint64_t fnv_bytes(uint64_t h, const uint8_t *p, size_t n) {
    for (size_t i = 0; i < n; ++i) h = (h ^ p[i]) * FNV_PRIME;
    return h;
}

static void paint(uint8_t *buffer, const struct v06_draw *d) {
    for (unsigned line = 0; line < 8u; ++line) {
        const size_t start = (size_t)v06_row_offset[d->group] + (size_t)line * ROW_WORDS + d->column;
        for (unsigned column = 0; column < 8u; ++column) put32(buffer + 4u * (start + column), d->word);
    }
}

static void record(struct mismatch *mm, const char *kind, unsigned field, unsigned port, unsigned long long offset,
                   unsigned long long observed, unsigned long long expected) {
    mm->found = 1;
    snprintf(mm->kind, sizeof(mm->kind), "%s", kind);
    mm->field = field; mm->port = port; mm->offset = offset; mm->observed = observed; mm->expected = expected;
}

/* After a call: when a new field has latched, compare the field and every port's rumble record with the literals. The first
 * difference is recorded and ends the run (returns 0 with mm.found set); a structural failure returns 1. */
static int observe(struct drive *d) {
    gc_video_info info, again;
    memset(&info, 0, sizeof(info));
    info.struct_size = (uint32_t)sizeof(info);
    const gc_status status = gc_query_video(d->m, &info);
    if (status == GC_NO_FRAME) return 0;
    CHECK(status == GC_OK);
    if (info.field_serial == d->seen) return 0;
    const unsigned serial = d->seen + 1u;
    CHECK(d->seen < FIELDS && info.field_serial == serial);
    CHECK(info.flags == 0 && info.format == GC_VIDEO_YUYV422 && info.width == 2u * ROW_WORDS && info.height == FIELD_ROWS);
    CHECK(info.stride_bytes == ROW_BYTES && info.required_bytes == FIELD_BYTES);
    CHECK(info.parity == d->seen % 2u && info.latch_tick == FIELD_TICKS * serial);
    memset(&again, 0, sizeof(again));
    again.struct_size = (uint32_t)sizeof(again);
    CHECK(gc_read_video(d->m, &again, frame_bytes, sizeof(frame_bytes)) == GC_OK && memcmp(&again, &info, sizeof(info)) == 0);
    while (d->next_frame <= FRAMES && d->next_frame <= v06_completed[serial - 1u]) {
        for (unsigned port = 0; port < PORTS; ++port)
            paint(buffers[d->next_frame % 2u], &v06_draws[d->next_frame - 1u][port]);
        ++d->next_frame;
    }
    uint8_t *buffer = buffers[v06_displayed[serial - 1u]];
    const unsigned parity = d->seen % 2u;
    if (d->cfg->plant && serial == 3u) buffer[(size_t)parity * ROW_BYTES] = (uint8_t)(buffer[(size_t)parity * ROW_BYTES] + 1u);
    for (unsigned row = 0; row < FIELD_ROWS; ++row) {
        const uint8_t *expected = buffer + (size_t)(2u * row + parity) * ROW_BYTES;
        const uint8_t *got = frame_bytes + (size_t)row * ROW_BYTES;
        if (memcmp(expected, got, ROW_BYTES) != 0) {
            for (unsigned i = 0; i < ROW_BYTES; ++i) {
                if (expected[i] == got[i]) continue;
                unsigned port = 0;
                while (port + 1u < PORTS && i / 4u >= v06_band_origin[port + 1u]) ++port;
                record(&d->out->mm, "raw", serial, port, (unsigned long long)row * ROW_BYTES + i, got[i], expected[i]);
                return 0;
            }
        }
    }
    d->out->digest = fnv_bytes(d->out->digest, frame_bytes, FIELD_BYTES);
    for (uint32_t port = 0; port < PORTS; ++port) {
        gc_pad_output o;
        memset(&o, 0, sizeof(o));
        o.struct_size = (uint32_t)sizeof(o);
        CHECK(gc_read_pad_output(d->m, port, &o) == GC_OK);
        const struct v06_rumble *e = &v06_rumble_table[serial - 1u][port];
        CHECK(o.struct_size == sizeof(o) && o.reserved == 0);
        if (o.motor != e->motor) { record(&d->out->mm, "rumble", serial, port, 0, o.motor, e->motor); return 0; }
        if (o.generation != e->generation) { record(&d->out->mm, "rumble", serial, port, 1, o.generation, e->generation); return 0; }
        if (o.change_tick != e->tick) { record(&d->out->mm, "rumble", serial, port, 2, o.change_tick, e->tick); return 0; }
        const uint8_t bytes[5] = {(uint8_t)o.motor, (uint8_t)o.generation, (uint8_t)(o.generation >> 8),
                                  (uint8_t)(o.generation >> 16), (uint8_t)(o.generation >> 24)};
        d->out->rumble_digest = fnv_bytes(d->out->rumble_digest, bytes, sizeof(bytes));
    }
    ++d->seen;
    return 0;
}

static int is_late_set(unsigned index) {
    return v06_tape[index].port == WRONG_SET_PORT && v06_tape[index].tick == WRONG_SET_TICK;
}

static int apply_tuple(struct drive *d, unsigned index) {
    const struct v06_tuple *e = &v06_tape[index];
    gc_guest_time now;
    memset(&now, 0, sizeof(now));
    now.struct_size = (uint32_t)sizeof(now);
    CHECK(gc_read_guest_time(d->m, &now) == GC_OK && now.ticks_per_retired == TICKS_PER_INSTRUCTION);
    CHECK(now.ticks == d->retired * TICKS_PER_INSTRUCTION);
    if (d->cfg->policy == POLICY_WRONG && is_late_set(index)) CHECK(now.ticks > e->tick);
    else CHECK(now.ticks == e->tick);
    gc_pad_port pad;
    memset(&pad, 0, sizeof(pad));
    pad.struct_size = (uint32_t)sizeof(pad);
    pad.device = e->device ? GC_PAD_STANDARD : GC_PAD_NONE;
    if (e->device) {
        pad.buttons = e->buttons;
        pad.stick_x = e->sx; pad.stick_y = e->sy; pad.c_x = e->cx; pad.c_y = e->cy;
        pad.trigger_l = e->tl; pad.trigger_r = e->tr;
    }
    CHECK(gc_set_pad_port(d->m, e->port, &pad) == GC_OK);
    return 0;
}

static uint32_t draw_budget(struct drive *d) {
    switch (d->cfg->policy) {
    case POLICY_FINE: return FINE_BUDGET;
    case POLICY_MIXED: return 1u + xorshift32(&d->rng) % NOMINAL_BUDGET;
    case POLICY_FIXED: return d->cfg->budget;
    default: return NOMINAL_BUDGET;
    }
}

/* Run the window in calls of the policy's budget, each trimmed to the next tape tick; the wrong policy leaves the one late set
 * uncut, so it lands after the call that contains its tick. Every call must retire what it was given and end on the budget. */
static int run_guest(const struct config *cfg, struct outcome *out) {
    struct drive d;
    gc_machine *m = NULL;
    memset(out, 0, sizeof(*out));
    memset(buffers, 0, sizeof(buffers));
    out->digest = FNV_BASIS;
    out->rumble_digest = FNV_BASIS;
    memset(&d, 0, sizeof(d));
    d.cfg = cfg; d.out = out; d.rng = MIXED_SEED; d.next_frame = 1;
    {
        const gc_create_options options = {sizeof(options), 0, cfg->profile, GC_CONTENT_ELF};
        CHECK(gc_create_homebrew_ex(&options, cfg->image, cfg->size, &m) == GC_OK);
    }
    d.m = m;
    while (d.retired < END_RETIRED && !out->mm.found) {
        while (d.next < TAPE_COUNT && v06_tape[d.next].tick / TICKS_PER_INSTRUCTION <= d.retired) {
            if (apply_tuple(&d, d.next)) { gc_destroy(m); return 1; }
            ++d.next;
        }
        uint64_t limit = END_RETIRED;
        for (unsigned i = d.next; i < TAPE_COUNT; ++i) {
            if (cfg->policy == POLICY_WRONG && is_late_set(i)) continue;
            if (v06_tape[i].tick / TICKS_PER_INSTRUCTION < limit) limit = v06_tape[i].tick / TICKS_PER_INSTRUCTION;
            break;
        }
        uint64_t n = draw_budget(&d);
        if (limit <= d.retired) { fprintf(stderr, "%s:%d %s: no progress\n", __FILE__, __LINE__, active); gc_destroy(m); return 1; }
        if (n > limit - d.retired) n = limit - d.retired;
        gc_progress progress;
        memset(&progress, 0, sizeof(progress));
        const gc_status status = gc_advance(m, (uint32_t)n, &progress);
        CHECK(status == GC_OK && progress.retired == n && progress.stop == GC_BUDGET_EXHAUSTED);
        d.retired += n;
        if (observe(&d)) { gc_destroy(m); return 1; }
    }
    if (!out->mm.found) {
        uint8_t raw[4u * MAILBOX_WORDS_INT];
        CHECK(d.seen == FIELDS);
        CHECK(gc_read_memory(m, MAILBOX_ADDR, raw, 4u * cfg->mailbox_words) == GC_OK);
        for (unsigned i = 0; i < cfg->mailbox_words; ++i) out->mailbox[i] = get32(raw + 4u * i);
        if (cfg->profile == GC_PROFILE_HOMEBREW_INT) {
            out->end.struct_size = (uint32_t)sizeof(out->end);
            CHECK(gc_read_interrupt_state(m, &out->end) == GC_OK);
        }
    }
    gc_destroy(m);
    return 0;
}

/* The nominal run of the interrupt guest and of the v0.6 SI guest are made once per process and shared by the floors. */
static struct outcome irq_nominal, si_nominal;
static int have_irq_nominal, have_si_nominal;

static const struct config irq_nominal_config = {irq_fixture, sizeof(irq_fixture), GC_PROFILE_HOMEBREW_INT, MAILBOX_WORDS_INT, POLICY_NOMINAL, 0, 0};
static const struct config si_nominal_config = {si_fixture, sizeof(si_fixture), GC_PROFILE_HOMEBREW_SI, MAILBOX_WORDS_SI, POLICY_NOMINAL, 0, 0};

static int ensure_irq(void) {
    if (!have_irq_nominal) { RUN(run_guest(&irq_nominal_config, &irq_nominal)); have_irq_nominal = 1; }
    return 0;
}
static int ensure_si(void) {
    if (!have_si_nominal) { RUN(run_guest(&si_nominal_config, &si_nominal)); have_si_nominal = 1; }
    return 0;
}

/* ---- the six floors ------------------------------------------------------------------------------------------ */

typedef struct { const char *name; uint32_t address, flags, filesz, memsz; } segment_literal;
/* The committed oracle segment map; a zero size marks the text segment (filesz equals memsz and both are positive). */
static const segment_literal segments[7] = {
    {"vec_ext", 2147484928u, 5u, 4u, 4u}, {"vec_dec", 2147485952u, 5u, 4u, 4u}, {"isr_state", 2147486208u, 6u, 0u, 32u},
    {"isr_tab", 2147486464u, 6u, 256u, 256u}, {"text", 2147496192u, 5u, 0u, 0u}, {"input", 2147500032u, 6u, 260u, 260u},
    {"mailbox", 2147516416u, 6u, 0u, 112u},
};

static int irq_guest_layout(void) {
    const unsigned char *e = irq_fixture;
    CHECK(sizeof(irq_fixture) == PRODUCT_BYTES);
    CHECK(e[0] == 0x7F && e[1] == 'E' && e[2] == 'L' && e[3] == 'F' && e[4] == 1 && e[5] == 2); /* ELF32, big endian */
    CHECK(get32(e + 0x18) == ENTRY);
    const uint32_t phoff = get32(e + 0x1C);
    const unsigned phentsize = (unsigned)(e[0x2A] << 8 | e[0x2B]), phnum = (unsigned)(e[0x2C] << 8 | e[0x2D]);
    CHECK(phentsize == 32u && phnum == COUNT(segments) && phoff + phnum * phentsize <= sizeof(irq_fixture));
    for (unsigned s = 0; s < COUNT(segments); ++s) {
        const unsigned char *ph = 0;
        for (unsigned i = 0; i < phnum; ++i)
            if (get32(e + phoff + i * phentsize + 8) == segments[s].address) ph = e + phoff + i * phentsize;
        CHECK(ph != 0 && get32(ph) == 1u); /* PT_LOAD */
        const uint32_t offset = get32(ph + 4), filesz = get32(ph + 16), memsz = get32(ph + 20), flags = get32(ph + 24);
        CHECK(flags == segments[s].flags && filesz <= memsz && (uint64_t)offset + filesz <= sizeof(irq_fixture));
        if (strcmp(segments[s].name, "text") == 0) CHECK(filesz == memsz && memsz > 0u && memsz <= 0x1000u);
        else CHECK(filesz == segments[s].filesz && memsz == segments[s].memsz);
        if (strcmp(segments[s].name, "vec_ext") == 0) CHECK(segments[s].address == VEC_EXT && get32(e + offset) == VEC_EXT_WORD);
        if (strcmp(segments[s].name, "vec_dec") == 0) CHECK(segments[s].address == VEC_DEC && get32(e + offset) == VEC_DEC_WORD);
        if (strcmp(segments[s].name, "isr_tab") == 0) {
            CHECK(filesz == 4u * COUNT(flip_table));
            for (unsigned i = 0; i < COUNT(flip_table); ++i) CHECK(get32(e + offset + 4u * i) == flip_table[i]);
        }
        if (strcmp(segments[s].name, "input") == 0) {
            CHECK(filesz == 4u * (COUNT(v06_palette) + COUNT(v06_row_offset) + 1u));
            for (unsigned i = 0; i < COUNT(v06_palette); ++i) CHECK(get32(e + offset + 4u * i) == v06_palette[i]);
            for (unsigned i = 0; i < COUNT(v06_row_offset); ++i)
                CHECK(get32(e + offset + 4u * (COUNT(v06_palette) + i)) == v06_row_offset[i]);
            CHECK(get32(e + offset + 4u * (COUNT(v06_palette) + COUNT(v06_row_offset))) == ARM_WORD);
        }
    }
    /* The machine starts at the entry, and the table the guest indexes is loaded where the segment map says. */
    gc_machine *m = NULL;
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_ELF};
    gc_registers regs;
    uint8_t table[4u * COUNT(flip_table)];
    CHECK(gc_create_homebrew_ex(&options, irq_fixture, sizeof(irq_fixture), &m) == GC_OK);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.pc == ENTRY);
    CHECK(gc_read_memory(m, segments[3].address, table, sizeof(table)) == GC_OK);
    for (unsigned i = 0; i < COUNT(flip_table); ++i) CHECK(get32(table + 4u * i) == flip_table[i]);
    gc_destroy(m);
    return 0;
}

static int irq_guest_pixels(void) {
    RUN(ensure_irq());
    CHECK(!irq_nominal.mm.found);
    CHECK(irq_nominal.digest == FNV_TOTAL); /* all nineteen fields, field 19 included, equal the v0.6 digest */
    CHECK(irq_nominal.mailbox[0] == FRAMES && irq_nominal.mailbox[1] == 0u);
    /* The handler counters of the guest and the inspector at the window end. The external-entry word of the mailbox counts the
     * deliveries the handler finished; the last delivery of the window is taken but not yet counted, so the mailbox word equals
     * the VI count and the inspector holds one more (guest_ext_entries). */
    CHECK(irq_nominal.mailbox[20] == GUEST_VI_ENTRIES && irq_nominal.mailbox[21] == GUEST_SI_ENTRIES);
    CHECK(irq_nominal.mailbox[22] == GUEST_DEC_ENTRIES && irq_nominal.mailbox[23] == GUEST_SPURIOUS_ENTRIES);
    CHECK(irq_nominal.mailbox[24] == irq_nominal.mailbox[20] + irq_nominal.mailbox[21] + irq_nominal.mailbox[23]);
    CHECK(irq_nominal.mailbox[25] == GUEST_FRAME_WORD);
    CHECK(irq_nominal.end.taken_external == GUEST_EXT_ENTRIES && irq_nominal.end.taken_decrementer == GUEST_DEC_ENTRIES);
    /* The guest's PI mask is the full mask or the mask after the constant acknowledge store; the window ends in the second. */
    /* The PI mask is the full mask or the mask after the guest's constant acknowledge store; the window ends in the second. */
    CHECK(irq_nominal.end.pi_intmr == PI_MASK_ON || irq_nominal.end.pi_intmr == PI_ACK_SI_MASK);
    CHECK(irq_nominal.end.dec <= DEC_ARM_GUEST && irq_nominal.end.dec != INT_STATE_RESET_DEC);
    CHECK(irq_nominal.end.struct_size == sizeof(irq_nominal.end) && irq_nominal.end.flags == 0 && irq_nominal.end.reserved == 0);
    return 0;
}

static int irq_guest_rumble(void) {
    RUN(ensure_irq());
    CHECK(!irq_nominal.mm.found);
    CHECK(irq_nominal.rumble_digest == FNV_RUMBLE_TOTAL);
    return 0;
}

/* Equality is between two real runs and the independent literal: the interrupt-driven guest and the polling v0.6 SI guest
 * produce the same pixel and rumble digests, and both equal the v0.6 literals. */
static int irq_guest_cross_guest_equal(void) {
    RUN(ensure_irq());
    RUN(ensure_si());
    CHECK(!si_nominal.mm.found && !irq_nominal.mm.found);
    CHECK(si_nominal.digest == FNV_TOTAL && si_nominal.rumble_digest == FNV_RUMBLE_TOTAL);
    CHECK(irq_nominal.digest == si_nominal.digest && irq_nominal.rumble_digest == si_nominal.rumble_digest);
    CHECK(CAPABILITIES_SI == 7735u);
    return 0;
}

/* Call partitions of one instruction (interrupt entry and every line event fall on call boundaries), the nominal 4096 and an
 * odd size give byte-identical pixel digests, rumble digests and inspector state. */
static int irq_guest_split_invariance(void) {
    static const uint32_t budgets[] = {1u, NOMINAL_BUDGET, 3331u};
    RUN(ensure_irq());
    for (unsigned i = 0; i < COUNT(budgets); ++i) {
        struct outcome again;
        const struct config cfg = {irq_fixture, sizeof(irq_fixture), GC_PROFILE_HOMEBREW_INT, MAILBOX_WORDS_INT, POLICY_FIXED, budgets[i], 0};
        RUN(run_guest(&cfg, &again));
        CHECK(!again.mm.found);
        CHECK(again.digest == irq_nominal.digest && again.rumble_digest == irq_nominal.rumble_digest);
        CHECK(memcmp(&again.end, &irq_nominal.end, sizeof(again.end)) == 0);
        CHECK(memcmp(again.mailbox, irq_nominal.mailbox, sizeof(again.mailbox)) == 0);
    }
    return 0;
}

/* ---- hand-assembled controls (the starved ISR and the wrong profile) ----------------------------------------------- */

static size_t dol_image(const row *mn, const row *ext, uint8_t *bytes) {
    size_t off = 256;
    memset(bytes, 0, IMAGE_BYTES);
    put32(bytes, 256); put32(bytes + 0x48, ENTRY); put32(bytes + 0x90, (uint32_t)mn->n * 4);
    for (size_t i = 0; i < mn->n; ++i) put32(bytes + off + 4 * i, mn->words[i]);
    off += mn->n * 4;
    if (ext) {
        put32(bytes + 0x04, (uint32_t)off); put32(bytes + 0x4c, VEC_EXT); put32(bytes + 0x94, (uint32_t)ext->n * 4);
        for (size_t i = 0; i < ext->n; ++i) put32(bytes + off + 4 * i, ext->words[i]);
        off += ext->n * 4;
    }
    put32(bytes + 0xe0, ENTRY);
    return off;
}

/* A starved ISR: the handler never acknowledges its source, so the delivery repeats; the run stops at the retire budget of the
 * oracle with the oracle's exact entry count and no stop status other than the budget. */
static int starved_control(void) {
    uint8_t bytes[IMAGE_BYTES];
    gc_machine *m = NULL;
    gc_interrupt_state state;
    const size_t size = dol_image(&R_IRQ_GUEST_STARVED_MAIN, &R_IRQ_GUEST_STARVED_HANDLER, bytes);
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&options, bytes, size, &m) == GC_OK);
    for (uint32_t done = 0; done < K_SC_STARVED_ISR_RETIRED;) {
        uint32_t n = K_SC_STARVED_ISR_RETIRED - done;
        gc_progress pr;
        if (n > GC_MAX_BUDGET) n = GC_MAX_BUDGET;
        memset(&pr, 0, sizeof(pr));
        CHECK(gc_advance(m, n, &pr) == GC_OK && pr.retired == n && pr.stop == GC_BUDGET_EXHAUSTED);
        done += n;
    }
    memset(&state, 0, sizeof(state));
    state.struct_size = (uint32_t)sizeof(state);
    CHECK(gc_read_interrupt_state(m, &state) == GC_OK);
    CHECK(state.taken_external == K_SC_STARVED_ISR_EXT && state.taken_decrementer == 0u);
    gc_destroy(m);
    return 0;
}

/* The same words on a profile without the interrupt capability: the mtmsr is refused at the oracle's index, repeated calls
 * refuse again at once with the registers unchanged, and the inspector read refuses with unchanged output. */
static int wrong_profile_control(void) {
    uint8_t bytes[IMAGE_BYTES];
    gc_machine *m = NULL;
    gc_progress pr;
    gc_registers now, again;
    gc_interrupt_state state, kept;
    const size_t size = dol_image(&R_IRQ_GUEST_WRONG_PROFILE_MAIN, NULL, bytes);
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_SI, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&options, bytes, size, &m) == GC_OK);
    CHECK(gc_advance(m, (uint32_t)R_IRQ_GUEST_WRONG_PROFILE_MAIN.n, &pr) == GC_OK);
    CHECK(pr.stop == GC_UNSUPPORTED && pr.retired == K_SC_WRONG_PROFILE_REFUSED_AT && pr.pc == K_SC_WRONG_PROFILE_PC);
    CHECK(gc_read_registers(m, &now) == GC_OK && now.pc == K_SC_WRONG_PROFILE_PC);
    CHECK(gc_advance(m, 4, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0u);
    CHECK(gc_read_registers(m, &again) == GC_OK && memcmp(&now, &again, sizeof(now)) == 0);
    memset(&state, 0xA5, sizeof(state));
    state.struct_size = (uint32_t)sizeof(state);
    kept = state;
    CHECK(gc_read_interrupt_state(m, &state) == GC_UNSUPPORTED_CAPABILITY && memcmp(&state, &kept, sizeof(state)) == 0);
    gc_destroy(m);
    return 0;
}

static int irq_guest_controls(void) {
    RUN(starved_control());
    RUN(wrong_profile_control());
    /* Both planted errors are detected in process; the unplanted runs find nothing (the shared nominal run). */
    {
        struct outcome planted;
        const struct config cfg = {irq_fixture, sizeof(irq_fixture), GC_PROFILE_HOMEBREW_INT, MAILBOX_WORDS_INT, POLICY_NOMINAL, 0, 1};
        RUN(ensure_irq());
        CHECK(!irq_nominal.mm.found);
        RUN(run_guest(&cfg, &planted));
        CHECK(planted.mm.found && strcmp(planted.mm.kind, "raw") == 0 && planted.mm.field == 3u && planted.mm.offset == 0u);
    }
    {
        struct outcome wrong;
        const struct config cfg = {irq_fixture, sizeof(irq_fixture), GC_PROFILE_HOMEBREW_INT, MAILBOX_WORDS_INT, POLICY_WRONG, 0, 0};
        RUN(run_guest(&cfg, &wrong));
        CHECK(wrong.mm.found && strcmp(wrong.mm.kind, "rumble") == 0 && wrong.mm.field == WRONG_FIRST_SERIAL_RUMBLE);
        CHECK(wrong.mm.port == WRONG_SET_PORT);
    }
    return 0;
}

/* ---- the two planted-error controls --------------------------------------------------------------------------- */

/* A planted wrong expected byte: the first difference is reported with literal-derived values only. */
static int control_wrong_byte(struct mismatch *mm) {
    struct outcome out;
    const struct config cfg = {irq_fixture, sizeof(irq_fixture), GC_PROFILE_HOMEBREW_INT, MAILBOX_WORDS_INT, POLICY_NOMINAL, 0, 1};
    RUN(run_guest(&cfg, &out));
    *mm = out.mm;
    return 0;
}

/* A wrong partition split: the one late set lands after the call that holds its tick and the rumble differs. */
static int control_wrong_split(struct mismatch *mm) {
    struct outcome out;
    const struct config cfg = {irq_fixture, sizeof(irq_fixture), GC_PROFILE_HOMEBREW_INT, MAILBOX_WORDS_INT, POLICY_WRONG, 0, 0};
    RUN(run_guest(&cfg, &out));
    *mm = out.mm;
    return 0;
}

static const struct { const char *option, *tag; int (*run)(struct mismatch *); } controls[2] = {
    {"--wrong-byte", "EXPECTED_IRQ_GUEST_WRONG_BYTE", control_wrong_byte},
    {"--wrong-split", "EXPECTED_IRQ_GUEST_WRONG_SPLIT", control_wrong_split},
};

static int control_mode(unsigned which) {
    struct mismatch mm;
    memset(&mm, 0, sizeof(mm));
    active = controls[which].option;
    if (controls[which].run(&mm) || !mm.found) return 1;
    fprintf(stderr, "%s kind=%s field=%u port=%u offset=%llu observed=%llu expected=%llu\n", controls[which].tag, mm.kind, mm.field,
            mm.port, mm.offset, mm.observed, mm.expected);
    return 42;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"irq_guest_layout", irq_guest_layout},
        {"irq_guest_pixels", irq_guest_pixels},
        {"irq_guest_rumble", irq_guest_rumble},
        {"irq_guest_cross_guest_equal", irq_guest_cross_guest_equal},
        {"irq_guest_split_invariance", irq_guest_split_invariance},
        {"irq_guest_controls", irq_guest_controls},
    };
    if (argc == 2) {
        for (unsigned i = 0; i < COUNT(controls); ++i)
            if (strcmp(argv[1], controls[i].option) == 0) return control_mode(i);
    }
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
        const int rc = tests[i].run();
        if (rc || !checks) failed = 1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}", i ? "," : "", active, checks, rc ? "failed" : "passed");
    }
    puts("]}");
    return failed;
}
