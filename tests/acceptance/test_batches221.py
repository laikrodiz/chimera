"""One run must name every failure it observed. Real workers, disposable repositories."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "evals/regress.py"
KEPT, SHOWN = 1500, 160  # What a saved check result keeps, and what finish prints of its last line.


class Batches(unittest.TestCase):
    def run_suite(self, modules, *args, ok=False, limit=None, env=None):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td).resolve()
            folder = repo / ("tests/adversarial" if "--adversarial" in args else "tests")
            for path in (folder, repo / "evals"):
                path.mkdir(parents=True)
            shutil.copytree(ROOT / "engine", repo / "engine", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copyfile(ROOT / "chimera.yml", repo / "chimera.yml")
            for name, code in modules.items():
                (folder / f"{name}.py").write_text("import os, time, unittest\nfrom pathlib import Path\n" + code)
            source = RUNNER.read_text()
            if limit:
                self.assertIn("540", source)
                source = source.replace("540", str(limit))
            (repo / "evals/regress.py").write_text(source)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            p = subprocess.run([sys.executable, "-B", "evals/regress.py", *args], cwd=repo, text=True,
                               capture_output=True, timeout=60, env={**os.environ, **(env or {})})
            self.assertEqual(p.returncode == 0, ok, p.stdout + p.stderr)
            self.report = p.stdout  # Live observations go to stderr. A saved check result holds both.
            return p.stdout if ok else p.stderr + p.stdout

    def last(self, out):
        return out.strip().splitlines()[-1]

    def case(self, **bodies):
        return "class T(unittest.TestCase):\n" + "".join(
            f"    def test_{name}(self): {body}\n" for name, body in bodies.items())

    def test_two_removed_instructions_are_both_named_in_one_run(self):
        """2.20 spent a second full run learning the second name."""
        text = "'a guide ' * 20000"
        out = self.run_suite({"test_v181": self.case(plan=f"self.assertIn('sequential', {text})", ok="pass"),
                              "test_v242": self.case(guide=f"self.assertIn('prototype', {text})", ok="pass")}, "--unit")
        expected = {"test_v181.T.test_plan": "sequential", "test_v242.T.test_guide": "prototype"}
        self.assertEqual([name for name in expected if name in self.last(out)[:SHOWN]], list(expected))
        for name, reason in expected.items():
            line = next((x for x in out.splitlines() if x.startswith(name)), "")
            self.assertIn("AssertionError", line)
            self.assertIn(reason, line)
            self.assertIn(name.split(".")[0] + ".py:", line, "say where it failed")
        self.assertNotIn("test_ok", out)
        self.assertNotIn("Traceback", out)
        self.assertLess(len(self.report), KEPT)

    def test_a_failure_never_cancels_queued_batches(self):
        out = self.run_suite({"test_many": self.case(**{f"{i:03}": f"self.fail('n{i}')" for i in range(120)})}, "--unit")
        rows = [x.split()[0] for x in out.splitlines() if x.startswith("test_many.T.test_")]
        self.assertEqual(rows, [f"test_many.T.test_{i:03}" for i in range(120)])
        last = self.last(out)
        self.assertLessEqual(len(last), KEPT, "saved evidence must keep the whole index")
        named = last.count("test_many.T.test_")
        self.assertGreater(named, 30)
        self.assertIn("(120)", last)
        self.assertIn(f"+{120 - named} more", last)

    def test_report_is_the_same_every_time(self):
        code = {"test_b": self.case(z="time.sleep(.3); self.fail('z')", a="self.fail('a')"),
                "test_a": self.case(y="self.fail('y')", b="time.sleep(.2); raise ValueError('b')")}
        reports = []
        for _ in range(2):
            self.run_suite(code, "--unit")
            reports.append(self.report)
        self.assertEqual(*reports)
        names = [f"test_{n}" for n in ("a.T.test_b", "a.T.test_y", "b.T.test_a", "b.T.test_z")]
        self.assertEqual([x.split(" ")[0] for x in reports[0].splitlines()[:4]], names)

    def test_timeout_names_the_running_test_and_keeps_earlier_failures(self):
        batches = 2 * min(8, os.cpu_count() or 1)
        bodies = {f"{i:03}": "pass" for i in range(2 * batches)}
        bodies["000"] = "self.fail('seen before the hang')"  # Same batch as the hang.
        bodies[f"{batches:03}"] = "time.sleep(50)"
        out = self.run_suite({"test_slow": self.case(**bodies)}, "--unit", limit=4)
        self.assertRegex(out, rf"test_slow\.T\.test_{batches:03} .*timed out after 4s")
        self.assertIn("seen before the hang", out)
        for name in ("000", f"{batches:03}"):
            self.assertIn(f"test_slow.T.test_{name}", self.last(out))

    def test_dead_worker_is_incomplete_even_with_exit_zero(self):
        for code in (0, 7):
            with self.subTest(code=code):
                out = self.run_suite({"test_dead": self.case(a=f"os._exit({code})", b="self.fail('other batch')")},
                                     "--unit")
                self.assertRegex(out, rf"test_dead\.T\.test_a .*exit {code}")
                self.assertIn("test_dead.T.test_b", self.last(out))

    def test_every_forbidden_outcome_is_named(self):
        code = self.case(skip="self.skipTest('no browser')", sub="""
        for n in (1, 2):
            with self.subTest(n=n): self.assertEqual(n, 0)""") + """
    @unittest.expectedFailure
    def test_known(self): self.fail()
    @unittest.expectedFailure
    def test_lucky(self): pass
