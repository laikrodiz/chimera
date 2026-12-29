"""Run one source suite. Discovery and execution each get private, offline copies."""
import builtins
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import unittest

ROOT = Path(__file__).resolve().parents[1]


def cases(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test.id()


def located(kind, frames):
    """Tracked source says what was tested. Exception text can hold private runtime values."""
    frames = [f for f in frames if Path(f.filename).name.startswith("test_")]
    if not frames:
        return kind
    first, last = frames[0], frames[-1]
    inner = f" via {Path(last.filename).name}:{last.lineno}" if last is not first else ""
    return f"{kind} at {Path(first.filename).name}:{first.lineno}{inner} {' '.join((first.line or '').split())[:120]}"


class Measured(unittest.TextTestResult):
    """Record each observation at once, so a timeout or crash cannot lose it."""
    note, allowed, found = None, (), False

    def problem(self, test, why, err=None):
        case = getattr(test, "test_case", test)  # A subtest belongs to a test that can be run by name.
        if err:
            why += located(err[0].__name__, traceback.extract_tb(err[2]))
        Measured.found = True
        self.note("problem", case.id(), why)

    def startTest(self, test):
        self.note("start", test.id())
        super().startTest(test)

    def addError(self, test, err):
        super().addError(test, err)
        self.problem(test, "", err)

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.problem(test, "", err)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err:
            self.problem(test, "subtest ", err)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        if test.id() in self.allowed:
            self.note("skip", test.id())
        else:
            self.problem(test, "unexpected skip")

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.problem(test, "expected failure is not a pass")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.problem(test, "unexpected success")


def worker(folder, names, journal):
    tests = str(ROOT / folder)
    sys.path.insert(0, tests)
    with open(journal, "a", encoding="utf-8") as stream:
        def note(*event):
            print(json.dumps(event), file=stream, flush=True)

        if names is None:
            loader = unittest.TestLoader()
            ids = list(cases(loader.discover(tests, top_level_dir=tests)))
            for error in loader.errors:
                lines = error.strip().splitlines()
                # Loader tracebacks are text. Never repeat a line from a runtime exception.
                kind = "import failed"
                for line in lines[1:]:
                    cls = vars(builtins).get(line.partition(":")[0])
                    if isinstance(cls, type) and issubclass(cls, BaseException):
                        kind += " with " + cls.__name__
                        break
                name = lines[0].removeprefix("Failed to import test module: ")
                note("problem", name if all(n.isidentifier() for n in name.split(".")) else "discovery", kind)
            if not loader.errors:
                for name, count in Counter(ids).items():
                    note("start", name)
                    if count > 1:
                        note("problem", name, f"discovered {count} times")
                if not ids:
                    note("problem", "discovery", "found no tests")
        else:
            Measured.note = staticmethod(note)
            # Older interpreters already reject this syntax when they load the engine.
            Measured.allowed = {"test_v140.Layout140.test_engine_parses_on_python_310"} if (
                folder == "tests" and sys.version_info < (3, 12)) else set()
            result = unittest.TextTestRunner(resultclass=Measured).run(unittest.TestLoader().loadTestsFromNames(names))
            if not result.wasSuccessful() and not Measured.found:
                note("problem", names[0], "batch was not successful")
        note("done")


def report(problems):
    """Every name with its reasons, then an index that survives a trimmed tail."""
    found = {}
    for name, why in problems:
        found.setdefault(name, set()).add(why)
    for name in sorted(found):
        why = sorted(found[name])
        print(f"{name} · " + "; ".join(why[:3]) + (f"; +{len(why) - 3} more" if len(why) > 3 else ""))
    index, names = f"Incomplete or failed tests ({len(found)}): ", sorted(found)
    while names and len(index) + len(names[0]) < 1400:
        index += names.pop(0) + (", " if names else "")
    print(index + (f"+{len(names)} more" if names else ""))
    raise SystemExit(1)


def worker_input():
    # Keep the parent end of the pipe open until this worker exits. A killed
    # runner cannot clean up its workers, so EOF terminates our private group.
    data = json.loads(sys.stdin.buffer.readline())
    if os.name == "posix" and os.getsid(0) == os.getpid():
        fd = os.dup(0)
        with open(os.devnull) as empty:
            os.dup2(empty.fileno(), 0)

        def stop_if_orphaned():
            if not os.read(fd, 1):
                os.killpg(0, signal.SIGKILL)

        threading.Thread(target=stop_if_orphaned, daemon=True).start()
    return data


def execute(copy, folder, env, payload, limit):
    cmd = [sys.executable, "-I", "-B", str(copy / "evals/regress.py"), "--worker"]
    with subprocess.Popen(cmd, cwd=copy / folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, start_new_session=(os.name == "posix")) as proc:
        try:
            proc.stdin.write(json.dumps(payload).encode() + b"\n")
            proc.stdin.flush()
            return proc.wait(timeout=limit)
        finally:
            # Stop descendants even if the worker has already exited.
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            elif proc.poll() is None:
                proc.kill()


def main(adversarial, snapshot):
    sys.path.insert(0, str(ROOT / "engine"))
    from chimera_engine import local_work, rolling
    from chimera_engine.records import Project

    started = time.monotonic()
    folder = "tests/adversarial" if adversarial else "tests"
    limit = 220 if adversarial else 540
    # Use the gate's file selection, never an ambient copy of ignored inputs.
    # Administrative task status may change between a run and its reuse.
    files = {p: h for p, h in local_work.working_files(Project(ROOT)).items()
             if not p.startswith(("knowledge/", "tasks/"))}
    rolling.copy_inputs(ROOT, files, snapshot)
    if any(local_work._hash_path(snapshot, p) != h for p, h in files.items()):
        raise SystemExit("Source changed during test isolation")

    def run(names):
        """Return tests started, permitted skips and problems. Never let one batch hide another."""
        # A process left by a killed test must not turn cleanup into the only reported failure.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            home, journal = Path(temp).resolve() / "home", Path(temp).resolve() / "journal"
            copy = home / "source"
            stopped = ""
            try:
                rolling.copy_inputs(snapshot, files, copy)
                env = dict(PATH=os.environ["PATH"], HOME=str(home), USERPROFILE=str(home), TMPDIR=str(home),
                           CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
                           GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(home / ".gitconfig"),
                           XDG_CONFIG_HOME=str(home / "config"))
                code = execute(copy, folder, env, [folder, names, str(journal)], limit)
                if code:
                    stopped = f"worker stopped with exit {code}"
            except subprocess.TimeoutExpired:
                stopped = f"batch timed out after {limit}s"
            except Exception as exc:
                stopped = f"batch could not run: {type(exc).__name__}"
            events = []
            for line in journal.read_text(encoding="utf-8", errors="replace").splitlines() if journal.exists() else ():
                try:
                    events.append(json.loads(line))
                except ValueError:
                    break  # Killed while writing.
        seen = [e[1] for e in events if e[0] == "start"]
        problems = [tuple(e[1:]) for e in events if e[0] == "problem"]
        if not stopped and (not events or events[-1] != ["done"]):
            stopped = "worker stopped early with exit 0"
        elif names and not stopped and Counter(seen) != Counter(names):  # Exact per worker, so batches cannot offset.
            absent = sorted((Counter(names) - Counter(seen)).elements())
            problems.append((absent[0], f"{len(absent)} test(s) did not run, starting with this one") if absent
                            else (names[0], "batch ran a test that was not assigned, or ran one twice"))
        if stopped:
            problems.append((seen[-1] if seen and names else names[0] if names else "discovery", stopped))
        for name, why in problems:  # Live, in case the whole run is stopped.
            print(f"observed {name} · {why}", file=sys.stderr, flush=True)
        return seen, [e[1] for e in events if e[0] == "skip"], problems

    ids, _, problems = run(None)
    if problems:
        report(problems)
    jobs = min(2 if adversarial else 8, os.cpu_count() or 1, len(ids))
    batches = min(len(ids), jobs * 2)
    seen, skipped = Counter(), []
    with ThreadPoolExecutor(jobs) as pool:
        for started_ids, skips, found in pool.map(run, (ids[i::batches] for i in range(batches))):
            seen.update(started_ids)
            skipped.extend(skips)
            problems.extend(found)
    if problems or seen != Counter(ids):
        report(problems or [("batches", "executed tests differ from discovery")])
    total = sum(seen.values())
    if adversarial:
        print(f"Ran {total} tests in {time.monotonic() - started:.3f}s\n\nOK")
    else:
        print(f"{total} tests, {total - len(skipped)} passed, {len(skipped)} skipped", *skipped)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker(*worker_input())
    elif sys.argv[1:] in ([], ["--unit"], ["--adversarial"]):
        with tempfile.TemporaryDirectory() as temp:
            main("--adversarial" in sys.argv, Path(temp).resolve() / "source")
    else:
        raise SystemExit("Usage: python3 evals/regress.py [--unit | --adversarial]")
