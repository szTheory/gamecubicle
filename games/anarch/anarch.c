/* Anarch on the GameCubicle developer kit: the one project-owned platform file. Original project text.
 *
 * The game is the unmodified upstream source in third_party/anarch/; everything it asks of a platform is here. The
 * guest image and the host build of the expected frames (tests/anarch_host.c) both compile this file.
 *
 * Picture. The game draws 160x120, and SFG_setPixel writes each game pixel as a 2x2 block of the layer's 320x240
 * buffer.
 * Time. One call of SFG_mainLoopBody is one step of 1/30 s of game time, and each step is shown for one NTSC frame.
 * A frame whose work overruns is shown late (slow motion); the game never takes extra steps.
 * No sound is made and nothing is stored.
 *
 * The order in a frame: read the pad, take the back buffer, run the game, present, then publish the work time and the
 * number of frames presented in the result block (check words 1 and 0). The result magic is never written.
 *
 * ANARCH_SLOW_FRAME=N is a planted fault for the harness: the frame that follows N presented frames waits more than
 * three fields before its present, and the published work time holds the wait. */
#include "gc_platform.h"
#include "gc_result.h"

#define SFG_FPS 30
#define SFG_SCREEN_RESOLUTION_X 160
#define SFG_SCREEN_RESOLUTION_Y 120
#define SFG_RAYCASTING_SUBSAMPLE 2
#define SFG_CAN_EXIT 0
#include "game.h"

#define RESULT_CHECK ((volatile uint32_t *)(GC_RESULT_ADDRESS + GC_RESULT_CHECK_OFFSET))
#define SLOW_TICKS 2100000u /* a field is about 675675 ticks of the time base */
#define STICK_DEAD 40       /* counts from the centre that the main stick ignores, on each axis */

static uint16_t yuyv[256][2]; /* the game's palette as halfword pairs of the layer */
static uint16_t *back;        /* the buffer being drawn */
static uint32_t buttons;      /* the pad as read at the start of the frame */
static uint32_t stick;        /* the D-pad buttons the main stick of that poll stands for */
static uint32_t presented;    /* frames presented so far */

/* The main stick as D-pad buttons: an axis counts once it is more than STICK_DEAD counts from the centre byte 0x80.
 * X above the centre is right and Y above it is up (hardware-unverified). */
static uint32_t stick_buttons(uint32_t sticks) {
    const int32_t x = (int32_t)(sticks >> 8 & 0xFFu) - 0x80, y = (int32_t)(sticks & 0xFFu) - 0x80;
    return (x > STICK_DEAD ? GC_BUTTON_RIGHT : x < -STICK_DEAD ? GC_BUTTON_LEFT : 0u) |
           (y > STICK_DEAD ? GC_BUTTON_UP : y < -STICK_DEAD ? GC_BUTTON_DOWN : 0u);
}

/* Which pad button is which game key. B is jump while playing and cancel everywhere else: the map is left with cancel.
 * On the level-done screen right and strafe right would call the save hook and make the next level say "saved",
 * although nothing is stored, so they are not reported there; left and strafe left still go on. The main stick counts
 * as the D-pad, under the same rule. */
