/* homebrew-fpu-1 (profile 8) scalar floating-point tracer and state tests.
 *
 * usage: fpu_api <inventory.tsv> <vectors.txt> <known-answers.txt>
 *                [--only forms] [--class classes] [--wrong-result[=field]]
 *
 * The Phase-50 tracer runs one default-state fadds through gc_advance on profile 8, proves the same word is
 * refused on profile 7, and the inspector, the private seam, the handler round trip and the MSR[FP] policy. The
 * public API has no register or memory writes, so the starting state is built by guest instructions before the
 * instruction under test and by DOL data sections; the FPR/FPSCR/MSR state the public API cannot write is set by
 * the private allocation-test seam. It is read back and checked in full before the instruction runs.
 *
 * The eight single-precision load/store classes (lfs, lfsu, stfs, stfsu, lfsx, lfsux, stfsx, stfsux), the
 * single add/sub/mul/div arithmetic classes (fadds, fsubs, fmuls, fdivs), the single fused multiply-add
 * classes (fmadds, fmsubs, fnmadds, fnmsubs), the move/select classes (fsel, fneg, fabs, fnabs, fmr,
 * frsp), the conversion/compare classes (fctiw, fctiwz, fcmpo, fcmpu, mcrfs) and the FPSCR-move classes
 * (mffs, mtfsf, mtfsfi, mtfsb0, mtfsb1) run every frozen vector and known answer through the seam. The
 * fixed policy cases prove that each enable bit with a condition refuses with no mutation, that a
 * pre-existing FEX refuses even an exact operation, and that an FPSCR move writing an enabled exception
 * still retires with FEX set.
 * --only and --class (comma lists) narrow the run; the class is
 * the form id before the slash of a case id. --wrong-result corrupts one field of the expected result of the
 * first selected retiring case and exits 42 when exactly that field's difference is reported. The field is one of
 * fpr (the default), fpscr, msr and stop (the expected stop reason of the first selected case, a refusal
 * included), so each compared field class has its own control. */
#include <gamecubicle/gamecubicle.h>
#include "test_fpu.h"
#include "test_int.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TEST_PC UINT32_C(0x80010000)
#define VEC_EXT UINT32_C(0x80000500)
#define FPU_WINDOW UINT32_C(0x80100000)
#define FPU_WINDOW_BYTES 4096u
#define MAX_LINE 1024u
#define MAX_FORMS 512u
#define MAX_MEM 8u
#define MAX_MEM_BYTES 128u
#define MAX_DATA 11u
#define MAX_PROLOGUE 96u
#define IMAGE_BYTES (256u + 4u * (MAX_PROLOGUE + 4u) + MAX_DATA * MAX_MEM_BYTES)

enum { DIFF_PRE = 1, DIFF_PROGRESS = 2, DIFF_GPR = 4, DIFF_CR = 8, DIFF_LR = 16, DIFF_CTR = 32,
       DIFF_XER = 64, DIFF_FPR = 128, DIFF_FPSCR = 256, DIFF_MSR = 512, DIFF_MEMORY = 1024,
       DIFF_RAM = 2048 };

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FPU_API_FAIL line=%d: %s\n", __LINE__, #x); exit(1); } } while (0)

struct mem { uint32_t address; unsigned size; uint8_t bytes[MAX_MEM_BYTES]; };
struct state {
    uint32_t gpr[32], cr, xer, lr, ctr, pc, msr;
    uint64_t fpr[32];
    uint32_t fpscr;
    unsigned mems;
    struct mem mem[MAX_MEM];
};
struct vcase { char id[48]; uint32_t word; gc_stop stop; struct state in, out; };
struct image { uint8_t bytes[IMAGE_BYTES]; size_t size, words; uint32_t entry; };
struct form { char name[32]; int admit, refuse, executed, scanned; };

/* The forms this plan executes: the eight single loads/stores, the single add/sub/mul/div arithmetic, the
 * four single fused multiply-add forms and the move/select forms. */
static const char *supported_names[] = {"lfs", "lfsu", "stfs", "stfsu", "lfsx", "lfsux", "stfsx", "stfsux",
                                        "fadds", "fsubs", "fmuls", "fdivs",
                                        "fmadds", "fmsubs", "fnmadds", "fnmsubs",
                                        "fsel", "fneg", "fabs", "fnabs", "fmr", "frsp",
                                        "fctiw", "fctiwz", "fcmpo", "fcmpu", "mcrfs",
                                        "mffs", "mtfsf", "mtfsfi", "mtfsb0", "mtfsb1"};

static struct form forms[MAX_FORMS];
static unsigned form_count;
static const char *only_list, *class_list;
static int wrong_result, wrong_stop;
static unsigned wrong_diff;
static uint8_t *ram_actual, *ram_expected;

/* ---- parsing ------------------------------------------------------------------------------------------ */

static int read_line(FILE *f, char *line) {
    if (!fgets(line, MAX_LINE, f)) { CHECK(!ferror(f)); return 0; }
    const size_t n = strlen(line);
    CHECK(n && line[n - 1] == '\n');
    line[n - 1] = 0;
    return 1;
}

static uint32_t hex32(const char *text) {
    char *end;
    CHECK(strlen(text) == 8 && strspn(text, "0123456789abcdefABCDEF") == 8);
    const unsigned long v = strtoul(text, &end, 16);
    CHECK(!*end);
    return (uint32_t)v;
}

static uint64_t hex64(const char *text) {
    char *end;
    CHECK(strlen(text) == 16 && strspn(text, "0123456789abcdefABCDEF") == 16);
    const unsigned long long v = strtoull(text, &end, 16);
    CHECK(!*end);
    return (uint64_t)v;
}

static unsigned nibble(char c) {
    if (c >= '0' && c <= '9') return (unsigned)(c - '0');
    CHECK(c >= 'a' && c <= 'f');
    return (unsigned)(c - 'a') + 10u;
}

