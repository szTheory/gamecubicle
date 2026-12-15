/* Developer kit example. Original project text. Sums 1 to 100 and measures a literal. */
#include <stdint.h>
#include <string.h>
#include "gc_result.h"

#define CHECK(i) (*(volatile uint32_t *)(GC_RESULT_ADDRESS + GC_RESULT_CHECK_OFFSET + 4u * (i)))

int main(void) {
    uint32_t sum = 0;
    for (uint32_t i = 1; i <= 100; i++) sum += i;
    CHECK(0) = sum;
    CHECK(1) = (uint32_t)strlen("abcdef");
    return 0;
}
