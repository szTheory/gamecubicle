/* Tests the Linux shared library through the same public callbacks as RetroArch. */
#include <libretro.h>

#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { WIDTH = 32, HEIGHT = 12, CUE = 4800, FRAMES = 103 };

static unsigned frame_index, video_frames, pad_polls, cue_samples;
static bool refuse_video, interrupted;
static uint32_t frame[WIDTH * HEIGHT];
static bool partial_batch = true;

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
    case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS:
        return true;
    default:
        return false;
    }
}

static void video(const void *pixels, unsigned width, unsigned height, size_t pitch) {
    require(pixels && width == WIDTH && height == HEIGHT && pitch == WIDTH * sizeof(uint32_t), "video_shape");
    memcpy(frame, pixels, sizeof frame);
    ++video_frames;
}

static size_t audio(const int16_t *pcm, size_t count) {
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

static void poll(void) { ++pad_polls; }

static int16_t input(unsigned port, unsigned device, unsigned index, unsigned id) {
    require(port == 0 && device == RETRO_DEVICE_JOYPAD && index == 0, "input_port");
    if (id == RETRO_DEVICE_ID_JOYPAD_LEFT) return frame_index == 1;
    if (id == RETRO_DEVICE_ID_JOYPAD_START) return frame_index == 2 || frame_index == 75;
    if (id == RETRO_DEVICE_ID_JOYPAD_RIGHT) return frame_index >= 75 && frame_index < 81;
    return 0;
}

static void at(unsigned x, unsigned y, uint32_t rgb, const char *label) {
    require((frame[y * WIDTH + x] & UINT32_C(0x00ffffff)) == rgb, label);
}

int main(int argc, char **argv) {
    require(argc == 2, "arguments");
    unsigned char dol[64 * 1024];
    FILE *file = fopen(argv[1], "rb");
    require(file != NULL, "content_open");
    size_t length = fread(dol, 1, sizeof dol, file);
    const bool read_ok = feof(file) && !ferror(file) && length > 0;
    require(fclose(file) == 0 && read_ok, "content_read");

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
            av.timing.sample_rate > 48042 && av.timing.sample_rate < 48043, "core_metadata");
    struct retro_game_info game = {.data = dol, .size = length};
    dol[length - 1] ^= 1;
    require(!retro_load_game(&game) && interrupted, "changed_dol_accepted");
    interrupted = false;
    dol[length - 1] ^= 1;
    refuse_video = true;
    require(!retro_load_game(&game) && interrupted, "refused_video_accepted");
    interrupted = false;
    refuse_video = false;
    require(retro_load_game(&game), "content_admission");

    for (frame_index = 0; frame_index < FRAMES; ++frame_index) {
        retro_run();
        require(!interrupted && video_frames == frame_index + 1 && pad_polls == frame_index + 1,
                "run_callbacks");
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
    retro_unload_game();
    retro_deinit();
    printf("libretro_smoke_pass frames=%u cue=%u partial_batch=handled\n", FRAMES, cue_samples);
    return EXIT_SUCCESS;
}
