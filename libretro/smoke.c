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
    CUE = 4800, FRAMES = 103, DOL_CAPACITY = 64 * 1024
};

/* Frozen in fixtures/game-2048/oracle.json before any emulator frame. */
#define DIGEST_INITIAL UINT64_C(0x437e5cf65262abe5)
#define DIGEST_FIRST_MOVE UINT64_C(0xf35a9540e375a325)

static unsigned frame_index, video_frames, pad_polls, cue_samples, audio_batches;
static unsigned route_buttons, described_buttons, descriptor_updates;
static unsigned cpu_buttons, geometry_calls, geometry_width, geometry_height;
static unsigned video_width = WIDTH, video_height = HEIGHT;
static bool refuse_video, interrupted, route_active, cpu_active;
static uint32_t frame[WIDTH_2048 * HEIGHT_2048];
static bool partial_batch = true;

enum {
    LEFT = 1u << RETRO_DEVICE_ID_JOYPAD_LEFT,
    RIGHT = 1u << RETRO_DEVICE_ID_JOYPAD_RIGHT,
    UP = 1u << RETRO_DEVICE_ID_JOYPAD_UP,
    DOWN = 1u << RETRO_DEVICE_ID_JOYPAD_DOWN,
    RESTART = 1u << RETRO_DEVICE_ID_JOYPAD_A,
    START = 1u << RETRO_DEVICE_ID_JOYPAD_START,
    PADDLE_CONTROLS = LEFT | RIGHT | RESTART | START,
    ROUTE_CONTROLS = PADDLE_CONTROLS | UP | DOWN,
    CPU_CONTROLS = ROUTE_CONTROLS
};

struct route_step {
    unsigned buttons, x, y;
};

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
        for (const struct retro_input_descriptor *d = descriptors; d->description; ++d) {
            require(d->port == 0 && d->device == RETRO_DEVICE_JOYPAD && d->index == 0 && d->id < 16,
                    "descriptor_port");
            require(*d->description && !(described_buttons & (1u << d->id)), "descriptor_label");
            described_buttons |= 1u << d->id;
        }
        return true;
    }
    case RETRO_ENVIRONMENT_SET_GEOMETRY: {
        const struct retro_game_geometry *geometry = value;
        ++geometry_calls;
        geometry_width = geometry->base_width;
        geometry_height = geometry->base_height;
        return true;
    }
    default:
        return false;
    }
}

static void video(const void *pixels, unsigned width, unsigned height, size_t pitch) {
    require(pixels && width == video_width && height == video_height &&
            pitch == video_width * sizeof(uint32_t), "video_shape");
    memcpy(frame, pixels, (size_t)width * height * sizeof(uint32_t));
    ++video_frames;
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

static void single_audio(int16_t left, int16_t right) {
    (void)left;
    (void)right;
    require(false, "unexpected_single_audio");
}

static void poll(void) { ++pad_polls; }

static int16_t input(unsigned port, unsigned device, unsigned index, unsigned id) {
    require(port == 0 && device == RETRO_DEVICE_JOYPAD && index == 0, "input_port");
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

static void run_cpu_frame(unsigned buttons) {
    cpu_buttons = buttons;
    const unsigned videos = video_frames;
    retro_run();
    require(!interrupted && video_frames == videos + 1, "cpu_2048_frame");
    ++frame_index;
}

static uint64_t frame_digest(void) {
    uint64_t value = UINT64_C(0xcbf29ce484222325);
    for (size_t n = 0; n < (size_t)video_width * video_height; ++n) {
        value ^= (uint8_t)(frame[n] & UINT32_C(0xff));
        value *= UINT64_C(0x100000001b3);
    }
    return value;
}

static void check_2048(const char *path) {
    unsigned char dol[DOL_CAPACITY];
    const struct retro_game_info game = read_game(path, dol);
    cpu_active = true;
    video_width = WIDTH_2048;
    video_height = HEIGHT_2048;
    retro_set_audio_sample(single_audio);
    const unsigned geometry_before = geometry_calls;
    require(retro_load_game(&game), "cpu_2048_load");
    require(described_buttons == CPU_CONTROLS, "cpu_2048_controls");
    require(geometry_calls == geometry_before + 1 && geometry_width == WIDTH_2048 &&
            geometry_height == HEIGHT_2048, "cpu_2048_geometry");
    struct retro_system_av_info av;
    retro_get_system_av_info(&av);
    require(av.geometry.base_width == WIDTH_2048 && av.geometry.base_height == HEIGHT_2048,
            "cpu_2048_av_info");

    frame_index = 0;
    run_cpu_frame(0);
    require(frame_digest() == DIGEST_INITIAL, "cpu_2048_initial_frame");
    run_cpu_frame(LEFT);
    require(frame_digest() == DIGEST_FIRST_MOVE, "cpu_2048_first_move_frame");

    /* Each direction reaches the guest: from a fresh reset, a press must redraw the board. */
    const unsigned directions[4] = {LEFT, RIGHT, UP, DOWN};
    for (size_t n = 0; n < sizeof directions / sizeof *directions; ++n) {
        retro_reset();
        frame_index = 0;
        run_cpu_frame(0);
        require(frame_digest() == DIGEST_INITIAL, "cpu_2048_reset_initial");
        run_cpu_frame(directions[n]);
        require(frame_digest() != DIGEST_INITIAL, "cpu_2048_direction_reached");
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
    puts("libretro_2048_smoke_pass");
}

static void check_route(const struct retro_game_info *paddle, const char *path) {
    unsigned char dol[DOL_CAPACITY];
    const struct retro_game_info puzzle = read_game(path, dol);
    route_active = true;
    video_width = WIDTH;
    video_height = HEIGHT;
    retro_set_audio_sample(single_audio);
    require(retro_load_game(&puzzle), "paddle_to_route");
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
    puts("libretro_route_smoke_pass");
}

int main(int argc, char **argv) {
    require(argc == 2 || argc == 3 || argc == 4, "arguments");
    unsigned char dol[DOL_CAPACITY];
    const struct retro_game_info game = read_game(argv[1], dol);

    retro_set_environment(environment);
    retro_set_video_refresh(video);
    retro_set_audio_sample_batch(audio);
    retro_set_input_poll(poll);
    retro_set_input_state(input);
    require(retro_api_version() == RETRO_API_VERSION, "api_version");
    retro_init();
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
    require(retro_load_game(&game), "content_admission");
    require(described_buttons == PADDLE_CONTROLS, "paddle_controls");
    retro_get_system_av_info(&av);
    require(av.geometry.base_width == WIDTH && av.geometry.base_height == HEIGHT, "paddle_av_info");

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
    if (argc >= 3) check_route(&game, argv[2]);
    if (argc == 4) check_2048(argv[3]);
    retro_unload_game();
    retro_deinit();
    printf("libretro_smoke_pass frames=%u cue=%u partial_batch=handled\n", FRAMES, cue_samples);
    return EXIT_SUCCESS;
}
