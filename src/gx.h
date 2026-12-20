#ifndef GC_INTERNAL_GX_H
#define GC_INTERNAL_GX_H

#include "gamecubicle/gamecubicle.h"
#include <stdint.h>
#include <string.h>

#define GC_GX_FIFO UINT32_C(0xcc008000)
#define GC_GX_XFB_PHYSICAL UINT32_C(0x11000)
#define GC_GX_XFB (GC_HOMEBREW_RAM_BASE + GC_GX_XFB_PHYSICAL)
#define GC_GX_WIDTH 32u
#define GC_GX_HEIGHT 12u
#define GC_GX_STRIDE (GC_GX_WIDTH * 2u)
#define GC_GX_XFB_BYTES (GC_GX_STRIDE * GC_GX_HEIGHT)
#define GC_GX_RGB_BYTES (GC_GX_WIDTH * GC_GX_HEIGHT * 3u)
#define GC_GX_COMMAND_BYTES 53u
#define GC_GX_RENDER_BYTES 644u
#define GC_GX_RENDER_COMMANDS 57u
#define GC_GX_QUAD_BYTES 27u
#define GC_GX_RENDER_QUADS 10u

typedef enum gx_phase { GX_SETUP, GX_DRAW, GX_COPY } gx_phase;

typedef struct gc_gx {
    uint8_t rgb[GC_GX_RGB_BYTES];
    uint8_t pending[GC_GX_COMMAND_BYTES];
    uint8_t pending_size, config_index, quads;
    gx_phase phase;
    uint16_t stores, commands;
    uint64_t completed_copies;
#ifdef GC_TEST_ALLOCATIONS
    uint8_t active_trace[GC_GX_RENDER_BYTES], completed_trace[GC_GX_RENDER_BYTES];
    uint16_t completed_stores, completed_commands;
#endif
} gc_gx;

typedef struct gx_fixed_command {
    uint8_t opcode, words;
    uint16_t register_address;
    uint32_t values[12];
} gx_fixed_command;

#define GX_CP(reg, word) {0x08u, 1u, (reg), {(word)}}
#define GX_XF(reg, word) {0x10u, 1u, (reg), {(word)}}
#define GX_BP(reg, word) {0x61u, 1u, 0u, {((uint32_t)(reg) << 24) | (word)}}

/* Exact state cut of the authored stream. Direct XY/U8 and RGBA8, one unlit
 * color channel, scoped scissor, RGB writes, and raster-color passthrough.
 * Each render explicitly sets every required register in this order. */
static const gx_fixed_command gx_setup[] = {
    GX_CP(0x30u, 0u), GX_CP(0x40u, 0u), GX_CP(0x50u, 0x2200u),
    GX_CP(0x60u, 0u), GX_CP(0x70u, 0x16000u), GX_CP(0x80u, 0u), GX_CP(0x90u, 0u),
    {0x10u, 12u, 0u, {0x3f800000u, 0u, 0u, 0u, 0u, 0x3f800000u, 0u, 0u, 0u, 0u, 0x3f800000u, 0u}},
    GX_XF(0x1005u, 0u), GX_XF(0x1008u, 1u), GX_XF(0x1009u, 1u),
    GX_XF(0x100eu, 1u), GX_XF(0x1010u, 1u), GX_XF(0x1018u, 0u), GX_XF(0x1019u, 0u),
    {0x10u, 6u, 0x101au, {0x41800000u, 0xc0c00000u, 0x4b7fffffu, 0x43b30000u, 0x43ae0000u, 0x4b7fffffu}},
    {0x10u, 7u, 0x1020u, {0x3d800000u, 0xbf800000u, 0xbe2aaaabu, 0x3f800000u, 0u, 0u, 1u}},
    GX_XF(0x103fu, 0u),
    GX_BP(0x00u, 0x10u), GX_BP(0x20u, 0x156156u), GX_BP(0x21u, 0x175161u),
    GX_BP(0x28u, 0u), GX_BP(0x40u, 0u), GX_BP(0x41u, 8u), GX_BP(0x42u, 0u), GX_BP(0x43u, 0u),
    GX_BP(0x59u, 0x02acabu), GX_BP(0xc0u, 0x08fffau), GX_BP(0xc1u, 0x08ffd0u),
    GX_BP(0xf3u, 0x3f0000u), GX_BP(0xf6u, 0u), GX_BP(0xf7u, 0u),
};

