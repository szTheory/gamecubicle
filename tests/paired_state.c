/* Phase 54 integration harness. Link with the allocation-test library and run
 * with fixtures/paired-oracle/transitions.tsv as the only argument. */
#include "gamecubicle/gamecubicle.h"
#include "test_int.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "test_fpu.h"

#define ENTRY UINT32_C(0x80010000)
#define DATA UINT32_C(0x80100000)
#define VECTOR UINT32_C(0x80000500)
#define FP UINT32_C(0x00002000)
#define EE UINT32_C(0x00008000)
#define PSE UINT32_C(0x20000000)
static unsigned checks;
#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "paired_state:%d: %s\n", __LINE__, #x); exit(1); } } while (0)

static void put32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16);
    p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

/* A guest sets r3 and then reaches the word under test at ENTRY+8. */
static size_t image(uint8_t *out, uint32_t word, uint32_t r3, int handler) {
    memset(out, 0, 512);
    put32(out, 256); put32(out + 0x48, ENTRY); put32(out + 0x90, 12);
    put32(out + 0xe0, ENTRY);
    put32(out + 256, UINT32_C(0x3c600000) | (r3 >> 16));
    put32(out + 260, UINT32_C(0x60630000) | (r3 & UINT32_C(0xffff)));
    put32(out + 264, word);
    put32(out + 0x1c, 272); put32(out + 0x64, DATA); put32(out + 0xac, 8);
    put32(out + 272, UINT32_C(0x40000000));
    if (handler) {
        put32(out + 4, 268); put32(out + 0x4c, VECTOR); put32(out + 0x94, 4);
        put32(out + 268, UINT32_C(0x60000000));
    }
    return 280;
}

static gc_machine *create(gc_profile_id profile, uint32_t word, uint32_t r3, int handler) {
    gc_machine *m = NULL;
    uint8_t bytes[512];
    if (profile == GC_PROFILE_SYNTHETIC) {
        put32(bytes, word);
        CHECK(gc_create(bytes, 4, &m) == GC_OK);
    } else {
        gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
        size_t n = image(bytes, word, r3, handler);
        CHECK(gc_create_homebrew_ex(&options, bytes, n, &m) == GC_OK);
    }
    return m;
}

static gc_paired_registers read_pair(gc_machine *m) {
    gc_paired_registers p;
    memset(&p, 0, sizeof(p)); p.struct_size = sizeof(p);
    CHECK(gc_read_paired_registers(m, &p) == GC_OK);
    return p;
}

static void advance_setup(gc_machine *m) {
    gc_progress p;
    CHECK(gc_advance(m, 2, &p) == GC_OK);
    CHECK(p.retired == 2 && p.stop == GC_BUDGET_EXHAUSTED && p.pc == ENTRY + 8);
}

static uint32_t spr_word(int write, unsigned reg, unsigned spr) {
    return (write ? UINT32_C(0x7c0003a6) : UINT32_C(0x7c0002a6)) |
           ((uint32_t)reg << 21) | ((spr & 31u) << 16) | ((spr >> 5) << 11);
}

static void step(gc_machine *m, gc_stop expected) {
    gc_progress p;
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.stop == expected);
    CHECK(p.retired == (expected == GC_BUDGET_EXHAUSTED ? 1u : 0u));
}

static void refusal_unchanged(gc_machine *m) {
    gc_registers before, after;
    gc_paired_registers p0 = read_pair(m), p1;
    gc_guest_time t0 = {0}, t1 = {0};
    uint8_t mem0[8], mem1[8];
    t0.struct_size = sizeof(t0); t1.struct_size = sizeof(t1);
    CHECK(gc_read_registers(m, &before) == GC_OK);
    CHECK(gc_read_guest_time(m, &t0) == GC_OK);
    CHECK(gc_read_memory(m, DATA, mem0, sizeof(mem0)) == GC_OK);
    step(m, GC_UNSUPPORTED);
    p1 = read_pair(m);
    CHECK(gc_read_registers(m, &after) == GC_OK);
    CHECK(gc_read_guest_time(m, &t1) == GC_OK);
    CHECK(gc_read_memory(m, DATA, mem1, sizeof(mem1)) == GC_OK);
    CHECK(!memcmp(&before, &after, sizeof(before)));
    CHECK(!memcmp(&p0, &p1, sizeof(p0)) && t0.ticks == t1.ticks);
    CHECK(!memcmp(mem0, mem1, sizeof(mem0)));
}

