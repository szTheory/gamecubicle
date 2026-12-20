# Steam Deck qualification for Phase 46 QUAL-02

This is the pre-registered Steam Deck host class for the Phase 46 runtime and
interpreter-cost qualification. The bounds were recorded in
[`fixtures/deck-qualification/bounds.json`](../fixtures/deck-qualification/bounds.json)
on 2026-12-18, before any Deck measurement. Do not edit that file after a
sitting; a miss is recorded, not edited away.

The run produces two separate verdicts:

- **Runtime** — the absolute wall-time bounds for the three integer test
  binaries in both lanes and for the independent model's `--check` and
  `--self-test` commands.
- **Relative cost** — the frozen baseline revision `5dd3535` against the
  working tree, judged by `tools/cpu_bench_verdict.py` with its own A/A noise
  control.

Phase 47 is unblocked only when both pass. QUAL-01 (hosted Linux adapter) is
already closed.

## Host class

`steam-deck-zen2-4c8t-linux-x86_64`, 8 logical CPUs. The absolute runtime
bounds are the macOS development-host bounds times four, fixed before the first
Deck measurement. The cost ratios and A/A noise bound are host-independent and
come unchanged from `fixtures/cpu-oracle/bounds.json`.

| Bound | Deck value |
|---|---|
| Model `--check` + `--self-test` | 20 s |
| Integer CTest, normal lane, median | 20 s |
| Integer CTest, sanitizer lane, median | 80 s |
| CTest per-test timeout | 120 s (scale 4) |

Quiet criterion: the 1-minute load average is at most one quarter of the
logical CPU count (2.0 on an 8-thread Deck) at the start and end of every timed
run, with no other build or test running.

## Deck setup

Use Desktop Mode, plugged into AC, with no other apps running. Let the Deck
idle about ten minutes before starting. Do not disable the read-only root
filesystem; use Distrobox.

### Owner: temporary performance profile

The Deck's noninteractive sudo requires a password, so the owner enables the
profile in a **host terminal** during the quiet window. Capture the original
values first, then set performance and verify.

```sh
# Owner, host terminal
mkdir -p ~/deck-profile
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor > ~/deck-profile/governor
cat /sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference > ~/deck-profile/epp 2>/dev/null || true

echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference 2>/dev/null || true

cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
cat /sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference 2>/dev/null
```

Either `scaling_governor` or EPP must read `performance`; the runner stops
otherwise. The first sitting observed `powersave` with EPP
`balance_performance`, and missed the normal `cpu_api` bound at 22.35 s on
verified-quiet readings. That is a frequency-scaling result, not a code
regression. The pre-registered 20 s bound is unchanged.

### Restore the original profile

After the run, even if it stops early, restore the captured values in the host
terminal:

```sh
# Owner or Deck QA, host terminal
sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor < ~/deck-profile/governor
if [ -s ~/deck-profile/epp ]; then
  sudo tee /sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference < ~/deck-profile/epp
fi
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
```

The runner records the active profile in `deck-qualification.json`; it does not
change the profile itself.

```sh
distrobox create --name gcbench --image debian:bookworm --yes
distrobox enter gcbench

sudo apt-get update
sudo apt-get install -y build-essential git python3 cmake

git clone https://github.com/szTheory/gamecubicle.git ~/gamecubicle-deck
cd ~/gamecubicle-deck
git checkout ci/qual-02-deck
git log -1 --oneline
git status --porcelain          # must be empty
cc --version | head -1
```

### Clang comparison

The performance-profile rerun used GCC 12 and still missed: normal `cpu_api`
22.941 s and `cpu_sweep_api` 20.031 s against the 20 s bound, with the governor
and EPP at `performance` and every reading quiet. The remaining measured
difference from the macOS reference and CI is the compiler. This comparison
uses the same host class, the same pre-registered bounds and the same stop
conditions; only the compiler changes.

The script and `tools/bench.py` both invoke `cc`, so point `cc` at clang once
for the whole sitting and do not change it mid-run. The sanitizer lane also
links the compiler-rt ASan runtime, so install `libclang-rt-14-dev` and use a
clang whose resource directory contains the `libclang_rt.asan*` files:

