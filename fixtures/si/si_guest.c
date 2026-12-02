/*
 * Draft original freestanding C guest for the planned homebrew-si-1 profile. Probe input only: it is
 * compiled by the pinned producer to measure which instruction forms, helper calls and memory widths
 * the final guest source needs; it is not admitted and nothing runs it yet. Every register layout
 * below is project-defined and spec-derived, hardware-unverified.
 *
 * No SDK, no third-party homebrew library, no vendor header text and no protected content; the only
 * include is the freestanding <stdint.h>.
 *
 * Algorithm, in words (a later model of this guest is derived from this comment, not from the code):
 *   1. Video: program the interlaced 640 x 480 picture as the earlier video guest does (line target
 *      of the frame-wrap status, stride 0x2850, four base-register halves per buffer, enable), with
 *      two buffers at fixed addresses 0x80100000 and 0x81000000 and two frames per loop pass: while
 *      one buffer is displayed the other is drawn, then the guest waits for the frame wrap and flips.
 *   2. Arming and polling: first write the output word 0x00400300 (the input table's command word:
 *      mode-3 poll, zero motor byte) to each port's output register, each followed by the write
 *      request to the status register, so the first polls succeed; then store one 32-bit word to the
 *      poll register: 246 lines between polls, 2 polls, all four ports enabled, no vertical-blank
 *      copy (value 0x00F602F0).
 *   3. Each frame: read the 32-bit status register once. For port n (0..3) shift that word right by
 *      24, 16, 8 and 0 bits; bit 5 of the shifted word is the port's new-data flag. When it is set,
 *      read the port's high input word, then its low input word (that order), keep both in the port's
 *      mailbox row, count the sample, pick the motor value (1 when the right-trigger byte has its top
 *      bit, else 2 when the left-trigger byte has its top bit, else 0), write the output word
 *      0x00400300 plus the motor value to the port's output register and store 0x80000000 to the
 *      status register (the write request). The command word is read from the input table.
 *   4. Drawing: for each port take the kept high word. The block column is the port's band origin
 *      (0, 80, 160 or 240 words) plus bits 15:10 of the word (stick X shifted right by 2). The block
 *      row group is bits 7:3 (stick Y shifted right by 3), looked up in the row-offset table. The
 *      colour is a palette word chosen by bits 25:24 of the high word (buttons A and B), taken from
 *      the upper half of the port's eight palette words when bit 7 of the low word is set (right
 *      trigger). The block is 8 words wide and 8 buffer rows tall; blocks leave a trail, the guest
 *      never clears the buffer.
 *   5. Finish: wait for one more frame wrap, store the frame count (8) to mailbox word 0, then write
 *      the motor-stop output word to every port. A bounded wait that times out sets mailbox word 1.
 *   Mailbox: [0] frames completed, [1] timeout flag, [4 + 4n .. 7 + 4n] port n: kept high word,
 *   kept low word, sample count, unused.
 *
 * Source discipline (each rule keeps the compiled forms inside the set the engine implements):
 *   a. SI registers are read and written as 32-bit volatile words through constant per-port base
 *      pointers only; no scaled port index.
 *   b. No variable shift amounts; every shift distance is a literal.
 *   c. No test of a bit above bit 15: the status word is pre-shifted at the call site and the test
 *      inside the helper uses a literal mask below 0x10000.
 *   d. Colours are literal palette words in the input section; no packing from parts.
 *   e. No comparison result is kept live across a call.
 *   f. Unsigned types only; no division, no multiplication, no 64-bit value, no floating value. Row
 *      offsets come from a literal table, never from a product.
 *   g. One exit per helper; no early return.
 *   h. No variable-index store to volatile memory; variable indexes appear only in loads from the
 *      input tables.
 *   The two buffers are fixed-address pointers, never arrays (a 614,400-byte array would enlarge the
 *   probe object past its bound). No cache-flush instruction is used; the model has no cache and a
 *   later hardware-facing guest would add one.
 */
#include <stdint.h>

#define VI_BASE UINT32_C(0xCC002000)
#define VI_DCR (0x02u / 2u)
#define VI_TOP_HIGH (0x1Cu / 2u)
#define VI_TOP_LOW (0x1Eu / 2u)
#define VI_BOTTOM_HIGH (0x24u / 2u)
#define VI_BOTTOM_LOW (0x26u / 2u)
#define VI_DI0_HIGH (0x30u / 2u)
#define VI_DI0_LOW (0x32u / 2u)
#define VI_STRIDE (0x48u / 2u)
#define VI_DI0_WORD (0x30u / 4u)

#define SI_BASE UINT32_C(0xCC006400)
#define SI_POLL_WORD (0x30u / 4u)
#define SI_STATUS_WORD (0x38u / 4u)
#define PORT_NEW_DATA 0x20u
#define MOTOR_RIGHT 0x80u
#define MOTOR_LEFT 0x8000u

