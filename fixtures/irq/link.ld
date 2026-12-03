OUTPUT_FORMAT("elf32-powerpc")
OUTPUT_ARCH(powerpc:common)
ENTRY(_start)
PHDRS
{
    vec_ext PT_LOAD FLAGS(5);
    vec_dec PT_LOAD FLAGS(5);
    isrstate PT_LOAD FLAGS(6);
    isrtab PT_LOAD FLAGS(6);
    text PT_LOAD FLAGS(5);
    input PT_LOAD FLAGS(6);
    mailbox PT_LOAD FLAGS(6);
}
SECTIONS
{
    . = 0x80000500;
    .vec_ext : { KEEP(*(.vec_ext)) } :vec_ext

    . = 0x80000900;
    .vec_dec : { KEEP(*(.vec_dec)) } :vec_dec

    . = 0x80000A00;
    .isr_state (NOLOAD) : { KEEP(*(.isr_state)) } :isrstate

    . = 0x80000B00;
    .isr_tab : { KEEP(*(.isr_tab)) } :isrtab

    /* Declared assembly and compiled C stay two distinct output sections: the probe attributes
     * every counted word by output section name and refuses a product that folds .text.asm into .text. */
    . = 0x80003100;
    .text.asm : { KEEP(*(.text.asm.start)) KEEP(*(.text.asm .text.asm.*)) } :text
    .text : { *(.text .text.*) } :text

    . = 0x80004000;
    .input : { KEEP(*(.input)) } :input

    . = 0x80008000;
    .mailbox (NOLOAD) : { KEEP(*(.mailbox)) } :mailbox

    __stack_reservation_start = 0x8000f000;
    __stack_top = 0x80010000;
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
}
ASSERT(ADDR(.vec_ext) == 0x80000500 && SIZEOF(.vec_ext) == 4, "external vector start and size")
ASSERT(ADDR(.vec_dec) == 0x80000900 && SIZEOF(.vec_dec) == 4, "decrementer vector start and size")
ASSERT(ADDR(.vec_ext) + SIZEOF(.vec_ext) <= ADDR(.vec_dec), "vectors do not overlap")
ASSERT(ADDR(.vec_dec) + SIZEOF(.vec_dec) <= ADDR(.isr_state), "vector below state words")
ASSERT(SIZEOF(.isr_state) == 32, "isr state size")
ASSERT(ADDR(.isr_state) + SIZEOF(.isr_state) <= ADDR(.isr_tab), "state below table")
ASSERT(SIZEOF(.isr_tab) == 256, "isr table size")
ASSERT(ADDR(.isr_tab) + SIZEOF(.isr_tab) <= ADDR(.text.asm), "table below code")
ASSERT(ADDR(.text.asm) == 0x80003100, "declared assembly at text base")
ASSERT(SIZEOF(.text.asm) > 0, "declared assembly output section is nonempty")
ASSERT(ADDR(.text.asm) + SIZEOF(.text.asm) <= ADDR(.text), "declared assembly below compiled text")
ASSERT(SIZEOF(.text) > 0, "compiled text is nonempty")
ASSERT(ADDR(.text) + SIZEOF(.text) <= ADDR(.input), "text below input")
ASSERT(SIZEOF(.input) == 260, "input size")
ASSERT(SIZEOF(.mailbox) == 112, "mailbox size")
ASSERT(ADDR(.mailbox) + SIZEOF(.mailbox) <= __stack_reservation_start, "mailbox below stack")
