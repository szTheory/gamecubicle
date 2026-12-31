# Native loading qualification

## Scope and result

The current local evidence establishes four original machine routes plus
installed surface-output, raw-video and admitted-game replay routes:

- `synthetic-integer-1`: original literal integer guest, mailbox 15/15, 28 retired
  instructions and its synthetic completion PC.
- `homebrew-flat-mem1-1` with explicit DOL: original project assembly, declared
  text/data/BSS and entry, mailbox 21/21 and a skipped decoy.
- The same flat profile with static ELF32 big-endian PowerPC ET_EXEC PT_LOAD:
  original identical guest payload, independently pinned program map, zero tails and
  the same semantic result. The machine loader never follows section tables.
- The same flat profile with one real Zig 0.17.1 Clang/LLD-produced freestanding C
  ELF,796 bytes, original caller/callee/startup/linker only, runtime input 6→29 at 25
  retirements, two frames and LR save/restore. The native code and independent
  installed consumers assert the source-derived literal result.
- The exact admitted software-surface ELF also runs through those same installed
  consumers. Each checks the complete guest surface and exports an independently
  validated raw P5 PGM. This host file is a direct Y-code visualization from guest
  RAM, not a display, VI scanout or GX result.
- The exact admitted `homebrew-vi-1` guest ELF (2,128 bytes) also runs through those
  installed consumers. Each reads all eight latched fields through `gc_read_video` and
  compares 2,457,600 raw YUYV bytes with its own literal band specification. These are
  field-end snapshots copied from guest RAM, not a display, GX or timing result (see
  Installed VI qualification).
- The exact admitted game ELF (2,488 bytes) runs through both installed consumers as
  a synthetic direct-entry guest under `homebrew-audio-1`. The checked route compares
  all 15 raw video checkpoints, 1,824 PCM frames and 15 port-0 rumble records against
  the frozen source model (see Installed game qualification). This is a scripted
  headless embedding result, hardware-unverified and specific to this fixture.
- `homebrew-si-1` (capability 7735, the other three values unchanged): a serial-interface register
  file with four ports, standard-pad transfers, polls scheduled by the video-interface clock, and a public
  host API (`gc_set_pad_port`, `gc_read_pad_output`) with a rumble record, has native evidence from four
  test programs against an independent oracle, a seeded stream fuzz, a split-invariance proof and the
  admitted SI guest, plus an installed `--pad` consumer route (see Installed pad qualification and SI
  qualification). It is spec-derived and hardware-unverified: agreement shows
  rule-following, not hardware accuracy, and no libogc or retail compatibility is claimed. Poll latency is
  a project rule; no SI interrupt is delivered on this profile; controller calibration and mapping are host policy. Details
  and the scratch-copy mutation tables (non-canonical, outside ctest) are in
  [the profile document](homebrew-si-profile.md).
- `homebrew-int-1` (capability 15927): the interrupt profile, with external and decrementer exceptions, a
  processor-interface cause and mask pair and a read-only 56-byte state inspector, has native evidence from
  the interrupt test programs against an independent oracle, unit controls with planted mutants, and an original
  compiled interrupt-service guest (3,728 bytes) that reproduces the pad guest's literal tape, pixels and rumble
  records under interrupt delivery. The installed `--irq <file> <partition>` consumer route replays that guest in
  both canonical lanes and records a hashed `irq_output` receipt. It is spec-derived and hardware-unverified:
  agreement shows rule-following, not hardware accuracy, and no libogc or retail compatibility is claimed. The
  guest never writes SICOMCSR, so SI interrupt delivery is covered by the native line tests, not by the guest
  (see [the profile document](homebrew-int-profile.md) and Interrupt inventories and cost).

The project-assembled homebrew reaches an ordinary idle loop after32steps; a 64-instruction caller budget
retires 64 and reports exhaustion, not console/OS exit. Flat 24 MiB startup, zero
GPR/CR/LR, entry, subset, bounds and refusal/reset behavior are project contracts in
[the profile](homebrew-profile.md), not retail startup or hardware qualification.
A separate third profile, `homebrew-vi-1`, has native evidence and one installed
consumer route (`--vi`); see the guest-time and video rows of the evidence inventory, the
Installed VI qualification section and [its document](homebrew-vi-profile.md).

A copied two-file standalone C consumer uses only installed public declarations and
the imported normal archive. It executes all four machine routes, the separate
surface and raw VI output routes, and the admitted game route before and after relocation, with the old prefix absent, literal
independent results, copied-input ownership and repeated reset. Actual compiled-header and imported-archive paths are inside the selected prefix
and their hashes match the tested producer artifacts. Ambient conflict cannot replace
explicit discovery; deliberate wrong-prefix selection fails specifically for identity.
Exported metadata contains no producer or former-prefix paths.

Caller-owned DOL/original-ELF/compiled-ELF/surface-ELF/VI-ELF/game-ELF and game-expectation copies live outside producer,
consumer and install trees. Actual copied hashes match admitted generated products
before each positive prefix run, and inputs are excluded from installation. The
demonstration reader accepts at most512bytes for legacy modes and1024bytes for
`--compiled path`. The separate `--surface` route requires exactly1080 bytes and the
`--vi` route exactly 2128 bytes, the `--irq` route exactly 3728 bytes, and the `--game`
route exactly 2,488 ELF bytes plus a 22,176-byte expectation file; these limits differ
from the core's32 MiB input cap. The original no-argument synthetic
consumer mode also remains checked.

## Reproduction

