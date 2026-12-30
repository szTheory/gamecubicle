/* Runs the kit's platform example and checks it against the table of tools/platform_reference.py: every latched
 * field, the buttons the guest read, the time between its presents, and that no field is half drawn. Public API
 * only. The expected bytes are never computed here.
 *
 *   platform_api FRAMES.dol TEAR.dol EXPECTED.tsv [--wrong-frame | --wrong-tape | --wrong-cadence]
 *
 * Without a flag there are five runs: FRAMES.dol with a pad that follows the table's tape; with no pad; with the pad
 * removed halfway, at a frame wrap; with the pad removed between the two polls of one frame, so that the first poll's
 * words are still unread; and TEAR.dol, the same source with a planted drawing bug. Every run classifies every field:
 * the first four must show no half-drawn one, and the planted one must show some and differ from the table. "Half
 * drawn" means that the picture on screen was drawn into: this core has no scanout, so it cannot show a flip in the
 * middle of a field.
 *
 * Each flag plants one difference in a run of FRAMES.dol and must find exactly that, through the assertions of the
 * normal run: exit 42 with its marker on stderr and nothing on stdout. --wrong-frame flips one captured byte in the
 * lower half of field 9; --wrong-tape holds frame 3's buttons with the A bit flipped; --wrong-cadence moves the
 * expected time before the present of frame 3. Every other failure exits 1. */
#include "gamecubicle/gamecubicle.h"
#include "../devkit/include/gc_platform.h"
#include "../devkit/include/gc_result.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(ok) do { if (!(ok)) { \
    fprintf(stderr, "platform_api line %d: %s\n", __LINE__, #ok); \
    exit(1); \
} } while (0)

_Static_assert(GC_VIDEO_WIDTH == 320u && GC_VIDEO_HEIGHT == 240u, "the table is for a 320x240 picture");
#define SAME_BUTTON(name) _Static_assert(GC_BUTTON_##name == GC_PAD_##name, "GC_BUTTON_" #name " is GC_PAD_" #name)
SAME_BUTTON(LEFT);
SAME_BUTTON(RIGHT);
SAME_BUTTON(DOWN);
SAME_BUTTON(UP);
SAME_BUTTON(Z);
SAME_BUTTON(R_CLICK);
SAME_BUTTON(L_CLICK);
SAME_BUTTON(A);
SAME_BUTTON(B);
SAME_BUTTON(X);
SAME_BUTTON(Y);
SAME_BUTTON(START);
_Static_assert(GC_BUTTON_MASK == GC_PAD_BUTTON_MASK, "the button masks agree");

enum {
    DOL_BYTES = 4 * 1024 * 1024, TABLE_BYTES = 64 * 1024, MAX_ROWS = 256, MAX_FRAMES = 64,
    FRAME_BYTES = 320 * 240 * 2, HALF_BYTES = FRAME_BYTES / 2, LINE_BYTES = 19 /* "F nn mmmm tttttttt\n" */,
    BOUND = 200000000, CADENCE_SLACK = 8, WRONG_SERIAL = 9, WRONG_TAPE_FRAME = 3, WRONG_STEP_FRAME = 3,
    UNPLUG_SERIAL = 11 /* the first field of a frame */
};
_Static_assert(MAX_FRAMES * LINE_BYTES <= GC_RESULT_LOG_BYTES, "the guest log fits the result block");

typedef struct {
    int blank;
    int state; /* 0 black, n + 1 frame n */
    char top[17], bottom[17];
    int pad; /* buttons to hold from this field on, or -1 */
} row;

typedef struct {
    row rows[MAX_ROWS];
    unsigned count, frames;
    uint32_t tape[MAX_FRAMES]; /* buttons held while frame n is read */
    uint32_t step[MAX_FRAMES]; /* time base ticks from present n - 1 to present n */
} expectation;

typedef struct {
    const uint8_t *dol;
    size_t size;
    int pad;                  /* a standard pad is attached at the start */
    unsigned removed_from;    /* the frame from whose tape entry on there is no pad; 0 never */
    unsigned unplugged_after; /* the field after whose latch there is no pad; 0 never */
    int wrong_frame, wrong_tape, planted_tear;
} options;

typedef struct {
    unsigned matched, differing, first_differing, classified, torn;
    int planted;
    uint32_t mask[MAX_FRAMES], time[MAX_FRAMES];
} observation;

static uint8_t dol[DOL_BYTES + 1], tear_dol[DOL_BYTES + 1], frame[FRAME_BYTES];
static char text[TABLE_BYTES + 1];
static expectation expected;

