<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Reuse Phases10–11 exact guest, producer, ISA/nativeAPI/capability/format/oracle and state decisions. No re-research.
- Same2installed/relocated consumer builds gain a surface route accepting caller-supplied admitted ELF; legacyinvocations remain.
- Read all6144guest bytes through installed publicAPI, compare independent literal expectations, then host-export fixed P5 PGM header+3072Ycodes.
- Host PGMraster maps Ycodes directly; no calibratedYUV/physicaldisplay/VI/GX/time claim. No image/coreAPI or video capability.
- Export stays outside core; bounded input/work/output and explicit hostfile errors. Verify fullheader/raster and missing/wrongoutput; no humanUAT.
- Preserve installedheader/archive exactidentity, allcallerfixtureidentities, no producer/private/test/source paths or headers installed.
- Canonical normal/actualsanitizer enforce all legacy+new namedreports/freshness, zerooffline guestproducer. Explicit isolated replay bytecompares, never re-admits; no gratuitous replay if exact producerinputs unchanged and historicalexecutedevidence sufficient for selectedclaim.
- Inspect actualstagecosts/duplicates beforechanges andafterrun. No extra consumerbuild/matrix/cache/dependency without measured need.
- Background/headless automatedapps/tests bydefault; preserve desktopfocus. Foreground requires concrete need+prior explanation+boundedinterval, timeoutalone insufficient.
- Public docs exactfixtureusage/reproduction/evidencelimits/VI-GX prerequisites, no personalpaths/protectedauthority/hardware/hostedclaims. Publication/license/remote/physical/latermilestone gates remain.

### the agent's Discretion
- Small hostCLI/output/error design and source layout matching current consumer; necessary local fixes within abovecontract.

### Deferred Ideas (OUT OF SCOPE)
- Interactivefrontend, actualVI/GX/MMIO/time/input/audio/retailboot and publication.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FB-07 | The existing installed and relocated consumer builds execute the exact caller-supplied ELF through installed header/archive, check every raw byte, and reject identity/input failures. | Add one separate bounded surface route to each existing consumer; use installed `gc_read_memory`, an independent raw-byte oracle, and package fixture/header/archive identity checks. |
| FB-08 | A host demo exports a deterministic PGM luma-code visualization from copied guest output, with exact header/raster and missing/wrong-output controls. | Emit a fixed raw PGM header and direct Y-code raster only after guest completion and raw-byte validation; compare complete output bytes independently. |
| FB-09 | Canonical offline normal and actual ASan/UBSan gates enforce new named inventories/freshness without guest rebuild/download; explicit producer replay byte-compares without re-admission. | Extend existing surface-control and package-proof inventories, source/artifact/report fingerprints and package receipt validation; preserve offline generation and historical replay evidence. |
| FB-10 | Developers can use the exact fixture with honest public qualification and rolling VI/GX prerequisites; measured local costs are reviewed without unsupported hosted, hardware or performance claims. | Update the current qualification/profile/README usage and limits, record observed local stage receipts, and keep hardware, host and hosted-CI qualifications explicit. |
</phase_requirements>

# Phase 12: Installed host output and qualification — Research

**Researched:** 2026-11-10  
**Domain:** Installed C consumer, bounded host-file output, offline qualification  
**Confidence:** MEDIUM

## Summary

Add a distinct headless consumer invocation for the exact caller-supplied surface ELF. The source-of-truth files state:

```c
require(len(data) == 1080 and data[:16] == bytes.fromhex('7f454c46010201000000000000000000'),
        'surface ELF identity')
uint8_t image[1025],bytes[4];size_t size;
const char *reason=read_fixture(path,image,1024,&size);
```

`[VERIFIED: tools/build_surface.py:152-155; consumer/main.c:93-96]` Keep the existing compiled route's 1,024-byte reader intact and give the new route its own exact bound. Run with a total work budget of 4,096, require semantic completion, copy all 6,144 guest bytes through the installed public API, and compare every byte to a literal raw-surface expectation before writing anything. The opened source states the ELF size/identity and current compiled-route reader verbatim above; the independent fixture contract values are quoted below. `[VERIFIED: consumer/main.c:93-103; fixtures/surface/oracle.json:4-25]`

