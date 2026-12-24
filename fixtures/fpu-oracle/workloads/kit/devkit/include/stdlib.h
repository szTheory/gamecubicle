/* Workload platform layer shim. Original project text.
 * malloc, free and gc_log come from the frozen devkit/libc.c; atoi and exit from the workload
 * platform layer. No 64-bit division and no floating point. */
#ifndef GC_WORKLOAD_STDLIB_H
#define GC_WORKLOAD_STDLIB_H

#include <stddef.h>

#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1

void *malloc(size_t n);
void free(void *p);
int atoi(const char *s);
void exit(int status);
void gc_log(const char *s);

#endif
