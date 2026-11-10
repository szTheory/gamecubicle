#include "gamecubicle/gamecubicle.h"
#include <stdlib.h>
#include <string.h>

struct gc_machine {
    uint8_t ram[GC_RAM_SIZE];
    uint8_t image[GC_RAM_SIZE];
    size_t image_size;
    gc_registers registers;
    gc_stop terminal;
    uint32_t fault_instruction;
};

/* Check offsets before any pointer formation. The mapped window never wraps. */
static int mapped(uint32_t address, size_t size) {
    return address >= GC_RAM_BASE && address - GC_RAM_BASE <= GC_RAM_SIZE &&
           size <= (size_t)(GC_RAM_SIZE - (address - GC_RAM_BASE));
}
static uint32_t read_word(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | (uint32_t)p[3];
}
static void write_word(uint8_t *p, uint32_t value) {
    p[0] = (uint8_t)(value >> 24); p[1] = (uint8_t)(value >> 16);
    p[2] = (uint8_t)(value >> 8); p[3] = (uint8_t)value;
}
static uint32_t signed_immediate(uint32_t word) {
    uint32_t immediate = word & UINT32_C(0xffff);
    return (immediate & UINT32_C(0x8000)) ? immediate | UINT32_C(0xffff0000) : immediate;
}
static int valid_image(const uint8_t *image, size_t size) {
    return image && size && size <= GC_RAM_SIZE && !(size & 3u);
}
gc_status gc_reset(gc_machine *m) {
    if (!m) return GC_INVALID_ARGUMENT;
    memset(m->ram, 0, sizeof(m->ram));
    memcpy(m->ram, m->image, m->image_size);
    m->registers = (gc_registers){{0}, 0, GC_RAM_BASE};
    m->terminal = GC_BUDGET_EXHAUSTED;
    m->fault_instruction = 0;
    return GC_OK;
}
gc_status gc_create(const uint8_t *image, size_t size, gc_machine **out) {
    if (!out || !valid_image(image, size))
        return GC_INVALID_ARGUMENT;
    gc_machine *m = calloc(1, sizeof(*m));
    if (!m) return GC_OUT_OF_MEMORY;
    (void)gc_load(m, image, size);
    *out = m;
    return GC_OK;
}
void gc_destroy(gc_machine *m) { free(m); }
gc_status gc_load(gc_machine *m, const uint8_t *image, size_t size) {
    if (!m || !valid_image(image, size)) return GC_INVALID_ARGUMENT;
    memcpy(m->image, image, size);
    m->image_size = size;
    return gc_reset(m);
}
gc_status gc_query_capabilities(const gc_machine *m, uint32_t *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out = GC_CAP_DIRECT_ENTRY | GC_CAP_BOUNDED_ADVANCE | GC_CAP_INSPECTION;
    return GC_OK;
}
gc_status gc_require_capabilities(const gc_machine *m, uint32_t required) {
    uint32_t available;
    if (gc_query_capabilities(m, &available) != GC_OK) return GC_INVALID_ARGUMENT;
    return (required & ~available) ? GC_UNSUPPORTED_CAPABILITY : GC_OK;
}

/* Validate a restricted instruction fully before changing its destination.
 * All guest arithmetic uses uint32_t modular operations, including EA and PC.
 */
