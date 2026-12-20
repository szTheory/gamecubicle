/* Replay the independent route tape against a locally supplied DOL. */
#include "gamecubicle/gamecubicle.h"

#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    WIDTH = 32,
    HEIGHT = 12,
    FIELD_TICKS = 8108100,
    INPUT_SAMPLE_OFFSET = 240000,
    WORK_LIMIT = 4096,
    WORK_STEP = 64
};

static const uint32_t mailbox = UINT32_C(0x80011400);

typedef struct {
    uint32_t input;
    unsigned x;
    unsigned y;
    bool won;
} step;

static const char board[6][9] = {
    "########",
    "#S...#.#",
    "#.#....#",
    "#...#..#",
    "#.#...G#",
    "########"
};

static const step ready = {0, 1, 1, false};
static const step upper[] = {
    {GC_PAD_LEFT, 1, 1, false}, {0, 1, 1, false},
    {GC_PAD_RIGHT, 2, 1, false}, {GC_PAD_RIGHT, 2, 1, false},
    {0, 2, 1, false}, {GC_PAD_RIGHT, 3, 1, false}, {0, 3, 1, false},
    {GC_PAD_RIGHT, 4, 1, false}, {0, 4, 1, false},
    {GC_PAD_DOWN, 4, 2, false}, {0, 4, 2, false},
    {GC_PAD_RIGHT, 5, 2, false}, {0, 5, 2, false},
    {GC_PAD_RIGHT, 6, 2, false}, {0, 6, 2, false},
    {GC_PAD_DOWN, 6, 3, false}, {0, 6, 3, false},
    {GC_PAD_DOWN, 6, 4, true}, {0, 6, 4, true},
    {GC_PAD_LEFT, 6, 4, true},
    {GC_PAD_A | GC_PAD_UP, 1, 1, false}, {GC_PAD_A, 1, 1, false}
};

static const step lower[] = {
    {GC_PAD_DOWN, 1, 2, false}, {0, 1, 2, false},
    {GC_PAD_UP | GC_PAD_DOWN, 1, 2, false}, {GC_PAD_UP, 1, 2, false},
    {0, 1, 2, false}, {GC_PAD_UP, 1, 1, false}, {0, 1, 1, false},
    {GC_PAD_DOWN, 1, 2, false}, {0, 1, 2, false},
    {GC_PAD_DOWN, 1, 3, false}, {0, 1, 3, false},
    {GC_PAD_RIGHT, 2, 3, false}, {0, 2, 3, false},
    {GC_PAD_RIGHT, 3, 3, false}, {0, 3, 3, false},
    {GC_PAD_DOWN, 3, 4, false}, {0, 3, 4, false},
    {GC_PAD_RIGHT, 4, 4, false}, {0, 4, 4, false},
    {GC_PAD_RIGHT, 5, 4, false}, {0, 5, 4, false},
    {GC_PAD_RIGHT, 6, 4, true}
};

typedef struct {
    gc_machine *machine;
    uint64_t tick;
    uint32_t partition;
    unsigned max_work;
    const char *control;
} replay;

static bool advance_to(replay *r, uint64_t target) {
    if (target < r->tick || (target - r->tick) % 3 != 0) return false;
    while (r->tick < target) {
        const uint64_t left = (target - r->tick) / 3;
        const uint32_t count = left < r->partition ? (uint32_t)left : r->partition;
        gc_progress progress = {0};
        if (gc_advance(r->machine, count, &progress) != GC_OK ||
            progress.stop != GC_BUDGET_EXHAUSTED || progress.retired != count) {
            fprintf(stderr, "route advance tick=%llu pc=%08x insn=%08x stop=%u retired=%u\n",
                    (unsigned long long)r->tick, progress.pc, progress.instruction,
                    (unsigned)progress.stop, progress.retired);
            return false;
        }
        r->tick += count * 3u;
    }
    return true;
}

