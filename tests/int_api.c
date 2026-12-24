/* CPU-01 tracer checks (stage 19i) for the homebrew-int-1 profile: the capability sums of all five profiles, the
 * unchanged legacy profiles, one end-to-end exception round trip and the refusal of the new forms on the four
 * legacy profiles.
 *
 * Programs are hand-assembled words wrapped in an in-test DOL image and created through gc_create_homebrew_ex;
 * no producer, generated header or fixture is needed. The encoders share nothing with src/: every guest word
 * is a literal in a tagged row. The private seams (a state hash, a snapshot and the external test line) come
 * from src/test_int.h and the SI state hash from src/test_si.h; both exist only in the allocation-test variant
 * of the library, which this test links without defining its allocation macro. The only thing taken from
 * src/interrupt.h is its three derived mask macros, which are tied below to tagged literals by static assertions.
 *
 * Independence rule: a literal that carries a spec fact is followed by a tag comment made of the word ref, a
 * colon and an id, with one tag per id. Each guest word row is a name string followed by a braced word list and
 * is checked as a whole. tools/irq_reference.py derives every tagged value and every row from the manual tables
 * (MSR bit numbers, the entry and rfi lists, the vector offset) and from the guest algorithm in words, never from
 * emulator output; it shares no code with src/ and never runs the emulator. When a derived value and a literal
 * disagree, find which one is wrong from the tables; do not edit either side to match the other. The command
 * lines
 *
 *     python3 -I tools/irq_reference.py --check tests/int_api.c
 *     python3 -I tools/irq_reference.py --self-test
 *
 * Every rule here is spec-derived, hardware-unverified; the manuals describe the 750 family, not the console
 * processor, so this proves rule-following, not hardware accuracy.
 */
#include "gamecubicle/gamecubicle.h"
#include "interrupt.h"
#include "test_int.h"
#include "test_si.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Private allocation-test hooks of the library variant (their header refuses to compile without the
 * allocation macro, so the prototypes are repeated here). */
int gc_test_alloc_fail_at(unsigned index);
int gc_test_time_set_ticks(gc_machine *machine, uint64_t ticks);
int gc_test_vi_consistent(const gc_machine *machine);
size_t gc_test_alloc_attempts(void);
size_t gc_test_alloc_outstanding(void);

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)

static unsigned checks;
static const char *active = "int";

/* Capability sums (static per profile). */
#define CAPS_SYNTHETIC UINT32_C(7) /* ref:caps_synthetic */
#define CAPS_FLAT UINT32_C(1543) /* ref:caps_flat */
#define CAPS_VI UINT32_C(7719) /* ref:caps_vi */
#define CAPS_SI UINT32_C(7735) /* ref:caps_si */
#define CAPS_INT UINT32_C(15927) /* ref:caps_int */
#define CAP_INTERRUPT UINT32_C(8192) /* ref:cap_interrupt */

/* Derived masks, tied to the macros of src/interrupt.h at compile time. */
_Static_assert(GC_MSR_ENTRY_CLEAR == UINT32_C(0x0004EF36) /* ref:msr_entry_clear */, "entry clear mask");
_Static_assert(GC_SRR1_ENTRY_MASK == UINT32_C(0x87C0FFFF) /* ref:srr1_entry_mask */, "SRR1 entry mask");
_Static_assert(GC_RFI_RESTORE_MASK == UINT32_C(0x0000FF73) /* ref:rfi_restore_mask */, "rfi restore mask");

/* Scenario facts of the tracer: the external vector, MSR EE, and the oracle's evaluation of the round trip
 * (delivery before the fourth fetch, then rfi, then the marker instruction). */
#define VEC_EXT UINT32_C(0x80000500) /* ref:vec_ext */
#define MSR_EE UINT32_C(0x00008000) /* ref:msr_ee */
#define D0_SRR0 UINT32_C(0x8000310C) /* ref:sc_tracer_d0_srr0 */
#define D0_SRR1 UINT32_C(0x00008000) /* ref:sc_tracer_d0_srr1 */
#define D0_MSR UINT32_C(0x00000000) /* ref:sc_tracer_d0_msr */
#define END_MSR UINT32_C(0x00008000) /* ref:sc_tracer_msr */
#define END_PC UINT32_C(0x80003110) /* ref:sc_tracer_pc */
#define END_RETIRED 6u /* ref:sc_tracer_retired */
#define END_TICKS 18u /* ref:sc_tracer_ticks */
#define END_EXT 1u /* ref:sc_tracer_ext */
#define K_TICKS 3u /* ref:ticks_per_retired */
#define ENTRY_TICKS 0u /* ref:entry_ticks */

static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

#define IMAGE_BYTES 2048u
#define MAX_WORDS ((IMAGE_BYTES - 256u) / 8u)
/* DOL image: header (256 bytes), a text section at ENTRY of the main words and, when handler words are given, a
 * second text section at the external vector. Returns the image size. */
static size_t dol_image(const uint32_t *words, size_t count, const uint32_t *handler, size_t handler_count,
                        uint32_t vector, uint8_t *bytes) {
    memset(bytes, 0, IMAGE_BYTES);
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    for (size_t i = 0; i < handler_count; ++i) put(bytes + 256 + 4 * count + 4 * i, handler[i]);
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4);
    if (handler_count) {
        put(bytes + 0x04, 256 + (uint32_t)count * 4); put(bytes + 0x4c, vector); put(bytes + 0x94, (uint32_t)handler_count * 4);
    }
    put(bytes + 0xe0, ENTRY);
    return 256 + (count + handler_count) * 4;
}

/* Any of the five profiles from literal words: synthetic through gc_create, the rest through the options
 * constructor. The handler section is placed at `vector`. */
static int build_at(const uint32_t *words, size_t count, const uint32_t *handler, size_t handler_count,
                    uint32_t vector, gc_profile_id profile, gc_machine **out) {
    uint8_t bytes[IMAGE_BYTES];
    if (!count || count + handler_count > MAX_WORDS) return 0;
    if (profile == GC_PROFILE_SYNTHETIC) {
        uint8_t small[256] = {0};
        if (count > 64) return 0;
        for (size_t i = 0; i < count; ++i) put(small + 4 * i, words[i]);
        return gc_create(small, count * 4, out) == GC_OK;
    }
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, bytes, dol_image(words, count, handler, handler_count, vector, bytes), out) == GC_OK;
}
static int build(const uint32_t *words, size_t count, const uint32_t *handler, size_t handler_count,
                 gc_profile_id profile, gc_machine **out) {
    return build_at(words, count, handler, handler_count, VEC_EXT, profile, out);
}

static const gc_profile_id legacy_profiles[] = {GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI,
                                                GC_PROFILE_HOMEBREW_SI};
static const uint32_t legacy_caps[] = {CAPS_SYNTHETIC, CAPS_FLAT, CAPS_VI, CAPS_SI};
static const char *const legacy_names[] = {"synthetic-integer-1", "homebrew-flat-mem1-1", "homebrew-vi-1", "homebrew-si-1"};

/* Guest word rows, each checked as a whole against the oracle's assembler. */
static const struct { const char *name; uint32_t words[8]; } main_row =
    {"int_tracer_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38A50001),
                         UINT32_C(0x38A50001), UINT32_C(0x38A50001), UINT32_C(0x60000000), UINT32_C(0x60000000)}};
static const struct { const char *name; uint32_t words[2]; } handler_row =
    {"int_tracer_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}};

static int ticks_of(gc_machine *m, uint64_t *ticks) {
    gc_guest_time t;
    memset(&t, 0, sizeof(t)); t.struct_size = sizeof(t);
    CHECK(gc_read_guest_time(m, &t) == GC_OK);
    *ticks = t.ticks;
    return 0;
}

static int int_profile_caps(void) {
    const uint32_t program[] = {UINT32_C(0x60000000)};
    gc_machine *m = NULL; uint32_t caps = 0; gc_profile_info info;
    for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
        CHECK(build(program, 1, NULL, 0, legacy_profiles[i], &m));
        CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == legacy_caps[i]);
        CHECK(gc_require_capabilities(m, GC_CAP_INTERRUPT) == GC_UNSUPPORTED_CAPABILITY);
        CHECK(gc_test_int_state_hash(m) == 0);
        gc_destroy(m); m = NULL;
    }
    CHECK(GC_CAP_INTERRUPT == CAP_INTERRUPT && GC_PROFILE_HOMEBREW_INT == 4);
    CHECK(build(program, 1, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == CAPS_INT && caps == (CAPS_SI | CAP_INTERRUPT));
    CHECK(gc_query_profile(m, &info) == GC_OK && info.id == GC_PROFILE_HOMEBREW_INT &&
          strcmp(info.name, "homebrew-int-1") == 0 && strcmp(info.name, GC_HOMEBREW_INT_PROFILE) == 0);
    CHECK(gc_require_capabilities(m, GC_CAP_INTERRUPT) == GC_OK && gc_require_capabilities(m, CAPS_INT) == GC_OK);
    CHECK(gc_require_capabilities(m, GC_CAP_INTERRUPT | GC_CAP_AUDIO) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_test_int_state_hash(m) != 0);
    gc_destroy(m);
    return 0;
}

static int int_legacy_sums(void) {
    const uint32_t program[] = {UINT32_C(0x60000000)};
    gc_machine *m = NULL; uint32_t caps = 0; gc_profile_info info;
    static const int unknown[] = {10, 99};
    for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
        CHECK(build(program, 1, NULL, 0, legacy_profiles[i], &m));
        CHECK(gc_query_capabilities(m, &caps) == GC_OK && caps == legacy_caps[i]);
        CHECK(gc_query_profile(m, &info) == GC_OK && info.id == legacy_profiles[i] && strcmp(info.name, legacy_names[i]) == 0);
        gc_destroy(m); m = NULL;
    }
    /* An unknown profile id is refused before any allocation and leaves the output untouched. */
    uint8_t bytes[IMAGE_BYTES];
    const size_t size = dol_image(program, 1, NULL, 0, VEC_EXT, bytes);
    gc_machine *const sentinel = (gc_machine *)(uintptr_t)0x1000;
    for (size_t i = 0; i < COUNT(unknown); ++i) {
        gc_machine *out = sentinel;
        gc_create_options o = {sizeof(o), 0, (gc_profile_id)unknown[i], GC_CONTENT_DOL};
        CHECK(gc_test_alloc_fail_at(0) == 1);
        CHECK(gc_create_homebrew_ex(&o, bytes, size, &out) == GC_INVALID_ARGUMENT && out == sentinel);
        CHECK(gc_test_alloc_attempts() == 0 && gc_test_alloc_outstanding() == 0);
    }
    return 0;
}

