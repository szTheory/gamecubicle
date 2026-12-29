# homebrew-cpu-1: the general integer core, memory policy and 2048 play evidence

## Scope and non-claims

`homebrew-cpu-1` (`GC_PROFILE_HOMEBREW_CPU`, profile 7, created only through
`gc_create_homebrew_ex`) is the seventh homebrew profile. It keeps every device and capability of
`homebrew-gx-audio-1` — the video-interface model clock, register file and frame latch; the
serial-interface register file, scheduled polls and host pad API; interrupt delivery; the AI sample
counter and PCM ring; and the bounded GX byte FIFO — and adds one capability, `GC_CAP_CPU` (32768),
for a general integer instruction set. Its capability value is 65143 (32375 + 32768). The earlier
homebrew values stay unchanged: flat 1543, synthetic 7, `homebrew-vi-1` 7719, `homebrew-si-1` 7735,
`homebrew-int-1` 15927, `homebrew-audio-1` 15991 and `homebrew-gx-audio-1` 32375.

Every behavior below is spec-derived and hardware-unverified. Passing tests show rule-following
against an independent model; they do not establish hardware accuracy, cycle behavior, timing,
physical controllers or third-party compatibility. What this profile does not claim:

- No floating point, paired-single, MMU, string, atomic reservation, external-control or privileged
  execution. Those words are refused and leave the machine unchanged.
- No cache, coherency, lock or store-buffer model. The cache-control forms are bookkeeping rules,
  not a cache simulation.
- No hardware timing and no cycle accuracy. Guest time is the model clock of `homebrew-vi-1`, and
  each retired instruction costs the same model ticks.
- No retail IPL, firmware, disc or save route, and no general GameCube compatibility.
- No libogc, CRT, EABI or arbitrary compiler-output compatibility beyond the exact produced guests
  whose words the profile-7 scan admits.

## Instruction subset

The admitted set is the closed inventory in `fixtures/cpu-oracle/inventory.tsv`. That file records a
disposition per form, and `tools/devkit_scan.py` admits only the `admit` disposition when it scans a
produced guest. The families are:

- Integer arithmetic: `add`, `addi`, `addis`, `addic`, `addic.`, `addc`, `adde`, `subf`, `subfc`,
  `subfe`, `neg`, `mullw`, `mulhw`, `mulhwu`, `divw`, `divwu`, with the `OE` and `Rc` variants the
  inventory lists.
- Logical: `and`, `andc`, `and.`, `andi.`, `andis.`, `or`, `orc`, `or.`, `ori`, `oris`, `xor`,
  `xori`, `xoris`, `nor`, `nand`.
- Rotate and shift: `rlwinm`, `rlwimi`, `rlwnm`, `slw`, `srw`, `sraw`, `srawi`.
- Compare and condition register: `cmp`, `cmpi`, `cmpl`, `cmpli`, `mfcr`, `mtcrf`, the CR logical
  forms (`crand`, `crandc`, `creqv`, `crnand`, `crnor`, `cror`, `crorc`, `crxor`) and `mcrf`.
- Special registers: `mfxer`, `mtxer`, `mflr`, `mtlr`, `mfctr`, `mtctr`, `isync`, `tw`, `twi`.
  A taken trap is refused.
- Branches: every `BO`, `AA` and `LK` form of `b`, `bc`, `bcctr` and `bclr`, including the `bdnz`
  and `bdz` decrementer-loop forms.
- Loads and stores: the single-register byte, halfword and word forms, their update and indexed
  variants, the byte-reversed forms the inventory lists, `lmw`, `stmw`, and the cache-control forms
  `dcbz`, `dcbf`, `dcbst`, `dcbt`, `dcbtst` and `icbi`.

Refused are floating-point, paired-single, MMU, string, `lwarx`/`stwcx.`, `eciwx`/`ecowx`,
privileged forms, `mcrxr` beyond the hand-composed exception noted below, and every word the
inventory does not list. The time-base reads `mftb` and `mftbu` remain inherited from
`homebrew-vi-1` and still execute. The inventory marks them inherited rather than admitted, and the
profile inventory, its 117 keys and its frozen sweeps are unchanged. The developer kit's scan admits
the four read spellings by exact word beside that key set; TBR 270, the record bit and writes of the
time base stay refused. The 2048 platform layer still paces on its serial-interface poll.

`mcrxr` is admitted with a hand-composed word as an explicit exception to the oracle-first rule; the
inventory and the oracle record it as that exception. Divide by zero and the other undefined
arithmetic cases are project-defined and listed under the project-defined choices below.

## Memory and alignment

The address windows are those of `homebrew-vi-1`: cached RAM at `0x80000000`, the coherent uncached
alias at `0xC0000000`, and the hardware window at `0xCC000000`. The profile adds a project memory
policy for the new forms; it is not a hardware claim.

