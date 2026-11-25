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
/* The VI route reads every flipped field of the admitted homebrew-vi-1 guest through the installed
 * header and archive only. The expectation below is this application's own literal band specification
 * (640 x 240 YUYV, four bands of 60 rows, eight fields of four frames), not anything the core reports. */
#define VI_PRODUCT_SIZE 2128u
#define VI_FIELDS 8u
#define VI_FRAMES 4u
#define VI_ROW_BYTES 1280u
#define VI_FIELD_BYTES 307200u
#define VI_ROWS_PER_BAND 60u
#define VI_RETIRED_BOUND 22000000u
#define VI_IDLE_PC UINT32_C(0x8000310c)
#define VI_MAILBOX UINT32_C(0x80008000)
#define VI_FIELD_TICKS UINT64_C(8108100)
#define VI_BUFFER_BYTES 829440u /* 720 x 576 x 2, the largest frame the core can latch */
#define VI_FNV_BASIS UINT64_C(0xcbf29ce484222325)
#define VI_FNV_PRIME UINT64_C(0x100000001b3)
#define VI_FAIL(...) do { fprintf(stderr, __VA_ARGS__); result = 1; goto cleanup; } while (0)

static uint8_t vi_frame[VI_BUFFER_BYTES];

/* The expected byte at an offset of the latched field with a serial: frame (serial + 1) / 2, parity
 * (serial - 1) % 2, band row / 60; bytes Y0 Cb Y1 Cr with the luma rising two per frame and one per parity. */
static uint8_t vi_expected(unsigned serial, size_t offset) {
    static const uint8_t base_luma[4] = {16, 80, 160, 224};
    unsigned frame = (serial + 1u) / 2u, parity = (serial - 1u) % 2u;
    unsigned band = (unsigned)(offset / VI_ROW_BYTES) / VI_ROWS_PER_BAND;
    switch (offset & 3u) {
    case 0: case 2: return (uint8_t)(base_luma[band] + 2u * (frame - 1u) + parity);
    case 1: return (uint8_t)(96u + 16u * (frame - 1u));
    default: return (uint8_t)(160u - 16u * (frame - 1u));
    }
}

