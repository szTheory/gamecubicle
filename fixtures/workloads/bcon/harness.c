/* Project harness for the third-party B-Con known-answer tests. Original project text.
 *
 * TEST_FN names the upstream test function (the upstream file's own main is renamed away with -Dmain=<name>_main).
 * EXPECTED is the value the upstream function returns on a pass (1). The harness reports through the kit result
 * block: status 0 on a pass, nonzero otherwise, and the returned value in check word 0. */
#include <stdint.h>
#include "gc_result.h"

int TEST_FN(void);

int main(void) {
    volatile uint32_t *check = (volatile uint32_t *)(GC_RESULT_ADDRESS + GC_RESULT_CHECK_OFFSET);
    int got = TEST_FN();
    check[0] = (uint32_t)got;
    return got == EXPECTED ? 0 : 1;
}
