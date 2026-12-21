#include "homebrew_support.h"
#include "test_alloc.h"
#include "test_ai.h"
#include "test_int.h"
#include "test_si.h"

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
/* Cases for the windowed profile homebrew-vi-1 and the options constructor.
 *
 * Programs are hand-assembled words in an in-test DOL image (header 256 bytes, one text section at
 * VI_ENTRY), made through the options constructor; the encoders follow the PowerPC field layouts
 * and are private to this file. The private seam functions come from test_alloc.h and exist only
 * in this variant. Ticks are model ticks of retired work, never hardware cycles. */
#define VI_ENTRY UINT32_C(0x80003100)
#define VI_W_D(op,rt,ra,imm) (((uint32_t)(op)<<26)|((uint32_t)(rt)<<21)|((uint32_t)(ra)<<16)|((uint32_t)(imm)&UINT32_C(0xffff)))
#define VI_LIS(rt,imm) VI_W_D(15,rt,0,imm)
#define VI_ORI(ra,rs,imm) VI_W_D(24,rs,ra,imm)
#define VI_ADDI(rt,ra,imm) VI_W_D(14,rt,ra,imm)
#define VI_LHZ(rt,ra,d) VI_W_D(40,rt,ra,d)
#define VI_STH(rs,ra,d) VI_W_D(44,rs,ra,d)
#define VI_STW(rs,ra,d) VI_W_D(36,rs,ra,d)
#define VI_X31(xo,rt,ra,rb) ((UINT32_C(31)<<26)|((uint32_t)(rt)<<21)|((uint32_t)(ra)<<16)|((uint32_t)(rb)<<11)|((uint32_t)(xo)<<1))
#define VI_XFX(xo,rt,spr) ((UINT32_C(31)<<26)|((uint32_t)(rt)<<21)|(((uint32_t)(spr)&31u)<<16)|(((uint32_t)(spr)>>5)<<11)|((uint32_t)(xo)<<1))
#define VI_MFSPR(rt,spr) VI_XFX(339,rt,spr)
#define VI_MFTB(rt,tbr) VI_XFX(371,rt,tbr)
#define VI_CMPLW(ra,rb) VI_X31(32,0,ra,rb)
#define VI_BNE(disp) ((UINT32_C(16)<<26)|(UINT32_C(4)<<21)|(UINT32_C(2)<<16)|((uint32_t)(disp)&UINT32_C(0xfffc)))
#define VI_B(disp) ((UINT32_C(18)<<26)|((uint32_t)(disp)&UINT32_C(0x03fffffc)))
#define VI_NOP VI_ORI(0,0,0)
#define VI_COUNT(array) (sizeof(array)/sizeof((array)[0]))
/* The time base is the model ticks over 12, so 12 x 0xFFFFFFFE ticks read TBL 0xFFFFFFFE and TBU 0.
 * The expected values in this file are hand-checked from that anchor, 3 ticks per retired instruction and
 * the divisor 12; unlike the tagged literals of tests/time_mmio_api.c they have no script derivation. */
#define VI_WRAP_TICKS UINT64_C(51539607528)
_Static_assert(VI_WRAP_TICKS==12u*UINT64_C(0xFFFFFFFE),"time base wrap anchor");

static size_t vi_program(const uint32_t *words,size_t count,uint8_t *bytes,size_t capacity) {
    if(!count || 256+4*count>capacity) return 0;
    memset(bytes,0,256);
    for(size_t i=0;i<count;++i) put32(bytes+256+4*i,words[i]);
    put32(bytes,256);put32(bytes+0x48,VI_ENTRY);put32(bytes+0x90,(uint32_t)(4*count));put32(bytes+0xe0,VI_ENTRY);
    return 256+4*count;
}
static gc_status ex_create(gc_profile_id profile,gc_content_format format,const uint8_t *bytes,size_t size,gc_machine **out) {
    const gc_create_options options={sizeof(options),0,profile,format};
    return gc_create_homebrew_ex(&options,bytes,size,out);
}
static uint32_t vi_word(const uint8_t *p) {
    return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|(uint32_t)p[3];
}
/* Model clock through the public reader; the caller's struct_size is set first. */
static int guest_time(const gc_machine *m,uint64_t *ticks,uint64_t *timebase) {
    gc_guest_time t;memset(&t,0,sizeof(t));t.struct_size=sizeof(t);
    CHECK(gc_read_guest_time(m,&t)==GC_OK && t.struct_size==sizeof(t) && t.ticks_per_second==UINT32_C(486000000));
    CHECK(t.ticks_per_retired==3u && t.model_version==1u);
    *ticks=t.ticks;*timebase=t.timebase;return 0;
}
static int homebrew_info(gc_machine *m,gc_profile_id id,const char *name,uint32_t caps) {
    gc_profile_info info;uint32_t got;
    CHECK(gc_query_profile(m,&info)==GC_OK && info.id==id && info.ram_base==UINT32_C(0x80000000) && info.ram_size==UINT32_C(0x1800000));
    CHECK(strcmp(info.name,name)==0);
    CHECK(gc_query_capabilities(m,&got)==GC_OK && got==caps);
    return 0;
}

