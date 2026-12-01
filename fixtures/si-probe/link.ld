OUTPUT_FORMAT("elf32-powerpc")
OUTPUT_ARCH(powerpc:common)
ENTRY(_start)
PHDRS
{
    text PT_LOAD FLAGS(5);
    input PT_LOAD FLAGS(6);
    mailbox PT_LOAD FLAGS(6);
}
SECTIONS
{
    . = 0x80003100;
    .text : { KEEP(*(.text.start)) *(.text .text.*) } :text

    . = 0x80004000;
    .input : { KEEP(*(.input)) } :input

    . = 0x80008000;
    .mailbox (NOLOAD) : { KEEP(*(.mailbox)) } :mailbox

    __stack_reservation_start = 0x8000f000;
    __stack_top = 0x80010000;
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
}
ASSERT(ADDR(.text) + SIZEOF(.text) <= ADDR(.input), "text below input")
ASSERT(SIZEOF(.input) == 260, "input size")
ASSERT(SIZEOF(.mailbox) == 80, "mailbox size")
ASSERT(ADDR(.mailbox) + SIZEOF(.mailbox) <= __stack_reservation_start, "mailbox below stack")
