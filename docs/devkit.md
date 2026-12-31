# Developer kit

A small kit for building integer C programs and running them on the homebrew CPU profile with one command. The
repository, the kit included, is under Apache-2.0 (see [LICENSE](../LICENSE)). It is not an SDK, and nothing here is
verified against hardware.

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

The 2048 platform layer is a playable guest built the same way: it uses the kit's producer and `libc.c`, but
supplies its own link script, renderer and random-number generator. It is a guest, not a kit example, and the
kit does not claim that its own examples exercise the same path.

## Video, pad and time

`devkit/platform.c` with `devkit/include/gc_platform.h` is a small platform layer: a 320x240 colour picture from two
buffers, the buttons and main stick of one pad and the time base. Add `devkit/platform.c` to the sources of `compile`.
`devkit/examples/frames.c` is its example, 14 frames that read the pad:

```sh
python3 -I tools/devkit_build.py compile devkit/examples/frames.c devkit/platform.c devkit/libc.c --out build/frames.elf --dol build/frames.dol
build/gcrun build/frames.elf
```

`gcrun` attaches no pad and shows no picture; it only reports that the program completed.

| Call | What it does |
| ---- | ------------ |
| `gc_platform_init()` | call once first; sets up the display with black shown and the poll of the pad in port 0 |
| `gc_video_back()` | the buffer to draw into; ask again after every present |
| `gc_video_present()` | waits for the next frame wrap and shows the back buffer |
| `gc_video_colour(r, g, b, &even, &odd)` | the two halfwords of one colour |
| `gc_pad_buttons()` | the buttons of the pad in port 0 at its last poll, 0 with no pad |
| `gc_pad_sticks()` | the main stick of the poll the last `gc_pad_buttons()` call returned, `0x8080` when neutral |
| `gc_time_ticks()` | the low word of the time base |

- Picture: `GC_VIDEO_WIDTH` (320) by `GC_VIDEO_HEIGHT` (240) pixels in YUYV 4:2:2, written directly by the program:
  one halfword per pixel, high byte Y, low byte Cb for even x and Cr for odd x. Make the pair of each colour with
  `gc_video_colour` beforehand and keep it in a table; nothing is converted at present time. The back buffer holds an
  old picture, so redraw all of it before each present.
- Step: make one game step per `gc_video_present`. The fixed step is the NTSC frame, 29.97 Hz. Work that overruns a
  frame keeps the last picture up longer: the game runs in slow motion and never takes extra steps.
- Buttons: `GC_BUTTON_LEFT` 0x0001, `RIGHT` 0x0002, `DOWN` 0x0004, `UP` 0x0008, `Z` 0x0010, `R_CLICK` 0x0020,
  `L_CLICK` 0x0040, `A` 0x0100, `B` 0x0200, `X` 0x0400, `Y` 0x0800, `START` 0x1000; `GC_BUTTON_MASK` is all of them.
- Main stick: X in bits 15:8 and Y in bits 7:0, each a wire byte with 0x80 neutral. The value is `0x8080` before any
  poll, with no pad and on the error status. It reads no register, so call `gc_pad_buttons` first. Dead zone and
  mapping belong to the program.
- Not read or written: the C stick, the analog triggers, pad ports 1 to 3 and rumble.
- Time: the time base runs at 40.5 MHz and its low word wraps after about 106 s, so use unsigned differences. The
  kit has no 64-bit division.

The gate runs the committed `fixtures/platform/frames.dol` through `tests/platform_api.c` and compares every latched
field, the buttons read and the time between presents with a table that `tools/platform_reference.py` writes without
reading the guest. A second image, built with `-D GC_FRAMES_TEAR`, keeps drawing into one buffer and must be caught.
The limits of that proof: this core has no scanout, so "half drawn" means drawing into the shown buffer and says
nothing about a flip in the middle of a field; and the video interface values, the serial interface values and the
cache flush are hardware-unverified.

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
privileged and unlisted words are refused. The four reads of the time base (`mfspr` and `mftb` of TBR 268 and 269)
are admitted by exact word, with only the destination register free. Read-only data lives in its own non-executable
segment so it is not read as code.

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
- The kit uses no interrupts; the platform layer polls the video interface and the serial interface.
- Time is model time, not cycles.
- Hardware behavior is unverified.
- No SDK or libogc compatibility is claimed.
- It works with the pinned Zig producer only; other LLVM builds are untested.
- The playable 2048 guest is a scripted headless Linux result with a grey board, not physical play, color or
  GX rendering, audio output or third-party compatibility.

## What is not verified

- The libretro adapter compile did not run on the host that produced this evidence (it reports SKIPPED because the host is not Linux x86-64). The hosted Linux adapter job has since printed `ADAPTER_COMPILE status=PASS`, which closes that requirement; the local host still reports SKIPPED.
- No instruction behavior is hardware verified. The vectors are derived from a model, and the model is not hardware.
- Guest time is model time, not cycles. Retired instructions are not hardware cycles.
- Device and alias behavior of the new memory forms is project policy outside the frozen vectors.
- Only the pinned Zig producer is claimed; other LLVM builds are untested.
- The upstream workloads and the producer are local, explicit runs. When the source cache is missing the gate reports SKIPPED (sources absent), which is not a pass. Full-length SHA-1 and SHA-256 runs are local soak only.
- The heatshrink workload proves guest-host agreement and a round trip, not independent correctness. No literal upstream vectors are used, because the frozen upstream record does not name upstream's own test file.
- The 5 s and 20 s per-test runtime bounds and the interpreter cost bound were not confirmed on a quiet host. The one cost sitting was invalid because of host load (the A/A control was outside its band), so there is no valid cost verdict. Medians were under the bounds on a busy host, which is an indication only.
- The history check reports a named gap, not a pass, in a lane without full history (`CPU_ORACLE_HISTORY status=history_unavailable`).
- The oracle `--self-test` takes about 36 s on a busy host, over the 30 s rule, so it runs as its own CI step and the gate prints `CPU_ORACLE_SELFTEST status=SKIPPED reason=separate-ci-step`. A quiet host might measure under 30 s.
- Hosted CI timings and the adapter build time were not measured when the kit was admitted.
- The decode sweep covers at most 12,288 fresh-image words and the seeded fuzz 8,192, not the originally discussed figure of about 100,000, because the per-case reset cost against the 5 s bound makes that infeasible.
- Mutant detection for update-before-fault ordering (`stwux_update_order`): the indexed-form vectors alone do not detect it. The refused-access class (`forms_memory_refusals`, which checks that a faulting access leaves state unchanged) is what does, and it is named as that mutant's primary case.
- Independence of the register-name key tables is text-only: the independent re-derivation compares tagged literals as text and does not execute a second implementation.
- The gate admission was recorded three times: after the first record the mutant primary was retargeted (see the mutant item above), and then the stale-evidence probe was fixed for admission records that carry no rights block.