static size_t read_file(const char *path, void *out, size_t limit) {
    FILE *file = fopen(path, "rb");
    CHECK(file);
    const size_t size = fread(out, 1, limit + 1, file);
    CHECK(!ferror(file) && !fclose(file));
    CHECK(size && size <= limit);
    return size;
}

static int decimal(const char *s, unsigned *out) {
    unsigned value = 0;
    if (!*s) return 0;
    for (; *s; ++s) {
        if (*s < '0' || *s > '9' || value > 100000000u) return 0;
        value = value * 10u + (unsigned)(*s - '0');
    }
    *out = value;
    return 1;
}

/* Exactly this many lowercase hex digits. */
static int hexadecimal(const char *s, unsigned digits, uint32_t *out) {
    uint32_t value = 0;
    for (unsigned i = 0; i < digits; ++i) {
        if (s[i] >= '0' && s[i] <= '9') value = value << 4 | (uint32_t)(s[i] - '0');
        else if (s[i] >= 'a' && s[i] <= 'f') value = value << 4 | (uint32_t)(s[i] - 'a' + 10);
        else return 0;
    }
    *out = value;
    return 1;
}

static int digest_text(const char *s) { return strlen(s) == 16 && strspn(s, "0123456789abcdef") == 16; }

/* Tab separated: serial, kind, frame, top digest, bottom digest, pad mask, ticks. Serials count up from 1. There is
 * one pad mask per frame, in frame order, and one step for every frame after the first. */
static void read_table(const char *path, expectation *e) {
    const size_t size = read_file(path, text, TABLE_BYTES);
    CHECK(text[size - 1] == '\n' && !memchr(text, '\0', size));
    text[size] = '\0';
    unsigned masks = 0;
    for (char *line = text, *end; *line; line = end + 1) {
        end = strchr(line, '\n');
        *end = '\0';
        if (*line == '#') continue;
        char *field[7];
        unsigned fields = 1;
        field[0] = line;
        for (char *p = line; *p; ++p) {
            if (*p != '\t') continue;
            *p = '\0';
            CHECK(fields < 7);
            field[fields++] = p + 1;
        }
        CHECK(fields == 7 && e->count < MAX_ROWS);
        unsigned serial = 0, number = 0;
        CHECK(decimal(field[0], &serial) && serial == e->count + 1);
        row *r = &e->rows[e->count++];
        r->blank = !strcmp(field[1], "blank");
        CHECK(r->blank || !strcmp(field[1], "black") || !strcmp(field[1], "frame"));
        const int is_frame = !strcmp(field[1], "frame");
        if (is_frame) {
            CHECK(decimal(field[2], &number) && number < MAX_FRAMES);
            r->state = (int)number + 1;
            if (number + 1 > e->frames) e->frames = number + 1;
        } else {
            CHECK(!strcmp(field[2], "-"));
        }
        if (r->blank) {
            CHECK(!strcmp(field[3], "-") && !strcmp(field[4], "-"));
        } else {
            CHECK(digest_text(field[3]) && digest_text(field[4]));
            memcpy(r->top, field[3], sizeof r->top);
            memcpy(r->bottom, field[4], sizeof r->bottom);
        }
        r->pad = -1;
        if (strcmp(field[5], "-")) {
            uint32_t mask = 0;
            CHECK(strlen(field[5]) == 4 && hexadecimal(field[5], 4, &mask) && !(mask & ~GC_PAD_BUTTON_MASK));
            CHECK(masks < MAX_FRAMES);
            e->tape[masks++] = mask;
            r->pad = (int)mask;
        }
        if (strcmp(field[6], "-")) {
            unsigned ticks = 0;
            CHECK(is_frame && number && !e->step[number] && decimal(field[6], &ticks) && ticks);
            e->step[number] = ticks;
        }
    }
    CHECK(e->frames && masks == e->frames);
    for (unsigned n = 1; n < e->frames; ++n) CHECK(e->step[n]);
    /* What the controls and the runs that remove the pad rely on. */
    CHECK(e->count >= WRONG_SERIAL && !e->rows[WRONG_SERIAL - 1].blank && e->frames > WRONG_TAPE_FRAME &&
          e->frames > WRONG_STEP_FRAME);
    CHECK(e->tape[e->frames / 2 - 1]);
    /* UNPLUG_SERIAL is the first field of a frame, and the buttons held for the frame drawn then are not 0. */
    CHECK(e->count > UNPLUG_SERIAL);
    const int shown = e->rows[UNPLUG_SERIAL - 1].state;
    CHECK(shown && e->rows[UNPLUG_SERIAL - 2].state != shown && e->rows[UNPLUG_SERIAL].state == shown);
    CHECK((unsigned)shown < e->frames && e->tape[shown]);
}

