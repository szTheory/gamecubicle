/* Phase 23-01 tracer for the additive homebrew-audio-1 profile.
 * The first RED case deliberately asks the public constructor for profile ID 5, which is
 * not yet present. Later cases extend this small recurring guest path as the device lands.
 */
#include "gamecubicle/gamecubicle.h"
#include "test_ai.h"
#include "ai.h"
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define ENTRY UINT32_C(0x80003100)
#define IMAGE_BYTES 1152u

static unsigned checks;
static const char *active = "ai_profile";

static uint32_t li(unsigned rt,int value){return (14u<<26)|(rt<<21)|((uint32_t)value&0xffffu);}
static uint32_t lis(unsigned rt,unsigned value){return (15u<<26)|(rt<<21)|(value&0xffffu);}
static uint32_t ori(unsigned ra,unsigned rs,unsigned value){return (24u<<26)|(rs<<21)|(ra<<16)|(value&0xffffu);}
static uint32_t stw(unsigned rs,unsigned ra,int d){return (36u<<26)|(rs<<21)|(ra<<16)|((uint32_t)d&0xffffu);}
static uint32_t sth(unsigned rs,unsigned ra,int d){return (44u<<26)|(rs<<21)|(ra<<16)|((uint32_t)d&0xffffu);}
static uint32_t lwz(unsigned rt,unsigned ra,int d){return (32u<<26)|(rt<<21)|(ra<<16)|((uint32_t)d&0xffffu);}
static uint32_t addi(unsigned rt,unsigned ra,int d){return (14u<<26)|(rt<<21)|(ra<<16)|((uint32_t)d&0xffffu);}

static void put_be32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

static size_t dol_image(uint8_t *image) {
    memset(image, 0, IMAGE_BYTES);
    put_be32(image + 0, 0x100u);       /* text file offset */
    put_be32(image + 0x48, ENTRY);    /* text guest address */
    put_be32(image + 0x90, 4u);       /* one branch-to-self instruction */
    put_be32(image + 0xE0, ENTRY);    /* entry */
    put_be32(image + 0x100, UINT32_C(0x48000000));
    return 0x104u;
}

static size_t ai_guest_image(uint8_t *image) {
    uint32_t w[32]; size_t n=0;
    w[n++]=lis(3,0xcc00); w[n++]=ori(3,3,0x6c00);
    w[n++]=li(4,3); w[n++]=stw(4,3,12); w[n++]=li(4,5); w[n++]=stw(4,3,0);
    w[n++]=lis(3,0xcc00); w[n++]=ori(3,3,0x5000);
    w[n++]=li(4,0x8000); w[n++]=sth(4,3,48); w[n++]=li(4,(int)(ENTRY+0x100u)); w[n++]=sth(4,3,50);
    w[n++]=li(4,0x8002); w[n++]=sth(4,3,54);
    w[n++]=li(4,20); w[n++]=sth(4,3,10); w[n++]=UINT32_C(0x48000000);
    memset(image,0,IMAGE_BYTES);
    put_be32(image+0,0x100); put_be32(image+0x48,ENTRY); put_be32(image+0x90,0x240);
    put_be32(image+0xe0,ENTRY);
    for(size_t i=0;i<n;i++) put_be32(image+0x100+i*4,w[i]);
    for(unsigned i=0;i<16;i++){size_t o=0x200+i*4;image[o]=(uint8_t)i;image[o+1]=0;image[o+2]=(uint8_t)(0x40+0x80*((i/64)%2));image[o+3]=(uint8_t)i;}
    return 0x340;
}

