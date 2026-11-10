# Stack Research

**Domain:** Portable Nintendo GameCube emulator core and host integration  
**Researched:** 2026-11-09 local (official sources checked through 2026-11-10 UTC)  
**Confidence:** MEDIUM

This is a stack recommendation, not a project decision. The project has no implementation, selected milestone, license, release channel, or qualified toolchain. Proposed version floors and later rendering choices should be validated when the owner selects a milestone.

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| ISO C | C17 (`-std=c17`, `C_EXTENSIONS OFF`) | Portable emulator core and public native API | C17 is supported by GCC, Clang, and MSVC. GCC 15 changed its default C mode to C23, Clang still marks C23 support partial, and MSVC exposes newer C23 features through its latest-mode switch. Set the dialect explicitly so builds do not change with compiler defaults. |
| CMake | 3.24 proposed minimum; 4.4.5 current stable on research date | Host build, install/export, and test orchestration | CMake documents imported/exported targets and relocatable installed packages, which directly support an independently built consumer. Its CTest runner needs no added test framework. Set the minimum only after validating the project's actual commands against that floor. |
| GCC, Clang, MSVC | GCC 16.2; LLVM/Clang 23.1.5; MSVC Build Tools 14.50 (Visual Studio 2026) as current upstream examples | Host compilers and portability coverage | These current releases all provide the recommended C17 mode. Use each host's ordinary native toolchain and keep compiler-specific warning/sanitizer flags private to build targets. The example versions are not minimum supported versions. |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| None required at runtime | — | Keep the machine core dependency-light | Initial diagnostic and native API. Use the platform C runtime; add a library only for a concrete measured need. |
| CTest (ships with CMake) | CMake version | Run named component, guest, API, and consumer checks | As checks are added. Keep semantic assertions and reporting in project-owned C test programs; CTest schedules them and reports failures. |
| AddressSanitizer and UndefinedBehaviorSanitizer | Compiler-provided | Find memory errors and C undefined behavior | Development/CI diagnostic lane, initially on Linux with Clang. Do not link sanitizer runtimes into release artifacts. |
| devkitPPC and libogc | devkitPPC release 50 and libogc 3.1.0 were the latest versions observed in official package history | Build independent GameCube guest programs | Only when a guest fixture or homebrew slice is selected. `-mgcn` is the bare-bones route; `-mogc` selects libogc and its GameCube runtime. Pin the package recipe and toolchain for each admitted fixture and review its exact source, binary, asset, and redistribution rights. |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| CMake + CTest | Configure host targets and run the canonical suite | Prefer target-based settings, install/export rules, and a separate consumer project. Use one local command aligned with CI. |
| Clang ASan + UBSan | Memory and undefined-behavior diagnostics | Keep this as a focused compiler/configuration lane, not a full Cartesian product of OS, compiler, and sanitizer. Clang documents ASan on Linux, macOS, and Windows; its Windows port is less well supported. |
| devkitPro `powerpc-eabi-*` tools | Cross-build GameCube guest fixtures | The official GameCube rules use a PPC750-oriented target path and convert ELF output to DOL. This toolchain builds guest code; it is not the compiler for the host emulator core. |

### Suggested First Host Matrix

Start with one primary build on each supported host and one extra Linux compiler/sanitizer lane:

| Host | Compiler/configuration | Evidence this adds |
|------|-----------------------|--------------------|
| Linux x86-64 | GCC, strict C17 | Baseline build and installed consumer |
| Linux x86-64 | Clang, strict C17, ASan + UBSan | Independent compiler plus memory/undefined-behavior diagnostics |
| macOS arm64 | Apple Clang, strict C17 | Apple SDK and native host integration |
| Windows x64 | MSVC, `/std:c17` | MSVC ABI/build behavior and installed consumer |

Keep the matrix flat. Run the installed/relocated consumer in each OS lane once that package exists. Do not add architecture combinations or every sanitizer/compiler pairing until a supported release target or measured fault risk justifies them. The local environment check on 2026-11-09 found CMake/CTest 4.4.3 and Apple Clang 21.0.0; `gcc` resolved to Apple Clang, so this workspace does not establish a GNU GCC result.

## Installation

The host core needs no third-party package install. Proposed canonical commands once the project has a build definition:

```bash
cmake -S . -B build -DBUILD_TESTING=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
cmake --install build --prefix "$PWD/stage"
```

