/* Phase 24a: public audio observations against the frozen model and original PCM tapes. */
#include "gamecubicle/gamecubicle.h"
#include "test_ai.h"
#include "test_int.h"
#include "test_si.h"

#include <inttypes.h>
#include <stdio.h>
#include <string.h>

/* These functions are exported only by the private archive. This consumer uses
 * the function ABI without compiling with the core's private allocation macro. */
int gc_test_alloc_fail_at(unsigned index);
size_t gc_test_alloc_attempts(void);
size_t gc_test_alloc_outstanding(void);

#define FAST_PERIOD 0x2784u /* ref:rate.bits_2.0 */
#define FAST_BLOCK 0x13c20u /* ref:rate.bits_2.2 */
#define SLOW_PERIOD 15174u /* ref:rate.bits_64.1 */
#define SLOW_BLOCK 121392u /* ref:rate.bits_64.2 */
#define TICK_RATE 486000000u /* ref:tracer.partial.rate.0 */
#define PARTIAL_TICK 40494u /* ref:tracer.partial.first_frame_tick */
#define CROSS_BLOCK_TICK 80958u /* ref:tracer.cross_block.first_frame_tick */
#define RING_FRAMES 16384u /* ref:reader.overrun.0.3 */
#define OVERRUN_END 16400u /* ref:reader.overrun.0.2 */
#define OVERRUN_OLDEST 16u /* ref:reader.overrun.0.1 */
#define OVERRUN_FIRST_TICK 171972u /* ref:reader.overrun.1.first_frame_tick */
#define OVERRUN_LOST_A 13u /* ref:reader.overrun.1.lost */
#define OVERRUN_LOST_B 1u /* ref:reader.overrun.2.lost */

#define CHECK(condition) do { \
    ++checks; \
    if (!(condition)) { \
        fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #condition); \
        return 1; \
    } \
} while (0)

#define COUNT(items) (sizeof(items) / sizeof((items)[0]))
#define ENTRY UINT32_C(0x80003100)
#define TAPE_ADDR UINT32_C(0x80006000)
#define EDGE_ADDR UINT32_C(0x817fffe0)
#define TRACER_ENABLE 30u
#define FRAME_BLOCK 8u
#define TICKS_PER_WORK 3u
#define WORD_CAPACITY 512u
#define IMAGE_SIZE (0x100u + WORD_CAPACITY * 4u + 96u)
#define READ_CAPACITY 20u

static unsigned checks;
static const char *active;

/* Expected native values are independent of the byte layout used below to load the DOL. */
static const int16_t tracer_samples[] = {
    32000,-16259, 32256,-16258, 32512,-16257, -32768,16512,
    -32512,16513, -32256,16514, -32000,16515, -31744,16516,
    -31488,16517, -31232,16518, -30976,16519, -30720,16520,
    -30464,16521, -30208,16522, -29952,16523, -29696,16524
};
static const uint8_t tracer_bytes[] = {
    0x7d,0x00,0xc0,0x7d, 0x7e,0x00,0xc0,0x7e, 0x7f,0x00,0xc0,0x7f, 0x80,0x00,0x40,0x80,
    0x81,0x00,0x40,0x81, 0x82,0x00,0x40,0x82, 0x83,0x00,0x40,0x83, 0x84,0x00,0x40,0x84,
    0x85,0x00,0x40,0x85, 0x86,0x00,0x40,0x86, 0x87,0x00,0x40,0x87, 0x88,0x00,0x40,0x88,
    0x89,0x00,0x40,0x89, 0x8a,0x00,0x40,0x8a, 0x8b,0x00,0x40,0x8b, 0x8c,0x00,0x40,0x8c
};
static const int16_t edge_samples[] = {
    32767,-32768, -32768,32767, -1,1, 0,0, -256,256, 32513,-32511, 258,-258, 12345,-23456
};
static const uint8_t edge_bytes[] = {
    0x7f,0xff,0x80,0x00, 0x80,0x00,0x7f,0xff, 0xff,0xff,0x00,0x01, 0x00,0x00,0x00,0x00,
    0xff,0x00,0x01,0x00, 0x7f,0x01,0x81,0x01, 0x01,0x02,0xfe,0xfe, 0x30,0x39,0xa4,0x60
};
static const int16_t silence[2u * READ_CAPACITY];

typedef struct {
    uint32_t words[WORD_CAPACITY];
    uint32_t tick;
    size_t used;
} program;

static uint32_t d_op(uint32_t opcode, uint32_t reg, uint32_t base, uint16_t value) {
    return (opcode << 26) | (reg << 21) | (base << 16) | value;
}

static int emit(program *p, uint32_t word) {
    CHECK(p->used < COUNT(p->words));
    p->words[p->used++] = word;
    p->tick += TICKS_PER_WORK;
    return 0;
}

static int begin_program(program *p) {
    /* r3 = DSP MMIO, r4 = AI MMIO. The guest writes via sth and stw. */
    CHECK(emit(p, d_op(15, 3, 0, 0xcc00)) == 0);
    CHECK(emit(p, d_op(24, 3, 3, 0x5000)) == 0);
    CHECK(emit(p, d_op(15, 4, 0, 0xcc00)) == 0);
    CHECK(emit(p, d_op(24, 4, 4, 0x6c00)) == 0);
    return 0;
}

static int wait_until(program *p, uint32_t tick) {
    CHECK(tick >= p->tick && (tick - p->tick) % TICKS_PER_WORK == 0);
    const uint32_t instructions = (tick - p->tick) / TICKS_PER_WORK;
    if (instructions < 4u) {
        while (p->tick < tick) CHECK(emit(p, UINT32_C(0x60000000)) == 0); /* nop */
    } else {
        const uint32_t count = instructions - 3u;
        CHECK(emit(p, d_op(15, 7, 0, (uint16_t)(count >> 16))) == 0);
        CHECK(emit(p, d_op(24, 7, 7, (uint16_t)count)) == 0);
        CHECK(emit(p, UINT32_C(0x7ce903a6)) == 0); /* mtctr r7 */
        CHECK(emit(p, UINT32_C(0x42000000)) == 0); /* bdnz at this address */
        p->tick = tick;
    }
    return 0;
}

static int store_at(program *p, uint32_t tick, uint32_t base, uint16_t offset, uint16_t value) {
    CHECK(tick >= TICKS_PER_WORK && wait_until(p, tick - TICKS_PER_WORK) == 0);
    CHECK(emit(p, d_op(14, 5, 0, value)) == 0);
    CHECK(emit(p, d_op(base == 3 ? 44u : 36u, 5, base, offset)) == 0);
    return 0;
}

static int store_next(program *p, uint32_t base, uint16_t offset, uint16_t value) {
    return store_at(p, p->tick + TICKS_PER_WORK, base, offset, value);
}

static void be32(uint8_t *dst, uint32_t word) {
    dst[0] = (uint8_t)(word >> 24);
    dst[1] = (uint8_t)(word >> 16);
    dst[2] = (uint8_t)(word >> 8);
    dst[3] = (uint8_t)word;
}

