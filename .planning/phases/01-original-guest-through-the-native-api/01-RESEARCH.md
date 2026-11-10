# Phase 1: Original guest through the native API — Research

**Researched:** 2026-11-09  
**Domain:** Portable C17 guest interpreter and deterministic native API  
**Confidence:** MEDIUM

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

### Implementation Decisions
- The owner selected the recommended three-phase diagnostic milestone with
  "follow ur recs". Routine reversible implementation choices are delegated by
  AUTONOMY.md. This is the recorded resolution of the kickoff milestone gate.
- Name the synthetic route explicitly. It has a deliberately defined initial
  state, no retail reset/boot claim and no selected region, firmware or video mode.
- No firmware, games, external SDK/runtime or protected fixture bytes are needed.
- Use a small single-threaded interpreter as correctness baseline; research a
  minimal integer/conditional-branch/aligned-big-endian-load-store subset against
  the public base PowerPC reference. Reject unsupported encodings honestly.
- Use original documented literal instruction generation to avoid an external
  cross-compiler dependency for this diagnostic. Expected arithmetic/mailbox
  results must be derived independently from decoder implementation.
- Use explicit initial registers, bounded RAM, entry and completion state.
  Synthetic completion is part of the profile, not a fabricated guest instruction.
- Expose retired-instruction budgets/results, not hardware cycles. A caller can
  split execution without changing semantic results. Define zero/excessive work,
  guest faults, output writes, content lifetime and reset behavior precisely.
- Keep memory inspection separate from guest execution accesses. The machine
  owns copied content/state; host files, clocks, devices and presentation stay out.
- Use explicit C17, CMake/CTest and project-owned always-on C checks. Avoid runtime
  third-party dependencies. Validate the actual local toolchain; do not turn the
  research host matrix or CMake floor into unsupported qualification claims.
- Provide one canonical check from the first executable slice. It must require
  a named test inventory, reject empty/skipped evidence and exercise a deliberately
  wrong-result control under optimized/NDEBUG builds.
- Document profile/source/generator/tool/digests/rights and oracle ancestry. No
  project license or redistribution grant is selected by creating original code.
- LibFuturo work is a fit assessment, not adoption. If a public reviewable contract
  remains unavailable, record that limit and preserve the native machine boundary.

### the agent's Discretion
Exact API names, RAM size, addresses, minimal opcode subset, CMake floor, fixture
encoding and test names are reversible choices to settle from focused research.
Do not introduce unsupported device APIs merely to return success or build a bridge.

### Deferred Ideas (OUT OF SCOPE)
Full Gekko/FPU/paired-single/MMU/cache/device execution, DOL/ELF/libogc startup,
GX/VI, audio, controllers, disc/firmware, media/state and playable software remain
outside Phase 1. Preserve the rolling roadmap toward those capabilities.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research support |
|---|---|---|
| GUEST-01 | Exact synthetic state and subset | Profile proposal below |
| GUEST-02 | Reproducible original bytes and independent oracle | 13 literal words; arithmetic oracle |
| GUEST-03 | Integer, branch, aligned big-endian load/store | Narrow opcode profile below |
| GUEST-04 | Unsupported result includes guest location | Return unsupported status and fault PC |
| CORE-01 | Ownership, lifecycle, content lifetime | Copy input on create; reset from owned image |
| CORE-02 | Finite budget and exact progress | 4,096 per-call ceiling recommendation |
| CORE-03 | Side-effect-free inspection | Separate register/RAM query functions |
| CORE-04 | Repeatable split advances; counts are instructions | Fixed logical fixture and semantic comparisons |
| PKG-03 | Explicit C17 workflow and tool evidence | Installed local toolchain observations |
| FIT-01 | LibFuturo fit assessment, adoption unqualified | Preserve existing research conclusion |
| TEST-01 | Required inventory, no empty/skipped run, NDEBUG | See 01-VALIDATION.md |

Descriptions are abbreviated from [REQUIREMENTS.md](../../../.planning/REQUIREMENTS.md); Phase 1 maps these IDs in [ROADMAP.md](../../../.planning/ROADMAP.md).
</phase_requirements>

## Summary

**Recommendation:** a small single-threaded C17 interpreter with a named synthetic profile, 4 KiB RAM at `0x00010000`, copied guest bytes, and explicit completion PC `0x00010034`. These exact profile values and a 4,096-instruction per-call ceiling are recommendations, not hardware facts. The profile must identify itself as synthetic direct entry and report retired instructions, never cycles.

### Architectural Responsibility Map

