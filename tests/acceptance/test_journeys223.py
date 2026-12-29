"""Make and Check reach real-use testing in time, without gaining new authority."""

import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
REFS = ".agents/skills/chimera/references"
RUNTIME, CAUSE, OWNER = "verify.md#runtime", "diagnose.md#root-cause", "design.md#contracts"
# Sections whose job is to change something. Check must never send an agent there.
WRITES = ("make.md", "plan.md", "build.md", "amend.md", "deliver.md", "setup.md", "knowledge.md#maintain")


def links(text):
    return re.findall(r"\]\(([^)\s]+)\)", text)


def section(text, name):
    return re.split(r"(?m)^## ", text.split(f"\n## {name}\n", 1)[1])[0]


class Journeys(unittest.TestCase):
    """Read the guides from a fresh project, exactly as an agent receives them."""

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        cls.project = base / "project"
        cls.project.mkdir()
        cls.env = dict(os.environ, HOME=str(base), USERPROFILE=str(base), CHIMERA_OFFLINE="1",
                       PYTHONDONTWRITEBYTECODE="1")
        cls.run_tool(ROOT / "tools/chimera.py", "init", "--kind", "document")
        cls.make, cls.check, cls.verify = (
            (cls.project / REFS / f"{name}.md").read_text() for name in ("make", "check", "verify"))

    @classmethod
    def run_tool(cls, tool, *args):
        return subprocess.run([sys.executable, "-B", str(tool), *args], cwd=cls.project, env=cls.env,
                              capture_output=True, text=True, check=True).stdout

    def test_make_looks_for_real_use_evidence_before_it_plans(self):
        order = links(self.make)
        self.assertIn(RUNTIME, order)
        planning = order.index("plan.md#decompose")
        for target in (RUNTIME, CAUSE, OWNER):
            with self.subTest(target=target):
                self.assertLess(order.index(target), planning)

    def test_check_reaches_the_same_method_but_no_writing_guide(self):
        found = links(self.check)
        self.assertIn(RUNTIME, found)
        self.assertEqual([x for x in found if x.startswith(WRITES)], [])

    def test_saving_a_trial_depends_on_authority(self):
        # Check now opens this section. Each paragraph that saves something needs its own condition.
        saving = [p for p in section(self.verify, "runtime").split("\n\n")
                  if re.search(r"chimera\.yml|tests/|build\.md#automate", p)]
        self.assertTrue(saving, "keep a way to retain worthwhile trials")
        for paragraph in saving:
            self.assertRegex(paragraph.split(".")[0], r"(?i)\bauthori[sz]ed\b")

    def test_links_resolve_and_the_installed_project_is_healthy(self):
        for name, text in (("make", self.make), ("check", self.check), ("verify", section(self.verify, "runtime"))):
            for link in links(text):
                with self.subTest(guide=name, link=link):
                    file, _, anchor = link.partition("#")
                    headings = re.findall(r"(?m)^#+ (.+)$", (self.project / REFS / file).read_text())
                    self.assertTrue(not anchor or anchor in {h.lower().replace(" ", "-") for h in headings})
        checker = self.project / ".chimera/chimera.py"
        self.assertIn("Doctor: OK", self.run_tool(checker, "doctor"))
        self.assertIn("verify/runtime", self.run_tool(checker, "impact", "--situation", "verify a real workflow"))


if __name__ == "__main__":
    unittest.main()
