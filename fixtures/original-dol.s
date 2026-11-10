# Original project-authored integer entry fixture; no external runtime/assets.
.text 0x80003100
.entry entry
.word 0
entry:
addis r5, r0, 0x8000
ori r5, r5, 0x4000
lwz r3, 0(r5)
addi r4, r0, 0
sum:
add r4, r4, r3
addi r3, r3, -1
cmpwi r3, 0
bne sum
stw r4, 4(r5)
lwz r6, 4(r5)
stw r6, 8(r5)
b idle
addi r7, r0, 99
idle:
b idle
.data 0x80004000
.word 6
.word 0xdeadbeef
.word 0xdeadbeef
.bss 0x80005000 16