static int int_tracer_roundtrip(void) {
    gc_machine *m = NULL; gc_progress pr; gc_registers regs; uint32_t snap[16]; uint64_t ticks;
    uint64_t retired_total = 0;
    CHECK(sizeof(main_row.words) / 4 == 8 && handler_row.words[1] == UINT32_C(0x4C000064));
    /* Negative control: the line with EE clear delivers nothing. */
    CHECK(build(main_row.words, 8, handler_row.words, 2, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[0] == 0 && snap[3] == 0);
    CHECK(gc_test_int_set_line(m, 1) == 1 && gc_test_int_set_line(m, 2) == 0);
    CHECK(gc_advance(m, 2, &pr) == GC_OK && pr.retired == 2 && pr.stop == GC_BUDGET_EXHAUSTED && pr.pc == ENTRY + 8);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == 0 && snap[5] == 0 && snap[3] == 1 && snap[0] == 0);
    CHECK(gc_reset(m) == GC_OK && gc_test_int_snapshot(m, snap) == 1 && snap[3] == 0 && snap[0] == 0);
    gc_destroy(m); m = NULL;

    CHECK(build(main_row.words, 8, handler_row.words, 2, GC_PROFILE_HOMEBREW_INT, &m));
    /* lis, ori, mtmsr: EE is set, pc stops at the marker. */
    CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3 && pr.stop == GC_BUDGET_EXHAUSTED && pr.pc == D0_SRR0);
    retired_total += pr.retired;
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[0] == MSR_EE && snap[3] == 0 && snap[4] == 0);
    CHECK(ticks_of(m, &ticks) == 0 && ticks == (uint64_t)K_TICKS * retired_total);
    /* Raise the line: the next call enters before its first fetch and retires the handler's first word. */
    CHECK(gc_test_int_set_line(m, 1) == 1);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.stop == GC_BUDGET_EXHAUSTED && pr.pc == VEC_EXT + 4);
    retired_total += pr.retired;
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[6] == 1 && regs.gpr[5] == 0 && regs.pc == VEC_EXT + 4);
    CHECK(gc_test_int_snapshot(m, snap) == 1);
    CHECK(snap[1] == D0_SRR0 && snap[2] == D0_SRR1 && snap[0] == D0_MSR && snap[3] == 1 && snap[4] == END_EXT && snap[5] == 0);
    /* Entry cost zero: one retired instruction since the last reading, three ticks, nothing for the entry. */
    CHECK(ticks_of(m, &ticks) == 0 && ticks == (uint64_t)K_TICKS * retired_total + ENTRY_TICKS);
    /* Drop the line and run the rfi: back at the marker with EE restored. */
    CHECK(gc_test_int_set_line(m, 0) == 1);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.stop == GC_BUDGET_EXHAUSTED && pr.pc == D0_SRR0);
    retired_total += pr.retired;
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[0] == END_MSR && snap[1] == D0_SRR0 && snap[4] == END_EXT);
    /* The marker runs and the guest continues. */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.stop == GC_BUDGET_EXHAUSTED && pr.pc == END_PC);
    retired_total += pr.retired;
    CHECK(retired_total == END_RETIRED);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[5] == 1 && regs.gpr[6] == 1 && regs.pc == END_PC);
    CHECK(ticks_of(m, &ticks) == 0 && ticks == END_TICKS && ticks == (uint64_t)K_TICKS * END_RETIRED);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == END_EXT && snap[0] == END_MSR);
    gc_destroy(m);
    return 0;
}

/* Scenario facts of the decrementer tracer (oracle scenario dec_tracer): EE is stored at index 2, DEC is written
 * with zero at index 4, the request enters at the decrementer vector before index 8 with the SRR0 of main word 8,
 * the handler's rfi is index 9 and the main program resumes. */
#define DEC_VEC UINT32_C(0x80000900) /* ref:sc_dec_tracer_d0_vec */
#define DEC_BEFORE 8u /* ref:sc_dec_tracer_d0_before */
#define DEC_SRR0 UINT32_C(0x80003120) /* ref:sc_dec_tracer_d0_srr0 */
#define DEC_SRR1 UINT32_C(0x00008000) /* ref:sc_dec_tracer_d0_srr1 */
#define DEC_ENTRY_MSR UINT32_C(0x00000000) /* ref:sc_dec_tracer_d0_msr */
#define DEC_TAKEN 1u /* ref:sc_dec_tracer_dec */
#define DEC_EXT_TAKEN 0u /* ref:sc_dec_tracer_ext */
#define DEC_RETIRED 11u /* ref:sc_dec_tracer_retired */
#define DEC_END_PC UINT32_C(0x80003124) /* ref:sc_dec_tracer_pc */
#define DEC_END_MSR UINT32_C(0x00008000) /* ref:sc_dec_tracer_msr */
#define DEC_END_TICKS 33u /* ref:sc_dec_tracer_ticks */
static const struct { const char *name; uint32_t words[11]; } dec_main_row =
    {"int_dec_main", {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38600000),
                      UINT32_C(0x7C7603A6), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000),
                      UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}};
static const struct { const char *name; uint32_t words[2]; } dec_handler_row =
    {"int_dec_handler", {UINT32_C(0x38C60001), UINT32_C(0x4C000064)}};

/* One guest-written DEC value to a decrementer entry at the oracle's index, through the real loop: mtspr 22 with
 * zero, then no-ops, enters before index 8 (not before 7), SRR0 is main word 8, SRR1 is EE alone, MSR is cleared,
 * the handler runs and its rfi returns to word 8 with EE restored. Negative control: the same program on the
 * profile's reset DEC (no write) never enters within the same budget (see the second machine). */
static int int_dec_tracer(void) {
    gc_machine *m = NULL; gc_progress pr; gc_registers regs; uint32_t snap[16]; uint64_t ticks;
    CHECK(sizeof(dec_main_row.words) / 4 == 11 && dec_handler_row.words[1] == UINT32_C(0x4C000064));
    CHECK(build_at(dec_main_row.words, 11, dec_handler_row.words, 2, DEC_VEC, GC_PROFILE_HOMEBREW_INT, &m));
    /* Index 0 to 7 retire without an entry: pc stops at main word 8, nothing taken. */
    CHECK(gc_advance(m, DEC_BEFORE - 1u, &pr) == GC_OK && pr.retired == DEC_BEFORE - 1u && pr.pc == ENTRY + 4u * (DEC_BEFORE - 1u));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == 0 && snap[6] == 0 && snap[11] == 0);
    /* The write is visible as the closed form: a zero written at time base 1, now time base 1 (21 ticks). */
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[3] == 0 && regs.gpr[6] == 0);
    /* Index 7 is the last instruction before the request: still no entry. */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == DEC_SRR0);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[6] == 0 && snap[0] == MSR_EE);
    CHECK(ticks_of(m, &ticks) == 0 && ticks == (uint64_t)K_TICKS * DEC_BEFORE);
    /* The next call enters before its first fetch and retires the handler's first word. */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == DEC_VEC + 4u);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[6] == 1 && regs.gpr[5] == 0 && regs.pc == DEC_VEC + 4u);
    CHECK(gc_test_int_snapshot(m, snap) == 1);
    CHECK(snap[1] == DEC_SRR0 && snap[2] == DEC_SRR1 && snap[0] == DEC_ENTRY_MSR && snap[6] == DEC_TAKEN && snap[7] == 0 &&
          snap[4] == DEC_EXT_TAKEN && snap[11] == 0);
    CHECK(ticks_of(m, &ticks) == 0 && ticks == (uint64_t)K_TICKS * (DEC_BEFORE + 1u) + ENTRY_TICKS);
    /* The handler's rfi returns to main word 8 with EE restored; the last word runs; the program ends. */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == DEC_SRR0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == DEC_END_PC);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[0] == DEC_END_MSR && snap[6] == DEC_TAKEN && snap[11] == 0);
    CHECK(ticks_of(m, &ticks) == 0 && ticks == DEC_END_TICKS && ticks == (uint64_t)K_TICKS * DEC_RETIRED);
    gc_destroy(m); m = NULL;
    /* Control: the interrupt profile with no DEC write and the same budget enters nothing (reset DEC is far away). */
    {
        const uint32_t nops[11] = {UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x38600000),
                                   UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000),
                                   UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)};
        CHECK(build_at(nops, 11, dec_handler_row.words, 2, DEC_VEC, GC_PROFILE_HOMEBREW_INT, &m));
        CHECK(gc_advance(m, DEC_RETIRED, &pr) == GC_OK && pr.retired == DEC_RETIRED && pr.pc == ENTRY + 4u * DEC_RETIRED);
        CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[6] == 0 && snap[0] == MSR_EE && snap[11] == 0);
        gc_destroy(m);
    }
    return 0;
}

/* External first, DEC held. Both requests are present before fetch 8 (the line is raised before the call): the
 * external vector is entered first with SRR0 of main word 8 and the decrementer request stays latched (slot 11).
 * With the line dropped, the handler's rfi restores EE and the held request is taken next, at the decrementer vector,
 * where this program has no handler (a refused word, nothing retired): taken counters one and one, request cleared.
 * Control: with the line still raised after the rfi the external vector is entered again and the request stays held. */
static int int_dec_priority(void) {
    gc_machine *m = NULL; gc_progress pr; uint32_t snap[16];
    CHECK(build(dec_main_row.words, 11, handler_row.words, 2, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_advance(m, DEC_BEFORE, &pr) == GC_OK && pr.retired == DEC_BEFORE && pr.pc == DEC_SRR0);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[11] == 1 && snap[4] == 0 && snap[6] == 0); /* latched, nothing taken */
    CHECK(gc_test_int_set_line(m, 1) == 1);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == VEC_EXT + 4u);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == 1 && snap[6] == 0 && snap[11] == 1 && snap[1] == DEC_SRR0);
    /* rfi with the line still raised: external again first, the request is not taken, not cancelled. */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == DEC_SRR0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == VEC_EXT + 4u);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == 2 && snap[6] == 0 && snap[11] == 1);
    /* Line dropped: the rfi returns and the held request is taken on the next call. */
    CHECK(gc_test_int_set_line(m, 0) == 1);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == DEC_SRR0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 0 && pr.stop == GC_UNSUPPORTED && pr.pc == DEC_VEC);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == 2 && snap[6] == 1 && snap[11] == 0 && snap[1] == DEC_SRR0);
    CHECK(snap[2] == DEC_SRR1 && snap[0] == DEC_ENTRY_MSR);
    gc_destroy(m);
    return 0;
}

/* The test clock seam rebases the decrementer: it neither fabricates nor loses a request, and a refused call
 * changes nothing. Without the rebase a jump of the time base to 1000 would make the written zero cross at once; with
 * it the crossing is one time-base tick after the new time (the oracle's zero-value deadline, four fetches). */
#define SEAM_DEADLINE 4u /* ref:dec_deadline_w0_i0 */
static int int_dec_seam(void) {
    gc_machine *m = NULL; gc_progress pr; uint32_t snap[16]; uint64_t hash;
    CHECK(build_at(dec_main_row.words, 11, dec_handler_row.words, 2, DEC_VEC, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_advance(m, 5, &pr) == GC_OK && pr.retired == 5); /* the write (index 4) has retired; time base 1 */
    hash = gc_test_int_state_hash(m);
    CHECK(gc_test_time_set_ticks(m, UINT64_MAX) == 0 && gc_test_int_state_hash(m) == hash); /* refusal: no write */
    CHECK(gc_test_time_set_ticks(m, 12u * 1000u) == 1 && gc_test_vi_consistent(m) == 1);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[11] == 0 && snap[8] == 0 && snap[9] == 1000u && snap[10] == 0);
    CHECK(gc_advance(m, SEAM_DEADLINE - 1u, &pr) == GC_OK && pr.retired == SEAM_DEADLINE - 1u);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[6] == 0 && snap[11] == 0 && gc_test_vi_consistent(m) == 1);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[6] == 0 && snap[11] == 1); /* latched, entry on the next fetch */
    /* A latched request survives a rebase unchanged: it is not lost, and not duplicated. */
    CHECK(gc_test_time_set_ticks(m, 12u * 5000u) == 1 && gc_test_vi_consistent(m) == 1);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[11] == 1);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == DEC_VEC + 4u);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[6] == 1 && snap[7] == 0 && snap[11] == 0);
    gc_destroy(m);
    return 0;
}

/* The settle arithmetic on the state itself (hand-derived from the closed form, not from output): a stall across
 * many 2^32 epochs yields one request and a settled anchor on the last crossing, settling early or late gives the
 * same settled copy and hash, a write never clears the latch, and the sign bit refuses the write unchanged. */