static size_t make_image(const program *p, uint8_t image[IMAGE_SIZE]) {
    const uint32_t text_size = (uint32_t)p->used * 4u;
    const uint32_t data = 0x100u + text_size;
    memset(image, 0, 0x100u);
    be32(image + 0x00u, 0x100u);
    be32(image + 0x1cu, data);
    be32(image + 0x20u, data + sizeof(tracer_bytes));
    be32(image + 0x48u, ENTRY);
    be32(image + 0x64u, TAPE_ADDR);
    be32(image + 0x68u, EDGE_ADDR);
    be32(image + 0x90u, text_size);
    be32(image + 0xacu, sizeof(tracer_bytes));
    be32(image + 0xb0u, sizeof(edge_bytes));
    be32(image + 0xe0u, ENTRY);
    for (size_t i = 0; i < p->used; ++i) be32(image + 0x100u + i * 4u, p->words[i]);
    memcpy(image + data, tracer_bytes, sizeof(tracer_bytes));
    memcpy(image + data + sizeof(tracer_bytes), edge_bytes, sizeof(edge_bytes));
    return (size_t)data + sizeof(tracer_bytes) + sizeof(edge_bytes);
}

static gc_status create_profile(gc_profile_id profile, const uint8_t *image, size_t size, gc_machine **out) {
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, image, size, out);
}

static int create_program(const program *p, gc_machine **out) {
    uint8_t image[IMAGE_SIZE];
    const size_t size = make_image(p, image);
    CHECK(create_profile(GC_PROFILE_HOMEBREW_AUDIO, image, size, out) == GC_OK);
    return 0;
}

static int to_tick(gc_machine *machine, uint32_t *tick, uint32_t target, uint32_t chunk) {
    CHECK(target >= *tick && (target - *tick) % TICKS_PER_WORK == 0);
    CHECK(chunk > 0 && chunk <= GC_MAX_BUDGET);
    while (*tick < target) {
        const uint32_t remaining = (target - *tick) / TICKS_PER_WORK;
        const uint32_t budget = remaining < chunk ? remaining : chunk;
        gc_progress progress;
        CHECK(gc_advance(machine, budget, &progress) == GC_OK &&
              progress.stop == GC_BUDGET_EXHAUSTED && progress.retired == budget);
        *tick += TICKS_PER_WORK * budget;
    }
    gc_guest_time time = {.struct_size = sizeof(time)};
    CHECK(gc_read_guest_time(machine, &time) == GC_OK && time.ticks == target);
    return 0;
}

static int window(const gc_machine *machine, uint64_t generation, uint64_t oldest, uint64_t end,
                  uint64_t refusals) {
    gc_audio_info info = {.struct_size = sizeof(info)};
    CHECK(gc_query_audio(machine, &info) == GC_OK);
    CHECK(info.struct_size == sizeof(info) && info.capacity_frames == RING_FRAMES &&
          info.generation == generation && info.oldest_serial == oldest &&
          info.end_serial == end && info.refused_blocks == refusals);
    return 0;
}

static int read_empty(const gc_machine *machine, gc_audio_cursor cursor, size_t capacity,
                      uint64_t next, uint64_t lost) {
    int16_t guard[] = {12345, -23456};
    CHECK(capacity <= 1);
    gc_audio_read_info info = {.struct_size = sizeof(info)};
    CHECK(gc_read_audio(machine, cursor, &info, capacity ? guard : NULL, capacity) == GC_OK);
    CHECK(info.struct_size == sizeof(info) && info.frames_read == 0 && info.source_kind == GC_AUDIO_SOURCE_NONE &&
          info.rate_numerator == 0 && info.ticks_per_frame == 0 && info.reserved == 0 &&
          info.first_frame_serial == 0 && info.first_frame_tick == 0 &&
          info.next_serial == next && info.lost_frames == lost);
    CHECK(guard[0] == 12345 && guard[1] == -23456);
    return 0;
}

static int samples_equal(const int16_t *observed, const int16_t *expected, size_t frames) {
    return memcmp(observed, expected, frames * 2u * sizeof(*observed)) == 0;
}

typedef struct {
    uint32_t frames, kind, period;
    uint64_t tick;
    const int16_t *samples;
} span;

static int read_span(const gc_machine *machine, gc_audio_cursor cursor, size_t capacity,
                     uint64_t lost, span expected) {
    int16_t samples[2u * READ_CAPACITY + 2u];
    CHECK(expected.frames > 0 && expected.frames <= capacity && capacity <= READ_CAPACITY);
    for (size_t i = 0; i < COUNT(samples); ++i) samples[i] = 12345;
    gc_audio_read_info info = {.struct_size = sizeof(info)};
    CHECK(gc_read_audio(machine, cursor, &info, samples + 1, capacity) == GC_OK);
    CHECK(info.struct_size == sizeof(info) && info.frames_read == expected.frames &&
          info.source_kind == expected.kind && info.rate_numerator == TICK_RATE &&
          info.ticks_per_frame == expected.period && info.reserved == 0 &&
          info.first_frame_serial == cursor.serial + lost && info.first_frame_tick == expected.tick &&
          info.next_serial == cursor.serial + lost + expected.frames && info.lost_frames == lost);
    CHECK(samples_equal(samples + 1, expected.samples, expected.frames));
    CHECK(samples[0] == 12345);
    for (size_t i = 1u + 2u * expected.frames; i < COUNT(samples); ++i) CHECK(samples[i] == 12345);
    return 0;
}

static int start_tape(program *p, uint16_t length) {
    CHECK(begin_program(p) == 0);
    CHECK(store_next(p, 3, 48, 0) == 0 && store_next(p, 3, 50, 0x6000) == 0);
    CHECK(store_at(p, TRACER_ENABLE, 3, 54, (uint16_t)(0x8000u | length)) == 0);
    return 0;
}

static int one_pcm_program(program *p) {
    CHECK(start_tape(p, 1) == 0);
    CHECK(wait_until(p, TRACER_ENABLE + FAST_BLOCK) == 0 && emit(p, 0) == 0);
    return 0;
}

static int stopped(gc_machine *machine, uint32_t fault_pc) {
    gc_progress progress;
    CHECK(gc_advance(machine, GC_MAX_BUDGET, &progress) == GC_OK &&
          progress.stop == GC_UNSUPPORTED && progress.retired == 0 &&
          progress.pc == fault_pc && progress.instruction == 0);
    return 0;
}

static int read_first_pcm(const gc_machine *machine, uint64_t generation) {
    CHECK(read_span(machine, (gc_audio_cursor){generation, 0}, 9, 0,
                    (span){8, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, TRACER_ENABLE + FAST_PERIOD, tracer_samples}) == 0);
    return 0;
}

static int create_pcm(gc_machine **machine) {
    program p = {0};
    uint32_t tick = 0;
    CHECK(one_pcm_program(&p) == 0 && create_program(&p, machine) == 0);
    CHECK(to_tick(*machine, &tick, TRACER_ENABLE + FAST_BLOCK, GC_MAX_BUDGET) == 0);
    CHECK(stopped(*machine, ENTRY + (uint32_t)(p.used - 1u) * 4u) == 0);
    CHECK(window(*machine, 1, 0, 8, 0) == 0);
    return 0;
}

