#!/usr/bin/env python3
"""Offline negative controls for the upstream fetch and the workload command (no network, no compiler, no runner).

Run as: python3 -I tests/workload_controls.py
Every case builds its inputs in memory or in a temporary directory and prints one CONTROL line; any accepted bad input exits 1."""
import argparse
import contextlib
import io
import json
import os
import socket
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import run_workloads  # noqa: E402
import upstream_fetch as uf  # noqa: E402

CASES = []


def case(fn):
    CASES.append(fn)
    return fn


def refused(fn, *args, exc=(uf.Refused,), **kw):
    try:
        fn(*args, **kw)
    except exc:
        return True
    return False


def fixture():
    files = {'a.c': b'int a;\n', 'b.h': b'#define B 1\n'}
    up, allfiles = uf.fake_upstream(files)
    return up, allfiles


@case
def good_archive_verifies_and_extra_member_is_ignored():
    up, allfiles = fixture()
    got = uf.extract_verified(uf.synthetic(allfiles, up['commit'], extra=[('extra.txt', b'not admitted')]), up)
    assert got == allfiles and 'extra.txt' not in got


@case
def flipped_byte_refused():
    up, allfiles = fixture()
    bad = dict(allfiles, **{'a.c': b'int b;\n'})  # same length, different byte
    assert refused(uf.extract_verified, uf.synthetic(bad, up['commit']), up)


@case
def length_change_refused():
    up, allfiles = fixture()
    bad = dict(allfiles, **{'a.c': b'int a;\n\n'})
    assert refused(uf.extract_verified, uf.synthetic(bad, up['commit']), up)


@case
def missing_file_refused():
    up, allfiles = fixture()
    bad = {k: v for k, v in allfiles.items() if k != 'a.c'}
    assert refused(uf.extract_verified, uf.synthetic(bad, up['commit']), up)


@case
def missing_license_evidence_refused():
    up, allfiles = fixture()
    bad = {k: v for k, v in allfiles.items() if k != 'LICENSE'}
    assert refused(uf.extract_verified, uf.synthetic(bad, up['commit']), up)


@case
def license_digest_mismatch_refused():
    up, allfiles = fixture()
    bad = dict(allfiles, LICENSE=b'other text\n\n')
    assert refused(uf.extract_verified, uf.synthetic(bad, up['commit']), up)


@case
def traversal_member_refused():
    up, allfiles = fixture()
    assert refused(uf.extract_verified, uf.synthetic(allfiles, up['commit'], extra=[('../evil', b'x')]), up)


@case
def absolute_member_refused():
    up, allfiles = fixture()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz', format=tarfile.PAX_FORMAT, pax_headers={'comment': up['commit']}) as t:
        i = tarfile.TarInfo('/etc/evil')
        i.size = 1
        t.addfile(i, io.BytesIO(b'x'))
    assert refused(uf.extract_verified, buf.getvalue(), up)


@case
def symlink_hardlink_and_device_members_refused():
    up, allfiles = fixture()
    for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.CHRTYPE, tarfile.FIFOTYPE):
        assert refused(uf.extract_verified, uf.synthetic(allfiles, up['commit'], link=('l', kind)), up), kind


@case
def wrong_pax_commit_refused():
    up, allfiles = fixture()
    assert refused(uf.extract_verified, uf.synthetic(allfiles, up['commit'], comment='d' * 40), up)
    assert refused(uf.extract_verified, uf.synthetic(allfiles, up['commit'], comment=''), up)


@case
def oversize_member_refused():
    up, allfiles = fixture()
    big = bytes(uf.EXTRACT_CAP + 1)
    assert refused(uf.extract_verified, uf.synthetic(allfiles, up['commit'], extra=[('big.bin', big)]), up)


@case
def too_many_members_refused():
    up, allfiles = fixture()
    extra = [('m%d' % i, b'') for i in range(uf.MEMBER_CAP + 1)]
    assert refused(uf.extract_verified, uf.synthetic(allfiles, up['commit'], extra=extra), up)


