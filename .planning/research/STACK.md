# Stack Research: Original DOL/ELF Homebrew Loading

Historical v0.1 research is preserved in `../milestones/v0.1-research/STACK.md`.

## v0.2 Research: Original DOL/ELF Homebrew Fixture (Initial assessment; resolved below)

**Checked:** 2026-11-10 UTC. This updates the guest-fixture path only; it does
not change the host core recommendation above.

### Feasibility and Recommendation

The installed host toolchain cannot assemble PowerPC here: Apple Clang 21.0.0
targets `arm64-apple-darwin25.6.0`, `clang -print-targets` lists no PowerPC
backend, and `clang --target=powerpc-unknown-elf -c /tmp/gc-probe.S` fails with
`unknown target triple`. `llvm-mc`, `llvm-objcopy`, `llvm-readobj`, `ld.lld`,
devkitPPC, `powerpc-eabi-*`, and `elf2dol` are also absent from PATH/Xcode.
LLVM/LLD upstream does support PowerPC ELF, but that is not evidence that this
machine's Apple Clang build has the backend. Therefore do not make Apple Clang
the fixture prerequisite. The practical path is a pinned devkitPPC assembler
and linker plus devkitPro `elf2dol`, with no `libogc` runtime in the narrow
assembly fixture. Use `.S` source and a fixed linker script; the ELF and DOL
must both be produced from the same authored source. The upstream GameCube
rules use `-mcpu=750` and invoke `elf2dol`; their usual `-mogc` setting pulls in
libogc, so do not inherit that setting for a runtime-free fixture. devkitPro
documents `-mgcn` for its built-in CRT/link script and `-mogc` for libogc; use
neither CRT path when the fixture owns its entry point and memory contract.

An independent tiny DOL writer is a viable alternative only if constrained to
the fixture's emitted ELF32 big-endian `PT_LOAD` segments and explicit section
count/size limits. It avoids a third-party converter dependency and makes the
container mapping inspectable, but it adds a second parser/encoder to maintain
and does not qualify general ELF conversion. For this phase prefer upstream
`elf2dol` because it is the ecosystem's documented ELF-to-DOL path; pin its
package/revision, record its license/provenance, and keep the project emulator
parser independent. Add an independently authored expected DOL header/segment
map and checked linked-output digests; do not obtain expected address, bytes,
entry or guest result by asking the converter or emulator parser.

The semantic oracle should remain prose and constants maintained separately
from source, toolchain, converter and guest decoder: hand-derive the assembly's
register/memory effects, completion state and retired guest operations from the
source listing, then pin those expected values and exact ELF/DOL byte hashes in
fixture admission. The generation step may report tool versions and hashes;
it must not calculate the oracle from decoded instructions. Assembly verifies
the real PPC instruction path without CRT/libogc or compiler codegen noise.
Add a separate freestanding C fixture only if the milestone specifically needs
compiler-generated homebrew code; use `-ffreestanding -nostdlib` and independent
result checks, and admit all linked runtime objects. A later libogc fixture is
separate compatibility evidence for its startup, API and runtime, not proof
that the minimal DOL/ELF loader works generally.

### Reproduction and Admission Contract (Proposed)

Record the exact devkitPPC release, its GCC/binutils versions, exact
`gamecube-tools`/`elf2dol` revision and license, source and linker-script
digests, commands/flags, ELF/DOL sizes and SHA-256, ELF32/MSB/PowerPC/ET_EXEC
identity, `PT_LOAD` address/file-size/memory-size/flags, entry point, DOL
section table/BSS/entry map, and the independent semantic oracle. Use a clean
build with explicit CPU/ABI, no default startup objects, no libc/libogc, no
debug/build-id/timestamp-dependent material, and a linker script that rejects
unexpected segments. Verify the linked ELF and produced DOL against separately
pinned metadata and bytes. For each artifact keep rights distinct: original
assembly and linker script are project-authored; generated code is attributable
to the named toolchain; `elf2dol` is a build tool and is not copied into the
emulator; any CRT/libgcc/libogc inputs are a separate provenance decision.
Do not distribute the fixture or claim a project release license until the
project's own license decision is made. This build does not require or admit
Nintendo SDK, firmware, retail games, or copied guest code.

### Sources and Evidence

