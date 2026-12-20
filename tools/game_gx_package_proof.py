#!/usr/bin/env python3
"""Check local GX consumer evidence from both installed prefixes."""

import argparse
import copy
import os
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import game_gx_reference as reference
import game_gx_stage_reference as stage_reference
import game_inputs


ROOT = game_inputs.ROOT
FIXTURE_PATH = "fixtures/game-gx/fixture.dol"
ADMISSION_PATH = "fixtures/game-gx/admission.json"
DOL_NAME = "game-gx.dol"
REPLAY_NAME = "game-gx-replay.bin"
DOL_SIZE = 4520
REPLAY_SIZE = 11104
OBSERVED_SIZE = 10880
ROWS_OFFSET = 232
META_SIZE = 44
MAILBOX_SIZE = 40
FIELD_SIZE = 768
ROW_SIZE = META_SIZE + MAILBOX_SIZE + FIELD_SIZE
CHECKPOINTS = ("boot", "return_one", "complete", "complete_settled")
PREFIXES = ("initial", "relocated")
OUTPUT_NAME = "gx-observed.bin"
PASS = "GAME_GX_OUTPUT_PASS checkpoints=boot,return_one,complete,complete_settled video_bytes=3072 pcm_frames=1824 retired=6162156\n"
CONTROLS = {
    "wrong_pixels": (42, "CONSUMER_GX_MISMATCH checkpoint=boot field=pixels\n"),
    "wrong_metadata": (42, "CONSUMER_GX_MISMATCH checkpoint=boot field=metadata\n"),
    "wrong_terminal_mailbox": (42, "CONSUMER_GX_MISMATCH checkpoint=complete_settled field=mailbox\n"),
    "wrong_pcm_sample": (42, "CONSUMER_GX_MISMATCH checkpoint=complete_settled field=audio_terminal_sample\n"),
    "wrong_pcm_timing": (42, "CONSUMER_GX_MISMATCH checkpoint=complete_settled field=audio_terminal_metadata\n"),
    "invalid_dol": (2, "CONSUMER_INPUT_FAIL route=GAME_GX reason=dol_content\n"),
    "invalid_replay": (2, "CONSUMER_INPUT_FAIL route=GAME_GX reason=replay_content\n"),
    "existing_output": (2, "CONSUMER_OUTPUT_FAIL route=GAME_GX reason=exists\n"),
}
PROCESS_TIMEOUT = 10


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(oracle):
    renders = oracle["renders"]
    require(len(renders) == 15 and tuple(oracle["public_checkpoints"]) == CHECKPOINTS,
            "GX source checkpoint inventory")
    tape = b"".join(struct.pack(">QIBBBB", row["si"]["input_tick"], 256 if row["si"]["a_pressed"] else 0,
                               row["si"]["stick_x"] + 128, row["si"]["port"], 1, 0)
                    for row in renders[1:])
    observations = bytearray()
    for row in (renders[0], renders[4], renders[12], renders[14]):
        field = row["vi"]
        observations.extend(struct.pack(
            ">7I2Q", field["flags"], field["format"], field["width"], field["height"],
            field["stride_bytes"], field["required_bytes"], field["parity"], field["field_serial"], field["latch_tick"]))
        observations.extend(bytes.fromhex(row["mailbox"]["be_hex"]))
        observations.extend(bytes.fromhex(row["xfb_yuyv_hex"]))
    capture = oracle["capture"]
    for segment in capture["segments"]:
        source_kind = {"NONE": 0, "PCM": 1, "DISABLED": 2, "ZERO_LENGTH": 3, "INVALID": 4}[segment["source_kind"]]
        start, end = segment["serial_start"], segment["serial_end"]
        meta = struct.pack(">5I8Q", capture["capacity_frames"], segment["frame_count"], source_kind,
                           segment["rate_numerator"], capture["ticks_per_frame"], segment["generation"],
                           capture["oldest_serial"], capture["end_serial"], capture["refusals"], start,
                           segment["first_frame_tick"], end, capture["loss"])
        observations.extend(meta)
        observations.extend(bytes.fromhex(segment["pcm_be_hex"]))
    replay = b"GCGXEX02" + tape + observations
    require(len(tape) == 224 and len(observations) == 4 * ROW_SIZE + 7464 and len(replay) == REPLAY_SIZE,
            "GX expectation encoding bounds")
    return replay


def expected_output(replay):
    require(type(replay) is bytes and len(replay) == REPLAY_SIZE and replay[:8] == b"GCGXEX02",
            "GX replay transport identity")
    return b"GCGXOB02" + replay[ROWS_OFFSET:]


