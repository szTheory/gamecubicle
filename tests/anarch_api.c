/* Replays a tape on the committed Anarch image and compares every latched field with the table that a host build of
 * the same source drew (tools/anarch_reference.py). Public API only. The expected bytes are never computed here.
 *
 *   anarch_api GAME.dol SLOW.dol TAPE TABLE [--prefix N | --measure | --wrong-frame | --wrong-tape | --wrong-cadence]
 *
 * Without a flag every segment of the tape runs, and the pass line is followed by one line of JSON that names what was
 * compared. SLOW.dol is the image with one planted long frame; only --wrong-cadence reads it.
 *
 * --prefix N runs only the first N frames of the first segment and does not report the case anarch_coverage.
 * --measure compares a tape of any content with its table, without milestones, and prints the longest frame of each
 * segment.
 *
 * Each of the other two flags plants one difference in a short run of the coverage segment and must find exactly that,
 * through the assertions of the normal run: exit 42 with its marker on stderr and nothing on stdout. The planted frame
 * K is the thirteenth after the first playing frame without a button; the game ignores the attack button for the first
 * 400 ms of play. --wrong-frame flips one captured byte in the lower half of the first field of frame K; --wrong-tape
 * holds frame K's buttons with the A bit flipped. Every other failure exits 1.
 *
 * --wrong-cadence runs the first frames of the coverage segment on SLOW.dol in place of the game. The same assertions
 * must find every field as in the table, exactly one frame, the planted one, on screen for more than two fields, and
 * the planted wait in the work time of the frame after it. They must still refuse the work time when the same run is
 * taken as from a guest that published none.
 *
 * Before any run the committed table must reach its milestones: the run that the tape is meant to show happens in it.
 * That includes one segment for each of the ten levels, with enough frames of play on the level and A held in some.
 * The case anarch_levels is reported only when all ten of those segments were compared.
 *
 * The full run replays the segments on two threads where POSIX threads exist. A thread only records what it saw of a
 * segment; the segments are judged and counted in tape order once all are replayed, so the output is that of a
 * sequential run. The threads share the image, the tape and the table, which nothing writes after parsing, and each has
 * its own capture buffer. The other modes use one thread.
 *
 * Each tape segment gets a new machine. The guest publishes the number of frames it has presented, so a field latched
 * while that number is n shows frame n - 1 and is compared with row n - 1. Every frame must be on screen for exactly
 * two fields, and the work of every frame, measured by the guest, must fit two fields of the time base. A run in which
 * the guest published no work time fails.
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
#if defined(__unix__) || defined(__APPLE__)
#include <pthread.h>
#include <stdatomic.h>
#define ANARCH_THREADS 2
#else
#define ANARCH_THREADS 1
#endif

#define CHECK(ok) do { if (!(ok)) { \
    fprintf(stderr, "anarch_api line %d: %s\n", __LINE__, #ok); \
    exit(1); \
} } while (0)

enum {
    DOL_BYTES = 1024 * 1024, TAPE_BYTES = 256 * 1024, TABLE_BYTES = 2 * 1024 * 1024,
    MAX_SEGMENTS = 16, MAX_FRAMES = 16384, NAME_BYTES = 32,
    FRAME_BYTES = 320 * 240 * 2, FIELDS_PER_FRAME = 2,
    FIELD_INSTRUCTIONS = 2702700, MAX_WORK_TICKS = 2 * 675675 /* two fields of the time base */,
    COUNT_OFFSET = 0, WORK_OFFSET = 4 /* from the result block's check words */,
    PLANT_AFTER = 13 /* frames of play before the planted one: 400 ms of 33 ms steps, and one more */,
    PLANT_LIMIT = 90 /* a control stays short: the gate gives it little time */, PLANT_TAIL = 8,
    CADENCE_FRAMES = 48,
    LONG_FRAME = 39 /* ANARCH_SLOW_FRAME=40 waits before it presents frame 40, so frame 39 stays on the screen */,
    LEVELS = 10, LEVEL_PLAYING = 60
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
    int wrong_frame, wrong_tape;
    unsigned at; /* the frame the difference is planted in */
} plant;

