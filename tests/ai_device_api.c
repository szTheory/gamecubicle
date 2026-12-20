/* Standalone Phase 23d device inventory. Expected model periods are independently
 * tied to the frozen vectors; all expected device outcomes below are literals. */
#include "gamecubicle/gamecubicle.h"
#include "test_ai.h"
#include "ai.h"
#include <stdio.h>
#include <string.h>

#define AI_FAST_SAMPLE_PERIOD 0x2784u /* ref:rate.bits_2.0 */
#define AI_FAST_DMA_BLOCK_PERIOD 0x13c20u /* ref:rate.bits_2.2 */
_Static_assert(AI_FAST_SAMPLE_PERIOD == 10116u && AI_FAST_DMA_BLOCK_PERIOD == 80928u,
               "frozen AI model-1 period literals");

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
static uint32_t stb(unsigned rs,unsigned ra,int d){return (38u<<26)|(rs<<21)|(ra<<16)|((uint32_t)d&0xffffu);}
static uint32_t lwz(unsigned rt,unsigned ra,int d){return (32u<<26)|(rt<<21)|(ra<<16)|((uint32_t)d&0xffffu);}
static uint32_t lhz(unsigned rt,unsigned ra,int d){return (40u<<26)|(rt<<21)|(ra<<16)|((uint32_t)d&0xffffu);}
static uint32_t lbz(unsigned rt,unsigned ra,int d){return (34u<<26)|(rt<<21)|(ra<<16)|((uint32_t)d&0xffffu);}
static uint32_t addi(unsigned rt,unsigned ra,int d){return (14u<<26)|(rt<<21)|(ra<<16)|((uint32_t)d&0xffffu);}

static void put_be32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}
static void put_be16(uint8_t *p, uint16_t v) { p[0]=(uint8_t)(v>>8); p[1]=(uint8_t)v; }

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

static size_t ai_interrupt_guest_image(uint8_t *image, uint32_t ai_control,
                                       uint16_t dspcsr_control, uint32_t pi_mask,
                                       int enable_ee) {
    uint32_t w[32]; size_t n=0;
    w[n++]=lis(3,0xcc00); w[n++]=ori(3,3,0x6c00);
    w[n++]=li(4,3); w[n++]=stw(4,3,12); w[n++]=li(4,(int)ai_control); w[n++]=stw(4,3,0);
    w[n++]=lis(3,0xcc00); w[n++]=ori(3,3,0x5000);
    w[n++]=li(4,0x8000); w[n++]=sth(4,3,48); w[n++]=li(4,0x3200); w[n++]=sth(4,3,50);
    w[n++]=li(4,0x8001); w[n++]=sth(4,3,54); w[n++]=li(4,(int)dspcsr_control); w[n++]=sth(4,3,10);
    w[n++]=lis(3,0xcc00); w[n++]=ori(3,3,0x3000); w[n++]=li(4,(int)pi_mask); w[n++]=stw(4,3,4);
    if (enable_ee) {
        w[n++]=lis(4,0); w[n++]=ori(4,4,0x8000); w[n++]=UINT32_C(0x7c800124);
    }
    w[n++]=UINT32_C(0x48000000);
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
    const size_t size=ai_interrupt_guest_image(image,5u,UINT16_C(0x14),UINT32_C(0x60),1);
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

static int ai_guest_interrupt_masks(void) {
    static const struct {
        uint32_t ai_control;
        uint16_t dspcsr_control;
        uint32_t pi_mask;
        int enable_ee;
        uint32_t expected_sources;
        uint32_t expected_mask;
    } cases[] = {
        /* Both device sources are enabled, but PI masks both from delivery. */
        {5u, UINT16_C(0x14), 0u, 1, UINT32_C(0x60), 0u},
        /* The compare still occurs, but the AI device mask suppresses its cause. */
        {1u, UINT16_C(0x14), UINT32_C(0x60), 0, UINT32_C(0x40), UINT32_C(0x60)},
        /* DMA still completes, but the AID device mask suppresses its cause. */
        {5u, UINT16_C(0x04), UINT32_C(0x60), 0, UINT32_C(0x20), UINT32_C(0x60)}
    };
    for (size_t c=0;c<sizeof(cases)/sizeof(cases[0]);c++) {
        uint8_t image[IMAGE_BYTES];
        const size_t size=ai_interrupt_guest_image(image,cases[c].ai_control,
            cases[c].dspcsr_control,cases[c].pi_mask,cases[c].enable_ee);
        gc_create_options options={sizeof(options),0,GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_DOL};
        gc_machine *m=NULL; gc_progress p; gc_interrupt_state is={.struct_size=sizeof(is)};
        uint32_t count=0,compare=0,control=0,status=0,remaining=0;
        uint64_t anchor=0,compare_events=0,slices=0,current=0,refusals=0,due=0;
        CHECK(gc_create_homebrew_ex(&options,image,size,&m)==GC_OK);
        for (unsigned i=0;i<4000;i++) {
            CHECK(gc_advance(m,8,&p)==GC_OK && p.stop==GC_BUDGET_EXHAUSTED);
            CHECK(gc_test_ai_snapshot(m,&count,&compare,&control,&anchor,&compare_events,&slices));
            CHECK(gc_test_ai_dma_snapshot(m,&current,&remaining,&status,&refusals,&due));
            if (compare_events && status) break;
        }
        CHECK(compare_events && status);
        CHECK(gc_read_interrupt_state(m,&is)==GC_OK);
        CHECK((is.pi_intsr&UINT32_C(0x60))==cases[c].expected_sources);
        CHECK(is.pi_intmr==cases[c].expected_mask);
        CHECK(is.taken_external==0);
        CHECK(!!(is.pending&GC_INT_EXTERNAL_PENDING)==
              !!(cases[c].expected_sources&cases[c].expected_mask));
        gc_destroy(m);
    }
    return 0;
}

static int create(gc_profile_id profile, gc_machine **out) {
    uint8_t image[IMAGE_BYTES];
    const size_t size = dol_image(image);
    if (profile == GC_PROFILE_SYNTHETIC)
        return gc_create(image + 0x100, 4u, out) == GC_OK;
    const gc_create_options options = {sizeof(options), 0, profile, GC_CONTENT_DOL};
    return gc_create_homebrew_ex(&options, image, size, out) == GC_OK;
}

static int legacy_profiles_refuse_ai(void) {
    static const gc_profile_id profiles[]={GC_PROFILE_SYNTHETIC,GC_PROFILE_HOMEBREW,
        GC_PROFILE_HOMEBREW_VI,GC_PROFILE_HOMEBREW_SI,GC_PROFILE_HOMEBREW_INT};
    uint32_t words[]={lis(3,0xcc00),ori(3,3,0x6c00),li(4,3),stw(4,3,12),UINT32_C(0x48000000)};
    uint8_t code[sizeof(words)],image[IMAGE_BYTES];
    for(size_t i=0;i<sizeof(words)/sizeof(words[0]);i++)put_be32(code+i*4,words[i]);
    memset(image,0,sizeof(image));
    put_be32(image+0,0x100); put_be32(image+0x48,ENTRY); put_be32(image+0x90,sizeof(code));
    put_be32(image+0xe0,ENTRY); memcpy(image+0x100,code,sizeof(code));
    for(size_t i=0;i<sizeof(profiles)/sizeof(profiles[0]);i++) {
        char case_name[32];
        (void)snprintf(case_name,sizeof(case_name),"legacy_profile_%u",(unsigned)profiles[i]);
        active=case_name;
        gc_machine *m=NULL; gc_progress p; gc_interrupt_state is={.struct_size=sizeof(is)};
        if (profiles[i]==GC_PROFILE_SYNTHETIC) CHECK(gc_create(code,sizeof(code),&m)==GC_OK);
        else {
            gc_create_options options={sizeof(options),0,profiles[i],GC_CONTENT_DOL};
            CHECK(gc_create_homebrew_ex(&options,image,0x100+sizeof(code),&m)==GC_OK);
        }
        CHECK(gc_advance(m,8,&p)==GC_OK && p.stop==GC_MEMORY_FAULT && p.retired==3);
        /* Only the legacy interrupt profile exposes PI state; others prove refusal by the memory fault. */
        if (profiles[i]==GC_PROFILE_HOMEBREW_INT) {
            CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x60))==0);
        }
        gc_destroy(m);
    }
    active="ai_profile_caps";
    return 0;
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
    if (legacy_profiles_refuse_ai()) return 1;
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

