#!/usr/bin/env python3
"""Fetch, authenticate and extract the pinned guest producer (official Zig archive).

Local development tool only: never a runtime or CI dependency and not part of tools/check.py.
The archive and its minisign-format sidecar are read once into memory, authenticated against the
repository pins (exact size, SHA-256, BLAKE2b-512 primary and global Ed25519 signatures through
OpenSSL 3, key id, signed filename) and only then extracted from those same bytes.

  producer.py acquire --dest DIR [--openssl PATH]   fetch into a new or empty directory outside the repo
  producer.py verify --archive PATH [--sidecar PATH] [--openssl PATH]   offline re-verification
  producer.py --self-test [--openssl PATH]          offline refusal controls with a throwaway key

Failures print PRODUCER_FAIL: <reason> to stderr and exit 1.
"""
import argparse
import base64
import contextlib
import hashlib
import http.client
import io
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import shutil
import ssl
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_surface  # read-only: the pins below come from it and are never retyped

ROOT = build_surface.ROOT
TOOLCHAIN = build_surface.TOOLCHAIN
ARCHIVE_URL = TOOLCHAIN['archive_url']
ARCHIVE_NAME = ARCHIVE_URL.rsplit('/', 1)[1]
SIDECAR_URL = ARCHIVE_URL + '.minisig'
SIDECAR_NAME = ARCHIVE_NAME + '.minisig'
ZIG_DIR = 'zig-%s-%s' % (TOOLCHAIN['host'], TOOLCHAIN['release'])
SOURCE_QUERY = 'source=producer-verify'
HOST_SUFFIX = 'ziglang.org'
SIDECAR_CAP = 4096
MEMBER_LIMIT = 25000
TOTAL_LIMIT = 600 * 1024 * 1024
COMPILER_LIMIT = 400 * 1024 * 1024
TOOL_OUTPUT_LIMIT = 64 * 1024
DER_PREFIX = bytes.fromhex('302a300506032b6570032100')
SELFTEST_CASES = 42  # table length when the volume is case-insensitive (one case is skipped otherwise)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def real_pins():
    return {'key': TOOLCHAIN['key'], 'name': ARCHIVE_NAME, 'size': TOOLCHAIN['archive_size'],
            'sha256': TOOLCHAIN['archive_sha256'], 'compiler_sha': TOOLCHAIN['compiler_sha256'],
            'check_version': True}


def tool_environment():
    return {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}


def run_tool(argv, cwd, env, timeout=30):
    with tempfile.TemporaryFile() as output:
        result = subprocess.run([str(item) for item in argv], cwd=cwd, env=env,
                                stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT, timeout=timeout)
        output.seek(0)
        text = output.read(TOOL_OUTPUT_LIMIT + 1)
    require(len(text) <= TOOL_OUTPUT_LIMIT, 'tool excessive output')
    return result.returncode, text.decode('utf-8', errors='replace')


def resolve_openssl(explicit=None):
    """--openssl, else GAMECUBICLE_OPENSSL, else PATH; the binary must report OpenSSL 3."""
    candidate = explicit or os.environ.get('GAMECUBICLE_OPENSSL') or shutil.which('openssl')
    require(candidate, 'openssl')
    try:
        code, text = run_tool([candidate, 'version'], None, tool_environment())
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError('openssl') from None
    require(code == 0 and text.startswith('OpenSSL 3.'), 'openssl')
    return str(candidate)


def ed25519_verify(openssl, key32, message, signature):
    with tempfile.TemporaryDirectory(prefix='gamecubicle-producer-ossl-') as name:
        work = Path(name)
        (work / 'pk.der').write_bytes(DER_PREFIX + key32)
        (work / 'msg').write_bytes(message)
        (work / 'sig').write_bytes(signature)
        code, text = run_tool([openssl, 'pkeyutl', '-verify', '-pubin', '-inkey', 'pk.der',
                               '-keyform', 'DER', '-rawin', '-in', 'msg', '-sigfile', 'sig'],
                              work, tool_environment())
    if code == 0 and 'Signature Verified Successfully' in text:
        return True
    if code == 1 and 'Signature Verification Failure' in text:
        return False
    raise ValueError('openssl')


def decode_base64(text, reason):
    """Strict, canonical base64: the decoded bytes must re-encode to exactly the input."""
    try:
        data = base64.b64decode(text, validate=True)
    except ValueError:
        raise ValueError(reason) from None
    require(base64.b64encode(data).decode('ascii') == text, reason)
    return data


