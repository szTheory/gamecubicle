# Phase 13: Seams, benchmark and measured forms - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-23
**Phase:** 13-seams-benchmark-and-measured-forms
**Areas discussed:** Seams, Benchmark, Probe, Forms, Gate, Producer, Verification

Decisions were taken from the v0.5 synthesis and adversarial review, which already ran
the owner's boilerplate fan-out (CPU/time, video, API/security, build/perf, verification/rights).
No hard-to-reverse or preference question remained: Phase 13 changes no public header,
profile, capability or golden, so every question classified as reversible technical and
no prompt was issued (AUTONOMY.md: auto-follow supported reversible choices).

## Decided autonomously

[auto] [Seams] — Q: "Interpreter structure" → Selected: "portable switch plus mem_read/mem_write seams" (reversible technical — decided autonomously: internal static functions, one-commit revert). Alternatives: function-pointer table (indirect call per instruction, harder refusal postconditions), computed goto (conflicts with -Wpedantic/MSVC), decode cache/JIT (no measured need).
[auto] [Seams] — Q: "Profile gating" → Selected: "one profile-family predicate" (reversible technical — internal only). Alternative: keep scattered checks (leaks 24 MiB RAM in gc_destroy for a third profile).
[auto] [Seams] — Q: "Equivalence bar" → Selected: "all existing inventories byte-identical" (reversible technical — suite is the oracle).
[auto] [Benchmark] — Q: "Placement/timing source/second workload" → Selected: "local manual tool, host clock only in tool, add store-loop workload if buildable without new admission" (reversible technical — removable tool). Alternatives: CI gate with absolute MIPS floor (noisy runners), A/B base-build job (deferred).
[auto] [Probe] — Q: "Probe input/flags/record" → Selected: "draft real Phase 15 guest source, surface recipe flags, checked-in probe report" (reversible technical — fixtures/probe artifacts are replaceable). Alternative: throwaway probe source (rejected by adversarial review).
[auto] [Forms] — Q: "Implementation order and refusals" → Selected: "probe-driven only, ISA-authored hand vectors, unsupported variants refuse with unchanged state" (reversible technical — internal behavior covered by tests).
[auto] [Gate] — Q: "FORM-02 record" → Selected: "dated gate document with one of three outcomes" (reversible technical — planning bookkeeping).
[auto] [Producer] — Q: "Reacquisition" → Selected: "pinned Zig 0.17.1 aarch64-macOS, verified, outside repo, never committed" (reversible technical — routine producer acquisition within AUTONOMY authority; no repo or runtime dependency).
[auto] [Verification] — Q: "Check ordering" → Selected: "cheap build/native first, canonical suites at close" (reversible technical).
