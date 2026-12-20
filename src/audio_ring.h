#ifndef GC_AUDIO_RING_H
#define GC_AUDIO_RING_H

#include <assert.h>
#include <stdint.h>
#include "ai.h"

#define GC_AUDIO_CAPACITY_FRAMES 16384u

typedef struct gc_audio_frame {
    uint64_t tick;
    uint32_t period, source_kind;
    int16_t left, right;
} gc_audio_frame;

typedef struct gc_audio_ring {
    uint64_t generation, end_serial;
    gc_audio_frame frames[GC_AUDIO_CAPACITY_FRAMES];
} gc_audio_ring;

static inline uint64_t audio_oldest(const gc_audio_ring *ring) {
    return ring->end_serial > GC_AUDIO_CAPACITY_FRAMES ? ring->end_serial - GC_AUDIO_CAPACITY_FRAMES : 0;
}

/* Callers supply a serial already in the retained window. */
static inline const gc_audio_frame *audio_frame(const gc_audio_ring *ring, uint64_t serial) {
    return &ring->frames[serial % GC_AUDIO_CAPACITY_FRAMES];
}

static inline int16_t audio_sample(const uint8_t *bytes) {
    const int32_t word = (int32_t)bytes[0] * 256 + bytes[1];
    return (int16_t)(word < 32768 ? word : word - 65536);
}

static inline void audio_append(gc_audio_ring *ring, uint64_t due, uint32_t period,
                                uint32_t source_kind, const uint8_t *pcm) {
    const uint64_t span = (GC_AI_DMA_FRAMES - 1u) * (uint64_t)period;
    /* Every published block has a positive scheduled period and a tick for each frame. */
    assert(period != 0 && due >= span);
    for (unsigned j = 0; j < GC_AI_DMA_FRAMES; ++j) {
        gc_audio_frame *frame = &ring->frames[ring->end_serial % GC_AUDIO_CAPACITY_FRAMES];
        *frame = (gc_audio_frame){due - span + j * (uint64_t)period, period, source_kind,
                                  audio_sample(pcm + 4u * j), audio_sample(pcm + 4u * j + 2u)};
        ++ring->end_serial;
    }
}

#endif
