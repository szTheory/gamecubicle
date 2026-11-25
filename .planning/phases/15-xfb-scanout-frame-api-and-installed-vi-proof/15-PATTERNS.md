# Phase 15: XFB scanout, frame API and installed VI proof - Pattern Map

**Mapped:** 2026-11-25
**Files analyzed:** 27 new/modified
**Analogs found:** 25 / 27 (all analog paths verified git-tracked; no mirror paths)

Reading note: the "Locked Decisions" copy inside 15-RESEARCH.md still carries the pre-research sentence "page-offset bit honored per register / fixtures 512-byte aligned". 15-CONTEXT.md (line 29) already holds the corrected rule (top-left flag and x-offset govern both parities, all 24 bits used). Plan against CONTEXT.md.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match |
|---|---|---|---|---|
| `include/gamecubicle/gamecubicle.h` (mod) | public API | request-response | same file, `gc_guest_time` block 147-164 | exact |
| `src/vi.h` (mod: `vi_boundary` returns int, `vi_scan_geometry`) | model/helper | transform | same file `vi_latch` 109-124, `vi_boundary` 143-161 | exact |
| `src/machine.c` (mod: latch buffer, `video_latch`, 2 API fns, sites) | service | event-driven + request-response | same file: `gc_read_guest_time` 638-648, `create_homebrew` 331-345 | exact |
| `tests/video_api.c` (new) | test | request-response | `tests/time_mmio_api.c` | exact |
| `tools/video_reference.py` (new) | utility (oracle) | transform | `tools/time_reference.py` | exact |
| `fixtures/vi/vi_guest.c` (new) | guest source | file-I/O (MMIO + RAM) | `fixtures/surface/surface.c` (+ draft `fixtures/vi-probe/vi_guest.c`) | role-match |
| `fixtures/vi/start.s`, `link.ld` (new) | config | - | `fixtures/surface/start.s`, `link.ld` | exact |
| `fixtures/vi/recipe.json`, `oracle.json`, `admission.json`, `fixture.elf` (new) | fixture evidence | - | `fixtures/surface/*` | exact |
| `tools/build_vi.py` (new) | utility (admission) | batch | `tools/build_surface.py` + `tools/probe_vi.py` | exact |
| `tests/allocation_api.c` (mod) | test | request-response | same file 165-245 | exact |
| `tests/time_mmio_api.c` (mod: 7687 pins) | test | - | same file 35, 172, 175 | exact |
| `tools/time_reference.py` (mod: line 550 cap tag) | utility | - | same file | exact |
| `tools/check.py` (mod, one batched edit + one `--admit`) | config/gate | batch | same file (time_* inventory) | exact |
| `tools/package_check.py` (mod) | gate | batch | same file surface route | exact |
| `consumer/main.c` (mod: `--vi` route) | consumer | request-response | same file `surface()` 132-248 | exact |
| `CMakeLists.txt` (mod) | config | - | same file `time_mmio_api` 103-110, sanitizer 143-151 | exact |
| `docs/homebrew-vi-profile.md`, `qualification.md`, `libfuturo-fit.md`, `homebrew-profile.md`, `README.md` (mod) | docs | - | same files | exact |
| `tools/bench.py` / `bench_advance.c` (optional VI workload) | utility | batch | same files | role-match |

## Pattern Assignments

### `include/gamecubicle/gamecubicle.h` (public API, additive)

**Analog:** same file. Enum to append to (18-21), cap already defined (line 51), size-prefixed struct and refusal comment (147-164).

```c
typedef enum gc_status {
    GC_OK, GC_INVALID_ARGUMENT, GC_OUT_OF_MEMORY, GC_UNSUPPORTED_CAPABILITY,
    GC_MALFORMED_CONTENT, GC_UNSUPPORTED_CONTENT        /* append GC_BUFFER_TOO_SMALL (6), GC_NO_FRAME (7) */
} gc_status;
#define GC_CAP_VIDEO UINT32_C(32)                       /* already present; reported only by homebrew-vi-1 */
/* ... gc_read_guest_time comment style: "The caller sets struct_size first. ... NULL arguments or
 * struct_size < sizeof(gc_guest_time) return GC_INVALID_ARGUMENT with the output untouched" */
typedef struct gc_guest_time { uint32_t struct_size; ... uint64_t ticks; uint64_t timebase; } gc_guest_time;
gc_status gc_read_guest_time(const gc_machine *machine, gc_guest_time *out);
```

