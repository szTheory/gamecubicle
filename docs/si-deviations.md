# homebrew-si-1: deviations, limits and source log

This page lists what the `homebrew-si-1` input route leaves out or decides by project rule, and what was read
to decide it. It is the public counterpart of [the SI profile document](homebrew-si-profile.md) and
[the qualification record](qualification.md). Every statement is bounded by the evidence that exists: the
admitted guest, a literal tape, an independent Python model and the installed pad route show that the code
follows the rules written down here. They do not show that the rules match a console.

The four limits that frame every result below, each on one line:

- spec-derived, hardware-unverified
- rule-following, not hardware accuracy
- no SI interrupt delivery on homebrew-si-1 or earlier profiles (the interrupt profile `homebrew-int-1` is described in [its own document](homebrew-int-profile.md))
- no libogc or retail compatibility claim

## Deviations

### What is not modeled

| Limit | State in this project |
|-------|-----------------------|
| Interrupts | None on `homebrew-si-1` or earlier profiles. The SI mask bits are stored and the status bits are set, but no interrupt line is computed or delivered there, so there is no SI, PI or decrementer interrupt path on those profiles. A guest observes polls only by reading status bits. Interrupt delivery exists only on `homebrew-int-1`, whose rules and project-defined choices are in [the interrupt profile](homebrew-int-profile.md). |
| Audio | None. There is no DSP, ARAM or audio interface. |
| GX and EFB | None. The guest draws into the external frame buffer with ordinary stores, and the frame API copies out a field-end snapshot. That is XFB scanout, not GX or EFB rendering. |
| PAL | None. The video clock is closed-form NTSC arithmetic only. |
| Hardware timing | None. Time is model ticks of retired instructions, never hardware cycles. A host framebuffer or a retired-instruction count is not a hardware timing result. |
| Transfer latency | None. A manual transfer completes at the store that starts it, and a poll takes effect at its scheduled model tick. No transfer takes any guest time. |
| TSTART never busy | The transfer-start bit is never stored and never reads set, so a guest that waits for it to clear never waits. |
| libogc `PAD_Init` | Not supported. See the first-contact list below; the guest here is an original raw-register program and says nothing about library pad code. |
| Other devices | Only the standard pad is answered. Other device types, analog modes 0 to 2 and 4, and the commands other than ID, origin and the mode 3 poll are refused. |
| Controller hardware | Calibration, stick range, mapping, hot-plug policy and the physical rumble motor are host policy and are not modeled. |

### Project-defined items

Where the sources disagree or only one source speaks, the project picks a rule and writes it down. Each row is a
choice of this project, labeled spec-derived, hardware-unverified. The profile document holds the same choices
with their conflict identifiers and source letters; the Python model carries them as literals with a tier.

| Item | Project rule | Source tier | Label |
|------|--------------|-------------|-------|
| First poll offset and cadence | The first poll lands 15 half-lines of the latched width after the field start, then every 2 x X half-lines, with X below 7 treated as 7. Y is stored and ignored. The width, field length and poll register are latched at the field start. | One code source plus one document that states only a minimum | spec-derived, hardware-unverified |
| RDST polarity | RDST set means new data, and a read of either input word clears it. | Sources disagree on polarity | spec-derived, hardware-unverified |
| INBUF lock | A read of the high input word locks the pair until the low word is read, and a poll during the lock is skipped with no queue and no replay. | One document describes a lock; the code sources need none | spec-derived, hardware-unverified |
| Origin | The origin command returns a neutral state: no buttons, sticks 0x80, triggers 0, analog A and B 0. | Project-defined | spec-derived, hardware-unverified |
| ID third byte | The identifier response is 09 00 00, with the third byte fixed at 0x00. | Sources disagree | spec-derived, hardware-unverified |
| Click threshold | The digital trigger clicks and the analog trigger bytes are independent host values. The admitted guest alone decides to treat a trigger byte with its top bit set as pressed; that is the guest's own rule, not a hardware threshold. | Project-defined | spec-derived, hardware-unverified |
| NOREP timeout | A disconnected port reports no-response at once. There is no response timeout and no delay. | Project-defined | spec-derived, hardware-unverified |
| Transfer latency | Zero guest time for a manual transfer and for a poll's data delivery. | Project-defined | spec-derived, hardware-unverified |
| Motor decode | 1 runs, 2 stops hard and every other value, including 3, stops. A poll or a transfer start reads the output register; the status write bit stays a no-op. | Sources disagree | spec-derived, hardware-unverified |
| Poll enable | A poll serves only the ports whose latched enable bit is set. | Sources disagree | spec-derived, hardware-unverified |
| Register reset | Every SI register, buffer, lock and status bit resets to 0. | Sources disagree | spec-derived, hardware-unverified |