/* Fixed rectangle, aligned MEM1 destination, unit scale, no clear. */
static const gx_fixed_command gx_copy[] = {
    GX_BP(0x01u, 0x666666u), GX_BP(0x02u, 0x666666u), GX_BP(0x03u, 0x666666u), GX_BP(0x04u, 0x666666u),
    GX_BP(0x53u, (22u << 18) | (21u << 12)), GX_BP(0x54u, 21u), GX_BP(0x4eu, 256u),
    GX_BP(0x4fu, 0xff00u), GX_BP(0x50u, 0u), GX_BP(0x51u, 0u), GX_BP(0x49u, 0u),
    GX_BP(0x4au, ((GC_GX_HEIGHT - 1u) << 10) | (GC_GX_WIDTH - 1u)),
    GX_BP(0x4du, GC_GX_STRIDE / 32u), GX_BP(0x4bu, GC_GX_XFB_PHYSICAL / 32u),
    GX_BP(0x52u, 1u << 14),
};
#undef GX_CP
#undef GX_XF
#undef GX_BP

#define GX_SETUP_COMMANDS (sizeof(gx_setup) / sizeof(gx_setup[0]))
#define GX_COPY_COMMANDS (sizeof(gx_copy) / sizeof(gx_copy[0]))
_Static_assert(GX_SETUP_COMMANDS + GC_GX_RENDER_QUADS + GX_COPY_COMMANDS == GC_GX_RENDER_COMMANDS,
               "GX command count");
_Static_assert(GC_GX_XFB_PHYSICAL % 32u == 0 && GC_GX_STRIDE % 32u == 0 &&
               GC_GX_XFB_BYTES == 768u && GC_GX_XFB_PHYSICAL + GC_GX_XFB_BYTES <= GC_HOMEBREW_RAM_SIZE,
               "fixed GX copy range");

static inline unsigned gx_fixed_header_size(const gx_fixed_command *command) {
    if (command->opcode == 0x10u) return 5u;
    return command->opcode == 0x08u ? 2u : 1u;
}

static inline uint8_t gx_fixed_byte(const gx_fixed_command *command, unsigned index, unsigned header) {
    if (index == 0u) return command->opcode;
    if (index >= header) {
        const unsigned byte = index - header;
        return (uint8_t)(command->values[byte / 4u] >> ((3u - byte % 4u) * 8u));
    }
    if (command->opcode == 0x08u || index == 4u) return (uint8_t)command->register_address;
    if (index == 3u) return (uint8_t)(command->register_address >> 8);
    return index == 2u ? (uint8_t)(command->words - 1u) : 0u;
}

/* Validate every vertex before changing any pixel. Half-open coverage and
 * opaque uniform gray avoid interpolator, blending, and clipping semantics. */
static inline int gx_quad(gc_gx *gx, uint8_t final_byte) {
    const uint8_t *v = gx->pending + 3;
    const unsigned x0 = v[0], y0 = v[1], x1 = v[6], y1 = v[13];
    const uint8_t gray = v[2];
    if (x0 >= x1 || x1 > GC_GX_WIDTH || y0 >= y1 || y1 > GC_GX_HEIGHT ||
        v[7] != y0 || v[12] != x1 || v[18] != x0 || v[19] != y1)
        return 1;
    for (unsigned vertex = 0; vertex < 4u; ++vertex) {
        const unsigned at = vertex * 6u;
        const uint8_t alpha = vertex == 3u ? final_byte : v[at + 5u];
        if (v[at + 2u] != gray || v[at + 3u] != gray || v[at + 4u] != gray || alpha != 255u)
            return 1;
    }
    for (unsigned y = y0; y < y1; ++y)
        memset(gx->rgb + 3u * (y * GC_GX_WIDTH + x0), gray, 3u * (x1 - x0));
    return 0;
}

