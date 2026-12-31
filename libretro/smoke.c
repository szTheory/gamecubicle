/* Tests the Linux shared library through the same public callbacks as RetroArch. */
#include <libretro.h>

#include <inttypes.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    WIDTH = 32, HEIGHT = 12, WIDTH_2048 = 128, HEIGHT_2048 = 128,
    WIDTH_ANARCH = 320, HEIGHT_ANARCH = 240,
    CUE = 4800, FRAMES = 103, DOL_CAPACITY = 256 * 1024,
    ANARCH_ROWS = 4096, /* per segment of the table */
    TABLE_LINE = 256,
    ALIGN_BOUND = 600, /* retro_run calls within which the first changed picture must appear */
    /* The run that shows row j gets the pad of tape entry j + PAD_OFFSET: the guest reads its pad right after a
     * present, for the frame after the next. Measured; no other value from 1 to 3 gives the table's pictures. */
    PAD_OFFSET = 2,
    /* The coverage entry whose A the wrong-tape control flips: a frame of play on level 0 where A is not held. */
    PLANTED_ENTRY = 87,
    STICK_DEAD = 40, /* counts the game ignores on each axis of the main stick, games/anarch/anarch.c */
    /* The coverage row after whose second field the state is saved. It is in level play: column 4 of
     * fixtures/anarch/expected.tsv, the game state, reads 1 from row 74 past the rows resumed here. */
    SAVE_ROW = 200,
    RESUME_ROWS = 60,
    DIVERGE_BOUND = 60 /* retro_run calls with other input within which the picture must leave the table */
};

static unsigned frame_index, video_frames, pad_polls, cue_samples, audio_batches;
static unsigned route_buttons, described_buttons, described_axes, descriptor_updates;
static unsigned cpu_buttons;
static unsigned video_width = WIDTH, video_height = HEIGHT;
static bool refuse_video, interrupted, route_active, cpu_active, anarch_active, wrong_tape;
static uint32_t frame[WIDTH_ANARCH * HEIGHT_ANARCH];
static bool partial_batch = true;
/* FNV-1a 64 over the shape and every pixel of each frame a title's checks deliver, to compare two builds of the core. */
static uint64_t title_fnv;
static unsigned title_frames;

enum {
    LEFT = 1u << RETRO_DEVICE_ID_JOYPAD_LEFT,
    RIGHT = 1u << RETRO_DEVICE_ID_JOYPAD_RIGHT,
    UP = 1u << RETRO_DEVICE_ID_JOYPAD_UP,
    DOWN = 1u << RETRO_DEVICE_ID_JOYPAD_DOWN,
    RESTART = 1u << RETRO_DEVICE_ID_JOYPAD_A,
    START = 1u << RETRO_DEVICE_ID_JOYPAD_START,
    PADDLE_CONTROLS = LEFT | RIGHT | RESTART | START,
    ROUTE_CONTROLS = PADDLE_CONTROLS | UP | DOWN,
    /* 2048 takes directions only: the guest masks every other button off. */
    CPU_CONTROLS = LEFT | RIGHT | UP | DOWN
};

struct route_step {
    unsigned buttons, x, y;
};

/* The full tape from fixtures/game-2048/tape.json: hold each direction for one frame,
 * release it for one frame, and compare only the settled (released) frame.  The first
 * event is the tape's right; the wrong-tape control replaces it with left, which the
 * derivation proves draws a different settled board at the first checkpoint. */
struct game_2048_step {
    unsigned buttons;
    bool settled;
    const char *checkpoint;
};

static const struct game_2048_step game_2048_steps[] = {
    {0, true, "initial"},
    {RIGHT, false, NULL}, {0, true, "move_1"},
    {RIGHT, false, NULL}, {0, true, "move_2"},
    {DOWN, false, NULL}, {0, true, "move_3"},
    {LEFT, false, NULL}, {0, true, "move_4"},
    {UP, false, NULL}, {0, true, "move_5"},
    {DOWN, false, NULL}, {0, true, "move_6"},
};

/* FNV-1a 64 over the 16,384 low grey bytes of each settled frame, copied from the
 * frozen fixtures/game-2048/oracle.json. */
static const struct {
    const char *name;
    uint64_t digest;
} game_2048_digests[] = {
    {"initial", UINT64_C(0x437e5cf65262abe5)},
    {"move_1", UINT64_C(0x681d6cb81410f145)},
    {"move_2", UINT64_C(0x681d6cb81410f145)},
    {"move_3", UINT64_C(0x73fdec15c1629e35)},
    {"move_4", UINT64_C(0x9cc803c3be6e5f75)},
    {"move_5", UINT64_C(0xf5c2b774c0f584e5)},
    {"move_6", UINT64_C(0x4a0034106af2efe9)},
};

#define WRONG_TAPE_FIRST LEFT

/* The independent board and tapes are frozen in tests/route_guest.c. */
static const char board[6][9] = {
    "########", "#S...#.#", "#.#....#", "#...#..#", "#.#...G#", "########"
};
static const struct route_step ready = {0, 1, 1};
static const struct route_step upper[] = {
    {LEFT, 1, 1}, {0, 1, 1}, {RIGHT, 2, 1}, {RIGHT, 2, 1},
    {0, 2, 1}, {RIGHT, 3, 1}, {0, 3, 1}, {RIGHT, 4, 1},
    {0, 4, 1}, {DOWN, 4, 2}, {0, 4, 2}, {RIGHT, 5, 2},
    {0, 5, 2}, {RIGHT, 6, 2}, {0, 6, 2}, {DOWN, 6, 3},
    {0, 6, 3}, {DOWN, 6, 4}, {0, 6, 4}, {LEFT, 6, 4},
    {RESTART | UP, 1, 1}, {RESTART, 1, 1}
};
static const struct route_step lower[] = {
    {DOWN, 1, 2}, {0, 1, 2}, {UP | DOWN, 1, 2}, {UP, 1, 2},
    {0, 1, 2}, {UP, 1, 1}, {0, 1, 1}, {DOWN, 1, 2},
    {0, 1, 2}, {DOWN, 1, 3}, {0, 1, 3}, {RIGHT, 2, 3},
    {0, 2, 3}, {RIGHT, 3, 3}, {0, 3, 3}, {DOWN, 3, 4},
    {0, 3, 4}, {RIGHT, 4, 4}, {0, 4, 4}, {RIGHT, 5, 4},
    {0, 5, 4}, {RIGHT, 6, 4}
};