static int int_dec_settle(void) {
    gc_intr s, a, b;
    const uint64_t epoch = UINT64_C(1) << 32;
    intr_reset(&s);
    CHECK(s.dec_value == UINT32_C(0xFFFFFFFF) && s.dec_anchor == 0 && s.dec_pending == 0 && intr_dec_crossing(&s) == epoch);
    CHECK(intr_dec_read(&s, 5) == UINT32_C(0xFFFFFFFA));
    /* Just before and exactly at the first crossing (time base 2^32 reads all ones again). */
    a = s; intr_dec_settle(&a, epoch - 1u); CHECK(a.dec_pending == 0 && a.dec_anchor == 0);
    a = s; intr_dec_settle(&a, epoch); CHECK(a.dec_pending == 1 && a.dec_anchor == epoch && intr_dec_read(&a, epoch) == UINT32_C(0xFFFFFFFF));
    /* A stall across three epochs and a few ticks: one request, anchor on the last crossing. */
    a = s; intr_dec_settle(&a, 3u * epoch + 5u);
    CHECK(a.dec_pending == 1 && a.dec_anchor == 3u * epoch && a.dec_value == UINT32_C(0xFFFFFFFF));
    CHECK(intr_dec_read(&a, 3u * epoch + 5u) == UINT32_C(0xFFFFFFFA) && intr_dec_crossing(&a) == 4u * epoch);
    /* Settled early or late: equal copies, equal hashes, the original untouched. */
    a = s; intr_dec_settle(&a, epoch + 7u);
    b = intr_dec_settled(&a, 3u * epoch + 5u);
    a = intr_dec_settled(&s, 3u * epoch + 5u);
    CHECK(intr_hash(&a) == intr_hash(&b) && s.dec_pending == 0 && s.dec_anchor == 0);
    /* Taking the request clears the one bit; a write settles first and never clears it; sign bit refused unchanged. */
    a = intr_dec_settled(&s, epoch + 1u);
    CHECK(a.dec_pending == 1);
    CHECK(intr_dec_write(&a, epoch + 1u, 10u) == 1 && a.dec_pending == 1 && a.dec_anchor == epoch + 1u && a.dec_value == 10u);
    b = a;
    CHECK(intr_dec_write(&a, epoch + 2u, UINT32_C(0x80000000)) == 0 && intr_hash(&a) == intr_hash(&b));
    CHECK(intr_dec_write(&a, epoch + 2u, UINT32_C(0xFFFFFFFF)) == 0 && intr_hash(&a) == intr_hash(&b));
    CHECK(intr_dec_write(&a, epoch + 2u, UINT32_C(0x7FFFFFFF)) == 1 && a.dec_pending == 1 && a.dec_value == UINT32_C(0x7FFFFFFF));
    a.msr = GC_MSR_EE;
    CHECK(intr_pending(&a, epoch + 2u) == GC_INT_VECTOR_BASE + GC_INT_OFFSET_DEC);
    CHECK(intr_enter(&a, 0x80003120u, GC_INT_VECTOR_BASE + GC_INT_OFFSET_DEC) == GC_INT_VECTOR_BASE + GC_INT_OFFSET_DEC);
    CHECK(a.dec_pending == 0 && a.taken_dec == 1 && a.taken_ext == 0 && a.msr == 0 && a.srr0 == 0x80003120u && a.srr1 == GC_MSR_EE);
    a.line = 1; a.msr = GC_MSR_EE; a.dec_pending = 1;
    CHECK(intr_pending(&a, epoch + 2u) == GC_INT_VECTOR_BASE + GC_INT_OFFSET_EXT); /* external first */
    return 0;
}

/* Scenario facts of the VI line tracer (oracle scenario vi_tracer, program int_vi_main with handler int_vi_handler): the
 * guest sets r7 to the hardware base, stores the VI bit into the PI mask, programs DI0 for VCT 2 and HCT 1 with the
 * enable bit, stores EE at index 9 and spins at word 10. The DI0 status is set at tick 30,888 (half-line 2), the line
 * is (status and enable), the mask passes it, and the external vector is entered before fetch 10,296 with the SRR0 of
 * the spin. The handler reads the PI cause (the VI bit plus the project constant), acknowledges at the source by
 * storing DI0 high with the status bit clear and the enable kept, and returns; nothing enters again. */
#define PI_CAUSE_ADDR UINT32_C(0xCC003000) /* ref:pi_cause_addr */
#define PI_MASK_ADDR UINT32_C(0xCC003004) /* ref:pi_mask_addr */
#define PI_VI_BIT UINT32_C(0x00000100) /* ref:pi_vi_bit */
#define PI_BIT16 UINT32_C(0x00010000) /* ref:pi_bit16 */
#define PI_MASK_WIDTH UINT32_C(0x00003FFF) /* ref:pi_mask_width */
#define PI_MASK_RESET 0u /* ref:pi_mask_reset */
#define VI_BEFORE 10296u /* ref:sc_vi_tracer_d0_before */
#define VI_VEC UINT32_C(0x80000500) /* ref:sc_vi_tracer_d0_vec */
#define VI_SRR0 UINT32_C(0x80003128) /* ref:sc_vi_tracer_d0_srr0 */
#define VI_SRR1 UINT32_C(0x00008000) /* ref:sc_vi_tracer_d0_srr1 */
#define VI_ENTRY_MSR UINT32_C(0x00000000) /* ref:sc_vi_tracer_d0_msr */
#define VI_CAUSE UINT32_C(0x00010100) /* ref:sc_vi_tracer_cause */
#define VI_TAKEN 1u /* ref:sc_vi_tracer_ext */
#define VI_RETIRED 10304u /* ref:sc_vi_tracer_retired */
#define VI_END_PC UINT32_C(0x80003128) /* ref:sc_vi_tracer_pc */
#define VI_END_MSR UINT32_C(0x00008000) /* ref:sc_vi_tracer_msr */
#define VI_END_TICKS 30912u /* ref:sc_vi_tracer_ticks */
static const struct { const char *name; uint32_t words[11]; } vi_main_row =
    {"int_vi_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600100), UINT32_C(0x90673004), UINT32_C(0x38800001),
                     UINT32_C(0xB0872032), UINT32_C(0x38801002), UINT32_C(0xB0872030), UINT32_C(0x3C600000),
                     UINT32_C(0x60638000), UINT32_C(0x7C600124), UINT32_C(0x48000000)}};
static const struct { const char *name; uint32_t words[4]; } vi_handler_row =
    {"int_vi_handler", {UINT32_C(0x81073000), UINT32_C(0x39201002), UINT32_C(0xB1272030), UINT32_C(0x4C000064)}};

/* Retire `count` instructions in calls of at most 4096 (the budget cap); returns 1 on success. */
static int run_instructions(gc_machine *m, uint32_t count, uint64_t *retired) {
    gc_progress pr;
    while (count) {
        const uint32_t step = count > 4096u ? 4096u : count;
        CHECK(gc_advance(m, step, &pr) == GC_OK && pr.retired == step && pr.stop == GC_BUDGET_EXHAUSTED);
        *retired += step; count -= step;
    }
    return 1;
}

/* Negative controls of the line: the same program with a wrong value in one register of the chain never enters
 * (a mask that does not name the VI bit, then a DI0 with the enable bit clear). Both leave the status set or the line
 * unmasked, so only the formula (status and enable and mask) can separate them from the tracer. */
static int vi_variant_never_enters(uint32_t mask_word, uint32_t high_word, uint32_t expected_mask) {
    uint32_t words[11]; gc_machine *m = NULL; uint64_t retired = 0; uint32_t snap[16];
    memcpy(words, vi_main_row.words, sizeof(words));
    words[1] = mask_word; words[5] = high_word;
    CHECK(build_at(words, 11, vi_handler_row.words, 4, VI_VEC, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(run_instructions(m, VI_BEFORE + 64u, &retired));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == 0 && snap[5] == 0 && snap[0] == MSR_EE && snap[13] == expected_mask);
    gc_destroy(m);
    return 0;
}

/* One VI source to one external entry at the oracle's index through the real loop: the display interrupt of DI0, the PI
 * mask and the enable bit pass the level, the handler reads the cause and acknowledges at the source, the line falls
 * and nothing re-enters. */
static int int_lines_tracer(void) {
    gc_machine *m = NULL; gc_progress pr; gc_registers regs; uint32_t snap[16]; uint64_t ticks, retired = 0;
    CHECK(sizeof(vi_main_row.words) / 4 == 11 && sizeof(vi_handler_row.words) / 4 == 4 && VI_END_PC == VI_SRR0);
    CHECK(PI_MASK_ADDR == PI_CAUSE_ADDR + 4u && VI_CAUSE == (PI_BIT16 | PI_VI_BIT) && PI_MASK_RESET == 0u);
    CHECK(build_at(vi_main_row.words, 11, vi_handler_row.words, 4, VI_VEC, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[13] == PI_MASK_RESET && snap[14] == 0 && snap[15] == 0);
    /* One instruction short of the entry index: nothing taken, the mask holds the VI bit, EE is set. */
    CHECK(run_instructions(m, VI_BEFORE - 1u, &retired));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == 0 && snap[0] == MSR_EE && snap[13] == PI_VI_BIT && snap[13] <= PI_MASK_WIDTH);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.pc == VI_SRR0 && regs.gpr[7] == UINT32_C(0xCC000000));
    CHECK(regs.gpr[7] + 0x3000u == PI_CAUSE_ADDR);
    /* The instruction before the boundary tick retires and the entry is not early (the call starting at fetch 10,295 still
     * runs the spin). */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == VI_SRR0);
    retired += 1;
    CHECK(retired == VI_BEFORE && gc_test_int_snapshot(m, snap) == 1 && snap[4] == 0);
    /* The next call enters before its first fetch (index 10,296) and retires the handler's load of the cause. */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == VI_VEC + 4u);
    retired += 1;
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[8] == VI_CAUSE && regs.pc == VI_VEC + 4u);
    CHECK(gc_test_int_snapshot(m, snap) == 1);
    CHECK(snap[1] == VI_SRR0 && snap[2] == VI_SRR1 && snap[0] == VI_ENTRY_MSR && snap[4] == VI_TAKEN && snap[5] == 0 && snap[6] == 0);
    /* li, then the acknowledging store: the line falls at the source. */
    CHECK(gc_advance(m, 2, &pr) == GC_OK && pr.retired == 2 && pr.pc == VI_VEC + 12u);
    retired += 2;
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == VI_TAKEN && snap[0] == VI_ENTRY_MSR);
    /* The rfi restores EE and returns to the spin; the line is down, so nothing enters again. */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == VI_SRR0);
    retired += 1;
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[0] == VI_END_MSR && snap[4] == VI_TAKEN);
    CHECK(run_instructions(m, VI_RETIRED - (uint32_t)retired, &retired) && retired == VI_RETIRED);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.pc == VI_END_PC && regs.gpr[8] == VI_CAUSE);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == VI_TAKEN && snap[0] == VI_END_MSR && snap[13] == PI_VI_BIT);
    CHECK(ticks_of(m, &ticks) == 0 && ticks == VI_END_TICKS && ticks == (uint64_t)K_TICKS * VI_RETIRED);
    gc_destroy(m);
    /* Controls: a mask naming only the SI bit (li r3,8), and DI0 with the enable bit clear (li r4,2), never enter. */
    CHECK(vi_variant_never_enters(UINT32_C(0x38600008), vi_main_row.words[5], 0x8u) == 0);
    CHECK(vi_variant_never_enters(vi_main_row.words[1], UINT32_C(0x38800002), PI_VI_BIT) == 0);
    return 0;
}

/* Scenario facts of the SI line tracer (oracle scenario si_tracer, program int_si_main with handler int_si_handler): the guest
 * stores the SI bit into the PI mask, sets EE at index 7 and starts one manual transfer on channel 0 (transfer-complete mask
 * on, no pad on the port) with the SICOMCSR store of index 8; the transfer completes inside that store, TCINT is set, and
 * the first fetch after it (index 9) enters the external vector with the SRR0 of the spin. The handler reads the cause (the
 * SI bit plus the constant), acknowledges by clearing TCINT at its source and returns; nothing enters again. */
#define PI_SI_BIT UINT32_C(0x00000008) /* ref:pi_si_bit */
#define PI_MASK_ALL_ONES_STORED UINT32_C(0x00003FFF) /* ref:pi_mask_store_all_ones */
#define SI_BEFORE 9u /* ref:sc_si_tracer_d0_before */
#define SI_VEC UINT32_C(0x80000500) /* ref:sc_si_tracer_d0_vec */
#define SI_SRR0 UINT32_C(0x80003124) /* ref:sc_si_tracer_d0_srr0 */
#define SI_SRR1 UINT32_C(0x00008000) /* ref:sc_si_tracer_d0_srr1 */
#define SI_ENTRY_MSR UINT32_C(0x00000000) /* ref:sc_si_tracer_d0_msr */
#define SI_CAUSE UINT32_C(0x00010008) /* ref:sc_si_tracer_cause */
#define SI_TAKEN 1u /* ref:sc_si_tracer_ext */
#define SI_RETIRED 17u /* ref:sc_si_tracer_retired */
#define SI_END_PC UINT32_C(0x80003124) /* ref:sc_si_tracer_pc */
#define SI_END_MSR UINT32_C(0x00008000) /* ref:sc_si_tracer_msr */
#define SI_END_TICKS 51u /* ref:sc_si_tracer_ticks */
static const struct { const char *name; uint32_t words[10]; } si_main_row =
    {"int_si_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600008), UINT32_C(0x90673004), UINT32_C(0x3C604003),
                     UINT32_C(0x60630801), UINT32_C(0x3C800000), UINT32_C(0x60848000), UINT32_C(0x7C800124),
                     UINT32_C(0x90676434), UINT32_C(0x48000000)}};
