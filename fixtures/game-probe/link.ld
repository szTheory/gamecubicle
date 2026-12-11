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
        __game_xfb_end = .;
        . = 0x80011400;
        KEEP(*(.game.pcm))
        __game_pcm_end = .;
        . = 0x80011500;
        KEEP(*(.game.mailbox))
        __game_mailbox_end = .;
    } :ram

    __stack_reservation_start = 0x8000f000;
    __stack_top = 0x80010000;

    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.llvm_addrsig*) }
}
ASSERT(ADDR(.game.start) == 0x80003100, "startup address")
ASSERT(SIZEOF(.game.start) == 44, "startup size")
ASSERT(ADDR(.game.text) == 0x80003800, "game text address")
ASSERT(SIZEOF(.game.text) > 0 && ADDR(.game.text) + SIZEOF(.game.text) <= 0x8000b000,
       "game text extent")
ASSERT(ADDR(.game.ram) == 0x80011000 && SIZEOF(.game.ram) == 0x528, "game RAM extent")
ASSERT(__game_xfb == 0x80011000 && __game_xfb_end - __game_xfb == 768, "XFB layout")
ASSERT(__game_pcm == 0x80011400 && __game_pcm_end - __game_pcm == 32, "PCM layout")
ASSERT(__game_mailbox == 0x80011500 && __game_mailbox_end - __game_mailbox == 40, "mailbox layout")
ASSERT(ADDR(.game.start) + SIZEOF(.game.start) <= ADDR(.game.text), "startup/text overlap")
ASSERT(ADDR(.game.text) + SIZEOF(.game.text) <= 0x8000b000, "text limit")
