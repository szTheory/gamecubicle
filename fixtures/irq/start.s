# Startup, vectors and privileged helpers of the draft interrupt guest (probe input; project-defined,
# spec-derived, hardware-unverified). Every privileged or barrier form lives in this file and nowhere
# in the C source.
#
# Declared privileged semantic forms (three, against a cap of four):
#   mtmsr           (irq_enable: one store of a constant MSR with the external-interrupt enable set)
#   rfi             (the two handlers' return)
#   mtspr SPR 22    (irq_arm_dec: write the decrementer)
# No SRR access, no SPRG, no mfspr of DEC, no mfmsr, no mfcr and no mtcrf: the handlers are
# branch-free, use no compare, and touch neither CR, LR nor CTR.
#
# The two handlers save and restore only r11 and r12 through two fixed low-memory words and use rA = 0
# displacement forms for every access of the state block. Entry runs with address translation off, so
# those accesses are the physical alias of the cached addresses 0x80000A00.. (hardware-unverified).
#
# State block (cached 0x80000A00, physical 0x00000A00):
#   +0x00 saved r11   +0x04 saved r12   +0x08 VI count      +0x0C SI count
#   +0x10 DEC count   +0x14 spurious    +0x18 frame word    +0x1C external entries
# Flip table (cached 0x80000B00): sixteen sets of four words (256 bytes) indexed by the frame word, set j at
# +0x10*j; sets 1, 3, 5 and 7 show buffer B, every other set shows buffer A. Each word carries one VI
# base-register half in the low 16 bits (top high, top low, bottom high, bottom low).

.section .vec_ext,"ax",@progbits
    b isr_ext

.section .vec_dec,"ax",@progbits
    b isr_dec

.section .isr_state,"aw",@nobits
    .space 32

.section .isr_tab,"a",@progbits
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00001008, 0x00000000, 0x00001008, 0x00000028
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00001008, 0x00000000, 0x00001008, 0x00000028
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00001008, 0x00000000, 0x00001008, 0x00000028
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00001008, 0x00000000, 0x00001008, 0x00000028
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500
    .long 0x00000010, 0x00000000, 0x00000010, 0x00000500

.section .text.asm.start,"ax",@progbits
.globl _start
.type _start,@function
_start:
    lis 1, 0x8001
    ori 1, 1, 0
    bl irq_main
idle:
    b idle
.size _start, .-_start

.section .text.asm.help,"ax",@progbits
.globl irq_enable
.type irq_enable,@function
irq_enable:
    li 3, 0
    ori 3, 3, 0x8000
    mtmsr 3
    blr
.size irq_enable, .-irq_enable

.globl irq_arm_dec
.type irq_arm_dec,@function
irq_arm_dec:
    mtspr 22, 3
    blr
.size irq_arm_dec, .-irq_arm_dec

.globl io_barrier
.type io_barrier,@function
io_barrier:
    eieio
    blr
.size io_barrier, .-io_barrier

.globl mem_sync
.type mem_sync,@function
mem_sync:
    sync
    blr
.size mem_sync, .-mem_sync

.section .text.asm.isr,"ax",@progbits
# External interrupt (vector 0x500). PI cause 0xCC003000, PI mask 0xCC003004, VI at 0xCC002000.
isr_ext:
    stw 11, 0x0A00(0)
    stw 12, 0x0A04(0)
    # external entries
    lwz 11, 0x0A1C(0)
    addi 11, 11, 1
    stw 11, 0x0A1C(0)
    # VI count: PI cause bit 8
    lis 11, 0xCC00
    lwz 12, 0x3000(11)
    rlwinm 12, 12, 24, 31, 31
    lwz 11, 0x0A08(0)
    add 11, 11, 12
    stw 11, 0x0A08(0)
    # SI count: PI cause bit 3
    lis 11, 0xCC00
    lwz 12, 0x3000(11)
    rlwinm 12, 12, 29, 31, 31
    lwz 11, 0x0A0C(0)
    add 11, 11, 12
    stw 11, 0x0A0C(0)
    # spurious entry: 1 - (VI bit or SI bit)
    lis 11, 0xCC00
    lwz 12, 0x3000(11)
    rlwinm 11, 12, 24, 31, 31
    rlwinm 12, 12, 29, 31, 31
    or 11, 11, 12
    li 12, 1
    subf 11, 11, 12
    lwz 12, 0x0A14(0)
    add 11, 11, 12
    stw 11, 0x0A14(0)
    # frame word: add the DI0 interrupt status (bit 15 of the high half), read before the acknowledgement
    lis 11, 0xCC00
    lhz 12, 0x2030(11)
    rlwinm 12, 12, 17, 31, 31
    lwz 11, 0x0A18(0)
    add 11, 11, 12
    stw 11, 0x0A18(0)
    # flip: write the four base-register halves of the buffer selected by the frame word (table index = frame word x 16)
    lwz 12, 0x0A18(0)
    rlwinm 11, 12, 4, 24, 27
    lwz 12, 0x0B00(11)
    lis 11, 0xCC00
    sth 12, 0x201C(11)
    lwz 12, 0x0A18(0)
    rlwinm 11, 12, 4, 24, 27
    lwz 12, 0x0B04(11)
    lis 11, 0xCC00
    sth 12, 0x201E(11)
    lwz 12, 0x0A18(0)
    rlwinm 11, 12, 4, 24, 27
    lwz 12, 0x0B08(11)
    lis 11, 0xCC00
    sth 12, 0x2024(11)
    lwz 12, 0x0A18(0)
    rlwinm 11, 12, 4, 24, 27
    lwz 12, 0x0B0C(11)
    lis 11, 0xCC00
    sth 12, 0x2026(11)
    # VI acknowledgement: exact constants, the guest-programmed enable and target bits, interrupt bit clear
    li 12, 0x1001
    sth 12, 0x2030(11)
    li 12, 0x1107
    sth 12, 0x2034(11)
    li 12, 0
    sth 12, 0x2038(11)
    sth 12, 0x203C(11)
    # SI acknowledgement: constant PI mask with the SI source bit (0x8) cleared, VI bit (0x100) kept
    li 12, 0x0100
    stw 12, 0x3004(11)
    eieio
    lwz 11, 0x0A00(0)
    lwz 12, 0x0A04(0)
    rfi

.section .text.asm.dec,"ax",@progbits
# Decrementer interrupt (vector 0x900): count it, set mailbox word 1 (timeout), re-arm nothing.
isr_dec:
    stw 11, 0x0A00(0)
    stw 12, 0x0A04(0)
    lis 11, 0x8001
    li 12, 1
    stw 12, -0x7FFC(11)
    lwz 11, 0x0A10(0)
    addi 11, 11, 1
    stw 11, 0x0A10(0)
    lwz 11, 0x0A00(0)
    lwz 12, 0x0A04(0)
    rfi