static gc_stop step(gc_machine *m, uint32_t word) {
    gc_registers *r = &m->registers;
    const unsigned op = word >> 26;
    const unsigned rt = (word >> 21) & 31u, ra = (word >> 16) & 31u;
    const unsigned rb = (word >> 11) & 31u;
    const uint32_t base = ra ? r->gpr[ra] : 0;
    uint32_t next = r->pc + 4u;
    switch (op) {
    case 14: r->gpr[rt] = base + signed_immediate(word); break;
    case 15: r->gpr[rt] = base + ((word & UINT32_C(0xffff)) << 16); break;
    case 24: r->gpr[ra] = r->gpr[rt] | (word & UINT32_C(0xffff)); break;
    case 31:
        if ((word & UINT32_C(0x7ff)) != (266u << 1)) return GC_UNSUPPORTED;
        r->gpr[rt] = r->gpr[ra] + r->gpr[rb]; break;
    case 32:
    case 36: {
        uint32_t address = base + signed_immediate(word);
        if ((address & 3u) || !mapped(address, 4)) return GC_MEMORY_FAULT;
        uint8_t *p = m->ram + (address - GC_RAM_BASE);
        if (op == 32) r->gpr[rt] = read_word(p);
        else write_word(p, r->gpr[rt]);
        break;
    }
    case 11: {
        /* Only CR0, reserved bit zero, and L=0; XER/SO stays zero. */
        if (word & UINT32_C(0x03e00000)) return GC_UNSUPPORTED;
        uint32_t a = r->gpr[ra] ^ UINT32_C(0x80000000);
        uint32_t b = signed_immediate(word) ^ UINT32_C(0x80000000);
        uint32_t condition = a < b ? 8u : (a > b ? 4u : 2u);
        r->cr = (r->cr & UINT32_C(0x0fffffff)) | (condition << 28);
        break;
    }
    case 18: {
        if (word & 3u) return GC_UNSUPPORTED; /* AA and LK. */
        uint32_t displacement = word & UINT32_C(0x03fffffc);
        if (displacement & UINT32_C(0x02000000)) displacement |= UINT32_C(0xfc000000);
        next = r->pc + displacement;
        break;
    }
    case 16: {
        if ((word & 3u) || (rt != 4u && rt != 12u)) return GC_UNSUPPORTED;
        unsigned condition = (r->cr >> (31u - ra)) & 1u;
        if (condition == (rt == 12u)) {
            uint32_t displacement = word & UINT32_C(0xfffc);
            if (displacement & UINT32_C(0x8000)) displacement |= UINT32_C(0xffff0000);
            next = r->pc + displacement;
        }
        break;
    }
    default: return GC_UNSUPPORTED;
    }
    r->pc = next;
    return GC_BUDGET_EXHAUSTED; /* Successful instruction, caller counts retirement. */
}
gc_status gc_advance(gc_machine *m, uint32_t budget, gc_progress *out) {
    if (!m || !out || budget > GC_MAX_BUDGET) return GC_INVALID_ARGUMENT;
    gc_progress progress = {GC_BUDGET_EXHAUSTED, 0, m->registers.pc, 0};
    if (!budget) { *out = progress; return GC_OK; }
    while (progress.retired < budget && m->terminal == GC_BUDGET_EXHAUSTED) {
        if (m->registers.pc == GC_COMPLETION_PC) { m->terminal = GC_COMPLETE; break; }
        uint32_t pc = m->registers.pc;
        if ((pc & 3u) || !mapped(pc, 4)) { m->terminal = GC_FETCH_FAULT; break; }
        uint32_t word = read_word(m->ram + (pc - GC_RAM_BASE));
        gc_stop result = step(m, word);
        if (result != GC_BUDGET_EXHAUSTED) {
            m->terminal = result; m->fault_instruction = word; break;
        }
        ++progress.retired;
        if (m->registers.pc == GC_COMPLETION_PC) m->terminal = GC_COMPLETE;
    }
    progress.pc = m->registers.pc;
    progress.stop = m->terminal;
    progress.instruction = m->fault_instruction;
    *out = progress;
    return GC_OK;
}
gc_status gc_read_registers(const gc_machine *m, gc_registers *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out = m->registers;
    return GC_OK;
}
gc_status gc_read_memory(const gc_machine *m, uint32_t address, void *out, size_t size) {
    if (!m || (size && !out) || !mapped(address, size)) return GC_INVALID_ARGUMENT;
    if (size) memcpy(out, m->ram + (address - GC_RAM_BASE), size);
    return GC_OK;
}