| Capability | Primary tier | Rationale |
|---|---|---|
| Guest execution, RAM and registers | Native library / machine core | Deterministic state belongs to the embedded machine. |
| Bounded advance and result reporting | Native C API | Caller supplies work budget; core returns exact retired work. |
| Fixture generation and semantic checks | Development harness | Keep generator/oracle outside the decoder implementation. |

### Standard Stack

| Component | Recommendation | Evidence |
|---|---|---|
| Core | C17, no runtime third-party dependency | Locked in context; greenfield project. |
| Build/test | CMake + CTest; no floor selected here | Locked in context; use named inventory and always-on C checks. |
| Fixture generator | Python standard library, development-only | Local Python 3.9.6 observed; no package install. |
| Local host tools | Apple Clang 21.0.0; CMake 4.4.3 | Version commands observed on research host; not a support matrix. |

No external package is recommended for installation, so package-legitimacy audit is not applicable. Context7 was unavailable; the narrow CPU research used the linked primary manual.

## Instruction and Fixture Proposal

NXP's [MPC750 RISC Microprocessor Family User's Manual](https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf) is a family reference, not a Gekko manual. It gives D/B/I/XO field layouts and opcode values in Appendix A, Tables A-31–A-36 (printed pp. A-5–A-10); signed immediate compare in §2.3.4.1.2 (p. 2-40); default big-endian order and natural operand alignment in §2.3.2.2 (p. 2-35); 32-bit unsigned EA arithmetic/wrap in §2.3.2.3 (p. 2-36); and word-aligned branch addresses in §2.3.4.4.1 (p. 2-54). The manual does not qualify Gekko behavior or spell out the BO truth table.

| Instruction | Restrict to | Encoding evidence |
|---|---|---|
| `addi`, `addis` | D-form, signed immediate; `RA=0` uses zero | Appendix A, Table A-34 |
| `ori` | D-form, zero-extended immediate | Appendix A, Table A-34 |
| `add` | XO-form opcode 31, XO 266, `OE=0`, `Rc=0` | Appendix A, Table A-39 |
| `lwz`, `stw` | D-form, no-update; aligned, in-range word only | Appendix A, Table A-34; §§2.3.4.3.3–.4 |
| `cmpwi` (`cmpi`) | CR0, `L=0`, signed immediate | §2.3.4.1.2; Appendix A, Table A-34 |
| `b` | I-form, relative, `AA=0`, `LK=0` | Appendix A, Table A-31 |
| `bc` | B-form, `AA=0`, `LK=0`; recommend only `BO=4`/`12` (CR false/true), no CTR decrement | Appendix A, Table A-32; BO meaning remains `[ASSUMED]` pending a targeted 32-bit PowerPC reference check |

Treat all other encodings/forms as unsupported at their PC. The aligned-only memory rule is this profile's restriction, not a claim about all MPC750/Gekko misaligned behavior. EA arithmetic wraps as unsigned 32-bit PPC arithmetic, then the resulting address must fit the non-wrapping mapped RAM window; do not let host pointer arithmetic wrap. Fetch requires a 4-byte-aligned PC and four mapped bytes.

Original 13-word image, big-endian serialized at `0x10000`:

```text
0000  3CA00001  addis r5,0,1
0004  60A50800  ori   r5,r5,0x0800       ; mailbox = 0x10800
0008  38600005  addi  r3,0,5
000C  38800000  addi  r4,0,0
0010  7C841A14  add   r4,r4,r3            ; loop: sum += n
0014  3863FFFF  addi  r3,r3,-1
0018  2C030000  cmpwi r3,0
001C  4082FFF4  bc    4,2,-12             ; while CR0.EQ is false
0020  90850000  stw   r4,0(r5)
0024  80C50000  lwz   r6,0(r5)
0028  90C50004  stw   r6,4(r5)
002C  48000008  b     +8                   ; skip decoy, reach completion
0030  38E00063  addi  r7,0,99              ; skipped negative-control word
0034  <synthetic completion PC; no guest opcode>
```

The manual establishes these instruction formats/opcodes, but the BO values and operation pseudocode above are standard-PowerPC inferences, not Gekko verification. Oracle: `5+4+3+2+1=15`; therefore `r3=0`, `r4=r6=15`, `r7=0`, and words at `0x10800` and `0x10804` are both `0x0000000F` (big-endian bytes `00 00 00 0F`). The executed path retires exactly 28 instructions: 4 setup + 5×4 loop + 3 memory + 1 branch. The decoy and synthetic completion do not retire. This expected result is derived from the written sequence, not the decoder.

## API and Failure Boundaries