def verify(data, sidecar, pubkey_b64, name, size, sha256_pin, openssl):
    """Pure verifier over bytes. Raises ValueError whose text is one marker reason."""
    require(len(data) == size, 'archive size')
    require(sha(data) == sha256_pin, 'archive sha256')
    try:
        text = sidecar.decode('ascii')
    except UnicodeDecodeError:
        raise ValueError('sidecar format') from None
    lines = text.split('\n')
    require(len(lines) == 5 and lines[4] == '', 'sidecar format')
    require(lines[0].startswith('untrusted comment: ') and lines[2].startswith('trusted comment: '),
            'sidecar format')
    signature = decode_base64(lines[1], 'sidecar base64')
    global_signature = decode_base64(lines[3], 'sidecar base64')
    require(len(signature) == 74 and len(global_signature) == 64, 'sidecar format')
    public = decode_base64(pubkey_b64, 'public key')
    require(len(public) == 42 and public[:2] == b'Ed', 'public key')
    require(signature[:2] == b'ED', 'signature algorithm')
    require(signature[2:10] == public[2:10], 'key id')
    trusted = lines[2][len('trusted comment: '):]
    parts = trusted.split('\t')
    signed = [part[len('file:'):] for part in parts if part.startswith('file:')]
    require(len(signed) == 1 and signed[0] == name, 'signed filename')
    require(trusted.endswith('\thashed'), 'trusted comment')
    require(ed25519_verify(openssl, public[10:], hashlib.blake2b(data).digest(), signature[10:]),
            'primary signature')
    require(ed25519_verify(openssl, public[10:], signature[10:] + trusted.encode('ascii'),
                           global_signature), 'global signature')
    stamps = [part[len('timestamp:'):] for part in parts if part.startswith('timestamp:')]
    stamp = stamps[0] if len(stamps) == 1 else None
    return {'size': len(data), 'sha256': sha(data), 'key_id': public[2:10].hex(),
            'signed_file': signed[0],
            'trusted_timestamp': int(stamp) if stamp and stamp.isdigit() else stamp}


def read_bounded(path, limit):
    with Path(path).open('rb') as stream:
        return stream.read(limit + 1)


def load_verified(archive_path, sidecar_path, openssl, pins=None):
    """Read the archive once (cap size+1), verify those bytes; return (bytes, info). No paths."""
    pins = pins or real_pins()
    data = read_bounded(archive_path, pins['size'])
    sidecar = read_bounded(sidecar_path, SIDECAR_CAP)
    info = verify(data, sidecar, pins['key'], pins['name'], pins['size'], pins['sha256'], openssl)
    return data, info


COMPILER_ENVIRONMENT_NAMES = frozenset(('PATH', 'LC_ALL', 'HOME', 'TMPDIR',
                                        'ZIG_GLOBAL_CACHE_DIR', 'ZIG_LOCAL_CACHE_DIR'))


def compiler_environment(work):
    """Allowlist environment for the pinned compiler; nothing ambient is inherited.

    The compiler hash authenticates the binary, not what it reads. ZIG_LIB_DIR swaps the headers and
    compiler-rt it uses, ZIG_LIBC and DYLD_*/LD_* change what it links or loads, and LANG/LC_* change
    its diagnostic text, so none of them may pass through. Cache, home and temporary directories are
    private to this run.
    """
    work = Path(work)
    home, tmp = work / 'home', work / 'tmp'
    home.mkdir(exist_ok=True)
    tmp.mkdir(exist_ok=True)
    return {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'HOME': str(home), 'TMPDIR': str(tmp),
            'ZIG_GLOBAL_CACHE_DIR': str(work / 'global'), 'ZIG_LOCAL_CACHE_DIR': str(work / 'local')}


def extract_toolchain(data, work, compiler_sha=None, check_version=True, total_limit=TOTAL_LIMIT):
    """Extract from the already verified bytes only; never reopens a file."""
    compiler_sha = compiler_sha or TOOLCHAIN['compiler_sha256']
    work = Path(work)
    tool = work / 'tool'
    tool.mkdir()
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:xz') as source:
        members = source.getmembers()
        require(len(members) <= MEMBER_LIMIT and
                sum(member.size for member in members if member.isfile()) <= total_limit,
                'tar member limit')
        for member in members:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and '..' not in path.parts and
                    (member.isfile() or member.isdir()), 'unsafe tar member')
        source.extractall(tool, members=members, filter='data')
    zig = tool / ZIG_DIR / 'zig'
    require(zig.is_file() and not zig.is_symlink(), 'compiler identity')
    require(sha(read_bounded(zig, COMPILER_LIMIT)) == compiler_sha, 'compiler identity')
    env = compiler_environment(work)
    if check_version:
        code, text = run_tool([zig, 'version'], work, env)
        require(code == 0 and text.strip() == TOOLCHAIN['release'], 'compiler version')
    return zig, env


