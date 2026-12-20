/* Project platform layer for the third-party 2048.c. Original project text. Nothing here is upstream text.
 *
 * printf is routed to gc_log: it logs the format string only (no conversions) and drops the other arguments, because
 * the kit has no variadic or floating point support. puts logs its string. Terminal, time, random, sleep and signal
 * calls are inert stubs: the upstream test mode touches none of them, they exist so the unmodified game logic links. */
#ifndef GC_WORKLOAD_STDIO_H
#define GC_WORKLOAD_STDIO_H
#include <stdlib.h>
#define EOF (-1)
#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1
#define GC_PRINTF_FIRST(fmt, ...) gc_log(fmt)
#define printf(...) GC_PRINTF_FIRST(__VA_ARGS__, 0)
static inline int puts(const char *s) { gc_log(s); return 0; }
static inline int getchar(void) { return -1; }
static inline void exit(int status) { (void)status; for (;;) { } }
static inline void srand(unsigned int seed) { (void)seed; }
static inline int rand(void) { return 0; }
#endif
