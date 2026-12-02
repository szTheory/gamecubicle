# Phase 16: Probe, device seam and SI register file - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-01
**Phase:** 16-probe-device-seam-and-si-register-file
**Areas discussed:** Probe and fallback gate, Region-table seam, Profile and register file, Standard-pad transfers, Oracle, Canonical check and cost

---

No interactive questions were asked. The milestone-level fan-out (six lenses plus an adversarial pass, 2026-12-01) already produced the decision set, and AUTONOMY.md directs auto-adoption of supported choices within selected scope and forbids re-asking resolved discussions. Questions that fix public contract values (profile id, capability bit 16 / sum 7735) were adopted from the synthesis as already owner-authorized scope.

## Alternatives considered (from the research, not re-asked)

| Area | Chosen | Alternatives not chosen |
|------|--------|-------------------------|
| Profile | New additive `homebrew-si-1` | Extend `homebrew-vi-1` (breaks the 7719 and `0xCC006400` pins) |
| Poll timing | Evaluate inside `vi_boundary`, no second deadline | Second deadline scalar (dropped after code review); per-advance poll epochs |
| INBUF lock | Lock until INBUFL read (documented) | Dolphin-style no lock; conflict logged |
| RDST polarity | Set = new data (two code sources) | Inverted document prose; conflict logged |
| Transfer latency | Synchronous at TSTART | Defined tick latency (deferred, would need a second timer) |
| Cost control | `ctest -j` bounded, one batched check.py edit | Serial lanes; per-phase check.py edits |
| Compiled guest | Probe first, fallback gate | Commit to compiled guest without probe |

## Decided autonomously

[auto] [Seam] — Q: "Region table shape" → Selected: "static const array, function pointers" (reversible technical)
[auto] [Seam] — Q: "Where SI state lives" → Selected: "private src/si.h" (reversible technical)
[auto] [Probe] — Q: "Probe tool and record format" → Selected: "copy probe_vi mechanisms into probe_si.py" (reversible technical)
[auto] [Oracle] — Q: "Table storage" → Selected: "literal tables in si_reference.py" (reversible technical)
[auto] [Test] — Q: "Test seam naming" → Selected: "gc_test_* private symbols" (reversible technical)
[auto] [Test] — Q: "Hand-assembled SI vector set" → Selected: "per register, command, refusal plus random stream" (reversible technical)
[auto] [Docs] — Q: "Profile doc location" → Selected: "docs/homebrew-si-profile.md" (reversible technical)
[auto] [Cost] — Q: "Order of plan 1" → Selected: "probe, ctest -j and baseline, then single check.py edit" (reversible technical)

## Claude's Discretion

Internal naming, plan file splits and vector counts.

## Deferred Ideas

Poll scheduling and host API (Phase 17); guest, consumer and docs evidence (Phase 18); interrupts and non-standard devices (later milestones).
