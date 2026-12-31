#!/usr/bin/env python3
"""Developer kit compile recipe over the pinned Zig producer, plus the offline admission check.

  compile SRC... --out FILE.elf [--dol FILE.dol] [--opt O2|Os] [-D NAME[=VAL]] [-I DIR] [--define-for PATH=NAME[=VAL]]
  verify-example   local; rebuilds the example at both levels and the committed frame guests from two working
                   directories (needs the producer)
  record           local; as verify-example, then writes the frame guest DOLs and the record
  check            offline; verifies recorded source and DOL digests, flags and producer identity, and scans the
                   committed DOLs (no producer)
  --self-test      offline; proves check fails on tampered records and images

The producer is the pinned Zig only; digests are read from fixtures/compiled/admission.json, never copied here.
The producer is never a gate dependency: only check and --self-test belong in the gate."""
import argparse, contextlib, copy, hashlib, json, os, shutil, subprocess, sys, tarfile, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import devkit_dol, devkit_scan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
COMPILED = ROOT / 'fixtures/compiled'
RECORD = ROOT / 'fixtures/devkit/admission.json'
LICENSE_ID = 'Apache-2.0'  # the kit files are under the repository's LICENSE
SCHEMA = 'gamecubicle.devkit-admission.v1'
OPTS = ('O2', 'Os')
DEFAULT_ARCHIVE = Path.home() / '.cache/gamecubicle-producer/zig-0.17.1/zig-aarch64-macos-0.17.1.tar.xz'
KIT_FILES = ['devkit/start.s', 'devkit/link.ld', 'devkit/libc.c', 'devkit/include/stdint.h', 'devkit/include/stddef.h',
             'devkit/include/stdbool.h', 'devkit/include/string.h', 'devkit/include/stdlib.h',
             'devkit/include/gc_result.h', 'devkit/examples/sum.c', 'devkit/platform.c',
             'devkit/include/gc_platform.h', 'devkit/examples/frames.c']
EXAMPLE_SOURCES = ['devkit/examples/sum.c', 'devkit/libc.c']
FRAME_SOURCES = ['devkit/examples/frames.c', 'devkit/platform.c', 'devkit/libc.c']
# The committed guest images the platform harness runs, with their defines. GC_FRAMES_TEAR plants the drawing bug.
FRAME_DOLS = {'fixtures/platform/frames.dol': (), 'fixtures/platform/frames-tear.dol': ('GC_FRAMES_TEAR',)}
DOL_LIMIT = 1 << 20  # bytes; each image is a few KiB
EXPECTED = 'arithmetic: 1 to 100 sums to 5050; strlen of a six-character literal is 6'
STEP_TIMEOUT = 120
FORBIDDEN_FLAGS = ('-msoft-float', '-O0', '-O1', '-O3', '-Ofast', '-O')


def fail(msg):
    raise SystemExit('devkit_build: ' + msg)


def require(ok, msg):
    if not ok:
        fail(msg)


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p, limit=400 * 1024 * 1024):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        n = 0
        while True:
            c = f.read(1 << 20)
            if not c:
                break
            n += len(c)
            require(n <= limit, 'file too large: ' + str(p))
            h.update(c)
    return h.hexdigest()


def pinned():
    a = json.loads((COMPILED / 'admission.json').read_text())
    t = a['toolchain']
    return {'release': t['release'], 'frontend': t['frontend'], 'host': t['host'], 'archive_size': t['archive_size'],
            'archive_sha256': t['archive_sha256'], 'compiler_sha256': t['compiler_sha256']}


def recipe_parts():
    """(compile_flags, link_flags) from the pinned recipe; -O2 is a placeholder, link script path is a placeholder."""
    argv = json.loads((COMPILED / 'recipe.json').read_text())['argv']
    require(argv[0] == 'cc', 'recipe shape')
    head = argv[1:argv.index('-o')]
    link = [a for a in head if a.startswith('-Wl,') or a == '-nostdlib']
    comp = [a for a in head if a not in link]
    return comp, link


def flag_record():
    comp, link = recipe_parts()
    return {'compile': ['-O{opt}' if a == '-O2' else a for a in comp] + ['-I', 'devkit/include'],
            'link': ['-Wl,-T,devkit/link.ld' if a == '-Wl,-T,link.ld' else a for a in link]}