/* One key=value of an in: or out: list. */
static void apply(struct state *s, const char *key, const char *value, int out) {
    if (key[0] == 'm' && key[1] == '@') {
        CHECK(s->mems < MAX_MEM);
        struct mem *m = &s->mem[s->mems++];
        m->address = hex32(key + 2);
        const size_t n = strlen(value);
        CHECK(n && !(n & 1u) && n / 2 <= MAX_MEM_BYTES);
        m->size = (unsigned)(n / 2);
        for (unsigned i = 0; i < m->size; ++i)
            m->bytes[i] = (uint8_t)(nibble(value[2 * i]) << 4 | nibble(value[2 * i + 1]));
        return;
    }
    if (key[0] == 'f' && key[1] >= '0' && key[1] <= '9') {
        char *end;
        const unsigned long reg = strtoul(key + 1, &end, 10);
        CHECK(!*end && reg < 32);
        s->fpr[reg] = hex64(value);
        return;
    }
    if (!strcmp(key, "fpscr")) { s->fpscr = hex32(value); return; }
    if (!strcmp(key, "msr")) { s->msr = hex32(value); return; }
    const uint32_t v = hex32(value);
    if (!strcmp(key, "cr")) s->cr = v;
    else if (!strcmp(key, "xer")) s->xer = v;
    else if (!strcmp(key, "lr")) s->lr = v;
    else if (!strcmp(key, "ctr")) s->ctr = v;
    else if (out && !strcmp(key, "pc")) s->pc = v;
    else {
        char *end;
        CHECK(key[0] == 'r' && key[1] >= '0' && key[1] <= '9');
        const unsigned long reg = strtoul(key + 1, &end, 10);
        CHECK(!*end && reg < 32);
        s->gpr[reg] = v;
    }
}

static void parse_list(struct vcase *c, char *list, int out) {
    struct state *s = out ? &c->out : &c->in;
    int first = 1;
    if (!out && !strcmp(list, "-")) return;
    for (char *item = list, *next; item; item = next, first = 0) {
        next = strchr(item, ',');
        if (next) *next++ = 0;
        char *equals = strchr(item, '=');
        CHECK(equals);
        *equals++ = 0;
        if (out && first) {
            CHECK(!strcmp(item, "stop"));
            if (!strcmp(equals, "GC_BUDGET_EXHAUSTED")) c->stop = GC_BUDGET_EXHAUSTED;
            else if (!strcmp(equals, "GC_UNSUPPORTED")) c->stop = GC_UNSUPPORTED;
            else { CHECK(!strcmp(equals, "GC_MEMORY_FAULT")); c->stop = GC_MEMORY_FAULT; }
        } else apply(s, item, equals, out);
    }
}

static void parse_case(char *line, int known, struct vcase *c) {
    char *field[10];
    unsigned fields = 0;
    for (char *f = strtok(line, " "); f; f = strtok(NULL, " ")) { CHECK(fields < 10); field[fields++] = f; }
    memset(c, 0, sizeof(*c));
    c->in.msr = c->out.msr = UINT32_C(0x00002000); /* the FPU vector default */
    char *out = NULL;
    for (unsigned i = 0; i < fields; ++i) {
        char *f = field[i];
        if (!strncmp(f, "case=", 5)) { CHECK(strlen(f + 5) < sizeof(c->id)); strcpy(c->id, f + 5); }
        else if (!strncmp(f, "word=", 5)) c->word = hex32(f + 5);
        else if (!strncmp(f, "label=", 6)) continue;
        else if (!strncmp(f, "in:", 3)) parse_list(c, f + 3, 0);
        else if (!strncmp(f, "out:", 4)) out = f + 4;
        else if (!strncmp(f, "origin=", 7)) continue;
        else if (known && (!strncmp(f, "cite=", 5) || !strncmp(f, "edge=", 5))) continue;
        else { fprintf(stderr, "FPU_API_FAIL unknown field %s\n", f); exit(1); }
    }
    c->out = c->in;
    c->out.pc = TEST_PC;
    c->out.mems = 0;
    CHECK(out);
    parse_list(c, out, 1);
}

/* Parses every case of one oracle file and counts it. Execution is in run_file. */
static unsigned parse_file(const char *path, int known) {
    char line[MAX_LINE];
    unsigned count = 0;
    static struct vcase c;
    FILE *f = fopen(path, "r");
    CHECK(f);
    while (read_line(f, line)) {
        if (line[0] == '#' || !line[0]) continue;
        parse_case(line, known, &c);
        ++count;
    }
    CHECK(!fclose(f) && count);
    return count;
}

/* The FPU inventory: form id and disposition. The load/store forms must be admitted; the refusal surface is
 * exercised by the vectors and known answers themselves. */
static void load_inventory(const char *path) {
    char line[MAX_LINE];
    FILE *f = fopen(path, "r");
    CHECK(f);
    while (read_line(f, line)) {
        if (line[0] == '#' || !line[0] || !strncmp(line, "form_id\t", 8)) continue;
        char *name = strtok(line, "\t");
        char *disp = strtok(NULL, "\t");
        CHECK(name && disp && form_count < MAX_FORMS);
        struct form *row = &forms[form_count++];
        CHECK(strlen(name) < sizeof(row->name));
        strcpy(row->name, name);
        row->admit = !strcmp(disp, "admit");
        row->refuse = !strcmp(disp, "refuse");
        CHECK(row->admit || row->refuse);
    }
    CHECK(!fclose(f) && form_count);
}

static struct form *find_form_name(const char *name) {
    for (unsigned i = 0; i < form_count; ++i)
        if (!strcmp(forms[i].name, name)) return &forms[i];
    return NULL;
}

static struct form *find_form(const char *id) {
    const char *slash = strrchr(id, '/');
    CHECK(slash);
    const size_t n = (size_t)(slash - id);
    for (unsigned i = 0; i < form_count; ++i)
        if (strlen(forms[i].name) == n && !memcmp(forms[i].name, id, n)) return &forms[i];
    fprintf(stderr, "FPU_API_FAIL unknown form in case %s\n", id);
    exit(1);
}

/* ---- image -------------------------------------------------------------------------------------------- */

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

static size_t load32(uint32_t *w, size_t n, unsigned reg, uint32_t value) {
    w[n++] = UINT32_C(0x3c000000) | reg << 21 | value >> 16;                 /* lis */
    w[n++] = UINT32_C(0x60000000) | reg << 21 | reg << 16 | (value & 0xffffu); /* ori */
    return n;
}

/* XER, CR, LR and CTR go through r31, then the GPRs with r31 last; only nonzero values are written. */
static size_t prologue(uint32_t *w, const struct state *in) {
    static const uint32_t move[4] = {
        UINT32_C(0x7fe103a6), /* mtxer 31 */
        UINT32_C(0x7feff120), /* mtcrf 0xff,31 */
        UINT32_C(0x7fe803a6), /* mtlr 31 */
        UINT32_C(0x7fe903a6), /* mtctr 31 */
    };
    const uint32_t value[4] = {in->xer, in->cr, in->lr, in->ctr};
    size_t n = 0;
    int scratch = 0;
    for (unsigned i = 0; i < 4; ++i)
        if (value[i]) { n = load32(w, n, 31, value[i]); w[n++] = move[i]; scratch = 1; }
    for (unsigned reg = 0; reg < 31; ++reg)
        if (in->gpr[reg]) n = load32(w, n, reg, in->gpr[reg]);
    if (in->gpr[31] || scratch) n = load32(w, n, 31, in->gpr[31]);
    return n;
}

