/* Replays a tape on the committed Anarch image and compares every latched field with the table that a host build of
 * the same source drew (tools/anarch_reference.py). Public API only. The expected bytes are never computed here.
 *
 *   anarch_api GAME.dol SLOW.dol TAPE TABLE
 *
 * SLOW.dol is the image with one planted long frame, for a control; a run without a flag does not execute it.
 *
 * Before any run the committed table must reach its milestones: the run that the tape is meant to show happens in it.
 *
 * Each tape segment gets a new machine. The guest publishes the number of frames it has presented, so a field latched
 * while that number is n shows frame n - 1 and is compared with row n - 1. Every frame must be on screen for exactly
 * two fields, and the work of every frame, measured by the guest, must fit two fields of the time base.
 *
 * Indexing rule, the same for host and guest: frame i is call i of the game's main loop and uses tape entry i. The
 * guest reads the pad right after a present, so the harness sets entry 0 when it creates the machine and entry n + 1
 * when the published count becomes n. Frame 1 reads before count 1 can be seen, so it reads entry 0: both parsers
 * refuse a segment whose first two entries differ. */
#include "gamecubicle/gamecubicle.h"
#include "../devkit/include/gc_result.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(ok) do { if (!(ok)) { \
    fprintf(stderr, "anarch_api line %d: %s\n", __LINE__, #ok); \
    exit(1); \
} } while (0)

enum {
    DOL_BYTES = 1024 * 1024, TAPE_BYTES = 256 * 1024, TABLE_BYTES = 2 * 1024 * 1024,
    MAX_SEGMENTS = 16, MAX_FRAMES = 16384, NAME_BYTES = 32,
    FRAME_BYTES = 320 * 240 * 2, FIELDS_PER_FRAME = 2,
    FIELD_INSTRUCTIONS = 2702700, MAX_WORK_TICKS = 2 * 675675 /* two fields of the time base */,
    COUNT_OFFSET = 0, WORK_OFFSET = 4 /* from the result block's check words */
};

typedef struct {
    uint16_t buttons;
    uint8_t x, y, none;
} entry;

typedef struct {
    char name[NAME_BYTES];
    unsigned first, count;
} segment;

typedef struct {
    entry entries[MAX_FRAMES];
    segment segments[MAX_SEGMENTS];
    unsigned segment_count, frames;
} tape;

typedef struct {
    unsigned state, level, weapon; /* of one table row */
} game_row;

/* What the table must reach, in this order within a segment; tools/anarch_reference.py holds the same list. The
 * states are those of game.h: playing 1, level done 2, death 3, map 6, level start 7, menu 8. */
typedef struct {
    const char *segment, *name;
    unsigned state;
    int level; /* -1: any */
} milestone;

static const milestone MILESTONES[] = {
    {"coverage", "menu", 8, -1},
    {"coverage", "level start", 7, -1},
    {"coverage", "playing", 1, -1},
    {"coverage", "level 0 exit", 2, 0},
    {"coverage", "level 1 start", 7, 1},
    {"coverage", "level 1 playing", 1, 1},
    {"coverage", "death", 3, -1},
    {"coverage", "restart", 1, -1},
    {"controls", "playing", 1, -1},
    {"controls", "map", 6, -1},
    {"controls", "playing after the map", 1, -1},
    {"controls", "menu after playing", 8, -1},
    {"controls", "playing after the menu", 1, -1},
};

enum { WEAPON_CHANGES = 2 }; /* between two playing frames of the coverage segment */

typedef struct {
    unsigned compared, differing, first_differing;
    unsigned off_cadence, first_off, off_fields;
    uint32_t max_work, max_work_frame;
} observation;

static uint8_t dol[DOL_BYTES + 1], slow_dol[DOL_BYTES + 1], frame[FRAME_BYTES];
static char tape_text[TAPE_BYTES + 1], table_text[TABLE_BYTES + 1];
static uint64_t digests[MAX_FRAMES]; /* one per tape frame, in tape order */
static game_row rows[MAX_FRAMES];    /* likewise */
static tape input;

static void refuse(const char *kind, unsigned line, const char *why) {
    fprintf(stderr, "anarch_api: malformed %s: line %u: %s\n", kind, line, why);
    exit(1);
}

static size_t read_file(const char *path, const char *kind, void *out, size_t limit) {
    FILE *file = fopen(path, "rb");
    if (!file) refuse(kind, 0, "cannot open");
    const size_t size = fread(out, 1, limit + 1, file);
    if (ferror(file) || fclose(file)) refuse(kind, 0, "cannot read");
    if (!size || size > limit) refuse(kind, 0, "empty or too large");
    return size;
}

