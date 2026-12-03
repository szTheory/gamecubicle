/*
 * Draft original freestanding C guest for interrupt-driven pad play. Probe input only: it is compiled
 * by the pinned producer to measure which instruction forms the final guest needs; it is not
 * admitted and nothing runs it yet. Every register layout and handler rule below is project-defined
 * and spec-derived, hardware-unverified. No SDK, no third-party homebrew library, no vendor header
 * text and no protected content; the only include is the freestanding <stdint.h>.
 *
 * Algorithm, in words (the oracle of a later plan is authored from this comment and the manual
 * tables, not from the code):
 *   1. Setup (EE off): program the interlaced 640 x 480 picture as the v0.6 pad guest does and arm
 *      all four VI display interrupts with exact constants: DI0 high 0x1001 low 0x0001 (enable, target
 *      line 1), DI1 high 0x1107 low 0x0001 (enable, target line 0x107), DI2 and DI3 high 0 (disabled).
 *      Both DI0 and DI1 fire once per field, so the VI count is two per field and the handler runs
 *      twice per field. Program the SI poll as v0.6 (value 0x00F602F0 after the four port output
 *      words and write requests). Store PI mask 0x108 (SI bit 3 and VI bit 8). Arm the decrementer
 *      with 0x00F00000 (about 23 fields of model time, well beyond the run), then enable external
 *      interrupts with one privileged routine.
 *   2. Vector 0x500 (reached at the cached alias 0x80000500) is a branch-free thin handler that
 *      saves and restores only two scratch registers (r11, r12) through two fixed low-memory words
 *      and touches no condition register. Per entry it: counts the entry; adds PI cause bit 8 and bit
 *      3 to the VI and SI counters by masking and shifting; adds one minus the OR of those two bits
 *      to the spurious counter; adds the DI0 interrupt status bit (bit 15 of the high half, read
 *      before the acknowledgement) to the frame word; then OWNS THE XFB FLIP: it writes the four
 *      base-register halves of the buffer selected from a fixed sixteen-set table indexed by the
 *      frame word (frame words 1, 3, 5 and 7 show buffer B at 0x81000000, every other frame word
 *      shows buffer A at 0x80100000, so the display after the ninth DI0 entry stays on buffer A
 *      like the last field of the v0.6 guest), which is idempotent while the frame word is
 *      unchanged. It then ACKNOWLEDGES VI by exact constant stores to all four DI
 *      high registers whose enable and target-line bits equal the guest-programmed values above and
 *      whose interrupt bit is clear, and ACKNOWLEDGES SI by a constant PI-mask store that clears
 *      the SI source bit (mask 0x100). SI delivery is therefore one-shot per field: the main loop
 *      restores the SI bit after its unchanged v0.6 status and INBUF reads, so the INBUF read
 *      order and the sample counts are unchanged. The handler never reads INBUF.
 *   3. Vector 0x900 is a thin timeout handler: it adds one to the DEC count, sets mailbox word 1 and
 *      re-arms nothing. It replaces the bounded busy-wait limit of v0.6.
 *   4. Main loop, four passes of two frames: read the status word once, per port shift right by 24,
 *      16, 8 and 0 and test bit 5 (new data); on new data read the high input word then the low
 *      one (that order), keep both in the port's mailbox row, count the sample, pick the motor value
 *      (1 when the right-trigger byte has its top bit, else 2 when the left one has, else 0), write
 *      the output word 0x00400300 plus the motor value and the write request 0x80000000. Draw the
 *      port blocks exactly as v0.6 into the buffer that is not displayed (palette word by bits 25:24
 *      of the high word, bright half when bit 7 of the low word is set, block column band origin
 *      plus bits 15:10, row group bits 7:3 through the offset table, eight words by eight rows, no
 *      clearing), then restore the PI mask 0x108, then wait for the ISR-set frame word to reach the
 *      next value (pass p waits for 2p+1 after drawing buffer B and 2p+2 after drawing buffer A).
 *      The wait ends early when mailbox word 1 is set.
 *   5. Finish: wait for frame word 9, store the frame count (8) to mailbox word 0, write the
 *      motor-stop output word to every port, and copy the handler counters into the mailbox.
 *   Mailbox: [0] frames completed, [1] timeout flag (set by the decrementer handler), [4 + 4n .. 7 +
 *   4n] port n: kept high word, kept low word, sample count, unused; [20] VI count, [21] SI count,
 *   [22] DEC count, [23] spurious count, [24] external entries, [25] frame word, [26] and [27]
 *   unused. The guest records no entry SRR0 or SRR1 word: its startup file performs no access to
 *   those registers (the entry-state behaviour is proved by separate hand-assembled vectors).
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
 *   i. No inline assembly, no builtin that emits a privileged form: privileged work goes only through
 *      external functions defined in the startup file.
 *   j. Barriers (the I/O barrier after device stores, the full barrier before a wait) are named
 *      assembly routines in the startup file, never inline.
 *   The two buffers are fixed-address pointers, never arrays. No cache-flush instruction is used; the
 *   model has no cache and a later hardware-facing guest would add one.
 */
