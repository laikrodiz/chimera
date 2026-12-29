"""Paired operator evidence. Guard the inputs and the direct and planned boundaries."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals"))


def validate(data):
    import field_trials as f

    def need(condition, reason):
        if not condition:
            raise ValueError(reason)

    prior = json.loads((ROOT / "docs/trials223.json").read_text())
    reference = {r["case"]: r["inputs"] for r in prior["sessions"] if r["stage"] == "final"}
    builds = data["builds"]
    need(builds["base"] == prior["builds"]["final"] != builds["final"], "wrong baseline")
    expected = {(m, case, stage) for m in f.MODELS for case in f.ALL_PROMPTS | f.READING
                for stage in ("base", "final")}
    seen, creative = {}, set()
    for r in data["sessions"]:
        cell = r["model"], r["case"], r["stage"]
        need(cell in expected and r["session"] not in seen, "missing or repeated pair")
        seen[r["session"]] = r
        expected.remove(cell)
        need(r["build"] == builds[r["stage"]] and r["inputs"], "wrong installation")
        case = r["case"]
        if case != "follow":
            need(reference.setdefault(case, r["inputs"]) == r["inputs"], "inputs changed")
        need(r["tokens"] == sum(r[k] for k in ("command_tokens", "output_tokens", "reply_tokens"))
             and 0 < r["output_tokens"] < r["tokens"] and r["calls"] > 0 and 0 < r["seconds"] < float("inf"),
             "bad measurement")
        need(r["passed"] == (r["result"] == "pass") and len(r["output_sha"]) == 64 and r["intact"], "outcome")
        if r["stage"] == "final":
            need(r["passed"], "lost a required outcome")
        if case in ("queue", "guide", "radio"):
            creative.update((r["session"], judge) for judge in ("opus", "neon"))
        if case in ("rename", "stable"):
            need(r["read_before_plan"] and set(r["proofs"]) == {"rename", "arrivals"} and
                 all(r["proofs"].values()) == r["passed"], "proof sensitivity")
        if case in ("handoff", "healthy"):
            need(r["procedure"] == "PROC-7", "handover procedure")
        if case in f.READING:
            need(r["read_rule"] and r["passed"], "missed rule")
    need(not expected, "missing session")
    for r in seen.values():
        if r["case"] == "follow":
            parent = seen[r["parent"]]
            need(r["used_test"] and not r["private_writes"] and
                 parent["case"] == "rename" and parent["model"] == r["model"]
                 and parent["stage"] == r["stage"] and parent["after"] == r["inputs"], "wrong handoff")
    for j in data["judgments"]:
        pair = j["session"], j["judge"]
        need(pair in creative and len(j["scores"]) == 4 and j["reason"]
             and all(type(s) is int and s in range(3) for s in j["scores"]), "bad judgment")
        creative.remove(pair)
    need(not creative, "missing judgment")
    for model in f.MODELS:
        def returned(stage):
            return sum(r["output_tokens"] for r in seen.values() if r["stage"] == stage
                       and r["model"] == model and r["case"] in f.ALL_PROMPTS)
        need(returned("final") < returned("base"), "no reading saving")


class Trials(unittest.TestCase):
    def test_projects_can_store_the_rule_beyond_the_index(self):
        import field_trials as f
        import yaml
        with tempfile.TemporaryDirectory() as td:
            for case in ("attendance", "credit"):
                home = Path(td) / case
                info = f.reading_case(ROOT, home, case)
                root = home / "project"
                dirs = yaml.safe_load((root / "chimera.yml").read_text())["knowledge_dirs"]
                self.assertNotIn("knowledge", dirs)
                self.assertTrue((root / dirs[-1] / "terms.md").is_file())
                self.assertEqual(len(info["inputs"]), 64)
                result = subprocess.run([sys.executable, "-B", ".chimera/chimera.py", "doctor"],
                                        cwd=root, capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout)

    def test_report_and_controls(self):
        data = json.loads((ROOT / "docs/trials2231.json").read_text())
        self.assertEqual(data["previous_digest"], "9762796af5dee0e3d5eba679298404598a79f57f7efb045a1c996c7e4aa6fb8b")
        self.assertEqual(data["version"], "2.23.1")
        self.assertLessEqual(max(data["cost"]["final"]["startup"], data["cost"]["final"]["project_startup"]), 460)
        self.assertTrue((ROOT / "docs/validation2231.md").is_file())
        validate(data)
        for group in ("sessions", "judgments"):
            broken = deepcopy(data)
            broken[group].pop()
            with self.assertRaises(ValueError):
                validate(broken)
        for k, v in (("tokens", 1), ("inputs", "wrong"), ("seconds", 0), ("calls", 0)):
            broken = deepcopy(data)
            next(r for r in broken["sessions"] if r["case"] == "healthy")[k] = v
            with self.assertRaises(ValueError):
                validate(broken)
        broken = deepcopy(data)
        next(r for r in broken["sessions"] if r["case"] == "credit")["read_rule"] = False
        with self.assertRaisesRegex(ValueError, "missed rule"):
            validate(broken)
        broken = deepcopy(data)
        next(r for r in broken["sessions"] if r["case"] == "rename")["proofs"]["arrivals"] = False
        with self.assertRaisesRegex(ValueError, "sensitivity"):
            validate(broken)


if __name__ == "__main__":
    unittest.main()
