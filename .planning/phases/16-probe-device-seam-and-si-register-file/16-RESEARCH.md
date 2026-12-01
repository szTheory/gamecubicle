# Phase 16: Probe, device seam and SI register file - Research

**Researched:** 2026-12-01
**Domain:** C emulator core device seam (MMIO region table, SI register file), Python independent oracle, pinned-producer probe, frozen canonical gate (`tools/check.py`)
**Confidence:** HIGH for the codebase seams, gate mechanics and probe mechanics (all read this session); MEDIUM for SI protocol facts (secondary lens research, not re-fetched); LOW and labeled for every project-defined SI rule.

Provenance tags used below: `[VERIFIED: path:lines]` = file opened with Read this session and the value quoted verbatim beside the claim; `[M]` = measured this session on one macOS arm64 host (scratch space, no repo file changed); `[CITED: path]` = taken from a v0.6 lens report in `.planning/research/` (secondary, not re-fetched); `[ASSUMED]` = design proposal or recalled fact needing owner/planner confirmation. No web fetch was needed: nothing here depends on a library whose docs could change a decision. The `research-plan` provider seam was not used for the same reason (no external library question).

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Probe and fallback gate (SEAM-01, SEAM-02)
- The first plan probes the real final SI guest source with the pinned producer (Zig 0.17.1 argv, hash/signature-checked reacquisition) and records emitted forms, helper calls and volatile-MMIO output before any SI register code is written. The source is constrained first (shifts/masks, no multiply, no signed or 64-bit math). The cut is at most 6 new forms and 5 semantic. — **Reversibility:** costly — the gate decides whether the compiled guest, consumer route and three requirements stay in v0.6, and it fixes the admitted guest source digest that Phase 18 binds.
- The gate decision (within cut / constrained first / moved to v0.7) is recorded in a phase gate-decision file; on a move, ROADMAP.md, REQUIREMENTS.md traceability and STATE.md are updated in the same plan. A changed guest source after the decision forces a re-probe (v0.5 lesson).
- The guest source used by the probe is written as a draft artifact owned by the probe plan; its final admission (source, recipe, producer, product, literal oracle committed before) stays in Phase 18.

#### Region-table MMIO seam (SEAM-03)
- A small static region table (base, span, per-profile enable, 32-bit read/write handlers) replaces `hw_read32`/`hw_write32`; the VI block becomes the first region and the SI block (0xCC006400, 0x100 bytes) the second. The RAM fast paths, the uncached alias, instruction fetch and `gc_read_memory` are untouched; only `mem_read32_slow`/`mem_write32_slow` dispatch changes. — **Reversibility:** costly — internal today, but every later device (AI, DSP, PI, GX) registers here and tests pin the fault at `0xCC006400` on `homebrew-vi-1`.
- Behavior is byte-identical on all existing profiles: capability sums 7719 / 1543 / 7, the `0xCC006400` fault on `homebrew-vi-1`, and all v0.1-v0.5 evidence including sanitizer and installed/relocated lanes. A region fall-through (unmapped address inside the hardware window) faults with no state change.
- Profile descriptor gains one `input` flag on a fourth row; id comparisons elsewhere stay as they are (they only compare against SYNTHETIC).

#### Profile and register file (SI-01)
- New additive profile `GC_PROFILE_HOMEBREW_SI` / `"homebrew-si-1"` through the existing `gc_create_homebrew_ex` path, adding `GC_CAP_INPUT` (16): 7719 + 16 = 7735, static per profile. — **Reversibility:** one-way — the profile id string, capability bit and sum are public contract values pinned by tests and later documents.
- Register file per the literal table in `tools/si_reference.py`: four channels of OUTBUF/INBUFH/INBUFL (stride 0x0C), SIPOLL 0x30, SICOMCSR 0x34, SISR 0x38, SIEXILK 0x3C, SIBUF 0x80..0xFF. Only aligned 32-bit access is allowed; other widths, misalignment and holes fault with no state change. State lives in a private struct allocated at create for the new profile only; allocation counts for existing profiles are unchanged and allocation-failure coverage extends to the fourth profile.
- TCINTMSK/RDSTINTMSK are stored-only registers that compute no interrupt line (v0.7 owns delivery). SIEXILK is stored with bit 31 as the lock per two code sources; the bit-0 conflict is logged.
- Layout, names and comments are original project words (facts only; no verbatim tables from YAGCD, libogc or Dolphin).

#### Standard-pad transfers (SI-02, SI-03)
- Manual transfers (SICOMCSR TSTART) complete synchronously at the TSTART store: zero latency, TSTART never reads busy, TCINT reads 1 after the store. Project-defined; stated on the deviations page in Phase 18.
- Commands: 0x00 (ID, 3 bytes; 0xFF aliases it), 0x40 with analog mode 3 (`40 mode motor`, 8 bytes), 0x41 (origin, 10 bytes). Unknown commands and 0x40 with a non-mode-3 mode byte give a distinct documented no-response marker (not the disconnected-port marker). A disconnected port reports no-response with NOREP and ERRSTAT/ERRLATCH set, COMERR and TCINT for a manual transfer, no RDST.
- INBUFH read locks both INBUF words until INBUFL is read; a poll during the lock is deferred, never torn (project-defined, single-document source; the no-lock alternative is logged). RDST polarity follows the two code sources (set = new data, cleared by the INBUF read) against one document that reads inverted; the conflict is logged, not silently resolved. SISR error bits are write-1-clear, RDST/WRST read-only; TCINT write-1-clear.
- Mode-3 byte layout, ID word 0x09000000 class, origin layout and motor encodings (0 stop, 1 run, 2 stop-hard, value 3 handled per the oracle) come from the oracle tables. Button wire bits and sticks use wire values (unsigned, 0x80 neutral); the click bits and analog trigger bytes are independent.
- In this phase the host pad store is fed through a private test seam; the public `gc_set_pad_port` arrives in Phase 17. A private `gc_test_si_state_hash` seam is created with the register file and joins every refusal test.

#### Oracle (ORACLE-01)
- `tools/si_reference.py`: stdlib-only, no shared code with the C (AST import gate like `time_reference.py`), literal tables T1-T8 from the research (register map, bit fields, mode-3 layout, command/length, ID/origin, motor, button map), each row tagged with two or more sources, with `--check` re-deriving every tagged C literal and negative controls modeled on `video_reference.py`. Source conflicts (RDST polarity, INBUF lock, SIEXILK bit, stick range, poll Y unit, SICOMCSR channel bits) are written to a conflict log. Independence is process-level, not source-level (the sources share a lineage), and the docs say so. — **Reversibility:** costly — enrolled tag names and literals become gate-checked inventory.
- Evidence double: hand-assembled word-vector guests exercise the register file through the CPU. They survive as the SI evidence if SEAM-02 moves the compiled guest to v0.7.

#### Canonical check and cost (SEAM-04)
- `ctest -j` bounded at `min(4, cpu_count)` with `GC_CTEST_SERIAL=1` fallback; three consecutive green runs per lane. One batched `tools/check.py` edit enrolls everything Phase 16-18 will need (CTest names, inventories, phrases, package evidence names) with one reviewed admission; any later edit is a new reviewed admission. — **Reversibility:** costly — `tools/check.py` is the frozen gate; a second edit needs re-review.
- Baseline cost is measured fresh against an exported pre-change tree, interleaved, at least five runs per lane, load recorded, before any enrolled test is added. Bound for the whole milestone: baseline plus 8 s per lane (checked in Phase 18). Mutant campaigns stay out of ctest or use serial resource locks; a timeout is never a detection.

#### Decided autonomously
- [Seam] Q: "Region table shape" → Selected: "static const array in machine.c with base/span/enable-flag and read32/write32 function pointers, linear search over at most three entries" — internal to one translation unit, no public symbol, replaceable without touching callers.
- [Seam] Q: "Where SI state lives" → Selected: "private header src/si.h mirroring src/vi.h, state struct embedded in gc_machine or allocated at create for homebrew-si-1 only" — private layout, no public contract.
- [Probe] Q: "Probe tool and record format" → Selected: "reuse tools/probe_vi.py/producer.py mechanisms by copy into tools/probe_si.py, recording forms, helpers and MMIO output as JSON plus a human gate-decision note" — tooling is outside the library and replaceable per phase.
- [Oracle] Q: "Table storage" → Selected: "literal JSON/Python dict inside si_reference.py with one source-tag list per row" — same pattern as video_reference.py; file-local.
- [Test] Q: "Test seam naming and exposure" → Selected: "gc_test_* private symbols compiled only into test targets, absent from the installed header and archive symbol baseline" — private and checked by the existing symbol baseline.
- [Test] Q: "Hand-assembled SI vector set" → Selected: "word vectors per register, per command, per refusal, plus a randomized access stream compared against the oracle through the same private seam" — test content, adjustable per plan.
- [Docs] Q: "Where the profile is documented" → Selected: "docs/homebrew-si-profile.md in the style of docs/homebrew-vi-profile.md, labeling every project-defined item" — doc layout is cheap to change; public limits wording lands in Phase 18.
- [Cost] Q: "Order of plan 1" → Selected: "probe and gate decision first, then ctest -j and baseline measurement, then the single check.py edit and admission" — sequencing within one plan, no persisted artifact beyond the files it names.

### Claude's Discretion
All internal naming, file splitting between plans, and the exact vector counts are at Claude's discretion within the constraints above.

### Deferred Ideas (OUT OF SCOPE)
- Poll scheduling, `gc_set_pad_port`/`gc_read_pad_output`, lifecycle rules (Phase 17).
- Compiled guest admission, consumer `--pad` route, mutant campaign, deviations page, DEBT-01 (Phase 18).
- SI/PI interrupt delivery, decrementer, VI offset 0x6C (v0.7); non-standard devices, analog modes 0-2/4, 0x42, `gc_read_pad_port`, PPM export, bench workload (future).
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| SEAM-01 | Pinned producer compiles the real final SI guest source before SI code; forms/helpers/MMIO output recorded; cut 6 new / 5 semantic; source constrained first | Section "Probe plan" (own accept table from `step()`, thin `tools/probe_si.py`, measured drafts, style rules, XFB object-size trap) |
| SEAM-02 | Over the cut after constraining => compiled guest, consumer route and requirements move to v0.7; hand-assembled word-vector double is the SI evidence | Gate-decision file format, pre-registered iteration budget, what a move edits; word-vector double needs no new PowerPC form |
| SEAM-03 | Region table replaces VI-hardwired accessors; `input` descriptor flag; sums 7719/1543/7 and the `0xCC006400` fault unchanged | Section "Region table refactor" (exact current structure, handlers per width, tests that pin it, the one test literal that must change) |
| SEAM-04 | `ctest -j min(4,cpu)` + `GC_CTEST_SERIAL=1`; 3 green runs per lane; one batched `check.py` edit, one admission; mutants never count a timeout | Sections "ctest -j", "Single batched enrollment and the admission" (inventory-equality problem and stage-gating recommendation) |
| SI-01 | `homebrew-si-1`, cap 7735, literal register table, aligned 32-bit only, faults with no state change | Sections "Profile row", "SI register file design" |
| SI-02 | Commands 0x00/0x40(mode 3)/0x41 byte layouts; distinct no-response for unknown/non-mode-3; disconnected port flags | Section "SI register file design" (command core, SIBUF flow, refusal marker proposal) |
| SI-03 | INBUF H-read lock, RDST/TCINT, write-1-clear, stored-only masks, synchronous TSTART | Section "SI register file design" + "Open source questions to freeze" (poll-delivery function needed in Phase 16 behind a private seam) |
| ORACLE-01 | `tools/si_reference.py`, stdlib-only, literal tables, 2+ sources per row, conflict log, `--check` + controls | Section "tools/si_reference.py design" (note: no AST import gate exists in the repo today) |
</phase_requirements>

## Project Constraints (from CLAUDE.md / AGENTS.md)

