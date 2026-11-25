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
 * words. Offsets, widths and field positions were cross-checked against two public sources, A:
 * the community register document (chapter 5, section 5.3, hitmen.c02.at, yagcd) and B: the
 * homebrew library video code that ran on hardware (devkitPro/libogc, libogc/video.c); only
 * facts are kept, no source text. In the row comments "A+B" means both sources confirm the row,
 * "A only" or "B only" means one does. Every reset value is project-defined and makes no claim
 * about any firmware or console state. The beam fields (half_line, frame_half_line, next_tick
 * and the rest) hold the polled beam: vi_boundary advances them once per half-line. */
#define GC_VI_BASE UINT32_C(0xCC002000)
#define GC_VI_SPAN 0x80u
/* One sample period is 486 MHz / 13.5 MHz = 36 ticks; a nominal half-line is 429 of them and a
 * field is 525 half-lines. A guest-programmed half-line width is used only inside [HLW_MIN, HLW_MAX]
 * (HLW_MAX is the largest value the 9-bit field holds, HLW_MIN the smallest width whose half-line is
 * longer than one advance call can run), a guest-programmed field length only inside [1, FIELD_MAX]
 * (the largest that keeps the line counter inside its 11 bits); anything else latches the nominal value
 * (project-defined fallbacks). */
#define GC_VI_SAMPLE_TICKS 36u
#define GC_VI_HLW_NOMINAL 429u
#define GC_VI_HLW_MIN 342u
#define GC_VI_HLW_MAX 511u
#define GC_VI_FIELD_NOMINAL 525u
#define GC_VI_FIELD_MAX 2047u
/* At most one half-line boundary can fall inside one advance call: a call runs at most K x
 * GC_MAX_BUDGET ticks and the shortest permitted half-line is longer. */
_Static_assert((uint64_t)GC_TICKS_PER_RETIRED * GC_MAX_BUDGET < (uint64_t)GC_VI_SAMPLE_TICKS * GC_VI_HLW_MIN,
               "at most one VI half-line boundary can fall inside one advance call");
/* The NTSC field rate anchor as an integer identity: 486 MHz x 1001 / 60000 ticks per field. */
_Static_assert((uint64_t)GC_TICKS_PER_SECOND * 1001u ==
               (uint64_t)GC_VI_SAMPLE_TICKS * GC_VI_HLW_NOMINAL * GC_VI_FIELD_NOMINAL * 60000u,
               "the nominal field is 486 MHz x 1001 / 60000 ticks (59.94 Hz)");

/* Row kinds. A hole faults on every access; READ_ONLY registers are computed on read and
 * ignore stores; DI_HIGH registers carry the display-interrupt status in bit 15. */
enum { GC_VI_HOLE = 0, GC_VI_RW, GC_VI_READ_ONLY, GC_VI_DI_HIGH };
typedef struct gc_vi_row { uint16_t mask; uint16_t reset; uint8_t kind; } gc_vi_row;

/* Index = byte offset / 2; every row not listed is a hole (kind 0), including every other offset
 * of the 256-byte block (filter taps, latches, clock select, status, borders). Each comment gives
 * the offset, the meaning in project words and the source tier (A+B, A only or B only; see above). A mask
 * keeps only the bits listed; a reset is the value at gc_reset (project-defined, no firmware claim).
 * The two burst-blanking pairs are storage only, as are the four framebuffer-base pairs. */
