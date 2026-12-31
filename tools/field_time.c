/* Field timing driver for tools/field_time.py. It replays a pad tape against a DOL
 * through the public API only, times each field and checks each frame. Not part of
 * the library, CTest or tools/check.py. The host clocks stay here, outside the core.
 *
 * Usage: field_time relay|anarch <dol> <rows> <passes 1..16>
 *        field_time --cpuid-signature
 * Exit:  0 ok, 1 harness failure, 2 usage, 3 workload drift (FIELD_DRIFT names the
 *        1-based row). Never a slowdown.
 *
 * One untimed pass, then the timed passes, all on one machine. A timed field is: set
 * the pad and advance one field (advance_ns), then read the latched frame (read_ns).
 * cpu_ns is this thread's CPU time over both. Reset, reading guest memory and the
 * frame checks run outside the timestamps. Every pass is checked, and nothing is
 * printed until all passes matched.
 *
 * relay: <rows> is the committed 309-row tape with its frame bytes. The machine is
 * reset when a row's field is 0. Each row is one field, compared with the stored
 * bytes after its last timestamp.
 *
 * anarch: <rows> holds one line per game frame, "none buttons stick_x stick_y digest",
 * written by field_time.py from the tape and the table that the host build drew. A
 * pass resets, runs LEAD_FIELDS untimed fields and then times two fields per game
 * frame. Before each field the pad is entry n + 1, n being the frame count the guest
 * has published (entry 0 while it is 0), as tests/anarch_api.c sets it. Each timed
 * field's frame is hashed after its last timestamp, and the pass ends by comparing
 * the FNV-1a 64 of every frame with the table.
 *
 * Clock rule, as in tools/bench_advance.c: Darwin hides CLOCK_MONOTONIC_RAW when
 * _POSIX_C_SOURCE is defined, so Apple uses the raw clock without the feature
 * macro; elsewhere POSIX.1-2008 CLOCK_MONOTONIC is used.
 */
#if !defined(__APPLE__)
#define _POSIX_C_SOURCE 200809L
#endif
#include "gamecubicle/gamecubicle.h"
#include "../devkit/include/gc_result.h" /* where the guest publishes its frame count */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#if defined(__x86_64__) || defined(__i386__)
#include <cpuid.h>
#endif

#if defined(__APPLE__) && defined(CLOCK_MONOTONIC_RAW)
#define FIELD_CLOCK_ID CLOCK_MONOTONIC_RAW
#define FIELD_CLOCK_NAME "CLOCK_MONOTONIC_RAW"
#elif defined(CLOCK_MONOTONIC)
#define FIELD_CLOCK_ID CLOCK_MONOTONIC
#define FIELD_CLOCK_NAME "CLOCK_MONOTONIC"
#else
#error "no monotonic host clock"
#endif
#if !defined(CLOCK_THREAD_CPUTIME_ID)
#error "no thread CPU clock"
#endif

#define RELAY_DOL_CAP 32768u
#define ANARCH_DOL_CAP 262144u
#define ROW_CAP 320u
#define ROW_COUNT 309u
#define LINE_CAP 1700u
#define FIELD_LIMIT 121u
#define FRAME_BYTES 768u
#define ANARCH_ROW_CAP 4096u /* game frames; the coverage segment has 2781 */
#define ANARCH_FRAME_BYTES (320u * 240u * 2u)
#define LEAD_FIELDS 4u /* fields before the first frame of the table is on screen */
#define SAMPLE_CAP (2u * ANARCH_ROW_CAP)
#define MAX_PASSES 16u
#define FIELD_WORK UINT32_C(2702700) /* one field, as libretro/core.c advances it */

struct row {
    unsigned field;
    int buttons; /* -1: no pad */
    uint8_t frame[FRAME_BYTES];
};

struct game_frame {
    gc_pad_port pad;
    uint64_t digest;
};

struct samples {
    uint64_t advance_ns[SAMPLE_CAP], read_ns[SAMPLE_CAP], cpu_ns[SAMPLE_CAP];
};

static struct row tape[ROW_CAP];
static struct game_frame game[ANARCH_ROW_CAP];
static unsigned game_frames;
static uint64_t seen[SAMPLE_CAP]; /* one digest per timed field of an anarch pass */
static uint8_t picture[ANARCH_FRAME_BYTES];
static struct samples timed[MAX_PASSES];