### Guest and gate notes

The admitted guest source `fixtures/si/si_guest.c` still carries its "draft, not admitted" header comment. That is
deliberate: the file is kept byte-identical to the source the SEAM-02 gate decided on, so the gate decision, the
probe report, the admitted source and the product all name one digest. The admission record, not the header
comment, is the statement of admission.

The gate decision was amended on 2026-12-02. The first draft never wrote a poll command to a port's output register
before storing the poll register, so every poll would have been refused and the guest would have ignored every pad.
The fix adds the arming step before the poll store and a second pinned compile re-probed the corrected draft (the
second of a budget of three). It is within the cut with the same three new instruction forms: a conditional
branch to the link register with branch-option 12, a rotate-and-insert (`rlwimi`) and an indexed update store
(`stwux`). The second compile emitted six refused words instead of four because the compiler picked a different
register for two of them; they are the same two forms. The amendment records the new source, report and product
digests.

## Source-reading log

Public pages were read for facts only. Nothing is vendored or quoted beyond license text, offsets and bit
positions are re-expressed in project words, and no source is an expected-value source: the literals in the
tests and the Python model come from the project's own written rules. Retrieval dates are UTC.

| Source | Retrieval | What was read | License status |
|--------|-----------|---------------|----------------|
| libogc `libogc/pad.c` on the `master` branch, https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/pad.c | 2026-12-02, 20,125 bytes, SHA-256 db98a3f4f3578dc57db0f71c19549f842d36b44f290d17ce67f482ea01eec46f | The whole file was fetched. It was searched for the names in the first-contact list and the initialization and reset paths were read; it was not read line by line. | No per-file license header: the file starts with its includes. |
| libogc `libogc/si.c` on the `master` branch, https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/si.c | 2026-12-02, 17,601 bytes, SHA-256 cff0fcbe3b5ea1351b7227bf48a42ef2e14065a31ddb373e5ec53af4fca5c190 | The whole file was fetched. It was searched for the names in the first-contact list and the initialization, sampling-rate and interrupt-registration paths were read; it was not read line by line. | No per-file license header. |
| libogc repository license, https://api.github.com/repos/devkitPro/libogc/license | 2026-12-02, 4,477 bytes, SHA-256 f990c1a0b59a9f19ffdfa91758b5eace03a03dff4e4bffc123d4dfe4f1ceea5f | The license record and the full text of the license file. | The repository host reports the license name "Other" with SPDX identifier NOASSERTION. The text of the file begins: "libogc copyright (C) 2004 - 2025 Michael Wiedenbauer (shagkur) Dave Murphy (WinterMute)" and "This software is provided 'as-is', without any express or implied warranty." Its grant is "Permission is granted to anyone to use this software for any purpose, including commercial applications, and to alter it and redistribute it freely, subject to the following restrictions", followed by three numbered conditions, and it adds notices for portions derived from other projects. This project reads the grant as a permissive as-is license but does not copy any file, so the reading does not matter to the result; the quoted text is the statement, not that reading. |
| libjoybus `LICENSE` on the `main` branch, https://raw.githubusercontent.com/loopj/libjoybus/main/LICENSE | 2026-12-02, 1,067 bytes, SHA-256 d5412c78145dcb50a1ba29bbe3c1419b70b0378cd5e82a761d96e1c39f915754 | The whole license file. The library's header text was read in an earlier phase for facts about the identifier response only and was not re-fetched. | The file begins "MIT License" and "Copyright (c) 2026 James Smith". |
| Community GameCube register document, chapter 5 (YAGCD), https://hitmen.c02.at/files/yagcd/yagcd/chap5.html | First read 2026-12-01 during research: the first 100,000 of 139,349 text characters, which include the serial-interface section with the poll, communication and status registers; the last 39,349 characters were not read. Re-fetched 2026-12-02, 549,780 bytes of markup, SHA-256 bba6982d206d4a1d567a656bb0fd4cc5005334c420944d207bad93cf9e20678f; a search of all fetched bytes for the words copyright, license and permission found no match. | The serial-interface registers and the poll description in the portion read. | No copyright, license or usage terms were found in the portion read or by the search; absence of terms is not a grant, so the page is used for facts only. |
| Community GameCube register document, chapter 9 (YAGCD) | Recalled from earlier phases, not re-fetched. | Joy-bus facts, recalled. | No license text found when it was last read; not re-checked. |
| Dolphin emulator source, serial-interface and video-interface files, https://github.com/dolphin-emu/dolphin | Read 2026-12-01 in an earlier research pass; not re-fetched. | Facts only: which constants and event rules a working emulator uses. | GPL-2.0-or-later per file. No code, comment or table was copied, and it is never an expected-value source. |
| LibFuturo public header, read-only, at commit 4177a43 (commit date 2026-11-23) | Read 2026-12-02 from the committed header; first read 2026-12-01. | The input, video format and sampling definitions, for the [fit assessment](libfuturo-fit.md). | A sibling project. Nothing was copied or changed. |

