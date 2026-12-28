"""Run one source suite. Discovery and execution each get private, offline copies."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]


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


def worker(folder, names):
    tests = str(ROOT / folder)
    sys.path.insert(0, tests)
    if names is None:
        loader = unittest.TestLoader()
        ids = list(cases(loader.discover(tests, top_level_dir=tests)))
        if loader.errors or not ids or len(ids) != len(set(ids)):
            raise SystemExit("Empty, duplicate or incomplete discovery. " + "\n".join(loader.errors))
        return ids
    suite = unittest.TestLoader().loadTestsFromNames(names)
    result = unittest.TextTestRunner(resultclass=Measured).run(suite)
    # Older interpreters already reject this syntax when they load the engine.
    allowed = {"test_v140.Layout140.test_engine_parses_on_python_310"} if (
        folder == "tests" and sys.version_info < (3, 12)) else set()
    skips = [test.id() for test, _ in result.skipped]
    if (not result.wasSuccessful() or result.expectedFailures or set(skips) - allowed
            or Counter(names) != Counter(result.seen)):
        # Keep the first failing ID visible even when the CLI trims a long traceback.
        bad = [t.id() for t, _ in result.failures + result.errors + result.expectedFailures]
        bad.extend(t.id() for t in result.unexpectedSuccesses)
        bad.extend(sorted(set(skips) - allowed))
        raise SystemExit("Incomplete or failed tests: " + (bad[0] if bad else "execution count mismatch"))
    return {"ids": result.seen, "skips": skips}


def main(adversarial, snapshot):
    sys.path.insert(0, str(ROOT / "engine"))
    from chimera_engine import local_work, rolling
    from chimera_engine.records import Project

    started = time.monotonic()
    folder = "tests/adversarial" if adversarial else "tests"
    # Use the gate's file selection, never an ambient copy of ignored inputs.
    # Administrative task status may change between a run and its reuse.
    files = {p: h for p, h in local_work.working_files(Project(ROOT)).items()
             if not p.startswith(("knowledge/", "tasks/"))}
    rolling.copy_inputs(ROOT, files, snapshot)
    if any(local_work._hash_path(snapshot, p) != h for p, h in files.items()):
        raise SystemExit("Source changed during test isolation")

    def run(names):
        with tempfile.TemporaryDirectory() as home:
            copy = Path(home).resolve() / "source"
            rolling.copy_inputs(snapshot, files, copy)
            env = dict(PATH=os.environ["PATH"], HOME=home, USERPROFILE=home, TMPDIR=home,
                       CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
                       GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(Path(home) / ".gitconfig"),
                       XDG_CONFIG_HOME=str(Path(home) / "config"))
            proc = subprocess.run([sys.executable, "-I", "-B", str(copy / "evals/regress.py"), "--worker"],
                                  input=json.dumps([folder, names]), cwd=copy / folder,
                                  env=env, text=True, capture_output=True, timeout=220 if adversarial else 540)
            if proc.returncode:
                raise RuntimeError((proc.stdout + proc.stderr)[-4000:])
            return json.loads(proc.stdout.splitlines()[-1])

    ids = run(None)
    jobs = min(2 if adversarial else 8, os.cpu_count() or 1, len(ids))
    batches = min(len(ids), jobs * 2)
    seen, skipped = [], []
    with ThreadPoolExecutor(jobs) as pool:
        for report in pool.map(run, (ids[i::batches] for i in range(batches))):
            seen.extend(report["ids"])
            skipped.extend(report["skips"])
    if Counter(seen) != Counter(ids):
        raise SystemExit("Executed tests differ from discovery")
    if adversarial:
        if skipped:
            raise SystemExit(f"Skipped adversarial tests: {skipped}")
        print(f"Ran {len(seen)} tests in {time.monotonic() - started:.3f}s\n\nOK")
    else:
        print(f"{len(seen)} tests, {len(seen) - len(skipped)} passed, {len(skipped)} skipped", *skipped)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        print("\n" + json.dumps(worker(*json.load(sys.stdin))))
    elif sys.argv[1:] in ([], ["--unit"], ["--adversarial"]):
        with tempfile.TemporaryDirectory() as temp:
            main("--adversarial" in sys.argv, Path(temp).resolve() / "source")
    else:
        raise SystemExit("Usage: python3 evals/regress.py [--unit | --adversarial]")
