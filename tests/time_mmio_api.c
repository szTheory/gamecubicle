/* TIME-01, TIME-02 and MMIO-02 public-API checks for the homebrew-vi-1 profile.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through
 * gc_create_homebrew_ex; no producer, generated header or fixture is needed. The encoder
 * macros follow the PowerPC field layouts and share nothing with src/machine.c. A literal
 * that carries a spec fact is followed by a tag comment of the form ref and an id; one tag
 * per id, and a later plan re-derives every tagged value from the clock definitions and the
 * ISA with tools/time_reference.py. Ticks are model ticks of retired work, never hardware
 * cycles, and no timing accuracy is claimed.
 */
#include "gamecubicle/gamecubicle.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)

static unsigned checks;
static const char *active = "time";

/* Instruction encoders: primary opcode in bits 0-5, the standard D, B, I and XFX layouts. */
#define OP_D(op, rt, ra, imm) (((uint32_t)(op) << 26) | ((uint32_t)(rt) << 21) | \
                               ((uint32_t)(ra) << 16) | ((uint32_t)(imm) & UINT32_C(0xffff)))
#define LIS(rt, imm) OP_D(15, rt, 0, imm)
#define ORI(ra, rs, imm) OP_D(24, rs, ra, imm)
#define BC(bo, bi, disp) ((UINT32_C(16) << 26) | ((uint32_t)(bo) << 21) | ((uint32_t)(bi) << 16) | \
                          ((uint32_t)(disp) & UINT32_C(0xfffc)))
#define BDNZ(disp) BC(16, 0, disp)
#define B(disp) ((UINT32_C(18) << 26) | ((uint32_t)(disp) & UINT32_C(0x03fffffc)))
#define XFX(xo, rt, spr) ((UINT32_C(31) << 26) | ((uint32_t)(rt) << 21) | \
                          (((uint32_t)(spr) & 31u) << 16) | (((uint32_t)(spr) >> 5) << 11) | \
                          ((uint32_t)(xo) << 1))
#define MFSPR(rt, spr) XFX(339, rt, spr)
#define MTSPR(spr, rs) XFX(467, rs, spr)
#define MTCTR(rs) MTSPR(9, rs)

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

/* Homebrew machine from literal words through the options constructor. */
static int build_ex(const uint32_t *words, size_t count, gc_profile_id profile, gc_machine **out) {
    uint8_t bytes[1024] = {0};
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    if (!count || count > 64) return 0;
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4);
    put(bytes + 0xe0, ENTRY);
    return gc_create_homebrew_ex(&options, bytes, 256 + count * 4, out) == GC_OK;
}

/* Advance in calls of the given budget until the pc equals the target; total counts retirements. */
static int advance_to(gc_machine *m, uint32_t target, uint32_t budget, uint64_t *total) {
    gc_progress p;
    for (unsigned guard = 0; guard < 2000; ++guard) {
        CHECK(gc_advance(m, budget, &p) == GC_OK);
        *total += p.retired;
        if (p.pc == target) return 0;
        CHECK(p.stop == GC_BUDGET_EXHAUSTED);
    }
    CHECK(0);
    return 1;
}

/* Tracer vector: one VI-profile guest reads TBL through the new constructor, the core decode and
 * gc_read_guest_time. The burner counts CTR down from n, so the mfspr is instruction index n + 3
 * and TBL = floor(3 * (n + 3) / 12) = (n + 3) / 4. */
static int time_guest_time(void) {
    const uint32_t n = 1000003u;
    const uint32_t words[] = {
        LIS(3, n >> 16), ORI(3, 3, n & UINT32_C(0xffff)), MTCTR(3), BDNZ(0),
        MFSPR(4, 268), B(0)
    };
    gc_machine *m = NULL; gc_registers r; gc_guest_time t;
    uint64_t total = 0;
    CHECK(build_ex(words, COUNT(words), GC_PROFILE_HOMEBREW_VI, &m));
    RUN(advance_to(m, ENTRY + 4u * 5u, 4096, &total));
    CHECK(gc_read_registers(m, &r) == GC_OK);
    CHECK(r.gpr[4] == 250001u /* ref:time_burner_tbl */);
    memset(&t, 0, sizeof(t)); t.struct_size = (uint32_t)sizeof(t);
    CHECK(gc_read_guest_time(m, &t) == GC_OK);
    CHECK(t.struct_size == 32u /* ref:time_struct_size */);
    CHECK(t.ticks_per_second == 486000000u /* ref:time_ticks_per_second */);
    CHECK(t.ticks_per_retired == 3u /* ref:time_ticks_per_retired */);
    CHECK(t.model_version == 1u /* ref:time_model_version */);
    CHECK(t.ticks == 3u * total);
    CHECK(t.timebase == t.ticks / 12u /* ref:time_timebase_divisor */);
    gc_destroy(m);
    return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"time_guest_time", time_guest_time},
    };
    (void)argv;
    if (argc != 1) return 2;
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[", ndebug);
    int failed = 0;
    for (size_t i = 0; i < COUNT(tests); ++i) {
        active = tests[i].name; checks = 0;
        int rc = tests[i].run();
        if (rc || !checks) failed = 1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}", i ? "," : "", active, checks, rc ? "failed" : "passed");
    }
    puts("]}");
    return failed;
}