The libogc motor-command sequence that the profile document mentions is recalled and was not re-checked. What a
source says is listed as a fact the project read; what the project chose where sources conflict is in the table
above and carries its own label.

## libogc PAD_Init first contact

This is the list of what the first call of the libogc pad initialization touches that this project does not have.
It is a first-contact list drawn from reading `pad.c` and `si.c` on 2026-12-02, not a compatibility claim: no libogc
code ran, and the list may be incomplete.

- SIEXILK: the serial-interface initialization clears bit 31 of the register at offset 0x3C of the SI block (the
  register this project stores and gives no behavior), to permit a faster clock on the EXI side.
- The video-interface register at offset 0x6C: the sampling-rate helper reads bit 0 of the 16-bit video register at
  offset 0x6C to choose its divider. The video table of this project has no register there.
- Decrementer alarms: deferred transfers and type queries use the system time and set alarms driven by the
  decrementer. The profiles up to `homebrew-si-1` have a time base but no decrementer and no alarm; `homebrew-int-1` has a decrementer exception but no alarm layer and no system time.
- SI interrupt delivery: initialization registers a handler on the PI interrupt line for the serial interface and
  unmasks it, then starts asynchronous type queries on all four channels that complete through callbacks. There is no
  interrupt delivery on `homebrew-si-1`, so no callback can run there. `homebrew-int-1` delivers interrupts, but no
  libogc handler registration, callback table or asynchronous query layer exists in this project, so the list below
  is unchanged by it.
- Low memory globals: the pad code touches fixed low-memory bytes owned by the operating-system layer (one
  recalibration flag near the start of memory is an example). This project defines no such memory.

A guest that waits for the interrupt-driven callbacks of `PAD_Init` would never be called back, so none of this
route is claimed to run libogc pad code, on any profile.

## Interrupt re-run in v0.7

The admitted guest of `homebrew-si-1` polls status bits with ordinary loads. Version 0.7 added the profile
`homebrew-int-1` ([its document](homebrew-int-profile.md)) and an original interrupt-service guest, and re-ran the
same guest behavior on it. What ran: the same literal tape and the same expected pixels and rumble records are
reproduced by that guest under interrupt delivery, driven by the video-interface display interrupts (the
decrementer is armed beyond the window and never fires). What did not run: the guest never writes SICOMCSR, so it never raises an SI interrupt and SI delivery is
not exercised by the guest. The SI line derivation and delivery are covered by the native line tests (`int_lines_api`
and the `int_si_line_tracer` case of `int_api`); the unit controls (`irq_unit_api`) cover delivery of the external
interrupt by level, mask and priority with no SI source, and the planted mutants cover delivery, return and priority
rules but none touches the SI line derivation. The SI status bits that the earlier guest polled are still polled there. The result is rule-following against an independent oracle,
not hardware accuracy, and no result here says anything about interrupt-driven pad input of a real library. The
phrase "no SI interrupt delivery on homebrew-si-1 or earlier profiles" stays true of every claim about those
profiles on this page.

## Gate scope notes

- The canonical gate compares the landed SI stage set with the pin file `fixtures/si-stages.txt` in the working tree.
  The closed stage prefix covers only the six stages of version 0.6; a version 0.7 stage marker deleted together with
  its pin line would still pass the gate, and only review of the pin and git history catches it. This is a known,
  open limitation that is not scheduled and has no closing admission yet.
- The serial-interface planted-mutant campaign also mutates the three new interpreter forms (`bclr_bo12`,
  `rlwimi_merge`, `stwux_update_order`); their expected values come from the independent form vectors. That campaign
  and the interrupt campaign run in the native lane only.
