# Phase 5: Static ELF and transactional loader hardening - Pattern Map

**Mapped:** 2026-11-10  
**Files/work areas analyzed:** 10 likely additions/modifications (test-seam filenames are discretionary)  
**Close analogs found:** 8 / 10; no ELF parser or allocation-injection seam exists

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `src/elf.c` (new ELF reader) | utility | transform | `src/dol.c`, `src/load_plan.h` | partial; same plan seam, different format |
| `src/load_plan.h` (ELF parser declaration/shared plan helpers) | utility | transform | `src/load_plan.h` | exact for segment normalization and checks |
| `src/machine.c` (ELF dispatch/capability/commit behavior) | model/core | transform | `src/machine.c` | exact for shared reset/transaction seam |
| `include/gamecubicle/gamecubicle.h` (append ELF capability) | utility / public API | request-response | same header | exact for additive API/constants |
| Private allocator shim/header and allocation test executable (names TBD) | utility/test | request-response | `src/machine.c`, `CMakeLists.txt` | partial; no failure-injection code exists |
| `tools/build_dol.py` plus fixture outputs/goldens/admission | utility/config | batch, transform | same builder; `fixtures/original-dol-golden.json`, `fixtures/original-dol.json` | exact for deterministic fixture evidence |
| `tests/homebrew_api.c` (ELF and cross-format cases) | test | request-response | same test file | exact for native assertions and report style |
| `tools/check.py` / `tools/package_check.py` (expanded exact inventories and freshness) | utility/test | batch | same tools | exact |
| `CMakeLists.txt` (reader and private test target wiring) | config | batch | same CMake file | exact for strict C17/test/sanitizer setup |
| `docs/homebrew-profile.md` (ELF policy and qualification) | utility/docs | transform | same document | exact for profile contract and limits structure |

The phase names `src/elf.c` explicitly. Private allocator/test filenames and whether ELF goldens live in a separate file or an extended fixture record remain implementation choices. Keep the existing DOL bytes and its independently authored DOL expectations stable.

## Pattern Assignments

### ELF parser and normalized plan

**Analogs:** `src/dol.c:3-15` and `src/load_plan.h:5-53` (tracked).

- `src/load_plan.h:5-15` defines normalized segments with guest address, source file offset, file and memory lengths, owned-payload offset, executable-entry metadata, and entry/count/caps. ELF PT_LOAD records should normalize into this shared representation; do not leak ELF-specific fields into CPU state.
- `src/load_plan.h:20-42` uses subtraction-based file and guest range checks, validates capacity before adding, tracks total payload/mapped size, and rejects overlap. `:44-50` requires an aligned entry to cover one full file-backed word in an executable segment. Reuse `gc_plan_add`/`gc_plan_entry` after validating ELF-specific identity and flags.
- `src/dol.c:3-15` shows the format-reader shape: reject an oversized/truncated input, decode fields with `gc_be32`, skip empty entries, normalize nonempty sections, set entry, then return a content status. `src/elf.c` should be a sibling parser using these helpers; no existing parser establishes ELF identity, program-header, metadata-ignore, or PT_LOAD policy.

### Dispatch, reset, and transactional ownership

**Analog:** `src/machine.c:39-52,76-109,117-126` (tracked).

- `:39-52` clears the whole profile RAM, replays only owned file payload, leaves BSS/tails zero, then restores entry and machine state without allocating. Retain this single reset path for either homebrew format.
- `:76-87` dispatches format parsing, allocates the compact owned payload only after parsing succeeds, and copies admitted file spans. Add ELF as a parser branch here; preserve the order “parse completely, allocate/copy, then publish/commit.”
- `:89-109` is the constructor/replacement transaction. Constructors leave `*out` alone until success and clean up prior allocations on later failure. Replacement prepares a new plan before swapping it into the live instance, resets from the new plan, then frees the old payload. Preserve the existing DOL refusal and profile behavior while enabling ELF.
- `include/gamecubicle/gamecubicle.h:18-33,73-85` shows appended statuses, content-format values, profile constants, and capability declarations. `GC_CONTENT_ELF` already exists; append `GC_CAP_ELF_LOAD` as bit 1024 without changing legacy values or the synthetic capability mask, and document when it is available.

### Private deterministic allocation test variant

**Closest analogs:** allocation sites in `src/machine.c:54-67,76-109`; target/install/sanitizer wiring in `CMakeLists.txt:17-27,41-45,48-83` (tracked). No allocation-failure control exists yet.

The current production core calls `calloc`, `malloc`, and `free` directly for the machine, homebrew RAM, and compact payload. Add a private test-only wrapper seam around those ownership allocations, then compile the *same core source files* into a separate noninstalled test variant with bounded failure-countdown controls. Keep controls in a private header and the allocation executable; do not add them to the public header or installed `gamecubicle` target. `CMakeLists.txt:41-45` installs only `gamecubicle` and `include/gamecubicle`, which is the boundary to preserve. Extend the sanitizer target lists at `:74-82` so normal and private variants both receive real ASan/UBSan compile and link flags.

Build allocation cases around the actual allocation order in `src/machine.c:81-99`: compact payload, machine object, then 24 MiB RAM; replacement owns a candidate payload before swapping. Assert failed ownership operations preserve profile, all RAM/registers/terminal state, and future reset bytes. Use the private counter to assert `gc_reset` and inspectors perform zero allocations. The private injection seam has no source-code analog; implement its failure policy from Phase 5 D-08 and keep normal consumers linked to production code.

### ELF fixture, independent goldens, and generated outputs