Rules: keep `extern "C"` guards (lines 7-9), so static assertions go in `src/machine.c` and `tests/video_api.c`, never the header. Text to edit: line 81 ("On error, caller output parameters and machine state are unchanged." add the one `GC_BUFFER_TOO_SMALL` carve-out), line 141 ("Invalid ranges/arguments preserve output and state."), lines 105-114 (`gc_create_homebrew_ex` comment), line 123 ("homebrew-vi-1 adds GUEST_TIME|MMIO"), and keep the `check.py` `TIME_PHRASES` ("never hardware cycles", "model_version") present. Deviation from analog: video requires `struct_size == sizeof` (exact), not `<` as `gc_guest_time` does.

### `src/vi.h` (helper)

**Analog:** same file. Pure, pointer-free, `static inline`, masks from the table.

`vi_boundary` change (143-153): `static inline void` becomes `static inline int`, returning 1 only inside the field branch; refresh stale comment at 138 ("a later plan latches the picture base here"):
```c
static inline void vi_boundary(gc_vi *v) {
    const uint64_t at = v->next_tick;
    ++v->half_line; ++v->frame_half_line;
    if (v->half_line == v->field_len) {
        v->parity ^= 1u; v->half_line = 0; ++v->fields;
        if (!v->parity) v->frame_half_line = 0;
        vi_latch(v);
    }
```
New `vi_scan_geometry(const gc_vi*, parity, ram_size, out)`: copy the field-decode style of `vi_latch` (115-124: read `v->r[off >> 1]`, mask, range-check, fall back, comment each project-defined choice). Register rows it reads (do not change them): VTR `r[0x00>>1]` bits 13:4, DCR `r[0x02>>1]` bits 0,2,3,9:8, TFBL hi/lo `0x1C/0x1E` (POFF bit 12, x-offset 11:8, address 23:16), BFBL `0x24/0x26`, stride `r[0x48>>1]` (WPL 14:8, STD 7:0), HSR `r[0x4A>>1]` bit 12. Do NOT add fields to `gc_vi` (its `vi_reset` uses a positional initializer `(gc_vi){{0}, 0, 0, ...}` at line 128 and silently zeroes new members only if the list is updated). Do not reuse machine.c `mapped()` (virtual-address window helper).

### `src/machine.c` (latch + API + sites)

**Analog:** same file; every edit site has an adjacent precedent.

**Allocation/free pair** (28-31): `gc_owned_free(NULL)` leaves the outstanding count alone, so free `m->video` unconditionally.
```c
static void gc_owned_free(void *p) { if (p) --allocation_outstanding; free(p); }
```
**Struct flags** (51-54): behavior reads flags copied at create, never profile ids. Add `uint8_t *video; gc_video_info video_info; uint8_t video_valid;` beside `timed, windows`; `gc_machine` is `calloc`ed (336), so flat/synthetic get NULL/0 for free.

**Descriptor row** (96-100, row 3 at 99): `{GC_HOMEBREW_VI_PROFILE, GC_HOMEBREW_CAPS | GC_CAP_GUEST_TIME | GC_CAP_MMIO | GC_CAP_VIDEO, 1, 1, 1}`; gate the allocation on `row->caps & GC_CAP_VIDEO`.

**Constructor** (331-345): attempt order is payload 1 (in `prepare_homebrew`), machine 2, RAM 3, latch 4. Move the `row` lookup (340) above the RAM allocation; on latch failure free ram, payload, machine:
```c
m->ram=gc_owned_malloc(GC_HOMEBREW_RAM_SIZE);
if (!m->ram) { gc_owned_free(plan.payload); gc_owned_free(m); return GC_OUT_OF_MEMORY; }
```
**Destroy / reset** (303-307, 251-269): `if (homebrew_family(m)) { gc_owned_free(m->ram); gc_owned_free(m->plan.payload); }` add `gc_owned_free(m->video)`; in `gc_reset` after `vi_reset(&m->vi);` (267) add `m->video_valid = 0;` only (no allocation, no pointer swap). `gc_load_homebrew` (359-367) needs no edit: `prepare_homebrew` runs before `gc_reset`, so a failed replacement keeps frame and serial.

