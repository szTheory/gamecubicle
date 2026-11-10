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
        {"original_sum", original_sum}, {"unsupported_first", unsupported_first}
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
