"""Compiler-free controls for the Phase-51 workload rights and execution record.

Run as: python3 -I tests/fpu_workload_controls.py

Reads only committed files; builds nothing, fetches nothing and opens no socket. The live record
must separate code, expected-value and image rights, match the pinned upstream identities, equal
the producer record's execution objects, carry the independently derived skeeto image digest and
leave no upstream or built guest binary tracked. Cases: the live record validation plus eleven
in-memory negative controls, each of which must be refused:

  tampered_check_word         a changed Handmade Math check word
  zero_test_execution         a zero-test Handmade Math execution
  wrong_image_digest          a wrong skeeto image digest
  missing_image_rights        a removed image rights section
  wrong_notice                a changed upstream license notice
  private_path                a private locator planted in the record
  committed_upstream_filename a tracked file named after an upstream source
  tracked_guest_binary        an injected tracked fixtures/fpu-oracle/**/*.elf path
  tampered_code_files         a changed code.files digest
  tampered_code_project       a changed code.project name
  hmm_image_produced          a Handmade Math image section claiming produced=True

Exit 0 only when the live record is clean and every planted fault is refused."""
import copy
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORD_PATH = os.path.join(ROOT, 'fixtures', 'fpu-oracle', 'workload-results.json')
SPIKE_PATH = os.path.join(ROOT, 'fixtures', 'fpu-oracle', 'producer-spike.json')
UPSTREAM_PATH = os.path.join(ROOT, 'fixtures', 'fpu-oracle', 'upstream.json')

HMM = 'handmade-math-subset'
SKEETO = 'skeeto-mandel-scalar'
UPSTREAM_NAMES = {'HandmadeMath/HandmadeMath': HMM, 'skeeto/mandel-simd': SKEETO}
# The two upstream licenses the record must notice; the record's notices are validated, not assumed.
NOTICES = {'HandmadeMath/HandmadeMath': 'CC0-1.0', 'skeeto/mandel-simd': 'Unlicense'}
HMM_SUMMARY = '60/60 tests passed overall, 0 failures'
SKEETO_DIGEST = '0c720accca302531e03205e017629ac1a6684a258196775edcb054aa615adbe2'
SKEETO_DISTINCT_VALUES = [3, 5, 6, 7, 8, 9, 14]
UPSTREAM_SOURCE_NAMES = {'mandel.c', 'mandel.h', 'HandmadeMath.h', 'LICENSE', 'UNLICENSE'}
FPU_FIXTURES_PREFIX = 'fixtures/fpu-oracle/'
DIGEST_LIMIT = 64 * 1024 * 1024

# Built from parts so this file does not match the publication scan itself.
PRIVATE_PATTERNS = ['.plan' + 'ning', '/Us' + 'ers/', '/ho' + 'me/', '~' + '/',
                    '$' + 'HOME', '$' + '{HOME', '/t' + 'mp/', '/private/' + 'var',
                    '/var/' + 'folders', 'load ' + 'average']
TIMING_WORDS = ('seconds', 'timing', 'load_average', 'load ' + 'average')

failures = []


def expect(cond, what):
    if not cond:
        failures.append(what)
        print('FAIL:', what)


def load(path):
    with open(path, encoding='ascii') as handle:
        return json.load(handle)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 16), b''):
            digest.update(block)
    return digest.hexdigest()


def default_tracked():
    """The committed fixture paths, relative to the repository root."""
    out = subprocess.run(['git', 'ls-files', '-z', '--', 'fixtures'], cwd=ROOT,
                         stdout=subprocess.PIPE, check=True).stdout
    return [item for item in out.decode().split('\0') if item]


def workload(record, name):
    return next(entry for entry in record['workloads'] if entry.get('name') == name)


