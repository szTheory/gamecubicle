/* Relay DOL, replay.tsv, and optionally a locally admitted 2048 DOL.
 * The installed API harness uses this source without the private test seams. */
#include "gamecubicle/gamecubicle.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef GC_TEST_ALLOCATIONS
#include "gx.h"
#include "test_ai.h"
#include "test_alloc.h"
#include "test_si.h"
#endif

static const char *test = "setup";
static unsigned field, checks;
#define CHECK(ok) do { ++checks; if (!(ok)) { \
    fprintf(stderr, "save_state %s field %u line %d: %s\n", test, field, __LINE__, #ok); \
    exit(1); \
} } while (0)

enum {
    STATE_BYTES = 26327040, FIELD_WORK = 2702700, MAX_FIELDS = 28,
    VIDEO_OFFSET = 25169920, AUDIO_OFFSET = 25999360
};
static uint8_t *state, *scratch;

typedef struct {
    uint8_t bytes[32768];
    size_t size;
    gc_profile_id profile;
} game;

typedef struct {
    unsigned buttons;
    uint64_t video, audio_end;
} step;

typedef struct {
    step steps[MAX_FIELDS];
    unsigned count;
} tape;

static game load(const char *path, gc_profile_id profile) {
    game g = {.profile = profile};
    FILE *file = fopen(path, "rb");
    CHECK(file);
    g.size = fread(g.bytes, 1, sizeof g.bytes, file);
    CHECK(g.size && feof(file) && !ferror(file) && !fclose(file));
    return g;
}

static void read_tapes(const char *path, tape *win, tape *branch, tape *board, tape *wrong) {
    FILE *file = fopen(path, "r");
    CHECK(file);
    char name[16];
    unsigned index;
    step row;
    while (fscanf(file, "%15s %u %u %" SCNx64 " %" SCNu64,
                  name, &index, &row.buttons, &row.video, &row.audio_end) == 5) {
        tape *dest = NULL;
        if (!strcmp(name, "win")) dest = win;
        if (!strcmp(name, "branch")) dest = branch;
        if (!strcmp(name, "board")) dest = board;
        if (!strcmp(name, "wrong")) dest = wrong;
        CHECK(dest && index == dest->count && index < MAX_FIELDS);
        dest->steps[dest->count++] = row;
    }
    CHECK(feof(file) && !ferror(file) && !fclose(file));
    CHECK(win->count == 28 && branch->count == 16 && board->count == 13 && wrong->count == 3);
}

static gc_machine *create(const game *g) {
    gc_create_options o = {.struct_size = sizeof o, .profile = g->profile, .format = GC_CONTENT_DOL};
    gc_machine *m = NULL;
    CHECK(gc_create_homebrew_ex(&o, g->bytes, g->size, &m) == GC_OK);
    return m;
}

static void pad(gc_machine *m, unsigned buttons) {
    gc_pad_port p = {.struct_size = sizeof p, .device = GC_PAD_STANDARD, .buttons = buttons};
    CHECK(gc_set_pad_port(m, 0, &p) == GC_OK);
}

static void advance(gc_machine *m, unsigned work) {
    while (work) {
        const unsigned slice = work > GC_MAX_BUDGET ? GC_MAX_BUDGET : work;
        gc_progress p;
        CHECK(gc_advance(m, slice, &p) == GC_OK);
        CHECK(p.retired == slice && p.stop == GC_BUDGET_EXHAUSTED);
        work -= slice;
    }
}

static gc_audio_info audio(const gc_machine *m) {
    gc_audio_info a = {.struct_size = sizeof a};
    CHECK(gc_query_audio(m, &a) == GC_OK);
    return a;
}

static void save(const gc_machine *m, uint8_t *out) {
    size_t bytes = 0;
    CHECK(gc_state_size(m, &bytes) == GC_OK && bytes == STATE_BYTES);
    out[STATE_BYTES] = 0xa5;
    CHECK(gc_save_state(m, out, bytes + 1) == GC_OK && out[bytes] == 0xa5);
    CHECK(!memcmp(out, "GCSTATE1", 8));
}

static void restore(gc_machine *m) {
    const gc_audio_info before = audio(m);
    CHECK(gc_restore_state(m, state, STATE_BYTES) == GC_OK);
    CHECK(audio(m).generation == before.generation + 1);
    gc_audio_read_info r = {.struct_size = sizeof r, .frames_read = 99};
    int16_t pair[2] = {1, 2};
    CHECK(gc_read_audio(m, (gc_audio_cursor){before.generation, 0}, &r, pair, 1) == GC_INVALID_ARGUMENT);
    CHECK(r.frames_read == 99 && pair[0] == 1 && pair[1] == 2);
}

