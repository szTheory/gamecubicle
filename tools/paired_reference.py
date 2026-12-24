#!/usr/bin/env python3
"""Independent integer oracle for the admitted paired-single forms.

Inputs and results use the core's widened binary64 lane representation. Every
paired lane must be an exact widening of one binary32 value. Quantized integer
conversion is performed from integer significands and powers of two. Paired
addition reuses the project-owned independent binary32 rounding model in
fpu_reference.py, never the emulator core.
"""

import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fpu_reference as fp

FIXTURE = ROOT / "fixtures/paired-oracle/vectors.json"
SCHEMA = "gamecubicle.paired-oracle.v1"
VALID_TYPES = frozenset((0, 4, 5, 6, 7))
GQR_MASK = (0x3F << 24) | (7 << 16) | (0x3F << 8) | 7
MASK32 = 0xFFFFFFFF
MASK64 = 0xFFFFFFFFFFFFFFFF


def sign6(value):
    value &= 0x3F
    return value - 64 if value & 0x20 else value


def gqr_fields(gqr, direction):
    if not isinstance(gqr, int) or not 0 <= gqr <= MASK32:
        raise ValueError("GQR is outside uint32")
    if gqr & ~GQR_MASK:
        raise ValueError("reserved GQR field is nonzero")
    if direction == "load":
        kind = (gqr >> 16) & 7
        scale = sign6(gqr >> 24)
    elif direction == "store":
        kind = gqr & 7
        scale = sign6(gqr >> 8)
    else:
        raise ValueError("direction must be load or store")
    if kind not in VALID_TYPES:
        raise ValueError("reserved quantized type")
    return kind, scale


def make_gqr(load_type=0, load_scale=0, store_type=0, store_scale=0):
    if load_type not in range(8) or store_type not in range(8):
        raise ValueError("quantized type is outside three bits")
    if not -32 <= load_scale <= 31 or not -32 <= store_scale <= 31:
        raise ValueError("scale is outside signed six-bit range")
    return (((load_scale & 0x3F) << 24) | (load_type << 16)
            | ((store_scale & 0x3F) << 8) | store_type)


def widen_single(word):
    if not isinstance(word, int) or not 0 <= word <= MASK32:
        raise ValueError("single word is outside uint32")
    return fp._single_to_double(word)


def narrow_widened(bits):
    """Return the original binary32 bits only when bits are an exact widening."""
    if not isinstance(bits, int) or not 0 <= bits <= MASK64:
        raise ValueError("lane is outside uint64")
    kind, sign, mag, _exp = fp.unpack(bits, 64)
    if kind in ("qnan", "snan"):
        if mag & ((1 << 29) - 1):
            raise ValueError("NaN lane is not an exact widened single")
        word = (sign << 31) | (0xFF << 23) | (mag >> 29)
    else:
        word = fp._double_to_single_truncate(bits)
        if fp._single_to_double(word) != bits:
            raise ValueError("lane contains a binary64-only value")
    return word


def _load_integer(raw, kind, scale):
    signed = kind in (6, 7)
    width = 1 if kind in (4, 6) else 2
    value = int.from_bytes(raw, "big", signed=signed)
    sign = int(value < 0)
    result = fp.round_pack(sign, abs(value), -scale, 32, fp.RN_MODE)[0]
    return widen_single(result)


def quantized_load(data, gqr, selector, w):
    """Apply psq_lx conversion, returning two widened lanes."""
    if not isinstance(selector, int) or not 0 <= selector <= 7:
        raise ValueError("GQR selector is outside three bits")
    if w not in (0, 1):
        raise ValueError("W must be zero or one")
    kind, scale = gqr_fields(gqr, "load")
    width = {0: 4, 4: 1, 5: 2, 6: 1, 7: 2}[kind]
    count = 1 if w else 2
    if not isinstance(data, bytes) or len(data) < count * width:
        raise ValueError("quantized load input is short")
    lanes = []
    for index in range(count):
        raw = data[index * width:(index + 1) * width]
        if kind == 0:
            lanes.append(widen_single(int.from_bytes(raw, "big")))
        else:
            lanes.append(_load_integer(raw, kind, scale))
    if w:
        lanes.append(0x3FF0000000000000)
    return tuple(lanes)


