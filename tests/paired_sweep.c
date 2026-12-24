/* Profile 9 decode sweep and deterministic bounded split-replay campaign.
 * Link against the allocation-test library. Run with --wrong-verdict,
 * --wrong-mask or --wrong-leak to exercise the corresponding negative control. */
#include "gamecubicle/gamecubicle.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "test_fpu.h"

#define ENTRY UINT32_C(0x80010000)
#define DATA UINT32_C(0x80100000)
#define PSE UINT32_C(0x20000000)
#define FP UINT32_C(0x00002000)
#define WORDS 4096u
#define WINDOW 64u
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "paired_sweep:%d index=%u %s\n", __LINE__, index_now, #x); exit(1); } } while (0)

static unsigned index_now;
static uint32_t corpus[WORDS];
static uint8_t dol[256 + 4 * (WORDS + 2) + WINDOW];
static int wrong_verdict, wrong_mask, wrong_leak;

static void put32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16);
    p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

static size_t image(const uint32_t *words, size_t count) {
    size_t data_offset = 256 + 4 * (count + 2);
    CHECK(count && count <= WORDS);
    memset(dol, 0, sizeof(dol));
    put32(dol, 256); put32(dol + 0x48, ENTRY); put32(dol + 0x90, (uint32_t)(4 * (count + 2)));
    put32(dol + 0x1c, (uint32_t)data_offset); put32(dol + 0x64, DATA); put32(dol + 0xac, WINDOW);
    put32(dol + 0xe0, ENTRY);
    put32(dol + 256, UINT32_C(0x3c608010)); /* lis r3,0x8010 */
    put32(dol + 260, UINT32_C(0x38800000)); /* li r4,0 */
    for (size_t i = 0; i < count; ++i) put32(dol + 264 + 4 * i, words[i]);
    put32(dol + data_offset, UINT32_C(0x3f800000));
    put32(dol + data_offset + 4, UINT32_C(0x40000000));
    return data_offset + WINDOW;
}

static gc_machine *make_machine(const uint32_t *words, size_t n) {
    gc_machine *m = NULL;
    gc_create_options opts = {sizeof(opts), 0, GC_PROFILE_HOMEBREW_PAIRED, GC_CONTENT_DOL};
    size_t size = image(words, n);
    CHECK(gc_create_homebrew_ex(&opts, dol, size, &m) == GC_OK);
    return m;
}

static void reload(gc_machine *m, const uint32_t *words, size_t n) {
    size_t size = image(words, n);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, dol, size) == GC_OK);
}

static gc_paired_registers paired(gc_machine *m) {
    gc_paired_registers p;
    memset(&p, 0, sizeof(p)); p.struct_size = sizeof(p);
    CHECK(gc_read_paired_registers(m, &p) == GC_OK);
    return p;
}

static void setup(gc_machine *m) {
    gc_progress progress;
    CHECK(gc_advance(m, 2, &progress) == GC_OK && progress.retired == 2 && progress.stop == GC_BUDGET_EXHAUSTED);
    gc_paired_registers p = paired(m);
    p.hid2 = PSE; p.fpscr = 0; p.valid = UINT32_MAX;
    memset(p.gqr, 0, sizeof(p.gqr));
    for (unsigned i = 0; i < 32; ++i) { p.ps0[i] = 0; p.ps1[i] = 0; }
    CHECK(gc_test_paired_set(m, &p, FP) == 1);
}

struct snapshot {
    gc_paired_registers pair;
    gc_registers regs;
    gc_control_registers control;
    gc_count_registers count;
    gc_fixed_point_registers fixed;
    gc_interrupt_state interrupt;
    gc_guest_time time;
    uint8_t memory[WINDOW], first_ram[64], final_ram[64];
};

