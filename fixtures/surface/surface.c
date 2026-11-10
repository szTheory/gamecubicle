#include <stdint.h>

/* These exact bytes are fixture inputs; the C loop reads them at guest runtime. */
volatile uint32_t compiled_palette[4]
    __attribute__((section(".input"), aligned(4))) = {
        UINT32_C(0x10801080), UINT32_C(0x50805080),
        UINT32_C(0xa080a080), UINT32_C(0xeb80eb80)
    };

/* Loader-cleared output and semantic completion marker. */
volatile uint32_t compiled_surface[48u * 32u]
    __attribute__((section(".surface"), aligned(4)));
volatile uint32_t compiled_done
    __attribute__((section(".mailbox"), aligned(4)));

void compiled_main(void) {
    volatile uint32_t *out = compiled_surface;
    for (uint32_t band = 0; band < 4; ++band) {
        const uint32_t color = compiled_palette[band];
        for (uint32_t row = 0; row < 12; ++row) {
            for (uint32_t pair = 0; pair < 32; ++pair) {
                *out++ = color;
            }
        }
    }
    compiled_done = 1;
}
