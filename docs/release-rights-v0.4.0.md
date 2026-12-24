# Release inventory for 0.4.0

The [0.3.0 inventory](release-rights-v0.3.0.md) covers inherited code,
fixtures and notices. This candidate adds project-authored source, tests,
documentation and deterministic data under Apache-2.0. The [rules and
provenance](../fixtures/vector-relay/rules.md) identify the generator,
independent oracle and word checks.

The source includes two original DOLs. The 4,736-byte timing probe has
SHA-256 `7eefb514aa30c698d05cf1d6dfad5e744dfd2b1247a18f6135937eb418f1faad`.
The 7,872-byte game has SHA-256
`1c2d21d73b03721866c35b5119aa0e06bb1f708e782af0dc4347540a122b4c5e`.
The source includes their instruction inventories and raw expectations.
The [play instructions](vector-relay.md) use the latter DOL separately.
The 2048 DOL, its upstream source and locally admitted workloads stay local.

The Linux x86-64 core-only ZIP contains the shared core, launcher, installer,
ES-DE system entry, core metadata, README, SHA256SUMS, project license and
libretro and OpenSSL notices. The ZIP excludes all guest images and fixtures.
The exact source and release assets require owner approval.
