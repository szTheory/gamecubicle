/* Project platform layer for the third-party 2048.c logic (MIT, local use only).
 *
 * Original project text.  The unmodified upstream translation unit supplies initBoard,
 * addRandom and moveLeft/moveRight/moveUp/moveDown; this file owns the machine-facing
 * platform: VI 128x128 setup, SI pad reads, the project LCG and the 128x128 YUYV renderer.
 * Every constant below is the frozen value in fixtures/game-2048/contract.json.
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

#define GAME_TEXT __attribute__((section(".game.text"), noinline))
#define VI ((volatile uint16_t *)0xcc002000u)
#define SI ((volatile uint32_t *)0xcc006400u)
#define XFB_WORDS ((volatile uint32_t *)0x80011000u)
#define XFB_BYTES ((volatile uint8_t *)0x80011000u)

#define PAD_LEFT 1u
#define PAD_RIGHT 2u
#define PAD_DOWN 4u
#define PAD_UP 8u
#define PAD_DIRECTIONS 15u
#define PAD_A 0x100u
#define POLL_DELAY 1000u

#define SIZE 4
#define CELL 32u
#define BORDER 2u
#define INNER (CELL - 2u * BORDER)
#define WIDTH 128u
#define HEIGHT 128u
#define XFB_WORDS_COUNT (WIDTH * HEIGHT / 2u)
#define BACKGROUND 16u
#define DIGIT 235u
#define TILE_RANGE 11u

/* YUYV word for two pixels of the same luma and neutral chroma. */
#define YUYV(y) (((uint32_t)(y) << 24) | 0x00800080u | ((uint32_t)(y) << 8))

static const uint8_t tile_luma[TILE_RANGE + 1] = {
    16, 32, 48, 64, 80, 96, 112, 128, 144, 160, 176, 192
};

/* 3x5 digit rows, bit 2 is the leftmost column; scaled 2x by the renderer. */
static const uint8_t glyph[10][5] = {
    {7, 5, 5, 5, 7}, {2, 6, 2, 2, 7}, {7, 1, 7, 4, 7}, {7, 1, 7, 1, 7}, {5, 5, 7, 1, 1},
    {7, 4, 7, 1, 7}, {7, 4, 7, 5, 7}, {7, 1, 1, 1, 1}, {7, 5, 7, 5, 7}, {7, 5, 7, 1, 7}
};

/* Decimal digits of 1 << exponent for exponents 0..11. */
static const uint8_t tile_digits[TILE_RANGE + 1][4] = {
    {0, 0, 0, 0}, {2, 0, 0, 0}, {4, 0, 0, 0}, {8, 0, 0, 0},
    {1, 6, 0, 0}, {3, 2, 0, 0}, {6, 4, 0, 0}, {1, 2, 8, 0},
    {2, 5, 6, 0}, {5, 1, 2, 0}, {1, 0, 2, 4}, {2, 0, 4, 8}
};
static const uint8_t tile_digit_count[TILE_RANGE + 1] = {0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4};

/* The XFB section symbol the link script asserts; the renderer addresses the same bytes. */
volatile uint32_t __game2048_xfb[XFB_WORDS_COUNT] __attribute__((section(".game.xfb"), aligned(32)));

static uint8_t board[SIZE][SIZE];
static uint32_t score;
static uint32_t rng_state;

/* The project LCG from the contract; the workload tree's inert rand/srand are shadowed. */
void srand(unsigned int seed) { rng_state = seed; }

int rand(void) {
    rng_state = rng_state * 1103515245u + 12345u;
    return (int)((rng_state >> 16) & 0x7fffu);
}

extern void initBoard(uint8_t board[SIZE][SIZE]);
extern void addRandom(uint8_t board[SIZE][SIZE]);
extern bool moveLeft(uint8_t board[SIZE][SIZE], uint32_t *score);
extern bool moveRight(uint8_t board[SIZE][SIZE], uint32_t *score);
extern bool moveUp(uint8_t board[SIZE][SIZE], uint32_t *score);
extern bool moveDown(uint8_t board[SIZE][SIZE], uint32_t *score);

static inline void poll_pace(void) {
    /* mftb is inherited, not admitted by the profile-7 scan; pace the SI poll with a bounded
     * volatile count instead, so every word of the guest stays inside the admitted set. */
    for (volatile uint32_t count = 0; count < POLL_DELAY; ++count) {}
}

