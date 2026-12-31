#include <gamecubicle/gamecubicle.h>
#include <libretro.h>
#include <openssl/sha.h>

#include <stdio.h>
#include <string.h>

enum {
    FIELD_WIDTH = 32,
    FIELD_HEIGHT = 12,
    MAX_FIELD_WIDTH = 320,
    MAX_FIELD_HEIGHT = 240,
    FIELD_WORK = 2702700,
    AUDIO_BATCH = 256,
    AUDIO_READ_LIMIT = 8,
    AUDIO_NUMERATOR = 486000000,
    AUDIO_PERIOD = 10116
};

static const struct retro_input_descriptor paddle_controls[] = {
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, "Move paddle left"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, "Move paddle right"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_START, "Start / restart"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_A, "Start / restart"},
    {0, 0, 0, 0, NULL}
};

static const struct retro_input_descriptor route_controls[] = {
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, "Move left"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, "Move right"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_UP, "Move up"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_DOWN, "Move down"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_START, "Reset puzzle"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_A, "Reset puzzle"},
    {0, 0, 0, 0, NULL}
};

static const struct retro_input_descriptor relay_controls[] = {
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, "Move left"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, "Move right"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_UP, "Move up"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_DOWN, "Move down"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_START, "Restart round"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_A, "Restart round"},
    {0, 0, 0, 0, NULL}
};

static const struct retro_input_descriptor cpu_2048_controls[] = {
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, "Move left"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, "Move right"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_UP, "Move up"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_DOWN, "Move down"},
    {0, 0, 0, 0, NULL}
};

static const struct retro_input_descriptor anarch_controls[] = {
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, "Turn left"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, "Turn right"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_UP, "Move forward"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_DOWN, "Move back"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_A, "Attack / confirm"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_B, "Jump / leave map"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_X, "Previous weapon"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_Y, "Next weapon"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_L, "Strafe left"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_R, "Strafe right"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_SELECT, "Show map while held"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_START, "Menu"},
    {0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_LEFT, RETRO_DEVICE_ID_ANALOG_X, "Turn"},
    {0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_LEFT, RETRO_DEVICE_ID_ANALOG_Y, "Move"},
    {0, 0, 0, 0, NULL}
};

/* A title that takes the whole pad lists here which pad button each RetroPad button is; its left stick is then the
 * main stick. A title without a list has the preview controls: the D-pad, with START or A as the pad's A. */
struct pad_button {
    unsigned id;
    uint32_t button; /* 0 ends the list */
};

static const struct pad_button anarch_buttons[] = {
    {RETRO_DEVICE_ID_JOYPAD_LEFT, GC_PAD_LEFT},
    {RETRO_DEVICE_ID_JOYPAD_RIGHT, GC_PAD_RIGHT},
    {RETRO_DEVICE_ID_JOYPAD_UP, GC_PAD_UP},
    {RETRO_DEVICE_ID_JOYPAD_DOWN, GC_PAD_DOWN},
    {RETRO_DEVICE_ID_JOYPAD_A, GC_PAD_A},
    {RETRO_DEVICE_ID_JOYPAD_B, GC_PAD_B},
    {RETRO_DEVICE_ID_JOYPAD_X, GC_PAD_X},
    {RETRO_DEVICE_ID_JOYPAD_Y, GC_PAD_Y},
    {RETRO_DEVICE_ID_JOYPAD_L, GC_PAD_L_CLICK},
    {RETRO_DEVICE_ID_JOYPAD_R, GC_PAD_R_CLICK},
    {RETRO_DEVICE_ID_JOYPAD_SELECT, GC_PAD_Z},
    {RETRO_DEVICE_ID_JOYPAD_START, GC_PAD_START},
    {0, 0}
};

static const struct retro_input_descriptor no_controls[] = {{0, 0, 0, 0, NULL}};

