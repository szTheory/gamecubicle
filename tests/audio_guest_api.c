/* The admitted original ELF runs through the public API. Tagged constants
 * come from the independent guest schedule and frozen audio model. */
#include "gamecubicle/gamecubicle.h"
#include "ai_fixture.h"

#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#define FRAME_TICKS 0x2784u /* ref:rate.bits_2.0 */
#define BLOCK_TICKS 0x13c20u /* ref:rate.bits_2.2 */
#define RATE 486000000u /* ref:guest.output.rate_numerator */
#define PRODUCT_BYTES 1240u /* ref:guest.ancestry.product.bytes */
#define ENTRY 0x80003100u /* ref:guest.layout.entry */
#define VECTOR 0x80000500u /* ref:guest.layout.vector */
#define ISR 0x80003200u /* ref:guest.layout.isr */
#define SETUP 0x80003800u /* ref:guest.layout.setup */
#define FILL 0x80004000u /* ref:guest.layout.fill */
#define MAILBOX 0x80000a00u /* ref:guest.layout.mailbox */
#define TAPE_ADDRESS 0x80010000u /* ref:guest.layout.tape_address */
#define WAIT_PC 0x80003120u /* ref:guest.layout.wait_pc */
#define END_TICK 41595060u /* ref:guest.schedule.finish_tick */
#define END_RETIRED 13865020u /* ref:guest.schedule.finish_retired */
#define TICKS_PER_RETIRED 3u /* ref:guest.schedule.ticks_per_retired */
#define TIMEBASE_DIVISOR 12u /* ref:guest.schedule.timebase_divisor */
#define FIRST_TICK 169965u /* ref:guest.output.first_frame_tick */
#define FIRST_IDLE_TICK 10116u /* ref:guest.output.first_disabled_tick */
#define LAST_TICK 41594985u /* ref:guest.output.last_frame_tick */
#define FRAMES 4096u /* ref:guest.output.frames */
#define IDLE_FRAMES 8u /* ref:guest.output.disabled_prefix_frames */
#define BUFFERS 64u /* ref:guest.mailbox.aid_count */
#define AI_DUE 20877393u /* ref:guest.schedule.ai_due_tick */
#define AI_RETURN 20877435u /* ref:guest.schedule.ai_return_tick */
#define AID_FIRST_DUE 807273u /* ref:guest.schedule.aid_due_ticks.0 */
#define AI_SERVICES 1u /* ref:guest.mailbox.ai_count */
#define EXTERNAL_ENTRIES 65u /* ref:guest.mailbox.external_entries */
#define HANDOFFS 62u /* ref:guest.mailbox.handoffs */
#define COMPLETE 1u /* ref:guest.mailbox.completion */

#define CAPACITY 16384u
#define PULL_CAP 257u
#define FRAMES_PER_BUFFER (FRAMES / BUFFERS)
#define TOTAL_FRAMES (IDLE_FRAMES + FRAMES)
#define MAILBOX_BYTES (0x20u + 4u * BUFFERS)
#define COUNT(a) (sizeof(a) / sizeof((a)[0]))
#define CHECK(expr) do {                                                      \
    ++checks;                                                                 \
    if (!(expr)) {                                                            \
        fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #expr);  \
        return 1;                                                             \
    }                                                                         \
} while (0)

struct capture {
    int16_t samples[2u * TOTAL_FRAMES];
    uint8_t mailbox[MAILBOX_BYTES];
    uint8_t tape[4u * FRAMES];
    gc_audio_read_info ranges[TOTAL_FRAMES];
    gc_audio_info summary;
    gc_guest_time time;
    gc_interrupt_state irq;
    gc_registers registers;
    size_t frame_count, range_count;
    unsigned calls;
};

struct handoff {
    uint32_t complete, ai, aid, programmed, frames;
    uint64_t serial, external_entries;
};

static struct capture baseline, split;
static struct handoff handoff[BUFFERS];
static gc_interrupt_state compare_irq;
static const char *active;
static unsigned checks;

static uint32_t be32(const uint8_t *bytes) {
    return (uint32_t)bytes[0] << 24 | (uint32_t)bytes[1] << 16 |
           (uint32_t)bytes[2] << 8 | bytes[3];
}

static uint32_t aid_due(unsigned n) {
    return AID_FIRST_DUE + n * (FRAMES_PER_BUFFER / 8u) * BLOCK_TICKS;
}

