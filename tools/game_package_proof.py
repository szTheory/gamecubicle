#!/usr/bin/env python3
"""Validate actual installed game output against the frozen source-only transport."""
import argparse
import hashlib
from functools import lru_cache
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MATERIALIZER = ROOT / "tools/materialize_game_replay.py"
EXPECTATION_SIZE = 22176
GAME_ELF_SIZE = 2488
OBSERVATION_OFFSET = 232
OBSERVATION_SIZE = 21944
OBSERVATION_HEADER_SIZE = 8
OBSERVATION_ROW_SIZE = 976
CHECKPOINTS = 15
FIELD_BYTES = 768
SAMPLE_BYTES = 4
GAME_PASS_LINE = "GAME_OUTPUT_PASS checkpoints=15 video_bytes=11520 pcm_frames=1824 rumble_records=15\n"
GAME_CONTROL_MARKERS = {
    "--wrong-video": "EXPECTED_GAME_OUTPUT_WRONG_VIDEO checkpoint=boot byte=0",
    "--wrong-audio": "EXPECTED_GAME_OUTPUT_WRONG_AUDIO checkpoint=boot serial=0 channel=left",
    "--wrong-rumble": "EXPECTED_GAME_OUTPUT_WRONG_RUMBLE checkpoint=complete_rumble member=motor",
}
GAME_CONTROL_EVIDENCE = {
    "--wrong-video": "game_wrong_video",
    "--wrong-audio": "game_wrong_audio",
    "--wrong-rumble": "game_wrong_rumble",
}
INPUT_REFUSALS = {
    "elf_size": "CONSUMER_INPUT_FAIL route=GAME reason=elf_size\n",
    "expectations_size": "CONSUMER_INPUT_FAIL route=GAME reason=expectations_size\n",
}
OUTPUT_REFUSAL = "CONSUMER_OUTPUT_FAIL route=GAME reason=exists\n"
OUTPUT_REFUSAL_EXIT = 2
CONTROL_EVIDENCE = tuple(sorted((*GAME_CONTROL_EVIDENCE.values(), "game_short_elf",
                                 "game_short_expectations", "game_output_refused")))
RECEIPT_KEYS = {"expectations_sha256", "observed_sha256", "checkpoints", "video_bytes", "pcm_frames",
                "pcm_bytes", "rumble_records", "prefixes"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=1)
