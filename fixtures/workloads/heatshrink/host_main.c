/* Host main for the heatshrink round-trip comparison. Original project text.
 * Prints the same lines to stdout; exit status is 0 only when every selected case round-trips. */
#include <stdio.h>
#include "roundtrip.h"

#ifndef RT_MASK
#define RT_MASK 31u
#endif

static void emit(const char *s) { fputs(s, stdout); }

int main(void) {
    unsigned failed = rt_run(emit, RT_MASK);
    fflush(stdout);
    return failed == 0 ? 0 : 1;
}