- Portable C core; no new dependency; small flat dependency trees; copy small mechanisms (memory: "Prefer copy over dependency"). [VERIFIED: AGENTS.md, MEMORY.md]
- Treat guest executable/container inputs as bounded untrusted data; admit fixture source, tools, assets, generated bytes and redistribution separately with exact provenance and independent expected-result ancestry. No protected firmware/games/SDKs/raw saves.
- Facts only from YAGCD/libogc/Dolphin; own names, layout and comments. Label every project-defined SI item "spec-derived, hardware-unverified"; green tests are rule-following and register-table agreement, never hardware accuracy or libogc/retail compatibility.
- Public artifacts self-contained: no personal paths, private workspace history, credentials. Sibling projects read-only. Do not inherit another project's license/publication/release state.
- Follow `.planning/AUTONOMY.md`: adopt supported reversible choices; ask only for material scope/authority/risk/cost, irreversible action or milestone boundary. Preserve explicit stops, caps and no-retry instructions. Automate verification early with negative controls and explicit test inventories; inspect measured CI cost; record reusable lessons.
- `workflow.test_command` is fixed by `REGRESSION_COMMAND` and is checked by the gate: `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` [VERIFIED: tools/check.py:105]. Flags cannot be added to the canonical command, so any mode switch must be an environment variable (as `GC_CTEST_SERIAL=1`) or a file-presence rule.

## Summary

Phase 16 is mostly already-solved mechanics applied to a new device. The VI seam (`src/vi.h`, `tools/video_reference.py`, `tools/probe_vi.py`, one batched `check.py` edit plus one `--admit`) is the template for every deliverable, and all of it was read this session. Four premises in the discuss context need correction before planning (next section), and one structural conflict needs a planner decision: the canonical gate checks inventories by **set equality**, so "pre-enrolling Phase 17-18 names in one edit" cannot be literal unless the new names are stage-gated by a repo-visible marker. Without gating, the gate is red from the edit until Phase 18 closes.

The probe is feasible but not a formality. Four scratch drafts of a plausible four-port SI guest were compiled with the real pinned producer (Zig 0.17.1, unchanged argv) and classified against the interpreter's actual accept set at this revision [M]: a natural-style draft gave 8 new forms (all semantic), progressively constrained drafts gave 7, 6 and 5 (5 semantic, total 5) — the cut is reachable but the margin is zero-to-one form, so the source discipline matters and the existing `probe_vi.py` table (frozen at the v0.4 interpreter) would over-count by roughly 8 forms and must not be reused as is. Also, declaring the two 614,400-byte XFB arrays the way `fixtures/vi/vi_guest.c` does makes the compile-only object 1.2 MB, which the probe tool rejects as "excessive file" (1 MiB limit): the SI guest should use fixed-address pointers for the XFBs (no array, no linker size asserts).

Manual SI transfers use SIBUF (128 bytes) as both command and response buffer, while INBUFH/INBUFL are filled only by polls. So Phase 16 needs the poll-delivery function (copy host store to INBUF, set RDST, honor the H-read lock) even though poll scheduling is Phase 17; it is exercised through a private seam. Everything else (region table, fourth profile row, register file, state-hash seam) is a bounded refactor with a clear pin set; the single existing test literal that breaks is `tests/time_mmio_api.c:223`.

**Primary recommendation:** Execute in six plans: (1) probe tool + frozen counting rule commit, draft guest, pinned probe, gate decision; (2) `tools/si_reference.py` tables, conflict log, self-test, and `docs/homebrew-si-profile.md` skeleton with final headings; (3) `ctest -j` flake probe + baseline, then the one stage-gated `check.py` edit rehearsed in a scratch tree and one `--admit`; (4) region table + fourth profile row + the forced test edits (no SI logic); (5) `src/si.h` register file, three private seams, `tests/si_api.c`, CMake/sanitizer wiring; (6) phase close (3 green runs per lane, frozen-file and symbol diffs, cost record).

## Corrections to the discuss-phase premises (planner must read)

1. **There is no AST import gate in the repo.** CONTEXT says "AST import gate like `time_reference.py`". `grep` for `import ast`, `ast.parse`, `ImportFrom` over `tools/*.py` and `tests/*.py` finds nothing; `time_reference.py` gets independence from `python3 -I`, `sys.dont_write_bytecode = True`, one explicit `sys.path.insert` and a read-only import of the sibling `forms_reference` [VERIFIED: tools/time_reference.py:30-33 `sys.dont_write_bytecode = True` / `sys.path.insert(0, str(Path(__file__).resolve().parent))` / `import forms_reference as isa`]. `si_reference.py` must therefore **add** an import-gate (parse own source with `ast`, require imports within a stdlib allow-list plus `forms_reference`/`time_reference`) with a planted-import negative control, as new work, not copy work.
2. **`GC_CAP_INPUT` already exists in the public header.** [VERIFIED: include/gamecubicle/gamecubicle.h:53 `#define GC_CAP_INPUT UINT32_C(16)`]. The header gains only the enum member `GC_PROFILE_HOMEBREW_SI` and the string macro for `"homebrew-si-1"`, plus comment updates (lines 109-119, 126-131).
3. **An existing test pins profile id 3 as invalid.** [VERIFIED: tests/time_mmio_api.c:223 `const int profiles[] = {GC_PROFILE_SYNTHETIC, 3, 99};`] The fourth row makes id 3 valid, so this becomes `{GC_PROFILE_SYNTHETIC, 4, 99}` (one deliberate edit of a v0.5 test; not covered by a `ref:` tag). `tests/allocation_api.c:168-170` also loops over exactly two profiles (`profiles[]={GC_PROFILE_HOMEBREW,GC_PROFILE_HOMEBREW_VI};for(unsigned pi=0;pi<2;++pi)` with `caps=pi?7719u:1543u`) and its `vi_info` helper picks the name with `id==GC_PROFILE_HOMEBREW_VI?"homebrew-vi-1":"homebrew-flat-mem1-1"` (line 160) — both must be generalized for the third homebrew row (this is the "third-to-fourth-profile allocation-failure coverage").
4. **The phrase `no interrupts, SI, audio or PAL` becomes false in Phase 16, not Phase 18.** It is a gate-checked constant [VERIFIED: tools/check.py:93-94 `VIDEO_PHRASES = (... "no interrupts, SI, audio or PAL")`] required in the public header (line 208), `docs/homebrew-vi-profile.md` (lines 272, 382), `docs/qualification.md` (line 195) and also present in `docs/libfuturo-fit.md:36` and `README.md:157`. Phase 16 changes the public header (new profile that has SI). Because the enrollment edit is the only edit of `check.py`, the reworded constant and the four-plus texts must land together in the enrollment plan (one commit pair), even though DEBT-01 is a Phase 18 requirement. Never loosen the check.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| MMIO address decode (region table) | Core (`src/machine.c` slow path) | — | Only the non-inlined slow path dispatches; RAM fast paths, alias, fetch, `gc_read_memory` stay untouched |
| SI register file, command core, lock/RDST/TCINT | Core private header (`src/si.h`) | — | Mirrors `src/vi.h`; no public symbol |
| Host pad store, state hash, poll delivery trigger (Phase 16) | Core private test seams (`gc_test_si_*`, alloc-test variant only) | Public API arrives in Phase 17 | Public `gc_set_pad_port` is out of scope; seams must never reach the normal archive or header |
| Profile identity, caps, create validation | Core (`profile_desc[]`, `gc_create_homebrew_ex`) + public header enum | — | Static per profile; one-way public values |
| Expected SI values | Python oracle (`tools/si_reference.py`) | `docs/homebrew-si-profile.md` conflict log | Independent literal tables; process-level independence only |
| Guest-source feasibility measurement | Tooling (`tools/probe_si.py`, pinned producer) | `fixtures/si-probe` draft | Offline recompute in CI, producer only on explicit local rebuild |
| Canonical gate (inventories, phrases, `-j`, admission) | Tooling (`tools/check.py`, frozen) | `fixtures/original-sum.json` digest | One batched edit + one admission |

## Standard Stack

No new external dependency (locked by AGENTS.md and the synthesis). Everything below is in-repo or already pinned.

### Core
| Component | Version | Purpose | Why Standard |
|-----------|---------|---------|--------------|
| C17, portable, `-Wall -Wextra -Wpedantic -Werror` | clang 21.0.0 (Apple) on this host [M: `clang --version`] | Core and tests | Existing flags `[VERIFIED: CMakeLists.txt:27]` |
| CMake / CTest | 4.4.3 [M] | Build, `-j` parallel ctest | `cmake_minimum_required(VERSION 3.24)` [VERIFIED: CMakeLists.txt:1] |
| Python (stdlib only) | 3.15.2 [M] | oracle, probe, gate | Existing tools are stdlib-only |
| Pinned producer Zig | 0.17.1 aarch64-macos, Clang 22.1.8 per Phase 13 record | Guest probe/compile | Reacquired by size + SHA-256 + minisign through OpenSSL 3 (`tools/producer.py`); archive and sidecar are cached locally under `~/.cache/gamecubicle-producer/zig-0.17.1/` [M: files present] |
| OpenSSL 3 | 3.6.3 at `/opt/homebrew/bin/openssl`, first on PATH [M] | producer signature verify | System LibreSSL fails `producer.py --self-test` (build lens), so keep the self-test manual |

### Supporting (in-repo templates to copy from)
| Template | Use |
|----------|-----|
| `src/vi.h` (row table, `vi_reset`, `vi_lookup`, `vi_read16/write16`) | shape of `src/si.h` |
| `tools/video_reference.py` (tag regex, `check_text`, `self_test` mutations, known answers) | shape of `tools/si_reference.py` |
| `tools/forms_reference.py` encoders `d_form`, `x_form` (`tools/forms_reference.py:57-66`) | encode word vectors in the oracle |
| `tools/probe_vi.py` (`parse_elf`, `decode`, `analyze`, `cut_verdict`, `producer_build`, `rebuild`, `self_test`) | probe mechanics |
| `13-GATE-DECISION.md` (frontmatter + counting rule + outcome + implement list) | gate-decision file format |
| 15-05 commits `ede3600` (edit) / `b1e840a` (admit) | enrollment/admission precedent |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Copy `probe_vi.py` (927 lines) into `probe_si.py` (CONTEXT default) | Thin `probe_si.py` that imports `probe_vi` read-only for `parse_elf`, `decode`, `is_fpu`, `barrier_name`, `loader_compatible`, `producer_identity`, `reduce_paths`, `producer_build` helpers and defines its own constants, accept table, `analyze`, `make_report`, `generate/check/rebuild`, `main` | **Recommended**, ~250-300 lines, matches how `build_vi.py` already imports `probe_vi` read-only (the `check.py` stale-copy list already carries both). It also leaves `probe_vi.py` byte-identical (it is a frozen v0.5 tool and `build_vi.py --check` depends on it). The self-test (probe_vi.py:683-876) cannot be reused because it hardcodes names; copy only that function, adapted (~0.3 s). Either way is within Claude's discretion; "small copied mechanism" is satisfied by copying the self-test and the constants, not the ELF parser. |
| Embed SI state in `gc_machine` | Separate allocation at create | **Recommended: embed.** `struct gc_machine` already embeds `gc_vi vi` and two 4 KiB arrays [VERIFIED: src/machine.c:38-61]; the SI struct is a few hundred bytes. Embedding adds zero allocation attempts, so `gc_test_alloc_fail_at(index)` (cap `if (index>16) return 0;` [VERIFIED: src/machine.c:11]) and the create attempt count (4 on the video profile [VERIFIED: tests/allocation_api.c:166-168 comment "plus the field-end latch buffer on the video profile only (attempt 4"]) are unchanged for the fourth profile (SI row keeps `GC_CAP_VIDEO`, so it is also 4). Security lens T-04 independently recommends no heap. |

**Installation:** none. **Version verification:** Python 3.15.2, CMake/CTest 4.4.3, clang 21.0.0, OpenSSL 3.6.3, `git 2.41.0` read from the tools this session [M].

## Package Legitimacy Audit

No external package is installed by this phase (stdlib Python, system C toolchain, already-pinned producer archive authenticated by `tools/producer.py`). The `package-legitimacy` gate was therefore not run and no package is `[ASSUMED]`.

**Packages removed due to [SLOP] verdict:** none. **Packages flagged [SUS]:** none.

