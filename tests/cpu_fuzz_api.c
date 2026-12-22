/* homebrew-cpu-1 seeded fuzz, bounded state digests, partition independence and scheduler recheck, public API only.
 *
 * usage: cpu_fuzz_api <vectors.txt> [--profile 8] [--wrong-leak[=window|ram|fpr|fpscr|msr]]
 *
 * Corpus: the words of the admit vectors that retire, and their one-bit neighbours, picked by a seeded xorshift32
 * (seed 0x46D0C0DE, shifts 13, 17, 5) until FUZZ_WORDS words have run. Each word runs alone from a fresh image
 * behind a prologue that fills the registers with mapped values (sometimes with an unmapped address, so memory
 * forms fault). Before and after the word the program takes a bounded digest: r0..r31, CR, PC, LR, CTR, XER, guest
 * time and three 4 KiB RAM windows, mixed as 64-bit words. A refusal or fault must leave the digest identical and
 * report the word in gc_progress.instruction; a retirement advances guest time by one retirement and PC by 4
 * (branches excepted). Every FULL_STRIDE-th refusal or fault word (the first included) also compares all 24 MiB
 * with the state before it, because the three windows cannot see a change elsewhere. Then 64 seeded straight-line
 * programs end in the same state under budgets 1, 3 and 4096, and six stores to the AI control register that ask
 * for a scheduler recheck end in the same state under budgets 1 and 4096.
 *
 * --profile 8 creates homebrew-fpu-1, narrows the corpus to the Phase-50 single-form and Phase-51 double admit
 * vectors that retire, and mixes all 32 FPRs, FPSCR and MSR into the same digest. The default profile-7 run gates
 * those three reads on GC_CAP_FPU, so its digest, floors and partitions stay byte-identical.
 *
 * --wrong-leak (default window) perturbs the post-state digest of the first refusal inside a window; --wrong-leak=ram
 * perturbs a byte outside the windows on the first sampled word; --wrong-leak=fpr|fpscr|msr perturbs that field of
 * the profile-8 digest. Each exits 42 only when exactly that planted difference is the one reported. */
#include <gamecubicle/gamecubicle.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define SEED UINT32_C(0x46D0C0DE)
#define FUZZ_WORDS 8192u
#ifndef FULL_STRIDE /* the override exists only for timing experiments; the committed build never sets it */
#define FULL_STRIDE 64u
#endif
#define PARTITION_PROGRAMS 64u
#define PARTITION_LENGTH 24u
#define RECHECKS 6u
/* Non-vacuity floors, fixed before the first run and never lowered to pass. */
#define FLOOR_REFUSED 1000u
#define FLOOR_FAULTED 100u
#define FLOOR_RETIRED 1000u
#define FLOOR_MEMORY 300u
#define FLOOR_SAMPLES 16u
#define ENTRY UINT32_C(0x80010000)
#define MAX_CODE 160u
#define IMAGE_BYTES (256u + 4u * MAX_CODE)
#define MAX_CORPUS 4096u
#define CHUNK 65536u

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "CPU_FUZZ_FAIL line=%d: %s\n", __LINE__, #x); exit(1); } } while (0)

static uint32_t rng_state = SEED;
static uint32_t rng(void) {
    uint32_t x = rng_state;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return rng_state = x;
}

static enum { LEAK_NONE, LEAK_WINDOW, LEAK_RAM, LEAK_FPR, LEAK_FPSCR, LEAK_MSR } leak;
/* take_bounded's perturbation codes; 0 is the unperturbed digest. */
enum { PERTURB_NONE = 0, PERTURB_WINDOW = 1, PERTURB_FPR = 2, PERTURB_FPSCR = 3, PERTURB_MSR = 4 };
static int profile8;   /* --profile 8: the Phase-50 single-form corpus and the FPR/FPSCR/MSR digest */
static int fpu_digest; /* set from GC_CAP_FPU on the created machine */
static unsigned leaks_detected, leaks_planted;

/* ---- image ------------------------------------------------------------------------------------------- */

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

