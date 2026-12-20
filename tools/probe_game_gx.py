#!/usr/bin/env python3
"""Static proof of the separately produced GX guest and its DOL load image."""

import argparse
from collections import Counter, deque
import hashlib
from itertools import product
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import build_game
import build_game_dol
import build_game_gx
import game_history
import game_inputs
import probe_game


FIXTURE = "fixtures/game-gx/"
ELF_PATH = FIXTURE + "fixture.elf"
DOL_PATH = FIXTURE + "fixture.dol"
MAP_PATH = FIXTURE + "map.json"
REPORT_PATH = FIXTURE + "static-report.json"
RECEIPT_PATH = FIXTURE + build_game_gx.RECEIPT_NAME
FIFO = 0xcc008000
RAM_STACK = (0x8000f000, 0x80010000)
ENTRY_STACK = 0x8000fff0
XFB = (0x80011000, 0x80011300)
RENDER_BUDGET = 1000
UINT32 = 0xffffffff
WIDTHS = {32: 4, 36: 4, 37: 4, 38: 1, 40: 2, 44: 2}
LOADS = (32, 40)
STORES = (36, 37, 38, 44)
BASELINE_ELF = "fixtures/game/fixture.elf"
BASELINE_REPORT = "fixtures/game-probe/probe-report.json"


def _need(ok, reason):
    if not ok:
        raise probe_game.ProbeError(reason)


def _read(path, root=game_inputs.ROOT):
    return game_inputs.read_regular(path, game_inputs.MAX_JSON_BYTES, root=root)


def _image(elf):
    parsed = probe_game._decode_header(elf)
    named = parsed["named"]
    layout = probe_game._validate_segments(elf, parsed, {name: row for name, (_, row) in named.items()})
    _, symbols = probe_game._read_symbols(elf, parsed)
    functions, objects = probe_game._validate_objects(symbols, named)
    _need(parsed["entry"] == probe_game.ENTRY and functions["_start"]["value"] == parsed["entry"],
          "exact start entry")
    code = {}
    for name, function in functions.items():
        address, length = function["value"], function["size"]
        section = ".game.start" if name == "_start" else ".game.text"
        section_index, row = named[section]
        _need(function["section"] == section_index and address % 4 == length % 4 == 0 and
              row[3] <= address < address + length <= row[3] + row[5],
              "aligned function extent: " + name)
        offset = row[4] + address - row[3]
        code[name] = {"address": address, "offset": offset, "words": tuple(
            struct.unpack_from(f">{length // 4}I", elf, offset))}
    for section in (".game.start", ".game.text"):
        row = named[section][1]
        occupied = sorted((function["value"], function["value"] + function["size"])
                          for function in functions.values() if function["section"] == named[section][0])
        cursor = row[3]
        for lo, hi in (*occupied, (row[3] + row[5], row[3] + row[5])):
            _need(cursor <= lo <= cursor + 12, "uncovered executable section or overlap")
            for pc in range(cursor, lo, 4):
                _need(struct.unpack_from(">I", elf, row[4] + pc - row[3])[0] == 0x60000000,
                      "unverified executable padding")
            cursor = hi
    return parsed, layout, code, objects


def _control_flow(code):
    entries = {value["address"]: name for name, value in code.items()}
    graphs, forms = {}, {}
    for name, function in sorted(code.items()):
        start = function["address"]
        words = function["words"]
        end = start + len(words) * 4
        graph, counts = {}, Counter()
        for index, word in enumerate(words):
            pc = start + 4 * index
            form = probe_game._classify(word, pc)
            counts[form] += 1
            branch = probe_game._branch_target(word, pc)
            call = None
            if branch and branch["link"]:
                call = entries.get(branch["target"])
                _need(call in (("game_main",) if name == "_start" else
                               ("game_render", "game_tone") if name == "game_main" else ()),
                      "unknown or recursive linked target")
                successors = (pc + 4,)
            elif branch:
                target = branch["target"]
                _need(start <= target < end and target % 4 == 0, "branch leaves function")
                _need(name != "game_render" or target > pc, "renderer control-flow cycle")
                successors = (target, pc + 4) if word >> 26 == 16 else (target,)
            elif form == "blr":
                successors = ()
            else:
                _need(form != "bclr-bo12", "unknown indirect control flow")
                successors = (pc + 4,)
            _need(all(start <= successor < end for successor in successors), "fallthrough leaves function")
            graph[pc] = (word, form, successors, call)
        graphs[name] = graph
        forms[name] = dict(counts)
    return graphs, forms


