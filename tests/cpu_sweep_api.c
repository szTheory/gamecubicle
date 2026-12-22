/* homebrew-cpu-1 decode accept/refuse sweep, through the public API only.
 *
 * usage: cpu_sweep_api <sweep-verdicts.txt> [--profile 8|7] [--wrong-verdict] [--wrong-key-table]
 *
 * Every word in the verdict file runs alone, from a fresh image, after a short prologue that makes every
 * register hold a mapped value. A word is accepted when the stop is not GC_UNSUPPORTED (a memory fault is an
 * accept, because decode accepted it). The verdict is compared with the model verdict in the file. The file is
 * the model's output; this program never reads the model or its generator. --wrong-verdict flips the expected
 * verdict of the first word and exits 42 when that difference is reported. --wrong-key-table deletes one legal
 * key from the second table and exits 42 when the table-versus-model cross-check reports it (the add key for the
 * CPU sweep, the stfiwx key for the profile-8 sweep).
 *
 * The default input is the one-column homebrew-cpu-1 file (word=... verdict=...). --profile 8 or 7 selects a
 * three-column file (word=... profile8=... profile7=...), creates the matching profile and reads the matching
 * column. The live profile-8 run reads fixtures/fpu-oracle/sweep-verdicts.txt (the Phase-51 admit set: 49 accepts,
 * 182 refusals); the frozen Phase-50 snapshot fixtures/fpu-oracle/sweep-verdicts-50.txt is only the profile-7
 * all-refused run (231/0/231). The profile branch requires the exact accept and refuse counts, so the all-refused
 * profile-7 run does not trip the CPU non-vacuity floors. */
#include <gamecubicle/gamecubicle.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TEST_PC UINT32_C(0x80010000)
#define MAX_WORDS 12288u
/* Non-vacuity floors, fixed before the first full run and never lowered to pass: words, keys covered, and stop
 * classes. A run under any floor fails, as does a class with no word. */
#define FLOOR_WORDS 8000u
#define FLOOR_PRIMARY 64u
#define FLOOR_EXT 2048u /* all 1024 extended opcodes under each of 19 and 31 */
#define FLOOR_RETIRE 400u
#define FLOOR_FAULT 20u
#define FLOOR_REFUSE 6000u
/* The live 231-word set: 49 admits over profile 8 (32 single-format plus 17 double-specific), all refused over
 * profile 7. The frozen Phase-50 snapshot is only the profile-7 input. */
#define FLOOR8_WORDS 231u
#define FLOOR8_ACCEPT 49u
#define FLOOR8_REFUSE 182u
#define FLOOR7_ACCEPT 0u
#define FLOOR7_REFUSE 231u
#define MAX_PROLOGUE 40u
#define IMAGE_BYTES (256u + 4u * (MAX_PROLOGUE + 1u))

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "CPU_SWEEP_FAIL line=%d: %s\n", __LINE__, #x); exit(1); } } while (0)

/* ---- second, independent decision table -----------------------------------------------------------------------
 * Written from the instruction listings of the two manuals named in source-inventory.md and from inventory.tsv
 * (the rows that are not "refuse"), without the model, its generator or its verdicts. A key is the primary opcode,
 * and for primary opcodes 19 and 31 the 10-bit extended opcode (word bits 21 to 30, so the OE bit is value 512).
 * A key absent here is not an instruction of this profile, so every word with that key must be refused. A key
 * present here says nothing by itself: reserved fields and SPR numbers still refuse some of its words.
 *
 * Phase 50 adds the scalar single-precision forms per form, never per opcode class: opcode 59 keys on its 5-bit
 * XO, opcode 63 on its 5-bit XO for the nine A-form XOs and on its 10-bit XO otherwise, and opcode 31 adds the
 * indexed single load/store XOs. Phase 51 adds the double forms: the four D-form load/store primaries (50, 51,
 * 54, 55), the eight double A-form opcode-63 XOs, and the five indexed double XOs (including stfiwx). */
