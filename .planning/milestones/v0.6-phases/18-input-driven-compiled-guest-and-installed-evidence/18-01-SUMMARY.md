---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "01"
subsystem: oracle
tags: [si, guest-model, oracle, tape, model-amendment]
status: complete
requires: ["18-00"]
provides:
  - "independent guest model, guest_timeline() and --tape-digest in tools/si_reference.py"
  - "si_guest_api.c oracle group (792 tags, one executed word-vector row)"
  - "fixtures/si/oracle.json literal tape and expectations, committed before any product"
  - "fixtures/si/si_guest.c, start.s, link.ld byte-identical to the amended deciding sources"
key-files:
  created:
    - fixtures/si/oracle.json
    - fixtures/si/si_guest.c
    - fixtures/si/start.s
    - fixtures/si/link.ld
  modified:
    - tools/si_reference.py
decisions:
  - "Tape set placement follows the derived timeline: half-line 100 of odd fields 1..13, one visible state per body 2..8"
  - "One set (port 2, body 8) sits one instruction before its poll so the wrong split can change the result"
  - "The wrong split leaves exactly that one set uncut; every other set is cut exactly"
  - "Rumble sampling convention: a latch for serial s sees every event at or before tick s x 8,108,100"
actuals:
  tokens: 17800
  tasks: 3
  commits: 3
plan_head_before: becf167aa7a06f779a3ea23c5db0c832e62095ab
plan_head_after: eefa1ca59e7c8b8ff6ab8f99789beae6d9c06b22
completed: 2026-12-02
---

# Phase 18 Plan 01: Guest model and literal tape oracle Summary

The independent Python guest model, the literal tape oracle and the byte-identical admitted guest sources now exist before any product: `python3 -I tools/si_reference.py --tape-digest` prints the digest the gate already calls, derived from the amended header comment algorithm (OUTBUF armed before SIPOLL), the poll rules and a literal tape, never from emulator bytes.

## Commits

| Task | Commit | Subject |
|------|--------|---------|
| 1 (tracer) | 0151685 | feat(18-01): model amendment: guest timeline, block draws, rumble records and --tape-digest |
| 2 | c2dc790 | feat(18-01): model amendment: full literal tape, reset-keeps-pads, partitions and six guest variants |
| 3 | eefa1ca | feat(18-01): copy the amended deciding guest sources into fixtures/si byte for byte |

Every commit touching tools/si_reference.py since the phase base (e0de117) carries `model amendment`; the oracle commits touch only tools/si_reference.py and fixtures/si/oracle.json. No src, include, tests, CMakeLists.txt, consumer, tools/check.py or fixtures/original-sum.json change; fixtures/si/fixture.elf and admission.json do not exist.

## Key results

- `--tape-digest` (deterministic across runs, stderr empty): `{"bytes": 5836800, "fields": 19, "fnv1a64": "015c5382976e4725", "rumble_fnv1a64": "1c7eb80bd0d93265"}`. The pixel digest was cross-checked once against a plain byte loop over the concatenated 19 x 307,200 bytes (equal; 11,776 nonzero bytes).
- Self-test: `SI_REF_SELFTEST_PASS cases=54 known_answers=45` (HEAD base was 34 / 39).
- Guest sources: fixtures/si/si_guest.c sha256 `829bfe20a5a527b9d504775a4b0a70e14a686bd5d1c168d33d1371eef1eb7849` equals `deciding_source_sha256` and differs from `initial_source_sha256`; start.s and link.ld keep da117313... and dea1beea.... `--check-doc docs/homebrew-si-profile.md`: SI_REF_DOC_PASS conflicts=15.
- Canonical normal lane (`tools/check.py --build-dir build`) after the last commit: passed, 11.3 s wall, load average about 4.3 (log in build-phase18/18-01-t3-normal.log, not committed).

### Tag vocabulary of the si_guest_api.c group (names later plans must use)

792 tags, all `[a-z0-9_]+`; decimal unless noted (hex w32/w64 in brackets).

