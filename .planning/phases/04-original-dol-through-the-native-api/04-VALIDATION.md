---
phase: 4
nyquist_compliant: false
wave_0_complete: false
---
# Phase 4 validation strategy

Normal and actual ASan/UBSan canonical commands cover each task as behavior appears.
Wave 0 is the original source/independent golden plus named DOL native test executable/inventory.
Final goal verification must execute the DOL end-to-end and legacy regression; compilation is insufficient.

| Boundary | Required feedback |
|---|---|
| Profile/API | identity, caps, zero startup/entry, exact legacy outcomes, route misuse refusal |
| DOL | exact text/data/BSS, truncation/range/overlap/entry negatives, unchanged outputs |
| Guest | independent mailbox/register/decoy effects, short-budget/wrong-result rejection, ordinary idle budget |
| Ownership | source bytes may change; reset restores copied bytes/BSS/startup |
| Harness | exact required inventory, malformed/missing output and failed case refusal |
| Instrumentation | compile/link/run actual loader native suite with ASan+UBSan |

No human UAT needed for selected observable behavior. Hardware/toolchain/hosted gaps are
qualification limits rather than automatically passed checks. Detailed later hardening remains phase5.