def _normalized_words(code):
    names = {function["address"]: name for name, function in code.items()}
    normalized = {}
    for name, function in code.items():
        if name == "game_render":
            continue
        simplified = []
        for index, word in enumerate(function["words"]):
            branch = probe_game._branch_target(word, function["address"] + 4 * index)
            simplified.append(("call", names.get(branch["target"]))
                              if branch and branch["link"] else word)
        normalized[name] = simplified
    return normalized


def _fields(word):
    source, base, index = (word >> 21) & 31, (word >> 16) & 31, (word >> 11) & 31
    immediate = word & 0xffff
    return source, base, index, immediate - ((word & 0x8000) << 1)


def _addition(left, right):
    return None if left is None or right is None else (left + right) & UINT32


def _register_effect(word, form, values, memory=None):
    """Track only the exact register forms in the selected static proof."""
    source, base, index, immediate = _fields(word)
    if form in ("addi", "addis"):
        values[source] = _addition(values[base] if base else 0,
                                   immediate << 16 if form == "addis" else immediate)
    elif form == "ori":
        value = values[source]
        values[base] = None if value is None else value | (word & 0xffff)
    elif form == "rlwinm":
        value = values[source]
        first, last = (word >> 6) & 31, (word >> 1) & 31
        _need(first <= last, "unsupported static rotate mask")
        mask = (UINT32 >> first) & (UINT32 << (31 - last))
        values[base] = None if value is None else ((value << index) | (value >> (32 - index))) & mask
    elif form == "add":
        values[source] = _addition(values[base], values[index])
    elif form == "subf":
        values[source] = _addition(-values[base] if values[base] is not None else None, values[index])
    elif form == "or":
        left, right = values[source], values[index]
        values[base] = None if left is None or right is None else left | right
    elif form == "andi.":
        value = values[source]
        values[base] = None if value is None else value & (word & 0xffff)
    elif form == "mflr":
        values[source] = None
    elif word >> 26 in WIDTHS:
        op = word >> 26
        address = _addition(values[base] if base else 0, immediate)
        if op in LOADS:
            values[source] = memory.get(address) if memory is not None else None
        elif memory is not None and op != 38:
            memory[address] = values[source]
        if op == 37:
            values[base] = address
        return address
    elif form not in ("b", "bl", "blr", "bc-bo4", "bc-bo12", "cmpi", "cmpli", "cmpl"):
        raise probe_game.ProbeError("unmodeled static register effect: " + form)
    return None


def _span(address, width, bounds):
    return address is not None and bounds[0] <= address <= bounds[1] - width


def _store_space(address, width):
    _need(address is not None, "unbounded effective store address")
    _need(address % width == 0, "unaligned effective store address")
    _need(not (address < XFB[1] and address + width > XFB[0]), "CPU originated XFB store")
    if address == FIFO:
        _need(width == 1, "FIFO ingress width")
        return "FIFO"
    if _span(address, width, RAM_STACK):
        return "stack"
    if _span(address, width, (0x80011400, 0x80011420)):
        return "PCM"
    if _span(address, width, (0x80011500, 0x80011528)):
        return "mailbox"
    if width == 2 and address in (0xcc00500a, 0xcc005030, 0xcc005032, 0xcc005036):
        return "DSP"
    if width == 2 and address - 0xcc002000 in (0, 2, 12, 14, 16, 18, 28, 30, 36, 38, 72, 74):
        return "VI"
    if width == 4 and address in (0xcc006400, 0xcc006430, 0xcc006438):
        return "SI"
    raise probe_game.ProbeError(f"unreviewed store destination: {address:08x} ({width} bytes)")


