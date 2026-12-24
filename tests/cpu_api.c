/* homebrew-cpu-1 against the frozen CPU oracle, through the public API only.
 *
 * usage: cpu_api <inventory.tsv> <vectors.txt> <known-answers.txt>
 *                [--only forms] [--class classes] [--wrong-result[=field]]
 *
 * Each case is one instruction at 0x80010000. The public API has no register or memory writes, so the
 * starting state is built by guest instructions before that address and by DOL data sections, and it is read
 * back and checked in full before the instruction under test runs. An unfiltered run takes every admit case and
 * every refuse case, then the edge table. --only and --class (comma lists;
 * the class "refuse" selects every refuse row) narrow the run. --wrong-result corrupts one field of the expected
 * result of the first retiring admit case and exits 42 when exactly that field's difference is reported. The field
 * is one of xer (the default), gpr, cr, lr, ctr, pc, mem and stop (the expected stop reason of the first selected case, a
 * refusal included), so each compared field class has its own control. */
#include <gamecubicle/gamecubicle.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TEST_PC UINT32_C(0x80010000)
#define LOW_WINDOW UINT32_C(0x80100000)
#define HIGH_WINDOW UINT32_C(0x817FFF00)
#define WINDOW_BYTES 256u
#define MAX_LINE 1024u
#define MAX_FORMS 512u
#define MAX_MEM 8u
#define MAX_MEM_BYTES 128u
#define MAX_DATA 11u
#define MAX_PROLOGUE 96u
#define IMAGE_BYTES (256u + 4u * (MAX_PROLOGUE + 1u) + MAX_DATA * MAX_MEM_BYTES)
#define EXPECT_ADMIT 2225u
#define EXPECT_REFUSE 264u
#define EXPECT_KNOWN 207u
#define EXPECT_EDGES 32u
#define LEGACY_PROFILES 7u
#define LEGACY_WORDS 160u
#define LEGACY_ACCEPTED 27u

enum { DIFF_PRE = 1, DIFF_PROGRESS = 2, DIFF_GPR = 4, DIFF_CR = 8, DIFF_LR = 16, DIFF_CTR = 32,
       DIFF_XER = 64, DIFF_MEMORY = 128, DIFF_CODE = 256, DIFF_RAM = 512 };

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "CPU_API_FAIL line=%d: %s\n", __LINE__, #x); exit(1); } } while (0)

struct form { char name[32], klass[24]; int refuse, admit, scanned; unsigned executed; };
struct named { const char *form; uint32_t word; };
struct mem { uint32_t address; unsigned size; uint8_t bytes[MAX_MEM_BYTES]; };
struct state { uint32_t gpr[32], cr, xer, lr, ctr, pc; unsigned mems; struct mem mem[MAX_MEM]; };
struct vcase { char id[48]; uint32_t word; gc_stop stop; struct state in, out; };
struct image { uint8_t bytes[IMAGE_BYTES]; size_t size, words; uint32_t entry; };

static struct form forms[MAX_FORMS];
static unsigned form_count;
static const char *only_list, *class_list;
static int wrong_result, wrong_stop; /* wrong_stop: corrupt the expected stop reason, reachable on a refusal */
static unsigned wrong_diff; /* the one diff bit the selected --wrong-result field must produce */
static uint8_t *ram_actual, *ram_expected; /* one homebrew RAM each */

/* ---- parsing ------------------------------------------------------------------------------------------ */

static int read_line(FILE *f, char *line) {
    if (!fgets(line, MAX_LINE, f)) { CHECK(!ferror(f)); return 0; }
    const size_t n = strlen(line);
    CHECK(n && line[n - 1] == '\n'); /* an overlong or unterminated line fails */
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

static unsigned nibble(char c) {
    if (c >= '0' && c <= '9') return (unsigned)(c - '0');
    CHECK(c >= 'a' && c <= 'f');
    return (unsigned)(c - 'a') + 10u;
}

static void load_inventory(const char *path) {
    char line[MAX_LINE];
    FILE *f = fopen(path, "r");
    CHECK(f);
    while (read_line(f, line)) {
        if (line[0] == '#' || !line[0] || !strncmp(line, "form_id\t", 8)) continue;
        const char *column[3];
        column[0] = strtok(line, "\t"); column[1] = strtok(NULL, "\t"); column[2] = strtok(NULL, "\t");
        CHECK(column[0] && column[1] && column[2] && form_count < MAX_FORMS);
        struct form *row = &forms[form_count++];
        CHECK(strlen(column[0]) < sizeof(row->name) && strlen(column[1]) < sizeof(row->klass));
        strcpy(row->name, column[0]);
        strcpy(row->klass, column[1]);
        row->refuse = !strcmp(column[2], "refuse");
        row->admit = !strcmp(column[2], "admit");
        CHECK(row->refuse || row->admit || !strcmp(column[2], "inherited"));
    }
    CHECK(!fclose(f) && form_count);
}

static struct form *find_form(const char *id) {
    const char *slash = strrchr(id, '/');
    CHECK(slash);
    const size_t n = (size_t)(slash - id);
    for (unsigned i = 0; i < form_count; ++i)
        if (strlen(forms[i].name) == n && !memcmp(forms[i].name, id, n)) return &forms[i];
    fprintf(stderr, "CPU_API_FAIL unknown form in case %s\n", id);
    exit(1);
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
        CHECK((m->address >= LOW_WINDOW && m->address - LOW_WINDOW + m->size <= WINDOW_BYTES) ||
              (m->address >= HIGH_WINDOW && m->address - HIGH_WINDOW + m->size <= WINDOW_BYTES));
        return;
    }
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
    char *field[8];
    unsigned fields = 0, seen = 0;
    for (char *f = strtok(line, " "); f; f = strtok(NULL, " ")) { CHECK(fields < 8); field[fields++] = f; }
    memset(c, 0, sizeof(*c));
    char *out = NULL;
    for (unsigned i = 0; i < fields; ++i) {
        char *f = field[i];
        if (!strncmp(f, "case=", 5)) { CHECK(strlen(f + 5) < sizeof(c->id)); strcpy(c->id, f + 5); seen |= 1; }
        else if (!strncmp(f, "word=", 5)) { c->word = hex32(f + 5); seen |= 2; }
        else if (!strncmp(f, "label=", 6)) seen |= 4;
        else if (!strncmp(f, "in:", 3)) { parse_list(c, f + 3, 0); seen |= 8; }
        else if (!strncmp(f, "out:", 4)) { out = f + 4; seen |= 16; }
        else if (!strncmp(f, "origin=", 7)) continue;
        else if (known && !strncmp(f, "cite=", 5)) seen |= 32;
        else if (known && !strncmp(f, "edge=", 5)) seen |= 64;
        else { fprintf(stderr, "CPU_API_FAIL unknown field %s\n", f); exit(1); }
    }
    CHECK(seen == (known ? 127u : 31u));
    /* The expected final state is the input state overlaid with the out entries. */
    c->out = c->in;
    c->out.pc = TEST_PC;
    c->out.mems = 0;
    parse_list(c, out, 1);
}

/* ---- image -------------------------------------------------------------------------------------------- */

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

static size_t load32(uint32_t *w, size_t n, unsigned reg, uint32_t value) {
    w[n++] = UINT32_C(0x3c000000) | reg << 21 | value >> 16;                /* lis */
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
        const unsigned slot = 7 + i; /* data sections follow the seven text slots */
        put(im->bytes + 4 * slot, (uint32_t)im->size);
        put(im->bytes + 0x48 + 4 * slot, in->mem[i].address);
        put(im->bytes + 0x90 + 4 * slot, in->mem[i].size);
        memcpy(im->bytes + im->size, in->mem[i].bytes, in->mem[i].size);
        im->size += in->mem[i].size;
    }
}

