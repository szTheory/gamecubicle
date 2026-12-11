/* Bounded public-API replay shared by native checks and installed consumers. */
#include "game_replay.h"

#include "gamecubicle/gamecubicle.h"

#include <inttypes.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    CHECKPOINT_COUNT = 15,
    EVENT_COUNT = 14,
    EVENT_BASE = 8,
    EVENT_SIZE = 16,
    EXPECTED_OBSERVATION_BASE = 232,
    OBSERVATION_HEADER_SIZE = 8,
    OBSERVATION_ROW_SIZE = 976,
    PCM_BYTES = 7296,
    PCM_FRAMES = 1824,
    PCM_CAPACITY_PER_READ = 800,
    MAILBOX_WORDS = 10,
    GAME_ENTRY_FILE_OFFSET = 0x94,
    FIRST_FIELD_TICK = 8108100,
    FIELD_STEP_TICKS = 741312,
    SET_OFFSET_TICKS = 30000,
    POLL_OFFSET_TICKS = 231660,
    SERVICE_WINDOW_TICKS = 9000,
    TOTAL_RETIRED = 6162156,
    TICKS_PER_RETIRED = 3,
    FIELD_BYTES = 768,
    ROW_TICK_OFFSET = 0,
    ROW_MAILBOX_OFFSET = 8,
    ROW_VIDEO_OFFSET = 48,
    ROW_VIDEO_SERIAL_OFFSET = 76,
    ROW_VIDEO_LATCH_OFFSET = 84,
    ROW_VIDEO_BYTES_OFFSET = 92,
    ROW_AUDIO_RING_OFFSET = 860,
    ROW_AUDIO_READ_OFFSET = 896,
    ROW_AUDIO_CURSOR_OFFSET = 916,
    ROW_RUMBLE_OFFSET = 948,
    PCM_OFFSET = OBSERVATION_HEADER_SIZE + CHECKPOINT_COUNT * OBSERVATION_ROW_SIZE
};

static const uint32_t mailbox_address = UINT32_C(0x80011500);
static const uint32_t game_entry = UINT32_C(0x80003100);
static const char *const checkpoint_names[CHECKPOINT_COUNT] = {
    "boot", "start", "miss", "restart", "return_one", "rise_one", "turn_one",
    "approach_two", "return_two", "rise_two", "turn_two", "approach_three",
    "complete", "complete_rumble", "complete_settled"
};

static const uint8_t expected_video_format = 1;
static const uint8_t original_entry_word[4] = {0x3c, 0x60, 0xcc, 0x00};

typedef struct replay_state {
    const uint8_t *elf;
    const uint8_t *expectations;
    const uint8_t *expected_output;
    uint8_t *observed;
    game_replay_mode mode;
    game_replay_result *result;
    gc_machine *machine;
    gc_audio_cursor audio_cursor;
} replay_state;

static uint16_t be16(const uint8_t *bytes) {
    return (uint16_t)(((uint16_t)bytes[0] << 8) | (uint16_t)bytes[1]);
}

static uint32_t be32(const uint8_t *bytes) {
    return ((uint32_t)bytes[0] << 24) | ((uint32_t)bytes[1] << 16) |
           ((uint32_t)bytes[2] << 8) | (uint32_t)bytes[3];
}

static uint64_t be64(const uint8_t *bytes) {
    return ((uint64_t)be32(bytes) << 32) | (uint64_t)be32(bytes + 4);
}

static int32_t signed_be32(const uint8_t *bytes) {
    const uint32_t value = be32(bytes);
    if (value <= INT32_MAX) return (int32_t)value;
    return (int32_t)(-1 - (int32_t)(UINT32_MAX - value));
}

static void put_be16(uint8_t *bytes, uint16_t value) {
    bytes[0] = (uint8_t)(value >> 8);
    bytes[1] = (uint8_t)value;
}

static void put_be32(uint8_t *bytes, uint32_t value) {
    bytes[0] = (uint8_t)(value >> 24);
    bytes[1] = (uint8_t)(value >> 16);
    bytes[2] = (uint8_t)(value >> 8);
    bytes[3] = (uint8_t)value;
}

static void put_be64(uint8_t *bytes, uint64_t value) {
    put_be32(bytes, (uint32_t)(value >> 32));
    put_be32(bytes + 4, (uint32_t)value);
}

static void failf(game_replay_result *result, const char *format, ...) {
    va_list args;
    va_start(args, format);
    (void)vsnprintf(result->diagnostic, sizeof(result->diagnostic), format, args);
    va_end(args);
}

static int check_true(replay_state *state, int condition, const char *message) {
    ++state->result->checks;
    if (!condition) {
        failf(state->result, "%s", message);
        return 0;
    }
    return 1;
}

static int elf_layout_valid(const uint8_t *elf, size_t size) {
    const size_t header_size = 52u;
    const size_t phdr_size = 32u;
    if (size != GAME_REPLAY_ELF_SIZE || size < header_size ||
        memcmp(elf, "\x7f" "ELF", 4) != 0 || elf[4] != 1u || elf[5] != 2u || elf[6] != 1u ||
        be16(elf + 16u) != 2u || be16(elf + 18u) != 20u || be32(elf + 20u) != 1u ||
        be32(elf + 24u) != game_entry || be16(elf + 40u) != header_size ||
        be16(elf + 42u) != phdr_size) return 0;

    const uint32_t phoff = be32(elf + 28u);
    const uint16_t phnum = be16(elf + 44u);
    if (phoff < header_size || phoff > size || phnum == 0u ||
        (size_t)phnum > (size - phoff) / phdr_size) return 0;

    unsigned entry_mappings = 0;
    for (uint16_t index = 0; index < phnum; ++index) {
        const uint8_t *phdr = elf + phoff + (size_t)index * phdr_size;
        if (be32(phdr) != 1u) continue;
        const uint32_t offset = be32(phdr + 4u);
        const uint32_t vaddr = be32(phdr + 8u);
        const uint32_t filesz = be32(phdr + 16u);
        const uint32_t flags = be32(phdr + 24u);
        if (offset > size || filesz > size - offset) return 0;
        if ((flags & 1u) == 0u || game_entry < vaddr) continue;
        const uint32_t delta = game_entry - vaddr;
        if (delta >= filesz || sizeof(original_entry_word) > filesz - delta) continue;
        const size_t mapped = (size_t)offset + (size_t)delta;
        if (mapped != GAME_ENTRY_FILE_OFFSET ||
            memcmp(elf + mapped, original_entry_word, sizeof(original_entry_word)) != 0) return 0;
        ++entry_mappings;
    }
    return entry_mappings == 1u;
}

