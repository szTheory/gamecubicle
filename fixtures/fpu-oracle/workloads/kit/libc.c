/* Workload platform layer libc. Original project text; integer only except the project sqrtf.
 *
 * Provides the new symbols the frozen devkit/libc.c does not: the constructor runner, a printf
 * that logs into the guest result block, atoi, exit and a Newton sqrtf. The sqrtf runs its Newton
 * iteration in double precision and casts once to float; it is within one unit in the last place
 * (<= 1 ulp) of the correctly rounded square root over the finite positive
 * binary32 range (measured over sampled inputs across every exponent, including subnormals);
 * exact squares are exact, a non-positive or NaN input returns zero and +inf returns +inf. memcpy/memset/malloc and the
 * string functions stay in the frozen devkit/libc.c, which is compiled as an additional source.
 *
 * printf never reads a floating vararg. On the hard-float ABI a variadic float is passed in an FPR,
 * not in the GPR list the shim walks, so a %f/%g/%e conversion prints <float> and consumes nothing.
 * No float is formatted and no float value is claimed. */
#include <stdarg.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include "gc_result.h"

typedef void (*gc_ctor)(void);

extern gc_ctor __init_array_start[];
extern gc_ctor __init_array_end[];

void gc_run_ctors(void) {
    gc_ctor *entry;
    for (entry = __init_array_start; entry < __init_array_end; entry++) {
        (*entry)();
    }
}

static void out_char(char c) {
    volatile unsigned int *length = (volatile unsigned int *)(GC_RESULT_ADDRESS + GC_RESULT_LOG_LENGTH_OFFSET);
    volatile unsigned char *log = (volatile unsigned char *)(GC_RESULT_ADDRESS + GC_RESULT_LOG_OFFSET);
    unsigned int used = *length;
    if (used < GC_RESULT_LOG_BYTES) {
        log[used] = (unsigned char)c;
        *length = used + 1u;
    }
}

static void out_text(const char *text) {
    while (*text) {
        out_char(*text++);
    }
}

static void out_unsigned(unsigned int value, unsigned int base, int upper) {
    const char *digits = upper ? "0123456789ABCDEF" : "0123456789abcdef";
    char buffer[32];
    int count = 0;
    if (value == 0u) {
        out_char('0');
        return;
    }
    while (value != 0u && count < (int)sizeof(buffer)) {
        buffer[count++] = digits[value % base];
        value /= base;
    }
    while (count > 0) {
        out_char(buffer[--count]);
    }
}

static void out_signed(int value) {
    unsigned int magnitude;
    if (value < 0) {
        out_char('-');
        magnitude = (unsigned int)(-(value + 1)) + 1u;
    } else {
        magnitude = (unsigned int)value;
    }
    out_unsigned(magnitude, 10u, 0);
}

int printf(const char *format, ...) {
    va_list args;
    const char *p;
    va_start(args, format);
    for (p = format; *p; p++) {
        int longs = 0;
        if (*p != '%') {
            out_char(*p);
            continue;
        }
        p++;
        if (*p == '\0') {
            break;
        }
        if (*p == '%') {
            out_char('%');
            continue;
        }
        while (*p == '-' || *p == '+' || *p == ' ' || *p == '#' || *p == '0') {
            p++;
        }
        if (*p == '*') {
            (void)va_arg(args, int);
            p++;
        } else {
            while (*p >= '0' && *p <= '9') {
                p++;
            }
        }
        if (*p == '.') {
            p++;
            if (*p == '*') {
                (void)va_arg(args, int);
                p++;
            } else {
                while (*p >= '0' && *p <= '9') {
                    p++;
                }
            }
        }
        while (*p == 'l' || *p == 'h' || *p == 'z' || *p == 'j' || *p == 't' || *p == 'L') {
            if (*p == 'l') {
                longs++;
            }
            p++;
        }
        switch (*p) {
        case 'd':
        case 'i':
            out_signed(longs ? (int)va_arg(args, long) : va_arg(args, int));
            break;
        case 'u':
            out_unsigned((unsigned int)(longs ? va_arg(args, unsigned long)
                                              : va_arg(args, unsigned int)), 10u, 0);
            break;
        case 'x':
            out_unsigned((unsigned int)(longs ? va_arg(args, unsigned long)
                                              : va_arg(args, unsigned int)), 16u, 0);
            break;
        case 'X':
            out_unsigned((unsigned int)(longs ? va_arg(args, unsigned long)
                                              : va_arg(args, unsigned int)), 16u, 1);
            break;
        case 'c':
            out_char((char)va_arg(args, int));
            break;
        case 's':
            out_text(va_arg(args, const char *));
            break;
        case 'p':
            out_text("0x");
            out_unsigned((unsigned int)(size_t)va_arg(args, void *), 16u, 0);
            break;
        case 'f':
        case 'F':
        case 'e':
        case 'E':
        case 'g':
        case 'G':
        case 'a':
        case 'A':
            /* A floating vararg lives in an FPR; do not touch the GPR list. */
            out_text("<float>");
            break;
        default:
            out_char('%');
            out_char(*p);
            break;
        }
    }
    va_end(args);
    return 0;
}