static int audio_read_refused(const gc_machine *m, gc_audio_cursor cursor, uint32_t size, gc_status expected);
static int audio_query_refused(const gc_machine *m, uint32_t size, gc_status expected);
static int audio_constructor(void);
static int no_audio_capability(gc_machine *m) {
    CHECK(audio_query_refused(m,1,GC_UNSUPPORTED_CAPABILITY)==0);
    CHECK(audio_read_refused(m,(gc_audio_cursor){1,0},1,GC_UNSUPPORTED_CAPABILITY)==0);
    CHECK(!gc_test_audio_set_generation(m,1) && !gc_test_audio_flip_oldest_sample(m) &&
          gc_test_audio_ring_hash(m)==0);
    return 0;
}
static int alloc_ex_constructor(void) {
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    const uint8_t loop[]={0x48,0,0,0};
    gc_machine *synthetic=NULL;
    CHECK(gc_test_alloc_fail_at(2) && gc_create(loop,sizeof(loop),&synthetic)==GC_OK &&
          gc_test_alloc_attempts()==1 && gc_test_alloc_outstanding()==1);
    gc_machine *synthetic_out=synthetic;
    CHECK(gc_test_alloc_fail_at(1) && gc_create(loop,sizeof(loop),&synthetic_out)==GC_OUT_OF_MEMORY &&
          synthetic_out==synthetic && gc_test_alloc_attempts()==1 && gc_test_alloc_outstanding()==1);
    CHECK(no_audio_capability(synthetic)==0);
    gc_destroy(synthetic);
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    static const struct {
        gc_profile_id profile;
        const char *name;
        uint32_t caps;
        unsigned owned;
    } profiles[]={
        {GC_PROFILE_HOMEBREW,"homebrew-flat-mem1-1",1543u,3},
        {GC_PROFILE_HOMEBREW_VI,"homebrew-vi-1",7719u,4},
        {GC_PROFILE_HOMEBREW_SI,"homebrew-si-1",7735u,4},
        {GC_PROFILE_HOMEBREW_INT,"homebrew-int-1",15927u,4}
    };
    for(size_t pi=0;pi<VI_COUNT(profiles);++pi) {
        const gc_profile_id profile=profiles[pi].profile;
        const uint32_t caps=profiles[pi].caps;
        const char *name=profiles[pi].name;
        const unsigned attempts=profiles[pi].owned;
        gc_machine *sentinel=NULL;struct state before;
        CHECK(ex_create(profile,GC_CONTENT_DOL,original_dol_bytes,396,&sentinel)==GC_OK &&
              homebrew_info(sentinel,profile,name,caps)==0 && no_audio_capability(sentinel)==0);
        /* Each profile owns payload, machine and RAM. Video-capable profiles also own the latch. */
        size_t baseline=gc_test_alloc_outstanding();CHECK(baseline==attempts && capture(sentinel,&before)==0);
        for(unsigned f=0;f<2;++f) {
            gc_content_format format=f?GC_CONTENT_ELF:GC_CONTENT_DOL;size_t size;const uint8_t *bytes=fixture_bytes(format,&size);
            for(unsigned index=1;index<=attempts;++index) {
                gc_machine *out=sentinel;CHECK(gc_test_alloc_fail_at(index));
                CHECK(ex_create(profile,format,bytes,size,&out)==GC_OUT_OF_MEMORY && out==sentinel);
                CHECK(gc_test_alloc_attempts()==index && gc_test_alloc_outstanding()==baseline && unchanged(sentinel,&before)==0);
            }
            gc_machine *out=NULL;CHECK(gc_test_alloc_fail_at(attempts+1));
            CHECK(ex_create(profile,format,bytes,size,&out)==GC_OK && gc_test_alloc_attempts()==attempts && gc_test_alloc_outstanding()==baseline+attempts);
            CHECK(homebrew_info(out,profile,name,caps)==0 && no_audio_capability(out)==0);
            gc_destroy(out);CHECK(gc_test_alloc_outstanding()==baseline);
            /* Argument errors are found before the first allocation attempt, with failure at attempt 1 armed. */
            const gc_create_options good={sizeof(good),0,profile,format};
            gc_create_options bad_size=good,bad_flags=good,bad_synthetic=good,bad_range=good;
            bad_size.struct_size=sizeof(good)-1;bad_flags.flags=1;bad_synthetic.profile=GC_PROFILE_SYNTHETIC;bad_range.profile=(gc_profile_id)99;
            uint8_t zero[396]={0};out=sentinel;CHECK(gc_test_alloc_fail_at(1));
            CHECK(gc_create_homebrew_ex(NULL,bytes,size,&out)==GC_INVALID_ARGUMENT && out==sentinel);
            CHECK(gc_create_homebrew_ex(&bad_size,bytes,size,&out)==GC_INVALID_ARGUMENT && out==sentinel);
            CHECK(gc_create_homebrew_ex(&bad_flags,bytes,size,&out)==GC_INVALID_ARGUMENT && out==sentinel);
            CHECK(gc_create_homebrew_ex(&bad_synthetic,bytes,size,&out)==GC_INVALID_ARGUMENT && out==sentinel);
            CHECK(gc_create_homebrew_ex(&bad_range,bytes,size,&out)==GC_INVALID_ARGUMENT && out==sentinel);
            CHECK(gc_create_homebrew_ex(&good,bytes,size,NULL)==GC_INVALID_ARGUMENT);
            CHECK(gc_create_homebrew_ex(&good,NULL,size,&out)==GC_INVALID_ARGUMENT && out==sentinel);
            CHECK(gc_create_homebrew_ex(&good,bytes,0,&out)==GC_MALFORMED_CONTENT && out==sentinel);
            CHECK(gc_create_homebrew_ex(&good,zero,sizeof(zero),&out)==GC_MALFORMED_CONTENT && out==sentinel);
            CHECK(gc_test_alloc_attempts()==0 && !gc_test_alloc_fail_at(17));
            CHECK(ex_create(profile,format,bytes,size,&out)==GC_OUT_OF_MEMORY && out==sentinel && gc_test_alloc_attempts()==1);
            CHECK(gc_test_alloc_outstanding()==baseline && unchanged(sentinel,&before)==0);
        }
        free(before.memory);gc_destroy(sentinel);CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    }
    /* homebrew-cpu-1: payload, machine, RAM, latch, audio and GX; it has audio, so it is not a row above. */
    {
        const uint32_t caps=65143u;
        gc_machine *sentinel=NULL;struct state before;
        CHECK(ex_create(GC_PROFILE_HOMEBREW_CPU,GC_CONTENT_DOL,original_dol_bytes,396,&sentinel)==GC_OK &&
              homebrew_info(sentinel,GC_PROFILE_HOMEBREW_CPU,"homebrew-cpu-1",caps)==0);
        const size_t baseline=gc_test_alloc_outstanding();CHECK(baseline==6 && capture(sentinel,&before)==0);
        for(unsigned f=0;f<2;++f) {
            gc_content_format format=f?GC_CONTENT_ELF:GC_CONTENT_DOL;size_t size;const uint8_t *bytes=fixture_bytes(format,&size);
            for(unsigned index=1;index<=6;++index) {
                gc_machine *out=sentinel;CHECK(gc_test_alloc_fail_at(index));
                CHECK(ex_create(GC_PROFILE_HOMEBREW_CPU,format,bytes,size,&out)==GC_OUT_OF_MEMORY && out==sentinel);
                CHECK(gc_test_alloc_attempts()==index && gc_test_alloc_outstanding()==baseline && unchanged(sentinel,&before)==0);
            }
            gc_machine *out=NULL;CHECK(gc_test_alloc_fail_at(7));
            CHECK(ex_create(GC_PROFILE_HOMEBREW_CPU,format,bytes,size,&out)==GC_OK && gc_test_alloc_attempts()==6 &&
                  gc_test_alloc_outstanding()==baseline+6);
            CHECK(homebrew_info(out,GC_PROFILE_HOMEBREW_CPU,"homebrew-cpu-1",caps)==0);
            gc_destroy(out);CHECK(gc_test_alloc_outstanding()==baseline);
        }
        free(before.memory);gc_destroy(sentinel);CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    }
    /* homebrew-fpu-1: payload, machine, RAM, latch, audio and GX; the floating-point state is embedded, so it
     * adds no allocation. */
    {
        const uint32_t caps=130679u;
        gc_machine *sentinel=NULL;struct state before;
        CHECK(ex_create(GC_PROFILE_HOMEBREW_FPU,GC_CONTENT_DOL,original_dol_bytes,396,&sentinel)==GC_OK &&
              homebrew_info(sentinel,GC_PROFILE_HOMEBREW_FPU,"homebrew-fpu-1",caps)==0);
        const size_t baseline=gc_test_alloc_outstanding();CHECK(baseline==6 && capture(sentinel,&before)==0);
        for(unsigned f=0;f<2;++f) {
            gc_content_format format=f?GC_CONTENT_ELF:GC_CONTENT_DOL;size_t size;const uint8_t *bytes=fixture_bytes(format,&size);
            for(unsigned index=1;index<=6;++index) {
                gc_machine *out=sentinel;CHECK(gc_test_alloc_fail_at(index));
                CHECK(ex_create(GC_PROFILE_HOMEBREW_FPU,format,bytes,size,&out)==GC_OUT_OF_MEMORY && out==sentinel);
                CHECK(gc_test_alloc_attempts()==index && gc_test_alloc_outstanding()==baseline && unchanged(sentinel,&before)==0);
            }
            gc_machine *out=NULL;CHECK(gc_test_alloc_fail_at(7));
            CHECK(ex_create(GC_PROFILE_HOMEBREW_FPU,format,bytes,size,&out)==GC_OK && gc_test_alloc_attempts()==6 &&
                  gc_test_alloc_outstanding()==baseline+6);
            CHECK(homebrew_info(out,GC_PROFILE_HOMEBREW_FPU,"homebrew-fpu-1",caps)==0);
            gc_destroy(out);CHECK(gc_test_alloc_outstanding()==baseline);
        }
        free(before.memory);gc_destroy(sentinel);CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    }
    return audio_constructor();
}
/* Run a fresh idle machine in full calls until its first field end (2,702,700 retired instructions)
 * has passed; the display is disabled at reset, so the latch is a zero-size blank. */
static int vi_first_field(gc_machine *v) {
    gc_progress p;uint64_t total=0;
    for(unsigned guard=0;total<UINT64_C(2702700) && guard<1000;++guard) {
        CHECK(gc_advance(v,4096,&p)==GC_OK && p.retired==4096);total+=p.retired;
    }
    CHECK(total>=UINT64_C(2702700));return 0;
}
/* Video steps of alloc_ex_lifecycle (a helper, not a case: the inventory stays unchanged). The latch
 * buffer is the only video allocation: the frame API, reset and the latching advance never attempt one;
 * a failed replacement keeps the frame and serial; reset and a successful replacement make the next
 * query report no frame. */
