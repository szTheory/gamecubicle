#ifndef GC_PAIRED_H
#define GC_PAIRED_H

#define GC_HID2_PSE UINT32_C(0x20000000)

static inline int paired_spr(gc_machine *m, unsigned number, unsigned reg, int write) {
    if (m->profile != GC_PROFILE_HOMEBREW_PAIRED) return GC_UNSUPPORTED;
    uint32_t *control = number == 920u ? &m->hid2 : &m->gqr[number - 912u];
    if (write) {
        const uint32_t value = m->registers.gpr[reg];
        if (number == 920u) {
            if (value & ~GC_HID2_PSE) return GC_UNSUPPORTED;
        } else {
            const unsigned load_type = (value >> 16) & 7u, store_type = value & 7u;
            if ((value & ~UINT32_C(0x3f073f07)) ||
                (load_type && load_type < 4u) || (store_type && store_type < 4u))
                return GC_UNSUPPORTED;
        }
        *control = value;
    } else {
        m->registers.gpr[reg] = *control;
    }
    return GC_BUDGET_EXHAUSTED;
}

/* Only successful scalar destinations reach this point. Keep a pair for
 * single results under PSE, with the explicit preservation rule for frsp. */
static inline void paired_scalar_result(gc_machine *m, unsigned reg, int single, int frsp) {
    if (m->profile != GC_PROFILE_HOMEBREW_PAIRED) return;
    const uint32_t bit = UINT32_C(1) << reg;
    if (single && (m->hid2 & GC_HID2_PSE)) {
        if (!frsp) m->ps1[reg] = m->fpu.fpr[reg];
        m->paired_valid |= bit;
    } else {
        m->ps1[reg] = 0;
        m->paired_valid &= ~bit;
    }
}

#endif
