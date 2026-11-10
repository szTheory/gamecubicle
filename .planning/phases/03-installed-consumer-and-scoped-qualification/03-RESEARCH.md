# Phase 3 focused integration research

Date: 2026-11-10. Reuse the independently checked CMake install/export guidance
from kickoff and actual native target/tests from Phases 1/2. No new machine
semantics or runtime dependency is needed.

Use GNUInstallDirs and CMakePackageConfigHelpers with target exports, an installed
header and config file using the package's current list directory. Avoid absolute
producer paths or a separate parallel ABI. A copied standalone consumer uses
find_package(GameCubicle CONFIG REQUIRED), imported target location/include path
checks against the exact expected prefix and always-on semantic checks.

Drive installation/relocation/conflicting-import controls from a Python stdlib
helper in a fresh owned temporary directory outside the producer. Disable CMake
user/system package registries and remove ambient include/library/package hints
from the consumer environment. Record a hash of the normal static artifact before
and after installation/relocation. Keep a specifically wrong-prefix negative
control so a generic configure failure cannot masquerade as identity protection.

No Git remote is configured. Existing local actionlint 1.7.12 is available.
The github-workflows skill's ci_monitor.cjs helper was missing at its listed path
and a focused installed-runtime search found no copy. Therefore no remote CI
operation is attempted; official documentation and actionlint support preparation.

Current primary sources checked:
- [CMake importing/exporting guide](https://cmake.org/cmake/help/latest/guide/importing-exporting/index.html).
- [GitHub workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax.md): triggers, jobs, permissions and timeout fields.
- [Official checkout v7.0.1 release](https://github.com/actions/checkout/releases/tag/v7.0.1), pinned commit `3d3c42e5aac5ba805825da76410c181273ba90b1`; checked its official action definition. Use persist-credentials=false and contents:read.
- [Official Ubuntu 24.04 runner inventory](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md): currently lists Clang, Python3 and CMake preinstalled. Pin the OS label rather than the moving ubuntu-latest label. This observation is not a hosted run of GameCubicle.

Use one job with normal then instrumented commands, no package installation,
cache or matrix. Measure local critical path, producer build count, consumer
rebuilds and setup separately; record hosted metrics as unavailable. Rebuilding
the consumer after relocation is required evidence; rebuilding the producer for
the same normal package is redundant. ASan/UBSan is a distinct development build.

## Validation Architecture

PKG-01: independently built installed caller with exact guest semantics and
chosen import identity. PKG-02: moved prefix, old prefix gone, clean new consumer
build, conflicting ambient package and deliberate wrong-prefix refusal.
TEST-04: locally executed identical commands, actual timing receipt, actionlint,
honest unavailable hosted status. DOC-01: self-contained current evidence/limits
and unselected rolling playability path; internal source review checks prose truth.
All prior native/harness and instrumented checks remain required.