static int video_lifecycle_steps(void) {
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    const uint32_t idle[]={VI_B(0)};uint8_t image[512];
    const size_t size=vi_program(idle,VI_COUNT(idle),image,sizeof(image));CHECK(size);
    gc_machine *v=NULL;gc_video_info info;
    CHECK(ex_create(GC_PROFILE_HOMEBREW_VI,GC_CONTENT_DOL,image,size,&v)==GC_OK);
    const size_t baseline=gc_test_alloc_outstanding();CHECK(baseline==4);
    CHECK(gc_test_alloc_fail_at(1)); /* any allocation attempt from here on would fail and be counted */
    memset(&info,0,sizeof(info));info.struct_size=sizeof(info);
    CHECK(gc_query_video(v,&info)==GC_NO_FRAME && gc_read_video(v,&info,NULL,0)==GC_NO_FRAME);
    CHECK(vi_first_field(v)==0);
    CHECK(gc_query_video(v,&info)==GC_OK && info.flags==GC_VIDEO_BLANK && info.format==GC_VIDEO_YUYV422);
    CHECK(info.width==0 && info.height==0 && info.stride_bytes==0 && info.required_bytes==0);
    CHECK(info.parity==0 && info.field_serial==1 && info.latch_tick==UINT64_C(8108100));
    memset(&info,0,sizeof(info));info.struct_size=sizeof(info);
    CHECK(gc_read_video(v,&info,NULL,0)==GC_OK && info.flags==GC_VIDEO_BLANK && info.field_serial==1);
    CHECK(gc_test_alloc_attempts()==0 && gc_test_alloc_outstanding()==baseline);
    /* A failed replacement (the payload allocation, attempt 1) keeps the latched frame and serial. */
    CHECK(gc_load_homebrew(v,GC_CONTENT_DOL,image,size)==GC_OUT_OF_MEMORY && gc_test_alloc_attempts()==1);
    CHECK(gc_test_alloc_outstanding()==baseline);
    memset(&info,0,sizeof(info));info.struct_size=sizeof(info);
    CHECK(gc_query_video(v,&info)==GC_OK && info.flags==GC_VIDEO_BLANK && info.field_serial==1 && info.latch_tick==UINT64_C(8108100));
    /* A successful replacement clears only the valid flag; the next field end latches serial 1 again. */
    CHECK(gc_test_alloc_fail_at(0) && gc_load_homebrew(v,GC_CONTENT_DOL,image,size)==GC_OK && gc_test_alloc_outstanding()==baseline);
    memset(&info,0,sizeof(info));info.struct_size=sizeof(info);
    CHECK(gc_query_video(v,&info)==GC_NO_FRAME);
    CHECK(gc_test_alloc_fail_at(1) && vi_first_field(v)==0);
    CHECK(gc_query_video(v,&info)==GC_OK && info.field_serial==1 && gc_test_alloc_attempts()==0);
    /* Reset likewise, and it allocates nothing. */
    CHECK(gc_reset(v)==GC_OK && gc_test_alloc_attempts()==0);
    memset(&info,0,sizeof(info));info.struct_size=sizeof(info);
    CHECK(gc_query_video(v,&info)==GC_NO_FRAME && gc_read_video(v,&info,NULL,0)==GC_NO_FRAME);
    CHECK(gc_test_alloc_attempts()==0 && gc_test_alloc_outstanding()==baseline);
    gc_destroy(v);CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    return 0;
}

/* Enable one aligned PCM block, then program an out-of-range start for its reload.
 * The guest writes a RAM marker and stops after the second block (invalid silence).
 * The enable store starts at tick 15, so the first block is due at 15 + 80,928. */