def validate(record, spike, upstream, tracked=None):
    """Return the error strings for a workload record; empty means every rule holds."""
    errors = []

    def need(cond, message):
        if not cond:
            errors.append(message)

    need(isinstance(record, dict), 'record is not an object')
    if not isinstance(record, dict):
        return errors
    need(record.get('schema') == 'gamecubicle.fpu-workload-results.v1', 'record schema')
    need(record.get('local_use') is True, 'local_use is not true')
    need(record.get('redistribution_authorized') is False, 'redistribution_authorized is not false')
    need(record.get('publication_authorized') is False, 'publication_authorized is not false')
    need(record.get('committed_upstream_files') == [], 'committed_upstream_files is not empty')
    need(record.get('notices') == NOTICES, 'notices differ from the pinned licenses')
    need(record.get('upstream_record_sha256') == sha256_file(UPSTREAM_PATH),
         'upstream record digest differs')

    pinned = {}
    for entry in upstream.get('upstreams', []):
        pinned[entry.get('name')] = entry
    spike_by_name = {entry.get('name'): entry for entry in spike.get('workloads', [])}

    workloads = record.get('workloads')
    need(isinstance(workloads, list) and len(workloads) == 2, 'record does not list two workloads')
    names = [entry.get('name') for entry in workloads] if isinstance(workloads, list) else []
    need(sorted(names) == sorted([HMM, SKEETO]), 'workload names differ')

    for name in (HMM, SKEETO):
        entry = next((item for item in workloads if item.get('name') == name), None) \
            if isinstance(workloads, list) else None
        need(isinstance(entry, dict), 'workload entry missing: ' + name)
        if not isinstance(entry, dict):
            continue
        up = pinned.get(next((key for key, value in UPSTREAM_NAMES.items() if value == name), ''))
        need(isinstance(up, dict), 'pinned upstream entry missing for ' + name)
        sections = [entry.get('code'), entry.get('expected_values'), entry.get('image')]
        need(all(isinstance(section, dict) for section in sections),
             'rights section missing for ' + name)
        need(len({id(section) for section in sections}) == 3,
             'rights sections are not distinct objects for ' + name)
        for section_name, section in zip(('code', 'expected_values', 'image'), sections):
            if not isinstance(section, dict) or not isinstance(up, dict):
                continue
            need(section.get('license') == up.get('license', {}).get('id'),
                 section_name + ' license differs from the pin for ' + name)
            need(section.get('commit') == up.get('commit'),
                 section_name + ' commit differs from the pin for ' + name)
            if section_name == 'code':
                need(section.get('files') == {item['path']: item['sha256']
                                              for item in up.get('files', [])},
                     'code files differ from the pinned upstream for ' + name)
                need(section.get('project') == up.get('name'),
                     'code project differs from the pinned upstream for ' + name)
        execution = entry.get('execution')
        expected = spike_by_name.get(name, {}).get('execution')
        need(execution == expected, 'execution differs from the producer record for ' + name)
        if name == HMM:
            need(isinstance(execution, dict) and execution.get('check_words') == [8, 60, 127, 0],
                 'HMM check words differ')
            need(isinstance(execution, dict) and execution.get('tests') == 60, 'HMM tests differ')
            need(isinstance(execution, dict) and execution.get('failures') == 0,
                 'HMM failures differ')
            need(isinstance(execution, dict) and isinstance(execution.get('retired'), int)
                 and execution['retired'] > 0, 'HMM retired count is not positive')
            need(isinstance(execution, dict) and HMM_SUMMARY in str(execution.get('summary')),
                 'HMM summary line is absent')
            probe = entry.get('host_probe')
            need(isinstance(probe, dict) and probe.get('summary') == HMM_SUMMARY,
                 'HMM host probe summary differs')
            command = probe.get('method') if isinstance(probe, dict) else None
            need(isinstance(command, str) and command.strip(), 'HMM host probe method is absent')
            if isinstance(command, str):
                need(not any(pattern in command for pattern in PRIVATE_PATTERNS + list(TIMING_WORDS)),
                     'HMM host probe method carries private or timing text')
            image_section = entry.get('image')
            need(isinstance(image_section, dict) and image_section.get('produced') is False,
                 'HMM image rights must record produced=False')
        else:
            image = entry.get('image')
            need(isinstance(image, dict) and image.get('sha256') == SKEETO_DIGEST,
                 'skeeto image digest differs')
            need(isinstance(image, dict) and image.get('bytes') == 192, 'skeeto image length differs')
            need(isinstance(image, dict) and image.get('nonzero_bytes') == 192,
                 'skeeto nonzero byte count differs')
            need(isinstance(image, dict) and image.get('distinct_values') == SKEETO_DISTINCT_VALUES,
                 'skeeto distinct values differ')
            expected_values = entry.get('expected_values')
            need(isinstance(expected_values, dict) and expected_values.get('sha256') == SKEETO_DIGEST,
                 'skeeto expected digest differs')
            derivation = expected_values.get('derivation') if isinstance(expected_values, dict) else None
            need(isinstance(derivation, str) and 'independent' in derivation
                 and 'never an emulator observation' in derivation,
                 'skeeto derivation is not independent')
            need(isinstance(execution, dict) and execution.get('log_length') == 192,
                 'skeeto execution log length differs')
            need(isinstance(execution, dict) and execution.get('image_sha256') == SKEETO_DIGEST,
                 'skeeto execution image digest differs')
            need(isinstance(execution, dict) and isinstance(execution.get('nonzero_bytes'), int)
                 and execution['nonzero_bytes'] > 0, 'skeeto execution nonzero bytes is not positive')
            need(isinstance(execution, dict) and execution.get('distinct_values') == SKEETO_DISTINCT_VALUES,
                 'skeeto execution distinct values differ')

    text = json.dumps(record)
    for pattern in PRIVATE_PATTERNS + list(TIMING_WORDS):
        need(pattern not in text, 'private or timing text in the record: ' + pattern)

    paths = tracked if tracked is not None else default_tracked()
    digests = set()
    for up in upstream.get('upstreams', []):
        digests.update(entry.get('sha256') for entry in up.get('files', []))
        digests.add(up.get('license', {}).get('sha256'))
    for item in paths:
        posix = str(item).replace(os.sep, '/')
        need(not (posix.endswith(('.elf', '.dol')) and posix.startswith(FPU_FIXTURES_PREFIX)),
             'built guest binary is tracked: ' + posix)
        need(os.path.basename(posix) not in UPSTREAM_SOURCE_NAMES,
             'upstream source name is tracked: ' + posix)
        path = os.path.join(ROOT, posix) if not os.path.isabs(posix) else posix
        if os.path.isfile(path) and not os.path.islink(path) \
                and os.path.getsize(path) <= DIGEST_LIMIT:
            need(sha256_file(path) not in digests, 'tracked file equals a pinned upstream file: ' + posix)
    return errors