static int vi_route(const char *path) {
    static const uint32_t mailbox_words[8] = {4, 0, 0, 1, 1, 1, 0, 0};
    uint8_t image[VI_PRODUCT_SIZE + 1u], raw[32];
    size_t size;
    const char *reason = read_fixture(path, image, VI_PRODUCT_SIZE, &size);
    if (!reason && size != VI_PRODUCT_SIZE) reason = "size";
    if (reason) {
        fprintf(stderr, "CONSUMER_INPUT_FAIL route=VI reason=%s\n", reason);
        return 2;
    }
    gc_machine *machine = NULL;
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_VI, GC_CONTENT_ELF};
    gc_status status = gc_create_homebrew_ex(&options, image, size, &machine);
    if (status != GC_OK) {
        if (status == GC_MALFORMED_CONTENT || status == GC_UNSUPPORTED_CONTENT) {
            fputs("CONSUMER_INPUT_FAIL route=VI reason=load\n", stderr);
            return 2;
        }
        fprintf(stderr, "CONSUMER_CORE_FAIL route=VI status=%u\n", (unsigned)status);
        return 1;
    }
    memset(image, 0, sizeof(image)); /* Original input cannot supply later execution. */

    int result = 1;
    gc_profile_info profile;
    gc_video_info info, again;
    gc_progress progress;
    uint32_t capabilities, retired = 0;
    uint64_t last = 0, bytes_seen = 0, digest = VI_FNV_BASIS;
    memset(&info, 0xa5, sizeof(info));
    info.struct_size = (uint32_t)sizeof(info);
    if (gc_query_profile(machine, &profile) != GC_OK || profile.id != GC_PROFILE_HOMEBREW_VI ||
        strcmp(profile.name, "homebrew-vi-1") != 0 || strcmp(GC_HOMEBREW_VI_PROFILE, "homebrew-vi-1") != 0 ||
        gc_query_capabilities(machine, &capabilities) != GC_OK || capabilities != 7719 ||
        gc_require_capabilities(machine, GC_CAP_VIDEO) != GC_OK ||
        gc_require_capabilities(machine, GC_CAP_BOOT) != GC_UNSUPPORTED_CAPABILITY)
        VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=profile_or_capability\n");
    if (gc_query_video(machine, &info) != GC_NO_FRAME) VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=first_query\n");

    while (retired < VI_RETIRED_BOUND) {
        if (gc_advance(machine, GC_MAX_BUDGET, &progress) != GC_OK || progress.stop != GC_BUDGET_EXHAUSTED ||
            progress.retired != GC_MAX_BUDGET)
            VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=execution retired=%u\n", (unsigned)retired);
        retired += progress.retired;
        info.struct_size = (uint32_t)sizeof(info);
        status = gc_query_video(machine, &info);
        if (status != GC_OK && status != GC_NO_FRAME)
            VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=query status=%u\n", (unsigned)status);
        if (status == GC_OK && info.field_serial != last) {
            const unsigned serial = (unsigned)info.field_serial;
            if (info.field_serial != last + 1u || serial > VI_FIELDS || info.struct_size != sizeof(info) ||
                info.flags != 0 || info.format != GC_VIDEO_YUYV422 || info.parity != (serial - 1u) % 2u ||
                info.width != 640 || info.height != 240 || info.stride_bytes != VI_ROW_BYTES ||
                info.required_bytes != VI_FIELD_BYTES || info.latch_tick != VI_FIELD_TICKS * serial)
                VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=info serial=%u\n", serial);
            memset(&again, 0x5a, sizeof(again));
            again.struct_size = (uint32_t)sizeof(again);
            if (gc_read_video(machine, &again, vi_frame, sizeof(vi_frame)) != GC_OK ||
                memcmp(&again, &info, sizeof(info)) != 0)
                VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=read serial=%u\n", serial);
            for (size_t offset = 0; offset < VI_FIELD_BYTES; ++offset) {
                uint8_t expected = vi_expected(serial, offset);
                if (vi_frame[offset] != expected)
                    VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=raw serial=%u offset=%lu observed=%u expected=%u\n",
                            serial, (unsigned long)offset, (unsigned)vi_frame[offset], (unsigned)expected);
                digest = (digest ^ vi_frame[offset]) * VI_FNV_PRIME;
            }
            bytes_seen += VI_FIELD_BYTES;
            last = info.field_serial;
        }
        if (progress.pc == VI_IDLE_PC) break;
    }
    if (last != VI_FIELDS || bytes_seen != (uint64_t)VI_FIELDS * VI_FIELD_BYTES || progress.pc != VI_IDLE_PC)
        VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=completion retired=%u serial=%u\n", (unsigned)retired, (unsigned)last);
    if (gc_read_memory(machine, VI_MAILBOX, raw, sizeof(raw)) != GC_OK) VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=memory\n");
    for (unsigned i = 0; i < 8; ++i) {
        uint32_t word = (uint32_t)raw[4*i] << 24 | (uint32_t)raw[4*i+1] << 16 | (uint32_t)raw[4*i+2] << 8 | raw[4*i+3];
        if (word != mailbox_words[i]) VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=mailbox word=%u observed=%u\n", i, (unsigned)word);
    }

    /* Interface controls on the latched serial 8: a too-small capacity reports the size and writes no pixel,
     * a zero capacity needs no buffer, and a wrong struct_size is refused without touching the output. */
    memset(vi_frame, 0xa5, sizeof(vi_frame));
    memset(&again, 0x5a, sizeof(again));
    again.struct_size = (uint32_t)sizeof(again);
    if (gc_read_video(machine, &again, vi_frame, VI_FIELD_BYTES - 1u) != GC_BUFFER_TOO_SMALL ||
        memcmp(&again, &info, sizeof(info)) != 0)
        VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=api_control control=small_buffer\n");
    for (size_t offset = 0; offset < sizeof(vi_frame); ++offset)
        if (vi_frame[offset] != 0xa5) VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=api_control control=small_buffer_written\n");
    memset(&again, 0x5a, sizeof(again));
    again.struct_size = (uint32_t)sizeof(again);
    if (gc_read_video(machine, &again, NULL, 0) != GC_BUFFER_TOO_SMALL || again.required_bytes != VI_FIELD_BYTES ||
        again.field_serial != VI_FIELDS)
        VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=api_control control=null_buffer\n");
    memset(&again, 0x5a, sizeof(again));
    again.struct_size = (uint32_t)sizeof(again) - 1u;
    if (gc_read_video(machine, &again, vi_frame, sizeof(vi_frame)) != GC_INVALID_ARGUMENT ||
        again.struct_size != (uint32_t)sizeof(again) - 1u || again.field_serial != UINT64_C(0x5a5a5a5a5a5a5a5a))
        VI_FAIL("CONSUMER_VI_RESULT_FAIL reason=api_control control=struct_size\n");

    printf("CONSUMER_PASS route=VI profile=homebrew-vi-1 fields=%u frames=%u bytes=%llu fnv1a64=%016llx\n",
           VI_FIELDS, VI_FRAMES, (unsigned long long)bytes_seen, (unsigned long long)digest);
    result = 0;
cleanup:
    gc_destroy(machine);
    return result;
}
int main(int argc,char **argv) {
    if(argc>=2 && strcmp(argv[1],"--vi")==0) {
        if(argc!=3) {fputs("CONSUMER_INPUT_FAIL route=VI reason=argument\n",stderr);return 2;}
        return vi_route(argv[2]);
    }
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