#define PAIRS 4u
#define FRAMES 8u /* 2 * PAIRS */
#define ROW_WORDS 320u /* 640 samples x 2 bytes / 4 */
#define WAIT_LIMIT 4000000u

#define XFB_A ((volatile uint32_t *)UINT32_C(0x80100000))
#define XFB_B ((volatile uint32_t *)UINT32_C(0x81000000))
#define PORT0 ((volatile uint32_t *)(SI_BASE + UINT32_C(0x00)))
#define PORT1 ((volatile uint32_t *)(SI_BASE + UINT32_C(0x0C)))
#define PORT2 ((volatile uint32_t *)(SI_BASE + UINT32_C(0x18)))
#define PORT3 ((volatile uint32_t *)(SI_BASE + UINT32_C(0x24)))

static volatile uint16_t *const vi = (volatile uint16_t *)VI_BASE;
static volatile uint32_t *const viw = (volatile uint32_t *)VI_BASE;
static volatile uint32_t *const si = (volatile uint32_t *)SI_BASE;

/* Input table (literal words): [0..31] palette (port n owns words 8n..8n+7: indexes 0..3 plain,
 * 4..7 bright; Y = 0x30 + 0x30 * button + 0x10 * bright, one chroma pair per port), [32..63] row
 * group offsets in words (group g starts 2,560 words * g into a buffer), [64] the output command
 * word that selects the mode-3 poll with a zero motor byte. */
volatile uint32_t input_words[65] __attribute__((section(".input"), aligned(4))) = {
    UINT32_C(0x306030a0), UINT32_C(0x606060a0), UINT32_C(0x906090a0), UINT32_C(0xc060c0a0),
    UINT32_C(0x406040a0), UINT32_C(0x706070a0), UINT32_C(0xa060a0a0), UINT32_C(0xd060d0a0),
    UINT32_C(0x30a03060), UINT32_C(0x60a06060), UINT32_C(0x90a09060), UINT32_C(0xc0a0c060),
    UINT32_C(0x40a04060), UINT32_C(0x70a07060), UINT32_C(0xa0a0a060), UINT32_C(0xd0a0d060),
    UINT32_C(0x30503050), UINT32_C(0x60506050), UINT32_C(0x90509050), UINT32_C(0xc050c050),
    UINT32_C(0x40504050), UINT32_C(0x70507050), UINT32_C(0xa050a050), UINT32_C(0xd050d050),
    UINT32_C(0x30b030b0), UINT32_C(0x60b060b0), UINT32_C(0x90b090b0), UINT32_C(0xc0b0c0b0),
    UINT32_C(0x40b040b0), UINT32_C(0x70b070b0), UINT32_C(0xa0b0a0b0), UINT32_C(0xd0b0d0b0),
    UINT32_C(0x00000000), UINT32_C(0x00000a00), UINT32_C(0x00001400), UINT32_C(0x00001e00),
    UINT32_C(0x00002800), UINT32_C(0x00003200), UINT32_C(0x00003c00), UINT32_C(0x00004600),
    UINT32_C(0x00005000), UINT32_C(0x00005a00), UINT32_C(0x00006400), UINT32_C(0x00006e00),
    UINT32_C(0x00007800), UINT32_C(0x00008200), UINT32_C(0x00008c00), UINT32_C(0x00009600),
    UINT32_C(0x0000a000), UINT32_C(0x0000aa00), UINT32_C(0x0000b400), UINT32_C(0x0000be00),
    UINT32_C(0x0000c800), UINT32_C(0x0000d200), UINT32_C(0x0000dc00), UINT32_C(0x0000e600),
    UINT32_C(0x0000f000), UINT32_C(0x0000fa00), UINT32_C(0x00010400), UINT32_C(0x00010e00),
    UINT32_C(0x00011800), UINT32_C(0x00012200), UINT32_C(0x00012c00), UINT32_C(0x00013600),
    UINT32_C(0x00400300)
};

/* Loader-cleared completion and observation words. */
volatile uint32_t si_mailbox[20] __attribute__((section(".mailbox"), aligned(4)));

/* Four base-register halves, then the I/O barrier. */
__attribute__((noinline)) static void flip(uint32_t top_high, uint32_t top_low, uint32_t bottom_high,
                                           uint32_t bottom_low) {
    vi[VI_TOP_HIGH] = (uint16_t)top_high;
    vi[VI_TOP_LOW] = (uint16_t)top_low;
    vi[VI_BOTTOM_HIGH] = (uint16_t)bottom_high;
    vi[VI_BOTTOM_LOW] = (uint16_t)bottom_low;
    __asm__ volatile("eieio" ::: "memory");
}