static const struct admitted_game {
    size_t size;
    unsigned char sha[SHA256_DIGEST_LENGTH];
    gc_profile_id profile;
    unsigned width;
    unsigned height;
    bool directions;
    bool colour; /* false: every pixel of the guest has neutral chroma, and any other is a failure */
    const struct retro_input_descriptor *controls;
    const struct pad_button *buttons; /* NULL: the preview controls */
    const char *native_refusal;
    const char *load_message;
} admitted_games[] = {
    {
        .size = 4460,
        .sha = {
            0x55, 0x65, 0x6b, 0x84, 0xc9, 0x01, 0x6e, 0x3d, 0x15, 0x9f, 0xa6, 0x51, 0xcb, 0x02, 0x4c, 0xcb,
            0x0a, 0x7f, 0x0f, 0x05, 0x8c, 0x04, 0x65, 0xe5, 0x54, 0xd6, 0x3f, 0xfe, 0x21, 0x71, 0x0a, 0xf5
        },
        .profile = GC_PROFILE_HOMEBREW_GX_AUDIO,
        .width = 32,
        .height = 12,
        .directions = false,
        .controls = paddle_controls,
        .native_refusal = "The native machine refused the Paddle demo DOL.",
        .load_message = "Loaded the exact Paddle demo through " GC_HOMEBREW_GX_AUDIO_PROFILE "."
    },
    {
        .size = 1940,
        .sha = {
            0x3c, 0xc6, 0xdb, 0xa2, 0x60, 0xc9, 0xf0, 0x7a, 0xc5, 0xec, 0xcd, 0x8d, 0x26, 0x35, 0x10, 0x48,
            0x00, 0x98, 0x99, 0x1e, 0xa2, 0xa9, 0x28, 0xbf, 0x5d, 0x4a, 0x6d, 0xe7, 0xd9, 0x44, 0xad, 0xaa
        },
        .profile = GC_PROFILE_HOMEBREW_SI,
        .width = 32,
        .height = 12,
        .directions = true,
        .controls = route_controls,
        .native_refusal = "The native machine refused the Route puzzle DOL.",
        .load_message = "Loaded the exact Route puzzle through " GC_HOMEBREW_SI_PROFILE "."
    },
    {
        .size = 10246,
        .sha = {
            0xea, 0xb7, 0x9b, 0x23, 0xfe, 0x69, 0x02, 0xd5, 0x54, 0x98, 0xaf, 0x40, 0x49, 0xcb, 0x5e, 0xe0,
            0x99, 0x98, 0x24, 0x2b, 0x1e, 0xd1, 0xf4, 0xd3, 0xd5, 0xd7, 0xd4, 0x39, 0x78, 0xaf, 0xd9, 0xaa
        },
        .profile = GC_PROFILE_HOMEBREW_CPU,
        .width = 128,
        .height = 128,
        .directions = true,
        .controls = cpu_2048_controls,
        .native_refusal = "The native machine refused the 2048 game DOL.",
        .load_message = "Loaded the exact 2048 game through " GC_HOMEBREW_CPU_PROFILE "."
    },
    {
        .size = 7872,
        .sha = {
            0x1c, 0x2d, 0x21, 0xd7, 0x3b, 0x03, 0x72, 0x18, 0x66, 0xc3, 0x5b, 0x51, 0x19, 0xaa, 0x0e, 0x06,
            0xbb, 0x1f, 0x70, 0x8e, 0x78, 0x2a, 0xf0, 0xdc, 0x43, 0x47, 0x54, 0x0a, 0x12, 0x2b, 0x4c, 0x5e
        },
        .profile = GC_PROFILE_HOMEBREW_PAIRED,
        .width = 32,
        .height = 12,
        .directions = true,
        .controls = relay_controls,
        .native_refusal = "The native machine refused the Vector Relay DOL.",
        .load_message = "Loaded the exact Vector Relay game through " GC_HOMEBREW_PAIRED_PROFILE "."
    },
    {
        .size = 133924,
        .sha = {
            0xbd, 0x89, 0x73, 0x0a, 0x37, 0x40, 0xfe, 0x69, 0x29, 0x21, 0x16, 0xc0, 0x9f, 0x33, 0xf6, 0xdc,
            0x07, 0xa5, 0xb9, 0xab, 0xa5, 0xad, 0xba, 0x43, 0x23, 0xb0, 0xa9, 0xaa, 0xfb, 0x9e, 0x10, 0xf5
        },
        .profile = GC_PROFILE_HOMEBREW_CPU,
        .width = 320,
        .height = 240,
        .directions = true,
        .colour = true,
        .controls = anarch_controls,
        .buttons = anarch_buttons,
        .native_refusal = "The native machine refused the Anarch game DOL.",
        .load_message = "Loaded the exact Anarch game through " GC_HOMEBREW_CPU_PROFILE "."
    }
};

