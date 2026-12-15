/* Project shim for the third-party B-Con sources. Original project text.
 *
 * printf is routed to gc_log: it logs the format string only (no conversions) and drops the other arguments, because
 * the kit has no variadic or floating point support. The upstream *_main entry points that call printf are renamed
 * and never run; the project harness calls each upstream test function directly and reports through the result block. */
#ifndef GC_WORKLOAD_STDIO_H
#define GC_WORKLOAD_STDIO_H
#include <stdlib.h>
#define GC_PRINTF_FIRST(fmt, ...) gc_log(fmt)
#define printf(...) GC_PRINTF_FIRST(__VA_ARGS__, 0)
#endif
