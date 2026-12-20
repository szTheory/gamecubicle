#include <gamecubicle/gamecubicle.h>
#include "game_replay.h"
#include "game_gx_replay.h"

#include <errno.h>
#include <inttypes.h>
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
/* The PAD route replays a hand-copied literal tape of pad states against the admitted homebrew-si-1 guest through
 * the installed header and archive only, reads every latched field and every port's rumble record, and compares
 * them with this application's own literal expectation (block draws, palette, row offsets, rumble records, reset
 * expectation). Nothing here is read from a generated header or computed by the core. Everything is spec-derived
 * and hardware-unverified, and says nothing about a physical controller. A set is applied between two gc_advance
 * calls after exactly tick / 3 retired instructions (3 model ticks per instruction), and gc_read_guest_time is
 * read before every set to assert that tick. */
#define PAD_PRODUCT_SIZE 2556u
#define PAD_CAPABILITIES 7735u
#define PAD_TICKS_PER_INSTRUCTION 3u
#define PAD_TAPE_COUNT 28u
#define PAD_FIELDS 19u
#define PAD_FRAMES 8u
#define PAD_FIELD_TICKS UINT64_C(8108100)
#define PAD_ROW_WORDS 320u
#define PAD_ROW_BYTES (4u * PAD_ROW_WORDS)
#define PAD_FIELD_ROWS 240u
#define PAD_FIELD_BYTES (PAD_ROW_BYTES * PAD_FIELD_ROWS)
#define PAD_END_RETIRED (PAD_FIELDS * PAD_FIELD_TICKS / PAD_TICKS_PER_INSTRUCTION)
#define PAD_MAILBOX UINT32_C(0x80008000)
#define PAD_MAILBOX_WORDS 20u
#define PAD_NOMINAL_BUDGET 4096u
#define PAD_FINE_BUDGET 17u
#define PAD_MIXED_SEED UINT32_C(0x2F6B1D93)
#define PAD_WRONG_SET_PORT 2u
#define PAD_WRONG_SET_TICK UINT64_C(113235405)
#define PAD_PORTS GC_PAD_PORTS

struct pad_tuple { uint64_t tick; uint8_t port, device; uint16_t buttons; int8_t sx, sy, cx, cy; uint8_t tl, tr; };
struct pad_draw { uint16_t column; uint8_t group; uint32_t word; };
struct pad_rumble { uint8_t motor; uint32_t generation; uint64_t tick; };
static const uint16_t pad_band_origin[4] = {0, 80, 160, 240};

static const uint32_t pad_palette[32] = {
    UINT32_C(0x306030A0), UINT32_C(0x606060A0), UINT32_C(0x906090A0), UINT32_C(0xC060C0A0),
    UINT32_C(0x406040A0), UINT32_C(0x706070A0), UINT32_C(0xA060A0A0), UINT32_C(0xD060D0A0),
    UINT32_C(0x30A03060), UINT32_C(0x60A06060), UINT32_C(0x90A09060), UINT32_C(0xC0A0C060),
    UINT32_C(0x40A04060), UINT32_C(0x70A07060), UINT32_C(0xA0A0A060), UINT32_C(0xD0A0D060),
    UINT32_C(0x30503050), UINT32_C(0x60506050), UINT32_C(0x90509050), UINT32_C(0xC050C050),
    UINT32_C(0x40504050), UINT32_C(0x70507050), UINT32_C(0xA050A050), UINT32_C(0xD050D050),
    UINT32_C(0x30B030B0), UINT32_C(0x60B060B0), UINT32_C(0x90B090B0), UINT32_C(0xC0B0C0B0),
    UINT32_C(0x40B040B0), UINT32_C(0x70B070B0), UINT32_C(0xA0B0A0B0), UINT32_C(0xD0B0D0B0),
};
static const uint32_t pad_row_offset[32] = {
    0, 2560, 5120, 7680, 10240, 12800, 15360, 17920,
    20480, 23040, 25600, 28160, 30720, 33280, 35840, 38400,
    40960, 43520, 46080, 48640, 51200, 53760, 56320, 58880,
    61440, 64000, 66560, 69120, 71680, 74240, 76800, 79360,
};
static const struct pad_tuple pad_tape[PAD_TAPE_COUNT] = {
    {9652500, 0, 1, 0x0000, 0, 0, 0, 0, 0, 0},
    {9652500, 1, 1, 0x0000, 0, 0, 0, 0, 0, 0},
    {9652500, 2, 1, 0x0000, 0, 0, 0, 0, 0, 0},
    {9652500, 3, 1, 0x0000, 0, 0, 0, 0, 0, 0},
    {25868700, 0, 1, 0x0100, -128, -128, 0, 0, 0, 0},
    {25868700, 1, 1, 0x0200, -128, 127, 0, 0, 0, 0},
    {25868700, 2, 1, 0x0300, 127, -128, 0, 0, 0, 0},
    {25868700, 3, 1, 0x0000, 127, 127, 0, 0, 0, 0},
    {42084900, 0, 1, 0x0000, -64, 64, 0, 0, 0, 128},
    {42084900, 1, 1, 0x0000, 64, -64, 0, 0, 128, 0},
    {42084900, 2, 1, 0x0060, 0, 0, 0, 0, 0, 0},
    {42084900, 3, 1, 0x0000, 32, -32, 0, 0, 127, 127},
    {58301100, 0, 1, 0x1F7F, 127, -128, 0, 0, 0, 0},
    {58301100, 1, 1, 0x0100, -1, 1, 0, 0, 0, 0},
    {58301100, 2, 1, 0x0200, 1, -1, 0, 0, 0, 0},
    {58301100, 3, 1, 0x1C00, -127, 126, 0, 0, 0, 0},
    {74517300, 0, 1, 0x0104, -96, 96, -64, 32, 16, 32},
    {74517300, 1, 1, 0x0208, 96, -96, 64, -32, 48, 192},
    {74517300, 2, 1, 0x0610, 16, 48, 8, -8, 160, 64},
    {74517300, 3, 1, 0x1301, -16, -48, 120, -120, 255, 255},
    {90733500, 0, 1, 0x0400, 112, 112, 0, 0, 0, 128},
    {90733500, 1, 1, 0x0300, -32, 32, 0, 0, 128, 0},
    {90733500, 2, 1, 0x0001, 8, -8, 0, 0, 0, 0},
    {90733500, 3, 0, 0x0000, 0, 0, 0, 0, 0, 0},
    {106949700, 0, 1, 0x0000, -128, 127, 0, 0, 0, 0},
    {106949700, 1, 1, 0x0200, 127, 127, 0, 0, 0, 128},
    {113235405, 2, 1, 0x0100, -128, -128, 0, 0, 255, 127},
    {123165900, 3, 1, 0x0001, 0, 0, 0, 0, 0, 0},
};
static const struct pad_draw pad_draws[8][4] = {
    {{0, 0, UINT32_C(0x306030A0)}, {80, 0, UINT32_C(0x30A03060)}, {160, 0, UINT32_C(0x30503050)}, {240, 0, UINT32_C(0x30B030B0)}},
    {{32, 16, UINT32_C(0x306030A0)}, {112, 16, UINT32_C(0x30A03060)}, {192, 16, UINT32_C(0x30503050)}, {272, 16, UINT32_C(0x30B030B0)}},
    {{0, 0, UINT32_C(0x606060A0)}, {80, 31, UINT32_C(0x90A09060)}, {223, 0, UINT32_C(0xC050C050)}, {303, 31, UINT32_C(0x30B030B0)}},
    {{16, 24, UINT32_C(0x406040A0)}, {128, 8, UINT32_C(0x30A03060)}, {192, 16, UINT32_C(0x30503050)}, {280, 12, UINT32_C(0x30B030B0)}},
    {{63, 0, UINT32_C(0xC060C0A0)}, {111, 16, UINT32_C(0x60A06060)}, {192, 15, UINT32_C(0x90509050)}, {240, 31, UINT32_C(0x30B030B0)}},
    {{8, 28, UINT32_C(0x606060A0)}, {136, 4, UINT32_C(0xA0A0A060)}, {196, 22, UINT32_C(0x90509050)}, {268, 10, UINT32_C(0xD0B0D0B0)}},
    {{60, 30, UINT32_C(0x406040A0)}, {104, 20, UINT32_C(0xC0A0C060)}, {194, 15, UINT32_C(0x30503050)}, {268, 10, UINT32_C(0xD0B0D0B0)}},
    {{0, 31, UINT32_C(0x306030A0)}, {143, 31, UINT32_C(0xA0A0A060)}, {160, 0, UINT32_C(0x60506050)}, {268, 10, UINT32_C(0xD0B0D0B0)}},
};
static const struct pad_rumble pad_rumble_table[19][4] = {
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}},
    {{1, 1, 48880260}, {2, 1, 48880260}, {0, 0, 0}, {0, 0, 0}},
    {{1, 1, 48880260}, {2, 1, 48880260}, {0, 0, 0}, {0, 0, 0}},
    {{0, 2, 65096460}, {0, 2, 65096460}, {0, 0, 0}, {0, 0, 0}},
    {{0, 2, 65096460}, {0, 2, 65096460}, {0, 0, 0}, {0, 0, 0}},
    {{0, 2, 65096460}, {1, 3, 81312660}, {2, 1, 81312660}, {1, 1, 81312660}},
    {{0, 2, 65096460}, {1, 3, 81312660}, {2, 1, 81312660}, {0, 2, 90733500}},
    {{1, 3, 97528860}, {2, 4, 97528860}, {0, 2, 97528860}, {0, 2, 90733500}},
    {{1, 3, 97528860}, {2, 4, 97528860}, {0, 2, 97528860}, {0, 2, 90733500}},
    {{0, 4, 113745060}, {1, 5, 113745060}, {2, 3, 113745060}, {0, 2, 90733500}},
    {{0, 4, 113745060}, {1, 5, 113745060}, {2, 3, 113745060}, {1, 3, 129451608}},
    {{0, 4, 113745060}, {1, 5, 113745060}, {2, 3, 113745060}, {1, 3, 129451608}},
    {{0, 4, 113745060}, {1, 5, 113745060}, {2, 3, 113745060}, {1, 3, 129451608}},
    {{0, 4, 113745060}, {0, 6, 146177460}, {0, 4, 146177460}, {0, 4, 146177460}},
};
static const uint8_t pad_displayed[19] = {0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 0};
static const uint8_t pad_completed[19] = {1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 8, 8, 8};
static const uint32_t pad_mailbox_samples[4] = {7, 7, 7, 6};
static const struct pad_draw pad_reset_draws[4] = {{0, 31, UINT32_C(0x306030A0)}, {143, 31, UINT32_C(0xA0A0A060)}, {160, 0, UINT32_C(0x60506050)}, {272, 16, UINT32_C(0x30B030B0)}};
static const struct pad_rumble pad_reset_steady[4] = {{0, 0, 0}, {1, 1, 16447860}, {2, 1, 16447860}, {0, 0, 0}};
static const struct pad_rumble pad_reset_final[4] = {{0, 0, 0}, {0, 2, 146177460}, {0, 2, 146177460}, {0, 0, 0}};
static const uint32_t pad_reset_samples[4] = {7, 7, 7, 7};
/* first_serial 3 */