/* ---- inspection --------------------------------------------------------------------------------------- */

struct observed { gc_registers r; gc_control_registers lr; gc_count_registers ctr; gc_fixed_point_registers x; };

static struct observed observe(const gc_machine *m) {
    struct observed o;
    CHECK(gc_read_registers(m, &o.r) == GC_OK && gc_read_control_registers(m, &o.lr) == GC_OK &&
          gc_read_count_registers(m, &o.ctr) == GC_OK && gc_read_fixed_point_registers(m, &o.x) == GC_OK);
    return o;
}

static unsigned compare_registers(const struct observed *o, const struct state *s) {
    unsigned diff = 0;
    for (unsigned i = 0; i < 32; ++i) if (o->r.gpr[i] != s->gpr[i]) diff |= DIFF_GPR;
    if (o->r.cr != s->cr) diff |= DIFF_CR;
    if (o->lr.lr != s->lr) diff |= DIFF_LR;
    if (o->ctr.ctr != s->ctr) diff |= DIFF_CTR;
    if (o->x.xer != s->xer) diff |= DIFF_XER;
    if (o->r.pc != s->pc) diff |= DIFF_PROGRESS;
    return diff;
}

static void overlay(uint8_t *window, uint32_t base, const struct state *s) {
    for (unsigned i = 0; i < s->mems; ++i)
        if (s->mem[i].address - base < WINDOW_BYTES)
            memcpy(window + (s->mem[i].address - base), s->mem[i].bytes, s->mem[i].size);
}

/* Both vector windows: zeros, overlaid with the input entries and then, after the step, the out entries. */
static unsigned compare_windows(const gc_machine *m, const struct state *in, const struct state *out) {
    static const uint32_t base[2] = {LOW_WINDOW, HIGH_WINDOW};
    unsigned diff = 0;
    for (unsigned i = 0; i < 2; ++i) {
        uint8_t expected[WINDOW_BYTES] = {0}, actual[WINDOW_BYTES];
        overlay(expected, base[i], in);
        if (out) overlay(expected, base[i], out);
        CHECK(gc_read_memory(m, base[i], actual, sizeof(actual)) == GC_OK);
        if (memcmp(expected, actual, sizeof(actual))) diff = DIFF_MEMORY;
    }
    return diff;
}

static unsigned compare_code(const gc_machine *m, const struct image *im) {
    uint8_t actual[4 * (MAX_PROLOGUE + 1u)];
    CHECK(gc_read_memory(m, im->entry, actual, 4 * im->words) == GC_OK);
    return memcmp(actual, im->bytes + 256, 4 * im->words) ? DIFF_CODE : 0;
}

/* All of RAM against the loaded image (for a word that must change nothing). */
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

static unsigned run_case(gc_machine *m, const struct vcase *c, int full_ram) {
    static struct image im;
    uint32_t words[MAX_PROLOGUE + 1u];
    const size_t n = prologue(words, &c->in);
    CHECK(n <= MAX_PROLOGUE);
    words[n] = c->word;
    build_image(&im, words, n + 1, &c->in);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, im.bytes, im.size) == GC_OK);

    gc_progress p;
    CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK);
    struct state before = c->in;
    before.pc = TEST_PC;
    struct observed o = observe(m);
    if (p.stop != GC_BUDGET_EXHAUSTED || p.retired != n || compare_registers(&o, &before) ||
        compare_windows(m, &c->in, NULL))
        return DIFF_PRE; /* setup uses instructions under test, so it is checked before it is trusted */

    CHECK(gc_advance(m, 1, &p) == GC_OK);
    const int retired = c->stop == GC_BUDGET_EXHAUSTED;
    o = observe(m);
    unsigned diff = compare_registers(&o, &c->out);
    if (p.stop != c->stop || p.retired != (retired ? 1u : 0u) || p.pc != c->out.pc ||
        p.instruction != (retired ? 0u : c->word))
        diff |= DIFF_PROGRESS;
    diff |= compare_windows(m, &c->in, &c->out);
    diff |= compare_code(m, &im);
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

static int selected(const struct form *f) {
    if (!only_list && !class_list)
        return f->refuse || f->admit;
    if (only_list && listed(only_list, f->name)) return 1;
    return class_list && listed(class_list, f->refuse ? "refuse" : f->klass);
}

/* The --wrong-result controls: one corruption of the expected result per compared field class. */
static const struct { const char *field; unsigned diff; } wrong_fields[] = {
    {"xer", DIFF_XER}, {"gpr", DIFF_GPR}, {"cr", DIFF_CR}, {"lr", DIFF_LR},
    {"ctr", DIFF_CTR}, {"pc", DIFF_PROGRESS}, {"mem", DIFF_MEMORY}, {"stop", DIFF_PROGRESS}};

static void corrupt(struct state *out) {
    if (wrong_diff == DIFF_XER) out->xer ^= 1u;
    else if (wrong_diff == DIFF_GPR) out->gpr[31] ^= 1u;
    else if (wrong_diff == DIFF_CR) out->cr ^= 1u;
    else if (wrong_diff == DIFF_LR) out->lr ^= 1u;
    else if (wrong_diff == DIFF_CTR) out->ctr ^= 1u;
    else if (wrong_diff == DIFF_PROGRESS) out->pc ^= 4u;
    else {
        CHECK(out->mems < MAX_MEM); /* the last byte of the low window holds zero unless a case set it */
        struct mem *m = &out->mem[out->mems++];
        m->address = LOW_WINDOW + WINDOW_BYTES - 1u;
        m->size = 1;
        m->bytes[0] = 0x5a;
    }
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
        if (!selected(form)) continue;
        if (wrong_result) {
            if (!wrong_stop && (form->refuse || c.stop != GC_BUDGET_EXHAUSTED)) continue;
            if (wrong_stop) c.stop = c.stop == GC_UNSUPPORTED ? GC_MEMORY_FAULT : GC_UNSUPPORTED;
            else corrupt(&c.out);
            const unsigned diff = run_case(m, &c, 0);
            if (diff == wrong_diff) {
                fprintf(stderr, "EXPECTED_CPU_API_WRONG_RESULT case=%s\n", c.id);
                exit(42);
            }
            fprintf(stderr, "CPU_API_FAIL wrong-result control case=%s diff=0x%x\n", c.id, diff);
            exit(1);
        }
        const int full_ram = form->refuse && !form->scanned; /* one full scan per refuse form */
        form->scanned |= full_ram;
        const unsigned diff = run_case(m, &c, full_ram);
        if (diff && ++failures <= 20)
            fprintf(stderr, "CPU_API_DIFF %s case=%s word=%08x diff=0x%x\n", known ? "known" : "vector", c.id,
                    (unsigned)c.word, diff);
        ++*(form->refuse ? refuse : admit);
        ++form->executed;
    }
    CHECK(!fclose(f));
    return failures;
}

/* ---- profile contract and legacy refusals ------------------------------------------------------------- */

static gc_machine *create(gc_profile_id profile, const struct image *im) {
    gc_machine *m = NULL;
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&options, im->bytes, im->size, &m) == GC_OK);
    return m;
}

static uint32_t xer_of(const gc_machine *m) {
    gc_fixed_point_registers x = {UINT32_C(0xa5a5a5a5)};
    CHECK(gc_read_fixed_point_registers(m, &x) == GC_OK);
    return x.xer;
}

