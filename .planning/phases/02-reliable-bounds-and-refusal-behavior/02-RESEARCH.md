# Phase 2 implementation research reuse

Date: 2026-11-10. No new hardware or dependency decision is needed. Reused the
independently checked Phase 1 research, actual core/test/harness implementation,
its review fix and goal verification. A fresh native Clang C17 program compiled
and ran with `-fsanitize=address,undefined`; this only establishes runtime
availability, not instrumented guest qualification.

Use validation-before-copy for gc_load, then reset from the owned image. The
native API never exposes a pointer to its internal image/RAM, so valid caller
image storage cannot alias those arrays under the existing host pointer contract.
Create can share the same validation helper; no additional allocation on load.
Test rejected load on both completed/faulted and partially executed machines,
then reset to prove the original retained image was not silently overwritten.

Capabilities should identify the implemented synthetic route, bounded progress
and inspection. A query/requirements check can refuse unavailable bit flags
without inventing firmware/AV/device operation stubs. Reject unknown/invalid
mask requests explicitly and leave state/outputs unchanged. Document that an
availability check does not execute an operation.

Use the public snapshot helpers to compare two machines through interleaved
run/load/reset/refusal operations. Bounded fixed-seed generated input should
vary valid/invalid lengths, NULL and large-size refusal, guest instruction bytes
and inspect ranges while always providing accessible host memory. Do not turn
native pointer contract violations into an emulator security claim.

Factor strict JSON decoding and wrong-control validation in the existing Python
stdlib harness. Independently exercise child exit, missing executable, empty or
malformed output and a short deadline with a real sleeping host double. Keep
timeouts much shorter than a minute and cleanly reap the direct child. CTest and
native report failures remain distinct from deliberate expected rejections.

Use target-scoped compiler/link sanitizer flags behind an option; run the same
Release/NDEBUG C evidence under instrumentation in its own build directory.
No full host/compiler Cartesian matrix, fetched runtime or cache is justified.
The canonical command should include harness regression controls; expose the
instrumented variant explicitly. Current local CMake and Clang are available.

Primary references already checked in kickoff/Phase 1: [Clang ASan](https://clang.llvm.org/docs/AddressSanitizer.html),
[Clang UBSan](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html),
[CTest](https://cmake.org/cmake/help/latest/manual/ctest.1.html), and
[C standard draft](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf).
No new external version or target hardware claim is derived here.

## Validation Architecture

CORE-05: interleaved independent machines. CORE-06: supported flags and explicit
unavailable/unknown requests. SAFE-01/02: malformed length and range inputs,
live-load preservation including future reset, caller-output sentinels.
SAFE-03: real bounded guest loop and host-double subprocess timeout/reap.
TEST-02: strict invalid report/control/guest/harness fault discrimination.
TEST-03: complete native suite plus bounded input campaign under ASan+UBSan.
Commands and test names are settled in planning, using tools/check.py as baseline.
