/* Local manual benchmark driver for gc_advance. Not part of the library, CTest,
 * tools/check.py or CI. It uses only the public header and keeps every host clock
 * outside the core. Reset is never inside a timed window.
 *
 * Usage: bench_advance <surface-fixture-path> [--samples N] [--si-fixture PATH] [--irq-fixture PATH]
 *        [--irq-expect-wrong] [--corrupt-handler] [--short-handler]
 *        (N >= 9, default 9; --corrupt-handler and --short-handler are the int_isr drift controls of the
 *        self-test and are refused by a binary that has no int_isr workload; --irq-fixture is required by a
 *        binary that has the int profile and is accepted and ignored by one that has not; --irq-expect-wrong is
 *        the int_guest entry-count control of the self-test and is refused by a binary without the profile)
 * Exit:  0 success, 1 harness failure, 2 usage, 3 workload drift (never slowdown).
 *
 * Workloads. surface and store_loop are the original two and are unchanged. si_guest runs the
 * admitted v0.6 compiled guest (default fixtures/si/fixture.elf, PATH of --si-fixture) on
 * homebrew-si-1 for SI_GUEST_CALLS bounded advances: every profile executes any branch added to
 * the per-instruction path, so this guest on its own legacy profile is the primary regression
 * workload. int_ee0 is the same guest on homebrew-int-1 with EE never set (no delivery); it is
 * compiled only when the public header defines GC_HOMEBREW_INT_PROFILE, so a tree without that
 * profile simply lacks the row (bench.py prints n/a, not a failure).
 *
 * int_guest is the admitted compiled ISR guest (default fixtures/irq/fixture.elf, PATH of --irq-fixture) on
 * homebrew-int-1, advanced through its whole 19-field window of INT_GUEST_RETIRED retired instructions per sample
 * with the v0.6 literal pad tape applied between calls (the same literals and the same trimming as
 * tests/irq_guest_api.c). It runs in the normal binary, so every entry is raised by the device lines (no private
 * test seam). It is a candidate-side-only, non-gating row; the frozen verdict tool ignores it. After every sample
 * the taken external and decrementer counters read through gc_read_interrupt_state must equal the oracle counters
 * of python3 -I tools/irq_reference.py --guest-counters (ext_entries 19, dec_entries 0), else BENCH_DRIFT int_guest.
 * The guest depends on the physical RAM alias rule of the tree under test, so bench.py compiles this driver with
 * -DBENCH_NO_INT_GUEST for a tree that lacks that rule: the workload is then not built or run and bench.py reports
 * it as not_applicable instead of a drift.
 *
 * int_isr is built only into the separate seam binary (BENCH_ISR_ONLY, compiled by bench.py with
 * GC_TEST_ALLOCATIONS=1 and the tree's private src directory on the include path, only for trees
 * that define the profile macro). It is a HAND-ASSEMBLED storm loop standing in for the compiled
 * ISR guest (that guest is probed, not run, in phase 19): EE is set by mtmsr, the external line
 * is held asserted through the private test seam, so every rfi re-enters the thin handler (entry,
 * three handler instructions, rfi). Its number bounds delivery cost and makes no claim about the
 * compiled guest. Words below, derived from the PowerPC encodings (primary opcode in bits 0-5):
 *   main    0x80003100: lis r3,0 (0x3C600000); ori r3,r3,0x8000 (0x60638000, MSR[EE] is 0x8000);
 *                       mtmsr r3 (opcode 31, rS=3, XO 146: 0x7C600124); b . (0x48000000)
 *   handler 0x80000500 (external vector): addi r4,r4,1 x3 (opcode 14, rD=4, rA=4, SIMM=1:
 *                       0x38840001); rfi (opcode 19, XO 50: 0x4C000064)
 * The first delivery happens right after mtmsr; after every rfi EE is restored and the line is
 * still asserted, so the b . word is never executed again.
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
#if defined(BENCH_ISR_ONLY) && defined(GC_HOMEBREW_INT_PROFILE) && defined(GC_TEST_ALLOCATIONS)
#include "test_int.h"
#define BENCH_HAVE_ISR 1
#endif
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

/* Functions only some build variants call (the seam-only variant drops most workloads). */
#if defined(__GNUC__) || defined(__clang__)
#define BENCH_UNUSED __attribute__((unused))
#else
#define BENCH_UNUSED
#endif

