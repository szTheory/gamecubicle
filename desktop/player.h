#ifndef GAMECUBICLE_DESKTOP_PLAYER_H
#define GAMECUBICLE_DESKTOP_PLAYER_H

#include <SDL3/SDL.h>
#include <gamecubicle/gamecubicle.h>

enum {
    DESKTOP_WIDTH = 32,
    DESKTOP_HEIGHT = 12,
    DESKTOP_WORK_LIMIT = 32 * GC_MAX_BUDGET,
    DESKTOP_AUDIO_FRAMES = 8192,
    DESKTOP_AUDIO_HZ = 48043
};

typedef struct desktop_player {
    gc_machine *machine;
    SDL_Window *window;
    SDL_Renderer *renderer;
    SDL_Texture *texture;
    SDL_AudioStream *audio;
    bool (*put_pcm)(SDL_AudioStream *, const void *, int);
    gc_audio_cursor cursor;
    uint64_t guest_ticks, field_serial, start_until;
    uint32_t held;
    bool focused, redraw, quit, sdl_started;
    char error[256];
} desktop_player;

bool desktop_open(desktop_player *player, const char *path, SDL_WindowFlags flags,
                  const char *renderer_name);
void desktop_close(desktop_player *player);
bool desktop_poll(desktop_player *player);
bool desktop_step(desktop_player *player, uint32_t budget);
bool desktop_audio(desktop_player *player);
bool desktop_present(desktop_player *player);

#endif
