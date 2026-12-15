/* Developer kit shim. Original project text. malloc is a bump allocator and free does nothing. */
#ifndef GC_STDLIB_H
#define GC_STDLIB_H
#include <stddef.h>
void *malloc(size_t n);
void free(void *p);
/* Append a NUL-terminated string to the result block log; bytes beyond the log area are dropped. */
void gc_log(const char *s);
#endif