static size_t ai_interrupt_guest_image(uint8_t *image) {
    uint32_t w[32]; size_t n=0;
    w[n++]=lis(3,0xcc00); w[n++]=ori(3,3,0x6c00);
    w[n++]=li(4,3); w[n++]=stw(4,3,12); w[n++]=li(4,5); w[n++]=stw(4,3,0);
    w[n++]=lis(3,0xcc00); w[n++]=ori(3,3,0x5000);
    w[n++]=li(4,0x8000); w[n++]=sth(4,3,48); w[n++]=li(4,0x3200); w[n++]=sth(4,3,50);
    w[n++]=li(4,0x8001); w[n++]=sth(4,3,54); w[n++]=li(4,0x14); w[n++]=sth(4,3,10);
    w[n++]=lis(3,0xcc00); w[n++]=ori(3,3,0x3000); w[n++]=li(4,0x60); w[n++]=stw(4,3,4);
    w[n++]=lis(4,0); w[n++]=ori(4,4,0x8000); w[n++]=UINT32_C(0x7c800124); w[n++]=UINT32_C(0x48000000);
    memset(image,0,IMAGE_BYTES);
    put_be32(image+0,0x100); put_be32(image+0x48,ENTRY); put_be32(image+0x90,0x240);
    put_be32(image+0xe0,ENTRY); put_be32(image+4,0x400); put_be32(image+0x4c,UINT32_C(0x80000500)); put_be32(image+0x94,52);
    for(size_t i=0;i<n;i++)put_be32(image+0x100+i*4,w[i]);
    for(unsigned i=0;i<16;i++){size_t o=0x200+i*4;image[o]=(uint8_t)i;image[o+1]=0;image[o+2]=0x40;image[o+3]=(uint8_t)i;}
    uint32_t h[]={lis(5,0x8000),ori(5,5,0x3300),lwz(6,5,0),addi(6,6,1),stw(6,5,0),
        lis(3,0xcc00),ori(3,3,0x6c00),li(4,8),stw(4,3,0),
        lis(3,0xcc00),ori(3,3,0x5000),li(4,0x1c),sth(4,3,10),UINT32_C(0x4c000064)};
    for(size_t i=0;i<sizeof(h)/sizeof(h[0]);i++)put_be32(image+0x400+i*4,h[i]);
    put_be32(image+0x94,(uint32_t)(sizeof(h)/sizeof(h[0])*4u));
    return 0x400+sizeof(h);
}

static size_t ai_wrong_width_image(uint8_t *image) {
    uint32_t w[]={lis(3,0xcc00),ori(3,3,0x6c00),li(4,5),sth(4,3,0),UINT32_C(0x48000000)};
    memset(image,0,IMAGE_BYTES); put_be32(image,0x100); put_be32(image+0x48,ENTRY);
    put_be32(image+0x90,sizeof(w)); put_be32(image+0xe0,ENTRY);
    for(size_t i=0;i<sizeof(w)/sizeof(w[0]);i++)put_be32(image+0x100+i*4,w[i]);
    return 0x100+sizeof(w);
}

static int ai_wrong_width_guest_refusal(void) {
    uint8_t image[IMAGE_BYTES]; const size_t size=ai_wrong_width_image(image);
    gc_create_options options={sizeof(options),0,GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_DOL};
    gc_machine *m=NULL; gc_progress p; gc_interrupt_state is={.struct_size=sizeof(is)};
    CHECK(gc_create_homebrew_ex(&options,image,size,&m)==GC_OK);
    CHECK(gc_advance(m,8,&p)==GC_OK && p.stop==GC_MEMORY_FAULT && p.retired==3);
    CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x60))==0);
    gc_destroy(m); return 0;
}