static void equal_state(const gc_machine *m) {
    save(m, scratch);
    CHECK(!memcmp(state, scratch, STATE_BYTES));
}

static uint64_t digest(const uint8_t *bytes, size_t n) {
    uint64_t value = UINT64_C(14695981039346656037);
    for (size_t i = 0; i < n; ++i) value = (value ^ bytes[i]) * UINT64_C(1099511628211);
    return value;
}

/* Check all retained frames at checkpoints, including after ring wrap. */
static void check_pcm(const gc_machine *m, uint64_t expected, uint64_t start) {
    gc_audio_info a = audio(m);
    CHECK(a.capacity_frames == 16384 && a.end_serial == expected && a.refused_blocks == 0);
    CHECK(a.oldest_serial == (expected > 16384 ? expected - 16384 : 0));
    gc_audio_cursor cursor = {a.generation, start};
    while (cursor.serial < expected) {
        int16_t samples[2048];
        gc_audio_read_info r = {.struct_size = sizeof r};
        CHECK(gc_read_audio(m, cursor, &r, samples, 1024) == GC_OK);
        CHECK(r.lost_frames == (cursor.serial < a.oldest_serial ? a.oldest_serial - cursor.serial : 0));
        CHECK(r.first_frame_serial == cursor.serial + r.lost_frames);
        CHECK(r.first_frame_tick == (r.first_frame_serial + 1) * 10116);
        CHECK(r.source_kind == GC_AUDIO_SOURCE_DISABLED && r.ticks_per_frame == 10116);
        CHECK(r.frames_read && r.next_serial == r.first_frame_serial + r.frames_read);
        for (unsigned i = 0; i < 2 * r.frames_read; ++i) CHECK(samples[i] == 0);
        cursor.serial = r.next_serial;
    }
}

static void observe(const gc_machine *m, const step *s, uint64_t start) {
    gc_video_info v = {.struct_size = sizeof v};
    uint8_t pixels[32768];
    CHECK(gc_read_video(m, &v, pixels, sizeof pixels) == GC_OK);
    CHECK(v.field_serial == field + 1 && v.parity == field % 2);
    CHECK(v.latch_tick == (field + 1) * UINT64_C(8108100));
    CHECK(v.format == GC_VIDEO_YUYV422 && v.flags == 0);
    CHECK(v.required_bytes == 768 || v.required_bytes == 32768);
    CHECK(digest(pixels, v.required_bytes) == s->video);
    check_pcm(m, s->audio_end, start);
}

static void play(gc_machine *m, const step *s) {
    const uint64_t start = audio(m).end_serial;
    pad(m, s->buttons);
    advance(m, FIELD_WORK);
    observe(m, s, start);
}

static void compare_registers(const gc_machine *a, const gc_machine *b) {
    gc_registers ra, rb;
    gc_interrupt_state ia = {.struct_size = sizeof ia}, ib = {.struct_size = sizeof ib};
    gc_guest_time ta = {.struct_size = sizeof ta}, tb = {.struct_size = sizeof tb};
    CHECK(gc_read_registers(a, &ra) == GC_OK && gc_read_registers(b, &rb) == GC_OK);
    CHECK(!memcmp(&ra, &rb, sizeof ra));
    CHECK(gc_read_interrupt_state(a, &ia) == GC_OK && gc_read_interrupt_state(b, &ib) == GC_OK);
    CHECK(!memcmp(&ia, &ib, sizeof ia));
    CHECK(gc_read_guest_time(a, &ta) == GC_OK && gc_read_guest_time(b, &tb) == GC_OK);
    CHECK(!memcmp(&ta, &tb, sizeof ta));
    gc_paired_registers pa = {.struct_size = sizeof pa}, pb = {.struct_size = sizeof pb};
    const gc_status status = gc_read_paired_registers(a, &pa);
    CHECK(status == gc_read_paired_registers(b, &pb));
    CHECK(status == GC_UNSUPPORTED_CAPABILITY || (status == GC_OK && !memcmp(&pa, &pb, sizeof pa)));
}