/* The whole code lies in the 4 KiB page at ENTRY, so the first digest window holds the image. */
static size_t build_image(uint8_t *bytes, const uint32_t *words, size_t count) {
    CHECK(count <= MAX_CODE);
    memset(bytes, 0, IMAGE_BYTES);
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    put(bytes, 256);
    put(bytes + 0x48, ENTRY);
    put(bytes + 0x90, (uint32_t)count * 4);
    put(bytes + 0xe0, ENTRY);
    return 256 + 4 * count;
}

static size_t load32(uint32_t *w, size_t n, unsigned reg, uint32_t value) {
    w[n++] = UINT32_C(0x3c000000) | reg << 21 | value >> 16;                  /* lis */
    w[n++] = UINT32_C(0x60000000) | reg << 21 | reg << 16 | (value & 0xffffu); /* ori */
    return n;
}

static void load_image(gc_machine *m, const uint32_t *words, size_t count) {
    static uint8_t bytes[IMAGE_BYTES];
    const size_t size = build_image(bytes, words, count);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, size) == GC_OK);
}

/* ---- digests ------------------------------------------------------------------------------------------ */

static uint64_t mix(uint64_t h, uint64_t v) {
    h ^= v;
    h *= UINT64_C(0x9E3779B97F4A7C15);
    return h ^ (h >> 29);
}

static uint64_t mix_buffer(uint64_t h, const uint8_t *p, size_t bytes) {
    for (size_t i = 0; i + 8 <= bytes; i += 8) {
        uint64_t v;
        memcpy(&v, p + i, 8);
        h = mix(h, v);
    }
    return h;
}

static const uint32_t window_base[3] = {ENTRY, UINT32_C(0x80100000), UINT32_C(0x817FF000)};

struct digest { uint64_t bounded; uint64_t ticks; uint32_t pc; };

/* perturb: PERTURB_WINDOW flips one byte of the first window as read, as if the word had mutated memory;
 * PERTURB_FPR/PERTURB_FPSCR/PERTURB_MSR flip that field of the profile-8 digest. */
static struct digest take_bounded(const gc_machine *m, int perturb) {
    gc_registers r;
    gc_control_registers lr;
    gc_count_registers ctr;
    gc_fixed_point_registers x;
    gc_guest_time t;
    t.struct_size = sizeof(t);
    CHECK(gc_read_registers(m, &r) == GC_OK && gc_read_control_registers(m, &lr) == GC_OK &&
          gc_read_count_registers(m, &ctr) == GC_OK && gc_read_fixed_point_registers(m, &x) == GC_OK &&
          gc_read_guest_time(m, &t) == GC_OK);
    uint64_t h = UINT64_C(0xcbf29ce484222325);
    for (unsigned i = 0; i < 32; i += 2) h = mix(h, (uint64_t)r.gpr[i] << 32 | r.gpr[i + 1]);
    h = mix(h, (uint64_t)r.cr << 32 | r.pc);
    h = mix(h, (uint64_t)lr.lr << 32 | ctr.ctr);
    h = mix(h, (uint64_t)x.xer);
    h = mix(h, t.ticks);
    if (fpu_digest) {
        /* Only the FPU-capable machine reads these, so the default profile-7 digest stays byte-identical. */
        gc_float_registers f;
        gc_interrupt_state s;
        f.struct_size = sizeof(f);
        s.struct_size = sizeof(s);
        CHECK(gc_read_float_registers(m, &f) == GC_OK && gc_read_interrupt_state(m, &s) == GC_OK);
        if (perturb == PERTURB_FPR) f.fpr[0] ^= 1;
        if (perturb == PERTURB_FPSCR) f.fpscr ^= 1;
        if (perturb == PERTURB_MSR) s.msr ^= 1;
        for (unsigned i = 0; i < 32; ++i) h = mix(h, f.fpr[i]);
        h = mix(h, (uint64_t)f.fpscr);
        h = mix(h, (uint64_t)s.msr);
    }
    static uint8_t window[4096];
    for (unsigned i = 0; i < 3; ++i) {
        CHECK(gc_read_memory(m, window_base[i], window, sizeof(window)) == GC_OK);
        if (perturb == PERTURB_WINDOW && i == 1) window[8] ^= 1;
        h = mix_buffer(h, window, sizeof(window));
    }
    struct digest d = {h, t.ticks, r.pc};
    return d;
}

