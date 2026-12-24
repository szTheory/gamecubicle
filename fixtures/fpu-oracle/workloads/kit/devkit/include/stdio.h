/* Workload platform layer shim. Original project text.
 * printf writes into the guest result-block log. Integer, character and string conversions are
 * printed. A floating conversion (%f, %F, %e, %E, %g, %G, %a, %A) prints the fixed token <float>
 * and reads no vararg: the shim never calls va_arg(double), so no GPR slot is consumed and no
 * float is formatted. */
#ifndef GC_WORKLOAD_STDIO_H
#define GC_WORKLOAD_STDIO_H

#include <stddef.h>

/* The scalar skeeto platform layer links fprintf/fwrite/stdout/sscanf, but the spike never
 * executes them. They are integer-only stubs: no stream is opened, no float is formatted. */
typedef struct gc_file FILE;
extern FILE *stdout;

int printf(const char *format, ...);
int fprintf(FILE *stream, const char *format, ...);
size_t fwrite(const void *ptr, size_t size, size_t nmemb, FILE *stream);
int sscanf(const char *text, const char *format, ...);

#endif