#define FIXTURE_CAP 1080u
#define MIN_SAMPLES 9u
#define MAX_SAMPLES 4096u
#define SURFACE_RETIRED 1629u
#define SURFACE_IDLE_PC UINT32_C(0x8000310c)
#define STORE_LOOP_CALLS 200u
#define SI_FIXTURE_CAP 4096u
#define SI_GUEST_CALLS 64u
#define ISR_CALLS 64u
#define IRQ_FIXTURE_CAP 4096u
/* Exact entry count of one int_isr sample (review finding IN-02). A sample retires ISR_CALLS times
 * GC_MAX_BUDGET instructions. The first ISR_PROLOGUE are the main line (lis, ori, mtmsr); the first entry is
 * delivered right after the mtmsr, and from then on every group of ISR_ENTRY_LEN instructions is one entry
 * (three handler additions and the rfi). Entry k is delivered when 3 + 4 * (k - 1) instructions have retired
 * and the budget is not yet spent, so the count is the instructions after the prologue divided by four,
 * rounded up for a final partial handler: (T - 3 + 3) / 4 = T / 4 = 65536 for T = 262144. The final
 * delivery check of a call that ends with its budget exhausted happens at the first fetch of the next call
 * and therefore does not occur inside the sample. */
#define ISR_PROLOGUE 3u
#define ISR_ENTRY_LEN 4u
#define ISR_ENTRIES ((uint32_t)(((uint64_t)ISR_CALLS * GC_MAX_BUDGET - ISR_PROLOGUE + (ISR_ENTRY_LEN - 1u)) / ISR_ENTRY_LEN))
/* Observed once on the unmodified v0.6 core with the admitted fixture (reset, then SI_GUEST_CALLS
 * advances of GC_MAX_BUDGET); the drift check asserts the same end pc, so the workload cannot
 * silently change what it executes. */
#define SI_GUEST_END_PC UINT32_C(0x800034cc)
#define ENTRY_PC UINT32_C(0x80003100)
#define EXT_VECTOR UINT32_C(0x80000500)