**Analogs:** `tools/build_dol.py:30-110,112-160` and `fixtures/original-dol-golden.json`, `fixtures/original-dol.json` (tracked).

- `build_dol.py:30-110` caps input lines/words and implements only a small explicit mnemonic grammar. Extend this builder to emit ELF from the same unchanged mnemonic source; do not expand it into a general assembler.
- `:112-127` writes DOL bytes from fixed layout constants. Add a separate ELF writer with literal ELF/program-header constants and the D-06 layout: text at file `0x100`, guest `0x80003100`, 60 file/memory bytes, entry `0x80003104`; data at file `0x180`, guest `0x80004000`, 12 file bytes and `0x1010` memory bytes through `0x80005010`. Keep the original DOL product generation byte-for-byte stable.
- `:129-145` compares actual header/layout and encoded words to separately authored golden values plus independent semantic ancestry. Apply the same check to ELF header/program-header identity, two PT_LOAD mappings, payload, BSS, and expected semantics; builder output must never define its own oracle.
- `:147-160` generates both the binary and C header in the build tree and rejects missing/changed outputs in check mode. Add ELF binary/header outputs to this inventory and its build dependencies.
- `fixtures/original-dol-golden.json:1-7` separates words, layout, data, semantic result, and ancestry; `fixtures/original-dol.json:1-28` records source/builder/golden/product hashes, claims, commands, and observed tools. Extend the independent goldens/admission to cover ELF32 big-endian identity, program headers, segment mapping, and product while retaining exact DOL expectations and reviewing any hash/admission update.

### Native assertions, canonical inventories, and freshness

**Analogs:** `tests/homebrew_api.c:8-50,122-147,290-313`; `tools/check.py:28-33,272-351,316-328,402-437`; `tools/package_check.py:54-75` (tracked).

- `tests/homebrew_api.c:8-11` uses always-active named checks; `:21-50` asserts profile startup, zero-fill, independent mailbox/register values; `:122-147` snapshots full state and checks a refusal followed by reset/re-execution. Reuse these for ELF semantics, all sticky fault states, replacement, source-free/reset, and two-instance isolation. `:290-312` is the exact homebrew case/report inventory to extend while preserving the established DOL case names.
- Add ELF boundary cases for header/table/count/overflow, virtual/physical address pairs, alignment, overlap, file-backed executable entry, ignored section metadata, and zero tails; retain deterministic mutation and work caps in the fixed-seed campaign.
- `tools/check.py:28-33,272-307` makes each report's required names exact and rejects missing/extra/duplicate/skipped/zero-check cases. Keep the existing 12 synthetic, 10 homebrew, and 10 host-control cases independently required; add the ELF and allocation case inventory explicitly.
- `tools/check.py:316-328` binds tracked source hashes and generated artifact hashes; `:336-351` supplies stale/missing receipt controls. Add `src/elf.c`, private allocator/test files, ELF fixture files, the added CTest executable, and its generated products to both evidence tuples and freshness controls.
- `tools/check.py:402-437` verifies actual C17/sanitizer compile/link commands, exact CTest listing and results, report contents, and negative controls. Add the private variant/executable to CTest and sanitizer command inspection. `CMakeLists.txt:61-83` is the current generated-DOL/header and normal homebrew-test registration pattern.
- `tools/package_check.py:62-75` requires the exact producer CTest inventory, validates the native/homebrew reports and DOL freshness, then checks the installed normal archive. Extend its producer inventory and ELF freshness check while keeping one normal package proof; confirm allocator controls are absent from the production archive/install. The installed consumer remains synthetic-only until Phase 6.

### Profile documentation

**Analog:** `docs/homebrew-profile.md:27-55,57-102,104-122` (tracked).

The current contract documents ownership/refusal semantics, DOL parser subset/bounds, fixture lineage, canonical commands, exact inventory, and qualification limits. Add ELF identity/header/program-header/PT_LOAD/metadata rules and allocation/campaign evidence here, including empty PT_LOAD and ignored section-table policy. Keep external-producer and hardware claims explicitly unqualified. `:143-148` currently defers ELF and allocation proof to this phase, so update those statements after Phase 5 evidence is defined.

## Shared Patterns

### One plan and one commit/reset seam

**Sources:** `src/load_plan.h:5-50`; `src/machine.c:39-52,76-109`.  
Format readers validate and normalize; machine code owns payload, commits only complete candidates, and resets by clearing then replaying compact file bytes.

### Private evidence stays out of the public/install surface

**Sources:** `CMakeLists.txt:17-27,41-45,74-82`; `include/gamecubicle/gamecubicle.h:17-33`.  
Compile the injected-allocation variant separately from the production target. Keep private controls out of the public header and install set; instrument and execute both variants in sanitizer mode.

### Exact identities at every evidence layer

**Sources:** `tools/build_dol.py:129-160`; `tools/check.py:272-351`; `tools/package_check.py:60-75`.  
Check the ELF product against independent goldens, require exact report/CTest names, and bind new source/products into producer freshness receipts.

## No Analog Found

| File/role | Reason |
|---|---|
| `src/elf.c`: ELF32 parser | No ELF reader exists. Share `gc_load_plan` checks but implement only Phase 5's bounded ELF subset and explicit refusal policy. |
| Private allocator shim and allocation report executable | No deterministic allocator injection/report target exists. Use actual core sources and the established CMake test/sanitizer patterns, with controls excluded from production installation. |

## Metadata

**Analog search scope:** `src/`, `include/`, `tests/`, `tools/`, `fixtures/`, `docs/`, and `CMakeLists.txt`.  
**Tracked-source check:** Every named analog is git-tracked.  
**Pattern extraction date:** 2026-11-10.
