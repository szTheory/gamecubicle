# Marker guest

The original source is [the word writer](../../tools/paired_guest.py).
The guest and its literal coordinate data, tape and expected frames were
authored for GameCubicle. The FIFO configuration uses the project's existing
[GX contract](../game-gx/guest.c). The instruction fields are checked against
the sources in the [ledger](../paired-oracle/ledger.md). No SDK, firmware,
game content or external libraries are linked. Project-authored source and
data fall under the repository's Apache-2.0 license. The generated DOL is
a direct serialization of those words and data. Its hash is recorded in
[the inventory](encodings.json). Redistribution of the exact candidate
requires separate publication review.

Use Python 3 with its standard library to run
`python3 -I tools/paired_guest.py --generate` and
`python3 -I tools/paired_check.py`. The production path writes a DOL with
one text and one data segment. The checker parses the entry point and
instruction fields separately and compares every operand to the source
inventory. The guest writes signed-byte pairs at 0x80011300 with a mailbox
at 0x80011304. Four iterations each have a bounded wait for port 0.
The host sets input at the preceding field end and captures the next field
after each movement. The expected frame comes from the literal coordinates
and the documented luma and chroma codes. A stopped sample repeats the
previous frame. The host bounds retirement even at the final idle branch.
