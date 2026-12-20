# Project-original existing-form alternative. start.s supplies the same vector,
# bounded wait and dual-source ISR. The startup caller gives audio_main its LR.
.section .audio.main,"ax",@progbits
.p2align 2
.globl audio_main
.type audio_main,@function
audio_main:
    mflr 10
    bl audio_fill
    mtlr 10
    lis 5, 0xcc00
    li 6, 0x60
    stw 6, 0x3004(5)
    li 6, 0
    ori 6, 6, 0xffff
    stw 6, 0x6c04(5)
    li 6, 2048
    stw 6, 0x6c0c(5)
    li 6, 0x27
    stw 6, 0x6c00(5)
    li 6, 0x14
    sth 6, 0x500a(5)
    li 6, 1
    sth 6, 0x5030(5)
    li 6, 0
    sth 6, 0x5032(5)
    ori 6, 6, 0x8008
    sth 6, 0x5036(5)
    li 6, 256
    sth 6, 0x5032(5)
    blr
.size audio_main, .-audio_main

.section .audio.fill,"ax",@progbits
.p2align 2
.globl audio_fill
.type audio_fill,@function
audio_fill:
    lis 4, 0x8001
    li 3, 0
    li 5, 4096
    mtctr 5
.Lframe:
    # Pack lane 0 (left): n[7:0] followed by n[15:8].
    rlwinm 5, 3, 24, 0, 7
    rlwimi 5, 3, 8, 8, 15
    # Lane 1 (right): square magnitude/sign, then n[7:0].
    ori 5, 5, 0x4000
    rlwimi 5, 3, 9, 16, 16
    rlwimi 5, 3, 0, 24, 31
    stw 5, 0(4)
    addi 4, 4, 4
    addi 3, 3, 1
    bdnz .Lframe
    blr
.size audio_fill, .-audio_fill
