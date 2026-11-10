#include "gamecubicle/gamecubicle.h"
#include "compiled_fixture.h"
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned checks;
static const char *active;
#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr,"%s:%d %s: %s\n",__FILE__,__LINE__,active,#x); return 1; } } while(0)
#define ENTRY UINT32_C(0x80003100)
static void put(uint8_t *p,uint32_t v) {p[0]=(uint8_t)(v>>24);p[1]=(uint8_t)(v>>16);p[2]=(uint8_t)(v>>8);p[3]=(uint8_t)v;}
static uint32_t word(gc_machine *m,uint32_t a) {
    uint8_t b[4];if(gc_read_memory(m,a,b,4)!=GC_OK) return UINT32_MAX;
    return (uint32_t)b[0]<<24 | (uint32_t)b[1]<<16 | (uint32_t)b[2]<<8 | b[3];
}
static int create(gc_machine **m) { return gc_create_homebrew(GC_CONTENT_ELF,compiled_fixture,sizeof(compiled_fixture),m)==GC_OK; }
/* Independent hand-word vectors use a tiny DOL envelope, not the compiler builder. */
static int program(const uint32_t *w,size_t n,int synthetic,gc_machine **m) {
    uint8_t b[512]={0};if(n>64) return 0;
    for(size_t i=0;i<n;++i)put(b+256+4*i,w[i]);
    if(synthetic)return gc_create(b+256,n*4,m)==GC_OK;
    put(b,256);put(b+0x48,ENTRY);put(b+0x90,(uint32_t)n*4);put(b+0xe0,ENTRY);
    return gc_create_homebrew(GC_CONTENT_DOL,b,256+n*4,m)==GC_OK;
}
static int semantics(void) {
    gc_machine *m=NULL;gc_progress p;gc_registers r;gc_control_registers c;
    CHECK(create(&m));CHECK(word(m,0x80004000)==6 && word(m,0x80004004)==0);
    CHECK(gc_advance(m,24,&p)==GC_OK && p.retired==24 && p.pc==ENTRY+16 && p.stop==GC_BUDGET_EXHAUSTED);
    CHECK(word(m,0x80004004)==0);
    CHECK(gc_advance(m,1,&p)==GC_OK && p.retired==1 && p.pc==ENTRY+20 && p.stop==GC_BUDGET_EXHAUSTED);
    CHECK(word(m,0x80004004)==29);
    CHECK(gc_read_registers(m,&r)==GC_OK && r.gpr[1]==0x80010000 && r.gpr[3]==29);
    CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==ENTRY+12);
    CHECK(gc_advance(m,32,&p)==GC_OK && p.retired==32 && p.pc==ENTRY+20 && p.stop==GC_BUDGET_EXHAUSTED);
    gc_destroy(m);return 0;
}
static int call_stack(void) {
    gc_machine *m=NULL;gc_progress p;CHECK(create(&m));
    CHECK(gc_advance(m,25,&p)==GC_OK && p.retired==25);
    CHECK(word(m,0x8000fff0)==0x80010000);CHECK(word(m,0x8000ffe0)==0x8000fff0);
    CHECK(word(m,0x8000fffc)==6);CHECK(word(m,0x8000ffec)==11);
    CHECK(word(m,0x80010004)==ENTRY+12);
    gc_destroy(m);return 0;
}
static int runtime_input(void) {
    uint8_t b[sizeof(compiled_fixture)];memcpy(b,compiled_fixture,sizeof(b));put(b+220,17);
    gc_machine *m=NULL;gc_progress p;
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,b,sizeof(b),&m)==GC_OK);memset(b,0,sizeof(b));
    CHECK(gc_advance(m,25,&p)==GC_OK && p.retired==25 && p.pc==ENTRY+20);
    CHECK(word(m,0x80004004)==40);CHECK(word(m,0x8000ffec)==22);
    gc_destroy(m);return 0;
}
static int lr_vectors(void) {
    /* BL +8 skips decoy; MFLR observes oldPC+4. BL -8 captures link before jumping. */
    const uint32_t w[]={0x48000009,0x38600063,0x7c6802a6,0x4bfffff9};
    gc_machine *m=NULL;gc_progress p;gc_registers r;gc_control_registers c;
    CHECK(program(w,4,0,&m));CHECK(gc_advance(m,2,&p)==GC_OK && p.retired==2 && p.pc==ENTRY+12);
    CHECK(gc_read_registers(m,&r)==GC_OK && r.gpr[3]==ENTRY+4);
    CHECK(gc_advance(m,1,&p)==GC_OK && p.pc==ENTRY+4);
    CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==ENTRY+16);gc_destroy(m);
    /* Return masks low LR bits, preserves LR and captures target from SPR8. */
    const uint32_t v[]={0x3c608000,0x60633117,0x7c6803a6,0x4e800020,0,0x38800007};
    CHECK(program(v,6,0,&m));CHECK(gc_advance(m,4,&p)==GC_OK && p.pc==ENTRY+20 && p.retired==4);
    CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==ENTRY+23);
    CHECK(gc_advance(m,1,&p)==GC_OK && p.retired==1);
    CHECK(gc_read_registers(m,&r)==GC_OK && r.gpr[4]==7);gc_destroy(m);return 0;
}
static int stack_vectors(void) {
    const uint32_t w[]={0x3c208001,0x9421fff0};
    gc_machine *m=NULL;gc_progress p;gc_registers r;
    CHECK(program(w,2,0,&m));CHECK(gc_advance(m,2,&p)==GC_OK && p.retired==2);
    CHECK(word(m,0x8000fff0)==0x80010000);
    CHECK(gc_read_registers(m,&r)==GC_OK && r.gpr[1]==0x8000fff0);gc_destroy(m);
    const uint32_t faults[]={0x94210001,0x9421fffc};
    for(unsigned i=0;i<2;++i) {
        const uint32_t v[]={0x3c208000,faults[i]};
        CHECK(program(v,2,0,&m));CHECK(gc_advance(m,1,&p)==GC_OK);
        gc_registers before;CHECK(gc_read_registers(m,&before)==GC_OK);
        uint32_t initial=word(m,0x80000000);
        CHECK(gc_advance(m,1,&p)==GC_OK && p.stop==GC_MEMORY_FAULT && p.retired==0 && p.pc==ENTRY+4 && p.instruction==faults[i]);
        CHECK(gc_read_registers(m,&r)==GC_OK && memcmp(&r,&before,sizeof(r))==0);
        CHECK(word(m,0x80000000)==initial);gc_destroy(m);
    }
    return 0;
}
static int invalid_forms(void) {
    const uint32_t bad[]={0x48000003,0x4e800021,0x4e800420,0x7c0802a7,0x7c0a03a6,0x7c0803a7,0x7c0903a7,0x9420fff0};
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);++i) {
        gc_machine *m=NULL;gc_progress p;gc_registers a,b;gc_control_registers c;
        CHECK(program(&bad[i],1,0,&m));CHECK(gc_read_registers(m,&a)==GC_OK);
        CHECK(gc_advance(m,1,&p)==GC_OK && p.stop==GC_UNSUPPORTED && p.retired==0 && p.pc==ENTRY && p.instruction==bad[i]);
        CHECK(gc_read_registers(m,&b)==GC_OK && memcmp(&a,&b,sizeof(a))==0);
        CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==0);
        CHECK(word(m,ENTRY)==bad[i]);gc_destroy(m);
    }
    /* The exact SPR9 word formerly classified as unsupported now retires. */
    const uint32_t moved=0x7c0903a6;gc_machine *positive=NULL;gc_progress progress;gc_count_registers counts;
    CHECK(program(&moved,1,0,&positive));
    CHECK(gc_advance(positive,1,&progress)==GC_OK && progress.retired==1 && progress.stop==GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_count_registers(positive,&counts)==GC_OK && counts.ctr==0);
    gc_destroy(positive);
    return 0;
}
static int compatibility(void) {
    CHECK(sizeof(gc_registers)==136 && offsetof(gc_registers,cr)==128 && offsetof(gc_registers,pc)==132);
    const uint32_t w[]={0x48000001,0x4e800020,0x7c0802a6,0x7c0803a6,0x7c0903a6,0x9421fff0};
    for(unsigned i=0;i<6;++i) {
        gc_machine *m=NULL;gc_progress p;uint32_t caps;gc_control_registers c;
        CHECK(program(w+i,1,1,&m));CHECK(gc_query_capabilities(m,&caps)==GC_OK && caps==7);
        CHECK(gc_advance(m,1,&p)==GC_OK && p.stop==GC_UNSUPPORTED && p.retired==0);
        CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==0);gc_destroy(m);
    }
    return 0;
}
static int initial_reset(void) {
    gc_machine *m=NULL;gc_control_registers c={123};gc_progress p;gc_registers r;
    uint8_t b[sizeof(compiled_fixture)];memcpy(b,compiled_fixture,sizeof(b));
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,b,sizeof(b),&m)==GC_OK);memset(b,0,sizeof(b));
    CHECK(gc_read_control_registers(NULL,&c)==GC_INVALID_ARGUMENT && c.lr==123);
    CHECK(gc_read_control_registers(m,NULL)==GC_INVALID_ARGUMENT);
    for(unsigned i=0;i<2;++i) {
        CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==0);
        CHECK(gc_read_registers(m,&r)==GC_OK && r.pc==ENTRY && r.gpr[1]==0);
        CHECK(word(m,0x80004000)==6 && word(m,0x80004004)==0);
        CHECK(gc_advance(m,25,&p)==GC_OK && word(m,0x80004004)==29);
        CHECK(gc_reset(m)==GC_OK);
    }
    gc_destroy(m);return 0;
}
struct snapshot {gc_registers r;gc_control_registers c;gc_count_registers n;gc_profile_info profile;uint32_t caps;uint8_t *ram;};
static int capture(gc_machine *m,struct snapshot *s) {
    CHECK(gc_read_registers(m,&s->r)==GC_OK && gc_read_control_registers(m,&s->c)==GC_OK &&
          gc_read_count_registers(m,&s->n)==GC_OK);
    CHECK(gc_query_profile(m,&s->profile)==GC_OK && gc_query_capabilities(m,&s->caps)==GC_OK);
    s->ram=malloc(s->profile.ram_size);CHECK(s->ram!=NULL);
    CHECK(gc_read_memory(m,s->profile.ram_base,s->ram,s->profile.ram_size)==GC_OK);return 0;
}
static int same(gc_machine *m,const struct snapshot *s) {
    gc_registers r;gc_control_registers c;gc_count_registers n;gc_profile_info profile;uint32_t caps;uint8_t data[4096];
    CHECK(gc_read_registers(m,&r)==GC_OK && gc_read_control_registers(m,&c)==GC_OK &&
          gc_read_count_registers(m,&n)==GC_OK);
    CHECK(r.pc==s->r.pc && r.cr==s->r.cr && memcmp(r.gpr,s->r.gpr,sizeof(r.gpr))==0 &&
          c.lr==s->c.lr && n.ctr==s->n.ctr);
    CHECK(gc_query_profile(m,&profile)==GC_OK && gc_query_capabilities(m,&caps)==GC_OK);
    CHECK(profile.id==s->profile.id && profile.ram_base==s->profile.ram_base && profile.ram_size==s->profile.ram_size && caps==s->caps && strcmp(profile.name,s->profile.name)==0);
    for(uint32_t off=0;off<profile.ram_size;off+=sizeof(data)) {
        size_t n=profile.ram_size-off;if(n>sizeof(data))n=sizeof(data);
        CHECK(gc_read_memory(m,profile.ram_base+off,data,n)==GC_OK && memcmp(data,s->ram+off,n)==0);
    }
    return 0;
}
static int sticky(gc_machine *m,gc_stop stop,uint32_t pc,uint32_t instruction) {
    gc_progress p;CHECK(gc_advance(m,5,&p)==GC_OK && p.stop==stop && p.retired==0 && p.pc==pc && p.instruction==instruction);
    CHECK(gc_advance(m,0,&p)==GC_OK && p.stop==GC_BUDGET_EXHAUSTED && p.retired==0 && p.pc==pc && p.instruction==0);return 0;
}
static int branch_edges(void) {
    const uint32_t words[]={0x49fffffd,0x4a000001};
    const uint32_t targets[]={0x820030fc,0x7e003100};
    for(unsigned i=0;i<2;++i) {
        gc_machine *m=NULL;gc_progress p;gc_control_registers c;
        CHECK(program(words+i,1,0,&m));CHECK(gc_advance(m,1,&p)==GC_OK && p.retired==1 && p.pc==targets[i] && p.stop==GC_BUDGET_EXHAUSTED);
        CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==ENTRY+4);
        CHECK(sticky(m,GC_FETCH_FAULT,targets[i],0)==0);gc_destroy(m);
    }
    /* Unlinked branch leaves a prior link unchanged; a mapped low-edge target retires. */
    const uint32_t w[]={0x48000005,0x4bffcefc};gc_machine *m=NULL;gc_progress p;gc_control_registers c;
    CHECK(program(w,2,0,&m));CHECK(gc_advance(m,2,&p)==GC_OK && p.retired==2 && p.pc==0x80000000);
    CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==ENTRY+4);
    CHECK(gc_advance(m,1,&p)==GC_OK && p.stop==GC_UNSUPPORTED && p.retired==0);gc_destroy(m);return 0;
}
static int lr_fetch_sequence(void) {
    for(unsigned low=0;low<4;++low) {
        const uint32_t w[]={0x3ca08000,0x60a53110|low,0x7ca803a6,0x7cc802a6,0x4e800020};
        gc_machine *m=NULL;gc_progress p;gc_registers r;gc_control_registers c;
        CHECK(program(w,5,0,&m));CHECK(gc_advance(m,5,&p)==GC_OK && p.pc==ENTRY+16 && p.retired==5);
        CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==(ENTRY+16+low));
        CHECK(gc_read_registers(m,&r)==GC_OK && r.gpr[6]==ENTRY+16+low);gc_destroy(m);
    }
    const uint32_t w[]={0x38a00003,0x7ca803a6,0x4e800020};gc_machine *m=NULL;gc_progress p;gc_control_registers c;
    CHECK(program(w,3,0,&m));CHECK(gc_advance(m,3,&p)==GC_OK && p.retired==3 && p.pc==0 && p.stop==GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==3);
    CHECK(sticky(m,GC_FETCH_FAULT,0,0)==0);gc_destroy(m);return 0;
}
static int stwu_boundaries(void) {
    const uint32_t base_words[]={0x3c208000,0x3c208180};const uint32_t store[]={0x94610000,0x9461fffc};
    const uint32_t target[]={0x80000000,0x817ffffc};
    for(unsigned i=0;i<2;++i) {
        const uint32_t w[]={base_words[i],0x38601234,store[i]};gc_machine *m=NULL;gc_progress p;gc_registers r;
        CHECK(program(w,3,0,&m));CHECK(gc_advance(m,3,&p)==GC_OK && p.retired==3);
        CHECK(word(m,target[i])==0x1234);CHECK(gc_read_registers(m,&r)==GC_OK && r.gpr[1]==target[i]);gc_destroy(m);
    }
    /* Modular EA wrap to low unmapped memory and high RAM boundary. */
    const uint32_t bases[]={0x3c20ffff,0x3c208180};const uint32_t immed[]={0x6021fff0,0x60210000};
    for(unsigned i=0;i<2;++i) {
        const uint32_t w[]={bases[i],immed[i],0x94610020};gc_machine *m=NULL;gc_progress p;struct snapshot s;
        CHECK(program(w,3,0,&m));CHECK(gc_advance(m,2,&p)==GC_OK && p.retired==2);CHECK(capture(m,&s)==0);
        CHECK(gc_advance(m,1,&p)==GC_OK && p.stop==GC_MEMORY_FAULT && p.retired==0);
        CHECK(same(m,&s)==0);CHECK(sticky(m,GC_MEMORY_FAULT,ENTRY+8,0x94610020)==0);free(s.ram);gc_destroy(m);
    }
    return 0;
}
static int fault_atomicity(void) {
    /* Nonzero LR, CR and stored RAM precede each refused instruction. */
    const uint32_t bad[]={0x94210001,0x9421fffc,0x48000003,0x94600000};
    for(unsigned i=0;i<4;++i) {
        const uint32_t w[]={0x48000005,0x3c208000,0x38600007,0x90610000,0x2c030000,bad[i]};
        gc_machine *m=NULL;gc_progress p;struct snapshot s;
        CHECK(program(w,6,0,&m));CHECK(gc_advance(m,5,&p)==GC_OK && p.retired==5);CHECK(capture(m,&s)==0);
        CHECK(s.c.lr==ENTRY+4 && s.r.cr==0x40000000 && word(m,0x80000000)==7);
        gc_stop stop=i<2?GC_MEMORY_FAULT:GC_UNSUPPORTED;
        CHECK(gc_advance(m,1,&p)==GC_OK && p.stop==stop && p.retired==0 && p.pc==ENTRY+20 && p.instruction==bad[i]);
        CHECK(same(m,&s)==0);CHECK(sticky(m,stop,ENTRY+20,bad[i])==0);CHECK(same(m,&s)==0);free(s.ram);gc_destroy(m);
    }
    const uint32_t w[]={0x48000005,0x3c208000,0x38600007,0x90610000,0x2c030000,0x38a01237,0x7ca803a6,0x4e800020};
    gc_machine *m=NULL;gc_progress p;struct snapshot s;
    CHECK(program(w,8,0,&m));CHECK(gc_advance(m,8,&p)==GC_OK && p.retired==8 && p.pc==0x1234 && p.stop==GC_BUDGET_EXHAUSTED);
    CHECK(capture(m,&s)==0 && s.c.lr==0x1237 && s.r.cr==0x40000000 && word(m,0x80000000)==7);
    CHECK(gc_advance(m,1,&p)==GC_OK && p.retired==0 && p.stop==GC_FETCH_FAULT && p.pc==0x1234 && p.instruction==0);
    CHECK(same(m,&s)==0 && sticky(m,GC_FETCH_FAULT,0x1234,0)==0);free(s.ram);gc_destroy(m);
    return 0;
}
static int partial_reset(void) {
    const unsigned budget[]={3,8,14,24,25};
    for(unsigned i=0;i<5;++i) {
        uint8_t b[sizeof(compiled_fixture)];memcpy(b,compiled_fixture,sizeof(b));gc_machine *m=NULL;gc_progress p;struct snapshot s;
        CHECK(gc_create_homebrew(GC_CONTENT_ELF,b,sizeof(b),&m)==GC_OK);memset(b,0,sizeof(b));CHECK(capture(m,&s)==0);
        CHECK(gc_advance(m,budget[i],&p)==GC_OK && p.retired==budget[i]);
        CHECK(gc_reset(m)==GC_OK && same(m,&s)==0);CHECK(gc_reset(m)==GC_OK && same(m,&s)==0);
        CHECK(gc_advance(m,25,&p)==GC_OK && p.retired==25 && word(m,0x80004004)==29);
        free(s.ram);gc_destroy(m);
    }
    return 0;
}
static int terminal_reset(void) {
    const uint32_t bad[]={0,0x80600000};const gc_stop stop[]={GC_UNSUPPORTED,GC_MEMORY_FAULT};
    for(unsigned i=0;i<2;++i) {
        uint8_t b[sizeof(compiled_fixture)];memcpy(b,compiled_fixture,sizeof(b));put(b+116+20,bad[i]);
        gc_machine *m=NULL;gc_progress p;struct snapshot s;
        CHECK(gc_create_homebrew(GC_CONTENT_ELF,b,sizeof(b),&m)==GC_OK);memset(b,0,sizeof(b));CHECK(capture(m,&s)==0);
        for(unsigned pass=0;pass<2;++pass) {
            CHECK(gc_advance(m,26,&p)==GC_OK && p.retired==25 && p.stop==stop[i] && p.pc==ENTRY+20 && p.instruction==bad[i]);
            CHECK(word(m,0x80004004)==29);CHECK(sticky(m,stop[i],ENTRY+20,bad[i])==0);
            CHECK(gc_reset(m)==GC_OK && same(m,&s)==0);CHECK(gc_reset(m)==GC_OK && same(m,&s)==0);
        }
        free(s.ram);gc_destroy(m);
    }
    return 0;
}
static int refused_load_state(void) {
    for(unsigned terminal=0;terminal<2;++terminal) {
        uint8_t b[sizeof(compiled_fixture)];memcpy(b,compiled_fixture,sizeof(b));if(terminal)put(b+136,0);
        gc_machine *m=NULL;gc_progress p;struct snapshot initial,live;
        CHECK(gc_create_homebrew(GC_CONTENT_ELF,b,sizeof(b),&m)==GC_OK);memset(b,0,sizeof(b));CHECK(capture(m,&initial)==0);
        CHECK(gc_advance(m,terminal?26:14,&p)==GC_OK);CHECK(capture(m,&live)==0);
        const uint8_t bad[4]={0};
        CHECK(gc_load_homebrew(m,GC_CONTENT_ELF,bad,4)==GC_MALFORMED_CONTENT);CHECK(same(m,&live)==0);
        CHECK(gc_load_homebrew(m,GC_CONTENT_ELF,NULL,0)==GC_INVALID_ARGUMENT);CHECK(same(m,&live)==0);
        CHECK(gc_load_homebrew(m,GC_CONTENT_ELF,bad,GC_MAX_CONTENT_SIZE+1u)==GC_MALFORMED_CONTENT);CHECK(same(m,&live)==0);
        CHECK(gc_load_homebrew(m,(gc_content_format)99,bad,4)==GC_UNSUPPORTED_CONTENT);CHECK(same(m,&live)==0);
        CHECK(gc_load(m,bad,4)==GC_UNSUPPORTED_CONTENT);CHECK(same(m,&live)==0);
        if(terminal)CHECK(sticky(m,GC_UNSUPPORTED,ENTRY+20,0)==0);
        else CHECK(gc_advance(m,11,&p)==GC_OK && p.retired==11 && p.stop==GC_BUDGET_EXHAUSTED && p.pc==ENTRY+20 && word(m,0x80004004)==29);
        CHECK(gc_reset(m)==GC_OK && same(m,&initial)==0);
        CHECK(gc_advance(m,25,&p)==GC_OK && word(m,0x80004004)==29);
        free(initial.ram);free(live.ram);gc_destroy(m);
    }
    return 0;
}
static int invalid_api_outputs(void) {
    for(unsigned terminal=0;terminal<2;++terminal) {
        uint8_t b[sizeof(compiled_fixture)];memcpy(b,compiled_fixture,sizeof(b));if(terminal)put(b+136,0);
        gc_machine *m=NULL;gc_progress p;struct snapshot s,initial;gc_registers r;gc_control_registers c;gc_profile_info profile;uint32_t caps=123;uint8_t data[4]={1,2,3,4};
        CHECK(gc_create_homebrew(GC_CONTENT_ELF,b,sizeof(b),&m)==GC_OK);CHECK(capture(m,&initial)==0);
        CHECK(gc_advance(m,terminal?26:14,&p)==GC_OK);CHECK(capture(m,&s)==0);
        gc_progress out={GC_COMPLETE,123,456,789},before=out;
        CHECK(gc_advance(m,GC_MAX_BUDGET+1,&out)==GC_INVALID_ARGUMENT && memcmp(&out,&before,sizeof(out))==0);
        CHECK(gc_advance(NULL,1,&out)==GC_INVALID_ARGUMENT && memcmp(&out,&before,sizeof(out))==0);
        CHECK(gc_advance(m,1,NULL)==GC_INVALID_ARGUMENT);CHECK(gc_reset(NULL)==GC_INVALID_ARGUMENT);
        memset(&r,0x55,sizeof(r));gc_registers expected=r;
        CHECK(gc_read_registers(NULL,&r)==GC_INVALID_ARGUMENT && memcmp(&r,&expected,sizeof(r))==0);
        CHECK(gc_read_registers(m,NULL)==GC_INVALID_ARGUMENT);c.lr=123;
        CHECK(gc_read_control_registers(NULL,&c)==GC_INVALID_ARGUMENT && c.lr==123);CHECK(gc_read_control_registers(m,NULL)==GC_INVALID_ARGUMENT);
        profile=(gc_profile_info){GC_PROFILE_SYNTHETIC,NULL,123,456};
        CHECK(gc_query_profile(NULL,&profile)==GC_INVALID_ARGUMENT && profile.name==NULL && profile.ram_base==123 && profile.ram_size==456 && profile.id==GC_PROFILE_SYNTHETIC);
        CHECK(gc_query_profile(m,NULL)==GC_INVALID_ARGUMENT);CHECK(gc_query_capabilities(NULL,&caps)==GC_INVALID_ARGUMENT && caps==123);
        CHECK(gc_query_capabilities(m,NULL)==GC_INVALID_ARGUMENT);CHECK(gc_require_capabilities(m,GC_CAP_BOOT)==GC_UNSUPPORTED_CAPABILITY);
        CHECK(gc_require_capabilities(NULL,0)==GC_INVALID_ARGUMENT);
        CHECK(gc_read_memory(m,0x817ffffe,data,4)==GC_INVALID_ARGUMENT && data[0]==1 && data[3]==4);
        CHECK(gc_read_memory(m,0x80000000,NULL,4)==GC_INVALID_ARGUMENT);CHECK(gc_read_memory(NULL,0,data,4)==GC_INVALID_ARGUMENT);
        gc_machine *sentinel=m;
        CHECK(gc_create_homebrew(GC_CONTENT_ELF,b,0,&sentinel)==GC_MALFORMED_CONTENT && sentinel==m);
        CHECK(gc_create_homebrew(GC_CONTENT_ELF,NULL,4,&sentinel)==GC_INVALID_ARGUMENT && sentinel==m);
        CHECK(gc_create_homebrew(GC_CONTENT_ELF,b,sizeof(b),NULL)==GC_INVALID_ARGUMENT);
        CHECK(same(m,&s)==0);if(terminal)CHECK(sticky(m,GC_UNSUPPORTED,ENTRY+20,0)==0);
        else CHECK(gc_advance(m,11,&p)==GC_OK && p.retired==11 && p.stop==GC_BUDGET_EXHAUSTED && word(m,0x80004004)==29);
        CHECK(gc_reset(m)==GC_OK && same(m,&initial)==0);
        CHECK(gc_advance(m,25,&p)==GC_OK && p.retired==25 && word(m,0x80004004)==29);
        free(initial.ram);free(s.ram);gc_destroy(m);
    }
    return 0;
}
static int instance_isolation(void) {
    gc_machine *a=NULL,*b=NULL,*s=NULL;gc_progress p;struct snapshot other,synthetic;const uint32_t w=0x48000001;
    CHECK(create(&a) && create(&b) && program(&w,1,1,&s));CHECK(gc_advance(a,14,&p)==GC_OK);
    CHECK(capture(a,&other)==0);CHECK(capture(s,&synthetic)==0);
    CHECK(gc_load_homebrew(s,GC_CONTENT_ELF,compiled_fixture,sizeof(compiled_fixture))==GC_UNSUPPORTED_CONTENT);
    CHECK(same(s,&synthetic)==0 && same(a,&other)==0);
    CHECK(gc_advance(b,25,&p)==GC_OK && word(b,0x80004004)==29);CHECK(same(a,&other)==0 && same(s,&synthetic)==0);
    CHECK(gc_reset(b)==GC_OK && same(a,&other)==0 && same(s,&synthetic)==0);
    CHECK(gc_advance(s,1,&p)==GC_OK && p.stop==GC_UNSUPPORTED && p.retired==0);CHECK(same(a,&other)==0);
    CHECK(gc_reset(a)==GC_OK);CHECK(sticky(s,GC_UNSUPPORTED,GC_RAM_BASE,w)==0);
    CHECK(gc_advance(b,25,&p)==GC_OK && word(b,0x80004004)==29);
    free(other.ram);free(synthetic.ram);gc_destroy(a);gc_destroy(b);gc_destroy(s);
    const uint32_t legacy[]={0x38600001,0x38630001,0};
    for(unsigned terminal=0;terminal<2;++terminal) {
        struct snapshot initial,live;gc_registers r;
        CHECK(program(legacy,3,1,&s));CHECK(capture(s,&initial)==0);
        CHECK(gc_advance(s,terminal?3:1,&p)==GC_OK && p.retired==(terminal?2u:1u));
        CHECK(capture(s,&live)==0);
        CHECK(gc_load_homebrew(s,GC_CONTENT_ELF,compiled_fixture,sizeof(compiled_fixture))==GC_UNSUPPORTED_CONTENT);
        CHECK(same(s,&live)==0);
        if(terminal)CHECK(sticky(s,GC_UNSUPPORTED,GC_RAM_BASE+8,0)==0);
        else {
            CHECK(gc_advance(s,1,&p)==GC_OK && p.retired==1 && p.stop==GC_BUDGET_EXHAUSTED && p.pc==GC_RAM_BASE+8);
            CHECK(gc_read_registers(s,&r)==GC_OK && r.gpr[3]==2);
        }
        CHECK(gc_reset(s)==GC_OK && same(s,&initial)==0);
        CHECK(gc_advance(s,2,&p)==GC_OK && p.retired==2 && p.pc==GC_RAM_BASE+8);
        CHECK(gc_read_registers(s,&r)==GC_OK && r.gpr[3]==2);
        free(initial.ram);free(live.ram);gc_destroy(s);
    }
    return 0;
}
int main(int argc,char **argv) {
    if(argc==2) {
        gc_machine *m=NULL;gc_progress p;active="negative";
        CHECK(create(&m));
        if(strcmp(argv[1],"--short-budget")==0) {
            CHECK(gc_advance(m,24,&p)==GC_OK && p.retired==24 && word(m,0x80004004)==0);
            gc_destroy(m);fputs("EXPECTED_COMPILED_SHORT_BUDGET result_missing\n",stderr);return 42;
        }
        if(strcmp(argv[1],"--wrong-result")==0) {
            CHECK(gc_advance(m,25,&p)==GC_OK && word(m,0x80004004)==29);
            gc_destroy(m);fputs("EXPECTED_COMPILED_WRONG_RESULT observed=29 expected=30\n",stderr);return 42;
        }
        gc_destroy(m);return 2;
    }
    if(argc!=1)return 2;
    struct test {const char *name;int (*run)(void);} tests[]={
        {"compiled_semantics",semantics},{"compiled_call_stack",call_stack},{"compiled_runtime_input",runtime_input},
        {"compiled_lr_vectors",lr_vectors},{"compiled_stack_vectors",stack_vectors},{"compiled_invalid_forms",invalid_forms},
        {"compiled_profile_compatibility",compatibility},{"compiled_initial_reset",initial_reset},
        {"compiled_branch_edges",branch_edges},{"compiled_lr_fetch_sequence",lr_fetch_sequence},
        {"compiled_stwu_boundaries",stwu_boundaries},{"compiled_fault_atomicity",fault_atomicity},
        {"compiled_partial_reset",partial_reset},{"compiled_terminal_reset",terminal_reset},
        {"compiled_refused_load_state",refused_load_state},{"compiled_invalid_api_outputs",invalid_api_outputs},
        {"compiled_instance_isolation",instance_isolation}};
#ifdef NDEBUG
    const char *ndebug="true";
#else
    const char *ndebug="false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[",ndebug);int failed=0;
    for(size_t i=0;i<sizeof(tests)/sizeof(tests[0]);++i) {
        active=tests[i].name;checks=0;int rc=tests[i].run();if(rc || !checks)failed=1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}",i?",":"",active,checks,rc?"failed":"passed");
    }
    puts("]}");return failed;
}
