#include "gamecubicle/gamecubicle.h"
#include "surface_fixture.h"
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define ENTRY UINT32_C(0x80003100)
#define IDLE UINT32_C(0x8000310c)
#define PALETTE UINT32_C(0x80004000)
#define SURFACE UINT32_C(0x80005000)
#define MAILBOX UINT32_C(0x80006800)

static unsigned checks;
static const char *active = "surface_baseline";

static void put(uint8_t *p, uint32_t v) {
    p[0]=(uint8_t)(v>>24); p[1]=(uint8_t)(v>>16); p[2]=(uint8_t)(v>>8); p[3]=(uint8_t)v;
}
static uint32_t read_guest_word(gc_machine *machine, uint32_t address) {
    uint8_t bytes[4];
    if (gc_read_memory(machine,address,bytes,sizeof(bytes))!=GC_OK) return UINT32_MAX;
    return (uint32_t)bytes[0]<<24 | (uint32_t)bytes[1]<<16 |
           (uint32_t)bytes[2]<<8 | bytes[3];
}
static uint8_t expected_byte(size_t offset, int alternate) {
    const uint8_t baseline[4]={16,80,160,235};
    const uint8_t changed[4]={32,96,176,224};
    size_t row=offset/128u, byte=offset%4u;
    if (byte==1u || byte==3u) return 128;
    return alternate ? changed[row/12u] : baseline[row/12u];
}
static int check_surface(gc_machine *machine, int alternate) {
    uint8_t actual[6144];
    CHECK(gc_read_memory(machine,SURFACE,actual,sizeof(actual))==GC_OK);
    for (size_t i=0;i<sizeof(actual);++i) {
        uint8_t expected=expected_byte(i,alternate);
        if (actual[i]!=expected) {
            fprintf(stderr,"surface byte mismatch at %zu: observed=%u expected=%u\n",
                    i,(unsigned)actual[i],(unsigned)expected);
            ++checks;
            return 1;
        }
        ++checks;
    }
    return 0;
}
static int program(const uint32_t *words,size_t count,int synthetic,gc_machine **out) {
    uint8_t bytes[512]={0};
    if (count==0 || count>64) return 0;
    for (size_t i=0;i<count;++i) put(bytes+256+4*i,words[i]);
    if (synthetic) return gc_create(bytes+256,count*4,out)==GC_OK;
    put(bytes,256); put(bytes+0x48,ENTRY); put(bytes+0x90,(uint32_t)count*4);
    put(bytes+0xe0,ENTRY);
    return gc_create_homebrew(GC_CONTENT_DOL,bytes,256+count*4,out)==GC_OK;
}
static int run_exact(gc_machine *machine, unsigned limit, unsigned *total,
                     gc_progress *last, int *complete) {
    *total=0; *complete=0;
    if (!limit) {
        if (gc_advance(machine,0,last)!=GC_OK) return 0;
        return 1;
    }
    while (*total<limit) {
        if (gc_advance(machine,1,last)!=GC_OK || last->retired!=1u ||
            last->stop!=GC_BUDGET_EXHAUSTED) return 0;
        ++*total;
        if (read_guest_word(machine,MAILBOX)==1u && last->pc==IDLE) {
            *complete=1;
            break;
        }
    }
    return 1;
}
static int baseline(void) {
    gc_machine *machine=NULL; gc_progress progress; unsigned total; int complete;
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,surface_fixture,sizeof(surface_fixture),&machine)==GC_OK);
    CHECK(run_exact(machine,4096,&total,&progress,&complete));
    CHECK(complete && total==1629u);
    CHECK(read_guest_word(machine,MAILBOX)==1u && progress.pc==IDLE);
    CHECK(check_surface(machine,0)==0);
    gc_destroy(machine); return 0;
}
static int initial_zero(void) {
    gc_machine *machine=NULL; gc_registers registers; gc_count_registers counts;
    uint8_t bytes[6144];
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,surface_fixture,sizeof(surface_fixture),&machine)==GC_OK);
    CHECK(gc_read_memory(machine,SURFACE,bytes,sizeof(bytes))==GC_OK);
    for (size_t i=0;i<sizeof(bytes);++i) { CHECK(bytes[i]==0); }
    CHECK(read_guest_word(machine,MAILBOX)==0);
    CHECK(gc_read_registers(machine,&registers)==GC_OK && registers.pc==ENTRY);
    CHECK(gc_read_count_registers(machine,&counts)==GC_OK && counts.ctr==0);
    gc_destroy(machine); return 0;
}
static int partial_progress(void) {
    gc_machine *machine=NULL; gc_progress progress; gc_registers registers; gc_count_registers counts;
    uint8_t bytes[6144]; int changed=0, zero=0;
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,surface_fixture,sizeof(surface_fixture),&machine)==GC_OK);
    CHECK(gc_advance(machine,100,&progress)==GC_OK && progress.retired==100 &&
          progress.stop==GC_BUDGET_EXHAUSTED && progress.pc!=IDLE);
    CHECK(read_guest_word(machine,MAILBOX)==0);
    CHECK(gc_read_memory(machine,SURFACE,bytes,sizeof(bytes))==GC_OK);
    for (size_t i=0;i<sizeof(bytes);++i) { if (bytes[i]) changed=1; else zero=1; }
    CHECK(changed && zero);
    CHECK(gc_read_registers(machine,&registers)==GC_OK && registers.pc!=IDLE);
    CHECK(gc_read_count_registers(machine,&counts)==GC_OK && counts.ctr>0);
    gc_destroy(machine); return 0;
}
static int alternate_input(void) {
    uint8_t alternate[sizeof(surface_fixture)];
    memcpy(alternate,surface_fixture,sizeof(alternate));
    const uint32_t palette[4]={0x20802080,0x60806080,0xb080b080,0xe080e080};
    for (unsigned i=0;i<4;++i) put(alternate+400+4*i,palette[i]);
    CHECK(memcmp(alternate+180,surface_fixture+180,220)==0);
    for (size_t i=0;i<sizeof(alternate);++i)
        if (i<400 || i>=416) CHECK(alternate[i]==surface_fixture[i]);
    gc_machine *machine=NULL; gc_progress progress; unsigned total; int complete;
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,alternate,sizeof(alternate),&machine)==GC_OK);
    memset(alternate,0,sizeof(alternate));
    CHECK(run_exact(machine,4096,&total,&progress,&complete));
    CHECK(complete && total==1629u && progress.pc==IDLE && read_guest_word(machine,MAILBOX)==1u);
    CHECK(check_surface(machine,1)==0);
    gc_destroy(machine); return 0;
}
static int work_bounds(void) {
    const unsigned limits[]={0,100,1628,1629};
    for (size_t i=0;i<sizeof(limits)/sizeof(limits[0]);++i) {
        gc_machine *machine=NULL; gc_progress progress; unsigned total; int complete;
        CHECK(gc_create_homebrew(GC_CONTENT_ELF,surface_fixture,sizeof(surface_fixture),&machine)==GC_OK);
        CHECK(run_exact(machine,limits[i],&total,&progress,&complete));
        CHECK(total==limits[i]);
        CHECK(complete==(limits[i]==1629u));
        if (complete) CHECK(progress.pc==IDLE && read_guest_word(machine,MAILBOX)==1u);
        else CHECK(!(read_guest_word(machine,MAILBOX)==1u && progress.pc==IDLE));
        gc_destroy(machine);
    }
    gc_machine *machine=NULL; gc_progress progress={GC_MEMORY_FAULT,77,88,99};
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,surface_fixture,sizeof(surface_fixture),&machine)==GC_OK);
    CHECK(gc_advance(machine,GC_MAX_BUDGET+1u,&progress)==GC_INVALID_ARGUMENT);
    CHECK(progress.stop==GC_MEMORY_FAULT && progress.retired==77 && progress.pc==88 && progress.instruction==99);
    CHECK(read_guest_word(machine,MAILBOX)==0u);
    gc_destroy(machine); return 0;
}
static int isa_forms(void) {
    const uint32_t rotate[]={0x3c608000,0x60630001,
        (21u<<26)|(3u<<21)|(4u<<16)|(31u<<6)|(0u<<1)};
    gc_machine *machine=NULL; gc_progress progress; gc_registers registers; gc_count_registers counts;
    CHECK(program(rotate,3,0,&machine));
    CHECK(gc_advance(machine,3,&progress)==GC_OK && progress.retired==3);
    CHECK(gc_read_registers(machine,&registers)==GC_OK && registers.gpr[4]==UINT32_C(0x80000001));
    gc_destroy(machine);

    const uint32_t indexed[]={0x3c608000,0x60633100,0x7c83002e};
    CHECK(program(indexed,3,0,&machine));
    CHECK(gc_advance(machine,3,&progress)==GC_OK && progress.retired==3);
    CHECK(gc_read_registers(machine,&registers)==GC_OK && registers.gpr[4]==0x3c608000);
    gc_destroy(machine);

    const uint32_t counter[]={0x38a00002,0x7ca903a6,0x421f0000};
    CHECK(program(counter,3,0,&machine));
    CHECK(gc_advance(machine,2,&progress)==GC_OK && progress.retired==2);
    CHECK(gc_read_count_registers(machine,&counts)==GC_OK && counts.ctr==2);
    CHECK(gc_advance(machine,1,&progress)==GC_OK && progress.retired==1 && progress.pc==ENTRY+8);
    CHECK(gc_read_count_registers(machine,&counts)==GC_OK && counts.ctr==1);
    CHECK(gc_advance(machine,1,&progress)==GC_OK && progress.retired==1 && progress.pc==ENTRY+12);
    CHECK(gc_read_count_registers(machine,&counts)==GC_OK && counts.ctr==0);
    gc_destroy(machine);

    const uint32_t compare[]={0x3c608000,0x28030001};
    CHECK(program(compare,2,0,&machine));
    CHECK(gc_advance(machine,2,&progress)==GC_OK && progress.retired==2);
    CHECK(gc_read_registers(machine,&registers)==GC_OK && registers.cr==0x40000000);
    gc_destroy(machine); return 0;
}
static int invalid_forms(void) {
    const uint32_t bad[]={0x7c8903a7,0x7c8a03a6};
    for (size_t i=0;i<sizeof(bad)/sizeof(bad[0]);++i) {
        const uint32_t words[]={0x38800007,0x38a00002,0x7ca903a6,bad[i]};
        gc_machine *machine=NULL; gc_progress progress; gc_registers registers; gc_count_registers counts;
        CHECK(program(words,4,0,&machine));
        CHECK(gc_advance(machine,3,&progress)==GC_OK && progress.retired==3);
        CHECK(gc_read_registers(machine,&registers)==GC_OK && registers.gpr[4]==7 && registers.pc==ENTRY+12);
        CHECK(gc_read_count_registers(machine,&counts)==GC_OK && counts.ctr==2);
        CHECK(gc_advance(machine,1,&progress)==GC_OK && progress.retired==0 && progress.stop==GC_UNSUPPORTED &&
              progress.pc==ENTRY+12 && progress.instruction==bad[i]);
        CHECK(gc_read_registers(machine,&registers)==GC_OK && registers.gpr[4]==7 && registers.pc==ENTRY+12);
        CHECK(gc_read_count_registers(machine,&counts)==GC_OK && counts.ctr==2);
        gc_destroy(machine);
    }
    return 0;
}
static int profile_compatibility(void) {
    _Static_assert(sizeof(gc_registers)==136,"public register layout changed");
    _Static_assert(sizeof(gc_control_registers)==4,"public control layout changed");
    gc_machine *machine=NULL; gc_profile_info profile; uint32_t caps;
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,surface_fixture,sizeof(surface_fixture),&machine)==GC_OK);
    CHECK(gc_query_profile(machine,&profile)==GC_OK && profile.id==GC_PROFILE_HOMEBREW &&
          strcmp(profile.name,"homebrew-flat-mem1-1")==0);
    CHECK(gc_query_capabilities(machine,&caps)==GC_OK && caps==(GC_CAP_DIRECT_ENTRY|GC_CAP_BOUNDED_ADVANCE|
          GC_CAP_INSPECTION|GC_CAP_DOL_LOAD|GC_CAP_ELF_LOAD));
    gc_destroy(machine);
    const uint32_t forms[]={0x5464003e,0x7c83002e,0x7ca903a6,0x421ffffc,0x28030001};
    for (size_t i=0;i<sizeof(forms)/sizeof(forms[0]);++i) {
        gc_registers registers;
        CHECK(program(forms+i,1,1,&machine));
        CHECK(gc_query_profile(machine,&profile)==GC_OK && profile.id==GC_PROFILE_SYNTHETIC &&
              strcmp(profile.name,"synthetic-integer-1")==0);
        CHECK(gc_query_capabilities(machine,&caps)==GC_OK && caps==(GC_CAP_DIRECT_ENTRY|GC_CAP_BOUNDED_ADVANCE|GC_CAP_INSPECTION));
        gc_progress progress; CHECK(gc_advance(machine,1,&progress)==GC_OK && progress.retired==0 &&
              progress.stop==GC_UNSUPPORTED && progress.instruction==forms[i]);
        CHECK(gc_read_registers(machine,&registers)==GC_OK && registers.pc==GC_RAM_BASE);
        gc_destroy(machine);
    }
    return 0;
}
static int ctr_inspection(void) {
    const uint32_t words[]={0x38a00002,0x7ca903a6,0x421f0000};
    gc_machine *machine=NULL; gc_count_registers counts={UINT32_C(0xfeedface)}; gc_progress progress;
    CHECK(gc_read_count_registers(NULL,&counts)==GC_INVALID_ARGUMENT && counts.ctr==UINT32_C(0xfeedface));
    CHECK(program(words,3,0,&machine));
    CHECK(gc_read_count_registers(machine,NULL)==GC_INVALID_ARGUMENT);
    CHECK(gc_read_count_registers(machine,&counts)==GC_OK && counts.ctr==0);
    CHECK(gc_advance(machine,3,&progress)==GC_OK && progress.retired==3);
    CHECK(gc_read_count_registers(machine,&counts)==GC_OK && counts.ctr==1);
    CHECK(gc_reset(machine)==GC_OK && gc_read_count_registers(machine,&counts)==GC_OK && counts.ctr==0);
    gc_destroy(machine); return 0;
}

