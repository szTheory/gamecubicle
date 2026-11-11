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
static const char *read_fixture(const char *path,uint8_t *bytes,size_t cap,size_t *size) {
    FILE *file=fopen(path,"rb");
    if (!file) return "open";
    size_t count=fread(bytes,1,cap+1,file);
    int failed=ferror(file), ended=feof(file), closed=fclose(file);
    if (failed || closed) return "read";
    if (!count || count>cap) return "size";
    if (!ended) return "read";
    *size=count; return NULL;
}
static int homebrew(gc_content_format format,const char *route,const char *path) {
    uint8_t image[513],bytes[32];size_t size;
    const char *reason=read_fixture(path,image,512,&size);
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
static int compiled(const char *path) {
    uint8_t image[1025],bytes[4];size_t size;
    const char *reason=read_fixture(path,image,1024,&size);
    if(reason) {fprintf(stderr,"CONSUMER_INPUT_FAIL route=COMPILED reason=%s\n",reason);return 2;}
    gc_machine *machine=NULL;int result=1;
    gc_status status=gc_create_homebrew(GC_CONTENT_ELF,image,size,&machine);
    if(status!=GC_OK) {
        if(status==GC_MALFORMED_CONTENT || status==GC_UNSUPPORTED_CONTENT) {
            fputs("CONSUMER_INPUT_FAIL route=COMPILED reason=load\n",stderr);return 2;
        }
        fprintf(stderr,"CONSUMER_CORE_FAIL route=COMPILED status=%u\n",(unsigned)status);return 1;
    }
    memset(image,0,sizeof(image));
    const uint8_t input[]={0,0,0,6},zero[]={0,0,0,0};
    for(unsigned pass=0;pass<2;++pass) {
        gc_registers r;gc_control_registers c;gc_progress p;gc_profile_info profile;uint32_t caps;
        REQUIRE(gc_query_profile(machine,&profile)==GC_OK && profile.id==GC_PROFILE_HOMEBREW && strcmp(profile.name,"homebrew-flat-mem1-1")==0);
        REQUIRE(gc_query_capabilities(machine,&caps)==GC_OK && caps==1543);
        REQUIRE(gc_read_registers(machine,&r)==GC_OK && r.pc==UINT32_C(0x80003100) && r.cr==0);
        for(unsigned i=0;i<32;++i)REQUIRE(r.gpr[i]==0);
        REQUIRE(gc_read_control_registers(machine,&c)==GC_OK && c.lr==0);
        REQUIRE(gc_read_memory(machine,UINT32_C(0x80004000),bytes,4)==GC_OK && memcmp(bytes,input,4)==0);
        REQUIRE(gc_read_memory(machine,UINT32_C(0x80004004),bytes,4)==GC_OK && memcmp(bytes,zero,4)==0);
        for(uint32_t address=UINT32_C(0x8000f000);address<UINT32_C(0x80010010);address+=4) {
            REQUIRE(gc_read_memory(machine,address,bytes,4)==GC_OK && memcmp(bytes,zero,4)==0);
        }
        REQUIRE(gc_advance(machine,25,&p)==GC_OK && p.stop==GC_BUDGET_EXHAUSTED && p.retired==25 && p.pc==UINT32_C(0x80003114));
        REQUIRE(gc_read_memory(machine,UINT32_C(0x80004004),bytes,4)==GC_OK);
        uint32_t observed=(uint32_t)bytes[0]<<24 | (uint32_t)bytes[1]<<16 | (uint32_t)bytes[2]<<8 | bytes[3];
        if(observed!=29) {fprintf(stderr,"CONSUMER_COMPILED_RESULT_FAIL observed=%u expected=29\n",(unsigned)observed);goto cleanup;}
        REQUIRE(gc_read_registers(machine,&r)==GC_OK && r.gpr[1]==UINT32_C(0x80010000) && r.gpr[3]==29);
        REQUIRE(gc_read_control_registers(machine,&c)==GC_OK && c.lr==UINT32_C(0x8000310c));
        REQUIRE(gc_advance(machine,8,&p)==GC_OK && p.stop==GC_BUDGET_EXHAUSTED && p.retired==8 && p.pc==UINT32_C(0x80003114));
        if(!pass)REQUIRE(gc_reset(machine)==GC_OK && gc_reset(machine)==GC_OK);
    }
    puts("CONSUMER_PASS format=COMPILED profile=homebrew-flat-mem1-1 retired=25 mailbox=29");result=0;
cleanup:
    gc_destroy(machine);return result;
}
static int surface(const char *input_path, const char *output_path) {
    static const char header[] = "P5\n64 48\n255\n";
    uint8_t image[1081], raw[6144], pgm[sizeof(header)-1+3072];
    uint8_t mailbox[4];
    size_t size;
    const char *reason = read_fixture(input_path, image, 1080, &size);
    if (reason) {
        fprintf(stderr, "CONSUMER_INPUT_FAIL route=SURFACE reason=%s\n", reason);
        return 2;
    }
    if (size != 1080) {
        fputs("CONSUMER_INPUT_FAIL route=SURFACE reason=size\n", stderr);
        return 2;
    }

    gc_machine *machine = NULL;
    gc_status status = gc_create_homebrew(GC_CONTENT_ELF, image, size, &machine);
    if (status != GC_OK) {
        if (status == GC_MALFORMED_CONTENT || status == GC_UNSUPPORTED_CONTENT) {
            fputs("CONSUMER_INPUT_FAIL route=SURFACE reason=load\n", stderr);
            return 2;
        }
        fprintf(stderr, "CONSUMER_CORE_FAIL route=SURFACE status=%u\n", (unsigned)status);
        return 1;
    }
    memset(image, 0, sizeof(image));

    gc_profile_info profile;
    uint32_t capabilities;
    if (gc_query_profile(machine, &profile) != GC_OK ||
        profile.id != GC_PROFILE_HOMEBREW ||
        strcmp(profile.name, "homebrew-flat-mem1-1") != 0 ||
        profile.ram_base != UINT32_C(0x80000000) ||
        profile.ram_size != UINT32_C(0x01800000) ||
        gc_query_capabilities(machine, &capabilities) != GC_OK || capabilities != 1543 ||
        gc_require_capabilities(machine, GC_CAP_BOOT) != GC_UNSUPPORTED_CAPABILITY) {
        fputs("CONSUMER_SURFACE_RESULT_FAIL reason=profile_or_capability\n", stderr);
        gc_destroy(machine);
        return 1;
    }

    uint32_t retired = 0;
    int complete = 0;
    while (retired < 4096) {
        gc_progress progress;
        gc_registers registers;
        status = gc_advance(machine, 1, &progress);
        if (status != GC_OK || progress.retired != 1 ||
            progress.stop != GC_BUDGET_EXHAUSTED ||
            gc_read_registers(machine, &registers) != GC_OK ||
            gc_read_memory(machine, UINT32_C(0x80006800), mailbox,
                           sizeof(mailbox)) != GC_OK) {
            fprintf(stderr, "CONSUMER_SURFACE_RESULT_FAIL reason=execution retired=%u\n",
                    (unsigned)retired);
            gc_destroy(machine);
            return 1;
        }
        retired += progress.retired;
        uint32_t marker = (uint32_t)mailbox[0] << 24 |
                          (uint32_t)mailbox[1] << 16 |
                          (uint32_t)mailbox[2] << 8 | mailbox[3];
        if (marker == 1 && registers.pc == UINT32_C(0x8000310c)) {
            complete = 1;
            break;
        }
    }
    if (!complete || retired != 1629) {
        fprintf(stderr, "CONSUMER_SURFACE_RESULT_FAIL reason=completion retired=%u complete=%u\n",
                (unsigned)retired, (unsigned)complete);
        gc_destroy(machine);
        return 1;
    }
    if (gc_read_memory(machine, UINT32_C(0x80005000), raw, sizeof(raw)) != GC_OK) {
        fputs("CONSUMER_SURFACE_RESULT_FAIL reason=memory\n", stderr);
        gc_destroy(machine);
        return 1;
    }

    size_t pixel = 0;
    for (unsigned row = 0; row < 48; ++row) {
        uint8_t expected_y = (const uint8_t[]){16, 80, 160, 235}[row / 12];
        for (unsigned group = 0; group < 32; ++group) {
            size_t offset = (size_t)row * 128 + group * 4;
            const uint8_t expected[4] = {expected_y, 128, expected_y, 128};
            for (unsigned byte = 0; byte < 4; ++byte) {
                if (raw[offset + byte] != expected[byte]) {
                    fprintf(stderr,
                            "CONSUMER_SURFACE_RESULT_FAIL reason=raw offset=%u observed=%u expected=%u\n",
                            (unsigned)(offset + byte), (unsigned)raw[offset + byte],
                            (unsigned)expected[byte]);
                    gc_destroy(machine);
                    return 1;
                }
            }
            pgm[sizeof(header)-1 + pixel++] = raw[offset];
            pgm[sizeof(header)-1 + pixel++] = raw[offset + 2];
        }
    }
    memcpy(pgm, header, sizeof(header)-1);
    gc_destroy(machine);

    FILE *output = fopen(output_path, "wbx");
    if (!output) {
        fputs("CONSUMER_OUTPUT_FAIL route=SURFACE reason=open\n", stderr);
        return 3;
    }
    size_t written = fwrite(pgm, 1, sizeof(pgm), output);
    int close_failed = fclose(output) != 0;
    if (written != sizeof(pgm) || close_failed) {
        remove(output_path);
        fprintf(stderr, "CONSUMER_OUTPUT_FAIL route=SURFACE reason=%s\n",
                written != sizeof(pgm) ? "write" : "close");
        return 3;
    }
    puts("CONSUMER_PASS route=SURFACE profile=homebrew-flat-mem1-1 retired=1629 pgm=64x48");
    return 0;
}
int main(int argc,char **argv) {
    if(argc>=2 && strcmp(argv[1],"--surface")==0) {
        if(argc!=4) {fputs("CONSUMER_INPUT_FAIL route=SURFACE reason=argument\n",stderr);return 2;}
        return surface(argv[2],argv[3]);
    }
    if(argc>=2 && strcmp(argv[1],"--compiled")==0) {
        if(argc!=3) {fputs("CONSUMER_INPUT_FAIL route=COMPILED reason=argument\n",stderr);return 2;}
        return compiled(argv[2]);
    }
    if (argc!=1 && argc!=3) {fputs("CONSUMER_USAGE_FAIL expected=0_or_2_paths\n",stderr);return 2;}
    int result=synthetic();if(result || argc==1) return result;
    result=homebrew(GC_CONTENT_DOL,"DOL",argv[1]);
    return result ? result : homebrew(GC_CONTENT_ELF,"ELF",argv[2]);
}
