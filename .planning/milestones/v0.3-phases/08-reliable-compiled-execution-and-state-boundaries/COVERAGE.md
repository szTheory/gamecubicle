# Phase 8 source coverage

All items below are planned in08-01; execution evidence remains pending.

| Source | Item | Plan/task | Status |
|---|---|---|---|
| GOAL | Reliable architectural/live/reset/refusal state under independent execution | 08-01/1,2 | COVERED |
| GOAL | Whole-instruction branch/LR/stack results and fault preservation | 08-01/1 | COVERED |
| GOAL | Partial/terminal reset after caller source destruction | 08-01/1 | COVERED |
| GOAL | Refusal outputs/future reset and separate-instance/profile isolation | 08-01/1 | COVERED |
| GOAL | Exact admitted bytes/inventories and actual normal/ASan/UBSan | 08-01/2 | COVERED |
| GOAL | Specific wrong-result/short-budget/missing/stale failures remove old passes | 08-01/2 | COVERED |
| REQ | CPU-02 | 08-01/1 | COVERED |
| REQ | STATE-01 | 08-01/1 | COVERED |
| REQ | STATE-02 | 08-01/1 | COVERED |
| REQ | EVIDENCE-01 | 08-01/2 | COVERED |
| RESEARCH | Reuse exact ELF, five forms, flat profile and existing research | 08-01/1 | COVERED |
| RESEARCH | Independent words and complete24MiB/GPR/CR/PC/LR snapshots | 08-01/1 | COVERED |
| RESEARCH | Sticky progress and future-reset/partial/terminal boundaries | 08-01/1 | COVERED |
| RESEARCH | Exact inventory/report controls/current identity receipts | 08-01/1,2 | COVERED |
| RESEARCH | Script-hash-only admission maintenance; no producer replay/download | 08-01/1,2 | COVERED |
| RESEARCH | Actual sanitizer execution; no human UAT/new ecosystem research | 08-01/2 | COVERED |
| CONTEXT | D-01 unchanged guest/forms/profile/toolchain/dependencies | 08-01/1 | COVERED |
| CONTEXT | D-02 signed branches, LR capture/mask, STWU/fault boundaries | 08-01/1 | COVERED |
| CONTEXT | D-03 full state, sticky/future reset, source destruction/isolation | 08-01/1 | COVERED |
| CONTEXT | D-04 exact inventories, freshness/negatives, actual canonical modes | 08-01/1,2 | COVERED |
| CONTEXT | D-05 API preserved; only test-proven fixes; installed compiled proof Phase9 | 08-01/1,2 | COVERED |

Deferred general CPU/ABI/runtime/devices/hardware/boot and Phase9 installed compiled
adoption are excluded by their source scope. No required item is missing.

Dependency: Task1 creates the expanded17-case evidence and exact validator/admission
identity; Task2 consumes it for failure controls and canonical qualification. Single
plan/wave, serial shared-file ownership. No external setup or user decision is needed.
Estimate calibration factor1/confidence low comes from zero local calibration samples.