enum { PAD_NOMINAL, PAD_FINE, PAD_MIXED, PAD_WRONG };

struct pad_run {
    gc_machine *machine;
    unsigned policy;
    int tape_on, reset_run;
    uint32_t rng;
    uint64_t retired, calls;
    unsigned next, seen;
    uint64_t digest, rumble_digest;
    unsigned sets, reads;
};

static uint8_t pad_buffers[2][2u * PAD_FIELD_BYTES];
static uint8_t pad_frame[PAD_FIELD_BYTES];
static unsigned pad_next_frame;

static void pad_put32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}
static uint32_t pad_get32(const uint8_t *p) {
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}
static uint32_t pad_xorshift(uint32_t *s) {
    uint32_t x = *s;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return *s = x;
}
static int pad_fail(const char *reason, unsigned field, unsigned port, unsigned long long offset,
                    unsigned long long observed, unsigned long long expected) {
    fprintf(stderr, "CONSUMER_PAD_RESULT_FAIL reason=%s field=%u port=%u offset=%llu observed=%llu expected=%llu\n",
            reason, field, port, offset, observed, expected);
    return 1;
}

/* One 8 x 8 block: eight rows of eight words at the row group's offset plus the column, the palette word repeated. */
static void pad_paint(uint8_t *buffer, const struct pad_draw *d) {
    for (unsigned line = 0; line < 8u; ++line) {
        const size_t start = (size_t)pad_row_offset[d->group] + (size_t)line * PAD_ROW_WORDS + d->column;
        for (unsigned column = 0; column < 8u; ++column) pad_put32(buffer + 4u * (start + column), d->word);
    }
}

/* Paint the frames completed by this serial (odd frames into buffer B = 1, even into A = 0); a reset rerun uses the
 * kept pads, so every frame after the first draws the same four blocks. */
static void pad_paint_frames(const struct pad_run *r, unsigned serial) {
    while (pad_next_frame <= PAD_FRAMES && pad_next_frame <= pad_completed[serial - 1u]) {
        for (unsigned port = 0; port < PAD_PORTS; ++port) {
            const struct pad_draw *d = (r->reset_run && pad_next_frame > 1u) ? &pad_reset_draws[port]
                                                                             : &pad_draws[pad_next_frame - 1u][port];
            pad_paint(pad_buffers[pad_next_frame % 2u], d);
        }
        ++pad_next_frame;
    }
}

static int pad_rumble_compare(const struct pad_run *r, unsigned serial, unsigned port, const gc_pad_output *o,
                              const struct pad_rumble *e) {
    const char *reason = r->reset_run ? "reset" : "rumble";
    if (o->struct_size != sizeof(*o) || o->reserved != 0)
        return pad_fail(reason, serial, port, 3, o->reserved, 0);
    if (o->motor != e->motor) return pad_fail(reason, serial, port, 0, o->motor, e->motor);
    if (o->generation != e->generation) return pad_fail(reason, serial, port, 1, o->generation, e->generation);
    if (o->change_tick != e->tick) return pad_fail(reason, serial, port, 2, o->change_tick, e->tick);
    return 0;
}

/* After a call: when a new field has latched, read it and every port's rumble record (a call is far shorter than
 * the distance from a field end to the next poll or set, so the record is the record at the latch) and compare
 * both with the literal expectation. Returns 0 on success, 1 on a result failure, 2 on a core failure. */
static int pad_observe(struct pad_run *r) {
    gc_video_info info, again;
    memset(&info, 0, sizeof(info));
    info.struct_size = (uint32_t)sizeof(info);
    const gc_status status = gc_query_video(r->machine, &info);
    if (status == GC_NO_FRAME) return 0;
    if (status != GC_OK) { fprintf(stderr, "CONSUMER_CORE_FAIL route=PAD status=%u\n", (unsigned)status); return 1; }
    if (info.field_serial == r->seen) return 0;
    const unsigned serial = r->seen + 1u;
    if (r->seen >= PAD_FIELDS || info.field_serial != serial || info.flags != 0 || info.format != GC_VIDEO_YUYV422 ||
        info.width != 2u * PAD_ROW_WORDS || info.height != PAD_FIELD_ROWS || info.stride_bytes != PAD_ROW_BYTES ||
        info.required_bytes != PAD_FIELD_BYTES || info.parity != r->seen % 2u ||
        info.latch_tick != PAD_FIELD_TICKS * serial)
        return pad_fail(r->reset_run ? "reset" : "raw", serial, 0, 0, info.field_serial, serial);
    memset(&again, 0, sizeof(again));
    again.struct_size = (uint32_t)sizeof(again);
    if (gc_read_video(r->machine, &again, pad_frame, sizeof(pad_frame)) != GC_OK || memcmp(&again, &info, sizeof(info)) != 0)
        return pad_fail(r->reset_run ? "reset" : "raw", serial, 0, 0, again.field_serial, serial);
    pad_paint_frames(r, serial);
    const uint8_t *buffer = pad_buffers[pad_displayed[serial - 1u]];
    const unsigned parity = r->seen % 2u;
    for (unsigned row = 0; row < PAD_FIELD_ROWS; ++row) {
        const uint8_t *expected = buffer + (size_t)(2u * row + parity) * PAD_ROW_BYTES;
        const uint8_t *got = pad_frame + (size_t)row * PAD_ROW_BYTES;
        if (memcmp(expected, got, PAD_ROW_BYTES) != 0) {
            for (unsigned i = 0; i < PAD_ROW_BYTES; ++i) {
                if (expected[i] == got[i]) continue;
                unsigned port = 0;
                while (port + 1u < PAD_PORTS && i / 4u >= pad_band_origin[port + 1u]) ++port;
                return pad_fail(r->reset_run ? "reset" : "raw", serial, port, (unsigned long long)row * PAD_ROW_BYTES + i,
                                got[i], expected[i]);
            }
        }
    }
    for (size_t i = 0; i < PAD_FIELD_BYTES; ++i) r->digest = (r->digest ^ pad_frame[i]) * VI_FNV_PRIME;
    for (uint32_t port = 0; port < PAD_PORTS; ++port) {
        gc_pad_output out;
        memset(&out, 0, sizeof(out));
        out.struct_size = (uint32_t)sizeof(out);
        if (gc_read_pad_output(r->machine, port, &out) != GC_OK) {
            fputs("CONSUMER_CORE_FAIL route=PAD status=rumble\n", stderr);
            return 1;
        }
        const struct pad_rumble *expected = &pad_rumble_table[serial - 1u][port];
        if (r->reset_run) expected = serial < 3u ? &pad_rumble_table[0][0] : serial < PAD_FIELDS ? &pad_reset_steady[port] : &pad_reset_final[port];
        if (pad_rumble_compare(r, serial, port, &out, expected)) return 1;
        const uint8_t bytes[5] = {(uint8_t)out.motor, (uint8_t)out.generation, (uint8_t)(out.generation >> 8),
                                  (uint8_t)(out.generation >> 16), (uint8_t)(out.generation >> 24)};
        for (unsigned i = 0; i < sizeof(bytes); ++i) r->rumble_digest = (r->rumble_digest ^ bytes[i]) * VI_FNV_PRIME;
    }
    ++r->seen;
    return 0;
}

static int pad_late_set(unsigned index) {
    return pad_tape[index].port == PAD_WRONG_SET_PORT && pad_tape[index].tick == PAD_WRONG_SET_TICK;
}