/* A DOL with one text section ending just past TEST_PC and one data section per input memory entry. */
static void build_image(struct image *im, const uint32_t *words, size_t count, const struct state *in) {
    memset(im->bytes, 0, sizeof(im->bytes));
    im->words = count;
    im->entry = TEST_PC - 4u * (uint32_t)(count - 1);
    for (size_t i = 0; i < count; ++i) put(im->bytes + 256 + 4 * i, words[i]);
    put(im->bytes, 256);
    put(im->bytes + 0x48, im->entry);
    put(im->bytes + 0x90, (uint32_t)count * 4);
    put(im->bytes + 0xe0, im->entry);
    im->size = 256 + 4 * count;
    CHECK(in->mems <= MAX_DATA);
    for (unsigned i = 0; i < in->mems; ++i) {
        const unsigned slot = 7 + i;
        put(im->bytes + 4 * slot, (uint32_t)im->size);
        put(im->bytes + 0x48 + 4 * slot, in->mem[i].address);
        put(im->bytes + 0x90 + 4 * slot, in->mem[i].size);
        memcpy(im->bytes + im->size, in->mem[i].bytes, in->mem[i].size);
        im->size += in->mem[i].size;
    }
}

/* A DOL with the main words at the entry and a handler text section at `vector`. */
static void build_handler_image(struct image *im, const uint32_t *words, size_t count,
                                const uint32_t *handler, size_t handler_count, uint32_t vector,
                                const struct state *in) {
    memset(im->bytes, 0, sizeof(im->bytes));
    im->entry = TEST_PC - 4u * (uint32_t)(count - 1u);
    im->words = count;
    for (size_t i = 0; i < count; ++i) put(im->bytes + 256 + 4 * i, words[i]);
    for (size_t i = 0; i < handler_count; ++i) put(im->bytes + 256 + 4 * count + 4 * i, handler[i]);
    put(im->bytes, 256);
    put(im->bytes + 0x48, im->entry);
    put(im->bytes + 0x90, (uint32_t)count * 4);
    put(im->bytes + 0x04, 256 + (uint32_t)count * 4);
    put(im->bytes + 0x4c, vector);
    put(im->bytes + 0x94, (uint32_t)handler_count * 4);
    put(im->bytes + 0xe0, im->entry);
    im->size = 256 + 4 * (count + handler_count);
    CHECK(in->mems == 0);
}

/* ---- inspection --------------------------------------------------------------------------------------- */

struct observed {
    gc_registers r;
    gc_control_registers lr;
    gc_count_registers ctr;
    gc_fixed_point_registers x;
    gc_float_registers f;
    gc_interrupt_state i;
};

static struct observed observe(const gc_machine *m, int fpu) {
    struct observed o;
    memset(&o, 0, sizeof(o));
    CHECK(gc_read_registers(m, &o.r) == GC_OK && gc_read_control_registers(m, &o.lr) == GC_OK &&
          gc_read_count_registers(m, &o.ctr) == GC_OK && gc_read_fixed_point_registers(m, &o.x) == GC_OK);
    if (fpu) {
        o.f.struct_size = (uint32_t)sizeof(o.f);
        CHECK(gc_read_float_registers(m, &o.f) == GC_OK);
    }
    o.i.struct_size = (uint32_t)sizeof(o.i);
    CHECK(gc_read_interrupt_state(m, &o.i) == GC_OK);
    return o;
}

static unsigned compare_registers(const struct observed *o, const struct state *s, int fpu) {
    unsigned diff = 0;
    for (unsigned i = 0; i < 32; ++i) if (o->r.gpr[i] != s->gpr[i]) diff |= DIFF_GPR;
    if (o->r.cr != s->cr) diff |= DIFF_CR;
    if (o->lr.lr != s->lr) diff |= DIFF_LR;
    if (o->ctr.ctr != s->ctr) diff |= DIFF_CTR;
    if (o->x.xer != s->xer) diff |= DIFF_XER;
    if (o->r.pc != s->pc) diff |= DIFF_PROGRESS;
    if (fpu) {
        for (unsigned i = 0; i < 32; ++i) if (o->f.fpr[i] != s->fpr[i]) diff |= DIFF_FPR;
        if (o->f.fpscr != s->fpscr) diff |= DIFF_FPSCR;
    }
    if (o->i.msr != s->msr) diff |= DIFF_MSR;
    return diff;
}

static void overlay(uint8_t *window, uint32_t base, const struct state *s) {
    for (unsigned i = 0; i < s->mems; ++i)
        if (s->mem[i].address - base < FPU_WINDOW_BYTES)
            memcpy(window + (s->mem[i].address - base), s->mem[i].bytes, s->mem[i].size);
}

/* One window covering every load/store vector address: zeros, overlaid with the input entries and then, after
 * the step, the output entries. It proves a load or a refusal leaves the input memory untouched and a store
 * writes exactly its bytes. */
static unsigned compare_window(const gc_machine *m, const struct state *in, const struct state *out) {
    uint8_t expected[FPU_WINDOW_BYTES] = {0}, actual[FPU_WINDOW_BYTES];
    overlay(expected, FPU_WINDOW, in);
    if (out) overlay(expected, FPU_WINDOW, out);
    CHECK(gc_read_memory(m, FPU_WINDOW, actual, sizeof(actual)) == GC_OK);
    return memcmp(expected, actual, sizeof(actual)) ? DIFF_MEMORY : 0;
}

/* All of RAM against the loaded image and the input memory (for a word that must change nothing). */
static unsigned compare_ram(const gc_machine *m, const struct image *im, const struct state *in) {
    CHECK(gc_read_memory(m, GC_HOMEBREW_RAM_BASE, ram_actual, GC_HOMEBREW_RAM_SIZE) == GC_OK);
    memcpy(ram_expected + (im->entry - GC_HOMEBREW_RAM_BASE), im->bytes + 256, 4 * im->words);
    for (unsigned i = 0; i < in->mems; ++i)
        memcpy(ram_expected + (in->mem[i].address - GC_HOMEBREW_RAM_BASE), in->mem[i].bytes, in->mem[i].size);
    const int differs = memcmp(ram_actual, ram_expected, GC_HOMEBREW_RAM_SIZE);
    memset(ram_expected + (im->entry - GC_HOMEBREW_RAM_BASE), 0, 4 * im->words);
    for (unsigned i = 0; i < in->mems; ++i)
        memset(ram_expected + (in->mem[i].address - GC_HOMEBREW_RAM_BASE), 0, in->mem[i].size);
    return differs ? DIFF_RAM : 0;
}

/* ---- one case ----------------------------------------------------------------------------------------- */

