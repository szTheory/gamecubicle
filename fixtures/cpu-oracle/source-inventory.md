# CPU oracle sources

This records the documents behind `inventory.tsv` and `encodings.json`, and the limits of what they
support. Nothing here is a claim about hardware behaviour: no GameCube was measured.

## Manuals

Consulted on 2026-12-14. Both files were downloaded into a fresh directory outside the repository,
their SHA-256 values were checked before reading, and only text extraction was run on them. Neither
extracted text contains a confidentiality marking. No manual bytes, tables or prose are committed;
the repository cites section numbers and facts only.

| Short name | Document | URL | SHA-256 |
|---|---|---|---|
| 750CL | IBM PowerPC 750CL RISC Microprocessor User's Manual, version 1.0, marked Preliminary, 2007-08-08, 620 pages | <https://fail0verflow.com/media/files/ppc_750cl.pdf> | `56085281380c9613494d5a373c42977baf0c386785792cd2ca9c19e805977ecb` |
| PEM | PowerPC Programming Environments Manual for 32-bit implementations, MPCFPE32B, revision 3 | <https://web.archive.org/web/20170828080058id_/http://www.nxp.com/docs/en/reference-manual/MPCFPE32B.pdf> | `dabf57bb4a94349bd1d6247ddb703129ae7833db7f670880241e48e7ca7f94d5` |

The 750CL manual is an IBM publication read from a third-party mirror, because no official IBM
download was found. Using the mirror is a reversible planning choice that was reported to the
project owner. An official copy can replace it through a recorded model amendment. The PEM copy is
the Internet Archive's capture of NXP's own URL.

## Alignment rule

The inventory states that single-register loads and stores to cached RAM succeed when misaligned and
that misaligned `lmw` and `stmw` fault. The 750CL manual supports this:

- section 2.2.2 defines operand alignment and limits the missing hardware support it names to
  floating-point operands;
- section 2.3.4.3 states that the processor has hardware support for misaligned memory accesses and
  that the architecture requires load and store multiple accesses to be aligned;
- section 4.5.6 lists a misaligned `lmw` or `stmw` operand among the alignment exception causes.

The project stops with a memory fault and does not deliver the alignment exception to the guest.

## Instruction names

`manual-mnemonics.txt` holds instruction names only, one per base instruction, from the alphabetical
instruction listing (750CL section 12.2) and the 750CL-specific listing (appendix B.1), with the
record, overflow, link and absolute suffixes removed.

This manual copy has no page, table entry or encoding for the D-form paired-single quantized loads
and stores (`psq_l`, `psq_lu`, `psq_st`, `psq_stu`); it describes only the four indexed forms. The
four D-form names therefore have no name entry and no inventory row. They are not listed, so the
inventory refuses them. The claim that the inventory covers the manual's listing is limited to what
this copy contains.

## Encoding words

`encodings.s` holds one line per inventory sample with encoding `asm`. The words in `encodings.json`
come from the pinned assembler named there (`tools/cpu_oracle_check.py --assemble`). The assembler
checks encodings only: it accepts some forms the inventory refuses, so acceptance says nothing about
admission.

The pinned assembler encodes the `mftb` mnemonic with the extended opcode of `mfspr` (339), not with
the `mftb` encoding of the manual (371). The words recorded for `mftb_tbl`, `mftb_tbu` and
`mftb_other` are therefore the `mfspr` spelling.

## Encoding exceptions

`mcrxr` is admitted and its word is not checked by an assembler. The pinned assembler rejects the
mnemonic at `-mcpu` 750, 604, 603e, 601, 970, pwr4 and 440, each target having first accepted a
control `add` line. The word was composed by hand from the encoding diagram of 750CL section 12.2.
Its entry in `encodings.json` carries `origin` `manual` and `assembler_checked` `false`.

Rows with encoding `none` have no recorded word at all. Any word a model or a test uses for them is
composed from the manuals and is outside the assembler check.

The assembler words in `encodings.json` cover the inventory samples only. `vectors.txt` and
`known-answers.txt` also use other operand values of the same forms, and those words were composed by
the model author. No gate assembles them. Once, before the freeze, the 655 distinct words of this
kind were compared with the pinned assembler (each decoded by the model, or spelled by hand where the
model refuses it, then assembled): 653 were equal. The other two, `7c6e42e6` and `7c6102e6` in the
`mftb_other` refusal vectors, use the manual's `mftb` extended opcode (371), which the pinned
assembler does not emit. They are not assembler-checked, and their vector lines carry no `origin`
field because the row's encoding is `asm`.

## Author read list

The model, vectors and known answers were written on 2026-12-14 by a separate agent in a fresh
directory that held only these three inputs.

| Input | SHA-256 |
|---|---|
| `inventory.tsv` | `58c155319122154412e53e9121472c016502acc232357ab0c52ee0c58c36bcdf` |
| `ppc_750cl.pdf` | `56085281380c9613494d5a373c42977baf0c386785792cd2ca9c19e805977ecb` |
| `MPCFPE32B.pdf` | `dabf57bb4a94349bd1d6247ddb703129ae7833db7f670880241e48e7ca7f94d5` |

The author reported reading the three inputs and files it created, and opening no URL. It extracted
text with `pdftotext -layout` and searched it with `grep`, `sed`, `awk` and small Python scripts.
`tools/cpu_reference.py`, `vectors.txt` and `known-answers.txt` were first committed as the author's
unmodified output. That the known answers were derived by hand is the author's claim and was not
verified.

Independence is partial. The author is the same model family as the implementer, its isolation was
by instruction with no sandbox, and its context already held this project's instruction files and
memory index, which it reported and said it did not act on. It also reported that it did not read
every instruction page, so some plain logical and store rules rest on listings, summary sections and
its background PowerPC knowledge.

## Author-proposed policies

- `project_proposed_xer_reserved_zero`: XER keeps mask 0xE000FF7F (PEM 2.1.5 leaves reserved bits
  implementation-dependent).
- `project_proposed_bo_z_ignored`: BO z bits are ignored (PEM 4.2.4.2 says they should be clear).

## Pre-freeze resolutions

One correction round, on 2026-12-14. The inventory given to the author in this round has SHA-256
`a3d4442d66039a5983a5a54c379e1bf8de90ff1d1001fd8128a46951a47b3364`.

| Disagreement | Who was right | Section | Fix |
|---|---|---|---|
| The inventory made `dcbt` and `dcbtst` fault on an unmapped address. | Author | 750CL 3.4.2.1 and 750CL dcbt description: a no-op without a valid translation | Policy line and both rows changed |
| LR is written by an untaken branch with LK set: the text says so, the pseudocode layout suggests otherwise. | Model, following the text | PEM 4.2.4.2 | None; treated as stated by the manual |
| The manuals allow a misaligned or multiple access to be partly done at a protection boundary. | Inventory | PEM 3.1 | None; the contract already requires no change on a fault |

The author reported that both manuals support the two alignment policy lines: 750CL 2.2.2, 2.3.4.3
and 4.5.6; PEM 3.1.1 and 6.5.6.
