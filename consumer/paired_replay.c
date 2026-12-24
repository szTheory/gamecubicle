/* Public-API Phase 57 replay. Usage: paired_replay fixture.dol replay.tsv */
#include "gamecubicle/gamecubicle.h"

#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    MAX_RECORDS = 16,
    FRAME_BYTES = 768,
    FRAME_HEX_BYTES = FRAME_BYTES * 2,
    PAIRED_DESTINATION = 2,
    MAX_ADVANCE_CALLS = 2048
};

static const uint32_t POSITION_ADDRESS = UINT32_C(0x80011300);
static const uint64_t MAX_RETIRED = UINT64_C(4000000);
static const uint32_t PSE_BIT = UINT32_C(0x20000000);
static const uint32_t GQR0_S8_UNSCALED = UINT32_C(0x00060006);

struct checkpoint {
    uint64_t tick;
    uint32_t buttons;
    uint32_t x;
    uint32_t y;
    uint8_t frame[FRAME_BYTES];
};

enum mismatch {
    MATCH = 0,
    MISMATCH_POSITION,
    MISMATCH_LANES,
    MISMATCH_FRAME,
    MISMATCH_METADATA,
    MISMATCH_API
};

struct replay_result {
    enum mismatch mismatch;
    size_t row;
    uint32_t checks;
    uint64_t retired;
    uint32_t advance_calls;
};

static void fail(const char *message) {
    fprintf(stderr, "paired_replay: %s\n", message);
    exit(1);
}

static unsigned decode_hex(const char *text, uint8_t *out, unsigned capacity) {
    size_t length = strlen(text);
    if (length != (size_t)capacity * 2u) return 0;
    for (unsigned i = 0; i < capacity; ++i) {
        unsigned value;
        if (sscanf(text + i * 2u, "%2x", &value) != 1) return 0;
        out[i] = (uint8_t)value;
    }
    return capacity;
}

static size_t read_checkpoints(const char *path, struct checkpoint out[MAX_RECORDS]) {
    FILE *file = fopen(path, "r");
    if (file == NULL) fail("cannot open replay input");

    size_t count = 0;
    char line[FRAME_HEX_BYTES + 128];
    while (fgets(line, sizeof(line), file) != NULL) {
        struct checkpoint row = {0};
        char frame_hex[FRAME_HEX_BYTES + 1];
        char extra;
        unsigned buttons;
        int fields = sscanf(line, "%" SCNu64 " %x %u %u %1536s %c",
                            &row.tick, &buttons, &row.x, &row.y, frame_hex, &extra);
        if (fields != 5 || count >= MAX_RECORDS || buttons > GC_PAD_BUTTON_MASK ||
            row.x >= 32 || row.y >= 12 || decode_hex(frame_hex, row.frame, FRAME_BYTES) != FRAME_BYTES) {
            fclose(file);
            fail("malformed replay row");
        }
        row.buttons = (uint32_t)buttons;
        if (count != 0 && row.tick <= out[count - 1].tick) {
            fclose(file);
            fail("replay ticks must increase");
        }
        out[count++] = row;
    }
    if (ferror(file) || fclose(file) != 0 || count != 5 || out[count - 1].buttons != 0) {
        fail("replay must have increasing checkpoints and end with neutral input");
    }
    return count;
}

static uint8_t *read_guest(const char *path, size_t *size_out) {
    FILE *file = fopen(path, "rb");
    if (file == NULL) fail("cannot open guest image");
    if (fseek(file, 0, SEEK_END) != 0) fail("cannot size guest image");
    long length = ftell(file);
    if (length < 0 || (unsigned long)length > GC_MAX_CONTENT_SIZE ||
        fseek(file, 0, SEEK_SET) != 0) {
        fclose(file);
        fail("guest image size is outside the public content bound");
    }
    uint8_t *bytes = malloc((size_t)length);
    if (bytes == NULL) {
        fclose(file);
        fail("guest image allocation failed");
    }
    if (fread(bytes, 1, (size_t)length, file) != (size_t)length || fclose(file) != 0) {
        free(bytes);
        fail("guest image read failed");
    }
    *size_out = (size_t)length;
    return bytes;
}

static int read_time(gc_machine *machine, gc_guest_time *time) {
    memset(time, 0, sizeof(*time));
    time->struct_size = sizeof(*time);
    return gc_read_guest_time(machine, time) == GC_OK;
}