enum { AUDIO_FIRST_BLOCK_RETIRED = 26981, AUDIO_STOP_RETIRED = 60014 };
#define AUDIO_PCM_ADDRESS UINT32_C(0x80003200)
#define AUDIO_MARKER_ADDRESS UINT32_C(0x80003300)
#define AUDIO_STOP_PC (VI_ENTRY + 17u * 4u)
static const uint32_t audio_guest[] = {
    VI_LIS(3,0xcc00), VI_ORI(3,3,0x5000),
    VI_ADDI(4,0,0x3200), VI_STH(4,3,50), VI_ADDI(4,0,0x8001), VI_STH(4,3,54),
    VI_ADDI(4,0,0x180), VI_STH(4,3,48), VI_ADDI(4,0,0x14), VI_STH(4,3,10),
    VI_LIS(5,0x8000), VI_ADDI(6,0,9), VI_STW(6,5,0x3300),
    VI_ADDI(7,0,20000), VI_ADDI(7,7,-1), VI_W_D(11,0,7,0), VI_BNE(-8), 0,
    [64] = UINT32_C(0x80004080), UINT32_C(0x81004081), UINT32_C(0x82004082), UINT32_C(0x83004083),
    UINT32_C(0x84004084), UINT32_C(0x85004085), UINT32_C(0x86004086), UINT32_C(0x87004087)
};
static const int16_t audio_pcm[] = {
    -32768,16512, -32512,16513, -32256,16514, -32000,16515,
    -31744,16516, -31488,16517, -31232,16518, -30976,16519
};
static int clock_audio(gc_machine *m, uint32_t retired) {
    while (retired) {
        const uint32_t budget = retired < GC_MAX_BUDGET ? retired : GC_MAX_BUDGET;
        gc_progress p;
        CHECK(gc_advance(m,budget,&p)==GC_OK && p.retired==budget && p.stop==GC_BUDGET_EXHAUSTED);
        retired -= budget;
    }
    return 0;
}
static int audio_stopped(gc_machine *m) {
    gc_progress p;
    CHECK(gc_advance(m,1,&p)==GC_OK && p.stop==GC_UNSUPPORTED && p.retired==0 &&
          p.pc==AUDIO_STOP_PC && p.instruction==0);
    return 0;
}
static int produce_audio(gc_machine *m) {
    uint8_t marker[4];
    CHECK(clock_audio(m,AUDIO_STOP_RETIRED)==0 && audio_stopped(m)==0);
    CHECK(gc_read_memory(m,AUDIO_MARKER_ADDRESS,marker,sizeof(marker))==GC_OK && vi_word(marker)==9);
    return 0;
}
struct audio_guest_state {
    uint64_t ticks, timebase, int_hash, si_hash;
    uint64_t ai_anchor, ai_events, captures, dma_current, dma_refusals, dma_due;
    uint32_t ai_count, ai_compare, ai_control, dma_remaining, dma_status;
    uint8_t pcm[32];
    gc_interrupt_state pi;
    gc_control_registers control;
    gc_count_registers count;
};
static int observe_audio_guest(const gc_machine *m, struct audio_guest_state *s) {
    uint64_t slices;
    CHECK(guest_time(m,&s->ticks,&s->timebase)==0);
    s->int_hash=gc_test_int_state_hash(m);
    s->si_hash=gc_test_si_state_hash(m);
    CHECK(s->int_hash!=0 && s->si_hash!=0);
    CHECK(gc_test_ai_snapshot(m,&s->ai_count,&s->ai_compare,&s->ai_control,&s->ai_anchor,&s->ai_events,&slices));
    CHECK(gc_test_ai_pcm(m,s->pcm,&s->captures));
    CHECK(gc_test_ai_dma_snapshot(m,&s->dma_current,&s->dma_remaining,&s->dma_status,&s->dma_refusals,&s->dma_due));
    s->pi.struct_size=sizeof(s->pi);
    CHECK(gc_read_interrupt_state(m,&s->pi)==GC_OK);
    CHECK(gc_read_control_registers(m,&s->control)==GC_OK && gc_read_count_registers(m,&s->count)==GC_OK);
    return 0;
}
struct audio_output {
    gc_audio_info window;
    gc_audio_read_info blocks[2];
    int16_t samples[2][18];
    uint64_t fingerprint;
};
static int observe_audio_output(const gc_machine *m, struct audio_output *s) {
    memset(s,0,sizeof(*s));
    s->window.struct_size=sizeof(s->window);
    CHECK(gc_query_audio(m,&s->window)==GC_OK && s->window.capacity_frames==16384);
    for (unsigned i=0;i<2;++i) {
        s->blocks[i].struct_size=sizeof(s->blocks[i]);
        s->samples[i][16]=12345;
        s->samples[i][17]=-12345;
        const gc_audio_cursor cursor={s->window.generation,8u*i};
        CHECK(gc_read_audio(m,cursor,&s->blocks[i],s->samples[i],9)==GC_OK);
        CHECK(s->samples[i][16]==12345 && s->samples[i][17]==-12345);
    }
    s->fingerprint=gc_test_audio_ring_hash(m);
    return 0;
}
static int audio_output_expected(const struct audio_output *s, uint64_t generation) {
    const gc_audio_info window={sizeof(window),16384,generation,0,16,1};
    const gc_audio_read_info pcm={sizeof(pcm),8,GC_AUDIO_SOURCE_PCM,486000000,10116,0,0,10131,8,0};
    const gc_audio_read_info invalid={sizeof(invalid),8,GC_AUDIO_SOURCE_INVALID,486000000,10116,0,8,91059,16,0};
    const int16_t silence[16]={0};
    CHECK(memcmp(&s->window,&window,sizeof(window))==0);
    CHECK(memcmp(&s->blocks[0],&pcm,sizeof(pcm))==0 && memcmp(&s->blocks[1],&invalid,sizeof(invalid))==0);
    CHECK(memcmp(s->samples[0],audio_pcm,sizeof(audio_pcm))==0);
    CHECK(memcmp(s->samples[1],silence,sizeof(silence))==0);
    return 0;
}
static int audio_read_refused(const gc_machine *m, gc_audio_cursor cursor, uint32_t size,
                              gc_status expected) {
    gc_audio_read_info info, before;
    int16_t samples[20], original[20];
    memset(&info,0xa5,sizeof(info)); info.struct_size=size;
    memcpy(&before,&info,sizeof(info));
    memset(samples,0x5a,sizeof(samples)); memcpy(original,samples,sizeof(samples));
    CHECK(gc_read_audio(m,cursor,&info,samples+2,8)==expected);
    CHECK(memcmp(&info,&before,sizeof(info))==0 && memcmp(samples,original,sizeof(samples))==0);
    return 0;
}
static int audio_query_refused(const gc_machine *m, uint32_t size, gc_status expected) {
    gc_audio_info info, before;
    memset(&info,0xa5,sizeof(info)); info.struct_size=size;
    memcpy(&before,&info,sizeof(info));
    CHECK(gc_query_audio(m,&info)==expected && memcmp(&info,&before,sizeof(info))==0);
    return 0;
}
static int audio_reader_arguments(gc_machine *m, gc_audio_cursor cursor) {
    gc_audio_read_info info, before;
    int16_t samples[2]={12345,-12345};
    CHECK(audio_read_refused(NULL,cursor,sizeof(info),GC_INVALID_ARGUMENT)==0);
    CHECK(gc_read_audio(m,cursor,NULL,samples,1)==GC_INVALID_ARGUMENT &&
          samples[0]==12345 && samples[1]==-12345);
    CHECK(audio_read_refused(m,cursor,sizeof(info)-1,GC_INVALID_ARGUMENT)==0);
    CHECK(audio_read_refused(m,cursor,sizeof(info)+1,GC_INVALID_ARGUMENT)==0);
    CHECK(audio_read_refused(m,(gc_audio_cursor){cursor.generation-1,0},sizeof(info),GC_INVALID_ARGUMENT)==0);
    CHECK(audio_read_refused(m,(gc_audio_cursor){cursor.generation+1,0},sizeof(info),GC_INVALID_ARGUMENT)==0);
    CHECK(audio_read_refused(m,(gc_audio_cursor){cursor.generation,17},sizeof(info),GC_INVALID_ARGUMENT)==0);
    CHECK(audio_query_refused(NULL,sizeof(gc_audio_info),GC_INVALID_ARGUMENT)==0);
    CHECK(gc_query_audio(m,NULL)==GC_INVALID_ARGUMENT);
    CHECK(audio_query_refused(m,sizeof(gc_audio_info)-1,GC_INVALID_ARGUMENT)==0);
    CHECK(audio_query_refused(m,sizeof(gc_audio_info)+1,GC_INVALID_ARGUMENT)==0);
    memset(&info,0xa5,sizeof(info)); info.struct_size=sizeof(info);
    memcpy(&before,&info,sizeof(info));
    CHECK(gc_read_audio(m,cursor,&info,NULL,1)==GC_INVALID_ARGUMENT && memcmp(&info,&before,sizeof(info))==0);
    cursor.serial=3;
    const gc_audio_read_info empty={.struct_size=sizeof(empty),.next_serial=3};
    CHECK(gc_read_audio(m,cursor,&info,NULL,0)==GC_OK && memcmp(&info,&empty,sizeof(info))==0);
    return 0;
}
static int audio_reset_image(const gc_machine *m, uint64_t generation, uint32_t entry, uint32_t instruction) {
    gc_audio_info info={.struct_size=sizeof(info)};
    const gc_audio_info empty={sizeof(empty),16384,generation,0,0,0};
    gc_registers registers;
    uint8_t word[4];
    uint64_t ticks, timebase;
    CHECK(gc_query_audio(m,&info)==GC_OK && memcmp(&info,&empty,sizeof(info))==0);
    CHECK(gc_read_registers(m,&registers)==GC_OK && registers.pc==entry && registers.cr==0);
    for (unsigned i=0;i<32;++i) CHECK(registers.gpr[i]==0);
    CHECK(gc_read_memory(m,entry,word,sizeof(word))==GC_OK && vi_word(word)==instruction);
    CHECK(gc_read_memory(m,AUDIO_MARKER_ADDRESS,word,sizeof(word))==GC_OK && vi_word(word)==0);
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==0 && timebase==0);
    return 0;
}
static int audio_owned_reset_image(const gc_machine *m, uint64_t generation) {
    uint8_t word[4];
    CHECK(audio_reset_image(m,generation,VI_ENTRY,audio_guest[0])==0);
    CHECK(gc_read_memory(m,AUDIO_PCM_ADDRESS,word,sizeof(word))==GC_OK && vi_word(word)==audio_guest[64]);
    return 0;
}
static int audio_guest_unchanged(gc_machine *m, const struct state *ram, const struct audio_guest_state *before) {
    struct audio_guest_state now;
    CHECK(unchanged(m,ram)==0 && audio_stopped(m)==0 && observe_audio_guest(m,&now)==0);
    CHECK(now.ticks==before->ticks && now.timebase==before->timebase);
    CHECK(now.int_hash==before->int_hash && now.si_hash==before->si_hash);
    CHECK(now.ai_anchor==before->ai_anchor && now.ai_events==before->ai_events && now.captures==before->captures);
    CHECK(now.ai_count==before->ai_count && now.ai_compare==before->ai_compare && now.ai_control==before->ai_control);
    CHECK(now.dma_current==before->dma_current && now.dma_refusals==before->dma_refusals && now.dma_due==before->dma_due);
    CHECK(now.dma_remaining==before->dma_remaining && now.dma_status==before->dma_status);
    CHECK(memcmp(now.pcm,before->pcm,sizeof(now.pcm))==0 && memcmp(&now.pi,&before->pi,sizeof(now.pi))==0);
    CHECK(now.control.lr==before->control.lr && now.count.ctr==before->count.ctr);
    return 0;
}
static int audio_unchanged(gc_machine *m, const struct state *ram,
                           const struct audio_guest_state *guest, const struct audio_output *output) {
    struct audio_output now_output;
    CHECK(audio_guest_unchanged(m,ram,guest)==0);
    CHECK(observe_audio_output(m,&now_output)==0);
    CHECK(memcmp(&now_output.window,&output->window,sizeof(now_output.window))==0 &&
          memcmp(now_output.blocks,output->blocks,sizeof(now_output.blocks))==0 &&
          memcmp(now_output.samples,output->samples,sizeof(now_output.samples))==0 &&
          now_output.fingerprint==output->fingerprint);
    return 0;
}
static int audio_constructor_steps(gc_machine *peer, struct state *ram) {
    const size_t baseline=5;
    struct audio_guest_state guest;
    struct audio_output output;
    CHECK(gc_test_alloc_attempts()==baseline && gc_test_alloc_outstanding()==baseline);
    CHECK(produce_audio(peer)==0 && capture(peer,ram)==0 && observe_audio_guest(peer,&guest)==0);
    CHECK(observe_audio_output(peer,&output)==0 && audio_output_expected(&output,1)==0);
    /* Payload, machine, RAM, VI latch, audio ring. Each failed attempt must unwind only the candidate. */
    const gc_content_format formats[]={GC_CONTENT_DOL,GC_CONTENT_ELF};
    for (unsigned i=0;i<VI_COUNT(formats);++i) {
        size_t size;
        const uint8_t *bytes=fixture_bytes(formats[i],&size);
        for (unsigned site=1;site<=baseline;++site) {
            gc_machine *out=peer;
            CHECK(gc_test_alloc_fail_at(site));
            CHECK(ex_create(GC_PROFILE_HOMEBREW_AUDIO,formats[i],bytes,size,&out)==GC_OUT_OF_MEMORY && out==peer);
            CHECK(gc_test_alloc_attempts()==site && gc_test_alloc_outstanding()==baseline);
            CHECK(audio_unchanged(peer,ram,&guest,&output)==0);
        }
        gc_machine *out=NULL;
        CHECK(gc_test_alloc_fail_at(6) && ex_create(GC_PROFILE_HOMEBREW_AUDIO,formats[i],bytes,size,&out)==GC_OK);
        CHECK(gc_test_alloc_attempts()==5 && gc_test_alloc_outstanding()==baseline+5);
        CHECK(homebrew_info(out,GC_PROFILE_HOMEBREW_AUDIO,"homebrew-audio-1",15991u)==0);
        CHECK(audio_reset_image(out,1,ENTRY,vi_word(bytes+260))==0 && !gc_test_audio_flip_oldest_sample(out));
        CHECK(audio_unchanged(peer,ram,&guest,&output)==0);
        gc_destroy(out);
        CHECK(gc_test_alloc_outstanding()==baseline && audio_unchanged(peer,ram,&guest,&output)==0);
    }
    return 0;
}
static int audio_constructor(void) {
    uint8_t image[256+sizeof(audio_guest)];
    const size_t image_size=vi_program(audio_guest,VI_COUNT(audio_guest),image,sizeof(image));
    gc_machine *peer=NULL;
    CHECK(image_size && ex_create(GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_DOL,image,image_size,&peer)==GC_OK);
    struct state ram={0};
    const int result=audio_constructor_steps(peer,&ram);
    free(ram.memory);
    gc_destroy(peer);
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    return result;
}
static int audio_lifecycle_steps(gc_machine *m, const uint8_t *image, size_t image_size,
                                 struct state *ram) {
    const gc_content_format formats[]={GC_CONTENT_DOL,GC_CONTENT_ELF};
    const size_t baseline=gc_test_alloc_outstanding();
    CHECK(audio_owned_reset_image(m,1)==0);
    CHECK(!gc_test_audio_set_generation(NULL,1) && gc_test_audio_ring_hash(NULL)==0);
    uint64_t generation=1;
    for (unsigned i=0;i<2;++i,++generation) {
        const gc_content_format format=formats[i];
        size_t size;
        const uint8_t *candidate=fixture_bytes(format,&size);
        const uint8_t malformed[396]={0};
        struct audio_guest_state guest;
        struct audio_output output;
        CHECK(produce_audio(m)==0 && capture(m,ram)==0);
        CHECK(observe_audio_guest(m,&guest)==0 && guest.dma_refusals==1 && guest.captures==2 &&
              (guest.pi.pi_intsr & UINT32_C(0x40))!=0);
        CHECK(observe_audio_output(m,&output)==0 && audio_output_expected(&output,generation)==0);
        const gc_audio_cursor cursor={generation,0};
        CHECK(!gc_test_audio_set_generation(m,0) && audio_reader_arguments(m,cursor)==0);
        CHECK(audio_unchanged(m,ram,&guest,&output)==0);
        CHECK(gc_test_alloc_fail_at(1));
        CHECK(gc_load_homebrew(m,format,malformed,sizeof(malformed))==GC_MALFORMED_CONTENT);
        CHECK(gc_load_homebrew(m,(gc_content_format)99,candidate,size)==GC_UNSUPPORTED_CONTENT);
        if (format==GC_CONTENT_ELF) {
            uint8_t unsupported[396];
            CHECK(size==sizeof(unsupported));
            memcpy(unsupported,candidate,size); unsupported[4]=2;
            CHECK(gc_load_homebrew(m,format,unsupported,size)==GC_UNSUPPORTED_CONTENT);
        }
        CHECK(gc_test_alloc_attempts()==0 && gc_test_alloc_outstanding()==baseline);
        CHECK(audio_unchanged(m,ram,&guest,&output)==0);
        CHECK(gc_load_homebrew(m,format,candidate,size)==GC_OUT_OF_MEMORY && gc_test_alloc_attempts()==1);
        CHECK(gc_test_alloc_outstanding()==baseline && audio_unchanged(m,ram,&guest,&output)==0);
        free(ram->memory);
        ram->memory=NULL;
        CHECK(gc_reset(m)==GC_OK && audio_owned_reset_image(m,generation+1)==0);
        CHECK(audio_read_refused(m,cursor,sizeof(gc_audio_read_info),GC_INVALID_ARGUMENT)==0);
        CHECK(gc_test_alloc_attempts()==1 && gc_test_alloc_outstanding()==baseline);
    }
    for (unsigned i=0;i<2;++i,++generation) {
        const gc_content_format format=formats[i];
        size_t size;
        const uint8_t *candidate=fixture_bytes(format,&size);
        const gc_audio_cursor cursor={generation,0};
        gc_audio_info nonempty={.struct_size=sizeof(nonempty)};
        CHECK(clock_audio(m,AUDIO_FIRST_BLOCK_RETIRED)==0 && gc_query_audio(m,&nonempty)==GC_OK &&
              nonempty.generation==generation && nonempty.end_serial==8);
        CHECK(gc_test_alloc_fail_at(2) && gc_load_homebrew(m,format,candidate,size)==GC_OK);
        CHECK(gc_test_alloc_attempts()==1 && gc_test_alloc_outstanding()==baseline);
        CHECK(audio_reset_image(m,generation+1,ENTRY,vi_word(candidate+260))==0);
        CHECK(audio_read_refused(m,cursor,sizeof(gc_audio_read_info),GC_INVALID_ARGUMENT)==0);
    }
    CHECK(gc_test_audio_set_generation(m,UINT64_MAX-1));
    CHECK(gc_test_alloc_fail_at(2) && gc_load_homebrew(m,GC_CONTENT_DOL,image,image_size)==GC_OK);
    CHECK(audio_owned_reset_image(m,UINT64_MAX)==0);
    struct audio_guest_state guest;
    struct audio_output output;
    CHECK(produce_audio(m)==0 && capture(m,ram)==0 && observe_audio_guest(m,&guest)==0);
    CHECK(observe_audio_output(m,&output)==0 && audio_output_expected(&output,UINT64_MAX)==0);
    CHECK(gc_test_alloc_fail_at(1) && gc_reset(m)==GC_INVALID_ARGUMENT);
    CHECK(gc_test_alloc_attempts()==0 && gc_test_alloc_outstanding()==baseline &&
          audio_unchanged(m,ram,&guest,&output)==0);
    for (unsigned i=0;i<2;++i) {
        size_t size;
        const uint8_t *candidate=fixture_bytes(formats[i],&size);
        CHECK(gc_load_homebrew(m,formats[i],candidate,size)==GC_INVALID_ARGUMENT);
        CHECK(gc_test_alloc_attempts()==0 && gc_test_alloc_outstanding()==baseline &&
              audio_unchanged(m,ram,&guest,&output)==0);
    }
    CHECK(gc_test_audio_set_generation(m,UINT64_MAX-1) && gc_reset(m)==GC_OK);
    CHECK(audio_owned_reset_image(m,UINT64_MAX)==0 &&
          gc_test_alloc_attempts()==0 && gc_test_alloc_outstanding()==baseline);
    return 0;
}
static int audio_lifecycle(void) {
    uint8_t image[256+sizeof(audio_guest)];
    const size_t image_size=vi_program(audio_guest,VI_COUNT(audio_guest),image,sizeof(image));
    gc_machine *m=NULL;
    CHECK(image_size && ex_create(GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_DOL,image,image_size,&m)==GC_OK);
    struct state ram={0};
    const int result=audio_lifecycle_steps(m,image,image_size,&ram);
    free(ram.memory);
    gc_destroy(m);
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    return result;
}