static void require(bool yes, const char *reason) {
    if (!yes) {
        fprintf(stderr, "libretro_smoke:%s frame=%u\n", reason, frame_index);
        exit(EXIT_FAILURE);
    }
}

static void log_event(enum retro_log_level level, const char *fmt, ...) {
    (void)fmt;
    if (level == RETRO_LOG_ERROR) interrupted = true;
}

static bool environment(unsigned command, void *value) {
    switch (command) {
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
        return !refuse_video && *(const enum retro_pixel_format *)value == RETRO_PIXEL_FORMAT_XRGB8888;
    case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
        ((struct retro_log_callback *)value)->log = log_event;
        return true;
    case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS: {
        const struct retro_input_descriptor *descriptors = value;
        ++descriptor_updates;
        described_buttons = 0;
        described_axes = 0;
        for (const struct retro_input_descriptor *d = descriptors; d->description; ++d) {
            /* Only the Anarch title takes a stick. */
            const bool axis = anarch_active && d->device == RETRO_DEVICE_ANALOG &&
                              d->index == RETRO_DEVICE_INDEX_ANALOG_LEFT && d->id <= RETRO_DEVICE_ID_ANALOG_Y;
            require(d->port == 0 && (axis || (d->device == RETRO_DEVICE_JOYPAD && d->index == 0 && d->id < 16)),
                    "descriptor_port");
            unsigned *described = axis ? &described_axes : &described_buttons;
            require(*d->description && !(*described & (1u << d->id)), "descriptor_label");
            *described |= 1u << d->id;
        }
        return true;
    }
    case RETRO_ENVIRONMENT_SET_GEOMETRY:
        require(false, "unexpected_dynamic_geometry");
        return false;
    default:
        return false;
    }
}

static void title_mix(uint64_t value) { title_fnv = (title_fnv ^ value) * UINT64_C(0x100000001b3); }

static void title_begin(void) {
    title_fnv = UINT64_C(0xcbf29ce484222325);
    title_frames = 0;
}

static void title_end(const char *name) {
    printf("libretro_title_digest title=%s frames=%u fnv=%016" PRIx64 "\n", name, title_frames, title_fnv);
}

static void video(const void *pixels, unsigned width, unsigned height, size_t pitch) {
    require(pixels && width == video_width && height == video_height &&
            pitch == video_width * sizeof(uint32_t), "video_shape");
    memcpy(frame, pixels, (size_t)width * height * sizeof(uint32_t));
    ++video_frames;
    title_mix(width);
    title_mix(height);
    for (size_t n = 0; n < (size_t)width * height; ++n) title_mix(frame[n]);
    ++title_frames;
}

static size_t audio(const int16_t *pcm, size_t count) {
    require(!route_active, "route_audio");
    ++audio_batches;
    require(pcm && count > 0 && count <= 256, "audio_block");
    if (partial_batch && count > 1) {
        partial_batch = false;
        count /= 2;
    }
    for (size_t i = 0; i < count; ++i) {
        int expected = 0;
        if (cue_samples < CUE && (cue_samples || pcm[2 * i] == -7680)) {
            unsigned phase = cue_samples % 96;
            unsigned rise = phase <= 48 ? phase : 96 - phase;
            expected = ((int)rise - 24) * 320;
            ++cue_samples;
        }
        require(pcm[2 * i] == expected && pcm[2 * i + 1] == expected, "audio_samples");
    }
    return count;
}

/* One row of fixtures/anarch/xrgb.tsv: the pad of a tape frame and the digest the host build expects of its picture. */
struct anarch_row {
    uint64_t digest;
    unsigned buttons, x, y;
};

static struct anarch_segment {
    const char *name;
    unsigned count;
    struct anarch_row rows[ANARCH_ROWS];
} anarch_segments[] = {{.name = "coverage"}, {.name = "controls"}};

/* The replay under way: which segment, the retro_run being made, and once known the run of row 0's first field. */
static const struct anarch_segment *anarch_replay;
static unsigned anarch_run, anarch_first_run;
static bool anarch_aligned;
/* Drive every axis that the game counts to the libretro extreme instead: the pictures must not change. */
static bool full_stick;
/* When set, the frontend holds this instead of the tape. */
static const struct anarch_row *held;

/* The pad of this run: entry 0 until the alignment is known and before row 0, then the entry of the frame on screen
 * plus PAD_OFFSET, the segment's last one past its end. */
static const struct anarch_row *anarch_pad(void) {
    if (held) return held;
    unsigned n = 0;
    if (anarch_aligned && anarch_run >= anarch_first_run)
        n = (anarch_run - anarch_first_run) / 2 + PAD_OFFSET;
    return &anarch_replay->rows[n < anarch_replay->count ? n : anarch_replay->count - 1];
}

/* Which RetroPad button the frontend holds for each pad bit of a tape entry. */
static const struct {
    unsigned pad, id;
} anarch_wiring[] = {
    {0x0001, RETRO_DEVICE_ID_JOYPAD_LEFT},  {0x0002, RETRO_DEVICE_ID_JOYPAD_RIGHT},
    {0x0004, RETRO_DEVICE_ID_JOYPAD_DOWN},  {0x0008, RETRO_DEVICE_ID_JOYPAD_UP},
    {0x0010, RETRO_DEVICE_ID_JOYPAD_SELECT}, /* Z */
    {0x0020, RETRO_DEVICE_ID_JOYPAD_R},     {0x0040, RETRO_DEVICE_ID_JOYPAD_L},
    {0x0100, RETRO_DEVICE_ID_JOYPAD_A},     {0x0200, RETRO_DEVICE_ID_JOYPAD_B},
    {0x0400, RETRO_DEVICE_ID_JOYPAD_X},     {0x0800, RETRO_DEVICE_ID_JOYPAD_Y},
    {0x1000, RETRO_DEVICE_ID_JOYPAD_START}
};