static void profile_contract(gc_machine *cpu) {
    static struct image im;
    const uint32_t words[] = {UINT32_C(0x3fe0c000), UINT32_C(0x63ff0000), UINT32_C(0x7fe103a6),
                              UINT32_C(0x60000000)};
    const struct state none = {0};
    build_image(&im, words, 4, &none);
    uint32_t caps = 0, gx_caps = 0;
    gc_profile_info info;
    gc_machine *gx = create(GC_PROFILE_HOMEBREW_GX_AUDIO, &im);
    CHECK(gc_query_capabilities(gx, &gx_caps) == GC_OK && !(gx_caps & GC_CAP_CPU));
    CHECK(gc_query_capabilities(cpu, &caps) == GC_OK && caps == (gx_caps | GC_CAP_CPU));
    CHECK(gc_require_capabilities(cpu, GC_CAP_CPU) == GC_OK);
    CHECK(gc_query_profile(cpu, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW_CPU &&
          !strcmp(info.name, GC_HOMEBREW_CPU_PROFILE) && !strcmp(info.name, "homebrew-cpu-1"));
    gc_destroy(gx);

    gc_machine *fpu = create(GC_PROFILE_HOMEBREW_FPU, &im);
    uint32_t fpu_caps = 0;
    CHECK(gc_query_capabilities(fpu, &fpu_caps) == GC_OK && fpu_caps == (caps | GC_CAP_FPU) && fpu_caps == 130679u);
    CHECK(gc_require_capabilities(fpu, GC_CAP_FPU) == GC_OK);
    CHECK(gc_query_profile(fpu, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW_FPU &&
          !strcmp(info.name, GC_HOMEBREW_FPU_PROFILE) && !strcmp(info.name, "homebrew-fpu-1"));
    gc_destroy(fpu);

    gc_progress p;
    CHECK(gc_load_homebrew(cpu, GC_CONTENT_DOL, im.bytes, im.size) == GC_OK && xer_of(cpu) == 0);
    CHECK(gc_advance(cpu, 3, &p) == GC_OK && p.retired == 3 && xer_of(cpu) == UINT32_C(0xc0000000));
    CHECK(gc_reset(cpu) == GC_OK && xer_of(cpu) == 0);
    CHECK(gc_advance(cpu, 3, &p) == GC_OK && p.retired == 3 && xer_of(cpu) == UINT32_C(0xc0000000));
    CHECK(gc_load_homebrew(cpu, GC_CONTENT_DOL, im.bytes, im.size) == GC_OK && xer_of(cpu) == 0);

    gc_fixed_point_registers x = {UINT32_C(0xa5a5a5a5)};
    CHECK(gc_read_fixed_point_registers(NULL, &x) == GC_INVALID_ARGUMENT && x.xer == UINT32_C(0xa5a5a5a5));
    CHECK(gc_read_fixed_point_registers(cpu, NULL) == GC_INVALID_ARGUMENT);
}

/* One word of each form an earlier profile must refuse, in a variant none of them accepts. */
static const struct named refused[] = {
    {"mtcrf", UINT32_C(0x7c6ff120)}, /* mtcrf 0xff,3 */
    {"mtspr_xer", UINT32_C(0x7c6103a6)}, /* mtxer 3 */
    {"mfspr_xer", UINT32_C(0x7c6102a6)}, /* mfxer 3 */
    {"addc", UINT32_C(0x7c642814)}, /* addc 3,4,5 */
    {"addc.", UINT32_C(0x7c642815)}, /* addc. */
    {"addco", UINT32_C(0x7c642c14)}, /* addco */
    {"addco.", UINT32_C(0x7c642c15)}, /* addco. */
    {"add.", UINT32_C(0x7c642a15)}, /* add. 3,4,5 */
    {"addo", UINT32_C(0x7c642e14)}, /* addo 3,4,5 */
    {"addo.", UINT32_C(0x7c642e15)}, /* addo. 3,4,5 */
    {"adde", UINT32_C(0x7c642914)}, /* adde 3,4,5 */
    {"adde.", UINT32_C(0x7c642915)}, /* adde. 3,4,5 */
    {"addeo", UINT32_C(0x7c642d14)}, /* addeo 3,4,5 */
    {"addeo.", UINT32_C(0x7c642d15)}, /* addeo. 3,4,5 */
    {"addme", UINT32_C(0x7c6401d4)}, /* addme 3,4 */
    {"addme.", UINT32_C(0x7c6401d5)}, /* addme. 3,4 */
    {"addmeo", UINT32_C(0x7c6405d4)}, /* addmeo 3,4 */
    {"addmeo.", UINT32_C(0x7c6405d5)}, /* addmeo. 3,4 */
    {"addze", UINT32_C(0x7c640194)}, /* addze 3,4 */
    {"addze.", UINT32_C(0x7c640195)}, /* addze. 3,4 */
    {"addzeo", UINT32_C(0x7c640594)}, /* addzeo 3,4 */
    {"addzeo.", UINT32_C(0x7c640595)}, /* addzeo. 3,4 */
    {"subf.", UINT32_C(0x7c642851)}, /* subf. 3,4,5 */
    {"subfo", UINT32_C(0x7c642c50)}, /* subfo 3,4,5 */
    {"subfo.", UINT32_C(0x7c642c51)}, /* subfo. 3,4,5 */
    {"subfc", UINT32_C(0x7c642810)}, /* subfc 3,4,5 */
    {"subfc.", UINT32_C(0x7c642811)}, /* subfc. 3,4,5 */
    {"subfco", UINT32_C(0x7c642c10)}, /* subfco 3,4,5 */
    {"subfco.", UINT32_C(0x7c642c11)}, /* subfco. 3,4,5 */
    {"subfe", UINT32_C(0x7c642910)}, /* subfe 3,4,5 */
    {"subfe.", UINT32_C(0x7c642911)}, /* subfe. 3,4,5 */
    {"subfeo", UINT32_C(0x7c642d10)}, /* subfeo 3,4,5 */
    {"subfeo.", UINT32_C(0x7c642d11)}, /* subfeo. 3,4,5 */
    {"subfme", UINT32_C(0x7c6401d0)}, /* subfme 3,4 */
    {"subfme.", UINT32_C(0x7c6401d1)}, /* subfme. 3,4 */
    {"subfmeo", UINT32_C(0x7c6405d0)}, /* subfmeo 3,4 */
    {"subfmeo.", UINT32_C(0x7c6405d1)}, /* subfmeo. 3,4 */
    {"subfze", UINT32_C(0x7c640190)}, /* subfze 3,4 */
    {"subfze.", UINT32_C(0x7c640191)}, /* subfze. 3,4 */
    {"subfzeo", UINT32_C(0x7c640590)}, /* subfzeo 3,4 */
    {"subfzeo.", UINT32_C(0x7c640591)}, /* subfzeo. 3,4 */
    {"neg", UINT32_C(0x7c6400d0)}, /* neg 3,4 */
    {"neg.", UINT32_C(0x7c6400d1)}, /* neg. 3,4 */
    {"nego", UINT32_C(0x7c6404d0)}, /* nego 3,4 */
    {"nego.", UINT32_C(0x7c6404d1)}, /* nego. 3,4 */
    {"mullw", UINT32_C(0x7c6429d6)}, /* mullw 3,4,5 */
    {"mullw.", UINT32_C(0x7c6429d7)}, /* mullw. 3,4,5 */
    {"mullwo", UINT32_C(0x7c642dd6)}, /* mullwo 3,4,5 */
    {"mullwo.", UINT32_C(0x7c642dd7)}, /* mullwo. 3,4,5 */
    {"divw", UINT32_C(0x7c642bd6)}, /* divw 3,4,5 */
    {"divw.", UINT32_C(0x7c642bd7)}, /* divw. 3,4,5 */
    {"divwo", UINT32_C(0x7c642fd6)}, /* divwo 3,4,5 */
    {"divwo.", UINT32_C(0x7c642fd7)}, /* divwo. 3,4,5 */
    {"divwu", UINT32_C(0x7c642b96)}, /* divwu 3,4,5 */
    {"divwu.", UINT32_C(0x7c642b97)}, /* divwu. 3,4,5 */
    {"divwuo", UINT32_C(0x7c642f96)}, /* divwuo 3,4,5 */
    {"divwuo.", UINT32_C(0x7c642f97)}, /* divwuo. 3,4,5 */
    {"mulhw", UINT32_C(0x7c642896)}, /* mulhw 3,4,5 */
    {"mulhw.", UINT32_C(0x7c642897)}, /* mulhw. 3,4,5 */
    {"mulhwu", UINT32_C(0x7c642816)}, /* mulhwu 3,4,5 */
    {"mulhwu.", UINT32_C(0x7c642817)}, /* mulhwu. 3,4,5 */
    {"addic", UINT32_C(0x3064fffa)}, /* addic 3,4,-6 */
    {"addic.", UINT32_C(0x3464fffa)}, /* addic. 3,4,-6 */
    {"subfic", UINT32_C(0x2064fff9)}, /* subfic 3,4,-7 */
    {"mulli", UINT32_C(0x1c64fff7)}, /* mulli 3,4,-9 */
    {"and", UINT32_C(0x7c832838)}, /* and 3,4,5 */
    {"and.", UINT32_C(0x7c832839)}, /* and. 3,4,5 */
    {"andc", UINT32_C(0x7c832878)}, /* andc 3,4,5 */
    {"andc.", UINT32_C(0x7c832879)}, /* andc. 3,4,5 */
    {"or.", UINT32_C(0x7c832b79)}, /* or. 3,4,5 */
    {"orc", UINT32_C(0x7c832b38)}, /* orc 3,4,5 */
    {"orc.", UINT32_C(0x7c832b39)}, /* orc. 3,4,5 */
    {"xor", UINT32_C(0x7c832a78)}, /* xor 3,4,5 */
    {"xor.", UINT32_C(0x7c832a79)}, /* xor. 3,4,5 */
    {"nand", UINT32_C(0x7c832bb8)}, /* nand 3,4,5 */
    {"nand.", UINT32_C(0x7c832bb9)}, /* nand. 3,4,5 */
    {"nor", UINT32_C(0x7c8328f8)}, /* nor 3,4,5 */
    {"nor.", UINT32_C(0x7c8328f9)}, /* nor. 3,4,5 */
    {"eqv", UINT32_C(0x7c832a38)}, /* eqv 3,4,5 */
    {"eqv.", UINT32_C(0x7c832a39)}, /* eqv. 3,4,5 */
    {"andis.", UINT32_C(0x74838001)}, /* andis. 3,4,0x8001 */
    {"oris", UINT32_C(0x64838001)}, /* oris 3,4,0x8001 */
    {"xori", UINT32_C(0x68838001)}, /* xori 3,4,0x8001 */
    {"xoris", UINT32_C(0x6c838001)}, /* xoris 3,4,0x8001 */
    {"extsb", UINT32_C(0x7c830774)}, /* extsb 3,4 */
    {"extsb.", UINT32_C(0x7c830775)}, /* extsb. 3,4 */
    {"extsh", UINT32_C(0x7c830734)}, /* extsh 3,4 */
    {"extsh.", UINT32_C(0x7c830735)}, /* extsh. 3,4 */
    {"cntlzw", UINT32_C(0x7c830034)}, /* cntlzw 3,4 */
    {"cntlzw.", UINT32_C(0x7c830035)}, /* cntlzw. 3,4 */
    {"rlwimi.", UINT32_C(0x5083298f)}, /* rlwimi. 3,4,5,6,7 */
    {"rlwinm.", UINT32_C(0x5483298f)}, /* rlwinm. 3,4,5,6,7 */
    {"rlwnm", UINT32_C(0x5c83298e)}, /* rlwnm 3,4,5,6,7 */
    {"rlwnm.", UINT32_C(0x5c83298f)}, /* rlwnm. 3,4,5,6,7 */
    {"slw", UINT32_C(0x7c832830)}, /* slw 3,4,5 */
    {"slw.", UINT32_C(0x7c832831)}, /* slw. 3,4,5 */
    {"srw", UINT32_C(0x7c832c30)}, /* srw 3,4,5 */
    {"srw.", UINT32_C(0x7c832c31)}, /* srw. 3,4,5 */
    {"sraw", UINT32_C(0x7c832e30)}, /* sraw 3,4,5 */
    {"sraw.", UINT32_C(0x7c832e31)}, /* sraw. 3,4,5 */
    {"srawi", UINT32_C(0x7c832e70)}, /* srawi 3,4,5 */
    {"srawi.", UINT32_C(0x7c832e71)}, /* srawi. 3,4,5 */
    {"cmp", UINT32_C(0x7e832000)}, /* cmp 5,0,3,4 */
    {"cmpi", UINT32_C(0x2e83fff9)}, /* cmpi 5,0,3,-7 */
    {"cmpl", UINT32_C(0x7e832040)}, /* cmpl 5,0,3,4 */
    {"cmpli", UINT32_C(0x2a838001)}, /* cmpli 5,0,3,0x8001 */
    {"crand", UINT32_C(0x4c221a02)}, /* crand 1,2,3 */
    {"crandc", UINT32_C(0x4c221902)}, /* crandc 1,2,3 */
    {"creqv", UINT32_C(0x4c221a42)}, /* creqv 1,2,3 */
    {"crnand", UINT32_C(0x4c2219c2)}, /* crnand 1,2,3 */
    {"crnor", UINT32_C(0x4c221842)}, /* crnor 1,2,3 */
    {"cror", UINT32_C(0x4c221b82)}, /* cror 1,2,3 */
    {"crorc", UINT32_C(0x4c221b42)}, /* crorc 1,2,3 */
    {"crxor", UINT32_C(0x4c221982)}, /* crxor 1,2,3 */
    {"mcrf", UINT32_C(0x4e880000)}, /* mcrf 5,2 */
    {"mfcr", UINT32_C(0x7c600026)}, /* mfcr 3 */
    {"mcrxr", UINT32_C(0x7ca00400)}, /* mcrxr 1 */
    {"mfspr_ctr", UINT32_C(0x7c6902a6)}, /* mfctr 3 */
    {"isync", UINT32_C(0x4c00012c)}, /* isync */
    {"tw", UINT32_C(0x7c832008)}, /* tw 4,3,4, untaken */
    {"twi", UINT32_C(0x0c830000)}, /* twi 4,3,0, untaken */
    {"ba", UINT32_C(0x48001202)}, /* ba 0x1200 */
    {"bla", UINT32_C(0x48002403)}, /* bla 0x2400 */
    {"bc", UINT32_C(0x41020018)}, /* bc 8,2,.+24 */
    {"bca", UINT32_C(0x408a1302)}, /* bca 4,10,0x1300 */
    {"bcl", UINT32_C(0x40820019)}, /* bcl 4,2,.+24 */
    {"bcla", UINT32_C(0x41061403)}, /* bcla 8,6,0x1400 */
    {"bclr", UINT32_C(0x4c820020)}, /* bclr 4,2 */
    {"bclrl", UINT32_C(0x4c890021)}, /* bclrl 4,9 */
    {"bcctr", UINT32_C(0x4d860420)}, /* bcctr 12,6 */
    {"bcctrl", UINT32_C(0x4c890421)}, /* bcctrl 4,9 */
    {"lbz", UINT32_C(0x88a6fff8)}, /* lbz 5,-8(6) */
    {"lbzu", UINT32_C(0x8ca6fff8)}, /* lbzu 5,-8(6) */
    {"lbzx", UINT32_C(0x7c6428ae)}, /* lbzx 3,4,5 */
    {"lbzux", UINT32_C(0x7c6428ee)}, /* lbzux 3,4,5 */
    {"lhzu", UINT32_C(0xa4a6fff8)}, /* lhzu 5,-8(6) */
    {"lhzx", UINT32_C(0x7c642a2e)}, /* lhzx 3,4,5 */
    {"lhzux", UINT32_C(0x7c642a6e)}, /* lhzux 3,4,5 */
    {"lha", UINT32_C(0xa8a6fff8)}, /* lha 5,-8(6) */
    {"lhau", UINT32_C(0xaca6fff8)}, /* lhau 5,-8(6) */
    {"lhax", UINT32_C(0x7c642aae)}, /* lhax 3,4,5 */
    {"lhaux", UINT32_C(0x7c642aee)}, /* lhaux 3,4,5 */
    {"lwzu", UINT32_C(0x84a6fff8)}, /* lwzu 5,-8(6) */
    {"lhbrx", UINT32_C(0x7c642e2c)}, /* lhbrx 3,4,5 */
    {"lwbrx", UINT32_C(0x7c642c2c)}, /* lwbrx 3,4,5 */
    {"stbu", UINT32_C(0x9ca6fff8)}, /* stbu 5,-8(6) */
    {"stbux", UINT32_C(0x7c6429ee)}, /* stbux 3,4,5 */
    {"sthu", UINT32_C(0xb4a6fff8)}, /* sthu 5,-8(6) */
    {"sthx", UINT32_C(0x7c642b2e)}, /* sthx 3,4,5 */
    {"sthux", UINT32_C(0x7c642b6e)}, /* sthux 3,4,5 */
    {"stwx", UINT32_C(0x7c64292e)}, /* stwx 3,4,5 */
    {"sthbrx", UINT32_C(0x7c642f2c)}, /* sthbrx 3,4,5 */
    {"stwbrx", UINT32_C(0x7c642d2c)}, /* stwbrx 3,4,5 */
    {"lmw", UINT32_C(0xb8a60000)}, /* lmw 5,0(6) */
    {"stmw", UINT32_C(0xbca60000)}, /* stmw 5,0(6) */
    {"dcbz", UINT32_C(0x7c0037ec)}, /* dcbz 0,6 */
    {"dcbst", UINT32_C(0x7c00306c)}, /* dcbst 0,6 */
    {"dcbt", UINT32_C(0x7c00322c)}, /* dcbt 0,6 */
    {"dcbtst", UINT32_C(0x7c0031ec)}, /* dcbtst 0,6 */
    {"icbi", UINT32_C(0x7c0037ac)}, /* icbi 0,6 */
};
/* The other admit forms: words that earlier profiles already execute. */
static const struct named legacy_accepted[] = {
    {"add", UINT32_C(0x7c642a14)},
    {"subf", UINT32_C(0x7c642850)},
    {"or", UINT32_C(0x7c832b78)},
    {"andi.", UINT32_C(0x70830001)},
    {"addi", UINT32_C(0x38640001)},
    {"addis", UINT32_C(0x3c640001)},
    {"ori", UINT32_C(0x60830001)},
    {"rlwimi", UINT32_C(0x5083298e)},
    {"rlwinm", UINT32_C(0x5483298e)},
    {"mfspr_lr", UINT32_C(0x7c6802a6)},
    {"mtspr_lr", UINT32_C(0x7c6803a6)},
    {"mtspr_ctr", UINT32_C(0x7c6903a6)},
    {"sync", UINT32_C(0x7c0004ac)},
    {"eieio", UINT32_C(0x7c0006ac)},
    {"dcbf", UINT32_C(0x7c0030ac)}, /* dcbf 0,6 */
    /* Memory forms of the homebrew family: each is addressed through r6, which the check sets first. */
    {"lhz", UINT32_C(0xa0a60000)}, /* lhz 5,0(6) */
    {"lwz", UINT32_C(0x80a60000)}, /* lwz 5,0(6) */
    {"lwzx", UINT32_C(0x7ca6002e)}, /* lwzx 5,6,0 */
    {"lwzux", UINT32_C(0x7ca6006e)}, /* lwzux 5,6,0 */
    {"stb", UINT32_C(0x98a60000)}, /* stb 5,0(6) */
    {"stbx", UINT32_C(0x7ca601ae)}, /* stbx 5,6,0 */
    {"sth", UINT32_C(0xb0a60000)}, /* sth 5,0(6) */
    {"stw", UINT32_C(0x90a60000)}, /* stw 5,0(6) */
    {"stwu", UINT32_C(0x94a60000)}, /* stwu 5,0(6) */
    {"stwux", UINT32_C(0x7ca6016e)}, /* stwux 5,6,0 */
    {"b", UINT32_C(0x48000010)},
    {"bl", UINT32_C(0x48000011)},
};

static unsigned named_in(const struct named *list, size_t n, const char *name) {
    unsigned found = 0;
    for (size_t i = 0; i < n; ++i) found += !strcmp(list[i].form, name);
    return found;
}

/* Every admit form is in exactly one of the two lists, and the lists name nothing
 * else. The accepted words are checked to retire on the newest earlier profile. */
static void legacy_cross_check(void) {
    const size_t n = sizeof(refused) / sizeof(refused[0]);
    const size_t a = sizeof(legacy_accepted) / sizeof(legacy_accepted[0]);
    CHECK(n == LEGACY_WORDS && a == LEGACY_ACCEPTED);
    unsigned forms_refused = 0, forms_accepted = 0;
    for (unsigned i = 0; i < form_count; ++i) {
        if (!forms[i].admit) continue;
        const unsigned in_refused = named_in(refused, n, forms[i].name);
        const unsigned in_accepted = named_in(legacy_accepted, a, forms[i].name);
        if (in_refused + in_accepted != 1) {
            fprintf(stderr, "CPU_API_FAIL legacy lists: form %s listed %u times\n", forms[i].name,
                    in_refused + in_accepted);
            exit(1);
        }
        forms_refused += in_refused;
        forms_accepted += in_accepted;
    }
    CHECK(forms_refused == LEGACY_WORDS && forms_accepted == LEGACY_ACCEPTED);

    static struct image im;
    const struct state none = {0};
    for (size_t i = 0; i < a; ++i) {
        const uint32_t words[2] = {UINT32_C(0x3cc08010), legacy_accepted[i].word}; /* lis 6,0x8010 */
        build_image(&im, words, 2, &none);
        gc_machine *m = create(GC_PROFILE_HOMEBREW_GX_AUDIO, &im);
        gc_progress p;
        CHECK(gc_advance(m, 2, &p) == GC_OK && p.retired == 2);
        gc_destroy(m);
    }
}

/* Each listed word on every earlier profile: refused with nothing changed. */
static unsigned legacy_refusals(void) {
    static struct image im;
    unsigned count = 0;
    for (unsigned profile = 0; profile < LEGACY_PROFILES; ++profile)
        for (unsigned i = 0; i < LEGACY_WORDS; ++i) {
            uint32_t words[16];
            size_t n = 0;
            n = load32(words, n, 3, UINT32_C(0x5a5a1234));
            n = load32(words, n, 4, UINT32_C(0xffffffff));
            n = load32(words, n, 5, UINT32_C(0x00000002));
            words[n++] = UINT32_C(0x2c030001); /* cmpwi 3,1: a nonzero CR0 */
            if (profile != GC_PROFILE_SYNTHETIC) {
                words[n++] = UINT32_C(0x7c8803a6); /* mtlr 4 */
                words[n++] = UINT32_C(0x7ca903a6); /* mtctr 5 */
            }
            words[n] = refused[i].word;
            gc_machine *m = NULL;
            if (profile == GC_PROFILE_SYNTHETIC) {
                uint8_t small[sizeof(words)];
                for (size_t w = 0; w <= n; ++w) put(small + 4 * w, words[w]);
                CHECK(gc_create(small, 4 * (n + 1), &m) == GC_OK);
            } else {
                const struct state none = {0};
                build_image(&im, words, n + 1, &none);
                m = create((gc_profile_id)profile, &im);
            }
            CHECK(gc_require_capabilities(m, GC_CAP_CPU) == GC_UNSUPPORTED_CAPABILITY && xer_of(m) == 0);
            gc_progress p;
            gc_profile_info info;
            CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);
            CHECK(gc_query_profile(m, &info) == GC_OK && info.ram_size <= GC_HOMEBREW_RAM_SIZE);
            const struct observed before = observe(m);
            CHECK(before.r.cr && before.r.gpr[3] == UINT32_C(0x5a5a1234));
            CHECK(gc_read_memory(m, info.ram_base, ram_expected, info.ram_size) == GC_OK);
            for (unsigned pass = 0; pass < 2; ++pass) {
                CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 0 && p.stop == GC_UNSUPPORTED &&
                      p.instruction == refused[i].word && p.pc == before.r.pc);
                const struct observed after = observe(m);
                CHECK(!memcmp(&after.r, &before.r, sizeof(before.r)) && after.lr.lr == before.lr.lr &&
                      after.ctr.ctr == before.ctr.ctr && after.x.xer == 0);
                CHECK(gc_read_memory(m, info.ram_base, ram_actual, info.ram_size) == GC_OK &&
                      !memcmp(ram_actual, ram_expected, info.ram_size));
            }
            memset(ram_expected, 0, info.ram_size);
            gc_destroy(m);
            ++count;
        }
    CHECK(count == LEGACY_PROFILES * LEGACY_WORDS);
    return count;
}

