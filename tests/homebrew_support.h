#ifndef GC_HOMEBREW_TEST_SUPPORT_H
#define GC_HOMEBREW_TEST_SUPPORT_H
#include "gamecubicle/gamecubicle.h"
#include "original_dol.h"
#include "original_elf.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned checks;
static const char *active;
#define CHECK(expr) do { ++checks; if (!(expr)) { \
    fprintf(stderr,"%s:%d: %s: CHECK(%s) failed\n",__FILE__,__LINE__,active,#expr); return 1; \
} } while (0)
#define TEXT UINT32_C(0x80003100)
#define ENTRY UINT32_C(0x80003104)
#define DATA UINT32_C(0x80004000)
#define BSS UINT32_C(0x80005000)
#define IDLE UINT32_C(0x80003138)

static inline void put32(uint8_t *p,uint32_t w) {
    p[0]=(uint8_t)(w>>24); p[1]=(uint8_t)(w>>16); p[2]=(uint8_t)(w>>8); p[3]=(uint8_t)w;
}
static inline int initial(gc_machine *m) {
    gc_registers r; gc_profile_info profile;
    uint8_t bytes[64];
    static const uint8_t data[]={0,0,0,6,0xde,0xad,0xbe,0xef,0xde,0xad,0xbe,0xef};
    CHECK(gc_query_profile(m,&profile)==GC_OK && profile.id==GC_PROFILE_HOMEBREW);
    CHECK(strcmp(profile.name,"homebrew-flat-mem1-1")==0 && profile.ram_base==UINT32_C(0x80000000) && profile.ram_size==UINT32_C(0x1800000));
    CHECK(gc_read_registers(m,&r)==GC_OK && r.pc==ENTRY && r.cr==0);
    for (unsigned i=0;i<32;++i) CHECK(r.gpr[i]==0);
    CHECK(gc_read_memory(m,DATA,bytes,sizeof(data))==GC_OK && memcmp(bytes,data,sizeof(data))==0);
    CHECK(gc_read_memory(m,BSS,bytes,16)==GC_OK);
    for (unsigned i=0;i<16;++i) CHECK(bytes[i]==0);
    CHECK(gc_read_memory(m,TEXT+60,bytes,sizeof(bytes))==GC_OK);
    for (unsigned i=0;i<sizeof(bytes);++i) CHECK(bytes[i]==0);
    static const uint8_t zero[4096]={0}; uint8_t block[4096];
    const uint32_t ranges[][2]={{GC_HOMEBREW_RAM_BASE,TEXT},{TEXT+60,DATA},
        {DATA+12,GC_HOMEBREW_RAM_BASE+GC_HOMEBREW_RAM_SIZE}};
    for (unsigned i=0;i<3;++i) for (uint32_t address=ranges[i][0];address<ranges[i][1];) {
        size_t count=ranges[i][1]-address;if(count>sizeof(block)) count=sizeof(block);
        CHECK(gc_read_memory(m,address,block,count)==GC_OK && memcmp(block,zero,count)==0);
        address+=(uint32_t)count;
    }
    return 0;
}
static inline int result(gc_machine *m) {
    gc_registers r; uint8_t bytes[8];
    static const uint8_t expected[]={0,0,0,21,0,0,0,21};
    CHECK(gc_read_registers(m,&r)==GC_OK && r.pc==IDLE && r.cr==UINT32_C(0x20000000));
    CHECK(r.gpr[3]==0 && r.gpr[4]==21 && r.gpr[5]==DATA && r.gpr[6]==21 && r.gpr[7]==0);
    CHECK(gc_read_memory(m,DATA+4,bytes,8)==GC_OK && memcmp(bytes,expected,8)==0);
    return 0;
}
struct state { uint8_t *memory; gc_registers r; gc_profile_info profile; uint32_t caps; };
static inline int capture(gc_machine *m,struct state *s) {
    s->memory=malloc(GC_HOMEBREW_RAM_SIZE);
    CHECK(s->memory!=NULL);
    CHECK(gc_read_memory(m,GC_HOMEBREW_RAM_BASE,s->memory,GC_HOMEBREW_RAM_SIZE)==GC_OK);
    CHECK(gc_read_registers(m,&s->r)==GC_OK && gc_query_profile(m,&s->profile)==GC_OK);
    CHECK(gc_query_capabilities(m,&s->caps)==GC_OK);
    return 0;
}
static inline int unchanged(gc_machine *m,const struct state *s) {
    gc_registers r; gc_profile_info profile; uint8_t bytes[4096]; uint32_t caps;
    CHECK(gc_read_registers(m,&r)==GC_OK && r.pc==s->r.pc && r.cr==s->r.cr && memcmp(r.gpr,s->r.gpr,sizeof(r.gpr))==0);
    CHECK(gc_query_profile(m,&profile)==GC_OK && profile.id==s->profile.id && profile.ram_base==s->profile.ram_base && profile.ram_size==s->profile.ram_size && strcmp(profile.name,s->profile.name)==0);
    CHECK(gc_query_capabilities(m,&caps)==GC_OK && caps==s->caps);
    for (uint32_t offset=0;offset<GC_HOMEBREW_RAM_SIZE;offset+=sizeof(bytes)) {
        CHECK(gc_read_memory(m,GC_HOMEBREW_RAM_BASE+offset,bytes,sizeof(bytes))==GC_OK && memcmp(bytes,s->memory+offset,sizeof(bytes))==0);
    }
    return 0;
}
static inline void put16(uint8_t *p,uint16_t w) { p[0]=(uint8_t)(w>>8);p[1]=(uint8_t)w; }
static inline const uint8_t *fixture_bytes(gc_content_format format,size_t *size) {
    if (format==GC_CONTENT_ELF) { *size=sizeof(original_elf_bytes);return original_elf_bytes; }
    *size=sizeof(original_dol_bytes);return original_dol_bytes;
}
/* state0 progressed original, state1 unsupported, state2 data fault, state3 fetch fault. */
static inline int load_state(gc_machine *m,gc_content_format format,unsigned state,gc_progress *out) {
    size_t size;const uint8_t *source=fixture_bytes(format,&size);uint8_t bytes[512];
    CHECK(size<=sizeof(bytes));memcpy(bytes,source,size);
    if (state==1 || state==2) put32(bytes+260,state==1?0:UINT32_C(0x80600000));
    if (state==3) {
        put32(bytes+256,UINT32_C(0x38600007));
        if (format==GC_CONTENT_DOL) {put32(bytes+0x48,0x817ffffc);put32(bytes+0x90,4);put32(bytes+0xe0,0x817ffffc);}
        else {put32(bytes+24,0x817ffffc);put32(bytes+60,0x817ffffc);put32(bytes+64,0x17ffffc);put32(bytes+68,4);put32(bytes+72,4);}
    }
    CHECK(gc_load_homebrew(m,format,bytes,size)==GC_OK);
    CHECK(gc_advance(m,state?2:9,out)==GC_OK);
    const gc_stop stops[]={GC_BUDGET_EXHAUSTED,GC_UNSUPPORTED,GC_MEMORY_FAULT,GC_FETCH_FAULT};
    CHECK(state<4 && out->stop==stops[state]);
    if (state) CHECK(out->pc==(state==3?UINT32_C(0x81800000):ENTRY) &&
        out->instruction==(state==2?UINT32_C(0x80600000):0) && out->retired==(state==3?1u:0u));
    return 0;
}

#endif