The independent fixture contract is 64×48 pixels, 128-byte rows, `Y0,U,Y1,V` groups, four 12-row bands, baseline luma `[16,80,160,235]`, chroma `128`, expected completion after 1,629 retirements, and a total-work bound of 4,096. The opened source states:

```json
"width": 64,
"height": 48,
"stride": 128,
"group_bytes": ["Y0", "U", "Y1", "V"],
"rows_per_band": 12,
"baseline_luma": [16, 80, 160, 235],
"chroma": 128,
"retired": 1629,
"total_work_bound": 4096,
```

`[VERIFIED: fixtures/surface/oracle.json:4-25]` Use the raw expectation as a source-level oracle, not bytes copied from the guest or PGM exporter. Export the two stored Y samples from each four-byte group directly into a 3,072-byte raster. Emit the fixed header `P5\n64 48\n255\n`; the official Netpbm specification defines raw PGM as P5 plus ASCII dimensions/Maxval and a top-to-bottom binary raster, with one byte per sample below Maxval 256. It recommends the minimal interoperability subset with Maxval 255. `[CITED: https://netpbm.sourceforge.net/doc/pgm.html]` Netpbm defines true PGM gray values with BT.709 transfer semantics, so public copy should call this a direct Y-code visualization and must not claim calibrated YUV conversion or hardware scanout. `[CITED: https://netpbm.sourceforge.net/doc/pgm.html]`

**Primary recommendation:** use `--surface <caller-elf> <new-output.pgm>` as a separate consumer mode; refuse to overwrite an existing destination, report input/output errors on stderr with nonzero status and no success output, and only create the output after guest completion plus every raw-byte check. Verify header and raster independently in the Python package gate. Generate into temporary caller-owned paths during initial and relocated runs, compare both byte-for-byte with the independent PGM oracle and each other, then retain one verified artifact as `build/installed-surface.pgm` and bind its digest in the package/check receipts. This uses the existing two consumer builds and adds no library or runtime dependency.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|---|---|---|---|
| Execute admitted ELF and expose guest RAM | API / Backend | — | The installed native library owns guest execution and public memory reads. |
| Validate surface bytes and create PGM | Browser / Client | API / Backend | This is host consumer work outside the core; no new core image/video contract. |
| Prove installed and relocated behavior | API / Backend | Database / Storage | Python package checks use the actual installed archive/header and caller-owned files, then retain an evidence artifact. |
| Explain fixture and limits | CDN / Static | — | README/profile/qualification text is static public evidence. |

The tier names follow the general map; the important boundary is that filesystem and presentation work stay in the host consumer, while `gc_read_memory` remains the machine observation seam. `[VERIFIED: consumer/main.c:93-130; .planning/ROADMAP.md:43-56]`

## Standard Stack

The consumer's source sets its language mode explicitly:

```cmake
set_target_properties(gamecubicle_consumer PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
```

`[VERIFIED: consumer/CMakeLists.txt:32-34]`

| Existing component | Version | Purpose | Recommendation |
|---|---:|---|---|
| C consumer and installed public archive/header | C17 | Execute exact caller-owned ELF, check copied guest bytes, write fixed host output | Keep the route in `consumer/main.c` and use the existing installed package. `consumer/CMakeLists.txt` already selects strict C17. `[VERIFIED: consumer/CMakeLists.txt:32-34]` |
| C standard I/O | Existing libc | Bounded input and fixed output | Use explicit read/write/close error checks. No image library is needed for a fixed P5 header and byte raster. |
| Python standard library | 3.14.4 observed | Package output oracle, identity and receipt controls | Extend the existing package checker and surface-control code; add no third-party package. `[VERIFIED: environment version probe; README.md:11-12]` |
| CMake / CTest | 4.4.3 observed | Existing build and named normal/sanitizer validation | Preserve the current canonical commands and exact inventories. `[VERIFIED: environment version probe; .planning/config.json:26,50]` |

No external package is recommended, so the package-legitimacy audit does not apply.

## Architecture Patterns

