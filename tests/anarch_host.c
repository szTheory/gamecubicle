/* Host build of the Anarch platform file: draws, on this computer, the frames the guest image must show for a tape.
 * Test code, never shipped.
 *
 *   anarch_host TAPE SEGMENT
 *
 * It plays one segment of the tape, one process per segment so that the game starts fresh, and prints one table row
 * per frame: segment, frame, digest of the presented picture, game state, level, weapon, health. It uses no emulator
 * header and reads no DOL; tools/anarch_reference.py compiles it with the system C compiler.
 *
 * Indexing rule, the same for host and guest: frame i, counted from 0, is call i of SFG_mainLoopBody; it uses tape
 * entry i; its picture is the one present number i + 1 shows.
 *
 * Tape: a line "= name" starts a segment (lowercase letters and digits), "#" lines are comments, and every other line
 * is "count buttons [stickX stickY]" (count at least 1, buttons four hex digits, sticks two hex wire bytes, 80 80 when
 * left out) or "count none" (no pad). Fields are separated by one space. The first two frames of a segment are equal,
 * because the guest reads the pad for both of them before the reader of its frame count can change it. */
#include "../games/anarch/anarch.c"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { TAPE_BYTES = 256 * 1024, MAX_SEGMENTS = 16, MAX_FRAMES = 16384, NAME_BYTES = 32 };

/* The layer this build supplies: two buffers that swap on present, and the pad of the tape. */
static uint16_t screens[2][GC_VIDEO_WIDTH * GC_VIDEO_HEIGHT];
static unsigned drawing;
static uint32_t held, held_sticks;