- A halfword or word load or store succeeds at any alignment when all of its bytes lie in cached RAM
  or in the uncached alias. The bytes are transferred as one access.
- A range that straddles the end of either window, wraps the address space, or touches the hardware
  window faults with no state change. An aligned device access behaves exactly as on
  `homebrew-gx-audio-1`.
- Byte loads read RAM and the alias only.
- `lmw` and `stmw` need a word-aligned address and the whole `4*(32-rD)` byte range in RAM or the
  alias, checked before any register or byte changes. `lmw` with `rA` inside the loaded range, or
  with `rD` of 0, is refused. `stmw` of `r31` alone is exactly `stw` and may reach a device.
- `dcbz` zeroes the aligned 32-byte block holding the address as one write, in RAM or the alias only.
  `dcbf`, `dcbst` and `icbi` need the addressed byte mapped and change no data. `dcbt` and `dcbtst`
  change nothing and never fault.
- A refused or faulting word changes no register, LR, CTR, XER, CR, PC, RAM or guest time. It is
  reported in `gc_progress.instruction`.
- Each retired instruction, `lmw`, `stmw` and `dcbz` included, costs the same `ticks_per_retired`.

## Devices and profile inheritance

Profile 7 inherits these capabilities from earlier profiles and adds only the CPU bit:

| Capability | Source profile | What profile 7 keeps |
|---|---|---|
| `DIRECT_ENTRY`, `BOUNDED_ADVANCE`, `INSPECTION` | synthetic | construction, bounded advance and the read-only inspectors |
| `DOL_LOAD`, `ELF_LOAD` | `homebrew-flat-mem1-1` | the 24 MiB RAM and both content formats |
| `GUEST_TIME`, `MMIO`, `VIDEO` | `homebrew-vi-1` | the model clock, register windows and raw XFB frame API |
| `INPUT` | `homebrew-si-1` | four pad ports, scheduled polls, rumble records and the host pad API |
| `INTERRUPT` | `homebrew-int-1` | MSR/SRR, external and decrementer exceptions, PI cause and mask |
| `AUDIO` | `homebrew-audio-1` | the AI counter, bounded DMA capture and the PCM ring |
| `GX` | `homebrew-gx-audio-1` | the byte FIFO, direct XY and flat opaque quads, and the 32-by-12 copy |
| `CPU` | this profile | the integer core, memory policy and cache-control rules |

The device rules do not change. The serial-interface poll schedule, the video timing, the audio
capture and the GX copy remain exactly as their own profile documents describe. Profile 7 changes
only which instruction words the decoder admits and how their memory accesses behave.

## Pad, video and time

The 2048 guest uses the inherited serial-interface path: it reads a standard pad through the
scheduled poll and acts on the ready bit. A direction is a rising edge sampled by the guest; the
frontend delivers one frame with the key down and one with it up, so one press produces one edge.
The four directions are left, right, up and down. Start or A is not part of the 2048 control set.

The guest renders a 128-by-128 grey board into the inherited external frame buffer and the video
interface latches it at the field boundary. The frame API returns packed YUYV bytes; the 2048
renderer writes a grey value to both luma bytes and the fixed chroma bytes, so the picture is grey,
not color. The observer compares the latched frame against the frozen oracle at every checkpoint.

Guest time is the `homebrew-vi-1` model clock. The developer kit's scan admits the four read spellings
of the time base (`mfspr` and `mftb` of TBR 268 and 269) by exact word, so a produced profile-7 guest
can read it. The 2048 guest does not: it paces on the serial interface and advances only when that
reports a fresh poll.

## Oracle and independence

`tools/cpu_reference.py` is an independently written model of the admitted forms and their results.
`tools/cpu_oracle_check.py` checks the inventory, the instruction words, the encodings, the vectors
and the public surface against it, and `tools/cpu_sweep_gen.py` generates the sweep inputs. The
oracle was frozen before the decoder at `a323d9a` with twelve pins; a later change takes a model
amendment commit, and `fixtures/cpu-oracle/bounds.json` and `baseline.md` are not amendable. The
model author received the public manuals and the inventory, not the CPU-semantics report.

Independence is process-level: the model and the C decoder share one lineage of public facts, so
agreement shows that the rules are applied as written. It is not a second hardware implementation
and it does not establish hardware accuracy. The oracle's own `--self-test` and the planted-mutant
campaigns carry the negative controls; the gate never reads a build output as an expected value.

## Project-defined choices and conflicts

Where only one source speaks, or the sources disagree, the project choice is written down and
labeled spec-derived, hardware-unverified.

