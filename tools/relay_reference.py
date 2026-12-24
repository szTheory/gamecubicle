"""Integer-only Vector Relay expectations. No guest or emulator imports."""
from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/vector-relay"
TARGETS = [(4, 2), (6, 0), (8, 2)]
FIELD = 8108100
POLL = 231660
# Each run starts with a boot field. -1 means disconnected.
TAPES = {
    "win": [2]*8 + [10]*8 + [6]*8 + [256, 0, 256],
    "loss": [2]*20 + [0]*3 + [256]*2 + [0, -1, 256, 0, 256],
    "timeout": [8]*8 + [0]*112,
    "priority": [0]*40 + [2]*8,
    "upper": [10]*8 + [2]*44 + [4]*4 + [4]*2,
    "edges": [15, -1, 10, 5] + [9]*12 + [6]*4,
}


def picture(x, y, score, hazard, result):
    rows = [bytearray([16]*32) for _ in range(12)]

    def square(column, row, value):
        for line in rows[row:row+2]:
            line[column:column+2] = bytes([value, value])

    for index in range(score, 3):
        column, row = TARGETS[index]
        square(2*column, 2*row+2, 181 if index == score else 71)
    square(2*hazard, 6, 126)
    if (x, y) != (hazard, 2):
        square(2*x, 2*y+2, 235)
    for index in range(score):
        square(4*index, 0, 235)
    if result:
        for row in rows[:2]:
            row[16:] = bytes([235 if result == 1 else 126])*16
    return bytes(component for row in rows for pixel in row for component in (pixel, 128))


def tape(name):
    x, y, elapsed, score, result, armed = 8, 8, 0, 0, 0, False
    for n, buttons in enumerate([0] + TAPES[name]):
        if buttons < 0:
            armed = False
        elif result:
            if not buttons & 256:
                armed = True
            elif armed:
                x, y, elapsed, score, result, armed = 8, 8, 0, 0, 0, False
        elif n:
            dx = bool(buttons & 2) - bool(buttons & 1)
            dy = bool(buttons & 4) - bool(buttons & 8)
            x = min(60, max(0, x + dx))
            y = min(16, max(0, y + dy))
            elapsed += 1
            if (x//4, y//4) == ((10-elapsed//8)%16, 2):
                result = 2
            else:
                if (x//4, y//4) == TARGETS[score]:
                    score += 1
                if score == 3:
                    result = 1
                elif elapsed == 120:
                    result = 2
        hazard = (10-elapsed//8)%16
        frame = picture(x//4, y//4, score, hazard, result)
        yield (name, n, buttons, n*FIELD, n*FIELD+POLL if n else 0,
               (n+1)*FIELD, x, y, elapsed, score, result, hazard, frame.hex())


def records():
    for name in TAPES:
        yield from tape(name)


def serialize():
    return "".join(" ".join(map(str, row)) + "\n" for row in records())


if __name__ == "__main__":
    (FIXTURE / "frames.tsv").write_text(serialize(), encoding="ascii")
