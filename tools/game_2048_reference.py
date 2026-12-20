#!/usr/bin/env python3
"""Independent source-level oracle for a scripted 2048 game.

The model re-implements the pinned upstream rules (initBoard, addRandom, findTarget,
slideArray, rotateBoard and the four moves), the project LCG from the frozen contract,
and the 128x128 grey renderer.  It derives every checkpoint from the contract, the
literal direction tape and the rules alone; it never reads a guest build, an emulator
frame or the local upstream file.

  --check        derive every checkpoint and compare the frozen oracle and freeze
  --self-test    refuse a changed merge rule, LCG, luma and contract (five mutants)
  --freeze       replace fixtures/game-2048/{oracle,freeze}.json atomically
  --emit-frames  write one 128x128 grey frame per checkpoint to a new directory
"""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import game_inputs  # noqa: E402

ROOT = game_inputs.ROOT
CONTRACT = "fixtures/game-2048/contract.json"
TAPE = "fixtures/game-2048/tape.json"
EXPECTED = "fixtures/game-2048/oracle.json"
FREEZE = "fixtures/game-2048/freeze.json"
SCHEMA = "gamecubicle.game-2048.expected.v1"
FREEZE_SCHEMA = "gamecubicle.game-2048.freeze.v1"
TAPE_SCHEMA = "gamecubicle.game-2048.tape.v1"
ROLES = (
    ("contract", CONTRACT),
    ("tape", TAPE),
    ("reference", "tools/game_2048_reference.py"),
    ("inputs", "tools/game_inputs.py"),
    ("upstream_admission", "fixtures/upstream/admission.json"),
    ("oracle", EXPECTED),
)
SIZE = 4
CELL = 32
BORDER = 2
INNER = CELL - 2 * BORDER
TEMPORARY_SUFFIX = ".47-02.tmp"

# The frozen contract.  Both the guest and this oracle implement exactly these values;
# a contract file that differs in any key, value or JSON type is refused.
EXPECTED_CONTRACT = {
    "schema": "gamecubicle.game-2048.contract.v1",
    "geometry": {"width": 128, "height": 128},
    "board": {"size": 4, "cell": 32, "border": 2},
    "palette": {
        "background": 16,
        "digit": 235,
        "tiles": [16, 32, 48, 64, 80, 96, 112, 128, 144, 160, 176, 192],
    },
    "glyphs": {
        "width": 3,
        "height": 5,
        "scale": 2,
        "digits": [
            [7, 5, 5, 5, 7],
            [2, 6, 2, 2, 7],
            [7, 1, 7, 4, 7],
            [7, 1, 7, 1, 7],
            [5, 5, 7, 1, 1],
            [7, 4, 7, 1, 7],
            [7, 4, 7, 5, 7],
            [7, 1, 1, 1, 1],
            [7, 5, 7, 5, 7],
            [7, 5, 7, 1, 7],
        ],
    },
    "rng": {"multiplier": 1103515245, "increment": 12345, "shift": 16, "mask": 32767, "seed": 0},
    "vi": {"vtr": 2048, "dcr": 1, "vto": 269, "vte": 269, "picture": 2056,
           "horizontal_scale": 0, "base": 69632},
    "si": {"control": 4194560, "command": 16777344},
    "field_timebase": 675675,
    "tape": {
        "schema": TAPE_SCHEMA,
        "max_events": 12,
        "directions": ["left", "right", "up", "down"],
        "checkpoint_prefix": "move_",
    },
    "frame_digest": {
        "kind": "fnv1a64",
        "bytes": 16384,
        "order": "row_major_grey8",
        "offset_basis": "0xcbf29ce484222325",
        "prime": "0x100000001b3",
    },
}

# Independent merge controls: input line, expected output line, expected score.  These
# are facts about the upstream slide rule, authored here to exercise the single-merge
# stop rule; they are not a copy of the upstream source's test list.
MERGE_CONTROLS = (
    ((1, 1, 2, 0), (2, 2, 0, 0), 4),
    ((1, 1, 1, 1), (2, 2, 0, 0), 8),
    ((2, 2, 1, 1), (3, 2, 0, 0), 12),
    ((1, 0, 1, 0), (2, 0, 0, 0), 4),
    ((0, 0, 0, 1), (1, 0, 0, 0), 0),
    ((3, 0, 1, 1), (3, 2, 0, 0), 4),
)