**Boundary site** (617) is the only caller; capture before the call, latch after:
```c
if (m->timed && m->ticks >= m->vi.next_tick) vi_boundary(&m->vi);
/* becomes: */
const uint64_t at = m->vi.next_tick; const unsigned parity = m->vi.parity;
if (vi_boundary(&m->vi) && m->video) video_latch(m, parity, at);   /* GC_NOINLINE static */
```
`GC_NOINLINE` macro is at 74-78. `field_serial` = `m->vi.fields` after the call; `latch_tick = at`.

**API function pattern** (638-648, fixed refusal order, capability before the size is read):
```c
gc_status gc_read_guest_time(const gc_machine *m, gc_guest_time *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    gc_status status=gc_require_capabilities(m,GC_CAP_GUEST_TIME);
    if (status!=GC_OK) return status;
    if (out->struct_size<sizeof(gc_guest_time)) return GC_INVALID_ARGUMENT;
    *out=(gc_guest_time){(uint32_t)sizeof(gc_guest_time),GC_TICKS_PER_SECOND,GC_TICKS_PER_RETIRED,
        GC_TIME_MODEL_VERSION,m->ticks,m->ticks / GC_TICKS_PER_TIMEBASE};
    return GC_OK;
}
```
Video adds, in order: `struct_size != sizeof` -> INVALID_ARGUMENT; `!m->video_valid` -> `GC_NO_FRAME`; then (read only) buffer rule modeled on `gc_read_memory` (649-653): `(size && !out)` becomes `cap != 0 && buf == NULL`; `cap < required_bytes` -> `GC_BUFFER_TOO_SMALL` after writing `*info`; success copies `required_bytes` from `m->video`, or `memset(0)` for a flagged blank.

**Static assertions** for layout (`sizeof == 48`, `offsetof` 32/40, enum values 5/6/7, cap 32) go in this file with `_Static_assert` as vi.h does at 41-46.

### `tests/video_api.c` (test, new)

**Analog:** `tests/time_mmio_api.c` (2138 lines). Copy structure, not content.

**Header contract and tag rule** (1-18): file comment states independence rule and the two command lines `python3 -I tools/video_reference.py --check tests/video_api.c` / `--self-test`; literals carry `/* ref:vid_... */` (one tag per id).

**Macros / state** (24-27, 45-46):
```c
#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
static unsigned checks; static const char *active = "time";
```
**Program building** (48-110): copy the `OP_D`, `LIS/ORI/STH/LHZ/LWZ/STW/CMPWI/BDNZ/BLT/B/MTCTR` encoder macros, `LADDR`, `put`, `dol_image` (256-byte header + words, 1024-byte buffer, at most 64 words; the video cases need a data-section variant: header section slots at `0x00`/`0x48`/`0x90` offsets as `dol_image` writes text), `build_ex(words,count,profile,&m)` through `gc_create_homebrew_ex`. Advance helper `advance_to` (123-133) with guard loop; split-invariance cases use budgets 1, 17, 4096 (see `vi_split_invariance` ~1793-1827).

**Poison-fill refusal postcondition** (136-139):
```c
static void poison(gc_guest_time *t, uint32_t size) { memset(t, 0xa5, sizeof(*t)); t->struct_size = size; }
```
Generalize for `gc_video_info` + a 0xA5-filled buffer; one table row per argument combination naming which statuses may write `*info` (OK, and BUFFER_TOO_SMALL for read only).

**Static asserts in test** (151-157): `_Static_assert(sizeof(gc_video_info) == 48 ...)`, `offsetof` 32/40, `GC_BUFFER_TOO_SMALL == 6`, `GC_NO_FRAME == 7`, `GC_CAP_VIDEO == 32`.

**Fuzz seam** (1829-1946, `FUZZ_SEED`, xorshift `next_input` 1859-1863, `fz_address`, `fz_pointer`, `fz_op`, `fz_build`, `fuzz_run` 1951): copy the generator but target VI base/stride/width/DCR/VTR/HSR halves and a data-section RAM pattern; per-run assertions are invariants plus per-latch hash across budgets (4096, 17, some at 1); add non-vacuity counters (the long-campaign gate at 1844-1849 is the precedent).