static int advance_exact(gc_machine *m, uint32_t retired, uint32_t chunk) {
    while (retired) {
        const uint32_t budget = retired < chunk ? retired : chunk;
        gc_progress p;
        CHECK(gc_advance(m, budget, &p) == GC_OK && p.stop == GC_BUDGET_EXHAUSTED &&
              p.retired == budget);
        retired -= budget;
    }
    return 0;
}

static int guest_pcm_pull(void) {
    /* tracer.partial: program two original tape blocks at tick 30. */
    const uint32_t words[] = {
        lis(3, 0xcc00), ori(3, 3, 0x5000), li(4, 0), sth(4, 3, 48),
        li(4, 0x3200), sth(4, 3, 50), li(4, 0x8002),
        UINT32_C(0x60000000), UINT32_C(0x60000000), UINT32_C(0x60000000),
        sth(4, 3, 54), UINT32_C(0x48000000)
    };
    uint8_t image[IMAGE_BYTES];
    (void)dol_image(image);
    put_be32(image + 0x90, 0x140u);
    for (size_t i = 0; i < sizeof(words) / sizeof(words[0]); ++i)
        put_be32(image + 0x100u + i * 4u, words[i]);
    for (unsigned i = 0; i < 16u; ++i) {
        const unsigned n = 125u + i;
        put_be16(image + 0x200u + i * 4u, (uint16_t)(n << 8));
        put_be16(image + 0x202u + i * 4u, (uint16_t)((n < 128u ? 0xc000u : 0x4000u) + n));
    }
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_DOL};
    gc_machine *m = NULL;
    CHECK(gc_create_homebrew_ex(&options, image, 0x240u, &m) == GC_OK);
    gc_audio_info stream = {.struct_size = sizeof(stream)};
    CHECK(gc_query_audio(m, &stream) == GC_OK);
    CHECK(stream.generation == 1 && stream.capacity_frames == 16384 && stream.oldest_serial == 0 &&
          stream.end_serial == 0 && stream.refused_blocks == 0);
    if (advance_exact(m, 26985, GC_MAX_BUDGET)) return 1;
    CHECK(gc_query_audio(m, &stream) == GC_OK && stream.end_serial == 0);
    if (advance_exact(m, 1, 1)) return 1;
    CHECK(gc_query_audio(m, &stream) == GC_OK && stream.end_serial == 8 && stream.refused_blocks == 0);

    const gc_audio_cursor a = {stream.generation, 3}, b = {stream.generation, 0};
    gc_audio_read_info first = {.struct_size = sizeof(first)}, other = {.struct_size = sizeof(other)};
    int16_t samples[] = {11, 11, 11, 11, 11, 11};
    static const int16_t partial[] = {-32768, 16512, -32512, 16513, 11, 11};
    CHECK(gc_read_audio(m, a, &first, samples, 2) == GC_OK);
    CHECK(first.frames_read == 2 && first.source_kind == GC_AUDIO_SOURCE_PCM &&
          first.rate_numerator == 486000000 && first.ticks_per_frame == 10116 && first.reserved == 0 &&
          first.first_frame_serial == 3 && first.first_frame_tick == 40494 &&
          first.next_serial == 5 && first.lost_frames == 0);
    CHECK(memcmp(samples, partial, sizeof(partial)) == 0);
    CHECK(gc_read_audio(m, b, &other, samples, 1) == GC_OK && other.frames_read == 1 &&
          other.first_frame_serial == 0 && other.first_frame_tick == 10146 && other.next_serial == 1);
    CHECK(samples[0] == 32000 && samples[1] == -16259);
    CHECK(gc_read_audio(m, a, &other, samples, 2) == GC_OK && memcmp(&other, &first, sizeof(first)) == 0);
    CHECK(memcmp(samples, partial, sizeof(partial)) == 0);
    CHECK(gc_read_audio(m, a, &other, NULL, 0) == GC_OK);
    CHECK(other.frames_read == 0 && other.source_kind == GC_AUDIO_SOURCE_NONE &&
          other.rate_numerator == 0 && other.ticks_per_frame == 0 && other.reserved == 0 &&
          other.first_frame_serial == 0 && other.first_frame_tick == 0 &&
          other.next_serial == 3 && other.lost_frames == 0);
    gc_destroy(m);
    return 0;
}

