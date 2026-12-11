#ifndef GC_AI_H
#define GC_AI_H
#include <stdint.h>
#include <string.h>
#include "gamecubicle/gamecubicle.h"
#include "vi.h"

#define GC_AI_BASE UINT32_C(0xCC006C00)
#define GC_DSP_BASE UINT32_C(0xCC005000)
#define GC_AI_PERIOD_FAST UINT64_C(10116)
#define GC_AI_PERIOD_SLOW UINT64_C(15174)
#define GC_AI_DMA_FRAMES 8u
#define GC_AI_CAUSE UINT32_C(0x20)
#define GC_AID_CAUSE UINT32_C(0x40)

_Static_assert((uint64_t)GC_MAX_BUDGET * GC_TICKS_PER_RETIRED < GC_AI_DMA_FRAMES * GC_AI_PERIOD_FAST,
               "at most one AI DMA block deadline can fall inside one advance call");

typedef struct gc_ai {
    uint32_t control, count, compare, volume;
    uint64_t anchor;
    uint8_t pending;
    uint32_t dma_start, dma_length, dma_remaining;
    uint64_t dma_current;
    uint64_t dma_due, dma_period;
    uint32_t dma_scheduled_period;
    uint16_t dsp_masks;
    uint8_t dma_enabled, dma_status, dma_due_valid;
    uint8_t pcm[4u * GC_AI_DMA_FRAMES];
    uint64_t captures, dma_refusals;
#ifdef GC_TEST_ALLOCATIONS
    uint64_t compare_events;
    uint64_t settle_calls;
#endif
} gc_ai;

static inline uint64_t ai_counter_period(const gc_ai *a) {
    return (a->control & 2u) ? GC_AI_PERIOD_FAST : GC_AI_PERIOD_SLOW;
}
static inline uint64_t ai_dma_period(const gc_ai *a) {
    return (a->control & 64u) ? GC_AI_PERIOD_SLOW : GC_AI_PERIOD_FAST;
}
static inline void ai_schedule_dma(gc_ai *a, uint64_t tick) {
    const uint64_t delay = GC_AI_DMA_FRAMES * a->dma_period;
    a->dma_scheduled_period = (uint32_t)a->dma_period;
    a->dma_due_valid = tick <= UINT64_MAX - delay;
    a->dma_due = a->dma_due_valid ? tick + delay : UINT64_MAX;
}
/* First counter edge at or after `tick` that can reach the programmed target.  A target
 * equal to the current count means the next full 32-bit revolution. */
static inline uint64_t ai_next_compare_deadline(const gc_ai *a, uint64_t tick) {
    if (!(a->control & 1u) || a->pending) return UINT64_MAX;
    uint64_t period=ai_counter_period(a);
    uint64_t anchor=a->anchor;
    if (tick>anchor) anchor+=((tick-anchor)/period)*period;
    uint32_t count=a->count;
    if (tick> a->anchor) count+=(uint32_t)((tick-a->anchor)/period);
    uint64_t steps=(uint32_t)(a->compare-count);
    if (!steps) steps=UINT64_C(1)<<32;
    if (steps>(UINT64_MAX-anchor)/period) return UINT64_MAX;
    return anchor+steps*period;
}
static inline void ai_settle(gc_ai *a, uint64_t tick) {
#ifdef GC_TEST_ALLOCATIONS
    ++a->settle_calls;
#endif
    if (!(a->control & 1u) || tick < a->anchor) return;
    uint64_t steps=(tick-a->anchor)/ai_counter_period(a);
    uint32_t distance=a->compare-a->count;
    a->count+=(uint32_t)steps;
    if (!a->pending && steps >= (distance ? distance : (UINT64_C(1)<<32))) {
        a->pending=1;
#ifdef GC_TEST_ALLOCATIONS
        ++a->compare_events;
#endif
    }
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
        a->control=value&0x57u;
        a->dma_period=ai_dma_period(a);
        return 0;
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
    if(address==GC_DSP_BASE+58u) { *out=(uint16_t)(a->dma_remaining?a->dma_remaining-1u:0u); return 0; }
    return 1;
}
static inline int ai_write16(gc_ai *a,uint32_t address,uint16_t value,uint64_t tick) {
    if(address==GC_DSP_BASE+10u) { if((value&0xfe03u)||!(value&4u))return 1; if(value&8u)a->dma_status=0; a->dsp_masks=value&0x150u; return 0; }
    if(address==GC_DSP_BASE+48u) { a->dma_start=(a->dma_start&0xffffu)|((uint32_t)(value&0x03ffu)<<16);return 0; }
    if(address==GC_DSP_BASE+50u) { a->dma_start=(a->dma_start&0xffff0000u)|(value&0xffe0u);return 0; }
    if(address==GC_DSP_BASE+54u) {
        const uint8_t was_enabled=a->dma_enabled;
        a->dma_length=value&0x7fffu;
        a->dma_enabled=(value>>15)&1u;
        if(!a->dma_enabled) {
            a->dma_remaining=0; memset(a->pcm,0,sizeof(a->pcm));
        } else if(!was_enabled) {
            a->dma_current=a->dma_start; a->dma_remaining=a->dma_length;
            a->dma_period=ai_dma_period(a);
            ai_schedule_dma(a,tick);
            if(!a->dma_length)memset(a->pcm,0,sizeof(a->pcm));
        }
        return 0;
    }
    return 1;
}
static inline uint32_t ai_dma_event(gc_ai *a,const uint8_t *ram,uint32_t ram_size) {
    uint32_t kind = a->dma_enabled ? GC_AUDIO_SOURCE_ZERO_LENGTH : GC_AUDIO_SOURCE_DISABLED;
    memset(a->pcm,0,sizeof(a->pcm));
    if(a->dma_enabled&&a->dma_remaining) {
        const uint64_t off=a->dma_current;
        if(off<=ram_size&&sizeof(a->pcm)<=ram_size-off) {
            memcpy(a->pcm,ram+(size_t)off,sizeof(a->pcm));
            kind=GC_AUDIO_SOURCE_PCM;
        } else {
            ++a->dma_refusals;
            kind=GC_AUDIO_SOURCE_INVALID;
        }
        a->dma_current+=sizeof(a->pcm);
        if(!--a->dma_remaining) { a->dma_status=1; a->dma_current=a->dma_start; a->dma_remaining=a->dma_length; }
    }
    ++a->captures;
    if(a->dma_due_valid) ai_schedule_dma(a,a->dma_due);
    return kind;
}
#endif