void gc_platform_init(void) {
    for (unsigned i = 0; i < GC_VIDEO_WIDTH * GC_VIDEO_HEIGHT; i++) screens[0][i] = screens[1][i] = 0x1080u;
    drawing = 1;
}
uint16_t *gc_video_back(void) { return screens[drawing]; }
void gc_video_present(void) { drawing ^= 1u; }
void gc_video_colour(uint8_t r, uint8_t g, uint8_t b, uint16_t *even, uint16_t *odd) {
    const int32_t y = ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16;
    const int32_t u = ((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128;
    const int32_t v = ((112 * r - 94 * g - 18 * b + 128) >> 8) + 128;
    *even = (uint16_t)((y << 8) | u);
    *odd = (uint16_t)((y << 8) | v);
}
uint32_t gc_pad_buttons(void) { return held; }
uint32_t gc_pad_sticks(void) { return held_sticks; }
uint32_t gc_time_ticks(void) { return 0; }

typedef struct {
    uint16_t buttons;
    uint8_t x, y, none;
} entry;

typedef struct {
    char name[NAME_BYTES];
    unsigned first, count;
} segment;

static entry entries[MAX_FRAMES];
static segment segments[MAX_SEGMENTS];
static unsigned segment_count, frame_count;
static char text[TAPE_BYTES + 1];

static void refuse(unsigned line, const char *why) {
    fprintf(stderr, "anarch_host: malformed tape: line %u: %s\n", line, why);
    exit(1);
}

/* Exactly this many lowercase hex digits. */
static int hexadecimal(const char *s, unsigned digits, uint32_t *out) {
    uint32_t value = 0;
    if (strlen(s) != digits) return 0;
    for (unsigned i = 0; i < digits; ++i) {
        if (s[i] >= '0' && s[i] <= '9') value = value << 4 | (uint32_t)(s[i] - '0');
        else if (s[i] >= 'a' && s[i] <= 'f') value = value << 4 | (uint32_t)(s[i] - 'a' + 10);
        else return 0;
    }
    *out = value;
    return 1;
}

static int decimal(const char *s, unsigned *out) {
    unsigned value = 0;
    if (!*s) return 0;
    for (; *s; ++s) {
        if (*s < '0' || *s > '9' || value > MAX_FRAMES) return 0;
        value = value * 10u + (unsigned)(*s - '0');
    }
    *out = value;
    return 1;
}

static int same(const entry *a, const entry *b) {
    return a->buttons == b->buttons && a->x == b->x && a->y == b->y && a->none == b->none;
}

static void end_segment(unsigned line) {
    if (!segment_count) return;
    const segment *s = &segments[segment_count - 1];
    if (s->count < 2 || !same(&entries[s->first], &entries[s->first + 1]))
        refuse(line, "a segment does not start with two equal frames");
}

static void data_line(unsigned line, char *s) {
    char *field[4];
    unsigned fields = 1;
    field[0] = s;
    for (char *p = s; *p; ++p) {
        if (*p != ' ') continue;
        *p = '\0';
        if (fields == 4) refuse(line, "too many fields");
        field[fields++] = p + 1;
    }
    if (!segment_count) refuse(line, "frames before the first segment");
    unsigned count = 0;
    if (!decimal(field[0], &count) || !count) refuse(line, "bad count");
    entry e = {0, 0x80, 0x80, 0};
    if (fields == 2 && !strcmp(field[1], "none")) {
        e.none = 1;
    } else {
        uint32_t mask = 0, x = 0x80, y = 0x80;
        if (fields != 2 && fields != 4) refuse(line, "bad field count");
        if (!hexadecimal(field[1], 4, &mask) || (mask & ~GC_BUTTON_MASK)) refuse(line, "bad buttons");
        if (fields == 4 && (!hexadecimal(field[2], 2, &x) || !hexadecimal(field[3], 2, &y)))
            refuse(line, "bad stick bytes");
        e.buttons = (uint16_t)mask;
        e.x = (uint8_t)x;
        e.y = (uint8_t)y;
    }
    if (count > MAX_FRAMES - frame_count) refuse(line, "too many frames");
    while (count--) {
        entries[frame_count++] = e;
        ++segments[segment_count - 1].count;
    }
}

static void read_tape(const char *path) {
    FILE *file = fopen(path, "rb");
    if (!file) refuse(0, "cannot open");
    const size_t size = fread(text, 1, sizeof text, file);
    if (ferror(file) || fclose(file)) refuse(0, "cannot read");
    if (!size || size > TAPE_BYTES || text[size - 1] != '\n' || memchr(text, '\0', size)) refuse(0, "bad size or end");
    text[size] = '\0';
    unsigned line = 0;
    for (char *s = text, *end; *s; s = end + 1) {
        end = strchr(s, '\n');
        *end = '\0';
        ++line;
        if (*s == '#') continue;
        if (*s != '=') {
            data_line(line, s);
            continue;
        }
        end_segment(line);
        const size_t length = s[1] == ' ' ? strlen(s + 2) : 0;
        if (!length || length >= NAME_BYTES || strspn(s + 2, "abcdefghijklmnopqrstuvwxyz0123456789") != length)
            refuse(line, "bad segment name");
        if (segment_count == MAX_SEGMENTS) refuse(line, "too many segments");
        for (unsigned i = 0; i < segment_count; ++i)
            if (!strcmp(segments[i].name, s + 2)) refuse(line, "segment name used twice");
        memcpy(segments[segment_count].name, s + 2, length + 1);
        segments[segment_count].first = frame_count;
        ++segment_count;
    }
    if (!segment_count) refuse(line, "no segment");
    end_segment(line);
}

/* FNV-1a 64 over the picture's bytes, the high byte of each halfword first, as the guest stores them. */
static uint64_t digest(const uint16_t *picture) {
    uint64_t value = UINT64_C(14695981039346656037);
    for (unsigned i = 0; i < GC_VIDEO_WIDTH * GC_VIDEO_HEIGHT; i++) {
        value = (value ^ (uint8_t)(picture[i] >> 8)) * UINT64_C(1099511628211);
        value = (value ^ (uint8_t)picture[i]) * UINT64_C(1099511628211);
    }
    return value;
}

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr, "usage: anarch_host TAPE SEGMENT\n");
        return 1;
    }
    read_tape(argv[1]);
    const segment *s = NULL;
    for (unsigned i = 0; i < segment_count; ++i)
        if (!strcmp(segments[i].name, argv[2])) s = &segments[i];
    if (!s) {
        fprintf(stderr, "anarch_host: the tape has no segment %s\n", argv[2]);
        return 1;
    }
    anarch_boot();
    for (unsigned i = 0; i < s->count; ++i) {
        const entry *e = &entries[s->first + i];
        held = e->buttons; /* 0 with no pad */
        held_sticks = (uint32_t)e->x << 8 | e->y; /* 0x8080 with no pad */
        anarch_frame();
        printf("%s\t%u\t%016llx\t%u\t%u\t%u\t%u\n", s->name, i, (unsigned long long)digest(screens[drawing ^ 1u]),
               (unsigned)SFG_game.state, (unsigned)SFG_currentLevel.levelNumber, (unsigned)SFG_player.weapon,
               (unsigned)SFG_player.health);
    }
    return fflush(stdout) || ferror(stdout) ? 1 : 0;
}