static const struct { const char *name; uint32_t words[4]; } si_handler_row =
    {"int_si_handler", {UINT32_C(0x81073000), UINT32_C(0x3D20C000), UINT32_C(0x91276434), UINT32_C(0x4C000064)}};

/* The same program with one word replaced never enters: a mask naming only the VI bit, then a SICOMCSR word with the
 * transfer-complete mask bit clear (TCINT is set by the transfer but the mask drops it). */
static int si_variant_never_enters(size_t word_index, uint32_t word, uint32_t expected_mask) {
    uint32_t words[10]; gc_machine *m = NULL; uint64_t retired = 0; uint32_t snap[16];
    memcpy(words, si_main_row.words, sizeof(words));
    words[word_index] = word;
    CHECK(build_at(words, 10, si_handler_row.words, 4, SI_VEC, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(run_instructions(m, 64u, &retired));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == 0 && snap[5] == 0 && snap[0] == MSR_EE && snap[13] == expected_mask);
    gc_destroy(m);
    return 0;
}

/* One SI transfer completion to one external entry at the oracle's index: the line is TCINT and the transfer-complete mask,
 * the PI mask passes it, the cause carries the SI bit, the acknowledge at the source drops the line and nothing re-enters. */
static int int_si_line_tracer(void) {
    gc_machine *m = NULL; gc_progress pr; gc_registers regs; uint32_t snap[16]; uint64_t ticks, retired = 0;
    CHECK(sizeof(si_main_row.words) / 4 == 10 && sizeof(si_handler_row.words) / 4 == 4 && SI_END_PC == SI_SRR0);
    CHECK(SI_CAUSE == (PI_BIT16 | PI_SI_BIT) && PI_MASK_ALL_ONES_STORED == PI_MASK_WIDTH);
    CHECK(build_at(si_main_row.words, 10, si_handler_row.words, 4, SI_VEC, GC_PROFILE_HOMEBREW_INT, &m));
    /* Through the mtmsr (index 7): EE set, mask holds the SI bit, nothing taken. */
    CHECK(run_instructions(m, SI_BEFORE - 1u, &retired));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == 0 && snap[0] == MSR_EE && snap[13] == PI_SI_BIT);
    /* The SICOMCSR store (index 8) retires; the entry is before the next fetch, taken by the next call, not this one. */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == SI_SRR0);
    retired += 1;
    CHECK(retired == SI_BEFORE && gc_test_int_snapshot(m, snap) == 1 && snap[4] == 0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == SI_VEC + 4u);
    retired += 1;
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[8] == SI_CAUSE && regs.pc == SI_VEC + 4u);
    CHECK(gc_test_int_snapshot(m, snap) == 1);
    CHECK(snap[1] == SI_SRR0 && snap[2] == SI_SRR1 && snap[0] == SI_ENTRY_MSR && snap[4] == SI_TAKEN && snap[5] == 0 && snap[6] == 0);
    /* lis, then the store that clears TCINT at its source: the line falls. */
    CHECK(gc_advance(m, 2, &pr) == GC_OK && pr.retired == 2 && pr.pc == SI_VEC + 12u);
    retired += 2;
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == SI_SRR0);
    retired += 1;
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[0] == SI_END_MSR && snap[4] == SI_TAKEN);
    CHECK(run_instructions(m, SI_RETIRED - (uint32_t)retired, &retired) && retired == SI_RETIRED);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.pc == SI_END_PC && regs.gpr[8] == SI_CAUSE);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[4] == SI_TAKEN && snap[0] == SI_END_MSR && snap[13] == PI_SI_BIT);
    CHECK(ticks_of(m, &ticks) == 0 && ticks == SI_END_TICKS && ticks == (uint64_t)K_TICKS * SI_RETIRED);
    gc_destroy(m);
    /* Controls: a VI-only mask (li r3,0x100), and a SICOMCSR word with the transfer-complete mask bit clear (lis r3,3). */
    CHECK(si_variant_never_enters(1, UINT32_C(0x38600100), PI_VI_BIT) == 0);
    CHECK(si_variant_never_enters(3, UINT32_C(0x3C600003), PI_SI_BIT) == 0);
    return 0;
}

/* VI offset 0x6C (oracle row int_vi6c_main): on the interrupt profile only, a halfword store keeps bit 0 and a halfword load reads
 * it back (the guest stores 1, 0xFFFE and 0xFFFF and loads after each: readbacks 1, 0 and 1), the register resets to 0, and no
 * timing effect exists. Offset 0x6E stays a hole, so every 32-bit access at 0x6C or 0x68 faults, and on every legacy profile the
 * halfword access at 0x6C faults exactly as before. The reset value is project-defined: libogc says 0, Dolphin says 1. */
#define VI_6C_OFFSET 0x6Cu /* ref:vi_6c_offset */
#define VI_6C_ADDR UINT32_C(0xCC00206C) /* ref:vi_6c_addr */
#define VI_6C_MASK UINT32_C(0x00000001) /* ref:vi_6c_mask */
#define VI_6C_RESET 0u /* ref:vi_6c_reset */
#define VI_6E_HOLE 0x6Eu /* ref:vi_6e_hole */
#define VI_6C_READ_1 1u /* ref:vi_6c_readback_1 */
#define VI_6C_READ_2 0u /* ref:vi_6c_readback_2 */
#define VI_6C_READ_3 1u /* ref:vi_6c_readback_3 */
_Static_assert(GC_VI_6C_OFFSET == VI_6C_OFFSET && GC_VI_6C_MASK == VI_6C_MASK, "the library constants follow the tagged ones");
static const struct { const char *name; uint32_t words[11]; } vi6c_main_row =
    {"int_vi6c_main", {UINT32_C(0x3CE0CC00), UINT32_C(0x38600001), UINT32_C(0xB067206C), UINT32_C(0xA107206C),
                       UINT32_C(0x3860FFFE), UINT32_C(0xB067206C), UINT32_C(0xA127206C), UINT32_C(0x3860FFFF),
                       UINT32_C(0xB067206C), UINT32_C(0xA147206C), UINT32_C(0x60000000)}};

/* The same access program on any profile: r7 is the hardware base, r3 is 1, optionally the register is stored (index 2), then the
 * access word. The access stops with a memory fault at that instruction: nothing retired, registers, interrupt hash, SI hash and
 * ticks unchanged, and on the interrupt profile the stored register keeps its value. */
static int vi6c_access_faults(gc_profile_id profile, int pre_store, uint32_t access_word) {
    gc_machine *m = NULL; gc_progress pr; gc_registers before, after; uint32_t snap[16]; uint64_t hash_int, hash_si, t0 = 0, t1 = 0;
    const uint32_t program[] = {UINT32_C(0x3CE0CC00), UINT32_C(0x38600001), UINT32_C(0xB067206C), access_word, UINT32_C(0x60000000)};
    const uint32_t before_access = pre_store ? 3u : 2u;
    uint32_t words[5];
    memcpy(words, program, sizeof(words));
    if (!pre_store) { words[2] = access_word; words[3] = UINT32_C(0x60000000); } /* the access takes index 2 */
    CHECK(build(words, COUNT(words), NULL, 0, profile, &m));
    CHECK(gc_advance(m, before_access, &pr) == GC_OK && pr.retired == before_access && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &before) == GC_OK && before.gpr[7] == UINT32_C(0xCC000000) && before.gpr[3] == 1u);
    hash_int = gc_test_int_state_hash(m); hash_si = gc_test_si_state_hash(m);
    if (profile >= GC_PROFILE_HOMEBREW_VI) CHECK(ticks_of(m, &t0) == 0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_MEMORY_FAULT && pr.retired == 0 && pr.instruction == access_word);
    CHECK(gc_read_registers(m, &after) == GC_OK && memcmp(&before, &after, sizeof(before)) == 0 && pr.pc == before.pc);
    CHECK(gc_test_int_state_hash(m) == hash_int && gc_test_si_state_hash(m) == hash_si);
    if (profile >= GC_PROFILE_HOMEBREW_VI) CHECK(ticks_of(m, &t1) == 0 && t1 == t0);
    if (profile == GC_PROFILE_HOMEBREW_INT) CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[14] == (pre_store ? 1u : 0u));
    gc_destroy(m);
    return 0;
}

static int int_vi_6c_tracer(void) {
    gc_machine *m = NULL; gc_progress pr; gc_registers regs; uint32_t snap[16]; uint64_t hash0, hash1, ticks;
    static const uint32_t bad_forms[] = {
        UINT32_C(0x8107206C), /* lwz r8,0x206C(r7): a 32-bit load at 0x6C */
        UINT32_C(0x9067206C), /* stw r3,0x206C(r7): a 32-bit store at 0x6C */
        UINT32_C(0x81072068), /* lwz r8,0x2068(r7): the second half 0x6A is a hole */
        UINT32_C(0x90672068), /* stw r3,0x2068(r7) */
        UINT32_C(0xA107206E), /* lhz r8,0x206E(r7): the hole after the register */
        UINT32_C(0xB067206E), /* sth r3,0x206E(r7) */
        UINT32_C(0xA107206D), /* lhz r8,0x206D(r7): misaligned */
        UINT32_C(0xB067206D), /* sth r3,0x206D(r7): misaligned */
        UINT32_C(0x9867206C), /* stb r3,0x206C(r7): a byte store */
    };
    CHECK(sizeof(vi6c_main_row.words) / 4 == 11 && VI_6E_HOLE == VI_6C_OFFSET + 2u && VI_6C_ADDR == UINT32_C(0xCC002000) + VI_6C_OFFSET);
    CHECK(build(vi6c_main_row.words, 11, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[14] == VI_6C_RESET && snap[15] == 0);
    hash0 = gc_test_int_state_hash(m);
    /* lis, li, sth: the register holds 1 and the interrupt hash moved with it; lhz reads it back. */
    CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[7] + 0x206Cu == VI_6C_ADDR);
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[14] == 1u);
    hash1 = gc_test_int_state_hash(m);
    CHECK(hash1 != hash0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[8] == VI_6C_READ_1);
    /* 0xFFFE: bit 0 is clear, the register reads 0 (the mask drops the other fifteen bits). */
    CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[9] == VI_6C_READ_2 && regs.gpr[3] == UINT32_C(0xFFFFFFFE));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[14] == VI_6C_READ_2);
    CHECK(gc_test_int_state_hash(m) == hash0); /* back to the reset value, so the hash is the reset hash again */
    /* 0xFFFF: bit 0 is set, the register reads 1. */
    CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[10] == VI_6C_READ_3 && regs.gpr[3] == UINT32_C(0xFFFFFFFF));
    CHECK(gc_test_int_snapshot(m, snap) == 1 && snap[14] == VI_6C_READ_3 && (snap[14] & ~VI_6C_MASK) == 0);
    CHECK(gc_test_int_state_hash(m) == hash1);
    /* No timing effect: eleven instructions, exactly the model clock, no entry (the register is not a line). */
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1);
    CHECK(ticks_of(m, &ticks) == 0 && ticks == (uint64_t)K_TICKS * 11u && gc_test_int_snapshot(m, snap) == 1 && snap[4] == 0);
    /* A reset restores the reset value. */
    CHECK(gc_reset(m) == GC_OK && gc_test_int_snapshot(m, snap) == 1 && snap[14] == VI_6C_RESET && gc_test_int_state_hash(m) == hash0);
    gc_destroy(m); m = NULL;
    /* Every malformed form faults unchanged on the interrupt profile, with the register stored (pre_store) and not stored. */
    for (size_t i = 0; i < COUNT(bad_forms); ++i) {
        CHECK(vi6c_access_faults(GC_PROFILE_HOMEBREW_INT, 1, bad_forms[i]) == 0);
        CHECK(vi6c_access_faults(GC_PROFILE_HOMEBREW_INT, 0, bad_forms[i]) == 0);
    }
    /* On every legacy profile the halfword load and store at 0x6C fault exactly as before (the VI profile and the SI profile
     * have the VI block and the flat profile has no window at all; the synthetic profile has no halfword forms, so only its word
     * access is exercised), and so does the word access. */
    for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
        if (legacy_profiles[i] != GC_PROFILE_SYNTHETIC) {
            CHECK(vi6c_access_faults(legacy_profiles[i], 0, UINT32_C(0xA107206C)) == 0); /* lhz r8,0x206C(r7) */
            CHECK(vi6c_access_faults(legacy_profiles[i], 0, UINT32_C(0xB067206C)) == 0); /* sth r3,0x206C(r7) */
        }
        CHECK(vi6c_access_faults(legacy_profiles[i], 0, UINT32_C(0x8107206C)) == 0); /* lwz r8,0x206C(r7) */
    }
    return 0;
}

