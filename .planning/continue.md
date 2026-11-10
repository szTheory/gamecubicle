# Continue — next milestone kickoff

## Last action

v0.2 Original DOL/ELF homebrew loading is complete and archived locally. All selected
requirements and independent phase/security/code/integration checks passed; no human
UAT remains. The local planning checkpoint is `gsd/v0.2`. No milestone is in flight.

## Next action

The owner requested a fresh context before the next `$gsd-new-milestone`, followed by
`$gsd-autonomous`. Read AGENTS.md, .planning/AUTONOMY.md, .planning/STATE.md and
.planning/PROJECT.md first. Recommended working title: **Compiler-built homebrew
execution**. This is a kickoff recommendation, not an initialized roadmap or a frozen
toolchain decision. Continue phase numbering at 7.

Use focused upstream subagent fan-out to scope an admitted external PowerPC producer,
small original freestanding program, explicit startup/ABI subset and the minimum
additional Gekko instructions it requires. Compare toolchains, producer rights and
reproduction, architectural correctness, adopter value and verification cost; include
an adversarial pass and synthesize a coherent recommendation. Recheck current primary
sources and installed tools; dated v0.2 research is input, not current qualification.
Adopt supported reversible recommendations within the selected milestone and carry
discussion, planning, implementation, checks, reviews, fixes and closeout autonomously.

## Why

v0.2's project-owned mnemonic assembler and ELF/DOL writer establish bounded loading
and independent semantics, but do not establish compiler/EABI/libogc interoperability.
An external producer is the next recorded product step toward useful homebrew.

## Standing preferences and limits

- AUTONOMY.md already records the full discussion/verification boilerplate. The owner
  reaffirmed it for the next milestone: relevant stakeholder lenses, primary sources,
  diminishing-return fan-out, coherent automatic adoption and small flat dependencies.
- Automate useful semantic/integration/E2E/seam/negative checks early; target no human
  UAT. Throwaway probes are welcome; retain CI checks only for recurring value. Inspect
  measured CI/CD critical-path and duplicate work while preserving coverage.
- Preserve independent oracles, provenance, actual sanitizer/private/installed evidence,
  exact inventories, fresh receipts and the configured meaningful CMake regression gate.
- Keep toolchain choice and acquisition evidence explicit. Do not silently equate a
  compiler-produced fixture with general C runtime/libogc, retail boot or hardware accuracy.
- Publication/license/visibility, paid services, physical testing and sibling edits keep
  their existing authority boundaries. No new milestone implementation began in this handoff.

For details only as needed: .planning/LESSONS.md, .planning/RETROSPECTIVE.md,
.planning/milestones/v0.2-MILESTONE-AUDIT.md and docs/qualification.md.