@case
def oversize_archive_and_garbage_refused():
    up, _ = fixture()
    assert refused(uf.extract_verified, bytes(uf.ARCHIVE_CAP + 1), up)
    assert refused(uf.extract_verified, b'not an archive', up)


@case
def destination_inside_tracked_tree_or_not_ignored_refused():
    assert refused(uf.check_dest, ROOT / 'tools/upstream_here')
    assert refused(uf.check_dest, ROOT / 'tests')
    assert refused(uf.check_dest, ROOT / 'fixtures/workloads/x')
    assert uf.check_dest(ROOT / '.local/upstream')  # ignored path is accepted


@case
def unknown_key_refused():
    rec = uf.load_record()
    assert refused(uf.upstream_for, 'nope', rec)
    assert refused(uf.keys_for, 'nope')
    assert uf.keys_for(None) == list(uf.KEYS) and uf.keys_for('bcon') == ['bcon']


@case
def keys_map_to_exactly_one_record_entry():
    rec = uf.load_record()
    for key in uf.KEYS:
        assert uf.upstream_for(key, rec)['name'] == uf.KEYS[key]


def patched_record(up):
    rec = {'schema': 'gamecubicle.upstream-admission.v1', 'upstreams': [dict(up, name=uf.KEYS['bcon'])]}
    return lambda path=uf.RECORD: rec


@case
def fetch_writes_only_admitted_files_is_idempotent_and_refuses_tamper():
    up, allfiles = fixture()
    data = uf.synthetic(allfiles, up['commit'], extra=[('extra.txt', b'not admitted')])
    saved = uf.load_record
    uf.load_record = patched_record(up)
    try:
        with tempfile.TemporaryDirectory() as t:
            ns = argparse.Namespace(dest=t, only='bcon')
            with contextlib.redirect_stdout(io.StringIO()):
                uf.cmd_fetch(ns, fetcher=lambda url: data)
                uf.cmd_fetch(ns, fetcher=lambda url: data)  # second run: already verified
                uf.cmd_verify(argparse.Namespace(dir=t, only='bcon'))
            got = sorted(p.name for p in (Path(t) / 'bcon').iterdir())
            assert got == ['LICENSE', 'a.c', 'b.h'], got
            (Path(t) / 'bcon/a.c').write_bytes(b'int z;\n')
            assert refused(uf.cmd_fetch, ns, fetcher=lambda url: data)
            assert refused(uf.cmd_verify, argparse.Namespace(dir=t, only='bcon'))
            (Path(t) / 'bcon/a.c').write_bytes(allfiles['a.c'])
            (Path(t) / 'bcon/b.h').unlink()
            assert refused(uf.cmd_verify, argparse.Namespace(dir=t, only='bcon'))
            (Path(t) / 'bcon/b.h').symlink_to(Path(t) / 'bcon/a.c')
            assert refused(uf.cmd_verify, argparse.Namespace(dir=t, only='bcon'))
    finally:
        uf.load_record = saved


@case
def archive_url_shape():
    rec = uf.load_record()
    for key in uf.KEYS:
        up = uf.upstream_for(key, rec)
        u = uf.archive_url(up)
        assert u.startswith('https://codeload.github.com/') and u.endswith('/tar.gz/' + up['commit'])


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    real_connect = socket.socket.connect

    def no_socket(*a, **k):
        raise AssertionError('control opened a socket')
    socket.socket.connect = no_socket  # offline proof: nothing here may connect
    failed = 0
    try:
        for fn in CASES:
            try:
                fn()
                print('CONTROL %s ok' % fn.__name__)
            except Exception as e:  # noqa: BLE001
                failed += 1
                print('CONTROL %s FAILED: %r' % (fn.__name__, e))
    finally:
        socket.socket.connect = real_connect
    if failed:
        sys.exit(1)
    print('WORKLOAD_CONTROLS_PASS cases=%d' % len(CASES))


if __name__ == '__main__':
    main()
