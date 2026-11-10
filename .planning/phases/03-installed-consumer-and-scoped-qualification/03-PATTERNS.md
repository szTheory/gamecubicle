# Phase 3 patterns

Use existing CMakeLists.txt target include interfaces and standard CMake package
exports; no current consumer target exists. New consumer/CMakeLists.txt and main.c
are a standalone public caller analogous to tests/native_api.c without importing
its helpers/header fixture. A new tools/package_check.py follows check.py's bounded
subprocess and fail-closed result style; canonical orchestration remains check.py.
CI runs its existing normal/sanitizer commands. Public evidence documentation
follows docs/synthetic-profile.md's claims/limits and cites official sources.
