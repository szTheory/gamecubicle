/* Project-original freestanding audio guest. Prepare all 64 aligned 64-frame buffers
 * before starting DMA. Buffer 0 is latched on enable and buffer 1 is programmed
 * immediately afterwards. Only the AID interrupt handler advances later reloads.
 * The first 4096 PCM frames following enable are the tape, starting at frame 0.
 * The independent oracle defines each frame's scheduled tick and signed channels. */
#define PI_MASK   (*(volatile unsigned *)0xcc003004u)
#define VOLUME    (*(volatile unsigned *)0xcc006c04u)
#define COMPARE   (*(volatile unsigned *)0xcc006c0cu)
#define CONTROL   (*(volatile unsigned *)0xcc006c00u)
#define DSP_CSR   (*(volatile unsigned short *)0xcc00500au)
#define START_HI  (*(volatile unsigned short *)0xcc005030u)
#define START_LO  (*(volatile unsigned short *)0xcc005032u)
#define DMA_COUNT (*(volatile unsigned short *)0xcc005036u)

__attribute__((section(".audio.fill"), noinline))
void audio_fill(void) {
    volatile unsigned *out = (volatile unsigned *)0x80010000u;
    for (unsigned n = 0; n != 4096; ++n) {
        /* Memory order on the pinned BE target: saw high, tag high, square high, tag low. */
        unsigned left = ((n & 255u) << 8) | (n >> 8);
        unsigned right = 0x4000u | ((n & 64u) << 9) | (n & 255u);
        *out++ = (left << 16) | right;
    }
}

__attribute__((section(".audio.main"), noinline))
void audio_main(void) {
    audio_fill();
    PI_MASK = 0x60;           /* PI sources 5 (AI compare) and 6 (AID reload). */
    VOLUME = 0xffff;          /* Volume register, no mixer. */
    COMPARE = 2048;
    CONTROL = 0x27;           /* Counter reset, PSTAT, fast counter rate, AI mask. */
    DSP_CSR = 0x14;           /* DSP halted, AID interrupt enabled. */
    START_HI = 1;
    START_LO = 0;
    DMA_COUNT = 0x8008;       /* Latch current buffer 0 and eight 32-byte blocks. */
    START_LO = 256;           /* Next reload is buffer 1 even before the first IRQ. */
}
