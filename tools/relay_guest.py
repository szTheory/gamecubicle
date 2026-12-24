"""Original Vector Relay timing and gameplay DOL writer."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paired_guest import Program, byte_to_fifo, dol_image, gx_streams, quad, POSITION

ROOT = Path(__file__).resolve().parents[1] / "fixtures/vector-relay"


def setup(p):
    p.load(20, POSITION)
    p.load(24, 0xcc008000)
    p.load(10, 0xcc006400)
    p.load(11, 0xcc002000)
    for offset, value in ((0, 0xc0), (2, 1), (12, 0), (14, 501), (16, 0), (18, 501),
                          (28, 1), (30, 0x1000), (36, 1), (38, 0x1000), (72, 0x202), (74, 0)):
        p.addi(12, 0, value)
        p.sth(12, offset, 11)
    p.emit(0x7c0006ac, "eieio")
    p.load(12, 0x00400300)
    p.stw(12, 0, 10)
    p.load(12, 0x01000080)
    p.stw(12, 48, 10)


def poll(p):
    # Only a successful poll may consume the high/low pair. Acknowledging
    # NOREP prevents a stale error from being mistaken for another sample.
    p.label("poll")
    p.lwz(13, 56, 10)
    p.rlwinm(14, 13, 8, 24, 31)
    p.andi(16, 14, 8)
    p.bne("missing")
    p.andi(16, 14, 32)
    p.beq("poll")
    p.lwz(13, 4, 10)
    p.lwz(16, 8, 10)
    p.rlwinm(14, 13, 16, 16, 31)
    p.branch("connected")
    p.label("missing")
    p.load(13, 0x08000000)
    p.stw(13, 56, 10)


def clear(p):
    prefix, _ = gx_streams()
    for value in prefix:
        byte_to_fifo(p, value)
    quad(p, ((0, 0), (32, 0), (32, 12), (0, 12)), 0)


def copy(p):
    _, suffix = gx_streams()
    for value in suffix:
        byte_to_fifo(p, value)
    p.branch("poll")


def probe(p):
    p.addi(6, 0, 0)
    p.branch("draw")
    poll(p)
    p.addi(6, 0, 0)
    p.branch("draw")
    p.label("connected")
    p.andi(6, 14, 15)
    p.addi(6, 6, 1)
    p.label("draw")
    p.stw(6, 0, 20)
    p.addi(8, 6, 1)
    clear(p)
    quad(p, ((("r", 6), 0), (("r", 8), 0), (("r", 8), 1), (("r", 6), 1)), 255)
    copy(p)


def build(name, writer):
    p = Program()
    setup(p)
    writer(p)
    raw = dol_image(p.finish(), bytes(832))
    inventory = {"sha256": hashlib.sha256(raw).hexdigest(), "labels": p.labels,
                 "words": [[name, operands] for _, _, name, operands in p.notes]}
    return {ROOT / (name+".dol"): raw,
            ROOT / (name+".json"): (json.dumps(inventory, separators=(",", ":"))+"\n").encode()}


def branch(p, name, condition, target):
    p.branch_cond(12, condition, target, name)


def move(p):
    # r3/r4 are signed quarter-cell positions, r5 elapsed, r6 score,
    # r7 terminal state, r8 restart armed, r9 hazard column.
    for axis, mask, negative, positive in (("x", 3, 1, 2), ("y", 12, 8, 4)):
        p.andi(15, 14, mask)
        p.addi(16, 0, 0)
        p.cmpwi(15, negative)
        p.bne(axis+"positive")
        p.addi(16, 0, -1)
        p.label(axis+"positive")
        p.cmpwi(15, positive)
        p.bne(axis+"store")
        p.addi(16, 0, 1)
        p.label(axis+"store")
        p.sth(16, 4 if axis == "x" else 6, 20)
    p.emit(0x1014b00c, "psq_lx", (0, 20, 22, 0, 0))
    p.emit(0x1035b00c, "psq_lx", (1, 21, 22, 0, 0))
    p.label("update")
    p.emit(0x1040082a, "ps_add", (2, 0, 1))
    p.emit(0x1054b00e, "psq_stx", (2, 20, 22, 0, 0))
    for reg, offset, limit in ((3, 0, 60), (4, 2, 16)):
        name = "clamp"+str(reg)
        p.dform(40, reg, 20, offset, "lhz")
        p.andi(15, reg, 0x8000)
        p.beq(name+"upper")
        p.addi(reg, 0, 0)
        p.label(name+"upper")
        p.cmpwi(reg, limit)
        p.branch_cond(4, 1, name+"done", "ble")
        p.addi(reg, 0, limit)
        p.label(name+"done")
        p.sth(reg, offset, 20)
    p.addi(5, 5, 1)
    p.andi(15, 5, 7)
    p.bne("cells")
    p.addi(9, 9, -1)
    p.andi(9, 9, 15)
    p.label("cells")
    p.rlwinm(17, 3, 30, 2, 31)
    p.rlwinm(18, 4, 30, 2, 31)
    p.cmpwi(18, 2)
    p.bne("targets")
    # Compare columns by matching each hazard position through subtraction.
    p.emit(0x7c000050 | (15 << 21) | (9 << 16) | (17 << 11), "subf", (15, 9, 17))
    p.cmpwi(15, 0)
    p.beq("loss")
    p.label("targets")
    for index, (x, y) in enumerate(((4, 2), (6, 0), (8, 2))):
        next_target = "next"+str(index)
        p.cmpwi(6, index)
        p.bne(next_target)
        p.cmpwi(17, x)
        p.bne("timeout")
        p.cmpwi(18, y)
        p.bne("timeout")
        p.addi(6, 6, 1)
        p.branch("timeout")
        p.label(next_target)
    p.label("timeout")
    p.cmpwi(6, 3)
    p.bne("limit")
    p.addi(7, 0, 1)
    p.branch("draw")
    p.label("limit")
    p.cmpwi(5, 120)
    p.bne("draw")
    p.label("loss")
    p.addi(7, 0, 2)


def square(p, x, y, gray, width=2):
    if isinstance(x, tuple):
        p.addi(27, x[1], width)
        right = ("r", 27)
    else:
        right = x+width
    if isinstance(y, tuple):
        p.addi(28, y[1], 2)
        bottom = ("r", 28)
    else:
        bottom = y+2
    quad(p, ((x, y), (right, y), (right, bottom), (x, bottom)), gray)


def draw(p):
    p.label("draw")
    for reg in (5, 6, 7, 9):
        p.stw(reg, 8+4*(reg-5), 20)
    clear(p)
    for index, (x, y) in enumerate(((8, 6), (12, 2), (16, 6))):
        p.cmpwi(6, index)
        branch(p, "bgt", 1, "score"+str(index))
        p.beq("bright"+str(index))
        square(p, x, y, 64)
        p.branch("end"+str(index))
        p.label("bright"+str(index))
        square(p, x, y, 192)
        p.branch("end"+str(index))
        p.label("score"+str(index))
        square(p, 4*index, 0, 255)
        p.label("end"+str(index))
    p.rlwinm(19, 9, 1, 0, 30)
    square(p, ("r", 19), 6, 128)
    p.cmpwi(18, 2)
    p.bne("player")
    p.emit(0x7c000050 | (15 << 21) | (9 << 16) | (17 << 11), "subf", (15, 9, 17))
    p.cmpwi(15, 0)
    p.beq("status")
    p.label("player")
    p.rlwinm(26, 17, 1, 0, 30)
    p.rlwinm(29, 18, 1, 0, 30)
    p.addi(29, 29, 2)
    square(p, ("r", 26), ("r", 29), 255)
    p.label("status")
    p.cmpwi(7, 0)
    p.beq("copy")
    p.cmpwi(7, 1)
    p.beq("won")
    square(p, 16, 0, 128, 16)
    p.branch("copy")
    p.label("won")
    square(p, 16, 0, 255, 16)
    p.label("copy")
    copy(p)


def game(p):
    p.load(12, 0x02070207)
    p.mtspr(912, 12)
    p.load(12, 0x20000000)
    p.mtspr(920, 12)
    p.emit(0x4c00012c, "isync")
    p.addi(21, 20, 4)
    p.addi(22, 0, 0)
    p.label("restart")
    for reg, value in ((3, 8), (4, 8), (5, 0), (6, 0), (7, 0), (8, 0),
                       (9, 10), (17, 2), (18, 2)):
        p.addi(reg, 0, value)
    p.sth(3, 0, 20)
    p.sth(4, 2, 20)
    p.branch("draw")
    poll(p)
    p.addi(8, 0, 0)
    p.branch("poll")
    p.label("connected")
    p.cmpwi(7, 0)
    p.beq("play")
    p.andi(15, 14, 256)
    p.bne("pressed")
    p.addi(8, 0, 1)
    p.branch("poll")
    p.label("pressed")
    p.cmpwi(8, 1)
    p.beq("restart")
    p.branch("poll")
    p.label("play")
    move(p)
    draw(p)



def generated():
    return {**build("probe", probe), **build("game", game)}


if __name__ == "__main__":
    for path, raw in generated().items():
        path.write_bytes(raw)
