#!/usr/bin/env python3
"""Independent source-level command and pixel oracle for the authored GX stage."""

import argparse
import hashlib
from itertools import product
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import game_inputs
import game_reference


CONTRACT = "fixtures/game-gx/contract.json"
EXPECTED = "fixtures/game-gx/oracle.json"
FREEZE = "fixtures/game-gx/freeze.json"
SOURCE = "fixtures/game-gx/guest.c"
REFERENCE = "tools/game_gx_reference.py"
ROOT = game_inputs.ROOT
SOURCE_ROLES = (
    ("authored_renderer", SOURCE),
    ("project_gx_contract", CONTRACT),
    ("unchanged_game_contract", game_reference.CONTRACT_PATH),
    ("literal_port0_tape", game_reference.TAPE_PATH),
    ("source_game_state_logic", "tools/game_reference.py"),
    ("bounded_input_and_canonicalization", "tools/game_inputs.py"),
    ("gx_source_derivation", REFERENCE),
    ("source_only_expected_results", EXPECTED),
)
SOURCE_SHA = "57c41a359e1289cb520508b6fc8a96660206971b858c39f0e858c8b21f4fa8b8"
TAPE_SHA = "cbc8f785c4d8a57082052164ff10e61ba523a421d36ef7b8110352306eb5faa9"
BASE_CONTRACT_SHA = "932f6d31140cdb640c556c62a687dccbc83f5075f2efe6809698100716bd38c4"


def require(ok, reason):
    if not ok:
        raise game_reference.ReferenceError(reason)


def read(path, root=ROOT):
    return game_inputs.read_regular(path, game_inputs.MAX_JSON_BYTES, root=root)


