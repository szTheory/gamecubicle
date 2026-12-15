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
 * always-inline and gc_advance instantiates it three times, once per (intr, ext) combination: (0, 0), (1, 0) and
 * (1, 1)): a legacy profile executes the instantiation with intr == 0, which contains no interrupt-only decode form and no test of the capability. The value passed is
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
/* XER[OV] follows an o form's own result; XER[SO] only accumulates. */
static inline void set_overflow(gc_machine *m, int overflow) {
    m->xer&=~GC_XER_OV;
    if (overflow) m->xer|=GC_XER_OV | GC_XER_SO;
}
/* The one kernel of the add and subtract families: rD = x + y + carry_in. The subtract forms pass ~rA as x.
 * set_ca, oe and rc are the form's XER[CA], OE and Rc; CR0 is recorded after any overflow update. */
static GC_ALWAYS_INLINE void add_carry(gc_machine *m, unsigned rd, uint32_t x, uint32_t y, uint32_t carry_in,
                                       int set_ca, int oe, int rc) {
    const uint64_t wide=(uint64_t)x + y + carry_in;
    const uint32_t result=(uint32_t)wide;
    m->registers.gpr[rd]=result;
    if (set_ca) m->xer=(m->xer & ~GC_XER_CA) | ((wide >> 32) ? GC_XER_CA : 0u);
    if (oe) set_overflow(m,(int)((~(x ^ y) & (x ^ result)) >> 31));
    if (rc) record_cr0(m,result);
}
static inline uint32_t carry_of(const gc_machine *m) { return (m->xer & GC_XER_CA) ? 1u : 0u; }
/* The two's-complement value of a register, without an implementation-defined conversion. */
static inline int64_t signed_value(uint32_t value) {
    return (int64_t)value - ((value & UINT32_C(0x80000000)) ? INT64_C(0x100000000) : 0);
}
static inline void set_cr_field(gc_machine *m, unsigned field, uint32_t value) {
    const unsigned shift=28u - 4u*field;
    m->registers.cr=(m->registers.cr & ~(UINT32_C(0xf) << shift)) | (value << shift);
}
/* A compare result in CR field `field`: LT, GT or EQ of two unsigned operands (the signed forms pass both
 * biased by 0x80000000), then the XER[SO] copy, which only the ext instantiation can see set. */
static GC_ALWAYS_INLINE void compare_to_cr(gc_machine *m, unsigned field, uint32_t a, uint32_t b, const int ext) {
    set_cr_field(m,field,(a < b ? 8u : (a > b ? 4u : 2u)) | (ext ? m->xer >> 31 : 0u));
}
/* tw and twi: whether any condition selected by TO holds (signed less, signed greater, equal, unsigned less,
 * unsigned greater). */
static inline int trap_taken(unsigned to, uint32_t a, uint32_t b) {
    const uint32_t x=a ^ UINT32_C(0x80000000), y=b ^ UINT32_C(0x80000000);
    return ((to & 16u) && x < y) || ((to & 8u) && x > y) || ((to & 4u) && a==b) ||
           ((to & 2u) && a < b) || ((to & 1u) && a > b);
}
/* The general BO/BI test of homebrew-cpu-1. The z and hint bits of BO do not take part. It commits the CTR
 * decrement, so every refusal of the word must come before the call. */