static int expectations_valid(const uint8_t *data, size_t size, char *reason, size_t reason_capacity) {
    if (size != GAME_REPLAY_EXPECTATIONS_SIZE || memcmp(data, "GCEXP001", 8) != 0 ||
        memcmp(data + EXPECTED_OBSERVATION_BASE, "GCOBS001", 8) != 0) {
        (void)snprintf(reason, reason_capacity, "header or exact length");
        return 0;
    }

    for (size_t index = 0; index < EVENT_COUNT; ++index) {
        const uint8_t *event = data + EVENT_BASE + index * EVENT_SIZE;
        const uint64_t expected_tick = FIRST_FIELD_TICK + index * FIELD_STEP_TICKS + SET_OFFSET_TICKS;
        const int32_t stick_x = signed_be32(event + 8u);
        if (be64(event) != expected_tick || stick_x < -128 || stick_x > 127 || be32(event + 12u) > 1u) {
            (void)snprintf(reason, reason_capacity, "event %zu bounds", index);
            return 0;
        }
    }

    uint64_t next_serial = 0;
    for (size_t index = 0; index < CHECKPOINT_COUNT; ++index) {
        const uint8_t *row = data + EXPECTED_OBSERVATION_BASE + OBSERVATION_HEADER_SIZE +
                             index * OBSERVATION_ROW_SIZE;
        const uint64_t tick = FIRST_FIELD_TICK + index * FIELD_STEP_TICKS;
        const uint8_t *video = row + ROW_VIDEO_OFFSET;
        const uint8_t *ring = row + ROW_AUDIO_RING_OFFSET;
        const uint8_t *read = row + ROW_AUDIO_READ_OFFSET;
        const uint8_t *cursor = row + ROW_AUDIO_CURSOR_OFFSET;
        const uint8_t *rumble = row + ROW_RUMBLE_OFFSET;
        const uint32_t frames = be32(read);
        const uint64_t first_serial = be64(cursor);
        const uint64_t first_tick = be64(cursor + 8u);
        const uint64_t end_serial = be64(cursor + 16u);
        if (be64(row + ROW_TICK_OFFSET) != tick ||
            be32(video) != 0u || be32(video + 4u) != expected_video_format ||
            be32(video + 8u) != 32u || be32(video + 12u) != 12u ||
            be32(video + 16u) != 64u || be32(video + 20u) != FIELD_BYTES ||
            be32(video + 24u) != index % 2u || be64(row + ROW_VIDEO_SERIAL_OFFSET) != index + 1u ||
            be64(row + ROW_VIDEO_LATCH_OFFSET) != tick ||
            be32(ring) != 16384u || be64(ring + 4u) != 1u || be64(ring + 12u) != 0u ||
            be64(ring + 28u) != 0u || frames > PCM_CAPACITY_PER_READ ||
            be32(read + 4u) != 1u || be32(read + 8u) != 486000000u ||
            be32(read + 12u) != 10116u || be32(read + 16u) != 0u ||
            first_serial != next_serial || end_serial < first_serial ||
            end_serial - first_serial != frames || end_serial != be64(ring + 20u) ||
            be64(cursor + 24u) != 0u || first_tick != 10134u + first_serial * UINT64_C(10116) ||
            be32(rumble) != 0u || be32(rumble + 4u) > 2u ||
            be64(rumble + 8u) > UINT32_MAX || be64(rumble + 16u) > tick ||
            be32(rumble + 24u) != 0u) {
            (void)snprintf(reason, reason_capacity, "checkpoint row %zu bounds", index);
            return 0;
        }
        next_serial = end_serial;
    }
    if (next_serial != PCM_FRAMES) {
        (void)snprintf(reason, reason_capacity, "PCM total count");
        return 0;
    }
    return 1;
}

static int read_time(gc_machine *machine, gc_guest_time *out) {
    memset(out, 0, sizeof(*out));
    out->struct_size = (uint32_t)sizeof(*out);
    return gc_read_guest_time(machine, out) == GC_OK &&
           out->struct_size == sizeof(*out) && out->ticks_per_retired == TICKS_PER_RETIRED &&
           out->ticks_per_second == 486000000u;
}

static int same_time(const gc_guest_time *left, const gc_guest_time *right) {
    return left->struct_size == right->struct_size &&
           left->ticks_per_second == right->ticks_per_second &&
           left->ticks_per_retired == right->ticks_per_retired &&
           left->model_version == right->model_version && left->ticks == right->ticks &&
           left->timebase == right->timebase;
}

static int unchanged_time(replay_state *state, const gc_guest_time *before, const char *operation) {
    gc_guest_time after;
    if (!read_time(state->machine, &after) || !same_time(before, &after)) {
        failf(state->result, "%s changed guest time", operation);
        ++state->result->checks;
        return 0;
    }
    ++state->result->checks;
    return 1;
}

static int progress_valid(replay_state *state, uint32_t request, const gc_progress *progress,
                          uint64_t before_tick, uint64_t after_tick) {
    ++state->result->checks;
    if (request == 0u || progress->stop != GC_BUDGET_EXHAUSTED || progress->retired != request ||
        after_tick != before_tick + (uint64_t)request * TICKS_PER_RETIRED) return 0;
    return 1;
}

typedef enum advance_result { ADVANCE_FAILED, ADVANCE_REACHED, ADVANCE_SHORT } advance_result;

static advance_result advance_to(replay_state *state, uint64_t target_tick, uint64_t total_limit) {
    gc_guest_time now;
    if (!read_time(state->machine, &now) || target_tick < now.ticks ||
        target_tick % TICKS_PER_RETIRED != 0u || now.ticks % TICKS_PER_RETIRED != 0u ||
        state->result->retired > total_limit) {
        failf(state->result, "invalid guest-time target tick=%" PRIu64, target_tick);
        return ADVANCE_FAILED;
    }
    const uint64_t instructions = (target_tick - now.ticks) / TICKS_PER_RETIRED;
    const uint64_t available = total_limit - state->result->retired;
    const uint64_t to_run = instructions < available ? instructions : available;
    uint64_t remaining = to_run;
    while (remaining != 0u) {
        const uint32_t request = remaining > GC_MAX_BUDGET ? GC_MAX_BUDGET : (uint32_t)remaining;
        gc_progress progress;
        const uint64_t before = now.ticks;
        memset(&progress, 0, sizeof(progress));
        const gc_status status = gc_advance(state->machine, request, &progress);
        gc_guest_time after;
        if (status != GC_OK || !read_time(state->machine, &after) ||
            !progress_valid(state, request, &progress, before, after.ticks)) {
            failf(state->result, "advance failed target=%" PRIu64 " request=%" PRIu32
                  " retired=%" PRIu32 " stop=%u", target_tick, request, progress.retired,
                  (unsigned)progress.stop);
            return ADVANCE_FAILED;
        }
        ++state->result->checks;
        state->result->retired += request;
        remaining -= request;
        now = after;
    }
    if (instructions > to_run) return ADVANCE_SHORT;
    if (remaining != 0u || now.ticks != target_tick) {
        failf(state->result, "failed exact tick target=%" PRIu64 " observed=%" PRIu64,
              target_tick, now.ticks);
        return ADVANCE_FAILED;
    }
    ++state->result->checks;
    return ADVANCE_REACHED;
}