static uint32_t aid_tbl(unsigned n) {
    uint32_t entry = aid_due(n);
    if (entry > AI_DUE && entry < AI_RETURN) entry = AI_RETURN;
    return (entry + TICKS_PER_RETIRED) / TIMEBASE_DIVISOR;
}

/* Use the frozen asymmetric tape arithmetic without reading guest output. */
static uint16_t expected_sample(size_t frame, unsigned lane) {
    unsigned low = (unsigned)frame & 255u;
    if (lane == 0) return (uint16_t)(low * 256u + frame / 256u);
    return (uint16_t)((((frame / 64u) % 2u) * 128u + 64u) * 256u + low);
}

static int16_t signed_sample(uint16_t word) {
    return (int16_t)((int32_t)word - (word > INT16_MAX ? INT32_C(65536) : 0));
}

static int check_layout(const gc_machine *machine) {
    static const uint32_t addresses[] = {VECTOR, ENTRY, ISR, SETUP, FILL};
    static const uint32_t sizes[] = {4, 80, 144, 120, 88};
    uint8_t loaded[MAILBOX_BYTES], zero[MAILBOX_BYTES] = {0};
    gc_profile_info profile;
    gc_registers regs;
    gc_audio_info info = {.struct_size = sizeof(info)};
    uint32_t capabilities = 0;
    CHECK(sizeof(ai_fixture) == PRODUCT_BYTES);
    CHECK(!memcmp(ai_fixture, "\x7f""ELF\x01\x02\x01", 7));
    CHECK(ai_fixture[18] == 0 && ai_fixture[19] == 20 && be32(ai_fixture + 24) == ENTRY);
    CHECK(be32(ai_fixture + 28) == 52 && be32(ai_fixture + 42) == 0x00200005u);
    for (size_t i = 0; i < COUNT(addresses); ++i) {
        const uint8_t *ph = ai_fixture + 52 + 32 * i;
        uint32_t offset = be32(ph + 4);
        CHECK(be32(ph) == 1 && be32(ph + 8) == addresses[i] &&
              be32(ph + 16) == sizes[i] && be32(ph + 20) == sizes[i] && be32(ph + 24) == 5);
        CHECK(offset <= PRODUCT_BYTES && sizes[i] <= PRODUCT_BYTES - offset);
        CHECK(gc_read_memory(machine, addresses[i], loaded, sizes[i]) == GC_OK);
        CHECK(!memcmp(loaded, ai_fixture + offset, sizes[i]));
    }
    CHECK(gc_query_profile(machine, &profile) == GC_OK && profile.id == GC_PROFILE_HOMEBREW_AUDIO &&
          !strcmp(profile.name, GC_HOMEBREW_AUDIO_PROFILE));
    CHECK(gc_query_capabilities(machine, &capabilities) == GC_OK && capabilities == 15991u);
    CHECK(gc_read_registers(machine, &regs) == GC_OK && regs.pc == ENTRY);
    CHECK(gc_query_audio(machine, &info) == GC_OK && info.generation == 1 &&
          info.capacity_frames == CAPACITY && info.oldest_serial == 0 &&
          info.end_serial == 0 && info.refused_blocks == 0);
    CHECK(gc_read_memory(machine, MAILBOX, loaded, sizeof(loaded)) == GC_OK &&
          !memcmp(loaded, zero, sizeof(loaded)));
    return 0;
}

static int drain(const gc_machine *machine, struct capture *out, size_t cap) {
    gc_audio_info info = {.struct_size = sizeof(info)};
    CHECK(gc_query_audio(machine, &info) == GC_OK);
    CHECK(info.generation == 1 && !info.oldest_serial && info.end_serial >= out->frame_count &&
          info.end_serial <= TOTAL_FRAMES);
    while (out->frame_count < info.end_serial) {
        size_t remaining = TOTAL_FRAMES - out->frame_count;
        size_t request = cap < remaining ? cap : remaining;
        gc_audio_cursor cursor = {info.generation, out->frame_count};
        CHECK(out->range_count < COUNT(out->ranges));
        gc_audio_read_info *range = &out->ranges[out->range_count++];
        range->struct_size = sizeof(*range);
        CHECK(gc_read_audio(machine, cursor, range, out->samples + out->frame_count * 2u, request) == GC_OK);
        CHECK(range->frames_read && range->frames_read <= request &&
              range->frames_read <= info.end_serial - out->frame_count);
        out->frame_count += range->frames_read;
    }
    return 0;
}

