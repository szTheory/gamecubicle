/* Developer kit libc subset. Original project text; integer only, no 64-bit division, no floating point. */
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include "gc_result.h"

void *memcpy(void *dst, const void *src, size_t n) {
    unsigned char *d = dst;
    const unsigned char *s = src;
    while (n--) *d++ = *s++;
    return dst;
}
void *memmove(void *dst, const void *src, size_t n) {
    unsigned char *d = dst;
    const unsigned char *s = src;
    if (d == s || n == 0) return dst;
    if (d < s) {
        while (n--) *d++ = *s++;
    } else {
        d += n; s += n;
        while (n--) *--d = *--s;
    }
    return dst;
}
void *memset(void *dst, int c, size_t n) {
    unsigned char *d = dst;
    while (n--) *d++ = (unsigned char)c;
    return dst;
}
int memcmp(const void *a, const void *b, size_t n) {
    const unsigned char *x = a, *y = b;
    for (; n; n--, x++, y++)
        if (*x != *y) return (int)*x - (int)*y;
    return 0;
}
size_t strlen(const char *s) {
    size_t n = 0;
    while (s[n]) n++;
    return n;
}
char *strcpy(char *dst, const char *src) {
    char *d = dst;
    while ((*d++ = *src++)) {}
    return dst;
}
int strcmp(const char *a, const char *b) {
    while (*a && *a == *b) { a++; b++; }
    return (int)(unsigned char)*a - (int)(unsigned char)*b;
}

extern char gc_heap_start[], gc_heap_end[];
static char *gc_heap_next;
void *malloc(size_t n) {
    if (n > (size_t)-1 - 15u) return NULL;
    if (!gc_heap_next) gc_heap_next = gc_heap_start;
    n = (n + 15u) & ~(size_t)15u;
    if (n > (size_t)(gc_heap_end - gc_heap_next)) return NULL;
    void *p = gc_heap_next;
    gc_heap_next += n;
    return p;
}
void free(void *p) { (void)p; }

void gc_log(const char *s) {
    volatile uint32_t *len = (volatile uint32_t *)(GC_RESULT_ADDRESS + GC_RESULT_LOG_LENGTH_OFFSET);
    volatile unsigned char *log = (volatile unsigned char *)(GC_RESULT_ADDRESS + GC_RESULT_LOG_OFFSET);
    uint32_t n = *len;
    while (*s && n < GC_RESULT_LOG_BYTES) log[n++] = (unsigned char)*s++;
    *len = n;
}
