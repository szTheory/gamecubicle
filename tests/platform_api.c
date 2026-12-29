/* Runs the kit's platform example and compares every latched field with the table of tools/platform_reference.py.
 * Public API only. The expected bytes are never computed here.
 *
 *   platform_api FRAMES.dol EXPECTED.tsv [--wrong-frame]
 *
 * --wrong-frame flips one captured byte of field 5 and must find exactly that difference: exit 42 with the marker
 * EXPECTED_PLATFORM_WRONG_FRAME on stderr. Every other failure exits 1. */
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

enum {
    DOL_BYTES = 4 * 1024 * 1024, TABLE_BYTES = 64 * 1024, MAX_ROWS = 256, FRAME_BYTES = 320 * 240 * 2,
    HALF_BYTES = FRAME_BYTES / 2, WRONG_SERIAL = 5, BOUND = 200000000
};

typedef struct {
    int blank;
    char top[17], bottom[17];
} row;

static uint8_t dol[DOL_BYTES + 1], frame[FRAME_BYTES];
static char table[TABLE_BYTES + 1];
static row rows[MAX_ROWS];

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

static int digest_text(const char *s) { return strlen(s) == 16 && strspn(s, "0123456789abcdef") == 16; }

/* Tab separated: serial, kind, frame, top digest, bottom digest, pad mask, ticks. Serials count up from 1. The
 * last two columns are not used yet and must be "-". */
static unsigned read_table(const char *path) {
    const size_t size = read_file(path, table, TABLE_BYTES);
    CHECK(table[size - 1] == '\n' && !memchr(table, '\0', size));
    table[size] = '\0';
    unsigned count = 0;
    for (char *line = table, *end; *line; line = end + 1) {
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
        CHECK(fields == 7 && count < MAX_ROWS);
        unsigned serial = 0, number = 0;
        CHECK(decimal(field[0], &serial) && serial == count + 1);
        row *r = &rows[count++];
        r->blank = !strcmp(field[1], "blank");
        CHECK(r->blank || !strcmp(field[1], "black") || !strcmp(field[1], "frame"));
        if (!strcmp(field[1], "frame")) CHECK(decimal(field[2], &number));
        else CHECK(!strcmp(field[2], "-"));
        if (r->blank) {
            CHECK(!strcmp(field[3], "-") && !strcmp(field[4], "-"));
        } else {
            CHECK(digest_text(field[3]) && digest_text(field[4]));
            memcpy(r->top, field[3], sizeof r->top);
            memcpy(r->bottom, field[4], sizeof r->bottom);
        }
        CHECK(!strcmp(field[5], "-") && !strcmp(field[6], "-"));
    }
    CHECK(count);
    return count;
}

static uint64_t fnv1a64(const uint8_t *bytes, size_t n) {
    uint64_t value = UINT64_C(14695981039346656037);
    for (size_t i = 0; i < n; ++i) value = (value ^ bytes[i]) * UINT64_C(1099511628211);
    return value;
}

static int same_picture(const row *r) {
    char top[17], bottom[17];
    snprintf(top, sizeof top, "%016" PRIx64, fnv1a64(frame, HALF_BYTES));
    snprintf(bottom, sizeof bottom, "%016" PRIx64, fnv1a64(frame + HALF_BYTES, HALF_BYTES));
    return !strcmp(top, r->top) && !strcmp(bottom, r->bottom);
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

int main(int argc, char **argv) {
    const int wrong_frame = argc == 4 && !strcmp(argv[3], "--wrong-frame");
    if (argc != 3 && !wrong_frame) {
        fprintf(stderr, "usage: platform_api FRAMES.dol EXPECTED.tsv [--wrong-frame]\n");
        return 1;
    }
    const size_t dol_size = read_file(argv[1], dol, DOL_BYTES);
    const unsigned count = read_table(argv[2]);
    const gc_create_options options = {.struct_size = sizeof options, .profile = GC_PROFILE_HOMEBREW_CPU,
                                       .format = GC_CONTENT_DOL};
    gc_machine *m = NULL;
    CHECK(gc_create_homebrew_ex(&options, dol, dol_size, &m) == GC_OK);

    uint64_t serial = 0, retired = 0;
    unsigned differing = 0, first_differing = 0, planted = 0;
    int done = 0;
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
            if (serial <= count) {
                const row *r = &rows[serial - 1];
                if (r->blank) {
                    CHECK(info.flags == GC_VIDEO_BLANK);
                } else {
                    CHECK(!info.flags && info.format == GC_VIDEO_YUYV422 && info.width == 320 &&
                          info.height == 240 && info.stride_bytes == 640 && info.required_bytes == FRAME_BYTES);
                    CHECK(gc_read_video(m, &info, frame, sizeof frame) == GC_OK);
                    int same = same_picture(r);
                    if (wrong_frame && serial == WRONG_SERIAL && same) {
                        frame[0] ^= 1u;
                        same = same_picture(r);
                        planted = !same;
                    }
                    if (!same && !differing++) first_differing = (unsigned)serial;
                }
            }
        }
        done = serial >= count && completed(m);
    }
    gc_destroy(m);
    if (wrong_frame && planted && differing == 1) {
        fprintf(stderr, "EXPECTED_PLATFORM_WRONG_FRAME\n");
        return 42;
    }
    if (differing) {
        fprintf(stderr, "platform_api: %u fields differ from the table, the first is field %u\n", differing,
                first_differing);
        return 1;
    }
    CHECK(!wrong_frame);
    printf("PLATFORM_PASS fields=%u\n", count);
    return 0;
}