static inline int branch_condition(gc_machine *m, unsigned bo, unsigned bi) {
    int taken=(bo & 16u) || ((m->registers.cr >> (31u - bi)) & 1u)==((bo >> 3) & 1u);
    if (!(bo & 4u)) {
        m->ctr-=1u;
        if ((m->ctr != 0u)==((bo & 2u) != 0u)) taken=0;
    }
    return taken;
}
static inline uint32_t branch_displacement(uint32_t word) {
    const uint32_t field=word & UINT32_C(0xfffc);
    return (field & UINT32_C(0x8000)) ? field | UINT32_C(0xffff0000) : field;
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
    case 20:
    case 21:
    case 23: {
        /* rlwimi (20), rlwinm (21) and rlwnm (23). rlwnm takes its shift from rB, so it goes through the same
         * mask routine with that value in the SH field. rlwimi keeps the RA bits outside the mask (RA is a
         * register here, never (RA|0)). Rc and rlwnm need ext. */
        if (op==23 ? !ext : (!family || (!ext && (word & 1u)))) return GC_UNSUPPORTED;
        const uint32_t shift=op==23 ? (word & ~UINT32_C(0xf800)) | ((r->gpr[rb] & 31u) << 11) : word;
        uint32_t rotated, mask;
        rotate_and_mask(r->gpr[rt], shift, &rotated, &mask);
        if (op==20) r->gpr[ra]=(rotated & mask) | (r->gpr[ra] & ~mask);
        else r->gpr[ra]=rotated & mask;
        if (word & 1u) record_cr0(m,r->gpr[ra]);
        break;
    }
    case 7:
        /* mulli: the low word of the signed product is the low word of the unsigned one. */
        if (!ext) return GC_UNSUPPORTED;
        r->gpr[rt]=r->gpr[ra] * signed_immediate(word);
        break;
    case 8: /* subfic */
        if (!ext) return GC_UNSUPPORTED;
        add_carry(m,rt,~r->gpr[ra],signed_immediate(word),1u,1,0,0);
        break;
    case 12: /* addic and addic.: rA is a register, never (RA|0). */
    case 13:
        if (!ext) return GC_UNSUPPORTED;
        add_carry(m,rt,r->gpr[ra],signed_immediate(word),0u,1,0,op==13);
        break;
    case 25: /* oris, xori, xoris */
        if (!ext) return GC_UNSUPPORTED;
        r->gpr[ra]=r->gpr[rt] | (word << 16);
        break;
    case 26:
        if (!ext) return GC_UNSUPPORTED;
        r->gpr[ra]=r->gpr[rt] ^ (word & UINT32_C(0xffff));
        break;
    case 27:
        if (!ext) return GC_UNSUPPORTED;
        r->gpr[ra]=r->gpr[rt] ^ (word << 16);
        break;
    case 29: /* andis. */
        if (!ext) return GC_UNSUPPORTED;
        r->gpr[ra]=r->gpr[rt] & (word << 16);
        record_cr0(m,r->gpr[ra]);
        break;
    case 3: /* twi: a taken trap is refused (project policy), an untaken one retires. */
        if (!ext || trap_taken(rt,r->gpr[ra],signed_immediate(word))) return GC_UNSUPPORTED;
        break;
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
        /* Add and subtract families. OE is part of the case value. add and subf are also accepted by earlier
         * profiles, which refuse their OE and Rc; every other form needs ext. The one-operand forms reserve rB. */
        case 266: /* add */
        case 778:
            if (!ext && (word & UINT32_C(0x401))) break;
            add_carry(m,rt,r->gpr[ra],r->gpr[rb],0u,0,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 40: /* subf rD,rA,rB is rB-rA. */
        case 552:
            if (!family || (!ext && (word & UINT32_C(0x401)))) break;
            add_carry(m,rt,~r->gpr[ra],r->gpr[rb],1u,0,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 10: /* addc */
        case 522:
            if (!ext) break;
            add_carry(m,rt,r->gpr[ra],r->gpr[rb],0u,1,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 8: /* subfc */
        case 520:
            if (!ext) break;
            add_carry(m,rt,~r->gpr[ra],r->gpr[rb],1u,1,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 138: /* adde */
        case 650:
            if (!ext) break;
            add_carry(m,rt,r->gpr[ra],r->gpr[rb],carry_of(m),1,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 136: /* subfe */
        case 648:
            if (!ext) break;
            add_carry(m,rt,~r->gpr[ra],r->gpr[rb],carry_of(m),1,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 234: /* addme */
        case 746:
            if (!ext || rb) break;
            add_carry(m,rt,r->gpr[ra],UINT32_MAX,carry_of(m),1,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 232: /* subfme */
        case 744:
            if (!ext || rb) break;
            add_carry(m,rt,~r->gpr[ra],UINT32_MAX,carry_of(m),1,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 202: /* addze */
        case 714:
            if (!ext || rb) break;
            add_carry(m,rt,r->gpr[ra],0u,carry_of(m),1,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 200: /* subfze */
        case 712:
            if (!ext || rb) break;
            add_carry(m,rt,~r->gpr[ra],0u,carry_of(m),1,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 104: /* neg */
        case 616:
            if (!ext || rb) break;
            add_carry(m,rt,~r->gpr[ra],0u,1u,0,(word & UINT32_C(0x400)) != 0,word & 1u);
            goto retire;
        case 235: /* mullw */
        case 747: {
            if (!ext) break;
            const int64_t product=signed_value(r->gpr[ra]) * signed_value(r->gpr[rb]);
            r->gpr[rt]=(uint32_t)product;
            if (word & UINT32_C(0x400)) set_overflow(m,product < INT32_MIN || product > INT32_MAX);
            if (word & 1u) record_cr0(m,r->gpr[rt]);
            goto retire;
        }
        case 75: /* mulhw and mulhwu have no o form: a set OE bit is a different, refused, case value. */
        case 11: {
            if (!ext) break;
            const int is_signed=(word >> 1 & 0x3ffu)==75u; /* 75 is mulhw, 11 is mulhwu: the two labels above */
            const uint64_t product=is_signed
                ? (uint64_t)(signed_value(r->gpr[ra]) * signed_value(r->gpr[rb]))
                : (uint64_t)r->gpr[ra] * r->gpr[rb];
            r->gpr[rt]=(uint32_t)(product >> 32);
            if (word & 1u) record_cr0(m,r->gpr[rt]);
            goto retire;
        }
        case 491: /* divw */
        case 1003:
        case 459: /* divwu */
        case 971: {
            /* Project policy: a zero divisor, and 0x80000000 / -1, write 0. The host divides only after that
             * check, and the signed quotient is formed in 64 bits. */
            if (!ext) break;
            const uint32_t a=r->gpr[ra], b=r->gpr[rb];
            const int is_signed=(word >> 1) & 32u; /* XO 491 has this bit, XO 459 does not */
            const int invalid=!b || (is_signed && a==UINT32_C(0x80000000) && b==UINT32_MAX);
            uint32_t quotient=0;
            if (!invalid) quotient=is_signed ? (uint32_t)(signed_value(a) / signed_value(b)) : a / b;
            r->gpr[rt]=quotient;
            if (word & UINT32_C(0x400)) set_overflow(m,invalid);
            if (word & 1u) record_cr0(m,quotient);
            goto retire;
        }
        /* X-form logical and shift: the destination is the rA slot and the source the rS slot. */
        case 444: /* or, also accepted by earlier profiles without Rc */
            if (!family || (!ext && (word & 1u))) break;
            r->gpr[ra]=r->gpr[rt] | r->gpr[rb];
            if (word & 1u) record_cr0(m,r->gpr[ra]);
            goto retire;
        case 28: /* and */
        case 60: /* andc */
        case 124: /* nor */
        case 284: /* eqv */
        case 316: /* xor */
        case 412: /* orc */
        case 476: /* nand */
        case 26: /* cntlzw */
        case 922: /* extsh */
        case 954: /* extsb */
        case 24: /* slw */
        case 536: /* srw */
        case 792: /* sraw */
        case 824: { /* srawi */
            if (!ext) break;
            const unsigned xo=(word >> 1) & 0x3ffu;
            if (rb && (xo==26u || xo==922u || xo==954u)) break;
            const uint32_t s=r->gpr[rt], b=r->gpr[rb];
            uint32_t value=0;
            switch (xo) {
            case 28: value=s & b; break;
            case 60: value=s & ~b; break;
            case 124: value=~(s | b); break;
            case 284: value=~(s ^ b); break;
            case 316: value=s ^ b; break;
            case 412: value=s | ~b; break;
            case 476: value=~(s & b); break;
            case 26:
                while (value<32u && !(s & (UINT32_C(0x80000000) >> value))) ++value;
                break;
            case 922: value=(s & UINT32_C(0xffff)) | ((s & UINT32_C(0x8000)) ? UINT32_C(0xffff0000) : 0u); break;
            case 954: value=(s & UINT32_C(0xff)) | ((s & UINT32_C(0x80)) ? UINT32_C(0xffffff00) : 0u); break;
            /* Register shift counts are six bits; 32 to 63 shift everything out. */
            case 24: value=(b & 32u) ? 0u : s << (b & 31u); break;
            case 536: value=(b & 32u) ? 0u : s >> (b & 31u); break;
            default: {
                /* sraw and srawi (the count is the rB slot itself). CA is set only when a negative source
                 * loses one bits. */
                const unsigned n=xo==824u ? rb : b & 63u;
                const uint32_t sign=s >> 31;
                uint32_t lost;
                if (n>31u) { value=sign ? UINT32_MAX : 0u; lost=s; }
                else {
                    value=s >> n;
                    if (sign && n) value|=~(UINT32_MAX >> n);
                    lost=s & ((UINT32_C(1) << n) - 1u);
                }
                m->xer=(m->xer & ~GC_XER_CA) | ((sign && lost) ? GC_XER_CA : 0u);
                break;
            }
            }
            r->gpr[ra]=value;
            if (word & 1u) record_cr0(m,value);
            goto retire;
        }
        case 0: /* cmp: L and the reserved bits are zero. */
            if (!ext || (word & UINT32_C(0x00600001))) break;
            compare_to_cr(m,rt >> 2,r->gpr[ra] ^ UINT32_C(0x80000000),r->gpr[rb] ^ UINT32_C(0x80000000),ext);
            goto retire;
        case 32:
            /* cmpl: L=0, reserved bits zero; unsigned compare. Without ext only CR0 (crfD=0). */
            if (!family || (word & (ext ? UINT32_C(0x006007ff) : UINT32_C(0x03e007ff)))!=(32u << 1)) break;
            compare_to_cr(m,rt >> 2,r->gpr[ra],r->gpr[rb],ext);
            goto retire;
        case 4: /* tw */
            if (!ext || (word & 1u) || trap_taken(rt,r->gpr[ra],r->gpr[rb])) break;
            goto retire;
        case 19: /* mfcr */
            if (!ext || (word & UINT32_C(0xfc1fffff))!=UINT32_C(0x7c000026)) break;
            r->gpr[rt]=r->cr;
            goto retire;
        case 512: /* mcrxr: CR field crfD takes XER bits 0 to 3, which are then cleared. */
            if (!ext || (word & ~UINT32_C(0x03800000))!=UINT32_C(0x7c000400)) break;
            set_cr_field(m,rt >> 2,m->xer >> 28);
            m->xer&=UINT32_C(0x0fffffff);
            goto retire;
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
        case 144: {
            /* mtcrf: CRM bit i selects the i-th CR field; bits 11, 20 and 31 are reserved. */
            if (!ext || (word & UINT32_C(0x00100801))) break;
            uint32_t mask=0;
            for (unsigned field=0;field<8;++field)
                if (word & (UINT32_C(0x80000) >> field)) mask|=UINT32_C(0xf0000000) >> (4u*field);
            r->cr=(r->cr & ~mask) | (r->gpr[rt] & mask);
            goto retire;
        }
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
            /* mfspr, in this order: (ext) SPR 1, SPR 8, (ext) SPR 9, then (intr) 22, 26 and 27, then (timed) 268 and 269. */
            if (ext && (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0102a6)) { r->gpr[rt]=m->xer; goto retire; }
            if (family && (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0802a6)) { r->gpr[rt]=m->lr; goto retire; }
            if (ext && (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0902a6)) { r->gpr[rt]=m->ctr; goto retire; }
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
        case 0: { /* mcrf: only the two field numbers are free. */
            if (!ext || (word & UINT32_C(0x0063f801))) return GC_UNSUPPORTED;
            set_cr_field(m,rt >> 2,(r->cr >> (28u - 4u*(ra >> 2))) & 0xfu);
            break;
        }
        /* The CR logical forms: bit rt takes the operation on bits ra and rb. */
        case 33: /* crnor */
        case 129: /* crandc */
        case 193: /* crxor */
        case 225: /* crnand */
        case 257: /* crand */
        case 289: /* creqv */
        case 417: /* crorc */
        case 449: { /* cror */
            if (!ext || (word & 1u)) return GC_UNSUPPORTED;
            const unsigned a=(r->cr >> (31u - ra)) & 1u, b=(r->cr >> (31u - rb)) & 1u;
            unsigned value;
            switch ((word >> 1) & 0x3ffu) {
            case 33: value=!(a | b); break;
            case 129: value=a & !b; break;
            case 193: value=a ^ b; break;
            case 225: value=!(a & b); break;
            case 257: value=a & b; break;
            case 289: value=!(a ^ b); break;
            case 417: value=a | !b; break;
            default: value=a | b; break;
            }
            const uint32_t bit=UINT32_C(0x80000000) >> rt;
            r->cr=value ? r->cr | bit : r->cr & ~bit;
            break;
        }
        case 150: /* isync, the exact word only */
            if (!ext || word!=UINT32_C(0x4c00012c)) return GC_UNSUPPORTED;
            break;
        case 528: { /* bcctr and bcctrl: a CTR-decrementing BO is invalid and refused before any change. */
            if (!ext || rb || !(rt & 4u)) return GC_UNSUPPORTED;
            const uint32_t target=m->ctr & ~UINT32_C(3);
            if (branch_condition(m,rt,ra)) next=target;
            if (word & 1u) m->lr=r->pc+4u;
            break;
        }
        case 16:
            if (!family) return GC_UNSUPPORTED;
            if (ext) {
                /* bclr and bclrl: the target is read before LR is written, and LK writes LR taken or not. */
                if (rb) return GC_UNSUPPORTED;
                const uint32_t target=m->lr & ~UINT32_C(3);
                if (branch_condition(m,rt,ra)) next=target;
                if (word & 1u) m->lr=r->pc+4u;
                break;
            }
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
    case 34: {
        /* lbz (ext): zero-extended byte; EA, then access, then the destination. */
        if (!ext) return GC_UNSUPPORTED;
        uint32_t value;
        if (mem_read8(m,base + signed_immediate(word),&value)) return GC_MEMORY_FAULT;
        r->gpr[rt]=value;
        break;
    }
    case 28: {
        /* andi. always records CR0; SO is the copy of XER[SO], which is zero without ext. The unsigned 16-bit
         * immediate clears the high half of the result, so LT cannot occur. */
        if (!family) return GC_UNSUPPORTED;
        const uint32_t result=r->gpr[rt] & (word & UINT32_C(0xffff));
        r->gpr[ra]=result;
        record_cr0(m,result);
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
    case 11: /* cmpi: L=0 and the reserved bit zero. Without ext only CR0. */
        if (word & (ext ? UINT32_C(0x00600000) : UINT32_C(0x03e00000))) return GC_UNSUPPORTED;
        compare_to_cr(m,rt >> 2,r->gpr[ra] ^ UINT32_C(0x80000000),
                      signed_immediate(word) ^ UINT32_C(0x80000000),ext);
        break;
    case 10: /* cmpli */
        if (!family || (word & (ext ? UINT32_C(0x00600000) : UINT32_C(0x03e00000))))
            return GC_UNSUPPORTED;
        compare_to_cr(m,rt >> 2,r->gpr[ra],word & UINT32_C(0xffff),ext);
        break;
    case 18: {
        /* AA (ext only) makes the target absolute. */
        if ((!ext && (word & 2u)) || ((word & 1u) && !family)) return GC_UNSUPPORTED;
        uint32_t displacement = word & UINT32_C(0x03fffffc);
        if (displacement & UINT32_C(0x02000000)) displacement |= UINT32_C(0xfc000000);
        next = ((word & 2u) ? 0u : r->pc) + displacement;
        if (word & 1u) m->lr=r->pc+4u;
        break;
    }
    case 16: {
        if (ext) {
            /* Every BO, with AA and LK. LK writes LR taken or not. */
            if (branch_condition(m,rt,ra)) next=((word & 2u) ? 0u : r->pc) + branch_displacement(word);
            if (word & 1u) m->lr=r->pc+4u;
            break;
        }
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