/* gc_read_guest_time before the set, asserting the exact tick, then the set. */
static int pad_apply(struct pad_run *r, unsigned index) {
    const struct pad_tuple *e = &pad_tape[index];
    gc_guest_time now;
    memset(&now, 0, sizeof(now));
    now.struct_size = (uint32_t)sizeof(now);
    if (gc_read_guest_time(r->machine, &now) != GC_OK || now.ticks_per_retired != PAD_TICKS_PER_INSTRUCTION ||
        now.ticks != r->retired * PAD_TICKS_PER_INSTRUCTION)
        return pad_fail("time", 0, e->port, index, now.ticks, r->retired * PAD_TICKS_PER_INSTRUCTION);
    ++r->reads;
    if (r->policy == PAD_WRONG && pad_late_set(index)) {
        /* Lands after the poll that follows its tick by one instruction, within one call of the tick. */
        if (now.ticks <= e->tick + PAD_TICKS_PER_INSTRUCTION ||
            now.ticks - e->tick > (uint64_t)PAD_NOMINAL_BUDGET * PAD_TICKS_PER_INSTRUCTION)
            return pad_fail("time", 0, e->port, index, now.ticks, e->tick);
    } else if (now.ticks != e->tick) {
        return pad_fail("time", 0, e->port, index, now.ticks, e->tick);
    }
    gc_pad_port pad;
    memset(&pad, 0, sizeof(pad));
    pad.struct_size = (uint32_t)sizeof(pad);
    pad.device = e->device ? GC_PAD_STANDARD : GC_PAD_NONE;
    if (e->device) {
        pad.buttons = e->buttons;
        pad.stick_x = e->sx; pad.stick_y = e->sy; pad.c_x = e->cx; pad.c_y = e->cy;
        pad.trigger_l = e->tl; pad.trigger_r = e->tr;
    }
    const gc_status status = gc_set_pad_port(r->machine, e->port, &pad);
    if (status != GC_OK) { fprintf(stderr, "CONSUMER_CORE_FAIL route=PAD status=%u\n", (unsigned)status); return 1; }
    ++r->sets;
    return 0;
}

static uint32_t pad_budget(struct pad_run *r) {
    switch (r->policy) {
    case PAD_FINE: return PAD_FINE_BUDGET;
    case PAD_MIXED: return 1u + pad_xorshift(&r->rng) % PAD_NOMINAL_BUDGET;
    default: return PAD_NOMINAL_BUDGET;
    }
}

/* Retire the whole run in calls of the policy's budget, each trimmed to the next cut (every tape tick; the wrong
 * policy leaves the one late set uncut so it lands after the call that contains its tick). */
static int pad_drive(struct pad_run *r) {
    memset(pad_buffers, 0, sizeof(pad_buffers));
    pad_next_frame = 1;
    r->retired = 0; r->calls = 0; r->next = 0; r->seen = 0;
    while (r->retired < PAD_END_RETIRED) {
        while (r->tape_on && r->next < PAD_TAPE_COUNT &&
               pad_tape[r->next].tick / PAD_TICKS_PER_INSTRUCTION <= r->retired) {
            const int rc = pad_apply(r, r->next);
            if (rc) return rc;
            ++r->next;
        }
        uint64_t limit = PAD_END_RETIRED;
        if (r->tape_on) {
            for (unsigned i = r->next; i < PAD_TAPE_COUNT; ++i) {
                if (r->policy == PAD_WRONG && pad_late_set(i)) continue;
                if (pad_tape[i].tick / PAD_TICKS_PER_INSTRUCTION < limit) limit = pad_tape[i].tick / PAD_TICKS_PER_INSTRUCTION;
                break;
            }
        }
        uint64_t n = pad_budget(r);
        if (limit <= r->retired) return pad_fail("time", 0, 0, r->next, limit, r->retired);
        if (n > limit - r->retired) n = limit - r->retired;
        gc_progress progress;
        memset(&progress, 0, sizeof(progress));
        if (gc_advance(r->machine, (uint32_t)n, &progress) != GC_OK || progress.retired != n ||
            progress.stop != GC_BUDGET_EXHAUSTED) {
            fprintf(stderr, "CONSUMER_CORE_FAIL route=PAD status=advance\n");
            return 1;
        }
        r->retired += n;
        ++r->calls;
        const int rc = pad_observe(r);
        if (rc) return rc;
    }
    if (r->seen != PAD_FIELDS) return pad_fail(r->reset_run ? "reset" : "raw", r->seen, 0, 0, r->seen, PAD_FIELDS);
    uint8_t raw[4u * PAD_MAILBOX_WORDS];
    if (gc_read_memory(r->machine, PAD_MAILBOX, raw, sizeof(raw)) != GC_OK) {
        fputs("CONSUMER_CORE_FAIL route=PAD status=memory\n", stderr);
        return 1;
    }
    const uint32_t *samples = r->reset_run ? pad_reset_samples : pad_mailbox_samples;
    if (pad_get32(raw) != PAD_FRAMES) return pad_fail(r->reset_run ? "reset" : "raw", 0, 0, 0, pad_get32(raw), PAD_FRAMES);
    if (pad_get32(raw + 4) != 0) return pad_fail(r->reset_run ? "reset" : "raw", 0, 0, 1, pad_get32(raw + 4), 0);
    for (unsigned port = 0; port < PAD_PORTS; ++port)
        if (pad_get32(raw + 4u * (6u + 4u * port)) != samples[port])
            return pad_fail(r->reset_run ? "reset" : "raw", 0, port, 6u + 4u * port, pad_get32(raw + 4u * (6u + 4u * port)), samples[port]);
    return 0;
}

/* The guest's drawing rule gives port p a palette word from its own eight (plain or bright, bits 25:24); a literal
 * draw outside that set is a transcription error in this file, refused before any guest runs. */
static int pad_tables_ok(void) {
    for (unsigned frame = 0; frame < PAD_FRAMES; ++frame)
        for (unsigned port = 0; port < PAD_PORTS; ++port) {
            int found = 0;
            for (unsigned i = 0; i < 8u; ++i) found |= pad_draws[frame][port].word == pad_palette[8u * port + i];
            if (!found) return 0;
        }
    for (unsigned port = 0; port < PAD_PORTS; ++port) {
        int found = 0;
        for (unsigned i = 0; i < 8u; ++i) found |= pad_reset_draws[port].word == pad_palette[8u * port + i];
        if (!found) return 0;
    }
    return 1;
}

/* API refusal matrix, run on the replay machine before any replay. Each of the eleven refusals asserts the documented
 * status in the documented order (NULL, capability before the struct size is read, struct size, port, flags,
 * reserved, device, button mask) and that nothing changed: the output record and the pad stay as created. A failed
 * assertion is a result failure (reason=matrix, field = the entry), never a smaller count. */
#define PAD_REFUSAL_ENTRIES 11u

static int pad_output_is(const gc_machine *machine, uint32_t port, uint32_t fill) {
    gc_pad_output out;
    memset(&out, 0, sizeof(out));
    out.struct_size = (uint32_t)sizeof(out);
    out.motor = out.generation = out.reserved = fill;
    out.change_tick = fill;
    if (gc_read_pad_output(machine, port, &out) != GC_OK) return 0;
    return out.motor == 0 && out.generation == 0 && out.reserved == 0 && out.change_tick == 0;
}

static int pad_refusal_matrix(gc_machine *machine, unsigned *refusals) {
    gc_pad_port pad;
    unsigned entry = 0;
#define PAD_SET_PAD(code) do { memset(&pad, 0, sizeof(pad)); pad.struct_size = (uint32_t)sizeof(pad); \
                               pad.device = GC_PAD_STANDARD; code } while (0)
#define PAD_REFUSED(status, expected) do { ++entry; \
        if ((status) != (expected)) return pad_fail("matrix", 0, 0, entry, (unsigned long long)(status), (unsigned long long)(expected)); \
        ++*refusals; } while (0)
    PAD_SET_PAD(;);
    PAD_REFUSED(gc_set_pad_port(machine, 0, NULL), GC_INVALID_ARGUMENT);                       /* 1 NULL pad */
    PAD_SET_PAD(pad.struct_size = (uint32_t)sizeof(pad) + 1u;);
    PAD_REFUSED(gc_set_pad_port(machine, 0, &pad), GC_INVALID_ARGUMENT);                       /* 2 struct size */
    PAD_SET_PAD(;);
    PAD_REFUSED(gc_set_pad_port(machine, GC_PAD_PORTS, &pad), GC_INVALID_ARGUMENT);            /* 3 port 4 */
    PAD_SET_PAD(pad.flags = 1u;);
    PAD_REFUSED(gc_set_pad_port(machine, 0, &pad), GC_INVALID_ARGUMENT);                       /* 4 flags */
    PAD_SET_PAD(pad.reserved = 1u;);
    PAD_REFUSED(gc_set_pad_port(machine, 0, &pad), GC_INVALID_ARGUMENT);                       /* 5 reserved */
    PAD_SET_PAD(pad.device = GC_PAD_STANDARD + 1u;);
    PAD_REFUSED(gc_set_pad_port(machine, 0, &pad), GC_INVALID_ARGUMENT);                       /* 6 device 2 */
    PAD_SET_PAD(pad.buttons = GC_PAD_BUTTON_MASK + 1u;);
    PAD_REFUSED(gc_set_pad_port(machine, 0, &pad), GC_INVALID_ARGUMENT);                       /* 7 buttons */
    /* 8: the input capability is absent on homebrew-vi-1, refused before the struct size (zero here) is read. */
    {
        static const uint32_t spin = UINT32_C(0x48000000);
        uint8_t dol[260] = {0};
        gc_machine *vi = NULL;
        pad_put32(dol, 256u); pad_put32(dol + 0x48, UINT32_C(0x80003100)); pad_put32(dol + 0x90, 4u);
        pad_put32(dol + 0xe0, UINT32_C(0x80003100)); pad_put32(dol + 256, spin);
        const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_VI, GC_CONTENT_DOL};
        if (gc_create_homebrew_ex(&options, dol, sizeof(dol), &vi) != GC_OK) return pad_fail("matrix", 0, 0, 8, 0, 1);
        memset(&pad, 0, sizeof(pad));
        const gc_status status = gc_set_pad_port(vi, 0, &pad);
        gc_destroy(vi);
        PAD_REFUSED(status, GC_UNSUPPORTED_CAPABILITY);
    }
    gc_pad_output out;
    memset(&out, 0xA5, sizeof(out));
    PAD_REFUSED(gc_read_pad_output(machine, 0, NULL), GC_INVALID_ARGUMENT);                   /* 9 NULL output */
    out.struct_size = (uint32_t)sizeof(out) - 1u;
    PAD_REFUSED(gc_read_pad_output(machine, 0, &out), GC_INVALID_ARGUMENT);                   /* 10 struct size */
    out.struct_size = (uint32_t)sizeof(out);
    PAD_REFUSED(gc_read_pad_output(machine, GC_PAD_PORTS, &out), GC_INVALID_ARGUMENT);        /* 11 port 4 */