static unsigned run_case(gc_machine *m, const struct vcase *c, int fpu, int full_ram) {
    static struct image im;
    uint32_t words[MAX_PROLOGUE + 1u];
    const size_t n = prologue(words, &c->in);
    CHECK(n <= MAX_PROLOGUE);
    words[n] = c->word;
    build_image(&im, words, n + 1, &c->in);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, im.bytes, im.size) == GC_OK);

    gc_progress p;
    CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK);

    /* The private seam supplies the FPR/FPSCR/MSR state the public API cannot write. It exists only for the
     * floating-point profile; profile 7 refuses it, so it is applied only there. */
    if (fpu) {
        gc_float_registers regs;
        regs.struct_size = (uint32_t)sizeof(regs);
        memcpy(regs.fpr, c->in.fpr, sizeof(regs.fpr));
        regs.fpscr = c->in.fpscr;
        CHECK(gc_test_fpu_set(m, &regs, c->in.msr) == 1);
    }

    struct state before = c->in;
    before.pc = TEST_PC;
    struct observed o = observe(m, fpu);
    if (p.stop != GC_BUDGET_EXHAUSTED || p.retired != n || compare_registers(&o, &before, fpu) ||
        compare_window(m, &c->in, NULL))
        return DIFF_PRE;

    gc_guest_time t0;
    t0.struct_size = (uint32_t)sizeof(t0);
    CHECK(gc_read_guest_time(m, &t0) == GC_OK);

    CHECK(gc_advance(m, 1, &p) == GC_OK);

    gc_guest_time t1;
    t1.struct_size = (uint32_t)sizeof(t1);
    CHECK(gc_read_guest_time(m, &t1) == GC_OK);

    const int retired = c->stop == GC_BUDGET_EXHAUSTED;
    o = observe(m, fpu);
    unsigned diff = compare_registers(&o, &c->out, fpu);
    if (p.stop != c->stop || p.retired != (retired ? 1u : 0u) || p.pc != c->out.pc ||
        p.instruction != (retired ? 0u : c->word))
        diff |= DIFF_PROGRESS;
    /* A refused or faulting word adds no model time; a retired one adds exactly one retirement. */
    if (t1.ticks != t0.ticks + (retired ? t0.ticks_per_retired : 0u)) diff |= DIFF_PROGRESS;
    diff |= compare_window(m, &c->in, &c->out);
    if (full_ram) diff |= compare_ram(m, &im, &c->in);
    return diff;
}

static int listed(const char *list, const char *name) {
    const size_t n = strlen(name);
    for (const char *at = list; at;) {
        const char *comma = strchr(at, ',');
        const size_t length = comma ? (size_t)(comma - at) : strlen(at);
        if (length == n && !memcmp(at, name, n)) return 1;
        at = comma ? comma + 1 : NULL;
    }
    return 0;
}

static int is_supported_form(const char *name) {
    for (unsigned i = 0; i < sizeof(supported_names) / sizeof(supported_names[0]); ++i)
        if (!strcmp(supported_names[i], name)) return 1;
    return 0;
}

static int selected(const char *id, const char *form_name) {
    if (!only_list && !class_list) return is_supported_form(form_name);
    if (only_list && (listed(only_list, form_name) || listed(only_list, id))) return 1;
    return class_list && listed(class_list, form_name);
}

/* ---- cases -------------------------------------------------------------------------------------------- */

/* The tracer: one default-state fadds (frD=3, frA=4, frB=5). With every FPR at reset zero the exact sum is
 * +0, so the result register is unchanged and FPSCR receives only the zero class in FPRF. The model line is
 * stop=GC_BUDGET_EXHAUSTED,fpscr=00002000,pc=80010004. */
static const struct vcase tracer_case = {
    "fadds_zero", UINT32_C(0xec64282a), GC_BUDGET_EXHAUSTED,
    {{0}, 0, 0, 0, 0, TEST_PC, UINT32_C(0x00002000), {0}, 0, 0, {0}},
    {{0}, 0, 0, 0, 0, TEST_PC + 4u, UINT32_C(0x00002000), {0}, UINT32_C(0x00002000), 0, {0}},
};

/* The same word on homebrew-cpu-1: refused with no state change and the word reported. */
static const struct vcase profile7_case = {
    "fadds_profile7_refused", UINT32_C(0xec64282a), GC_UNSUPPORTED,
    {{0}, 0, 0, 0, 0, TEST_PC, 0, {0}, 0, 0, {0}},
    {{0}, 0, 0, 0, 0, TEST_PC, 0, {0}, 0, 0, {0}},
};

/* A load/store word on homebrew-cpu-1: the constant fp flag is false, so it is refused before any address is
 * formed (an lfs at EA 0 would otherwise fault) and changes nothing. This proves the flag, not only MSR[FP]. */
static const struct vcase profile7_lfs_case = {
    "lfs_profile7_refused", UINT32_C(0xc0640000), GC_UNSUPPORTED,
    {{0}, 0, 0, 0, 0, TEST_PC, 0, {0}, 0, 0, {0}},
    {{0}, 0, 0, 0, 0, TEST_PC, 0, {0}, 0, 0, {0}},
};

static gc_machine *make_profile(gc_profile_id profile) {
    const uint32_t nop = UINT32_C(0x60000000);
    static struct image im;
    const struct state none = {0};
    build_image(&im, &nop, 1, &none);
    gc_machine *m = NULL;
    const gc_create_options o = {sizeof(o), 0, profile, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&o, im.bytes, im.size, &m) == GC_OK);
    return m;
}

static unsigned run_named(const char *name, gc_profile_id profile, const struct vcase *c, int fpu) {
    gc_machine *m = make_profile(profile);
    const unsigned diff = run_case(m, c, fpu, 0);
    gc_destroy(m);
    if (diff) {
        fprintf(stderr, "FPU_API_DIFF case=%s word=%08x diff=0x%x\n", name, (unsigned)c->word, diff);
        return 1;
    }
    return 0;
}

static int wanted(const char *name) { return !only_list || listed(only_list, name); }

/* ---- inspector, seam and load-zeroing cases ----------------------------------------------------------- */

static void poison_float(gc_float_registers *r) { memset(r, 0xA5, sizeof(*r)); }