```sh
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

Both commands first run the stdlib-only `tools/forms_reference.py` derivation of the
`forms_api` expected values (a fraction of a second; the counts and duration are
recorded in the receipt as `forms_reference`), and the independent derivations of the
time and video expected values in the same way. The normal command builds producer targets once, runs native/harness controls, then
installs that tested normal artifact and builds two fresh independent consumers. Both
prefixes run synthetic/DOL/original-ELF/compiled-ELF, the admitted surface ELF with
complete PGM output checked independently, and the admitted VI guest ELF with a hashed
raw-frame result. Missing-path, wrong-format and exact reader-boundary
controls reuse the initial executable; they add no build. The instrumented command
executes actual normal/private ASan/UBSan evidence and verifies installation refusal.
No manual UAT is needed for these selected machine-observable outcomes.

Fixture reproduction is explicit and verification is read-only:

```sh
python3 tools/build_dol.py --build-dir build --generate
python3 tools/build_dol.py --build-dir build --check
python3 tools/build_compiled.py --build-dir build --check
python3 tools/build_surface.py --build-dir build --check
python3 tools/build_vi.py --build-dir build --check
```

Offline compiled regression copies/checks exact admitted bytes and never downloads or
runs the guest producer. Explicit reproduction is separately pinned to the admitted
Zig aarch64-macOS archive:

```sh
python3 tools/build_compiled.py --build-dir build --rebuild --archive /path/to/zig-aarch64-macos-0.17.1.tar.xz
```

It verifies current input identity against the pinned archive/compiler hashes,
uses isolated caches and byte-compares without admission writes. Historical acquisition
verified primary/trusted-comment Minisign-format Ed25519 signatures using OpenSSL
against the published Zig key and rejected a tampered digest; reference Minisign was
unavailable. Offline checks do not repeat that publisher authentication.

See the [README installed example](../README.md#use-the-installed-c-package).
The package helper itself installs only into owned temporary storage and creates no
system files, remote, publication or release.

## Installed surface qualification

The normal installed-package check executes the exact admitted
[surface ELF](../fixtures/surface/fixture.elf) through the initial and relocated
consumers. It checks caller-file, installed archive and compiled public-header
identity before each positive route. The consumer accepts exactly 1080 bytes,
requires mailbox 1 at `0x80006800` and PC `0x8000310c` after 1629 retired
instructions within a 4096-instruction bound, and reads all 6144 bytes at
`0x80005000` through the installed memory API. It checks every `Y0,U,Y1,V`
byte against the literal baseline before creating output.

Each successful run writes a 3085-byte `P5\n64 48\n255\n` file with 3072
direct stored-Y samples. The package verifier independently builds the expected
raster from literal bands, rejects wrong/missing/short/trailing output, and
compares the complete initial and relocated files. After both pass it retains
`build/installed-surface.pgm`; the post-generation package receipt binds its fixed
relative name, size and digest and is embedded in `check-report.json`. The retained
file stays outside the pre-package producer fingerprint to avoid a receipt cycle.

The normal package evidence requires exactly two consumer builds and zero guest
producer invocations. The separate actual sanitizer lane executes native and
control targets with ASan/UBSan, but does not install a consumer. The installed
host writer runs against the normal archive and is not sanitizer-qualified.

Offline `build_surface.py --check` verifies unchanged admitted source, recipe,
oracle, tool identity and product without invoking the guest producer. Phase 10's
exact producer replay and compiler-publisher authentication are historical
evidence; Phase 12 did not rerun or re-authenticate unchanged producer inputs.
Explicit replay remains an optional, caller-supplied archive operation and only
byte-compares; it never re-admits changed output. The surface fixture's source,
build tool, linked inputs, generated bytes and rights remain separate records.
No runtime dependency was added.

## Surface error and fault limits

The `--surface` consumer returns 2 for input refusal, 1 for execution or semantic
result failure, and 3 for output failure. Each failure has a specific stderr marker
and no stdout success line. It opens the destination exclusively, so an existing
file remains unchanged; incomplete files created by this invocation are removed
when cleanup is possible. The installed package controls exercise missing and
wrong inputs, the exact input-size boundary, a same-size palette mutation reaching
the raw comparator, an uncreatable destination, and existing-file preservation.

The writer checks `fwrite` and `fclose`, but the project has no portable deterministic
libc fault seam for forcing either post-open failure. Those two error branches are
not fault-injected by the current local checks; successful full-byte output and
actual open/refusal paths are checked. This limitation does not imply that an
injected write or close failure was observed.

## Installed VI qualification

The same two installed and relocated consumer builds run `--vi` on the exact admitted
[VI guest ELF](../fixtures/vi/fixture.elf), 2,128 bytes, through the installed header and
archive only. There is no third build, matrix, cache or dependency. Before each positive
run the package verifier re-asserts the copied caller file, the installed archive and the
compiled public-header identities. The consumer reads the file with an exact-size reader
(it reads at most one byte past the size, so a longer file is detected without trusting a
file length), creates a `homebrew-vi-1` machine through `gc_create_homebrew_ex`, requires
capability 7719 and a first query of `GC_NO_FRAME`, then advances in 4096-instruction calls
and queries after every call.

For each of the eight fields it requires the next serial, parity (serial - 1) mod 2, latch
tick 8,108,100 x serial, no flags, YUYV, 640 x 240 and 307,200 required bytes, reads the field
through `gc_read_video` and compares all 307,200 bytes with its own literal band
specification: four 60-row bands, luma rising two per frame and one per parity, chroma
stepping 16 per frame. That specification is original application content and is not
derived from what the core returns. The consumer folds the bytes into FNV-1a-64, so all
2,457,600 bytes of serials 1 to 8 are compared and hashed. After serial 8 it reads the
guest's mailbox words through the memory API and runs three interface controls on the
latched frame: a capacity one byte short returns `GC_BUFFER_TOO_SMALL` with the info and no
pixel written, a capacity of 0 with a NULL buffer returns `GC_BUFFER_TOO_SMALL` and
`required_bytes` 307,200, and a `struct_size` of 47 returns `GC_INVALID_ARGUMENT`. The pass
line is `CONSUMER_PASS route=VI profile=homebrew-vi-1 fields=8 frames=4 bytes=2457600
fnv1a64=<16 hex digits>`. The package verifier compares the digest with the one the
independent reference derives from the literal oracle, requires the initial and relocated
runs to print the same line and records a `vi_output` entry (field count, byte count and digest) in the package receipt.
The route writes no file: PGM or RGB export is host policy.

Controls on the initial consumer: a missing argument, a missing file and a DOL padded to
the exact size exit 2 with `reason=argument`, `reason=open` and `reason=load`; the reader
accepts exactly 2128 bytes and refuses 0, 2127 and 2129 with `reason=size`; a same-size copy
whose first palette byte is changed (found through the ELF program headers) exits 1 with
`CONSUMER_VI_RESULT_FAIL reason=raw serial=1 offset=0 observed=17 expected=16`; a changed
copy of the caller file is refused by the identity check before any run. The legacy routes,
their output lines and their goldens are unchanged.

The qualified statement is narrow: the eight fields of this admitted guest read as raw
YUYV through the installed interface and equal a literal specification. The limits are the
profile's, each on one line here:

- field-end snapshot, not tear-accurate
- no color conversion
- XFB scanout, not GX/EFB
- no calibrated color
- no hardware timing
- no interrupts on homebrew-vi-1 or earlier profiles, no audio or PAL

Every latch, geometry and blank rule is project-defined and hardware-unverified, and the
route is not a display, GX, color or timing result. See [the profile document](homebrew-vi-profile.md#xfb-latch-and-frame-api).

## AI device model qualification

Phase 23 adds the `homebrew-audio-1` profile's sample-counter and AI DMA model.
This is a deterministic project model, not a measured GameCube audio clock or
hardware qualification. Its 486,000,000 ticks/second clock uses sample-frame
periods of 10,116 and 15,174 ticks and eight-frame DMA block periods of 80,928
and 121,392 ticks. AISFR and AIDFR are independent: AISFR set selects 10,116
ticks while AIDFR set selects 15,174 ticks. These project choices preserve the
frozen model even where cited software observations differ.

AI DMA combines its programmed address halves, masks to the 26-bit physical
address space and requires a complete 32-byte aligned block inside modeled RAM.
Each scheduled event captures RAM at that event tick. Invalid blocks produce
timed silence and one refusal count without MMIO reads. Captured stereo frames
are two big-endian signed 16-bit values in left-then-right order. If reported,
`first_frame_tick` is the first returned frame's sample-rate position, not the DMA
block's capture tick. The AI sample compare and DMA completion causes are PI bits
5 and 6, each gated by its own
device mask and then the PI mask. The DSPCSR subset does not execute DSP
instructions, transfer ARAM, or fabricate mailbox behavior; unsupported mixed
operations refuse atomically.

The model's periods, address behavior, capture timing and channel interpretation
are project-defined. The independent Phase 22 oracle validates consistency with
those frozen rules only. It does not establish physical sample rates, hardware
capture timing, speaker wiring, DSP behavior, or retail compatibility. The
[Phase 22 source inventory](../fixtures/ai-oracle/source-inventory.md)
links the public register description, libogc and pinned Dolphin observations,
including their conflicts and limits.

## Installed audio qualification

The local route uses the exact admitted `homebrew-audio-1` guest ELF, 1,240 bytes,
SHA-256 `85c28c98e211c2b73cd71955b787dfc45a89de2e34118b036469a777dccc2d34`.
Its original source, generator, layout, emitted forms and rights are recorded in
[`fixtures/ai/admission.json`](../fixtures/ai/admission.json). The fixture uses
integer-generated samples; the admission grants no redistribution permission.
`tools/build_ai.py --check` verifies the product without running a producer, and
`tools/ai_reference.py --check tests/audio_guest_api.c` independently checks the
literal expectations before the native build.

The completed focused 25g proof ran the admitted ELF through the native C API and
through independently built initial and relocated package consumers. It matched all
4,096 frames (16,384 bytes), all four guest advance/read partitions and the metadata
against the independent literal. The first eight frames are timed disabled silence;
PCM begins at sample-position tick 169,965. A later DMA block capture at tick 240,777
is a separate event timestamp. The expected channels are signed 16-bit left then
right; the output digest is
`da1b8834f99810837f819698bfdf06857dbceff4619153b9eb682d54eefa3aa2`. The guest
reports one AI compare, 64 AID completions, 65 external exception entries and 62
buffer handoffs, with exact scheduled ticks and counters bound by
[`fixtures/ai/oracle.json`](../fixtures/ai/oracle.json). These focused results are
historical 25g evidence; fresh canonical lane receipts remain separate.

The installed proof includes negative controls for missing input/output, truncation,
changed bytes, within-lane byte order, swapped channels, stale output, and wrong or
missing receipt fields. Stage keys are `initial_audio` and `relocated_audio`; the
full 18-case AI/audio mutant inventory also requires a passing unmutated control and
first failure at each registered semantic case. Final complete normal and actual
ASan/UBSan lane outcomes are recorded in the Phase 25 validation and performance
records after those lanes finish.

There is no DSP execution or ARAM transfer; there is no retail audio qualification.
Model periods, data ordering, interrupt and capture behavior remain
project-defined and hardware-unverified. No firmware, game, playback device,
hosted CI, physical hardware or external redistribution authority is involved. See
the [`homebrew-audio-1` profile](homebrew-audio-profile.md) for the API and
reproduction commands.

## Installed game qualification

The normal package check runs the exact admitted
[game ELF](../fixtures/game/fixture.elf), 2,488 bytes, SHA-256
`9322f395666c1aff24fd88eda1585c44d7deb7d12c70fc23931c00f648061bb6`, through the
installed public header and archive at the initial and renamed relocated prefixes.
The product's source, original recipe, local-only rights, and separately frozen
contract, input tape, oracle and ancestry are recorded in the
[admission](../fixtures/game/admission.json), [recipe](../fixtures/game/recipe.json),
[guest source](../fixtures/game-probe/guest.c), [startup](../fixtures/game-probe/start.s),
[linker layout](../fixtures/game-probe/link.ld), [static probe report](../fixtures/game-probe/probe-report.json),
[contract](../fixtures/game-oracle/contract.json), [tape](../fixtures/game-oracle/tape.json),
[expected observations](../fixtures/game-oracle/oracle.json) and
[source freeze](../fixtures/game-oracle/freeze.json). The admission permits local
validation, replay and qualification in this workspace only; it grants no
redistribution or publication authority. The direct-entry state and interpreter
boundary are detailed in the [companion profile](game-probe-profile.md).

This is a synthetic direct-entry route, not a boot route. The consumer calls
`gc_create_homebrew_ex` with `GC_PROFILE_HOMEBREW_AUDIO` and `GC_CONTENT_ELF`; the
machine starts at the ELF entry `0x80003100` at model time zero. Before the first guest
instruction, all exposed GPRs, CR, LR and CTR are zero. The 24 MiB RAM range is
`[0x80000000, 0x81800000)`: construction clears it, maps each admitted `PT_LOAD`
file extent, and leaves each segment's zero-fill tail as zero. The core does not run an
IPL, firmware, disc loader or CRT. After entry, the guest's original `_start` sets its
own stack register and programs devices; that guest startup is distinct from the
machine's pre-entry state.

The versioned profile reset values define device state at entry. The VI register file
has its documented reset image with display enable `DCR.ENB` clear, and the video
query initially reports `GC_NO_FRAME`; the guest later programs the XFB and reaches
field checkpoints. Guest-visible SI registers and rumble records start at zero; the
literal tape is supplied through the host pad API at its recorded ticks, not by a
physical controller. AI control/count/compare/volume and DMA registers start at zero
with DMA disabled, the PCM ring starts empty at generation 1/serial 0, and the modeled
DSPCSR reads halted. Interrupt MSR/SRR state and PI mask start at zero, the
decrementer starts at `0xFFFFFFFF`, and no source is pending. See the reset and device
rules in the [VI](homebrew-vi-profile.md), [SI](homebrew-si-profile.md),
[audio](homebrew-audio-profile.md) and [interrupt](homebrew-int-profile.md) profiles.

The pinned static probe separates the set of forms permitted by the profile from the
forms present in this one executable. Across its 389 instruction words, `.game.start`
contains 11 words and `.game.text` contains 378; the exact statically present counts
are:

| ELF section | Statically present forms and counts |
|---|---|
| `.game.start` | `addi` 4, `addis` 2, `b` 1, `bl` 1, `sth` 3 |
| `.game.text` | `add` 6, `addi` 65, `addis` 28, `andi.` 3, `b` 7, `bc-bo12` 19, `bc-bo4` 6, `bdnz` 1, `bl` 4, `blr` 2, `cmpl` 1, `cmpli` 21, `lhz` 2, `lwz` 16, `mflr` 1, `mtctr` 1, `or` 9, `ori` 17, `rlwinm` 7, `sth` 14, `stw` 138, `stwu` 9, `subf` 1 |

The broader allowed subset, described in the
[homebrew profile](homebrew-profile.md), includes forms that this ELF does not use.
Static counts do not say how many times each instruction retires. The replay verifies
the complete fixed execution and terminal observations, not a per-form runtime trace.

The installed consumer reads a fixed 14-event port-0 input tape and checks 15 named
checkpoints. Each checkpoint compares the guest mailbox and the complete 768-byte
YUYV422 software XFB field (32 x 12, stride 64, with serial/parity/tick metadata),
then reads and compares its exact PCM cursor range and metadata without advancing guest
time, and checks the port-0 rumble output state. Across the run this is 11,520 raw video
bytes, 1,824 original PCM frames (7,296 bytes) with sample-position metadata, and 15
rumble records; the replay ends at tick 18,486,468 after 6,162,156 retired
instructions. The expected values are serialized from the source-only model and
literal tape, independent of consumer observations.

Both installed prefixes use the same checked consumer and installed archive, with the
old prefix absent during relocation. Each route checks fixture, archive and compiled
public-header identity before execution; the complete 21,944-byte observations must
equal the independent derivation and each other. `game_output` binds the expectation
and observation digests, coverage, prefix identities and sorted control inventories in
the package receipt. Each prefix also runs wrong-video, wrong-audio and wrong-rumble
semantic controls, short ELF and expectation refusals, and an existing-output refusal
that preserves its sentinel. The canonical reproduction commands are the normal and
actual sanitizer commands under [Reproduction](#reproduction); only the normal lane
installs consumers, while the actual ASan/UBSan lane covers native replay and controls
and retains the existing explicit install refusal.

The evidence demonstrates one narrow scripted headless embedding path for this admitted
guest through the project's deterministic `homebrew-audio-1` model and installed C
package. No GameCube route is qualified here: this does not establish boot, gameplay or
hardware behavior. The guest's
video bytes are software XFB data, not GX/EFB rendering or display output. This result
does not qualify retail IPL/firmware/disc boot, DSP execution or ARAM transfer, physical
hardware, host presentation or playback, third-party games, general PowerPC/GameCube
compatibility, or other fixtures. The profile and result remain hardware-unverified.
The in-process native API is not a sandbox: callers must provide valid accessible
buffers and serialize calls on each machine as required by the API contract. No
firmware, protected game, save or SDK material is used.

## Installed bounded GX stage qualification

The local-only GX stage uses the exact 4,520-byte project-authored DOL
`fixtures/game-gx/fixture.dol` (SHA-256
`5cef4ba64797e53ef33937daae1096378000cf62985f29de694eec5541fd47b5`). Its
source, producer recipe, rights and static report are recorded in the GX admission
and source records; the earlier baseline DOL is 1,812 bytes, SHA-256
`25c0a73d7db0ce7d56746d9474937240ac07cad25dab9e4a32312b013caaaf4e`.
Both are retained for local verification and storage only. Modification is limited
to the documented local producer/reproduction process; redistribution and
publication are not authorized. The Super Methane Brothers/libogc candidate remains
blocked because exact source/member provenance and applicable rights have not been
established; this project-authored fallback does not establish third-party
compatibility.

The installed route is synthetic direct entry under the named project GX/audio
profile, not IPL, firmware or disc boot. The source-frozen tape and model compare
named guest-time completion checkpoints, guest mailbox state, GX EFB pixels, copied
guest XFB bytes, VI latch/scanout metadata and bounded raw PCM samples with public
audio timing metadata. These are separate software-model boundaries; a host buffer
does not imply hardware GX or display output. The audio result is a bounded AI-model
sample comparison, not DSP execution, ARAM transfer, general audio-stack support or
audible behavior. It does not establish GameCube hardware accuracy, physical timing
or retail compatibility. See the Phase32 execution record for the actual local
normal, ASan/UBSan and installed-prefix evidence and measured costs.

## Installed 2048 play qualification

The core-only observer replays three exact local DOLs on the extracted Linux x86-64 core. Paddle is
the `homebrew-gx-audio-1` demo, Route is the `homebrew-si-1` puzzle, and 2048 is the
`homebrew-cpu-1` guest. The observer reports `per-title geometry`: Paddle and Route render 32x12,
and 2048 renders 128x128. The 2048 DOL is 10,246 bytes with SHA-256
`eab79b23fe6902d55498af4049cb5ee09998242b1ed1f4d3d5d7d43978afd9aa`. It was built from the
MIT-licensed upstream `mevdschee/2048.c` at commit
`90343eb209e84fa9687d596f5d5eecfdf7d4df51` with a project platform layer, and it is local use only.

The run is scripted and headless: RetroArch 1.14.0 under Xvfb, with the frontend delivering the
six-event tape `right, right, down, left, up, down` one frame at a time through `xdotool` and a
loopback network command interface. The observer compares the settled 128x128 frame after each
press with the frozen oracle at `initial` and `move_1` through `move_6`. The second `right` is
rejected, so `move_1` and `move_2` share a frame; the later down, up and down moves merge. Paddle
and Route keep their passive 32x12 first-screen checks. The observer receipt records the three
pictures and their digests, the seven scripted case names, the per-title geometry and the
per-checkpoint timings. The independent oracle, tape and frame digests were frozen before the build
or any emulator frame.

Limits: this is a scripted headless Linux result, not physical play and not a Steam Deck run. The
board is grey, not color, and there is no GX or EFB rendering and no audio output. The screenshot
is the frame RetroArch received from the core, not what a display showed. The upstream logic
passing its own rules does not establish third-party GameCube compatibility. No network benchmark
ran. The Deck host-class runtime miss below stays a limitation.

## Installed pad qualification

The same two installed and relocated consumer builds run `--pad <file> <partition>` on the exact
admitted [SI guest ELF](../fixtures/si/fixture.elf), 2,556 bytes, through the installed header and
archive only. The partition is one of `nominal`, `fine`, `mixed` or `wrong`. There is no third build,
matrix, cache or dependency. The consumer reads the file with an exact-size reader, creates a
`homebrew-si-1` machine, then replays a literal tape of 28 pad stores. Before every store it reads
`gc_read_guest_time` and requires the exact tape tick, so each store is applied after exactly the
retired instructions its tick names and at no other point. The tape is original application content,
not derived from what the core returns. It covers the neutral state, the stick and trigger corners,
a digital trigger click, every button, four ports driven together and a disconnect with its
reattach. The run covers 19 field serials, 5,836,800 pixel bytes, and 76 rumble records (four ports
per serial); the consumer compares every latched byte with its own literals and folds the pixels and
the rumble records into two FNV-1a-64 digests.

The partitions cut the instruction calls differently. `nominal` uses calls of 4096 instructions,
`fine` calls of 17 and `mixed` a seeded draw of at most 4096; each is also cut exactly at every
store, so all three must print the same line. The `wrong` partition leaves one store (port 2) uncut,
so it lands after the poll that follows it; the consumer must then fail with one line that names the
first changed rumble serial and the one changed port. A copy of the guest with one palette byte changed
must fail with a raw-byte line. After the replay the consumer resets the machine with no further
store and replays again: the kept pads must still drive the same blocks and rumble records (reset
keeps pads), checked against a separate literal expectation. Every invocation also runs an 11-entry
refusal matrix on the pad API (a NULL pad, a struct size one too large, port 4, set flags or reserved
bytes, an unknown device value, buttons above the mask, the capability refusal on a VI-only machine,
and three refusals of the output read), and a control that starts a transfer through the
SI communication register and reads the completion flag back through guest instructions.

The pass line is `CONSUMER_PASS route=PAD profile=homebrew-si-1 partition=<name> fields=19
bytes=5836800 fnv1a64=<16 hex digits> rumble_fnv1a64=<16 hex digits> sets=28 guest_time_reads=29
reset=1 refusals=11 tstart=1`. The package verifier compares both digests with the ones the
independent reference derives from the literal oracle and records a `pad_output` entry in the package
receipt. This full replay set (nominal, fine, mixed, wrong split and the palette-byte copy) runs in
both the initial and the relocated installed build and the two builds must print identical lines.
What the evidence names prove: the verifier parses each real pass line and compares `reset`, `refusals`, `tstart` and
the guest-time read count (`guest_time_reads >= sets >= 1`) with fixed literals, and it notes the names for reset,
refusal matrix, transfer start and guest time only after that check ran in both builds. Those four counters are the
consumer's own report. They show the installed consumer printed the expected counts, not that an outside observer saw
each refusal or the transfer-start outcome; the pixel and rumble digests, the wrong-split and palette refusals are
verified independently from outside the consumer. There is no separate negative control per counter.
Only the named input controls (argument shapes, a missing file, a non-ELF copy), the reader-bound
controls (0, size - 1 and size + 1 refused, the exact size accepted) and the fixture-identity
refusal (a changed last byte of the copied guest is refused by the identity check) run in the
initial build alone. The package proof lists 64 evidence names: the 49 base names and 15 names for
this route (the initial and relocated runs, partition replay, wrong split and wrong result refusals,
reset keeps pads, the refusal matrix, the transfer-start control, output identity, input refusals, reader
bounds, fixture identity, its refusal, the native inventory and offline generation). The route writes
no file. Controller mappings and calibration are host policy.

The qualified statement is narrow: the admitted guest, driven by the literal tape through the
installed interface, latches the same pixels and rumble records that an independent model derives,
and the result does not depend on how the instruction calls are cut as long as each store lands at
its tick. The limits are the profile's, each on one line here:

- spec-derived, hardware-unverified
- rule-following, not hardware accuracy
- no SI interrupt delivery on homebrew-si-1 or earlier profiles
- no libogc or retail compatibility claim

The route is a rule check of this project's own pad semantics, not a controller, timing, rumble
motor or compatibility result. See [the profile document](homebrew-si-profile.md).

## SI qualification

What the SI evidence consists of, in one place. Each item is a rule check against this project's own written
rules and an independent Python model, not a hardware or library result.

- Interpreter forms. Three instruction forms were added for the admitted guest: a conditional branch to the link
  register with branch-option 12, `rlwimi` and `stwux`. Each is decoded from its fields and has independent
  vectors derived from the instruction-set pseudo-code in a stdlib script that shares no code with the core
  (`tools/forms_reference.py`, 275 vectors and 902 tags in the check at this writing), plus tagged refusal
  neighbours and a refusal on the synthetic profile. The compiled guest's six refused words (four rotate-insert
  words in two register variants, one conditional return and one indexed store) now execute because the forms are general, not because the core compares
  against those words. See [the homebrew profile](homebrew-profile.md#forms-of-the-compiled-si-guest).
- The guest. An original freestanding C program, 2,556 bytes, compiled by the pinned producer and admitted with
  its source, recipe, literal oracle and product digest, the oracle committed before the product. It arms each
  port, schedules polls, moves and recolors blocks in the double-buffered video frame per input and drives the
  rumble field. The gate decision that admitted its source was amended on 2026-12-02 (OUTBUF arming before the
  poll, a second pinned compile of a budget of three); the source keeps its "draft, not admitted" header comment
  because it is byte-identical to the source decided on, and the admission record is the statement of admission.
- Native tests. `si_api` (6 cases), `si_transfer_api` (6), `pad_api` (13) and `si_guest_api` (10 cases) run in the
  normal and the sanitizer lane. `si_guest_api` compares every raw scanned-out pixel of 19 field serials and the
  rumble records with a literal tape from the independent model, and has four exit-42 controls (a wrong byte, a wrong
  port, swapped trigger and click, a swapped word). Split invariance holds across calls of different sizes as
  long as each pad store lands at its tick.
- Mutant campaign. `tools/si_mutants.py` runs an unmutated control and eleven planted mutants (a poll latch point,
  a port-bound comparison, the port stride, a stick axis swap, a trigger-versus-click swap, a rumble polarity,
  a write-one-to-clear rule, a region fall-through and one for each of the three new interpreter forms) on scratch
  copies, each applied exactly once; a survivor, a timeout or a build error is never counted as a detection. The
  interpreter-form mutants are `bclr_bo12` (detected by `forms_compare_record`), `rlwimi_merge` (detected by
  `forms_logical`) and `stwux_update_order` (detected by `forms_memory_refusals`); the expected values for those forms
  still come from the independent vectors of `tools/forms_reference.py`. The campaign is enrolled as the canonical
  stage 18m and runs in the native lane (see [Local cost and CI](#local-cost-and-ci)). Only a fully detected campaign
  is cached, and `GC_SI_MUTANTS_FRESH=1` forces a cold re-measure.
- Installed route. The two installed builds replay the tape through `gc_set_pad_port`, `gc_read_guest_time` and
  the video and pad read-outs, as described in Installed pad qualification.
- Stage pin. The canonical check compares the landed SI stage set with the pin file `fixtures/si-stages.txt` as it
  is in the working tree. A marker file deleted without the same edit to the pin fails the gate. A marker deleted
  together with its pin line is NOT caught by the gate today; only review of the pin and git history catches it. The
  pin is review-controlled, and binding it to a separately admitted artifact is a known limitation deferred to a
  future reviewed admission of `tools/check.py` (v0.7).

The limits that frame all of it, each on one line:

- spec-derived, hardware-unverified
- rule-following, not hardware accuracy
- no SI interrupt delivery on homebrew-si-1 or earlier profiles
- no libogc or retail compatibility claim

Where the project had to choose, the choice and its label are on [the deviations page](si-deviations.md).

## SI limits

- No interrupt delivery of any kind on `homebrew-si-1` or earlier profiles: the SI, PI and decrementer paths do not
  exist there, and that guest polls status bits. Interrupt delivery exists only on `homebrew-int-1`
  ([its document](homebrew-int-profile.md)), where an original interrupt-service guest reproduces the same tape,
  pixels and rumble records; that guest never writes SICOMCSR, so it never raises an SI interrupt. SI line derivation
  and delivery are covered there by the native line tests (`int_lines_api` and `int_api`), not by the guest or by
  the planted mutants, which cover delivery, return and priority rules but not the SI line derivation (see
  [the deviations page](si-deviations.md#interrupt-re-run-in-v07)).
- No audio, DSP or ARAM, no GX or EFB (the guest draws into the external frame buffer and the frame API reads a
  field-end snapshot), no PAL, no hardware timing, no transfer latency and a transfer-start bit that is never
  busy. Time is model ticks of retired instructions, never hardware cycles.
- No libogc `PAD_Init` first contact: the list of what it touches that is absent (SIEXILK behavior, the video
  register at offset 0x6C, decrementer alarms, SI interrupt delivery on the earlier profiles and low-memory globals) is on the deviations
  page as a first-contact list, not as a compatibility claim.
- Only the standard pad is answered, in analog mode 3. Calibration, stick range, mapping, physical controllers and
  the rumble motor are host policy.
- Every single-source or project-defined item (first poll offset and cadence, RDST polarity, INBUF lock, origin,
  ID third byte, click threshold, no-response timeout, transfer latency) is spec-derived, hardware-unverified.
- The independent model and the core agree under project rules written by the same project. Independence is
  process-level, and the sources it read share one lineage.
- The source-reading log is dated and says which pages were fetched and which were recalled; protected content,
  firmware and games are not used.
- The canonical gate caches the mutant campaign by a digest of its inputs. The +8 s bound on the lane total is
  measured with the mutant cache warm: the minimum of at least five interleaved warm runs per lane, with host load
  recorded. A cold (cache-miss) run builds and runs every mutant. At the stage 18m landing the cold round took 57.37 s
  for the normal lane and 55.87 s for the sanitizer lane at one-minute host load averages of 13.35 to 9.50 and 9.50
  to 7.26, against warm minima of 17.23 s and 16.25 s. That cold cost is not covered by the +8 s bound and is a known
  limitation of the local check, not a result about the emulator. A serial lane run is a fallback that is measured and
  reported but not gated. All eight planted mutants were detected in that round; a first run with an empty cache, a
  changed source tree or a forced fresh run pays the cold cost again.

## Evidence inventory

| Boundary | Observed automated evidence |
|---|---|
| Synthetic machine | Exact original semantic, unsupported-form, lifecycle, bounds, isolation and generated-input inventory; legacy capability value 7 retained |
| DOL/static ELF | Required semantic/header/range/overlap/entry/metadata and cross-format ownership/refusal/reset cases; homebrew capability value 1543 |
| Measured integer forms | `forms_api`: twelve named cases in both canonical lanes and the standalone package proof, with an exact-inventory check, a wrong-result control and ASan/UBSan execution. 224 ISA-derived vectors cover the twelve probed forms (operands, aliasing, base register zero, condition-register and RAM edges, refused and faulting variants with full-state preservation, synthetic-profile refusal, forty-four neighbouring forms pinned as refused). The four time-base encodings are pinned as refused on the synthetic and flat profiles and are implemented only on `homebrew-vi-1` (see the guest-time row below). A stdlib script, `tools/forms_reference.py`, re-derives every tagged expected value from the instruction-set pseudo-code, and `tools/check.py` runs it before the build in both canonical lanes with changed-literal, dropped-tag, absent-script and zero-vector controls, so a literal edited together with the emulator fails the gate. These are project policies for the probed draft guest, not hardware observations or general PowerPC compatibility |
| Guest time, address windows and polled VI (`homebrew-vi-1`) | `time_mmio_api`: sixteen named cases in both canonical lanes and the standalone package proof, with an exact-inventory check, a wrong-result control (exit 42 with an exact marker) and ASan/UBSan execution. They cover the profile and options contract, `gc_read_guest_time`, time-base reads through `mfspr` 339 and `mftb` 371 (identical across call budgets 1, 17, 4096 and irregular mixes), refusals, alias and fault postconditions, the access-width matrix, the unchanged flat profile, the 34-half VI register table, closed-form polled vectors (a line-counter poll leaves after exactly 20,597 retired instructions and an interrupt-status poll after 10,299), one boundary per call, guest misprogramming fallbacks, split invariance and a seeded MMIO stream fuzz: 192 short programs (12,288 retired instructions each, so register-file access and the first half-line boundaries but no field start) and six long clean-loop programs that run past the first field start with randomly programmed timing registers, all under call budgets 1, 17 and 4096 with a non-vacuity gate on interrupt statuses set and timing changed. The stdlib script `tools/time_reference.py` re-derives every tagged literal (174 vectors, 268 tags) from exact NTSC rationals, the PowerPC and VI field layouts and an instruction-level model of each guest over its own beam, before the build in both lanes, with a self-test (four mutation classes, fourteen known answers) and canonical changed-literal and dropped-tag controls. `allocation_api` has four more cases (eight in total): the new constructor's allocation failures, its lifecycle, the 32-bit time-base low-word wrap through a private test seam and a seeded MMIO store stream with the beam invariants checked after every call. Capability value 7719 for `homebrew-vi-1` (the guest-time and MMIO capabilities plus `GC_CAP_VIDEO`, 32); the synthetic 7 and flat 1543 are unchanged, and the normal archive exports exactly four new symbols against v0.4 (`gc_create_homebrew_ex`, `gc_read_guest_time`, `gc_query_video` and `gc_read_video`) and no private seam. Ticks are model ticks of retired work, never hardware cycles. Every timing, interrupt-status, alias and width rule that no cited source fixes is project-defined and hardware-unverified; 32-bit window atomicity is not claimed as tested. See [the profile document](homebrew-vi-profile.md) |
| Field-end latch and raw frame API (`homebrew-vi-1`) | `video_api`: twelve named cases in both canonical lanes and the standalone package proof, with an exact-inventory check, three failing-control modes (exit 42, one exact stderr marker, empty stdout) and ASan/UBSan execution. They cover the 48-byte layout and capability 7719, the fixed validation order and poison-filled refusals, the lifecycle, 26 hostile blank scenes, the page-offset vectors, the exact-extent edges at the RAM end, latch timing (serials at exactly 2,702,700 x serial retired), an original compiled guest whose eight fields (2,457,600 bytes) equal a literal band specification and a seeded write-stream fuzz of 48 programs and 308 latches checked against each program's own store timeline. `tools/video_reference.py` re-derives every tagged literal (84 vectors, 223 tags) without emulator bytes and has its own self-test, and `tools/build_vi.py --check` verifies the admitted guest product offline without invoking the producer, with a 25-case `--self-test` of its refusals that both canonical lanes run before the build, with failing-result, accepting-validator and missing-script controls. The installed `--vi` route (see Installed VI qualification) reads the same eight fields through the installed interface and records a hashed receipt. Twenty planted mutants and four extras were each detected; two equivalents are recorded. A frame is a field-end snapshot of an XFB, with no color conversion; every rule is project-defined and hardware-unverified. See [the profile document](homebrew-vi-profile.md) |
| Untrusted containers | Fixed caps and explicit accept/refuse matrices plus 64 fixed-seed cases per format, at most 512 bytes and 16 retired instructions per admitted campaign case |
| Allocation lifecycle | Every constructor ownership site and replacement allocation failed deterministically for both formats; full RAM/register/profile/caps/terminal/future-reset preservation, cleanup and zero-allocation reset/inspection |
| Memory/UB | Actual ASan/UBSan compile/link/run of both normal and private actual-source variants and all native executables |
| Harness and oracles | Exact active reports; wrong words/maps/results, insufficient work, missing output, contradictory admission, missing/skipped/duplicate/zero-check and malformed evidence refuse |
| Installed adoption | Initial and relocated consumers for four legacy routes plus the exact surface route and the exact VI route (all 2,457,600 field bytes against a literal specification, a hashed `vi_output` receipt, reader bounds, a wrong-container refusal, a first-palette-byte mutation and an identity mutation); actual archive/compiled-header/caller-file identities, complete PGM oracle, conflict/wrong-prefix/path checks and specific input/output controls |
| Interrupt profile (`homebrew-int-1`) | the interrupt stage inventories and the installed `--irq` route (exactly 3,728 bytes; nominal, fine and mixed partitions; wrong-partition, raw-flip and starved-handler failure controls; a hashed `irq_output` receipt in both builds). The case-to-stage mapping, the property table and the cost bound are in Interrupt inventories and cost, and the limits are in [the profile document](homebrew-int-profile.md) |
| Private boundary | Macro only on private test targets, defined-global symbol inclusion/exclusion, no private header/control/variant in normal installed artifacts |
| Freshness and routing | Exact core/header/build/tool/test/consumer/fixture/doc/workflow/config and output identities; post-generation PGM receipt validation; isolated stale/missing refusal removes old pass receipts; matching digest cannot conceal a drifted no-op regression command |
| CI preparation | Four hosted Linux jobs (native, sanitizers, pinned-Debian adapter, mutants) behind one fail-closed `ci-ok` rollup. With the mutant campaigns in the mutants job the longest job of a run was a median 374 s (334 to 593 s, four runs); with the campaigns in the gate lanes it was 520 s (338 to 612 s, five runs). Before the Anarch tests it was 414 s (317 to 451 s, three runs) with the trimmed gate and 618 s (614 to 725 s, three runs) before the trim; run IDs are in [Local cost and CI](#local-cost-and-ci) |

The separate report inventories remain mandatory. Empty reports and successful CTest
exit alone cannot qualify a result. Passed-output capture is bounded to 1 MiB to retain
complete strict JSON. Host timeout cleanup covers the attributable direct child;
descendant trees and asynchronous native recovery remain unqualified.

## Provenance and claims

[Original mnemonic source](../fixtures/original-dol.s), [independent goldens](../fixtures/original-dol-golden.json)
and [admission](../fixtures/original-dol.json) separate source, builder, instruction/map
expectations, arithmetic oracle and generated bytes. The project-owned Python builder
uses no external toolchain/runtime or copied converter code. Original DOL bytes and
mnemonic source remained unchanged when ELF was added. The arithmetic oracle is
6+5+4+3+2+1=21 with independently authored native and consumer assertions.

Digests/schema establish local identity and consistency, not authenticated authorship,
hardware correctness or permission. Admissions are explicit reviewed maintenance and
never automatically refreshed during checking. For these fixtures, no third-party assets, protected
firmware, games, saves or SDK materials were acquired. This evidence selects no software-release channel or
distribution of builds; the source repository itself is public under the Apache License 2.0
(see `LICENSE`), which this evidence does not qualify or extend to third-party material. Release 0.6.0
publishes the upstream Anarch source and a build of it; see
[Release 0.6.0 claim and limits](#release-060-claim-and-limits).

Original C/startup/linker sources, development producer distribution and bundled
component notices, actual linked inputs and generated bytes have separate rights
records in [compiled admission](../fixtures/compiled/admission.json) and, for the VI guest,
[VI admission](../fixtures/vi/admission.json). Only original
inputs are linked, without CRT/libc/libogc/compiler runtime. The producer stays outside
the runtime and installed package. No project redistribution/publication grant follows.

## Local cost and CI

Each successful canonical run emits `check-report.json` with monotonic preparation,
configure/build, native/control, package and total durations plus build counts. Normal
package receipts identify the exact tested archive/header and each admitted caller fixture product,
including `game.elf`, plus the PGM only after its post-package validation. The game output API stage
records its own `game_output_api_seconds`; package-stage time remains separately recorded as
`package_seconds`.
Per-run numerical observations are retained there and in execution summaries; changing
a prose timing table does not trigger a self-invalidating source/hash/retest cycle.

The normal package stage uses two fresh consumer builds to prove independent discovery
and relocation, and performs zero producer rebuilds. Its receipt distinguishes those
counts from native/control and compile/build timings; stage totals do not attribute the
observed time change to any one check. The private core source compilation supplies
distinct failure-injection evidence; normal production tests still execute the normal
library. The sanitizer lane performs no duplicate package proof.

Before it builds anything, the gate compares the names of its evidence sources and
artifacts with the checked-in list `fixtures/producer-evidence-names.txt`, in both
directions, and the normal package stage repeats that comparison. The package stage then
runs ten real refusals (six with a changed file, four with a missing file or module) and
one routing probe, in which a matching digest does not excuse a drifted regression
command. Each refuses before a consumer build, and input controls reuse an already-built
consumer. This is fewer actual refusals than before: the earlier gate ran 368 of them,
plus the routing probe. The other evidence names are now covered by the list comparison
and by the equality check on the recorded digests, not by an individual refusal run, so
the two are not equivalent coverage. No duplicate consumer build or producer rebuild
remains within a successful package run.

The hosted workflow runs four Linux jobs — native, sanitizers, the adapter in the pinned
Debian image, and the mutants job — and one fail-closed `ci-ok` rollup that branch
protection requires. The native and sanitizers jobs run the gate with `--campaigns skip`
and record every mutant campaign as not applicable. The mutants job runs
`--campaigns only`, once on a normal build and once on an instrumented one, after the
preflight and a configure; it runs no CTest. The gate refuses an `if:` or
`continue-on-error` on that job or its steps. Without the option, as in the local
command, the gate runs the campaigns itself. The gate lanes and the adapter print
`GATE_STAGE` lines with their stage seconds, and the gate lanes and the mutants job print
one `GATE_CAMPAIGN` line per mutant campaign; `python3 -I tools/stage_timings.py
<build-dir>` prints the gate's lines from a local receipt. Where the gate runs the
campaigns, `native_controls` already includes their seconds, so the two are not added.

The SI and IRQ mutant campaigns run on the native build only. Each builds its own plain
Release scratch tree with a scrubbed environment, which an instrumented run would only
repeat, so it records both as not applicable. The AI campaign runs on both builds.

Hosted job seconds on `ubuntu-24.04` runners, before and after this change and the
refusal reduction above. Each figure is the median of three runs, with the range.

| Hosted job seconds | Before (three runs) | After (three runs) |
|---|---|---|
| native | 487 (484 to 618) | 352 (317 to 451) |
| sanitizers | 614 (601 to 725) | 364 (247 to 414) |
| adapter | 32 (31 to 33) | 33 (33 to 33) |
| longest lane of each run | 618 (614 to 725) | 414 (317 to 451) |

The runs before are 52366884351, 52366930322 and 52366952618, and the runs after are
52388876314, 52388874109 and 52388877900. The sanitizer lane was the longest in two of
the three runs before; after the change neither gate lane is consistently the longest.
Hosted runners spread widely, and unchanged work also ran faster in the runs after (the
native mutant campaigns took about 19% less), so not all of the difference comes from
the change. The work it directly removed was a median 242 s of SI and IRQ campaigns in
each sanitizer run, and the native package stage fell from a median 61.0 s to 20.4 s.
These are hosted figures, not local estimates or emulator throughput.

Phase 77 added the Anarch replay to the native gate and the Anarch proofs to the adapter
job, then cut time from the two gate lanes without removing a check. The SI, IRQ and AI
campaigns run their mutants on up to four workers, each with its own scratch tree and
unmutated control; `GC_MUTANT_JOBS` (1 to 8) overrides the count. `anarch_api` replays its
twelve segments on two threads, and CTest starts it first.

The run before is 52845300407 (pull request, head
`5106d2b7987269862d57338186d29eb506b817e9`), which has the `anarch_api` case and none of
the new adapter steps. The runs after are 52879880076 (pull request) and 52879885145,
52879888141 and 52879890992 (started by hand), all four at head
`9ee3ec01cac0150ea414cc5fefdcd4c36f6aeff2`. The commit that adds this entry is later and
was not the one measured. Each column is one run and one sample.

| Hosted seconds | Before 52845300407 | After 52879880076 | After 52879885145 | After 52879888141 | After 52879890992 |
|---|---|---|---|---|---|
| native job | 639 | 467 | 469 | 608 | 612 |
| sanitizers job | 536 | 293 | 520 | 471 | 397 |
| adapter job | 52 | 290 | 352 | 421 | 507 |
| longest job | 639 | 467 | 520 | 608 | 612 |
| native `prepare` | 66.9 | 68.6 | 67.7 | 85.4 | 86.7 |
| native `ctest_and_checks` | 233.9 | 173.6 | 195.4 | 242.4 | 237.3 |
| native CTest wall | 184.79 | 126.14 | 113.46 | 170.23 | 168.79 |
| native `native_controls` | 280.4 | 163.0 | 141.4 | 208.2 | 208.0 |
| native campaigns SI, IRQ, AI | 139.3, 86.9, 53.3 | 80.3, 49.3, 31.6 | 71.5, 42.2, 27.3 | 102.8, 61.4, 42.2 | 104.1, 60.1, 42.0 |
| sanitizers `prepare` | 86.5 | 59.4 | 87.0 | 86.7 | 68.9 |
| sanitizers `ctest_and_checks` | 230.3 | 133.3 | 275.5 | 237.6 | 215.3 |
| sanitizers CTest wall | 131.32 | 81.44 | 137.79 | 136.36 | 105.49 |
| sanitizers AI campaign | 174.6 | 70.5 | 115.0 | 104.6 | 78.6 |

Every run after detected SI 11 of 11, IRQ 15 of 15 and AI 18 of 18 in the native lane,
and AI 18 of 18 in the sanitizer lane. Only the adapter job prints its CPU: Intel Xeon
6975P-C before, and AMD EPYC 9V74, AMD EPYC 9V45, Intel Xeon 6975P-C and AMD EPYC 9V74 in
the four runs after, in column order. Each job has its own runner, so those names say
nothing about the gate runners.

The goal was a longest job back near the Phase 73 median of 414 s. **It is not met.** The
longest job was over 451 s, the top of the Phase 73 range, in all four runs. It was
shorter than the 639 s before in each, but runners vary as much as the change does: the
same head gave a native job of 467 s and of 612 s. In the 612 s native job the largest
parts were `ctest_and_checks` 237.3 s (CTest wall 168.79 s, which is `anarch_api` alone),
`native_controls` 208.0 s (of which the campaigns 206.2 s) and `prepare` 86.7 s. In the
520 s sanitizer job they were `ctest_and_checks` 275.5 s, `native_controls` 115.7 s and
`prepare` 87.0 s. One `anarch_api` segment holds 2781 of the 4350 frames, so two threads
can at best take the test to about 64% of its one-thread time; on the hosted runners it
took 113 to 170 s, against 159 s before, while now running beside the other tests.

The next cut named then was to move the mutant campaigns of the gate lanes into a job of
their own. Subtracting them from the runs above gave native 306 to 406 s and sanitizers
222 to 405 s, by arithmetic only. A hand-started run could still be held by the adapter
job, which took up to 507 s here and would need its Anarch timing and RetroArch steps in
another job. The first cut is made and measured below; the second is not made.

Adapter job steps against the estimate made before the runs:

| Adapter step | Estimate s | 52879880076 | 52879885145 | 52879888141 | 52879890992 |
|---|---|---|---|---|---|
| Install adapter build tools | 45 to 70 | 43 | 35 | 28 | 48 |
| Checkout, header, compile, self-test with the Anarch controls, relay field time | 50 to 65 | 46 | 34 | 44 | 47 |
| Build the core for Anarch | 5 to 15 | 5 | 5 | 5 | 6 |
| Anarch colour table | 30 to 90 | 22 | 15 | 19 | 22 |
| Anarch through the libretro callbacks | 70 to 140 | 132 | 86 | 109 | 132 |
| RetroArch run and its control | 90 to 150 | 34 | 34 | 34 | 34 |
| Anarch field time (hand-started runs only) | 110 to 220 | not run | 132 | 171 | 208 |
| Whole job | 400 to 750, hand-started | 290 | 352 | 421 | 507 |

Phase 78 moved the mutant campaigns of the gate lanes into the mutants job. The four runs
below are at head `c54376f7b718b4d0432522c0d17558c408198988`: 52901597005 (pull request)
and 52902386399, 52902399424 and 52902412569 (started by hand). The commit that adds this
entry is later and was not the one measured. Hand-started runs also time Anarch in the
adapter job. Each column is one run and one sample.

| Hosted seconds | 52901597005 | 52902386399 | 52902399424 | 52902412569 |
|---|---|---|---|---|
| native job | 334 | 380 | 340 | 198 |
| sanitizers job | 309 | 281 | 289 | 368 |
| adapter job | 288 | 357 | 593 | 330 |
| mutants job | 255 | 198 | 255 | 223 |
| longest job | 334 | 380 | 593 | 368 |
| mutants job, native campaigns SI, IRQ, AI | 80.7, 45.6, 31.2 | 60.2, 37.1, 24.6 | 81.2, 46.6, 30.9 | 69.7, 41.5, 26.1 |
| mutants job, instrumented AI campaign | 80.5 | 62.6 | 78.5 | 70.8 |

Every run detected SI 11 of 11, IRQ 15 of 15 and AI 18 of 18 on the native build and AI
18 of 18 on the instrumented one.

The goal is met when the median of the longest job over these four runs is at or below
414 s; `ci-ok` is not counted. After Phase 77 the median longest job of five runs was
520 s: the four runs after in the seconds table above, and 52882271912 (pull request, head
`417ade3ac33286ffb2d93dc4239ca0cc74b9647d`, longest job 338 s).

Split verdict: met, median longest job 374 s

One run was still over 451 s: in 52902399424 the adapter job took 593 s on an AMD EPYC
7763, 254 s of it the Anarch field time and 168 s the libretro replay. Runners vary, and
the same head gave native jobs from 198 to 380 s, so not all of the difference from 520 s
comes from the split. The field times of the three hand-started runs are in
[Field timing](field-timing.md); the Anarch p95 on that AMD EPYC 7763 was 23.134 ms, over
the 16.683 ms budget.

There is no matrix, cache or artifact upload in the contract lanes. Inspect actual hosted
timings before adding a cache, matrix, dependency or concurrency. Versioned regression
routing is validated and freshness-bound so a generic CMake detection no-op cannot
qualify.

A manual, non-gating local benchmark times guest execution separately from reset:
`python3 tools/bench.py --tree .`, with `--rev <commit>` added to compare two source
trees built with identical flags outside the repository. It uses only the public API,
runs the admitted surface fixture and a tight store loop, resets before every sample
outside the timed window, and reports the minimum and median of at least nine samples
with nanoseconds per retired instruction. It is not a CTest case and is not referenced
by `tools/check.py`, the build files or the workflow; it exits nonzero only for a harness
failure or workload drift, never for a slowdown. The numbers are a local regression
baseline measured from a cold cache after reset. They are not hardware cycles, an
emulator speed claim, a hosted estimate or an absolute threshold, and the local
`--rev` comparison is not a hosted base-build job. Four such comparisons of the
Phase 14 core (model-tick accounting after every retired instruction, address windows
and the VI beam) against the pre-phase core, on one shared, loaded macOS arm64 host,
read 0.999 to 1.083 times for the `store_loop` minimum and 1.037 to 1.143 times for the
`surface` minimum; medians read 5% to 23% higher and no cause is inferred. Three
later comparisons at phase close read 0.987 to 1.016 and 1.090 to 1.200 times; the
`surface` window is only 3.4 to 5.5 microseconds long, so the +15% tolerance chosen for
it was exceeded in two of those three runs on the same loaded host, and an idle-host
re-measurement is still open. This is local, non-gating model work, not hardware cycles,
and the tool does not run a `homebrew-vi-1` machine.

Phase 15 enrolled `video_api`, the video reference stage, the offline VI guest check and
the installed `--vi` route in both canonical lanes against a local budget of at most 8 s of
added time over the pre-phase lane totals and under 60 s in total. On the same shared,
loaded host (one-minute load average 9 to 13) the three pre-phase runs took 11.4 to 12.0 s
(normal lane) and 13.5 to 18.5 s (sanitizer lane). Because those totals moved by as much as
the effect measured, the enrolled lanes were compared against an exported pre-enrollment
tree in interleaved pairs (36 lane runs, all passing). After two cost reductions (the
guest's one-instruction split schedule bounded to the first two fields of the long programs,
and the producer-probe module loaded on first use) the paired deltas were +4.1 to +5.4 s in
the normal lane and +5.0 to +12.0 s in the sanitizer lane (median +7.1 s), with enrolled
totals of 18.0 to 22.1 s and 22.0 to 28.5 s. `video_api` itself took about 2 s in the
normal lane and 5 to 6 s under ASan and UBSan. The sanitizer lane therefore met the budget
on the median and not on the worst pairs; whether repeated-run minima at phase close meet
it is recorded in the execution record with the host load, not in this table of prose. The
numbers are one host's local, non-gating observations, not hosted estimates, hardware
cycles or emulator throughput.

Actual local tools: Apple Clang 21.0.0, CMake/CTest 4.4.3, Python 3.14.4, configured native
archive/symbol tools and actionlint 1.7.12 on macOS arm64. CMake 3.24 is a provisional
feature floor, not tested minimum support. Package identity currently uses the tested
Unix static-archive and Makefiles layout; Windows, other hosts and tool floors remain
unqualified. Scoped deterministic Darwin archive/install metadata preserves tested bytes
across install/relocation; no cross-host binary-reproducibility claim follows.

## Interrupt inventories and cost

This section maps every case of the interrupt stage inventories to the test file that runs it and to the stage
of `tools/check.py` that requires it, then maps the required properties of the interrupt route to named existing
cases, then states the local cost bound. It adds no gate row, no workflow job and no dependency; the inventories
are the ones `tools/check.py` already validates, and the mapping is kept complete by a command that compares
this section with the stage table.

| Case name | Test file | Stage |
|---|---|---|
| `int_tracer_roundtrip` | `tests/int_api.c` | 19i |
| `int_profile_caps` | `tests/int_api.c` | 19i |
| `int_legacy_sums` | `tests/int_api.c` | 19i |
| `int_wrong_profile_refusal` | `tests/int_api.c` | 19i |
| `int_msr_classes` | `tests/int_forms_api.c` | 19f |
| `int_spr_srr_roundtrip` | `tests/int_forms_api.c` | 19f |
| `int_neighbour_refusals` | `tests/int_forms_api.c` | 19f |
| `int_forms_encodings` | `tests/int_forms_api.c` | 19f |
| `int_mtmsr_refused_unchanged` | `tests/int_forms_api.c` | 19f |
| `int_msr_reserved_masked` | `tests/int_forms_api.c` | 19f |
| `int_legacy_form_refusals` | `tests/int_forms_api.c` | 19f |
| `int_rfi_masks` | `tests/int_forms_api.c` | 19f |
| `int_delivery_terminal_state` | `tests/int_delivery_api.c` | 19d |
| `int_delivery_ee_gate` | `tests/int_delivery_api.c` | 19d |
| `int_delivery_entry_masks` | `tests/int_delivery_api.c` | 19d |
| `int_delivery_level_reentry` | `tests/int_delivery_api.c` | 19d |
| `int_delivery_storm_bound` | `tests/int_delivery_api.c` | 19d |
| `int_delivery_srr0_cases` | `tests/int_delivery_api.c` | 19d |
| `int_delivery_other_faults_sticky` | `tests/int_delivery_api.c` | 19d |
| `int_delivery_vector_content_fault` | `tests/int_delivery_api.c` | 19d |
| `int_delivery_zero_cost` | `tests/int_delivery_api.c` | 19d |
| `int_delivery_ee_enable_timing` | `tests/int_delivery_api.c` | 19d |
| `int_split_one_instruction` | `tests/int_split_api.c` | 19s |
| `int_split_cut_boundary` | `tests/int_split_api.c` | 19s |
| `int_split_wrong_split` | `tests/int_split_api.c` | 19s |
| `int_split_storm_ticks` | `tests/int_split_api.c` | 19s |
| `int_split_cut_rfi` | `tests/int_split_api.c` | 19s |
| `int_split_cut_ee_enable` | `tests/int_split_api.c` | 19s |
| `int_split_static_assertions` | `tests/int_split_api.c` | 19s |
| `int_split_random` | `tests/int_split_api.c` | 19s |
| `int_life_alloc_counts` | `tests/int_lifecycle_api.c` | 19l |
| `int_life_load_equals_reset` | `tests/int_lifecycle_api.c` | 19l |
| `int_life_failed_ops_hash` | `tests/int_lifecycle_api.c` | 19l |
| `int_life_pads_kept` | `tests/int_lifecycle_api.c` | 19l |
| `int_life_alloc_failure_five_profiles` | `tests/int_lifecycle_api.c` | 19l |
| `int_life_state_fuzz` | `tests/int_lifecycle_api.c` | 19l |
| `int_life_seam_absence` | `tests/int_lifecycle_api.c` | 19l |
| `int_life_reset` | `tests/int_lifecycle_api.c` | 19l |
| `int_dec_rebase_seam` | `tests/int_dec_api.c` | 19c |
| `int_dec_reset_value` | `tests/int_dec_api.c` | 19c |
| `int_dec_sign_bit_refusal` | `tests/int_dec_api.c` | 19c |
| `int_dec_deadline_edges` | `tests/int_dec_api.c` | 19c |
| `int_dec_split_cut_deadline` | `tests/int_dec_api.c` | 19c |
| `int_dec_forms_refusals` | `tests/int_dec_api.c` | 19c |
| `int_dec_closed_form` | `tests/int_dec_api.c` | 19c |
| `int_dec_latch_no_cancel` | `tests/int_dec_api.c` | 19c |
| `int_dec_priority_external_first` | `tests/int_dec_api.c` | 19c |
| `int_dec_stall_one_request` | `tests/int_dec_api.c` | 19c |
| `int_pi_registers` | `tests/int_lines_api.c` | 20l |
| `int_vi_6c` | `tests/int_lines_api.c` | 20l |
| `int_vi_line` | `tests/int_lines_api.c` | 20l |
| `int_si_line` | `tests/int_lines_api.c` | 20l |
| `int_level_reentry` | `tests/int_lines_api.c` | 20l |
| `int_lines_labels` | `tests/int_lines_api.c` | 20l |
| `int_pi_legacy_faults` | `tests/int_lines_api.c` | 20l |
| `int_lines_wrong_split` | `tests/int_lines_api.c` | 20l |
| `int_pi_width_matrix` | `tests/int_lines_api.c` | 20l |
| `int_lines_split_invariance` | `tests/int_lines_api.c` | 20l |
| `int_state_counters` | `tests/int_state_api.c` | 20n |
| `int_state_layout` | `tests/int_state_api.c` | 20n |
| `int_state_refusals` | `tests/int_state_api.c` | 20n |
| `int_state_consumers` | `tests/int_state_api.c` | 20n |
| `int_state_values` | `tests/int_state_api.c` | 20n |
| `irq_unit_level_ack_missing` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_starved_isr_guard` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_srr1_msr_roundtrip` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_ee0_no_delivery` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_level_ack_one_of_two` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_vector_dec` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_ee_set_with_pending` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_mask_off` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_wrong_profile_refusal` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_vector_ext` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_rfi_target_alignment` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_late_enable_hang_guard` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_reset_state` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_ext_over_dec` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_split_invariance` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_srr0_next_instr` | `tests/irq_unit_api.c` | 21u |
| `irq_unit_dec_edge` | `tests/irq_unit_api.c` | 21u |
| `irq_guest_rumble` | `tests/irq_guest_api.c` | 21g |
| `irq_guest_controls` | `tests/irq_guest_api.c` | 21g |
| `irq_guest_pixels` | `tests/irq_guest_api.c` | 21g |
| `irq_guest_cross_guest_equal` | `tests/irq_guest_api.c` | 21g |
| `irq_guest_layout` | `tests/irq_guest_api.c` | 21g |
| `irq_guest_split_invariance` | `tests/irq_guest_api.c` | 21g |