static const uint8_t primary_keys[] = {3, 7, 8, 10, 11, 12, 13, 14, 15, 16, 18, 19, 20, 21, 23, 24, 25, 26, 27, 28, 29,
                                       31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47,
                                       48, 49, 50, 51, 52, 53, 54, 55, 59, 63};
static const uint16_t keys19[] = {0, 16, 33, 50, 129, 150, 193, 225, 257, 289, 417, 449, 528};
static const uint16_t keys31_plain[] = {0, 4, 11, 19, 23, 24, 26, 28, 32, 54, 55, 60, 75, 83, 86, 87, 119, 124, 144,
                                        146, 151, 183, 215, 246, 247, 278, 279, 284, 311, 316, 339, 343, 371, 375,
                                        407, 412, 439, 444, 467, 476, 512, 534, 536, 598, 662, 790, 792, 824, 854,
                                        918, 922, 954, 982, 1014};
/* XO forms with an OE bit: the key and the key plus 512 are both listed by the lookup. */
static const uint16_t keys31_oe[] = {8, 10, 40, 104, 136, 138, 200, 202, 232, 234, 235, 266, 459, 491};
/* Phase-50 single forms plus the Phase-51 double forms. fdivs/fsubs/fadds/fmuls and the four single FMA forms
 * are opcode 59; fsel and the eight double A-form XOs are the admitted opcode-63 A-forms; the moves, conversions,
 * compares and FPSCR forms are the opcode-63 10-bit X-form set; the indexed single and double loads/stores are
 * opcode 31. */
static const uint8_t keys59[] = {18, 20, 21, 25, 28, 29, 30, 31};
static const uint8_t keys63_a[] = {18, 20, 21, 23, 25, 28, 29, 30, 31}; /* fsel and the eight double A-forms */
static const uint16_t keys63_x[] = {0, 12, 14, 15, 32, 38, 40, 64, 70, 72, 134, 136, 264, 583, 711};
/* lfsx, lfsux, stfsx, stfsux, lfdx, lfdux, stfdx, stfdux, stfiwx */
static const uint16_t keys31_fpu[] = {535, 567, 663, 695, 599, 631, 727, 759, 983};
/* The nine opcode-63 A-form XOs; the low bit of a six-bit XO would be the FRC operand. */
static const uint8_t a_form_63[] = {18, 20, 21, 23, 25, 28, 29, 30, 31};
static unsigned deleted_primary = 0, deleted_ext = 0; /* --wrong-key-table removes one exercised key */

static int table_has(uint32_t word) {
    const unsigned op = word >> 26, ext = (word >> 1) & 0x3ffu;
    int found = 0;
    for (size_t i = 0; i < sizeof(primary_keys); ++i) found |= primary_keys[i] == op;
    if (!found) return 0;
    if (op == 19) {
        for (size_t i = 0; i < sizeof(keys19) / sizeof(keys19[0]); ++i) if (keys19[i] == ext) return 1;
        return 0;
    }
    if (op == 59) {
        const unsigned xo = ext & 0x1fu;
        for (size_t i = 0; i < sizeof(keys59); ++i) if (keys59[i] == xo) return 1;
        return 0;
    }
    if (op == 63) {
        const unsigned xo5 = ext & 0x1fu;
        int a_form = 0;
        for (size_t i = 0; i < sizeof(a_form_63); ++i) a_form |= a_form_63[i] == xo5;
        if (a_form) {
            for (size_t i = 0; i < sizeof(keys63_a); ++i) if (keys63_a[i] == xo5) return 1;
            return 0;
        }
        for (size_t i = 0; i < sizeof(keys63_x) / sizeof(keys63_x[0]); ++i) if (keys63_x[i] == ext) return 1;
        return 0;
    }
    if (op != 31) return 1;
    if (deleted_primary == 31 && ext == deleted_ext) return 0;
    for (size_t i = 0; i < sizeof(keys31_plain) / sizeof(keys31_plain[0]); ++i) if (keys31_plain[i] == ext) return 1;
    for (size_t i = 0; i < sizeof(keys31_oe) / sizeof(keys31_oe[0]); ++i)
        if (keys31_oe[i] == ext || keys31_oe[i] + 512u == ext) return 1;
    for (size_t i = 0; i < sizeof(keys31_fpu) / sizeof(keys31_fpu[0]); ++i) if (keys31_fpu[i] == ext) return 1;
    return 0;
}