static int observe_handoff(const gc_machine *machine, struct handoff *out) {
    uint8_t box[20];
    gc_audio_info summary = {.struct_size = sizeof(summary)};
    gc_interrupt_state irq = {.struct_size = sizeof(irq)};
    CHECK(gc_read_memory(machine, MAILBOX, box, sizeof(box)) == GC_OK);
    CHECK(gc_query_audio(machine, &summary) == GC_OK);
    CHECK(gc_read_interrupt_state(machine, &irq) == GC_OK);
    *out = (struct handoff){be32(box), be32(box + 4), be32(box + 8), be32(box + 12), be32(box + 16),
                           summary.end_serial, irq.taken_external};
    return 0;
}

static uint32_t handoff_end(unsigned n) {
    /* 96 ticks allows the AID handler to return, including the delayed
     * 32nd service. At the last checkpoint stop on the exact final rfi. */
    return n == BUFFERS - 1u ? END_TICK : aid_due(n) + 96u;
}

static int drive(gc_machine *machine, struct capture *out, int mixed) {
    static const unsigned budgets[] = {17, 4096, 1021, 2039};
    uint32_t retired = 0;
    unsigned next_handoff = 0;
    int saw_compare = 0;
    while (retired < END_RETIRED) {
        uint32_t limit = END_TICK;
        if (mixed) {
            if (next_handoff < BUFFERS) limit = handoff_end(next_handoff);
            if (!saw_compare && AI_DUE + TICKS_PER_RETIRED < limit)
                limit = AI_DUE + TICKS_PER_RETIRED;
        }
        uint32_t left = limit / TICKS_PER_RETIRED - retired;
        uint32_t budget = mixed ? budgets[out->calls % COUNT(budgets)] : GC_MAX_BUDGET;
        if (budget > left) budget = left;
        CHECK(budget > 0 && budget <= GC_MAX_BUDGET);
        gc_progress progress;
        CHECK(gc_advance(machine, budget, &progress) == GC_OK);
        CHECK(progress.stop == GC_BUDGET_EXHAUSTED && progress.retired == budget);
        retired += progress.retired;
        ++out->calls;
        if (mixed) {
            if (retired * TICKS_PER_RETIRED == AI_DUE + TICKS_PER_RETIRED) {
                compare_irq.struct_size = sizeof(compare_irq);
                CHECK(gc_read_interrupt_state(machine, &compare_irq) == GC_OK);
                saw_compare = 1;
            }
            if (next_handoff < BUFFERS && retired * TICKS_PER_RETIRED == handoff_end(next_handoff)) {
                if (observe_handoff(machine, &handoff[next_handoff])) return 1;
                ++next_handoff;
            }
            if (drain(machine, out, 19u)) return 1;
        }
    }
    CHECK(!mixed || (saw_compare && next_handoff == BUFFERS));
    if (drain(machine, out, PULL_CAP)) return 1;
    out->time.struct_size = sizeof(out->time);
    out->irq.struct_size = sizeof(out->irq);
    out->summary.struct_size = sizeof(out->summary);
    CHECK(gc_read_guest_time(machine, &out->time) == GC_OK);
    CHECK(gc_read_interrupt_state(machine, &out->irq) == GC_OK);
    CHECK(gc_read_registers(machine, &out->registers) == GC_OK);
    CHECK(gc_query_audio(machine, &out->summary) == GC_OK);
    CHECK(gc_read_memory(machine, MAILBOX, out->mailbox, sizeof(out->mailbox)) == GC_OK);
    CHECK(gc_read_memory(machine, TAPE_ADDRESS, out->tape, sizeof(out->tape)) == GC_OK);
    return 0;
}

static int run_guest(struct capture *out, int mixed) {
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_ELF};
    gc_machine *machine = NULL;
    CHECK(gc_create_homebrew_ex(&options, ai_fixture, sizeof(ai_fixture), &machine) == GC_OK);
    int result = check_layout(machine);
    if (!result) result = drive(machine, out, mixed);
    gc_destroy(machine);
    return result;
}

static int audio_guest_layout(void) {
    return run_guest(&baseline, 0);
}

static uint16_t swap_bytes(uint16_t word) {
    return (uint16_t)((word << 8) | (word >> 8));
}

