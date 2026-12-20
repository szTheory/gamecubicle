OUTPUT_FORMAT("elf32-powerpc")
OUTPUT_ARCH(powerpc:common)
ENTRY(_start)
PHDRS
{
    startup PT_LOAD FLAGS(5);
    text PT_LOAD FLAGS(5);
    rodata PT_LOAD FLAGS(4);
    data PT_LOAD FLAGS(6);
    ram PT_LOAD FLAGS(6);
}
SECTIONS
{
    . = 0x80003100;
    .game.start : { KEEP(*(.game.start)) } :startup
    . = 0x80003800;
    .game.text : { KEEP(*(.game.text)) } :text
    .text : { *(.text .text.*) } :text
    . = ALIGN(32);
    .rodata : { *(.rodata .rodata.*) *(.srodata .srodata.*) } :rodata
    . = ALIGN(32);
    .data : { *(.data .data.*) *(.sdata .sdata.*) } :data
    . = 0x80011000;
    .game.xfb (NOLOAD) :
    {
        KEEP(*(.game.xfb))
        . = 0x80019000;
    } :ram
    .bss (NOLOAD) :
    {
        *(.bss .bss.*)
        *(.sbss .sbss.*)
        *(COMMON)
        . = ALIGN(16);
    } :ram
    gc_heap_start = ALIGN(16);
    gc_heap_end = 0x80E00000;
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.llvm_addrsig*) *(.gnu*) }
}
ASSERT(SIZEOF(.game.start) == 16, "startup size")
ASSERT(ADDR(.text) + SIZEOF(.text) <= 0x80011000, "text extent")
ASSERT(ADDR(.data) + SIZEOF(.data) <= 0x80011000, "data extent")
ASSERT(__game2048_xfb == 0x80011000, "XFB layout")
ASSERT(gc_heap_start >= 0x80019000, "heap start")
