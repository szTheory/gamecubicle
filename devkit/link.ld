/* Developer kit link script. Original project text.
 * PT_LOAD segments only (the loader refuses any other program header type). Text starts near 0x80003100;
 * read-only data, writable data and zero-fill each get their own segment. The result block is a NOLOAD
 * section at the address of devkit/include/gc_result.h and belongs to no segment. */
ENTRY(_start)
PHDRS {
  text PT_LOAD FLAGS(5);
  rodata PT_LOAD FLAGS(4);
  data PT_LOAD FLAGS(6);
  bss PT_LOAD FLAGS(6);
}
SECTIONS {
  . = 0x80003100;
  .text : { *(.text.start) *(.text .text.*) } :text
  . = ALIGN(4096);
  .rodata : { *(.rodata .rodata.*) *(.srodata .srodata.*) } :rodata
  . = ALIGN(4096);
  .data : { *(.data .data.*) *(.sdata .sdata.*) } :data
  . = ALIGN(4096);
  .bss (NOLOAD) : { *(.bss .bss.*) *(.sbss .sbss.*) *(COMMON) . = ALIGN(16); } :bss
  gc_heap_start = ALIGN(16);
  gc_heap_end = 0x80E00000;
  .gcresult 0x80F00000 (NOLOAD) : { gc_result_block = .; . += 16412; } :NONE
  /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) *(.riscv*) }
}