static uint64_t fnv1a64(const uint8_t *bytes, size_t n) {
    uint64_t value = UINT64_C(14695981039346656037);
    for (size_t i = 0; i < n; ++i) value = (value ^ bytes[i]) * UINT64_C(1099511628211);
    return value;
}

static void digest_halves(char top[17], char bottom[17]) {
    snprintf(top, 17, "%016" PRIx64, fnv1a64(frame, HALF_BYTES));
    snprintf(bottom, 17, "%016" PRIx64, fnv1a64(frame + HALF_BYTES, HALF_BYTES));
}

static int same_picture(const row *r) {
    char top[17], bottom[17];
    digest_halves(top, bottom);
    return !strcmp(top, r->top) && !strcmp(bottom, r->bottom);
}

/* The picture of the table (black or a frame) that one half of the captured field belongs to, or -1. */
static int state_of(const expectation *e, const char *digest, int lower) {
    for (unsigned i = 0; i < e->count; ++i)
        if (!e->rows[i].blank && !strcmp(digest, lower ? e->rows[i].bottom : e->rows[i].top)) return e->rows[i].state;
    return -1;
}

static uint32_t big_endian(const uint8_t *p) {
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}

/* The guest stores the magic after the status, so a visible magic comes with a final status. */
static int completed(const gc_machine *m) {
    uint8_t head[8];
    CHECK(gc_read_memory(m, GC_RESULT_ADDRESS, head, sizeof head) == GC_OK);
    if (big_endian(head) != GC_RESULT_MAGIC) return 0;
    CHECK(!big_endian(head + GC_RESULT_STATUS_OFFSET));
    return 1;
}

/* One line per present, of one fixed shape; nothing is read past the size those lines take. */
static void read_log(const gc_machine *m, unsigned frames, observation *seen) {
    uint8_t length[4], log[MAX_FRAMES * LINE_BYTES];
    CHECK(gc_read_memory(m, GC_RESULT_ADDRESS + GC_RESULT_LOG_LENGTH_OFFSET, length, sizeof length) == GC_OK);
    CHECK(big_endian(length) == frames * LINE_BYTES);
    CHECK(gc_read_memory(m, GC_RESULT_ADDRESS + GC_RESULT_LOG_OFFSET, log, frames * LINE_BYTES) == GC_OK);
    for (unsigned n = 0; n < frames; ++n) {
        const char *line = (const char *)log + n * LINE_BYTES;
        CHECK(line[0] == 'F' && line[1] == ' ' && line[2] == '0' + (int)(n / 10) && line[3] == '0' + (int)(n % 10));
        CHECK(line[4] == ' ' && hexadecimal(line + 5, 4, &seen->mask[n]));
        CHECK(line[9] == ' ' && hexadecimal(line + 10, 8, &seen->time[n]) && line[18] == '\n');
    }
}

static void set_pad(gc_machine *m, uint32_t device, uint32_t buttons) {
    const gc_pad_port pad = {.struct_size = sizeof pad, .device = device, .buttons = buttons};
    CHECK(gc_set_pad_port(m, 0, &pad) == GC_OK);
}

/* The field just latched, against its row. */
static void look(const gc_machine *m, gc_video_info *info, unsigned serial, const options *o, observation *seen) {
    const row *r = &expected.rows[serial - 1];
    if (r->blank) {
        CHECK(info->flags == GC_VIDEO_BLANK);
        ++seen->matched;
        return;
    }
    CHECK(!info->flags && info->format == GC_VIDEO_YUYV422 && info->width == 320 && info->height == 240 &&
          info->stride_bytes == 640 && info->required_bytes == FRAME_BYTES);
    CHECK(gc_read_video(m, info, frame, sizeof frame) == GC_OK);
    char top[17], bottom[17];
    digest_halves(top, bottom);
    const int upper = state_of(&expected, top, 0), lower = state_of(&expected, bottom, 1);
    ++seen->classified;
    if (upper >= 0 && lower >= 0 && upper != lower) ++seen->torn;
    int same = same_picture(r);
    if (o->wrong_frame && serial == WRONG_SERIAL && same) { /* plant only on a field that was right */
        frame[HALF_BYTES] ^= 1u; /* the lower half, so that a comparison of the top half alone misses it */
        same = same_picture(r);
        seen->planted = !same;
    }
    if (same) ++seen->matched;
    else if (!seen->differing++) seen->first_differing = serial;
}