**Controls and main table** (2086-2138): `wrong_result()` returns 42 after printing a fixed marker; `main` prints the strict JSON inventory `{"ndebug":..,"cases":[{"name","checks","status"}]}` and `failed |= rc || !checks`:
```c
if (argc == 2 && strcmp(argv[1], "--wrong-result") == 0) return wrong_result();
printf("{\"ndebug\":%s,\"cases\":[", ndebug);
printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}", i ? "," : "", active, checks, rc ? "failed" : "passed");
```
Add `--wrong-buffer` and `--wrong-byte` flags the same way. Case names are fixed by the research list (`VIDEO_REQUIRED`, 12 names).

### `tools/video_reference.py` (oracle, new)

**Analog:** `tools/time_reference.py`. Copy: module docstring with the two command lines (1-23); `sys.dont_write_bytecode`, explicit-path `sys.path.insert` and `import forms_reference as isa` (33-36); `require()` (39-41); instruction builders (102-135); register layout table `VI_HALVES` (166-205, already has `tfbl_hi` with `poff` bit 12, `hofs` 8..11, `addr_hi` 0..7 and `stride` `std`/`wpl` fields: reuse its field names for geometry decode); `Derived` + tag dict + `all_tags()` cache (1003-1014); `known_answers()` (1017-1044); tag regex and `check_text` (1047-1085); `self_test` with flipped-literal / renamed-tag / duplicated-tag mutations (1088-1124); `main` with `--check` / `--self-test` and one-line `*_REF_ERROR` boundary (1127-1143). Marker names to mirror: `TIME_REF_PASS vectors=N tags=M`, `TIME_REF_SELFTEST_PASS cases=N known_answers=M` -> `VID_REF_...` (check.py validates with a regex). New content with no analog: closed-form geometry (R1/R2 tiers), band spec read from `fixtures/vi/oracle.json`, FNV-1a-64 (standard basis `0xcbf29ce484222325`).

### `fixtures/vi/*` (guest source, startup, linker script)

**Analogs:** `fixtures/surface/surface.c`, `start.s`, `link.ld`; draft barrier macros in `fixtures/vi-probe/vi_guest.c` 62-64 and volatile MMIO pointer style at 42.

`start.s` (copy verbatim, rename the C entry to `vi_main`):
```
.section .text.start,"ax",@progbits
.globl _start
_start:
    lis 1, 0x8001
    ori 1, 1, 0
    bl compiled_main
idle:
    b idle
```
`link.ld` pattern (PHDRS per section, `. = 0x80003100` text, `.input` PROGBITS, `NOLOAD` outputs, `__stack_reservation_start = 0x8000f000`, `ASSERT(SIZEOF/ADDR)` size and adjacency assertions, `/DISCARD/` list). Add `.xfb_a 0x80100000` and `.xfb_b 0x81000000` as NOLOAD with `ASSERT(ADDR(.xfb_b)+SIZEOF(.xfb_b) <= 0x81800000)` and each size 614,400.

Guest source style: `#include <stdint.h>` only; `volatile uint32_t palette[...] __attribute__((section(".input"), aligned(4))) = {...literal words...}`; loader-cleared `NOLOAD` outputs; completion mailbox word; no libc. Compile constraints and the vetted skeleton are in 15-RESEARCH.md R5 (noinline `fill_row`, 32-bit DI0 read with `(int32_t)w < 0`, bounded poll, constant base-register halves). The draft's register indices are placeholders: use the real byte offsets from `src/vi.h` 59-92.

`recipe.json` / `oracle.json` / `admission.json`: same keys as the surface files (`schema`, `argv`, `environment`, `libraries`; oracle `ancestry`, geometry, palette words, addresses, mailbox, `stack_reservation`). `oracle.json` is written and committed before the guest is run through the emulator.

### `tools/build_vi.py` (admission, new)

**Analog:** `tools/build_surface.py`, importing it read-only (pattern already used by `tools/probe_vi.py` 44-46 and `probe_argv` 368-372).

