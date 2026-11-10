# Phase 2 patterns

Extend src/machine.c and its existing public header; gc_create/reset are the
closest analogs for owned transactional load, gc_read_* for output preservation,
and gc_advance for bounded refusal. Reuse tests/native_api.c's snapshot and
from_words helpers rather than inspect private state. Extend tools/check.py's
explicit named inventory and strict fail-closed checks; a new host-side harness
control test can import these pure helpers. CMake target options belong beside
the current strict-C17/private warning configuration. No parallel file ownership
or independent new subsystem is needed.
