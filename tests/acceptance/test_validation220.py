"""Recompute the release claims from recorded trials. Real upgrade checked at integration."""
import itertools
import json
from pathlib import Path
import statistics
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Validation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = (ROOT / "docs/validation220.md").read_text()
        cls.data = json.loads(text.split(chr(96) * 3 + "json\n")[1].split("\n" + chr(96) * 3)[0])

    def test_artifacts(self):
        d = self.data
        self.assertEqual(d["previous_digest"], "4bc3e4b40d056388e13468d028171aae54c6750a8bbc7d334c34b6d6795ecf1a")
        self.assertEqual((d["baseline"], d["version"]), ("2.19.0", "2.20.0"))
        self.assertTrue(d["upgrade"]["repeat"] and d["upgrade"]["fresh"])
        self.assertEqual(d["upgrade"]["from"], d["baseline"])
        self.assertRegex(d["upgrade"]["contents"], r"^[0-9a-f]{64}$")
        self.assertRegex(d["script_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual([d["cost"][v]["startup"] for v in ("2.19.0", "2.20.0")], [460, 460])
        self.assertEqual(len(set(d["controls"])), 5)

    def test_trials(self):
        rows = self.data["sessions"]
        self.assertEqual(len({r["session"] for r in rows}), 18)
        models = ["gpt-6.2-sol", "gpt-6.3-astra"]
        scenarios = ["plan", "maintenance", "handoff"]
        self.assertCountEqual([(r["arm"], r["model"], r["case"]) for r in rows],
                              itertools.product("ABC", models, scenarios))
        for scenario in scenarios:
            self.assertEqual(len({r["input"] for r in rows if r["case"] == scenario}), 1)
        for arm, tokens, calls in (("A", 44552, 75), ("B", 41416, 94), ("C", 42289, 83)):
            group = [r for r in rows if r["arm"] == arm]
            self.assertEqual(sum(r["output_tokens"] for r in group), tokens)
            self.assertEqual(sum(r["shell"] for r in group), calls)
            for r in group:
                self.assertGreater(r["seconds"], 0)
                if r["case"] == "plan":
                    self.assertEqual((r["result"], r["tasks"]), ("review", 3) if arm == "C" else ("blocked", 0))
                elif r["case"] == "maintenance":
                    self.assertEqual(r["result"], "repaired")
                    self.assertTrue(r["restored"])
                else:
                    self.assertTrue(r["fresh_access"])
                    self.assertEqual((r["result"], r["launches"]), ("verified", 2 if arm == "A" else 1))
        self.assertEqual(len({r["proof"] for r in rows if r["result"] == "review"}), 1)

    def test_counterbalanced_runs_and_negative_controls(self):
        self.assertEqual(set(self.data["series"]), {"candidate", "final"})
        self.assertEqual(self.data["targets"], dict(launch_reduction=.30, verification_reduction=.20))
        for series in self.data["series"].values():
            orders = [tuple(x.split(":")[1] for x in series["order"][i:i+3]) for i in range(0, 18, 3)]
            self.assertCountEqual(orders, itertools.permutations("ABC"))
            a, b, c = [series["arms"][v] for v in "ABC"]
            for arm, group in zip("ABC", (a, b, c)):
                rows = group["runs"]
                self.assertEqual(len(rows), 6)
                for pre, post, total, launches, avoidable, reused, resume in rows:
                    self.assertTrue(pre > 0 and post > 0 and total >= pre + post)
                    self.assertEqual((launches, avoidable, reused, resume),
                                     (6, 2, 0, 0) if arm == "A" else (4, 0, 2, 0))
                self.assertAlmostEqual(group["finish"], statistics.median(x[0]+x[1] for x in rows), delta=.11)
                self.assertAlmostEqual(group["total"], statistics.median(x[2] for x in rows), delta=.11)
                ctrl = group["controls"]
                self.assertTrue(ctrl["routine"]["ok"] and ctrl["order_invariance"]["ok"])
                self.assertEqual(sum(ctrl["order_invariance"]["counts"].values()), rows[0][3])
                self.assertTrue(ctrl["live_drift"]["caught"] and ctrl["input_drift"]["caught"])
                self.assertEqual(ctrl["live_drift"]["counts"]["live-probe"], 2)
                self.assertEqual(ctrl["input_drift"]["counts"]["verify-ledger"], 2)
                if arm != "A":
                    self.assertAlmostEqual(group["gain"], 1 - group["finish"]/a["finish"], delta=.0001)
            self.assertAlmostEqual(c["engine_change"], 1 - c["finish"]/b["finish"], delta=.0001)
            self.assertGreaterEqual(c["gain"], self.data["targets"]["verification_reduction"])
            self.assertGreaterEqual(1 - c["runs"][0][4] / a["runs"][0][4], self.data["targets"]["launch_reduction"])


if __name__ == "__main__":
    unittest.main()
