# Final compiler-call/stack planning probe

Executed2026-11-10 with the pinned authenticated Zig0.17.1 archive, clean isolated
global/local caches and original inputs below. Two clean-cache links matched.
This is producer/instruction-selection evidence; the five new CPU forms have not
yet been implemented or qualified in production. Source inspection predicts that
the current core refuses the first mflr; Task 1 must execute that negative control.
Independent source arithmetic, not the emitted words, defines semantics.

## Frozen candidate inputs

`start.s`:

```asm
.section .text.start,"ax",@progbits
.globl _start
.type _start,@function
_start:
    lis 1,0x8001
    ori 1,1,0x0000
    bl compiled_caller
    lis 4,compiled_mailbox@ha
    stw 3,compiled_mailbox@l(4)
.globl compiled_idle
compiled_idle:
    b compiled_idle
.size _start,.-_start
```

`caller.c`:

```c
volatile unsigned int compiled_input = 6;
volatile unsigned int compiled_mailbox;
extern unsigned int compiled_callee(unsigned int value);
__attribute__((noinline)) unsigned int compiled_caller(void) {
    volatile unsigned int frame = compiled_input;
    return compiled_callee(frame) + 11u;
}
```

`callee.c`:

```c
__attribute__((noinline)) unsigned int compiled_callee(unsigned int value) {
    volatile unsigned int frame = value + 5u;
    return frame + 7u;
}
```

`link.ld`:

```ld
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
```

Exact hashes in order start.s/caller.c/callee.c/link.ld:

- `65ec9d8925324620c8334f26215876b3bff4e38ee98b6f647f3bb5eead1e0bf1`
- `17c8b162aee3d5c4e3bdb4cc9df8953b1c78ffdd19ac9a90f272f6237da9b009`
- `d7bab0688fa1838c01c45ad3fbd821a3757a725e289e78f9f1d8f05a8f367b1e`
- `356ba13d7eecadfe31b9136cfb4f294a1488155588db51b61583cb95a75d6041`

Recipe: executable `zig`, arguments `cc -target powerpc-freestanding -mcpu=750
-mno-altivec -O2 -g0 -ffreestanding -fno-builtin -fno-stack-protector
-fno-unwind-tables -fno-asynchronous-unwind-tables -fno-pic -fno-pie
-fomit-frame-pointer -fno-lto -fno-optimize-sibling-calls -nostdlib
-Wl,-T,link.ld -Wl,--build-id=none -Wl,--no-undefined -Wl,-z,max-page-size=4
-o fixture.elf start.s caller.c callee.c`. Resolve paths inside an isolated build
directory; global/local Zig caches live there. The combined assembler/link driver
warned that some frontend-only flags were unused on assembly input; C assembly
output confirms the actual no-tail-call path. Supplemental `-S` on each C source
with the same C flags confirmed instructions. No objdump claim is made.

## Actual linked product

796 bytes; SHA-256 `0007a716e9a126c116d30835f262d93c4c2f4886f324dfe483d97b4cc40e53a1`.
ELF32 MSB ET_EXEC/EM_PPC/version1, System V identity, entry0x80003100, e_flags0.

| PT_LOAD | File offset | Vaddr=Paddr | Filesz | Memsz | Flags | Align |
|---|---|---|---|---|---|---|
| Text | 116 | 0x80003100 | 104 | 104 | 5 | 4 |
| Data/BSS | 220 | 0x80004000 | 4 | 8 | 6 | 4 |

Named symbols: `_start`0x80003100 size24; `compiled_idle`0x80003114;
`compiled_caller`0x80003118 size52; `compiled_callee`0x8000314c size28;
`compiled_input`0x80004000 size4; `compiled_mailbox`0x80004004 size4.
Only null symbol plus original caller.c/callee.c FILE metadata accompany these.
No undefined non-null symbol, helper, library, CRT, dynamic/interpreter or
relocation input was present. Section records and exact symbol attributes must
be frozen and independently checked during admission.

Text words, address order from0x80003100:

```text
3c208001 60210000 48000011 3c808000 90644004 48000000
7c0802a6 9421fff0 90010014 3c608000 80634000 9061000c
8061000c 48000019 3863000b 80010014 38210010 7c0803a6
4e800020 9421fff0 38630005 9061000c 8061000c 38630007
38210010 4e800020
```

New forms are only relative bl, canonical blr, mflr/mtlr SPR8 Rc0, and stwu.
Existing forms cover everything else. No CTR, OR/mr, floating point, small-data
anchor, hidden runtime or general EABI behavior is required by this product.

## Independent semantic and stack dispositions

Source expression uses unsigned32 arithmetic: x+5+7+11. Literal6→29 and17→40.
Expected first mailbox store is retirement25, PC0x80003114 afterward; budget24
ends before the store. These instruction counts/PCs are separately reviewed
path expectations, not hardware-cycle claims. Both compiled functions have
16-byte frames; default caller frame contains6 and callee frame11. Initial
SP0x80010000 restores on return. Lowest SP0x8000ffe0; caller backchain at
0x8000fff0 stores0x80010000, callee backchain0x8000ffe0 stores0x8000fff0;
caller local0x8000fffc stores6, callee local0x8000ffec stores11. Saved caller LR
is0x8000310c at0x80010004; inner call LR is0x80003138, final LR0x8000310c.
Reserve [0x8000f000,0x80010010) including the positive linkage slot above SP;
it does not overlap text/data/mailbox. No stack guard device is implied.

The public inspector exposes only LR in a separate structure. Initial/reset LR0;
synthetic new forms remain refused. stwu validates before writing memory/RA and
uses old operands when RS=RA. LR-target low bits are masked by the canonical
return. Invalid forms/faults cannot partially update the failing instruction.

The probe's ELF identity and clean replay are executed evidence. Native semantic,
instruction-edge, sanitizer and package claims remain implementation work.
