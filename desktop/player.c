#include "player.h"

#include <CommonCrypto/CommonDigest.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

enum {
    MAX_DOL_SIZE = 64 * 1024,
    DOL_SIZE = 4460,
    FIELD_TICKS = 8108100,
    MODEL_TICKS_PER_RETIRED = 3,
    AUDIO_RATE_NUMERATOR = 486000000,
    AUDIO_PERIOD = 10116,
    READ_FRAMES = 256,
    AUDIO_READ_LIMIT = 8,
    EVENT_LIMIT = 64
};

static const char window_title[] = "GameCubicle — Space: start/restart · ←/→: move · Esc: quit";
static const char admitted_digest[] = "55656b84c9016e3d159fa651cb024ccb0a7f0f058c0465e554d63ffe21710af5";

static bool error(desktop_player *player, const char *operation, const char *detail) {
    (void)snprintf(player->error, sizeof player->error, "%s: %s", operation, detail);
    return false;
}

static bool sdl_error(desktop_player *player, const char *operation) {
    return error(player, operation, SDL_GetError());
}

static bool read_dol(desktop_player *player, const char *path, uint8_t *data, size_t *size) {
    const int fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) return error(player, "open DOL", strerror(errno));
    struct stat st;
    if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode) || st.st_size <= 0 || st.st_size > MAX_DOL_SIZE) {
        close(fd);
        return error(player, "read DOL", "expected a nonempty regular file of at most 64 KiB");
    }
    const size_t length = (size_t)st.st_size;
    size_t offset = 0;
    while (offset < length) {
        ssize_t received = read(fd, data + offset, length - offset);
        if (received < 0 && errno == EINTR) continue;
        if (received <= 0) {
            close(fd);
            return error(player, "read DOL", "file ended early or could not be read");
        }
        offset += (size_t)received;
    }
    uint8_t extra;
    ssize_t excess;
    do {
        excess = read(fd, &extra, 1);
    } while (excess < 0 && errno == EINTR);
    if (close(fd) != 0 || excess != 0) return error(player, "read DOL", "file changed while reading");
    *size = length;
    return true;
}

static bool exact_dol(const uint8_t *data, size_t size) {
    if (size != DOL_SIZE) return false;
    unsigned char digest[CC_SHA256_DIGEST_LENGTH];
    const char digits[] = "0123456789abcdef";
    if (!CC_SHA256(data, (CC_LONG)size, digest)) return false;
    for (size_t n = 0; n < sizeof digest; ++n) {
        if (admitted_digest[2 * n] != digits[digest[n] >> 4] ||
            admitted_digest[2 * n + 1] != digits[digest[n] & 15u]) return false;
    }
    return true;
}

static bool load_game(desktop_player *player, const char *path) {
    uint8_t bytes[MAX_DOL_SIZE];
    size_t size;
    if (!read_dol(player, path, bytes, &size)) return false;
    const gc_create_options options = {
        .struct_size = sizeof options, .format = GC_CONTENT_DOL,
        .profile = GC_PROFILE_HOMEBREW_GX_AUDIO
    };
    gc_machine *candidate = NULL;
    const gc_status status = gc_create_homebrew_ex(&options, bytes, size, &candidate);
    if (status == GC_MALFORMED_CONTENT) return error(player, "load DOL", "malformed content");
    if (status == GC_UNSUPPORTED_CONTENT) return error(player, "load DOL", "unsupported content layout");
    if (status != GC_OK) return error(player, "load DOL", "machine creation failed");
    if (!exact_dol(bytes, size)) {
        gc_destroy(candidate);
        return error(player, "load DOL", "file does not match the admitted game");
    }
    player->machine = candidate;
    return true;
}