static void inspector_cases(void) {
    CHECK(sizeof(gc_float_registers) == 264);
    CHECK(offsetof(gc_float_registers, struct_size) == 0 && offsetof(gc_float_registers, fpscr) == 4 &&
          offsetof(gc_float_registers, fpr) == 8);
    gc_machine *m = make_profile(GC_PROFILE_HOMEBREW_FPU);
    gc_machine *legacy = make_profile(GC_PROFILE_HOMEBREW_CPU);
    gc_float_registers r, ref;
    poison_float(&r); r.struct_size = (uint32_t)sizeof(r); ref = r;
    CHECK(gc_read_float_registers(NULL, &r) == GC_INVALID_ARGUMENT && !memcmp(&r, &ref, sizeof(r)));
    CHECK(gc_read_float_registers(m, NULL) == GC_INVALID_ARGUMENT);
    CHECK(gc_read_float_registers(NULL, NULL) == GC_INVALID_ARGUMENT);
    /* The capability answer comes before struct_size is read. */
    poison_float(&r); ref = r;
    CHECK(gc_read_float_registers(legacy, &r) == GC_UNSUPPORTED_CAPABILITY && !memcmp(&r, &ref, sizeof(r)));
    poison_float(&r); r.struct_size = (uint32_t)sizeof(r); ref = r;
    CHECK(gc_read_float_registers(legacy, &r) == GC_UNSUPPORTED_CAPABILITY && !memcmp(&r, &ref, sizeof(r)));
    /* Every size other than the exact one is invalid and leaves the output untouched. */
    {
        static const uint32_t bad[] = {0u, 1u, 263u, 265u, 528u, UINT32_MAX};
        for (size_t i = 0; i < sizeof(bad) / sizeof(bad[0]); ++i) {
            poison_float(&r); r.struct_size = bad[i]; ref = r;
            CHECK(gc_read_float_registers(m, &r) == GC_INVALID_ARGUMENT && !memcmp(&r, &ref, sizeof(r)));
        }
    }
    /* Success writes the whole struct; a second read is identical and the registers are unchanged. */
    gc_registers before, after;
    CHECK(gc_read_registers(m, &before) == GC_OK);
    r.struct_size = (uint32_t)sizeof(r);
    CHECK(gc_read_float_registers(m, &r) == GC_OK && r.struct_size == 264u);
    gc_float_registers again;
    again.struct_size = (uint32_t)sizeof(again);
    CHECK(gc_read_float_registers(m, &again) == GC_OK && !memcmp(&r, &again, sizeof(r)));
    CHECK(gc_read_registers(m, &after) == GC_OK && !memcmp(&before, &after, sizeof(before)));

    /* The seam refuses NULL, a short struct and a machine without the capability, changing nothing. */
    gc_float_registers seam;
    seam.struct_size = (uint32_t)sizeof(seam);
    for (unsigned i = 0; i < 32; ++i) seam.fpr[i] = UINT64_C(0x3ff0000000000000) + i;
    seam.fpscr = UINT32_C(0x00004000);
    CHECK(gc_test_fpu_set(NULL, &seam, UINT32_C(0x2000)) == 0);
    CHECK(gc_test_fpu_set(m, NULL, UINT32_C(0x2000)) == 0);
    gc_float_registers shortreg = seam;
    shortreg.struct_size = (uint32_t)sizeof(seam) - 1u;
    CHECK(gc_test_fpu_set(m, &shortreg, UINT32_C(0x2000)) == 0);
    CHECK(gc_test_fpu_set(legacy, &seam, UINT32_C(0x2000)) == 0);
    CHECK(gc_test_fpu_set(m, &seam, UINT32_C(0x2000)) == 1);
    gc_float_registers got;
    got.struct_size = (uint32_t)sizeof(got);
    CHECK(gc_read_float_registers(m, &got) == GC_OK);
    for (unsigned i = 0; i < 32; ++i) CHECK(got.fpr[i] == seam.fpr[i]);
    CHECK(got.fpscr == seam.fpscr);

    /* A successful load zeroes the FPRs and FPSCR even after the seam set nonzero state. */
    const uint32_t nop = UINT32_C(0x60000000);
    static struct image im;
    const struct state none = {0};
    build_image(&im, &nop, 1, &none);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, im.bytes, im.size) == GC_OK);
    got.struct_size = (uint32_t)sizeof(got);
    CHECK(gc_read_float_registers(m, &got) == GC_OK && got.fpscr == 0);
    for (unsigned i = 0; i < 32; ++i) CHECK(got.fpr[i] == 0);
    gc_destroy(legacy);
    gc_destroy(m);
}

/* ---- MSR[FP] policy and handler cases ---------------------------------------------------------------- */

/* A profile-8 main program sets MSR[EE|FP], raises the external line, and the handler at the external vector
 * executes fadds and rfi. f4 and f5 are set through the seam. The handler proves FP forms run after entry, the
 * entry preserves FP while clearing EE, and the rfi restores EE. */
static void handler_fadds(void) {
    static struct image im;
    static const uint32_t main_words[] = {UINT32_C(0x3c600000), UINT32_C(0x6063a000),
                                          UINT32_C(0x7c600124), UINT32_C(0x60000000)};
    static const uint32_t handler_words[] = {UINT32_C(0xec64282a), UINT32_C(0x4c000064)};
    const struct state none = {0};
    build_handler_image(&im, main_words, 4, handler_words, 2, VEC_EXT, &none);
    gc_machine *m = NULL;
    const gc_create_options o = {sizeof(o), 0, GC_PROFILE_HOMEBREW_FPU, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&o, im.bytes, im.size, &m) == GC_OK);
    gc_float_registers regs;
    memset(&regs, 0, sizeof(regs));
    regs.struct_size = (uint32_t)sizeof(regs);
    regs.fpr[4] = UINT64_C(0x3ff0000000000000);
    regs.fpr[5] = UINT64_C(0x4000000000000000);
    CHECK(gc_test_fpu_set(m, &regs, UINT32_C(0x00002000)) == 1);
    gc_progress p;
    CHECK(gc_advance(m, 3, &p) == GC_OK && p.retired == 3 && p.stop == GC_BUDGET_EXHAUSTED && p.pc == TEST_PC);
    gc_interrupt_state is;
    is.struct_size = (uint32_t)sizeof(is);
    CHECK(gc_read_interrupt_state(m, &is) == GC_OK && is.msr == UINT32_C(0x0000a000));
    CHECK(gc_test_int_set_line(m, 1) == 1);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 1 && p.stop == GC_BUDGET_EXHAUSTED &&
          p.pc == VEC_EXT + 4u);
    gc_float_registers got;
    got.struct_size = (uint32_t)sizeof(got);
    CHECK(gc_read_float_registers(m, &got) == GC_OK && got.fpr[3] == UINT64_C(0x4008000000000000) &&
          got.fpscr == UINT32_C(0x00004000));
    is.struct_size = (uint32_t)sizeof(is);
    CHECK(gc_read_interrupt_state(m, &is) == GC_OK && is.msr == UINT32_C(0x00002000)); /* FP kept, EE cleared */
    CHECK(gc_test_int_set_line(m, 0) == 1);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 1 && p.stop == GC_BUDGET_EXHAUSTED && p.pc == TEST_PC);
    is.struct_size = (uint32_t)sizeof(is);
    CHECK(gc_read_interrupt_state(m, &is) == GC_OK && is.msr == UINT32_C(0x0000a000)); /* rfi restored EE|FP */
    gc_destroy(m);
}