static int audio_cursor(void) {
    gc_machine *machine = NULL;
    CHECK(create_pcm(&machine) == 0);
    const uint64_t before = gc_test_audio_ring_hash(machine);
    const gc_audio_cursor a = {1, 3}, b = {1, 0};
    const span partial = {2, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, PARTIAL_TICK, tracer_samples + 6};
    CHECK(read_span(machine, a, 2, 0, partial) == 0);
    CHECK(read_span(machine, b, 1, 0, (span){1, GC_AUDIO_SOURCE_PCM, FAST_PERIOD,
                   TRACER_ENABLE + FAST_PERIOD, tracer_samples}) == 0);
    CHECK(read_span(machine, (gc_audio_cursor){1, 1}, 2, 0, (span){2, GC_AUDIO_SOURCE_PCM,
                   FAST_PERIOD, TRACER_ENABLE + 2u * FAST_PERIOD, tracer_samples + 2}) == 0);
    CHECK(read_span(machine, a, 2, 0, partial) == 0);
    CHECK(read_span(machine, (gc_audio_cursor){1, 5}, 10, 0,
                    (span){3, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, TRACER_ENABLE + 6u * FAST_PERIOD,
                           tracer_samples + 10}) == 0);
    CHECK(read_empty(machine, a, 0, 3, 0) == 0 && read_empty(machine, (gc_audio_cursor){1, 8}, 1, 8, 0) == 0);
    gc_registers regs;
    CHECK(gc_read_registers(machine, &regs) == GC_OK);
    for (unsigned i = 0; i < 12; ++i) CHECK(stopped(machine, regs.pc) == 0);
    CHECK(window(machine, 1, 0, 8, 0) == 0 && read_first_pcm(machine, 1) == 0);
    CHECK(before != 0 && gc_test_audio_ring_hash(machine) == before);
    gc_destroy(machine);
    return 0;
}

static int audio_overrun(void) {
    program p = {0};
    gc_machine *machine = NULL;
    uint32_t tick = 0;
    CHECK(emit(&p, UINT32_C(0x48000000)) == 0 && create_program(&p, &machine) == 0); /* b . */
    const uint32_t final_due = (OVERRUN_END / FRAME_BLOCK) * FAST_BLOCK;
    CHECK(to_tick(machine, &tick, final_due - TICKS_PER_WORK, GC_MAX_BUDGET) == 0);
    CHECK(window(machine, 1, OVERRUN_OLDEST - FRAME_BLOCK, OVERRUN_END - FRAME_BLOCK, 0) == 0);
    CHECK(to_tick(machine, &tick, final_due, 1) == 0 && window(machine, 1, OVERRUN_OLDEST, OVERRUN_END, 0) == 0);
    CHECK(read_span(machine, (gc_audio_cursor){1, 3}, 2, OVERRUN_LOST_A,
                    (span){2, GC_AUDIO_SOURCE_DISABLED, FAST_PERIOD, OVERRUN_FIRST_TICK, silence}) == 0);
    CHECK(read_span(machine, (gc_audio_cursor){1, 15}, 1, OVERRUN_LOST_B,
                    (span){1, GC_AUDIO_SOURCE_DISABLED, FAST_PERIOD, OVERRUN_FIRST_TICK, silence}) == 0);
    CHECK(read_empty(machine, (gc_audio_cursor){1, 3}, 0, OVERRUN_OLDEST, OVERRUN_LOST_A) == 0);
    CHECK(read_span(machine, (gc_audio_cursor){1, RING_FRAMES - 2u}, 5, 0,
                    (span){5, GC_AUDIO_SOURCE_DISABLED, FAST_PERIOD,
                           (uint64_t)(RING_FRAMES - 1u) * FAST_PERIOD, silence}) == 0);
    gc_destroy(machine);
    return 0;
}

static int audio_homogeneous(void) {
    program p = {0};
    gc_machine *machine = NULL;
    uint32_t tick = 0;
    const uint32_t first_enable = FAST_BLOCK + 30u;
    const uint32_t first_due = first_enable + FAST_BLOCK;
    const uint32_t second_enable = first_due + 12u;
    const uint32_t second_due = second_enable + FAST_BLOCK;
    CHECK(begin_program(&p) == 0);
    CHECK(store_next(&p, 3, 48, 0x017f) == 0 && store_next(&p, 3, 50, 0xffe0) == 0);
    CHECK(store_at(&p, first_enable, 3, 54, 0x8001) == 0);
    CHECK(store_at(&p, first_due + 6u, 3, 54, 0) == 0);
    CHECK(store_at(&p, second_enable, 3, 54, 0x8001) == 0);
    /* The second PCM block reloads the first invalid physical address. Its successor
     * consumes the pending invalid block before reloading the programmed zero length. */
    CHECK(store_next(&p, 3, 48, 0x0180) == 0 && store_next(&p, 3, 50, 0) == 0);
    CHECK(store_at(&p, second_due + 6u, 3, 54, 0x8000) == 0);
    CHECK(store_at(&p, second_due + 2u * FAST_BLOCK + 6u, 3, 54, 0) == 0);
    CHECK(wait_until(&p, second_due + 3u * FAST_BLOCK) == 0 && emit(&p, 0) == 0);

    CHECK(create_program(&p, &machine) == 0);
    CHECK(to_tick(machine, &tick, second_due + 3u * FAST_BLOCK, GC_MAX_BUDGET) == 0);
    CHECK(window(machine, 1, 0, 48, 1) == 0);
    const span expected[] = {
        {8, GC_AUDIO_SOURCE_DISABLED, FAST_PERIOD, FAST_PERIOD, silence},
        {8, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, first_enable + FAST_PERIOD, edge_samples},
        {8, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, second_enable + FAST_PERIOD, edge_samples},
        {8, GC_AUDIO_SOURCE_INVALID, FAST_PERIOD, second_due + FAST_PERIOD, silence},
        {8, GC_AUDIO_SOURCE_ZERO_LENGTH, FAST_PERIOD, second_due + FAST_BLOCK + FAST_PERIOD, silence},
        {8, GC_AUDIO_SOURCE_DISABLED, FAST_PERIOD, second_due + 2u * FAST_BLOCK + FAST_PERIOD, silence},
    };
    for (size_t i = 0; i < COUNT(expected); ++i)
        CHECK(read_span(machine, (gc_audio_cursor){1, FRAME_BLOCK * i}, READ_CAPACITY, 0, expected[i]) == 0);
    gc_destroy(machine);
    return 0;
}