def below_root(path, root):
    """Components of path below root, or None when path is outside it.

    Decided by filesystem identity (st_dev/st_ino) of the path and its ancestors, never by comparing
    spellings: on a case-insensitive volume a differently cased spelling of the repository is the
    same directory but a different string. A path that does not exist yet is judged by its deepest
    existing ancestor.
    """
    probe = os.path.realpath(path)
    root_stat = os.stat(root)
    parts = []
    while True:
        try:
            if os.path.samestat(os.stat(probe), root_stat):
                return tuple(reversed(parts))
        except OSError:
            pass  # not created yet: keep climbing
        parent, name = os.path.split(probe)
        if parent == probe:
            return None
        parts.append(name)
        probe = parent


def check_destination(dest):
    """Destination must resolve outside the repository and be new or an empty directory."""
    require(below_root(dest, ROOT) is None, 'destination inside repository')
    path = os.path.realpath(dest)
    if os.path.lexists(path):
        require(os.path.isdir(path) and not os.listdir(path), 'destination not empty')
    return path


def make_private_dirs(path):
    missing = []
    current = path
    while not os.path.lexists(current):
        missing.append(current)
        current = os.path.dirname(current)
    created = []
    for item in reversed(missing):
        os.mkdir(item, 0o700)
        created.append(item)
    return created


def check_url(url, expected):
    """Exact pinned https URL, optionally with the neutral source query value."""
    parts = urllib.parse.urlsplit(url)
    require(parts.scheme == 'https', 'url scheme')
    want = urllib.parse.urlsplit(expected)
    try:
        ok = (parts.hostname == want.hostname and parts.path == want.path and
              parts.query in ('', SOURCE_QUERY) and not parts.fragment and
              parts.username is None and parts.password is None and parts.port is None)
    except ValueError:
        ok = False
    require(ok, 'url not pinned')


def check_final_url(url):
    """After redirects the location must still be https on the official domain."""
    parts = urllib.parse.urlsplit(url)
    require(parts.scheme == 'https', 'url scheme')
    host = parts.hostname or ''
    require(host == HOST_SUFFIX or host.endswith('.' + HOST_SUFFIX), 'url not pinned')


class PinnedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_final_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def describe_network(error):
    if isinstance(error, urllib.error.HTTPError):
        text = 'HTTP %d' % error.code
    elif isinstance(error, urllib.error.URLError):
        text = 'URLError ' + type(error.reason).__name__
    else:
        text = type(error).__name__
    return text[:120].replace('\n', ' ')