struct entry { uint32_t word; int accept; };
static struct entry entries[MAX_WORDS];
static unsigned entry_count;
static int wrong_verdict, wrong_key_table, profile_given, profile = 7;
static uint8_t primary_seen[64];
static uint8_t ext_seen[2][1024];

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
        CHECK(!strncmp(line, "word=", 5) && line[13] == ' ');
        CHECK(entry_count < MAX_WORDS);
        entries[entry_count].word = hex_word(line + 5);
        if (profile_given) {
            /* The Phase-50 three-column shape: word=XXXXXXXX profile8=accept|refuse profile7=accept|refuse. */
            const char *column8 = line + 14;
            CHECK(!strncmp(column8, "profile8=", 9));
            const char *space = strchr(column8, ' ');
            CHECK(space != NULL);
            const char *column7 = space + 1;
            CHECK(!strncmp(column7, "profile7=", 9));
            const char *value = profile == 8 ? column8 + 9 : column7 + 9;
            if (!strncmp(value, "accept", 6)) entries[entry_count].accept = 1;
            else CHECK(!strncmp(value, "refuse", 6));
        } else {
            CHECK(!strncmp(line + 14, "verdict=", 8));
            const char *v = line + 22;
            if (!strncmp(v, "accept\n", 7)) entries[entry_count].accept = 1;
            else CHECK(!strncmp(v, "refuse\n", 7));
        }
        ++entry_count;
    }
    fclose(f);
    CHECK(entry_count);
}