Build a separate consumer against the staged package and repeat after moving the install prefix. This is stronger evidence than compiling a sample against source-tree headers. Guest fixtures use the selected devkitPro toolchain/rules separately; do not make the host core depend on that toolchain.

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| C17 explicitly selected | C23 | Reconsider when all supported host compilers and any admitted guest toolchain implement the specific required language/library features. There is no current core requirement that justifies relying on Clang's partial C23 status or MSVC's latest-mode support. |
| CMake for the host library | Make-only host build | Suitable for a narrow one-host experiment, but it does not provide the same target/export/relocation and multi-generator workflow for the planned installed consumer. Keep Make where devkitPro's guest rules prescribe it. |
| CTest plus project-owned C checks | A third-party unit-test framework | Add one only if real tests show that fixture, parameterization, or reporting needs outweigh another dependency. Avoid a C++ framework for the C core. |
| Software reference renderer first, when GX rendering is selected | Vulkan/MoltenVK GPU renderer | Prototype a GPU backend only after software behavior and workload requirements are defined. Vulkan offers a shared API, but macOS runs it through MoltenVK's Vulkan portability subset over Metal, which must be checked against required features. |
| Software reference renderer first | Native Metal or Direct3D backends | Use separate native backends only if profiling or a required feature justifies their additional implementation and test burden. Metal is the Apple-native option. |
| No renderer dependency in the diagnostic | OpenGL as a long-term default | It can support experiments on several hosts, but Apple deprecates OpenGL in favor of Metal, so it is a poor long-term cross-host default. |

The software-renderer recommendation is an engineering inference: a CPU implementation can avoid a GPU API dependency and provide a stable reference for tests, but that does not itself guarantee pixel accuracy, bitwise determinism, or adequate performance. The actual GX implementation and accuracy plan belong to later research.

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| Compiler-default C dialects | GCC 15 defaults to C23 while Clang defaults to GNU17; behavior would vary by toolchain without a source change. | Explicit C17 mode and extensions disabled. |
| `-ffast-math` or equivalent as a blanket core setting | It permits assumptions that can change floating-point edge behavior, which can invalidate emulated guest FPU semantics. | Apply any host optimization only after targeted correctness evidence and measured benefit; isolate it from guest-sensitive operations. |
| A renderer SDK in the initial diagnostic | It adds a platform/runtime dependency before the diagnostic requires graphics. | Keep the machine headless and add rendering dependencies with the GX phase. |
| libogc as a runtime dependency of the emulator | It is a GameCube guest development library, not a host library needed to implement the emulator. Its startup and device services can also broaden a fixture beyond a small synthetic entry route. | Use it only for a source-built homebrew fixture that needs its services; keep the core independent. |

## Stack Patterns by Variant

**If the first milestone remains a synthetic direct-entry diagnostic:**
- Build the host emulator as strict C17 through CMake and run its own semantic fixture checks through CTest.
- Generate or cross-build only the original guest bytes needed for the selected profile. Consider the bare-bones `-mgcn` route where startup requirements are explicitly defined; do not imply that it proves DOL/homebrew or firmware boot.
- Keep graphics, audio, frontend, controller, and persistent-media libraries out of this milestone unless the selected acceptance criteria require them.

**If a later milestone targets source-built GameCube homebrew:**
- Use devkitPPC and libogc as the practical C homebrew route; devkitPro's current GameCube rules select `-mogc`, PPC750 flags, and ELF-to-DOL conversion.
- Admit the exact toolchain/package versions, source, output, rights, initial machine state, and expected-result source. A libogc program tests only the runtime/device services it actually reaches.
- Preserve a minimal bare-bones guest diagnostic as a separate fixture when it answers a different emulator question.

**If later GX work needs host GPU acceleration:**
- First establish the software reference and objective renderer workload.
- Prototype Vulkan with MoltenVK for a shared backend only after checking the portability subset against required GX behaviors. If the subset or measured performance is inadequate, evaluate a Metal backend on macOS and a separate host backend where justified.
- Keep host presentation separate from machine-side GX/VI results; the host renderer API is not the emulated GX device.

## Version Compatibility

