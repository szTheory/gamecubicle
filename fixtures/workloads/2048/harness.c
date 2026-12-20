/* Project harness for the third-party 2048.c test mode. Original project text.
 *
 * The upstream main is renamed with -Dmain=game2048_main on 2048.c only (TEST_FN names it). The harness calls it with
 * the argument vector {"2048", "test"}, which makes the upstream run its own testSucceed() and return EXIT_SUCCESS
 * or EXIT_FAILURE. EXPECTED is the success status (0). The status in the result block is 0 only on that status. The
 * runner separately looks for the upstream summary line in the log. */
#include <stdint.h>
#include "gc_result.h"

int TEST_FN(int argc, char **argv);

int main(void) {
    volatile uint32_t *check = (volatile uint32_t *)(GC_RESULT_ADDRESS + GC_RESULT_CHECK_OFFSET);
    char name[] = "2048";
    char mode[] = "test";
    char *argv[3] = {name, mode, 0};
    int got = TEST_FN(2, argv);
    check[0] = (uint32_t)got;
    return got == EXPECTED ? 0 : 1;
}