bool desktop_open(desktop_player *player, const char *path, SDL_WindowFlags flags,
                  const char *renderer_name) {
    *player = (desktop_player){0};
    if (!load_game(player, path)) return false;
    if (SDL_GetVersion() != SDL_VERSIONNUM(3, 4, 22))
        return error(player, "SDL version", "expected SDL 3.4.22");
    player->sdl_started = true;
    if (!SDL_Init(SDL_INIT_VIDEO)) return sdl_error(player, "initialize video");
    if (!SDL_InitSubSystem(SDL_INIT_AUDIO)) return sdl_error(player, "initialize audio");
    player->window = SDL_CreateWindow(window_title, 768, 288,
                                     flags | SDL_WINDOW_RESIZABLE | SDL_WINDOW_HIGH_PIXEL_DENSITY);
    if (!player->window) return sdl_error(player, "create video window");
    if (!SDL_SetWindowMinimumSize(player->window, DESKTOP_WIDTH, DESKTOP_HEIGHT))
        return sdl_error(player, "set minimum window size");
    player->renderer = SDL_CreateRenderer(player->window, renderer_name);
    if (!player->renderer) return sdl_error(player, "create video renderer");
    player->texture = SDL_CreateTexture(player->renderer, SDL_PIXELFORMAT_XRGB8888,
                                       SDL_TEXTUREACCESS_STREAMING, DESKTOP_WIDTH, DESKTOP_HEIGHT);
    if (!player->texture || !SDL_SetTextureScaleMode(player->texture, SDL_SCALEMODE_NEAREST))
        return sdl_error(player, "create VI texture");
    const SDL_AudioSpec source = {.format = SDL_AUDIO_S16, .channels = 2, .freq = DESKTOP_AUDIO_HZ};
    player->audio = SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &source, NULL, NULL);
    if (!player->audio || !SDL_ResumeAudioStreamDevice(player->audio))
        return sdl_error(player, "open playback stream");
    player->put_pcm = SDL_PutAudioStreamData;
    player->focused = (SDL_GetWindowFlags(player->window) & SDL_WINDOW_INPUT_FOCUS) != 0;
    player->redraw = true;
    return true;
}

void desktop_close(desktop_player *player) {
    if (player->audio) SDL_DestroyAudioStream(player->audio);
    if (player->texture) SDL_DestroyTexture(player->texture);
    if (player->renderer) SDL_DestroyRenderer(player->renderer);
    if (player->window) SDL_DestroyWindow(player->window);
    if (player->sdl_started) SDL_Quit();
    if (player->machine) gc_destroy(player->machine);
    *player = (desktop_player){0};
}

static void key_event(desktop_player *player, const SDL_KeyboardEvent *key) {
    const bool down = key->type == SDL_EVENT_KEY_DOWN;
    if (down && key->repeat) return;
    if (down && key->scancode == SDL_SCANCODE_ESCAPE) player->quit = true;
    if (!player->focused) return;
    uint32_t button;
    switch (key->scancode) {
    case SDL_SCANCODE_LEFT: button = GC_PAD_LEFT; break;
    case SDL_SCANCODE_RIGHT: button = GC_PAD_RIGHT; break;
    case SDL_SCANCODE_SPACE: button = GC_PAD_A; break;
    default: return;
    }
    if (down) {
        if (button == GC_PAD_A && !(player->held & GC_PAD_A))
            player->start_until = player->guest_ticks + 2u * FIELD_TICKS;
        player->held |= button;
    } else {
        player->held &= ~button;
    }
}

