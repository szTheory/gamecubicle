# Phase 6: Installed homebrew route and scoped qualification - Pattern Map

**Mapped:** 2026-11-10  
**Files/work areas analyzed:** 6 likely modifications  
**Close analogs found:** 5 / 6; the bounded file-reader behavior is new

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `consumer/main.c` (zero-arg compatibility plus explicit DOL/ELF file mode) | utility / consumer | file-I/O, request-response | same file's synthetic route | role-match; file-reader behavior is new |
| `consumer/CMakeLists.txt` (retain standalone imported-target boundary) | config | request-response | same CMake file | exact |
| `tools/package_check.py` (fixture copying, hashes, route/control executions, receipt) | utility/test | file-I/O, batch | same package helper | exact for install/relocation and receipt flow |
| `tools/check.py` (expanded receipt/freshness inventory and cost record) | test/utility | batch | same canonical checker | exact |
| `README.md`, `docs/qualification.md`, `docs/homebrew-profile.md` | utility/docs | transform | same documents | exact for scope, evidence, reproduction and limits structure |
| `.github/workflows/check.yml`, `.planning/config.json` (canonical command/measurement statement) | config | batch | same workflow/config | exact |

## Pattern Assignments

### Installed C consumer

**Analogs:** `consumer/main.c:1-40` and `consumer/CMakeLists.txt:14-34` (tracked).

- `consumer/main.c:5-8,12-36` keeps the synthetic guest words and literal result expectations in the adopter, then exercises only the public API and emits an exact success line. Preserve its zero-argument semantics and output exactly. Add an explicit two-path mode that reads DOL and ELF using only C standard-library file calls and installed API declarations; assert the profile/capabilities, startup, independent mailbox/register/decoy expectations, bounded 64-step idle behavior, and copy/reset behavior from separately written literal expectations.
- Bound each demonstration file read to **512 bytes** and reject missing, over-limit, or wrong-container paths with specific status/diagnostics. The core continues to accept its existing 32 MiB API cap; filesystem access stays in the consumer. Do not include producer-generated fixture headers or test helpers in this project.
- `consumer/CMakeLists.txt:14-34` resolves `GameCubicle::gamecubicle`, checks selected prefix, and compiles only `main.c` as strict C17. Keep that minimal two-file standalone project and rely on the imported public target/header/archive; do not add producer include/build paths.

### Temporary fixtures and two-build package proof

**Analogs:** `tools/package_check.py:54-78,84-109,110-142` and `tools/build_dol.py:171-197` (tracked).

- `package_check.py:84-94` owns a temporary workspace outside the producer tree, copies consumer sources, installs once, and keeps the old prefix isolated for relocation. Copy the already admitted `generated/original-dol.dol` and `generated/original-homebrew.elf` into a separate caller-owned fixture directory under this workspace, outside producer/source/build/install-prefix/consumer-source/consumer-build paths. Never install fixtures or read from a repository path at runtime.
- `tools/build_dol.py:171-197` names both generated products and records their exact product digests in the homebrew admission. Revalidate generation/admission, then hash the copied inputs against the recorded DOL/ELF product digests before each positive prefix run; put those input identities in the package receipt.
- `package_check.py:110-126` is the existing consumer build/identity/output seam. Retain its imported archive and actual compiled-header path/hash checks and conflicting-discovery control, then run the zero-argument synthetic mode and explicit DOL/ELF mode against the initial and relocated installs. Require exact route output lines for all three routes at both prefixes.
- Preserve exactly two fresh consumer builds: one for the initial prefix, one after moving the prefix and confirming the old prefix is absent. Reuse the first built executable for missing-file and wrong-container controls for both formats; these controls must not trigger another consumer build or install cycle.

### Negative controls, exact receipts, and freshness

**Analogs:** `tools/package_check.py:18-19,30-38,127-142`; `tools/check.py:254-260,345-412,527-544` (tracked).

