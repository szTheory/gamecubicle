#ifndef GC_PRIVATE_TEST_INT_H
#define GC_PRIVATE_TEST_INT_H
/* Private interrupt test seams. They are compiled only into the allocation-test variant of the library
 * (libgamecubicle_alloc_test); the normal library and the public header never carry them. Like test_si.h
 * this header has no guard macro requirement, so a test that only links the variant can include it. All
 * three refuse (return 0) a machine without the interrupt capability, which is exactly homebrew-int-1. */
#include <stdint.h>
#include "gamecubicle/gamecubicle.h"

/* FNV-1a-64 over every interrupt-state field, field by field in a fixed order (MSR, SRR0, SRR1, test line,
 * the two taken counters, then the reserved decrementer slots). 0 for a NULL machine or a machine without
 * the interrupt capability, so a refusal test on another profile is never vacuous. */
uint64_t gc_test_int_state_hash(const gc_machine *machine);
/* Fill out[16]: MSR, SRR0, SRR1, test line, external-taken low and high words, decrementer-taken low and high
 * words, then the reserved decrementer slots (value, anchor low and high, pending, armed), zero until the
 * decrementer lands, then three zero words. Returns 1 after filling, and 0 with nothing written for a NULL
 * machine or out, or a machine without the interrupt capability. */
int gc_test_int_snapshot(const gc_machine *machine, uint32_t out[16]);
/* Set the level of the test line to 0 or 1; it is the only source of the external exception and is cleared
 * by a reset. Returns 1, or 0 with nothing changed for a NULL machine, a machine without the interrupt
 * capability or a value above 1. */
int gc_test_int_set_line(gc_machine *machine, unsigned level);
#endif
