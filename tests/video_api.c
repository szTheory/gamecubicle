/* VI-03, FRAME-01 and FRAME-02 public-API checks for the field-end latch and the raw frame API of the
 * homebrew-vi-1 profile.
 *
 * Most programs are hand-assembled words wrapped in an in-test DOL image and created through
 * gc_create_homebrew_ex; the video_guest_oracle case instead runs the original compiled guest from
 * the generated vi_fixture.h header, which is built offline from the admitted product without
 * invoking the producer. The encoder macros follow the PowerPC field layouts and share nothing with
 * src/machine.c. Ticks are model ticks of retired work, never hardware cycles; the latch is a
 * field-end snapshot, not tear-accurate, and no timing accuracy, color calibration or GX/EFB
 * behavior is claimed.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the
 * word ref, a colon and an id, with one tag per id. tools/video_reference.py derives every tagged
 * value from the NTSC broadcast standard (exact rationals), the PowerPC instruction field layouts,
 * the documented VI register layouts and the project's polled-timing and geometry rules, never from
 * emulator output; it shares no code with src/ and never runs the emulator. When a derived value
 * and a literal disagree, find which one is wrong from those sources; do not edit either side to
 * match the other. The two command lines are
 *
 *     python3 -I tools/video_reference.py --check tests/video_api.c
 *     python3 -I tools/video_reference.py --self-test
 */
#include "gamecubicle/gamecubicle.h"
#include "vi_fixture.h"
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)

/* Closed forms of the NTSC field and the tracer picture (project-defined polled timing, model ticks):
 * a field is 525 half-lines of 429 sample periods of 36 ticks, 3 ticks retire per instruction, and the
 * picture is 40 words per line of 16 samples by 240 active lines of 2 bytes per sample. */
#define FIELD_RETIRED UINT64_C(2702700) /* ref:vid_field_retired */
#define FIELD_TICKS UINT64_C(8108100) /* ref:vid_field_ticks */
#define FIELD2_TICKS UINT64_C(16216200) /* ref:vid_field2_ticks */
#define PIC_WIDTH 640u /* ref:vid_width */
#define PIC_HEIGHT 240u /* ref:vid_height */
#define ROW_BYTES 1280u /* ref:vid_row_bytes */
#define FRAME_BYTES 307200u /* ref:vid_frame_bytes */

static unsigned checks;
static const char *active = "video";

/* Instruction encoders: primary opcode in bits 0-5, the standard D, B, I and XFX layouts. */
#define OP_D(op, rt, ra, imm) (((uint32_t)(op) << 26) | ((uint32_t)(rt) << 21) | \
                               ((uint32_t)(ra) << 16) | ((uint32_t)(imm) & UINT32_C(0xffff)))
#define LIS(rt, imm) OP_D(15, rt, 0, imm)
#define ORI(ra, rs, imm) OP_D(24, rs, ra, imm)
#define ADDI(rt, ra, imm) OP_D(14, rt, ra, imm)
#define STH(rs, ra, d) OP_D(44, rs, ra, d)
#define STWU(rs, ra, d) OP_D(37, rs, ra, d)
#define BC(bo, bi, disp) ((UINT32_C(16) << 26) | ((uint32_t)(bo) << 21) | ((uint32_t)(bi) << 16) | \
                          ((uint32_t)(disp) & UINT32_C(0xfffc)))
#define BDNZ(disp) BC(16, 0, disp)
#define B(disp) ((UINT32_C(18) << 26) | ((uint32_t)(disp) & UINT32_C(0x03fffffc)))
#define XFX(xo, rt, spr) ((UINT32_C(31) << 26) | ((uint32_t)(rt) << 21) | \
                          (((uint32_t)(spr) & 31u) << 16) | (((uint32_t)(spr) >> 5) << 11) | \
                          ((uint32_t)(xo) << 1))
#define MTSPR(spr, rs) XFX(467, rs, spr)
#define MTCTR(rs) MTSPR(9, rs)
/* Load a 32-bit constant: two words (lis, ori), usable inside a word-array initializer. */
#define LADDR(rt, a) LIS(rt, (a) >> 16), ORI(rt, rt, (a) & UINT32_C(0xffff))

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

/* A video output pre-filled with a pattern, so any write is visible byte for byte; struct_size is set
 * as a caller would. */
static void poison_info(gc_video_info *info) {
    memset(info, 0xa5, sizeof(*info));
    info->struct_size = (uint32_t)sizeof(*info);
}

/* The configuration of the tracer guest: the top and bottom left bases at physical 0x00100000 and
 * 0x00100500, picture stride register 0x2850 (40 words per line, source step 80 x 32 bytes) and DCR
 * enable. The program also fills the 320 words (one 1,280-byte row) at the top-field base with the
 * packed sample bytes 0x10 0x80 0x10 0x80, then idles. */
static const uint32_t tracer_words[] = {
    LADDR(4, 0xCC002000),
    ADDI(5, 0, 0x0010), ADDI(6, 0, 0x0000), ADDI(7, 0, 0x0500 /* ref:vid_tracer_bottom_lo */),
    ADDI(8, 0, 0x2850 /* ref:vid_tracer_stride */), ADDI(9, 0, 0x0001),
    STH(5, 4, 0x1C), STH(6, 4, 0x1E), STH(5, 4, 0x24), STH(7, 4, 0x26), STH(8, 4, 0x48), STH(9, 4, 0x02),
    LADDR(10, 0x800FFFFC), LADDR(11, 0x10801080), ADDI(12, 0, 320), MTCTR(12),
    STWU(11, 10, 4), BDNZ(-4), B(0),
};

/* Advance in calls of 4096 retired instructions, querying after every call, until the field serial
 * differs from the one given. Before the first field end both calls must report GC_NO_FRAME and leave
 * the poisoned info untouched. total counts retirements; *info receives the new frame description. */
static int advance_to_next_field(gc_machine *m, uint64_t previous, uint64_t *total, gc_video_info *info) {
    gc_progress p;
    uint8_t scratch[16];
    for (unsigned guard = 0; guard < 2000; ++guard) {
        CHECK(gc_advance(m, 4096, &p) == GC_OK && p.retired == 4096 && p.stop == GC_BUDGET_EXHAUSTED);
        *total += p.retired;
        poison_info(info);
        const gc_status status = gc_query_video(m, info);
        if (status == GC_NO_FRAME) {
            gc_video_info untouched;
            poison_info(&untouched);
            CHECK(previous == 0 && memcmp(info, &untouched, sizeof(untouched)) == 0);
            CHECK(gc_read_video(m, info, scratch, sizeof(scratch)) == GC_NO_FRAME);
            CHECK(memcmp(info, &untouched, sizeof(untouched)) == 0);
            continue;
        }
        CHECK(status == GC_OK);
        if (info->field_serial != previous) return 0;
    }
    CHECK(0);
    return 1;
}

/* VI-03 and FRAME-01 (tracer): a hand-assembled guest programs the picture registers and draws one
 * row; the first field end latches the top field and the next latches the bottom field, each read
 * back through both calls with the closed-form serial, parity, latch tick and geometry. */
static int video_geometry(void) {
    gc_machine *m = NULL;
    gc_video_info info;
    uint64_t total = 0;
    const size_t cap = FRAME_BYTES + 64u;
    uint8_t *buf = malloc(cap);
    CHECK(buf != NULL);
    CHECK(build_ex(tracer_words, COUNT(tracer_words), GC_PROFILE_HOMEBREW_VI, &m));

    /* Before the first field end nothing is latched; the first call that crosses it latches the field. */
    RUN(advance_to_next_field(m, 0, &total, &info));
    CHECK(total >= FIELD_RETIRED && total - 4096u < FIELD_RETIRED);
    CHECK(info.struct_size == sizeof(gc_video_info) && info.flags == 0 && info.format == GC_VIDEO_YUYV422);
    CHECK(info.width == PIC_WIDTH && info.height == PIC_HEIGHT);
    CHECK(info.stride_bytes == ROW_BYTES && info.required_bytes == FRAME_BYTES);
    CHECK(info.parity == 0 && info.field_serial == 1u);
    CHECK(info.latch_tick == FIELD_TICKS);

    /* The read copies exactly the latched bytes: one drawn row, then zeros, and the tail is untouched. */
    memset(buf, 0xa5, cap);
    poison_info(&info);
    CHECK(gc_read_video(m, &info, buf, cap) == GC_OK);
    CHECK(info.flags == 0 && info.required_bytes == FRAME_BYTES && info.field_serial == 1u && info.parity == 0);
    CHECK(info.latch_tick == FIELD_TICKS);
    for (size_t i = 0; i < ROW_BYTES; ++i) CHECK(buf[i] == ((i & 1u) ? 0x80 : 0x10));
    for (size_t i = ROW_BYTES; i < FRAME_BYTES; ++i) CHECK(buf[i] == 0);
    for (size_t i = FRAME_BYTES; i < cap; ++i) CHECK(buf[i] == 0xa5);

    /* The next field end latches the bottom field: base 0x00100500 holds no drawn row, so every byte is
     * zero, and the frame is not blank. */
    RUN(advance_to_next_field(m, 1, &total, &info));
    CHECK(total >= 2u * FIELD_RETIRED && total - 4096u < 2u * FIELD_RETIRED);
    CHECK(info.flags == 0 && info.width == PIC_WIDTH && info.height == PIC_HEIGHT && info.required_bytes == FRAME_BYTES);
    CHECK(info.parity == 1u && info.field_serial == 2u);
    CHECK(info.latch_tick == FIELD2_TICKS);
    memset(buf, 0xa5, cap);
    CHECK(gc_read_video(m, &info, buf, FRAME_BYTES) == GC_OK && info.field_serial == 2u);
    for (size_t i = 0; i < FRAME_BYTES; ++i) CHECK(buf[i] == 0);
    CHECK(buf[FRAME_BYTES] == 0xa5);

    gc_destroy(m);
    free(buf);
    return 0;
}

/* Per-profile capability sums of the three profiles; only the windowed profile gains the video bit. */
#define CAPS_SYNTHETIC 7u /* ref:vid_caps_synthetic */
#define CAPS_FLAT 1543u /* ref:vid_caps_flat */
#define CAPS_VI 7719u /* ref:vid_caps_vi */

/* What a caller can observe of a machine without advancing it: registers, CTR, LR and, where the
 * profile has a model clock, the tick count. */
struct observed {
    gc_registers registers;
    gc_control_registers lr;
    gc_count_registers ctr;
    int timed;
    uint64_t ticks;
    int has_window;
    uint8_t window[64];
};

static int observe(const gc_machine *m, struct observed *o) {
    memset(o, 0, sizeof(*o));
    CHECK(gc_read_registers(m, &o->registers) == GC_OK);
    CHECK(gc_read_control_registers(m, &o->lr) == GC_OK);
    CHECK(gc_read_count_registers(m, &o->ctr) == GC_OK);
    gc_guest_time t;
    memset(&t, 0, sizeof(t)); t.struct_size = (uint32_t)sizeof(t);
    if (gc_read_guest_time(m, &t) == GC_OK) { o->timed = 1; o->ticks = t.ticks; }
    /* The 64 bytes at the start of the first picture buffer of the tracer guest (a read of RAM). */
    o->has_window = gc_read_memory(m, UINT32_C(0x80100000), o->window, sizeof(o->window)) == GC_OK;
    return 0;
}

static int observed_equal(const struct observed *a, const struct observed *b) {
    return memcmp(&a->registers, &b->registers, sizeof(a->registers)) == 0 && a->lr.lr == b->lr.lr &&
           a->ctr.ctr == b->ctr.ctr && a->timed == b->timed && a->ticks == b->ticks &&
           a->has_window == b->has_window && memcmp(a->window, b->window, sizeof(a->window)) == 0;
}

/* One refusal: both calls with the given arguments return the expected status and leave the poisoned
 * info, the poisoned 64-byte buffer and the machine exactly as they were. */
static int refused(const gc_machine *m, gc_machine *state_machine, int null_machine, int null_info,
                   uint32_t struct_size, gc_status expected) {
    gc_video_info info, info_copy;
    uint8_t buf[64], buf_copy[64];
    struct observed before, after;
    for (unsigned which = 0; which < 2; ++which) {
        poison_info(&info); info.struct_size = struct_size;
        memset(buf, 0xa5, sizeof(buf));
        info_copy = info; memcpy(buf_copy, buf, sizeof(buf));
        RUN(observe(state_machine, &before));
        const gc_machine *target = null_machine ? NULL : m;
        gc_video_info *info_arg = null_info ? NULL : &info;
        const gc_status status = which ? gc_read_video(target, info_arg, buf, sizeof(buf))
                                       : gc_query_video(target, info_arg);
        CHECK(status == expected);
        CHECK(memcmp(&info, &info_copy, sizeof(info)) == 0 && memcmp(buf, buf_copy, sizeof(buf)) == 0);
        RUN(observe(state_machine, &after));
        CHECK(observed_equal(&before, &after));
    }
    return 0;
}

/* FRAME-01 and FRAME-02: the published layout and status values, the static per-profile capability,
 * and the refusal order of the first two steps. A capability refusal precedes the size check, so
 * struct_size 0 on the profiles without video is GC_UNSUPPORTED_CAPABILITY, not GC_INVALID_ARGUMENT. */
static int video_layout_caps(void) {
    _Static_assert(sizeof(gc_video_info) == 48 /* ref:vid_struct_size */, "public video-info layout changed");
    _Static_assert(offsetof(gc_video_info, field_serial) == 32 /* ref:vid_off_serial */ &&
                   offsetof(gc_video_info, latch_tick) == 40 /* ref:vid_off_tick */, "public video-info offsets changed");
    _Static_assert(GC_UNSUPPORTED_CONTENT == 5 /* ref:vid_status_unsupported */ && GC_BUFFER_TOO_SMALL == 6 /* ref:vid_status_too_small */ &&
                   GC_NO_FRAME == 7 /* ref:vid_status_no_frame */, "public status values changed");
    _Static_assert(GC_CAP_VIDEO == 32 /* ref:vid_cap_video */ && GC_VIDEO_BLANK == 1 /* ref:vid_flag_blank */ &&
                   GC_VIDEO_YUYV422 == 1 /* ref:vid_format_yuyv */, "public video constants changed");
    gc_machine *vi = NULL, *flat = NULL, *syn = NULL;
    uint32_t caps = 0;
    const uint32_t idle[] = {B(0)};
    uint8_t image[4];
    put(image, idle[0]);
    CHECK(build_ex(idle, COUNT(idle), GC_PROFILE_HOMEBREW_VI, &vi));
    CHECK(build_ex(idle, COUNT(idle), GC_PROFILE_HOMEBREW, &flat));
    CHECK(gc_create(image, sizeof(image), &syn) == GC_OK);

    CHECK(gc_query_capabilities(vi, &caps) == GC_OK && caps == CAPS_VI && (caps & GC_CAP_VIDEO));
    CHECK(gc_require_capabilities(vi, GC_CAP_VIDEO) == GC_OK && gc_require_capabilities(vi, CAPS_VI) == GC_OK);
    CHECK(gc_query_capabilities(flat, &caps) == GC_OK && caps == CAPS_FLAT && !(caps & GC_CAP_VIDEO));
    CHECK(gc_require_capabilities(flat, GC_CAP_VIDEO) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_query_capabilities(syn, &caps) == GC_OK && caps == CAPS_SYNTHETIC && !(caps & GC_CAP_VIDEO));
    CHECK(gc_require_capabilities(syn, GC_CAP_VIDEO) == GC_UNSUPPORTED_CAPABILITY);

    /* NULL machine or NULL info is invalid on every profile, before the capability is looked at. */
    gc_machine *machines[] = {vi, flat, syn};
    for (size_t i = 0; i < COUNT(machines); ++i) {
        RUN(refused(machines[i], machines[i], 0, 1, (uint32_t)sizeof(gc_video_info), GC_INVALID_ARGUMENT));
        RUN(refused(machines[i], machines[i], 0, 1, 0, GC_INVALID_ARGUMENT));
        RUN(refused(NULL, machines[i], 1, 0, (uint32_t)sizeof(gc_video_info), GC_INVALID_ARGUMENT));
        RUN(refused(NULL, machines[i], 1, 1, 0, GC_INVALID_ARGUMENT));
    }
    /* Without the capability every size, correct or not, is a capability refusal. */
    const uint32_t sizes[] = {0, 1, 47, 48, 49, UINT32_MAX};
    for (size_t i = 0; i < COUNT(sizes); ++i) {
        RUN(refused(flat, flat, 0, 0, sizes[i], GC_UNSUPPORTED_CAPABILITY));
        RUN(refused(syn, syn, 0, 0, sizes[i], GC_UNSUPPORTED_CAPABILITY));
    }
    /* With it, a wrong size is invalid and a right size before any field end is GC_NO_FRAME. */
    for (size_t i = 0; i < COUNT(sizes); ++i)
        RUN(refused(vi, vi, 0, 0, sizes[i], sizes[i] == 48u ? GC_NO_FRAME : GC_INVALID_ARGUMENT));

    gc_destroy(vi); gc_destroy(flat); gc_destroy(syn);
    return 0;
}

/* The caller buffer of the argument matrix: the tracer frame and 64 guard bytes. */
#define ARG_BUF (FRAME_BYTES + 64u)

