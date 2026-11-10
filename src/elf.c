#include "load_plan.h"

gc_status gc_parse_elf(const uint8_t *b,size_t size,gc_load_plan *p) {
    if (size<52 || size>GC_MAX_CONTENT_SIZE) return GC_MALFORMED_CONTENT;
    if (b[0]!=0x7f || b[1]!='E' || b[2]!='L' || b[3]!='F') return GC_MALFORMED_CONTENT;
    if (b[4]!=1 || b[5]!=2 || b[6]!=1 || b[7]!=0 || b[8]!=0 ||
        gc_be16(b+16)!=2 || gc_be16(b+18)!=20 || gc_be32(b+20)!=1 || gc_be32(b+36)!=0)
        return GC_UNSUPPORTED_CONTENT;
    if (gc_be16(b+40)!=52 || gc_be16(b+42)!=32) return GC_MALFORMED_CONTENT;
    uint32_t offset=gc_be32(b+28), count=gc_be16(b+44);
    if (!count || count>GC_MAX_SEGMENTS || offset<52 || !gc_file_range(size,offset,count*32))
        return GC_MALFORMED_CONTENT;
    for (uint32_t i=0;i<count;++i) {
        const uint8_t *h=b+offset+i*32; /* Whole bounded table was checked above. */
        uint32_t type=gc_be32(h);
        if (type==0 || type==4 || type==6) continue;
        if (type!=1) return GC_UNSUPPORTED_CONTENT;
        uint32_t files=gc_be32(h+16), memory=gc_be32(h+20);
        if (!files && !memory) continue;
        uint32_t file_offset=gc_be32(h+4), address=gc_be32(h+8), physical=gc_be32(h+12);
        uint32_t flags=gc_be32(h+24), align=gc_be32(h+28);
        if (flags & ~UINT32_C(7)) return GC_UNSUPPORTED_CONTENT;
        if (files>memory || !gc_file_range(size,file_offset,files) || !gc_guest_range(address,memory))
            return GC_MALFORMED_CONTENT;
        if (physical && physical!=address && physical!=address-GC_HOMEBREW_RAM_BASE)
            return GC_MALFORMED_CONTENT;
        if (align>1 && ((align & (align-1)) || ((address ^ file_offset) & (align-1))))
            return GC_MALFORMED_CONTENT;
        if (!gc_plan_add(p,size,file_offset,address,files,memory,(flags & 1u)!=0))
            return GC_MALFORMED_CONTENT;
    }
    p->entry=gc_be32(b+24);
    return gc_plan_entry(p) ? GC_OK : GC_MALFORMED_CONTENT;
}
