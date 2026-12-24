# Vector Relay

The white player starts at cell (2,2) on a 16×5 board. Move with the D-pad.
Opposite directions cancel independently. Each connected field adds one signed
quarter-cell per active axis, including diagonals. Clamp quarter coordinates to
[0,60] and [0,16] before flooring to cells. Hold to continue. Start and A have
the same restart function. Other buttons and analog values are ignored.

Collect the bright target at (4,2), then (6,0), then (8,2). The hazard starts
at (10,2) and moves left every eight connected playing fields, wrapping from
0 to 15. After both moves, sharing a cell with the hazard loses immediately.
Otherwise collect the next target, win on the third, or lose at field 120.
Only the resulting cells count. Terminal fields freeze the board. A connected
release after terminal entry arms restart. A subsequent press restores boot
without moving. Holding through entry or reconnect cannot restart. Missing
input freezes the round and disarms restart. Reset reloads boot and keeps
the host pad, which first affects field two.

Each cell covers 2×2 pixels starting at (2x,2y+2). Draw black, future targets
(gray 64), current target (192), hazard (128), then player (255). Remove
collected targets. On collision draw the hazard over the player. Three
white 2×2 score squares start at x=0,4,8 on row zero. A white bar at x=16
through 31 on rows 0 and 1 signals victory. Loss uses gray 128 there.
Luma codes for 0,64,128,192,255 are 16,71,126,181,235. Chroma is 128.

Profile 9 direct DOL. Configure both parities for 501 preblank, 24 active
half-lines, no equalization or postblank. Boot latches at tick 8108100.
Each subsequent field samples port 0 at start +231660 and latches at
start +8108100. One field costs 2702700 retired instructions. The host
sets input at the preceding boundary. These are software model predictions.

The project-authored Python 3 standard library word writer reuses the
[marker writer](../../tools/paired_guest.py) and its GX setup. The
[separate reference](../../tools/relay_reference.py) uses integer rules and
literal luma, without the writer or emulator. The [admission check](../../tools/relay_check.py)
uses the independent CPU and paired decoders. Require a complete text
inventory, exact image digest and matching operands before running either
the timing probe or game. Each is a single text and single data DOL with
no linked runtime, SDK, firmware or external assets. Original source,
tapes and generated data follow the project's Apache-2.0 terms. Exact
redistribution requires separate review.

Baseline is the existing five-field marker replay. Bound each new field
to 2702700 instructions with calls of at most 4096. Limit the timing test
to 16 fields and the main game replay to 64 fields per run. Exercise
timeout separately within 121 fields. Use a 30-second offline check
and measure native replay cost before enrolling longer runs.