| Choice | Rule |
|---|---|
| Undefined divide cases | divide by zero and overflow are project-defined results, recorded in the oracle |
| Misaligned halfword and word access | succeeds when the whole range lies in RAM or the alias; otherwise faults with nothing changed |
| `lmw`/`stmw` overlap | whole-range check first; `lmw` with `rA` in range or `rD` 0 is refused; `stmw` of `r31` alone is `stw` |
| `dcbz` | one 32-byte zero write in RAM or the alias; no cache or coherency model |
| `dcbf`, `dcbst`, `icbi` | require the addressed byte mapped; change no data |
| `dcbt`, `dcbtst` | no-op and never fault |
| `mcrxr` | admitted with a hand-composed word as an explicit exception to the oracle-first rule |
| Time-base reads | inherited and executable; the developer kit scan admits the four read spellings by exact word |

These choices are listed in the oracle and in the inventory; the gate checks that the two agree.

## Verification inventory

- `python3 -I tools/cpu_oracle_check.py --check-inventory`, `--check-words`, `--check-encodings`,
  `--check-vectors` and `--check-public` each print `CPU_ORACLE_PASS mode=...`; `--check-history`
  prints the oracle-before-core status on a full checkout and a named gap otherwise.
- `build/cpu_api` (`tests/cpu_api.c`) runs the 27 named cases, from `cpu_profile_contract` through
  `cpu_other`, and prints `CPU_API_PASS` followed by its JSON report.
- `build/cpu_sweep_api` (`tests/cpu_sweep_api.c`) runs `cpu_sweep_verdicts`, `cpu_sweep_primaries`,
  `cpu_sweep_extended` and `cpu_sweep_key_table`.
- `build/cpu_fuzz_api` (`tests/cpu_fuzz_api.c`) runs `cpu_fuzz_words`, `cpu_fuzz_partitions`,
  `cpu_fuzz_rechecks` and `cpu_fuzz_full_ram`.
- `python3 -I tools/cpu_sweep_gen.py --check` and `--self-test`, and `python3 -I
  tools/cpu_oracle_check.py --self-test`, carry the generator and oracle controls.
- `tools/devkit_scan.py --self-test`, `tools/devkit_dol.py --self-test`,
  `tools/devkit_build.py check` and `--self-test`, and the runner and workload controls cover the
  produced-guest path.
- Stage `47p` registers `deck_core_observe_controls` and `deck_core_oracle` in CTest. The first runs
  the core-only observer's installer and source refusal controls; the second runs
  `python3 -B tools/deck_core_observe.py --check-oracle`, which compares synthetic right and wrong
  pictures, the Paddle and Route boards, and all seven 2048 checkpoints on any host.
- `python3 -I tools/game_2048_reference.py --check` prints
  `GAME_2048_REFERENCE_PASS checkpoints=7`; `--self-test` prints
  `GAME_2048_REFERENCE_SELF_TEST_PASS mutants=5`.

## 2048 play evidence and limits

The 2048 guest is the third admitted local DOL. It is 10,246 bytes with SHA-256
`eab79b23fe6902d55498af4049cb5ee09998242b1ed1f4d3d5d7d43978afd9aa` and entry `0x80003100`. Its
platform layer is original project code; the game logic is the upstream `mevdschee/2048.c` at
commit `90343eb209e84fa9687d596f5d5eecfdf7d4df51`, MIT, compiled with `main` renamed and used
locally only. The upstream source, the DOL and the frames are not published. The build, rights and
admission records are `fixtures/game-2048/producer.json`, `rights.json`, `recipe.json` and
`admission.json`; the frozen contract, tape, oracle and chronology are beside them.

The result is a scripted headless Linux x86-64 run in RetroArch 1.14.0 under Xvfb. The frontend
delivers the six-event tape `right, right, down, left, up, down` one frame at a time through
`xdotool` and a loopback network command interface, and the observer compares the settled
128-by-128 frame after each press with the frozen oracle. The seven checkpoints are `initial` and
`move_1` through `move_6`; the second `right` is rejected and the board is unchanged, and the later
down, up and down moves merge. The same observer replays Paddle and Route and compares their 32-by-12
first screens. Its receipt records the three pictures, the seven scripted case names, the
per-title geometry and the per-checkpoint timings.

Limits: this is a scripted headless run, not physical play and not a Steam Deck run. The board is
grey, not color, and there is no GX or EFB rendering. There is no audio output. The screenshot is
the frame RetroArch received from the core, not what a display showed. The upstream logic passing
its own answers does not establish third-party GameCube compatibility, and no network benchmark
ran. The Deck host-class limitation is recorded on the qualification page.

## Sources

- IBM, *PowerPC Microprocessor Family: The Programming Environments for 32-Bit Microprocessors*,
  and the *PowerPC 750CL User's Manual*: instruction forms, condition register, XER, branch and
  load/store encodings. Read as public reference facts; no text is copied.
- PowerPC 32-bit ELF ABI supplement: program-header and section conventions used by the kit.
- Community GameCube register documentation (YAGCD): the device register locations inherited from
  the earlier profiles; facts only.
- `mevdschee/2048.c` at the pinned commit: the game rules and merge/spawn behavior, MIT, local use
  only.
- Zig 0.17.1 official distribution: the pinned producer used to build the exact guest.