bool desktop_poll(desktop_player *player) {
    const SDL_WindowID window = SDL_GetWindowID(player->window);
    if (!window) return sdl_error(player, "read window identity");
    SDL_Event event;
    for (unsigned n = 0; n < EVENT_LIMIT && SDL_PollEvent(&event); ++n) {
        switch (event.type) {
        case SDL_EVENT_QUIT:
            player->quit = true;
            break;
        case SDL_EVENT_WINDOW_CLOSE_REQUESTED:
            if (event.window.windowID == window) player->quit = true;
            break;
        case SDL_EVENT_WINDOW_FOCUS_GAINED:
            if (event.window.windowID == window) player->focused = true;
            break;
        case SDL_EVENT_WINDOW_FOCUS_LOST:
            if (event.window.windowID == window) {
                player->focused = false;
                player->held = 0;
                player->start_until = 0;
            }
            break;
        case SDL_EVENT_WINDOW_EXPOSED:
        case SDL_EVENT_WINDOW_PIXEL_SIZE_CHANGED:
            if (event.window.windowID == window) player->redraw = true;
            break;
        case SDL_EVENT_KEY_DOWN:
        case SDL_EVENT_KEY_UP:
            if (event.key.windowID == window) key_event(player, &event.key);
            break;
        default:
            break;
        }
        if (player->quit) break;
    }
    return true;
}

bool desktop_step(desktop_player *player, uint32_t budget) {
    if (player->quit) return true;
    if (budget > DESKTOP_WORK_LIMIT) return error(player, "guest work", "iteration cap exceeded");
    const gc_pad_port pad = {
        .struct_size = sizeof pad, .device = GC_PAD_STANDARD,
        .buttons = player->held | (player->guest_ticks < player->start_until ? GC_PAD_A : 0u)
    };
    if (gc_set_pad_port(player->machine, 0, &pad) != GC_OK)
        return error(player, "guest input", "port 0 refused pad state");
    while (budget) {
        gc_progress progress;
        const uint32_t work = budget < GC_MAX_BUDGET ? budget : GC_MAX_BUDGET;
        if (gc_advance(player->machine, work, &progress) != GC_OK)
            return error(player, "guest advance", "work request refused");
        if (progress.stop != GC_BUDGET_EXHAUSTED || progress.retired != work) {
            (void)snprintf(player->error, sizeof player->error,
                           "guest stopped or stalled (stop %u, PC %08x)",
                           (unsigned)progress.stop, progress.pc);
            return false;
        }
        player->guest_ticks += (uint64_t)progress.retired * MODEL_TICKS_PER_RETIRED;
        budget -= progress.retired;
    }
    return true;
}

bool desktop_audio(desktop_player *player) {
    gc_audio_info ring = {.struct_size = sizeof ring};
    if (gc_query_audio(player->machine, &ring) != GC_OK || ring.refused_blocks)
        return error(player, "guest audio", "audio ring status or DMA refusal");
    if (player->cursor.generation != ring.generation) {
        if (!SDL_ClearAudioStream(player->audio)) return sdl_error(player, "clear old audio");
        if (player->cursor.generation) {
            player->field_serial = 0;
            gc_guest_time time = {.struct_size = sizeof time};
            if (gc_read_guest_time(player->machine, &time) != GC_OK)
                return error(player, "guest audio", "reset clock unavailable");
            player->guest_ticks = time.ticks;
            player->start_until = 0;
            player->redraw = true;
        }
        player->cursor = (gc_audio_cursor){ring.generation, ring.oldest_serial};
    }
    if (player->cursor.serial < ring.oldest_serial)
        return error(player, "guest audio", "playback fell behind the retained frames");
    const int queued = SDL_GetAudioStreamQueued(player->audio);
    if (queued < 0) return sdl_error(player, "read playback queue");
    const size_t frame_bytes = 2 * sizeof(int16_t);
    if ((size_t)queued > DESKTOP_AUDIO_FRAMES * frame_bytes || (size_t)queued % frame_bytes)
        return error(player, "playback queue", "invalid queue size");
    size_t free_frames = DESKTOP_AUDIO_FRAMES - (size_t)queued / frame_bytes;
    for (unsigned n = 0; n < AUDIO_READ_LIMIT && free_frames && player->cursor.serial < ring.end_serial; ++n) {
        int16_t samples[2 * READ_FRAMES];
        const size_t capacity = free_frames < READ_FRAMES ? free_frames : READ_FRAMES;
        gc_audio_read_info info = {.struct_size = sizeof info};
        if (gc_read_audio(player->machine, player->cursor, &info, samples, capacity) != GC_OK ||
            !info.frames_read || info.frames_read > capacity || info.lost_frames ||
            info.first_frame_serial != player->cursor.serial ||
            info.next_serial != player->cursor.serial + info.frames_read ||
            info.rate_numerator != AUDIO_RATE_NUMERATOR || info.ticks_per_frame != AUDIO_PERIOD ||
            (info.source_kind != GC_AUDIO_SOURCE_PCM && info.source_kind != GC_AUDIO_SOURCE_DISABLED))
            return error(player, "guest audio", "unexpected cursor or PCM format");
        if (!player->put_pcm(player->audio, samples, (int)(info.frames_read * frame_bytes)))
            return sdl_error(player, "queue playback PCM");
        player->cursor.serial = info.next_serial;
        free_frames -= info.frames_read;
    }
    return true;
}