#undef PAD_SET_PAD
#undef PAD_REFUSED
    if (out.struct_size != sizeof(out) || out.motor != 0xA5A5A5A5u || out.generation != 0xA5A5A5A5u ||
        out.reserved != 0xA5A5A5A5u || out.change_tick != UINT64_C(0xA5A5A5A5A5A5A5A5))
        return pad_fail("matrix", 0, 0, 12, out.motor, 0xA5A5A5A5u);
    if (entry != PAD_REFUSAL_ENTRIES) return pad_fail("matrix", 0, 0, 13, entry, PAD_REFUSAL_ENTRIES);
    for (uint32_t port = 0; port < PAD_PORTS; ++port)
        if (!pad_output_is(machine, port, 0xA5A5A5A5u)) return pad_fail("matrix", 0, port, 14, 1, 0);
    return 0;
}

/* TSTART/TCINT control on an in-memory hand-assembled DOL (header layout: text offset 256 at 0x00, address at 0x48,
 * size at 0x90, entry at 0xE0) on homebrew-si-1. The guest stores SICOMCSR with TSTART set (only bit 0, channel 0)
 * and reads it back into r5: TCINT (bit 31) reads set and TSTART (bit 0) reads 0, because the transfer completes
 * inside the store. Words, literal:
 *   3CE0CC00 lis r7,0xCC00      60E76400 ori r7,r7,0x6400   (SI base)
 *   3C800000 lis r4,0           60840001 ori r4,r4,1        (TSTART)
 *   90870034 stw r4,0x34(r7)    80A70034 lwz r5,0x34(r7)    48000000 b . */
static int pad_tstart_control(unsigned *tstart) {
    static const uint32_t words[7] = {UINT32_C(0x3CE0CC00), UINT32_C(0x60E76400), UINT32_C(0x3C800000),
                                      UINT32_C(0x60840001), UINT32_C(0x90870034), UINT32_C(0x80A70034),
                                      UINT32_C(0x48000000)};
    uint8_t dol[256 + 4u * 7u] = {0};
    for (unsigned i = 0; i < 7u; ++i) pad_put32(dol + 256 + 4u * i, words[i]);
    pad_put32(dol, 256u); pad_put32(dol + 0x48, UINT32_C(0x80003100)); pad_put32(dol + 0x90, 4u * 7u);
    pad_put32(dol + 0xe0, UINT32_C(0x80003100));
    gc_machine *machine = NULL;
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_SI, GC_CONTENT_DOL};
    if (gc_create_homebrew_ex(&options, dol, sizeof(dol), &machine) != GC_OK) return pad_fail("tstart", 0, 0, 0, 0, 1);
    gc_progress progress;
    gc_registers registers;
    memset(&progress, 0, sizeof(progress));
    int result = 0;
    if (gc_advance(machine, 6u, &progress) != GC_OK || progress.retired != 6u || gc_read_registers(machine, &registers) != GC_OK) {
        result = pad_fail("tstart", 0, 0, 1, progress.retired, 6);
    } else if (!(registers.gpr[5] >> 31) || (registers.gpr[5] & 1u)) {
        result = pad_fail("tstart", 0, 0, 2, registers.gpr[5], UINT32_C(0x80000000));
    } else {
        ++*tstart;
    }
    gc_destroy(machine);
    return result;
}

static int pad_route(const char *path, const char *partition) {
    static const char *const names[4] = {"nominal", "fine", "mixed", "wrong"};
    unsigned policy = 4;
    for (unsigned i = 0; i < 4; ++i) if (strcmp(partition, names[i]) == 0) policy = i;
    if (policy == 4) { fputs("CONSUMER_INPUT_FAIL route=PAD reason=argument\n", stderr); return 2; }
    static uint8_t image[PAD_PRODUCT_SIZE + 1u];
    size_t size;
    const char *reason = read_fixture(path, image, PAD_PRODUCT_SIZE, &size);
    if (!reason && size != PAD_PRODUCT_SIZE) reason = "size";
    if (reason) { fprintf(stderr, "CONSUMER_INPUT_FAIL route=PAD reason=%s\n", reason); return 2; }
    gc_machine *machine = NULL;
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_SI, GC_CONTENT_ELF};
    gc_status status = gc_create_homebrew_ex(&options, image, size, &machine);
    if (status != GC_OK) {
        if (status == GC_MALFORMED_CONTENT || status == GC_UNSUPPORTED_CONTENT) {
            fputs("CONSUMER_INPUT_FAIL route=PAD reason=load\n", stderr);
            return 2;
        }
        fprintf(stderr, "CONSUMER_CORE_FAIL route=PAD status=%u\n", (unsigned)status);
        return 1;
    }
    memset(image, 0, sizeof(image)); /* Original input cannot supply later execution or reset. */
    int result = 1, rc;
    gc_profile_info profile;
    uint32_t capabilities;
    struct pad_run run;
    unsigned reset_count = 0, sets = 0, refusals = 0, tstart = 0;
    uint64_t pixel_digest = 0, rumble_digest = 0;
    gc_video_info info;
    gc_guest_time now;
    if (gc_query_profile(machine, &profile) != GC_OK || profile.id != GC_PROFILE_HOMEBREW_SI ||
        strcmp(profile.name, "homebrew-si-1") != 0 || strcmp(GC_HOMEBREW_SI_PROFILE, "homebrew-si-1") != 0 ||
        gc_query_capabilities(machine, &capabilities) != GC_OK || capabilities != PAD_CAPABILITIES) {
        fputs("CONSUMER_PAD_RESULT_FAIL reason=profile_or_capability\n", stderr);
        goto cleanup;
    }
    if (!pad_tables_ok()) {
        fputs("CONSUMER_PAD_RESULT_FAIL reason=tables\n", stderr);
        goto cleanup;
    }
    /* The partition-independent checks come first: the refusal matrix on the replay machine, then TSTART/TCINT. */
    rc = pad_refusal_matrix(machine, &refusals);
    if (rc) { result = rc; goto cleanup; }
    rc = pad_tstart_control(&tstart);
    if (rc) { result = rc; goto cleanup; }
    memset(&run, 0, sizeof(run));
    run.machine = machine; run.policy = policy; run.tape_on = 1; run.rng = PAD_MIXED_SEED;
    run.digest = VI_FNV_BASIS; run.rumble_digest = VI_FNV_BASIS;
    rc = pad_drive(&run);
    if (rc) { result = rc; goto cleanup; }
    pixel_digest = run.digest; rumble_digest = run.rumble_digest; sets = run.sets;

    /* Reset keeps the pads: after gc_reset the guest reruns from tick 0 against the kept pads with no further set
     * and the rumble generations restarted. */
    memset(&info, 0, sizeof(info));
    info.struct_size = (uint32_t)sizeof(info);
    memset(&now, 0, sizeof(now));
    now.struct_size = (uint32_t)sizeof(now);
    if (gc_reset(machine) != GC_OK || gc_query_video(machine, &info) != GC_NO_FRAME ||
        gc_read_guest_time(machine, &now) != GC_OK || now.ticks != 0) {
        result = pad_fail("reset", 0, 0, 0, now.ticks, 0);
        goto cleanup;
    }
    ++run.reads;
    run.tape_on = 0; run.reset_run = 1; run.policy = PAD_NOMINAL;
    rc = pad_drive(&run);
    if (rc) { result = rc; goto cleanup; }
    ++reset_count;

    printf("CONSUMER_PASS route=PAD profile=homebrew-si-1 partition=%s fields=%u bytes=%llu fnv1a64=%016llx "
           "rumble_fnv1a64=%016llx sets=%u guest_time_reads=%u reset=%u refusals=%u tstart=%u\n",
           partition, PAD_FIELDS, (unsigned long long)PAD_FIELDS * PAD_FIELD_BYTES, (unsigned long long)pixel_digest,
           (unsigned long long)rumble_digest, sets, run.reads, reset_count, refusals, tstart);
    result = 0;
cleanup:
    gc_destroy(machine);
    return result;
}

/* --irq route: replays the v0.6 tape on the compiled ISR guest under interrupt delivery on
 * homebrew-int-1, reading everything through the installed header only. The pad tape, drawing and rumble tables above are
 * the independent v0.6 literals; the two digests below are the oracle's tape digest line. The counters on the pass line are
 * the consumer's own report from the inspector and the guest mailbox, not an independent proof: the proof of the counters
 * is the comparison with the oracle's guest counters made by the package verifier and the floor test. The drive loop
 * is bounded by the retire budget of the 19-field window and never by a wall-clock limit. */