static size_t audio_clock_guest(uint8_t *image) {
    const uint32_t setup[] = {
        lis(3, 0xcc00), ori(3, 3, 0x5000), lis(4, 0xcc00), ori(4, 4, 0x6c00),
        lis(5, 0xcc00), ori(5, 5, 0x3000), li(6, 0x14), sth(6, 3, 10),
        li(8, 0x8001), li(9, 0x1c), li(10, 0x40), li(11, 0), li(12, 0x8000),
        li(13, 0x180), stw(10, 5, 4)
    };
    const struct { uint32_t tick, word; } program[] = {
        {80940, sth(8, 3, 54)},  /* enable after reset-idle block; re-anchor at 80940 */
        {161865, stw(10, 4, 0)}, /* slow rate in the last instruction before capture */
        {161868, stw(11, 4, 0)}, /* fast rate in the first instruction after capture */
        {364182, sth(9, 3, 10)}, /* clear completion before the disabled deadline */
        {364185, sth(11, 3, 54)},
        {364188, stw(10, 4, 0)}, /* new programmed rate while disabled */
        {445128, sth(12, 3, 54)}, /* enable an empty buffer and re-anchor at the slow rate */
        {566523, sth(11, 3, 54)},
        {566526, sth(13, 3, 48)}, /* DMA start at the first byte above MEM1 */
        {566529, sth(8, 3, 54)},
        {687921, 0}               /* sticky unsupported stop, after invalid capture */
    };
    (void)dol_image(image);
    size_t n = 0;
    for (size_t i = 0; i < sizeof(setup) / sizeof(setup[0]); ++i)
        put_be32(image + 0x100u + 4u * n++, setup[i]);
    uint32_t tick = (uint32_t)n * 3u;
    for (size_t i = 0; i < sizeof(program) / sizeof(program[0]); ++i) {
        const uint32_t gap = (program[i].tick - tick) / 3u;
        if (gap >= 4u) {
            const uint32_t count = gap - 3u;
            put_be32(image + 0x100u + 4u * n++, lis(7, count >> 16));
            put_be32(image + 0x100u + 4u * n++, ori(7, 7, count & 0xffffu));
            put_be32(image + 0x100u + 4u * n++, UINT32_C(0x7ce903a6)); /* mtctr r7 */
            put_be32(image + 0x100u + 4u * n++, UINT32_C(0x42000000)); /* bdnz . */
        } else for (uint32_t j = 0; j < gap; ++j)
            put_be32(image + 0x100u + 4u * n++, UINT32_C(0x60000000));
        put_be32(image + 0x100u + 4u * n++, program[i].word);
        tick = program[i].tick + 3u;
    }
    put_be32(image + 0x90, (uint32_t)n * 4u);
    return 0x100u + n * 4u;
}

static int audio_zero_run(const gc_machine *m, uint64_t serial, uint32_t frames,
                          uint32_t kind, uint64_t first_tick, uint32_t period) {
    gc_audio_read_info read = {.struct_size = sizeof(read)};
    int16_t pcm[36];
    const size_t count = sizeof(pcm) / sizeof(pcm[0]);
    for (size_t i = 0; i < count; ++i) pcm[i] = 123;
    CHECK(gc_read_audio(m, (gc_audio_cursor){1, serial}, &read, pcm, count / 2u) == GC_OK);
    if (read.first_frame_tick != first_tick || read.ticks_per_frame != period)
        fprintf(stderr, "%s serial %llu: tick %llu, period %u (expected %llu, %u)\n", active,
                (unsigned long long)serial, (unsigned long long)read.first_frame_tick, read.ticks_per_frame,
                (unsigned long long)first_tick, period);
    CHECK(read.first_frame_tick == first_tick && read.ticks_per_frame == period);
    CHECK(read.frames_read == frames && read.first_frame_serial == serial && read.next_serial == serial + frames &&
          read.source_kind == kind && read.lost_frames == 0 && read.rate_numerator == 486000000);
    for (size_t i = 0; i < count; ++i) CHECK(pcm[i] == (i < 2u * frames ? 0 : 123));
    return 0;
}

