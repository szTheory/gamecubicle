/* Vector Relay field checks against the allocation-test variant. */
#include "gamecubicle/gamecubicle.h"
#include "test_si.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(ok) do { if (!(ok)) { \
    fprintf(stderr, "relay field %u: %s failed at line %d\n", field, #ok, __LINE__); \
    exit(1); \
} } while (0)

static unsigned field;
static unsigned partition;
static const unsigned work = 2702700;
static const unsigned poll = 77220;

static void advance(gc_machine *machine, unsigned count) {
    while (count) {
        unsigned slice = count > partition ? partition : count;
        gc_progress progress;
        CHECK(gc_advance(machine, slice, &progress) == GC_OK);
        CHECK(progress.retired == slice && progress.stop == GC_BUDGET_EXHAUSTED);
        count -= slice;
    }
}

static void pad(gc_machine *machine, int buttons) {
    gc_pad_port input = {.struct_size = sizeof input};
    if (buttons >= 0) {
        input.device = GC_PAD_STANDARD;
        input.buttons = (unsigned)buttons;
    }
    CHECK(gc_set_pad_port(machine, 0, &input) == GC_OK);
}

static void frame(gc_machine *machine, unsigned char *pixels) {
    gc_video_info info = {.struct_size = sizeof info};
    CHECK(gc_query_video(machine, &info) == GC_OK);
    CHECK(info.field_serial == field+1 && info.latch_tick == (field+1)*UINT64_C(8108100));
    CHECK(info.parity == field%2);
    CHECK(info.flags == 0 && info.format == GC_VIDEO_YUYV422 && info.width == 32 &&
          info.height == 12 && info.stride_bytes == 64 && info.required_bytes == 768);
    CHECK(gc_read_video(machine, &info, pixels, 768) == GC_OK);
}

static void events(gc_machine *machine, unsigned missing, unsigned delivered) {
    uint32_t counts[5];
    CHECK(gc_test_si_events(machine, counts));
    CHECK(counts[0] == missing && counts[3] == delivered);
    CHECK(!counts[1] && !counts[2] && !counts[4]);
}

static void probe(gc_machine *machine) {
    const int inputs[] = {2, -1, 2, 8, -1, -1, 1, 0};
    unsigned missing = 0, delivered = 0;
    for (field = 0; field < sizeof inputs / sizeof inputs[0]; ++field) {
        int buttons = inputs[field];
        if (field) pad(machine, buttons);
        advance(machine, poll-1);
        events(machine, missing, delivered);
        advance(machine, 1);
        if (field) {
            if (buttons < 0) ++missing;
            else ++delivered;
        }
        events(machine, missing, delivered);
        pad(machine, 15);
        advance(machine, work-poll-1);
        events(machine, missing, delivered);
        unsigned char pixels[768];
        if (field) {
            --field;
            frame(machine, pixels);
            ++field;
        }
        advance(machine, 1);
        frame(machine, pixels);
        unsigned marker = field && buttons >= 0 ? (unsigned)buttons+1 : 0;
        for (unsigned i = 0; i < 768; ++i)
            CHECK(pixels[i] == (i%2 ? 128 : i == marker*2 ? 235 : 16));
        unsigned char mailbox[4];
        CHECK(gc_read_memory(machine, 0x80011300, mailbox, sizeof mailbox) == GC_OK);
        CHECK(!mailbox[0] && !mailbox[1] && !mailbox[2] && mailbox[3] == marker);
    }
}

static gc_machine *load(const char *path, unsigned offset) {
    unsigned char bytes[32768];
    FILE *file = fopen(path, "rb");
    CHECK(file);
    size_t size = fread(bytes, 1, sizeof bytes, file);
    CHECK(size && feof(file) && !ferror(file) && !fclose(file));
    if (offset) {
        CHECK(size >= 4 && offset <= size-4 && !memcmp(bytes+offset, "\x10\x54\xb0\x0e", 4));
        memcpy(bytes+offset, "\x60\x00\x00\x00", 4);
    }
    gc_create_options options = {.struct_size = sizeof options, .profile = GC_PROFILE_HOMEBREW_PAIRED,
                                 .format = GC_CONTENT_DOL};
    gc_machine *machine = NULL;
    CHECK(gc_create_homebrew_ex(&options, bytes, size, &machine) == GC_OK);
    return machine;
}

static void replay(gc_machine *machine, const char *path) {
    FILE *file = fopen(path, "r");
    CHECK(file);
    char line[1700], name[16], hex[1537];
    unsigned count = 0;
    while (fgets(line, sizeof line, file)) {
        unsigned x, y, elapsed, score, result, hazard;
        unsigned long long start, sample, latch;
        int buttons;
        CHECK(++count <= 320);
        CHECK(sscanf(line, "%15s %u %d %llu %llu %llu %u %u %u %u %u %u %1536s",
                     name, &field, &buttons, &start, &sample, &latch, &x, &y,
                     &elapsed, &score, &result, &hazard, hex) == 13);
        CHECK(field < 121 && strlen(hex) == 1536);
        if (!field) CHECK(gc_reset(machine) == GC_OK);
        pad(machine, buttons);
        advance(machine, work);
        unsigned char pixels[768];
        frame(machine, pixels);
        for (unsigned i = 0; i < 768; ++i) {
            unsigned expected;
            CHECK(sscanf(hex + 2*i, "%2x", &expected) == 1);
            CHECK(pixels[i] == expected);
        }
        unsigned char state[28];
        CHECK(gc_read_memory(machine, 0x80011300, state, sizeof state) == GC_OK);
        CHECK(!state[0] && !state[2] && state[1] == x && state[3] == y);
        CHECK(state[11] == elapsed && state[15] == score && state[19] == result && state[27] == hazard);
    }
    CHECK(!ferror(file) && !fclose(file) && count == 309);
}

static void suppressed_update(const char *path, unsigned offset) {
    gc_machine *machine = load(path, offset);
    CHECK(gc_reset(machine) == GC_OK);
    field = 0;
    advance(machine, work);
    pad(machine, GC_PAD_RIGHT);
    field = 1;
    advance(machine, work);
    unsigned char position[4];
    CHECK(gc_read_memory(machine, 0x80011300, position, sizeof position) == GC_OK);
    CHECK(position[1] == 8 && position[3] == 8);
    gc_destroy(machine);
}


int main(int argc, char **argv) {
    if (argc == 3) {
        partition = GC_MAX_BUDGET;
        gc_machine *machine = load(argv[1], 0);
        replay(machine, argv[2]);
        gc_destroy(machine);
        suppressed_update(argv[1], 668);
        puts("{\"ndebug\":true,\"cases\":[{\"name\":\"relay_game\",\"checks\":309,\"status\":\"passed\"},"
             "{\"name\":\"suppressed_update\",\"checks\":1,\"status\":\"passed\"}]}");
        return 0;
    }
    CHECK(argc == 2);
    gc_machine *machine = load(argv[1], 0);
    pad(machine, 2);
    partition = GC_MAX_BUDGET;
    probe(machine);
    CHECK(gc_reset(machine) == GC_OK);
    partition = 997;
    probe(machine);
    gc_destroy(machine);
    puts("{\"ndebug\":true,\"cases\":[{\"name\":\"relay_timing\",\"checks\":8,\"status\":\"passed\"},"
         "{\"name\":\"relay_reset\",\"checks\":8,\"status\":\"passed\"}]}");
    return 0;
}
