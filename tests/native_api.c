#include "gamecubicle/gamecubicle.h"
#include "original_sum.h"
#include <stdio.h>
#include <string.h>

static unsigned checks;
static const char *active;
#define CHECK(expr) do { ++checks; if (!(expr)) { \
    fprintf(stderr, "%s:%d: %s: CHECK(%s) failed\n", __FILE__, __LINE__, active, #expr); \
    return 1; } } while (0)

static int original_sum(void) {
    gc_machine *m = NULL;
    gc_progress p;
    gc_registers r;
    uint8_t mailbox[8];
    static const uint8_t expected[8] = {0,0,0,15,0,0,0,15};
    CHECK(gc_create(original_sum_bytes, sizeof(original_sum_bytes), &m) == GC_OK);
    CHECK(gc_advance(m, GC_MAX_BUDGET, &p) == GC_OK);
    CHECK(p.stop == GC_COMPLETE);
    CHECK(p.retired == 28 && p.pc == UINT32_C(0x10034));
    CHECK(gc_read_registers(m, &r) == GC_OK);
    CHECK(r.gpr[3] == 0 && r.gpr[4] == 15 && r.gpr[6] == 15 && r.gpr[7] == 0);
    CHECK(r.cr == UINT32_C(0x20000000));
    CHECK(gc_read_memory(m, UINT32_C(0x10800), mailbox, sizeof(mailbox)) == GC_OK);
    CHECK(memcmp(mailbox, expected, sizeof(expected)) == 0);
    gc_destroy(m);
    return 0;
}
static int unsupported_first(void) {
    gc_machine *m = NULL;
    gc_progress p;
    static const uint8_t invalid[4] = {0,0,0,0};
    gc_machine *unchanged = NULL;
    CHECK(gc_create(NULL, 4, &unchanged) == GC_INVALID_ARGUMENT && unchanged == NULL);
    CHECK(gc_create(invalid, 0, &unchanged) == GC_INVALID_ARGUMENT && unchanged == NULL);
    CHECK(gc_create(invalid, 3, &unchanged) == GC_INVALID_ARGUMENT && unchanged == NULL);
    CHECK(gc_create(invalid, GC_RAM_SIZE + 4u, &unchanged) == GC_INVALID_ARGUMENT && unchanged == NULL);
    CHECK(gc_create(invalid, 4, NULL) == GC_INVALID_ARGUMENT);
    CHECK(gc_create(invalid, sizeof(invalid), &m) == GC_OK);
    CHECK(gc_advance(m, 1, &p) == GC_OK);
    CHECK(p.stop == GC_UNSUPPORTED && p.pc == GC_RAM_BASE && p.retired == 0);
    gc_destroy(m);
    return 0;
}
static gc_status from_words(const uint32_t *words, size_t count, gc_machine **out) {
    uint8_t bytes[256];
    if (!count || count > sizeof(bytes)/4) return GC_INVALID_ARGUMENT;
    for (size_t i = 0; i < count; ++i) {
        bytes[4*i] = (uint8_t)(words[i] >> 24);
        bytes[4*i+1] = (uint8_t)(words[i] >> 16);
        bytes[4*i+2] = (uint8_t)(words[i] >> 8);
        bytes[4*i+3] = (uint8_t)words[i];
    }
    return gc_create(bytes, 4*count, out);
}
struct snapshot { gc_registers r; uint8_t ram[GC_RAM_SIZE]; };
static int snapshot(const gc_machine *m, struct snapshot *s) {
    return gc_read_registers(m, &s->r) == GC_OK &&
           gc_read_memory(m, GC_RAM_BASE, s->ram, sizeof(s->ram)) == GC_OK;
}
static int equal_state(const struct snapshot *a, const struct snapshot *b) {
    return memcmp(a->r.gpr, b->r.gpr, sizeof(a->r.gpr)) == 0 &&
           a->r.pc == b->r.pc && a->r.cr == b->r.cr &&
           memcmp(a->ram, b->ram, sizeof(a->ram)) == 0;
}
static int lifecycle_copy_reset(void) {
    uint8_t source[sizeof(original_sum_bytes)];
    memcpy(source, original_sum_bytes, sizeof(source));
    gc_machine *m = NULL;
    gc_progress p;
    struct snapshot initial, current;
    CHECK(gc_create(source, sizeof(source), &m) == GC_OK);
    memset(source, 0, sizeof(source));
    CHECK(snapshot(m, &initial));
    CHECK(gc_advance(m, 28, &p) == GC_OK && p.stop == GC_COMPLETE);
    CHECK(gc_reset(m) == GC_OK && snapshot(m, &current) && equal_state(&initial, &current));
    CHECK(gc_reset(m) == GC_OK && snapshot(m, &current) && equal_state(&initial, &current));
    gc_destroy(m);
    /* Store into code, then reset must recover the separately owned image. */
    const uint32_t modify[] = {0x3CA00001, 0x38600000, 0x90650000, 0x48000028};
    CHECK(from_words(modify, 4, &m) == GC_OK && snapshot(m, &initial));
    CHECK(gc_advance(m, 4, &p) == GC_OK && p.stop == GC_COMPLETE);
    CHECK(snapshot(m, &current) && current.ram[0] == 0 && current.ram[1] == 0);
    CHECK(gc_reset(m) == GC_OK && snapshot(m, &current) && equal_state(&initial, &current));
    gc_destroy(m);
    const uint32_t invalid[] = {0};
    CHECK(from_words(invalid, 1, &m) == GC_OK && snapshot(m, &initial));
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.stop == GC_UNSUPPORTED);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.stop == GC_UNSUPPORTED && p.retired == 0);
    CHECK(gc_reset(m) == GC_OK && snapshot(m, &current) && equal_state(&initial, &current));
    gc_destroy(m); gc_destroy(NULL);
    CHECK(gc_reset(NULL) == GC_INVALID_ARGUMENT);
    return 0;
}
static int budget_edges(void) {
    gc_machine *m = NULL; gc_progress p;
    struct snapshot before, after;
    CHECK(gc_create(original_sum_bytes, sizeof(original_sum_bytes), &m) == GC_OK && snapshot(m, &before));
    CHECK(gc_advance(m, 0, &p) == GC_OK && p.stop == GC_BUDGET_EXHAUSTED && p.retired == 0);
    CHECK(snapshot(m, &after) && equal_state(&before, &after));
    p = (gc_progress){GC_MEMORY_FAULT, 123, 456, 789};
    CHECK(gc_advance(m, 4097, &p) == GC_INVALID_ARGUMENT);
    CHECK(p.stop == GC_MEMORY_FAULT && p.retired == 123 && p.pc == 456 && p.instruction == 789);
    CHECK(snapshot(m, &after) && equal_state(&before, &after));
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 1 && p.pc == GC_RAM_BASE+4 && p.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_advance(m, 27, &p) == GC_OK && p.retired == 27 && p.stop == GC_COMPLETE);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 0 && p.stop == GC_COMPLETE);
    CHECK(gc_advance(m, 0, &p) == GC_OK && p.retired == 0 && p.stop == GC_BUDGET_EXHAUSTED && p.pc == GC_COMPLETION_PC);
    gc_destroy(m);
    const uint32_t loop[] = {0x48000000};
    CHECK(from_words(loop, 1, &m) == GC_OK);
    CHECK(gc_advance(m, 4096, &p) == GC_OK && p.retired == 4096 && p.stop == GC_BUDGET_EXHAUSTED && p.pc == GC_RAM_BASE);
    gc_destroy(m); return 0;
}
static int split_repeatability(void) {
    gc_machine *m = NULL; gc_progress p;
    struct snapshot expected, actual;
    CHECK(gc_create(original_sum_bytes, sizeof(original_sum_bytes), &m) == GC_OK);
    CHECK(gc_advance(m, 28, &p) == GC_OK && p.stop == GC_COMPLETE && snapshot(m, &expected));
    const unsigned budgets[] = {1, 2, 7, 3, 5, 10};
    for (unsigned mode = 0; mode < 3; ++mode) {
        CHECK(gc_reset(m) == GC_OK);
        unsigned total = 0, turns = 0;
        do {
            CHECK(turns < 100);
            CHECK(gc_advance(m, mode ? budgets[turns % 6] : 1, &p) == GC_OK);
            CHECK(p.retired > 0 && (p.stop == GC_COMPLETE || p.stop == GC_BUDGET_EXHAUSTED));
            total += p.retired; ++turns;
        } while (p.stop != GC_COMPLETE);
        CHECK(total == 28 && snapshot(m, &actual) && equal_state(&expected, &actual));
    }
    gc_destroy(m); return 0;
}
static int inspection_edges(void) {
    gc_machine *m = NULL; gc_progress p;
    struct snapshot before, after;
    uint8_t byte = 91;
    CHECK(gc_create(original_sum_bytes, sizeof(original_sum_bytes), &m) == GC_OK && snapshot(m, &before));
    CHECK(gc_read_memory(m, GC_RAM_BASE+GC_RAM_SIZE, NULL, 0) == GC_OK);
    CHECK(gc_read_memory(m, GC_RAM_BASE+GC_RAM_SIZE-1, &byte, 1) == GC_OK && byte == 0);
    byte = 91;
    CHECK(gc_read_memory(m, GC_RAM_BASE-1, &byte, 1) == GC_INVALID_ARGUMENT && byte == 91);
    CHECK(gc_read_memory(m, GC_RAM_BASE+GC_RAM_SIZE, &byte, 1) == GC_INVALID_ARGUMENT && byte == 91);
    CHECK(gc_read_memory(m, GC_RAM_BASE, &byte, SIZE_MAX) == GC_INVALID_ARGUMENT && byte == 91);
    CHECK(gc_read_memory(m, GC_RAM_BASE, NULL, 1) == GC_INVALID_ARGUMENT);
    CHECK(gc_read_memory(m, UINT32_MAX, NULL, 0) == GC_INVALID_ARGUMENT);
    CHECK(gc_read_registers(m, NULL) == GC_INVALID_ARGUMENT);
    CHECK(snapshot(m, &after) && equal_state(&before, &after));
    CHECK(gc_advance(m, 28, &p) == GC_OK && p.stop == GC_COMPLETE);
    CHECK(snapshot(m, &after) && after.r.gpr[4] == 15);
    gc_destroy(m); return 0;
}
static int arithmetic_branch_edges(void) {
    gc_machine *m = NULL; gc_progress p; gc_registers r;
    const uint32_t arithmetic[] = {0x38000007, 0x3860FFFF, 0x38830001,
        0x3CA08000, 0x60A5FFFF, 0x7CC31A14, 0x4800001C};
    CHECK(from_words(arithmetic, 7, &m) == GC_OK);
    CHECK(gc_advance(m, 20, &p) == GC_OK && p.stop == GC_COMPLETE && p.retired == 7);
    CHECK(gc_read_registers(m, &r) == GC_OK);
    CHECK(r.gpr[0] == 7 && r.gpr[3] == UINT32_MAX && r.gpr[4] == 0);
    CHECK(r.gpr[5] == UINT32_C(0x8000ffff) && r.gpr[6] == UINT32_C(0xfffffffe));
    gc_destroy(m);
    const uint32_t values[] = {0x80000000, 0x7FFFFFFF, 0};
    const uint32_t crs[] = {0x80000000, 0x40000000, 0x20000000};
    for (unsigned v = 0; v < 3; ++v) for (unsigned bit = 0; bit < 3; ++bit)
        for (unsigned truth = 0; truth < 2; ++truth) {
            uint32_t program[] = {0x3C600000 | (values[v] >> 16),
                0x60630000 | (values[v] & 0xffff), 0x2C030000,
                0x40000008 | ((truth ? 12u : 4u) << 21) | (bit << 16),
                0x38E00063, 0x48000020};
            unsigned taken = (((crs[v] >> (31-bit)) & 1u) == truth);
            CHECK(from_words(program, 6, &m) == GC_OK);
            CHECK(gc_advance(m, 20, &p) == GC_OK && p.stop == GC_COMPLETE && p.retired == (taken ? 5u : 6u));
            CHECK(gc_read_registers(m, &r) == GC_OK && r.cr == crs[v] && r.gpr[7] == (taken ? 0u : 99u));
            gc_destroy(m);
        }
    const uint32_t forbidden[] = {0x7C841A15, 0x7C841E14, 0x2C830000,
        0x2C230000, 0x2C430000, 0x48000002, 0x48000001, 0x40000000, 0x40820001};
    for (size_t i = 0; i < sizeof(forbidden)/sizeof(forbidden[0]); ++i) {
        CHECK(from_words(&forbidden[i], 1, &m) == GC_OK);
        CHECK(gc_advance(m, 1, &p) == GC_OK && p.stop == GC_UNSUPPORTED && p.retired == 0 && p.pc == GC_RAM_BASE && p.instruction == forbidden[i]);
        gc_destroy(m);
    }
    return 0;
}
static int memory_fault_edges(void) {
    gc_machine *m = NULL; gc_progress p; gc_registers r; uint8_t memory[4];
    const uint32_t last_word[] = {0x3CA00001, 0x60A50FFC, 0x38601234,
        0x90650000, 0x80850000, 0x48000020};
    CHECK(from_words(last_word, 6, &m) == GC_OK);
    CHECK(gc_advance(m, 20, &p) == GC_OK && p.stop == GC_COMPLETE && p.retired == 6);
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[4] == 0x1234);
    CHECK(gc_read_memory(m, 0x10FFC, memory, 4) == GC_OK && memory[0] == 0 && memory[1] == 0 && memory[2] == 0x12 && memory[3] == 0x34);
    gc_destroy(m);
    const uint32_t bad_access[] = {0x80850001, 0x90650001, 0x80850800, 0x90650800, 0x80800000};
    for (size_t i = 0; i < sizeof(bad_access)/sizeof(bad_access[0]); ++i) {
        uint32_t program[] = {0x3CA00001, 0x60A50800, 0x38601234, 0x90650000, bad_access[i]};
        CHECK(from_words(program, 5, &m) == GC_OK);
        CHECK(gc_advance(m, 20, &p) == GC_OK && p.stop == GC_MEMORY_FAULT && p.retired == 4 && p.pc == GC_RAM_BASE+16 && p.instruction == bad_access[i]);
        CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[4] == 0);
        CHECK(gc_read_memory(m, 0x10800, memory, 4) == GC_OK && memory[2] == 0x12 && memory[3] == 0x34);
        CHECK(gc_advance(m, 1, &p) == GC_OK && p.stop == GC_MEMORY_FAULT && p.retired == 0);
        gc_destroy(m);
    }
    const uint32_t wrap[] = {0x3CA0FFFF, 0x60A5FFF0, 0x80850020};
    CHECK(from_words(wrap, 3, &m) == GC_OK);
    CHECK(gc_advance(m, 20, &p) == GC_OK && p.stop == GC_MEMORY_FAULT && p.retired == 2);
    gc_destroy(m);
    const uint32_t fetch[] = {0x48002000};
    CHECK(from_words(fetch, 1, &m) == GC_OK);
    CHECK(gc_advance(m, 2, &p) == GC_OK && p.stop == GC_FETCH_FAULT && p.retired == 1 && p.pc == 0x12000);
    gc_destroy(m); return 0;
}
static int load_transaction(void) {
    gc_machine *m = NULL; gc_progress p; struct snapshot before, after;
    uint8_t replacement[GC_RAM_SIZE];
    memset(replacement, 0xA5, sizeof(replacement));
    memcpy(replacement, original_sum_bytes, sizeof(original_sum_bytes));
    CHECK(gc_create(original_sum_bytes, sizeof(original_sum_bytes), &m) == GC_OK);
    CHECK(gc_load(m, replacement, sizeof(replacement)) == GC_OK);
    memset(replacement, 0, sizeof(replacement));
    CHECK(gc_advance(m, 28, &p) == GC_OK && p.stop == GC_COMPLETE);
    CHECK(snapshot(m, &after) && after.ram[GC_RAM_SIZE-1] == 0xA5 && after.r.gpr[4] == 15);
    uint8_t short_image[4] = {0x48,0,0,0};
    CHECK(gc_load(m, short_image, 4) == GC_OK && snapshot(m, &before));
    CHECK(before.ram[GC_RAM_SIZE-1] == 0 && before.r.gpr[4] == 0);
    const size_t sizes[] = {0,1,3,4095,4097,SIZE_MAX};
    for (unsigned state = 0; state < 3; ++state) {
        uint8_t fault[4] = {0xFC,0,0,0};
        const uint8_t *source = state == 2 ? fault : original_sum_bytes;
        size_t length = state == 2 ? 4 : sizeof(original_sum_bytes);
        for (size_t i = 0; i <= sizeof(sizes)/sizeof(sizes[0]); ++i) {
            CHECK(gc_load(m, source, length) == GC_OK);
            CHECK(gc_advance(m, state == 0 ? 4 : 28, &p) == GC_OK);
            gc_stop stop = p.stop;
            CHECK(snapshot(m, &before));
            CHECK(gc_load(m, i == 6 ? NULL : replacement, i == 6 ? 4 : sizes[i]) == GC_INVALID_ARGUMENT);
            CHECK(snapshot(m, &after) && equal_state(&before, &after));
            if (state) {
                CHECK(gc_advance(m, 1, &p) == GC_OK && p.stop == stop && p.retired == 0);
                CHECK(p.instruction == (state == 2 ? UINT32_C(0xfc000000) : 0));
            } else {
                CHECK(gc_advance(m, 24, &p) == GC_OK && p.stop == GC_COMPLETE && p.retired == 24);
            }
            CHECK(gc_reset(m) == GC_OK && snapshot(m, &after));
            CHECK(after.r.pc == GC_RAM_BASE && memcmp(after.ram, source, length) == 0);
            CHECK(gc_advance(m, 28, &p) == GC_OK && p.stop == (state == 2 ? GC_UNSUPPORTED : GC_COMPLETE));
        }
    }
    CHECK(gc_load(NULL, short_image, 4) == GC_INVALID_ARGUMENT);
    gc_destroy(m); return 0;
}
static int capability_refusal(void) {
    gc_machine *m = NULL; uint32_t caps = 123;
    struct snapshot before, after;
    CHECK(gc_create(original_sum_bytes, sizeof(original_sum_bytes), &m) == GC_OK && snapshot(m, &before));
    CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == 7);
    CHECK(gc_require_capabilities(m, 0) == GC_OK && gc_require_capabilities(m, caps) == GC_OK);
    const uint32_t unavailable[] = {GC_CAP_BOOT, GC_CAP_INPUT, GC_CAP_VIDEO, GC_CAP_AUDIO,
        GC_CAP_MEDIA, GC_CAP_SNAPSHOT, UINT32_C(0x80000000), UINT32_MAX};
    for (size_t i = 0; i < sizeof(unavailable)/sizeof(unavailable[0]); ++i) {
        CHECK(gc_require_capabilities(m, unavailable[i] | caps) == GC_UNSUPPORTED_CAPABILITY);
        CHECK(snapshot(m, &after) && equal_state(&before, &after));
    }
    caps = 123;
    CHECK(gc_query_capabilities(NULL, &caps) == GC_INVALID_ARGUMENT && caps == 123);
    CHECK(gc_query_capabilities(m, NULL) == GC_INVALID_ARGUMENT);
    CHECK(gc_require_capabilities(NULL, 0) == GC_INVALID_ARGUMENT);
    CHECK(snapshot(m, &after) && equal_state(&before, &after));
    gc_destroy(m); return 0;
}
static int machine_isolation(void) {
    gc_machine *a = NULL, *b = NULL; gc_progress p;
    struct snapshot a_before, b_before, after;
    const uint32_t loop[] = {0x48000000};
    CHECK(gc_create(original_sum_bytes, sizeof(original_sum_bytes), &a) == GC_OK);
    CHECK(from_words(loop, 1, &b) == GC_OK && snapshot(b, &b_before));
    CHECK(gc_advance(a, 10, &p) == GC_OK && snapshot(a, &a_before));
    CHECK(snapshot(b, &after) && equal_state(&b_before, &after));
    CHECK(gc_advance(b, 4096, &p) == GC_OK && p.retired == 4096);
    CHECK(snapshot(a, &after) && equal_state(&a_before, &after));
    CHECK(gc_load(b, original_sum_bytes, sizeof(original_sum_bytes)) == GC_OK);
    CHECK(gc_reset(b) == GC_OK && gc_require_capabilities(b, GC_CAP_BOOT) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(snapshot(a, &after) && equal_state(&a_before, &after));
    CHECK(gc_advance(a, 18, &p) == GC_OK && p.stop == GC_COMPLETE && snapshot(a, &a_before));
    CHECK(gc_advance(b, 28, &p) == GC_OK && p.stop == GC_COMPLETE && snapshot(b, &after));
    CHECK(equal_state(&a_before, &after));
    CHECK(gc_reset(a) == GC_OK);
    CHECK(snapshot(b, &b_before) && equal_state(&after, &b_before));
    gc_destroy(a);
    CHECK(gc_reset(b) == GC_OK && gc_advance(b, 28, &p) == GC_OK && p.stop == GC_COMPLETE);
    gc_destroy(b); return 0;
}
static uint32_t next_input(uint32_t *seed) {
    uint32_t x = *seed;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    *seed = x; return x;
}
static int bounded_generated_inputs(void) {
    uint32_t seed = UINT32_C(0xc0b1c1e3);
    uint8_t bytes[GC_RAM_SIZE], expected[GC_RAM_SIZE] = {0}, output[128];
    struct snapshot before, after;
    gc_machine *m = NULL; gc_progress p;
    memcpy(expected, original_sum_bytes, sizeof(original_sum_bytes));
    CHECK(gc_create(original_sum_bytes, sizeof(original_sum_bytes), &m) == GC_OK);
    const size_t lengths[] = {0,1,3,4,4095,4096,4097,SIZE_MAX};
    for (unsigned i = 0; i < 256; ++i) {
        for (size_t j = 0; j < sizeof(bytes); ++j) bytes[j] = (uint8_t)next_input(&seed);
        size_t size = lengths[i % 8];
        const uint8_t *source = i % 11 ? bytes : NULL;
        int valid = source && (size == 4 || size == 4096);
        CHECK(snapshot(m, &before));
        gc_status status = gc_load(m, source, size);
        CHECK(status == (valid ? GC_OK : GC_INVALID_ARGUMENT));
        if (valid) {
            memset(expected, 0, sizeof(expected)); memcpy(expected, source, size);
            CHECK(gc_advance(m, 32, &p) == GC_OK && p.retired <= 32 && (p.pc & 3u) == 0);
            CHECK((unsigned)p.stop <= GC_MEMORY_FAULT);
        } else {
            CHECK(snapshot(m, &after) && equal_state(&before, &after));
        }
        CHECK(gc_reset(m) == GC_OK && snapshot(m, &after));
        CHECK(after.r.pc == GC_RAM_BASE && after.r.cr == 0 && memcmp(expected, after.ram, sizeof(expected)) == 0);
        for (unsigned j = 0; j < 32; ++j) CHECK(after.r.gpr[j] == 0);
        uint32_t address = GC_RAM_BASE - 1024u + next_input(&seed) % 8192u;
        size_t count = next_input(&seed) % 129u;
        int inside = address >= GC_RAM_BASE && (uint64_t)address + count <= (uint64_t)GC_RAM_BASE + GC_RAM_SIZE;
        memset(output, 0x5A, sizeof(output));
        status = gc_read_memory(m, address, output, count);
        CHECK(status == (inside ? GC_OK : GC_INVALID_ARGUMENT));
        if (inside) CHECK(memcmp(output, expected + (address - GC_RAM_BASE), count) == 0);
        else for (size_t j = 0; j < sizeof(output); ++j) CHECK(output[j] == 0x5A);
    }
    gc_destroy(m); return 0;
}
static int wrong_result(void) {
    gc_machine *m = NULL; gc_progress p; gc_registers r;
    active = "wrong_result";
    CHECK(gc_create(original_sum_bytes, sizeof(original_sum_bytes), &m) == GC_OK);
    CHECK(gc_advance(m, GC_MAX_BUDGET, &p) == GC_OK && p.stop == GC_COMPLETE);
    CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[4] == 15);
    ++checks;
    if (r.gpr[4] != 16) {
        fputs("EXPECTED_WRONG_RESULT observed=15 expected=16\n", stderr);
        gc_destroy(m); return 42;
    }
    gc_destroy(m); return 0;
}
int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"original_sum", original_sum}, {"unsupported_first", unsupported_first},
        {"lifecycle_copy_reset", lifecycle_copy_reset}, {"budget_edges", budget_edges},
        {"split_repeatability", split_repeatability}, {"inspection_edges", inspection_edges},
        {"arithmetic_branch_edges", arithmetic_branch_edges}, {"memory_fault_edges", memory_fault_edges},
        {"load_transaction", load_transaction}, {"capability_refusal", capability_refusal},
        {"machine_isolation", machine_isolation}, {"bounded_generated_inputs", bounded_generated_inputs}
    };
    if (argc == 2 && strcmp(argv[1], "--wrong-result") == 0) return wrong_result();
    if (argc != 1) return 2;
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[", ndebug);
    int failed = 0;
    for (size_t i = 0; i < sizeof(tests)/sizeof(tests[0]); ++i) {
        active = tests[i].name; checks = 0;
        int rc = tests[i].run();
        if (rc || !checks) failed = 1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}",
            i ? "," : "", active, checks, rc ? "failed" : "passed");
    }
    puts("]}"); return failed;
}
