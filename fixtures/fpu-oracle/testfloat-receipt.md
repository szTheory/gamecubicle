# Berkeley TestFloat/SoftFloat 3e development differential receipt

This receipt records a development-time differential between Berkeley TestFloat 3e /
SoftFloat 3e and the project model in `tools/fpu_reference.py`. TestFloat and SoftFloat
are not dependencies, are not linked, and are not committed. No TestFloat output became
a committed expected value.

## Tool identity

- TestFloat release: 3e
- TestFloat source commit: `06b20075dd3c1a5d0dd007a93643282832221612` (the official
  Release 3e commit in the Berkeley mirror)
- TestFloat archive SHA-256: `38ea6ca7727ba5f22f53cf35128bb74cc5fde9ffbb02d87b01a7499e9e25f122`
- SoftFloat release: 3e
- SoftFloat source commit: `f74b1e48110ac3a27dd49b787d164e55e42d81d1` (the official
  Release 3e commit in the Berkeley mirror)
- SoftFloat archive SHA-256: `24a169613b2d005cc2b4f6d28d8e0d9af67913b7182c772eb22c6afea6a2518a`
- License: BSD-3-Clause for both packages; the `COPYING.txt` of each archive was read
  and checked before the build.

Both archives were fetched from the Berkeley GitHub mirrors named by the TestFloat
documentation, verified by SHA-256, and unpacked into a temporary directory outside the
repository. Nothing was vendored, linked into the project, or committed.

## Build

- Compiler: Apple clang version 21.0.0 (clang-2100.1.1.101), target
  arm64-apple-darwin25.6.0
- Make: GNU Make 3.81
- SoftFloat build directory: a copy of `build/template-FAST_INT64` with specialization
  8086, `LITTLEENDIAN 1`, built with the host compiler.
- SoftFloat build flags: `-DSOFTFLOAT_FAST_INT64 -DSOFTFLOAT_ROUND_ODD
  -DINLINE_LEVEL=5 -DSOFTFLOAT_FAST_DIV32TO16 -DSOFTFLOAT_FAST_DIV64TO32 -O2`
- TestFloat build directory: a copy of `build/template` with `PLATFORM` set to the
  SoftFloat build directory and the native compiler as the linker.
- TestFloat build flags: `-DFLOAT16 -DBFLOAT16 -DFLOAT64 -DEXTFLOAT80 -DFLOAT128
  -DFLOAT_ROUND_ODD -DLONG_DOUBLE_IS_EXTFLOAT80 -O2`
- Generated program: `testfloat_gen`; `-seed 1`; `-forever` (which selects level 2)
  with a bounded 200-case prefix per operation and mode. `-forever` was required because
  `-n` enforces per-operation minima up to 6,133,248 for FMA.

## Operations and case count

- Operations: f32_add, f32_sub, f32_mul, f32_div, f32_mulAdd, f64_add, f64_sub,
  f64_mul, f64_div, f64_mulAdd, f64_to_f32, f32_to_f64, f32_le, f32_lt, f32_eq,
  f64_le, f64_lt, f64_eq, f32_roundToInt, f64_roundToInt (20 operations).
- Case count: 16,000 generated, 15,632 compared, 368 excluded by the NaN rule. Each
  of the 20 operations was run under all four rounding modes with 200 cases per mode.

| Operation | Compared | Excluded | Generated |
|---|---:|---:|---:|
| f32_add | 784 | 16 | 800 |
| f32_sub | 784 | 16 | 800 |
| f32_mul | 784 | 16 | 800 |
| f32_div | 780 | 20 | 800 |
| f32_mulAdd | 776 | 24 | 800 |
| f64_add | 800 | 0 | 800 |
| f64_sub | 800 | 0 | 800 |
| f64_mul | 800 | 0 | 800 |
| f64_div | 796 | 4 | 800 |
| f64_mulAdd | 788 | 12 | 800 |
| f64_to_f32 | 596 | 204 | 800 |
| f32_to_f64 | 796 | 4 | 800 |
| f32_le | 784 | 16 | 800 |
| f32_lt | 784 | 16 | 800 |
| f32_eq | 784 | 16 | 800 |
| f64_le | 800 | 0 | 800 |
| f64_lt | 800 | 0 | 800 |
| f64_eq | 800 | 0 | 800 |
| f32_roundToInt | 796 | 4 | 800 |
| f64_roundToInt | 800 | 0 | 800 |
| **Total** | **15,632** | **368** | **16,000** |

## Rounding and flags

- Rounding modes: near_even (RN, FPSCR 00), minMag (RZ, 01), min (RM, 11),
  max (RP, 10). Each mode was generated separately with the matching TestFloat flag.
- Tininess: `-tininessbefore`, matching the PowerPC before-rounding rule.
- NaN checking: off. `testfloat_gen` was not run with `-checkNaNs`; every case with a
  NaN operand or a NaN result is excluded instead of compared.

## Comparison

Each generated case was compared with `tools/fpu_reference.py`. Arithmetic, FMA,
`frsp` (`f64_to_f32`), `lfs` (`f32_to_f64`) and the compares use the model's public
`expect`/`run` seam: the TestFloat operands are placed in the FPRs or memory, the
instruction word is the model's own admitted encoding, and the result and the five
sticky exception bits (XX, UX, OX, ZX, VX) are compared as integer bit patterns and
FPSCR bits. No host floating point is used in the comparison.

`f32_roundToInt` and `f64_roundToInt` have no admitted PowerPC instruction: `frin`,
`friz`, `frip` and `frim` are refused forms in this profile. Those two operations were
therefore compared against the model's exact integer rounding kernel (`_to_int` plus
`round_pack`), not an instruction form, and their exception flags were not compared.
This is the only operation whose comparison does not use the instruction seam.

## Exclusion rule

Excluded from the comparison:

- any case with a NaN operand or a NaN result, and
- any `inf x 0` FMA whose addend is a qNaN.

A NaN divergence is expected because PowerPC selects a payload and the model's
generated QNaN differs from SoftFloat's default NaN. Every excluded case was counted;
no excluded case was used as an expected value.

## Divergences

- Divergences: none. 15,632 compared cases produced 0 divergences, so no manual
  resolution was required.

The differential also checked the comparison harness itself: an initial FMA operand
ordering error and an initial signed-zero error in the `roundToInt` kernel comparison
were harness defects, not model or TestFloat divergences; both were corrected before
this receipt was written, and the rerun above is the recorded result.

## No committed values

No TestFloat or SoftFloat output became a committed expected value. The generated
cases were written only to a temporary directory outside the repository and are
deleted; only this receipt is committed.
