#ifndef GC_PRIVATE_TEST_ALLOC_H
#define GC_PRIVATE_TEST_ALLOC_H
#ifndef GC_TEST_ALLOCATIONS
#error "Allocation controls are private to the separately compiled test variant"
#endif
#include <stddef.h>
#include <stdint.h>
#include "gamecubicle/gamecubicle.h"
/* 0 disables failure; 1..16 selects an ownership allocation attempt. */
int gc_test_alloc_fail_at(unsigned index);
size_t gc_test_alloc_attempts(void);
size_t gc_test_alloc_outstanding(void);
/* The two functions below exist only in this private variant; the normal library and the public
 * header never carry them. They reach states that no public call can reach in useful time. */
/* Set the model clock of a timed machine to ticks and re-base the video beam at that tick (the next
 * half-line boundary is one half-line later, the current line starts now). Returns 0, changing
 * nothing, for NULL, for a machine without model time and for a tick too large to re-base. */
int gc_test_time_set_ticks(gc_machine *machine, uint64_t ticks);
/* 1 when the beam invariants hold: the next boundary is strictly after the clock, the half-line
 * counts are inside their field and frame, the latched width and field length are inside their
 * clamps, and the position registers are inside their 11-bit ranges. 0 for NULL or an untimed machine. */
int gc_test_vi_consistent(const gc_machine *machine);
#endif
