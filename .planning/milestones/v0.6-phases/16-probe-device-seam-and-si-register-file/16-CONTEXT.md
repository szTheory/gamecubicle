# Phase 16: Probe, device seam and SI register file - Context

**Gathered:** 2026-12-01
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 16 measures the real final SI guest source against the pinned producer before any SI register code exists and records the SEAM-02 fallback gate decision. It then replaces the VI-hardwired MMIO accessors with a region table that changes no existing behavior, bounds the canonical `ctest -j` with one batched `tools/check.py` edit and one reviewed admission, adds the additive `homebrew-si-1` profile (capability 7735) with an SI register file and standard-pad transfers, and delivers the independent `tools/si_reference.py` oracle. Requirements: SEAM-01..04, SI-01..03, ORACLE-01.

Not in this phase: VI-clocked polls and the public pad/rumble API (Phase 17), the compiled guest, consumer `--pad` route and packaging evidence (Phase 18), SI/PI interrupt delivery (v0.7), non-standard devices, analog modes 0-2 and 4, command 0x42.

</domain>

<decisions>
## Implementation Decisions

The milestone decision set was produced by the v0.6 fan-out (hardware, SI protocol, adopter/API, security, build/perf, graphics lenses) plus an adversarial pass, and adopted under AUTONOMY.md ([synthesis](../../research/v0.6-SYNTHESIS.md), [adversarial](../../research/v0.6-ADVERSARIAL.md)). Phase 16 inherits it; no question below needed a new owner decision. Items labeled project-defined are "spec-derived, hardware-unverified".

### Probe and fallback gate (SEAM-01, SEAM-02)
- The first plan probes the real final SI guest source with the pinned producer (Zig 0.17.1 argv, hash/signature-checked reacquisition) and records emitted forms, helper calls and volatile-MMIO output before any SI register code is written. The source is constrained first (shifts/masks, no multiply, no signed or 64-bit math). The cut is at most 6 new forms and 5 semantic. — **Reversibility:** costly — the gate decides whether the compiled guest, consumer route and three requirements stay in v0.6, and it fixes the admitted guest source digest that Phase 18 binds.
- The gate decision (within cut / constrained first / moved to v0.7) is recorded in a phase gate-decision file; on a move, ROADMAP.md, REQUIREMENTS.md traceability and STATE.md are updated in the same plan. A changed guest source after the decision forces a re-probe (v0.5 lesson).
- The guest source used by the probe is written as a draft artifact owned by the probe plan; its final admission (source, recipe, producer, product, literal oracle committed before) stays in Phase 18.

### Region-table MMIO seam (SEAM-03)
- A small static region table (base, span, per-profile enable, 32-bit read/write handlers) replaces `hw_read32`/`hw_write32`; the VI block becomes the first region and the SI block (0xCC006400, 0x100 bytes) the second. The RAM fast paths, the uncached alias, instruction fetch and `gc_read_memory` are untouched; only `mem_read32_slow`/`mem_write32_slow` dispatch changes. — **Reversibility:** costly — internal today, but every later device (AI, DSP, PI, GX) registers here and tests pin the fault at `0xCC006400` on `homebrew-vi-1`.
- Behavior is byte-identical on all existing profiles: capability sums 7719 / 1543 / 7, the `0xCC006400` fault on `homebrew-vi-1`, and all v0.1-v0.5 evidence including sanitizer and installed/relocated lanes. A region fall-through (unmapped address inside the hardware window) faults with no state change.
- Profile descriptor gains one `input` flag on a fourth row; id comparisons elsewhere stay as they are (they only compare against SYNTHETIC).

### Profile and register file (SI-01)
- New additive profile `GC_PROFILE_HOMEBREW_SI` / `"homebrew-si-1"` through the existing `gc_create_homebrew_ex` path, adding `GC_CAP_INPUT` (16): 7719 + 16 = 7735, static per profile. — **Reversibility:** one-way — the profile id string, capability bit and sum are public contract values pinned by tests and later documents.
- Register file per the literal table in `tools/si_reference.py`: four channels of OUTBUF/INBUFH/INBUFL (stride 0x0C), SIPOLL 0x30, SICOMCSR 0x34, SISR 0x38, SIEXILK 0x3C, SIBUF 0x80..0xFF. Only aligned 32-bit access is allowed; other widths, misalignment and holes fault with no state change. State lives in a private struct allocated at create for the new profile only; allocation counts for existing profiles are unchanged and allocation-failure coverage extends to the fourth profile.
- TCINTMSK/RDSTINTMSK are stored-only registers that compute no interrupt line (v0.7 owns delivery). SIEXILK is stored with bit 31 as the lock per two code sources; the bit-0 conflict is logged.
- Layout, names and comments are original project words (facts only; no verbatim tables from YAGCD, libogc or Dolphin).

