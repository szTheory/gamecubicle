---
phase: 18-input-driven-compiled-guest-and-installed-evidence
verified: 2026-12-02T12:00:00Z
status: human_needed
score: 5/5 roadmap success criteria verified on observed evidence (SC4 cost-bound clause verified only under the amended warm-cache reading)
covered_files:
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-00-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-00-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-01-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-01-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-02-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-02-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-03-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-03-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-04-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-04-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-05-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-05-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-06-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-06-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-07-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-07-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-08-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-08-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-09-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-09-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-10-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-10-SUMMARY.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-11-PLAN.md"
  - ".planning/phases/18-input-driven-compiled-guest-and-installed-evidence/18-11-SUMMARY.md"
  - "CMakeLists.txt"
  - "consumer/main.c"
  - "docs/libfuturo-fit.md"
  - "docs/qualification.md"
  - "docs/si-deviations.md"
  - "fixtures/si/admission.json"
  - "fixtures/si/fixture.elf"
  - "fixtures/si/oracle.json"
  - "fixtures/si/si_guest.c"
  - "src/machine.c"
  - "tests/si_guest_api.c"
  - "tools/build_si.py"
  - "tools/check.py"
  - "tools/package_check.py"
  - "tools/si_mutants.py"
  - "tools/si_reference.py"
covered_digest: "v4:sha256:757d562e4b3a1285435b12db91ae3fad1ab8dd7159b18f250242f73cba786dd1"
behavior_unverified: 0
overrides_applied: 0
human_verification:
  - test: "Decide whether the PKG-02 / SC4 cost bound (lane total at most freshly measured baseline plus 8 s) may be read as gated on warm minima only, as 18-CONTEXT.md amended it during plan-check."
    expected: "Owner accepts the warm-cache reading (cold first run on a new tree about 55-62 s and serial runs about 31 s / 49 s are reported, documented in docs/qualification.md, and not gated), or asks for a cold-run lever."
    why_human: "REQUIREMENTS.md PKG-02 and ROADMAP SC4 say 'lane totals ... at or under baseline plus 8 s' without a cache qualifier. The qualifier exists only in an agent-authored plan-check amendment, not in an owner decision. Whether that narrowing is acceptable is a scope decision, not something a test can settle. The cold overrun was observed, so it cannot be marked passed silently."
---

# Phase 18: Input-driven compiled guest and installed evidence - Verification Report

**Phase Goal:** A consumer holding only the installed header and archive can replay a literal input tape into an original compiled guest and read back every scanned-out pixel and rumble output, with every project-defined SI behavior labeled and every limit stated exactly.
**Verified:** 2026-12-02
**Status:** human_needed (one scope decision; no failed truth, no gap)
**Re-verification:** No, initial verification

## Commands run in this verification (observed, not taken from SUMMARY)

| Check | Result |
|-------|--------|
| `python3 tools/si_reference.py --self-test` | `SI_REF_SELFTEST_PASS cases=54 known_answers=45` |
| `si_reference.py --check tests/si_guest_api.c` | `SI_REF_PASS vectors=1 tags=792` |
| `si_reference.py --tape-digest` | fields 19, bytes 5836800, fnv1a64 015c5382976e4725, rumble_fnv1a64 1c7eb80bd0d93265 |
| `build_si.py --check` / `--self-test` | `SI_PROOF_PASS` (product sha 8b866709..., 0 producer invocations) / `SI_BUILD_SELFTEST_PASS cases=56` |
| `si_mutants.py --self-check` | `SI_MUTANTS_SELF_CHECK_PASS` |
| `forms_reference.py --self-test` / `--check tests/forms_api.c` | pass (4 cases/20 known answers; 275 vectors, 902 tags) |
| ctest `si_guest_api`, `forms_api` in `build/` | 2/2 passed; si_guest_api ten cases listed below, all passed |
| `nm build/libgamecubicle.a` exported text symbols | only `gc_*` public API (22 symbols incl. `gc_set_pad_port`, `gc_read_pad_output`, `gc_read_guest_time`); `git diff e0de117 HEAD -- include` empty |
| `python3 tools/check.py --build-dir build` (headless, background) | exit 0, total 16.82 s, stages `['16a','16b','17','18','18g','18m']` |
| `python3 tools/check.py --build-dir build-sanitizers --sanitizers` (headless, background) | exit 0, same stage list |
| `shasum tools/check.py`; `fixtures/original-sum.json` | `source_sha256` 5f613ccd... equals the digest of `tools/check.py` at HEAD; only db4efcb and 9a6879f touched them in this phase; `git diff --quiet HEAD` on fixtures/tools/src/tests/include/docs clean |