int main(int argc, char **argv) {
    if (argc==2) {
        gc_machine *machine=NULL; gc_progress progress;
        active="surface_negative_control";
        if (gc_create_homebrew(GC_CONTENT_ELF,surface_fixture,sizeof(surface_fixture),&machine)!=GC_OK) return 2;
        if (strcmp(argv[1],"--short-budget")==0) {
            CHECK(gc_advance(machine,100,&progress)==GC_OK && progress.retired==100);
            CHECK(read_guest_word(machine,MAILBOX)==0 && progress.pc!=IDLE);
            uint8_t actual[6144]; CHECK(gc_read_memory(machine,SURFACE,actual,sizeof(actual))==GC_OK);
            int changed=0,zero=0; for (size_t i=0;i<sizeof(actual);++i) { if (actual[i]) changed=1; else zero=1; }
            CHECK(changed && zero);
            gc_destroy(machine); fputs("EXPECTED_SURFACE_SHORT_BUDGET result_missing\n",stderr); return 42;
        }
        if (strcmp(argv[1],"--wrong-pixels")==0) {
            unsigned total; int complete;
            CHECK(run_exact(machine,4096,&total,&progress,&complete) && complete && total==1629);
            CHECK(check_surface(machine,0)==0);
            uint8_t first; CHECK(gc_read_memory(machine,SURFACE,&first,1)==GC_OK);
            gc_destroy(machine);
            const uint8_t intentionally_wrong=17;
            if (first==intentionally_wrong) { fputs("wrong-pixels control unexpectedly matched\n",stderr); return 2; }
            fprintf(stderr,"EXPECTED_SURFACE_WRONG_PIXELS offset=0 observed=%u expected=%u\n",
                    (unsigned)first,(unsigned)intentionally_wrong); return 42;
        }
        gc_destroy(machine); return 2;
    }
    if (argc!=1) return 2;
    struct test { const char *name; int (*run)(void); } tests[]={
        {"surface_baseline",baseline},{"surface_initial_zero",initial_zero},
        {"surface_partial_progress",partial_progress},{"surface_alternate_input",alternate_input},
        {"surface_work_bounds",work_bounds},{"surface_isa_forms",isa_forms},
        {"surface_invalid_forms",invalid_forms},{"surface_profile_compatibility",profile_compatibility},
        {"surface_ctr_inspection",ctr_inspection}
    };
#ifdef NDEBUG
    const char *ndebug="true";
#else
    const char *ndebug="false";
#endif
    int failed=0;
    printf("{\"ndebug\":%s,\"cases\":[",ndebug);
    for (size_t i=0;i<sizeof(tests)/sizeof(tests[0]);++i) {
        active=tests[i].name; checks=0; int result=tests[i].run();
        if (result || !checks) failed=1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}",
               i?",":"",active,checks,result?"failed":"passed");
    }
    puts("]}");
    return failed;
}