static int ai_guest_interrupt_handlers(void) {
    uint8_t image[IMAGE_BYTES],counter_bytes[4];
    const size_t size=ai_interrupt_guest_image(image);
    gc_create_options options={sizeof(options),0,GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_DOL};
    gc_machine *m=NULL; gc_progress p; gc_interrupt_state is={.struct_size=sizeof(is)};
    CHECK(gc_create_homebrew_ex(&options,image,size,&m)==GC_OK);
    int saw_compare=0,saw_aid=0; uint64_t after_second=0;
    for(unsigned i=0;i<4000;i++) {
        gc_status advance=gc_advance(m,8,&p);
        if(advance!=GC_OK||p.stop!=GC_BUDGET_EXHAUSTED) { fprintf(stderr,"interrupt guest stopped: status=%d stop=%u retired=%u pc=%08x instruction=%08x iteration=%u\n",advance,p.stop,p.retired,p.pc,p.instruction,i); return 1; }
        is.struct_size=sizeof(is); CHECK(gc_read_interrupt_state(m,&is)==GC_OK);
        if(is.taken_external>=1&&!saw_compare) { CHECK(is.pi_intsr&UINT32_C(0x20)); saw_compare=1; }
        if(is.taken_external>=2&&!saw_aid) { CHECK(is.pi_intsr&UINT32_C(0x40)); saw_aid=1; after_second=0; }
        if(saw_aid&&++after_second==24)break;
    }
    CHECK(saw_compare && saw_aid && is.taken_external>=2);
    CHECK(gc_read_memory(m,UINT32_C(0x80003300),counter_bytes,sizeof(counter_bytes))==GC_OK);
    CHECK(((uint32_t)counter_bytes[0]<<24| (uint32_t)counter_bytes[1]<<16|
           (uint32_t)counter_bytes[2]<<8|counter_bytes[3])>=2u);
    gc_destroy(m); return 0;
}

static int create(gc_profile_id profile, gc_machine **out) {
    uint8_t image[IMAGE_BYTES];
    const size_t size = dol_image(image);
    if (profile == GC_PROFILE_SYNTHETIC)
        return gc_create(image + 0x100, 4u, out) == GC_OK;
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, image, size, out) == GC_OK;
}

static int profile_five_is_additive(void) {
    static const gc_profile_id profiles[] = {
        GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI,
        GC_PROFILE_HOMEBREW_SI, GC_PROFILE_HOMEBREW_INT
    };
    static const uint32_t caps[] = {7u, 1543u, 7719u, 7735u, 15927u};
    gc_machine *m = NULL;
    uint32_t actual = 0;
    gc_profile_info info;
    for (size_t i = 0; i < sizeof(profiles) / sizeof(profiles[0]); ++i) {
        CHECK(create(profiles[i], &m));
        CHECK(gc_query_capabilities(m, &actual) == GC_OK && actual == caps[i]);
        CHECK(gc_query_profile(m, &info) == GC_OK && info.id == profiles[i]);
        gc_destroy(m); m = NULL;
    }
    active = "ai_profile5";
    CHECK(create((gc_profile_id)5, &m));
    CHECK(gc_query_profile(m, &info) == GC_OK && info.id == (gc_profile_id)5);
    CHECK(strcmp(info.name, "homebrew-audio-1") == 0);
    CHECK(gc_query_capabilities(m, &actual) == GC_OK && actual == 15991u);
    CHECK(gc_require_capabilities(m, GC_CAP_AUDIO) == GC_OK);
    gc_destroy(m);
    return 0;
}

static int guest_compare_dma(void) {
    uint8_t image[IMAGE_BYTES], pcm[32]; uint64_t captures=0;
    size_t size=ai_guest_image(image);
    gc_create_options options={sizeof(options),0,GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_DOL};
    gc_machine *m=NULL; gc_progress p; gc_interrupt_state is={.struct_size=sizeof(is)};
    gc_status create_status=gc_create_homebrew_ex(&options,image,size,&m);
    CHECK(create_status==GC_OK);
    for(unsigned i=0;i<5;i++) { CHECK(gc_advance(m,GC_MAX_BUDGET,&p)==GC_OK); if(p.stop!=GC_BUDGET_EXHAUSTED)break; }
    CHECK(gc_test_ai_pcm(m,pcm,&captures));
    CHECK(gc_read_interrupt_state(m,&is)==GC_OK);
    CHECK((is.pi_intsr&UINT32_C(0x20))!=0);
    uint32_t count=0,compare=0,control=0; uint64_t anchor=0,events=0,slices=0;
    CHECK(gc_test_ai_snapshot(m,&count,&compare,&control,&anchor,&events,&slices));
    CHECK(count>=3 && compare==3 && (control&5u)==5u && events==1 && slices>0);
    for(unsigned i=0;i<3;i++) CHECK(gc_advance(m,64,&p)==GC_OK);
    CHECK(gc_test_ai_snapshot(m,&count,&compare,&control,&anchor,&events,&slices) && events==1);
    for(unsigned i=0;i<4&&captures<1;i++) { CHECK(gc_advance(m,GC_MAX_BUDGET,&p)==GC_OK); CHECK(gc_test_ai_pcm(m,pcm,&captures)); }
    CHECK(captures>=1);
    for(unsigned i=0;i<8&&captures<2;i++) { CHECK(gc_advance(m,GC_MAX_BUDGET,&p)==GC_OK); CHECK(gc_test_ai_pcm(m,pcm,&captures)); }
    CHECK(captures>=2);
    CHECK(gc_test_ai_pcm(m,pcm,&captures));
    CHECK(pcm[0]==8 && pcm[1]==0 && pcm[2]==0x40 && pcm[3]==8);
    CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x40))!=0);
    gc_destroy(m); return 0;
}

