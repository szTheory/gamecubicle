"""Compiler-free controls for the Phase-50 decode sweep and fuzz binaries.

usage: fpu_phase50_controls.py <build-dir>

Runs the built cpu_sweep_api and cpu_fuzz_api through their public CLIs only and asserts each
exact pass line and exit-42 control. Cases: the live profile-8 sweep pass line (231 words, 49
accept, 182 refuse), the frozen Phase-50 snapshot's profile-7 sweep pass line (231/0/231 with
retire=0 fault=0), the --wrong-verdict and --wrong-key-table controls on the live file, the
profile-8 fuzz pass line, and the --wrong-leak=fpr|fpscr|msr controls. Exit 0 when all pass."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SWEEP = os.path.join(ROOT, 'fixtures', 'fpu-oracle', 'sweep-verdicts.txt')
SWEEP50 = os.path.join(ROOT, 'fixtures', 'fpu-oracle', 'sweep-verdicts-50.txt')
VECTORS = os.path.join(ROOT, 'fixtures', 'fpu-oracle', 'vectors.txt')

failures = []


def expect(cond, what):
    if not cond:
        failures.append(what)
        print('FAIL:', what)


def run(build, *args):
    r = subprocess.run([os.path.join(build, args[0]), *args[1:]], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=240)
    return r.returncode, r.stdout.decode(), r.stderr.decode()


def pass_line(build, expected, *args):
    code, out, err = run(build, *args)
    lines = out.splitlines()
    expect(code == 0 and not err.strip() and len(lines) == 2
           and re.fullmatch(expected, lines[0]) is not None and lines[1].startswith('{'),
           '%s changed: %d %r %r' % (' '.join(args), code, out, err))


def exit42(build, expected_stderr, *args):
    code, out, err = run(build, *args)
    expect(code == 42 and not out.strip() and err.strip() == expected_stderr,
           '%s control changed: %d %r %r' % (' '.join(args), code, out, err))


def c_sweep8(build):
    pass_line(build, r'CPU_SWEEP_PASS words=231 accept=49 refuse=182 retire=[0-9]+ fault=[0-9]+ '
                     r'table_refused=[0-9]+ primaries=[0-9]+ extended=[0-9]+',
              'cpu_sweep_api', SWEEP, '--profile', '8')


def c_sweep7(build):
    pass_line(build, r'CPU_SWEEP_PASS words=231 accept=0 refuse=231 retire=0 fault=0 '
                     r'table_refused=[0-9]+ primaries=[0-9]+ extended=[0-9]+',
              'cpu_sweep_api', SWEEP50, '--profile', '7')


def c_sweep_wrong_verdict(build):
    exit42(build, 'EXPECTED_CPU_SWEEP_WRONG_VERDICT differing=1',
           'cpu_sweep_api', SWEEP, '--profile', '8', '--wrong-verdict')


def c_sweep_wrong_key_table(build):
    exit42(build, 'EXPECTED_CPU_SWEEP_WRONG_KEY_TABLE table_differing=1',
           'cpu_sweep_api', SWEEP, '--profile', '8', '--wrong-key-table')


def c_fuzz8(build):
    pass_line(build, r'CPU_FUZZ_PASS words=8192 refused=[0-9]+ faulted=[0-9]+ retired=[0-9]+ '
                     r'memory_forms=[0-9]+ partitions=192 rechecks=6 full_ram_samples=[0-9]+',
              'cpu_fuzz_api', VECTORS, '--profile', '8')


def c_fuzz_leak(build, kind):
    exit42(build, 'EXPECTED_CPU_FUZZ_WRONG_LEAK kind=' + kind,
           'cpu_fuzz_api', VECTORS, '--profile', '8', '--wrong-leak=' + kind)


CASES = [('sweep_profile8', c_sweep8), ('sweep_profile7', c_sweep7),
         ('sweep_wrong_verdict', c_sweep_wrong_verdict),
         ('sweep_wrong_key_table', c_sweep_wrong_key_table), ('fuzz_profile8', c_fuzz8),
         ('fuzz_wrong_leak_fpr', lambda build: c_fuzz_leak(build, 'fpr')),
         ('fuzz_wrong_leak_fpscr', lambda build: c_fuzz_leak(build, 'fpscr')),
         ('fuzz_wrong_leak_msr', lambda build: c_fuzz_leak(build, 'msr'))]


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    build = argv[0]
    for _name, fn in CASES:
        fn(build)
    if failures:
        print('FPU_PHASE50_CONTROLS_FAIL cases=%d failures=%d' % (len(CASES), len(failures)))
        return 1
    print('FPU_PHASE50_CONTROLS_PASS cases=%d' % len(CASES))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
