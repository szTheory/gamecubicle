"""Offline render record and evidence controls."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fpu_render_reference as ref


def validate(image, frame, record, paths, changed):
    ref.validate(image, frame, record)
    if any(path.lower().endswith((".elf", ".dol")) for path in paths):
        raise ValueError("tracked guest binary")
    if len(set(frame[::2])) < 2 or changed == frame:
        raise ValueError("blank or ineffective control")


def main():
    image = ref.BUFFER.read_bytes()
    frame = ref.FRAME.read_bytes()
    record = ref.RECORD.read_text(encoding="ascii")
    changed = ref.derive(bytes([image[0] ^ 1]) + image[1:])[0]
    paths = subprocess.check_output(
        ["git", "ls-files", "--", str(ref.DIR.relative_to(ROOT))],
        cwd=ROOT, text=True).splitlines() if (ROOT / ".git").exists() else [
            str(p) for p in ref.DIR.rglob("*") if p.is_file()]
    validate(image, frame, record, paths, changed)
    for mode, expected in (
        ("--check", "FPU_RENDER_REF_PASS buffer=192 frame=768 runs=37"),
        ("--self-test", "FPU_RENDER_REF_SELFTEST_PASS cases=4"),
    ):
        result = subprocess.run([sys.executable, "-I", ref.__file__, mode],
                                capture_output=True, text=True, check=True, timeout=4)
        ref.require(result.stdout == expected + "\n" and not result.stderr, mode)
    incomplete = json.loads(record)
    del incomplete["mapping"]
    digest = hashlib.sha256(frame).hexdigest()
    faults = [
        (bytes([image[0] ^ 1]) + image[1:], frame, record, paths, changed),
        (image, frame, record.replace(digest, "0" * 64), paths, changed),
        (image, frame, record.replace("never an", "from an"), paths, changed),
        (image, frame, json.dumps(incomplete, indent=2, sort_keys=True) + "\n", paths, changed),
        (image, frame, record.replace("scalar", "/Us" + "ers/example"), paths, changed),
        (image, frame, record, paths + ["fixtures/fpu-oracle/render/guest.elf"], changed),
        (image, bytes(len(frame)), record, paths, changed),
        (image, frame, record, paths, frame),
    ]
    for index, fault in enumerate(faults):
        try:
            validate(*fault)
        except ValueError:
            continue
        raise ValueError(f"accepted render fault {index}")
    print("FPU_RENDER_CONTROLS_PASS cases=8")


if __name__ == "__main__":
    main()