static int read_words(gc_machine *machine, uint8_t bytes[MAILBOX_WORDS * 4u]) {
    return gc_read_memory(machine, mailbox_address, bytes, MAILBOX_WORDS * 4u) == GC_OK;
}

static int compare_u32(replay_state *state, const char *checkpoint, const char *member,
                       uint32_t observed, const uint8_t *expected) {
    const uint32_t expected_value = be32(expected);
    ++state->result->checks;
    if (observed == expected_value) return 1;
    failf(state->result, "GAME_OUTPUT_MISMATCH checkpoint=%s member=%s observed=%" PRIu32 " expected=%" PRIu32,
          checkpoint, member, observed, expected_value);
    return 0;
}

static int compare_u64(replay_state *state, const char *checkpoint, const char *member,
                       uint64_t observed, const uint8_t *expected) {
    const uint64_t expected_value = be64(expected);
    ++state->result->checks;
    if (observed == expected_value) return 1;
    failf(state->result, "GAME_OUTPUT_MISMATCH checkpoint=%s member=%s observed=%" PRIu64 " expected=%" PRIu64,
          checkpoint, member, observed, expected_value);
    return 0;
}

static int compare_bytes(replay_state *state, size_t checkpoint, const char *member,
                         const uint8_t *observed, const uint8_t *expected, size_t size) {
    for (size_t index = 0; index < size; ++index) {
        ++state->result->checks;
        if (observed[index] == expected[index]) continue;
        if (state->mode == GAME_REPLAY_WRONG_VIDEO && checkpoint == 0u && index == 0u) {
            failf(state->result, "EXPECTED_GAME_OUTPUT_WRONG_VIDEO checkpoint=boot byte=0");
        } else {
            failf(state->result, "GAME_OUTPUT_MISMATCH checkpoint=%s member=%s byte=%zu observed=%02x expected=%02x",
                  checkpoint_names[checkpoint], member, index, observed[index], expected[index]);
        }
        return 0;
    }
    return 1;
}

static int sample_count(replay_state *state, size_t expected_count) {
    gc_guest_time before, after;
    if (!read_time(state->machine, &before)) {
        failf(state->result, "mailbox sample-count baseline time unavailable");
        return 0;
    }
    uint8_t bytes[MAILBOX_WORDS * 4u];
    if (!read_words(state->machine, bytes) || !read_time(state->machine, &after) || !same_time(&before, &after)) {
        failf(state->result, "mailbox sample-count read failed");
        return 0;
    }
    const uint32_t observed = be32(bytes + 4u);
    ++state->result->checks;
    if (observed != expected_count) {
        failf(state->result, "GAME_OUTPUT_MISMATCH sample_count expected=%zu observed=%" PRIu32,
              expected_count, observed);
        return 0;
    }
    return 1;
}

static int set_event(replay_state *state, size_t index, uint64_t event_tick) {
    const uint8_t *event = state->expectations + EVENT_BASE + index * EVENT_SIZE;
    const int32_t stick_x = signed_be32(event + 8u);
    const uint32_t pressed = be32(event + 12u);
    gc_guest_time before;
    if (!read_time(state->machine, &before) || before.ticks != event_tick || be64(event) != event_tick) {
        failf(state->result, "sample event %zu applied at an unexpected tick", index + 1u);
        return 0;
    }
    gc_pad_port pad;
    memset(&pad, 0, sizeof(pad));
    pad.struct_size = (uint32_t)sizeof(pad);
    pad.device = GC_PAD_STANDARD;
    pad.buttons = pressed ? GC_PAD_A : 0u;
    pad.stick_x = (int8_t)stick_x;
    if (gc_set_pad_port(state->machine, 0u, &pad) != GC_OK ||
        !unchanged_time(state, &before, "gc_set_pad_port")) {
        if (state->result->diagnostic[0] == '\0') failf(state->result, "input event %zu failed", index + 1u);
        return 0;
    }
    return 1;
}

static int video_info_equal(const gc_video_info *left, const gc_video_info *right) {
    return left->struct_size == right->struct_size && left->flags == right->flags &&
           left->format == right->format && left->width == right->width &&
           left->height == right->height && left->stride_bytes == right->stride_bytes &&
           left->required_bytes == right->required_bytes && left->parity == right->parity &&
           left->field_serial == right->field_serial && left->latch_tick == right->latch_tick;
}