#define IRQ_PRODUCT_SIZE 3728u
#define IRQ_CAPABILITIES 15927u
#define IRQ_MAILBOX_WORDS 26u
#define IRQ_EXT_ENTRIES 19u /* the oracle's inspector count at the window end (guest_ext_entries) */
#define IRQ_EXT_MARGIN 8u   /* a healthy run holds taken_external <= field serial + margin at every latch */
#define IRQ_VI_ENTRIES 18u
#define IRQ_FRAME_WORD 9u
#define IRQ_FNV UINT64_C(0x015c5382976e4725)
#define IRQ_RUMBLE_FNV UINT64_C(0x1c7eb80bd0d93265)
#define IRQ_DEC_RESET UINT32_C(0xFFFFFFFF)
/* The inspector state at the window end, the literals of python3 -I tools/irq_reference.py --guest-end-state: nothing pending,
 * the guest spinning with EE set (MSR and SRR1 0x8000), SRR0 the spin address, and the decrementer read between the two
 * inclusive bounds (the arming instruction lies within the setup bound). The set and read counts are the v0.6 tape length. */
#define IRQ_END_MSR UINT32_C(0x8000)
#define IRQ_END_SRR0 UINT32_C(0x8000310C)
#define IRQ_END_SRR1 UINT32_C(0x8000)
#define IRQ_END_DEC_MIN UINT32_C(0x002C1C3F)
#define IRQ_END_DEC_MAX UINT32_C(0x002C7DE7)
#define IRQ_PI_BIT16 UINT32_C(0x00010000)

struct irq_run {
    gc_machine *machine;
    unsigned policy;
    uint32_t rng;
    uint64_t retired;
    unsigned next, seen, sets, reads;
    uint64_t digest, rumble_digest;
    uint32_t mailbox[IRQ_MAILBOX_WORDS];
};

static int irq_fail(const char *reason, unsigned field, unsigned port, unsigned long long offset,
                    unsigned long long observed, unsigned long long expected) {
    fprintf(stderr, "CONSUMER_IRQ_RESULT_FAIL reason=%s field=%u port=%u offset=%llu observed=%llu expected=%llu\n",
            reason, field, port, offset, observed, expected);
    return 1;
}

static void irq_paint_frames(unsigned serial) {
    while (pad_next_frame <= PAD_FRAMES && pad_next_frame <= pad_completed[serial - 1u]) {
        for (unsigned port = 0; port < PAD_PORTS; ++port)
            pad_paint(pad_buffers[pad_next_frame % 2u], &pad_draws[pad_next_frame - 1u][port]);
        ++pad_next_frame;
    }
}

/* After a call: when a new field has latched, check the entry count against the starved bound, then read the field and every
 * port's rumble record and compare both with the literal expectation. Returns 0 on success, 1 on a failure. */
static int irq_observe(struct irq_run *r) {
    gc_video_info info, again;
    memset(&info, 0, sizeof(info));
    info.struct_size = (uint32_t)sizeof(info);
    const gc_status status = gc_query_video(r->machine, &info);
    if (status == GC_NO_FRAME) return 0;
    if (status != GC_OK) { fprintf(stderr, "CONSUMER_CORE_FAIL route=IRQ status=%u\n", (unsigned)status); return 1; }
    if (info.field_serial == r->seen) return 0;
    const unsigned serial = r->seen + 1u;
    gc_interrupt_state state;
    memset(&state, 0, sizeof(state));
    state.struct_size = (uint32_t)sizeof(state);
    if (gc_read_interrupt_state(r->machine, &state) != GC_OK) {
        fputs("CONSUMER_CORE_FAIL route=IRQ status=inspector\n", stderr);
        return 1;
    }
    if (state.taken_external > (uint64_t)serial + IRQ_EXT_MARGIN) {
        fprintf(stderr, "CONSUMER_IRQ_FAIL reason=starved margin=%u fields=%u\n", IRQ_EXT_MARGIN, PAD_FIELDS);
        return 1;
    }
    if (r->seen >= PAD_FIELDS || info.field_serial != serial || info.flags != 0 || info.format != GC_VIDEO_YUYV422 ||
        info.width != 2u * PAD_ROW_WORDS || info.height != PAD_FIELD_ROWS || info.stride_bytes != PAD_ROW_BYTES ||
        info.required_bytes != PAD_FIELD_BYTES || info.parity != r->seen % 2u ||
        info.latch_tick != PAD_FIELD_TICKS * serial)
        return irq_fail("raw", serial, 0, 0, info.field_serial, serial);
    memset(&again, 0, sizeof(again));
    again.struct_size = (uint32_t)sizeof(again);
    if (gc_read_video(r->machine, &again, pad_frame, sizeof(pad_frame)) != GC_OK || memcmp(&again, &info, sizeof(info)) != 0)
        return irq_fail("raw", serial, 0, 0, again.field_serial, serial);
    irq_paint_frames(serial);
    const uint8_t *buffer = pad_buffers[pad_displayed[serial - 1u]];
    const unsigned parity = r->seen % 2u;
    for (unsigned row = 0; row < PAD_FIELD_ROWS; ++row) {
        const uint8_t *expected = buffer + (size_t)(2u * row + parity) * PAD_ROW_BYTES;
        const uint8_t *got = pad_frame + (size_t)row * PAD_ROW_BYTES;
        if (memcmp(expected, got, PAD_ROW_BYTES) != 0) {
            for (unsigned i = 0; i < PAD_ROW_BYTES; ++i) {
                if (expected[i] == got[i]) continue;
                unsigned port = 0;
                while (port + 1u < PAD_PORTS && i / 4u >= pad_band_origin[port + 1u]) ++port;
                return irq_fail("raw", serial, port, (unsigned long long)row * PAD_ROW_BYTES + i, got[i], expected[i]);
            }
        }
    }
    for (size_t i = 0; i < PAD_FIELD_BYTES; ++i) r->digest = (r->digest ^ pad_frame[i]) * VI_FNV_PRIME;
    for (uint32_t port = 0; port < PAD_PORTS; ++port) {
        gc_pad_output out;
        memset(&out, 0, sizeof(out));
        out.struct_size = (uint32_t)sizeof(out);
        if (gc_read_pad_output(r->machine, port, &out) != GC_OK) {
            fputs("CONSUMER_CORE_FAIL route=IRQ status=rumble\n", stderr);
            return 1;
        }
        const struct pad_rumble *e = &pad_rumble_table[serial - 1u][port];
        if (out.struct_size != sizeof(out) || out.reserved != 0) return irq_fail("rumble", serial, port, 3, out.reserved, 0);
        if (out.motor != e->motor) return irq_fail("rumble", serial, port, 0, out.motor, e->motor);
        if (out.generation != e->generation) return irq_fail("rumble", serial, port, 1, out.generation, e->generation);
        if (out.change_tick != e->tick) return irq_fail("rumble", serial, port, 2, out.change_tick, e->tick);
        const uint8_t bytes[5] = {(uint8_t)out.motor, (uint8_t)out.generation, (uint8_t)(out.generation >> 8),
                                  (uint8_t)(out.generation >> 16), (uint8_t)(out.generation >> 24)};
        for (unsigned i = 0; i < sizeof(bytes); ++i) r->rumble_digest = (r->rumble_digest ^ bytes[i]) * VI_FNV_PRIME;
    }
    ++r->seen;
    return 0;
}

/* gc_read_guest_time before the set, asserting the exact tick (the wrong partition lets the one late set land after the
 * call that contains its tick), then the set. */
static int irq_apply(struct irq_run *r, unsigned index) {
    const struct pad_tuple *e = &pad_tape[index];
    gc_guest_time now;
    memset(&now, 0, sizeof(now));
    now.struct_size = (uint32_t)sizeof(now);
    if (gc_read_guest_time(r->machine, &now) != GC_OK || now.ticks_per_retired != PAD_TICKS_PER_INSTRUCTION ||
        now.ticks != r->retired * PAD_TICKS_PER_INSTRUCTION)
        return irq_fail("time", 0, e->port, index, now.ticks, r->retired * PAD_TICKS_PER_INSTRUCTION);
    ++r->reads;
    if (r->policy == PAD_WRONG && pad_late_set(index)) {
        if (now.ticks <= e->tick + PAD_TICKS_PER_INSTRUCTION ||
            now.ticks - e->tick > (uint64_t)PAD_NOMINAL_BUDGET * PAD_TICKS_PER_INSTRUCTION)
            return irq_fail("time", 0, e->port, index, now.ticks, e->tick);
    } else if (now.ticks != e->tick) {
        return irq_fail("time", 0, e->port, index, now.ticks, e->tick);
    }
    gc_pad_port pad;
    memset(&pad, 0, sizeof(pad));
    pad.struct_size = (uint32_t)sizeof(pad);
    pad.device = e->device ? GC_PAD_STANDARD : GC_PAD_NONE;
    if (e->device) {
        pad.buttons = e->buttons;
        pad.stick_x = e->sx; pad.stick_y = e->sy; pad.c_x = e->cx; pad.c_y = e->cy;
        pad.trigger_l = e->tl; pad.trigger_r = e->tr;
    }
    const gc_status status = gc_set_pad_port(r->machine, e->port, &pad);
    if (status != GC_OK) { fprintf(stderr, "CONSUMER_CORE_FAIL route=IRQ status=%u\n", (unsigned)status); return 1; }
    ++r->sets;
    return 0;
}

static uint32_t irq_budget(struct irq_run *r) {
    switch (r->policy) {
    case PAD_FINE: return PAD_FINE_BUDGET;
    case PAD_MIXED: return 1u + pad_xorshift(&r->rng) % PAD_NOMINAL_BUDGET;
    default: return PAD_NOMINAL_BUDGET;
    }
}

/* Retire the whole 19-field window in calls of the policy's budget, each trimmed to the next tape tick (the wrong policy
 * leaves the one late set uncut). The window end is the retire budget: the loop never runs past it. */
