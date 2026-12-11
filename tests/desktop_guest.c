/* Replay the frozen desktop tape using only the public API. */
#include "gamecubicle/gamecubicle.h"
#include "desktop_expectations.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct replay {
    gc_machine *machine;
    uint64_t tick;
    uint64_t retired;
    uint32_t partition;
    gc_audio_cursor cursor;
    uint64_t cue_tick;
    unsigned cue_frames;
    uint32_t max_field_work;
} replay;

static int fail(const replay *r, const char *check) {
    fprintf(stderr, "desktop_%s tick=%llu\n", check, (unsigned long long)r->tick);
    return 0;
}

static int advance(replay *r, uint64_t target) {
    if (target < r->tick || (target - r->tick) % 3) return fail(r, "clock_target");
    while (r->tick < target) {
        uint64_t left = (target - r->tick) / 3;
        uint32_t count = left < r->partition ? (uint32_t)left : r->partition;
        gc_progress progress;
        if (gc_advance(r->machine, count, &progress) != GC_OK) return fail(r, "advance");
        if (progress.stop != GC_BUDGET_EXHAUSTED || progress.retired != count) {
            fprintf(stderr, "pc=%08x instruction=%08x stop=%u retired=%u\n",
                    progress.pc, progress.instruction, (unsigned)progress.stop, progress.retired);
            r->tick += (uint64_t)progress.retired * 3;
            return fail(r, "guest_stop");
        }
        r->tick += (uint64_t)count * 3;
        r->retired += count;
    }
    return 1;
}

static uint32_t word(const unsigned char *bytes) {
    return (uint32_t)bytes[0] << 24 | (uint32_t)bytes[1] << 16 |
           (uint32_t)bytes[2] << 8 | bytes[3];
}

static int field_work(replay *r, unsigned field, uint64_t boundary) {
    const uint64_t limit = boundary + STATE_SLACK;
    while (r->tick < limit) {
        const uint64_t probe = r->tick + 64 * 3;
        if (!advance(r, probe < limit ? probe : limit)) return 0;
        unsigned char mailbox[8];
        if (gc_read_memory(r->machine, 0x80011400u, mailbox, sizeof mailbox) != GC_OK)
            return fail(r, "field_work_mailbox");
        if (word(mailbox) == 0x47434450u && word(mailbox + 4) == field) {
            const uint32_t work = (uint32_t)((r->tick - boundary) / 3);
            if (work > r->max_field_work) r->max_field_work = work;
            return 1;
        }
    }
    return fail(r, "field_work_budget");
}

static int check_state(const replay *r, const unsigned *state) {
    unsigned char mailbox[32];
    if (gc_read_memory(r->machine, 0x80011400u, mailbox, sizeof mailbox) != GC_OK ||
        word(mailbox) != 0x47434450u) return fail(r, "mailbox_identity");
    for (unsigned n = 0; n < 7; ++n) {
        uint32_t observed = word(mailbox + 4 * (n + 1));
        if (observed != state[n]) {
            fprintf(stderr, "field=%u column=%u expected=%u actual=%u\n",
                    state[0], n, state[n], observed);
            return fail(r, "state");
        }
    }
    return 1;
}

static unsigned expected_luma(const unsigned *state, unsigned x, unsigned y) {
    if (x / 2 == state[2] && y == state[3]) return BALL_LUMA;
    if (y == 10 && x / 2 >= state[1] - 1 && x / 2 <= state[1] + 1) return PADDLE_LUMA;
    if (y == 1 && (x % 4) < 2 && x / 4 > 0 && x / 4 <= state[4] && x / 4 <= 3)
        return SCORE_LUMA;
    if (x < 2 || x >= WIDTH - 2 || y == 0 || y == HEIGHT - 1) return BORDER_LUMA;
    return BACKGROUND_LUMA;
}

static int check_video(const replay *r, const unsigned *state) {
    unsigned char picture[HEIGHT * STRIDE];
    gc_video_info info = {.struct_size = sizeof info};
    if (gc_read_video(r->machine, &info, picture, sizeof picture) != GC_OK)
        return fail(r, "video_read");
    unsigned field = state[0] + 1;
    if (info.flags || info.format != GC_VIDEO_YUYV422 || info.width != WIDTH ||
        info.height != HEIGHT || info.stride_bytes != STRIDE || info.required_bytes != sizeof picture ||
        info.field_serial != field || info.parity != (field - 1) % 2 ||
        info.latch_tick != (uint64_t)field * TICKS_PER_FIELD) return fail(r, "video_metadata");
    for (unsigned y = 0; y < HEIGHT; ++y) {
        for (unsigned x = 0; x < WIDTH; ++x) {
            unsigned offset = y * STRIDE + 2 * x;
            if (picture[offset] != expected_luma(state, x, y) || picture[offset + 1] != CHROMA)
                return fail(r, "pixels");
        }
    }
    return 1;
}