def _nonrenderer_stores(graphs, code):
    stores = {}
    render_stack = set()
    for name in ("_start", "game_main", "game_tone"):
        graph = graphs[name]
        start = code[name]["address"]
        initial = [None] * 32
        if name == "game_main":
            initial[1] = ENTRY_STACK
        if name == "game_tone":
            initial[1] = ENTRY_STACK - 96
        incoming = {start: initial}
        work = deque((start,))
        iterations = 0
        discovered = {}
        while work:
            pc = work.popleft()
            iterations += 1
            _need(iterations <= 33 * len(graph), "static non-renderer control-flow work cap")
            values = incoming[pc].copy()
            word, form, successors, call = graph[pc]
            address = _register_effect(word, form, values)
            operation = word >> 26
            if operation in STORES:
                width = WIDTHS[operation]
                space = _store_space(address, width)
                _need(space != "FIFO", "FIFO write outside renderer")
                discovered[pc] = {"pc": pc, "width": width, "address": address, "space": space}
            if call is not None:
                if call == "game_render":
                    render_stack.add(values[1])
                if call == "game_tone":
                    _need(values[1] == ENTRY_STACK - 96, "unproved tone entry stack")
                if call == "game_main":
                    _need(values[1] == ENTRY_STACK, "unproved main entry stack")
                for register in (0, *range(3, 13)):
                    values[register] = None
            for successor in successors:
                previous = incoming.get(successor)
                if previous is None:
                    incoming[successor] = values
                    work.append(successor)
                else:
                    joined = [left if left == right else None for left, right in zip(values, previous)]
                    if joined != previous:
                        incoming[successor] = joined
                        work.append(successor)
        _need(set(incoming) == set(graph), "unreachable non-renderer executable word")
        stores[name] = [discovered[pc] for pc in sorted(discovered)]
    _need(render_stack == {ENTRY_STACK - 96}, "unproved renderer entry stack")
    return stores, render_stack.pop()


def _trace_renderer(graph, start, stack, paddle, x, y, score):
    values = [None] * 32
    values[1] = stack
    values[3:7] = [paddle, x, y, score]
    memory, stack_stores = {}, {}
    fifo = bytearray()
    condition = None
    seen = set()
    pc = start
    while pc not in seen and len(seen) < RENDER_BUDGET:
        seen.add(pc)
        word, form, successors, call = graph[pc]
        _need(call is None, "renderer helper call")
        operation = word >> 26
        register = (word >> 21) & 31
        stored = values[register]
        address = _register_effect(word, form, values, memory)
        if operation in STORES:
            width = WIDTHS[operation]
            space = _store_space(address, width)
            if space == "FIFO":
                _need(stored is not None, "unknown FIFO value")
                fifo.append(stored & 0xff)
            else:
                _need(space == "stack", "unexpected renderer store")
                stack_stores[pc] = {"pc": pc, "width": width, "address": address, "space": space}
        elif operation in LOADS:
            _need(_span(address, WIDTHS[operation], RAM_STACK) and address in memory,
                  "renderer load outside its saved stack, possible completion polling")
        if form == "cmpli":
            compared = (word >> 16) & 31
            operand = values[compared]
            _need(operand is not None, "unknown renderer branch operand")
            target = word & 0xffff
            condition = (operand < target, operand > target, operand == target, False)
        if form in ("bc-bo4", "bc-bo12"):
            _need(condition is not None and ((word >> 16) & 31) < 4, "unbounded renderer branch")
            taken = condition[(word >> 16) & 31] == (form == "bc-bo12")
            pc = successors[0 if taken else 1]
        elif not successors:
            _need(form == "blr" and values[1] == stack, "renderer does not return with its stack restored")
            return bytes(fifo), len(seen), stack_stores, seen
        else:
            pc = successors[0]
    raise probe_game.ProbeError("renderer exceeds bounded static flow")


def _commands(fifo):
    commands = []
    cursor = 0
    while cursor < len(fifo) and len(commands) < 128:
        op = fifo[cursor]
        if op == 0x08:
            size = 6
        elif op == 0x10:
            _need(cursor + 5 <= len(fifo), "truncated XF command")
            size = 9 + 4 * int.from_bytes(fifo[cursor + 1:cursor + 3], "big")
            _need(size <= 53, "XF transfer word cap")
        elif op == 0x61:
            size = 5
        elif op == 0x80:
            size = 27
            _need(fifo[cursor + 1:cursor + 3] == b"\0\4", "quad vertex count")
        else:
            raise probe_game.ProbeError(f"unsupported FIFO opcode 0x{op:02x}")
        _need(cursor + size <= len(fifo), "truncated FIFO command")
        commands.append(fifo[cursor:cursor + size])
        cursor += size
    _need(cursor == len(fifo), "FIFO command count cap")
    return commands


