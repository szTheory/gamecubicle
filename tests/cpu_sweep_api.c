/* homebrew-cpu-1 decode accept/refuse sweep, through the public API only.
 *
 * usage: cpu_sweep_api <sweep-verdicts.txt> [--wrong-verdict]
 *
 * Every word in the verdict file runs alone, from a fresh image, after a short prologue that makes every
 * register hold a mapped value. A word is accepted when the stop is not GC_UNSUPPORTED (a memory fault is an
 * accept, because decode accepted it). The verdict is compared with the model verdict in the file. The file is
 * the model's output; this program never reads the model or its generator. --wrong-verdict flips the expected
 * verdict of the first word and exits 42 when that difference is reported. */
#include <gamecubicle/gamecubicle.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TEST_PC UINT32_C(0x80010000)
#define MAX_WORDS 12288u
#define MAX_PROLOGUE 40u
#define IMAGE_BYTES (256u + 4u * (MAX_PROLOGUE + 1u))

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "CPU_SWEEP_FAIL line=%d: %s\n", __LINE__, #x); exit(1); } } while (0)

struct entry { uint32_t word; int accept; };
static struct entry entries[MAX_WORDS];
static unsigned entry_count;
static int wrong_verdict;

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

/* One text section ending just past TEST_PC. */
static size_t build_image(uint8_t *bytes, const uint32_t *words, size_t count, uint32_t *entry) {
    memset(bytes, 0, IMAGE_BYTES);
    *entry = TEST_PC - 4u * (uint32_t)(count - 1);
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    put(bytes, 256);
    put(bytes + 0x48, *entry);
    put(bytes + 0x90, (uint32_t)count * 4);
    put(bytes + 0xe0, *entry);
    return 256 + 4 * count;
}

/* r1..r30 hold 0x80100000 (a mapped RAM page) and r31 holds 0x81800000, one byte past RAM, so a word that uses
 * r31 as an address faults; r0 stays zero. */
static size_t prologue(uint32_t *w) {
    size_t n = 0;
    for (unsigned reg = 1; reg < 31; ++reg) w[n++] = UINT32_C(0x3c000000) | reg << 21 | 0x8010u;
    w[n++] = UINT32_C(0x3c000000) | 31u << 21 | 0x8180u;
    return n;
}

static uint32_t hex_word(const char *text) {
    uint32_t v = 0;
    for (unsigned i = 0; i < 8; ++i) {
        const char c = text[i];
        CHECK((c >= '0' && c <= '9') || (c >= 'A' && c <= 'F'));
        v = v << 4 | (uint32_t)(c <= '9' ? c - '0' : c - 'A' + 10);
    }
    return v;
}

static void read_verdicts(const char *path) {
    FILE *f = fopen(path, "r");
    CHECK(f);
    char line[256];
    while (fgets(line, sizeof(line), f)) {
        if (line[0] == '#' || line[0] == '\n') continue;
        CHECK(!strncmp(line, "word=", 5) && line[13] == ' ' && !strncmp(line + 14, "verdict=", 8));
        CHECK(entry_count < MAX_WORDS);
        entries[entry_count].word = hex_word(line + 5);
        const char *v = line + 22;
        if (!strncmp(v, "accept\n", 7)) entries[entry_count].accept = 1;
        else CHECK(!strncmp(v, "refuse\n", 7));
        ++entry_count;
    }
    fclose(f);
    CHECK(entry_count);
}

int main(int argc, char **argv) {
    CHECK(argc >= 2);
    for (int i = 2; i < argc; ++i) {
        if (!strcmp(argv[i], "--wrong-verdict")) wrong_verdict = 1;
        else { fprintf(stderr, "CPU_SWEEP_FAIL unknown argument %s\n", argv[i]); return 1; }
    }
    read_verdicts(argv[1]);

    static uint8_t bytes[IMAGE_BYTES];
    uint32_t words[MAX_PROLOGUE + 1u], entry;
    const size_t n = prologue(words);
    CHECK(n <= MAX_PROLOGUE);
    words[n] = UINT32_C(0x60000000);
    size_t size = build_image(bytes, words, n + 1, &entry);
    gc_machine *m = NULL;
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_CPU, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&options, bytes, size, &m) == GC_OK);

    unsigned accepted = 0, refused = 0, retired = 0, faulted = 0, differing = 0, compared = 0;
    for (unsigned i = 0; i < entry_count; ++i) {
        words[n] = entries[i].word;
        size = build_image(bytes, words, n + 1, &entry);
        CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, bytes, size) == GC_OK);
        gc_progress p;
        CHECK(gc_advance(m, (uint32_t)n, &p) == GC_OK && p.retired == n && p.stop == GC_BUDGET_EXHAUSTED);
        CHECK(gc_advance(m, 1, &p) == GC_OK);
        const int accept = p.stop != GC_UNSUPPORTED;
        int expected = entries[i].accept;
        if (wrong_verdict && i == 0) expected = !expected;
        ++compared;
        if (accept) ++accepted; else ++refused;
        if (p.stop == GC_BUDGET_EXHAUSTED && p.retired == 1) ++retired;
        if (p.stop == GC_MEMORY_FAULT) ++faulted;
        if (accept != expected) {
            ++differing;
            fprintf(stderr, "CPU_SWEEP_DIFF word=%08X machine=%s model=%s\n", (unsigned)entries[i].word,
                    accept ? "accept" : "refuse", expected ? "accept" : "refuse");
        }
    }
    gc_destroy(m);
    if (differing) {
        fprintf(stderr, "CPU_SWEEP_FAIL differing=%u of %u\n", differing, compared);
        return wrong_verdict && differing == 1 ? 42 : 1;
    }
    CHECK(compared && !wrong_verdict);
    printf("CPU_SWEEP_PASS words=%u accept=%u refuse=%u retire=%u fault=%u\n", compared, accepted, refused, retired,
           faulted);
    return 0;
}
