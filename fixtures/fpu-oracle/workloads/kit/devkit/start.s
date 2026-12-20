# Workload platform layer start file. Original project text.
# Mirrors devkit/start.s, but runs the C constructors before main so the Handmade Test
# registrations (__attribute__((constructor))) have run before the harness reads the categories.
# The result block address and magic mirror devkit/include/gc_result.h.
.section .text.start,"ax",@progbits
.globl _start
.type _start,@function
_start:
    lis 1,0x8100          # stack top 0x81000000 inside 24 MiB of RAM
    li 0,0
    stwu 0,-16(1)         # empty first frame
    bl gc_run_ctors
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
