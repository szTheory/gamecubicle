#ifndef GAMECUBICLE_GAMECUBICLE_H
#define GAMECUBICLE_GAMECUBICLE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define GC_PROFILE "synthetic-integer-1"
#define GC_RAM_BASE UINT32_C(0x10000)
#define GC_RAM_SIZE UINT32_C(4096)
#define GC_COMPLETION_PC UINT32_C(0x10034)
#define GC_MAX_BUDGET UINT32_C(4096)

typedef struct gc_machine gc_machine;
typedef enum gc_status { GC_OK, GC_INVALID_ARGUMENT, GC_OUT_OF_MEMORY } gc_status;
typedef enum gc_stop {
    GC_BUDGET_EXHAUSTED, GC_COMPLETE, GC_UNSUPPORTED, GC_FETCH_FAULT, GC_MEMORY_FAULT
} gc_stop;
typedef struct gc_registers {
    uint32_t gpr[32];
    uint32_t cr;
    uint32_t pc;
} gc_registers;
typedef struct gc_progress {
    gc_stop stop;
    uint32_t retired;
    uint32_t pc;
    uint32_t instruction; /* Faulting word; zero for completion/budget/fetch fault. */
} gc_progress;

/* All calls are synchronous. The caller serializes access to each machine and
 * provides valid, accessible, non-overlapping host buffers. This is no sandbox.
 * create copies 4..4096 word-multiple bytes into fixed RAM at GC_RAM_BASE.
 * On error, caller output parameters and machine state are unchanged.
 * reset requires a live machine, zeroes RAM/registers, restores owned image and
 * entry PC, and clears terminal state without allocating. destroy(NULL) is safe.
 */
gc_status gc_create(const uint8_t *image, size_t size, gc_machine **out);
gc_status gc_reset(gc_machine *machine);
void gc_destroy(gc_machine *machine);

/* Work units are retired instructions, never cycles. budget > GC_MAX_BUDGET
 * is refused unchanged. Zero always reports exhaustion/zero work, no mutation.
 * Positive calls return sticky completion/faults with zero extra work until reset.
 * Completion wins when reached on the last permitted instruction. Only whole
 * successful instructions retire; a fault preserves that instruction's destination
 * and PC, while earlier successful instructions in the call remain committed.
 */
gc_status gc_advance(gc_machine *machine, uint32_t budget, gc_progress *out);

/* Inspectors copy state without executing guest reads or side effects. Memory
 * ranges must be inside RAM; a zero-length read permits a NULL buffer and the
 * one-past RAM address. Invalid ranges/arguments preserve output and state.
 * Machine lifetime ends at destroy; pointers to internal storage are never exposed.
 */
gc_status gc_read_registers(const gc_machine *machine, gc_registers *out);
gc_status gc_read_memory(const gc_machine *machine, uint32_t address, void *out, size_t size);

#ifdef __cplusplus
}
#endif
#endif
