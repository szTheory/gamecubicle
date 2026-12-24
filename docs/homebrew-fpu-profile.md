# The floating-point profile (`homebrew-fpu-1`)

## Scope and non-claims

`homebrew-fpu-1` (`GC_PROFILE_HOMEBREW_FPU`, profile id 8, created only through `gc_create_homebrew_ex`) is the
eighth and newest profile of the core. It is additive over `homebrew-cpu-1` (profile 7): everything profile 7
has is unchanged, and it adds the `GC_CAP_FPU` capability (bit value 65536). The capability sum is 130679 (the
CPU profile's 65143 plus 65536); the legacy sums 7, 1543, 7719, 7735, 15927, 15991, 32375 and 65143 are
unchanged, and profiles 0 to 7 refuse every form and register this profile adds exactly as before.

Every rule below is spec-derived where a public source fixes it and otherwise a labeled project rule, and the
whole profile is hardware-unverified: agreement between the C code and the independent integer model shows
rule-following, not hardware accuracy, which is all it shows. What is not claimed:

- no paired singles: the `ps_*` arithmetic, `psq_l` and `psq_st`, the gather and store quantizer registers
  (GQR), HID2 and every paired-single move is absent and refused;
- no `fres`, `frsqrte`, `fsqrt` or `fsqrts`: the reciprocal and reciprocal-square-root estimates and the square
  roots are refused, and the devkit supplies a binary64 Newton `sqrtf` instead (see below);
- no trigonometric or other libm: `sin`, `cos`, `atan2` and the rest are not provided and not exercised;
- no libogc or SDK startup: a freestanding guest that passes says nothing about library code, a boot path or
  any game;
- no hardware timing: time is model ticks of retired work, never hardware cycles;
- no retail compatibility and no Deck qualification: nothing here was compared with a console or a handheld PC.

## Registers and state

The profile adds 32 64-bit floating-point registers (FPRs) and the floating-point status and control register
(FPSCR). It also adds a read-only inspector, `gc_read_float_registers`, that returns a frozen 264-byte struct:
`struct_size` at 0, `fpscr` at 4, `fpr[32]` at 8. Each register holds its full 64-bit contents; `ps0` is the
high 32 bits and `ps1` is the low 32 bits, so a value produced by a single-precision form appears in the high
half. `gc_registers` keeps its original size and layout; the float state is reported only through the new
struct. MSR[FP] is set at reset and preserved across external exception entry (a documented deviation from the
750CL entry-clear rule, so a handler can execute floating-point forms); a guest `mtmsr` or `rfi` that would
clear MSR[FP] is refused with no mutation.

## Forms

The profile admits 49 rows: 32 single-format rows carried over from the Phase-50 surface and 17 double-specific
rows. Each is admitted per form, never per opcode class; reserved fields and update forms with `rA = 0` still
refuse some words of an admitted class.

Single-format rows (32):

| Group | Forms |
|-------|-------|
| single loads and stores | `lfs`, `lfsu`, `lfsx`, `lfsux`, `stfs`, `stfsu`, `stfsx`, `stfsux` |
| single arithmetic | `fadds`, `fsubs`, `fmuls`, `fdivs` |
| single fused multiply-add | `fmadds`, `fmsubs`, `fnmadds`, `fnmsubs` |
| moves, select and round | `fneg`, `fabs`, `fnabs`, `fmr`, `fsel`, `frsp` |
| conversion | `fctiw`, `fctiwz` |
| compare | `fcmpo`, `fcmpu` |
| FPSCR | `mcrfs`, `mffs`, `mtfsf`, `mtfsfi`, `mtfsb0`, `mtfsb1` |

Double-specific rows (17):

| Group | Forms |
|-------|-------|
| double loads and stores | `lfd`, `lfdu`, `lfdx`, `lfdux`, `stfd`, `stfdu`, `stfdx`, `stfdux`, `stfiwx` |
| double arithmetic | `fadd`, `fsub`, `fmul`, `fdiv` |
| double fused multiply-add | `fmadd`, `fmsub`, `fnmadd`, `fnmsub` |

Every other word is refused before any state changes: `fsqrt`, `fsqrts`, `fres`, `frsqrte`, `fcfid`, `fctid`,
`fctidz`, `frin`, `friz`, `frip`, `frim`, `lfiwax`, `lfiwzx`, every `ps_*` form, `psq_l` and `psq_st`, the
GQR, HID2 and HID4 registers, every privileged form and every word the inventory does not list.

## Behavior

- Rounding follows FPSCR[RN] for the four rounding modes; the C core performs no host floating-point
  arithmetic and computes every result from integer kernels.
- NaN payloads are preserved through the move and select forms and are propagated by the arithmetic rules.
- Denormal operands and results follow the frozen model; the profile does not flush denormals to zero.
- A single store (`stfs`) truncates the double register to binary32 and writes that word; a single load (`lfs`)
  widens the binary32 word to binary64 with no FPSCR change. Neither touches the status bits.
- The double fused multiply-add forms round once, exactly: the product and addend are aligned in a wide
  integer intermediate and a single rounding produces the result, not two roundings.
- An enabled floating-point exception condition (FEX set) refuses the instruction with no mutation; the sticky
  status bits are still recorded for non-enabled conditions. Once FEX is set, every later arithmetic,
  conversion and compare form refuses even when it raises no new condition, while the FPSCR moves still
  retire and may leave FEX set. NI is stored but inert.
- `stfiwx` stores the low 32 bits of the register word. Every FPU load and store (`lfs`/`lfsu`/`lfsx`/`lfsux`,
  `stfs`/`stfsu`/`stfsx`/`stfsux`, `lfd`/`lfdu`/`lfdx`/`lfdux`, `stfd`/`stfdu`/`stfdx`/`stfdux` and `stfiwx`)
  accepts cached RAM only; the uncached alias and the interrupt profile's low physical alias fault with no
  mutation, the same FPU-only narrowing of the integer word policy that every form here uses. A refused or
  faulting word changes no FPR, FPSCR, CR, MSR, RAM or guest time.

## The hard-float devkit

The guest recipe adds exactly `-mfloat-abi=hard` and `-ffp-contract=off`; `-ffast-math`, `-Ofast`,
`-msoft-float`, `-mfloat-abi=softfp`, `-mhard-float`, `-maltivec` and `-mabi=altivec` are forbidden. The v1.5
recipe stays byte-identical: the new recipe is recorded in `fixtures/fpu-oracle/recipe-fpu.json`, whose compile
list is the frozen v1.5 list plus those two flags and whose `forbidden` list names the rest.

The devkit layer under `fixtures/fpu-oracle/workloads/kit/` supplies:

- a binary64 Newton `sqrtf`: it scales the input by exact powers of four into `[1,4)`, runs the Newton iteration
  on `double`, and scales the result back by exact powers of two, so the binary32 result is within one unit in the
  last place of the exact square root over the finite positive range. It uses no `fsqrts` and no `fsqrt`;
- `printf` and `atoi` shims. The `printf` shim walks the integer argument list and prints `<float>` for a `%f`,
  `%g` or `%e` conversion, so there is no float printf and no `va_arg(double)`; the workload code never needs
  one;
- the workload `start.s` and `link.ld`: `start.s` calls `gc_run_ctors` (which walks `__init_array_start` to
  `__init_array_end`) before `main`, stores `main`'s return value as the result status and writes the magic word
  last; `link.ld` puts `__init_array_start`/`__init_array_end` around `KEEP(*(.init_array))` and
  `KEEP(*(.init_array.*))` in the data segment and places the result block at `0x80F00000`. These are the
  frozen `devkit/start.s` and `devkit/link.ld` plus the constructor walk, not a new startup path.

64-bit integer-to-double and double-to-integer conversion is forbidden and documented: the four compiler
builtins `__floatdidf`, `__floatundidf`, `__fixdfdi` and `__fixunsdfdi` are rejected by a build and symbol
scan. A workload that needs a 64-bit conversion must not rely on this profile.

## The two workloads

Two rights-cleared workloads run through the machine on profile 8. Code, expected values and any generated image
carry separate rights and provenance records in `fixtures/fpu-oracle/workload-results.json`; upstream source and built guests stay local. The render fixture retains the independently generated image.

- Handmade Math subset (CC0-1.0): the vector and arithmetic category set, measured at 8 registered categories,
  60 tests and 127 registered covercases. The guest guards those counts before running, then reports
  `60/60 tests passed overall, 0 failures` with the check words 8 / 60 / 127 / 0. No trigonometric function is
  exercised.
- skeeto/mandel-simd scalar `mandel.c` (Unlicense, commit `1e9cf34`): the scalar path runs at 8 x 8 x 16 and
  emits a 192-byte image through the result-block log. The independent host-build digest is
  `0c720accca302531e03205e017629ac1a6684a258196775edcb054aa615adbe2`, and its sorted distinct byte values are
  `[3, 5, 6, 7, 8, 9, 14]`. The guest must match the digest byte for byte; the emulator run is compared to that
  independent expectation, never used to define it.

## Gekko FP hardware quirks and limits

The model is spec-derived, not hardware-exact. Agreement with the independent integer
model establishes conformance to its rules. The treatment of Gekko double is inference
because the public sources leave some binary64 edge cases unspecified. The model omits
the 25-bit operand rounding quirk of `fmul(s)` and the exact tables for `fres` and
`frsqrte`.

The refused forms include `psq_l`, `psq_st`, `fres`, `frsqrte`, square root
instructions, 64-bit integer-to-double conversions and every unlisted word. The
profile has no paired singles or GQR support. An enabled floating-point exception condition
refuses the instruction with no mutation. The devkit uses the SysV ABI, not the libogc EABI.
It provides no float printf or trigonometric libm functions.

These results carry no libogc/SDK, hardware, retail or third-party GameCube compatibility claim.

## The third-party render

The frozen 192-byte skeeto iteration buffer supplies the visible third-party float
output. The replay test groups equal first-channel values within each RGB row and
scales each run 4x horizontally. Four GX batches draw 37 quads on the fixed 32x12
surface. The bottom four rows stay black. Profile 8 copies the surface to the XFB
and the test compares the native `gc_read_video` capture with an independently
derived 768-byte YUYV frame. Flipping bit zero of the first buffer byte must change
the frame. The record retains the hashes and frozen expectation. Built guests stay local.

A separate local run changed one bit of the first matching single-precision addition
result at guest address `0x800042a4`, from 1.0 to 0.5. The guest completed with a
different image. The native replay matched the independently derived changed frame
and rejected the original. The canonical test uses the frozen image and byte control.

## Verification inventory

Run in both canonical lanes (`python3 tools/check.py --build-dir build` and the same with
`--build-dir build-sanitizers --sanitizers`). The `fpu_api` inventory is the measured case list of
`tests/fpu_api.c`; the offline controls run without a build, a fetch or a network.

| Test | What it covers |
|------|----------------|
| `fpu_api` | the inspector seam, the profile-8 tracer, the profile-7 refusals, the address and update-alias policies, the extreme FMA alignment, the refusal class and one case per supported single and double form |
| `cpu_sweep_api` | the live 231-word sweep over `fixtures/fpu-oracle/sweep-verdicts.txt`: 49 accepts and 182 refusals over profile 8, all refused over profile 7, with independent per-form keys and a wrong-key-table control |
| `cpu_fuzz_api` | the seeded fuzz over the single- and double-form corpus, with the FPR, FPSCR and MSR digest and the measured non-vacuity floors |
| `fpu_phase50_controls` | the live profile-8 sweep line, the frozen profile-7 line and the wrong-verdict, wrong-key-table and wrong-leak controls |
| `fpu_render_api` | profile 8 GX replay, native YUYV capture and wrong-result control |
| `fpu_render_controls` | independent derivation and eight planted faults |
| `fpu_workload_controls` | the offline workload record: the separate rights sections, the pinned counts and digests, the upstream notices, and eleven planted faults |

The float workload is non-gating: bounds are measured, and a miss is recorded rather than fixed by editing a
frozen bounds file. No Deck sitting and no cost verdict is claimed.

## Sources

Facts are taken from the PowerPC processor manuals cited by the CPU and interrupt profile documents, from the
public profile documents of this repository, and from the pinned upstream trees recorded in
`fixtures/fpu-oracle/upstream.json`. The model is the frozen integer oracle; its agreement with the C code shows
rule-following, not hardware accuracy. See [the CPU profile](homebrew-cpu-profile.md) and
[the interrupt profile](homebrew-int-profile.md) for the instruction and exception background this profile
inherits.
