# Release inventory for 0.2.0

The proposed source tag retains the [previous fixture inventory](release-rights-v0.1.0.md).
The changes since 0.1.0 add project code, tests, documentation, workload harnesses,
generated model data and the following two image fixtures.

- `fixtures/fpu-oracle/render/buffer.bin` is the 192-byte scalar image generated
  from [skeeto/mandel-simd](https://github.com/skeeto/mandel-simd/tree/1e9cf34e93cfaa60fba487e722dec2cc33e89ca3)
  under the Unlicense. The independent host build and provenance are recorded in
  [the expectation](../fixtures/fpu-oracle/render/expectation.json).
- `fixtures/fpu-oracle/render/frame.yuyv` is a 768-byte project-derived frame from
  that image. The source distribution includes both files. The owner must approve
  their publication separately from the original local use recorded in
  [workload results](../fixtures/fpu-oracle/workload-results.json).

The Handmade Math subset uses expected values from [Handmade Math](https://github.com/HandmadeMath/HandmadeMath/tree/661fef0893bccfe30342049e848b8d54e7430234)
under CC0-1.0. Both upstream source trees and the compiled workload guests stay local.

The release assets are the core-only Linux x86-64 ZIP and SHA256SUMS. The ZIP
contains the libretro core, launcher, installer, license and notices including
OpenSSL. It excludes game images, workload fixtures, upstream workload sources
and producer tools. The release notes identify the exact source tag.
