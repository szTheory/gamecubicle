# Phase 5 delta research

Reuse completed upstream ELF ABI/architecture/adversarial research and phase4 execution;
no broad ecosystem pass. Canonical refs are in05-CONTEXT. ELF program-header loading uses
existing gc_plan_add range/overlap/payload and gc_plan_entry complete-code policy; section
metadata is explicitly outside the reader and never dereferenced. This profile's p_paddr
accepted pairs are project policy, not current devkitPPC interoperability evidence.

## Private allocation-test seam
Compile the actual production core sources into a noninstalled test-only variant with a
private allocation macro and bounded deterministic countdown. A separate allocation native
executable invokes private controls; normal homebrew/native consumers keep linking the
normal library. Compare this against platform malloc interposition (host-specific), public
allocator hooks (unnecessary ABI), and global production fault controls (leaks test policy).
Use the private variant; check normal compiled flags/archive lacks controls, and run both
variants with real instrumentation. Zero allocations in reset/inspect is directly observable.

## Validation architecture
Extend normal homebrew inventory with semantic ELF, header/segment/address/metadata negative
matrices and deterministic bounded campaigns. Separate allocation report has exact required
cases for constructor failure, replacement state/reset preservation and no-allocation reset.
Canonical normal and ASan commands remain unchanged; require every CTest/report entry and
all real sanitizer compile/link commands. Negative source/fixture stale receipts fail closed.