- [Clang cross-compilation documentation](https://clang.llvm.org/docs/CrossCompilation.html)
  explains that target availability and target-specific tools vary by Clang
  build; [LLD documentation](https://lld.llvm.org/) says its ELF linker supports
  PowerPC and is always a cross-linker. These document upstream capability, not
  this installed compiler's configuration (MEDIUM).
- Local read-only probe on Darwin arm64: `Apple clang version 21.0.0
  (clang-2100.1.1.101)`; `clang -print-targets` reports ARM/AArch64 and x86,
  no PowerPC; `clang --target=powerpc-unknown-elf -c /tmp/gc-probe.S` fails
  `unknown target triple`; `llvm-mc`, `llvm-objcopy`, `llvm-readobj`, `ld.lld`,
  devkitPPC cross tools and `elf2dol` were not found on PATH or through `xcrun`.
  This is a machine-local observation, not a claim about Clang/LLVM generally
  (HIGH for the observed commands).
- [devkitPro GameCube build rules](https://github.com/devkitPro/devkitppc-rules/blob/master/gamecube_rules)
  set `-mcpu=750`, `-mogc`, `-meabi`, `-mhard-float`, and convert `.elf` to
  `.dol` with `elf2dol`; [devkitPro toolchain notes](https://github.com/devkitPro/buildscripts)
  distinguish `-mgcn` (built-in CRT/link script) from `-mogc` (libogc and
  microkernel). [devkitPPC package history](https://github.com/devkitPro/pacman-packages/commits)
  lists devkitPPC release 51 on 2026-10-16 and libogc v3.2.1 on 2026-10-15.
  Versions/repositories are live and must be rechecked and pinned if selected
  for implementation (MEDIUM).
- [`elf2dol.c`](https://github.com/devkitPro/gamecube-tools/blob/master/elftool/elf2dol.c)
  checks ELF32, MSB, ET_EXEC, EM_PPC and entry; it reads `PT_LOAD` program
  headers and maps executable/writable segments and BSS into DOL output. The
  file is about 470 lines; the [repository license](https://github.com/devkitPro/gamecube-tools/blob/master/LICENSE)
  contains GPL version 2. Do not copy code without preserving applicable
  notices and terms (MEDIUM).
- [ELF Tool Interface Standard](https://refspecs.linuxfoundation.org/elf/elf.pdf)
  defines `PT_LOAD` in terms of `p_filesz` and `p_memsz`; it is the right
  basis for loadable ELF segment admission, not a GameCube DOL specification
  (MEDIUM).
- [libogc upstream repository](https://github.com/devkitPro/libogc) describes
  itself as a Wii/GameCube homebrew C library and links its license. Use it only
  when a later fixture deliberately tests that runtime (MEDIUM).
- [Dolphin boot handling](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/Boot.cpp)
  has distinct ELF and DOL executable readers. This is implementation evidence
  for keeping format/load routes distinct, not a normative DOL specification
  (MEDIUM).

**Open:** exact supported assembly grammar, guest entry/completion contract,
initial-state semantics, and independent expected results. Resolve these in
v0.2 phase planning. Reopen devkitPPC/`elf2dol` if standard C or libogc
interoperability becomes an acceptance goal.

### Final Recommendation

The earlier external-toolchain preference above was provisional. For this
bounded source-built assembly fixture, use a project-owned mini-assembler and
ELF/DOL image builder over the Python standard library already available here
(Python 3.14.4). Restrict it to the authored source grammar and output layout
under test, with fail-closed bounds. It should emit an ELF32 big-endian PowerPC
`ET_EXEC` and DOL from original project-authored assembly, with no external
package, startup code, runtime library, or copied tool source. This avoids an
unnecessary cross-toolchain and converter dependency for one diagnostic while
making no claim of GNU/LLVM assembler, C compiler, EABI, libogc, or general
ELF/DOL toolchain interoperability.

Keep a separately maintained semantic oracle and expected encoding words,
ELF `PT_LOAD`/entry map, DOL text/data/BSS/entry map, and exact ELF/DOL hashes.
The assembler and writers may not derive expected outcomes from their products;
execute the built images through both loaders against independently hand-
derived register, memory, completion, and retired-operation expectations. Keep
the builder out of emulator runtime and reject unknown instructions/directives,
extra segments, invalid branch ranges, and excessive input. Add a freestanding
C/devkitPPC/libogc fixture only when ordinary homebrew compiler/runtime
compatibility is in scope. As of 2026-11-10, package history lists devkitPPC
release 51 (2026-10-16) and libogc v3.2.1 (2026-10-15). Upstream `elf2dol` is
the conventional alternative, but its ~470-line source and GPL-2.0 repository
license bring additional tool/provenance work; do not copy it.

Local tool observations are high-confidence for this machine. Official LLVM,
ELF, devkitPro, and Dolphin findings are medium-confidence because the
references are live upstream pages and package branches can move. No toolchain
was installed and no project tests were run.
