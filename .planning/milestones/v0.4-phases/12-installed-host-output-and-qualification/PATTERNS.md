# Phase 12 Patterns

Read-only map of current implementation seams for the installed host-output phase.

| Concern | Closest existing pattern | Reuse for Phase 12 | Avoid |
|---|---|---|---|
| Installed CLI routing | `consumer/main.c:93-141` separate `--compiled` route plus legacy positional dispatch | Add a separate surface route while keeping zero-argument, DOL/ELF and compiled invocation contracts intact. | Changing the old compiled route's input cap or semantics. |
| Bounded caller file read | `consumer/main.c:43-55,93-103` cap-plus-one reader and current 1,024-byte compiled bound | Give the 1,080-byte surface ELF a separate exact bound; report open/read/size/load failures. | Raising a shared cap so old boundary controls stop proving their current contract. |
| Independent raw expectation | `tests/surface_api.c:25-45,74-141`; `fixtures/surface/oracle.json:4-25` | Check all 6,144 bytes with literal row/band values before exporting; keep an independent PGM file oracle in host-side controls. | Expected pixels/raster copied from guest memory or generated output. |
| Public memory inspection | `consumer/main.c:107-128`; `include/gamecubicle/gamecubicle.h` memory-read API | Read the completed guest surface through the installed public declaration and keep all copying/export in the consumer. | New core image API, `GC_CAP_VIDEO`, VI/GX state, timing, or host display code in core. |
| Package/relocation proof | `tools/package_check.py:118-185,232-249` | Add the surface route to each existing initial/relocated executable, bind the exact caller fixture and PGM bytes, then retain one proven artifact under `build/`. | Third consumer build, fixture inside producer/install paths, or output checked only by file existence. |
| Output identity and errors | `tools/package_check.py:187-230`; `tools/check.py:382-416` exact negative results and receipt mutation controls | Require complete expected bytes, specific nonzero output errors, no stdout success on failure, and unchanged existing output when refused. | Accepting arbitrary nonzero exits or stale success receipts. |
| Freshness order | `tools/check.py:615-740` source preparation precedes package generation and final report | Bind PGM hash after package creation in the package/check receipts; include changed source, oracle, docs and reports in existing freshness controls. | Requiring the generated PGM in the source fingerprint before the package stage can create it. |
| Offline producer boundary | `tools/build_surface.py:2-6,23-38`; `tools/package_check.py:243-249` | Preserve zero producer builds in canonical gates and exactly two consumers; skip another replay while Phase 10's exact replay inputs/product remain unchanged. | Download, build, or admission refresh in normal/sanitizer checks. |
| Public qualification | `README.md:83-120`; `docs/qualification.md:78-111,119-165`; `docs/homebrew-profile.md` surface section | Add exact invocation, output meaning, rights/evidence limits and later VI/GX prerequisites; retain honest host/CI/hardware limitations. | Inferring license, product compatibility, calibrated color, hardware scanout or hosted CI from a local artifact. |
| Local cost | `build/check-report.json:1-12`; `build-sanitizers/check-report.json:1-12`; `docs/qualification.md:127-139` | Compare receipts before and after the selected changes; keep measured stage values local and clearly historical until refreshed. | Speculative caching, matrices, concurrency, dependencies or repeated positive consumer builds. |

## Planning Notes

- Existing configuration already runs the canonical normal command and the actual ASan/UBSan command. Keep the package install proof in the normal lane; the sanitizer lane must still enforce the expanded surface-control and freshness inventories.
- Extend the current `surface_controls` and package receipt schemas rather than creating a new CTest executable solely for the exporter. The two positive installed consumers must independently produce and validate outputs before and after relocation.
- Keep the PGM writer's behavior small: fixed header, direct Y samples, explicit bounded output, no success marker until complete output is closed. Recommend refusing an already-existing path so a failed invocation cannot truncate a previous output.
- Use an independently generated expected raw surface and expected PGM raster. The PGM validator must detect missing, malformed, truncated, extended and wrong-raster output without deriving its golden from the produced file.
- Retain only the verified artifact in the build directory after the package proof passes; never install guest fixtures, test controls, private headers or the PGM artifact.
- Do not add a UI-SPEC. The roadmap's UI hint concerns file/header language; this is a headless CLI with no window or desktop focus.

## Cost Snapshot

Current saved pre-change receipts report 10.455 s normal total / 4.973 s package stage and 10.613 s ASan/UBSan total / 0.086 s sanitizer package/refusal stage. They were inspected, not rerun during this research. The existing normal package stage's two builds provide distinct installed and relocated evidence; the sanitizer lane does not repeat it. Re-measure after the phase gate and report only local costs. `[VERIFIED: build/check-report.json:1-12; build-sanitizers/check-report.json:1-12]`
