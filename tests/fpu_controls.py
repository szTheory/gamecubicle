"""Compiler-free controls for the profile-8 floating-point scan and the profile-7 refusal boundary.

usage: fpu_controls.py

Every image is built here from raw instruction words with the hand-built ELF writer in tools/devkit_scan.py, so the
controls need no compiler, SDK or CRT. Cases: the profile-7 self-test still prints its exact byte-identical line; the
profile-8 self-test prints its own line with the measured key count; planted scalar float forms (fadds, lfs) are
admitted at profile 8; the forms profile 8 does not list (fres, frsqrte, fsqrts, fsqrt) are refused with word and
offset; A-form words whose FRC operand varies are admitted under the same key; and the opcode-63 forms that collide on
a six-bit XO (fcmpu/mcrfs, mffs/mtfsf, fmr/fabs/fnabs) keep pairwise distinct keys. Exit 0 when all pass."""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import devkit_scan as ds  # noqa: E402

failures = []


def expect(cond, what):
    if not cond:
        failures.append(what)
        print('FAIL:', what)


def tool(*args):
    r = subprocess.run([sys.executable, '-I', *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25,
                       cwd=ROOT)
    return r.returncode, r.stdout.decode(), r.stderr.decode()


def image(words):
    return ds.make_elf([(0x80003100, ds.words(words), 5, None)])


def accepted(keys, words, what):
    try:
        return ds.scan_image(image(words), keys)
    except ds.Refused as error:
        expect(False, '%s was refused: %s' % (what, error))
        return 0


def refused(keys, words, what, word):
    try:
        ds.scan_image(image(words), keys)
    except ds.Refused as error:
        expect('0x%08x' % word in str(error) and '0x80003104' in str(error),
               '%s refused without word and offset: %s' % (what, error))
    else:
        expect(False, '%s was accepted' % what)


# ---- cases --------------------------------------------------------------------------------------------------------
def c_profile7_self_test(tmp):
    code, out, err = tool('tools/devkit_scan.py', '--self-test')
    expect(code == 0 and out.strip() == 'DEVKIT_SCAN_SELF_TEST_PASS keys=117',
           'profile-7 self-test line changed: %d %r %r' % (code, out, err))


def c_profile8_self_test(tmp):
    code, out, err = tool('tools/devkit_scan.py', '--self-test', '--profile', '8')
    expect(code == 0 and out.strip() == 'DEVKIT_SCAN_SELF_TEST_PASS profile=8 keys=166',
           'profile-8 self-test line changed: %d %r %r' % (code, out, err))


def c_profile8_admits(tmp):
    keys = ds.admitted_keys(8)
    for name, word in (('fadds', 0xEC64282A), ('lfs', 0xC0230000)):
        expect(accepted(keys, [word], name) == 1, 'profile 8 did not admit one ' + name)


def c_profile8_refuses(tmp):
    keys = ds.admitted_keys(8)
    for name, word in (('fres', 0xEC602030), ('frsqrte', 0xFC602034), ('fsqrts', 0xEC60202C),
                       ('fsqrt', 0xFC60202C)):
        refused(keys, [0xEC64282A, word], name, word)


def c_frc_varied(tmp):
    keys = ds.admitted_keys(8)
    for name, word in (('fadds with a varied FRC', 0xEC64302A), ('fmul with a varied FRC', 0xFC6401B2)):
        expect(accepted(keys, [word], name) == 1, 'profile 8 did not admit ' + name)


def c_key_distinct(tmp):
    for a, b, what in ((0xFE832000, 0xFE880080, 'fcmpu and mcrfs'),
                       (0xFC60048E, 0xFD4A1D8E, 'mffs and mtfsf'),
                       (0xFC602090, 0xFC602210, 'fmr and fabs'),
                       (0xFC602090, 0xFC602110, 'fmr and fnabs'),
                       (0xFC602210, 0xFC602110, 'fabs and fnabs')):
        expect(ds.key_of(a) != ds.key_of(b), what + ' share a key')


CASES = [('profile7_self_test', c_profile7_self_test), ('profile8_self_test', c_profile8_self_test),
         ('profile8_admits', c_profile8_admits), ('profile8_refuses', c_profile8_refuses),
         ('frc_varied', c_frc_varied), ('key_distinct', c_key_distinct)]


def main(argv):
    if argv:
        print(__doc__)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        for name, fn in CASES:
            fn(tmp)
    if failures:
        print('FPU_CONTROLS_FAIL cases=%d failures=%d' % (len(CASES), len(failures)))
        return 1
    print('FPU_CONTROLS_PASS cases=%d' % len(CASES))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