Properties and the named cases that meet them:

| Property | Named cases and evidence |
|---|---|
| Unit controls with floors and planted mutants | the `irq_unit_*` cases of `tests/irq_unit_api.c` (stage 21u) and the unmutated control plus 14 planted delivery mutants of `tools/irq_mutants.py` (stage 21m), each mutant detected by its named primary case |
| Seeded fuzz with non-vacuity gates | `int_life_state_fuzz` in `tests/int_lifecycle_api.c`: 200 seeded episodes whose measured coverage (calls ending with a nonzero mask, with the high mask bit set, and so on) must stay above fixed floors |
| Allocation-failure coverage on all five profiles | `int_life_alloc_failure_five_profiles` and `int_life_alloc_counts` in `tests/int_lifecycle_api.c` |
| Split invariance of delivery | `int_split_random`, `int_split_one_instruction`, `int_split_cut_boundary`, `int_split_storm_ticks`, `int_split_cut_ee_enable`, `int_split_cut_rfi` and the wrong-split control `int_split_wrong_split` in `tests/int_split_api.c`; `int_lines_split_invariance` in `tests/int_lines_api.c`; `irq_unit_split_invariance` in `tests/irq_unit_api.c`; `irq_guest_split_invariance` in `tests/irq_guest_api.c` |
| No guest rebuild offline | the offline admission check of the interrupt guest product reports `guest_producer_invocations` 0 in its receipt (`build/irq-proof.json`), and the package flow runs the installed guest without invoking the producer |

