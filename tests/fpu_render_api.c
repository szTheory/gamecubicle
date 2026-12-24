#include "gamecubicle/gamecubicle.h"
#include "gx.h"

#include <stdio.h>
#include <stdlib.h>

enum { IMAGE_SIZE = 192, FRAME_SIZE = 768, DATA_OFFSET = 512 };

static int read_exact(const char *path, uint8_t *data, size_t size) {
    FILE *file = fopen(path, "rb");
    if (!file) return 0;
    int ok = fread(data, 1, size, file) == size && fgetc(file) == EOF && !ferror(file);
    return fclose(file) == 0 && ok;
}

static int valid_image(const uint8_t *image) {
    unsigned seen = 0;
    for (unsigned i = 0; i < IMAGE_SIZE; ++i) {
        if (!image[i] || image[i] > 14 || image[i] != image[i - i % 3]) return 0;
        seen |= 1u << image[i];
    }
    const unsigned expected = (1u << 3) | (1u << 5) | (1u << 6) | (1u << 7) |
                              (1u << 8) | (1u << 9) | (1u << 14);
    return seen == expected;
}

static void commands(uint8_t **out, const gx_fixed_command *list, size_t count) {
    for (size_t i = 0; i < count; ++i) {
        unsigned header = gx_fixed_header_size(&list[i]);
        for (unsigned j = 0; j < header + 4u * list[i].words; ++j)
            *(*out)++ = gx_fixed_byte(&list[i], j, header);
    }
}

static size_t stream(uint8_t *data, const uint8_t *image, unsigned *runs) {
    uint8_t *out = data;
    *runs = 0;
    for (unsigned y = 0; y < 8; ++y) {
        const uint8_t *row = image + 24 * y;
        for (unsigned x = 0; x < 8;) {
            unsigned end = x + 1;
            uint8_t gray = row[3 * x];
            while (end < 8 && row[3 * end] == gray) ++end;
            if (*runs % GC_GX_RENDER_QUADS == 0)
                commands(&out, gx_setup, GX_SETUP_COMMANDS);
            const uint8_t quad[] = {
                0x80, 0, 4,
                4*x, y, gray, gray, gray, 255,
                4*end, y, gray, gray, gray, 255,
                4*end, y+1, gray, gray, gray, 255,
                4*x, y+1, gray, gray, gray, 255
            };
            memcpy(out, quad, sizeof quad);
            out += sizeof quad;
            ++*runs;
            if (*runs % GC_GX_RENDER_QUADS == 0 || (y == 7 && end == 8))
                commands(&out, gx_copy, GX_COPY_COMMANDS);
            x = end;
        }
    }
    return (size_t)(out - data);
}

static void be32(uint8_t *out, uint32_t value) {
    for (unsigned i = 0; i < 4; ++i) out[i] = (uint8_t)(value >> (24 - 8*i));
}

static void emit(uint8_t **out, unsigned op, unsigned reg, unsigned base, unsigned imm) {
    be32(*out, (op << 26) | (reg << 21) | (base << 16) | (imm & 0xffff));
    *out += 4;
}

static void constant(uint8_t **out, unsigned reg, uint32_t value) {
    emit(out, 15, reg, 0, value >> 16);
    emit(out, 24, reg, reg, value);
}

static void program(uint8_t *dol, size_t size) {
    uint8_t *out = dol + 256;
    constant(&out, 3, GC_GX_FIFO);
    constant(&out, 4, 0x80004000);
    emit(&out, 14, 5, 0, size);
    emit(&out, 34, 6, 4, 0);
    emit(&out, 38, 6, 3, 0);
    emit(&out, 14, 4, 4, 1);
    emit(&out, 13, 5, 5, -1);
    be32(out, 0x4082fff0); /* bne to lbz */
    out += 4;
    constant(&out, 3, 0xcc002000);
    const unsigned vi[][2] = {
        {0, 0xc0}, {2, 1}, {0xc, 0}, {0xe, 24}, {0x10, 0}, {0x12, 24},
        {0x1c, 1}, {0x1e, 0x1000}, {0x24, 1}, {0x26, 0x1000}, {0x48, 0x202}, {0x4a, 0}
    };
    for (size_t i = 0; i < sizeof vi / sizeof vi[0]; ++i) {
        emit(&out, 14, 4, 0, vi[i][1]);
        emit(&out, 44, 4, 3, vi[i][0]);
    }
    be32(out, 0x48000000);
    be32(dol, 256);
    be32(dol + 0x1c, DATA_OFFSET);
    be32(dol + 0x48, 0x80003100);
    be32(dol + 0x64, 0x80004000);
    be32(dol + 0x90, (uint32_t)(out + 4 - dol - 256));
    be32(dol + 0xac, (uint32_t)size);
    be32(dol + 0xe0, 0x80003100);
}