/* One argument combination of gc_query_video (read 0) or gc_read_video (read 1): which arguments are NULL,
 * the struct_size the caller set, whether a 0xa5-filled buffer is passed, the capacity and the status the
 * fixed validation order must return. */
struct arg_row { int read, null_machine, null_info; uint32_t size; int buffer; size_t cap; gc_status expected; };

/* Run one combination against machine m, whose latched frame (if any) is frame with the bytes frame_bytes.
 * Info is written by GC_OK (both calls) and by GC_BUFFER_TOO_SMALL (read only); every other status leaves
 * the 0xa5 info, the 0xa5 buffer and the machine exactly as they were, and GC_BUFFER_TOO_SMALL writes no
 * pixel. A success writes exactly required_bytes bytes and leaves the guard tail untouched. */
static int arg_row(gc_machine *m, const struct arg_row *row, const gc_video_info *frame, const uint8_t *frame_bytes) {
    gc_video_info info, before_info;
    struct observed before, after;
    uint8_t *buf = row->buffer ? malloc(ARG_BUF) : NULL;
    CHECK(!row->buffer || buf != NULL);
    if (buf) memset(buf, 0xa5, ARG_BUF);
    poison_info(&info);
    info.struct_size = row->size;
    before_info = info;
    RUN(observe(m, &before));
    const gc_machine *target = row->null_machine ? NULL : m;
    gc_video_info *info_arg = row->null_info ? NULL : &info;
    const gc_status status = row->read ? gc_read_video(target, info_arg, buf, row->cap)
                                       : gc_query_video(target, info_arg);
    CHECK(status == row->expected);
    const int writes = status == GC_OK || (row->read && status == GC_BUFFER_TOO_SMALL);
    if (writes) CHECK(frame != NULL && memcmp(&info, frame, sizeof(info)) == 0);
    else CHECK(memcmp(&info, &before_info, sizeof(info)) == 0);
    if (buf) {
        const size_t written = (row->read && status == GC_OK) ? frame->required_bytes : 0;
        for (size_t i = 0; i < written; ++i) CHECK(buf[i] == frame_bytes[i]);
        for (size_t i = written; i < ARG_BUF; ++i) CHECK(buf[i] == 0xa5);
    }
    RUN(observe(m, &after));
    CHECK(observed_equal(&before, &after));
    free(buf);
    return 0;
}

/* The whole validation-order table for one machine state: with the tracer frame latched (framed) or before
 * any field end. NULL machine or info and a wrong struct_size are invalid in both states (the wrong size
 * before the frame state is looked at); with the right size the state decides, and before the first field
 * end GC_NO_FRAME wins over every buffer rule, including a NULL buffer with a nonzero capacity. */
static int arg_matrix(gc_machine *m, int framed, const gc_video_info *frame, const uint8_t *bytes) {
    const uint32_t good = (uint32_t)sizeof(gc_video_info);
    const uint32_t sizes[] = {0, good - 1u, good + 1u, 2u * good, UINT32_MAX};
    for (int read = 0; read < 2; ++read) {
        const struct arg_row nulls[] = {
            {read, 1, 0, good, 1, 64, GC_INVALID_ARGUMENT}, {read, 0, 1, good, 1, 64, GC_INVALID_ARGUMENT},
            {read, 1, 1, good, 1, 64, GC_INVALID_ARGUMENT}, {read, 1, 0, 0, 1, 64, GC_INVALID_ARGUMENT},
            {read, 0, 1, 0, 0, 0, GC_INVALID_ARGUMENT},
        };
        for (size_t i = 0; i < COUNT(nulls); ++i) RUN(arg_row(m, &nulls[i], frame, bytes));
        for (size_t i = 0; i < COUNT(sizes); ++i) {
            const struct arg_row wrong = {read, 0, 0, sizes[i], 1, ARG_BUF, GC_INVALID_ARGUMENT};
            RUN(arg_row(m, &wrong, frame, bytes));
        }
    }
    if (!framed) {
        const struct arg_row none[] = {
            {0, 0, 0, good, 0, 0, GC_NO_FRAME}, {1, 0, 0, good, 1, ARG_BUF, GC_NO_FRAME},
            {1, 0, 0, good, 0, 0, GC_NO_FRAME}, {1, 0, 0, good, 0, 64, GC_NO_FRAME},
            {1, 0, 0, good, 1, 0, GC_NO_FRAME}, {1, 0, 0, good, 1, FRAME_BYTES - 1u, GC_NO_FRAME},
        };
        for (size_t i = 0; i < COUNT(none); ++i) RUN(arg_row(m, &none[i], frame, bytes));
        return 0;
    }
    const struct arg_row ok[] = {
        {0, 0, 0, good, 0, 0, GC_OK},
        {1, 0, 0, good, 0, 1, GC_INVALID_ARGUMENT}, {1, 0, 0, good, 0, 64, GC_INVALID_ARGUMENT},
        {1, 0, 0, good, 0, FRAME_BYTES, GC_INVALID_ARGUMENT}, {1, 0, 0, good, 0, ARG_BUF, GC_INVALID_ARGUMENT},
        {1, 0, 0, good, 0, 0, GC_BUFFER_TOO_SMALL}, {1, 0, 0, good, 1, 0, GC_BUFFER_TOO_SMALL},
        {1, 0, 0, good, 1, 1, GC_BUFFER_TOO_SMALL}, {1, 0, 0, good, 1, FRAME_BYTES - 1u, GC_BUFFER_TOO_SMALL},
        {1, 0, 0, good, 1, FRAME_BYTES, GC_OK}, {1, 0, 0, good, 1, ARG_BUF, GC_OK},
    };
    for (size_t i = 0; i < COUNT(ok); ++i) RUN(arg_row(m, &ok[i], frame, bytes));
    return 0;
}

/* FRAME-01: the fixed validation order and the refusal postconditions, over every argument combination
 * before the first field end, with a latched frame and with a latched zero-size blank (which reads with a
 * NULL buffer and capacity 0). */
static int video_arg_order(void) {
    gc_machine *m = NULL, *blank = NULL;
    gc_video_info frame, blank_info;
    uint64_t total = 0;
    uint8_t *bytes = malloc(ARG_BUF);
    CHECK(bytes != NULL);
    CHECK(build_ex(tracer_words, COUNT(tracer_words), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(arg_matrix(m, 0, NULL, NULL));
    RUN(advance_to_next_field(m, 0, &total, &frame));
    CHECK(frame.required_bytes == FRAME_BYTES && frame.field_serial == 1u);
    memset(bytes, 0xa5, ARG_BUF);
    CHECK(gc_read_video(m, &frame, bytes, FRAME_BYTES) == GC_OK);
    RUN(arg_matrix(m, 1, &frame, bytes));

    /* A display-disabled guest latches zero-size blanks: success with no buffer, and no byte is written. */
    const uint32_t idle[] = {B(0)};
    const uint32_t good = (uint32_t)sizeof(gc_video_info);
    CHECK(build_ex(idle, COUNT(idle), GC_PROFILE_HOMEBREW_VI, &blank));
    total = 0;
    RUN(advance_to_next_field(blank, 0, &total, &blank_info));
    CHECK(blank_info.flags == GC_VIDEO_BLANK && blank_info.format == GC_VIDEO_YUYV422);
    CHECK(blank_info.width == 0 && blank_info.height == 0 && blank_info.stride_bytes == 0 && blank_info.required_bytes == 0);
    const struct arg_row zero[] = {
        {0, 0, 0, good, 0, 0, GC_OK}, {1, 0, 0, good, 0, 0, GC_OK}, {1, 0, 0, good, 1, 64, GC_OK},
        {1, 0, 0, good, 1, 0, GC_OK}, {1, 0, 0, good, 0, 64, GC_INVALID_ARGUMENT},
    };
    for (size_t i = 0; i < COUNT(zero); ++i) RUN(arg_row(blank, &zero[i], &blank_info, NULL));

    gc_destroy(m);
    gc_destroy(blank);
    free(bytes);
    return 0;
}

/* Read the latched tracer frame (exactly FRAME_BYTES) with its info. */
static int read_frame(gc_machine *m, gc_video_info *info, uint8_t *bytes) {
    poison_info(info);
    CHECK(gc_read_video(m, info, bytes, FRAME_BYTES) == GC_OK);
    return 0;
}

/* Advance to the next field serial, then read that frame and check both calls agree. */
static int next_frame(gc_machine *m, uint64_t previous, uint64_t *total, gc_video_info *info, uint8_t *bytes) {
    gc_video_info again;
    RUN(advance_to_next_field(m, previous, total, info));
    RUN(read_frame(m, &again, bytes));
    CHECK(memcmp(info, &again, sizeof(again)) == 0);
    return 0;
}

/* The frame is unchanged: same info and same bytes through both calls, read twice. */
static int frame_is(gc_machine *m, const gc_video_info *want, const uint8_t *want_bytes, uint8_t *scratch) {
    gc_video_info info;
    poison_info(&info);
    CHECK(gc_query_video(m, &info) == GC_OK && memcmp(&info, want, sizeof(info)) == 0);
    for (int twice = 0; twice < 2; ++twice) {
        RUN(read_frame(m, &info, scratch));
        CHECK(memcmp(&info, want, sizeof(info)) == 0 && memcmp(scratch, want_bytes, FRAME_BYTES) == 0);
    }
    return 0;
}

/* Both machines advance by the same budgets; a also queries and reads after every call, b never does. */
static int peer_advance(gc_machine *a, gc_machine *b, unsigned calls, uint32_t budget, uint8_t *scratch) {
    gc_progress p;
    gc_video_info info;
    for (unsigned i = 0; i < calls; ++i) {
        CHECK(gc_advance(a, budget, &p) == GC_OK && p.retired == budget);
        CHECK(gc_advance(b, budget, &p) == GC_OK && p.retired == budget);
        poison_info(&info);
        const gc_status status = gc_query_video(a, &info);
        if (status == GC_OK) RUN(read_frame(a, &info, scratch));
        else CHECK(status == GC_NO_FRAME);
    }
    return 0;
}

/* FRAME-01: reset and a successful replacement clear the frame and restart the serial at 1; a failed
 * replacement keeps the frame, the serial and the run; reading twice gives the same bytes; two machines
 * latch independently; and querying or reading never changes a later run. */
static int video_lifecycle(void) {
    gc_machine *m = NULL, *fresh = NULL, *a = NULL, *b = NULL, *other = NULL;
    gc_video_info first, second, third, info, other_info;
    uint64_t total = 0;
    uint8_t *first_bytes = malloc(FRAME_BYTES), *second_bytes = malloc(FRAME_BYTES);
    uint8_t *bytes = malloc(FRAME_BYTES), *scratch = malloc(FRAME_BYTES), *scratch_b = malloc(FRAME_BYTES);
    struct observed before, after, pristine;
    uint8_t image[1024];
    uint32_t variant[COUNT(tracer_words)];
    CHECK(first_bytes && second_bytes && bytes && scratch && scratch_b);
    const size_t image_size = dol_image(tracer_words, COUNT(tracer_words), image);
    CHECK(build_ex(tracer_words, COUNT(tracer_words), GC_PROFILE_HOMEBREW_VI, &m));
    CHECK(build_ex(tracer_words, COUNT(tracer_words), GC_PROFILE_HOMEBREW_VI, &fresh));
    RUN(observe(fresh, &pristine));

    RUN(next_frame(m, 0, &total, &first, first_bytes));
    CHECK(first.field_serial == 1u && first.parity == 0);
    RUN(next_frame(m, 1, &total, &second, second_bytes));
    CHECK(second.field_serial == 2u && second.parity == 1u);
    RUN(frame_is(m, &second, second_bytes, scratch));

    /* A failed replacement of any kind keeps the frame, its serial and the machine, and the run goes on. */
    uint8_t junk[16] = {0};
    RUN(observe(m, &before));
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, junk, sizeof(junk)) == GC_MALFORMED_CONTENT);
    CHECK(gc_load_homebrew(m, GC_CONTENT_ELF, image, image_size) == GC_MALFORMED_CONTENT);
    CHECK(gc_load_homebrew(m, (gc_content_format)7, image, image_size) == GC_UNSUPPORTED_CONTENT);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, NULL, 0) == GC_INVALID_ARGUMENT);
    RUN(observe(m, &after));
    CHECK(observed_equal(&before, &after));
    RUN(frame_is(m, &second, second_bytes, scratch));
    RUN(next_frame(m, 2, &total, &third, bytes));
    CHECK(third.field_serial == 3u && third.parity == 0 && memcmp(bytes, first_bytes, FRAME_BYTES) == 0);

    /* gc_reset clears the frame; the replayed run is the first run again, byte for byte. */
    CHECK(gc_reset(m) == GC_OK);
    poison_info(&info);
    CHECK(gc_query_video(m, &info) == GC_NO_FRAME);
    CHECK(gc_read_video(m, &info, bytes, FRAME_BYTES) == GC_NO_FRAME);
    RUN(observe(m, &after));
    CHECK(observed_equal(&pristine, &after));
    total = 0;
    RUN(next_frame(m, 0, &total, &info, bytes));
    CHECK(memcmp(&info, &first, sizeof(info)) == 0 && memcmp(bytes, first_bytes, FRAME_BYTES) == 0);

    /* A successful replacement clears the frame too, and the new program's frames replace the old ones. */
    RUN(next_frame(m, 1, &total, &info, bytes));
    CHECK(info.field_serial == 2u);
    memcpy(variant, tracer_words, sizeof(variant));
    variant[15] = LIS(11, 0x2090);
    variant[16] = ORI(11, 11, 0x2090);
    uint8_t other_image[1024];
    const size_t other_size = dol_image(variant, COUNT(variant), other_image);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, other_image, other_size) == GC_OK);
    poison_info(&info);
    CHECK(gc_query_video(m, &info) == GC_NO_FRAME && gc_read_video(m, &info, bytes, FRAME_BYTES) == GC_NO_FRAME);
    total = 0;
    RUN(next_frame(m, 0, &total, &info, bytes));
    CHECK(info.field_serial == 1u && info.parity == 0 && info.latch_tick == first.latch_tick);
    CHECK(info.required_bytes == first.required_bytes && info.width == first.width && info.height == first.height);
    for (size_t i = 0; i < ROW_BYTES; ++i) CHECK(bytes[i] == ((i & 1u) ? 0x90 : 0x20));
    for (size_t i = ROW_BYTES; i < FRAME_BYTES; ++i) CHECK(bytes[i] == 0);

    /* The API never changes a later run: a queries and reads after every call, b is never queried, and the
     * two end in the same state with the same frame, across calls of 4096, 17 and 1 retired instructions. */
    CHECK(build_ex(tracer_words, COUNT(tracer_words), GC_PROFILE_HOMEBREW_VI, &a));
    CHECK(build_ex(tracer_words, COUNT(tracer_words), GC_PROFILE_HOMEBREW_VI, &b));
    RUN(peer_advance(a, b, 1000, 4096, scratch));
    RUN(peer_advance(a, b, 300, 17, scratch));
    RUN(peer_advance(a, b, 200, 1, scratch));
    RUN(peer_advance(a, b, 450, 4096, scratch));
    RUN(observe(a, &before));
    RUN(observe(b, &after));
    CHECK(observed_equal(&before, &after));
    RUN(read_frame(a, &info, scratch));
    RUN(read_frame(b, &second, scratch_b));
    CHECK(memcmp(&info, &second, sizeof(info)) == 0 && memcmp(scratch, scratch_b, FRAME_BYTES) == 0);
    CHECK(info.field_serial == 2u && info.parity == 1u);

    /* Two machines latch independently: a display-disabled peer latches a zero-size blank at its own pace
     * and its destruction leaves the frame of the other readable. */
    const uint32_t idle[] = {B(0)};
    CHECK(build_ex(idle, COUNT(idle), GC_PROFILE_HOMEBREW_VI, &other));
    total = 0;
    RUN(advance_to_next_field(other, 0, &total, &other_info));
    CHECK(other_info.flags == GC_VIDEO_BLANK && other_info.field_serial == 1u);
    RUN(frame_is(a, &info, scratch, scratch_b));
    gc_destroy(other);
    RUN(frame_is(a, &info, scratch, scratch_b));

    gc_destroy(m); gc_destroy(fresh); gc_destroy(a); gc_destroy(b);
    free(first_bytes); free(second_bytes); free(bytes); free(scratch); free(scratch_b);
    return 0;
}

/* ---- Hostile-geometry scenes: hand-assembled guests with data sections --------------------------------
 *
 * A scene programs eight picture-register halves with sth stores (before the first field end) and idles.
 * Its data sections are filled with a closed-form pattern, byte(i) = ((i + seed) * 2654435761) >> 24 over
 * the offset inside the section (bits 24 to 31 of the 32-bit product), so a latched byte tells which
 * source address it came from. The test's own model of RAM is exactly those sections and zeros elsewhere.
 * Expected kinds, required sizes and source addresses are tagged literals derived by the reference from
 * the register layouts; the register halves of every row are checked against the reference too. */
#define VI_BASE UINT32_C(0xCC002000)
#define STW(rs, ra, d) OP_D(36, rs, ra, d)
#define MAX_FRAME 829440u /* ref:vid_max_bytes */

