#ifndef GC_SI_H
#define GC_SI_H
#include "gamecubicle/gamecubicle.h"
#include <string.h>

/* Serial-interface (SI) register file of homebrew-si-1 (private; all static, no exported symbol).
 * The block sits at GC_SI_BASE and spans GC_SI_SPAN bytes of 32-bit registers reached by aligned
 * 32-bit accesses only (the region table has no 16-bit handlers, and the 16-bit slow paths stay VI
 * only). Names, masks and rules are project words; the facts follow tools/si_reference.py tables T1
 * and T2 (register map, bit fields, write rules), never copied text. Every rule is spec-derived,
 * hardware-unverified. This device delivers nothing itself: the interrupt-mask bits are stored and no line is
 * computed here. The interrupt profile derives a level from this state in src/machine.c at its delivery check. The layout, in 32-bit words from the block base:
 *   0x00..0x2C  four channels of OUTBUF, INBUFH, INBUFL (stride 0x0C)
 *   0x30 SIPOLL, 0x34 SICOMCSR, 0x38 SISR, 0x3C SIEXILK
 *   0x40..0x7C  holes (every access faults)
 *   0x80..0xFC  SIBUF, 128 bytes as 32 big-endian words
 * Every guest-visible field resets to 0; the host pad store is not part of a reset. */
#define GC_SI_BASE UINT32_C(0xCC006400)
#define GC_SI_SPAN 0x100u
#define GC_SI_PORTS 4u
#define GC_SI_SIBUF_OFFSET 0x80u
#define GC_SI_SIBUF_BYTES 128u

/* SISR per-channel field (six bits at shift 24 - 8 x channel): error bits are write-1-clear, the two
 * status bits ignore stores. Bits 31 and 30 of the word are not a channel field and ignore stores. */
#define GC_SISR_UNRUN 0x01u
#define GC_SISR_OVRUN 0x02u
#define GC_SISR_COLL 0x04u
#define GC_SISR_NOREP 0x08u
#define GC_SISR_WRST 0x10u
#define GC_SISR_RDST 0x20u
#define GC_SISR_W1C 0x0Fu
#define GC_SISR_FIELD 0x3Fu
/* SICOMCSR bit positions. TCINT is write-1-clear, COMERR and RDSTINT are status, TSTART is never stored. */
#define GC_COMCSR_TCINT 31u
#define GC_COMCSR_TCINTMSK 30u
#define GC_COMCSR_COMERR 29u
#define GC_COMCSR_RDSTINT 28u
#define GC_COMCSR_RDSTINTMSK 27u
#define GC_COMCSR_OUTLNGTH 16u
#define GC_COMCSR_INLNGTH 8u
#define GC_COMCSR_CHANNEL 1u
#define GC_COMCSR_TSTART 0u
#define GC_SI_OUTBUF_MASK UINT32_C(0x00FFFFFF)
#define GC_SI_SIPOLL_MASK UINT32_C(0x03FFFFFF)
#define GC_SI_SIEXILK_MASK UINT32_C(0x80000000)
/* INBUFH data bits; bits 31 and 30 read as ERRSTAT and ERRLATCH. */
#define GC_SI_INBUFH_DATA UINT32_C(0x3FFFFFFF)

/* The host pad store of one port: device 0 is no pad (a poll finds no responder), device 1 the standard
 * pad. buttons is the 16-bit wire word (byte 0 << 8 | byte 1, only the 0x1F7F host mask is kept) and
 * axes the six wire bytes in the order stick x, stick y, c-stick x, c-stick y, left trigger, right
 * trigger. It is private host input that survives a reset. */
#define GC_SI_HOST_BUTTON_MASK 0x1F7Fu
typedef struct gc_si_host {
    uint8_t device[GC_SI_PORTS];
    uint16_t buttons[GC_SI_PORTS];
    uint8_t axes[GC_SI_PORTS][6];
} gc_si_host;

/* Diagnostic event counters read by the private test seam; they never influence behavior. */
enum { GC_SI_EV_NOREP = 0, GC_SI_EV_UNRUN, GC_SI_EV_LOCKS, GC_SI_EV_RDST, GC_SI_EV_TSTART, GC_SI_EVENTS };

