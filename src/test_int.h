#ifndef GC_PRIVATE_TEST_INT_H
#define GC_PRIVATE_TEST_INT_H
/* Private interrupt test seams. They are compiled only into the allocation-test variant of the library
 * (libgamecubicle_alloc_test); the normal library and the public header never carry them. Like test_si.h
 * this header has no guard macro requirement, so a test that only links the variant can include it. All
 * three refuse (return 0) a machine without the interrupt capability, which is exactly homebrew-int-1. */
#include <stdint.h>
#include "gamecubicle/gamecubicle.h"

/* FNV-1a-64 over every interrupt-state field, field by field in a fixed order (MSR, SRR0, SRR1, test line,
 * the two taken counters, then the decrementer value, anchor, request and armed slots, then the stored PI mask, then the VI 0x6C register), taken over a settled
 * copy of the state at the current time base, so two runs that differ only in when the decrementer was settled
 * hash equal. 0 for a NULL machine or a machine without the interrupt capability, so a refusal test on another
 * profile is never vacuous. */
uint64_t gc_test_int_state_hash(const gc_machine *machine);
/* Fill out[16], from a settled copy of the state (the machine is not modified). Slot map:
 *   0 MSR, 1 SRR0, 2 SRR1, 3 test line, 4 5 external-taken low and high, 6 7 decrementer-taken low and high,
 *   8 decrementer value at the anchor, 9 10 anchor (time base) low and high, 11 latched request (0 or 1),
 *   12 reserved armed field (zero), 13 the stored PI mask (bits 0 to 13, reset 0), 14 the stored VI 0x6C register
 *   (bit 0 only, reset 0), 15 reserved and zero.
 * Reset values of slots 8 to 12 are 0xFFFFFFFF, 0, 0, 0, 0. Slot 8 is the stored value at the anchor, not the
 * register as a guest reads it now. Returns 1 after filling, and 0 with nothing written for a NULL machine or
 * out, or a machine without the interrupt capability. */
int gc_test_int_snapshot(const gc_machine *machine, uint32_t out[16]);
/* Set the level of the test line to 0 or 1; it is the only source of the external exception and is cleared
 * by a reset. Returns 1, or 0 with nothing changed for a NULL machine, a machine without the interrupt
 * capability or a value above 1. */
int gc_test_int_set_line(gc_machine *machine, unsigned level);
#endif