#include <stdint.h>

extern void irq_enable(void);
extern void irq_arm_dec(uint32_t value);
extern void io_barrier(void);
extern void mem_sync(void);

#define VI_BASE UINT32_C(0xCC002000)
#define VI_DCR (0x02u / 2u)
#define VI_TOP_HIGH (0x1Cu / 2u)
#define VI_TOP_LOW (0x1Eu / 2u)
#define VI_BOTTOM_HIGH (0x24u / 2u)
#define VI_BOTTOM_LOW (0x26u / 2u)
#define VI_DI0_HIGH (0x30u / 2u)
#define VI_DI0_LOW (0x32u / 2u)
#define VI_DI1_HIGH (0x34u / 2u)
#define VI_DI1_LOW (0x36u / 2u)
#define VI_DI2_HIGH (0x38u / 2u)
#define VI_DI2_LOW (0x3Au / 2u)
#define VI_DI3_HIGH (0x3Cu / 2u)
#define VI_DI3_LOW (0x3Eu / 2u)
#define VI_STRIDE (0x48u / 2u)

#define PI_BASE UINT32_C(0xCC003000)
#define PI_MASK_WORD 1u
#define PI_MASK_ON 0x108u

#define SI_BASE UINT32_C(0xCC006400)
#define SI_POLL_WORD (0x30u / 4u)
#define SI_STATUS_WORD (0x38u / 4u)
#define PORT_NEW_DATA 0x20u
#define MOTOR_RIGHT 0x80u
#define MOTOR_LEFT 0x8000u

#define PAIRS 4u
#define FRAMES 8u /* 2 * PAIRS */
#define ROW_WORDS 320u /* 640 samples x 2 bytes / 4 */
#define DEC_TIMEOUT UINT32_C(0x00F00000)

#define XFB_A ((volatile uint32_t *)UINT32_C(0x80100000))
#define XFB_B ((volatile uint32_t *)UINT32_C(0x81000000))
#define PORT0 ((volatile uint32_t *)(SI_BASE + UINT32_C(0x00)))
#define PORT1 ((volatile uint32_t *)(SI_BASE + UINT32_C(0x0C)))
#define PORT2 ((volatile uint32_t *)(SI_BASE + UINT32_C(0x18)))
#define PORT3 ((volatile uint32_t *)(SI_BASE + UINT32_C(0x24)))

/* Handler state block at the cached alias of the physical words the handlers address:
 * [2] VI count, [3] SI count, [4] DEC count, [5] spurious, [6] frame word, [7] external entries. */
#define ISR_STATE ((volatile uint32_t *)UINT32_C(0x80000A00))

static volatile uint16_t *const vi = (volatile uint16_t *)VI_BASE;
static volatile uint32_t *const pi = (volatile uint32_t *)PI_BASE;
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