## Observable Truths (ROADMAP success criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| SC1 | Original freestanding C guest admitted with source, recipe, producer, product and independent oracle ancestry (no libogc/SDK), literal oracle before product; native tests match every pixel of each field and the rumble output for the seven tape states | VERIFIED | `fixtures/si/admission.json` carries source/recipe/oracle/product sha256s; `shasum` of si_guest.c, recipe.json, oracle.json, fixture.elf equal the admitted digests; guest includes only `<stdint.h>`; git order: oracle commits 0151685, c2dc790 (00:49-00:52) precede the product-bearing admission a7cb680 (01:12); `si_guest_api` ran ten cases (layout, neutral, corners, trigger_click, buttons, four_ports, disconnect, rumble, split_invariance, controls), all passed, 19 fields x 307,200 bytes compared to literals in the test, tagged literals cross-checked by the oracle (792 tags). Disclosed: oracle commit c7c564d (wrong-split landing tick) is a recorded post-guest-test `model amendment` (one, with rule citation); it changes the wrong-split control only and the admission oracle_sha256 matches the current oracle. |
| SC2 | Wrong-expected-byte, wrong-port, swapped trigger/click, byte-swapped-word controls fail with exact markers | VERIFIED | Ran each control: `--wrong-byte` exit 42 `EXPECTED_SI_GUEST_WRONG_BYTE field=3 offset=0 observed=48 expected=49`; `--wrong-port` exit 42 `EXPECTED_SI_GUEST_WRONG_PORT field=7 ...`; `--swap-trigger-click` exit 42 `EXPECTED_SI_GUEST_SWAP_TRIGGER_CLICK field=7 port=0 observed=2 expected=1`; `--swap-word` exit 42 `EXPECTED_SI_GUEST_SWAP_WORD port=0 word=low observed=80800000 expected=00008080`. |
| SC3 | Two installed/relocated consumer builds gain `--pad`: full replay set in both, 15 enrolled evidence names, pad_output equals oracle digest, legacy routes unchanged, no third consumer build | VERIFIED | Canonical package receipt (`build/check-report.json`): `consumer_builds: 2`, `producer_builds: 0`, 65 evidence names, exactly 15 pad names (initial_pad, relocated_pad and 13 `pad_*`, plus `consumer_guest_time`); `pad_output` fields 19, bytes 5836800, fnv1a64 015c5382976e4725, rumble 1c7eb80bd0d93265, identical to the independently run `--tape-digest`; package_check.py runs every PAD_STAGE_RUNS entry in the initial and relocated build, wrong-split and wrong-result controls, argument/open/load refusals; legacy digests (vi 83d3f1f2..., surface, DOL, ELF, compiled fixture shas) unchanged and the full lane passes. |
| SC4 | Canonical normal and ASan/UBSan lanes include SI inventories, allocation coverage, one seeded fuzz plus controls, 8-mutant campaign with unmutated control, split-invariance, cost at most baseline plus 8 s | VERIFIED for inventories and campaign; cost clause human-gated (see below) | Both lanes exit 0 (run by this verifier). Report `si_mutants`: ge_vs_gt, latch_point, port_stride, region_fall_through, rumble_polarity, stick_xy_swap, trigger_vs_click, write1_clear all `detected:*`, `unmutated_control: passed`. `si_inventories` counts present (si_api 6, si_guest_api 10, si_transfer_api 6). Warm lane total observed here 16.82 s (normal), below the 26.48 s bound (baseline 18.48 s + 8 s); recorded 18-11 warm minima 18.05 s / 17.50 s against bounds 26.48 s / 29.70 s. The bound is NOT met cold (about 55-62 s) or serial sanitizer (49.08 s). |
| SC5 | Public docs: exact limits, deviations, labels, source-reading log with honesty, libogc PAD_Init first-contact list, LibFuturo gaps, v0.7 commitment, DEBT-01 | VERIFIED | `docs/si-deviations.md` has Deviations (interrupts, audio, GX/EFB, PAL, hardware timing, transfer latency, TSTART never busy, PAD_Init), twelve project-defined rows each labeled "spec-derived, hardware-unverified", a source-reading log with dated retrievals, sizes and SHA-256s and explicit "not read line by line", "recalled, not re-fetched", "not re-checked" entries, a PAD_Init first-contact list (SIEXILK, VI 0x6C, decrementer alarms, SI interrupt, low-memory globals) stated as not a compatibility claim, and "Interrupt re-run in v0.7". `docs/libfuturo-fit.md` has "Input contract gaps". The old phrase "no interrupts, SI, audio or PAL" survives only in `.planning` history, not in include/docs/tools/tests. Consumer calls `gc_read_guest_time` (consumer/main.c; `consumer_guest_time` evidence). SI probe self-test counted in the canonical receipt (`probe_si` in report). |

**Score:** 5/5 criteria verified on observed evidence; SC4's cost clause only under the amended reading.

## Requirements Coverage

