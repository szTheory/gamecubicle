/* Original direct-entry route puzzle for the GameCubicle SI profile. */
typedef unsigned int u32;
typedef unsigned short u16;

#define GAME_TEXT __attribute__((section(".game.text"), noinline))
#define VI ((volatile u16 *)0xcc002000u)
#define SI ((volatile u32 *)0xcc006400u)
#define FIELD_TIMEBASE 675675u
#define POLL_OFFSET_TIMEBASE 20000u /* 240,000 model ticks, after the port-0 poll. */
#define PAD_LEFT 1u
#define PAD_RIGHT 2u
#define PAD_DOWN 4u
#define PAD_UP 8u
#define PAD_DIRECTIONS 15u
#define PAD_A 0x100u
#define START_CELL 9u
#define GOAL_CELL 38u
#define CELL_COUNT 48u

#define YUYV(y) (((y) << 24) | 0x00800080u | ((y) << 8))

volatile u32 __route_xfb[192] __attribute__((section(".game.xfb"), aligned(32)));
volatile u32 __route_mailbox[5] __attribute__((section(".game.mailbox"), aligned(4)));

static inline int ticks_until(u32 deadline) {
    u32 count;
    int remaining;
    __asm__ volatile("mftb %0, 268\n\tsubf %1, %0, %2"
                     : "=&r"(count), "=r"(remaining) : "r"(deadline));
    return remaining;
}

GAME_TEXT static void prepare_video(void) {
    /* Twelve active rows, two scanlines per tile, and nominal field timing. */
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
    u32 ready;
    __asm__ volatile("rlwinm %0, %1, 3, 31, 31" : "=r"(ready) : "r"(SI[14]));
    if (ready == 0u) return 0u;
    const u32 high = SI[1];
    (void)SI[2]; /* Reading both halves releases the sample latch. */
    return (high >> 16) & (PAD_A | PAD_DIRECTIONS);
}

GAME_TEXT static u32 tile_is_wall(u32 cell) {
    u32 column;
    __asm__ volatile("rlwinm %0, %1, 0, 29, 31" : "=r"(column) : "r"(cell));
    if (cell < 8u || cell >= 40u || column == 0u || column == 7u ||
        cell == 13u || cell == 18u || cell == 28u || cell == 34u) return 1u;
    return 0u;
}

GAME_TEXT static u32 tile_color(u32 cell) {
    if (tile_is_wall(cell)) return YUYV(48u);
    if (cell == GOAL_CELL) return YUYV(144u);
    return YUYV(16u);
}

GAME_TEXT static void paint_tile(u32 cell, u32 color) {
    const u32 word = (cell & 7u) * 2u + (cell >> 3) * 32u;
    volatile u32 *tile = &__route_xfb[word];
    /* Keep the address in a register so the stores use supported D-form words. */
    __asm__ volatile("" : "+r"(tile));
    tile[0] = color;
    tile[1] = color;
    tile[16] = color;
    tile[17] = color;
}

GAME_TEXT static void publish(u32 serial, u32 cell) {
    __route_mailbox[2] = cell & 7u;
    __route_mailbox[3] = cell >> 3;
    if (cell == GOAL_CELL) __route_mailbox[4] = 1u;
    else __route_mailbox[4] = 0u;
    __route_mailbox[1] = serial;
}

GAME_TEXT static u32 direction_sample(u32 buttons) {
    if (buttons == 0u || buttons == PAD_LEFT || buttons == PAD_RIGHT ||
        buttons == PAD_DOWN || buttons == PAD_UP) return buttons;
    return PAD_DIRECTIONS; /* Keep a chord latched until all directions are up. */
}

GAME_TEXT static u32 move(u32 cell, u32 direction) {
    if (cell == GOAL_CELL) return cell;
    u32 target = cell;
    if (direction == PAD_LEFT) target -= 1u;
    if (direction == PAD_RIGHT) target += 1u;
    if (direction == PAD_DOWN) target += 8u;
    if (direction == PAD_UP) target -= 8u;
    if (tile_is_wall(target)) return cell;
    return target;
}

GAME_TEXT void route_main(void) {
    u32 cell = START_CELL;
    u32 previous_direction = 0u;
    u32 previous_a = 0u;
    u32 serial = 0u;
    u32 deadline = FIELD_TIMEBASE + POLL_OFFSET_TIMEBASE;

    SI[0] = 0x00400300u;
    /* Port 0, one poll at half-line 15. The next interval crosses the field end. */
    SI[12] = 0x01000080u;
    prepare_video();
    for (u32 tile = 0u; tile < CELL_COUNT; ++tile) paint_tile(tile, tile_color(tile));
    paint_tile(cell, YUYV(235u));
    __route_mailbox[0] = 0x47435250u;
    publish(serial, cell);

    for (;;) {
        while (ticks_until(deadline) > 0) {}
        deadline += FIELD_TIMEBASE;
        ++serial;
        const u32 buttons = read_pad();
        const u32 a = buttons & PAD_A;
        const u32 sampled_direction = direction_sample(buttons & PAD_DIRECTIONS);
        const u32 old_cell = cell;
        if (a && !previous_a) {
            cell = START_CELL;
        } else if (sampled_direction != previous_direction && previous_direction != PAD_DIRECTIONS) {
            cell = move(cell, sampled_direction);
        }
        previous_a = a;
        if (sampled_direction == 0u || previous_direction != PAD_DIRECTIONS)
            previous_direction = sampled_direction;
        if (cell != old_cell) {
            paint_tile(old_cell, tile_color(old_cell));
            paint_tile(cell, YUYV(235u));
        }
        publish(serial, cell);
    }
}