static int audio_clock_limit(void) {
    program p = {0};
    CHECK(emit(&p, UINT32_C(0x48000000)) == 0); /* branch to self */
    const uint32_t half_line = 36u * 429u;
    for (uint32_t final_budget = 2; final_budget > 0; --final_budget) {
        gc_machine *machine = NULL;
        CHECK(create_program(&p, &machine) == 0);
        CHECK(gc_test_ai_set_ticks(machine, UINT64_MAX - FAST_BLOCK) == 1);
        gc_progress progress;
        uint32_t remaining = FAST_BLOCK / TICKS_PER_WORK - 1u;
        while (remaining) {
            const uint32_t budget = remaining < GC_MAX_BUDGET ? remaining : GC_MAX_BUDGET;
            CHECK(gc_advance(machine, budget, &progress) == GC_OK &&
                  progress.stop == GC_BUDGET_EXHAUSTED && progress.retired == budget);
            remaining -= budget;
        }
        gc_guest_time time = {.struct_size = sizeof(time)};
        CHECK(gc_read_guest_time(machine, &time) == GC_OK && time.ticks == UINT64_MAX - TICKS_PER_WORK);
        CHECK(window(machine, 1, 0, 0, 0) == 0);
        CHECK(gc_advance(machine, final_budget, &progress) == GC_OK);
        CHECK(gc_read_guest_time(machine, &time) == GC_OK &&
              time.ticks == UINT64_MAX && time.timebase == UINT64_MAX / 12u);
        CHECK(progress.stop == GC_CLOCK_EXHAUSTED && progress.retired == 1 &&
              progress.pc == ENTRY && progress.instruction == 0);
        CHECK(window(machine, 1, 0, FRAME_BLOCK, 0) == 0);
        CHECK(gc_advance(machine, 1, &progress) == GC_OK &&
              progress.stop == GC_CLOCK_EXHAUSTED && progress.retired == 0 &&
              progress.pc == ENTRY && progress.instruction == 0);
        CHECK(gc_advance(machine, 0, &progress) == GC_OK &&
              progress.stop == GC_BUDGET_EXHAUSTED && progress.retired == 0 &&
              progress.pc == ENTRY && progress.instruction == 0);
        CHECK(gc_advance(machine, GC_MAX_BUDGET + 1u, &progress) == GC_INVALID_ARGUMENT &&
              progress.stop == GC_BUDGET_EXHAUSTED && progress.retired == 0 &&
              progress.pc == ENTRY && progress.instruction == 0);
        CHECK(gc_read_guest_time(machine, &time) == GC_OK && time.ticks == UINT64_MAX);
        CHECK(window(machine, 1, 0, FRAME_BLOCK, 0) == 0);
        CHECK(read_span(machine, (gc_audio_cursor){1, 0}, FRAME_BLOCK, 0,
                        (span){FRAME_BLOCK, GC_AUDIO_SOURCE_DISABLED, FAST_PERIOD,
                               UINT64_MAX - (FRAME_BLOCK - 1u) * FAST_PERIOD, silence}) == 0);
        CHECK(read_span(machine, (gc_audio_cursor){1, FRAME_BLOCK - 1u}, 1, 0,
                        (span){1, GC_AUDIO_SOURCE_DISABLED, FAST_PERIOD, UINT64_MAX, silence}) == 0);
        CHECK(read_empty(machine, (gc_audio_cursor){1, FRAME_BLOCK}, 1, FRAME_BLOCK, 0) == 0);
        uint8_t order[8];
        CHECK(gc_test_ai_order(machine, order, COUNT(order)) == FAST_BLOCK / half_line + 1u);
        CHECK(order[FAST_BLOCK / half_line] == GC_TEST_AI_DMA_EVENT);
        CHECK(gc_reset(machine) == GC_OK && window(machine, 2, 0, 0, 0) == 0);
        CHECK(gc_advance(machine, 1, &progress) == GC_OK &&
              progress.stop == GC_BUDGET_EXHAUSTED && progress.retired == 1);
        gc_destroy(machine);
    }

    /* A representable final VI boundary still runs with its own tick, even when
     * the following boundary and the next retirement are both beyond the clock. */
    for (uint64_t tail = 0; tail <= 1; ++tail) {
        gc_machine *machine = NULL;
        const uint64_t last = UINT64_MAX - tail;
        CHECK(create_program(&p, &machine) == 0);
        CHECK(gc_test_ai_set_ticks(machine, last - half_line) == 1);
        gc_progress progress;
        CHECK(gc_advance(machine, GC_MAX_BUDGET, &progress) == GC_OK &&
              progress.stop == GC_BUDGET_EXHAUSTED && progress.retired == GC_MAX_BUDGET);
        const uint32_t remaining = half_line / TICKS_PER_WORK - GC_MAX_BUDGET;
        CHECK(gc_advance(machine, remaining + 1u, &progress) == GC_OK &&
              progress.stop == GC_CLOCK_EXHAUSTED && progress.retired == remaining);
        gc_guest_time time = {.struct_size = sizeof(time)};
        CHECK(gc_read_guest_time(machine, &time) == GC_OK && time.ticks == last);
        uint8_t event;
        CHECK(gc_test_ai_order(machine, &event, 1) == 1 && event == GC_TEST_AI_VI_EVENT);
        CHECK(window(machine, 1, 0, 0, 0) == 0);
        gc_destroy(machine);
    }
    return 0;
}

static int audio_sample_ticks(void) {
    program p = {0};
    const uint32_t first_due = TRACER_ENABLE + FAST_BLOCK;
    const uint32_t second_due = first_due + FAST_BLOCK;
    const uint32_t third_due = second_due + SLOW_BLOCK;
    /* The re-anchor makes the first fast sample exactly one slow period after the previous
     * frame. The rate field alone is enough to force this particular read boundary. */
    const uint32_t fast_again = third_due + SLOW_PERIOD - FAST_PERIOD;
    const uint32_t fourth_due = fast_again + FAST_BLOCK;
    CHECK(start_tape(&p, 2) == 0);
    CHECK(store_at(&p, second_due - TICKS_PER_WORK, 4, 0, 64) == 0);
    CHECK(store_at(&p, third_due + 6u, 3, 54, 0) == 0);
    CHECK(store_next(&p, 4, 0, 0) == 0);
    CHECK(store_at(&p, fast_again, 3, 54, 0x8002) == 0);
    CHECK(wait_until(&p, fourth_due) == 0 && emit(&p, 0) == 0);

    const uint32_t chunks[] = {GC_MAX_BUDGET, 937};
    for (size_t run = 0; run < COUNT(chunks); ++run) {
        gc_machine *machine = NULL;
        uint32_t tick = 0;
        CHECK(create_program(&p, &machine) == 0);
        CHECK(to_tick(machine, &tick, first_due - TICKS_PER_WORK, chunks[run]) == 0);
        CHECK(window(machine, 1, 0, 0, 0) == 0);
        CHECK(to_tick(machine, &tick, first_due, chunks[run]) == 0 && window(machine, 1, 0, 8, 0) == 0);
        CHECK(read_span(machine, (gc_audio_cursor){1, 3}, 2, 0,
                        (span){2, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, PARTIAL_TICK, tracer_samples + 6}) == 0);
        CHECK(to_tick(machine, &tick, second_due - TICKS_PER_WORK, chunks[run]) == 0);
        CHECK(window(machine, 1, 0, 8, 0) == 0);
        CHECK(to_tick(machine, &tick, second_due, chunks[run]) == 0 && window(machine, 1, 0, 16, 0) == 0);
        CHECK(read_span(machine, (gc_audio_cursor){1, 7}, 3, 0,
                        (span){3, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, CROSS_BLOCK_TICK, tracer_samples + 14}) == 0);
        CHECK(to_tick(machine, &tick, third_due - TICKS_PER_WORK, chunks[run]) == 0);
        CHECK(window(machine, 1, 0, 16, 0) == 0);
        CHECK(to_tick(machine, &tick, third_due, chunks[run]) == 0 && window(machine, 1, 0, 24, 0) == 0);
        CHECK(to_tick(machine, &tick, fourth_due, chunks[run]) == 0 && window(machine, 1, 0, 32, 0) == 0);
        CHECK(read_span(machine, (gc_audio_cursor){1, 15}, 3, 0,
                        (span){1, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, second_due, tracer_samples + 30}) == 0);
        CHECK(read_span(machine, (gc_audio_cursor){1, 16}, 11, 0,
                        (span){8, GC_AUDIO_SOURCE_PCM, SLOW_PERIOD, second_due + SLOW_PERIOD, tracer_samples}) == 0);
        CHECK(read_span(machine, (gc_audio_cursor){1, 24}, 11, 0,
                        (span){8, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, third_due + SLOW_PERIOD, tracer_samples}) == 0);

        /* Each work partition independently reproduces the same tape, also pulled in
         * different reader partitions. The focused boundary reads above span captures. */
        size_t serial = 0;
        while (serial < 16u) {
            const uint32_t pull = run == 0 ? 16u : (serial < 14u ? 3u : 1u);
            CHECK(read_span(machine, (gc_audio_cursor){1, serial}, pull, 0,
                            (span){pull, GC_AUDIO_SOURCE_PCM, FAST_PERIOD,
                                   TRACER_ENABLE + (serial + 1u) * FAST_PERIOD, tracer_samples + 2u * serial}) == 0);
            serial += pull;
        }
        gc_destroy(machine);
    }
    return audio_clock_limit();
}