typedef struct {
    unsigned compared, differing, first_differing;
    unsigned off_cadence, first_off, off_fields;
    uint32_t max_work, max_work_frame;
    int planted; /* the captured byte of a field that was right was flipped */
} observation;

static uint8_t dol[DOL_BYTES + 1], slow_dol[DOL_BYTES + 1];
static uint8_t captures[ANARCH_THREADS][FRAME_BYTES]; /* one capture buffer per replaying thread */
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

/* The level of a segment named "level0" to "level9", or -1. */
static int level_of(const char *name) {
    return !strncmp(name, "level", 5) && name[5] >= '0' && name[5] <= '9' && !name[6] ? name[5] - '0' : -1;
}

/* Each level has its segment, with frames of play on that level and A held in some of them. */
static void require_levels(const tape *t) {
    for (unsigned level = 0; level < LEVELS; ++level) {
        char name[NAME_BYTES];
        (void)snprintf(name, sizeof name, "level%u", level);
        const segment *s = find_segment(t, name);
        unsigned playing = 0, firing = 0;
        for (unsigned i = s ? s->first : 0; s && i < s->first + s->count; ++i) {
            if (rows[i].state != 1 || rows[i].level != level) continue;
            ++playing;
            firing += (t->entries[i].buttons & GC_PAD_A) != 0;
        }
        if (playing < LEVEL_PLAYING || !firing) lacks(name, "60 frames of play on its level with A held in some");
    }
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
    require_levels(t);
    return found + 1 + LEVELS;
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

/* The field just latched, against the row of the frame on screen; flip plants a wrong byte in a field that is right. */
static void compare(const gc_machine *m, gc_video_info *info, const segment *s, unsigned on_screen, int flip,
                    uint8_t *frame, observation *seen) {
    if (info->flags || info->format != GC_VIDEO_YUYV422 || info->width != 320 || info->height != 240 ||
        info->stride_bytes != 640 || info->required_bytes != FRAME_BYTES) {
        fprintf(stderr, "anarch_api: segment %s frame %u: the field is not a 320x240 picture\n", s->name, on_screen);
        exit(1);
    }
    CHECK(gc_read_video(m, info, frame, FRAME_BYTES) == GC_OK);
    ++seen->compared;
    const uint64_t want = digests[s->first + on_screen];
    uint64_t got = fnv1a64(frame, FRAME_BYTES);
    if (flip && got == want) {
        frame[FRAME_BYTES / 2] ^= 1u; /* the lower half */
        got = fnv1a64(frame, FRAME_BYTES);
        seen->planted = got != want;
    }
    if (got != want && !seen->differing++) seen->first_differing = on_screen;
}

static observation run(const uint8_t *image, size_t size, const segment *s, const plant *planted, uint8_t *frame) {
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
                const unsigned on_screen = presented - 1;
                compare(m, &info, s, on_screen, planted->wrong_frame && on_screen == planted->at && !fields, frame,
                        &seen);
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
        if (presented + 1 < s->count) {
            entry next = entries[presented + 1];
            if (planted->wrong_tape && presented + 1 == planted->at) next.buttons ^= GC_PAD_A;
            set_pad(m, &next);
        }
    }
    gc_destroy(m);
    return seen;
}

/* The assertions on a run, returned as the set that failed: every field as in the table, two fields per frame, a work
 * time that was published and is inside two fields. A frame on the screen for another number of fields changes the
 * number compared, so that number is checked only where every frame took two. The runs and the failing controls all use
 * this. */
enum { BAD_FIELDS = 1, BAD_CADENCE = 2, BAD_WORK = 4 };

static unsigned judge(const segment *s, const observation *seen) {
    unsigned failed = 0;
    if (seen->differing || (!seen->off_cadence && seen->compared != FIELDS_PER_FRAME * s->count)) failed |= BAD_FIELDS;
    if (seen->off_cadence) failed |= BAD_CADENCE;
    if (!seen->max_work || seen->max_work >= MAX_WORK_TICKS) failed |= BAD_WORK;
    return failed;
}