static int advance_to(gc_machine *machine, uint64_t target, struct replay_result *result) {
    gc_guest_time time;
    if (!read_time(machine, &time) || time.ticks_per_retired == 0 || target < time.ticks ||
        (target - time.ticks) % time.ticks_per_retired != 0) return 0;

    uint64_t remaining = (target - time.ticks) / time.ticks_per_retired;
    if (remaining > MAX_RETIRED - result->retired) return 0;
    while (remaining != 0) {
        if (result->advance_calls >= MAX_ADVANCE_CALLS) return 0;
        uint32_t budget = remaining > GC_MAX_BUDGET ? GC_MAX_BUDGET : (uint32_t)remaining;
        gc_progress progress = {0};
        uint64_t prior_ticks = time.ticks;
        if (gc_advance(machine, budget, &progress) != GC_OK || progress.retired != budget ||
            progress.stop != GC_BUDGET_EXHAUSTED || !read_time(machine, &time) ||
            time.ticks != prior_ticks + (uint64_t)budget * time.ticks_per_retired) return 0;
        remaining -= budget;
        result->retired += budget;
        ++result->advance_calls;
    }
    return time.ticks == target;
}

static uint64_t widened_integer(uint32_t value) {
    if (value == 0) return 0;
    unsigned highest_bit = 0;
    for (uint32_t copy = value; copy > 1; copy >>= 1) ++highest_bit;
    uint64_t exponent = (uint64_t)(1023u + highest_bit) << 52;
    uint64_t fraction = (uint64_t)(value - (UINT32_C(1) << highest_bit)) << (52u - highest_bit);
    return exponent | fraction;
}

static enum mismatch compare_checkpoint(gc_machine *machine, const struct checkpoint *row,
                                        size_t index, int swap_expected_lanes,
                                        int corrupt_expected_frame, uint32_t *checks) {
    uint8_t position[2];
    if (gc_read_memory(machine, POSITION_ADDRESS, position, sizeof(position)) != GC_OK) return MISMATCH_API;
    ++*checks;
    if (position[0] != row->x || position[1] != row->y) return MISMATCH_POSITION;

    gc_paired_registers paired = {0};
    paired.struct_size = sizeof(paired);
    if (gc_read_paired_registers(machine, &paired) != GC_OK) return MISMATCH_API;
    ++*checks;
    if ((paired.hid2 & PSE_BIT) == 0 || paired.gqr[0] != GQR0_S8_UNSCALED || paired.fpscr != (index ? 0x4000u : 0u)) {
        return MISMATCH_METADATA;
    }
    if (index != 0) {
        uint32_t valid = UINT32_C(1) << PAIRED_DESTINATION;
        if ((paired.valid & valid) == 0) return MISMATCH_LANES;
        uint64_t expected0 = widened_integer(row->x);
        uint64_t expected1 = widened_integer(row->y);
        if (swap_expected_lanes) {
            uint64_t temporary = expected0;
            expected0 = expected1;
            expected1 = temporary;
        }
        if (paired.ps0[PAIRED_DESTINATION] != expected0 ||
            paired.ps1[PAIRED_DESTINATION] != expected1) return MISMATCH_LANES;
        ++*checks;
    }

    gc_video_info video = {0};
    video.struct_size = sizeof(video);
    uint8_t frame[FRAME_BYTES];
    if (gc_query_video(machine, &video) != GC_OK || video.flags != 0 ||
        video.format != GC_VIDEO_YUYV422 || video.width != 32 || video.height != 12 ||
        video.stride_bytes != 64 || video.required_bytes != FRAME_BYTES ||
        video.field_serial != index + 1u || video.latch_tick != row->tick ||
        gc_read_video(machine, &video, frame, sizeof(frame)) != GC_OK) return MISMATCH_METADATA;
    ++*checks;
    if (corrupt_expected_frame && index != 0) {
        uint8_t expected[FRAME_BYTES];
        memcpy(expected, row->frame, sizeof(expected));
        expected[0] ^= 1u;
        if (memcmp(frame, expected, sizeof(frame)) != 0) return MISMATCH_FRAME;
        return MISMATCH_API;
    }
    if (memcmp(frame, row->frame, sizeof(frame)) != 0) return MISMATCH_FRAME;
    ++*checks;
    return MATCH;
}