static observation run(const options *o) {
    const gc_create_options create = {.struct_size = sizeof create, .profile = GC_PROFILE_HOMEBREW_CPU,
                                      .format = GC_CONTENT_DOL};
    gc_machine *m = NULL;
    CHECK(gc_create_homebrew_ex(&create, o->dol, o->size, &m) == GC_OK);
    set_pad(m, o->pad ? GC_PAD_STANDARD : GC_PAD_NONE, 0);

    observation seen = {0};
    uint64_t serial = 0, retired = 0;
    unsigned entry = 0; /* the next tape entry, which is its frame number */
    int attached = o->pad, done = 0;
    while (!done) {
        gc_progress progress;
        CHECK(gc_advance(m, 4096, &progress) == GC_OK && progress.stop == GC_BUDGET_EXHAUSTED);
        retired += progress.retired;
        CHECK(retired <= BOUND);
        gc_video_info info = {.struct_size = sizeof info};
        const gc_status status = gc_query_video(m, &info);
        if (status == GC_NO_FRAME) {
            CHECK(!serial);
            continue;
        }
        CHECK(status == GC_OK);
        if (info.field_serial != serial) {
            CHECK(info.field_serial == serial + 1); /* a skipped field would go unchecked */
            serial = info.field_serial;
            if (serial <= expected.count) {
                look(m, &info, (unsigned)serial, o, &seen);
                const int pad = expected.rows[serial - 1].pad;
                if (pad >= 0) {
                    const unsigned n = entry++;
                    if (o->removed_from && n == o->removed_from) {
                        set_pad(m, GC_PAD_NONE, 0);
                        attached = 0;
                    }
                    if (attached)
                        set_pad(m, GC_PAD_STANDARD,
                                (uint32_t)pad ^ (o->wrong_tape && n == WRONG_TAPE_FRAME ? GC_PAD_A : 0u));
                }
                if (serial == o->unplugged_after) {
                    set_pad(m, GC_PAD_NONE, 0);
                    attached = 0;
                }
            }
        }
        done = serial >= expected.count && completed(m);
    }
    read_log(m, expected.frames, &seen);
    gc_destroy(m);
    return seen;
}

static uint32_t cadence_error(const observation *seen, unsigned n) {
    const uint32_t passed = seen->time[n] - seen->time[n - 1], want = expected.step[n];
    return passed > want ? passed - want : want - passed;
}

/* The assertions on a run, returned as the set that failed: every field as in the table, none half drawn, the
 * buttons of every frame and the time before every present. The runs and the failing controls all use this. */
enum { BAD_FIELDS = 1, BAD_TORN = 2, BAD_BUTTONS = 4, BAD_CADENCE = 8 };

typedef struct {
    unsigned failed;                 /* BAD_ bits */
    unsigned masks, late;            /* frames with other buttons, presents off their time */
    unsigned first_mask, first_late; /* the first frame of each */
} verdict;

static verdict judge(const observation *seen, const uint32_t *buttons) {
    verdict v = {0};
    if (seen->differing || seen->matched != expected.count) v.failed |= BAD_FIELDS;
    if (seen->torn) v.failed |= BAD_TORN;
    for (unsigned n = 0; n < expected.frames; ++n)
        if (seen->mask[n] != buttons[n] && !v.masks++) v.first_mask = n;
    for (unsigned n = 1; n < expected.frames; ++n)
        if (cadence_error(seen, n) > CADENCE_SLACK && !v.late++) v.first_late = n;
    if (v.masks) v.failed |= BAD_BUTTONS;
    if (v.late) v.failed |= BAD_CADENCE;
    return v;
}

static void require_good(const char *which, const observation *seen, const uint32_t *buttons) {
    const verdict v = judge(seen, buttons);
    if (!v.failed) return;
    if (v.failed & BAD_FIELDS)
        fprintf(stderr, "platform_api: %s run: %u of %u fields match the table; %u differ, the first is field %u\n",
                which, seen->matched, expected.count, seen->differing, seen->first_differing);
    if (v.failed & BAD_TORN) fprintf(stderr, "platform_api: %s run: %u fields are half drawn\n", which, seen->torn);
    if (v.failed & BAD_BUTTONS)
        fprintf(stderr, "platform_api: %s run: buttons of frame %u: %" PRIu32 ", not %" PRIu32 "\n", which,
                v.first_mask, seen->mask[v.first_mask], buttons[v.first_mask]);
    if (v.failed & BAD_CADENCE)
        fprintf(stderr, "platform_api: %s run: ticks before the present of frame %u: %" PRIu32 ", not %" PRIu32 "\n",
                which, v.first_late, seen->time[v.first_late] - seen->time[v.first_late - 1],
                expected.step[v.first_late]);
    exit(1);
}

