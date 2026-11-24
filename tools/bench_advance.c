/* Local manual benchmark driver for gc_advance. Not part of the library, CTest,
 * tools/check.py or CI. It uses only the public header and keeps every host clock
 * outside the core. Reset is never inside a timed window.
 *
 * Usage: bench_advance <surface-fixture-path> [--samples N]   (N >= 9, default 9)
 * Exit:  0 success, 1 harness failure, 2 usage, 3 workload drift (never slowdown).
 *
 * Clock rule: Darwin hides CLOCK_MONOTONIC_RAW when _POSIX_C_SOURCE is defined and
 * its CLOCK_MONOTONIC is only microsecond granular, so Apple uses the raw clock and
 * does not define the feature macro; elsewhere POSIX.1-2008 CLOCK_MONOTONIC is used;
 * C11 timespec_get is the last, coarse, announced fallback.
 */
#if !defined(__APPLE__)
#define _POSIX_C_SOURCE 200809L
#endif
#include "gamecubicle/gamecubicle.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#if defined(__APPLE__) && defined(CLOCK_MONOTONIC_RAW)
#define BENCH_CLOCK_ID CLOCK_MONOTONIC_RAW
#define BENCH_CLOCK_NAME "CLOCK_MONOTONIC_RAW"
#define BENCH_USE_GETTIME 1
#elif defined(CLOCK_MONOTONIC)
#define BENCH_CLOCK_ID CLOCK_MONOTONIC
#define BENCH_CLOCK_NAME "CLOCK_MONOTONIC"
#define BENCH_USE_GETTIME 1
#elif defined(TIME_UTC)
#define BENCH_CLOCK_NAME "timespec_get(TIME_UTC)"
#define BENCH_USE_GETTIME 0
#else
#error "no usable host clock for the benchmark"
#endif

#define FIXTURE_CAP 1080u
#define MIN_SAMPLES 9u
#define MAX_SAMPLES 4096u
#define SURFACE_RETIRED 1629u
#define SURFACE_IDLE_PC UINT32_C(0x8000310c)
#define STORE_LOOP_CALLS 200u

static uint64_t samples_ns[MAX_SAMPLES];