static int observe_checkpoint(replay_state *state, size_t index) {
    const char *name = checkpoint_names[index];
    const uint8_t *expected = state->expected_output + OBSERVATION_HEADER_SIZE + index * OBSERVATION_ROW_SIZE;
    uint8_t *output = state->observed + OBSERVATION_HEADER_SIZE + index * OBSERVATION_ROW_SIZE;
    gc_guest_time before;
    if (!read_time(state->machine, &before) || before.ticks != be64(expected + ROW_TICK_OFFSET)) {
        failf(state->result, "checkpoint=%s was observed at an unexpected guest tick", name);
        return 0;
    }
    put_be64(output + ROW_TICK_OFFSET, before.ticks);

    uint8_t mailbox[MAILBOX_WORDS * 4u];
    if (gc_read_memory(state->machine, mailbox_address, mailbox, sizeof(mailbox)) != GC_OK ||
        !unchanged_time(state, &before, "gc_read_memory")) {
        failf(state->result, "checkpoint=%s mailbox read failed", name);
        return 0;
    }
    memcpy(output + ROW_MAILBOX_OFFSET, mailbox, sizeof(mailbox));
    static const char *const mailbox_names[MAILBOX_WORDS] = {
        "magic", "samples", "state", "event", "player_x", "player_y", "target_x", "target_y",
        "lives", "score"
    };
    for (size_t word = 0; word < MAILBOX_WORDS; ++word) {
        const uint32_t value = be32(mailbox + word * 4u);
        const uint8_t *expected_word = expected + ROW_MAILBOX_OFFSET + word * 4u;
        if (!compare_u32(state, name, mailbox_names[word], value, expected_word)) return 0;
    }

    gc_video_info queried;
    memset(&queried, 0, sizeof(queried));
    queried.struct_size = (uint32_t)sizeof(queried);
    if (gc_query_video(state->machine, &queried) != GC_OK ||
        !unchanged_time(state, &before, "gc_query_video")) {
        failf(state->result, "checkpoint=%s video query failed", name);
        return 0;
    }
    uint8_t pixels[FIELD_BYTES];
    memset(pixels, 0xa5, sizeof(pixels));
    gc_video_info read_info;
    memset(&read_info, 0, sizeof(read_info));
    read_info.struct_size = (uint32_t)sizeof(read_info);
    if (gc_read_video(state->machine, &read_info, pixels, sizeof(pixels)) != GC_OK ||
        !unchanged_time(state, &before, "gc_read_video")) {
        failf(state->result, "checkpoint=%s video read failed", name);
        return 0;
    }
    if (!check_true(state, video_info_equal(&queried, &read_info), "query/read video metadata differs") ||
        queried.struct_size != sizeof(gc_video_info)) {
        failf(state->result, "checkpoint=%s video struct_size or query/read metadata mismatch", name);
        return 0;
    }
    const uint8_t *video_expected = expected + ROW_VIDEO_OFFSET;
    uint8_t *video_output = output + ROW_VIDEO_OFFSET;
    const uint32_t video_values[7] = {queried.flags, queried.format, queried.width, queried.height,
                                      queried.stride_bytes, queried.required_bytes, queried.parity};
    static const char *const video_names[7] = {
        "flags", "format", "width", "height", "stride_bytes", "required_bytes", "parity"
    };
    for (size_t field = 0; field < 7u; ++field) {
        put_be32(video_output + field * 4u, video_values[field]);
        if (!compare_u32(state, name, video_names[field], video_values[field], video_expected + field * 4u))
            return 0;
    }
    put_be64(output + ROW_VIDEO_SERIAL_OFFSET, queried.field_serial);
    if (!compare_u64(state, name, "field_serial", queried.field_serial, expected + ROW_VIDEO_SERIAL_OFFSET))
        return 0;
    put_be64(output + ROW_VIDEO_LATCH_OFFSET, queried.latch_tick);
    if (!compare_u64(state, name, "latch_tick", queried.latch_tick, expected + ROW_VIDEO_LATCH_OFFSET))
        return 0;
    if (!compare_bytes(state, index, "video", pixels, expected + ROW_VIDEO_BYTES_OFFSET, FIELD_BYTES))
        return 0;
    memcpy(output + ROW_VIDEO_BYTES_OFFSET, pixels, sizeof(pixels));

    gc_audio_info audio_info;
    memset(&audio_info, 0, sizeof(audio_info));
    audio_info.struct_size = (uint32_t)sizeof(audio_info);
    if (gc_query_audio(state->machine, &audio_info) != GC_OK ||
        !unchanged_time(state, &before, "gc_query_audio")) {
        failf(state->result, "checkpoint=%s audio query failed", name);
        return 0;
    }
    const uint8_t *ring_expected = expected + ROW_AUDIO_RING_OFFSET;
    uint8_t *ring_output = output + ROW_AUDIO_RING_OFFSET;
    if (!check_true(state, audio_info.struct_size == sizeof(gc_audio_info), "audio info struct_size mismatch"))
        return 0;
    put_be32(ring_output, audio_info.capacity_frames);
    if (!compare_u32(state, name, "audio_capacity_frames", audio_info.capacity_frames, ring_expected)) return 0;
    put_be64(ring_output + 4u, audio_info.generation);
    if (!compare_u64(state, name, "audio_generation", audio_info.generation, ring_expected + 4u)) return 0;
    put_be64(ring_output + 12u, audio_info.oldest_serial);
    if (!compare_u64(state, name, "audio_oldest_serial", audio_info.oldest_serial, ring_expected + 12u)) return 0;
    put_be64(ring_output + 20u, audio_info.end_serial);
    if (!compare_u64(state, name, "audio_end_serial", audio_info.end_serial, ring_expected + 20u)) return 0;
    put_be64(ring_output + 28u, audio_info.refused_blocks);
    if (!compare_u64(state, name, "audio_refused_blocks", audio_info.refused_blocks, ring_expected + 28u)) return 0;

    const uint8_t *cursor_expected = expected + ROW_AUDIO_CURSOR_OFFSET;
    const uint64_t expected_end = be64(cursor_expected + 16u);
    if (state->audio_cursor.serial != be64(cursor_expected) || expected_end < state->audio_cursor.serial ||
        expected_end - state->audio_cursor.serial > PCM_CAPACITY_PER_READ) {
        failf(state->result, "checkpoint=%s audio cursor range invalid", name);
        return 0;
    }
    const size_t frames_expected = (size_t)(expected_end - state->audio_cursor.serial);
    int16_t samples[PCM_CAPACITY_PER_READ * 2u];
    for (size_t sample = 0; sample < sizeof(samples) / sizeof(samples[0]); ++sample) samples[sample] = (int16_t)0x5a5a;
    gc_audio_read_info read_info_audio;
    memset(&read_info_audio, 0, sizeof(read_info_audio));
    read_info_audio.struct_size = (uint32_t)sizeof(read_info_audio);
    const gc_audio_cursor read_cursor = state->audio_cursor;
    if (gc_read_audio(state->machine, read_cursor, &read_info_audio,
                      frames_expected ? samples : NULL, frames_expected) != GC_OK ||
        !unchanged_time(state, &before, "gc_read_audio")) {
        failf(state->result, "checkpoint=%s audio read failed", name);
        return 0;
    }
    const uint32_t audio_values[5] = {read_info_audio.frames_read, read_info_audio.source_kind,
                                      read_info_audio.rate_numerator, read_info_audio.ticks_per_frame,
                                      read_info_audio.reserved};
    static const char *const audio_names[5] = {
        "frames_read", "source_kind", "rate_numerator", "ticks_per_frame", "reserved"
    };
    const uint8_t *audio_read_expected = expected + ROW_AUDIO_READ_OFFSET;
    uint8_t *audio_read_output = output + ROW_AUDIO_READ_OFFSET;
    if (!check_true(state, read_info_audio.struct_size == sizeof(gc_audio_read_info),
                    "audio read struct_size mismatch")) return 0;
    for (size_t field = 0; field < 5u; ++field) {
        put_be32(audio_read_output + field * 4u, audio_values[field]);
        if (!compare_u32(state, name, audio_names[field], audio_values[field], audio_read_expected + field * 4u))
            return 0;
    }
    const uint64_t audio_64_values[4] = {read_info_audio.first_frame_serial,
                                         read_info_audio.first_frame_tick,
                                         read_info_audio.next_serial,
                                         read_info_audio.lost_frames};
    const uint8_t *audio_cursor_expected = expected + ROW_AUDIO_CURSOR_OFFSET;
    uint8_t *audio_cursor_output = output + ROW_AUDIO_CURSOR_OFFSET;
    static const char *const audio_64_names[4] = {
        "first_frame_serial", "first_frame_tick", "next_serial", "lost_frames"
    };
    for (size_t field = 0; field < 4u; ++field) {
        put_be64(audio_cursor_output + field * 8u, audio_64_values[field]);
        if (!compare_u64(state, name, audio_64_names[field], audio_64_values[field],
                         audio_cursor_expected + field * 8u)) return 0;
    }
    if (read_info_audio.frames_read != frames_expected ||
        state->audio_cursor.generation != audio_info.generation) {
        failf(state->result, "checkpoint=%s audio metadata does not match the caller cursor", name);
        return 0;
    }
    const size_t pcm_offset = PCM_OFFSET + (size_t)read_cursor.serial * 4u;
    uint8_t *pcm_output = state->observed + pcm_offset;
    const uint8_t *pcm_expected = state->expected_output + pcm_offset;
    for (size_t frame = 0; frame < frames_expected; ++frame) {
        for (size_t channel = 0; channel < 2u; ++channel) {
            const int16_t sample = samples[frame * 2u + channel];
            const uint16_t bits = (uint16_t)sample;
            const size_t sample_offset = (size_t)read_cursor.serial * 4u + frame * 4u + channel * 2u;
            uint8_t serialized[2];
            put_be16(serialized, bits);
            memcpy(pcm_output + frame * 4u + channel * 2u, serialized, sizeof(serialized));
            ++state->result->checks;
            if (serialized[0] != pcm_expected[frame * 4u + channel * 2u] ||
                serialized[1] != pcm_expected[frame * 4u + channel * 2u + 1u]) {
                if (state->mode == GAME_REPLAY_WRONG_AUDIO && index == 0u && sample_offset == 0u && channel == 0u)
                    failf(state->result, "EXPECTED_GAME_OUTPUT_WRONG_AUDIO checkpoint=boot serial=0 channel=left");
                else
                    failf(state->result, "GAME_OUTPUT_MISMATCH checkpoint=%s serial=%zu channel=%s observed=%02x%02x expected=%02x%02x",
                          name, read_cursor.serial + frame, channel == 0u ? "left" : "right",
                          serialized[0], serialized[1], pcm_expected[frame * 4u + channel * 2u],
                          pcm_expected[frame * 4u + channel * 2u + 1u]);
                return 0;
            }
        }
    }
    state->audio_cursor.serial = read_info_audio.next_serial;

    gc_pad_output rumble;
    memset(&rumble, 0, sizeof(rumble));
    rumble.struct_size = (uint32_t)sizeof(rumble);
    if (gc_read_pad_output(state->machine, 0u, &rumble) != GC_OK ||
        !unchanged_time(state, &before, "gc_read_pad_output")) {
        failf(state->result, "checkpoint=%s rumble query failed", name);
        return 0;
    }
    if (!check_true(state, rumble.struct_size == sizeof(gc_pad_output), "rumble struct_size mismatch")) return 0;
    const uint8_t *rumble_expected = expected + ROW_RUMBLE_OFFSET;
    uint8_t *rumble_output = output + ROW_RUMBLE_OFFSET;
    put_be32(rumble_output, 0u);
    if (!compare_u32(state, name, "port", 0u, rumble_expected)) return 0;
    put_be32(rumble_output + 4u, rumble.motor);
    if (rumble.motor != be32(rumble_expected + 4u)) {
        if (state->mode == GAME_REPLAY_WRONG_RUMBLE && index == 13u)
            failf(state->result, "EXPECTED_GAME_OUTPUT_WRONG_RUMBLE checkpoint=complete_rumble member=motor");
        else
            failf(state->result, "GAME_OUTPUT_MISMATCH checkpoint=%s member=motor observed=%" PRIu32 " expected=%" PRIu32,
                  name, rumble.motor, be32(rumble_expected + 4u));
        ++state->result->checks;
        return 0;
    }
    ++state->result->checks;
    put_be64(rumble_output + 8u, rumble.generation);
    if (!compare_u64(state, name, "generation", rumble.generation, rumble_expected + 8u)) return 0;
    put_be64(rumble_output + 16u, rumble.change_tick);
    if (!compare_u64(state, name, "change_tick", rumble.change_tick, rumble_expected + 16u)) return 0;
    put_be32(rumble_output + 24u, rumble.reserved);
    if (!compare_u32(state, name, "rumble_reserved", rumble.reserved, rumble_expected + 24u)) return 0;
    return 1;
}