def source_expectations():
    """Run the bounded frozen source materializer; never use emulator observations as expected values."""
    with tempfile.TemporaryDirectory(prefix="gamecubicle-game-source-expected-") as temporary:
        output = Path(temporary) / "game-expectations.bin"
        try:
            result = subprocess.run(
                [sys.executable, "-I", str(MATERIALIZER), "--out-expectations", str(output)],
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, timeout=30, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ValueError("source expectation materializer could not complete") from error
        expected_line = "GAME_REPLAY_EXPECTATIONS_PASS bytes=22176 checkpoints=15 pcm_bytes=7296\n"
        require(result.returncode == 0 and result.stdout == expected_line and result.stderr == "",
                "source expectation materializer failed or changed its pass record")
        data = read_regular_exact(output, EXPECTATION_SIZE, "source expectation file")
        require(data[:8] == b"GCEXP001" and data[OBSERVATION_OFFSET:OBSERVATION_OFFSET + 8] == b"GCOBS001",
                "source expectation transport framing differs")
        return data


def expected_observation(expectations):
    require(type(expectations) is bytes and len(expectations) == EXPECTATION_SIZE and
            expectations[:8] == b"GCEXP001" and
            expectations[OBSERVATION_OFFSET:OBSERVATION_OFFSET + OBSERVATION_HEADER_SIZE] == b"GCOBS001",
            "expected transport is missing or malformed")
    payload = expectations[OBSERVATION_OFFSET:]
    require(len(payload) == OBSERVATION_SIZE, "expected observation size differs")
    coverage = observation_coverage(payload)
    require(coverage == {"checkpoints": 15, "video_bytes": 11520, "pcm_frames": 1824,
                         "pcm_bytes": 7296, "rumble_records": 15},
            "expected observation coverage differs from the frozen contract")
    return payload


def observation_coverage(payload):
    require(type(payload) is bytes and len(payload) == OBSERVATION_SIZE and payload.startswith(b"GCOBS001"),
            "observation payload is malformed")
    rows_bytes = CHECKPOINTS * OBSERVATION_ROW_SIZE
    pcm_bytes = len(payload) - OBSERVATION_HEADER_SIZE - rows_bytes
    require(pcm_bytes >= 0 and pcm_bytes % SAMPLE_BYTES == 0,
            "observation PCM extent is malformed")
    return {"checkpoints": CHECKPOINTS, "video_bytes": CHECKPOINTS * FIELD_BYTES,
            "pcm_frames": pcm_bytes // SAMPLE_BYTES, "pcm_bytes": pcm_bytes,
            "rumble_records": CHECKPOINTS}


def read_regular_exact(path, expected_size, label):
    target = Path(path)
    try:
        info = target.lstat()
    except OSError as error:
        raise ValueError(label + " missing") from error
    if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise ValueError(label + " is not a regular file")
    if info.st_size != expected_size:
        raise ValueError(label + " size differs")
    try:
        with target.open("rb") as stream:
            data = stream.read(expected_size + 1)
    except OSError as error:
        raise ValueError(label + " unreadable") from error
    if len(data) != expected_size:
        raise ValueError(label + " size changed while reading")
    return data


def validate_observed_file(path, expected_payload):
    actual = read_regular_exact(path, OBSERVATION_SIZE, "observed game output")
    require(actual == expected_payload, "observed game output differs from the source derivation")
    coverage = observation_coverage(actual)
    return {"observed": actual, "observed_sha256": sha256(actual), **coverage}


def _completed(result):
    if type(result) is not subprocess.CompletedProcess:
        raise ValueError("game process evidence is missing, timed out, or failed to launch")


def validate_replay_process(result, output_path, expected_payload):
    _completed(result)
    if result.returncode != 0 or result.stdout != GAME_PASS_LINE or result.stderr != "":
        raise ValueError("installed game replay process status or channels differ")
    return validate_observed_file(output_path, expected_payload)


def validate_control_process(result, flag, output_path):
    _completed(result)
    marker = GAME_CONTROL_MARKERS.get(flag)
    if (marker is None or result.returncode != 42 or result.stdout != "" or result.stderr != marker + "\n"):
        raise ValueError("installed game semantic control status or channels differ: " + str(flag))
    if Path(output_path).exists() or Path(output_path).is_symlink():
        raise ValueError("failed semantic control left an observation file")
    return {"status": "expected", "returncode": 42, "stdout_empty": True, "stderr": marker,
            "process_timeout_seconds": 10, "evidence": GAME_CONTROL_EVIDENCE[flag]}


def validate_input_refusal(result, reason, output_path):
    _completed(result)
    marker = INPUT_REFUSALS.get(reason)
    if marker is None or result.returncode != 2 or result.stdout != "" or result.stderr != marker:
        raise ValueError("installed game input refusal status or channels differ: " + str(reason))
    if Path(output_path).exists() or Path(output_path).is_symlink():
        raise ValueError("input refusal left an observation file")
    return {"status": "expected", "returncode": 2, "stdout_empty": True, "stderr": marker,
            "process_timeout_seconds": 10, "evidence": "game_short_elf" if reason == "elf_size"
            else "game_short_expectations"}


def validate_output_refusal(result, sentinel_path, sentinel_bytes):
    _completed(result)
    marker = OUTPUT_REFUSAL
    if result.returncode != OUTPUT_REFUSAL_EXIT or result.stdout != "" or result.stderr != marker:
        raise ValueError("installed game output refusal status or channels differ")
    if type(sentinel_bytes) is not bytes or read_regular_exact(
            sentinel_path, len(sentinel_bytes), "existing output sentinel") != sentinel_bytes:
        raise ValueError("output refusal changed the existing sentinel")
    return {"status": "expected", "returncode": OUTPUT_REFUSAL_EXIT, "stdout_empty": True, "stderr": marker,
            "process_timeout_seconds": 10, "evidence": "game_output_refused"}


def _typed_equal(left, right):
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return set(left) == set(right) and all(_typed_equal(left[key], right[key]) for key in left)
    if type(left) is list:
        return len(left) == len(right) and all(_typed_equal(a, b) for a, b in zip(left, right))
    return left == right


def expected_game_output_receipt(expectations):
    expected_payload = expected_observation(expectations)
    observed_digest = sha256(expected_payload)
    return {
        "expectations_sha256": sha256(expectations),
        "observed_sha256": observed_digest,
        **observation_coverage(expected_payload),
        "prefixes": {
            prefix: {"observed_sha256": observed_digest, "controls": list(CONTROL_EVIDENCE)}
            for prefix in ("initial", "relocated")
        },
    }


def game_output_receipt_expected():
    return expected_game_output_receipt(source_expectations())


def validate_game_output_receipt(receipt, expectations, observations=None, controls=None):
    expected_payload = expected_observation(expectations)
    expected = expected_game_output_receipt(expectations)
    if not _typed_equal(receipt, expected):
        raise ValueError("game output receipt malformed or not equal to the independent derivation")
    if observations is not None:
        if type(observations) is not dict or set(observations) != {"initial", "relocated"}:
            raise ValueError("game output observations must contain both prefixes")
        for prefix in ("initial", "relocated"):
            if type(observations[prefix]) is not bytes or observations[prefix] != expected_payload:
                raise ValueError("game output %s differs from the source derivation" % prefix)
    if controls is not None:
        if type(controls) is not dict or set(controls) != {"initial", "relocated"}:
            raise ValueError("game output controls must contain both prefixes")
        for prefix in ("initial", "relocated"):
            names = controls[prefix]
            if type(names) not in (list, tuple) or any(type(name) is not str for name in names) or \
                    list(names) != list(CONTROL_EVIDENCE):
                raise ValueError("game output %s control inventory differs" % prefix)
    return None


def build_game_output_receipt(expectations, observations, controls):
    payload = expected_observation(expectations)
    receipt = expected_game_output_receipt(expectations)
    actual_digests = {}
    for prefix in ("initial", "relocated"):
        actual = observations[prefix]
        require(type(actual) is bytes and actual == payload,
                "game output %s differs from the source derivation" % prefix)
        actual_digests[prefix] = sha256(actual)
        names = controls[prefix]
    require(actual_digests["initial"] == actual_digests["relocated"] == sha256(payload),
            "game output observed hashes disagree with the independent source derivation")
    receipt["observed_sha256"] = actual_digests["initial"]
    for prefix in ("initial", "relocated"):
        receipt["prefixes"][prefix]["observed_sha256"] = actual_digests[prefix]
    validate_game_output_receipt(receipt, expectations, observations, controls)
    return receipt


def game_output_self_test():
    expectations = source_expectations()
    expected_payload = expected_observation(expectations)
    digest = sha256(expected_payload)
    with tempfile.TemporaryDirectory(prefix="gamecubicle-game-proof-selftest-") as temporary:
        root = Path(temporary)
        observed = root / "observed.bin"
        observed.write_bytes(expected_payload)
        good_observation = validate_observed_file(observed, expected_payload)
        require(good_observation["observed_sha256"] == digest, "self-test positive observation digest differs")
        for name, data in (("missing", None), ("short", expected_payload[:-1]),
                           ("oversized", expected_payload + b"x"), ("wrong", b"X" + expected_payload[1:])):
            candidate = root / (name + ".bin")
            if data is not None:
                candidate.write_bytes(data)
            try:
                validate_observed_file(candidate, expected_payload)
            except ValueError:
                pass
            else:
                raise ValueError("game output self-test accepted " + name + " observed data")
        symlink = root / "symlink.bin"
        symlink.symlink_to(observed)
        try:
            validate_observed_file(symlink, expected_payload)
        except ValueError:
            pass
        else:
            raise ValueError("game output self-test accepted a symlinked observation")

        path = root / "not-created.bin"
        valid = subprocess.CompletedProcess([], 0, GAME_PASS_LINE, "")
        require(validate_replay_process(valid, observed, expected_payload)["observed_sha256"] == digest,
                "game replay process positive control failed")
        for bad in (subprocess.CompletedProcess([], 1, GAME_PASS_LINE, ""),
                    subprocess.CompletedProcess([], -11, "", "crash"),
                    subprocess.CompletedProcess([], 124, "", "timeout"),
                    subprocess.CompletedProcess([], 0, GAME_PASS_LINE + "extra", ""),
                    subprocess.CompletedProcess([], 0, GAME_PASS_LINE, "warning"),
                    subprocess.CompletedProcess([], 0, "", ""),
                    subprocess.TimeoutExpired(["consumer"], 10),
                    OSError("launch failure")):
            try:
                validate_replay_process(bad, observed, expected_payload)
            except ValueError:
                continue
            raise ValueError("game output self-test accepted a bad replay process")

        for flag, marker in GAME_CONTROL_MARKERS.items():
            valid_control = subprocess.CompletedProcess([], 42, "", marker + "\n")
            validate_control_process(valid_control, flag, path)
            for bad in (subprocess.CompletedProcess([], 1, "", marker + "\n"),
                        subprocess.CompletedProcess([], -11, "", ""),
                        subprocess.CompletedProcess([], 124, "", marker + "\n"),
                        subprocess.CompletedProcess([], 42, "unexpected", marker + "\n"),
                        subprocess.CompletedProcess([], 42, "", marker + " changed\n"),
                        subprocess.TimeoutExpired(["consumer"], 10)):
                try:
                    validate_control_process(bad, flag, path)
                except ValueError:
                    continue
                raise ValueError("game output self-test accepted a bad semantic control")
        wrong_channel = subprocess.CompletedProcess([], 42, "", "EXPECTED_GAME_OUTPUT_WRONG_AUDIO checkpoint=boot serial=0 channel=right\n")
        try:
            validate_control_process(wrong_channel, "--wrong-audio", path)
        except ValueError:
            pass
        else:
            raise ValueError("game output self-test accepted wrong channel attribution")

        for reason, marker in INPUT_REFUSALS.items():
            validate_input_refusal(subprocess.CompletedProcess([], 2, "", marker), reason, path)
            try:
                validate_input_refusal(subprocess.CompletedProcess([], 42, "", marker), reason, path)
            except ValueError:
                pass
            else:
                raise ValueError("game output self-test accepted an input refusal as semantic mismatch")
        sentinel = root / "existing.bin"
        sentinel_bytes = b"preserve this existing output\n"
        sentinel.write_bytes(sentinel_bytes)
        validate_output_refusal(subprocess.CompletedProcess([], OUTPUT_REFUSAL_EXIT, "", OUTPUT_REFUSAL),
                                sentinel, sentinel_bytes)
        for bad in (subprocess.CompletedProcess([], 1, "", OUTPUT_REFUSAL),
                    subprocess.CompletedProcess([], OUTPUT_REFUSAL_EXIT, "", OUTPUT_REFUSAL + "extra\n"),
                    subprocess.CompletedProcess([], 3, "", OUTPUT_REFUSAL),
                    subprocess.CompletedProcess([], 42, "", OUTPUT_REFUSAL)):
            try:
                validate_output_refusal(bad, sentinel, sentinel_bytes)
            except ValueError:
                continue
            raise ValueError("game output self-test accepted a bad output refusal")

        observations = {"initial": expected_payload, "relocated": expected_payload}
        controls = {"initial": list(CONTROL_EVIDENCE), "relocated": list(CONTROL_EVIDENCE)}
        receipt = build_game_output_receipt(expectations, observations, controls)
        mutations = []
        for key in RECEIPT_KEYS:
            changed = dict(receipt); changed.pop(key); mutations.append(changed)
        changed = dict(receipt); changed["unexpected"] = True; mutations.append(changed)
        for key, value in (("checkpoints", True), ("video_bytes", 1), ("pcm_frames", "1824"),
                           ("rumble_records", False), ("observed_sha256", "z" * 64),
                           ("expectations_sha256", "0" * 64)):
            changed = dict(receipt); changed[key] = value; mutations.append(changed)
        changed = dict(receipt); changed["prefixes"] = dict(receipt["prefixes"]); changed["prefixes"].pop("relocated"); mutations.append(changed)
        changed = dict(receipt); changed["prefixes"] = {**receipt["prefixes"], "unexpected": receipt["prefixes"]["initial"]}; mutations.append(changed)
        changed = dict(receipt); changed["prefixes"] = {**receipt["prefixes"], "initial": {**receipt["prefixes"]["initial"], "controls": []}}; mutations.append(changed)
        duplicate_controls = list(receipt["prefixes"]["initial"]["controls"])
        duplicate_controls[-1] = duplicate_controls[0]
        changed = dict(receipt); changed["prefixes"] = {**receipt["prefixes"], "initial": {**receipt["prefixes"]["initial"], "controls": duplicate_controls}}; mutations.append(changed)
        changed = dict(receipt); changed["prefixes"] = {**receipt["prefixes"], "relocated": {**receipt["prefixes"]["relocated"], "observed_sha256": "0" * 64}}; mutations.append(changed)
        for malformed in mutations:
            try:
                validate_game_output_receipt(malformed, expectations, observations, controls)
            except ValueError:
                continue
            raise ValueError("game output self-test accepted a malformed receipt")
        wrong = b"X" + expected_payload[1:]
        try:
            build_game_output_receipt(expectations, {"initial": wrong, "relocated": wrong}, controls)
        except ValueError:
            pass
        else:
            raise ValueError("game output self-test accepted equal but wrong prefix bytes")
        duplicate_inventory = {"initial": list(CONTROL_EVIDENCE), "relocated": list(CONTROL_EVIDENCE)}
        duplicate_inventory["initial"][-1] = duplicate_inventory["initial"][0]
        try:
            validate_game_output_receipt(receipt, expectations, observations, duplicate_inventory)
        except ValueError:
            pass
        else:
            raise ValueError("game output self-test accepted duplicate control evidence")
        cases = (1 + 5 + 1 + 8 + 3 + 15 + 1 + 2 + 2 + 1 + 4 + len(mutations) + 1 + 1)
        print("GAME_PACKAGE_PROOF_SELFTEST_PASS cases=%d" % cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--validate-output", type=Path, metavar="PATH")
    group.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        if args.self_test:
            game_output_self_test()
        else:
            expected = expected_observation(source_expectations())
            report = validate_observed_file(args.validate_output, expected)
            print("GAME_PACKAGE_OUTPUT_PASS checkpoints=%d video_bytes=%d pcm_frames=%d rumble_records=%d observed_sha256=%s" %
                  (report["checkpoints"], report["video_bytes"], report["pcm_frames"],
                   report["rumble_records"], report["observed_sha256"]))
        return 0
    except (OSError, ValueError) as error:
        print("GAME_PACKAGE_PROOF_FAIL: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
