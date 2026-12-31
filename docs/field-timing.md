# Field timing

How long the native core takes per field on a host, measured with one command.
The two hosts of interest are native x86-64 Linux and the Steam Deck.

There are two workloads: Vector Relay, which runs when none is named, and the
[Anarch game](#anarch). The sections before that one describe Vector Relay; the
command, its options, the host classes and the record are the same for both.

## What it measures

The default workload is the Vector Relay DOL
(`fixtures/vector-relay/game.dol`, profile `homebrew-paired-1`) under its
committed 309-field input tape (`fixtures/vector-relay/frames.tsv`). One run
replays the tape once untimed and then three timed passes, 927 fields.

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
- the p95 against the budget, as `pass` or `miss`

Percentiles are nearest rank. The budget is 1001/60000 s (16.683 ms). A p95 at
or above 16.683 ms reads `miss`. Over-budget fields are reported and never fail
the run. The raw per-field times are kept only in the `--json-out` file.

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

- `--workload anarch` runs the game in place of Vector Relay (`relay`). No option
  shortens a run.
- `--json-out PATH` also writes the record to a file, with the raw `advance_ns`,
  `read_ns` and `cpu_ns` arrays under `per_field`, one value per timed field.
  The path must be outside the repository or under `build/` or `build-*/`, and
  not a directory. The file is written after the record line is printed, so a
  failed write exits 1 and keeps the printed record.
- `--require-host linux-x86_64` or `--require-host steam-deck` stops before the
  build when the host is not of that class. An emulator that only the built
  driver can see stops the run after the build, before any timing.
- `--self-test` runs named controls on the tool itself and prints no record. It
  needs the compiler too.

Exit status:

| Status | Meaning |
| --- | --- |
| 0 | The run finished. A slow result does not change this. |
| 1 | Harness failure, such as a changed DOL, a refused output path, a failed write, a build error or a failed control. |
| 2 | Usage. |
| 3 | A replayed frame differed from the expected one. |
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
| `not-a-target` | `translated` | The CPU brand names VirtualApple or QEMU, the process maps name rosetta or qemu, or CPUID in the built driver gives the name of QEMU's TCG emulator. |
| `steam-deck` | none | DMI vendor Valve with product Jupiter or Galileo, AMD in the CPU brand, and CPU flags without `hypervisor`. |
| `not-a-target` | `deck-unconfirmed` | The CPU brand names a Custom APU and the row above does not match. |
| `linux-x86_64` | none | AMD or Intel in the CPU brand, in any letter case. |
| `not-a-target` | `unknown-cpu` | Anything else, including a CPU brand that cannot be read. |

The CPUID check needs the built driver, so the `FIELD_TIME_HOST` line is printed
a second time when that check changes the class.

These checks catch only a translator or emulator that names itself. QEMU can be
told to hide its CPUID name (`tcg-cpuid=off`), and other emulators may give
none. Such a run with a vendor CPU brand reads `linux-x86_64` and still does not
count. The record's `virtualized` field does not tell a virtual machine from an
emulator.

## Results

A figure is entered only from a run whose record names that host class. A figure
from a Mac or from a translated run is never entered.

The native x86-64 Linux rows come from the `adapter` job of the `Native contract`
workflow, started by hand three times at one commit on GitHub-hosted runners.
Those hosts are shared virtual machines. Each run is listed on its own; none is
averaged or picked as the best. The figures measure the commit, compiler and DOL
named in the row, not later commits.

| Host | CPU | Build (commit, inputs digest, compiler) | DOL | p50 ms | p95 ms | p99 ms | max ms | over budget | Run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Native x86-64 Linux (GitHub-hosted VM) | AMD EPYC 9V45 96-Core Processor | `bd46f715499e4cc919cc9eb37cb74ae91490432f`, `869265c5321bc83634cb9819331401d4e4d3ddd3d501c96898a9ad65f0c8e749`, cc (Debian 12.2.0-14+deb12u1) 12.2.0 | `fixtures/vector-relay/game.dol`, `1c2d21d73b03721866c35b5119aa0e06bb1f708e782af0dc4347540a122b4c5e` | 10.562 | 10.984 | 13.053 | 21.326 | 3 of 927 | [52590115015](https://github.com/szTheory/gamecubicle/actions/runs/52590115015) |
| Native x86-64 Linux (GitHub-hosted VM) | AMD EPYC 9V45 96-Core Processor | `bd46f715499e4cc919cc9eb37cb74ae91490432f`, `869265c5321bc83634cb9819331401d4e4d3ddd3d501c96898a9ad65f0c8e749`, cc (Debian 12.2.0-14+deb12u1) 12.2.0 | `fixtures/vector-relay/game.dol`, `1c2d21d73b03721866c35b5119aa0e06bb1f708e782af0dc4347540a122b4c5e` | 10.25 | 10.796 | 12.111 | 22.292 | 4 of 927 | [52592099979](https://github.com/szTheory/gamecubicle/actions/runs/52592099979) |
| Native x86-64 Linux (GitHub-hosted VM) | AMD EPYC 9V45 96-Core Processor | `bd46f715499e4cc919cc9eb37cb74ae91490432f`, `869265c5321bc83634cb9819331401d4e4d3ddd3d501c96898a9ad65f0c8e749`, cc (Debian 12.2.0-14+deb12u1) 12.2.0 | `fixtures/vector-relay/game.dol`, `1c2d21d73b03721866c35b5119aa0e06bb1f708e782af0dc4347540a122b4c5e` | 10.823 | 11.74 | 13.254 | 23.658 | 4 of 927 | [52592116533](https://github.com/szTheory/gamecubicle/actions/runs/52592116533) |
| Steam Deck | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured |

In each of the three runs in the table p99 is under the 16.683 ms budget, and some
single fields miss it: 3, 4 and 4 of 927. This holds for that CPU model only.
Another hosted run, on an Intel Xeon 8370C, was over budget: p50 18.374 ms, p95
18.567 ms, all 927 fields over. That was run 52599461464, at merge commit
`e7c2dc3a9184cd5e3d2cf482d7f107bd5f98a703` with inputs digest
`508e8cd987c9749f41911dc7a7f7d23d0cd30ffdf9a9dd20f88b16b8e13dca13`,
cc (Debian 12.2.0-14+deb12u1) 12.2.0 and the same DOL. It is not a table row,
and no same-host comparison was made. Name the CPU with any pass or miss. The
Steam Deck has not been measured.

### Hosted records

Each line below is the `FIELD_TIME_RECORD` line from that run's log, in the order
of the table rows. Run 52590115015 shows as failed because its sanitizer job hit
a fixed 10 s limit on one negative control. Its `adapter` job, which printed the
record, passed.

```text
FIELD_TIME_RECORD {"advance_p95_ms":10.984,"build_inputs_sha256":"869265c5321bc83634cb9819331401d4e4d3ddd3d501c96898a9ad65f0c8e749","clock":"CLOCK_MONOTONIC","commit":"bd46f715499e4cc919cc9eb37cb74ae91490432f","compiler":"cc (Debian 12.2.0-14+deb12u1) 12.2.0","container_os":"Debian GNU/Linux 12 (bookworm)","cpu_brand":"AMD EPYC 9V45 96-Core Processor","cpu_clock":"CLOCK_THREAD_CPUTIME_ID","cpu_p95_ms":10.984,"dirty":false,"dmi_product":null,"dol":"fixtures/vector-relay/game.dol","dol_sha256":"1c2d21d73b03721866c35b5119aa0e06bb1f708e782af0dc4347540a122b4c5e","epp":null,"fields_per_pass":309,"flags":["-std=c17","-O3","-DNDEBUG","-Wall","-Wextra","-Wpedantic","-Werror"],"governor":null,"host_class":"linux-x86_64","host_os":null,"host_reason":null,"instructions_per_field":2702700,"load_after":0.71,"load_before":0.62,"logical_cpus":4,"max_ms":21.326,"over_budget_fields":3,"p50_ms":10.562,"p95_ms":10.984,"p99_ms":13.053,"pass_p95_ms":[10.764,10.819,11.448],"passes":3,"profile":"homebrew-paired-1","quiet":true,"read_p95_ms":0.0,"schema":"gamecubicle.field-time/1","tape_sha256":"2945bef4ad368783ef1b6911e6faf0294a8708feb34e3f22498c746c60a24b77","timed_fields":927,"virtualized":true,"workload":"relay"}
FIELD_TIME_RECORD {"advance_p95_ms":10.796,"build_inputs_sha256":"869265c5321bc83634cb9819331401d4e4d3ddd3d501c96898a9ad65f0c8e749","clock":"CLOCK_MONOTONIC","commit":"bd46f715499e4cc919cc9eb37cb74ae91490432f","compiler":"cc (Debian 12.2.0-14+deb12u1) 12.2.0","container_os":"Debian GNU/Linux 12 (bookworm)","cpu_brand":"AMD EPYC 9V45 96-Core Processor","cpu_clock":"CLOCK_THREAD_CPUTIME_ID","cpu_p95_ms":10.796,"dirty":false,"dmi_product":null,"dol":"fixtures/vector-relay/game.dol","dol_sha256":"1c2d21d73b03721866c35b5119aa0e06bb1f708e782af0dc4347540a122b4c5e","epp":null,"fields_per_pass":309,"flags":["-std=c17","-O3","-DNDEBUG","-Wall","-Wextra","-Wpedantic","-Werror"],"governor":null,"host_class":"linux-x86_64","host_os":null,"host_reason":null,"instructions_per_field":2702700,"load_after":0.72,"load_before":0.6,"logical_cpus":4,"max_ms":22.292,"over_budget_fields":4,"p50_ms":10.25,"p95_ms":10.796,"p99_ms":12.111,"pass_p95_ms":[10.729,10.86,10.671],"passes":3,"profile":"homebrew-paired-1","quiet":true,"read_p95_ms":0.0,"schema":"gamecubicle.field-time/1","tape_sha256":"2945bef4ad368783ef1b6911e6faf0294a8708feb34e3f22498c746c60a24b77","timed_fields":927,"virtualized":true,"workload":"relay"}
FIELD_TIME_RECORD {"advance_p95_ms":11.74,"build_inputs_sha256":"869265c5321bc83634cb9819331401d4e4d3ddd3d501c96898a9ad65f0c8e749","clock":"CLOCK_MONOTONIC","commit":"bd46f715499e4cc919cc9eb37cb74ae91490432f","compiler":"cc (Debian 12.2.0-14+deb12u1) 12.2.0","container_os":"Debian GNU/Linux 12 (bookworm)","cpu_brand":"AMD EPYC 9V45 96-Core Processor","cpu_clock":"CLOCK_THREAD_CPUTIME_ID","cpu_p95_ms":11.74,"dirty":false,"dmi_product":null,"dol":"fixtures/vector-relay/game.dol","dol_sha256":"1c2d21d73b03721866c35b5119aa0e06bb1f708e782af0dc4347540a122b4c5e","epp":null,"fields_per_pass":309,"flags":["-std=c17","-O3","-DNDEBUG","-Wall","-Wextra","-Wpedantic","-Werror"],"governor":null,"host_class":"linux-x86_64","host_os":null,"host_reason":null,"instructions_per_field":2702700,"load_after":0.82,"load_before":0.47,"logical_cpus":4,"max_ms":23.658,"over_budget_fields":4,"p50_ms":10.823,"p95_ms":11.74,"p99_ms":13.254,"pass_p95_ms":[11.768,12.234,11.298],"passes":3,"profile":"homebrew-paired-1","quiet":true,"read_p95_ms":0.0,"schema":"gamecubicle.field-time/1","tape_sha256":"2945bef4ad368783ef1b6911e6faf0294a8708feb34e3f22498c746c60a24b77","timed_fields":927,"virtualized":true,"workload":"relay"}
```

## Anarch

The second workload is the game: `fixtures/anarch/anarch.dol`, profile
`homebrew-cpu-1`, under the coverage segment of its input tape
(`fixtures/anarch/tape.txt`). That segment is 2781 game frames, and each stays on
screen for two fields, so a run times 5562 fields. It plays the segment once
untimed and then once timed. This takes some minutes, with nothing printed
between the `FIELD_TIME_HOST` line and the summary.

Timed, for each field: setting the pad, 2702700 retired instructions and reading
the latched 320x240 frame.

Not timed: reading the guest's frame count to choose the pad, the frame check,
reset and the four fields before the first frame. Every timed field is compared
with the frame that a host build of the game drew
(`fixtures/anarch/expected.tsv`), and one difference ends the run with no figure.
The check reads the whole frame between fields, so each field starts with caches
that have just held it.

Not included: the libretro core's colour conversion, presentation by RetroArch,
and sound, which this build of the game does not make.

### Anarch on a Steam Deck

Prepare the Deck as under [Steam Deck](#steam-deck): Desktop Mode, AC power,
nothing else running. In Konsole:

```sh
distrobox create --name gcbench --image debian:bookworm --yes
distrobox enter gcbench
sudo apt-get update
sudo apt-get install -y build-essential ca-certificates git python3
git clone --branch ci/phase-73 https://github.com/szTheory/gamecubicle.git ~/gamecubicle-field
cd ~/gamecubicle-field
python3 -I tools/field_time.py --workload anarch --require-host steam-deck
```

Skip `distrobox create` if the box exists. If the checkout exists, skip the clone
and run `git pull` after the `cd`. The branch note under
[Steam Deck](#steam-deck) applies.

Send back the `FIELD_TIME_RECORD` line. If the run stops because the host is not
classed `steam-deck`, send back the `FIELD_TIME_HOST` line instead, and the row
below stays unmeasured.

### Anarch results

| Host | CPU | Build (commit, inputs digest, compiler) | DOL | p50 ms | p95 ms | p99 ms | max ms | over budget | p95 against 16.683 ms | Run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Native x86-64 Linux (GitHub-hosted VM) | AMD EPYC 9V45 96-Core Processor | `9ee3ec01cac0150ea414cc5fefdcd4c36f6aeff2`, `68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4`, cc (Debian 12.2.0-14+deb12u1) 12.2.0 | `fixtures/anarch/anarch.dol`, `bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5` | 11.374 | 11.949 | 13.508 | 25.571 | 19 of 5562 | pass | [52879885145](https://github.com/szTheory/gamecubicle/actions/runs/52879885145) |
| Native x86-64 Linux (GitHub-hosted VM) | Intel(R) Xeon(R) 6975P-C | `9ee3ec01cac0150ea414cc5fefdcd4c36f6aeff2`, `68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4`, cc (Debian 12.2.0-14+deb12u1) 12.2.0 | `fixtures/anarch/anarch.dol`, `bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5` | 14.917 | 15.508 | 15.672 | 19.354 | 4 of 5562 | pass | [52879888141](https://github.com/szTheory/gamecubicle/actions/runs/52879888141) |
| Native x86-64 Linux (GitHub-hosted VM) | AMD EPYC 9V74 80-Core Processor | `9ee3ec01cac0150ea414cc5fefdcd4c36f6aeff2`, `68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4`, cc (Debian 12.2.0-14+deb12u1) 12.2.0 | `fixtures/anarch/anarch.dol`, `bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5` | 18.332 | 18.676 | 20.011 | 28.68 | 5534 of 5562 | miss | [52879890992](https://github.com/szTheory/gamecubicle/actions/runs/52879890992) |
| Native x86-64 Linux (GitHub-hosted VM) | AMD EPYC 9V45 96-Core Processor | `c54376f7b718b4d0432522c0d17558c408198988`, `68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4`, cc (Debian 12.2.0-14+deb12u1) 12.2.0 | `fixtures/anarch/anarch.dol`, `bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5` | 11.705 | 12.325 | 15.137 | 28.104 | 36 of 5562 | pass | [52902386399](https://github.com/szTheory/gamecubicle/actions/runs/52902386399) |
| Native x86-64 Linux (GitHub-hosted VM) | AMD EPYC 7763 64-Core Processor | `c54376f7b718b4d0432522c0d17558c408198988`, `68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4`, cc (Debian 12.2.0-14+deb12u1) 12.2.0 | `fixtures/anarch/anarch.dol`, `bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5` | 22.316 | 23.134 | 25.248 | 31.873 | 5562 of 5562 | miss | [52902399424](https://github.com/szTheory/gamecubicle/actions/runs/52902399424) |
| Native x86-64 Linux (GitHub-hosted VM) | AMD EPYC 9V45 96-Core Processor | `c54376f7b718b4d0432522c0d17558c408198988`, `68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4`, cc (Debian 12.2.0-14+deb12u1) 12.2.0 | `fixtures/anarch/anarch.dol`, `bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5` | 10.92 | 11.25 | 11.437 | 16.866 | 1 of 5562 | pass | [52902412569](https://github.com/szTheory/gamecubicle/actions/runs/52902412569) |
| Steam Deck, Anarch | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured |

PERF-03, the Steam Deck speed result for the game, is open until that run.
Interpreter speed work is planned only if a recorded Steam Deck p95 is at or
above 16.683 ms.

The `adapter` job of the `Native contract` workflow runs this workload only when
the workflow is started by hand, not for pull requests or pushes. It applies no
threshold. A hosted figure is reported with its CPU and is not Steam Deck
evidence.

The first three hosted rows come from that job, started by hand three times at
commit `9ee3ec01cac0150ea414cc5fefdcd4c36f6aeff2`. Each run is listed on its own.
The p95 is under the 16.683 ms budget on the AMD EPYC 9V45 and the Intel Xeon
6975P-C, and over it on the AMD EPYC 9V74: 18.676 ms, with 5534 of 5562 fields
over. Name the CPU with any pass or miss. In the same three runs the Vector Relay
p95 was 10.602, 14.542 and 17.095 ms on the same CPUs in that order, the last one
also over budget.

The last three rows come from the same job, started by hand three times at commit
`c54376f7b718b4d0432522c0d17558c408198988`, with the same inputs digest, compiler and
DOL. The p95 is under the budget in both AMD EPYC 9V45 runs and over it on the
AMD EPYC 7763: 23.134 ms, with 5562 of 5562 fields over. In the same three runs the
Vector Relay p95 was 10.541, 21.484 and 9.746 ms in row order; the AMD EPYC 7763 one is
also over budget.

### Anarch hosted records

The `FIELD_TIME_RECORD` line from each run's log, in the order of the table rows.

```text
FIELD_TIME_RECORD {"advance_p95_ms":11.947,"build_inputs_sha256":"68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4","clock":"CLOCK_MONOTONIC","commit":"9ee3ec01cac0150ea414cc5fefdcd4c36f6aeff2","compiler":"cc (Debian 12.2.0-14+deb12u1) 12.2.0","container_os":"Debian GNU/Linux 12 (bookworm)","cpu_brand":"AMD EPYC 9V45 96-Core Processor","cpu_clock":"CLOCK_THREAD_CPUTIME_ID","cpu_p95_ms":11.949,"dirty":false,"dmi_product":null,"dol":"fixtures/anarch/anarch.dol","dol_sha256":"bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5","epp":null,"fields_per_pass":5562,"flags":["-std=c17","-O3","-DNDEBUG","-Wall","-Wextra","-Wpedantic","-Werror"],"governor":null,"host_class":"linux-x86_64","host_os":null,"host_reason":null,"instructions_per_field":2702700,"load_after":1.28,"load_before":1.08,"logical_cpus":4,"max_ms":25.571,"over_budget_fields":19,"p50_ms":11.374,"p95_ms":11.949,"p99_ms":13.508,"pass_p95_ms":[11.949],"passes":1,"profile":"homebrew-cpu-1","quiet":false,"read_p95_ms":0.001,"schema":"gamecubicle.field-time/1","tape_sha256":"3a11c8c1d6e1eeee6dbeb3d3e34b9d73a4666cd3bd8759faf9a9da2184b88c47","timed_fields":5562,"virtualized":true,"workload":"anarch"}
FIELD_TIME_RECORD {"advance_p95_ms":15.505,"build_inputs_sha256":"68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4","clock":"CLOCK_MONOTONIC","commit":"9ee3ec01cac0150ea414cc5fefdcd4c36f6aeff2","compiler":"cc (Debian 12.2.0-14+deb12u1) 12.2.0","container_os":"Debian GNU/Linux 12 (bookworm)","cpu_brand":"Intel(R) Xeon(R) 6975P-C","cpu_clock":"CLOCK_THREAD_CPUTIME_ID","cpu_p95_ms":15.509,"dirty":false,"dmi_product":null,"dol":"fixtures/anarch/anarch.dol","dol_sha256":"bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5","epp":null,"fields_per_pass":5562,"flags":["-std=c17","-O3","-DNDEBUG","-Wall","-Wextra","-Wpedantic","-Werror"],"governor":null,"host_class":"linux-x86_64","host_os":null,"host_reason":null,"instructions_per_field":2702700,"load_after":1.13,"load_before":1.18,"logical_cpus":4,"max_ms":19.354,"over_budget_fields":4,"p50_ms":14.917,"p95_ms":15.508,"p99_ms":15.672,"pass_p95_ms":[15.508],"passes":1,"profile":"homebrew-cpu-1","quiet":false,"read_p95_ms":0.003,"schema":"gamecubicle.field-time/1","tape_sha256":"3a11c8c1d6e1eeee6dbeb3d3e34b9d73a4666cd3bd8759faf9a9da2184b88c47","timed_fields":5562,"virtualized":true,"workload":"anarch"}
FIELD_TIME_RECORD {"advance_p95_ms":18.67,"build_inputs_sha256":"68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4","clock":"CLOCK_MONOTONIC","commit":"9ee3ec01cac0150ea414cc5fefdcd4c36f6aeff2","compiler":"cc (Debian 12.2.0-14+deb12u1) 12.2.0","container_os":"Debian GNU/Linux 12 (bookworm)","cpu_brand":"AMD EPYC 9V74 80-Core Processor","cpu_clock":"CLOCK_THREAD_CPUTIME_ID","cpu_p95_ms":18.675,"dirty":false,"dmi_product":null,"dol":"fixtures/anarch/anarch.dol","dol_sha256":"bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5","epp":null,"fields_per_pass":5562,"flags":["-std=c17","-O3","-DNDEBUG","-Wall","-Wextra","-Wpedantic","-Werror"],"governor":null,"host_class":"linux-x86_64","host_os":null,"host_reason":null,"instructions_per_field":2702700,"load_after":1.2,"load_before":1.39,"logical_cpus":4,"max_ms":28.68,"over_budget_fields":5534,"p50_ms":18.332,"p95_ms":18.676,"p99_ms":20.011,"pass_p95_ms":[18.676],"passes":1,"profile":"homebrew-cpu-1","quiet":false,"read_p95_ms":0.009,"schema":"gamecubicle.field-time/1","tape_sha256":"3a11c8c1d6e1eeee6dbeb3d3e34b9d73a4666cd3bd8759faf9a9da2184b88c47","timed_fields":5562,"virtualized":true,"workload":"anarch"}
FIELD_TIME_RECORD {"advance_p95_ms":12.323,"build_inputs_sha256":"68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4","clock":"CLOCK_MONOTONIC","commit":"c54376f7b718b4d0432522c0d17558c408198988","compiler":"cc (Debian 12.2.0-14+deb12u1) 12.2.0","container_os":"Debian GNU/Linux 12 (bookworm)","cpu_brand":"AMD EPYC 9V45 96-Core Processor","cpu_clock":"CLOCK_THREAD_CPUTIME_ID","cpu_p95_ms":12.325,"dirty":false,"dmi_product":null,"dol":"fixtures/anarch/anarch.dol","dol_sha256":"bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5","epp":null,"fields_per_pass":5562,"flags":["-std=c17","-O3","-DNDEBUG","-Wall","-Wextra","-Wpedantic","-Werror"],"governor":null,"host_class":"linux-x86_64","host_os":null,"host_reason":null,"instructions_per_field":2702700,"load_after":1.05,"load_before":1.09,"logical_cpus":4,"max_ms":28.104,"over_budget_fields":36,"p50_ms":11.705,"p95_ms":12.325,"p99_ms":15.137,"pass_p95_ms":[12.325],"passes":1,"profile":"homebrew-cpu-1","quiet":false,"read_p95_ms":0.002,"schema":"gamecubicle.field-time/1","tape_sha256":"3a11c8c1d6e1eeee6dbeb3d3e34b9d73a4666cd3bd8759faf9a9da2184b88c47","timed_fields":5562,"virtualized":true,"workload":"anarch"}
FIELD_TIME_RECORD {"advance_p95_ms":23.13,"build_inputs_sha256":"68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4","clock":"CLOCK_MONOTONIC","commit":"c54376f7b718b4d0432522c0d17558c408198988","compiler":"cc (Debian 12.2.0-14+deb12u1) 12.2.0","container_os":"Debian GNU/Linux 12 (bookworm)","cpu_brand":"AMD EPYC 7763 64-Core Processor","cpu_clock":"CLOCK_THREAD_CPUTIME_ID","cpu_p95_ms":23.135,"dirty":false,"dmi_product":null,"dol":"fixtures/anarch/anarch.dol","dol_sha256":"bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5","epp":null,"fields_per_pass":5562,"flags":["-std=c17","-O3","-DNDEBUG","-Wall","-Wextra","-Wpedantic","-Werror"],"governor":null,"host_class":"linux-x86_64","host_os":null,"host_reason":null,"instructions_per_field":2702700,"load_after":1.28,"load_before":1.0,"logical_cpus":4,"max_ms":31.873,"over_budget_fields":5562,"p50_ms":22.316,"p95_ms":23.134,"p99_ms":25.248,"pass_p95_ms":[23.134],"passes":1,"profile":"homebrew-cpu-1","quiet":false,"read_p95_ms":0.006,"schema":"gamecubicle.field-time/1","tape_sha256":"3a11c8c1d6e1eeee6dbeb3d3e34b9d73a4666cd3bd8759faf9a9da2184b88c47","timed_fields":5562,"virtualized":true,"workload":"anarch"}
FIELD_TIME_RECORD {"advance_p95_ms":11.249,"build_inputs_sha256":"68185d76b5536c7d9803b62d1c068eab8f2c93334014b4611b632631a2825fe4","clock":"CLOCK_MONOTONIC","commit":"c54376f7b718b4d0432522c0d17558c408198988","compiler":"cc (Debian 12.2.0-14+deb12u1) 12.2.0","container_os":"Debian GNU/Linux 12 (bookworm)","cpu_brand":"AMD EPYC 9V45 96-Core Processor","cpu_clock":"CLOCK_THREAD_CPUTIME_ID","cpu_p95_ms":11.25,"dirty":false,"dmi_product":null,"dol":"fixtures/anarch/anarch.dol","dol_sha256":"bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5","epp":null,"fields_per_pass":5562,"flags":["-std=c17","-O3","-DNDEBUG","-Wall","-Wextra","-Wpedantic","-Werror"],"governor":null,"host_class":"linux-x86_64","host_os":null,"host_reason":null,"instructions_per_field":2702700,"load_after":1.04,"load_before":0.97,"logical_cpus":4,"max_ms":16.866,"over_budget_fields":1,"p50_ms":10.92,"p95_ms":11.25,"p99_ms":11.437,"pass_p95_ms":[11.25],"passes":1,"profile":"homebrew-cpu-1","quiet":false,"read_p95_ms":0.002,"schema":"gamecubicle.field-time/1","tape_sha256":"3a11c8c1d6e1eeee6dbeb3d3e34b9d73a4666cd3bd8759faf9a9da2184b88c47","timed_fields":5562,"virtualized":true,"workload":"anarch"}
```

## Limits

- This is not a QUAL-02 sitting. It changes no bound or verdict there.
- The Vector Relay workload spends nearly all its guest instructions in a short
  status poll loop, so its field time does not predict other software.
- The Anarch figures cover its coverage segment only. Other levels and inputs are
  not timed.
- A shared virtual machine varies between runs, and its CPU model can differ
  from one run to the next.
- Load and the CPU performance profile affect figures. The record carries both
  load readings, the governor and the EPP. `quiet` is true when both readings
  were at most a quarter of the logical CPU count. It is a label; a busy run is
  not refused.
- A figure holds only for the commit, compiler and DOL its record names.