```sh
sudo apt-get install -y clang libclang-rt-14-dev
mkdir -p ~/bin
printf '#!/bin/sh\nexec /usr/bin/clang-14 "$@"\n' > ~/bin/cc
chmod +x ~/bin/cc
export PATH="$HOME/bin:$PATH"
cc --version | head -1
clang -print-resource-dir
ls "$(clang -print-resource-dir)/lib/linux" | grep asan
```

The first clang attempt used a tagged clang 14 image without those runtime
files, so the sanitizer build failed at link time before any verdict was
recorded. If the tagged image is required, add the compiler-rt files to it and
verify the `ls` line above; otherwise the Distrobox `/usr/bin/clang-14` with
`libclang-rt-14-dev` is the simplest compiler that has them.

Then run the same qualification with the compiler requirement explicit:

```sh
python3 -I tools/deck_qualify.py --run --compiler clang
```

The runner identifies the compiler family from the preprocessor macros,
records it in `deck-qualification.json`, and stops if it is not clang. Every
cost file in the sitting then shares the same compiler, which is what
`tools/cpu_bench_verdict.py` requires. The pre-registered bounds are unchanged.
If clang also misses, the fourfold host-class factor needs an owner decision
(a new pre-registration), not an edit to this one.

The checkout must contain the pre-registration commit and the frozen baseline
revision. The script refuses a dirty tree, a missing `5dd3535`, or a non-Linux
x86-64 host.

## One command

```sh
python3 -I tools/deck_qualify.py --run
```

Everything is unattended. Output defaults to
`~/gamecubicle-deck-qualification`; pass `--output DIR` to change it. The
script waits up to 15 minutes for the host to become quiet, then stops if it
does not.

Expected duration: roughly 60–120 minutes, hard-capped at 3 hours. The script
prints progress and writes `load.txt`, `summary.txt` and
`deck-qualification.json` in the output directory.

## Stop conditions

| Condition | Result | Retry? |
|---|---|---|
| CPU governor and EPP are neither `performance` | `STOP cpu performance profile is not active`, exit 3 | No |
| Sanitizer build cannot find `libclang_rt.asan*` | `STOP command failed ...`, exit 2 | No; install `libclang-rt-14-dev` |
| Host not quiet after 15 min | `STOP host-not-quiet`, exit 3 | No |
| Total budget exceeded | `STOP total budget exceeded`, exit 3 | No |
| Runtime non-quiet reading | Lane attempt discarded | Up to 3 lane attempts |
| Runtime bound miss or CTest failure | `RUNTIME_VERDICT status=fail`, exit 1 | No |
| Cost sitting non-quiet or A/A outside 1.10 | Sitting archived as invalid | Up to 3 sittings |
| `BENCH_VERDICT decision=stop-regression` | `COST_VERDICT status=stop-regression`, exit 1 | No |
| Any harness or precondition failure | `STOP ...`, exit 2 | No |

A runtime failure stops before the cost sitting; the cost verdict is reported
as `not-run`.

## What to return

Send back the output directory, or at least:

- `summary.txt` — the two verdict lines and `PHASE47_UNBLOCKED`.
- `deck-qualification.json` — full per-run detail.
- `load.txt` and `raw/` — the quiet readings and the twelve cost JSON files.

Do not edit the raw files, the bounds file, or the summary. If the run stops,
send the `STOP` line and the partial JSON; that is a recorded result, not a
failure to hide.

## Reading the result

- `RUNTIME_VERDICT status=pass` means the Deck met its pre-registered absolute
  bounds on verified-quiet readings. `status=fail` with `reason=host-not-quiet`
  is a host problem, not a code problem.
- `COST_VERDICT status=proceed` means every gating ratio is within its bound at
  a valid A/A noise level. `stop-regression` names the workload over its bound.
  `invalid-noise` after three sittings means the Deck could not produce a
  stable sitting; the raw files are kept for review.
- `PHASE47_UNBLOCKED yes` requires both. Anything else keeps Phase 47 blocked
  and needs an owner decision, not a rerun on the same code.

This is a headless qualification. It is not the pending physical Deck
play/sensory test, and it does not change that field-test boundary.