static void require_good(const segment *s, const observation *seen) {
    const unsigned failed = judge(s, seen);
    if (!failed) return;
    if (failed & BAD_FIELDS) {
        fprintf(stderr, "anarch_api: segment %s: %u fields compared for %u frames, %u differ", s->name,
                seen->compared, s->count, seen->differing);
        if (seen->differing) fprintf(stderr, ", the first in frame %u", seen->first_differing);
        fputc('\n', stderr);
    }
    if (failed & BAD_CADENCE)
        fprintf(stderr,
                "anarch_api: segment %s: frames not on screen for two fields: %u, the first is frame %u with %u\n",
                s->name, seen->off_cadence, seen->first_off, seen->off_fields);
    if ((failed & BAD_WORK) && !seen->max_work)
        fprintf(stderr, "anarch_api: segment %s: the guest published no work time\n", s->name);
    else if (failed & BAD_WORK)
        fprintf(stderr, "anarch_api: segment %s: the work of frame %" PRIu32 " took %" PRIu32 " ticks, not under %d\n",
                s->name, seen->max_work_frame, seen->max_work, MAX_WORK_TICKS);
    exit(1);
}

static observation observed[MAX_SEGMENTS]; /* each written by one thread, read after the join */

#if ANARCH_THREADS > 1
/* The full run: each thread takes the next segment that no thread has taken and records its observation. */
static atomic_uint claimed;
static size_t replayed_size;

static void *replay(void *frame) {
    static const plant nothing;
    for (unsigned i; (i = atomic_fetch_add(&claimed, 1u)) < input.segment_count;)
        observed[i] = run(dol, replayed_size, &input.segments[i], &nothing, frame);
    return NULL;
}

static void replay_segments(size_t size) {
    pthread_t second;
    replayed_size = size;
    CHECK(!pthread_create(&second, NULL, replay, captures[1]));
    (void)replay(captures[0]);
    CHECK(!pthread_join(second, NULL));
}
#endif

/* The planted frame, from the table and the tape. */
static unsigned planted_frame(const segment *s) {
    unsigned i = 0;
    while (i < s->count && !(rows[s->first + i].state == 1 && !input.entries[s->first + i].buttons)) ++i;
    const unsigned at = i + PLANT_AFTER;
    CHECK(at < PLANT_LIMIT && at + PLANT_TAIL < s->count);
    return at;
}

/* One run of the coverage segment up to a few frames past the planted one. */
static int control(size_t size, int wrong_tape) {
    const segment *coverage = find_segment(&input, "coverage");
    const unsigned at = planted_frame(coverage);
    segment part = *coverage;
    part.count = at + 1u + PLANT_TAIL;
    const plant planted = {.wrong_frame = !wrong_tape, .wrong_tape = wrong_tape, .at = at};
    const observation seen = run(dol, size, &part, &planted, captures[0]);
    /* Every frame before the planted one matched, and nothing but the picture differed. */
    if (judge(&part, &seen) == BAD_FIELDS && seen.compared == FIELDS_PER_FRAME * part.count &&
        seen.first_differing == at && (wrong_tape || (seen.planted && seen.differing == 1))) {
        fprintf(stderr, "EXPECTED_ANARCH_WRONG_%s\n", wrong_tape ? "TAPE" : "FRAME");
        return 42;
    }
    fprintf(stderr,
            "anarch_api: the planted difference was not seen alone: frame %u planted, %u of %u fields compared, %u "
            "differ (first frame %u), %u frames off cadence, longest work %" PRIu32 " ticks\n",
            at, seen.compared, FIELDS_PER_FRAME * part.count, seen.differing, seen.first_differing, seen.off_cadence,
            seen.max_work);
    return 1;
}

/* The first frames of the coverage segment on the image with one long frame. */
static int cadence_control(size_t size) {
    const segment *coverage = find_segment(&input, "coverage");
    CHECK(coverage->count >= CADENCE_FRAMES);
    segment part = *coverage;
    part.count = CADENCE_FRAMES;
    static const plant nothing;
    const observation seen = run(slow_dol, size, &part, &nothing, captures[0]);
    observation silent = seen; /* the same run from a guest that published no work time */
    silent.max_work = 0;
    if (judge(&part, &seen) == (BAD_CADENCE | BAD_WORK) && judge(&part, &silent) == (BAD_CADENCE | BAD_WORK) &&
        seen.off_cadence == 1 && seen.first_off == LONG_FRAME && seen.off_fields > FIELDS_PER_FRAME &&
        seen.max_work_frame == LONG_FRAME + 1) {
        fprintf(stderr, "EXPECTED_ANARCH_WRONG_CADENCE\n");
        return 42;
    }
    fprintf(stderr,
            "anarch_api: the planted long frame was not seen alone: %u of %u fields compared, %u differ, %u frames off "
            "cadence (first frame %u with %u), longest work %" PRIu32 " ticks\n",
            seen.compared, FIELDS_PER_FRAME * part.count, seen.differing, seen.off_cadence, seen.first_off,
            seen.off_fields, seen.max_work);
    return 1;
}