Cost of the interrupt route, measured on one macOS arm64 host (`Darwin arm64`) under a bound that was written
before the data. The figures are local regression evidence from a loaded shared machine (one-minute load
average 3 to 8), not hardware cycles, not a hosted estimate and not emulator throughput.

- Warm lane totals (`timings.total_seconds`, minimum over three warm rounds): 30.89 s for
  `python3 tools/check.py --build-dir build` and 29.20 s for the sanitizer lane, against registered bounds of
  36.98 s and 45.41 s (1.35 times the warm minima before the interrupt route was enrolled). Both hold.
- Cold lane totals, the first run after a comment-only edit of `CMakeLists.txt`: 95.70 s (sanitizer lane), inside
  its registered budget of 100.89 s, and 99.99 s (normal lane, 97.13 s on a repeat), over its registered budget
  of 82.17 s by 17.82 s. The normal-lane cold budget is therefore missed and is reported as a miss; the
  budget has not been changed. The owner waived this miss; the registered budget literal is left unedited.
- Mutant campaign: the cold campaign (empty cache) took 31.45 s against a registered target of 450 s, the warm
  run is a cache hit (0.0002 s), and the 900 s hook timeout remains the only hard cap. The campaign is
  compile-only and serial; each mutant costs about 2 s.
- No new cache, dependency or matrix cell was added for any of this.
- A manual, non-gating bench row, `int_guest` in `tools/bench.py`, advances the admitted interrupt guest through
  its whole 19-field window (51,351,300 retired instructions per sample) on the interrupt profile with every entry
  raised by the device lines, and checks the taken external and decrementer entry counts exactly after every
  sample. One valid sitting (six interleaved invocations of 15 samples with an A/A control) read 3.439 ns per
  retired instruction against 2.575 for the same tree's guest with external interrupts never enabled, a ratio of
  1.34 against a registered bound of 1.5. The frozen bench verdict does not read the row and is unchanged.

