/* Background integration test of the normal SDL player's installed boundary. */
#include "player.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { FIELD_TICKS = 8108100, STATE_SLACK = 12000, CUE_FRAMES = 4800, END_FIELD = 102 };

typedef struct observation {
    unsigned guest_cue, playback_cue;
    uint64_t guest_cursor;
    size_t max_queue_bytes;
} observation;

static bool bad(const char *name) {
    fprintf(stderr, "desktop_smoke:%s\n", name);
    return false;
}

static bool focus(desktop_player *player, bool active) {
    SDL_Event event = {0};
    event.window.type = active ? SDL_EVENT_WINDOW_FOCUS_GAINED : SDL_EVENT_WINDOW_FOCUS_LOST;
    event.window.windowID = SDL_GetWindowID(player->window);
    return SDL_PushEvent(&event) && desktop_poll(player);
}

static bool key(desktop_player *player, SDL_Scancode scan, bool down) {
    SDL_Event event = {0};
    event.key.type = down ? SDL_EVENT_KEY_DOWN : SDL_EVENT_KEY_UP;
    event.key.windowID = SDL_GetWindowID(player->window);
    event.key.scancode = scan;
    return SDL_PushEvent(&event) && desktop_poll(player);
}

static bool advance(desktop_player *player, uint64_t target) {
    while (player->guest_ticks < target) {
        const uint64_t left = (target - player->guest_ticks) / 3;
        const uint32_t work = left < DESKTOP_WORK_LIMIT ? (uint32_t)left : DESKTOP_WORK_LIMIT;
        if (!work || !desktop_poll(player) || !desktop_step(player, work)) return false;
    }
    return player->guest_ticks == target;
}

static unsigned word(const unsigned char *bytes) {
    return (unsigned)bytes[0] << 24 | (unsigned)bytes[1] << 16 |
           (unsigned)bytes[2] << 8 | bytes[3];
}

static bool check_state(desktop_player *player, unsigned paddle, unsigned round, unsigned event) {
    unsigned char mailbox[32];
    return gc_read_memory(player->machine, 0x80011400u, mailbox, sizeof mailbox) == GC_OK &&
           word(mailbox) == 0x47434450u && word(mailbox + 8) == paddle &&
           word(mailbox + 24) == round && word(mailbox + 28) == event;
}

static bool check_picture(desktop_player *player, bool wrong) {
    /* Inspect the nearest-scaled ready field in the SDL software renderer.
     * The ball at guest (6,2) is white, the field at (4,4) is black. */
    SDL_Surface *image = SDL_RenderReadPixels(player->renderer, NULL);
    if (!image) return false;
    const int scale = image->w / DESKTOP_WIDTH < image->h / DESKTOP_HEIGHT ?
                      image->w / DESKTOP_WIDTH : image->h / DESKTOP_HEIGHT;
    const int x = (image->w - scale * DESKTOP_WIDTH) / 2;
    const int y = (image->h - scale * DESKTOP_HEIGHT) / 2;
    Uint8 r, g, b;
    bool ok = scale >= 1 &&
              SDL_ReadSurfacePixel(image, x + 6 * scale, y + 2 * scale, &r, &g, &b, NULL) &&
              r == (wrong ? 254 : 255) && g == 255 && b == 255 &&
              SDL_ReadSurfacePixel(image, x + 4 * scale, y + 4 * scale, &r, &g, &b, NULL) &&
              r == 0 && g == 0 && b == 0;
    SDL_DestroySurface(image);
    return ok;
}