- Constants: `guest_poll_word` [0x00F602F0], `guest_arm_word` [0x00400300], `guest_entry` [0x80003100], `guest_xfb_a` [0x80100000], `guest_xfb_b` [0x81000000], `guest_row_words` 320, `guest_group_words` 2560, `guest_field_ticks` 8108100, `guest_halfline_ticks` 15444, `guest_frames` 8, `guest_waits` 9, `guest_fields` 19, `guest_bytes` 5836800, `guest_field_bytes` 307200, `guest_fnv1a64` [w64], `guest_rumble_fnv1a64` [w64].
- Tables: `guest_band_{0..3}`, `guest_palette_{00..31}` [hex], `guest_row_offset_{00..31}`.
- Tape (28 tuples, index `KK` 00..27): `guest_tape_KK_tick|port|device|buttons|sx|sy|cx|cy|tl|tr`. `device` 1 standard, 0 none; `buttons` is hex; `sx sy cx cy` are WIRE bytes (signed value + 128, 0..255), because the tag grammar has no negative literals; a none set carries zeros.
- Block draws (frame 1..8, port 0..3): `guest_draw_{frame}_{port}_column|group|word` (word hex). Buffer is B for odd frames, A for even.
- Rumble per latched serial 01..19 and port: `guest_rumble_{SS}_{port}_motor|generation|change_tick` (motor level 0 stop, 1 run, 2 brake).
- Timeline: `guest_displayed_{SS}` (0 = A, 1 = B), `guest_completed_{SS}` (bodies completed at that latch).
- Mailbox: `guest_mailbox_frames`, `guest_mailbox_samples_{port}`.
- Reset: `guest_reset_first_serial`, `guest_reset_draw_{port}_column|group|word`, `guest_reset_{port}_steady|final_motor|generation|change_tick`, `guest_reset_samples_{port}`.
- Partitions: `guest_partition_{nominal|fine|mixed|wrong}_budget|calls`, `guest_partition_mixed_seed` [hex], `guest_wrong_set_port|set_tick|landing_tick|changed_port|first_serial_bytes|first_serial_rumble`.

The C test must carry every one of these tags exactly once (`check_text` demands the full set); 18-05 should generate them from `--tags --file si_guest_api.c`.

### Vector row

`guest_arm_poll`: four OUTBUF stores of 0x00400300, the SIPOLL store of 0x00F602F0, reads of SIPOLL, OUTBUF 0 and OUTBUF 3 (26 words; trace tags `guest_arm_poll_sipoll`, `_outbuf0`, `_outbuf3`, `_words`, `_seg0_words`).

### Tape (ticks, 0-based fields; a set is at half-line 100 of the field unless noted)

| Field | Tick | Body that reads it | State |
|-------|------|--------------------|-------|
| 1 | 9,652,500 | 2 | S2 neutral on ports 0-3 |
| 3 | 25,868,700 | 3 | corners: (-128,-128) p0 with A, (-128,127) p1 with B, (127,-128) p2 with A+B, (127,127) p3 |
| 5 | 42,084,900 | 4 | triggers: p0 R analog 0x80 click clear, p1 L analog 0x80 click clear, p2 analog 0 with both clicks set (0x0060), p3 0x7F boundary |
| 7 | 58,301,100 | 5 | buttons: p0 all 0x1F7F, p1 A, p2 B, p3 X+Y+Start (0x1C00) |
| 9 | 74,517,300 | 6 | four ports differing in every field (p3 right trigger 0xFF: motor 1) |
| 11 | 90,733,500 | 7 | new states on ports 0-2; port 3 set to NONE (held) |
| 13 | 106,949,700 / 113,235,405 | 8 | ports 0-1 at half-line 100; port 2 at tick 113,235,405, ONE INSTRUCTION before its half-line 507 poll (113,235,408) |
| 15 | 123,165,900 | none (after body 8) | port 3 reattached; delivers its stale motor at the field 15 half-line 507 poll (tick 129,451,608) |

Latched fields: 19 (serial 19 is the first after the final stop reaches the output record). Final mailbox samples per port: 7, 7, 7, 6 (port 3: bodies 2..6 fresh, body 7 pending RDST, body 8 none).

### Timeline notes (18-01 first-attempt executor notes versus `guest_timeline()`)

All nine notes were re-derived by the model from the amended header algorithm, the poll rules and the tape. None was refuted. Record: build-phase18/18-01-notes.json (not committed).

| Key | Note | Derived | Status |
|-----|------|---------|--------|
| poll_halflines | [15, 507] | [15, 507] | confirmed |
| first_poll_field | 1 | 1 | confirmed |
| body_poll_fields | [1,3,5,7,9,11,13] | same | confirmed |
| wrap_ticks | 16,216,200 x j, j = 1..9 | same | confirmed |
| displayed_buffers | AABBAABBAABBAABBAAA | same | confirmed |
| bodies_completed | min(8, floor((s+1)/2)) | same | confirmed |
| fields | 19 | 19 | confirmed |
| tape_set_fields | [1,3,5,7,9,11,13,15] | same | confirmed |
| disconnect | pending 7, no RDST 8, reattach field 15 | same | confirmed |

Two additions to the notes that the model made visible (not refutations): every kept high word from body 2 on carries bit 30 (the error latch set by the field 1 half-line 15 poll while all ports were still NONE), harmless to the draw (only bits 25:24, 15:10 and 7:3 are used); and the pending-RDST body 7 on port 3 reads bits 31:30 both set.

### Rumble records