static inline uint8_t gx_y(uint8_t gray) {
    return (uint8_t)(16u + (219u * gray + 127u) / 255u);
}

static inline void gx_copy_pixels(const gc_gx *gx, uint8_t *destination) {
    uint8_t packed[GC_GX_XFB_BYTES];
    for (unsigned pair = 0u; pair < GC_GX_WIDTH * GC_GX_HEIGHT / 2u; ++pair) {
        packed[pair * 4u] = gx_y(gx->rgb[pair * 6u]);
        packed[pair * 4u + 1u] = 128u;
        packed[pair * 4u + 2u] = gx_y(gx->rgb[pair * 6u + 3u]);
        packed[pair * 4u + 3u] = 128u;
    }
    memcpy(destination, packed, sizeof(packed));
}

/* Each accepted store consumes one byte. A valid partial command can span
 * advances. A refusal preserves the accepted prefix and completed effects. */
static inline int gx_write_byte(gc_gx *gx, uint8_t value, uint8_t *checked_copy) {
    if (gx->stores == GC_GX_RENDER_BYTES || gx->commands == GC_GX_RENDER_COMMANDS) return 1;
    const unsigned index = gx->pending_size;
    const uint8_t opcode = index ? gx->pending[0] : value;
    const int drawing = gx->phase == GX_DRAW && opcode == 0x80u;
    const int copy = gx->phase == GX_COPY || (gx->phase == GX_DRAW && !drawing);
    unsigned size;
    if (drawing) {
        if (gx->quads == GC_GX_RENDER_QUADS || (index == 1u && value != 0u) ||
            (index == 2u && value != 4u)) return 1;
        size = GC_GX_QUAD_BYTES;
    } else {
        if (copy && !gx->quads) return 1;
        const gx_fixed_command *expected = copy ? &gx_copy[gx->config_index] : &gx_setup[gx->config_index];
        const unsigned header = gx_fixed_header_size(expected);
        size = header + 4u * expected->words;
        if (value != gx_fixed_byte(expected, index, header)) return 1;
    }

    const int complete = index + 1u == size;
    const int trigger = complete && copy && gx->config_index + 1u == GX_COPY_COMMANDS;
    if (trigger && (!checked_copy || gx->completed_copies == UINT64_MAX)) return 1;
    if (complete && drawing && gx_quad(gx, value)) return 1;
#ifdef GC_TEST_ALLOCATIONS
    gx->active_trace[gx->stores] = value;
#endif
    ++gx->stores;
    if (!complete) {
        gx->pending[index] = value;
        ++gx->pending_size;
        return 0;
    }

    gx->pending_size = 0u;
    ++gx->commands;
    if (drawing) {
        ++gx->quads;
    } else if (trigger) {
        gx_copy_pixels(gx, checked_copy);
        ++gx->completed_copies;
#ifdef GC_TEST_ALLOCATIONS
        memcpy(gx->completed_trace, gx->active_trace, gx->stores);
        gx->completed_stores = gx->stores;
        gx->completed_commands = gx->commands;
#endif
        gx->commands = gx->stores = gx->quads = gx->config_index = 0u;
        gx->phase = GX_SETUP;
    } else if (copy) {
        ++gx->config_index;
        gx->phase = GX_COPY;
    } else if (++gx->config_index == GX_SETUP_COMMANDS) {
        gx->config_index = 0u;
        gx->phase = GX_DRAW;
    }
    return 0;
}

#ifdef GC_TEST_ALLOCATIONS
/* Copy-only observation. This symbol is omitted from the installed archive. */
int gc_test_gx_snapshot(const gc_machine *machine, gc_gx *out);
#endif

#endif
