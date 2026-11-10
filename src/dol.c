#include "load_plan.h"

gc_status gc_parse_dol(const uint8_t *b,size_t size,gc_load_plan *p) {
    if (size<256 || size>GC_MAX_CONTENT_SIZE) return GC_MALFORMED_CONTENT;
    for (unsigned i=0;i<18;++i) {
        uint32_t offset=gc_be32(b+4*i), address=gc_be32(b+0x48+4*i);
        uint32_t count=gc_be32(b+0x90+4*i);
        if (!count) continue;
        if (offset<256 || !gc_plan_add(p,size,offset,address,count,count,i<7))
            return GC_MALFORMED_CONTENT;
    }
    uint32_t bss=gc_be32(b+0xd8), count=gc_be32(b+0xdc);
    if (count && !gc_plan_add(p,size,0,bss,0,count,0)) return GC_MALFORMED_CONTENT;
    p->entry=gc_be32(b+0xe0);
    return gc_plan_entry(p) ? GC_OK : GC_MALFORMED_CONTENT;
}