## Architecture Patterns

### System Architecture Diagram

```
guest word (lwz/stw/lwzx/lwzux; 32-bit only for SI)
   |
   v
step() -> mem_read32 / mem_write32 ---- RAM fast path (aligned, mapped) ---> RAM bytes   [unchanged]
   | miss
   v
mem_read32_slow / mem_write32_slow  [GC_NOINLINE]
   |-- !windows or misaligned ------------------------------> FAULT (no state change)
   |-- uncached alias (0xC0000000..) ------------------------> RAM bytes                  [unchanged]
   |-- 0xCC000000 + 0x10000 window
   |        |
   |        v   region_find(ea) : static const table, <=3 entries, linear
   |        |--- no entry / entry disabled for this profile ---> FAULT   (0xCC006400 on homebrew-vi-1)
   |        |--- VI  {0xCC002000, 0x80} -> hw_read32/hw_write32 bodies moved verbatim (two 16-bit halves)
   |        '--- SI  {0xCC006400, 0x100, needs input} -> si_read32 / si_write32
   |                        |
   |                        v
   |            src/si.h:  row table (16 words + SIBUF 0x80..0xFC)
   |              write SICOMCSR --TSTART--> si_command(ch, SIBUF tx) --> response -> SIBUF, TCINT/COMERR/NOREP
   |              read  INBUFH   --> lock ; read INBUFH/L --> clear RDST
   |              write SISR     --> write-1-clear error bits
   |
   '-- 16-bit loads/stores (lhz/sth), 8-bit stores (stb/stbx), dcbf, instruction fetch:
        region read16/write16 handlers are NULL for SI => FAULT; stb/dcbf/fetch never reach the window   [unchanged]

host (Phase 16, private seams only; compiled into libgamecubicle_alloc_test, absent from normal archive):
   gc_test_si_set_pad(m,port,...)  -> host store (survives gc_reset)
   gc_test_si_poll(m,port)         -> si_poll_port: store -> INBUFH/L, RDST, lock-skip   (Phase 17 calls the same function from vi_boundary)
   gc_test_si_state_hash(m)        -> FNV-1a over SI fields + host store (0 for non-input machines)
```

### Recommended Project Structure
```
src/
  machine.c         # region table + 4th profile row + si state member + seams under GC_TEST_ALLOCATIONS
  si.h              # private: gc_si, row table, si_reset, si_read32/si_write32, si_command, si_poll_port, si_hash
  test_alloc.h      # existing private header (has #error without GC_TEST_ALLOCATIONS)
  test_si.h         # NEW (recommended): prototypes of gc_test_si_*; no #error, so si_api need not define the macro
include/gamecubicle/gamecubicle.h   # enum member + GC_HOMEBREW_SI_PROFILE only
tests/si_api.c      # case inventory, tagged literals, --wrong-result exit-42 control
tools/si_reference.py   tools/probe_si.py
fixtures/si-probe/{si_guest.c,start.s,link.ld,probe-report.json,probe.elf}
docs/homebrew-si-profile.md
.planning/phases/16-.../16-GATE-DECISION.md
```

### Pattern 1: Region table in `machine.c` (SEAM-03) — exact current structure

Current dispatch [VERIFIED: src/machine.c:131-169]:
- `hw_read32(m, ea, &out)`: `off = ea - GC_VI_BASE; if (off >= GC_VI_SPAN || !vi_lookup(off) || !vi_lookup(off + 2u)) return 1;` then `vi_read16(&m->vi, off, m->ticks, &high) || vi_read16(&m->vi, off + 2u, m->ticks, &low)` and `*out = (high << 16) | low`. Both halves are looked up before either is accessed (no partial effect), lower address supplies the high 16 bits.
- `hw_write32`: same lookup, then `return vi_write16(&m->vi, off, value >> 16) || vi_write16(&m->vi, off + 2u, value);`.
- `mem_read32_slow`/`mem_write32_slow`: `if (!m->windows || (ea & 3u)) return 1;` then alias offset, then `if (ea - GC_HW_BASE < GC_HW_SPAN) return hw_read32(m, ea, out);` else `return 1;`.
- 16-bit slow paths bypass `hw_*` and test `ea - GC_HW_BASE < GC_HW_SPAN && ea - GC_VI_BASE < GC_VI_SPAN` then call `vi_read16/vi_write16` directly (lines 186-187, 213-214). `mem_write8_slow` accepts only the alias (line 239 `if (!m->windows || !alias_offset(ea, 1, &off)) return 1;`), `mem_probe_slow` only the alias (line 229), `fetch_slow` only the alias (line 254). Constants: `GC_HW_BASE UINT32_C(0xCC000000)`, `GC_HW_SPAN UINT32_C(0x00010000)` (lines 117-118), `GC_VI_BASE UINT32_C(0xCC002000)`, `GC_VI_SPAN 0x80u` (vi.h:25-26).

Minimal refactor that keeps every byte identical:
1. Add `typedef struct gc_region { uint32_t base, span; uint8_t needs; int (*read32)(gc_machine*,uint32_t off,uint32_t*); int (*write32)(gc_machine*,uint32_t off,uint32_t); int (*read16)(gc_machine*,uint32_t off,uint32_t*); int (*write16)(gc_machine*,uint32_t off,uint32_t); } gc_region;` and `static const gc_region regions[] = { {GC_VI_BASE, GC_VI_SPAN, 0, vi_r32, vi_w32, vi_r16, vi_w16}, {GC_SI_BASE, GC_SI_SPAN, NEEDS_INPUT, si_r32, si_w32, NULL, NULL} };` [ASSUMED sketch; shape is the Decided-autonomously choice].
2. `region_find(m, ea)` does a linear search `ea - base < span` and skips rows whose `needs` flag is absent on this machine (`m->input`). Not found => fault.
3. Move the bodies of `hw_read32/hw_write32` verbatim into `vi_r32/vi_w32` (offset passed in). `mem_read32_slow`/`mem_write32_slow` call the region handler after the alias test; the 16-bit slow paths call `read16/write16` and a NULL handler faults. Byte stores, `dcbf` and fetch are not touched (they already refuse the whole window).
4. Add `uint8_t input` to `gc_profile_desc` and to `gc_machine` beside `timed, windows` [VERIFIED: machine.c:52 `uint8_t timed, windows;`], copied in `create_homebrew` where `m->timed=row->timed; m->windows=row->windows;` [VERIFIED: machine.c:357]. Existing rows get `input = 0`.

Tests that pin this behavior (must stay green, unmodified except the one literal in "Corrections" item 3):
- `tests/time_mmio_api.c`: `window_fault_postconditions` (addresses table includes `UINT32_C(0xCC006400) /* ref:win_fault_si_block */` on `GC_PROFILE_HOMEBREW_VI`, line 824), `window_alias_matrix`, `mmio_width_matrix` (word = two halves, `LWZX/LWZUX` reach the block, lines 1057-1097), `flat_profile_unchanged`, `vi_register_table`, `vi_timing_closed_form`, `vi_split_invariance`, `mmio_stream_fuzz`; their literals are re-derived by `tools/time_reference.py --check`.
- `tests/video_api.c` (guest oracle on the real VI guest, split invariance, fuzz) and `tests/allocation_api.c` (`private_vi_stream`, `private_time_wrap`).
- Add (Phase 16): a differential in `si_api` running the admitted VI guest and the hand vectors on `homebrew-vi-1` and `homebrew-si-1` and comparing every VI observable; a `homebrew-si-1` hole/fall-through matrix (0xCC006500, 0xCC006540..0xCC00657C, every non-32-bit width, misaligned) with the SI state hash unchanged.

Performance: the hardware-window slow path costs about 0.08 ns/instr (~3%) today and the table adds one pointer call [CITED: v0.6-BUILD-PERF.md section 3]; the RAM fast path is untouched, so no benchmark gate is needed (bench stays non-gating, deferred).

### Pattern 2: Fourth profile row (SI-01)

- Header: append `GC_PROFILE_HOMEBREW_SI` after `GC_PROFILE_HOMEBREW_VI` [VERIFIED: header:33-35 `GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI`], add `#define GC_HOMEBREW_SI_PROFILE "homebrew-si-1"`.
- `profile_desc[]` [VERIFIED: machine.c:107-111]: current third row `{GC_HOMEBREW_VI_PROFILE, GC_HOMEBREW_CAPS | GC_CAP_GUEST_TIME | GC_CAP_MMIO | GC_CAP_VIDEO, 1, 1, 1},`; new row `{GC_HOMEBREW_SI_PROFILE, GC_HOMEBREW_CAPS | GC_CAP_GUEST_TIME | GC_CAP_MMIO | GC_CAP_VIDEO | GC_CAP_INPUT, 1, 1, 1, 1}` with an added `input` column (existing rows `..., 0`). Sums [VERIFIED by arithmetic over header values 7+512+1024=1543; +2048+4096+32=7719; +16=7735].
- `gc_create_homebrew_ex` validates `(unsigned)options->profile>=sizeof(profile_desc)/sizeof(profile_desc[0]) || !profile_desc[options->profile].family` [VERIFIED: machine.c:370-372], so the new row is accepted automatically and id 4 stays refused. `gc_load_homebrew` already requires only `homebrew_family(m)` (line 377) and keeps the profile.
- Id-compare sites (`gc_destroy`, `gc_reset`, `gc_load`, `gc_load_homebrew`, two completion-pc tests in `gc_advance`) all compare only against `GC_PROFILE_SYNTHETIC` [VERIFIED: machine.c:92, 265, 317, 322, 636, 648]; the new row needs no change there. The comment block at machine.c:93-99 should be updated to say a new profile needs a row plus the `input` decision.
- `gc_reset` must call a new `si_reset(&m->si)` next to `vi_reset(&m->vi)` (line 278). `gc_advance` is **not** edited in Phase 16 (no poll scheduling), so the SI profile's VI behavior equals `homebrew-vi-1` by construction.
- Everything that enumerates profiles by hand: `docs/homebrew-vi-profile.md` (says "third, additive profile"), `docs/qualification.md` (capability literals), `README.md:157-158`, `consumer/main.c` (caps 1543 at lines 76/110/166, 7719 at 315 — unaffected), the header comment lines 109-119 ("a profile other than GC_PROFILE_HOMEBREW / GC_PROFILE_HOMEBREW_VI ... returns GC_INVALID_ARGUMENT") which becomes inaccurate and must be rewritten in the same commit.
- Symbol baseline: no new exported symbol (enum and macros only). The normal archive must still export exactly the baseline; verify with the same `nm -g` diff against the phase base revision used in v0.5 (15-06 Task 2) and the existing `validate_private_build` rule that no `gc_test_` name appears in `libgamecubicle.a` [VERIFIED: tools/check.py:1131 `if not expected<=private or any(name.startswith("gc_test_") for name in normal):`].

### Pattern 3: SI register file design (SI-01..03) — sketch against the oracle tables

All register facts below come from `.planning/research/v0.6-SI-PROTOCOL-ORACLE.md` section 1-2 [CITED, sources A+B+D unless noted] and must be re-derived by `si_reference.py`, not trusted from this document. Everything marked *project-defined* is a freeze choice.

Block: base `0xCC006400`, span `0x100`, 32-bit access only. Word offsets: channel n OUTBUF `0x00+0x0C*n`, INBUFH `+4`, INBUFL `+8` (n=0..3 gives 0x00,0x04,0x08 | 0x0C,0x10,0x14 | 0x18,0x1C,0x20 | 0x24,0x28,0x2C); SIPOLL `0x30`; SICOMCSR `0x34`; SISR `0x38`; SIEXILK `0x3C`; holes `0x40..0x7C`; SIBUF words `0x80..0xFC`.

State struct (explicit-width fields, no padding reliance; hash field by field, security T-03):
```
host (survives gc_reset in Phase 17; Phase 16 reset keeps it too):  pad[4] {device, buttons(wire 16-bit), sx, sy, cx, cy, tl, tr}
guest-visible (cleared by si_reset):  outbuf[4], inbuf_h[4], inbuf_l[4] (data bits only), sipoll, comcsr_fields, sisr_bits[4] (UNRUN,OVRUN,COLL,NOREP,RDST per channel),
   errstat[4], errlatch[4], lock[4], siexilk, sibuf[128], motor[4] (+ generation in Phase 17)
```
Keep the host store separate from the guest part so `si_reset` assigns the guest part only (Phase 17 lifecycle: reset keeps pads). [ASSUMED design]