static int drain_audio(replay *r) {
    gc_audio_info ring = {.struct_size = sizeof ring};
    if (gc_query_audio(r->machine, &ring) != GC_OK || ring.refused_blocks ||
        r->cursor.serial < ring.oldest_serial) return fail(r, "audio_ring");
    if (!r->cursor.generation) r->cursor.generation = ring.generation;
    if (r->cursor.generation != ring.generation) return fail(r, "audio_generation");
    while (r->cursor.serial < ring.end_serial) {
        int16_t pcm[512];
        gc_audio_read_info info = {.struct_size = sizeof info};
        if (gc_read_audio(r->machine, r->cursor, &info, pcm, 256) != GC_OK ||
            !info.frames_read || info.frames_read > 256 || info.lost_frames ||
            info.first_frame_serial != r->cursor.serial ||
            info.next_serial != r->cursor.serial + info.frames_read ||
            info.rate_numerator != 486000000 || info.ticks_per_frame != PCM_PERIOD)
            return fail(r, "audio_metadata");
        if (info.source_kind != GC_AUDIO_SOURCE_PCM && info.source_kind != GC_AUDIO_SOURCE_DISABLED)
            return fail(r, "audio_source");
        for (unsigned frame = 0; frame < info.frames_read; ++frame) {
            int expected = 0;
            if (info.source_kind == GC_AUDIO_SOURCE_PCM) {
                uint64_t tick = info.first_frame_tick + (uint64_t)frame * PCM_PERIOD;
                if (!r->cue_frames) {
                    const uint64_t collision = (uint64_t)CUE_FIELD * TICKS_PER_FIELD;
                    if (tick <= collision || tick > collision + STATE_SLACK + PCM_PERIOD)
                        return fail(r, "cue_window");
                    r->cue_tick = tick;
                }
                if (r->cue_frames >= CUE_FRAMES ||
                    tick != r->cue_tick + (uint64_t)r->cue_frames * PCM_PERIOD)
                    return fail(r, "cue_continuity");
                unsigned phase = r->cue_frames % WAVE_PERIOD;
                unsigned rise = phase <= WAVE_PERIOD / 2 ? phase : WAVE_PERIOD - phase;
                expected = ((int)rise - WAVE_PERIOD / 4) * WAVE_STEP;
                ++r->cue_frames;
            } else if (r->cue_frames && r->cue_frames != CUE_FRAMES) {
                return fail(r, "short_cue");
            }
            if (pcm[2 * frame] != expected || pcm[2 * frame + 1] != expected)
                return fail(r, "pcm_sample");
        }
        r->cursor.serial = info.next_serial;
    }
    return 1;
}

static int run(const unsigned char *dol, size_t size, uint32_t partition, uint64_t *cue_tick) {
    replay r = {.partition = partition};
    const gc_create_options options = {
        .struct_size = sizeof options, .profile = GC_PROFILE_HOMEBREW_GX_AUDIO, .format = GC_CONTENT_DOL
    };
    if (gc_create_homebrew_ex(&options, dol, size, &r.machine) != GC_OK)
        return fail(&r, "dol_admission");
    unsigned input = 0;
    unsigned checkpoint = 0;
    int ok = 1;
    for (unsigned field = 0; ok && field <= END_FIELD; ++field) {
        const uint64_t boundary = (uint64_t)field * TICKS_PER_FIELD;
        ok = advance(&r, boundary);
        if (ok && checkpoint && states[checkpoint - 1][0] + 1 == field)
            ok = check_video(&r, states[checkpoint - 1]);
        if (ok && input < sizeof tape / sizeof *tape && tape[input][0] == field) {
            const gc_pad_port pad = {
                .struct_size = sizeof pad, .device = GC_PAD_STANDARD, .buttons = tape[input][1]
            };
            ok = gc_set_pad_port(r.machine, 0, &pad) == GC_OK || fail(&r, "pad");
            ++input;
        }
        if (ok && field) ok = field_work(&r, field, boundary);
        if (ok) ok = advance(&r, boundary + STATE_SLACK);
        if (ok && checkpoint < sizeof states / sizeof *states && states[checkpoint][0] == field)
            ok = check_state(&r, states[checkpoint++]);
        if (ok) ok = drain_audio(&r);
    }
    if (ok && r.cue_frames != CUE_FRAMES) ok = fail(&r, "cue_frame_count");
    if (ok && (input != sizeof tape / sizeof *tape || checkpoint != sizeof states / sizeof *states))
        ok = fail(&r, "harness_tape_coverage");
    if (ok) {
        gc_guest_time guest_time = {.struct_size = sizeof guest_time};
        if (gc_read_guest_time(r.machine, &guest_time) != GC_OK || guest_time.ticks != r.tick ||
            guest_time.ticks_per_retired != 3) ok = fail(&r, "clock_model");
    }
    if (ok) {
        *cue_tick = r.cue_tick;
        printf("desktop_guest_pass partition=%u fields=%u retired=%llu cue_frames=%u cue_tick=%llu "
               "field_work_upper_bound=%u field_work_budget=%u\n",
               partition, END_FIELD, (unsigned long long)r.retired, r.cue_frames,
               (unsigned long long)r.cue_tick, r.max_field_work, STATE_SLACK / 3);
    }
    gc_destroy(r.machine);
    return ok;
}

int main(int argc, char **argv) {
    unsigned char dol[64 * 1024];
    if (argc != 2) {
        fputs("usage: desktop_guest EXACT_DOL\n", stderr);
        return EXIT_FAILURE;
    }
    FILE *file = fopen(argv[1], "rb");
    if (!file) {
        perror("desktop_dol_open");
        return EXIT_FAILURE;
    }
    size_t size = fread(dol, 1, sizeof dol, file);
    int valid = feof(file) && !ferror(file);
    if (fclose(file) != 0 || !valid) {
        fputs("desktop_dol_read\n", stderr);
        return EXIT_FAILURE;
    }
    uint64_t cue_tick_full, cue_tick_short;
    if (!run(dol, size, GC_MAX_BUDGET, &cue_tick_full) ||
        !run(dol, size, 997, &cue_tick_short)) return EXIT_FAILURE;
    if (cue_tick_full != cue_tick_short) {
        fputs("desktop_partition_cue_timestamp\n", stderr);
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
