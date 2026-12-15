#!/usr/bin/env python3
"""Offline negative controls for the upstream fetch and the workload command (no network, no compiler, no runner).

Run as: python3 -I tests/workload_controls.py
Every case builds its inputs in memory or in a temporary directory and prints one CONTROL line; any accepted bad input exits 1."""
import argparse
import contextlib
import copy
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
            dest = Path(t) / 'cache'
            dest.mkdir()
            target = dest / 'bcon'
            outside = Path(t) / 'outside'
            outside.mkdir()
            target.symlink_to(outside, target_is_directory=True)
            ns = argparse.Namespace(dest=dest, only='bcon')
            assert refused(uf.cmd_fetch, ns, fetcher=lambda url: data)
            assert list(outside.iterdir()) == []
            target.unlink()
            target.mkdir()  # An existing empty cache is a valid destination.
            with contextlib.redirect_stdout(io.StringIO()):
                uf.cmd_fetch(ns, fetcher=lambda url: data)
                uf.cmd_fetch(ns, fetcher=lambda url: data)  # second run: already verified
                uf.cmd_verify(argparse.Namespace(dir=dest, only='bcon'))
            got = sorted(p.name for p in target.iterdir())
            assert got == ['LICENSE', 'a.c', 'b.h'], got
            (target / 'a.c').write_bytes(b'int z;\n')
            assert refused(uf.cmd_fetch, ns, fetcher=lambda url: data)
            assert refused(uf.cmd_verify, argparse.Namespace(dir=dest, only='bcon'))
            (target / 'a.c').write_bytes(allfiles['a.c'])
            (target / 'b.h').unlink()
            assert refused(uf.cmd_verify, argparse.Namespace(dir=dest, only='bcon'))
            (target / 'b.h').symlink_to(target / 'a.c')
            assert refused(uf.cmd_verify, argparse.Namespace(dir=dest, only='bcon'))
    finally:
        uf.load_record = saved


@case
def archive_url_shape():
    rec = uf.load_record()
    for key in uf.KEYS:
        up = uf.upstream_for(key, rec)
        u = uf.archive_url(up)
        assert u.startswith('https://codeload.github.com/') and u.endswith('/tar.gz/' + up['commit'])


def run_cli(*argv):
    """run_workloads.cmd_run through its parser-free entry; returns (exit code, stdout, stderr)."""
    ns = argparse.Namespace(sources=None, runner=sys.executable, only=None, soak=False,
                            archive=str(run_workloads.devkit_build.DEFAULT_ARCHIVE), workloads=str(run_workloads.WORK))
    for k, v in argv:
        setattr(ns, k, v)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = run_workloads.cmd_run(ns)
    return code, out.getvalue(), err.getvalue()


@case
def absent_sources_report_skipped_and_exit_75_never_zero():
    with tempfile.TemporaryDirectory() as t:
        for sources in (Path(t) / 'absent', Path(t)):  # missing directory and empty directory
            code, out, _ = run_cli(('sources', str(sources)), ('only', 'bcon'))
            assert code == run_workloads.SKIPPED_EXIT == 75 and 'WORKLOADS SKIPPED-sources-absent' in out, (code, out)
            assert 'WORKLOADS PASS' not in out


@case
def tampered_or_incomplete_sources_exit_1_naming_the_file():
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / 'bcon'
        d.mkdir()
        (d / 'stray.txt').write_text('x')
        code, out, err = run_cli(('sources', t), ('only', 'bcon'))
        assert code == 1 and 'WORKLOADS FAIL' in out and 'aes.c' in err, (code, out, err)


@case
def unknown_program_and_missing_runner_are_usage_errors():
    code, _, err = run_cli(('only', 'no-such-program'), ('sources', '/nonexistent'))
    assert code == 2 and 'unknown' in err
    code, _, err = run_cli(('only', 'bcon'), ('runner', str(ROOT / 'build/missing-runner')), ('sources', '/nonexistent'))
    assert code == 2 and 'runner' in err


