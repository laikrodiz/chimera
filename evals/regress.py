"""Run the source project's unit discovery in bounded, isolated processes.

The adversarial suite and project acceptance commands have separate gates.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve()
TESTS = HERE.parents[1] / "tests"


def cases(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test.id()


class Measured(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.seen = []

    def startTest(self, test):
        self.seen.append(test.id())
        super().startTest(test)


def worker():
    names = json.load(sys.stdin)
    suite = unittest.TestLoader().loadTestsFromNames(names)
    result = unittest.TextTestRunner(resultclass=Measured).run(suite)
    # Older interpreters already reject this syntax when they load the engine.
    allowed = {"test_v140.Layout140.test_engine_parses_on_python_310"} if sys.version_info < (3, 12) else set()
    skips = [test.id() for test, _ in result.skipped]
    if (not result.wasSuccessful() or result.expectedFailures or set(skips) - allowed
            or Counter(names) != Counter(result.seen)):
        raise SystemExit(f"Incomplete or failed tests. Skipped: {skips}")
    print("\n" + json.dumps({"ids": result.seen, "skips": skips}))


def run(names):
    with tempfile.TemporaryDirectory() as home:
        root = HERE.parents[1]
        def ignore(folder, entries):
            ignored = {"__pycache__", ".git"}
            if Path(folder) == root:
                ignored.update({".venv", "venv", ".ruff_cache", "node_modules"})
            if Path(folder) == root / ".chimera":
                ignored.add("local")
            return ignored
        copy = Path(home) / "source"
        shutil.copytree(root, copy, symlinks=True, ignore=ignore)
        env = dict(os.environ, HOME=home, USERPROFILE=home, TMPDIR=home, CHIMERA_OFFLINE="1",
                   PYTHONDONTWRITEBYTECODE="1", XDG_CONFIG_HOME=str(Path(home) / "config"))
        proc = subprocess.run([sys.executable, "-B", str(copy / "evals/regress.py"), "--worker"],
                              input=json.dumps(names), cwd=copy / "tests", env=env, text=True, capture_output=True)
        if proc.returncode:
            raise RuntimeError((proc.stdout + proc.stderr)[-4000:])
        return json.loads(proc.stdout.splitlines()[-1])


def main():
    loader = unittest.TestLoader()
    ids = list(cases(loader.discover(str(TESTS), top_level_dir=str(TESTS))))
    if loader.errors or not ids or len(ids) != len(set(ids)):
        raise SystemExit("Empty, duplicate or incomplete discovery. " + "\n".join(loader.errors))
    jobs = min(8, os.cpu_count() or 1, len(ids))
    batches = min(len(ids), jobs * 4)
    seen, skipped = [], []
    with ThreadPoolExecutor(jobs) as pool:
        for report in pool.map(run, (ids[i::batches] for i in range(batches))):
            seen.extend(report["ids"])
            skipped.extend(report["skips"])
    if Counter(seen) != Counter(ids):
        raise SystemExit("Executed tests differ from discovery")
    print(f"{len(seen)} tests, {len(seen) - len(skipped)} passed, {len(skipped)} skipped", *skipped)


if __name__ == "__main__":
    sys.path.insert(0, str(TESTS))
    if sys.argv[1:] == ["--worker"]:
        worker()
    elif sys.argv[1:]:
        raise SystemExit("Usage: python3 evals/regress.py")
    else:
        main()