static void transitions(const char *path) {
    FILE *f = fopen(path, "r");
    char line[512], form[40];
    unsigned count = 0, word, pse, valid, after;
    uint64_t ps0, ps1;
    CHECK(f != NULL);
    while (fgets(line, sizeof(line), f)) {
        gc_machine *m;
        gc_paired_registers before, actual;
        gc_float_registers scalar;
        if (line[0] == '#' || line[0] == '\n') continue;
        CHECK(sscanf(line, "%39s %x %u %u %u %" SCNx64 " %" SCNx64,
                     form, &word, &pse, &valid, &after, &ps0, &ps1) == 7);
        m = create(GC_PROFILE_HOMEBREW_PAIRED, word, DATA, 0);
        advance_setup(m);
        before = read_pair(m);
        before.hid2 = pse ? PSE : 0;
        before.valid = valid ? UINT32_MAX : (UINT32_MAX & ~(UINT32_C(1) << 1));
        before.ps0[1] = UINT64_C(0x3ff0000000000000);
        before.ps0[2] = UINT64_C(0x4008000000000000);
        before.ps1[1] = valid ? UINT64_C(0xc000000000000000) : 0;
        before.ps1[2] = UINT64_C(0x4008000000000000);
        CHECK(gc_test_paired_set(m, &before, FP) == 1);
        if (!strcmp(form, "frsp") && pse && !valid) {
            refusal_unchanged(m);
        } else {
            step(m, GC_BUDGET_EXHAUSTED);
        }
        actual = read_pair(m);
        CHECK(((actual.valid >> 1) & 1u) == after);
        CHECK(actual.ps0[1] == ps0 && actual.ps1[1] == ps1);
        memset(&scalar, 0, sizeof(scalar)); scalar.struct_size = sizeof(scalar);
        CHECK(gc_read_float_registers(m, &scalar) == GC_OK);
        CHECK(scalar.fpr[1] == ps0 && scalar.fpscr == actual.fpscr);
        if (!strcmp(form, "stfs") || !strcmp(form, "stfd")) {
            uint8_t mem[8];
            static const uint8_t single[8] = {0x3f,0x80,0,0,0,0,0,0};
            static const uint8_t doub[8] = {0x3f,0xf0,0,0,0,0,0,0};
            CHECK(gc_read_memory(m, DATA, mem, sizeof(mem)) == GC_OK);
            CHECK(!memcmp(mem, !strcmp(form, "stfs") ? single : doub, 8));
        }
        gc_destroy(m); ++count;
    }
    CHECK(!ferror(f) && fclose(f) == 0 && count > 0);
}

