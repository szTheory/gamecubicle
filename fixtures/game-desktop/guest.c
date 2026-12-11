/* Original direct-entry desktop paddle game for the GameCubicle GX audio profile. */
typedef unsigned int u32;
typedef signed int s32;
typedef unsigned short u16;

#define GAME_TEXT __attribute__((section(".game.text"), noinline))
#define VI ((volatile u16 *)0xcc002000u)
#define SI ((volatile u32 *)0xcc006400u)
#define DSP ((volatile u16 *)0xcc005000u)
#define FIELD_TIMEBASE 675675u
#define FIELDS_PER_MOVE 6u
#define CUE_FRAMES 4800u
#define CUE_BLOCKS (CUE_FRAMES / 8u)
#define PAD_A 0x100u

volatile unsigned char __game_xfb[768] __attribute__((section(".game.xfb"), aligned(32)));
volatile u32 __game_mailbox[8] __attribute__((section(".game.mailbox"), aligned(4)));
volatile u32 __game_pcm[CUE_FRAMES] __attribute__((section(".game.pcm"), aligned(32)));

#include "game_renderer.inc"

static inline s32 ticks_until(u32 deadline) {
    u32 count;
    s32 remaining;
    __asm__ volatile("mftb %0, 268\n\tsubf %1, %0, %2"
                     : "=&r"(count), "=r"(remaining) : "r"(deadline));
    return remaining;
}

void game_make_cue(void);
u32 game_move_paddle(u32 paddle, u32 buttons);
u32 game_should_start(u32 a, u32 previous_a, u32 playing);

GAME_TEXT static void prepare_video(void) {
    /* Twelve active rows and 501 blank half-lines preserve nominal field time. */
    VI[0x00u / 2u] = 0x00c0u;
    VI[0x02u / 2u] = 0x0001u;
    VI[0x0cu / 2u] = 0u;
    VI[0x0eu / 2u] = 501u;
    VI[0x10u / 2u] = 0u;
    VI[0x12u / 2u] = 501u;
    VI[0x1cu / 2u] = 0x0001u;
    VI[0x1eu / 2u] = 0x1000u;
    VI[0x24u / 2u] = 0x0001u;
    VI[0x26u / 2u] = 0x1000u;
    VI[0x48u / 2u] = 0x0202u;
    VI[0x4au / 2u] = 0u;
}

GAME_TEXT static u32 read_pad(void) {
    u32 status = SI[14];
    __asm__ volatile("srwi %0, %0, 29" : "+r"(status));
    if ((status & 1u) == 0u) return 0u;
    u32 high = SI[1];
    (void)SI[2]; /* Reading both halves releases the port's sample lock. */
    SI[14] = 0x80000000u;
    return (high >> 16) & 0x1f7fu;
}

GAME_TEXT void game_main(void) {
    u32 field = 0u;
    u32 paddle = 8u;
    u32 x = 3u;
    u32 y = 2u;
    s32 dx = 1;
    s32 dy = 2;
    u32 score = 0u;
    u32 round = 0u;
    u32 playing = 0u;
    u32 previous_a = 0u;
    u32 next_move = 0u;
    u32 deadline = FIELD_TIMEBASE;
    u32 cue_active = 0u;

    const u32 pcm = (u32)__game_pcm & 0x01ffffffu;
    DSP[0x30u / 2u] = (u16)(pcm >> 16);
    DSP[0x32u / 2u] = (u16)pcm;
    SI[0] = 0x00400300u;
    SI[12] = 0x00200080u;
    prepare_video();
    game_render(paddle, x, y, score);
    __game_mailbox[0] = 0x47434450u;
    __game_mailbox[2] = paddle;
    __game_mailbox[3] = x;
    __game_mailbox[4] = y;
    game_make_cue();

    for (;;) {
        while (ticks_until(deadline) > 0) {
            if (cue_active && (DSP[0x0au / 2u] & 8u)) {
                DSP[0x36u / 2u] = 0u;
                DSP[0x0au / 2u] = 0x000cu;
                cue_active = 0u;
            }
        }
        deadline += FIELD_TIMEBASE;
        ++field;
        const u32 buttons = read_pad();
        const u32 a = buttons & PAD_A;
        const u32 old_paddle = paddle;
        paddle = game_move_paddle(paddle, buttons);
        u32 event = 0u;

        if (game_should_start(a, previous_a, playing)) {
            ++round;
            x = 3u;
            y = 2u;
            dx = 1;
            dy = 2;
            score = 0u;
            playing = 1u;
            next_move = field + FIELDS_PER_MOVE;
            event = 1u;
        } else if (playing && field == next_move) {
            next_move += FIELDS_PER_MOVE;
            x = (u32)((s32)x + dx);
            y = (u32)((s32)y + dy);
            if (x == 1u) dx = 1;
            if (x == 14u) dx = -1;
            if (y == 2u) dy = 2;
            if (y == 10u) {
                const s32 delta = (s32)x - (s32)paddle;
                if (delta >= -1 && delta <= 1) {
                    ++score;
                    dy = -2;
                    DSP[0x36u / 2u] = 0x8000u | CUE_BLOCKS;
                    cue_active = 1u;
                    event = 2u;
                } else {
                    playing = 0u;
                    event = 3u;
                }
            }
            if (event == 0u) event = 4u;
        }
        previous_a = a;
        if (event || paddle != old_paddle) game_render(paddle, x, y, score);
        __game_mailbox[2] = paddle;
        __game_mailbox[3] = x;
        __game_mailbox[4] = y;
        __game_mailbox[5] = score;
        __game_mailbox[6] = round;
        __game_mailbox[7] = event;
        __game_mailbox[1] = field;
    }
}