/* Guest-visible SI state. Explicit-width fields only; sisr[ch] holds the six-bit channel field. */
typedef struct gc_si {
    uint32_t outbuf[GC_SI_PORTS];
    uint32_t inbuf[GC_SI_PORTS][2];   /* [0] data bits of INBUFH (bits 29:0), [1] INBUFL */
    uint8_t errstat[GC_SI_PORTS], errlatch[GC_SI_PORTS], lock[GC_SI_PORTS];
    uint8_t motor[GC_SI_PORTS];       /* motor level per channel: 0 stop, 1 run, 2 stop-hard (guest state, hashed) */
    uint8_t sisr[GC_SI_PORTS];
    uint8_t tcint, tcintmsk, comerr, rdstintmsk;
    uint8_t outlngth, inlngth, channel; /* stored fields: 7, 7 and 2 bits */
    uint32_t sipoll, siexilk;
    uint8_t sibuf[GC_SI_SIBUF_BYTES];
    /* Poll schedule and rumble change record (hashed, so a refusal or lifecycle proof sees them). All zero means
     * nothing armed and no record, so the whole-struct reset needs no edit. poll_en, poll_step and poll_next are
     * the SIPOLL latch of the field in progress (written at each field start only); generation counts the motor
     * level changes of a port and change_tick is the model tick of the latest one. */
    uint8_t poll_en;
    uint32_t poll_step, poll_next;
    uint32_t generation[GC_SI_PORTS];
    uint64_t change_tick[GC_SI_PORTS];
    uint32_t events[GC_SI_EVENTS];    /* private diagnostic counters of the test seam: not guest visible, not hashed */
} gc_si;

/* Row kinds. A hole faults on every access. Every reset value is 0, so a row carries only its kind,
 * its store mask and the channel it belongs to. SIBUF is one ranged row after the table. */
enum { GC_SI_HOLE = 0, GC_SI_OUTBUF, GC_SI_INBUFH, GC_SI_INBUFL, GC_SI_SIPOLL, GC_SI_SICOMCSR,
       GC_SI_SISR, GC_SI_SIEXILK, GC_SI_SIBUF };
typedef struct gc_si_row { uint32_t mask; uint8_t kind, channel; } gc_si_row;

/* Index = byte offset / 4 for offsets 0x00..0x3C; every other word below GC_SI_SIBUF_OFFSET is a hole.
 * A mask keeps only the bits listed on a plain store; INBUF words ignore stores (mask 0). */
static const gc_si_row gc_si_table[16] = {
    [0x00 >> 2] = {GC_SI_OUTBUF_MASK, GC_SI_OUTBUF, 0}, /* OUTBUF0: command 23:16, output byte 0 15:8, output byte 1 7:0 */
    [0x04 >> 2] = {0, GC_SI_INBUFH, 0},                 /* INBUFH0: read only, stores ignored */
    [0x08 >> 2] = {0, GC_SI_INBUFL, 0},                 /* INBUFL0 */
    [0x0C >> 2] = {GC_SI_OUTBUF_MASK, GC_SI_OUTBUF, 1}, /* OUTBUF1 */
    [0x10 >> 2] = {0, GC_SI_INBUFH, 1},                 /* INBUFH1 */
    [0x14 >> 2] = {0, GC_SI_INBUFL, 1},                 /* INBUFL1 */
    [0x18 >> 2] = {GC_SI_OUTBUF_MASK, GC_SI_OUTBUF, 2}, /* OUTBUF2 */
    [0x1C >> 2] = {0, GC_SI_INBUFH, 2},                 /* INBUFH2 */
    [0x20 >> 2] = {0, GC_SI_INBUFL, 2},                 /* INBUFL2 */
    [0x24 >> 2] = {GC_SI_OUTBUF_MASK, GC_SI_OUTBUF, 3}, /* OUTBUF3 */
    [0x28 >> 2] = {0, GC_SI_INBUFH, 3},                 /* INBUFH3 */
    [0x2C >> 2] = {0, GC_SI_INBUFL, 3},                 /* INBUFL3 */
    [0x30 >> 2] = {GC_SI_SIPOLL_MASK, GC_SI_SIPOLL, 0}, /* SIPOLL: stored; the poll schedule latches it at each field start */
    [0x34 >> 2] = {UINT32_C(0x487F7F06), GC_SI_SICOMCSR, 0}, /* SICOMCSR: writable fields; TCINT w1c; see si_write32 */
    [0x38 >> 2] = {0, GC_SI_SISR, 0},                   /* SISR: per-channel fields, error bits w1c */
    [0x3C >> 2] = {GC_SI_SIEXILK_MASK, GC_SI_SIEXILK, 0}, /* SIEXILK: lock bit 31, stored, no behavior */
};
static const gc_si_row gc_si_sibuf_row = {UINT32_MAX, GC_SI_SIBUF, 0};