static int create_machine(replay_state *state) {
    const gc_create_options options = {
        sizeof(options), 0u, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_ELF
    };
    if (gc_create_homebrew_ex(&options, state->elf, GAME_REPLAY_ELF_SIZE, &state->machine) != GC_OK ||
        state->machine == NULL) {
        failf(state->result, "admitted ELF failed to load");
        return 0;
    }
    gc_profile_info profile;
    memset(&profile, 0, sizeof(profile));
    if (gc_query_profile(state->machine, &profile) != GC_OK ||
        profile.id != GC_PROFILE_HOMEBREW_AUDIO || profile.name == NULL ||
        strcmp(profile.name, GC_HOMEBREW_AUDIO_PROFILE) != 0) {
        failf(state->result, "profile identity mismatch");
        return 0;
    }
    ++state->result->checks;
    gc_registers registers;
    memset(&registers, 0, sizeof(registers));
    if (gc_read_registers(state->machine, &registers) != GC_OK || registers.pc != game_entry) {
        failf(state->result, "entry PC mismatch");
        return 0;
    }
    ++state->result->checks;
    gc_control_registers control;
    gc_count_registers count;
    memset(&control, 0, sizeof(control));
    memset(&count, 0, sizeof(count));
    if (gc_read_control_registers(state->machine, &control) != GC_OK || control.lr != 0u ||
        gc_read_count_registers(state->machine, &count) != GC_OK || count.ctr != 0u) {
        failf(state->result, "initial LR/CTR state mismatch");
        return 0;
    }
    state->audio_cursor.generation = 1u;
    state->audio_cursor.serial = 0u;
    gc_guest_time time;
    if (!read_time(state->machine, &time) || time.ticks != 0u) {
        failf(state->result, "initial guest tick or time mapping mismatch");
        return 0;
    }
    ++state->result->checks;
    return 1;
}

