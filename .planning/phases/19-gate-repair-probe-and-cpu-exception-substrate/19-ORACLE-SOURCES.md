# Phase 19 oracle source log (ORACLE-01)

Reading log for `tools/irq_reference.py`. Kind of record: newly executed evidence (the tables were
read for this plan); each row says what was taken. Source count per fact is documentation
consistency of two manuals of one processor family, not hardware evidence. Both manuals describe the
PowerPC 750 family, not the console's own processor (whose manual is not public); every rule they do
not fix is labeled project-defined and hardware-unverified in `tools/irq_reference.py --labels`.

Authoring discipline: no file under `.planning/research/` was opened and no file of `src/` or any
test was read while the oracle was written. The only repository inputs were the header comment of
`fixtures/irq-probe/guest.c` (algorithm, constants), the public project profile documents (capability
sums, model clock, time-base read rule) and the locked requirement literals (used only as the
equality targets of the rebuilt masks, never as their source).

## Sources

| Letter | Title and edition | Public location | Retrieved | Facts taken |
|--------|-------------------|-----------------|-----------|-------------|
| A | MPC750 RISC Microprocessor Family User's Manual, MPC750UM/D Rev. 1 (12/2001), 538 pages, SHA-256 `52dd11e0304b42f4ee0a2b108902c1ef9a290673f37521d0eae1ba210f2806be` | https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf | 2026-12-02 | MSR bit numbers and classes (Table 4-4), SRR1 entry copy list (section 4.3.2 step 3), entry MSR settings (Table 4-6), vector offsets (Table 4-2), exception priorities (Table 4-3), SPR numbers (Table 2-48), opcode listing (Table A-2), SPR half swap (Table 2-48 note), decrementer rate (one quarter of the bus clock) |
| B | Programming Environments Manual for 32-Bit Implementations of the PowerPC Architecture, MPCFPE32B Rev. 3 (9/2005), SHA-256 `dabf57bb4a94349bd1d6247ddb703129ae7833db7f670880241e48e7ca7f94d5` | public archive snapshot of https://www.nxp.com/docs/en/reference-manual/MPCFPE32B.pdf (the current NXP address no longer serves it) | 2026-12-02 | rfi page (MSR[16:23, 25:27, 30:31] from SRR1; next address SRR0[0:29] with 0b00), external interrupt register settings (Table 6-12), decrementer register settings and semantics (Table 6-17, 2.3.13, 6.5.9), interrupt priorities (Table 6-4), MSR table (Table 2-9) |
| C | header comment of the probe guest `fixtures/irq-probe/guest.c` (file SHA-256 prefix `f09b93f21e17fe2e`) | this repository | 2026-12-02 | PI mask constants (bit 3 and bit 8, store 0x108, SI acknowledge 0x100), decrementer arm value 0x00F00000, DI constants, mailbox and state layout, handler algorithm in words (no guest SRR access, so no guest-observed entry SRR0 is modeled) |
| D | public project profile documents `docs/homebrew-vi-profile.md` and `docs/homebrew-si-profile.md` | this repository | 2026-12-02 | 3 ticks per retired instruction, time base is ticks over 12, a time-base read sees the value before the reading instruction, capability sums 7, 1543, 7719 and 7735 |
| E | REQUIREMENTS CPU-02 to CPU-04 and the phase CONTEXT (locked literals 0x87C0FFFF, 0x4EF36, 0xFF73; GC_CAP_INTERRUPT 8192, sum 15927) | this repository | 2026-12-02 | equality targets of the rebuilt masks and capability tags only; not a derivation source |

Superseded for the guest revision (owner decision R-01, plan 21-03.1): the file digest prefix quoted in row C above is superseded by the comment edit of the revised guest source; the current digests are in fixtures/irq-probe/gate-decision.json.

## Per-fact table