## QUAL-02 Deck limitation

The final recorded Deck qualification is a limitation, not a pass. On the
`steam-deck-zen2-4c8t-linux-x86_64` host class with the performance profile and quiet readings, the
normal lane missed the 20 s median at `cpu_api 22.919 s` and `cpu_sweep_api 20.148 s`, while `cpu_fuzz_api 19.559 s` passes.
The sanitizer lane passed at `cpu_api 30.564 s` against 80 s and the oracle at `oracle 0.696 s` against 20 s.
The clang comparison changed the normal lane by less than one percent, so the miss is the Deck's
sustained throughput, not code generation.

`relative cost is unmeasured` because no valid cost sitting exists: the macOS sitting was
refused as noisy and the Deck cost was not run, and the cost ratios are host-relative. The statement `the pre-registered bounds and stop rule are unchanged` holds, and no bound, baseline or verdict file was edited.
The rule `no further Deck sitting is authorized` holds. QUAL-02 stays open as a limitation. If
relative cost becomes necessary for a specific decision, the document explains what it would
settle and proposes the quiet Mac run first. No Deck measurement was taken for this phase.

## Floating-point qualification

The scalar single- and double-precision FPU in `homebrew-fpu-1` is spec-derived and
hardware-unverified. The canonical `fpu_api` tests, profile 8 sweep and fuzz controls
check the frozen integer model and refusal behavior. The [profile guide](homebrew-fpu-profile.md)
describes the third-party render and its limits. The float workload is non-gating.
The historical cost misses remain open and the capped audio timing sitting remains closed
and incomplete.