/* Loader-cleared completion and observation words (28 words). */
volatile uint32_t si_mailbox[28] __attribute__((section(".mailbox"), aligned(4)));

/* Initial display only (the handler owns every later flip): four base-register halves, then the I/O
 * barrier routine. */
__attribute__((noinline)) static void flip(uint32_t top_high, uint32_t top_low, uint32_t bottom_high,
                                           uint32_t bottom_low) {
    vi[VI_TOP_HIGH] = (uint16_t)top_high;
    vi[VI_TOP_LOW] = (uint16_t)top_low;
    vi[VI_BOTTOM_HIGH] = (uint16_t)bottom_high;
    vi[VI_BOTTOM_LOW] = (uint16_t)bottom_low;
    io_barrier();
}

/* Wait until the handler-owned frame word reaches target or the decrementer handler set the timeout
 * word. Returns 1 when the frame word was reached. */
__attribute__((noinline)) static uint32_t wait_frame(uint32_t target) {
    uint32_t seen = 0;
    while (!seen && !si_mailbox[1]) {
        if (ISR_STATE[6] >= target) {
            seen = 1;
        }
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

/* One frame of input handling and drawing into the buffer that is not displayed, then restore the SI
 * bit of the PI mask that the handler cleared. */
__attribute__((noinline)) static void frame_body(volatile uint32_t *back) {
    const uint32_t status = si[SI_STATUS_WORD];
    port_step(PORT0, status >> 24, si_mailbox + 4);
    port_step(PORT1, status >> 16, si_mailbox + 8);
    port_step(PORT2, status >> 8, si_mailbox + 12);
    port_step(PORT3, status, si_mailbox + 16);
    pi[PI_MASK_WORD] = PI_MASK_ON;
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

/* Copy the handler counters into the mailbox. */
__attribute__((noinline)) static void publish_counters(void) {
    si_mailbox[20] = ISR_STATE[2];
    si_mailbox[21] = ISR_STATE[3];
    si_mailbox[22] = ISR_STATE[4];
    si_mailbox[23] = ISR_STATE[5];
    si_mailbox[24] = ISR_STATE[7];
    si_mailbox[25] = ISR_STATE[6];
}

void irq_main(void) {
    vi[VI_DI0_HIGH] = 0x1001u;
    vi[VI_DI0_LOW] = 0x0001u;
    vi[VI_DI1_HIGH] = 0x1107u;
    vi[VI_DI1_LOW] = 0x0001u;
    vi[VI_DI2_HIGH] = 0x0000u;
    vi[VI_DI2_LOW] = 0x0000u;
    vi[VI_DI3_HIGH] = 0x0000u;
    vi[VI_DI3_LOW] = 0x0000u;
    vi[VI_STRIDE] = 0x2850u;
    flip(0x0010u, 0x0000u, 0x0010u, 0x0500u);
    vi[VI_DCR] = 0x0001u;
    port_stop(PORT0);
    port_stop(PORT1);
    port_stop(PORT2);
    port_stop(PORT3);
    si[SI_POLL_WORD] = 0x00F602F0u;
    pi[PI_MASK_WORD] = PI_MASK_ON;
    irq_arm_dec(DEC_TIMEOUT);
    irq_enable();
    for (uint32_t pair = 0u; pair < PAIRS; ++pair) {
        frame_body(XFB_B);
        mem_sync();
        if (!wait_frame((pair << 1) + 1u)) {
            goto done;
        }
        frame_body(XFB_A);
        mem_sync();
        if (!wait_frame((pair << 1) + 2u)) {
            goto done;
        }
    }
    if (wait_frame(FRAMES + 1u)) {
        si_mailbox[0] = FRAMES;
    }
    port_stop(PORT0);
    port_stop(PORT1);
    port_stop(PORT2);
    port_stop(PORT3);
done:
    publish_counters();
}
