#include <gamecubicle/gamecubicle.h>
#include <libretro.h>
#include <openssl/sha.h>

#include <stdio.h>
#include <string.h>

enum {
    FIELD_WIDTH = 32,
    FIELD_HEIGHT = 12,
    FIELD_WORK = 2702700,
    AUDIO_BATCH = 256,
    AUDIO_READ_LIMIT = 8,
    AUDIO_NUMERATOR = 486000000,
    AUDIO_PERIOD = 10116,
    CONTENT_SIZE = 4460
};

static const unsigned char content_sha[] = {
    0x55, 0x65, 0x6b, 0x84, 0xc9, 0x01, 0x6e, 0x3d, 0x15, 0x9f, 0xa6, 0x51, 0xcb, 0x02, 0x4c, 0xcb,
    0x0a, 0x7f, 0x0f, 0x05, 0x8c, 0x04, 0x65, 0xe5, 0x54, 0xd6, 0x3f, 0xfe, 0x21, 0x71, 0x0a, 0xf5
};

static retro_environment_t environment;
static retro_video_refresh_t video_refresh;
static retro_audio_sample_t audio_sample;
static retro_audio_sample_batch_t audio_batch;
static retro_input_poll_t input_poll;
static retro_input_state_t input_state;
static retro_log_printf_t frontend_log;
static gc_machine *machine;
static gc_audio_cursor audio_cursor;
static uint32_t pixels[FIELD_WIDTH * FIELD_HEIGHT];
static unsigned controller = RETRO_DEVICE_JOYPAD;
static bool faulted;

static void diagnostic(enum retro_log_level level, const char *message) {
    if (frontend_log) frontend_log(level, "[GameCubicle] %s\n", message);
    else if (level >= RETRO_LOG_WARN) fprintf(stderr, "[GameCubicle] %s\n", message);
}

void retro_set_environment(retro_environment_t callback) {
    environment = callback;
    if (!environment) return;
    static const struct retro_input_descriptor controls[] = {
        {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, "Move paddle left"},
        {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, "Move paddle right"},
        {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_START, "Start / restart"},
        {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_A, "Start / restart"},
        {0, 0, 0, 0, NULL}
    };
    (void)environment(RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS, (void *)controls);
}

void retro_set_video_refresh(retro_video_refresh_t callback) { video_refresh = callback; }
void retro_set_audio_sample(retro_audio_sample_t callback) { audio_sample = callback; }
void retro_set_audio_sample_batch(retro_audio_sample_batch_t callback) { audio_batch = callback; }
void retro_set_input_poll(retro_input_poll_t callback) { input_poll = callback; }
void retro_set_input_state(retro_input_state_t callback) { input_state = callback; }

void retro_init(void) {
    struct retro_log_callback logging = {0};
    if (environment && environment(RETRO_ENVIRONMENT_GET_LOG_INTERFACE, &logging))
        frontend_log = logging.log;
}

void retro_deinit(void) {
    retro_unload_game();
    frontend_log = NULL;
    controller = RETRO_DEVICE_JOYPAD;
}

unsigned retro_api_version(void) { return RETRO_API_VERSION; }

void retro_get_system_info(struct retro_system_info *info) {
    *info = (struct retro_system_info){
        .library_name = "GameCubicle",
        .library_version = "deck-preview",
        .valid_extensions = "dol",
        .need_fullpath = false,
        .block_extract = true
    };
}

void retro_get_system_av_info(struct retro_system_av_info *info) {
    *info = (struct retro_system_av_info){
        .geometry = {FIELD_WIDTH, FIELD_HEIGHT, FIELD_WIDTH, FIELD_HEIGHT, (float)FIELD_WIDTH / FIELD_HEIGHT},
        .timing = {60000.0 / 1001.0, (double)AUDIO_NUMERATOR / AUDIO_PERIOD}
    };
}

void retro_set_controller_port_device(unsigned port, unsigned device) {
    if (port == 0) controller = device & RETRO_DEVICE_MASK;
}

bool retro_load_game(const struct retro_game_info *game) {
    unsigned char sha[SHA256_DIGEST_LENGTH];
    if (!game || !game->data || game->size != CONTENT_SIZE ||
        !SHA256(game->data, game->size, sha) || memcmp(sha, content_sha, sizeof sha)) {
        diagnostic(RETRO_LOG_ERROR, "This preview accepts only the GameCubicle Paddle demo DOL.");
        return false;
    }
    enum retro_pixel_format format = RETRO_PIXEL_FORMAT_XRGB8888;
    if (!environment || !environment(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &format)) {
        diagnostic(RETRO_LOG_ERROR, "The frontend refused XRGB8888 video.");
        return false;
    }
    const gc_create_options options = {
        .struct_size = sizeof options, .profile = GC_PROFILE_HOMEBREW_GX_AUDIO, .format = GC_CONTENT_DOL
    };
    gc_machine *candidate = NULL;
    if (gc_create_homebrew_ex(&options, game->data, game->size, &candidate) != GC_OK) {
        diagnostic(RETRO_LOG_ERROR, "The native machine refused the Paddle demo DOL.");
        return false;
    }
    retro_unload_game();
    machine = candidate;
    diagnostic(RETRO_LOG_INFO, "Loaded the exact Paddle demo through homebrew-gx-audio-1.");
    return true;
}

void retro_unload_game(void) {
    if (machine) gc_destroy(machine);
    machine = NULL;
    audio_cursor = (gc_audio_cursor){0};
    memset(pixels, 0, sizeof pixels);
    faulted = false;
}

