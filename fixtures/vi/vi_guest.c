/*
 * Original freestanding C guest for the homebrew-vi-1 profile: it paints two 640 x 240 interlaced
 * pictures and flips between them across four frames, synchronized to the frame wrap.
 *
 * No SDK, no third-party homebrew library, no vendor header text and no protected content; the only
 * include is the freestanding <stdint.h>. Register offsets follow the project's VI register table (src/vi.h).
 *
 * Design (all values are compile-time constants; the linker script asserts the section addresses):
 *   - NTSC field of 640 x 240 samples, 2 bytes per sample (YUYV: Y0 Cb Y1 Cr), double-field
 *     interlaced layout: a field's row r sits at source row 2r + parity of its frame buffer, so the
 *     source row step is 2,560 bytes and the picture stride register is 0x2850 (40 words per line,
 *     80 units of 32 bytes).
 *   - Frames are painted in four bands of 60 rows per field from literal palette words. Frame f
 *     (1..4) and parity p (0 top, 1 bottom) use the words at index (f - 1) * 8 + p * 4 + band.
 *   - XFB A is physical 0x00100000; XFB B is physical 0x01000000, above 16 MiB, so its base halves
 *     carry the page-offset flag (bit 12 of the high half) and the address shifted right by 5. The
 *     flag is set in both left registers so the guest does not depend on which register the
 *     hardware reads it from.
 *   - The flip is synchronized to the frame wrap: DI0 is reprogrammed to line 1, column 1 (high half
 *     0x1001, low half 0x0001), so its status rises at the first half-line of every frame; the reset
 *     value would fire at the start of the second field and tear a pair. Each wait is bounded; a
 *     timeout sets mailbox word 1.
 *   - Mailbox: [0] frames completed (4), [1] timeout flag, [2] unused, [3..5] the vertical position
 *     read right after the wraps that precede the flips.
 *
 * Source constraints (kept on purpose so the compiled forms stay inside the implemented set): 32-bit
 * and 16-bit volatile accesses only, no byte access, no 64-bit arithmetic, no multiply, divide or
 * modulo, no signed compare of a loaded half, one exit per helper, no tables in read-only data.
 */
#include <stdint.h>

#define VI_BASE UINT32_C(0xCC002000)
#define VI_DCR (0x02u / 2u)
#define VI_TOP_HIGH (0x1Cu / 2u)
#define VI_TOP_LOW (0x1Eu / 2u)
#define VI_BOTTOM_HIGH (0x24u / 2u)
#define VI_BOTTOM_LOW (0x26u / 2u)
#define VI_DPV (0x2Cu / 2u)
#define VI_DI0_HIGH (0x30u / 2u)
#define VI_DI0_LOW (0x32u / 2u)
#define VI_STRIDE (0x48u / 2u)
#define VI_DI0_WORD (0x30u / 4u)

#define FRAMES 4u
#define ROW_WORDS 320u /* 640 samples x 2 bytes / 4 */
#define BUFFER_WORDS (2u * 240u * ROW_WORDS) /* both fields, 614,400 bytes */
#define LINE_WORDS 8u /* one 32-byte cache line */
#define WAIT_LIMIT 4000000u

static volatile uint16_t *const vi = (volatile uint16_t *)VI_BASE;
static volatile uint32_t *const viw = (volatile uint32_t *)VI_BASE;

volatile uint32_t xfb_a[BUFFER_WORDS] __attribute__((section(".xfb_a"), aligned(32)));
volatile uint32_t xfb_b[BUFFER_WORDS] __attribute__((section(".xfb_b"), aligned(32)));

/* Literal band words: Y = {16, 80, 160, 224}[band] + 2 * (frame - 1) + parity,
 * Cb = 96 + 16 * (frame - 1), Cr = 160 - 16 * (frame - 1), word = Y << 24 | Cb << 16 | Y << 8 | Cr. */