Derived and hand-authored agree for all 19 serials x 4 ports. Events: delivery ticks 48,880,260 (p0 run, p1 brake), 65,096,460, 81,312,660, 90,733,500 (NONE stop of port 3, at the set tick), 97,528,860, 113,745,060, 129,451,608 (stale redelivery after reattach) and the final stop 146,177,460. Final generations: p0 4, p1 6, p2 4, p3 4.

### Reset, partitions, wrong split

- Reset keeps the final pads: draws of frames 2..8 are identical per port; rumble first moves at serial 3 (p1 run, p2 brake at tick 16,447,860) and stops at serial 19 (generation 2).
- Partitions: `nominal` (4096), `fine` (17), `mixed` (seed 0x2F6B1D93, cap 4096), all cutting at every set; call counts 12,541 / 3,020,669 / 25,198. `wrong` (4096) leaves only the near-poll set uncut: it lands at tick 113,246,208 after the poll; the model derives that only port 2 changes, the first changed pixel serial is 17 and the first changed rumble serial is 15.

### Timing (build-phase18/18-01-timing.json)

`--self-test` 0.167, 0.174, 0.171 s; `--tags --file si_guest_api.c` 0.056-0.057 s; `--tape-digest` 0.039-0.040 s; load line `4.73 9.65 10.57`. All far under 3 s; Decision 6 needed no later amendment (the zero-run FNV path and a single byte build were in from Task 1).

### Project-defined items the model labels (spec-derived, hardware-unverified)

Constants the comment algorithm cannot fix, asserted by the model (`run_guest`): setup retires fewer than 500 instructions; a body starts its SI accesses within 100 retired instructions of a wrap; the flip follows within 20; a body retires fewer than 20,000 instructions and overlaps no poll or set; one pass of the bounded wait retires at least 3 instructions so no wait can time out; frame wraps fire at the start of every frame after the first (the DI0 compare is not evaluated at tick 0); the field-end latch snapshots the base registers and the rumble record at the latch tick; the 8 x 8 block write is a store of 8 words per row for 8 rows with the palette word. The chroma pairs (0x60/0xa0, 0xa0/0x60, 0x50/0x50, 0xb0/0xb0) are literal data in the oracle, tied to the 32 palette words by the Y rule.

## Deviations from Plan

### Disagreements between an authored literal and the model

None. Every hand-authored table (draws, rumble, mailbox, reset, partitions, wrong-split serials) agreed with the model on the first run; the self-test drift controls (palette, draw, rumble, reset, partitions) and two live oracle mutations (a tick moved to a non-multiple of 3, a draw column changed) each fail as designed.

### Design choice within the plan (not a rule deviation)

- The plan's Decision 5 says the wrong partition has "one set one call late across a poll tick" while Decision 2 places every set mid-field. A set at half-line 100 can never be one call (12,288 ticks) from a poll, so one set (port 2, body 8) was placed at poll tick minus 3 (still between the half-line 15 and 507 polls), and the wrong partition leaves exactly that set uncut. A first version of the model left every set uncut; it also shifted the NONE stop tick (a second changed port), so it was narrowed to the one set. Recorded here so 18-05 uses the narrow form.
- `--rows --file si_guest_api.c` and the verify greps need no change. All three Task verify commands passed as written (run with bash; each only after its commit). No verify defect.

## Earlier attempt (blocked, superseded)

The first 18-01 attempt stopped before Task 1 because the Phase 16 draft guest never armed OUTBUF, so every poll was refused and the guest ignored all input. Plan 18-00 fixed the guest (compile 2 of 3), re-probed it and amended the SEAM-02 pins; this attempt modeled the amended source. The first attempt's timeline arithmetic (fields 8,108,100 ticks, polls at half-lines 15 and 507, wraps from tick 16,216,200, body j reading field 2j-3, the 19-field latch count, the zero-run FNV idea) was confirmed in full by the derivation above.

## Known Stubs

None. (The draft header comment "draft, not admitted" stays in fixtures/si/si_guest.c on purpose: editing it would void the amended SEAM-02 digest binding; 18-03 records why in the admission and 18-10 in the docs.)

## Threat Flags

None. oracle.json is parsed by a strict stdlib loader (duplicate keys, non-finite and float values and files over 1 MiB are refused; each refusal is a self-test case); no network, auth or file-access surface was added.

## Self-Check: PASSED

- Files present: tools/si_reference.py, fixtures/si/oracle.json, fixtures/si/si_guest.c, start.s, link.ld.
- Commits 0151685, c2dc790, eefa1ca are ancestors of HEAD; `git rev-list --count becf167..HEAD` is 3 at SUMMARY time.
- Verify commands of Tasks 1, 2 and 3 exit 0; self-test passes; the canonical normal lane passes with stages 16a, 16b, 17.
- ORACLE-02 and GUEST-02 are intentionally not marked complete: ORACLE-02 closes with the docs and qualification plans (18-10, 18-11) and GUEST-02 needs the native tests of 18-05 and 18-08.
