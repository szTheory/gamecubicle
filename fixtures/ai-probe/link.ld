/* Original freestanding layout. Each role exactly covers its own executable load.
 * Direct-entry RAM starts zero. Mailbox occupies 0x80000a00..0x80000b1f,
 * stack grows down from 0x8000f000, tape occupies 0x80010000..0x80013fff. */
OUTPUT_FORMAT("elf32-powerpc")
OUTPUT_ARCH(powerpc:common)
ENTRY(_start)
PHDRS {
    vector PT_LOAD FLAGS(5);
    start PT_LOAD FLAGS(5);
    isr PT_LOAD FLAGS(5);
    main PT_LOAD FLAGS(5);
    fill PT_LOAD FLAGS(5);
}
SECTIONS {
    .vector 0x80000500 : { KEEP(*(.audio.vector)) } :vector
    .start  0x80003100 : { KEEP(*(.audio.start)) } :start
    .isr    0x80003200 : { KEEP(*(.audio.isr)) } :isr
    .main   0x80003800 : { KEEP(*(.audio.main)) } :main
    .fill   0x80004000 : { KEEP(*(.audio.fill)) } :fill
    /* Every callable symbol belongs to one of the five explicit role sections.
     * Assembler default .text inputs are empty; references to discarded helpers fail linkage. */
    /DISCARD/ : { *(.text) *(.comment) *(.note*) *(.eh_frame*) *(.llvm_addrsig) }
}
ASSERT(SIZEOF(.vector) == 4, "one external vector branch")
ASSERT(SIZEOF(.start) > 0 && SIZEOF(.start) <= 0x100, "bounded startup")
ASSERT(SIZEOF(.isr) > 0 && SIZEOF(.isr) <= 0x600, "bounded ISR")
ASSERT(SIZEOF(.main) > 0 && SIZEOF(.main) <= 0x800, "bounded setup")
ASSERT(SIZEOF(.fill) > 0 && SIZEOF(.fill) <= 0x1000, "bounded generator")