/* Profiles 4-7 still clear MSR[FP] on entry: a homebrew-int-1 guest sets EE|FP, enters, and FP is cleared. */
static void profile4_entry_clears_fp(void) {
    static struct image im;
    static const uint32_t main_words[] = {UINT32_C(0x3c600000), UINT32_C(0x6063a000),
                                          UINT32_C(0x7c600124), UINT32_C(0x60000000)};
    static const uint32_t handler_words[] = {UINT32_C(0x60000000), UINT32_C(0x4c000064)};
    const struct state none = {0};
    build_handler_image(&im, main_words, 4, handler_words, 2, VEC_EXT, &none);
    gc_machine *m = NULL;
    const gc_create_options o = {sizeof(o), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&o, im.bytes, im.size, &m) == GC_OK);
    gc_progress p;
    CHECK(gc_advance(m, 3, &p) == GC_OK && p.retired == 3 && p.stop == GC_BUDGET_EXHAUSTED && p.pc == TEST_PC);
    gc_interrupt_state is;
    is.struct_size = (uint32_t)sizeof(is);
    CHECK(gc_read_interrupt_state(m, &is) == GC_OK && is.msr == UINT32_C(0x0000a000));
    CHECK(gc_test_int_set_line(m, 1) == 1);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 1 && p.pc == VEC_EXT + 4u);
    is.struct_size = (uint32_t)sizeof(is);
    CHECK(gc_read_interrupt_state(m, &is) == GC_OK && is.msr == 0); /* FP and EE both cleared on entry */
    gc_destroy(m);
}

/* A guest mtmsr that clears FP, and a guest rfi whose SRR1 clears FP, are refused with no mutation. */
static void guest_clear_refusals(void) {
    static struct image im;
    const struct state none = {0};
    gc_progress p;
    gc_interrupt_state is;
    /* mtmsr r3 with r3 = EE only (FP clear). */
    static const uint32_t mtmsr_words[] = {UINT32_C(0x3c600000), UINT32_C(0x60638000),
                                           UINT32_C(0x7c600124)};
    build_image(&im, mtmsr_words, 3, &none);
    gc_machine *m = NULL;
    gc_create_options o = {sizeof(o), 0, GC_PROFILE_HOMEBREW_FPU, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&o, im.bytes, im.size, &m) == GC_OK);
    CHECK(gc_advance(m, 2, &p) == GC_OK && p.retired == 2 && p.pc == TEST_PC);
    is.struct_size = (uint32_t)sizeof(is);
    CHECK(gc_read_interrupt_state(m, &is) == GC_OK && is.msr == UINT32_C(0x00002000));
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 0 && p.stop == GC_UNSUPPORTED &&
          p.instruction == mtmsr_words[2] && p.pc == TEST_PC);
    is.struct_size = (uint32_t)sizeof(is);
    CHECK(gc_read_interrupt_state(m, &is) == GC_OK && is.msr == UINT32_C(0x00002000));
    gc_destroy(m);
    /* mtspr 27,r3 with r3 = 0 writes SRR1 without FP, then rfi refuses. */
    static const uint32_t rfi_words[] = {UINT32_C(0x3c600000), UINT32_C(0x60630000),
                                         UINT32_C(0x7c7b03a6), UINT32_C(0x4c000064)};
    build_image(&im, rfi_words, 4, &none);
    m = NULL;
    CHECK(gc_create_homebrew_ex(&o, im.bytes, im.size, &m) == GC_OK);
    CHECK(gc_advance(m, 3, &p) == GC_OK && p.retired == 3 && p.pc == TEST_PC);
    is.struct_size = (uint32_t)sizeof(is);
    CHECK(gc_read_interrupt_state(m, &is) == GC_OK && is.msr == UINT32_C(0x00002000) && is.srr1 == 0);
    CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 0 && p.stop == GC_UNSUPPORTED &&
          p.instruction == rfi_words[3] && p.pc == TEST_PC);
    is.struct_size = (uint32_t)sizeof(is);
    CHECK(gc_read_interrupt_state(m, &is) == GC_OK && is.msr == UINT32_C(0x00002000) && is.srr1 == 0);
    gc_destroy(m);
}

/* ---- enabled-exception policy and FPSCR-move cases --------------------------------------------------- */

static int policy_refusal(const char *name, uint32_t word, const struct state *in) {
    struct vcase c;
    memset(&c, 0, sizeof(c));
    snprintf(c.id, sizeof(c.id), "%s", name);
    c.word = word;
    c.stop = GC_UNSUPPORTED;
    c.in = *in;
    c.out = *in;
    c.out.pc = TEST_PC;
    return run_named(name, GC_PROFILE_HOMEBREW_FPU, &c, 1);
}

static int policy_retire(const char *name, uint32_t word, const struct state *in, const struct state *out) {
    struct vcase c;
    memset(&c, 0, sizeof(c));
    snprintf(c.id, sizeof(c.id), "%s", name);
    c.word = word;
    c.stop = GC_BUDGET_EXHAUSTED;
    c.in = *in;
    c.out = *out;
    return run_named(name, GC_PROFILE_HOMEBREW_FPU, &c, 1);
}

/* Every enable bit with a condition refuses with byte-identical state, a pre-existing FEX refuses even an exact
 * operation that raises nothing, and an FPSCR move that writes an enabled exception still retires with FEX set.
 * The exact operations are chosen so the only reason to refuse is the pre-existing FEX. */