static int audio_peer_steps(gc_machine *a, gc_machine *b, struct state *ram) {
    const size_t baseline=10;
    gc_audio_info window={.struct_size=sizeof(window)};
    gc_audio_read_info read={.struct_size=sizeof(read)};
    int16_t samples[16];
    CHECK(gc_test_alloc_outstanding()==baseline && !gc_test_audio_flip_oldest_sample(NULL));
    CHECK(gc_test_alloc_fail_at(1));
    CHECK(gc_query_audio(a,&window)==GC_OK && window.end_serial==0);
    CHECK(gc_read_audio(a,(gc_audio_cursor){1,0},&read,NULL,0)==GC_OK && read.frames_read==0);
    CHECK(clock_audio(a,AUDIO_FIRST_BLOCK_RETIRED)==0);
    CHECK(gc_query_audio(a,&window)==GC_OK && window.end_serial==8);
    CHECK(gc_read_audio(a,(gc_audio_cursor){1,0},&read,samples,3)==GC_OK &&
          read.next_serial==3 && read.frames_read==3);
    CHECK(gc_read_audio(a,(gc_audio_cursor){1,read.next_serial},&read,samples+6,5)==GC_OK &&
          read.next_serial==8 && read.frames_read==5 && memcmp(samples,audio_pcm,sizeof(samples))==0);
    CHECK(clock_audio(a,AUDIO_STOP_RETIRED-AUDIO_FIRST_BLOCK_RETIRED)==0 && audio_stopped(a)==0);
    CHECK(gc_read_audio(a,(gc_audio_cursor){1,8},&read,samples,8)==GC_OK &&
          read.next_serial==16 && read.frames_read==8 && read.source_kind==GC_AUDIO_SOURCE_INVALID);
    CHECK(gc_read_audio(a,(gc_audio_cursor){1,read.next_serial},&read,samples,8)==GC_OK &&
          read.frames_read==0 && read.next_serial==16);
    /* B has reached the same guest state before its first host read. */
    CHECK(produce_audio(b)==0 && capture(b,ram)==0);
    struct audio_guest_state guest;
    struct audio_output peer_output, changed;
    CHECK(observe_audio_guest(b,&guest)==0 && observe_audio_output(b,&peer_output)==0);
    CHECK(audio_output_expected(&peer_output,1)==0 && audio_unchanged(a,ram,&guest,&peer_output)==0);
    CHECK(gc_test_alloc_attempts()==0 && gc_test_alloc_outstanding()==baseline);

    CHECK(gc_test_audio_set_generation(a,11));
    CHECK(observe_audio_output(a,&changed)==0 && audio_output_expected(&changed,11)==0 &&
          changed.fingerprint!=peer_output.fingerprint);
    CHECK(audio_guest_unchanged(a,ram,&guest)==0);
    CHECK(gc_test_audio_set_generation(a,1) && gc_test_audio_ring_hash(a)==peer_output.fingerprint);
    CHECK(gc_test_audio_flip_oldest_sample(a) && observe_audio_output(a,&changed)==0);
    CHECK(changed.fingerprint!=peer_output.fingerprint && changed.samples[0][0]==-32767);
    CHECK(memcmp(&changed.window,&peer_output.window,sizeof(changed.window))==0 &&
          memcmp(changed.blocks,peer_output.blocks,sizeof(changed.blocks))==0 &&
          memcmp(changed.samples[0]+1,peer_output.samples[0]+1,sizeof(changed.samples[0])-sizeof(int16_t))==0 &&
          memcmp(changed.samples[1],peer_output.samples[1],sizeof(changed.samples[1]))==0);
    CHECK(audio_guest_unchanged(a,ram,&guest)==0 && audio_unchanged(b,ram,&guest,&peer_output)==0);
    CHECK(gc_test_audio_flip_oldest_sample(a) && gc_test_audio_ring_hash(a)==peer_output.fingerprint);

    CHECK(gc_reset(a)==GC_OK && audio_owned_reset_image(a,2)==0);
    CHECK(gc_test_alloc_attempts()==0 && gc_test_alloc_outstanding()==baseline);
    CHECK(audio_unchanged(b,ram,&guest,&peer_output)==0);
    CHECK(produce_audio(a)==0 && observe_audio_output(a,&changed)==0 && audio_output_expected(&changed,2)==0);
    CHECK(audio_unchanged(b,ram,&guest,&peer_output)==0);
    CHECK(gc_test_alloc_attempts()==0 && gc_test_alloc_outstanding()==baseline);

    /* Sensitivity control: ordinary guest MMIO stores change both observed device digests. */
    const uint32_t mmio[]={
        VI_LIS(3,0xcc00), VI_ORI(3,3,0x3000), VI_ADDI(4,0,0x40), VI_STW(4,3,4),
        VI_LIS(3,0xcc00), VI_STW(4,3,0x6400), VI_B(0)
    };
    uint8_t replacement[256+sizeof(mmio)];
    const size_t size=vi_program(mmio,VI_COUNT(mmio),replacement,sizeof(replacement));
    CHECK(size && gc_test_alloc_fail_at(2) && gc_load_homebrew(a,GC_CONTENT_DOL,replacement,size)==GC_OK);
    CHECK(gc_test_alloc_attempts()==1 && gc_test_alloc_outstanding()==baseline);
    CHECK(audio_reset_image(a,3,VI_ENTRY,mmio[0])==0 && audio_unchanged(b,ram,&guest,&peer_output)==0);
    CHECK(clock_audio(a,6)==0);
    struct audio_guest_state different;
    CHECK(observe_audio_guest(a,&different)==0 && different.ticks==18 && different.ticks!=guest.ticks);
    CHECK(different.pi.pi_intmr==UINT32_C(0x40) && different.pi.pi_intmr!=guest.pi.pi_intmr);
    CHECK(different.int_hash!=guest.int_hash && different.si_hash!=guest.si_hash);
    CHECK(gc_test_alloc_attempts()==1 && gc_test_alloc_outstanding()==baseline);
    CHECK(audio_unchanged(b,ram,&guest,&peer_output)==0);
    return 0;
}
static int audio_peers(void) {
    uint8_t image[256+sizeof(audio_guest)];
    const size_t size=vi_program(audio_guest,VI_COUNT(audio_guest),image,sizeof(image));
    gc_machine *a=NULL,*b=NULL;
    CHECK(size && ex_create(GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_DOL,image,size,&a)==GC_OK &&
          ex_create(GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_DOL,image,size,&b)==GC_OK);
    struct state ram={0};
    const int result=audio_peer_steps(a,b,&ram);
    /* Capture B before destroying A, then verify the survivor's full state afterwards. */
    struct audio_guest_state guest;
    struct audio_output output;
    if (!result) {
        CHECK(observe_audio_guest(b,&guest)==0 && observe_audio_output(b,&output)==0);
        CHECK(audio_output_expected(&output,1)==0);
    }
    gc_destroy(a);
    if (!result) CHECK(gc_test_alloc_outstanding()==5 && audio_unchanged(b,&ram,&guest,&output)==0);
    free(ram.memory);
    gc_destroy(b);
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    return result;
}

