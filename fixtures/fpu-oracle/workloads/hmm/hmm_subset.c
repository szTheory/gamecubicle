/* Project-owned Handmade Math subset harness. Original project text.
 *
 * Includes the upstream Handmade Test implementation, the seven vector and arithmetic category
 * headers and the upstream HandmadeMath.h, in the upstream include order. No trig category is
 * compiled. HandmadeMath.c is compiled as its own translation unit with WITHOUT_COVERAGE.
 *
 * Under HMM_REGISTRATION_ONLY the main only sums the registered tests, writes one
 * category=<name> tests=<n> line per category plus total=<n> into the guest result-block log and
 * returns 0. The four check words cannot hold the per-category counts. Without the define the main
 * runs the upstream test runner, which is the workload Phase 51 executes. */
#include <float.h>
#include <math.h>

#define HANDMADE_TEST_IMPLEMENTATION
#include "HandmadeTest.h"
#undef COVERAGE

#define HANDMADE_MATH_PROVIDE_MATH_FUNCTIONS
#define HMM_SINF sinf
#define HMM_COSF cosf
#define HMM_TANF tanf
#define HMM_ACOSF acosf
#define HMM_SQRTF sqrtf
#include "HandmadeMath.h"

#include "categories/Initialization.h"
#include "categories/VectorOps.h"
#include "categories/Addition.h"
#include "categories/Subtraction.h"
#include "categories/Multiplication.h"
#include "categories/Division.h"
#include "categories/Equality.h"

#ifdef HMM_REGISTRATION_ONLY
int main(void) {
    int total = 0;
    int index;
    for (index = 0; index < _hmt_num_categories; index++) {
        printf("category=%s tests=%d\n", _hmt_categories[index].name, _hmt_categories[index].num_tests);
        total += _hmt_categories[index].num_tests;
    }
    printf("total=%d\n", total);
    return 0;
}
#else
int main(void) {
    return hmt_run_all_tests() || hmt_check_all_coverage();
}
#endif