def _quad(commands, paddle, x, y, score):
    rectangles = [(0, 0, 32, 12, 0), (0, 0, 32, 1, 56), (0, 11, 32, 12, 56),
                  (0, 1, 2, 11, 56), (30, 1, 32, 11, 56)]
    rectangles += [(left, 1, left + 2, 2, 149) for left in (4, 8, 12)[:score]]
    rectangles += [(2 * (paddle - 1), 10, 2 * (paddle + 2), 11, 205),
                   (2 * x, y, 2 * (x + 1), y + 1, 255)]
    draw = [index for index, command in enumerate(commands) if command[0] == 0x80]
    _need(len(draw) == len(rectangles) and draw == list(range(draw[0], draw[0] + len(draw))),
          "FIFO draw order or count")
    for index, (left, top, right, bottom, g) in zip(draw, rectangles):
        vertices = ((left, top), (right, top), (right, bottom), (left, bottom))
        expected = bytes(value for x, y in vertices for value in (x, y, g, g, g, 255))
        _need(commands[index][3:] == expected, "FIFO quad coverage, vertex order or palette")
    return commands[:draw[0]], commands[draw[-1] + 1:]


BP_SETUP = (
    (0x00, 0x10), (0x20, 0x156156), (0x21, 0x175161), (0x28, 0),
    (0x40, 0), (0x41, 8), (0x42, 0), (0x43, 0), (0x59, 0x02acab), (0xc0, 0x08fffa),
    (0xc1, 0x08ffd0), (0xf3, 0x3f0000), (0xf6, 0), (0xf7, 0),
)
BP_COPY = (
    (0x01, 0x666666), (0x02, 0x666666), (0x03, 0x666666), (0x04, 0x666666),
    (0x53, (22 << 18) | (21 << 12)), (0x54, 21), (0x4e, 256), (0x4f, 0xff00),
    (0x50, 0), (0x51, 0), (0x49, 0), (0x4a, (11 << 10) | 31),
    (0x4d, 2), (0x4b, 0x880), (0x52, 0x4000),
)
CP_SETUP = ((0x30, 0), (0x40, 0), (0x50, 0x2200), (0x60, 0), (0x70, 0x16000),
            (0x80, 0), (0x90, 0))
XF_SETUP = (
    (0, (0x3f800000, 0, 0, 0, 0, 0x3f800000, 0, 0, 0, 0, 0x3f800000, 0)),
    (0x1005, (0,)), (0x1008, (1,)), (0x1009, (1,)), (0x100e, (1,)),
    (0x1010, (1,)), (0x1018, (0,)), (0x1019, (0,)),
    (0x101a, (0x41800000, 0xc0c00000, 0x4b7fffff, 0x43b30000, 0x43ae0000, 0x4b7fffff)),
    (0x1020, (0x3d800000, 0xbf800000, 0xbe2aaaab, 0x3f800000, 0, 0, 1)), (0x103f, (0,)),
)


def _state_commands(before, after):
    cp = [struct.pack(">BBI", 8, index, value) for index, value in CP_SETUP]
    xf = [struct.pack(f">BHH{len(words)}I", 0x10, len(words) - 1, index, *words)
          for index, words in XF_SETUP]
    draw_state = [struct.pack(">BI", 0x61, (index << 24) | value) for index, value in BP_SETUP]
    copy = [struct.pack(">BI", 0x61, (index << 24) | value) for index, value in BP_COPY]
    _need(before == cp + xf + draw_state, "FIFO setup order or value")
    _need(after == copy, "FIFO display-copy order, destination or control words")