static uint32_t word(const unsigned char *bytes) {
    return (uint32_t)bytes[0] << 24 | (uint32_t)bytes[1] << 16 |
           (uint32_t)bytes[2] << 8 | bytes[3];
}

static int check_update(replay *r, unsigned serial, const step *expected) {
    for (unsigned work = WORK_STEP; work <= WORK_LIMIT; work += WORK_STEP) {
        const uint64_t tick = (uint64_t)serial * FIELD_TICKS + INPUT_SAMPLE_OFFSET + work * 3u;
        unsigned char state[20];
        if (!advance_to(r, tick) ||
            gc_read_memory(r->machine, mailbox, state, sizeof state) != GC_OK) return EXIT_FAILURE;
        if (word(state) != 0x47435250u || word(state + 4) != serial) continue;
        if (work > r->max_work) r->max_work = work;
        const unsigned x = expected->x + (serial == 2 && r->control &&
                                           strcmp(r->control, "wrong-state") == 0);
        if (word(state + 8) != x || word(state + 12) != expected->y ||
            word(state + 16) != (unsigned)expected->won) {
            fprintf(stderr, "route state field=%u expected=(%u,%u,%u) actual=(%u,%u,%u)\n",
                    serial, x, expected->y, expected->won, word(state + 8),
                    word(state + 12), word(state + 16));
            return 42;
        }
        return EXIT_SUCCESS;
    }
    fprintf(stderr, "route state deadline field=%u\n", serial);
    return EXIT_FAILURE;
}

static int check_field(const replay *r, unsigned serial, const step *expected) {
    unsigned char data[WIDTH * HEIGHT * 2];
    gc_video_info info = {.struct_size = sizeof info};
    if (gc_read_video(r->machine, &info, data, sizeof data) != GC_OK ||
        info.flags || info.format != GC_VIDEO_YUYV422 || info.width != WIDTH ||
        info.height != HEIGHT || info.stride_bytes != WIDTH * 2 ||
        info.required_bytes != sizeof data || info.field_serial != serial ||
        info.parity != (serial - 1u) % 2u || info.latch_tick != (uint64_t)serial * FIELD_TICKS) {
        fprintf(stderr, "route video metadata field=%u actual=%llu tick=%llu size=%ux%u flags=%u\n",
                serial, (unsigned long long)info.field_serial,
                (unsigned long long)info.latch_tick, info.width, info.height, info.flags);
        return EXIT_FAILURE;
    }
    for (unsigned y = 0; y < HEIGHT; ++y) {
        for (unsigned x = 0; x < WIDTH; ++x) {
            const unsigned cell_x = x / 4;
            const unsigned cell_y = y / 2;
            const char cell = board[cell_y][cell_x];
            unsigned luma = cell == '#' ? 48 : cell == 'G' ? 144 : 16;
            if (cell_x == expected->x && cell_y == expected->y) luma = 235;
            if (serial == 1 && x == 0 && y == 0 && r->control &&
                strcmp(r->control, "wrong-pixel") == 0) ++luma;
            const unsigned index = 2 * (WIDTH * y + x);
            if (data[index] != luma || data[index + 1] != 128) {
                fprintf(stderr, "route pixel field=%u x=%u y=%u expected=%u actual=%u chroma=%u\n",
                        serial, x, y, luma, data[index], data[index + 1]);
                return 42;
            }
        }
    }
    return EXIT_SUCCESS;
}

static int run_tape(replay *r, const step *tape, size_t count) {
    for (unsigned n = 0; n <= count; ++n) {
        const gc_pad_port pad = {
            .struct_size = sizeof pad, .device = GC_PAD_STANDARD,
            .buttons = n < count ? tape[n].input : 0
        };
        if (gc_set_pad_port(r->machine, 0, &pad) != GC_OK ||
            !advance_to(r, (uint64_t)(n + 1) * FIELD_TICKS)) return EXIT_FAILURE;
        int result = check_field(r, n + 1, n ? &tape[n - 1] : &ready);
        if (result != EXIT_SUCCESS) return result;
        if (n < count) {
            result = check_update(r, n + 1, &tape[n]);
            if (result != EXIT_SUCCESS) return result;
        }
    }
    return EXIT_SUCCESS;
}

