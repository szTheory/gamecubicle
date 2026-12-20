#!/usr/bin/env python3
"""Hash-verified fetch of the pinned third-party upstreams into an ignored directory.

  fetch  --dest DIR [--only KEY]   download the pinned archives, verify, write only the admitted files under DIR/KEY
  verify --dir DIR  [--only KEY]   offline: re-verify the fetched files against the frozen record
  --self-test                      offline: refusal controls on in-memory archives

KEY is one of bcon, 2048, heatshrink. Every fetched file must equal the byte length and SHA-256 in
fixtures/upstream/admission.json (read here, never edited). Nothing fetched is ever committed: the destination
must be git-ignored and hold no tracked file. The git tree id is not recomputed and is not claimed checked.
Failures print UPSTREAM_FAIL: <reason> to stderr and exit 1. Stdlib only."""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / 'fixtures/upstream/admission.json'
KEYS = {'bcon': 'B-Con/crypto-algorithms', '2048': 'mevdschee/2048.c', 'heatshrink': 'atomicobject/heatshrink'}
ARCHIVE_CAP = 8 * 1024 * 1024
MEMBER_CAP = 2000
EXTRACT_CAP = 16 * 1024 * 1024
TIMEOUT = 60


class Refused(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Refused(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load_record(path=RECORD):
    rec = json.loads(Path(path).read_text())
    require(rec.get('schema') == 'gamecubicle.upstream-admission.v1', 'record schema')
    return rec


def upstream_for(key, rec):
    require(key in KEYS, 'unknown upstream key %r (one of %s)' % (key, ', '.join(KEYS)))
    hits = [u for u in rec['upstreams'] if u['name'] == KEYS[key]]
    require(len(hits) == 1, 'record does not hold exactly one upstream named ' + KEYS[key])
    return hits[0]


def wanted(up):
    """{relative path: (bytes, sha256)}: the admitted files plus the license evidence file."""
    out = {f['path']: (f['bytes'], f['sha256']) for f in up['files']}
    ev = up['license']['evidence_file']
    if ev in out:
        require(out[ev][1] == up['license']['sha256'], 'license digest differs from the file digest')
    else:
        out[ev] = (None, up['license']['sha256'])
    return out


def archive_url(up):
    # https://github.com/<owner>/<repo> -> codeload tarball of the full pinned commit
    parts = up['url'].rstrip('/').split('/')
    require(parts[2] == 'github.com' and len(up['commit']) == 40, 'upstream url or commit shape')
    return 'https://codeload.github.com/%s/%s/tar.gz/%s' % (parts[3], parts[4], up['commit'])


def extract_verified(data, up):
    """Return {path: bytes} for the admitted files from a tar.gz in memory, or raise Refused. Reads nothing to disk."""
    require(isinstance(data, (bytes, bytearray)) and len(data) <= ARCHIVE_CAP, 'archive over the size cap')
    try:
        tar = tarfile.open(fileobj=io.BytesIO(bytes(data)), mode='r:gz')
    except (tarfile.TarError, OSError, EOFError) as e:
        raise Refused('unreadable archive: %s' % e)
    with tar:
        try:
            members = tar.getmembers()
        except (tarfile.TarError, OSError, EOFError) as e:
            raise Refused('unreadable archive: %s' % e)
        require(len(members) <= MEMBER_CAP, 'too many members')
        require(tar.pax_headers.get('comment') == up['commit'], 'archive commit header differs from the pin')
        total = 0
        names = {}
        for m in members:
            p = PurePosixPath(m.name)
            require(not p.is_absolute() and '..' not in p.parts and '\\' not in m.name and '\0' not in m.name,
                    'unsafe member path ' + repr(m.name))
            require(m.isfile() or m.isdir(), 'link or device member refused: ' + repr(m.name))
            if m.isfile():
                require(m.size <= EXTRACT_CAP, 'oversize member ' + repr(m.name))
                total += m.size
                require(total <= EXTRACT_CAP, 'extracted size over the cap')
            if len(p.parts) >= 2:
                names['/'.join(p.parts[1:])] = m
        out = {}
        for rel, (nbytes, digest) in wanted(up).items():
            m = names.get(rel)
            require(m is not None and m.isfile(), 'missing file ' + rel)
            body = tar.extractfile(m).read()
            require(nbytes is None or len(body) == nbytes, 'length differs for ' + rel)
            require(sha(body) == digest, 'digest differs for ' + rel)
            out[rel] = body
        return out


def check_dest(dest):
    """The destination must be git-ignored and contain no tracked path."""
    dest = Path(dest).resolve()
    try:
        rel = dest.relative_to(ROOT)
    except ValueError:
        return dest  # outside the repository: nothing can be committed from it
    r = subprocess.run(['git', 'check-ignore', '-q', '--', str(rel) + '/x'], cwd=ROOT)
    require(r.returncode == 0, 'destination is not git-ignored: ' + str(rel))
    t = subprocess.run(['git', 'ls-files', '--', str(rel)], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    require(not t.strip(), 'destination holds tracked files')
    return dest


def verify_dir(d, up):
    d = Path(d)
    for rel, (nbytes, digest) in wanted(up).items():
        p = d / rel
        require(p.is_file() and not p.is_symlink(), 'missing or non-regular file ' + rel)
        body = p.read_bytes()
        require(nbytes is None or len(body) == nbytes, 'length differs for ' + rel)
        require(sha(body) == digest, 'digest differs for ' + rel)
    return len(wanted(up))


def keys_for(only):
    require(only is None or only in KEYS, 'unknown upstream key %r (one of %s)' % (only, ', '.join(KEYS)))
    return [only] if only else list(KEYS)


def download(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'gamecubicle-upstream-fetch'})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        body = r.read(ARCHIVE_CAP + 1)
    require(len(body) <= ARCHIVE_CAP, 'archive over the size cap')
    return body


def cmd_fetch(a, fetcher=download):
    rec = load_record()
    dest = check_dest(a.dest)
    for key in keys_for(a.only):
        up = upstream_for(key, rec)
        target = dest / key
        require(not target.is_symlink(), 'symlink destination refused: ' + key)
        if target.exists() and any(target.iterdir()):
            n = verify_dir(target, up)  # a non-empty directory must already verify, or it is refused
            print('FETCH key=%s files=%d already-verified' % (key, n))
            continue
        files = extract_verified(fetcher(archive_url(up)), up)
        dest.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.upstream-fetch-', dir=dest) as work:
            staged = Path(work) / key
            for rel, body in files.items():
                q = staged / rel
                q.parent.mkdir(parents=True, exist_ok=True)
                q.write_bytes(body)
            staged.rename(target)
        print('FETCH key=%s files=%d verified' % (key, len(files)))


def cmd_verify(a):
    rec = load_record()
    for key in keys_for(a.only):
        n = verify_dir(Path(a.dir) / key, upstream_for(key, rec))
        print('VERIFY key=%s files=%d ok' % (key, n))


def synthetic(files, commit, top='repo-' + 'a' * 40, extra=(), link=None, comment=None):
    """Build a codeload-shaped tar.gz in memory for the controls."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz', format=tarfile.PAX_FORMAT,
                      pax_headers={'comment': commit if comment is None else comment}) as t:
        d = tarfile.TarInfo(top)
        d.type = tarfile.DIRTYPE
        t.addfile(d)
        for rel, body in list(files.items()) + list(extra):
            i = tarfile.TarInfo(top + '/' + rel)
            i.size = len(body)
            t.addfile(i, io.BytesIO(body))
        if link:
            i = tarfile.TarInfo(top + '/' + link[0])
            i.type = link[1]
            i.linkname = 'target'
            t.addfile(i)
    return buf.getvalue()


def fake_upstream(files, license_name='LICENSE'):
    commit = 'c' * 40
    allfiles = dict(files)
    allfiles[license_name] = b'license text\n'
    return {'name': 'x/y', 'url': 'https://github.com/x/y', 'commit': commit,
            'license': {'id': 'X', 'evidence_file': license_name, 'sha256': sha(b'license text\n')},
            'files': [{'path': k, 'bytes': len(v), 'sha256': sha(v)} for k, v in files.items()]}, allfiles


def self_test():
    files = {'a.c': b'int a;\n', 'b.h': b'#define B 1\n'}
    up, allfiles = fake_upstream(files)
    good = synthetic(allfiles, up['commit'])
    got = extract_verified(good, up)
    assert got == allfiles, 'a correct archive must verify'
    flipped = dict(allfiles, **{'a.c': b'int b;\n'})
    cases = [
        ('flipped byte', synthetic(flipped, up['commit'])),
        ('missing file', synthetic({k: v for k, v in allfiles.items() if k != 'b.h'}, up['commit'])),
        ('traversal', synthetic(allfiles, up['commit'], extra=[('../evil', b'x')])),
        ('symlink', synthetic(allfiles, up['commit'], link=('l', tarfile.SYMTYPE))),
        ('hardlink', synthetic(allfiles, up['commit'], link=('l', tarfile.LNKTYPE))),
        ('wrong commit', synthetic(allfiles, up['commit'], comment='d' * 40)),
        ('not an archive', b'not gzip'),
    ]
    for name, data in cases:
        try:
            extract_verified(data, up)
        except Refused:
            continue
        raise SystemExit('self-test: %s was accepted' % name)
    print('UPSTREAM_SELF_TEST_PASS cases=%d' % (len(cases) + 1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--self-test', action='store_true')
    sub = p.add_subparsers(dest='cmd')
    f = sub.add_parser('fetch')
    f.add_argument('--dest', required=True)
    f.add_argument('--only')
    v = sub.add_parser('verify')
    v.add_argument('--dir', required=True)
    v.add_argument('--only')
    a = p.parse_args()
    try:
        if a.self_test:
            return self_test()
        if a.cmd == 'fetch':
            return cmd_fetch(a)
        if a.cmd == 'verify':
            return cmd_verify(a)
        p.error('a command or --self-test is required')
    except (Refused, OSError, ValueError) as e:
        print('UPSTREAM_FAIL: %s' % e, file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
