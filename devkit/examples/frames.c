/* Developer kit example for the platform layer. Original project text. Plays the 14 frames of the guest contract in
 * tools/platform_reference.py: each frame's picture is drawn in two halves with more than a field between them, the
 * buttons are read in the middle, frame 7 takes longer than a frame, and every present is logged with them as
 * "F nn mmmm tttttttt" (frame, button mask, time base low word).
 *
 * With GC_FRAMES_TEAR defined it carries one planted bug: it asks for the back buffer once and keeps drawing into
 * that pointer, so every other frame is drawn into the picture on screen. */
#include <stdint.h>
#include <stdlib.h>
#include "gc_platform.h"

#define FRAMES 14u
#define SOLID_ROWS 192
#define HALF_ROWS 120
#define BAR_WIDTH 40
#define BARS 8
#define LONG_FRAME 7u
#define MID_TICKS 700000u   /* time base ticks; a field is 675675 */
#define LONG_TICKS 1700000u /* more than a frame of 1351350 */
#define TAIL_TICKS 1400000u

/* The C99 minimum widths of the fast types (7.18.1.3). int_fast16_t may be 16 bits wide, as it is here: it can
 * count pixels of a row and rows of the picture, but not the 76800 pixels of a buffer. */
_Static_assert(sizeof(int_fast8_t) * __CHAR_BIT__ >= 8, "int_fast8_t is at least 8 bits");
_Static_assert(sizeof(uint_fast8_t) * __CHAR_BIT__ >= 8, "uint_fast8_t is at least 8 bits");
_Static_assert(sizeof(int_fast16_t) * __CHAR_BIT__ >= 16, "int_fast16_t is at least 16 bits");
_Static_assert(sizeof(uint_fast16_t) * __CHAR_BIT__ >= 16, "uint_fast16_t is at least 16 bits");

static const uint8_t bar_colours[BARS][3] = {{255, 255, 255}, {255, 255, 0}, {0, 255, 255}, {0, 255, 0},
                                             {255, 0, 255},   {255, 0, 0},   {0, 0, 255},   {0, 0, 0}};
static uint16_t bar_even[BARS], bar_odd[BARS];

/* Rows first to end - 1 of frame n. */
static void draw(uint16_t *picture, uint32_t n, int_fast16_t first, int_fast16_t end) {
    uint16_t even, odd;
    uint16_t *pixel = picture + (uint32_t)first * GC_VIDEO_WIDTH;
    gc_video_colour((uint8_t)(17u * n + 40u), (uint8_t)(53u * n + 80u), (uint8_t)(101u * n + 120u), &even, &odd);
    for (int_fast16_t y = first; y < end; y++)
        for (int_fast16_t x = 0; x < (int_fast16_t)GC_VIDEO_WIDTH; x++) {
            if (y < SOLID_ROWS) {
                *pixel++ = (x & 1) ? odd : even;
            } else {
                const uint_fast8_t bar = (uint_fast8_t)(((uint32_t)(x / BAR_WIDTH) + n) % BARS);
                *pixel++ = (x & 1) ? bar_odd[bar] : bar_even[bar];
            }
        }
}

static void wait_ticks(uint32_t ticks) {
    const uint32_t start = gc_time_ticks();
    while (gc_time_ticks() - start < ticks) {
    }
}

static void hex(char *out, uint32_t value, int_fast8_t digits) {
    while (digits--) *out++ = "0123456789abcdef"[(value >> (4 * digits)) & 15u];
}

static void log_present(uint32_t n, uint32_t mask, uint32_t ticks) {
    char line[] = "F 00 0000 00000000\n";
    line[2] = (char)('0' + n / 10u);
    line[3] = (char)('0' + n % 10u);
    hex(line + 5, mask, 4);
    hex(line + 10, ticks, 8);
    gc_log(line);
}

int main(void) {
    gc_platform_init();
    for (uint_fast8_t i = 0; i < BARS; i++)
        gc_video_colour(bar_colours[i][0], bar_colours[i][1], bar_colours[i][2], &bar_even[i], &bar_odd[i]);
#ifdef GC_FRAMES_TEAR
    uint16_t *const kept = gc_video_back(); /* the planted bug: never asked again */
#endif
    for (uint32_t n = 0; n < FRAMES; n++) {
#ifdef GC_FRAMES_TEAR
        uint16_t *const picture = kept;
#else
        uint16_t *const picture = gc_video_back();
#endif
        draw(picture, n, 0, HALF_ROWS);
        wait_ticks(MID_TICKS);
        const uint32_t mask = gc_pad_buttons(); /* a poll of this frame has happened by now */
        draw(picture, n, HALF_ROWS, (int_fast16_t)GC_VIDEO_HEIGHT);
        if (n == LONG_FRAME) wait_ticks(LONG_TICKS);
        gc_video_present();
        log_present(n, mask, gc_time_ticks());
    }
    wait_ticks(TAIL_TICKS);
    return 0;
}
