.section .text.start,"ax",@progbits
.globl _start
.type _start,@function
_start:
    lis 1, 0x8001
    ori 1, 1, 0
    bl compiled_main
idle:
    b idle
.size _start, .-_start