/* Poll the frame-wrap status (bit 31 of the 32-bit word at 0x30), bounded; acknowledge with a 16-bit
 * store that keeps the enable and the line target. Returns 1 when the wrap was seen. */
__attribute__((noinline)) static uint32_t wait_wrap(void) {
    uint32_t seen = 0;
    for (uint32_t n = 0; n < WAIT_LIMIT; ++n) {
        if (viw[VI_DI0_WORD] >> 31) {
            seen = 1;
            break;
        }
    }
    if (seen) {
        vi[VI_DI0_HIGH] = 0x1001u;
    }
    return seen;
}

/* One port: when the pre-shifted status word shows new data, read high then low input word, keep
 * them, count the sample, drive the motor from the trigger bytes and request the output copy. */
__attribute__((noinline)) static void port_step(volatile uint32_t *port, uint32_t status,
                                                volatile uint32_t *row) {
    if (status & PORT_NEW_DATA) {
        const uint32_t high = port[1];
        const uint32_t low = port[2];
        row[0] = high;
        row[1] = low;
        row[2] = row[2] + 1u;
        uint32_t motor = 0u;
        if (low & MOTOR_RIGHT) {
            motor = 1u;
        } else if (low & MOTOR_LEFT) {
            motor = 2u;
        }
        port[0] = input_words[64] + motor;
        si[SI_STATUS_WORD] = 0x80000000u;
    }
}

/* Draw the port's block into the back buffer from the kept words (see the header comment). */
__attribute__((noinline)) static void draw_port(volatile uint32_t *back, const volatile uint32_t *row,
                                                uint32_t band, const volatile uint32_t *palette) {
    const uint32_t high = row[0];
    const uint32_t low = row[1];
    const volatile uint32_t *table = palette;
    if (low & MOTOR_RIGHT) {
        table = palette + 4;
    }
    const uint32_t word = table[(high >> 24) & 3u];
    volatile uint32_t *dst = back + input_words[32u + ((high >> 3) & 0x1Fu)] + band + ((high >> 10) & 0x3Fu);
    for (uint32_t line = 0; line < 8u; ++line) {
        for (uint32_t column = 0; column < 8u; ++column) {
            dst[column] = word;
        }
        dst += ROW_WORDS;
    }
}

/* One frame of input handling and drawing into the buffer that is not displayed. */
__attribute__((noinline)) static void frame_body(volatile uint32_t *back) {
    const uint32_t status = si[SI_STATUS_WORD];
    port_step(PORT0, status >> 24, si_mailbox + 4);
    port_step(PORT1, status >> 16, si_mailbox + 8);
    port_step(PORT2, status >> 8, si_mailbox + 12);
    port_step(PORT3, status, si_mailbox + 16);
    draw_port(back, si_mailbox + 4, 0u, input_words);
    draw_port(back, si_mailbox + 8, 80u, input_words + 8);
    draw_port(back, si_mailbox + 12, 160u, input_words + 16);
    draw_port(back, si_mailbox + 16, 240u, input_words + 24);
}

/* Output word with a zero motor byte for one port, then the write request. */
__attribute__((noinline)) static void port_stop(volatile uint32_t *port) {
    port[0] = input_words[64];
    si[SI_STATUS_WORD] = 0x80000000u;
}

void si_main(void) {
    vi[VI_DI0_HIGH] = 0x1001u;
    vi[VI_DI0_LOW] = 0x0001u;
    vi[VI_STRIDE] = 0x2850u;
    flip(0x0010u, 0x0000u, 0x0010u, 0x0500u);
    vi[VI_DCR] = 0x0001u;
    port_stop(PORT0);
    port_stop(PORT1);
    port_stop(PORT2);
    port_stop(PORT3);
    si[SI_POLL_WORD] = 0x00F602F0u;
    for (uint32_t pair = 0u; pair < PAIRS; ++pair) {
        frame_body(XFB_B);
        __asm__ volatile("sync" ::: "memory");
        if (!wait_wrap()) {
            si_mailbox[1] = 1u;
            goto done;
        }
        flip(0x1008u, 0x0000u, 0x1008u, 0x0028u);
        frame_body(XFB_A);
        __asm__ volatile("sync" ::: "memory");
        if (!wait_wrap()) {
            si_mailbox[1] = 1u;
            goto done;
        }
        flip(0x0010u, 0x0000u, 0x0010u, 0x0500u);
    }
    if (wait_wrap()) {
        si_mailbox[0] = FRAMES;
    } else {
        si_mailbox[1] = 1u;
    }
    port_stop(PORT0);
    port_stop(PORT1);
    port_stop(PORT2);
    port_stop(PORT3);
done:;
}