/* Profiles 0 to 6 keep strict alignment: a misaligned lwz, lhz and stw fault with nothing changed. The word that
 * homebrew-cpu-1 accepts at any alignment is a fault here, not a refusal. The fixed synthetic profile refuses lhz. */
static unsigned legacy_alignment(void) {
    static const struct named probes[] = {
        {"lwz", UINT32_C(0x80a60000)}, /* lwz 5,0(6) */
        {"lhz", UINT32_C(0xa0a60000)}, /* lhz 5,0(6) */
        {"stw", UINT32_C(0x90a60000)}, /* stw 5,0(6) */
    };
    static struct image im;
    unsigned count = 0;
    for (unsigned profile = 0; profile < LEGACY_PROFILES; ++profile)
        for (size_t i = 0; i < sizeof(probes) / sizeof(probes[0]); ++i) {
            const int synthetic = profile == GC_PROFILE_SYNTHETIC;
            const uint32_t base = (synthetic ? GC_RAM_BASE : GC_HOMEBREW_RAM_BASE) + UINT32_C(0x800);
            uint32_t words[16];
            size_t n = 0;
            n = load32(words, n, 6, base + 1u); /* odd: misaligned for the half and the word */
            n = load32(words, n, 5, UINT32_C(0xdeadbeef));
            words[n] = probes[i].word;
            gc_machine *m = NULL;
            if (synthetic) {
                uint8_t small[sizeof(words)];
                for (size_t w = 0; w <= n; ++w) put(small + 4 * w, words[w]);
                CHECK(gc_create(small, 4 * (n + 1), &m) == GC_OK);
            } else {
                const struct state none = {0};
                build_image(&im, words, n + 1, &none);
                m = create((gc_profile_id)profile, &im);
            }
            gc_progress p;
            gc_profile_info info;
            CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);
            CHECK(gc_query_profile(m, &info) == GC_OK && info.ram_size <= GC_HOMEBREW_RAM_SIZE);
            const struct observed before = observe(m);
            CHECK(before.r.gpr[6] == base + 1u && before.r.gpr[5] == UINT32_C(0xdeadbeef));
            CHECK(gc_read_memory(m, info.ram_base, ram_expected, info.ram_size) == GC_OK);
            const gc_stop expected = synthetic && i == 1 ? GC_UNSUPPORTED : GC_MEMORY_FAULT;
            for (unsigned pass = 0; pass < 2; ++pass) {
                CHECK(gc_advance(m, 1, &p) == GC_OK && p.retired == 0 && p.stop == expected &&
                      p.instruction == probes[i].word && p.pc == before.r.pc);
                const struct observed after = observe(m);
                CHECK(!memcmp(&after.r, &before.r, sizeof(before.r)));
                CHECK(gc_read_memory(m, info.ram_base, ram_actual, info.ram_size) == GC_OK &&
                      !memcmp(ram_actual, ram_expected, info.ram_size));
            }
            memset(ram_expected, 0, info.ram_size);
            gc_destroy(m);
            ++count;
        }
    CHECK(count == LEGACY_PROFILES * 3u);
    return count;
}