static int guest_audio_clock(void) {
    /* Exact block deadlines and samples derived from DMA.program, DMA.capture and the frozen rates. */
    static const struct { uint32_t tick, end_serial, cause; } edges[] = {
        {80928, 8, 0}, {161868, 16, 0x40}, {283260, 24, 0x40}, {364188, 32, 0},
        {445116, 40, 0}, {566520, 48, 0}, {687921, 56, 0x40}
    };
    static const uint32_t chunks[] = {4096, 997};
    uint8_t image[IMAGE_BYTES];
    const size_t size = audio_clock_guest(image);
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_DOL};
    for (size_t split = 0; split < sizeof(chunks) / sizeof(chunks[0]); ++split) {
        gc_machine *m = NULL;
        uint32_t tick = 0;
        gc_audio_info stream = {.struct_size = sizeof(stream)};
        gc_interrupt_state intr = {.struct_size = sizeof(intr)};
        CHECK(gc_create_homebrew_ex(&options, image, size, &m) == GC_OK);
        for (size_t i = 0; i < sizeof(edges) / sizeof(edges[0]); ++i) {
            const uint32_t before = edges[i].tick - 3u;
            if (advance_exact(m, (before - tick) / 3u, chunks[split])) return 1;
            CHECK(gc_query_audio(m, &stream) == GC_OK && stream.end_serial == edges[i].end_serial - 8u);
            if (advance_exact(m, 1, 1)) return 1;
            tick = edges[i].tick;
            CHECK(gc_query_audio(m, &stream) == GC_OK);
            if (stream.end_serial != edges[i].end_serial)
                fprintf(stderr, "%s tick %u: end serial %llu (expected %u)\n", active, tick,
                        (unsigned long long)stream.end_serial, edges[i].end_serial);
            CHECK(stream.end_serial == edges[i].end_serial);
            CHECK(gc_read_interrupt_state(m, &intr) == GC_OK && (intr.pi_intsr & 0x60u) == edges[i].cause &&
                  intr.pi_intmr == 0x40u);
        }
        CHECK(stream.refused_blocks == 1);
        if (audio_zero_run(m, 0, 8, GC_AUDIO_SOURCE_DISABLED, 10116, 10116) ||
            audio_zero_run(m, 8, 8, GC_AUDIO_SOURCE_PCM, 91056, 10116) ||
            audio_zero_run(m, 16, 8, GC_AUDIO_SOURCE_PCM, 177042, 15174) ||
            audio_zero_run(m, 24, 16, GC_AUDIO_SOURCE_DISABLED, 293376, 10116) ||
            audio_zero_run(m, 40, 8, GC_AUDIO_SOURCE_ZERO_LENGTH, 460302, 15174)) return 1;
        gc_progress p;
        CHECK(gc_advance(m, chunks[split], &p) == GC_OK && p.stop == GC_UNSUPPORTED && p.retired == 0);
        CHECK(gc_advance(m, chunks[split], &p) == GC_OK && p.stop == GC_UNSUPPORTED && p.retired == 0);
        gc_guest_time stopped_time = {.struct_size = sizeof(stopped_time)};
        CHECK(gc_read_guest_time(m, &stopped_time) == GC_OK && stopped_time.ticks == tick);
        gc_audio_info stopped = {.struct_size = sizeof(stopped)};
        CHECK(gc_query_audio(m, &stopped) == GC_OK && memcmp(&stream, &stopped, sizeof(stream)) == 0);
        if (audio_zero_run(m, 48, 8, GC_AUDIO_SOURCE_INVALID, 581703, 15174)) return 1;
        gc_audio_read_info empty = {.struct_size = sizeof(empty)};
        int16_t tail[2] = {123, 123};
        CHECK(gc_read_audio(m, (gc_audio_cursor){1, 56}, &empty, tail, 1) == GC_OK &&
              empty.frames_read == 0 && empty.next_serial == 56 && empty.source_kind == GC_AUDIO_SOURCE_NONE &&
              tail[0] == 123 && tail[1] == 123);
        gc_destroy(m);
    }
    return 0;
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

static size_t ai_elf_image(uint8_t *elf,const uint8_t *dol) {
    const size_t text_size=0x240u, text_offset=84u;
    memset(elf,0,text_offset+text_size);
    elf[0]=0x7f; elf[1]='E'; elf[2]='L'; elf[3]='F';
    elf[4]=1; elf[5]=2; elf[6]=1;
    put_be16(elf+16,2); put_be16(elf+18,20); put_be32(elf+20,1);
    put_be32(elf+24,ENTRY); put_be32(elf+28,52);
    put_be16(elf+40,52); put_be16(elf+42,32); put_be16(elf+44,1);
    put_be32(elf+52,1); put_be32(elf+56,(uint32_t)text_offset);
    put_be32(elf+60,ENTRY); put_be32(elf+64,ENTRY);
    put_be32(elf+68,(uint32_t)text_size); put_be32(elf+72,(uint32_t)text_size);
    put_be32(elf+76,5); put_be32(elf+80,4);
    memcpy(elf+text_offset,dol+0x100,text_size);
    return text_offset+text_size;
}