void retro_reset(void) {
    if (!machine) return;
    if (gc_reset(machine) != GC_OK) {
        faulted = true;
        diagnostic(RETRO_LOG_ERROR, "Native reset failed.");
        return;
    }
    audio_cursor = (gc_audio_cursor){0};
    memset(pixels, 0, sizeof pixels);
    faulted = false;
}

static bool down(unsigned button) {
    return input_state && input_state(0, RETRO_DEVICE_JOYPAD, 0, button);
}

static bool advance_field(void) {
    gc_pad_port pad = {.struct_size = sizeof pad};
    if (input_poll) input_poll();
    if (controller == RETRO_DEVICE_JOYPAD) {
        pad.device = GC_PAD_STANDARD;
        if (down(RETRO_DEVICE_ID_JOYPAD_LEFT)) pad.buttons |= GC_PAD_LEFT;
        if (down(RETRO_DEVICE_ID_JOYPAD_RIGHT)) pad.buttons |= GC_PAD_RIGHT;
        if (down(RETRO_DEVICE_ID_JOYPAD_START) || down(RETRO_DEVICE_ID_JOYPAD_A)) pad.buttons |= GC_PAD_A;
    }
    if (gc_set_pad_port(machine, 0, &pad) != GC_OK) return false;
    uint32_t work = FIELD_WORK;
    while (work) {
        const uint32_t slice = work < GC_MAX_BUDGET ? work : GC_MAX_BUDGET;
        gc_progress progress;
        if (gc_advance(machine, slice, &progress) != GC_OK ||
            progress.stop != GC_BUDGET_EXHAUSTED || progress.retired != slice) return false;
        work -= progress.retired;
    }
    return true;
}

static bool capture_frame(void) {
    gc_video_info info = {.struct_size = sizeof info};
    uint8_t yuyv[FIELD_WIDTH * FIELD_HEIGHT * 2];
    if (gc_read_video(machine, &info, yuyv, sizeof yuyv) != GC_OK ||
        info.flags || info.format != GC_VIDEO_YUYV422 || info.width != FIELD_WIDTH ||
        info.height != FIELD_HEIGHT || info.stride_bytes != 2 * FIELD_WIDTH ||
        info.required_bytes != sizeof yuyv) return false;
    for (size_t n = 0; n < FIELD_WIDTH * FIELD_HEIGHT; ++n) {
        const int limited = (int)yuyv[n * 2] - 16;
        /* The admitted game's Cb and Cr are neutral throughout. */
        if (yuyv[n * 2 + 1] != 128) return false;
        const unsigned luma = limited < 0 ? 0u : limited > 219 ? 255u : (unsigned)(298 * limited + 128) / 256u;
        pixels[n] = UINT32_C(0xff000000) | (luma << 16) | (luma << 8) | luma;
    }
    return true;
}

static bool submit_audio(void) {
    gc_audio_info ring = {.struct_size = sizeof ring};
    if (gc_query_audio(machine, &ring) != GC_OK || ring.refused_blocks) return false;
    if (audio_cursor.generation != ring.generation)
        audio_cursor = (gc_audio_cursor){ring.generation, ring.oldest_serial};
    if (audio_cursor.serial < ring.oldest_serial) {
        diagnostic(RETRO_LOG_WARN, "The frontend's audio queue fell behind the retained guest PCM.");
        audio_cursor.serial = ring.oldest_serial;
    }
    for (unsigned read = 0; read < AUDIO_READ_LIMIT && audio_cursor.serial < ring.end_serial; ++read) {
        int16_t pcm[2 * AUDIO_BATCH];
        gc_audio_read_info info = {.struct_size = sizeof info};
        if (gc_read_audio(machine, audio_cursor, &info, pcm, AUDIO_BATCH) != GC_OK ||
            !info.frames_read || info.frames_read > AUDIO_BATCH || info.lost_frames ||
            info.first_frame_serial != audio_cursor.serial ||
            info.next_serial != audio_cursor.serial + info.frames_read ||
            info.rate_numerator != AUDIO_NUMERATOR || info.ticks_per_frame != AUDIO_PERIOD ||
            (info.source_kind != GC_AUDIO_SOURCE_PCM && info.source_kind != GC_AUDIO_SOURCE_DISABLED))
            return false;
        size_t accepted = info.frames_read;
        if (audio_batch) accepted = audio_batch(pcm, info.frames_read);
        else if (audio_sample) {
            for (size_t n = 0; n < accepted; ++n) audio_sample(pcm[2 * n], pcm[2 * n + 1]);
        }
        if (accepted > info.frames_read) return false;
        audio_cursor.serial += accepted;
        if (accepted < info.frames_read) break;
    }
    return true;
}

void retro_run(void) {
    if (machine && !faulted && (!advance_field() || !capture_frame() || !submit_audio())) {
        faulted = true;
        diagnostic(RETRO_LOG_ERROR, "The bounded guest advance or output failed.");
    }
    if (video_refresh) video_refresh(pixels, FIELD_WIDTH, FIELD_HEIGHT, FIELD_WIDTH * sizeof *pixels);
}

unsigned retro_get_region(void) { return RETRO_REGION_NTSC; }
size_t retro_serialize_size(void) { return 0; }
bool retro_serialize(void *data, size_t size) { (void)data; (void)size; return false; }
bool retro_unserialize(const void *data, size_t size) { (void)data; (void)size; return false; }
void *retro_get_memory_data(unsigned id) { (void)id; return NULL; }
size_t retro_get_memory_size(unsigned id) { (void)id; return 0; }
void retro_cheat_reset(void) {}
void retro_cheat_set(unsigned index, bool enabled, const char *code) { (void)index; (void)enabled; (void)code; }
bool retro_load_game_special(unsigned type, const struct retro_game_info *info, size_t count) {
    (void)type;
    (void)info;
    (void)count;
    return false;
}
