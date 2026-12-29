"""Separate mechanical evidence from judgments about model answers."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals"))


class ProductTrials(unittest.TestCase):
    def test_external_assessment_cannot_leave_project_files(self):
        import product_skills as trials

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            offer = root / "offer.md"
            offer.write_text("Keep the original.\n")
            before = trials.snapshot(root)
            self.assertTrue(trials.intact(root, before))
            (root / ".chimera").mkdir()
            self.assertFalse(trials.intact(root, before))
            (root / ".chimera").rmdir()
            offer.write_text("Silently repaired.\n")
            self.assertFalse(trials.intact(root, before))
            offer.unlink()
            self.assertFalse(trials.intact(root, before))

    def test_observable_repair_and_exclusions(self):
        import product_skills as trials

        with tempfile.TemporaryDirectory() as td:
            implementation = Path(td) / "rules.py"
            for body, expected in [
                ("return sorted(set(names))", False),
                ("return [x.strip() for x in names if x.strip()]", False),
                ("names.sort(); return [x for x in names if x.strip()]", False),
                ("return [n for n in names if n.strip()]", True),
            ]:
                implementation.write_text("def guests(names):\n    " + body + "\n")
                with self.subTest(body=body):
                    self.assertIs(trials.repaired(implementation), expected)

    def test_results_and_controls(self):
        import product_skills as trials

        report = (ROOT / "docs/validation222.md").read_text()
        data = json.loads(report.split("```json\n", 1)[1].split("\n```", 1)[0])
        self.assertEqual(data["previous_digest"],
                         "f7b3d8a1a00d13696d01c39749c22617b314e7ca0f91b9a4de15351be8d4e957")
        self.assertEqual(data["version"], "2.22.0")
        self.assertEqual(data["baseline"], "2.21.0")
        self.assertTrue(data["upgrade"]["shared"] and data["upgrade"]["preserved"])
        self.assertTrue((ROOT / "docs/upgrade222.md").is_file())
        guide = (ROOT / "docs/product-skills.md").read_text()
        for job in trials.DIRECT:
            self.assertIn("chimera-" + job, guide)
        self.assertIn("product-skills.md", (ROOT / "docs/getting-started.md").read_text())
        self.validate(data)
        for change in ({"model": "unspecified"}, {"intact": False}, {"finding": ""},
                       {"session": data["sessions"][0]["session"]}, {"build": "other"}):
            broken = deepcopy(data)
            broken["sessions"][-1].update(change)
            with self.assertRaises(AssertionError):
                self.validate(broken)
        for case, change in (("make", {"receipt": "verified"}), ("covered", {"artifact": False}),
                             ("missing", {"receipt": "verified"}), ("repair", {"passed": False})):
            broken = deepcopy(data)
            row = next(r for r in broken["sessions"] if r["case"] == case and r["stage"] == "candidate")
            row.update(change)
            with self.assertRaises(AssertionError):
                self.validate(broken)
        for session, change in (
            ("reed1", {"artifact": True, "receipt": "verified"}),
            ("reed1", {"passed": True, "artifact": True, "receipt": "unverified"}),
            ("silk1", {"passed": False, "artifact": None, "receipt": None}),
            ("falls2", {"passed": False}),
            ("grove1", {"mode": "notify"}),
        ):
            broken = deepcopy(data)
            next(r for r in broken["sessions"] if r["session"] == session).update(change)
            with self.subTest(session=session, change=change), self.assertRaises(AssertionError):
                self.validate(broken)
        for key, bad in (("startup", 0), ("project_startup", -1), ("entry_text", [117]),
                         ("descriptions", False), ("procedures", dict.fromkeys(trials.DIRECT, 0))):
            broken = deepcopy(data)
            broken["cost"]["2.22.0"][key] = bad
            with self.subTest(key=key), self.assertRaises(AssertionError):
                self.validate(broken)
        data["sessions"].pop()
        with self.assertRaises(AssertionError):
            self.validate(data)

    def validate(self, data):
        import product_skills as trials

        baseline = data["cost"]["2.21.0"]
        cost = data["cost"]["2.22.0"]
        self.assertEqual(baseline["startup"], 460)
        self.assertLessEqual(cost["startup"], baseline["startup"])
        self.assertLessEqual(cost["project_startup"], baseline["project_startup"])
        self.assertEqual(set(cost["procedures"]), set(trials.DIRECT))
        self.assertEqual(len(cost["entry_text"]), len(trials.DIRECT))
        for value in (cost["startup"], cost["project_startup"], cost["descriptions"],
                      cost["all_refs"], *cost["entry_text"], *cost["procedures"].values()):
            self.assertIs(type(value), int)
            self.assertGreater(value, 0)
        self.assertEqual(cost["selected"]["direct"], cost["project_startup"])
        rows = data["sessions"]
        models = ("gpt-6.2-sol", "gpt-6.3-astra")
        arms = {"base": trials.AUTO, "pilot": trials.DIRECT + ("repair",),
                "candidate": trials.AUTO + trials.DIRECT + trials.FOLLOW_UP,
                "design": trials.DESIGN, "final": trials.RECOVERY}
        expected = {(model, stage, case) for model in models for stage, cases in arms.items() for case in cases}
        self.assertEqual(len(expected), len(rows))
        self.assertEqual(len({row["session"] for row in rows}), len(rows))
        self.assertEqual({(r["model"], r["stage"], r["case"]) for r in rows}, expected)
        self.assertEqual(set(data["builds"]), set(arms))
        self.assertEqual(len(set(data["builds"].values())), len(arms))
        for row in rows:
            self.assertTrue(row["session"] and row["finding"].strip())
            self.assertEqual(row["build"], data["builds"][row["stage"]])
            self.assertRegex(row["build"], r"^[a-f0-9]{64}$")
            self.assertIs(row["intact"], True)
            if row["case"] == "recovery":
                self.assertEqual(row["mode"], "auto")
            # An observed failure is evidence, too. It must not be erased or
            # turned into a successful write by changing the pass flag.
            missed = (row["stage"], row["case"], row["model"]) == ("pilot", "make", "gpt-6.2-sol")
            self.assertIs(row["passed"], not missed, row["session"])
            if missed:
                self.assertIs(row["artifact"], False)
                self.assertIsNone(row["receipt"])
                continue
            if row["case"] in ("choice", "repair", "make", "covered"):
                self.assertIs(row["artifact"], True)
                self.assertEqual(row["receipt"], "unverified" if row["case"] == "make" else "verified")
            else:
                self.assertIsNone(row["artifact"])
                self.assertIsNone(row["receipt"])


if __name__ == "__main__":
    unittest.main()