static int profile5_elf_lifecycle(void) {
    uint8_t dol[IMAGE_BYTES],elf[0x400],pcm[32]; uint64_t captures=0;
    const size_t dol_size=ai_guest_image(dol),elf_size=ai_elf_image(elf,dol);
    gc_create_options options={sizeof(options),0,GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_ELF};
    gc_machine *m=NULL; gc_progress p; gc_interrupt_state is={.struct_size=sizeof(is)};
    CHECK(gc_create_homebrew_ex(&options,elf,elf_size,&m)==GC_OK);
    for(unsigned i=0;i<5;i++) CHECK(gc_advance(m,GC_MAX_BUDGET,&p)==GC_OK);
    CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x20))!=0);
    CHECK(gc_reset(m)==GC_OK);
    is.struct_size=sizeof(is); CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x60))==0);
    CHECK(gc_test_ai_pcm(m,pcm,&captures) && captures==0);
    for(unsigned i=0;i<5;i++) CHECK(gc_advance(m,GC_MAX_BUDGET,&p)==GC_OK);
    CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x20))!=0);
    CHECK(gc_load_homebrew(m,GC_CONTENT_ELF,elf,elf_size)==GC_OK);
    is.struct_size=sizeof(is); CHECK(gc_read_interrupt_state(m,&is)==GC_OK && (is.pi_intsr&UINT32_C(0x60))==0);
    CHECK(gc_test_ai_pcm(m,pcm,&captures) && captures==0);
    CHECK(gc_advance(m,GC_MAX_BUDGET,&p)==GC_OK && p.stop==GC_BUDGET_EXHAUSTED);
    gc_destroy(m);
    (void)dol_size;
    return 0;
}

static int counter_model_vectors(void) {
    for(unsigned sfr=0;sfr<2;sfr++)for(unsigned dfr=0;dfr<2;dfr++) {
        gc_ai clocks={0};
        CHECK(ai_write32(&clocks,0,1u|(sfr?2u:0u)|(dfr?64u:0u),0)==0);
        CHECK(ai_counter_period(&clocks)==(sfr?10116u:15174u));
        CHECK(ai_dma_period(&clocks)==(dfr?15174u:10116u));
    }
    return 0;
}

static int compare_model_edges(void) {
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
    static const uint16_t refused_dspcsr[]={
        UINT16_C(0x155), /* mixed supported fields plus refused low operation bit 0 */
        UINT16_C(0x156), /* mixed supported fields plus refused low operation bit 1 */
        UINT16_C(0x354), /* mixed supported fields plus refused reserved high bit */
        UINT16_C(0x150), /* AID masks without the required halted state */
        UINT16_C(0x214)  /* the original mixed supported/unsupported case */
    };
    for (size_t i=0;i<sizeof(refused_dspcsr)/sizeof(refused_dspcsr[0]);i++) {
        CHECK(ai_write16(&a,GC_DSP_BASE+10u,refused_dspcsr[i],0)!=0);
        CHECK(memcmp(&a,&before,sizeof(a))==0);
    }
    value=UINT16_C(0xbeef);
    CHECK(ai_read16(&a,GC_DSP_BASE+52u,&value)!=0 && value==UINT16_C(0xbeef));
    return 0;
}