enum { ANARCH_PAD_BITS = 0x1f7f, ANARCH_BUTTONS = 0xffff & ~((1u << RETRO_DEVICE_ID_JOYPAD_L2) |
       (1u << RETRO_DEVICE_ID_JOYPAD_R2) | (1u << RETRO_DEVICE_ID_JOYPAD_L3) | (1u << RETRO_DEVICE_ID_JOYPAD_R3)) };

/* A tape stick byte as a libretro axis; the Y axis of libretro grows downward. */
static int16_t anarch_axis(unsigned byte, int sign) {
    const int value = sign * ((int)byte - 128) * 256;
    require(value >= INT16_MIN && value <= INT16_MAX, "anarch_stick");
    return (int16_t)value;
}

static int16_t anarch_input(unsigned device, unsigned index, unsigned id) {
    const struct anarch_row *row = anarch_pad();
    if (device == RETRO_DEVICE_JOYPAD) {
        require(index == 0, "input_port");
        for (size_t n = 0; n < sizeof anarch_wiring / sizeof *anarch_wiring; ++n)
            if (anarch_wiring[n].id == id) return (row->buttons & anarch_wiring[n].pad) != 0;
        return 0;
    }
    require(device == RETRO_DEVICE_ANALOG && index == RETRO_DEVICE_INDEX_ANALOG_LEFT &&
            id <= RETRO_DEVICE_ID_ANALOG_Y, "input_port");
    const bool x = id == RETRO_DEVICE_ID_ANALOG_X;
    const unsigned byte = x ? row->x : row->y;
    if (full_stick && (byte > 128 + STICK_DEAD || byte < 128 - STICK_DEAD))
        return (byte > 128) == x ? INT16_MAX : INT16_MIN;
    return anarch_axis(byte, x ? 1 : -1);
}

static void single_audio(int16_t left, int16_t right) {
    (void)left;
    (void)right;
    require(false, "unexpected_single_audio");
}

static void poll(void) { ++pad_polls; }

static int16_t input(unsigned port, unsigned device, unsigned index, unsigned id) {
    require(port == 0, "input_port");
    if (anarch_active) return anarch_input(device, index, id);
    require(device == RETRO_DEVICE_JOYPAD && index == 0, "input_port");
    if (cpu_active) return id < 16 && (cpu_buttons & (1u << id)) != 0;
    if (route_active) return id < 16 && (route_buttons & (1u << id)) != 0;
    if (id == RETRO_DEVICE_ID_JOYPAD_LEFT) return frame_index == 1;
    if (id == RETRO_DEVICE_ID_JOYPAD_START) return frame_index == 2 || frame_index == 75;
    if (id == RETRO_DEVICE_ID_JOYPAD_RIGHT) return frame_index >= 75 && frame_index < 81;
    return 0;
}

static void at(unsigned x, unsigned y, uint32_t rgb, const char *label) {
    require((frame[y * video_width + x] & UINT32_C(0x00ffffff)) == rgb, label);
}

static struct retro_game_info read_game(const char *path, unsigned char dol[DOL_CAPACITY]) {
    FILE *file = fopen(path, "rb");
    require(file != NULL, "content_open");
    size_t length = fread(dol, 1, DOL_CAPACITY, file);
    const bool read_ok = feof(file) && !ferror(file) && length > 0;
    require(fclose(file) == 0 && read_ok, "content_read");
    return (struct retro_game_info){.data = dol, .size = length};
}

static void reject_changed_game(const struct retro_game_info *game, unsigned char *dol) {
    dol[game->size - 1] ^= 1;
    const bool loaded = retro_load_game(game);
    dol[game->size - 1] ^= 1;
    require(!loaded && interrupted, "changed_dol_accepted");
    interrupted = false;
}

static void reject_video_format(const struct retro_game_info *game) {
    refuse_video = true;
    require(!retro_load_game(game) && interrupted, "refused_video_accepted");
    interrupted = false;
    refuse_video = false;
}

static void run_frame(void) {
    const unsigned videos = video_frames, polls = pad_polls;
    retro_run();
    require(!interrupted && video_frames == videos + 1 && pad_polls == polls + 1, "run_callbacks");
}

static void run_route_frame(const struct route_step *expected) {
    route_buttons = expected->buttons;
    run_frame();
    for (unsigned y = 0; y < HEIGHT; ++y) {
        for (unsigned x = 0; x < WIDTH; ++x) {
            const unsigned cell_x = x / 4, cell_y = y / 2;
            const char cell = board[cell_y][cell_x];
            /* The frozen wall, goal, floor and player Y codes in full-range RGB. */
            unsigned shade = cell == '#' ? 37 : cell == 'G' ? 149 : 0;
            if (cell_x == expected->x && cell_y == expected->y) shade = 255;
            const uint32_t rgb = shade * UINT32_C(0x010101);
            const uint32_t actual = frame[y * WIDTH + x] & UINT32_C(0x00ffffff);
            if (actual != rgb) {
                fprintf(stderr, "libretro_smoke:route_pixel frame=%u x=%u y=%u expected=%06" PRIx32
                        " actual=%06" PRIx32 "\n", frame_index, x, y, rgb, actual);
                exit(EXIT_FAILURE);
            }
        }
    }
    ++frame_index;
}

static void run_unloaded(void) {
    video_width = WIDTH;
    video_height = HEIGHT;
    const unsigned videos = video_frames, polls = pad_polls, batches = audio_batches;
    retro_run();
    require(!interrupted && video_frames == videos + 1 && pad_polls == polls && audio_batches == batches,
            "unloaded_callbacks");
    require(described_buttons == 0, "unloaded_controls");
    for (unsigned y = 0; y < HEIGHT; ++y)
        for (unsigned x = 0; x < WIDTH; ++x) at(x, y, 0, "unloaded_picture");
}