### Standard-pad transfers (SI-02, SI-03)
- Manual transfers (SICOMCSR TSTART) complete synchronously at the TSTART store: zero latency, TSTART never reads busy, TCINT reads 1 after the store. Project-defined; stated on the deviations page in Phase 18.
- Commands: 0x00 (ID, 3 bytes; 0xFF aliases it), 0x40 with analog mode 3 (`40 mode motor`, 8 bytes), 0x41 (origin, 10 bytes). Unknown commands and 0x40 with a non-mode-3 mode byte give a distinct documented no-response marker (not the disconnected-port marker). A disconnected port reports no-response with NOREP and ERRSTAT/ERRLATCH set, COMERR and TCINT for a manual transfer, no RDST.
- INBUFH read locks both INBUF words until INBUFL is read; a poll during the lock is deferred, never torn (project-defined, single-document source; the no-lock alternative is logged). RDST polarity follows the two code sources (set = new data, cleared by the INBUF read) against one document that reads inverted; the conflict is logged, not silently resolved. SISR error bits are write-1-clear, RDST/WRST read-only; TCINT write-1-clear.
- Mode-3 byte layout, ID word 0x09000000 class, origin layout and motor encodings (0 stop, 1 run, 2 stop-hard, value 3 handled per the oracle) come from the oracle tables. Button wire bits and sticks use wire values (unsigned, 0x80 neutral); the click bits and analog trigger bytes are independent.
- In this phase the host pad store is fed through a private test seam; the public `gc_set_pad_port` arrives in Phase 17. A private `gc_test_si_state_hash` seam is created with the register file and joins every refusal test.

### Oracle (ORACLE-01)
- `tools/si_reference.py`: stdlib-only, no shared code with the C (AST import gate like `time_reference.py`), literal tables T1-T8 from the research (register map, bit fields, mode-3 layout, command/length, ID/origin, motor, button map), each row tagged with two or more sources, with `--check` re-deriving every tagged C literal and negative controls modeled on `video_reference.py`. Source conflicts (RDST polarity, INBUF lock, SIEXILK bit, stick range, poll Y unit, SICOMCSR channel bits) are written to a conflict log. Independence is process-level, not source-level (the sources share a lineage), and the docs say so. — **Reversibility:** costly — enrolled tag names and literals become gate-checked inventory.
- Evidence double: hand-assembled word-vector guests exercise the register file through the CPU. They survive as the SI evidence if SEAM-02 moves the compiled guest to v0.7.

### Canonical check and cost (SEAM-04)
- `ctest -j` bounded at `min(4, cpu_count)` with `GC_CTEST_SERIAL=1` fallback; three consecutive green runs per lane. One batched `tools/check.py` edit enrolls everything Phase 16-18 will need (CTest names, inventories, phrases, package evidence names) with one reviewed admission; any later edit is a new reviewed admission. — **Reversibility:** costly — `tools/check.py` is the frozen gate; a second edit needs re-review.
- Baseline cost is measured fresh against an exported pre-change tree, interleaved, at least five runs per lane, load recorded, before any enrolled test is added. Bound for the whole milestone: baseline plus 8 s per lane (checked in Phase 18). Mutant campaigns stay out of ctest or use serial resource locks; a timeout is never a detection.