static bool observe_audio(desktop_player *player, observation *o, bool suppress_guest) {
    gc_audio_info ring = {.struct_size = sizeof ring};
    if (gc_query_audio(player->machine, &ring) != GC_OK || ring.oldest_serial > o->guest_cursor)
        return bad("guest_audio_cursor");
    while (o->guest_cursor < ring.end_serial) {
        int16_t pcm[512];
        gc_audio_read_info info = {.struct_size = sizeof info};
        if (gc_read_audio(player->machine, (gc_audio_cursor){ring.generation, o->guest_cursor},
                          &info, pcm, 256) != GC_OK || !info.frames_read)
            return bad("guest_audio_source");
        if (info.source_kind == GC_AUDIO_SOURCE_PCM && !suppress_guest)
            o->guest_cue += info.frames_read;
        o->guest_cursor = info.next_serial;
    }
    if (!desktop_audio(player)) return false;
    const int queued = SDL_GetAudioStreamQueued(player->audio);
    if (queued < 0 || (size_t)queued > 4u * DESKTOP_AUDIO_FRAMES)
        return bad("audio_queue_limit");
    if ((size_t)queued > o->max_queue_bytes) o->max_queue_bytes = (size_t)queued;
    for (;;) {
        int16_t pcm[512];
        int got = SDL_GetAudioStreamData(player->audio, pcm, sizeof pcm);
        if (got < 0 || got % 4) return bad("audio_stream_read");
        if (!got) break;
        for (int frame = 0; frame < got / 4; ++frame) {
            int expected = 0;
            if (o->playback_cue < CUE_FRAMES && (o->playback_cue || pcm[2 * frame] == -7680)) {
                unsigned phase = o->playback_cue % 96u;
                unsigned rise = phase < 48u ? phase : 96u - phase;
                expected = ((int)rise - 24) * 320;
                ++o->playback_cue;
            }
            if (pcm[2 * frame] != expected || pcm[2 * frame + 1] != expected)
                return bad("playback_samples");
        }
    }
    return true;
}

static bool input_at(desktop_player *p, unsigned field) {
    switch (field) {
    case 1: return key(p, SDL_SCANCODE_LEFT, true);
    case 2: return key(p, SDL_SCANCODE_LEFT, false) && key(p, SDL_SCANCODE_SPACE, true);
    case 3: return key(p, SDL_SCANCODE_SPACE, false);
    case 75: return key(p, SDL_SCANCODE_RIGHT, true) && key(p, SDL_SCANCODE_SPACE, true);
    case 76: return key(p, SDL_SCANCODE_SPACE, false);
    case 81: return key(p, SDL_SCANCODE_RIGHT, false);
    default: return true;
    }
}

static bool reject_pcm(SDL_AudioStream *stream, const void *bytes, int size) {
    (void)stream;
    (void)bytes;
    (void)size;
    return SDL_SetError("injected SDL PCM refusal");
}

static bool replace_first_word(desktop_player *player, const char *path, unsigned char opcode) {
    unsigned char image[64 * 1024];
    FILE *file = fopen(path, "rb");
    if (!file) return false;
    const size_t size = fread(image, 1, sizeof image, file);
    bool ok = feof(file) && !ferror(file) && size >= 256;
    if (fclose(file) != 0 || !ok) return false;
    const size_t entry_file_offset = word(image);
    if (entry_file_offset < 256 || entry_file_offset > size - 4) return false;
    image[entry_file_offset] = opcode;
    memset(image + entry_file_offset + 1, 0, 3);
    if (gc_load_homebrew(player->machine, GC_CONTENT_DOL, image, size) != GC_OK ||
        !desktop_audio(player)) return false;
    player->quit = false;
    return true;
}

static bool check_failure_paths(desktop_player *player, const char *path) {
    if (!desktop_step(player, DESKTOP_WORK_LIMIT)) return bad("harness_queue_source");
    player->put_pcm = reject_pcm;
    const uint64_t cursor_before = player->cursor.serial;
    if (desktop_audio(player) || strstr(player->error, "injected SDL PCM refusal") == NULL ||
        player->cursor.serial != cursor_before) return bad("audio_queue_refusal");
    player->put_pcm = SDL_PutAudioStreamData;
    player->error[0] = '\0';

    if (!replace_first_word(player, path, 0) || desktop_step(player, DESKTOP_WORK_LIMIT) ||
        !strstr(player->error, "guest stopped") || player->guest_ticks) return bad("guest_fault");
    player->error[0] = '\0';

    /* The test-only DOL replacement remains at entry forever and still retires
     * branch instructions. The host must return from the cap and service quit. */
    if (!replace_first_word(player, path, 0x48) || !desktop_step(player, DESKTOP_WORK_LIMIT) ||
        player->guest_ticks != (uint64_t)DESKTOP_WORK_LIMIT * 3) return bad("stalled_guest_bound");
    SDL_Event quit = {.type = SDL_EVENT_QUIT};
    const uint64_t before_quit = player->guest_ticks;
    if (!SDL_PushEvent(&quit)) return bad("harness_push_quit");
    /* A prior iteration can leave SDL's poll sentinel before the new event. */
    if (!desktop_poll(player) || (!player->quit && !desktop_poll(player)) || !player->quit ||
        !desktop_step(player, DESKTOP_WORK_LIMIT) || player->guest_ticks != before_quit)
        return bad("stalled_guest_quit");
    return true;
}