def tampered_check_word():
    record = copy.deepcopy(load(RECORD_PATH))
    workload(record, HMM)['execution']['check_words'] = [8, 60, 127, 1]
    return bool(validate(record, load(SPIKE_PATH), load(UPSTREAM_PATH)))


def zero_test_execution():
    record = copy.deepcopy(load(RECORD_PATH))
    execution = workload(record, HMM)['execution']
    execution['tests'] = 0
    execution['check_words'] = [8, 0, 127, 0]
    return bool(validate(record, load(SPIKE_PATH), load(UPSTREAM_PATH)))


def wrong_image_digest():
    record = copy.deepcopy(load(RECORD_PATH))
    workload(record, SKEETO)['image']['sha256'] = 'f' * 64
    return bool(validate(record, load(SPIKE_PATH), load(UPSTREAM_PATH)))


def missing_image_rights():
    record = copy.deepcopy(load(RECORD_PATH))
    del workload(record, SKEETO)['image']
    return bool(validate(record, load(SPIKE_PATH), load(UPSTREAM_PATH)))


def wrong_notice():
    record = copy.deepcopy(load(RECORD_PATH))
    record['notices']['skeeto/mandel-simd'] = 'MIT'
    return bool(validate(record, load(SPIKE_PATH), load(UPSTREAM_PATH)))


def private_path():
    record = copy.deepcopy(load(RECORD_PATH))
    workload(record, HMM)['code']['note'] = '/Us' + 'ers/' + 'example'
    return bool(validate(record, load(SPIKE_PATH), load(UPSTREAM_PATH)))


def committed_upstream_filename():
    return bool(validate(load(RECORD_PATH), load(SPIKE_PATH), load(UPSTREAM_PATH),
                         tracked=['fixtures/HandmadeMath.h']))


def tracked_guest_binary():
    return bool(validate(load(RECORD_PATH), load(SPIKE_PATH), load(UPSTREAM_PATH),
                         tracked=['fixtures/fpu-oracle/workloads/mandel.elf']))


def tampered_code_files():
    record = copy.deepcopy(load(RECORD_PATH))
    workload(record, HMM)['code']['files']['HandmadeMath.h'] = '0' * 64
    return bool(validate(record, load(SPIKE_PATH), load(UPSTREAM_PATH)))


def tampered_code_project():
    record = copy.deepcopy(load(RECORD_PATH))
    workload(record, HMM)['code']['project'] = 'evil/project'
    return bool(validate(record, load(SPIKE_PATH), load(UPSTREAM_PATH)))


def hmm_image_produced():
    record = copy.deepcopy(load(RECORD_PATH))
    workload(record, HMM)['image']['produced'] = True
    return bool(validate(record, load(SPIKE_PATH), load(UPSTREAM_PATH)))


CASES = [('tampered_check_word', tampered_check_word),
         ('zero_test_execution', zero_test_execution),
         ('wrong_image_digest', wrong_image_digest),
         ('missing_image_rights', missing_image_rights),
         ('wrong_notice', wrong_notice),
         ('private_path', private_path),
         ('committed_upstream_filename', committed_upstream_filename),
         ('tracked_guest_binary', tracked_guest_binary),
         ('tampered_code_files', tampered_code_files),
         ('tampered_code_project', tampered_code_project),
         ('hmm_image_produced', hmm_image_produced)]


def main():
    live_errors = validate(load(RECORD_PATH), load(SPIKE_PATH), load(UPSTREAM_PATH))
    for error in live_errors:
        expect(False, 'live record: ' + error)
    # The live record is one case, so a live-record failure is counted in failed_cases consistently.
    cases = len(CASES) + 1
    failed_cases = 1 if live_errors else 0
    for name, fn in CASES:
        before = len(failures)
        try:
            refused = fn()
        except Exception as error:  # noqa: BLE001
            expect(False, '%s raised %r' % (name, error))
            refused = None
        expect(refused is True, '%s was not refused' % name)
        if len(failures) > before:
            failed_cases += 1
    if failures:
        print('FPU_WORKLOAD_CONTROLS_FAIL cases=%d failed_cases=%d errors=%d'
              % (cases, failed_cases, len(failures)))
        return 1
    print('FPU_WORKLOAD_CONTROLS_PASS cases=%d' % cases)
    return 0


if __name__ == '__main__':
    sys.exit(main())
