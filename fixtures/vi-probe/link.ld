OUTPUT_FORMAT("elf32-powerpc")
OUTPUT_ARCH(powerpc:common)
ENTRY(_start)
PHDRS
{
    text PT_LOAD FLAGS(5);
    input PT_LOAD FLAGS(6);
    xfb PT_LOAD FLAGS(6);
    mailbox PT_LOAD FLAGS(6);
}
SECTIONS
{
    . = 0x80003100;
    .text : { KEEP(*(.text.start)) *(.text .text.*) } :text

    . = 0x80004000;
    .input : { KEEP(*(.input)) *(.rodata .rodata.*) } :input

    . = 0x80005000;
    .xfb (NOLOAD) : { KEEP(*(.xfb)) } :xfb

    . = 0x80008000;
    .mailbox (NOLOAD) : { KEEP(*(.mailbox)) } :mailbox

    __stack_reservation_start = 0x8000f000;
    __stack_top = 0x80010000;
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
}
ASSERT(SIZEOF(.input) >= 32, "input holds the palette")
ASSERT(SIZEOF(.input) <= 2048, "input size")
ASSERT(SIZEOF(.xfb) == 12288, "xfb size")
ASSERT(SIZEOF(.mailbox) == 12, "mailbox size")
ASSERT(ADDR(.xfb) + SIZEOF(.xfb) == ADDR(.mailbox), "xfb/mailbox adjacency")
ASSERT(ADDR(.mailbox) + SIZEOF(.mailbox) <= __stack_reservation_start, "mailbox below stack")