Reuse by import: `strict`, `equal`, `read`, `sha`, `run`, `TOOLCHAIN`, `FLAGS`. Derive argv by substitution, as `probe_argv` does:
```python
flags = list(build_surface.FLAGS)
require(flags[-4:] == ['-o', 'surface.elf', 'start.s', 'surface.c'], 'pinned argv shape')
return flags[:-4] + ['-o', PRODUCT_NAME, 'start.s', 'vi_guest.c']
```
Copy-trim: module constants (`FIXTURE`, `PRODUCT_SHA`, `SOURCE_NAMES`, `RECIPE`, `ORACLE`, `RIGHTS` 21-81), `NATIVE_REQUIRED`/`CONTROL_REQUIRED` (94-107; use the 12 `video_*` names), `expected()`/`validate()` (263-287), `validate_report` (289-317), `generated`/`header`/`generation`/`enrolled`/`prepare` (319-366), `rebuild` (379-418), `main` with `--check|--generate|--rebuild --archive|--self-test` and the `*_PROOF_PASS` receipt (420-473). Add the cut gate from `tools/probe_vi.py`: `analyze(words)` (248-283) and `cut_verdict` (285-297) with `CUT_SEMANTIC_MAX = 10`, `CUT_TOTAL_MAX = 12` (91-92), plus a subset-of-implemented-forms assertion.

### `tests/allocation_api.c` (modify existing pins)

**Analog:** same file. VI-profile-only changes; flat stays 3 / 1543. Pins (verified): 169 `caps=pi?7687u:1543u`; 172 `baseline==3`; 175 `index<=3`; 180-181 `gc_test_alloc_fail_at(4)` / `attempts()==3`/`baseline+3`; 218 `baseline==3`; 223, 231, 240 `7687u`. Loop template to extend:
```c
for(unsigned index=1;index<=3;++index) {
    gc_machine *out=sentinel;CHECK(gc_test_alloc_fail_at(index));
    CHECK(ex_create(profile,format,bytes,size,&out)==GC_OUT_OF_MEMORY && out==sentinel);
    CHECK(gc_test_alloc_attempts()==index && gc_test_alloc_outstanding()==baseline && unchanged(sentinel,&before)==0);
}
```
Make the bound `baseline` (4 for VI), arm one past the real attempts for the success case (5 for VI, 4 for flat). Extend `alloc_ex_lifecycle` (206-245) with a video step (query/read allocate nothing: `gc_test_alloc_fail_at(1)` then `gc_test_alloc_attempts()==0`; failed replacement keeps frame and serial). Keep `ALLOCATION_REQUIRED` names unchanged (no `check.py` exact-set edit).

### `tests/time_mmio_api.c`, `tools/time_reference.py` (pin edits)

`tests/time_mmio_api.c`: 35 `#define CAPS_VI 7687u /* ref:time_caps_vi */` -> `7719u`; 172 `gc_require_capabilities(vi, GC_CAP_VIDEO) == GC_UNSUPPORTED_CAPABILITY` -> `GC_OK`; 175 `CAPS_VI | GC_CAP_VIDEO` -> use a still-unsupported bit. `tools/time_reference.py:550` `d.add("time_caps_vi", flat | guest_time | mmio)` and the `== 7687` require (551) -> add `video = 32`. Both change in the same task or the reference stage fails.

### `tools/check.py` (one batched edit, then one `--admit`)

**Analog:** the `time_*` inventory. Copy per item:
- 28-29 `CTEST_REQUIRED` += `"video_api"`; add `VIDEO_REQUIRED` (12), `VIDEO_WRONG_RESULT` marker, `VIDEO_REFERENCE*` constants next to `TIME_*` (60-74).
- `validate_video_reference` / `video_reference_controls` / `video_reference_stage` copied from 400-457 (validator-only controls, changed-literal / dropped-tag / absent-script runs).
- `PACKAGE_REQUIRED` (30-40) += `vi_*` names from research R7.
- 598-601 `package_fixture_products()` += `"vi.elf": build_vi.PRODUCT_SHA`.
- 645-664 `validate_package_receipt`: strict key set `{"status","evidence","archive_sha256","header_sha256","fixture_sha256","producer_builds","consumer_builds","surface_output"}` += `"vi_output"` = `{"fields","bytes","fnv1a64"}` compared against an independent Python derivation (no retained file).
- 694-723 `producer_evidence` sources/artifacts, plus `producer_evidence_controls` (731) and stale-probe lists (~795-808).
- 908+ `canonical`: `build_vi.prepare/generation`, three `video_api` negative flags modeled on 1006-1010:
```python
time_exe = build / "time_mmio_api"
negative = run_process([time_exe, "--wrong-result"], timeout=10, separate_stderr=True)
if negative.returncode != 42 or negative.stdout or negative.stderr.strip() != TIME_WRONG_RESULT: raise ValueError(...)
```
 and add `"video_api"` to the sanitizer `link_files` tuple (951).
