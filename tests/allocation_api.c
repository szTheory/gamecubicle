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
static int vi_info(gc_machine *m,gc_profile_id id,uint32_t caps) {
    gc_profile_info info;uint32_t got;
    CHECK(gc_query_profile(m,&info)==GC_OK && info.id==id && info.ram_base==UINT32_C(0x80000000) && info.ram_size==UINT32_C(0x1800000));
    CHECK(strcmp(info.name,id==GC_PROFILE_HOMEBREW_SI?"homebrew-si-1":id==GC_PROFILE_HOMEBREW_VI?"homebrew-vi-1":"homebrew-flat-mem1-1")==0);
    CHECK(gc_query_capabilities(m,&got)==GC_OK && got==caps);
    return 0;
}

static int alloc_ex_constructor(void) {
    CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    const gc_profile_id profiles[]={GC_PROFILE_HOMEBREW,GC_PROFILE_HOMEBREW_VI,GC_PROFILE_HOMEBREW_SI};
    const uint32_t caps_of[]={1543u,7719u,7735u};
    for(unsigned pi=0;pi<3;++pi) {
        const gc_profile_id profile=profiles[pi];const uint32_t caps=caps_of[pi];
        gc_machine *sentinel=NULL;struct state before;
        CHECK(ex_create(profile,GC_CONTENT_DOL,original_dol_bytes,396,&sentinel)==GC_OK && vi_info(sentinel,profile,caps)==0);
        /* Owned allocations per constructor: payload, machine and RAM, plus the field-end latch buffer on the
         * video profile only (attempt 4, whose failure must free RAM, payload and machine). */
        const unsigned attempts=pi?4u:3u; /* flat 3; vi and si 4 */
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
            CHECK(vi_info(out,profile,caps)==0);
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
    return 0;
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
    CHECK(vi_info(m,GC_PROFILE_HOMEBREW_VI,7719u)==0 && gc_require_capabilities(m,7719u)==GC_OK);
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==0 && timebase==0);
    CHECK(gc_advance(m,4,&p)==GC_OK && p.retired==4 && p.stop==GC_BUDGET_EXHAUSTED && p.pc==VI_ENTRY+16); /* the VTR store retired */
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==12 && timebase==1);
    CHECK(gc_reset(m)==GC_OK && gc_advance(m,4,&p)==GC_OK && p.retired==4 && gc_test_alloc_attempts()==0);
    /* A failed replacement preserves profile, capabilities, ticks, registers, RAM and the VI state. */
    struct state before;CHECK(capture(m,&before)==0);
    CHECK(gc_load_homebrew(m,GC_CONTENT_DOL,second,second_size)==GC_OUT_OF_MEMORY && gc_test_alloc_attempts()==1);
    CHECK(gc_test_alloc_outstanding()==baseline && unchanged(m,&before)==0 && vi_info(m,GC_PROFILE_HOMEBREW_VI,7719u)==0);
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==12 && timebase==1);
    CHECK(gc_read_registers(m,&r)==GC_OK && r.pc==VI_ENTRY+16 && r.gpr[5]==0x0123u);
    free(before.memory);
    CHECK(gc_test_alloc_fail_at(0) && gc_advance(m,2,&p)==GC_OK && p.retired==2 && p.pc==VI_ENTRY+20);
    CHECK(gc_read_registers(m,&r)==GC_OK && r.gpr[3]==0x0123u); /* the VTR store survived the failed replacement */
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==18 && timebase==1);
    /* A successful replacement keeps the profile, restarts the clock and restores the VI reset values. */
    CHECK(gc_load_homebrew(m,GC_CONTENT_DOL,second,second_size)==GC_OK && gc_test_alloc_outstanding()==baseline);
    CHECK(vi_info(m,GC_PROFILE_HOMEBREW_VI,7719u)==0 && guest_time(m,&ticks,&timebase)==0 && ticks==0 && timebase==0);
    CHECK(gc_advance(m,3,&p)==GC_OK && p.retired==3 && gc_read_registers(m,&r)==GC_OK && r.gpr[3]==UINT32_C(0x0F06));
    CHECK(guest_time(m,&ticks,&timebase)==0 && ticks==9 && timebase==0);
    gc_destroy(m);CHECK(gc_test_alloc_outstanding()==0 && gc_test_alloc_fail_at(0));
    return video_lifecycle_steps();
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