`[ASSUMED]` Recommend create-time validation then synchronous copy of the 13-word image; callers may release input after successful creation. Reset zeroes RAM, recopies the owned image, restores declared GPR/CR state and entry PC, and clears results. Destroy frees machine-owned storage. Inspectors copy registers/bytes out without executing guest accesses.

`[ASSUMED]` Advance with budget zero returns `BUDGET_EXHAUSTED`, retired `0`, no state change. Reject budgets above 4,096 before execution. Count only fully completed instructions; an unsupported opcode reports its PC and retires zero for that instruction. An invalid/misaligned/out-of-range `lwz`/`stw` faults before register/RAM side effects and is not retired; earlier instructions from that call remain committed. Check synthetic completion before fetching so reaching `0x10034` returns complete without inventing an instruction.

Retired-work bounds do not guarantee a wall-clock deadline. Preserve the existing LibFuturo finding: the GameCube contract remains unqualified; assess in documentation and keep the native API independent ([SUMMARY.md](../../../.planning/research/SUMMARY.md)). Do not add a bridge or claim adoption.

## Common Pitfalls

- MPC750-family agreement is not Gekko qualification; FPU/paired-single, MMU/cache, timing, boot, GX/VI and devices remain out of scope.
- Do not treat instruction count as cycles, or repeatability as correctness.
- C signed overflow and host-endian pointer casts can corrupt guest semantics; use `uint32_t`, explicit byte assembly, checked/widened bounds, and always-on checks.
- An unsupported encoding must fault explicitly; no silent no-op or fabricated success.
- A project-owned generator still needs source/binary digests, tool version, rights, and independent oracle provenance. No digest exists yet.

## Environment Availability

| Dependency | Available | Version | Use |
|---|---:|---|---|
| Clang | yes | Apple Clang 21.0.0 | C17 host core |
| CMake / CTest | yes | 4.4.3 | build and canonical local check |
| Python 3 | yes | 3.9.6 | optional development-only literal generator |
| Runtime packages | none | — | none required |

No build or test was run during research. No protected content was used.

## Security Domain

Security enforcement is enabled. OWASP [ASVS 5.0.0](https://asvs.owasp.org/) is a web-application standard; apply only relevant concepts to this in-process C library. V2 Validation and Business Logic, V15 Secure Coding and Architecture, and V16 Security Logging and Error Handling apply to checked guest inputs, C bounds/UB, and explicit faults. V3/V4/V5 web frontend/API/file controls, V6–V10 identity/session/authorization/token/OAuth, V12 communications, and V17 WebRTC do not apply to this phase. V11 cryptography and V14 data protection are not used; V13 configuration is limited to the static declared profile. This library is not a security sandbox for hostile native callers.

## Assumptions Log and Open Questions

| Claim | Risk if wrong |
|---|---|
| BO 4 means CR bit false and BO 12 means true without CTR decrement `[ASSUMED]` | Wrong loop semantics; verify against a primary 32-bit PowerPC programming-environments reference before freezing implementation. |
| 4 KiB RAM, addresses, initial state, completion PC, and 4,096 budget ceiling are suitable `[ASSUMED]` | Reversible profile/API choice; adjust before implementation if memory layout needs differ. |
| MPC750 integer subset corresponds to intended Gekko behavior `[ASSUMED]` | Could overstate accuracy; report as subset proposal only and retain Gekko-specific status unqualified. |

## Sources

- [NXP MPC750UM/D PDF](https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf) — instruction formats, integer compare, memory layout/EA and branch alignment as cited above.
- [OWASP ASVS 5.0.0](https://asvs.owasp.org/) — current chapter/version context; applicability is scoped to this native library.
- Project CONTEXT, REQUIREMENTS, ROADMAP, SUMMARY and PITFALLS listed in the project planning tree; read this session.

**Confidence:** architecture/API recommendations MEDIUM; base PPC encoding evidence MEDIUM; Gekko-specific behavior LOW/unqualified. **Valid until:** 2026-12-09 for this stable scoped research.

## Orchestrator recovery

The researcher reported supported findings before its return. Its saved artifacts
were recovered after interruption; no missing completion message is treated as
new evidence. BO semantics remain an explicit implementation precondition.

## Resolved branch option precondition

The orchestrator checked IBM's official [bc instruction reference](https://www.ibm.com/docs/en/aix/7.3.0?topic=set-bc-branch-conditional-instruction).
Its pre-V2.00 BO table specifies `001zy` as condition false and `011zy` as
condition true, without CTR decrement. Choosing z=y=0 gives BO=4 and BO=12.
This resolves the earlier BO assumption for the restricted base-PowerPC subset;
it remains architecture evidence, not Gekko silicon qualification.
