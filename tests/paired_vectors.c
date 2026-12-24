/* Execute frozen paired-oracle native.tsv rows with bounded DOL batches.
 * Link against the allocation-test variant. Usage: paired_vectors native.tsv transfer|add. */
#include "gamecubicle/gamecubicle.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "test_fpu.h"

#define ENTRY UINT32_C(0x80010000)
#define DATA UINT32_C(0x80100000)
#define PSE UINT32_C(0x20000000)
#define FP UINT32_C(0x00002000)
#define BATCH 500u
#define MAX_ROWS 12000u
#define CHECK(c) do { if (!(c)) { fprintf(stderr, "paired_vectors:%d row=%zu: %s\n", __LINE__, current_row, #c); exit(1); } } while (0)

struct row {
    int op; /* 1 load, 2 store, 3 add */
    uint32_t word, gqr, fpscr, expected_fpscr;
    uint64_t left[2], right[2], dest[2], expected[2];
    gc_stop stop;
    uint8_t data[8];
    unsigned data_len;
};
static struct row rows[MAX_ROWS];
static size_t row_count, current_row;
static uint8_t dol[256 + (3 + BATCH * 2) * 4 + BATCH * 8];

static void put32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16);
    p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

static unsigned hex_bytes(const char *text, uint8_t *bytes) {
    unsigned n = (unsigned)strlen(text);
    CHECK(n > 0 && n <= 16 && !(n & 1));
    for (unsigned i = 0; i < n / 2; ++i) {
        unsigned value;
        CHECK(sscanf(text + i * 2, "%2x", &value) == 1);
        bytes[i] = (uint8_t)value;
    }
    return n / 2;
}

static void read_rows(const char *path, int add) {
    FILE *f = fopen(path, "r");
    char line[512], op[12], data[32], status[40], extra;
    CHECK(f != NULL);
    while (fgets(line, sizeof(line), f)) {
        struct row r = {0};
        CHECK(sscanf(line, "%11s", op) == 1);
        if (!strcmp(op, "add")) {
            if (!add) continue;
            r.op = 3;
            CHECK(sscanf(line, "%11s %" SCNx32 " %" SCNx32 " %" SCNx64 " %" SCNx64
                         " %" SCNx64 " %" SCNx64 " %" SCNx64 " %" SCNx64 " %39s %" SCNx32
                         " %" SCNx64 " %" SCNx64 " %c", op, &r.word, &r.fpscr,
                         &r.left[0], &r.left[1], &r.right[0], &r.right[1], &r.dest[0], &r.dest[1],
                         status, &r.expected_fpscr, &r.expected[0], &r.expected[1], &extra) == 13);
            CHECK(!strcmp(status, "GC_BUDGET_EXHAUSTED") || !strcmp(status, "GC_UNSUPPORTED"));
            r.stop = !strcmp(status, "GC_UNSUPPORTED") ? GC_UNSUPPORTED : GC_BUDGET_EXHAUSTED;
        } else {
            if (add) continue;
            CHECK(!strcmp(op, "load") || !strcmp(op, "store"));
            r.op = !strcmp(op, "load") ? 1 : 2;
            CHECK(sscanf(line, "%11s %" SCNx32 " %" SCNx32 " %31s %" SCNx64 " %" SCNx64 " %c",
                         op, &r.word, &r.gqr, data, &r.expected[0], &r.expected[1], &extra) == 6);
            r.data_len = hex_bytes(data, r.data);
            r.stop = GC_BUDGET_EXHAUSTED;
        }
        CHECK(row_count < MAX_ROWS); rows[row_count++] = r;
    }
    CHECK(!ferror(f) && fclose(f) == 0 && row_count > 0);
}

/* Every transfer gets its own eight-byte data slot. All setup and data are
 * loaded once per batch. One ADDI advances to the next slot after each transfer. */
static size_t image(size_t first, size_t count, int add) {
    size_t words = 3 + count * (add ? 1 : 2);
    size_t data_offset = 256 + words * 4;
    memset(dol, 0, sizeof(dol));
    put32(dol, 256); put32(dol + 0x48, ENTRY); put32(dol + 0x90, (uint32_t)(words * 4));
    put32(dol + 0xe0, ENTRY);
    put32(dol + 256, UINT32_C(0x3c608010)); /* lis r3,0x8010 */
    put32(dol + 260, UINT32_C(0x60630000)); /* ori r3,r3,0 */
    put32(dol + 264, UINT32_C(0x38800000)); /* li r4,0 */
    if (!add) {
        put32(dol + 0x1c, (uint32_t)data_offset); put32(dol + 0x64, DATA);
        put32(dol + 0xac, (uint32_t)(count * 8));
    }
    for (size_t i = 0; i < count; ++i) {
        struct row *r = &rows[first + i];
        put32(dol + 256 + 4 * (3 + i * (add ? 1 : 2)), r->word);
        if (!add) {
            put32(dol + 256 + 4 * (4 + 2 * i), UINT32_C(0x38630008)); /* addi r3,r3,8 */
            memset(dol + data_offset + 8 * i, 0xa5, 8);
            if (r->op == 1) memcpy(dol + data_offset + 8 * i, r->data, r->data_len);
        }
    }
    return data_offset + (add ? 0 : count * 8);
}