/* Whole guest state back to its reset value (all zero). The host store is never touched here. */
static inline void si_reset(gc_si *s) { *s = (gc_si){0}; }

/* The row for a block offset, or NULL for a misaligned offset, an offset past the block or a hole.
 * *word is the SIBUF word index for the SIBUF row. The offset is validated before any index is formed. */
static inline const gc_si_row *si_lookup(uint32_t offset, uint32_t *word) {
    if ((offset & 3u) || offset >= GC_SI_SPAN) return NULL;
    if (offset >= GC_SI_SIBUF_OFFSET) {
        *word = (offset - GC_SI_SIBUF_OFFSET) >> 2;
        return &gc_si_sibuf_row;
    }
    if (offset >= 0x40u) return NULL;
    const gc_si_row *row = &gc_si_table[offset >> 2];
    return row->kind == GC_SI_HOLE ? NULL : row;
}

/* SISR as the guest reads it: channel n's six-bit field at shift 24 - 8n. */
static inline uint32_t si_sisr_word(const gc_si *s) {
    uint32_t word = 0;
    for (unsigned ch = 0; ch < GC_SI_PORTS; ++ch) word |= (uint32_t)(s->sisr[ch] & GC_SISR_FIELD) << (24u - 8u * ch);
    return word;
}

/* SICOMCSR as the guest reads it: stored fields plus the status bits. RDSTINT is the OR of the four
 * RDST bits (project-defined; the line is derived by the caller, not stored here); TSTART always reads 0 (a transfer runs inside the
 * store). */
static inline uint32_t si_comcsr_word(const gc_si *s) {
    const uint32_t rdstint = (s->sisr[0] | s->sisr[1] | s->sisr[2] | s->sisr[3]) & GC_SISR_RDST ? 1u : 0u;
    return ((uint32_t)s->tcint << GC_COMCSR_TCINT) | ((uint32_t)s->tcintmsk << GC_COMCSR_TCINTMSK) |
           ((uint32_t)s->comerr << GC_COMCSR_COMERR) | (rdstint << GC_COMCSR_RDSTINT) |
           ((uint32_t)s->rdstintmsk << GC_COMCSR_RDSTINTMSK) | ((uint32_t)s->outlngth << GC_COMCSR_OUTLNGTH) |
           ((uint32_t)s->inlngth << GC_COMCSR_INLNGTH) | ((uint32_t)s->channel << GC_COMCSR_CHANNEL);
}

/* Transfer lengths: the stored fields are seven bits and an encoded 0 means 128 (SIBUF size). */
_Static_assert(0x7Fu + 1u == GC_SI_SIBUF_BYTES, "a zero length encodes the 128-byte SIBUF size");
static inline unsigned si_length(unsigned encoded) { return ((encoded - 1u) & 0x7Fu) + 1u; }

/* Outcome of one command or poll instant (the numbering is the oracle's outcome byte), and the response. */
enum { GC_SI_OK = 0, GC_SI_SKIPPED, GC_SI_NOREP, GC_SI_REFUSED };
typedef struct gc_si_reply { uint8_t bytes[10]; uint8_t len, motor_set, motor; } gc_si_reply;

/* Motor byte of a 0x40 command: 1 runs, 2 stops hard, every other value (the reserved 3 included) stops. */
static inline uint8_t si_motor_level(uint8_t byte) { return byte == 1u ? 1u : byte == 2u ? 2u : 0u; }

/* The one place the motor level of a port is written. A level change sets it, adds 1 to the generation and
 * records the model tick now; the same level changes nothing. Only a delivered response reaches this (a
 * refusal, a no-response, a skipped poll and a port whose EN bit is clear never do). */
static inline void si_motor_deliver(gc_si *s, unsigned ch, uint8_t level, uint64_t now) {
    if (s->motor[ch] == level) return;
    s->motor[ch] = level;
    ++s->generation[ch];
    s->change_tick[ch] = now;
}

