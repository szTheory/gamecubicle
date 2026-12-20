#!/usr/bin/env python3
"""Convert the one admitted GameCubicle ELF layout to a local-only DOL."""

import argparse
import errno
import hashlib
import json
import os
import stat
import struct
import sys
import tempfile
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
INPUT = "fixtures/game/fixture.elf"
INPUT_SHA256 = "9322f395666c1aff24fd88eda1585c44d7deb7d12c70fc23931c00f648061bb6"
MAX_CONTENT = 32 * 1024 * 1024
MAX_MAPPED = 24 * 1024 * 1024
DOL_HEADER_SIZE = 0x100
MAX_PROGRAM_HEADERS = 32
MAX_SECTION_HEADERS = 128
RAM_BASE = 0x80000000
RAM_SIZE = 0x01800000
OUTPUTS = {
    "fixtures/game/fixture.dol": "dol",
    "fixtures/game/dol-recipe.json": "recipe",
    "fixtures/game/dol-map.json": "map",
}

EXPECTED_LOADS = (
    (1, 0x94, 0x80003100, 0x80003100, 0x2C, 0x2C, 5, 4),
    (1, 0xC0, 0x80003800, 0x80003800, 0x5E8, 0x5E8, 5, 4),
    (1, 0x6C0, 0x80011000, 0x80011000, 0, 0x528, 6, 32),
)


class Refusal(Exception):
    def __init__(self, code, detail=""):
        self.code = code
        self.detail = detail
        super().__init__(code + (": " + detail if detail else ""))


def refuse(code, detail=""):
    raise Refusal(code, detail)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def _need(condition, code, detail=""):
    if not condition:
        refuse(code, detail)


def _nofollow_flags(directory=False):
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        refuse("NOFOLLOW_UNAVAILABLE")
    flags = os.O_RDONLY | os.O_NOFOLLOW
    if directory:
        flags |= os.O_DIRECTORY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    return flags


def _parts(relative):
    p = PurePosixPath(relative)
    _need(not p.is_absolute() and bool(p.parts), "PATH_OUTSIDE_ROOT", relative)
    _need(all(part not in ("", ".", "..") for part in p.parts), "PATH_OUTSIDE_ROOT", relative)
    return p.parts


def _open_parent(relative):
    parts = _parts(relative)
    fd = os.open(str(ROOT), _nofollow_flags(directory=True))
    try:
        for part in parts[:-1]:
            child = os.open(part, _nofollow_flags(directory=True), dir_fd=fd)
            os.close(fd)
            fd = child
        return fd, parts[-1]
    except OSError as exc:
        os.close(fd)
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            refuse("PATH_SYMLINK_OR_PARENT", relative)
        raise


def read_file(relative, cap):
    parent, name = _open_parent(relative)
    try:
        try:
            fd = os.open(name, _nofollow_flags() | getattr(os, "O_NONBLOCK", 0), dir_fd=parent)
        except OSError as exc:
            if exc.errno in (errno.ELOOP, errno.ENOTDIR):
                refuse("PATH_SYMLINK_OR_PARENT", relative)
            raise
        try:
            before = os.fstat(fd)
            _need(stat.S_ISREG(before.st_mode), "INPUT_NOT_REGULAR", relative)
            _need(before.st_size <= cap, "INPUT_TOO_LARGE", relative)
            chunks = []
            size = 0
            while True:
                part = os.read(fd, min(65536, cap + 1 - size))
                if not part:
                    break
                chunks.append(part)
                size += len(part)
                _need(size <= cap, "INPUT_TOO_LARGE", relative)
            after = os.fstat(fd)
            _need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
                  (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
                  "INPUT_CHANGED_DURING_READ", relative)
            _need(size == before.st_size, "INPUT_SIZE_CHANGED", relative)
            return b"".join(chunks)
        finally:
            os.close(fd)
    finally:
        os.close(parent)


def write_exclusive(relative, data):
    parent, name = _open_parent(relative)
    fd = None
    created = False
    identity = None
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        flags |= getattr(os, "O_NOFOLLOW", 0)
        if hasattr(os, "O_CLOEXEC"):
            flags |= os.O_CLOEXEC
        try:
            fd = os.open(name, flags, 0o600, dir_fd=parent)
            created = True
            st = os.fstat(fd)
            _need(stat.S_ISREG(st.st_mode), "OUTPUT_NOT_REGULAR", relative)
            identity = (st.st_dev, st.st_ino)
            view = memoryview(data)
            written = 0
            while written < len(view):
                n = os.write(fd, view[written:])
                _need(n > 0, "OUTPUT_SHORT_WRITE", relative)
                written += n
            os.fsync(fd)
        except FileExistsError:
            refuse("OUTPUT_EXISTS", relative)
        except OSError as exc:
            if exc.errno in (errno.ELOOP, errno.ENOTDIR):
                refuse("PATH_SYMLINK_OR_PARENT", relative)
            raise
    except Exception:
        if created:
            if fd is not None:
                os.close(fd)
                fd = None
            try:
                current = os.stat(name, dir_fd=parent, follow_symlinks=False)
                if identity == (current.st_dev, current.st_ino) and stat.S_ISREG(current.st_mode):
                    os.unlink(name, dir_fd=parent)
            except OSError:
                pass
        raise
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)


def _u16(data, off):
    return struct.unpack_from(">H", data, off)[0]


def _u32(data, off):
    return struct.unpack_from(">I", data, off)[0]