static uint64_t frame_digest(void) {
    uint64_t value = UINT64_C(0xcbf29ce484222325);
    for (size_t n = 0; n < (size_t)video_width * video_height; ++n) {
        value ^= (uint8_t)(frame[n] & UINT32_C(0xff));
        value *= UINT64_C(0x100000001b3);
    }
    return value;
}

static uint64_t expected_digest(const char *name) {
    for (size_t n = 0; n < sizeof game_2048_digests / sizeof *game_2048_digests; ++n)
        if (strcmp(game_2048_digests[n].name, name) == 0) return game_2048_digests[n].digest;
    require(false, "cpu_2048_digest_name");
    return 0;
}

static void run_2048_frame(void) {
    const struct game_2048_step *step = &game_2048_steps[frame_index];
    cpu_buttons = wrong_tape && frame_index == 1 ? WRONG_TAPE_FIRST : step->buttons;
    run_frame();
    if (step->settled) {
        const uint64_t expected = expected_digest(step->checkpoint);
        const uint64_t actual = frame_digest();
        if (actual != expected) {
            fprintf(stderr, "libretro_smoke:2048_digest checkpoint=%s expected=%016" PRIx64
                    " actual=%016" PRIx64 "\n", step->checkpoint, expected, actual);
            exit(EXIT_FAILURE);
        }
    }
    ++frame_index;
}

static void *board_state;

static void no_states(void) {
    unsigned char dummy = 0;
    require(!retro_serialize_size() && !retro_serialize(&dummy, 1) &&
            !retro_unserialize(&dummy, 1), "unsupported_states");
}

static void *checkpoint(void) {
    const size_t n = retro_serialize_size();
    require(n == 26327040, "stable_state_size");
    unsigned char *data = malloc(n + 1);
    require(data != NULL, "state_storage");
    data[n] = 0xa5;
    require(!retro_serialize(data,n-1) && !retro_serialize(NULL,n) &&
            retro_serialize(data,n+1) && data[n] == 0xa5, "save_bounds");
    return data;
}

static void check_2048(const char *path) {
    title_begin();
    unsigned char dol[DOL_CAPACITY];
    const struct retro_game_info game = read_game(path, dol);
    cpu_active = true;
    video_width = WIDTH_2048;
    video_height = HEIGHT_2048;
    retro_set_audio_sample(single_audio);
    require(retro_load_game(&game), "cpu_2048_load");
    require(described_buttons == CPU_CONTROLS, "cpu_2048_controls");
    struct retro_system_av_info av;
    retro_get_system_av_info(&av);
    require(av.geometry.base_width == WIDTH_2048 && av.geometry.base_height == HEIGHT_2048,
            "cpu_2048_av_info");

    frame_index = 0;
    for (size_t n = 0; n < sizeof game_2048_steps / sizeof *game_2048_steps; ++n)
        run_2048_frame();

    if (!wrong_tape) {
        retro_reset();
        frame_index = 0;
        run_2048_frame();
        board_state = checkpoint();
        const size_t size = retro_serialize_size();
        cpu_buttons = LEFT;
        run_frame();
        cpu_buttons = 0;
        run_frame();
        require(frame_digest() != expected_digest("move_1"), "board_divergence");
        require(!retro_unserialize(board_state,size-1) && !retro_unserialize(board_state,size+1),
                "board_load_bounds");
        require(retro_unserialize(board_state,size), "board_resume");
        frame_index = 1;
        while (frame_index < sizeof game_2048_steps / sizeof *game_2048_steps) run_2048_frame();
    }
    const unsigned updates = descriptor_updates, videos = video_frames;
    reject_changed_game(&game, dol);
    require(described_buttons == CPU_CONTROLS && descriptor_updates == updates, "cpu_2048_refused_controls");
    require(video_frames == videos, "cpu_2048_refused_frames");
    reject_video_format(&game);
    require(described_buttons == CPU_CONTROLS && descriptor_updates == updates, "cpu_2048_refused_format_controls");

    cpu_active = false;
    retro_unload_game();
    run_unloaded();
    require(!wrong_tape, "wrong_tape_accepted");
    title_end("2048");
    puts("libretro_2048_smoke_pass checkpoints=7");
}

static void check_route(const struct retro_game_info *paddle, const char *path) {
    title_begin();
    unsigned char dol[DOL_CAPACITY];
    const struct retro_game_info puzzle = read_game(path, dol);
    route_active = true;
    video_width = WIDTH;
    video_height = HEIGHT;
    retro_set_audio_sample(single_audio);
    require(retro_load_game(&puzzle), "paddle_to_route");
    no_states();
    require(described_buttons == ROUTE_CONTROLS, "route_controls");
    struct retro_system_av_info av;
    retro_get_system_av_info(&av);
    require(av.geometry.base_width == WIDTH && av.geometry.base_height == HEIGHT, "route_av_info");
    frame_index = 0;
    run_route_frame(&ready);
    for (size_t n = 0; n < sizeof upper / sizeof *upper; ++n) {
        const unsigned updates = descriptor_updates;
        if (n == 8) {
            reject_changed_game(&puzzle, dol);
            require(described_buttons == ROUTE_CONTROLS && descriptor_updates == updates,
                    "refused_route_controls");
        }
        if (n == 10) {
            reject_video_format(paddle);
            require(described_buttons == ROUTE_CONTROLS && descriptor_updates == updates,
                    "refused_format_controls");
        }
        run_route_frame(&upper[n]);
    }

    retro_reset();
    frame_index = 0;
    run_route_frame(&ready);
    for (size_t n = 0; n < sizeof lower / sizeof *lower; ++n) run_route_frame(&lower[n]);

    retro_reset();
    frame_index = 0;
    run_route_frame(&ready);
    /* The frozen tapes use Left only at a wall or once the goal is reached. */
    run_route_frame(&(const struct route_step){RIGHT, 2, 1});
    run_route_frame(&(const struct route_step){0, 2, 1});
    run_route_frame(&(const struct route_step){LEFT, 1, 1});

    route_active = false;
    require(retro_load_game(paddle), "route_to_paddle");
    require(described_buttons == PADDLE_CONTROLS, "reloaded_paddle_controls");
    retro_get_system_av_info(&av);
    require(av.geometry.base_width == WIDTH && av.geometry.base_height == HEIGHT, "reloaded_paddle_av_info");
    frame_index = 0;
    const unsigned batches = audio_batches;
    run_frame();
    at(6, 2, 0xffffff, "reloaded_paddle_picture");
    at(0, 0, 0x383838, "reloaded_paddle_border");
    require(audio_batches > batches, "reloaded_paddle_audio");
    retro_unload_game();
    run_unloaded();

    route_active = true;
    require(retro_load_game(&puzzle), "route_reload");
    require(described_buttons == ROUTE_CONTROLS, "reloaded_route_controls");
    frame_index = 0;
    run_route_frame(&ready);
    retro_unload_game();
    run_unloaded();
    route_active = false;
    title_end("route");
    puts("libretro_route_smoke_pass");
}