@contextlib.contextmanager
def producer(archive):
    """Extract the pinned archive into a fresh temporary directory, verify the compiler digest, yield (zig, env, work)."""
    p = pinned()
    archive = Path(archive)
    require(archive.is_file(), 'pinned archive not found; run tools/producer.py verify first')
    require(archive.stat().st_size == p['archive_size'], 'archive size differs from the pin')
    require(sha_file(archive, p['archive_size']) == p['archive_sha256'], 'archive digest differs from the pin')
    with tempfile.TemporaryDirectory(prefix='gamecubicle-devkit-') as tmp:
        work = Path(tmp)
        tool = work / 'tool'
        tool.mkdir()
        with tarfile.open(archive, 'r:xz') as tar:
            members = tar.getmembers()
            require(len(members) <= 25000 and sum(m.size for m in members) <= 600 * 1024 * 1024, 'archive resource limit')
            for m in members:
                q = Path(m.name)
                require(not q.is_absolute() and '..' not in q.parts and (m.isfile() or m.isdir()), 'unsafe archive member')
            tar.extractall(tool, members=members, filter='data')
        zig = tool / ('zig-%s-%s' % (p['host'], p['release'])) / 'zig'
        require(zig.is_file(), 'compiler missing from archive')
        require(sha_file(zig) == p['compiler_sha256'], 'compiler digest differs from the pin')
        env = {k: v for k, v in os.environ.items() if k not in (
            'CPATH', 'C_INCLUDE_PATH', 'CPLUS_INCLUDE_PATH', 'LIBRARY_PATH', 'CFLAGS', 'LDFLAGS', 'SDKROOT',
            'MACOSX_DEPLOYMENT_TARGET')}
        yield zig, env, work


def run(argv, cwd, env):
    with tempfile.TemporaryFile() as out:
        try:
            r = subprocess.run([str(x) for x in argv], cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT,
                               timeout=STEP_TIMEOUT)
        except subprocess.TimeoutExpired:
            fail('producer step timed out')
        out.seek(0)
        text = out.read(65537)
    require(len(text) <= 65536, 'producer output excessive')
    require(r.returncode == 0, 'producer failed:\n' + text.decode(errors='replace'))
    return text.decode(errors='replace')


def build(zig, env, work, kit, srcs, out, opt, defines=(), includes=(), define_for=(), warnings=()):
    """Compile each source to an object then link with the kit start file and link script. kit is the kit root
    (the directory holding devkit/)."""
    require(opt in OPTS, 'only -O2 and -Os are accepted (-O0 does not link under the pinned producer)')
    for w in warnings:
        require(w.startswith('-Wno-') and w.isascii() and ' ' not in w, 'only -Wno-* warning flags are accepted: ' + w)
    for a in list(defines) + list(includes):
        require(a not in FORBIDDEN_FLAGS and not a.startswith('-O') and a != '-msoft-float', 'refused flag ' + a)
    per_file = {}
    for item in define_for:
        path, _, d = item.partition('=')
        require(path and d, '--define-for needs PATH=NAME[=VAL]')
        per_file.setdefault(str(Path(path)), []).append(d)
    comp, link = recipe_parts()
    require('-msoft-float' not in comp, 'refusing -msoft-float')
    comp = ['-O' + opt if a == '-O2' else a for a in comp]
    cache = work / ('cache%d' % len(list(work.glob('cache*'))))
    env = dict(env, ZIG_GLOBAL_CACHE_DIR=str(cache / 'global'), ZIG_LOCAL_CACHE_DIR=str(cache / 'local'))
    objs_dir = cache / 'obj'
    objs_dir.mkdir(parents=True)
    inc = ['-I', str(kit / 'devkit/include')]
    for d in includes:
        inc += ['-I', str(d)]
    objs = []
    for i, s in enumerate([kit / 'devkit/start.s'] + [Path(x) for x in srcs]):
        extra = list(warnings)
        for d in defines:
            extra.append('-D' + d)
        key = str(s)
        for pth, ds in per_file.items():
            if key == pth or key.endswith('/' + pth):
                extra += ['-D' + d for d in ds]
        o = objs_dir / ('%d.o' % i)
        run([zig, 'cc'] + comp + inc + extra + ['-c', s, '-o', o], work, env)
        objs.append(o)
    link = ['-Wl,-T,' + str(kit / 'devkit/link.ld') if a == '-Wl,-T,link.ld' else a for a in link]
    run([zig, 'cc'] + comp + link + objs + ['-o', out], work, env)
    return sha_file(out)