```mermaid
flowchart LR
  ELF[Caller-owned admitted ELF] --> Bound[Exact bounded file read]
  Bound --> Run[Installed archive: create and bounded advance]
  Run --> Copy[Installed public memory read]
  Copy --> Raw[Compare every raw byte to literal oracle]
  Raw --> Y[Copy stored Y codes only]
  Y --> PGM[Write fixed P5 file]
  PGM --> Check[Independent full-file oracle]
  Check --> Keep[Retain verified local build artifact]
```

| Pattern | Use | Avoid |
|---|---|---|
| Separate consumer route | Add the surface route before legacy argument dispatch, leaving zero-argument and existing file modes intact. | Raising the old compiled route's bound or reinterpreting its arguments. |
| Read/execute/copy/compare/export | Complete bounded guest work, verify the completion marker, copy and validate all raw bytes, then create the host file. | Starting a host file before semantic success or using the guest output as its own oracle. |
| Minimal P5 output | Fixed ASCII header plus direct stored-Y raster; fixed dimensions keep output size bounded. | General image parsing, color conversion, host display, or a new graphics dependency. |
| Existing package proof | Run the same two compiled consumers against the same archive/header before and after prefix relocation; use distinct new output paths and compare complete bytes. | New build matrix, duplicate consumer build, or package proof that depends on the future output before it is generated. |

