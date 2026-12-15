# Developer kit

A small kit for building integer C programs and running them on the homebrew CPU profile with one command. It is
for local use; no license is selected. It is not an SDK, and nothing here is verified against hardware.

## Build and run

Three commands from the repository root:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build --target gcrun
python3 -I tools/devkit_build.py compile devkit/examples/sum.c devkit/libc.c --out build/sum.elf --dol build/sum.dol
build/gcrun build/sum.elf
```

`compile` links your sources with the kit start file (`devkit/start.s`), the link script (`devkit/link.ld`) and the
shim headers in `devkit/include`, then scans the result and refuses to write it if the scan fails. `--opt O2`
(default) or `--opt Os` selects the optimization level. `--dol FILE` also writes the converted DOL. `gcrun` runs an
ELF or DOL in bounded slices (`--max-instructions N`, 1 to 1000000000, default 200000000).

## Report and exit codes

`gcrun` prints one `key=value` per line, in this order: `format` (`gcrun-1`), `outcome`, `stop`, `pc`,
`refused_word`, `retired`, `xer`, `result_status`, `result_check0` to `result_check3`, `log_length`, `log_hex`.

| Exit | Outcome | Meaning |
| ---- | ------- | ------- |
| 0 | completed | the program wrote the completion magic with status 0 |
| 13 | guest_failed | completed with a nonzero status |
| 10 | refused | the machine met an instruction it refuses; `pc` and `refused_word` name it |
| 11 | faulted | a fetch or memory fault; `pc` names it |
| 12 | bound_exceeded | the bound ran out before completion |
| 2 | usage | bad arguments |
| 3 | load_rejected | the loader or the file refused the content; the report names the status |

Completion is the magic word in the result block, never a stop code. `retired` counts retired instructions in model
time; it is not a hardware cycle count.

## Result block

The program reports through a block of plain guest RAM at `0x80F00000` (`devkit/include/gc_result.h`): magic
`0x47435231` at +0 (written last), status at +4 (`main`'s return value in the kit start file), four check words at
+8, a log length at +24 and a 16384 byte log at +28 (`gc_log` appends text). The header, the link script, the start
file and the runner must agree on this address and magic; `tests/devkit_controls.py` compares them and fails on any
drift.

## Opcode scan and DOL converter

`tools/devkit_scan.py scan FILE.elf` reads only the executable program segments and refuses any word whose opcode
(and, for opcodes 19 and 31, extended opcode, and the SPR number for `mfspr` and `mtspr`) is not an admitted form of
the profile, naming the word and its address. Floating point, paired-single, string, `lwarx`/`stwcx.`, `eciwx`,
privileged and unlisted words are refused. Read-only data lives in its own non-executable segment so it is not read
as code.

`tools/devkit_dol.py convert FILE.elf --out FILE.dol` is deliberately narrow: loadable segments become at most 7 text
and 11 data sections (18 DOL sections), contiguous zero-filled tails merge into one BSS range (the merge is
reported), and it refuses overlapping segments, segments outside `0x80000000` to `0x817FFFFF`, sizes over the caps,
non-contiguous tails and an entry point outside the executable bytes. A converted DOL runs to the same report as its
ELF.

## Stated limits

- Integer only: no floating point and no paired-single code.
- No libc beyond the shim subset (`memcpy`, `memmove`, `memset`, `memcmp`, `strlen`, `strcpy`, `strcmp`, a bump
  `malloc` with a no-op `free`, and `gc_log`).
- No 64-bit division.
- `-O2` or `-Os` only; `-O0` and other levels are refused by the recipe.
- 24 MiB mapped guest memory.
- 18 DOL sections (7 text, 11 data) plus one BSS range.
- 32 ELF program headers at most; only `PT_LOAD` segments (note, TLS and null headers are ignored).
- Big endian PowerPC ELF32 only.
- No interrupts or devices are needed or provided.
- Time is model time, not cycles.
- Hardware behavior is unverified.
- No SDK or libogc compatibility is claimed.
- It works with the pinned Zig producer only; other LLVM builds are untested.
- Local use only; no license is selected.