static void replay(const game *g, const tape *main, const tape *alternate, unsigned split) {
    gc_machine *live = create(g), *same = create(g), *fresh = create(g);
    for (field = 0; field < split; ++field) {
        play(live, &main->steps[field]);
        play(same, &alternate->steps[field]);
    }
    save(live, state);
    equal_state(same);
    for (; field < alternate->count; ++field) play(same, &alternate->steps[field]);
    CHECK(alternate->steps[field - 1].video != main->steps[field - 1].video);

    restore(same);
    restore(fresh);
    field = split - 1;
    observe(same, &main->steps[field], 0);
    observe(fresh, &main->steps[field], 0);
    compare_registers(live, same);
    compare_registers(live, fresh);
    equal_state(same);
    equal_state(fresh);
    for (field = split; field < main->count; ++field) {
        play(live, &main->steps[field]);
        play(same, &main->steps[field]);
        play(fresh, &main->steps[field]);
        compare_registers(live, same);
        compare_registers(live, fresh);
        if (field == 20) {
            CHECK(audio(live).oldest_serial > 0);
            save(live, state);
            advance(fresh, FIELD_WORK - 1);
            restore(fresh);
            observe(fresh, &main->steps[field], 0);
            equal_state(fresh);
        }
    }
    save(live, state);
    equal_state(same);
    equal_state(fresh);
    gc_destroy(fresh);
    gc_destroy(same);
    gc_destroy(live);
}

static void reset_case(const game *g, const tape *win) {
    gc_machine *m = create(g), *control = create(g);
    field = 0;
    play(m, &win->steps[0]);
    save(m, state);
    field = 1;
    play(m, &win->steps[1]);
    restore(m);
    CHECK(gc_restore_state(m, state, STATE_BYTES - 1) == GC_INVALID_ARGUMENT);
    CHECK(gc_reset(m) == GC_OK);
    save(control, state);
    equal_state(m);
    field = 0;
    play(m, &win->steps[0]);
    play(control, &win->steps[0]);
    save(control, state);
    equal_state(m);
    gc_destroy(control);
    gc_destroy(m);
}

static void put32(uint8_t *p, uint32_t word) {
    for (unsigned i = 0; i < 4; ++i) p[i] = (uint8_t)(word >> (24 - 8*i));
}

/* Independent CRC32 implementation, including the four cleared checksum bytes. */
static uint32_t checksum(const uint8_t *p) {
    uint32_t table[256];
    for (unsigned i = 0; i < 256; ++i) {
        uint32_t x = i;
        for (unsigned b = 0; b < 8; ++b) x = (x >> 1) ^ ((x & 1) ? 0xedb88320u : 0);
        table[i] = x;
    }
    uint32_t crc = UINT32_MAX;
    for (size_t i = 0; i < STATE_BYTES; ++i) {
        const uint8_t b = i >= 56 && i < 60 ? 0 : p[i];
        crc = (crc >> 8) ^ table[(crc ^ b) & 255];
    }
    return ~crc;
}