static game_replay_status run_full(replay_state *state, uint64_t total_limit) {
    uint8_t expected_output[GAME_REPLAY_OBSERVATION_SIZE];
    memcpy(expected_output, state->expectations + EXPECTED_OBSERVATION_BASE, sizeof(expected_output));
    state->expected_output = expected_output;
    if (state->mode == GAME_REPLAY_WRONG_VIDEO) expected_output[OBSERVATION_HEADER_SIZE + ROW_VIDEO_BYTES_OFFSET] ^= 1u;
    if (state->mode == GAME_REPLAY_WRONG_AUDIO) expected_output[PCM_OFFSET + 1u] ^= 1u;
    if (state->mode == GAME_REPLAY_WRONG_RUMBLE)
        put_be32(expected_output + OBSERVATION_HEADER_SIZE + 13u * OBSERVATION_ROW_SIZE +
                 ROW_RUMBLE_OFFSET + 4u, 0u);
    memcpy(state->observed, "GCOBS001", OBSERVATION_HEADER_SIZE);

    if (!create_machine(state)) return GAME_REPLAY_FAILURE;
    const advance_result boot_advance = advance_to(state, FIRST_FIELD_TICK, total_limit);
    if (boot_advance == ADVANCE_SHORT && state->mode == GAME_REPLAY_SHORT_BUDGET) {
        gc_video_info info;
        memset(&info, 0, sizeof(info));
        info.struct_size = (uint32_t)sizeof(info);
        ++state->result->checks;
        if (state->result->retired != 1u || gc_query_video(state->machine, &info) != GC_NO_FRAME) {
            failf(state->result, "short-budget control did not stop before the boot field");
            return GAME_REPLAY_FAILURE;
        }
        gc_guest_time time;
        if (!read_time(state->machine, &time) || time.ticks != TICKS_PER_RETIRED) {
            failf(state->result, "short-budget control retired unexpected work");
            return GAME_REPLAY_FAILURE;
        }
        ++state->result->checks;
        return GAME_REPLAY_PASS;
    }
    if (boot_advance != ADVANCE_REACHED) return GAME_REPLAY_FAILURE;
    if (state->mode == GAME_REPLAY_SHORT_BUDGET) {
        failf(state->result, "short-budget control unexpectedly reached boot");
        return GAME_REPLAY_FAILURE;
    }
    if (!observe_checkpoint(state, 0u)) return GAME_REPLAY_EXPECTED_MISMATCH;

    for (size_t event_index = 0; event_index < EVENT_COUNT; ++event_index) {
        const uint64_t field_tick = FIRST_FIELD_TICK + event_index * FIELD_STEP_TICKS;
        const uint64_t event_tick = field_tick + SET_OFFSET_TICKS;
        const uint64_t poll_tick = field_tick + POLL_OFFSET_TICKS;
        const uint64_t next_field_tick = field_tick + FIELD_STEP_TICKS;
        if (advance_to(state, event_tick, total_limit) != ADVANCE_REACHED ||
            !set_event(state, event_index, event_tick) ||
            advance_to(state, poll_tick, total_limit) != ADVANCE_REACHED ||
            !sample_count(state, event_index) ||
            advance_to(state, poll_tick + SERVICE_WINDOW_TICKS, total_limit) != ADVANCE_REACHED ||
            !sample_count(state, event_index + 1u) ||
            advance_to(state, next_field_tick, total_limit) != ADVANCE_REACHED ||
            !observe_checkpoint(state, event_index + 1u)) return GAME_REPLAY_EXPECTED_MISMATCH;
    }
    if (state->result->retired != TOTAL_RETIRED || state->audio_cursor.serial != PCM_FRAMES) {
        failf(state->result, "final replay work or PCM cursor differs");
        return GAME_REPLAY_FAILURE;
    }
    return GAME_REPLAY_PASS;
}

static int same_registers(const gc_registers *left, const gc_registers *right) {
    for (size_t index = 0; index < 32u; ++index)
        if (left->gpr[index] != right->gpr[index]) return 0;
    return left->cr == right->cr && left->pc == right->pc;
}

static int same_control_registers(const gc_control_registers *left, const gc_control_registers *right) {
    return left->lr == right->lr;
}

static int same_count_registers(const gc_count_registers *left, const gc_count_registers *right) {
    return left->ctr == right->ctr;
}

static int same_audio_info(const gc_audio_info *left, const gc_audio_info *right) {
    return left->struct_size == right->struct_size && left->capacity_frames == right->capacity_frames &&
           left->generation == right->generation && left->oldest_serial == right->oldest_serial &&
           left->end_serial == right->end_serial && left->refused_blocks == right->refused_blocks;
}

static int same_pad_output(const gc_pad_output *left, const gc_pad_output *right) {
    return left->struct_size == right->struct_size && left->motor == right->motor &&
           left->generation == right->generation && left->reserved == right->reserved &&
           left->change_tick == right->change_tick;
}

static int same_video_info(const gc_video_info *left, const gc_video_info *right) {
    return left->struct_size == right->struct_size && left->flags == right->flags &&
           left->format == right->format && left->width == right->width && left->height == right->height &&
           left->stride_bytes == right->stride_bytes && left->required_bytes == right->required_bytes &&
           left->parity == right->parity && left->field_serial == right->field_serial &&
           left->latch_tick == right->latch_tick;
}

static int memory_matches(gc_machine *machine, uint32_t ram_base, const uint8_t *snapshot, size_t ram_size) {
    uint8_t current[4096];
    for (size_t offset = 0; offset < ram_size;) {
        size_t count = ram_size - offset;
        if (count > sizeof(current)) count = sizeof(current);
        if (gc_read_memory(machine, ram_base + (uint32_t)offset, current, count) != GC_OK ||
            memcmp(current, snapshot + offset, count) != 0) return 0;
        offset += count;
    }
    return 1;
}