- `docs()` (181-206) required headings for the new doc sections.

### `tools/package_check.py` and `consumer/main.c` (`--vi` route)

**Analog:** the surface route in both files.

Consumer reader and load pattern (46-55, 132-171):
```c
static const char *read_fixture(const char *path,uint8_t *bytes,size_t cap,size_t *size) {...} /* reads cap+1, returns "open"/"read"/"size" */
...
if (reason) { fprintf(stderr, "CONSUMER_INPUT_FAIL route=SURFACE reason=%s\n", reason); return 2; }
if (size != 1080) { fputs("CONSUMER_INPUT_FAIL route=SURFACE reason=size\n", stderr); return 2; }
gc_status status = gc_create_homebrew(GC_CONTENT_ELF, image, size, &machine);
if (status == GC_MALFORMED_CONTENT || status == GC_UNSUPPORTED_CONTENT) { ...reason=load...; return 2; }
fprintf(stderr, "CONSUMER_CORE_FAIL route=SURFACE status=%u\n", (unsigned)status); return 1;
memset(image, 0, sizeof(image));
```
Differences: use `gc_create_homebrew_ex` with `{sizeof(o), 0, GC_PROFILE_HOMEBREW_VI, GC_CONTENT_ELF}`, caps `7719`, then `gc_query_video == GC_NO_FRAME`, loop `gc_advance(m, 4096, &p)` and on a new `field_serial` call `gc_read_video` into `static uint8_t frame[GC_VIDEO_MAX_BYTES]` (the surface route's `retired < 4096` loop at 175-203 is the bounded-loop precedent). Failure line style: `CONSUMER_VI_RESULT_FAIL reason=raw serial=1 offset=0 observed=17 expected=16` (cf. 218-221). No output file (no `fopen "wbx"` 233-245). Dispatch next to 250-253:
```c
if(argc>=2 && strcmp(argv[1],"--surface")==0) { if(argc!=4) {fputs("CONSUMER_INPUT_FAIL route=SURFACE reason=argument\n",stderr);return 2;} return surface(argv[2],argv[3]); }
```
`tools/package_check.py`: `fixture_names` (138) += `vi.elf`; `guest_outputs` (139) += `vi.elf`, `vi_fixture.h`; add `VI_LINE` beside `SURFACE_LINE` (38); copy the `surface_failure` helper (251-257), reader-bounds loop (N-1, N, N+1), wrong-result mutation of the first palette byte located through ELF program headers (~308-330), identity re-assertions before each positive run (`fixture_identities();installed_identity()`), positive run and stage evidence (~352-361), initial/relocated equality (`surface_output_identity`) and the receipt build (~377-392). No third consumer build (`consumer_builds == 2`); the `vi` run lives inside `consumer(...)`.

### `CMakeLists.txt`

**Analog:** surface generation (command with `DEPENDS` list) and `time_mmio_api` target (103-110, sanitizer lists 143-151).
```cmake
add_custom_command(OUTPUT "${GUEST_DIR}/vi.elf" "${GUEST_DIR}/vi_fixture.h"
  COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/build_vi.py" --build-dir "${CMAKE_CURRENT_BINARY_DIR}" --generate
  DEPENDS tools/build_vi.py fixtures/vi/... VERBATIM)
add_executable(video_api tests/video_api.c "${GUEST_DIR}/vi_fixture.h")
target_include_directories(video_api PRIVATE "${GUEST_DIR}")
target_link_libraries(video_api PRIVATE GameCubicle::gamecubicle)
set_target_properties(video_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
target_compile_options(video_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
add_test(NAME video_api COMMAND video_api)   # TIMEOUT 40 (comment the measured runtimes as line 108-109 does)
```
Add `video_api` to the sanitizer `foreach(target ...)` (143) and a `target_link_options(video_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)` line (151 pattern) in the SAME commit that creates the target. Install rules are unchanged (the header directory is installed whole).

### Docs

`docs/homebrew-vi-profile.md`: edit lines per research R9 (stale "ENB gates nothing", "no scanout", `7687`, "picture bases ... storage only" rows at 289 and 301 inside "Project-defined choices and conflicts"). Fourth deviation goes into the numbered list at 260-267 in the same plain style. Planted-mutant and equivalent-mutant table rows follow the format at 332-333. `docs/libfuturo-fit.md` "Boundary matrix" row `| Raw video | ... | None | ... |` (line 17 of the matrix) gets the implemented column filled. New headings must be added to `docs()` in `tools/check.py`.

## Shared Patterns

### Refusal order and no-write postconditions
**Source:** `src/machine.c:638-648`, `tests/time_mmio_api.c:136-139`. NULL -> capability (before reading caller-set size) -> size -> state; poison-fill tests prove untouched outputs. Apply to `gc_query_video`, `gc_read_video`, and their tests.

### Capability gating and static per-profile flags
**Source:** `src/machine.c:96-100, 378-382`. `gc_require_capabilities(m, GC_CAP_X)` is the single gate; behavior reads `m->timed`/`m->windows`-style flags, never profile ids.

### Bounded untrusted-offset arithmetic
**Source:** `src/machine.c:58-61` (`mapped`: subtract after compare, no wrap) and `alias_offset` 110-115 (range-check before any pointer). Apply to the XFB extent: `uint64_t` `base + (height-1)*step + row_bytes <= ram_size` before `m->ram + base`.

### Named inventories with failing controls
**Source:** `tests/time_mmio_api.c:2102-2138`, `tools/check.py:30-74, 1006-1010`, `tools/build_surface.py:94-107`. Exact name set in the C JSON report, enrolled in one Python set, validated by `check.py`; each negative flag exits 42 with an exact stderr marker.

### Tagged-literal independence
**Source:** `tools/time_reference.py:1047-1085`. Every spec-derived literal in the C test carries `/* ref:id */`; the Python script derives it from the oracle JSON and register layout, never from emulator bytes.

### Admission and one batched enrollment
**Source:** `tools/build_surface.py` + `tools/check.py` (`--admit`, digest of `fixtures/original-sum.json`). Edit `check.py` once, run `--admit` once; call edited functions directly inside the red window; no canonical run in it. New target joins sanitizer lists in the same commit.

### Planted mutants
**Source:** convention only (docs/homebrew-vi-profile.md:332-333; Phase 14 summaries 14-02/14-04). Scratch `git archive` copies, one textual replacement each, unmutated control first, logs gitignored; equivalents listed with reasons. No tracked harness exists to copy.

## No Analog Found

| File / Mechanism | Role | Data Flow | Reason |
|---|---|---|---|
| FNV-1a-64 in `consumer/main.c` and `tools/video_reference.py` | utility | transform | no hash code exists in consumer or reference tools (package digests use Python `hashlib`); write six lines in C and an independent Python implementation, standard basis `0xcbf29ce484222325` |
| Row-wise XFB copy into a machine-owned buffer (`video_latch`) | service | batch | no existing bounded RAM-to-RAM copy at a device boundary; nearest idiom is `gc_read_memory`'s checked `memcpy` and `gc_reset`'s segment copy (251-259); use RESEARCH.md "Code Examples" shape |
| Tearing / late-write control programs | test | event-driven | no existing test places a store relative to a latch tick; derive from `vi_one_deadline` (1428) / `vi_timing_closed_form` (1372) retired-count style and RESEARCH R6 timing numbers |
| Hand-assembled DOL with a data section | test | file-I/O | `dol_image` (94-102) only builds a text section; extend its header writer with one data slot (header offsets as in `tests/surface_api.c` `program_with_data` ~70-87) |

## Metadata

**Analog search scope:** `src/`, `include/`, `tests/`, `tools/`, `fixtures/surface`, `fixtures/vi-probe`, `consumer/`, `docs/`, `CMakeLists.txt`
**Files scanned:** about 30 (large files read by targeted ranges; `tests/time_mmio_api.c` 1-190, 1829-1960, 2085-2138)
**Tracked-source check:** all named analogs appear in `git ls-files`; none is a gitignored mirror
**Pattern extraction date:** 2026-11-25
