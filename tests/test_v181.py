"""Execution strategy must not change the contract or weaken verification."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

import test_v180
from chimera_engine import cli, planning, records


class LeanExecution(unittest.TestCase):
    setUp = test_v180.Streamlining.setUp
    cli = test_v180.Streamlining.cli
    record = test_v180.Streamlining.record
    task = test_v180.Streamlining.task
    change = test_v180.Streamlining.change
    focus = test_v180.Streamlining.focus
    put = test_v180.Streamlining.put
    decide = test_v180.Streamlining.decide
    inspect = test_v180.Streamlining.inspect
    plan = test_v180.Streamlining.plan
    independent = test_v180.Streamlining.independent

    def begin(self):
        self.independent()
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A", "T-B")
        self.put("deliverables/guide.md", "Find.")
        self.put("deliverables/b.md", "Book.")

    def test_planning_precedes_scheduling_even_for_a_single_lead(self):
        root = self.root / ".agents/skills/chimera"
        procedure = (root / "references/plan.md").read_text().split("## acceptance")[0]
        planning_text = procedure.split('new task "Title"')[0].lower()
        self.assertIn("without chat history", planning_text)
        self.assertIn("sequential", planning_text)
        self.assertIn("common-cause", planning_text)
        self.assertIn("integration", procedure)
        self.assertIn("interfaces", procedure)
        self.assertIn("only its prerequisites", procedure)
        self.assertIn("Reserve the combined command", procedure)
        self.assertIn("test presence", procedure)
        self.assertIn("required result review", procedure)
        self.assertIn("duplicate manual", procedure)
        self.assertIn("independently", procedure)

    def test_only_related_work_has_detailed_sibling_context(self):
        self.independent()
        self.change("knowledge/T-A.md", status="active")
        self.change("knowledge/T-B.md", status="active", outcome="Unrelated booking outcome.")
        def brief():
            return self.cli("brief", "T-A", "--role", "engineer")
        text = brief()
        for term in ("T-B", "deliverables/b.md", "Shared interface", "AC-1", "### F-A"):
            self.assertIn(term, text)
        self.assertNotIn("Unrelated booking outcome.", text)
        for link in (dict(depends_on=["T-A"]), dict(owns=["deliverables/**"]),
                     dict(implements=["F-A"]), dict(related_to=["T-A"])):
            with self.subTest(link=link):
                self.change("knowledge/T-B.md", **dict(dict(depends_on=[], implements=[],
                            owns=["deliverables/b.md"], related_to=[]), **link))
                self.assertIn("Unrelated booking outcome.", brief())

    def test_each_combined_check_validates_every_member_once(self):
        self.begin()
        with patch.object(planning, "signature", wraps=planning.signature) as signatures:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = cli.main(["--root", str(self.root), "finish", "T-A", "T-B"])
            self.assertEqual(code, 1)
            self.assertIn("review result", out.getvalue())
            self.assertCountEqual([c.args[1].id for c in signatures.call_args_list], ["T-A", "T-B"])

    def test_changed_second_start_and_plan_are_both_rejected(self):
        self.begin()
        for name in ("start", "plan"):
            file = self.root / f".chimera/local/work/T-B/{name}.json"
            original = file.read_text()
            data = json.loads(original)
            data["plan" if name == "start" else "request"] = "changed"
            file.write_text(json.dumps(data))
            for order in (("T-A", "T-B"), ("T-B", "T-A")):
                out = self.cli("finish", *order, ok=False)
                self.assertIn("plan", out)
                self.assertNotIn("REQUEST VERIFIED", out)
                self.assertFalse((file.parent / "finish.json").exists())
            file.write_text(original)

    def test_git_detection_is_local_to_one_run_and_never_caches_files(self):
        self.begin()
        real = subprocess.run
        for use_git in (False, True):
            if use_git:
                real(["git", "init", "-q"], cwd=self.root, check=True)
            with patch.object(subprocess, "run", wraps=real) as calls:
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    cli.main(["--root", str(self.root), "finish", "T-A", "T-B"])
            commands = [c.args[0] for c in calls.call_args_list if c.args]
            self.assertEqual(commands.count(["git", "rev-parse", "--is-inside-work-tree"]), 1)
            self.assertEqual(any("ls-files" in cmd for cmd in commands), use_git)
            self.assertIn("review result", out.getvalue())
        self.put("deliverables/b.md", "TODO")
        self.assertIn("FAILED", self.cli("finish", "T-A", "T-B", ok=False))

    def test_repeat_success_is_compact_but_changes_are_visible(self):
        self.begin()
        pending = self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("AC-1", pending)
        self.decide("result", who="Birch")
        # A previous run can be slower even when every check returns identical evidence.
        path = self.root / ".chimera/local/work/T-A/finish.json"
        previous = json.loads(path.read_text())
        previous["checks"]["no-placeholders"]["attempts"][0]["seconds"] = 123
        path.write_text(json.dumps(previous))
        done = self.cli("finish", "T-A", "T-B")
        self.assertIn("REQUEST VERIFIED", done)
        self.assertNotIn("AC-1", done)
        for tid in ("T-A", "T-B"):
            self.assertIn(tid + "/finish.json", done)
            proof = json.loads((self.root / f".chimera/local/work/{tid}/finish.json").read_text())
            self.assertEqual(proof["checks"]["AC-1"]["state"], "passing")
        current = json.loads(path.read_text())
        attempt = current["checks"]["no-placeholders"]["attempts"][0]
        self.assertNotEqual(attempt["seconds"], 123)
        attempt["tail"] = "different output"
        path.write_text(json.dumps(current))
        self.assertIn("AC-1", self.cli("finish", "T-A", "T-B"))
        self.put("deliverables/b.md", "Book tomorrow.")
        changed = self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("AC-1", changed)
        self.assertIn("review result", changed)
        self.assertNotIn("REQUEST VERIFIED", changed)

    def test_git_mode_resets_on_error_and_is_scoped_to_the_project(self):
        with patch.object(records, "is_git", side_effect=[True, False, False]) as probe:
            source = records.WorkTree(self.root)
            with self.assertRaises(RuntimeError), records.reuse_git_mode(source):
                self.assertTrue(records.WorkTree(self.root).git)
                self.assertFalse(records.WorkTree(self.root / "other").git)
                raise RuntimeError("interrupted")
            self.assertFalse(records.WorkTree(self.root).git)
            self.assertEqual(probe.call_count, 3)

    def test_repeat_runs_checks_even_when_no_project_file_changed(self):
        with tempfile.TemporaryDirectory() as external:
            config = yaml.safe_load((self.root / "chimera.yml").read_text())
            config["checks"]["external"] = dict(
                command=[sys.executable, "-c", "import os,sys; assert not os.listdir(sys.argv[1])", external],
                reusable=False, covers=["deliverables/**"],
            )
            self.change("chimera.yml", checks=config["checks"], always=["external"])
            self.begin()
            self.assertIn("review result", self.cli("finish", "T-A", "T-B", ok=False))
            self.decide("result", who="Birch")
            self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))
            with tempfile.NamedTemporaryFile(dir=external):
                out = self.cli("finish", "T-A", "T-B", ok=False)
                self.assertIn("external: failing", out)
                self.assertNotIn("REQUEST VERIFIED", out)

    def test_completed_prerequisite_does_not_consume_a_slot_or_hold_shared_files(self):
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find.")
        self.assertIn("REQUEST PENDING", self.cli("finish", "T-A"))
        for options in ((), ("--slots", "1")):
            schedule = self.cli("ready", "T-A", "T-B", *options)
            self.assertNotIn("T-A [accepted]", schedule)
            self.assertIn("T-B [proposed]", schedule)
            self.assertNotIn("Waiting", schedule)
        self.cli("start", "T-B")
        self.put("deliverables/guide.md", "Find and book.")
        self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("No open tasks", self.cli("ready", "T-A", "T-B"))
