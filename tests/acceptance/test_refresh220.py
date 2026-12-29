"""An interrupted refresh must suspend an earlier claim. Real processes, isolated fixture, no deployment."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import unittest

TESTS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TESTS), str(TESTS.parent / "engine")]
import test_v2110  # noqa: E402


@unittest.skipUnless(os.name == "posix", "uses process signals")
class InterruptedRefresh(unittest.TestCase):
    def setUp(self):
        self.g = test_v2110.Executions()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()
        self.side = self.g.root.with_name(self.g.root.name + "-side")  # Never a project input.
        self.side.mkdir()
        self.addCleanup(self.clean)
        self.receipt = self.g.root / ".chimera/local/work/T-A/request.json"

    def clean(self):
        for path in self.side.glob("*.pid"):
            self.stop(path)
        for path in self.side.iterdir():
            path.unlink()
        self.side.rmdir()

    def stop(self, path):
        """Checks have their own session, so killing the engine leaves them running."""
        try:
            os.killpg(int(path.read_text()), signal.SIGKILL)
        except (ProcessLookupError, ValueError, PermissionError):
            pass
        path.unlink(missing_ok=True)

    def check(self, name, reusable, **spec):
        """Count launches. Fail or hang only while the matching flag exists outside the project."""
        self.g.put(f"tests/{name}.py", "import os, time\nfrom pathlib import Path\n"
                   f"side = Path({str(self.side)!r})\n"
                   f"with open(side / '{name}.n', 'a') as f: f.write('x')\n"
                   f"if (side / '{name}.drift').exists(): Path('src/a.py').write_text('value=9')\n"
                   f"if (side / '{name}.fail').exists(): raise SystemExit(1)\n"
                   f"if (side / '{name}.hang').exists():\n"
                   f"    (side / 'tmp').write_text(str(os.getpid())); (side / 'tmp').rename(side / '{name}.pid')\n"
                   "    time.sleep(60)\n")
        return dict(command=[sys.executable, "-B", f"tests/{name}.py"], covers=["src/**"], reusable=reusable, **spec)

    def n(self, name):
        path = self.side / (name + ".n")
        return len(path.read_text()) if path.exists() else 0

    def flag(self, name, on=True):
        (self.side / name).touch() if on else (self.side / name).unlink()

    def verified(self, checks, *, review=False):
        """A verified request with one task. The first check is its criterion, the rest are project checks."""
        g = self.g
        g.software()
        specs = {name: self.check(name, reusable) for name, reusable in checks}
        first, *rest = specs
        g.change("chimera.yml", checks=specs, always=rest)
        g.change("knowledge/T-A.md", delivery={"ref": "sample"}, acceptance=[g.criterion(check=first)])
        g.cli("plan", "feature", "T-A", *(["--review"] if review else []), stdin="Count entries.")
        if review:
            g.decide("plan")
        g.cli("start", "T-A")
        g.put("src/a.py", "value=1")
        if review:
            g.cli("finish", "T-A", ok=False)
            self.approve("Bob")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertTrue(self.receipt.is_file())

    def approve(self, who):
        info = self.g.inspect("result")
        self.g.cli("witness", "T-A", "--by", who, "--revision", info["revision"],
                   stdin="from pathlib import Path\nassert 'value' in Path('src/a.py').read_text()")
        self.g.decide("result", who=who, info=info)

    def interrupt(self, name, sig=signal.SIGKILL):
        """Kill the engine only after the named check has really started."""
        self.flag(name + ".hang")
        pid = self.side / (name + ".pid")
        p = subprocess.Popen([sys.executable, str(self.g.tool), "finish", "T-A"], cwd=self.g.root,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             # A background shell can pass on an ignored Ctrl-C.
                             preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
        end = time.monotonic() + 30
        while not pid.exists():
            if p.poll() is not None or time.monotonic() > end:
                p.kill()
                self.fail("check never started: " + p.communicate()[0])
            time.sleep(.02)
        p.send_signal(sig)
        out = p.communicate(timeout=30)[0]
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.stop(pid)
        self.flag(name + ".hang", False)

    def refused(self):
        """No positive claim anywhere, and no state change from asking."""
        out = self.g.cli("move", "T-A", "delivered", ok=False)
        self.assertNotIn("Traceback", out)
        self.assertIn("finish", out, "name the recovery command")
        self.assertNotIn("REQUEST VERIFIED", self.g.cli("status", "T-A", "--handoff"))

    def recovers(self):
        self.assertIn("REQUEST VERIFIED", self.g.cli("finish", "T-A"))
        self.g.cli("move", "T-A", "delivered")

    # Controls. These must pass before and after the fix.

    def test_control_completed_refresh_and_reads_keep_the_claim(self):
        self.verified([("live", False)])
        self.assertIn("REQUEST VERIFIED", self.g.cli("finish", "T-A"))
        before = self.receipt.read_bytes()
        self.g.cli("status", "T-A", "--handoff")
        self.g.cli("status", "T-A", "--stats")
        self.assertEqual(self.receipt.read_bytes(), before)
        self.assertEqual(self.n("live"), 2)
        self.g.cli("move", "T-A", "delivered")

    def test_control_failed_refresh_that_finishes_is_refused(self):
        self.verified([("live", False)])
        self.flag("live.fail")
        self.g.cli("finish", "T-A", ok=False)
        self.g.cli("move", "T-A", "delivered", ok=False)

    def test_control_completed_failure_needs_a_new_result_review(self):
        """The same failure without a crash already voids the approval."""
        self.verified([("first", False), ("second", False)], review=True)
        self.flag("first.fail")
        self.g.cli("finish", "T-A", ok=False)
        self.flag("first.fail", False)
        self.assertIn("review result", self.g.cli("finish", "T-A", ok=False))
        self.approve("Bob")
        self.recovers()

    # Interrupted with the tree unchanged

    def test_killed_refresh_is_not_deliverable(self):
        self.verified([("live", False)])
        self.interrupt("live")
        self.refused()

    def test_ctrl_c_is_not_deliverable(self):
        self.verified([("live", False)])
        self.interrupt("live", signal.SIGINT)
        self.refused()

    def test_termination_is_not_deliverable(self):
        self.verified([("live", False)])
        self.interrupt("live", signal.SIGTERM)
        self.refused()

    def test_retry_runs_again_then_restores_the_claim(self):
        self.verified([("live", False)])
        self.interrupt("live")
        self.recovers()
        self.assertEqual(self.n("live"), 3)

    def test_clean_retry_keeps_the_independent_review(self):
        """Nothing failed or changed, so a full fresh pass is enough."""
        self.verified([("live", False)], review=True)
        self.interrupt("live")
        self.refused()
        self.recovers()

    def test_edit_and_revert_after_the_crash_cannot_restore_the_claim(self):
        self.verified([("live", False)])
        self.g.put("src/a.py", "value=2")
        self.interrupt("live")
        self.g.put("src/a.py", "value=1")
        self.refused()

    # Reusable results

    def test_retry_does_not_reuse_a_pass_from_before_the_crash(self):
        self.verified([("live", False), ("pure", True)])
        self.assertEqual(self.n("pure"), 1)
        self.interrupt("live")
        self.recovers()
        self.assertEqual(self.n("pure"), 2, "an older pass hid the interrupted batch")

    def test_killed_reusable_check_then_revert_runs_again(self):
        self.verified([("pure", True)])
        self.g.put("src/a.py", "value=2")
        self.interrupt("pure")
        self.g.put("src/a.py", "value=1")
        self.refused()
        self.recovers()
        self.assertEqual(self.n("pure"), 3)

    # A known failure before the interruption

    def failed_then_killed(self, **options):
        self.verified([("first", False), ("second", False)], **options)
        self.flag("first.fail")
        self.interrupt("second")
        self.assertEqual((self.n("first"), self.n("second")),
                         (3, 3) if options.get("review") else (2, 2))
        self.flag("first.fail", False)
        self.refused()

    def test_failure_before_the_kill_is_disclosed_after_a_clean_retry(self):
        """Report it as 2.19 reports a completed failure that later passes."""
        self.failed_then_killed()
        self.assertIn("passed after failing", self.g.cli("finish", "T-A"))
        report = json.loads(self.receipt.with_name("finish.json").read_text())
        self.assertEqual(report.get("unstable"), ["first"])

    def test_failure_before_the_kill_needs_a_new_result_review(self):
        self.failed_then_killed(review=True)
        self.assertIn("review result", self.g.cli("finish", "T-A", ok=False))
        self.g.cli("move", "T-A", "delivered", ok=False)
        self.approve("Bob")
        self.assertIn("REQUEST VERIFIED", self.g.cli("finish", "T-A"))
        self.flag("first.fail")
        self.interrupt("second")
        self.flag("first.fail", False)
        self.assertIn("review result", self.g.cli("finish", "T-A", ok=False))
        self.approve("Bob")
        self.recovers()

    def test_drift_during_recovery_cannot_clear_a_failure(self):
        self.failed_then_killed(review=True)
        self.flag("second.drift")
        self.g.cli("finish", "T-A", ok=False)
        self.flag("second.drift", False)
        self.g.put("src/a.py", "value=1")
        self.assertIn("review result", self.g.cli("finish", "T-A", ok=False))

    def test_corrupt_interruption_requires_new_evidence(self):
        self.verified([("live", False), ("pure", True)], review=True)
        self.interrupt("live")
        self.receipt.with_name("incomplete.json").write_text('{"failed":null}')
        self.refused()
        self.assertIn("finish", self.g.cli("check", "T-A", ok=False))
        self.assertIn("review result", self.g.cli("finish", "T-A", ok=False))
        self.assertEqual(self.n("pure"), 2)
        self.approve("Bob")
        self.recovers()


def regression():
    """Only delivery of the previously verified bytes after a killed refresh is this defect."""
    case = InterruptedRefresh()
    case.setUp()
    try:
        case.verified([("live", False)])
        case.interrupt("live")
        proc = subprocess.run([sys.executable, case.g.tool, "move", "T-A", "delivered"],
                              cwd=case.g.root, text=True, capture_output=True, timeout=30)
        if proc.returncode == 0:
            from chimera_engine.records import Project
            case.assertEqual(Project(case.g.root).task("T-A").status, "delivered")
            print("CHIMERA_REGRESSION AC-1")
            raise SystemExit(1)
        case.assertIn("finish", proc.stdout + proc.stderr)
        case.recovers()
    finally:
        case.doCleanups()


if __name__ == "__main__":
    if sys.argv[1:] == ["--regression"]:
        regression()
    else:
        unittest.main()