static void controls(void) {
    const uint32_t good = UINT32_C(0x05040607);
    for (unsigned spr = 912; spr <= 920; ++spr) {
        uint32_t value = spr == 920 ? PSE : good;
        gc_machine *m = create(GC_PROFILE_HOMEBREW_PAIRED, spr_word(1, 3, spr), value, 0);
        gc_paired_registers p;
        advance_setup(m); step(m, GC_BUDGET_EXHAUSTED); p = read_pair(m);
        CHECK((spr == 920 ? p.hid2 : p.gqr[spr - 912]) == value);
        gc_destroy(m);
        m = create(GC_PROFILE_HOMEBREW_PAIRED, spr_word(0, 4, spr), 0, 0);
        advance_setup(m); p = read_pair(m);
        if (spr == 920) p.hid2 = value; else p.gqr[spr - 912] = value;
        CHECK(gc_test_paired_set(m, &p, FP) == 1);
        step(m, GC_BUDGET_EXHAUSTED);
        gc_registers r;
        CHECK(gc_read_registers(m, &r) == GC_OK && r.gpr[4] == value);
        gc_destroy(m);
    }
    const struct { unsigned spr; uint32_t value; } bad[] = {
        {920, UINT32_C(0x40000000)}, {912, UINT32_C(0x40000000)},
        {912, UINT32_C(0x00010000)}, {912, UINT32_C(0x00000003)},
        {921, 0}, {911, 0}, {1011, 0}
    };
    for (size_t i = 0; i < sizeof(bad)/sizeof(bad[0]); ++i) {
        gc_machine *m = create(GC_PROFILE_HOMEBREW_PAIRED, spr_word(1, 3, bad[i].spr), bad[i].value, 0);
        advance_setup(m); refusal_unchanged(m); gc_destroy(m);
    }
    const uint32_t pairs[] = {UINT32_C(0x1000000c), UINT32_C(0x1000000e), UINT32_C(0x1000002a),
                              UINT32_C(0x1000004c), UINT32_C(0x1000004e), UINT32_C(0x1000002b)};
    for (size_t i = 0; i < sizeof(pairs)/sizeof(pairs[0]); ++i) {
        gc_machine *m = create(GC_PROFILE_HOMEBREW_PAIRED, pairs[i], 0, 0);
        advance_setup(m); refusal_unchanged(m);
        gc_paired_registers p = read_pair(m);
        p.hid2 = PSE;
        CHECK(gc_test_paired_set(m, &p, 0) == 1);
        refusal_unchanged(m);
        if (i >= 3) {
            CHECK(gc_test_paired_set(m, &p, FP) == 1);
            refusal_unchanged(m);
        }
        gc_destroy(m);
    }
}

static void lifecycle(void) {
    uint8_t bytes[512];
    gc_machine *m = create(GC_PROFILE_HOMEBREW_PAIRED, UINT32_C(0x60000000), 0, 1);
    gc_paired_registers p = read_pair(m), q;
    gc_progress progress;
    CHECK(p.hid2 == 0 && p.valid == UINT32_MAX && p.fpscr == 0);
    for (unsigned i = 0; i < 8; ++i) CHECK(p.gqr[i] == 0);
    for (unsigned i = 0; i < 32; ++i) CHECK(p.ps0[i] == 0 && p.ps1[i] == 0);
    p.hid2 = PSE; p.gqr[7] = UINT32_C(0x01040607);
    p.ps0[0] = UINT64_C(0x3ff0000000000000); p.ps1[0] = UINT64_C(0x4000000000000000);
    CHECK(gc_test_paired_set(m, &p, FP | EE) == 1);
    CHECK(gc_test_int_set_line(m, 1) == 1);
    CHECK(gc_advance(m, 1, &progress) == GC_OK && progress.pc == VECTOR + 4);
    q = read_pair(m); CHECK(!memcmp(&p, &q, sizeof(p)));
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, 1) != GC_OK);
    q = read_pair(m); CHECK(!memcmp(&p, &q, sizeof(p)));
    CHECK(gc_reset(m) == GC_OK); q = read_pair(m);
    CHECK(q.hid2 == 0 && q.gqr[7] == 0 && q.ps0[0] == 0 && q.ps1[0] == 0 && q.valid == UINT32_MAX);
    CHECK(gc_test_paired_set(m, &p, FP) == 1);
    size_t n = image(bytes, UINT32_C(0x60000000), 0, 0);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, n) == GC_OK);
    q = read_pair(m); CHECK(q.hid2 == 0 && q.gqr[7] == 0 && q.ps0[0] == 0 && q.ps1[0] == 0 && q.valid == UINT32_MAX);
    gc_destroy(m);
}