static int lifecycle_and_legacy_refusal(void) {
    uint8_t image[IMAGE_BYTES], pcm[32]; uint64_t captures=0;
    const size_t size=ai_guest_image(image);
    gc_create_options options={sizeof(options),0,GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_DOL};
    gc_machine *m=NULL; gc_progress p; gc_interrupt_state is={.struct_size=sizeof(is)};
    CHECK(gc_create_homebrew_ex(&options,image,size,&m)==GC_OK);
    for(unsigned i=0;i<5;i++) CHECK(gc_advance(m,GC_MAX_BUDGET,&p)==GC_OK);
    CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x20))!=0);
    CHECK(gc_reset(m)==GC_OK);
    is.struct_size=sizeof(is); CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x60))==0);
    CHECK(gc_test_ai_pcm(m,pcm,&captures) && captures==0);
    for(unsigned i=0;i<5;i++) CHECK(gc_advance(m,GC_MAX_BUDGET,&p)==GC_OK);
    CHECK(gc_load_homebrew(m,GC_CONTENT_DOL,image,size)==GC_OK);
    is.struct_size=sizeof(is); CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x60))==0);
    CHECK(gc_test_ai_pcm(m,pcm,&captures) && captures==0);
    gc_destroy(m);

    /* The same guest's first AI compare store must fault on the legacy interrupt profile, before any PI cause changes. */
    options.profile=GC_PROFILE_HOMEBREW_INT;
    CHECK(gc_create_homebrew_ex(&options,image,size,&m)==GC_OK);
    CHECK(gc_advance(m,8,&p)==GC_OK && p.stop==GC_MEMORY_FAULT);
    is.struct_size=sizeof(is); CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x60))==0);
    gc_destroy(m);
    return 0;
}

static int counter_model_vectors(void) {
    for(unsigned rate=0;rate<2;rate++) {
        gc_ai a={0};
        a.compare=3; a.control=1u|(rate?2u:0u);
        uint64_t period=rate?10116u:15174u;
        CHECK(ai_counter_period(&a)==period);
        ai_settle(&a,period-1); CHECK(a.count==0 && !a.pending);
        ai_settle(&a,period); CHECK(a.count==1 && !a.pending);
        ai_settle(&a,3*period); CHECK(a.count==3 && a.pending);
        CHECK(ai_next_compare_deadline(&a,3*period)==UINT64_MAX);
        CHECK(ai_write32(&a,0,1u|8u,3*period)==0);
        CHECK(!a.pending && a.count==3);
        CHECK(ai_write32(&a,0,1u|2u|32u,3*period+7)==0);
        CHECK(a.count==0 && a.anchor==3*period+7 && ai_counter_period(&a)==10116u);
    }
    gc_ai a={0}; a.control=1; a.count=UINT32_MAX-1u; a.compare=0; a.anchor=0;
    CHECK(ai_next_compare_deadline(&a,0)==2u*15174u);
    ai_settle(&a,2u*15174u); CHECK(a.count==0 && a.pending);
    CHECK(ai_write32(&a,0,9,2u*15174u)==0);
    CHECK(ai_write32(&a,12,0,2u*15174u)==0);
    CHECK(ai_next_compare_deadline(&a,2u*15174u)==2u*15174u+(UINT64_C(1)<<32)*15174u);
    for(unsigned s=0;s<2;s++)for(unsigned d=0;d<2;d++) {
        gc_ai clocks={0}; clocks.control=(s?2u:0u)|(d?64u:0u);
        CHECK(ai_counter_period(&clocks)==(s?10116u:15174u));
        CHECK(ai_dma_period(&clocks)==(d?15174u:10116u));
    }
    gc_ai whole={0},split={0};
    whole.control=split.control=3u; whole.compare=split.compare=5u;
    ai_settle(&whole,5u*10116u);
    ai_settle(&split,2u*10116u); ai_settle(&split,5u*10116u);
    CHECK(whole.count==split.count && whole.pending==split.pending && whole.anchor==split.anchor);
    gc_vi vi={0}; vi_reset(&vi);
    gc_ai tied={0}; tied.control=1; tied.compare=1; tied.anchor=vi.next_tick-GC_AI_PERIOD_SLOW;
    CHECK(ai_next_compare_deadline(&tied,0)==vi.next_tick);
    return 0;
}