| Package/Tool | Compatibility | Notes |
|--------------|---------------|-------|
| C17 | GCC 16.2, Clang 23.1.5, MSVC 14.50 | Current versions are evidence points, not the minimum version promise. Make C17 explicit in CMake; GCC's default moved to C23 in GCC 15. |
| CMake 3.24 proposed floor / 4.4.5 current stable | CTest, install/export, relocatable-package workflow | The 3.24 floor is a proposal, not validated in this repository. Check it against actual CMake commands and run a floor-version consumer job before claiming support. |
| devkitPPC release 50 / libogc 3.1.0 | Guest fixture/homebrew cross-build only | Current values observed in official devkitPro package history; recheck and pin at the fixture phase. Keep host-core compiler flags and guest toolchain flags separate. |
| Vulkan + MoltenVK | Vulkan portability subset on Apple platforms | MoltenVK maps Vulkan to Metal and does not expose every Vulkan feature. Enable portability enumeration and query required feature support; no Vulkan dependency is recommended for the diagnostic. |

## LibFuturo and Native Integration

The stack recommendation is a C17 core and a normal C package export, with no required runtime dependency on LibFuturo. This keeps the public native library consumable from independent C toolchains. Whether LibFuturo's current interface fits GameCube machine semantics is owned by the native API/architecture research; this stack review does not select it or imply that a bridge is qualified. Any adoption should be proven by an installed consumer using the real package boundary.

## Sources

- [GCC C standards support](https://gcc.gnu.org/projects/c-status.html) — C23 support, default dialect change in GCC 15, and compiler status (checked 2026-11-10 UTC; HIGH confidence for stated compiler facts).
- [GCC 16 release series](https://gcc.gnu.org/gcc-16/) and [LLVM releases](https://releases.llvm.org/) — current release examples GCC 16.2 and LLVM/Clang 23.1.5 (checked 2026-11-10 UTC; HIGH).
- [Clang C language status](https://clang.llvm.org/c_status.html) — C17/C23 modes and partial status (checked 2026-11-10 UTC; HIGH).
- [Microsoft `/std` compiler option](https://learn.microsoft.com/en-us/cpp/build/reference/std-specify-language-standard-version?view=msvc-170) and [Microsoft C/C++ conformance](https://learn.microsoft.com/en-us/cpp/visual-cpp-language-conformance) — C11/C17 modes and newer C23 support status (checked 2026-11-10 UTC; HIGH).
- [CMake importing/exporting guide](https://cmake.org/cmake/help/latest/guide/importing-exporting/index.html), [CMake CTest tutorial](https://cmake.org/cmake/help/latest/guide/tutorial/Testing%20and%20CTest.html), and [CMake downloads](https://cmake.org/download/) — package exports, CTest, and stable CMake 4.4.5 (checked 2026-11-10 UTC; HIGH).
- [Clang AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html) and [UndefinedBehaviorSanitizer](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html) — supported platforms, Windows caveat, and runtime diagnostics (checked 2026-11-10 UTC; HIGH).
- [devkitPro GameCube build rules](https://github.com/devkitPro/devkitppc-rules/blob/master/gamecube_rules), [devkitPro build scripts](https://github.com/devkitPro/buildscripts), and [devkitPro package history](https://github.com/devkitPro/pacman-packages/commits/master/) — target flags, ELF-to-DOL conversion, toolchain routes and version observations (checked 2026-11-10 UTC; MEDIUM, live repository branches may move).
- [Apple OpenGL guidance](https://developer.apple.com/documentation/Apple-Silicon/porting-your-macos-apps-to-apple-silicon) and [Khronos MoltenVK](https://github.com/KhronosGroup/MoltenVK) — OpenGL deprecation and Vulkan-over-Metal portability subset (checked 2026-11-10 UTC; HIGH for platform statements).

## Gaps and Reopen Conditions

- The owner has not selected the first milestone, minimum supported OS/CPU set, exact GameCube profile, or homebrew route. This research proposes a small matrix but does not turn it into a support commitment.
- The CMake 3.24 minimum, compiler minimums, fixture toolchain revisions, and package/license provenance need validation when implementation and fixture admission are planned.
- Renderer choice remains deliberately deferred until GX scope, correctness oracle, host targets, and measured throughput requirements exist. Direct3D was not separately evaluated in this bounded pass.
- No builds, tests, fixture downloads, or protected-content acquisition were performed for this stack review.

---
*Stack research for: GameCubicle*  
*Researched: 2026-11-09 local*