/* ---- edge table ---------------------------------------------------------------------------------------- */
/* Hand-derived from the stated memory policy, not from the model or the vectors. Each case builds its registers by
 * guest instructions on homebrew-cpu-1, retires every word but the last, and then steps the last word. A refusal or
 * fault must leave registers, LR, CTR, XER, CR, PC, all of RAM and guest time exactly as they were and report the
 * word. */
struct regset { unsigned reg; uint32_t value; };
struct edge_run { gc_machine *m; struct observed before, after; gc_guest_time tb, ta; gc_progress p; };
static unsigned edge_cases;
static uint8_t *edge_ram_before, *edge_ram_after;

#define EDGE_CHECK(name, x) do { if (!(x)) { fprintf(stderr, "CPU_API_FAIL edge=%s line=%d: %s\n", name, __LINE__, #x); \
    exit(1); } } while (0)

static uint32_t dform(unsigned op, unsigned rt, unsigned ra, int d) {
    return (uint32_t)op << 26 | rt << 21 | ra << 16 | ((uint32_t)d & 0xffffu);
}
static uint32_t xform(unsigned rt, unsigned ra, unsigned rb, unsigned xo) {
    return UINT32_C(0x7c000000) | rt << 21 | ra << 16 | rb << 11 | xo << 1;
}