static int now_ns(uint64_t *out) {
    struct timespec ts;
#if BENCH_USE_GETTIME
    if (clock_gettime(BENCH_CLOCK_ID, &ts) != 0) return 0;
#else
    if (timespec_get(&ts, TIME_UTC) != TIME_UTC) return 0;
#endif
    *out = (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
    return 1;
}

/* Same bounded cap-plus-one reader as consumer/main.c. */
static const char *read_fixture(const char *path, uint8_t *bytes, size_t cap, size_t *size) {
    FILE *file = fopen(path, "rb");
    if (!file) return "open";
    size_t count = fread(bytes, 1, cap + 1, file);
    int failed = ferror(file), ended = feof(file), closed = fclose(file);
    if (failed || closed) return "read";
    if (!count || count > cap) return "size";
    if (!ended) return "read";
    *size = count; return NULL;
}

static void drift(const char *workload, const gc_progress *p) {
    fprintf(stderr, "BENCH_DRIFT %s retired=%u stop=%d pc=0x%08x\n", workload,
            (unsigned)p->retired, (int)p->stop, (unsigned)p->pc);
    exit(3);
}

/* One surface sample: reset is untimed, exactly one gc_advance is timed. */
static int surface_sample(gc_machine *m, uint64_t *ns) {
    gc_progress p = {GC_BUDGET_EXHAUSTED, 0, 0, 0};
    uint64_t start, end;
    if (gc_reset(m) != GC_OK) return -1;
    if (!now_ns(&start)) return -1;
    gc_status status = gc_advance(m, SURFACE_RETIRED, &p);
    if (!now_ns(&end)) return -1;
    if (status != GC_OK) return -1;
    if (p.retired != SURFACE_RETIRED || p.stop != GC_BUDGET_EXHAUSTED || p.pc != SURFACE_IDLE_PC)
        drift("surface", &p);
    *ns = end - start;
    return 0;
}

/* One store-loop sample: reset is untimed, one window of STORE_LOOP_CALLS advances is timed. */
static int store_loop_sample(gc_machine *m, uint64_t *ns) {
    gc_progress p = {GC_BUDGET_EXHAUSTED, 0, 0, 0};
    uint64_t start, end;
    int drifted = 0;
    if (gc_reset(m) != GC_OK) return -1;
    if (!now_ns(&start)) return -1;
    for (unsigned i = 0; i < STORE_LOOP_CALLS; ++i) {
        if (gc_advance(m, GC_MAX_BUDGET, &p) != GC_OK) return -1;
        if (p.retired != GC_MAX_BUDGET || p.stop != GC_BUDGET_EXHAUSTED) { drifted = 1; break; }
    }
    if (!now_ns(&end)) return -1;
    if (drifted) drift("store_loop", &p);
    *ns = end - start;
    return 0;
}

static void emit(const char *workload, unsigned samples, uint64_t retired_per_sample) {
    printf("{\"workload\":\"%s\",\"clock\":\"%s\",\"samples\":%u,\"ns\":[", workload, BENCH_CLOCK_NAME, samples);
    for (unsigned i = 0; i < samples; ++i) printf("%s%llu", i ? "," : "", (unsigned long long)samples_ns[i]);
    printf("],\"retired_per_sample\":%llu}\n", (unsigned long long)retired_per_sample);
}

static int run_workload(const char *workload, gc_machine *m, unsigned samples,
                        int (*sample)(gc_machine *, uint64_t *), uint64_t retired_per_sample) {
    uint64_t discard;
    if (sample(m, &discard)) return -1; /* untimed warm-up, same drift guard */
    for (unsigned i = 0; i < samples; ++i)
        if (sample(m, &samples_ns[i])) return -1;
    emit(workload, samples, retired_per_sample);
    return 0;
}

static int parse_samples(const char *text, unsigned *out) {
    char *end = NULL;
    unsigned long value;
    if (!text || !*text || *text == '-' || *text == '+') return 0;
    value = strtoul(text, &end, 10);
    if (*end || value > MAX_SAMPLES) return 0;
    *out = (unsigned)value;
    return 1;
}

int main(int argc, char **argv) {
    unsigned samples = MIN_SAMPLES;
    static uint8_t fixture[FIXTURE_CAP + 1u];
    size_t size = 0;
    if (argc != 2 && argc != 4) { fputs("BENCH_ARGS usage: bench_advance <surface-fixture-path> [--samples N]\n", stderr); return 2; }
    if (argc == 4) {
        if (strcmp(argv[2], "--samples") != 0 || !parse_samples(argv[3], &samples)) {
            fputs("BENCH_ARGS invalid --samples value\n", stderr); return 2;
        }
        if (samples < MIN_SAMPLES) { fputs("BENCH_ARGS --samples below 9 is refused\n", stderr); return 2; }
    }
#if !BENCH_USE_GETTIME
    fputs("BENCH_WARN coarse wall-clock\n", stderr);
#endif
    const char *reason = read_fixture(argv[1], fixture, FIXTURE_CAP, &size);
    if (reason) { fprintf(stderr, "BENCH_ERROR fixture %s\n", reason); return 1; }

    gc_machine *machine = NULL;
    if (gc_create_homebrew(GC_CONTENT_ELF, fixture, size, &machine) != GC_OK) {
        fputs("BENCH_ERROR surface create\n", stderr); return 1;
    }
    int failed = run_workload("surface", machine, samples, surface_sample, SURFACE_RETIRED);
    gc_destroy(machine);
    if (failed) { fputs("BENCH_ERROR surface run\n", stderr); return 1; }

    /* lis r5,1; ori r5,r5,0x800; stw r3,0(r5); lwz r4,0(r5); b .-8 (I-form: 0x48000000 | (-8 & 0x03fffffc)). */
    static const uint32_t words[5] = {
        UINT32_C(0x3CA00001), UINT32_C(0x60A50800), UINT32_C(0x90650000),
        UINT32_C(0x80850000), UINT32_C(0x4BFFFFF8)};
    uint8_t image[20];
    for (size_t i = 0; i < 5; ++i) {
        image[4 * i] = (uint8_t)(words[i] >> 24); image[4 * i + 1] = (uint8_t)(words[i] >> 16);
        image[4 * i + 2] = (uint8_t)(words[i] >> 8); image[4 * i + 3] = (uint8_t)words[i];
    }
    machine = NULL;
    if (gc_create(image, sizeof(image), &machine) != GC_OK) { fputs("BENCH_ERROR store_loop create\n", stderr); return 1; }
    failed = run_workload("store_loop", machine, samples, store_loop_sample,
                          (uint64_t)STORE_LOOP_CALLS * GC_MAX_BUDGET);
    gc_destroy(machine);
    if (failed) { fputs("BENCH_ERROR store_loop run\n", stderr); return 1; }
    return 0;
}
