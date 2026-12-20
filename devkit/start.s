# Developer kit start file. Original project text.
# Sets the stack, calls main, reports main's return value as the status, then stores the completion magic last
# so a reader that sees the magic also sees the status. The result block address and magic mirror
# devkit/include/gc_result.h (GC_RESULT_ADDRESS 0x80F00000, GC_RESULT_MAGIC 0x47435231).
.section .text.start,"ax",@progbits
.globl _start
.type _start,@function
_start:
    lis 1,0x8100          # stack top 0x81000000 inside 24 MiB of RAM
    li 0,0
    stwu 0,-16(1)         # empty first frame
    bl main
    lis 4,0x80F0          # result block
    stw 3,4(4)            # status = main's return value
    lis 5,0x4743
    ori 5,5,0x5231
    stw 5,0(4)            # magic last
.globl gc_idle
gc_idle:
    b gc_idle
.size _start,.-_start
