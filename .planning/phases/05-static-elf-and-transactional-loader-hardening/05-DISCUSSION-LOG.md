# Phase 5 discussion

No repeated milestone interview: owner authorized adopting scoped recommendations and
running autonomously. Phase4 source/results plus upstream independent architecture,
tool/rights, product/test and adversarial reports supply the relevant lenses.

| Decision | Recommendation and practical reason | Alternatives / reopen |
|---|---|---|
| ELF mapping | Reuse normalized plan, static BE PPC PT_LOAD at p_vaddr with narrow p_paddr pairs | General ELF/section/relocation loader adds unselected runtime scope; real producer may reopen policy |
| Metadata | Ignore section table and only known harmless program metadata without following bytes | Reject all metadata unnecessarily narrows fixture; loading sections confuses container concepts |
| Allocation failure | Private compiled-source test variant plus normal production evidence | Public hooks add ABI, host malloc interposition adds platform coupling |
| Campaign | Fixed seed and bounded input/count/work per parser, explicit boundary oracle cases | Unbounded fuzzing lacks a resource/outcome contract; self-agreement is not hardware accuracy |
| Fixture | Original source unchanged; independent ELF map plus shared independent native arithmetic | External toolchain admission only if interoperability becomes acceptance goal |

Stop additional research unless an actual contradiction changes acceptance behavior or a test.
All claims remain local bounded original-fixture evidence, with useful automation first.
