# Phase 21 Evidence

Newly executed evidence of Phase 21. Each recorded value is a single line pasted from a tool or driver output, never typed.

## Tracer (plan 21-03, task 1)

The guest is the byte-identical copy of the Phase 19 deciding product, run on profile homebrew-int-1 from the scratch output of `tools/build_irq.py --scratch`, with the v0.6 literal tape applied at its exact guest-time ticks, in calls of at most 4096 instructions, until the end of the 19-field window. The driver is a throwaway program kept outside the repository and is not committed; the agreement line below comes from the committed `--compare-counters` mode.

oracle_counters: {"dec_entries": 0, "ext_entries": 19, "frame_word": 9, "si_entries": 0, "spurious_entries": 0, "vi_entries": 18}
inspector_counters: {"vi_entries": 18, "si_entries": 0, "dec_entries": 0, "spurious_entries": 0, "ext_entries": 19, "frame_word": 9}
tracer_agreement: equal
tracer_retired: 51351300
tracer_final_stop: GC_BUDGET_EXHAUSTED
tracer_host: Darwin arm64

The counters other than ext_entries are the guest's handler counters read from its mailbox words 20 to 25; ext_entries is the inspector's taken_external count at the window end (the guest's own mailbox copy of it is 18 at the done label).

## Replay (plan 21-03, task 3)

The explicit compile replay of `tools/build_irq.py --rebuild` with the pinned, cached producer archive, in an isolated temporary directory, compared byte for byte with `fixtures/irq/fixture.elf`. The two values below are the product_sha256 and guest_producer_invocations members of the JSON the command printed. The archive is identified by its pinned digest only.

replay_product_sha256: e1dfb90558a5c07715f885d0ef0470f562c18472f4ae46cb491b99d2bfcb1900
replay_producer_invocations: 1
replay_archive_sha256: 75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d
replay_status: passed