def digest(data):
    return {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def luma(gray):
    return 16 + (219 * gray + 127) // 255


def gray_for_luma(code):
    # Search the supported range. Requiring a unique inverse also checks the
    # documented five authored palette values are unambiguous.
    hits = [gray for gray in range(256) if luma(gray) == code]
    require(len(hits) == 1, "palette has no unique grayscale inverse")
    return hits[0]


def _word(value):
    return value.to_bytes(4, "big")


def _real(value):
    return struct.unpack(">I", struct.pack(">f", value))[0]


def _xf(address, values):
    return b"\x10" + (len(values) - 1).to_bytes(2, "big") + address.to_bytes(2, "big") + b"".join(
        _word(value) for value in values)


def _bp(address, payload):
    return bytes((0x61, address)) + payload.to_bytes(3, "big")


def _state_and_copy(contract):
    width = contract["geometry"]["width"]
    height = contract["geometry"]["height"]
    # VCD direct position and color0, VAT0 XY/U8 and RGBA8. All unused
    # attributes and matrix selections are explicit zeros in this subset.
    cp_values = [(0x30, 0), (0x40, 0), (0x50, 2**9 + 2**13), (0x60, 0),
                 (0x70, 2**13 + 5 * 2**14), (0x80, 0), (0x90, 0)]
    setup = [bytes((0x08, address)) + _word(value) for address, value in cp_values]
    matrix = [_real(int(column == row)) for row in range(3) for column in range(4)]
    setup.append(_xf(0, matrix))
    for address, value in ((0x1005, 0), (0x1008, 1), (0x1009, 1), (0x100e, 1),
                           (0x1010, 1), (0x1018, 0), (0x1019, 0)):
        setup.append(_xf(address, [value]))
    hardware_origin = 342
    full_depth = 2**24 - 1
    viewport = (width / 2, -height / 2, full_depth,
                hardware_origin + width / 2, hardware_origin + height / 2, full_depth)
    projection = (2 / width, -1, -2 / height, 1, 0, 0)
    setup += [_xf(0x101a, [_real(value) for value in viewport]),
              _xf(0x1020, [_real(value) for value in projection] + [1]), _xf(0x103f, [0])]
    # Explicit BP state leaves only raster color and alpha in the first stage.
    bottom = hardware_origin + height - 1
    right = hardware_origin + width - 1
    for address, value in (
            (0x00, 2**4), (0x20, hardware_origin * 2**12 + hardware_origin),
            (0x21, right * 2**12 + bottom), (0x28, 0), (0x40, 0), (0x41, 2**3),
            (0x42, 0), (0x43, 0), (0x59, (hardware_origin // 2) * (2**10 + 1)),
            (0xc0, 2**19 + 15 * (2**12 + 2**8 + 2**4) + 10),
            (0xc1, 2**19 + 7 * (2**13 + 2**10 + 2**7) + 5 * 2**4),
            (0xf3, 7 * (2**19 + 2**16)), (0xf6, 0), (0xf7, 0)):
        setup.append(_bp(address, value))

    # The chosen display-copy setup uses fixed centered sampling, unit scale,
    # linear gamma, progressive output, and no clear after copy.
    samples = sum(6 * 16**index for index in range(6))
    copy = [_bp(address, samples) for address in range(1, 5)]
    copy_geometry = contract["copy"]
    dest = copy_geometry["xfb_physical"]
    require(dest % copy_geometry["alignment_bytes"] == 0 and
            copy_geometry["stride_bytes"] * height == copy_geometry["extent_bytes"] and
            copy_geometry["stride_bytes"] == 2 * width, "copy alignment or extent")
    copy_words = ((0x53, 22 * 64**3 + 21 * 64**2), (0x54, 21), (0x4e, 256),
                  (0x4f, 255 * 256), (0x50, 0), (0x51, 0), (0x49, 0),
                  (0x4a, (height - 1) * 1024 + width - 1),
                  (0x4d, copy_geometry["stride_bytes"] // 32),
                  (0x4b, dest // copy_geometry["alignment_bytes"]), (0x52, 2**14))
    copy.extend(_bp(address, value) for address, value in copy_words)
    return setup, copy


def _draw_regions(board, contract, palette, paddle, ball_col, ball_row, score):
    width, height = contract["geometry"]["width"], contract["geometry"]["height"]
    board_pixels = contract["geometry"]["pair_width"]
    inset, paddle_y = board["paddle_half_width"], board["paddle_row"]
    yield "background", (0, 0, width, height), palette["background"]
    yield "top", (0, 0, width, 1), palette["wall"]
    yield "bottom", (0, height - 1, width, height), palette["wall"]
    yield "left", (0, 1, board_pixels, height - 1), palette["wall"]
    yield "right", (width - board_pixels, 1, width, height - 1), palette["wall"]
    for score_col in (2, 4, 6)[:score]:
        left = board_pixels * score_col
        yield "score", (left, 1, left + board_pixels, 2), palette["score"]
    yield "paddle", (board_pixels * (paddle - inset), paddle_y,
                     board_pixels * (paddle + inset + 1), paddle_y + 1), palette["paddle"]
    left = board_pixels * ball_col
    yield "ball", (left, ball_row, left + board_pixels, ball_row + 1), palette["ball"]


def _draw_packet(bounds, gray):
    left, top, right, bottom = bounds
    points = ((left, top), (right, top), (right, bottom), (left, bottom))
    vertices = b"".join(bytes((x, y, gray, gray, gray, 255)) for x, y in points)
    return b"\x80\x00\x04" + vertices


def _paint(draws, width, height):
    # Evaluate coverage per pixel, independent of the guest command encoder.
    # Later matching shapes win. Return full RGB, with opacity fixed by source.
    pixel = bytearray()
    for y in range(height):
        for x in range(width):
            gray = next(g for _, (l, t, r, b), g in reversed(draws) if l <= x < r and t <= y < b)
            pixel.extend((gray,) * 3)
    return bytes(pixel)


def _pack_xfb(rgb):
    out = bytearray()
    for pixel in range(0, len(rgb), 6):
        a, b = rgb[pixel], rgb[pixel + 3]
        require(rgb[pixel:pixel + 6] == bytes((a, a, a, b, b, b)), "copy grayscale input")
        out.extend((luma(a), 128, luma(b), 128))
    return bytes(out)


def _vi(index, tick, contract):
    shape = contract["copy"]
    return {"latch_tick": tick, "field_serial": index + 1, "parity": index % 2,
            "flags": 0, "format": shape["format_id"], "width": shape["width"], "height": shape["height"],
            "stride_bytes": shape["stride_bytes"], "required_bytes": shape["extent_bytes"]}


def _anchors(report):
    boot, returned = report["renders"][0], report["renders"][-1]
    require(boot["vi"]["latch_tick"] == 8108100 and boot["vi"]["field_serial"] == 1 and
            returned["vi"]["latch_tick"] == 11073348 and returned["vi"]["field_serial"] == 5 and
            returned["si"]["poll_tick"] == 10563696 and returned["vi"]["parity"] == 0,
            "literal VI and SI timing anchor")
    require(returned["mailbox"]["words"] == [0x47434d45, 4, 1, 3, 6, 6, 10, 1, 0xfffffffc, 1],
            "literal input-driven mailbox anchor")
    pixels = bytes.fromhex(returned["efb_rgb_hex"])
    for x, y, g in ((0, 0, 56), (2, 1, 0), (4, 1, 149), (6, 1, 0),
                    (10, 10, 205), (12, 10, 255), (14, 10, 205), (16, 10, 0), (31, 11, 56)):
        offset = 3 * (32 * y + x)
        require(pixels[offset:offset + 3] == bytes((g, g, g)), "literal EFB order, edge or overlap anchor")
    packed = bytes.fromhex(returned["xfb_yuyv_hex"])
    require(packed[:4] == b"\x40\x80\x40\x80" and packed[664:668] == b"\xeb\x80\xeb\x80",
            "literal guest copy bytes")
    require(bytes.fromhex(boot["fifo_bytes_hex"])[:6] == b"\x08\x30\x00\x00\x00\x00" and
            bytes.fromhex(returned["fifo_bytes_hex"])[-5:] == b"\x61\x52\x00\x40\x00",
            "literal FIFO first-command or last-trigger anchor")
    require(boot["xfb_yuyv_hex"] != returned["xfb_yuyv_hex"], "missing visible input response")


def derive(root=ROOT):
    contract_raw = read(CONTRACT, root)
    contract = game_inputs.strict_json(contract_raw)
    require(contract_raw == game_inputs.canonical_json(contract) and
            contract["schema"] == "gamecubicle.game-gx.contract.v1", "GX contract encoding")
    for path, expected in ((SOURCE, SOURCE_SHA), (game_reference.TAPE_PATH, TAPE_SHA),
                           (game_reference.CONTRACT_PATH, BASE_CONTRACT_SHA)):
        require(digest(read(path, root))["sha256"] == expected, "changed authored source input: " + path)
    rules, tape = game_reference._load_inputs(root)
    setup, copy = _state_and_copy(contract)
    setup_bytes, copy_bytes = b"".join(setup), b"".join(copy)
    palette = {name: gray_for_luma(value) for name, value in contract["palette"]["luma"].items()}
    require(palette == {"background": 0, "wall": 56, "score": 149, "paddle": 205, "ball": 255},
            "independent source gray palette")
    cadence = contract["cadence"]
    vi, sic = rules["vi"], rules["si"]
    require(cadence["selected_fields"] == ["boot", "return_one"] and
            cadence["boot_copy_bound_model_ticks"] < vi["first_field_tick"] and
            sic["host_set_offset"] < sic["poll_offset"] and
            sic["poll_offset"] + cadence["poll_to_copy_bound_model_ticks"] < vi["later_field_ticks"],
            "unchanged tape and field schedule do not reach selected checkpoint")

    def packets(paddle, x, y, score):
        draws = list(_draw_regions(rules["board"], contract, palette, paddle, x, y, score))
        encoded = [_draw_packet(bounds, g) for _, bounds, g in draws]
        require(len(draws) <= contract["fifo"]["render_max_quads"], "quad cap")
        stream = setup_bytes + b"".join(encoded) + copy_bytes
        return draws, stream

    all_traces = hashlib.sha256()
    for paddle, x, y, score in product(range(2, 14), range(1, 15), (2, 6, 10), range(4)):
        _, stream = packets(paddle, x, y, score)
        all_traces.update(bytes((paddle, x, y, score)))
        all_traces.update(stream)
    require(max(len(command) for command in setup + copy) == contract["fifo"]["command_max_bytes"] and
            len(packets(8, 5, 6, 3)[1]) == contract["fifo"]["render_max_bytes"] and
            len(setup) + 10 + len(copy) == contract["fifo"]["render_max_commands"], "explicit stream caps")

    renders = []
    previous_xfb = bytes(contract["copy"]["extent_bytes"])
    previous_vi = None
    state = game_reference._initial(rules)
    for index, cut in enumerate(tape["checkpoints"]):
        si = None
        if index:
            event = tape["events"][index - 1]
            state = game_reference._step(state, event, rules)
            field_start = vi["first_field_tick"] + (index - 1) * vi["later_field_ticks"]
            require(event["tick"] == field_start + sic["host_set_offset"], "literal tape event tick")
            si = {"input_tick": event["tick"], "poll_tick": field_start + sic["poll_offset"],
                  "port": event["port"], "connected": event["connected"], "stick_x": event["stick_x"],
                  "a_pressed": event["a_pressed"], "rdst_mask": sic["rdst_mask"],
                  "high_word": int.from_bytes(bytes((int(event["a_pressed"]), 128,
                                                    event["stick_x"] + 128, 128)), "big"),
                  "low_word": 0x80800000}
        args = [state[name] for name in ("paddle_x", "ball_x", "ball_y", "score")]
        draws, fifo = packets(*args)
        rgb = _paint(draws, contract["geometry"]["width"], contract["geometry"]["height"])
        xfb = _pack_xfb(rgb)
        expected_tick = vi["first_field_tick"] + index * vi["later_field_ticks"]
        require(cut["tick"] == expected_tick, "source VI field tick")
        vi_latch = _vi(index, cut["tick"], contract)
        renders.append({
            "name": cut["name"], "args": args,
            "fifo_bytes_hex": fifo.hex(), "fifo_store_width": contract["fifo"]["access_bytes"],
            "fifo_command_count": len(setup) + len(draws) + len(copy),
            "mailbox": game_reference._mailbox(state), "si": si,
            "efb_rgb_hex": rgb.hex(), "xfb_yuyv_hex": xfb.hex(), "vi": vi_latch,
            "before_copy": {"xfb_yuyv_hex": previous_xfb.hex(), "retained_vi": previous_vi},
            "after_copy": {"retained_vi": previous_vi, "efb_unchanged": True},
        })
        previous_xfb, previous_vi = xfb, vi_latch
        if cut["name"] == "return_one":
            break
    output = {
        "schema": "gamecubicle.game-gx.expected.v1",
        "evidence_class": contract["evidence_class"],
        "prefix_commands_hex": [command.hex() for command in setup],
        "copy_commands_hex": [command.hex() for command in copy],
        "all_trace_sha256": all_traces.hexdigest(),
        "all_trace_case_count": 12 * 14 * 3 * 4,
        "palette_rgb": palette, "renders": renders,
        "public_checkpoints": cadence["selected_fields"],
    }
    _anchors(output)
    return output


def _freeze(root, expected):
    inputs = []
    for role, path in SOURCE_ROLES:
        data = expected if path == EXPECTED else read(path, root)
        inputs.append({"role": role, "path": path, **digest(data)})
    return game_inputs.canonical_json({
        "schema": "gamecubicle.game-gx.freeze.v1",
        "inputs": inputs,
        "source_ancestry": "authored C render geometry, independent source rules, and immutable logical pad tape",
        "excluded_observations": ["compiled guest bytes", "emulator execution", "hardware output", "host playback"],
        "model_observation_before_freeze": False,
    })


def check(root=ROOT):
    expected = derive(root)
    expected_data = game_inputs.canonical_json(expected)
    raw = read(EXPECTED, root)
    game_reference.compare_expected(game_inputs.strict_json(raw), expected)
    require(raw == expected_data, "oracle canonical encoding")
    require(read(FREEZE, root) == _freeze(root, expected_data), "source-only freeze or ancestry identity changed")
    return expected


def freeze_source():
    expected = game_inputs.canonical_json(derive())
    game_inputs.write_new(EXPECTED, expected)
    try:
        game_inputs.write_new(FREEZE, _freeze(ROOT, expected))
    except BaseException:
        (ROOT / EXPECTED).unlink()
        raise


class OracleControls(unittest.TestCase):
    def test_rgb_palette_is_derived_from_limited_range(self):
        self.assertEqual([gray_for_luma(code) for code in (16, 64, 144, 192, 235)],
                         [0, 56, 149, 205, 255])

    def test_source_only_copy_omits_product_and_model(self):
        with tempfile.TemporaryDirectory(prefix="gamecubicle-gx-oracle-",
                                         dir=Path(tempfile.gettempdir()).resolve()) as temporary:
            root = Path(temporary)
            for path in [item[1] for item in SOURCE_ROLES] + [FREEZE]:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(read(path))
            self.assertFalse((root / "fixtures/game-gx/fixture.dol").exists())
            self.assertFalse((root / "src/machine.c").exists())
            self.assertEqual(check(root), check())

    def test_literal_observation_mutations(self):
        def change_key(expected, section, key, value):
            expected["renders"][-1][section][key] = value
        def change_byte(expected, key, index):
            raw = bytearray.fromhex(expected["renders"][-1][key])
            raw[index] ^= 1
            expected["renders"][-1][key] = raw.hex()
        for field, change in (
                ("fifo_bytes_hex", lambda out: change_byte(out, "fifo_bytes_hex", 0)),
                ("efb_rgb_hex", lambda out: change_byte(out, "efb_rgb_hex", 996)),
                ("xfb_yuyv_hex", lambda out: change_byte(out, "xfb_yuyv_hex", 664)),
                ("vi.latch_tick", lambda out: change_key(out, "vi", "latch_tick", 11073349)),
                ("vi.format", lambda out: change_key(out, "vi", "format", 2)),
                ("si.poll_tick", lambda out: change_key(out, "si", "poll_tick", 10563695))):
            with self.subTest(field=field):
                expected = derive()
                change(expected)
                with self.assertRaisesRegex(game_reference.ReferenceError, field):
                    game_reference.compare_expected(expected, derive())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--freeze-source", action="store_true")
    args = parser.parse_args()
    try:
        if args.self_test:
            unittest.main(argv=[__file__, "-v"])
        else:
            if args.freeze_source:
                freeze_source()
            expected = check()
            print(f"GAME_GX_REFERENCE_PASS renders={len(expected['renders'])} "
                  f"source_cases={expected['all_trace_case_count']} hardware_verified=false")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"GAME_GX_REFERENCE_REFUSED: {exc}\n")
