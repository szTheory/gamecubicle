# Host-C development differential receipt

This receipt records a development-time differential between the host C floating-point
implementation and the project model in `tools/fpu_reference.py`. The host C program was
written and built outside the repository. No host output became a committed expected
value.

## Tool identity

- Compiler: Apple clang version 21.0.0 (clang-2100.1.1.101), target
  arm64-apple-darwin25.6.0
- Build command: the host compiler with `-O2 -std=c11 -ffp-contract=off -frounding-math
  -fno-fast-math -Wall -Wextra`, linked with the system math library.
- The four required flags are present exactly: `-ffp-contract=off`, `-frounding-math`,
  `-fno-fast-math` and the host math library link. `-ffp-contract=off` prevents FMA
  contraction; `-frounding-math` makes the compiler honour the dynamic rounding mode;
  `-fno-fast-math` keeps IEEE semantics.
- Rounding modes: `fesetround` with `FE_TONEAREST`, `FE_TOWARDZERO`, `FE_UPWARD` and
  `FE_DOWNWARD`, corresponding to near_even/RN, minMag/RZ, max/RP and min/RM.

## Operations and case count

- Operations: f32_add, f32_sub, f32_mul, f32_div, f32_mulAdd, f64_add, f64_sub,
  f64_mul, f64_div, f64_mulAdd, f64_to_f32, f32_to_f64 (12 operations).
- Case count: 928 generated, 884 compared, 44 excluded by the NaN rule.

| Operation | Compared | Excluded | Generated |
|---|---:|---:|---:|
| f32_add | 76 | 4 | 80 |
| f32_sub | 80 | 0 | 80 |
| f32_mul | 80 | 0 | 80 |
| f32_div | 68 | 12 | 80 |
| f32_mulAdd | 68 | 4 | 72 |
| f64_add | 76 | 4 | 80 |
| f64_sub | 80 | 0 | 80 |
| f64_mul | 80 | 0 | 80 |
| f64_div | 68 | 12 | 80 |
| f64_mulAdd | 64 | 8 | 72 |
| f64_to_f32 | 56 | 0 | 56 |
| f32_to_f64 | 88 | 0 | 88 |
| **Total** | **884** | **44** | **928** |

## Comparison

The C program reads integer operand bit patterns, performs the operation with the host
FPU under the requested rounding mode, and prints the result bit pattern and the sticky
exception flags. The comparison is entirely on integers: the model is called through its
public `expect`/`run` seam with the model's own admitted instruction word, and the result
and the XX, OX, ZX and VX sticky bits are compared. No host float is used to compare
values.

Operations: add, subtract, multiply, divide and FMA in both binary32 and binary64, plus
`f64_to_f32` (model `frsp`) and `f32_to_f64` (model `lfs`).

## Exclusions

- Any case with a NaN operand or a NaN result is excluded.
- Underflow-flag comparisons are excluded. Host underflow is after-rounding (detected
  after rounding), while the PowerPC rule is before rounding. The result bits are still compared; only
  the underflow flag is omitted. No other flag is omitted.
- No excluded case was used as an expected value.

## Divergences

- Divergences: none. 884 compared cases produced 0 divergences, so no manual
  resolution was required.

One harness defect was found and corrected before this receipt: the operand format for
the conversion cases was initially taken from the result format, which misclassified
some binary64 operands when checking for NaNs. It was a harness defect, not a model or
host divergence; the corrected run above is the recorded result.

## No committed values

No host output became a committed expected value. The C program, the generated cases and
the comparison harness were written to a temporary directory outside the repository and
are deleted; only this receipt is committed.