/* All 24 MiB through a 64 KiB buffer. perturb flips one byte at 0x80400000, outside the three windows. */
static uint64_t take_full(const gc_machine *m, int perturb) {
    static uint8_t buffer[CHUNK];
    uint64_t h = UINT64_C(0x9ae16a3b2f90404f);
    for (uint32_t offset = 0; offset < GC_HOMEBREW_RAM_SIZE; offset += CHUNK) {
        CHECK(gc_read_memory(m, GC_HOMEBREW_RAM_BASE + offset, buffer, CHUNK) == GC_OK);
        if (perturb && offset == UINT32_C(0x400000)) buffer[16] ^= 1;
        h = mix_buffer(h, buffer, CHUNK);
    }
    return h;
}

/* All 24 MiB, streamed through the 64 KiB buffer, against the state before the word. The prologue writes no
 * memory, so that state is zeros plus the image. perturb flips one byte outside the three windows as read. */
static int full_unchanged(const gc_machine *m, const uint32_t *code, size_t count, int perturb) {
    static uint8_t buffer[CHUNK], expected[CHUNK];
    int same_ram = 1;
    for (uint32_t offset = 0; offset < GC_HOMEBREW_RAM_SIZE; offset += CHUNK) {
        memset(expected, 0, sizeof(expected));
        if (offset == ENTRY - GC_HOMEBREW_RAM_BASE - ((ENTRY - GC_HOMEBREW_RAM_BASE) % CHUNK))
            for (size_t i = 0; i < count; ++i) put(expected + (ENTRY - GC_HOMEBREW_RAM_BASE) % CHUNK + 4 * i, code[i]);
        CHECK(gc_read_memory(m, GC_HOMEBREW_RAM_BASE + offset, buffer, CHUNK) == GC_OK);
        if (perturb && offset == UINT32_C(0x400000)) buffer[16] ^= 1;
        if (memcmp(buffer, expected, CHUNK)) same_ram = 0;
    }
    return same_ram;
}

/* ---- corpus ------------------------------------------------------------------------------------------- */

static uint32_t corpus[MAX_CORPUS];
static unsigned corpus_count;

