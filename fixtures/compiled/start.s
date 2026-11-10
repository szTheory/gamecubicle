.section .text.start,"ax",@progbits
.globl _start
.type _start,@function
_start:
    lis 1,0x8001
    ori 1,1,0x0000
    bl compiled_caller
    lis 4,compiled_mailbox@ha
    stw 3,compiled_mailbox@l(4)
.globl compiled_idle
compiled_idle:
    b compiled_idle
.size _start,.-_start