static void reject(const game *g, const tape *win) {
    gc_machine *m = create(g), *control = create(g);
    field = 0;
    play(m, &win->steps[field]);
    play(control, &win->steps[field]);
    save(m, state);
    uint8_t crc[4];
    put32(crc, checksum(state));
    CHECK(!memcmp(state + 56, crc, sizeof crc));
    const gc_audio_info before = audio(m);
    const gc_audio_cursor cursor = {before.generation, before.oldest_serial};
    size_t size = 99;
    CHECK(gc_state_size(NULL, &size) == GC_INVALID_ARGUMENT && size == 99);
    CHECK(gc_state_size(m, NULL) == GC_INVALID_ARGUMENT);
    CHECK(gc_save_state(m, NULL, STATE_BYTES) == GC_INVALID_ARGUMENT);
    CHECK(gc_restore_state(m, NULL, STATE_BYTES) == GC_INVALID_ARGUMENT);
    memcpy(scratch, state, STATE_BYTES);
    CHECK(gc_save_state(m, scratch, STATE_BYTES - 1) == GC_BUFFER_TOO_SMALL);
    CHECK(!memcmp(scratch, state, STATE_BYTES));
    const size_t lengths[] = {0, 1, 63, 64, 4096, VIDEO_OFFSET, AUDIO_OFFSET, STATE_BYTES - 1,
                              STATE_BYTES + 1, SIZE_MAX};
    for (size_t i = 0; i < sizeof lengths / sizeof lengths[0]; ++i)
        CHECK(gc_restore_state(m, state, lengths[i]) == GC_INVALID_ARGUMENT);

    scratch[4096] ^= 1;
    CHECK(gc_restore_state(m, scratch, STATE_BYTES) == GC_INVALID_ARGUMENT);
    scratch[4096] ^= 1;
    /* Recompute CRC so each case reaches the format or device validator. */
    const struct {size_t offset; uint8_t value;} bad[] = {
        {11, 2}, {24, (uint8_t)(state[24] ^ 1)}, {60, 1}, {215, GC_COMPLETE},
        {1025, 2}, {1150, 3}, {1385, 255}, {2773, 54},
        {VIDEO_OFFSET + 768, 1}, {AUDIO_OFFSET + 800 * 20, 1}
    };
    for (size_t i = 0; i < sizeof bad / sizeof bad[0]; ++i) {
        const size_t at = bad[i].offset;
        CHECK(state[at] != bad[i].value);
        scratch[at] = bad[i].value;
        put32(scratch + 56, checksum(scratch));
        if (gc_restore_state(m, scratch, STATE_BYTES) == GC_OK) {
            fprintf(stderr, "accepted malformed byte at offset %zu\n", at);
            exit(1);
        }
        scratch[at] = state[at];
    }
#ifdef GC_TEST_ALLOCATIONS
    const size_t outstanding = gc_test_alloc_outstanding();
    CHECK(gc_test_alloc_fail_at(1));
    CHECK(gc_restore_state(m, state, STATE_BYTES) == GC_OUT_OF_MEMORY);
    CHECK(gc_test_alloc_outstanding() == outstanding);
    CHECK(gc_test_alloc_fail_at(0));
#endif
    gc_audio_read_info read = {.struct_size = sizeof read};
    int16_t pair[2] = {1, 2};
    CHECK(gc_read_audio(m, cursor, &read, pair, 1) == GC_OK);
    CHECK(read.frames_read == 1 && !pair[0] && !pair[1]);
    equal_state(m);
    field = 1;
    play(m, &win->steps[field]);
    play(control, &win->steps[field]);
    save(control, state);
    equal_state(m);

    /* Even unused DOL header bytes are part of the identity. */
    game other = *g;
    other.bytes[255] ^= 1;
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, other.bytes, other.size) == GC_OK);
    CHECK(gc_restore_state(m, state, STATE_BYTES) == GC_UNSUPPORTED_CONTENT);
    CHECK(gc_load_homebrew(m, GC_CONTENT_DOL, g->bytes, g->size) == GC_OK);
    restore(m);
    equal_state(m);
    CHECK(gc_reset(m) == GC_OK && gc_reset(control) == GC_OK);
    save(control, state);
    equal_state(m);

    other.profile = GC_PROFILE_HOMEBREW_CPU;
    gc_machine *cpu = create(&other);
    CHECK(gc_restore_state(cpu, state, STATE_BYTES) == GC_UNSUPPORTED_CONTENT);
    gc_destroy(cpu);
    other.profile = GC_PROFILE_HOMEBREW_FPU;
    gc_machine *unsupported = create(&other);
    CHECK(gc_state_size(unsupported, &size) == GC_UNSUPPORTED_CAPABILITY && size == 99);
    CHECK(gc_save_state(unsupported, scratch, STATE_BYTES) == GC_UNSUPPORTED_CAPABILITY);
    CHECK(gc_restore_state(unsupported, state, STATE_BYTES) == GC_UNSUPPORTED_CAPABILITY);
    gc_destroy(unsupported);
#ifdef GC_TEST_ALLOCATIONS
    CHECK(gc_test_audio_set_generation(m, UINT64_MAX));
    CHECK(gc_restore_state(m, state, STATE_BYTES) != GC_OK);
    CHECK(audio(m).generation == UINT64_MAX);
    equal_state(m);
#endif
    gc_destroy(control);
    gc_destroy(m);
}

static void partial(const game *g, const tape *win) {
    gc_machine *a = create(g), *b = create(g);
    field = 0;
    pad(a, 0);
    pad(b, 0);
    /* Relay has written one byte of its second quad at this point. */
    advance(a, 720);
#ifdef GC_TEST_ALLOCATIONS
    gc_gx gx;
    CHECK(gc_test_gx_snapshot(a, &gx) && gx.pending_size == 1 && gx.quads == 1);
#endif
    save(a, state);
    restore(b);
    advance(a, FIELD_WORK - 720);
    advance(b, FIELD_WORK - 720);
    observe(a, &win->steps[0], 0);
    observe(b, &win->steps[0], 0);
    field = 1;
    pad(a, GC_PAD_RIGHT);
    pad(b, GC_PAD_RIGHT);
    advance(a, 77219);
    save(a, state);
    restore(b);
    advance(a, 1);
    advance(b, 1);
#ifdef GC_TEST_ALLOCATIONS
    uint32_t reply[3];
    /* SI forces the high bit of the low button byte. */
    CHECK(gc_test_si_port0_reply(a, reply) && (reply[0] >> 16) == (0x80u | GC_PAD_RIGHT));
    CHECK(gc_test_si_state_hash(a) == gc_test_si_state_hash(b));
#endif
    save(a, state);
    pad(a, GC_PAD_LEFT);
    pad(b, GC_PAD_LEFT);
    restore(b);
#ifdef GC_TEST_ALLOCATIONS
    CHECK(gc_test_si_state_hash(a) == gc_test_si_state_hash(b));
#endif
    advance(a, FIELD_WORK - 77221);
    advance(b, FIELD_WORK - 77221);
    save(a, state);
    restore(b);
    advance(a, 1);
    advance(b, 1);
    observe(a, &win->steps[1], 0);
    observe(b, &win->steps[1], 0);
    compare_registers(a, b);
    save(a, state);
    equal_state(b);
    gc_destroy(b);
    gc_destroy(a);
}