/* The one place a host pad is stored, shared by the public setter and the private test seam. The caller has
 * validated port (< 4), device (0 or 1) and buttons (inside the host mask). Device 0 stores one canonical empty pad
 * (zero buttons and axes), so "no pad" is a single state; when the port's motor level is not stop it is delivered
 * as stop at the tick now (generation + 1, change tick now), and a NONE set at stop changes no rumble state. */
static inline void si_host_set(gc_si *s, gc_si_host *h, unsigned port, unsigned device, uint32_t buttons,
                               const uint8_t axes[6], uint64_t now) {
    if (device == 0) {
        h->device[port] = 0;
        h->buttons[port] = 0;
        memset(h->axes[port], 0, 6);
        if (s->motor[port] != 0) si_motor_deliver(s, port, 0, now);
        return;
    }
    h->device[port] = 1;
    h->buttons[port] = (uint16_t)buttons;
    memcpy(h->axes[port], axes, 6);
}

/* The command core, shared by the manual transfer and the poll. Pure over its inputs: the host store of the
 * channel, the three command bytes (command, mode, motor), the output length and the path. A port with no
 * pad never responds (no-response). Every command byte and every mode byte has a defined outcome:
 *   0x00 and its alias 0xFF: identity bytes (manual path only);
 *   0x40 with mode 3: the eight-byte standard-pad response and the motor level;
 *   0x41: the ten neutral-origin bytes (manual path only);
 *   everything else, including 0x42 and 0x40 with any mode but 3, and any output length shorter than the
 *   command: refused. The poll path takes only 0x40 with mode 3.
 * Tables T3 to T8 of the oracle fix the byte values. */
static inline int si_command(const gc_si_host *host, unsigned ch, const uint8_t tx[3], unsigned out_len,
                             int poll_path, gc_si_reply *reply) {
    reply->len = reply->motor_set = reply->motor = 0;
    if (host->device[ch] != 1u) return GC_SI_NOREP;
    switch (tx[0]) {
    case 0x00:
    case 0xFF:
        if (poll_path || out_len < 1u) return GC_SI_REFUSED;
        reply->bytes[0] = 0x09; reply->bytes[1] = 0x00; reply->bytes[2] = 0x00;
        reply->len = 3;
        return GC_SI_OK;
    case 0x41: {
        static const uint8_t origin[10] = {0x00, 0x80, 0x80, 0x80, 0x80, 0x80, 0x00, 0x00, 0x00, 0x00};
        if (poll_path || out_len < 1u) return GC_SI_REFUSED;
        memcpy(reply->bytes, origin, sizeof(origin));
        reply->len = 10;
        return GC_SI_OK;
    }
    case 0x40: {
        if (out_len < 3u || tx[1] != 3u) return GC_SI_REFUSED;
        const uint32_t buttons = host->buttons[ch] & GC_SI_HOST_BUTTON_MASK;
        reply->bytes[0] = (uint8_t)((buttons >> 8) & 0x1Fu);          /* the N bit is forced 0 */
        reply->bytes[1] = (uint8_t)((buttons & 0x7Fu) | 0x80u);       /* bit 7 is forced 1 */
        memcpy(reply->bytes + 2, host->axes[ch], 6);
        reply->len = 8;
        reply->motor_set = 1;
        reply->motor = si_motor_level(tx[2]);
        return GC_SI_OK;
    }
    default: return GC_SI_REFUSED;
    }
}

/* One manual transfer, run inside the SICOMCSR store that set TSTART: the channel, lengths and command
 * come from the stored fields and SIBUF byte 0..2, the response goes to SIBUF (bytes past the response
 * up to the input length are zero, bytes beyond the input length are untouched) and never to INBUF.
 * COMERR is cleared at the start; TCINT is set at the end in every outcome. now is the model tick the
 * storing instruction observes; a motor change of the transfer is recorded at it. */
