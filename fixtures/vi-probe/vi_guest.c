/*
 * Phase 13 probe input: UNADMITTED draft of the guest that Phase 15 would admit.
 * Original, freestanding C. No libogc, no SDK and no vendor header text; the only
 * include is the freestanding <stdint.h>.
 *
 * Every device-window index, status bit and the window base below is a PLACEHOLDER
 * chosen to exercise the compiler's access widths and instruction forms. Phase 14
 * (VI-01) supplies the literal register table; nothing here is a hardware fact.
 *
 * Source design (deciding variant, fixed before the probe):
 *   - the conventional hardware-style guest: the frame is painted through the cached
 *     link-time address, flushed with one dcbf per 32-byte line, sync follows the setup
 *     writes and the flush loop, eieio follows the four frame-address register writes;
 *   - barriers are unconditional (no preprocessor switch: the pinned argv takes no -D);
 *   - two separate frame arrays instead of index scaling, literal palette words instead
 *     of packing math, volatile word loops instead of byte or halfword copies, a 32-bit
 *     low time-base read only, no floating types, no 64-bit multiply, divide or modulo,
 *     no variable 64-bit shifts and no struct copies.
 */
#include <stdint.h>

#define PROBE_WINDOW UINT32_C(0xCC002000) /* PLACEHOLDER window base; fixed in Phase 14 */
#define FRAME_W 64u
#define FRAME_H 48u
#define FRAME_WORDS ((FRAME_W / 2u) * FRAME_H) /* two pixels per 32-bit word */
#define FRAME_LINES ((FRAME_WORDS * 4u) / 32u) /* 32-byte cache lines per frame */

/* PLACEHOLDER 16-bit register indices; not a register map. */
enum {
    P_CONFIG = 0,
    P_TOP_HI = 8,
    P_TOP_LO = 9,
    P_BOT_HI = 10,
    P_BOT_LO = 11,
    P_POS = 16,
    P_STATUS = 20
};

#define STATUS_FIELD_BIT 0x4000u   /* PLACEHOLDER status bit */
#define STATUS_PENDING_BIT 0x0100u /* PLACEHOLDER status bit */

static volatile uint16_t *const dev = (volatile uint16_t *)PROBE_WINDOW;

volatile uint32_t xfb_a[FRAME_WORDS] __attribute__((section(".xfb"), aligned(32)));
volatile uint32_t xfb_b[FRAME_WORDS] __attribute__((section(".xfb"), aligned(32)));

volatile uint32_t palette[8] __attribute__((section(".input"), aligned(4))) = {
    UINT32_C(0x10801080), UINT32_C(0x50805080), UINT32_C(0xa080a080), UINT32_C(0xeb80eb80),
    UINT32_C(0x20802080), UINT32_C(0x60806080), UINT32_C(0xb080b080), UINT32_C(0xe080e080)
};

volatile uint32_t probe_mailbox __attribute__((section(".mailbox"), aligned(4)));
volatile uint32_t probe_frames __attribute__((section(".mailbox"), aligned(4)));
volatile uint8_t probe_flags[4] __attribute__((section(".mailbox"), aligned(4)));

static inline uint32_t time_low(void) {
    uint32_t value;
    __asm__ volatile("mftb %0" : "=r"(value));
    return value;
}

#define BARRIER_IO() __asm__ volatile("eieio" ::: "memory")
#define BARRIER_ALL() __asm__ volatile("sync" ::: "memory")
#define FLUSH_LINE(p) __asm__ volatile("dcbf 0,%0" ::"r"(p) : "memory")

static void paint(volatile uint32_t *buf, uint32_t frame) {
    const volatile uint32_t *colors = palette + ((frame & 1u) ? 4 : 0);
    for (uint32_t band = 0; band < 4; ++band) {
        const uint32_t word = colors[band];
        for (uint32_t i = 0; i < FRAME_WORDS / 4u; ++i) {
            *buf++ = word;
        }
    }
}

static void flush_buffer(const volatile uint32_t *buf) {
    for (uint32_t line = 0; line < FRAME_LINES; ++line) {
        FLUSH_LINE(buf);
        buf += 8; /* 8 words = one 32-byte line */
    }
}

static void write_xfb_address(uint32_t top, uint32_t bottom) {
    dev[P_TOP_HI] = (uint16_t)(top >> 16);
    dev[P_TOP_LO] = (uint16_t)top;
    dev[P_BOT_HI] = (uint16_t)(bottom >> 16);
    dev[P_BOT_LO] = (uint16_t)bottom;
    BARRIER_IO();
}

static int wait_status(uint16_t mask, uint32_t budget_ticks) {
    const uint32_t start = time_low();
    while (!(dev[P_STATUS] & mask)) {
        if ((uint32_t)(time_low() - start) >= budget_ticks) {
            return 0;
        }
    }
    return 1;
}

void probe_main(void) {
    static const uint16_t setup[] = {0x0001u, 0x0f06u, 0x0018u, 0x00f0u, 0x0003u};
    for (uint32_t i = 0; i < sizeof(setup) / sizeof(setup[0]); ++i) {
        dev[P_CONFIG + i] = setup[i];
    }
    BARRIER_ALL();
    for (uint32_t frame = 0; frame < 4; ++frame) {
        volatile uint32_t *back = (frame & 1u) ? xfb_b : xfb_a;
        paint(back, frame);
        flush_buffer(back);
        BARRIER_ALL();
        const uint32_t address = (uint32_t)(uintptr_t)back;
        write_xfb_address(address, address + FRAME_W * 2u);
        if (!wait_status(STATUS_FIELD_BIT, 0x00ffffffu)) {
            probe_flags[0] = 1u;
            return;
        }
        dev[P_STATUS] = (uint16_t)(dev[P_STATUS] & ~(uint16_t)STATUS_PENDING_BIT);
        probe_frames = frame + 1u;
        probe_flags[frame & 3u] = (uint8_t)(frame + 1u);
    }
    probe_mailbox = 1u;
}
