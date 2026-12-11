# Admitted game probe: synthetic direct entry

## Synthetic direct entry for the admitted game

This profile records the narrow, local scripted workload used to exercise the
installed GameCubicle C package. It describes a software embedding path for one
admitted guest; it does not qualify a GameCube boot, gameplay or hardware route.

The exact 2,488-byte ELF, project-authored source, compiler recipe and local-only
rights are recorded in the [admission](../fixtures/game/admission.json),
[recipe](../fixtures/game/recipe.json), [guest source](../fixtures/game-probe/guest.c),
[startup source](../fixtures/game-probe/start.s), [linker layout](../fixtures/game-probe/link.ld)
and [static probe report](../fixtures/game-probe/probe-report.json). Expected
observations and their ancestry are separately recorded in the frozen
[contract](../fixtures/game-oracle/contract.json), [tape](../fixtures/game-oracle/tape.json),
[oracle](../fixtures/game-oracle/oracle.json) and
[freeze](../fixtures/game-oracle/freeze.json). The admission grants local validation,
replay and qualification only. It grants no redistribution or publication authority.

The installed consumer calls `gc_create_homebrew_ex` with
`GC_PROFILE_HOMEBREW_AUDIO` and `GC_CONTENT_ELF`. This synthetic direct-entry
constructor uses GameCubicle's bounded static ELF loader for `PT_LOAD` segments
and starts at ELF entry `0x80003100`, with model time zero. The recipe's statement
that there is no ELF loader describes its build and toolchain inputs; it does not
describe this installed consumer path. This route remains direct entry and does
not exercise an IPL, firmware or disc boot. Before the first
guest instruction, all exposed GPRs, CR, LR and CTR are zero. Construction clears the
24 MiB range `[0x80000000, 0x81800000)`, maps the admitted ELF's `PT_LOAD` file bytes,
and leaves each segment's zero-fill tail zero. No IPL, firmware, disc loader or CRT
establishes this state. The original `_start` then sets its own stack register and
programs devices; those are guest startup actions, separate from machine pre-entry
state.

Device state at entry follows the versioned project profiles. VI has its reset
register image with display enable `DCR.ENB` clear, and the public query reports
`GC_NO_FRAME` until the guest reaches a field checkpoint. Guest-visible SI registers
and rumble records start at zero. The input tape is delivered through the host pad
API at its specified guest ticks; it is not a physical controller. AI
control/count/compare/volume and DMA registers start at zero with DMA disabled. The
PCM ring starts empty at generation 1, serial 0, and DSPCSR reads halted. Interrupt
MSR/SRR state and PI mask start at zero, the decrementer is `0xFFFFFFFF`, and no source
is pending. These are deterministic reset rules, hardware-unverified; they are not a
claim about console startup. See the [VI](homebrew-vi-profile.md),
[SI](homebrew-si-profile.md), [audio](homebrew-audio-profile.md) and
[interrupt](homebrew-int-profile.md) profiles.

The [homebrew CPU profile](homebrew-profile.md) documents the broader set of
permitted instruction forms. The exact linked ELF has 389 static instruction words:
11 in `.game.start` and 378 in `.game.text`. The forms and counts in the pinned
[probe report](../fixtures/game-probe/probe-report.json) are:

| ELF section | Statically present forms and counts |
|---|---|
| `.game.start` | `addi` 4, `addis` 2, `b` 1, `bl` 1, `sth` 3 |
| `.game.text` | `add` 6, `addi` 65, `addis` 28, `andi.` 3, `b` 7, `bc-bo12` 19, `bc-bo4` 6, `bdnz` 1, `bl` 4, `blr` 2, `cmpl` 1, `cmpli` 21, `lhz` 2, `lwz` 16, `mflr` 1, `mtctr` 1, `or` 9, `ori` 17, `rlwinm` 7, `sth` 14, `stw` 138, `stwu` 9, `subf` 1 |

The allowed subset contains forms this ELF does not use. Static presence counts do not
say how many times an instruction retires. The installed replay checks full execution
and terminal observations, not a per-form runtime trace.

The initial and relocated installed consumers replay 14 literal standard-pad events
at port 0 and compare 15 named checkpoints. At each checkpoint they check the mailbox,
all 768 raw YUYV422 bytes and video metadata, the exact PCM cursor range and
sample-position metadata without advancing guest time, and port-0 rumble state. The
complete tape covers 11,520 software-XFB bytes, 1,824 PCM frames (7,296 bytes), and 15
rumble records. It ends at tick 18,486,468 after 6,162,156 retired instructions.
Expected values come from the source-only model and literal tape, independently of
consumer observations.

The package receipt binds expectation/output digests, output coverage, both prefix
hashes and exact control inventories. Each prefix also checks wrong video, audio and
rumble expectations, truncated ELF and expectation inputs, and preservation of an
existing output file. Reproduce the canonical normal and actual sanitizer lanes with
the commands in [qualification](qualification.md#reproduction); only the normal lane
installs consumers.

The evidence demonstrates one narrow scripted headless embedding path for this exact
guest through the project's deterministic model and installed C package. No GameCube
route is qualified here: this does not establish boot or gameplay, GX/EFB, host display or audio playback, DSP
execution, physical hardware or controller behavior, third-party compatibility, or
general GameCube game support. The result is hardware-unverified. The in-process C API
is not a sandbox: callers provide valid accessible buffers and serialize calls on one
machine. Protected firmware, games, saves and SDK material are not used.