static retro_environment_t environment;
static retro_video_refresh_t video_refresh;
static retro_audio_sample_t audio_sample;
static retro_audio_sample_batch_t audio_batch;
static retro_input_poll_t input_poll;
static retro_input_state_t input_state;
static retro_log_printf_t frontend_log;
static gc_machine *machine;
static const struct admitted_game *active_game;
static gc_audio_cursor audio_cursor;
static uint32_t pixels[MAX_FIELD_WIDTH * MAX_FIELD_HEIGHT];
static unsigned controller = RETRO_DEVICE_JOYPAD;
static bool faulted;
/* Only admitted silent titles need a second machine for atomic frame validation. */
static uint8_t state_dol[256 * 1024];
static size_t state_dol_size;

static bool manual_states(const struct admitted_game *entry) {
    return entry->profile == GC_PROFILE_HOMEBREW_CPU || entry->profile == GC_PROFILE_HOMEBREW_PAIRED;
}

static void diagnostic(enum retro_log_level level, const char *message) {
    if (frontend_log) frontend_log(level, "[GameCubicle] %s\n", message);
    else if (level >= RETRO_LOG_WARN) fprintf(stderr, "[GameCubicle] %s\n", message);
}

static void publish_controls(const struct retro_input_descriptor *controls) {
    if (environment) (void)environment(RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS, (void *)controls);
}

void retro_set_environment(retro_environment_t callback) {
    environment = callback;
    if (active_game) publish_controls(active_game->controls);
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
        .library_version = "0.6.0",
        .valid_extensions = "dol",
        .need_fullpath = false,
        .block_extract = true
    };
}

void retro_get_system_av_info(struct retro_system_av_info *info) {
    const unsigned width = active_game ? active_game->width : FIELD_WIDTH;
    const unsigned height = active_game ? active_game->height : FIELD_HEIGHT;
    *info = (struct retro_system_av_info){
        .geometry = {width, height, width, height, (float)width / height},
        .timing = {60000.0 / 1001.0, (double)AUDIO_NUMERATOR / AUDIO_PERIOD}
    };
}

void retro_set_controller_port_device(unsigned port, unsigned device) {
    if (port == 0) controller = device & RETRO_DEVICE_MASK;
}

static const struct admitted_game *match_game(const struct retro_game_info *game) {
    if (!game || !game->data) return NULL;
    for (size_t i = 0; i < sizeof admitted_games / sizeof admitted_games[0]; ++i) {
        const struct admitted_game *entry = &admitted_games[i];
        if (game->size != entry->size) continue;
        unsigned char sha[SHA256_DIGEST_LENGTH];
        if (SHA256(game->data, game->size, sha) && memcmp(sha, entry->sha, sizeof sha) == 0)
            return entry;
    }
    return NULL;
}

static void clear_output(void) {
    audio_cursor = (gc_audio_cursor){0};
    memset(pixels, 0, sizeof pixels);
    faulted = false;
}