static inline void si_transfer(gc_si *s, const gc_si_host *host, uint64_t now) {
    const unsigned ch = s->channel & 3u, out_len = si_length(s->outlngth), in_len = si_length(s->inlngth);
    const uint8_t tx[3] = {s->sibuf[0], s->sibuf[1], s->sibuf[2]};
    gc_si_reply reply;
    ++s->events[GC_SI_EV_TSTART];
    s->comerr = 0;
    const int outcome = si_command(host, ch, tx, out_len, 0, &reply);
    if (outcome == GC_SI_NOREP) {
        s->sisr[ch] |= GC_SISR_NOREP;
        s->errstat[ch] = 1;
        s->errlatch[ch] = 1;
        s->comerr = 1;
        ++s->events[GC_SI_EV_NOREP];
    } else if (outcome == GC_SI_REFUSED) {
        s->sisr[ch] |= GC_SISR_UNRUN; /* the refusal marker: nothing else changes */
        s->comerr = 1;
        ++s->events[GC_SI_EV_UNRUN];
    } else {
        for (unsigned i = 0; i < in_len; ++i) s->sibuf[i] = i < reply.len ? reply.bytes[i] : 0;
        s->errstat[ch] = 0;
        if (reply.motor_set) si_motor_deliver(s, ch, reply.motor, now);
    }
    s->tcint = 1;
}

/* Read one 32-bit register at a block offset. Returns nonzero for a hole, a misaligned offset or an
 * offset past the block (nothing written to *out, no state touched). The offset row is validated first.
 * The state pointer is not const because the INBUF read side effects act here: an INBUFH read sets the
 * channel lock and clears RDST, an INBUFL read clears both. They run after the offset validated. */
static inline int si_read32(gc_si *s, const gc_si_host *host, uint32_t offset, uint32_t *out) {
    uint32_t word = 0;
    const gc_si_row *row = si_lookup(offset, &word);
    (void)host;
    if (!row) return 1;
    switch (row->kind) {
    case GC_SI_OUTBUF: *out = s->outbuf[row->channel]; break;
    case GC_SI_INBUFH:
        *out = ((uint32_t)s->errstat[row->channel] << 31) | ((uint32_t)s->errlatch[row->channel] << 30) |
               (s->inbuf[row->channel][0] & GC_SI_INBUFH_DATA);
        s->lock[row->channel] = 1; /* the high word locks the pair against a poll until the low word is read */
        s->sisr[row->channel] &= (uint8_t)~GC_SISR_RDST;
        break;
    case GC_SI_INBUFL:
        *out = s->inbuf[row->channel][1];
        s->lock[row->channel] = 0;
        s->sisr[row->channel] &= (uint8_t)~GC_SISR_RDST;
        break;
    case GC_SI_SIPOLL: *out = s->sipoll; break;
    case GC_SI_SICOMCSR: *out = si_comcsr_word(s); break;
    case GC_SI_SISR: *out = si_sisr_word(s); break;
    case GC_SI_SIEXILK: *out = s->siexilk; break;
    default: { /* SIBUF: four bytes, byte 0 is the top byte of the word */
        const uint8_t *p = s->sibuf + 4u * word;
        *out = ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | (uint32_t)p[3];
        break;
    }
    }
    return 0;
}

/* Write one 32-bit register at a block offset. Returns nonzero for a hole, a misaligned offset or an
 * offset past the block with no effect. The offset row is validated before anything is stored.
 * SICOMCSR store order (frozen): 1. TCINT write-1-clear against the old value, 2. the writable fields
 * (TCINTMSK, RDSTINTMSK, OUTLNGTH, INLNGTH, CHANNEL), 3. a transfer when TSTART is set (TSTART itself is
 * never stored). now is the model tick the storing instruction observes (its own start tick). */