def _renderer_evidence(graph, start, stack, *, full):
    args = product(range(2, 14), range(1, 15), (2, 6, 10), range(4)) if full else (
        (8, 5, 6, score) for score in range(4))
    trace_digest = hashlib.sha256()
    maxima = {}
    samples = {}
    union, stores = set(), {}
    prefixes = None
    count = 0
    for paddle, x, y, score in args:
        fifo, retired, stack_stores, reached = _trace_renderer(graph, start, stack, paddle, x, y, score)
        commands = _commands(fifo)
        before, after = _quad(commands, paddle, x, y, score)
        if prefixes is None:
            _state_commands(before, after)
            prefixes = (before, after)
        else:
            _need((before, after) == prefixes, "variable FIFO setup or copy state")
        trace_digest.update(bytes((paddle, x, y, score)) + fifo)
        maxima[score] = max(maxima.get(score, 0), retired)
        if (paddle, x, y) == (8, 5, 6):
            samples[score] = {"score": score, "tuple": [paddle, x, y, score], "bytes_hex": fifo.hex(),
                              "store_count": len(fifo), "command_count": len(commands),
                              "width_bytes": 1}
        union.update(reached)
        for pc, store in stack_stores.items():
            _need(stores.get(pc, store) == store, "variable renderer stack store range")
            stores[pc] = store
        count += 1
    _need(union == set(graph), "unverified renderer instruction or score path")
    return {
        "address": FIFO, "width_bytes": 1, "max_stores_per_render": max(row["store_count"] for row in samples.values()),
        "max_commands_per_render": max(row["command_count"] for row in samples.values()), "vertex_bytes": 6,
        "store_order": "exact emitted 8-bit FIFO writes; big-endian command words",
        "case_count": count, "trace_digest_sha256": trace_digest.hexdigest(),
        "args_order_and_ranges": ["paddle 2..13", "ball x 1..14", "ball y 2,6,10", "score 0..3"],
        "trace_digest_input": "for each argument tuple in range order, four argument bytes then complete FIFO bytes",
        "all_score_templates": [samples[score] for score in range(4)],
        "max_retired_by_score": [maxima[score] for score in range(4)],
        "renderer_stack_stores": [stores[pc] for pc in sorted(stores)],
        "completion_poll_loads": 0,
    }


def verify_stream(elf, root=game_inputs.ROOT, *, full=True):
    parsed, layout, code, objects = _image(elf)
    graphs, forms = _control_flow(code)
    baseline = _read(BASELINE_ELF, root)
    _need(build_game_gx.identity(baseline)["sha256"] == build_game.FIXTURE_SHA256, "baseline ELF identity")
    _, _, old_code, _ = _image(baseline)
    stores, stack = _nonrenderer_stores(graphs, code)
    _need(_normalized_words(code) == _normalized_words(old_code),
          "non-renderer linked instruction changes")
    render = code["game_render"]
    fifo = _renderer_evidence(graphs["game_render"], render["address"], stack, full=full)
    baseline_report = _read(BASELINE_REPORT, root)
    report_id = build_game_gx.identity(baseline_report)
    _need((report_id["size_bytes"], report_id["sha256"]) == game_history.ARTIFACT_IDENTITIES[BASELINE_REPORT],
          "baseline timing report identity")
    timing = game_inputs.strict_json(baseline_report)["timing"]
    unchanged_update = timing["post_ready_sample_update"]["components_words"]["main_sample_path"]
    ticks_per_retired = timing["model"]["ticks_per_retired"]
    _need(unchanged_update == 78 and ticks_per_retired == 3, "baseline time proof identity")
    render_bound = max(fifo["max_retired_by_score"])
    sample_bound = unchanged_update + render_bound
    _need(sample_bound <= timing["post_ready_sample_update"]["limit_retired"], "field update retired bound")
    return parsed, {
        "schema": "gamecubicle.game-gx.static-report.v1",
        "elf": build_game_gx.identity(elf),
        "layout": layout,
        "functions": {name: {"address": function["address"], "word_count": len(function["words"]),
                              "forms": forms[name]} for name, function in sorted(code.items())},
        "objects": {name: {"address": row["value"], "size_bytes": row["size"]}
                    for name, row in sorted(objects.items())},
        "non_renderer_code": "exact baseline per-function words with linked targets normalized by symbol",
        "non_renderer_stores": stores,
        "fifo": fifo,
        "no_cpu_xfb_stores": True,
        "runtime_execution_performed": False,
        "hardware_accuracy_claim": False,
        "timing": {
            "ticks_per_retired": ticks_per_retired, "render_retired_bound": render_bound,
            "sample_retired_bound": sample_bound, "sample_model_ticks_bound": sample_bound * ticks_per_retired,
            "boot_model_ticks_bound": (len(code["_start"]["words"]) + 82 + render_bound) * ticks_per_retired,
            "model_ticks_from_poll_to_next_field": 741312 - 231660,
            "model_ticks_headroom": 741312 - 231660 - sample_bound * ticks_per_retired,
        },
    }