@case
def check_passes_offline_and_planted_upstream_digest_file_is_detected():
    with contextlib.redirect_stdout(io.StringIO()):
        assert run_workloads.cmd_check() == 0
    with tempfile.TemporaryDirectory() as t:
        planted = Path(t) / 'planted.txt'
        planted.write_bytes(b'pretend upstream text\n')
        digest = run_workloads.sha_file(planted)
        other = Path(t) / 'other.txt'
        other.write_bytes(b'project text\n')
        assert run_workloads.tracked_matches([planted, other], {digest}) == [str(planted)]
        saved = run_workloads.pinned_digests
        run_workloads.pinned_digests = lambda *a, **k: {digest}
        try:
            rec = json.loads((run_workloads.WORK / 'admission.json').read_text())
            errs = run_workloads.validate(rec, tracked=[planted, other])
        finally:
            run_workloads.pinned_digests = saved
        assert any('equals a pinned upstream file' in e for e in errs), errs
        assert run_workloads.validate(rec, tracked=[other]) == []
        elf = Path(t) / 'fixtures/workloads/x.elf'
        elf.parent.mkdir(parents=True)
        elf.write_bytes(b'\x7fELF')
        assert any('built binary' in e for e in run_workloads.validate(rec, tracked=[elf]))


@case
def check_rejects_tampered_records():
    rec = json.loads((run_workloads.WORK / 'admission.json').read_text())
    for name, mut in (('digest', lambda r: r['project_files'].__setitem__('bcon/harness.c', '0' * 64)),
                      ('commit', lambda r: r['upstreams'][0].__setitem__('commit', '1' * 40)),
                      ('ledger', lambda r: r.__setitem__('committed_upstream_files', ['md5.c'])),
                      ('rights', lambda r: r.__setitem__('publication_authorized', True))):
        r = copy.deepcopy(rec)
        mut(r)
        assert run_workloads.validate(r, tracked=[]), name


@case
def product_digest_drift_is_refused():
    run_workloads.product_check(None, 'md5-O2', 'a' * 64)  # no record: nothing to compare
    run_workloads.product_check({'products': {'md5-O2': 'a' * 64}}, 'md5-O2', 'a' * 64)
    for rec in ({'products': {'md5-O2': 'b' * 64}}, {'products': {}}):
        try:
            run_workloads.product_check(rec, 'md5-O2', 'a' * 64)
        except run_workloads.Fail as e:
            assert 'md5-O2' in str(e) and 'a' * 64 in str(e)
        else:
            raise AssertionError('digest drift accepted')


@case
def soak_bounds_stay_within_the_runner_maximum():
    for k in run_workloads.groups_present():
        _, recipe, _ = run_workloads.load_group(k)
        assert 1 <= recipe['breadth_bound'] <= run_workloads.RUNNER_MAX
        assert 1 <= recipe['soak_bound'] <= 400000000 <= run_workloads.RUNNER_MAX


@case
def log_pattern_is_required_when_recorded():
    _, _, exp = run_workloads.load_group('2048')
    pat = exp['programs']['2048']['log_pattern']
    good = {'log_hex': pat.encode().hex()}
    assert run_workloads.log_ok(exp, '2048', good)
    for bad in ({'log_hex': b'All tests executed'.hex()}, {'log_hex': ''}, {}, {'log_hex': 'zz'}):
        assert not run_workloads.log_ok(exp, '2048', bad), bad
    _, _, bcon = run_workloads.load_group('bcon')
    assert run_workloads.log_ok(bcon, 'md5', {})  # no pattern recorded for B-Con


@case
def game_group_records_upstream_line_and_success_status():
    d, recipe, exp = run_workloads.load_group('2048')
    e = exp['programs']['2048']
    assert e['expected_return'] == 0 and e['argv'] == ['2048', 'test']
    assert e['log_pattern_source_line'] and e['log_pattern'] in e['log_pattern_source_line']
    assert recipe['programs'][0]['main_rename'] == e['test_function']
    assert exp['commit'] == uf.upstream_for('2048', uf.load_record())['commit']


GOOD_HS = ('case=empty in=0 comp=0 dec=0 rt=1 comp_hex=\n'
           'case=one in=1 comp=2 dec=1 rt=1 comp_hex=e480\n'
           'case=run in=512 comp=54 dec=512 rt=1 comp_hex=' + 'ad' * 54 + '\n'
           'case=random in=512 comp=574 dec=512 rt=1 comp_hex=' + 'e4' * 574 + '\n')
HS_NAMES = ['empty', 'one', 'run', 'random', 'text']


