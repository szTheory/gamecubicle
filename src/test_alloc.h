#ifndef GC_PRIVATE_TEST_ALLOC_H
#define GC_PRIVATE_TEST_ALLOC_H
#ifndef GC_TEST_ALLOCATIONS
#error "Allocation controls are private to the separately compiled test variant"
#endif
#include <stddef.h>
/* 0 disables failure; 1..16 selects an ownership allocation attempt. */
int gc_test_alloc_fail_at(unsigned index);
size_t gc_test_alloc_attempts(void);
size_t gc_test_alloc_outstanding(void);
#endif
