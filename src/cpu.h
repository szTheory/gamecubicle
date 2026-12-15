#ifndef GC_CPU_H
#define GC_CPU_H
/* The instruction decoder. Private to machine.c, which includes it once, after gc_machine and the
 * memory accessors that step() uses; it is not a standalone header. */

/* Rotate-left and MASK(MB,ME) for the M-form words rlwinm and rlwimi: SH, MB and ME come from bits
 * 16-20, 21-25 and 26-30 and the rotated source is rS (the bits 6-10 slot). MB > ME wraps around. */
static void rotate_and_mask(uint32_t source, uint32_t word, uint32_t *rotated, uint32_t *mask) {
    const unsigned sh=(word >> 11) & 31u;
    const unsigned mb=(word >> 6) & 31u;
    const unsigned me=(word >> 1) & 31u;
    uint32_t built=0;
    *rotated=sh ? (source << sh) | (source >> (32u-sh)) : source;
    for (unsigned bit=mb;;bit=(bit+1u)&31u) {
        built |= UINT32_C(1) << (31u-bit);
        if (bit==me) break;
    }
    *mask=built;
}

/* Validate a restricted instruction fully before changing its destination.
 * All guest arithmetic uses uint32_t modular operations, including EA and PC.
 * `intr` is the interrupt capability as a compile-time constant of the caller's instantiation (the body is
 * always-inline and gc_advance instantiates it twice): a legacy profile executes the instantiation with
 * intr == 0, which contains no interrupt-only decode form and no test of the capability. The value passed is
 * always m->has_intr, so behavior is the one the flag selected before the split.
 * `ext` is the homebrew-cpu-1 flag, a constant in the same way; ext implies intr.
 * Dispatch is a switch on the primary opcode with a nested switch on the extended opcode for 31 and 19.
 */
