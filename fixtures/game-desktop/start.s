.section .game.start,"ax",@progbits
.globl _start
.type _start,@function
.balign 4
_start:
    lis 1, 0x8001
    addi 1, 1, -16
    bl game_main
idle:
    b idle
.size _start, .-_start

/* Fill 50 cycles of a 96-frame triangle using the profile's admitted forms.
 * Two equal signed 16-bit channels are packed in each big-endian word. */
.section .game.text,"ax",@progbits
.globl game_make_cue
.type game_make_cue,@function
.balign 4
game_make_cue:
    lis 3, __game_pcm@ha
    addi 3, 3, __game_pcm@l
    li 4, 50
.Lcycle:
    li 5, 0
    li 6, -7680
.Lsample:
    andi. 7, 6, 0xffff
    slwi 8, 7, 16
    or 7, 7, 8
    stw 7, 0(3)
    addi 3, 3, 4
    addi 5, 5, 1
    cmpwi 5, 48
    bgt .Lfall
    addi 6, 6, 320
    b .Lcount
.Lfall:
    addi 6, 6, -320
.Lcount:
    cmpwi 5, 96
    blt .Lsample
    addi 4, 4, -1
    cmpwi 4, 0
    bgt .Lcycle
    blr
.size game_make_cue, .-game_make_cue

/* r3 = current paddle cell, r4 = standard pad buttons. */
.globl game_move_paddle
.type game_move_paddle,@function
.balign 4
game_move_paddle:
    andi. 4, 4, 3
    cmpwi 4, 1
    bne .Lright
    cmpwi 3, 2
    ble .Ldone
    addi 3, 3, -1
    blr
.Lright:
    cmpwi 4, 2
    bne .Ldone
    cmpwi 3, 13
    bge .Ldone
    addi 3, 3, 1
.Ldone:
    blr
.size game_move_paddle, .-game_move_paddle

.globl game_should_start
.type game_should_start,@function
.balign 4
game_should_start:
    cmpwi 3, 0
    beqlr
    cmpwi 4, 0
    bne .Lno_start
    cmpwi 5, 0
    bne .Lno_start
    li 3, 1
    blr
.Lno_start:
    li 3, 0
    blr
.size game_should_start, .-game_should_start
