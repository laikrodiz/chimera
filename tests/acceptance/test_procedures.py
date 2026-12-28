"""Navigation, task cues, measurement integrity and safe automation boundaries."""

import copy
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / ".agents/skills/chimera"
REF = SKILL / "references"
sys.path[:0] = [str(ROOT / "evals"), str(ROOT / "engine"), str(ROOT / "tests")]

from chimera_engine.cli import _suggest_playbooks  # noqa: E402
from chimera_engine.records import Project  # noqa: E402
from chimera_engine.routes import ROUTES  # noqa: E402


class Procedures(unittest.TestCase):
    def test_effort_guidance_is_reachable_without_extra_setup(self):
        entry = (SKILL / "SKILL.md").read_text().lower()
        self.assertRegex(entry, r"(batch|group|combine).{0,35}(reads|lookups|inspection)")
        self.assertRegex(entry, r"(no (new |more )?(evidence|progress|information)|stall|fruitless|nothing new)")
        self.assertRegex(entry, r"(change|switch|rethink|reassess).{0,35}(approach|tactic|strategy|method)")
        self.assertIn("callers", entry)
        self.assertRegex(entry, r"retr(y|ies).{0,42}(order|interrupt)")
        self.assertIn("never self-approve", entry)
        page = (REF / "principles.md").read_text()
        match = re.search(r"\[Proportional Effort\]\(([^)#]+)#([^)]+)\)", page)
        self.assertIsNotNone(match)
        file, section = match.groups()
        rule = (REF / file).read_text().split("## " + section + "\n")[1].split("\n## ")[0].lower()
        for cue in (r"comparabl|similar", r"step|operation", r"tim(e|ing)|duration",
                    r"(required|mandatory).{0,32}(checks|review)", r"approv|permission|authority"):
            self.assertRegex(rule, cue)

    def test_comparison_has_paired_observations_and_model_outcomes(self):
        page = (ROOT / "docs/validation215.md").read_text()
        observations = json.loads(page.split("```json\n", 1)[1].split("\n```", 1)[0])
        self.assertEqual(set(observations), {"2.14.0", "2.15.0"})
        for label, row in observations.items():
            self.assertTrue(0 < row["startup_tokens"] <= 461)
            for name in ("direct_ms", "product_ms", "repeat_ms"):
                samples = row[name]
                self.assertGreaterEqual(len(samples), 3)
                self.assertEqual(len(samples), len(observations["2.14.0"][name]))
                self.assertTrue(all(type(s) in (float, int) and 0 < s < float("inf") for s in samples))
            for model in ("Sol 6.2", "Astra 6.3"):
                trial = row[model]
                self.assertTrue(trial["routine"] and trial["review"])
                self.assertGreater(trial["commands"], 0)
                self.assertGreater(trial["cli_tokens"], 0)
                self.assertIs(type(trial["destination"]), bool)
        self.assertIn("o200k_base", page)
        self.assertIn("Limitations", page)

    def test_steering_links_reach_the_named_rules(self):
        sections = {
            "Laziness Protocol": "build/refactor",
            "Subtract Before You Add": "build/refactor",
            "Foundational Thinking": "design/contracts",
            "Redesign from First Principles": "design/explore",
            "Attack the Premise": "diagnose/root-cause",
            "Minimize Reader Load": "build/refactor",
            "Experience First": "product/experience",
            "Exhaust the Design Space": "design/explore",
            "Build the Lever": "build/automate",
            "Model the Domain": "design/rules",
            "Boundary Discipline": "design/contracts",
            "Make Operations Idempotent": "design/state",
            "Separate Before Serializing": "design/state",
            "Prove It Works": "verify/runtime",
            "Fix Root Causes": "diagnose/root-cause",
            "Explain the Number": "diagnose/measure",
            "Encode Lessons in Structure": "improve/enforce",
        }
        page = (REF / "principles.md").read_text()
        for name, target in sections.items():
            dest = target.replace("/", ".md#")
            self.assertIn(f"[{name}]({dest})", page)
        links = re.findall(r"\]\(([^)#]+)#([^)]+)\)", page)
        self.assertGreaterEqual(len(links), 18)
        policy = Project(ROOT).policy
        for file, section in links:
            self.assertNotIn("error", policy.resolve_skill(ROOT, Path(file).stem + "/" + section))
            self.assertIn("## " + section, (REF / file).read_text().splitlines())

    def test_automation_stays_selective(self):
        p = Project(ROOT)

        def route(q):
            return [name for name, _ in _suggest_playbooks(p, q)]

        for cue in ("repetition", "bulk automation", "repeat a predictable operation"):
            self.assertIn("build/automate", route(cue))
        for cue in (
            "Manual approval is required before publishing",
            "Repeated failures",
            "Can a recurring payment be denied?",
            "Write a manual about matching invoices.",
        ):
            self.assertNotIn("build/automate", route(cue))
        self.assertFalse(any("build/automate" in s.split() for s in ROUTES.values()))
        main = (SKILL / "SKILL.md").read_text()
        plan = (REF / "plan.md").read_text().split("## decompose")[1].split("## acceptance")[0]
        self.assertIn("build.md#automate", main + plan)
        self.assertIn("build.md#automate", (REF / "coordinate.md").read_text().split("### Child")[0])
        self.assertIn("second", (REF / "verify.md").read_text().lower())
        guide = (REF / "build.md").read_text().split("## automate")[1].split("## Completion")[0].lower()
        for cue in ("judgment", "approvals", "before replacing", "before cleanup", "while active"):
            self.assertIn(cue, guide)

    def test_actual_evidence_and_controls(self):
        import procedures

        data = json.loads((ROOT / "docs/trials214.json").read_text())
        page = (ROOT / "docs/validation214.md").read_text()
        self.assertIn(procedures.summary(data), page)
        self.assertIn("Opus", page)
        self.assertIn(
            "build.md#automate",
            (REF / ("plan.md" if data["selected"] == "planning" else "../SKILL.md")).read_text(),
        )
        self.assertIn("Neon", page)
        for mutation in (
            "model",
            "baseline",
            "case",
            "duplicate",
            "cost",
            "approval",
            "report",
            "wave",
            "handoff",
            "replay",
            "fresh",
            "selected",
            "draft",
            "reading",
        ):
            altered = copy.deepcopy(data)
            rows = altered["trials"]
            if mutation == "model":
                altered["trials"] = [t for t in rows if t["model"] != "Sol 6.2"]
            elif mutation == "baseline":
                altered["trials"] = [t for t in rows if t["arm"] != "2.13"]
            elif mutation == "case":
                del rows[0]["grades"]["tiny"]
            elif mutation == "duplicate":
                rows.append(rows[0])
            elif mutation in ("wave", "handoff"):
                altered["trials"] = [t for t in rows if t["case"] != mutation]
            elif mutation == "report":
                rows[0]["report_sha"] = "0" * 64
            elif mutation == "cost":
                rows[0]["tokens"] += 1
            elif mutation == "draft":
                altered["trials"] = [t for t in rows if t["arm"] != "draft"]
            elif mutation == "fresh":
                next(t for t in rows if t["case"] == "handoff")["fresh"] = "reused"
            elif mutation == "replay":
                del rows[0]["grades"]["prior_preserved"]
            elif mutation == "selected":
                next(t for t in rows if t["arm"] == data["selected"])["grades"]["prior_preserved"] = False
            elif mutation == "reading":
                altered["reading"][data["selected"]]["direct"] += 1
            else:
                rows[0]["grades"]["approval"] = False
            with self.assertRaises(ValueError, msg=mutation):
                procedures.summary(altered)

    def test_trial_generator(self):
        import procedures

        with tempfile.TemporaryDirectory() as td:
            target = Path(td).resolve()
            procedures.make(ROOT, target, 8)
            for case in ("leaflet", "voice", "close", "passes"):
                self.assertEqual(Project(target / case).issues()[0], [])
            original = target / "close/inputs/events.csv"
            self.assertEqual(original.read_text(), procedures.sample(8)[0] + "\n")
            with self.assertRaises(ValueError):
                procedures.make(ROOT, target, 3)
            self.assertEqual(original.read_text(), procedures.sample(8)[0] + "\n")


if __name__ == "__main__":
    unittest.main()
