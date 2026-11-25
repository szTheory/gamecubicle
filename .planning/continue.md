# Continue — v0.5 complete locally

The guest time, MMIO and VI scanout milestone is implemented, verified, reviewed and
archived. Phases 13–15 and all twenty requirements passed. Normal and actual ASan/UBSan
gates pass on the final tree; code review (0 critical, 2 warnings fixed), security
verification (33 of 33 threats closed), goal verification and the cross-phase integration
audit have no open blocker or UAT. The audit status is `tech_debt` with five accepted,
non-blocking items; no verification override was used. No active milestone or
implementation work remains.

- [Milestone audit](milestones/v0.5-MILESTONE-AUDIT.md) and
  [integration](v0.5-INTEGRATION.md) summarize the verified outcome.
- [Archived phases](milestones/v0.5-phases/), [roadmap](milestones/v0.5-ROADMAP.md),
  [requirements](milestones/v0.5-REQUIREMENTS.md) and
  [archive preservation](milestones/v0.5-ARCHIVE-VERIFICATION.json) retain evidence.
- Local checkpoint: `gsd/v0.5` (nothing pushed).

This establishes a guest-visible model clock, address windows, a polled VI and a raw YUYV
frame readback proven through the installed/relocated consumers. Latch point, geometry rules
and reset values are project-defined and hardware-unverified. Interrupts, SI, audio, GX/EFB,
PAL, calibrated color, general ABI/libogc, retail boot, hardware or cycle accuracy, other
hosts and hosted CI remain unqualified. LibFuturo (read read-only 2026-11-25) has no YUYV
format, analog axes, four-port identity or rumble output, so adoption stays unqualified. No
publication, remote push, software release or physical test occurred.

No user action is needed for completed local work. Next: `/clear`, then `/gsd-new-milestone`,
which refreshes the rolling horizons, selects the next slice (candidates: v0.6 SI standard-pad
input and rumble, v0.7 GX clear and EFB copy) and fans out research per AUTONOMY.md; phase
numbering continues at 16. `.planning/state.json` is tool-managed and intentionally left
uncommitted. Keep automated apps/tests headless/background. Only new material
scope/authority/risk/cost or an applicable boundary needs owner input.