static int dma_register_width_and_masks(void) {
    gc_ai a={0}; uint16_t value=0;
    CHECK(ai_write16(&a,GC_DSP_BASE+48u,UINT16_C(0xffff),0)==0);
    CHECK(a.dma_start==UINT32_C(0x03ff0000));
    CHECK(ai_write16(&a,GC_DSP_BASE+50u,UINT16_C(0xffff),0)==0);
    CHECK(a.dma_start==UINT32_C(0x03ffffe0));
    CHECK(ai_write16(&a,GC_DSP_BASE+54u,UINT16_C(0xffff),0)==0);
    CHECK(a.dma_length==0x7fff && a.dma_enabled);
    CHECK(ai_read16(&a,GC_DSP_BASE+58u,&value)==0 && value==0x7ffe);
    CHECK(ai_write16(&a,GC_DSP_BASE+10u,UINT16_C(0x154),0)==0);
    CHECK(ai_read16(&a,GC_DSP_BASE+10u,&value)==0 && value==UINT16_C(0x154));
    const gc_ai before=a;
    CHECK(ai_write16(&a,GC_DSP_BASE+10u,UINT16_C(0x214),0)!=0);
    CHECK(memcmp(&a,&before,sizeof(a))==0);
    value=UINT16_C(0xbeef);
    CHECK(ai_read16(&a,GC_DSP_BASE+52u,&value)!=0 && value==UINT16_C(0xbeef));
    return 0;
}

static int dma_physical_offset_bounds(void) {
    gc_ai a={0}; uint8_t ram[64];
    for(unsigned i=0;i<sizeof(ram);i++)ram[i]=(uint8_t)(i+1u);
    a.dma_enabled=1; a.dma_remaining=1; a.dma_current=32; a.dma_period=GC_AI_PERIOD_FAST;
    ai_dma_event(&a,ram,sizeof(ram));
    CHECK(memcmp(a.pcm,ram+32,sizeof(a.pcm))==0);
    a.dma_current=64; a.dma_remaining=1;
    ai_dma_event(&a,ram,sizeof(ram));
    CHECK(memcmp(a.pcm,(uint8_t[32]){0},sizeof(a.pcm))==0);
    CHECK(a.dma_refusals==1);
    a.dma_start=0; a.dma_current=0; a.dma_remaining=1;
    ai_dma_event(&a,ram,sizeof(ram));
    CHECK(memcmp(a.pcm,ram,sizeof(a.pcm))==0 && a.dma_refusals==1);
    return 0;
}

