/* Project-owned Handmade Math subset harness. Original project text.
 *
 * Includes the upstream Handmade Test implementation, the seven vector and arithmetic category
 * headers and the upstream HandmadeMath.h, in the upstream include order. No trig category is
 * compiled. HandmadeMath.c is compiled as its own translation unit with WITHOUT_COVERAGE.
 *
 * Under HMM_REGISTRATION_ONLY the main only sums the registered tests, writes one
 * category=<name> tests=<n> line per category plus total=<n> and coverage=<n> into the guest
 * result-block log and returns 0. The four check words cannot hold the per-category counts.
 * Without the define the main runs the upstream test runner, which is the workload Phase 51
 * executes. The registered category count is measured from the headers, never assumed: VectorOps.h
 * also registers one MatrixOps test, so the array is not one entry per category header. */
#include <float.h>
#include <math.h>

#define HANDMADE_TEST_IMPLEMENTATION
#include "HandmadeTest.h"

/* COVERAGE stays defined: HandmadeMath.h's top-level COVERAGE lines register the covercases the
 * upstream runner checks, and the registration probe records their measured count. */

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
/* The registration path is executed on profile 7, so it must contain no floating-point
 * instruction. It writes the log with a non-variadic integer logger instead of printf: a variadic
 * function's hard-float prologue saves the FPR argument registers with stfd, which profile 7
 * refuses even when no floating vararg is passed. */
#include "gc_result.h"

static void reg_out_char(char c) {
    volatile unsigned int *length = (volatile unsigned int *)(GC_RESULT_ADDRESS + GC_RESULT_LOG_LENGTH_OFFSET);
    volatile unsigned char *log = (volatile unsigned char *)(GC_RESULT_ADDRESS + GC_RESULT_LOG_OFFSET);
    unsigned int used = *length;
    if (used < GC_RESULT_LOG_BYTES) {
        log[used] = (unsigned char)c;
        *length = used + 1u;
    }
}

static void reg_out_text(const char *text) {
    while (*text) {
        reg_out_char(*text++);
    }
}

static void reg_out_uint(unsigned int value) {
    char buffer[16];
    int count = 0;
    if (value == 0u) {
        reg_out_char('0');
        return;
    }
    while (value != 0u && count < (int)sizeof(buffer)) {
        buffer[count++] = (char)('0' + value % 10u);
        value /= 10u;
    }
    while (count > 0) {
        reg_out_char(buffer[--count]);
    }
}

static void reg_out_int(int value) {
    unsigned int magnitude;
    if (value < 0) {
        reg_out_char('-');
        magnitude = (unsigned int)(-(value + 1)) + 1u;
    } else {
        magnitude = (unsigned int)value;
    }
    reg_out_uint(magnitude);
}

int main(void) {
    int total = 0;
    int index;
    for (index = 0; index < _hmt_num_categories; index++) {
        reg_out_text("category=");
        reg_out_text(_hmt_categories[index].name);
        reg_out_text(" tests=");
        reg_out_int(_hmt_categories[index].num_tests);
        reg_out_char('\n');
        total += _hmt_categories[index].num_tests;
    }
    reg_out_text("total=");
    reg_out_int(total);
    reg_out_char('\n');
    reg_out_text("coverage=");
    reg_out_int(_hmt_num_covercases);
    reg_out_char('\n');
    return 0;
}
#else
int main(void) {
    return hmt_run_all_tests() || hmt_check_all_coverage();
}
#endif