static int audio_guest_channels(void) {
    CHECK(baseline.frame_count == TOTAL_FRAMES);
    /* Each lane has independently distinguishable tags. Accept either byte
     * orientation here so a byte-order fault is attributed by the PCM case. */
    for (size_t n = 0; n < FRAMES; ++n) {
        for (unsigned lane = 0; lane < 2; ++lane) {
            uint16_t word = expected_sample(n, lane);
            int16_t actual = baseline.samples[2u * (n + IDLE_FRAMES) + lane];
            CHECK(actual == signed_sample(word) || actual == signed_sample(swap_bytes(word)));
        }
    }
    return 0;
}

static int check_pcm(const struct capture *out) {
    CHECK(out->frame_count == TOTAL_FRAMES);
    for (size_t i = 0; i < 2u * IDLE_FRAMES; ++i) CHECK(out->samples[i] == 0);
    for (size_t n = 0; n < FRAMES; ++n) {
        for (unsigned lane = 0; lane < 2; ++lane) {
            uint16_t word = expected_sample(n, lane);
            uint16_t actual = (uint16_t)out->samples[2u * (n + IDLE_FRAMES) + lane];
            CHECK((actual >> 8) == (word >> 8));
            CHECK((actual & 255u) == (word & 255u));
            CHECK(out->tape[4u * n + 2u * lane] == (word >> 8));
            CHECK(out->tape[4u * n + 2u * lane + 1u] == (word & 255u));
        }
    }
    return 0;
}

static int audio_guest_pcm(void) {
    return check_pcm(&baseline);
}

static int check_ranges(const struct capture *out, unsigned cap) {
    CHECK(out->summary.generation == 1 && out->summary.capacity_frames == CAPACITY &&
          out->summary.oldest_serial == 0 && out->summary.end_serial == TOTAL_FRAMES &&
          out->summary.refused_blocks == 0);
    CHECK(out->time.ticks == END_TICK && out->time.timebase == END_TICK / TIMEBASE_DIVISOR &&
          out->time.ticks_per_second == RATE && out->time.ticks_per_retired == TICKS_PER_RETIRED);
    uint64_t serial = 0;
    unsigned partial_reads = 0;
    for (size_t i = 0; i < out->range_count; ++i) {
        const gc_audio_read_info *range = &out->ranges[i];
        int idle = serial < IDLE_FRAMES;
        uint64_t tick = idle ? FIRST_IDLE_TICK + serial * FRAME_TICKS :
                       FIRST_TICK + (serial - IDLE_FRAMES) * FRAME_TICKS;
        CHECK(range->first_frame_serial == serial && range->first_frame_tick == tick &&
              range->next_serial == serial + range->frames_read && !range->lost_frames);
        CHECK(range->frames_read > 0 && range->frames_read <= cap &&
              range->next_serial <= (idle ? IDLE_FRAMES : TOTAL_FRAMES));
        CHECK(range->rate_numerator == RATE && range->ticks_per_frame == FRAME_TICKS &&
              range->source_kind == (idle ? GC_AUDIO_SOURCE_DISABLED : GC_AUDIO_SOURCE_PCM) && !range->reserved);
        if (!idle && range->next_serial < TOTAL_FRAMES) ++partial_reads;
        serial = range->next_serial;
    }
    CHECK(serial == TOTAL_FRAMES && partial_reads > 0);
    CHECK(FIRST_TICK + (FRAMES - 1u) * FRAME_TICKS == LAST_TICK);
    return 0;
}

static int audio_guest_metadata(void) {
    return check_ranges(&baseline, PULL_CAP);
}

static int check_interrupts(const struct capture *out) {
    CHECK(out->irq.taken_external == EXTERNAL_ENTRIES && !out->irq.taken_decrementer &&
          !out->irq.pi_intmr && !(out->irq.pi_intsr & 0x60u));
    CHECK(be32(out->mailbox + 4) == AI_SERVICES && be32(out->mailbox + 8) == BUFFERS);
    for (unsigned i = 0; i < BUFFERS; ++i)
        CHECK(be32(out->mailbox + 0x20u + 4u * i) == aid_tbl(i));
    return 0;
}

static int audio_guest_interrupts(void) {
    if (check_interrupts(&baseline) || run_guest(&split, 1) || check_interrupts(&split)) return 1;
    CHECK(compare_irq.taken_external == 32 && (compare_irq.pi_intsr & 0x60u) == 0x20u &&
          (compare_irq.pi_intmr & 0x60u) == 0x60u);
    return 0;
}