volatile uint32_t palette[FRAMES * 8u] __attribute__((section(".input"), aligned(4))) = {
    UINT32_C(0x106010a0), UINT32_C(0x506050a0), UINT32_C(0xa060a0a0), UINT32_C(0xe060e0a0),
    UINT32_C(0x116011a0), UINT32_C(0x516051a0), UINT32_C(0xa160a1a0), UINT32_C(0xe160e1a0),
    UINT32_C(0x12701290), UINT32_C(0x52705290), UINT32_C(0xa270a290), UINT32_C(0xe270e290),
    UINT32_C(0x13701390), UINT32_C(0x53705390), UINT32_C(0xa370a390), UINT32_C(0xe370e390),
    UINT32_C(0x14801480), UINT32_C(0x54805480), UINT32_C(0xa480a480), UINT32_C(0xe480e480),
    UINT32_C(0x15801580), UINT32_C(0x55805580), UINT32_C(0xa580a580), UINT32_C(0xe580e580),
    UINT32_C(0x16901670), UINT32_C(0x56905670), UINT32_C(0xa690a670), UINT32_C(0xe690e670),
    UINT32_C(0x17901770), UINT32_C(0x57905770), UINT32_C(0xa790a770), UINT32_C(0xe790e770)
};

/* Loader-cleared completion and observation words. */
volatile uint32_t vi_mailbox[8] __attribute__((section(".mailbox"), aligned(4)));

__attribute__((noinline)) static void fill_row(volatile uint32_t *row, uint32_t word) {
    for (uint32_t i = 0; i < ROW_WORDS; ++i) {
        row[i] = word;
    }
}

/* Paint both fields of one frame into a buffer: field rows are two source rows apart. */
__attribute__((noinline)) static void paint(volatile uint32_t *buf, uint32_t frame) {
    const volatile uint32_t *pal = palette + frame * 8u;
    for (uint32_t parity = 0; parity < 2u; ++parity) {
        volatile uint32_t *row = buf + parity * ROW_WORDS;
        for (uint32_t band = 0; band < 4u; ++band) {
            const uint32_t word = pal[parity * 4u + band];
            for (uint32_t r = 0; r < 60u; ++r) {
                fill_row(row, word);
                row += 2u * ROW_WORDS;
            }
        }
    }
}

__attribute__((noinline)) static void flush(const volatile uint32_t *buf) {
    for (uint32_t line = 0; line < BUFFER_WORDS / LINE_WORDS; ++line) {
        __asm__ volatile("dcbf 0,%0" ::"r"(buf) : "memory");
        buf += LINE_WORDS;
    }
}

/* Four base-register halves, then the I/O barrier. */
__attribute__((noinline)) static void flip(uint32_t top_high, uint32_t top_low, uint32_t bottom_high,
                                           uint32_t bottom_low) {
    vi[VI_TOP_HIGH] = (uint16_t)top_high;
    vi[VI_TOP_LOW] = (uint16_t)top_low;
    vi[VI_BOTTOM_HIGH] = (uint16_t)bottom_high;
    vi[VI_BOTTOM_LOW] = (uint16_t)bottom_low;
    __asm__ volatile("eieio" ::: "memory");
}

/* Poll the DI0 status (bit 31 of the 32-bit word at 0x30) for the frame wrap, bounded; acknowledge
 * with a 16-bit store that keeps the enable and the line target. Returns 1 when the wrap was seen. */
__attribute__((noinline)) static uint32_t wait_wrap(void) {
    uint32_t seen = 0;
    for (uint32_t n = 0; n < WAIT_LIMIT; ++n) {
        if ((int32_t)viw[VI_DI0_WORD] < 0) {
            seen = 1;
            break;
        }
    }
    if (seen) {
        vi[VI_DI0_HIGH] = 0x1001u;
    }
    return seen;
}

void vi_main(void) {
    vi[VI_DI0_HIGH] = 0x1001u;
    vi[VI_DI0_LOW] = 0x0001u;
    vi[VI_STRIDE] = 0x2850u;
    paint(xfb_a, 0u);
    flush(xfb_a);
    __asm__ volatile("sync" ::: "memory");
    flip(0x0010u, 0x0000u, 0x0010u, 0x0500u);
    vi[VI_DCR] = 0x0001u;
    for (uint32_t frame = 1u; frame < FRAMES; ++frame) {
        if (frame & 1u) {
            paint(xfb_b, frame);
            flush(xfb_b);
        } else {
            paint(xfb_a, frame);
            flush(xfb_a);
        }
        __asm__ volatile("sync" ::: "memory");
        if (!wait_wrap()) {
            vi_mailbox[1] = 1u;
            goto done;
        }
        vi_mailbox[2u + frame] = vi[VI_DPV];
        if (frame & 1u) {
            flip(0x1008u, 0x0000u, 0x1008u, 0x0028u);
        } else {
            flip(0x0010u, 0x0000u, 0x0010u, 0x0500u);
        }
    }
    if (wait_wrap()) {
        vi_mailbox[0] = FRAMES;
    } else {
        vi_mailbox[1] = 1u;
    }
done:;
}