def fetch(url, cap, final_check=check_final_url, opener=None):
    """GET url, reading at most cap bytes. Network and TLS failures become 'fetch unavailable'."""
    if opener is None:
        opener = urllib.request.build_opener(
            PinnedRedirects, urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request = urllib.request.Request(url, headers={'User-Agent': 'producer-verify'})
    data = bytearray()
    try:
        with opener.open(request, timeout=60) as response:
            final_check(response.geturl())
            declared = response.headers.get('Content-Length', '')
            while len(data) < cap:
                chunk = response.read(min(1 << 20, cap - len(data)))
                if not chunk:
                    break
                data += chunk
            incomplete = declared.isdigit() and len(data) < min(int(declared), cap)
    except (OSError, http.client.HTTPException) as error:
        print('PRODUCER_DIAG: ' + describe_network(error), file=sys.stderr)
        raise ValueError('fetch unavailable') from None
    if incomplete:
        print('PRODUCER_DIAG: incomplete body', file=sys.stderr)
        raise ValueError('fetch unavailable')
    return bytes(data)


def acquire(dest, openssl, fetcher=fetch, pins=None):
    """One acquisition attempt into a new or empty directory outside the repository."""
    pins = pins or real_pins()
    openssl = resolve_openssl(openssl)
    destination = check_destination(dest)
    archive_url = ARCHIVE_URL + '?' + SOURCE_QUERY
    sidecar_url = SIDECAR_URL + '?' + SOURCE_QUERY
    check_url(archive_url, ARCHIVE_URL)
    check_url(sidecar_url, SIDECAR_URL)
    created = make_private_dirs(destination)
    try:
        sidecar = fetcher(sidecar_url, SIDECAR_CAP)
        require(len(sidecar) < SIDECAR_CAP, 'sidecar format')
        data = fetcher(archive_url, pins['size'] + 1)
        info = verify(data, sidecar, pins['key'], pins['name'], pins['size'], pins['sha256'], openssl)
        with tempfile.TemporaryDirectory(prefix='gamecubicle-producer-') as name:
            extract_toolchain(data, Path(name), pins['compiler_sha'], pins['check_version'])
        info['compiler_sha256'] = pins['compiler_sha']
        if pins['check_version']:
            info['zig_version'] = TOOLCHAIN['release']
        names = ((pins['name'], data), (pins['name'] + '.minisig', sidecar))
        for item, contents in names:
            descriptor = os.open(os.path.join(destination, item + '.partial'),
                                 os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(contents)
                stream.flush()
                os.fsync(stream.fileno())
        for item, _ in names:
            os.rename(os.path.join(destination, item + '.partial'), os.path.join(destination, item))
    except BaseException:
        for item in (os.path.join(destination, n + '.partial') for n in (pins['name'], pins['name'] + '.minisig')):
            try:
                os.unlink(item)
            except OSError:
                pass
        for item in reversed(created):
            try:
                os.rmdir(item)
            except OSError:
                pass
        raise
    return info


# --- offline self-test with a throwaway key -------------------------------------------------

KNOWN_COMPILER = b'GAMECUBICLE-PRODUCER-SELFTEST: not a compiler, never executed\n'


def b64(data):
    return base64.b64encode(data).decode('ascii')


def tool_ok(argv, cwd):
    code, _ = run_tool(argv, cwd, tool_environment())
    require(code == 0, 'openssl')


def make_key(openssl, work, tag):
    pem = work / (tag + '.pem')
    der = work / (tag + '.der')
    tool_ok([openssl, 'genpkey', '-algorithm', 'ed25519', '-out', pem], work)
    tool_ok([openssl, 'pkey', '-in', pem, '-pubout', '-outform', 'DER', '-out', der], work)
    blob = der.read_bytes()
    require(len(blob) == 44 and blob[:12] == DER_PREFIX, 'openssl')
    return pem, blob[12:]


def sign(openssl, work, pem, message):
    (work / 'sign-in').write_bytes(message)
    tool_ok([openssl, 'pkeyutl', '-sign', '-inkey', pem, '-rawin', '-in', 'sign-in',
             '-out', 'sign-out'], work)
    signature = (work / 'sign-out').read_bytes()
    require(len(signature) == 64, 'openssl')
    return signature


def make_sidecar(openssl, work, pem, key_id, data, name, tail='\thashed', algorithm=b'ED'):
    signature = sign(openssl, work, pem, hashlib.blake2b(data).digest())
    trusted = 'timestamp:1793729246\tfile:%s%s' % (name, tail)
    global_signature = sign(openssl, work, pem, signature + trusted.encode('ascii'))
    lines = ['untrusted comment: signature from a throwaway self-test key',
             b64(algorithm + key_id + signature), 'trusted comment: ' + trusted,
             b64(global_signature), '']
    return '\n'.join(lines).encode('ascii')


class FakeResponse:
    """The slice of an HTTP response that fetch() reads: geturl(), headers.get() and read()."""

    def __init__(self, body, url, declared=None):
        self.stream = io.BytesIO(body)
        self.url = url
        self.headers = {} if declared is None else {'Content-Length': str(declared)}

    def geturl(self):
        return self.url

    def read(self, size):
        return self.stream.read(size)

    def __enter__(self):
        return self

    def __exit__(self, *exception):
        return False


class FakeOpener:
    """Stands in for urllib's opener so fetch() runs offline."""

    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def open(self, request, timeout=None):
        if self.error is not None:
            raise self.error
        return self.response


def case_variant_of(root):
    """A differently cased spelling of root naming the same directory, or None on a case-sensitive volume."""
    variant = str(root).swapcase()
    try:
        same = variant != str(root) and os.path.samestat(os.stat(variant), os.stat(root))
    except OSError:
        return None
    return variant if same else None


def make_archive(members):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w:xz', preset=0) as archive:
        for name, kind, payload in members:
            info = tarfile.TarInfo(name)
            info.mode = 0o755
            if kind == 'symlink':
                info.type = tarfile.SYMTYPE
                info.linkname = payload
                archive.addfile(info)
            else:
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
    return buffer.getvalue()


def self_test(openssl_option):
    openssl = resolve_openssl(openssl_option)
    cases = []
    with tempfile.TemporaryDirectory(prefix='gamecubicle-producer-selftest-') as name:
        base = Path(name)
        counter = [0]

        def fresh():
            counter[0] += 1
            path = base / ('case%d' % counter[0])
            path.mkdir()
            return path

        work = fresh()
        pem, raw = make_key(openssl, work, 'pinned')
        other_pem, _ = make_key(openssl, work, 'other')
        key_id = bytes(range(1, 9))
        pubkey = b64(b'Ed' + key_id + raw)
        good = make_archive([(ZIG_DIR + '/zig', 'file', KNOWN_COMPILER)])
        file_name = ARCHIVE_NAME

        def pins_for(data, **changes):
            result = {'key': pubkey, 'name': file_name, 'size': len(data), 'sha256': sha(data)}
            result.update(changes)
            return result

        def sidecar_for(data=good, **changes):
            settings = {'pem': pem, 'key_id': key_id, 'name': file_name}
            settings.update(changes)
            return make_sidecar(openssl, work, settings['pem'], settings['key_id'], data,
                                settings['name'], **{k: v for k, v in settings.items()
                                                     if k in ('tail', 'algorithm')})

        valid_sidecar = sidecar_for()

        def check(data, sidecar, pins):
            verify(data, sidecar, pins['key'], pins['name'], pins['size'], pins['sha256'], openssl)

        def valid_roundtrip():
            case = fresh()
            (case / 'archive').write_bytes(good)
            (case / 'archive.minisig').write_bytes(valid_sidecar)
            data, info = load_verified(case / 'archive', case / 'archive.minisig', openssl,
                                       pins_for(good))
            require(data == good and info['key_id'] == key_id.hex() and
                    info['signed_file'] == file_name and info['trusted_timestamp'] == 1793729246 and
                    info['size'] == len(good) and info['sha256'] == sha(good), 'roundtrip info')
            zig, _ = extract_toolchain(data, fresh(), sha(KNOWN_COMPILER), False)
            require(zig.read_bytes() == KNOWN_COMPILER, 'roundtrip content')

        def flipped_archive_byte():
            tampered = bytearray(good)
            tampered[len(tampered) // 2] ^= 1
            check(bytes(tampered), valid_sidecar, pins_for(bytes(tampered)))

        def flipped_trusted_comment():
            text = valid_sidecar.decode('ascii').replace('timestamp:1793729246', 'timestamp:1793729247')
            check(good, text.encode('ascii'), pins_for(good))

        def mutated_sidecar(change):
            def action():
                check(good, change(valid_sidecar.decode('ascii')).encode('ascii'), pins_for(good))
            return action

        def extraction(members):
            return lambda: extract_toolchain(make_archive(members), fresh(), sha(KNOWN_COMPILER), False)

        def not_empty():
            case = fresh()
            (case / 'occupied').write_bytes(b'x')
            check_destination(case)

        def inside_repo_alias():
            alias = fresh() / 'alias'
            alias.symlink_to(ROOT, target_is_directory=True)
            check_destination(alias / 'build' / 'producer-selftest-never-created')

        def environment_allowlist():
            planted = ('ZIG_LIB_DIR', 'ZIG_LIBC', 'ZIG_GLOBAL_CACHE_DIR', 'ZIG_LOCAL_CACHE_DIR',
                       'DYLD_INSERT_LIBRARIES', 'DYLD_LIBRARY_PATH', 'LD_PRELOAD', 'LD_LIBRARY_PATH',
                       'LANG', 'LC_MESSAGES', 'CPATH', 'LIBRARY_PATH', 'SDKROOT', 'TMPDIR', 'HOME', 'PATH')
            saved = {name: os.environ.get(name) for name in planted}
            os.environ.update({name: '/ambient-must-not-pass' for name in planted})
            case = fresh()
            try:
                env = compiler_environment(case)
                code, text = run_tool(['/usr/bin/env'], case, env)
            finally:
                for name, value in saved.items():
                    if value is None:
                        os.environ.pop(name, None)
                    else:
                        os.environ[name] = value
            require(set(env) == COMPILER_ENVIRONMENT_NAMES, 'compiler environment names')
            require(env['PATH'] == '/usr/bin:/bin' and env['LC_ALL'] == 'C', 'compiler environment fixed values')
            require(all(str(case) in env[name] for name in ('HOME', 'TMPDIR', 'ZIG_GLOBAL_CACHE_DIR',
                                                            'ZIG_LOCAL_CACHE_DIR')),
                    'compiler environment private directories')
            # Every planted variable carries the same marker, so any leak shows up in what a child sees.
            require(code == 0 and 'ambient-must-not-pass' not in text,
                    'ambient variable reached the child process')

        def total_size_limit():
            # The boundary passes and one byte less refuses, so the sum is compared and compared with <=.
            archive = make_archive([(ZIG_DIR + '/zig', 'file', KNOWN_COMPILER)])
            try:
                extract_toolchain(archive, fresh(), sha(KNOWN_COMPILER), False, total_limit=len(KNOWN_COMPILER))
            except ValueError:
                raise ValueError('total size boundary refused') from None
            extract_toolchain(archive, fresh(), sha(KNOWN_COMPILER), False, total_limit=len(KNOWN_COMPILER) - 1)

        def fake_fetch(body, url=ARCHIVE_URL, declared=None, cap=None, error=None):
            response = None if error else FakeResponse(body, url, declared)
            return fetch(ARCHIVE_URL, len(body) if cap is None else cap,
                         opener=FakeOpener(response, error))

        def fetch_diagnosed(expected_diag, **arguments):
            diagnostics = io.StringIO()
            with contextlib.redirect_stderr(diagnostics):
                try:
                    return fake_fetch(**arguments)
                except ValueError:
                    require(expected_diag in diagnostics.getvalue(), 'fetch refusal not diagnosed')
                    raise

        def fetch_roundtrip():
            require(fake_fetch(good, declared=len(good)) == good, 'fetch body')
            require(fake_fetch(good, url='https://ziglang.org/elsewhere') == good, 'fetch same host')
            require(fake_fetch(good, url='https://cdn.ziglang.org/elsewhere') == good, 'fetch subdomain')

        def body_over_cap():
            data = fake_fetch(good + b'trailing bytes', declared=len(good) + 14, cap=len(good) + 1)
            require(len(data) == len(good) + 1, 'fetch exceeded its cap')
            check(data, valid_sidecar, pins_for(good))

        def redirect_to(newurl):
            return PinnedRedirects().redirect_request(urllib.request.Request(ARCHIVE_URL), None, 302,
                                                      'Found', {}, newurl)

        def redirect_roundtrip():
            require(redirect_to('https://ziglang.org/elsewhere').full_url == 'https://ziglang.org/elsewhere',
                    'redirect target')

        acquire_pins = pins_for(good, compiler_sha=sha(KNOWN_COMPILER), check_version=False)

        def stub_fetcher(sidecar, archive, on_archive=None):
            calls = []

            def fetcher(url, cap):
                calls.append((url, cap))
                if url.startswith(SIDECAR_URL):
                    return sidecar
                if on_archive is not None:
                    on_archive()
                return archive
            fetcher.calls = calls
            return fetcher

        def acquire_roundtrip():
            root = fresh()
            destination = root / 'new' / 'nested'
            fetcher = stub_fetcher(valid_sidecar, good)
            info = acquire(destination, openssl, fetcher, acquire_pins)
            names = [file_name, file_name + '.minisig']
            require(sorted(os.listdir(destination)) == sorted(names), 'acquire outputs')
            require((destination / names[0]).read_bytes() == good and
                    (destination / names[1]).read_bytes() == valid_sidecar, 'acquire contents')
            require(os.stat(destination / names[0]).st_mode & 0o777 == 0o600 and
                    os.stat(destination).st_mode & 0o777 == 0o700, 'acquire modes')
            require(info['sha256'] == sha(good) and info['compiler_sha256'] == sha(KNOWN_COMPILER), 'acquire info')
            require(fetcher.calls == [(SIDECAR_URL + '?' + SOURCE_QUERY, SIDECAR_CAP),
                                      (ARCHIVE_URL + '?' + SOURCE_QUERY, len(good) + 1)], 'acquire fetch caps')

        def refused_acquire(sidecar, archive, on_archive=None):
            root = fresh()
            destination = root / 'new' / 'nested'

            def action():
                hook = None if on_archive is None else (lambda: on_archive(destination))
                try:
                    acquire(destination, openssl, stub_fetcher(sidecar, archive, hook), acquire_pins)
                except (ValueError, OSError) as error:
                    # A refused acquisition leaves neither partial files nor the directories it created.
                    require(not os.listdir(root), 'acquire left files or directories behind')
                    raise ValueError(describe_failure(error)) from None
            return action

        tampered = bytearray(good)
        tampered[len(tampered) // 2] ^= 1
        tampered_acquire = refused_acquire(valid_sidecar, bytes(tampered))
        # A structurally valid sidecar of exactly SIDECAR_CAP bytes (the untrusted comment is unsigned padding):
        # fetch() would have truncated anything longer, so only the cap check can refuse it.
        padding = b'x' * (SIDECAR_CAP - len(valid_sidecar))
        at_cap_sidecar = valid_sidecar.replace(b'untrusted comment: ', b'untrusted comment: ' + padding, 1)
        require(len(at_cap_sidecar) == SIDECAR_CAP, 'self-test sidecar padding')
        oversized_sidecar = refused_acquire(at_cap_sidecar, good)
        # A stale or racing <sidecar>.partial appears after the archive was fetched: O_EXCL must refuse it
        # and the cleanup must remove the archive .partial this run already wrote.
        racing_partial = refused_acquire(
            valid_sidecar, good,
            lambda destination: (destination / (file_name + '.minisig.partial')).write_bytes(b'stale'))

        variant = case_variant_of(ROOT)

        def inside_repo_case_variant():
            check_destination(Path(variant) / 'build' / 'producer-selftest-never-created')

        def libressl():
            stub = fresh() / 'fake-openssl'
            stub.write_text('#!/bin/sh\necho "LibreSSL 3.3.6"\n')
            stub.chmod(0o755)
            resolve_openssl(str(stub))

        limit_members = [('m%05d' % index, 'file', b'') for index in range(MEMBER_LIMIT + 1)]
        escape = (ZIG_DIR + '/escape', 'file', b'x')
        fail = 'PRODUCER_FAIL: '
        cases = [
            ('valid_roundtrip', 'PRODUCER_VERIFY_PASS', valid_roundtrip),
            ('flipped_archive_byte', fail + 'primary signature', flipped_archive_byte),
            ('wrong_size', fail + 'archive size',
             lambda: check(good, valid_sidecar, pins_for(good, size=len(good) + 1))),
            ('wrong_sha256_pin', fail + 'archive sha256',
             lambda: check(good, valid_sidecar, pins_for(good, sha256='0' * 64))),
            ('flipped_trusted_comment', fail + 'global signature', flipped_trusted_comment),
            ('wrong_signed_filename', fail + 'signed filename',
             lambda: check(good, sidecar_for(name='zig-aarch64-macos-0.17.2.tar.xz'), pins_for(good))),
            ('missing_hashed_marker', fail + 'trusted comment',
             lambda: check(good, sidecar_for(tail=''), pins_for(good))),
            ('wrong_key', fail + 'primary signature',
             lambda: check(good, sidecar_for(pem=other_pem), pins_for(good))),
            ('key_id_mismatch', fail + 'key id',
             lambda: check(good, sidecar_for(key_id=b'\xff' * 8), pins_for(good))),
            ('legacy_ed_algorithm', fail + 'signature algorithm',
             lambda: check(good, sidecar_for(algorithm=b'Ed'), pins_for(good))),
            ('truncated_sidecar', fail + 'sidecar format',
             mutated_sidecar(lambda text: '\n'.join(text.split('\n')[:3]) + '\n')),
            ('extra_sidecar_line', fail + 'sidecar format',
             mutated_sidecar(lambda text: text + 'extra line\n')),
            ('bad_base64', fail + 'sidecar base64',
             mutated_sidecar(lambda text: text.replace(text.split('\n')[1], '!!!not base64!!!'))),
            ('tar_parent_member', fail + 'unsafe tar member',
             extraction([(ZIG_DIR + '/zig', 'file', KNOWN_COMPILER), ('../escape', 'file', b'x')])),
            ('tar_absolute_member', fail + 'unsafe tar member',
             extraction([(ZIG_DIR + '/zig', 'file', KNOWN_COMPILER), ('/escape', 'file', b'x')])),
            ('tar_symlink_member', fail + 'unsafe tar member',
             extraction([(ZIG_DIR + '/zig', 'file', KNOWN_COMPILER), (escape[0], 'symlink', '/etc/hosts')])),
            ('tar_member_limit', fail + 'tar member limit', extraction(limit_members)),
            ('destination_inside_repo', fail + 'destination inside repository',
             lambda: check_destination(ROOT / 'build' / 'producer-selftest-never-created')),
            ('destination_inside_repo_symlink_alias', fail + 'destination inside repository',
             inside_repo_alias),
            ('destination_not_empty', fail + 'destination not empty', not_empty),
            ('non_https_url', fail + 'url scheme',
             lambda: check_url(ARCHIVE_URL.replace('https://', 'http://', 1), ARCHIVE_URL)),
            ('unpinned_url', fail + 'url not pinned',
             lambda: check_url(ARCHIVE_URL.replace('0.17.1', '0.17.2'), ARCHIVE_URL)),
            ('libressl_refused', fail + 'openssl', libressl),
            ('compiler_environment_allowlist', 'PRODUCER_VERIFY_PASS', environment_allowlist),
            ('wrong_compiler_sha', fail + 'compiler identity',
             lambda: extract_toolchain(good, fresh(), '0' * 64, False)),
            ('tar_total_size_limit', fail + 'tar member limit', total_size_limit),
            ('fetch_offline_roundtrip', 'PRODUCER_VERIFY_PASS', fetch_roundtrip),
            ('fetch_final_url_not_https', fail + 'url scheme',
             lambda: fake_fetch(good, url='http://ziglang.org/elsewhere')),
            ('fetch_final_url_off_domain', fail + 'url not pinned',
             lambda: fake_fetch(good, url='https://mirror.example/ziglang.org')),
            ('fetch_final_url_suffix_lookalike', fail + 'url not pinned',
             lambda: fake_fetch(good, url='https://notziglang.org/elsewhere')),
            ('fetch_final_url_embedded_host', fail + 'url not pinned',
             lambda: fake_fetch(good, url='https://ziglang.org.mirror.example/elsewhere')),
            ('fetch_network_error', fail + 'fetch unavailable',
             lambda: fetch_diagnosed('PRODUCER_DIAG: OSError', body=b'', error=OSError('offline'))),
            ('fetch_body_over_cap', fail + 'archive size', body_over_cap),
            ('fetch_incomplete_body', fail + 'fetch unavailable',
             lambda: fetch_diagnosed('PRODUCER_DIAG: incomplete body', body=good[:100],
                                     declared=len(good), cap=len(good))),
            ('redirect_handler_roundtrip', 'PRODUCER_VERIFY_PASS', redirect_roundtrip),
            ('redirect_handler_off_domain', fail + 'url not pinned',
             lambda: redirect_to('https://mirror.example/elsewhere')),
            ('redirect_handler_downgrade', fail + 'url scheme',
             lambda: redirect_to('http://ziglang.org/elsewhere')),
            ('acquire_offline_roundtrip', 'PRODUCER_VERIFY_PASS', acquire_roundtrip),
            ('acquire_oversized_sidecar', fail + 'sidecar format', oversized_sidecar),
            ('acquire_tampered_archive_cleanup', fail + 'archive sha256', tampered_acquire),
            ('acquire_partial_exists_refused', fail + 'io error: File exists', racing_partial),
        ]
        if variant is not None:
            cases.append(('destination_inside_repo_case_variant', fail + 'destination inside repository',
                          inside_repo_case_variant))
        else:
            print('PRODUCER_CASE_SKIPPED destination_inside_repo_case_variant case-sensitive volume',
                  file=sys.stderr)
        expected_cases = SELFTEST_CASES - (1 if variant is None else 0)
        require(len(cases) == expected_cases and len({item[0] for item in cases}) == expected_cases,
                'self-test inventory')
        for case, expected, action in cases:
            try:
                action()
                observed = 'PRODUCER_VERIFY_PASS'
            except ValueError as error:
                observed = fail + str(error)
            print('PRODUCER_CASE %s %s' % (case, observed))
            if observed != expected:
                print('PRODUCER_SELFTEST_FAIL %s expected=%s observed=%s' % (case, expected, observed),
                      file=sys.stderr)
                return 1
    print('PRODUCER_SELFTEST_PASS cases=%d' % len(cases))
    return 0


def describe_failure(error):
    if isinstance(error, ValueError):
        return str(error)
    if isinstance(error, subprocess.TimeoutExpired):
        return 'tool timeout'
    if isinstance(error, tarfile.TarError):
        return 'archive format'
    if isinstance(error, (EOFError, lzma.LZMAError)):
        return 'archive decompression'
    if isinstance(error, OSError):
        return 'io error: ' + (error.strerror or type(error).__name__)
    return type(error).__name__


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--openssl')
    commands = parser.add_subparsers(dest='command')
    acquiring = commands.add_parser('acquire')
    acquiring.add_argument('--dest', required=True)
    acquiring.add_argument('--openssl', default=argparse.SUPPRESS)
    verifying = commands.add_parser('verify')
    verifying.add_argument('--archive', required=True)
    verifying.add_argument('--sidecar')
    verifying.add_argument('--openssl', default=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.self_test == bool(args.command):
        parser.error('choose exactly one of --self-test, acquire or verify')
    if args.self_test:
        return self_test(args.openssl)
    if args.command == 'acquire':
        info = acquire(args.dest, args.openssl)
        print('PRODUCER_PASS ' + json.dumps(info, sort_keys=True))
        return 0
    archive = Path(args.archive)
    sidecar = Path(args.sidecar) if args.sidecar else archive.with_name(archive.name + '.minisig')
    _, info = load_verified(archive, sidecar, resolve_openssl(args.openssl))
    print('PRODUCER_VERIFY_PASS ' + json.dumps(info, sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.TimeoutExpired, tarfile.TarError, json.JSONDecodeError,
            http.client.HTTPException, lzma.LZMAError, EOFError) as failure:
        print('PRODUCER_FAIL: ' + describe_failure(failure), file=sys.stderr)
        sys.exit(1)
