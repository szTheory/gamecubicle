#ifndef GC_PRIVATE_TEST_FPU_H
#define GC_PRIVATE_TEST_FPU_H
/* Private floating-point test seam. It is compiled only into the allocation-test variant of the library
 * (libgamecubicle_alloc_test); the normal library and the public header never carry it. Like test_int.h this
 * header has no guard macro requirement, so a test that only links the variant can include it. It refuses
 * (returns 0) a NULL machine, a NULL or short register struct, or a machine without the floating-point
 * capability, which is exactly homebrew-fpu-1. */
#include <stdint.h>
#include "gamecubicle/gamecubicle.h"

/* Copy the 32 floating-point registers and FPSCR and set or clear MSR[FP] from msr. It supplies state that no
 * admitted guest instruction can build on its own. Returns 1 after the copy, and 0 with nothing changed for a
 * NULL machine or registers, a struct_size other than sizeof(gc_float_registers), or a machine without
 * GC_CAP_FPU. */
int gc_test_paired_set(gc_machine *machine, const gc_paired_registers *regs, uint32_t msr);
int gc_test_fpu_set(gc_machine *machine, const gc_float_registers *regs, uint32_t msr);
#endif
