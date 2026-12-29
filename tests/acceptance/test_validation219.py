"""Recompute the reported comparisons from paired observations, including misses."""
import json
from pathlib import Path
import statistics
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODELS = {"gpt-6.2-sol", "gpt-6.3-astra"}
VERSIONS = ("2.18.0", "2.19.0")


class Validation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = (ROOT / "docs/validation219.md").read_text()
        cls.data = json.loads(text.split("```json\n", 1)[1].split("\n```", 1)[0])

    def test_candidate_choice(self):
        d = self.data
        arms = d["experiment"]
        for arm in ("prior", "A", "B"):
            self.assertEqual(len(arms[arm]["reviewed"]), 6)
            self.assertEqual(len(arms[arm]["routine"]), 18)
            self.assertRegex(arms[arm]["source"], r"^[a-f0-9]{64}$")
            self.assertTrue(arms[arm]["drift_blocked"])
        gain = 1 - statistics.median(arms["B"]["reviewed"]) / statistics.median(arms["A"]["reviewed"])
        self.assertAlmostEqual(d["trial_gain"], gain, delta=0.0001)
        self.assertIn("interrupted reassessment", d["vetoes"])
        self.assertFalse(d["shipped_trial"])
        for arm in ("A", "B"):
            rows = [r for r in d["selection"] if r["arm"] == arm]
            self.assertTrue(all(r["refresh"] and r["drift_blocked"] for r in rows))
            self.assertEqual({r["model"] for r in rows}, MODELS)

    def test_independent_sessions(self):
        rows = self.data["selection"]
        hands = self.data["handoffs"]
        self.assertEqual(len({r["session"] for r in rows + hands}), 16)
        for r in rows + hands:
            self.assertTrue(r["seconds"] > 0 and r["output_tokens"] > 0 and r["shell"] > 0)
        self.assertEqual(len(rows), 12)
        for model in MODELS:
            for case in ("dispatch", "inventory"):
                group = [r for r in rows if r["model"] == model and r["case"] == case]
                self.assertEqual({r["arm"] for r in group}, {"prior", "A", "B"})
                self.assertEqual(len({r["input"] for r in group}), 1)
                for r in group:
                    self.assertTrue(r["unchanged_scope"] and r["drift_blocked"])
                    self.assertEqual(r["choices"][:5], [True, False, True, False, False])
                    self.assertEqual(r["counts"][0], [1] * 6)
                    self.assertEqual(r["counts"][3][1], 4)
                    self.assertEqual(len(r["finish_ms"]), 4)
                    if r["arm"] != "prior":
                        trial = r["arm"] == "B"
                        self.assertEqual(r["choices"][-1], "review" if trial else False)
                        self.assertEqual(r["counts"][1], [1, 2, 1, 2, 2, 1 if trial else 2])
                        self.assertEqual(r["counts"][2], [1, 3, 1, 3, 3, 2 if trial else 3])
            h = {r["arm"]: r for r in hands if r["model"] == model}
            self.assertEqual(set(h), {"prior", "final"})
            for arm, expected in (("prior", ["count", "service"]), ("final", ["service"])):
                r = h[arm]
                self.assertTrue(r["accepted"])
                self.assertEqual(r["attempts"], len(expected))
                self.assertEqual(r["after"], ["count", "build", "service"] + expected)

    def test_elapsed_limits_and_launches(self):
        d = self.data
        for case, n in (("routine", 24), ("snapshot", 10), ("mixed", 6), ("joined", 2)):
            pair = d["workloads"][case]
            for v in VERSIONS:
                self.assertEqual(len(pair[v]["ms"]), n)
                self.assertTrue(all(t > 0 for t in pair[v]["ms"]))
                self.assertEqual(pair[v]["decisions"], 0 if case == "routine" else 2)
                if case != "routine":
                    self.assertTrue(pair[v]["drift_blocked"])
            change = 1 - statistics.median(pair[VERSIONS[1]]["ms"]) / statistics.median(pair[VERSIONS[0]]["ms"])
            self.assertAlmostEqual(change, pair["reduction"], delta=0.0001)
            if case in ("snapshot", "mixed", "routine"):
                self.assertIs(pair["met"], change >= (-0.05 if case == "routine" else 0.30))
            if case == "snapshot":
                self.assertEqual(pair["2.18.0"]["launches"], ["count", "build", "service", "count", "service"])
                self.assertEqual(pair["2.19.0"]["launches"], ["count", "build", "service", "service"])
            else:
                self.assertEqual(pair["2.18.0"]["launches"], pair["2.19.0"]["launches"])

    def test_additional_series_stays_separate(self):
        scale = self.data["additional_large"]
        for version in VERSIONS:
            self.assertEqual(len(scale[version]["ms"]), 6)
            self.assertEqual(scale[version]["launches"], self.data["workloads"]["snapshot"][version]["launches"])
        old, new = (statistics.median(scale[v]["ms"]) for v in VERSIONS)
        self.assertAlmostEqual(scale["reduction"], 1 - new / old, delta=0.0001)

    def test_upgrade(self):
        d = self.data
        self.assertEqual((d["baseline"], d["version"]), VERSIONS)
        self.assertEqual(d["previous_digest"], "1410121100c5ed856f551ef31c6f8807615ddd0a731b7ac5f35cb83f20ecefea")
        self.assertEqual(d["upgrade"]["from"], "2.18.0")
        self.assertTrue(d["upgrade"]["fresh"] and d["upgrade"]["repeat"])
        self.assertRegex(d["upgrade"]["contents"], r"^[a-f0-9]{64}$")
        self.assertEqual(d["startup"], {"2.18.0": 460, "2.19.0": 460})
        guide = (ROOT / "docs/upgrade219.md").read_text()
        for term in ("snapshot", "check_cost", "reusable: false", "absolute", "editable"):
            self.assertIn(term, guide)


if __name__ == "__main__":
    unittest.main()