bool retro_load_game(const struct retro_game_info *game) {
    const struct admitted_game *entry = match_game(game);
    if (!entry) {
        diagnostic(RETRO_LOG_ERROR,
                   "This preview accepts only the GameCubicle Paddle, Route, 2048, Vector Relay and Anarch DOLs.");
        return false;
    }
    if (manual_states(entry) && game->size > sizeof state_dol) return false;
    enum retro_pixel_format format = RETRO_PIXEL_FORMAT_XRGB8888;
    if (!environment || !environment(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &format)) {
        diagnostic(RETRO_LOG_ERROR, "The frontend refused XRGB8888 video.");
        return false;
    }
    const gc_create_options options = {
        .struct_size = sizeof options, .profile = entry->profile, .format = GC_CONTENT_DOL
    };
    gc_machine *candidate = NULL;
    if (gc_create_homebrew_ex(&options, game->data, game->size, &candidate) != GC_OK) {
        diagnostic(RETRO_LOG_ERROR, entry->native_refusal);
        return false;
    }
    if (machine) gc_destroy(machine);
    machine = candidate;
    active_game = entry;
    state_dol_size = manual_states(entry) ? game->size : 0;
    if (state_dol_size) memcpy(state_dol, game->data, state_dol_size);
    clear_output();
    publish_controls(entry->controls);
    diagnostic(RETRO_LOG_INFO, entry->load_message);
    return true;
}

void retro_unload_game(void) {
    const bool had_game = active_game != NULL;
    if (machine) gc_destroy(machine);
    machine = NULL;
    active_game = NULL;
    state_dol_size = 0;
    clear_output();
    if (had_game) publish_controls(no_controls);
}

void retro_reset(void) {
    if (!machine) return;
    if (gc_reset(machine) != GC_OK) {
        faulted = true;
        diagnostic(RETRO_LOG_ERROR, "Native reset failed.");
        return;
    }
    clear_output();
}

static bool down(unsigned button) {
    return input_state && input_state(0, RETRO_DEVICE_JOYPAD, 0, button);
}

/* A libretro axis, -32768..32767 or its negation, as the pad's signed offset from neutral. */
static int8_t stick_axis(int value) {
    const int offset = value / 256;
    return (int8_t)(offset < -128 ? -128 : offset > 127 ? 127 : offset);
}

static int left_stick(unsigned id) {
    return input_state ? input_state(0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_LEFT, id) : 0;
}