static void relay_frame(const char *hex, int buttons) {
    route_buttons = 0;
    if (buttons & 1) route_buttons |= LEFT;
    if (buttons & 2) route_buttons |= RIGHT;
    if (buttons & 4) route_buttons |= DOWN;
    if (buttons & 8) route_buttons |= UP;
    if (buttons & 256) route_buttons |= frame_index == 27 ? START : RESTART;
    run_frame();
    for (unsigned i = 0; i < WIDTH*HEIGHT; ++i) {
        unsigned luma;
        require(sscanf(hex+4*i, "%2x", &luma) == 1, "relay_luma");
        unsigned gray;
        switch (luma) {
        case 16: gray = 0; break;
        case 71: gray = 64; break;
        case 126: gray = 128; break;
        case 181: gray = 192; break;
        case 235: gray = 255; break;
        default: require(false, "relay_palette"); return;
        }
        require(frame[i] == (UINT32_C(0xff000000) | gray*UINT32_C(0x010101)), "relay_pixel");
    }
}

static void check_relay(const char *path, const char *frames) {
    title_begin();
    unsigned char dol[DOL_CAPACITY];
    const struct retro_game_info game = read_game(path, dol);
    video_width = WIDTH;
    video_height = HEIGHT;
    route_active = true;
    require(retro_load_game(&game), "relay_load");
    require(described_buttons == ROUTE_CONTROLS, "relay_controls");
    struct retro_system_av_info av;
    retro_get_system_av_info(&av);
    require(av.geometry.base_width == WIDTH && av.geometry.base_height == HEIGHT &&
            av.geometry.max_width == WIDTH && av.geometry.max_height == HEIGHT &&
            av.timing.fps == 60000.0/1001.0, "relay_av_info");
    FILE *oracle = fopen(frames, "r");
    require(oracle != NULL, "relay_oracle");
    char line[1700], hex[1537], boot[1537];
    void *relay_state = NULL;
    const size_t size = retro_serialize_size();
    require(board_state && !retro_unserialize(board_state,size), "cross_title_refusal");
    free(board_state);
    board_state = NULL;
    for (frame_index = 0; frame_index <= 27; ++frame_index) {
        unsigned step;
        int buttons;
        require(fgets(line, sizeof line, oracle) &&
                sscanf(line, "win %u %d %*s %*s %*s %*s %*s %*s %*s %*s %*s %1536s",
                       &step, &buttons, hex) == 3 && step == frame_index && strlen(hex) == 1536,
                "relay_checkpoint");
        if (!frame_index) memcpy(boot, hex, sizeof boot);
        if (frame_index == 4) {
            relay_state = checkpoint();
            route_buttons = LEFT;
            for (unsigned j = 0; j < 12; ++j) run_frame();
            require(retro_unserialize(relay_state,size), "relay_resume");
        }
        if (frame_index == 9) {
            const unsigned updates = descriptor_updates;
            reject_changed_game(&game, dol);
            reject_video_format(&game);
            struct retro_game_info short_game = game;
            --short_game.size;
            require(!retro_load_game(&short_game) && interrupted, "relay_short");
            interrupted = false;
            require(!retro_load_game(NULL) && interrupted, "relay_null");
            interrupted = false;
            require(descriptor_updates == updates && described_buttons == ROUTE_CONTROLS, "relay_refusal");
        }
        relay_frame(hex, buttons);
    }
    require(fclose(oracle) == 0, "relay_close");
    retro_reset();
    relay_frame(boot, 256);
    retro_unload_game();
    require(retro_load_game(&game), "relay_reload");
    relay_frame(boot, 0);
    require(retro_serialize_size() == size && retro_unserialize(relay_state,size), "relay_fresh_resume");
    free(relay_state);
    route_active = false;
    title_end("relay");
    puts("libretro_relay_smoke_pass");
}