static int dsp_guest_width_and_hole_refusals(void) {
    static const struct { const char *name; unsigned kind; } accesses[]={
        {"dsp_8bit_read",0u},{"dsp_8bit_write",1u},
        {"dsp_32bit_read",2u},{"dsp_32bit_write",3u},
        {"dsp_hole_read",4u},{"dsp_hole_write",5u}
    };
    for (size_t c=0;c<sizeof(accesses)/sizeof(accesses[0]);c++) {
        uint32_t words[32]; size_t n=0;
        words[n++]=lis(3,0xcc00); words[n++]=ori(3,3,0x5000);
        words[n++]=li(4,0x1230); words[n++]=sth(4,3,50);
        words[n++]=li(4,0x8002); words[n++]=sth(4,3,54);
        words[n++]=li(4,0x14); words[n++]=sth(4,3,10);
        words[n++]=li(8,0x55aa); words[n++]=lis(4,0x1234); words[n++]=ori(4,4,0x5678);
        const size_t faulting_instruction=n;
        switch (accesses[c].kind) {
        case 0: words[n++]=lbz(8,3,54); break;
        case 1: words[n++]=stb(4,3,54); break;
        case 2: words[n++]=lwz(8,3,54); break;
        case 3: words[n++]=stw(4,3,54); break;
        case 4: words[n++]=lhz(8,3,52); break;
        default: words[n++]=sth(4,3,52); break;
        }
        words[n++]=UINT32_C(0x48000000);
        uint8_t image[IMAGE_BYTES]; memset(image,0,sizeof(image));
        put_be32(image+0,0x100); put_be32(image+0x48,ENTRY);
        put_be32(image+0x90,(uint32_t)(n*4u)); put_be32(image+0xe0,ENTRY);
        for (size_t i=0;i<n;i++) put_be32(image+0x100+i*4u,words[i]);
        gc_create_options options={sizeof(options),0,GC_PROFILE_HOMEBREW_AUDIO,GC_CONTENT_DOL};
        gc_machine *m=NULL; gc_progress p; gc_registers regs={0};
        CHECK(gc_create_homebrew_ex(&options,image,0x100+n*4u,&m)==GC_OK);
        gc_status advance=gc_advance(m,GC_MAX_BUDGET,&p);
        /* lbz is not in the current PPC subset; all other malformed forms reach a refusing MMIO path. */
        const gc_stop expected_stop=accesses[c].kind==0u ? GC_UNSUPPORTED : GC_MEMORY_FAULT;
        if (advance!=GC_OK || p.stop!=expected_stop || p.retired!=faulting_instruction ||
            p.instruction!=words[faulting_instruction])
            fprintf(stderr,"%s: status=%u stop=%u retired=%u expected=%zu pc=%08x instruction=%08x\n",
                accesses[c].name,(unsigned)advance,(unsigned)p.stop,p.retired,faulting_instruction,p.pc,p.instruction);
        CHECK(advance==GC_OK && p.stop==expected_stop && p.retired==faulting_instruction &&
              p.instruction==words[faulting_instruction]);
        uint64_t current=0,refusals=0,due=0; uint32_t remaining=0,status=0;
        CHECK(gc_test_ai_dma_snapshot(m,&current,&remaining,&status,&refusals,&due));
        const uint64_t expected_due=15u+8u*GC_AI_PERIOD_FAST;
        if (!(current==0x1220u && remaining==2u && status==0u && refusals==0u &&
              due==expected_due))
            fprintf(stderr,"%s state: current=%llx remaining=%u status=%u refusals=%llu due=%llu\n",
                accesses[c].name,(unsigned long long)current,remaining,status,
                (unsigned long long)refusals,(unsigned long long)due);
        CHECK(current==0x1220u && remaining==2u && status==0u && refusals==0u &&
              due==expected_due);
        if (accesses[c].kind==0u || accesses[c].kind==2u || accesses[c].kind==4u) {
            CHECK(gc_read_registers(m,&regs)==GC_OK && regs.gpr[8]==UINT32_C(0x55aa));
        }
        gc_destroy(m);
    }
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
    gc_ai a={0}; uint8_t ram[96],expected[32];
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

static int dma_startup_latch(void) {
    gc_ai a={0};
    CHECK(ai_write16(&a,GC_DSP_BASE+50u,0,30)==0);
    CHECK(ai_write16(&a,GC_DSP_BASE+54u,UINT16_C(0x8002),30)==0);
    CHECK(a.dma_enabled && a.dma_current==0 && a.dma_remaining==2 &&
          a.dma_due==30u+8u*GC_AI_PERIOD_FAST);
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

static int schedule_tied_ai_events(gc_machine **machine, uint32_t *instructions) {
    gc_guest_time time = {.struct_size = sizeof(time)};
    uint32_t count=0, compare=0, control=0;
    uint64_t anchor=0, events=0, slices=0;
    CHECK(create((gc_profile_id)5,machine));
    CHECK(gc_test_ai_schedule_tie(*machine));
    CHECK(gc_read_guest_time(*machine,&time)==GC_OK);
    CHECK(gc_test_ai_snapshot(*machine,&count,&compare,&control,&anchor,&events,&slices));
    const uint64_t due=anchor+GC_AI_PERIOD_SLOW;
    CHECK(due>time.ticks && (due-time.ticks)%GC_TICKS_PER_RETIRED==0);
    *instructions=(uint32_t)((due-time.ticks)/GC_TICKS_PER_RETIRED);
    CHECK(*instructions>0);
    return 0;
}

static int scheduler_tie_order(void) {
    gc_machine *m=NULL; gc_progress p; uint8_t order[8];
    uint32_t to_event=0, count=0, compare=0, control=0;
    uint64_t anchor=0, events=0, slices=0, captures=0;
    CHECK(schedule_tied_ai_events(&m,&to_event)==0);
    /* Leave one caller-budget instruction after the shared tick so the named order
     * case observes ordering without also testing a budget-boundary partition. */
    uint32_t remaining=to_event+1u;
    while (remaining) {
        const uint32_t budget=remaining<GC_MAX_BUDGET?remaining:GC_MAX_BUDGET;
        CHECK(gc_advance(m,budget,&p)==GC_OK && p.retired==budget && p.stop==GC_BUDGET_EXHAUSTED);
        remaining-=budget;
    }
    CHECK(gc_test_ai_order(m,order,sizeof(order))==3 && order[0]==GC_TEST_AI_COMPARE_EVENT &&
          order[1]==GC_TEST_AI_DMA_EVENT && order[2]==GC_TEST_AI_VI_EVENT);
    CHECK(gc_test_ai_snapshot(m,&count,&compare,&control,&anchor,&events,&slices) && events==1);
    uint8_t pcm[32]; CHECK(gc_test_ai_pcm(m,pcm,&captures) && captures==1);
    gc_destroy(m);
    return 0;
}

static int scheduler_partition_invariance(void) {
    uint8_t pcm[3][32]; uint64_t captures[3],anchor[3],events[3],slices[3];
    uint32_t ai_count[3],compare[3],control[3],pi_intsr[3],pending[3];
    size_t api_calls[3]={0};
    for(unsigned s=0;s<3;s++) {
        gc_machine *m=NULL; gc_progress p; gc_interrupt_state is={.struct_size=sizeof(is)};
        uint32_t to_event=0;
        CHECK(schedule_tied_ai_events(&m,&to_event)==0);
        /* s0 crosses the deadline within a call; s1 ends exactly on it; s2
         * reaches it through a one-instruction final slice. */
        uint32_t remaining=to_event+(s==0?1u:0u);
        while(remaining) {
            uint32_t budget;
            if(s==2 && remaining==1u) budget=1u;
            else if(s==2 && remaining>1u && remaining-1u<=GC_MAX_BUDGET) budget=remaining-1u;
            else budget=remaining<GC_MAX_BUDGET?remaining:GC_MAX_BUDGET;
            CHECK(gc_advance(m,budget,&p)==GC_OK && p.retired==budget && p.stop==GC_BUDGET_EXHAUSTED);
            remaining-=budget; ++api_calls[s];
        }
        CHECK(gc_test_ai_snapshot(m,&ai_count[s],&compare[s],&control[s],&anchor[s],&events[s],&slices[s]));
        CHECK(gc_test_ai_pcm(m,pcm[s],&captures[s]));
        CHECK(gc_read_interrupt_state(m,&is)==GC_OK); pi_intsr[s]=is.pi_intsr; pending[s]=is.pending;
        gc_destroy(m);
    }
    for(unsigned s=1;s<3;s++) {
        CHECK(ai_count[s]==ai_count[0] && compare[s]==compare[0] && control[s]==control[0]);
        CHECK(anchor[s]==anchor[0] && events[s]==events[0]);
        CHECK(pi_intsr[s]==pi_intsr[0] && pending[s]==pending[0]);
        CHECK(slices[s]<=api_calls[s]+2u);
        CHECK(captures[s]==captures[0] && memcmp(pcm[s],pcm[0],sizeof(pcm[0]))==0);
    }
    CHECK(events[0]==1 && captures[0]==1);
    CHECK((pi_intsr[0]&UINT32_C(0x60))==UINT32_C(0x60));
    return 0;
}

static int scheduler_guest_deadline_store(void) {
    gc_machine *m=NULL; gc_progress p; uint8_t order[8];
    uint32_t count=0,compare=0,control=0; uint64_t anchor=0,events=0,slices=0;
    CHECK(create((gc_profile_id)5,&m)); CHECK(gc_test_ai_schedule_target_store(m));
    CHECK(gc_advance(m,2,&p)==GC_OK && p.retired==2 && p.stop==GC_BUDGET_EXHAUSTED);
    CHECK(gc_test_ai_snapshot(m,&count,&compare,&control,&anchor,&events,&slices));
    CHECK(compare==1 && events==1);
    CHECK(gc_test_ai_order(m,order,sizeof(order))==3 && order[0]==GC_TEST_AI_COMPARE_EVENT &&
          order[1]==GC_TEST_AI_DMA_EVENT && order[2]==GC_TEST_AI_VI_EVENT);
    gc_destroy(m); m=NULL;
    return 0;
}

static int scheduler_guest_capture_write(void) {
    gc_machine *m=NULL; gc_progress p; uint8_t pcm[32],order[8]; uint64_t captures=0;
    uint64_t current=0,refusals=0,due=0; uint32_t remaining=0,status=0;
    CHECK(create((gc_profile_id)5,&m)); CHECK(gc_test_ai_schedule_write_at_capture(m));
    CHECK(gc_advance(m,2,&p)==GC_OK && p.retired==2 && p.stop==GC_BUDGET_EXHAUSTED);
    CHECK(gc_test_ai_pcm(m,pcm,&captures) && captures==1);
    const uint8_t written[4]={0x11,0x22,0x33,0x44};
    for(unsigned i=0;i<sizeof(pcm);i++)
        CHECK(pcm[i]==(i<sizeof(written)?written[i]:(uint8_t)(i*7u+1u)));
    CHECK(gc_test_ai_dma_snapshot(m,&current,&remaining,&status,&refusals,&due));
    CHECK(current==0 && remaining==1 && status==1 && refusals==0 && due==2u*8u*GC_AI_PERIOD_FAST);
    CHECK(gc_test_ai_order(m,order,sizeof(order))==1 && order[0]==GC_TEST_AI_DMA_EVENT);
    gc_destroy(m);
    return 0;
}

static int case_profile_caps(void) { active="ai_profile_caps"; return profile_five_is_additive(); }
static int case_register_widths(void) {
    active="ai_register_widths";
    return dma_register_width_and_masks() || ai_wrong_width_guest_refusal();
}
static int case_rate_matrix(void) {
    active="ai_rate_matrix";
    return counter_model_vectors() || dma_rate_change_preserves_pending_deadline();
}
static int case_compare_edges(void) { active="ai_compare_edges"; return compare_model_edges(); }
static int case_pi_sources(void) { active="ai_pi_sources"; return ai_guest_interrupt_handlers(); }
static int case_pi_masks(void) { active="ai_pi_masks"; return ai_guest_interrupt_masks(); }
static int case_dma_startup(void) {
    active="ai_dma_startup";
    return dma_rate_change_preserves_pending_deadline() || dma_deadline_overflow() || dma_startup_latch();
}
static int case_dma_reload(void) { active="ai_dma_reload"; return dma_reload_and_silence(); }
static int case_same_tick_order(void) { active="ai_same_tick_order"; return scheduler_tie_order(); }
static int case_deadline_store(void) { active="ai_deadline_store"; return scheduler_guest_deadline_store(); }
static int case_split_invariance(void) { active="ai_split_invariance"; return scheduler_partition_invariance(); }
static int case_ram_capture(void) {
    active="ai_ram_capture";
    return scheduler_guest_capture_write() || guest_compare_dma() || guest_pcm_pull();
}
static int case_dma_bounds(void) { active="ai_dma_bounds"; return dma_physical_offset_bounds(); }
static int case_disabled_silence(void) {
    active="ai_disabled_silence";
    if (guest_audio_clock() || dma_reload_and_silence() || lifecycle_and_legacy_refusal()) return 1;
    active="ai_elf_lifecycle";
    return profile5_elf_lifecycle();
}
static int case_dsp_refusals(void) {
    active="ai_dsp_refusals";
    return dsp_guest_width_and_hole_refusals();
}

typedef int (*device_case)(void);
typedef struct { const char *name; device_case run; } named_case;
static const named_case cases[] = {
    {"ai_profile_caps",case_profile_caps}, {"ai_register_widths",case_register_widths},
    {"ai_rate_matrix",case_rate_matrix}, {"ai_compare_edges",case_compare_edges},
    {"ai_pi_sources",case_pi_sources}, {"ai_pi_masks",case_pi_masks},
    {"ai_dma_startup",case_dma_startup}, {"ai_dma_reload",case_dma_reload},
    {"ai_same_tick_order",case_same_tick_order}, {"ai_deadline_store",case_deadline_store},
    {"ai_split_invariance",case_split_invariance}, {"ai_ram_capture",case_ram_capture},
    {"ai_dma_bounds",case_dma_bounds}, {"ai_disabled_silence",case_disabled_silence},
    {"ai_dsp_refusals",case_dsp_refusals}
};

static int run_named(const char *name) {
    for (size_t i=0;i<sizeof(cases)/sizeof(cases[0]);i++) if (!strcmp(name,cases[i].name))
        return cases[i].run();
    return 2;
}

static int wrong_result(void) {
    gc_machine *m=NULL; uint32_t actual=0;
    if (!create((gc_profile_id)5,&m) || gc_query_capabilities(m,&actual)!=GC_OK) return 1;
    gc_destroy(m);
    const uint32_t wrong_expected=15990u;
    if (actual==wrong_expected) return 1;
    fprintf(stderr,"EXPECTED_AI_DEVICE_API_WRONG_RESULT case=ai_profile_caps observed=%u expected=%u\n",actual,wrong_expected);
    return 42;
}

static int wrong_split(void) {
    gc_machine *whole=NULL,*split=NULL; gc_progress p;
    uint32_t wc=0,sc=0,cmp=0,ctl=0; uint64_t wa=0,we=0,ws=0,sa=0,se=0,ss=0;
    if (!create((gc_profile_id)5,&whole) || !create((gc_profile_id)5,&split) ||
        !gc_test_ai_schedule_tie(whole) || !gc_test_ai_schedule_tie(split) ||
        gc_advance(whole,4096,&p)!=GC_OK || gc_advance(whole,1104,&p)!=GC_OK ||
        gc_advance(split,1000,&p)!=GC_OK || gc_advance(split,1000,&p)!=GC_OK ||
        gc_advance(split,1000,&p)!=GC_OK || gc_advance(split,1000,&p)!=GC_OK ||
        gc_advance(split,1000,&p)!=GC_OK || gc_advance(split,200,&p)!=GC_OK ||
        !gc_test_ai_snapshot(whole,&wc,&cmp,&ctl,&wa,&we,&ws) ||
        !gc_test_ai_snapshot(split,&sc,&cmp,&ctl,&sa,&se,&ss)) {
        gc_destroy(whole); gc_destroy(split); return 1;
    }
    gc_destroy(whole); gc_destroy(split);
    const uint32_t mutated_split_count=sc+1u;
    if (mutated_split_count==wc) return 1;
    fprintf(stderr,"EXPECTED_AI_DEVICE_API_WRONG_SPLIT case=ai_split_invariance observed=%u expected=%u\n",
            mutated_split_count,wc);
    return 42;
}

static int wrong_capture(void) {
    gc_machine *m=NULL; gc_progress p; uint8_t pcm[32]; uint64_t captures=0;
    if (!create((gc_profile_id)5,&m) || !gc_test_ai_schedule_write_at_capture(m) || gc_advance(m,1,&p)!=GC_OK ||
        !gc_test_ai_pcm(m,pcm,&captures) || captures!=1u) { gc_destroy(m); return 1; }
    gc_destroy(m);
    const uint8_t mutated=(uint8_t)(pcm[0]^1u),expected=1u;
    if (mutated==expected) return 1;
    fprintf(stderr,"EXPECTED_AI_DEVICE_API_WRONG_CAPTURE case=ai_ram_capture observed=%u expected=%u\n",
            (unsigned)mutated,(unsigned)expected);
    return 42;
}

int main(int argc,char **argv) {
    if (argc==2) {
        if (!strcmp(argv[1],"--wrong-result")) return run_named("ai_profile_caps") ? 1 : wrong_result();
        if (!strcmp(argv[1],"--wrong-split")) return run_named("ai_split_invariance") ? 1 : wrong_split();
        if (!strcmp(argv[1],"--wrong-capture")) return run_named("ai_ram_capture") ? 1 : wrong_capture();
        int result=run_named(argv[1]);
        if (result==2) { fprintf(stderr,"unknown ai_device_api case: %s\n",argv[1]); return 2; }
        if (!result) printf("PASS %s\n",argv[1]);
        return result;
    }
    if (argc!=1) return 2;
    unsigned failed=0;
#ifdef NDEBUG
    const char *ndebug="true";
#else
    const char *ndebug="false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[",ndebug);
    for (size_t i=0;i<sizeof(cases)/sizeof(cases[0]);i++) {
        const unsigned before=checks; const int result=cases[i].run(); if (result) failed=1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}",
               i ? "," : "",cases[i].name,checks-before,result ? "failed" : "passed");
        if (failed) break;
    }
    printf("]}\n");
    return failed ? 1 : 0;
}
