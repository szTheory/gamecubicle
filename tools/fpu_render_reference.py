"""Offline scalar image to YUYV reference."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "fixtures/fpu-oracle/render"
BUFFER = DIR / "buffer.bin"
FRAME = DIR / "frame.yuyv"
RECORD = DIR / "expectation.json"
DIGEST = "0c720accca302531e03205e017629ac1a6684a258196775edcb054aa615adbe2"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def derive(image):
    require(len(image) == 192, "invalid image size")
    pixels = image[::3]
    runs = sum(i % 8 == 0 or x != pixels[i - 1] for i, x in enumerate(pixels))
    frame = bytearray()
    for gray in pixels + bytes(32):
        frame.extend(bytes((16 + (219 * gray + 127) // 255, 128)) * 4)
    return bytes(frame), runs


def expectation(image):
    distinct = sorted(set(image))
    require(hashlib.sha256(image).hexdigest() == DIGEST and
            distinct == [3, 5, 6, 7, 8, 9, 14] and
            image[::3] == image[1::3] == image[2::3], "invalid buffer")
    frame, runs = derive(image)
    require(runs == 37 and len(frame) == 768, "invalid geometry")
    record = {
        "schema": 1,
        "buffer": {
            "project": "skeeto/mandel-simd", "license": "Unlicense",
            "commit": "1e9cf34e93cfaa60fba487e722dec2cc33e89ca3",
            "bytes": len(image), "nonzero": sum(bool(x) for x in image),
            "distinct_values": distinct, "sha256": DIGEST,
            "derivation": "Independent host build of scalar mandel_basic at 8x8x16 with libm sqrtf and -ffp-contract=off, never an emulator observation."
        },
        "mapping": {
            "kind": "horizontal runs of first RGB channel", "scale_x": 4,
            "source": [8, 8], "frame": [32, 12], "background": 0,
            "luma": "16 + (219*gray + 127)//255", "chroma": 128
        },
        "frame": {
            "sha256": hashlib.sha256(frame).hexdigest(), "bytes": len(frame),
            "stride": 64, "format": 1, "flags": 0, "width": 32, "height": 12,
            "field_serial": 1, "parity": 0
        },
        "runs": runs, "derived_before_test": True
    }
    return frame, json.dumps(record, indent=2, sort_keys=True) + "\n"


def validate(image, frame, record):
    expected_frame, expected_record = expectation(image)
    require(frame == expected_frame, "frame mismatch")
    require(record == expected_record, "record mismatch")


def self_test(image, frame, record):
    require(len(set(frame[::2])) > 1, "blank frame")
    changed = bytes([image[0] ^ 1]) + image[1:]
    require(derive(changed)[0] != frame, "ineffective bit flip")
    digest = hashlib.sha256(frame).hexdigest()
    for bad in (record.replace(digest, "0" * 64), "{"):
        try:
            validate(image, frame, bad)
        except ValueError:
            continue
        raise ValueError("accepted invalid record")
    print("FPU_RENDER_REF_SELFTEST_PASS cases=4")


def check_history():
    if not (ROOT / ".git").exists():
        print("history_unavailable")
        return
    if subprocess.check_output(["git", "rev-parse", "--is-shallow-repository"],
                               cwd=ROOT, text=True).strip() == "true":
        print("history_unavailable")
        return
    test = subprocess.check_output(
        ["git", "log", "--reverse", "--format=%H", "--", "tests/fpu_render_api.c"],
        cwd=ROOT, text=True).splitlines()
    if not test:
        print("history_unavailable")
        return
    for path in (BUFFER, FRAME, RECORD):
        relative = str(path.relative_to(ROOT))
        frozen = subprocess.check_output(
            ["git", "log", "-1", "--format=%H", "--", relative],
            cwd=ROOT, text=True).strip()
        require(frozen and frozen != test[0], "missing independent freeze")
        subprocess.run(["git", "merge-base", "--is-ancestor", frozen, test[0]],
                       cwd=ROOT, check=True)
        require(subprocess.check_output(["git", "show", "HEAD:" + relative],
                                       cwd=ROOT) == path.read_bytes(), "uncommitted fixture")
    print("derived_before_test")


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("derive", "check", "self-test", "check-history"):
        modes.add_argument("--" + mode, action="store_true")
    args = parser.parse_args()
    image = BUFFER.read_bytes()
    if args.derive:
        frame, record = expectation(image)
        FRAME.write_bytes(frame)
        RECORD.write_text(record, encoding="ascii")
        return
    frame = FRAME.read_bytes()
    record = RECORD.read_text(encoding="ascii")
    validate(image, frame, record)
    if args.self_test:
        self_test(image, frame, record)
    elif args.check_history:
        check_history()
    else:
        print("FPU_RENDER_REF_PASS buffer=192 frame=768 runs=37")


if __name__ == "__main__":
    main()