### Decided autonomously
- [Seam] Q: "Region table shape" → Selected: "static const array in machine.c with base/span/enable-flag and read32/write32 function pointers, linear search over at most three entries" — internal to one translation unit, no public symbol, replaceable without touching callers.
- [Seam] Q: "Where SI state lives" → Selected: "private header src/si.h mirroring src/vi.h, state struct embedded in gc_machine or allocated at create for homebrew-si-1 only" — private layout, no public contract.
- [Probe] Q: "Probe tool and record format" → Selected: "reuse tools/probe_vi.py/producer.py mechanisms by copy into tools/probe_si.py, recording forms, helpers and MMIO output as JSON plus a human gate-decision note" — tooling is outside the library and replaceable per phase.
- [Oracle] Q: "Table storage" → Selected: "literal JSON/Python dict inside si_reference.py with one source-tag list per row" — same pattern as video_reference.py; file-local.
- [Test] Q: "Test seam naming and exposure" → Selected: "gc_test_* private symbols compiled only into test targets, absent from the installed header and archive symbol baseline" — private and checked by the existing symbol baseline.
- [Test] Q: "Hand-assembled SI vector set" → Selected: "word vectors per register, per command, per refusal, plus a randomized access stream compared against the oracle through the same private seam" — test content, adjustable per plan.
- [Docs] Q: "Where the profile is documented" → Selected: "docs/homebrew-si-profile.md in the style of docs/homebrew-vi-profile.md, labeling every project-defined item" — doc layout is cheap to change; public limits wording lands in Phase 18.
- [Cost] Q: "Order of plan 1" → Selected: "probe and gate decision first, then ctest -j and baseline measurement, then the single check.py edit and admission" — sequencing within one plan, no persisted artifact beyond the files it names.

### Planning-time resolutions (2026-12-01, from 16-RESEARCH.md; reversible unless noted)
- Research corrected three discuss premises: no AST import gate exists in the repo (si_reference.py adds one with a planted-import control; independence otherwise via `python3 -I`), `GC_CAP_INPUT` already exists in the public header (only the enum member and name macro are new), and two v0.5 tests pin the profile count (`time_mmio_api.c` invalid id 3 becomes 4; `allocation_api.c` loops over two homebrew rows). These deliberate test edits are expected.
- The false phrase "no interrupts, SI, audio or PAL" becomes false in Phase 16 because the public header gains an SI profile. The reword (header, profile docs, qualification, libfuturo-fit, README, check.py constant) therefore lands in the single batched check.py enrollment plan; DEBT-01 stays a Phase 18 requirement for the remaining items (libfuturo phrase gate, consumer `gc_read_guest_time`, probe self-test enrollment).
- Enrollment under exact-set inventories uses stage-gated enrollment (a stage is required once its marker file exists), rehearsed in a scratch tree so both canonical lanes stay green at every wave; fallback is a later reviewed admission, already permitted.
- Poll during the INBUF H-read lock: skipped and retried at the next poll instant, no queue, no replay slot (rejected alternative: apply at unlock, needs a snapshot slot). Either INBUF word's read clears RDST. Both project-defined and logged.
- SI state is embedded in `gc_machine` (no new allocation). The poll-delivery function (host store to INBUF, set RDST, honor the lock) exists in Phase 16 behind private seams `gc_test_si_set_pad`, `gc_test_si_poll`, `gc_test_si_state_hash`; Phase 17 calls the same function from `vi_boundary`. Private test header `src/test_si.h`; `si_api` links the allocation-test library.
- Probe: the draft guest uses fixed-address pointers for XFB (not 614,400-byte arrays); a v0.6 accept table is derived from `step()` with a differential check; "volatile-MMIO output" means a width census plus an empty helper list. The researcher's scratch drafts reached 5 new forms (5 semantic), within the cut with zero margin.
- Refusal marker for unknown command / non-mode-3 poll: SISR UNRUN-class bit (NOREP stays disconnected-only); reset values, length rule and motor decode are frozen in plan 16-02 oracle with the conflict log, before any C.

