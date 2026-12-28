"""Local release and review regressions. All reviewer identities are fixtures."""
import unittest
from unittest.mock import patch

import test_v260
from chimera_engine import board_reads, local_work, planning, review
from chimera_engine.records import ChimeraError, Project


class ReviewInputs(unittest.TestCase):
    def setUp(self):
        self.g = test_v260.Amendments()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()

    def test_existing_task_cannot_supply_a_permission_as_destination_data(self):
        for delivery in ({"ref": "desk", "approved": True}, {"ref": "one\ntwo"}, {"ref": False}):
            self.g.change("knowledge/T-A.md", delivery=delivery)
            self.assertIn("delivery", self.g.focus(ok=False))

    def test_no_extra_keys_after_plan_approval(self):
        g = self.g
        g.change("knowledge/T-A.md", delivery={"ref": "desk"})
        g.focus("--review")
        g.decide("plan")
        g.change("knowledge/T-A.md", delivery={"ref": "desk", "approved": True})
        self.assertIn("delivery", g.cli("start", "T-A", ok=False))
        self.assertFalse((g.folder("T-A") / "start.json").exists())

    def test_amending_another_outcome_keeps_the_original_target(self):
        g = self.g
        g.change("knowledge/T-A.md", delivery={"ref": "desk"})
        g.split()
        g.amend()
        self.assertEqual(g.saved("T-A")["destinations"], {"T-A": "desk"})
        g.decide("plan", "Verifier New")
        g.change("knowledge/T-A.md", delivery={"ref": "public"})
        self.assertIn("delivery", g.cli("finish", "T-A", "T-B", ok=False))
        self.assertFalse((g.folder("T-A") / "request.json").exists())

    def test_addition_during_result_review_invalidates_shared_listing(self):
        g = self.g
        g.focus("--review")
        g.decide("plan")
        g.cli("start", "T-A")
        g.put("deliverables/guide.md", "Ready.")
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        project = Project(g.root)
        data = planning.checked(project, "T-A")
        original = review.current_reports

        def add_late_file(*args, **kwargs):
            reports = original(*args, **kwargs)
            g.put("deliverables/new.md", "[broken](gone.md)")
            return reports

        with board_reads.reuse_reads(board_reads.BoardReads(project.root, names_only=True)):
            files = local_work.working_files(project)
            with patch.object(review, "current_reports", add_late_file):
                with self.assertRaisesRegex(ChimeraError, "changed"):
                    review.revision(project, data, "result", files=files, probes={})
        self.assertFalse((g.folder("T-A") / "request.json").exists())