static int irq_drive(struct irq_run *r) {
    memset(pad_buffers, 0, sizeof(pad_buffers));
    pad_next_frame = 1;
    r->retired = 0; r->next = 0; r->seen = 0;
    while (r->retired < PAD_END_RETIRED) {
        while (r->next < PAD_TAPE_COUNT && pad_tape[r->next].tick / PAD_TICKS_PER_INSTRUCTION <= r->retired) {
            const int rc = irq_apply(r, r->next);
            if (rc) return rc;
            ++r->next;
        }
        uint64_t limit = PAD_END_RETIRED;
        for (unsigned i = r->next; i < PAD_TAPE_COUNT; ++i) {
            if (r->policy == PAD_WRONG && pad_late_set(i)) continue;
            if (pad_tape[i].tick / PAD_TICKS_PER_INSTRUCTION < limit) limit = pad_tape[i].tick / PAD_TICKS_PER_INSTRUCTION;
            break;
        }
        uint64_t n = irq_budget(r);
        if (limit <= r->retired) return irq_fail("time", 0, 0, r->next, limit, r->retired);
        if (n > limit - r->retired) n = limit - r->retired;
        gc_progress progress;
        memset(&progress, 0, sizeof(progress));
        if (gc_advance(r->machine, (uint32_t)n, &progress) != GC_OK || progress.retired != n ||
            progress.stop != GC_BUDGET_EXHAUSTED) {
            fputs("CONSUMER_CORE_FAIL route=IRQ status=advance\n", stderr);
            return 1;
        }
        r->retired += n;
        const int rc = irq_observe(r);
        if (rc) return rc;
    }
    if (r->seen != PAD_FIELDS) return irq_fail("raw", r->seen, 0, 0, r->seen, PAD_FIELDS);
    uint8_t raw[4u * IRQ_MAILBOX_WORDS];
    if (gc_read_memory(r->machine, PAD_MAILBOX, raw, sizeof(raw)) != GC_OK) {
        fputs("CONSUMER_CORE_FAIL route=IRQ status=memory\n", stderr);
        return 1;
    }
    for (unsigned i = 0; i < IRQ_MAILBOX_WORDS; ++i) r->mailbox[i] = pad_get32(raw + 4u * i);
    return 0;
}

/* The inspector reads, all through the installed header. Before the run: the reset state against the oracle's reset
 * literals (twice, equal), then a wrong struct size, a larger one, a NULL destination and a NULL machine, each refused with
 * GC_INVALID_ARGUMENT and leaving the caller's buffer unchanged, and the state read again afterwards equal byte for byte. On the
 * same image created as homebrew-si-1 (no interrupt capability) the read refuses with GC_UNSUPPORTED_CAPABILITY, even with a
 * zero struct size (the capability is checked before the size is read), leaving the buffer unchanged. */
static int irq_inspector_controls(gc_machine *machine, const uint8_t *image, size_t size, gc_interrupt_state *reset) {
    gc_interrupt_state again, buffer, kept;
    memset(reset, 0, sizeof(*reset));
    reset->struct_size = (uint32_t)sizeof(*reset);
    if (gc_read_interrupt_state(machine, reset) != GC_OK) return irq_fail("inspector", 0, 0, 1, 0, 1);
    if (reset->struct_size != sizeof(*reset) || reset->flags != 0 || reset->reserved != 0 || reset->msr != 0 ||
        reset->srr0 != 0 || reset->srr1 != 0 || reset->dec != IRQ_DEC_RESET || reset->pi_intsr != IRQ_PI_BIT16 ||
        reset->pi_intmr != 0 || reset->pending != 0 || reset->taken_external != 0 || reset->taken_decrementer != 0)
        return irq_fail("inspector", 0, 0, 2, reset->msr, 0);
    memset(&again, 0, sizeof(again));
    again.struct_size = (uint32_t)sizeof(again);
    if (gc_read_interrupt_state(machine, &again) != GC_OK || memcmp(&again, reset, sizeof(again)) != 0)
        return irq_fail("inspector", 0, 0, 3, again.dec, reset->dec);
    for (unsigned entry = 0; entry < 4u; ++entry) {
        memset(&buffer, 0xA5, sizeof(buffer));
        buffer.struct_size = (uint32_t)sizeof(buffer);
        if (entry == 0) buffer.struct_size = (uint32_t)sizeof(buffer) - 1u;
        if (entry == 1) buffer.struct_size = (uint32_t)sizeof(buffer) + 1u;
        kept = buffer;
        const gc_status status = entry == 2 ? gc_read_interrupt_state(machine, NULL)
                               : entry == 3 ? gc_read_interrupt_state(NULL, &buffer)
                                            : gc_read_interrupt_state(machine, &buffer);
        if (status != GC_INVALID_ARGUMENT || memcmp(&kept, &buffer, sizeof(buffer)) != 0)
            return irq_fail("refusal", 0, 0, 4u + entry, (unsigned long long)status, GC_INVALID_ARGUMENT);
    }
    memset(&again, 0, sizeof(again));
    again.struct_size = (uint32_t)sizeof(again);
    if (gc_read_interrupt_state(machine, &again) != GC_OK || memcmp(&again, reset, sizeof(again)) != 0)
        return irq_fail("refusal", 0, 0, 8, again.dec, reset->dec);
    gc_machine *legacy = NULL;
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_SI, GC_CONTENT_ELF};
    if (gc_create_homebrew_ex(&options, image, size, &legacy) != GC_OK) return irq_fail("refusal", 0, 0, 9, 0, 1);
    for (unsigned entry = 0; entry < 2u; ++entry) {
        memset(&buffer, 0xA5, sizeof(buffer));
        buffer.struct_size = entry ? 0u : (uint32_t)sizeof(buffer);
        kept = buffer;
        const gc_status status = gc_read_interrupt_state(legacy, &buffer);
        if (status != GC_UNSUPPORTED_CAPABILITY || memcmp(&kept, &buffer, sizeof(buffer)) != 0) {
            gc_destroy(legacy);
            return irq_fail("refusal", 0, 0, 10u + entry, (unsigned long long)status, GC_UNSUPPORTED_CAPABILITY);
        }
    }
    gc_destroy(legacy);
    return 0;
}

static int irq_route(const char *path, const char *partition) {
    static const char *const names[4] = {"nominal", "fine", "mixed", "wrong"};
    unsigned policy = 4;
    for (unsigned i = 0; i < 4; ++i) if (strcmp(partition, names[i]) == 0) policy = i;
    if (policy == 4) { fputs("CONSUMER_INPUT_FAIL route=IRQ reason=argument\n", stderr); return 2; }
    static uint8_t image[IRQ_PRODUCT_SIZE + 1u];
    size_t size;
    const char *reason = read_fixture(path, image, IRQ_PRODUCT_SIZE, &size);
    if (!reason && size != IRQ_PRODUCT_SIZE) reason = "size";
    if (reason) { fprintf(stderr, "CONSUMER_INPUT_FAIL route=IRQ reason=%s\n", reason); return 2; }
    gc_machine *machine = NULL;
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_INT, GC_CONTENT_ELF};
    gc_status status = gc_create_homebrew_ex(&options, image, size, &machine);
    if (status != GC_OK) {
        if (status == GC_MALFORMED_CONTENT || status == GC_UNSUPPORTED_CONTENT) {
            fputs("CONSUMER_INPUT_FAIL route=IRQ reason=load\n", stderr);
            return 2;
        }
        fprintf(stderr, "CONSUMER_CORE_FAIL route=IRQ status=%u\n", (unsigned)status);
        return 1;
    }
    int result = 1, rc;
    gc_profile_info profile;
    uint32_t capabilities;
    gc_interrupt_state reset, end;
    struct irq_run run;
    if (gc_query_profile(machine, &profile) != GC_OK || profile.id != GC_PROFILE_HOMEBREW_INT ||
        strcmp(profile.name, "homebrew-int-1") != 0 || strcmp(GC_HOMEBREW_INT_PROFILE, "homebrew-int-1") != 0 ||
        gc_query_capabilities(machine, &capabilities) != GC_OK || capabilities != IRQ_CAPABILITIES) {
        fputs("CONSUMER_IRQ_RESULT_FAIL reason=profile_or_capability\n", stderr);
        goto cleanup;
    }
    rc = irq_inspector_controls(machine, image, size, &reset);
    memset(image, 0, sizeof(image)); /* Original input cannot supply later execution or reset. */
    if (rc) { result = rc; goto cleanup; }
    memset(&run, 0, sizeof(run));
    run.machine = machine; run.policy = policy; run.rng = PAD_MIXED_SEED;
    run.digest = VI_FNV_BASIS; run.rumble_digest = VI_FNV_BASIS;
    rc = irq_drive(&run);
    if (rc) { result = rc; goto cleanup; }
    memset(&end, 0, sizeof(end));
    end.struct_size = (uint32_t)sizeof(end);
    if (gc_read_interrupt_state(machine, &end) != GC_OK) {
        fputs("CONSUMER_CORE_FAIL route=IRQ status=inspector\n", stderr);
        goto cleanup;
    }
    if (run.mailbox[0] != PAD_FRAMES || run.mailbox[1] != 0) {
        result = irq_fail("raw", 0, 0, run.mailbox[0] != PAD_FRAMES ? 0 : 1, run.mailbox[0] != PAD_FRAMES ? run.mailbox[0] : run.mailbox[1],
                          run.mailbox[0] != PAD_FRAMES ? PAD_FRAMES : 0);
        goto cleanup;
    }
    if (run.mailbox[20] != IRQ_VI_ENTRIES || run.mailbox[21] != 0 || run.mailbox[22] != 0 || run.mailbox[23] != 0 ||
        run.mailbox[25] != IRQ_FRAME_WORD || end.taken_external != IRQ_EXT_ENTRIES || end.taken_decrementer != 0) {
        result = irq_fail("counters", 0, 0, run.mailbox[20], end.taken_external, IRQ_EXT_ENTRIES);
        goto cleanup;
    }
    if (end.pending != 0 || end.msr != IRQ_END_MSR || end.srr0 != IRQ_END_SRR0 || end.srr1 != IRQ_END_SRR1 ||
        end.dec < IRQ_END_DEC_MIN || end.dec > IRQ_END_DEC_MAX || run.sets != PAD_TAPE_COUNT || run.reads != run.sets) {
        result = irq_fail("state", 0, 0, run.sets, end.pending, 0);
        goto cleanup;
    }
    if (run.digest != IRQ_FNV || run.rumble_digest != IRQ_RUMBLE_FNV) {
        result = irq_fail("digest", 0, 0, run.digest != IRQ_FNV ? 0 : 1, run.digest != IRQ_FNV ? run.digest : run.rumble_digest,
                          run.digest != IRQ_FNV ? IRQ_FNV : IRQ_RUMBLE_FNV);
        goto cleanup;
    }
    printf("CONSUMER_PASS route=IRQ profile=homebrew-int-1 partition=%s fields=%u bytes=%llu fnv1a64=%016llx "
           "rumble_fnv1a64=%016llx ext_taken=%llu dec_taken=%llu vi_isr=%u si_isr=%u dec_isr=%u spurious=%u frame=%u "
           "pending=%u msr=%08x srr0=%08x srr1=%08x dec_value=%08x sets=%u guest_time_reads=%u "
           "reset_read=ok size_refusal=invalid null_refusal=invalid wrong_profile=capability\n",
           partition, PAD_FIELDS, (unsigned long long)PAD_FIELDS * PAD_FIELD_BYTES, (unsigned long long)run.digest,
           (unsigned long long)run.rumble_digest, (unsigned long long)end.taken_external,
           (unsigned long long)end.taken_decrementer, run.mailbox[20], run.mailbox[21], run.mailbox[22], run.mailbox[23],
           run.mailbox[25], end.pending, end.msr, end.srr0, end.srr1, end.dec, run.sets, run.reads);
    result = 0;
