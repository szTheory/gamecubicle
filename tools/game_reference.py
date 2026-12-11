#!/usr/bin/env python3
"""Independent source-level oracle for the GameCubicle paddle replay."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).absolute().parent))
import build_game_dol
import game_history
import game_inputs


CONTRACT_PATH = "fixtures/game-oracle/contract.json"
TAPE_PATH = "fixtures/game-oracle/tape.json"
ORACLE_PATH = "fixtures/game-oracle/oracle.json"
FREEZE_PATH = "fixtures/game-oracle/freeze.json"
DOL_ROUTE_PATH = "fixtures/game/dol-oracle.json"
DOL_PATH = "fixtures/game/fixture.dol"
DOL_MAP_PATH = "fixtures/game/dol-map.json"
DOL_RECIPE_PATH = "fixtures/game/dol-recipe.json"
ELF_PATH = "fixtures/game/fixture.elf"
ADMISSION_PATH = "fixtures/game/admission.json"
TEXT_CAP = 64 * 1024
ORACLE_CAP = 512 * 1024
DOL_ROUTE_CAP = 128 * 1024
DOL_ARTIFACT_CAP = 64 * 1024
DOL_METADATA_CAP = 128 * 1024
SOURCE_ANCESTOR = "17887fc6acefb458d71b389618fa065f562b738b"
ADMITTED_ELF_SIZE = 2488
ADMITTED_ELF_SHA256 = "9322f395666c1aff24fd88eda1585c44d7deb7d12c70fc23931c00f648061bb6"
FREEZE_SOURCES = (
    (CONTRACT_PATH, "source_game_contract", TEXT_CAP),
    (TAPE_PATH, "literal_port0_input_tape", TEXT_CAP),
    (ORACLE_PATH, "independent_expected_observations", ORACLE_CAP),
    ("tools/game_reference.py", "source_level_derivation", TEXT_CAP),
    ("tools/game_inputs.py", "bounded_input_and_canonicalization", TEXT_CAP),
)
CHECKPOINT_NAMES = (
    "boot", "start", "miss", "restart", "return_one", "rise_one", "turn_one",
    "approach_two", "return_two", "rise_two", "turn_two", "approach_three",
    "complete", "complete_rumble", "complete_settled",
)
EVENT_CODES = {"none": 0, "start": 1, "miss": 2, "return": 3, "complete": 4}
STATE_CODES = {"idle": 0, "rally": 1, "complete": 2}
MAGIC = 0x47434D45
FIRST_FIELD_SHA256 = "77e44e10d8333ab59783e385dd8f80b6b2a0037e4a0aa8ee86716d21829a1c9a"


class ReferenceError(ValueError):
    """A stable source or expected-value refusal."""


def _object(value, keys, where):
    if type(value) is not dict or set(value) != set(keys):
        raise ReferenceError(f"{where}: invalid object shape")
    return value


def _integer(value, low, high, where):
    if type(value) is not int or not low <= value <= high:
        raise ReferenceError(f"{where}: invalid integer")
    return value


def _typed_equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if type(actual) is dict:
        return set(actual) == set(expected) and all(_typed_equal(actual[key], expected[key]) for key in actual)
    if type(actual) is list:
        return len(actual) == len(expected) and all(_typed_equal(a, b) for a, b in zip(actual, expected))
    return actual == expected


def _validate_contract(contract):
    _object(contract, ("schema", "board", "game", "mailbox", "xfb", "vi", "si", "audio", "time"), "contract")
    if contract["schema"] != "gamecubicle.game-oracle.contract.v1":
        raise ReferenceError("contract: unsupported schema")
    board = _object(contract["board"], ("columns", "rows", "cell_pixels", "walls", "paddle_row", "paddle_half_width"), "contract.board")
    for key, value in (("columns", 16), ("rows", 12), ("cell_pixels", 2), ("walls", [0, 15, 0, 11]),
                       ("paddle_row", 10), ("paddle_half_width", 1)):
        if board[key] != value or type(board[key]) is not type(value):
            raise ReferenceError(f"contract.board.{key}: unsupported value")

    game = _object(contract["game"], ("initial", "axis", "vertical", "returns_to_complete"), "contract.game")
    initial = _object(game["initial"], ("paddle_x", "ball_x", "ball_y", "dx", "dy", "score", "state"), "contract.game.initial")
    expected_initial = {"paddle_x": 8, "ball_x": 5, "ball_y": 6, "dx": 1, "dy": 4, "score": 0, "state": "idle"}
    if initial != expected_initial or any(type(initial[key]) is not type(value) for key, value in expected_initial.items()):
        raise ReferenceError("contract.game.initial: unsupported value")
    axis = _object(game["axis"], ("minimum", "maximum", "offset", "shift", "paddle_minimum", "paddle_maximum"), "contract.game.axis")
    if not _typed_equal(axis, {"minimum": -128, "maximum": 127, "offset": 128, "shift": 4, "paddle_minimum": 2, "paddle_maximum": 13}):
        raise ReferenceError("contract.game.axis: unsupported value")
    vertical = _object(game["vertical"], ("top_turn_row", "paddle_contact_row", "step"), "contract.game.vertical")
    if vertical != {"top_turn_row": 2, "paddle_contact_row": 10, "step": 4}:
        raise ReferenceError("contract.game.vertical: unsupported value")
    _integer(game["returns_to_complete"], 1, 3, "contract.game.returns_to_complete")
    if game["returns_to_complete"] != 3:
        raise ReferenceError("contract.game.returns_to_complete: unsupported value")

    mailbox = _object(contract["mailbox"], ("virtual_address", "words", "magic", "signed_encoding"), "contract.mailbox")
    if not _typed_equal(mailbox, {"virtual_address": 0x80011500,
                   "words": ["magic", "sample_count", "state", "event", "paddle_x", "ball_x", "ball_y", "dx", "dy", "score"],
                   "magic": MAGIC, "signed_encoding": "two_complement_be32"}):
        raise ReferenceError("contract.mailbox: unsupported value")
    xfb = _object(contract["xfb"], ("virtual_address", "physical_address", "width", "height", "stride_bytes", "format",
                                     "luma", "chroma", "paint_order", "score_x", "score_y"), "contract.xfb")
    expected_xfb = {"virtual_address": 0x80011000, "physical_address": 0x11000, "width": 32, "height": 12,
                    "stride_bytes": 64, "format": "YUYV422", "luma": {"background": 16, "wall": 64, "score": 144, "paddle": 192, "ball": 235},
                    "chroma": 128, "paint_order": ["background", "wall", "score", "paddle", "ball"],
                    "score_x": [2, 4, 6], "score_y": 1}
    if not _typed_equal(xfb, expected_xfb):
        raise ReferenceError("contract.xfb: unsupported value")
    vi = _object(contract["vi"], ("base", "half_line_width", "reset_half_lines", "later_half_lines", "ticks_per_half_line",
                                  "registers", "first_field_tick", "later_field_ticks"), "contract.vi")
    expected_vi = {"base": 0xCC002000, "half_line_width": 429, "reset_half_lines": 525, "later_half_lines": 48,
                   "ticks_per_half_line": 15444,
                   "registers": [{"offset": 0, "width": 16, "value": 0x00C0}, {"offset": 2, "width": 16, "value": 1},
                                 {"offset": 12, "width": 16, "value": 0}, {"offset": 14, "width": 16, "value": 24},
                                 {"offset": 16, "width": 16, "value": 0}, {"offset": 18, "width": 16, "value": 24},
                                 {"offset": 28, "width": 16, "value": 1}, {"offset": 30, "width": 16, "value": 0x1000},
                                 {"offset": 36, "width": 16, "value": 1}, {"offset": 38, "width": 16, "value": 0x1000},
                                 {"offset": 72, "width": 16, "value": 0x0202}, {"offset": 74, "width": 16, "value": 0}],
                   "first_field_tick": 8108100, "later_field_ticks": 741312}
    if not _typed_equal(vi, expected_vi):
        raise ReferenceError("contract.vi: unsupported value")
    si = _object(contract["si"], ("base", "poll_offset", "host_set_offset", "port", "poll_value", "outbuf_value",
                                  "rdst_mask", "input_samples", "a_samples"), "contract.si")
    expected_si = {"base": 0xCC006400, "poll_offset": 231660, "host_set_offset": 30000, "port": 0,
                   "poll_value": 0x00200080, "outbuf_value": 0x00400300, "rdst_mask": 0x20000000,
                   "input_samples": [-64, -64, -32, -32, 0, 0, 0, 32, 48, 48, 48, 80, -128, 0],
                   "a_samples": [1, 3]}
    if not _typed_equal(si, expected_si):
        raise ReferenceError("contract.si: unsupported value")
    audio = _object(contract["audio"], ("pcm_virtual_address", "pcm_physical_address", "pcm_bytes", "dsp_base",
                                        "dma_address_high_offset", "dma_address_low_offset", "dma_control_offset",
                                        "dspcsr_offset", "enable_tick", "ticks_per_frame", "block_frames",
                                        "block_ticks", "rate_numerator", "initial_generation", "tone_frames",
                                        "tone_capture_rule", "source_kind"), "contract.audio")
    expected_audio = {"pcm_virtual_address": 0x80011400, "pcm_physical_address": 0x11400, "pcm_bytes": 32,
                      "dsp_base": 0xCC005000, "dma_address_high_offset": 0x30, "dma_address_low_offset": 0x32,
                      "dma_control_offset": 0x36, "dspcsr_offset": 0x0A, "enable_tick": 18,
                      "ticks_per_frame": 10116, "block_frames": 8, "block_ticks": 80928,
                      "rate_numerator": 486000000, "initial_generation": 1, "tone_frames": 8,
                      "tone_capture_rule": "write_after_first_completion_then_capture_next_block",
                      "source_kind": "PCM"}
    if not _typed_equal(audio, expected_audio):
        raise ReferenceError("contract.audio: unsupported value")
    time = _object(contract["time"], ("samples", "first_field_formula", "later_field_formula", "poll_formula", "host_set_formula"),
                   "contract.time")
    expected_time = {"samples": 14, "first_field_formula": "F1=8108100",
                     "later_field_formula": "Fj=F1+(j-1)*741312", "poll_formula": "Pj=Fj+231660",
                     "host_set_formula": "Tj=Fj+30000"}
    if not _typed_equal(time, expected_time):
        raise ReferenceError("contract.time: unsupported value")


def _validate_tape(tape, contract, *, verify_literal=True):
    _object(tape, ("schema", "events", "checkpoints"), "tape")
    if tape["schema"] != "gamecubicle.game-oracle.tape.v1":
        raise ReferenceError("tape: unsupported schema")
    events = tape["events"]
    if type(events) is not list or len(events) != contract["time"]["samples"]:
        raise ReferenceError("tape.events: invalid count")
    expected_x = contract["si"]["input_samples"]
    expected_a = set(contract["si"]["a_samples"])
    first_field = contract["vi"]["first_field_tick"]
    previous_tick = -1
    for index, event in enumerate(events, 1):
        _object(event, ("sample", "tick", "port", "connected", "stick_x", "a_pressed"), f"tape.events[{index - 1}]")
        expected_tick = first_field + (index - 1) * contract["vi"]["later_field_ticks"] + contract["si"]["host_set_offset"]
        if event["sample"] != index or type(event["sample"]) is not int:
            raise ReferenceError(f"tape.events[{index - 1}].sample: invalid order")
        if event["tick"] != expected_tick or type(event["tick"]) is not int or event["tick"] <= previous_tick:
            raise ReferenceError(f"tape.events[{index - 1}].tick: invalid sampling window")
        if event["port"] != 0 or type(event["port"]) is not int or event["connected"] is not True:
            raise ReferenceError(f"tape.events[{index - 1}]: invalid port state")
        if type(event["stick_x"]) is not int or not -128 <= event["stick_x"] <= 127:
            raise ReferenceError(f"tape.events[{index - 1}].stick_x: invalid range")
        if type(event["a_pressed"]) is not bool:
            raise ReferenceError(f"tape.events[{index - 1}].a_pressed: invalid type")
        if verify_literal and event["stick_x"] != expected_x[index - 1]:
            raise ReferenceError(f"tape.events[{index - 1}].stick_x: invalid literal input")
        if verify_literal and event["a_pressed"] is not (index in expected_a):
            raise ReferenceError(f"tape.events[{index - 1}].a_pressed: invalid literal input")
        previous_tick = event["tick"]

    checkpoints = tape["checkpoints"]
    if type(checkpoints) is not list or len(checkpoints) != len(CHECKPOINT_NAMES):
        raise ReferenceError("tape.checkpoints: invalid count")
    for index, checkpoint in enumerate(checkpoints):
        _object(checkpoint, ("name", "sample", "tick"), f"tape.checkpoints[{index}]")
        field_tick = first_field if index == 0 else first_field + index * contract["vi"]["later_field_ticks"]
        sample = 0 if index == 0 else index
        if checkpoint["name"] != CHECKPOINT_NAMES[index] or type(checkpoint["name"]) is not str:
            raise ReferenceError(f"tape.checkpoints[{index}].name: invalid order")
        if checkpoint["sample"] != sample or type(checkpoint["sample"]) is not int:
            raise ReferenceError(f"tape.checkpoints[{index}].sample: invalid sample")
        if checkpoint["tick"] != field_tick or type(checkpoint["tick"]) is not int:
            raise ReferenceError(f"tape.checkpoints[{index}].tick: invalid field boundary")


def _load_inputs(root=game_inputs.ROOT, *, verify_literal=True):
    contract = game_inputs.strict_json(game_inputs.read_regular(CONTRACT_PATH, TEXT_CAP, root=root), max_bytes=TEXT_CAP)
    tape = game_inputs.strict_json(game_inputs.read_regular(TAPE_PATH, TEXT_CAP, root=root), max_bytes=TEXT_CAP)
    _validate_contract(contract)
    _validate_tape(tape, contract, verify_literal=verify_literal)
    return contract, tape


def _axis(stick_x, contract):
    axis = contract["game"]["axis"]
    if type(stick_x) is not int or not axis["minimum"] <= stick_x <= axis["maximum"]:
        raise ReferenceError("stick_x: out of range")
    return min(axis["paddle_maximum"], max(axis["paddle_minimum"], (stick_x + axis["offset"]) >> axis["shift"]))


def _initial(contract):
    initial = contract["game"]["initial"]
    return {"paddle_x": initial["paddle_x"], "ball_x": initial["ball_x"], "ball_y": initial["ball_y"],
            "dx": initial["dx"], "dy": initial["dy"], "score": initial["score"], "state": initial["state"],
            "previous_a": False, "sample_count": 0, "event": "none"}


def _step(state, event, contract):
    state = dict(state)
    state["paddle_x"] = _axis(event["stick_x"], contract)
    pressed = event["a_pressed"]
    rising = pressed and not state["previous_a"]
    state["previous_a"] = pressed
    state["event"] = "none"
    if state["state"] in ("idle", "complete") and rising:
        initial = contract["game"]["initial"]
        for key in ("ball_x", "ball_y", "dx", "dy", "score"):
            state[key] = initial[key]
        state["state"] = "rally"
        state["event"] = "start"
    elif state["state"] == "rally":
        state["ball_x"] += state["dx"]
        state["ball_y"] += state["dy"]
        if state["ball_x"] in (1, 14):
            state["dx"] = -1 if state["ball_x"] == 14 else 1
        if state["ball_y"] == contract["game"]["vertical"]["top_turn_row"]:
            state["dy"] = contract["game"]["vertical"]["step"]
        if state["ball_y"] == contract["game"]["vertical"]["paddle_contact_row"]:
            if abs(state["ball_x"] - state["paddle_x"]) <= contract["board"]["paddle_half_width"]:
                state["score"] += 1
                state["dy"] = -contract["game"]["vertical"]["step"]
                if state["score"] >= contract["game"]["returns_to_complete"]:
                    state["state"] = "complete"
                    state["event"] = "complete"
                else:
                    state["event"] = "return"
            else:
                initial = contract["game"]["initial"]
                state.update({key: initial[key] for key in ("ball_x", "ball_y", "dx", "dy", "score")})
                state["state"] = "idle"
                state["event"] = "miss"
    state["sample_count"] = event["sample"]
    return state


def _mailbox(state):
    words = [MAGIC, state["sample_count"], STATE_CODES[state["state"]], EVENT_CODES[state["event"]],
             state["paddle_x"], state["ball_x"], state["ball_y"], state["dx"] & 0xFFFFFFFF,
             state["dy"] & 0xFFFFFFFF, state["score"]]
    raw = b"".join(word.to_bytes(4, "big") for word in words)
    return {"words": words, "be_hex": raw.hex()}


def _field(state, contract):
    xfb = contract["xfb"]
    columns, rows = xfb["width"] // 2, xfb["height"]
    grid = [[xfb["luma"]["background"] for _ in range(columns)] for _ in range(rows)]
    for y in range(rows):
        grid[y][0] = grid[y][-1] = xfb["luma"]["wall"]
    for x in range(columns):
        grid[0][x] = grid[-1][x] = xfb["luma"]["wall"]
    for x in xfb["score_x"][:state["score"]]:
        grid[xfb["score_y"]][x] = xfb["luma"]["score"]
    for x in range(state["paddle_x"] - contract["board"]["paddle_half_width"],
                   state["paddle_x"] + contract["board"]["paddle_half_width"] + 1):
        grid[contract["board"]["paddle_row"]][x] = xfb["luma"]["paddle"]
    grid[state["ball_y"]][state["ball_x"]] = xfb["luma"]["ball"]
    out = bytearray()
    for row in grid:
        for y in row:
            out.extend((y, xfb["chroma"], y, xfb["chroma"]))
    return bytes(out)


def _pcm_frame(left, right):
    return int(left).to_bytes(2, "big", signed=True) + int(right).to_bytes(2, "big", signed=True)


def _derive_audio(contract, tape):
    audio = contract["audio"]
    vi = contract["vi"]
    first_due = audio["enable_tick"] + audio["block_ticks"]
    state = _initial(contract)
    return_samples = []
    for event in tape["events"]:
        state = _step(state, event, contract)
        if state["event"] in ("return", "complete"):
            return_samples.append(event["sample"])
    tone_due = []
    for sample in return_samples:
        field_start = vi["first_field_tick"] + (sample - 1) * vi["later_field_ticks"]
        poll = field_start + contract["si"]["poll_offset"]
        first_completion = (poll - audio["enable_tick"]) // audio["block_ticks"] + 1
        if audio["enable_tick"] + first_completion * audio["block_ticks"] <= poll:
            first_completion += 1
        tone_due.append(audio["enable_tick"] + (first_completion + 1) * audio["block_ticks"])

    final_tick = tape["checkpoints"][-1]["tick"]
    count = (final_tick - audio["enable_tick"]) // audio["block_ticks"]
    blocks = []
    stream = bytearray()
    for n in range(1, count + 1):
        due = audio["enable_tick"] + n * audio["block_ticks"]
        tone = due in tone_due
        block = bytearray()
        for index in range(audio["tone_frames"]):
            if tone:
                left = (index - 4) * 256
                right = -left + 128
            else:
                left = right = 0
            block.extend(_pcm_frame(left, right))
        first_frame = due - (audio["block_frames"] - 1) * audio["ticks_per_frame"]
        serial_start = (n - 1) * audio["block_frames"]
        serial_end = n * audio["block_frames"]
        blocks.append({"capture_tick": due, "first_frame_tick": first_frame, "serial_start": serial_start,
                       "serial_end": serial_end, "source_kind": audio["source_kind"], "tone": tone})
        stream.extend(block)

    first_frame_tick = first_due - (audio["block_frames"] - 1) * audio["ticks_per_frame"]
    checkpoints = []
    previous_end = 0
    for checkpoint in tape["checkpoints"]:
        captured = max(0, (checkpoint["tick"] - audio["enable_tick"]) // audio["block_ticks"])
        end = captured * audio["block_frames"]
        checkpoints.append({"name": checkpoint["name"], "tick": checkpoint["tick"], "generation": audio["initial_generation"],
                           "serial_start": previous_end, "serial_end": end, "first_frame_tick": first_frame_tick if end else 0})
        previous_end = end
    return {"generation": audio["initial_generation"], "rate_numerator": audio["rate_numerator"],
            "ticks_per_frame": audio["ticks_per_frame"], "first_frame_tick": first_frame_tick,
            "end_serial": count * audio["block_frames"], "blocks": blocks, "checkpoints": checkpoints,
            "pcm_be_hex": bytes(stream).hex()}


def derive(contract, tape, *, verify_literal=True):
    """Derive every checkpoint only from the written source contract and literal tape."""
    _validate_contract(contract)
    _validate_tape(tape, contract, verify_literal=verify_literal)
    state = _initial(contract)
    checkpoints = []
    pending_motor = 0
    motor = 0
    motor_generation = 0
    motor_tick = 0
    transitions = []
    audio = _derive_audio(contract, tape)

    for index, tape_checkpoint in enumerate(tape["checkpoints"]):
        if index:
            event = tape["events"][index - 1]
            poll = contract["vi"]["first_field_tick"] + (event["sample"] - 1) * contract["vi"]["later_field_ticks"] + contract["si"]["poll_offset"]
            if motor != pending_motor:
                motor = pending_motor
                motor_generation += 1
                motor_tick = poll
                transitions.append({"tick": poll, "motor": motor, "generation": motor_generation})
            state = _step(state, event, contract)
            pending_motor = 1 if state["event"] in ("return", "complete") else 0
        serial = index + 1
        raw_field = _field(state, contract)
        audio_cut = audio["checkpoints"][index]
        checkpoints.append({"name": tape_checkpoint["name"], "tick": tape_checkpoint["tick"], "sample_count": state["sample_count"],
                            "field": {"serial": serial, "parity": (serial - 1) % 2, "width": contract["xfb"]["width"],
                                      "height": contract["xfb"]["height"], "stride_bytes": contract["xfb"]["stride_bytes"],
                                      "format": contract["xfb"]["format"], "required_bytes": len(raw_field),
                                      "yuyv_hex": raw_field.hex()},
                            "mailbox": _mailbox(state),
                            "pad_output": {"port": 0, "motor": motor, "generation": motor_generation, "change_tick": motor_tick},
                            "audio": {"generation": audio_cut["generation"], "serial_start": audio_cut["serial_start"],
                                      "serial_end": audio_cut["serial_end"], "first_frame_tick": audio_cut["first_frame_tick"]}})
    result = {"schema": "gamecubicle.game-oracle.expected.v1", "source_scope": "contract-and-literal-tape-only",
              "checkpoints": checkpoints, "rumble_transitions": transitions, "audio": audio}
    if verify_literal:
        _check_anchors(contract, result)
    return result


def _check_anchors(contract, computed):
    if _axis(-128, contract) != 2 or _axis(127, contract) != 13:
        raise ReferenceError("anchor.axis_endpoints: mismatch")
    first = computed["checkpoints"][0]
    if first["tick"] != 8108100 or first["field"]["serial"] != 1 or first["field"]["parity"] != 0:
        raise ReferenceError("anchor.first_field: timing mismatch")
    if first["mailbox"]["words"] != [MAGIC, 0, 0, 0, 8, 5, 6, 1, 4, 0]:
        raise ReferenceError("anchor.first_field: mailbox mismatch")
    field = bytes.fromhex(first["field"]["yuyv_hex"])
    if len(field) != 768:
        raise ReferenceError("anchor.first_field: byte length mismatch")
    if FIRST_FIELD_SHA256 and hashlib.sha256(field).hexdigest() != FIRST_FIELD_SHA256:
        raise ReferenceError("anchor.first_field: byte digest mismatch")
    if computed["audio"]["first_frame_tick"] != 10134:
        raise ReferenceError("anchor.first_pcm_timestamp: mismatch")
    on = next((row for row in computed["rumble_transitions"] if row["motor"] == 1), None)
    expected_on = 8108100 + 4 * 741312 + 231660
    if not on or on["tick"] != expected_on:
        raise ReferenceError("anchor.first_rumble_on: mismatch")
    samples = {row["sample_count"]: row["mailbox"]["words"] for row in computed["checkpoints"]}
    for sample, state_code, event_code, score in (
        (1, 1, 1, 0), (2, 0, 2, 0), (4, 1, 3, 1), (8, 1, 3, 2),
        (12, 2, 4, 3), (13, 2, 0, 3), (14, 2, 0, 3),
    ):
        words = samples[sample]
        if words[2] != state_code or words[3] != event_code or words[9] != score:
            raise ReferenceError(f"anchor.sample_{sample}: state transition mismatch")
    if len([block for block in computed["audio"]["blocks"] if block["tone"]]) != 3:
        raise ReferenceError("anchor.tone_blocks: count mismatch")
    if len(computed["rumble_transitions"]) != 6 or computed["checkpoints"][-1]["pad_output"]["motor"] != 0:
        raise ReferenceError("anchor.rumble_clear: mismatch")


def compare_expected(expected, computed):
    """Compare JSON values with type-sensitive paths suitable for negative controls."""
    def walk(left, right, path):
        if type(left) is not type(right):
            raise ReferenceError(f"expected mismatch at {path}: type")
        if type(left) is dict:
            if set(left) != set(right):
                raise ReferenceError(f"expected mismatch at {path}: keys")
            for key in sorted(left):
                walk(left[key], right[key], f"{path}.{key}")
        elif type(left) is list:
            if len(left) != len(right):
                raise ReferenceError(f"expected mismatch at {path}: length")
            for index, (a, b) in enumerate(zip(left, right)):
                walk(a, b, f"{path}[{index}]")
        elif left != right:
            raise ReferenceError(f"expected mismatch at {path}: value")
    walk(expected, computed, "oracle")
    return True


def _load_expected(root=game_inputs.ROOT):
    return game_inputs.strict_json(game_inputs.read_regular(ORACLE_PATH, ORACLE_CAP, root=root), max_bytes=ORACLE_CAP)


def _check_comparison(root=game_inputs.ROOT, *, verify_literal=True):
    contract, tape = _load_inputs(root, verify_literal=verify_literal)
    expected = _load_expected(root)
    computed = derive(contract, tape, verify_literal=verify_literal)
    compare_expected(expected, computed)
    return computed


def _source_identities(root=game_inputs.ROOT):
    records = []
    for path, role, cap in FREEZE_SOURCES:
        data = game_inputs.read_regular(path, cap, root=root)
        records.append({"path": path, "role": role, "size_bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest()})
    return records


def _frozen_source_identities(root=game_inputs.ROOT):
    """Return the identities recorded by the original, immutable source freeze."""
    history = game_history.load(root)
    records = []
    for path, role, cap in FREEZE_SOURCES:
        identity = game_history.lookup(history, FREEZE_PATH, role, path)
        if identity is None:
            data = game_inputs.read_regular(path, cap, root=root)
            identity = {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        records.append({"path": path, "role": role, **identity})
    return records


def _freeze_document(root=game_inputs.ROOT):
    return {
        "schema": "gamecubicle.game-oracle.freeze.v1",
        "scope": {
            "profile": "homebrew-audio-1",
            "route": "synthetic direct-entry",
            "controller": "standard pad on port 0",
            "observation_limit": "final named checkpoint",
        },
        "source_ancestry": {
            "base_commit": SOURCE_ANCESTOR,
            "contract_and_tape": "source rules from docs/homebrew-audio-profile.md, docs/homebrew-si-profile.md, include/gamecubicle/gamecubicle.h, src/vi.h, src/si.h, src/ai.h, src/audio_ring.h and src/machine.c; paired with the original literal controller tape",
            "expected_values": "derived only from contract.json and tape.json by the bound reference source",
            "excluded_observations": ["compiled guest", "emulator", "host playback"],
            "producer_lineage": "none; source freeze predates guest production",
        },
        "inputs": _frozen_source_identities(root),
    }


def _verify_freeze(root=game_inputs.ROOT):
    manifest = game_inputs.strict_json(game_inputs.read_regular(FREEZE_PATH, TEXT_CAP, root=root), max_bytes=TEXT_CAP)
    _object(manifest, ("schema", "scope", "source_ancestry", "inputs"), "freeze")
    if manifest["schema"] != "gamecubicle.game-oracle.freeze.v1":
        raise ReferenceError("freeze.schema: unsupported value")
    expected_scope = {
        "profile": "homebrew-audio-1",
        "route": "synthetic direct-entry",
        "controller": "standard pad on port 0",
        "observation_limit": "final named checkpoint",
    }
    expected_ancestry = {
        "base_commit": SOURCE_ANCESTOR,
        "contract_and_tape": "source rules from docs/homebrew-audio-profile.md, docs/homebrew-si-profile.md, include/gamecubicle/gamecubicle.h, src/vi.h, src/si.h, src/ai.h, src/audio_ring.h and src/machine.c; paired with the original literal controller tape",
        "expected_values": "derived only from contract.json and tape.json by the bound reference source",
        "excluded_observations": ["compiled guest", "emulator", "host playback"],
        "producer_lineage": "none; source freeze predates guest production",
    }
    if not _typed_equal(manifest["scope"], expected_scope):
        raise ReferenceError("freeze.scope: unsupported value")
    if not _typed_equal(manifest["source_ancestry"], expected_ancestry):
        raise ReferenceError("freeze.source_ancestry: unsupported value")
    saved = manifest["inputs"]
    if type(saved) is not list or len(saved) != len(FREEZE_SOURCES):
        raise ReferenceError("freeze.inputs: invalid count")
    current = _frozen_source_identities(root)
    for index, (actual, expected) in enumerate(zip(saved, current)):
        _object(actual, ("path", "role", "size_bytes", "sha256"), f"freeze.inputs[{index}]")
        if actual["path"] != expected["path"] or type(actual["path"]) is not str:
            raise ReferenceError(f"freeze identity mismatch for {expected['path']}: path")
        if actual["role"] != expected["role"] or type(actual["role"]) is not str:
            raise ReferenceError(f"freeze identity mismatch for {expected['path']}: role")
        if actual["size_bytes"] != expected["size_bytes"] or type(actual["size_bytes"]) is not int:
            raise ReferenceError(f"freeze identity mismatch for {expected['path']}: size")
        if actual["sha256"] != expected["sha256"] or type(actual["sha256"]) is not str:
            raise ReferenceError(f"freeze identity mismatch for {expected['path']}: sha256")
    return True


def check_values(root=game_inputs.ROOT):
    computed = _check_comparison(root)
    print(f"GAME_REF_PASS checkpoints={len(computed['checkpoints'])} blocks={len(computed['audio']['blocks'])} samples={computed['audio']['end_serial']}")


def emit_values():
    contract, tape = _load_inputs()
    computed = derive(contract, tape)
    game_inputs.write_new(ORACLE_PATH, game_inputs.canonical_json(computed))
    print(f"GAME_REF_EMIT checkpoints={len(computed['checkpoints'])} blocks={len(computed['audio']['blocks'])} samples={computed['audio']['end_serial']}")


def check():
    computed = _check_comparison()
    _verify_freeze()
    print(f"GAME_REF_FROZEN_PASS checkpoints={len(computed['checkpoints'])} blocks={len(computed['audio']['blocks'])} samples={computed['audio']['end_serial']}")


def emit_freeze():
    computed = _check_comparison()
    if not computed:
        raise ReferenceError("oracle derivation produced no values")
    game_inputs.write_new(FREEZE_PATH, game_inputs.canonical_json(_freeze_document()))
    print(f"GAME_REF_FREEZE_EMIT inputs={len(FREEZE_SOURCES)}")


def _identity(root, path, cap):
    raw = game_inputs.read_regular(path, cap, root=root)
    return {"path": path, "size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, raw


def _check_dol_artifacts(root=game_inputs.ROOT):
    elf_identity, elf = _identity(root, ELF_PATH, DOL_ARTIFACT_CAP)
    if (elf_identity["size_bytes"], elf_identity["sha256"]) != (ADMITTED_ELF_SIZE, ADMITTED_ELF_SHA256):
        raise ReferenceError("dol_route.elf: admitted identity mismatch")

    admission_data = game_inputs.read_regular(ADMISSION_PATH, DOL_METADATA_CAP, root=root)
    admission = game_inputs.strict_json(admission_data, max_bytes=DOL_METADATA_CAP)
    entries = admission.get("entries") if type(admission) is dict else None
    matches = [item for item in entries if type(item) is dict and item.get("locator") == ELF_PATH] \
        if type(entries) is list else []
    if (len(matches) != 1 or matches[0].get("role") != "admitted_game_product" or
            matches[0].get("sha256") != ADMITTED_ELF_SHA256 or
            matches[0].get("size_bytes") != ADMITTED_ELF_SIZE):
        raise ReferenceError("dol_route.elf_admission: exact source is not admitted")

    try:
        parsed = build_game_dol.parse_elf(elf)
    except build_game_dol.Refusal as exc:
        raise ReferenceError(f"dol_route.elf: {exc.code}") from exc

    dol_identity, dol = _identity(root, DOL_PATH, DOL_ARTIFACT_CAP)
    map_identity, map_data = _identity(root, DOL_MAP_PATH, DOL_METADATA_CAP)
    recipe_identity, recipe_data = _identity(root, DOL_RECIPE_PATH, DOL_METADATA_CAP)
    map_record = game_inputs.strict_json(map_data, max_bytes=DOL_METADATA_CAP)
    recipe = game_inputs.strict_json(recipe_data, max_bytes=DOL_METADATA_CAP)
    if type(map_record) is not dict or map_record.get("schema") != "gamecubicle.game-dol-map.v1":
        raise ReferenceError("dol_route.map: unsupported schema")
    if type(recipe) is not dict or recipe.get("schema") != "gamecubicle.game-dol-recipe.v1":
        raise ReferenceError("dol_route.recipe: unsupported schema")

    if (map_record.get("input_sha256") != ADMITTED_ELF_SHA256 or
            map_record.get("dol_sha256") != dol_identity["sha256"] or
            map_record.get("dol_size_bytes") != dol_identity["size_bytes"] or
            map_record.get("entry") != hex(parsed["entry"]) or
            not _typed_equal(map_record.get("elf_program_headers"), parsed["segments"])):
        raise ReferenceError("dol_route.map: ELF/DOL identity mismatch")

    try:
        expected_dol, expected_sections, expected_bss = build_game_dol.build_dol(elf, parsed)
        equivalence, header_sections = build_game_dol._verify_load_equivalence(
            elf, parsed, dol, expected_sections, expected_bss)
    except build_game_dol.Refusal as exc:
        raise ReferenceError(f"dol_route.load_image: {exc.code}") from exc
    if dol != expected_dol:
        raise ReferenceError("dol_route.load_image: DOL bytes differ from admitted ELF mapping")
    if not _typed_equal(map_record.get("dol_sections"), header_sections):
        raise ReferenceError("dol_route.map.dol_sections: mapping differs from DOL header")
    expected_bss_record = {
        "elf_program_header": expected_bss["index"],
        "address": hex(expected_bss["address"]),
        "file_size": expected_bss["file_size"],
        "memory_size": expected_bss["memory_size"],
        "dol_header_address": hex(expected_bss["address"]),
        "dol_header_size": expected_bss["memory_size"],
    }
    if not _typed_equal(map_record.get("bss"), expected_bss_record):
        raise ReferenceError("dol_route.map.bss: zero-fill mapping mismatch")
    if not _typed_equal(map_record.get("equivalence"), equivalence):
        raise ReferenceError("dol_route.map.equivalence: load-image proof mismatch")

    scope = map_record.get("fixture_scope")
    if (type(scope) is not dict or scope.get("local_only") is not True or
            scope.get("publication_or_redistribution_authorized") is not False or
            scope.get("third_party_compatibility") is not False):
        raise ReferenceError("dol_route.map.fixture_scope: unsupported claim")
    contacts = map_record.get("static_first_contact_services")
    if (type(contacts) is not dict or contacts.get("gx_or_efb_claim") is not False or
            not str(contacts.get("dynamic_order_and_service_success", "")).startswith("unknown")):
        raise ReferenceError("dol_route.map.service_claims: runtime or GX claim is unsupported")

    recipe_input = recipe.get("input")
    recipe_output = recipe.get("output")
    if (type(recipe_input) is not dict or recipe_input.get("path") != ELF_PATH or
            recipe_input.get("sha256") != ADMITTED_ELF_SHA256 or
            recipe_input.get("admission_sha256") != hashlib.sha256(admission_data).hexdigest() or
            type(recipe_output) is not dict or recipe_output.get("path") != DOL_PATH or
            recipe_output.get("sha256") != dol_identity["sha256"] or
            recipe_output.get("size_bytes") != dol_identity["size_bytes"] or
            recipe_output.get("redistribution") != "not authorized; no permission is granted by this admission"):
        raise ReferenceError("dol_route.recipe: provenance or rights mismatch")

    return {
        "elf": elf_identity,
        "dol": dol_identity,
        "map": map_identity,
        "recipe": recipe_identity,
        "admission": {"path": ADMISSION_PATH, "size_bytes": len(admission_data),
                      "sha256": hashlib.sha256(admission_data).hexdigest()},
        "entry": hex(parsed["entry"]),
        "equivalence": equivalence,
    }


def _dol_route_document(root=game_inputs.ROOT):
    contract, tape = _load_inputs(root)
    expected = _load_expected(root)
    computed = derive(contract, tape)
    compare_expected(expected, computed)
    _verify_freeze(root)

    artifact_bindings = _check_dol_artifacts(root)
    history = game_history.load(root)
    source_bindings = {}
    for name, path, cap in (
            ("contract", CONTRACT_PATH, TEXT_CAP),
            ("input_tape", TAPE_PATH, TEXT_CAP),
            ("expected_observations", ORACLE_PATH, ORACLE_CAP),
            ("source_freeze", FREEZE_PATH, TEXT_CAP),
            ("reference_tool", "tools/game_reference.py", TEXT_CAP),
            ("input_reader", "tools/game_inputs.py", TEXT_CAP)):
        identity = game_history.lookup(history, DOL_ROUTE_PATH, name, path)
        if identity is None:
            source_bindings[name], _raw = _identity(root, path, cap)
        else:
            source_bindings[name] = {"path": path, **identity}
    reference_key = (DOL_ROUTE_PATH, "historical_frozen_derivation", game_history.REFERENCE_TOOL)
    historical_reference = history[reference_key]

    route = {
        "schema": "gamecubicle.game-dol-oracle.v1",
        "version": 1,
        "route": {
            "id": "project-game-dol-baseline-v1",
            "profile": "homebrew-audio-1",
            "content_kind": "DOL",
            "entry": artifact_bindings["entry"],
            "expected_values_source_scope": "contract-and-literal-tape-only",
            "emulator_observation_used": False,
            "dynamic_service_order_and_success": "unknown until later bounded DOL execution",
        },
        "artifacts": artifact_bindings,
        "source_ancestry": {
            "inputs": source_bindings,
            "historical_frozen_derivation": {
                "path": "tools/game_reference.py",
                "sha256": historical_reference["sha256"],
                "size_bytes": historical_reference["size_bytes"],
                "source_commit": historical_reference["revision"],
                "freeze_manifest": FREEZE_PATH,
            },
            "expected_values": "rederived from the bound source contract and literal port-0 tape",
            "excluded_observations": ["compiled guest", "emulator", "host playback",
                                      "external hardware", "libogc", "SDK material"],
        },
        "expected_observations": {
            "oracle_path": ORACLE_PATH,
            "source_only": True,
            "checkpoint_names": [item["name"] for item in expected["checkpoints"]],
            "game_state_and_mailbox": "#/checkpoints/*/(mailbox,sample_count)",
            "software_xfb": {"pointer": "#/checkpoints/*/field/yuyv_hex", "format": "YUYV422"},
            "vi": "#/checkpoints/*/field/vi",
            "pcm": "#/audio/pcm_be_hex",
            "rumble": "#/rumble_transitions",
        },
        "renderer_claim": {
            "path": "project software renderer writes directly to guest XFB memory",
            "gx_or_efb_exercised": False,
            "hardware_qualification": False,
            "third_party_compatibility": False,
        },
        "future_gx_route": {
            "preserve_game_state_and_input_rules": True,
            "requires_separate_binary_identity": True,
            "requires_separate_source_only_oracle": "GX/EFB-to-XFB-to-VI",
            "freeze_before_any_model_observation": True,
            "phase": 31,
        },
        "rights": {
            "local_use": "local validation/replay/qualification in this workspace",
            "publication_or_redistribution_authorized": False,
        },
    }
    return route


def emit_dol_route():
    document = _dol_route_document()
    game_inputs.write_new(DOL_ROUTE_PATH, game_inputs.canonical_json(document))
    print("GAME_REF_DOL_ROUTE_EMIT source_only=true gx_efb=false")


def check_dol_route(root=game_inputs.ROOT):
    manifest = _read_json(root, DOL_ROUTE_PATH, DOL_ROUTE_CAP)
    expected = _dol_route_document(root)
    compare_expected(manifest, expected)
    print(f"GAME_REF_DOL_ROUTE_PASS checkpoints={len(expected['expected_observations']['checkpoint_names'])} "
          f"dol_sha256={expected['artifacts']['dol']['sha256']}")


def _expect_error(label, action, marker, error_type):
    try:
        action()
    except error_type as exc:
        if marker not in str(exc):
            raise ReferenceError(f"self-test {label}: wrong refusal: {exc}") from exc
        return
    except Exception as exc:
        raise ReferenceError(f"self-test {label}: unexpected failure type: {type(exc).__name__}") from exc
    raise ReferenceError(f"self-test {label}: mutation was accepted")


def _write_json(root, path, value):
    target = Path(root, path)
    target.write_bytes(game_inputs.canonical_json(value))


def _read_json(root, path, cap):
    return game_inputs.strict_json(game_inputs.read_regular(path, cap, root=root), max_bytes=cap)


def _copy_sources(target):
    target = Path(target)
    paths = [(path, cap) for path, _role, cap in FREEZE_SOURCES]
    paths.append((game_history.LEDGER, game_history.CAP))
    paths.extend((path, DOL_ARTIFACT_CAP if path in (ELF_PATH, DOL_PATH) else DOL_METADATA_CAP)
                 for path in (ELF_PATH, DOL_PATH, DOL_MAP_PATH, DOL_RECIPE_PATH,
                              ADMISSION_PATH, DOL_ROUTE_PATH))
    for path, cap in paths:
        data = game_inputs.read_regular(path, cap)
        destination = target / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)


def _copy_case(control, name):
    destination = Path(control).parent / name
    shutil.copytree(control, destination)
    return destination


def _expect_semantic_mismatch(root, path):
    def compare():
        contract, tape = _load_inputs(root, verify_literal=False)
        expected = _load_expected(root)
        computed = derive(contract, tape, verify_literal=False)
        compare_expected(expected, computed)
    _expect_error(path, compare, f"expected mismatch at {path}", ReferenceError)


def _mutate_oracle(control, name, mutate, mismatch_path):
    root = _copy_case(control, name)
    oracle = _read_json(root, ORACLE_PATH, ORACLE_CAP)
    mutate(oracle)
    _write_json(root, ORACLE_PATH, oracle)
    _expect_semantic_mismatch(root, mismatch_path)


def _mutate_tape(control, name, mutate, mismatch_path):
    root = _copy_case(control, name)
    tape = _read_json(root, TAPE_PATH, TEXT_CAP)
    mutate(tape)
    _write_json(root, TAPE_PATH, tape)
    _expect_semantic_mismatch(root, mismatch_path)


def _expect_route_refusal(root, label, marker, error_type=ReferenceError):
    _expect_error(label, lambda: check_dol_route(root), marker, error_type)


def _mutate_route_fixture(control, name, mutate, marker):
    root = _copy_case(control, name)
    mutate(root)
    _expect_route_refusal(root, name, marker)


def _self_test_dol_route(control):
    baseline = _copy_case(control, "dol-route-baseline")
    compare_expected(_read_json(baseline, DOL_ROUTE_PATH, DOL_ROUTE_CAP), _dol_route_document(baseline))

    def change_tape(root):
        tape = _read_json(root, TAPE_PATH, TEXT_CAP)
        tape["events"][0]["stick_x"] = 1
        _write_json(root, TAPE_PATH, tape)
    _mutate_route_fixture(control, "dol-route-changed-tape", change_tape,
                          "tape.events[0].stick_x: invalid literal input")

    def change_expected(root):
        oracle = _read_json(root, ORACLE_PATH, ORACLE_CAP)
        oracle["checkpoints"][0]["mailbox"]["words"][5] += 1
        _write_json(root, ORACLE_PATH, oracle)
    _mutate_route_fixture(control, "dol-route-changed-expected", change_expected,
                          "expected mismatch at oracle.checkpoints[0].mailbox.words[5]")

    def change_dol(root):
        path = root / DOL_PATH
        content = bytearray(path.read_bytes())
        content[-1] ^= 1
        path.write_bytes(content)
    _mutate_route_fixture(control, "dol-route-stale-dol", change_dol,
                          "dol_route.map: ELF/DOL identity mismatch")

    def change_map(root):
        record = _read_json(root, DOL_MAP_PATH, DOL_METADATA_CAP)
        record["dol_sha256"] = "0" * 64
        _write_json(root, DOL_MAP_PATH, record)
    _mutate_route_fixture(control, "dol-route-stale-map", change_map,
                          "dol_route.map: ELF/DOL identity mismatch")

    def remove_freeze_ancestry(root):
        manifest = _read_json(root, FREEZE_PATH, TEXT_CAP)
        del manifest["source_ancestry"]
        _write_json(root, FREEZE_PATH, manifest)
    _mutate_route_fixture(control, "dol-route-missing-freeze-ancestry", remove_freeze_ancestry,
                          "freeze: invalid object shape")

    def claim_gx(root):
        route = _read_json(root, DOL_ROUTE_PATH, DOL_ROUTE_CAP)
        route["renderer_claim"]["gx_or_efb_exercised"] = True
        _write_json(root, DOL_ROUTE_PATH, route)
    _mutate_route_fixture(control, "dol-route-gx-claim", claim_gx,
                          "expected mismatch at oracle.renderer_claim.gx_or_efb_exercised")

    def change_map_bytes(root):
        path = root / DOL_MAP_PATH
        path.write_bytes(path.read_bytes() + b" ")
    _mutate_route_fixture(control, "dol-route-stale-map-hash", change_map_bytes,
                          "expected mismatch at oracle.artifacts.map.sha256")

    return 7


def _assert_parser_refusal(root, path, marker):
    _expect_error(path, lambda: _load_inputs(root, verify_literal=False), marker, ReferenceError)


def _self_test_inputs(root, pristine):
    malformed = (
        (b'{"a":1,"a":2}', "duplicate key"),
        (b'{"n":NaN}', "non-finite"),
        (b'{"n":1e999}', "non-finite"),
        (b'"\xff"', "invalid UTF-8"),
        (b"[" * 17 + b"0" + b"]" * 17, "depth cap"),
    )
    for index, (data, marker) in enumerate(malformed):
        _expect_error(f"json-{index}", lambda value=data: game_inputs.strict_json(value), marker,
                      game_inputs.InputError)
    _expect_error("json-cap", lambda: game_inputs.strict_json(b" " * 4, max_bytes=3), "size cap",
                  game_inputs.InputError)

    base = Path(root)
    fixture_dir = base / "fixtures" / "game-oracle"
    os.symlink("contract.json", fixture_dir / "linked.json")
    _expect_error("final-symlink", lambda: game_inputs.read_regular("fixtures/game-oracle/linked.json", TEXT_CAP, root=base),
                  "linked", game_inputs.InputError)
    os.symlink("game-oracle", base / "fixtures" / "game-oracle-link")
    _expect_error("directory-symlink",
                  lambda: game_inputs.read_regular("fixtures/game-oracle-link/contract.json", TEXT_CAP, root=base),
                  "linked", game_inputs.InputError)
    os.mkfifo(fixture_dir / "pipe")
    _expect_error("fifo", lambda: game_inputs.read_regular("fixtures/game-oracle/pipe", TEXT_CAP, root=base),
                  "regular file", game_inputs.InputError)
    _expect_error("directory-final", lambda: game_inputs.read_regular("fixtures/game-oracle", TEXT_CAP, root=base),
                  "regular file", game_inputs.InputError)
    _expect_error("cap-plus-one", lambda: game_inputs.read_regular(CONTRACT_PATH, 1, root=base),
                  "size cap", game_inputs.InputError)
    _expect_error("path-traversal", lambda: game_inputs.read_regular("../contract.json", TEXT_CAP, root=base),
                  "unsafe component", game_inputs.InputError)
    _expect_error("overwrite", lambda: game_inputs.write_new(CONTRACT_PATH, b"{}", root=base),
                  "replace", game_inputs.InputError)

    bad_bool = _copy_case(pristine, "bad-bool-integer")
    tape = _read_json(bad_bool, TAPE_PATH, TEXT_CAP)
    tape["events"][0]["sample"] = True
    _write_json(bad_bool, TAPE_PATH, tape)
    _assert_parser_refusal(bad_bool, "bool-integer", "invalid order")


def self_test():
    scratch_path = None
    controls = 0
    semantic_mutants = 0
    filesystem_refusals = 0
    with tempfile.TemporaryDirectory(prefix="gamecubicle-26-01-02-", dir="/private/tmp") as scratch_name:
        scratch_path = Path(scratch_name)
        control = scratch_path / "control"
        _copy_sources(control)
        game_inputs.write_new(FREEZE_PATH, game_inputs.canonical_json(_freeze_document(control)), root=control)
        computed = _check_comparison(control)
        _verify_freeze(control)
        if len(computed["checkpoints"]) != 15 or len(computed["audio"]["blocks"]) != 228:
            raise ReferenceError("self-test baseline: wrong complete outcome")
        controls += 1

        filesystem_case = _copy_case(control, "filesystem-tests")
        _self_test_inputs(filesystem_case, control)
        filesystem_refusals += 14

        timing = _copy_case(control, "bad-timing")
        tape = _read_json(timing, TAPE_PATH, TEXT_CAP)
        tape["events"][0]["tick"] += 1
        _write_json(timing, TAPE_PATH, tape)
        _assert_parser_refusal(timing, "bad-timing", "invalid sampling window")
        semantic_mutants += 1

        shape = _copy_case(control, "bad-shape")
        tape = _read_json(shape, TAPE_PATH, TEXT_CAP)
        del tape["events"][0]["stick_x"]
        _write_json(shape, TAPE_PATH, tape)
        _assert_parser_refusal(shape, "bad-shape", "invalid object shape")
        semantic_mutants += 1

        _mutate_tape(control, "held-a", lambda tape: tape["events"][1].__setitem__("a_pressed", True),
                      "oracle.audio.blocks[131].tone")
        semantic_mutants += 1

        contract, _tape = _load_inputs()
        if _axis(-128, contract) != 2 or _axis(127, contract) != 13:
            raise ReferenceError("self-test clamp endpoints: wrong result")
        _mutate_tape(control, "clamp-upper", lambda tape: tape["events"][12].__setitem__("stick_x", 127),
                      "oracle.checkpoints[13].field.yuyv_hex")
        semantic_mutants += 1

        _mutate_tape(control, "loss-after-score", lambda tape: tape["events"][11].__setitem__("stick_x", -128),
                      "oracle.audio.blocks[204].tone")
        semantic_mutants += 1

        _mutate_oracle(control, "wrong-ball",
                       lambda oracle: oracle["checkpoints"][4]["mailbox"]["words"].__setitem__(5, 7),
                       "oracle.checkpoints[4].mailbox.words[5]")
        _mutate_oracle(control, "wrong-score",
                       lambda oracle: oracle["checkpoints"][4]["mailbox"]["words"].__setitem__(9, 0),
                       "oracle.checkpoints[4].mailbox.words[9]")
        _mutate_oracle(control, "wrong-completion",
                       lambda oracle: oracle["checkpoints"][12]["mailbox"]["words"].__setitem__(2, 1),
                       "oracle.checkpoints[12].mailbox.words[2]")
        semantic_mutants += 3

        def change_first_luma(oracle):
            raw = oracle["checkpoints"][0]["field"]["yuyv_hex"]
            oracle["checkpoints"][0]["field"]["yuyv_hex"] = ("5" if raw[0] != "5" else "6") + raw[1:]
        _mutate_oracle(control, "wrong-xfb-luma", change_first_luma,
                       "oracle.checkpoints[0].field.yuyv_hex")
        semantic_mutants += 1

        tone = next(block for block in computed["audio"]["blocks"] if block["tone"])
        frame_offset = tone["serial_start"] * 8

        def swap_pcm_frames(oracle):
            stream = oracle["audio"]["pcm_be_hex"]
            first, second = stream[frame_offset:frame_offset + 8], stream[frame_offset + 8:frame_offset + 16]
            oracle["audio"]["pcm_be_hex"] = stream[:frame_offset] + second + first + stream[frame_offset + 16:]
        _mutate_oracle(control, "swapped-pcm", swap_pcm_frames, "oracle.audio.pcm_be_hex")
        semantic_mutants += 1

        def change_pcm_sample(oracle):
            stream = oracle["audio"]["pcm_be_hex"]
            digit = "1" if stream[frame_offset] != "1" else "2"
            oracle["audio"]["pcm_be_hex"] = stream[:frame_offset] + digit + stream[frame_offset + 1:]
        _mutate_oracle(control, "changed-pcm", change_pcm_sample, "oracle.audio.pcm_be_hex")
        semantic_mutants += 1

        _mutate_oracle(control, "rumble-tick",
                       lambda oracle: oracle["rumble_transitions"][0].__setitem__("tick", oracle["rumble_transitions"][0]["tick"] + 1),
                       "oracle.rumble_transitions[0].tick")
        _mutate_oracle(control, "rumble-level",
                       lambda oracle: oracle["rumble_transitions"][0].__setitem__("motor", 0),
                       "oracle.rumble_transitions[0].motor")
        semantic_mutants += 2

        contract_bytes = _copy_case(control, "changed-contract")
        contract_path = contract_bytes / CONTRACT_PATH
        contract_path.write_bytes(contract_path.read_bytes() + b" \n")
        _check_comparison(contract_bytes)
        _expect_error("changed-contract-bytes", lambda: _verify_freeze(contract_bytes),
                      f"freeze identity mismatch for {CONTRACT_PATH}: size", ReferenceError)
        semantic_mutants += 1

        reference_bytes = _copy_case(control, "changed-reference")
        reference_path = reference_bytes / "tools/game_reference.py"
        reference_path.write_bytes(reference_path.read_bytes() + b"\n# changed bytes\n")
        _check_comparison(reference_bytes)
        check_dol_route(reference_bytes)
        route = _read_json(reference_bytes, DOL_ROUTE_PATH, DOL_ROUTE_CAP)
        route["source_ancestry"]["inputs"]["reference_tool"]["sha256"] = "0" * 64
        _write_json(reference_bytes, DOL_ROUTE_PATH, route)
        _expect_route_refusal(reference_bytes, "wrong-reference-claim",
                              "expected mismatch at oracle.source_ancestry.inputs.reference_tool.sha256")
        semantic_mutants += 1

        semantic_mutants += _self_test_dol_route(control)

    if scratch_path.exists():
        raise ReferenceError("self-test scratch cleanup failed")
    print(f"GAME_REF_SELF_TEST_PASS controls={controls} semantic_mutants={semantic_mutants} filesystem_refusals={filesystem_refusals}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--check", action="store_true")
    actions.add_argument("--check-values", action="store_true")
    actions.add_argument("--emit-values", action="store_true")
    actions.add_argument("--emit-freeze", action="store_true")
    actions.add_argument("--emit-dol-route", action="store_true")
    actions.add_argument("--check-dol-route", action="store_true")
    actions.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.check:
            check()
        elif args.check_values:
            check_values()
        elif args.emit_values:
            emit_values()
        elif args.emit_freeze:
            emit_freeze()
        elif args.emit_dol_route:
            emit_dol_route()
        elif args.check_dol_route:
            check_dol_route()
        else:
            self_test()
    except (game_inputs.InputError, ReferenceError, OSError, shutil.Error) as exc:
        print(f"GAME_REF_FAIL {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