@case
def heatshrink_output_checks_accept_good_and_reject_bad_text():
    rw = run_workloads
    assert rw.check_lines(GOOD_HS, HS_NAMES)
    bad = {
        'round trip failed': GOOD_HS.replace('one in=1 comp=2 dec=1 rt=1', 'one in=1 comp=2 dec=1 rt=0'),
        'decoded length differs': GOOD_HS.replace('dec=512 rt=1 comp_hex=ad', 'dec=511 rt=1 comp_hex=ad'),
        'run did not compress': GOOD_HS.replace('run in=512 comp=54', 'run in=512 comp=600').replace('ad' * 54, 'ad' * 600),
        'random shrank': GOOD_HS.replace('random in=512 comp=574', 'random in=512 comp=100').replace('e4' * 574, 'e4' * 100),
        'hex length differs from comp': GOOD_HS.replace('comp_hex=e480', 'comp_hex=e4'),
        'case order': 'case=one in=1 comp=2 dec=1 rt=1 comp_hex=e480\ncase=empty in=0 comp=0 dec=0 rt=1 comp_hex=\n',
        'malformed': GOOD_HS + 'garbage\n',
    }
    for name, text in bad.items():
        try:
            rw.check_lines(text, HS_NAMES)
        except rw.Fail:
            continue
        raise AssertionError('accepted: ' + name)


@case
def heatshrink_guest_host_comparison_rejects_flip_truncation_and_one_byte_difference():
    rw = run_workloads
    rw.compare_texts({'guest-O2': GOOD_HS, 'host-O0': GOOD_HS})
    flipped = GOOD_HS.replace('comp_hex=e480', 'comp_hex=e481')  # one bit of one compressed byte
    truncated = GOOD_HS[:len(GOOD_HS) - 40]
    one_extra = GOOD_HS + 'x'
    for name, other in (('flipped bit', flipped), ('truncated log', truncated), ('one byte more', one_extra)):
        try:
            rw.compare_texts({'guest-O2': GOOD_HS, 'host-O2': other})
        except rw.Fail as e:
            assert 'host-O2' in str(e), name
            continue
        raise AssertionError('accepted: ' + name)
    assert rw.first_difference(GOOD_HS, flipped) == ('case=one in=1 comp=2 dec=1 rt=1 comp_hex=e480',
                                                     'case=one in=1 comp=2 dec=1 rt=1 comp_hex=e481')
    assert rw.first_difference(GOOD_HS, GOOD_HS) is None


@case
def heatshrink_case_selection_and_record_limit():
    rw = run_workloads
    assert rw.cases_mask(None, HS_NAMES) == 31 and rw.cases_mask('one', HS_NAMES) == 2 and rw.cases_mask('run,text', HS_NAMES) == 20
    try:
        rw.cases_mask('nope', HS_NAMES)
    except rw.Fail:
        pass
    else:
        raise AssertionError('unknown case accepted')
    d, recipe, exp = rw.load_group('heatshrink')
    assert 'not independent correctness' in exp['claim'] and exp['why_no_upstream_vectors']
    assert exp['commit'] == uf.upstream_for('heatshrink', uf.load_record())['commit']
    assert recipe['guest_levels'] == ['O2', 'Os'] and recipe['host_variants'] == ['O0', 'O2', 'asan-ubsan']


