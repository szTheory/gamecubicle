/* VI-03, FRAME-01 and FRAME-02 public-API checks for the field-end latch and the raw frame API of the
 * homebrew-vi-1 profile.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through
 * gc_create_homebrew_ex; no producer, generated header or fixture is needed. The encoder macros
 * follow the PowerPC field layouts and share nothing with src/machine.c. Ticks are model ticks of
 * retired work, never hardware cycles; the latch is a field-end snapshot, not tear-accurate, and no
 * timing accuracy, color calibration or GX/EFB behavior is claimed.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the
 * word ref, a colon and an id, with one tag per id. tools/video_reference.py (added by a later plan of
 * this phase) derives every tagged value from the NTSC broadcast standard (exact rationals), the
 * PowerPC instruction field layouts, the documented VI register layouts and the project's polled-timing
 * and geometry rules, never from emulator output; it shares no code with src/ and never runs the
 * emulator. When a derived value and a literal disagree, find which one is wrong from those sources;
 * do not edit either side to match the other. The two command lines are
 *
 *     python3 -I tools/video_reference.py --check tests/video_api.c
 *     python3 -I tools/video_reference.py --self-test
 */
#include "gamecubicle/gamecubicle.h"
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
};

static int observe(const gc_machine *m, struct observed *o) {
    memset(o, 0, sizeof(*o));
    CHECK(gc_read_registers(m, &o->registers) == GC_OK);
    CHECK(gc_read_control_registers(m, &o->lr) == GC_OK);
    CHECK(gc_read_count_registers(m, &o->ctr) == GC_OK);
    gc_guest_time t;
    memset(&t, 0, sizeof(t)); t.struct_size = (uint32_t)sizeof(t);
    if (gc_read_guest_time(m, &t) == GC_OK) { o->timed = 1; o->ticks = t.ticks; }
    return 0;
}

static int observed_equal(const struct observed *a, const struct observed *b) {
    return memcmp(&a->registers, &b->registers, sizeof(a->registers)) == 0 && a->lr.lr == b->lr.lr &&
           a->ctr.ctr == b->ctr.ctr && a->timed == b->timed && a->ticks == b->ticks;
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

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"video_geometry", video_geometry},
        {"video_layout_caps", video_layout_caps},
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