class Setup(unittest.TestCase):
    @classmethod
    def setUpClass(cls): raise OSError('no fixture')
    def test_never(self): pass
"""
        for args in (["--unit"], ["--adversarial"]):
            with self.subTest(args=args):
                out = self.run_suite({"test_x": code}, *args)
                for name, reason in {"T.test_skip": "unexpected skip", "T.test_sub": "subtest AssertionError", "T.test_known": "expected failure",
                                     "T.test_lucky": "unexpected success", "Setup.test_never": "did not run"}.items():
                    self.assertRegex(out, rf"(?m)^test_x\.{name} .*{reason}")
                self.assertRegex(out, r"setUpClass \(test_x\.Setup\) .*OSError at test_x\.py:")

    def test_every_broken_module_is_named(self):
        out = self.run_suite({"test_a": "import missing_one", "test_b": "raise RuntimeError('second')",
                              "test_c": self.case(ok="pass")}, "--unit")
        for name, reason in (("test_a", "ModuleNotFoundError"), ("test_b", "RuntimeError")):
            self.assertRegex(out, rf"(?m)^{name} .*{reason}")
            self.assertIn(name, self.last(out))

    def test_discovery_does_not_repeat_exception_messages(self):
        out = self.run_suite({"test_boom": "raise RuntimeError('first line\\n' + 'probe' + 'value')",
                              "test_load": "def load_tests(*args): raise ValueError('bad\\n' + 'probe' + 'value')"})
        self.assertIn("test_boom", out)
        self.assertNotIn("probevalue", out)
        self.assertNotIn("first line", out)

    def test_duplicate_and_empty_discovery_stay_incomplete(self):
        twice = self.case(once="pass") + "def load_tests(l, tests, p): return unittest.TestSuite([tests, tests])\n"
        self.assertIn("test_d.T.test_once", self.last(self.run_suite({"test_d": twice}, "--unit")))
        self.assertIn("no tests", self.run_suite({"test_e": ""}, "--unit"))

    def test_reasons_hide_paths_and_secrets(self):
        out = self.run_suite({"test_s": self.case(
            path="raise OSError('cannot open ' + str(Path.home() / 'inner/thing.txt'))",
            word="self.fail('password=' + 'hunt' + 'er2 sent')",
            key="self.fail('got ' + 'sk9' * 20)",
            host="self.fail('value ' + 'outer' + '-credential')",
            person="raise ValueError(' '.join(['Ada', 'Example', '555', '0100']))",
            lines="self.fail('first\\n' + 'more\\n' * 5000)")}, "--unit", env={"SAMPLE_API_KEY": "outer-credential"})
        for private in ("Ada Example", "hunter2", "sk9sk9", "outer-credential", "/inner/", tempfile.gettempdir(), str(Path.home())):
            self.assertNotIn(private, out)
        self.assertIn("OSError at test_s.py:", out)
        self.assertNotIn("Traceback", out)
        self.assertLess(len(self.report), 2500)

    @unittest.skipUnless(os.name == "posix", "POSIX process groups")
    def test_timeout_stops_the_child_and_keeps_both_failures(self):
        # A writer outliving a hung worker can make directory removal mask the verdict.
        with tempfile.TemporaryDirectory() as td:
            marker = Path(td) / "heartbeat"
            writer = ("import pathlib, time\np = pathlib.Path(" + repr(str(marker)) + ")\n"
                      "end = time.monotonic() + 10\nwhile time.monotonic() < end:\n"
                      "    p.touch(); time.sleep(.025)")
            out = self.run_suite({"test_w": self.case(
                a=f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', {writer!r}]); time.sleep(50)",
                b="self.fail()")}, "--unit", limit=3)
            for name in ("test_w.T.test_a", "test_w.T.test_b"):
                self.assertIn(name, self.last(out))
            before = marker.stat().st_mtime_ns
            time.sleep(.35)
            self.assertEqual(marker.stat().st_mtime_ns, before, "worker left its child running")

    def test_success_summary_is_unchanged(self):
        code = {"test_ok": self.case(a="print('note', end='')", b="pass")}
        self.assertEqual(self.run_suite(code, "--unit", ok=True).strip(), "2 tests, 2 passed, 0 skipped")
        self.assertRegex(self.run_suite(code, "--adversarial", ok=True), r"\ARan 2 tests in [0-9.]+s\n\nOK\n\Z")


if __name__ == "__main__":
    unittest.main()
