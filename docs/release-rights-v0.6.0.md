# Release inventory for 0.6.0

The [0.5.1 inventory](release-rights-v0.5.1.md) covers inherited code, fixtures
and notices. Version 0.6.0 adds:

- project-authored source, tests, documentation and test data under Apache-2.0,
  including the developer kit and the test images `fixtures/platform/frames.dol`
  and `fixtures/platform/frames-tear.dol`;
- the upstream Anarch source under CC0-1.0, the only third-party work added;
- two images built from that source and the project's platform code:
  `fixtures/anarch/anarch.dol`, which is also a release asset, and
  `fixtures/anarch/anarch-slow.dol`, a test image.

## Owner decision

Recorded 2026-12-28: publish the pinned Anarch source, its license and the DOL
built from it, once the checks pass. No other DOL is covered. This inventory
publishes nothing by itself; the tag and the release are a separate decision.

## Records older than the license

Several admission records under `fixtures/`, and the tools that write them, were
made before the license choice and still say that no project license or
redistribution grant is selected. They describe what that admission granted;
[LICENSE](../LICENSE) governs the project-authored files they cover. The record
of the developer kit, whose platform code is in `anarch.dol`, has been
re-recorded with Apache-2.0.

## The Anarch image

- Upstream: <https://gitlab.com/drummyfish/anarch>, commit
  `6f90562161200682459e772f1dacb747f23c5f95`. The nine files in
  `third_party/anarch/` are unchanged; their digests are in
  [PROVENANCE.md](../third_party/anarch/PROVENANCE.md).
- Image: `fixtures/anarch/anarch.dol`, 133,924 bytes, SHA-256
  `bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5`, as recorded
  in [record.json](../fixtures/anarch/record.json).
- Upstream files: CC0-1.0 ([license](../third_party/anarch/LICENSE)). Section 4a
  of CC0 does not waive patent or trademark rights. The upstream waiver text
  that goes further is quoted in PROVENANCE.md.
- Platform code: `games/anarch/anarch.c`, `devkit/platform.c`, `devkit/libc.c`,
  `devkit/start.s`, `devkit/link.ld` and the headers in `devkit/include/`,
  project-authored under [Apache-2.0](../LICENSE).

## What code is in the image

Checked on 2026-12-30 with the pinned producer (Zig 0.17.1). The rebuilt ELF
converts to the committed DOL byte for byte, so the inspected program is the one
released.

| Symbols defined in the ELF (`nm`) | Count |
|---|---:|
| from `games/anarch/anarch.c` with the upstream headers | 163 |
| from `devkit/platform.c` | 11 |
| from `devkit/start.s` | 2 |
| assigned in `devkit/link.ld` | 3 |
| total | 179 |

Unexplained leftover symbols: 0

`devkit/libc.c` is compiled and handed to the linker, which keeps none of its
functions. Two further checks agree with the table:

- The linker command the compiler driver issues names exactly the four objects
  and no library. Running it again with a link map gives the same DOL bytes, and
  every byte of code and data comes from those objects, apart from 10 bytes of
  alignment padding.
- The compiler read headers from `devkit/include/` and `third_party/anarch/`
  only.

No compiler runtime or C library code is in the image, so it needs no license
text beyond the two above.

## Release assets

- `gamecubicle-core-preview-linux-x86_64.zip`
- `anarch.dol`
- `ANARCH-NOTICE.txt`, with the provenance note, both license texts and the DOL
  digest
- `SHA256SUMS`

The Linux x86-64 core-only ZIP has the same member list as 0.5.1 and holds no
guest image. The source tag, like earlier ones, contains tracked test images,
`anarch-slow.dol` among them; none of those test images is a release asset. The
2048 DOL, its upstream source and locally admitted workloads stay local.
