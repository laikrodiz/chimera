"""Public behavior and real execution counters. Local fixtures only."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_v2110  # noqa: E402


class Stopping(unittest.TestCase):
    def setUp(self):
        self.g = test_v2110.Executions()
        self.g.setUp()
        self.addCleanup(self.g.doCleanups)

    def test_pending_decision_is_not_an_invitation_to_repeat_the_suite(self):
        g = self.g
        g.setup_check(reviewed=True, reusable=False)
        for _ in range(2):
            self.assertIn("review result T-A", g.cli("finish", "T-A", ok=False))
        self.assertIn("review result T-A", g.cli("check", "T-A", ok=False))
        self.assertEqual(g.calls(), 1)
        g.decide("result", who="Bob", approve=False)
        self.assertIn("rejected", g.cli("finish", "T-A", ok=False))
        self.assertIn("rejected", g.cli("check", "T-A", ok=False))
        g.cli("move", "T-A", "delivered", ok=False)
        self.assertEqual(g.calls(), 1)
        g.put("src/a.py", "value=2")
        self.assertIn("review result T-A", g.cli("finish", "T-A", ok=False))
        self.assertEqual(g.calls(), 2)
        g.witness("from pathlib import Path\np=Path('src/a.py')\nassert '2' in p.read_text()")
        g.decide("result", who="Bob")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(g.calls(), 3)  # Mandatory final non-reusable check.

    def test_stop_provisional_replays_but_keep_explicit_refresh_and_drift(self):
        g = self.g
        g.setup_check(reusable=False)
        self.assertIn("Stop verification", g.cli("finish", "T-A"))
        self.assertIn("No preview", g.cli("check", "T-A", ok=False))
        self.assertEqual(g.calls(), 1)
        g.cli("finish", "T-A")
        self.assertEqual(g.calls(), 2)
        g.put("src/a.py", "value=2")
        g.cli("check", "T-A")
        self.assertEqual(g.calls(), 3)

    def test_two_identical_failures_require_reassessment_or_changed_inputs(self):
        g = self.g
        g.setup_check(extra="assert '2' in Path('src/a.py').read_text()")
        g.cli("check", "T-A", ok=False)
        second = g.cli("finish", "T-A", ok=False)
        self.assertIn("root cause", second.lower())
        for command in ("check", "finish"):
            self.assertIn("reassess", g.cli(command, "T-A", ok=False))
        self.assertEqual(g.calls(), 2)
        g.cli("finish", "T-A", "--reassess", "Reproduce with a controlled diagnostic", ok=False)
        self.assertEqual(g.calls(), 3)
        g.put("src/a.py", "value=2")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(g.calls(), 4)

    def test_environment_drift_reopens_a_pending_result(self):
        g = self.g
        g.set_probe()
        g.setup_check(reviewed=True)
        g.cli("finish", "T-A", ok=False)
        g.version.write_text("changed")
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.calls(), 2)
        self.assertEqual(g.check()["execution"]["reason"], "environment_changed")


if __name__ == "__main__":
    unittest.main()