static int dma_reload_and_silence(void) {
    gc_ai a={0}; uint8_t ram[64],expected[32];
    for(unsigned i=0;i<sizeof(ram);i++)ram[i]=(uint8_t)(0x80u+i);
    CHECK(ai_write16(&a,GC_DSP_BASE+50u,0,30)==0);
    CHECK(ai_write16(&a,GC_DSP_BASE+54u,UINT16_C(0x8002),30)==0);
    const uint64_t first_due=a.dma_due;
    CHECK(ai_write16(&a,GC_DSP_BASE+50u,32,31)==0);
    CHECK(ai_write16(&a,GC_DSP_BASE+54u,UINT16_C(0x8001),32)==0);
    CHECK(a.dma_current==0 && a.dma_remaining==2 && a.dma_due==first_due);
    ai_dma_event(&a,ram,sizeof(ram)); memcpy(expected,ram,32);
    CHECK(memcmp(a.pcm,expected,32)==0 && a.dma_remaining==1 && a.dma_current==32 && !a.dma_status);
    ai_dma_event(&a,ram,sizeof(ram));
    CHECK(memcmp(a.pcm,ram+32,32)==0 && a.dma_status && a.dma_current==32 && a.dma_remaining==1);

    const uint64_t disabled_due=a.dma_due;
    a.pcm[0]=0xa5; CHECK(ai_write16(&a,GC_DSP_BASE+10u,UINT16_C(0x1c),disabled_due-3u)==0);
    CHECK(ai_write16(&a,GC_DSP_BASE+54u,0,disabled_due-3u)==0);
    CHECK(!a.dma_enabled && !a.dma_remaining && a.dma_due_valid && !a.dma_status);
    CHECK(a.dma_due==disabled_due && memcmp(a.pcm,(uint8_t[32]){0},32)==0);
    const uint64_t disabled_current=a.dma_current;
    CHECK(ai_dma_event(&a,NULL,0)==GC_AUDIO_SOURCE_DISABLED);
    CHECK(a.dma_current==disabled_current && !a.dma_status && a.dma_refusals==0);
    a.dma_current=UINT64_C(0x03ffffe0); a.dma_length=0;
    CHECK(ai_write16(&a,GC_DSP_BASE+54u,UINT16_C(0x8000),disabled_due+3u)==0);
    CHECK(a.dma_due_valid && !a.dma_remaining);
    const uint64_t current=a.dma_current;
    CHECK(ai_dma_event(&a,NULL,0)==GC_AUDIO_SOURCE_ZERO_LENGTH);
    CHECK(a.dma_current==current && !a.dma_status && a.dma_refusals==0);
    CHECK(memcmp(a.pcm,(uint8_t[32]){0},32)==0);
    return 0;
}

static int dma_deadline_overflow(void) {
    gc_ai a={0}; const uint64_t delay=8u*GC_AI_PERIOD_FAST;
    CHECK(ai_write16(&a,GC_DSP_BASE+54u,UINT16_C(0x8001),UINT64_MAX-delay+1u)==0);
    CHECK(a.dma_enabled && !a.dma_due_valid && a.dma_due==UINT64_MAX);
    a.dma_due=UINT64_MAX-1u; a.dma_due_valid=1; a.dma_period=GC_AI_PERIOD_FAST;
    a.dma_scheduled_period=GC_AI_PERIOD_FAST;
    a.dma_current=0; a.dma_remaining=1; a.dma_enabled=1;
    uint8_t ram[32]={0}; ai_dma_event(&a,ram,sizeof(ram));
    CHECK(!a.dma_due_valid && a.dma_due==UINT64_MAX && a.dma_status);
    return 0;
}

static int dma_rate_change_preserves_pending_deadline(void) {
    gc_ai a={0};
    CHECK(ai_write16(&a,GC_DSP_BASE+48u,0,30)==0);
    CHECK(ai_write16(&a,GC_DSP_BASE+50u,0,30)==0);
    CHECK(ai_write16(&a,GC_DSP_BASE+54u,UINT16_C(0x8002),30)==0);
    const uint64_t due=a.dma_due;
    CHECK(due==30u+8u*GC_AI_PERIOD_FAST);
    CHECK(ai_write32(&a,0,64u,100)==0);
    CHECK(a.dma_due==due);
    CHECK(a.dma_period==GC_AI_PERIOD_SLOW);
    return 0;
}