static int alloc_ex_lifecycle(void) {
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    /* First image: store 0x0123 to VTR (offset 0 of the VI block) early, read it back later. */
    const uint32_t store_read[]={VI_LIS(4,0xCC00),VI_ORI(4,4,0x2000),VI_ADDI(5,0,0x0123),VI_STH(5,4,0),VI_LHZ(3,4,0),VI_B(0)};
    /* Second image: read VTR only, so a fresh read shows the reset value. */
    const uint32_t read_only[]={VI_LIS(4,0xCC00),VI_ORI(4,4,0x2000),VI_LHZ(3,4,0),VI_B(0)};
    uint8_t first[512],second[512];
    const size_t first_size=vi_program(store_read,VI_COUNT(store_read),first,sizeof(first));
    const size_t second_size=vi_program(read_only,VI_COUNT(read_only),second,sizeof(second));
    CHECK(first_size && second_size);
    gc_machine *m=NULL;gc_registers r;gc_progress p;uint8_t word[4];uint64_t ticks,timebase;
    CHECK(ex_create(GC_PROFILE_HOMEBREW_VI,GC_CONTENT_DOL,first,first_size,&m)==GC_OK);
    const size_t baseline=gc_test_alloc_outstanding();CHECK(baseline==4); /* payload, machine, RAM and the latch buffer */
    /* Reset, inspection, time reads, MMIO stores and advance never attempt an allocation. */
    CHECK(gc_test_alloc_fail_at(1));
    CHECK(gc_reset(m)==GC_OK && gc_read_registers(m,&r)==GC_OK && r.pc==VI_ENTRY);
    CHECK(gc_read_memory(m,VI_ENTRY,word,4)==GC_OK && vi_word(word)==store_read[0]);
    CHECK(homebrew_info(m,GC_PROFILE_HOMEBREW_VI,"homebrew-vi-1",7719u)==0 && gc_require_capabilities(m,7719u)==GC_OK);
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==0 && timebase==0);
    CHECK(gc_advance(m,4,&p)==GC_OK && p.retired==4 && p.stop==GC_BUDGET_EXHAUSTED && p.pc==VI_ENTRY+16); /* the VTR store retired */
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==12 && timebase==1);
    CHECK(gc_reset(m)==GC_OK && gc_advance(m,4,&p)==GC_OK && p.retired==4 && gc_test_alloc_attempts()==0);
    /* A failed replacement preserves profile, capabilities, ticks, registers, RAM and the VI state. */
    struct state before;CHECK(capture(m,&before)==0);
    CHECK(gc_load_homebrew(m,GC_CONTENT_DOL,second,second_size)==GC_OUT_OF_MEMORY && gc_test_alloc_attempts()==1);
    CHECK(gc_test_alloc_outstanding()==baseline && unchanged(m,&before)==0 &&
          homebrew_info(m,GC_PROFILE_HOMEBREW_VI,"homebrew-vi-1",7719u)==0);
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==12 && timebase==1);
    CHECK(gc_read_registers(m,&r)==GC_OK && r.pc==VI_ENTRY+16 && r.gpr[5]==0x0123u);
    free(before.memory);
    CHECK(gc_test_alloc_fail_at(0) && gc_advance(m,2,&p)==GC_OK && p.retired==2 && p.pc==VI_ENTRY+20);
    CHECK(gc_read_registers(m,&r)==GC_OK && r.gpr[3]==0x0123u); /* the VTR store survived the failed replacement */
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==18 && timebase==1);
    /* A successful replacement keeps the profile, restarts the clock and restores the VI reset values. */
    CHECK(gc_load_homebrew(m,GC_CONTENT_DOL,second,second_size)==GC_OK && gc_test_alloc_outstanding()==baseline);
    CHECK(homebrew_info(m,GC_PROFILE_HOMEBREW_VI,"homebrew-vi-1",7719u)==0 &&
          guest_time(m,&ticks,&timebase)==0 && ticks==0 && timebase==0);
    CHECK(gc_advance(m,3,&p)==GC_OK && p.retired==3 && gc_read_registers(m,&r)==GC_OK && r.gpr[3]==UINT32_C(0x0F06));
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==9 && timebase==0);
    gc_destroy(m);CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    CHECK(video_lifecycle_steps()==0 && audio_lifecycle()==0 && audio_peers()==0);
    return 0;
}
/* Guest registers after a program: the named GPRs against expected values. */
struct expect_reg {unsigned reg;uint32_t value;};
static int regs_are(gc_machine *m,const struct expect_reg *expect,size_t count) {
    gc_registers r;CHECK(gc_read_registers(m,&r)==GC_OK);
    for(size_t i=0;i<count;++i) CHECK(r.gpr[expect[i].reg]==expect[i].value);
    return 0;
}
static int private_time_wrap(void) {
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    /* The seam refuses NULL, the flat profile (no model time) and a tick that cannot be re-based. */
    gc_machine *flat=NULL;uint64_t ticks,timebase;
    CHECK(gc_create_homebrew(GC_CONTENT_DOL,original_dol_bytes,396,&flat)==GC_OK && gc_test_alloc_outstanding()==3);
    CHECK(gc_test_time_set_ticks(NULL,12)==0 && gc_test_time_set_ticks(flat,12)==0 && gc_test_vi_consistent(flat)==0 && gc_test_vi_consistent(NULL)==0);
    CHECK(initial(flat)==0);gc_destroy(flat);
    /* Straight-line reads, TBL by mftb (XO 371) and TBU by mfspr (XO 339); the time base is
     * 0xFFFFFFFE + floor(i/4) for instruction index i. TBL: index 0, 4, 8, 12; TBU after each. */
    const uint32_t reads[]={VI_MFTB(3,268),VI_MFSPR(10,269),VI_NOP,VI_NOP,
        VI_MFTB(4,268),VI_MFSPR(11,269),VI_NOP,VI_NOP,
        VI_MFTB(5,268),VI_MFSPR(12,269),VI_NOP,VI_NOP,
        VI_MFTB(6,268),VI_MFSPR(13,269),VI_B(0)};
    const struct expect_reg after_reads[]={{3,UINT32_C(0xFFFFFFFE)},{10,0},{4,UINT32_C(0xFFFFFFFF)},{11,0},{5,0},{12,1},{6,1},{13,1}};
    /* The retry idiom: TBU, TBL, TBU, repeat while the two TBU reads differ. The carry falls between
     * the two TBU reads of the first pass (indexes 7, 8, 9). */
    const uint32_t retry[]={VI_NOP,VI_NOP,VI_NOP,VI_NOP,VI_NOP,VI_NOP,VI_NOP,
        VI_MFSPR(3,269),VI_MFSPR(4,268),VI_MFSPR(5,269),VI_CMPLW(3,5),VI_BNE(-16),VI_B(0)};
    uint8_t image[512];size_t size;gc_machine *m;gc_progress p;
    CHECK((size=vi_program(reads,VI_COUNT(reads),image,sizeof(image)))!=0);
    for(unsigned schedule=0;schedule<2;++schedule) {
        CHECK(ex_create(GC_PROFILE_HOMEBREW_VI,GC_CONTENT_DOL,image,size,&m)==GC_OK);
        CHECK(gc_test_time_set_ticks(m,VI_WRAP_TICKS)==1 && gc_test_vi_consistent(m)==1);
        CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==UINT64_C(51539607528) && timebase==UINT64_C(4294967294));
        if(schedule) {for(unsigned i=0;i<14;++i) CHECK(gc_advance(m,1,&p)==GC_OK && p.retired==1);}
        else CHECK(gc_advance(m,14,&p)==GC_OK && p.retired==14);
        CHECK(p.pc==VI_ENTRY+56 && p.stop==GC_BUDGET_EXHAUSTED && regs_are(m,after_reads,VI_COUNT(after_reads))==0);
        /* 14 retired: 42 ticks past the anchor, time base 0xFFFFFFFE + 3 = 0x100000001. */
        CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==UINT64_C(51539607570) && timebase==UINT64_C(4294967297));
        CHECK(gc_test_vi_consistent(m)==1);
        CHECK(gc_reset(m)==GC_OK && guest_time(m,&ticks,&timebase)==0 && ticks==0 && timebase==0 && gc_test_vi_consistent(m)==1);
        gc_destroy(m);
    }
    CHECK((size=vi_program(retry,VI_COUNT(retry),image,sizeof(image)))!=0);
    for(unsigned schedule=0;schedule<2;++schedule) {
        CHECK(ex_create(GC_PROFILE_HOMEBREW_VI,GC_CONTENT_DOL,image,size,&m)==GC_OK && gc_test_time_set_ticks(m,VI_WRAP_TICKS)==1);
        gc_registers r;
        /* First pass up to the second TBU read: TBU 0, TBL 0, TBU 1, a torn 64-bit value (0 instead of 2^32). */
        if(schedule) {for(unsigned i=0;i<10;++i) CHECK(gc_advance(m,1,&p)==GC_OK && p.retired==1);}
        else CHECK(gc_advance(m,10,&p)==GC_OK && p.retired==10);
        CHECK(gc_read_registers(m,&r)==GC_OK && r.gpr[3]==0 && r.gpr[4]==0 && r.gpr[5]==1);
        /* The compare sees the mismatch, the branch retries, the second pass reads TBU 1, TBL 1, TBU 1. */
        if(schedule) {for(unsigned i=0;i<7;++i) CHECK(gc_advance(m,1,&p)==GC_OK && p.retired==1);}
        else CHECK(gc_advance(m,7,&p)==GC_OK && p.retired==7);
        CHECK(p.pc==VI_ENTRY+48 && gc_read_registers(m,&r)==GC_OK && r.gpr[3]==1 && r.gpr[5]==1 && r.gpr[4]==1);
        CHECK((((uint64_t)r.gpr[3]<<32)|r.gpr[4])==UINT64_C(0x100000001));
        /* 17 retired: 51 ticks past the anchor, time base 0xFFFFFFFE + 4 = 0x100000002. */
        CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==UINT64_C(51539607579) && timebase==UINT64_C(4294967298));
        gc_destroy(m);
    }
    /* A tick that cannot be re-based is refused and nothing changes. */
    CHECK(ex_create(GC_PROFILE_HOMEBREW_VI,GC_CONTENT_DOL,image,size,&m)==GC_OK);
    CHECK(gc_test_time_set_ticks(m,UINT64_MAX)==0 && guest_time(m,&ticks,&timebase)==0 && ticks==0 && timebase==0 && gc_test_vi_consistent(m)==1);
    /* The beam keeps its invariants across many half-line boundaries after a re-base. */
    CHECK(gc_test_time_set_ticks(m,VI_WRAP_TICKS+5)==1 && gc_test_vi_consistent(m)==1);
    for(unsigned call=0;call<400;++call) CHECK(gc_advance(m,GC_MAX_BUDGET,&p)==GC_OK && p.retired==GC_MAX_BUDGET && gc_test_vi_consistent(m)==1);
    gc_destroy(m);CHECK(gc_test_alloc_outstanding()==0);return 0;
}
static uint32_t next_random(uint32_t *state) {
    uint32_t x=*state;x^=x<<13;x^=x>>17;x^=x<<5;return *state=x;
}
/* Random but valid MMIO stores into the VI block: 16-bit stores at every mapped half and 32-bit stores
 * at every word whose two halves are mapped; a quarter go to the timing registers, values favor
 * zero and all ones. No store can fault, so the guest ends in a spin and every call retires its budget. */
