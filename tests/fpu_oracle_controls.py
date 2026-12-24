"""Compiler-free controls for the Phase-49 FPU model and checker.

usage: fpu_oracle_controls.py

Drives tools/fpu_reference.py, tools/fpu_oracle_check.py and tools/fpu_sweep_gen.py through their public CLIs only
and asserts each exact pass line. Cases: the model --check line; the model --self-test prints the regeneration line
and the self-test line with mutants=4; the model --check-ast line; the checker --check-vectors, --check-known,
--check-sweep, --check-history and --check-receipts lines; and the sweep generator --check and --self-test lines. No
model internal is imported. Exit 0 when all pass."""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

failures = []


def expect(cond, what):
    if not cond:
        failures.append(what)
        print('FAIL:', what)


def tool(*args):
    r = subprocess.run([sys.executable, '-I', *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60,
                       cwd=ROOT)
    return r.returncode, r.stdout.decode(), r.stderr.decode()


def exact(args, expected, what):
    code, out, err = tool(*args)
    expect(code == 0 and out.strip() == expected and not err.strip(),
           '%s changed: %d %r %r' % (what, code, out, err))


# ---- cases --------------------------------------------------------------------------------------------------------
def c_model_check(tmp):
    exact(('tools/fpu_reference.py', '--check'),
          'FPU_REF_PASS forms=64 cases=2169 known=77 bulk=16', 'model --check line')


def c_model_self_test(tmp):
    code, out, err = tool('tools/fpu_reference.py', '--self-test')
    lines = out.strip().splitlines()
    expect(code == 0 and not err.strip() and lines == ['FPU_REF_PASS forms=64 cases=2169 known=77 bulk=16',
                                                       'FPU_REF_SELFTEST_PASS cases=77 mutants=4'],
           'model --self-test lines changed: %d %r %r' % (code, out, err))


def c_model_ast(tmp):
    exact(('tools/fpu_reference.py', '--check-ast'), 'FPU_REF_AST_PASS files=1', 'model --check-ast line')


def c_checker_vectors(tmp):
    exact(('tools/fpu_oracle_check.py', '--check-vectors'),
          'FPU_ORACLE_PASS mode=check-vectors admit=1845 refuse=324 forms=49 refuse_forms=16 bulk_families=16',
          'checker --check-vectors line')


def c_checker_known(tmp):
    exact(('tools/fpu_oracle_check.py', '--check-known'),
          'FPU_ORACLE_PASS mode=check-known known=77 forms=49', 'checker --check-known line')


def c_checker_sweep(tmp):
    exact(('tools/fpu_oracle_check.py', '--check-sweep'),
          'FPU_ORACLE_PASS mode=check-sweep words=231 profile8_accept=49 profile7_refuse=231',
          'checker --check-sweep line')


def c_checker_history(tmp):
    # The status flips to oracle_before_core_verified on the first production commit after
    # the freeze (Phase 50's src/fpu.h), and the amendment count changes when a model
    # amendment lands. Only the stable invariants are pinned here.
    code, out, err = tool('tools/fpu_oracle_check.py', '--check-history')
    expect(code == 0 and not err.strip() and re.fullmatch(
        r'FPU_ORACLE_PASS mode=check-history '
        r'status=(?:oracle_frozen_awaiting_core|oracle_before_core_verified) '
        r'pinned=17 amendments=(?:empty|[1-9][0-9]*)', out.strip()) is not None,
        'checker --check-history line changed: %d %r %r' % (code, out, err))


def c_checker_receipts(tmp):
    exact(('tools/fpu_oracle_check.py', '--check-receipts'),
          'FPU_ORACLE_PASS mode=check-receipts receipts=3 divergences=none',
          'checker --check-receipts line')


def c_sweep_gen_check(tmp):
    exact(('tools/fpu_sweep_gen.py', '--check'), 'FPU_SWEEP_GEN_PASS words=231',
          'sweep generator --check line')


def c_sweep_gen_self_test(tmp):
    exact(('tools/fpu_sweep_gen.py', '--self-test'), 'FPU_SWEEP_GEN_SELFTEST_PASS',
          'sweep generator --self-test line')


CASES = [('model_check', c_model_check), ('model_self_test', c_model_self_test), ('model_ast', c_model_ast),
         ('oracle_vectors', c_checker_vectors), ('oracle_known', c_checker_known),
         ('oracle_sweep', c_checker_sweep), ('oracle_history', c_checker_history),
         ('oracle_receipts', c_checker_receipts), ('sweep_gen_check', c_sweep_gen_check),
         ('sweep_gen_self_test', c_sweep_gen_self_test)]


def main(argv):
    if argv:
        print(__doc__)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        for name, fn in CASES:
            fn(tmp)
    if failures:
        print('FPU_ORACLE_CONTROLS_FAIL cases=%d failures=%d' % (len(CASES), len(failures)))
        return 1
    print('FPU_ORACLE_CONTROLS_PASS cases=%d' % len(CASES))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
