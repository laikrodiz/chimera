"""Execution telemetry must never grant approval, mutate status, or copy command data."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_v2110  # noqa: E402


class Accounting(unittest.TestCase):
    def setUp(self):
        self.g = test_v2110.Executions()
        self.g.setUp()
        self.addCleanup(self.g.doCleanups)
        self.log = self.g.report.with_name("activity.json")

    def stats(self):
        return json.loads(self.g.cli("status", "T-A", "--stats"))

    def test_attempts_and_reuse_are_not_double_counted(self):
        g = self.g
        g.setup_check(extra="print('DO_NOT_CAPTURE')", parallel_safe=True, also={
            "alias": dict(command=[sys.executable, "-B", "tests/verify-a.py"], covers=["src/**"],
                          parallel_safe=True, reusable=True)})
        g.cli("check", "T-A")
        g.cli("finish", "T-A")
        raw = self.log.read_bytes()
        stats = self.stats()
        self.assertEqual(self.log.read_bytes(), raw)
        self.assertNotIn(b"DO_NOT_CAPTURE", raw)
        self.assertNotIn(str(g.root), str(stats))
        self.assertEqual(g.calls(), 1)
        self.assertEqual(stats["totals"]["attempts"], 1)
        self.assertEqual(stats["totals"]["reused"], 1)
        self.assertFalse(stats["partial"])
        self.assertIn("unchanged", str(stats["events"][-1]["checks"]))
        self.assertIsNone(stats["host"]["tokens"])
        self.assertEqual(stats["events"][-1]["outcome"], "verified")
        self.assertTrue(all(k in stats["events"][-1] for k in ("start", "end", "ms", "revision")))
        g.put("src/a.py", "value=3")
        g.cli("finish", "T-A")
        self.assertEqual(self.stats()["totals"]["attempts"], 2)

    def test_corruption_and_redirection_do_not_change_evidence(self):
        g = self.g
        g.setup_check()
        g.cli("finish", "T-A")
        self.log.write_text("broken")
        self.assertTrue(self.stats()["partial"])
        self.log.unlink()
        self.log.symlink_to(g.log)
        g.put("src/a.py", "value=4")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertTrue(self.stats()["partial"])
        self.assertEqual(g.log.read_text(), "ran\nran\n")
        self.assertTrue(self.log.is_symlink())

    def test_rejection_visible_without_raw_notes(self):
        g = self.g
        g.focus("--review")
        info = g.inspect("plan")
        g.cli("review", "plan", "T-A", "--reject", "--by", "Willow", "--revision", info["revision"],
              stdin=json.dumps({"scope": "DO_NOT_CAPTURE failed the scope check"}))
        stats = self.stats()
        self.assertEqual(stats["totals"]["decisions"], 1)
        self.assertEqual(stats["events"][-1]["outcome"], "rejected")
        self.assertNotIn("DO_NOT_CAPTURE", str(stats))
        self.assertNotIn("DO_NOT_CAPTURE", self.log.read_text())
        g.cli("start", "T-A", ok=False)

    def test_retry_attempts_are_visible(self):
        g = self.g
        g.setup_check(extra="raise SystemExit(1)", retries=1)
        g.cli("finish", "T-A", ok=False)
        stats = self.stats()
        self.assertEqual(stats["totals"]["attempts"], 2)
        self.assertEqual(g.calls(), 2)
        self.assertEqual(stats["events"][-1]["outcome"], "failed")

    def test_bounded_history_marks_truncation_and_cannot_supply_a_pass(self):
        g = self.g
        g.setup_check(reusable=False)
        g.cli("finish", "T-A")
        stats = self.stats()
        self.assertIn("revision", stats["events"][-1])
        self.log.write_bytes(b"[" * 70000)
        self.assertTrue(self.stats()["partial"])
        g.cli("finish", "T-A")
        self.assertLessEqual(self.log.stat().st_size, 65536)
        self.assertTrue(self.stats()["partial"])
        self.assertEqual(g.calls(), 2)

    def test_direct_and_planned_history_stay_separate(self):
        g = self.g
        g.put("deliverables/a.md", "A guide.")
        g.cli("finish")
        self.assertGreater(len(json.loads(g.cli("status", "--stats"))["events"]), 0)
        self.assertFalse(self.stats()["events"])


if __name__ == "__main__":
    unittest.main()
