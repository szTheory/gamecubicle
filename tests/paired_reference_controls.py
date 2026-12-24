#!/usr/bin/env python3
"""Focused negative controls for the paired-single integer oracle."""

import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fpu_reference as fp
import paired_reference as pr


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    count = pr.check_vectors()
    check(count >= 8000, "the frozen inventory lost scale/selector/W coverage")

    # A changed expected lane must be rejected by the independent vector checker.
    document = json.loads(pr.FIXTURE.read_text())
    add_cases = [case for case in document["cases"] if case["op"] == "add"]
    check(all(set(case.get("registers", {})) == {"d", "a", "b"} for case in add_cases),
          "an addition vector lacks explicit register operands")
    for case in add_cases:
        if case["registers"]["a"] == case["registers"]["b"]:
            check(case["left"] == case["right"], "aliased source register has contradictory operands")
            check(case["expected"] == pr.evaluate(case), "aliased source result is stale")

    # The documented generator must reproduce identical bytes from its ordered inputs.
    with tempfile.TemporaryDirectory(prefix="gamecubicle-paired-recipe-") as temp:
        first = Path(temp) / "first.json"
        second = Path(temp) / "second.json"
        pr.write_vectors(first)
        pr.write_vectors(second)
        check(first.read_bytes() == second.read_bytes(), "vector recipe is not deterministic")

    document["cases"][0]["expected"]["lanes"][0] = "0000000000000000"
    with tempfile.TemporaryDirectory(prefix="gamecubicle-paired-ref-") as temp:
        mutant = Path(temp) / "vectors.json"
        mutant.write_text(json.dumps(document))
        try:
            pr.check_vectors(mutant)
        except ValueError:
            pass
        else:
            raise AssertionError("changed expected lane was accepted")

    # Independent load scales use F = I * 2**(-S), and memory is big-endian.
    half, one = pr.quantized_load(bytes.fromhex("0102"), pr.make_gqr(6, 1), 0, 0)
    check((half, one) == (pr.widen_single(0x3F000000), pr.widen_single(0x3F800000)),
          "load scale sign or lane ordering changed")

    # W=1 consumes PS0 only, even when PS1 contains a binary64-only value.
    data = pr.quantized_store((pr.widen_single(0x3FC00000), 0x3FF0000000000001),
                              pr.make_gqr(store_type=4), 7, 1)
    check(data == b"\x01", "W=1 inspected or stored PS1")

    # Type-zero load preserves denorm bits. Type-zero store flushes them to +0.
    loaded = pr.quantized_load(bytes.fromhex("80000001"), pr.make_gqr(0), 0, 1)
    check(pr.narrow_widened(loaded[0]) == 0x80000001, "type-zero load lost a denormal")
    stored = pr.quantized_store((loaded[0], pr.widen_single(0)), pr.make_gqr(store_type=0), 0, 1)
    check(stored == b"\x00\x00\x00\x00", "type-zero store did not flush a denormal")

    # Both NaN payloads survive a type-zero store, including the signaling bit.
    payloads = pr.quantized_store((pr.widen_single(0x7FC12345), pr.widen_single(0x7F812345)),
                                  pr.make_gqr(store_type=0), 0, 0)
    check(payloads == bytes.fromhex("7fc123457f812345"), "type-zero store changed NaN payload bits")

    # An exception from PS1 alone refuses the complete instruction and preserves a
    # destination that does not overlap either source and currently holds doubles.
    one = pr.widen_single(0x3F800000)
    maximum = pr.widen_single(0x7F7FFFFF)
    old = (0x3FF0000000000001, 0xBFF0000000000001)
    result = pr.paired_add((one, maximum), (one, maximum), fp.OE, destination=old)
    check(result["status"] == fp.UNSUPPORTED, "PS1 overflow with OE did not refuse")
    check(result["lanes"] == list(old) and result["fpscr"] == fp.OE,
          "refused paired addition partially changed destination or FPSCR")

    # A PS1-only invalid operation must also refuse when VE is enabled.
    invalid = pr.paired_add((one, pr.widen_single(0x7F800000)),
                            (one, pr.widen_single(0xFF800000)), fp.VE, destination=old)
    check(invalid["status"] == fp.UNSUPPORTED and invalid["lanes"] == list(old),
          "PS1 invalid operation did not refuse atomically")

    # The lane result is selected from each matching lane, and FPRF describes PS0.
    result = pr.paired_add((one, pr.widen_single(0x40000000)),
                           (one, pr.widen_single(0x40400000)))
    check(result["lanes"] == [pr.widen_single(0x40000000), pr.widen_single(0x40A00000)],
          "paired lanes were swapped or not added independently")
    check(((result["fpscr"] & fp.FPRF_MASK) >> fp.FPRF_SHIFT) == fp.FPRF_POS_NORMAL,
          "FPRF did not use PS0 classification")

    # A binary64-only source is refused, while its old destination remains intact.
    result = pr.paired_add((0x3FF0000000000001, one), (one, one), destination=old)
    check(result["status"] == fp.UNSUPPORTED and result["lanes"] == list(old),
          "binary64-only paired input was accepted or changed destination")

    print("PAIRED_REF_CONTROLS_PASS vectors=%d controls=9" % count)


if __name__ == "__main__":
    main()