static inline void put_pixel(uint32_t x, uint32_t y, uint8_t luma) {
    XFB_BYTES[(y << 8) + (x << 1)] = luma;
}

GAME_TEXT static void prepare_video(void) {
    /* 128 active lines with VTO/VTE 269 keeps one field at 525 half-lines. */
    VI[0x00u / 2u] = 0x0800u;
    VI[0x02u / 2u] = 0x0001u;
    VI[0x0cu / 2u] = 0u;
    VI[0x0eu / 2u] = 269u;
    VI[0x10u / 2u] = 0u;
    VI[0x12u / 2u] = 269u;
    VI[0x1cu / 2u] = 0x0001u;
    VI[0x1eu / 2u] = 0x1000u;
    VI[0x24u / 2u] = 0x0001u;
    VI[0x26u / 2u] = 0x1000u;
    VI[0x48u / 2u] = 0x0808u;
    VI[0x4au / 2u] = 0u;
}

GAME_TEXT static uint32_t read_pad(void) {
    uint32_t ready;
    __asm__ volatile("rlwinm %0, %1, 3, 31, 31" : "=r"(ready) : "r"(SI[14]));
    if (ready == 0u) return 0u;
    const uint32_t high = SI[1];
    (void)SI[2]; /* Reading both halves releases the sample latch. */
    return (high >> 16) & (PAD_A | PAD_DIRECTIONS);
}

GAME_TEXT static void draw_digits(uint32_t cx, uint32_t cy, uint32_t exponent) {
    const uint32_t count = tile_digit_count[exponent];
    const uint32_t x0 = cx * CELL + BORDER + (INNER - 6u * count) / 2u;
    const uint32_t y0 = cy * CELL + BORDER + (INNER - 10u) / 2u;
    for (uint32_t index = 0; index < count; ++index) {
        const uint32_t digit = tile_digits[exponent][index];
        for (uint32_t row = 0; row < 5u; ++row) {
            const uint8_t bits = glyph[digit][row];
            for (uint32_t column = 0; column < 3u; ++column) {
                if (!(bits & (4u >> column))) continue;
                const uint32_t px = x0 + 6u * index + 2u * column;
                const uint32_t py = y0 + 2u * row;
                put_pixel(px, py, DIGIT);
                put_pixel(px + 1u, py, DIGIT);
                put_pixel(px, py + 1u, DIGIT);
                put_pixel(px + 1u, py + 1u, DIGIT);
            }
        }
    }
}

GAME_TEXT static void draw_board(void) {
    /* Background and the two-pixel cell border are the same luma. */
    for (uint32_t word = 0; word < XFB_WORDS_COUNT; ++word) XFB_WORDS[word] = YUYV(BACKGROUND);
    for (uint32_t cx = 0; cx < SIZE; ++cx) {
        for (uint32_t cy = 0; cy < SIZE; ++cy) {
            uint32_t exponent = board[cx][cy];
            if (exponent == 0u) continue;
            if (exponent > TILE_RANGE) exponent = TILE_RANGE; /* beyond the contracted range */
            const uint32_t x0 = cx * CELL + BORDER;
            const uint32_t y0 = cy * CELL + BORDER;
            for (uint32_t y = y0; y < y0 + INNER; ++y)
                for (uint32_t x = x0; x < x0 + INNER; ++x) put_pixel(x, y, tile_luma[exponent]);
            draw_digits(cx, cy, exponent);
        }
    }
}

GAME_TEXT static bool apply_direction(uint32_t direction) {
    switch (direction) {
    case PAD_LEFT: return moveLeft(board, &score);
    case PAD_RIGHT: return moveRight(board, &score);
    case PAD_UP: return moveUp(board, &score);
    case PAD_DOWN: return moveDown(board, &score);
    default: return false;
    }
}

GAME_TEXT void main(void) {
    uint32_t previous = 0u;

    SI[0] = 0x00400300u;
    SI[12] = 0x01000080u;
    prepare_video();
    initBoard(board);
    score = 0u;
    draw_board();

    for (;;) {
        const uint32_t direction = read_pad() & PAD_DIRECTIONS;
        if (direction != 0u && direction != previous && apply_direction(direction)) {
            addRandom(board);
            draw_board();
        }
        previous = direction;
        poll_pace();
    }
}
