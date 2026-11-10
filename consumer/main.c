#include <gamecubicle/gamecubicle.h>
#include <stdio.h>
#include <string.h>

/* Original application content; no producer test or generated headers. */
static const uint32_t words[] = {0x3CA00001,0x60A50800,0x38600005,0x38800000,
    0x7C841A14,0x3863FFFF,0x2C030000,0x4082FFF4,0x90850000,0x80C50000,
    0x90C50004,0x48000008,0x38E00063};
#define REQUIRE(condition) do { if (!(condition)) { \
    fprintf(stderr, "CONSUMER_FAIL line=%d\n", __LINE__); goto cleanup; } } while (0)

int main(void) {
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
