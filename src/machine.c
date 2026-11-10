#include "gamecubicle/gamecubicle.h"
#include <stdlib.h>

struct gc_machine { int placeholder; };
gc_status gc_create(const uint8_t *image, size_t size, gc_machine **out) {
    (void)image; (void)size;
    if (!out) return GC_INVALID_ARGUMENT;
    gc_machine *m = calloc(1, sizeof(*m));
    if (!m) return GC_OUT_OF_MEMORY;
    *out = m; return GC_OK;
}
gc_status gc_reset(gc_machine *m) { return m ? GC_OK : GC_INVALID_ARGUMENT; }
void gc_destroy(gc_machine *m) { free(m); }
gc_status gc_advance(gc_machine *m, uint32_t budget, gc_progress *out) {
    (void)budget;
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out = (gc_progress){GC_BUDGET_EXHAUSTED, 0, GC_RAM_BASE, 0}; return GC_OK;
}
gc_status gc_read_registers(const gc_machine *m, gc_registers *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out = (gc_registers){{0}, 0, GC_RAM_BASE}; return GC_OK;
}
gc_status gc_read_memory(const gc_machine *m, uint32_t address, void *out, size_t size) {
    (void)m; (void)address; (void)out; (void)size; return GC_INVALID_ARGUMENT;
}
