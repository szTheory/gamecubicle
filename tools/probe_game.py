#!/usr/bin/env python3
"""Bounded static analysis for the original GameCubicle replay candidate."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import game_history
import game_inputs
import game_reference
import probe_ai
import probe_irq


ROOT = Path(__file__).absolute().parent.parent
ELF_LIMIT = 1024 * 1024
CONTRACT_PATH = "fixtures/game-oracle/contract.json"
GAME_SOURCE = "fixtures/game-probe/guest.c"
START_SOURCE = "fixtures/game-probe/start.s"
LINK_SOURCE = "fixtures/game-probe/link.ld"
RULE_PATH = "fixtures/game-probe/form-rule.json"
REPORT_PATH = "fixtures/game-probe/probe-report.json"
CANDIDATE_PATH = "fixtures/game-probe/probe.elf"
FREEZE_PATH = "fixtures/game-oracle/freeze.json"
ENTRY = 0x80003100
TEXT_START = 0x80003800
TEXT_LIMIT = 0x8000B000
RAM_START = 0x80011000
RAM_PHYSICAL = 0x00011000
RAM_SIZE = 0x528
FUNCTION_NAMES = ("_start", "game_main", "game_render", "game_tone")
OBJECT_SIZES = {"__game_xfb": 768, "__game_pcm": 32, "__game_mailbox": 40}
SECTION_NAMES = ("", ".game.start", ".game.text", ".game.ram", ".symtab", ".shstrtab", ".strtab")
IDENT = bytes.fromhex("7f454c46010201000000000000000000")
PREFIX_WORDS = (
    (15 << 26) | (3 << 21) | 0xCC00,       # lis r3,0xcc00
    (14 << 26) | (4 << 21) | 1,            # li r4,1
    (44 << 26) | (4 << 21) | (3 << 16) | 0x5030,  # sth r4,0x5030(r3)
    (14 << 26) | (4 << 21) | 0x1400,       # li r4,0x1400
    (44 << 26) | (4 << 21) | (3 << 16) | 0x5032,
    (14 << 26) | (4 << 21) | 0x8001,       # li r4,0x8001
    (44 << 26) | (4 << 21) | (3 << 16) | 0x5036,
)
SOURCE_PATHS = (
    GAME_SOURCE, START_SOURCE, LINK_SOURCE,
    "tools/probe_game.py", "tools/build_game.py", "tools/build_surface.py",
    "tools/probe_ai.py", "tools/probe_irq.py", "tools/game_inputs.py",
    "tools/game_reference.py", "src/machine.c", "src/vi.h",
    "tools/si_reference.py",
    "include/gamecubicle/gamecubicle.h", "fixtures/game-oracle/contract.json",
    "fixtures/game-oracle/tape.json", "fixtures/game-oracle/oracle.json", FREEZE_PATH,
)
SOURCE_CAP = 256 * 1024
FORM_RULE_SCHEMA = "gamecubicle.game-probe.form-rule.v1"
REPORT_SCHEMA = "gamecubicle.game-probe.report.v1"
BUILD_EVIDENCE_SCHEMA = "gamecubicle.game-probe.build-evidence.v1"


class ProbeError(ValueError):
    """Stable refusal for malformed or unsupported candidate bytes."""


def _need(ok, reason):
    if not ok:
        raise ProbeError(reason)


def _align(value, alignment):
    return (value + alignment - 1) & -alignment


def _cstring(table, offset, reason):
    _need(type(offset) is int and 0 <= offset < len(table), reason)
    end = table.find(b"\0", offset)
    _need(end >= 0, reason)
    try:
        return table[offset:end].decode("ascii", "strict")
    except UnicodeError as exc:
        raise ProbeError(reason) from exc


def _file_range(size, offset, length, reason):
    _need(type(offset) is int and type(length) is int and offset >= 0 and length >= 0 and
          offset <= size and length <= size - offset, reason)


def _decode_header(data):
    _need(type(data) is bytes and 52 <= len(data) <= ELF_LIMIT, "ELF size")
    _need(data[:16] == IDENT, "ELF identity")
    try:
        values = struct.unpack_from(">HHIIIIIHHHHHH", data, 16)
    except struct.error as exc:
        raise ProbeError("ELF header bounds") from exc
    kind, machine, version, entry, phoff, shoff, flags, ehsize, phentsize, phnum, shentsize, shnum, shstrndx = values
    _need(kind == 2 and machine == 20 and version == 1 and flags == 0, "ELF type, machine or flags")
    _need(ehsize == 52 and phentsize == 32 and shentsize == 40, "ELF table entry size")
    _need(0 < phnum <= 16 and 0 < shnum <= 64 and shstrndx < shnum, "ELF table count")
    _file_range(len(data), phoff, phnum * phentsize, "ELF program table bounds")
    _file_range(len(data), shoff, shnum * shentsize, "ELF section table bounds")
    _need(phoff >= ehsize and shoff >= ehsize and not (phoff < shoff + shnum * shentsize and
          shoff < phoff + phnum * phentsize), "ELF table overlap")
    try:
        programs = [struct.unpack_from(">8I", data, phoff + index * phentsize) for index in range(phnum)]
        sections = [struct.unpack_from(">10I", data, shoff + index * shentsize) for index in range(shnum)]
    except struct.error as exc:
        raise ProbeError("ELF table bounds") from exc
    _need(sections[0] == (0,) * 10, "ELF null section")
    _need(shstrndx == 5 and len(SECTION_NAMES) == shnum, "ELF section inventory")
    shstr = sections[shstrndx]
    _need(shstr[1] == 3 and shstr[2] == 0 and shstr[8] == 1, "ELF section-name table")
    _file_range(len(data), shstr[4], shstr[5], "ELF section-name bounds")
    names_data = data[shstr[4]:shstr[4] + shstr[5]]
    named = {}
    for index, row in enumerate(sections):
        name = _cstring(names_data, row[0], "ELF section name")
        _need(name not in named, "duplicate ELF section name")
        named[name] = (index, row)
        kind_ = row[1]
        if kind_ != 8:
            _file_range(len(data), row[4], row[5], "ELF section bounds")
        else:
            _need(row[4] <= len(data), "ELF NOBITS offset")
    _need(set(named) == set(SECTION_NAMES), "unexpected ELF section or relocation")
    expected_types = {"": 0, ".game.start": 1, ".game.text": 1, ".game.ram": 8,
                      ".symtab": 2, ".strtab": 3, ".shstrtab": 3}
    _need(all(named[name][1][1] == section_type for name, section_type in expected_types.items()),
          "unexpected ELF section or relocation")
    _need(all(program[0] == 1 for program in programs), "unexpected ELF program segment")
    return {"entry": entry, "programs": programs, "sections": sections, "named": named,
            "shstr": names_data, "phoff": phoff, "shoff": shoff}


def _read_symbols(data, parsed):
    named = parsed["named"]
    sym_index, sym = named[".symtab"]
    str_index, strings_row = named[".strtab"]
    strings = data[strings_row[4]:strings_row[4] + strings_row[5]]
    _need(sym[1] == 2 and sym[2] == 0 and sym[6] == str_index and sym[8] == 4 and
          sym[9] == 16 and sym[5] % 16 == 0 and sym[7] <= sym[5] // 16, "ELF symbol table")
    raw = data[sym[4]:sym[4] + sym[5]]
    _need(len(raw) >= 16 and raw[:16] == bytes(16), "ELF null symbol")
    symbols = []
    for index in range(1, len(raw) // 16):
        try:
            name_offset, value, size, info, other, section = struct.unpack_from(">IIIBBH", raw, index * 16)
        except struct.error as exc:
            raise ProbeError("ELF symbol table bounds") from exc
        name = _cstring(strings, name_offset, "ELF symbol name")
        symbols.append({"name": name, "value": value, "size": size, "info": info,
                        "other": other, "section": section, "index": index})
    return sym, symbols


def _contract_values(contract):
    try:
        game_reference._validate_contract(contract)
    except game_reference.ReferenceError as exc:
        raise ProbeError("game contract: " + str(exc)) from exc
    xfb = contract["xfb"]
    audio = contract["audio"]
    mailbox = contract["mailbox"]
    _need(xfb["physical_address"] == RAM_PHYSICAL and xfb["width"] * xfb["height"] * 2 == 768 and
          audio["pcm_physical_address"] == RAM_PHYSICAL + 0x400 and mailbox["virtual_address"] == 0x80011500,
          "game contract RAM layout")
    return contract


def _validate_guest_source(source=None, contract=None):
    """Check the authored input and YUYV mappings against the frozen source contract."""
    if source is None:
        source = _source_bytes(GAME_SOURCE)
    if contract is None:
        contract = game_inputs.strict_json(_source_bytes(CONTRACT_PATH), max_bytes=64 * 1024)
    _contract_values(contract)
    try:
        text = source.decode("ascii", "strict")
    except UnicodeError as exc:
        raise ProbeError("game source encoding") from exc
    _need("??" not in text, "game source trigraph sequence")
    phase_two_text = re.sub(r"\\(?:\r\n|\n|\r)", "", text)
    _need(re.search(r"\b(?:asm|__asm(?:__)?)\b", phase_two_text) is None,
          "game source inline assembly")
    _need("##" not in phase_two_text and "%:%:" not in phase_two_text,
          "game source token-pasted assembly guard")
    limits = _source_limits(source)
    board = contract["board"]
    xfb = contract["xfb"]
    axis = contract["game"]["axis"]
    columns = xfb["width"] // board["cell_pixels"]
    _need(xfb["width"] % board["cell_pixels"] == 0 and columns == board["columns"],
          "game source XFB cell width")
    expected_limits = {
        "GAME_SAMPLE_LIMIT": contract["time"]["samples"],
        "GAME_PCM_WORDS": contract["audio"]["block_frames"],
        "GAME_RENDER_WORDS": columns * xfb["height"],
        "GAME_EDGE_WORDS": columns,
        "GAME_SIDE_ROWS": xfb["height"] - 2,
        "GAME_FIELD_UPDATE_RETIRED_LIMIT": 3000,
    }
    _need(all(limits[name] == value for name, value in expected_limits.items()),
          "game source bounded layout limits")
    shift = axis["shift"]
    wire_shift = 8 + shift  # standard-pad mode 3 stores stick X in input-high byte 2
    axis_mask = (1 << shift) - 1
    _need(axis["offset"] == 128 and
          f"paddle_x = (high >> {wire_shift}) & 0x{axis_mask:02x}u;" in text,
          "game source SI stick-X mapping")
    _need("const u32 high = SI[1];" in text and "const u32 low = SI[2];" in text and
          text.index("const u32 high = SI[1];") < text.index("const u32 low = SI[2];") <
          text.index("SI[SI_SISR] = 0x80000000u;"), "game source paired SI read order")
    _need("volatile u32 a_byte = high >> 24;" in text and "(a_byte & 1u) != 0u" in text,
          "game source SI A-button mapping")
    luma = xfb["luma"]
    chroma = xfb["chroma"]
    packed = {name: "0x%08xu" % ((value << 24) | (chroma << 16) | (value << 8) | chroma)
              for name, value in luma.items()}
    for name, literal in packed.items():
        _need(literal in text, "game source YUYV %s packing" % name)
    _need("volatile u32 *words = (volatile u32 *)__game_xfb;" in text and
          "volatile u32 *side = words + GAME_EDGE_WORDS;" in text and
          "side[GAME_EDGE_WORDS - 1u]" in text, "game source two-pixel cell mapping")
    _need(xfb["score_y"] == 1 and board["paddle_row"] == 10 and board["paddle_half_width"] == 1,
          "game source score or paddle row mapping")
    score_pointer = "volatile u32 *score_row = words + GAME_EDGE_WORDS;"
    paddle_pointer = "volatile u32 * volatile paddle = words + 10u * GAME_EDGE_WORDS + paddle_x;"
    ball_pointer = "volatile u32 * volatile ball = words + ball_y * GAME_EDGE_WORDS + ball_x;"
    _need(score_pointer in text and paddle_pointer in text and ball_pointer in text,
          "game source board-cell address mapping")
    for score, column in enumerate(xfb["score_x"], 1):
        _need(f"if (score > {score - 1}u) score_row[{column}] = {packed['score']};" in text,
              "game source score position")
    paint_tokens = ("*output++ = %s;" % packed["background"],
                    "*row++ = %s;" % packed["wall"],
                    "score_row[2] = %s;" % packed["score"],
                    "paddle[0] = %s;" % packed["paddle"],
                    "*ball = %s;" % packed["ball"])
    positions = [text.find(token) for token in paint_tokens]
    _need(all(position >= 0 for position in positions) and positions == sorted(positions),
          "game source XFB paint order")


def _validate_segments(data, parsed, sections):
    programs = parsed["programs"]
    _need(len(programs) == 3, "program segment inventory")
    start = sections[".game.start"]
    text = sections[".game.text"]
    ram = sections[".game.ram"]
    expected = (
        (1, start[4], ENTRY, ENTRY, start[5], start[5], 5, 4),
        (1, text[4], TEXT_START, TEXT_START, text[5], text[5], 5, 4),
        (1, ram[4], RAM_START, RAM_START, 0, RAM_SIZE, 6, ram[8]),
    )
    _need(tuple(programs) == expected,
          "program segment mapping observed=%r expected=%r" % (programs, expected))
    _need(probe_irq.loader_compatible([list(row) for row in programs]), "loader alignment")
    ranges = []
    for ptype, offset, address, physical, filesz, memsz, flags, alignment in programs:
        _need(ptype == 1 and physical == address and filesz <= memsz and alignment in (4, 32),
              "program segment fields")
        _file_range(len(data), offset, filesz, "program segment file bounds")
        _need(memsz and address >= 0x80000000 and address + memsz <= 0x81800000,
              "program segment RAM range")
        ranges.append((address, address + memsz))
    ranges.sort()
    _need(all(left[1] <= right[0] for left, right in zip(ranges, ranges[1:])), "program segment overlap")
    _need(all(not (lo < 0x80010000 and hi > 0x8000F000) for lo, hi in ranges), "program segment uses stack")
    _need(start[3] == ENTRY and 0 < start[5] <= TEXT_START - ENTRY and start[5] % 4 == 0,
          "startup section bounds")
    _need(text[3] == TEXT_START and 0 < text[5] and text[5] % 4 == 0 and
          text[3] + text[5] <= TEXT_LIMIT, "game text bounds")
    _need(ram[1] == 8 and ram[2] == 3 and ram[3] == RAM_START and ram[5] == RAM_SIZE and
          ram[6:10] == (0, 0, 32, 0), "game RAM section")
    _need(start[1:3] == (1, 6) and start[6:10] == (0, 0, 4, 0) and
          text[1:3] == (1, 6) and text[6:10] == (0, 0, 4, 0),
          "executable section flags observed=%r/%r" % (start, text))
    for name in (".game.start", ".game.text"):
        row = sections[name]
        program = expected[0] if name == ".game.start" else expected[1]
        _need(row[4] == program[1] and row[5] == program[4], "executable byte coverage")
    return {"start": [ENTRY, ENTRY + start[5]], "text": [TEXT_START, TEXT_START + text[5]],
            "ram": [RAM_START, RAM_START + RAM_SIZE], "segments": [list(row) for row in programs]}


def _validate_objects(symbols, sections):
    functions = {}
    objects = {}
    for symbol in symbols:
        kind = symbol["info"] & 15
        binding = symbol["info"] >> 4
        if symbol["section"] == 0 and binding != 0:
            _need(False, "undefined helper")
        if kind == 2:
            _need(binding == 1 and symbol["name"] not in functions and symbol["section"] < len(sections),
                  "function symbol")
            functions[symbol["name"]] = symbol
        elif kind == 1:
            _need(binding == 1 and symbol["name"] not in objects, "object symbol")
            objects[symbol["name"]] = symbol
        elif kind not in (0, 3, 4):
            _need(False, "unexpected ELF symbol type")
        _need(symbol["other"] == 0, "ELF symbol visibility")
        if binding == 0 and kind == 2:
            _need(False, "local function symbol")
    _need(set(functions) == set(FUNCTION_NAMES), "function inventory")
    _need(set(objects) == set(OBJECT_SIZES), "game data symbol inventory")
    expected = {
        "__game_xfb": (RAM_START, 768),
        "__game_pcm": (RAM_START + 0x400, 32),
        "__game_mailbox": (RAM_START + 0x500, 40),
    }
    ram_section = sections[".game.ram"][0]
    for name, (address, size) in expected.items():
        item = objects[name]
        _need((item["value"], item["size"], item["section"]) == (address, size, ram_section),
              "game data symbol " + name)
    return functions, objects


def _classify(word, address):
    name = probe_ai.existing(word)
    if name:
        return name
    if (word & 0xFC0007FF) in (0x7C0004AC, 0x7C0006AC):
        raise ProbeError(f"reserved barrier bits at {address:08x}")
    try:
        novel = probe_ai.novel(word)
    except ValueError as exc:
        raise ProbeError(f"unsupported or reserved instruction {word:08x} at {address:08x}") from exc
    raise ProbeError(f"novel instruction form {novel} word={word:08x} at {address:08x}")


def _branch_target(word, address):
    op = word >> 26
    if op == 18:
        displacement = word & 0x03FFFFFC
        if displacement & 0x02000000:
            displacement -= 0x04000000
        absolute = bool(word & 2)
        link = bool(word & 1)
    elif op == 16:
        displacement = word & 0x0000FFFC
        if displacement & 0x00008000:
            displacement -= 0x00010000
        absolute = bool(word & 2)
        link = bool(word & 1)
    else:
        return None
    _need(not absolute, f"absolute branch at {address:08x}")
    return {"target": (address + displacement) & 0xFFFFFFFF, "link": link}


def analyze_candidate(data, contract=None):
    """Parse a static candidate as bounded data and reject every unexplained form or byte."""
    contract = _contract_values(contract if contract is not None else
                                game_inputs.strict_json(game_inputs.read_regular(CONTRACT_PATH, 64 * 1024),
                                                        max_bytes=64 * 1024))
    _validate_guest_source(contract=contract)
    parsed = _decode_header(data)
    try:
        irq_view = probe_irq.parse_elf(data)
    except (KeyError, IndexError, struct.error, ValueError, OverflowError) as exc:
        raise ProbeError("ELF parser refusal: " + str(exc)) from exc
    named = {name: row for name, (_index, row) in parsed["named"].items()}
    layout = _validate_segments(data, parsed, named)
    symtab, symbols = _read_symbols(data, parsed)
    functions, objects = _validate_objects(symbols, parsed["named"])

    code_sections = {
        ".game.start": data[named[".game.start"][4]:named[".game.start"][4] + named[".game.start"][5]],
        ".game.text": data[named[".game.text"][4]:named[".game.text"][4] + named[".game.text"][5]],
    }
    starts = {".game.start": ENTRY, ".game.text": TEXT_START}
    words_by_section = {}
    for name, raw in code_sections.items():
        _need(len(raw) % 4 == 0, "executable section word alignment")
        words_by_section[name] = list(struct.unpack(">%dI" % (len(raw) // 4), raw))
    _need(irq_view["sections"] == [(name, words_by_section[name]) for name in (".game.start", ".game.text")],
          "executable section inventory")
    _need(parsed["entry"] == ENTRY and irq_view["type"] == 2 and not irq_view["undefined"],
          "ELF entry or undefined helper")

    extents = {}
    for name in FUNCTION_NAMES:
        symbol = functions[name]
        section_name = ".game.start" if name == "_start" else ".game.text"
        section_index = parsed["named"][section_name][0]
        _need(symbol["section"] == section_index and symbol["size"] > 0 and
              symbol["value"] % 4 == 0 and symbol["size"] % 4 == 0, "function extent " + name)
        section_start = starts[section_name]
        section_end = section_start + len(code_sections[section_name])
        _need(section_start <= symbol["value"] < section_end and
              symbol["size"] <= section_end - symbol["value"], "function extent " + name)
        extents[name] = [symbol["value"], symbol["value"] + symbol["size"]]
    _need(extents["_start"][0] == ENTRY, "entry function")

    pads = []
    for section_name in (".game.start", ".game.text"):
        section_start = starts[section_name]
        section_end = section_start + len(code_sections[section_name])
        spans = sorted((extents[name][0], extents[name][1], name)
                       for name in FUNCTION_NAMES if
                       (".game.start" if name == "_start" else ".game.text") == section_name)
        cursor = section_start
        for lo, hi, function in spans:
            _need(lo >= cursor, "overlapping function extents")
            gap = lo - cursor
            _need(gap % 4 == 0 and gap <= 12, "unattributed executable extent")
            for address in range(cursor, lo, 4):
                word = struct.unpack_from(">I", data, named[section_name][4] + address - section_start)[0]
                _need(word == 0x60000000, "unrecognized executable padding")
                pads.append({"section": section_name, "address": address, "word": word})
            cursor = hi
            if function == "_start":
                _need(lo == ENTRY, "startup function address")
        gap = section_end - cursor
        _need(gap % 4 == 0 and gap <= 12, "unattributed executable extent")
        for address in range(cursor, section_end, 4):
            word = struct.unpack_from(">I", data, named[section_name][4] + address - section_start)[0]
            _need(word == 0x60000000, "unrecognized executable padding")
            pads.append({"section": section_name, "address": address, "word": word})

    startup_words = words_by_section[".game.start"]
    _need(tuple(startup_words[:len(PREFIX_WORDS)]) == PREFIX_WORDS, "DMA startup prefix")
    _need(len(startup_words) == 11 and startup_words[7] == _dform(15, 1, 0, 0x8001) and
          startup_words[8] == _dform(14, 1, 1, 0xFFF0), "startup stack and extent")
    call_pc = ENTRY + 9 * 4
    _need(startup_words[9] == (0x48000001 | ((extents["game_main"][0] - call_pc) & 0x03FFFFFC)),
          "startup game_main call")
    _need(startup_words[10] == 0x48000000, "startup return park")

    all_counts = {}
    function_reports = {}
    for function_name, (lo, hi) in extents.items():
        section_name = ".game.start" if function_name == "_start" else ".game.text"
        counts = {}
        call_targets = []
        for address in range(lo, hi, 4):
            word = struct.unpack_from(">I", data, named[section_name][4] + address - starts[section_name])[0]
            try:
                form = _classify(word, address)
            except ProbeError as exc:
                section_words = words_by_section[section_name]
                word_index = (address - starts[section_name]) // 4
                context = section_words[max(0, word_index - 20):min(len(section_words), word_index + 13)]
                raise ProbeError(f"{exc}; nearby={[f'{item:08x}' for item in context]}") from exc
            counts[form] = counts.get(form, 0) + 1
            target = _branch_target(word, address)
            if target is not None:
                if target["link"]:
                    _need(target["target"] in {value[0] for value in extents.values()},
                          f"unresolved call target at {address:08x}")
                    call_targets.append(target["target"])
                else:
                    _need(lo <= target["target"] < hi and target["target"] % 4 == 0,
                          f"branch leaves function {function_name}")
        for form, count in counts.items():
            all_counts[form] = all_counts.get(form, 0) + count
        function_reports[function_name] = {
            "source": START_SOURCE if function_name == "_start" else GAME_SOURCE,
            "section": section_name,
            "address": lo,
            "end": hi,
            "words": (hi - lo) // 4,
            "forms": dict(sorted(counts.items())),
            "call_targets": sorted(call_targets),
        }
    _need(function_reports["_start"]["call_targets"] == [extents["game_main"][0]],
          "startup call graph")
    _need(not function_reports["game_render"]["call_targets"], "render function call graph")
    _need(not function_reports["game_tone"]["call_targets"], "tone function call graph")

    return {
        "schema": "gamecubicle.game-probe.analysis.v1",
        "candidate": {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()},
        "elf": {"class": 1, "encoding": 2, "type": 2, "machine": 20, "entry": parsed["entry"],
                "program_header_count": len(parsed["programs"]), "section_count": len(parsed["sections"])},
        "layout": layout,
        "functions": function_reports,
        "objects": {name: {"address": symbol["value"], "size_bytes": symbol["size"],
                           "section": ".game.ram"} for name, symbol in sorted(objects.items())},
        "startup_prefix": {"address": ENTRY, "words": list(PREFIX_WORDS)},
        "executable": {"word_count": sum(item["words"] for item in function_reports.values()),
                       "padding": pads, "forms": dict(sorted(all_counts.items())),
                       "novel_forms": [], "unsupported_words": 0},
        "source_map": {".game.start": START_SOURCE, ".game.text": GAME_SOURCE, ".game.ram": GAME_SOURCE},
    }


def _dform(op, rt, ra, immediate):
    return (op << 26) | (rt << 21) | (ra << 16) | (immediate & 0xFFFF)


def _branch(address, target, link=False):
    return 0x48000000 | ((target - address) & 0x03FFFFFC) | int(link)


def _test_elf(*, text_words=None, missing_tone=False, undefined_helper=False, shrink_render=False,
              start_alignment=4):
    start_words = list(PREFIX_WORDS) + [_dform(15, 1, 0, 0x8001), _dform(14, 1, 1, 0xFFF0),
                                        _branch(ENTRY + 36, TEXT_START, True), 0x48000000]
    if text_words is None:
        main = [_branch(TEXT_START, TEXT_START + 12, True),
                _branch(TEXT_START + 4, TEXT_START + 20, True),
                _branch(TEXT_START + 8, TEXT_START + 8)]
        render = [_dform(14, 3, 3, 1), 0x4E800020]
        tone = [_dform(14, 3, 3, 1), 0x4E800020]
    else:
        _need(text_words >= 6, "test ELF text word count")
        main = [0x48000000]
        render_len = text_words - len(main) - 2
        render = [0x60000000] * (render_len - 1) + [0x4E800020]
        tone = [_dform(14, 3, 3, 1), 0x4E800020]
    text_words_all = main + render + tone
    start = b"".join(word.to_bytes(4, "big") for word in start_words)
    text = b"".join(word.to_bytes(4, "big") for word in text_words_all)
    start_offset = 0x100
    text_offset = _align(start_offset + len(start), start_alignment)
    sym_offset = _align(text_offset + len(text), 4)

    names = bytearray(b"\0")
    name_offsets = {}
    for value in ("_start", "game_main", "game_render", "game_tone", *OBJECT_SIZES, "guest.c", "memcpy"):
        name_offsets[value] = len(names)
        names.extend(value.encode("ascii") + b"\0")
    symbols = [bytes(16)]
    for section_index, address in ((1, ENTRY), (2, TEXT_START), (3, RAM_START)):
        symbols.append(struct.pack(">IIIBBH", 0, address, 0, 3, 0, section_index))
    symbols.append(struct.pack(">IIIBBH", name_offsets["guest.c"], 0, 0, 4, 0, 0xFFF1))
    starts = {"_start": (ENTRY, len(start_words) * 4, 1),
              "game_main": (TEXT_START, len(main) * 4, 2),
              "game_render": (TEXT_START + len(main) * 4, len(render) * 4 - (4 if shrink_render else 0), 2),
              "game_tone": (TEXT_START + (len(main) + len(render)) * 4, len(tone) * 4, 2)}
    for function in FUNCTION_NAMES:
        if function == "game_tone" and missing_tone:
            continue
        address, size, section_index = starts[function]
        symbols.append(struct.pack(">IIIBBH", name_offsets[function], address, size, 0x12, 0, section_index))
    for name, (address, size) in (("__game_xfb", (RAM_START, 768)),
                                  ("__game_pcm", (RAM_START + 0x400, 32)),
                                  ("__game_mailbox", (RAM_START + 0x500, 40))):
        symbols.append(struct.pack(">IIIBBH", name_offsets[name], address, size, 0x11, 0, 3))
    if undefined_helper:
        symbols.append(struct.pack(">IIIBBH", name_offsets["memcpy"], 0, 0, 0x12, 0, 0))
    symtab = b"".join(symbols)
    str_offset = sym_offset + len(symtab)
    strtab = bytes(names)
    section_names = bytearray(b"\0")
    section_name_offsets = {}
    for value in SECTION_NAMES[1:]:
        section_name_offsets[value] = len(section_names)
        section_names.extend(value.encode("ascii") + b"\0")
    shstr_offset = str_offset + len(strtab)
    shstr = bytes(section_names)
    shoff = _align(shstr_offset + len(shstr), 4)
    section_rows = [
        (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        (section_name_offsets[".game.start"], 1, 6, ENTRY, start_offset, len(start), 0, 0, 4, 0),
        (section_name_offsets[".game.text"], 1, 6, TEXT_START, text_offset, len(text), 0, 0, 4, 0),
        (section_name_offsets[".game.ram"], 8, 3, RAM_START, 0, RAM_SIZE, 0, 0, 32, 0),
        (section_name_offsets[".symtab"], 2, 0, 0, sym_offset, len(symtab), 6, 5, 4, 16),
        (section_name_offsets[".shstrtab"], 3, 0, 0, shstr_offset, len(shstr), 0, 0, 1, 0),
        (section_name_offsets[".strtab"], 3, 0, 0, str_offset, len(strtab), 0, 0, 1, 0),
    ]
    header = IDENT + struct.pack(">HHIIIIIHHHHHH", 2, 20, 1, ENTRY, 52, shoff, 0,
                                 52, 32, 3, 40, len(section_rows), 5)
    header = header.ljust(52, b"\0")
    programs = [
        (1, start_offset, ENTRY, ENTRY, len(start), len(start), 5, 4),
        (1, text_offset, TEXT_START, TEXT_START, len(text), len(text), 5, 4),
        (1, 0, RAM_START, RAM_START, 0, RAM_SIZE, 6, 32),
    ]
    output = bytearray(header + b"".join(struct.pack(">8I", *row) for row in programs))
    output.extend(bytes(start_offset - len(output)))
    output.extend(start)
    output.extend(bytes(text_offset - len(output)))
    output.extend(text)
    output.extend(bytes(sym_offset - len(output)))
    output.extend(symtab)
    output.extend(strtab)
    output.extend(shstr)
    output.extend(bytes(shoff - len(output)))
    output.extend(b"".join(struct.pack(">10I", *row) for row in section_rows))
    return bytes(output), {"text_offset": text_offset, "text_size": len(text), "sym_offset": sym_offset,
                           "shoff": shoff, "text_words": len(text_words_all)}


def _expect_failure(label, action, marker):
    try:
        action()
    except ProbeError as exc:
        _need(marker in str(exc), f"self-test {label}: wrong refusal: {exc}")
        return
    except Exception as exc:
        raise ProbeError(f"self-test {label}: unexpected error type {type(exc).__name__}") from exc
    raise ProbeError(f"self-test {label}: mutation was accepted")


def self_test():
    positive, _ = _test_elf()
    small = analyze_candidate(positive)
    _need(small["executable"]["novel_forms"] == [] and small["executable"]["unsupported_words"] == 0,
          "self-test positive classification")
    boundary, _ = _test_elf(text_words=(TEXT_LIMIT - TEXT_START) // 4)
    edge = analyze_candidate(boundary)
    _need(edge["layout"]["text"][1] == TEXT_LIMIT, "self-test exact text boundary")
    over, _ = _test_elf(text_words=(TEXT_LIMIT - TEXT_START) // 4 + 1)
    _expect_failure("one-over-text-boundary", lambda: analyze_candidate(over), "game text bounds")

    raw, places = _test_elf()
    bad = bytearray(raw)
    struct.pack_into(">I", bad, 28, 0xFFFFFFF0)
    _expect_failure("header-table-bounds", lambda: analyze_candidate(bytes(bad)), "ELF program table bounds")

    bad_relocation = bytearray(raw)
    section_table = struct.unpack_from(">I", bad_relocation, 32)[0]
    struct.pack_into(">I", bad_relocation, section_table + 4 * 40 + 4, 9)
    _expect_failure("unexpected-relocation", lambda: analyze_candidate(bytes(bad_relocation)),
                    "unexpected ELF section or relocation")

    bad_word = bytearray(raw)
    bad_word[places["text_offset"]:places["text_offset"] + 4] = (0xFFFFFFFF).to_bytes(4, "big")
    _expect_failure("unsupported-word", lambda: analyze_candidate(bytes(bad_word)), "unsupported or reserved instruction")
    extra_form = bytearray(raw)
    extra_form[places["text_offset"]:places["text_offset"] + 4] = (0x4C00012C).to_bytes(4, "big")
    _expect_failure("valid-one-extra-form", lambda: analyze_candidate(bytes(extra_form)),
                    "novel instruction form isync")
    reserved_word = (31 << 26) | (4 << 21) | (3 << 11) | (55 << 1)
    bad_reserved = bytearray(raw)
    bad_reserved[places["text_offset"]:places["text_offset"] + 4] = reserved_word.to_bytes(4, "big")
    _expect_failure("reserved-operand", lambda: analyze_candidate(bytes(bad_reserved)),
                    "unsupported or reserved instruction")
    _expect_failure("undefined-helper", lambda: analyze_candidate(_test_elf(undefined_helper=True)[0]),
                    "undefined helper")
    _expect_failure("missing-role", lambda: analyze_candidate(_test_elf(missing_tone=True)[0]),
                    "function inventory")
    _expect_failure("unattributed-word", lambda: analyze_candidate(_test_elf(shrink_render=True)[0]),
                    "unrecognized executable padding")
    guest_source = _source_bytes(GAME_SOURCE)
    wrong_axis = guest_source.replace(b"paddle_x = (high >> 12) & 0x0fu;",
                                      b"paddle_x = high >> 12;", 1)
    _expect_failure("SI-axis-source-mapping", lambda: _validate_guest_source(wrong_axis),
                    "game source SI stick-X mapping")
    wrong_cell = guest_source.replace(b"0x90809080u", b"0x9080u")
    _expect_failure("YUYV-cell-source-mapping", lambda: _validate_guest_source(wrong_cell),
                    "game source YUYV score packing")
    inline_assembly = guest_source + b'\nvoid injected(void) { __asm__("nop"); }\n'
    _expect_failure("inline-assembly-source", lambda: _validate_guest_source(inline_assembly),
                    "game source inline assembly")
    spliced_assembly = guest_source + b'\nvoid injected(void) { __a\\\nsm__("nop"); }\n'
    _expect_failure("spliced-inline-assembly-source", lambda: _validate_guest_source(spliced_assembly),
                    "game source inline assembly")
    _within_budget(3000, 3000)
    _expect_failure("field-budget-one-over", lambda: _within_budget(3001, 3000),
                    "field update retired budget")

    candidate = _read_candidate(ROOT / CANDIDATE_PATH)
    candidate_analysis = analyze_candidate(candidate)
    parsed_candidate = _decode_header(candidate)
    text_row = parsed_candidate["named"][".game.text"][1]
    render = candidate_analysis["functions"]["game_render"]
    render_cycle = bytearray(candidate)
    render_cycle_offset = text_row[4] + render["end"] - 4 - TEXT_START
    render_cycle[render_cycle_offset:render_cycle_offset + 4] = _branch(
        render["end"] - 4, render["address"]).to_bytes(4, "big")
    render_cycle_analysis = analyze_candidate(bytes(render_cycle))
    _expect_failure("extra-render-cycle", lambda: _timing_evidence(
        bytes(render_cycle), render_cycle_analysis), "render loop inventory")

    tone = candidate_analysis["functions"]["game_tone"]
    tone_cycle = bytearray(candidate)
    tone_cycle_offset = text_row[4] + tone["end"] - 4 - TEXT_START
    tone_cycle[tone_cycle_offset:tone_cycle_offset + 4] = _branch(
        tone["end"] - 4, tone["address"]).to_bytes(4, "big")
    tone_cycle_analysis = analyze_candidate(bytes(tone_cycle))
    _expect_failure("unbounded-tone-cycle", lambda: _timing_evidence(
        bytes(tone_cycle), tone_cycle_analysis), "tone loop inventory")

    parsed_candidate = _decode_header(candidate)
    text_row = parsed_candidate["named"][".game.text"][1]
    edge_word_offset = text_row[4] + 0x80003888 - TEXT_START
    unconditional_render = bytearray(candidate)
    unconditional_render[edge_word_offset:edge_word_offset + 4] = _branch(
        0x80003888, 0x80003884).to_bytes(4, "big")
    unconditional_analysis = analyze_candidate(bytes(unconditional_render))
    _expect_failure("unconditional-render-loop", lambda: _timing_evidence(
        bytes(unconditional_render), unconditional_analysis), "render loop branch control")

    wrong_render_count = bytearray(candidate)
    count_word_offset = text_row[4] + 0x80003868 - TEXT_START
    wrong_render_count[count_word_offset:count_word_offset + 4] = _dform(14, 7, 0, 191).to_bytes(4, "big")
    wrong_count_analysis = analyze_candidate(bytes(wrong_render_count))
    _expect_failure("wrong-render-loop-count", lambda: _timing_evidence(
        bytes(wrong_render_count), wrong_count_analysis), "render loop counter initialization")

    reset_render_count = bytearray(candidate)
    reset_word_offset = text_row[4] + 0x8000387C - TEXT_START
    reset_render_count[reset_word_offset:reset_word_offset + 4] = (0x7C0903A6).to_bytes(4, "big")
    reset_count_analysis = analyze_candidate(bytes(reset_render_count))
    _expect_failure("render-loop-ctr-reset", lambda: _timing_evidence(
        bytes(reset_render_count), reset_count_analysis), "render loop counter reset")

    entry_render_loop = bytearray(candidate)
    entry_word_offset = text_row[4] + 0x80003970 - TEXT_START
    entry_render_loop[entry_word_offset:entry_word_offset + 4] = _branch(
        0x80003970, 0x80003884).to_bytes(4, "big")
    entry_loop_analysis = analyze_candidate(bytes(entry_render_loop))
    _expect_failure("render-loop-entry-bypass", lambda: _timing_evidence(
        bytes(entry_render_loop), entry_loop_analysis), "render loop entry dominance")

    for role, marker in (("game_render", "render function call graph"),
                         ("game_tone", "tone function call graph")):
        function = candidate_analysis["functions"][role]
        recursive_call = bytearray(candidate)
        call_offset = text_row[4] + function["end"] - 4 - TEXT_START
        recursive_call[call_offset:call_offset + 4] = _branch(
            function["end"] - 4, function["address"], link=True).to_bytes(4, "big")
        _expect_failure(role + "-recursive-call", lambda data=bytes(recursive_call): analyze_candidate(data),
                        marker)

    rule_data = _read_repo(RULE_PATH)
    report_data = _read_repo(REPORT_PATH)
    _verify_bundle(candidate, rule_data, report_data)

    changed_report = game_inputs.strict_json(report_data)
    changed_report["candidate"]["sha256"] = "0" * 64
    _expect_failure("altered-report", lambda: _verify_bundle(
        candidate, rule_data, game_inputs.canonical_json(changed_report)), "probe-report canonical identity")

    changed_source = game_inputs.strict_json(report_data)
    changed_source["source_identities"][0]["sha256"] = "0" * 64
    _expect_failure("altered-source-identity", lambda: _verify_bundle(
        candidate, rule_data, game_inputs.canonical_json(changed_source)), "probe-report canonical identity")

    changed_rule = game_inputs.strict_json(rule_data)
    changed_rule["classifier"]["novel_form_allowance"] = 1
    _expect_failure("altered-form-rule", lambda: _verify_bundle(
        candidate, game_inputs.canonical_json(changed_rule), report_data), "form-rule canonical identity")

    changed_producer = game_inputs.strict_json(report_data)
    changed_producer["build"]["producer"]["sidecar_sha256"] = "0" * 64
    _expect_failure("altered-producer-receipt", lambda: _verify_bundle(
        candidate, rule_data, game_inputs.canonical_json(changed_producer)), "report producer identity or receipt")

    changed_candidate = bytearray(candidate)
    parsed = _decode_header(candidate)
    text = parsed["named"][".game.text"][1]
    word = struct.unpack_from(">I", candidate, text[4])[0]
    changed_candidate[text[4]:text[4] + 4] = (word ^ 1).to_bytes(4, "big")
    _expect_failure("candidate-digest-drift", lambda: _verify_bundle(
        bytes(changed_candidate), rule_data, report_data), "report producer candidate identity")
    print("GAME_PROBE_SELF_TEST_PASS positives=3 negatives=27")


def _read_candidate(path, cap=ELF_LIMIT):
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NONBLOCK", 0)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    if not nofollow or not getattr(os, "O_NONBLOCK", 0):
        raise ProbeError("safe candidate opens unavailable")
    flags |= nofollow
    descriptor = -1
    try:
        descriptor = os.open(os.fspath(path), flags)
        before = os.fstat(descriptor)
        _need(stat.S_ISREG(before.st_mode), "candidate is not a regular file")
        _need(before.st_size <= cap, "candidate exceeds size cap")
        data = bytearray()
        while len(data) <= cap:
            chunk = os.read(descriptor, min(65536, cap + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
        _need(len(data) <= cap, "candidate exceeds size cap")
        after = os.fstat(descriptor)
        _need((before.st_dev, before.st_ino, before.st_mode, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
              (after.st_dev, after.st_ino, after.st_mode, after.st_size, after.st_mtime_ns, after.st_ctime_ns) and
              len(data) == before.st_size, "candidate changed while read")
        return bytes(data)
    except ProbeError:
        raise
    except OSError as exc:
        raise ProbeError("candidate read failed") from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _source_identities():
    try:
        history = game_history.load()
    except game_inputs.InputError as exc:
        raise ProbeError(str(exc)) from exc
    result = []
    for path in SOURCE_PATHS:
        identity = game_history.lookup(history, RULE_PATH, "source_identities", path)
        if identity is None:
            try:
                raw = game_inputs.read_regular(path, SOURCE_CAP)
            except game_inputs.InputError as exc:
                raise ProbeError("source identity read: " + path) from exc
            identity = {"size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        else:
            _need(identity == game_history.lookup(history, REPORT_PATH, "source_identities", path),
                  "historical form rule and report disagreement: " + path)
        result.append({"path": path, **identity})
    return result


def _source_bytes(path):
    try:
        return game_inputs.read_regular(path, SOURCE_CAP)
    except game_inputs.InputError as exc:
        raise ProbeError("source input read: " + path) from exc


def _source_limits(source):
    names = ("GAME_SAMPLE_LIMIT", "GAME_WAIT_SPINS", "GAME_PCM_WORDS", "GAME_RENDER_WORDS",
             "GAME_EDGE_WORDS", "GAME_SIDE_ROWS", "GAME_FIELD_UPDATE_RETIRED_LIMIT")
    limits = {}
    for name in names:
        match = re.search(rb"(?m)^#define " + name.encode("ascii") + rb" ([0-9]+)u$", source)
        _need(match is not None, "source loop limit " + name)
        limits[name] = int(match.group(1))
    return limits


def _source_identity_by_path(rows):
    return {row["path"]: row for row in rows}


def _same_json(left, right):
    try:
        return game_inputs.canonical_json(left) == game_inputs.canonical_json(right)
    except game_inputs.InputError:
        return False


def _branch_inventory(data, analysis):
    parsed = _decode_header(data)
    named = parsed["named"]
    result = []
    for function_name, function in sorted(analysis["functions"].items()):
        section_name = function["section"]
        section_start = ENTRY if section_name == ".game.start" else TEXT_START
        row = named[section_name][1]
        for address in range(function["address"], function["end"], 4):
            offset = row[4] + address - section_start
            word = struct.unpack_from(">I", data, offset)[0]
            target = _branch_target(word, address)
            if target is not None:
                result.append({"function": function_name, "address": address,
                               "target": target["target"], "link": target["link"]})
    return result


def _branch_edge(branches, function, address, target):
    matches = [row for row in branches if row["function"] == function and
               row["address"] == address and row["target"] == target and not row["link"]]
    _need(len(matches) == 1, "timing loop edge %08x -> %08x" % (address, target))
    return {"address": address, "target": target, "span_words": (address - target) // 4 + 1}


def _function_cfg(data, analysis, function_name):
    parsed = _decode_header(data)
    function = analysis["functions"][function_name]
    section_name = function["section"]
    section_start = ENTRY if section_name == ".game.start" else TEXT_START
    row = parsed["named"][section_name][1]
    graph = {}
    for address in range(function["address"], function["end"], 4):
        word = struct.unpack_from(">I", data, row[4] + address - section_start)[0]
        target = _branch_target(word, address)
        if target is not None and (word >> 26) == 16:
            successors = [target["target"], address + 4]
        elif target is not None and (word >> 26) == 18:
            # A linked branch calls a separately bounded function and returns to
            # the next instruction; an unlinked branch transfers control.
            successors = [address + 4] if target["link"] else [target["target"]]
        elif word == 0x4E800020:  # blr
            successors = []
        elif probe_ai.existing(word) in ("bclr-bo12",):
            raise ProbeError("timing CFG contains an indirect branch")
        else:
            successors = [address + 4]
        graph[address] = [next_pc for next_pc in successors if function["address"] <= next_pc < function["end"]]
    return graph


def _acyclic_region_bound(graph, start, end, *, ignored_edges=()):
    """Return the maximum static path length in an instruction-aligned CFG region."""
    state = {}
    memo = {}
    ignored_edges = set(ignored_edges)

    def visit(address):
        if address < start or address >= end:
            return 0
        mark = state.get(address, 0)
        _need(mark != 1, "sample update control-flow cycle")
        if mark == 2:
            return memo[address]
        state[address] = 1
        successors = [item for item in graph.get(address, ()) if start <= item < end and
                      (address, item) not in ignored_edges]
        result = 1 + max((visit(item) for item in successors), default=0)
        state[address] = 2
        memo[address] = result
        return result

    return visit(start)


def _timing_evidence(data, analysis):
    source = _source_bytes(GAME_SOURCE)
    limits = _source_limits(source)
    vi_header = _source_bytes("src/vi.h")
    tick_match = re.search(rb"(?m)^#define GC_TICKS_PER_RETIRED ([0-9]+)u$", vi_header)
    _need(tick_match is not None, "model retired tick constant")
    ticks_per_retired = int(tick_match.group(1))
    _need(ticks_per_retired > 0, "model retired tick constant")
    contract = game_inputs.strict_json(_source_bytes(CONTRACT_PATH), max_bytes=64 * 1024)
    field_ticks = contract["vi"]["later_field_ticks"]
    branches = _branch_inventory(data, analysis)
    render_edge = _branch_edge(branches, "game_render", 0x80003888, 0x80003884)
    wait_edge = _branch_edge(branches, "game_main", 0x80003BE8, 0x80003B6C)
    sample_edge = _branch_edge(branches, "game_main", 0x80003D78, 0x80003B64)
    idle_edge = _branch_edge(branches, "game_main", 0x80003DE4, 0x80003D94)
    sample_start, sample_end = 0x80003BF8, 0x80003D78
    main_cfg = _function_cfg(data, analysis, "game_main")
    sample_path_words = _acyclic_region_bound(main_cfg, sample_start, sample_end)
    render_function = analysis["functions"]["game_render"]
    render_words = render_function["words"]
    tone_function = analysis["functions"]["game_tone"]
    tone_words = tone_function["words"]
    _need(not render_function["call_targets"], "render function call graph")
    _need(not tone_function["call_targets"], "tone function call graph")
    parsed = _decode_header(data)
    text_row = parsed["named"][".game.text"][1]

    def text_word(address):
        offset = text_row[4] + address - TEXT_START
        try:
            return struct.unpack_from(">I", data, offset)[0]
        except struct.error as exc:
            raise ProbeError("timing instruction bounds") from exc

    render_counter_address = 0x80003868
    render_preserve_address = 0x8000386C
    render_ctr_load_address = 0x80003870
    render_count_word = text_word(render_counter_address)
    _need(render_count_word == _dform(14, 7, 0, limits["GAME_RENDER_WORDS"]),
          "render loop counter initialization")
    _need(text_word(render_preserve_address) == 0x3D008001,
          "render loop counter register preservation")
    _need(text_word(render_ctr_load_address) == 0x7CE903A6,
          "render loop counter load")
    render_branch_word = text_word(render_edge["address"])
    _need((render_branch_word >> 26) == 16 and ((render_branch_word >> 21) & 31) == 16 and
          ((render_branch_word >> 16) & 31) == 0,
          "render loop branch control")
    for address in range(render_ctr_load_address + 4, render_edge["address"], 4):
        _need(probe_ai.existing(text_word(address)) != "mtctr", "render loop counter reset")
    render_loop_entries = [row for row in branches if row["function"] == "game_render" and
                           render_counter_address <= row["target"] <= render_edge["address"]]
    _need(render_loop_entries == [{"function": "game_render", "address": render_edge["address"],
                                   "target": render_edge["target"], "link": False}],
          "render loop entry dominance")
    render_back_edges = [row for row in branches if row["function"] == "game_render" and
                         not row["link"] and row["target"] <= row["address"]]
    _need(render_back_edges == [{"function": "game_render", "address": render_edge["address"],
                                 "target": render_edge["target"], "link": False}],
          "render loop inventory")
    render_cfg = _function_cfg(data, analysis, "game_render")
    render_acyclic_words = _acyclic_region_bound(
        render_cfg, render_function["address"], render_function["end"],
        ignored_edges={(render_edge["address"], render_edge["target"])})
    tone_back_edges = [row for row in branches if row["function"] == "game_tone" and
                       not row["link"] and row["target"] <= row["address"]]
    _need(not tone_back_edges, "tone loop inventory")
    tone_cfg = _function_cfg(data, analysis, "game_tone")
    tone_acyclic_words = _acyclic_region_bound(
        tone_cfg, tone_function["address"], tone_function["end"])
    region_calls = [row for row in branches if row["function"] == "game_main" and row["link"] and
                    sample_start <= row["address"] < sample_end]
    _need(len(region_calls) == 1 and region_calls[0]["target"] ==
          analysis["functions"]["game_render"]["address"], "sample update render call")
    render_bound = render_words + render_edge["span_words"] * limits["GAME_RENDER_WORDS"]
    # The sample region is acyclic after the SI-ready handoff. Count its longest
    # static path, then add one independently bounded render invocation. The
    # hardware wait and post-replay idle loops are stated separately below.
    update_bound = sample_path_words + render_bound
    update_limit = limits["GAME_FIELD_UPDATE_RETIRED_LIMIT"]
    _need(update_bound <= update_limit, "field update retired budget")
    budget_ticks = update_limit * ticks_per_retired
    _need(budget_ticks < field_ticks, "field update time window")
    loops = [
        {"function": "game_tone", "source_line": 34, "limit_macro": "GAME_PCM_WORDS",
         "limit": limits["GAME_PCM_WORDS"], "compiled_edge": None,
         "emission": "straight-line function extent; no tone-function cycle",
         "scope": "bounded tone sample fill"},
        {"function": "game_render", "source_line": 45, "limit_macro": "GAME_RENDER_WORDS",
         "limit": limits["GAME_RENDER_WORDS"], "compiled_edge": render_edge,
         "emission": "bounded linked back-edge",
         "scope": "bounded background fill"},
        {"function": "game_render", "source_line": 51, "limit_macro": "GAME_EDGE_WORDS",
         "limit": limits["GAME_EDGE_WORDS"], "compiled_edge": None,
         "emission": "straight-line within render extent; no additional cycle edge",
         "scope": "bounded top and bottom edges"},
        {"function": "game_render", "source_line": 58, "limit_macro": "GAME_SIDE_ROWS",
         "limit": limits["GAME_SIDE_ROWS"], "compiled_edge": None,
         "emission": "straight-line within render extent; no additional cycle edge",
         "scope": "bounded side rows"},
        {"function": "game_main", "source_line": 81, "limit_macro": "GAME_PCM_WORDS",
         "limit": limits["GAME_PCM_WORDS"], "compiled_edge": None,
         "emission": "straight-line stores in main extent",
         "scope": "bounded initial PCM clear"},
        {"function": "game_main", "source_line": 125, "limit_macro": "GAME_SAMPLE_LIMIT",
         "limit": limits["GAME_SAMPLE_LIMIT"], "compiled_edge": sample_edge,
         "emission": "bounded outer sample back-edge; one iteration per update",
         "scope": "bounded input samples"},
        {"function": "game_main", "source_line": 127, "limit_macro": "GAME_WAIT_SPINS",
         "limit": limits["GAME_WAIT_SPINS"], "compiled_edge": wait_edge,
         "emission": "bounded wait back-edge",
         "scope": "hardware status polling; outside post-ready update bound"},
        {"function": "game_main", "source_line": 135, "limit_macro": "GAME_PCM_WORDS",
         "limit": limits["GAME_PCM_WORDS"], "compiled_edge": None,
         "emission": "straight-line stores in main extent",
         "scope": "bounded DMA PCM clear"},
        {"function": "game_main", "source_line": 218, "limit_macro": None,
         "limit": None, "compiled_edge": idle_edge,
         "emission": "intentional unbounded lifecycle loop after sample limit",
         "scope": "intentional post-sample idle service loop"},
        {"function": "game_main", "source_line": 226, "limit_macro": "GAME_PCM_WORDS",
         "limit": limits["GAME_PCM_WORDS"], "compiled_edge": None,
         "emission": "straight-line stores in main extent",
         "scope": "bounded final PCM clear"},
    ]
    return {
        "schema": "gamecubicle.game-probe.timing.v1",
        "model": {"ticks_per_retired": ticks_per_retired, "hardware_cycle_claim": False},
        "field_window": {"later_field_ticks": field_ticks,
                         "retired_slots": field_ticks // ticks_per_retired,
                         "budget_retired": update_limit, "budget_model_ticks": budget_ticks,
                         "remaining_model_ticks": field_ticks - budget_ticks},
        "loop_limits": loops,
        "backward_control_transfers": [row for row in branches if row["target"] <= row["address"]],
        "post_ready_sample_update": {
            "source_lines": [148, 214],
            "linked_main_region": [sample_start, sample_end],
            "main_region_acyclic": True,
            "bound_method": "longest acyclic linked sample path through render return + one bounded render function",
            "components_words": {"main_sample_path": sample_path_words,
                                 "render_function_once": render_words,
                                 "render_acyclic_path_after_loop_edge_removal": render_acyclic_words,
                                 "render_back_edge_span_times_limit": render_edge["span_words"] * limits["GAME_RENDER_WORDS"]},
            "upper_bound_retired": update_bound, "limit_retired": update_limit,
            "within_limit": update_bound <= update_limit,
            "excludes": ["bounded one-shot tone fill (separate function extent)",
                         "repeated hardware wait iterations before SI-ready",
                         "post-sample idle service after the finite sample limit"],
        },
        "separate_tone_fill": {"function": "game_tone", "function_words": tone_words,
                                "acyclic_path_words": tone_acyclic_words,
                                "source_limit": limits["GAME_PCM_WORDS"],
                                "backward_control_transfers": tone_back_edges},
        "render_loop_proof": {"function": "game_render", "bounded_back_edge": render_edge,
                               "counter_initialization": {"address": render_counter_address,
                                                           "register": 7,
                                                           "value": limits["GAME_RENDER_WORDS"]},
                               "counter_register_preservation": {"address": render_preserve_address,
                                                                 "word": text_word(render_preserve_address)},
                               "counter_load": {"address": render_ctr_load_address,
                                                "word": text_word(render_ctr_load_address)},
                               "branch_condition": {"opcode": 16, "bo": 16, "bi": 0,
                                                    "meaning": "decrement CTR and branch while nonzero"},
                               "counter_reset_window": {"start_exclusive": render_ctr_load_address,
                                                        "end_exclusive": render_edge["address"],
                                                        "no_ctr_load": True},
                               "entry_dominance": {"counter_setup": render_counter_address,
                                                   "loop_head": render_edge["target"],
                                                   "only_entry_branch": render_edge["address"]},
                               "other_backward_control_transfers": [],
                               "acyclic_after_bounded_edge_removal": True},
        "call_graph": {"sample_update_targets": [row["target"] for row in region_calls],
                       "render_targets": render_function["call_targets"],
                       "tone_targets": tone_function["call_targets"]},
    }


def _form_rule(source_rows, timing):
    source_map = _source_identity_by_path(source_rows)
    accepted_forms = sorted({row[0] for row in probe_ai.BASELINE})
    return {
        "schema": FORM_RULE_SCHEMA,
        "candidate_role": "statically-inspected-game-probe-not-final-product",
        "layout": {"elf_class": 1, "encoding": "big-endian", "type": 2, "machine": 20,
                   "entry": ENTRY, "program_headers": 3,
                   "sections": list(SECTION_NAMES),
                   "start": [ENTRY, ENTRY + 44], "text_start": TEXT_START,
                   "text_limit_exclusive": TEXT_LIMIT,
                   "ram": [RAM_START, RAM_START + RAM_SIZE],
                   "segment_flags": {"startup": 5, "text": 5, "ram": 6},
                   "stack_reservation": [0x8000F000, 0x80010000]},
        "roles": {"functions": list(FUNCTION_NAMES),
                  "objects": {"__game_xfb": [RAM_START, 768],
                              "__game_pcm": [RAM_START + 0x400, 32],
                              "__game_mailbox": [RAM_START + 0x500, 40]},
                  "section_sources": {".game.start": START_SOURCE,
                                      ".game.text": GAME_SOURCE, ".game.ram": GAME_SOURCE}},
        "startup": {"prefix_words": list(PREFIX_WORDS), "stack_pointer": 0x8000FFF0,
                    "call_target_role": "game_main", "return_park": "self-branch"},
        "classifier": {"existing_forms_only": True, "novel_form_allowance": 0,
                       "allowed_forms": accepted_forms,
                       "anchors": [source_map[path] for path in
                                   ("tools/probe_ai.py", "tools/probe_irq.py", "src/machine.c", "src/vi.h")]},
        "linked_shape": {"dynamic_or_relocation_sections": False,
                          "undefined_helpers": False, "unexpected_alloc_sections": False,
                          "executable_byte_coverage": "exact-functions-and-recognized-padding",
                          "alignment_padding_word": 0x60000000},
        "timing_limits": timing["loop_limits"],
        "source_identities": source_rows,
    }


def _counts_by_origin(analysis):
    sections = {}
    sources = {}
    for function in analysis["functions"].values():
        section = function["section"]
        source = function["source"]
        for destination, key in ((sections, section), (sources, source)):
            row = destination.setdefault(key, {"word_count": 0, "forms": {}})
            row["word_count"] += function["words"]
            for form, count in function["forms"].items():
                row["forms"][form] = row["forms"].get(form, 0) + count
    for inventory in (sections, sources):
        for row in inventory.values():
            row["forms"] = dict(sorted(row["forms"].items()))
    return {"by_section": sections, "by_source": sources}


def _expected_producer_and_recipe(candidate_analysis, build_projection=None, build_evidence=None):
    import build_game
    import build_surface
    import producer

    source_rows = _source_identities()
    source_map = _source_identity_by_path(source_rows)
    expected_build_sources = [source_map[path] for path in sorted((GAME_SOURCE, START_SOURCE, LINK_SOURCE))]
    recipe, fingerprint = build_game.recipe_metadata()
    expected_recipe = {"fingerprint_sha256": fingerprint, "argv": recipe["argv"],
                       "source_order": recipe["source_order"], "libraries": [], "runtime": "none"}
    pins = producer.real_pins()
    expected_producer = {
        "release": build_surface.TOOLCHAIN["release"], "version": build_surface.TOOLCHAIN["release"],
        "compiler_sha256": pins["compiler_sha"], "compiler_size_bytes": build_game.COMPILER_SIZE,
        "archive": build_game.PINNED_AUTH_RECEIPT,
        "archive_sha256": pins["sha256"], "archive_size_bytes": pins["size"],
        "sidecar_sha256": build_game.PINNED_SIDECAR_SHA256, "public_key": pins["key"],
    }
    candidate = candidate_analysis["candidate"]
    if build_evidence is not None:
        _need(set(build_evidence) == {"schema", "candidate", "analysis", "sources", "recipe", "producer"} and
              build_evidence["schema"] == BUILD_EVIDENCE_SCHEMA, "producer evidence schema")
        _need(_same_json(build_evidence["analysis"], candidate_analysis),
              "producer evidence static analysis")
        _need(_same_json(build_evidence["candidate"], candidate), "producer evidence candidate")
        _need(_same_json(build_evidence["sources"], expected_build_sources),
              "producer evidence source identities")
        _need(_same_json(build_evidence["recipe"], expected_recipe), "producer evidence recipe")
        _need(_same_json(build_evidence["producer"], expected_producer), "producer identity or receipt")
        return {"candidate": candidate, "sources": expected_build_sources,
                "recipe": expected_recipe, "producer": expected_producer}, source_rows
    projection = build_projection
    _need(type(projection) is dict and set(projection) == {"candidate", "sources", "recipe", "producer"},
          "report build provenance shape")
    _need(_same_json(projection["candidate"], candidate), "report producer candidate identity")
    _need(_same_json(projection["sources"], expected_build_sources), "report producer source identities")
    _need(_same_json(projection["recipe"], expected_recipe), "report recipe identity")
    _need(_same_json(projection["producer"], expected_producer), "report producer identity or receipt")
    return projection, source_rows


def _expected_documents(candidate_data, *, build_projection=None, build_evidence=None):
    analysis = analyze_candidate(candidate_data)
    projection, source_rows = _expected_producer_and_recipe(analysis, build_projection, build_evidence)
    timing = _timing_evidence(candidate_data, analysis)
    rule = _form_rule(source_rows, timing)
    rule_bytes = game_inputs.canonical_json(rule)
    freeze_raw = _source_bytes(FREEZE_PATH)
    freeze = game_inputs.strict_json(freeze_raw)
    report = {
        "schema": REPORT_SCHEMA,
        "candidate_role": "statically-inspected-game-probe-not-final-product",
        "candidate": analysis["candidate"],
        "elf": analysis["elf"], "layout": analysis["layout"],
        "functions": analysis["functions"], "objects": analysis["objects"],
        "startup_prefix": analysis["startup_prefix"], "executable": analysis["executable"],
        "form_counts": _counts_by_origin(analysis),
        "allowed_forms": rule["classifier"]["allowed_forms"],
        "timing": timing,
        "build": projection,
        "rule_sha256": hashlib.sha256(rule_bytes).hexdigest(),
        "oracle_freeze": {"sha256": hashlib.sha256(freeze_raw).hexdigest(),
                          "base_commit": freeze["source_ancestry"]["base_commit"],
                          "scope": freeze["scope"], "source_ancestry": freeze["source_ancestry"],
                          "inputs": freeze["inputs"]},
        "source_identities": source_rows,
    }
    return rule, report


def _verify_document_bytes(rule_data, report_data, rule, report):
    try:
        game_inputs.strict_json(rule_data)
        game_inputs.strict_json(report_data)
    except game_inputs.InputError as exc:
        raise ProbeError("rule or report is not strict JSON") from exc
    _need(rule_data == game_inputs.canonical_json(rule), "form-rule canonical identity")
    _need(report_data == game_inputs.canonical_json(report), "probe-report canonical identity")


def _verify_bundle(candidate_data, rule_data, report_data):
    try:
        report_input = game_inputs.strict_json(report_data)
    except game_inputs.InputError as exc:
        raise ProbeError("probe report JSON") from exc
    _need(type(report_input) is dict and "build" in report_input, "probe report provenance missing")
    rule, report = _expected_documents(candidate_data, build_projection=report_input["build"])
    _verify_document_bytes(rule_data, report_data, rule, report)
    return rule, report


def _read_repo(path, cap=game_inputs.MAX_JSON_BYTES):
    try:
        return game_inputs.read_regular(path, cap)
    except game_inputs.InputError as exc:
        raise ProbeError("artifact read: " + path) from exc


def check_artifacts():
    candidate = _read_candidate(ROOT / CANDIDATE_PATH)
    rule_data = _read_repo(RULE_PATH)
    report_data = _read_repo(REPORT_PATH)
    _verify_bundle(candidate, rule_data, report_data)
    analysis = analyze_candidate(candidate)
    return analysis


def freeze_candidate(candidate_path, evidence_path):
    candidate = _read_candidate(candidate_path)
    evidence_data = _read_candidate(evidence_path, game_inputs.MAX_JSON_BYTES)
    try:
        evidence = game_inputs.strict_json(evidence_data)
    except game_inputs.InputError as exc:
        raise ProbeError("producer evidence JSON") from exc
    analysis = analyze_candidate(candidate)
    rule, report = _expected_documents(candidate, build_evidence=evidence)
    timing = report["timing"]
    artifact_data = ((CANDIDATE_PATH, candidate), (RULE_PATH, game_inputs.canonical_json(rule)),
                     (REPORT_PATH, game_inputs.canonical_json(report)))
    created = []
    try:
        for path, data in artifact_data:
            game_inputs.write_new(path, data)
            created.append(ROOT / path)
    except BaseException:
        for path in created:
            try:
                path.unlink()
            except OSError:
                pass
        raise
    print("GAME_PROBE_FROZEN bytes=%d sha256=%s words=%d update_bound=%d" %
          (len(candidate), analysis["candidate"]["sha256"], analysis["executable"]["word_count"],
           timing["post_ready_sample_update"]["upper_bound_retired"]))


def _within_budget(value, limit):
    _need(type(value) is int and type(limit) is int and 0 <= value <= limit,
          "field update retired budget")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--self-test", action="store_true")
    actions.add_argument("--candidate", metavar="PATH")
    actions.add_argument("--check", action="store_true")
    actions.add_argument("--freeze-candidate", metavar="PATH")
    parser.add_argument("--build-evidence", metavar="PATH")
    args = parser.parse_args(argv)
    try:
        game_reference.check()
        if args.self_test:
            if args.build_evidence:
                raise ProbeError("--build-evidence is only used with --freeze-candidate")
            self_test()
        elif args.check:
            if args.build_evidence:
                raise ProbeError("--build-evidence is only used with --freeze-candidate")
            report = check_artifacts()
            print(f"GAME_PROBE_CHECK_PASS bytes={report['candidate']['size_bytes']} "
                  f"words={report['executable']['word_count']} novel=0")
        elif args.freeze_candidate:
            if not args.build_evidence:
                raise ProbeError("--freeze-candidate requires --build-evidence")
            freeze_candidate(args.freeze_candidate, args.build_evidence)
        else:
            if args.build_evidence:
                raise ProbeError("--build-evidence is only used with --freeze-candidate")
            data = _read_candidate(args.candidate)
            report = analyze_candidate(data)
            print(f"GAME_PROBE_PASS bytes={len(data)} words={report['executable']['word_count']} novel=0")
    except (ProbeError, game_inputs.InputError, game_reference.ReferenceError) as exc:
        print(f"GAME_PROBE_FAIL {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"GAME_PROBE_ERROR unexpected host exception: {type(exc).__name__}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