class ReferenceError(ValueError):
    """A stable source or expected-value refusal."""


def require(ok, msg):
    if not ok:
        raise ReferenceError(msg)


def _typed_equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if type(actual) is dict:
        return set(actual) == set(expected) and all(_typed_equal(actual[k], expected[k]) for k in actual)
    if type(actual) is list:
        return len(actual) == len(expected) and all(_typed_equal(a, b) for a, b in zip(actual, expected))
    return actual == expected


def _object(value, keys, where):
    if type(value) is not dict or set(value) != set(keys):
        raise ReferenceError("%s: invalid object shape" % where)
    return value


def read(path, root=ROOT):
    return game_inputs.read_regular(path, game_inputs.MAX_JSON_BYTES, root=root)


def digest(data):
    return {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _load_contract(root=ROOT):
    contract = game_inputs.strict_json(read(CONTRACT, root))
    _validate_contract(contract)
    return contract


def _validate_contract(contract):
    require(_typed_equal(contract, EXPECTED_CONTRACT), "contract differs from the frozen values")


def _validate_tape(tape, contract):
    _object(tape, ("schema", "events"), "tape")
    require(tape["schema"] == contract["tape"]["schema"], "tape: unsupported schema")
    events = tape["events"]
    maximum = contract["tape"]["max_events"]
    require(type(events) is list and 1 <= len(events) <= maximum, "tape.events: invalid count")
    directions = contract["tape"]["directions"]
    prefix = contract["tape"]["checkpoint_prefix"]
    names = set()
    for index, event in enumerate(events, 1):
        _object(event, ("direction", "checkpoint"), "tape.events[%d]" % (index - 1))
        require(type(event["direction"]) is str and event["direction"] in directions,
                "tape.events[%d].direction: unknown direction" % (index - 1))
        require(type(event["checkpoint"]) is str and event["checkpoint"] == "%s%d" % (prefix, index),
                "tape.events[%d].checkpoint: invalid checkpoint name" % (index - 1))
        require(event["checkpoint"] not in names, "tape.events[%d].checkpoint: duplicate name" % (index - 1))
        names.add(event["checkpoint"])


class Model:
    """The project LCG plus the upstream empty-cell spawn rule."""

    def __init__(self, contract):
        rng = contract["rng"]
        self.multiplier = rng["multiplier"]
        self.increment = rng["increment"]
        self.shift = rng["shift"]
        self.mask = rng["mask"]
        self.state = rng["seed"]

    def rand(self):
        self.state = (self.state * self.multiplier + self.increment) & 0xFFFFFFFF
        return (self.state >> self.shift) & self.mask


def _find_target(array, x, stop):
    if x == 0:
        return 0
    t = x - 1
    while True:
        if array[t] != 0:
            return t if array[t] == array[x] else t + 1
        if t == stop:
            return t
        t -= 1


def _slide(array, score, merge_stop=True, double_merge=False):
    stop = 0
    success = False
    for x in range(SIZE):
        if array[x] == 0:
            continue
        t = _find_target(array, x, stop)
        if t != x:
            if array[t] == 0:
                array[t] = array[x]
            elif array[t] == array[x]:
                array[t] += 2 if double_merge else 1
                score[0] += 1 << array[t]
                if merge_stop:
                    stop = t + 1
            array[x] = 0
            success = True
    return success


def _rotate(board):
    n = SIZE
    for i in range(n // 2):
        for j in range(i, n - i - 1):
            tmp = board[i][j]
            board[i][j] = board[j][n - i - 1]
            board[j][n - i - 1] = board[n - i - 1][n - j - 1]
            board[n - i - 1][n - j - 1] = board[n - j - 1][i]
            board[n - j - 1][i] = tmp


def _move_up(board, score, merge_stop, double_merge):
    success = False
    for x in range(SIZE):
        success |= _slide(board[x], score, merge_stop, double_merge)
    return success


def _move_left(board, score, merge_stop, double_merge):
    _rotate(board)
    success = _move_up(board, score, merge_stop, double_merge)
    _rotate(board)
    _rotate(board)
    _rotate(board)
    return success


def _move_right(board, score, merge_stop, double_merge):
    _rotate(board)
    _rotate(board)
    _rotate(board)
    success = _move_up(board, score, merge_stop, double_merge)
    _rotate(board)
    return success


def _move_down(board, score, merge_stop, double_merge):
    _rotate(board)
    _rotate(board)
    success = _move_up(board, score, merge_stop, double_merge)
    _rotate(board)
    _rotate(board)
    return success


def _apply_move(board, score, direction, merge_stop=True, double_merge=False):
    if direction == "up":
        return _move_up(board, score, merge_stop, double_merge)
    if direction == "left":
        return _move_left(board, score, merge_stop, double_merge)
    if direction == "right":
        return _move_right(board, score, merge_stop, double_merge)
    if direction == "down":
        return _move_down(board, score, merge_stop, double_merge)
    raise ReferenceError("unknown direction")


def _add_random(board, model):
    empty = [(x, y) for x in range(SIZE) for y in range(SIZE) if board[x][y] == 0]
    if not empty:
        return
    x, y = empty[model.rand() % len(empty)]
    board[x][y] = (model.rand() % 10) // 9 + 1


def _count_empty(board):
    return sum(1 for x in range(SIZE) for y in range(SIZE) if board[x][y] == 0)


def _find_pair_down(board):
    for x in range(SIZE):
        for y in range(SIZE - 1):
            if board[x][y] == board[x][y + 1]:
                return True
    return False


def _game_ended(board):
    if _count_empty(board) > 0:
        return False
    if _find_pair_down(board):
        return False
    rotated = [row[:] for row in board]
    _rotate(rotated)
    return not _find_pair_down(rotated)


def _merge_controls(merge_stop=True, double_merge=False):
    for line, expected, points in MERGE_CONTROLS:
        array = list(line)
        score = [0]
        _slide(array, score, merge_stop, double_merge)
        require(tuple(array) == expected and score[0] == points,
                "merge control %r failed" % (line,))


def _gray(luma):
    return max(0, min(255, (298 * (luma - 16) + 128) // 256))


def _render(board, contract):
    width = contract["geometry"]["width"]
    height = contract["geometry"]["height"]
    palette = contract["palette"]
    tiles = palette["tiles"]
    background = palette["background"]
    field = [[background] * width for _ in range(height)]
    for cx in range(SIZE):
        for cy in range(SIZE):
            exponent = board[cx][cy]
            if exponent == 0:
                continue
            exponent = min(exponent, len(tiles) - 1)
            x0 = CELL * cx + BORDER
            y0 = CELL * cy + BORDER
            luma = tiles[exponent]
            for y in range(y0, y0 + INNER):
                row = field[y]
                for x in range(x0, x0 + INNER):
                    row[x] = luma
            _draw_digits(field, contract, cx, cy, exponent)
    return field


def _draw_digits(field, contract, cx, cy, exponent):
    number = 1 << exponent
    digits = [int(c) for c in str(number)]
    count = len(digits)
    glyph = contract["glyphs"]["digits"]
    scale = contract["glyphs"]["scale"]
    glyph_width = contract["glyphs"]["width"] * scale
    glyph_height = contract["glyphs"]["height"] * scale
    x0 = CELL * cx + BORDER + (INNER - glyph_width * count) // 2
    y0 = CELL * cy + BORDER + (INNER - glyph_height) // 2
    luma = contract["palette"]["digit"]
    for index, digit in enumerate(digits):
        for row in range(contract["glyphs"]["height"]):
            bits = glyph[digit][row]
            for column in range(contract["glyphs"]["width"]):
                if not bits & (1 << (contract["glyphs"]["width"] - 1 - column)):
                    continue
                px = x0 + glyph_width * index + scale * column
                py = y0 + scale * row
                for dy in range(scale):
                    for dx in range(scale):
                        field[py + dy][px + dx] = luma


def _fnv1a64(data, offset_basis, prime):
    value = offset_basis
    for byte in data:
        value ^= byte
        value = (value * prime) & 0xFFFFFFFFFFFFFFFF
    return value


def _grey_bytes(board, contract):
    return bytes(_gray(luma) for row in _render(board, contract) for luma in row)


def _checkpoint(name, board, score, state, contract, direction=None):
    grey = _grey_bytes(board, contract)
    frame = contract["frame_digest"]
    require(len(grey) == frame["bytes"], "frame: grey byte count differs from the contract")
    record = {
        "name": name,
        "board": [list(column) for column in board],
        "score": score,
        "rng_state": "0x%08x" % state,
        "frame_digest": "%016x" % _fnv1a64(grey, int(frame["offset_basis"], 16), int(frame["prime"], 16)),
    }
    if direction is not None:
        record["direction"] = direction
    return record


def _derive(contract, tape, merge_stop=True, double_merge=False, controls=True, constraints=True):
    if controls:
        _merge_controls(merge_stop, double_merge)
    model = Model(contract)
    board = [[0] * SIZE for _ in range(SIZE)]
    _add_random(board, model)
    _add_random(board, model)
    initial_board = [row[:] for row in board]
    checkpoints = [_checkpoint("initial", board, 0, model.state, contract)]
    score = [0]
    directions = set()
    merges = 0
    rejected = 0
    for index, event in enumerate(tape["events"], 1):
        direction = event["direction"]
        score_before = score[0]
        moved = _apply_move(board, score, direction, merge_stop, double_merge)
        after_move = [row[:] for row in board]
        if moved:
            _add_random(board, model)
        if constraints and index == 1:
            require(moved and after_move != initial_board,
                    "tape: the first event must move a tile")
        if moved and score[0] > score_before:
            merges += 1
        if not moved:
            rejected += 1
        if constraints:
            require(not _game_ended(board), "tape: a checkpoint reached game over")
        directions.add(direction)
        checkpoints.append(_checkpoint(event["checkpoint"], board, score[0], model.state,
                                       contract, direction))
    if constraints:
        require(directions == set(contract["tape"]["directions"]),
                "tape: every direction must be exercised")
        require(merges >= 1, "tape: at least one merge must be exercised")
        require(rejected >= 1, "tape: at least one rejected move must be exercised")
    return {
        "schema": SCHEMA,
        "frame": {
            "width": contract["geometry"]["width"],
            "height": contract["geometry"]["height"],
            "digest_kind": contract["frame_digest"]["kind"],
            "encoding": "grey8_row_major_after_limited_range_expansion",
        },
        "checkpoints": checkpoints,
    }


def derive(root=ROOT):
    contract = _load_contract(root)
    tape = game_inputs.strict_json(read(TAPE, root))
    _validate_tape(tape, contract)
    return _derive(contract, tape)


def _freeze(root, value):
    raw = game_inputs.canonical_json(value)
    rows = []
    for role, path in ROLES:
        data = raw if path == EXPECTED else read(path, root)
        rows.append({"role": role, "path": path, **digest(data)})
    return game_inputs.canonical_json({
        "schema": FREEZE_SCHEMA,
        "inputs": rows,
        "chronology": {
            "model_observation_before_freeze": True,
            "emulator_frame_before_freeze": False,
            "guest_build_before_freeze": False,
            "observation_scope": [checkpoint["name"] for checkpoint in value["checkpoints"]],
            "statement": "Every checkpoint was derived from the contract, the literal tape and the "
                         "upstream rules before any guest build or emulator frame; this freeze was "
                         "written before the first build.",
        },
        "rights": {
            "use": "local verification and storage",
            "redistribution": "not authorized",
            "publication": "not authorized",
            "dol_bytes": "identity binding only",
        },
        "excluded_observations": ["hardware output", "third-party compatibility", "host playback"],
    })


def check(root=ROOT):
    value = derive(root)
    raw = read(EXPECTED, root)
    require(raw == game_inputs.canonical_json(value), "oracle canonical bytes or derivation mismatch")
    require(read(FREEZE, root) == _freeze(root, value), "freeze identity or chronology mismatch")
    return value


def _remove(path):
    try:
        (ROOT / path).unlink()
    except FileNotFoundError:
        pass


def freeze_source():
    value = derive()
    outputs = (
        (EXPECTED, game_inputs.canonical_json(value)),
        (FREEZE, _freeze(ROOT, value)),
    )
    temporaries = [path + TEMPORARY_SUFFIX for path, _data in outputs]
    try:
        for path, data in outputs:
            _remove(path + TEMPORARY_SUFFIX)
            game_inputs.write_new(path + TEMPORARY_SUFFIX, data)
        for path in (EXPECTED, FREEZE):
            os.replace(str(ROOT / (path + TEMPORARY_SUFFIX)), str(ROOT / path))
    except BaseException:
        for path in temporaries:
            _remove(path)
        subprocess.run(["git", "checkout", "--", EXPECTED, FREEZE],
                       cwd=str(ROOT), check=False)
        raise


def emit_frames(directory):
    value = derive()
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=False)
    contract = _load_contract()
    tape = game_inputs.strict_json(read(TAPE))
    _validate_tape(tape, contract)
    model = Model(contract)
    board = [[0] * SIZE for _ in range(SIZE)]
    _add_random(board, model)
    _add_random(board, model)
    frames = [(value["checkpoints"][0]["name"], _grey_bytes(board, contract))]
    score = [0]
    for index, event in enumerate(tape["events"], 1):
        if _apply_move(board, score, event["direction"]):
            _add_random(board, model)
        frames.append((value["checkpoints"][index]["name"], _grey_bytes(board, contract)))
    for name, grey in frames:
        (target / (name + ".gray")).write_bytes(grey)
    print("GAME_2048_REFERENCE_EMIT_FRAMES checkpoints=%d" % len(frames))


def _copy(value):
    if type(value) is dict:
        return {key: _copy(child) for key, child in value.items()}
    if type(value) is list:
        return [_copy(child) for child in value]
    return value


def _expect_refused(label, action):
    try:
        action()
    except ReferenceError:
        return
    raise ReferenceError("self-test: %s was accepted" % label)


def self_test():
    contract = _load_contract(ROOT)
    tape = game_inputs.strict_json(read(TAPE, ROOT))
    _validate_tape(tape, contract)
    frozen = game_inputs.strict_json(read(EXPECTED, ROOT))
    require(_derive(contract, tape) == frozen, "self-test: the real derivation must match the frozen oracle")

    mutants = 0

    _expect_refused("a merge without the stop rule", lambda: _merge_controls(merge_stop=False))
    require(_derive(contract, tape, merge_stop=False, controls=False, constraints=False) != frozen,
            "self-test: a merge without the stop rule was accepted")
    mutants += 1

    _expect_refused("a double merge", lambda: _merge_controls(double_merge=True))
    require(_derive(contract, tape, double_merge=True, controls=False, constraints=False) != frozen,
            "self-test: a double merge was accepted")
    mutants += 1

    changed_rng = _copy(contract)
    changed_rng["rng"]["multiplier"] += 1
    require(_derive(changed_rng, tape, constraints=False) != frozen,
            "self-test: a changed LCG was accepted")
    mutants += 1

    changed_luma = _copy(contract)
    changed_luma["palette"]["tiles"][1] += 1
    require(_derive(changed_luma, tape, constraints=False) != frozen,
            "self-test: a changed luma was accepted")
    mutants += 1

    changed_contract = _copy(contract)
    changed_contract["geometry"]["width"] = 64
    _expect_refused("a changed contract", lambda: _validate_contract(changed_contract))
    mutants += 1

    require(mutants == 5, "self-test: wrong mutant count")
    print("GAME_2048_REFERENCE_SELF_TEST_PASS mutants=5")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--freeze", action="store_true")
    group.add_argument("--emit-frames", metavar="DIR", type=Path)
    args = parser.parse_args()
    try:
        if args.self_test:
            self_test()
        elif args.emit_frames is not None:
            emit_frames(args.emit_frames)
        else:
            if args.freeze:
                freeze_source()
            value = check()
            print("GAME_2048_REFERENCE_PASS checkpoints=%d" % len(value["checkpoints"]))
    except (ReferenceError, game_inputs.InputError, OSError) as error:
        print("GAME_2048_REFERENCE_FAIL: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