static struct snapshot snapshot(gc_machine *m) {
    struct snapshot s;
    memset(&s, 0, sizeof(s));
    s.pair = paired(m); s.interrupt.struct_size = sizeof(s.interrupt); s.time.struct_size = sizeof(s.time);
    CHECK(gc_read_registers(m, &s.regs) == GC_OK);
    CHECK(gc_read_control_registers(m, &s.control) == GC_OK);
    CHECK(gc_read_count_registers(m, &s.count) == GC_OK);
    CHECK(gc_read_fixed_point_registers(m, &s.fixed) == GC_OK);
    CHECK(gc_read_interrupt_state(m, &s.interrupt) == GC_OK);
    CHECK(gc_read_guest_time(m, &s.time) == GC_OK);
    CHECK(gc_read_memory(m, DATA, s.memory, sizeof(s.memory)) == GC_OK);
    CHECK(gc_read_memory(m, GC_HOMEBREW_RAM_BASE, s.first_ram, sizeof(s.first_ram)) == GC_OK);
    CHECK(gc_read_memory(m, GC_HOMEBREW_RAM_BASE + GC_HOMEBREW_RAM_SIZE - sizeof(s.final_ram),
                         s.final_ram, sizeof(s.final_ram)) == GC_OK);
    return s;
}

static int paired_admitted(uint32_t word) {
    return (word & UINT32_C(0xfc00007f)) == UINT32_C(0x1000000c) ||
           (word & UINT32_C(0xfc00007f)) == UINT32_C(0x1000000e) ||
           (word & UINT32_C(0xfc0007ff)) == UINT32_C(0x1000002a);
}

static int sweep_one(gc_machine *m, uint32_t word, int expected) {
    reload(m, &word, 1); setup(m);
    struct snapshot before = snapshot(m), after;
    gc_progress progress;
    CHECK(gc_advance(m, 1, &progress) == GC_OK);
    after = snapshot(m);
    CHECK(progress.stop == GC_BUDGET_EXHAUSTED || progress.stop == GC_UNSUPPORTED);
    int observed = progress.stop == GC_BUDGET_EXHAUSTED;
    if (observed != expected) return 1;
    if (!observed) {
        if (wrong_leak) after.pair.ps1[0] ^= 1;
        if (memcmp(&before, &after, sizeof(before)) || progress.retired || progress.instruction != word)
            return 2;
    } else {
        CHECK(progress.retired == 1 && after.regs.pc == before.regs.pc + 4);
        CHECK(after.time.ticks == before.time.ticks + before.time.ticks_per_retired);
    }
    return 0;
}

static uint32_t spr_word(int write, unsigned spr) {
    return (write ? UINT32_C(0x7ca003a6) : UINT32_C(0x7ca002a6)) |
           ((spr & 31u) << 16) | ((spr >> 5) << 11);
}

static int sweep(void) {
    uint32_t initial = UINT32_C(0x1023200c);
    gc_machine *m = make_machine(&initial, 1);
    unsigned accepted = 0, refused = 0, mismatch = 0;
    for (unsigned low = 0; low < 2048; ++low) {
        index_now = low;
        uint32_t word = UINT32_C(0x10232000) | low;
        int expected = paired_admitted(word);
        if (wrong_verdict && low == 12) expected = !expected;
        if (wrong_mask && low == 12) expected = 0;
        int result = sweep_one(m, word, expected);
        if (result) { ++mismatch; if (wrong_leak && result == 2) break; }
        if (expected) ++accepted; else ++refused;
    }
    if (wrong_verdict || wrong_mask || wrong_leak) {
        gc_destroy(m);
        if (mismatch == 1) { fprintf(stderr, "EXPECTED_PAIRED_SWEEP_CONTROL\n"); return 42; }
        return 1;
    }
    CHECK(mismatch == 0 && accepted == 33 && refused == 2015);
    static const unsigned neighbors[] = {910, 911, 921, 922, 923, 1011};
    unsigned spr_checks = 0;
    for (int write = 0; write < 2; ++write) {
        for (unsigned spr = 912; spr <= 920; ++spr) {
            uint32_t word = spr_word(write, spr);
            CHECK(sweep_one(m, word, 1) == 0);
            CHECK(sweep_one(m, word | 1u, 0) == 0); spr_checks += 2;
        }
        for (size_t i = 0; i < sizeof(neighbors)/sizeof(neighbors[0]); ++i) {
            CHECK(sweep_one(m, spr_word(write, neighbors[i]), 0) == 0); ++spr_checks;
        }
    }
    gc_destroy(m);

    printf("{\"ndebug\":%s,\"cases\":[{\"name\":\"paired_primary_sweep\",\"checks\":2048,\"status\":\"passed\"},"
           "{\"name\":\"paired_spr_neighbors\",\"checks\":%u,\"status\":\"passed\"}]}\n",
#ifdef NDEBUG
           "true",
#else
           "false",
#endif
           spr_checks);
    return 0;
}

