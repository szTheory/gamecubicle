# Upstream workloads

Third-party C programs run on the homebrew CPU profile as a check that the machine gives the answers their own
authors published. This page states what is claimed, which upstream revision and license applies to each, the
commands, and what is not claimed.

## What is claimed

- B-Con: third-party crypto logic with a project platform layer. Eight programs (AES, ARCFOUR, Base64, Blowfish, DES,
  MD2, MD5, ROT-13) pass the known answers of their own upstream test files. SHA-1 and SHA-256 pass in a separate
  soak. This is not "unmodified software": the upstream `main` functions are renamed and the upstream test
  functions are called by a project harness.
- 2048 test mode: third-party game logic with a project platform layer. The upstream `2048.c` is built without edits,
  with its `main` renamed, and run with the argument `test`. It passes when it returns its own success status and its
  own all-tests-passed summary line is found in the guest log. The platform layer logs a format string only, so the log
  shows the format text and not the number of tests. The count is not claimed from the log.
- 2048 playable guest: a second use of the same pinned upstream revision. The playable guest calls the upstream
  exported logic through a project platform layer and runs the game rather than its `test` entry point. The test mode
  proves that the upstream's own checks pass; the playable guest proves that the project can drive the upstream rules
  through the profile-7 devices with a fixed direction tape. The two prove different things, and neither is a
  third-party GameCube compatibility result. `2048.c` is MIT and local-use only; its DOL and the captured frames are
  not published.
- heatshrink: a second third-party library (compression), built with its static configuration (input buffer 32,
  window bits 8, lookahead bits 4). Five seeded inputs (empty, one byte, a 512-byte run, 512 pseudo-random bytes and
  1,024 bytes of text-like data) are compressed and decompressed by one shared project runner. The guest builds at
  `-O2` and `-Os` and the host builds at `-O0`, `-O2` and with ASan and UBSan must all print identical text: the
  compressed bytes, the round-trip result and the decoded length. Every decode must equal its own input. This shows
  guest-host agreement and absence of host-specific behavior, not independent correctness of the compressor. No
  literal upstream vectors are used: the frozen record does not name upstream's dynamic test file, and those vectors
  use a runtime window and lookahead that the static build cannot run.

These results are local evidence on the machine model. The programs retire instructions on the model; the counts are
model time in slices, not hardware cycles. Nothing here is hardware verification, and nothing is a claim about
unmodified third-party software beyond the statements above.

## Upstream revisions and licenses

These facts are copied from the frozen upstream record (`fixtures/upstream/admission.json`). No upstream text is
copied into this repository.

| Upstream | Pinned commit | Tag | License as recorded |
| -------- | ------------- | --- | ------------------- |
| B-Con/crypto-algorithms | `cfbde48414baacf51fc7c74f275190881f037d32` | none | No LICENSE file. The only statement is the README dedication, recorded with an evidence digest; the Copyright field in the source headers is empty. |
| mevdschee/2048.c | `90343eb209e84fa9687d596f5d5eecfdf7d4df51` | v1.0.5 | MIT, from the LICENSE file (copyright holder as named there), recorded with an evidence digest. |
| atomicobject/heatshrink | `7d419e1fa4830d0b919b9b6a91fe2fb786cf3280` | one commit after v0.4.1 | ISC, from the LICENSE file, recorded with an evidence digest. Run here as the guest-versus-host comparison above. |

Local use only. Redistribution and publication are not authorized, so no upstream file, no built ELF and no built DOL
is committed. The project record (`fixtures/workloads/admission.json`) holds hashes and identifiers only, and its
`committed_upstream_files` list is empty. `check` fails if a tracked file under `fixtures/` or `devkit/` equals a
pinned upstream file, or if a built binary is tracked under `fixtures/workloads`.

## Commands

Everything below is explicit and local. The gate never fetches or builds; it runs only the offline checks.

```sh
python3 -I tools/upstream_fetch.py fetch --dest .local/upstream      # hash-verified fetch of the pinned commits
python3 -I tools/upstream_fetch.py verify --dir .local/upstream
python3 -I tools/run_workloads.py run --sources .local/upstream --runner build/gcrun
python3 -I tools/run_workloads.py run --only 2048 ...                # one group or one program
python3 -I tools/run_workloads.py run --only heatshrink ...          # guest -O2/-Os against host -O0/-O2/ASan+UBSan
python3 -I tools/run_workloads.py run --soak ...                     # adds the SHA-1 and SHA-256 soak
python3 -I tools/run_workloads.py check                              # offline record and tree checks
python3 -I tools/run_workloads.py --self-test
python3 -I tests/workload_controls.py                                # offline negative controls
```

Every source file is re-verified by length and SHA-256 against the frozen record on each run, and nothing is built
from an unverified file. Each built program is scanned for admitted instruction words, and its product digest is
compared with the project record, so toolchain drift fails the run.

## What SKIPPED means

When the fetched sources are absent, `run` prints `WORKLOADS SKIPPED-sources-absent` and exits 75. That is not a
pass and is never counted as one. A tampered source, a wrong expected value, a missing summary line or a changed
product digest exits 1.

## What the soak is

The soak runs SHA-1 and SHA-256 with a larger instruction bound (400,000,000) than the breadth set (200,000,000).
It is opt-in with `--soak` and reports `set=breadth+soak`.

## What is not claimed

- Not hardware verification, and not cycle accuracy.
- Not unmodified software: each workload has a project platform layer, and the B-Con programs call upstream test
  functions from a project harness.
- Not permission to redistribute or publish any upstream file or built product.