def source_inputs(root=ROOT):
    oracle = stage_reference.check(root)
    dol = game_inputs.read_regular(FIXTURE_PATH, DOL_SIZE, root=root)
    admission = game_inputs.strict_json(reference.read(ADMISSION_PATH, root))
    rows = [row for row in admission["entries"] if row["role"] == "exact_dol"]
    require(len(rows) == 1 and rows[0] == {
        "role": "exact_dol", "path": FIXTURE_PATH, **reference.digest(dol)} and len(dol) == DOL_SIZE,
        "GX admitted DOL identity")
    return dol, encode(oracle)


def read_regular_exact(path, expected_size, label):
    path = Path(path)
    data = game_inputs.read_regular(path.name, expected_size, root=path.parent)
    require(len(data) == expected_size, label + " size")
    return data


def validate_caller_inputs(dol_path, replay_path, dol, replay):
    stage_dol = read_regular_exact(dol_path, DOL_SIZE, "GX caller DOL")
    stage_replay = read_regular_exact(replay_path, REPLAY_SIZE, "GX caller replay")
    require(stage_dol == dol, "GX caller DOL differs from the admitted fixture")
    require(stage_replay == replay, "GX caller replay differs from the source-only freeze")


def _match_observations(actual, expected):
    require(len(actual) == len(expected) == OBSERVED_SIZE and
            actual[:8] == expected[:8] == b"GCGXOB02", "GX output observation framing")
    for index, name in enumerate(CHECKPOINTS):
        start = 8 + index * ROW_SIZE
        bounds = ((0, META_SIZE, "metadata"), (META_SIZE, META_SIZE + MAILBOX_SIZE, "mailbox"),
            (META_SIZE + MAILBOX_SIZE, ROW_SIZE, "pixels"))
        for lo, hi, field in bounds:
            require(actual[start+lo:start+hi] == expected[start+lo:start+hi],
                    f"GX output {name} {field} disagrees with the frozen source")
    audio = 8 + len(CHECKPOINTS) * ROW_SIZE
    for index, (frames, checkpoint) in enumerate(((1680, "complete"), (144, "complete_settled"))):
        size = 84 + frames * 4
        require(actual[audio:audio+84] == expected[audio:audio+84],
                f"GX output {checkpoint} audio metadata disagrees with the frozen source")
        require(actual[audio+84:audio+size] == expected[audio+84:audio+size],
                f"GX output {checkpoint} audio samples disagree with the frozen source")
        audio += size
    require(audio == OBSERVED_SIZE, "GX output audio framing extent")


def validate_positive(result, path, expected, was_absent):
    require(was_absent is True, "GX consumer needs a fresh output path")
    require(type(result.returncode) is int and result.returncode == 0,
            "GX consumer process did not exit with a positive result")
    require(result.stdout == PASS and result.stderr == "", "GX consumer positive result marker")
    observed = read_regular_exact(path, OBSERVED_SIZE, "GX observed result")
    _match_observations(observed, expected)
    return observed


def validate_control(result, name, output, sentinel=None):
    code, marker = CONTROLS[name]
    if name == "existing_output":
        require(sentinel is not None and read_regular_exact(output, len(sentinel), "GX existing output") == sentinel,
                "GX existing output changed")
    else:
        require(not os.path.lexists(output), "GX failing consumer left partial output")
    require(type(result.returncode) is int and result.returncode == code and result.stdout == "" and result.stderr == marker,
            "GX control did not reproduce expected refusal: " + name)
    return {"case": name, "exit": code, "diagnostic": marker.strip(), "partial_output": False}


def _expected_stage(stage, dol, replay):
    return {"stage": stage, "dol": reference.digest(dol), "replay": reference.digest(replay),
            "observation": reference.digest(expected_output(replay)), "exit": 0, "fresh_output": True,
            "stdout": PASS.strip(), "controls": [
                {"case": name, "exit": values[0], "diagnostic": values[1].strip(), "partial_output": False}
                for name, values in CONTROLS.items()]}


def expected_receipt(dol, replay):
    freeze = stage_reference.read(stage_reference.FREEZE)
    return {"schema": "gamecubicle.game-gx.package.v2", "checkpoints": list(CHECKPOINTS), "video_bytes": 4 * FIELD_SIZE,
            "pcm_frames": 1824, "terminal_tick": 18486468, "retired": 6162156,
            "freeze": reference.digest(freeze),
            "run_timeout_seconds": PROCESS_TIMEOUT,
            "prefixes": {stage: _expected_stage(stage, dol, replay) for stage in PREFIXES}}


def validate_receipt(receipt, dol, replay):
    require(game_inputs.canonical_json(receipt) == game_inputs.canonical_json(expected_receipt(dol, replay)),
            "GX package receipt malformed or not equal to the independent derivation")