/* One access to the PI block from a program that first loads r7 with the hardware base and r3 with all ones (three words).
 * On a profile that has no PI rows, and for every malformed form on the interrupt profile, the access stops with a memory
 * fault at that instruction: nothing retired, registers, interrupt hash, SI hash and ticks unchanged. */
static int pi_access_faults(gc_profile_id profile, uint32_t access_word) {
    gc_machine *m = NULL; gc_progress pr; gc_registers before, after; uint64_t hash_int, hash_si, t0 = 0, t1 = 0;
    const uint32_t program[] = {UINT32_C(0x3CE0CC00), UINT32_C(0x3C60FFFF), UINT32_C(0x6063FFFF), access_word, UINT32_C(0x60000000)};
    CHECK(build(program, COUNT(program), NULL, 0, profile, &m));
    CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &before) == GC_OK && before.gpr[7] == UINT32_C(0xCC000000) && before.gpr[3] == UINT32_C(0xFFFFFFFF));
    hash_int = gc_test_int_state_hash(m); hash_si = gc_test_si_state_hash(m);
    if (profile >= GC_PROFILE_HOMEBREW_VI) CHECK(ticks_of(m, &t0) == 0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_MEMORY_FAULT && pr.retired == 0 && pr.instruction == access_word);
    CHECK(gc_read_registers(m, &after) == GC_OK && memcmp(&before, &after, sizeof(before)) == 0 && pr.pc == before.pc);
    CHECK(gc_test_int_state_hash(m) == hash_int && gc_test_si_state_hash(m) == hash_si);
    if (profile >= GC_PROFILE_HOMEBREW_VI) CHECK(ticks_of(m, &t1) == 0 && t1 == t0);
    gc_destroy(m);
    return 0;
}

/* PI width, hole and legacy behavior. Legacy profiles: a 32-bit load of the cause and a 32-bit store of the mask fault as
 * before this phase. Interrupt profile: the same two accesses work (cause idle 0x10000, mask stored under bits 0 to 13, a
 * cause store ignored with the interrupt hash unchanged); the 8-bit, 16-bit and misaligned forms of both registers and a
 * 32-bit access at offset 8 fault with nothing changed. */
static int int_pi_legacy_faults_tracer(void) {
    static const uint32_t forms[] = {
        UINT32_C(0x81073002), /* lwz r8,0x3002(r7): misaligned cause */
        UINT32_C(0x81073006), /* lwz r8,0x3006(r7): misaligned mask */
        UINT32_C(0x81073008), /* lwz r8,0x3008(r7): the first offset past the block */
        UINT32_C(0x81073010), /* lwz r8,0x3010(r7): a hole */
        UINT32_C(0x90673008), /* stw r3,0x3008(r7) */
        UINT32_C(0x90673006), /* stw r3,0x3006(r7): misaligned mask */
        UINT32_C(0xA1073000), /* lhz r8,0x3000(r7): 16-bit cause */
        UINT32_C(0xA1073004), /* lhz r8,0x3004(r7): 16-bit mask */
        UINT32_C(0xB0673000), /* sth r3,0x3000(r7) */
        UINT32_C(0xB0673004), /* sth r3,0x3004(r7) */
        UINT32_C(0x98673000), /* stb r3,0x3000(r7) */
        UINT32_C(0x98673004), /* stb r3,0x3004(r7) */
    };
    for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
        CHECK(pi_access_faults(legacy_profiles[i], UINT32_C(0x81073000)) == 0); /* lwz r8,0x3000(r7): the cause */
        CHECK(pi_access_faults(legacy_profiles[i], UINT32_C(0x90673004)) == 0); /* stw r3,0x3004(r7): the mask */
    }
    for (size_t i = 0; i < COUNT(forms); ++i) CHECK(pi_access_faults(GC_PROFILE_HOMEBREW_INT, forms[i]) == 0);
    /* The interrupt profile: the good forms. Store all ones to the cause (ignored), read it, store all ones to the mask,
     * read it back masked to bits 0 to 13. */
    {
        gc_machine *m = NULL; gc_progress pr; gc_registers regs; uint32_t snap[16]; uint64_t hash;
        const uint32_t program[] = {UINT32_C(0x3CE0CC00), UINT32_C(0x3C60FFFF), UINT32_C(0x6063FFFF),
                                    UINT32_C(0x90673000), /* stw r3,0x3000(r7): cause store, ignored */
                                    UINT32_C(0x81073000), /* lwz r8,0x3000(r7) */
                                    UINT32_C(0x90673004), /* stw r3,0x3004(r7): mask store of all ones */
                                    UINT32_C(0x81273004), /* lwz r9,0x3004(r7) */
                                    UINT32_C(0x60000000)};
        CHECK(build(program, COUNT(program), NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
        CHECK(gc_advance(m, 3, &pr) == GC_OK && pr.retired == 3);
        hash = gc_test_int_state_hash(m);
        CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && gc_test_int_state_hash(m) == hash); /* cause store: no change */
        CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1);
        CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[8] == PI_BIT16);
        CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1);
        CHECK(gc_test_int_state_hash(m) != hash && gc_test_int_snapshot(m, snap) == 1 && snap[13] == PI_MASK_ALL_ONES_STORED);
        CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1);
        CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[9] == PI_MASK_ALL_ONES_STORED && regs.gpr[9] <= PI_MASK_WIDTH);
        CHECK(gc_reset(m) == GC_OK && gc_test_int_snapshot(m, snap) == 1 && snap[13] == PI_MASK_RESET);
        gc_destroy(m);
    }
    return 0;
}

/* The public inspector (oracle scenario probes, rows int_vi_main with int_vi_handler, int_dec_main with int_dec_handler and
 * int_dec_latch_main): the state is read after n retired instructions, before the delivery check of fetch n. The layout is a
 * project-defined interface contract (size 56, the twelve offsets and the three pending bits are tagged and the library asserts
 * them), the machine is not changed by a read (interrupt hash and registers equal before and after), a refusal leaves the caller's
 * struct untouched and a success writes every byte (the struct is poisoned first, so zero flags and reserved words are proof). */
#define INT_STATE_SIZE 56u /* ref:int_state_size */
#define OFF_STRUCT_SIZE 0u /* ref:int_state_off_struct_size */
#define OFF_FLAGS 4u /* ref:int_state_off_flags */
#define OFF_MSR 8u /* ref:int_state_off_msr */
#define OFF_SRR0 12u /* ref:int_state_off_srr0 */
#define OFF_SRR1 16u /* ref:int_state_off_srr1 */
#define OFF_DEC 20u /* ref:int_state_off_dec */
#define OFF_INTSR 24u /* ref:int_state_off_intsr */
#define OFF_INTMR 28u /* ref:int_state_off_intmr */
#define OFF_PENDING 32u /* ref:int_state_off_pending */
#define OFF_RESERVED 36u /* ref:int_state_off_reserved */
#define OFF_TAKEN_EXT 40u /* ref:int_state_off_taken_ext */
#define OFF_TAKEN_DEC 48u /* ref:int_state_off_taken_dec */
#define BIT_EXTERNAL UINT32_C(1) /* ref:int_pending_external */
#define BIT_DECREMENTER UINT32_C(2) /* ref:int_pending_decrementer */
#define BIT_DELIVERABLE UINT32_C(4) /* ref:int_pending_deliverable */
typedef struct { uint32_t msr, srr0, srr1, dec, intsr, intmr, pending; uint64_t taken_ext, taken_dec; } int_expect;

static const int_expect E_VI_ENTRY = {
    UINT32_C(0x00008000) /* ref:sc_vi_tracer_p0_msr */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p0_srr0 */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p0_srr1 */,
    UINT32_C(0xFFFFF5F1) /* ref:sc_vi_tracer_p0_dec */,
    UINT32_C(0x00010100) /* ref:sc_vi_tracer_p0_intsr */,
    UINT32_C(0x00000100) /* ref:sc_vi_tracer_p0_intmr */,
    UINT32_C(0x00000005) /* ref:sc_vi_tracer_p0_pending */,
    0u /* ref:sc_vi_tracer_p0_ext */,
    0u /* ref:sc_vi_tracer_p0_dectaken */};

static const int_expect E_VI_HANDLER = {
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p1_msr */,
    UINT32_C(0x80003128) /* ref:sc_vi_tracer_p1_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_vi_tracer_p1_srr1 */,
    UINT32_C(0xFFFFF5F1) /* ref:sc_vi_tracer_p1_dec */,
    UINT32_C(0x00010100) /* ref:sc_vi_tracer_p1_intsr */,
    UINT32_C(0x00000100) /* ref:sc_vi_tracer_p1_intmr */,
    UINT32_C(0x00000001) /* ref:sc_vi_tracer_p1_pending */,
    1u /* ref:sc_vi_tracer_p1_ext */,
    0u /* ref:sc_vi_tracer_p1_dectaken */};

static const int_expect E_VI_END = {
    UINT32_C(0x00008000) /* ref:sc_vi_tracer_p2_msr */,
    UINT32_C(0x80003128) /* ref:sc_vi_tracer_p2_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_vi_tracer_p2_srr1 */,
    UINT32_C(0xFFFFF5EF) /* ref:sc_vi_tracer_p2_dec */,
    UINT32_C(0x00010000) /* ref:sc_vi_tracer_p2_intsr */,
    UINT32_C(0x00000100) /* ref:sc_vi_tracer_p2_intmr */,
    UINT32_C(0x00000000) /* ref:sc_vi_tracer_p2_pending */,
    1u /* ref:sc_vi_tracer_p2_ext */,
    0u /* ref:sc_vi_tracer_p2_dectaken */};

static const int_expect E_DEC_END = {
    UINT32_C(0x00008000) /* ref:sc_dec_tracer_p0_msr */,
    UINT32_C(0x80003120) /* ref:sc_dec_tracer_p0_srr0 */,
    UINT32_C(0x00008000) /* ref:sc_dec_tracer_p0_srr1 */,
    UINT32_C(0xFFFFFFFF) /* ref:sc_dec_tracer_p0_dec */,
    UINT32_C(0x00010000) /* ref:sc_dec_tracer_p0_intsr */,
    UINT32_C(0x00000000) /* ref:sc_dec_tracer_p0_intmr */,
    UINT32_C(0x00000000) /* ref:sc_dec_tracer_p0_pending */,
    0u /* ref:sc_dec_tracer_p0_ext */,
    1u /* ref:sc_dec_tracer_p0_dectaken */};


static const int_expect E_LATCH_HELD = {
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_msr */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_srr0 */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_srr1 */,
    UINT32_C(0xFFFFFFFF) /* ref:sc_dec_latch_p0_dec */,
    UINT32_C(0x00010000) /* ref:sc_dec_latch_p0_intsr */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p0_intmr */,
    UINT32_C(0x00000002) /* ref:sc_dec_latch_p0_pending */,
    0u /* ref:sc_dec_latch_p0_ext */,
    0u /* ref:sc_dec_latch_p0_dectaken */};

static const int_expect E_LATCH_DELIVERABLE = {
    UINT32_C(0x00008000) /* ref:sc_dec_latch_p1_msr */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p1_srr0 */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p1_srr1 */,
    UINT32_C(0x7FFFFFFE) /* ref:sc_dec_latch_p1_dec */,
    UINT32_C(0x00010000) /* ref:sc_dec_latch_p1_intsr */,
    UINT32_C(0x00000000) /* ref:sc_dec_latch_p1_intmr */,
    UINT32_C(0x00000006) /* ref:sc_dec_latch_p1_pending */,
    0u /* ref:sc_dec_latch_p1_ext */,
    0u /* ref:sc_dec_latch_p1_dectaken */};