/* A text file of lines, each ended by a newline, without NUL bytes. */
static void read_text(const char *path, const char *kind, char *text, size_t limit) {
    const size_t size = read_file(path, kind, text, limit);
    if (text[size - 1] != '\n' || memchr(text, '\0', size)) refuse(kind, 0, "no final newline, or a NUL byte");
    text[size] = '\0';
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
static int hexadecimal(const char *s, unsigned digits, uint64_t *out) {
    uint64_t value = 0;
    if (strlen(s) != digits) return 0;
    for (unsigned i = 0; i < digits; ++i) {
        if (s[i] >= '0' && s[i] <= '9') value = value << 4 | (uint64_t)(s[i] - '0');
        else if (s[i] >= 'a' && s[i] <= 'f') value = value << 4 | (uint64_t)(s[i] - 'a' + 10);
        else return 0;
    }
    *out = value;
    return 1;
}

static int segment_name(const char *s) {
    const size_t length = strlen(s);
    return length && length < NAME_BYTES && strspn(s, "abcdefghijklmnopqrstuvwxyz0123456789") == length;
}

/* Splits at every separator. Returns the number of fields, or max + 1 when there are more than max. */
static unsigned split(char *s, char separator, char **field, unsigned max) {
    unsigned fields = 1;
    field[0] = s;
    for (char *p = s; *p; ++p) {
        if (*p != separator) continue;
        *p = '\0';
        if (fields == max) return max + 1;
        field[fields++] = p + 1;
    }
    return fields;
}

static int same_entry(const entry *a, const entry *b) {
    return a->buttons == b->buttons && a->x == b->x && a->y == b->y && a->none == b->none;
}

static void end_segment(const tape *t, unsigned line) {
    if (!t->segment_count) return;
    const segment *s = &t->segments[t->segment_count - 1];
    if (s->count < 2 || !same_entry(&t->entries[s->first], &t->entries[s->first + 1]))
        refuse("tape", line, "a segment does not start with two equal frames");
}

/* "count buttons [stickX stickY]" or "count none". */
static void tape_frames(tape *t, unsigned line, char *s) {
    char *field[4];
    const unsigned fields = split(s, ' ', field, 4);
    unsigned count = 0;
    if (!t->segment_count) refuse("tape", line, "frames before the first segment");
    if (fields > 4 || !decimal(field[0], &count) || !count) refuse("tape", line, "bad count or field count");
    entry e = {0, 0x80, 0x80, 0};
    if (fields == 2 && !strcmp(field[1], "none")) {
        e.none = 1;
    } else {
        uint64_t mask = 0, x = 0x80, y = 0x80;
        if (fields != 2 && fields != 4) refuse("tape", line, "bad field count");
        if (!hexadecimal(field[1], 4, &mask) || (mask & ~(uint64_t)GC_PAD_BUTTON_MASK))
            refuse("tape", line, "bad buttons");
        if (fields == 4 && (!hexadecimal(field[2], 2, &x) || !hexadecimal(field[3], 2, &y)))
            refuse("tape", line, "bad stick bytes");
        e.buttons = (uint16_t)mask;
        e.x = (uint8_t)x;
        e.y = (uint8_t)y;
    }
    if (count > MAX_FRAMES - t->frames) refuse("tape", line, "too many frames");
    while (count--) {
        t->entries[t->frames++] = e;
        ++t->segments[t->segment_count - 1].count;
    }
}

static void read_tape(const char *path, tape *t) {
    read_text(path, "tape", tape_text, TAPE_BYTES);
    unsigned line = 0;
    for (char *s = tape_text, *end; *s; s = end + 1) {
        end = strchr(s, '\n');
        *end = '\0';
        ++line;
        if (*s == '#') continue;
        if (*s != '=') {
            tape_frames(t, line, s);
            continue;
        }
        end_segment(t, line);
        if (s[1] != ' ' || !segment_name(s + 2)) refuse("tape", line, "bad segment name");
        if (t->segment_count == MAX_SEGMENTS) refuse("tape", line, "too many segments");
        for (unsigned i = 0; i < t->segment_count; ++i)
            if (!strcmp(t->segments[i].name, s + 2)) refuse("tape", line, "segment name used twice");
        segment *next = &t->segments[t->segment_count++];
        memcpy(next->name, s + 2, strlen(s + 2) + 1);
        next->first = t->frames;
    }
    if (!t->segment_count) refuse("tape", line, "no segment");
    end_segment(t, line);
}

/* Tab separated: segment, frame, digest, state, level, weapon, health. The rows are the tape's frames, in order. */
static void read_table(const char *path, const tape *t) {
    read_text(path, "table", table_text, TABLE_BYTES);
    unsigned line = 0, row = 0, s = 0;
    for (char *text = table_text, *end; *text; text = end + 1) {
        end = strchr(text, '\n');
        *end = '\0';
        ++line;
        if (*text == '#') continue;
        char *field[7];
        if (split(text, '\t', field, 7) != 7) refuse("table", line, "not seven fields");
        if (row == t->frames) refuse("table", line, "more rows than the tape has frames");
        while (row >= t->segments[s].first + t->segments[s].count) ++s;
        unsigned number = 0, value[4] = {0};
        const segment *at = &t->segments[s];
        if (strcmp(field[0], at->name) || !decimal(field[1], &number) || number != row - at->first)
            refuse("table", line, "the row is not the tape's next frame");
        if (!hexadecimal(field[2], 16, &digests[row])) refuse("table", line, "bad digest");
        for (unsigned i = 0; i < 4; ++i)
            if (!decimal(field[3 + i], &value[i])) refuse("table", line, "bad number");
        rows[row] = (game_row){value[0], value[1], value[2]};
        ++row;
    }
    if (row != t->frames) refuse("table", line, "fewer rows than the tape has frames");
}

static const segment *find_segment(const tape *t, const char *name) {
    for (unsigned i = 0; i < t->segment_count; ++i)
        if (!strcmp(t->segments[i].name, name)) return &t->segments[i];
    return NULL;
}

static void lacks(const char *segment_of, const char *what) {
    fprintf(stderr, "anarch_api: the table lacks the milestone \"%s\" of segment %s\n", what, segment_of);
    exit(1);
}

/* The number of milestones; a table that misses one ends the run. */
static unsigned require_milestones(const tape *t) {
    unsigned found = 0, at = 0, end = 0;
    const char *current = "";
    for (size_t i = 0; i < sizeof MILESTONES / sizeof *MILESTONES; ++i, ++found, ++at) {
        const milestone *want = &MILESTONES[i];
        if (strcmp(current, want->segment)) {
            current = want->segment;
            const segment *s = find_segment(t, current);
            at = s ? s->first : 0;
            end = s ? s->first + s->count : 0;
        }
        while (at < end && !(rows[at].state == want->state &&
                             (want->level < 0 || rows[at].level == (unsigned)want->level)))
            ++at;
        if (at >= end) lacks(current, want->name);
    }
    const segment *s = find_segment(t, "coverage");
    unsigned changes = 0;
    for (unsigned i = s->first + 1; i < s->first + s->count; ++i)
        changes += rows[i - 1].state == 1 && rows[i].state == 1 && rows[i - 1].weapon != rows[i].weapon;
    if (changes < WEAPON_CHANGES) lacks("coverage", "two weapon changes while playing");
    return found + 1;
}

static uint64_t fnv1a64(const uint8_t *bytes, size_t n) {
    uint64_t value = UINT64_C(14695981039346656037);
    for (size_t i = 0; i < n; ++i) value = (value ^ bytes[i]) * UINT64_C(1099511628211);
    return value;
}

static uint32_t result_word(const gc_machine *m, uint32_t offset) {
    uint8_t b[4];
    CHECK(gc_read_memory(m, GC_RESULT_ADDRESS + GC_RESULT_CHECK_OFFSET + offset, b, sizeof b) == GC_OK);
    return (uint32_t)b[0] << 24 | (uint32_t)b[1] << 16 | (uint32_t)b[2] << 8 | b[3];
}

static void set_pad(gc_machine *m, const entry *e) {
    const gc_pad_port pad = {.struct_size = sizeof pad,
                             .device = e->none ? GC_PAD_NONE : GC_PAD_STANDARD,
                             .buttons = e->buttons,
                             .stick_x = (int8_t)(e->x - 0x80),
                             .stick_y = (int8_t)(e->y - 0x80)};
    CHECK(gc_set_pad_port(m, 0, &pad) == GC_OK);
}

/* The field just latched, against the row of the frame on screen. */
static void compare(const gc_machine *m, gc_video_info *info, const segment *s, unsigned on_screen, observation *seen) {
    if (info->flags || info->format != GC_VIDEO_YUYV422 || info->width != 320 || info->height != 240 ||
        info->stride_bytes != 640 || info->required_bytes != FRAME_BYTES) {
        fprintf(stderr, "anarch_api: segment %s frame %u: the field is not a 320x240 picture\n", s->name, on_screen);
        exit(1);
    }
    CHECK(gc_read_video(m, info, frame, sizeof frame) == GC_OK);
    ++seen->compared;
    if (fnv1a64(frame, sizeof frame) != digests[s->first + on_screen] && !seen->differing++)
        seen->first_differing = on_screen;
}

static observation run(const uint8_t *image, size_t size, const segment *s) {
    const gc_create_options create = {.struct_size = sizeof create, .profile = GC_PROFILE_HOMEBREW_CPU,
                                      .format = GC_CONTENT_DOL};
    const entry *entries = &input.entries[s->first];
    const uint64_t bound = (uint64_t)(s->count + 8u) * 4u * FIELD_INSTRUCTIONS;
    gc_machine *m = NULL;
    CHECK(gc_create_homebrew_ex(&create, image, size, &m) == GC_OK);
    set_pad(m, &entries[0]);

    observation seen = {0};
    uint64_t serial = 0, retired = 0;
    uint32_t presented = 0;
    unsigned fields = 0; /* compared fields of the frame on screen */
    /* The count goes one past the segment, so that the last frame's number of fields is known too. */
    while (presented <= s->count) {
        gc_progress progress;
        CHECK(gc_advance(m, 4096, &progress) == GC_OK);
        retired += progress.retired;
        if (progress.stop != GC_BUDGET_EXHAUSTED || retired > bound) {
            fprintf(stderr,
                    "anarch_api: segment %s: the guest %s after %" PRIu64 " instructions, %" PRIu32
                    " of %u frames presented\n",
                    s->name, progress.stop != GC_BUDGET_EXHAUSTED ? "stopped" : "passed its bound", retired, presented,
                    s->count);
            exit(1);
        }
        gc_video_info info = {.struct_size = sizeof info};
        const gc_status status = gc_query_video(m, &info);
        CHECK(status == GC_OK || (status == GC_NO_FRAME && !serial));
        if (status == GC_OK && info.field_serial != serial) {
            CHECK(info.field_serial == serial + 1); /* a skipped field would go unchecked */
            serial = info.field_serial;
            if (presented) {
                compare(m, &info, s, presented - 1, &seen);
                ++fields;
            }
        }
        const uint32_t count = result_word(m, COUNT_OFFSET);
        if (count == presented) continue;
        CHECK(count == presented + 1);
        if (presented && fields != FIELDS_PER_FRAME && !seen.off_cadence++) {
            seen.first_off = presented - 1;
            seen.off_fields = fields;
        }
        presented = count;
        fields = 0;
        if (presented > s->count) break;
        const uint32_t work = result_word(m, WORK_OFFSET);
        if (work > seen.max_work) {
            seen.max_work = work;
            seen.max_work_frame = presented - 1;
        }
        if (presented + 1 < s->count) set_pad(m, &entries[presented + 1]);
    }
    gc_destroy(m);
    return seen;
}

/* Every field as in the table, two fields per frame, the work of every frame inside two fields. */
static void require_good(const segment *s, const observation *seen) {
    int failed = 0;
    if (seen->differing || seen->compared != FIELDS_PER_FRAME * s->count) {
        fprintf(stderr, "anarch_api: segment %s: %u fields compared for %u frames, %u differ", s->name,
                seen->compared, s->count, seen->differing);
        if (seen->differing) fprintf(stderr, ", the first in frame %u", seen->first_differing);
        fputc('\n', stderr);
        failed = 1;
    }
    if (seen->off_cadence) {
        fprintf(stderr,
                "anarch_api: segment %s: frames not on screen for two fields: %u, the first is frame %u with %u\n",
                s->name, seen->off_cadence, seen->first_off, seen->off_fields);
        failed = 1;
    }
    if (seen->max_work >= MAX_WORK_TICKS) {
        fprintf(stderr, "anarch_api: segment %s: the work of frame %" PRIu32 " took %" PRIu32 " ticks, not under %d\n",
                s->name, seen->max_work_frame, seen->max_work, MAX_WORK_TICKS);
        failed = 1;
    }
    if (failed) exit(1);
}

int main(int argc, char **argv) {
    if (argc != 5) {
        fprintf(stderr, "usage: anarch_api GAME.dol SLOW.dol TAPE TABLE\n");
        return 1;
    }
    const size_t size = read_file(argv[1], "image", dol, DOL_BYTES);
    (void)read_file(argv[2], "slow image", slow_dol, DOL_BYTES);
    read_tape(argv[3], &input);
    read_table(argv[4], &input);
    (void)require_milestones(&input);

    unsigned fields = 0;
    uint32_t max_work = 0;
    for (unsigned i = 0; i < input.segment_count; ++i) {
        const observation seen = run(dol, size, &input.segments[i]);
        require_good(&input.segments[i], &seen);
        fields += seen.compared;
        if (seen.max_work > max_work) max_work = seen.max_work;
    }
    printf("ANARCH_PASS frames=%u fields=%u max_work_ticks=%" PRIu32 "\n", input.frames, fields, max_work);
    return 0;
}