typedef struct {
    uint16_t high, low, length;
    uint32_t period, count, first_kind, second_kind;
    const int16_t *first_samples;
} dma_episode;

typedef struct {
    uint32_t due;
    span expected;
    uint16_t high, low, length;
} dma_expectation;

static uint32_t next_seed(uint32_t seed) {
    seed ^= seed << 13;
    seed ^= seed >> 17;
    return seed ^ (seed << 5);
}

static int emit_episode(program *p, dma_episode episode, dma_expectation expected[2]) {
    CHECK(store_next(p, 3, 54, 0x7fff) == 0); /* Disable with all length bits set. */
    CHECK(store_next(p, 4, 0, episode.period == SLOW_PERIOD ? 0x8040 : 0x8000) == 0);
    CHECK(store_next(p, 3, 48, episode.high) == 0 && store_next(p, 3, 50, episode.low) == 0);
    CHECK(store_next(p, 3, 54, episode.length) == 0);
    const uint32_t enable = p->tick - TICKS_PER_WORK;
    CHECK(emit(p, d_op(40, 8, 3, 48)) == 0); /* lhz r8, 48(r3) */
    CHECK(emit(p, d_op(40, 9, 3, 50)) == 0);
    CHECK(emit(p, d_op(40, 10, 3, 54)) == 0);
    CHECK(episode.count == 1 || episode.count == 2);
    for (uint32_t i = 0; i < episode.count; ++i) {
        const uint32_t first = enable + (1u + FRAME_BLOCK * i) * episode.period;
        expected[i] = (dma_expectation){
            first + (FRAME_BLOCK - 1u) * episode.period,
            {FRAME_BLOCK, i == 0 ? episode.first_kind : episode.second_kind, episode.period,
             first, i == 0 ? episode.first_samples : silence},
            (uint16_t)(episode.high & 0x03ffu), (uint16_t)(episode.low & 0xffe0u), episode.length
        };
    }
    CHECK(wait_until(p, expected[episode.count - 1u].due) == 0);
    return 0;
}

static int hostile_replay(const program *p, const dma_expectation *expected, size_t count, uint32_t chunk,
                          int16_t edge_pair[2]) {
    gc_machine *machine = NULL;
    uint32_t tick = 0;
    uint64_t refusals = 0;
    int recovered = 0;
    CHECK(create_program(p, &machine) == 0);
    for (size_t i = 0; i < count; ++i) {
        const uint64_t serial = i * FRAME_BLOCK;
        const dma_expectation *block = &expected[i];
        CHECK(to_tick(machine, &tick, block->due - TICKS_PER_WORK, chunk) == 0);
        CHECK(window(machine, 1, 0, serial, refusals) == 0);
        CHECK(to_tick(machine, &tick, block->due, chunk) == 0);
        refusals += block->expected.kind == GC_AUDIO_SOURCE_INVALID;
        if (refusals && block->expected.kind == GC_AUDIO_SOURCE_PCM) recovered = 1;
        CHECK(window(machine, 1, 0, serial + FRAME_BLOCK, refusals) == 0);
        CHECK(read_span(machine, (gc_audio_cursor){1, serial}, FRAME_BLOCK, 0, block->expected) == 0);
        if (i > 0) {
            gc_registers regs;
            CHECK(gc_read_registers(machine, &regs) == GC_OK && regs.gpr[8] == block->high &&
                  regs.gpr[9] == block->low && regs.gpr[10] == block->length);
        }
    }
    CHECK(refusals > 0 && recovered);
    /* Frame eight is the first PCM frame in the final valid MEM1 block. */
    gc_audio_read_info info = {.struct_size = sizeof(info)};
    CHECK(gc_read_audio(machine, (gc_audio_cursor){1, 8}, &info, edge_pair, 1) == GC_OK &&
          info.frames_read == 1 && info.source_kind == GC_AUDIO_SOURCE_PCM);
    CHECK(samples_equal(edge_pair, edge_samples, 1));
    gc_destroy(machine);
    return 0;
}