| Fact | Value | Source count | Sources | Label |
|------|-------|--------------|---------|-------|
| MSR bit numbers POW 13, ILE 15, EE 16, PR 17, FP 18, ME 19, FE0 20, SE 21, BE 22, FE1 23, IP 25, IR 26, DR 27, PM 29, RI 30, LE 31 | value is 1 shifted by (31 minus the number) | 2 | A, B | architecture-fact |
| SRR1 entry copy list | bit 0, bits 5-9, bits 16-31 | 2 for bits 16-23, 25-27, 30-31 (A and B), 1 for bit 0, 5-9, 24, 28, 29 (A) | A, B | architecture-fact; conflict recorded below |
| Entry MSR cleared bits | POW, EE, PR, FP, FE0, SE, BE, FE1, IR, DR, PM, RI; LE takes ILE; ME, ILE, IP unaltered | 2 (PM only in A) | A, B | architecture-fact |
| rfi restore list | bits 16-23, 25-27, 30-31 | 1 | B (A states only that rfi copies SRR1 back) | architecture-fact |
| Vector offsets | 0x500 external, 0x900 decrementer | 2 | A, B | architecture-fact |
| Vector base | cached alias 0x80000000, not the physical IP base | 0 | project | project-defined, hardware-unverified |
| SRR0 on entry | address of the instruction that would run next | 1 | B (A defers to B) | architecture-fact |
| EE gates external and decrementer | EE=0 delays recognition | 2 | A, B | architecture-fact |
| Priority | external before decrementer | 2 | A (4 over 6), B (5 over 6) | architecture-fact |
| External request survives entry | line level stays until the source drops it | 2 | A section 4.5.5, B 6.5.5 | architecture-fact |
| DEC request | signaled when bit 0 changes 0 to 1; one pending; cancelled when taken | 2 | B, A (Table 4-2) | architecture-fact |
| SPR numbers | SRR0 26, SRR1 27, DEC 22 | 2 | A, B | architecture-fact |
| Opcodes | mfmsr XO 83, mtmsr XO 146, mfspr XO 339, mtspr XO 467, rfi 19 / XO 50 | 2 | A, B | architecture-fact |
| Model clock | 3 ticks per retired instruction, time base ticks/12 | 1 | D | project-defined |
| DEC anchor | time base before the writing instruction | 1 | D (time-base read rule) | project-defined |
| DEC write does not cancel a latched request | | 0 | none | project-defined, hardware-unverified |
| DEC sign-bit write refused | | 0 | none | project-defined, hardware-unverified |
| DEC reset value | 0xFFFFFFFF | 0 | none (B says all zeros) | project-defined, hardware-unverified |
| Refused MSR bits | PR, POW, SE, BE, IP, ILE, LE | 0 | none | project-defined, hardware-unverified |
| SRR1 refusal at rfi | any refused bit set | 0 | none | project-defined, hardware-unverified |
| Reserved-bit masking by mtmsr | | 0 | none | project-defined, hardware-unverified |
| Delivery latency and entry cost | zero ticks, zero retired | 0 | none | project-defined, hardware-unverified |
| MSR reset value | 0 (B also gives all zeros) | 1 | B | project-defined |

## Source conflicts and unsourced facts

- SRR1 copy list: A (processor manual) copies bits 5-9 and 16-31 and, through Table 4-4 note 1, bit 0;
  B lists only 16-23, 25-27 and 30-31. The oracle takes A's list for the entry mask. The difference is
  harmless to the model because reserved bits are masked to zero on every MSR store, so only bit 29 (PM,
  a 750-specific bit) is visible: A copies it, B does not mention it. Recorded as a source conflict, not a
  value adjusted to match anything.
- rfi restore list: only B lists the bits; the oracle's restore mask therefore excludes PM (bit 29), so an
  MSR with PM set keeps it across rfi. One source.
- DEC reset: B gives all zeros; the project uses 0xFFFFFFFF so a fresh machine has no near deadline.
  Project-defined, hardware-unverified.
- No table fixes: what a DEC write does to an already latched request, the refused sign-bit write, the
  refused MSR bit set, SRR1 garbage at rfi, delivery latency, the cached-alias vector base and the line
  test seam. All are project-defined and printed by `--labels`.
- The processor manuals are for the 750 family. The console CPU is related but its own manual is not
  public, so nothing here is a hardware claim.