def cmd_compile(a):
    require(a.opt in OPTS, 'only -O2 and -Os are accepted')
    srcs = [Path(s).resolve() for s in a.src]
    for s in srcs:
        require(s.is_file(), 'missing source ' + str(s))
    define_for = []
    for item in a.define_for:
        path, _, d = item.partition('=')
        define_for.append(str(Path(path).resolve()) + '=' + d)
    out = Path(a.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + '.part')
    try:
        with producer(a.archive) as (zig, env, work):
            digest = build(zig, env, work, ROOT, srcs, part, a.opt, a.define, a.include, define_for)
        # A program the opcode scan rejects is never written; a DOL is written only from a scanned ELF.
        try:
            words = devkit_scan.scan_file(part)
            dol = devkit_dol.convert(part.read_bytes())[0] if a.dol else None
        except (devkit_scan.Refused, devkit_dol.Refused) as e:
            fail('refused: ' + str(e))
        os.replace(part, out)
        if dol is not None:
            Path(a.dol).resolve().write_bytes(dol)
    finally:
        part.unlink(missing_ok=True)
    print('%s sha256=%s scanned_words=%d' % (out.name, digest, words))


def copy_kit(dst):
    for rel in KIT_FILES:
        t = dst / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, t)


def copy_dols(dst):
    for rel in FRAME_DOLS:
        t = dst / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, t)


def build_products(archive):
    """Build the example at both levels and the frame guests at -O2, each from two kit copies at different depths.
    Return ({opt: ELF digest}, {repository path: DOL bytes})."""
    got, dols = {}, {}
    with producer(archive) as (zig, env, work):
        a = work / 'a'
        b = work / 'deeper/than/a/b'
        copy_kit(a)
        copy_kit(b)
        for opt in OPTS:
            ds = []
            for n, kit in (('a', a), ('b', b)):
                ds.append(build(zig, env, work, kit, [kit / s for s in EXAMPLE_SOURCES], work / ('%s-%s.elf' % (n, opt)), opt))
            require(ds[0] == ds[1], 'digest differs between working directories at -' + opt)
            got[opt] = ds[0]
        for rel, defines in FRAME_DOLS.items():
            images = []
            for n, kit in (('a', a), ('b', b)):
                elf = work / ('%s-%s.elf' % (n, Path(rel).stem))
                build(zig, env, work, kit, [kit / s for s in FRAME_SOURCES], elf, 'O2', defines)
                # The same order as compile: a DOL is converted only from a scanned ELF.
                try:
                    devkit_scan.scan_file(elf)
                    images.append(devkit_dol.convert(elf.read_bytes())[0])
                except (devkit_scan.Refused, devkit_dol.Refused) as e:
                    fail('refused %s: %s' % (rel, e))
            require(images[0] == images[1], 'bytes differ between working directories: ' + rel)
            dols[rel] = images[0]
    return got, dols


def make_record(products):
    sources = {rel: sha_file(ROOT / rel) for rel in KIT_FILES}
    return {
        'schema': SCHEMA,
        'sources': sources,
        'flags': flag_record(),
        'allowed_optimization': list(OPTS),
        'producer': pinned(),
        'products': {'sum.elf-O2': products['O2'], 'sum.elf-Os': products['Os']},
        'dols': {rel: sha_file(ROOT / rel) for rel in FRAME_DOLS},
        'example_sources': EXAMPLE_SOURCES,
        'expected_result': EXPECTED,
        'profile_prerequisite': 7,
        'local_use': True,
        'license': LICENSE_ID,
        'rights': 'All kit files are original project text; no SDK, CRT, libogc or devkitPPC. Apache-2.0, see LICENSE.',
        'claim': 'Works with the pinned Zig producer; other LLVM builds are untested.',
        'products_are_hashes_only': True,
    }


