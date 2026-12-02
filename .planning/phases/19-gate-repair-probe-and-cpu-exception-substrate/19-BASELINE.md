---
phase: 19-gate-repair-probe-and-cpu-exception-substrate
plan: 01
date: 2026-12-02
host: Darwin arm64 (Apple silicon laptop), Apple clang 21.0.0, cmake 4.4.3, Python 3.15.2
load_note: one-minute load average read just before each run; the host was busy (5.7 to 8.2) so these are upper bounds on quiet cost
---

# Phase 19 post-repair warm baseline

Taken on the repaired tree (gate green), existing build directories, rounds interleaved normal then sanitizer. Warm cost only: cold cost (first run after an edit) is measured separately by Phase 21 and is not claimed here. v0.6 close bounds (26.48 s normal, 29.70 s sanitizer) are quoted for context only.

| Round | Lane | Load (1 min) | total_seconds | native_controls_seconds | package_seconds |
|---|---|---|---|---|---|
| 1 | normal | 5.71 | 17.57 | 4.22 | 8.45 |
| 1 | sanitizer | 5.96 | 16.36 | 11.25 | 0.01 |
| 2 | normal | 6.20 | 18.28 | 4.42 | 8.55 |
| 2 | sanitizer | 7.29 | 16.94 | 11.78 | 0.01 |
| 3 | normal | 7.74 | 18.54 | 4.62 | 8.57 |
| 3 | sanitizer | 8.20 | 18.31 | 13.08 | 0.01 |

## Warm minima per lane

- Normal lane: total_seconds 17.57 (round 1), native_controls_seconds minimum 4.22, package_seconds minimum 8.45.
- Sanitizer lane: total_seconds 16.36 (round 1), native_controls_seconds minimum 11.25, package_seconds minimum 0.01 (the sanitizer lane skips the package stage).

Both lanes drifted upward across rounds while the load average rose, so the minima come from the lowest-load round.
