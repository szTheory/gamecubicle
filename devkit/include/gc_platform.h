/* Developer kit platform layer: a 320x240 colour picture from two buffers, the buttons and main stick of one pad,
 * and the time base. Original project text.
 *
 * Drawing. The caller writes YUYV 4:2:2 halfwords straight into the back buffer: one halfword per pixel, high byte
 * Y, low byte Cb for even x and Cr for odd x, GC_VIDEO_WIDTH halfwords per row. The back buffer holds an old
 * picture and must be fully redrawn before each present. Nothing is converted at present time; make the halfword
 * pair of each colour with gc_video_colour beforehand and keep it in a table.
 *
 * Fixed step. The step is the NTSC frame, 29.97 Hz. gc_video_present shows the back buffer at the next frame wrap,
 * and the caller makes one game step per call. Work that overruns a frame therefore keeps the last picture up
 * longer: the game runs in slow motion and never takes extra steps.
 *
 * Buttons. gc_pad_buttons returns the twelve GC_BUTTON_ bits of the pad in port 0 as of its last poll, and 0 with
 * no pad. The L and R click bits are read. Which button does what belongs to the game.
 *
 * Main stick. gc_pad_sticks returns the main stick of the poll the last gc_pad_buttons call returned, X in bits 15:8
 * and Y in bits 7:0, each a wire byte with 0x80 neutral. It is 0x8080 before any poll, with no pad and on the error
 * status. It reads no register, so call gc_pad_buttons first. Dead zone and mapping belong to the game.
 *
 * The layer does not read the C stick, the analog triggers or pad ports 1 to 3, and does not write rumble.
 *
 * Time. gc_time_ticks returns the low word of the time base, which runs at 40.5 MHz and wraps after about 106 s: use
 * unsigned differences. The kit has no 64-bit division.
 *
 * Proven against this core only; hardware-unverified. */
#ifndef GC_PLATFORM_H
#define GC_PLATFORM_H
#include <stdint.h>

#define GC_VIDEO_WIDTH 320u
#define GC_VIDEO_HEIGHT 240u

/* The standard pad's digital buttons, with the values of the host's GC_PAD_ bits. */
#define GC_BUTTON_LEFT 0x0001u
#define GC_BUTTON_RIGHT 0x0002u
#define GC_BUTTON_DOWN 0x0004u
#define GC_BUTTON_UP 0x0008u
#define GC_BUTTON_Z 0x0010u
#define GC_BUTTON_R_CLICK 0x0020u
#define GC_BUTTON_L_CLICK 0x0040u
#define GC_BUTTON_A 0x0100u
#define GC_BUTTON_B 0x0200u
#define GC_BUTTON_X 0x0400u
#define GC_BUTTON_Y 0x0800u
#define GC_BUTTON_START 0x1000u
#define GC_BUTTON_MASK 0x1F7Fu

void gc_platform_init(void);
uint16_t *gc_video_back(void);
void gc_video_present(void);
void gc_video_colour(uint8_t r, uint8_t g, uint8_t b, uint16_t *even, uint16_t *odd);
uint32_t gc_pad_buttons(void);
uint32_t gc_pad_sticks(void);
uint32_t gc_time_ticks(void);

#endif
