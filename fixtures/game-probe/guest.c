/* Original source for the deterministic, direct-entry port-0 paddle replay.
 * All data and time limits here are project-owned and defined by the frozen
 * source contract.  This fixture does not use GX, a runtime, firmware or assets. */
typedef unsigned int u32;
typedef signed int s32;
typedef unsigned short u16;

#define GAME_SAMPLE_LIMIT 14u
#define GAME_WAIT_SPINS 3000000u
#define GAME_PCM_WORDS 8u
#define GAME_RENDER_WORDS 192u
#define GAME_EDGE_WORDS 16u
#define GAME_SIDE_ROWS 10u
#define GAME_FIELD_UPDATE_RETIRED_LIMIT 3000u

#define VI ((volatile u16 *)0xcc002000u)
#define SI ((volatile u32 *)0xcc006400u)
#define DSP_CSR (*(volatile u16 *)0xcc00500au)
#define SI_OUTBUF0 0u
#define SI_POLL 12u
#define SI_SISR 14u
#define SI_RDST 0x20000000u
#define SI_COMMAND 0x00400300u
#define SI_POLL_VALUE 0x00200080u
#define AI_BLOCK_STATUS 8u

volatile unsigned char __game_xfb[768] __attribute__((section(".game.xfb"), aligned(4)));
volatile u32 __game_pcm[GAME_PCM_WORDS] __attribute__((section(".game.pcm"), aligned(32)));
volatile u32 __game_mailbox[10] __attribute__((section(".game.mailbox"), aligned(4)));

__attribute__((section(".game.text"), noinline))
void game_tone(void) {
    volatile u32 *output = __game_pcm;
    for (u32 index = 0; index < GAME_PCM_WORDS; ++index) {
        const s32 left = ((s32)index - 4) * 256;
        const s32 right = 128 - left;
        *output++ = ((u32)(u16)left << 16) | (u16)right;
    }
}

__attribute__((section(".game.text"), noinline))
void game_render(u32 paddle_x, u32 ball_x, u32 ball_y, u32 score) {
    volatile u32 *words = (volatile u32 *)__game_xfb;
    volatile u32 *output = words;
    for (u32 index = 0; index < GAME_RENDER_WORDS; ++index) {
        *output++ = 0x10801080u;
    }

    volatile u32 *row = words;
    volatile u32 *bottom = words + 11u * GAME_EDGE_WORDS;
    for (u32 index = 0; index < GAME_EDGE_WORDS; ++index) {
        *row++ = 0x40804080u;
        *bottom++ = 0x40804080u;
    }

    volatile u32 *side = words + GAME_EDGE_WORDS;
    for (u32 index = 0; index < GAME_SIDE_ROWS; ++index) {
        side[0] = 0x40804080u;
        side[GAME_EDGE_WORDS - 1u] = 0x40804080u;
        side += GAME_EDGE_WORDS;
    }

    volatile u32 *score_row = words + GAME_EDGE_WORDS;
    if (score > 0u) score_row[2] = 0x90809080u;
    if (score > 1u) score_row[4] = 0x90809080u;
    if (score > 2u) score_row[6] = 0x90809080u;

    volatile u32 * volatile paddle = words + 10u * GAME_EDGE_WORDS + paddle_x;
    paddle[-1] = 0xc080c080u;
    paddle[0] = 0xc080c080u;
    paddle[1] = 0xc080c080u;

    volatile u32 * volatile ball = words + ball_y * GAME_EDGE_WORDS + ball_x;
    *ball = 0xeb80eb80u;
}