int atoi(const char *text) {
    int sign = 1;
    int value = 0;
    while (*text == ' ' || *text == '\t' || *text == '\n' || *text == '\r') {
        text++;
    }
    if (*text == '-') {
        sign = -1;
        text++;
    } else if (*text == '+') {
        text++;
    }
    while (*text >= '0' && *text <= '9') {
        value = value * 10 + (*text - '0');
        text++;
    }
    return sign * value;
}

void exit(int status) {
    volatile unsigned int *block = (volatile unsigned int *)GC_RESULT_ADDRESS;
    block[GC_RESULT_STATUS_OFFSET / 4u] = (unsigned int)status;
    block[0] = GC_RESULT_MAGIC;
    for (;;) {
    }
}

/* Newton iteration over fdiv and fmul with exact power-of-four scaling. There is no fsqrt/fsqrts on
 * the 750CL/Gekko and no host libm. The iteration runs in double precision so a correctly rounded
 * square root survives the one cast to float: the input is scaled by exact powers of four into
 * [1,4), eight Newton steps run on that mantissa, and the result is scaled back by exact powers of
 * two before the single cast. Scaling by a power of two does not change the relative error, so the
 * binary32 result is within one unit in the last place (<= 1 ulp) of the exact square root over the
 * whole finite positive binary32 range, including subnormals; an exactly representable square is
 * exact. A non-positive input or a NaN returns zero rather than claiming a NaN, and +inf returns
 * +inf because the finite scaling loop below would never terminate on it. */
float sqrtf(float value) {
    double scaled;
    double guess;
    int step;
    int scale;
    if (!(value > 0.0f)) {
        return 0.0f;  /* negative, -0 and NaN */
    }
    if (value > 0x1.fffffep+127f) {
        return value;  /* +inf: the scaling loop below never terminates on it */
    }
    scaled = (double)value;
    scale = 0;
    while (scaled >= 4.0) {
        scaled *= 0.25;
        scale++;
    }
    while (scaled < 1.0) {
        scaled *= 4.0;
        scale--;
    }
    guess = 0.5 * (1.0 + scaled);
    for (step = 0; step < 8; step++) {
        guess = 0.5 * (guess + scaled / guess);
    }
    while (scale > 0) {
        guess *= 2.0;
        scale--;
    }
    while (scale < 0) {
        guess *= 0.5;
        scale++;
    }
    return (float)guess;
}

/* Scalar skeeto platform stubs. The upstream main is compiled with its name renamed so its
 * platform references must link, but the spike never executes it: no stream is opened and no
 * floating vararg is read. */
struct gc_file {
    int unused;
};

static struct gc_file gc_stdout_file;
FILE *stdout = &gc_stdout_file;

int fprintf(FILE *stream, const char *format, ...) {
    (void)stream;
    (void)format;
    return 0;
}

size_t fwrite(const void *ptr, size_t size, size_t nmemb, FILE *stream) {
    (void)ptr;
    (void)size;
    (void)stream;
    return nmemb;
}

int sscanf(const char *text, const char *format, ...) {
    (void)text;
    (void)format;
    return 0;
}

char *optarg = 0;
int optind = 1;
int opterr = 1;
int optopt = 0;

int getopt(int argc, char *const argv[], const char *optstring) {
    (void)argc;
    (void)argv;
    (void)optstring;
    return -1;
}