static uint32_t random32(uint32_t *seed) {
    *seed ^= *seed << 13; *seed ^= *seed >> 17; *seed ^= *seed << 5; return *seed;
}

static void make_corpus(void) {
    uint32_t seed = UINT32_C(0x91c0ffee);
    for (unsigned i = 0; i < WORDS; ++i) {
        uint32_t random = random32(&seed);
        switch (random & 7u) {
        case 0: case 1: case 2:
            corpus[i] = UINT32_C(0x1023200c) | ((random >> 3) & 15u) << 7; break;
        case 3: case 4:
            corpus[i] = UINT32_C(0x1023200e) | ((random >> 3) & 15u) << 7; break;
        case 5: case 6:
            corpus[i] = UINT32_C(0x1021102a); break; /* ps_add f1,f1,f2 */
        default:
            corpus[i] = UINT32_C(0x1023204c); break; /* refused update form */
        }
    }
    corpus[0] = UINT32_C(0x1023200c);
    corpus[1] = UINT32_C(0x1021102a);
    corpus[2] = UINT32_C(0x1023200e);
    corpus[3] = UINT32_C(0x1023204c);
}

static void fuzz(void) {
    make_corpus();
    gc_machine *whole = make_machine(corpus, 1), *split = make_machine(corpus, 1);
    unsigned first = 0, segments = 0, accepted = 0, refused = 0;
    while (first < WORDS) {
        unsigned n = 0;
        do { ++n; } while (first + n < WORDS && paired_admitted(corpus[first + n - 1]) && n < 128);
        index_now = first;
        reload(whole, corpus + first, n); setup(whole);
        reload(split, corpus + first, n); setup(split);
        gc_progress full, part;
        CHECK(gc_advance(whole, n, &full) == GC_OK);
        unsigned retired = 0;
        struct snapshot before_last;
        for (unsigned j = 0; j < n; ++j) {
            if (j + 1 == n) before_last = snapshot(split);
            CHECK(gc_advance(split, 1, &part) == GC_OK);
            retired += part.retired;
            if (part.stop != GC_BUDGET_EXHAUSTED) { CHECK(j + 1 == n); break; }
        }
        int last_accept = paired_admitted(corpus[first + n - 1]);
        CHECK(full.stop == (last_accept ? GC_BUDGET_EXHAUSTED : GC_UNSUPPORTED));
        CHECK(full.retired == retired && full.retired == n - (last_accept ? 0u : 1u));
        CHECK(full.pc == part.pc && full.stop == part.stop);
        if (!last_accept) {
            CHECK(full.instruction == corpus[first + n - 1] && part.instruction == full.instruction);
            ++refused;
        }
        struct snapshot a = snapshot(whole), b = snapshot(split);
        CHECK(!memcmp(&a, &b, sizeof(a)));
        if (!last_accept) CHECK(!memcmp(&before_last, &b, sizeof(b)));
        if (first == 0) {
            CHECK(b.pair.ps0[1] == UINT64_C(0x3ff0000000000000));
            CHECK(b.pair.ps1[1] == UINT64_C(0x4000000000000000));
            static const uint8_t known[8] = {0x3f, 0x80, 0, 0, 0x40, 0, 0, 0};
            CHECK(!memcmp(b.memory, known, sizeof(known)));
        }
        accepted += retired; ++segments; first += n;
    }
    CHECK(first == WORDS && accepted > 0 && refused > 0);
    gc_destroy(whole); gc_destroy(split);

    printf("{\"ndebug\":%s,\"cases\":[{\"name\":\"paired_fuzz_cases\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"paired_fuzz_partitions\",\"checks\":%u,\"status\":\"passed\"}]}\n",
#ifdef NDEBUG
           "true",
#else
           "false",
#endif
           WORDS, segments);
}

int main(int argc, char **argv) {
    CHECK(argc <= 2);
    if (argc == 2 && strcmp(argv[1], "--fuzz")) {
        wrong_verdict = !strcmp(argv[1], "--wrong-verdict");
        wrong_mask = !strcmp(argv[1], "--wrong-mask");
        wrong_leak = !strcmp(argv[1], "--wrong-leak");
        CHECK(wrong_verdict || wrong_mask || wrong_leak);
    }
    if (argc == 2 && !strcmp(argv[1], "--fuzz")) {
        fuzz();
        return 0;
    }
    return sweep();
}
