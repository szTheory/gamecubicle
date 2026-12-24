"""Check consumer input against the frozen tape and frame oracle."""
import json
from pathlib import Path

GUEST = Path(__file__).resolve().parents[1] / "fixtures/paired-guest"


def rows():
    samples = json.loads((GUEST / "tape.json").read_text())["samples"]
    checkpoints = json.loads((GUEST / "oracle.json").read_text())["checkpoints"]
    if len(samples) != 4 or len(checkpoints) != 5:
        raise ValueError("paired checkpoint inventory")
    for index, checkpoint in enumerate(checkpoints):
        tick = checkpoint["tick"]
        buttons = "0x0000"
        if index < len(samples):
            if samples[index]["tick"] != tick:
                raise ValueError("paired input boundary")
            buttons = samples[index]["buttons"]
        x, y = checkpoint["position"]
        yield f"{tick} {buttons} {x} {y} {checkpoint['frame_yuyv_hex']}"


if __name__ == "__main__":
    if (GUEST / "replay.tsv").read_text() != "\n".join(rows()) + "\n":
        raise ValueError("paired replay rows differ from frozen expectations")
    print("PAIRED_REPLAY_INPUT_PASS")
