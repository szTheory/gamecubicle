/* Guest main for the heatshrink round-trip comparison. Original project text.
 * Emits through the kit log; returns 0 only when every selected case round-trips. RT_MASK selects cases (default all). */
#include <stdint.h>
#include <stdlib.h>
#include "gc_result.h"
#include "roundtrip.h"

#ifndef RT_MASK
#define RT_MASK 31u
#endif

static void emit(const char *s) { gc_log(s); }

int main(void) {
    volatile uint32_t *check = (volatile uint32_t *)(GC_RESULT_ADDRESS + GC_RESULT_CHECK_OFFSET);
    unsigned failed = rt_run(emit, RT_MASK);
    check[0] = failed;
    return failed == 0 ? 0 : 1;
}