static int channels_run(int16_t edge_pair[2]) {
    program p = {0};
    dma_expectation expected[12] = {
        {FAST_BLOCK, {FRAME_BLOCK, GC_AUDIO_SOURCE_DISABLED, FAST_PERIOD, FAST_PERIOD, silence}, 0, 0, 0}
    };
    CHECK(begin_program(&p) == 0 && wait_until(&p, FAST_BLOCK) == 0);
    /* The low mask lands on the final complete block, then advances to the first invalid one.
     * Starting at the 26-bit edge for two captures also checks against wrapping into MEM1. */
    const dma_episode boundaries[] = {
        {0xfd7f, 0xffff, 0x8002, FAST_PERIOD, 2, GC_AUDIO_SOURCE_PCM, GC_AUDIO_SOURCE_INVALID, edge_samples},
        {0xffff, 0xffff, 0xffff, SLOW_PERIOD, 2, GC_AUDIO_SOURCE_INVALID, GC_AUDIO_SOURCE_INVALID, silence},
        {0xffff, 0xffff, 0x8000, FAST_PERIOD, 1, GC_AUDIO_SOURCE_ZERO_LENGTH, GC_AUDIO_SOURCE_NONE, silence},
    };
    size_t count = 1;
    for (size_t i = 0; i < COUNT(boundaries); ++i) {
        CHECK(emit_episode(&p, boundaries[i], expected + count) == 0);
        count += boundaries[i].count;
    }
    uint32_t seed = UINT32_C(0x390bb317);
    for (unsigned i = 0; i < 4; ++i) {
        seed = next_seed(seed);
        /* Every seeded address is above 32 MiB after masking. Low address bits are
         * deliberately set and the bounded episode never drains its whole length. */
        const dma_episode episode = {
            (uint16_t)(0xfe00u | ((seed >> 16) & 0x01ffu)), (uint16_t)(seed | 31u),
            (uint16_t)(0x8001u | ((seed >> 1) & 0x7fffu)),
            (seed & 1u) ? FAST_PERIOD : SLOW_PERIOD, 1, GC_AUDIO_SOURCE_INVALID, GC_AUDIO_SOURCE_NONE, silence
        };
        CHECK(emit_episode(&p, episode, expected + count) == 0);
        ++count;
    }
    const dma_episode recovery = {
        0xfc00, 0x601f, 0x8001, SLOW_PERIOD, 1, GC_AUDIO_SOURCE_PCM, GC_AUDIO_SOURCE_NONE, tracer_samples
    };
    CHECK(count < COUNT(expected) && emit_episode(&p, recovery, expected + count) == 0 && emit(&p, 0) == 0);
    ++count;
    CHECK(hostile_replay(&p, expected, count, GC_MAX_BUDGET, edge_pair) == 0);
    int16_t split_pair[2];
    CHECK(hostile_replay(&p, expected, count, 937, split_pair) == 0);
    CHECK(samples_equal(split_pair, edge_pair, 1));
    return 0;
}

static int audio_channels(void) {
    int16_t edge_pair[2];
    return channels_run(edge_pair);
}

typedef struct {
    gc_registers regs;
    gc_control_registers control;
    gc_count_registers count;
    gc_guest_time time;
    gc_interrupt_state pi;
    uint64_t interrupt_hash, si_hash, dma_current, dma_refusals, dma_due;
    uint32_t dma_remaining, dma_status;
    uint8_t tape[sizeof(tracer_bytes)];
} guest_state;

static int observe_guest(const gc_machine *machine, guest_state *state) {
    state->time.struct_size = sizeof(state->time);
    state->pi.struct_size = sizeof(state->pi);
    CHECK(gc_read_registers(machine, &state->regs) == GC_OK &&
          gc_read_control_registers(machine, &state->control) == GC_OK &&
          gc_read_count_registers(machine, &state->count) == GC_OK &&
          gc_read_guest_time(machine, &state->time) == GC_OK &&
          gc_read_interrupt_state(machine, &state->pi) == GC_OK);
    CHECK(gc_read_memory(machine, TAPE_ADDR, state->tape, sizeof(state->tape)) == GC_OK);
    CHECK(gc_test_ai_dma_snapshot(machine, &state->dma_current, &state->dma_remaining,
                                 &state->dma_status, &state->dma_refusals, &state->dma_due));
    state->interrupt_hash = gc_test_int_state_hash(machine);
    state->si_hash = gc_test_si_state_hash(machine);
    CHECK(state->interrupt_hash != 0 && state->si_hash != 0);
    return 0;
}

static int guest_unchanged(const gc_machine *machine, const guest_state *before) {
    guest_state after;
    CHECK(observe_guest(machine, &after) == 0);
    CHECK(memcmp(&before->regs, &after.regs, sizeof(after.regs)) == 0 &&
          before->control.lr == after.control.lr && before->count.ctr == after.count.ctr &&
          memcmp(&before->time, &after.time, sizeof(after.time)) == 0 &&
          memcmp(&before->pi, &after.pi, sizeof(after.pi)) == 0 &&
          memcmp(before->tape, after.tape, sizeof(after.tape)) == 0);
    CHECK(before->interrupt_hash == after.interrupt_hash && before->si_hash == after.si_hash &&
          before->dma_current == after.dma_current && before->dma_remaining == after.dma_remaining &&
          before->dma_status == after.dma_status && before->dma_refusals == after.dma_refusals &&
          before->dma_due == after.dma_due);
    return 0;
}

static int read_refused(const gc_machine *machine, gc_audio_cursor cursor, uint32_t size, gc_status expected) {
    gc_audio_read_info info;
    memset(&info, 0xa5, sizeof(info));
    info.struct_size = size;
    const gc_audio_read_info before = info;
    int16_t samples[] = {11, -22, 33, -44};
    const int16_t guard[] = {11, -22, 33, -44};
    CHECK(gc_read_audio(machine, cursor, &info, samples + 1, 1) == expected);
    CHECK(memcmp(&info, &before, sizeof(info)) == 0 && memcmp(samples, guard, sizeof(samples)) == 0);
    return 0;
}

static int query_refused(const gc_machine *machine, uint32_t size, gc_status expected) {
    gc_audio_info info;
    memset(&info, 0xa5, sizeof(info));
    info.struct_size = size;
    const gc_audio_info before = info;
    CHECK(gc_query_audio(machine, &info) == expected && memcmp(&info, &before, sizeof(info)) == 0);
    return 0;
}

static int retained(gc_machine *machine, const guest_state *before, uint64_t hash, uint64_t generation) {
    CHECK(guest_unchanged(machine, before) == 0 && stopped(machine, before->regs.pc) == 0);
    CHECK(hash != 0 && gc_test_audio_ring_hash(machine) == hash);
    CHECK(window(machine, generation, 0, 8, 0) == 0 && read_first_pcm(machine, generation) == 0);
    return 0;
}

static int generation_equal(uint64_t observed, uint64_t expected) {
    return observed == expected;
}