static void enabled_exception_policy(void) {
    struct state in;
    const uint32_t fadds = UINT32_C(0xec64282a), fdivs = UINT32_C(0xec642824);
    const uint32_t fcmpo = UINT32_C(0xfc842840), fctiw = UINT32_C(0xfc60201c);
    int failures = 0;
    /* VE: an ordered compare of a quiet NaN raises VXVC. */
    memset(&in, 0, sizeof(in));
    in.msr = UINT32_C(0x00002000);
    in.fpscr = UINT32_C(0x00000080);
    in.fpr[4] = UINT64_C(0x7ff8000000000000);
    in.fpr[5] = UINT64_C(0x3ff0000000000000);
    failures += policy_refusal("enabled_ve_compare", fcmpo, &in);
    /* OE: the sum of two largest finite doubles overflows binary32. */
    memset(&in, 0, sizeof(in));
    in.msr = UINT32_C(0x00002000);
    in.fpscr = UINT32_C(0x00000040);
    in.fpr[4] = in.fpr[5] = UINT64_C(0x7fefffffffffffff);
    failures += policy_refusal("enabled_oe_overflow", fadds, &in);
    /* UE: 2**-150 rounds to zero in binary32 with an underflow. */
    memset(&in, 0, sizeof(in));
    in.msr = UINT32_C(0x00002000);
    in.fpscr = UINT32_C(0x00000020);
    in.fpr[4] = UINT64_C(0x3690000000000000);
    failures += policy_refusal("enabled_ue_underflow", fadds, &in);
    /* ZE: division by zero. */
    memset(&in, 0, sizeof(in));
    in.msr = UINT32_C(0x00002000);
    in.fpscr = UINT32_C(0x00000010);
    in.fpr[4] = UINT64_C(0x3ff0000000000000);
    failures += policy_refusal("enabled_ze_divzero", fdivs, &in);
    /* XE: an inexact conversion (0.5 is not an integer). */
    memset(&in, 0, sizeof(in));
    in.msr = UINT32_C(0x00002000);
    in.fpscr = UINT32_C(0x00000008);
    in.fpr[4] = UINT64_C(0x3fe0000000000000);
    failures += policy_refusal("enabled_xe_conversion", fctiw, &in);
    /* A pre-existing FEX refuses an exact arithmetic operation that raises no new condition. */
    memset(&in, 0, sizeof(in));
    in.msr = UINT32_C(0x00002000);
    in.fpscr = UINT32_C(0x01000080); /* VXSNAN and VE: the derived FEX is already set */
    in.fpr[4] = in.fpr[5] = UINT64_C(0x3ff0000000000000);
    failures += policy_refusal("preexisting_fex_exact_add", fadds, &in);
    /* A pre-existing FEX refuses an exact conversion that raises no new condition. */
    memset(&in, 0, sizeof(in));
    in.msr = UINT32_C(0x00002000);
    in.fpscr = UINT32_C(0x01000080);
    in.fpr[4] = UINT64_C(0x4014000000000000); /* 5.0 */
    failures += policy_refusal("preexisting_fex_exact_convert", fctiw, &in);
    /* mtfsb1 sets VXSNAN while VE is set: the move retires with FEX set. */
    memset(&in, 0, sizeof(in));
    in.msr = UINT32_C(0x00002000);
    in.fpscr = UINT32_C(0x00000080);
    {
        struct state out = in;
        out.fpscr = UINT32_C(0xe1000080);
        out.pc = TEST_PC + 4u;
        failures += policy_retire("mtfsb1_sets_enabled_exception", UINT32_C(0xfce0004c), &in, &out);
    }
    /* mtfsf writes VXSNAN and VE from frB: the move retires with FEX set. */
    memset(&in, 0, sizeof(in));
    in.msr = UINT32_C(0x00002000);
    in.fpr[4] = UINT64_C(0x0000000001000080);
    {
        struct state out = in;
        out.fpscr = UINT32_C(0xe1000080);
        out.pc = TEST_PC + 4u;
        failures += policy_retire("mtfsf_sets_enabled_exception", UINT32_C(0xfdfe258e), &in, &out);
    }
    CHECK(failures == 0);
}

/* ---- the model vector runner ------------------------------------------------------------------------- */

/* The --wrong-result controls: one corruption of the expected result per compared field class. */
static const struct { const char *field; unsigned diff; } wrong_fields[] = {
    {"fpr", DIFF_FPR}, {"fpscr", DIFF_FPSCR}, {"msr", DIFF_MSR}, {"stop", DIFF_PROGRESS},
};

static void corrupt(struct state *out) {
    if (wrong_diff == DIFF_FPR) out->fpr[3] ^= 1u;
    else if (wrong_diff == DIFF_FPSCR) out->fpscr ^= 1u;
    else { CHECK(wrong_diff == DIFF_MSR); out->msr ^= 1u; }
}

/* The implemented form encodings, decided from the word itself. The frozen vectors group a handful of unlisted
 * words under a form label; those words are not that form's encoding and the full emulator may execute them as
 * integer instructions, so the run filters on the decoded form rather than the case label (the Phase-50 50-02
 * decision). Reserved-field words (Rc, FRC, FRB) still decode to their form so the refusal case runs. */
static const char *decoded_form(uint32_t word) {
    const unsigned op = word >> 26;
    if (op == 48u) return "lfs";
    if (op == 49u) return "lfsu";
    if (op == 52u) return "stfs";
    if (op == 53u) return "stfsu";
    if (op == 31u) {
        const unsigned xo = (word >> 1) & 0x3ffu;
        if (xo == 535u) return "lfsx";
        if (xo == 567u) return "lfsux";
        if (xo == 663u) return "stfsx";
        if (xo == 695u) return "stfsux";
    }
    if (op == 59u) {
        const unsigned xo = (word >> 1) & 0x1fu;
        if (xo == 21u) return "fadds";
        if (xo == 20u) return "fsubs";
        if (xo == 25u) return "fmuls";
        if (xo == 18u) return "fdivs";
        if (xo == 29u) return "fmadds";
        if (xo == 28u) return "fmsubs";
        if (xo == 31u) return "fnmadds";
        if (xo == 30u) return "fnmsubs";
    }
    if (op == 63u) {
        /* fsel is the A-form (XO 23); the X-form moves, conversions, compares and FPSCR moves are the 10-bit
         * XO. A double A-form word is not a Phase-50 form. Reserved-field and Rc words keep their form so their
         * refusal case runs. */
        const unsigned xo5 = (word >> 1) & 0x1fu;
        if (xo5 == 23u) return "fsel";
        if (xo5 == 18u || xo5 == 20u || xo5 == 21u || xo5 == 25u || xo5 == 28u || xo5 == 29u || xo5 == 30u ||
            xo5 == 31u)
            return NULL;
        const unsigned xo = (word >> 1) & 0x3ffu;
        if (xo == 40u) return "fneg";
        if (xo == 264u) return "fabs";
        if (xo == 136u) return "fnabs";
        if (xo == 72u) return "fmr";
        if (xo == 12u) return "frsp";
        if (xo == 14u) return "fctiw";
        if (xo == 15u) return "fctiwz";
        if (xo == 0u) return "fcmpu";
        if (xo == 32u) return "fcmpo";
        if (xo == 64u) return "mcrfs";
        if (xo == 583u) return "mffs";
        if (xo == 711u) return "mtfsf";
        if (xo == 134u) return "mtfsfi";
        if (xo == 70u) return "mtfsb0";
        if (xo == 38u) return "mtfsb1";
    }
    return NULL;
}

