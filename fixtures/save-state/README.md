# Uninterrupted replay observations

Each row gives tape, zero-based field, port 0 button mask, FNV-1a 64 of
packed YUYV and exclusive PCM serial. All samples are silent. Each tape starts
fresh with a standard pad. Advance 2,702,700 instructions per field in slices
of at most 4096. Expect parity index modulo two and latch tick
(index + 1) × 8,108,100. PCM ends at eight times the number of complete
80,928-tick blocks.

Captured with the unmodified v0.4.0 C core at -O3 via the public API.
The board and wrong tapes use profile 7 and the local DOL reproduced with
tools/build_game_2048.py against fixtures/game-2048/producer.json.
The seven settled board fields match the independent oracle rendered by
tools/game_2048_reference.py. Wrong substitutes left for the first right.
The win and branch tapes use profile 9 with fixtures/vector-relay/game.dol.
Win matches every raw frame in the independent frames.tsv win sequence,
including victory at field 24 and restart at 27. Branch holds left from field
4 instead of continuing right. Compare the last field of each alternate tape
with the corresponding main field to see divergence.