static bool create(replay *r, const unsigned char *dol, size_t size) {
    const gc_create_options options = {
        .struct_size = sizeof options, .profile = GC_PROFILE_HOMEBREW_SI,
        .format = GC_CONTENT_DOL
    };
    if (gc_create_homebrew_ex(&options, dol, size, &r->machine) != GC_OK) {
        fputs("route DOL admission\n", stderr);
        return false;
    }
    return true;
}

static int run(const unsigned char *dol, size_t size, const char *name, const step *tape,
               size_t count, uint32_t partition, const char *control) {
    replay r = {.partition = partition, .control = control};
    if (!create(&r, dol, size)) return EXIT_FAILURE;
    const int result = run_tape(&r, tape, count);
    if (result == EXIT_SUCCESS) {
        printf("route_guest_pass route=%s partition=%u fields=%zu update_work_upper=%u\n",
               name, partition, count + 1, r.max_work);
    }
    gc_destroy(r.machine);
    return result;
}

static bool check_isolation(const unsigned char *dol, size_t size) {
    replay first = {.partition = GC_MAX_BUDGET};
    replay second = {.partition = GC_MAX_BUDGET};
    gc_video_info no_frame = {.struct_size = sizeof no_frame};
    bool ok =
        create(&first, dol, size) && create(&second, dol, size) &&
        run_tape(&first, &lower[0], 1) == EXIT_SUCCESS &&
        gc_query_video(second.machine, &no_frame) == GC_NO_FRAME &&
        run_tape(&second, &lower[0], 1) == EXIT_SUCCESS &&
        gc_reset(first.machine) == GC_OK &&
        gc_query_video(first.machine, &no_frame) == GC_NO_FRAME &&
        check_field(&second, 2, &lower[0]) == EXIT_SUCCESS;
    if (ok) {
        first.tick = 0;
        ok = advance_to(&first, FIELD_TICKS) && check_field(&first, 1, &ready) == EXIT_SUCCESS;
    }
    if (ok) puts("route_isolation_pass");
    else fputs("route machine/reset isolation\n", stderr);
    if (first.machine) gc_destroy(first.machine);
    if (second.machine) gc_destroy(second.machine);
    return ok;
}

int main(int argc, char **argv) {
    if (argc < 2 || argc > 3 || (argc == 3 && strcmp(argv[2], "wrong-state") != 0 &&
                                strcmp(argv[2], "wrong-pixel") != 0)) {
        fputs("usage: route_guest DOL [wrong-state|wrong-pixel]\n", stderr);
        return EXIT_FAILURE;
    }
    unsigned char dol[65536];
    FILE *file = fopen(argv[1], "rb");
    if (!file) {
        perror("route DOL open");
        return EXIT_FAILURE;
    }
    const size_t size = fread(dol, 1, sizeof dol, file);
    const bool valid = size > 0 && feof(file) && !ferror(file);
    if (fclose(file) != 0 || !valid) {
        fputs("route DOL read\n", stderr);
        return EXIT_FAILURE;
    }
    if (argc == 3)
        return run(dol, size, "upper", upper, sizeof upper / sizeof *upper, GC_MAX_BUDGET, argv[2]);
    const uint32_t partitions[] = {GC_MAX_BUDGET, 997};
    for (size_t i = 0; i < sizeof partitions / sizeof *partitions; ++i) {
        if (run(dol, size, "upper", upper, sizeof upper / sizeof *upper, partitions[i], NULL) ||
            run(dol, size, "lower", lower, sizeof lower / sizeof *lower, partitions[i], NULL))
            return EXIT_FAILURE;
    }
    return check_isolation(dol, size) ? EXIT_SUCCESS : EXIT_FAILURE;
}