int main(int argc, char **argv) {
    const char *flag = argc >= 6 ? argv[5] : "";
    const int measure = argc == 6 && !strcmp(flag, "--measure");
    const int wrong_frame = argc == 6 && !strcmp(flag, "--wrong-frame");
    const int wrong_tape = argc == 6 && !strcmp(flag, "--wrong-tape");
    const int wrong_cadence = argc == 6 && !strcmp(flag, "--wrong-cadence");
    unsigned prefix = 0;
    if (argc != 5 && !measure && !wrong_frame && !wrong_tape && !wrong_cadence &&
        !(argc == 7 && !strcmp(flag, "--prefix") && decimal(argv[6], &prefix) && prefix)) {
        fprintf(stderr, "usage: anarch_api GAME.dol SLOW.dol TAPE TABLE "
                        "[--prefix N | --measure | --wrong-frame | --wrong-tape | --wrong-cadence]\n");
        return 1;
    }
    const size_t size = read_file(argv[1], "image", dol, DOL_BYTES);
    const size_t slow_size = wrong_cadence ? read_file(argv[2], "slow image", slow_dol, DOL_BYTES) : 0;
    read_tape(argv[3], &input);
    read_table(argv[4], &input);
    const unsigned milestones = measure ? 0 : require_milestones(&input);
    if (wrong_frame || wrong_tape) return control(size, wrong_tape);
    if (wrong_cadence) return cadence_control(slow_size);

    static const plant nothing;
    if (prefix && prefix > input.segments[0].count) {
        fprintf(stderr, "anarch_api: the first segment has %u frames, not %u\n", input.segments[0].count, prefix);
        return 1;
    }
    unsigned frames = 0, fields = 0, coverage = 0, levels = 0;
    uint32_t max_work = 0;
    const int together = ANARCH_THREADS > 1 && !prefix && !measure; /* every segment is replayed before any is judged */
#if ANARCH_THREADS > 1
    if (together) replay_segments(size);
#endif
    for (unsigned i = 0; i < (prefix ? 1u : input.segment_count); ++i) {
        segment part = input.segments[i];
        if (prefix) part.count = prefix;
        const observation seen = together ? observed[i] : run(dol, size, &part, &nothing, captures[0]);
        if (measure) {
            printf("segment %s frames=%u max_work_ticks=%" PRIu32 "\n", part.name, part.count, seen.max_work);
            fflush(stdout); /* the figure of a segment that fails is printed too */
        }
        require_good(&part, &seen);
        frames += part.count;
        fields += seen.compared;
        if (!prefix && (!strcmp(part.name, "coverage") || !strcmp(part.name, "controls"))) coverage += part.count;
        if (!prefix && level_of(part.name) >= 0) ++levels; /* segment names are unique */
        if (seen.max_work > max_work) max_work = seen.max_work;
    }
    if (measure) return 0;

#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("ANARCH_PASS frames=%u fields=%u max_work_ticks=%" PRIu32 "\n", frames, fields, max_work);
    printf("{\"ndebug\":%s,\"cases\":[{\"name\":\"anarch_sequence\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"anarch_cadence\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"anarch_milestones\",\"checks\":%u,\"status\":\"passed\"}",
           ndebug, fields, frames, milestones);
    if (coverage) printf(",{\"name\":\"anarch_coverage\",\"checks\":%u,\"status\":\"passed\"}", coverage);
    if (levels == LEVELS) printf(",{\"name\":\"anarch_levels\",\"checks\":%u,\"status\":\"passed\"}", levels);
    printf("]}\n");
    return 0;
}
