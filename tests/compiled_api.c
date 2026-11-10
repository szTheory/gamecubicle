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
    const uint32_t bad[]={0x48000003,0x4e800021,0x4e800420,0x7c0802a7,0x7c0902a6,0x7c0803a7,0x7c0903a6,0x9420fff0};
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);++i) {
        gc_machine *m=NULL;gc_progress p;gc_registers a,b;gc_control_registers c;
        CHECK(program(&bad[i],1,0,&m));CHECK(gc_read_registers(m,&a)==GC_OK);
        CHECK(gc_advance(m,1,&p)==GC_OK && p.stop==GC_UNSUPPORTED && p.retired==0 && p.pc==ENTRY && p.instruction==bad[i]);
        CHECK(gc_read_registers(m,&b)==GC_OK && memcmp(&a,&b,sizeof(a))==0);
        CHECK(gc_read_control_registers(m,&c)==GC_OK && c.lr==0);
        CHECK(word(m,ENTRY)==bad[i]);gc_destroy(m);
    }
    return 0;
}
static int compatibility(void) {
    CHECK(sizeof(gc_registers)==136 && offsetof(gc_registers,cr)==128 && offsetof(gc_registers,pc)==132);
    const uint32_t w[]={0x48000001,0x4e800020,0x7c0802a6,0x7c0803a6,0x9421fff0};
    for(unsigned i=0;i<5;++i) {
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
        {"compiled_profile_compatibility",compatibility},{"compiled_initial_reset",initial_reset}};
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
