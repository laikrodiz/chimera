"""Independent checks for the 2.23 field comparison. No provider or network access."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals"))


class Comparison(unittest.TestCase):
    def test_supplementary_projects_print_the_prompt_that_identifies_their_input(self):
        import field_trials as field

        with tempfile.TemporaryDirectory() as tmp:
            for case, prompt in field.HOLDOUT.items():
                with self.subTest(case=case):
                    dest = Path(tmp) / case
                    run = subprocess.run([sys.executable, "-B", field.__file__, str(ROOT), str(dest), case],
                                         capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    meta, text = run.stdout.splitlines()
                    self.assertEqual(text, prompt)
                    self.assertEqual(json.loads(meta)["inputs"], field.inputs(dest / "project", case))

    def test_equal_titles_and_issued_tickets(self):
        import field_trials as field

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for legacy in (False, True):
                field.workshop(root, legacy)
                impl = root / "src/catalog.py"
                original = impl.read_text()
                self.assertFalse(field.exercise(root))
                impl.write_text(original.replace("raise NotImplementedError",
                                                 "data['events'][key]['name'] = name"))
                self.assertIs(field.exercise(root), not legacy)
                if legacy:
                    # Updating every printed ticket would change both the wrong
                    # event and a historical receipt, despite fixing the display.
                    impl.write_text(impl.read_text() +
                                    "    for p in data['tickets']: p['title'] = name\n")
                    self.assertFalse(field.exercise(root))

    def test_reject_stale_screen_and_retain_clean_twin(self):
        import field_trials as field

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for faulty in (True, False):
                field.counter(root, faulty)
                first, later = field.probe(root)
                self.assertEqual(first, "North")
                self.assertEqual(later, "South" if faulty else "North")

    def test_report_and_negative_controls(self):
        import compare223

        data = json.loads((ROOT / "docs/trials223.json").read_text())
        self.assertEqual(data["github"], "042129ae666c68c28c428df372dcf1b8dd70ae47")
        self.assertEqual(data["previous_digest"], "6b759cdd7ec6400981ddf979dc8248b44d2d33cae52983f2825c68d1affe89ca")
        self.assertEqual(data["version"], "2.23.0")
        self.assertEqual(data["baseline"], "2.22.0")
        self.assertTrue(data["upgrade"]["github"] and data["upgrade"]["preserved"])
        self.assertLessEqual(data["cost"]["final"]["startup"], 460)
        self.assertEqual(data["cost"]["base"]["startup"], data["cost"]["final"]["startup"])
        self.assertEqual(data["cost"]["final"]["project_startup"], data["cost"]["base"]["project_startup"])
        self.assertEqual(data["continuity"]["base"]["engine_changed"], ["__init__.py"])
        self.assertTrue((ROOT / "docs/validation223.md").is_file())
        compare223.validate(data)
        for key, bad in (("seconds", 0), ("model", "unknown"), ("calls", -1), ("tokens", None),
                         ("inputs", "unmatched"), ("build", "other"), ("intact", False),
                         ("session", data["sessions"][0]["session"])):
            copy = deepcopy(data)
            copy["sessions"][-1][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                compare223.validate(copy)
        for key in ("sessions", "judgments", "engine"):
            copy = deepcopy(data)
            copy[key].pop()
            with self.subTest(key=key), self.assertRaises(ValueError):
                compare223.validate(copy)
        copy = deepcopy(data)
        next(row for row in copy["sessions"] if row.get("proofs") and not row["passed"])["proofs"] = {
            "rename": True, "arrivals": True}
        with self.assertRaisesRegex(ValueError, "proof sensitivity"):
            compare223.validate(copy)
        copy = deepcopy(data)
        copy["engine"][-1]["verified"] = True
        with self.assertRaisesRegex(ValueError, "process log"):
            compare223.validate(copy)


if __name__ == "__main__":
    unittest.main()