static void interrupt_and_stop(void) {
    /* Enable EE, set DEC to zero, cross its next timebase edge, vector to
     * the handler, increment r6, return and fault on the unlisted word. */
    const uint32_t words[] = {0x3c600000, 0x60638000, 0x7c600124, 0x38600000, 0x7c7603a6,
                              0x60000000, 0x60000000, 0x60000000, 0x00000000};
    game g = {.profile = GC_PROFILE_HOMEBREW_CPU, .size = 0x208};
    put32(g.bytes, 0x100);
    put32(g.bytes + 0x48, 0x80003100);
    put32(g.bytes + 0x90, sizeof words);
    put32(g.bytes + 0xe0, 0x80003100);
    put32(g.bytes + 4, 0x200);
    put32(g.bytes + 0x4c, 0x80000900);
    put32(g.bytes + 0x94, 8);
    for (size_t i = 0; i < sizeof words / sizeof words[0]; ++i) put32(g.bytes + 0x100 + 4*i, words[i]);
    put32(g.bytes + 0x200, 0x38c60001);
    put32(g.bytes + 0x204, 0x4c000064);
    gc_machine *a = create(&g), *b = create(&g);
    advance(a, 7);
    save(a, state);
    restore(b);
    advance(a, 1);
    advance(b, 1);
    gc_interrupt_state irq = {.struct_size = sizeof irq};
    CHECK(gc_read_interrupt_state(b, &irq) == GC_OK && (irq.pending & GC_INT_DECREMENTER_PENDING));
    save(a, state);
    restore(b);
    advance(a, 2);
    advance(b, 2);
    compare_registers(a, b);
    gc_registers regs;
    CHECK(gc_read_registers(b, &regs) == GC_OK && regs.gpr[6] == 1);
    gc_progress p;
    CHECK(gc_advance(a, 1, &p) == GC_OK && p.stop == GC_UNSUPPORTED && !p.retired);
    save(a, state);
    restore(b);
    CHECK(gc_advance(b, 1, &p) == GC_OK && p.stop == GC_UNSUPPORTED && !p.retired);
    equal_state(b);
    gc_destroy(b);
    gc_destroy(a);
}

int main(int argc, char **argv) {
    CHECK(argc == 3 || argc == 4);
    state = malloc(STATE_BYTES + 1);
    scratch = malloc(STATE_BYTES + 1);
    CHECK(state && scratch);
    tape win = {0}, branch = {0}, board = {0}, wrong = {0};
    read_tapes(argv[2], &win, &branch, &board, &wrong);
    const game relay = load(argv[1], GC_PROFILE_HOMEBREW_PAIRED);
    unsigned counts[5];
    test = "state_replay";
    checks = 0;
    replay(&relay, &win, &branch, 4);
    counts[0] = checks;
    test = "state_refusal";
    checks = 0;
    reject(&relay, &win);
    counts[1] = checks;
    test = "state_partial";
    checks = 0;
    partial(&relay, &win);
    counts[2] = checks;
    test = "state_interrupt";
    checks = 0;
    interrupt_and_stop();
    counts[3] = checks;
    test = "state_reset";
    checks = 0;
    reset_case(&relay, &win);
    counts[4] = checks;
    if (argc == 4) {
        test = "2048";
        const game puzzle = load(argv[3], GC_PROFILE_HOMEBREW_CPU);
        replay(&puzzle, &board, &wrong, 1);
    }
#ifdef GC_TEST_ALLOCATIONS
    CHECK(gc_test_alloc_outstanding() == 0);
#endif
    free(scratch);
    free(state);
    if (argc == 3) {
        const char *names[] = {"state_replay", "state_refusal", "state_partial", "state_interrupt", "state_reset"};
        printf("{\"ndebug\":true,\"cases\":[");
        for (unsigned i = 0; i < 5; ++i)
            printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"passed\"}", i ? "," : "", names[i], counts[i]);
        puts("]}");
    } else puts("SAVE_STATE_PASS");
    return 0;
}