def _producer_receipt(elf, receipt, root):
    recipe = build_game_gx.check_source(root)
    expected = {
        "schema": "gamecubicle.game-gx.producer-receipt.v1",
        "archive_authentication": build_game.PINNED_AUTH_RECEIPT,
        "recipe": {"path": build_game_gx.RECIPE,
                   **build_game_gx.identity(_read(build_game_gx.RECIPE, root))},
        "toolchain": recipe["toolchain"],
        "elf": build_game_gx.identity(elf),
        "game_execution_performed": False,
    }
    _need(receipt == game_inputs.canonical_json(expected), "GX producer receipt or ELF identity")


def _dol_model(parsed):
    names = ("type", "file_offset", "address", "physical_address", "file_size",
             "memory_size", "flags", "alignment")
    segments = [{"index": index, **dict(zip(names, fields))}
                for index, fields in enumerate(parsed["programs"])]
    return {"entry": parsed["entry"], "segments": segments}


def _convert(elf, parsed, report, proof_dol=None):
    dol_model = _dol_model(parsed)
    dol, sections, bss = build_game_dol.build_dol(elf, dol_model)
    checked_dol = dol if proof_dol is None else proof_dol
    equivalence, mapping = build_game_dol._verify_load_equivalence(
        elf, dol_model, checked_dol, sections, bss)
    return dol, game_inputs.canonical_json({
        "schema": "gamecubicle.game-gx.dol-map.v1",
        "elf": report["elf"],
        "dol": build_game_gx.identity(dol),
        "entry": parsed["entry"],
        "sections": mapping,
        "symbols": report["objects"],
        "functions": report["functions"],
        "load_equivalence": equivalence,
    })


def _isolated_conversions(elf, parsed, report):
    with tempfile.TemporaryDirectory(prefix="gamecubicle-gx-dol-", dir=build_game._private_temp_root()) as scratch:
        root = Path(scratch)
        copies = []
        for run_name in ("first", "second"):
            run = root / run_name
            run.mkdir(mode=0o700)
            (run / "fixture.elf").write_bytes(elf)
            independently_read = _read("fixture.elf", run)
            layout = _image(independently_read)[0]
            _need(layout == parsed, "isolated ELF layout changed")
            dol, mapping = _convert(independently_read, layout, report)
            (run / "fixture.dol").write_bytes(dol)
            (run / "map.json").write_bytes(mapping)
            copies.append((_read("fixture.dol", run), _read("map.json", run)))
        _need(copies[0] == copies[1], "two isolated DOL/map derivations differ")
        return copies[0]


def freeze_candidate(directory):
    elf = probe_game._read_candidate(directory / build_game_gx.ELF_NAME)
    receipt = probe_game._read_candidate(directory / build_game_gx.RECEIPT_NAME, game_inputs.MAX_JSON_BYTES)
    _producer_receipt(elf, receipt, game_inputs.ROOT)
    parsed, report = verify_stream(elf)
    dol, mapping = _isolated_conversions(elf, parsed, report)
    report["producer_receipt"] = build_game_gx.identity(receipt)
    outputs = ((ELF_PATH, elf), (DOL_PATH, dol), (MAP_PATH, mapping),
               (RECEIPT_PATH, receipt), (REPORT_PATH, game_inputs.canonical_json(report)))
    created = []
    try:
        for path, data in outputs:
            game_inputs.write_new(path, data)
            created.append(game_inputs.ROOT / path)
    except BaseException:
        for path in created:
            path.unlink()
        raise
    return report