static gc_paired_registers pair(gc_machine *m) {
    gc_paired_registers p;
    memset(&p, 0, sizeof(p)); p.struct_size = sizeof(p);
    CHECK(gc_read_paired_registers(m, &p) == GC_OK);
    return p;
}

static gc_guest_time clock_value(gc_machine *m) {
    gc_guest_time t;
    memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
    CHECK(gc_read_guest_time(m, &t) == GC_OK); return t;
}

static void set_lane(gc_paired_registers *p, unsigned reg, const uint64_t v[2]) {
    p->ps0[reg] = v[0]; p->ps1[reg] = v[1];
    if ((v[0] | v[1]) & ((UINT64_C(1) << 29) - 1)) {
        p->valid &= ~(UINT32_C(1) << reg);
        p->ps1[reg] = 0;
    } else
        p->valid |= UINT32_C(1) << reg;
}

static void execute_row(gc_machine *m, const struct row *r, size_t slot) {
    gc_paired_registers before = pair(m), after;
    gc_registers regs0, regs1;
    gc_progress progress;
    gc_guest_time time0, time1;
    uint8_t memory0[8], memory1[8], expected_memory[8];
    unsigned d = (r->word >> 21) & 31, a = (r->word >> 16) & 31, b = (r->word >> 11) & 31;
    unsigned selector = (r->word >> 7) & 7;
    before.hid2 = PSE; before.valid = UINT32_MAX;
    if (r->op == 3) {
        before.fpscr = r->fpscr;
        set_lane(&before, d, r->dest);
        set_lane(&before, a, r->left);
        set_lane(&before, b, r->right);
    } else {
        before.fpscr = 0; before.gqr[selector] = r->gqr;
        if (r->op == 2) set_lane(&before, 1, r->expected);
    }
    CHECK(gc_test_paired_set(m, &before, FP) == 1);
    before = pair(m);
    CHECK(gc_read_registers(m, &regs0) == GC_OK);
    time0 = clock_value(m);
    if (r->op != 3) {
        CHECK(regs0.gpr[3] == DATA + slot * 8 && regs0.gpr[4] == 0);
        CHECK(gc_read_memory(m, DATA + (uint32_t)slot * 8, memory0, 8) == GC_OK);
    }
    CHECK(gc_advance(m, 1, &progress) == GC_OK && progress.stop == r->stop);
    CHECK(progress.retired == (r->stop == GC_BUDGET_EXHAUSTED ? 1u : 0u));
    after = pair(m); time1 = clock_value(m);
    CHECK(gc_read_registers(m, &regs1) == GC_OK);
    CHECK(regs1.pc == regs0.pc + (r->stop == GC_BUDGET_EXHAUSTED ? 4u : 0u));
    CHECK(time1.ticks == time0.ticks + (r->stop == GC_BUDGET_EXHAUSTED ? time0.ticks_per_retired : 0));
    if (r->op == 3 && r->stop == GC_BUDGET_EXHAUSTED) {
        before.ps0[d] = r->expected[0]; before.ps1[d] = r->expected[1];
        before.valid |= UINT32_C(1) << d; before.fpscr = r->expected_fpscr;
    } else if (r->op == 1) {
        before.ps0[1] = r->expected[0]; before.ps1[1] = r->expected[1];
        before.valid |= UINT32_C(1) << 1;
    } else if (r->op == 3) {
        CHECK(r->expected_fpscr == before.fpscr);
        CHECK(before.ps0[d] == r->expected[0] && before.ps1[d] == r->expected[1]);
        CHECK(!memcmp(&regs0, &regs1, sizeof(regs0)));
    }
    CHECK(!memcmp(&before, &after, sizeof(before)));
    if (r->op != 3) {
        memcpy(expected_memory, memory0, 8);
        if (r->op == 2) memcpy(expected_memory, r->data, r->data_len);
        CHECK(gc_read_memory(m, DATA + (uint32_t)slot * 8, memory1, 8) == GC_OK);
        CHECK(!memcmp(expected_memory, memory1, 8));
    }
}