- Amendment (plan-check, 2026-12-01): the locked "one batched check.py edit enrolls everything Phase 16-18 needs" includes inert, marker-gated stage data for Phase 17/18 (test names, case sets, exit-42 markers, doc headings, package evidence names, the Phase 18 mutant-campaign inventory with its unmutated control) and the DEBT-01 gate items (libfuturo-fit phrase gate, probe self-test enrollment, consumer `gc_read_guest_time` package name). Enrolling gate data is Phase 16 work; closing and verifying DEBT-01 stays a Phase 18 requirement. Changed Phase 17/18 names later need a new reviewed admission, already permitted.
- Amendment: the region-table refactor changes only `mem_read32_slow`/`mem_write32_slow` dispatch; the 16-bit slow paths and their VI guards stay untouched (16-bit SI accesses already fault through the existing guard). Region rows carry read32/write32 handlers only.
- Amendment: `tools/probe_si.py` copies the needed `probe_vi.py`/`producer.py` helpers (decode, ELF parse, loader checks, producer acquisition) instead of importing them; the v0.5 tools stay byte-identical (owner preference: copy small mechanisms over dependencies).
- Amendment: ORACLE-01 "two or more sources" is read as: each row carries two or more source letters, or an explicit `single-source` / `project-defined` tier label; a mechanical check enforces one or the other. Source license status is recorded as observed (YAGCD: no license text found); retrieval dates are cited only for pages fetched in this phase, others are labeled "not re-fetched".
- Hosted CI is unavailable here; the `-j` bound `min(4, cpu_count)` is measured locally only and the limitation is recorded in the phase close.

### Claude's Discretion
All internal naming, file splitting between plans, and the exact vector counts are at Claude's discretion within the constraints above.

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/vi.h` private device header pattern (region table of 16-bit halves with per-row source tier, polled beam, latch) — SI header copies the mechanism (small copied mechanisms over dependencies).
- `tools/time_reference.py`, `tools/video_reference.py`, `tools/forms_reference.py`: stdlib-only independent oracles with AST import gates, tag inventories and negative controls — template for `tools/si_reference.py`.
- `tools/probe_vi.py`, `tools/producer.py`, `tools/build_vi.py`: pinned-producer reacquisition, probe, gate rule and admission mechanisms.
- `tests/time_mmio_api.c`, `tests/video_api.c`: hand-assembled guest cases, fuzz-against-model pattern, mutant campaigns on git-archive scratch copies, private test seams (`gc_test_*`, `src/test_alloc.h` for allocation failure).
- Phase 14/15 profile docs (`docs/homebrew-vi-profile.md`) and `docs/qualification.md` for project-defined labeling.

### Established Patterns
- Profile descriptor table `profile_desc[]` (name, caps, family, timed, windows) in `src/machine.c`; capabilities static per profile; options form refuses flags and non-homebrew profiles before allocation.
- Guest data access: `mem_read32`/`mem_write32` fast RAM path, non-inlined slow path for alias and hardware window (`hw_read32`/`hw_write32` at `src/machine.c:131-145`), faults map to `GC_MEMORY_FAULT` before any state change.
- One `step()` call site in `gc_advance`, slices cut at the next VI deadline, `vi_boundary` at most once per call (`src/vi.h:41` static assertion; `src/machine.c:631-657`).
- Canonical check: `tools/check.py` (CTEST_REQUIRED inventory, normalized reports, frozen-file gate, package evidence), `workflow.test_command` in `.planning/config.json`.

### Integration Points
- `src/machine.c` slow-path dispatch and `gc_create_homebrew_ex` profile row; `CMakeLists.txt` test registration (CTest names enumerated in `tools/check.py:30`); `include/gamecubicle/gamecubicle.h` gains the profile enum and `GC_CAP_INPUT` only (pad API arrives in Phase 17).

</code_context>

<specifics>
## Specific Ideas

- Probe the real guest first: the gate result (within cut / constrained / moved to v0.7) shapes Phases 17-18, so plan 1 task order is probe, gate decision, then the rest.
- Every project-defined SI item is labeled "spec-derived, hardware-unverified"; green tests are described as rule-following and register-table agreement, never as hardware accuracy or libogc/retail compatibility.

</specifics>

<deferred>
## Deferred Ideas

- Poll scheduling, `gc_set_pad_port`/`gc_read_pad_output`, lifecycle rules (Phase 17).
- Compiled guest admission, consumer `--pad` route, mutant campaign, deviations page, DEBT-01 (Phase 18).
- SI/PI interrupt delivery, decrementer, VI offset 0x6C (v0.7); non-standard devices, analog modes 0-2/4, 0x42, `gc_read_pad_port`, PPM export, bench workload (future).

</deferred>