def _integer_store(bits, kind, scale):
    value_kind, sign, significand, exponent = fp.unpack(bits, 64)
    if kind in (4, 5):
        low, high = 0, (1 << (8 if kind == 4 else 16)) - 1
    else:
        width = 8 if kind == 6 else 16
        low, high = -(1 << (width - 1)), (1 << (width - 1)) - 1
    if value_kind in ("qnan", "snan", "inf"):
        value = low if sign else high
    elif value_kind == "zero":
        value = 0
    else:
        shift = exponent + scale
        magnitude = significand << shift if shift >= 0 else significand >> -shift
        value = -magnitude if sign else magnitude
        value = min(high, max(low, value))
    width = 1 if kind in (4, 6) else 2
    return (value & ((1 << (width * 8)) - 1)).to_bytes(width, "big")


def quantized_store(lanes, gqr, selector, w):
    """Apply psq_stx conversion, returning big-endian bytes."""
    if not isinstance(selector, int) or not 0 <= selector <= 7:
        raise ValueError("GQR selector is outside three bits")
    if w not in (0, 1):
        raise ValueError("W must be zero or one")
    if not isinstance(lanes, (tuple, list)) or len(lanes) != 2:
        raise ValueError("paired source must contain two lanes")
    kind, scale = gqr_fields(gqr, "store")
    count = 1 if w else 2
    words = tuple(narrow_widened(lane) for lane in lanes[:count])
    output = bytearray()
    for word, bits in zip(words[:count], lanes[:count]):
        if kind == 0:
            if fp.unpack(word, 32)[0] == "subnormal":
                output.extend(b"\x00\x00\x00\x00")
            else:
                output.extend(word.to_bytes(4, "big"))
        else:
            output.extend(_integer_store(bits, kind, scale))
    return bytes(output)


def paired_add(left, right, fpscr=0, destination=None):
    """Execute ps_add using two independently rounded binary32 additions."""
    if (not isinstance(fpscr, int) or not 0 <= fpscr <= MASK32
            or not isinstance(left, (tuple, list)) or len(left) != 2
            or not isinstance(right, (tuple, list)) or len(right) != 2):
        raise ValueError("invalid paired-add operands")
    if destination is None:
        destination = left
    if not isinstance(destination, (tuple, list)) or len(destination) != 2:
        raise ValueError("paired destination must contain two lanes")
    try:
        if any(not isinstance(lane, int) or not 0 <= lane <= MASK64 for lane in destination):
            raise ValueError("paired destination lane is outside uint64")
        for lane in (*left, *right):
            narrow_widened(lane)
    except ValueError:
        return {"status": fp.UNSUPPORTED, "lanes": list(destination), "fpscr": fpscr}

    # Project policy: FR and FI become the OR across lanes. The 750CL manual
    # identifies both fields and says exceptions can arise in either lane but
    # does not state how the two lane-local FR/FI values combine.
    results = []
    flags = []
    fr = fi = 0
    for a, b in zip(left, right):
        lane_state = fp.State()
        lane_state.fpscr = fpscr & 3
        lane_state.f[1], lane_state.f[2] = a, b
        status = fp.execute("fadds", (0, 1, 2), lane_state)
        if status != fp.RETIRED:
            raise AssertionError("independent single-add model refused with enables clear")
        results.append(lane_state.f[0])
        flags.append(lane_state.fpscr & fp.STICKY)
        fr |= int(bool(lane_state.fpscr & fp.FR))
        fi |= int(bool(lane_state.fpscr & fp.FI))

    raised = set()
    for name, mask in fp.EXC_BIT.items():
        if any(lane_flags & mask for lane_flags in flags):
            raised.add(name)
    ps0_word = narrow_widened(results[0])
    cls = fp.fprf_class(ps0_word, 32)
    new_fpscr, refused = fp.fpscr_apply(fpscr, raised, fr, fi, cls)
    if refused:
        return {"status": fp.UNSUPPORTED, "lanes": list(destination), "fpscr": fpscr}
    return {"status": fp.RETIRED, "lanes": results, "fpscr": new_fpscr}