static void edge_run(struct edge_run *e, const char *name, const struct regset *regs, size_t nregs,
                     const uint32_t *code, size_t ncode, gc_stop expect) {
    static struct image im;
    uint32_t words[64];
    size_t n = 0;
    for (size_t i = 0; i < nregs; ++i) n = load32(words, n, regs[i].reg, regs[i].value);
    EDGE_CHECK(name, n + ncode <= 64);
    for (size_t i = 0; i < ncode; ++i) words[n + i] = code[i];
    const struct state none = {0};
    build_image(&im, words, n + ncode, &none);
    e->m = create(GC_PROFILE_HOMEBREW_CPU, &im);
    gc_progress p;
    EDGE_CHECK(name, gc_advance(e->m, (uint32_t)(n + ncode - 1), &p) == GC_OK && p.retired == n + ncode - 1 &&
                         p.stop == GC_BUDGET_EXHAUSTED);
    e->before = observe(e->m);
    e->tb.struct_size = e->ta.struct_size = sizeof(e->tb);
    EDGE_CHECK(name, gc_read_guest_time(e->m, &e->tb) == GC_OK);
    EDGE_CHECK(name, gc_read_memory(e->m, GC_HOMEBREW_RAM_BASE, edge_ram_before, GC_HOMEBREW_RAM_SIZE) == GC_OK);
    EDGE_CHECK(name, gc_advance(e->m, 1, &e->p) == GC_OK);
    e->after = observe(e->m);
    EDGE_CHECK(name, gc_read_guest_time(e->m, &e->ta) == GC_OK);
    EDGE_CHECK(name, gc_read_memory(e->m, GC_HOMEBREW_RAM_BASE, edge_ram_after, GC_HOMEBREW_RAM_SIZE) == GC_OK);
    EDGE_CHECK(name, e->p.stop == expect);
    if (expect == GC_BUDGET_EXHAUSTED) {
        EDGE_CHECK(name, e->p.retired == 1 && e->after.r.pc == e->before.r.pc + 4u);
        EDGE_CHECK(name, e->ta.ticks - e->tb.ticks == e->ta.ticks_per_retired);
        ++edge_cases;
        return;
    }
    EDGE_CHECK(name, e->p.retired == 0 && e->p.instruction == code[ncode - 1] && e->p.pc == e->before.r.pc);
    EDGE_CHECK(name, !memcmp(&e->after.r, &e->before.r, sizeof(e->before.r)) && e->after.lr.lr == e->before.lr.lr &&
                         e->after.ctr.ctr == e->before.ctr.ctr && e->after.x.xer == e->before.x.xer);
    EDGE_CHECK(name, !memcmp(edge_ram_after, edge_ram_before, GC_HOMEBREW_RAM_SIZE));
    EDGE_CHECK(name, e->ta.ticks == e->tb.ticks);
    ++edge_cases;
}