enum { KIND_ZERO, KIND_GEOMETRY, KIND_VALID };            /* zero-size blank, blank with geometry, valid */
enum { SET_LOW, SET_POFF, SET_EDGE, SET_EXACT, SET_MAX, SET_MAX_END, SET_FLIP, SET_TEAR };

struct blob { uint32_t phys, size, seed; const uint8_t *data; };  /* a data section at a physical address: the pattern of
                                                                       seed, or the bytes of data when it is set */
struct blob_set { const struct blob *blobs; size_t count; };
struct expect { unsigned kind; uint32_t required, source; };
struct scene {
    const char *name;
    uint16_t regs[8];   /* VTR (0x00), DCR (0x02), HSR (0x4A), picture stride (0x48), top base high (0x1C),
                           top base low (0x1E), bottom base high (0x24), bottom base low (0x26) */
    unsigned set, parities;
    struct expect top, bottom;
};

static const struct blob blobs_low[] = {{UINT32_C(0x00100000), 0x8000u, 0u, NULL}};
static const struct blob blobs_poff[] = {{UINT32_C(0x00100000), 0x8000u, 0u, NULL},
                                         {UINT32_C(0x01000000), 0x4000u, UINT32_C(0x5bd1e995), NULL},
                                         {UINT32_C(0x00FFE000), 0x2000u, UINT32_C(0x2468ace1), NULL}};
static const struct blob blobs_edge[] = {{UINT32_C(0x017FF000), 0x1000u, 0u, NULL}};
static const struct blob blobs_exact[] = {{UINT32_C(0x0176A000), 614400u, 0u, NULL}};
static const struct blob blobs_max[] = {{UINT32_C(0x00100000), 829440u, 0u, NULL}};
static const struct blob blobs_max_end[] = {{UINT32_C(0x01735800), 829440u, UINT32_C(0x1b873593), NULL}};
static const struct blob blobs_flip[] = {{UINT32_C(0x00100000), 0x4000u, 0u, NULL},
                                         {UINT32_C(0x00104000), 0x4000u, UINT32_C(0x5bd1e995), NULL},
                                         {UINT32_C(0x00108000), 0x4000u, UINT32_C(0x2468ace1), NULL}};
/* Two whole buffers for the tearing control: buffer A at 0x00100000 and buffer B at 0x00108000, each 32,768 bytes of
 * its own pattern, so a field read from one differs from the same field read from the other. */
static const struct blob blobs_tear[] = {{UINT32_C(0x00100000), 0x8000u, 0u, NULL},
                                         {UINT32_C(0x00108000), 0x8000u, UINT32_C(0x5bd1e995), NULL}};
static const struct blob_set blob_sets[] = {
    {blobs_low, COUNT(blobs_low)}, {blobs_poff, COUNT(blobs_poff)}, {blobs_edge, COUNT(blobs_edge)},
    {blobs_exact, COUNT(blobs_exact)}, {blobs_max, COUNT(blobs_max)}, {blobs_max_end, COUNT(blobs_max_end)},
    {blobs_flip, COUNT(blobs_flip)}, {blobs_tear, COUNT(blobs_tear)},
};

static uint8_t pattern_byte(uint32_t index, uint32_t seed) {
    return (uint8_t)(((index + seed) * UINT32_C(2654435761)) >> 24);
}

/* The byte the guest RAM holds at a physical address: the pattern of the data section covering it, else 0. */
static uint8_t model_byte(const struct blob_set *set, uint32_t phys) {
    for (size_t i = 0; i < set->count; ++i)
        if (phys >= set->blobs[i].phys && phys - set->blobs[i].phys < set->blobs[i].size)
            return set->blobs[i].data ? set->blobs[i].data[phys - set->blobs[i].phys]
                                      : pattern_byte(phys - set->blobs[i].phys, set->blobs[i].seed);
    return 0;
}

/* DOL image of literal words at ENTRY plus data sections (header slots 7 and up, at virtual 0x80000000 +
 * the physical address), each section 32-byte aligned in the file. Returns the image size, or 0. */
static size_t dol_with_data(const uint32_t *words, size_t count, const struct blob_set *set, uint8_t *bytes, size_t room) {
    size_t end = 256 + count * 4;
    if (set->count > 11 || end > room) return 0;
    memset(bytes, 0, room);
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4); put(bytes + 0xe0, ENTRY);
    for (size_t k = 0; k < set->count; ++k) {
        const struct blob *b = &set->blobs[k];
        end = (end + 31u) & ~(size_t)31u;
        if (b->size > room - end) return 0;
        put(bytes + 0x1c + 4 * k, (uint32_t)end);
        put(bytes + 0x64 + 4 * k, GC_HOMEBREW_RAM_BASE + b->phys);
        put(bytes + 0xac + 4 * k, b->size);
        for (uint32_t i = 0; i < b->size; ++i) bytes[end + i] = b->data ? b->data[i] : pattern_byte(i, b->seed);
        end += b->size;
    }
    return end;
}

static uint8_t dol_big[1u << 20];

/* A homebrew-vi-1 machine from literal words and a blob set. */
static int build_data(const uint32_t *words, size_t count, const struct blob_set *set, gc_machine **out) {
    const size_t size = dol_with_data(words, count, set, dol_big, sizeof(dol_big));
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_VI, GC_CONTENT_DOL};
    return size && gc_create_homebrew_ex(&options, dol_big, size, out) == GC_OK;
}

/* A 16-bit store of a literal through r4 (the VI block): addi alone below 0x8000, else addi 0 and ori. */
static void emit_sth(uint32_t *w, size_t *n, uint32_t offset, uint32_t value) {
    if (value < 0x8000u) {
        w[(*n)++] = ADDI(5, 0, value);
    } else {
        w[(*n)++] = ADDI(5, 0, 0);
        w[(*n)++] = ORI(5, 5, value);
    }
    w[(*n)++] = STH(5, 4, offset);
}

static size_t scene_words(const uint16_t regs[8], uint32_t *w) {
    static const uint32_t offsets[8] = {0x00, 0x02, 0x4A, 0x48, 0x1C, 0x1E, 0x24, 0x26};
    size_t n = 0;
    w[n++] = LIS(4, VI_BASE >> 16);
    w[n++] = ORI(4, 4, VI_BASE & UINT32_C(0xffff));
    for (size_t i = 0; i < 8; ++i) emit_sth(w, &n, offsets[i], regs[i]);
    w[n++] = B(0);
    return n;
}

/* Read the frame the first call that changed the serial latched and check it against the scene's expectation
 * for that parity: the geometry decoded from the programmed registers, every byte of the model, the guard tail
 * untouched, and (for a zero-size blank) a read with a NULL buffer. */
static int scene_frame(gc_machine *m, const struct scene *sc, unsigned parity, uint8_t *buf) {
    const struct blob_set *set = &blob_sets[sc->set];
    const struct expect *e = parity ? &sc->bottom : &sc->top;
    const uint32_t wpl = (sc->regs[3] >> 8) & 0x7fu, step = (uint32_t)(sc->regs[3] & 0xffu) * 32u;
    const uint32_t acv = (sc->regs[0] >> 4) & 0x3ffu;
    gc_video_info info, read_info;
    uint64_t total = 0;
    RUN(advance_to_next_field(m, parity, &total, &info));
    CHECK(info.struct_size == sizeof(info) && info.format == GC_VIDEO_YUYV422);
    CHECK(info.parity == parity && info.field_serial == parity + 1u);
    if (e->kind == KIND_ZERO) {
        CHECK(info.flags == GC_VIDEO_BLANK && info.width == 0 && info.height == 0);
        CHECK(info.stride_bytes == 0 && info.required_bytes == 0);
    } else {
        CHECK(info.flags == (e->kind == KIND_GEOMETRY ? GC_VIDEO_BLANK : 0u));
        CHECK(info.width == wpl * 16u && info.height == acv && info.stride_bytes == info.width * 2u);
        CHECK(info.required_bytes == info.stride_bytes * info.height);
    }
    CHECK(info.required_bytes == e->required && info.required_bytes <= MAX_FRAME);
    const size_t need = e->required;
    memset(buf, 0xa5, need + 64u);
    poison_info(&read_info);
    CHECK(gc_read_video(m, &read_info, buf, need + 64u) == GC_OK && memcmp(&read_info, &info, sizeof(info)) == 0);
    for (size_t i = 0; i < need; ++i) {
        const uint8_t want = e->kind == KIND_VALID
            ? model_byte(set, e->source + (uint32_t)(i / info.stride_bytes) * step + (uint32_t)(i % info.stride_bytes))
            : 0;
        CHECK(buf[i] == want);
    }
    for (size_t i = need; i < need + 64u; ++i) CHECK(buf[i] == 0xa5);
    if (need) {                                       /* the exact capacity writes the same bytes and no more */
        uint8_t *again = malloc(need + 64u);
        CHECK(again != NULL);
        memset(again, 0xa5, need + 64u);
        CHECK(gc_read_video(m, &read_info, again, need) == GC_OK);
        CHECK(memcmp(again, buf, need) == 0);
        for (size_t i = need; i < need + 64u; ++i) CHECK(again[i] == 0xa5);
        free(again);
    } else {                                          /* nothing to copy: no buffer is needed at all */
        poison_info(&read_info);
        CHECK(gc_read_video(m, &read_info, NULL, 0) == GC_OK && memcmp(&read_info, &info, sizeof(info)) == 0);
    }
    return 0;
}

static int run_scene(const struct scene *sc) {
    uint32_t words[64];
    gc_machine *m = NULL;
    uint8_t *buf = malloc(MAX_FRAME + 64u);
    const size_t n = scene_words(sc->regs, words);
    CHECK(buf != NULL && build_data(words, n, &blob_sets[sc->set], &m));
    for (unsigned parity = 0; parity < sc->parities; ++parity) {
        if (scene_frame(m, sc, parity, buf)) {
            fprintf(stderr, "scene %s, parity %u\n", sc->name, parity);
            return 1;
        }
    }
    gc_destroy(m);
    free(buf);
    return 0;
}

static int run_scenes(const struct scene *list, size_t count) {
    for (size_t i = 0; i < count; ++i) RUN(run_scene(&list[i]));
    return 0;
}

/* VI-03: guest misprogramming gives a flagged blank frame with GC_OK, never an API error and never a read
 * outside the RAM. The first failing tier decides: mode (display disabled, non-interlace, 3D, nonzero
 * format, horizontal scaling, top x offset) and bounds (width 1 to 720, height 1 to 576) report zero
 * geometry; an odd base or an extent outside the RAM reports the geometry it passed. Precedence trios and
 * a blank after a valid frame (the latch bytes of the old frame must not leak) are included. */
