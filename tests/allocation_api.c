#include "homebrew_support.h"
#include "test_alloc.h"

static int alloc_constructor(void) {
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    gc_machine *sentinel=NULL;gc_progress p;
    CHECK(gc_create_homebrew(GC_CONTENT_DOL,original_dol_bytes,396,&sentinel)==GC_OK);
    size_t baseline=gc_test_alloc_outstanding();CHECK(baseline==3);
    for(unsigned f=0;f<2;++f) {
        gc_content_format format=f?GC_CONTENT_ELF:GC_CONTENT_DOL;size_t size;const uint8_t *bytes=fixture_bytes(format,&size);
        for(unsigned index=1;index<=3;++index) {
            gc_machine *out=sentinel;CHECK(gc_test_alloc_fail_at(index));
            CHECK(gc_create_homebrew(format,bytes,size,&out)==GC_OUT_OF_MEMORY && out==sentinel);
            CHECK(gc_test_alloc_attempts()==index && gc_test_alloc_outstanding()==baseline && initial(sentinel)==0);
        }
        gc_machine *out=NULL;CHECK(gc_test_alloc_fail_at(4));
        CHECK(gc_create_homebrew(format,bytes,size,&out)==GC_OK && gc_test_alloc_attempts()==3 && gc_test_alloc_outstanding()==baseline+3);
        gc_destroy(out);CHECK(gc_test_alloc_outstanding()==baseline);
        uint8_t bad[396]={0};out=sentinel;CHECK(gc_test_alloc_fail_at(1));
        CHECK(gc_create_homebrew(format,NULL,size,&out)==GC_INVALID_ARGUMENT && out==sentinel);
        CHECK(gc_create_homebrew(format,bytes,size,NULL)==GC_INVALID_ARGUMENT);
        CHECK(gc_create_homebrew(format,bytes,0,&out)==GC_MALFORMED_CONTENT && out==sentinel);
        CHECK(gc_create_homebrew(format,bytes,(size_t)GC_MAX_CONTENT_SIZE+1,&out)==GC_MALFORMED_CONTENT && out==sentinel);
        CHECK(gc_create_homebrew(format,bad,sizeof(bad),&out)==GC_MALFORMED_CONTENT && out==sentinel);
        CHECK(gc_create_homebrew((gc_content_format)99,bytes,size,&out)==GC_UNSUPPORTED_CONTENT && out==sentinel);
        if(f) {memcpy(bad,bytes,size);bad[4]=2;CHECK(gc_create_homebrew(format,bad,size,&out)==GC_UNSUPPORTED_CONTENT && out==sentinel);}
        CHECK(gc_test_alloc_attempts()==0 && !gc_test_alloc_fail_at(17));
        CHECK(gc_create_homebrew(format,bytes,size,&out)==GC_OUT_OF_MEMORY && out==sentinel && gc_test_alloc_attempts()==1);
        CHECK(gc_test_alloc_outstanding()==baseline);
    }
    const uint8_t loop[]={0x48,0,0,0};gc_machine *s=sentinel;
    CHECK(gc_test_alloc_fail_at(1) && gc_create(loop,4,&s)==GC_OUT_OF_MEMORY && s==sentinel && gc_test_alloc_attempts()==1);
    CHECK(gc_test_alloc_fail_at(0) && gc_create(loop,4,&s)==GC_OK);
    CHECK(gc_test_alloc_fail_at(1) && gc_load(s,loop,4)==GC_OK && gc_reset(s)==GC_OK && gc_advance(s,1,&p)==GC_OK && gc_test_alloc_attempts()==0);
    gc_destroy(s);gc_destroy(sentinel);
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));return 0;
}
static int alloc_replacement(void) {
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    gc_machine *m=NULL,*control=NULL;
    CHECK(gc_create_homebrew(GC_CONTENT_DOL,original_dol_bytes,396,&m)==GC_OK);
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,original_elf_bytes,396,&control)==GC_OK);
    for(unsigned prior=0;prior<2;++prior) for(unsigned state=0;state<4;++state) for(unsigned candidate=0;candidate<2;++candidate) {
        gc_content_format pf=prior?GC_CONTENT_ELF:GC_CONTENT_DOL,cf=candidate?GC_CONTENT_ELF:GC_CONTENT_DOL;
        gc_progress before,expected,p;struct state snapshot;size_t size;const uint8_t *bytes=fixture_bytes(cf,&size);
        CHECK(gc_test_alloc_fail_at(0) && load_state(m,pf,state,&before)==0 && load_state(control,pf,state,&expected)==0);
        CHECK(capture(m,&snapshot)==0);size_t baseline=gc_test_alloc_outstanding();CHECK(baseline==6);
        uint8_t bad[396]={0};CHECK(gc_test_alloc_fail_at(1));
        CHECK(gc_load_homebrew(m,cf,NULL,size)==GC_INVALID_ARGUMENT);
        CHECK(gc_load_homebrew(m,cf,bytes,0)==GC_MALFORMED_CONTENT);
        CHECK(gc_load_homebrew(m,cf,bytes,(size_t)GC_MAX_CONTENT_SIZE+1)==GC_MALFORMED_CONTENT);
        CHECK(gc_load_homebrew(m,cf,bad,sizeof(bad))==GC_MALFORMED_CONTENT);
        CHECK(gc_load_homebrew(m,(gc_content_format)99,bytes,size)==GC_UNSUPPORTED_CONTENT);
        if(candidate) {memcpy(bad,bytes,size);bad[4]=2;CHECK(gc_load_homebrew(m,cf,bad,size)==GC_UNSUPPORTED_CONTENT);}
        CHECK(gc_test_alloc_attempts()==0 && unchanged(m,&snapshot)==0);
        CHECK(gc_load_homebrew(m,cf,bytes,size)==GC_OUT_OF_MEMORY && gc_test_alloc_attempts()==1 && gc_test_alloc_outstanding()==baseline && unchanged(m,&snapshot)==0);
        CHECK(gc_advance(m,1,&p)==GC_OK && gc_advance(control,1,&expected)==GC_OK && p.stop==expected.stop && p.retired==expected.retired && p.pc==expected.pc && p.instruction==expected.instruction);
        if(state) CHECK(p.retired==0 && p.stop==before.stop && p.instruction==before.instruction);
        free(snapshot.memory);CHECK(capture(control,&snapshot)==0 && unchanged(m,&snapshot)==0);free(snapshot.memory);
        CHECK(gc_reset(m)==GC_OK && gc_reset(control)==GC_OK && capture(control,&snapshot)==0 && unchanged(m,&snapshot)==0);free(snapshot.memory);
        CHECK(gc_advance(m,64,&p)==GC_OK && gc_advance(control,64,&expected)==GC_OK && p.stop==expected.stop && p.retired==expected.retired && p.pc==expected.pc && p.instruction==expected.instruction);
        if(!state) CHECK(result(m)==0);
        CHECK(gc_test_alloc_attempts()==1 && gc_test_alloc_outstanding()==baseline);
        uint8_t *owned=malloc(size);CHECK(owned!=NULL);memcpy(owned,bytes,size);
        CHECK(gc_test_alloc_fail_at(2) && gc_load_homebrew(m,cf,owned,size)==GC_OK && gc_test_alloc_attempts()==1);
        memset(owned,0,size);free(owned);
        CHECK(gc_test_alloc_outstanding()==baseline && initial(m)==0 && gc_advance(m,64,&p)==GC_OK && result(m)==0);
        CHECK(gc_reset(m)==GC_OK && initial(m)==0);
    }
    gc_destroy(control);gc_destroy(m);CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));return 0;
}
static int alloc_reset_inspection(void) {
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    for(unsigned f=0;f<2;++f) {
        gc_content_format format=f?GC_CONTENT_ELF:GC_CONTENT_DOL;size_t size;const uint8_t *bytes=fixture_bytes(format,&size);
        gc_machine *m=NULL;gc_progress p;gc_registers r;gc_profile_info profile;uint32_t caps;uint8_t word[4];
        CHECK(gc_create_homebrew(format,bytes,size,&m)==GC_OK && gc_test_alloc_outstanding()==3);
        CHECK(gc_test_alloc_fail_at(1));
        for(unsigned repeat=0;repeat<3;++repeat) {
            CHECK(gc_reset(m)==GC_OK && initial(m)==0);
            CHECK(gc_read_registers(m,&r)==GC_OK && gc_read_memory(m,DATA,word,4)==GC_OK && word[3]==6);
            CHECK(gc_query_profile(m,&profile)==GC_OK && profile.id==GC_PROFILE_HOMEBREW && gc_query_capabilities(m,&caps)==GC_OK && caps==1543);
            CHECK(gc_require_capabilities(m,caps)==GC_OK && gc_require_capabilities(m,GC_CAP_BOOT)==GC_UNSUPPORTED_CAPABILITY);
            CHECK(gc_advance(m,64,&p)==GC_OK && result(m)==0 && gc_test_alloc_attempts()==0);
        }
        struct state before;CHECK(capture(m,&before)==0);
        CHECK(gc_load_homebrew(m,format,bytes,size)==GC_OUT_OF_MEMORY && gc_test_alloc_attempts()==1 && unchanged(m,&before)==0);free(before.memory);
        CHECK(gc_test_alloc_fail_at(0));bytes=fixture_bytes(f?GC_CONTENT_DOL:GC_CONTENT_ELF,&size);
        CHECK(gc_load_homebrew(m,f?GC_CONTENT_DOL:GC_CONTENT_ELF,bytes,size)==GC_OK && initial(m)==0);
        gc_destroy(m);CHECK(gc_test_alloc_outstanding()==0);
    }
    CHECK(gc_test_alloc_fail_at(0));return 0;
}
static int alloc_isolation(void) {
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    gc_machine *a=NULL,*b=NULL,*s=NULL;gc_progress p;struct state state;const uint8_t loop[]={0x48,0,0,0};
    CHECK(gc_create_homebrew(GC_CONTENT_DOL,original_dol_bytes,396,&a)==GC_OK);
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,original_elf_bytes,396,&b)==GC_OK && gc_create(loop,4,&s)==GC_OK);
    CHECK(gc_test_alloc_outstanding()==7 && gc_advance(b,9,&p)==GC_OK && capture(b,&state)==0);
    CHECK(gc_test_alloc_fail_at(1) && gc_load_homebrew(a,GC_CONTENT_ELF,original_elf_bytes,396)==GC_OUT_OF_MEMORY && gc_test_alloc_attempts()==1);
    CHECK(unchanged(b,&state)==0 && gc_reset(a)==GC_OK);free(state.memory);gc_destroy(a);
    CHECK(gc_test_alloc_outstanding()==4 && gc_advance(b,55,&p)==GC_OK && result(b)==0);
    CHECK(gc_advance(s,4096,&p)==GC_OK && p.retired==4096 && p.stop==GC_BUDGET_EXHAUSTED && p.pc==GC_RAM_BASE);
    CHECK(gc_test_alloc_fail_at(0) && gc_load_homebrew(b,GC_CONTENT_DOL,original_dol_bytes,396)==GC_OK && gc_reset(b)==GC_OK && initial(b)==0);
    gc_destroy(b);gc_destroy(s);CHECK(gc_test_alloc_outstanding()==0);return 0;
}
int main(void) {
    struct test {const char *name;int (*run)(void);} tests[]={
        {"alloc_constructor",alloc_constructor},{"alloc_replacement",alloc_replacement},
        {"alloc_reset_inspection",alloc_reset_inspection},{"alloc_isolation",alloc_isolation}};
#ifdef NDEBUG
    const char *ndebug="true";
#else
    const char *ndebug="false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[",ndebug);int failed=0;
    for(size_t i=0;i<sizeof(tests)/sizeof(tests[0]);++i) {
        active=tests[i].name;checks=0;int rc=tests[i].run();if(rc || !checks) failed=1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}",i?",":"",active,checks,rc?"failed":"passed");
    }
    puts("]}");return failed;
}
