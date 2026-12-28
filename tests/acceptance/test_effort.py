"""Timing is a progress hint, never permission to reuse, skip or stop a check."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v2110  # noqa: E402


class Effort(unittest.TestCase):
    def setUp(self):
        self.g = test_v2110.Executions()
        self.g.setUp()
        self.addCleanup(self.g.doCleanups)

    def finish(self, *args, ok=True):
        # Speed up progress output without changing the project's timeout or check.
        code = ("import sys; sys.path.insert(0,'.chimera'); from chimera_engine import cli,verify;"
                "verify.HEARTBEAT_SECONDS=.03; sys.exit(cli.main())")
        p = subprocess.run([sys.executable, "-B", "-c", code, "finish", *args],
                           cwd=self.g.root, text=True, capture_output=True, timeout=15)
        self.assertEqual(p.returncode == 0, ok, p.stdout + p.stderr)
        self.assertNotIn("previous pass", p.stdout)
        self.assertNotIn("Traceback", p.stderr)
        return p.stderr

    def test_serial_and_parallel_do_the_work_once_per_required_run(self):
        g = self.g
        g.setup_check(reusable=False, extra="import time; time.sleep(.16)\n", also={
            "lint": dict(command=[sys.executable, "-c", "import time; time.sleep(.14)"],
                         parallel_safe=True, reusable=False, timeout=20)})
        self.assertNotIn("previous pass", self.finish("T-A"))
        first = json.loads(g.report.read_text())
        text = self.finish("T-A")
        for label, key in (("verify-a", "verify-a"), ("lint", "always/lint")):
            seconds = first["checks"][key]["attempts"][0]["seconds"]
            self.assertIn(f"{label} ", text)
            self.assertIn(f"(previous pass {seconds:g}s, timeout", text)
        self.assertEqual(g.calls(), 2)
        self.assertEqual(g.check()["execution"]["reason"], "reuse_disabled")
        g.put("src/a.py", "value=2")
        self.assertNotIn("previous pass", self.finish("T-A"))
        self.assertEqual(g.calls(), 3)

    def test_matching_history_never_changes_a_failure_or_grants_reuse(self):
        g = self.g
        # The external counter changes the outcome. Every invocation must execute.
        g.setup_check(reusable=False, extra=f"""
import time
time.sleep(.12)
assert len(Path({str(g.log)!r}).read_text().splitlines()) != 2
""")
        self.finish("T-A")
        self.assertIn("previous pass", self.finish("T-A", ok=False))
        self.assertEqual(g.check()["state"], "failing")
        self.assertNotIn("previous pass", self.finish("T-A"))
        self.assertIn("verify-a", json.loads(g.report.read_text())["unstable"])
        self.assertNotIn("previous pass", self.finish("T-A"))
        self.assertEqual(g.calls(), 4)

    def test_external_environment_is_not_measured_for_nonreusable_checks(self):
        g = self.g
        g.setup_check(reusable=False, env=["REPORT_REGION"], extra="import time; time.sleep(.15)\n")
        for _ in range(2):
            self.assertNotIn("previous pass", self.finish("T-A"))
        self.assertEqual(g.calls(), 2)

    def test_bad_history_is_silent_and_does_not_change_the_current_check(self):
        g = self.g
        g.setup_check(reusable=False, extra="import time; time.sleep(.12)\n")
        self.finish("T-A")
        for kind in ("environment", "retry", "negative", "shared", "skipped", "flaky", "zero", "unknown"):
            old = json.loads(g.report.read_text())
            check = old["checks"]["verify-a"]
            if kind == "environment":
                old["environment"]["python"] = "other"
            elif kind == "retry":
                check["attempts"] *= 2
            elif kind in ("shared", "skipped"):
                check["execution"] = {"reason": "shared" if kind == "shared" else "unchanged"}
            elif kind == "flaky":
                check["state"] = "flaky"
            else:
                check["attempts"][0]["seconds"] = {"negative": -1, "zero": 0, "unknown": "n/a"}[kind]
            g.report.write_text(json.dumps(old))
            with self.subTest(kind=kind):
                self.assertNotIn("previous pass", self.finish("T-A"))
                self.assertEqual(g.check()["state"], "passing")
        self.assertEqual(g.calls(), 9)

    def test_direct_check_requires_matching_command_and_obeys_timeout(self):
        g = self.g
        check = {"command": [sys.executable, "-c", "import time; time.sleep(.14)"],
                 "timeout": 10, "reusable": False}
        g.change("chimera.yml", checks={"run": check}, always=["run"])
        self.assertNotIn("previous pass", self.finish())
        self.assertIn("previous pass", self.finish())
        check["command"][-1] = "import time; time.sleep(3)"
        check["timeout"] = 1
        g.change("chimera.yml", checks={"run": check}, always=["run"])
        err = self.finish(ok=False)
        self.assertIn("timeout 1s", err)
        self.assertNotIn("previous pass", err)
        report = json.loads((g.report.parent.parent / "_direct/finish.json").read_text())
        self.assertEqual(report["checks"]["always/run"]["state"], "invalid")


if __name__ == "__main__":
    unittest.main()
