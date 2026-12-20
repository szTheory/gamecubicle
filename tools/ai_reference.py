#!/usr/bin/env python3
"""Independent executable examples for GameCubicle audio model 1 (stdlib only).

The derivation and public sources are in 22-ORACLE-SOURCES.md. Expected values
are never harvested from the emulator, its guest, or another implementation.
"""

import argparse
import collections
import copy
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
VECTORS = "fixtures/ai-oracle/vectors.json"
VERSION = 1
CLOCK = 486_000_000
FAST = 10116
SLOW = 15174
WINDOW = 16384
U32 = (1 << 32) - 1
U64 = (1 << 64) - 1
AI = 0xCC006C00
DSP = 0xCC005000
REGISTERS = {AI: ("aicr", 4), AI+4: ("volume", 4), AI+8: ("counter", 4),
             AI+12: ("compare", 4), DSP+10: ("csr", 2), DSP+48: ("hi", 2),
             DSP+50: ("lo", 2), DSP+54: ("length", 2), DSP+58: ("left", 2)}
LABELS = {
    "source-fact": "Register locations, widths and DMA block units in YAGCD and libogc.",
    "software-observation": "Dolphin divider and reversed mixer word order; no hardware measurements.",
    "arithmetic": "Exact integer consequences of the selected clock and original tape formula.",
    "project-defined": "Selected event, channel, refusal and cursor rules; hardware-unverified.",
}