def validate(rec, root):
    errs = []
    if rec.get('schema') != SCHEMA:
        errs.append('schema')
    src = rec.get('sources')
    if not isinstance(src, dict) or sorted(src) != sorted(KIT_FILES):
        errs.append('source list differs from the kit file list')
        src = src if isinstance(src, dict) else {}
    for rel, want in src.items():
        p = Path(root) / rel
        if rel not in KIT_FILES:
            continue
        if not p.is_file():
            errs.append('missing ' + rel)
        elif sha_file(p) != want:
            errs.append('digest mismatch ' + rel)
    if rec.get('flags') != flag_record():
        errs.append('flags differ from the pinned recipe')
    if rec.get('producer') != pinned():
        errs.append('producer differs from fixtures/compiled/admission.json')
    if rec.get('allowed_optimization') != list(OPTS):
        errs.append('allowed optimization levels')
    prods = rec.get('products')
    if not (isinstance(prods, dict) and sorted(prods) == ['sum.elf-O2', 'sum.elf-Os']
            and all(isinstance(v, str) and len(v) == 64 and all(c in '0123456789abcdef' for c in v) for v in prods.values())):
        errs.append('product digests')
    dols = rec.get('dols')
    if not isinstance(dols, dict) or sorted(dols) != sorted(FRAME_DOLS):
        errs.append('DOL list differs from the committed frame guests')
    else:
        keys = devkit_scan.admitted_keys(7)
        for rel, want in dols.items():
            p = Path(root) / rel
            if not p.is_file():
                errs.append('missing ' + rel)
                continue
            with open(p, 'rb') as f:
                image = f.read(DOL_LIMIT + 1)
            if len(image) > DOL_LIMIT:
                errs.append('oversized ' + rel)
                continue
            if sha_bytes(image) != want:
                errs.append('digest mismatch ' + rel)
            try:
                devkit_scan.scan_dol(image, keys)
            except devkit_scan.Refused as e:
                errs.append('scan refused %s: %s' % (rel, e))
    if rec.get('local_use') is not True or rec.get('license') != LICENSE_ID or rec.get('profile_prerequisite') != 7:
        errs.append('rights or profile fields')
    if rec.get('expected_result') != EXPECTED:
        errs.append('expected result source')
    text = json.dumps(rec)
    if '/Users/' in text or '/home/' in text or 'seconds' in text or 'timing' in text:
        errs.append('path or timing in record')
    return errs


def cmd_check(_a=None):
    rec = json.loads(RECORD.read_text())
    errs = validate(rec, ROOT)
    require(not errs, 'check failed: ' + '; '.join(errs))
    print('DEVKIT_CHECK_PASS sources=%d' % len(rec['sources']))


