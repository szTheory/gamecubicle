OUTPUT_FORMAT("elf32-powerpc")
OUTPUT_ARCH(powerpc:common)
ENTRY(_start)
PHDRS
{
    text PT_LOAD FLAGS(5);
    input PT_LOAD FLAGS(6);
    mailbox PT_LOAD FLAGS(6);
    xfb_a PT_LOAD FLAGS(6);
    xfb_b PT_LOAD FLAGS(6);
}
SECTIONS
{
    . = 0x80003100;
    .text : { KEEP(*(.text.start)) *(.text .text.*) } :text

    . = 0x80004000;
    .input : { KEEP(*(.input)) } :input

    . = 0x80008000;
    .mailbox (NOLOAD) : { KEEP(*(.mailbox)) } :mailbox

    . = 0x80100000;
    .xfb_a (NOLOAD) : { KEEP(*(.xfb_a)) } :xfb_a

    . = 0x81000000;
    .xfb_b (NOLOAD) : { KEEP(*(.xfb_b)) } :xfb_b

    __stack_reservation_start = 0x8000f000;
    __stack_top = 0x80010000;
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
}
ASSERT(ADDR(.text) + SIZEOF(.text) <= ADDR(.input), "text below input")
ASSERT(SIZEOF(.input) == 128, "palette size")
ASSERT(SIZEOF(.mailbox) == 32, "mailbox size")
ASSERT(ADDR(.mailbox) + SIZEOF(.mailbox) <= __stack_reservation_start, "mailbox below stack")
ASSERT(ADDR(.xfb_a) == 0x80100000, "xfb a address")
ASSERT(ADDR(.xfb_b) == 0x81000000, "xfb b address")
ASSERT(SIZEOF(.xfb_a) == 614400, "xfb a size")
ASSERT(SIZEOF(.xfb_b) == 614400, "xfb b size")
ASSERT(ADDR(.xfb_b) + SIZEOF(.xfb_b) <= 0x81800000, "xfb b inside the 24 MiB RAM")