static size_t stream_program(uint32_t *state,unsigned ops,uint32_t *words,unsigned *stores) {
    size_t n=0;words[n++]=VI_LIS(4,0xCC00);words[n++]=VI_ORI(4,4,0x2000);
    for(unsigned i=0;i<ops;++i) {
        const uint32_t roll=next_random(state);uint32_t value;
        switch((roll>>8)&7u) {
        case 0: value=0;break; case 1: value=0xFFFFu;break; case 2: value=1;break; case 3: value=0x8000u;break;
        default: value=next_random(state)&0xFFFFu;
        }
        if(roll&1u) { /* a 32-bit store at offset 0, 4 .. 0x3C or 0x48 */
            const uint32_t pick=(roll>>16)%17u,offset=pick<16?4u*pick:0x48u;
            const uint32_t full=((roll>>12)&1u)?(value<<16)|value:(value<<16)|(next_random(state)&0xFFFFu);
            const uint32_t timing=((roll>>2)&3u)?offset:4u*((roll>>16)%5u); /* word offsets 0 .. 0x10 hold VTR .. VTE */
            words[n++]=VI_LIS(6,full>>16);words[n++]=VI_ORI(6,6,full&0xFFFFu);words[n++]=VI_STW(6,4,timing);
        } else { /* a 16-bit store at a mapped half: 0 .. 0x3E, 0x48, 0x4A */
            const uint32_t pick=(roll>>16)%34u,offset=pick<32?2u*pick:0x48u+2u*(pick-32u);
            const uint32_t timing=((roll>>2)&3u)?offset:2u*((roll>>16)%10u); /* halves 0 .. 0x12 are the timing registers */
            words[n++]=VI_ADDI(5,0,value);words[n++]=VI_STH(5,4,timing);
        }
        ++*stores;
    }
    words[n++]=VI_B(0);return n;
}
static uint32_t stream_budget(uint32_t *state,int bulk) {
    const uint32_t roll=next_random(state);
    if(bulk && (roll&1u)) return GC_MAX_BUDGET;
    const unsigned bits=1u+(roll>>8)%12u;return 1u+((roll>>16)&((1u<<bits)-1u));
}
static int private_vi_stream(void) {
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    enum {EPISODES=48,LONG_EVERY=6,OPS=224};
    uint32_t state=UINT32_C(0x5ec0b1e3),words[4*OPS+8];uint8_t image[256+4*(4*OPS+8)];
    unsigned stores=0;uint64_t calls=0;gc_machine *m=NULL;gc_progress p;
    for(unsigned episode=0;episode<EPISODES;++episode) {
        /* The first field start is 2,702,700 retired instructions after reset, so only the long
         * episodes reach the point where the stored timing registers are latched. */
        const int long_run=(episode%LONG_EVERY)==0;const uint64_t limit=long_run?3300000u:40000u;
        const size_t count=stream_program(&state,OPS,words,&stores);
        const size_t size=vi_program(words,count,image,sizeof(image));CHECK(size);
        if(!m) CHECK(ex_create(GC_PROFILE_HOMEBREW_VI,GC_CONTENT_DOL,image,size,&m)==GC_OK);
        else CHECK(gc_load_homebrew(m,GC_CONTENT_DOL,image,size)==GC_OK);
        CHECK(gc_test_vi_consistent(m)==1);
        if(episode%3==1) { /* start from an arbitrary clock below 2^39 */
            const uint64_t at=((uint64_t)(next_random(&state)&0x7FFFFFFFu)<<8)|(next_random(&state)&0xFFu);
            CHECK(gc_test_time_set_ticks(m,at)==1 && gc_test_vi_consistent(m)==1);
        }
        for(uint64_t retired=0;retired<limit;) {
            const uint32_t budget=stream_budget(&state,long_run);
            CHECK(gc_advance(m,budget,&p)==GC_OK && p.retired==budget && p.stop==GC_BUDGET_EXHAUSTED);
            retired+=budget;++calls;CHECK(gc_test_vi_consistent(m)==1);
        }
        CHECK(p.pc==VI_ENTRY+4*(count-1)); /* every store retired and the guest is in its spin */
    }
    CHECK(stores>=10000 && calls>=5000);
    gc_destroy(m);CHECK(gc_test_alloc_outstanding()==0);return 0;
}
int main(void) {
    struct test {const char *name;int (*run)(void);} tests[]={
        {"alloc_constructor",alloc_constructor},{"alloc_replacement",alloc_replacement},
        {"alloc_reset_inspection",alloc_reset_inspection},{"alloc_isolation",alloc_isolation},
        {"alloc_ex_constructor",alloc_ex_constructor},{"alloc_ex_lifecycle",alloc_ex_lifecycle},
        {"private_time_wrap",private_time_wrap},{"private_vi_stream",private_vi_stream}};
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