static inline int si_write32(gc_si *s, const gc_si_host *host, uint32_t offset, uint32_t value, uint64_t now) {
    uint32_t word = 0;
    const gc_si_row *row = si_lookup(offset, &word);
    if (!row) return 1;
    switch (row->kind) {
    case GC_SI_OUTBUF: s->outbuf[row->channel] = value & row->mask; break;
    case GC_SI_SIPOLL: s->sipoll = value & row->mask; break;
    case GC_SI_SIEXILK: s->siexilk = value & row->mask; break;
    case GC_SI_SISR:
        for (unsigned ch = 0; ch < GC_SI_PORTS; ++ch) {
            const uint32_t field = (value >> (24u - 8u * ch)) & GC_SISR_FIELD;
            s->sisr[ch] = (uint8_t)(s->sisr[ch] & ~(field & GC_SISR_W1C));
            if (field & GC_SISR_NOREP) s->errlatch[ch] = 0; /* clearing NOREP clears ERRLATCH */
        }
        break;
    case GC_SI_SICOMCSR:
        if ((value >> GC_COMCSR_TCINT) & 1u) s->tcint = 0;
        s->tcintmsk = (uint8_t)((value >> GC_COMCSR_TCINTMSK) & 1u);
        s->rdstintmsk = (uint8_t)((value >> GC_COMCSR_RDSTINTMSK) & 1u);
        s->outlngth = (uint8_t)((value >> GC_COMCSR_OUTLNGTH) & 0x7Fu);
        s->inlngth = (uint8_t)((value >> GC_COMCSR_INLNGTH) & 0x7Fu);
        s->channel = (uint8_t)((value >> GC_COMCSR_CHANNEL) & 3u);
        if ((value >> GC_COMCSR_TSTART) & 1u) si_transfer(s, host, now);
        break;
    case GC_SI_SIBUF: {
        uint8_t *p = s->sibuf + 4u * word;
        p[0] = (uint8_t)(value >> 24); p[1] = (uint8_t)(value >> 16); p[2] = (uint8_t)(value >> 8); p[3] = (uint8_t)value;
        break;
    }
    default: break; /* INBUFH and INBUFL: the store is accepted and ignored */
    }
    return 0;
}

/* Poll delivery of one port, the host side of the standard-pad poll (si_boundary calls this at each poll instant). The result is written at the call, never lazily at read time. A poll during the INBUF lock
 * is skipped (nothing written, no queue). The command word comes from OUTBUF of the channel and goes through
 * the same command core as a manual transfer: a port without a pad sets NOREP, ERRSTAT and ERRLATCH, any
 * word that is not command 0x40 with mode 3 sets UNRUN and nothing else, otherwise the response bytes 0..7
 * fill INBUFH and INBUFL, RDST sets and ERRSTAT clears. The poll never touches SIBUF. now is the model tick of the
 * poll instant; a motor change is recorded at it. Returns the outcome. */
static inline int si_poll_port(gc_si *s, const gc_si_host *host, unsigned port, uint64_t now) {
    if (port >= GC_SI_PORTS) return GC_SI_REFUSED;
    if (s->lock[port]) { ++s->events[GC_SI_EV_LOCKS]; return GC_SI_SKIPPED; }
    const uint32_t word = s->outbuf[port];
    const uint8_t tx[3] = {(uint8_t)(word >> 16), (uint8_t)(word >> 8), (uint8_t)word};
    gc_si_reply reply;
    const int outcome = si_command(host, port, tx, 3u, 1, &reply);
    if (outcome == GC_SI_NOREP) {
        s->sisr[port] |= GC_SISR_NOREP;
        s->errstat[port] = 1;
        s->errlatch[port] = 1;
        ++s->events[GC_SI_EV_NOREP];
    } else if (outcome == GC_SI_REFUSED) {
        s->sisr[port] |= GC_SISR_UNRUN;
        ++s->events[GC_SI_EV_UNRUN];
    } else {
        const uint8_t *r = reply.bytes;
        s->inbuf[port][0] = ((uint32_t)(r[0] & 0x3Fu) << 24) | ((uint32_t)r[1] << 16) | ((uint32_t)r[2] << 8) | r[3];
        s->inbuf[port][1] = ((uint32_t)r[4] << 24) | ((uint32_t)r[5] << 16) | ((uint32_t)r[6] << 8) | r[7];
        s->sisr[port] |= GC_SISR_RDST;
        s->errstat[port] = 0;
        if (reply.motor_set) si_motor_deliver(s, port, reply.motor, now);
        ++s->events[GC_SI_EV_RDST];
    }
    return outcome;
}

/* Poll schedule (project-defined, spec-derived, hardware-unverified): polls ride the VI beam. SIPOLL is read once at each
 * field start (the field-end path of the VI boundary), so a store inside a field changes the schedule only from the
 * next field. The first poll of a field is at half-line 15 and the interval is two half-lines per unit of X (bits
 * 25:16), with X below 7 treated as 7 (the step is never zero). EN is bits 7:4, port p being bit 3 - p. poll_next
 * is at most 2046 + 2047, so it never wraps. */