int main(int argc, char **argv) {
    CHECK(argc >= 2);
    for (int i = 2; i < argc; ++i) {
        if (!strcmp(argv[i], "--wrong-verdict")) wrong_verdict = 1;
        else if (!strcmp(argv[i], "--wrong-key-table")) wrong_key_table = 1;
        else if (!strcmp(argv[i], "--profile") && i + 1 < argc) {
            const char *value = argv[++i];
            CHECK(!strcmp(value, "8") || !strcmp(value, "7"));
            profile = value[0] - '0';
            profile_given = 1;
        } else { fprintf(stderr, "CPU_SWEEP_FAIL unknown argument %s\n", argv[i]); return 1; }
    }
    if (wrong_key_table) {
        /* Delete a key the selected run exercises: add (31, 266) for the CPU sweep, stfiwx (31, 983) for profile 8. */
        deleted_primary = 31;
        deleted_ext = (profile_given && profile == 8) ? 983u : 266u;
    }
    read_verdicts(argv[1]);

    static uint8_t bytes[IMAGE_BYTES];
    uint32_t words[MAX_PROLOGUE + 1u], entry;
    const size_t n = prologue(words);
    CHECK(n <= MAX_PROLOGUE);
    words[n] = UINT32_C(0x60000000);
    size_t size = build_image(bytes, words, n + 1, &entry);
    gc_machine *m = NULL;
    const gc_profile_id profile_id = (profile_given && profile == 8) ? GC_PROFILE_HOMEBREW_FPU : GC_PROFILE_HOMEBREW_CPU;
    const gc_create_options options = {sizeof(options), 0, profile_id, GC_CONTENT_DOL};
    CHECK(gc_create_homebrew_ex(&options, bytes, size, &m) == GC_OK);

    unsigned accepted = 0, refused = 0, retired = 0, faulted = 0, differing = 0, compared = 0, table_refused = 0,
             table_differing = 0;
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
        {
            const unsigned op = words[n] >> 26, ext = (words[n] >> 1) & 0x3ffu;
            primary_seen[op] = 1;
            if (op == 19) ext_seen[0][ext] = 1;
            if (op == 31) ext_seen[1][ext] = 1;
        }
        if (accept) ++accepted; else ++refused;
        if (p.stop == GC_BUDGET_EXHAUSTED && p.retired == 1) ++retired;
        if (p.stop == GC_MEMORY_FAULT) ++faulted;
        if (!table_has(entries[i].word)) {
            ++table_refused;
            if (entries[i].accept) { /* the table says this key is no instruction and the model file accepted it */
                ++table_differing;
                if (!wrong_key_table) /* the planted control reports its one marker line only */
                    fprintf(stderr, "CPU_SWEEP_TABLE_DIFF word=%08X key table: refuse, model: accept\n",
                        (unsigned)entries[i].word);
            }
        }
        if (accept != expected) {
            ++differing;
            if (!(wrong_verdict && i == 0)) /* the planted control reports its one marker line only */
                fprintf(stderr, "CPU_SWEEP_DIFF word=%08X machine=%s model=%s\n", (unsigned)entries[i].word,
                    accept ? "accept" : "refuse", expected ? "accept" : "refuse");
        }
    }
    gc_destroy(m);
    if (table_differing) {
        if (wrong_key_table) {
            fprintf(stderr, "EXPECTED_CPU_SWEEP_WRONG_KEY_TABLE table_differing=%u\n", table_differing);
            return 42;
        }
        fprintf(stderr, "CPU_SWEEP_FAIL table_differing=%u of %u\n", table_differing, table_refused);
        return 1;
    }
    CHECK(!wrong_key_table); /* the control deleted a key that no word in the file uses */
    if (differing) {
        if (wrong_verdict && differing == 1) {
            fprintf(stderr, "EXPECTED_CPU_SWEEP_WRONG_VERDICT differing=%u\n", differing);
            return 42;
        }
        fprintf(stderr, "CPU_SWEEP_FAIL differing=%u of %u\n", differing, compared);
        return 1;
    }
    CHECK(compared && !wrong_verdict);
    unsigned primaries = 0, extended = 0;
    for (unsigned k = 0; k < 64; ++k) primaries += primary_seen[k];
    for (unsigned k = 0; k < 1024; ++k) extended += ext_seen[0][k] + ext_seen[1][k];
    if (profile_given) {
        const unsigned want_accept = profile == 8 ? FLOOR8_ACCEPT : FLOOR7_ACCEPT;
        const unsigned want_refuse = profile == 8 ? FLOOR8_REFUSE : FLOOR7_REFUSE;
        if (compared != FLOOR8_WORDS || accepted != want_accept || refused != want_refuse) {
            fprintf(stderr, "CPU_SWEEP_FAIL profile floor: words=%u/%u accept=%u/%u refuse=%u/%u\n",
                    compared, FLOOR8_WORDS, accepted, want_accept, refused, want_refuse);
            return 1;
        }
    } else if (compared < FLOOR_WORDS || primaries < FLOOR_PRIMARY || extended < FLOOR_EXT ||
               retired < FLOOR_RETIRE || faulted < FLOOR_FAULT || refused < FLOOR_REFUSE || !accepted) {
        fprintf(stderr, "CPU_SWEEP_FAIL below a floor: words=%u/%u primaries=%u/%u extended=%u/%u retire=%u/%u "
                        "fault=%u/%u refuse=%u/%u\n", compared, FLOOR_WORDS, primaries, FLOOR_PRIMARY, extended,
                FLOOR_EXT, retired, FLOOR_RETIRE, faulted, FLOOR_FAULT, refused, FLOOR_REFUSE);
        return 1;
    }
    printf("CPU_SWEEP_PASS words=%u accept=%u refuse=%u retire=%u fault=%u table_refused=%u primaries=%u extended=%u\n",
           compared, accepted, refused, retired, faulted, table_refused, primaries, extended);
    /* The gate's case report; the counts are what the loop above compared, never larger. */
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[{\"name\":\"cpu_sweep_verdicts\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"cpu_sweep_primaries\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"cpu_sweep_extended\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"cpu_sweep_key_table\",\"checks\":%u,\"status\":\"passed\"}]}\n",
           ndebug, compared, primaries, extended, table_refused);
    return 0;
}
