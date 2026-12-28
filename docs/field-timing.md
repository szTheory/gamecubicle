# Field timing

How long the native core takes per field on a host, measured with one command.
The two hosts of interest are native x86-64 Linux and the Steam Deck.

## What it measures

The workload is the Vector Relay DOL (`fixtures/vector-relay/game.dol`, profile
`homebrew-paired-1`) under its committed 309-field input tape
(`fixtures/vector-relay/frames.tsv`). One run replays the tape once untimed and
then three timed passes, 927 fields.

A field is 2702700 retired instructions, the amount the libretro core advances,
followed by reading the latched frame. Its time is the advance time plus the
read time, on a monotonic host clock outside the core. Reset and the frame
comparison are untimed. The libretro core's pixel conversion and presentation on
a screen are not included.

Every field, in the untimed pass too, is compared with the frame stored in the
tape. A mismatch ends the run with no figure.

The printed output is a summary of the per-field times:

- p50, p95, p99 and max field ms
- p95 of the advance time, of the read time and of the thread CPU time
- p95 of each timed pass
- the count of fields over the budget

Percentiles are nearest rank. The budget is 1001/60000 s (16.683 ms).
Over-budget fields are reported and never fail the run. The raw per-field times
are kept only in the `--json-out` file.

## Run it

From the repository root:

```sh
python3 -I tools/field_time.py
```

The host needs a C compiler named `cc`, Python 3 and git. The command builds the
driver and the core with `cc` in a temporary directory outside the repository;
it uses neither CMake nor the `CC` variable. It prints a `FIELD_TIME_HOST` line,
the summary, and one `FIELD_TIME_RECORD` line of JSON naming the host, the
build, the DOL and the figures. The record holds no host name, user name, path
or serial number.

Options:

- `--json-out PATH` also writes the record to a file, with the raw `advance_ns`,
  `read_ns` and `cpu_ns` arrays (927 values each) under `per_field`. The path
  must be outside the repository or under `build/` or `build-*/`.
- `--require-host linux-x86_64` or `--require-host steam-deck` stops before the
  build when the host is not of that class.
- `--self-test` runs named controls on the tool itself and prints no record. It
  needs the compiler too.

Exit status:

| Status | Meaning |
| --- | --- |
| 0 | The run finished. A slow result does not change this. |
| 1 | Harness failure, such as a changed DOL, a refused output path, a build error or a failed control. |
| 2 | Usage. |
| 3 | The replay differed from the tape. |
| 4 | The host is not of the required class. |

## Native x86-64 Linux

Needs a C compiler named `cc`, Python 3 and git on real x86-64 hardware, or in a
hardware-virtualized x86-64 virtual machine. Instruction translation and
emulation do not count. Run the command above; add
`--require-host linux-x86_64` to refuse any other class.

## Steam Deck

Use Desktop Mode, on AC power, with nothing else running. Keep the current
performance profile: the record states the governor and the EPP, so no host
`sudo` step is needed. The command runs in a Distrobox box, which supplies the
compiler without changing SteamOS. In Konsole:

```sh
distrobox create --name gcbench --image debian:bookworm --yes
distrobox enter gcbench
sudo apt-get update
sudo apt-get install -y build-essential ca-certificates git python3
git clone --branch ci/phase-73 https://github.com/szTheory/gamecubicle.git ~/gamecubicle-field
cd ~/gamecubicle-field
python3 -I tools/field_time.py
```

Skip `distrobox create` if the box exists. On a later run, skip the clone and
update the checkout with `git pull`. The branch name is valid until the branch
merges; after that, clone without `--branch`.

Return the `FIELD_TIME_RECORD` line. If the `FIELD_TIME_HOST` line reads
`not-a-target`, send that line back instead, and the Steam Deck row stays
unmeasured.

## Host classes

The class is derived from observed facts and cannot be set: no option or
environment variable changes it. The first matching row of this table applies.

| Class | Reason | Observed |
| --- | --- | --- |
| `not-a-target` | `darwin` or `os` | The system is not Linux. |
| `not-a-target` | `arch` | The machine is not x86-64. |
| `not-a-target` | `translated` | The CPU brand names VirtualApple or QEMU, or the process maps name rosetta or qemu. |
| `steam-deck` | none | DMI vendor Valve with product Jupiter or Galileo, and AMD in the CPU brand. |
| `not-a-target` | `deck-unconfirmed` | The CPU brand names a Custom APU without that DMI pair. |
| `linux-x86_64` | none | AMD or Intel in the CPU brand. |
| `not-a-target` | `unknown-cpu` | Anything else, including a CPU brand that cannot be read. |

An emulator that presents a vendor CPU brand and maps nothing named after itself
would not be detected. Such a run still does not count.

## Results

A figure is entered only from a run whose record names that host class. A figure
from a Mac or from a translated run is never entered.

| Host | CPU | Build (commit, inputs digest, compiler) | DOL | p50 ms | p95 ms | p99 ms | max ms | over budget | Run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Native x86-64 Linux | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured |
| Steam Deck | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured |

## Limits

- This is not a QUAL-02 sitting. It changes no bound or verdict there.
- This workload spends nearly all its guest instructions in a short status poll
  loop, so its field time does not predict other software.
- A shared virtual machine varies between runs, and its CPU model can differ
  from one run to the next.
- Load and the CPU performance profile affect figures. The record carries both
  load readings, the governor and the EPP. `quiet` is true when both readings
  were at most a quarter of the logical CPU count. It is a label; a busy run is
  not refused.
- A figure holds only for the commit, compiler and DOL its record names.
