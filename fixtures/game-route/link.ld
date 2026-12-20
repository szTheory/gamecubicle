OUTPUT_FORMAT("elf32-powerpc")
OUTPUT_ARCH(powerpc:common)
ENTRY(_start)
PHDRS
{
    startup PT_LOAD FLAGS(5);
    text PT_LOAD FLAGS(5);
    ram PT_LOAD FLAGS(6);
}
SECTIONS
{
    . = 0x80003100;
    .game.start : { KEEP(*(.game.start)) } :startup
    . = 0x80003800;
    .game.text : { KEEP(*(.game.text)) } :text
    . = 0x80011000;
    .game.ram (NOLOAD) :
    {
        KEEP(*(.game.xfb))
        . = 0x80011400;
        KEEP(*(.game.mailbox))
    } :ram
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.llvm_addrsig*) }
}
ASSERT(SIZEOF(.game.start) == 16, "startup size")
ASSERT(ADDR(.game.text) + SIZEOF(.game.text) <= 0x8000b000, "text extent")
ASSERT(__route_xfb == 0x80011000, "XFB layout")
ASSERT(__route_mailbox == 0x80011400 && SIZEOF(.game.ram) == 0x414, "mailbox layout")