## Release 0.6.0 claim and limits

Claim: the model runs one third-party portable game, Anarch by Miloslav Ciz (CC0 1.0), through a
project platform layer. It says nothing about other games or retail software.

Evidence:

- [The platform layer and its tapes](../games/anarch/README.md#what-was-measured): on the measured
  tapes and level segments, every video field equals the frame that a host build of the same source
  drew, and every frame stays on the screen for two fields.
- Through the public libretro calls, the hosted adapter job replays 2,781 coverage frames and 223
  control frames against a table derived from the host build, and saves and resumes a state.
- The same job runs the installed core in headless RetroArch 1.14.0, which drives the game with A
  only and saves and loads a manual slot. The other buttons and the stick are proven through the
  libretro input callbacks.
- The [release inventory](release-rights-v0.6.0.md) records the published image. The release workflow
  plays that image on the packaged core before anything is published.
- [Field timing](field-timing.md#anarch-results) records the hosted times.

Unmeasured or unmet:

- Speed on a Steam Deck is unmeasured.
- The hosted p95 time per field was over the 16.683 ms budget on an AMD EPYC 9V74 (18.676 ms) and an
  AMD EPYC 7763 (23.134 ms). It was within it on an AMD EPYC 9V45 and an Intel Xeon 6975P-C.
- The game draws 160x120, doubled into 320x240, at ray subsample 2. There is no sound, and the game
  stores nothing.
- No physical controller was tried.
- Hardware behavior is unverified.

## Limits and next scope

This native loading qualification covers the original assembly guests and this exact admitted externally
compiled C ELF. General C/EABI/CRT/libc/libogc, devkitPPC/GCC, elf2dol and arbitrary
compiler output remain unqualified. Static format
acceptance and repeatable results do not establish ordinary homebrew or game compatibility.
The ELF address-pair policy and DOL overlap policy are explicit project choices.

No retail region/revision/firmware identity, retail reset/boot, hardware cycles,
paired singles, GQR, MMU, cache, GX, tear-accurate or hardware-timed VI scanout,
color calibration, interrupt delivery beyond the project-defined `homebrew-int-1` rules, PAL,
DSP execution/ARAM transfer/retail audio compatibility, SI beyond the project-defined `homebrew-si-1` register file,
standard-pad transfers, scheduled polls and host pad API, DI, EXI/cards, snapshots beyond the manual
states of the named titles, durable persistence, physical controllers or general game compatibility is claimed. The
polled VI register file, model clock and field-end frame latch of `homebrew-vi-1` are
project-defined and hardware-unverified. Native
embedding is not a security sandbox: accessible buffers and per-instance serialized
calls are caller obligations. Exhaustive fuzzing and descendant-process cleanup are
not established. LibFuturo adoption remains unqualified.

The v1.6 milestone targeted release 0.2.0 from green `main`. Broader admitted producer fixtures and
CPU coverage, sound in the game, more software and separate boot/media/persistence routes remain
future work requiring their own selected scope and evidence.

## VI/GX prerequisites

Treat the retained PGM as software-produced guest RAM. A VI register map, polled
timing and a field-end snapshot of the programmed external frame buffer, read out as raw
YUYV through `gc_query_video` and `gc_read_video`, now exist for `homebrew-vi-1` only
([its document](homebrew-vi-profile.md)); the flat and synthetic profiles have none.
Interrupt delivery exists only on `homebrew-int-1`; GX, hardware timing, color calibration and any tear-accurate or
per-half-line scanout remain absent. Timed video still requires hardware evidence for
the picture-register rules, guest-time scanout scheduling, memory-visibility evidence
and independent scanout checks. Hardware rendering also requires independently checked
GX command parsing/state behavior and pixel-format evidence. A host PGM, a software
surface, the polled register file or a field-end snapshot does not satisfy either
boundary. DSP/ARAM,
SI input, and retail firmware/disc boot remain separate selected machine boundaries.

## Sources

- [Zig signed downloads](https://ziglang.org/download/), [Clang cross compilation](https://clang.llvm.org/docs/CrossCompilation.html) and [compiled fixture admission](../fixtures/compiled/admission.json) — producer identity and bounded exact-fixture contract.

- [Native homebrew contract and primary format/ISA references](homebrew-profile.md), [synthetic profile](synthetic-profile.md) and [fixture admission](../fixtures/original-dol.json).
- [ELF generic ABI program headers](https://refspecs.linuxfoundation.org/elf/gabi4+/ch5.pheader.html) and [PowerPC ELF supplement](https://refspecs.linuxfoundation.org/elf/elfspec_ppc.pdf) — format conventions, not console startup.
- [Netpbm PGM specification](https://netpbm.sourceforge.net/doc/pgm.html) — P5 header/raster structure and sample interpretation; direct-Y codes here are not calibrated gray values.
- [CMake import/export guide](https://cmake.org/cmake/help/latest/guide/importing-exporting/index.html) — relocatable package mechanics.
- [Clang AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html) — instrumentation guidance; actual execution evidence is local.
- [GitHub workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) and [prepared workflow](../.github/workflows/check.yml) — preparation, not an observed hosted run.

## Compiled architectural state evidence

The exact admitted compiler ELF now has native tests for complete mapped RAM,
all GPR/CR/PC and separate LR preservation around refused calls and faulting
instructions. Independent hand-word vectors cover signed branch displacement
limits, link capture, masked LR targets and successful branch retirement before
an invalid-target fetch fault. Stack update tests cover old-source aliasing,
first/last mapped words, alignment/range and modular-EA refusals. The mapped
instruction window cannot reach true 32-bit PC wraparound; no such execution is
claimed.

Reset tests destroy caller source storage, execute partial call/stack paths and
labelled terminal variants, then compare every startup RAM byte and exposed CPU
field after repeated reset. The terminal variants only replace the idle word in
caller-owned memory; they are not additional admitted producer products. Positive
compiled evidence still uses the unchanged 796-byte ELF, independent input 6→29
oracle and ordinary bounded idle. Interleaved machines and both profiles test
isolation, sticky terminal reporting, output sentinels and retained future reset
content.

The canonical normal and actual ASan/UBSan gates require all 17 compiled native
cases and the existing 10 offline controls alongside unchanged legacy suites.
Each missing native case and the historical smaller report are rejected. Actual
package checks reject stale test sources/executable/JUnit and missing JUnit while
clearing seeded old pass receipts. Regression uses no guest-producer invocation;
installed proof uses exactly two consumer builds and now executes the same exact
compiled ELF through each prefix. Native state tests and installed adoption establish
distinct boundaries; neither establishes broader C/EABI/libogc/hardware compatibility.