/* Runs every selected line of one oracle file; returns the number of differing cases. */
static unsigned run_file(gc_machine *m, const char *path, int known, unsigned *admit, unsigned *refuse) {
    char line[MAX_LINE];
    unsigned failures = 0;
    static struct vcase c;
    FILE *f = fopen(path, "r");
    CHECK(f);
    while (read_line(f, line)) {
        if (line[0] == '#' || !line[0]) continue;
        parse_case(line, known, &c);
        struct form *form = find_form(c.id);
        if (!selected(c.id, form->name)) continue;
        const char *decoded = decoded_form(c.word);
        if (!decoded || strcmp(decoded, form->name)) continue;
        if (wrong_result) {
            if (!wrong_stop && c.stop != GC_BUDGET_EXHAUSTED) continue;
            if (wrong_stop) c.stop = c.stop == GC_UNSUPPORTED ? GC_MEMORY_FAULT : GC_UNSUPPORTED;
            else corrupt(&c.out);
            const unsigned diff = run_case(m, &c, 1, 0);
            if (diff == wrong_diff) {
                fprintf(stderr, "EXPECTED_FPU_API_WRONG_RESULT\n");
                exit(42);
            }
            fprintf(stderr, "FPU_API_FAIL wrong-result control case=%s diff=0x%x\n", c.id, diff);
            exit(1);
        }
        const int full_ram = c.stop != GC_BUDGET_EXHAUSTED && !form->scanned; /* one full scan per refusal form */
        form->scanned |= full_ram;
        const unsigned diff = run_case(m, &c, 1, full_ram);
        if (diff && ++failures <= 20)
            fprintf(stderr, "FPU_API_DIFF %s case=%s word=%08x diff=0x%x\n", known ? "known" : "vector", c.id,
                    (unsigned)c.word, diff);
        if (c.stop == GC_BUDGET_EXHAUSTED) ++*admit; else ++*refuse;
        ++form->executed;
    }
    CHECK(!fclose(f));
    return failures;
}

/* ---- report ------------------------------------------------------------------------------------------- */

static unsigned report_count;

static void report_entry(const char *name, unsigned checks) {
    printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"passed\"}", report_count ? "," : "", name, checks);
    ++report_count;
}

int main(int argc, char **argv) {
    CHECK(argc >= 4);
    for (int i = 4; i < argc; ++i) {
        if (!strcmp(argv[i], "--only") && i + 1 < argc) only_list = argv[++i];
        else if (!strcmp(argv[i], "--class") && i + 1 < argc) class_list = argv[++i];
        else if (!strcmp(argv[i], "--wrong-result")) { wrong_result = 1; wrong_diff = DIFF_FPR; }
        else if (!strncmp(argv[i], "--wrong-result=", 15)) {
            const char *field = argv[i] + 15;
            unsigned found = 0;
            for (size_t k = 0; k < sizeof(wrong_fields) / sizeof(wrong_fields[0]); ++k)
                if (!strcmp(wrong_fields[k].field, field)) { wrong_diff = wrong_fields[k].diff; found = 1; }
            CHECK(found);
            wrong_result = 1;
        } else { fprintf(stderr, "FPU_API_FAIL unknown argument %s\n", argv[i]); return 1; }
    }
    wrong_stop = wrong_diff == DIFF_PROGRESS;

    load_inventory(argv[1]);
    for (unsigned i = 0; i < sizeof(supported_names) / sizeof(supported_names[0]); ++i) {
        const struct form *row = find_form_name(supported_names[i]);
        CHECK(row && row->admit);
    }

    const unsigned vectors = parse_file(argv[2], 0);
    const unsigned known = parse_file(argv[3], 1);

    ram_actual = malloc(GC_HOMEBREW_RAM_SIZE);
    ram_expected = calloc(1, GC_HOMEBREW_RAM_SIZE);
    CHECK(ram_actual && ram_expected);

    const int fixed = !only_list && !class_list;
    unsigned failures = 0;
    if (fixed) {
        inspector_cases();
        handler_fadds();
        profile4_entry_clears_fp();
        guest_clear_refusals();
        enabled_exception_policy();
    }
    const int tracer_ran = !class_list && wanted("fadds_zero");
    const int profile7_ran = !class_list && wanted("fadds_profile7_refused");
    const int profile7_lfs_ran = !class_list && wanted("lfs_profile7_refused");
    if (tracer_ran) failures += run_named("fadds_zero", GC_PROFILE_HOMEBREW_FPU, &tracer_case, 1);
    if (profile7_ran)
        failures += run_named("fadds_profile7_refused", GC_PROFILE_HOMEBREW_CPU, &profile7_case, 0);
    if (profile7_lfs_ran)
        failures += run_named("lfs_profile7_refused", GC_PROFILE_HOMEBREW_CPU, &profile7_lfs_case, 0);

    gc_machine *m = make_profile(GC_PROFILE_HOMEBREW_FPU);
    unsigned admit = 0, refuse = 0;
    failures += run_file(m, argv[2], 0, &admit, &refuse);
    failures += run_file(m, argv[3], 1, &admit, &refuse);
    gc_destroy(m);
    free(ram_actual);
    free(ram_expected);

    if (failures) {
        fprintf(stderr, "FPU_API_FAIL differing=%u of %u\n", failures,
                (unsigned)((fixed ? 5u : 0u) + (tracer_ran ? 1u : 0u) + (profile7_ran ? 1u : 0u) +
                           (profile7_lfs_ran ? 1u : 0u) + admit + refuse));
        return 1;
    }
    CHECK(!wrong_result); /* the control found no case to corrupt */
    if (only_list || class_list) CHECK(admit + refuse);

    const unsigned executed = (fixed ? 5u : 0u) + (tracer_ran ? 1u : 0u) + (profile7_ran ? 1u : 0u) +
                              (profile7_lfs_ran ? 1u : 0u) + admit + refuse;
    printf("FPU_API_PASS cases=%u admit=%u refuse=%u vectors=%u known=%u\n", executed, admit, refuse, vectors, known);
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[", ndebug);
    if (fixed) {
        report_entry("fpu_inspector_seam", 1);
        report_entry("fpu_handler_fadds", 1);
        report_entry("fpu_profile4_entry", 1);
        report_entry("fpu_guest_clear_refusals", 1);
        report_entry("fpu_enabled_exception_policy", 9);
    }
    if (tracer_ran) report_entry("fpu_profile8_tracer", 1);
    if (profile7_ran) report_entry("fpu_profile7_refusal", 1);
    if (profile7_lfs_ran) report_entry("fpu_profile7_load_refusal", 1);
    for (unsigned i = 0; i < form_count; ++i) {
        if (!forms[i].executed || !is_supported_form(forms[i].name)) continue;
        char name[48];
        snprintf(name, sizeof(name), "fpu_%s", forms[i].name);
        report_entry(name, forms[i].executed);
    }
    printf("]}\n");
    return 0;
}
