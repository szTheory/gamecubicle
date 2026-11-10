ENTRY(_start)
PHDRS { text PT_LOAD FLAGS(5); data PT_LOAD FLAGS(6); }
SECTIONS {
  . = 0x80003100;
  .text : { *(.text.start) *(.text .text.*) } :text
  . = 0x80004000;
  .data : { *(.data .data.*) *(.sdata .sdata.*) } :data
  .bss (NOLOAD) : { *(.bss .bss.*) *(COMMON) *(.sbss .sbss.*) } :data
  /DISCARD/ : { *(.comment) *(.note.GNU-stack) *(.eh_frame*) }
}
