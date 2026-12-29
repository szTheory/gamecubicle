/* Developer kit platform layer. Original project text, freestanding.
 *
 * The register values, the field-end picture latch and the display interrupt status used here are described in
 * docs/homebrew-vi-profile.md. The display programming is proven against this core only; hardware-unverified. */
#include "gc_platform.h"

#define VI16(offset) (*(volatile uint16_t *)(0xCC002000u + (offset)))
#define VI32(offset) (*(volatile uint32_t *)(0xCC002000u + (offset)))
#define PIXELS (GC_VIDEO_WIDTH * GC_VIDEO_HEIGHT)
#define BLACK 0x1080u

static uint16_t buffers[2][PIXELS] __attribute__((aligned(32)));
static uint32_t back;

/* Writes a buffer out of the data cache before the display reads it. The windows of this core are coherent, so
 * this changes nothing here; it is for hardware (an assumption, hardware-unverified). */
static void flush_buffer(const uint16_t *buffer) {
    const unsigned char *bytes = (const unsigned char *)buffer;
    for (uint32_t i = 0; i < PIXELS * 2u; i += 32u)
        __asm__ volatile("dcbst 0,%0" : : "r"(bytes + i) : "memory");
    __asm__ volatile("sync" : : : "memory");
}

/* Display interrupt 0 is programmed for line 1, column 1, which the beam enters once per frame. Its status bit is
 * sticky: clear it, keeping the line target, then wait for the next frame wrap. */
static void wait_frame_wrap(void) {
    VI16(0x30) = 0x0001;
    while (!(VI16(0x30) & 0x8000u)) {
    }
}

/* The physical base of both fields, each with one 32-bit store, so a field end never sees half an address. */
static void show(const uint16_t *buffer) {
    const uint32_t physical = (uint32_t)(uintptr_t)buffer & 0x3FFFFFFFu;
    VI32(0x1C) = physical;
    VI32(0x24) = physical;
}

void gc_platform_init(void) {
    for (uint32_t i = 0; i < PIXELS; i++) {
        buffers[0][i] = BLACK;
        buffers[1][i] = BLACK;
    }
    flush_buffer(buffers[0]);
    flush_buffer(buffers[1]);
    VI16(0x32) = 0x0001; /* display interrupt 0: column 1 */
    VI16(0x30) = 0x0001; /* display interrupt 0: line 1, not enabled */
    VI16(0x00) = 0x0F06; /* 240 active lines per field */
    VI16(0x0C) = 0x0003; /* first field blanking */
    VI16(0x0E) = 0x0018;
    VI16(0x10) = 0x0002; /* second field blanking */
    VI16(0x12) = 0x0019;
    VI16(0x48) = 0x1414; /* 320 pixels per line, rows 640 bytes apart */
    VI16(0x4A) = 0;      /* no horizontal scaling */
    wait_frame_wrap();
    show(buffers[0]);
    VI16(0x02) = 0x0001; /* display enable */
    back = 1;
}

uint16_t *gc_video_back(void) { return buffers[back]; }

/* The buffer is complete before the wait, and the flip follows a frame wrap, so both fields of the next frame
 * latch all of it and the buffer shown until now is free. */
void gc_video_present(void) {
    flush_buffer(buffers[back]);
    wait_frame_wrap();
    show(buffers[back]);
    back ^= 1u;
}

/* BT.601 studio range in 32-bit integers; the shifts of negative values are arithmetic with this compiler. */
void gc_video_colour(uint8_t r, uint8_t g, uint8_t b, uint16_t *even, uint16_t *odd) {
    const int32_t y = ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16;
    const int32_t u = ((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128;
    const int32_t v = ((112 * r - 94 * g - 18 * b + 128) >> 8) + 128;
    *even = (uint16_t)((y << 8) | u);
    *odd = (uint16_t)((y << 8) | v);
}

uint32_t gc_time_ticks(void) {
    uint32_t ticks;
    __asm__ volatile("mftb %0" : "=r"(ticks));
    return ticks;
}
