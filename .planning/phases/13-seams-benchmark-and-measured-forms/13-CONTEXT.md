# Phase 13: Seams, benchmark and measured forms - Context

**Gathered:** 2026-11-23
**Status:** Ready for planning

<domain>
## Phase Boundary

SEAM-01..03 and FORM-01..02: no-behavior-change interpreter seams, a local manual
benchmark, hash/signature-checked reacquisition of the pinned producer, a recorded
probe of the real VI guest source's emitted forms, independently verified new
instruction forms, and an honest scanout cut-gate decision. No public header, capability,
profile or golden changes in this phase. Time, MMIO windows, VI and the frame API belong
to Phases 14-15.

</domain>

<decisions>
## Implementation Decisions

### Decided autonomously
- [Seams] Q: "Interpreter structure" → Selected: "Keep the portable switch; route every guest data access through internal mem_read/mem_write accessors (RAM fast path, separate non-inlined slow path), no computed goto, decode cache or JIT" — internal static functions only, revertible by one commit, public surface untouched
- [Seams] Q: "Profile gating" → Selected: "One internal profile-family predicate replaces scattered profile==GC_PROFILE_HOMEBREW checks in destroy, query_profile, capabilities, load and step" — internal, no public change in this phase
- [Seams] Q: "Behavior equivalence bar" → Selected: "All v0.1-v0.4 native, sanitizer and installed/relocated inventories (native 12, homebrew 18, allocation 4, compiled 17+10, surface 11+12, 1629-retirement surface) pass byte-identical with no header/golden edit" — the existing suite is the oracle; any diff is a refactor bug
- [Benchmark] Q: "Benchmark placement" → Selected: "Standalone local manual tool, not a CTest case and not in check.py or CI; creates the surface machine once, resets untimed, times gc_advance only, reports min and median of 9+ samples and ns per retired instruction" — separate from reset (97 us memset vs 3.5 us run); non-gating so removable
- [Benchmark] Q: "Timing source" → Selected: "Host timing lives only in the benchmark tool, never in the core; strict C17 portability is handled inside the tool with a documented guarded fallback" — core stays free of host clocks per AGENTS.md
- [Benchmark] Q: "Second workload" → Selected: "Add a tight store-loop workload through the RAM fast path alongside the surface fixture, only if it can be built from the existing hand-assembled producer-free route without a new admission" — otherwise record surface-only baseline; reversible measurement choice
- [Probe] Q: "Probe input" → Selected: "A draft of the real Phase 15 VI guest source (double-buffer flip, DI/DPV polling, volatile MMIO, 32-bit TBL only, no 64-bit mul/div) written in this phase under fixtures/ as unadmitted probe input" — adversarial review requires the real source; admission happens in Phase 15
- [Probe] Q: "Probe flags" → Selected: "Same pinned argv as the surface recipe (-target powerpc-freestanding -mcpu=750 -mno-altivec -O2 -ffreestanding -fno-builtin ... no libs); soft-float, no FPU, no compiler-rt" — keeps forms comparable and detects helper calls via undefined-symbol link failure
- [Probe] Q: "Probe record" → Selected: "A checked-in probe report listing emitted mnemonics with counts, helper/undefined-symbol results, sync/eieio presence and volatile-MMIO width forms, produced by a small repo script from the compiled ELF" — durable evidence, regenerable
- [Forms] Q: "Implementation order" → Selected: "Implement only forms the probe shows are emitted; each gets independent hand-assembled word vectors (operand aliasing, carry/XER edges, address and alignment edges, Rc/OE/reserved-bit unsupported variants preserving faulting-instruction state) before use" — vectors are authored from the ISA, not emulator output
- [Forms] Q: "Refused-variant policy" → Selected: "Any unsupported or reserved encoding of a new form returns GC_UNSUPPORTED with registers, memory and PC unchanged and the faulting word recorded, matching existing semantics" — reuses the existing contract
- [Gate] Q: "Gate record" → Selected: "A dated gate-decision document records probe results against the cut (about ten new forms, no FPU, no compiler-runtime helper) and one outcome: within cut, source constrained then re-probed, or scanout moved with ROADMAP.md and REQUIREMENTS.md updated" — FORM-02 is automatic bookkeeping, not an owner prompt
- [Producer] Q: "Producer reacquisition" → Selected: "Routine producer acquisition of the pinned official Zig 0.17.1 aarch64-macOS archive from the official source into an untrusted isolated directory outside the repo; verify size, SHA-256 and minisign-format signature plus signed filename before extraction; isolated writable caches; never committed, never a runtime or CI dependency" — same pinned action already recorded in v0.3 and covered by AUTONOMY routine producer acquisition
- [Verification] Q: "Cheap-first checks" → Selected: "Run warnings-as-errors build and the fast native cases before the long canonical suite; canonical normal and sanitizer gates run at phase close" — AUTONOMY: cheap consistency before long suites

### Claude's Discretion
Names and file layout of the internal accessors, benchmark tool and probe script; exact
set of extra vector cases beyond the required classes; commit slicing between plans.

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- src/machine.c (329 lines): one step() switch, mapped() window check, byte-composed read_word/write_word, test allocation hooks (index cap 16)
- fixtures/surface/{recipe,admission,oracle}.json and tools/build_surface.py: admission, emitted_forms inventory, retirement derivation pattern
- tools/check.py canonical gate with named inventories; tests/*_api.c native cases; tests/*_controls.py negative controls
- tools/package_check.py two installed/relocated consumer builds (unchanged this phase)

### Established Patterns
- Hand-word vectors authored from the ISA, refusal postconditions (state unchanged, faulting word recorded), exact named inventories, offline checks with zero guest-producer invocations, explicit isolated replay for producer proof

### Integration Points
- step() cases 32/36/37 (word load/store) become the fast-path accessor callers; new byte/halfword forms and any XER-carry forms add cases to step(); gc_destroy/gc_query_profile/gc_query_capabilities/gc_load_homebrew move to the family predicate

</code_context>

<specifics>
## Specific Ideas

Measured baseline from the lens research: about 455 MIPS advance-only on the 1629-retirement
surface fixture (Apple M5 Pro, -O3, throwaway harness). Do not set an absolute threshold;
record before/after as a local regression baseline. Phase 15's guest is expected to use
lbz/lhz/stb/sth-class volatile MMIO access and possibly sync/eieio and 32-bit TBL reads;
the probe, not this note, decides what is implemented.

</specifics>

<deferred>
## Deferred Ideas

CI benchmark gate, compile-only pre-gate, A/B base build, decode cache, computed goto, JIT,
general event queue, DEC/mtspr, FPU, interrupts: all out of v0.5 per the adversarial review.

</deferred>