static uint64_t samples_ns[MAX_SAMPLES];
#ifdef BENCH_HAVE_ISR
static int corrupt_handler; /* self-test control: zero the first handler word of the int_isr image */
static int short_handler;   /* self-test control: a three-instruction handler, so the entry count changes */
#endif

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
static BENCH_UNUSED const char *read_fixture(const char *path, uint8_t *bytes, size_t cap, size_t *size) {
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
static BENCH_UNUSED int surface_sample(gc_machine *m, uint64_t *ns) {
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
static BENCH_UNUSED int store_loop_sample(gc_machine *m, uint64_t *ns) {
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

/* Windows of SI_GUEST_CALLS advances of the compiled SI guest; used by si_guest and int_ee0. */
static BENCH_UNUSED int guest_window(gc_machine *m, const char *workload, uint64_t *ns) {
    gc_progress p = {GC_BUDGET_EXHAUSTED, 0, 0, 0};
    uint64_t start, end;
    int drifted = 0;
    if (gc_reset(m) != GC_OK) return -1;
    if (!now_ns(&start)) return -1;
    for (unsigned i = 0; i < SI_GUEST_CALLS; ++i) {
        if (gc_advance(m, GC_MAX_BUDGET, &p) != GC_OK) return -1;
        if (p.retired != GC_MAX_BUDGET || p.stop != GC_BUDGET_EXHAUSTED) { drifted = 1; break; }
    }
    if (!now_ns(&end)) return -1;
    if (drifted || p.pc != SI_GUEST_END_PC) drift(workload, &p);
    *ns = end - start;
    return 0;
}
static BENCH_UNUSED int si_guest_sample(gc_machine *m, uint64_t *ns) { return guest_window(m, "si_guest", ns); }
#ifdef GC_HOMEBREW_INT_PROFILE
static BENCH_UNUSED int int_ee0_sample(gc_machine *m, uint64_t *ns) { return guest_window(m, "int_ee0", ns); }

/* The 19-field window: FIELDS * FIELD_TICKS ticks at 3 ticks per retired instruction = 51351300 instructions. */
#define IG_FIELDS 19u
#define IG_FIELD_TICKS UINT64_C(8108100)
#define IG_TICKS_PER_INSTRUCTION 3u
#define INT_GUEST_RETIRED ((uint64_t)IG_FIELDS * IG_FIELD_TICKS / IG_TICKS_PER_INSTRUCTION)
/* From the oracle run python3 -I tools/irq_reference.py --guest-counters: ext_entries 19, dec_entries 0. */
#define INT_GUEST_EXT_ENTRIES 19u
#define INT_GUEST_DEC_ENTRIES 0u
#define IG_PORTS 4u
#define IG_TAPE 28u
struct ig_tuple { uint64_t tick; uint8_t port, device; uint16_t buttons; int8_t sx, sy, cx, cy; uint8_t tl, tr; };
/* The v0.6 literal pad tape (the literals of tests/irq_guest_api.c): a set at model tick T is applied once exactly
 * T / 3 instructions have retired, between two calls. */
static const struct ig_tuple ig_tape[IG_TAPE] = {
    {9652500, 0, 1, 0x0000, 0, 0, 0, 0, 0, 0}, {9652500, 1, 1, 0x0000, 0, 0, 0, 0, 0, 0},
    {9652500, 2, 1, 0x0000, 0, 0, 0, 0, 0, 0}, {9652500, 3, 1, 0x0000, 0, 0, 0, 0, 0, 0},
    {25868700, 0, 1, 0x0100, -128, -128, 0, 0, 0, 0}, {25868700, 1, 1, 0x0200, -128, 127, 0, 0, 0, 0},
    {25868700, 2, 1, 0x0300, 127, -128, 0, 0, 0, 0}, {25868700, 3, 1, 0x0000, 127, 127, 0, 0, 0, 0},
    {42084900, 0, 1, 0x0000, -64, 64, 0, 0, 0, 128}, {42084900, 1, 1, 0x0000, 64, -64, 0, 0, 128, 0},
    {42084900, 2, 1, 0x0060, 0, 0, 0, 0, 0, 0}, {42084900, 3, 1, 0x0000, 32, -32, 0, 0, 127, 127},
    {58301100, 0, 1, 0x1F7F, 127, -128, 0, 0, 0, 0}, {58301100, 1, 1, 0x0100, -1, 1, 0, 0, 0, 0},
    {58301100, 2, 1, 0x0200, 1, -1, 0, 0, 0, 0}, {58301100, 3, 1, 0x1C00, -127, 126, 0, 0, 0, 0},
    {74517300, 0, 1, 0x0104, -96, 96, -64, 32, 16, 32}, {74517300, 1, 1, 0x0208, 96, -96, 64, -32, 48, 192},
    {74517300, 2, 1, 0x0610, 16, 48, 8, -8, 160, 64}, {74517300, 3, 1, 0x1301, -16, -48, 120, -120, 255, 255},
    {90733500, 0, 1, 0x0400, 112, 112, 0, 0, 0, 128}, {90733500, 1, 1, 0x0300, -32, 32, 0, 0, 128, 0},
    {90733500, 2, 1, 0x0001, 8, -8, 0, 0, 0, 0}, {90733500, 3, 0, 0x0000, 0, 0, 0, 0, 0, 0},
    {106949700, 0, 1, 0x0000, -128, 127, 0, 0, 0, 0}, {106949700, 1, 1, 0x0200, 127, 127, 0, 0, 0, 128},
    {113235405, 2, 1, 0x0100, -128, -128, 0, 0, 255, 127}, {123165900, 3, 1, 0x0001, 0, 0, 0, 0, 0, 0},
};
static unsigned irq_expect_ext = INT_GUEST_EXT_ENTRIES; /* self-test control: --irq-expect-wrong adds one */

static int ig_set_pad(gc_machine *m, unsigned port, const struct ig_tuple *e) {
    gc_pad_port pad;
    memset(&pad, 0, sizeof(pad));
    pad.struct_size = (uint32_t)sizeof(pad);
    pad.device = (e && e->device) ? GC_PAD_STANDARD : GC_PAD_NONE;
    if (e && e->device) {
        pad.buttons = e->buttons;
        pad.stick_x = e->sx; pad.stick_y = e->sy; pad.c_x = e->cx; pad.c_y = e->cy;
        pad.trigger_l = e->tl; pad.trigger_r = e->tr;
    }
    return gc_set_pad_port(m, port, &pad) == GC_OK ? 0 : -1;
}

/* One int_guest sample. Reset and the fixed input state (all four ports without a pad, as after creation) are
 * untimed; the timed window is the whole guest run with the tape applied. Each call is trimmed to the next tape
 * tick, so the retired count of every call is exact. */
static BENCH_UNUSED int int_guest_sample(gc_machine *m, uint64_t *ns) {
    gc_progress p = {GC_BUDGET_EXHAUSTED, 0, 0, 0};
    gc_interrupt_state state;
    uint64_t start, end, retired = 0;
    unsigned next = 0;
    int drifted = 0;
    if (gc_reset(m) != GC_OK) return -1;
    for (unsigned port = 0; port < IG_PORTS; ++port)
        if (ig_set_pad(m, port, NULL)) return -1;
    if (!now_ns(&start)) return -1;
    while (retired < INT_GUEST_RETIRED) {
        uint64_t limit = INT_GUEST_RETIRED, n = GC_MAX_BUDGET;
        while (next < IG_TAPE && ig_tape[next].tick / IG_TICKS_PER_INSTRUCTION <= retired) {
            if (ig_set_pad(m, ig_tape[next].port, &ig_tape[next])) return -1;
            ++next;
        }
        if (next < IG_TAPE && ig_tape[next].tick / IG_TICKS_PER_INSTRUCTION < limit)
            limit = ig_tape[next].tick / IG_TICKS_PER_INSTRUCTION;
        if (n > limit - retired) n = limit - retired;
        if (!n) return -1;
        if (gc_advance(m, (uint32_t)n, &p) != GC_OK) return -1;
        if (p.retired != n || p.stop != GC_BUDGET_EXHAUSTED) { drifted = 1; break; }
        retired += n;
    }
    if (!now_ns(&end)) return -1;
    if (drifted) drift("int_guest", &p);
    memset(&state, 0, sizeof(state));
    state.struct_size = (uint32_t)sizeof(state);
    if (gc_read_interrupt_state(m, &state) != GC_OK) return -1;
    /* Exact entry check: entries raised by the device lines, never by a test line. */
    if (state.taken_external != irq_expect_ext || state.taken_decrementer != INT_GUEST_DEC_ENTRIES) drift("int_guest", &p);
    *ns = end - start;
    return 0;
}
#endif

#ifdef BENCH_HAVE_ISR
/* The external line is set after the untimed reset (reset clears it) and before the timed window. */
static int int_isr_sample(gc_machine *m, uint64_t *ns) {
    gc_progress p = {GC_BUDGET_EXHAUSTED, 0, 0, 0};
    uint64_t start, end;
    uint32_t taken[16] = {0};
    int drifted = 0;
    if (gc_reset(m) != GC_OK) return -1;
    if (!gc_test_int_set_line(m, 1)) return -1;
    if (!now_ns(&start)) return -1;
    for (unsigned i = 0; i < ISR_CALLS; ++i) {
        if (gc_advance(m, GC_MAX_BUDGET, &p) != GC_OK) return -1;
        if (p.retired != GC_MAX_BUDGET || p.stop != GC_BUDGET_EXHAUSTED) { drifted = 1; break; }
    }
    if (!now_ns(&end)) return -1;
    if (drifted) drift("int_isr", &p);
    /* Slots 4 and 5 are the low and high words of the external-taken counter: the storm must have delivered
     * exactly ISR_ENTRIES times (a storm that stops re-entering, or enters once per call, fails). */
    if (!gc_test_int_snapshot(m, taken) || taken[5] != 0u || taken[4] != ISR_ENTRIES) drift("int_isr", &p);
    *ns = end - start;
    return 0;
}
#endif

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

static BENCH_UNUSED void put_be32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

#ifdef BENCH_HAVE_ISR
/* One DOL with two text sections: main at ENTRY_PC and the handler at the external vector. */
static size_t isr_dol(uint8_t *bytes) {
    static const uint32_t main_words[4] = {UINT32_C(0x3C600000), UINT32_C(0x60638000),
                                           UINT32_C(0x7C600124), UINT32_C(0x48000000)};
    static const uint32_t handler_words[4] = {UINT32_C(0x38840001), UINT32_C(0x38840001),
                                              UINT32_C(0x38840001), UINT32_C(0x4C000064)};
    memset(bytes, 0, 256 + 32);
    for (size_t i = 0; i < 4; ++i) {
        put_be32(bytes + 256 + 4 * i, main_words[i]);
        put_be32(bytes + 256 + 16 + 4 * i, handler_words[i]);
    }
    if (corrupt_handler) put_be32(bytes + 256 + 16, 0);
    if (short_handler) put_be32(bytes + 256 + 16 + 4, handler_words[3]); /* addi, rfi: entry length 2 */
    put_be32(bytes + 0x00, 256);      put_be32(bytes + 0x48, ENTRY_PC);   put_be32(bytes + 0x90, 16);
    put_be32(bytes + 0x04, 256 + 16); put_be32(bytes + 0x4c, EXT_VECTOR); put_be32(bytes + 0x94, 16);
    put_be32(bytes + 0xe0, ENTRY_PC);
    return 256 + 32;
}
#endif

int main(int argc, char **argv) {
    unsigned samples = MIN_SAMPLES;
    static uint8_t fixture[FIXTURE_CAP + 1u];
    static uint8_t si_fixture[SI_FIXTURE_CAP + 1u];
    size_t size = 0, si_size = 0;
    const char *si_path = NULL, *irq_path = NULL;
    static uint8_t irq_fixture[IRQ_FIXTURE_CAP + 1u];
    size_t irq_size = 0;
    if (argc < 2) { fputs("BENCH_ARGS usage: bench_advance <surface-fixture-path> [--samples N] [--si-fixture PATH]\n", stderr); return 2; }
    for (int i = 2; i < argc;) {
        if (strcmp(argv[i], "--corrupt-handler") == 0 || strcmp(argv[i], "--short-handler") == 0) {
#ifdef BENCH_HAVE_ISR
            if (argv[i][2] == 'c') corrupt_handler = 1; else short_handler = 1;
            i += 1;
            continue;
#else
            fputs("BENCH_ARGS handler controls need the int_isr seam binary\n", stderr); return 2;
#endif
        }
        if (strcmp(argv[i], "--irq-expect-wrong") == 0) {
#ifdef GC_HOMEBREW_INT_PROFILE
            irq_expect_ext = INT_GUEST_EXT_ENTRIES + 1u;
            i += 1;
            continue;
#else
            fputs("BENCH_ARGS --irq-expect-wrong needs the int profile\n", stderr); return 2;
#endif
        }
        if (i + 1 >= argc) { fputs("BENCH_ARGS usage: bench_advance <surface-fixture-path> [--samples N] [--si-fixture PATH]\n", stderr); return 2; }
        if (strcmp(argv[i], "--samples") == 0) {
            if (!parse_samples(argv[i + 1], &samples)) { fputs("BENCH_ARGS invalid --samples value\n", stderr); return 2; }
            if (samples < MIN_SAMPLES) { fputs("BENCH_ARGS --samples below 9 is refused\n", stderr); return 2; }
        } else if (strcmp(argv[i], "--si-fixture") == 0) {
            si_path = argv[i + 1];
        } else if (strcmp(argv[i], "--irq-fixture") == 0) {
            irq_path = argv[i + 1];
        } else {
            fputs("BENCH_ARGS usage: bench_advance <surface-fixture-path> [--samples N] [--si-fixture PATH]\n", stderr); return 2;
        }
        i += 2;
    }
#if !BENCH_USE_GETTIME
    fputs("BENCH_WARN coarse wall-clock\n", stderr);
#endif
    int failed;
    gc_machine *machine = NULL;
#ifdef BENCH_ISR_ONLY
#ifdef BENCH_HAVE_ISR
    {
        uint8_t dol[256 + 32];
        const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_DOL};
        if (gc_create_homebrew_ex(&options, dol, isr_dol(dol), &machine) != GC_OK) {
            fputs("BENCH_ERROR int_isr create\n", stderr); return 1;
        }
        failed = run_workload("int_isr", machine, samples, int_isr_sample, (uint64_t)ISR_CALLS * GC_MAX_BUDGET);
        gc_destroy(machine);
        if (failed) { fputs("BENCH_ERROR int_isr run\n", stderr); return 1; }
    }
    (void)fixture; (void)si_fixture; (void)size; (void)si_size; (void)si_path;
    (void)irq_fixture; (void)irq_size; (void)irq_path;
    return 0;
#else
    fputs("BENCH_ERROR int_isr requires the profile macro and the private seam\n", stderr); return 1;
#endif
#else
    const char *reason = read_fixture(argv[1], fixture, FIXTURE_CAP, &size);
    if (reason) { fprintf(stderr, "BENCH_ERROR fixture %s\n", reason); return 1; }
    if (!si_path) { fputs("BENCH_ARGS --si-fixture is required\n", stderr); return 2; }
    reason = read_fixture(si_path, si_fixture, SI_FIXTURE_CAP, &si_size);
    if (reason) { fprintf(stderr, "BENCH_ERROR si fixture %s\n", reason); return 1; }
#ifdef GC_HOMEBREW_INT_PROFILE
    if (!irq_path) { fputs("BENCH_ARGS --irq-fixture is required\n", stderr); return 2; }
    reason = read_fixture(irq_path, irq_fixture, IRQ_FIXTURE_CAP, &irq_size);
    if (reason) { fprintf(stderr, "BENCH_ERROR irq fixture %s\n", reason); return 1; }
#else
    (void)irq_fixture; (void)irq_size; (void)irq_path;
#endif

    if (gc_create_homebrew(GC_CONTENT_ELF, fixture, size, &machine) != GC_OK) {
        fputs("BENCH_ERROR surface create\n", stderr); return 1;
    }
    failed = run_workload("surface", machine, samples, surface_sample, SURFACE_RETIRED);
    gc_destroy(machine);
    if (failed) { fputs("BENCH_ERROR surface run\n", stderr); return 1; }

    /* lis r5,1; ori r5,r5,0x800; stw r3,0(r5); lwz r4,0(r5); b .-8 (I-form: 0x48000000 | (-8 & 0x03fffffc)). */
    static const uint32_t words[5] = {
        UINT32_C(0x3CA00001), UINT32_C(0x60A50800), UINT32_C(0x90650000),
        UINT32_C(0x80850000), UINT32_C(0x4BFFFFF8)};
    uint8_t image[20];
    for (size_t i = 0; i < 5; ++i) put_be32(image + 4 * i, words[i]);
    machine = NULL;
    if (gc_create(image, sizeof(image), &machine) != GC_OK) { fputs("BENCH_ERROR store_loop create\n", stderr); return 1; }
    failed = run_workload("store_loop", machine, samples, store_loop_sample,
                          (uint64_t)STORE_LOOP_CALLS * GC_MAX_BUDGET);
    gc_destroy(machine);
    if (failed) { fputs("BENCH_ERROR store_loop run\n", stderr); return 1; }

    {
        const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_SI, GC_CONTENT_ELF};
        machine = NULL;
        if (gc_create_homebrew_ex(&options, si_fixture, si_size, &machine) != GC_OK) {
            fputs("BENCH_ERROR si_guest create\n", stderr); return 1;
        }
        failed = run_workload("si_guest", machine, samples, si_guest_sample, (uint64_t)SI_GUEST_CALLS * GC_MAX_BUDGET);
        gc_destroy(machine);
        if (failed) { fputs("BENCH_ERROR si_guest run\n", stderr); return 1; }
    }
#ifdef GC_HOMEBREW_INT_PROFILE
    {
        const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_ELF};
        machine = NULL;
        if (gc_create_homebrew_ex(&options, si_fixture, si_size, &machine) != GC_OK) {
            fputs("BENCH_ERROR int_ee0 create\n", stderr); return 1;
        }
        failed = run_workload("int_ee0", machine, samples, int_ee0_sample, (uint64_t)SI_GUEST_CALLS * GC_MAX_BUDGET);
        gc_destroy(machine);
        if (failed) { fputs("BENCH_ERROR int_ee0 run\n", stderr); return 1; }
    }
#ifndef BENCH_NO_INT_GUEST
    {
        const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_ELF};
        machine = NULL;
        if (gc_create_homebrew_ex(&options, irq_fixture, irq_size, &machine) != GC_OK) {
            fputs("BENCH_ERROR int_guest create\n", stderr); return 1;
        }
        failed = run_workload("int_guest", machine, samples, int_guest_sample, INT_GUEST_RETIRED);
        gc_destroy(machine);
        if (failed) { fputs("BENCH_ERROR int_guest run\n", stderr); return 1; }
    }
#endif
#endif
    return 0;
#endif
}