static int capture(gc_machine *machine, uint8_t *frame) {
    gc_video_info info = {.struct_size = sizeof info};
    const unsigned field_instructions = 8108100u / 3u;
    for (unsigned i = 0; i < (field_instructions + GC_MAX_BUDGET - 1) / GC_MAX_BUDGET; ++i) {
        gc_progress step = {0};
        if (gc_advance(machine, GC_MAX_BUDGET, &step) != GC_OK ||
            step.stop != GC_BUDGET_EXHAUSTED || step.retired != GC_MAX_BUDGET) {
            fprintf(stderr, "Guest stopped at %08x word %08x\n", step.pc, step.instruction);
            return 0;
        }
        if (gc_query_video(machine, &info) == GC_NO_FRAME) continue;
        return gc_read_video(machine, &info, frame, FRAME_SIZE) == GC_OK &&
               info.flags == 0 && info.format == GC_VIDEO_YUYV422 &&
               info.width == 32 && info.height == 12 && info.stride_bytes == 64 &&
               info.required_bytes == FRAME_SIZE && info.field_serial == 1 && info.parity == 0;
    }
    return 0;
}

static void report(void) {
    const struct { const char *name; unsigned checks; } cases[] = {
        {"buffer", 3}, {"profile8", 1}, {"stream", 2}, {"frame_geometry", 7},
        {"frame_bytes", FRAME_SIZE}, {"nonblank", 2}
    };
    puts("FPU_RENDER_PASS cases=6");
#ifdef NDEBUG
    printf("{\"ndebug\":true,\"cases\":[");
#else
    printf("{\"ndebug\":false,\"cases\":[");
#endif
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        printf("%s{\"name\":\"fpu_render_%s\",\"checks\":%u,\"status\":\"passed\"}",
               i ? "," : "", cases[i].name, cases[i].checks);
    puts("]}");
}

static int run_render(const uint8_t *image, const uint8_t *expected, int wrong) {
    uint8_t frame[FRAME_SIZE];
    /* At most one run per source pixel, rounded up to a whole batch. */
    enum { BATCHES = (64 + GC_GX_RENDER_QUADS - 1) / GC_GX_RENDER_QUADS };
    uint8_t dol[DATA_OFFSET + BATCHES * GC_GX_RENDER_BYTES] = {0};
    unsigned runs;
    size_t size = stream(dol + DATA_OFFSET, image, &runs);
    if (runs != (wrong ? 38u : 37u) || size != (wrong ? 2522u : 2495u)) return 1;
    program(dol, size);
    gc_create_options options = {
        .struct_size = sizeof options, .profile = GC_PROFILE_HOMEBREW_FPU, .format = GC_CONTENT_DOL
    };
    gc_machine *machine = NULL;
    if (gc_create_homebrew_ex(&options, dol, DATA_OFFSET + size, &machine) != GC_OK) return 1;
    int ok = capture(machine, frame);
    gc_destroy(machine);
    if (!ok) return 1;
    int equal = memcmp(frame, expected, FRAME_SIZE) == 0;
    if (wrong && !equal) {
        fputs("EXPECTED_FPU_RENDER_WRONG_RESULT\n", stderr);
        return 42;
    }
    if (wrong || !equal) return 1;
    for (size_t i = 2; i < FRAME_SIZE; i += 2) {
        if (frame[i] != frame[0]) {
            return 0;
        }
    }
    return 1;
}

int main(int argc, char **argv) {
    int wrong = argc == 4 && strcmp(argv[3], "--wrong-result") == 0;
    if (!wrong && argc != 3) return 1;
    uint8_t image[IMAGE_SIZE], expected[FRAME_SIZE];
    if (!read_exact(argv[1], image, sizeof image) || !valid_image(image) ||
        !read_exact(argv[2], expected, sizeof expected)) return 1;
    /* A stale frame must fail the baseline, never count as a detected fault. */
    if (run_render(image, expected, 0) != 0) return 1;
    if (wrong) {
        image[0] ^= 1;
        return run_render(image, expected, 1);
    }
    report();
    return 0;
}
