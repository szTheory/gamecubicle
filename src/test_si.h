#ifndef GC_PRIVATE_TEST_SI_H
#define GC_PRIVATE_TEST_SI_H
/* Private SI test seams. They are compiled only into the allocation-test variant of the library
 * (libgamecubicle_alloc_test); the normal library and the public header never carry them. Unlike
 * test_alloc.h this header has no guard macro requirement, so a test that only links the variant can
 * include it. */
#include <stdint.h>
#include "gamecubicle/gamecubicle.h"

/* Store a host pad for a port: device 0 (no pad) or 1 (standard pad), the 16-bit wire button word and
 * the six wire axis bytes in the order stick x, stick y, c-stick x, c-stick y, left trigger, right
 * trigger. Returns 1 after storing, and 0 with nothing changed for a NULL machine or axes, a machine
 * without the input capability, a port of 4 or more, a device above 1 or a button word with any bit
 * outside 0x1F7F. */
int gc_test_si_set_pad(gc_machine *machine, unsigned port, unsigned device, uint32_t buttons, const uint8_t axes[6]);
/* FNV-1a-64 over every guest and host SI field, field by field in a fixed order. 0 for a NULL machine
 * or a machine without the input capability, so a refusal test on another profile is never vacuous. */
uint64_t gc_test_si_state_hash(const gc_machine *machine);
/* Process one poll instant of a port at the current model tick: delivery, refusal marker, no-response marker or
 * skip during the INBUF lock. Returns 1 when the instant was processed and 0, with nothing changed, for a NULL machine,
 * a machine without the input capability or a port of 4 or more. */
int gc_test_si_poll(gc_machine *machine, unsigned port);
/* The five diagnostic counters since machine creation (a reset clears them with the guest state), in this
 * order: no-response outcomes, refusals, polls skipped during the lock, polls delivered, TSTART transfers
 * (both paths for the first two). They are not guest visible and not part of the state hash. Returns 1
 * after filling out, and 0 with nothing written for a NULL machine or out, or a machine without the input
 * capability. */
int gc_test_si_events(const gc_machine *machine, uint32_t out[5]);
/* Observe port 0's high/low reply and SISR without consuming or locking it. */
int gc_test_si_port0_reply(const gc_machine *machine, uint32_t out[3]);
#endif