static const struct scene blank_scenes[] = {
    {"valid_control", {0x0046, 0x0001, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 2,
     {2 /* ref:vid_bm_valid_control_k0 */, 256 /* ref:vid_bm_valid_control_r0 */, 0x00100000u /* ref:vid_bm_valid_control_s0 */},
     {2 /* ref:vid_bm_valid_control_k1 */, 256 /* ref:vid_bm_valid_control_r1 */, 0x00100800u /* ref:vid_bm_valid_control_s1 */}},
    {"ignored_bits", {0x0046, 0x00F3, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {2 /* ref:vid_bm_ignored_bits_k0 */, 256 /* ref:vid_bm_ignored_bits_r0 */, 0x00100000u /* ref:vid_bm_ignored_bits_s0 */},
     {0, 0, 0}},
    {"enable0", {0x0046, 0x0000, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_enable0_k0 */, 0 /* ref:vid_bm_enable0_r0 */, 0},
     {0, 0, 0}},
    {"non_interlace", {0x0046, 0x0005, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_non_interlace_k0 */, 0 /* ref:vid_bm_non_interlace_r0 */, 0},
     {0, 0, 0}},
    {"three_d", {0x0046, 0x0009, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_three_d_k0 */, 0 /* ref:vid_bm_three_d_r0 */, 0},
     {0, 0, 0}},
    {"format1", {0x0046, 0x0101, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_format1_k0 */, 0 /* ref:vid_bm_format1_r0 */, 0},
     {0, 0, 0}},
    {"format2", {0x0046, 0x0201, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_format2_k0 */, 0 /* ref:vid_bm_format2_r0 */, 0},
     {0, 0, 0}},
    {"format3", {0x0046, 0x0301, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_format3_k0 */, 0 /* ref:vid_bm_format3_r0 */, 0},
     {0, 0, 0}},
    {"hsr_scale", {0x0046, 0x0001, 0x1100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_hsr_scale_k0 */, 0 /* ref:vid_bm_hsr_scale_r0 */, 0},
     {0, 0, 0}},
    {"top_xoff", {0x0046, 0x0001, 0x0100, 0x0202, 0x0110, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_top_xoff_k0 */, 0 /* ref:vid_bm_top_xoff_r0 */, 0},
     {0, 0, 0}},
    {"wpl0", {0x0046, 0x0001, 0x0100, 0x0002, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_wpl0_k0 */, 0 /* ref:vid_bm_wpl0_r0 */, 0},
     {0, 0, 0}},
    {"wpl46", {0x0046, 0x0001, 0x0100, 0x2E02, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_wpl46_k0 */, 0 /* ref:vid_bm_wpl46_r0 */, 0},
     {0, 0, 0}},
    {"wpl45", {0x0046, 0x0001, 0x0100, 0x2D2D, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {2 /* ref:vid_bm_wpl45_k0 */, 5760 /* ref:vid_bm_wpl45_r0 */, 0x00100000u /* ref:vid_bm_wpl45_s0 */},
     {0, 0, 0}},
    {"acv0", {0x0006, 0x0001, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_acv0_k0 */, 0 /* ref:vid_bm_acv0_r0 */, 0},
     {0, 0, 0}},
    {"acv577", {0x2416, 0x0001, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_acv577_k0 */, 0 /* ref:vid_bm_acv577_r0 */, 0},
     {0, 0, 0}},
    {"acv576", {0x2406, 0x0001, 0x0100, 0x0101, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {2 /* ref:vid_bm_acv576_k0 */, 18432 /* ref:vid_bm_acv576_r0 */, 0x00100000u /* ref:vid_bm_acv576_s0 */},
     {0, 0, 0}},
    {"odd_base", {0x0046, 0x0001, 0x0100, 0x0202, 0x0010, 0x0001, 0x0010, 0x0800},
     SET_LOW, 1,
     {1 /* ref:vid_bm_odd_base_k0 */, 256 /* ref:vid_bm_odd_base_r0 */, 0},
     {0, 0, 0}},
    {"base_2mod4", {0x0046, 0x0001, 0x0100, 0x0202, 0x0010, 0x0002, 0x0010, 0x0800},
     SET_LOW, 1,
     {2 /* ref:vid_bm_base_2mod4_k0 */, 256 /* ref:vid_bm_base_2mod4_r0 */, 0x00100002u /* ref:vid_bm_base_2mod4_s0 */},
     {0, 0, 0}},
    {"base_at_ram_end", {0x0046, 0x0001, 0x0100, 0x0202, 0x100C, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {1 /* ref:vid_bm_base_at_ram_end_k0 */, 256 /* ref:vid_bm_base_at_ram_end_r0 */, 0},
     {0, 0, 0}},
    {"base_past_ram_end", {0x0046, 0x0001, 0x0100, 0x0202, 0x100C, 0x0001, 0x0010, 0x0800},
     SET_LOW, 1,
     {1 /* ref:vid_bm_base_past_ram_end_k0 */, 256 /* ref:vid_bm_base_past_ram_end_r0 */, 0},
     {0, 0, 0}},
    {"base_max", {0x0046, 0x0001, 0x0100, 0x0202, 0x10FF, 0xFFFF, 0x0010, 0x0800},
     SET_LOW, 1,
     {1 /* ref:vid_bm_base_max_k0 */, 256 /* ref:vid_bm_base_max_r0 */, 0},
     {0, 0, 0}},
    {"prec_enable0_extent", {0x0046, 0x0000, 0x0100, 0x0202, 0x10FF, 0xFFFF, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_prec_enable0_extent_k0 */, 0 /* ref:vid_bm_prec_enable0_extent_r0 */, 0},
     {0, 0, 0}},
    {"prec_width_extent", {0x0046, 0x0001, 0x0100, 0x2E02, 0x10FF, 0xFFFF, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_prec_width_extent_k0 */, 0 /* ref:vid_bm_prec_width_extent_r0 */, 0},
     {0, 0, 0}},
    {"prec_height_extent", {0x2416, 0x0001, 0x0100, 0x0202, 0x10FF, 0xFFFF, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_prec_height_extent_k0 */, 0 /* ref:vid_bm_prec_height_extent_r0 */, 0},
     {0, 0, 0}},
    {"prec_xoff_extent", {0x0046, 0x0001, 0x0100, 0x0202, 0x11FF, 0xFFFF, 0x0010, 0x0800},
     SET_LOW, 1,
     {0 /* ref:vid_bm_prec_xoff_extent_k0 */, 0 /* ref:vid_bm_prec_xoff_extent_r0 */, 0},
     {0, 0, 0}},
    {"odd_bottom_after_valid", {0x0046, 0x0001, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0801},
     SET_LOW, 2,
     {2 /* ref:vid_bm_odd_bottom_after_valid_k0 */, 256 /* ref:vid_bm_odd_bottom_after_valid_r0 */, 0x00100000u /* ref:vid_bm_odd_bottom_after_valid_s0 */},
     {1 /* ref:vid_bm_odd_bottom_after_valid_k1 */, 256 /* ref:vid_bm_odd_bottom_after_valid_r1 */, 0}},
};

/* VI-03, project-defined page-offset rule (hardware-unverified): the TOP-left high half's flag (bit 12) and
 * x offset (bits 11:8) govern BOTH parities, all 24 base bits are used, and the bottom-left high bits 12:8
 * are stored and ignored. P1 top 1 / bottom 0 with a pre-shifted bottom, P2 top 0 / bottom 1, P3 both 1,
 * P4 both 0, P5 an unshifted base with bits 8 and 5 set, P6 an x offset in the top register only and in the
 * bottom register only, P7 the high address byte of an unshifted base. */
static const struct scene poff_scenes[] = {
    {"p1_top_flag_bottom_preshifted", {0x0046, 0x0001, 0x0100, 0x0202, 0x1008, 0x0000, 0x0008, 0x0040},
     SET_POFF, 2,
     {2 /* ref:vid_po_p1_top_flag_bottom_preshifted_k0 */, 256 /* ref:vid_po_p1_top_flag_bottom_preshifted_r0 */, 0x01000000u /* ref:vid_po_p1_top_flag_bottom_preshifted_s0 */},
     {2 /* ref:vid_po_p1_top_flag_bottom_preshifted_k1 */, 256 /* ref:vid_po_p1_top_flag_bottom_preshifted_r1 */, 0x01000800u /* ref:vid_po_p1_top_flag_bottom_preshifted_s1 */}},
    {"p2_bottom_flag_ignored", {0x0046, 0x0001, 0x0100, 0x0202, 0x0010, 0x0000, 0x1010, 0x0800},
     SET_POFF, 2,
     {2 /* ref:vid_po_p2_bottom_flag_ignored_k0 */, 256 /* ref:vid_po_p2_bottom_flag_ignored_r0 */, 0x00100000u /* ref:vid_po_p2_bottom_flag_ignored_s0 */},
     {2 /* ref:vid_po_p2_bottom_flag_ignored_k1 */, 256 /* ref:vid_po_p2_bottom_flag_ignored_r1 */, 0x00100800u /* ref:vid_po_p2_bottom_flag_ignored_s1 */}},
    {"p3_both_flags", {0x0046, 0x0001, 0x0100, 0x0202, 0x1008, 0x0000, 0x1008, 0x0040},
     SET_POFF, 2,
     {2 /* ref:vid_po_p3_both_flags_k0 */, 256 /* ref:vid_po_p3_both_flags_r0 */, 0x01000000u /* ref:vid_po_p3_both_flags_s0 */},
     {2 /* ref:vid_po_p3_both_flags_k1 */, 256 /* ref:vid_po_p3_both_flags_r1 */, 0x01000800u /* ref:vid_po_p3_both_flags_s1 */}},
    {"p4_no_flags", {0x0046, 0x0001, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_POFF, 2,
     {2 /* ref:vid_po_p4_no_flags_k0 */, 256 /* ref:vid_po_p4_no_flags_r0 */, 0x00100000u /* ref:vid_po_p4_no_flags_s0 */},
     {2 /* ref:vid_po_p4_no_flags_k1 */, 256 /* ref:vid_po_p4_no_flags_r1 */, 0x00100800u /* ref:vid_po_p4_no_flags_s1 */}},
    {"p5_bits8_5_unshifted", {0x0046, 0x0001, 0x0100, 0x0202, 0x0010, 0x0120, 0x0010, 0x0920},
     SET_POFF, 2,
     {2 /* ref:vid_po_p5_bits8_5_unshifted_k0 */, 256 /* ref:vid_po_p5_bits8_5_unshifted_r0 */, 0x00100120u /* ref:vid_po_p5_bits8_5_unshifted_s0 */},
     {2 /* ref:vid_po_p5_bits8_5_unshifted_k1 */, 256 /* ref:vid_po_p5_bits8_5_unshifted_r1 */, 0x00100920u /* ref:vid_po_p5_bits8_5_unshifted_s1 */}},
    {"p6_top_xoff_both", {0x0046, 0x0001, 0x0100, 0x0202, 0x0110, 0x0000, 0x0010, 0x0800},
     SET_POFF, 2,
     {0 /* ref:vid_po_p6_top_xoff_both_k0 */, 0 /* ref:vid_po_p6_top_xoff_both_r0 */, 0},
     {0 /* ref:vid_po_p6_top_xoff_both_k1 */, 0 /* ref:vid_po_p6_top_xoff_both_r1 */, 0}},
    {"p6_bottom_xoff_only", {0x0046, 0x0001, 0x0100, 0x0202, 0x0010, 0x0000, 0x0110, 0x0800},
     SET_POFF, 2,
     {2 /* ref:vid_po_p6_bottom_xoff_only_k0 */, 256 /* ref:vid_po_p6_bottom_xoff_only_r0 */, 0x00100000u /* ref:vid_po_p6_bottom_xoff_only_s0 */},
     {2 /* ref:vid_po_p6_bottom_xoff_only_k1 */, 256 /* ref:vid_po_p6_bottom_xoff_only_r1 */, 0x00100800u /* ref:vid_po_p6_bottom_xoff_only_s1 */}},
    {"p7_all_24_bits", {0x0046, 0x0001, 0x0100, 0x0202, 0x00FF, 0xE000, 0x00FF, 0xE800},
     SET_POFF, 2,
     {2 /* ref:vid_po_p7_all_24_bits_k0 */, 256 /* ref:vid_po_p7_all_24_bits_r0 */, 0x00FFE000u /* ref:vid_po_p7_all_24_bits_s0 */},
     {2 /* ref:vid_po_p7_all_24_bits_k1 */, 256 /* ref:vid_po_p7_all_24_bits_r1 */, 0x00FFE800u /* ref:vid_po_p7_all_24_bits_s1 */}},
};

/* VI-03: the extent trio at the RAM end (32 bytes before, exactly at, 32 bytes after), the exact-extent
 * double-field case (top 0x0176A000 with the flag, picture stride 0x50, bottom = top + 1280, extent 613,120
 * bytes, the buffer end at the RAM end) with its 32-byte-larger neighbour blank, the largest picture, and
 * stride 0 (every row aliases row 0). */
static const struct scene edge_scenes[] = {
    {"end_minus_32", {0x0046, 0x0001, 0x0100, 0x0202, 0x100B, 0xFFF7, 0x0010, 0x0800},
     SET_EDGE, 1,
     {2 /* ref:vid_ee_end_minus_32_k0 */, 256 /* ref:vid_ee_end_minus_32_r0 */, 0x017FFEE0u /* ref:vid_ee_end_minus_32_s0 */},
     {0, 0, 0}},
    {"exact_end", {0x0046, 0x0001, 0x0100, 0x0202, 0x100B, 0xFFF8, 0x0010, 0x0800},
     SET_EDGE, 1,
     {2 /* ref:vid_ee_exact_end_k0 */, 256 /* ref:vid_ee_exact_end_r0 */, 0x017FFF00u /* ref:vid_ee_exact_end_s0 */},
     {0, 0, 0}},
    {"end_plus_32", {0x0046, 0x0001, 0x0100, 0x0202, 0x100B, 0xFFF9, 0x0010, 0x0800},
     SET_EDGE, 1,
     {1 /* ref:vid_ee_end_plus_32_k0 */, 256 /* ref:vid_ee_end_plus_32_r0 */, 0},
     {0, 0, 0}},
    {"exact_extent", {0x0F06, 0x0001, 0x0100, 0x2850, 0x100B, 0xB500, 0x000B, 0xB528},
     SET_EXACT, 2,
     {2 /* ref:vid_ee_exact_extent_k0 */, 307200 /* ref:vid_ee_exact_extent_r0 */, 0x0176A000u /* ref:vid_ee_exact_extent_s0 */},
     {2 /* ref:vid_ee_exact_extent_k1 */, 307200 /* ref:vid_ee_exact_extent_r1 */, 0x0176A500u /* ref:vid_ee_exact_extent_s1 */}},
    {"exact_extent_plus_32", {0x0F06, 0x0001, 0x0100, 0x2850, 0x100B, 0xB500, 0x000B, 0xB529},
     SET_EXACT, 2,
     {2 /* ref:vid_ee_exact_extent_plus_32_k0 */, 307200 /* ref:vid_ee_exact_extent_plus_32_r0 */, 0x0176A000u /* ref:vid_ee_exact_extent_plus_32_s0 */},
     {1 /* ref:vid_ee_exact_extent_plus_32_k1 */, 307200 /* ref:vid_ee_exact_extent_plus_32_r1 */, 0}},
    {"max_picture", {0x2406, 0x0001, 0x0100, 0x2D2D, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_MAX, 1,
     {2 /* ref:vid_ee_max_picture_k0 */, 829440 /* ref:vid_ee_max_picture_r0 */, 0x00100000u /* ref:vid_ee_max_picture_s0 */},
     {0, 0, 0}},
    {"max_picture_at_end", {0x2406, 0x0001, 0x0100, 0x2D2D, 0x100B, 0x9AC0, 0x0010, 0x0800},
     SET_MAX_END, 1,
     {2 /* ref:vid_ee_max_picture_at_end_k0 */, 829440 /* ref:vid_ee_max_picture_at_end_r0 */, 0x01735800u /* ref:vid_ee_max_picture_at_end_s0 */},
     {0, 0, 0}},
    {"stride0_alias", {0x0F06, 0x0001, 0x0100, 0x2800, 0x0010, 0x0000, 0x0010, 0x0800},
     SET_LOW, 1,
     {2 /* ref:vid_ee_stride0_alias_k0 */, 307200 /* ref:vid_ee_stride0_alias_r0 */, 0x00100000u /* ref:vid_ee_stride0_alias_s0 */},
     {0, 0, 0}},
};

static int video_blank_matrix(void) { return run_scenes(blank_scenes, COUNT(blank_scenes)); }
static int video_poff_rule(void) { return run_scenes(poff_scenes, COUNT(poff_scenes)); }
static int video_extent_edges(void) { return run_scenes(edge_scenes, COUNT(edge_scenes)); }

/* ---- Latch timing ------------------------------------------------------------------------------------
 *
 * Serial s latches when s nominal fields have retired (2,702,700 x s instructions), stamped with the tick of
 * the boundary itself (8,108,100 x s), and its parity is (s - 1) mod 2. Every retired and tick figure below
 * is a tagged literal derived by the reference; ticks are model ticks, never hardware cycles. */
#define HALF_TICKS UINT64_C(15444) /* ref:vid_half_line_ticks */
#define HALF_RETIRED UINT64_C(5148) /* ref:vid_half_line_retired */
static const uint64_t RETIRED_AT[4] = {FIELD_RETIRED, UINT64_C(5405400) /* ref:vid_field2_retired */,
                                       UINT64_C(8108100) /* ref:vid_field3_retired */,
                                       UINT64_C(10810800) /* ref:vid_field4_retired */};
static const uint64_t TICKS_AT[4] = {FIELD_TICKS, FIELD2_TICKS, UINT64_C(24324300) /* ref:vid_field3_ticks */,
                                     UINT64_C(32432400) /* ref:vid_field4_ticks */};

/* Advance by exactly target - *retired instructions, in calls of at most 4096. */
static int run_to(gc_machine *m, uint64_t *retired, uint64_t target) {
    gc_progress p;
    while (*retired < target) {
        const uint64_t left = target - *retired;
        const uint32_t n = left > GC_MAX_BUDGET ? GC_MAX_BUDGET : (uint32_t)left;
        CHECK(gc_advance(m, n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);
        *retired += n;
    }
    return 0;
}

/* The latched description is exactly serial, parity and tick. */
static int latched(gc_machine *m, uint64_t serial, unsigned parity, uint64_t tick, gc_video_info *info) {
    poison_info(info);
    CHECK(gc_query_video(m, info) == GC_OK);
    CHECK(info->field_serial == serial && info->parity == parity && info->latch_tick == tick);
    return 0;
}

/* The latched frame is the pattern of the blob set read from source, row after row at the given step. */
static int pattern_frame(gc_machine *m, const struct blob_set *set, const gc_video_info *info, uint32_t source,
                         uint32_t step, uint8_t *buf) {
    gc_video_info again;
    const size_t need = info->required_bytes;
    memset(buf, 0xa5, need + 64u);
    poison_info(&again);
    CHECK(info->flags == 0 && info->stride_bytes == info->width * 2u);
    CHECK(gc_read_video(m, &again, buf, need + 64u) == GC_OK && memcmp(&again, info, sizeof(again)) == 0);
    for (size_t i = 0; i < need; ++i)
        CHECK(buf[i] == model_byte(set, source + (uint32_t)(i / info->stride_bytes) * step +
                                            (uint32_t)(i % info->stride_bytes)));
    for (size_t i = need; i < need + 64u; ++i) CHECK(buf[i] == 0xa5);
    return 0;
}

/* Required size of the 32 x 240 sample fields of the small hand programs (the live flip and the tearing control). */
#define SMALL_REQUIRED 15360u /* ref:vid_flip_required */

/* Words of a scene that stores its registers, then delays so that the instruction after the delay is number
 * store_index (1-based) in retirement order, then runs tail words. The delay is lis/ori r12, mtctr and a
 * bdnz to itself: straight-line words before the loop are all one retirement each and the loop retires its
 * count. Returns the word count, or 0 when store_index is too early for the program. */
static size_t delayed_words(const uint16_t regs[8], uint64_t store_index, const uint32_t *tail, size_t tail_count,
                            uint32_t *w) {
    size_t n = scene_words(regs, w) - 1u;                  /* without the closing branch to self */
    const uint64_t straight = n + 3u;                      /* the loop count load (2 words) and mtctr */
    if (store_index <= straight + 1u) return 0;
    const uint32_t count = (uint32_t)(store_index - straight - 1u);
    w[n++] = LIS(12, count >> 16);
    w[n++] = ORI(12, 12, count & UINT32_C(0xffff));
    w[n++] = MTCTR(12);
    w[n++] = BDNZ(0);
    for (size_t i = 0; i < tail_count; ++i) w[n++] = tail[i];
    return n;
}

/* One-half-line fields: VTR 0 and the VTO and VTE halves make a field of one half-line from the second field on. */
static const uint32_t half_line_words[] = {LIS(4, VI_BASE >> 16), ORI(4, 4, VI_BASE & UINT32_C(0xffff)),
                                           ADDI(5, 0, 0), STH(5, 4, 0x00), STH(5, 4, 0x0C), STH(5, 4, 0x10),
                                           ADDI(5, 0, 1), STH(5, 4, 0x0E), STH(5, 4, 0x12), B(0)};

/* The late-write control program: the tracer's register setup, then a store of a new first word into the top
 * picture 100 instructions after the first latch. */
#define LATE_STORE_INDEX (FIELD_RETIRED + 100u)
#define LATE_WORD UINT32_C(0x10801080)
static size_t late_write_words(uint32_t *words) {
    size_t n = 13u;                                    /* the register setup of the tracer guest */
    memcpy(words, tracer_words, n * sizeof(words[0]));
    words[n++] = LIS(10, 0x8010);
    words[n++] = ORI(10, 10, 0x0000);
    words[n++] = LIS(11, LATE_WORD >> 16);
    words[n++] = ORI(11, 11, LATE_WORD & UINT32_C(0xffff));
    const uint32_t count = (uint32_t)(LATE_STORE_INDEX - (n + 3u) - 1u);
    words[n++] = LIS(12, count >> 16);
    words[n++] = ORI(12, 12, count & UINT32_C(0xffff));
    words[n++] = MTCTR(12);
    words[n++] = BDNZ(0);
    words[n++] = STW(11, 10, 0);
    words[n++] = B(0);
    return n;
}

/* The live-flip control program: a top-base low-half store after the second field end and before the third. */
#define FLIP_INDEX (2u * FIELD_RETIRED + 1000u + 1u)       /* the store is the second word of the tail */
static size_t flip_words(uint32_t *words) {
    static const uint16_t regs[8] = {0x0F06, 0x0001, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x8000};
    static const uint32_t flip[] = {ADDI(5, 0, 0x4000), STH(5, 4, 0x1E), B(0)};
    return delayed_words(regs, FLIP_INDEX, flip, COUNT(flip), words);
}

static int video_latch_timing(void) {
    gc_machine *m = NULL;
    gc_video_info info;
    uint64_t retired = 0, total = 0;
    uint8_t *buf = malloc(FRAME_BYTES + 64u);
    CHECK(buf != NULL);

    /* Serial s appears exactly when retired reaches RETIRED_AT[s-1]: one instruction earlier the previous
     * serial is still the latched one. */
    CHECK(build_ex(tracer_words, COUNT(tracer_words), GC_PROFILE_HOMEBREW_VI, &m));
    for (unsigned s = 1; s <= 4; ++s) {
        RUN(run_to(m, &retired, RETIRED_AT[s - 1] - 1u));
        poison_info(&info);
        if (s == 1) CHECK(gc_query_video(m, &info) == GC_NO_FRAME);
        else RUN(latched(m, s - 1u, (s - 2u) % 2u, TICKS_AT[s - 2u], &info));
        RUN(run_to(m, &retired, RETIRED_AT[s - 1]));
        RUN(latched(m, s, (s - 1u) % 2u, TICKS_AT[s - 1u], &info));
        CHECK(info.flags == 0 && info.required_bytes == FRAME_BYTES);
    }
    gc_destroy(m);

    /* Queried after every call of 4096, no serial is skipped, and the call that crosses the boundary shows
     * the boundary's own tick although more instructions retire after it inside the same call. */
    CHECK(build_ex(tracer_words, COUNT(tracer_words), GC_PROFILE_HOMEBREW_VI, &m));
    for (unsigned s = 1; s <= 4; ++s) {
        RUN(advance_to_next_field(m, s - 1u, &total, &info));
        CHECK(total >= RETIRED_AT[s - 1] && total - GC_MAX_BUDGET < RETIRED_AT[s - 1]);
        CHECK(info.field_serial == s && info.parity == (s - 1u) % 2u && info.latch_tick == TICKS_AT[s - 1u]);
        CHECK(3u * total > info.latch_tick);
    }
    gc_destroy(m);

    /* Late-write control: a store into the first row of the top picture lands 100 instructions after the first
     * latch, inside the same call. The latched frame keeps the old word while RAM shows the new one; the next
     * field of that parity (serial 3) shows the new word. */
    {
        uint32_t words[64];
        const size_t n = late_write_words(words);
        const uint64_t store_index = LATE_STORE_INDEX;
        uint8_t word[4];
        total = 0;
        CHECK(build_ex(words, n, GC_PROFILE_HOMEBREW_VI, &m));
        RUN(advance_to_next_field(m, 0, &total, &info));
        CHECK(total >= store_index && total - GC_MAX_BUDGET < FIELD_RETIRED);
        CHECK(gc_read_memory(m, UINT32_C(0x80100000), word, 4) == GC_OK);
        CHECK(word[0] == 0x10 && word[1] == 0x80 && word[2] == 0x10 && word[3] == 0x80);
        memset(buf, 0xa5, FRAME_BYTES + 64u);
        CHECK(gc_read_video(m, &info, buf, FRAME_BYTES) == GC_OK && info.field_serial == 1u);
        for (size_t i = 0; i < FRAME_BYTES; ++i) CHECK(buf[i] == 0);
        RUN(advance_to_next_field(m, 1, &total, &info));
        CHECK(info.field_serial == 2u && info.parity == 1u);
        RUN(advance_to_next_field(m, 2, &total, &info));
        CHECK(info.field_serial == 3u && info.parity == 0);
        memset(buf, 0xa5, FRAME_BYTES + 64u);
        CHECK(gc_read_video(m, &info, buf, FRAME_BYTES) == GC_OK);
        for (size_t i = 0; i < 4; ++i) CHECK(buf[i] == word[i]);
        for (size_t i = 4; i < FRAME_BYTES; ++i) CHECK(buf[i] == 0);
        gc_destroy(m);
    }

    /* Live registers: the picture registers are read at the field end, not at the field start. A top-base
     * store after the previous wrap (serial 2, at 2 x 2,702,700) and before the next field end is the base
     * of the field that ends now (serial 3); the bottom base never moves. */
    {
        const struct blob_set *set = &blob_sets[SET_FLIP];
        const uint32_t sources[4] = {UINT32_C(0x00100000), UINT32_C(0x00108000), UINT32_C(0x00104000), UINT32_C(0x00108000)};
        uint32_t words[64];
        const size_t n = flip_words(words);
        CHECK(n != 0 && build_data(words, n, set, &m));
        total = 0;
        for (unsigned s = 1; s <= 4; ++s) {
            RUN(advance_to_next_field(m, s - 1u, &total, &info));
            CHECK(info.field_serial == s && info.parity == (s - 1u) % 2u);
            CHECK(info.width == 32u && info.height == 240u && info.required_bytes == SMALL_REQUIRED);
            RUN(pattern_frame(m, set, &info, sources[s - 1u], 64u, buf));
        }
        gc_destroy(m);
    }

    /* A mid-field active-lines store (100 lines, during the first field): the first field still ends at its
     * nominal tick because timing registers apply at the next field start, the stored height is latched at once,
     * and the next two fields are 245 half-lines long. */
    {
        const uint16_t regs[8] = {0x0F06, 0x0001, 0x0100, 0x0202, 0x0010, 0x0000, 0x0010, 0x8000};
        const uint32_t store[] = {ADDI(5, 0, 0x0646), STH(5, 4, 0x00), B(0)};
        const struct blob_set *set = &blob_sets[SET_FLIP];
        const uint64_t at[3] = {FIELD_RETIRED, UINT64_C(3963960) /* ref:vid_mid_field2_retired */,
                                UINT64_C(5225220) /* ref:vid_mid_field3_retired */};
        const uint64_t ticks[3] = {FIELD_TICKS, UINT64_C(11891880) /* ref:vid_mid_field2_ticks */,
                                   UINT64_C(15675660) /* ref:vid_mid_field3_ticks */};
        const uint32_t sources[3] = {UINT32_C(0x00100000), UINT32_C(0x00108000), UINT32_C(0x00100000)};
        uint32_t words[64];
        const size_t n = delayed_words(regs, 1000001u, store, COUNT(store), words);
        CHECK(n != 0 && build_data(words, n, set, &m));
        retired = 0;
        for (unsigned s = 1; s <= 3; ++s) {
            RUN(run_to(m, &retired, at[s - 1] - 1u));
            poison_info(&info);
            if (s == 1) CHECK(gc_query_video(m, &info) == GC_NO_FRAME);
            else RUN(latched(m, s - 1u, (s - 2u) % 2u, ticks[s - 2u], &info));
            RUN(run_to(m, &retired, at[s - 1]));
            RUN(latched(m, s, (s - 1u) % 2u, ticks[s - 1u], &info));
            CHECK(info.width == 32u && info.height == 100u && info.required_bytes == 6400u /* ref:vid_mid_required */);
            RUN(pattern_frame(m, set, &info, sources[s - 1u], 64u, buf));
        }
        gc_destroy(m);
    }

    /* One-half-line fields: VTR 0 and the VTO and VTE halves make a field of one half-line from the second field
     * on (the first field was latched at reset). With the display disabled every frame is a zero-size blank. The
     * serial advances every 5,148 retired instructions, more than one call of 4096, so a consumer that queries
     * after every call never sees a gap, and a zero-size frame reads with a NULL buffer. */
    {
        gc_video_info again;
        uint64_t serial = 0;
        CHECK(build_ex(half_line_words, COUNT(half_line_words), GC_PROFILE_HOMEBREW_VI, &m));
        total = 0;
        for (unsigned call = 0; call < 800u; ++call) {
            gc_progress p;
            CHECK(gc_advance(m, 4096, &p) == GC_OK && p.retired == 4096u);
            total += 4096u;
            poison_info(&info);
            const gc_status status = gc_query_video(m, &info);
            if (status == GC_NO_FRAME) { CHECK(serial == 0 && total < FIELD_RETIRED); continue; }
            CHECK(status == GC_OK);
            CHECK(info.field_serial == serial || info.field_serial == serial + 1u);
            if (info.field_serial == serial + 1u) {
                ++serial;
                const uint64_t due = FIELD_RETIRED + (serial - 1u) * HALF_RETIRED;
                CHECK(total >= due && total - GC_MAX_BUDGET < due);
            }
            CHECK(info.latch_tick == FIELD_TICKS + (serial - 1u) * HALF_TICKS && info.parity == (serial - 1u) % 2u);
            CHECK(info.flags == GC_VIDEO_BLANK && info.width == 0 && info.height == 0 && info.required_bytes == 0);
            poison_info(&again);
            CHECK(gc_read_video(m, &again, NULL, 0) == GC_OK && memcmp(&again, &info, sizeof(info)) == 0);
        }
        CHECK(serial >= 100u);
        gc_destroy(m);
    }
    free(buf);
    return 0;
}

/* ---- The compiled guest against the literal band specification ------------------------------------------
 *
 * The admitted product (the retained bytes of fixtures/vi, never rebuilt here) is created through
 * gc_create_homebrew_ex on the homebrew-vi-1 profile. It flips between XFB A (physical 0x00100000) and XFB B
 * (physical 0x01000000, the page-offset path) across four frames, driven by DI0 and DPV polling, so the eight
 * latched fields (two per frame) must equal the band specification of fixtures/vi/oracle.json byte for byte.
 * Frame f in 1..4 and parity p in 0..1 give, per band b of 60 rows, luma BASE[b] + 2 (f - 1) + p, Cb
 * 96 + 16 (f - 1) and Cr 160 - 16 (f - 1); serial s shows frame (s + 1) div 2 and parity (s - 1) mod 2. Every
 * constant, digest and control number below is a tagged literal derived from that specification by
 * tools/video_reference.py, never from emulator output. */
#define GUEST_FIELDS 8u /* ref:vid_guest_fields */
#define GUEST_FRAMES 4u /* ref:vid_guest_frames */
#define GUEST_TOTAL_BYTES 2457600u /* ref:vid_guest_total_bytes */
#define GUEST_ROWS_PER_BAND 60u /* ref:vid_guest_rows_per_band */
#define GUEST_LUMA_FRAME_STEP 2u /* ref:vid_guest_luma_frame_step */
#define GUEST_LUMA_PARITY_STEP 1u /* ref:vid_guest_luma_parity_step */
#define GUEST_CB_START 96u /* ref:vid_guest_cb_start */
#define GUEST_CB_STEP 16u /* ref:vid_guest_cb_step */
#define GUEST_CR_START 160u /* ref:vid_guest_cr_start */
#define GUEST_CR_STEP 16u /* ref:vid_guest_cr_step */
#define GUEST_RETIRED_BOUND UINT64_C(22000000) /* ref:vid_guest_retired_bound */
#define GUEST_IDLE UINT32_C(0x8000310c) /* ref:vid_guest_idle */
#define GUEST_MAILBOX UINT32_C(0x80008000) /* ref:vid_guest_mailbox_address */
#define FNV_BASIS UINT64_C(0xcbf29ce484222325) /* ref:vid_guest_fnv_basis */
#define FNV_PRIME UINT64_C(0x100000001b3) /* ref:vid_guest_fnv_prime */
static const uint8_t GUEST_BASE_LUMA[4] = {16 /* ref:vid_guest_base_luma_0 */, 80 /* ref:vid_guest_base_luma_1 */,
                                           160 /* ref:vid_guest_base_luma_2 */, 224 /* ref:vid_guest_base_luma_3 */};
static const uint32_t GUEST_MAILBOX_WORDS[8] = {
    4 /* ref:vid_guest_mailbox_0 */, 0 /* ref:vid_guest_mailbox_1 */, 0 /* ref:vid_guest_mailbox_2 */,
    1 /* ref:vid_guest_mailbox_3 */, 1 /* ref:vid_guest_mailbox_4 */, 1 /* ref:vid_guest_mailbox_5 */,
    0 /* ref:vid_guest_mailbox_6 */, 0 /* ref:vid_guest_mailbox_7 */};
static const uint64_t GUEST_FNV[GUEST_FIELDS] = {
    UINT64_C(0x9237cfc6a72fe325) /* ref:vid_guest_fnv_s1 */, UINT64_C(0xf2822221ec490325) /* ref:vid_guest_fnv_s2 */,
    UINT64_C(0xf5919c25e1556325) /* ref:vid_guest_fnv_s3 */, UINT64_C(0xdb2d77bccfd6c325) /* ref:vid_guest_fnv_s4 */,
    UINT64_C(0x4d0c804655b46325) /* ref:vid_guest_fnv_s5 */, UINT64_C(0xf7179619ea9d8325) /* ref:vid_guest_fnv_s6 */,
    UINT64_C(0x76c21722bc73e325) /* ref:vid_guest_fnv_s7 */, UINT64_C(0x282f93b8524b4325) /* ref:vid_guest_fnv_s8 */};
#define GUEST_FNV_TOTAL UINT64_C(0x83d3f1f296c72325) /* ref:vid_guest_fnv_total */

/* The failing controls: a planted wrong size, the third field read against the first field's expectation
 * (frame 2 against frame 1, first mismatch at the first byte) and one planted byte at the first row of band 1. */
#define CTL_RESULT_PLANTED 307201u /* ref:vid_guest_ctl_result_planted */
#define CTL_BUFFER_SERIAL 3u /* ref:vid_guest_ctl_buffer_serial */
#define CTL_BUFFER_OFFSET 0u /* ref:vid_guest_ctl_buffer_offset */
#define CTL_BUFFER_OBSERVED 18u /* ref:vid_guest_ctl_buffer_observed */
#define CTL_BUFFER_EXPECTED 16u /* ref:vid_guest_ctl_buffer_expected */
#define CTL_BYTE_SERIAL 1u /* ref:vid_guest_ctl_byte_serial */
#define CTL_BYTE_OFFSET 76800u /* ref:vid_guest_ctl_byte_offset */
#define CTL_BYTE_OBSERVED 80u /* ref:vid_guest_ctl_byte_observed */
#define CTL_BYTE_PLANTED 81u /* ref:vid_guest_ctl_byte_planted */

static uint64_t fnv_bytes(uint64_t h, const uint8_t *p, size_t n) {
    for (size_t i = 0; i < n; ++i) { h ^= p[i]; h *= FNV_PRIME; }
    return h;
}

/* The expected byte at an offset of a latched field of the guest, from the band formula alone. */
static uint8_t guest_expected(unsigned serial, size_t offset) {
    const unsigned frame = (serial + 1u) / 2u, parity = (serial - 1u) % 2u;
    const unsigned band = (unsigned)(offset / ROW_BYTES) / GUEST_ROWS_PER_BAND;
    switch (offset & 3u) {
    case 0: case 2: return (uint8_t)(GUEST_BASE_LUMA[band] + GUEST_LUMA_FRAME_STEP * (frame - 1u) + GUEST_LUMA_PARITY_STEP * parity);
    case 1: return (uint8_t)(GUEST_CB_START + GUEST_CB_STEP * (frame - 1u));
    default: return (uint8_t)(GUEST_CR_START - GUEST_CR_STEP * (frame - 1u));
    }
}

/* The first byte of a latched field that differs from the expectation of a serial, with an optional planted
 * expected value at one offset (the wrong-byte control). */
struct mismatch { int found; size_t offset; unsigned observed, expected; };
static struct mismatch compare_serial(const uint8_t *bytes, unsigned serial, int plant, size_t plant_offset, unsigned plant_value) {
    struct mismatch r = {0, 0, 0, 0};
    for (size_t i = 0; i < FRAME_BYTES; ++i) {
        const unsigned want = (plant && i == plant_offset) ? plant_value : guest_expected(serial, i);
        if (bytes[i] != want) { r.found = 1; r.offset = i; r.observed = bytes[i]; r.expected = want; return r; }
    }
    return r;
}

static int guest_machine(gc_machine **m) {
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_VI, GC_CONTENT_ELF};
    return gc_create_homebrew_ex(&options, vi_fixture, sizeof(vi_fixture), m) == GC_OK;
}

/* Advance the guest field by field to the given serial (each serial seen in turn, none skipped), reading the
 * latched field of serial 1 into first and the latched field of the target serial into last (the same buffer
 * when the target is 1). The target's info is returned in info. */
static int guest_to_serial(gc_machine *m, unsigned target, uint64_t *total, gc_video_info *info, uint8_t *first, uint8_t *last) {
    gc_video_info again;
    for (unsigned s = 1; s <= target; ++s) {
        RUN(advance_to_next_field(m, s - 1u, total, info));
        CHECK(info->field_serial == s);
        if (s == 1 || s == target) {
            uint8_t *into = s == 1 ? first : last;
            poison_info(&again);
            CHECK(gc_read_video(m, &again, into, FRAME_BYTES) == GC_OK && memcmp(&again, info, sizeof(again)) == 0);
            if (s == 1 && target == 1) memcpy(last, first, FRAME_BYTES);
        }
    }
    return 0;
}

/* GUEST-02: every raw byte of every flipped field of the compiled guest equals the band specification. */
static int video_guest_oracle(void) {
    gc_machine *m = NULL;
    gc_video_info info, again;
    gc_progress p;
    uint64_t total = 0, all = FNV_BASIS, bytes_seen = 0;
    uint32_t mailbox[8];
    uint8_t raw[32];
    uint8_t *buf = malloc(FRAME_BYTES + 64u);
    CHECK(buf != NULL);
    CHECK(guest_machine(&m));
    poison_info(&info);
    CHECK(gc_query_video(m, &info) == GC_NO_FRAME);                          /* nothing latched before serial 1 */
    for (unsigned s = 1; s <= GUEST_FIELDS; ++s) {
        RUN(advance_to_next_field(m, s - 1u, &total, &info));                /* no serial is ever skipped */
        CHECK(info.struct_size == sizeof(info) && info.format == GC_VIDEO_YUYV422 && info.flags == 0);
        CHECK(info.field_serial == s && info.parity == (s - 1u) % 2u && info.latch_tick == FIELD_TICKS * s);
        CHECK(info.width == PIC_WIDTH && info.height == PIC_HEIGHT);
        CHECK(info.stride_bytes == ROW_BYTES && info.required_bytes == FRAME_BYTES);
        CHECK(total >= FIELD_RETIRED * s && total - GC_MAX_BUDGET < FIELD_RETIRED * s);
        memset(buf, 0xa5, FRAME_BYTES + 64u);
        poison_info(&again);
        CHECK(gc_read_video(m, &again, buf, FRAME_BYTES + 64u) == GC_OK && memcmp(&again, &info, sizeof(info)) == 0);
        for (size_t i = 0; i < FRAME_BYTES; ++i) CHECK(buf[i] == guest_expected(s, i));
        for (size_t i = FRAME_BYTES; i < FRAME_BYTES + 64u; ++i) CHECK(buf[i] == 0xa5);
        CHECK(fnv_bytes(FNV_BASIS, buf, FRAME_BYTES) == GUEST_FNV[s - 1u]);
        all = fnv_bytes(all, buf, FRAME_BYTES);
        bytes_seen += FRAME_BYTES;
    }
    CHECK(all == GUEST_FNV_TOTAL && bytes_seen == GUEST_TOTAL_BYTES && GUEST_FIELDS == 2u * GUEST_FRAMES);

    /* Completion: the guest reaches its idle loop and its mailbox holds the frame count, no timeout and the
     * vertical position 1 after each of the three flipped wraps, all inside the retired bound. */
    for (unsigned guard = 0; guard < 16; ++guard) {
        CHECK(gc_advance(m, 4096, &p) == GC_OK && p.retired == 4096 && p.stop == GC_BUDGET_EXHAUSTED);
        total += p.retired;
        if (p.pc == GUEST_IDLE) break;
    }
    CHECK(p.pc == GUEST_IDLE && total < GUEST_RETIRED_BOUND);
    CHECK(gc_read_memory(m, GUEST_MAILBOX, raw, sizeof(raw)) == GC_OK);
    for (size_t i = 0; i < COUNT(mailbox); ++i) {
        mailbox[i] = (uint32_t)raw[4 * i] << 24 | (uint32_t)raw[4 * i + 1] << 16 | (uint32_t)raw[4 * i + 2] << 8 | raw[4 * i + 3];
        CHECK(mailbox[i] == GUEST_MAILBOX_WORDS[i]);
    }
    gc_destroy(m);
    free(buf);
    return 0;
}

/* ---- Split invariance --------------------------------------------------------------------------------
 *
 * One hash per latch over (serial, parity, flags, format, geometry, latch tick, FNV-1a-64 of the latched
 * bytes). The guest and four hand programs run for a fixed number of retired instructions under four call
 * schedules, querying after every call; the logs must be identical (the one-instruction schedule covers the first
 * two fields of the long programs, see schedule_limit). */
enum { PROG_GUEST, PROG_TRACER, PROG_LATE, PROG_FLIP, PROG_HALF, PROG_COUNT };
static const char *const program_names[PROG_COUNT] = {"guest", "tracer", "late_write", "live_flip", "half_line"};
static const uint32_t schedules[4][5] = {{1}, {17}, {4096}, {1, 17, 4096, 3, 4095}};
static const unsigned schedule_lengths[4] = {1, 1, 1, 5};
struct latch_log { unsigned count; uint64_t hash[128], digest[128]; };

static uint64_t program_limit(unsigned prog) {
    switch (prog) {
    case PROG_GUEST: return GUEST_RETIRED_BOUND;                       /* all eight latches and the idle loop */
    case PROG_TRACER: return 4u * FIELD_RETIRED + 1000u;
    case PROG_LATE: return 3u * FIELD_RETIRED + 1000u;
    case PROG_FLIP: return 4u * FIELD_RETIRED + 1000u;
    default: return FIELD_RETIRED + 60u * HALF_RETIRED;                /* 61 latches of one-half-line fields */
    }
}

static unsigned program_latches(unsigned prog) {
    switch (prog) {
    case PROG_GUEST: return GUEST_FIELDS;
    case PROG_TRACER: return 4u;
    case PROG_LATE: return 3u;
    case PROG_FLIP: return 4u;
    default: return 61u;
    }
}

static int make_program(unsigned prog, gc_machine **m) {
    uint32_t words[64];
    size_t n;
    switch (prog) {
    case PROG_GUEST: return guest_machine(m);
    case PROG_TRACER: return build_ex(tracer_words, COUNT(tracer_words), GC_PROFILE_HOMEBREW_VI, m);
    case PROG_LATE: n = late_write_words(words); return build_ex(words, n, GC_PROFILE_HOMEBREW_VI, m);
    case PROG_FLIP: n = flip_words(words); return n && build_data(words, n, &blob_sets[SET_FLIP], m);
    default: return build_ex(half_line_words, COUNT(half_line_words), GC_PROFILE_HOMEBREW_VI, m);
    }
}

static uint64_t fnv_u64(uint64_t h, uint64_t value) {
    uint8_t bytes[8];
    for (unsigned i = 0; i < 8; ++i) bytes[i] = (uint8_t)(value >> (8u * i));
    return fnv_bytes(h, bytes, sizeof(bytes));
}

static uint64_t latch_hash(const gc_video_info *i, uint64_t digest) {
    const uint64_t fields[] = {i->field_serial, i->parity, i->flags, i->format, i->width, i->height, i->stride_bytes,
                               i->required_bytes, i->latch_tick, digest};
    uint64_t h = FNV_BASIS;
    for (size_t k = 0; k < COUNT(fields); ++k) h = fnv_u64(h, fields[k]);
    return h;
}

/* The one-instruction schedule costs one call per retired instruction, so the long programs run it only through
 * their first two fields; the one-half-line program, and every program under the three other schedules, run to
 * the full limit. The logs are compared over the latches both runs saw. */
static uint64_t schedule_limit(unsigned prog, unsigned schedule) {
    const uint64_t prefix = 2u * FIELD_RETIRED + 1000u;
    return schedule == 0 && prog != PROG_HALF && prefix < program_limit(prog) ? prefix : program_limit(prog);
}

static int log_run(unsigned prog, unsigned schedule, uint8_t *buf, struct latch_log *log) {
    gc_machine *m = NULL;
    gc_progress p;
    gc_video_info info, again;
    uint64_t total = 0, seen = 0;
    const uint64_t limit = schedule_limit(prog, schedule);
    unsigned step = 0;
    CHECK(make_program(prog, &m));
    log->count = 0;
    while (total < limit) {
        uint32_t n = schedules[schedule][step++ % schedule_lengths[schedule]];
        if (n > limit - total) n = (uint32_t)(limit - total);
        CHECK(gc_advance(m, n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);
        total += n;
        poison_info(&info);
        const gc_status status = gc_query_video(m, &info);
        if (status == GC_NO_FRAME) { CHECK(seen == 0); continue; }
        CHECK(status == GC_OK);
        if (info.field_serial == seen) continue;
        CHECK(info.field_serial == seen + 1u);                              /* no serial is skipped */
        seen = info.field_serial;
        uint64_t digest = FNV_BASIS;
        if (info.required_bytes) {
            poison_info(&again);
            CHECK(info.required_bytes <= MAX_FRAME);
            CHECK(gc_read_video(m, &again, buf, info.required_bytes) == GC_OK && memcmp(&again, &info, sizeof(info)) == 0);
            digest = fnv_bytes(FNV_BASIS, buf, info.required_bytes);
        }
        CHECK(log->count < COUNT(log->hash));
        log->digest[log->count] = digest;
        log->hash[log->count++] = latch_hash(&info, digest);
    }
    gc_destroy(m);
    return 0;
}

static int video_split_invariance(void) {
    static struct latch_log logs[4];
    uint8_t *buf = malloc(MAX_FRAME);
    CHECK(buf != NULL);
    for (unsigned prog = 0; prog < PROG_COUNT; ++prog) {
        for (unsigned schedule = 0; schedule < 4; ++schedule) {
            if (log_run(prog, schedule, buf, &logs[schedule])) {
                fprintf(stderr, "program %s, schedule %u\n", program_names[prog], schedule);
                return 1;
            }
        }
        CHECK(logs[0].count == (prog == PROG_HALF ? program_latches(prog) : 2u));
        for (unsigned schedule = 1; schedule < 4; ++schedule) {
            CHECK(logs[schedule].count == program_latches(prog));
            for (unsigned k = 0; k < logs[0].count; ++k) CHECK(logs[schedule].hash[k] == logs[0].hash[k]);
        }
        for (unsigned schedule = 2; schedule < 4; ++schedule)               /* the full-length schedules agree fully */
            for (unsigned k = 0; k < logs[1].count; ++k) CHECK(logs[schedule].hash[k] == logs[1].hash[k]);
        if (prog == PROG_GUEST)                                              /* and the bytes are the oracle's */
            for (unsigned k = 0; k < GUEST_FIELDS; ++k) CHECK(logs[2].digest[k] == GUEST_FNV[k]);
    }
    free(buf);
    return 0;
}

/* ---- Controls that must fail -------------------------------------------------------------------------- */

/* Tearing control: a hand program with two whole buffers (A at 0x00100000, B at 0x00108000, 32 x 240 samples,
 * source row step 128 bytes, bottom base one row of 64 bytes above the top base) flips both bases to buffer B
 * at the given retired index. */
#define TEAR_BYTES SMALL_REQUIRED
static size_t tear_words(uint64_t store_index, uint32_t *words) {
    static const uint16_t regs[8] = {0x0F06, 0x0001, 0x0100, 0x0204, 0x0010, 0x0000, 0x0010, 0x0040};
    static const uint32_t to_b[] = {ADDI(5, 0, 0), ORI(5, 5, 0x8000), STH(5, 4, 0x1E), ORI(5, 5, 0x0040), STH(5, 4, 0x26), B(0)};
    return delayed_words(regs, store_index, to_b, COUNT(to_b), words);
}

/* The model of one field of buffer (0 = A, 1 = B): row r of parity p starts at base + p * 64 + r * 128. */
static void tear_model(unsigned buffer, unsigned parity, uint8_t *out) {
    const struct blob_set *set = &blob_sets[SET_TEAR];
    const uint32_t base = UINT32_C(0x00100000) + buffer * UINT32_C(0x8000) + parity * 64u;
    for (uint32_t row = 0; row < 240u; ++row)
        for (uint32_t col = 0; col < 64u; ++col) out[row * 64u + col] = model_byte(set, base + row * 128u + col);
}

/* The untorn comparison: both fields of a pair must come from the same buffer. */
static int untorn_pair(const uint8_t *top, const uint8_t *bottom, uint8_t *model) {
    for (unsigned buffer = 0; buffer < 2; ++buffer) {
        tear_model(buffer, 0, model);
        const int top_ok = memcmp(top, model, TEAR_BYTES) == 0;
        tear_model(buffer, 1, model);
        if (top_ok && memcmp(bottom, model, TEAR_BYTES) == 0) return 1;
    }
    return 0;
}

/* Run a tear program to serial 4 and keep the four fields (TEAR_BYTES each). */
static int tear_fields(uint64_t store_index, uint8_t *fields) {
    uint32_t words[64];
    gc_machine *m = NULL;
    gc_video_info info;
    uint64_t total = 0;
    const size_t n = tear_words(store_index, words);
    CHECK(n != 0 && build_data(words, n, &blob_sets[SET_TEAR], &m));
    for (unsigned s = 1; s <= 4; ++s) {
        RUN(advance_to_next_field(m, s - 1u, &total, &info));
        CHECK(info.field_serial == s && info.flags == 0 && info.width == 32u && info.height == 240u);
        CHECK(info.required_bytes == TEAR_BYTES);
        CHECK(gc_read_video(m, &info, fields + (size_t)(s - 1u) * TEAR_BYTES, TEAR_BYTES) == GC_OK);
    }
    gc_destroy(m);
    return 0;
}

/* GUEST-02 controls: each of these must be detected as a mismatch, with the exact numbers. */
static int video_controls(void) {
    uint8_t *torn = malloc(4u * TEAR_BYTES), *ordered = malloc(4u * TEAR_BYTES);
    uint8_t *model = malloc(TEAR_BYTES), *other = malloc(TEAR_BYTES);
    uint8_t *first = malloc(FRAME_BYTES), *third = malloc(FRAME_BYTES);
    gc_machine *m = NULL;
    gc_video_info info;
    uint64_t total = 0;
    CHECK(torn && ordered && model && other && first && third);

    /* Tearing: bases flipped between the two fields of a pair (after the first latch, before the second) give
     * a pair that is neither buffer's picture; the same flip placed between two pairs gives two untorn pairs. */
    RUN(tear_fields(FIELD_RETIRED + 1000u, torn));
    RUN(tear_fields(2u * FIELD_RETIRED + 1000u, ordered));
    tear_model(0, 0, model); tear_model(1, 0, other);
    CHECK(memcmp(torn, model, TEAR_BYTES) == 0 && memcmp(torn, other, TEAR_BYTES) != 0);       /* serial 1 is A */
    tear_model(0, 1, model); tear_model(1, 1, other);
    CHECK(memcmp(torn + TEAR_BYTES, other, TEAR_BYTES) == 0 && memcmp(torn + TEAR_BYTES, model, TEAR_BYTES) != 0);  /* serial 2 is B */
    CHECK(!untorn_pair(torn, torn + TEAR_BYTES, model));                                       /* the torn pair is rejected */
    CHECK(untorn_pair(torn + 2u * TEAR_BYTES, torn + 3u * TEAR_BYTES, model));                  /* both fields of B: accepted */
    CHECK(untorn_pair(ordered, ordered + TEAR_BYTES, model));                                   /* both fields of A: accepted */
    CHECK(untorn_pair(ordered + 2u * TEAR_BYTES, ordered + 3u * TEAR_BYTES, model));            /* both fields of B: accepted */
    CHECK(memcmp(ordered, ordered + 2u * TEAR_BYTES, TEAR_BYTES) != 0);                         /* A and B really differ */

    /* The compiled guest through serial 3: frame 1 top, and frame 2 top read from the other buffer. */
    CHECK(guest_machine(&m));
    RUN(guest_to_serial(m, CTL_BUFFER_SERIAL, &total, &info, first, third));
    CHECK(info.field_serial == CTL_BUFFER_SERIAL && info.required_bytes == FRAME_BYTES);
    CHECK(!compare_serial(first, 1, 0, 0, 0).found && !compare_serial(third, CTL_BUFFER_SERIAL, 0, 0, 0).found);

    /* Wrong buffer: serial 3 compared with frame 1's expectation differs at the very first byte. */
    struct mismatch wrong = compare_serial(third, 1, 0, 0, 0);
    CHECK(wrong.found && wrong.offset == CTL_BUFFER_OFFSET && wrong.observed == CTL_BUFFER_OBSERVED && wrong.expected == CTL_BUFFER_EXPECTED);
    /* Wrong byte: one planted expected value at the first byte of band 1 is found exactly there, and only there. */
    wrong = compare_serial(first, CTL_BYTE_SERIAL, 1, CTL_BYTE_OFFSET, CTL_BYTE_PLANTED);
    CHECK(wrong.found && wrong.offset == CTL_BYTE_OFFSET && wrong.observed == CTL_BYTE_OBSERVED && wrong.expected == CTL_BYTE_PLANTED);
    first[CTL_BYTE_OFFSET] = (uint8_t)CTL_BYTE_PLANTED;
    wrong = compare_serial(first, CTL_BYTE_SERIAL, 0, 0, 0);
    CHECK(wrong.found && wrong.offset == CTL_BYTE_OFFSET && wrong.observed == CTL_BYTE_PLANTED && wrong.expected == CTL_BYTE_OBSERVED);
    /* Wrong result: the required size of a field is not one byte more. */
    CHECK(info.required_bytes != CTL_RESULT_PLANTED && CTL_RESULT_PLANTED == FRAME_BYTES + 1u);

    gc_destroy(m);
    free(torn); free(ordered); free(model); free(other); free(first); free(third);
    return 0;
}

/* ---- MMIO/VI write-stream fuzz ------------------------------------------------------------------------
 *
 * Streamed hostile programming of the picture and timing registers, through the public API only. One fixed
 * interpreter (lis, ori, addi, lhz, lwz, cmplw, bc, add, mtctr, bdnz, sth and b, all implemented forms) walks a
 * list of records in a data section: a 16-bit register offset, a 16-bit value and a delay count, so the seeds
 * vary data only. A record retires 10 instructions plus its delay, and its store is instruction number
 * (instructions before the record) + delay + 8, which lets the generator place a store at an exact retired
 * index. The generator is a fixed-seed xorshift32; every value is drawn from pools of boundary values (display
 * enable, non-interlace, 3D and format bits; active lines 0, 1, 240, 576, 577, 1023; picture words per line 0, 1,
 * 40, 45, 46, 127; source step 0, 1, 80, 255; horizontal scale bit 12; base halves with the page-offset flag on
 * and off, x offset 0 and 1, addresses at and past the RAM end and odd addresses; blanking halves that give
 * fields of a few half-lines) or is any 16-bit value. The pixels come from a closed-form pattern in data sections
 * the bases point at. The writes include the four right-hand base halves and some storage-only registers, which
 * must change nothing.
 *
 * Every program runs under budgets 4096 and 17 and the first FUZZ_SHADOWED programs also under budget 1. After
 * every call the status is GC_OK or GC_NO_FRAME (no frame before the first field end), required_bytes is at
 * most 829,440 and equals stride_bytes x height, the serial never skips or decreases, and a blank frame reads as
 * zeros. The per-latch hash (info and the FNV-1a-64 of the bytes) must be equal under every schedule. Every latch
 * of the budget-4096 run and of the budget-1 run is also checked against the program's own timeline: the generator
 * knows the retired index of every store it wrote, so the registers at a latch are the stores up to instruction
 * number tick / 3, the latch tick is the chain of field lengths (three times the equalization half-lines plus the
 * pre- and post-blanking half-lines of that parity plus twice the active lines, and 525 outside 1 to 2047), and the
 * test's own writing of the geometry rule and the pattern give the info and every byte. The budget-1 run also
 * shadows every retired register store: when the program counter reported by the previous call is the store word,
 * that store retires in the next one-instruction call and its offset, value and retired index are read from the
 * registers and the call count, and the registers seen must equal the timeline's at every latch, which proves the
 * timeline against the machine's own retirement.
 *
 * Reach. The first field is always nominal (timing registers apply at a field start), so every program idles
 * 2.7 million instructions first. A latch reads the live active-lines register and the next field starts at the
 * same boundary with it as its length, so a tall frame is always followed by a long field: tall programs
 * (every sixth) latch once, at the first field end, with stores placed around that end; the others shorten the
 * fields to a few half-lines and stream records through many latches. The ASan and UBSan lane is the
 * out-of-bounds oracle, and the non-vacuity gates fail the case when a class of frame never occurred. */
#define FUZZ_SEED UINT32_C(0x2f6e2b1d)
#define FUZZ_PROGRAMS 48u
#define FUZZ_SHADOWED 8u
#define FUZZ_TALL_EVERY 6u
#define FUZZ_MAX_RECORDS 120u
#define FUZZ_REC_BYTES 1024u
#define FUZZ_MAX_LATCHES 96u
#define FUZZ_RAM_BYTES UINT32_C(25165824) /* ref:vid_ram_bytes */
#define FUZZ_MAX_WIDTH 720u /* ref:vid_max_width */
#define FUZZ_MAX_HEIGHT 576u /* ref:vid_max_height */
#define FUZZ_FIELD_MAX 2047u /* ref:vid_field_max_half_lines */
#define FUZZ_FIELD_NOMINAL 525u /* ref:vid_field_half_lines */
#define FUZZ_TALL_HEIGHT 100u
#define FUZZ_TICKS_PER_RETIRED UINT32_C(3) /* ref:vid_ticks_per_retired */

#define LHZ(rt, ra, d) OP_D(40, rt, ra, d)
#define LWZ(rt, ra, d) OP_D(32, rt, ra, d)
#define ADD(rt, ra, rb) ((UINT32_C(31) << 26) | ((uint32_t)(rt) << 21) | ((uint32_t)(ra) << 16) | \
                         ((uint32_t)(rb) << 11) | (UINT32_C(266) << 1))
#define CMPLW(ra, rb) ((UINT32_C(31) << 26) | ((uint32_t)(ra) << 16) | ((uint32_t)(rb) << 11) | (UINT32_C(32) << 1))
#define BEQ(disp) BC(12, 2, disp)
#define FZ_REC_ADDR UINT32_C(0x80008000)
#define FZ_INIT_WORDS 6u                                   /* instructions before the first record */
#define FZ_STH_ADDR (ENTRY + 4u * 14u)                     /* the store word of the interpreter */

/* r4 the VI block, r5 the record pointer, r10 the end mark 0xFFFF; r6 offset, r7 value, r8 delay, r9 address. */
static const uint32_t fz_text[] = {
    LADDR(4, VI_BASE), LADDR(5, FZ_REC_ADDR), ADDI(10, 0, 0), ORI(10, 10, 0xffff),                 /* words 0 to 5 */
    LHZ(6, 5, 0), LHZ(7, 5, 2), LWZ(8, 5, 4), CMPLW(6, 10), BEQ(28),                               /* 6 to 10 */
    ADD(9, 4, 6), MTCTR(8), BDNZ(0), STH(7, 9, 0), ADDI(5, 5, 8), B(-40),                          /* 11 to 16 */
    B(0),                                                                                          /* 17: idle */
};

struct fz_prog {
    uint8_t records[FUZZ_REC_BYTES];                       /* big-endian: offset, value, delay; offset 0xFFFF ends */
    uint64_t at[FUZZ_MAX_RECORDS];                         /* the retired index of each record's store */
    unsigned count, tall, valid_pct, overflow, top_pair, bottom_pair;
    uint64_t index, last, limit;                           /* before the next record; the last store; the run length */
    uint32_t seed;
};

static struct fz_prog fz_prog;
static uint8_t fz_text_bytes[4u * COUNT(fz_text)];
static struct blob fz_blobs[5] = {
    {UINT32_C(0x00008000), FUZZ_REC_BYTES, 0u, fz_prog.records},
    {UINT32_C(0x00100000), 0x80000u, UINT32_C(0x1b873593), NULL},
    {UINT32_C(0x01000000), 0x40000u, UINT32_C(0x5bd1e995), NULL},
    {UINT32_C(0x017F0000), 0x10000u, UINT32_C(0x2468ace1), NULL},
    {UINT32_C(0x00003100), (uint32_t)sizeof(fz_text_bytes), 0u, fz_text_bytes},
};
static const struct blob_set fz_build_set = {fz_blobs, 4}, fz_model_set = {fz_blobs, 5};
static uint8_t fz_image[1u << 20];
static size_t fz_image_size;
static uint32_t fz_rec_offset;

static uint32_t fz_next(uint32_t *s) {
    uint32_t x = *s;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    *s = x;
    return x;
}
static uint32_t fz_below(struct fz_prog *p, uint32_t n) { return fz_next(&p->seed) % n; }

/* Base halves: the top-left high half carries the page-offset flag and the x offset, the others only address bits. */
struct fz_base { uint16_t hi, lo; };
static const struct fz_base fz_bases[] = {
    {0x0010, 0x0000}, {0x0010, 0x0500}, {0x0010, 0x2000}, {0x0010, 0x0001}, {0x0017, 0xF800}, {0x0000, 0x3100},
    {0x0000, 0x8000}, {0x00FF, 0xFFFE}, {0x1008, 0x0000}, {0x1008, 0x0100}, {0x100B, 0xF800}, {0x100B, 0x9AC0},
    {0x100B, 0xFF80}, {0x100C, 0x0000}, {0x100C, 0x0001}, {0x10FF, 0xFFFF}, {0x1008, 0x8000},
};
static const unsigned fz_good_bases[] = {0, 1, 2, 4, 8, 9, 11, 12, 0, 8};

static void fz_emit(struct fz_prog *p, unsigned offset, unsigned value, uint64_t delay) {
    if (p->count >= FUZZ_MAX_RECORDS) { p->overflow = 1; return; }
    uint8_t *r = p->records + 8u * p->count;
    r[0] = (uint8_t)(offset >> 8); r[1] = (uint8_t)offset; r[2] = (uint8_t)(value >> 8); r[3] = (uint8_t)value;
    put(r + 4, (uint32_t)delay);
    p->last = p->at[p->count++] = p->index + delay + 8u;
    p->index += 10u + delay;
}

/* A store that retires as instruction number store_index, or as early as the record format allows. */
static void fz_emit_at(struct fz_prog *p, unsigned offset, unsigned value, uint64_t store_index) {
    fz_emit(p, offset, value, store_index >= p->index + 9u ? store_index - 8u - p->index : 1u);
}

static unsigned fz_choose(struct fz_prog *p, const uint16_t *good, unsigned ngood, const uint16_t *bad, unsigned nbad) {
    const uint32_t r = fz_next(&p->seed);
    if (r % 32u == 0u) return (r >> 8) & 0xffffu;                   /* any 16-bit value */
    return (r >> 5) % 100u < p->valid_pct ? good[(r >> 12) % ngood] : bad[(r >> 12) % nbad];
}

static unsigned fz_pair(struct fz_prog *p) {
    return fz_below(p, 100u) < p->valid_pct ? fz_good_bases[fz_below(p, COUNT(fz_good_bases))] : fz_below(p, COUNT(fz_bases));
}

/* A picture register half: display control, horizontal scale, stride, the four left halves and the right halves. */
static unsigned fz_picture_half(struct fz_prog *p, unsigned offset) {
    static const uint16_t dcr_good[] = {0x0001, 0x0003, 0x00F1, 0x00F3, 0x0001};
    static const uint16_t dcr_bad[] = {0x0000, 0x0002, 0x0004, 0x0005, 0x0008, 0x0009, 0x0100, 0x0101, 0x0201, 0x0301, 0x03FF, 0xFFFF};
    static const uint16_t hsr_good[] = {0x0100, 0x0100, 0x0101, 0x01FF};
    static const uint16_t hsr_bad[] = {0x0000, 0x1100, 0x11FF, 0x1000, 0xFFFF};
    static const uint16_t words_good[] = {1, 8, 20, 40, 40, 45, 45};
    static const uint16_t words_bad[] = {0, 46, 47, 64, 127};
    static const uint16_t step_good[] = {0, 1, 2, 40, 45, 80};
    static const uint16_t step_bad[] = {0x28, 0xFF, 0x7F, 0x80, 0x81};
    unsigned value;
    switch (offset) {
    case 0x02: return fz_choose(p, dcr_good, COUNT(dcr_good), dcr_bad, COUNT(dcr_bad));
    case 0x4A: return fz_choose(p, hsr_good, COUNT(hsr_good), hsr_bad, COUNT(hsr_bad));
    case 0x48:
        value = fz_choose(p, words_good, COUNT(words_good), words_bad, COUNT(words_bad)) << 8;
        value |= fz_choose(p, step_good, COUNT(step_good), step_bad, COUNT(step_bad)) & 0xffu;
        return fz_below(p, 16u) == 0 ? value | 0x8000u : value;
    case 0x1C: case 0x1E:
        if (fz_below(p, 4u) == 0) p->top_pair = fz_pair(p);
        value = offset == 0x1C ? fz_bases[p->top_pair].hi : fz_bases[p->top_pair].lo;
        if (offset == 0x1C && fz_below(p, 100u) >= p->valid_pct && fz_below(p, 2u) == 0) value |= fz_below(p, 16u) << 8;
        return value;
    case 0x24: case 0x26:
        if (fz_below(p, 4u) == 0) p->bottom_pair = fz_pair(p);
        return offset == 0x24 ? ((fz_bases[p->bottom_pair].hi & 0xffu) | (fz_below(p, 32u) << 8)) : fz_bases[p->bottom_pair].lo;
    default: return fz_next(&p->seed) & 0xffffu;                    /* the four right-hand halves */
    }
}

/* A timing register half: the vertical timing register (lines and equalization) or one blanking half. */
static unsigned fz_timing_half(struct fz_prog *p, unsigned offset, int tall_lines) {
    static const uint16_t blanking[] = {0, 0, 1, 1, 1, 2, 3};
    static const uint16_t boundary[] = {0x03FF, 0x0400, 0xFFFF, 0x0000};
    static const uint16_t lines_short[] = {1, 1, 1, 2, 2, 0, 3};
    static const uint16_t lines_tall[] = {100, 240, 576, 577, 1023, 241};
    static const uint16_t equalization[] = {0, 0, 0, 0, 0, 1, 1, 2};
    if (offset == 0x00) {
        const unsigned lines = tall_lines ? lines_tall[fz_below(p, COUNT(lines_tall))] : lines_short[fz_below(p, COUNT(lines_short))];
        const unsigned value = (lines << 4) | equalization[fz_below(p, COUNT(equalization))];
        return fz_below(p, 24u) == 0 ? value | 0xC000u : value;
    }
    return fz_below(p, 24u) == 0 ? boundary[fz_below(p, COUNT(boundary))] : blanking[fz_below(p, COUNT(blanking))];
}

/* One register store drawn from every kind the stream writes. */
static void fz_random_store(struct fz_prog *p, uint64_t delay, int allow_tall) {
    static const uint8_t offsets[] = {0x00, 0x00, 0x02, 0x02, 0x48, 0x48, 0x4A, 0x1C, 0x1C, 0x1E, 0x1E, 0x24, 0x24, 0x26, 0x26,
                                      0x20, 0x22, 0x28, 0x2A, 0x0C, 0x0E, 0x10, 0x12, 0x14, 0x16, 0x18, 0x1A, 0x04, 0x08, 0x0A};
    const unsigned offset = offsets[fz_below(p, COUNT(offsets))];
    unsigned value;
    if (offset == 0x00 || offset == 0x0C || offset == 0x0E || offset == 0x10 || offset == 0x12)
        value = fz_timing_half(p, offset, allow_tall && fz_below(p, 24u) == 0);
    else if (offset == 0x14 || offset == 0x16 || offset == 0x18 || offset == 0x1A || offset == 0x04 || offset == 0x08 || offset == 0x0A)
        value = fz_next(&p->seed) & 0xffffu;                                /* storage only: must change nothing */
    else value = fz_picture_half(p, offset);
    fz_emit(p, offset, value, delay);
}

static uint64_t fz_delay(struct fz_prog *p) {
    const uint32_t kind = fz_below(p, 20u);
    if (kind < 3u) return 1u + fz_below(p, 6u);                              /* a burst */
    if (kind < 6u) return 7u + fz_below(p, 194u);
    if (kind < 11u) return 200u + fz_below(p, 4949u);
    return 5148u + fz_below(p, 6853u);                                       /* up to about two half-lines */
}

/* Program k: the prelude writes the twelve registers the geometry and the timing read, so the shadow knows them all
 * before the first latch; then two or three stores around the first field end (from eight instructions before it
 * to four after it, at least eleven apart); then, for the short programs, a record stream through many latches. */
static void fz_generate(unsigned k, struct fz_prog *p) {
    static const uint8_t prelude[] = {0x00, 0x0C, 0x0E, 0x10, 0x12, 0x02, 0x48, 0x4A, 0x1C, 0x1E, 0x24, 0x26};
    static const uint8_t around[] = {0x1C, 0x1E, 0x24, 0x26, 0x48, 0x02, 0x4A, 0x00, 0x1E, 0x26};
    static const uint16_t tall_lines[] = {240, 100, 576, 240, 300, 577, 576, 150};
    static const uint16_t nominal[] = {0x0003, 0x0018, 0x0002, 0x0019};     /* blanking halves of a 525-half-line field */
    const unsigned cycle = k / FUZZ_TALL_EVERY;
    unsigned lines = 0;
    memset(p, 0, sizeof(*p));
    p->seed = FUZZ_SEED + (k + 1u) * UINT32_C(0x9E3779B9);
    for (unsigned i = 0; i < 4; ++i) fz_next(&p->seed);
    p->index = FZ_INIT_WORDS;
    p->tall = k % FUZZ_TALL_EVERY == 0u;
    p->valid_pct = 90u;
    p->top_pair = p->bottom_pair = fz_good_bases[fz_below(p, COUNT(fz_good_bases))];
    if (p->tall) {
        lines = tall_lines[cycle % COUNT(tall_lines)];
        if (lines >= 500u) p->top_pair = p->bottom_pair = cycle % 2u ? 0u : 11u;   /* 720 x 576 low in RAM, or at its end */
        else if (cycle % 2u) p->top_pair = p->bottom_pair = 8u;                    /* the page-offset path */
    }
    for (unsigned i = 0; i < COUNT(prelude); ++i) {
        const unsigned offset = prelude[i];
        const uint64_t delay = 1u + fz_below(p, 5u);
        if (p->tall) {
            const unsigned value = offset == 0x00 ? (lines << 4) | 6u : offset == 0x0C ? nominal[0] : offset == 0x0E ? nominal[1]
                                 : offset == 0x10 ? nominal[2] : offset == 0x12 ? nominal[3] : offset == 0x02 ? 0x0001u
                                 : offset == 0x48 ? (lines >= 500u ? 0x2D2Du : 0x2828u) : offset == 0x4A ? 0x0100u
                                 : offset == 0x1C ? fz_bases[p->top_pair].hi : offset == 0x1E ? fz_bases[p->top_pair].lo
                                 : offset == 0x24 ? (fz_bases[p->bottom_pair].hi & 0xffu) : fz_bases[p->bottom_pair].lo;
            fz_emit(p, offset, value, delay);
        } else if (offset == 0x00) {
            fz_emit(p, offset, fz_timing_half(p, offset, 0), delay);
        } else if (offset == 0x0C || offset == 0x0E || offset == 0x10 || offset == 0x12) {
            fz_emit(p, offset, fz_timing_half(p, offset, 0), delay);
        } else {
            fz_emit(p, offset, fz_picture_half(p, offset), delay);
        }
    }
    p->valid_pct = p->tall ? 88u : 60u;
    uint64_t store = FIELD_RETIRED - 8u + fz_below(p, 13u);
    const unsigned stores = 2u + fz_below(p, 2u);
    for (unsigned i = 0; i < stores; ++i) {
        const unsigned offset = around[fz_below(p, COUNT(around))];
        const unsigned value = offset == 0x00 ? fz_timing_half(p, 0x00, p->tall && fz_below(p, 2u) == 0) : fz_picture_half(p, offset);
        fz_emit_at(p, offset, value, store);
        store = p->last + 1u + fz_below(p, 6u);
    }
    if (p->tall) {
        p->limit = p->last + 64u;
    } else {
        p->valid_pct = 85u;
        const unsigned records = 40u + fz_below(p, 25u);
        for (unsigned i = 0; i < records; ++i) fz_random_store(p, fz_delay(p), 1);
        p->limit = p->last + 4u * HALF_RETIRED;
    }
    if (p->count < FUZZ_MAX_RECORDS) { p->records[8u * p->count] = 0xff; p->records[8u * p->count + 1u] = 0xff; }
}

/* ---- The test's own model of the registers: shadow, geometry rule and field length ---- */

struct fz_geo { unsigned tier; uint32_t width, height, stride, required, base, step; };   /* tier 0 valid, 1 mode, 2 bounds, 3 address */

static struct fz_geo fz_geometry(const uint16_t *r, unsigned parity) {
    struct fz_geo g = {1u, 0, 0, 0, 0, 0, 0};
    const uint32_t dcr = r[0x02 >> 1], hsr = r[0x4A >> 1], picture = r[0x48 >> 1], top_high = r[0x1C >> 1];
    if ((dcr & 0x1u) == 0u || (dcr & 0x4u) != 0u || (dcr & 0x8u) != 0u || ((dcr >> 8) & 0x3u) != 0u ||
        (hsr & 0x1000u) != 0u || ((top_high >> 8) & 0xFu) != 0u)
        return g;
    g.tier = 2u;
    const uint32_t words = (picture >> 8) & 0x7Fu, lines = (r[0x00 >> 1] >> 4) & 0x3FFu;
    if (words == 0u || words * 16u > FUZZ_MAX_WIDTH || lines == 0u || lines > FUZZ_MAX_HEIGHT) return g;
    g.width = words * 16u; g.height = lines; g.stride = g.width * 2u; g.required = g.stride * g.height;
    g.tier = 3u;
    const uint32_t high = r[(parity ? 0x24u : 0x1Cu) >> 1] & 0xFFu, low = r[(parity ? 0x26u : 0x1Eu) >> 1];
    const uint64_t field = ((uint64_t)high << 16) | low;
    const uint64_t base = (top_high & 0x1000u) ? field << 5 : field;
    const uint64_t step = (uint64_t)(picture & 0xFFu) * 32u;
    const uint64_t last_row = (uint64_t)(g.height - 1u) * step;
    if ((base & 1u) != 0u || base > FUZZ_RAM_BYTES || last_row + g.stride > FUZZ_RAM_BYTES - base) return g;
    g.tier = 0u; g.base = (uint32_t)base; g.step = (uint32_t)step;
    return g;
}

/* Half-lines of the field of the given parity, from the timing registers latched at its start. */
static uint32_t fz_field_len(const uint16_t *r, unsigned parity) {
    const uint32_t vtr = r[0x00 >> 1], equalization = vtr & 0xFu, lines = (vtr >> 4) & 0x3FFu;
    const uint32_t post = r[(parity ? 0x10u : 0x0Cu) >> 1] & 0x3FFu, pre = r[(parity ? 0x12u : 0x0Eu) >> 1] & 0x3FFu;
    const uint32_t length = 3u * equalization + pre + 2u * lines + post;
    return length >= 1u && length <= FUZZ_FIELD_MAX ? length : FUZZ_FIELD_NOMINAL;
}

struct fz_log { unsigned count; uint64_t hash[FUZZ_MAX_LATCHES]; };
struct fz_counts {
    unsigned latches, nonblank, blank_geometry, blank_zero, too_small, tall, max_frame, multi;      /* every program, by info */
    unsigned modeled, m_poff;                                                                      /* every program, by the timeline */
    unsigned s_latches, s_nonblank, s_blank_geometry, s_blank_zero, s_poff, s_tall;                /* shadowed, by the registers */
};
struct fz_ctx {
    gc_machine *m;
    const struct fz_prog *prog;
    uint16_t now[0x40];                                    /* the registers as the budget-1 shadow saw them, by offset / 2 */
    uint16_t before[0x40];                                 /* the timeline's registers at the previous latch */
    uint64_t prev_tick;
    int shadowed, probe;
    struct fz_counts *c;
    struct fz_log *log;
    uint8_t *buf;
};

static int fz_all(const uint8_t *p, uint8_t value, size_t n) {
    for (size_t i = 0; i < n; ++i) if (p[i] != value) return 0;
    return 1;
}

/* The registers a program has written by the retired instruction number index, from the records the generator wrote:
 * the timeline of the stores, which the budget-1 shadow checks against the machine's own retirement. */
static void fz_state_at(const struct fz_prog *p, uint64_t index, uint16_t *state) {
    memset(state, 0, 0x40u * sizeof(state[0]));
    for (unsigned i = 0; i < p->count && p->at[i] <= index; ++i)
        state[(p->records[8u * i] << 8 | p->records[8u * i + 1u]) >> 1] = (uint16_t)(p->records[8u * i + 2u] << 8 | p->records[8u * i + 3u]);
}

/* A latch against the timeline: the latch tick is the chain of field lengths, the boundary is instruction number
 * tick / 3 and every store up to and including it is in the latch, the info is what the geometry rule gives for
 * those registers and the bytes are the pattern at the computed address. When the budget-1 shadow ran, the registers
 * it saw retire must be exactly those of the timeline. */
static int fz_expect(struct fz_ctx *x, const gc_video_info *info, unsigned parity) {
    uint16_t now[0x40];
    const uint64_t want_tick = info->field_serial == 1u
        ? FIELD_TICKS : x->prev_tick + (uint64_t)fz_field_len(x->before, parity) * HALF_TICKS;
    CHECK(info->latch_tick == want_tick);
    fz_state_at(x->prog, want_tick / FUZZ_TICKS_PER_RETIRED, now);
    if (x->shadowed) CHECK(memcmp(now, x->now, sizeof(now)) == 0);
    const struct fz_geo g = fz_geometry(now, parity);
    CHECK(info->flags == (g.tier == 0u ? 0u : GC_VIDEO_BLANK));
    CHECK(info->width == g.width && info->height == g.height && info->stride_bytes == g.stride);
    CHECK(info->required_bytes == g.required);
    if (g.tier == 0u)
        for (uint32_t row = 0; row < g.height; ++row)
            for (uint32_t col = 0; col < g.stride; ++col)
                CHECK(x->buf[row * g.stride + col] == model_byte(&fz_model_set, g.base + row * g.step + col));
    const int poff = g.tier == 0u && (now[0x1C >> 1] & 0x1000u) != 0u;
    if (x->probe) {
        ++x->c->modeled;
        if (poff) ++x->c->m_poff;
    }
    if (x->shadowed) {
        ++x->c->s_latches;
        if (g.tier == 0u) {
            ++x->c->s_nonblank;
            if (poff) ++x->c->s_poff;
            if (g.height >= FUZZ_TALL_HEIGHT) ++x->c->s_tall;
        } else if (g.tier == 3u) {
            ++x->c->s_blank_geometry;
        } else {
            ++x->c->s_blank_zero;
        }
    }
    memcpy(x->before, now, sizeof(now));
    x->prev_tick = want_tick;
    return 0;
}

/* One latch: the serial just advanced by one. */
static int fz_latch(struct fz_ctx *x, const gc_video_info *info) {
    gc_video_info again, small;
    const unsigned parity = (unsigned)((info->field_serial - 1u) % 2u);
    const size_t need = info->required_bytes;
    CHECK(info->struct_size == sizeof(*info) && info->format == GC_VIDEO_YUYV422 && info->parity == parity);
    CHECK(info->flags == 0u || info->flags == GC_VIDEO_BLANK);
    if (x->probe) {
        struct fz_counts *c = x->c;
        ++c->latches;
        if (info->flags == GC_VIDEO_BLANK) { if (need) ++c->blank_geometry; else ++c->blank_zero; }
        else {
            ++c->nonblank;
            if (info->height >= FUZZ_TALL_HEIGHT) ++c->tall;
            if (info->required_bytes == MAX_FRAME) ++c->max_frame;
        }
        if (need) {                                        /* one byte short: the description comes back, no pixel is written */
            memset(x->buf, 0xa5, need + 64u);
            poison_info(&small);
            CHECK(gc_read_video(x->m, &small, x->buf, need - 1u) == GC_BUFFER_TOO_SMALL && memcmp(&small, info, sizeof(small)) == 0);
            CHECK(fz_all(x->buf, 0xa5, need + 64u));
            ++c->too_small;
        }
    }
    memset(x->buf, 0xa5, need + 64u);
    poison_info(&again);
    CHECK(gc_read_video(x->m, &again, need ? x->buf : NULL, need) == GC_OK && memcmp(&again, info, sizeof(again)) == 0);
    CHECK(fz_all(x->buf + need, 0xa5, 64u));
    if (info->flags == GC_VIDEO_BLANK) CHECK(fz_all(x->buf, 0, need));
    CHECK(x->log->count < FUZZ_MAX_LATCHES);
    x->log->hash[x->log->count++] = latch_hash(info, fnv_bytes(FNV_BASIS, x->buf, need));
    if (x->probe || x->shadowed) RUN(fz_expect(x, info, parity));
    return 0;
}

static int fz_image_build(void) {
    for (size_t i = 0; i < COUNT(fz_text); ++i) put(fz_text_bytes + 4u * i, fz_text[i]);
    fz_image_size = dol_with_data(fz_text, COUNT(fz_text), &fz_build_set, fz_image, sizeof(fz_image));
    CHECK(fz_image_size != 0);
    fz_rec_offset = (uint32_t)fz_image[0x1c] << 24 | (uint32_t)fz_image[0x1d] << 16 | (uint32_t)fz_image[0x1e] << 8 | fz_image[0x1f];
    CHECK(fz_rec_offset + FUZZ_REC_BYTES <= fz_image_size);
    return 0;
}

/* One program under one call budget: advance to its run length, query after every call. */
static int fz_run(const struct fz_prog *p, unsigned budget, struct fz_log *log, struct fz_counts *c, uint8_t *buf) {
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_VI, GC_CONTENT_DOL};
    struct fz_ctx x;
    gc_progress pr;
    gc_video_info info;
    uint64_t total = 0, seen = 0;
    uint32_t pc = ENTRY;
    unsigned record = 0;
    memset(&x, 0, sizeof(x));
    x.shadowed = budget == 1u; x.probe = budget == 4096u; x.prog = p; x.c = c; x.log = log; x.buf = buf;
    log->count = 0;
    memcpy(fz_image + fz_rec_offset, p->records, FUZZ_REC_BYTES);
    CHECK(gc_create_homebrew_ex(&options, fz_image, fz_image_size, &x.m) == GC_OK);
    while (total < p->limit) {
        uint32_t n = budget, offset = 0, value = 0;
        int store = 0;
        if (n > p->limit - total) n = (uint32_t)(p->limit - total);
        if (x.shadowed && pc == FZ_STH_ADDR) {              /* the store word: it retires in this one-instruction call */
            gc_registers regs;
            CHECK(gc_read_registers(x.m, &regs) == GC_OK);
            store = 1; offset = regs.gpr[9] - VI_BASE; value = regs.gpr[7] & 0xffffu;
        }
        CHECK(gc_advance(x.m, n, &pr) == GC_OK && pr.retired == n && pr.stop == GC_BUDGET_EXHAUSTED);
        pc = pr.pc;
        total += n;
        if (store) {                                        /* the interpreter did what the generator wrote, when it wrote it */
            CHECK(record < p->count && total == p->at[record]);
            CHECK(offset == (uint32_t)(p->records[8u * record] << 8 | p->records[8u * record + 1u]));
            CHECK(value == (uint32_t)(p->records[8u * record + 2u] << 8 | p->records[8u * record + 3u]));
            ++record;
            CHECK(offset < 0x80u && (offset & 1u) == 0u);
            x.now[offset >> 1] = (uint16_t)value;
        }
        poison_info(&info);
        const gc_status status = gc_query_video(x.m, &info);
        if (status == GC_NO_FRAME) { CHECK(seen == 0); continue; }
        CHECK(status == GC_OK);
        CHECK(info.required_bytes <= MAX_FRAME && (uint64_t)info.stride_bytes * info.height == info.required_bytes);
        CHECK(info.field_serial == seen || info.field_serial == seen + 1u);
        if (info.field_serial == seen) continue;
        seen = info.field_serial;
        RUN(fz_latch(&x, &info));
    }
    if (x.shadowed) CHECK(record == p->count);
    gc_destroy(x.m);
    return 0;
}

static int video_stream_fuzz(void) {
    static struct fz_log logs[3];
    struct fz_counts c;
    uint8_t *buf = malloc(MAX_FRAME + 64u);
    memset(&c, 0, sizeof(c));
    CHECK(buf != NULL);
    RUN(fz_image_build());
    for (unsigned k = 0; k < FUZZ_PROGRAMS; ++k) {
        fz_generate(k, &fz_prog);
        CHECK(!fz_prog.overflow);
        const unsigned runs = k < FUZZ_SHADOWED ? 3u : 2u;
        static const unsigned budgets[3] = {4096u, 17u, 1u};
        for (unsigned r = 0; r < runs; ++r) {
            if (fz_run(&fz_prog, budgets[r], &logs[r], &c, buf)) {
                fprintf(stderr, "fuzz program %u, budget %u\n", k, budgets[r]);
                return 1;
            }
        }
        CHECK(logs[0].count >= 1u);
        if (logs[0].count > 1u) ++c.multi;
        for (unsigned r = 1; r < runs; ++r) {
            CHECK(logs[r].count == logs[0].count);
            for (unsigned i = 0; i < logs[0].count; ++i) CHECK(logs[r].hash[i] == logs[0].hash[i]);
        }
    }
#ifdef VIDEO_FUZZ_COUNTS
    fprintf(stderr, "fuzz counts: latches %u nonblank %u blank_geometry %u blank_zero %u too_small %u tall %u max_frame %u multi %u"
            " modeled %u poff %u | shadowed latches %u nonblank %u blank_geometry %u blank_zero %u poff %u tall %u\n", c.latches, c.nonblank,
            c.blank_geometry, c.blank_zero, c.too_small, c.tall, c.max_frame, c.multi, c.modeled, c.m_poff, c.s_latches, c.s_nonblank,
            c.s_blank_geometry, c.s_blank_zero, c.s_poff, c.s_tall);
#endif
    /* Non-vacuity: every class of frame the invariants are about occurred, in the programs of every schedule. */
    CHECK(c.latches > FUZZ_PROGRAMS && c.multi > 0u && c.modeled == c.latches && c.m_poff > 0u);
    CHECK(c.nonblank > 0u && c.blank_geometry > 0u && c.blank_zero > 0u && c.too_small > 0u && c.tall > 0u && c.max_frame > 0u);
    CHECK(c.s_latches > FUZZ_SHADOWED && c.s_nonblank > 0u && c.s_blank_geometry > 0u && c.s_blank_zero > 0u);
    CHECK(c.s_poff > 0u && c.s_tall > 0u);
    free(buf);
    return 0;
}

/* The three failing-control modes of the harness: each plants one wrong expectation against the real run, prints
 * one line on stderr (nothing on stdout) and returns 42 when the planted wrong value is detected. */
static int control_mode(unsigned which) {
    gc_machine *m = NULL;
    gc_video_info info;
    uint64_t total = 0;
    uint8_t *first = malloc(FRAME_BYTES), *last = malloc(FRAME_BYTES);
    CHECK(first && last && guest_machine(&m));
    active = which == 0 ? "wrong_result" : which == 1 ? "wrong_buffer" : "wrong_byte";
    RUN(guest_to_serial(m, which == 1 ? CTL_BUFFER_SERIAL : 1u, &total, &info, first, last));
    ++checks;
    int status = 0;
    if (which == 0) {
        if (info.required_bytes != CTL_RESULT_PLANTED) {
            fprintf(stderr, "EXPECTED_VIDEO_WRONG_RESULT observed=%u expected=%u\n", info.required_bytes, CTL_RESULT_PLANTED);
            status = 42;
        }
    } else {
        const struct mismatch bad = which == 1 ? compare_serial(last, 1, 0, 0, 0)
                                               : compare_serial(last, CTL_BYTE_SERIAL, 1, CTL_BYTE_OFFSET, CTL_BYTE_PLANTED);
        if (bad.found) {
            fprintf(stderr, "%s serial=%u offset=%zu observed=%u expected=%u\n",
                    which == 1 ? "EXPECTED_VIDEO_WRONG_BUFFER" : "EXPECTED_VIDEO_WRONG_BYTE",
                    (unsigned)info.field_serial, bad.offset, bad.observed, bad.expected);
            status = 42;
        }
    }
    gc_destroy(m);
    free(first); free(last);
    return status;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"video_geometry", video_geometry},
        {"video_layout_caps", video_layout_caps},
        {"video_arg_order", video_arg_order},
        {"video_lifecycle", video_lifecycle},
        {"video_blank_matrix", video_blank_matrix},
        {"video_poff_rule", video_poff_rule},
        {"video_extent_edges", video_extent_edges},
        {"video_latch_timing", video_latch_timing},
        {"video_guest_oracle", video_guest_oracle},
        {"video_split_invariance", video_split_invariance},
        {"video_controls", video_controls},
        {"video_stream_fuzz", video_stream_fuzz},
    };
    if (argc == 2 && strcmp(argv[1], "--wrong-result") == 0) return control_mode(0);
    if (argc == 2 && strcmp(argv[1], "--wrong-buffer") == 0) return control_mode(1);
    if (argc == 2 && strcmp(argv[1], "--wrong-byte") == 0) return control_mode(2);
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
