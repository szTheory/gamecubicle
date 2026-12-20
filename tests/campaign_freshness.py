#!/usr/bin/env python3
"""Real scratch-build positives and stale-product negative controls for both campaigns."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def load_campaign(name):
    path = ROOT / "tools" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def assert_positive(module, names, build_dir):
    build_dir.mkdir()
    result = module.campaign(build_dir, names)
    line = result[0] if isinstance(result, tuple) else result
    prefix, payload_text = line.split(" ", 1)
    if prefix != "SI_MUTANTS_PARTIAL":
        raise AssertionError("partial freshness run returned an unexpected verdict")
    outcomes = json.loads(payload_text)["outcomes"]
    record = json.loads((build_dir / ("si-mutants-record.json" if module.__name__ == "si_mutants"
                                      else "irq-mutants-record.json")).read_text())
    expected_rows = [row for row in module.MUTANTS if row[0] in names]
    if record["mode"] != "cold" or record["inventory"] != [row[0] for row in expected_rows]:
        raise AssertionError("scratch build did not retain the requested ordered cold inventory")
    if set(outcomes) != set(names) | {"unmutated_control"} or outcomes.get("unmutated_control") != "passed":
        raise AssertionError("partial result does not identify every requested mutant")
    for row, detail in zip(expected_rows, record["ordered_results"]):
        name, primary = row[0], row[4]
        if detail["name"] != name or detail["primary"] != primary:
            raise AssertionError("ordered result lost its mutant or primary case")
        if outcomes.get(name) != "detected:" + primary or detail["outcome"] != "detected:" + primary:
            raise AssertionError("fresh scratch rebuild missed the named primary for " + name)
        source = detail["source"]
        if source["before"] != source["restored"] or source["mutated"] == source["before"]:
            raise AssertionError("source mutation/restore digest did not round trip for " + name)
        expected = detail["artifacts"]
        if any(not expected.get(kind) for kind in ("objects", "archives", "executables")):
            raise AssertionError("actual CMake target mapping omitted an artifact class for " + name)
        freshness = detail["freshness"]
        if freshness["absent_before_compile"] != expected:
            raise AssertionError("affected products were not recorded absent before compile for " + name)
        if freshness["present_after_compile"] != expected:
            raise AssertionError("affected products were not recreated after compile for " + name)
        purged = (set(record["control_purged"]) | set(freshness["purged_before_compile"])
                  | set(freshness["purged_after_run"]))
        if not set(expected["objects"] + expected["archives"] + expected["executables"]) <= purged:
            raise AssertionError("purge record omitted an affected target product for " + name)
        if not set(expected["objects"] + expected["archives"] + expected["executables"]) <= set(
                freshness["purged_after_run"]):
            raise AssertionError("cleanup record omitted an affected target product for " + name)
    return record


def assert_stale_rejected(module, row, build_dir):
    build_dir.mkdir()
    original_mutant = module.Campaign.mutant
    stale = {}

    def inject_stale_then_validate(self, candidate, inventories, control_cases):
        if candidate[0] != row[0]:
            return original_mutant(self, candidate, inventories, control_cases)
        name, relative, search, replace, primary, binaries = candidate
        products = self.required_artifacts(relative, binaries)
        self.purge()
        self.require_absent(products)
        source = self.tree / relative
        original = source.read_bytes()
        source_text = original.decode()
        if source_text.count(search) != 1:
            raise AssertionError("stale control replacement was not exact-once")
        mutated = source_text.replace(search, replace).encode()
        source.write_bytes(mutated)
        built = self.compile(binaries)
        if built != "ok":
            raise AssertionError("stale control mutation did not build")
        if self.missing_products(products):
            raise AssertionError("stale control did not create the products it will replay")
        failing, timed, crashed, results, _ = self.run_binaries(binaries, inventories, control_cases)
        stale_outcome = module.classify(primary, failing, timed, crashed)
        if "missing_artifact" in results.values():
            stale_outcome = "missing_artifact"
        if stale_outcome != "detected:" + primary:
            raise AssertionError("replayed stale executable did not yield the same named failure")
        stale.update(outcome=stale_outcome, primary=primary,
                     artifacts=self.product_record(products))
        source.write_bytes(original)
        if module.sha256(source.read_bytes()) != module.sha256(original):
            raise AssertionError("stale control source restore digest mismatch")
        # Suppress this scratch-only purge to replay the real stale products at the production guard.
        self.purge = lambda: []
        return original_mutant(self, candidate, inventories, control_cases)

    module.Campaign.mutant = inject_stale_then_validate
    try:
        try:
            module.campaign(build_dir, [row[0]])
        except module.Fault as error:
            if "stale build products present before mutant compile" not in str(error):
                raise
        else:
            raise AssertionError("campaign credited a stale product instead of rejecting it")
    finally:
        module.Campaign.mutant = original_mutant
    cache_name = "si-mutants-cache.json" if module.__name__ == "si_mutants" else "irq-mutants-cache.json"
    record_name = "si-mutants-record.json" if module.__name__ == "si_mutants" else "irq-mutants-record.json"
    if (build_dir / cache_name).exists() or (build_dir / record_name).exists():
        raise AssertionError("stale rejection wrote campaign evidence or a cache entry")
    if stale.get("outcome") != "detected:" + row[4]:
        raise AssertionError("stale negative control did not retain its named stale outcome")
    return stale


def main():
    task_tmp = Path(os.environ.get("GC_TASK_TMPDIR", tempfile.gettempdir())).resolve()
    task_tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="campaign-freshness-", dir=task_tmp))
    old_tempdir = tempfile.tempdir
    scratch_tmp = work / "tmp"
    scratch_tmp.mkdir()
    tempfile.tempdir = str(scratch_tmp)
    try:
        modules = [load_campaign("si_mutants"), load_campaign("irq_mutants")]
        root_digest = {m.__name__: m.digest_of(m.tree_files(), m.GUARDED_ROOTS) for m in modules}
        positive, stale = {}, {}
        for module in modules:
            if module.__name__ == "si_mutants":
                names = ["latch_point", "ge_vs_gt"]  # header and directly edited C source
                stale_row = module.MUTANTS[0]
            else:
                names = ["ee_gate", "vector_offset"]  # directly edited C source and header
                stale_row = module.MUTANTS[0]
            positive[module.__name__] = assert_positive(module, names, work / (module.__name__ + "-positive"))
            stale[module.__name__] = assert_stale_rejected(module, stale_row,
                                                           work / (module.__name__ + "-stale"))
        for module in modules:
            if module.digest_of(module.tree_files(), module.GUARDED_ROOTS) != root_digest[module.__name__]:
                raise AssertionError("scratch campaign changed guarded checkout files")
        print("CAMPAIGN_FRESHNESS_PASS " + json.dumps({
            "positive": {name: row["inventory"] for name, row in positive.items()},
            "stale_rejected": {name: row["outcome"] for name, row in stale.items()},
            "stale_cache_entries": 0}, sort_keys=True))
    finally:
        tempfile.tempdir = old_tempdir
        shutil.rmtree(work)


if __name__ == "__main__":
    main()