cleanup:
    gc_destroy(machine);
    return result;
}

/* The audio route observes the original 64-buffer guest. Its pinned ELF and
 * independent schedule are checked by the package harness. */
#define AUDIO_GUEST_SIZE 1240u
#define AUDIO_FRAMES 4096u
#define AUDIO_IDLE_FRAMES 8u
#define AUDIO_FRAME_TICKS UINT32_C(10116)
#define AUDIO_RATE UINT32_C(486000000)
#define AUDIO_FIRST_TICK UINT64_C(169965)
#define AUDIO_END_TICK UINT64_C(41595060)
#define AUDIO_END_RETIRED UINT32_C(13865020)
#define AUDIO_RING_CAPACITY UINT32_C(16384)
#define AUDIO_MAILBOX UINT32_C(0x80000a00)
#define AUDIO_WAIT_PC UINT32_C(0x80003120)
#define AUDIO_PULL_CAP 257u

struct audio_run {
    gc_audio_cursor cursor;
    uint64_t first_tick;
    uint32_t rate_numerator, rate_denominator;
    size_t frames;
    uint8_t pcm[AUDIO_FRAMES * 4u];
};

static const char *audio_drain(const gc_machine *machine, struct audio_run *run, size_t cap) {
    gc_audio_info summary = {.struct_size = sizeof(summary)};
    if (gc_query_audio(machine, &summary) != GC_OK || summary.generation != run->cursor.generation ||
        summary.capacity_frames != AUDIO_RING_CAPACITY || summary.oldest_serial ||
        summary.refused_blocks || summary.end_serial < run->cursor.serial ||
        summary.end_serial > AUDIO_IDLE_FRAMES + AUDIO_FRAMES)
        return "ring";

    while (run->cursor.serial < summary.end_serial) {
        int16_t samples[2u * AUDIO_PULL_CAP];
        gc_audio_read_info read = {.struct_size = sizeof(read)};
        uint64_t first = run->cursor.serial;
        int idle = first < AUDIO_IDLE_FRAMES;
        uint64_t position = idle ? first : first - AUDIO_IDLE_FRAMES;
        uint64_t expected_tick = (idle ? AUDIO_FRAME_TICKS : AUDIO_FIRST_TICK) + position * AUDIO_FRAME_TICKS;
        uint64_t range_end = idle ? AUDIO_IDLE_FRAMES : AUDIO_IDLE_FRAMES + AUDIO_FRAMES;
        if (gc_read_audio(machine, run->cursor, &read, samples, cap) != GC_OK ||
            read.lost_frames || !read.frames_read || read.frames_read > cap ||
            read.first_frame_serial != first || read.next_serial != first + read.frames_read ||
            read.next_serial > range_end || read.next_serial > summary.end_serial ||
            read.rate_numerator != AUDIO_RATE || read.ticks_per_frame != AUDIO_FRAME_TICKS ||
            read.first_frame_tick != expected_tick || read.reserved ||
            read.source_kind != (idle ? GC_AUDIO_SOURCE_DISABLED : GC_AUDIO_SOURCE_PCM))
            return "range";
        if (!idle && (position != run->frames || read.frames_read > AUDIO_FRAMES - run->frames))
            return "pcm-range";

        for (size_t i = 0; i < 2u * read.frames_read; ++i) {
            if (idle) {
                if (samples[i]) return "idle-sample";
            } else {
                uint16_t sample = (uint16_t)samples[i];
                size_t offset = 4u * run->frames + 2u * i;
                run->pcm[offset] = (uint8_t)(sample >> 8);
                run->pcm[offset + 1u] = (uint8_t)sample;
            }
        }
        if (!idle) {
            if (!run->frames) {
                run->first_tick = read.first_frame_tick;
                run->rate_numerator = read.rate_numerator;
                run->rate_denominator = read.ticks_per_frame;
            }
            run->frames += read.frames_read;
        }
        run->cursor.serial = read.next_serial;
    }
    return NULL;
}

static const char *audio_drive(gc_machine *machine, struct audio_run *run, int mixed, int stream) {
    static const uint32_t mixed_budgets[] = {17u, GC_MAX_BUDGET, 1021u, 2039u};
    static const uint8_t completed_mailbox[20] = {
        0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 64, 0, 0, 0, 62, 0, 0, 16, 0
    };
    gc_audio_info initial = {.struct_size = sizeof(initial)};
    if (gc_query_audio(machine, &initial) != GC_OK || initial.generation != 1 ||
        initial.oldest_serial || initial.end_serial || initial.refused_blocks)
        return "initial-ring";
    run->cursor.generation = initial.generation;
    uint32_t remaining = AUDIO_END_RETIRED;
    gc_progress progress;
    for (size_t call = 0; remaining; ++call) {
        uint32_t budget = mixed ? mixed_budgets[call % 4u] : GC_MAX_BUDGET;
        if (budget > remaining) budget = remaining;
        if (gc_advance(machine, budget, &progress) != GC_OK ||
            progress.stop != GC_BUDGET_EXHAUSTED || progress.retired != budget)
            return "advance";
        remaining -= progress.retired;
        if (stream) {
            const char *reason = audio_drain(machine, run, 19u);
            if (reason) return reason;
        }
    }
    gc_guest_time time = {.struct_size = sizeof(time)};
    gc_interrupt_state irq = {.struct_size = sizeof(irq)};
    uint8_t mailbox[sizeof(completed_mailbox)];
    if (progress.pc != AUDIO_WAIT_PC || gc_read_guest_time(machine, &time) != GC_OK ||
        time.ticks != AUDIO_END_TICK ||
        gc_read_memory(machine, AUDIO_MAILBOX, mailbox, sizeof(mailbox)) != GC_OK ||
        memcmp(mailbox, completed_mailbox, sizeof(mailbox)) ||
        gc_read_interrupt_state(machine, &irq) != GC_OK ||
        irq.taken_external != 65 || irq.taken_decrementer || irq.pi_intmr)
        return "completion";
    const char *reason = audio_drain(machine, run, AUDIO_PULL_CAP);
    if (reason) return reason;
    return run->frames == AUDIO_FRAMES && run->cursor.serial == AUDIO_IDLE_FRAMES + AUDIO_FRAMES
        ? NULL : "frame-count";
}

static int audio_route(const char *input, const char *output, const char *partition, const char *pull) {
    int mixed = strcmp(partition, "mixed") == 0;
    int stream = strcmp(pull, "stream") == 0;
    if ((!mixed && strcmp(partition, "bulk")) || (!stream && strcmp(pull, "end"))) {
        fputs("CONSUMER_INPUT_FAIL route=AUDIO reason=schedule\n", stderr);
        return 2;
    }
    uint8_t image[AUDIO_GUEST_SIZE + 1u];
    size_t size;
    const char *reason = read_fixture(input, image, AUDIO_GUEST_SIZE, &size);
    if (reason || size != AUDIO_GUEST_SIZE) {
        fprintf(stderr, "CONSUMER_INPUT_FAIL route=AUDIO reason=%s\n", reason ? reason : "size");
        return 2;
    }

    gc_machine *machine = NULL;
    struct audio_run run = {0};
    const gc_create_options options = {sizeof(options), 0, GC_PROFILE_HOMEBREW_AUDIO, GC_CONTENT_ELF};
    if (gc_create_homebrew_ex(&options, image, size, &machine) != GC_OK)
        reason = "create";
    else
        reason = audio_drive(machine, &run, mixed, stream);
    gc_destroy(machine);

    if (!reason) {
        FILE *file = fopen(output, "wbx");
        if (!file) {
            reason = "output-open";
        } else {
            size_t written = fwrite(run.pcm, 1, sizeof(run.pcm), file);
            int closed = fclose(file);
            if (written != sizeof(run.pcm) || closed) {
                reason = remove(output) ? "output-cleanup" : "output-write";
            }
        }
    }
    if (reason) {
        fprintf(stderr, "CONSUMER_AUDIO_FAIL reason=%s\n", reason);
        return 1;
    }
    printf("CONSUMER_AUDIO_PASS frames=%zu rate_numerator=%" PRIu32 " rate_denominator=%" PRIu32
           " first_frame_tick=%" PRIu64 " channels=left,right\n",
           run.frames, run.rate_numerator, run.rate_denominator, run.first_tick);
    return 0;
}

