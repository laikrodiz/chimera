"""Startup routing and the installed instructions reached by each local role."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import PACKAGE


class Startup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        subprocess.run([sys.executable, str(PACKAGE / "tools/chimera.py"), "init",
                        "--kind", "software", "--bootstrap"], cwd=self.root, capture_output=True, check=True)
        self.skill = self.root / ".agents/skills/chimera"
        self.entry = (self.skill / "SKILL.md").read_text()

    def linked(self, path, title):
        """Read only the linked section, as a selective reader would."""
        self.assertIn(f"(references/{path}.md#{title.lower().replace(' ', '-')})", self.entry)
        text = (self.skill / "references" / (path + ".md")).read_text()
        start = re.search(r"^#{2,3} " + re.escape(title) + "$", text, re.M)
        self.assertIsNotNone(start, title)
        return re.split(r"^#{1,3} ", text[start.end():], maxsplit=1, flags=re.M)[0]

    def test_small_path_needs_no_recorded_procedure(self):
        startup = self.entry + (self.root / "AGENTS.md").read_text()
        self.assertLess(len(startup), 4300)
        for text in ('new task "Title"', '--integration CHECK', 'reconcile TASK-ID', 'review plan TASK-ID'):
            self.assertNotIn(text, startup)
        for text in ("unchanged checks", "project checks only", "new behavior", "new tests",
                     "affected records", "risks", "shared contracts", "uncovered", "repeated failures",
                     "multi-session", "manual trials", "impact --changed", "explicit permission"):
            self.assertIn(text, self.entry)
        routes = self.linked("routing", "Common routes")
        self.assertIn("lightweight", routes)
        self.assertIn("every output channel", routes)
        self.assertIn("logs", routes)
        self.assertIn("failure", self.linked("build", "implement"))

    def test_lead_can_reach_all_steps_without_reading_whole_guides(self):
        route = self.entry.split("Before writing tasks")[1]
        self.assertIn("references/plan.md#decompose", route)
        self.assertIn("references/routing.md#common-routes", route)
        plan = self.linked("plan", "decompose")
        for text in ("without chat history", "common-cause", "sequential", "depends_on", "lines:",
                     "exclusions", "proves", "--also", "--review", "--integration", "stable acceptance",
                     "context TASK-ID", "ready", "start TASK-ID", "brief TASK-ID --role engineer",
                     "reconcile TASK-ID", "amend", "observe", "product-owner", "all", "finish",
                     "result approval"):
            self.assertIn(text, plan)
        self.assertIn("isolation", plan)
        self.assertIn("integration alone", plan)
        self.assertLess(plan.index("integration alone"), plan.index('new task "Title"'))
        self.assertLess(plan.index("without chat history"), plan.index('new task "Title"'))
        self.assertLess(plan.index("plan ROUTE"), plan.index("start TASK-ID"))

    def test_verifier_has_an_independent_entry_point(self):
        review = self.linked("cli", "Evidence and reviews")
        for text in ("fresh Verifier", "self-approv", "pending review"):
            self.assertIn(text, self.entry)
        for text in ("review plan TASK-ID", "review result TASK-ID", "omitted", "original request",
                     "documentation", "full", "witness", "rejection", "independent Python assertions"):
            self.assertIn(text, review)

    def test_missing_role_guides_fail_doctor(self):
        for name in ("plan", "cli"):
            with self.subTest(name=name):
                guide = self.skill / "references" / (name + ".md")
                backup = guide.read_bytes()
                guide.unlink()
                try:
                    result = subprocess.run([sys.executable, ".chimera/chimera.py", "doctor"],
                                            cwd=self.root, text=True, capture_output=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(guide.name, result.stdout)
                finally:
                    guide.write_bytes(backup)