static int scheduler_tie_order_and_splits(void) {
    static const uint32_t chunks[3][6]={{4096,1104,0,0,0,0},{1000,1000,1000,1000,1000,200},{1,4095,1000,104,0,0}};
    static const size_t counts[3]={2,6,4};
    uint8_t pcm[3][32],order[8]; uint64_t captures[3],anchor[3],events[3],slices[3];
    uint32_t ai_count[3],compare[3],control[3],pi_intsr[3],pending[3];
    for(unsigned s=0;s<3;s++) {
        gc_machine *m=NULL; gc_progress p; gc_interrupt_state is={.struct_size=sizeof(is)};
        CHECK(create((gc_profile_id)5,&m));
        CHECK(gc_test_ai_schedule_tie(m));
        for(size_t i=0;i<counts[s];i++)CHECK(gc_advance(m,chunks[s][i],&p)==GC_OK);
        CHECK(gc_test_ai_snapshot(m,&ai_count[s],&compare[s],&control[s],&anchor[s],&events[s],&slices[s]));
        CHECK(gc_test_ai_pcm(m,pcm[s],&captures[s]));
        CHECK(gc_read_interrupt_state(m,&is)==GC_OK); pi_intsr[s]=is.pi_intsr; pending[s]=is.pending;
        if(s==0) {
            CHECK(gc_test_ai_order(m,order,sizeof(order))==3);
            CHECK(order[0]==GC_TEST_AI_COMPARE_EVENT && order[1]==GC_TEST_AI_DMA_EVENT && order[2]==GC_TEST_AI_VI_EVENT);
        }
        gc_destroy(m);
    }
    for(unsigned s=1;s<3;s++) {
        CHECK(ai_count[s]==ai_count[0] && compare[s]==compare[0] && control[s]==control[0]);
        CHECK(anchor[s]==anchor[0] && events[s]==events[0]);
        CHECK(pi_intsr[s]==pi_intsr[0] && pending[s]==pending[0]);
        CHECK(slices[s]<=counts[s]+2u);
        CHECK(captures[s]==captures[0] && memcmp(pcm[s],pcm[0],sizeof(pcm[0]))==0);
    }
    CHECK(events[0]==1 && captures[0]==1);
    CHECK((pi_intsr[0]&UINT32_C(0x60))==UINT32_C(0x60));
    return 0;
}

static int scheduler_guest_deadline_stores(void) {
    gc_machine *m=NULL; gc_progress p; uint8_t order[8],pcm[32]; uint64_t captures=0;
    uint32_t count=0,compare=0,control=0; uint64_t anchor=0,events=0,slices=0;
    CHECK(create((gc_profile_id)5,&m)); CHECK(gc_test_ai_schedule_target_store(m));
    CHECK(gc_advance(m,1,&p)==GC_OK && p.retired==1 && p.stop==GC_BUDGET_EXHAUSTED);
    CHECK(gc_test_ai_snapshot(m,&count,&compare,&control,&anchor,&events,&slices));
    CHECK(compare==1 && events==1);
    CHECK(gc_test_ai_order(m,order,sizeof(order))==3 && order[0]==GC_TEST_AI_COMPARE_EVENT &&
          order[1]==GC_TEST_AI_DMA_EVENT && order[2]==GC_TEST_AI_VI_EVENT);
    gc_destroy(m); m=NULL;

    CHECK(create((gc_profile_id)5,&m)); CHECK(gc_test_ai_schedule_write_at_capture(m));
    CHECK(gc_advance(m,1,&p)==GC_OK && p.retired==1 && p.stop==GC_BUDGET_EXHAUSTED);
    CHECK(gc_test_ai_pcm(m,pcm,&captures) && captures==1);
    const uint8_t written[4]={0x11,0x22,0x33,0x44};
    for(unsigned i=0;i<sizeof(pcm);i++)
        CHECK(pcm[i]==(i<sizeof(written)?written[i]:(uint8_t)(i*7u+1u)));
    uint64_t current=0,refusals=0,due=0; uint32_t remaining=0,status=0;
    CHECK(gc_test_ai_dma_snapshot(m,&current,&remaining,&status,&refusals,&due));
    CHECK(current==0 && remaining==1 && status==1 && refusals==0 && due==2u*8u*GC_AI_PERIOD_FAST);
    CHECK(gc_test_ai_order(m,order,sizeof(order))==1 && order[0]==GC_TEST_AI_DMA_EVENT);
    gc_destroy(m);
    return 0;
}