static const char *read_exact_game_input(const char *path, uint8_t *bytes, size_t expected_size) {
    FILE *file = fopen(path, "rb");
    if (file == NULL) return "open";
    const size_t count = fread(bytes, 1u, expected_size + 1u, file);
    const int failed = ferror(file);
    const int ended = feof(file);
    const int closed = fclose(file);
    if (failed || closed) return "read";
    if (count != expected_size || !ended) return "size";
    return NULL;
}

static const char *game_control(const char *flag, game_replay_mode *mode, uint64_t *retired) {
    if (strcmp(flag, "--wrong-video") == 0) {
        *mode = GAME_REPLAY_WRONG_VIDEO;
        *retired = UINT64_C(2702700);
        return "EXPECTED_GAME_OUTPUT_WRONG_VIDEO checkpoint=boot byte=0";
    }
    if (strcmp(flag, "--wrong-audio") == 0) {
        *mode = GAME_REPLAY_WRONG_AUDIO;
        *retired = UINT64_C(2702700);
        return "EXPECTED_GAME_OUTPUT_WRONG_AUDIO checkpoint=boot serial=0 channel=left";
    }
    if (strcmp(flag, "--wrong-rumble") == 0) {
        *mode = GAME_REPLAY_WRONG_RUMBLE;
        *retired = UINT64_C(5915052);
        return "EXPECTED_GAME_OUTPUT_WRONG_RUMBLE checkpoint=complete_rumble member=motor";
    }
    return NULL;
}

static const char *publish_game_observation(const char *path, const uint8_t *bytes, size_t size) {
    errno = 0;
    FILE *file = fopen(path, "wbx");
    if (file == NULL) return errno == EEXIST ? "exists" : "open";
    const size_t written = fwrite(bytes, 1u, size, file);
    const int failed = ferror(file);
    const int closed = fclose(file);
    if (written == size && !failed && !closed) return NULL;
    if (remove(path) != 0) return "cleanup";
    return written == size ? "close" : "write";
}

static int game_route(const char *elf_path, const char *expectations_path, const char *observed_path,
                      const char *control_flag) {
    uint8_t elf[GAME_REPLAY_ELF_SIZE + 1u];
    uint8_t expectations[GAME_REPLAY_EXPECTATIONS_SIZE + 1u];
    uint8_t observed[GAME_REPLAY_OBSERVATION_SIZE];
    size_t observed_size = 0u;
    const char *reason = read_exact_game_input(elf_path, elf, GAME_REPLAY_ELF_SIZE);
    if (reason != NULL) {
        fprintf(stderr, "CONSUMER_INPUT_FAIL route=GAME reason=elf_%s\n", reason);
        return 2;
    }
    reason = read_exact_game_input(expectations_path, expectations, GAME_REPLAY_EXPECTATIONS_SIZE);
    if (reason != NULL) {
        fprintf(stderr, "CONSUMER_INPUT_FAIL route=GAME reason=expectations_%s\n", reason);
        return 2;
    }

    game_replay_mode mode = GAME_REPLAY_FULL;
    uint64_t expected_retired = 0u;
    const char *expected_marker = NULL;
    if (control_flag != NULL) {
        expected_marker = game_control(control_flag, &mode, &expected_retired);
        if (expected_marker == NULL) {
            fputs("CONSUMER_INPUT_FAIL route=GAME reason=argument\n", stderr);
            return 2;
        }
    }
    game_replay_result replay;
    const game_replay_status status = game_replay_execute(
        elf, GAME_REPLAY_ELF_SIZE, expectations, GAME_REPLAY_EXPECTATIONS_SIZE,
        mode, observed, sizeof(observed), &observed_size, &replay);
    if (status == GAME_REPLAY_BAD_INPUT) {
        fprintf(stderr, "CONSUMER_INPUT_FAIL route=GAME reason=%s\n",
                strncmp(replay.diagnostic, "malformed ELF", 13u) == 0 ? "elf_content" : "expectations_content");
        return 2;
    }
    if (status == GAME_REPLAY_EXPECTED_MISMATCH && expected_marker != NULL &&
        replay.checks != 0u && replay.retired == expected_retired && observed_size == 0u &&
        strcmp(replay.diagnostic, expected_marker) == 0) {
        fprintf(stderr, "%s\n", expected_marker);
        return 42;
    }
    if (status != GAME_REPLAY_PASS || replay.checks == 0u || observed_size != sizeof(observed)) {
        fprintf(stderr, "CONSUMER_GAME_FAIL status=%u checks=%" PRIu32 " retired=%" PRIu64 " reason=%s\n",
                (unsigned)status, replay.checks, replay.retired, replay.diagnostic);
        return 1;
    }
    reason = publish_game_observation(observed_path, observed, observed_size);
    if (reason != NULL) {
        fprintf(stderr, "CONSUMER_OUTPUT_FAIL route=GAME reason=%s\n", reason);
        return 2;
    }
    puts("GAME_OUTPUT_PASS checkpoints=15 video_bytes=11520 pcm_frames=1824 rumble_records=15");
    return 0;
}

static int game_gx_route(const char *dol_path, const char *replay_path, const char *observed_path) {
    uint8_t dol[GAME_GX_DOL_SIZE + 1u], replay[GAME_GX_EXPECTATION_SIZE + 1u];
    uint8_t observed[GAME_GX_OBSERVATION_SIZE];
    const char *reason = read_exact_game_input(dol_path, dol, GAME_GX_DOL_SIZE);
    if (reason) {
        fprintf(stderr, "CONSUMER_INPUT_FAIL route=GAME_GX reason=dol_%s\n", reason);
        return 2;
    }
    reason = read_exact_game_input(replay_path, replay, GAME_GX_EXPECTATION_SIZE);
    if (reason) {
        fprintf(stderr, "CONSUMER_INPUT_FAIL route=GAME_GX reason=replay_%s\n", reason);
        return 2;
    }
    gx_replay_result result;
    const gx_replay_status status = game_gx_replay(
        dol, GAME_GX_DOL_SIZE, replay, GAME_GX_EXPECTATION_SIZE, observed, sizeof(observed), &result);
    if (status == GX_REPLAY_BAD_DOL || status == GX_REPLAY_BAD_EXPECTATION) {
        fprintf(stderr, "CONSUMER_INPUT_FAIL route=GAME_GX reason=%s\n", result.reason);
        return 2;
    }
    if (status == GX_REPLAY_MISMATCH) {
        fprintf(stderr, "CONSUMER_GX_MISMATCH checkpoint=%s field=%s\n", result.checkpoint, result.reason);
        return 42;
    }
    if (status == GX_REPLAY_GUEST_STOP) {
        fprintf(stderr, "CONSUMER_GX_STOP checkpoint=%s reason=%s\n", result.checkpoint, result.reason);
        return 1;
    }
    if (status != GX_REPLAY_OK) {
        fprintf(stderr, "CONSUMER_GX_FAIL checkpoint=%s reason=%s\n", result.checkpoint, result.reason);
        return 1;
    }
    reason = publish_game_observation(observed_path, observed, sizeof(observed));
    if (reason) {
        fprintf(stderr, "CONSUMER_OUTPUT_FAIL route=GAME_GX reason=%s\n", reason);
        return 2;
    }
    printf("GAME_GX_OUTPUT_PASS checkpoints=boot,return_one,complete,complete_settled video_bytes=3072 pcm_frames=1824 retired=%" PRIu64 "\n", result.retired);
    return 0;
}

int main(int argc,char **argv) {
    if (argc >= 2 && strcmp(argv[1], "--game") == 0) {
        if (argc != 5 && argc != 6) {
            fputs("CONSUMER_INPUT_FAIL route=GAME reason=argument\n", stderr);
            return 2;
        }
        return game_route(argv[2], argv[3], argv[4], argc == 6 ? argv[5] : NULL);
    }
    if (argc >= 2 && strcmp(argv[1], "--game-gx-dol") == 0) {
        if (argc != 5) {
            fputs("CONSUMER_INPUT_FAIL route=GAME_GX reason=argument\n", stderr);
            return 2;
        }
        return game_gx_route(argv[2], argv[3], argv[4]);
    }
    if (argc >= 2 && strcmp(argv[1], "--audio") == 0) {
        if (argc != 6) {
            fputs("CONSUMER_INPUT_FAIL route=AUDIO reason=argument\n", stderr);
            return 2;
        }
        return audio_route(argv[2], argv[3], argv[4], argv[5]);
    }
    if(argc>=2 && strcmp(argv[1],"--vi")==0) {
        if(argc!=3) {fputs("CONSUMER_INPUT_FAIL route=VI reason=argument\n",stderr);return 2;}
        return vi_route(argv[2]);
    }
    if(argc>=2 && strcmp(argv[1],"--pad")==0) {
        if(argc!=4) {fputs("CONSUMER_INPUT_FAIL route=PAD reason=argument\n",stderr);return 2;}
        return pad_route(argv[2],argv[3]);
    }
    if(argc>=2 && strcmp(argv[1],"--irq")==0) {
        if(argc!=4) {fputs("CONSUMER_INPUT_FAIL route=IRQ reason=argument\n",stderr);return 2;}
        return irq_route(argv[2],argv[3]);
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