static int malformed_case(replay_state *state) {
    if (!create_machine(state)) return 0;
    gc_profile_info profile, after_profile;
    gc_registers before_registers, after_registers;
    gc_control_registers before_control, after_control;
    gc_count_registers before_count, after_count;
    gc_guest_time before_time, after_time;
    gc_audio_info before_audio, after_audio;
    gc_video_info before_video, after_video;
    gc_pad_output before_pads[GC_PAD_PORTS], after_pad;
    if (gc_query_profile(state->machine, &profile) != GC_OK || profile.id != GC_PROFILE_HOMEBREW_AUDIO ||
        profile.ram_base != GC_HOMEBREW_RAM_BASE || profile.ram_size != GC_HOMEBREW_RAM_SIZE ||
        gc_read_registers(state->machine, &before_registers) != GC_OK ||
        gc_read_control_registers(state->machine, &before_control) != GC_OK ||
        gc_read_count_registers(state->machine, &before_count) != GC_OK ||
        !read_time(state->machine, &before_time)) {
        failf(state->result, "malformed ELF baseline public state unavailable");
        return 0;
    }
    uint8_t *before_ram = malloc((size_t)profile.ram_size);
    if (before_ram == NULL || gc_read_memory(state->machine, profile.ram_base, before_ram, profile.ram_size) != GC_OK) {
        free(before_ram);
        failf(state->result, "malformed ELF baseline RAM snapshot failed");
        return 0;
    }
    memset(&before_audio, 0, sizeof(before_audio));
    before_audio.struct_size = (uint32_t)sizeof(before_audio);
    memset(&before_video, 0xa5, sizeof(before_video));
    before_video.struct_size = (uint32_t)sizeof(before_video);
    if (gc_query_audio(state->machine, &before_audio) != GC_OK ||
        gc_query_video(state->machine, &before_video) != GC_NO_FRAME) {
        free(before_ram);
        failf(state->result, "malformed ELF baseline output inspection failed");
        return 0;
    }
    for (uint32_t port = 0; port < GC_PAD_PORTS; ++port) {
        memset(&before_pads[port], 0, sizeof(before_pads[port]));
        before_pads[port].struct_size = (uint32_t)sizeof(before_pads[port]);
        if (gc_read_pad_output(state->machine, port, &before_pads[port]) != GC_OK) {
            free(before_ram);
            failf(state->result, "malformed ELF baseline pad output unavailable");
            return 0;
        }
    }
    ++state->result->checks;
    gc_machine *sentinel = state->machine;
    const gc_create_options options = {sizeof(options), 0u, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_ELF};
    if (gc_create_homebrew_ex(&options, state->elf, 51u, &sentinel) != GC_MALFORMED_CONTENT ||
        sentinel != state->machine) {
        free(before_ram);
        failf(state->result, "malformed ELF constructor refusal changed caller output");
        return 0;
    }
    ++state->result->checks;
    memset(&after_video, 0xa5, sizeof(after_video));
    after_video.struct_size = (uint32_t)sizeof(after_video);
    memset(&after_audio, 0, sizeof(after_audio));
    after_audio.struct_size = (uint32_t)sizeof(after_audio);
    if (gc_load_homebrew(state->machine, GC_CONTENT_ELF, state->elf, 51u) != GC_MALFORMED_CONTENT ||
        gc_read_registers(state->machine, &after_registers) != GC_OK ||
        !same_registers(&before_registers, &after_registers) ||
        gc_read_control_registers(state->machine, &after_control) != GC_OK ||
        !same_control_registers(&before_control, &after_control) ||
        gc_read_count_registers(state->machine, &after_count) != GC_OK ||
        !same_count_registers(&before_count, &after_count) ||
        !read_time(state->machine, &after_time) || !same_time(&before_time, &after_time) ||
        !memory_matches(state->machine, profile.ram_base, before_ram, profile.ram_size) ||
        gc_query_audio(state->machine, &after_audio) != GC_OK || !same_audio_info(&before_audio, &after_audio) ||
        gc_query_video(state->machine, &after_video) != GC_NO_FRAME ||
        !same_video_info(&before_video, &after_video)) {
        free(before_ram);
        failf(state->result, "malformed replacement changed live state or reset image");
        return 0;
    }
    for (uint32_t port = 0; port < GC_PAD_PORTS; ++port) {
        memset(&after_pad, 0, sizeof(after_pad));
        after_pad.struct_size = (uint32_t)sizeof(after_pad);
        if (gc_read_pad_output(state->machine, port, &after_pad) != GC_OK ||
            !same_pad_output(&before_pads[port], &after_pad)) {
            free(before_ram);
            failf(state->result, "malformed replacement changed rumble port %" PRIu32, port);
            return 0;
        }
    }
    ++state->result->checks;
    memset(&after_audio, 0, sizeof(after_audio));
    after_audio.struct_size = (uint32_t)sizeof(after_audio);
    memset(&after_video, 0xa5, sizeof(after_video));
    after_video.struct_size = (uint32_t)sizeof(after_video);
    if (gc_reset(state->machine) != GC_OK || !memory_matches(state->machine, profile.ram_base, before_ram, profile.ram_size) ||
        gc_query_profile(state->machine, &after_profile) != GC_OK || after_profile.id != profile.id ||
        after_profile.name == NULL || strcmp(after_profile.name, profile.name) != 0 ||
        after_profile.ram_base != profile.ram_base || after_profile.ram_size != profile.ram_size ||
        gc_read_registers(state->machine, &after_registers) != GC_OK ||
        !same_registers(&before_registers, &after_registers) ||
        gc_read_control_registers(state->machine, &after_control) != GC_OK ||
        !same_control_registers(&before_control, &after_control) ||
        gc_read_count_registers(state->machine, &after_count) != GC_OK ||
        !same_count_registers(&before_count, &after_count) ||
        !read_time(state->machine, &after_time) || after_time.ticks != 0u ||
        gc_query_audio(state->machine, &after_audio) != GC_OK || after_audio.struct_size != sizeof(after_audio) ||
        after_audio.capacity_frames != before_audio.capacity_frames || after_audio.generation != before_audio.generation + 1u ||
        after_audio.oldest_serial != 0u || after_audio.end_serial != 0u || after_audio.refused_blocks != 0u ||
        gc_query_video(state->machine, &after_video) != GC_NO_FRAME ||
        !same_video_info(&before_video, &after_video)) {
        free(before_ram);
        failf(state->result, "malformed replacement did not preserve a usable reset image");
        return 0;
    }
    for (uint32_t port = 0; port < GC_PAD_PORTS; ++port) {
        memset(&after_pad, 0, sizeof(after_pad));
        after_pad.struct_size = (uint32_t)sizeof(after_pad);
        if (gc_read_pad_output(state->machine, port, &after_pad) != GC_OK || after_pad.motor != GC_PAD_MOTOR_STOP ||
            after_pad.generation != 0u || after_pad.reserved != 0u || after_pad.change_tick != 0u) {
            free(before_ram);
            failf(state->result, "reset rumble port %" PRIu32 " differs", port);
            return 0;
        }
    }
    free(before_ram);
    state->result->checks += 6u;
    return 1;
}

static int no_progress_case(replay_state *state) {
    if (!create_machine(state)) return 0;
    gc_guest_time before, after;
    gc_progress progress;
    if (!read_time(state->machine, &before)) {
        failf(state->result, "zero-budget baseline time unavailable");
        return 0;
    }
    memset(&progress, 0, sizeof(progress));
    if (gc_advance(state->machine, 0u, &progress) != GC_OK || progress.retired != 0u ||
        progress.stop != GC_BUDGET_EXHAUSTED || !read_time(state->machine, &after) ||
        !same_time(&before, &after)) {
        failf(state->result, "zero-budget API response changed state or returned the wrong stop");
        return 0;
    }
    ++state->result->checks;
    if (progress_valid(state, 0u, &progress, before.ticks, after.ticks)) {
        failf(state->result, "progress guard accepted a zero-budget advance");
        return 0;
    }
    ++state->result->checks;
    return 1;
}