static uint32_t component(int value) {
    if (value <= 0) return 0;
    if (value >= 255 * 256) return 255;
    return (uint32_t)(value / 256);
}

static uint32_t pixel(unsigned y, int cb, int cr) {
    const int luma = 298 * ((int)y - 16) + 128;
    return component(luma + 409 * cr) << 16 |
           component(luma - 100 * cb - 208 * cr) << 8 |
           component(luma + 516 * cb);
}

bool desktop_present(desktop_player *player) {
    gc_video_info field = {.struct_size = sizeof field};
    const gc_status status = gc_query_video(player->machine, &field);
    if (status != GC_OK && status != GC_NO_FRAME) return error(player, "guest video", "VI query refused");
    if (status == GC_OK && field.field_serial != player->field_serial) {
        uint8_t yuyv[DESKTOP_WIDTH * DESKTOP_HEIGHT * 2];
        uint32_t rgb[DESKTOP_WIDTH * DESKTOP_HEIGHT];
        if (field.flags || field.format != GC_VIDEO_YUYV422 || field.width != DESKTOP_WIDTH ||
            field.height != DESKTOP_HEIGHT || field.stride_bytes != 2 * DESKTOP_WIDTH ||
            field.required_bytes != sizeof yuyv ||
            gc_read_video(player->machine, &field, yuyv, sizeof yuyv) != GC_OK)
            return error(player, "guest video", "unexpected VI field");
        for (size_t n = 0; n < sizeof yuyv; n += 4) {
            const int cb = (int)yuyv[n + 1] - 128;
            const int cr = (int)yuyv[n + 3] - 128;
            rgb[n / 2] = pixel(yuyv[n], cb, cr);
            rgb[n / 2 + 1] = pixel(yuyv[n + 2], cb, cr);
        }
        if (!SDL_UpdateTexture(player->texture, NULL, rgb, DESKTOP_WIDTH * (int)sizeof *rgb))
            return sdl_error(player, "upload VI field");
        player->field_serial = field.field_serial;
        player->redraw = true;
    }
    if (!player->redraw) return true;
    int width, height;
    if (!SDL_GetRenderOutputSize(player->renderer, &width, &height))
        return sdl_error(player, "read drawable size");
    int scale = width / DESKTOP_WIDTH;
    if (height / DESKTOP_HEIGHT < scale) scale = height / DESKTOP_HEIGHT;
    if (scale < 1) return true;
    const int w = DESKTOP_WIDTH * scale, h = DESKTOP_HEIGHT * scale;
    const SDL_FRect destination = {(float)((width - w) / 2), (float)((height - h) / 2), (float)w, (float)h};
    if (!SDL_SetRenderDrawColor(player->renderer, 0, 0, 0, 255) ||
        !SDL_RenderClear(player->renderer) ||
        (player->field_serial && !SDL_RenderTexture(player->renderer, player->texture, NULL, &destination)) ||
        !SDL_RenderPresent(player->renderer))
        return sdl_error(player, "present VI field");
    player->redraw = false;
    return true;
}
