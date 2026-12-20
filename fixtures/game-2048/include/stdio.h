/* Project platform layer for the third-party 2048.c playable guest. Original project text.
 *
 * This shim wins over fixtures/workloads/2048/include/stdio.h on the guest include path.  It keeps
 * printf routed to gc_log(fmt) and the inert terminal calls, but declares the real project srand and
 * rand that guest.c defines with the contract LCG.  The workload header's inert static-inline
 * srand/rand must not be reachable from the guest's translation units.  No stdlib.h shim is added:
 * the kit's stdlib.h supplies malloc/free/gc_log and this header includes it.
 */
#ifndef GC_GAME_2048_STDIO_H
#define GC_GAME_2048_STDIO_H
#include <stdlib.h>
#define EOF (-1)
#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1
#define GC_PRINTF_FIRST(fmt, ...) gc_log(fmt)
#define printf(...) GC_PRINTF_FIRST(__VA_ARGS__, 0)
static inline int puts(const char *s) { gc_log(s); return 0; }
static inline int getchar(void) { return -1; }
static inline void exit(int status) { (void)status; for (;;) { } }
void srand(unsigned int seed);
int rand(void);
#endif