static uint32_t hex_word(const char *text) {
    uint32_t v = 0;
    for (unsigned i = 0; i < 8; ++i) {
        const char c = text[i];
        CHECK((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'));
        v = v << 4 | (uint32_t)(c <= '9' ? c - '0' : c - 'a' + 10);
    }
    return v;
}

/* The 32 scalar single-precision forms Phase 50 admits, by the vector case label before the slash. */
static const char *phase50_forms[] = {"lfs", "lfsu", "stfs", "stfsu", "lfsx", "lfsux", "stfsx", "stfsux",
                                      "fadds", "fsubs", "fmuls", "fdivs",
                                      "fmadds", "fmsubs", "fnmadds", "fnmsubs",
                                      "fsel", "fneg", "fabs", "fnabs", "fmr", "frsp",
                                      "fctiw", "fctiwz", "fcmpo", "fcmpu", "mcrfs",
                                      "mffs", "mtfsf", "mtfsfi", "mtfsb0", "mtfsb1"};
/* The 17 double-specific forms Phase 51 admits, by the same vector case label. */
static const char *phase51_forms[] = {"lfd", "lfdu", "lfdx", "lfdux", "stfd", "stfdu", "stfdx", "stfdux", "stfiwx",
                                      "fadd", "fsub", "fmul", "fdiv", "fmadd", "fmsub", "fnmadd", "fnmsub"};

static int label_in(const char *label, size_t length, const char *const *forms, size_t count) {
    for (size_t i = 0; i < count; ++i)
        if (strlen(forms[i]) == length && !strncmp(label, forms[i], length)) return 1;
    return 0;
}

static int profile8_form(const char *line) {
    if (strncmp(line, "case=", 5)) return 0;
    const char *slash = strchr(line + 5, '/');
    if (!slash) return 0;
    const size_t length = (size_t)(slash - (line + 5));
    return label_in(line + 5, length, phase50_forms, sizeof(phase50_forms) / sizeof(phase50_forms[0])) ||
           label_in(line + 5, length, phase51_forms, sizeof(phase51_forms) / sizeof(phase51_forms[0]));
}

static void read_corpus(const char *path) {
    FILE *f = fopen(path, "r");
    CHECK(f);
    char line[1024];
    while (fgets(line, sizeof(line), f)) {
        const char *w = strstr(line, " word=");
        if (line[0] == '#' || !w || !strstr(line, "out:stop=GC_BUDGET_EXHAUSTED")) continue;
        if (profile8 && !profile8_form(line)) continue;
        const uint32_t word = hex_word(w + 6);
        if (profile8) {
            /* The profile-8 corpus is every single- and double-form admit vector that retires (one per vector). */
            CHECK(corpus_count < MAX_CORPUS);
            corpus[corpus_count++] = word;
        } else {
            unsigned i = 0;
            while (i < corpus_count && corpus[i] != word) ++i;
            if (i == corpus_count) { CHECK(corpus_count < MAX_CORPUS); corpus[corpus_count++] = word; }
        }
    }
    fclose(f);
    CHECK(corpus_count >= 500);
}

static int is_memory_form(uint32_t word) {
    static const uint16_t ext[] = {23, 55, 87, 119, 279, 311, 343, 375, 534, 790, 151, 183, 215, 247, 407, 439, 662,
                                   918, 54, 86, 246, 278, 982, 1014};
    static const uint16_t ext_fpu[] = {535, 567, 663, 695, 599, 631, 727, 759, 983};
    const unsigned op = word >> 26, x = (word >> 1) & 0x3ffu;
    if (op >= 32 && op <= 47) return 1;
    /* The Phase-50 D-form singles and the Phase-51 D-form doubles only count on the FPU-capable run, so the
     * default counter is unchanged. */
    if (fpu_digest && (op == 48 || op == 49 || op == 50 || op == 51 || op == 52 || op == 53 || op == 54 ||
                       op == 55)) return 1;
    if (op != 31) return 0;
    for (size_t i = 0; i < sizeof(ext) / sizeof(ext[0]); ++i) if (ext[i] == x) return 1;
    if (fpu_digest)
        for (size_t i = 0; i < sizeof(ext_fpu) / sizeof(ext_fpu[0]); ++i) if (ext_fpu[i] == x) return 1;
    return 0;
}

/* ---- one fuzzed word ---------------------------------------------------------------------------------- */

static unsigned refused, faulted, retired, memory_forms, samples, compared;

static void report(const char *what, unsigned index, uint32_t word, int planted) {
    if (!planted) fprintf(stderr, "CPU_FUZZ_DIFF %s index=%u word=%08X\n", what, index, (unsigned)word);
    if (!planted) exit(1); /* the planted control reports its one marker line only, at exit */
    ++leaks_detected;
}

static void fuzz_word(gc_machine *m, unsigned index, uint32_t word) {
    uint32_t code[MAX_CODE];
    size_t n = 0;
    uint32_t value[32];
    for (unsigned r = 1; r < 32; ++r) value[r] = UINT32_C(0x80100000) + ((rng() & 0x7ffu) << 2);
    value[0] = rng() & 0xffffu;
    switch (rng() & 7u) {
    case 0: value[31] = UINT32_C(0x81800000); break;
    case 1: value[1 + rng() % 31u] = UINT32_C(0x81800000); break;
    case 2: value[1 + rng() % 31u] = UINT32_C(0x817FFFFE); break;
    case 3: value[1 + rng() % 31u] = UINT32_C(0xFFFFFFFF); break;
    default: break;
    }
    for (unsigned r = 0; r < 32; ++r) n = load32(code, n, r, value[r]);
    code[n++] = UINT32_C(0x7c2803a6); /* mtlr r1 */
    code[n++] = UINT32_C(0x7c2903a6); /* mtctr r1 */
    code[n++] = UINT32_C(0x7c4103a6); /* mtxer r2 */
    code[n++] = UINT32_C(0x7c6ff120); /* mtcrf 0xff,r3 */
    code[n] = word;
    load_image(m, code, n + 1);
    gc_progress p;
    CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);

    const struct digest before = take_bounded(m, 0);
    CHECK(gc_advance(m, 1, &p) == GC_OK);
    CHECK(p.stop == GC_BUDGET_EXHAUSTED || p.stop == GC_UNSUPPORTED || p.stop == GC_MEMORY_FAULT);
    ++compared;
    if (is_memory_form(word)) ++memory_forms;
    if (p.stop == GC_BUDGET_EXHAUSTED) {
        const struct digest after = take_bounded(m, 0);
        CHECK(p.retired == 1);
        gc_guest_time t;
        t.struct_size = sizeof(t);
        CHECK(gc_read_guest_time(m, &t) == GC_OK);
        if (after.ticks - before.ticks != t.ticks_per_retired) report("guest-time", index, word, 0);
        const unsigned op = word >> 26;
        if (op != 16 && op != 18 && op != 19 && after.pc != before.pc + 4u) report("pc", index, word, 0);
        ++retired;
        return;
    }
    if (p.retired != 0 || p.instruction != word || p.pc != before.pc) report("progress", index, word, 0);
    int planted = PERTURB_NONE;
    if (leaks_planted == 0) {
        if (leak == LEAK_WINDOW) planted = PERTURB_WINDOW;
        else if (leak == LEAK_FPR) planted = PERTURB_FPR;
        else if (leak == LEAK_FPSCR) planted = PERTURB_FPSCR;
        else if (leak == LEAK_MSR) planted = PERTURB_MSR;
    }
    if (planted) ++leaks_planted;
    const struct digest after = take_bounded(m, planted);
    if (after.bounded != before.bounded || after.ticks != before.ticks) report("bounded-digest", index, word, planted);
    const int sampled = (refused + faulted) % FULL_STRIDE == 0;
    if (p.stop == GC_UNSUPPORTED) ++refused; else ++faulted;
    if (sampled) {
        /* All 24 MiB, streamed, against the state before the word: zeros plus the image (prologue instructions
         * write no memory), so the comparison needs no second load. */
        const int planted_ram = leak == LEAK_RAM && leaks_planted == 0;
        if (planted_ram) ++leaks_planted;
        if (!full_unchanged(m, code, n + 1, planted_ram)) report("full-ram", index, word, planted_ram);
        ++samples;
    }
}

/* ---- partition and recheck ---------------------------------------------------------------------------- */

struct final_state { struct digest d; uint64_t full; uint32_t pc, instruction; unsigned retired; gc_stop stop; };

/* Run a program (the last word must be a refusal) to its terminal stop with the given budget. */
static struct final_state run_budget(gc_machine *m, const uint32_t *code, size_t count, uint32_t budget, int full) {
    load_image(m, code, count);
    struct final_state f;
    memset(&f, 0, sizeof(f));
    gc_progress p;
    do {
        CHECK(gc_advance(m, budget, &p) == GC_OK);
        f.retired += p.retired;
    } while (p.stop == GC_BUDGET_EXHAUSTED);
    f.stop = p.stop;
    f.pc = p.pc;
    f.instruction = p.instruction;
    f.d = take_bounded(m, 0);
    f.full = full ? take_full(m, 0) : 0;
    return f;
}

static int same(const struct final_state *a, const struct final_state *b) {
    return a->d.bounded == b->d.bounded && a->d.ticks == b->d.ticks && a->full == b->full && a->pc == b->pc &&
           a->instruction == b->instruction && a->retired == b->retired && a->stop == b->stop;
}

static uint32_t dform(unsigned op, unsigned rt, unsigned ra, int d) {
    return (uint32_t)op << 26 | rt << 21 | ra << 16 | ((uint32_t)d & 0xffffu);
}

static uint32_t straight_word(void) {
    const unsigned rt = 3 + rng() % 8u, ra = 3 + rng() % 8u, rb = 3 + rng() % 8u;
    const int offset = (int)(rng() % 0x1fu) * 4;
    switch (rng() % 10u) {
    case 0: return dform(14, rt, ra, (int)(rng() & 0x7fffu) - 0x4000);                   /* addi */
    case 1: return UINT32_C(0x7c000214) | rt << 21 | ra << 16 | rb << 11;               /* add */
    case 2: return dform(24, rt, ra, (int)(rng() & 0xffffu));                           /* ori */
    case 3: return UINT32_C(0x7c000278) | rt << 21 | ra << 16 | rb << 11;               /* xor */
    case 4: return UINT32_C(0x54000000) | rt << 21 | ra << 16 | (rng() & 0x1fu) << 11 | (rng() & 0x3ffu) << 1; /* rlwinm */
    case 5: return dform(36, rt, 30, offset);                                           /* stw rt,off(r30) */
    case 6: return dform(32, rt, 30, offset);                                           /* lwz */
    case 7: return dform(38, rt, 30, offset + 1);                                       /* stb */
    case 8: return dform(40, rt, 30, offset + 2);                                       /* lhz */
    default: return dform(11, (rng() & 7u) << 2, ra, (int)(rng() & 0x7fffu));           /* cmpi crfD,0,rA,imm */
    }
}

static unsigned partition_set(gc_machine *m) {
    static const uint32_t budgets[3] = {1u, 3u, 4096u};
    unsigned cases = 0;
    for (unsigned program = 0; program < PARTITION_PROGRAMS; ++program) {
        uint32_t code[MAX_CODE];
        size_t n = load32(code, 0, 30, UINT32_C(0x80100000));
        for (unsigned r = 3; r < 11; ++r) n = load32(code, n, r, rng());
        for (unsigned i = 0; i < PARTITION_LENGTH; ++i) {
            code[n++] = straight_word();
        }
        code[n++] = 0; /* the all-zero word is refused: the terminal stop of every run */
        const int full = program % 16u == 0; /* the programs write only inside the second window; four take the full digest */
        const struct final_state first = run_budget(m, code, n, budgets[0], full);
        CHECK(first.retired == n - 1 && first.stop == GC_UNSUPPORTED);
        for (unsigned b = 1; b < 3; ++b) {
            const struct final_state other = run_budget(m, code, n, budgets[b], full);
            if (!same(&first, &other)) report("partition", program, code[n - 2], 0);
            ++cases;
        }
        ++cases; /* the budget-1 run itself is the reference and counts as a case */
    }
    return cases;
}

static unsigned recheck_set(gc_machine *m) {
    static const uint32_t stores[RECHECKS] = {
        UINT32_C(0x90a60000), UINT32_C(0x94a60000), UINT32_C(0x7ca0312e),
        UINT32_C(0x7ca6396e), UINT32_C(0x7ca0352c), UINT32_C(0xbfe60000),
    };
    unsigned cases = 0;
    for (unsigned i = 0; i < RECHECKS; ++i) {
        uint32_t code[MAX_CODE];
        size_t n = load32(code, 0, 5, 1u);
        n = load32(code, n, 6, UINT32_C(0xcc006c00));
        n = load32(code, n, 7, 0u);
        n = load32(code, n, 31, 1u);
        code[n++] = stores[i];
        code[n++] = dform(14, 8, 0, 7); /* addi 8,0,7 */
        code[n++] = dform(14, 9, 8, 1); /* addi 9,8,1 */
        code[n++] = 0;
        const struct final_state one = run_budget(m, code, n, 1u, 1);
        const struct final_state big = run_budget(m, code, n, 4096u, 1);
        CHECK(one.retired == n - 1 && one.stop == GC_UNSUPPORTED); /* the store retired: nothing stopped before the end */
        if (!same(&one, &big)) report("recheck", i, stores[i], 0);
        ++cases;
    }
    return cases;
}

int main(int argc, char **argv) {
    CHECK(argc >= 2);
    for (int i = 2; i < argc; ++i) {
        if (!strcmp(argv[i], "--wrong-leak") || !strcmp(argv[i], "--wrong-leak=window")) leak = LEAK_WINDOW;
        else if (!strcmp(argv[i], "--wrong-leak=ram")) leak = LEAK_RAM;
        else if (!strcmp(argv[i], "--wrong-leak=fpr")) leak = LEAK_FPR;
        else if (!strcmp(argv[i], "--wrong-leak=fpscr")) leak = LEAK_FPSCR;
        else if (!strcmp(argv[i], "--wrong-leak=msr")) leak = LEAK_MSR;
        else if (!strcmp(argv[i], "--profile") && i + 1 < argc) {
            CHECK(!strcmp(argv[++i], "8"));
            profile8 = 1;
        } else { fprintf(stderr, "CPU_FUZZ_FAIL unknown argument %s\n", argv[i]); return 1; }
    }
    read_corpus(argv[1]);

    uint32_t first[2] = {UINT32_C(0x60000000), UINT32_C(0x60000000)};
    static uint8_t bytes[IMAGE_BYTES];
    const size_t size = build_image(bytes, first, 2);
    gc_machine *m = NULL;
    const gc_profile_id profile_id = profile8 ? GC_PROFILE_HOMEBREW_FPU : GC_PROFILE_HOMEBREW_CPU;
    const gc_create_options options = {sizeof(options), 0, profile_id, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&options, bytes, size, &m) == GC_OK);
    uint32_t caps = 0;
    CHECK(gc_query_capabilities(m, &caps) == GC_OK);
    fpu_digest = (caps & GC_CAP_FPU) != 0;
    if (leak == LEAK_FPR || leak == LEAK_FPSCR || leak == LEAK_MSR) CHECK(fpu_digest);
    gc_guest_time t;
    t.struct_size = sizeof(t);
    CHECK(gc_read_guest_time(m, &t) == GC_OK && t.ticks_per_retired == 3u);

    for (unsigned i = 0; i < FUZZ_WORDS; ++i) {
        const uint32_t base = corpus[rng() % corpus_count];
        fuzz_word(m, i, base ^ (UINT32_C(1) << (rng() & 31u)));
    }
    const unsigned partitions = partition_set(m);
    const unsigned rechecks = recheck_set(m);
    gc_destroy(m);

    if (leak != LEAK_NONE) {
        if (leaks_planted != 1 || leaks_detected != 1) {
            fprintf(stderr, "CPU_FUZZ_FAIL planted leak not caught exactly once (planted=%u detected=%u)\n",
                    leaks_planted, leaks_detected);
            return 1;
        }
        const char *kind = leak == LEAK_RAM ? "ram" : leak == LEAK_WINDOW ? "window" :
                           leak == LEAK_FPR ? "fpr" : leak == LEAK_FPSCR ? "fpscr" : "msr";
        fprintf(stderr, "EXPECTED_CPU_FUZZ_WRONG_LEAK kind=%s\n", kind);
        return 42;
    }
    const unsigned faulted_total = faulted;
    if (refused < FLOOR_REFUSED || faulted_total < FLOOR_FAULTED || retired < FLOOR_RETIRED ||
        memory_forms < FLOOR_MEMORY || samples < FLOOR_SAMPLES || partitions != 192u || rechecks != RECHECKS ||
        compared != FUZZ_WORDS) {
        fprintf(stderr, "CPU_FUZZ_FAIL below a floor: refused=%u/%u faulted=%u/%u retired=%u/%u memory=%u/%u "
                        "samples=%u/%u partitions=%u/192 rechecks=%u/%u compared=%u/%u\n",
                refused, FLOOR_REFUSED, faulted_total, FLOOR_FAULTED, retired, FLOOR_RETIRED, memory_forms,
                FLOOR_MEMORY, samples, FLOOR_SAMPLES, partitions, rechecks, RECHECKS, compared, FUZZ_WORDS);
        return 1;
    }
    printf("CPU_FUZZ_PASS words=%u refused=%u faulted=%u retired=%u memory_forms=%u partitions=%u rechecks=%u "
           "full_ram_samples=%u\n", compared, refused, faulted_total, retired, memory_forms, partitions, rechecks,
           samples);
    /* The gate's case report; the counts are what ran, never larger. */
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[{\"name\":\"cpu_fuzz_words\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"cpu_fuzz_partitions\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"cpu_fuzz_rechecks\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"cpu_fuzz_full_ram\",\"checks\":%u,\"status\":\"passed\"}]}\n",
           ndebug, compared, partitions, rechecks, samples);
    return 0;
}
