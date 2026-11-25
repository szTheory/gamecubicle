# Phase 15: XFB scanout, frame API and installed VI proof - Context

**Gathered:** 2026-11-25
**Status:** Ready for planning

<domain>
## Phase Boundary

VI-03, FRAME-01..02, GUEST-01..02, PKG-01..03. On the existing `homebrew-vi-1` profile the machine latches a
copy of the guest-programmed XFB at each field end; a raw frame API copies it out as YUYV; an original compiled
freestanding C guest double-buffers across at least three frames driven by DI/DPV polling; native tests and the
same two installed/relocated consumer builds compare every raw pixel to a literal independent oracle. No interrupt
delivery, SI, audio, GX/EFB, PAL, per-half-line scanout, color conversion, hardware timing claim or color calibration.

</domain>

<decisions>
## Implementation Decisions

### Public frame API (adopted from the owner-authorized v0.5 synthesis and adversarial review; one coherent set)
- Names pinned by the adversarial review: `gc_query_video`, `gc_read_video`, status values `GC_BUFFER_TOO_SMALL` and `GC_NO_FRAME` appended after `GC_UNSUPPORTED_CONTENT` (values 6 and 7, no renumbering), existing `GC_CAP_VIDEO` (32) set only on `GC_PROFILE_HOMEBREW_VI` (that profile reports 7687|32 = 7719; synthetic 7 and homebrew 1543 unchanged); rejected: `gc_read_video_frame`, dynamic capability, `gc_advance_ex`, callbacks, borrowed pointers — **Reversibility:** one-way — published header names and bit values
- `gc_video_info` is a size-prefixed output struct with all-`uint32_t`/`uint64_t` members (no enum-typed member: enum width is implementation-defined in a one-way layout). `struct_size` is `uint32_t`, set by the caller first, as in `gc_guest_time`; a size other than `sizeof(gc_video_info)` is `GC_INVALID_ARGUMENT` with the output untouched (growth means a new struct or function). Fields: `struct_size`, `flags` (`GC_VIDEO_BLANK` bit; other bits reserved, always 0), `format` (`GC_VIDEO_YUYV422` = 1 as a named `uint32_t` constant; a zero-size blank still reports 1), `width`, `height`, `stride_bytes` (always the packed row `width*2`, 0 for a zero-size blank), `required_bytes` (`stride_bytes*height`), `parity` (0 top/first field, 1 bottom/second), then `uint64_t field_serial` (taken from the VI beam's completed-field count, so the first latch is 1 and `gc_reset` restarts it; documented so consumers re-baseline after reset/load) and `uint64_t latch_tick` (the boundary's own tick, not the clock at the call). Eight `uint32_t` before two `uint64_t` is 48 bytes with no padding, pinned by static assertions. No `pitch` negotiation, no `dropped`, no PPM/RGB output — **Reversibility:** one-way — struct layout and field meanings become a published contract
- `gc_query_video(const gc_machine*, gc_video_info*)` and `gc_read_video(const gc_machine*, gc_video_info*, void *buf, size_t cap)` validate in this fixed order: NULL machine or info (`GC_INVALID_ARGUMENT`), capability (`GC_UNSUPPORTED_CAPABILITY`, before `struct_size` is read, as `gc_read_guest_time`), `struct_size`, `GC_NO_FRAME` before the first field end since create/reset/load, then for `gc_read_video` the buffer rule: `cap != 0 && buf == NULL` is `GC_INVALID_ARGUMENT` (the `gc_read_memory` rule; NULL with `cap == 0` is legal, never guest-dependent), `cap < required_bytes` is `GC_BUFFER_TOO_SMALL` (info filled so `required_bytes` is known, no pixel written — the only status that writes info, carved out of the header's refusal wording and pinned by a test listing exactly which statuses write info), else success writes the info and exactly `required_bytes` bytes. Every other refusal leaves all outputs untouched. Both are const and never advance or mutate the machine — **Reversibility:** one-way — calling convention is published
- A frame is one latched field, not a woven frame: weaving two parities, YUV-to-RGB conversion and PGM/PPM export are host policy (the core does no color conversion; filler bytes of a blank frame are zeros)
### Latch semantics (project-defined, hardware-unverified, stated as such)
- Placement: `vi_boundary` has no RAM access and flips parity before its latch hook, so it only reports "a field ended" (return value); the latch runs in `machine.c` immediately after that boundary call, in the same call that sets the DI status and before the guest's next instruction, using the parity of the field that just ended (the pre-flip parity) and the boundary's own tick for `latch_tick`. At most one boundary falls in one `gc_advance` call, so at most one latch per call: a consumer that queries after every call never sees a serial gap, and split invariance follows from the existing slice-to-deadline rule
- At each field end the machine latches one frame into a buffer allocated at create (VI profile only, at most 720 x 576 x 2 = 829,440 bytes), so later guest RAM writes cannot alter a latched frame (the late-write control is the project's tearing control) and the copy is one bounded pass that never reads outside the validated extent. A blank frame stores flag plus geometry only; its zero bytes are synthesized by `gc_read_video`, so the disabled default and short fields stay cheap (a guest can program a one-half-line field; the fuzz seam budget counts latch cost) — **Reversibility:** costly — latch point and serial rules are observable in goldens and docs; documented as "field-end snapshot, not tear-accurate"
- Picture registers (bases, words-per-line, stride, height from VTR, DCR) are read live at the field wrap. This is a fourth documented project-defined deviation beside the timing registers' next-field-start rule: a flip made after the previous wrap applies to the field ending now, and a mid-field store to the active-lines field gives a latched height that need not equal the beam's active lines (nothing unsafe; a named test case and mutant)
- Geometry comes only from guest registers: width = picture words per line x 16 pixels, source row stride = picture stride x 32 bytes (32-byte units inferred from the 0x2828 default; source tier B only, project-defined), height = active lines per field, base = top-field left base for parity 0 and bottom-field left base for parity 1 (right bases stay storage only). The base is a physical offset into the 24 MiB RAM (not a virtual `0x80...` address; the existing virtual `mapped()` helper is not reused unconverted, and the real guest must mask to physical). Address = all 24 base bits shifted left 5 when the top-left register's page-offset bit is set, and that top-left flag (and its x-offset field) governs both parities (resolved in research against the two admitted sources: the hardware-run library puts the flag only in the top-left register and pre-shifts the bottom address; the community document differs, logged in `docs/homebrew-vi-profile.md`; project-defined, tests pin top flag 1 / bottom flag 0 and the reverse). Because a 640-pixel YUYV row is 1,280 bytes, the double-field bottom base has address bit 8 set, so 512-byte alignment cannot make the readings agree; the fixture sets both flags equal; Extent is computed in `uint64_t` as `(height-1)*stride + row_bytes` before any pointer is formed and checked against the 24 MiB RAM — **Reversibility:** costly — register-to-geometry rules are observable
- Precedence for blank decisions is mode checks, then bounds, then extent; the first failing check decides the report. Anything outside the supported subset yields a flagged blank frame with `GC_OK`, never an API error and never host out-of-bounds access: display disabled, non-interlace, 3D, nonzero format, horizontal scale enabled, nonzero x-offset, zero or over-bound width/height (> 720 x 576 or 0), odd base address or extent outside or overflowing RAM (stride is in 32-byte units so it cannot be odd). A blank frame that passed mode and bounds reports its geometry; a blank frame that failed them reports width 0, height 0, `required_bytes` 0 (a zero-byte read succeeds). Zero bytes are not black in YUYV (Y=16, Cb=Cr=128); the docs say the flag, not the bytes, marks blank. This supersedes the "frame unchanged" wording (AC5), woven-frame (AC2) and per-line tearing (AC3) acceptance text in `v0.5-VIDEO.md`
- Reset, `gc_reset` and a successful image replacement clear only the valid flag (no allocation, no pointer swap); a failed replacement keeps the old frame and serial (prepare runs before reset; test it); the beam, registers and clock are untouched by any video call; flat and synthetic profiles gain no behavior and keep refusing both functions
### Original guest, oracle and consumer
- The Phase 13 draft guest (`fixtures/vi-probe/vi_guest.c`) uses placeholder indices; the admitted guest is a new original freestanding C source on the real register table, polling DI0 status (and DPV) and flipping the top/bottom base registers between two buffers across at least three frames, synchronized to the frame wrap (the DI0 reset target fires at the start of the second field, which would flip a frame's top field from the old buffer and its bottom from the new one; the fixture reprograms DI0 to line 1 or detects the DPV wrap, and a "flipped frame" is the field pair serials 2k-1 and 2k); one XFB above 16 MiB (page-offset path) is covered by the compiled guest or a hand-assembled case; no libogc, SDK, vendor header text or protected content — **Reversibility:** costly — admission ancestry (source, recipe, producer, product, independent oracle) becomes retained evidence
- Because the total form bound had zero margin, the final guest source is re-probed with `tools/probe_vi.py` before any form is added; if it exceeds the Phase 13 cut (about ten new semantic forms, FPU, or compiler-runtime helpers) constrain the source first, then, if still over, stop at the recorded gate and return to the owner-visible blocker path (scanout would move to the next milestone)
- Probe the real source before writing the oracle. Independent oracle: a literal source-level band specification written before native execution (as the surface oracle), expected latch geometry derived by `tools/video_reference.py`-style closed form from the register values (not from emulator bytes), tearing/wrong-buffer and wrong-expected-byte controls that must fail, and a hand-assembled negative matrix for the blank cases, a late-write-after-latch control, and an exact-extent case with double-field stride 0x50 and bottom base = A + 1280 (extent 613,120 bytes, buffer end A + 614,400, so an off-by-one mutant is meaningful); Dolphin and the community document stay corroboration only
- The two existing installed/relocated consumer builds run the exact VI fixture through the installed header and archive, read frames through `gc_read_video`, compare all bytes and keep legacy routes and goldens unchanged; no third consumer build, matrix, dependency or cache is added — **Reversibility:** costly — consumer routes are retained package evidence
### Verification and cost
- Native tests: frame-API matrix (no cap, no frame, short buffer, exact buffer, NULL buffer rules, reserved struct sizes, refusal postconditions), blank-case matrix, split-invariance of frame bytes and serials across budgets 1, 17 and 4096, allocation-failure inventory covering the latch buffer, an MMIO/VI write-stream fuzz seam extended to base/stride/width registers and RAM contents, and planted mutants (wrong parity base, lost POFF shift, stale latch, extent off by one)
- Existing pins change deliberately: `tests/allocation_api.c` baseline 3/attempts 3 and capability 7687 become 4 attempts and 7719 for the VI profile only (flat stays 3 and 1543); the post-RAM failure path in `create_homebrew` also frees RAM on latch-allocation failure; `docs/homebrew-vi-profile.md` statements that ENB gates nothing and that there is no scanout, its capability literals and picture-base rows become false and are rewritten; tests use the retained guest product and never rebuild it (SC5)
- Package evidence: `tools/check.py` checks the package receipt against a strict key set, so the consumer VI route adds a hashed VI output entry to the receipt (or retains none) and the new route's output lines are enumerated in the check inventory; PKG-03 includes re-reading LibFuturo's current input contract (sibling read-only; done 2026-11-25, see research OQ-2; public docs carry facts and date only, never the sibling's path, commit or working-tree state) to refresh the gap statement
- Budget: native cost grows by at most 8 s and total stays under 60 s locally; re-measure `tools/bench.py` on an idle host before adding the latch (open Phase 14 advisory) and after; local and non-gating
### Decided autonomously
- [Latch] Q: "Where the latch lives" → Selected: "a static function in `machine.c` called right after the boundary reports a field end; the buffer is allocated with the machine" — internal placement, replaceable behind the pinned behavior tests
- [Latch] Q: "Copy cost" → Selected: "one bounded row-wise copy per field end, no incremental scanout" — measured by the benchmark, per-half-line scanout stays deferred
- [Guest] Q: "Frame geometry of the fixture" → Selected: "standard NTSC field geometry (640 x 240 rows, stride doubled for the interlaced layout) unless the cost data say a smaller picture is needed" — fixture content only, easy to change before admission
- [Guest] Q: "Poll primitive" → Selected: "DI0 status poll with DPV read as the cross-check, bounded wait with a mailbox timeout flag" — guest source detail
- [Verification] Q: "Reference tool" → Selected: "extend `tools/time_reference.py` or add a sibling video reference with its own provenance" — tool layout
- [Process] Q: "Enrollment" → Selected: "one new test executable plus consumer route edits enrolled in one batched `check.py` change and one admission refresh (Phase 13/14 pattern)" — process sequencing
- [Docs] Q: "Where limits are stated" → Selected: "update `docs/homebrew-vi-profile.md`, `docs/qualification.md`, `docs/libfuturo-fit.md` and the header comment together" — doc layout
- [Consumer] Q: "Retained artifact" → Selected: "a hashed receipt entry for the VI route; an optional luma PGM of one latched frame by the consumer only, as host policy, never by the core" — retained-evidence format, consumer-side

### Claude's Discretion
Struct member order and padding (with static assertions), internal names and file layout (`src/vi.h` helpers or a new private header), exact blank-case list ordering and counts of test cases beyond the required matrix, fixture picture size if cost requires, number of frames above three, guest wait budgets, the exact `tools/` name for the video reference, and which review/security artifacts are produced.

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/vi.h`: static register table (picture base pairs stored but unlatched, picture stride/words-per-line row, DCR, scale), `vi_boundary` field wrap with the explicit hook comment "a later plan latches the picture base here", `vi_latch` for timing, DI/DPV reads
- `src/machine.c` Phase 13/14 seams: `mem_read/write`, family predicate, third-profile sites in `gc_destroy`, `gc_query_profile`, `gc_load_homebrew`, capabilities, `gc_create_homebrew_ex`, `gc_read_guest_time` size-prefix and refusal pattern
- `include/gamecubicle/gamecubicle.h`: `GC_CAP_VIDEO` already defined (32, never reported), `gc_status` enum, `gc_guest_time` struct_size convention
- `tests/time_mmio_api.c` (16 time cases, fuzz seam, mutants), `tests/allocation_api.c` (inventory with index cap), `tests/surface_api.c` and `fixtures/surface/` (admission, oracle.json, recipe), `tools/build_surface.py`, `tools/producer.py`, `tools/probe_vi.py`, `tools/time_reference.py`, `tools/check.py` (named inventories, one `--admit` refresh), `tools/bench.py`, `consumer/main.c` and its CMake (two installed/relocated builds, retained PGM)
- `fixtures/vi-probe/` draft guest and `probe-report.json` (within-cut, zero margin on total form bound)

### Established Patterns
- Additive public API only; size-prefixed output structs; refusals leave outputs and state unchanged; capabilities static per profile; every project-defined deviation labeled; independent literal oracles authored before execution with provenance; exact named test inventories with failing controls; one batched gate enrollment and one reviewed admission refresh; local non-gating benchmark

### Integration Points
- Field wrap in `vi_boundary`, `gc_create_homebrew_ex` allocation and `gc_destroy`, `gc_reset`/image replacement, `gc_query_capabilities`, new functions in the header, `CMakeLists.txt`/install rules and the consumer routes, `docs/*.md`

</code_context>

<specifics>
## Specific Ideas

Success is a consumer holding only the installed header and archive reading every flipped frame back as raw YUYV and matching a literal oracle byte for byte. At the 4096-instruction cap a field is about 660 `gc_advance` calls, so a 3-frame guest is about 6 fields (roughly 16 million retired instructions) and the consumer reads after each field serial change. The latch is honestly "field-end snapshot, not tear-accurate".

</specifics>

<deferred>
## Deferred Ideas

Per-half-line scanout, woven frame/RGB/PPM export, interrupt delivery and the libogc retrace callback path, PAL/other regions, horizontal scaling, right-eye/3D bases, SI input (v0.6), GX clear and EFB copy (v0.7), audio, hardware capture, hosted CI.

</deferred>
