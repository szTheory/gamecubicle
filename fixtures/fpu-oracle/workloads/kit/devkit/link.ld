/* Workload platform layer link script. Original project text.
 * PT_LOAD segments only. The frozen devkit/link.ld is unchanged; this copy adds the constructor
 * bounds around KEEP(*(.init_array)) and KEEP(*(.init_array.*)) inside the data segment so the
 * start file can call every registration initializer before main. */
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
  .data : {
    . = ALIGN(4);
    __init_array_start = .;
    KEEP(*(.init_array))
    KEEP(*(.init_array.*))
    __init_array_end = .;
    *(.data .data.*) *(.sdata .sdata.*)
  } :data
  . = ALIGN(4096);
  .bss (NOLOAD) : { *(.bss .bss.*) *(.sbss .sbss.*) *(COMMON) . = ALIGN(16); } :bss
  gc_heap_start = ALIGN(16);
  gc_heap_end = 0x80E00000;
  .gcresult 0x80F00000 (NOLOAD) : { gc_result_block = .; . += 16412; } :NONE
  /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) *(.riscv*) }
}