def _hex(value, width):
    return format(value, "0%dx" % width)


def evaluate(case):
    operation = case["op"]
    if operation == "load":
        result = quantized_load(bytes.fromhex(case["data"]), int(case["gqr"], 16),
                                case["selector"], case["w"])
        return {"lanes": [_hex(value, 16) for value in result]}
    if operation == "store":
        lanes = [int(value, 16) for value in case["lanes"]]
        result = quantized_store(lanes, int(case["gqr"], 16),
                                 case["selector"], case["w"])
        return {"data": result.hex()}
    if operation == "add":
        destination = case.get("destination")
        result = paired_add([int(value, 16) for value in case["left"]],
                            [int(value, 16) for value in case["right"]],
                            int(case["fpscr"], 16),
                            None if destination is None else [int(value, 16) for value in destination])
        return {"status": result["status"],
                "lanes": [_hex(value, 16) for value in result["lanes"]],
                "fpscr": _hex(result["fpscr"], 8)}
    raise ValueError("unknown vector operation")


def check_vectors(path=FIXTURE):
    document = json.loads(path.read_text())
    if document.get("schema") != SCHEMA or not isinstance(document.get("cases"), list):
        raise ValueError("paired oracle schema mismatch")
    seen = set()
    for case in document["cases"]:
        ident = case.get("id")
        if not isinstance(ident, str) or ident in seen:
            raise ValueError("missing or duplicate vector id")
        seen.add(ident)
        observed = evaluate(case)
        if observed != case.get("expected"):
            raise ValueError("%s expected %r got %r" % (ident, case.get("expected"), observed))
    return len(seen)