static void fail(const char *what) {
    fprintf(stderr, "FIELD_FAIL %s\n", what);
    exit(1);
}

static void drift(unsigned row, const char *what) {
    fprintf(stderr, "FIELD_DRIFT row %u: %s\n", row, what);
    exit(3);
}

static uint64_t now(clockid_t id) {
    struct timespec value;
    if (clock_gettime(id, &value)) fail("host clock unavailable");
    return (uint64_t)value.tv_sec * UINT64_C(1000000000) + (uint64_t)value.tv_nsec;
}

static int nibble(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

/* Thirteen columns, as tests/relay.c reads them: name field buttons start sample
 * latch x y elapsed score result hazard hex. */
static void load_tape(const char *path) {
    FILE *file = fopen(path, "r");
    if (!file) fail("tape open");
    char line[LINE_CAP], name[16], hex[2 * FRAME_BYTES + 1];
    unsigned rows = 0;
    while (fgets(line, sizeof line, file)) {
        unsigned field, x, y, elapsed, score, result, hazard;
        unsigned long long start, sampled, latch;
        int buttons, used = 0;
        if (!strchr(line, '\n') && !feof(file)) fail("tape line too long");
        if (rows == ROW_CAP) fail("tape has too many rows");
        if (sscanf(line, "%15s %u %d %llu %llu %llu %u %u %u %u %u %u %1536s%n", name, &field,
                   &buttons, &start, &sampled, &latch, &x, &y, &elapsed, &score, &result, &hazard,
                   hex, &used) != 13 ||
            line[(size_t)used + strspn(line + used, " \r\n")] != '\0')
            fail("tape row shape");
        if (field >= FIELD_LIMIT || buttons < -1 || strlen(hex) != 2 * FRAME_BYTES)
            fail("tape row bounds");
        tape[rows].field = field;
        tape[rows].buttons = buttons;
        for (unsigned i = 0; i < FRAME_BYTES; ++i) {
            const int high = nibble(hex[2 * i]), low = nibble(hex[2 * i + 1]);
            if (high < 0 || low < 0) fail("tape frame hex");
            tape[rows].frame[i] = (uint8_t)(high * 16 + low);
        }
        ++rows;
    }
    if (ferror(file) || fclose(file)) fail("tape read");
    if (rows != ROW_COUNT) fail("tape must have 309 rows");
}

/* The lines field_time.py wrote: "none buttons stick_x stick_y digest". */
static void load_frames(const char *path) {
    FILE *file = fopen(path, "r");
    if (!file) fail("frames open");
    char line[64];
    while (fgets(line, sizeof line, file)) {
        unsigned none, buttons, x, y;
        uint64_t digest;
        int used = 0;
        if (game_frames == ANARCH_ROW_CAP) fail("too many frames");
        if (sscanf(line, "%u %u %u %u %16" SCNx64 "%n", &none, &buttons, &x, &y, &digest, &used) != 5 ||
            strcmp(line + used, "\n"))
            fail("frames line shape");
        if (none > 1 || buttons > 0xffffu || x > 255 || y > 255) fail("frames line bounds");
        game[game_frames].pad = (gc_pad_port){.struct_size = sizeof(gc_pad_port),
                                              .device = none ? GC_PAD_NONE : GC_PAD_STANDARD,
                                              .buttons = buttons,
                                              .stick_x = (int8_t)((int)x - 128),
                                              .stick_y = (int8_t)((int)y - 128)};
        game[game_frames].digest = digest;
        ++game_frames;
    }
    if (ferror(file) || fclose(file)) fail("frames read");
    if (game_frames < 2) fail("fewer than two frames");
}

static gc_machine *load_dol(const char *path, size_t cap, gc_profile_id profile) {
    static uint8_t bytes[ANARCH_DOL_CAP + 1u];
    FILE *file = fopen(path, "rb");
    if (!file) fail("dol open");
    const size_t size = fread(bytes, 1, cap + 1u, file);
    if (!size || size > cap || !feof(file) || ferror(file) || fclose(file)) fail("dol size");
    const gc_create_options options = {.struct_size = sizeof options,
                                       .profile = profile,
                                       .format = GC_CONTENT_DOL};
    gc_machine *machine = NULL;
    if (gc_create_homebrew_ex(&options, bytes, size, &machine) != GC_OK) fail("dol refused");
    return machine;
}

/* One field: the pad set, one field of emulation, the latched frame read. Only this is
 * timed. ns gets the advance, read and thread CPU times. */
static gc_status run_field(gc_machine *machine, const gc_pad_port *pad, unsigned row, gc_video_info *info,
                           uint8_t *pixels, size_t size, uint64_t ns[3]) {
    const uint64_t cpu_start = now(CLOCK_THREAD_CPUTIME_ID);
    const uint64_t t0 = now(FIELD_CLOCK_ID);
    if (gc_set_pad_port(machine, 0, pad) != GC_OK) fail("pad refused");
    uint32_t work = FIELD_WORK;
    while (work) {
        const uint32_t slice = work < GC_MAX_BUDGET ? work : GC_MAX_BUDGET;
        gc_progress progress;
        if (gc_advance(machine, slice, &progress) != GC_OK ||
            progress.stop != GC_BUDGET_EXHAUSTED || progress.retired != slice)
            drift(row, "advance stopped early");
        work -= progress.retired;
    }
    const uint64_t t1 = now(FIELD_CLOCK_ID);
    const gc_status video = gc_read_video(machine, info, pixels, size);
    const uint64_t t2 = now(FIELD_CLOCK_ID);
    const uint64_t cpu_end = now(CLOCK_THREAD_CPUTIME_ID);
    ns[0] = t1 - t0;
    ns[1] = t2 - t1;
    ns[2] = cpu_end - cpu_start;
    return video;
}

static void keep(struct samples *out, unsigned sample, const uint64_t ns[3]) {
    out->advance_ns[sample] = ns[0];
    out->read_ns[sample] = ns[1];
    out->cpu_ns[sample] = ns[2];
}

/* One pass over the relay tape. out is NULL for the untimed pass. */
static void relay_pass(gc_machine *machine, struct samples *out) {
    for (unsigned i = 0; i < ROW_COUNT; ++i) {
        const struct row *row = &tape[i];
        if (!row->field && gc_reset(machine) != GC_OK) fail("reset");
        gc_pad_port pad = {.struct_size = sizeof pad};
        if (row->buttons >= 0) {
            pad.device = GC_PAD_STANDARD;
            pad.buttons = (uint32_t)row->buttons;
        }
        gc_video_info info = {.struct_size = sizeof info};
        uint8_t pixels[FRAME_BYTES];
        uint64_t ns[3];
        const gc_status video = run_field(machine, &pad, i + 1, &info, pixels, sizeof pixels, ns);

        if (video != GC_OK) drift(i + 1, "no readable frame");
        if (info.flags || info.format != GC_VIDEO_YUYV422 || info.width != 32 || info.height != 12 ||
            info.stride_bytes != 64 || info.required_bytes != FRAME_BYTES)
            drift(i + 1, "frame geometry");
        if (info.field_serial != (uint64_t)row->field + 1) drift(i + 1, "field serial");
        if (memcmp(pixels, row->frame, FRAME_BYTES)) drift(i + 1, "frame bytes differ from the tape");
        if (out) keep(out, i, ns);
    }
}

static uint32_t published_count(const gc_machine *machine) {
    uint8_t b[4];
    if (gc_read_memory(machine, GC_RESULT_ADDRESS + GC_RESULT_CHECK_OFFSET, b, sizeof b) != GC_OK)
        fail("frame count unreadable");
    return (uint32_t)b[0] << 24 | (uint32_t)b[1] << 16 | (uint32_t)b[2] << 8 | b[3];
}

static uint64_t fnv1a64(const uint8_t *bytes, size_t size) {
    uint64_t value = UINT64_C(14695981039346656037);
    for (size_t i = 0; i < size; ++i) value = (value ^ bytes[i]) * UINT64_C(1099511628211);
    return value;
}

/* One pass over the game's frames, two fields each. out is NULL for the untimed pass. */
static void anarch_pass(gc_machine *machine, struct samples *out) {
    if (gc_reset(machine) != GC_OK) fail("reset");
    for (unsigned field = 0; field < LEAD_FIELDS + 2 * game_frames; ++field) {
        const uint32_t count = published_count(machine);
        const unsigned entry = !count ? 0 : count < game_frames - 1 ? count + 1 : game_frames - 1;
        const unsigned at = field < LEAD_FIELDS ? 0 : field - LEAD_FIELDS;
        const unsigned row = at / 2 + 1;
        gc_video_info info = {.struct_size = sizeof info};
        uint64_t ns[3];
        const gc_status video =
            run_field(machine, &game[entry].pad, row, &info, picture, sizeof picture, ns);
        if (field < LEAD_FIELDS) continue;

        if (video != GC_OK) drift(row, "no readable frame");
        if (info.flags || info.format != GC_VIDEO_YUYV422 || info.width != 320 || info.height != 240 ||
            info.stride_bytes != 640 || info.required_bytes != ANARCH_FRAME_BYTES)
            drift(row, "frame geometry");
        if (info.field_serial != (uint64_t)field + 1) drift(row, "field serial");
        seen[at] = fnv1a64(picture, sizeof picture);
        if (out) keep(out, at, ns);
    }
    for (unsigned at = 0; at < 2 * game_frames; ++at)
        if (seen[at] != game[at / 2].digest) drift(at / 2 + 1, "frame bytes differ from the table");
}

static void print_column(const char *name, const uint64_t *values, unsigned count) {
    printf(",\"%s\":[", name);
    for (unsigned i = 0; i < count; ++i) printf("%s%" PRIu64, i ? "," : "", values[i]);
    printf("]");
}

/* The 12 bytes of CPUID leaf 0x40000000 as hex, or an empty line off x86. A hypervisor or
 * QEMU's TCG emulator names itself there; on bare hardware the bytes mean nothing. */
static int print_signature(void) {
#if defined(__x86_64__) || defined(__i386__)
    unsigned a, b, c, d;
    __cpuid(0x40000000u, a, b, c, d);
    const unsigned words[3] = {b, c, d};
    for (unsigned i = 0; i < 12; ++i) printf("%02x", (words[i / 4] >> (8 * (i % 4))) & 0xffu);
#endif
    printf("\n");
    return fflush(stdout) || ferror(stdout) ? 1 : 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--cpuid-signature")) return print_signature();
    unsigned passes = 0;
    int anarch = 0;
    if (argc == 5) {
        const char *text = argv[4];
        while (*text >= '0' && *text <= '9' && passes <= MAX_PASSES)
            passes = passes * 10 + (unsigned)(*text++ - '0');
        if (*text) passes = 0;
        anarch = !strcmp(argv[1], "anarch");
        if (!anarch && strcmp(argv[1], "relay")) passes = 0;
    }
    if (passes < 1 || passes > MAX_PASSES) {
        fprintf(stderr, "FIELD_ARGS usage: field_time relay|anarch <dol> <rows> <passes 1..16>\n");
        return 2;
    }
    if (anarch) load_frames(argv[3]);
    else load_tape(argv[3]);
    gc_machine *machine = anarch ? load_dol(argv[2], ANARCH_DOL_CAP, GC_PROFILE_HOMEBREW_CPU)
                                 : load_dol(argv[2], RELAY_DOL_CAP, GC_PROFILE_HOMEBREW_PAIRED);
    void (*const run_pass)(gc_machine *, struct samples *) = anarch ? anarch_pass : relay_pass;
    const unsigned fields = anarch ? 2 * game_frames : ROW_COUNT;
    run_pass(machine, NULL);
    for (unsigned pass = 0; pass < passes; ++pass) run_pass(machine, &timed[pass]);
    gc_destroy(machine);
    for (unsigned pass = 0; pass < passes; ++pass) {
        printf("{\"pass\":%u,\"clock\":\"%s\",\"cpu_clock\":\"CLOCK_THREAD_CPUTIME_ID\","
               "\"rows\":%u,\"instructions_per_field\":%" PRIu32,
               pass + 1, FIELD_CLOCK_NAME, fields, FIELD_WORK);
        print_column("advance_ns", timed[pass].advance_ns, fields);
        print_column("read_ns", timed[pass].read_ns, fields);
        print_column("cpu_ns", timed[pass].cpu_ns, fields);
        printf("}\n");
    }
    return fflush(stdout) || ferror(stdout) ? 1 : 0;
}
