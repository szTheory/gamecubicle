.section .game.start,"ax",@progbits
.globl _start
.type _start,@function
.balign 4
_start:
    lis 1, 0x8001
    addi 1, 1, -16
    bl route_main
.Lidle:
    b .Lidle
.size _start, .-_start
