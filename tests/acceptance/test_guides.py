"""Execute the submission printed in the installed guide, including a blank line."""
import json
from pathlib import Path
import re
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v160
from chimera_engine.records import Project


class Guides(unittest.TestCase):
    def setUp(self):
        self.g = test_v160.Gates()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()
        self.refs = self.g.root / ".agents/skills/chimera/references"

    def test_submit_example_is_accepted_and_needs_review(self):
        section = (self.refs / "cli.md").read_text().split("## Submit tasks\n")[1].split("\n## ")[0]
        body = section.split("```yaml\n", 1)[1].split("\n```", 1)[0]
        spec = yaml.safe_load(body)
        self.assertIn("\n\n", spec["request"])
        self.assertEqual(len(spec["tasks"]), 2)
        command = re.search(r"`(plan product --submit --integration [\w-]+)`", section).group(1).split()
        self.assertIn("--also", section)
        self.assertIn("depends_on", section)
        self.assertIn("acceptance", section)
        checks = {}
        files = []
        # The fixture checks the handoff of the same two ordered titles, not a CSV implementation.
        verifies = ("from pathlib import Path; import sys; "
                    "assert all(Path(x).read_text() == 'A,B' for x in sys.argv[1:])")
        for task in spec["tasks"]:
            for key in task["source"]:
                self.g.record(key, type="feature", status="active")
            check = (task.get("acceptance") or [task])[0]["check"]
            files.extend(task["owns"])
            checks[check] = dict(command=[sys.executable, "-c", verifies, *task["owns"]],
                                 reusable=False, covers=task["owns"])
        checks[command[-1]] = dict(command=[sys.executable, "-c", verifies, *files], reusable=False, covers=files)
        self.assertEqual(len(checks), 3)
        self.g.change("chimera.yml", checks=checks, always=[])
        self.assertIn("review plan", self.g.cli(*command, "--start", stdin=body))
        project = Project(self.g.root)
        for n in (1, 2):
            tid = f"TASK-{n:03}"
            task = project.task(tid)
            self.assertEqual(task.status, "proposed")
            self.assertEqual(task.meta["acceptance"][0]["lines"], [n])
            self.assertEqual(task.meta["owns"], spec["tasks"][n-1]["owns"])
        self.g.cli("start", "TASK-001", ok=False)
        self.g.cli("move", "TASK-001", "delivered", ok=False)
        self.assertEqual(Project(self.g.root).task("TASK-001").status, "proposed")

        self.assertEqual(project.task("TASK-002").links("depends_on"), ["TASK-001"])

        def approve(stage, person):
            packet = json.loads(self.g.cli("review", stage, "TASK-001"))
            self.g.cli("review", stage, "TASK-001", "--revision", packet["revision"], "--by", person,
                       "--approve", stdin=json.dumps({k: f"Fixture {stage} finding for {k}" for k in packet["required"]}))

        approve("plan", "Fixture Hazel")
        self.g.cli("start", "TASK-002", ok=False)
        self.g.cli("start", "TASK-001")
        self.g.put(files[0], "A,B")
        self.assertIn("REQUEST PENDING", self.g.cli("finish", "TASK-001"))
        self.g.cli("start", "TASK-002")
        self.g.put(files[1], "A,B")
        finish = ("finish", "TASK-001", "TASK-002")
        self.assertIn("review result", self.g.cli(*finish, ok=False))
        approve("result", "Fixture Oak")
        self.assertIn("REQUEST VERIFIED", self.g.cli(*finish))

        # A newly supplied destination invalidates the earlier acceptance.
        move = ("move", "TASK-001", "delivered")
        self.g.cli(*move, ok=False)
        path = self.g.root / Project(self.g.root).task("TASK-001").path
        path.write_text(path.read_text().replace("\nstatus:", "\ndelivery: {ref: private-review}\nstatus:", 1))
        self.g.cli(*move, ok=False)
        self.assertIn("review result", self.g.cli(*finish, ok=False))
        approve("result", "Fixture Linden")
        self.assertIn("REQUEST VERIFIED", self.g.cli(*finish))
        self.g.cli(*move)
        self.assertEqual(Project(self.g.root).task("TASK-001").status, "delivered")

    def test_delivery_is_separate_from_local_cleanup(self):
        section = (self.refs / "deliver.md").read_text().split("## release\n")[1].split("\n## ")[0]
        for cue in ("move TASK-ID delivered", "scratch --release NAME", "scratch --released NAME",
                    "delivery.ref", "finish", "permission", "receipt"):
            self.assertIn(cue, section)
        self.assertRegex(section.lower(), r"(before retry|before repeat|do not retry|don't retry)")
        self.assertRegex(section.lower(), r"(never|cannot|does not) (publish|deploy)")
        self.assertIn("move TASK-ID delivered", (self.refs / "cli.md").read_text())

    def test_route_keeps_section_context(self):
        plan = (self.refs / "plan.md").read_text().split("## decompose\n")[1].split("\n## ")[0]
        # Other steps mention these words. Check only the two declarations.
        submit = next(line for line in plan.splitlines() if "plan ROUTE --submit" in line)
        before, after = submit.split("`plan ROUTE --submit`")
        root = set(re.findall(r"[\w-]+", before.rsplit(" with ", 1)[1]))
        task = set(re.findall(r"[\w-]+", after.lstrip(". ").split(". ", 1)[0]))
        self.assertIn("request", root)
        self.assertIn("tasks", root)
        for field in ("outcome", "owns", "source", "lines", "check", "acceptance"):
            self.assertIn(field, task)
        self.assertIn("cli.md#submit-tasks", submit)
        text = (self.refs / "routing.md").read_text().lower()
        self.assertIn("section", text)
        self.assertIn("principles", text)
        self.assertRegex(text, "required links|links it requires|mandatory links|follow required")
        self.assertRegex(text, "whole|complete|entire|in full")

    def test_installed_shortcuts_keep_their_conditions(self):
        entry = (self.refs.parent / "SKILL.md").read_text()
        self.assertIn("# Chimera\n", entry)  # Shared installer inserts the setup note here.
        self.assertRegex(entry, r"(?i)verified.*references/deliver\.md")
        cli = (self.refs / "cli.md").read_text()
        for title, guide in (("Amend a request", "amend"), ("Maintenance", "setup")):
            section = cli.split("## " + title + "\n")[1].split("\n## ")[0]
            self.assertIn(guide + ".md", section)
            self.assertIn("## " + title, (self.refs / (guide + ".md")).read_text())


if __name__ == "__main__":
    unittest.main()