static enum mismatch replay(const uint8_t *guest, size_t guest_size,
                            const struct checkpoint *rows, size_t count,
                            int wrong_input, int changed_lane, int wrong_frame,
                            size_t *failure_row, uint32_t *checks,
                            uint64_t *retired, uint32_t *advance_calls) {
    gc_create_options options = {0};
    options.struct_size = sizeof(options);
    options.profile = GC_PROFILE_HOMEBREW_PAIRED;
    options.format = GC_CONTENT_DOL;
    gc_machine *machine = NULL;
    if (gc_create_homebrew_ex(&options, guest, guest_size, &machine) != GC_OK) return MISMATCH_API;

    uint32_t capabilities = 0;
    gc_profile_info profile = {0};
    struct replay_result result = {0};
    if (gc_query_capabilities(machine, &capabilities) != GC_OK ||
        (capabilities & GC_CAP_PAIRED) == 0 ||
        gc_query_profile(machine, &profile) != GC_OK || profile.id != GC_PROFILE_HOMEBREW_PAIRED) {
        gc_destroy(machine);
        return MISMATCH_API;
    }
    result.checks += 2;

    for (size_t i = 0; i < count; ++i) {
        if (!advance_to(machine, rows[i].tick, &result)) {
            *failure_row = i;
            gc_destroy(machine);
            *checks = result.checks;
            *retired = result.retired;
            *advance_calls = result.advance_calls;
            return MISMATCH_API;
        }
        ++result.checks;
        enum mismatch mismatch = compare_checkpoint(machine, &rows[i], i,
                                                    changed_lane && i == 1,
                                                    wrong_frame && i == 1,
                                                    &result.checks);
        if (mismatch != MATCH) {
            *failure_row = i;
            gc_destroy(machine);
            *checks = result.checks;
            *retired = result.retired;
            *advance_calls = result.advance_calls;
            return mismatch;
        }

        gc_pad_port pad = {0};
        pad.struct_size = sizeof(pad);
        pad.device = GC_PAD_STANDARD;
        pad.buttons = wrong_input && i == 0 ? GC_PAD_LEFT : rows[i].buttons;
        if (gc_set_pad_port(machine, 0, &pad) != GC_OK) {
            *failure_row = i;
            gc_destroy(machine);
            *checks = result.checks;
            *retired = result.retired;
            *advance_calls = result.advance_calls;
            return MISMATCH_API;
        }
        ++result.checks;
    }

    gc_destroy(machine);
    *failure_row = count;
    *checks = result.checks;
    *retired = result.retired;
    *advance_calls = result.advance_calls;
    return MATCH;
}

static int run_control(const char *name, enum mismatch expected,
                       const uint8_t *guest, size_t guest_size,
                       const struct checkpoint *rows, size_t count,
                       int wrong_input, int changed_lane, int wrong_frame,
                       uint32_t *checks, uint64_t *retired, uint32_t *advance_calls) {
    size_t failure_row = 0;
    enum mismatch actual = replay(guest, guest_size, rows, count, wrong_input, changed_lane,
                                  wrong_frame, &failure_row, checks, retired, advance_calls);
    if (actual != expected || failure_row != 1u) {
        fprintf(stderr, "paired_replay: %s control produced mismatch=%u row=%zu\n",
                name, (unsigned)actual, failure_row);
        return 0;
    }
    return 1;
}

static void print_report(uint32_t replay_checks, uint32_t wrong_checks,
                         uint32_t lane_checks, uint32_t frame_checks) {
    printf("{\"ndebug\":true,\"cases\":["
           "{\"name\":\"paired_public_replay\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"wrong_input_rejected\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"lane_order_rejected\",\"checks\":%u,\"status\":\"passed\"},"
           "{\"name\":\"changed_frame_rejected\",\"checks\":%u,\"status\":\"passed\"}]}\n",
           replay_checks, wrong_checks, lane_checks, frame_checks);
}

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s fixture.dol replay.tsv\n", argv[0]);
        return 2;
    }
    struct checkpoint rows[MAX_RECORDS] = {0};
    size_t count = read_checkpoints(argv[2], rows);
    size_t guest_size = 0;
    uint8_t *guest = read_guest(argv[1], &guest_size);

    uint32_t replay_checks = 0, wrong_checks = 0, lane_checks = 0, frame_checks = 0;
    uint64_t retired = 0, control_retired = 0;
    uint32_t advance_calls = 0, control_calls = 0;
    size_t failure_row = 0;
    enum mismatch mismatch = replay(guest, guest_size, rows, count, 0, 0, 0,
                                    &failure_row, &replay_checks, &retired, &advance_calls);
    if (mismatch != MATCH || failure_row != count) {
        fprintf(stderr, "paired_replay: reference replay mismatch=%u row=%zu\n",
                (unsigned)mismatch, failure_row);
        free(guest);
        return 1;
    }
    if (!run_control("wrong input", MISMATCH_POSITION, guest, guest_size, rows, count,
                     1, 0, 0, &wrong_checks, &control_retired, &control_calls) ||
        !run_control("changed lane", MISMATCH_LANES, guest, guest_size, rows, count,
                     0, 1, 0, &lane_checks, &control_retired, &control_calls) ||
        !run_control("changed frame", MISMATCH_FRAME, guest, guest_size, rows, count,
                     0, 0, 1, &frame_checks, &control_retired, &control_calls)) {
        free(guest);
        return 1;
    }
    free(guest);
    if (retired != UINT64_C(3691116) || advance_calls != 904u) return 1;
    print_report(replay_checks, wrong_checks, lane_checks, frame_checks);
    return 0;
}
