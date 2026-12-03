#!/usr/bin/env python3
"""Build and admission tooling of the ISR guest fixture (fixtures/irq): tracer stage.

  build_irq.py --scratch DIR            validate the pinned sources and product, write DIR/irq.elf and
                                        DIR/irq_fixture.h (no admission marker is read or written)
  build_irq.py --compare-counters FILE  compare the counters JSON line in FILE with the oracle's counters
                                        (python3 -I tools/irq_reference.py --guest-counters)

Neither mode invokes the guest producer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_surface  # read-only: the producer pins and the pinned argv

ROOT = build_surface.ROOT
FIXTURE = ROOT / 'fixtures/irq'
PROBE_DIR = ROOT / 'fixtures/irq-probe'
SOURCE_NAMES = ('guest.c', 'start.s', 'link.ld')
# Source pins: the deciding sources of the Phase 19 gate decision (fixtures/irq-probe/gate-decision.json).
SOURCE_DIGESTS = {
    'guest.c': 'f09b93f21e17fe2e168515881287403de33536edf99487f36d86d80be37ce15f',
    'start.s': '1ca48f475dca3283e154c17fcc655538d9481c6d3159b3bbc8c157eb7eb6194a',
    'link.ld': '7020272eb6c39d647bb014e9c7827187ea78959dbde614c13bea88b758511858',
}
PRODUCT_NAME = 'irq.elf'
PRODUCT_SHA = 'e1dfb90558a5c07715f885d0ef0470f562c18472f4ae46cb491b99d2bfcb1900'
ENTRY = 0x80003100
ELF_LIMIT = 1024 * 1024
TEXT_LIMIT = 1024 * 1024
COUNTER_KEYS = ('vi_entries', 'si_entries', 'dec_entries', 'spurious_entries', 'ext_entries', 'frame_word')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path, limit=TEXT_LIMIT):
    with Path(path).open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'irq excessive file: ' + Path(path).name)
    return data


def strict(text):
    require(len(text) <= TEXT_LIMIT, 'irq JSON size')

    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'irq duplicate JSON key')
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError('irq nonfinite JSON')

    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)
    except RecursionError:
        raise ValueError('irq JSON nesting') from None


def check_sources(fixture):
    for name in SOURCE_NAMES:
        require(sha(read(fixture / name, 256 * 1024)) == SOURCE_DIGESTS[name],
                'irq source digest differs from the Phase 19 gate decision: ' + name)


def check_decision():
    """The pins of the deciding record must equal the committed probe files."""
    decision = strict(read(PROBE_DIR / 'gate-decision.json').decode())
    require(decision.get('deciding_sources_sha256') == SOURCE_DIGESTS, 'irq gate decision source pins')
    require(decision.get('probe_elf_sha256') == PRODUCT_SHA == sha(read(PROBE_DIR / 'probe.elf', ELF_LIMIT)),
            'irq gate decision product pin')
    require(decision.get('probe_report_sha256') == sha(read(PROBE_DIR / 'probe-report.json')),
            'irq gate decision report pin')
    require(decision.get('outcome') == 'within-cut', 'irq gate decision outcome')


def check_product(fixture):
    product = read(fixture / 'fixture.elf', ELF_LIMIT)
    require(sha(product) == PRODUCT_SHA, 'irq product digest')
    require(product == read(PROBE_DIR / 'probe.elf', ELF_LIMIT), 'irq product differs from the probe product')
    require(product[:7] == b'\x7fELF\x01\x02\x01' and struct.unpack_from('>I', product, 24)[0] == ENTRY,
            'irq product entry')
    return product


def header(data):
    values = ','.join('0x%02x' % byte for byte in data)
    return ('/* Exact admitted compiler bytes; no guest compilation is performed here. */\n'
            'static const unsigned char irq_fixture[] = {' + values + '};\n').encode()


def scratch(out, fixture):
    check_sources(fixture)
    check_decision()
    product = check_product(fixture)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'irq.elf').write_bytes(product)
    (out / 'irq_fixture.h').write_bytes(header(product))
    return {'status': 'passed', 'guest_producer_invocations': 0, 'product_sha256': sha(product)}


def oracle_counters():
    result = subprocess.run([sys.executable, '-I', str(ROOT / 'tools/irq_reference.py'), '--guest-counters'],
                            capture_output=True, text=True, check=True, timeout=60)
    return strict(result.stdout)


def compare_counters(path):
    """Print the agreement line; return 0 when equal, 1 on the first differing key."""
    live = oracle_counters()
    got = strict(read(path).decode().strip())
    require(type(live) is dict and set(live) == set(COUNTER_KEYS), 'irq oracle counters shape')
    require(type(got) is dict and set(got) == set(COUNTER_KEYS), 'irq counters line shape')
    for key in COUNTER_KEYS:
        if type(got[key]) is not int or got[key] != live[key]:
            print('tracer_agreement: differ ' + key)
            return 1
    print('tracer_agreement: equal')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--scratch', type=Path, metavar='DIR')
    modes.add_argument('--compare-counters', type=Path, metavar='FILE')
    parser.add_argument('--fixture-dir', type=Path, default=FIXTURE)
    args = parser.parse_args()
    if args.scratch is not None:
        print('IRQ_SCRATCH_PASS ' + json.dumps(scratch(args.scratch.resolve(), args.fixture_dir.resolve()),
                                              sort_keys=True))
        return 0
    return compare_counters(args.compare_counters)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError, struct.error, json.JSONDecodeError) as error:
        print('IRQ_PROOF_FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