def run_stage(stage, dol_path, replay_path, directory, dol, replay, run, check_install):
    require(stage in PREFIXES, "GX prefix identity")
    directory.mkdir()
    output = directory / OUTPUT_NAME
    was_absent = not os.path.lexists(output)
    require(was_absent, "GX consumer needs a fresh output path")
    check_install()
    validate_caller_inputs(dol_path, replay_path, dol, replay)
    result = run(dol_path, replay_path, output, PROCESS_TIMEOUT)
    observed = validate_positive(result, output, expected_output(replay), was_absent)
    controls = []
    for name in CONTROLS:
        control_dol, control_replay = dol_path, replay_path
        control_output = directory / f"{name}.bin"
        sentinel = None
        require(not os.path.lexists(control_output), "GX control output must be fresh")
        check_install()
        validate_caller_inputs(dol_path, replay_path, dol, replay)
        if name == "invalid_dol":
            media = bytearray(dol)
            media[0xe3] ^= 4
            control_dol = directory / "malformed.dol"
            control_dol.write_bytes(media)
        elif name == "existing_output":
            sentinel = b"preserve this caller-owned output\n"
            control_output.write_bytes(sentinel)
        else:
            media = bytearray(replay)
            terminal = ROWS_OFFSET + 3 * ROW_SIZE
            audio_terminal = ROWS_OFFSET + 4 * ROW_SIZE + 84 + 1680 * 4
            mutations = {"wrong_pixels": ROWS_OFFSET + META_SIZE + MAILBOX_SIZE,
                         "wrong_metadata": ROWS_OFFSET + 27,
                         "wrong_terminal_mailbox": terminal + META_SIZE,
                         "wrong_pcm_sample": audio_terminal + 84,
                         "wrong_pcm_timing": audio_terminal + 60,
                         "invalid_replay": 0}
            media[mutations[name]] ^= 1
            control_replay = directory / f"{name}.replay"
            control_replay.write_bytes(media)
        control = run(control_dol, control_replay, control_output, PROCESS_TIMEOUT)
        controls.append(validate_control(control, name, control_output, sentinel))
    check_install()
    validate_caller_inputs(dol_path, replay_path, dol, replay)
    row = {"stage": stage, "dol": reference.digest(dol), "replay": reference.digest(replay),
           "observation": reference.digest(observed), "exit": result.returncode, "fresh_output": was_absent,
           "stdout": result.stdout.strip(), "controls": controls}
    require(row == _expected_stage(stage, dol, replay), "GX stage receipt drift")
    return row


def build_receipt(dol, replay, prefixes):
    receipt = {"schema": "gamecubicle.game-gx.package.v2", "checkpoints": list(CHECKPOINTS), "video_bytes": 4 * FIELD_SIZE,
               "pcm_frames": 1824, "terminal_tick": 18486468, "retired": 6162156,
               "freeze": reference.digest(stage_reference.read(stage_reference.FREEZE)),
               "run_timeout_seconds": PROCESS_TIMEOUT, "prefixes": prefixes}
    validate_receipt(receipt, dol, replay)
    return receipt


