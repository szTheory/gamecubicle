/* Original source for the deterministic, direct-entry port-0 paddle replay.
 * All data and time limits here are project-owned and defined by the frozen
 * source contract.  The GX renderer uses a bounded project-defined FIFO stream. */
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

/* Project-authored FIFO encoders for the reviewed direct byte stream. */
#define GX_BYTE (*(volatile unsigned char *)0xcc008000u)
#define GX_INLINE static inline __attribute__((always_inline))

GX_INLINE void gx_word(u32 value) {
    GX_BYTE = (unsigned char)(value >> 24);
    GX_BYTE = (unsigned char)(value >> 16);
    GX_BYTE = (unsigned char)(value >> 8);
    GX_BYTE = (unsigned char)value;
}

GX_INLINE void gx_cp(u32 index, u32 value) {
    GX_BYTE = 0x08u;
    GX_BYTE = (unsigned char)index;
    gx_word(value);
}

GX_INLINE void gx_xf_header(u32 index, u32 words) {
    GX_BYTE = 0x10u;
    gx_word(((words - 1u) << 16) | index);
}

GX_INLINE void gx_xf_single(u32 index, u32 value) {
    gx_xf_header(index, 1u);
    gx_word(value);
}

GX_INLINE void gx_bp(u32 index, u32 value) {
    GX_BYTE = 0x61u;
    gx_word((index << 24) | value);
}

GX_INLINE void gx_vertex(u32 x, u32 y, u32 gray) {
    GX_BYTE = (unsigned char)x;
    GX_BYTE = (unsigned char)y;
    GX_BYTE = (unsigned char)gray;
    GX_BYTE = (unsigned char)gray;
    GX_BYTE = (unsigned char)gray;
    GX_BYTE = 255u;
}

GX_INLINE void gx_quad(u32 left, u32 top, u32 right, u32 bottom, u32 gray) {
    GX_BYTE = 0x80u;
    GX_BYTE = 0u;
    GX_BYTE = 4u;
    gx_vertex(left, top, gray);
    gx_vertex(right, top, gray);
    gx_vertex(right, bottom, gray);
    gx_vertex(left, bottom, gray);
}

__attribute__((section(".game.text"), noinline))
void game_render(u32 paddle_x, u32 ball_x, u32 ball_y, u32 score) {
    /* Direct XY (U8, zero fraction), direct RGBA8, and one color channel. */
    gx_cp(0x30u, 0u);
    gx_cp(0x40u, 0u);
    gx_cp(0x50u, (1u << 9) | (1u << 13));
    gx_cp(0x60u, 0u);
    gx_cp(0x70u, (1u << 13) | (5u << 14));
    gx_cp(0x80u, 0u);
    gx_cp(0x90u, 0u);

    /* Identity position matrix and orthographic 32-by-12 viewport. */
    gx_xf_header(0x0000u, 12u);
    gx_word(0x3f800000u); gx_word(0u); gx_word(0u); gx_word(0u);
    gx_word(0u); gx_word(0x3f800000u); gx_word(0u); gx_word(0u);
    gx_word(0u); gx_word(0u); gx_word(0x3f800000u); gx_word(0u);
    gx_xf_single(0x1005u, 0u);
    gx_xf_single(0x1008u, 1u);
    gx_xf_single(0x1009u, 1u);
    gx_xf_single(0x100eu, 1u);
    gx_xf_single(0x1010u, 1u);
    gx_xf_single(0x1018u, 0u);
    gx_xf_single(0x1019u, 0u);
    gx_xf_header(0x101au, 6u);
    gx_word(0x41800000u); gx_word(0xc0c00000u); gx_word(0x4b7fffffu);
    gx_word(0x43b30000u); gx_word(0x43ae0000u); gx_word(0x4b7fffffu);
    gx_xf_header(0x1020u, 7u);
    gx_word(0x3d800000u); gx_word(0xbf800000u);
    gx_word(0xbe2aaaabu); gx_word(0x3f800000u);
    gx_word(0u); gx_word(0u); gx_word(1u);
    gx_xf_single(0x103fu, 0u);

    /* Explicit scissor, RGB writes, and unlit raster-color passthrough. */
    gx_bp(0x00u, 1u << 4);
    gx_bp(0x20u, (342u << 12) | 342u);
    gx_bp(0x21u, (373u << 12) | 353u);
    gx_bp(0x28u, 0u);
    gx_bp(0x40u, 0u);
    gx_bp(0x41u, 1u << 3);
    gx_bp(0x42u, 0u);
    gx_bp(0x43u, 0u);
    gx_bp(0x59u, (171u << 10) | 171u);
    gx_bp(0xc0u, (1u << 19) | 0xfffau);
    gx_bp(0xc1u, (1u << 19) | (7u << 13) | (7u << 10) | (7u << 7) | (5u << 4));
    gx_bp(0xf3u, (7u << 19) | (7u << 16));
    gx_bp(0xf6u, 0u);
    gx_bp(0xf7u, 0u);

    /* These gray values map to limited-range Y codes 16, 64, 144, 192, 235. */
    gx_quad(0u, 0u, 32u, 12u, 0u);
    gx_quad(0u, 0u, 32u, 1u, 56u);
    gx_quad(0u, 11u, 32u, 12u, 56u);
    gx_quad(0u, 1u, 2u, 11u, 56u);
    gx_quad(30u, 1u, 32u, 11u, 56u);
    if (score > 0u) gx_quad(4u, 1u, 6u, 2u, 149u);
    if (score > 1u) gx_quad(8u, 1u, 10u, 2u, 149u);
    if (score > 2u) gx_quad(12u, 1u, 14u, 2u, 149u);
    gx_quad(2u * (paddle_x - 1u), 10u, 2u * (paddle_x + 2u), 11u, 205u);
    gx_quad(2u * ball_x, ball_y, 2u * (ball_x + 1u), ball_y + 1u, 255u);

    /* Exact 32-by-12 display copy, 64-byte stride, unity scaling, no clear. */
    gx_bp(0x01u, 0x666666u);
    gx_bp(0x02u, 0x666666u);
    gx_bp(0x03u, 0x666666u);
    gx_bp(0x04u, 0x666666u);
    gx_bp(0x53u, (22u << 18) | (21u << 12));
    gx_bp(0x54u, 21u);
    gx_bp(0x4eu, 256u);
    gx_bp(0x4fu, 0xff00u);
    gx_bp(0x50u, 0u);
    gx_bp(0x51u, 0u);
    gx_bp(0x49u, 0u);
    gx_bp(0x4au, (11u << 10) | 31u);
    gx_bp(0x4du, 64u >> 5);
    gx_bp(0x4bu, ((u32)__game_xfb & 0x01ffffffu) >> 5);
    gx_bp(0x52u, 1u << 14);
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
