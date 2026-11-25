#ifndef GC_VI_H
#define GC_VI_H
#include "gamecubicle/gamecubicle.h"

/* homebrew-vi-1 time-model constants (private; no exported symbol).
 * K (GC_TICKS_PER_RETIRED) is a versioned model constant, never a hardware cycle count:
 * ticks advance by K per retired instruction and GC_TIME_MODEL_VERSION changes whenever
 * that mapping, the time-base divisor or the tick rate changes. The tick rate is the
 * 486 MHz core clock figure; the time base counts at one twelfth of it (40.5 MHz). */
#define GC_TICKS_PER_RETIRED 3u
#define GC_TICKS_PER_TIMEBASE 12u
#define GC_TIME_MODEL_VERSION 1u
#define GC_TICKS_PER_SECOND 486000000u

/* Video-interface (VI) register file of homebrew-vi-1 (private; all static, no exported symbol).
 * The block sits at GC_VI_BASE and spans GC_VI_SPAN bytes of 16-bit register halves, so a table
 * index is the byte offset divided by two. Names, widths, masks and reset values are project
 * words: offsets, widths and field positions are facts cross-checked against two public sources
 * (see the phase VI-SOURCES record); every reset value is project-defined and makes no claim
 * about any firmware or console state. Per row the comment names the source tier: A is the
 * community register document, B is the homebrew library video code, project means neither fixes
 * the value. The beam fields (half_line, frame_half_line, next_tick and the rest) are declared
 * here with their tick-0 values; the polled beam that advances them is a later plan. */
#define GC_VI_BASE UINT32_C(0xCC002000)
#define GC_VI_SPAN 0x80u
/* One sample period is 486 MHz / 13.5 MHz = 36 ticks; a nominal half-line is 429 of them. */
#define GC_VI_SAMPLE_TICKS 36u
#define GC_VI_HLW_NOMINAL 429u
#define GC_VI_FIELD_NOMINAL 525u

/* Row kinds. A hole faults on every access; READ_ONLY registers are computed on read and
 * ignore stores; DI_HIGH registers carry the display-interrupt status in bit 15. */
enum { GC_VI_HOLE = 0, GC_VI_RW, GC_VI_READ_ONLY, GC_VI_DI_HIGH };
typedef struct gc_vi_row { uint16_t mask; uint16_t reset; uint8_t kind; } gc_vi_row;

/* Index = byte offset / 2; every row not listed is a hole (kind 0). */
static const gc_vi_row gc_vi_table[64] = {
    [0x00 >> 1] = {0x3FFF, 0x0F06, GC_VI_RW}, /* VTR: EQU 3:0, ACV 13:4; tiers A and B */
};

typedef struct gc_vi {
    uint16_t r[64];             /* stored register halves, indexed by offset / 2 */
    uint8_t int_status;         /* display-interrupt status, INT k in bit k */
    uint8_t parity;             /* 0 for the first field of a frame, 1 for the second */
    uint32_t hlw;               /* active half-line width in sample periods */
    uint32_t field_len;         /* half-lines in the current field */
    uint32_t ticks_per_half_line;
    uint32_t half_line;         /* half-line within the current field */
    uint32_t frame_half_line;   /* half-line within the frame */
    uint64_t fields;            /* completed fields since reset */
    uint64_t next_tick;         /* tick of the next half-line boundary */
    uint64_t line_tick;         /* tick of the start of the current line */
} gc_vi;

/* Register file and beam at their tick-0 state. */
static inline void vi_reset(gc_vi *v) {
    *v = (gc_vi){{0}, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
    for (size_t i = 0; i < sizeof(v->r) / sizeof(v->r[0]); ++i) v->r[i] = gc_vi_table[i].reset;
    v->hlw = GC_VI_HLW_NOMINAL;
    v->field_len = GC_VI_FIELD_NOMINAL;
    v->ticks_per_half_line = GC_VI_SAMPLE_TICKS * GC_VI_HLW_NOMINAL;
    v->next_tick = v->ticks_per_half_line;
}

/* The row for a block offset, or NULL for an odd offset, an offset past the block or a hole. */
static inline const gc_vi_row *vi_lookup(uint32_t offset) {
    if ((offset & 1u) || offset >= GC_VI_SPAN) return NULL;
    const gc_vi_row *row = &gc_vi_table[offset >> 1];
    return row->kind == GC_VI_HOLE ? NULL : row;
}

/* Read one 16-bit half at a block offset; now is the model tick the read observes. Returns
 * nonzero for a hole (nothing written to *out). */
static inline int vi_read16(const gc_vi *v, uint32_t offset, uint64_t now, uint32_t *out) {
    const gc_vi_row *row = vi_lookup(offset);
    if (!row) return 1;
    if (row->kind == GC_VI_READ_ONLY) {
        if (offset == 0x2Cu) { /* DPV: one plus the frame half-line over two */
            *out = 1u + v->frame_half_line / 2u;
        } else {               /* DPH: one plus whole sample periods into the line, at most twice the width */
            const uint64_t column = 1u + (now - v->line_tick) / GC_VI_SAMPLE_TICKS;
            const uint64_t limit = 2u * (uint64_t)v->hlw;
            *out = (uint32_t)(column < limit ? column : limit);
        }
        return 0;
    }
    *out = v->r[offset >> 1];
    if (row->kind == GC_VI_DI_HIGH) *out |= (uint32_t)((v->int_status >> ((offset - 0x30u) >> 2)) & 1u) << 15;
    return 0;
}

/* Write one 16-bit half (the low 16 bits of value). Returns nonzero for a hole (no effect).
 * RW stores value under the mask; READ_ONLY stores are ignored; a DI-high store keeps ENB and
 * VCT and, when bit 15 of the value is 0, clears that register's INT status. A store never sets
 * INT (project-defined). */
static inline int vi_write16(gc_vi *v, uint32_t offset, uint32_t value) {
    const gc_vi_row *row = vi_lookup(offset);
    if (!row) return 1;
    value &= UINT32_C(0xffff);
    if (row->kind == GC_VI_RW || row->kind == GC_VI_DI_HIGH) v->r[offset >> 1] = (uint16_t)(value & row->mask);
    if (row->kind == GC_VI_DI_HIGH && !(value & UINT32_C(0x8000)))
        v->int_status &= (uint8_t)~(1u << ((offset - 0x30u) >> 2));
    return 0;
}

#endif
