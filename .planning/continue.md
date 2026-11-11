# Continue — v0.4 complete locally

The compiler-built software framebuffer milestone is implemented, verified, reviewed
and archived. Phases 10–12 and all ten requirements passed. Normal and actual
ASan/UBSan gates passed after the last implementation fix; independent code, security,
coverage, goal, integration and milestone audit checks have no open finding or UAT.
No override was used. No active milestone or implementation work remains.

- [Milestone audit](milestones/v0.4-MILESTONE-AUDIT.md) and
  [integration](v0.4-INTEGRATION.md) summarize the verified outcome.
- [Archived phases](milestones/v0.4-phases/), [roadmap](milestones/v0.4-ROADMAP.md),
  [requirements](milestones/v0.4-REQUIREMENTS.md) and
  [archive preservation](milestones/v0.4-ARCHIVE-VERIFICATION.json) retain evidence.
- `build/installed-surface.pgm` is the independently checked direct-Y host artifact;
  current normal package/check receipts bind it. Local checkpoint: `gsd/v0.4`.

This establishes software pixels and host visualization. GX/VI, guest-time scanout,
calibrated color, playable-game compatibility, general ABI/libogc, retail boot, other
devices/hosts, hardware and hosted CI remain unqualified. Installed output used normal
builds; post-open libc failures were not fault-injected. Explicit producer replay is
historical; recurring checks remain offline with two consumer builds and zero producer
builds. No publication, remote push, software release or physical test occurred.

No user action is needed for completed local work. The owner acts next only if/when
selecting a future milestone through `$gsd-new-milestone`; continue numbering at13.
Do not initialize it automatically. Read PROJECT.md, ROADMAP.md, AUTONOMY.md,
RETROSPECTIVE.md and qualification before selecting a useful next slice.

Preserve focused upstream fan-out, primary sources, adversarial synthesis, automatic
adoption of coherent reversible recommendations, small flat dependencies, meaningful
automated checks at the earliest seam, exact negative controls and measured CI critical
path review. Keep automated apps/tests headless/background to preserve desktop focus.
Only new material scope/authority/risk/cost or an applicable boundary needs owner input.

Owner-requested pause saved in [HANDOFF.json](HANDOFF.json) and
[.continue-here.md](.continue-here.md). Use `$gsd-resume-work` to restore context;
there is no unfinished phase to execute. Wait for owner direction on a next milestone.
