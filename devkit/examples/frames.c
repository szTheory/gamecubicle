/* Developer kit example for the platform layer. Original project text. Draws frame 0 of the picture stated in
 * tools/platform_reference.py, presents it and holds it for more than two fields. */
#include <stdint.h>
#include "gc_platform.h"

#define SOLID_ROWS 192u
#define BAR_WIDTH 40u
#define BARS 8u
#define HOLD_TICKS 1400000u /* time base ticks; a field is 675675 */

static const uint8_t bar_colours[BARS][3] = {{255, 255, 255}, {255, 255, 0}, {0, 255, 255}, {0, 255, 0},
                                             {255, 0, 255},   {255, 0, 0},   {0, 0, 255},   {0, 0, 0}};
static uint16_t bar_even[BARS], bar_odd[BARS];

static void draw(uint16_t *pixel, uint32_t n) {
    uint16_t even, odd;
    gc_video_colour((uint8_t)(17u * n + 40u), (uint8_t)(53u * n + 80u), (uint8_t)(101u * n + 120u), &even, &odd);
    for (uint32_t y = 0; y < SOLID_ROWS; y++)
        for (uint32_t x = 0; x < GC_VIDEO_WIDTH; x++) *pixel++ = (x & 1u) ? odd : even;
    for (uint32_t y = SOLID_ROWS; y < GC_VIDEO_HEIGHT; y++)
        for (uint32_t x = 0; x < GC_VIDEO_WIDTH; x++) {
            const uint32_t bar = (x / BAR_WIDTH + n) % BARS;
            *pixel++ = (x & 1u) ? bar_odd[bar] : bar_even[bar];
        }
}

int main(void) {
    gc_platform_init();
    for (uint32_t i = 0; i < BARS; i++)
        gc_video_colour(bar_colours[i][0], bar_colours[i][1], bar_colours[i][2], &bar_even[i], &bar_odd[i]);
    draw(gc_video_back(), 0);
    gc_video_present();
    const uint32_t start = gc_time_ticks();
    while (gc_time_ticks() - start < HOLD_TICKS) {
    }
    return 0;
}