static const struct { const char *name; uint32_t words[16]; } dec_latch_row =
    {"int_dec_latch_main", {UINT32_C(0x3C600000), UINT32_C(0x60630000), UINT32_C(0x7C7603A6), UINT32_C(0x60000000),
                            UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x3C607FFF), UINT32_C(0x6063FFFF),
                            UINT32_C(0x7C7603A6), UINT32_C(0x3C600000), UINT32_C(0x60638000), UINT32_C(0x7C600124),
                            UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000)}};

static void poison(gc_interrupt_state *s) { memset(s, 0xA5, sizeof(*s)); }

/* Read the inspector (poisoned first, the size set) and compare every field with the oracle's probe, checking that the read left
 * the interrupt hash and the registers as they were and that a second read returns the same bytes. */
static int check_state(gc_machine *m, const int_expect *e) {
    gc_interrupt_state s, again; gc_registers before, after; const uint64_t hash = gc_test_int_state_hash(m);
    CHECK(gc_read_registers(m, &before) == GC_OK);
    poison(&s); s.struct_size = (uint32_t)sizeof(s);
    CHECK(gc_read_interrupt_state(m, &s) == GC_OK);
    CHECK(s.struct_size == INT_STATE_SIZE && s.flags == 0 && s.reserved == 0);
    CHECK(s.msr == e->msr && s.srr0 == e->srr0 && s.srr1 == e->srr1 && s.dec == e->dec);
    CHECK(s.pi_intsr == e->intsr && s.pi_intmr == e->intmr && s.pending == e->pending);
    CHECK(s.taken_external == e->taken_ext && s.taken_decrementer == e->taken_dec);
    poison(&again); again.struct_size = (uint32_t)sizeof(again);
    CHECK(gc_read_interrupt_state(m, &again) == GC_OK && memcmp(&s, &again, sizeof(s)) == 0);
    CHECK(gc_test_int_state_hash(m) == hash && gc_read_registers(m, &after) == GC_OK && memcmp(&before, &after, sizeof(before)) == 0);
    return 0;
}

/* Refusal order and untouched output: NULL machine or out; a profile without the capability with a poisoned size field (the size is not
 * read first, so the capability status wins); every size other than 56 on the interrupt profile. */