Register semantics to freeze (mask, reset, kind per row, like `gc_vi_table`; every row hole/RW/RO/special, table-driven):

| Register | Rule (proposed) | Label |
|----------|-----------------|-------|
| OUTBUF n | RW, mask 0x00FFFFFF (23:16 CMD, 15:8 OUTPUT0, 7:0 OUTPUT1; 31:24 reserved read 0), reset 0 | sources A+D; mask project-defined |
| INBUFH n | RO, store accepted and ignored (VI `READ_ONLY` precedent, vi.h:50), read = ERRSTAT<<31 \| ERRLATCH<<30 \| data[29:0]; read sets `lock[n]` and clears RDST[n] | lock single-source (A); clear point: see question 1 |
| INBUFL n | RO, read = data; read clears `lock[n]` and RDST[n] | same |
| SIPOLL | RW mask 0x03FFFFFF (X 25:16, Y 15:8, EN 7:4, VBCPY 3:0), reset 0; no scheduling in Phase 16 | reset project-defined (D 492 and libogc 246 logged) |
| SICOMCSR | stored: TCINTMSK 30, RDSTINTMSK 27, OUTLNGTH 22:16, INLNGTH 14:8, CHANNEL 2:1; TCINT 31 write-1-clear then set by transfers; COMERR 29 read-only, cleared at the start of each TSTART and set on no-response; RDSTINT 28 read-only, computed = OR(RDST[0..3]); TSTART 0 never stored, never reads set | channel bits B+D, A silent/unclear; rest project-defined |
| SISR | channel n field at shift `24-8n` (ch0 29:24 ... ch3 5:0): bit0 UNRUN, 1 OVRUN, 2 COLL, 3 NOREP, 4 WRST, 5 RDST. Stores: write-1-clear for the four error bits (a clear of NOREP also clears ERRLATCH[n]); RDST/WRST ignored; bit 31 WR accepted, reads 0, no effect (OUTBUF is the command source for every transfer and poll) | WR no-op is project-defined; error-latch coupling single-source (A) |
| SIEXILK | RW mask 0x80000000 (bit 31 lock), reset 0; no behavior | A+B vs D (bit 0) conflict logged |
| SIBUF | 32 word rows, RW, reset 0, big-endian byte order (byte 0 is the top byte of the word at 0x80) | A+B+D |
| other offsets 0x40..0x7C, `>= 0x100` | hole: every access faults, no state change | — |

Access rules: aligned 32-bit only. The SI region has `read16 = write16 = NULL`, so `lhz/sth` fault; byte stores/`dcbf`/fetch never reach the block. A faulting access must leave `gc_si_state_hash` unchanged; a read with side effects (lock, RDST clear) takes effect only after the access validated (security T-09), and `gc_read_memory` never touches device state.

**TSTART (synchronous, at the SICOMCSR store).** Order inside one store: (1) apply write-1-clear to TCINT using the old value, (2) store the writable fields, (3) if bit 0 set run the transfer. libogc-style code writes TCINT=1 together with TSTART to clear the previous completion; clear-then-set order makes "TCINT reads 1 after the store" true. Transfer on channel `CHANNEL`: out_len = ((OUTLNGTH-1)&0x7F)+1 (0 means 128, security T-06), in_len likewise; command byte = SIBUF[0]; mode = SIBUF[1]; motor = SIBUF[2].

Command core (one pure function used by both the manual path and the poll path, so Phase 17 adds no new decode):
- disconnected port (`pad[ch].device == NONE`): result NOREP. Manual path sets SISR NOREP[ch], ERRSTAT[ch]=1, ERRLATCH[ch]=1, COMERR=1, TCINT=1; SIBUF unchanged; no RDST. [CONTEXT locked]
- attached port, `0x00` or `0xFF` (tx 1, rx 3): response `09 00 00` (ID word class 0x09000000; third byte project-defined constant 0x00, single-source [REC]).
- attached port, `0x40` with mode byte 3 and out_len >= 3 (tx 3, rx 8): response from the host store: byte0 = `0 0 N S Y X B A` with N forced 0 (project-defined), byte1 = `1 L R Z U D Rt Lt` (bit 7 always 1), byte2 sx, byte3 sy, byte4 cx, byte5 cy, byte6 trigger L, byte7 trigger R; clicks and analog trigger bytes independent. Motor byte decoded: `1` run, `2` stop-hard, every other value stop (project-defined; logs the libogc `&3` vs Dolphin `==1` masking conflict). Delivery into the motor level happens here (Phase 17 adds the public read).
- attached port, `0x41` (tx 1, rx 10): project-neutral origin: bytes 0-1 as a button word with no buttons and bit 7 of byte1 set, sticks and C-stick 0x80, triggers 0, analog A/B 0 (project-defined, single-source real-pad behavior).
- attached port, unknown command, `0x40` with a non-3 mode byte (modes 0,1,2,4..7 and >=8 all refused), or out_len shorter than the command's tx length: **refusal marker** distinct from NOREP. Proposal [ASSUMED, to freeze]: SISR UNRUN[ch] set (a documented "attached device answered with zero bytes" reading), COMERR=1 and TCINT=1 for the manual path, NOREP/ERRSTAT/ERRLATCH untouched, SIBUF untouched, no RDST on the poll path. NOREP then remains the disconnected-only signature.
- Success path: write `min(in_len, rx_len)` response bytes, zero-fill `[rx_len, in_len)` (security T-07, stale-byte disclosure), clear COMERR, clear ERRSTAT[ch] (project-defined), set TCINT. Out-length longer than tx is ignored.
- Response bytes land in SIBUF big-endian from byte 0 (manual path) or, for polls, the first 8 bytes fill INBUFH/INBUFL (INBUFH bits 29:0 = response bytes 0-3 with byte0 bits 7:6 dropped; INBUFL = bytes 4-7).

**Poll delivery function (needed now).** SI-03 requires the H-read lock and RDST to be observable in Phase 16, but INBUFs are filled only by polls. Implement `si_poll_port(si, ch)` in `src/si.h` (same command core, source = OUTBUF[ch] command bytes) and reach it through `gc_test_si_poll(m, ch)`; Phase 17 will call the same function from `vi_boundary` processing. Poll rules: if `lock[ch]` the poll is **skipped** (no write, no RDST) — see Open Question 2 for why "deferred" should mean "the next poll instant retries, no replay slot"; disconnected port: NOREP + ERRSTAT + ERRLATCH, no RDST; attached with a valid `0x40/3` command word: write INBUF, set RDST[ch], clear ERRSTAT, deliver motor. The result is written at the poll call, never lazily at read time (sampling rule).

**Private seams** (all `#ifdef GC_TEST_ALLOCATIONS` in `machine.c`, after the struct, as `gc_test_time_set_ticks` is [VERIFIED: machine.c:282-304]): `gc_test_si_set_pad`, `gc_test_si_poll`, `gc_test_si_state_hash` (returns 0 for machines without `input`, so a refusal test is never vacuous on a non-SI profile; FNV-1a-64 over every SI field and the host store). Extend `expected` in `validate_private_build` [VERIFIED: tools/check.py:1129-1130 `expected = {"gc_test_alloc_fail_at","gc_test_alloc_attempts","gc_test_alloc_outstanding", "gc_test_time_set_ticks","gc_test_vi_consistent"}`] with the three new names (inside the batched edit). **Wiring trap:** `src/test_alloc.h` carries `#error` without `GC_TEST_ALLOCATIONS` [VERIFIED: test_alloc.h:3-5], and `validate_private_build` marks a compile "private" only when the command matches `(?:gamecubicle_alloc_test|allocation_api)\.dir` [VERIFIED: tools/check.py:1107]. A new `si_api` target that defines the macro would fail "private allocation macro leaked or missing". Recommended: put the three prototypes in a new `src/test_si.h` without the `#error`, link `si_api` against `gamecubicle_alloc_test`, and do not define the macro on `si_api`. If the macro is wanted on `si_api`, the regex must be widened inside the batched edit.

### Pattern 4: Probe plan (SEAM-01/02)

**How v0.5 worked** [VERIFIED: 13-GATE-DECISION.md; tools/probe_vi.py:61-94, 369-420, 498-596]: (1) a tool commit freezes the counting rule (`INTERPRETER_AT_PHASE_START` table, `CUT_SEMANTIC_MAX = 10`, `CUT_TOTAL_MAX = 12`, hard zeros `('fpu_opcodes', 'undefined_symbols', 'unclassified')`, time-base and barrier classes) before any report exists (commit `bef3d39`); (2) draft source + start.s + link.ld under `fixtures/vi-probe`; (3) `--generate --archive A` compiles with the pinned producer (archive authenticated by size, SHA-256, minisign primary+global), writes `probe-report.json` and `probe.elf`; (4) `--check` recomputes offline from `probe.elf` (zero producer invocations); `--rebuild` replays byte for byte; (5) a gate-decision note records outcome, margin, deciding source digest, counting rule and consequences; (6) a throwaway Python-port-vs-engine differential (259,415 words, 0 mismatches) validated the frozen accept table against the engine.

**Counting against already-implemented forms (the v0.6 change).** `probe_vi.INTERPRETER_AT_PHASE_START` is the v0.4 interpreter (19 rows [VERIFIED: probe_vi.py:66-86]). For v0.6 "new" means refused by `step()` at the Phase 16 start revision. Read from `src/machine.c:403-601` the accepted set is: `addi`(14), `addis`(15), `ori`(24), `rlwinm` Rc=0 (21), `andi.`(28), `lwz`(32), `stw`(36), `stwu` RA!=0 (37), `stb`(38), `sth`(44), `lhz`(40), `cmpi`(11, crfD=0,L=0), `cmpli`(10), `b/bl` AA=0 (18), `bc` BO 4/12 and BO 16 (`bdnz`) AA=0 (16), `blr` exact `0x4E800020`, and under op 31: `lwzx`(23, Rc=0), `stbx`(215), `lwzux`(55), `subf`(40, OE=Rc=0), `or`(444), `cmpl`(32, crfD=0, L=0), `add`(266, OE=Rc=0), `dcbf`(86), exact `sync 0x7c0004ac` and `eieio 0x7c0006ac`, `mflr/mtlr/mtctr` exact masks, and on timed profiles `mfspr`/`mftb` of TBR 268/269. Everything else is new, including `and`, `xor`, `srw/slw`, `cmp`, `stwx`, `lbz`, `mulli`, `rlwimi`, `rlwinm.`, `andis.`, `oris`, `mfcr`/`mtcrf`/`mcrf`, conditional `bclr`. `isync` (19/150) is not implemented (the only remaining "no-op-class" slot). Time-base reads count as existing on `homebrew-si-1` (timed). Freeze this table, the cut (6 total, 5 semantic) and the iteration budget in the tool commit **before** the first pinned compile. Run the same throwaway differential (one single-instruction DOL per word; refused means `GC_UNSUPPORTED` with zero retirements, [CITED: 13-02-SUMMARY.md]) against the engine at the phase-start revision.

**What the draft must contain** (plausible final guest, ROADMAP Phase 18 SC1): original freestanding C, only `<stdint.h>`, same `start.s` shape (`lis 1,0x8001; ori 1,1,0; bl <main>; idle: b idle` [VERIFIED: fixtures/vi/start.s]); programs VI as the v0.5 guest does (DI0 frame-wrap poll, stride, base halves, DCR) and flips two XFBs; programs SIPOLL (X, Y, EN) with a 32-bit store; per frame, for each of four ports reads SISR, and when the port's RDST bit is set reads INBUFH then INBUFL; moves/recolors a block in the back buffer from sticks, triggers and buttons using a literal palette in `.input`; drives rumble by writing `0x00400300 | motor` to the port's OUTBUF and storing `0x80000000` to SISR; writes a mailbox. Its header comment must state the algorithm in words (ORACLE-02 derives the Python guest model from that comment in Phase 17/18) and the source discipline.