static int audio_guest_buffer_handoff(void) {
    CHECK(baseline.registers.pc == WAIT_PC);
    CHECK(be32(baseline.mailbox) == COMPLETE && be32(baseline.mailbox + 12) == HANDOFFS &&
          be32(baseline.mailbox + 16) == FRAMES);
    for (unsigned i = 0; i < BUFFERS; ++i) {
        const struct handoff *observation = &handoff[i];
        unsigned consumed = i + 1;
        unsigned serviced_compare = aid_due(i) > AI_DUE ? AI_SERVICES : 0;
        CHECK(observation->aid == consumed && observation->ai == serviced_compare &&
              observation->external_entries == consumed + serviced_compare);
        CHECK(observation->programmed == (consumed <= HANDOFFS ? consumed : HANDOFFS));
        CHECK(observation->serial == IDLE_FRAMES + consumed * FRAMES_PER_BUFFER);
        CHECK(observation->complete == (consumed == BUFFERS ? COMPLETE : 0));
        CHECK(observation->frames == (consumed == BUFFERS ? FRAMES : 0));
    }
    return 0;
}

static int audio_guest_split_invariance(void) {
    if (check_ranges(&split, 19u)) return 1;
    CHECK(split.calls != baseline.calls && split.range_count > baseline.range_count);
    CHECK(split.registers.pc == WAIT_PC && split.registers.cr == baseline.registers.cr &&
          !memcmp(split.registers.gpr, baseline.registers.gpr, sizeof(split.registers.gpr)));
    CHECK(!memcmp(split.samples, baseline.samples, sizeof(split.samples)));
    CHECK(!memcmp(split.tape, baseline.tape, sizeof(split.tape)));
    CHECK(!memcmp(split.mailbox, baseline.mailbox, sizeof(split.mailbox)));
    return 0;
}

static int control(const char *flag) {
    const char *kind, *name;
    uint64_t observed, expected;
    if (!strcmp(flag, "--wrong-byte")) {
        kind = "BYTE";
        name = "audio_guest_pcm";
    } else if (!strcmp(flag, "--wrong-channel")) {
        kind = "CHANNEL";
        name = "audio_guest_channels";
    } else if (!strcmp(flag, "--wrong-tick")) {
        kind = "TICK";
        name = "audio_guest_metadata";
    } else {
        return 2;
    }
    active = name;
    if (run_guest(&baseline, 0) || check_pcm(&baseline) || check_ranges(&baseline, PULL_CAP) ||
        check_interrupts(&baseline)) return 1;
    CHECK(be32(baseline.mailbox) == COMPLETE);
    uint16_t left = (uint16_t)baseline.samples[2u * IDLE_FRAMES];
    if (!strcmp(kind, "BYTE")) {
        observed = left >> 8;
        expected = (expected_sample(0, 0) >> 8) ^ 1u;
    } else if (!strcmp(kind, "CHANNEL")) {
        observed = left;
        expected = expected_sample(0, 1);
    } else {
        CHECK(baseline.range_count >= 2);
        observed = baseline.ranges[1].first_frame_tick;
        expected = FIRST_TICK + 7u * FRAME_TICKS;
    }
    CHECK(observed != expected);
    fprintf(stderr, "EXPECTED_AUDIO_GUEST_API_WRONG_%s case=%s observed=%" PRIu64 " expected=%" PRIu64 "\n",
            kind, name, observed, expected);
    return 42;
}

int main(int argc, char **argv) {
    static const struct {
        const char *name;
        int (*run)(void);
    } cases[] = {
        {"audio_guest_layout", audio_guest_layout},
        {"audio_guest_channels", audio_guest_channels},
        {"audio_guest_pcm", audio_guest_pcm},
        {"audio_guest_metadata", audio_guest_metadata},
        {"audio_guest_interrupts", audio_guest_interrupts},
        {"audio_guest_buffer_handoff", audio_guest_buffer_handoff},
        {"audio_guest_split_invariance", audio_guest_split_invariance}
    };
    if (argc == 2) return control(argv[1]);
    if (argc != 1) return 2;
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[", ndebug);
    for (size_t i = 0; i < COUNT(cases); ++i) {
        active = cases[i].name;
        unsigned before = checks;
        int failed = cases[i].run();
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}",
               i ? "," : "", active, checks - before, failed ? "failed" : "passed");
        if (failed) {
            puts("]}");
            return 1;
        }
    }
    puts("]}");
    return 0;
}