def local_controls(runner):
    """Controls that build and run (producer, runner and the fetched cache needed). Not part of the opt-in CTest."""
    import shutil
    cache = ROOT / '.local/upstream'
    if not (cache / 'bcon').is_dir():
        print('LOCAL-CONTROL NOT-RUN: fetched sources absent (this is not a pass)')
        return 1
    with tempfile.TemporaryDirectory() as t:
        src = Path(t) / 'src'
        shutil.copytree(cache / 'bcon', src / 'bcon')
        victim = src / 'bcon/md5.c'
        data = bytearray(victim.read_bytes())
        data[100] ^= 1
        victim.write_bytes(bytes(data))
        code, out, err = run_cli(('sources', str(src)), ('only', 'md5'), ('runner', runner))
        assert code == 1 and 'md5.c' in err, (code, err)
        print('LOCAL-CONTROL tampered source exits 1 naming md5.c ok')
        wl = Path(t) / 'wl'
        shutil.copytree(run_workloads.WORK, wl)
        exp = json.loads((wl / 'bcon/expected.json').read_text())
        exp['programs']['md5']['expected_return'] = 2
        (wl / 'bcon/expected.json').write_text(json.dumps(exp))
        (wl / 'admission.json').unlink()  # the digest check would catch this first; test the FAIL path itself
        code, out, err = run_cli(('sources', str(cache)), ('only', 'md5'), ('runner', runner), ('workloads', str(wl)), ('archive', str(run_workloads.devkit_build.DEFAULT_ARCHIVE)))
        assert code == 1 and 'name=md5 result=FAIL' in out, (code, out, err)
        print('LOCAL-CONTROL wrong expected value makes md5 FAIL (exit 1) ok')
        shutil.copy(run_workloads.WORK / 'bcon/expected.json', wl / 'bcon/expected.json')
        (wl / 'bcon/expected.json').write_text(json.dumps(exp))
        shutil.copy(run_workloads.WORK / 'admission.json', wl / 'admission.json')
        code, out, err = run_cli(('sources', str(cache)), ('only', 'md5'), ('runner', runner), ('workloads', str(wl)))
        assert code == 1 and 'digest' in err, (code, err)
        print('LOCAL-CONTROL a changed expected file is also caught by the product digest ok')
        rec = json.loads((run_workloads.WORK / 'admission.json').read_text())
        rec['products']['md5-O2'] = '0' * 64
        shutil.rmtree(wl)
        shutil.copytree(run_workloads.WORK, wl)
        (wl / 'admission.json').write_text(json.dumps(rec))
        code, out, err = run_cli(('sources', str(cache)), ('only', 'md5'), ('runner', runner), ('workloads', str(wl)), ('archive', str(run_workloads.devkit_build.DEFAULT_ARCHIVE)))
        assert code == 1 and 'product digest mismatch for md5-O2' in err, (code, out, err)
        print('LOCAL-CONTROL tampered product digest exits 1 ok')
        if (cache / '2048').is_dir():
            shutil.rmtree(wl)
            shutil.copytree(run_workloads.WORK, wl)
            exp = json.loads((wl / '2048/expected.json').read_text())
            exp['programs']['2048']['log_pattern'] = 'All tests executed successfully'
            (wl / '2048/expected.json').write_text(json.dumps(exp))
            (wl / 'admission.json').unlink()
            code, out, err = run_cli(('sources', str(cache)), ('only', '2048'), ('runner', runner), ('workloads', str(wl)), ('archive', str(run_workloads.devkit_build.DEFAULT_ARCHIVE)))
            assert code == 1 and 'name=2048 result=FAIL' in out, (code, out, err)
            print('LOCAL-CONTROL wrong 2048 log pattern makes it FAIL (exit 1) ok')
            rec['products']['2048-O2'] = '0' * 64
            shutil.rmtree(wl)
            shutil.copytree(run_workloads.WORK, wl)
            (wl / 'admission.json').write_text(json.dumps(rec))
            code, out, err = run_cli(('sources', str(cache)), ('only', '2048'), ('runner', runner), ('workloads', str(wl)), ('archive', str(run_workloads.devkit_build.DEFAULT_ARCHIVE)))
            assert code == 1 and 'product digest mismatch for 2048-O2' in err, (code, out, err)
            print('LOCAL-CONTROL tampered 2048 product digest exits 1 ok')

    if (cache / 'heatshrink').is_dir():
        saved = run_workloads.host_build_and_run

        def planted(*a, **k):
            text = saved(*a, **k)
            i = text.index('comp_hex=') + 9
            return text[:i] + ('0' if text[i] != '0' else '1') + text[i + 1:]
        run_workloads.host_build_and_run = planted
        try:
            code, out, err = run_cli(('sources', str(cache)), ('only', 'heatshrink'), ('runner', runner), ('cases', 'one'))
        finally:
            run_workloads.host_build_and_run = saved
        assert code == 1 and 'differs' in err and 'WORKLOADS PASS' not in out, (code, out, err)
        print('LOCAL-CONTROL planted one-byte host difference exits 1 naming the differing line ok')
        code, out, err = run_cli(('sources', str(cache)), ('only', 'heatshrink'), ('runner', runner), ('cases', 'one'))
        assert code == 0 and 'cases=1' in out, (code, out, err)
        print('LOCAL-CONTROL heatshrink one-case tracer passes unplanted ok')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--local', metavar='RUNNER', help='also run the controls that need the producer, the runner and the fetched cache')
    args = ap.parse_args()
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
    if args.local:
        sys.exit(local_controls(args.local))


if __name__ == '__main__':
    main()