static void execute_rows(int add) {
    gc_machine *m = NULL;
    gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_PAIRED, GC_CONTENT_DOL};
    size_t first = 0;
    while (first < row_count) {
        size_t count = row_count - first;
        if (count > BATCH) count = BATCH;
        /* A refused instruction leaves PC on that word. End each batch there. */
        for (size_t i = 0; i < count; ++i) if (rows[first + i].stop != GC_BUDGET_EXHAUSTED) { count = i + 1; break; }
        size_t size = image(first, count, add);
        if (!m) CHECK(gc_create_homebrew_ex(&options, dol, size, &m) == GC_OK);
        else CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, dol, size) == GC_OK);
        gc_progress p;
        CHECK(gc_advance(m, 3, &p) == GC_OK && p.retired == 3 && p.stop == GC_BUDGET_EXHAUSTED);
        for (size_t i = 0; i < count; ++i) {
            current_row = first + i + 1;
            execute_row(m, &rows[first + i], i);
            if (!add) CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 1 && p.stop == GC_BUDGET_EXHAUSTED);
        }
        first += count;
    }
    gc_destroy(m);
}

static void memory_faults(void) {
    static const struct {
        uint32_t base, index, gqr;
    } faults[] = {
        {UINT32_C(0xc0000000), 0, 0},       /* uncached alias */
        {0, 0, 0},                          /* low alias */
        {UINT32_C(0xcc000000), 0, 0},       /* MMIO */
        {UINT32_C(0x81800000), 0, 0},       /* past RAM */
        {UINT32_C(0xfffffffc), 8, 0},       /* wrapped sum */
        {UINT32_C(0x80100001), 0, 0},       /* float alignment */
        {UINT32_C(0x80100001), 0, UINT32_C(0x00050005)}, /* u16 alignment */
        {UINT32_C(0x817ffffc), 0, 0},       /* float second element */
        {UINT32_C(0x817ffffe), 0, UINT32_C(0x00050005)}, /* u16 second element */
        {UINT32_C(0x817fffff), 0, UINT32_C(0x00040004)}  /* u8 second element */
    };
    for (unsigned store = 0; store < 2; ++store) {
        for (size_t i = 0; i < sizeof(faults)/sizeof(faults[0]) + 3; ++i) {
            uint8_t bytes[512] = {0}, ram0[16], ram1[16], last0[16], last1[16];
            gc_machine *m = NULL;
            gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_PAIRED, GC_CONTENT_DOL};
            uint32_t base = i < sizeof(faults)/sizeof(faults[0]) ? faults[i].base : DATA;
            uint32_t index = i < sizeof(faults)/sizeof(faults[0]) ? faults[i].index : 0;
            uint32_t word = (store ? UINT32_C(0x1023200e) : UINT32_C(0x1023200c));
            uint32_t gqr = i < sizeof(faults)/sizeof(faults[0]) ? faults[i].gqr : 0;
            put32(bytes, 256); put32(bytes + 0x48, ENTRY); put32(bytes + 0x90, 20); put32(bytes + 0xe0, ENTRY);
            put32(bytes + 256, UINT32_C(0x3c600000) | (base >> 16));
            put32(bytes + 260, UINT32_C(0x60630000) | (base & 0xffff));
            put32(bytes + 264, UINT32_C(0x3c800000) | (index >> 16));
            put32(bytes + 268, UINT32_C(0x60840000) | (index & 0xffff));
            put32(bytes + 272, word);
            CHECK(gc_create_homebrew_ex(&options, bytes, 276, &m) == GC_OK);
            gc_progress progress;
            CHECK(gc_advance(m, 4, &progress) == GC_OK && progress.retired == 4);
            gc_paired_registers before = pair(m), after;
            before.hid2 = PSE; before.gqr[0] = gqr;
            before.ps0[1] = UINT64_C(0x3ff0000000000000);
            before.ps1[1] = UINT64_C(0x4000000000000000);
            before.valid = UINT32_MAX;
            size_t special = i - (sizeof(faults)/sizeof(faults[0]));
            uint32_t msr = FP;
            if (i >= sizeof(faults)/sizeof(faults[0])) {
                if (special == 0) before.hid2 = 0;
                if (special == 1) msr = 0;
                if (special == 2) {
                    if (!store) { gc_destroy(m); continue; } /* loads overwrite invalid destinations */
                    before.valid &= ~(UINT32_C(1) << 1); before.ps1[1] = 0;
                }
            }
            CHECK(gc_test_paired_set(m, &before, msr) == 1);
            before = pair(m);
            gc_registers regs0, regs1;
            gc_interrupt_state int0 = {0}, int1 = {0};
            int0.struct_size = sizeof(int0); int1.struct_size = sizeof(int1);
            CHECK(gc_read_registers(m, &regs0) == GC_OK && gc_read_interrupt_state(m, &int0) == GC_OK);
            gc_guest_time time0 = clock_value(m), time1;
            CHECK(gc_read_memory(m, DATA, ram0, 16) == GC_OK);
            CHECK(gc_read_memory(m, UINT32_C(0x817ffff0), last0, 16) == GC_OK);
            CHECK(gc_advance(m, 1, &progress) == GC_OK && progress.retired == 0);
            CHECK(progress.stop == (i < sizeof(faults)/sizeof(faults[0]) ? GC_MEMORY_FAULT : GC_UNSUPPORTED));
            after = pair(m); time1 = clock_value(m);
            CHECK(gc_read_registers(m, &regs1) == GC_OK && gc_read_interrupt_state(m, &int1) == GC_OK);
            CHECK(gc_read_memory(m, DATA, ram1, 16) == GC_OK);
            CHECK(gc_read_memory(m, UINT32_C(0x817ffff0), last1, 16) == GC_OK);
            CHECK(!memcmp(&before, &after, sizeof(before)) && !memcmp(&regs0, &regs1, sizeof(regs0)));
            CHECK(!memcmp(&int0, &int1, sizeof(int0)) && time0.ticks == time1.ticks);
            CHECK(!memcmp(ram0, ram1, 16) && !memcmp(last0, last1, 16));
            gc_destroy(m);
        }
    }
}