enum { GC_STEP_SCHEDULER_RECHECK=256 };
#define GC_XER_OV UINT32_C(0x40000000)
#define GC_XER_SO UINT32_C(0x80000000)
#define GC_XER_CA UINT32_C(0x20000000)
#define GC_XER_WRITABLE UINT32_C(0xe000ff7f) /* project policy: reserved bits read as zero */
/* CR0 of a record form: the signed view of the result without a signed conversion, then XER[SO]. */
static inline void record_cr0(gc_machine *m, uint32_t result) {
    const uint32_t condition=(result & UINT32_C(0x80000000) ? 8u : (result ? 4u : 2u)) | (m->xer >> 31);
    m->registers.cr=(m->registers.cr & UINT32_C(0x0fffffff)) | (condition << 28);
}
static GC_ALWAYS_INLINE int step(gc_machine *m, uint32_t word, const int intr, const int ext) {
    gc_registers *r = &m->registers;
    const unsigned op = word >> 26;
    const unsigned rt = (word >> 21) & 31u, ra = (word >> 16) & 31u;
    const unsigned rb = (word >> 11) & 31u;
    const uint32_t base = ra ? r->gpr[ra] : 0;
    const int family = homebrew_family(m);
    uint32_t next = r->pc + 4u;
    switch (op) {
    case 14: r->gpr[rt] = base + signed_immediate(word); break;
    case 15: r->gpr[rt] = base + ((word & UINT32_C(0xffff)) << 16); break;
    case 24: r->gpr[ra] = r->gpr[rt] | (word & UINT32_C(0xffff)); break;
    case 21: {
        if (!family || (word & 1u)) return GC_UNSUPPORTED;
        uint32_t rotated, mask;
        rotate_and_mask(r->gpr[rt], word, &rotated, &mask);
        r->gpr[ra]=rotated & mask;
        break;
    }
    case 20: {
        /* rlwimi, Rc 0 only: insert the rotated rS under the mask; RA bits outside the mask are kept.
         * RA is a register here, never (RA|0). */
        if (!family || (word & 1u)) return GC_UNSUPPORTED;
        uint32_t rotated, mask;
        rotate_and_mask(r->gpr[rt], word, &rotated, &mask);
        r->gpr[ra]=(rotated & mask) | (r->gpr[ra] & ~mask);
        break;
    }
    case 31:
        /* Extended opcode, bits 21-30 with OE. Each case re-checks the whole of its mask: a word that does not
         * match breaks to the one refusal below this switch, and a retired one jumps to `retire`. */
        switch ((word >> 1) & 0x3ffu) {
        case 23: {
            /* lwzx */
            if (!family || (word & 1u)) break;
            const uint32_t address=(ra ? r->gpr[ra] : 0u) + r->gpr[rb];
            uint32_t value;
            if (mem_read32(m,address,&value)) return GC_MEMORY_FAULT;
            r->gpr[rt]=value;
            goto retire;
        }
        case 215:
            /* stbx: reserved bit 31 must be zero; EA is (RA|0)+RB; stores rS[24:31] only. */
            if (!family || (word & 1u)) break;
            if (mem_write8(m,base+r->gpr[rb],r->gpr[rt])) return GC_MEMORY_FAULT;
            goto retire;
        case 55: {
            /* lwzux: invalid for RA=0 or RA=RD; RA receives EA only after the load succeeded. */
            if (!family || (word & 1u)) break;
            if (!ra || ra==rt) return GC_UNSUPPORTED;
            const uint32_t address=r->gpr[ra]+r->gpr[rb];
            uint32_t value;
            if (mem_read32(m,address,&value)) return GC_MEMORY_FAULT;
            r->gpr[rt]=value; r->gpr[ra]=address;
            goto retire;
        }
        case 183: {
            /* stwux rS,rA,rB: Rc is part of the mask (a set Rc is refused); invalid for RA=0. EA=RA+RB; a
             * fault leaves RA and memory unchanged; RS is read before RA is replaced by EA, so RS=RA stores
             * the old RA. */
            if (!family || (word & 1u)) break;
            if (!ra) return GC_UNSUPPORTED;
            const uint32_t address=r->gpr[ra]+r->gpr[rb];
            const int stored=mem_write32(m,address,r->gpr[rt]);
            if (stored==GC_MEM32_FAULT) return GC_MEMORY_FAULT;
            r->gpr[ra]=address;
            if (stored==GC_MEM32_SCHEDULER_RECHECK) { r->pc=next; return GC_STEP_SCHEDULER_RECHECK; }
            goto retire;
        }
        case 40:
            /* subf rD,rA,rB is rB-rA; the mask refuses OE and Rc (no XER, no CR1). */
            if (!family || (word & 1u)) break;
            r->gpr[rt]=r->gpr[rb]-r->gpr[ra];
            goto retire;
        case 444:
            /* or rA,rS,rB: the destination is the rA slot and the source the rS slot. */
            if (!family || (word & 1u)) break;
            r->gpr[ra]=r->gpr[rt] | r->gpr[rb];
            goto retire;
        case 32: {
            /* cmpl: CR0 only (crfD=0), L=0, reserved bits zero; unsigned compare, SO stays zero. */
            if (!family || (word & UINT32_C(0x03e007ff))!=(32u << 1)) break;
            const uint32_t a=r->gpr[ra], b=r->gpr[rb];
            const uint32_t condition=a < b ? 8u : (a > b ? 4u : 2u);
            r->cr=(r->cr & UINT32_C(0x0fffffff)) | (condition << 28);
            goto retire;
        }
        /* Barriers retire as no-ops only as these exact words; every reserved bit refuses. */
        case 598: /* sync */
            if (!family || word!=UINT32_C(0x7c0004ac)) break;
            goto retire;
        case 854: /* eieio */
            if (!family || word!=UINT32_C(0x7c0006ac)) break;
            goto retire;
        case 86:
            /* dcbf: no cache model; the EA must be mapped for one byte, otherwise it faults. */
            if (!family || (word & UINT32_C(0x03e007ff))!=(86u << 1)) break;
            if (mem_probe(m,base+r->gpr[rb])) return GC_MEMORY_FAULT;
            goto retire;
        case 10: /* addc and addc. */
        case 522: { /* addco and addco. */
            if (!ext) break;
            const uint32_t a=r->gpr[ra], b=r->gpr[rb];
            const uint64_t wide=(uint64_t)a + b;
            const uint32_t result=(uint32_t)wide;
            r->gpr[rt]=result;
            m->xer=(m->xer & ~GC_XER_CA) | ((wide >> 32) ? GC_XER_CA : 0u);
            if (word & UINT32_C(0x400)) { /* OE: OV follows this result, SO only accumulates */
                m->xer&=~GC_XER_OV;
                if ((~(a ^ b) & (a ^ result)) >> 31) m->xer|=GC_XER_OV | GC_XER_SO;
            }
            if (word & 1u) record_cr0(m,result);
            goto retire;
        }
        case 144: {
            /* mtcrf: CRM bit i selects the i-th CR field; bits 11, 20 and 31 are reserved. */
            if (!ext || (word & UINT32_C(0x00100801))) break;
            uint32_t mask=0;
            for (unsigned field=0;field<8;++field)
                if (word & (UINT32_C(0x80000) >> field)) mask|=UINT32_C(0xf0000000) >> (4u*field);
            r->cr=(r->cr & ~mask) | (r->gpr[rt] & mask);
            goto retire;
        }
        case 266:
            /* add, accepted by every profile; the mask refuses Rc (OE is another case value). */
            if (word & 1u) break;
            r->gpr[rt] = r->gpr[ra] + r->gpr[rb];
            goto retire;
        case 83:
            /* mfmsr rD: rD is the only free field; the stored MSR always satisfies the storable invariant. */
            if (!intr || (word & UINT32_C(0xfc1fffff))!=UINT32_C(0x7c0000a6)) break;
            r->gpr[rt]=m->intr.msr;
            goto retire;
        case 146:
            /* mtmsr rS: rS is the only free field. A source naming any refused bit is refused before any
             * mutation; otherwise reserved bits read as zero and only the storable bits are kept. */
            if (!intr || (word & UINT32_C(0xfc1fffff))!=UINT32_C(0x7c000124)) break;
            if (r->gpr[rt] & GC_MSR_REFUSED) return GC_UNSUPPORTED;
            m->intr.msr=r->gpr[rt] & GC_MSR_STORABLE;
            goto retire;
        case 467:
            /* mtspr. Exact SPR8 (LR) and SPR9 (CTR) moves, and with ext SPR1 (XER); reserved/Rc bits are part
             * of the mask. */
            if (ext && (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0103a6)) {
                m->xer=r->gpr[rt] & GC_XER_WRITABLE;
                goto retire;
            }
            if (family && (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0803a6)) { m->lr=r->gpr[rt]; goto retire; }
            if (family && (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0903a6)) { m->ctr=r->gpr[rt]; goto retire; }
            /* SPR 22, 26 and 27, under the same rules as their reads below. mtspr stores all 32 bits of SRR0
             * and SRR1 raw (the refusal of refused bits happens only at rfi). The decrementer write is refused
             * with no mutation when the source has the sign bit set, else settles and re-anchors at the time
             * base before this instruction. */
            if (intr && (word & UINT32_C(0xfc0007ff))==UINT32_C(0x7c0003a6)) {
                const unsigned number=ra | (rb << 5);
                if (number==GC_SPR_DEC) {
                    if (!intr_dec_write(&m->intr,m->ticks / GC_TICKS_PER_TIMEBASE,r->gpr[rt])) return GC_UNSUPPORTED;
                    goto retire;
                }
                if (number==26u) { m->intr.srr0=r->gpr[rt]; goto retire; }
                if (number==27u) { m->intr.srr1=r->gpr[rt]; goto retire; }
            }
            break;
        case 339:
            /* mfspr, in this order: (ext) SPR 1, SPR 8, then (intr) 22, 26 and 27, then (timed) 268 and 269. */
            if (ext && (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0102a6)) { r->gpr[rt]=m->xer; goto retire; }
            if (family && (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0802a6)) { r->gpr[rt]=m->lr; goto retire; }
            /* SPR 22 (the decrementer), 26 (SRR0) and 27 (SRR1) only; rD is free and every other bit is
             * pinned. The split field holds the low five bits of the number in the rA slot and the high five
             * in the rB slot. This test comes before the time-base block, which refuses every other number
             * itself. mfspr of the decrementer returns the closed form at the time base before this
             * instruction (the same pre-instruction rule as the time-base read; m->ticks is not yet advanced
             * for this instruction). */
            if (intr && (word & UINT32_C(0xfc0007ff))==UINT32_C(0x7c0002a6)) {
                const unsigned number=ra | (rb << 5);
                if (number==GC_SPR_DEC) {
                    r->gpr[rt]=intr_dec_read(&m->intr,m->ticks / GC_TICKS_PER_TIMEBASE);
                    goto retire;
                }
                if (number==26u) { r->gpr[rt]=m->intr.srr0; goto retire; }
                if (number==27u) { r->gpr[rt]=m->intr.srr1; goto retire; }
            }
            /* fall through */
        case 371:
            /* Time-base reads only: mfspr (XO 339) and mftb (XO 371) with TBR 268 (TBL) or 269 (TBU);
             * rD is free and every other bit is pinned. The low five bits of the register number sit
             * in the rA slot. The value is the time base as it stood before this instruction. */
            if (m->timed &&
                ((word & UINT32_C(0xfc0007ff))==UINT32_C(0x7c0002a6) ||
                 (word & UINT32_C(0xfc0007ff))==UINT32_C(0x7c0002e6))) {
                const unsigned number=ra | (rb << 5);
                const uint64_t timebase=m->ticks / GC_TICKS_PER_TIMEBASE;
                if (number==268u) r->gpr[rt]=(uint32_t)timebase;
                else if (number==269u) r->gpr[rt]=(uint32_t)(timebase >> 32);
                else return GC_UNSUPPORTED;
                goto retire;
            }
            break;
        default: break;
        }
        return GC_UNSUPPORTED;
    case 19:
        switch ((word >> 1) & 0x3ffu) {
        case 50:
            /* rfi, the exact word only: refused before any mutation when SRR1 names a refused bit. */
            if (!intr || word!=UINT32_C(0x4c000064)) return GC_UNSUPPORTED;
            if (!intr_rfi(&m->intr,&next)) return GC_UNSUPPORTED;
            break;
        case 16:
            if (!family) return GC_UNSUPPORTED;
            if (word==UINT32_C(0x4e800020)) { next=m->lr & ~UINT32_C(3); break; }
            /* Conditional bclr: BO 12 (branch when CR bit BI is set, CTR untouched), reserved and BH zero,
             * LK zero; BI is the only free field (bits 11-15). Every other BO, BH or LK stays refused. */
            if ((word & ~UINT32_C(0x001f0000))!=UINT32_C(0x4d800020)) return GC_UNSUPPORTED;
            if ((r->cr >> (31u - ra)) & 1u) next=m->lr & ~UINT32_C(3);
            break;
        default: return GC_UNSUPPORTED;
        }
        break;
    case 32:
    case 36:
    case 37: {
        if (op==37 && (!family || !ra)) return GC_UNSUPPORTED;
        uint32_t address = base + signed_immediate(word);
        if (op == 32) {
            uint32_t value;
            if (mem_read32(m, address, &value)) return GC_MEMORY_FAULT;
            r->gpr[rt] = value;
        } else {
            const int stored=mem_write32(m,address,r->gpr[rt]);
            if (stored==GC_MEM32_FAULT) return GC_MEMORY_FAULT;
            if (op==37) r->gpr[ra]=address;
            if (stored==GC_MEM32_SCHEDULER_RECHECK) { r->pc=next; return GC_STEP_SCHEDULER_RECHECK; }
        }
        break;
    }
    case 28: {
        /* andi. always records CR0 (SO stays zero); the unsigned 16-bit immediate clears the
         * high half of the result, so LT cannot occur. */
        if (!family) return GC_UNSUPPORTED;
        const uint32_t result=r->gpr[rt] & (word & UINT32_C(0xffff));
        r->gpr[ra]=result;
        r->cr=(r->cr & UINT32_C(0x0fffffff)) | ((result ? 4u : 2u) << 28);
        break;
    }
    case 38:
    case 44: {
        /* stb/sth: refuse, then EA, then access; a fault leaves every register unchanged. */
        if (!family) return GC_UNSUPPORTED;
        const uint32_t address = base + signed_immediate(word);
        if (op==38 ? mem_write8(m,address,r->gpr[rt]) : mem_write16(m,address,r->gpr[rt]))
            return GC_MEMORY_FAULT;
        break;
    }
    case 40: {
        /* lhz: zero-extended halfword; refuse, then EA, then access, then destination. */
        if (!family) return GC_UNSUPPORTED;
        uint32_t value;
        if (mem_read16(m, base + signed_immediate(word), &value)) return GC_MEMORY_FAULT;
        r->gpr[rt] = value;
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
    case 10: {
        if (!family || (word & UINT32_C(0x03e00000)))
            return GC_UNSUPPORTED;
        const uint32_t a=r->gpr[ra];
        const uint32_t b=word & UINT32_C(0xffff);
        const uint32_t condition=a < b ? 8u : (a > b ? 4u : 2u);
        r->cr=(r->cr & UINT32_C(0x0fffffff)) | (condition << 28);
        break;
    }
    case 18: {
        if ((word & 2u) || ((word & 1u) && !family)) return GC_UNSUPPORTED;
        uint32_t displacement = word & UINT32_C(0x03fffffc);
        if (displacement & UINT32_C(0x02000000)) displacement |= UINT32_C(0xfc000000);
        next = r->pc + displacement;
        if (word & 1u) m->lr=r->pc+4u;
        break;
    }
    case 16: {
        if (family && rt==16u) {
            if (word & 3u) return GC_UNSUPPORTED;
            const uint32_t ctr=m->ctr-1u;
            m->ctr=ctr;
            if (ctr!=0) {
                uint32_t displacement=word & UINT32_C(0xfffc);
                if (displacement & UINT32_C(0x8000)) displacement |= UINT32_C(0xffff0000);
                next=r->pc+displacement;
            }
            break;
        }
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
retire:
    r->pc = next;
    return GC_BUDGET_EXHAUSTED; /* Successful instruction, caller counts retirement. */
}

#endif