def _range(size, offset, length, code):
    _need(type(offset) is int and type(length) is int and offset >= 0 and length >= 0,
          code)
    _need(offset <= size and length <= size - offset, code)


def parse_elf(data):
    _need(52 <= len(data) <= MAX_CONTENT, "ELF_SIZE")
    _need(data[:4] == b"\x7fELF", "ELF_MAGIC")
    ident = data[:16]
    _need(ident[4:7] == bytes((1, 2, 1)) and ident[7:16] == bytes(9), "ELF_IDENTITY")
    header = struct.unpack_from(">16sHHIIIIIHHHHHH", data, 0)
    (_, etype, machine, version, entry, phoff, shoff, flags,
     ehsize, phentsize, phnum, shentsize, shnum, shstrndx) = header
    _need((etype, machine, version, flags, ehsize, phentsize) == (2, 20, 1, 0, 52, 32),
          "ELF_HEADER_UNSUPPORTED")
    _need(0 < phnum <= MAX_PROGRAM_HEADERS, "ELF_PHNUM")
    _range(len(data), phoff, phnum * phentsize, "ELF_PHDR_EXTENT")
    _need(0 < shnum <= MAX_SECTION_HEADERS and shentsize == 40 and shstrndx < shnum,
          "ELF_SHDR_LAYOUT")
    _range(len(data), shoff, shnum * shentsize, "ELF_SHDR_EXTENT")

    sections = []
    allowed_section_types = {0, 1, 2, 3, 8}
    for index in range(shnum):
        off = shoff + index * shentsize
        name, stype, section_flags, address, file_off, size, link, info, align, entsize = \
            struct.unpack_from(">IIIIIIIIII", data, off)
        _need(stype not in (4, 6, 9), "ELF_RELOCATION_OR_DYNAMIC")
        _need(stype in allowed_section_types, "ELF_SECTION_UNSUPPORTED")
        if stype != 8 and size:
            _range(len(data), file_off, size, "ELF_SECTION_EXTENT")
        sections.append({"index": index, "type": stype, "address": address,
                         "offset": file_off, "size": size, "flags": section_flags,
                         "alignment": align, "entry_size": entsize})

    segments = []
    for index in range(phnum):
        off = phoff + index * phentsize
        record = struct.unpack_from(">IIIIIIII", data, off)
        ptype, file_off, address, physical, filesz, memsz, pflags, align = record
        _need(ptype == 1, "ELF_PHDR_UNSUPPORTED", str(index))
        _need(pflags & ~7 == 0, "ELF_FLAGS", str(index))
        _need(filesz <= memsz, "ELF_FILESZ_GT_MEMSZ", str(index))
        _range(len(data), file_off, filesz, "ELF_SEGMENT_EXTENT")
        _need(address >= RAM_BASE and address - RAM_BASE <= RAM_SIZE and
              memsz <= RAM_SIZE - (address - RAM_BASE), "ELF_GUEST_RANGE", str(index))
        _need(physical in (0, address, address - RAM_BASE), "ELF_PHYSICAL_ADDRESS", str(index))
        _need(align <= 1 or (align & (align - 1)) == 0, "ELF_ALIGNMENT", str(index))
        _need(align <= 1 or ((address ^ file_off) & (align - 1)) == 0,
              "ELF_ALIGNMENT_CONGRUENCE", str(index))
        segments.append({"index": index, "type": ptype, "file_offset": file_off,
                         "address": address, "physical_address": physical,
                         "file_size": filesz, "memory_size": memsz,
                         "flags": pflags, "alignment": align})

    _need(tuple(tuple(s[k] for k in ("type", "file_offset", "address", "physical_address",
                                    "file_size", "memory_size", "flags", "alignment"))
                for s in segments) == EXPECTED_LOADS, "ELF_LAYOUT_NOT_ADMITTED")
    payload = sum(s["file_size"] for s in segments)
    mapped = sum(s["memory_size"] for s in segments)
    _need(payload <= MAX_MAPPED and mapped <= MAX_MAPPED, "ELF_MAPPED_PAYLOAD_LIMIT")
    for i, left in enumerate(segments):
        for right in segments[i + 1:]:
            _need(not (left["address"] < right["address"] + right["memory_size"] and
                       right["address"] < left["address"] + left["memory_size"]),
                  "ELF_SEGMENT_OVERLAP")
    _need(entry % 4 == 0 and any(
        (s["flags"] & 1) and s["file_size"] >= 4 and
        s["address"] <= entry <= s["address"] + s["file_size"] - 4
        for s in segments), "ELF_ENTRY_NOT_EXECUTABLE")
    _need(entry == 0x80003100, "ELF_ENTRY_NOT_ADMITTED")
    return {"entry": entry, "phoff": phoff, "phnum": phnum, "shoff": shoff,
            "shnum": shnum, "segments": segments, "sections": sections,
            "payload_size": payload, "mapped_size": mapped}