__attribute__((section(".game.text"), noinline))
void game_main(void) {
    volatile u32 *pcm = __game_pcm;
    for (u32 index = 0; index < GAME_PCM_WORDS; ++index) {
        *pcm++ = 0u;
    }

    SI[SI_OUTBUF0] = SI_COMMAND;
    SI[SI_POLL] = SI_POLL_VALUE;

    VI[0x00u / 2u] = 0x00c0u;
    VI[0x02u / 2u] = 0x0001u;
    VI[0x0cu / 2u] = 0x0000u;
    VI[0x0eu / 2u] = 0x0018u;
    VI[0x10u / 2u] = 0x0000u;
    VI[0x12u / 2u] = 0x0018u;
    VI[0x1cu / 2u] = 0x0001u;
    VI[0x1eu / 2u] = 0x1000u;
    VI[0x24u / 2u] = 0x0001u;
    VI[0x26u / 2u] = 0x1000u;
    VI[0x48u / 2u] = 0x0202u;
    VI[0x4au / 2u] = 0x0000u;

    u32 paddle_x = 8u;
    u32 ball_x = 5u;
    u32 ball_y = 6u;
    s32 dx = 1;
    s32 dy = 4;
    u32 score = 0u;
    volatile u32 state = 0u;
    u32 previous_a = 0u;
    volatile u32 tone_state = 0u;
    u32 event = 0u;
    u32 sample = 0u;

    __game_mailbox[0] = 0x47434d45u;
    __game_mailbox[1] = 0u;
    __game_mailbox[2] = 0u;
    __game_mailbox[3] = 0u;
    __game_mailbox[4] = paddle_x;
    __game_mailbox[5] = ball_x;
    __game_mailbox[6] = ball_y;
    __game_mailbox[7] = (u32)dx;
    __game_mailbox[8] = (u32)dy;
    __game_mailbox[9] = score;
    game_render(paddle_x, ball_x, ball_y, score);

    while (sample < GAME_SAMPLE_LIMIT) {
        u32 wait = 0u;
        for (; wait < GAME_WAIT_SPINS; ++wait) {
            if ((DSP_CSR & AI_BLOCK_STATUS) != 0u) {
                DSP_CSR = 0x000cu;
                if (tone_state == 1u) {
                    game_tone();
                    tone_state = 2u;
                } else if (tone_state == 2u) {
                    pcm = __game_pcm;
                    for (u32 index = 0; index < GAME_PCM_WORDS; ++index) {
                        *pcm++ = 0u;
                    }
                    pcm = __game_pcm;
                    tone_state = 0u;
                }
            }
            if ((SI[SI_SISR] >> 29) == 1u) {
                break;
            }
        }
        if (wait == GAME_WAIT_SPINS) break;

        const u32 high = SI[1];
        const u32 low = SI[2];
        SI[SI_SISR] = 0x80000000u;
        ++sample;
        paddle_x = (high >> 12) & 0x0fu;
        if (paddle_x < 2u) paddle_x = 2u;
        if (paddle_x > 13u) paddle_x = 13u;

        volatile u32 a_byte = high >> 24;
        event = 0u;

        if ((a_byte & 1u) != 0u) {
            if (previous_a == 0u && state != 1u) {
                ball_x = 5u;
                ball_y = 6u;
                dx = 1;
                dy = 4;
                score = 0u;
                state = 1u;
                event = 1u;
            }
            previous_a = 1u;
        } else {
            previous_a = 0u;
        }

        if (state == 1u && event == 0u) {
            ball_x = (u32)((s32)ball_x + dx);
            ball_y = (u32)((s32)ball_y + dy);
            if (ball_x == 1u) dx = 1;
            if (ball_x == 14u) dx = -1;
            if (ball_y == 2u) dy = 4;
            if (ball_y == 10u) {
                const s32 difference = (s32)ball_x - (s32)paddle_x;
                if (difference >= -1 && difference <= 1) {
                    ++score;
                    dy = -4;
                    if (score >= 3u) {
                        state = 2u;
                        event = 4u;
                    } else {
                        event = 3u;
                    }
                    tone_state = 1u;
                } else {
                    ball_x = 5u;
                    ball_y = 6u;
                    dx = 1;
                    dy = 4;
                    score = 0u;
                    state = 0u;
                    event = 2u;
                }
            }
        }

        SI[SI_OUTBUF0] = SI_COMMAND + ((event + 1u) >> 2);
        __game_mailbox[1] = sample;
        __game_mailbox[2] = state;
        __game_mailbox[3] = event;
        __game_mailbox[4] = paddle_x;
        __game_mailbox[5] = ball_x;
        __game_mailbox[6] = ball_y;
        __game_mailbox[7] = (u32)dx;
        __game_mailbox[8] = (u32)dy;
        __game_mailbox[9] = score;
        game_render(paddle_x, ball_x, ball_y, score);
        (void)low;
    }

    for (;;) {
        if ((DSP_CSR & AI_BLOCK_STATUS) != 0u) {
            DSP_CSR = 0x000cu;
            if (tone_state == 1u) {
                game_tone();
                tone_state = 2u;
            } else if (tone_state == 2u) {
                pcm = __game_pcm;
                for (u32 index = 0; index < GAME_PCM_WORDS; ++index) {
                    *pcm++ = 0u;
                }
                pcm = __game_pcm;
                tone_state = 0u;
            }
        }
    }
}