def tape_bytes(n):
    return bytes((n % 256, (n // 256) % 256, 0x40 + 0x80 * ((n // 64) % 2), n % 256))


def tape_block(first):
    return b"".join(tape_bytes(n) for n in range(first, first + 8))


class Window:
    def __init__(self):
        self.frames = collections.deque(maxlen=WINDOW)
        self.end = 0

    def append(self, due, period, kind, data):
        for j, pair in enumerate(struct.iter_unpack(">hh", data)):
            self.frames.append((due - (7 - j) * period, period, kind, pair))
        self.end += 8

    @property
    def oldest(self):
        return self.end - len(self.frames)

    def read(self, cursor, capacity):
        start = max(self.oldest, cursor)
        answer = dict(first_frame_tick=None, rate=None, kind=None, lost=start - cursor,
                      next=start, samples=[])
        previous_tick = None
        for tick, period, kind, pair in itertools.islice(self.frames, start - self.oldest, None):
            if len(answer["samples"]) == capacity:
                break
            if previous_tick is None:
                answer.update(first_frame_tick=tick, rate=[CLOCK, period], kind=kind)
            elif (kind != answer["kind"] or period != answer["rate"][1]
                  or tick != previous_tick + period):
                break
            answer["samples"].append(list(pair))
            answer["next"] += 1
            previous_tick = tick
        return answer


class DMA:
    def __init__(self):
        self.window = Window()
        self.period = FAST
        self.scheduled_period = FAST
        self.due = 8 * FAST
        self.start = self.length = self.current = self.remaining = 0
        self.enabled = False
        self.ram = {}
        self.status = False
        self.refused = self.reads = 0

    def program(self, tick, length, enabled):
        self.length = length
        if enabled and not self.enabled:
            self.current, self.remaining = self.start, length
            self.scheduled_period = self.period
            self.due = deadline(tick, self.period)
        if not enabled:
            self.remaining = 0
        self.enabled = enabled

    def capture(self):
        data = bytes(32)
        kind = "disabled" if not self.enabled else "zero-length"
        if self.enabled and self.remaining:
            if self.current <= 24 * 1024 * 1024 - 32:
                kind = "pcm"
                data = self.ram.get(self.current, data)
                self.reads += 1
            else:
                kind = "invalid"
                self.refused += 1
            self.current += 32
            self.remaining -= 1
            if not self.remaining:
                self.status = True
                self.current, self.remaining = self.start, self.length
        self.window.append(self.due, self.scheduled_period, kind, data)
        self.scheduled_period = self.period
        self.due = deadline(self.due, self.period)

    def advance(self, through):
        while self.due is not None and self.due <= through:
            self.capture()


def deadline(tick, period):
    return tick + 8 * period if 8 * period <= U64 - tick else None


def periods(control):
    return (FAST if control & 2 else SLOW, SLOW if control & 64 else FAST)


def counter_after(count, elapsed, period, compare):
    steps = elapsed // period
    distance = (compare - count) & U32
    return (count + steps) & U32, steps >= (distance or 1 << 32)


class Counter:
    def __init__(self):
        self.control = self.anchor = self.count = self.target = 0
        self.pending = False
        self.store_edge = False

    def settle(self, tick):
        if self.control & 1:
            period, _ = periods(self.control)
            elapsed = tick - self.anchor
            self.count, crossed = counter_after(self.count, elapsed, period, self.target)
            self.anchor += elapsed // period * period
            self.pending |= crossed

    def store_control(self, value, tick):
        # Earlier edges have settled. W1C precedes any old-clock edge at this tick.
        if value & 8:
            self.pending = False
        if value & 32:
            self.anchor, self.count = tick, 0
        else:
            previous = self.pending
            self.settle(tick)
            self.store_edge = self.pending and not previous
            self.pending = previous
            if (value ^ self.control) & 3:
                self.anchor = tick
        self.control = value & 0x57


class Device:
    """Event ordering model. A caller supplies retiring stores and VI/SI edges."""

    def __init__(self):
        self.dma = DMA()
        self.ai = Counter()
        self.tick = self.volume = self.dsp_masks = self.video_pad_lines = 0
        self.stopped = False
        self.generation = 1

    def csr(self):
        return 4 | self.dsp_masks | (8 if self.dma.status else 0)

    def lines(self):
        ai_line = self.ai.pending and bool(self.ai.control & 4)
        aid_line = self.dma.status and bool(self.dsp_masks & 16)
        return (32 if ai_line else 0) | (64 if aid_line else 0) | self.video_pad_lines

    def read_register(self, address, width):
        name, size = REGISTERS.get(address, ("", 0))
        if width != size or not name:
            return "refused"
        dma = self.dma
        return {"aicr": self.ai.control | (8 if self.ai.pending else 0),
                "compare": self.ai.target, "counter": self.ai.count, "volume": self.volume,
                "csr": self.csr(), "hi": dma.start >> 16, "lo": dma.start & 0xffff,
                "left": max(0, dma.remaining - 1),
                "length": dma.length | (0x8000 if dma.enabled else 0)}[name]

    def store(self, address, width, value, tick):
        name, size = REGISTERS.get(address, ("", 0))
        if not name or width != size or not 0 <= value < 1 << (8 * size):
            return "refused"
        dma = self.dma
        if name == "csr":
            # Validate the entire halfword before W1C or any mask assignment.
            if value & 0xfe03 or not value & 4:
                return "refused"
            if value & 8:
                dma.status = False
            self.dsp_masks = value & 0x150
        elif name == "aicr":
            self.ai.store_control(value, tick)
            dma.period = periods(value)[1]
        elif name == "compare":
            self.ai.target = value
        elif name == "volume":
            self.volume = value & 0xffff
        elif name == "hi":
            dma.start = (value & 0x3ff) << 16 | (dma.start & 0xffff)
        elif name == "lo":
            dma.start = (dma.start & 0x3ff0000) | (value & 0xffe0)
        elif name == "length":
            dma.program(tick, value & 0x7fff, bool(value & 0x8000))
        return "ok"  # Reads of the counter/blocks-left have no write counterpart.

    def advance(self, tick, *, write=None, ram_store=None, vi_si=0, trace=None):
        if not self.tick <= tick <= U64:
            raise ValueError("tick outside monotone uint64 timeline")
        if self.stopped:
            return "stopped"
        self.dma.advance(tick - 1)
        if tick > self.tick:
            self.ai.settle(tick - 1)
        status = self.store(*write, tick) if write else "ok"
        if ram_store:
            address, data = ram_store
            self.dma.ram[address] = data
        if trace is not None:
            trace.append(["store", self.lines()])
        self.ai.settle(tick)
        self.ai.pending |= self.ai.store_edge
        self.ai.store_edge = False
        if trace is not None:
            trace.append(["compare", self.lines()])
        self.dma.advance(tick)
        if trace is not None:
            trace.append(["capture", self.lines()])
        self.video_pad_lines |= vi_si
        self.tick = tick
        if trace is not None:
            trace.extend([["vi_si", self.lines()], ["next_fetch", self.lines()]])
        return status

    def replace(self, operation):
        if operation == "failed_load" or self.generation == U64:
            return "refused"
        generation = self.generation + 1
        self.__init__()
        self.generation = generation
        return "ok"

    def guest_hash(self):
        dma = self.dma
        state = [self.tick, self.volume, self.dsp_masks, self.video_pad_lines, self.stopped,
                 vars(self.ai), dma.period, dma.scheduled_period, dma.due, dma.start, dma.length,
                 dma.current, dma.remaining, dma.enabled, dma.status, dma.refused,
                 sorted((addr, data.hex()) for addr, data in dma.ram.items())]
        return hashlib.sha256(encoded(state).encode()).hexdigest()


def query(device):
    return [device.generation, device.dma.window.oldest, device.dma.window.end, WINDOW,
            device.dma.refused]


def native_call(device, info, samples, *, generation=1, cursor=0, capacity=1,
                capability=True, valid_size=True, query_only=False):
    if device is None or info is None:
        return "invalid_argument"
    if not capability:
        return "unsupported_capability"
    if not valid_size:
        return "invalid_argument"
    if query_only:
        info[:] = query(device)
        return "ok"
    if ((capacity and samples is None) or generation != device.generation
            or not 0 <= cursor <= device.dma.window.end or not 0 <= capacity <= U64):
        return "invalid_argument"
    result = device.dma.window.read(cursor, capacity)
    pairs = result.pop("samples")
    info[:] = [result]
    if samples is not None:
        samples[:len(pairs)] = pairs
    return "ok"


def tied_run(partitions, mask=0x70, deadline_write="ram"):
    device = Device()
    device.dma.ram[0] = tape_block(0)
    device.advance(0, write=(AI, 4, 7))
    device.advance(0, write=(AI+12, 4, 8 if deadline_write == "ram" else 9))
    device.advance(0, write=(DSP+10, 2, 20))
    device.advance(0, write=(DSP+54, 2, 0x8001))
    due = 8 * FAST
    trace = []
    events = {due-3: dict(ram_store=(0, tape_block(64))),
              due: dict(vi_si=264, trace=trace),
              due+3: dict(ram_store=(0, tape_block(256)))}
    if deadline_write == "ram":
        events[due]["ram_store"] = (0, tape_block(128))
    else:
        events[due]["write"] = (AI+12, 4, 8)
    for tick in sorted(set(partitions) | set(events) | {2*due}):
        device.advance(tick, **events.get(tick, {}))
    window = device.dma.window
    return [trace, device.lines() & mask,
            window.read(0, 1)["samples"][0], window.read(8, 1)["samples"][0]]


def device_cases(results):
    def add(name, value, label="project-defined"):
        results[name] = (label, value)

    add("register.rows", [[address, size] for address, (_, size) in sorted(REGISTERS.items())],
        "source-fact")
    add("rate.divider", [108000000, 1124 * 2, 48000, 32000], "software-observation")
    for control in (0, 2, 64, 66):
        sample, block = periods(control)
        add(f"rate.bits_{control}", [sample, block, block*8, [CLOCK, block]])
    for tick in (1 << 53, 1 << 63, U64):
        add(f"clock.wide_{tick}", [list(counter_after(0, tick, p, 0)) for p in (FAST, SLOW)],
            "arithmetic")
    add("clock.equal_target_full_wrap", [list(counter_after(19, n*FAST, FAST, 19))
                                         for n in (0, U32, U32+1)], "arithmetic")
    # Absolute deadlines beyond the uint64 domain have no representable event.
    add("clock.last_deadline", [deadline(U64-8*FAST, FAST), deadline(U64-8*FAST+1, FAST)],
        "arithmetic")
    d = Device()
    add("register.reset", [d.read_register(a, w) for a, (_, w) in sorted(REGISTERS.items())])
    d.advance(0, write=(AI+12, 4, 2))
    d.advance(0, write=(AI, 4, 1))
    snapshots = []
    for tick, store in ((SLOW-1, None), (SLOW, None), (SLOW+9, 3),
                        (SLOW+FAST+8, None), (SLOW+FAST+9, None), (SLOW+FAST+12, 7),
                        (SLOW+FAST+15, 15), (SLOW+FAST+18, 6), (90000, None),
                        (90003, 0x77)):
        d.advance(tick, write=(AI, 4, store) if store is not None else None)
        snapshots.append([d.ai.count, d.read_register(AI, 4), d.lines()])
    add("clock.rate_pstat_compare_ack_reset", snapshots)
    d = Device()
    d.ai.count = U32-1
    d.advance(0, write=(AI, 4, 7))
    wrap = []
    for tick in (FAST, 2*FAST-1, 2*FAST, 3*FAST):
        d.advance(tick, write=(AI, 4, 15) if tick == 2*FAST else None)
        wrap.append([d.ai.count, d.lines()])
    add("clock.wrap_ack_at_match", wrap)
    d = Device()
    d.advance(0, write=(AI+4, 4, 0x9876abcd))
    d.advance(0, write=(AI+8, 4, 17))
    d.advance(0, write=(DSP+58, 2, 19))
    add("register.volume_and_readonly", [d.volume, d.ai.count, d.read_register(DSP+58, 2)])
    bad = [(a, w) for a in (DSP, DSP+2, DSP+4, DSP+6, DSP+0x34, DSP+0x38,
                             DSP+0x20, DSP+0x2a, AI+0x10) for w in (2, 4)]
    bad.extend((addr, 6-width) for addr, (_, width) in REGISTERS.items())
    bad.extend([(AI+1, 4), (DSP+11, 2), (AI, 1), (DSP+54, 1)])
    for a, w in bad:
        snapshot = d.guest_hash()
        read, write = d.read_register(a, w), d.advance(0, write=(a, w, 1))
        add(f"register.absent_{a:08x}_{w}", [read, write, snapshot == d.guest_hash()])

    for bit in range(16):
        d = Device()
        d.dma.status = True
        d.dsp_masks = 16
        # Try to acknowledge and drop the previously enabled mask in every mixed write.
        word = 12 | (1 << bit)
        status = d.advance(0, write=(DSP+10, 2, word))
        add(f"csr.bit_{bit}", [word, status, d.csr(), d.lines()])
    for word in (0, 8, 0x1fc, 0xffff):
        d.dma.status, d.dsp_masks = True, 16
        status = d.advance(0, write=(DSP+10, 2, word))
        add(f"csr.word_{word:04x}", [status, d.csr(), d.lines()])

    d = Device()
    d.advance(0, write=(DSP+48, 2, 0xfd7f))
    d.advance(0, write=(DSP+50, 2, 0xffff))
    d.advance(0, write=(DSP+54, 2, 0x8002))
    # Current run spans the last valid and first invalid blocks; program next run meanwhile.
    dma = d.dma
    dma.ram[dma.current] = tape_block(512)
    bounds = []
    for tick, write in ((0, None), (3, (DSP+48, 2, 0xfc00)),
                        (6, (DSP+50, 2, 0x43)), (9, (DSP+54, 2, 0x8001)),
                        (8*FAST, None), (16*FAST, None),
                        (16*FAST+3, (DSP+10, 2, 20)), (16*FAST+6, (DSP+10, 2, 28)),
                        (24*FAST, None)):
        d.advance(tick, write=write)
        bounds.append([dma.start, dma.length, dma.current, dma.remaining,
                       d.read_register(DSP+58, 2), dma.reads, dma.refused, d.csr(), d.lines()])
    add("dma.program_current_bounds_reload", bounds)
    add("dma.invalid_bytes", dma.window.read(8, 1))
    d.advance(24*FAST+3, write=(DSP+54, 2, 0))
    d.advance(32*FAST)
    d.advance(32*FAST+3, write=(DSP+10, 2, 28))
    d.advance(32*FAST+6, write=(DSP+54, 2, 0x8000))
    d.advance(40*FAST+6)
    add("dma.disabled_zero", [dma.window.read(24, 1), dma.window.read(32, 1),
                              dma.reads, dma.refused, d.csr(), dma.remaining])
    d = Device()
    d.advance(0, write=(DSP+54, 2, 0xffff))
    add("dma.maximum_length", [d.dma.remaining, d.read_register(DSP+58, 2), d.dma.due])
    d.advance(8*FAST, write=(AI, 4, 64))
    d.advance(8*FAST+8*SLOW-1)
    before = d.dma.window.end
    d.advance(8*FAST+8*SLOW)
    add("dma.rate_at_capture", [before, d.dma.window.read(7, 2), d.dma.window.read(8, 1)])
    for write in ("ram", "mmio"):
        for mask in (0, 32, 64, 360):
            add(f"order.{write}_{mask}", tied_run([], mask, write))

    tape = b"".join(tape_bytes(i) for i in range(4096))
    add("tape.digest_be", hashlib.sha256(tape).hexdigest(), "arithmetic")
    spots = [0, 1, 63, 64, 127, 128, 255, 256, 4031, 4032, 4095]
    add("tape.spots_be", [[n, tape[4*n:4*n+4].hex()] for n in spots], "arithmetic")
    add("tape.position_tags", [len({tape[n+1:n+2]+tape[n+3:n+4] for n in range(0,len(tape),4)}),
                               sum((tape[n+2] ^ tape[n-2]) >= 128 for n in range(4,len(tape),4))],
        "arithmetic")


def native_cases(results):
    d = Device()
    d.dma.ram[0] = tape_block(125)
    d.advance(0, write=(DSP+54, 2, 0x8001))
    d.advance(8*FAST)
    d.stopped = True
    status = d.advance(24*FAST)
    one = d.dma.window.read(7, 1)
    results["reader.stop_drain"] = ("project-defined", [status, query(d), one, d.dma.window.read(8, 4)])
    d.stopped = False
    for name, options in (("null_machine", {}), ("null_info", {}),
                          ("capability_before_size", dict(capability=False, valid_size=False)),
                          ("size", dict(valid_size=False)), ("null_samples", {}),
                          ("stale_generation", dict(generation=0)), ("future_generation", dict(generation=2)),
                          ("future_serial", dict(cursor=9)), ("query_bad_size", dict(query_only=True, valid_size=False)),
                          ("query_no_cap", dict(query_only=True, capability=False))):
        info, samples = ["poison-info"], ["poison-samples"]
        before = d.guest_hash(), list(d.dma.window.frames), query(d)
        status = native_call(None if name == "null_machine" else d,
                             None if name == "null_info" else info,
                             None if name == "null_samples" else samples, **options)
        results["reader."+name] = ("project-defined", [status, info, samples,
                                     before == (d.guest_hash(), list(d.dma.window.frames), query(d))])
    info, samples = [], ["tail", "tail"]
    native_call(d, info, samples, cursor=7, capacity=2)
    results["reader.partial_buffer"] = ("project-defined", [info[0], samples])
    query_info = []
    native_call(d, query_info, None, query_only=True)
    results["reader.query"] = ("project-defined", query_info)
    status = native_call(d, info, None, capacity=0)
    results["reader.zero_capacity"] = ("project-defined", [status, info[0]])
    guest = d.guest_hash()
    before = list(d.dma.window.frames)
    d.dma.window = Window()
    hash_excluded = d.guest_hash() == guest
    d.dma.window.append(8*FAST, FAST, "pcm", tape_block(125))
    d.advance(8*FAST, write=(AI+4, 4, 7))
    results["reader.hash_boundary"] = ("project-defined", [bool(before), hash_excluded,
                                                             d.guest_hash() != guest])
    for operation in ("failed_load", "reset", "load"):
        d.advance(d.tick + 8*FAST)
        before = query(d), d.guest_hash(), list(d.dma.window.frames)
        status = d.replace(operation)
        after = query(d), d.guest_hash(), list(d.dma.window.frames)
        old = native_call(d, [], [], generation=before[0][0], cursor=0)
        results["epoch."+operation] = ("project-defined", [status, query(d), before == after, old])
    d.generation = U64
    d.advance(8*FAST)
    for operation in ("reset", "load"):
        before = query(d), d.guest_hash(), list(d.dma.window.frames)
        status = d.replace(operation)
        results["epoch.exhausted_"+operation] = ("project-defined", [status, before ==
                                                (query(d), d.guest_hash(), list(d.dma.window.frames))])
    d = Device()
    d.advance((WINDOW+16)*FAST)
    view = d.dma.window
    results["reader.overrun"] = ("project-defined", [query(d), view.read(3, 2), view.read(15, 1)])


def observations():
    dma = DMA()
    dma.ram = {0: tape_block(125), 32: tape_block(133)}
    dma.program(30, 2, True)
    dma.advance(80957)
    counts = [dma.window.end]
    dma.advance(80958)
    counts.append(dma.window.end)
    partial = dma.window.read(3, 2)
    dma.advance(161886)
    counts.append(dma.window.end)
    result = {"tracer.capture": ("project-defined", counts),
            "tracer.partial": ("project-defined", partial),
            "tracer.cross_block": ("project-defined", dma.window.read(7, 3))}
    device_cases(result)
    native_cases(result)
    return result


def unique_keys(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"duplicate JSON field {key}")
        data[key] = value
    return data


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def check(fixture, results):
    if set(fixture) != {"ai_model_version", "cases"} or encoded(fixture["ai_model_version"]) != str(VERSION):
        raise ValueError("unexpected model schema or version")
    seen = set()
    for row in fixture["cases"]:
        name = row["id"]
        if name in seen or name not in results or set(row) != {"id", "label", "expected"}:
            raise ValueError(f"{name}: duplicate, unknown or malformed case")
        seen.add(name)
        label, actual = results[name]
        if row["label"] != label or label not in LABELS or encoded(row["expected"]) != encoded(actual):
            raise ValueError(f"{name}: label or value differs; derived {encoded(actual)}")
    if seen != set(results):
        raise ValueError(f"missing cases {sorted(set(results) - seen)}")


def reject(fixture, results, name):
    try:
        check(fixture, results)
    except ValueError as exc:
        if name in str(exc):
            return
        raise
    raise ValueError(f"{name}: negative control escaped")


def check_stepper():
    # A tick at a time, never using the closed form, a modulus-distance test,
    # or an event deadline. Small periods exercise boundaries densely.
    def compare(count, target, period, elapsed):
        actual, pending = count, False
        phase = 0
        for _ in range(elapsed):
            phase += 1
            if phase == period:
                phase = 0
                actual = (actual + 1) & U32
                pending |= actual == target
        if counter_after(count, elapsed, period, target) != (actual, pending):
            raise ValueError(f"slow counter disagreement: {count} {target} {period} {elapsed}")

    for period in (2, 3, 11, FAST, SLOW):
        for count in (0, U32-1):
            for offset in (0, 1, 2):
                for elapsed in (0, period-1, period, period+1, 2*period, 2*period+1):
                    compare(count, (count+offset) & U32, period, elapsed)
    rng = random.Random(2202)
    for _ in range(2048):
        count = rng.choice((rng.randrange(1 << 32), U32-rng.randrange(7)))
        compare(count, (count+rng.randrange(12)) & U32, rng.randrange(1, 32), rng.randrange(300))

    # Independently step one frame clock through an AIDFR change during the first
    # block. Only the eighth frame publishes each group; old spacing survives.
    phase = frames = 0
    period, available = FAST, []
    fragment = []
    for tick in range(1, 8*FAST + 16*SLOW + 1):
        phase += 1
        if phase != period:
            continue
        phase = 0
        fragment.append((tick, period))
        if len(fragment) == 8:
            available.extend(fragment)
            fragment = []
            period = SLOW
            frames += 8
    d = Device()
    d.advance(0, write=(DSP+54, 2, 0x8003))
    d.advance(3*FAST+3, write=(AI, 4, 64))
    d.advance(8*FAST + 16*SLOW)
    actual = [(t, p) for t, p, _, _ in d.dma.window.frames]
    if frames != 24 or actual != available:
        raise ValueError("slow DMA frame clock disagrees across AIDFR change")


def independent_readers():
    # Read through the native model entry point. Each reader owns its cursor.
    # A late reader and a frequent reader must see the same exact tagged samples.
    stop = 8*FAST + 16*SLOW
    def collect(extra_cuts, caps):
        device = Device()
        for i in range(3):
            device.dma.ram[32*i] = tape_block(120 + 8*i)
        device.advance(0, write=(DSP+54, 2, 0x8003))
        cursors, logs = [0, 0], [[], []]
        for tick in sorted({3*FAST, stop, *extra_cuts}):
            device.advance(tick, write=(AI, 4, 64) if tick == 3*FAST else None)
            for reader in range(2):
                if reader == 1 and tick != stop:
                    continue
                while cursors[reader] < device.dma.window.end:
                    info, out = [], []
                    status = native_call(device, info, out, cursor=cursors[reader],
                                         capacity=caps[reader])
                    if status != "ok" or not out:
                        raise ValueError("reader lost progress")
                    first, spacing = info[0]["first_frame_tick"], info[0]["rate"][1]
                    logs[reader].extend((first+i*spacing, pair) for i, pair in enumerate(out))
                    cursors[reader] = info[0]["next"]
        return logs

    expected = []
    for j in range(24):
        n = j + 120
        tick = (j+1)*10116 if j < 8 else 80928 + (j-7)*15174
        # An independent signed arithmetic interpretation of the four tape bytes.
        left = ((n & 127) - (128 if n & 128 else 0)) * 256
        right = (16384 if n % 128 < 64 else -16384) + n
        expected.append((tick, [left, right]))
    for cuts, caps in (([], [3, 100]), ([80927, 80928, 202320, 202321], [1, 7])):
        if collect(cuts, caps) != [expected, expected]:
            raise ValueError("independent reader samples/ticks diverged across partitions")


def self_test(fixture, results):
    check_stepper()
    independent_readers()
    for write in ("ram", "mmio"):
        splits = sorted(random.Random(2202).sample(range(1, 16*FAST), 83))
        for cuts in (splits, [8*FAST-1, 8*FAST, 8*FAST+1]):
            actual = tied_run(cuts, 360, write)
            if actual != results[f"order.{write}_360"][1]:
                raise ValueError(f"order.{write}_360: split changed observations")
    if set(label for label, _ in results.values()) != set(LABELS):
        raise ValueError("missing evidence label")
    duplicate = dict(fixture, cases=fixture["cases"] + [fixture["cases"][0]])
    reject(duplicate, results, fixture["cases"][0]["id"])
    # Any damaged literal, including each refusal and order case, must identify itself.
    for index, original in enumerate(fixture["cases"]):
        altered = fixture["cases"].copy()
        altered[index] = dict(original, expected="corrupt")
        reject(dict(fixture, cases=altered), results, original["id"])
    for variant in ("swapped", "byte", "capture-tick"):
        wrong = copy.deepcopy(fixture)
        row = next(r for r in wrong["cases"] if r["id"] == "tracer.partial")
        if variant == "swapped":
            row["expected"]["samples"][0].reverse()
        elif variant == "byte":
            row["expected"]["samples"][0][0] ^= 1
        else:
            row["expected"]["first_frame_tick"] = 80958
        reject(wrong, results, row["id"])
    for name, path, wrong_value in (
            ("rate.bits_2", [1], SLOW),
            ("clock.rate_pstat_compare_ack_reset", [3, 0], 2),
            ("order.ram_360", [2, 0], 16384),
            ("csr.bit_11", [2], 4),
            ("reader.stale_generation", [0], "ok"),
            ("reader.overrun", [1, "lost"], 12)):
        wrong = copy.deepcopy(fixture)
        value = next(row["expected"] for row in wrong["cases"] if row["id"] == name)
        for key in path[:-1]:
            value = value[key]
        value[path[-1]] = wrong_value
        reject(wrong, results, name)


# End of frozen audio model v1.

MODEL_FILE = "tools/ai_reference.py"
RECORDED_SOURCES = ".planning/phases/22-gate-cost-and-oracle/22-ORACLE-SOURCES.md"
SOURCES = "fixtures/ai-oracle/source-inventory.md"
PHASE_START = "fixtures/ai-oracle/phase-entry.txt"
FREEZE = "fixtures/ai-oracle/freeze.json"
INPUTS = (MODEL_FILE, VECTORS, SOURCES)
MODEL_END = b"\n# End of frozen audio model v1.\n"
GUEST_ORACLE = "fixtures/ai/oracle.json"
GUEST_ELF = "fixtures/ai-probe/probe.elf"
GUEST_SHA = "85c28c98e211c2b73cd71955b787dfc45a89de2e34118b036469a777dccc2d34"


def digest(path, data):
    if path == MODEL_FILE:
        if data.count(MODEL_END) != 1:
            raise ValueError("model semantic delimiter is missing or ambiguous")
        data = data.split(MODEL_END)[0] + MODEL_END
    return hashlib.sha256(data).hexdigest()


def git_command(*args):
    # Prevent an enclosing Git hook, alternate index or replacement object from
    # redirecting the proof to a different repository or synthetic parent chain.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0", LC_ALL="C")
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, env=env)


def git(*args):
    result = git_command(*args)
    if result.returncode:
        raise ValueError(f"git {args[0]} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def oid(value):
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", value):
        raise ValueError("invalid Git object identity")
    return value


def strict_ancestor(older, newer):
    if older == newer:
        return False
    relation = git_command("merge-base", "--is-ancestor", older, newer)
    if relation.returncode not in (0, 1):
        raise ValueError("cannot resolve required ancestry")
    return relation.returncode == 0


def introduced(path):
    ids = git("log", "--full-history", "--diff-filter=A", "--format=%H", "HEAD", "--",
              path).decode().splitlines()
    if len(ids) != 1:
        raise ValueError(f"expected one committed introduction of {path}, found {len(ids)}")
    return oid(ids[0])


def tree_blob(commit, path):
    entry = git("ls-tree", commit, "--", path).decode().splitlines()
    if len(entry) != 1:
        raise ValueError(f"{path} missing from {commit}")
    mode, kind, identity, listed = entry[0].split()
    if listed != path or kind != "blob" or mode not in ("100644", "100755"):
        raise ValueError(f"invalid blob entry for {path}")
    return oid(identity)


def check_history():
    root = git_command("rev-parse", "--show-toplevel")
    if not (ROOT / ".git").exists() and not (ROOT / ".git").is_symlink():
        if root.returncode == 0 and Path(root.stdout.decode().strip()).resolve() != ROOT:
            return {"status": "history_unavailable", "reason": "nested_export"}
        if root.returncode == 128 and b"not a git repository" in root.stderr.lower():
            return {"status": "history_unavailable", "reason": "export"}
    if root.returncode or Path(root.stdout.decode().strip()).resolve() != ROOT:
        raise ValueError("cannot establish checkout identity")
    shallow = git("rev-parse", "--is-shallow-repository").strip()
    if shallow == b"true":
        return {"status": "history_unavailable", "reason": "shallow"}
    if shallow != b"false":
        raise ValueError("invalid shallow status")
    # A legacy graft also replaces the parent chain, independently of replace refs.
    grafts = Path(git("rev-parse", "--git-path", "info/grafts").decode().strip())
    if (ROOT / grafts).is_file() and (ROOT / grafts).stat().st_size:
        raise ValueError("grafted Git ancestry")
    anchor, freeze = introduced(PHASE_START), introduced(FREEZE)
    if git("diff-tree", "-m", "--root", "--no-commit-id", "-r", "--name-only",
           anchor, "--", "src", "include"):
        raise ValueError("production changed in the phase start commit")
    if not strict_ancestor(anchor, freeze):
        raise ValueError("phase start must strictly precede complete freeze")
    manifest_bytes = (ROOT / FREEZE).read_bytes()
    freeze_blob = tree_blob(freeze, FREEZE)
    if (git("cat-file", "blob", freeze_blob) != manifest_bytes
            or tree_blob("HEAD", FREEZE) != freeze_blob):
        raise ValueError("freeze manifest differs from its committed introduction")
    manifest = json.loads(manifest_bytes, object_pairs_hook=unique_keys)
    if (set(manifest) != {"ai_model_version", "phase_start", "inputs_sha256"}
            or encoded(manifest["ai_model_version"]) != str(VERSION)
            or manifest["phase_start"] != git("show", f"{anchor}:{PHASE_START}").decode().strip()
            or set(manifest["inputs_sha256"]) != {MODEL_FILE, VECTORS, RECORDED_SOURCES}):
        raise ValueError("incomplete or incorrect freeze manifest")
    blobs = {FREEZE: freeze_blob}
    for path in INPUTS:
        pin = manifest["inputs_sha256"][RECORDED_SOURCES if path == SOURCES else path]
        blobs[path] = tree_blob(freeze, path)
        for data in (git("cat-file", "blob", blobs[path]),
                     git("cat-file", "blob", tree_blob("HEAD", path)), (ROOT / path).read_bytes()):
            if digest(path, data) != pin:
                raise ValueError(f"{path}: incomplete or changed frozen input")
    fixture = json.loads((ROOT / VECTORS).read_bytes(), object_pairs_hook=unique_keys)
    check(fixture, observations())
    if git("status", "--porcelain", "--untracked-files=normal", "--", "src", "include"):
        raise ValueError("uncommitted production changes have no verifiable ancestry")
    # --full-history traverses merged side branches even when their changes were
    # subsequently reverted or the merge took the other parent's production tree.
    commits = [oid(s) for s in git("rev-list", "--full-history", "--reverse", "--topo-order",
                                   anchor+"..HEAD", "--", "src", "include").decode().splitlines()]
    for candidate in commits:
        if not strict_ancestor(freeze, candidate):
            raise ValueError(f"complete freeze is not a strict ancestor of production {candidate}")
    return {"status": "oracle_before_device_verified" if commits else "oracle_frozen_awaiting_device",
            "phase_start": anchor, "freeze": freeze, "blobs": blobs,
            "first_production": commits[0] if commits else None}


def guest_schedule(product, fixture):
    """Trace the admitted ELF's specific control flow, without executing the core."""
    if len(product) != 1240 or digest(GUEST_ELF, product) != GUEST_SHA:
        raise ValueError("selected audio guest bytes differ")
    # The identity above pins the layouts and instruction semantics reviewed
    # in Phase 22. Read the linked locations to keep the trace auditable.
    header = struct.unpack_from(">16sHHIIIIIHHHHHH", product)
    entry, phoff, phsize, phnum = header[4], header[5], header[9], header[10]
    words = {}
    for _, offset, va, _, size, _, _, _ in struct.iter_unpack(
            ">8I", product[phoff:phoff + phsize * phnum]):
        words.update({va + 4*i: word for i, (word,) in enumerate(
            struct.iter_unpack(">I", product[offset:offset + size]))})

    def span(first, last):
        return len([words[address] for address in range(first, last + 4, 4)])

    def branch(pc):
        word = words[pc]
        if word >> 26 == 18:
            width = 26
        elif word >> 26 == 16:
            width = 16
        else:
            raise ValueError("guest trace expected a branch")
        offset = word & ((1 << width) - 4)
        return pc + (offset - (1 << width) if offset >= 1 << (width - 1) else offset)

    # Entry calls audio_main; audio_main calls audio_fill. CTR starts at
    # 4096 from the immediate at the fill entry. The loop's closing bdnz
    # retires once for every generated word, including the last one.
    main_call, fill_call, fill_end = entry + 8, 0x8000380c, 0x80004050
    main, fill, fill_loop = branch(main_call), branch(fill_call), branch(fill_end)
    frames = words[fill] & 0xffff
    fill_prefix = span(fill, fill_loop - 4)
    fill_each = span(fill_loop, fill_end)
    before_setup = (span(entry, main_call) + span(main, fill_call)
                    + fill_prefix + frames * fill_each + 1)  # fill blr
    setup = {"counter_start": 0x8000383c, "dma_enable": 0x8000385c, "preprogram": 0x80003864}
    # Stores use the tick at the start of the instruction; the next fetch
    # after delivery enters the vector with no guest time consumed.
    retire_ticks, timebase_divisor = 3, 12
    ticks = {name: (before_setup + span(fill_call + 4, address) - 1) * retire_ticks
             for name, address in setup.items()}
    dma_start = ticks["dma_enable"]
    block_period = 8 * FAST
    buffers, blocks_per_buffer = 64, 8
    compare = words[0x80003828] & 0xffff
    ai_due = ticks["counter_start"] + compare * FAST
    vector = 0x80000500
    isr = branch(vector)
    # The compare precedes AID #32 by 24 ticks. This invocation has already
    # saved PI cause before the AID line asserts, so it takes the AI-only
    # path and returns before the AID handler can snapshot TBL.
    ai_return = ai_due + retire_ticks * (1 + span(isr, 0x8000322c) + 1)
    aid_due = [dma_start + n * blocks_per_buffer * block_period
               for n in range(1, buffers + 1)]
    if [i for i, due in enumerate(aid_due) if ai_due < due < ai_return] != [31]:
        raise ValueError("guest compare/AID overlap differs from the reviewed trace")
    aid_entry = [max(due, ai_return) if due > ai_due else due for due in aid_due]
    tbl = [(tick + retire_ticks) // timebase_divisor for tick in aid_entry]
    # Final AID-only path skips the AI section and jumps to the completion
    # path. Include rfi so the bounded observation ends back at the wait.
    final_isr_insns = (1 + span(isr, 0x80003210) + span(branch(0x80003210), 0x80003250)
                       + span(branch(0x80003250), 0x8000328c))
    finish = aid_due[-1] + final_isr_insns * retire_ticks
    tape_sha = hashlib.sha256(b"".join(tape_bytes(n) for n in range(frames))).hexdigest()
    frozen_tape, = (row["expected"] for row in fixture["cases"] if row["id"] == "tape.digest_be")
    if (frames, fill_prefix, fill_each, ticks["counter_start"], dma_start, finish, tape_sha) != (
            4096, 8, 13, 159825, 159849, 41595060, frozen_tape):
        raise ValueError("audio guest trace differs from known anchors")
    return {
        "version": 1,
        "ancestry": {
            "product": {"path": GUEST_ELF, "bytes": len(product), "sha256": GUEST_SHA},
            "frozen_model": {"path": MODEL_FILE, "sha256": digest(MODEL_FILE, Path(__file__).read_bytes())},
            "frozen_vectors": {"path": VECTORS, "tape_case": "tape.digest_be"},
            "derivation": "Linked instruction spans, original guest control flow and frozen model 1 arithmetic",
        },
        "layout": {"entry": entry, "vector": vector, "isr": isr, "setup": main,
                   "fill": fill, "mailbox": 0x80000a00, "tape_address": 0x80010000,
                   "wait_pc": 0x80003120},
        "schedule": {"ticks_per_retired": retire_ticks, "timebase_divisor": timebase_divisor,
                     "fill_prefix_instructions": fill_prefix, "fill_instructions_per_frame": fill_each,
                     "retired_before_setup_stores": before_setup, "setup_ticks": ticks,
                     "ai_compare": compare, "ai_due_tick": ai_due, "ai_return_tick": ai_return,
                     "block_period_ticks": block_period, "first_capture_tick": dma_start + block_period,
                     "completion_tick": finish - 2 * retire_ticks, "finish_tick": finish,
                     "finish_retired": finish // retire_ticks,
                     "aid_due_ticks": aid_due, "aid_entry_ticks": aid_entry, "aid_tbl": tbl,
                     "handoff_buffer_indices": list(range(2, buffers))},
        "output": {"frames": frames, "bytes": frames * 4, "sha256": tape_sha,
                   "rate_numerator": CLOCK, "rate_denominator": FAST,
                   "channels": ["left", "right"], "first_frame_tick": dma_start + FAST,
                   "last_frame_tick": aid_due[-1], "disabled_prefix_frames": 8 * (dma_start // block_period),
                   "first_disabled_tick": FAST},
        "mailbox": {"completion": 1, "timeout": 2, "ai_count": 1, "aid_count": buffers,
                    "handoffs": buffers - 2, "completed_frames": frames, "external_entries": buffers + 1},
    }


def check_guest_oracle(root, fixture):
    with (root / GUEST_ELF).open("rb") as stream:
        guest = guest_schedule(stream.read(1241), fixture)
    with (root / GUEST_ORACLE).open("rb") as stream:
        saved = stream.read(16385)
    expected = (json.dumps(guest, indent=2, sort_keys=True) + "\n").encode()
    if saved != expected:
        raise ValueError("independent audio guest schedule mismatch")
    return guest


def check_c_literals(path, fixture):
    """Check C literals against the frozen vectors and, when used, the guest trace."""
    text = Path(path).read_text()
    rows = {row["id"]: row["expected"] for row in fixture["cases"]}
    tags = re.findall(r"(0[xX][0-9a-fA-F]+|[0-9]+)[uUlL]*\s*/\*\s*ref:([A-Za-z0-9_.]+)\s*\*/", text)
    required = {"rate.bits_2.0", "rate.bits_2.2"}
    present = {tag for _, tag in tags}
    if not required.issubset(present):
        print("AI_REF_MISSING " + sorted(required - present)[0])
        sys.exit(1)
    guest = check_guest_oracle(ROOT, fixture) if any(tag.startswith("guest.") for tag in present) else None
    names = sorted(rows, key=len, reverse=True)
    for literal, tag in tags:
        try:
            if tag.startswith("guest."):
                value, suffix = guest, tag[len("guest."):]
            else:
                case = next(name for name in names if tag == name or tag.startswith(name + "."))
                value, suffix = rows[case], tag[len(case):].lstrip(".")
            for part in suffix.split(".") if suffix else ():
                value = value[int(part)] if part.isdigit() else value[part]
        except (KeyError, IndexError, TypeError, ValueError, StopIteration):
            print("AI_REF_MISSING " + tag)
            sys.exit(1)
        observed = int(literal, 16 if literal.lower().startswith("0x") else 10)
        if type(value) is not int or observed != value:
            print("AI_REF_MISMATCH " + tag)
            sys.exit(1)
    print("AI_REF_PASS vectors=%d tags=%d" % (len(rows), len(tags)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group(required=True)
    for flag in ("check", "labels", "self-test", "check-history", "guest-output"):
        flags.add_argument("--" + flag, action="store_true")
    parser.add_argument("source", nargs="?")
    args = parser.parse_args()
    if args.check_history:
        try:
            print(encoded(check_history()))
        except (ValueError, OSError, KeyError, TypeError) as error:
            print(encoded({"status": "history_error", "reason": str(error)}))
            sys.exit(1)
        return
    fixture = json.loads((ROOT / VECTORS).read_text(), object_pairs_hook=unique_keys)
    results = observations()
    check(fixture, results)
    if args.guest_output:
        if args.source is not None:
            parser.error("a C source is only valid with --check")
        guest = check_guest_oracle(ROOT, fixture)
        print("AI_GUEST_OUTPUT first_frame_tick=%d" % guest["output"]["first_frame_tick"])
        return
    if args.source is not None:
        if not args.check or args.labels or args.self_test:
            parser.error("a C source is only valid with --check")
        check_c_literals(args.source, fixture)
        return
    if args.self_test:
        self_test(fixture, results)
    output = {"status": "passed", "ai_model_version": VERSION, "cases": len(results)}
    if args.labels:
        output["labels"] = LABELS
    print(encoded(output))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