def verify_admitted_input(data):
    _need(len(data) == 2488 and sha256(data) == INPUT_SHA256, "ELF_DIGEST_MISMATCH")
    admission_data = read_file("fixtures/game/admission.json", 2 * 1024 * 1024)
    try:
        admission = json.loads(admission_data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        refuse("ADMISSION_JSON")
    entries = admission.get("entries")
    _need(isinstance(entries, list), "ADMISSION_ENTRIES")
    matches = [e for e in entries if isinstance(e, dict) and e.get("locator") == INPUT]
    _need(len(matches) == 1 and matches[0].get("role") == "admitted_game_product" and
          matches[0].get("sha256") == INPUT_SHA256 and matches[0].get("size_bytes") == len(data),
          "ADMISSION_ELF_IDENTITY")

    source_recipe_data = read_file("fixtures/game/recipe.json", 2 * 1024 * 1024)
    probe_data = read_file("fixtures/game-probe/probe-report.json", 2 * 1024 * 1024)
    try:
        source_recipe = json.loads(source_recipe_data.decode("utf-8"))
        probe = json.loads(probe_data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        refuse("SOURCE_RECORD_JSON")
    _need(source_recipe.get("schema") == "gamecubicle.game-admission.recipe.v1" and
          source_recipe.get("profile") == "homebrew-audio-1", "SOURCE_RECIPE_IDENTITY")
    _need(source_recipe.get("target", {}).get("cpu") == "750" and
          source_recipe.get("target", {}).get("encoding") == "big-endian" and
          source_recipe.get("content_prerequisites", {}).get("runtime") == "none" and
          source_recipe.get("content_prerequisites", {}).get("libraries") == [] and
          source_recipe.get("content_prerequisites", {}).get("undefined_helpers") is False,
          "SOURCE_RECIPE_RUNTIME_BOUNDARY")
    _need(source_recipe.get("static_candidate", {}).get("sha256") == INPUT_SHA256 and
          source_recipe.get("static_candidate", {}).get("size_bytes") == len(data),
          "SOURCE_RECIPE_ELF_IDENTITY")
    _need(probe.get("candidate", {}).get("sha256") == INPUT_SHA256 and
          probe.get("candidate", {}).get("size_bytes") == len(data),
          "PROBE_REPORT_ELF_IDENTITY")

    source_inputs = []
    for relative in ("fixtures/game-probe/start.s", "fixtures/game-probe/guest.c",
                     "fixtures/game-probe/link.ld"):
        raw = read_file(relative, 64 * 1024)
        matches = [e for e in entries if isinstance(e, dict) and e.get("locator") == relative]
        _need(len(matches) == 1 and matches[0].get("sha256") == sha256(raw) and
              matches[0].get("size_bytes") == len(raw), "SOURCE_ADMISSION_MISMATCH", relative)
        source_inputs.append({"path": relative, "sha256": sha256(raw),
                              "size_bytes": len(raw)})
    expected_names = {"start.s", "guest.c", "link.ld"}
    recipe_names = {Path(item["locator"]).name for item in source_recipe.get("sources", [])
                    if isinstance(item, dict) and "locator" in item}
    _need(recipe_names == expected_names, "SOURCE_RECIPE_SOURCE_SET")
    _need(probe.get("layout", {}).get("segments") == [
        list(x) for x in EXPECTED_LOADS], "PROBE_REPORT_LAYOUT")
    _need("ENTRY(_start)" in read_file("fixtures/game-probe/link.ld", 64 * 1024).decode("utf-8"),
          "LINKER_ENTRY")
    return {"admission_sha256": sha256(admission_data),
            "source_recipe_sha256": sha256(source_recipe_data),
            "probe_report_sha256": sha256(probe_data),
            "source_recipe": source_recipe, "probe_report": probe,
            "source_inputs": source_inputs}


def build_dol(data, parsed):
    header_size = DOL_HEADER_SIZE
    text = [s for s in parsed["segments"] if s["flags"] & 1 and s["file_size"]]
    data_segments = [s for s in parsed["segments"] if not (s["flags"] & 1) and s["file_size"]]
    bss_segments = [s for s in parsed["segments"] if s["file_size"] == 0 and s["memory_size"]]
    _need(len(text) <= 7 and len(data_segments) <= 11 and len(bss_segments) == 1,
          "DOL_SLOT_LIMIT")
    image = bytearray(header_size)
    sections = []
    file_offset = header_size
    for kind, segment_list, index_base, addr_base, size_base in (
            ("text", text, 0, 0x48, 0x90),
            ("data", data_segments, 7, 0x64, 0xAC)):
        for slot, seg in enumerate(segment_list):
            index = slot if kind == "text" else slot
            offset_field = (0 if kind == "text" else 0x1C) + 4 * slot
            struct.pack_into(">I", image, offset_field, file_offset)
            struct.pack_into(">I", image, addr_base + 4 * slot, seg["address"])
            struct.pack_into(">I", image, size_base + 4 * slot, seg["file_size"])
            payload = data[seg["file_offset"]:seg["file_offset"] + seg["file_size"]]
            _need(len(payload) == seg["file_size"], "ELF_SEGMENT_SHORT")
            image.extend(payload)
            sections.append({"kind": kind, "slot": index_base + index,
                             "elf_program_header": seg["index"],
                             "elf_file_offset": seg["file_offset"],
                             "guest_address": seg["address"],
                             "file_size": seg["file_size"],
                             "memory_size": seg["memory_size"],
                             "dol_file_offset": file_offset,
                             "sha256": sha256(payload)})
            file_offset += seg["file_size"]
    bss = bss_segments[0]
    struct.pack_into(">II", image, 0xD8, bss["address"], bss["memory_size"])
    struct.pack_into(">I", image, 0xE0, parsed["entry"])
    _need(len(image) <= MAX_CONTENT, "DOL_SIZE_LIMIT")
    return bytes(image), sections, bss


def decode_form(word):
    op = word >> 26
    if op == 14:
        return "addi"
    if op == 15:
        return "addis"
    if op == 24:
        return "ori"
    if op == 32:
        return "lwz"
    if op == 36:
        return "stw"
    if op == 37:
        return "stwu"
    if op == 40:
        return "lhz"
    if op == 44:
        return "sth"
    if op == 18:
        return "bl" if word & 1 else "b"
    return "unknown"


def _read_elf_word(data, parsed, pc):
    for seg in parsed["segments"]:
        if seg["address"] <= pc <= seg["address"] + seg["file_size"] - 4:
            return _u32(data, seg["file_offset"] + pc - seg["address"])
    refuse("STATIC_PC_NOT_FILE_BACKED", hex(pc))


def _dol_file_offset(parsed_segments, pc):
    for seg in parsed_segments:
        if seg["guest_address"] <= pc < seg["guest_address"] + seg["file_size"]:
            return seg["dol_file_offset"] + pc - seg["guest_address"]
    refuse("STATIC_PC_NOT_IN_DOL", hex(pc))


def _trace_linear(data, parsed, start, end):
    regs = {0: 0}
    operations = {}
    for pc in range(start, end, 4):
        word = _read_elf_word(data, parsed, pc)
        op = word >> 26
        rt = (word >> 21) & 31
        ra = (word >> 16) & 31
        immediate = word & 0xFFFF
        if immediate & 0x8000:
            immediate -= 0x10000
        if op in (14, 15):
            base = 0 if ra == 0 else regs.get(ra)
            value = None if base is None else (base + ((immediate << 16) if op == 15 else immediate)) & 0xFFFFFFFF
            if value is None:
                regs.pop(rt, None)
            else:
                regs[rt] = value
        elif op == 24:
            source = regs.get(rt)
            if source is None:
                regs.pop(ra, None)
            else:
                regs[ra] = source | (word & 0xFFFF)
        elif op in (32, 36, 37, 40, 44):
            base = 0 if ra == 0 else regs.get(ra)
            ea = None if base is None else (base + immediate) & 0xFFFFFFFF
            value = regs.get(rt)
            operations[pc] = {"form": decode_form(word), "word": word,
                              "address": ea, "value": value}
            if op == 37 and ea is not None:
                regs[ra] = ea
            if op in (32, 40):
                regs.pop(rt, None)
        elif op == 18 and word & 1:
            for reg in range(0, 13):
                regs.pop(reg, None)
        elif op == 31:
            pass
    return operations


def _source_line(source, needle):
    found = [index for index, line in enumerate(source.splitlines(), 1) if needle in line]
    _need(bool(found), "STATIC_SOURCE_ANCHOR", needle)
    return found[0]


CONTACT_SPECS = (
    {"name": "startup_dsp_register_0x5030", "pc": 0x80003108, "form": "sth",
     "boundary": "DSP interface window", "source_path": "fixtures/game-probe/start.s",
     "source_needle": "sth 4, 0x5030(3)", "expected_address": 0xCC005030,
     "expected_value": 1, "trace": "startup", "claim": "Project startup halfword write; register semantics are not hardware-qualified."},
    {"name": "startup_dsp_register_0x5032", "pc": 0x80003110, "form": "sth",
     "boundary": "DSP interface window", "source_path": "fixtures/game-probe/start.s",
     "source_needle": "sth 4, 0x5032(3)", "expected_address": 0xCC005032,
     "expected_value": 0x1400, "trace": "startup", "claim": "Project startup halfword write; register semantics are not hardware-qualified."},
    {"name": "startup_dsp_register_0x5036", "pc": 0x80003118, "form": "sth",
     "boundary": "DSP interface window", "source_path": "fixtures/game-probe/start.s",
     "source_needle": "sth 4, 0x5036(3)", "expected_address": 0xCC005036,
     "expected_value": 0x8001, "trace": "startup", "claim": "Project startup halfword write; register semantics are not hardware-qualified."},
    {"name": "si_outbuf_command", "pc": 0x80003AB0, "form": "stw",
     "boundary": "SI command/output buffer", "source_path": "fixtures/game-probe/guest.c",
     "source_needle": "SI[SI_OUTBUF0] = SI_COMMAND;", "expected_address": 0xCC006400,
     "expected_value": 0x00400300, "trace": "main", "claim": "Source assigns the fixed SI command to OUTBUF0."},
    {"name": "si_poll_configuration", "pc": 0x80003AB8, "form": "stw",
     "boundary": "SI polling configuration", "source_path": "fixtures/game-probe/guest.c",
     "source_needle": "SI[SI_POLL] = SI_POLL_VALUE;", "expected_address": 0xCC006430,
     "expected_value": 0x00200080, "trace": "main", "claim": "Source writes the fixed SI polling value."},
    {"name": "vi_first_register", "pc": 0x80003AC0, "form": "sth",
     "boundary": "VI timing/configuration", "source_path": "fixtures/game-probe/guest.c",
     "source_needle": "VI[0x00u / 2u] = 0x00c0u;", "expected_address": 0xCC002000,
     "expected_value": 0x00C0, "trace": "main", "claim": "First source-ordered VI halfword configuration write."},
    {"name": "software_xfb_first_word", "pc": 0x80003884, "form": "stwu",
     "boundary": "Software-rendered XFB in guest RAM", "source_path": "fixtures/game-probe/guest.c",
     "source_needle": "*output++ = 0x10801080u;", "expected_address": 0x80011000,
     "expected_value": 0x10801080, "trace": "render", "claim": "The project renderer stores directly to XFB RAM; this is not GX/EFB output.",
     "call_site": 0x80003B48, "call_target": 0x80003864},
    {"name": "ai_block_status_first_poll", "pc": 0x80003B6C, "form": "lhz",
     "boundary": "AI/DSP control status", "source_path": "fixtures/game-probe/guest.c",
     "source_needle": "if ((DSP_CSR & AI_BLOCK_STATUS) != 0u) {", "expected_address": 0xCC00500A,
     "expected_value": None, "trace": "main", "claim": "Conditional status poll precedes SI SISR polling in the source loop."},
    {"name": "ai_block_status_ack", "pc": 0x80003B78, "form": "sth",
     "boundary": "AI/DSP control status", "source_path": "fixtures/game-probe/guest.c",
     "source_needle": "DSP_CSR = 0x000cu;", "expected_address": 0xCC00500A,
     "expected_value": 0x000C, "trace": "main", "claim": "Conditional status acknowledgement; whether the condition occurs is unknown.",
     "condition": "AI block status bit is set"},
    {"name": "pcm_tone_first_word", "pc": 0x8000380C, "form": "stwu",
     "boundary": "PCM buffer in guest RAM", "source_path": "fixtures/game-probe/guest.c",
     "source_needle": "*output++ = ((u32)(u16)left << 16) | (u16)right;", "expected_address": 0x80011400,
     "expected_value": 0xFC000480, "trace": "tone", "claim": "Source-derived first packed PCM word; production depends on the later tone-state condition.",
     "call_site": 0x80003B88, "call_target": 0x80003800,
     "condition": "AI block status is set and tone_state equals 1"},
    {"name": "si_status_first_poll", "pc": 0x80003BCC, "form": "lwz",
     "boundary": "SI status/input readiness", "source_path": "fixtures/game-probe/guest.c",
     "source_needle": "if ((SI[SI_SISR] >> 29) == 1u) {", "expected_address": 0xCC006438,
     "expected_value": None, "trace": "main", "claim": "Source polls SISR after the AI/DSP status check."},
    {"name": "si_port0_input_high", "pc": 0x80003BF8, "form": "lwz",
     "boundary": "SI port-0 input buffer", "source_path": "fixtures/game-probe/guest.c",
     "source_needle": "const u32 high = SI[1];", "expected_address": 0xCC006404,
     "expected_value": None, "trace": "main", "claim": "First source-level read of the port-0 high input word."},
    {"name": "si_port0_input_low", "pc": 0x80003BFC, "form": "lwz",
     "boundary": "SI port-0 input buffer", "source_path": "fixtures/game-probe/guest.c",
     "source_needle": "const u32 low = SI[2];", "expected_address": 0xCC006408,
     "expected_value": None, "trace": "main", "claim": "Second source-level read of the port-0 low input word."},
)


def _contacts(data, parsed, dol, mapped_sections, validated_sources):
    startup_ops = _trace_linear(data, parsed, 0x80003100, 0x80003124)
    main_ops = _trace_linear(data, parsed, 0x80003A04, 0x80003C00)
    render_ops = _trace_linear(data, parsed, 0x80003864, 0x80003888)
    tone_ops = _trace_linear(data, parsed, 0x80003800, 0x80003810)
    traces = {"startup": startup_ops, "main": main_ops, "render": render_ops, "tone": tone_ops}
    source_text = {}
    for item in validated_sources:
        source_text[item["path"]] = read_file(item["path"], 64 * 1024).decode("utf-8")
    rows = []
    for order, spec in enumerate(CONTACT_SPECS, 1):
        word = _read_elf_word(data, parsed, spec["pc"])
        form = decode_form(word)
        _need(form == spec["form"], "STATIC_FORM_MISMATCH", spec["name"])
        operation = traces[spec["trace"]].get(spec["pc"])
        _need(operation is not None, "STATIC_OPERATION_MISSING", spec["name"])
        _need(operation["form"] == form and operation["address"] == spec["expected_address"],
              "STATIC_ADDRESS_MISMATCH", spec["name"])
        if spec["expected_value"] is not None:
            _need(operation["value"] is not None and
                  (operation["value"] & 0xFFFF if form == "sth" else operation["value"]) ==
                  spec["expected_value"], "STATIC_VALUE_MISMATCH", spec["name"])
        source_line = _source_line(source_text[spec["source_path"]], spec["source_needle"])
        row = {"order": order, "service": spec["name"], "boundary": spec["boundary"],
               "pc": hex(spec["pc"]), "dol_file_offset": hex(_dol_file_offset(mapped_sections, spec["pc"])),
               "instruction": {"word_be": f"{word:08x}", "form": form},
               "source_evidence": {"path": spec["source_path"], "line": source_line,
                                   "sha256": next(s["sha256"] for s in validated_sources
                                                  if s["path"] == spec["source_path"])},
               "statically_inferred_effect": spec["claim"],
               "effective_address": hex(spec["expected_address"]),
               "static_evidence": "DOL word decoded after ELF-to-DOL byte equivalence; source path/line is separately bound by digest.",
               "dynamic_order_and_success": "unknown until Phase 30/32 execution"}
        if spec["expected_value"] is not None:
            row["statically_inferred_value"] = hex(spec["expected_value"])
        if "call_site" in spec:
            call_pc = spec["call_site"]
            call_word = _read_elf_word(data, parsed, call_pc)
            _need(decode_form(call_word) == "bl", "STATIC_CALL_FORM", spec["name"])
            displacement = call_word & 0x03FFFFFC
            if displacement & 0x02000000:
                displacement -= 0x04000000
            target = displacement if call_word & 2 else call_pc + displacement
            _need(target == spec["call_target"], "STATIC_CALL_TARGET", spec["name"])
            row["call_site"] = {"pc": hex(call_pc),
                                "dol_file_offset": hex(_dol_file_offset(mapped_sections, call_pc)),
                                "word_be": f"{call_word:08x}", "target": hex(target)}
        if "condition" in spec:
            row["condition"] = spec["condition"]
        rows.append(row)
    return rows


def _decode_dol_sections(dol):
    """Decode the same 18 section fields consumed by src/dol.c, independently of the writer."""
    _need(DOL_HEADER_SIZE <= len(dol) <= MAX_CONTENT, "DOL_SIZE")
    sections = []
    for index in range(18):
        file_offset = _u32(dol, index * 4)
        address = _u32(dol, 0x48 + index * 4)
        file_size = _u32(dol, 0x90 + index * 4)
        if not file_size:
            continue
        _need(file_offset >= DOL_HEADER_SIZE, "DOL_SECTION_OFFSET")
        _need(file_offset <= len(dol) and file_size <= len(dol) - file_offset,
              "DOL_SECTION_FILE_RANGE")
        _need(address >= RAM_BASE and address - RAM_BASE <= RAM_SIZE and
              file_size <= RAM_SIZE - (address - RAM_BASE), "DOL_SECTION_GUEST_RANGE")
        kind = "text" if index < 7 else "data"
        slot = index if index < 7 else index - 7
        sections.append({"kind": kind, "slot": slot, "guest_address": address,
                         "file_size": file_size, "dol_file_offset": file_offset})

    file_ranges = sorted((section["dol_file_offset"],
                          section["dol_file_offset"] + section["file_size"]) for section in sections)
    guest_ranges = sorted((section["guest_address"],
                           section["guest_address"] + section["file_size"]) for section in sections)
    _need(all(left[1] <= right[0] for left, right in zip(file_ranges, file_ranges[1:])),
          "DOL_SECTION_FILE_OVERLAP")
    _need(all(left[1] <= right[0] for left, right in zip(guest_ranges, guest_ranges[1:])),
          "DOL_SECTION_GUEST_OVERLAP")
    return sections


def _verify_load_equivalence(elf, parsed, dol, sections, bss):
    header_sections = _decode_dol_sections(dol)
    text_segments = [s for s in parsed["segments"] if s["flags"] & 1 and s["file_size"]]
    data_segments = [s for s in parsed["segments"] if not (s["flags"] & 1) and s["file_size"]]
    expected_sections = text_segments + data_segments
    _need(len(header_sections) == len(expected_sections), "DOL_SECTION_COUNT")
    verified_sections = []
    for mapped, segment in zip(header_sections, expected_sections):
        expected_kind = "text" if segment["flags"] & 1 else "data"
        expected_slot = sum(1 for previous in expected_sections[:len(verified_sections)]
                            if ("text" if previous["flags"] & 1 else "data") == expected_kind)
        _need(mapped["kind"] == expected_kind and mapped["slot"] == expected_slot and
              mapped["guest_address"] == segment["address"] and
              mapped["file_size"] == segment["file_size"], "DOL_SECTION_MAPPING")
        payload = dol[mapped["dol_file_offset"]:mapped["dol_file_offset"] + mapped["file_size"]]
        source = elf[segment["file_offset"]:segment["file_offset"] + segment["file_size"]]
        _need(payload == source and sha256(payload) == sha256(source), "DOL_LOAD_BYTES")
        verified_sections.append({
            "kind": expected_kind, "slot": expected_slot,
            "elf_program_header": segment["index"],
            "elf_file_offset": segment["file_offset"],
            "guest_address": mapped["guest_address"],
            "file_size": mapped["file_size"],
            "memory_size": segment["memory_size"],
            "dol_file_offset": mapped["dol_file_offset"],
            "sha256": sha256(payload),
        })
    _need(sections == verified_sections, "DOL_BUILDER_MAP_MISMATCH")
    bss_address, bss_size = struct.unpack_from(">II", dol, 0xD8)
    entry = _u32(dol, 0xE0)
    _need((bss_address, bss_size) == (bss["address"], bss["memory_size"]), "DOL_BSS_MISMATCH")
    _need(entry == parsed["entry"], "DOL_ENTRY_MISMATCH")
    _need(all(s["file_size"] == 0 or s["memory_size"] == s["file_size"]
              for s in parsed["segments"]), "DOL_ZERO_FILL_UNSUPPORTED")
    return ({"file_backed_bytes_identical": True,
             "bss_zero_fill": {"address": hex(bss_address), "size_bytes": bss_size,
                               "elf_filesz": 0, "elf_memsz": bss_size,
                               "dol_bss_matches": True,
                               "loader_contract": "src/load_plan.h gc_plan_add with files=0 and memory=bss_size"},
             "entry_matches": hex(entry), "runtime_execution_performed": False},
            verified_sections)


def _build_outputs(elf, parsed, source_info):
    dol, sections, bss = build_dol(elf, parsed)
    equivalence, header_sections = _verify_load_equivalence(elf, parsed, dol, sections, bss)
    probe = source_info["probe_report"]
    static_functions = {}
    for name, function in probe["functions"].items():
        static_functions[name] = {"address": hex(function["address"]),
                                  "end_exclusive": hex(function["end"]),
                                  "word_count": function["words"],
                                  "instruction_forms": function["forms"],
                                  "source": function["source"]}
    contacts = _contacts(elf, parsed, dol, header_sections, source_info["source_inputs"])
    converter_data = read_file("tools/build_game_dol.py", 1024 * 1024)
    recipe = {
        "schema": "gamecubicle.game-dol-recipe.v1",
        "input": {"path": INPUT, "sha256": sha256(elf), "size_bytes": len(elf),
                  "admission_sha256": source_info["admission_sha256"]},
        "source_recipe": {"path": "fixtures/game/recipe.json",
                           "sha256": source_info["source_recipe_sha256"],
                           "profile": source_info["source_recipe"]["profile"],
                           "source_revision": "working-tree-extension-of-151871b68dedc12340b3d255cc95bec4682833ac"},
        "producer_lineage": {
            "guest_build_recipe": source_info["source_recipe"]["argv"],
            "authenticated_toolchain": source_info["source_recipe"]["toolchain"],
            "toolchain_execution_for_conversion": False,
            "compiler_execution_for_conversion": False,
            "runtime": "none", "linked_libraries": []},
        "converter": {"path": "tools/build_game_dol.py", "version": "1",
                      "sha256": sha256(converter_data),
                      "implementation": "Python standard library only"},
        "output": {"path": "fixtures/game/fixture.dol", "sha256": sha256(dol),
                   "size_bytes": len(dol), "local_use": "local validation/replay/qualification in this workspace",
                   "redistribution": "not authorized; no permission is granted by this admission"},
        "commands": {"generate": "python3 -I tools/build_game_dol.py --generate",
                     "check": "python3 -I tools/build_game_dol.py --check",
                     "self_test": "python3 -I tools/build_game_dol.py --self-test"},
    }
    map_record = {
        "schema": "gamecubicle.game-dol-map.v1",
        "input_sha256": sha256(elf), "dol_sha256": sha256(dol),
        "dol_size_bytes": len(dol), "entry": hex(parsed["entry"]),
        "elf_program_headers": parsed["segments"],
        "dol_sections": header_sections,
        "bss": {"elf_program_header": bss["index"], "address": hex(bss["address"]),
                "file_size": bss["file_size"], "memory_size": bss["memory_size"],
                "dol_header_address": hex(_u32(dol, 0xD8)), "dol_header_size": _u32(dol, 0xDC)},
        "equivalence": equivalence,
        "static_instruction_forms": {"source_report": "fixtures/game-probe/probe-report.json",
                                      "source_report_sha256": source_info["probe_report_sha256"],
                                      "report_candidate_sha256": probe["candidate"]["sha256"],
                                      "functions": static_functions,
                                      "evidence_class": "static ELF report reused only after byte-equivalence proof"},
        "static_first_contact_services": {
            "ordering_basis": "project source order and the statically reviewed direct call path; not dynamic execution evidence",
            "runtime_and_link_boundary": {
                "linker_script": "fixtures/game-probe/link.ld",
                "linker_script_sha256": next(s["sha256"] for s in source_info["source_inputs"] if s["path"].endswith("link.ld")),
                "startup": "fixtures/game-probe/start.s",
                "guest_runtime": "none", "linked_libraries": [], "undefined_helpers": False,
                "hardware_accuracy_claim": False},
            "services": contacts,
            "gx_or_efb_claim": False,
            "dynamic_order_and_service_success": "unknown; must be observed in later bounded phase execution"},
        "fixture_scope": {"project_authored_guest": True, "third_party_compatibility": False,
                          "local_only": True, "publication_or_redistribution_authorized": False},
    }
    return {"dol": dol,
            "recipe": (json.dumps(recipe, indent=2, sort_keys=True) + "\n").encode("utf-8"),
            "map": (json.dumps(map_record, indent=2, sort_keys=True) + "\n").encode("utf-8")}


def _fresh_conversion(elf):
    parsed = parse_elf(elf)
    source_info = verify_admitted_input(elf)
    outputs = _build_outputs(elf, parsed, source_info)
    with tempfile.TemporaryDirectory(prefix="gamecubicle-dol-") as scratch:
        base = Path(scratch)
        for name, key in OUTPUTS.items():
            (base / Path(name).name).write_bytes(outputs[key])
        return {key: (base / Path(name).name).read_bytes() for name, key in OUTPUTS.items()}


def _reproducible_outputs(elf):
    first = _fresh_conversion(elf)
    second = _fresh_conversion(elf)
    _need(first == second, "DOL_NONDETERMINISTIC_OUTPUT")
    return first


def _write_outputs(artifacts):
    created = []
    try:
        for relative, key in OUTPUTS.items():
            write_exclusive(relative, artifacts[key])
            created.append(relative)
    except Exception:
        for relative in reversed(created):
            parent, name = _open_parent(relative)
            try:
                os.unlink(name, dir_fd=parent)
            finally:
                os.close(parent)
        raise


def _check_outputs(elf):
    expected = _reproducible_outputs(elf)
    for relative, key in OUTPUTS.items():
        current = read_file(relative, MAX_CONTENT)
        _need(current == expected[key], "GENERATED_ARTIFACT_MISMATCH", relative)
    return expected


def _expect_refusal(name, expected_code, callback):
    try:
        callback()
    except Refusal as exc:
        _need(exc.code == expected_code, "SELF_TEST_WRONG_REFUSAL", name + ":" + exc.code)
        return
    refuse("SELF_TEST_ACCEPTED_INVALID", name)


def self_test():
    elf = read_file(INPUT, MAX_CONTENT)
    parsed = parse_elf(elf)
    _need(parsed["entry"] == 0x80003100 and len(parsed["segments"]) == 3,
          "SELF_TEST_VALID_ELF")
    _need(_u32(elf, 0x34) == 1, "SELF_TEST_ELF_HEADER")
    dol, sections, bss = build_dol(elf, parsed)
    _equivalence, header_sections = _verify_load_equivalence(elf, parsed, dol, sections, bss)
    _need(header_sections == sections, "SELF_TEST_HEADER_SECTION_MAP")
    changed_header = bytearray(dol)
    struct.pack_into(">I", changed_header, 0, 0)
    _expect_refusal("emitted DOL header offset", "DOL_SECTION_OFFSET",
                    lambda: _verify_load_equivalence(elf, parsed, bytes(changed_header), sections, bss))

    invalid_cases = []
    bad = bytearray(elf); bad[0] = 0
    invalid_cases.append(("magic", "ELF_MAGIC", bad))
    bad = bytearray(elf); bad[4] = 2
    invalid_cases.append(("class", "ELF_IDENTITY", bad))
    bad = bytearray(elf); struct.pack_into(">H", bad, 18, 3)
    invalid_cases.append(("machine", "ELF_HEADER_UNSUPPORTED", bad))
    bad = bytearray(elf); struct.pack_into(">I", bad, 52 + 4, 0xFFFFFFF0)
    invalid_cases.append(("segment extent", "ELF_SEGMENT_EXTENT", bad))
    bad = bytearray(elf); struct.pack_into(">I", bad, 52 + 20, 1)
    invalid_cases.append(("filesz greater than memsz", "ELF_FILESZ_GT_MEMSZ", bad))
    bad = bytearray(elf); struct.pack_into(">I", bad, 52 + 24, 0x80000000)
    invalid_cases.append(("invalid flags", "ELF_FLAGS", bad))
    bad = bytearray(elf); struct.pack_into(">I", bad, 24, 0x80011000)
    invalid_cases.append(("non executable entry", "ELF_ENTRY_NOT_EXECUTABLE", bad))
    bad = bytearray(elf); struct.pack_into(">I", bad, 52 + 32 + 8, 0x80003110)
    struct.pack_into(">I", bad, 52 + 32 + 12, 0x80003110)
    invalid_cases.append(("overlap", "ELF_LAYOUT_NOT_ADMITTED", bad))
    bad = bytearray(elf); struct.pack_into(">I", bad, 2208 + 4 * 40 + 4, 4)
    invalid_cases.append(("relocation section", "ELF_RELOCATION_OR_DYNAMIC", bad))
    with tempfile.TemporaryDirectory(prefix="gamecubicle-dol-selftest-") as scratch:
        for label, expected, mutated in invalid_cases:
            target = Path(scratch) / (label.replace(" ", "-") + ".out")
            _expect_refusal(label, expected, lambda m=mutated: parse_elf(bytes(m)))
            _need(not target.exists(), "SELF_TEST_INVALID_OUTPUT_CREATED", label)
        root = Path(scratch)
        (root / "fixtures" / "game").mkdir(parents=True)
        real = root / "real.elf"
        real.write_bytes(elf)
        (root / "fixtures" / "game" / "fixture.elf").symlink_to(real)
        saved_root = ROOT
        try:
            globals()["ROOT"] = root
            _expect_refusal("symlink input", "PATH_SYMLINK_OR_PARENT",
                            lambda: read_file(INPUT, MAX_CONTENT))
            (root / INPUT).unlink()
            os.mkfifo(root / INPUT)
            _expect_refusal("fifo input", "INPUT_NOT_REGULAR",
                            lambda: read_file(INPUT, MAX_CONTENT))
            outside = root / "outside"
            outside.mkdir()
            (root / "fixtures-link").symlink_to(outside, target_is_directory=True)
            _expect_refusal("symlinked output parent", "PATH_SYMLINK_OR_PARENT",
                            lambda: write_exclusive("fixtures-link/out.bin", b"x"))
            _need(not (outside / "out.bin").exists(), "SELF_TEST_SYMLINK_OUTPUT_CREATED")
        finally:
            globals()["ROOT"] = saved_root
    print("PASS: bounded ELF parser, DOL-header mutation refusal, malformed-layout refusals, symlink refusals, and no-output invalid-input controls")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--generate", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    elf = read_file(INPUT, MAX_CONTENT)
    verify_admitted_input(elf)
    parse_elf(elf)
    if args.generate:
        artifacts = _reproducible_outputs(elf)
        _write_outputs(artifacts)
        print("PASS: generated exact local-only DOL, recipe, and static map")
        return
    _check_outputs(elf)
    print("PASS: exact DOL mapping, static report, and isolated reproducibility check")


if __name__ == "__main__":
    try:
        main()
    except Refusal as exc:
        print("FAIL: " + str(exc), file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, KeyError, TypeError, struct.error) as exc:
        print("FAIL: DOL_CONVERSION_ERROR: " + str(exc), file=sys.stderr)
        sys.exit(1)
