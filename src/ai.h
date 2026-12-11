#ifndef GC_AI_H
#define GC_AI_H
#include <stdint.h>
#include <string.h>
#include "vi.h"

#define GC_AI_BASE UINT32_C(0xCC006C00)
#define GC_DSP_BASE UINT32_C(0xCC005000)
#define GC_AI_PERIOD_FAST UINT64_C(10116)
#define GC_AI_PERIOD_SLOW UINT64_C(15174)
#define GC_AI_CAUSE UINT32_C(0x20)
#define GC_AID_CAUSE UINT32_C(0x40)

typedef struct gc_ai {
    uint32_t control, count, compare, volume;
    uint64_t anchor;
    uint8_t pending;
    uint32_t dma_start, dma_current, dma_length, dma_remaining;
    uint64_t dma_due, dma_period;
    uint16_t dsp_masks;
    uint8_t dma_enabled, dma_status;
    uint8_t pcm[32];
    uint64_t captures;
} gc_ai;

static inline uint64_t ai_counter_period(const gc_ai *a) {
    return (a->control & 2u) ? GC_AI_PERIOD_FAST : GC_AI_PERIOD_SLOW;
}
static inline uint64_t ai_dma_period(const gc_ai *a) {
    return (a->control & 64u) ? GC_AI_PERIOD_SLOW : GC_AI_PERIOD_FAST;
}
static inline void ai_settle(gc_ai *a, uint64_t tick) {
    if (!(a->control & 1u) || tick < a->anchor) return;
    uint64_t steps=(tick-a->anchor)/ai_counter_period(a);
    uint32_t distance=a->compare-a->count;
    a->count+=(uint32_t)steps;
    if (steps >= (distance ? distance : (UINT64_C(1)<<32))) a->pending=1;
    a->anchor+=steps*ai_counter_period(a);
}
static inline uint32_t ai_read32(gc_ai *a,uint32_t off,uint64_t tick,int *bad) {
    ai_settle(a,tick); *bad=0;
    switch(off) { case 0:return a->control|(a->pending?8u:0u); case 4:return a->volume; case 8:return a->count; case 12:return a->compare; default:*bad=1;return 0; }
}
static inline int ai_write32(gc_ai *a,uint32_t off,uint32_t value,uint64_t tick) {
    ai_settle(a,tick);
    switch(off) {
    case 0:
        if(value&8u) a->pending=0;
        if(value&32u) { a->count=0; a->anchor=tick; }
        else if ((value^a->control)&3u) a->anchor=tick;
        a->control=value&0x57u; return 0;
    case 4:a->volume=value&0xffffu; return 0;
    case 12:a->compare=value; return 0;
    default:return 1;
    }
}
static inline int ai_read16(gc_ai *a,uint32_t address,uint16_t *out) {
    if(address==GC_DSP_BASE+10u) { *out=(uint16_t)(4u|a->dsp_masks|(a->dma_status?8u:0u)); return 0; }
    if(address==GC_DSP_BASE+48u) { *out=(uint16_t)(a->dma_start>>16); return 0; }
    if(address==GC_DSP_BASE+50u) { *out=(uint16_t)a->dma_start; return 0; }
    if(address==GC_DSP_BASE+54u) { *out=(uint16_t)(a->dma_length|(a->dma_enabled?0x8000u:0u)); return 0; }
    return 1;
}
static inline int ai_write16(gc_ai *a,uint32_t address,uint16_t value,uint64_t tick) {
    if(address==GC_DSP_BASE+10u) { if((value&0xfe03u)||!(value&4u))return 1; if(value&8u)a->dma_status=0; a->dsp_masks=value&0x150u; return 0; }
    if(address==GC_DSP_BASE+48u) { a->dma_start=(a->dma_start&0xffffu)|((uint32_t)value<<16);return 0; }
    if(address==GC_DSP_BASE+50u) { a->dma_start=(a->dma_start&0xffff0000u)|value;return 0; }
    if(address==GC_DSP_BASE+54u) { a->dma_length=value&0x7fffu; a->dma_enabled=(value>>15)&1u; if(a->dma_enabled) { a->dma_current=a->dma_start; a->dma_remaining=a->dma_length; a->dma_period=ai_dma_period(a); a->dma_due=tick+8u*a->dma_period; } else a->dma_remaining=0; return 0; }
    return 1;
}
static inline void ai_dma_event(gc_ai *a,uint8_t *ram,uint32_t ram_base,uint32_t ram_size) {
    memset(a->pcm,0,sizeof(a->pcm));
    if(a->dma_enabled&&a->dma_remaining) {
        uint64_t off=(uint64_t)a->dma_current-ram_base;
        if(a->dma_current>=ram_base&&off<=ram_size&&sizeof(a->pcm)<=ram_size-off)memcpy(a->pcm,ram+(size_t)off,sizeof(a->pcm));
        a->dma_current+=32u;
        if(!--a->dma_remaining) { a->dma_status=1; a->dma_current=a->dma_start; a->dma_remaining=a->dma_length; }
    }
    ++a->captures; a->dma_due+=8u*a->dma_period;
}
#endif