static int scheduler_interrupt_settles_only_at_boundaries(void) {
    gc_machine *m=NULL; gc_progress p; gc_registers regs; gc_interrupt_state is={.struct_size=sizeof(is)};
    CHECK(create((gc_profile_id)5,&m));
    CHECK(gc_test_ai_enable_interrupt_hot_path(m));
    CHECK(gc_advance(m,1000,&p)==GC_OK && p.retired==1000 && p.stop==GC_BUDGET_EXHAUSTED);
    CHECK(gc_test_ai_settle_calls(m)==2);
    gc_destroy(m); m=NULL;

    for(unsigned form=0;form<3u;form++) {
        is=(gc_interrupt_state){.struct_size=sizeof(is)};
        CHECK(create((gc_profile_id)5,&m));
        CHECK(gc_test_ai_schedule_earlier_compare_store(m,form));
        CHECK(gc_advance(m,2,&p)==GC_OK && p.retired==2 && p.stop==GC_BUDGET_EXHAUSTED);
        CHECK(gc_read_interrupt_state(m,&is)==GC_OK && is.taken_external==1 && (is.pi_intsr&UINT32_C(0x20))!=0);
        CHECK(is.srr0==UINT32_C(0x80000104));
        CHECK(gc_read_registers(m,&regs)==GC_OK && regs.pc==UINT32_C(0x80000504));
        CHECK(regs.gpr[7]==0 && regs.gpr[8]==1);
        if(form) CHECK(regs.gpr[3]==GC_AI_BASE+12u);
        gc_destroy(m); m=NULL;
    }

    is=(gc_interrupt_state){.struct_size=sizeof(is)};
    CHECK(create((gc_profile_id)5,&m));
    CHECK(gc_test_ai_schedule_control_enable_store(m));
    const uint32_t budget=(uint32_t)(GC_AI_PERIOD_FAST/GC_TICKS_PER_RETIRED)+1u;
    CHECK(gc_advance(m,budget,&p)==GC_OK && p.retired==budget && p.stop==GC_BUDGET_EXHAUSTED);
    CHECK(gc_read_interrupt_state(m,&is)==GC_OK && is.taken_external==1 && (is.pi_intsr&UINT32_C(0x20))!=0);
    CHECK(is.srr0==UINT32_C(0x80000104));
    CHECK(gc_read_registers(m,&regs)==GC_OK && regs.pc==UINT32_C(0x80000504) && regs.gpr[8]==1);
    gc_destroy(m);
    return 0;
}

int main(void) {
    active="ai_dma_register_width_and_masks";
    if(dma_register_width_and_masks())return 1;
    active="ai_dma_physical_offset_bounds";
    if(dma_physical_offset_bounds())return 1;
    active="ai_dma_reload_and_silence";
    if(dma_reload_and_silence())return 1;
    active="ai_dma_deadline_overflow";
    if(dma_deadline_overflow())return 1;
    active="ai_dma_rate_change_preserves_pending_deadline";
    if(dma_rate_change_preserves_pending_deadline())return 1;
    active="ai_scheduler_tie_order_and_splits";
    if(scheduler_tie_order_and_splits())return 1;
    active="ai_guest_interrupt_handlers";
    if(ai_guest_interrupt_handlers())return 1;
    active="ai_wrong_width_guest_refusal";
    if(ai_wrong_width_guest_refusal())return 1;
    active="ai_scheduler_guest_deadline_stores";
    if(scheduler_guest_deadline_stores())return 1;
    active="ai_scheduler_interrupt_settles_only_at_boundaries";
    if(scheduler_interrupt_settles_only_at_boundaries())return 1;
    active="ai_counter_model_vectors";
    if(counter_model_vectors())return 1;
    if (profile_five_is_additive()) return 1;
    active="ai_guest_compare_dma";
    if (guest_compare_dma()) return 1;
    active="ai_lifecycle_legacy_refusal";
    if (lifecycle_and_legacy_refusal()) return 1;
    printf("PASS ai_api: %u checks\n", checks);
    return 0;
}