static const gc_vi_row gc_vi_table[64] = {
    [0x00 >> 1] = {0x3FFF, 0x0F06, GC_VI_RW},        /* 0x00 VTR: equalization half-lines 3:0, active lines per field 13:4; A+B */
    [0x02 >> 1] = {0x03FF, 0x0000, GC_VI_RW},        /* 0x02 DCR: enable 0, reset 1, non-interlace 2, 3D 3, latch0 5:4, latch1 7:6, format 9:8; A+B (latch bits A only) */
    [0x04 >> 1] = {0x7F7F, 0x4769, GC_VI_RW},        /* 0x04 HTR0 high: burst start 14:8, burst end 6:0; A+B */
    [0x06 >> 1] = {0x01FF, 0x01AD, GC_VI_RW},        /* 0x06 HTR0 low: half-line width in sample periods 8:0; A+B */
    [0x08 >> 1] = {0x07FF, 0x02EA, GC_VI_RW},        /* 0x08 HTR1 high: blank start 10:1, top bit of blank end 0; A+B */
    [0x0A >> 1] = {0xFFFF, 0x5140, GC_VI_RW},        /* 0x0A HTR1 low: rest of blank end 15:7, sync width 6:0; A+B */
    [0x0C >> 1] = {0x03FF, 0x0003, GC_VI_RW},        /* 0x0C VTO high: odd-field post-blanking half-lines 9:0; A+B */
    [0x0E >> 1] = {0x03FF, 0x0018, GC_VI_RW},        /* 0x0E VTO low: odd-field pre-blanking half-lines 9:0; A+B */
    [0x10 >> 1] = {0x03FF, 0x0002, GC_VI_RW},        /* 0x10 VTE high: even-field post-blanking half-lines 9:0; A+B */
    [0x12 >> 1] = {0x03FF, 0x0019, GC_VI_RW},        /* 0x12 VTE low: even-field pre-blanking half-lines 9:0; A+B */
    [0x14 >> 1] = {0xFFFF, 0x410C, GC_VI_RW},        /* 0x14 burst blanking, fields 1 and 3 (odd): field 3 pair; storage only; A+B */
    [0x16 >> 1] = {0xFFFF, 0x410C, GC_VI_RW},        /* 0x16 burst blanking, fields 1 and 3 (odd): field 1 pair; storage only; A+B */
    [0x18 >> 1] = {0xFFFF, 0x40ED, GC_VI_RW},        /* 0x18 burst blanking, fields 2 and 4 (even): field 4 pair; storage only; A+B */
    [0x1A >> 1] = {0xFFFF, 0x40ED, GC_VI_RW},        /* 0x1A burst blanking, fields 2 and 4 (even): field 2 pair; storage only; A+B */
    [0x1C >> 1] = {0x1FFF, 0x0000, GC_VI_RW},        /* 0x1C top-field base, left, high: page-offset 12, x-offset 11:8, address 23:16; storage only; A+B */
    [0x1E >> 1] = {0xFFFF, 0x0000, GC_VI_RW},        /* 0x1E top-field base, left, low: address 15:0; storage only; A+B */
    [0x20 >> 1] = {0x1FFF, 0x0000, GC_VI_RW},        /* 0x20 top-field base, right, high: superset storage, wider than A; storage only; A+B */
    [0x22 >> 1] = {0xFFFF, 0x0000, GC_VI_RW},        /* 0x22 top-field base, right, low; storage only; A+B */
    [0x24 >> 1] = {0x1FFF, 0x0000, GC_VI_RW},        /* 0x24 bottom-field base, left, high; storage only; A+B */
    [0x26 >> 1] = {0xFFFF, 0x0000, GC_VI_RW},        /* 0x26 bottom-field base, left, low; storage only; A+B */
    [0x28 >> 1] = {0x1FFF, 0x0000, GC_VI_RW},        /* 0x28 bottom-field base, right, high: superset storage, wider than A; storage only; A+B */
    [0x2A >> 1] = {0xFFFF, 0x0000, GC_VI_RW},        /* 0x2A bottom-field base, right, low; storage only; A+B */
    [0x2C >> 1] = {0x07FF, 0x0001, GC_VI_READ_ONLY}, /* 0x2C DPV: current line, 11 bits, computed; stores ignored; A+B */
    [0x2E >> 1] = {0x07FF, 0x0001, GC_VI_READ_ONLY}, /* 0x2E DPH: column in the line, 11 bits, computed; stores ignored; A+B */
    [0x30 >> 1] = {0x13FF, 0x1107, GC_VI_DI_HIGH},   /* 0x30 DI0 high: status 15 (read only), enable 12, line target 9:0; A+B */
    [0x32 >> 1] = {0x03FF, 0x01AE, GC_VI_RW},        /* 0x32 DI0 low: column target 9:0; A+B */
    [0x34 >> 1] = {0x13FF, 0x1001, GC_VI_DI_HIGH},   /* 0x34 DI1 high; A+B */
    [0x36 >> 1] = {0x03FF, 0x0001, GC_VI_RW},        /* 0x36 DI1 low; A+B */
    [0x38 >> 1] = {0x13FF, 0x0000, GC_VI_DI_HIGH},   /* 0x38 DI2 high: B touches only the status bit; A only */
    [0x3A >> 1] = {0x03FF, 0x0000, GC_VI_RW},        /* 0x3A DI2 low: B never touches it; A only */
    [0x3C >> 1] = {0x13FF, 0x0000, GC_VI_DI_HIGH},   /* 0x3C DI3 high: B touches only the status bit; A only */
    [0x3E >> 1] = {0x03FF, 0x0000, GC_VI_RW},        /* 0x3E DI3 low: B never touches it; A only */
    [0x48 >> 1] = {0x7FFF, 0x2828, GC_VI_RW},        /* 0x48 PICTURE_STRIDE: words per line 14:8, stride 7:0; B layout, A differs; B only */
    [0x4A >> 1] = {0x11FF, 0x0100, GC_VI_RW},        /* 0x4A HORIZONTAL_SCALE: enable 12, step 8:0; A+B */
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

/* Latch the timing registers into the beam: the half-line width from the low half of HTR0 and the
 * field length from VTR and the VTO (first field) or VTE (second field) halves of the current parity.
 * Called at reset and at every field start only, so a store to a timing register (VTR, VTO, VTE, HTR0,
 * HTR1) reads back at once but takes effect for timing at the next field start (project-defined
 * deviation, hardware-unverified). HTR0 high and HTR1 have no consumer yet. Out-of-range values latch
 * the nominal ones, so no guest programming gives a zero or unbounded interval or divides anything. */
static inline void vi_latch(gc_vi *v) {
    const uint32_t hlw = v->r[0x06 >> 1] & 0x1ffu;
    v->hlw = (hlw >= GC_VI_HLW_MIN && hlw <= GC_VI_HLW_MAX) ? hlw : GC_VI_HLW_NOMINAL;
    v->ticks_per_half_line = GC_VI_SAMPLE_TICKS * v->hlw;
    const uint32_t vtr = v->r[0x00 >> 1];
    const uint32_t equalization = vtr & 15u, active = (vtr >> 4) & 1023u;
    const uint32_t pre = v->r[(v->parity ? 0x12 : 0x0e) >> 1], post = v->r[(v->parity ? 0x10 : 0x0c) >> 1];
    const uint32_t sum = 3u * equalization + pre + 2u * active + post; /* masked halves: at most 4137 */
    v->field_len = (sum >= 1u && sum <= GC_VI_FIELD_MAX) ? sum : GC_VI_FIELD_NOMINAL;
}

/* Register file and beam at their tick-0 state: first field, half-line 0, the reset registers latched. */
static inline void vi_reset(gc_vi *v) {
    *v = (gc_vi){{0}, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
    for (size_t i = 0; i < sizeof(v->r) / sizeof(v->r[0]); ++i) v->r[i] = gc_vi_table[i].reset;
    vi_latch(v);
    v->next_tick = v->ticks_per_half_line;
}

/* Process the half-line boundary at v->next_tick, exactly once per call; the caller guarantees that
 * the model clock has reached it and that no second boundary can be due (at most one per advance call,
 * see the static assertion above). The boundary uses its own tick, never the up-to-two-ticks-later
 * clock. A field boundary flips the parity, restarts the half-line count, restarts the frame count on
 * the first field and latches the timing registers (a later plan latches the picture base here). The
 * four display-interrupt compares are evaluated on entering a half-line against the live VCT and HCT
 * and the latched width (project-defined: the display-interrupt registers are not timing registers),
 * set the status whatever ENB says, and are not evaluated at tick 0. The next boundary is strictly
 * later than the clock: the interval is at least GC_VI_SAMPLE_TICKS x GC_VI_HLW_MIN. */
static inline void vi_boundary(gc_vi *v) {
    const uint64_t at = v->next_tick;
    ++v->half_line;
    ++v->frame_half_line;
    if (v->half_line == v->field_len) {
        v->parity ^= 1u;
        v->half_line = 0;
        ++v->fields;
        if (!v->parity) v->frame_half_line = 0;
        vi_latch(v);
    }
    if (!(v->frame_half_line & 1u)) v->line_tick = at;
    for (unsigned k = 0; k < 4; ++k) {
        const uint32_t vct = v->r[(0x30u + 4u * k) >> 1] & 0x3ffu, hct = v->r[(0x32u + 4u * k) >> 1] & 0x3ffu;
        if (vct >= 1u && v->frame_half_line == 2u * (vct - 1u) + (hct > v->hlw ? 1u : 0u))
            v->int_status |= (uint8_t)(1u << k);
    }
    v->next_tick = at + v->ticks_per_half_line;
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
