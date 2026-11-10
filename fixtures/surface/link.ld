OUTPUT_FORMAT("elf32-powerpc")
OUTPUT_ARCH(powerpc:common)
ENTRY(_start)
PHDRS
{
    text PT_LOAD FLAGS(5);
    input PT_LOAD FLAGS(6);
    surface PT_LOAD FLAGS(6);
    mailbox PT_LOAD FLAGS(6);
}
SECTIONS
{
    . = 0x80003100;
    .text : { KEEP(*(.text.start)) *(.text .text.*) } :text

    . = 0x80004000;
    .input : { KEEP(*(.input)) } :input

    . = 0x80005000;
    .surface (NOLOAD) : { KEEP(*(.surface)) } :surface

    . = 0x80006800;
    .mailbox (NOLOAD) : { KEEP(*(.mailbox)) } :mailbox

    __stack_reservation_start = 0x8000f000;
    __stack_top = 0x80010000;
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
}
ASSERT(SIZEOF(.input) == 16, "palette size")
ASSERT(SIZEOF(.surface) == 6144, "surface size")
ASSERT(SIZEOF(.mailbox) == 4, "completion size")
ASSERT(ADDR(.surface) + SIZEOF(.surface) == ADDR(.mailbox), "surface/mailbox adjacency")