static bool advance_field(void) {
    gc_pad_port pad = {.struct_size = sizeof pad};
    if (input_poll) input_poll();
    /* The analog pad type is the joypad with sticks: a frontend answers the same button queries. */
    if (controller == RETRO_DEVICE_JOYPAD || controller == RETRO_DEVICE_ANALOG) {
        pad.device = GC_PAD_STANDARD;
        if (active_game->buttons) {
            for (const struct pad_button *map = active_game->buttons; map->button; ++map)
                if (down(map->id)) pad.buttons |= map->button;
            /* libretro's Y grows downward, the pad's upward. */
            pad.stick_x = stick_axis(left_stick(RETRO_DEVICE_ID_ANALOG_X));
            pad.stick_y = stick_axis(-left_stick(RETRO_DEVICE_ID_ANALOG_Y));
        } else {
            if (down(RETRO_DEVICE_ID_JOYPAD_LEFT)) pad.buttons |= GC_PAD_LEFT;
            if (down(RETRO_DEVICE_ID_JOYPAD_RIGHT)) pad.buttons |= GC_PAD_RIGHT;
            if (active_game->directions) {
                if (down(RETRO_DEVICE_ID_JOYPAD_UP)) pad.buttons |= GC_PAD_UP;
                if (down(RETRO_DEVICE_ID_JOYPAD_DOWN)) pad.buttons |= GC_PAD_DOWN;
            }
            if (down(RETRO_DEVICE_ID_JOYPAD_START) || down(RETRO_DEVICE_ID_JOYPAD_A)) pad.buttons |= GC_PAD_A;
        }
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

/* One channel of the sum 298C + ... + 128: floor divided by 256 and clamped to 0..255. The clamp comes first, so no
 * negative number is shifted. */
static uint32_t channel(int sum) {
    return sum < 0 ? 0u : sum >= 256 * 256 ? 255u : (uint32_t)sum >> 8;
}

/* BT.601 studio-range YCbCr to XRGB8888. */
static uint32_t colour_pixel(int luma, int cb, int cr) {
    const int base = 298 * (luma - 16) + 128, d = cb - 128, e = cr - 128;
    return UINT32_C(0xff000000) | channel(base + 409 * e) << 16 | channel(base - 100 * d - 208 * e) << 8 |
        channel(base + 516 * d);
}

static bool convert_frame(const gc_machine *source, uint32_t *output, bool allow_empty) {
    const unsigned width = active_game ? active_game->width : FIELD_WIDTH;
    const unsigned height = active_game ? active_game->height : FIELD_HEIGHT;
    gc_video_info info = {.struct_size = sizeof info};
    static uint8_t yuyv[MAX_FIELD_WIDTH * MAX_FIELD_HEIGHT * 2]; /* too large for the stack */
    const gc_status status = gc_read_video(source, &info, yuyv, sizeof yuyv);
    /* The colour title has two blank fields before it sets up video, and a display shows those black. */
    if ((allow_empty && status == GC_NO_FRAME) ||
        (status == GC_OK && info.flags == GC_VIDEO_BLANK && active_game && active_game->colour)) {
        memset(output, 0, width * height * sizeof *output);
        return true;
    }
    if (status != GC_OK ||
        info.flags || info.format != GC_VIDEO_YUYV422 || info.width != width ||
        info.height != height || info.stride_bytes != 2 * width ||
        info.required_bytes != width * height * 2) return false;
    if (active_game && active_game->colour) {
        /* The bytes are Y0 Cb Y1 Cr: two pixels that share their Cb and Cr. */
        for (size_t n = 0; n < (size_t)width * height; n += 2) {
            const uint8_t *four = yuyv + n * 2;
            output[n] = colour_pixel(four[0], four[1], four[3]);
            output[n + 1] = colour_pixel(four[2], four[1], four[3]);
        }
        return true;
    }
    for (size_t n = 0; n < (size_t)width * height; ++n) {
        const int limited = (int)yuyv[n * 2] - 16;
        /* The titles without colour use neutral Cb and Cr throughout. */
        if (yuyv[n * 2 + 1] != 128) return false;
        const unsigned luma = limited < 0 ? 0u : limited > 219 ? 255u : (unsigned)(298 * limited + 128) / 256u;
        output[n] = UINT32_C(0xff000000) | (luma << 16) | (luma << 8) | luma;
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
    if (machine && !faulted && (!advance_field() || !convert_frame(machine, pixels, false) ||
        (active_game->profile == GC_PROFILE_HOMEBREW_GX_AUDIO && !submit_audio()))) {
        faulted = true;
        diagnostic(RETRO_LOG_ERROR, "The bounded guest advance or output failed.");
    }
    if (video_refresh) {
        const unsigned width = active_game ? active_game->width : FIELD_WIDTH;
        const unsigned height = active_game ? active_game->height : FIELD_HEIGHT;
        video_refresh(pixels, width, height, width * sizeof *pixels);
    }
}

unsigned retro_get_region(void) { return RETRO_REGION_NTSC; }
size_t retro_serialize_size(void) {
    size_t size = 0;
    if (state_dol_size) (void)gc_state_size(machine, &size);
    return size;
}

bool retro_serialize(void *data, size_t size) {
    return state_dol_size && gc_save_state(machine, data, size) == GC_OK;
}

bool retro_unserialize(const void *data, size_t size) {
    if (!data || !state_dol_size || size != retro_serialize_size()) return false;
    const gc_create_options options = {
        .struct_size = sizeof options, .profile = active_game->profile, .format = GC_CONTENT_DOL
    };
    gc_machine *candidate = NULL;
    if (gc_create_homebrew_ex(&options, state_dol, state_dol_size, &candidate) != GC_OK) return false;
    static uint32_t restored[MAX_FIELD_WIDTH * MAX_FIELD_HEIGHT]; /* too large for the stack */
    memset(restored, 0, sizeof restored);
    if (gc_restore_state(candidate, data, size) != GC_OK ||
        !convert_frame(candidate, restored, true)) {
        gc_destroy(candidate);
        return false;
    }
    gc_destroy(machine);
    machine = candidate;
    memcpy(pixels, restored, sizeof pixels);
    faulted = false;
    return true;
}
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