static int generation_run(uint64_t *observed) {
    program p = {0};
    uint8_t image[IMAGE_SIZE];
    gc_machine *machine = NULL;
    CHECK(create_pcm(&machine) == 0 && read_first_pcm(machine, 1) == 0);
    const uint64_t before_reset = gc_test_audio_ring_hash(machine);
    CHECK(gc_reset(machine) == GC_OK && window(machine, 2, 0, 0, 0) == 0);
    CHECK(before_reset != 0 && before_reset != gc_test_audio_ring_hash(machine));
    CHECK(read_refused(machine, (gc_audio_cursor){1, 0}, sizeof(gc_audio_read_info), GC_INVALID_ARGUMENT) == 0);
    CHECK(read_empty(machine, (gc_audio_cursor){2, 0}, 1, 0, 0) == 0);
    uint32_t tick = 0;
    CHECK(to_tick(machine, &tick, TRACER_ENABLE + FAST_BLOCK, GC_MAX_BUDGET) == 0);
    CHECK(window(machine, 2, 0, 8, 0) == 0 && read_first_pcm(machine, 2) == 0);

    CHECK(emit(&p, UINT32_C(0x48000000)) == 0); /* Replacement loops with DMA disabled. */
    const size_t size = make_image(&p, image);
    CHECK(gc_load_homebrew(machine, GC_CONTENT_DOL, image, size) == GC_OK);
    gc_audio_info info = {.struct_size = sizeof(info)};
    CHECK(gc_query_audio(machine, &info) == GC_OK && generation_equal(info.generation, 3));
    *observed = info.generation;
    CHECK(window(machine, 3, 0, 0, 0) == 0 && read_empty(machine, (gc_audio_cursor){3, 0}, 1, 0, 0) == 0);
    CHECK(read_refused(machine, (gc_audio_cursor){2, 0}, sizeof(gc_audio_read_info), GC_INVALID_ARGUMENT) == 0);
    tick = 0;
    CHECK(to_tick(machine, &tick, FAST_BLOCK, GC_MAX_BUDGET) == 0 && window(machine, 3, 0, 8, 0) == 0);
    CHECK(read_span(machine, (gc_audio_cursor){3, 0}, 8, 0,
                    (span){8, GC_AUDIO_SOURCE_DISABLED, FAST_PERIOD, FAST_PERIOD, silence}) == 0);
    gc_destroy(machine);
    return 0;
}

static int audio_generation(void) {
    uint64_t generation;
    return generation_run(&generation);
}

static int audio_atomic_refusal(void) {
    gc_machine *machine = NULL, *legacy = NULL;
    const uint8_t loop[] = {0x48, 0, 0, 0};
    const gc_audio_cursor cursor = {1, 0};
    const uint32_t query_size = sizeof(gc_audio_info), read_size = sizeof(gc_audio_read_info);
    guest_state before;
    CHECK(create_pcm(&machine) == 0 && gc_create(loop, sizeof(loop), &legacy) == GC_OK);
    CHECK(observe_guest(machine, &before) == 0);
    const uint64_t hash = gc_test_audio_ring_hash(machine);

    CHECK(query_refused(NULL, query_size, GC_INVALID_ARGUMENT) == 0 &&
          gc_query_audio(machine, NULL) == GC_INVALID_ARGUMENT);
    CHECK(query_refused(legacy, 1, GC_UNSUPPORTED_CAPABILITY) == 0);
    CHECK(query_refused(machine, query_size - 1u, GC_INVALID_ARGUMENT) == 0 &&
          query_refused(machine, query_size + 1u, GC_INVALID_ARGUMENT) == 0);
    CHECK(read_refused(NULL, cursor, read_size, GC_INVALID_ARGUMENT) == 0);
    CHECK(read_refused(legacy, cursor, 1, GC_UNSUPPORTED_CAPABILITY) == 0);
    CHECK(read_refused(machine, cursor, read_size - 1u, GC_INVALID_ARGUMENT) == 0 &&
          read_refused(machine, cursor, read_size + 1u, GC_INVALID_ARGUMENT) == 0);
    CHECK(read_refused(machine, (gc_audio_cursor){0, 0}, read_size, GC_INVALID_ARGUMENT) == 0);
    CHECK(read_refused(machine, (gc_audio_cursor){2, 0}, read_size, GC_INVALID_ARGUMENT) == 0);
    CHECK(read_refused(machine, (gc_audio_cursor){1, 9}, read_size, GC_INVALID_ARGUMENT) == 0);
    int16_t samples[] = {12345, -23456};
    CHECK(gc_read_audio(machine, cursor, NULL, samples, 1) == GC_INVALID_ARGUMENT &&
          samples[0] == 12345 && samples[1] == -23456);
    gc_audio_read_info info = {read_size, 9, 9, 9, 9, 9, 9, 9, 9, 9};
    const gc_audio_read_info poison = info;
    CHECK(gc_read_audio(machine, cursor, &info, NULL, 1) == GC_INVALID_ARGUMENT &&
          memcmp(&info, &poison, sizeof(info)) == 0);
    CHECK(retained(machine, &before, hash, 1) == 0);
    gc_destroy(legacy);
    gc_destroy(machine);
    return 0;
}

static int audio_failed_load(void) {
    gc_machine *machine = NULL;
    guest_state before;
    program p = {0};
    uint8_t image[IMAGE_SIZE];
    CHECK(emit(&p, UINT32_C(0x48000000)) == 0);
    const size_t size = make_image(&p, image);
    const uint8_t malformed[4] = {0};
    CHECK(create_pcm(&machine) == 0 && observe_guest(machine, &before) == 0);
    const uint64_t hash = gc_test_audio_ring_hash(machine);
    const size_t owned = gc_test_alloc_outstanding();
    CHECK(gc_test_alloc_fail_at(1));
    CHECK(gc_load_homebrew(machine, GC_CONTENT_DOL, malformed, sizeof(malformed)) == GC_MALFORMED_CONTENT);
    CHECK(gc_test_alloc_attempts() == 0 && gc_test_alloc_outstanding() == owned);
    CHECK(retained(machine, &before, hash, 1) == 0);
    CHECK(gc_load_homebrew(machine, GC_CONTENT_DOL, image, size) == GC_OUT_OF_MEMORY);
    CHECK(gc_test_alloc_attempts() == 1 && gc_test_alloc_outstanding() == owned);
    CHECK(retained(machine, &before, hash, 1) == 0);
    CHECK(gc_test_alloc_fail_at(0) && gc_reset(machine) == GC_OK);
    uint32_t tick = 0;
    CHECK(to_tick(machine, &tick, TRACER_ENABLE + FAST_BLOCK, GC_MAX_BUDGET) == 0);
    CHECK(window(machine, 2, 0, 8, 0) == 0 && read_first_pcm(machine, 2) == 0);
    gc_destroy(machine);
    return 0;
}

static int audio_generation_overflow(void) {
    gc_machine *machine = NULL;
    guest_state before;
    program p = {0};
    uint8_t image[IMAGE_SIZE];
    CHECK(emit(&p, UINT32_C(0x48000000)) == 0);
    const size_t size = make_image(&p, image);
    CHECK(create_pcm(&machine) == 0 && gc_test_audio_set_generation(machine, UINT64_MAX));
    CHECK(observe_guest(machine, &before) == 0 && read_first_pcm(machine, UINT64_MAX) == 0);
    const uint64_t hash = gc_test_audio_ring_hash(machine);
    const size_t owned = gc_test_alloc_outstanding();
    CHECK(gc_test_alloc_fail_at(1));
    CHECK(gc_reset(machine) == GC_INVALID_ARGUMENT && gc_test_alloc_attempts() == 0);
    CHECK(retained(machine, &before, hash, UINT64_MAX) == 0);
    CHECK(gc_load_homebrew(machine, GC_CONTENT_DOL, image, size) == GC_INVALID_ARGUMENT);
    CHECK(gc_test_alloc_attempts() == 0 && gc_test_alloc_outstanding() == owned);
    CHECK(retained(machine, &before, hash, UINT64_MAX) == 0);
    CHECK(gc_test_alloc_fail_at(0));
    gc_destroy(machine);
    return 0;
}

