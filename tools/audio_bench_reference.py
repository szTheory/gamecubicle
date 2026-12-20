#!/usr/bin/env python3
"""Build and independently check the small fixed-schedule AI benchmark guest."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import probe_ai

QUAL = ROOT / "fixtures/ai-bench/qualification.json"
MODES = ("idle", "running", "event-heavy")
PERIOD = 10116
BLOCK_TICKS = 8 * PERIOD
TICKS_PER_RETIRED = 3
WARMUP = 4096
SLICES = 64
SLICE_BUDGET = 4096
RETIRED = SLICES * SLICE_BUDGET
WINDOW_START = WARMUP * TICKS_PER_RETIRED
WINDOW_END = (WARMUP + RETIRED) * TICKS_PER_RETIRED
ENTRY = 0x80003100
VECTOR = 0x80000500
ISR = 0x80003200
DATA = 0x80000A00
PCM = 0x80010000
SOURCE_PATHS = (
    "tools/audio_bench_reference.py", "tools/bench_audio.c", "tools/audio_bench.py",
    "tools/audio_bench_driver_test.py",
    "include/gamecubicle/gamecubicle.h",
    "src/machine.c", "src/ai.h", "src/audio_ring.h", "src/interrupt.h",
    "tools/ai_reference.py", "fixtures/ai/oracle.json", "fixtures/ai/recipe.json",
    "fixtures/ai/admission.json", "fixtures/ai-oracle/freeze.json",
    "fixtures/ai-oracle/vectors.json", ".planning/phases/22-gate-cost-and-oracle/22-ORACLE-SOURCES.md",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need(ok, why):
    if not ok:
        raise ValueError(why)


def addi(rt, ra, si): return 14 << 26 | rt << 21 | ra << 16 | (si & 0xffff)
def addis(rt, ra, si): return 15 << 26 | rt << 21 | ra << 16 | (si & 0xffff)
def ori(ra, rs, ui): return 24 << 26 | rs << 21 | ra << 16 | (ui & 0xffff)
def lwz(rt, ra, d): return 32 << 26 | rt << 21 | ra << 16 | (d & 0xffff)
def lhz(rt, ra, d): return 40 << 26 | rt << 21 | ra << 16 | (d & 0xffff)
def stw(rs, ra, d): return 36 << 26 | rs << 21 | ra << 16 | (d & 0xffff)
def sth(rs, ra, d): return 44 << 26 | rs << 21 | ra << 16 | (d & 0xffff)
def andi_(ra, rs, ui): return 28 << 26 | rs << 21 | ra << 16 | (ui & 0xffff)
def cmpwi(ra, si): return 11 << 26 | ra << 16 | (si & 0xffff)
def mftb(rt):
    tbr = 268
    field = ((tbr & 31) << 5) | (tbr >> 5)
    return 31 << 26 | rt << 21 | field << 11 | 371 << 1
def mtmsr(rs): return 0x7c000124 | rs << 21
def bc(bo, bi, delta): return 16 << 26 | bo << 21 | bi << 16 | (delta & 0xfffc)
def b(delta): return 18 << 26 | (delta & 0x03fffffc)


class Asm:
    def __init__(self, origin): self.origin, self.words, self.labels, self.fixups = origin, [], {}, []
    def label(self, name): self.labels[name] = self.origin + 4 * len(self.words)
    def emit(self, word): self.words.append(word & 0xffffffff)
    def branch(self, name, label, bo=None, bi=None):
        self.fixups.append((len(self.words), name, label, bo, bi)); self.emit(0)
    def finish(self):
        for index, name, label, bo, bi in self.fixups:
            pc, dest = self.origin + 4 * index, self.labels[label]
            delta = dest - pc
            self.words[index] = b(delta) if name == "b" else bc(bo, bi, delta)
        return b"".join(struct.pack(">I", w) for w in self.words)


def pcm_tape():
    out = bytearray()
    for i in range(64):
        left = ((i * 173 + 23) & 0xffff)
        right = ((-i * 257 - 91) & 0xffff)
        out.extend(struct.pack(">HH", left, right))
    return bytes(out)


def guest_code():
    start = Asm(ENTRY)
    start.emit(addis(5, 0, 0xcc00))                 # r5: AI/PI MMIO page
    start.emit(addis(11, 0, 0x8000))
    start.emit(ori(11, 11, 0x0a20))                 # ISR event log
    start.emit(lwz(6, 0, 0x0a00))                   # declared mode word
    start.emit(cmpwi(6, 0))
    start.branch("bc", "idle", 12, 2)
    start.emit(addi(7, 0, 0x60)); start.emit(stw(7, 5, 0x3004))
    start.emit(addi(7, 0, -1)); start.emit(stw(7, 5, 0x6c04))
    start.emit(cmpwi(6, 2)); start.branch("bc", "fast_compare", 12, 2)
    start.emit(addi(7, 0, 32)); start.branch("b", "compare_ready")
    start.label("fast_compare"); start.emit(addi(7, 0, 2)); start.emit(ori(7, 7, 0))
    start.label("compare_ready"); start.emit(stw(7, 5, 0x6c0c))
    start.emit(addi(7, 0, 0x27)); start.emit(stw(7, 5, 0x6c00))
    # Keep the later AID completion outside the event-heavy compare ISR window.
    for _ in range(32): start.emit(ori(0, 0, 0))
    start.emit(addi(7, 0, 0x14)); start.emit(sth(7, 5, 0x500a))
    start.emit(addi(7, 0, 1)); start.emit(sth(7, 5, 0x5030))
    start.emit(addi(7, 0, 0)); start.emit(sth(7, 5, 0x5032))
    # The low halfword carries both the DMA-enable bit and the eight-block length.
    start.emit(addi(7, 0, 0x8008)); start.emit(sth(7, 5, 0x5036))
    start.emit(addi(7, 0, 0)); start.emit(ori(7, 7, 0x8000)); start.emit(mtmsr(7))
    start.branch("b", "loop")
    start.label("idle")
    start.label("loop"); start.branch("b", "loop")
    start_code = start.finish()

    isr = Asm(ISR)
    isr.emit(mftb(9)); isr.emit(addis(5, 0, 0xcc00)); isr.emit(lwz(6, 5, 0x3000))
    isr.emit(lwz(7, 0, 0x0a04)); isr.emit(addi(7, 7, 1)); isr.emit(stw(7, 0, 0x0a04))
    isr.emit(stw(6, 11, 0)); isr.emit(lwz(8, 5, 0x6c08)); isr.emit(stw(8, 11, 4))
    isr.emit(stw(9, 11, 8)); isr.emit(addi(11, 11, 12))
    isr.emit(andi_(7, 6, 0x20)); isr.branch("bc", "check_aid", 12, 2)
    isr.emit(lwz(7, 0, 0x0a08)); isr.emit(addi(7, 7, 1)); isr.emit(stw(7, 0, 0x0a08))
    isr.emit(lwz(10, 0, 0x0a00)); isr.emit(cmpwi(10, 2)); isr.branch("bc", "rearm", 12, 2)
    isr.emit(addi(10, 0, 0x0b)); isr.emit(stw(10, 5, 0x6c00)); isr.branch("b", "verify_ai_ack")
    isr.label("rearm"); isr.emit(addi(10, 8, 1)); isr.emit(stw(10, 5, 0x6c0c))
    isr.emit(addi(10, 0, 0x0f)); isr.emit(stw(10, 5, 0x6c00))
    isr.emit(lwz(10, 0, 0x0a0c)); isr.emit(addi(10, 10, 1)); isr.emit(stw(10, 0, 0x0a0c))
    isr.label("verify_ai_ack"); isr.emit(lwz(10, 5, 0x6c00)); isr.emit(andi_(10, 10, 8))
    isr.branch("bc", "count_ai_ack", 12, 2); isr.branch("b", "check_aid")
    isr.label("count_ai_ack"); isr.emit(lwz(10, 0, 0x0a14)); isr.emit(addi(10, 10, 1)); isr.emit(stw(10, 0, 0x0a14))
    isr.label("check_aid"); isr.emit(andi_(7, 6, 0x40)); isr.branch("bc", "return", 12, 2)
    isr.emit(lwz(10, 0, 0x0a10)); isr.emit(addi(10, 10, 1)); isr.emit(stw(10, 0, 0x0a10))
    isr.emit(addi(10, 0, 0x1c)); isr.emit(sth(10, 5, 0x500a))
    isr.emit(lhz(10, 5, 0x500a)); isr.emit(andi_(10, 10, 8))
    isr.branch("bc", "count_aid_ack", 12, 2); isr.branch("b", "return")
    isr.label("count_aid_ack"); isr.emit(lwz(10, 0, 0x0a18)); isr.emit(addi(10, 10, 1)); isr.emit(stw(10, 0, 0x0a18))
    isr.label("return"); isr.emit(0x4c000064)      # rfi
    isr_code = isr.finish()
    return start_code, isr_code, start.labels


def make_elf(mode):
    start, handler, labels = guest_code()
    vector = struct.pack(">I", b(ISR - VECTOR))
    data = bytearray(0x600); struct.pack_into(">I", data, 0, mode)
    pcm = pcm_tape()
    segments = [(VECTOR, vector, 5), (ENTRY, start, 5), (ISR, handler, 5),
                (DATA, bytes(data), 6), (PCM, pcm, 6)]
    phoff, phsize = 52, 32
    cursor = phoff + phsize * len(segments)
    headers, payload = [], bytearray(b"\0" * cursor)
    for address, contents, flags in segments:
        while cursor % 4: payload.append(0); cursor += 1
        offset = cursor
        payload.extend(contents); cursor += len(contents)
        headers.append(struct.pack(">IIIIIIII", 1, offset, address, address - 0x80000000,
                                  len(contents), len(contents), flags, 4))
    shoff = len(payload)
    names = b"\0.shstrtab\0"
    payload.extend(b"\0" * 80)
    payload.extend(names)
    struct.pack_into(">10I", payload, shoff + 40, 1, 3, 0, 0, shoff + 80, len(names), 0, 0, 1, 0)
    ident = b"\x7fELF\x01\x02\x01\x00\x00" + b"\0" * 7
    ehdr = struct.pack(">16sHHIIIIIHHHHHH", ident, 2, 20, 1, ENTRY, phoff, shoff, 0,
                       52, 32, len(segments), 40, 2, 1)
    payload[:52] = ehdr
    for i, hdr in enumerate(headers): payload[phoff + i * phsize:phoff + (i + 1) * phsize] = hdr
    # Return the scheduled control-store instruction positions from the reviewed image.
    start_words = list(struct.unpack(">%dI" % (len(start) // 4), start))
    control = next(i for i,w in enumerate(start_words) if w == stw(7, 5, 0x6c00))
    dma = next(i for i,w in enumerate(start_words) if w == sth(7, 5, 0x5036))
    mode_file_offset = None
    for i in range(len(segments)):
        header = struct.unpack_from(">IIIIIIII", payload, phoff + i * phsize)
        if header[2] == DATA: mode_file_offset = header[1]; break
    need(mode_file_offset is not None, "mode input segment missing")
    # Both active modes execute one two-instruction branch arm. The serialized image
    # contains both arms, so schedule positions must count only the selected execution
    # path rather than treating the other arm as retired guest code.
    active_path_skipped = 2
    return bytes(payload), {"control_instruction_static_index": control,
                            "dma_enable_instruction_static_index": dma,
                            "active_path_skipped_instruction_count": active_path_skipped,
                            "control_instruction_index": control - active_path_skipped,
                            "dma_enable_instruction_index": dma - active_path_skipped,
                            "loop_pc": labels["loop"], "mode_word_file_offset": mode_file_offset}


def signed16(n): return n if n < 0x8000 else n - 0x10000


def expected(mode, schedule):
    control_tick = schedule["control_instruction_index"] * TICKS_PER_RETIRED
    dma_tick = schedule["dma_enable_instruction_index"] * TICKS_PER_RETIRED
    due = []
    if mode != "idle":
        target = 32 if mode == "running" else 2
        ai_tick = control_tick + target * PERIOD
        while ai_tick <= WINDOW_END:
            if ai_tick >= WINDOW_START:
                due.append((ai_tick, 0x20, (ai_tick - control_tick) // PERIOD))
            if mode != "event-heavy":
                break
            ai_tick += PERIOD

        # The programmed DMA descriptor contains eight blocks. Its completion interrupt
        # occurs after eight scheduled captures; the subsequent descriptor completion is
        # outside this fixed window. Build the event directly from the guest's programmed
        # schedule, independently of observed mailbox/event counters.
        aid_tick = dma_tick + 8 * BLOCK_TICKS
        while aid_tick <= WINDOW_END:
            if aid_tick >= WINDOW_START:
                due.append((aid_tick, 0x40, (aid_tick - control_tick) // PERIOD))
            aid_tick += 8 * BLOCK_TICKS
        # Merge only truly simultaneous device deadlines; the guest handles one external
        # entry with both cause bits. A TBL observation is quantized separately below.
        merged = {}
        for tick, cause, count_value in due:
            old = merged.get(tick, (0, count_value))
            merged[tick] = (old[0] | cause, count_value)
        due = [(tick, *merged[tick]) for tick in sorted(merged)]
    tape = pcm_tape()
    raw = bytearray(); frame_ticks = []
    dma_origin = 0 if mode == "idle" else dma_tick
    dma_first = dma_origin + BLOCK_TICKS
    capture_count = max(0, (WINDOW_END - dma_first) // BLOCK_TICKS + 1)
    for block in range(capture_count):
        block_due = dma_first + block * BLOCK_TICKS
        for frame in range(8):
            idx = (block * 8 + frame) % 64
            left, right = (0, 0) if mode == "idle" else struct.unpack_from(">HH", tape, idx * 4)
            raw.extend(struct.pack("=hh", signed16(left), signed16(right)))
            frame_ticks.append(block_due - 7 * PERIOD + frame * PERIOD)
    events = [{"cause": 0x10000 | cause, "sample_count": sample_count,
               "tbl": tick // 12, "tick": (tick // 12) * 12, "due_tick": tick}
              for tick,cause,sample_count in due]
    ai_events = sum(bool(e["cause"] & 0x20) for e in events)
    aid_irqs = sum(bool(e["cause"] & 0x40) for e in events)
    captures = capture_count
    return {"profile": "homebrew-audio-1", "mode": mode, "retired": RETIRED,
            "warmup_retired": WARMUP, "slices": SLICES, "slice_budget": SLICE_BUDGET,
            "slice_endpoint_ticks": [WINDOW_START + TICKS_PER_RETIRED*SLICE_BUDGET*i for i in range(1,SLICES+1)],
            "window_start_tick": WINDOW_START, "window_end_tick": WINDOW_END,
            "pcm_hex": raw.hex(), "pcm_sha256": sha(bytes(raw)), "pcm_frames": len(frame_ticks),
            "frame_ticks": frame_ticks, "ticks_per_frame": PERIOD,
            "first_frame_tick": frame_ticks[0] if frame_ticks else 0,
            "dma_capture_ticks": [dma_first + block * BLOCK_TICKS for block in range(capture_count)],
            "source_kind": 2 if mode == "idle" and frame_ticks else (1 if frame_ticks else 0),
            "counters": {"external": len(events), "ai_irq": ai_events, "aid_irq": aid_irqs,
                         "dma_events": captures if mode != "idle" else 0, "ai_events": ai_events,
                         "aiit_rearms": ai_events if mode == "event-heavy" else 0},
            "acknowledgments": {"ai_cleared": ai_events, "aid_cleared": aid_irqs},
            "events": events}


def instruction_inventory(image):
    hdr = probe_ai.irq.parse_elf(image)
    need(probe_ai.irq.loader_compatible(hdr["segments"]), "guest ELF loader bounds")
    forms = {}
    for segment in hdr["segments"]:
        if not segment[6] & 1: continue
        off, size = segment[1], segment[4]
        need(size % 4 == 0, "unaligned guest text")
        for (word,) in struct.iter_unpack(">I", image[off:off+size]):
            form = probe_ai.existing(word) or probe_ai.novel(word)
            if form.startswith("bc-"):
                form = "bc"
            forms[form] = forms.get(form, 0) + 1
    return dict(sorted(forms.items()))


def qualification():
    images, schedules = {}, {}
    for mode in MODES:
        images[mode], schedules[mode] = make_elf(MODES.index(mode))
    need(all(schedules[mode] == schedules["idle"] for mode in MODES), "guest instruction schedule differs by mode")
    source_hashes = {name: sha((ROOT/name).read_bytes()) for name in SOURCE_PATHS if name != "tools/audio_bench_reference.py"}
    source_hashes["tools/audio_bench_reference.py"] = sha(Path(__file__).read_bytes())
    instructions = images["idle"]
    expected_modes = {mode: expected(mode, schedules[mode]) for mode in MODES}
    return {"schema": 1, "profile": "homebrew-audio-1", "model": {"version": 1,
            "ticks_per_second": 486000000, "ticks_per_retired": TICKS_PER_RETIRED,
            "sample_period": PERIOD, "dma_block_frames": 8, "dma_block_ticks": BLOCK_TICKS},
            "schedule": {"warmup_retired": WARMUP, "window_retired": RETIRED,
                         "slices": SLICES, "slice_budget": SLICE_BUDGET,
                         "window_start_tick": WINDOW_START, "window_end_tick": WINDOW_END,
                         "loop_pc": schedules["idle"]["loop_pc"], "mode_word_address": DATA,
                         "active_mode_instruction_schedule": {
                             "branch_path_rationale": "running and event-heavy each execute the two-instruction selected compare arm and branch around the two-instruction alternate arm; serialized code contains both arms",
                             "skipped_serialized_instruction_count": schedules["idle"]["active_path_skipped_instruction_count"],
                             "control_static_instruction_index": schedules["idle"]["control_instruction_static_index"],
                             "control_static_code_byte_offset": schedules["idle"]["control_instruction_static_index"] * 4,
                             "control_executed_instruction_index": schedules["idle"]["control_instruction_index"],
                             "dma_enable_static_instruction_index": schedules["idle"]["dma_enable_instruction_static_index"],
                             "dma_enable_static_code_byte_offset": schedules["idle"]["dma_enable_instruction_static_index"] * 4,
                             "dma_enable_executed_instruction_index": schedules["idle"]["dma_enable_instruction_index"]}},
            "provenance": {"purpose": "local-only raw timing qualification; not recurring CI",
                           "guest": "original hand-encoded PowerPC guest, no external assets",
                           "pcm_generator": "64 asymmetric integer stereo frames, generated in this script",
                           "rights": "Project-created benchmark source and generated data; local use only."},
            "sources_sha256": source_hashes,
            "guest": {mode: {"sha256": sha(images[mode]), "bytes": len(images[mode]),
                             "elf_hex": images[mode].hex(), "forms": instruction_inventory(images[mode]),
                             "mode_word": MODES.index(mode)} for mode in MODES},
            "pcm_input_sha256": sha(pcm_tape()), "pcm_input_hex": pcm_tape().hex(),
            "allowed_guest_difference": {"segment": "mode-word", "address": DATA,
                                         "byte_offset": schedules["idle"]["mode_word_file_offset"], "width": 4,
                                         "values": {mode: MODES.index(mode) for mode in MODES}},
            "oracle": expected_modes,
            "mode_contract": {"idle": "AI and AID sources remain disabled; only timed silent capture and no IRQ activity",
                              "running": "one AI compare and active repeated 8-frame DMA captures",
                              "event-heavy": "AI compare re-arms once per observed sample; DMA remains active"}}


def write(path=QUAL):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(qualification(), indent=2, sort_keys=True) + "\n")


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON field: " + key)
        result[key] = value
    return result


def _reject_json_constant(value):
    raise ValueError("invalid JSON number: " + value)


def _json_equal(left, right):
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return (left.keys() == right.keys() and
                all(_json_equal(left[key], right[key]) for key in left))
    if type(left) is list:
        return len(left) == len(right) and all(_json_equal(a, b) for a, b in zip(left, right))
    return left == right


def _load_json(data):
    return json.loads(data, object_pairs_hook=_unique_json_object,
                      parse_constant=_reject_json_constant)


def check(path=QUAL):
    actual = _load_json(path.read_text(encoding="utf-8"))
    need(_json_equal(actual, qualification()), "stale or altered audio benchmark qualification")
    # Exactly one declared input word may vary; text and the rest of the image must match.
    base = bytes.fromhex(actual["guest"]["idle"]["elf_hex"])
    for mode in MODES[1:]:
        other = bytes.fromhex(actual["guest"][mode]["elf_hex"])
        need(len(base) == len(other), "variant size")
        diffs = [i for i,(a,bv) in enumerate(zip(base, other)) if a != bv]
        offset = actual["allowed_guest_difference"]["byte_offset"]
        need(diffs == [offset + 3], "variant differs outside the exact declared mode byte")
        need(actual["guest"][mode]["sha256"] == sha(other), "variant byte identity")
    return actual


def check_observation(observed, raw_pcm, mode, q=None):
    """Reject any measured public-API sample not reproduced by the independent oracle."""
    q = check() if q is None else q
    need(mode in MODES and observed.get("mode") == mode, "sample mode identity")
    oracle = q["oracle"][mode]
    need(set(observed) == {"mode", "retired", "warmup_retired", "slices", "slice_budget",
                           "slice_endpoint_source", "slice_endpoint_ticks", "clock", "window_start_tick", "window_end_tick",
                           "duration_ns", "audio", "window_cursor_serial", "counters",
                           "acknowledgments", "events"}, "observation fields")
    expected = {key: oracle[key] for key in ("mode", "retired", "warmup_retired", "slices",
                "slice_budget", "slice_endpoint_ticks", "window_start_tick", "window_end_tick", "counters")}
    for key, value in expected.items():
        need(type(observed[key]) is type(value) and observed[key] == value, "observation " + key)
    expected_clock = "CLOCK_MONOTONIC_RAW" if sys.platform == "darwin" else "CLOCK_MONOTONIC"
    need(observed["clock"] == expected_clock, "benchmark clock")
    need(type(observed["duration_ns"]) is int and observed["duration_ns"] >= 0,
         "sample duration type")
    endpoint_source = "guest_time" if observed["duration_ns"] == 0 else "derived"
    need(observed["slice_endpoint_source"] == endpoint_source,
         "slice endpoint observation source")
    audio = observed["audio"]
    need(type(audio) is dict and set(audio) == {"generation", "oldest_serial", "end_serial",
         "frames_read", "source_kind", "rate_numerator", "ticks_per_frame", "first_frame_serial",
         "first_frame_tick", "lost_frames"}, "audio metadata fields")
    audio_expected = {"generation": 1, "oldest_serial": 0, "end_serial": oracle["pcm_frames"],
        "frames_read": oracle["pcm_frames"], "source_kind": oracle["source_kind"],
        "rate_numerator": q["model"]["ticks_per_second"],
        "ticks_per_frame": oracle["ticks_per_frame"], "first_frame_serial": 0,
        "first_frame_tick": oracle["first_frame_tick"], "lost_frames": 0}
    for key, value in audio_expected.items():
        need(type(audio[key]) is type(value) and audio[key] == value, "audio metadata " + key)
    need(type(observed["window_cursor_serial"]) is int and observed["window_cursor_serial"] == 0,
         "post-warmup cursor")
    acknowledgments = observed["acknowledgments"]
    need(type(acknowledgments) is dict and set(acknowledgments) == {"ai_cleared", "aid_cleared"} and
         all(type(value) is int for value in acknowledgments.values()) and
         acknowledgments == oracle["acknowledgments"], "AI/AID clear-on-write evidence")
    event_fields = ("cause", "sample_count", "tbl", "tick")
    expected_events = [{key: row[key] for key in event_fields} for row in oracle["events"]]
    events = observed["events"]
    need(type(events) is list and all(type(row) is dict and set(row) == set(event_fields) and
         all(type(value) is int for value in row.values()) for row in events) and
         events == expected_events, "event delivery/service observations")
    need(len(oracle["dma_capture_ticks"]) * 8 == oracle["pcm_frames"] and
         oracle["pcm_frames"] % 8 == 0 and
         oracle["dma_capture_ticks"] == oracle["frame_ticks"][7::8],
         "complete audio DMA block inventory and capture/sample positions")
    need(len(oracle["frame_ticks"]) == oracle["pcm_frames"] and
         all(b - a == oracle["ticks_per_frame"] for a, b in zip(oracle["frame_ticks"],
                                                                  oracle["frame_ticks"][1:])),
         "sample-position frame tick schedule")
    expected_pcm = bytes.fromhex(oracle["pcm_hex"])
    need(isinstance(raw_pcm, bytes) and raw_pcm == expected_pcm and sha(raw_pcm) == oracle["pcm_sha256"],
         "raw PCM identity")
    return {"pcm_sha256": sha(raw_pcm), "frames": len(raw_pcm) // 4,
            "duration_ns": observed["duration_ns"]}


def expected_observation(mode, q=None, duration_ns=0):
    q = check() if q is None else q
    oracle = q["oracle"][mode]
    observed = {key: oracle[key] for key in ("mode", "retired", "warmup_retired", "slices", "slice_budget",
                "slice_endpoint_ticks", "window_start_tick", "window_end_tick", "counters")}
    observed["slice_endpoint_source"] = "guest_time" if duration_ns == 0 else "derived"
    observed.update(clock="CLOCK_MONOTONIC_RAW" if sys.platform == "darwin" else "CLOCK_MONOTONIC",
                    duration_ns=duration_ns,
                    audio={"generation": 1, "oldest_serial": 0, "end_serial": oracle["pcm_frames"],
                           "frames_read": oracle["pcm_frames"], "source_kind": oracle["source_kind"],
                           "rate_numerator": q["model"]["ticks_per_second"],
                           "ticks_per_frame": oracle["ticks_per_frame"], "first_frame_serial": 0,
                           "first_frame_tick": oracle["first_frame_tick"], "lost_frames": 0},
                    window_cursor_serial=0, acknowledgments=oracle["acknowledgments"],
                    events=[{key: row[key] for key in ("cause", "sample_count", "tbl", "tick")}
                            for row in oracle["events"]])
    return observed


def self_test():
    q = qualification()
    mode = "running"
    oracle = q["oracle"][mode]
    observed = expected_observation(mode, q)
    raw = bytes.fromhex(oracle["pcm_hex"])
    check_observation(observed, raw, mode, q)
    bad = json.loads(json.dumps(observed)); bad["slice_endpoint_ticks"][31] += 1
    try: check_observation(bad, raw, mode, q)
    except ValueError: pass
    else: raise ValueError("incorrect intermediate guest-time endpoint accepted")
    bad = json.loads(json.dumps(observed)); bad["slice_endpoint_source"] = "derived"
    try: check_observation(bad, raw, mode, q)
    except ValueError: pass
    else: raise ValueError("derived untimed endpoint accepted")
    bad = json.loads(json.dumps(observed)); bad["events"][0]["cause"] = True
    try: check_observation(bad, raw, mode, q)
    except ValueError: pass
    else: raise ValueError("boolean event evidence accepted")
    bad = json.loads(json.dumps(q)); bad["oracle"][mode]["dma_capture_ticks"][0] += 1
    try: check_observation(observed, raw, mode, bad)
    except ValueError: pass
    else: raise ValueError("incorrect DMA capture schedule accepted")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-audio-reference-selftest-") as temp:
        check_path = Path(temp) / "qualification.json"
        encoded = json.dumps(q, sort_keys=True)
        check_path.write_text(encoded)
        check(check_path)
        schema = '"schema": 1'
        need(encoded.count(schema) == 1, "unique schema test anchor")
        check_path.write_text(encoded.replace(schema, '"schema": true', 1))
        try: check(check_path)
        except ValueError: pass
        else: raise ValueError("boolean schema accepted as integer")
        check_path.write_text(encoded.replace(schema, '"schema": 1, "schema": 1', 1))
        try: check(check_path)
        except ValueError: pass
        else: raise ValueError("duplicate qualification key accepted")
        bad = json.loads(encoded); bad["guest"]["running"]["elf_hex"] = "00"
        check_path.write_text(json.dumps(bad))
        try: check(check_path)
        except (ValueError, KeyError): pass
        else: raise ValueError("corrupt variant accepted")
    print("AUDIO_BENCH_REFERENCE_SELFTEST_PASS")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--self-test", action="store_true")
    args = p.parse_args()
    if args.write: write(); print("AUDIO_BENCH_QUALIFICATION_WRITTEN")
    elif args.check: check(); print("AUDIO_BENCH_QUALIFICATION_PASS")
    else: self_test()


if __name__ == "__main__":
    try: main()
    except (OSError, ValueError, TypeError, KeyError, struct.error) as error:
        print("AUDIO_BENCH_REFERENCE_ERROR", error, file=sys.stderr); sys.exit(2)