/* One instruction that must stop with nothing changed. r7 and r5 carry markers that a partial commit would show. */
static void edge_stops(const char *name, uint32_t address, uint32_t word, gc_stop stop) {
    const struct regset regs[] = {{5, UINT32_C(0x11223344)}, {6, address}, {7, UINT32_C(0x5a5a5a5a)},
                                  {30, UINT32_C(0xa0a0a0a0)}, {31, UINT32_C(0xb1b1b1b1)}};
    struct edge_run e;
    edge_run(&e, name, regs, 5, &word, 1, stop);
    gc_destroy(e.m);
}

/* Misaligned single accesses succeed in cached RAM and in the uncached alias: store a word at base+1, read it
 * back, store and read a half and a reversed half; bytes in RAM are checked through the cached window. */
static void edge_misaligned(const char *name, uint32_t base) {
    const struct regset regs[] = {{5, UINT32_C(0x11223344)}, {6, base}, {11, base + 1u}};
    const uint32_t code[] = {
        dform(36, 5, 6, 1),        /* stw 5,1(6) */
        dform(32, 7, 6, 1),        /* lwz 7,1(6) */
        dform(40, 8, 6, 3),        /* lhz 8,3(6): bytes 3 and 4 of the word, 0x33 0x44 */
        dform(44, 5, 6, 5),        /* sth 5,5(6): low half 0x3344 */
        xform(10, 0, 11, 790),     /* lhbrx 10,0,11: bytes at 1 and 2, 0x11 0x22, reversed */
        xform(12, 0, 11, 23),      /* lwzx 12,0,11 */
    };
    struct edge_run e;
    edge_run(&e, name, regs, 3, code, 6, GC_BUDGET_EXHAUSTED);
    EDGE_CHECK(name, e.after.r.gpr[7] == UINT32_C(0x11223344) && e.after.r.gpr[8] == 0x3344u &&
                         e.after.r.gpr[10] == 0x2211u && e.after.r.gpr[12] == UINT32_C(0x11223344));
    const uint32_t ram = (base & 0x3fffffffu) + 1u; /* offset of base+1 from the RAM base, for either window */
    const uint8_t *p = edge_ram_after + (ram & 0x00ffffffu);
    EDGE_CHECK(name, p[0] == 0x11 && p[1] == 0x22 && p[2] == 0x33 && p[3] == 0x44 && p[4] == 0x33 && p[5] == 0x44);
    gc_destroy(e.m);
}

/* dcbz at an unaligned EA zeroes exactly its aligned 32-byte block. The words around it hold 0xff first. */
static void edge_dcbz_block(const char *name) {
    const struct regset regs[] = {{5, UINT32_C(0xffffffff)}, {6, UINT32_C(0x80100013)}, {7, UINT32_C(0x80100000)}};
    uint32_t code[12];
    size_t n = 0;
    for (int d = -4; d <= 32; d += 4) code[n++] = dform(36, 5, 7, d); /* stw 5,d(7): ten words of 0xff */
    code[n++] = xform(0, 0, 6, 1014);                                  /* dcbz 0,6 */
    struct edge_run e;
    edge_run(&e, name, regs, 3, code, n, GC_BUDGET_EXHAUSTED);
    for (uint32_t i = 0; i < 40u; ++i) {
        const uint8_t expect = (i >= 4u && i < 36u) ? 0u : 0xffu;
        EDGE_CHECK(name, edge_ram_after[UINT32_C(0x100000) - 4u + i] == expect);
    }
    gc_destroy(e.m);
}

/* A word store whose device write asks for a scheduler recheck still retires and commits (AI control, offset 0). */
static void edge_recheck(void) {
    static const struct { const char *name; uint32_t word; int updates; } forms[] = {
        {"recheck_stw", 0x90a60000u, 0},    /* stw 5,0(6) */
        {"recheck_stwu", 0x94a60000u, 1},   /* stwu 5,0(6) */
        {"recheck_stwx", 0x7ca0312eu, 0},   /* stwx 5,0,6 */
        {"recheck_stwux", 0x7ca6396eu, 1},  /* stwux 5,6,7 with r7 = 0 */
        {"recheck_stwbrx", 0x7ca0352cu, 0}, /* stwbrx 5,0,6 */
        {"recheck_stmw", 0xbfe60000u, 0},   /* stmw 31,0(6) */
    };
    const struct regset regs[] = {{5, 1u}, {6, UINT32_C(0xcc006c00)}, {7, 0u}, {31, 1u}};
    for (size_t i = 0; i < sizeof(forms) / sizeof(forms[0]); ++i) {
        struct edge_run e;
        edge_run(&e, forms[i].name, regs, 4, &forms[i].word, 1, GC_BUDGET_EXHAUSTED);
        EDGE_CHECK(forms[i].name, e.after.r.gpr[6] == UINT32_C(0xcc006c00) && e.after.r.gpr[5] == 1u);
        EDGE_CHECK(forms[i].name, !memcmp(edge_ram_after, edge_ram_before, GC_HOMEBREW_RAM_SIZE));
        gc_destroy(e.m);
    }
}