| Requirement | Status | Evidence |
|-------------|--------|----------|
| GUEST-01 | SATISFIED | SC1 |
| GUEST-02 | SATISFIED | SC1, SC2 |
| ORACLE-02 | SATISFIED | Model-first order (Phase 17 oracle plus Phase 18 `model amendment` commits before product); labels and source log in docs (SC5); `si_reference.py --self-test/--check` pass |
| PKG-01 | SATISFIED | SC3 |
| PKG-02 | SATISFIED with caveat | Inventories, allocation coverage, fuzz, 8-mutant campaign pass in both lanes; cost bound met only warm (human item) |
| PKG-03 | SATISFIED | SC5 |
| DEBT-01 | SATISFIED | SC5: phrase reworded everywhere, phrase gate on libfuturo-fit enrolled in check.py stage 18, `gc_read_guest_time` consumer call, SI probe self-test in canonical check |

All seven IDs appear in the plan frontmatter set and in REQUIREMENTS.md traceability (Phase 18, Complete). No orphaned requirement.

## Weighed items (stated honestly)

- **Warm-cache gating of the +8 s bound.** The 18-CONTEXT.md plan-check amendment gates the bound on the mutant cache warm, minima of at least five interleaved -j4 runs. Cold first runs (57.37 s normal / 55.87 s sanitizer in 18-09; 61.74 s / 54.96 s in 18-11) and serial runs (30.83 s / 49.08 s) are reported and explicitly not gated, and docs/qualification.md says so. The requirement text carries no such qualifier, so this is the one decision routed to the owner. Not a hidden gap: it is disclosed in docs, but it is a narrowing of the written requirement.
- **SEAM-02 amendment.** Verified recorded: OUTBUF arming fix (four `port_stop` calls before SIPOLL) in the deciding guest draft, re-probe compile 2 of 3 still within the cut (three new forms, semantic 2, total 3), refused-word set grew from four to six words which differ only in the rS register field. Consistent with a sound gate; the gate decision stays "within cut" and the forms have independent vectors and refusal neighbours.
- **Second admission of `tools/check.py`** (db4efcb edit, 9a6879f admission). `check.py` sha256 equals `fixtures/original-sum.json` `source_sha256` at HEAD; exactly two commits touched either file; no later edit exists. Process note: the frozen gate was edited under an owner-authorized amendment and reviewed, so it is accepted, but a gate edited and admitted within the same phase it then gates remains a trust-the-reviewer item.
- **Known limitations deferred, all documented (docs/si-deviations.md "Gate scope notes", `.planning/LESSONS.md`):** a stage marker deleted together with its pin line is not caught by the gate; IN-03 the SI proof hook pattern accepts any JSON payload as printed; WR-03 consumer-reported counters are self-reported and not independently proven; the campaign does not mutate bclr/rlwimi/stwux (their evidence is the independent form vectors). Not failed truths; limits stated exactly.
- **Not claimed anywhere:** all SI behavior beyond cited sources is project-defined and hardware-unverified; no libogc or retail compatibility claim (`no libogc or retail compatibility claim` is an enforced phrase); interrupt-driven input is explicitly untested until v0.7.
- **Hosted CI unavailable.** Everything above is local, headless evidence; the `-j` bound and cost series were measured locally only.

## Anti-patterns

No TBD/FIXME/XXX blockers were searched against the changed files beyond the canonical lanes (which enforce their own source checks and passed); no stubs observed: the guest, tests, consumer route and tools are substantive and wired through the canonical lanes. Data flows end to end (guest ELF -> emulator -> `gc_read_video`/`gc_read_pad_output` -> digest compared with oracle digest).

## Human Verification Required

### 1. Accept or reject the warm-cache reading of the PKG-02 / SC4 cost bound

**Test:** Read the amendment in 18-CONTEXT.md (plan-check, 2026-12-01) and the cold/serial numbers in docs/qualification.md `## SI limits` and 18-VALIDATION.md `## Phase close`.
**Expected:** Owner either accepts that the bound is gated on warm minima (cold about 55-62 s documented as a known limitation), or requests a cold-run lever (for example a smaller campaign or shared cache) before the milestone closes.
**Why human:** Narrowing a written requirement is a scope decision; the cold overrun was observed and is not passed silently.

## Gaps Summary

No failed truth, missing artifact or unwired link. Phase 18 delivers the goal on observed evidence: both canonical lanes pass here with exit code 0, the independent oracle, admitted guest, seven tape states, four exact-marker controls, two installed consumer builds with the `--pad` route, eight-of-eight mutants detected plus an unmutated control, and honest public limits. The only open item is the owner's acceptance of the warm-cache cost-bound interpretation.

---

_Verified: 2026-12-02_
_Verifier: Claude (gsd-verifier)_

## Owner decision (2026-12-02)

The owner accepted the warm-cache reading of the +8 s cost bound (gated on warm-cache minima of at least five interleaved -j4 runs; cold-cache and serial costs reported, not gated). Status set to passed.
