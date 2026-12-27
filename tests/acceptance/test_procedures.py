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

    def test_trial_drafts_stop_before_expensive_checks(self):
        # A draft evaluation report must not reach release preparation.
        from unittest.mock import patch
        import release
        import test_v260

        g = test_v260.Amendments()
        self.addCleanup(g.doCleanups)
        g.setUp()
        g.split()
        g.put("deliverables/guide.md", "Find.")
        g.put("deliverables/book.md", "Book.")

        def must_stop(reason):
            with tempfile.TemporaryDirectory() as td:
                out = Path(td) / "output"
                baseline = ROOT / ".chimera/local/release-inputs/chimera-2.13.0.zip"
                args = ["release", "T-A", "--baseline", str(baseline), "--out", str(out)]
                with (
                    patch.object(release, "ROOT", g.root),
                    patch.object(sys, "argv", args),
                    patch.object(release.work, "finish_many", side_effect=AssertionError("ran suite")),
                ):
                    with self.assertRaisesRegex(release.ChimeraError, reason):
                        release.main()
                self.assertFalse(out.exists())

        g.put("docs/draft.md", "draft")
        g.put("docs/other.md", "other")
        must_stop("untracked.*docs/draft.md.*docs/other.md")
        (g.root / "docs/draft.md").unlink()
        (g.root / "docs/other.md").unlink()
        g.cli("finish", "T-A", "T-B", ok=False)
        must_stop("REQUEST PENDING")
        g.decide("result", who="Birch")
        g.cli("finish", "T-A", "T-B")
        # A current document receipt avoids repeating checks but lacks the source suites.
        must_stop("missing unit-tests proof")
        g.put("deliverables/guide.md", "New instructions.")
        must_stop("verify the whole request")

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
