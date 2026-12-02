---
phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
plan: "04"
subsystem: si
tags: [public-api, pad, rumble, refusal-matrix, draft-test]

requires:
  - phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
    provides: poll schedule, rumble record in gc_si and the pad_api draft with the frozen model (17-01 to 17-03)
provides:
  - public pad API in the header (GC_PAD_PORTS, gc_pad_device, gc_pad_motor, button macros and mask, gc_pad_port, gc_pad_output, gc_set_pad_port, gc_read_pad_output)
  - si_host_set, the one setter shared by the public call and the Phase 16 private seam, with the NONE transition
  - draft cases pad_set_contract, pad_set_refusals, pad_port_isolation, pad_output_motor, pad_output_refusals
affects: [17-05, 17-06]

requirements-completed: [PAD-01, PAD-02]

model_order:
  model_commit: 6b2574c623e408d4f5a7e29e8a391e337b2acaa8
  first_src_commit: 784ce70

tech-stack:
  added: []
  patterns:
    - "Public gate order copied from gc_read_video: NULL, capability before the caller struct_size is read, exact size, port, value fields, one commit"
    - "Poisoned-argument matrix with a snapshot of hash, ticks, registers and a RAM window before and after every refusal, plus a good retry per bad field"
    - "Expected rumble records are shared static trip tables built from oracle tags, one tag id per literal"

key-files:
  created: []
  modified:
    - include/gamecubicle/gamecubicle.h
    - src/machine.c
    - src/si.h
    - tests/pad_api_draft.c

key-decisions:
  - "The seam needed no raw-store path for NONE: no Phase 16 case stores nonzero bytes under device 0 (the one device-0 call, in tests/si_api.c, passes zero axes), so gc_test_si_set_pad and gc_set_pad_port both call si_host_set and a NONE store is canonical for both"
  - "The two motor-level phrases sit on the gc_pad_output.motor member comment (one line each); the enum comment does not repeat them, so grep -cF is 1 for each"
  - "The draft stores every host pad through the public call; the private seam is used only to prove the two setters store the same state"

patterns-established:
  - "Refusal rows are counted and pinned (40 set rows, 26 read rows) so a dropped row fails the case"

duration: 55min
completed: 2026-12-02
status: complete

actuals:
  tokens: 12800
  tasks: 3
  commits: 3
plan_head_before: ccd9f05246c844922a35d2d0557475933b4849be
plan_head_after: a2fb9b66abd183018eaaae31545e5d3a33044ec8
---

# Phase 17 Plan 04: Public pad API and rumble output Summary

**`gc_set_pad_port` and `gc_read_pad_output` are public with frozen 24-byte layouts, a copied gate order and one setter shared with the private seam; five draft cases prove the contract, 66 refusal rows, four-port isolation and the rumble record against the oracle, with two new exported symbols and nothing else.**

## Final header declarations

```c
#define GC_PAD_PORTS 4u
typedef enum gc_pad_device { GC_PAD_NONE = 0, GC_PAD_STANDARD = 1 } gc_pad_device;
typedef enum gc_pad_motor { GC_PAD_MOTOR_STOP = 0, GC_PAD_MOTOR_RUMBLE = 1, GC_PAD_MOTOR_BRAKE = 2 } gc_pad_motor;
/* GC_PAD_LEFT 0x0001 ... GC_PAD_START 0x1000, GC_PAD_BUTTON_MASK 0x1F7F, each UINT32_C(...) */
typedef struct gc_pad_port { uint32_t struct_size, flags, device, buttons; int8_t stick_x, stick_y, c_x, c_y;
                             uint8_t trigger_l, trigger_r; uint16_t reserved; } gc_pad_port;      /* 24 bytes */
typedef struct gc_pad_output { uint32_t struct_size, motor, generation, reserved; uint64_t change_tick; } gc_pad_output; /* 24 bytes */
gc_status gc_set_pad_port(gc_machine *machine, uint32_t port, const gc_pad_port *pad);
gc_status gc_read_pad_output(const gc_machine *machine, uint32_t port, gc_pad_output *out);
```