- The current package helper's `REQUIRED` set (8 evidence names) is checked exactly before writing a sorted receipt, and the canonical checker independently checks the same set, receipt length, hashes, and `consumer_builds == 2`. Extend both inventories together for initial/relocated DOL and ELF outcomes, DOL/ELF fixture identities, and the missing-input and wrong-container control families. Keep missing or partial route evidence fatal.
- `tools/check.py:254-260` already supports separated stdout/stderr and reaps bounded child processes; `:509-518` uses it for exact negative-control exit/marker checks. The package helper currently merges streams in `command()` (`tools/package_check.py:30-38`); use separated streams for intentional consumer failures and require their exact exit code, stderr marker, and expected partial stdout so arbitrary crashes cannot pass.
- `tools/check.py:345-360` binds source/artifact digests, while `:368-412` rejects stale sources and missing products with isolated copies before package validation. Add the updated consumer, helper, relevant documentation and workflow/config inputs to source freshness, and retain product/build/test/artifact identities. Remove old package receipts before validation as `canonical()` already does at `:452-455`.
- Keep the existing wrong-prefix refusal and private-control exclusion checks in `package_check.py:95-103,134-140`; caller fixtures must remain external temporary inputs and private allocator symbols/files must stay absent from the installed package.

### Documentation and CI measurement

**Analogs:** `README.md:7-30,51-66`; `docs/qualification.md:3-20,22-32,47-76`; `docs/homebrew-profile.md:104-156,158-183` (tracked).

- README currently describes only synthetic semantics and says DOL/ELF loading is unqualified (`README.md:51-57`). Update it to state that the local installed consumer executes the project-authored DOL and static ELF subset, and link to the detailed contract/evidence while retaining limits on external producers, retail boot, hardware behavior, and release status.
- `docs/qualification.md` is the self-contained result, reproduction, evidence inventory, local cost/CI, and limitations report. Extend its package evidence with exact project-authored DOL/ELF behavior before and after relocation, the copied fixture hashes, negative input controls, and rights/oracle limits. Keep consumer build count at two and producer builds at zero in package helper; refresh local timings from canonical receipts rather than presenting historical Phase 4/5 measurements as current. Hosted execution remains unavailable.
- `docs/homebrew-profile.md:136-156` currently defers installed new-route evidence to Phase 6. Replace that deferral with the exact consumer command/mode and the boundary between the 512-byte demonstration reader and 32 MiB core cap. Keep the DOL/ELF subset, refusal/reset, source provenance and unqualified interoperability limits explicit.
- `.github/workflows/check.yml:22-25` already runs the normal and real sanitizer canonical commands in one job; `.planning/config.json:57` names the same regression command. Preserve that single prepared lane and validate workflow syntax locally with the configured actionlint where available. Record only observed local stage/build counts; do not describe a hosted run or provision a provider.

## Shared Patterns

### Prove the installed public boundary

**Sources:** `consumer/CMakeLists.txt:14-34`; `tools/package_check.py:104-126`.  
Build the consumer only from copied consumer files against the selected installed imported target; verify compiled header and archive identities before trusting semantic output.

### Treat fixture paths as caller-owned evidence

**Sources:** `tools/package_check.py:84-94`; `tools/build_dol.py:171-197`.  
Copy generated products outside all producer and consumer build/prefix trees, verify their admission hashes, pass explicit paths, and keep runtime fixture assets out of the installation.

### Make every package outcome exact

**Sources:** `tools/package_check.py:18-19,127-142`; `tools/check.py:527-544`.  
Require every prefix/format result, fixture identity, and negative-control family in both the helper evidence set and canonical receipt validator; retain exactly two consumer builds.

## No Analog Found

| File/role | Reason |
|---|---|
| `consumer/main.c`: bounded external-file DOL/ELF mode | Current consumer has only a zero-argument embedded synthetic guest. Extend it with the explicit caller-owned file mode while retaining the existing path/output; no external-file consumer mode exists. |

## Metadata

**Analog search scope:** `consumer/`, `tools/`, `README.md`, `docs/`, `.github/workflows/`, and `.planning/config.json`.  
**Tracked-source check:** Every named analog is git-tracked.  
**Pattern extraction date:** 2026-11-10.
