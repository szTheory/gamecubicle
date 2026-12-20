# Project-original direct entry and shared external ISR. Interrupts are enabled only
# after audio_main returns. The waiting code uses CTR; the handler leaves it alone.
# Mailbox at 0x80000a00: completion (1 success / 2 timeout), AI count, AID count,
# handoffs after the initial pair, completed PCM frames, then at +0x20 64 TBL words.
# All register values and observable behavior refer to the project's selected model.
.section .audio.vector,"ax",@progbits
.p2align 2
.globl audio_vector
.type audio_vector,@function
audio_vector:
    b audio_isr
.size audio_vector, .-audio_vector

.section .audio.start,"ax",@progbits
.p2align 2
.globl _start
.type _start,@function
_start:
    lis 1, 0x8001
    addi 1, 1, -4096
    bl audio_main
    lis 3, 0x0100
    mtctr 3
    li 3, 0
    ori 3, 3, 0x8000
    mtmsr 3
.Lwait:
    bdnz .Lwait
    # The 16,777,216-instruction guard exceeds the 13,811,712-instruction tape.
    # Preserve completion if the final IRQ ran before the guard expired.
    li 3, 0
    mtmsr 3
    lwz 4, 0x0a00(0)
    cmpwi 4, 0
    bne .Lpark
    li 4, 2
    stw 4, 0x0a00(0)
    lis 5, 0xcc00
    sth 3, 0x5036(5)
    stw 3, 0x3004(5)
.Lpark:
    b .Lpark
.size _start, .-_start

.section .audio.isr,"ax",@progbits
.p2align 2
.globl audio_isr
.type audio_isr,@function
audio_isr:
    # Snapshot TBL at a fixed offset from entry before conditional work.
    mftb 9
    lis 5, 0xcc00
    lwz 6, 0x3000(5)
    andi. 7, 6, 0x20
    beq .Laid
    lwz 7, 0x0a04(0)
    addi 7, 7, 1
    stw 7, 0x0a04(0)
    li 7, 0x0b
    stw 7, 0x6c00(5)       # AI W1C, PSTAT and fast counter retained, mask cleared.
.Laid:
    andi. 7, 6, 0x40
    beq .Lreturn
    lwz 8, 0x0a08(0)
    slwi 7, 8, 2
    stw 9, 0x0a20(7)
    addi 8, 8, 1
    stw 8, 0x0a08(0)
    li 7, 0x1c              # DSP halt, AID mask, AID W1C.
    sth 7, 0x500a(5)
    cmpwi 8, 64
    beq .Ldone
    cmpwi 8, 63             # Final buffer already latched; no buffer 64.
    beq .Lreturn
    addi 7, 8, 1
    slwi 7, 7, 8
    sth 7, 0x5032(5)        # Program the buffer after the newly latched buffer.
    stw 8, 0x0a0c(0)        # 62 ISR-owned handoffs program buffers 2..63.
    b .Lreturn
.Ldone:
    li 7, 0
    sth 7, 0x5036(5)
    stw 7, 0x3004(5)
    li 7, 4096
    stw 7, 0x0a10(0)
    li 7, 1
    stw 7, 0x0a00(0)
.Lreturn:
    rfi
.size audio_isr, .-audio_isr