int8_t SFG_keyPressed(uint8_t key) {
    const int playing = SFG_game.state == SFG_GAME_STATE_PLAYING;
    const int won = SFG_game.state == SFG_GAME_STATE_WIN;
    uint32_t button = 0;
    switch (key) {
    case SFG_KEY_UP: button = GC_BUTTON_UP; break;
    case SFG_KEY_DOWN: button = GC_BUTTON_DOWN; break;
    case SFG_KEY_LEFT: button = GC_BUTTON_LEFT; break;
    case SFG_KEY_RIGHT: button = won ? 0u : GC_BUTTON_RIGHT; break;
    case SFG_KEY_A: button = GC_BUTTON_A; break;
    case SFG_KEY_B: button = playing ? 0u : GC_BUTTON_B; break;
    case SFG_KEY_JUMP: button = playing ? GC_BUTTON_B : 0u; break;
    case SFG_KEY_STRAFE_LEFT: button = GC_BUTTON_L_CLICK; break;
    case SFG_KEY_STRAFE_RIGHT: button = won ? 0u : GC_BUTTON_R_CLICK; break;
    case SFG_KEY_MAP: button = GC_BUTTON_Z; break;
    case SFG_KEY_NEXT_WEAPON: button = GC_BUTTON_Y; break;
    case SFG_KEY_PREVIOUS_WEAPON: button = GC_BUTTON_X; break;
    case SFG_KEY_MENU: button = GC_BUTTON_START; break;
    default: break; /* no button for C, free look or weapon cycling */
    }
    return ((buttons | stick) & button) != 0;
}

void SFG_getMouseOffset(int16_t *x, int16_t *y) {
    (void)x;
    (void)y;
}

/* Always one step ahead of the last frame: every call of SFG_mainLoopBody takes exactly one step. */
uint32_t SFG_getTimeMs(void) { return SFG_game.frameTime + SFG_MS_PER_FRAME; }

void SFG_sleepMs(uint16_t timeMs) { (void)timeMs; }

static inline void SFG_setPixel(uint16_t x, uint16_t y, uint8_t colorIndex) {
    uint16_t *p = back + (uint32_t)y * 2u * GC_VIDEO_WIDTH + (uint32_t)x * 2u;
    p[0] = p[GC_VIDEO_WIDTH] = yuyv[colorIndex][0];
    p[1] = p[GC_VIDEO_WIDTH + 1u] = yuyv[colorIndex][1];
}

void SFG_playSound(uint8_t soundIndex, uint8_t volume) {
    (void)soundIndex;
    (void)volume;
}

void SFG_setMusic(uint8_t value) { (void)value; }

void SFG_processEvent(uint8_t event, uint8_t data) {
    (void)event;
    (void)data;
}

void SFG_save(uint8_t data[SFG_SAVE_SIZE]) { (void)data; }

/* 0: there is no persistent storage. The game then opens every level in its menu. */
uint8_t SFG_load(uint8_t data[SFG_SAVE_SIZE]) {
    (void)data;
    return 0;
}

/* The palette is RGB565; the 5 and 6 bit channels are widened to 8 by repeating their high bits. */
static void make_colours(void) {
    for (uint32_t i = 0; i < 256u; i++) {
        const uint32_t c = paletteRGB565[i];
        const uint32_t r = c >> 11, g = (c >> 5) & 63u, b = c & 31u;
        gc_video_colour((uint8_t)(r << 3 | r >> 2), (uint8_t)(g << 2 | g >> 4), (uint8_t)(b << 3 | b >> 2),
                        &yuyv[i][0], &yuyv[i][1]);
    }
}

static void anarch_boot(void) {
    gc_platform_init();
    make_colours();
    SFG_init();
}

static void anarch_frame(void) {
    buttons = gc_pad_buttons();
    stick = stick_buttons(gc_pad_sticks()); /* after the buttons: the stick of the same poll */
    back = gc_video_back();
    const uint32_t start = gc_time_ticks();
    SFG_mainLoopBody();
#ifdef ANARCH_SLOW_FRAME
    if (presented == ANARCH_SLOW_FRAME) {
        const uint32_t from = gc_time_ticks();
        while (gc_time_ticks() - from < SLOW_TICKS) {
        }
    }
#endif
    const uint32_t work = gc_time_ticks() - start;
    gc_video_present();
    ++presented;
#ifdef __powerpc__
    RESULT_CHECK[1] = work;
    RESULT_CHECK[0] = presented; /* last: a reader that sees the new count sees this frame's work time */
#else
    (void)work;
#endif
}

#ifdef __powerpc__
int main(void) {
    anarch_boot();
    for (;;) anarch_frame();
}
#endif