def check(root=game_inputs.ROOT):
    elf = _read(ELF_PATH, root)
    receipt = _read(RECEIPT_PATH, root)
    _producer_receipt(elf, receipt, root)
    parsed, report = verify_stream(elf, root)
    report["producer_receipt"] = build_game_gx.identity(receipt)
    actual_dol = _read(DOL_PATH, root)
    dol, mapping = _convert(elf, parsed, report, actual_dol)
    _need(actual_dol == dol, "exact GX DOL byte identity")
    _need(_read(MAP_PATH, root) == mapping, "exact GX DOL map")
    _need(_read(REPORT_PATH, root) == game_inputs.canonical_json(report), "exact GX static report")
    return report


class StreamControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.elf = _read(ELF_PATH)
        cls.parsed, cls.report = verify_stream(cls.elf, full=False)
        _, _, cls.code, _ = _image(cls.elf)

    def _change_word(self, function, predicate, alter, diagnostic):
        code = self.code[function]
        altered = bytearray(self.elf)
        index, word = next((index, word) for index, word in enumerate(code["words"]) if predicate(word))
        struct.pack_into(">I", altered, code["offset"] + index * 4, alter(word))
        with self.assertRaisesRegex(probe_game.ProbeError, diagnostic):
            verify_stream(bytes(altered), full=False)

    def test_non_byte_fifo_store_refused(self):
        self._change_word("game_render", lambda word: word >> 26 == 38,
                          lambda word: (44 << 26) | (word & 0x03ffffff), "FIFO ingress width")

    def test_unsupported_form(self):
        self._change_word("game_render", lambda word: word >> 26 == 38,
                          lambda _word: 0, "unsupported or reserved")

    def test_render_control_flow_bound(self):
        self._change_word("game_render", lambda word: word >> 26 == 16,
                          lambda word: word & 0xffff0000, "renderer control-flow cycle")

    def test_fifo_state_value_changed(self):
        destination = next(word for word in self.code["game_render"]["words"] if word >> 26 == 38)
        code = self.code["game_render"]
        initial_index = code["words"].index(destination)
        register = (destination >> 21) & 31
        load_value = next(word for word in reversed(code["words"][:initial_index])
                          if word >> 26 == 14 and ((word >> 21) & 31) == register)
        self._change_word("game_render", lambda word: word == load_value,
                          lambda word: word ^ 1, "unsupported FIFO opcode")

    def test_authorized_cpu_store_range(self):
        source = next(word for word in self.code["game_main"]["words"] if word >> 26 == 37 and
                      (word & 0xffff) == 0x1400)
        self._change_word("game_main", lambda word: word == source,
                          lambda word: (word & 0xffff0000) | 0x1000, "CPU originated XFB store")

    def test_wrong_copy_destination_or_order(self):
        fifo = bytes.fromhex(self.report["fifo"]["all_score_templates"][0]["bytes_hex"])
        commands = _commands(fifo)
        before, after = _quad(commands, 8, 5, 6, 0)
        misplaced = after[:-2] + [after[-1], after[-2]]
        for wrong in (misplaced, after[:-2] + [bytes.fromhex("614b000881"), after[-1]]):
            with self.assertRaisesRegex(probe_game.ProbeError, "FIFO display-copy order, destination"):
                _state_commands(before, wrong)

    def test_non_equivalent_dol(self):
        dol = bytearray(_read(DOL_PATH))
        dol[build_game_dol.DOL_HEADER_SIZE] ^= 1
        with self.assertRaisesRegex(build_game_dol.Refusal, "DOL_LOAD_BYTES"):
            _convert(self.elf, self.parsed, self.report, dol)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--freeze-candidate", type=Path)
    mode.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        if args.self_test:
            unittest.main(argv=[__file__, "-v"])
        else:
            report = freeze_candidate(args.freeze_candidate) if args.freeze_candidate else check()
            print(f"GAME_GX_STATIC_PASS elf_sha256={report['elf']['sha256']} "
                  f"cases={report['fifo']['case_count']} max_fifo={report['fifo']['max_stores_per_render']} "
                  f"render_retired={report['timing']['render_retired_bound']}")
    except (ValueError, OSError, build_game_dol.Refusal) as exc:
        parser.exit(1, f"GAME_GX_STATIC_REFUSED: {exc}\n")