static int int_state_refusals(void) {
    const uint32_t program[] = {UINT32_C(0x60000000)};
    gc_machine *m = NULL; gc_interrupt_state s, ref;
    CHECK(build(program, 1, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    poison(&s); s.struct_size = (uint32_t)sizeof(s); ref = s;
    CHECK(gc_read_interrupt_state(NULL, &s) == GC_INVALID_ARGUMENT && memcmp(&s, &ref, sizeof(s)) == 0);
    CHECK(gc_read_interrupt_state(m, NULL) == GC_INVALID_ARGUMENT);
    CHECK(gc_read_interrupt_state(NULL, NULL) == GC_INVALID_ARGUMENT);
    for (uint32_t size = 0; size < 2u * INT_STATE_SIZE; size += (size == 0 ? 1u : size == 1 ? 53u : 1u)) {
        if (size == INT_STATE_SIZE) continue;
        poison(&s); s.struct_size = size; ref = s;
        CHECK(gc_read_interrupt_state(m, &s) == GC_INVALID_ARGUMENT && memcmp(&s, &ref, sizeof(s)) == 0);
    }
    poison(&s); s.struct_size = UINT32_MAX; ref = s;
    CHECK(gc_read_interrupt_state(m, &s) == GC_INVALID_ARGUMENT && memcmp(&s, &ref, sizeof(s)) == 0);
    gc_destroy(m); m = NULL;
    for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
        CHECK(build(program, 1, NULL, 0, legacy_profiles[i], &m));
        poison(&s); ref = s; /* the size field is garbage: the capability answer comes first */
        CHECK(gc_read_interrupt_state(m, &s) == GC_UNSUPPORTED_CAPABILITY && memcmp(&s, &ref, sizeof(s)) == 0);
        poison(&s); s.struct_size = (uint32_t)sizeof(s); ref = s;
        CHECK(gc_read_interrupt_state(m, &s) == GC_UNSUPPORTED_CAPABILITY && memcmp(&s, &ref, sizeof(s)) == 0);
        gc_destroy(m); m = NULL;
    }
    return 0;
}

static int int_state_tracer(void) {
    gc_machine *m = NULL; uint64_t retired = 0;
    CHECK(sizeof(gc_interrupt_state) == INT_STATE_SIZE && offsetof(gc_interrupt_state, struct_size) == OFF_STRUCT_SIZE);
    CHECK(offsetof(gc_interrupt_state, flags) == OFF_FLAGS && offsetof(gc_interrupt_state, msr) == OFF_MSR);
    CHECK(offsetof(gc_interrupt_state, srr0) == OFF_SRR0 && offsetof(gc_interrupt_state, srr1) == OFF_SRR1);
    CHECK(offsetof(gc_interrupt_state, dec) == OFF_DEC && offsetof(gc_interrupt_state, pi_intsr) == OFF_INTSR);
    CHECK(offsetof(gc_interrupt_state, pi_intmr) == OFF_INTMR && offsetof(gc_interrupt_state, pending) == OFF_PENDING);
    CHECK(offsetof(gc_interrupt_state, reserved) == OFF_RESERVED && offsetof(gc_interrupt_state, taken_external) == OFF_TAKEN_EXT);
    CHECK(offsetof(gc_interrupt_state, taken_decrementer) == OFF_TAKEN_DEC);
    CHECK(GC_INT_EXTERNAL_PENDING == BIT_EXTERNAL && GC_INT_DECREMENTER_PENDING == BIT_DECREMENTER && GC_INT_DELIVERABLE == BIT_DELIVERABLE);
    CHECK(sizeof(E_VI_ENTRY) == sizeof(int_expect));
    /* The VI line: at the entry point the line is asserted with EE set (external and deliverable); inside the handler after its load
     * the entry has cleared EE, so the line is reported and nothing is deliverable; after the acknowledge and the rfi nothing is
     * pending and the counters hold the one external entry. */
    CHECK(build_at(vi_main_row.words, 11, vi_handler_row.words, 4, VI_VEC, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(run_instructions(m, VI_BEFORE, &retired) && retired == VI_BEFORE);
    CHECK(check_state(m, &E_VI_ENTRY) == 0);
    {
        gc_progress pr;
        CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.retired == 1 && pr.pc == VI_VEC + 4u);
        retired += 1;
    }
    CHECK(check_state(m, &E_VI_HANDLER) == 0);
    CHECK(run_instructions(m, VI_RETIRED - (uint32_t)retired, &retired) && retired == VI_RETIRED);
    CHECK(check_state(m, &E_VI_END) == 0);
    gc_destroy(m); m = NULL;
    /* The decrementer: at the end of the guest-written round trip the register reads its closed form and one decrementer entry was taken. */
    {
        gc_progress pr;
        CHECK(build_at(dec_main_row.words, 11, dec_handler_row.words, 2, DEC_VEC, GC_PROFILE_HOMEBREW_INT, &m));
        CHECK(gc_advance(m, DEC_RETIRED, &pr) == GC_OK && pr.retired == DEC_RETIRED);
        CHECK(check_state(m, &E_DEC_END) == 0);
        gc_destroy(m); m = NULL;
    }
    /* A request latched with EE clear is reported (and is not deliverable); with EE set it is deliverable before it is taken. */
    {
        gc_progress pr; uint64_t hash;
        CHECK(build_at(dec_latch_row.words, 16, dec_handler_row.words, 2, DEC_VEC, GC_PROFILE_HOMEBREW_INT, &m));
        CHECK(gc_advance(m, 6, &pr) == GC_OK && pr.retired == 6);
        CHECK(check_state(m, &E_LATCH_HELD) == 0);
        CHECK(gc_advance(m, 6, &pr) == GC_OK && pr.retired == 6);
        hash = gc_test_int_state_hash(m);
        CHECK(check_state(m, &E_LATCH_DELIVERABLE) == 0 && gc_test_int_state_hash(m) == hash);
        gc_destroy(m); m = NULL;
    }
    /* The reset machine reports the reset state: all zero but the decrementer, the constant cause bit and no counters. */
    {
        const uint32_t program[] = {UINT32_C(0x60000000)};
        gc_interrupt_state s;
        CHECK(build(program, 1, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
        poison(&s); s.struct_size = (uint32_t)sizeof(s);
        CHECK(gc_read_interrupt_state(m, &s) == GC_OK && s.msr == 0 && s.srr0 == 0 && s.srr1 == 0 && s.pi_intmr == 0 && s.pending == 0);
        CHECK(s.pi_intsr == PI_BIT16 && s.dec == UINT32_C(0xFFFFFFFF) && s.taken_external == 0 && s.taken_decrementer == 0);
        gc_destroy(m); m = NULL;
    }
    return int_state_refusals();
}

/* mtmsr and rfi are refused on every legacy profile: GC_UNSUPPORTED, nothing retired, pc, registers, time and
 * the SI hash unchanged, and no interrupt state exists to hash. */
static int int_wrong_profile_refusal(void) {
    static const struct { const char *name; uint32_t word; } forms[] = {
        {"int_refuse_mtmsr", UINT32_C(0x7C600124) /* ref:w_mtmsr_r3 */},
        {"int_refuse_rfi", UINT32_C(0x4C000064) /* ref:w_rfi */},
    };
    for (size_t f = 0; f < COUNT(forms); ++f) {
        for (size_t i = 0; i < COUNT(legacy_profiles); ++i) {
            gc_machine *m = NULL; gc_progress pr; gc_registers before, after; uint64_t hash, t0 = 0, t1 = 0;
            const uint32_t program[] = {forms[f].word};
            CHECK(build(program, 1, NULL, 0, legacy_profiles[i], &m));
            CHECK(gc_read_registers(m, &before) == GC_OK);
            hash = gc_test_si_state_hash(m);
            if (legacy_profiles[i] >= GC_PROFILE_HOMEBREW_VI) CHECK(ticks_of(m, &t0) == 0);
            CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_UNSUPPORTED && pr.retired == 0 &&
                  pr.instruction == forms[f].word);
            CHECK(gc_read_registers(m, &after) == GC_OK && memcmp(&before, &after, sizeof(before)) == 0 && pr.pc == before.pc);
            CHECK(gc_test_si_state_hash(m) == hash && gc_test_int_state_hash(m) == 0);
            CHECK(gc_test_int_snapshot(m, (uint32_t[16]){0}) == 0 && gc_test_int_set_line(m, 1) == 0);
            if (legacy_profiles[i] >= GC_PROFILE_HOMEBREW_VI) CHECK(ticks_of(m, &t1) == 0 && t1 == t0);
            gc_destroy(m);
        }
    }
    /* The same two words are accepted on the interrupt profile (with a clean SRR1 for the rfi). */
    {
        gc_machine *m = NULL; gc_progress pr;
        const uint32_t program[] = {UINT32_C(0x7C600124), UINT32_C(0x4C000064)};
        CHECK(build(program, 2, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
        CHECK(gc_advance(m, 2, &pr) == GC_OK && pr.retired == 2 && pr.stop == GC_BUDGET_EXHAUSTED && pr.pc == 0);
        gc_destroy(m);
    }
    return 0;
}

/* Phase 20.1: the physical RAM alias for 32-bit data words on the interrupt profile (project-defined,
 * hardware-unverified; the rule and its label mem_phys_alias_data_words are written in tools/irq_reference.py). An access
 * at EA below 0x80000000, word aligned, with EA + 4 not above the RAM size reaches RAM offset EA, the bytes the cached address
 * 0x80000000 + EA shows. Everything else at those addresses faults as before. Expected values are oracle tags. */
#define ALIAS_RAM_SIZE UINT32_C(0x01800000) /* ref:alias_ram_size */
#define ALIAS_A UINT32_C(0x12345678) /* ref:alias_pattern_a */
#define ALIAS_B UINT32_C(0xCAFEF00D) /* ref:alias_pattern_b */
#define ALIAS_C UINT32_C(0x5A5AA5A5) /* ref:alias_pattern_c */
#define ALIAS_CACHED_A00 UINT32_C(0x80000A00) /* ref:alias_cached_x00000a00 */
#define ALIAS_CACHED_A04 UINT32_C(0x80000A04) /* ref:alias_cached_x00000a04 */
#define ALIAS_CACHED_A10 UINT32_C(0x80000A10) /* ref:alias_cached_x00000a10 */
#define ALIAS_CACHED_A20 UINT32_C(0x80000A20) /* ref:alias_cached_x00000a20 */
#define ALIAS_CACHED_LAST UINT32_C(0x817FFFFC) /* ref:alias_cached_x017ffffc */
#define ALIAS_MAIN_R4 UINT32_C(0x12345678) /* ref:alias_main_r4 */
#define ALIAS_MAIN_R6 UINT32_C(0x12345678) /* ref:alias_main_r6 */
#define ALIAS_MAIN_R8 UINT32_C(0xCAFEF00D) /* ref:alias_main_r8 */
#define ALIAS_MAIN_R10 UINT32_C(0x12345678) /* ref:alias_main_r10 */
#define ALIAS_MAIN_MEM_A00 UINT32_C(0x12345678) /* ref:alias_main_mem_x00000a00 */
#define ALIAS_MAIN_MEM_A04 UINT32_C(0x00000000) /* ref:alias_main_mem_x00000a04 */
#define ALIAS_MAIN_MEM_A10 UINT32_C(0xCAFEF00D) /* ref:alias_main_mem_x00000a10 */
#define ALIAS_MAIN_MEM_LAST UINT32_C(0x12345678) /* ref:alias_main_mem_x017ffffc */
#define ALIAS_DR_R5 UINT32_C(0x5A5AA5A5) /* ref:alias_dr_r5 */
#define ALIAS_DR_R6 UINT32_C(0x00000010) /* ref:alias_dr_r6 */
#define ALIAS_DR_MEM_A20 UINT32_C(0x5A5AA5A5) /* ref:alias_dr_mem_x00000a20 */
#define ALIAS_FETCH_FAULTS UINT32_C(1) /* ref:alias_fault_fetch_e00000a00 */
/* Review fix: the indexed and update forms share the word accessors, so the rule covers them; EA 0 is the first alias word. */
#define ALIAS_CACHED_0 UINT32_C(0x80000000) /* ref:alias_cached_x00000000 */
#define ALIAS_CACHED_B00 UINT32_C(0x80000B00) /* ref:alias_cached_x00000b00 */
#define ALIAS_CACHED_C00 UINT32_C(0x80000C00) /* ref:alias_cached_x00000c00 */
#define ALIAS_IDX_R4 UINT32_C(0x12345678) /* ref:alias_idx_r4 */
#define ALIAS_IDX_R6 UINT32_C(0x12345678) /* ref:alias_idx_r6 */
#define ALIAS_IDX_R9 UINT32_C(0x00000B00) /* ref:alias_idx_r9 */
#define ALIAS_IDX_R11 UINT32_C(0x00000C00) /* ref:alias_idx_r11 */
#define ALIAS_IDX_R13 UINT32_C(0x017FFFFC) /* ref:alias_idx_r13 */
#define ALIAS_IDX_MEM_B00 UINT32_C(0x12345678) /* ref:alias_idx_mem_x00000b00 */
#define ALIAS_IDX_MEM_C00 UINT32_C(0x12345678) /* ref:alias_idx_mem_x00000c00 */
#define ALIAS_IDX_MEM_LAST UINT32_C(0x12345678) /* ref:alias_idx_mem_x017ffffc */
#define ALIAS_ZERO_R4 UINT32_C(0x12345678) /* ref:alias_zero_r4 */
#define ALIAS_ZERO_MEM_0 UINT32_C(0x12345678) /* ref:alias_zero_mem_x00000000 */

static const struct { const char *name; uint32_t words[14]; } alias_main_row =
    {"int_alias_main", {UINT32_C(0x3C601234), UINT32_C(0x60635678), UINT32_C(0x90600A00), UINT32_C(0x80800A00),
                        UINT32_C(0x3CA08000), UINT32_C(0x80C50A00), UINT32_C(0x3CE0CAFE), UINT32_C(0x60E7F00D),
                        UINT32_C(0x90E50A10), UINT32_C(0x81000A10), UINT32_C(0x3D200180), UINT32_C(0x9069FFFC),
                        UINT32_C(0x8149FFFC), UINT32_C(0x60000000)}};
static const struct { const char *name; uint32_t words[13]; } alias_idx_row =
    {"int_alias_idx_main", {UINT32_C(0x3C601234), UINT32_C(0x60635678), UINT32_C(0x38A00A00), UINT32_C(0x39200100),
                            UINT32_C(0x7C69296E), UINT32_C(0x7C80482E), UINT32_C(0x39600A00), UINT32_C(0x39800100),
                            UINT32_C(0x7CCB606E), UINT32_C(0x946B0100), UINT32_C(0x3DA00180), UINT32_C(0x946DFFFC),
                            UINT32_C(0x60000000)}};
static const struct { const char *name; uint32_t words[5]; } alias_zero_row =
    {"int_alias_zero", {UINT32_C(0x3C601234), UINT32_C(0x60635678), UINT32_C(0x90600000), UINT32_C(0x80800000),
                        UINT32_C(0x60000000)}};
static const struct { const char *name; uint32_t words[8]; } alias_dr_row =
    {"int_alias_dr", {UINT32_C(0x38600010), UINT32_C(0x7C600124), UINT32_C(0x3C805A5A), UINT32_C(0x6084A5A5),
                      UINT32_C(0x90800A20), UINT32_C(0x80A00A20), UINT32_C(0x7CC000A6), UINT32_C(0x60000000)}};
static const struct { const char *name; uint32_t words[7]; } alias_fetch_row =
    {"int_alias_f_fetch", {UINT32_C(0x3CC08000), UINT32_C(0x3CA06000), UINT32_C(0x90A60A00), UINT32_C(0x38600A00),
                           UINT32_C(0x7C6803A6), UINT32_C(0x4E800020), UINT32_C(0x60000000)}};

/* An access program: the words, the index of the access word and whether the oracle says it faults (tagged). For an update
 * form, ra is the register index and ra_value the oracle's value, which must survive the fault (RA is written only after success). */
typedef struct { const char *name; uint32_t words[4]; uint32_t count; uint32_t access; uint32_t faults; uint32_t ra; uint32_t ra_value; } alias_fault_case;
static const alias_fault_case alias_fault_cases[] = {
    {"int_alias_f_lwz_odd", {UINT32_C(0x81000A02), UINT32_C(0x60000000)}, 2u, 0u, UINT32_C(1) /* ref:alias_fault_lwz_e00000a02 */, 0u, 0u},
    {"int_alias_f_lhz", {UINT32_C(0xA1000A00), UINT32_C(0x60000000)}, 2u, 0u, UINT32_C(1) /* ref:alias_fault_lhz_e00000a00 */, 0u, 0u},
    {"int_alias_f_sth", {UINT32_C(0xB0600A00), UINT32_C(0x60000000)}, 2u, 0u, UINT32_C(1) /* ref:alias_fault_sth_e00000a00 */, 0u, 0u},
    {"int_alias_f_stb", {UINT32_C(0x98600A00), UINT32_C(0x60000000)}, 2u, 0u, UINT32_C(1) /* ref:alias_fault_stb_e00000a00 */, 0u, 0u},
    {"int_alias_f_lwz_end", {UINT32_C(0x3D200180), UINT32_C(0x81090000), UINT32_C(0x60000000)}, 3u, 1u,
     UINT32_C(1) /* ref:alias_fault_lwz_e01800000 */, 0u, 0u},
    {"int_alias_f_stw_end", {UINT32_C(0x3D200180), UINT32_C(0x90690000), UINT32_C(0x60000000)}, 3u, 1u,
     UINT32_C(1) /* ref:alias_fault_stw_e01800000 */, 0u, 0u},
    {"int_alias_f_lwz_endodd", {UINT32_C(0x3D200180), UINT32_C(0x8109FFFE), UINT32_C(0x60000000)}, 3u, 1u,
     UINT32_C(1) /* ref:alias_fault_lwz_e017ffffe */, 0u, 0u},
    {"int_alias_f_lwzx_end", {UINT32_C(0x3D200180), UINT32_C(0x7D00482E), UINT32_C(0x60000000)}, 3u, 1u,
     UINT32_C(1) /* ref:alias_fault_lwzx_e01800000 */, 0u, 0u},
    {"int_alias_f_lwzux_end", {UINT32_C(0x3D200100), UINT32_C(0x3D400080), UINT32_C(0x7D09506E), UINT32_C(0x60000000)}, 4u, 2u,
     UINT32_C(1) /* ref:alias_fault_lwzux_e01800000 */, 9u, UINT32_C(0x01000000) /* ref:alias_fault_lwzux_ra */},
    {"int_alias_f_stwux_end", {UINT32_C(0x3D200100), UINT32_C(0x3D400080), UINT32_C(0x7C69516E), UINT32_C(0x60000000)}, 4u, 2u,
     UINT32_C(1) /* ref:alias_fault_stwux_e01800000 */, 9u, UINT32_C(0x01000000) /* ref:alias_fault_stwux_ra */},
    {"int_alias_f_stwu_end", {UINT32_C(0x3D200180), UINT32_C(0x3929FFFC), UINT32_C(0x94690004), UINT32_C(0x60000000)}, 4u, 2u,
     UINT32_C(1) /* ref:alias_fault_stwu_e01800000 */, 9u, UINT32_C(0x017FFFFC) /* ref:alias_fault_stwu_ra */},
    {"int_alias_f_lwz_top", {UINT32_C(0x3D208000), UINT32_C(0x8109FFFC), UINT32_C(0x60000000)}, 3u, 1u,
     UINT32_C(1) /* ref:alias_fault_lwz_e7ffffffc */, 0u, 0u},
};
static const alias_fault_case alias_legacy_cases[] = {
    {"int_alias_legacy_lwz", {UINT32_C(0x81000A00), UINT32_C(0x60000000)}, 2u, 0u, UINT32_C(1) /* ref:alias_fault_legacy_lwz_e00000a00 */, 0u, 0u},
    {"int_alias_legacy_stw", {UINT32_C(0x90600A00), UINT32_C(0x60000000)}, 2u, 0u, UINT32_C(1) /* ref:alias_fault_legacy_stw_e00000a00 */, 0u, 0u},
};

/* Run to the access word, then one more instruction must stop with a memory fault at that word: nothing retired, the
 * registers, both state hashes and (on the timed profiles) the ticks unchanged, and pc unchanged. */
static int alias_access_faults(gc_profile_id profile, const alias_fault_case *c) {
    gc_machine *m = NULL; gc_progress pr; gc_registers before, after; uint64_t hash_int, hash_si, t0 = 0, t1 = 0;
    CHECK(c->faults == 1u && c->access < c->count);
    CHECK(build(c->words, c->count, NULL, 0, profile, &m));
    if (c->access) CHECK(gc_advance(m, c->access, &pr) == GC_OK && pr.retired == c->access && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &before) == GC_OK);
    hash_int = gc_test_int_state_hash(m); hash_si = gc_test_si_state_hash(m);
    if (profile >= GC_PROFILE_HOMEBREW_VI) CHECK(ticks_of(m, &t0) == 0);
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_MEMORY_FAULT && pr.retired == 0 && pr.instruction == c->words[c->access]);
    CHECK(gc_read_registers(m, &after) == GC_OK && memcmp(&before, &after, sizeof(before)) == 0 && pr.pc == before.pc);
    CHECK(gc_test_int_state_hash(m) == hash_int && gc_test_si_state_hash(m) == hash_si);
    if (c->ra) CHECK(after.gpr[c->ra] == c->ra_value);
    if (profile != GC_PROFILE_HOMEBREW_INT) CHECK(hash_int == 0);
    if (profile >= GC_PROFILE_HOMEBREW_VI) CHECK(ticks_of(m, &t1) == 0 && t1 == t0);
    gc_destroy(m);
    return 0;
}

static int alias_read_word(gc_machine *m, uint32_t address, uint32_t *out) {
    uint8_t b[4];
    CHECK(gc_read_memory(m, address, b, 4) == GC_OK);
    *out = ((uint32_t)b[0] << 24) | ((uint32_t)b[1] << 16) | ((uint32_t)b[2] << 8) | (uint32_t)b[3];
    return 0;
}

/* Registers and the four tagged cached words (0x80000A00, 0x80000A04, 0x80000A10 and the last RAM word). */
static int alias_observe(gc_machine *m, gc_registers *regs, uint32_t mem[4]) {
    CHECK(gc_read_registers(m, regs) == GC_OK);
    CHECK(alias_read_word(m, ALIAS_CACHED_A00, &mem[0]) == 0 && alias_read_word(m, ALIAS_CACHED_A04, &mem[1]) == 0);
    CHECK(alias_read_word(m, ALIAS_CACHED_A10, &mem[2]) == 0 && alias_read_word(m, ALIAS_CACHED_LAST, &mem[3]) == 0);
    return 0;
}

static int alias_idx_forms(void);

/* Tracer path: a store through the low alias and a load through it, the cached view of the same bytes, a cached store seen
 * through the alias and the last RAM word. The alias adds no time, touches no interrupt state and does not depend on how the
 * run is split into calls. */
static int int_alias_words(void) {
    gc_machine *m = NULL, *m1 = NULL, *m5 = NULL; gc_progress pr; gc_registers regs, regs1, regs5;
    uint32_t mem[4], mem1[4], mem5[4]; uint64_t ticks, hash0;
    CHECK(ALIAS_RAM_SIZE == GC_HOMEBREW_RAM_SIZE && sizeof(alias_main_row.words) / 4 == 14);
    CHECK(build(alias_main_row.words, 14, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    hash0 = gc_test_int_state_hash(m);
    CHECK(gc_advance(m, 14, &pr) == GC_OK && pr.retired == 14 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(alias_observe(m, &regs, mem) == 0);
    CHECK(regs.gpr[3] == ALIAS_A && regs.gpr[7] == ALIAS_B && regs.gpr[9] == ALIAS_RAM_SIZE);
    CHECK(regs.gpr[4] == ALIAS_MAIN_R4 && regs.gpr[6] == ALIAS_MAIN_R6 && regs.gpr[8] == ALIAS_MAIN_R8 && regs.gpr[10] == ALIAS_MAIN_R10);
    CHECK(mem[0] == ALIAS_MAIN_MEM_A00 && mem[1] == ALIAS_MAIN_MEM_A04 && mem[2] == ALIAS_MAIN_MEM_A10 && mem[3] == ALIAS_MAIN_MEM_LAST);
    CHECK(ticks_of(m, &ticks) == 0 && ticks == (uint64_t)K_TICKS * 14u);
    CHECK(gc_test_int_state_hash(m) == hash0);
    CHECK(build(alias_main_row.words, 14, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m1));
    for (unsigned i = 0; i < 14; ++i) CHECK(gc_advance(m1, 1, &pr) == GC_OK && pr.retired == 1 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(alias_observe(m1, &regs1, mem1) == 0 && memcmp(&regs, &regs1, sizeof(regs)) == 0 && memcmp(mem, mem1, sizeof(mem)) == 0);
    CHECK(build(alias_main_row.words, 14, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m5));
    CHECK(gc_advance(m5, 5, &pr) == GC_OK && pr.retired == 5 && gc_advance(m5, 5, &pr) == GC_OK && pr.retired == 5);
    CHECK(gc_advance(m5, 4, &pr) == GC_OK && pr.retired == 4 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(alias_observe(m5, &regs5, mem5) == 0 && memcmp(&regs, &regs5, sizeof(regs)) == 0 && memcmp(mem, mem5, sizeof(mem)) == 0);
    gc_destroy(m); gc_destroy(m1); gc_destroy(m5);
    return alias_idx_forms();
}

/* The indexed and update forms (stwux, lwzx, lwzux, stwu) reach the alias like the D-form pair: in-bound success, the cached view
 * of the same bytes, the update registers set to the effective address, and the last RAM word through stwu. The same program
 * run one instruction at a time ends identically. */
static int alias_idx_forms(void) {
    gc_machine *m = NULL, *m1 = NULL; gc_progress pr; gc_registers regs, regs1; uint32_t b00, c00, last, b001, c001, last1;
    CHECK(sizeof(alias_idx_row.words) / 4 == 13);
    CHECK(build(alias_idx_row.words, 13, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_advance(m, 13, &pr) == GC_OK && pr.retired == 13 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &regs) == GC_OK);
    CHECK(regs.gpr[3] == ALIAS_A && regs.gpr[4] == ALIAS_IDX_R4 && regs.gpr[6] == ALIAS_IDX_R6 && regs.gpr[9] == ALIAS_IDX_R9);
    CHECK(regs.gpr[11] == ALIAS_IDX_R11 && regs.gpr[13] == ALIAS_IDX_R13);
    CHECK(alias_read_word(m, ALIAS_CACHED_B00, &b00) == 0 && alias_read_word(m, ALIAS_CACHED_C00, &c00) == 0);
    CHECK(alias_read_word(m, ALIAS_CACHED_LAST, &last) == 0);
    CHECK(b00 == ALIAS_IDX_MEM_B00 && c00 == ALIAS_IDX_MEM_C00 && last == ALIAS_IDX_MEM_LAST);
    CHECK(build(alias_idx_row.words, 13, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m1));
    for (unsigned i = 0; i < 13; ++i) CHECK(gc_advance(m1, 1, &pr) == GC_OK && pr.retired == 1 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m1, &regs1) == GC_OK && memcmp(&regs, &regs1, sizeof(regs)) == 0);
    CHECK(alias_read_word(m1, ALIAS_CACHED_B00, &b001) == 0 && alias_read_word(m1, ALIAS_CACHED_C00, &c001) == 0);
    CHECK(alias_read_word(m1, ALIAS_CACHED_LAST, &last1) == 0 && b001 == b00 && c001 == c00 && last1 == last);
    gc_destroy(m); gc_destroy(m1);
    return 0;
}

/* EA 0 is the first alias word: a store and a load there succeed, and the cached 0x80000000 shows the stored word. */
static int alias_zero_word(void) {
    gc_machine *m = NULL; gc_progress pr; gc_registers regs; uint32_t cached;
    CHECK(sizeof(alias_zero_row.words) / 4 == 5);
    CHECK(build(alias_zero_row.words, 5, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_advance(m, 5, &pr) == GC_OK && pr.retired == 5 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[4] == ALIAS_ZERO_R4);
    CHECK(alias_read_word(m, ALIAS_CACHED_0, &cached) == 0 && cached == ALIAS_ZERO_MEM_0);
    gc_destroy(m);
    return 0;
}

/* Negative controls on the interrupt profile: the forms outside the rule fault unchanged, the last RAM word works (in
 * int_alias_words) and instruction fetch from the alias is outside the rule. */
static int int_alias_bounds(void) {
    gc_machine *m = NULL; gc_progress pr; uint32_t cached;
    for (size_t i = 0; i < COUNT(alias_fault_cases); ++i) CHECK(alias_access_faults(GC_PROFILE_HOMEBREW_INT, &alias_fault_cases[i]) == 0);
    CHECK(alias_zero_word() == 0);
    /* A word stored at cached 0x80000A00, then a branch through LR to 0x00000A00: the fetch faults although the alias holds a nop. */
    CHECK(sizeof(alias_fetch_row.words) / 4 == 7 && ALIAS_FETCH_FAULTS == 1u);
    CHECK(build(alias_fetch_row.words, 7, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_advance(m, 6, &pr) == GC_OK && pr.retired == 6 && pr.stop == GC_BUDGET_EXHAUSTED && pr.pc == UINT32_C(0x00000A00));
    CHECK(alias_read_word(m, ALIAS_CACHED_A00, &cached) == 0 && cached == UINT32_C(0x60000000));
    CHECK(gc_advance(m, 1, &pr) == GC_OK && pr.stop == GC_FETCH_FAULT && pr.retired == 0 && pr.instruction == 0 && pr.pc == UINT32_C(0x00000A00));
    gc_destroy(m);
    return 0;
}

/* Negative controls on the four legacy profiles: the same low-address word accesses fault exactly as before. */
static int int_alias_legacy(void) {
    for (size_t p = 0; p < COUNT(legacy_profiles); ++p)
        for (size_t i = 0; i < COUNT(alias_legacy_cases); ++i) CHECK(alias_access_faults(legacy_profiles[p], &alias_legacy_cases[i]) == 0);
    return 0;
}

/* The alias does not consult MSR.DR: with DR stored (and read back by mfmsr) or clear, the same bytes are reached. */
static int int_alias_dr(void) {
    gc_machine *m = NULL; gc_progress pr; gc_registers regs; uint32_t words[8], cached;
    CHECK(sizeof(alias_dr_row.words) / 4 == 8);
    CHECK(build(alias_dr_row.words, 8, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_advance(m, 8, &pr) == GC_OK && pr.retired == 8 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[5] == ALIAS_DR_R5 && regs.gpr[6] == ALIAS_DR_R6);
    CHECK(alias_read_word(m, ALIAS_CACHED_A20, &cached) == 0 && cached == ALIAS_DR_MEM_A20);
    gc_destroy(m); m = NULL;
    memcpy(words, alias_dr_row.words, sizeof(words));
    words[0] = UINT32_C(0x60000000); words[1] = UINT32_C(0x60000000); /* DR stays clear */
    CHECK(build(words, 8, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m));
    CHECK(gc_advance(m, 8, &pr) == GC_OK && pr.retired == 8 && pr.stop == GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_registers(m, &regs) == GC_OK && regs.gpr[5] == ALIAS_DR_R5 && regs.gpr[6] == 0u);
    CHECK(alias_read_word(m, ALIAS_CACHED_A20, &cached) == 0 && cached == ALIAS_DR_MEM_A20);
    gc_destroy(m);
    return 0;
}

/* Negative control (enrolled in the canonical gate): the queried capability sum is compared with the tagged sum
 * plus one, a deliberately wrong expectation, so the process must fail with exit status 42 and exactly the marker
 * line on stderr; a harness that reported success here would prove nothing. */
static int wrong_result(void) {
    const uint32_t words[] = {UINT32_C(0x48000000)};
    gc_machine *m = NULL; uint32_t caps = 0;
    active = "wrong_result";
    CHECK(build(words, COUNT(words), NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) && gc_query_capabilities(m, &caps) == GC_OK);
    ++checks;
    if (caps != CAPS_INT + 1u) {
        fprintf(stderr, "EXPECTED_INT_WRONG_RESULT observed=%u expected=%u\n", (unsigned)caps, (unsigned)(CAPS_INT + 1u));
        gc_destroy(m); return 42;
    }
    gc_destroy(m); return 0;
}

int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = {
        {"int_profile_caps", int_profile_caps},
        {"int_legacy_sums", int_legacy_sums},
        {"int_tracer_roundtrip", int_tracer_roundtrip},
        {"int_dec_tracer", int_dec_tracer},
        {"int_dec_priority", int_dec_priority},
        {"int_dec_seam", int_dec_seam},
        {"int_dec_settle", int_dec_settle},
        {"int_lines_tracer", int_lines_tracer},
        {"int_si_line_tracer", int_si_line_tracer},
        {"int_pi_legacy_faults_tracer", int_pi_legacy_faults_tracer},
        {"int_vi_6c_tracer", int_vi_6c_tracer},
        {"int_state_tracer", int_state_tracer},
        {"int_wrong_profile_refusal", int_wrong_profile_refusal},
        {"int_alias_words", int_alias_words},
        {"int_alias_bounds", int_alias_bounds},
        {"int_alias_legacy", int_alias_legacy},
        {"int_alias_dr", int_alias_dr},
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
    for (size_t i = 0; i < COUNT(tests); ++i) {
        active = tests[i].name; checks = 0;
        int rc = tests[i].run();
        if (rc || !checks) failed = 1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}", i ? "," : "", active, checks, rc ? "failed" : "passed");
    }
    puts("]}");
    return failed;
}