**Source discipline rules found necessary** [M, pinned Zig 0.17.1, unchanged argv, my own scratch drafts classified against the engine's real accept set]:

| Draft | Style | New forms (semantic) |
|-------|-------|----------------------|
| v1 | natural shifts/masks, `3*port` indexing, variable shifts, packed color word | 8 (8): mcrf, rlwimi, oris, xori, mtcrf, mfcr, srw, mulli |
| v2 | one-bit tests, `si` pointer + `status_mask` argument | 7 (7): mcrf, andis., mtcrf, stwx, mfcr, `and.`, mulli |
| v3 | per-port base pointer (`si + 3`), shift-down argument | 6 (6): mcrf, andis., mtcrf, mfcr, srw, mulli |
| v4 | status passed pre-shifted by constants, literal row-offset table in `.input`, color from `.input` palette, one comparison per helper | 5 (5): mcrf, conditional `bclr` (BO 12), oris, mtcrf, mfcr |

So the cut is reachable but only just; rules that moved the count: (a) 32-bit volatile SI access only, per-port constant base pointers (no `3u * port` — LLVM turns it and `(y<<9)+(y<<7)` and even a counting loop into `mulli`); (b) no variable shift amounts (`srw`); (c) no `x & 0x20000000`-style tests above bit 15 (use pre-shifted values and `andi.`; otherwise `andis.`/`and.`); (d) pack colors with literal palette words (`rlwimi`/`oris` come from `(a<<24)|(b<<16)` merging); (e) no comparison result kept live across a call (the compiler saves/restores CR via `mfcr`/`mtcrf`/`mcrf`); (f) unsigned types only, no `int8_t`, no `/`, no `*`; (g) one exit per helper (a second return gives a conditional `bclr`); (h) volatile indexed pointer arithmetic with a variable index can emit `stwx`. Iterate with the pinned compile; expect the first honest draft at the edge of the cut. Pre-register the iteration budget (suggest at most two constrained re-probes) before the first probe, and treat a re-probe after any later source edit as mandatory (v0.5 lesson: Phase 15's comment-only edit was re-probed and matched, but a code edit changes forms).

**XFB declaration trap** [M]: `fixtures/vi/vi_guest.c` declares `volatile uint32_t xfb_a[BUFFER_WORDS] __attribute__((section(".xfb_a"), aligned(32)));` (614,400 bytes each). In a compile-only object this yields a 1,231,272-byte file and `probe_vi.py` stops with `PROBE_FAIL: excessive file` (`ELF_LIMIT = 1024 * 1024`, `read_bounded`). The v0.5 probe draft used a 12,288-byte placeholder XFB. For SI define the XFBs as fixed-address pointers (`((volatile uint32_t *)UINT32_C(0x80100000))`, `0x81000000`) so the object stays small, there is no NOLOAD segment to assert, and the probe measures the same words the admission will. Also take `link.ld` for the probe from the admitted style (`fixtures/vi/link.ld`), minus size ASSERTs for sections that no longer exist; the existing `fixtures/vi-probe/link.ld` asserts a 12,288-byte `.xfb` and fails a link otherwise (observed as `elf_linked: false`). Do not mention library names in comments that a content guard might flag (v0.5 lesson: a guard forbidding a name also matched a sentence saying the library is unused; the stricter existing text is `build_surface.py:71` "no SDK, CRT or libogc").

"Emitted forms, helper calls and volatile-MMIO output" [interpretation, confirm]: forms = `forms` rows; helper calls = `undefined_symbols` (must be empty) plus any `bl` outside the TU (none expected); volatile-MMIO output = the report's `memory_width_forms` census (SI traffic must be 32-bit only, so 8/16-bit stores in the report must equal the VI half-word stores in the source) — an offline report field, not an address trace.

**Gate decision file** `16-GATE-DECISION.md`: copy the `13-GATE-DECISION.md` frontmatter keys (`phase`, `gate: SEAM-02`, `date`, `probe_report_sha256`, `initial_probe_report_sha256`, `probe_elf_sha256`, `deciding_source_sha256`, `producer: zig 0.17.1 aarch64-macos`), the counting rule quoted from the freezing commit, outcome (`within-cut` | `constrained-reprobed` | `moved-to-v0.7`), margin line, deciding variant digest, iterations table, implement list (empty: SI needs no new PowerPC form in Phase 16 — the hand vectors use `lwz/stw/lwzx/lwzux/addi/ori/addis/b`, all implemented), consequences. On `moved`, the same plan edits ROADMAP.md (Phase 18 shrink), REQUIREMENTS.md traceability (GUEST-01/02, PKG-01 to v0.7) and STATE.md. Phase 18 admission must assert `deciding_source_sha256` equals the admitted source digest or re-probe.

Commit sequence (v0.5 precedent): (1) `tools/probe_si.py` with frozen constants + self-test, no guest, no report; (2) `fixtures/si-probe` draft + `--generate` report/product; (3) gate decision. `generate` requires `--archive` (local cached archive, sidecar next to it) and OpenSSL 3; the scratch run in this session succeeded end to end on this host [M].

### Pattern 5: `tools/si_reference.py` design (ORACLE-01)

Follow `video_reference.py`: `Derived` accumulates `tags` and `vectors`; `all_tags()` cache; `known_answers()` list; `TAG` regex for `ref:<id>` comments [VERIFIED: tools/video_reference.py:646-662 `TAG = re.compile(r"(?P<lit>UINT(?:32|64)_C\(...|GC_[A-Z_]+)\s*/\*\s*ref:(?P<id>[A-Za-z0-9_.]+)\s*\*/")`]; `check_text` emits `SI_REF_MISSING | MISMATCH | UNKNOWN` lines and `SI_REF_PASS vectors=N tags=M`; `self_test(path)` mutates the C text (changed literal, renamed tag => MISSING and UNKNOWN, duplicate tag) and prints `SI_REF_SELFTEST_PASS cases=N known_answers=M`. The gate stage wrapper copies `video_reference_stage()` (regex validators requiring nonzero counts, exact stdout, empty stderr, controls against a changed literal, a dropped tag and a missing script, [VERIFIED: tools/check.py:376-433 pattern]).

Tables (T4 has no hardware content because modes 0-2/4 are out of scope; it becomes the **refusal table**: every mode byte except 3 is refused):

| T | Content | Sources per row |
|---|---------|-----------------|
| T1 | 16 register words + SIBUF: offsets, widths, access kind, mask, reset | A+B+D (masks/reset: project-defined) |
| T2 | SICOMCSR, SISR, SIPOLL bit fields (positions, write rules) | B+D, +A on 31:27 |
| T3 | INBUFH/INBUFL mode-3 bit layout | A+B+D |
| T4 | refused-mode table (modes != 3 and unknown commands: marker) | project-defined; B+D document modes 0-2,4 packing only |
| T5 | command/length table: 0x00(1->3), 0xFF alias, 0x40(3->8), 0x41(1->10), 0x42 refused in v0.6 | B+C+D |
| T6 | ID word and origin layout | A+B+C+D (ID third byte C only) |
| T7 | motor encodings 0/1/2 + decode rule | A+B+C+D |
| T8 | button wire-bit map (A 0x0100, B 0x0200, X 0x0400, Y 0x0800, Start 0x1000, Left 0x0001, Right 0x0002, Down 0x0004, Up 0x0008, Z 0x0010, R 0x0020, L 0x0040) | A+B+C+D |

The button map is derived from the byte layouts `byte0 = 0 0 N S Y X B A`, `byte1 = 1 L R Z U D Rt Lt` [CITED: v0.6-SI-PROTOCOL-ORACLE.md section 2]; names in the C/docs are project words.

Each row stores a source-tag list (`("A","B","D")`) and a tier (`two-source`, `single-source`, `project-defined`), as the VI table comments do. A `CONFLICTS` list holds the six named conflicts (RDST polarity, INBUF lock, SIEXILK bit, stick range, poll Y unit, SICOMCSR channel bits) plus those found here (reset values, motor masking, mode-1 C-Y anomaly in one source, ID third byte), each with `id`, positions per source, project choice and label; self-test removes one and expects failure; `--check` also requires each conflict id to appear in `docs/homebrew-si-profile.md`.

Hand-assembled vectors: the oracle owns an access list per vector (`("w", offset, value)`, `("r", offset)`, expected read values and final state) and encodes the guest words with `forms_reference.d_form` (`lis`/`ori`/`addi`/`lwz`/`stw` are D-forms, `lwzx/lwzux` are `x_form`) imported read-only; the C test carries each vector's word row and `check_text` compares row-by-row (the `c_rows`/`row_problems` pattern, [VERIFIED: tools/video_reference.py:665-686]) so the words executed by the CPU are exactly those the oracle expects. Expected values come from the oracle's register-level model of T1-T8, not from emulator output. No tiny CPU is needed: each vector is `LADDR base; (addi value; stw off)*; lwz result` straight-line code. `forms_reference.execute` only models the 12 v0.5 forms, so do not use it as the CPU.

Import gate (new): `check_imports(source_text)` using `ast` over the script itself, allow-list = {argparse, ast, json, re, sys, tempfile, pathlib, fractions, hashlib, forms_reference, time_reference}; planted-import control feeds a synthetic source importing `subprocess`/`ctypes`/`os` and requires rejection. Run under `python3 -I` with `sys.dont_write_bytecode = True` (copy the header lines of `time_reference.py`). Doc statement required by CONTEXT: independence is process-level (separate stdlib script, no emulator bytes, no `src/` code, never run on emulator output), not source-level.

### Pattern 6: Single batched `check.py` enrollment and "one reviewed admission" (SEAM-04)

**What the admission is.** `admission()` records `"source_sha256": digest(Path(__file__).read_bytes())` of `tools/check.py` itself [VERIFIED: tools/check.py:139-141]; `validate_provenance` recomputes it [VERIFIED: tools/check.py:160-161] and the producer-evidence list binds `tools/check.py` and `fixtures/original-sum.json`. Any byte change to `check.py` (even whitespace, even in Phase 17/18) turns the gate red until `python3 tools/check.py --build-dir build --admit` rewrites `fixtures/original-sum.json` (`main()` branch at lines 1336-1339 "Recorded original fixture admission; review the diff before committing"). "One reviewed admission" = one such run after the last edit; the reviewed diff must change `source_sha256` only (15-05 Decision; any other changed key stops the work). Precedent: `ede3600` "test(15-05): enroll ..." (4 files, 300 insertions: CMake, `check.py`, `package_check.py`, `surface_controls.py`) with message "The gate is red by construction until the single reviewed admission refresh that follows", then `b1e840a` "re-admit the enrolled gate source" (1 line). No canonical run happens in the red window; edited functions are called directly. The "frozen-file gate" is a plan-level close check, not code: working tree and committed diff of the frozen list equals `BASE_REV` (`git diff --quiet "$B" --` plus an untracked-file porcelain check, run in bash not zsh, LESSONS Phase 15; 15-06 Task 2).

**Surfaces in `check.py` that enrollment touches** (each opened this session):
1. `CTEST_REQUIRED` (line 30) — compared by **set equality** twice: the `ctest --show-only=json-v1` inventory `sorted(...) != sorted(CTEST_REQUIRED)` (line 1195) and the JUnit cases `len(cases) != len(CTEST_REQUIRED)` (line 1204); `tools/package_check.py:90` re-asserts it.
2. `PACKAGE_REQUIRED` (line 32) — `validate_package_receipt` demands `len(package["evidence"])!=len(PACKAGE_REQUIRED)` and `set(...)!=PACKAGE_REQUIRED` and an exact receipt key set `{"status","evidence","archive_sha256","header_sha256","fixture_sha256","producer_builds","consumer_builds","surface_output","vi_output"}` (line 846); `package_check.py:34` `REQUIRED = check.PACKAGE_REQUIRED` and `:477 require(evidence == REQUIRED, ...)`.
3. Per-test case-name sets (`TIME_MMIO_REQUIRED` etc., lines 56-92), wrong-result markers, reference regexes — add `SI_REQUIRED`, `SI_WRONG_RESULT`, `SI_REFERENCE*`, wrapper stage, `canonical()` calls and receipt keys.
4. `docs()` required headings and phrases (lines 201-234), `docs_controls()` file set and removal controls (lines 238-300).
5. `producer_evidence()` `sources` and `artifacts` tuples (lines 904-936), the duplicated lists in `producer_evidence_controls` (950-979) and `package_stale_control` probes and `mutate_stale` file-kind rules (1016-1085; an unknown `.json` name raises `unclassified JSON package-stale probe`), including the isolated copies needing the new import chain.
6. `validate_private_build` expected symbols and private-compile regex (1102-1134).
7. `canonical()`: sanitizer `link_files` tuple (1187-1189, names `native_api ... video_api`; `si_api` must be added or the sanitizer lane cannot prove instrumented linking), the `ctest` invocation (1199-1201), reference stages (1152-1162), exit-42 controls (1243-1256), receipt (1288-1306), PASS prints.

**Structural problem: set equality vs pre-enrollment.** Items 1-2 (and `docs()` heading sets) are exact. A literal pre-enrollment of Phase 17/18 names makes both canonical lanes red from the Phase 16 edit until Phase 18 completes, so SEAM-04's own "three consecutive green runs per lane" would fail. Options:
- **A (recommended):** stage-gated enrollment, computed at import. A literal table `SI_STAGES = ((16, marker, names...), (17, marker, ...), (18, marker, ...))` where a stage is *landed* iff its marker path exists in the tree (markers the stage itself must create: `tests/si_api.c`, `tests/si_poll_api.c`, `fixtures/si/admission.json` [ASSUMED names]); `CTEST_REQUIRED = BASE | landed names`, same for `PACKAGE_REQUIRED`, docs headings/phrases, sources/artifacts lists, link_files; rules: a landed stage requires all its names (partial = red), stage k landed requires stage k-1 landed, and the receipt records `si_stages_landed`. Controls: a temp tree with a marker present and one name missing fails; a marker absent drops only that stage. Weakness to state in the plan: deleting a marker silently drops a requirement. Mitigation: Phase 18 close asserts `si_stages_landed == [16,17,18]` in the receipt (an assertion in the plan, not in `check.py`), and stage 17/18 *code paths* reuse generic helpers already exercised by stage 16 so later phases only add data.
- B: enroll only what exists at Phase 16 close and accept new reviewed admissions in Phase 17/18 (CONTEXT: "any later edit is a new reviewed admission"). Zero gate cleverness, but violates the "one admission" goal.
- C: enroll stage 16 now and reserve names for 17/18 in comments only. Same as B.
Plan 3 must record the choice. The pre-enrollment content that is *data only* is safe to write now; logic that cannot be exercised until Phase 18 (package route evidence) is the risk of a later re-admission. Rehearse the edit in a scratch copy of the whole tree (v0.5 lesson), where stub marker files for stages 17/18 can be created to exercise the gating code, then apply the identical bytes to the real tree and admit once.

**Items that must be written once, in the edit:** reworded phrase constant (item "Corrections" 4) with a removal control; `LIBFUTURO_PHRASES` tuple + control (DEBT-01) with the matching `docs/libfuturo-fit.md` lines in the same commit pair if enrolled at stage 16, or stage-18-gated; docs headings for `docs/homebrew-si-profile.md` (skeleton lands in plan 2 with the final heading names); `ctest -j`; the three `gc_test_si_*` symbols; `si_api` in the sanitizer link tuple; stale-evidence entries for `src/si.h`, `src/test_si.h`, `tests/si_api.c`, `tools/si_reference.py`, `tools/probe_si.py`, `docs/homebrew-si-profile.md`, `fixtures/si-probe/*` (enroll only load-bearing sources: build lens counts 67 existing entries, each costing a stale probe of about 0.15 s) and artifacts `si_api`; the probe stage (`probe_si --check`, 0.07 s, and `--self-test`, 0.31 s [CITED: BUILD-PERF section 7]); the receipt additions (`si_cases`, `si_reference`, `ctest_jobs`, `si_stages_landed`).

**Not admission-bound (free to edit later without a new admission):** `CMakeLists.txt`, tests, `tools/package_check.py`, `consumer/main.c`, fixtures, `src/`, docs prose outside the registered headings/phrases. They are digest-bound in producer evidence, so edits just change evidence digests.

### Pattern 7: `ctest -j` (SEAM-04)

Current: `result = run(["ctest", "--test-dir", build, "--output-on-failure", "--no-tests=error", "--test-output-size-passed", "1048576", "--output-junit", report_path])` with `run()` default `timeout=60` [VERIFIED: tools/check.py:1199-1201, 712-716]. Proposed pure helper and call (inside the batched edit):

```python
def ctest_jobs(environ=None, cpus=None):
    environ = os.environ if environ is None else environ
    flag = environ.get("GC_CTEST_SERIAL")
    if flag not in (None, "", "1", "0"): raise ValueError("GC_CTEST_SERIAL must be 1 or unset")
    if flag == "1": return 1
    return max(1, min(4, os.cpu_count() or 1 if cpus is None else cpus))
# ... run(["ctest", "--test-dir", build, "-j", str(jobs), ...], timeout=180)
```
[ASSUMED sketch; unit controls for None/0/1/2/64 cpus, `GC_CTEST_SERIAL` values, and that `-j1` still produces the exact JUnit inventory]. Notes: ctest with `-j` still writes JUnit (order irrelevant, comparison is set-based); fail closed on any other `GC_CTEST_SERIAL` value; give the run an explicit timeout above the serial worst case (serial sanitizer ctest was about 12-13 s of the 17.5 s `native_controls_seconds` before SI tests, so a 180 s ceiling only guards hangs); do not touch `REGRESSION_COMMAND`.

Interactions: per-test `TIMEOUT` properties are wall-clock (10 s forms/native/compiled, 20 harness/compiled_controls, 24 time_mmio, 26 video, 45 surface/homebrew/allocation [VERIFIED: CMakeLists.txt:79,102,110,126,132,149-154]) and were calibrated serially at "four times the largest sanitizer runtime observed"; under `-j4` on a loaded host a 10 s test can stretch, so measure the parallel sanitizer lane under load before the edit and widen only with a recorded reason. Control scripts copy trees into private temp dirs [VERIFIED: tests/surface_controls.py:42,94; tests/compiled_controls.py:41], so parallel runs share no files (the only shared build-dir writes in `surface_controls.refusal` target a path inside its own temp `build`). Mutant campaigns stay out of ctest (or serial `RESOURCE_LOCK`) with an unmutated control, and a harness wall-clock timeout is never a detection.

Measurement without a second `check.py` edit (the edit must be the single one): (1) flake probe — on the existing `build` and `build-sanitizers` trees run `ctest --test-dir <tree> -j4 --output-on-failure` three consecutive times per lane and once `-j1`, recording load; (2) baseline — `git archive <base> | tar -x -C <scratch>/base`, run `python3 <scratch>/base/tools/check.py --build-dir <scratch>/base/build [--sanitizers]` interleaved with the working tree, >= 5 runs per lane, `uptime` before/after, report `total_seconds` and `native_controls_seconds` minima (`check.py` has no git dependency [M: grep], uses script-relative `ROOT`, and the export carries `.planning/config.json`, so it is self-contained); (3) after the edit, three consecutive canonical runs per lane plus one `GC_CTEST_SERIAL=1` run. Latest local receipts on this host: normal `total_seconds` 19.65 (`native_controls_seconds` 8.07, `package_seconds` 6.02), sanitizer 23.47 (17.48) [M: build/check-report.json, load average 10.5 at read time]; ctest is the only part `-j` compresses, so expect about -5 s normal and about -11 s sanitizer [INF from the lens measurement 18.15 s -> 5.83 s]. The milestone bound (baseline + 8 s per lane) is checked in Phase 18; Phase 16 records its own consumption.

### Anti-Patterns to Avoid
- **Editing `probe_vi.py` or `build_vi.py`:** frozen v0.5 tools with evidence bound to them; thin `probe_si.py` instead.
- **Mixing manual-transfer and poll buffers:** TSTART reads/writes SIBUF only; INBUF is poll-only. Writing the response to INBUF on a manual transfer would invent RDST traffic the sources do not describe.
- **Side-effecting read before validation:** the lock/RDST clear must run only after the offset and width validated (T-09).
- **A second deadline or any edit to `gc_advance`:** Phase 16 does not schedule anything; `vi.h:41` assertion stays.
- **Heap SI state or stack-padded hashes:** embed; hash fields explicitly.
- **Per-profile `if (profile == ...)` in new code:** copy `input` into the machine and read the flag.
- **Pre-enrolling by literal set union:** red gate for two phases (see Pattern 6).
- **Reading expected values from emulator output or Dolphin runs** (ancestry rule).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| ELF parse / form decode / loader check | new parser | `probe_vi.parse_elf`, `decode`, `loader_compatible` (read-only import) | already differentially validated (259,415 words) |
| Producer authentication and extraction | custom fetch/verify | `tools/producer.py` (`load_verified`, `extract_toolchain`) | hash, size, minisign primary+global, key id pinned |
| PowerPC word encoding in the oracle | new encoder macros | `forms_reference.d_form/x_form` | independent ISA field layout code already trusted |
| Tag/literal comparison | new comparer | `video_reference` `TAG`, `c_tags`, `c_rows`, `check_text`, `self_test` shape | same negative-control set the gate expects |
| Failure injection | new allocator hooks | `gc_test_alloc_*` in `machine.c` | cap index 16, already wired to the alloc-test variant |
| Sanitizer wiring | new flags | the `foreach(target ...)` lists in `CMakeLists.txt:159-169` + `link_files` tuple | gate proves instrumentation from compile_commands/link.txt |
| Hosted timing/benchmark | new bench | none; bench workload is deferred | cut by the adversarial review |

**Key insight:** every novelty in this phase has a v0.5 twin; the risk is in the places where a copied rule is silently wrong for SI (accept table, equality inventories, private-build regex, profile-id literal).

## Common Pitfalls

### Pitfall 1: Probe counts against the wrong interpreter
**What goes wrong:** reusing `INTERPRETER_AT_PHASE_START` counts the 12 v0.5 forms as new; my drafts show 13/10 under the old table versus 5/5 under the real one [M].
**Why:** the table is frozen at v0.4.
**Avoid:** freeze a v0.6 table derived from `step()`; differential against the engine.
**Warning signs:** `andi.`, `or`, `sth`, `stb`, `lhz`, `cmpl`, `subf` listed as `new`.

### Pitfall 2: Object over 1 MiB / link asserts
Declared XFB arrays => `PROBE_FAIL: excessive file`; copying `fixtures/vi-probe/link.ld` => failed link (`elf_linked: false`, which also trips `cut_failed_bounds`). Use fixed-address pointers and a probe link script without size asserts for absent sections.

### Pitfall 3: Red canonical gate from pre-enrollment
See Pattern 6. Detect early: after the edit but before any SI test exists run `python3 tools/check.py --build-dir build` in the scratch rehearsal.

### Pitfall 4: Private-seam wiring fails the private-build rule
`si_api` compile defining `GC_TEST_ALLOCATIONS` => "private allocation macro leaked or missing"; seams missing from the alloc-test library => `expected<=private` false. Use `src/test_si.h` + link `gamecubicle_alloc_test`, extend `expected`, add `si_api` to sanitizer compile/link lists in CMake **and** `link_files` in the same commit that adds the target (Phase 14 lesson).

### Pitfall 5: Hidden profile-count literals
`time_mmio_api.c:223` (`3`), `allocation_api.c:168-170` and `:160`; any README/doc counting profiles. Grep `GC_PROFILE_HOMEBREW_VI` and numeric profile ids before the row lands.

### Pitfall 6: Phrase drift
Reword `no interrupts, SI, audio or PAL` in the constant, its control, header, profile doc, qualification, `libfuturo-fit.md` and README together; comment-only edits of digest-bound files change producer-evidence digests, so land prose edits before the closing canonical runs (LESSONS Phase 14/15).

### Pitfall 7: Under `-j`, load turns into false failure
CTest `TIMEOUT` and the control scripts' internal subprocess timeouts (e.g. `timeout=15` in `surface_controls.invoke`) are wall-clock; planted-mutant "timeout counts as detection" would convert load into a false detection. Keep mutants out of ctest; record load in every measurement; hosted runners have fewer cores and have never run (hosted CI unavailable).

### Pitfall 8: Same-second rebuild staleness
Phase 15 saw an incremental build skip an edit made within one second; delete objects and test executables after any mutation or restore in scratch campaigns. Do not trust a build that errored as a detection.

### Pitfall 9: zsh vs bash in verification commands
A negated/quiet check that cannot see its input reports success (LESSONS Phase 15). Run frozen-file pathspec checks in bash and confirm a known difference makes them fail.

### Pitfall 10: Local `time` shadowing in `canonical()`
Name new enrollment locals `si_report`/`si_case`, not `time` (LESSONS Phase 14).

## Code Examples

Existing-value anchors (verbatim, read this session):
```c
/* src/machine.c:107-111 */
static const gc_profile_desc profile_desc[] = {
    {GC_PROFILE, GC_BASE_CAPS, 0, 0, 0},
    {GC_HOMEBREW_PROFILE, GC_HOMEBREW_CAPS, 1, 0, 0},
    {GC_HOMEBREW_VI_PROFILE, GC_HOMEBREW_CAPS | GC_CAP_GUEST_TIME | GC_CAP_MMIO | GC_CAP_VIDEO, 1, 1, 1},
};
/* src/vi.h:25-26 */ #define GC_VI_BASE UINT32_C(0xCC002000)   #define GC_VI_SPAN 0x80u
/* src/vi.h:41   */ _Static_assert((uint64_t)GC_TICKS_PER_RETIRED * GC_MAX_BUDGET < (uint64_t)GC_VI_SAMPLE_TICKS * GC_VI_HLW_MIN, "at most one VI half-line boundary can fall inside one advance call");
```

Design sketches (new values come from the lens tables; project-defined items are [ASSUMED] and must be re-derived by `si_reference.py` before any C literal is trusted):
```c
/* src/machine.c, replaces hw_read32/hw_write32 dispatch (sketch) */
#define GC_SI_BASE UINT32_C(0xCC006400)
#define GC_SI_SPAN 0x100u
typedef struct gc_region {
    uint32_t base, span; uint8_t needs_input;
    int (*read32)(gc_machine *, uint32_t off, uint32_t *out);
    int (*write32)(gc_machine *, uint32_t off, uint32_t value);
    int (*read16)(gc_machine *, uint32_t off, uint32_t *out);   /* NULL: faults */
    int (*write16)(gc_machine *, uint32_t off, uint32_t value); /* NULL: faults */
} gc_region;
static const gc_region regions[] = {
    {GC_VI_BASE, GC_VI_SPAN, 0, vi_region_r32, vi_region_w32, vi_region_r16, vi_region_w16},
    {GC_SI_BASE, GC_SI_SPAN, 1, si_region_r32, si_region_w32, NULL, NULL},
};
static const gc_region *region_find(const gc_machine *m, uint32_t ea) {
    for (size_t i = 0; i < sizeof(regions) / sizeof(regions[0]); ++i)
        if (ea - regions[i].base < regions[i].span && (!regions[i].needs_input || m->input)) return &regions[i];
    return NULL; /* a hole inside 0xCC000000..0xCC00FFFF or a disabled device: fault, no state change */
}
```
```c
/* SICOMCSR store, order matters (sketch) */
static int si_write_comcsr(gc_si *s, uint32_t v) {
    if (v & SI_TCINT) s->comcsr &= ~SI_TCINT;                       /* 1: write-1-clear on the old value   */
    s->comcsr = (s->comcsr & ~SI_COMCSR_WRITABLE) | (v & SI_COMCSR_WRITABLE); /* 2: mask, OUTLNGTH, INLNGTH, CHANNEL */
    if (v & SI_TSTART) si_transfer(s);                              /* 3: runs now, sets TCINT, never stores TSTART */
    return 0;
}
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| VI-hardwired `hw_read32/hw_write32` | region table | this phase | every later device registers a row |
| Probe against v0.4 interpreter table | probe against `step()` at phase start | this phase | counts the real incremental forms |
| Serial `ctest` | `ctest -j min(4,cpu)` + serial fallback | this phase | recovers the sanitizer-lane margin |

**Deprecated/outdated:** the roadmap sentence "AST import gate like time_reference.py" (no such gate exists); the v0.5 note that SI timing "needs a VI line clock the core lacks" (the half-line beam exists, [CITED: SI lens section 3]).

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Manual TSTART transfers read tx bytes from and write the response to SIBUF (not INBUF), per the register roles in libogc/YAGCD/Dolphin; INBUF is poll-only | Pattern 3 | Wrong buffer would make every command vector wrong; the oracle tables and two-source tagging must confirm before freezing |
| A2 | Refusal marker for an attached device = SISR UNRUN[ch] + COMERR + TCINT (manual) | Pattern 3 | Owner/planner may prefer another bit; only distinctness from NOREP is locked |
| A3 | Poll during INBUF lock is skipped, no replay slot | Pattern 3, Open Q2 | "Deferred" could be read as apply-at-unlock, which breaks the sampling rule or needs a snapshot slot |
| A4 | RDST cleared by a read of either INBUF word (D rule); A is silent on the word | Pattern 3 | Guests that read only INBUFL/H see different RDST timing in Phase 17 |
| A5 | SISR WR write is a no-op reading 0; OUTBUF is the command source for all polls/transfers (no hidden latch, VBCPY storage-only) | Pattern 3 | Real WR copies OUTBUF to a hidden output buffer; Phase 17 poll commands may need it |
| A6 | COMERR read-only, cleared at TSTART start; ERRSTAT cleared by any success; clear of NOREP clears ERRLATCH | Pattern 3 | Single-source/guess; labeled project-defined |
| A7 | ID third byte 0x00; origin = neutral by project rule; N bit 0; motor decode: 1 run, 2 stop-hard, else stop | Pattern 3 | All single-source or guesses; must be labeled hardware-unverified |
| A8 | Length rule: out_len < tx => refusal marker; in_len < rx truncates; remaining in-length bytes zero-filled | Pattern 3 | Not in any source; affects boundary vectors |
| A9 | Reset values: all zero (SIPOLL, SISR, SICOMCSR, SIEXILK, INBUF, OUTBUF, SIBUF) | Pattern 3 | D resets SIPOLL X=492, libogc writes X=246,Y=2; Phase 17 poll tests inherit this |
| A10 | Embedding SI state in `gc_machine` is acceptable under "allocated at create" wording | Standard Stack | Owner could insist on heap; allocation counts would change |
| A11 | Thin `probe_si.py` instead of a copy is acceptable under "copy into probe_si.py" | Standard Stack | CONTEXT wording says copy |
| A12 | Stage-gated enrollment (marker files) is acceptable to satisfy "one batched edit, one admission" | Pattern 6 | If rejected, Phase 17/18 each need an admission |
| A13 | Probe drafts v1-v4 are research evidence only; counts will differ for the real source | Pattern 4 | Real source may land at the cut edge; budget iterations |
| A14 | Recalled facts: libogc `PAD_ControlMotor` writes OUTBUF then SISR bit 31 (lens-cited); `ctest -j` JUnit ordering irrelevance (CMake behavior, not re-fetched) | Pattern 3, 7 | Low; verify on first parallel run |

## Open Questions (RESOLVED)

Q1-Q6 are resolved in 16-CONTEXT.md "Planning-time resolutions" and its Amendments; Q7 (hosted CI) is resolved there as "unavailable here, bound measured locally, limitation recorded at phase close". Correction 4 note: README.md:157 is profile-scoped and does not contain the gate phrase.

1. **How to satisfy "one batched edit" under exact-set inventories?**
   - Known: `CTEST_REQUIRED`/`PACKAGE_REQUIRED`/docs headings are exact sets; Phase 17/18 artifacts do not exist at Phase 16.
   - Unclear: owner tolerance for marker-file gating.
   - Recommendation: Option A in Pattern 6, recorded in the plan; fallback is a second admission, which CONTEXT already permits.
2. **What does "deferred, never torn" mean for a poll during the H-read lock?**
   - Known: lock single-source (A); sampling rule says results are written at the poll tick.
   - Recommendation: skip that poll (retry at the next poll instant), do not queue; document the alternative (apply at unlock) as rejected because it needs a snapshot slot.
3. **Which word's read clears RDST?** (A silent, D either word, libogc reads H then L inside a disabled-interrupt region.) Recommendation: either word clears; log.
4. **Reset values and the length rule** (A8, A9): freeze in plan 2's oracle with the conflict log, before C.
5. **"Volatile-MMIO output" of the probe:** confirm the interpretation (width census + empty helper list) is what SC1 intends.
6. **Reword timing:** confirm the false-phrase reword lands in plan 3 (Phase 16) although DEBT-01 is a Phase 18 requirement.
7. **Hosted CI:** never run; the `-j` bound `min(4, cpu_count)` is untested there.

## Runtime State Inventory

Not a rename/refactor/migration phase in the data sense (no stored data, services, OS registrations or secrets are renamed). One category check: **build artifacts** — `build/` and `build-sanitizers/` hold CMake caches and `ctest-results.xml`; adding a test target requires reconfigure, which `canonical()` performs; stale `generated/*` headers are regenerated by `--generate`. Nothing else found (stored data none, live service config none, OS-registered state none, secrets none — verified by repo structure: pure library plus offline tools).

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Pinned Zig archive + minisig (local cache) | SEAM-01 probe generate/rebuild | yes | zig-aarch64-macos-0.17.1.tar.xz present [M] | none; CI never needs it (offline `--check`) |
| OpenSSL 3 | `producer.py` verification | yes | 3.6.3 (`/opt/homebrew/bin/openssl`, first on PATH) [M] | other `--openssl PATH`; macOS LibreSSL fails |
| CMake/CTest | build, `-j` | yes | 4.4.3 [M] | — |
| Python 3 | all tools | yes | 3.15.2 [M] | — |
| clang | core build, `--admit` (`clang --version`) | yes | Apple clang 21.0.0 [M] | — |
| git | `git archive` baseline export | yes | 2.41.0 [M] | `cp -R` excluding build dirs |
| CPU count | `-j` bound | 18 logical [M], load average about 10 | — | `GC_CTEST_SERIAL=1` |

**Missing dependencies with no fallback:** none. **Note:** the host is shared and loaded (one-minute load about 10), so every cost number needs the load line recorded.

## Validation Architecture

> `workflow.nyquist_validation` is true in `.planning/config.json` [VERIFIED: .planning/config.json `"nyquist_validation": true`].

### Test Framework
| Property | Value |
|----------|-------|
| Framework | CTest-registered C executables printing a JSON case inventory (`{"ndebug":..., "cases":[{"name","checks","status"}]}`), Python reference scripts with marker lines, `tools/check.py` canonical gate |
| Config file | `CMakeLists.txt` (tests), `tools/check.py` (inventories), `.planning/config.json` (`test_command`) |
| Quick run command | `cmake --build build && ctest --test-dir build -R 'si_api\|time_mmio_api\|allocation_api' -j4 --output-on-failure` and `python3 -I tools/si_reference.py --check tests/si_api.c` |
| Full suite command | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |

### Phase Requirements to Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| SEAM-01 | probe report recomputes offline from committed ELF; counts equal report; sources hashed | offline recompute | `python3 -I tools/probe_si.py --check` (`PROBE_CHECK_PASS`, `guest_producer_invocations: 0`) | no, Wave 0 |
| SEAM-01 | frozen rule matches the engine | throwaway differential | single-instruction DOL per word vs table (record count, 0 mismatches in the gate note) | no, Wave 0 |
| SEAM-01 | tool refuses drifts | self-test | `python3 -I tools/probe_si.py --self-test` (planted over-cut, source/report/product drift, hard zeros) | no, Wave 0 |
| SEAM-02 | decision recorded, digests agree | file + hash check | gate note frontmatter `probe_report_sha256`/`deciding_source_sha256` equal the files; on `moved` grep ROADMAP/REQUIREMENTS/STATE edits | no, Wave 0 |
| SEAM-03 | existing behavior byte-identical | regression | full canonical both lanes; `time_mmio_api`, `video_api`, `allocation_api`, `homebrew_api` unmodified except the one id literal | yes |
| SEAM-03 | `0xCC006400` faults on `homebrew-vi-1`, SI enabled only on `homebrew-si-1` | unit + differential | `si_api` cases `si_region_seam`; `time_mmio_api` `window_fault_postconditions` | partial |
| SEAM-03 | no new exported symbol; `gc_test_*` absent from normal archive | symbol diff | `nm -g` baseline diff + `validate_private_build` | yes (check.py) |
| SEAM-04 | `-j` bounded, serial fallback, inventory intact | unit controls + real runs | `ctest_jobs` controls in `check.py`; 3 consecutive green canonical runs per lane; one `GC_CTEST_SERIAL=1` run | no, Wave 0 |
| SI-01 | caps 7735, name, options, flat/vi/synthetic unchanged | unit | `si_api` `si_profile_caps`, `time_mmio_api` `time_options_contract` (id 4 refused) | partial |
| SI-01 | register table (mask/reset/kind per row), width/alignment/hole matrix, no state change | unit + hash | `si_api` `si_register_table`, `si_width_matrix`, `si_fault_postconditions` with `gc_test_si_state_hash` before/after | no, Wave 0 |
| SI-01 | allocation failure at every attempt incl. fourth profile | alloc | `allocation_api` `alloc_ex_constructor` over three homebrew rows | partial |
| SI-02 | command vectors for four ports, ID/0xFF alias, mode 3, origin, refusal marker vs NOREP, disconnected | unit | `si_api` `si_command_vectors`, `si_refusals`, `si_disconnected` | no, Wave 0 |
| SI-03 | lock, RDST, TCINT, write-1-clear, stored-only masks, synchronous TSTART | unit | `si_api` `si_lock_rdst`, `si_status_w1c`, `si_tstart_sync` | no, Wave 0 |
| SI-03 | seeded access stream equals oracle model | fuzz-against-model | `si_api` `si_stream_fuzz` (one seed, non-vacuity counters: faults, no-response, locks, rdst) | no, Wave 0 |
| ORACLE-01 | every tagged C literal re-derived; row/word tables equal | cross-check | `python3 -I tools/si_reference.py --check tests/si_api.c` (`SI_REF_PASS vectors=N tags=M`) | no, Wave 0 |
| ORACLE-01 | oracle independence and conflict log | self-test | `python3 -I tools/si_reference.py --self-test` (changed literal, dropped tag, unknown tag, removed conflict, planted import) | no, Wave 0 |

### Success-criterion coverage and negative controls
- **SC1:** `probe_si --check`/`--self-test` (planted over-cut report, tampered source byte, tampered product, undefined symbol, link failure), gate note digests, pinned `--rebuild` replay recorded (manual, not CI).
- **SC2:** differential run of the admitted VI guest and VI-profile hand vectors on both `homebrew-vi-1` and `homebrew-si-1` (all VI observables equal); planted mutants in a scratch copy: SI region enabled without `input` (the `win_fault_si_block` case must fail), VI span off by one, region fall-through hitting VI (control for every mutant: unmutated run green first; build error is never a detection).
- **SC3:** `si_api` register/width/hole matrix over offsets `0x00..0x100` x {8,16,32-bit} x aligned/misaligned on `homebrew-si-1`, SI hash unchanged on every refused access; `--wrong-result` exit-42 marker (wired like `time_mmio_api`'s `EXPECTED_TIME_WRONG_RESULT`).
- **SC4:** per-command vectors for four ports with *different* host stores (no cross-port leak), disconnected vs attached-refusal distinct markers, lock/RDST/TCINT/W1C sequences, TSTART/TCINT synchronous control, all expected values oracle-tagged; mutants worth running in scratch: lock off, RDST not cleared, TCINT write-through, NOREP vs UNRUN swapped, port stride off by one, trigger/click swapped.
- **SC5:** `ctest_jobs` pure controls, serial-fallback run, three consecutive green runs per lane recorded with load, one admission diff = `source_sha256` only.

### Sampling Rate
- **Per task commit:** `python3 -I tools/si_reference.py --self-test` (when touched), targeted `ctest -R`, and the probe self-test when `tools/probe_si.py` changes.
- **Per wave merge:** one normal canonical lane (after plan 3 the gate is stage-gated and must stay green at every wave).
- **Phase gate:** both canonical lanes green three times each, frozen-file diff equals the base revision plus the declared list, exported-symbol diff empty, cost record (baseline minima vs phase-close minima, load recorded).

### Wave 0 Gaps
- [ ] `tools/probe_si.py`, `fixtures/si-probe/*`, `16-GATE-DECISION.md` — SEAM-01/02
- [ ] `tools/si_reference.py` (+ conflict log, import gate) — ORACLE-01
- [ ] `tests/si_api.c`, `src/si.h`, `src/test_si.h`, CMake registration with sanitizer compile/link — SI-01..03
- [ ] `docs/homebrew-si-profile.md` skeleton with the final required heading names
- [ ] stage-gated enrollment + `ctest_jobs` in `tools/check.py`, admission refresh — SEAM-04
- [ ] baseline/flake measurement record (a benchmark note like `15-BENCHMARK.md`)

## Plan and Wave Ordering (recommended; file splitting is Claude's discretion)

| Plan | Wave | Content | Depends | Key constraint |
|------|------|---------|---------|----------------|
| 16-01 | 1 | `tools/probe_si.py` + frozen rule commit; draft guest; differential; pinned `--generate`; gate decision (+ roadmap/requirements/state edits on a move) | none | rule frozen before any report; iteration budget pre-registered |
| 16-02 | 1 | `tools/si_reference.py` tables T1-T8, conflict log, import gate, self-test; `docs/homebrew-si-profile.md` skeleton (final headings) | none (file-disjoint from 16-01) | oracle before C; freeze the open source questions here |
| 16-03 | 2 | flake probe and interleaved baseline vs exported tree; the one stage-gated `check.py` edit (ctest -j, stage 16-18 data, phrase reword with the four texts, probe/oracle stages, private-symbol names, sanitizer link tuple, docs headings), scratch-tree rehearsal, one `--admit` | 16-01, 16-02 | single edit; red window with no canonical run inside; baseline measured before any enrolled test |
| 16-04 | 3 | region table, `input` flag, fourth profile row, header enum/macro/comments, forced test edits (`time_mmio_api.c:223`, `allocation_api.c` loop), no SI logic | 16-03 | all v0.1-v0.5 evidence byte-identical in both lanes |
| 16-05 | 4 | `src/si.h`, `si_reset`, command core, poll delivery, three private seams, `tests/si_api.c` + CMake + `package_check.py` report validation, docs body | 16-04, 16-02 | oracle tags first; `si_api` stage marker created here turns stage 16 on |
| 16-06 | 5 | phase close: 3 canonical runs per lane + serial run, frozen-file and exported-symbol diffs, cost note, LESSONS, validation sign-off | all | prose edits before closing runs |

Estimated plan count about 6, matching the ROADMAP note.

## Security Domain

`security_enforcement` is enabled (absent = enabled, ASVS level 1 in config) [VERIFIED: .planning/config.json `"security_enforcement": true, "security_asvs_level": 1`].

### Applicable ASVS Categories
| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication / V3 Session / V4 Access Control | no | local library, no principals |
| V5 Input Validation | yes | guest-controlled addresses/widths/lengths: table-driven offset validation, aligned 32-bit only, lengths masked `((n-1)&0x7F)+1`, SIBUF index from validated offset, commands decoded by total mapping, private-seam arguments range-checked (`port < 4`) |
| V6 Cryptography | no | none (FNV-1a hash is a test fingerprint, not a security control) |
| V8/V12 resource and integrity | yes | no allocation after create, no hidden shared state, probe/producer artifacts verified by size/SHA-256/minisign |

### Known Threat Patterns for this stack
| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Guest index/length overruns SIBUF (T-SI-06) | Tampering/DoS | offsets validated against rows, 7-bit lengths with 0 = 128, `_Static_assert(128 == 0x7F+1)` |
| Stale-byte disclosure when in_len > response (T-SI-07) | Info disclosure | write response bytes, zero-fill the rest, `si_reset` zeroes SIBUF, poisoned-seed test |
| Partial effect on faulting store (T-SI-08) | Tampering | validate whole access first; hash seam unchanged on every refusal |
| Side effect before fault / via inspectors (T-SI-09) | Tampering | effect only after validation; `gc_read_memory` const |
| Width/alignment bypass (T-SI-10) | Tampering | NULL 16-bit handlers; offsets matrix |
| Reset misses a field (T-SI-15) | Integrity | one `si_reset()` assigning the whole guest struct; mutant omits it |
| Superset silently changes VI behavior (T-SI-22) | Integrity | two-profile differential; `gc_advance` untouched |
| Hash seam or `gc_test_*` leaks to normal archive/header | Info disclosure | existing `any(name.startswith("gc_test_"))` and header-regex checks |
| Padding in hashed struct | Info disclosure/nondeterminism | explicit-width fields, hash field by field |
| Probe tool path leakage in diagnostics | Info disclosure | reuse `reduce_paths` fail-closed path scrubbing; public reports contain no local paths |

## Sources

### Primary (HIGH confidence, read this session)
- `<repo>/src/machine.c`, `src/vi.h`, `src/test_alloc.h`, `include/gamecubicle/gamecubicle.h`, `CMakeLists.txt`
- `tools/check.py` (lines 1-1356 relevant ranges), `tools/probe_vi.py`, `tools/producer.py` (header), `tools/video_reference.py`, `tools/time_reference.py` (header), `tools/forms_reference.py` (encoders), `tools/package_check.py` (grep), `tests/time_mmio_api.c`, `tests/allocation_api.c`, `tests/surface_controls.py`, `docs/libfuturo-fit.md`, `docs/homebrew-vi-profile.md`, `fixtures/vi/{vi_guest.c,start.s,link.ld,recipe.json}`, `fixtures/vi-probe/*`
- `.planning/milestones/v0.5-phases/13-seams-benchmark-and-measured-forms/13-GATE-DECISION.md`, `15-xfb-.../15-05-PLAN.md`, `15-BENCHMARK.md`, `.planning/LESSONS.md` (Phase 13-15 sections), git log (`ede3600`, `b1e840a`)
- Phase 16 CONTEXT, REQUIREMENTS, ROADMAP, STATE, AUTONOMY, AGENTS

### Secondary (MEDIUM confidence, lens reports, not re-fetched)
- `.planning/research/v0.6-SI-PROTOCOL-ORACLE.md` (register/protocol facts from YAGCD chapter 5.8, libogc `si.c/pad.c`, libjoybus headers, Dolphin SI sources; all cross-reference one lineage)
- `.planning/research/v0.6-SYNTHESIS.md`, `v0.6-ADVERSARIAL.md`, `v0.6-BUILD-PERF.md`, `v0.6-SECURITY-LIFECYCLE.md`, `v0.6-HARDWARE-SEQUENCING.md`

### Tertiary (LOW confidence)
- Recalled/assumed items listed in the Assumptions Log.

### Measurements [M] (this session, one shared macOS arm64 host, load average about 10)
- Four scratch SI guest drafts compiled with the pinned producer through `tools/probe_vi.py --generate --root <scratch>`; classified with a scratch accept table derived from `step()`. Scratch files are outside the repo and not committed.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new dependency; tool versions read.
- Architecture (region table, profile row, enrollment mechanics, probe mechanics): HIGH — all call sites and gate lines read.
- SI register semantics: MEDIUM at best — facts from secondary lens research; every freeze choice is project-defined and labeled.
- Pitfalls: HIGH for repo mechanics (observed), MEDIUM for `-j` behavior on hosted runners.

**Research date:** 2026-12-01
**Valid until:** until `tools/check.py`, `src/machine.c` or the probe tools change (these facts are bound to the current revision `1ed71c8`); about 30 days otherwise.