class PackageControls(unittest.TestCase):
    def test_preexisting_output_is_refused_even_when_bytes_match(self):
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as scratch:
            output = Path(scratch) / "gx-observed.bin"
            expected = b"GCGXOB02"
            output.write_bytes(expected)
            result = SimpleNamespace(returncode=0, stdout="", stderr="")
            with self.assertRaisesRegex(ValueError, "fresh output"):
                validate_positive(result, output, expected, was_absent=False)

    def test_exact_observation_and_negative_bytes(self):
        _dol, replay = source_inputs()
        expected = expected_output(replay)
        positive = SimpleNamespace(returncode=0, stdout=PASS, stderr="")
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as scratch:
            path = Path(scratch) / OUTPUT_NAME
            path.write_bytes(expected)
            self.assertEqual(validate_positive(positive, path, expected, True), expected)
            audio = 8 + 4 * ROW_SIZE
            second_audio = audio + 84 + 1680 * 4
            for offset, marker in ((8, "metadata"), (8 + META_SIZE, "mailbox"),
                                   (8 + META_SIZE + MAILBOX_SIZE, "pixels"),
                                   (8 + 3 * ROW_SIZE + META_SIZE, "mailbox"),
                                   (audio, "audio metadata"), (second_audio + 84, "audio samples")):
                bad = bytearray(expected)
                bad[offset] ^= 1
                path.write_bytes(bad)
                with self.assertRaisesRegex(ValueError, marker):
                    validate_positive(positive, path, expected, True)
            path.write_bytes(expected[:-1])
            with self.assertRaisesRegex(ValueError, "size"):
                validate_positive(positive, path, expected, True)
            for code, stdout, stderr in ((-11, PASS, ""), (1, PASS, ""), (0, "", ""), (0, PASS, "diagnostic")):
                with self.assertRaisesRegex(ValueError, "process|marker"):
                    validate_positive(SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr),
                                      path, expected, True)

    def test_wrong_prefix_stale_input_and_forged_control_receipts(self):
        dol, replay = source_inputs()
        expected = expected_receipt(dol, replay)
        validate_receipt(expected, dol, replay)
        for role in ("stage", "dol", "replay", "observation", "controls", "fresh_output"):
            altered = copy.deepcopy(expected)
            del altered["prefixes"]["initial"][role]
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "GX package receipt"):
                validate_receipt(altered, dol, replay)
        bad = copy.deepcopy(expected)
        bad["prefixes"]["relocated"] = bad["prefixes"]["initial"]
        with self.assertRaisesRegex(ValueError, "GX package receipt"):
            validate_receipt(bad, dol, replay)
        bad = copy.deepcopy(expected)
        bad["prefixes"]["relocated"]["controls"][0]["exit"] = -11
        with self.assertRaisesRegex(ValueError, "GX package receipt"):
            validate_receipt(bad, dol, replay)
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as scratch:
            root = Path(scratch)
            dol_path, replay_path = root / DOL_NAME, root / REPLAY_NAME
            dol_path.write_bytes(dol)
            replay_path.write_bytes(replay)
            validate_caller_inputs(dol_path, replay_path, dol, replay)
            dol_path.write_bytes(dol[:-1] + bytes((dol[-1] ^ 1,)))
            with self.assertRaisesRegex(ValueError, "admitted fixture"):
                validate_caller_inputs(dol_path, replay_path, dol, replay)
            dol_path.write_bytes(dol)
            replay_path.write_bytes(replay[:-1] + bytes((replay[-1] ^ 1,)))
            with self.assertRaisesRegex(ValueError, "source-only freeze"):
                validate_caller_inputs(dol_path, replay_path, dol, replay)

    def test_expected_negative_process_and_output_preservation(self):
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as scratch:
            output = Path(scratch) / OUTPUT_NAME
            code, marker = CONTROLS["wrong_pixels"]
            result = SimpleNamespace(returncode=code, stdout="", stderr=marker)
            self.assertEqual(validate_control(result, "wrong_pixels", output)["case"], "wrong_pixels")
            altered = SimpleNamespace(returncode=-11, stdout="", stderr=marker)
            with self.assertRaisesRegex(ValueError, "expected refusal"):
                validate_control(altered, "wrong_pixels", output)
            output.write_bytes(b"partial")
            with self.assertRaisesRegex(ValueError, "partial output"):
                validate_control(result, "wrong_pixels", output)

    def test_semantic_controls_require_their_exact_terminal_markers(self):
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as scratch:
            output = Path(scratch) / OUTPUT_NAME
            for name in ("wrong_terminal_mailbox", "wrong_pcm_sample", "wrong_pcm_timing"):
                code, marker = CONTROLS[name]
                good = SimpleNamespace(returncode=code, stdout="", stderr=marker)
                self.assertEqual(validate_control(good, name, output)["case"], name)
                for bad in (SimpleNamespace(returncode=-11, stdout="", stderr=marker),
                            SimpleNamespace(returncode=code, stdout="", stderr=marker + "extra\n"),
                            SimpleNamespace(returncode=code, stdout="harness error", stderr=marker)):
                    with self.subTest(name=name, result=bad), self.assertRaisesRegex(ValueError, "expected refusal"):
                        validate_control(bad, name, output)

    def test_each_stage_control_is_invoked_once(self):
        dol, replay = source_inputs()
        calls = []
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as scratch:
            root = Path(scratch)
            dol_path, replay_path = root / DOL_NAME, root / REPLAY_NAME
            dol_path.write_bytes(dol)
            replay_path.write_bytes(replay)

            def run(_dol, _replay, output, _timeout):
                calls.append(output.stem)
                if output.name == OUTPUT_NAME:
                    output.write_bytes(expected_output(replay))
                    return SimpleNamespace(returncode=0, stdout=PASS, stderr="")
                code, marker = CONTROLS[output.stem]
                return SimpleNamespace(returncode=code, stdout="", stderr=marker)

            self.assertEqual(run_stage("initial", dol_path, replay_path, root / "stage", dol, replay, run,
                                       lambda: None), _expected_stage("initial", dol, replay))
        self.assertEqual(calls, [Path(OUTPUT_NAME).stem, *CONTROLS])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true", required=True)
    parser.parse_args()
    unittest.main(argv=[__file__, "-v"])