int main(int argc, char **argv) {
    const char *flag = argc == 5 ? argv[4] : "";
    const int wrong_frame = !strcmp(flag, "--wrong-frame"), wrong_tape = !strcmp(flag, "--wrong-tape"),
              wrong_cadence = !strcmp(flag, "--wrong-cadence");
    if (argc != 4 && !wrong_frame && !wrong_tape && !wrong_cadence) {
        fprintf(stderr,
                "usage: platform_api FRAMES.dol TEAR.dol EXPECTED.tsv [--wrong-frame | --wrong-tape | --wrong-cadence]\n");
        return 1;
    }
    const size_t dol_size = read_file(argv[1], dol, DOL_BYTES);
    const size_t tear_size = read_file(argv[2], tear_dol, DOL_BYTES);
    read_table(argv[3], &expected);
    const unsigned frames = expected.frames;

    const options with_pad = {.dol = dol, .size = dol_size, .pad = 1,
                              .wrong_frame = wrong_frame, .wrong_tape = wrong_tape};
    const observation first = run(&with_pad);

    if (wrong_frame || wrong_tape || wrong_cadence) {
        if (wrong_cadence) { /* planted only in a run that was right */
            require_good("pad", &first, expected.tape);
            expected.step[WRONG_STEP_FRAME] += 2 * CADENCE_SLACK + 1;
        }
        const verdict v = judge(&first, expected.tape);
        if (wrong_frame && v.failed == BAD_FIELDS && first.planted && first.differing == 1 &&
            first.first_differing == WRONG_SERIAL && first.matched == expected.count - 1) {
            fprintf(stderr, "EXPECTED_PLATFORM_WRONG_FRAME\n");
            return 42;
        }
        if (wrong_tape && v.failed == BAD_BUTTONS && v.masks == 1 &&
            first.mask[WRONG_TAPE_FRAME] == (expected.tape[WRONG_TAPE_FRAME] ^ GC_PAD_A)) {
            fprintf(stderr, "EXPECTED_PLATFORM_WRONG_TAPE\n");
            return 42;
        }
        if (wrong_cadence && v.failed == BAD_CADENCE && v.late == 1 && v.first_late == WRONG_STEP_FRAME) {
            fprintf(stderr, "EXPECTED_PLATFORM_WRONG_CADENCE\n");
            return 42;
        }
        fprintf(stderr, "platform_api: the planted difference was not seen alone: fields=%u buttons=%u cadence=%u\n",
                first.differing, v.masks, v.late);
        return 1;
    }

    require_good("pad", &first, expected.tape);

    static const uint32_t no_buttons[MAX_FRAMES];
    const options without_pad = {.dol = dol, .size = dol_size};
    const observation none = run(&without_pad);
    require_good("no-pad", &none, no_buttons);

    const options pad_removed = {.dol = dol, .size = dol_size, .pad = 1, .removed_from = frames / 2};
    const observation removed = run(&pad_removed);
    uint32_t until_removed[MAX_FRAMES] = {0};
    memcpy(until_removed, expected.tape, frames / 2 * sizeof *until_removed);
    require_good("removed-pad", &removed, until_removed);

    /* Frame n is on screen during UNPLUG_SERIAL, so frame n + 1 is read then: after the poll that delivered its
     * buttons and after the poll of the empty port in the next field. */
    const options pad_unplugged = {.dol = dol, .size = dol_size, .pad = 1, .unplugged_after = UNPLUG_SERIAL};
    const observation unplugged = run(&pad_unplugged);
    uint32_t until_unplugged[MAX_FRAMES] = {0};
    memcpy(until_unplugged, expected.tape,
           (unsigned)expected.rows[UNPLUG_SERIAL - 1].state * sizeof *until_unplugged);
    require_good("unplugged-pad", &unplugged, until_unplugged);

    const options planted = {.dol = tear_dol, .size = tear_size, .pad = 1, .planted_tear = 1};
    const observation tear = run(&planted);
    if (!tear.torn || !tear.differing) {
        fprintf(stderr, "platform_api: the planted run was not caught: half drawn=%u fields that differ=%u\n",
                tear.torn, tear.differing);
        return 1;
    }

#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("PLATFORM_PASS fields=%u frames=%u torn=%u\n", expected.count, frames, tear.torn);
    printf("{\"ndebug\":%s,\"cases\":[{\"name\":\"platform_sequence\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"platform_pad\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"platform_cadence\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"platform_no_pad\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"platform_tear_detected\",\"checks\":%u,\"status\":\"passed\"}]}\n",
           ndebug, first.matched, frames, frames - 1, 3 * frames, tear.classified);
    return 0;
}
