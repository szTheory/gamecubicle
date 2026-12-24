/* Project main and platform stubs for the pinned scalar skeeto mandel.c.
 *
 * Original project text. The upstream main is compiled with -Dmain=mandel_upstream_main; this main
 * fills the upstream struct spec with a small fixed image and calls the scalar mandel_basic only.
 * The __ppc__ branch of the upstream main references mandel_altivec, and the other SIMD variants are
 * referenced by their own branches, so all four are stubbed here and no SIMD source is compiled.
 * The scalar render runs at 8x8x16 and the resulting 192-byte image is copied into the guest
 * result-block log, which the runner reports as log_hex. getopt, sscanf, exit, fprintf, fwrite,
 * stdout and the integer/string routines come from the kit platform layer; malloc, free and the
 * string routines come from the frozen devkit libc. */
#include <stddef.h>
#include "gc_result.h"
#include "mandel.h"

void mandel_basic(unsigned char *image, const struct spec *s);

void mandel_altivec(unsigned char *image, const struct spec *s) {
    (void)image;
    (void)s;
}

void mandel_avx(unsigned char *image, const struct spec *s) {
    (void)image;
    (void)s;
}

void mandel_sse2(unsigned char *image, const struct spec *s) {
    (void)image;
    (void)s;
}

void mandel_neon(unsigned char *image, const struct spec *s) {
    (void)image;
    (void)s;
}

#define MANDEL_WIDTH 8
#define MANDEL_HEIGHT 8
#define MANDEL_DEPTH 16
#define MANDEL_ITERATIONS 16

int main(void) {
    static unsigned char image[MANDEL_WIDTH * MANDEL_HEIGHT * 3];
    struct spec spec;
    spec.width = MANDEL_WIDTH;
    spec.height = MANDEL_HEIGHT;
    spec.depth = MANDEL_DEPTH;
    spec.xlim[0] = -2.5f;
    spec.xlim[1] = 1.5f;
    spec.ylim[0] = -1.5f;
    spec.ylim[1] = 1.5f;
    spec.iterations = MANDEL_ITERATIONS;
    mandel_basic(image, &spec);
    {
        volatile unsigned char *log = (volatile unsigned char *)(GC_RESULT_ADDRESS + GC_RESULT_LOG_OFFSET);
        volatile unsigned int *length = (volatile unsigned int *)(GC_RESULT_ADDRESS + GC_RESULT_LOG_LENGTH_OFFSET);
        unsigned int index;
        for (index = 0; index < (unsigned int)sizeof image; index++) {
            log[index] = image[index];
        }
        *length = (unsigned int)sizeof image;
    }
    return 0;
}