/* Exactly this many lowercase hex digits. */
static uint64_t hex_field(const char *text, size_t digits) {
    require(strlen(text) == digits, "anarch_table_field");
    uint64_t value = 0;
    for (size_t i = 0; i < digits; ++i) {
        const char c = text[i];
        require((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'), "anarch_table_field");
        value = value << 4 | (uint64_t)(c <= '9' ? c - '0' : c - 'a' + 10);
    }
    return value;
}

/* Tab separated: segment, frame, buttons, stick x, stick y, digest. All coverage rows come first, then all controls
 * rows, each segment counting its frames from 0. */
static void read_anarch_table(const char *path) {
    FILE *file = fopen(path, "r");
    require(file != NULL, "anarch_table_open");
    char line[TABLE_LINE];
    unsigned segment = 0;
    while (fgets(line, sizeof line, file)) {
        char *end = strchr(line, '\n');
        require(end != NULL, "anarch_table_line");
        *end = '\0';
        if (line[0] == '#') continue;
        char *field[6];
        unsigned fields = 0;
        for (char *text = line; text;) {
            require(fields < 6, "anarch_table_fields");
            field[fields++] = text;
            text = strchr(text, '\t');
            if (text) *text++ = '\0';
        }
        require(fields == 6, "anarch_table_fields");
        if (strcmp(field[0], anarch_segments[segment].name) != 0) {
            require(anarch_segments[segment].count && !segment &&
                    strcmp(field[0], anarch_segments[1].name) == 0, "anarch_table_segment");
            segment = 1;
        }
        struct anarch_segment *s = &anarch_segments[segment];
        require(s->count < ANARCH_ROWS, "anarch_table_rows");
        char number[12];
        (void)snprintf(number, sizeof number, "%u", s->count);
        require(strcmp(field[1], number) == 0, "anarch_table_frame");
        s->rows[s->count++] = (struct anarch_row){
            .buttons = (unsigned)hex_field(field[2], 4), .x = (unsigned)hex_field(field[3], 2),
            .y = (unsigned)hex_field(field[4], 2), .digest = hex_field(field[5], 16)
        };
        require(!(s->rows[s->count - 1].buttons & ~(unsigned)ANARCH_PAD_BITS), "anarch_table_buttons");
    }
    require(!ferror(file) && fclose(file) == 0, "anarch_table_read");
    require(segment == 1 && anarch_segments[1].count, "anarch_table_segments");
}

/* The table's digest of a picture: FNV-1a 64, one step per pixel with its R, G and B. */
static uint64_t picture_digest(void) {
    uint64_t value = UINT64_C(0xcbf29ce484222325);
    for (size_t n = 0; n < (size_t)video_width * video_height; ++n) {
        value ^= frame[n] & UINT32_C(0x00ffffff);
        value *= UINT64_C(0x100000001b3);
    }
    return value;
}

static bool has_colour(void) {
    for (size_t n = 0; n < (size_t)video_width * video_height; ++n) {
        const unsigned r = frame[n] >> 16 & 255, g = frame[n] >> 8 & 255, b = frame[n] & 255;
        if (r != g || g != b) return true;
    }
    return false;
}

static struct retro_game_info load_anarch(const char *path) {
    static unsigned char dol[DOL_CAPACITY];
    const struct retro_game_info game = read_game(path, dol);
    anarch_active = true;
    video_width = WIDTH_ANARCH;
    video_height = HEIGHT_ANARCH;
    require(retro_load_game(&game), "anarch_load");
    struct retro_system_av_info av;
    retro_get_system_av_info(&av);
    require(av.geometry.base_width == WIDTH_ANARCH && av.geometry.base_height == HEIGHT_ANARCH &&
            av.geometry.max_width == WIDTH_ANARCH && av.geometry.max_height == HEIGHT_ANARCH, "anarch_av_info");
    return game;
}

static void run_anarch(unsigned run) {
    anarch_run = frame_index = run;
    run_frame();
}

/* Runs until the first picture that differs from row 0 and returns the retro_run that shows the first field of row 0.
 * Every tape frame lasts two fields and one retro_run advances one, so row j is on screen in runs k0 + 2j and
 * k0 + 2j + 1. Every run before the change must show row 0, which also covers the fields before the first present: the
 * guest shows black until then, and row 0 is black. *changed is the first changed row; its first field has been run.
 * The pad is entry 0 all the way, so every entry up to the one this run would get has to equal it. */
static unsigned align_anarch(const struct anarch_segment *s, unsigned *changed) {
    unsigned j = 1;
    while (j < s->count && s->rows[j].digest == s->rows[0].digest) ++j;
    require(j < s->count && j + PAD_OFFSET < s->count, "anarch_align");
    for (unsigned n = 1; n <= j + PAD_OFFSET; ++n)
        require(s->rows[n].buttons == s->rows[0].buttons && s->rows[n].x == s->rows[0].x &&
                s->rows[n].y == s->rows[0].y, "anarch_align");
    unsigned k = 0;
    for (;; ++k) {
        require(k < ALIGN_BOUND, "anarch_align");
        run_anarch(k);
        const uint64_t actual = picture_digest();
        if (actual == s->rows[j].digest) break;
        require(actual == s->rows[0].digest, "anarch_align");
    }
    require(k >= 2 * j, "anarch_align");
    *changed = j;
    return k - 2 * j;
}

/* The first `rows` rows of one segment, both fields of each, on a machine that has just been loaded or reset. Returns
 * the number of rows compared and sets *first_run to the run of row 0. */
static unsigned replay_anarch(const struct anarch_segment *s, unsigned rows, unsigned *first_run, bool *colour) {
    anarch_replay = s;
    anarch_aligned = false;
    unsigned changed = 0;
    const unsigned k0 = align_anarch(s, &changed);
    anarch_first_run = k0;
    anarch_aligned = true;
    unsigned compared = changed; /* the rows before the change were on screen during the alignment */
    require(changed < rows && rows <= s->count, "anarch_count");
    for (unsigned k = k0 + 2 * changed + 1; k < k0 + 2 * rows; ++k) {
        run_anarch(k);
        const unsigned row = (k - k0) / 2;
        if (picture_digest() != s->rows[row].digest) {
            fprintf(stderr, "libretro_smoke:anarch_digest segment=%s row=%u frame=%u\n", s->name, row, k);
            exit(EXIT_FAILURE);
        }
        *colour = *colour || has_colour();
        if ((k - k0) % 2) ++compared; /* its second field */
    }
    require(compared == rows, "anarch_count");
    *first_run = k0;
    return compared;
}

/* The RESUME_ROWS rows after the save point, both fields, with the tape's input. The first time every picture must be
 * the table's and is kept in seen; after a restore it must be the one kept. */
static void resume_anarch(const struct anarch_segment *s, unsigned first_run, uint64_t seen[2 * RESUME_ROWS],
                          bool restored) {
    for (unsigned i = 0; i < 2 * RESUME_ROWS; ++i) {
        run_anarch(first_run + 2 * (SAVE_ROW + 1) + i);
        const uint64_t actual = picture_digest();
        if (restored) {
            require(actual == seen[i], "anarch_resume");
        } else {
            require(actual == s->rows[SAVE_ROW + 1 + i / 2].digest, "anarch_state_table");
            seen[i] = actual;
        }
    }
}

/* A refused state leaves the machine as it was: it saves the same bytes before and after. */
static void refuse_state(const void *data, size_t size, void *before, void *after, const char *reason) {
    const size_t n = retro_serialize_size();
    require(retro_serialize(before, n) && !retro_unserialize(data, size) && retro_serialize(after, n) &&
            memcmp(before, after, n) == 0, reason);
}

/* The next field of the replay is still the table's. */
static void next_anarch(const struct anarch_segment *s, unsigned first_run, unsigned *run) {
    run_anarch(*run);
    require(picture_digest() == s->rows[(*run - first_run) / 2].digest, "anarch_state_disturbed");
    ++*run;
}

static void load_relay_beside_anarch(const struct retro_game_info *relay) {
    anarch_active = false;
    route_active = true;
    route_buttons = 0;
    video_width = WIDTH;
    video_height = HEIGHT;
    require(retro_load_game(relay), "anarch_relay_load");
}

static void load_anarch_again(const struct retro_game_info *game) {
    route_active = false;
    anarch_active = true;
    video_width = WIDTH_ANARCH;
    video_height = HEIGHT_ANARCH;
    require(retro_load_game(game), "anarch_load");
}

/* From a fresh Vector Relay: two fields, eight with right held, two more. Returns the picture, which has moved. */
static uint64_t move_relay(const char *reason) {
    for (frame_index = 0; frame_index < 2; ++frame_index) run_frame();
    const uint64_t boot = picture_digest();
    route_buttons = RIGHT;
    for (frame_index = 0; frame_index < 8; ++frame_index) run_frame();
    route_buttons = 0;
    for (frame_index = 0; frame_index < 2; ++frame_index) run_frame();
    const uint64_t moved = picture_digest();
    require(moved != boot, reason);
    return moved;
}

/* Save in level play, go elsewhere, restore and replay; do the same on a freshly loaded machine; then the states that
 * must be refused. Vector Relay gives the state of another title. */
static void check_anarch_states(const struct retro_game_info *game, const char *relay_path) {
    const struct anarch_segment *s = &anarch_segments[0];
    require(SAVE_ROW + RESUME_ROWS < s->count, "anarch_table_rows");
    unsigned char dol[DOL_CAPACITY];
    const struct retro_game_info relay = read_game(relay_path, dol);
    bool colour = false;
    unsigned first_run = 0;
    retro_reset();
    (void)replay_anarch(s, SAVE_ROW + 1, &first_run, &colour);
    require(has_colour(), "anarch_grey");
    void *state = checkpoint();
    const size_t size = retro_serialize_size();
    uint64_t seen[2 * RESUME_ROWS];
    resume_anarch(s, first_run, seen, false);

    /* Other input until the picture is not the table's, so that a restore that does nothing cannot pass. */
    unsigned run = first_run + 2 * (SAVE_ROW + 1 + RESUME_ROWS);
    const struct anarch_row other = {.buttons = 0x0001 /* left */, .x = 128, .y = 128};
    held = &other;
    bool diverged = false;
    for (unsigned n = 0; n < DIVERGE_BOUND && !diverged; ++n, ++run) {
        run_anarch(run);
        diverged = picture_digest() != s->rows[(run - first_run) / 2].digest;
    }
    held = NULL;
    require(diverged, "anarch_divergence");

    require(retro_unserialize(state, size), "anarch_restore");
    resume_anarch(s, first_run, seen, true);
    retro_unload_game();
    require(retro_load_game(game), "anarch_load");
    require(retro_serialize_size() == size && retro_unserialize(state, size), "anarch_fresh_restore");
    resume_anarch(s, first_run, seen, true);

    /* A state of Vector Relay, taken after its player has moved. */
    load_relay_beside_anarch(&relay);
    const uint64_t relay_moved = move_relay("anarch_relay_moved");
    void *relay_state = checkpoint();
    /* The titles without a stick read the same buttons when the analog pad type is selected. */
    retro_set_controller_port_device(0, RETRO_DEVICE_ANALOG);
    retro_reset();
    require(move_relay("analog_relay_moved") == relay_moved, "analog_relay_picture");
    retro_set_controller_port_device(0, RETRO_DEVICE_JOYPAD);

    load_anarch_again(game);
    require(retro_unserialize(state, size), "anarch_restore");
    run = first_run + 2 * (SAVE_ROW + 1);
    unsigned char *before = malloc(size), *after = malloc(size);
    require(before && after, "state_storage");
    unsigned refused = 0;
    refuse_state(state, size - 1, before, after, "anarch_short_state");
    next_anarch(s, first_run, &run);
    ++refused;
    refuse_state(state, size + 1, before, after, "anarch_long_state"); /* checkpoint() holds one byte more */
    next_anarch(s, first_run, &run);
    ++refused;
    unsigned char *body = (unsigned char *)state + size / 2;
    *body ^= 1;
    refuse_state(state, size, before, after, "anarch_flipped_state");
    *body ^= 1;
    next_anarch(s, first_run, &run);
    ++refused;
    refuse_state(relay_state, size, before, after, "anarch_takes_relay_state");
    next_anarch(s, first_run, &run);
    ++refused;
    require(retro_unserialize(state, size), "anarch_restore"); /* the flipped byte was what was refused */

    load_relay_beside_anarch(&relay);
    require(retro_unserialize(relay_state, size), "anarch_relay_restore"); /* and that state is a good one */
    refuse_state(state, size, before, after, "relay_takes_anarch_state");
    frame_index = 0;
    run_frame();
    require(picture_digest() == relay_moved, "relay_state_disturbed");
    ++refused;
    load_anarch_again(game);

    free(before);
    free(after);
    free(relay_state);
    free(state);
    printf("libretro_anarch_state_pass resumed=%d refused=%u\n", RESUME_ROWS, refused);
}

static void check_anarch(const char *path, const char *table, const char *relay_path) {
    read_anarch_table(table);
    struct anarch_segment *coverage = &anarch_segments[0];
    if (wrong_tape) {
        require(PLANTED_ENTRY < coverage->count, "anarch_table_rows");
        coverage->rows[PLANTED_ENTRY].buttons ^= 0x0100; /* A */
    }
    anarch_replay = coverage;
    const struct retro_game_info game = load_anarch(path);
    require(described_buttons == ANARCH_BUTTONS && described_axes == 3, "anarch_controls");
    bool colour = false;
    unsigned first_run = 0, again = 0, compared[2];
    compared[0] = replay_anarch(coverage, coverage->count, &first_run, &colour);
    printf("libretro_anarch_align first_run=%u pad_offset=%d\n", first_run, PAD_OFFSET);
    retro_reset();
    compared[1] = replay_anarch(&anarch_segments[1], anarch_segments[1].count, &again, &colour);
    require(again == first_run, "anarch_align");
    require(colour, "anarch_grey");
    /* A frontend sends -32768 for fully up, one count past what the pad's offset holds once negated. A player who wants
     * the stick may select the analog pad type, so this replay runs with it and owes the pictures of the other one. */
    retro_set_controller_port_device(0, RETRO_DEVICE_ANALOG);
    retro_reset();
    full_stick = true;
    const unsigned pushed = replay_anarch(&anarch_segments[1], anarch_segments[1].count, &again, &colour);
    require(again == first_run, "anarch_align");
    printf("libretro_anarch_full_stick_pass controls=%u device=analog\n", pushed);
    full_stick = false;
    retro_set_controller_port_device(0, RETRO_DEVICE_JOYPAD);
    check_anarch_states(&game, relay_path);
    anarch_active = false;
    retro_unload_game();
    run_unloaded();
    require(!wrong_tape, "wrong_tape_accepted");
    printf("libretro_anarch_smoke_pass coverage=%u controls=%u\n", compared[0], compared[1]);
}

/* The callbacks every mode uses. */
static void start(void) {
    retro_set_environment(environment);
    retro_set_video_refresh(video);
    retro_set_audio_sample_batch(audio);
    retro_set_input_poll(poll);
    retro_set_input_state(input);
    require(retro_api_version() == RETRO_API_VERSION, "api_version");
    retro_init();
}

int main(int argc, char **argv) {
    if (argc == 5 && (strcmp(argv[1], "--anarch") == 0 || strcmp(argv[1], "--anarch-wrong-tape") == 0)) {
        wrong_tape = strcmp(argv[1], "--anarch-wrong-tape") == 0;
        start();
        retro_set_audio_sample(single_audio);
        check_anarch(argv[2], argv[3], argv[4]);
        retro_deinit();
        return EXIT_SUCCESS;
    }
    int first = 1;
    if (argc >= 2 && strcmp(argv[1], "--wrong-tape") == 0) {
        wrong_tape = true;
        first = 2;
    }
    require(argc - first == 1 || argc - first == 2 || argc - first == 3 || argc - first == 5, "arguments");
    unsigned char dol[DOL_CAPACITY];
    const struct retro_game_info game = read_game(argv[first], dol);

    start();
    struct retro_system_info info;
    struct retro_system_av_info av;
    retro_get_system_info(&info);
    retro_get_system_av_info(&av);
    require(strcmp(info.library_name, "GameCubicle") == 0 && strcmp(info.valid_extensions, "dol") == 0 &&
            !info.need_fullpath && av.timing.fps > 59.9 && av.timing.fps < 60.0 &&
            av.timing.sample_rate > 48042 && av.timing.sample_rate < 48043 &&
            av.geometry.base_width == WIDTH && av.geometry.base_height == HEIGHT, "core_metadata");
    reject_changed_game(&game, dol);
    reject_video_format(&game);
    no_states();
    require(retro_load_game(&game), "content_admission");
    no_states();
    require(described_buttons == PADDLE_CONTROLS, "paddle_controls");
    retro_get_system_av_info(&av);
    require(av.geometry.base_width == WIDTH && av.geometry.base_height == HEIGHT, "paddle_av_info");

    title_begin();
    for (frame_index = 0; frame_index < FRAMES; ++frame_index) {
        run_frame();
        switch (frame_index) {
        case 0: at(6, 2, 0xffffff, "ready_ball"); break;
        case 2: at(12, 10, 0xcdcdcd, "first_paddle_move"); break;
        case 9: at(8, 4, 0xffffff, "first_ball_step"); break;
        case 27: at(14, 10, 0xffffff, "return_ball"); break;
        case 75: at(26, 10, 0xffffff, "first_miss"); break;
        case 76: at(6, 2, 0xffffff, "restart_ball"); break;
        case 77: at(16, 10, 0xcdcdcd, "second_paddle_midpoint"); break;
        case 100: at(14, 10, 0xffffff, "second_miss"); break;
        default: break;
        }
    }
    require(cue_samples == CUE && !partial_batch, "playback_cue");
    retro_reset();
    retro_run();
    require(!interrupted, "reset");
    at(6, 2, 0xffffff, "reset_picture");
    title_end("paddle");
    if (argc - first >= 2) check_route(&game, argv[first + 1]);
    if (argc - first >= 3) check_2048(argv[first + 2]);
    if (argc - first == 5) check_relay(argv[first + 3], argv[first + 4]);
    retro_unload_game();
    no_states();
    free(board_state);
    retro_deinit();
    printf("libretro_smoke_pass frames=%u cue=%u partial_batch=handled\n", FRAMES, cue_samples);
    return EXIT_SUCCESS;
}