static bool replay(desktop_player *player, const char *path, const char *control) {
    if (SDL_AudioStreamDevicePaused(player->audio)) return bad("muted_device");
    /* The real dummy playback opened above also exercises start and cleanup.
     * Use a same-format SDL stream for readable, driver-independent PCM. */
    SDL_DestroyAudioStream(player->audio);
    const SDL_AudioSpec format = {.format = SDL_AUDIO_S16, .channels = 2, .freq = DESKTOP_AUDIO_HZ};
    player->audio = SDL_CreateAudioStream(&format, &format);
    if (!player->audio) return bad("readable_audio_stream");
    if (strcmp(control, "muted") == 0 && !SDL_SetAudioStreamGain(player->audio, 0))
        return bad("harness_gain");
    observation actual = {0};
    if (!focus(player, true)) return bad("focus_gain");
    for (unsigned field = 0; field <= END_FIELD; ++field) {
        const uint64_t tick = (uint64_t)field * FIELD_TICKS;
        if (!advance(player, tick) || !desktop_present(player)) return false;
        if (field == 1 && !check_picture(player, strcmp(control, "pixels") == 0)) return bad("pixels");
        if (!input_at(player, field) || !advance(player, tick + STATE_SLACK) ||
            !observe_audio(player, &actual, strcmp(control, "missing-cue") == 0)) return false;
        switch (field) {
        case 2:
            if (!check_state(player, strcmp(control, "state") == 0 ? 8u : 7u, 0, 0)) return bad("state");
            break;
        case 3: if (!check_state(player, 7, 1, 1)) return bad("start"); break;
        case 27: if (!check_state(player, 7, 1, 2)) return bad("return"); break;
        case 75: if (!check_state(player, 7, 1, 3)) return bad("first_miss"); break;
        case 76: if (!check_state(player, 8, 2, 1)) return bad("restart"); break;
        case 77: if (!check_state(player, 9, 2, 0)) return bad("intermediate"); break;
        case 100: if (!check_state(player, 13, 2, 3)) return bad("second_miss"); break;
        default: break;
        }
    }
    if (actual.guest_cue != CUE_FRAMES) return bad("missing_guest_cue");
    if (actual.playback_cue != CUE_FRAMES) return bad("muted_delivery");
    if (!actual.max_queue_bytes) return bad("audio_queue_empty");

    int16_t stale[2] = {7, 7};
    if (!SDL_PutAudioStreamData(player->audio, stale, sizeof stale) || gc_reset(player->machine) != GC_OK)
        return bad("harness_reset");
    if (strcmp(control, "stale") != 0 && !desktop_audio(player)) return false;
    if (SDL_GetAudioStreamQueued(player->audio) != 0 || player->cursor.serial ||
        player->guest_ticks || player->field_serial) return bad("stale_audio");
    if (!key(player, SDL_SCANCODE_RIGHT, true) || !focus(player, false) || player->held || player->start_until)
        return bad("focus_clear");
    if (desktop_step(player, DESKTOP_WORK_LIMIT + 1u) || player->guest_ticks)
        return bad("work_limit");
    if (!key(player, SDL_SCANCODE_ESCAPE, true) || !player->quit ||
        !desktop_step(player, DESKTOP_WORK_LIMIT) || player->guest_ticks) return bad("quit");
    player->quit = false;
    if (!check_failure_paths(player, path)) return false;
    printf("desktop_smoke_pass fields=%u pcm_frames=%u max_queue_bytes=%zu work_limit=%u\n",
           END_FIELD, actual.playback_cue, actual.max_queue_bytes, DESKTOP_WORK_LIMIT);
    return true;
}

int main(int argc, char **argv) {
    if (argc < 2 || argc > 3) {
        bad("harness_arguments");
        return EXIT_FAILURE;
    }
    const char *control = argc == 3 ? argv[2] : "";
    if (argc == 3 && strcmp(control, "pixels") && strcmp(control, "state") &&
        strcmp(control, "muted") && strcmp(control, "stale") && strcmp(control, "missing-cue")) {
        bad("harness_control");
        return EXIT_FAILURE;
    }
    desktop_player player;
    bool ok = desktop_open(&player, argv[1], SDL_WINDOW_HIDDEN, "software");
    if (ok) ok = replay(&player, argv[1], control);
    if (!ok && player.error[0]) fprintf(stderr, "desktop_smoke:%s\n", player.error);
    desktop_close(&player);
    return ok ? EXIT_SUCCESS : EXIT_FAILURE;
}