The block comment states the exact `struct_size`, both refusal orders and statuses, atomicity between calls, latest set wins, same-value no-op, NONE storing a canonical empty pad, the rumble record semantics (level is the truth, generation a loss detector, change tick 0 when nothing changed since create or reset), that hosts stop haptics on any non-running status, and that pads persist across reset and load. The `motor` member comment carries `normalized level (0 stop, 1 run, 2 stop-hard)` and `guest byte 3 and any other value read as stop`, one line each (count 1 each). The header keeps `spec-derived, hardware-unverified` and `no SI interrupt delivery` and names no `gc_test_` symbol (count 0). `check.docs()` passes.

## Static assertions (src/machine.c, beside the gc_video_info ones)

`sizeof(gc_pad_port) == 24` with offsets device 8, buttons 12, stick_x 16, c_y 19, trigger_l 20, trigger_r 21, reserved 22; `sizeof(gc_pad_output) == 24` with motor 4, generation 8, reserved 12, change_tick 16; and the constants (`GC_PAD_PORTS == GC_SI_PORTS`, the enum values, `GC_PAD_BUTTON_MASK == GC_SI_HOST_BUTTON_MASK`).

## Implementation

- `src/si.h`: `si_host_set(gc_si *, gc_si_host *, port, device, buttons, axes, now)`. Device 0 stores zero buttons and axes and, when the port's level is not stop, calls `si_motor_deliver(.., 0, now)` (generation + 1, change tick now); a NONE set at stop changes nothing.
- `src/machine.c`: `gc_set_pad_port` (NULL, `GC_CAP_INPUT` before `pad->struct_size`, exact size, port, flags, reserved, device, buttons, then one commit; sticks `(uint8_t)((int)v + 128)`, triggers unchanged, `now` is `m->ticks`) and `gc_read_pad_output` (NULL, capability, exact `out->struct_size`, port, then the whole struct written with reserved 0). `gc_test_si_set_pad` keeps its prototype and refusals and calls `si_host_set`.
- Raw-store path for NONE: not needed (see key-decisions). `tests/si_api.c` and `tests/si_transfer_api.c` are unchanged and pass.

## Draft cases (all in tests/pad_api_draft.c, both configurations)

