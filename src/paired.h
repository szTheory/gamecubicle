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

/* Convert an integer element by an exact power of two. At most 16
 * significant bits and a six-bit scale fit binary32 without rounding. */
static inline uint64_t paired_load_element(const uint8_t *data, unsigned type, int scale) {
    if (!type) return fpu_single_to_double(read_word(data));
    const unsigned bits = (type & 1u) ? 16u : 8u;
    const uint32_t raw = bits == 8u ? data[0] : ((uint32_t)data[0] << 8) | data[1];
    const int negative = type >= 6u && (raw & (UINT32_C(1) << (bits - 1u)));
    const uint32_t magnitude = negative ? (UINT32_C(1) << bits) - raw : raw;
    fpu_big mag;
    fpu_big_set_shifted(&mag, magnitude, 0);
    uint32_t raised;
    return fpu_round_pack(negative, &mag, -scale, 64, FPU_RN, &raised);
}

/* Preserve signaling NaN payloads on the bitwise float path. The
 * scalar stfs conversion quiets them and is therefore unsuitable here. */
static inline uint32_t paired_single_bits(uint64_t bits) {
    fpu_val value;
    fpu_unpack(bits, 64, &value);
    if (value.kind == FPU_SNAN || value.kind == FPU_QNAN)
        return ((uint32_t)value.sign << 31) | UINT32_C(0x7f800000) | (uint32_t)(value.mag >> 29);
    return fpu_double_to_single_truncate(bits);
}

static inline void paired_store_element(uint8_t *data, uint64_t bits, unsigned type, int scale) {
    if (!type) {
        const uint32_t word = paired_single_bits(bits);
        const int denormal = !(word & UINT32_C(0x7f800000)) && (word & UINT32_C(0x007fffff));
        write_word(data, denormal ? 0u : word);
        return;
    }
    fpu_val value;
    fpu_unpack(bits, 64, &value);
    const unsigned width = (type & 1u) ? 16u : 8u;
    const uint32_t limit = type < 6u ? (value.sign ? 0u : (UINT32_C(1) << width) - 1u)
                                     : (UINT32_C(1) << (width - 1u)) - !value.sign;
    const int shift = value.exp + scale;
    uint64_t magnitude = limit;
    if (value.kind == FPU_ZERO) magnitude = 0;
    else if (value.kind == FPU_NORMAL || value.kind == FPU_SUBNORMAL) {
        /* A widened single has a 53-bit significand. A nonnegative
         * shift always exceeds the largest integer destination. */
        if (shift <= -64) magnitude = 0;
        else if (shift < 0) magnitude = value.mag >> (unsigned)-shift;
        if (magnitude > limit) magnitude = limit;
    }
    const uint32_t raw = value.sign ? 0u - (uint32_t)magnitude : (uint32_t)magnitude;
    if (width == 16u) *data++ = (uint8_t)(raw >> 8);
    *data = (uint8_t)raw;
}

static inline int paired_transfer(gc_machine *m, uint32_t word, unsigned reg, uint32_t base, uint32_t index) {
    const int store = (word & 2u) != 0;
    const uint32_t bit = UINT32_C(1) << reg;
    if (store && !(m->paired_valid & bit)) return GC_UNSUPPORTED;
    const uint32_t gqr = m->gqr[(word >> 7) & 7u] >> (store ? 0 : 16);
    const unsigned type = gqr & 7u;
    if (type && type < 4u) return GC_UNSUPPORTED;
    const unsigned width = !type ? 4u : (type & 1u) ? 2u : 1u;
    const int count = (word & 1024u) ? 1 : 2;
    const int scale = (int)((gqr >> 8) & 63u);
    const int signed_scale = scale >= 32 ? scale - 64 : scale;
    const uint32_t address = base + index;
    if (address < base || address % width || !mapped(m, address, width * (unsigned)count))
        return GC_MEMORY_FAULT;
    uint8_t *data = m->ram + (address - m->ram_base);
    if (store) {
        paired_store_element(data, m->fpu.fpr[reg], type, signed_scale);
        if (count == 2) paired_store_element(data + width, m->ps1[reg], type, signed_scale);
    } else {
        m->fpu.fpr[reg] = paired_load_element(data, type, signed_scale);
        m->ps1[reg] = count == 2 ? paired_load_element(data + width, type, signed_scale)
                                 : UINT64_C(0x3ff0000000000000);
        m->paired_valid |= bit;
    }
    return GC_BUDGET_EXHAUSTED;
}

#endif