The Netpbm fixed header/raster structure is documented by its [official format specification](https://netpbm.sourceforge.net/doc/pgm.html). Direct Y-code meaning is a project visualization choice, not an assertion that it is calibrated PGM intensity.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---|---|---|---|
| Generic image handling | PGM parser/encoder framework or YUV conversion subsystem | One fixed P5 header and a bounded byte raster | This phase emits one fixed grayscale-like artifact and explicitly selects direct code mapping. |
| Pixel expectations | Expected output generated from the library's own memory | Literal baseline row/band checks in the consumer and a separate Python PGM oracle | The checks must detect wrong guest bytes and wrong header/raster independently. |
| Package identity | Source-tree include/link that only resembles an installed consumer | Existing installed/relocated package helper | It already verifies selected-prefix paths, archive/header identity, caller fixture hashes and exclusion boundaries. |

## Common Pitfalls

- **Reusing the smaller reader bound:** the admitted ELF is 1,080 bytes while `--compiled` reads at most 1,024. Give the new mode its own exact bound; preserve the existing route. `[VERIFIED: tools/build_surface.py:152-155; consumer/main.c:93-103]`
- **Treating a PGM as calibrated color:** the PGM sample raster stores source Y codes directly. The official format assigns BT.709 transfer semantics, so docs must state the direct-code limitation and avoid YUV/display/hardware claims. `[CITED: https://netpbm.sourceforge.net/doc/pgm.html]`
- **Pass-shaped output:** checking only a success line or file existence misses a truncated header, wrong raster, trailing bytes or an old output. Verify exact full bytes, reject missing/wrong output, and report success only after writes and close succeed.
- **Receipt cycles/stale PGM:** canonical source/artifact evidence is prepared before the package helper runs. Keep the retained PGM out of that pre-package fingerprint; bind and validate its digest in the package receipt after generation, then carry that receipt into `check-report.json`. `[VERIFIED: tools/check.py:719-740; tools/check.py:382-392]`
- **Scope drift:** the existing qualification says LibFuturo adoption remains unqualified and no public GameCube contract was selected; this phase adds no external route, so no new LibFuturo survey is warranted. `[VERIFIED: docs/libfuturo-fit.md:3-9]`

## Validation Architecture

The project configuration states:

```json
"nyquist_validation": true
"security_enforcement": true
```

`[VERIFIED: .planning/config.json:26,50]` See [12-VALIDATION.md](12-VALIDATION.md) for the exact normal, actual ASan/UBSan and installed-consumer commands, inventories and output controls.

## Security Domain

Use OWASP ASVS 5.0.0 as a focused category crosswalk, not as a compliance claim. The OWASP project lists 5.0.0 as the latest stable release and the current standard names `V2 Validation and Business Logic` and `V5 File Handling`. `[CITED: https://github.com/OWASP/ASVS/releases; https://github.com/OWASP/ASVS/blob/master/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.json]`

| ASVS 5 category | Applies | Phase control |
|---|---|---|
| V2 Validation and Business Logic | Yes | Require exact accepted file identity/size, completion semantics, fixed output size and exact expected bytes. |
| V5 File Handling | Yes | Bound the input read and output size; keep requested output-path errors explicit; preserve an existing destination on refusal. |
| Authentication, sessions, network transport, server-side storage | No | This is a local headless CLI/package consumer with no accounts, sessions, network endpoint or server upload store. |

Threats in scope: malformed or wrong ELF, unexpected guest state, wrong/truncated output, caller-selected path errors, stale evidence and leaked source/private/build paths. Mitigate with exact bounds, fail-closed comparisons, nonzero specific failures, complete-file checks, source/artifact/report freshness, package exclusions and path-clean public docs. This narrow verification does not establish that the native core is a security sandbox.

## State of the Art

| Earlier path | Phase 12 path | Effect |
|---|---|---|
| Native-only surface observation | Same admitted fixture through the installed/relocated archive and public header | Extends adoption evidence without changing the native contract. |
| Raw guest bytes only | Fixed raw P5 artifact from copied Y bytes | Adds a deterministic host file, not a display or scanout implementation. |
| Phase 10 producer replay | Reuse historical exact replay plus current offline byte identity | No replay rerun is needed for this claim: Phase 10 recorded one invocation producing bytes matching the admitted product, Phase 11 kept producer inputs/product/recipe unchanged, and current canonical receipts record zero guest-producer invocations. `[VERIFIED: 10-02-SUMMARY.md:102,109; 11-01-SUMMARY.md:27,109-110; build/surface-proof.json:1-6]` |

## Environment Availability

| Dependency | Required by | Available | Version | Fallback |
|---|---|---:|---:|---|
| C compiler | C17 core/consumer build | Yes | Apple Clang 21.0.0 | None in this local scope |
| CMake / CTest | Canonical normal and sanitizer gates | Yes | 4.4.3 | None in this local scope |
| Python 3 | Offline validation and package proof | Yes | 3.14.4 | None in this local scope |

Availability came from read-only version queries; no build or test was run for this research. Other hosts and hosted CI remain unqualified. `[VERIFIED: environment version probe; docs/qualification.md:134-146]`

## Assumptions Log

No unresolved external-domain assumptions. The no-overwrite output-path rule is a reversible CLI recommendation within the locked host-file/error discretion; the planner should document and test it as the chosen behavior.

## Open Questions

None that change Phase 12 scope. Keep the exact file-output collision behavior explicit in the plan and public usage.

## Sources

### Primary
- [Netpbm PGM specification](https://netpbm.sourceforge.net/doc/pgm.html) — P5, Maxval, binary raster ordering, minimal subset and PGM sample semantics.
- [OWASP ASVS stable releases](https://github.com/OWASP/ASVS/releases) and [ASVS 5.0.0 requirement source](https://github.com/OWASP/ASVS/blob/master/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.json) — current version and applicable categories.

### In-repository
- `.planning/phases/12-installed-host-output-and-qualification/12-CONTEXT.md` and `.planning/ROADMAP.md` — locked boundaries and requirements.
- `consumer/main.c`, `consumer/CMakeLists.txt`, `tools/package_check.py`, `tools/check.py`, `tools/build_surface.py` — current input, package, output and evidence seams.
- `fixtures/surface/oracle.json`, `fixtures/surface/recipe.json`, Phase 10/11 summaries — independent fixture values and replay history.
- `docs/qualification.md`, `docs/homebrew-profile.md`, `docs/libfuturo-fit.md`, `README.md` — existing public evidence language and limits.

**Confidence breakdown:** package integration HIGH (direct source inspection); raw fixture values HIGH (source-of-truth JSON opened); PGM semantics MEDIUM (official format source); cost MEDIUM (saved local stage receipts, single-run observations).

**Research date:** 2026-11-10  
**Valid until:** 2026-12-10 for stable file-format guidance; recheck external standard version if the phase is delayed.