static int audio_allocations(void) {
    program p = {0};
    uint8_t image[IMAGE_SIZE];
    gc_machine *machine = NULL;
    CHECK(one_pcm_program(&p) == 0);
    const size_t size = make_image(&p, image);
    CHECK(gc_test_alloc_outstanding() == 0 && gc_test_alloc_fail_at(0));
    CHECK(create_profile(GC_PROFILE_HOMEBREW_INT, image, size, &machine) == GC_OK);
    CHECK(gc_test_alloc_attempts() == 4 && gc_test_alloc_outstanding() == 4);
    CHECK(query_refused(machine, sizeof(gc_audio_info), GC_UNSUPPORTED_CAPABILITY) == 0);
    gc_destroy(machine);
    machine = NULL;

    CHECK(gc_test_alloc_outstanding() == 0 && gc_test_alloc_fail_at(0));
    CHECK(create_profile(GC_PROFILE_HOMEBREW_AUDIO, image, size, &machine) == GC_OK);
    CHECK(gc_test_alloc_attempts() == 5 && gc_test_alloc_outstanding() == 5);
    CHECK(gc_test_alloc_fail_at(1) && window(machine, 1, 0, 0, 0) == 0);
    uint32_t tick = 0;
    CHECK(to_tick(machine, &tick, TRACER_ENABLE + FAST_BLOCK, GC_MAX_BUDGET) == 0);
    CHECK(window(machine, 1, 0, 8, 0) == 0 && read_first_pcm(machine, 1) == 0);
    CHECK(gc_test_alloc_attempts() == 0 && gc_test_alloc_outstanding() == 5);
    gc_destroy(machine);
    CHECK(gc_test_alloc_outstanding() == 0 && gc_test_alloc_fail_at(0));
    return 0;
}

static int audio_isolation(void) {
    gc_machine *a = NULL, *b = NULL;
    guest_state before;
    CHECK(create_pcm(&a) == 0 && create_pcm(&b) == 0);
    CHECK(observe_guest(b, &before) == 0 && read_first_pcm(a, 1) == 0 && read_first_pcm(b, 1) == 0);
    const uint64_t peer_hash = gc_test_audio_ring_hash(b);
    CHECK(peer_hash != 0 && gc_test_audio_ring_hash(a) == peer_hash);
    CHECK(gc_reset(a) == GC_OK && window(a, 2, 0, 0, 0) == 0);
    CHECK(retained(b, &before, peer_hash, 1) == 0);
    uint32_t tick = 0;
    CHECK(to_tick(a, &tick, TRACER_ENABLE + FAST_BLOCK, GC_MAX_BUDGET) == 0);
    CHECK(window(a, 2, 0, 8, 0) == 0 && read_first_pcm(a, 2) == 0);
    CHECK(gc_test_audio_ring_hash(a) != peer_hash && retained(b, &before, peer_hash, 1) == 0);
    gc_destroy(a);
    CHECK(retained(b, &before, peer_hash, 1) == 0);
    gc_destroy(b);
    return 0;
}

static int audio_hash_exclusion(void) {
    gc_machine *a = NULL, *b = NULL;
    guest_state guest;
    CHECK(create_pcm(&a) == 0 && create_pcm(&b) == 0 && observe_guest(b, &guest) == 0);
    CHECK(guest_unchanged(a, &guest) == 0);
    const uint64_t hash = gc_test_audio_ring_hash(b);
    CHECK(hash != 0 && gc_test_audio_ring_hash(a) == hash);
    /* Advance only a's host reader, then make its retained payload differ without guest work. */
    CHECK(read_span(a, (gc_audio_cursor){1, 0}, 3, 0,
                    (span){3, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, TRACER_ENABLE + FAST_PERIOD, tracer_samples}) == 0);
    CHECK(gc_test_audio_ring_hash(a) == hash && gc_test_audio_flip_oldest_sample(a));
    int16_t changed[2] = {32001, -16259};
    CHECK(read_span(a, (gc_audio_cursor){1, 0}, 1, 0,
                    (span){1, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, TRACER_ENABLE + FAST_PERIOD, changed}) == 0);
    CHECK(read_span(a, (gc_audio_cursor){1, 3}, 2, 0,
                    (span){2, GC_AUDIO_SOURCE_PCM, FAST_PERIOD, PARTIAL_TICK, tracer_samples + 6}) == 0);
    CHECK(gc_test_audio_ring_hash(a) != hash && guest_unchanged(a, &guest) == 0);
    CHECK(retained(b, &guest, hash, 1) == 0);
    gc_destroy(a);
    gc_destroy(b);
    return 0;
}

static int wrong_result(void) {
    active = "audio_channels";
    int16_t observed[2];
    if (channels_run(observed)) return 1;
    const int16_t wrong[] = {32766, -32768};
    if (samples_equal(observed, wrong, 1)) return 1;
    fprintf(stderr, "EXPECTED_AUDIO_API_WRONG_RESULT case=audio_channels observed=0x%04x expected=0x%04x\n",
            (unsigned)(uint16_t)observed[0], (unsigned)(uint16_t)wrong[0]);
    return 42;
}

static int wrong_generation(void) {
    active = "audio_generation";
    uint64_t observed;
    if (generation_run(&observed)) return 1;
    const uint64_t wrong = 4;
    if (generation_equal(observed, wrong)) return 1;
    fprintf(stderr, "EXPECTED_AUDIO_API_WRONG_GENERATION case=audio_generation observed=%" PRIu64
            " expected=%" PRIu64 "\n", observed, wrong);
    return 42;
}

static const struct {
    const char *name;
    int (*run)(void);
} cases[] = {
    {"audio_cursor", audio_cursor}, {"audio_overrun", audio_overrun},
    {"audio_homogeneous", audio_homogeneous}, {"audio_sample_ticks", audio_sample_ticks},
    {"audio_channels", audio_channels}, {"audio_generation", audio_generation},
    {"audio_atomic_refusal", audio_atomic_refusal}, {"audio_failed_load", audio_failed_load},
    {"audio_generation_overflow", audio_generation_overflow}, {"audio_allocations", audio_allocations},
    {"audio_isolation", audio_isolation}, {"audio_hash_exclusion", audio_hash_exclusion}
};

int main(int argc, char **argv) {
    if (argc == 2) {
        if (!strcmp(argv[1], "--wrong-result")) return wrong_result();
        if (!strcmp(argv[1], "--wrong-generation")) return wrong_generation();
        for (size_t i = 0; i < COUNT(cases); ++i) {
            if (strcmp(argv[1], cases[i].name)) continue;
            active = cases[i].name;
            return cases[i].run();
        }
        return 2;
    }
    if (argc != 1) return 2;

#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[", ndebug);
    for (size_t i = 0; i < COUNT(cases); ++i) {
        active = cases[i].name;
        const unsigned before = checks;
        const int result = cases[i].run();
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}",
               i ? "," : "", active, checks - before, result ? "failed" : "passed");
        if (result) {
            puts("]}");
            return 1;
        }
    }
    puts("]}");
    return 0;
}
