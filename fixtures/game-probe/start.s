.section .game.start,"ax",@progbits
.globl _start
.type _start,@function
.balign 4
_start:
    lis 3, 0xcc00
    li 4, 1
    sth 4, 0x5030(3)
    li 4, 0x1400
    sth 4, 0x5032(3)
    li 4, -32767
    sth 4, 0x5036(3)
    lis 1, 0x8001
    addi 1, 1, -16
    bl game_main
idle:
    b idle
.size _start, .-_start
