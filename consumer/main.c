#include <gamecubicle/gamecubicle.h>
#include <stdio.h>
#include <string.h>

/* Original application content; no producer test or generated headers. */
static const uint32_t words[] = {0x3CA00001,0x60A50800,0x38600005,0x38800000,
    0x7C841A14,0x3863FFFF,0x2C030000,0x4082FFF4,0x90850000,0x80C50000,
    0x90C50004,0x48000008,0x38E00063};
#define REQUIRE(condition) do { if (!(condition)) { \
    fprintf(stderr, "CONSUMER_FAIL line=%d\n", __LINE__); goto cleanup; } } while (0)

static int synthetic(void) {
    uint8_t image[sizeof(words)], mailbox[8];
    static const uint8_t expected[8] = {0,0,0,15,0,0,0,15};
    gc_machine *machine = NULL;
    gc_progress progress;
    gc_registers registers;
    uint32_t capabilities;
    int result = 1;
    for (size_t i = 0; i < sizeof(words)/sizeof(words[0]); ++i) {
        image[4*i] = (uint8_t)(words[i] >> 24); image[4*i+1] = (uint8_t)(words[i] >> 16);
        image[4*i+2] = (uint8_t)(words[i] >> 8); image[4*i+3] = (uint8_t)words[i];
    }
    REQUIRE(strcmp(GC_PROFILE, "synthetic-integer-1") == 0);
    REQUIRE(gc_create(image, sizeof(image), &machine) == GC_OK);
    memset(image, 0, sizeof(image));
    REQUIRE(gc_query_capabilities(machine, &capabilities) == GC_OK && capabilities == 7);
    REQUIRE(gc_require_capabilities(machine, GC_CAP_BOOT) == GC_UNSUPPORTED_CAPABILITY);
    REQUIRE(gc_advance(machine, 28, &progress) == GC_OK);
    REQUIRE(progress.stop == GC_COMPLETE && progress.retired == 28 && progress.pc == 0x10034);
    REQUIRE(gc_read_registers(machine, &registers) == GC_OK);
    REQUIRE(registers.gpr[3] == 0 && registers.gpr[4] == 15 && registers.gpr[6] == 15 && registers.gpr[7] == 0);
    REQUIRE(registers.pc == 0x10034 && registers.cr == 0x20000000);
    REQUIRE(gc_read_memory(machine, 0x10800, mailbox, sizeof(mailbox)) == GC_OK);
    REQUIRE(memcmp(mailbox, expected, sizeof(expected)) == 0);
    puts("CONSUMER_PASS profile=synthetic-integer-1 retired=28 mailbox=15,15");
    result = 0;
cleanup:
    gc_destroy(machine);
    return result;
}

/* This adopter example accepts small caller-owned fixtures, not general files.
 * The core's separate byte-span limit is 32 MiB. Read at most cap+1 to detect
 * an extra byte without trusting a file length or allocating from it. */
static const char *read_fixture(const char *path,uint8_t bytes[513],size_t *size) {
    FILE *file=fopen(path,"rb");
    if (!file) return "open";
    size_t count=fread(bytes,1,513,file);
    int failed=ferror(file), ended=feof(file), closed=fclose(file);
    if (failed || closed) return "read";
    if (!count || count>512) return "size";
    if (!ended) return "read";
    *size=count; return NULL;
}
static int homebrew(gc_content_format format,const char *route,const char *path) {
    uint8_t image[513],bytes[32];size_t size;
    const char *reason=read_fixture(path,image,&size);
    if (reason) {fprintf(stderr,"CONSUMER_INPUT_FAIL route=%s reason=%s\n",route,reason);return 2;}
    gc_machine *machine=NULL;int result=1;
    gc_status status=gc_create_homebrew(format,image,size,&machine);
    if (status!=GC_OK) {
        if (status==GC_MALFORMED_CONTENT || status==GC_UNSUPPORTED_CONTENT) {
            fprintf(stderr,"CONSUMER_INPUT_FAIL route=%s reason=load\n",route);return 2;
        }
        fprintf(stderr,"CONSUMER_CORE_FAIL route=%s status=%u\n",route,(unsigned)status);return 1;
    }
    memset(image,0,sizeof(image)); /* Original input cannot supply later execution/reset. */
    static const uint8_t initial_data[]={0,0,0,6,0xde,0xad,0xbe,0xef,0xde,0xad,0xbe,0xef};
    static const uint8_t mailbox[]={0,0,0,21,0,0,0,21};
    static const uint8_t zero[32]={0};
    for (unsigned pass=0;pass<2;++pass) {
        gc_profile_info profile;gc_registers registers;gc_progress progress;uint32_t caps;
        REQUIRE(gc_query_profile(machine,&profile)==GC_OK && profile.id==GC_PROFILE_HOMEBREW);
        REQUIRE(strcmp(profile.name,"homebrew-flat-mem1-1")==0 && profile.ram_base==UINT32_C(0x80000000) && profile.ram_size==UINT32_C(0x01800000));
        REQUIRE(gc_query_capabilities(machine,&caps)==GC_OK && caps==1543);
        REQUIRE(gc_require_capabilities(machine,GC_CAP_BOOT)==GC_UNSUPPORTED_CAPABILITY);
        REQUIRE(gc_read_registers(machine,&registers)==GC_OK && registers.pc==UINT32_C(0x80003104) && registers.cr==0);
        for(unsigned i=0;i<32;++i) REQUIRE(registers.gpr[i]==0);
        REQUIRE(gc_read_memory(machine,UINT32_C(0x80004000),bytes,12)==GC_OK && memcmp(bytes,initial_data,12)==0);
        const uint32_t empty[]={UINT32_C(0x80003140),UINT32_C(0x8000400c),UINT32_C(0x80005000)};
        for(unsigned i=0;i<3;++i) REQUIRE(gc_read_memory(machine,empty[i],bytes,32)==GC_OK && memcmp(bytes,zero,32)==0);
        REQUIRE(gc_advance(machine,64,&progress)==GC_OK && progress.stop==GC_BUDGET_EXHAUSTED && progress.retired==64 && progress.pc==UINT32_C(0x80003138));
        REQUIRE(gc_read_registers(machine,&registers)==GC_OK && registers.gpr[3]==0 && registers.gpr[4]==21 && registers.gpr[5]==UINT32_C(0x80004000) && registers.gpr[6]==21 && registers.gpr[7]==0 && registers.cr==UINT32_C(0x20000000));
        REQUIRE(gc_read_memory(machine,UINT32_C(0x80004004),bytes,8)==GC_OK && memcmp(bytes,mailbox,8)==0);
        if (!pass) REQUIRE(gc_reset(machine)==GC_OK && gc_reset(machine)==GC_OK);
    }
    printf("CONSUMER_PASS format=%s profile=homebrew-flat-mem1-1 retired=64 mailbox=21,21\n",route);
    result=0;
cleanup:
    gc_destroy(machine);return result;
}
int main(int argc,char **argv) {
    if (argc!=1 && argc!=3) {fputs("CONSUMER_USAGE_FAIL expected=0_or_2_paths\n",stderr);return 2;}
    int result=synthetic();if(result || argc==1) return result;
    result=homebrew(GC_CONTENT_DOL,"DOL",argv[1]);
    return result ? result : homebrew(GC_CONTENT_ELF,"ELF",argv[2]);
}
