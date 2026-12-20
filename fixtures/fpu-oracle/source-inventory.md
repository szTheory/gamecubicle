# FPU oracle sources

This records the documents behind the semantics ledger and the contradiction ledger, and the limits
of what they support. It cites sections and facts only; no GameCube hardware was measured for these
rules.

## Manuals

| Short name | Document | Version | Public source |
|---|---|---|---|
| 750CL | IBM PowerPC 750CL RISC Microprocessor User's Manual | version 1.0, 2007-08-08 | <https://fail0verflow.com/media/files/ppc_750cl.pdf> |
| PEM | PowerPC Microprocessor Family: Programming Environments for 32-Bit Microprocessors, MPCFPE32B | revision 3, January 1997 | <https://web.archive.org/web/20170828080058id_/http://www.nxp.com/docs/en/reference-manual/MPCFPE32B.pdf> |

The 750CL manual is an IBM publication read from a third-party mirror. The PEM copy is the Internet
Archive capture of NXP's own URL. Both are public sources cited by section only.

## Sections and tables read

| Manual | Sections and tables |
|---|---|
| 750CL | 2.2.3, 2.2.4, 2.3.1.2, 2.3.1.3, 2.3.4.2, 2.3.4.3, 4.5.8, 5.1.7, Chapter 12, Appendix B, Table 2-36, Table 2-43, Table 2-44, Table 4-7, Table 4-9 |
| PEM | 2.1.4, Table 2-4, Table 2-5, 3.3.1.7, 3.3.4, 3.3.6, 3.3.6.2.2, Table 3-16, 4.2.3.1, D.4.2, D.7 |

Where the research names only a table or a page range, the ledger cites the enclosing chapter and
the note carries the table number and pages.

## Limits

- Facts and section citations only. Manual page images, PDFs and extracted text are not committed.
- No page images, no extracted prose and no manual bytes appear in this repository.
- The resolved rows cite a manual section; the project-defined rows are labelled project policy and
  are never presented as manual facts.
- The stfs overflow result is project-defined pending a clean PEM D.7 transcription or hardware
  evidence; it does not guess +-inf.
- The sqrtf and printf shims claim no instruction and no float formatting.
- The superseded report is named only by the public label v1.6-architecture-report; no planning path
  is cited.
- No GameCube hardware was measured for these rules.