def make_document():
    """Build the frozen vector inventory in a stable, explicit order."""
    cases = []

    def add(case):
        case["expected"] = evaluate(case)
        cases.append(case)

    for selector in range(8):
        add({"id": "load-f32-q%d-w0-payloads" % selector, "op": "load",
             "selector": selector, "w": 0, "gqr": "%08x" % make_gqr(load_type=0),
             "data": "800000017f812345"})
        add({"id": "load-f32-q%d-w1-denormal" % selector, "op": "load",
             "selector": selector, "w": 1, "gqr": "%08x" % make_gqr(load_type=0),
             "data": "80000001"})

    raw_by_type = {4: "817f", 5: "80017fff", 6: "817f", 7: "80017fff"}
    for kind, raw in raw_by_type.items():
        for scale in range(-32, 32):
            for selector in range(8):
                for w in (0, 1):
                    add({"id": "load-t%d-s%+03d-q%d-w%d" % (kind, scale, selector, w),
                         "op": "load", "selector": selector, "w": w,
                         "gqr": "%08x" % make_gqr(load_type=kind, load_scale=scale),
                         "data": raw})

    base_pair = (widen_single(0x3FC00000), widen_single(0xBFC00000))
    for kind in raw_by_type:
        for scale in range(-32, 32):
            for selector in range(8):
                for w in (0, 1):
                    lanes = list(base_pair)
                    if w:
                        lanes[1] = 0x3FF0000000000000
                    add({"id": "store-t%d-s%+03d-q%d-w%d" % (kind, scale, selector, w),
                         "op": "store", "selector": selector, "w": w,
                         "gqr": "%08x" % make_gqr(store_type=kind, store_scale=scale),
                         "lanes": [_hex(value, 16) for value in lanes]})

    for selector in range(8):
        for w in (0, 1):
            lanes = (widen_single(0x80000001), widen_single(0x7F812345))
            add({"id": "store-f32-q%d-w%d-denormal-snan" % (selector, w),
                 "op": "store", "selector": selector, "w": w,
                 "gqr": "%08x" % make_gqr(store_type=0),
                 "lanes": [_hex(value, 16) for value in lanes]})

    for kind in (4, 5, 6, 7):
        for selector in range(8):
            for word, tag in ((0x7F800000, "inf-sign"), (0x7FC12345, "nan-sign")):
                lanes = (widen_single(word), widen_single(word | 0x80000000))
                add({"id": "store-t%d-q%d-w0-%s" % (kind, selector, tag),
                     "op": "store", "selector": selector, "w": 0,
                     "gqr": "%08x" % make_gqr(store_type=kind),
                     "lanes": [_hex(value, 16) for value in lanes]})

    one = widen_single(0x3F800000)
    negative_one = widen_single(0xBF800000)
    half_ulp = widen_single(0x33800000)
    modes = ("nearest-even", "toward-zero", "toward-plus", "toward-minus")
    overlaps = ((3, 4, 5), (4, 4, 5), (5, 4, 5), (4, 4, 4))
    for mode, mode_name in enumerate(modes):
        for destination, source_a, source_b in overlaps:
            left = (one, negative_one)
            right = left if source_a == source_b else (half_ulp, one)
            add({"id": "add-%s-overlap-d%d-a%d-b%d" %
                 (mode_name, destination, source_a, source_b), "op": "add",
                 "left": [_hex(value, 16) for value in left],
                 "right": [_hex(value, 16) for value in right], "fpscr": "%08x" % mode,
                 "registers": {"d": destination, "a": source_a, "b": source_b}})

    old_destination = (0x3FF0000000000001, 0)
    maximum = widen_single(0x7F7FFFFF)
    add({"id": "add-ps1-overflow-enabled-refuses-atomically", "op": "add",
         "left": [_hex(one, 16), _hex(maximum, 16)],
         "right": [_hex(one, 16), _hex(maximum, 16)], "fpscr": "%08x" % fp.OE,
         "destination": [_hex(value, 16) for value in old_destination],
         "registers": {"d": 3, "a": 4, "b": 5}})
    add({"id": "add-ps1-invalid-enabled-refuses-atomically", "op": "add",
         "left": [_hex(one, 16), _hex(widen_single(0x7F800000), 16)],
         "right": [_hex(one, 16), _hex(widen_single(0xFF800000), 16)], "fpscr": "%08x" % fp.VE,
         "destination": [_hex(value, 16) for value in old_destination],
         "registers": {"d": 3, "a": 4, "b": 5}})
    add({"id": "add-ps0-classification-only", "op": "add",
         "left": [_hex(widen_single(0), 16), _hex(one, 16)],
         "right": [_hex(widen_single(0), 16), _hex(one, 16)], "fpscr": "00000000",
         "registers": {"d": 3, "a": 4, "b": 5}})
    add({"id": "add-ps0-qnan-classification", "op": "add",
         "left": [_hex(widen_single(0x7FC12345), 16), _hex(one, 16)],
         "right": [_hex(one, 16), _hex(one, 16)], "fpscr": "00000000",
         "registers": {"d": 3, "a": 4, "b": 5}})
    add({"id": "add-binary64-only-source-refused", "op": "add",
         "left": ["3ff0000000000001", _hex(one, 16)],
         "right": [_hex(one, 16), _hex(one, 16)], "fpscr": "00000000",
         "destination": [_hex(value, 16) for value in old_destination],
         "registers": {"d": 3, "a": 4, "b": 5}})

    return {
        "schema": SCHEMA,
        "encoding": "FPR lanes are widened binary64 encodings of binary32 operands",
        "sources": {
            "manual": "IBM PowerPC 750CL RISC Microprocessor User’s Manual v1.0, §§2.1.2.11, 2.3.4.3, Appendix B psq_lx, psq_stx, ps_add",
            "gekko_reference": "Yet Another GameCube Documentation, Chapter 3, Gekko CPU Overview",
        },
        "recipe": {
            "command": "python3 tools/paired_reference.py --write-vectors",
            "order": "Load vectors, integer load types, integer store types, float store edges, integer store special values, then paired addition.",
            "coverage": "Selectors 0-7, W 0/1, every signed six-bit scale -32..31 for types 4-7, type 0 payload and denormal edges, all four RN modes and register overlap patterns.",
            "generation": "All inputs are literal integer bit patterns; expected values come from this independent integer model and tools/fpu_reference.py. No core implementation or host floating point is used.",
        },
        "policies": {
            "enablement": "The model admits bounded HID2.PSE and GQR access for the selected profile; Gekko LSQE equivalence is unresolved.",
            "fr_fi": "FR and FI are ORed across lanes because the manual lists both as affected but does not specify lane combination.",
            "paired_operand": "A paired source lane must be an exact widened binary32 value; binary64-only values are refused.",
            "denormal_store": "Type-zero quantized stores convert binary32 denormals to positive zero, following §2.3.4.3.",
        },
        "cases": cases,
    }


