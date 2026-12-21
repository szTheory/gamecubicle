# PowerPC QEMU probe receipt

This receipt records the QEMU probe for a PowerPC 750CL guest. QEMU was not available on
the development host, so this receipt records an explicit unavailability and its
limitation. No QEMU result is claimed and no QEMU run was fabricated.

## Probe command

The exact probe commands were:

```
command -v qemu-system-ppc qemu-ppc qemu-system-ppc64
brew list --versions qemu
```

The intended follow-up probe, had a PowerPC system emulator been present, was:

```
qemu-system-ppc -cpu help
qemu-system-ppc -cpu 750cl -M ppce500 ... (a small guest performing fadds)
```

## Observed result

- `qemu-system-ppc`: not found.
- `qemu-ppc`: not found.
- `qemu-system-ppc64`: not found.
- `brew list --versions qemu`: no installed version reported.

## CPU model

No actual `-cpu` model could be selected. In particular, the `750cl` and `750` PowerPC
CPU models were not available to probe, so the receipt names no CPU model and claims no
PowerPC-specific behaviour.

## QEMU version and license

- QEMU version: unavailable; no QEMU binary or source was used.
- QEMU is distributed under GPL-2.0. No QEMU binary or source is committed, linked or
  vendored by this project; this receipt is the only QEMU-related artifact.

## Operations and case count

- Operations intended: a small guest performing `fadds`, comparing the result and the
  FPSCR bits with the model.
- Case count: 0. No QEMU case was run.

## Limitation

The QEMU differential is unavailable. PowerPC-specific NaN selection, FPSCR sticky and
derived bits, and the conversion edge cases are therefore not independently checked by
QEMU in this plan. The TestFloat/SoftFloat differential and the host-C differential
cover the arithmetic result bits and the standard exception flags, but neither covers
PowerPC-specific behaviour. This is a recorded limitation, not a pass.

## Divergences

- Divergences: none, because no QEMU case was run.

## No committed values

No QEMU output became a committed expected value. No generated case and no QEMU binary
or source is committed.
