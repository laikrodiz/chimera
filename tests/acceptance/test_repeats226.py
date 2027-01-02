"""The most expensive repeat is a diagnostic, never permission to reuse a pass."""

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))

import test_v2110
from chimera_engine import activity


class RepeatCost(unittest.TestCase):
    def exercise(self):
        g = test_v2110.Executions()
        g.setUp()
        self.addCleanup(g.doCleanups)
        g.setup_check(reviewed=True, reusable=False)
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self.assertIsNone(json.loads(g.cli("status", "T-A", "--stats")).get("repeat"))
        g.witness("from pathlib import Path\nassert 'value=1' in Path('src/a.py').read_text()")
        g.decide("result", who="Bob")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        file = g.report.with_name("activity.json")
        raw = file.read_bytes()
        s = json.loads(g.cli("status", "T-A", "--stats"))
        self.assertEqual(raw, file.read_bytes())
        self.assertEqual(g.calls(), 2)
        attempts = [e for e in s["events"] if e["action"] == "finish"]
        self.assertEqual(len(attempts), 2)
        self.assertTrue(attempts[0]["revision"])
        self.assertEqual(attempts[0]["revision"], attempts[1]["revision"])
        self.assertEqual([e["checks"][0]["reason"] for e in attempts], ["reuse_disabled"] * 2)
        self.assertEqual(sum(r["checks"][0]["attempts"] for r in attempts), 2)
        return s, attempts[-1]["checks"][0]["ms"]

    def test_after_approval(self):
        s, elapsed = self.exercise()
        self.assertEqual(s["repeat"], {"check": "verify-a", "runs": 1, "ms": elapsed, "changed": False})

    def test_only_repeat_work_counts_and_disagreement_is_visible(self):
        def event(*checks, action="finish", rev="ab1234cd", tasks=("T-A", "T-B")):
            return dict(action=action, revision=rev, tasks=tasks, checks=checks)

        def run(name, ms, reason="reuse_disabled", state="passing", attempts=1):
            return dict(name=name, ms=ms, reason=reason, state=state, attempts=attempts)

        first = event(run("expensive", 99999), run("cheap", 2))
        ignore = [
            event(run("expensive", 999), rev="bb1234cd"),
            event(run("expensive", 999), tasks=("T-A",)),
            event(run("expensive", 999), rev=None),
            event(run("expensive", 999), action="check"),
            event(run("expensive", 999, "trial"), run("expensive", 999, "negative_control")),
            event(run("expensive", 999, "inputs_changed"), run("expensive", 999, "environment_changed")),
            event(run("expensive", 999, attempts=0)),
        ]
        self.assertIsNone(activity.costliest_repeat([first, *ignore]))
        rows = [
            first,
            *ignore,
            event(run("cheap", 8), run("expensive", 13), tasks=("T-B", "T-A")),
            event(run("cheap", 7, state="failing")),
        ]
        self.assertEqual(activity.costliest_repeat(rows), dict(check="cheap", ms=15, runs=2, changed=True))
        self.assertIsNone(activity.costliest_repeat([event(run("only", 42, attempts=2))]))


if __name__ == "__main__":
    if sys.argv[1:] == ["--probe"]:
        case = RepeatCost()
        try:
            stats, ms = case.exercise()
            if "repeat" not in stats:
                print("CHIMERA_REGRESSION AC-1")
                raise SystemExit(1)
            case.assertEqual(stats["repeat"], dict(check="verify-a", ms=ms, runs=1, changed=False))
        finally:
            case.doCleanups()
    else:
        unittest.main()