#define GC_SI_POLL_FIRST 15u
#define GC_SI_POLL_X_MIN 7u
static inline void si_poll_latch(gc_si *s) {
    const uint32_t x = (s->sipoll >> 16) & 0x3FFu;
    s->poll_en = (uint8_t)((s->sipoll >> 4) & 0xFu);
    s->poll_step = 2u * (x > GC_SI_POLL_X_MIN ? x : GC_SI_POLL_X_MIN);
    s->poll_next = GC_SI_POLL_FIRST;
}

/* Process one VI half-line boundary for the poll schedule. half_line is the half-line count within the field after
 * the boundary, field_ended is the VI boundary's return, at is the boundary's own tick. A field end only latches. A
 * plain half-line polls every enabled port in port order exactly when it equals poll_next, then moves poll_next by
 * poll_step. A zero poll_en (the zeroed latch of a fresh or reset machine, or EN = 0) never fires. A poll skipped by the
 * INBUF lock still moves poll_next; the next instant retries. */
static inline void si_boundary(gc_si *s, const gc_si_host *host, uint32_t half_line, int field_ended, uint64_t at) {
    if (field_ended) { si_poll_latch(s); return; }
    if (!s->poll_en || half_line != s->poll_next) return;
    for (unsigned port = 0; port < GC_SI_PORTS; ++port)
        if ((s->poll_en >> (3u - port)) & 1u) si_poll_port(s, host, port, at);
    s->poll_next += s->poll_step;
}

/* FNV-1a-64 over every guest and host field, field by field in a fixed order and at explicit width
 * (never over struct bytes, so padding cannot leak in). Test seam support. */
static inline uint64_t si_hash_value(uint64_t h, uint64_t value, unsigned bytes) {
    for (unsigned i = 0; i < bytes; ++i) h = (h ^ ((value >> (8u * i)) & 0xFFu)) * UINT64_C(0x100000001B3);
    return h;
}
static inline uint64_t si_hash(const gc_si *s, const gc_si_host *host) {
    uint64_t h = UINT64_C(0xCBF29CE484222325);
    for (unsigned ch = 0; ch < GC_SI_PORTS; ++ch) {
        h = si_hash_value(h, s->outbuf[ch], 4);
        h = si_hash_value(h, s->inbuf[ch][0], 4);
        h = si_hash_value(h, s->inbuf[ch][1], 4);
        h = si_hash_value(h, s->errstat[ch], 1);
        h = si_hash_value(h, s->errlatch[ch], 1);
        h = si_hash_value(h, s->lock[ch], 1);
        h = si_hash_value(h, s->motor[ch], 1);
        h = si_hash_value(h, s->sisr[ch], 1);
    }
    h = si_hash_value(h, s->tcint, 1);
    h = si_hash_value(h, s->tcintmsk, 1);
    h = si_hash_value(h, s->comerr, 1);
    h = si_hash_value(h, s->rdstintmsk, 1);
    h = si_hash_value(h, s->outlngth, 1);
    h = si_hash_value(h, s->inlngth, 1);
    h = si_hash_value(h, s->channel, 1);
    h = si_hash_value(h, s->sipoll, 4);
    h = si_hash_value(h, s->siexilk, 4);
    for (unsigned i = 0; i < GC_SI_SIBUF_BYTES; ++i) h = si_hash_value(h, s->sibuf[i], 1);
    for (unsigned ch = 0; ch < GC_SI_PORTS; ++ch) {
        h = si_hash_value(h, host->device[ch], 1);
        h = si_hash_value(h, host->buttons[ch], 2);
        for (unsigned i = 0; i < 6u; ++i) h = si_hash_value(h, host->axes[ch][i], 1);
    }
    /* The poll latch and the rumble record come last, in this order: generation, change tick, EN, step, next. */
    for (unsigned ch = 0; ch < GC_SI_PORTS; ++ch) h = si_hash_value(h, s->generation[ch], 4);
    for (unsigned ch = 0; ch < GC_SI_PORTS; ++ch) h = si_hash_value(h, s->change_tick[ch], 8);
    h = si_hash_value(h, s->poll_en, 1);
    h = si_hash_value(h, s->poll_step, 4);
    h = si_hash_value(h, s->poll_next, 4);
    return h;
}

#endif