def write_vectors(path=FIXTURE):
    document = make_document()
    metadata = {key: value for key, value in document.items() if key != "cases"}
    lines = json.dumps(metadata, indent=2, sort_keys=True).splitlines()
    lines[-1] = "  ,\"cases\": ["
    lines.extend("    " + json.dumps(case, sort_keys=True, separators=(",", ":")) +
                 ("," if index + 1 < len(document["cases"]) else "")
                 for index, case in enumerate(document["cases"]))
    lines.extend(("  ]", "}"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return len(document["cases"])


def self_test():
    # The two values straddle one ULP at 1.0 in binary32. RN changes the low lane.
    one = widen_single(0x3F800000)
    half_ulp = widen_single(0x33800000)
    low = widen_single(0x3F800000)
    high = widen_single(0xBF800000)
    expected = [
        ("nearest", fp.RN_MODE, 0x3F800000, 0x00000000),
        ("zero", fp.RZ_MODE, 0x3F800000, 0x00000000),
        ("plus", fp.RP_MODE, 0x3F800001, 0x00000000),
        ("minus", fp.RM_MODE, 0x3F800000, 0x80000000),
    ]
    for _name, mode, word, zero_word in expected:
        result = paired_add((one, high), (half_ulp, one), mode)
        if result["lanes"][0] != widen_single(word) or result["lanes"][1] != widen_single(zero_word):
            raise ValueError("paired rounding mode control failed")

    if quantized_load(bytes.fromhex("0102"), make_gqr(6, 1), 0, 0) != (
            widen_single(0x3F000000), widen_single(0x3F800000)):
        raise ValueError("load scale sign or lane-order control failed")
    if quantized_load(bytes.fromhex("7f"), make_gqr(4, 0), 0, 1)[1] != 0x3FF0000000000000:
        raise ValueError("one-element load default control failed")

    positive = widen_single(0x7F800000)
    negative = widen_single(0xFF800000)
    if quantized_store((positive, negative), make_gqr(store_type=6), 0, 0) != b"\x7f\x80":
        raise ValueError("signed infinity saturation control failed")
    if quantized_store((widen_single(0x7FC12345), negative),
                       make_gqr(store_type=5), 0, 0) != b"\xff\xff\x00\x00":
        raise ValueError("NaN sign saturation control failed")
    if quantized_load(bytes.fromhex("00000001"), make_gqr(0), 0, 1)[0] != widen_single(1):
        raise ValueError("float denormal load control failed")
    if quantized_store((widen_single(1), one), make_gqr(store_type=0), 0, 1) != b"\x00\x00\x00\x00":
        raise ValueError("float denormal store flush control failed")

    # A PS1-only overflow must refuse atomically and must not publish the PS0 result.
    maximum = widen_single(0x7F7FFFFF)
    lane0 = widen_single(0x3F800000)
    destination = (widen_single(0x41200000), widen_single(0xC1200000))
    refused = paired_add((lane0, maximum), (lane0, maximum), fp.OE | fp.RN_MODE,
                         destination=destination)
    if refused["status"] != fp.UNSUPPORTED or refused["lanes"] != list(destination):
        raise ValueError("second-lane enabled exception control failed")
    if refused["fpscr"] != (fp.OE | fp.RN_MODE):
        raise ValueError("refused paired addition changed FPSCR")

    if paired_add((0x3FF0000000000001, one), (one, one))["status"] != fp.UNSUPPORTED:
        raise ValueError("binary64-only paired operand control failed")
    return True


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--write-vectors", action="store_true")
    args = parser.parse_args()
    try:
        if args.check:
            count = check_vectors()
            print("PAIRED_REF_PASS vectors=%d" % count)
        elif args.self_test:
            self_test()
            print("PAIRED_REF_SELFTEST_PASS controls=8")
        else:
            count = write_vectors()
            print("PAIRED_REF_WRITE_PASS vectors=%d" % count)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print("PAIRED_REF_ERROR %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