def cmd_self_test():
    rec = json.loads(RECORD.read_text())
    require(validate(rec, ROOT) == [], 'self-test: the real record must pass')
    bad = copy.deepcopy(rec)
    k = sorted(bad['sources'])[0]
    h = bad['sources'][k]
    bad['sources'][k] = ('0' if h[0] != '0' else '1') + h[1:]
    require(validate(bad, ROOT), 'self-test: flipped source digest was accepted')
    bad = copy.deepcopy(rec)
    del bad['sources'][k]
    require(validate(bad, ROOT), 'self-test: dropped source was accepted')
    bad = copy.deepcopy(rec)
    bad['producer']['compiler_sha256'] = '0' * 64
    require(validate(bad, ROOT), 'self-test: wrong producer was accepted')
    for license_id in (None, 'CC0-1.0'):
        bad = copy.deepcopy(rec)
        bad['license'] = license_id
        require(validate(bad, ROOT) == ['rights or profile fields'], 'self-test: license %r was accepted' % license_id)
    bad = copy.deepcopy(rec)
    bad['allowed_optimization'] = ['O0', 'O2', 'Os']
    require(validate(bad, ROOT), 'self-test: widened optimization was accepted')
    dol = sorted(FRAME_DOLS)[0]
    bad = copy.deepcopy(rec)
    h = bad['dols'][dol]
    bad['dols'][dol] = ('0' if h[0] != '0' else '1') + h[1:]
    require(validate(bad, ROOT) == ['digest mismatch ' + dol], 'self-test: flipped DOL digest was accepted')
    bad = copy.deepcopy(rec)
    del bad['dols'][dol]
    require(validate(bad, ROOT), 'self-test: dropped DOL was accepted')
    with tempfile.TemporaryDirectory() as t:
        copy_kit(Path(t))
        copy_dols(Path(t))
        require(validate(rec, t) == [], 'self-test: the copied tree must pass')
        image = (Path(t) / dol).read_bytes()
        (Path(t) / dol).write_bytes(image[:-1] + bytes([image[-1] ^ 1]))
        require('digest mismatch ' + dol in validate(rec, t), 'self-test: changed DOL byte was accepted')
        # A refused word with its digest recorded must still be caught: the first text word becomes lwarx.
        first = int.from_bytes(image[:4], 'big')
        planted = image[:first] + (0x7C601828).to_bytes(4, 'big') + image[first + 4:]
        (Path(t) / dol).write_bytes(planted)
        bad = copy.deepcopy(rec)
        bad['dols'][dol] = sha_bytes(planted)
        errs = validate(bad, t)
        require(len(errs) == 1 and errs[0].startswith('scan refused ' + dol) and '0x7c601828' in errs[0],
                'self-test: refused word in a recorded DOL was accepted')
        os.unlink(Path(t) / dol)
        require('missing ' + dol in validate(rec, t), 'self-test: missing DOL not reported')
        copy_dols(Path(t))
        (Path(t) / 'devkit/libc.c').write_text('/* changed */\n')
        require('digest mismatch devkit/libc.c' in validate(rec, t), 'self-test: changed source tree was accepted')
        os.unlink(Path(t) / 'devkit/start.s')
        require('missing devkit/start.s' in validate(rec, t), 'self-test: missing file not reported')
    # option guard
    for o in ('O0', 'O1', 'O3', ''):
        try:
            build(None, {}, Path('.'), ROOT, [], Path('x'), o)
        except SystemExit:
            continue
        fail('self-test: optimization level %r was accepted' % o)
    print('DEVKIT_SELF_TEST_PASS')


def cmd_verify_example(a):
    started = time.perf_counter()
    got, dols = build_products(a.archive)
    rec = json.loads(RECORD.read_text())
    want = {'O2': rec['products']['sum.elf-O2'], 'Os': rec['products']['sum.elf-Os']}
    require(got == want, 'product digests differ from the record: %s' % json.dumps(got))
    for rel, image in dols.items():
        require((ROOT / rel).is_file() and (ROOT / rel).read_bytes() == image,
                'rebuilt bytes differ from the committed ' + rel)
        require(sha_bytes(image) == rec['dols'][rel], 'rebuilt digest differs from the record: ' + rel)
    print('DEVKIT_VERIFY_EXAMPLE_PASS O2=%s Os=%s (%.1f s)' % (got['O2'], got['Os'], time.perf_counter() - started))


def cmd_record(a):
    got, dols = build_products(a.archive)
    for rel, image in dols.items():
        (ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / rel).write_bytes(image)
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    RECORD.write_text(json.dumps(make_record(got), indent=2, sort_keys=True) + '\n')
    print('wrote record O2=%s Os=%s' % (got['O2'], got['Os']))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--self-test', action='store_true')
    sub = p.add_subparsers(dest='cmd')
    c = sub.add_parser('compile')
    c.add_argument('src', nargs='+')
    c.add_argument('--out', required=True)
    c.add_argument('--dol', help='also write the converted DOL here')
    c.add_argument('--opt', default='O2')
    c.add_argument('-D', dest='define', action='append', default=[])
    c.add_argument('-I', dest='include', action='append', default=[])
    c.add_argument('--define-for', action='append', default=[])
    c.add_argument('--archive', default=str(DEFAULT_ARCHIVE))
    for n in ('verify-example', 'record'):
        s = sub.add_parser(n)
        s.add_argument('--archive', default=str(DEFAULT_ARCHIVE))
    sub.add_parser('check')
    a = p.parse_args()
    if a.self_test:
        return cmd_self_test()
    if a.cmd == 'compile':
        return cmd_compile(a)
    if a.cmd == 'verify-example':
        return cmd_verify_example(a)
    if a.cmd == 'record':
        return cmd_record(a)
    if a.cmd == 'check':
        return cmd_check()
    p.error('a command or --self-test is required')


if __name__ == '__main__':
    main()