| Case | Checks | What it proves |
|------|--------|----------------|
| pad_set_contract | 5656 | sizes, 11 field offsets and 5 output offsets, 12 button macros and the mask, enum values equal oracle tags; wire bytes at -128, -1, 0, 127 (sticks and c-sticks) and the stick word positions (`pad_wire_sticks_pad1`); triggers independent of the click bits over four combinations; NONE (four no-response outcomes, `nopad_*` words) and STANDARD (the four oracle words); latest set wins; same-value set keeps the hash; NONE is one state (hash equals a fresh machine) and the public setter and private seam store the same state; four sets pass no guest time (ticks and registers equal); sets legal after a sticky fault and with no budget; a TSTART after a set returns the new bytes; INBUF unchanged until a poll |
| pad_set_refusals | 414 | 40 rows: 15 capability rows (synthetic, flat, VI; garbage and good struct, bad port; NULL pad), 3 NULL rows, 22 bad-field rows (struct_size 0, 23, 25, 48, max; port 4, 5, max; flags 1, 0x80000000; reserved 1, 0xFFFF; device 2, max; buttons 0x80, 0x2000, 0x4000, 0x8000, 0x10000, 0x80000000, 0x11F7F, max), each unchanged in hash, ticks, registers and a 64-byte RAM window, each followed by a good call that succeeds and changes the hash |
| pad_port_isolation | 1402 | four distinct stores and four motor commands at one poll: each INBUF pair and each rumble record equals its own oracle value; a set on port 0 changes only port 0's words at the next poll and no record; a NONE set on port 1 changes only port 1's record |
| pad_output_motor | 11071 | poll path (run, same level, byte 3 store invisible until the poll, stop gen 2, stop-hard gen 3), TSTART path (change tick is the storing instruction's tick, 33 and 93), other command words (0x41, mode 2, command 0x00: record kept, refusals counted), NONE set (gen + 1 at the set tick, second NONE no bump, no change at the next poll), EN clear, EN = 0 for two fields, lock (record kept while the poll is skipped, stop delivered after release), sticky fault keeps the level, reset zeroes all ports, reserved reads 0 |
| pad_output_refusals | 280 | 26 rows: 15 capability rows, 3 NULL rows, 5 struct_size rows, 3 port rows, poisoned out bytes, hash, ticks, registers and RAM unchanged; reads idempotent and legal before any poll |

The oracle check reports only `SI_REF_MISSING` lines (94 ids still missing for later plans: lifecycle, split-invariance and partition tags, one row), no mismatch.

## Lane, timing and symbols

| Evidence | Result |
|----------|--------|
| Task 1 normal lane (`17-04-t1-normal.json`) | passed, stages `["16a","16b"]`, inventories si_api 6 and si_transfer_api 6, 12.8 s wall |
| Final normal lane (`17-04-normal.json`) | passed, same stages and inventories, sanitizers false, 22.6 s wall |
| Normal `pad_api` | 9 cases passed, about 0.1 s |
| ASan/UBSan `pad_api` | 9 cases passed, 0.9 s wall |
| Targeted ctest (si_api, si_transfer_api, time_mmio_api, video_api, allocation_api) | 100% passed out of 5 |
| Exported symbols vs `symbols-base.txt` (20 names) | exactly `gc_read_pad_output` and `gc_set_pad_port` added (22 names); no `gc_test_` in the header or the normal archive |

Host load average 10 to 16 during all runs (other work on the machine). `tests/pad_api.c` does not exist and `add_test(NAME pad_api ` count is 0 (stage 17 not landed).

## Controls run (each restored, source touched and rebuilt)

Thirteen implementation mutants each fail a named case: wire bias 127 (contract, isolation, poll cases), capability check after struct_size (set refusals), NONE storing raw bytes (contract), NONE not stopping the motor (contract), NONE always bumping the generation (contract, isolation, motor), a partial store before a button refusal (set refusals), set port bound off by one (set refusals), read port bound off by one (output refusals), read change tick 0, read generation + 1, read capability after struct_size (output refusals), set tick 0 for the NONE transition (isolation, motor), triggers swapped (contract, isolation, poll cases). A changed tag literal gives `SI_REF_MISMATCH` (generation 3 for `rumble_poll_f2p1_port0_generation`; `pad_btn_l_click` 0x20) and the oracle check no longer counts as missing-only. The mutation harness first showed stale results because the build treated a same-second restore as up to date; it now waits between write and build and asserts a rebuild.

## Model-first order check

`model_commit` 6b2574c is an ancestor of the first src commit 784ce70, not the reverse; no oracle commit exists after it, so no model amendment was needed. `tools/check.py`, `fixtures/original-sum.json` and `src/vi.h` equal the phase base. Task 1's plan verify passes only after the header is committed (its last clause requires the committed header to differ from the phase base), which it did at 5a83507; all three plan verify commands pass as written under bash.

## Deviations from Plan

None - plan executed as written. No plan verify defects. Two notes: (1) the oracle has no vector with trigger 255 and its click bit clear, so trigger independence is proved with the oracle's own pads (clicks set with trigger 0, trigger 255, 1 and 0xFE, clicks clear) plus a relation over four click and trigger combinations (the INBUFL trigger bytes equal the stored triggers and the click bits equal the stored click bits), no new literal; (2) the NONE-set-on-port-1 check in `pad_port_isolation` and the 0x00-command row of `pad_output_motor` have no oracle tag, so they assert relations (generation + 1 at the set tick, record unchanged). `.planning/state.json` was modified before this plan and is not part of any task commit.

## Known Stubs

None.

## Threat Flags

None. The only new surface is the two public calls and the shared setter; T-17-12 to T-17-17 are mitigated and covered by the matrices, the isolation case, the layout static assertions and the symbol and header checks above.

## Self-Check: PASSED

- include/gamecubicle/gamecubicle.h, src/machine.c, src/si.h and tests/pad_api_draft.c present; commits 5a83507, bc46605 and a2fb9b6 are ancestors of HEAD; tests/pad_api.c does not exist.
