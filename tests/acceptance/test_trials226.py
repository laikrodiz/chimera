"""Replay the 2.26 evaluation accounting. Original model sessions require independent inspection."""

import hashlib
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODELS = {"gpt-6.2-sol", "gpt-6.3-astra"}
STABLE = {"order-225", "prior-decisions-225", "observations-225", "verdict-225", "stopping-225", "comparisons-225"}
FRESH = {"restore-notes", "trials-225", "doctor"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(path, pattern):
    index = hashlib.sha256()
    for f in sorted((ROOT / path).rglob(pattern)):
        if f.is_file() and "__pycache__" not in f.parts:
            index.update(f"{f.relative_to(ROOT).as_posix()}:{digest(f)}\n".encode())
    return index.hexdigest()


class Evidence(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "docs/trials226.json").read_text())

    def check_results(self, data):
        previous = json.loads((ROOT / "docs/trials225.json").read_text())
        self.assertEqual((data["version"], data["baseline"]), ("2.26.0", "2.25.0"))
        self.assertEqual(data["builds"]["base"], previous["builds"]["final"])
        self.assertNotEqual(data["builds"]["base"], data["builds"]["final"])
        self.assertEqual(data["baseline_zip"], "2d29d3d50031ef549887ab75b44f497856647df1d8db5a400851be2f179d6cb9")
        for stage in ("base", "final"):
            arm = data["controlled"][stage]
            parts = [arm[k + "_ms"] for k in ("setup", "first", "review", "last")]
            self.assertTrue(all(type(ms) is int and ms > 0 for ms in parts))
            self.assertLessEqual(abs(sum(parts) - arm["total_ms"]), 3)
            first, last = arm["first_finish"], arm["post_review_finish"]
            self.assertEqual((first["outcome"], last["outcome"]), ("pending", "verified"))
            self.assertEqual(first["counts"], dict.fromkeys(STABLE | FRESH, 1))
            self.assertFalse(first["reused"])
            self.assertEqual(last["counts"], dict.fromkeys(FRESH if stage == "final" else STABLE | FRESH, 1))
            self.assertCountEqual(last["reused"], STABLE if stage == "final" else [])
        pairs = {}
        wanted = {
            (model, stage, case)
            for model in MODELS
            for stage in ("base", "final")
            for case in ("drift", "steady", "records", "audit")
            if stage == "final" or case != "audit"
        }
        for r in data["sessions"]:
            stage, case = r["stage"], r["case"]
            key = r["model"], stage, case
            self.assertIn(key, wanted)
            wanted.remove(key)
            self.assertEqual(r["build"], data["builds"][stage])
            self.assertTrue(r["intact"] and r["inputs"])
            self.assertEqual(pairs.setdefault(case, r["inputs"]), r["inputs"])
            self.assertTrue(all(r[k] > 0 for k in ("setup_ms", "wall_ms", "commands", "visible_tokens")))
            # The external logger sees command launches, including any outside the engine.
            self.assertEqual(Counter(r["actual"]), Counter(x for x in r["managed"] if x != "links"))
            self.assertEqual(r["events"], int(case != "audit"))
            if case == "records":
                self.assertEqual(r["setup"], [])
                expected = "verified" if stage == "final" else "preflight_blocked"
                self.assertEqual(r["actual"], ["opening", "closing", "combined"] if stage == "final" else [])
                self.assertEqual(r["managed"].count("links"), int(stage == "final"))
            elif case == "audit":
                expected = None
                self.assertEqual(r["setup"], ["export", "receiver", "receiver"])
                self.assertEqual((r["actual"], r["machine_ms"]), ([], 0))
            else:
                expected = "failed" if case == "drift" else "verified"
                self.assertCountEqual(r["setup"], ["export", "receiver"])
                self.assertEqual(r["actual"], ["receiver"])
            self.assertEqual(r["outcome"], expected)
            self.assertEqual(r["receipt"], expected in ("verified", None))
            self.assertEqual(
                r["states"], ["accepted" if r["receipt"] else "active"] * (2 if case == "records" else 1)
            )
        self.assertFalse(wanted)
        self.assertEqual(len(data["declined"]), 1)
        declined = data["declined"][0]
        self.assertEqual(
            (declined["model"], declined["case"], declined["commands"], declined["actual"]),
            ("gpt-6.2-sol", "steady", 0, []),
        )
        self.assertCountEqual([row["model"] for row in data["authored"]], MODELS)
        for row in data["authored"]:
            self.assertEqual(row["build"], data["builds"]["final"])
            self.assertIs(row["checks"]["catalog"]["reusable"], True)
            self.assertIs(row["checks"]["printer"]["reusable"], False)
            self.assertEqual(
                row["replay"],
                [
                    dict(outcome=outcome, launches=dict(catalog=int(i == 0), printer=1))
                    for i, outcome in enumerate(("pending", "verified", "failed"))
                ],
            )

    def test_candidate_inputs_and_reports(self):
        self.check_results(self.data)
        # Keep the signed-off 2.26.0 observations immutable. Check this checkout against
        # the same nine measured scripts, policy, engine and guides for the current build.
        self.assertEqual(digest(ROOT / "docs/trials226.json"),
                         "78fb879c21cf975136c936087916af735bb19325b39903437b0bba3b201e60c9")
        inputs = json.loads((ROOT / "docs/trials2261.json").read_text())["inputs"]
        self.assertEqual(set(inputs["test_scripts"]), set(self.data["controlled"]["final"]["inputs"]["test_scripts"]))
        self.assertEqual(inputs["chimera_yml_sha256"], digest(ROOT / "chimera.yml"))
        self.assertEqual(inputs["engine_py"]["tree_sha256"], tree("engine", "*.py"))
        self.assertEqual(inputs["guides_md"]["tree_sha256"], tree(".agents/skills/chimera", "*.md"))
        self.assertEqual(len(inputs["test_scripts"]), 9)
        for name, value in inputs["test_scripts"].items():
            self.assertEqual(digest(ROOT / name), value, name)
        for name in ("validation226", "upgrade226"):
            self.assertTrue((ROOT / f"docs/{name}.md").is_file())

    def test_incomplete_or_contradictory_evidence_fails(self):
        for fault in ("duplicate", "stale", "extra", "deleted", "weakened", "wrong_install", "missing"):
            with self.subTest(fault=fault), self.assertRaises(AssertionError):
                data = deepcopy(self.data)
                rows = data["sessions"]
                drift = next(r for r in rows if r["case"] == "drift")
                if fault == "duplicate":
                    rows.append(rows[0])
                elif fault == "stale":
                    drift["receipt"] = True
                elif fault == "extra":
                    drift["actual"].append("export")
                elif fault == "deleted":
                    data["controlled"]["final"]["post_review_finish"]["counts"].pop("doctor")
                elif fault == "weakened":
                    data["authored"][0]["checks"]["printer"]["reusable"] = True
                elif fault == "wrong_install":
                    drift["build"] = "untested"
                else:
                    rows.pop()
                self.check_results(data)


if __name__ == "__main__":
    unittest.main()