static void add_refusals(void) {
    for (unsigned mode = 0; mode < 4; ++mode) {
        uint8_t bytes[272] = {0};
        gc_machine *m = NULL;
        gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_PAIRED, GC_CONTENT_DOL};
        put32(bytes, 256); put32(bytes + 0x48, ENTRY); put32(bytes + 0x90, 4); put32(bytes + 0xe0, ENTRY);
        put32(bytes + 256, UINT32_C(0x1064282a)); /* ps_add f3,f4,f5 */
        CHECK(gc_create_homebrew_ex(&options, bytes, 260, &m) == GC_OK);
        gc_paired_registers before = pair(m), after;
        before.hid2 = mode == 0 ? 0 : PSE;
        before.valid = UINT32_MAX;
        before.ps0[3] = UINT64_C(0x3ff0000000000000);
        before.ps1[3] = UINT64_C(0x4000000000000000);
        before.ps0[4] = UINT64_C(0x4008000000000000);
        before.ps1[4] = UINT64_C(0x4010000000000000);
        before.ps0[5] = UINT64_C(0x4014000000000000);
        before.ps1[5] = UINT64_C(0x4018000000000000);
        if (mode >= 2) {
            unsigned source = mode == 2 ? 4 : 5;
            before.valid &= ~(UINT32_C(1) << source);
            before.ps1[source] = 0;
        }
        CHECK(gc_test_paired_set(m, &before, mode == 1 ? 0 : FP) == 1);
        before = pair(m);
        gc_registers regs0, regs1;
        CHECK(gc_read_registers(m, &regs0) == GC_OK);
        gc_guest_time time0 = clock_value(m), time1;
        gc_progress progress;
        CHECK(gc_advance(m, 1, &progress) == GC_OK && progress.stop == GC_UNSUPPORTED && progress.retired == 0);
        after = pair(m); time1 = clock_value(m);
        CHECK(gc_read_registers(m, &regs1) == GC_OK);
        CHECK(!memcmp(&before, &after, sizeof(before)) && !memcmp(&regs0, &regs1, sizeof(regs0)));
        CHECK(time0.ticks == time1.ticks);
        gc_destroy(m);
    }
}

int main(int argc, char **argv) {
    CHECK(argc == 3);
    CHECK(!strcmp(argv[2], "add") || !strcmp(argv[2], "transfer"));
    int add = !strcmp(argv[2], "add");
    read_rows(argv[1], add); execute_rows(add);
    if (add) add_refusals(); else memory_faults();
    CHECK(row_count == (add ? 21u : 8288u));
    printf("{\"ndebug\":true,\"cases\":[{\"name\":\"%s\",\"status\":\"passed\",\"checks\":%zu},"
           "{\"name\":\"%s\",\"status\":\"passed\",\"checks\":%u}]}\n",
           add ? "add_vectors" : "transfer_vectors", row_count,
           add ? "add_refusals" : "memory_faults", add ? 4u : 25u);
    return 0;
}
