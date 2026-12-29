/* Field timing driver for tools/field_time.py. It replays a pad tape against a DOL
 * through the public API only, times each field and compares each frame with the
 * bytes stored in the tape. Not part of the library, CTest or tools/check.py. The
 * host clocks stay here, outside the core.
 *
 * Usage: field_time <dol> <tape> <passes 1..16>
 *        field_time --cpuid-signature
 * Exit:  0 ok, 1 harness failure, 2 usage, 3 workload drift (FIELD_DRIFT names the
 *        1-based tape row). Never a slowdown.
 *
 * One untimed pass, then the timed passes, all on one machine. Per tape row: reset
 * when field is 0 (untimed), set the pad and advance one field (advance_ns), read
 * the latched frame (read_ns). cpu_ns is this thread's CPU time over both. The
 * frame checks run after the last timestamp. Every pass is checked, and nothing is
 * printed until all passes matched.
 *
 * Clock rule, as in tools/bench_advance.c: Darwin hides CLOCK_MONOTONIC_RAW when
 * _POSIX_C_SOURCE is defined, so Apple uses the raw clock without the feature
 * macro; elsewhere POSIX.1-2008 CLOCK_MONOTONIC is used.
 */
#if !defined(__APPLE__)
#define _POSIX_C_SOURCE 200809L
#endif
#include "gamecubicle/gamecubicle.h"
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

#define DOL_CAP 32768u
#define ROW_CAP 320u
#define ROW_COUNT 309u
#define LINE_CAP 1700u
#define FIELD_LIMIT 121u
#define FRAME_BYTES 768u
#define MAX_PASSES 16u
#define FIELD_WORK UINT32_C(2702700) /* one field, as libretro/core.c advances it */

struct row {
    unsigned field;
    int buttons; /* -1: no pad */
    uint8_t frame[FRAME_BYTES];
};

struct samples {
    uint64_t advance_ns[ROW_COUNT], read_ns[ROW_COUNT], cpu_ns[ROW_COUNT];
};

static struct row tape[ROW_CAP];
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

static gc_machine *load_dol(const char *path) {
    static uint8_t bytes[DOL_CAP + 1u];
    FILE *file = fopen(path, "rb");
    if (!file) fail("dol open");
    const size_t size = fread(bytes, 1, sizeof bytes, file);
    if (!size || size > DOL_CAP || !feof(file) || ferror(file) || fclose(file)) fail("dol size");
    const gc_create_options options = {.struct_size = sizeof options,
                                       .profile = GC_PROFILE_HOMEBREW_PAIRED,
                                       .format = GC_CONTENT_DOL};
    gc_machine *machine = NULL;
    if (gc_create_homebrew_ex(&options, bytes, size, &machine) != GC_OK) fail("dol refused");
    return machine;
}

/* One pass over the tape. out is NULL for the untimed pass. */
static void run_pass(gc_machine *machine, struct samples *out) {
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

        const uint64_t cpu_start = now(CLOCK_THREAD_CPUTIME_ID);
        const uint64_t t0 = now(FIELD_CLOCK_ID);
        if (gc_set_pad_port(machine, 0, &pad) != GC_OK) fail("pad refused");
        uint32_t work = FIELD_WORK;
        while (work) {
            const uint32_t slice = work < GC_MAX_BUDGET ? work : GC_MAX_BUDGET;
            gc_progress progress;
            if (gc_advance(machine, slice, &progress) != GC_OK ||
                progress.stop != GC_BUDGET_EXHAUSTED || progress.retired != slice)
                drift(i + 1, "advance stopped early");
            work -= progress.retired;
        }
        const uint64_t t1 = now(FIELD_CLOCK_ID);
        const gc_status video = gc_read_video(machine, &info, pixels, sizeof pixels);
        const uint64_t t2 = now(FIELD_CLOCK_ID);
        const uint64_t cpu_end = now(CLOCK_THREAD_CPUTIME_ID);

        if (video != GC_OK) drift(i + 1, "no readable frame");
        if (info.flags || info.format != GC_VIDEO_YUYV422 || info.width != 32 || info.height != 12 ||
            info.stride_bytes != 64 || info.required_bytes != FRAME_BYTES)
            drift(i + 1, "frame geometry");
        if (info.field_serial != (uint64_t)row->field + 1) drift(i + 1, "field serial");
        if (memcmp(pixels, row->frame, FRAME_BYTES)) drift(i + 1, "frame bytes differ from the tape");
        if (out) {
            out->advance_ns[i] = t1 - t0;
            out->read_ns[i] = t2 - t1;
            out->cpu_ns[i] = cpu_end - cpu_start;
        }
    }
}

static void print_column(const char *name, const uint64_t values[ROW_COUNT]) {
    printf(",\"%s\":[", name);
    for (unsigned i = 0; i < ROW_COUNT; ++i) printf("%s%" PRIu64, i ? "," : "", values[i]);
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
    if (argc == 4) {
        const char *text = argv[3];
        while (*text >= '0' && *text <= '9' && passes <= MAX_PASSES)
            passes = passes * 10 + (unsigned)(*text++ - '0');
        if (*text) passes = 0;
    }
    if (passes < 1 || passes > MAX_PASSES) {
        fprintf(stderr, "FIELD_ARGS usage: field_time <dol> <tape> <passes 1..16>\n");
        return 2;
    }
    load_tape(argv[2]);
    gc_machine *machine = load_dol(argv[1]);
    run_pass(machine, NULL);
    for (unsigned pass = 0; pass < passes; ++pass) run_pass(machine, &timed[pass]);
    gc_destroy(machine);
    for (unsigned pass = 0; pass < passes; ++pass) {
        printf("{\"pass\":%u,\"clock\":\"%s\",\"cpu_clock\":\"CLOCK_THREAD_CPUTIME_ID\","
               "\"rows\":%u,\"instructions_per_field\":%" PRIu32,
               pass + 1, FIELD_CLOCK_NAME, ROW_COUNT, FIELD_WORK);
        print_column("advance_ns", timed[pass].advance_ns);
        print_column("read_ns", timed[pass].read_ns);
        print_column("cpu_ns", timed[pass].cpu_ns);
        printf("}\n");
    }
    return fflush(stdout) || ferror(stdout) ? 1 : 0;
}
