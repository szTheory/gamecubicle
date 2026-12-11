#!/usr/bin/env python3
"""Materialize admitted game bytes and source-only replay expectations for a C test."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
ELF_PATH = "fixtures/game/fixture.elf"
DOL_PATH = "fixtures/game/fixture.dol"
DOL_SIZE = 1812
DOL_SHA256 = "25c0a73d7db0ce7d56746d9474937240ac07cad25dab9e4a32312b013caaaf4e"
ADMISSION_PATH = "fixtures/game/admission.json"
ELF_SIZE = 2488
ELF_SHA256 = "9322f395666c1aff24fd88eda1585c44d7deb7d12c70fc23931c00f648061bb6"
HEADER_CAP = 64 * 1024
EXPECTATION_SIZE = 22_176
OBSERVATION_SIZE = 21_944
OBSERVATION_ROW_SIZE = 976
PCM_BYTES = 7_296
REFERENCE_TIMEOUT = 30

sys.path.insert(0, str(Path(__file__).absolute().parent))
import game_inputs
import game_reference


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def c_string(value: str) -> str:
    require(type(value) is str and value and all(0x20 <= ord(ch) <= 0x7e for ch in value),
            "invalid C string value")
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'


def checked_rows():
    """Run the independent frozen gate before reading oracle/tape values for output."""
    try:
        result = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools/game_reference.py"), "--check"],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, timeout=REFERENCE_TIMEOUT, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("frozen source reference check could not complete") from exc
    require(result.returncode == 0 and len(result.stdout) <= 8192 and
            result.stdout.startswith(b"GAME_REF_FROZEN_PASS "),
            "frozen source reference check failed")

    contract, tape = game_reference._load_inputs()
    computed = game_reference._check_comparison()
    return contract, tape, computed


def fixture_bytes() -> bytes:
    data = game_inputs.read_regular(ELF_PATH, ELF_SIZE)
    require(len(data) == ELF_SIZE and hashlib.sha256(data).hexdigest() == ELF_SHA256,
            "admitted ELF identity differs")
    admission = game_inputs.strict_json(game_inputs.read_regular(ADMISSION_PATH, 512 * 1024))
    entries = admission.get("entries") if type(admission) is dict else None
    products = [entry for entry in entries if type(entry) is dict and
                entry.get("role") == "admitted_game_product" and entry.get("locator") == ELF_PATH] \
        if type(entries) is list else []
    require(len(products) == 1 and products[0].get("size_bytes") == ELF_SIZE and
            products[0].get("sha256") == ELF_SHA256,
            "admission does not bind the expected ELF")
    return data


def render_header(elf: bytes, contract, tape, computed) -> bytes:
    checkpoints = computed.get("checkpoints") if type(computed) is dict else None
    events = tape.get("events") if type(tape) is dict else None
    tape_checkpoints = tape.get("checkpoints") if type(tape) is dict else None
    words = contract.get("mailbox", {}).get("words") if type(contract) is dict else None
    require(type(checkpoints) is list and len(checkpoints) == 15 and
            type(tape_checkpoints) is list and len(tape_checkpoints) == 15,
            "invalid checkpoint count")
    require(type(events) is list and len(events) == 14 and
            type(words) is list and len(words) == 10,
            "invalid tape or mailbox width")

    rows = ["/* Generated from the admitted Phase 26 ELF and frozen source oracle. */",
            "#ifndef GC_GAME_REPLAY_FIXTURE_H", "#define GC_GAME_REPLAY_FIXTURE_H",
            "#include <stdint.h>", f"#define GAME_FIXTURE_SIZE {len(elf)}u",
            "static const unsigned char game_fixture[GAME_FIXTURE_SIZE] = {"]
    rows.extend("    " + ", ".join(f"0x{byte:02x}" for byte in elf[index:index + 12]) + ","
                for index in range(0, len(elf), 12))
    rows.extend(("};", "struct game_checkpoint { const char *name; uint64_t tick; uint32_t words[10]; };",
                 "static const char *const game_word_names[10] = {" +
                 ", ".join(c_string(name) for name in words) + "};",
                 "static const struct game_checkpoint game_checkpoints[15] = {"))
    for index, (oracle_row, tape_row) in enumerate(zip(checkpoints, tape_checkpoints)):
        name = game_reference.CHECKPOINT_NAMES[index]
        require(type(oracle_row) is dict and type(tape_row) is dict and
                oracle_row.get("name") == name and tape_row.get("name") == name and
                type(oracle_row.get("tick")) is int and oracle_row["tick"] == tape_row.get("tick"),
                f"checkpoint {index} differs between tape and oracle")
        mailbox = oracle_row.get("mailbox")
        values = mailbox.get("words") if type(mailbox) is dict else None
        require(type(values) is list and len(values) == 10 and
                all(type(value) is int and 0 <= value <= 0xffffffff for value in values),
                f"checkpoint {name} has invalid mailbox words")
        row = ", ".join(f"UINT32_C(0x{value:08x})" for value in values)
        rows.append(f"    {{{c_string(name)}, UINT64_C({oracle_row['tick']}), {{{row}}}}},")
    rows.extend(("};", "struct game_sample { uint32_t index; uint64_t tick; int32_t stick_x; uint32_t a_pressed; };",
                 "static const struct game_sample game_samples[14] = {"))
    for index, event in enumerate(events, 1):
        require(type(event) is dict and event.get("sample") == index and
                type(event.get("tick")) is int and type(event.get("stick_x")) is int and
                type(event.get("a_pressed")) is bool and event.get("port") == 0 and
                event.get("connected") is True,
                f"sample {index} has invalid literal fields")
        rows.append(f"    {{{index}u, UINT64_C({event['tick']}), {event['stick_x']}, "
                    f"{1 if event['a_pressed'] else 0}u}},")
    rows.extend(("};", "#endif", ""))
    data = "\n".join(rows).encode("ascii")
    require(len(data) <= HEADER_CAP, "generated header exceeds its size cap")
    return data


def render_dol_header(dol: bytes, contract, tape, computed) -> bytes:
    """Serialize the admitted DOL and the small, source-frozen Phase 30 prefix."""
    require(len(dol) == DOL_SIZE and hashlib.sha256(dol).hexdigest() == DOL_SHA256,
            "admitted DOL identity differs")
    admission = game_inputs.strict_json(game_inputs.read_regular("fixtures/game/dol-admission.json", 512 * 1024))
    entries = admission.get("entries") if type(admission) is dict else None
    products = [row for row in entries if type(row) is dict and
                row.get("role") == "exact_local_dol_output" and row.get("path") == DOL_PATH] \
        if type(entries) is list else []
    require(len(products) == 1 and products[0].get("size_bytes") == DOL_SIZE and
            products[0].get("sha256") == DOL_SHA256,
            "admission does not bind the expected DOL")
    mapping = game_inputs.strict_json(game_inputs.read_regular("fixtures/game/dol-map.json", 64 * 1024))
    sections = mapping.get("dol_sections") if type(mapping) is dict else None
    require(mapping.get("entry") == "0x80003100" and type(sections) is list and len(sections) == 2,
            "admitted DOL section map differs")
    bss = mapping.get("bss")
    require(type(bss) is dict and bss.get("address") == "0x80011000" and
            bss.get("file_size") == 0 and bss.get("memory_size") == 1320,
            "admitted DOL BSS map differs")
    contract, tape = game_reference._load_inputs()
    checkpoints = computed.get("checkpoints") if type(computed) is dict else None
    events = tape.get("events") if type(tape) is dict else None
    words = contract.get("mailbox", {}).get("words") if type(contract) is dict else None
    require(type(checkpoints) is list and len(checkpoints) == 15 and
            type(events) is list and len(events) == 14 and type(words) is list and len(words) == 10,
            "invalid source-frozen DOL expectation")
    expected_event_ticks = (8_138_100, 8_879_412, 9_620_724, 10_362_036)
    require(tuple(event.get("tick") for event in events[:4] if type(event) is dict) == expected_event_ticks and
            tuple(row.get("name") for row in checkpoints[:5] if type(row) is dict) ==
            ("boot", "start", "miss", "restart", "return_one"),
            "source-frozen DOL tape prefix differs")
    boot = checkpoints[0]
    require(boot.get("name") == "boot" and boot.get("tick") == 8_108_100 and
            type(boot.get("mailbox")) is dict and type(boot.get("field")) is dict,
            "source boot checkpoint differs")
    mailbox = boot["mailbox"].get("words")
    field = boot["field"]
    pixels_hex = field.get("yuyv_hex")
    audio = computed.get("audio") if type(computed) is dict else None
    audio_blocks = audio.get("blocks") if type(audio) is dict else None
    first_audio = audio_blocks[0] if type(audio_blocks) is list and audio_blocks else None
    require(type(first_audio) is dict and first_audio.get("capture_tick") == 80946 and
            first_audio.get("first_frame_tick") == 10134 and first_audio.get("serial_start") == 0 and
            first_audio.get("serial_end") == 8 and first_audio.get("source_kind") == "PCM",
            "source-frozen first DOL audio block differs")
    require(type(mailbox) is list and len(mailbox) == 10 and type(pixels_hex) is str and
            len(pixels_hex) == 1536 and all(ch in "0123456789abcdef" for ch in pixels_hex),
            "invalid boot mailbox or XFB field")
    rows = ["/* Generated from the exact admitted Phase 29 DOL and source-only Phase 30 oracle. */",
            "#ifndef GC_GAME_DOL_FIXTURE_H", "#define GC_GAME_DOL_FIXTURE_H", "#include <stdint.h>",
            f"#define GAME_DOL_SIZE {len(dol)}u", "static const unsigned char game_dol[GAME_DOL_SIZE] = {"]
    rows.extend("    " + ", ".join(f"0x{byte:02x}" for byte in dol[index:index + 12]) + ","
                for index in range(0, len(dol), 12))
    rows.extend(("};", "struct game_dol_section { uint32_t offset, address, size; };",
                 "static const struct game_dol_section game_dol_sections[2] = {"))
    for section in sections:
        require(type(section) is dict and all(type(section.get(k)) is int for k in
                ("dol_file_offset", "guest_address", "file_size", "memory_size")) and
                section["file_size"] == section["memory_size"], "invalid DOL section row")
        rows.append(f"    {{{section['dol_file_offset']}u, UINT32_C(0x{section['guest_address']:08x}), {section['file_size']}u}},")
    rows.extend(("};", "#define GAME_DOL_BSS_ADDRESS UINT32_C(0x80011000)",
                 "#define GAME_DOL_BSS_SIZE UINT32_C(1320)",
                 "static const uint32_t game_dol_boot_mailbox[10] = {" +
                 ", ".join(f"UINT32_C(0x{value:08x})" for value in mailbox) + "};",
                 "static const char *const game_dol_word_names[10] = {" +
                 ", ".join(c_string(name) for name in words) + "};",
                 f"#define GAME_DOL_BOOT_TICK UINT64_C({boot['tick']})",
                 f"enum {{ GAME_DOL_BOOT_FIELD_BYTES = {field['required_bytes']}u }};",
                 f"#define GAME_DOL_FIRST_CAPTURE_TICK UINT64_C({first_audio['capture_tick']})",
                 f"#define GAME_DOL_FIRST_PCM_TICK UINT64_C({first_audio['first_frame_tick']})",
                 "#define GAME_DOL_FIRST_AUDIO_SOURCE UINT32_C(1)",
                 "#define GAME_DOL_FIRST_AUDIO_END_SERIAL UINT64_C(8)",
                 "static const unsigned char game_dol_boot_xfb[GAME_DOL_BOOT_FIELD_BYTES] = {"))
    pixels = bytes.fromhex(pixels_hex)
    rows.extend("    " + ", ".join(f"0x{byte:02x}" for byte in pixels[index:index + 12]) + ","
                for index in range(0, len(pixels), 12))
    rows.extend(("};", "struct game_dol_event { uint64_t tick; int32_t stick_x; uint32_t a_pressed; };",
                 "static const struct game_dol_event game_dol_events[4] = {"))
    for event in events[:4]:
        require(type(event) is dict and event.get("port") == 0 and event.get("connected") is True,
                "invalid literal DOL tape event")
        rows.append(f"    {{UINT64_C({event['tick']}), {event['stick_x']}, {1 if event['a_pressed'] else 0}u}},")
    rows.extend(("};", "struct game_dol_checkpoint { const char *name; uint64_t tick; uint32_t words[10];",
                 "    uint32_t width, height, stride_bytes, required_bytes, parity; uint64_t serial;",
                 "    uint32_t motor, generation; uint64_t change_tick; unsigned char field[768]; };",
                 "static const struct game_dol_checkpoint game_dol_checkpoints[5] = {"))
    for row in checkpoints[:5]:
        field_row = row.get("field") if type(row) is dict else None
        mailbox_row = row.get("mailbox") if type(row) is dict else None
        pad_row = row.get("pad_output") if type(row) is dict else None
        pixels = field_row.get("yuyv_hex") if type(field_row) is dict else None
        words_row = mailbox_row.get("words") if type(mailbox_row) is dict else None
        require(type(field_row) is dict and type(words_row) is list and len(words_row) == 10 and
                type(pad_row) is dict and type(pixels) is str and len(pixels) == 1536 and
                all(ch in "0123456789abcdef" for ch in pixels),
                "invalid source-frozen DOL checkpoint")
        pixel_bytes = bytes.fromhex(pixels)
        require(len(pixel_bytes) == 768 and field_row.get("format") == "YUYV422",
                "invalid source-frozen DOL field")
        rows.append("    {" + c_string(row["name"]) + f", UINT64_C({row['tick']}), {{" +
                    ", ".join(f"UINT32_C(0x{value:08x})" for value in words_row) + "}, " +
                    ", ".join(f"{field_row[key]}u" for key in
                              ("width", "height", "stride_bytes", "required_bytes", "parity")) +
                    f", UINT64_C({field_row['serial']}), {pad_row['motor']}u, {pad_row['generation']}u, " +
                    f"UINT64_C({pad_row['change_tick']}), {{")
        rows.extend("        " + ", ".join(f"0x{byte:02x}" for byte in pixel_bytes[index:index + 12]) + ","
                    for index in range(0, len(pixel_bytes), 12))
        rows.append("    }},")
    rows.extend(("};", "#endif", ""))
    data = "\n".join(rows).encode("ascii")
    require(len(data) <= HEADER_CAP, "generated DOL header exceeds its size cap")
    return data


def render_expectations(contract, tape, computed) -> bytes:
    """Serialize the independent tape and complete output oracle in fixed-width BE form."""
    checkpoints = computed.get("checkpoints") if type(computed) is dict else None
    tape_checkpoints = tape.get("checkpoints") if type(tape) is dict else None
    events = tape.get("events") if type(tape) is dict else None
    mailbox = contract.get("mailbox") if type(contract) is dict else None
    words = mailbox.get("words") if type(mailbox) is dict else None
    audio = computed.get("audio") if type(computed) is dict else None
    require(type(checkpoints) is list and len(checkpoints) == 15 and
            type(tape_checkpoints) is list and len(tape_checkpoints) == 15 and
            type(events) is list and len(events) == 14 and
            type(words) is list and len(words) == 10 and type(audio) is dict,
            "invalid frozen tape or observation inventory")

    tape_bytes = bytearray()
    for index, event in enumerate(events, 1):
        require(type(event) is dict and event.get("sample") == index and
                type(event.get("tick")) is int and type(event.get("stick_x")) is int and
                type(event.get("a_pressed")) is bool and event.get("port") == 0 and
                event.get("connected") is True and -128 <= event["stick_x"] <= 127,
                f"sample {index} has invalid literal fields")
        tape_bytes.extend(struct.pack(">QiI", event["tick"], event["stick_x"],
                                1 if event["a_pressed"] else 0))
    require(len(tape_bytes) == 224, "serialized tape has an invalid width")

    pcm_hex = audio.get("pcm_be_hex")
    require(type(pcm_hex) is str and len(pcm_hex) == PCM_BYTES * 2 and
            all(ch in "0123456789abcdef" for ch in pcm_hex), "invalid frozen PCM stream")
    pcm = bytes.fromhex(pcm_hex)
    require(len(pcm) == PCM_BYTES, "frozen PCM width differs")

    payload = bytearray(b"GCOBS001")
    total_frames = 0
    expected_generation = audio.get("generation")
    expected_rate = audio.get("rate_numerator")
    expected_ticks_per_frame = audio.get("ticks_per_frame")
    stream_first_tick = audio.get("first_frame_tick")
    require(all(type(value) is int for value in
                (expected_generation, expected_rate, expected_ticks_per_frame, stream_first_tick)) and
            expected_generation == 1 and expected_rate == 486_000_000 and
            expected_ticks_per_frame == 10_116 and stream_first_tick == 10_134,
            "frozen audio model differs")

    for index, (row, tape_row) in enumerate(zip(checkpoints, tape_checkpoints)):
        name = game_reference.CHECKPOINT_NAMES[index]
        require(type(row) is dict and type(tape_row) is dict and row.get("name") == name and
                tape_row.get("name") == name and type(row.get("tick")) is int and
                row["tick"] == tape_row.get("tick"), f"checkpoint {index} differs from the tape")
        row_bytes = bytearray(struct.pack(">Q", row["tick"]))

        mailbox_row = row.get("mailbox")
        mailbox_words = mailbox_row.get("words") if type(mailbox_row) is dict else None
        require(type(mailbox_words) is list and len(mailbox_words) == len(words) and
                all(type(value) is int and 0 <= value <= 0xffffffff for value in mailbox_words),
                f"checkpoint {name} has invalid mailbox words")
        row_bytes.extend(struct.pack(">10I", *mailbox_words))

        field = row.get("field")
        require(type(field) is dict and field.get("format") == "YUYV422" and
                field.get("serial") == index + 1 and field.get("width") == 32 and
                field.get("height") == 12 and field.get("stride_bytes") == 64 and
                field.get("required_bytes") == 768 and field.get("parity") == index % 2,
                f"checkpoint {name} has invalid video metadata")
        field_data_hex = field.get("yuyv_hex")
        require(type(field_data_hex) is str and len(field_data_hex) == 1536 and
                all(ch in "0123456789abcdef" for ch in field_data_hex),
                f"checkpoint {name} has invalid video bytes")
        field_data = bytes.fromhex(field_data_hex)
        row_bytes.extend(struct.pack(">7I", 0, 1, field["width"], field["height"],
                                     field["stride_bytes"], field["required_bytes"], field["parity"]))
        row_bytes.extend(struct.pack(">2Q", field["serial"], row["tick"]))
        row_bytes.extend(field_data)

        audio_row = row.get("audio")
        require(type(audio_row) is dict and audio_row.get("generation") == expected_generation and
                type(audio_row.get("serial_start")) is int and type(audio_row.get("serial_end")) is int and
                0 <= audio_row["serial_start"] <= audio_row["serial_end"] <= 1_824,
                f"checkpoint {name} has invalid audio cursor values")
        frames = audio_row["serial_end"] - audio_row["serial_start"]
        require(frames <= 800 and audio_row["serial_start"] == total_frames,
                f"checkpoint {name} audio range is discontinuous or too large")
        first_tick = stream_first_tick + audio_row["serial_start"] * expected_ticks_per_frame if frames else 0
        row_bytes.extend(struct.pack(">I4Q", 16_384, expected_generation, 0,
                                     audio_row["serial_end"], 0))
        row_bytes.extend(struct.pack(">5I", frames, 1 if frames else 0,
                                     expected_rate if frames else 0,
                                     expected_ticks_per_frame if frames else 0, 0))
        row_bytes.extend(struct.pack(">4Q", audio_row["serial_start"], first_tick,
                                    audio_row["serial_end"], 0))
        total_frames += frames

        rumble = row.get("pad_output")
        require(type(rumble) is dict and rumble.get("port") == 0 and
                type(rumble.get("motor")) is int and 0 <= rumble["motor"] <= 2 and
                type(rumble.get("generation")) is int and 0 <= rumble["generation"] <= 0xffffffff and
                type(rumble.get("change_tick")) is int and 0 <= rumble["change_tick"] <= row["tick"],
                f"checkpoint {name} has invalid rumble state")
        row_bytes.extend(struct.pack(">2I2QI", rumble["port"], rumble["motor"],
                                    rumble["generation"], rumble["change_tick"], 0))
        require(len(row_bytes) == OBSERVATION_ROW_SIZE,
                f"checkpoint {name} serialized width differs")
        payload.extend(row_bytes)

    require(total_frames == 1_824 and len(payload) == 8 + 15 * OBSERVATION_ROW_SIZE,
            "serialized checkpoint or PCM count differs")
    payload.extend(pcm)
    require(len(payload) == OBSERVATION_SIZE, "serialized observation payload width differs")
    output = b"GCEXP001" + tape_bytes + payload
    require(len(output) == EXPECTATION_SIZE, "serialized expectation file width differs")
    return output


def publish(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    require(not path.is_symlink() and (not path.exists() or path.is_file()),
            "generated output is not a regular file")
    fd, temp_name = tempfile.mkstemp(prefix=".game-replay-", dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, path)
    except OSError:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


def main() -> int:
    parser = argparse.ArgumentParser()
    output_group = parser.add_mutually_exclusive_group(required=True)
    output_group.add_argument("--out-header")
    output_group.add_argument("--out-expectations")
    output_group.add_argument("--out-dol-header")
    args = parser.parse_args()
    try:
        contract, tape, computed = checked_rows()
        if args.out_header:
            elf = fixture_bytes()
            require(contract["mailbox"]["virtual_address"] == 0x80011500,
                    "unexpected mailbox address")
            output = render_header(elf, contract, tape, computed)
            publish(Path(args.out_header), output)
            print(f"GAME_REPLAY_MATERIALIZE_PASS bytes={len(elf)} checkpoints=15 samples=14 header={len(output)}")
        elif args.out_expectations:
            fixture_bytes()
            require(contract["mailbox"]["virtual_address"] == 0x80011500,
                    "unexpected mailbox address")
            output = render_expectations(contract, tape, computed)
            publish(Path(args.out_expectations), output)
            print(f"GAME_REPLAY_EXPECTATIONS_PASS bytes={len(output)} checkpoints=15 pcm_bytes={PCM_BYTES}")
        else:
            dol = game_inputs.read_regular(DOL_PATH, DOL_SIZE)
            output = render_dol_header(dol, contract, tape, computed)
            publish(Path(args.out_dol_header), output)
            print(f"GAME_DOL_MATERIALIZE_PASS bytes={len(dol)} checkpoints=5 header={len(output)}")
        return 0
    except (OSError, ValueError, game_inputs.InputError, game_reference.ReferenceError) as exc:
        print(f"GAME_REPLAY_MATERIALIZE_FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
