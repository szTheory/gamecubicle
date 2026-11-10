#ifndef GC_LOAD_PLAN_H
#define GC_LOAD_PLAN_H
#include "gamecubicle/gamecubicle.h"

#define GC_MAX_SEGMENTS 32u
typedef struct gc_segment {
    uint32_t address, file_offset, file_size, memory_size, payload_offset;
    int executable;
} gc_segment;
typedef struct gc_load_plan {
    gc_segment segments[GC_MAX_SEGMENTS];
    size_t count;
    uint32_t entry, payload_size, memory_size;
    uint8_t *payload;
} gc_load_plan;

static inline uint32_t gc_be32(const uint8_t *p) {
    return (uint32_t)p[0]<<24 | (uint32_t)p[1]<<16 | (uint32_t)p[2]<<8 | p[3];
}
static inline uint16_t gc_be16(const uint8_t *p) { return (uint16_t)((unsigned)p[0]<<8 | p[1]); }
static inline int gc_file_range(size_t size, uint32_t offset, uint32_t count) {
    return offset <= size && count <= size - offset;
}
static inline int gc_guest_range(uint32_t address, uint32_t count) {
    return address >= GC_HOMEBREW_RAM_BASE &&
        address - GC_HOMEBREW_RAM_BASE <= GC_HOMEBREW_RAM_SIZE &&
        count <= GC_HOMEBREW_RAM_SIZE - (address - GC_HOMEBREW_RAM_BASE);
}
/* Inputs are normalized only after their complete ranges are checked. */
static inline int gc_plan_add(gc_load_plan *p, size_t size, uint32_t offset,
                              uint32_t address, uint32_t files, uint32_t memory, int x) {
    if (files > memory || !gc_file_range(size,offset,files) ||
        !gc_guest_range(address,memory) || p->count >= GC_MAX_SEGMENTS ||
        files > GC_HOMEBREW_RAM_SIZE-p->payload_size ||
        memory > GC_HOMEBREW_RAM_SIZE-p->memory_size) return 0;
    if (!memory) return 1;
    for (size_t i=0; i<p->count; ++i) {
        const gc_segment *s=&p->segments[i];
        if (address < s->address+s->memory_size && s->address < address+memory) return 0;
    }
    p->segments[p->count++] = (gc_segment){address,offset,files,memory,p->payload_size,x};
    p->payload_size += files; p->memory_size += memory;
    return 1;
}
static inline int gc_plan_entry(const gc_load_plan *p) {
    if (p->entry & 3u) return 0;
    for (size_t i=0; i<p->count; ++i) {
        const gc_segment *s=&p->segments[i];
        if (s->executable && s->file_size>=4 && p->entry>=s->address &&
            p->entry-s->address<=s->file_size-4) return 1;
    }
    return 0;
}
gc_status gc_parse_dol(const uint8_t *bytes,size_t size,gc_load_plan *out);
gc_status gc_parse_elf(const uint8_t *bytes,size_t size,gc_load_plan *out);
#endif