static void toggle(void) {
    uint8_t bytes[512] = {0};
    gc_machine *m = NULL;
    gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_PAIRED, GC_CONTENT_DOL};
    gc_progress progress;
    const uint32_t words[] = {
        UINT32_C(0x3c602000), /* lis r3, 0x2000 */
        UINT32_C(0x7c78e3a6), /* mtspr 920,r3 */
        UINT32_C(0x38600000), /* li r3, 0 */
        UINT32_C(0x7c78e3a6), /* mtspr 920,r3 */
        UINT32_C(0x3c602000),
        UINT32_C(0x7c78e3a6),
    };
    put32(bytes, 256); put32(bytes + 0x48, ENTRY);
    put32(bytes + 0x90, sizeof(words)); put32(bytes + 0xe0, ENTRY);
    for (size_t i = 0; i < sizeof(words)/sizeof(words[0]); ++i) put32(bytes + 256 + i * 4, words[i]);
    CHECK(gc_create_homebrew_ex(&options, bytes, 256 + sizeof(words), &m) == GC_OK);
    gc_paired_registers expected = read_pair(m);
    expected.gqr[0] = UINT32_C(0x01040607);
    expected.ps0[1] = UINT64_C(0x3ff0000000000000);
    expected.ps1[1] = UINT64_C(0x4000000000000000);
    CHECK(gc_test_paired_set(m, &expected, FP) == 1);
    for (int i = 0; i < 3; ++i) {
        CHECK(gc_advance(m, 2, &progress) == GC_OK && progress.retired == 2);
        expected.hid2 = i == 1 ? 0 : PSE;
        gc_paired_registers actual = read_pair(m);
        CHECK(!memcmp(&expected, &actual, sizeof(expected)));
    }
    gc_destroy(m);
}

static void legacy(void) {
    const uint32_t expected_caps[] = {7, 1543, 7719, 7735, 15927, 15991, 32375, 65143, 130679};
    for (int i = 0; i < 9; ++i) {
        gc_machine *m = create((gc_profile_id)i, spr_word(1, 3, 920), PSE, 0);
        gc_paired_registers out;
        uint32_t caps;
        memset(&out, 0xa5, sizeof(out)); out.struct_size = sizeof(out);
        CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == expected_caps[i]);
        gc_paired_registers untouched = out;
        CHECK(gc_read_paired_registers(m, &out) == GC_UNSUPPORTED_CAPABILITY);
        CHECK(!memcmp(&out, &untouched, sizeof(out)));
        if (i != 0) advance_setup(m);
        step(m, GC_UNSUPPORTED);
        gc_destroy(m);
        m = create((gc_profile_id)i, UINT32_C(0x1000002a), 0, 0);
        if (i != 0) advance_setup(m);
        step(m, GC_UNSUPPORTED);
        gc_destroy(m);
    }
    gc_machine *m = create(GC_PROFILE_HOMEBREW_PAIRED, UINT32_C(0x60000000), 0, 0);
    uint32_t caps;
    CHECK(gc_query_capabilities(m, &caps) == GC_OK && (caps & GC_CAP_PAIRED));
    CHECK(GC_CAP_PAIRED == UINT32_C(131072));
    gc_paired_registers out;
    memset(&out, 0xa5, sizeof(out)); out.struct_size = sizeof(out) - 1;
    gc_paired_registers before = out;
    CHECK(gc_read_paired_registers(m, &out) == GC_INVALID_ARGUMENT);
    CHECK(!memcmp(&out, &before, sizeof(out)));
    CHECK(gc_read_paired_registers(NULL, &out) == GC_INVALID_ARGUMENT);
    CHECK(gc_read_paired_registers(m, NULL) == GC_INVALID_ARGUMENT);
    gc_destroy(m);
}

#ifndef NDEBUG
#error paired tests require optimized checks
#endif
static void complete(const char *name) {
    printf("{\"name\":\"%s\",\"status\":\"passed\",\"checks\":%u}", name, checks);
    checks = 0;
}

int main(int argc, char **argv) {
    CHECK(argc == 2);
    printf("{\"ndebug\":true,\"cases\":[");
    transitions(argv[1]);
    complete("transitions");
    putchar(',');
    controls();
    complete("controls");
    putchar(',');
    lifecycle();
    complete("lifecycle");
    putchar(',');
    toggle();
    complete("toggle");
    putchar(',');
    legacy();
    complete("legacy");
    puts("]}");
    return 0;
}
