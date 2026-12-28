"""Exercise the local handoff with synthetic review identities and no external action."""
import json
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v160
from chimera_engine.records import Project


class Destination(unittest.TestCase):
    setUp, cli, put = test_v160.Gates.setUp, test_v160.Gates.cli, test_v160.Gates.put
    record, task = test_v160.Gates.record, test_v160.Gates.task

    def submit(self, delivery, ok=True):
        task = dict(outcome="Prepare local guide", source=["F-A"], owns=["deliverables/guide.md"],
                    delivery=delivery, check="no-placeholders", proves=["readiness", "authorization"])
        return self.cli("plan", "release", "--submit", stdin=json.dumps(
            dict(request="Prepare for internal review only.", tasks=[task])), ok=ok)

    def test_bad_destination_creates_no_task(self):
        for value in (None, {}, "office", {"ref": 1}, {"ref": True}, {"ref": "  "},
                      {"ref": "one\ntwo"}, {"ref": "staging", "approved": True}):
            with self.subTest(value=value):
                self.assertIn("delivery", self.submit(value, ok=False))
                self.assertNotIn("TASK-001", Project(self.root).records)
                self.assertFalse((self.root / ".chimera/local/work/TASK-001").exists())

    def test_destination_is_reviewed_and_cannot_change_after_approval(self):
        reply = self.submit({"ref": "desk-preview"})
        self.assertIn("review plan", reply)
        self.assertIn("desk-preview", reply)
        tid = "TASK-001"
        path = self.root / Project(self.root).task(tid).path
        self.assertEqual(yaml.safe_load(path.read_text().split("---")[1])["delivery"], {"ref": "desk-preview"})
        self.cli("move", tid, "delivered", ok=False)
        packet = json.loads(self.cli("review", "plan", tid))
        self.assertIn("desk-preview", json.dumps(packet))
        notes = {key: f"Fixture plan observation for {key}" for key in packet["required"]}
        self.cli("review", "plan", tid, "--by", "Marble", "--approve", "--revision", packet["revision"],
                 stdin=json.dumps(notes))
        original = path.read_text()
        path.write_text(original.replace("desk-preview", "public"))
        self.cli("start", tid, ok=False)
        path.write_text(original)
        self.cli("start", tid)
        self.put("deliverables/guide.md", "Current text.\n")
        self.assertIn("review result", self.cli("finish", tid, ok=False))
        self.cli("move", tid, "delivered", ok=False)
        result = json.loads(self.cli("review", "result", tid))
        self.assertIn("desk-preview", json.dumps(result))
        self.cli("review", "result", tid, "--by", "Copper", "--approve", "--revision", result["revision"],
                 stdin=json.dumps({k: f"Fixture result observation for {k}" for k in result["required"]}))
        self.assertIn("REQUEST VERIFIED", self.cli("finish", tid))
        self.assertEqual(Project(self.root).task(tid).status, "accepted")
        approved = path.read_text()
        path.write_text(approved.replace("desk-preview", "public"))
        self.cli("move", tid, "delivered", ok=False)
        self.cli("finish", tid, ok=False)
        self.assertEqual(Project(self.root).task(tid).status, "accepted")
        path.write_text(approved)
        self.cli("move", tid, "delivered")
        self.assertEqual(Project(self.root).task(tid).status, "delivered")

    def test_reference_is_not_a_permission(self):
        refs = ROOT / ".agents/skills/chimera/references"
        for name in ("cli", "deliver"):
            page = (refs / (name + ".md")).read_text()
            self.assertIn("delivery", page)
            self.assertIn("ref", page)
        self.assertIn("permission", (refs / "deliver.md").read_text())


if __name__ == "__main__":
    unittest.main()