static int refusals_case(replay_state *state) {
    if (!create_machine(state) || advance_to(state, FIRST_FIELD_TICK, TOTAL_RETIRED) != ADVANCE_REACHED)
        return 0;
    gc_guest_time before;
    if (!read_time(state->machine, &before)) {
        failf(state->result, "refusal baseline time unavailable");
        return 0;
    }

    uint8_t pixels[FIELD_BYTES - 1u];
    memset(pixels, 0xa5, sizeof(pixels));
    gc_video_info video;
    memset(&video, 0, sizeof(video));
    video.struct_size = (uint32_t)sizeof(video);
    if (gc_read_video(state->machine, &video, pixels, sizeof(pixels)) != GC_BUFFER_TOO_SMALL ||
        video.struct_size != sizeof(video) || video.flags != 0u || video.format != GC_VIDEO_YUYV422 ||
        video.width != 32u || video.height != 12u || video.stride_bytes != 64u ||
        video.required_bytes != FIELD_BYTES || video.parity != 0u || video.field_serial != 1u ||
        video.latch_tick != FIRST_FIELD_TICK) {
        failf(state->result, "short-video refusal status or metadata differs");
        return 0;
    }
    for (size_t index = 0; index < sizeof(pixels); ++index) {
        if (pixels[index] != 0xa5u) {
            failf(state->result, "short-video refusal modified pixel byte %zu", index);
            return 0;
        }
    }
    ++state->result->checks;
    if (!unchanged_time(state, &before, "short video refusal")) return 0;

    gc_audio_read_info audio_read;
    memset(&audio_read, 0xa5, sizeof(audio_read));
    audio_read.struct_size = (uint32_t)sizeof(audio_read);
    const gc_audio_read_info audio_before = audio_read;
    int16_t samples[2] = {(int16_t)0x5a5a, (int16_t)0x6b6b};
    const int16_t samples_before[2] = {samples[0], samples[1]};
    const gc_audio_cursor stale_cursor = {2u, 0u};
    if (gc_read_audio(state->machine, stale_cursor, &audio_read, samples, 1u) != GC_INVALID_ARGUMENT ||
        audio_read.struct_size != audio_before.struct_size || audio_read.frames_read != audio_before.frames_read ||
        audio_read.source_kind != audio_before.source_kind || audio_read.rate_numerator != audio_before.rate_numerator ||
        audio_read.ticks_per_frame != audio_before.ticks_per_frame || audio_read.reserved != audio_before.reserved ||
        audio_read.first_frame_serial != audio_before.first_frame_serial ||
        audio_read.first_frame_tick != audio_before.first_frame_tick || audio_read.next_serial != audio_before.next_serial ||
        audio_read.lost_frames != audio_before.lost_frames || samples[0] != samples_before[0] ||
        samples[1] != samples_before[1]) {
        failf(state->result, "stale audio cursor refusal status or outputs differ");
        return 0;
    }
    ++state->result->checks;
    if (!unchanged_time(state, &before, "stale audio refusal")) return 0;

    gc_pad_output rumble;
    memset(&rumble, 0xa5, sizeof(rumble));
    rumble.struct_size = (uint32_t)sizeof(rumble);
    const gc_pad_output rumble_before = rumble;
    if (gc_read_pad_output(state->machine, GC_PAD_PORTS, &rumble) != GC_INVALID_ARGUMENT ||
        rumble.struct_size != rumble_before.struct_size || rumble.motor != rumble_before.motor ||
        rumble.generation != rumble_before.generation || rumble.reserved != rumble_before.reserved ||
        rumble.change_tick != rumble_before.change_tick) {
        failf(state->result, "out-of-range rumble refusal status or output differs");
        return 0;
    }
    ++state->result->checks;
    if (!unchanged_time(state, &before, "rumble refusal") ||
        state->result->retired != FIRST_FIELD_TICK / TICKS_PER_RETIRED) {
        failf(state->result, "live refusal path changed time or retired unexpected work");
        return 0;
    }
    return 1;
}

game_replay_status game_replay_execute(const uint8_t *elf, size_t elf_size,
                                       const uint8_t *expectations, size_t expectations_size,
                                       game_replay_mode mode, uint8_t *observed,
                                       size_t observed_capacity, size_t *observed_size,
                                       game_replay_result *result) {
    if (result == NULL) return GAME_REPLAY_BAD_INPUT;
    memset(result, 0, sizeof(*result));
    if (observed_size != NULL) *observed_size = 0u;
    if (elf == NULL || elf_size != GAME_REPLAY_ELF_SIZE || expectations == NULL ||
        expectations_size != GAME_REPLAY_EXPECTATIONS_SIZE || observed == NULL ||
        observed_capacity < GAME_REPLAY_OBSERVATION_SIZE || observed_size == NULL ||
        (unsigned)mode > GAME_REPLAY_REFUSALS) {
        failf(result, "invalid replay buffers or mode");
        return GAME_REPLAY_BAD_INPUT;
    }
    if (!elf_layout_valid(elf, elf_size)) {
        failf(result, "malformed ELF layout");
        return GAME_REPLAY_BAD_INPUT;
    }
    char expectation_reason[64] = {0};
    if (!expectations_valid(expectations, expectations_size, expectation_reason, sizeof(expectation_reason))) {
        failf(result, "malformed expectation transport: %s", expectation_reason);
        return GAME_REPLAY_BAD_INPUT;
    }
    memset(observed, 0, GAME_REPLAY_OBSERVATION_SIZE);
    replay_state state;
    memset(&state, 0, sizeof(state));
    state.elf = elf;
    state.expectations = expectations;
    state.observed = observed;
    state.mode = mode;
    state.result = result;

    game_replay_status status;
    if (mode == GAME_REPLAY_MALFORMED_ELF) {
        status = malformed_case(&state) ? GAME_REPLAY_PASS : GAME_REPLAY_FAILURE;
    } else if (mode == GAME_REPLAY_NO_PROGRESS) {
        status = no_progress_case(&state) ? GAME_REPLAY_PASS : GAME_REPLAY_FAILURE;
    } else if (mode == GAME_REPLAY_REFUSALS) {
        status = refusals_case(&state) ? GAME_REPLAY_PASS : GAME_REPLAY_FAILURE;
    } else {
        const uint64_t limit = mode == GAME_REPLAY_SHORT_BUDGET ? 1u : TOTAL_RETIRED;
        status = run_full(&state, limit);
        if (status == GAME_REPLAY_EXPECTED_MISMATCH && mode == GAME_REPLAY_FULL)
            status = GAME_REPLAY_FAILURE;
    }
    gc_destroy(state.machine);
    if (status == GAME_REPLAY_PASS && mode == GAME_REPLAY_FULL) *observed_size = GAME_REPLAY_OBSERVATION_SIZE;
    return status;
}