static void edge_table(void) {
    edge_ram_before = malloc(GC_HOMEBREW_RAM_SIZE);
    edge_ram_after = malloc(GC_HOMEBREW_RAM_SIZE);
    CHECK(edge_ram_before && edge_ram_after);
    const uint32_t lwz = dform(32, 7, 6, 0), lhz = dform(40, 7, 6, 0), stw = dform(36, 5, 6, 0);
    edge_misaligned("misaligned_ram", UINT32_C(0x80100000));
    edge_misaligned("misaligned_alias", UINT32_C(0xc0100000));
    edge_stops("lwz_straddles_ram_end", UINT32_C(0x817ffffe), lwz, GC_MEMORY_FAULT);
    edge_stops("lhz_last_byte_straddles", UINT32_C(0x817fffff), lhz, GC_MEMORY_FAULT);
    edge_stops("stw_straddles_ram_end", UINT32_C(0x817ffffd), stw, GC_MEMORY_FAULT);
    edge_stops("lwz_misaligned_hardware_window", UINT32_C(0xcc006c01), lwz, GC_MEMORY_FAULT);
    edge_stops("lhz_misaligned_hardware_window", UINT32_C(0xcc002001), lhz, GC_MEMORY_FAULT);
    edge_stops("stw_misaligned_hardware_window", UINT32_C(0xcc006c02), stw, GC_MEMORY_FAULT);
    edge_stops("stw_ea_wrap", UINT32_C(0xffffffff), stw, GC_MEMORY_FAULT);
    edge_stops("lmw_odd_address", UINT32_C(0x80100001), dform(46, 30, 6, 0), GC_MEMORY_FAULT);
    edge_stops("lmw_straddles_ram_end", UINT32_C(0x817ffffc), dform(46, 30, 6, 0), GC_MEMORY_FAULT);
    edge_stops("stmw_odd_address", UINT32_C(0x80100002), dform(47, 30, 6, 0), GC_MEMORY_FAULT);
    edge_stops("stmw_straddles_ram_end", UINT32_C(0x817ffffc), dform(47, 30, 6, 0), GC_MEMORY_FAULT);
    edge_stops("stmw_many_words_in_hardware_window", UINT32_C(0xcc006c00), dform(47, 30, 6, 0), GC_MEMORY_FAULT);
    edge_stops("stmw_ea_wrap", UINT32_C(0xfffffffc), dform(47, 30, 6, 0), GC_MEMORY_FAULT);
    edge_stops("lmw_ra_in_range", UINT32_C(0x80100000), dform(46, 5, 6, 0), GC_UNSUPPORTED); /* rA=6 >= rD=5 */
    edge_stops("lmw_rd_zero", UINT32_C(0x80100000), dform(46, 0, 6, 0), GC_UNSUPPORTED);
    edge_stops("dcbz_past_ram_end", UINT32_C(0x81800000), xform(0, 0, 6, 1014), GC_MEMORY_FAULT);
    edge_stops("dcbz_hardware_window", UINT32_C(0xcc006c00), xform(0, 0, 6, 1014), GC_MEMORY_FAULT);
    edge_stops("dcbf_unmapped", UINT32_C(0x81800000), xform(0, 0, 6, 86), GC_MEMORY_FAULT);
    edge_stops("stwu_ra_zero", UINT32_C(0x80100000), dform(37, 5, 0, 0), GC_UNSUPPORTED);
    edge_stops("lwzu_ra_is_rd", UINT32_C(0x80100000), dform(33, 6, 6, 0), GC_UNSUPPORTED);
    edge_dcbz_block("dcbz_unaligned_block");
    {
        /* dcbt and dcbtst never fault, even at an unmapped or wrapped address; they change nothing. */
        static const uint32_t at[] = {UINT32_C(0x81800000), UINT32_C(0xffffffff), UINT32_C(0xcc006c00)};
        for (size_t i = 0; i < 3; ++i) {
            const struct regset regs[] = {{6, at[i]}};
            const uint32_t word = xform(0, 0, 6, i == 1 ? 246 : 278);
            struct edge_run e;
            edge_run(&e, "dcbt_unmapped", regs, 1, &word, 1, GC_BUDGET_EXHAUSTED);
            EDGE_CHECK("dcbt_unmapped", !memcmp(edge_ram_after, edge_ram_before, GC_HOMEBREW_RAM_SIZE) &&
                                              !memcmp(&e.after.r.gpr, &e.before.r.gpr, sizeof(e.before.r.gpr)));
            gc_destroy(e.m);
        }
    }
    edge_recheck();
    free(edge_ram_before);
    free(edge_ram_after);
}

int main(int argc, char **argv) {
    CHECK(argc >= 4);
    for (int i = 4; i < argc; ++i) {
        if (!strncmp(argv[i], "--wrong-result", 14) && (!argv[i][14] || argv[i][14] == '=')) {
            const char *field = argv[i][14] ? argv[i] + 15 : "xer";
            for (size_t k = 0; k < sizeof(wrong_fields) / sizeof(wrong_fields[0]); ++k)
                if (!strcmp(field, wrong_fields[k].field)) {
                    wrong_diff = wrong_fields[k].diff;
                    wrong_stop = !strcmp(field, "stop");
                }
            if (!wrong_diff) { fprintf(stderr, "CPU_API_FAIL unknown wrong-result field %s\n", field); return 1; }
            wrong_result = 1;
        }
        else if (!strcmp(argv[i], "--only") && i + 1 < argc) only_list = argv[++i];
        else if (!strcmp(argv[i], "--class") && i + 1 < argc) class_list = argv[++i];
        else { fprintf(stderr, "CPU_API_FAIL unknown argument %s\n", argv[i]); return 1; }
    }
    load_inventory(argv[1]);

    static struct image first;
    const uint32_t nop = UINT32_C(0x60000000);
    const struct state none = {0};
    build_image(&first, &nop, 1, &none);
    gc_machine *cpu = create(GC_PROFILE_HOMEBREW_CPU, &first);
    const unsigned alignment_checks = LEGACY_PROFILES * 3u;
    unsigned legacy = 0;
    if (!wrong_result) {
        ram_actual = malloc(GC_HOMEBREW_RAM_SIZE);
        ram_expected = calloc(1, GC_HOMEBREW_RAM_SIZE);
        CHECK(ram_actual && ram_expected);
        profile_contract(cpu);
        legacy_cross_check();
        legacy = legacy_refusals();
        CHECK(legacy_alignment() == alignment_checks);
        edge_table();
        CHECK(edge_cases == EXPECT_EDGES);
    }

    unsigned admit = 0, refuse = 0, known = 0, known_refuse = 0;
    unsigned failures = run_file(cpu, argv[2], 0, &admit, &refuse);
    failures += run_file(cpu, argv[3], 1, &known, &known_refuse);
    known += known_refuse;
    gc_destroy(cpu);
    free(ram_actual);
    free(ram_expected);

    if (failures) {
        fprintf(stderr, "CPU_API_FAIL differing=%u of %u\n", failures, admit + refuse + known);
        return 1;
    }
    CHECK(!wrong_result); /* the control found no case to corrupt */
    if (only_list || class_list) {
        CHECK(admit + refuse + known);
        printf("CPU_API_PARTIAL admit=%u refuse=%u known=%u legacy_refusals=%u\n", admit, refuse, known, legacy);
    } else {
        CHECK(admit == EXPECT_ADMIT && refuse == EXPECT_REFUSE && known == EXPECT_KNOWN);
        for (unsigned i = 0; i < form_count; ++i) CHECK(!forms[i].refuse || forms[i].scanned);
        printf("CPU_API_PASS admit=%u refuse=%u known=%u legacy_refusals=%u\n", admit, refuse, known, legacy);
        /* The gate's case report: one case per instruction class that ran, plus the fixed checks. The counts are what
         * ran (cases executed per class, edge rows, legacy words); a class that ran nothing is not reported. */
#ifdef NDEBUG
        const char *ndebug = "true";
#else
        const char *ndebug = "false";
#endif
        printf("{\"ndebug\":%s,\"cases\":[", ndebug);
        printf("{\"name\":\"cpu_profile_contract\",\"checks\":1,\"status\":\"passed\"}");
        printf(",{\"name\":\"cpu_legacy_refusals\",\"checks\":%u,\"status\":\"passed\"}", legacy);
        printf(",{\"name\":\"cpu_legacy_alignment\",\"checks\":%u,\"status\":\"passed\"}", alignment_checks);
        printf(",{\"name\":\"cpu_edge_table\",\"checks\":%u,\"status\":\"passed\"}", edge_cases);
        printf(",{\"name\":\"cpu_known_answers\",\"checks\":%u,\"status\":\"passed\"}", known);
        for (unsigned i = 0; i < form_count; ++i) {
            unsigned total = 0;
            int first = 1;
            for (unsigned j = 0; j < form_count; ++j) {
                if (strcmp(forms[j].klass, forms[i].klass)) continue;
                if (j < i) first = 0;
                total += forms[j].executed;
            }
            if (first && total) printf(",{\"name\":\"cpu_%s\",\"checks\":%u,\"status\":\"passed\"}", forms[i].klass, total);
        }
        puts("]}");
    }
    return 0;
}
